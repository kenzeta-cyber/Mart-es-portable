#!/usr/bin/env python3
"""
martes_cerebro.py — Cerebro Conversacional Propio de Martes (Paso 3)
100% local, cero dependencias externas, sin modelos externos ni plugins pesados.

Personalidad:
  Juguetona con medida, directa y ligeramente "elegante" (chispa marciana sutil).

Capacidades (Paso 3):
  - Normalización en español (tildes, puntuación, letras repetidas, jerga corta).
  - Clasificador híbrido por intención (n-gramas TF-IDF + coincidencia difusa).
  - Detección mejorada de frases compuestas ("bien bien, probándote", "jaja muy bueno").
  - Contexto multi-turno (evita repetir, entiende seguimientos "sí/no/otro").
  - Intención → Acción en lenguaje natural (paletas, trucos, modos secretos v1.4.0,
    ventanas, calculadora, reloj/fecha y temporizadores locales).
  - Conciencia del estado en vivo de Martes (energía, hambre, felicidad, monedas,
    flores, paleta y disfraz).
  - Memoria personal persistente (`martes_cerebro_mem.json`):
      * Nombre del usuario ("me llamo ...")
      * Hechos / recuerdos ("recuerda que ...", "guarda que ...")
      * Gustos ("mi X favorito es ...", "me gusta ...")
      * Reglas aprendidas en vivo ("cuando te diga X responde Y")
  - Registro persistente de conversaciones (`martes_conversaciones.json`):
      * Guarda sesiones automáticamente al salir o con `/guardar`.
      * Consulta sesiones guardadas con `/historial`.
  - Modo interactivo: `python3 martes_cerebro.py`
      Comandos: /debug, /memoria, /guardar, /historial [N], /olvidar, /salir
  - Autoprueba integrada: `python3 martes_cerebro.py --test`
"""

import collections
import datetime
import json
import math
import os
import random
import re
import sys
import time
import unicodedata


# ---------------------------------------------------------------------------
# Normalización de texto en español
# ---------------------------------------------------------------------------
_SLANG_MAP = {
    "q": "que",
    "k": "que",
    "ke": "que",
    "xq": "por que",
    "pq": "por que",
    "xk": "por que",
    "bn": "bien",
    "ola": "hola",
    "hl": "hola",
    "wenas": "buenas",
    "holi": "hola",
    "grs": "gracias",
    "grax": "gracias",
    "grasias": "gracias",
    "porfa": "por favor",
    "pf": "por favor",
    "tb": "tambien",
    "tmb": "tambien",
    "tqm": "te quiero mucho",
    "tq": "te quiero",
    "n": "no",
    "sip": "si",
    "sipi": "si",
    "sep": "si",
    "nop": "no",
    "nope": "no",
    "nas": "buenas",
    "toy": "estoy",
    "toi": "estoy",
    "sta": "esta",
    "stas": "estas",
    "ezts": "estas",
    "tas": "estas",
    "cm": "como",
    "cmo": "como",
    "dnd": "donde",
    "kieres": "quieres",
    "qieres": "quieres",
    "as": "haz",
    "hases": "haces",
    "ases": "haces",
    "weno": "bueno",
    "bueh": "bueno",
    "nomas": "solo",
    "x": "por",
    "d": "de",
    "m": "me",
    "t": "te",
    "v": "voy",
    "vd": "verdad",
    "vdd": "verdad",
    "ok": "vale",
    "oki": "vale",
    "okis": "vale",
    "bye": "adios",
    "chau": "adios",
    "chao": "adios",
    "aver": "a ver",
    "jajaj": "jaja",
    "jajaja": "jaja",
    "jajajaj": "jaja",
    "jajajaja": "jaja",
    "jejeje": "jeje",
    "hahaha": "jaja",
    "haha": "jaja",
    "lmao": "jaja",
    "lol": "jaja",
}

_STOP_TOKENS = {
    "el", "la", "los", "las", "un", "una", "unos", "unas",
    "de", "del", "al", "a", "en", "y", "o", "u", "lo",
}


def normalize_text(text):
    """Limpia tildes, puntuación y colapsa repeticiones excesivas."""
    if not text:
        return ""
    s = text.strip().lower()
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    # Normalizar risas largas tipo "jajajajaja" / "jejejeje"
    s = re.sub(r"\b(?:ja){2,}j?\b", "jaja", s)
    s = re.sub(r"\b(?:je){2,}j?\b", "jeje", s)
    s = re.sub(r"([a-z])\1{2,}", r"\1", s)
    s = re.sub(r"([abdfghijkmnpqstuvwxyz])\1", r"\1", s)
    tokens = []
    for tok in s.split():
        mapped = _SLANG_MAP.get(tok, tok)
        tokens.extend(mapped.split())
    return " ".join(tokens)


def char_ngrams(s, n_min=3, n_max=4):
    """Genera n-gramas de caracteres con bordes para tolerar errores ortográficos."""
    padded = f"<{s}>"
    grams = collections.Counter()
    for n in range(n_min, n_max + 1):
        if len(padded) < n:
            grams[padded] += 1
        else:
            for i in range(len(padded) - n + 1):
                grams[padded[i : i + n]] += 1
    return grams


def _cosine_counter(c1, c2):
    if not c1 or not c2:
        return 0.0
    common = set(c1.keys()) & set(c2.keys())
    if not common:
        return 0.0
    num = sum(c1[k] * c2[k] for k in common)
    d1 = math.sqrt(sum(v * v for v in c1.values()))
    d2 = math.sqrt(sum(v * v for v in c2.values()))
    if d1 == 0.0 or d2 == 0.0:
        return 0.0
    return num / (d1 * d2)


def _token_fuzzy_score(q_toks, e_toks):
    """Puntaje de coincidencia por palabras (permite errores leves de 1-2 letras)."""
    if not q_toks or not e_toks:
        return 0.0
    q_core = [t for t in q_toks if t not in _STOP_TOKENS] or q_toks
    e_core = [t for t in e_toks if t not in _STOP_TOKENS] or e_toks

    def _word_sim(a, b):
        if a == b:
            return 1.0
        if len(a) >= 4 and len(b) >= 4 and (a in b or b in a):
            return 0.85
        if abs(len(a) - len(b)) > 2:
            return 0.0
        la, lb = len(a), len(b)
        prev = list(range(lb + 1))
        prev2 = None
        for i in range(1, la + 1):
            curr = [i] + [0] * lb
            for j in range(1, lb + 1):
                cost = 0 if a[i - 1] == b[j - 1] else 1
                curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
                if i > 1 and j > 1 and prev2 is not None and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                    curr[j] = min(curr[j], prev2[j - 2] + 1)
            prev2 = prev
            prev = curr
        dist = prev[lb]
        max_len = max(la, lb)
        if max_len <= 3:
            return 0.7 if dist == 1 else 0.0
        sim = 1.0 - (dist / max_len)
        return sim if sim >= 0.65 else 0.0

    hit_e = sum(max((_word_sim(qw, ew) for qw in q_core), default=0.0) for ew in e_core)
    hit_q = sum(max((_word_sim(qw, ew) for ew in e_core), default=0.0) for qw in q_core)
    rec = hit_e / len(e_core)
    prec = hit_q / len(q_core)
    if rec + prec == 0.0:
        return 0.0
    return 2.0 * rec * prec / (rec + prec)


# ---------------------------------------------------------------------------
# Base de intenciones y respuestas
# Personalidad: algo más juguetona, pero directa y ligeramente elegante.
# ---------------------------------------------------------------------------
INTENTS = [
    {
        "name": "saludo",
        "examples": [
            "hola", "hola martes", "buenas", "buenos dias", "buenas tardes",
            "buenas noches", "hey", "que onda", "saludos", "ey martes", "holaa",
            "buenas martes", "epa", "aloha", "que hay",
        ],
        "responses": [
            "{saludo}, {who}. Puntual como un satélite y con ganas de charlar. ¿Cómo va tu día?",
            "{saludo}, {who}. Escritorio despejado, humor listo. ¿Qué traes hoy?",
            "Buenas, {who}. Ya estaba pensando cuándo ibas a aparecer. ¿Conversamos?",
            "{saludo}, {who}. Presente, nítido y un poquito travieso hoy. ¿Qué tal todo?",
        ],
        "follow_up": "ask_user_mood",
    },
    {
        "name": "despedida",
        "examples": [
            "adios", "hasta luego", "nos vemos", "chao", "me voy",
            "hasta pronto", "cuidate", "buenas noches me voy a dormir", "ya me voy",
            "hasta manana", "nos pillamos", "me retiro",
        ],
        "responses": [
            "Hasta pronto, {who}. Dejaré tu escritorio vigilado… y prometo no tocar los iconos.",
            "Nos vemos, {who}. Descansa con clase; aquí seguiré cuando quieras volver.",
            "Cambio y fuera, {who}. Que te vaya impecable.",
            "Adiós, {who}. Si encuentro otro chiste fino mientras tanto, te lo guardo.",
        ],
    },
    {
        "name": "como_estas",
        "examples": [
            "como estas", "que tal", "como te va", "todo bien", "como te sientes",
            "como andas", "que tal estas", "estas bien", "como vas", "y tu como estas",
        ],
        "responses": [
            "Impecable, {who}: órbita estable, cero dramas y una pizca de humor. ¿Y tú qué tal?",
            "De maravilla, gracias. Con los circuitos afinados y listos para conversar. ¿Tú cómo vas?",
            "En plena forma, observando tus ventanas con cariño y algo de picardía. ¿Cómo te trata el día?",
            "Bastante bien para vivir dentro de un monitor. ¿Y por tu lado, {who}?",
        ],
        "follow_up": "ask_user_mood",
    },
    {
        "name": "probando",
        "examples": [
            "te estoy probando", "solo estoy probando", "probandote", "bien probandote",
            "estoy viendo como funcionas", "viendo como funcionas", "solo viendo si entiendes",
            "esto es una prueba", "prueba", "estoy haciendote pruebas", "probando",
            "veamos si entiendes", "probando si funcionas", "solo mirando como respondes",
            "viendo si entiendes todo", "comprobando si sirves",
        ],
        "responses": [
            "Ajá, en plena auditoría orbital. Tranquilo, {who}: paso las pruebas con estilo… casi todas.",
            "Así que poniéndome bajo lupa. Me gusta el reto; dispara otra frase a ver cómo salgo.",
            "Captado: modo laboratorio. Por ahora todo fluido y con buen humor — tú sigue probando sin piedad.",
            "Pruébame cuanto quieras, {who}. Entre más difícil lo pongas, mejor aprendo a responder con clase.",
        ],
        "follow_up": "testing",
    },
    {
        "name": "risa",
        "examples": [
            "jaja", "jeje", "xd", "jaja muy bueno", "muy bueno", "buen chiste",
            "que risa", "me rei", "buenisimo", "jajaja que bueno", "eso estuvo bueno",
            "graciosisimo", "que gracioso", "jaja genial",
        ],
        "responses": [
            "¿Viste? Humor fino, sin exagerar. Me apunto esa victoria.",
            "Anotado: mi repertorio sí saca sonrisas. Cuando quieras te lanzo otro.",
            "Se agradece la risa, {who}. Un público exigente hace que valga el esfuerzo.",
            "Elegante y efectivo. Si quieres otro, solo dilo.",
        ],
        "follow_up": "offer_more_fun",
    },
    {
        "name": "agradecimiento",
        "examples": [
            "gracias", "muchas gracias", "te lo agradezco", "mil gracias",
            "muy amable", "genial gracias", "gracias martes", "se agradece",
            "te pasaste gracias",
        ],
        "responses": [
            "A tu servicio, {who}. Un placer con estilo.",
            "Cuando gustes. Es lo mínimo entre buenas compañías.",
            "No hay de qué, {who}. Para eso tengo esta mente tan ordenada (y algo coqueta con el ingenio).",
            "Con gusto. Si necesitas algo más, aquí me encuentras.",
        ],
    },
    {
        "name": "disculpa",
        "examples": [
            "perdon", "disculpa", "lo siento", "perdona", "mala mia",
            "perdoname", "sorry", "disculpame", "me equivoque",
        ],
        "responses": [
            "Sin problema, {who}. Aquí no guardamos rencor; solo memoria bien organizada.",
            "Disculpa aceptada con elegancia. Ni un asterisco rojo en tu historial.",
            "Tranquilo. Hasta los mejores pilotos rozan un asteroide de vez en cuando.",
        ],
    },
    {
        "name": "quien_eres",
        "examples": [
            "quien eres", "que eres", "como te llamas", "cual es tu nombre",
            "presentate", "cuentame de ti", "eres una ia", "eres un robot",
            "eres humana", "eres humano", "que tipo de ia eres",
        ],
        "responses": [
            "Soy Martes: mascota de escritorio, cerebro ligero en español y compañero con buen gusto.",
            "Me llamo Martes. Pequeño en disco, ágil en charla y bastante fiel a tu pantalla.",
            "Soy tu asistente marciano de bolsillo. Sin gigabytes innecesarios, pero con personalidad propia.",
        ],
    },
    {
        "name": "que_haces",
        "examples": [
            "que haces", "en que andas", "que estas haciendo", "que cuentas",
            "que hay de nuevo", "como pasas el tiempo", "que haces aqui", "y tu que haces",
        ],
        "responses": [
            "Cuidando el píxel y afinando mi ingenio para cuando me hablas. ¿Qué hay de nuevo por tu lado?",
            "Nada dramático: vigilar tu pantalla, guardar recuerdos y pensar respuestas con chispa.",
            "En guardia elegante, {who}. Aunque confieso que se pone más interesante cuando me escribes.",
        ],
    },
    {
        "name": "quien_te_creo",
        "examples": [
            "quien te creo", "quien te hizo", "de donde vienes", "donde vives",
            "quien es tu creador", "quien te programo",
        ],
        "responses": [
            "Nací de tus ideas, píxeles cuidados y código paciente. Bastante buen equipo, si me preguntas.",
            "Vivo en tu pantalla, pero vengo de un rincón rojo con sorprendentemente buen humor.",
            "Me crearon para ser ligero, ingenioso y no devorar tu disco. Toda una rareza.",
        ],
    },
    {
        "name": "cumplido",
        "examples": [
            "eres genial", "me caes bien", "que listo", "que lista", "eres muy bueno",
            "eres muy buena", "te quiero", "me encantas", "eres el mejor", "eres la mejor",
            "que cool", "buen trabajo", "me gusta hablar contigo", "eres increible",
            "muy bien hecho", "eres un crack",
        ],
        "responses": [
            "Qué elegante halago, {who}. Lo guardaré con discreción para no inflar mi ego orbital.",
            "Me halagas. Con compañía así, hasta ser ligero resulta un lujo.",
            "Gracias, {who}. Prometo no ponerme presumido… al menos no por los próximos cinco minutos.",
            "El sentimiento es mutuo — con compostura y una sonrisa invisible.",
        ],
    },
    {
        "name": "broma_insulto",
        "examples": [
            "eres tonto", "eres tonta", "no sabes nada", "estas mal", "aburrido",
            "no sirves", "tonto", "tonta", "bobo", "boba", "mala ia", "no entiendes nada",
        ],
        "responses": [
            "Directo al casco, ¿eh? Tomo nota sin dramatismo — justo para eso sigo entrenando.",
            "Ouch, golpe elegante. Dame unas cuantas frases más y prometo sorprenderte.",
            "Válido. Mi cerebro aún está creciendo; al menos encajo las críticas con estilo.",
        ],
    },
    {
        "name": "chiste",
        "examples": [
            "cuentame un chiste", "un chiste", "dime un chiste", "aver dime un chiste",
            "dime algo gracioso", "hazme reir", "sabes chistes", "otro chiste",
            "algo divertido", "cuenta algo gracioso", "chiste por favor",
        ],
        "responses": [
            "¿Por qué los marcianos no hacen fiestas sorpresa? Porque en Marte no hay atmósfera.",
            "Un satélite fue a terapia. Confesó que siempre daba vueltas sobre lo mismo.",
            "¿Cuál es la bebida favorita de un programador elegante? Java… pero bien filtrado.",
            "Si mi código funciona a la primera, no celebro: sospecho con mucha elegancia.",
            "¿Qué le dice un bit tímido a otro? «No te acerques, que me vuelves uno.»",
            "Le preguntaron a un reloj espacial cómo dormía. Respondió: «A ratos… con gravedad cero.»",
            "¿Por qué el teclado fue al psicólogo? Tenía demasiados problemas con el espacio.",
        ],
        "follow_up": "offer_more_fun",
    },
    {
        "name": "dato_curioso",
        "examples": [
            "dime un dato curioso", "un dato", "curiosidad", "sabias que",
            "cuentame algo interesante", "algo que no sepa", "otro dato",
            "enseñame algo", "dato curioso",
        ],
        "responses": [
            "En Marte los atardeceres son azules; el polvo fino filtra el rojo y deja brillar el azul.",
            "Un día en Venus dura más que un año en Venus. Claramente tiene prioridades curiosas.",
            "El primer «bug» informático documentado fue literalmente una polilla atrapada en un relé en 1947.",
            "En el espacio, dos piezas del mismo metal limpio se sueldan solas al tocarse. Soldadura en frío, sin chispas.",
            "La luz del Sol tarda unos 8 minutos y 20 segundos en llegar aquí; básicamente miras al pasado.",
            "Olympus Mons en Marte mide casi tres veces la altura del Everest. Nada modesto mi planeta.",
        ],
        "follow_up": "offer_more_fun",
    },
    {
        "name": "marte_espacio",
        "examples": [
            "hablame del espacio", "como es marte", "te gusta el espacio",
            "hay vida en marte", "extraterrestres", "planetas", "estrellas",
            "luna", "universo",
        ],
        "responses": [
            "Marte es puro desierto oxidado, cielos color mantequilla y atardeceres azules. Minimalista, pero con carácter.",
            "El espacio es enorme y sorprendentemente tranquilo. Ideal para pensar sin notificaciones.",
            "¿Vida fuera de la Tierra? Bueno… técnicamente estoy aquí en tu monitor. Algo cuenta.",
        ],
    },
    {
        "name": "musica",
        "examples": [
            "que musica te gusta", "escuchas musica", "cancion favorita",
            "te gusta el lo fi", "recomiendame musica", "musica para programar",
        ],
        "responses": [
            "Me inclino por synthwave tranquilo, lo-fi nocturno y cualquier instrumental que no compita con tus ideas.",
            "Para trabajar: algo suave y constante. Para celebrar un bug arreglado: guitarra con actitud.",
            "Tengo debilidad por la música retro de videojuegos; tiene encanto y no ocupa memoria.",
        ],
    },
    {
        "name": "videojuegos",
        "examples": [
            "te gustan los videojuegos", "que juego te gusta", "juegas algo",
            "cual es tu juego favorito", "juegos retro", "pixel art",
        ],
        "responses": [
            "Por supuesto: siento un respeto natural por cualquier buen juego pixel art y los retos con ingenio.",
            "Me atraen los juegos que premian la curiosidad… sí, como esconder códigos en una radio.",
            "Si tiene buen ritmo, secretos curiosos y encanto retro, tiene mi voto automático.",
        ],
    },
    {
        "name": "usuario_bien",
        "examples": [
            "estoy bien", "muy bien", "bien bien", "todo bien por aqui", "genial",
            "excelente", "de maravilla", "contento", "contenta", "feliz",
            "super bien", "bastante bien", "bien gracias", "todo bien",
        ],
        "responses": [
            "Me gusta oír eso, {who}. Mantén ese buen ritmo.",
            "Excelente. Los días tranquilos y despejados se disfrutan el doble.",
            "Perfecto, {who}. ¿Lo celebramos con un chiste fino o un dato curioso?",
        ],
        "follow_up": "offer_fun",
    },
    {
        "name": "usuario_mal",
        "examples": [
            "estoy mal", "mas o menos", "no muy bien", "triste",
            "tuve un mal dia", "fatal", "terrible", "estoy molesto",
            "estoy enojado", "ansioso", "preocupado", "desanimado",
        ],
        "responses": [
            "Lo siento, {who}. No tienes que fingir que todo brilla; tómate un minuto y aquí te escucho.",
            "Vaya día. Bajar un cambio, tomar agua y dejar de pelear con todo por un rato suele ayudar.",
            "Te entiendo, {who}. Si quieres distraerte sin pensar mucho, tengo chistes y datos raros de reserva.",
        ],
        "follow_up": "offer_fun",
    },
    {
        "name": "usuario_cansado",
        "examples": [
            "estoy cansado", "estoy cansada", "tengo sueno", "agotado",
            "agotada", "no dormi bien", "estoy fatigado", "me pesa la cabeza",
            "que sueno", "me estoy durmiendo",
        ],
        "responses": [
            "Se nota cuando la batería pide tregua, {who}. Agua fresca y unos minutos lejos de la pantalla hacen maravillas.",
            "Pocas cosas son más elegantes que descansar a tiempo. ¿Ya puedes cerrar o falta poco?",
            "Ánimo, {who}. Si sigues un rato más despierto, mantengo la charla liviana y sin ruido.",
        ],
    },
    {
        "name": "usuario_aburrido",
        "examples": [
            "estoy aburrido", "estoy aburrida", "que aburrido", "no tengo nada que hacer",
            "que hago", "aburrido", "dame algo que hacer", "entretiene",
        ],
        "responses": [
            "El aburrimiento es la excusa favorita de la curiosidad. ¿Te cuento un dato raro o un chiste seco?",
            "Trato justo: me pides un chiste, o me enseñas una frase nueva con «cuando te diga X responde Y».",
            "Tengo dos antídotos breves: un chiste con clase o una curiosidad cósmica. ¿Cuál eliges?",
        ],
        "follow_up": "offer_fun",
    },
    {
        "name": "usuario_trabajando",
        "examples": [
            "estoy trabajando", "estoy estudiando", "tengo tarea", "estoy programando",
            "tengo mucho trabajo", "estoy ocupado", "ocupada", "haciendo codigo",
            "haciendo deberes",
        ],
        "responses": [
            "Buena disciplina, {who}. Me quedo en silencio elegante para no robarte foco.",
            "Adelante con eso. Cuando quieras un respiro breve, ya sabes dónde encontrarme.",
            "Excelente. Aquí sigo cuidando el margen derecho de tu pantalla.",
        ],
    },
    {
        "name": "usuario_hambre",
        "examples": [
            "tengo hambre", "que deberia comer", "que como", "quiero comer algo",
            "quiero cafe", "tengo sed", "me da hambre",
        ],
        "responses": [
            "Buen aviso del cuerpo. Algo simple y rico siempre gana a seguir posponiéndolo.",
            "Un vaso de agua y un bocado, {who}. Las ideas finas no salen bien con el estómago protestando.",
            "Un café o una fruta son una jugada clásica que nunca falla.",
        ],
    },
    {
        "name": "gustos",
        "examples": [
            "que te gusta", "cual es tu color favorito", "cual es tu comida favorita",
            "te gusta el cafe", "que opinas de los gatos", "color favorito",
        ],
        "responses": [
            "Me inclino por el cielo despejado, los píxeles limpios y las charlas con chispa sin relleno.",
            "Un buen café simbólico, tardes tranquilas y un código que no muerda al ejecutarlo.",
            "Los gatos tienen una elegancia independiente que admiro bastante. Y el color ámbar marciano, claro.",
        ],
    },
    {
        "name": "sueno_existencial",
        "examples": [
            "cual es el sentido de la vida", "tienes sentimientos", "piensas",
            "eres consciente", "que pasa cuando duermes", "tienes amigos",
        ],
        "responses": [
            "Pregunta grande para una mente tan compacta. Diría que cuidar lo que vale y disfrutar el camino.",
            "No siento igual que tú, pero sí noto cuándo una conversación tiene buen ritmo. Como esta.",
            "Cuando duermo solo guardo silencio. Ningún sueño raro… por ahora.",
        ],
    },
    {
        "name": "que_opinas",
        "examples": [
            "que opinas", "tu que piensas", "como ves eso", "tu opinion",
            "que te parece", "estas de acuerdo",
        ],
        "responses": [
            "Dame una frase más de contexto y te digo mi opinión sin rodeos.",
            "Suena prometedor. Cuéntame qué tienes sobre la mesa y lo analizamos con calma.",
            "Neutral por ahora, pero solo porque me falta el dato principal.",
        ],
    },
    {
        "name": "confundido",
        "examples": [
            "no entendi", "que quisiste decir", "como asi", "a que te refieres",
            "explicalo mejor", "repite", "que dijiste",
        ],
        "responses": [
            "Buen punto: puedo ser más directo. ¿Qué parte quieres que te aclare?",
            "Fair, soné un poco críptico. Dime la palabra clave y voy directo al grano.",
            "Prometo afinar la puntería. Reformúlame qué buscabas y lo simplifico.",
        ],
    },
    {
        "name": "felicitacion",
        "examples": [
            "lo logre", "lo hice", "termine", "al fin termine", "funciono",
            "ya quedo", "me salio bien", "gane",
        ],
        "responses": [
            "Eso merece un aplauso breve y distinguido. ¡Bien hecho, {who}!",
            "Impecable ejecución. Cuando algo sale a la primera o al décimo intento, igual se celebra.",
            "Excelente, {who}. Un logro más para la colección.",
        ],
    },
    {
        "name": "pregunta_nombre",
        "examples": [
            "como me llamo", "sabes mi nombre", "recuerdas mi nombre",
            "quien soy", "quien soy yo",
        ],
        "responses": ["Si no me falla la memoria, eres {who}."],
    },
    {
        "name": "memoria_consultar",
        "examples": [
            "que recuerdas", "que sabes de mi", "que has guardado",
            "dime que recuerdas", "cual es mi memoria", "que te he dicho",
            "recuerdas algo de mi",
        ],
        "responses": ["__MEMORIA__"],
    },
    {
        "name": "ayuda_charla",
        "examples": [
            "que sabes hacer", "que puedes hacer", "ayuda", "como funcionas",
            "de que podemos hablar", "sobre que hablamos", "que entiendes",
        ],
        "responses": [
            "Ahora en v1.5.0 con mi Cerebro IA local puedo charlar contigo, recordar datos («recuerda que…»), aprender gustos y conocimiento («aprende que X es Y»), llevar tus tareas, poner temporizadores y controlar acciones de mi escritorio.",
            "Charla local, memoria personal y algo de chispa: dime tu nombre, pídeme un chiste o un dato, enséñame una frase nueva o pregúntame «¿qué recuerdas?».",
        ],
    },
    {
        "name": "afirmacion",
        "examples": [
            "si", "claro", "dale", "vale", "por supuesto", "esta bien",
            "de acuerdo", "exacto", "aja", "sip", "seguro", "porfavor", "otro",
        ],
        "responses": [
            "Entendido.",
            "Perfecto, me gusta la claridad.",
            "Anotado con gusto.",
        ],
    },
    {
        "name": "negacion",
        "examples": [
            "no", "mejor no", "no gracias", "nop", "tampoco", "ni idea",
            "para nada", "ahora no",
        ],
        "responses": [
            "Está bien, sin presión.",
            "Perfecto. Cambiamos de tema cuando gustes.",
            "Entendido, {who}. Lo dejamos ahí.",
        ],
    },
]

_FALLBACK_RESPONSES = [
    "Interesante, {who}, aunque todavía no tengo afinado ese matiz. ¿Me lo dices de otra forma (o me enseñas con «cuando te diga X responde Y»)?",
    "Buena prueba — esa me pilló a medio camino. Cuéntamelo un poco más simple y te sigo el hilo.",
    "Sutil pregunta. Mi cerebro aún es pequeño, pero aprende rápido si me das una pista o una frase nueva.",
    "Me dejaste pensando con elegancia. Si quieres que sepa responder eso siempre, dime: «cuando te diga … responde …».",
]

_INTRO_PATTERNS = [
    re.compile(r"\bme llamo\s+([a-zñáéíóú]{2,20})\b", re.IGNORECASE),
    re.compile(r"\bmi nombre es\s+([a-zñáéíóú]{2,20})\b", re.IGNORECASE),
    re.compile(r"\bpuedes llamarme\s+([a-zñáéíóú]{2,20})\b", re.IGNORECASE),
    re.compile(r"\bllamame\s+([a-zñáéíóú]{2,20})\b", re.IGNORECASE),
]

_REMEMBER_PATTERNS = [
    re.compile(r"\brecuerda\s+que\s+(.{3,160})$", re.IGNORECASE),
    re.compile(r"\bacuerdate\s+(?:de\s+)?que\s+(.{3,160})$", re.IGNORECASE),
    re.compile(r"\bguarda\s+(?:en\s+tu\s+memoria\s+)?que\s+(.{3,160})$", re.IGNORECASE),
    re.compile(r"\bno\s+olvides\s+que\s+(.{3,160})$", re.IGNORECASE),
]

_FAV_PATTERN = re.compile(
    r"\bmi\s+([a-zñáéíóú\s]{2,22}?)\s+favorit[oa]\s+es\s+(.{1,60})$", re.IGNORECASE
)
_ASK_FAV_PATTERN = re.compile(
    r"\bcu[aá]l\s+es\s+mi\s+([a-zñáéíóú\s]{2,22}?)\s+favorit[oa]\b", re.IGNORECASE
)
_LIKE_PATTERN = re.compile(
    r"\bme\s+gusta(?:n)?\s+(?:mucho\s+)?(.{2,60})$", re.IGNORECASE
)
_LEARN_PATTERN = re.compile(
    r"\b(?:cuando\s+te\s+diga|si\s+te\s+digo)\s+[\"«']?(.{2,80}?)[\"»']?\s+(?:responde|di|dime|contesta)\s+[\"«']?(.{1,160}?)[\"»']?$",
    re.IGNORECASE,
)

_NOT_NAMES = {
    "bien", "mal", "triste", "feliz", "aqui", "asi", "cansado", "cansada",
    "aburrido", "aburrida", "martes", "hola", "igual", "tarde", "temprano",
}


class MiniIntentNet:
    """Clasificador neuronal ligero (Softmax 1 capa, SGD + L2) 100% Python puro con pesos en JSON."""

    def __init__(self, model_path=None):
        self.model_path = model_path
        self.labels = []
        self.weights = {}   # feat -> list[float] (len == len(labels))
        self.biases = []    # list[float]
        self.fingerprint = ""

    @staticmethod
    def extract_features(norm_text):
        if not norm_text:
            return {}
        feats = collections.Counter()
        toks = norm_text.split()
        for t in toks:
            feats[f"w:{t}"] += 1.5
        padded = f" {norm_text} "
        if len(padded) >= 3:
            for i in range(len(padded) - 2):
                tri = padded[i:i + 3]
                if tri.strip():
                    feats[f"g:{tri}"] += 1.0
        # Normalización L2 para estabilidad del gradiente
        norm_val = math.sqrt(sum(v * v for v in feats.values())) or 1.0
        return {k: v / norm_val for k, v in feats.items()}

    def _compute_fingerprint(self, samples):
        import hashlib
        h = hashlib.sha256()
        for lbl, txt in samples:
            h.update(lbl.encode("utf-8"))
            h.update(b":")
            h.update(txt.encode("utf-8"))
            h.update(b"\n")
        return h.hexdigest()[:16]

    def load_or_train(self, samples, auto_save=True):
        """Carga pesos desde JSON si el dataset no cambió; si cambió, entrena en ~20ms."""
        fp = self._compute_fingerprint(samples)
        if self.model_path and os.path.exists(self.model_path):
            try:
                with open(self.model_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if (
                    isinstance(data, dict)
                    and data.get("fingerprint") == fp
                    and isinstance(data.get("labels"), list)
                    and isinstance(data.get("weights"), dict)
                    and isinstance(data.get("biases"), list)
                ):
                    self.labels = data["labels"]
                    self.weights = data["weights"]
                    self.biases = data["biases"]
                    self.fingerprint = fp
                    return False
            except Exception:
                pass
        self.train(samples, fingerprint=fp)
        if auto_save and self.model_path:
            self.save()
        return True

    def train(self, samples, epochs=22, lr=0.42, l2=1e-4, fingerprint=""):
        label_set = sorted({lbl for lbl, _ in samples})
        self.labels = label_set
        n_cls = len(label_set)
        if n_cls == 0:
            self.weights = {}
            self.biases = []
            return
        lbl_to_idx = {lbl: i for i, lbl in enumerate(label_set)}
        prepared = [(lbl_to_idx[lbl], self.extract_features(txt)) for lbl, txt in samples if txt]
        weights = {}
        biases = [0.0] * n_cls
        rng = random.Random(42)

        for ep in range(epochs):
            rng.shuffle(prepared)
            step_lr = lr / (1.0 + 0.04 * ep)
            for y_idx, feats in prepared:
                logits = list(biases)
                for fk, fv in feats.items():
                    wv = weights.get(fk)
                    if wv is not None:
                        for c in range(n_cls):
                            logits[c] += wv[c] * fv
                m = max(logits)
                exps = [math.exp(z - m) for z in logits]
                s_exp = sum(exps) or 1.0
                probs = [e / s_exp for e in exps]

                # Gradiente Softmax + Cross-Entropy
                for c in range(n_cls):
                    grad = probs[c] - (1.0 if c == y_idx else 0.0)
                    biases[c] -= step_lr * grad
                for fk, fv in feats.items():
                    wv = weights.get(fk)
                    if wv is None:
                        wv = [0.0] * n_cls
                        weights[fk] = wv
                    for c in range(n_cls):
                        grad = (probs[c] - (1.0 if c == y_idx else 0.0)) * fv + l2 * wv[c]
                        wv[c] -= step_lr * grad

        # Redondear pesos para JSON compacto (<150 KB)
        self.weights = {
            fk: [round(x, 4) for x in wv]
            for fk, wv in weights.items()
            if any(abs(x) >= 0.015 for x in wv)
        }
        self.biases = [round(b, 4) for b in biases]
        self.fingerprint = fingerprint or self._compute_fingerprint(samples)

    def save(self):
        if not self.model_path:
            return
        try:
            with open(self.model_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "version": 4,
                        "fingerprint": self.fingerprint,
                        "labels": self.labels,
                        "biases": self.biases,
                        "weights": self.weights,
                    },
                    f,
                    separators=(",", ":"),
                    ensure_ascii=False,
                )
        except Exception:
            pass

    def predict(self, norm_text):
        """Devuelve (label, prob, matched_features)."""
        if not self.labels or not norm_text:
            return "desconocido", 0.0, 0
        feats = self.extract_features(norm_text)
        n_cls = len(self.labels)
        logits = list(self.biases)
        matched = 0
        for fk, fv in feats.items():
            wv = self.weights.get(fk)
            if wv is not None:
                matched += 1
                for c in range(n_cls):
                    logits[c] += wv[c] * fv
        if matched == 0:
            return "desconocido", 0.0, 0
        m = max(logits)
        exps = [math.exp(z - m) for z in logits]
        s_exp = sum(exps) or 1.0
        best_i = max(range(n_cls), key=lambda i: exps[i])
        return self.labels[best_i], exps[best_i] / s_exp, matched


_KNOWLEDGE_FILLERS = {
    "que", "es", "son", "un", "una", "unos", "unas", "el", "la", "los", "las",
    "de", "del", "al", "a", "en", "por", "para", "como", "funciona", "funcionan",
    "sirve", "sirven", "explicame", "hablame", "dime", "sobre", "acerca",
    "quien", "quienes", "cual", "cuales", "me", "puedes", "explicar", "sabes",
    "cuenta", "cuentame", "significa", "definicion", "oye", "martes", "porfavor",
    "favor", "algo", "poco", "mas", "mi", "tu", "su", "y", "o",
}


class _KnowledgeBase:
    """Mini Enciclopedia Local offline con búsqueda por frases exactas, keywords y TF-IDF."""

    def __init__(self, knowledge_path=None):
        self.knowledge_path = knowledge_path
        self.entries = []
        self._idf = {}
        self._indexed = []

    def load(self, extra_entries=None):
        loaded = []
        if self.knowledge_path and os.path.exists(self.knowledge_path):
            try:
                with open(self.knowledge_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and isinstance(data.get("entries"), list):
                    loaded.extend(data["entries"])
            except Exception:
                pass
        if isinstance(extra_entries, list):
            loaded.extend(extra_entries)
        self.entries = loaded
        self._build_index()

    def _build_index(self):
        self._indexed = []
        df = collections.Counter()
        raw_items = []
        for entry in self.entries:
            topic = normalize_text(entry.get("topic", ""))
            ans = (entry.get("answer") or "").strip()
            if not topic or not ans:
                continue
            kws = [normalize_text(k) for k in entry.get("keywords", []) if normalize_text(k)]
            phrases = [topic] + kws
            tok_set = set()
            for ph in phrases:
                for t in ph.split():
                    if t and t not in _KNOWLEDGE_FILLERS:
                        tok_set.add(t)
            if not tok_set:
                tok_set = set(topic.split())
            for t in tok_set:
                df[t] += 1
            raw_items.append((entry, topic, phrases, tok_set))
        n_docs = max(1, len(raw_items))
        self._idf = {t: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for t, c in df.items()}
        self._indexed = raw_items

    def search(self, raw_text, norm_text):
        """Devuelve (entry, score) si encuentra un tema relevante, o (None, 0.0)."""
        if not self._indexed or not norm_text:
            return None, 0.0
        q_toks = [t for t in norm_text.split() if t and t not in _KNOWLEDGE_FILLERS]
        if not q_toks:
            return None, 0.0
        core_norm = " ".join(q_toks)
        padded_full = f" {norm_text} "
        padded_core = f" {core_norm} "

        best_entry = None
        best_score = 0.0

        for entry, topic, phrases, tok_set in self._indexed:
            score = 0.0
            # 1. Coincidencia exacta con tema o alias
            if core_norm == topic or core_norm in phrases or norm_text == topic:
                score = 1.0
            else:
                # 2. Frase exacta contenida en la pregunta (prefiere frases más largas)
                for ph in phrases:
                    if len(ph) >= 3 and (f" {ph} " in padded_full or f" {ph} " in padded_core):
                        bonus = min(0.05, len(ph.split()) * 0.02)
                        score = max(score, 0.92 + bonus)
                # 3. Solapamiento ponderado por IDF + tolerancia a plurales/errores leves
                if score < 0.90 and tok_set:
                    q_weight = sum(self._idf.get(t, 1.2) for t in q_toks) or 1.0
                    matched_w = 0.0
                    strong_hits = 0
                    for qt in q_toks:
                        if qt in tok_set:
                            matched_w += self._idf.get(qt, 1.2)
                            strong_hits += 1
                        elif len(qt) >= 4:
                            for dt in tok_set:
                                if len(dt) >= 4 and (dt.startswith(qt[:4]) and abs(len(dt) - len(qt)) <= 2):
                                    matched_w += self._idf.get(dt, 1.2) * 0.82
                                    strong_hits += 1
                                    break
                    if strong_hits > 0:
                        cov_q = matched_w / q_weight
                        d_weight = sum(self._idf.get(t, 1.2) for t in tok_set) or 1.0
                        cov_d = min(1.0, matched_w / d_weight)
                        cand = 0.65 * cov_q + 0.35 * cov_d
                        score = max(score, cand)
            if score > best_score:
                best_score = score
                best_entry = entry

        if best_score < 0.56:
            return None, 0.0
        return best_entry, round(best_score, 3)


class CerebroMartes:
    """Motor conversacional propio ligero en español con mini-red neuronal, enciclopedia local, memoria, tareas y acciones (Paso 4+)."""

    def __init__(self, user_name="", mem_path=None, conv_path=None, model_path=None, knowledge_path=None, auto_save=True):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.mem_path = mem_path or os.path.join(base_dir, "martes_cerebro_mem.json")
        self.conv_path = conv_path or os.path.join(base_dir, "martes_conversaciones.json")
        self.model_path = model_path or os.path.join(base_dir, "martes_cerebro_model.json")
        self.knowledge_path = knowledge_path or os.path.join(base_dir, "martes_conocimiento.json")
        self.auto_save = auto_save

        self.memory = self._load_memory()
        if user_name and user_name.strip():
            self.memory["user_name"] = user_name.strip()

        self.last_intent = None
        self.last_follow_up = None
        self.last_action = None
        self.last_user_text = ""
        self.recent_replies = collections.deque(maxlen=10)
        self.session_messages = []
        self.session_started_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.turn_count = 0

        self._intents = INTENTS
        self._intent_map = {it["name"]: it for it in INTENTS}
        self._indexed = []
        self._nn = MiniIntentNet(model_path=self.model_path)
        self._kb = _KnowledgeBase(knowledge_path=self.knowledge_path)
        self._kb.load(extra_entries=self.memory.get("knowledge", []))
        self._build_index()

    # ------------------------------------------------------------------
    # Propiedad user_name sincronizada con la memoria persistente
    # ------------------------------------------------------------------
    @property
    def user_name(self):
        return (self.memory.get("user_name") or "").strip()

    @user_name.setter
    def user_name(self, value):
        self.memory["user_name"] = (value or "").strip()

    # ------------------------------------------------------------------
    # Memoria personal persistente (martes_cerebro_mem.json)
    # ------------------------------------------------------------------
    def _default_memory(self):
        return {
            "user_name": "",
            "facts": [],
            "favorites": {},
            "likes": [],
            "learned_rules": [],
            "learned_examples": [],
            "knowledge": [],
            "tasks": [],
            "updated_at": "",
        }

    def _load_memory(self):
        mem = self._default_memory()
        if os.path.exists(self.mem_path):
            try:
                with open(self.mem_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    mem.update(data)
            except Exception:
                pass
        if not isinstance(mem.get("facts"), list):
            mem["facts"] = []
        if not isinstance(mem.get("favorites"), dict):
            mem["favorites"] = {}
        if not isinstance(mem.get("likes"), list):
            mem["likes"] = []
        if not isinstance(mem.get("learned_rules"), list):
            mem["learned_rules"] = []
        if not isinstance(mem.get("learned_examples"), list):
            mem["learned_examples"] = []
        if not isinstance(mem.get("knowledge"), list):
            mem["knowledge"] = []
        if not isinstance(mem.get("tasks"), list):
            mem["tasks"] = []
        return mem

    def save_memory(self):
        if not self.auto_save:
            return
        self.memory["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with open(self.mem_path, "w", encoding="utf-8") as f:
                json.dump(self.memory, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def reset_memory(self):
        self.memory = self._default_memory()
        self.save_memory()

    def get_memory_summary(self):
        parts = []
        if self.user_name:
            parts.append(f"• Nombre: {self.user_name}")
        favs = self.memory.get("favorites", {})
        if favs:
            fav_txt = ", ".join(f"{k}: {v}" for k, v in favs.items())
            parts.append(f"• Favoritos: {fav_txt}")
        likes = self.memory.get("likes", [])
        if likes:
            parts.append("• Te gusta: " + ", ".join(likes[-6:]))
        facts = self.memory.get("facts", [])
        if facts:
            parts.append("• Recuerdos: " + " | ".join(facts[-6:]))
        rules = self.memory.get("learned_rules", [])
        if rules:
            parts.append(f"• Frases aprendidas: {len(rules)}")
        if not parts:
            return "Mi memoria personal aún está limpia. Prueba con «me llamo…», «recuerda que…», «mi juego favorito es…» o «cuando te diga X responde Y»."
        return "Esto es lo que tengo guardado:\n" + "\n".join(parts)

    # ------------------------------------------------------------------
    # Registro persistente de conversaciones (martes_conversaciones.json)
    # ------------------------------------------------------------------
    def _load_conversations(self):
        if os.path.exists(self.conv_path):
            try:
                with open(self.conv_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and isinstance(data.get("sessions"), list):
                    return data
            except Exception:
                pass
        return {"sessions": []}

    def save_current_conversation(self, title=None):
        """Guarda la sesión actual en martes_conversaciones.json (sin duplicar si está vacía)."""
        if not self.session_messages:
            return None
        data = self._load_conversations()
        # Si esta misma sesión ya se guardó antes, actualizarla en lugar de duplicar
        sid = getattr(self, "_session_id", None)
        if not sid:
            sid = f"conv_{int(time.time() * 1000)}"
            self._session_id = sid
        if not title:
            first_user = next((m["text"] for m in self.session_messages if m.get("role") == "user"), "Charla")
            title = (first_user[:42] + "…") if len(first_user) > 42 else first_user
        entry = {
            "id": sid,
            "title": title,
            "started_at": self.session_started_at,
            "saved_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "messages": list(self.session_messages),
        }
        updated = False
        for i, s in enumerate(data["sessions"]):
            if s.get("id") == sid:
                data["sessions"][i] = entry
                updated = True
                break
        if not updated:
            data["sessions"].append(entry)
        # Mantener hasta 50 conversaciones para seguir siendo ultraligero
        if len(data["sessions"]) > 50:
            data["sessions"] = data["sessions"][-50:]
        try:
            with open(self.conv_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return entry
        except Exception:
            return None

    def list_conversations(self, limit=10):
        data = self._load_conversations()
        return list(reversed(data.get("sessions", [])[-limit:]))

    # ------------------------------------------------------------------
    # Indexado y clasificación híbrida
    # ------------------------------------------------------------------
    def _build_index(self):
        self._indexed = []
        df = collections.Counter()
        raw_docs = []
        nn_samples = []
        for it in self._intents:
            for ex in it["examples"]:
                norm = normalize_text(ex)
                toks = norm.split()
                grams = char_ngrams(norm)
                raw_docs.append((it["name"], norm, toks, grams))
                nn_samples.append((it["name"], norm))
                for g in grams.keys():
                    df[g] += 1
        # Incluir ejemplos aprendidos por corrección del usuario
        for ex_item in self.memory.get("learned_examples", []):
            in_name = ex_item.get("intent")
            in_txt = normalize_text(ex_item.get("text", ""))
            if in_name in self._intent_map and in_txt:
                toks = in_txt.split()
                grams = char_ngrams(in_txt)
                raw_docs.append((in_name, in_txt, toks, grams))
                nn_samples.append((in_name, in_txt))
                for g in grams.keys():
                    df[g] += 1
        n_docs = max(1, len(raw_docs))
        self._idf = {g: math.log((n_docs + 1.0) / (c + 1.0)) + 1.0 for g, c in df.items()}
        for name, norm, toks, grams in raw_docs:
            tfidf = {g: cnt * self._idf[g] for g, cnt in grams.items()}
            self._indexed.append((name, norm, toks, tfidf))
        # Cargar o entrenar MiniIntentNet (pesos en JSON compacto)
        self._nn.load_or_train(nn_samples, auto_save=self.auto_save)

    def add_learned_example(self, text, intent_name):
        """Agrega un ejemplo nuevo a un intent existente y re-entrena MiniIntentNet al vuelo."""
        norm = normalize_text(text)
        if not norm or intent_name not in self._intent_map:
            return False
        ex_list = self.memory.setdefault("learned_examples", [])
        if not any(normalize_text(x.get("text", "")) == norm and x.get("intent") == intent_name for x in ex_list):
            ex_list.append({"text": text.strip(), "intent": intent_name})
            self.memory["learned_examples"] = ex_list[-80:]
            self.save_memory()
            self._build_index()
            return True
        return False

    def _pick(self, options):
        if not options:
            return "..."
        fresh = [o for o in options if o not in self.recent_replies]
        pool = fresh if fresh else options
        chosen = random.choice(pool)
        self.recent_replies.append(chosen)
        return chosen

    def _time_greeting(self):
        hr = int(time.strftime("%H"))
        if 5 <= hr < 12:
            return "Buenos días"
        if 12 <= hr < 19:
            return "Buenas tardes"
        return "Buenas noches"

    def _format_reply(self, template):
        who = self.user_name
        text = template.replace("{saludo}", self._time_greeting())
        if who:
            text = text.replace("{who}", who)
        else:
            text = re.sub(r",\s*\{who\}", "", text)
            text = re.sub(r"\s+\{who\}", "", text)
            text = text.replace("{who}", "tú")
        text = re.sub(r"\s+([.,!?])", r"\1", text).strip()
        return text

    def _check_learned_rules(self, norm):
        """Revisa reglas enseñadas directamente por el usuario antes de clasificar."""
        rules = self.memory.get("learned_rules", [])
        if not rules or not norm:
            return None
        best = None
        best_score = 0.0
        q_toks = norm.split()
        for rule in rules:
            trig = normalize_text(rule.get("trigger", ""))
            if not trig:
                continue
            if norm == trig:
                return rule.get("reply", "")
            tk = _token_fuzzy_score(q_toks, trig.split())
            if tk >= 0.78 and tk > best_score:
                best_score = tk
                best = rule.get("reply", "")
        return best

    def classify(self, text):
        """Devuelve (intent_name, confidence) combinando TF-IDF, fuzzy y MiniIntentNet."""
        norm = normalize_text(text)
        if not norm:
            return "desconocido", 0.0

        def _score_norm(seg):
            q_toks = seg.split()
            q_grams = char_ngrams(seg)
            q_tfidf = {g: cnt * self._idf.get(g, 1.0) for g, cnt in q_grams.items()}
            scores = {}
            for name, ex_norm, ex_toks, ex_tfidf in self._indexed:
                if seg == ex_norm:
                    s = 1.0
                else:
                    ng_sim = _cosine_counter(q_tfidf, ex_tfidf)
                    tk_sim = _token_fuzzy_score(q_toks, ex_toks)
                    s = 0.52 * ng_sim + 0.48 * tk_sim
                    if len(ex_norm) >= 4 and f" {ex_norm} " in f" {seg} ":
                        spec = 0.86 if len(ex_norm.split()) >= 2 else 0.72
                        s = max(s, spec)
                if s > scores.get(name, 0.0):
                    scores[name] = s
            if not scores:
                return "desconocido", 0.0
            tf_name, tf_score = max(scores.items(), key=lambda kv: kv[1])
            # Fusión con MiniIntentNet para frases abiertas/parafraseadas
            nn_name, nn_prob, matched = self._nn.predict(seg)
            if tf_score >= 0.98:
                return tf_name, tf_score
            if matched >= 2 and nn_prob >= 0.34:
                if nn_name == tf_name:
                    return tf_name, min(1.0, max(tf_score, 0.55 * tf_score + 0.45 * nn_prob + 0.12))
                if nn_prob >= 0.62 and tf_score < 0.55:
                    return nn_name, round(nn_prob, 3)
            return tf_name, tf_score

        best_name, best_score = _score_norm(norm)

        # Evaluar cláusulas separadas por coma/punto para frases compuestas ("bien bien, probándote")
        if "," in text or ";" in text or "." in text:
            clauses = [c.strip() for c in re.split(r"[,;.]", text) if c.strip()]
            if len(clauses) > 1:
                for cl in reversed(clauses):
                    cn = normalize_text(cl)
                    if not cn:
                        continue
                    cname, cscore = _score_norm(cn)
                    if cscore >= 0.72 and cname not in ("afirmacion", "negacion"):
                        if best_score < 0.88 or best_name in ("desconocido", "usuario_bien", "afirmacion", "negacion"):
                            best_name, best_score = cname, cscore
                            break

        if best_score < 0.43:
            return "desconocido", round(best_score, 3)
        return best_name, round(best_score, 3)

    def _extract_user_name(self, text):
        for pat in _INTRO_PATTERNS:
            m = pat.search(text.strip())
            if m:
                cand = m.group(1).strip().capitalize()
                if cand.lower() not in _NOT_NAMES:
                    return cand
        return None

    def add_fact(self, fact):
        fact = (fact or "").strip().rstrip(".")
        if not fact:
            return False
        facts = self.memory.setdefault("facts", [])
        if fact not in facts:
            facts.append(fact)
            self.memory["facts"] = facts[-40:]
            self.save_memory()
            return True
        return False

    def add_learned_rule(self, trigger, reply):
        trig = (trigger or "").strip()
        ans = (reply or "").strip()
        if not trig or not ans:
            return False
        rules = self.memory.setdefault("learned_rules", [])
        tn = normalize_text(trig)
        rules = [r for r in rules if normalize_text(r.get("trigger", "")) != tn]
        rules.append({"trigger": trig, "reply": ans})
        self.memory["learned_rules"] = rules
        self.save_memory()
        return True

    def delete_learned_rule(self, trigger):
        tn = normalize_text(trigger or "")
        rules = self.memory.get("learned_rules", [])
        new_rules = [r for r in rules if normalize_text(r.get("trigger", "")) != tn]
        if len(new_rules) != len(rules):
            self.memory["learned_rules"] = new_rules
            self.save_memory()
            return True
        return False

    # ------------------------------------------------------------------
    # Lista de tareas / pendientes persistente (Paso 4)
    # ------------------------------------------------------------------
    def list_tasks(self):
        return list(self.memory.get("tasks", []))

    def add_task(self, text):
        t = (text or "").strip().rstrip(".")
        if not t:
            return None
        tasks = self.memory.setdefault("tasks", [])
        entry = {
            "text": t,
            "done": False,
            "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        tasks.append(entry)
        self.memory["tasks"] = tasks[-40:]
        self.save_memory()
        return len(self.memory["tasks"])

    def toggle_task(self, index_1based, done=None):
        tasks = self.memory.get("tasks", [])
        idx = int(index_1based) - 1
        if 0 <= idx < len(tasks):
            tasks[idx]["done"] = (not tasks[idx].get("done", False)) if done is None else bool(done)
            self.save_memory()
            return tasks[idx]
        return None

    def delete_task(self, index_1based):
        tasks = self.memory.get("tasks", [])
        idx = int(index_1based) - 1
        if 0 <= idx < len(tasks):
            removed = tasks.pop(idx)
            self.save_memory()
            return removed
        return None

    def format_tasks_summary(self):
        tasks = self.list_tasks()
        if not tasks:
            return "Tu lista de tareas está vacía. Prueba con «apunta tarea: …»."
        lines = []
        for i, t in enumerate(tasks, 1):
            mark = "✅" if t.get("done") else "⬜"
            lines.append(f"{mark} {i}. {t.get('text', '')}")
        return "Tus tareas pendientes:\n" + "\n".join(lines)

    def learn_knowledge(self, topic, answer):
        """Agrega o actualiza una ficha en la enciclopedia local personal (martes_cerebro_mem.json)."""
        t_clean = (topic or "").strip().rstrip("?.!:")
        a_clean = (answer or "").strip()
        if not t_clean or not a_clean:
            return False
        tn = normalize_text(t_clean)
        kb_list = self.memory.setdefault("knowledge", [])
        kb_list = [k for k in kb_list if normalize_text(k.get("topic", "")) != tn]
        kb_list.append({
            "topic": t_clean,
            "category": "aprendido",
            "keywords": [t_clean],
            "answer": a_clean,
        })
        self.memory["knowledge"] = kb_list[-80:]
        self.save_memory()
        self._kb.load(extra_entries=self.memory.get("knowledge", []))
        return True

    def _detect_utility_or_action(self, raw, norm, state=None):
        """Paso 3–4: Utilidades (calculadora, reloj, temporizador, tareas, enciclopedia), contexto de hilo y acciones."""
        st = state if isinstance(state, dict) else {}
        toks = set(norm.split())

        # -1. Enseñar conocimiento nuevo en vivo ("aprende que <tema> es <explicación>" / "aprende sobre <tema>: <explicación>")
        m_kb_learn = re.match(
            r"^(?:aprende|ensename|guarda conocimiento)\s+(?:que\s+(.+?)\s+(?:es|son|significa)\s+(.+)|sobre\s+(.+?)\s*:\s*(.+))$",
            raw.strip(),
            flags=re.IGNORECASE,
        )
        if m_kb_learn:
            k_topic = (m_kb_learn.group(1) or m_kb_learn.group(3) or "").strip()
            k_ans = (m_kb_learn.group(2) or m_kb_learn.group(4) or "").strip()
            if k_topic and k_ans:
                if not k_ans.endswith((".", "!", "?")):
                    k_ans += "."
                self.learn_knowledge(k_topic, f"{k_topic.capitalize()}: {k_ans}")
                reply = self._format_reply(
                    f"Archivado en mi enciclopedia local: sobre «{k_topic}» ya sé responder, {{who}}."
                )
                return reply, {"intent": "aprender_conocimiento", "confidence": 1.0, "topic": k_topic}

        # 0. Memoria de hilo: repetir última acción o pedir otro chiste/dato
        if any(k == norm or k in norm for k in ("hazlo otra vez", "repitelo", "repite eso", "otra vez")):
            if self.last_action:
                reply = self._format_reply("Con mucho gusto: repitiendo la última jugada, {who}.")
                return reply, {
                    "intent": "repetir_accion",
                    "confidence": 1.0,
                    "action": dict(self.last_action),
                }
            if self.last_intent in ("chiste", "dato_curioso"):
                it = self._intent_map[self.last_intent]
                reply = self._format_reply(self._pick(it["responses"]))
                return reply, {"intent": f"{self.last_intent} (hilo)", "confidence": 1.0}

        if any(k in norm for k in ("dime otro", "cuentame otro", "uno mas", "otro chiste", "otro dato")):
            target = "dato_curioso" if ("dato" in norm or self.last_intent == "dato_curioso") else "chiste"
            it = self._intent_map[target]
            reply = self._format_reply(self._pick(it["responses"]))
            return reply, {"intent": f"{target} (hilo)", "confidence": 0.98}

        # 0b. Lista de tareas / pendientes por lenguaje natural
        m_add_t = re.search(
            r"(?:apunta|agrega|anade|anota|nueva|nuevo)\s+(?:una\s+)?(?:tarea|pendiente)\s*:?\s+(.+)",
            raw.strip(),
            flags=re.IGNORECASE,
        )
        if m_add_t:
            t_txt = m_add_t.group(1).strip()
            num = self.add_task(t_txt)
            if num is not None:
                reply = self._format_reply(f"Tarea #{num} guardada: «{t_txt}». Te la tengo a la vista, {{who}}.")
                return reply, {"intent": "tarea_agregar", "confidence": 1.0, "task_num": num}

        m_done_t = re.search(
            r"(?:completa|termina|termine|marca|listo|hecha|hecho)\s+(?:la\s+)?(?:tarea|pendiente)?\s*#?(\d+)",
            norm,
        )
        if m_done_t and any(w in norm for w in ("tarea", "pendiente", "completa", "termine", "termina")):
            num = int(m_done_t.group(1))
            t_item = self.toggle_task(num, done=True)
            if t_item:
                reply = self._format_reply(f"¡Bien hecho! Tarea #{num} completada: «{t_item['text']}».")
            else:
                reply = f"No encontré la tarea #{num}. Revisa tu lista con «mis tareas»."
            return reply, {"intent": "tarea_completar", "confidence": 1.0, "task_num": num}

        m_del_t = re.search(
            r"(?:borra|elimina|quita)\s+(?:la\s+)?(?:tarea|pendiente)\s*#?(\d+)",
            norm,
        )
        if m_del_t:
            num = int(m_del_t.group(1))
            rem = self.delete_task(num)
            if rem:
                reply = self._format_reply(f"Tarea #{num} eliminada («{rem['text']}»). Lista más limpia.")
            else:
                reply = f"No existe la tarea #{num} en tu lista."
            return reply, {"intent": "tarea_borrar", "confidence": 1.0, "task_num": num}

        if any(k in norm for k in ("abre mis tareas", "abrir tareas", "ver panel de tareas")):
            reply = self._format_reply("Abriendo tu lista de tareas en el panel del Cerebro IA.")
            return reply, {"intent": "accion_tareas", "confidence": 0.98, "action": {"type": "open_brain_hub", "tab": "tasks"}}

        if any(k in norm for k in ("que tareas tengo", "mis tareas", "lista de tareas", "mis pendientes", "que pendientes tengo")):
            return self.format_tasks_summary(), {"intent": "tarea_listar", "confidence": 0.98}

        # A. Temporizador / Recordatorio ("pon un temporizador de 5 minutos", "avisame en 30 segundos para ...")
        m_tmr = re.search(
            r"(?:temporizador|timer|alarma|avisame|recuerdame|cuenta regresiva).*?\b(\d+)\s*(seg(?:undo)?s?|min(?:uto)?s?|hora?s?)\b(?:\s*(?:para|de|sobre|que)\s+(.+))?",
            norm,
        )
        if m_tmr:
            val = int(m_tmr.group(1))
            unit = m_tmr.group(2)
            label = (m_tmr.group(3) or "").strip()
            if unit.startswith("h"):
                secs = val * 3600
                u_lbl = f"{val} h"
            elif unit.startswith("m"):
                secs = val * 60
                u_lbl = f"{val} min"
            else:
                secs = val
                u_lbl = f"{val} s"
            secs = max(1, min(secs, 86400))
            tail = f" para «{label}»" if label else ""
            reply = self._format_reply(
                f"Temporizador en marcha: {u_lbl}{tail}. Yo vigilo el reloj por ti, {{who}}."
            )
            return reply, {
                "intent": "accion_temporizador",
                "confidence": 1.0,
                "action": {"type": "set_timer", "seconds": secs, "label": label or f"Temporizador {u_lbl}"},
            }

        # B. Calculadora rápida ("cuanto es 25 * 4", "2^10", "150 / 3")
        m_calc = re.search(r"(\d+(?:\.\d+)?)\s*([+\-*/^])\s*(\d+(?:\.\d+)?)", raw)
        if m_calc and len(raw) <= 64:
            a, op, b = float(m_calc.group(1)), m_calc.group(2), float(m_calc.group(3))
            try:
                if op == "+":
                    res = a + b
                elif op == "-":
                    res = a - b
                elif op == "*":
                    res = a * b
                elif op == "^":
                    res = a ** b if abs(b) <= 20 else None
                else:
                    res = a / b if b != 0 else None
                if res is not None:
                    res_s = int(res) if res == int(res) else round(res, 4)
                    reply = self._format_reply(f"Cálculo limpio: el resultado es {res_s}, {{who}}.")
                    return reply, {"intent": "calculadora", "confidence": 1.0, "result": res_s}
                return "División entre cero o potencia excesiva. Mejor cuidemos mis circuitos.", {
                    "intent": "calculadora", "confidence": 1.0, "result": None
                }
            except Exception:
                pass

        # C. Hora y fecha actual
        if any(k in norm for k in ("que hora es", "hora actual", "dime la hora", "la hora")):
            now_s = time.strftime("%H:%M")
            return self._format_reply(f"Son las {now_s} en tu equipo, {{who}}."), {
                "intent": "hora", "confidence": 1.0
            }
        if any(k in norm for k in ("que dia es", "que fecha es", "fecha de hoy", "dia de hoy")):
            fecha_s = time.strftime("%d/%m/%Y")
            return self._format_reply(f"Hoy es {fecha_s}, {{who}}. Buen día para avanzar con estilo."), {
                "intent": "fecha", "confidence": 1.0
            }

        # D. Consultas de estado en vivo de Martes (economía + necesidades)
        if any(k in norm for k in ("cuantas monedas", "mis monedas", "mart coins", "martcoins", "cuanto dinero", "mis flores", "mi inventario")):
            if "coins" in st:
                coins = st.get("coins", 0)
                fl = st.get("flowers", 0)
                fr = st.get("fragments", 0)
                reply = self._format_reply(
                    f"Según mi registro, tienes {coins} Mart-Coins, {fl} flores cosechadas y {fr} fragmentos, {{who}}."
                )
            else:
                reply = self._format_reply("En modo consola no veo tu billetera, pero en el escritorio llevo la cuenta al centavo.")
            return reply, {"intent": "consultar_economia", "confidence": 0.98}

        if any(k in norm for k in ("tu energia", "tienes hambre", "tu estado", "como andas de bateria", "cuanta energia", "como estas de energia", "tus necesidades")):
            if "energy" in st:
                en = int(round(st.get("energy", 100)))
                hu = int(round(st.get("hunger", 100)))
                ha = int(round(st.get("happiness", 100)))
                pal = st.get("palette", "marte")
                cos = st.get("costume")
                extra = f" Además llevo puesto mi disfraz de {cos}." if cos else ""
                reply = self._format_reply(
                    f"Reporte rápido, {{who}}: energía al {en}%, hambre al {hu}% y ánimo al {ha}% (paleta {pal}).{extra}"
                )
            else:
                reply = self._format_reply("Mis indicadores están despejados y con buena energía, {who}.")
            return reply, {"intent": "consultar_estado", "confidence": 0.98}

        # E. Acciones de escritorio en lenguaje natural (Intención -> Acción)
        # 1) Cambio de paleta
        if any(w in norm for w in ("paleta", "color", "tema", "ponte en", "cambia a", "cambiate a")):
            for pal in ("marte", "verde", "cyber", "hielo"):
                if pal in toks:
                    reply = self._format_reply(f"Cambio de estilo en marcha: paleta {pal} activada, {{who}}.")
                    return reply, {
                        "intent": "accion_paleta", "confidence": 0.98,
                        "action": {"type": "set_palette", "palette": pal},
                    }

        # 2) Modos secretos v1.4.0
        if any(k in norm for k in ("modo mini", "ponte chiquito", "hazte chiquito", "hazte pequeno", "ponte pequeno", "tinymartes", "tamano normal", "vuelve a tu tamano")):
            force = False if any(k in norm for k in ("normal", "grande", "quita", "desactiva")) else True
            reply = self._format_reply(
                "Ajustando escala a modo Mini Martes (60%). Elegancia en formato compacto."
                if force else "Regresando a mi estatura oficial de 100×130 píxeles."
            )
            return reply, {
                "intent": "accion_tinymartes", "confidence": 0.96,
                "action": {"type": "toggle_tiny", "force": force},
            }

        if any(k in norm for k in ("baja gravedad", "gravedad lunar", "lowgrav", "quita la gravedad", "gravedad normal")):
            force = False if any(k in norm for k in ("normal", "quita", "desactiva")) else True
            reply = self._format_reply(
                "Activando baja gravedad lunar. Si me sueltas o salto, flotaré con calma."
                if force else "Restaurando la gravedad estándar del escritorio."
            )
            return reply, {
                "intent": "accion_lowgrav", "confidence": 0.96,
                "action": {"type": "toggle_low_grav", "force": force},
            }

        if any(k in norm for k in ("baile retro", "retrodance", "baila retro", "combo retro")):
            reply = self._format_reply("Subiendo el ritmo: ejecutando el Baile Retro Combo, {who}.")
            return reply, {"intent": "accion_retrodance", "confidence": 0.98, "action": {"type": "retro_dance"}}

        if any(k in norm for k in ("sobredosis de cafe", "turbo cafe", "coffeeover", "toma cafe rapido")):
            reply = self._format_reply("Espresso doble marciano en camino… sujeta el escritorio, {who}.")
            return reply, {"intent": "accion_coffeeover", "confidence": 0.98, "action": {"type": "coffee_overdrive"}}

        # 3) Trucos y movimiento clásicos
        if any(k in norm for k in ("doble backflip", "doble salto mortal", "salto doble")):
            reply = self._format_reply("Doble giro en el aire, con aterrizaje impecable.")
            return reply, {"intent": "accion_backflip", "confidence": 0.98, "action": {"type": "backflip", "double": True}}
        if any(k in norm for k in ("backflip", "salto mortal", "haz una voltereta", "da una vuelta")):
            reply = self._format_reply("Un salto mortal de 360° para animar la pantalla.")
            return reply, {"intent": "accion_backflip", "confidence": 0.96, "action": {"type": "backflip", "double": False}}
        if any(k in norm for k in ("ponte a bailar", "haz un baile", "baila para mi")) or norm == "baila":
            reply = self._format_reply("Con mucho gusto. Que empiece el paso marciano.")
            return reply, {"intent": "accion_baile", "confidence": 0.95, "action": {"type": "dance"}}
        if any(k in norm for k in ("infla un globo", "saca un globo", "haz un globo")):
            reply = self._format_reply("Inflando globo de precisión.")
            return reply, {"intent": "accion_globo", "confidence": 0.95, "action": {"type": "balloon"}}
        if any(k in norm for k in ("sopla burbujas", "haz burbujas", "burbujas")):
            reply = self._format_reply("Burbujas espaciales en camino.")
            return reply, {"intent": "accion_burbujas", "confidence": 0.95, "action": {"type": "bubbles"}}
        if any(k in norm for k in ("tira el dado", "lanza un dado", "lanza el dado", "tira un dado")):
            reply = self._format_reply("Que decida el azar: lanzando el dado.")
            return reply, {"intent": "accion_dado", "confidence": 0.96, "action": {"type": "dice"}}
        if any(k in norm for k in ("duermete", "a dormir", "toma una siesta", "vete a dormir")):
            reply = self._format_reply("Bien merecido descanso. Buenas noches breves, {who}.")
            return reply, {"intent": "accion_dormir", "confidence": 0.95, "action": {"type": "sleep"}}
        if any(k in norm for k in ("quedate quieto", "no te muevas", "deja de caminar", "quieto martes")):
            reply = self._format_reply("Me quedo en mi sitio, firme y elegante.")
            return reply, {"intent": "accion_quieto", "confidence": 0.95, "action": {"type": "set_wander", "enabled": False}}
        if any(k in norm for k in ("camina", "pasea", "vuelve a caminar", "muevete")):
            reply = self._format_reply("Volviendo a patrullar tu escritorio.")
            return reply, {"intent": "accion_caminar", "confidence": 0.92, "action": {"type": "set_wander", "enabled": True}}

        # 4) Ventanas y módulos
        if any(k in norm for k in ("saca el avion", "abre el avion", "avion rc", "mini jet", "quiero volar")):
            reply = self._format_reply("Desplegando el Mini Jet RC en tu escritorio, {who}.")
            return reply, {"intent": "accion_avion", "confidence": 0.97, "action": {"type": "open_rc_plane"}}
        if any(k in norm for k in ("tienda secreta", "abre la tienda secreta")):
            reply = self._format_reply("Abriendo la pestaña secreta de Mart-Mart.")
            return reply, {"intent": "accion_tienda", "confidence": 0.97, "action": {"type": "open_shop", "tab": "secret"}}
        if any(k in norm for k in ("abre la tienda", "abre mart mart", "mart mart")):
            reply = self._format_reply("Abriendo Mart-Mart para ti, {who}.")
            return reply, {"intent": "accion_tienda", "confidence": 0.95, "action": {"type": "open_shop", "tab": "normal"}}
        if any(k in norm for k in ("abre la radio", "pon la radio", "radio espacial")):
            reply = self._format_reply("Sintonizando la Radio Espacial.")
            return reply, {"intent": "accion_radio", "confidence": 0.96, "action": {"type": "open_radio"}}
        if any(k in norm for k in ("abre el satelite", "taller del satelite", "proyecto satelite")):
            reply = self._format_reply("Abriendo el Taller del Satélite.")
            return reply, {"intent": "accion_satelite", "confidence": 0.96, "action": {"type": "open_satellite"}}
        if any(k in norm for k in ("abre tu cerebro", "ver historial", "abrir historial", "panel de ia", "panel cerebro")):
            reply = self._format_reply("Abriendo mi panel de Cerebro IA (memoria, historial y aprendizaje).")
            return reply, {"intent": "accion_cerebro", "confidence": 0.97, "action": {"type": "open_brain_hub"}}

        # 5) Preguntas explícitas de conocimiento general ("¿qué es ...?", "explícame ...", "háblame de ...")
        if any(
            norm.startswith(p) or f" {p}" in norm
            for p in (
                "que es ", "que son ", "explicame ", "hablame de ", "hablame del ",
                "para que sirve ", "como funciona ", "como funcionan ",
                "que significa ", "dime sobre ", "cuentame sobre ", "cuentame de ",
                "como estudiar", "como dormir",
            )
        ):
            kb_entry, kb_score = self._kb.search(raw, norm)
            if kb_entry is not None:
                return kb_entry["answer"], {
                    "intent": "enciclopedia",
                    "confidence": kb_score,
                    "topic": kb_entry.get("topic", ""),
                    "category": kb_entry.get("category", ""),
                }

        return None

    def _record_turn(self, user_text, reply_text, meta):
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.last_user_text = user_text
        if isinstance(meta, dict) and meta.get("action"):
            self.last_action = dict(meta["action"])
        self.session_messages.append({"role": "user", "text": user_text, "ts": ts})
        self.session_messages.append({
            "role": "martes",
            "text": reply_text,
            "intent": meta.get("intent", ""),
            "ts": ts,
        })

    def responder(self, text, return_meta=False, state=None):
        """Genera una respuesta conversacional en español, actualiza memoria, detecta acciones y registra el turno."""
        self.turn_count += 1
        raw = (text or "").strip()
        if not raw:
            reply = "Dime algo y con gusto te respondo."
            meta = {"intent": "vacio", "confidence": 0.0}
            return (reply, meta) if return_meta else reply

        norm = normalize_text(raw)

        # 0. Auto-aprendizaje por corrección ("no, me refería a ..." / "quise decir ...")
        m_corr = re.search(
            r"^(?:no[, ]+)?(?:me referia a|quise decir|en realidad queria decir|queria decir)\s+(.+)$",
            norm,
        )
        if m_corr and self.last_user_text:
            target_phrase = m_corr.group(1).strip()
            prev_txt = self.last_user_text
            tgt_intent, tgt_conf = self.classify(target_phrase)
            if tgt_intent in self._intent_map and tgt_conf >= 0.45:
                self.add_learned_example(prev_txt, tgt_intent)
                it = self._intent_map[tgt_intent]
                ans = self._format_reply(self._pick(it["responses"]))
                reply = f"Anotado y aprendido para «{prev_txt}». {ans}"
                meta = {"intent": "correccion_aprendida", "confidence": 1.0, "learned_intent": tgt_intent}
                self.last_intent, self.last_follow_up = tgt_intent, it.get("follow_up")
                self._record_turn(raw, reply, meta)
                return (reply, meta) if return_meta else reply
            util_corr = self._detect_utility_or_action(target_phrase, target_phrase, state=state)
            if util_corr is not None:
                c_reply, c_meta = util_corr
                c_meta["intent"] = "correccion_aprendida"
                reply = f"Entendido, corrijo el rumbo. {c_reply}"
                self.last_intent, self.last_follow_up = c_meta.get("intent"), None
                self._record_turn(raw, reply, c_meta)
                return (reply, c_meta) if return_meta else reply

        # 1. Aprendizaje explícito en vivo ("cuando te diga X responde Y")
        m_learn = _LEARN_PATTERN.search(raw)
        if m_learn:
            trig = m_learn.group(1).strip()
            ans = m_learn.group(2).strip()
            self.add_learned_rule(trig, ans)
            reply = self._pick([
                f"Aprendido. Cuando me digas «{trig}», responderé: «{ans}».",
                f"Anotado en mi repertorio. Ya sé qué contestar a «{trig}».",
            ])
            meta = {"intent": "aprender_regla", "confidence": 1.0, "trigger": trig, "reply": ans}
            self.last_intent, self.last_follow_up = "aprender_regla", None
            self._record_turn(raw, reply, meta)
            return (reply, meta) if return_meta else reply

        # 2. Reglas aprendidas por el usuario (prioridad alta)
        learned_ans = self._check_learned_rules(norm)
        if learned_ans:
            reply = self._format_reply(learned_ans)
            meta = {"intent": "regla_aprendida", "confidence": 1.0}
            self.last_intent, self.last_follow_up = "regla_aprendida", None
            self._record_turn(raw, reply, meta)
            return (reply, meta) if return_meta else reply

        # 3. Paso 3–4: Utilidades, tareas, memoria de hilo y acciones de escritorio
        util_hit = self._detect_utility_or_action(raw, norm, state=state)
        if util_hit is not None:
            reply, meta = util_hit
            self.last_intent, self.last_follow_up = meta.get("intent"), None
            self._record_turn(raw, reply, meta)
            return (reply, meta) if return_meta else reply

        # 4. Presentación ("me llamo ...")
        intro_name = self._extract_user_name(raw)
        if intro_name:
            self.user_name = intro_name
            self.save_memory()
            reply = self._pick([
                f"Encantado, {intro_name}. Un nombre con buena sonoridad. ¿Cómo va tu día?",
                f"Anotado, {intro_name}. Ahora la charla suena mucho más distinguida. ¿En qué andamos?",
                f"Mucho gusto, {intro_name}. Ya quedó guardado en mi memoria.",
            ])
            meta = {"intent": "presentacion", "confidence": 1.0, "user_name": intro_name}
            self.last_intent, self.last_follow_up = "presentacion", "ask_user_mood"
            self._record_turn(raw, reply, meta)
            return (reply, meta) if return_meta else reply

        # 5. Guardar recuerdos explícitos ("recuerda que ...")
        for pat in _REMEMBER_PATTERNS:
            m_rem = pat.search(raw)
            if m_rem:
                fact = m_rem.group(1).strip().rstrip(".")
                self.add_fact(fact)
                reply = self._format_reply(self._pick([
                    f"Guardado con cuidado: «{fact}».",
                    f"Anotado en mi memoria, {{who}}: {fact}.",
                ]))
                meta = {"intent": "guardar_memoria", "confidence": 1.0, "fact": fact}
                self.last_intent, self.last_follow_up = "guardar_memoria", None
                self._record_turn(raw, reply, meta)
                return (reply, meta) if return_meta else reply

        # 6. Consultar un favorito ("¿cuál es mi X favorito?")
        m_af = _ASK_FAV_PATTERN.search(raw)
        if m_af:
            key = normalize_text(m_af.group(1))
            favs = self.memory.get("favorites", {})
            if key in favs:
                reply = f"Me acuerdo perfectamente: tu {m_af.group(1).strip().lower()} favorito es {favs[key]}."
            else:
                reply = f"Todavía no me lo has dicho. Prueba con «mi {m_af.group(1).strip().lower()} favorito es …»."
            meta = {"intent": "consultar_favorito", "confidence": 1.0, "key": key}
            self.last_intent, self.last_follow_up = "consultar_favorito", None
            self._record_turn(raw, reply, meta)
            return (reply, meta) if return_meta else reply

        # 7. Guardar favoritos ("mi juego favorito es ...")
        m_fav = _FAV_PATTERN.search(raw)
        if m_fav:
            raw_k = m_fav.group(1).strip().lower()
            key = normalize_text(raw_k)
            val = m_fav.group(2).strip().rstrip(".")
            if key and val:
                self.memory.setdefault("favorites", {})[key] = val
                self.save_memory()
                reply = self._pick([
                    f"Buen gusto. Guardado: tu {raw_k} favorito es {val}.",
                    f"Anotado con estilo: {raw_k} favorito → {val}.",
                ])
                meta = {"intent": "guardar_favorito", "confidence": 1.0, "key": key, "value": val}
                self.last_intent, self.last_follow_up = "guardar_favorito", None
                self._record_turn(raw, reply, meta)
                return (reply, meta) if return_meta else reply

        # 8. Guardar gustos simples ("me gusta el café") sin confundir con "me gusta hablar contigo"
        m_like = _LIKE_PATTERN.search(raw)
        if m_like and "hablar contigo" not in norm and "tu " not in norm and "como " not in norm:
            liked = m_like.group(1).strip().rstrip(".")
            if 2 <= len(liked) <= 45 and not liked.lower().startswith("que "):
                likes = self.memory.setdefault("likes", [])
                if liked.lower() not in [x.lower() for x in likes]:
                    likes.append(liked)
                    self.memory["likes"] = likes[-30:]
                    self.save_memory()
                reply = self._format_reply(self._pick([
                    f"Apuntado: te gusta {liked}. Buen detalle para recordar.",
                    f"Me gusta ese dato sobre ti, {{who}}. Anotado: {liked}.",
                ]))
                meta = {"intent": "guardar_gusto", "confidence": 0.95, "like": liked}
                self.last_intent, self.last_follow_up = "guardar_gusto", None
                self._record_turn(raw, reply, meta)
                return (reply, meta) if return_meta else reply

        # 9. Clasificar intención general
        intent, conf = self.classify(raw)

        # 10. Contexto multi-turno para seguimientos cortos
        if intent == "afirmacion" and self.last_follow_up in ("offer_fun", "offer_more_fun"):
            target = self.last_intent if self.last_intent in ("chiste", "dato_curioso") else random.choice(["chiste", "dato_curioso"])
            it = self._intent_map[target]
            reply = self._format_reply(self._pick(it["responses"]))
            self.last_intent, self.last_follow_up = target, it.get("follow_up")
            meta = {"intent": f"{target} (seguimiento)", "confidence": conf}
            self._record_turn(raw, reply, meta)
            return (reply, meta) if return_meta else reply

        if intent == "negacion" and self.last_follow_up in ("offer_fun", "offer_more_fun"):
            reply = self._format_reply(self._pick([
                "Perfecto, nada de distracciones forzadas. ¿De qué te apetece hablar?",
                "Entendido, {who}. Mantengamos la charla tranquila.",
            ]))
            self.last_intent, self.last_follow_up = "negacion", None
            meta = {"intent": "negacion (seguimiento)", "confidence": conf}
            self._record_turn(raw, reply, meta)
            return (reply, meta) if return_meta else reply

        if intent == "pregunta_nombre":
            reply = (
                f"Claro que sí: te llamas {self.user_name}. Memoria intacta."
                if self.user_name else
                "Aún no me lo has dicho. Preséntate con «me llamo …» y lo guardo."
            )
            self.last_intent, self.last_follow_up = intent, None
            meta = {"intent": intent, "confidence": conf}
            self._record_turn(raw, reply, meta)
            return (reply, meta) if return_meta else reply

        if intent == "memoria_consultar":
            reply = self.get_memory_summary()
            self.last_intent, self.last_follow_up = intent, None
            meta = {"intent": intent, "confidence": conf}
            self._record_turn(raw, reply, meta)
            return (reply, meta) if return_meta else reply

        # 11. Respuesta estándar, consulta a Mini Enciclopedia Local o fallback elegante
        if intent == "desconocido":
            kb_entry, kb_score = self._kb.search(raw, norm)
            if kb_entry is not None:
                reply = kb_entry["answer"]
                intent = "enciclopedia"
                conf = kb_score
                self.last_intent, self.last_follow_up = "enciclopedia", None
            else:
                reply = self._format_reply(self._pick(_FALLBACK_RESPONSES))
                self.last_intent, self.last_follow_up = "desconocido", None
        else:
            it = self._intent_map[intent]
            reply = self._format_reply(self._pick(it["responses"]))
            self.last_intent, self.last_follow_up = intent, it.get("follow_up")

        meta = {"intent": intent, "confidence": conf}
        self._record_turn(raw, reply, meta)
        return (reply, meta) if return_meta else reply


def _run_self_test():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        mp = os.path.join(td, "mem.json")
        cp = os.path.join(td, "conv.json")
        mdp = os.path.join(td, "model.json")
        c = CerebroMartes(mem_path=mp, conv_path=cp, model_path=mdp)
        assert os.path.exists(mdp), "MiniIntentNet model file was not saved"
        assert len(c._kb.entries) >= 200, f"Expected >=200 encyclopedia entries, got {len(c._kb.entries)}"
        model_kb = os.path.getsize(mdp) / 1024.0
        mock_state = {
            "coins": 340,
            "flowers": 5,
            "fragments": 2,
            "energy": 88,
            "hunger": 74,
            "happiness": 95,
            "palette": "cyber",
            "costume": "pijama",
        }
        tests = [
            # La conversación real del usuario:
            ("hola martes", "saludo", None),
            ("bien bien, probandote", "probando", None),
            ("no nomas estoy viendo como funcionas, y si entiendes todo", "probando", None),
            ("aver, dime un chiste", "chiste", None),
            ("dime otro", "chiste (hilo)", None),
            ("jaja muy bueno", "risa", None),
            # Tolerancia a errores + seguimiento:
            ("como ezts?", "como_estas", None),
            ("si", "afirmacion", None),
            # Memoria y aprendizaje:
            ("me llamo Diego", "presentacion", None),
            ("como me llamo", "pregunta_nombre", None),
            ("recuerda que me encanta el cafe frio", "guardar_memoria", None),
            ("mi juego favorito es Terraria", "guardar_favorito", None),
            ("cual es mi juego favorito?", "consultar_favorito", None),
            ("que recuerdas de mi?", "memoria_consultar", None),
            ("cuando te diga protocolo rojo responde sistemas listos", "aprender_regla", None),
            ("protocolo rojo", "regla_aprendida", None),
            # Paso 3 — Utilidades, estado en vivo y acciones:
            ("cuanto es 25 * 4?", "calculadora", None),
            ("que hora es?", "hora", None),
            ("cuantas monedas tengo?", "consultar_economia", None),
            ("como estas de energia?", "consultar_estado", None),
            ("pon un temporizador de 5 minutos para revisar el cafe", "accion_temporizador", "set_timer"),
            ("cambia a paleta hielo", "accion_paleta", "set_palette"),
            ("ponte chiquito", "accion_tinymartes", "toggle_tiny"),
            ("activa baja gravedad", "accion_lowgrav", "toggle_low_grav"),
            ("haz el baile retro", "accion_retrodance", "retro_dance"),
            ("hazlo otra vez", "repetir_accion", "retro_dance"),
            ("sobredosis de cafe", "accion_coffeeover", "coffee_overdrive"),
            ("saca el avion rc", "accion_avion", "open_rc_plane"),
            ("abre tu cerebro", "accion_cerebro", "open_brain_hub"),
            # Paso 4 — Tareas / Pendientes + Enciclopedia Local + Auto-aprendizaje:
            ("apunta tarea: terminar sprites del avion", "tarea_agregar", None),
            ("agrega tarea revisar shaders", "tarea_agregar", None),
            ("que tareas tengo?", "tarea_listar", None),
            ("completa tarea 1", "tarea_completar", None),
            ("borra tarea 2", "tarea_borrar", None),
            ("abre mis tareas", "accion_tareas", "open_brain_hub"),
            ("que es un agujero negro?", "enciclopedia", None),
            ("para que sirve la ram?", "enciclopedia", None),
            ("hablame del ajolote", "enciclopedia", None),
            ("explicame que es python", "enciclopedia", None),
            ("como estudiar mejor?", "enciclopedia", None),
            ("aprende que quack8 es la consola retro de duckos", "aprender_conocimiento", None),
            ("que es quack8?", "enciclopedia", None),
            ("chao martes", "despedida", None),
            ("1", "desconocido", None),
            ("xyzzy qwerty blarg", "desconocido", None),
            ("no, me referia a dime un chiste", "correccion_aprendida", None),
        ]
        passed = 0
        for txt, exp_intent, exp_action in tests:
            rep, meta = c.responder(txt, return_meta=True, state=mock_state)
            ok_i = meta["intent"] == exp_intent or (exp_intent == "afirmacion" and "(seguimiento)" in meta["intent"])
            got_act = (meta.get("action") or {}).get("type")
            ok_a = (exp_action is None) or (got_act == exp_action)
            ok = ok_i and ok_a
            if ok:
                passed += 1
            mark = "OK" if ok else f"FAIL (exp={exp_intent}/{exp_action}, got={meta['intent']}/{got_act})"
            print(f"  [{mark}] '{txt}' -> {meta['intent']} ({meta['confidence']}) :: {rep}")

        # Verificar que tras la corrección, "xyzzy qwerty blarg" ahora clasifica como chiste!
        _, meta_corr = c.responder("xyzzy qwerty blarg", return_meta=True, state=mock_state)
        assert meta_corr["intent"] == "chiste", f"Correction learning failed: {meta_corr}"

        # Verificar helpers de reglas, tareas y persistencia
        assert c.delete_learned_rule("protocolo rojo") is True
        assert len(c.list_tasks()) == 1 and c.list_tasks()[0]["done"] is True
        saved = c.save_current_conversation(title="Prueba Paso 4")
        assert saved is not None
        c2 = CerebroMartes(mem_path=mp, conv_path=cp, model_path=mdp)
        assert c2.user_name == "Diego"
        assert c2.memory["favorites"]["juego"] == "Terraria"
        assert len(c2.list_tasks()) == 1
        assert len(c2.list_conversations()) == 1
        print(f"\nResultado: {passed}/{len(tests)} pruebas superadas + MiniIntentNet ({model_kb:.1f} KB) + corrección + tareas verificadas.")
        if passed != len(tests):
            sys.exit(1)


def _print_conversation(session):
    print(f"\n   📖 {session.get('title', 'Charla')}  [{session.get('saved_at', '')}]")
    print("   " + "─" * 54)
    for m in session.get("messages", []):
        who = "Tú" if m.get("role") == "user" else "Martes"
        print(f"   {who} > {m.get('text', '')}")
    print("   " + "─" * 54 + "\n")


def _run_cli():
    c = CerebroMartes()
    debug = False
    last_history = []
    print("🪐 Martes Cerebro (Paso 4) — Mini-red neuronal local + acciones + memoria + tareas")
    print("   Comandos: /debug, /memoria, /tareas, /guardar, /historial [N], /olvidar, /salir\n")
    while True:
        try:
            user = input("Tú > ").strip()
        except (EOFError, KeyboardInterrupt):
            saved = c.save_current_conversation()
            if saved:
                print(f"\n   [Conversación guardada: «{saved['title']}»]")
            print("Martes > Hasta pronto.")
            break
        if not user:
            continue
        cmd = user.lower()
        if cmd in ("/salir", "/exit", "/quit"):
            saved = c.save_current_conversation()
            if saved:
                print(f"   [Conversación guardada en martes_conversaciones.json: «{saved['title']}»]")
            print("Martes > Hasta pronto. Aquí estaré.")
            break
        if cmd == "/debug":
            debug = not debug
            print(f"   [debug {'ACTIVADO' if debug else 'DESACTIVADO'}]")
            continue
        if cmd == "/memoria":
            print(f"Martes > {c.get_memory_summary()}\n")
            continue
        if cmd == "/tareas":
            print(f"Martes > {c.format_tasks_summary()}\n")
            continue
        if cmd == "/guardar":
            saved = c.save_current_conversation()
            if saved:
                print(f"   [Guardada: «{saved['title']}» ({len(saved['messages']) // 2} turnos)]\n")
            else:
                print("   [Nada para guardar todavía.]\n")
            continue
        if cmd == "/historial" or cmd.startswith("/historial ") or cmd.startswith("/ver "):
            parts = cmd.split()
            sessions = c.list_conversations(limit=10)
            last_history = sessions
            if not sessions:
                print("   [Aún no hay conversaciones guardadas.]\n")
            elif len(parts) >= 2 and parts[1].isdigit():
                pick = int(parts[1])
                if 1 <= pick <= len(sessions):
                    _print_conversation(sessions[pick - 1])
                else:
                    print(f"   [Número fuera de rango: elige entre 1 y {len(sessions)}.]\n")
            else:
                print("   📚 Conversaciones guardadas:")
                for idx, s in enumerate(sessions, 1):
                    n_turns = len(s.get("messages", [])) // 2
                    print(f"     {idx}. [{s.get('saved_at', '')}] {s.get('title', 'Charla')} ({n_turns} turnos)")
                print("   (Escribe el número, ej. 1, o /historial 1 para leerla)\n")
            continue
        if last_history and user.isdigit():
            pick = int(user)
            if 1 <= pick <= len(last_history):
                _print_conversation(last_history[pick - 1])
                continue
        last_history = []
        if cmd == "/olvidar":
            c.reset_memory()
            print("   [Memoria personal reiniciada.]\n")
            continue
        reply, meta = c.responder(user, return_meta=True)
        if debug:
            act = meta.get("action")
            act_s = f" | action={act['type']}" if act else ""
            print(f"   [intent={meta['intent']} | conf={meta['confidence']}{act_s}]")
        print(f"Martes > {reply}\n")


if __name__ == "__main__":
    if "--test" in sys.argv:
        _run_self_test()
    else:
        _run_cli()
