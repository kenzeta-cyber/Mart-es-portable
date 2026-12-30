#!/usr/bin/env python3
"""
mini_martes.py - Mascota de Escritorio Inteligente "Martes" (Desktop Pet AI)
Edición Portable Independiente - 100% Local, Pixel Art animado con 4 paletas oficiales.
- Mirada direccional (arriba, abajo, izquierda, derecha, centro)
- Parpadeo natural y direccional
- Animación de concentración en 2 fases al pensar
- Reacción de sorpresa / alerta (!) al ser invocado con Ctrl+Alt+M
- Modo siesta por inactividad con ojos dormilones (v v) y Zzz flotantes
- Acrobacias y ocio: ¡Backflip autónomo/manual, Combo Doble Backflip alternante y Animación del Globo (inflado, flotación y ¡POP!)!
- 4 Paletas de color: Marte Ámbar, Verde Game Boy, Cyberpunk Oro y Hielo Glaciar (Ice Blue)
- Motor de personalidad autónomo y conexión opcional con Ollama
"""

import os
import sys
import math
import time
import datetime
import json
import random
import threading
import urllib.request
import ctypes
from ctypes import wintypes
import subprocess
import re
import tkinter as tk
from tkinter import messagebox

# Resolución de rutas (compatible con ejecución directa, PyInstaller y Nuitka .EXE)
IS_NUITKA = "__compiled__" in globals()
if getattr(sys, 'frozen', False):
    BASE_DIR = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
    EXE_DIR = os.path.dirname(sys.executable)
elif IS_NUITKA:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    EXE_DIR = os.path.dirname(os.path.abspath(sys.argv[0]))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    EXE_DIR = BASE_DIR

# Buscar assets empaquetados o junto al ejecutable
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
if not os.path.exists(ASSETS_DIR):
    ASSETS_DIR = os.path.join(EXE_DIR, "assets")

# Configuración del modelo local Ollama (opcional)
OLLAMA_API_URL = "http://127.0.0.1:11434/api/chat"
MODEL_NAME = "mart-es:latest"

# ----------------------------------------------------
# CONFIGURACIÓN DE VERSIÓN Y AUTO-UPDATER (GITHUB)
# ----------------------------------------------------
APP_VERSION = "1.5.1"
DEV_DEBUG = False  # Cambiar a False antes de publicar versión pública en GitHub
GITHUB_USER = "kenzeta-cyber"   # <- Nombre de usuario en GitHub
GITHUB_REPO = "mart-es-portable"  # <- Nombre del repositorio en GitHub
UPDATE_CHECK_URL = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/main/version.json"

# ----------------------------------------------------
# CARPETA FIJA DE GUARDADO (%APPDATA%\MartesMini) Y AUTO-RECUPERACIÓN
# ----------------------------------------------------
_SAVE_FILES_TO_MIGRATE = (
    "martes_registro_flores.json",
    "martes_config.json",
    "config.json",
    "martes_memory.json",
    "martes_peluches.json",
    "martes_cerebro_mem.json",
    "martes_conversaciones.json",
    "martes_cerebro_model.json",
)

def _score_save_file(path):
    """Calcula un puntaje de progreso para distinguir una partida real de una recién creada."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            return 0
        sat = d.get("satellite_data", {})
        stats = d.get("stats", {})
        return (
            int(d.get("mart_coins", 0))
            + len(d.get("harvested_flowers", [])) * 20
            + len(d.get("unlocked_achievements", [])) * 100
            + len(d.get("trading_cards", [])) * 100
            + len(d.get("inventory", {})) * 30
            + (sum(1 for _, v in sat.items() if v) * 25 if isinstance(sat, dict) else 0)
            + (int(stats.get("total_clicks", 0)) + int(stats.get("total_coins_earned", 0)) if isinstance(stats, dict) else 0)
        )
    except Exception:
        return 0

def _auto_recover_previous_saves(data_dir, exe_dir, extra_roots=None):
    """Busca automáticamente una partida anterior de Martes y la copia a data_dir sin perder datos."""
    import shutil as _shutil
    os.makedirs(data_dir, exist_ok=True)
    target_save = os.path.join(data_dir, "martes_registro_flores.json")
    current_score = _score_save_file(target_save) if os.path.exists(target_save) else -1
    # Si ya existe una partida real con progreso en DATA_DIR, no sobrescribir nunca
    if current_score > 0:
        return None

    data_real = os.path.realpath(data_dir)
    candidates = []
    seen_dirs = set()

    def _add_dir(dpath):
        if not dpath or not os.path.isdir(dpath):
            return
        try:
            rp = os.path.realpath(dpath)
        except Exception:
            return
        if rp == data_real or rp in seen_dirs:
            return
        seen_dirs.add(rp)
        sf = os.path.join(dpath, "martes_registro_flores.json")
        if os.path.isfile(sf):
            sc = _score_save_file(sf)
            try:
                mt = os.path.getmtime(sf)
            except Exception:
                mt = 0.0
            candidates.append((sc, mt, dpath))

    # 1) Carpeta actual y su padre / hermanos (ej. Downloads/Martes-Mini-Portable*)
    _add_dir(exe_dir)
    parent_exe = os.path.dirname(exe_dir)
    search_roots = [parent_exe]
    if extra_roots is not None:
        search_roots.extend(extra_roots)
    else:
        home = os.path.expanduser("~")
        for sub in ("Downloads", "Descargas", "Desktop", "Escritorio", "Documents", "Documentos"):
            search_roots.append(os.path.join(home, sub))

    for root in search_roots:
        if not root or not os.path.isdir(root):
            continue
        _add_dir(root)
        try:
            with os.scandir(root) as it:
                for entry in it:
                    if not entry.is_dir(follow_symlinks=False):
                        continue
                    _add_dir(entry.path)
                    # Un nivel extra solo en carpetas cuyo nombre mencione Martes
                    if "martes" in entry.name.lower() or "mart-es" in entry.name.lower():
                        try:
                            with os.scandir(entry.path) as sub_it:
                                for sub_e in sub_it:
                                    if sub_e.is_dir(follow_symlinks=False):
                                        _add_dir(sub_e.path)
                        except Exception:
                            pass
        except Exception:
            pass

    if not candidates:
        return None
    candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
    best_score, _, best_dir = candidates[0]
    if best_score <= max(0, current_score):
        return None

    for fname in _SAVE_FILES_TO_MIGRATE:
        src = os.path.join(best_dir, fname)
        dst = os.path.join(data_dir, fname)
        if os.path.isfile(src):
            try:
                _shutil.copy2(src, dst)
            except Exception:
                pass

    # Copiar carpeta peluches/ si existe en la carpeta recuperada
    src_plush = os.path.join(best_dir, "peluches")
    dst_plush = os.path.join(data_dir, "peluches")
    if os.path.isdir(src_plush):
        try:
            os.makedirs(dst_plush, exist_ok=True)
            for fn in os.listdir(src_plush):
                sp = os.path.join(src_plush, fn)
                dp = os.path.join(dst_plush, fn)
                if os.path.isfile(sp) and not os.path.exists(dp):
                    _shutil.copy2(sp, dp)
        except Exception:
            pass
    return best_dir

if DEV_DEBUG:
    DATA_DIR = EXE_DIR
    RECOVERED_SAVE_FROM = None
else:
    if os.name == 'nt':
        DATA_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "MartesMini")
    else:
        DATA_DIR = os.path.join(os.path.expanduser("~"), ".martes_mini")
    try:
        RECOVERED_SAVE_FROM = _auto_recover_previous_saves(DATA_DIR, EXE_DIR)
    except Exception:
        DATA_DIR = EXE_DIR
        RECOVERED_SAVE_FROM = None

# ----------------------------------------------------
# OBTENER POSICIÓN GLOBAL DEL RATÓN EN WINDOWS
# ----------------------------------------------------
def apply_x11_sprite_mask(*args, **kwargs):
    return False

def get_mouse_pos():
    if os.name == 'nt':
        pt = wintypes.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y
    return 0, 0

# ----------------------------------------------------
# TEMAS DE PALETAS DISPONIBLES (4 PALETAS OFICIALES)
# ----------------------------------------------------
PALETTE_THEMES = {
    "marte": {
        "name": "Marte Ámbar (Terracota)",
        "bg": "#1e0f0a",
        "border": "#d68e49",
        "text": "#f7e7c6",
        "accent": "#ff7b00",
        "input_bg": "#120805"
    },
    "verde": {
        "name": "Verde Clásico (Retro Game Boy)",
        "bg": "#081820",
        "border": "#346856",
        "text": "#e0f8d0",
        "accent": "#88c070",
        "input_bg": "#040c10"
    },
    "cyber": {
        "name": "Cyberpunk (Oro & Oliva)",
        "bg": "#0c0e0b",
        "border": "#424a3c",
        "text": "#f9d75c",
        "accent": "#f9d75c",
        "input_bg": "#090c07"
    },
    "hielo": {
        "name": "Hielo Glaciar (Ice Blue)",
        "bg": "#07131b",
        "border": "#2a6f97",
        "text": "#d0f4ff",
        "accent": "#61a5c2",
        "input_bg": "#040b10"
    }
}

# ----------------------------------------------------
# FRASES PREVIAS AL SUEÑO (RETO v1.0.4)
# ----------------------------------------------------
SLEEPY_PHRASES = [
    "Me echaré un sueñito... zzz 😴",
    "Ufff, qué sueño... me voy a dormir un ratito. 🥱",
    "Modo ahorro de energía marciana activado... zzz 🪐",
    "Bostezo estelar... a descansar los párpados. 🌙",
    "Me echaré una siestita marciana... zzz ✨",
    "Mis baterías necesitan recarga... hasta luego. 💤",
    "Hora de soñar con cráteres y estrellas... zzz 🌠",
    "Un sueñito rápido no le hace mal a ningún marciano... zzz 🛌",
    "Cerrando compuertas ópticas... a dormir un ratito. 🌌"
]

class MiniMartesPet:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Martes Pet")
        self.root.attributes("-topmost", True)
        self.root.overrideredirect(True)
        
        # Color transparente para Windows
        self.trans_color = "#010101"
        self.root.config(bg=self.trans_color)
        try:
            self.root.attributes("-transparentcolor", self.trans_color)
        except Exception:
            pass

        # Dimensiones del sprite (100x130 px para albergar Martes y el Globo)
        self.sprite_w = 100
        self.sprite_h = 130
        self.padding = 4
        self.win_w = self.sprite_w + self.padding * 2
        self.win_h = self.sprite_h + self.padding * 2

        # Dimensiones de pantalla
        self.screen_w = self.root.winfo_screenwidth()
        self.screen_h = self.root.winfo_screenheight()

        # Posición inicial (esquina inferior derecha)
        self.pos_x = float(self.screen_w - self.win_w - 60)
        self.pos_y = float(self.screen_h - self.win_h - 100)

        # Configuración de paleta actual
        # Cargar configuración de usuario
        self.settings = self._load_settings()
        self._apply_settings()

        # Enrutar winsound para respetar silencio/mute global
        self._orig_beep = None
        try:
            import winsound
            self._orig_beep = winsound.Beep
            def safe_beep(freq, duration):
                if self.settings.get("sound_enabled", True) and self._orig_beep:
                    try:
                        self._orig_beep(int(freq), int(duration))
                    except Exception:
                        pass
            winsound.Beep = safe_beep
        except Exception:
            pass

        self.current_palette = "marte"
        self.frames = {}
        self._load_sprites()
        self._sync_desktop_shop_widget()
        self._sync_orbital_satellite()
        self._sync_plush_bed()
        self._sync_plush_companion()
        self._update_movement_indicator()

        # Icono oficial de la ventana
        ico_path = os.path.join(ASSETS_DIR, "martes.ico")
        if os.name == 'nt' and os.path.exists(ico_path):
            try:
                self.root.iconbitmap(ico_path)
            except Exception:
                pass
        else:
            png_ico = os.path.join(ASSETS_DIR, "martes_logo_256.png")
            if not os.path.exists(png_ico):
                png_ico = os.path.join(ASSETS_DIR, "marte_center.png")
            if os.path.exists(png_ico):
                try:
                    self._app_icon_img = tk.PhotoImage(file=png_ico)
                    self.root.iconphoto(True, self._app_icon_img)
                except Exception:
                    pass

        # Verificación silenciosa de actualizaciones en segundo plano tras 3s
        self.root.after(3000, self.check_for_updates_silent)
        if RECOVERED_SAVE_FROM:
            self.root.after(1400, lambda: self.show_speech_bubble("✨ ¡Recuperé tu partida anterior automáticamente!", duration_ms=4500))

        # Estado del personaje
        self.current_dir = "center"
        self.is_wandering = True
        self.speed = 1.6
        self.vx = 0.0
        self.vy = 0.0
        self.proximity_radius = 220.0
        self.tick_count = 0
        self.bob_phase = 0.0

        # Sistema de "Vida"
        self.is_blinking = False
        self.blink_countdown = random.randint(70, 160)
        self.blink_duration = 0

        self.alert_duration = 0

        self.is_thinking = False
        self.thinking_timer = 0

        self.is_sleeping = False
        self.last_activity_time = time.time()
        self.last_mouse_pos = get_mouse_pos()
        self.inactivity_sleep_delay = 90.0
        self.zzz_items = []

        self.hop_offset = 0.0
        self.hop_vel = 0.0

        # Sistema de Animaciones de Intermedio (Idle Flavor / Backflip)
        self.is_doing_backflip = False
        self.backflip_tick = 0
        self.backflip_total_ticks = 32
        self.backflip_sprite = "center"
        self.backflip_dir_x = -1.0
        self.idle_flavor_countdown = random.randint(550, 1200)

        # Contador y sistema de Doble Backflip alternante
        self.backflip_counter = 0
        self.backflip_threshold = random.randint(3, 5)
        self.is_double_backflip = False
        self.double_flip_style = 1  # 1 = Combo x2 encadenado, 2 = Mega salto 720° en el aire
        self.double_flip_phase = 1  # Fase 1 o 2 para Estilo 1

        # Sistema de Animación de Globo (Idle Flavor 2)
        self.is_doing_balloon = False
        self.balloon_tick = 0
        self.balloon_sprite = "center"
        self.next_idle_flavor = "balloon"  # Rota entre "balloon", "dance" y "backflip"

        # Sistema de Baile Marciano (Danza de Martes - Reto v1.0.3)
        self.is_dancing = False
        self.dance_tick = 0
        self.dance_total_ticks = 0
        self.dance_sprite = "center"

        # Sistema de Pre-Sueño y Burbujas de Diálogo (Reto v1.0.4)
        self.is_getting_sleepy = False
        self.bubble_window = None

        # Sistema de Comando Dado Offline (Reto v1.0.4)
        self.is_rolling_dice = False
        self.dice_tick = 0
        self.dice_total_ticks = 0
        self.dice_result = 1
        self.dice_sprite = "center"

        # Sistema de Comando Flor Offline (Reto v1.0.4)
        self.is_watering_flower = False
        
        # Sistema de Animación de Burbujas (Reto v1.0.5)
        self.is_blowing_bubbles = False
        self.bubble_tick = 0
        self.bubble_total_ticks = 0
        self.bubble_sprite = "center"
        self.flower_tick = 0
        self.flower_total_ticks = 0
        self.flower_sprite = "center"

        # Sistema de Animación de Café con Pijama (v1.1.0)
        self.is_drinking_coffee = False
        self.coffee_tick = 0
        self.coffee_total_ticks = 145
        self.coffee_sprite = "pijama_coffee_0"

        # Sistema de Animación de Susto Calabaza (v1.1.0)
        self.is_doing_calabaza_boo = False
        self.calabaza_tick = 0
        self.calabaza_total_ticks = 148
        self.calabaza_sprite = "calabaza_boo_0"

        # Modos y animaciones desbloqueables por códigos secretos (v1.4.0)
        self.is_coffee_overdrive = False
        self.coffee_over_tick = 0
        self.coffee_over_sprite = "pijama_coffee_0"
        self.coffee_hyper_until = 0.0
        self._coffee_crash_pending = False
        self.tiny_mode_active = False
        self._tiny_frames_cache = {}
        self.low_grav_active = False
        self.low_grav_fall_vy = 0.0
        self.low_grav_fall_target_y = None
        self.is_retro_dancing = False
        self.retro_dance_tick = 0
        self.retro_dance_sprite = "dance_0"
        self.retro_note_items = []

        self._pending_sell_rewards = []
        self._pending_buy_boxes = []
        self.walk_target = None
        self.perched_target = None
        self.perch_offset_x = 40

        # Temporizadores de IA de movimiento
        self.wander_timer = 0
        self.idle_pause_timer = 0

        # Arrastre con ratón
        self.drag_start_x = 0
        self.drag_start_y = 0
        self.is_dragging = False
        self.has_dragged = False
        self.walk_target = None
        self.perched_target = None

        # Diálogo y preguntas
        self.dialog_window = None

        # Canvas para el sprite
        self.canvas = tk.Canvas(
            self.root,
            width=self.win_w,
            height=self.win_h,
            bg=self.trans_color,
            highlightthickness=0
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.sprite_item = self.canvas.create_image(
            self.win_w // 2,
            self.win_h // 2,
            image=self.frames[self.current_palette]["center"]
        )
        init_b = self.badge_frames.get("walk")
        self.move_badge_img = self.canvas.create_image(84, 52, image=init_b) if init_b else self.canvas.create_text(84, 52, text="▶", font=("Consolas", 9, "bold"), fill="#88ff88")

        # Eventos del ratón sobre Martes
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Double-Button-1>", self._on_double_click)
        self.canvas.bind("<Button-3>", self._show_context_menu)

        # Menú contextual de clic derecho
        self._build_context_menu()

        # Iniciar oyente de atajo global de teclado (Ctrl + Alt + M)
        self._start_global_hotkey()

        # Restaurar modos secretos activos (TINYMARTES / LOWGRAV)
        try:
            d_modes = self._load_economy_data()
            s_modes = self._ensure_satellite_fleet(d_modes)
            if s_modes.get("tiny_martes_active"):
                self.toggle_tiny_martes(force=True, silent=True)
            if s_modes.get("low_grav_active"):
                self.low_grav_active = True
        except Exception:
            pass

        # Posicionar ventana inicial
        self._update_window_pos()

        if DEV_DEBUG:
            self.root.bind_all("<F12>", lambda e: self.open_dev_debug_menu())
            self._f12_prev = False

        # Iniciar ciclo de actualización
        self._update_loop()

    def _load_sprites(self):
        sprite_names = [
            "center", "up", "down", "left", "right",
            "blink_center", "blink_up", "blink_down", "blink_left", "blink_right",
            "thinking_1", "thinking_2", "alert", "sleep",
            "flip_45", "flip_90", "flip_135", "flip_180", "flip_225", "flip_270", "flip_315",
            "balloon_0", "balloon_1", "balloon_2", "balloon_3", "balloon_4",
            "balloon_5", "balloon_6", "balloon_7", "balloon_8",
            "dance_0", "dance_1", "dance_2", "dance_3",
            "dice_throw_0", "dice_throw_1", "dice_throw_2",
            "dice_mix_0", "dice_mix_1", "dice_result",
            "flower_0", "flower_1", "flower_2", "flower_3", "flower_4", "flower_5", "flower_6",
            "pijama_center", "pijama_up", "pijama_down", "pijama_left", "pijama_right", "pijama_sleep",
            "calabaza_center", "calabaza_up", "calabaza_down", "calabaza_left", "calabaza_right", "calabaza_sleep",
            "bubble_0", "bubble_1", "bubble_2", "bubble_3", "bubble_4", "bubble_5", "bubble_6",
            "pijama_coffee_0", "pijama_coffee_1", "pijama_coffee_2", "pijama_coffee_3", "pijama_coffee_4", "pijama_coffee_5", "pijama_coffee_6",
            "calabaza_boo_0", "calabaza_boo_1", "calabaza_boo_2", "calabaza_boo_3", "calabaza_boo_4",
            "calabaza_boo_5", "calabaza_boo_6", "calabaza_boo_7", "calabaza_boo_8", "calabaza_boo_9",
            "bug_sprite",
            "desktop_shop",
            "rocket_idle", "rocket_fire", "delivery_box",
            "bopit_jump", "bopit_idle", "bopit_gira", "bopit_tira", "bopit_pulsa",
            "sat_1", "sat_2", "sat_3", "sat_4",
            "radio_0", "radio_1", "radio_2", "radio_3", "radio_4", "radio_5",
            "radio_broken", "radio_mid"
        ]
        for pal in ["marte", "verde", "cyber", "hielo"]:
            self.frames[pal] = {}
            for name in sprite_names:
                path = os.path.join(ASSETS_DIR, f"{pal}_{name}.png")
                if os.path.exists(path):
                    self.frames[pal][name] = tk.PhotoImage(file=path)
                else:
                    if "center" in self.frames[pal]:
                        self.frames[pal][name] = self.frames[pal]["center"]
        self.portal_frames = {}
        self.badge_frames = {}
        for bk, bfile in [("walk", "badge_walk.png"), ("still", "badge_still.png")]:
            bp = os.path.join(ASSETS_DIR, bfile)
            if os.path.exists(bp):
                self.badge_frames[bk] = tk.PhotoImage(file=bp)
        for pk, pfile in [("launch", "portal_launch.png"), ("receive", "portal_receive.png")]:
            pp = os.path.join(ASSETS_DIR, pfile)
            if os.path.exists(pp):
                self.portal_frames[pk] = tk.PhotoImage(file=pp)
        self.solar_frames = {}
        for sk, sfile in [
            ("sun", "solar_sun.png"),
            ("panel_45", "solar_panel_45.png"),
            ("panel_flat", "solar_panel_flat.png"),
            ("panel_left_45", "solar_panel_left_45.png"),
            ("panel_right_22", "solar_panel_right_22.png"),
            ("panel_left_22", "solar_panel_left_22.png"),
            ("panel_right_65", "solar_panel_right_65_v2.png"),
            ("panel_left_65", "solar_panel_left_65_v2.png"),
            ("panel_flat_red", "solar_panel_flat_red.png"),
            ("panel_45_red", "solar_panel_45_red.png"),
            ("panel_left_45_red", "solar_panel_left_45_red.png"),
            ("panel_right_22_red", "solar_panel_right_22_red.png"),
            ("panel_left_22_red", "solar_panel_left_22_red.png"),
            ("panel_right_65_red", "solar_panel_right_65_v2_red.png"),
            ("panel_left_65_red", "solar_panel_left_65_v2_red.png"),
        ]:
            sp = os.path.join(ASSETS_DIR, sfile)
            if os.path.exists(sp):
                self.solar_frames[sk] = tk.PhotoImage(file=sp)
        self.antenna_frames = {}
        for ak, afile in [("red", "antenna_red.png"), ("yellow", "antenna_yellow.png"), ("green", "antenna_green.png")]:
            ap = os.path.join(ASSETS_DIR, afile)
            if os.path.exists(ap):
                self.antenna_frames[ak] = tk.PhotoImage(file=ap)
        self.core_frames = {}
        for ck, cfile in [
            ("idle", "ai_core.png"),
            ("hit", "ai_core_hit.png"),
            ("bug_red", "core_bug_red.png"),
            ("bug_yellow", "core_bug_yellow.png"),
            ("bug_purple", "core_bug_purple.png"),
        ]:
            cp = os.path.join(ASSETS_DIR, cfile)
            if os.path.exists(cp):
                self.core_frames[ck] = tk.PhotoImage(file=cp)

    def open_settings_dialog(self):
        """Abre la ventana retro de Configuración y Preferencias de Martes."""
        if hasattr(self, 'settings_window') and self.settings_window and self.settings_window.winfo_exists():
            self.settings_window.lift()
            self.settings_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        cfg_w = tk.Toplevel(self.root)
        self.settings_window = cfg_w
        cfg_w.title("Configuración de Martes")
        cfg_w.attributes("-topmost", True)
        cfg_w.overrideredirect(True)
        cfg_w.config(bg=theme["border"])

        ico_path = os.path.join(ASSETS_DIR, "martes.ico")
        if os.path.exists(ico_path):
            try: cfg_w.iconbitmap(ico_path)
            except Exception: pass

        pw, ph = 430, 560
        px = int(self.pos_x + (self.win_w / 2) - (pw / 2))
        py = int(self.pos_y - ph - 10)
        if py < 10:
            py = int(self.pos_y + self.win_h + 10)
        px = max(10, min(px, self.screen_w - pw - 10))
        cfg_w.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(event):
            cfg_w._drag_start_x = event.x
            cfg_w._drag_start_y = event.y
        def do_drag(event):
            dx = event.x - cfg_w._drag_start_x
            dy = event.y - cfg_w._drag_start_y
            cfg_w.geometry(f"+{cfg_w.winfo_x() + dx}+{cfg_w.winfo_y() + dy}")

        inner = tk.Frame(cfg_w, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        # Encabezado draggable
        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        top_f.bind("<Button-1>", start_drag)
        top_f.bind("<B1-Motion>", do_drag)

        title_lbl = tk.Label(top_f, text="⚙️ CONFIGURACIÓN Y AJUSTES 🛠️", font=("Consolas", 10, "bold"), fg=theme["accent"], bg=theme["bg"])
        title_lbl.pack(side=tk.LEFT)
        title_lbl.bind("<Button-1>", start_drag)
        title_lbl.bind("<B1-Motion>", do_drag)

        close_btn = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        close_btn.pack(side=tk.RIGHT)
        close_btn.bind("<Button-1>", lambda e: cfg_w.destroy())

        # Contenedor scrolleable
        container = tk.Frame(inner, bg=theme["bg"])
        container.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 6))

        canvas = tk.Canvas(container, bg=theme["input_bg"], highlightthickness=1, highlightbackground=theme["border"])
        scrollbar = tk.Scrollbar(container, orient="vertical", command=canvas.yview, bg=theme["bg"])
        content = tk.Frame(canvas, bg=theme["input_bg"])

        content.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas_win = canvas.create_window((0, 0), window=content, anchor="nw")

        def on_canvas_configure(event):
            canvas.itemconfig(canvas_win, width=event.width)
        canvas.bind("<Configure>", on_canvas_configure)

        canvas.configure(xscrollcommand=None, yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def on_mousewheel(event):
            if canvas.winfo_exists():
                canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        canvas.bind_all("<MouseWheel>", on_mousewheel)
        cfg_w.bind("<Destroy>", lambda e: canvas.unbind_all("<MouseWheel>") if e.widget == cfg_w else None)

        # Copia de trabajo de las opciones actuales
        current_cfg = json.loads(json.dumps(self.settings))

        def refresh_ui():
            for widget in content.winfo_children():
                widget.destroy()
            build_controls()
            content.update_idletasks()
            canvas.configure(scrollregion=canvas.bbox("all"))

        def toggle_sound():
            current_cfg["sound_enabled"] = not current_cfg.get("sound_enabled", True)
            if current_cfg["sound_enabled"] and self._orig_beep:
                try: self._orig_beep(1046, 70)
                except Exception: pass
            refresh_ui()

        def toggle_idle_anims():
            current_cfg["idle_anims_enabled"] = not current_cfg.get("idle_anims_enabled", True)
            refresh_ui()

        def set_idle_freq(freq_val):
            current_cfg["idle_frequency"] = freq_val
            refresh_ui()

        def toggle_trick(trick_k):
            tricks = current_cfg.setdefault("enabled_tricks", {})
            tricks[trick_k] = not tricks.get(trick_k, True)
            refresh_ui()

        def set_speed(speed_val):
            current_cfg["speed"] = speed_val
            refresh_ui()

        def set_sleep_delay(delay_val):
            current_cfg["auto_sleep_delay"] = delay_val
            refresh_ui()

        def toggle_bubbles():
            current_cfg["speech_bubbles"] = not current_cfg.get("speech_bubbles", True)
            refresh_ui()

        def build_controls():
            # ---------------------------------------------
            # SECCIÓN 1: SONIDO Y CHIPTUNE
            # ---------------------------------------------
            s1 = tk.LabelFrame(content, text=" 🔊 SONIDO Y EFECTOS CHIPTUNE ", font=("Consolas", 8, "bold"),
                               fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
            s1.pack(fill=tk.X, padx=6, pady=4)

            snd_on = current_cfg.get("sound_enabled", True)
            snd_txt = "🔊 Sonidos: ACTIVADOS (Chiptune)" if snd_on else "🔇 Sonidos: SILENCIADOS (Mute)"
            snd_bg = "#346856" if snd_on else "#1e0f0a"
            snd_fg = "#ffffff" if snd_on else theme["border"]

            tk.Button(s1, text=snd_txt, font=("Consolas", 8, "bold"), bg=snd_bg, fg=snd_fg,
                      bd=1, relief="solid", cursor="hand2", padx=8, pady=3,
                      command=toggle_sound).pack(fill=tk.X, padx=6, pady=4)
            tk.Label(s1, text="Activa o silencia todos los beeps, saltos y melodías retro.",
                     font=("Consolas", 6), fg=theme["text"], bg=theme["input_bg"]).pack(anchor="w", padx=8, pady=(0, 4))

            # ---------------------------------------------
            # SECCIÓN 2: ANIMACIONES AUTÓNOMAS
            # ---------------------------------------------
            s2 = tk.LabelFrame(content, text=" 🎭 ANIMACIONES AUTÓNOMAS EN REPOSO ", font=("Consolas", 8, "bold"),
                               fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
            s2.pack(fill=tk.X, padx=6, pady=4)

            idle_on = current_cfg.get("idle_anims_enabled", True)
            idle_txt = "✅ Trucos Autónomos: ACTIVADOS" if idle_on else "❌ Trucos Autónomos: DESACTIVADOS"
            idle_bg = "#346856" if idle_on else "#1e0f0a"
            idle_fg = "#ffffff" if idle_on else theme["border"]

            tk.Button(s2, text=idle_txt, font=("Consolas", 8, "bold"), bg=idle_bg, fg=idle_fg,
                      bd=1, relief="solid", cursor="hand2", padx=8, pady=2,
                      command=toggle_idle_anims).pack(fill=tk.X, padx=6, pady=3)

            if idle_on:
                # Frecuencia
                tk.Label(s2, text="Frecuencia con la que hace trucos:", font=("Consolas", 7, "bold"),
                         fg=theme["text"], bg=theme["input_bg"]).pack(anchor="w", padx=8, pady=(3, 1))

                freq_f = tk.Frame(s2, bg=theme["input_bg"])
                freq_f.pack(fill=tk.X, padx=6, pady=2)
                cur_freq = current_cfg.get("idle_frequency", "normal")

                for f_k, f_lbl in [("alta", "Frecuente (~15s)"), ("normal", "Normal (~35s)"), ("baja", "Rara vez (~1.5m)")]:
                    is_cur = cur_freq == f_k
                    b_bg = theme["accent"] if is_cur else theme["bg"]
                    b_fg = "#000000" if is_cur else theme["text"]
                    tk.Button(freq_f, text=f_lbl, font=("Consolas", 6, "bold" if is_cur else "normal"),
                              bg=b_bg, fg=b_fg, bd=1, relief="solid", cursor="hand2", padx=3, pady=2,
                              command=lambda k=f_k: set_idle_freq(k)).pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

                # Trucos permitidos
                tk.Label(s2, text="Trucos individuales habilitados:", font=("Consolas", 7, "bold"),
                         fg=theme["text"], bg=theme["input_bg"]).pack(anchor="w", padx=8, pady=(4, 1))

                tricks = current_cfg.get("enabled_tricks", {})
                trick_rows = [
                    ("bubbles", "🫧 Burbujas"),
                    ("balloon", "🎈 Inflar Globo"),
                    ("dance", "💃 Danza"),
                    ("backflip", "🤸 Backflip"),
                    ("coffee", "☕ Café (Pijama)"),
                    ("calabaza_boo", "🎃 Susto Calabaza")
                ]
                tricks_grid = tk.Frame(s2, bg=theme["input_bg"])
                tricks_grid.pack(fill=tk.X, padx=6, pady=2)

                for idx, (tk_key, tk_name) in enumerate(trick_rows):
                    is_en = tricks.get(tk_key, True)
                    b_bg = "#346856" if is_en else theme["bg"]
                    b_fg = "#ffffff" if is_en else theme["border"]
                    tk.Button(tricks_grid, text=f"{tk_name}: {'SÍ' if is_en else 'NO'}",
                              font=("Consolas", 6, "bold"), bg=b_bg, fg=b_fg, bd=1, relief="solid",
                              cursor="hand2", padx=2, pady=2,
                              command=lambda k=tk_key: toggle_trick(k)).pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=1)

            # ---------------------------------------------
            # SECCIÓN 3: MOVIMIENTO Y SIESTA
            # ---------------------------------------------
            s3 = tk.LabelFrame(content, text=" 🐾 MOVIMIENTO Y SIESTA POR INACTIVIDAD ", font=("Consolas", 8, "bold"),
                               fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
            s3.pack(fill=tk.X, padx=6, pady=4)

            # Velocidad de paseo
            tk.Label(s3, text="Velocidad al caminar:", font=("Consolas", 7, "bold"),
                     fg=theme["text"], bg=theme["input_bg"]).pack(anchor="w", padx=8, pady=(2, 1))
            spd_f = tk.Frame(s3, bg=theme["input_bg"])
            spd_f.pack(fill=tk.X, padx=6, pady=2)
            cur_spd = float(current_cfg.get("speed", 1.6))

            for spd_val, spd_lbl in [(1.0, "🚶 Tranquilo (1x)"), (1.6, "🐾 Normal (1.6x)"), (2.4, "⚡ Rápido (2.4x)")]:
                is_sel = abs(cur_spd - spd_val) < 0.1
                b_bg = theme["accent"] if is_sel else theme["bg"]
                b_fg = "#000000" if is_sel else theme["text"]
                tk.Button(spd_f, text=spd_lbl, font=("Consolas", 6, "bold" if is_sel else "normal"),
                          bg=b_bg, fg=b_fg, bd=1, relief="solid", cursor="hand2", padx=2, pady=2,
                          command=lambda v=spd_val: set_speed(v)).pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

            # Indicador visual de Paseo / Quieto
            mi_on = current_cfg.get("movement_indicator", True)
            def toggle_mi():
                current_cfg["movement_indicator"] = not current_cfg.get("movement_indicator", True)
                refresh_ui()
            tk.Button(s3, text=f"🐾 Indicador Visual (Quieto / Paseo): {'SÍ' if mi_on else 'NO'}",
                      font=("Consolas", 7, "bold"),
                      bg="#346856" if mi_on else theme["bg"], fg="#ffffff" if mi_on else theme["border"],
                      bd=1, relief="solid", cursor="hand2", pady=3,
                      command=toggle_mi).pack(fill=tk.X, padx=6, pady=(4, 2))

            # Tiempo de siesta
            tk.Label(s3, text="Tiempo de inactividad antes de dormir:", font=("Consolas", 7, "bold"),
                     fg=theme["text"], bg=theme["input_bg"]).pack(anchor="w", padx=8, pady=(4, 1))
            sleep_f = tk.Frame(s3, bg=theme["input_bg"])
            sleep_f.pack(fill=tk.X, padx=6, pady=2)
            cur_sleep = float(current_cfg.get("auto_sleep_delay", 90.0))

            for s_val, s_lbl in [(60.0, "1 min"), (120.0, "2 min"), (300.0, "5 min"), (9999999.0, "Nunca")]:
                is_sel = (s_val > 99999 and cur_sleep > 99999) or abs(cur_sleep - s_val) < 1.0
                b_bg = theme["accent"] if is_sel else theme["bg"]
                b_fg = "#000000" if is_sel else theme["text"]
                tk.Button(sleep_f, text=s_lbl, font=("Consolas", 6, "bold" if is_sel else "normal"),
                          bg=b_bg, fg=b_fg, bd=1, relief="solid", cursor="hand2", padx=2, pady=2,
                          command=lambda v=s_val: set_sleep_delay(v)).pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

            # ---------------------------------------------
            # SECCIÓN 4: BURBUJAS Y DIÁLOGOS
            # ---------------------------------------------
            s4 = tk.LabelFrame(content, text=" 💬 DIÁLOGOS Y NOTIFICACIONES ", font=("Consolas", 8, "bold"),
                               fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
            s4.pack(fill=tk.X, padx=6, pady=4)

            bub_on = current_cfg.get("speech_bubbles", True)
            bub_txt = "💬 Burbujas de Texto: ACTIVADAS" if bub_on else "💬 Burbujas de Texto: DESACTIVADAS"
            bub_bg = "#346856" if bub_on else "#1e0f0a"
            bub_fg = "#ffffff" if bub_on else theme["border"]

            tk.Button(s4, text=bub_txt, font=("Consolas", 8, "bold"), bg=bub_bg, fg=bub_fg,
                      bd=1, relief="solid", cursor="hand2", padx=8, pady=2,
                      command=toggle_bubbles).pack(fill=tk.X, padx=6, pady=3)

            test_btn = tk.Button(s4, text="🧪 Probar Burbuja y Sonido", font=("Consolas", 7, "bold"),
                                 bg=theme["bg"], fg=theme["accent"], bd=1, relief="solid", cursor="hand2",
                                 command=lambda: [self.do_hop(height=-8.0), self.show_speech_bubble("¡Probando ajustes de Martes! 🤖✨", duration_ms=3000)])
            test_btn.pack(anchor="w", padx=6, pady=(1, 4))

            # ---------------------------------------------
            # SECCIÓN 5: TIENDA DE ESCRITORIO (WIDGET)
            # ---------------------------------------------
            s5 = tk.LabelFrame(content, text=" 🏪 WIDGET DE TIENDA EN ESCRITORIO ", font=("Consolas", 8, "bold"),
                               fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
            s5.pack(fill=tk.X, padx=6, pady=4)

            dshop_on = current_cfg.get("desktop_shop_enabled", False)
            def toggle_dshop():
                current_cfg["desktop_shop_enabled"] = not current_cfg.get("desktop_shop_enabled", False)
                refresh_ui()

            tk.Button(s5, text=f"🏪 Mostrar Tienda en Escritorio: {'SÍ' if dshop_on else 'NO'}",
                      font=("Consolas", 8, "bold"),
                      bg="#346856" if dshop_on else theme["bg"], fg="#ffffff" if dshop_on else theme["border"],
                      bd=1, relief="solid", cursor="hand2", pady=4,
                      command=toggle_dshop).pack(fill=tk.X, padx=6, pady=(4, 2))
            tk.Label(s5, text="Muestra un puesto móvil; haz doble clic en él para abrir Mart-Mart.",
                     font=("Consolas", 6), fg=theme["text"], bg=theme["input_bg"]).pack(anchor="w", padx=8, pady=(0, 4))

            pin_on = current_cfg.get("pin_desktop_objects", False)
            def toggle_pin_obj():
                current_cfg["pin_desktop_objects"] = not current_cfg.get("pin_desktop_objects", False)
                refresh_ui()

            tk.Button(s5, text=f"📌 Fijar Objetos al Escritorio (Fondo): {'SÍ' if pin_on else 'NO'}",
                      font=("Consolas", 8, "bold"),
                      bg="#346856" if pin_on else theme["bg"], fg="#ffffff" if pin_on else theme["border"],
                      bd=1, relief="solid", cursor="hand2", pady=4,
                      command=toggle_pin_obj).pack(fill=tk.X, padx=6, pady=(2, 2))
            tk.Label(s5, text="Si está activo, los objetos (tienda/base) no tapan otras ventanas.",
                     font=("Consolas", 6), fg=theme["text"], bg=theme["input_bg"]).pack(anchor="w", padx=8, pady=(0, 4))

            edel_on = current_cfg.get("enhanced_deliveries", True)
            def toggle_edel():
                current_cfg["enhanced_deliveries"] = not current_cfg.get("enhanced_deliveries", True)
                refresh_ui()

            tk.Button(s5, text=f"🚀 Entregas Mejoradas (Cohetes): {'SÍ' if edel_on else 'NO'}",
                      font=("Consolas", 8, "bold"),
                      bg="#346856" if edel_on else theme["bg"], fg="#ffffff" if edel_on else theme["border"],
                      bd=1, relief="solid", cursor="hand2", pady=4,
                      command=toggle_edel).pack(fill=tk.X, padx=6, pady=(2, 2))
            tk.Label(s5, text="Cohetes y portales al comprar o al vender 2+ objetos juntos.",
                     font=("Consolas", 6), fg=theme["text"], bg=theme["input_bg"]).pack(anchor="w", padx=8, pady=(0, 4))

            # ---------------------------------------------
            # SECCIÓN 6: CONTROL MINIJUEGO DE ANTENA
            # ---------------------------------------------
            s6 = tk.LabelFrame(content, text=" 📡 MINIJUEGO DE ANTENA (CONTROL) ", font=("Consolas", 8, "bold"),
                               fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
            s6.pack(fill=tk.X, padx=6, pady=4)

            ant_mode = current_cfg.get("antenna_control_mode")
            def set_ant_mode(mode_val):
                current_cfg["antenna_control_mode"] = mode_val
                refresh_ui()

            ant_f = tk.Frame(s6, bg=theme["input_bg"])
            ant_f.pack(fill=tk.X, padx=6, pady=4)
            for m_key, m_lbl in [("teclado", "⌨️ Teclado (WASD/Flechas)"), ("mouse", "🖱️ Mouse (Seguir)")]:
                is_sel = (ant_mode == m_key)
                tk.Button(ant_f, text=m_lbl, font=("Consolas", 7, "bold"),
                          bg="#346856" if is_sel else theme["bg"],
                          fg="#ffffff" if is_sel else theme["border"],
                          bd=1, relief="solid", cursor="hand2", padx=6, pady=3,
                          command=lambda mk=m_key: set_ant_mode(mk)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
            tk.Label(s6, text="Cómo guías a Martes al buscar señal en la Fase 3.",
                     font=("Consolas", 6), fg=theme["text"], bg=theme["input_bg"]).pack(anchor="w", padx=8, pady=(0, 4))

            # ---------------------------------------------
            # SECCIÓN 7: MASCOTA VIRTUAL (ESTADÍSTICAS)
            # ---------------------------------------------
            s7 = tk.LabelFrame(content, text=" ❤️ MASCOTA VIRTUAL (ESTADÍSTICAS) ", font=("Consolas", 8, "bold"),
                               fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
            s7.pack(fill=tk.X, padx=6, pady=4)

            pet_on = current_cfg.get("pet_needs_enabled", True)
            def toggle_pet_needs():
                current_cfg["pet_needs_enabled"] = not current_cfg.get("pet_needs_enabled", True)
                refresh_ui()

            tk.Button(s7, text=f"❤️ Estadísticas (Hambre/Energía/Ánimo): {'ACTIVADAS' if pet_on else 'DESACTIVADAS'}",
                      font=("Consolas", 7, "bold"),
                      bg="#346856" if pet_on else theme["bg"], fg="#ffffff" if pet_on else theme["border"],
                      bd=1, relief="solid", cursor="hand2", pady=4,
                      command=toggle_pet_needs).pack(fill=tk.X, padx=6, pady=(4, 2))
            # ---------------------------------------------
            # SECCIÓN 8: MENÚ RÁPIDO (CLIC DERECHO)
            # ---------------------------------------------
            s8 = tk.LabelFrame(content, text=" 🛸 MENÚ RÁPIDO (CLIC DERECHO) ", font=("Consolas", 8, "bold"),
                               fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
            s8.pack(fill=tk.X, padx=6, pady=4)

            qm_pers = current_cfg.get("quick_menu_persistent", True)
            def toggle_qm_pers():
                current_cfg["quick_menu_persistent"] = not current_cfg.get("quick_menu_persistent", True)
                refresh_ui()

            tk.Button(s8, text=f"🛸 Modo Menú: {'PERSISTENTE (No se cierra)' if qm_pers else 'CLÁSICO (Se cierra al clic)'}",
                      font=("Consolas", 7, "bold"),
                      bg="#346856" if qm_pers else theme["bg"], fg="#ffffff" if qm_pers else theme["border"],
                      bd=1, relief="solid", cursor="hand2", pady=4,
                      command=toggle_qm_pers).pack(fill=tk.X, padx=6, pady=(4, 2))

            qm_mem = current_cfg.get("quick_menu_remember_pos", True)
            def toggle_qm_mem():
                current_cfg["quick_menu_remember_pos"] = not current_cfg.get("quick_menu_remember_pos", True)
                refresh_ui()

            tk.Button(s8, text=f"📍 Recordar posición del Menú: {'SÍ' if qm_mem else 'NO'}",
                      font=("Consolas", 7, "bold"),
                      bg="#346856" if qm_mem else theme["bg"], fg="#ffffff" if qm_mem else theme["border"],
                      bd=1, relief="solid", cursor="hand2", pady=4,
                      command=toggle_qm_mem).pack(fill=tk.X, padx=6, pady=(2, 4))

        build_controls()

        # Barra inferior de acciones
        btn_bar = tk.Frame(inner, bg=theme["bg"])
        btn_bar.pack(fill=tk.X, padx=10, pady=(2, 8))

        def save_and_close():
            self.settings = current_cfg
            self._save_settings(self.settings)
            self._apply_settings()
            cfg_w.destroy()
            self.do_hop(height=-8.0)
            self.show_speech_bubble("¡Ajustes guardados y aplicados! ⚙️✅", duration_ms=3000)

        def restore_defaults():
            nonlocal current_cfg
            current_cfg = {
                "sound_enabled": True,
                "idle_anims_enabled": True,
                "idle_frequency": "normal",
                "enabled_tricks": {
                    "balloon": True,
                    "bubbles": True,
                    "dance": True,
                    "backflip": True,
                    "coffee": True,
                    "calabaza_boo": True
                },
                "speed": 1.6,
                "auto_sleep_delay": 90.0,
                "speech_bubbles": True,
                "desktop_shop_enabled": False,
                "enhanced_deliveries": True,
                "movement_indicator": True,
                "pin_desktop_objects": False,
                "antenna_control_mode": None,
                "pet_needs_enabled": True,
                "quick_menu_persistent": True,
                "quick_menu_remember_pos": True,
                "quick_menu_x": None,
                "quick_menu_y": None
            }
            refresh_ui()

        save_btn = tk.Button(btn_bar, text="💾 Guardar", font=("Consolas", 8, "bold"),
                             bg=theme["accent"], fg="#000000", activebackground=theme["border"],
                             bd=0, relief="flat", cursor="hand2", padx=8, pady=3,
                             command=save_and_close)
        save_btn.pack(side=tk.LEFT, padx=(0, 4))

        reset_btn = tk.Button(btn_bar, text="↺ Por Defecto", font=("Consolas", 8),
                              bg=theme["input_bg"], fg=theme["text"], bd=1, relief="solid",
                              cursor="hand2", padx=6, pady=3,
                              command=restore_defaults)
        reset_btn.pack(side=tk.LEFT)

        close_btn2 = tk.Button(btn_bar, text="Cerrar", font=("Consolas", 8),
                               bg=theme["border"], fg=theme["text"], activebackground=theme["accent"],
                               bd=0, relief="flat", cursor="hand2", padx=6, pady=3,
                               command=cfg_w.destroy)
        close_btn2.pack(side=tk.RIGHT)

    def _build_context_menu(self):
        self.menu = tk.Menu(self.root, tearoff=0, bg="#1a110a", fg="#ffe5cc", activebackground="#ff7b00", activeforeground="#000")
        
        # 1. Submenú Paletas
        palette_menu = tk.Menu(self.menu, tearoff=0, bg="#1a110a", fg="#ffe5cc", activebackground="#ff7b00", activeforeground="#000")
        palette_menu.add_command(label="🪐 Marte Ámbar (Terracota)", command=lambda: self.set_palette("marte"))
        palette_menu.add_command(label="🟩 Verde Clásico (Retro Game Boy)", command=lambda: self.set_palette("verde"))
        palette_menu.add_command(label="✨ Cyberpunk (Oro & Oliva)", command=lambda: self.set_palette("cyber"))
        palette_menu.add_command(label="❄️ Hielo Glaciar (Ice Blue)", command=lambda: self.set_palette("hielo"))
        self.menu.add_cascade(label="🎨 Cambiar Paleta", menu=palette_menu)
        self.menu.add_command(label="👕 Armario (Cambiar Disfraz)", command=self.open_wardrobe)

        self.menu.add_command(label="💬 Preguntarle algo (Ctrl+Alt+M)", command=self.open_dialog)
        self.menu.add_command(label="❤️ Estado de Martes (Mascota)", command=self.open_pet_status_dialog)
        self.menu.add_command(label="📊 Estadísticas...", command=self.open_stats_dialog)
        self.menu.add_command(label="🏆 Logros...", command=self.open_achievements_dialog)
        self.menu.add_command(label="🤗 Acariciar a Martes", command=self.pet_martes)
        self.menu.add_separator()

        # 2. Submenú Actividades y Juegos
        games_menu = tk.Menu(self.menu, tearoff=0, bg="#1a110a", fg="#ffe5cc", activebackground="#ff7b00", activeforeground="#000")
        games_menu.add_command(label="🎲 Tirar Dado (Offline 1-6)", command=self.start_dice_roll)
        games_menu.add_command(label="🧠 Simón Dice (4 Luces)", command=self.open_simon_minigame)
        games_menu.add_command(label="👾 Aplasta el Bug (Código)", command=self.open_bug_squash_minigame)
        games_menu.add_command(label="🕹️ ¡Mart-It! (Bop-It)", command=self.open_bopit_minigame)
        games_menu.add_command(label="🛰️ Proyecto Satélite (Construir)", command=self.open_satellite_workshop)
        games_menu.add_command(label="🌸 Plantar y Regar Flor", command=self.start_flower)
        games_menu.add_command(label="📦 Almacén de Flores", command=self.open_flower_storage)
        games_menu.add_command(label="🏪 Mart-Mart (Tienda y Alimentos)", command=self.open_mart_mart)
        def _open_bed_from_menu():
            d_b = self._load_economy_data()
            sat_b = self._ensure_satellite_fleet(d_b)
            if sat_b.get("cozybuddy_unlocked") or DEV_DEBUG:
                self.show_plush_bed(force_enable=bool(DEV_DEBUG))
            else:
                self.show_speech_bubble("🔒 Descifra el código secreto de la camita en la Radio Espacial.", duration_ms=3200)
        games_menu.add_command(label="🛏️ Camita de Peluche (v1.3.5)", command=_open_bed_from_menu)
        def _open_plane_from_menu():
            d_pl = self._load_economy_data()
            if d_pl.get("inventory", {}).get("rc_plane", 0) >= 1 or DEV_DEBUG:
                self.open_rc_plane_game()
            else:
                self.show_speech_bubble("🔒 Desbloquea y compra el Avión RC en la Tienda Secreta.", duration_ms=3200)
        games_menu.add_command(label="✈️ Avión de Escritorio (RC)", command=_open_plane_from_menu)
        self.menu.add_cascade(label="🎮 Actividades y Juegos", menu=games_menu)

        # 3. Submenú Animaciones y Acrobacias
        self.anims_menu = tk.Menu(self.menu, tearoff=0, bg="#1a110a", fg="#ffe5cc", activebackground="#ff7b00", activeforeground="#000")
        anims_menu = self.anims_menu
        anims_menu.add_command(label="🫧 Soplar Burbujas (Animación)", command=self.start_bubbles)
        anims_menu.add_command(label="💃 ¡A bailar! (Danza Marciana)", command=self.start_dance)
        anims_menu.add_command(label="🎈 Inflar Globo (Animación)", command=self.start_balloon)
        anims_menu.add_command(label="🤸 Backflip Normal (Mortal 360°)", command=lambda: self.start_backflip(force_double=False))
        anims_menu.add_command(label="⭐ Doble Backflip (Combo Especial)", command=lambda: self.start_backflip(force_double=True))
        anims_menu.add_command(label="☕ Tomar Café (Pijama Estelar)", command=self.start_pijama_coffee)
        anims_menu.add_command(label="🎃 ¡BOO! Susto de Calabaza", command=self.start_calabaza_boo)
        self.menu.add_cascade(label="🎭 Animaciones y Trucos", menu=anims_menu)

        self.menu.add_separator()
        nav_menu = tk.Menu(self.menu, tearoff=0, bg="#1a110a", fg="#ffe5cc", activebackground="#ff7b00", activeforeground="#000")
        nav_menu.add_command(label="⬇️ Ir a la Barra de Tareas", command=self.walk_to_taskbar)
        nav_menu.add_command(label="🪟 Elegir Ventana Abierta...", command=self.open_window_picker)
        nav_menu.add_separator()
        nav_menu.add_command(label="🌍 Bajar / Paseo Libre", command=self.clear_perch)
        self.menu.add_cascade(label="🪟 Ir a Ventana / Barra", menu=nav_menu)
        self.menu.add_command(label="🐾 Alternar Paseo / Quieto", command=self.toggle_wander)
        self.menu.add_command(label="💤 Echarse una siesta / Despertar", command=self.toggle_sleep)
        self.menu.add_separator()
        self.menu.add_command(label="🧠 Chip de Memoria IA...", command=self.open_memory_chip)
        self.menu.add_command(label="⚙️ Configuración / Ajustes...", command=self.open_settings_dialog)
        self.menu.add_command(label="🌐 Cerebro Online / Estado...", command=self.show_brain_status_dialog)
        self.menu.add_command(label="🔄 Buscar Actualizaciones...", command=self.check_for_updates_manual)
        if DEV_DEBUG:
            self.menu.add_command(label="🛠️ Dev Debug (F12)", command=self.open_dev_debug_menu)
        self.menu.add_command(label="✖️ Cerrar Menú", command=lambda: self.menu.unpost())
        self.menu.add_command(label="❌ Salir (Cerrar Martes)", command=self.quit_app)

    def open_quick_menu(self, x_root=None, y_root=None):
        """Menú rápido flotante persistente: no se cierra al elegir opciones hasta pulsar Cerrar Menú."""
        if hasattr(self, 'quick_menu_window') and self.quick_menu_window and self.quick_menu_window.winfo_exists():
            self.quick_menu_window.lift()
            self.quick_menu_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        qm = tk.Toplevel(self.root)
        self.quick_menu_window = qm
        qm.title("Menú Rápido - Martes")
        qm.attributes("-topmost", True)
        qm.overrideredirect(True)
        qm.config(bg=theme["accent"])

        w = 248
        if self.settings.get("quick_menu_remember_pos", True) and self.settings.get("quick_menu_x") is not None and self.settings.get("quick_menu_y") is not None:
            x_root = self.settings["quick_menu_x"]
            y_root = self.settings["quick_menu_y"]
        elif x_root is None or y_root is None:
            x_root = int(self.pos_x + self.win_w + 8)
            y_root = int(self.pos_y - 40)
        x = max(8, min(int(x_root), self.screen_w - w - 8))
        y = max(8, min(int(y_root), self.screen_h - 460))

        inner = tk.Frame(qm, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=8, pady=(6, 4))
        tl = tk.Label(top_f, text="🛸 MENÚ RÁPIDO", font=("Consolas", 9, "bold"), fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)

        def start_drag(e):
            qm._dx, qm._dy = e.x, e.y
        def do_drag(e):
            nx = max(5, min(qm.winfo_x() + e.x - qm._dx, self.screen_w - qm.winfo_width() - 5))
            ny = max(5, min(qm.winfo_y() + e.y - qm._dy, self.screen_h - qm.winfo_height() - 5))
            qm.geometry(f"+{nx}+{ny}")
        def stop_drag(e):
            if self.settings.get("quick_menu_remember_pos", True):
                self.settings["quick_menu_x"] = qm.winfo_x()
                self.settings["quick_menu_y"] = qm.winfo_y()
                self._save_settings(self.settings)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
            wd.bind("<ButtonRelease-1>", stop_drag)

        cb = tk.Label(top_f, text="✕", font=("Consolas", 10, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: qm.destroy())

        body = tk.Frame(inner, bg=theme["bg"])
        body.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))

        expanded = {"sec": None}

        def build_items():
            if not qm.winfo_exists():
                return
            for ch in body.winfo_children():
                ch.destroy()
            t_now = PALETTE_THEMES[self.current_palette]
            qm.config(bg=t_now["accent"])
            inner.config(bg=t_now["bg"])
            top_f.config(bg=t_now["bg"])
            tl.config(bg=t_now["bg"], fg=t_now["accent"])
            cb.config(bg=t_now["bg"], fg=t_now["accent"])
            body.config(bg=t_now["bg"])

            d_qm = self._load_economy_data()
            inv = d_qm.get("inventory", {})
            sat_qm = self._ensure_satellite_fleet(d_qm)
            has_pijama = inv.get("pijama_estelar", 0) > 0
            has_calabaza = inv.get("casco_calabaza", 0) > 0
            has_secret_shop = bool(sat_qm.get("sectstore_unlocked", False)) or bool(DEV_DEBUG)
            has_bed = bool(sat_qm.get("cozybuddy_unlocked", False)) or bool(DEV_DEBUG)
            has_plane = inv.get("rc_plane", 0) > 0 or bool(DEV_DEBUG)
            has_martpedia = inv.get("martpedia", 0) > 0 or bool(DEV_DEBUG)
            has_bouncy_ball = inv.get("bouncy_ball", 0) > 0 or bool(DEV_DEBUG)

            def add_btn(parent, text, cmd, bg=None, fg=None, enabled=True, pady=2):
                b = tk.Button(
                    parent, text=text, font=("Consolas", 8),
                    bg=bg or t_now["bg"],
                    fg=(fg or t_now["text"]) if enabled else t_now["border"],
                    activebackground=t_now["accent"], activeforeground="#000",
                    bd=0, relief="flat", highlightthickness=0,
                    cursor="hand2" if enabled else "arrow",
                    anchor="w", padx=8, pady=pady,
                    state=tk.NORMAL if enabled else tk.DISABLED,
                    command=lambda: [cmd(), build_items() if qm.winfo_exists() else None]
                )
                b.pack(fill=tk.X, pady=0)

            def add_section(sec_key, title, items, extra_builder=None):
                is_open = (expanded["sec"] == sec_key)
                arrow = "▾" if is_open else "▸"
                tk.Button(
                    body, text=f"{arrow} {title}", font=("Consolas", 8, "bold"),
                    bg=t_now["input_bg"] if is_open else t_now["bg"],
                    fg=t_now["accent"],
                    activebackground=t_now["accent"], activeforeground="#000",
                    bd=0, relief="flat", highlightthickness=0,
                    cursor="hand2", anchor="w", padx=6, pady=3,
                    command=lambda: [expanded.__setitem__("sec", None if is_open else sec_key), build_items()]
                ).pack(fill=tk.X, pady=(2, 0))
                if is_open:
                    sub = tk.Frame(body, bg=t_now["bg"])
                    sub.pack(fill=tk.X, padx=(10, 0), pady=2)
                    for it_txt, it_cmd, it_en in items:
                        add_btn(sub, it_txt, it_cmd, enabled=it_en, pady=1)
                    if extra_builder:
                        extra_builder(sub)

            # 1) Acceso directo rápido arriba
            add_btn(body, "💬 Preguntarle algo", self.open_dialog, bg=t_now["input_bg"], fg=t_now["accent"], pady=3)
            qa_row = tk.Frame(body, bg=t_now["bg"])
            qa_row.pack(fill=tk.X, pady=(3, 4))
            w_short = "🐾 Paseo" if self.is_wandering else "📌 Quieto"
            s_short = "☀️ Activo" if self.is_sleeping else "💤 Siesta"
            for q_txt, q_cmd in (
                ("🤗 Mimos", self.pet_martes),
                (w_short, self.toggle_wander),
                (s_short, self.toggle_sleep),
            ):
                tk.Button(
                    qa_row, text=q_txt, font=("Consolas", 7, "bold"),
                    bg=t_now["input_bg"], fg=t_now["text"],
                    activebackground=t_now["accent"], activeforeground="#000",
                    bd=1, relief="solid", highlightthickness=0, cursor="hand2", pady=2,
                    command=lambda fn=q_cmd: [fn(), build_items() if qm.winfo_exists() else None]
                ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)

            # 2) 5 secciones desplegables limpias (estilo acordeón)
            def _pal_row(parent):
                pf = tk.Frame(parent, bg=t_now["bg"])
                pf.pack(fill=tk.X, padx=6, pady=(3, 1))
                for pk, plbl in (("marte", "🪐"), ("verde", "🟩"), ("cyber", "✨"), ("hielo", "❄️")):
                    sel = (self.current_palette == pk)
                    tk.Button(
                        pf, text=plbl, font=("Consolas", 8, "bold"),
                        bg=t_now["accent"] if sel else t_now["input_bg"],
                        fg="#000" if sel else t_now["text"],
                        bd=1, relief="solid", cursor="hand2", pady=1,
                        command=lambda k=pk: [self.set_palette(k), build_items() if qm.winfo_exists() else None]
                    ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)

            add_section("profile", "🪐 Martes y Estilo", [
                ("❤️ Estado de Martes", self.open_pet_status_dialog, True),
                ("📊 Estadísticas...", self.open_stats_dialog, True),
                ("🏆 Logros...", self.open_achievements_dialog, True),
                ("🃏 Cromos (Álbum)...", self.open_trading_cards_album, True),
                ("👕 Armario (Disfraz)", self.open_wardrobe, True),
            ], extra_builder=_pal_row)

            games_items = [
                ("🏪 Mart-Mart (Tienda)", self.open_mart_mart, True),
            ]
            if has_secret_shop:
                games_items.append(("🛍️ Tienda Secreta", lambda: self.open_mart_mart(initial_tab="secret"), True))
            games_items.append(("🛰️ Proyecto Satélite", self.open_satellite_workshop, True))
            if has_bed:
                games_items.append(("🛏️ Camita de Peluche", lambda: self.show_plush_bed(force_enable=bool(DEV_DEBUG)), True))
            if has_plane:
                games_items.append(("✈️ Avión de Escritorio (RC)", self.open_rc_plane_game, True))
            if has_martpedia:
                games_items.append(("📖 Mart-Pedia (Mini Enciclopedia)", self.open_martpedia_window, True))
            if has_bouncy_ball:
                games_items.append(("⚽ Pelota Rebotadora", self.open_bouncy_ball_game, True))
            games_items.extend([
                ("🧠 Simón Dice", self.open_simon_minigame, True),
                ("👾 Aplasta el Bug", self.open_bug_squash_minigame, True),
                ("🕹️ ¡Mart-It! (Bop-It)", self.open_bopit_minigame, True),
                ("🎲 Tirar Dado", self.start_dice_roll, True),
                ("🌸 Plantar y Regar Flor", self.start_flower, True),
                ("📦 Almacén de Flores", self.open_flower_storage, True),
            ])
            add_section("games", "🎮 Juegos, Tienda y Objetos", games_items)

            anims_items = [
                ("🫧 Soplar Burbujas", self.start_bubbles, True),
                ("💃 ¡A bailar!", self.start_dance, True),
                ("🎈 Inflar Globo", self.start_balloon, True),
                ("🤸 Backflip Normal", lambda: self.start_backflip(force_double=False), True),
                ("⭐ Doble Backflip", lambda: self.start_backflip(force_double=True), True),
                ("☕ Tomar Café (Pijama)" if has_pijama else "🔒 ☕ Café (Pijama)", self.start_pijama_coffee, has_pijama),
                ("🎃 ¡BOO! Calabaza" if has_calabaza else "🔒 🎃 ¡BOO! (Calabaza)", self.start_calabaza_boo, has_calabaza),
            ]
            if sat_qm.get("coffeeover_unlocked") or DEV_DEBUG:
                anims_items.append(("☕⚡ Sobredosis de Café", self.start_coffee_overdrive, True))
            if sat_qm.get("retrodance_unlocked") or DEV_DEBUG:
                anims_items.append(("🕺 Baile Retro Combo", self.start_retro_dance, True))
            if sat_qm.get("tinymartes_unlocked") or DEV_DEBUG:
                t_lbl = "🔬 Mini Martes: ON" if getattr(self, "tiny_mode_active", False) else "🔬 Mini Martes: OFF"
                anims_items.append((t_lbl, self.toggle_tiny_martes, True))
            if sat_qm.get("lowgrav_unlocked") or DEV_DEBUG:
                g_lbl = "🌙 Baja Gravedad: ON" if getattr(self, "low_grav_active", False) else "🌙 Baja Gravedad: OFF"
                anims_items.append((g_lbl, self.toggle_low_grav, True))
            add_section("anims", "🎭 Animaciones y Trucos", anims_items)

            add_section("nav", "🪟 Ventanas y Pantalla", [
                ("⬇️ Barra de Tareas", self.walk_to_taskbar, True),
                ("🪟 Elegir Ventana...", self.open_window_picker, True),
                ("🌍 Bajar / Paseo Libre", self.clear_perch, True),
            ])

            sys_items = [
                ("🧠 Cerebro IA Local...", self.open_brain_hub, True),
                ("💾 Chip de Memoria IA...", self.open_memory_chip, True),
                ("🌐 Cerebro Online...", self.show_brain_status_dialog, True),
                ("⚙️ Configuración...", self.open_settings_dialog, True),
                ("🔄 Buscar Actualizaciones...", self.check_for_updates_manual, True),
            ]
            if DEV_DEBUG:
                sys_items.append(("🛠️ Dev Debug (F12)", self.open_dev_debug_menu, True))
            add_section("sys", "⚙️ Sistema e IA", sys_items)

            # 3) Pie compacto en una sola fila: Cerrar | Salir
            foot = tk.Frame(body, bg=t_now["bg"])
            foot.pack(fill=tk.X, pady=(6, 2))
            tk.Button(
                foot, text="✖️ Cerrar", font=("Consolas", 8, "bold"),
                bg=t_now["input_bg"], fg=t_now["accent"],
                activebackground=t_now["accent"], activeforeground="#000",
                bd=0, relief="flat", highlightthickness=0, cursor="hand2", pady=3,
                command=qm.destroy
            ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
            tk.Button(
                foot, text="❌ Salir", font=("Consolas", 8, "bold"),
                bg="#5c1a1a", fg="#ffffff",
                activebackground="#8a2626", activeforeground="#ffffff",
                bd=0, relief="flat", highlightthickness=0, cursor="hand2", pady=3,
                command=self.quit_app
            ).pack(side=tk.RIGHT, expand=True, fill=tk.X, padx=(2, 0))

        build_items()
        qm.update_idletasks()
        qm.geometry(f"+{x}+{y}")
        qm.bind("<Escape>", lambda e: qm.destroy())
        qm.focus_force()

    def _show_context_menu(self, event):
        if self.settings.get("quick_menu_persistent", True):
            self.open_quick_menu(event.x_root, event.y_root)
        else:
            try:
                self.menu.tk_popup(event.x_root, event.y_root)
            finally:
                self.menu.grab_release()

    def _start_global_hotkey(self):
        def hotkey_thread():
            user32 = ctypes.windll.user32
            MOD_ALT = 0x0001
            MOD_CONTROL = 0x0002
            VK_M = 0x4D
            HOTKEY_ID = 999

            success = user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_ALT, VK_M)
            if not success:
                return

            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                if msg.message == 0x0312:
                    if msg.wParam == HOTKEY_ID:
                        self.root.after(0, self.summon_to_cursor)
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))

        t = threading.Thread(target=hotkey_thread, daemon=True)
        t.start()

    def summon_to_cursor(self):
        self.root.deiconify()
        self.wake_up()

        mx, my = get_mouse_pos()
        self.pos_x = float(mx - (self.win_w / 2))
        self.pos_y = float(my - self.win_h - 25)
        self._clamp_to_screen()
        self._update_window_pos()

        self.alert_duration = 25
        self.do_hop(height=-14.0)
        self._update_sprite_image()
        self.open_dialog()

    def set_palette(self, pal):
        if pal in self.frames:
            self.current_palette = pal
            self._update_sprite_image()
            if self.dialog_window and self.dialog_window.winfo_exists():
                self.open_dialog()
            self._sync_desktop_shop_widget()

    def _get_taskbar_rect(self):
        try:
            hwnd = ctypes.windll.user32.FindWindowW("Shell_TrayWnd", None)
            if hwnd:
                rect = wintypes.RECT()
                if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    return (rect.left, rect.top, rect.right, rect.bottom)
        except Exception:
            pass
        return (0, self.screen_h - 48, self.screen_w, self.screen_h)

    def _get_window_rect(self, hwnd):
        try:
            user32 = ctypes.windll.user32
            if not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return None
            rect = wintypes.RECT()
            # Try DWM extended frame bounds first for accurate visual top edge
            try:
                dwmapi = ctypes.windll.dwmapi
                if dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect)) == 0:
                    return (rect.left, rect.top, rect.right, rect.bottom)
            except Exception:
                pass
            if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return (rect.left, rect.top, rect.right, rect.bottom)
        except Exception:
            pass
        return None

    def _get_open_windows(self):
        """Devuelve una lista de (hwnd, title, rect) de ventanas visibles útiles en Windows."""
        user32 = ctypes.windll.user32
        results = []
        own_titles = {
            "Martes Pet", "Martes Chat", "Mart-Mart Marciano", "Mart-Mart Mini",
            "Armario de Martes", "Simón Dice - Memoria Marciana",
            "Duck-OS Depurador - Aplasta el Bug", "Configuración de Martes",
            "Almacén de Flores", "Cerebro Online", "Program Manager",
            "Windows Input Experience", "Default IME", "MSCTFIME UI"
        }

        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def enum_cb(hwnd, lparam):
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return True
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip()
            if not title or title in own_titles or title.startswith("Martes"):
                return True
            rect = self._get_window_rect(hwnd)
            if not rect:
                return True
            l, t, r, b = rect
            if (r - l) < 150 or (b - t) < 80:
                return True
            if r <= 0 or b <= 0 or l >= self.screen_w or t >= self.screen_h:
                return True
            results.append((hwnd, title, rect))
            return True

        try:
            user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
        except Exception:
            pass
        return results

    def clear_perch(self):
        self.walk_target = None
        self.perched_target = None
        self.is_wandering = True
        self.show_speech_bubble("¡De vuelta a explorar el escritorio! 🌍", duration_ms=2500)

    def walk_to_taskbar(self):
        if self.is_sleeping:
            self.wake_up()
        l, t, r, b = self._get_taskbar_rect()
        tx = max(15, min(int(self.pos_x), self.screen_w - self.win_w - 15))
        ty = max(10, t - 124)
        self.perched_target = None
        self.walk_target = {"type": "taskbar", "hwnd": None, "title": "Barra de Tareas", "x": tx, "y": ty}
        self.show_speech_bubble("¡Voy camino a la barra de tareas! ⬇️🐾", duration_ms=2500)

    def walk_to_window(self, hwnd, title):
        if self.is_sleeping:
            self.wake_up()
        rect = self._get_window_rect(hwnd)
        if not rect:
            self.show_speech_bubble("Esa ventana ya no está visible 😅", duration_ms=2500)
            return
        l, t, r, b = rect
        offset = max(12, min(int((r - l) * 0.25), max(12, (r - l) - self.win_w - 12)))
        self.perch_offset_x = offset
        tx = max(10, min(l + offset, self.screen_w - self.win_w - 10))
        ty = max(5, t - 124)
        self.perched_target = None
        short_t = title if len(title) <= 28 else title[:25] + "..."
        self.walk_target = {"type": "window", "hwnd": hwnd, "title": title, "x": tx, "y": ty}
        self.show_speech_bubble(f"¡Subiendo a «{short_t}»! 🪟🐾", duration_ms=2800)

    def open_window_picker(self):
        """Abre una ventana retro para elegir a qué ventana abierta (o barra) mandar a Martes."""
        if hasattr(self, 'winpicker_window') and self.winpicker_window and self.winpicker_window.winfo_exists():
            self.winpicker_window.lift()
            self.winpicker_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        wp = tk.Toplevel(self.root)
        self.winpicker_window = wp
        wp.title("Elegir Ventana - Martes")
        wp.attributes("-topmost", True)
        wp.overrideredirect(True)
        wp.config(bg=theme["border"])

        pw, ph = 350, 360
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = int(self.pos_y - ph - 10)
        if py < 10:
            py = int(self.pos_y + self.win_h + 10)
        wp.geometry(f"{pw}x{ph}+{px}+{py}")

        inner = tk.Frame(wp, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tk.Label(top_f, text="🪟 ¿A DÓNDE VAMOS? 🐾", font=("Consolas", 9, "bold"), fg=theme["accent"], bg=theme["bg"]).pack(side=tk.LEFT)
        cbtn = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cbtn.pack(side=tk.RIGHT)
        cbtn.bind("<Button-1>", lambda e: wp.destroy())

        tk.Button(inner, text="⬇️ Ir a la Barra de Tareas", font=("Consolas", 8, "bold"),
                  bg=theme["accent"], fg="#000", bd=0, cursor="hand2", pady=5,
                  command=lambda: [self.walk_to_taskbar(), wp.destroy()]).pack(fill=tk.X, padx=10, pady=(2, 6))

        list_frame = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=2)

        cv = tk.Canvas(list_frame, bg=theme["input_bg"], highlightthickness=0)
        sb = tk.Scrollbar(list_frame, orient="vertical", command=cv.yview)
        cont = tk.Frame(cv, bg=theme["input_bg"])
        cont.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cw_id = cv.create_window((0, 0), window=cont, anchor="nw")
        cv.bind("<Configure>", lambda e: cv.itemconfig(cw_id, width=e.width))
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        def populate():
            for w in cont.winfo_children():
                w.destroy()
            wins = self._get_open_windows()
            if not wins:
                tk.Label(cont, text="No detecté otras ventanas abiertas.", font=("Consolas", 8),
                         fg=theme["border"], bg=theme["input_bg"]).pack(pady=16)
            else:
                for hwnd, title, _ in wins:
                    disp = title if len(title) <= 36 else title[:33] + "..."
                    tk.Button(
                        cont, text=f"🪟 {disp}", font=("Consolas", 8), anchor="w",
                        bg=theme["bg"], fg=theme["text"], activebackground=theme["accent"],
                        activeforeground="#000", bd=1, relief="solid", cursor="hand2", padx=6, pady=4,
                        command=lambda h=hwnd, t=title: [self.walk_to_window(h, t), wp.destroy()]
                    ).pack(fill=tk.X, padx=4, pady=2)

        btn_bar = tk.Frame(inner, bg=theme["bg"])
        btn_bar.pack(fill=tk.X, padx=10, pady=(6, 8))
        tk.Button(btn_bar, text="🔄 Actualizar lista", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=8, pady=4, command=populate).pack(side=tk.LEFT)
        tk.Button(btn_bar, text="Cerrar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=8, pady=4, command=wp.destroy).pack(side=tk.RIGHT)

        wp.bind("<Escape>", lambda e: wp.destroy())
        populate()
        wp.focus_force()

    def _update_movement_indicator(self):
        if not hasattr(self, "move_badge_img"):
            return
        enabled = getattr(self, "settings", {}).get("movement_indicator", True)
        if not enabled:
            self.canvas.itemconfig(self.move_badge_img, state="hidden")
            return
        self.canvas.itemconfig(self.move_badge_img, state="normal")
        is_still = (not self.is_wandering) or self._in_minigame() or self.is_sleeping
        key = "still" if is_still else "walk"
        bimg = getattr(self, "badge_frames", {}).get(key)
        if bimg:
            self.canvas.itemconfig(self.move_badge_img, image=bimg)

    def toggle_wander(self):
        self.is_wandering = not self.is_wandering
        if not self.is_wandering:
            self.vx = 0
            self.vy = 0
            self.current_dir = "center"
            self._update_sprite_image()
        self._update_movement_indicator()

    def toggle_sleep(self):
        if self.is_sleeping:
            self.wake_up()
        else:
            self.fall_asleep()

    def fall_asleep(self):
        self.is_sleeping = True
        self.is_getting_sleepy = False
        self.is_doing_backflip = False
        self.is_doing_balloon = False
        self.is_dancing = False
        self.is_rolling_dice = False
        self.is_watering_flower = False
        self.vx = 0
        self.vy = 0
        self.alert_duration = 0
        self._update_sprite_image()

    def wake_up(self):
        self.is_getting_sleepy = False
        if self.bubble_window and self.bubble_window.winfo_exists():
            try: self.bubble_window.destroy()
            except Exception: pass
            self.bubble_window = None
        if self.is_sleeping:
            self.is_sleeping = False
            self.last_activity_time = time.time()
            self._clear_zzz()
            self.alert_duration = 22
            self.do_hop(height=-14.0)
            self.current_dir = "center"
            self._update_sprite_image()

    def show_speech_bubble(self, text, duration_ms=2800, on_close=None):
        """Muestra una pequeña burbuja de diálogo flotante sobre la cabeza de Martes."""
        if self.bubble_window and self.bubble_window.winfo_exists():
            try: self.bubble_window.destroy()
            except Exception: pass
            self.bubble_window = None

        theme = PALETTE_THEMES[self.current_palette]
        bw = tk.Toplevel(self.root)
        self.bubble_window = bw
        bw.attributes("-topmost", True)
        bw.overrideredirect(True)
        bw.config(bg=theme["border"])

        inner = tk.Frame(bw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        lbl = tk.Label(
            inner,
            text=text,
            font=("Consolas", 9, "bold"),
            fg=theme["accent"],
            bg=theme["bg"],
            wraplength=210,
            justify=tk.CENTER
        )
        lbl.pack(padx=8, pady=5)

        self._reposition_bubble()

        def close_bubble():
            if bw and bw.winfo_exists():
                try: bw.destroy()
                except Exception: pass
            if self.bubble_window == bw:
                self.bubble_window = None
            if on_close:
                on_close()

        self.root.after(duration_ms, close_bubble)

    def _reposition_bubble(self):
        if not self.bubble_window or not self.bubble_window.winfo_exists():
            return
        self.bubble_window.update_idletasks()
        bw = self.bubble_window.winfo_width()
        bh = self.bubble_window.winfo_height()
        if bw <= 1:
            bw, bh = 180, 45
        target_x = int(self.pos_x + (self.win_w / 2) - (bw / 2))
        target_y = int(self.pos_y - bh - 6)
        if target_y < 10:
            target_y = int(self.pos_y + self.win_h + 6)
        target_x = max(10, min(target_x, self.screen_w - bw - 10))
        self.bubble_window.geometry(f"+{target_x}+{target_y}")

    def start_sleepy_transition(self):
        """Antes de quedarse dormido, dice una frase cósmica y se echa su sueñito."""
        if self.is_sleeping or self.is_getting_sleepy or self.is_doing_balloon or self.is_dancing or self.is_doing_backflip or self.is_rolling_dice or self.is_watering_flower or self.is_blowing_bubbles:
            return
        self.is_getting_sleepy = True
        phrase = random.choice(SLEEPY_PHRASES)

        def finish_sleep():
            if self.is_getting_sleepy:
                self.is_getting_sleepy = False
                self.fall_asleep()

        self.show_speech_bubble(phrase, duration_ms=2600, on_close=finish_sleep)

    def do_hop(self, height=-12.0):
        if getattr(self, "low_grav_active", False):
            self.hop_vel = height * 0.72
        else:
            self.hop_vel = height

    def start_dance(self):
        """Inicia el Baile Marciano (Danza rítmica de 4 frames durante 3 a 10 segundos)."""
        if self.is_dancing or self.is_retro_dancing or self.is_coffee_overdrive or self.is_doing_balloon or self.is_doing_backflip or self.is_rolling_dice or self.is_watering_flower or self.is_blowing_bubbles or self.is_dragging:
            return

        if self.is_sleeping:
            self.wake_up()

        self.is_dancing = True
        self.dance_tick = 0
        num_cycles = random.randint(3, 8)
        self.dance_total_ticks = num_cycles * 36
        self.dance_sprite = "dance_0"
        self.vx = 0.0
        self.vy = 0.0
        self.hop_offset = 0.0
        self._update_sprite_image()

    def _update_dance(self):
        t = self.dance_tick
        if t >= self.dance_total_ticks:
            self.is_dancing = False
            self.dance_sprite = "center"
            self.current_dir = "center"
            self.hop_offset = 0.0
            self.alert_duration = 20
            self.do_hop(height=-12.0)
            self._update_sprite_image()
            return

        cycle_t = t % 36
        frame_idx = cycle_t // 9
        self.dance_sprite = f"dance_{frame_idx}"

        notes = [523, 659, 784, 1046]
        if cycle_t % 9 == 0:
            try:
                import winsound
                winsound.Beep(notes[frame_idx], 35)
            except Exception:
                pass

        if frame_idx == 0:
            self.hop_offset = 2.0
        elif frame_idx == 1:
            self.hop_offset = -3.0
        elif frame_idx == 2:
            self.hop_offset = -1.0
        else:
            self.hop_offset = -1.0

        self._update_sprite_image()
        self._update_window_pos()
        if self.dialog_window and self.dialog_window.winfo_exists():
            self._reposition_dialog()

        self.dance_tick += 1

    # ── Códigos Secretos v1.4.0: COFFEEOVER, TINYMARTES, LOWGRAV, RETRODANCE ──

    def start_coffee_overdrive(self):
        """☕⚡ Código COFFEEOVER: toma café rapidísimo, tiembla, camina a 2x velocidad y luego le da sueño."""
        if self.is_coffee_overdrive or self.is_dragging:
            return
        if self.is_sleeping:
            self.wake_up()
        self.is_dancing = False
        self.is_retro_dancing = False
        self._clear_retro_notes()
        self.is_doing_balloon = False
        self.is_doing_backflip = False
        self.is_blowing_bubbles = False
        self.is_drinking_coffee = False
        self.is_doing_calabaza_boo = False

        self.is_coffee_overdrive = True
        self.coffee_over_tick = 0
        self.coffee_over_sprite = "pijama_coffee_0"
        self.vx = 0.0
        self.vy = 0.0
        self.hop_offset = 0.0
        self.show_speech_bubble("☕⚡ ¡SOBREDOSIS DE CAFÉ! ¡A 2× VELOCIDAD!", duration_ms=2600)
        self._update_sprite_image()

    def _update_coffee_overdrive(self):
        t = self.coffee_over_tick
        if t >= 42:
            self.is_coffee_overdrive = False
            self.coffee_over_sprite = "center"
            self.coffee_hyper_until = time.time() + 10.0
            self._coffee_crash_pending = True
            self.is_wandering = True
            self.idle_pause_timer = 0
            self.wander_timer = 0
            self.hop_offset = 0.0
            self.do_hop(height=-11.0)
            self._update_sprite_image()
            self._update_window_pos()
            return

        frame_idx = (t // 2) % 7
        cand = f"pijama_coffee_{frame_idx}"
        if cand in self.frames.get(self.current_palette, {}):
            self.coffee_over_sprite = cand
        else:
            self.coffee_over_sprite = f"dance_{frame_idx % 4}"
        self.hop_offset = -4.0 if (t % 4 < 2) else 0.0
        if t % 6 == 0:
            try:
                import winsound
                winsound.Beep(740 + (t * 14) % 480, 22)
            except Exception:
                pass
        self._update_sprite_image()
        self._update_window_pos()
        self.coffee_over_tick += 1

    def _get_tiny_sprite_image(self, pal, sprite_name):
        """Genera y cachea la versión Mini Martes (60% -> 60x78 px) de cualquier sprite."""
        key = (pal, sprite_name)
        if key in self._tiny_frames_cache:
            return self._tiny_frames_cache[key]
        path = os.path.join(ASSETS_DIR, f"{pal}_{sprite_name}.png")
        if not os.path.exists(path):
            path = os.path.join(ASSETS_DIR, f"{pal}_center.png")
        img_out = None
        if os.path.exists(path):
            try:
                from PIL import Image, ImageTk
                with Image.open(path) as raw:
                    im = raw.convert("RGBA").resize((60, 78), Image.NEAREST)
                    if os.name == "nt":
                        px = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
                        im.putdata([(1, 1, 1, 255) if a < 128 else ((8, 8, 8, 255) if (r, g, b) == (1, 1, 1) else (r, g, b, 255)) for r, g, b, a in px])
                    img_out = ImageTk.PhotoImage(im, master=self.root)
            except Exception:
                img_out = None
        if img_out is None:
            base = self.frames.get(pal, {}).get(sprite_name) or self.frames.get(pal, {}).get("center")
            if base is not None:
                try:
                    img_out = base.subsample(2, 2)
                except Exception:
                    img_out = base
        if img_out is not None:
            self._tiny_frames_cache[key] = img_out
        return img_out

    def toggle_tiny_martes(self, force=None, silent=False):
        """🔬 Código TINYMARTES: alterna el modo Mini Martes (~60% tamaño: 60x78 px)."""
        new_state = (not self.tiny_mode_active) if force is None else bool(force)
        if new_state == self.tiny_mode_active and silent:
            return
        old_cx = self.pos_x + (self.win_w / 2.0)
        old_cy = self.pos_y + (self.win_h / 2.0)
        self.tiny_mode_active = new_state
        if self.tiny_mode_active:
            self.sprite_w = 60
            self.sprite_h = 78
        else:
            self.sprite_w = 100
            self.sprite_h = 130
        self.win_w = self.sprite_w + self.padding * 2
        self.win_h = self.sprite_h + self.padding * 2
        self.pos_x = old_cx - (self.win_w / 2.0)
        self.pos_y = old_cy - (self.win_h / 2.0)
        self._clamp_to_screen()
        try:
            self.canvas.config(width=self.win_w, height=self.win_h)
            self.canvas.coords(self.sprite_item, self.win_w // 2, self.win_h // 2)
            if hasattr(self, "move_badge_img"):
                if self.tiny_mode_active:
                    self.canvas.coords(self.move_badge_img, 54, 34)
                else:
                    self.canvas.coords(self.move_badge_img, 84, 52)
        except Exception:
            pass
        if not silent:
            try:
                d_m = self._load_economy_data()
                s_m = self._ensure_satellite_fleet(d_m)
                s_m["tiny_martes_active"] = self.tiny_mode_active
                self._save_economy_data(d_m)
            except Exception:
                pass
            self.do_hop(height=-9.0)
            self.show_speech_bubble(
                "🔬 ¡Modo Mini Martes activado! (60% tamaño)" if self.tiny_mode_active else "🪐 ¡Tamaño normal restaurado!",
                duration_ms=2600
            )
        self._update_sprite_image()
        self._update_window_pos()

    def toggle_low_grav(self, force=None, silent=False):
        """🌙 Código LOWGRAV: activa/desactiva baja gravedad lunar al saltar o soltar a Martes."""
        new_state = (not self.low_grav_active) if force is None else bool(force)
        self.low_grav_active = new_state
        self.low_grav_fall_vy = 0.0
        self.low_grav_fall_target_y = None
        if not silent:
            try:
                d_g = self._load_economy_data()
                s_g = self._ensure_satellite_fleet(d_g)
                s_g["low_grav_active"] = self.low_grav_active
                self._save_economy_data(d_g)
            except Exception:
                pass
            self.do_hop(height=-13.0)
            self.show_speech_bubble(
                "🌙 ¡Baja gravedad activada! Suéltame o hazme saltar para flotar." if self.low_grav_active else "🌍 Gravedad normal restaurada.",
                duration_ms=2800
            )

    def _clear_retro_notes(self):
        for n in getattr(self, "retro_note_items", []):
            try:
                self.canvas.delete(n["id"])
            except Exception:
                pass
        self.retro_note_items = []

    def start_retro_dance(self):
        """🕺🕹️ Código RETRODANCE: baile combo mezclando varios movimientos y sprites de Martes."""
        if self.is_retro_dancing or self.is_dragging:
            return
        if self.is_sleeping:
            self.wake_up()
        self.is_dancing = False
        self.is_coffee_overdrive = False
        self.is_doing_balloon = False
        self.is_doing_backflip = False
        self.is_blowing_bubbles = False
        self.is_drinking_coffee = False
        self.is_doing_calabaza_boo = False

        self._clear_retro_notes()
        self.is_retro_dancing = True
        self.retro_dance_tick = 0
        self.retro_dance_sprite = "dance_0"
        self.vx = 0.0
        self.vy = 0.0
        self.hop_offset = 0.0
        self.show_speech_bubble("🕺🕹️ ¡RETRODANCE! ¡Combo de pasos retro activado!", duration_ms=2600)
        self._update_sprite_image()

    def _update_retro_dance(self):
        t = self.retro_dance_tick
        if t >= 195:
            self.is_retro_dancing = False
            self.retro_dance_sprite = "center"
            self.current_dir = "center"
            self.hop_offset = 0.0
            self._clear_retro_notes()
            self.alert_duration = 22
            self.do_hop(height=-13.0)
            self._update_sprite_image()
            self._update_window_pos()
            return

        # Coreografía combinando múltiples sets de sprites
        if t < 48:
            # Compás 1: Groove clásico
            seq = ["dance_0", "dance_1", "dance_2", "dance_3"]
            idx = (t // 6) % len(seq)
            sp = seq[idx]
            self.hop_offset = -5.0 if (idx % 2 == 1) else 1.0
            beat_freq = [523, 659, 784, 659][idx]
        elif t < 88:
            # Compás 2: Giro acrobático 360° en el aire
            seq = ["flip_45", "flip_90", "flip_135", "flip_180", "flip_225", "flip_270", "flip_315", "center"]
            idx = ((t - 48) // 5) % len(seq)
            sp = seq[idx]
            phase = ((t - 48) % 40) / 40.0
            self.hop_offset = -22.0 * math.sin(phase * math.pi)
            beat_freq = 880 + idx * 55
        elif t < 136:
            # Compás 3: Combo Mart-It / poses rítmicas
            seq = ["bopit_jump", "left", "bopit_gira", "right", "bopit_tira", "up", "bopit_pulsa", "dance_2"]
            idx = ((t - 88) // 6) % len(seq)
            sp = seq[idx]
            self.hop_offset = -8.0 if (idx % 2 == 0) else 0.0
            beat_freq = [587, 659, 784, 880, 988, 880, 784, 1046][idx]
        elif t < 176:
            # Compás 4: Finale burbujas + globo + groove
            seq = ["bubble_2", "bubble_4", "dance_1", "balloon_3", "balloon_5", "dance_3", "dance_0", "dance_2"]
            idx = ((t - 136) // 5) % len(seq)
            sp = seq[idx]
            self.hop_offset = -6.0 * abs(math.sin((t - 136) * 0.25))
            beat_freq = [659, 784, 988, 1046, 1175, 1046, 988, 1318][idx]
        else:
            # Remate final
            sp = "alert" if t < 186 else "center"
            self.hop_offset = -10.0 if t < 186 else 0.0
            beat_freq = 1318

        pal_frames = self.frames.get(self.current_palette, {})
        self.retro_dance_sprite = sp if sp in pal_frames else "dance_0"

        if t % 6 == 0:
            try:
                import winsound
                winsound.Beep(beat_freq, 28)
            except Exception:
                pass

        # Notas musicales retro flotantes sobre el canvas
        if t % 10 == 0:
            tx = random.randint(14, max(18, self.win_w - 14))
            ty = random.randint(16, max(20, self.win_h // 2))
            sym = random.choice(["♪", "♫", "★", "✦"])
            col = random.choice(["#ffd54f", "#58d5ff", "#ff66cc", "#58ff8a"])
            nid = self.canvas.create_text(tx, ty, text=sym, font=("Consolas", 10, "bold"), fill=col)
            self.retro_note_items.append({"id": nid, "life": 24, "vx": random.uniform(-0.7, 0.7), "vy": -1.1})

        alive = []
        for n in self.retro_note_items:
            self.canvas.move(n["id"], n["vx"], n["vy"])
            n["life"] -= 1
            if n["life"] > 0:
                alive.append(n)
            else:
                self.canvas.delete(n["id"])
        self.retro_note_items = alive

        self._update_sprite_image()
        self._update_window_pos()
        if self.dialog_window and self.dialog_window.winfo_exists():
            self._reposition_dialog()
        self.retro_dance_tick += 1

    def start_dice_roll(self, target_result=None):
        """Inicia el lanzamiento del dado (1 al 6): 3 frames de tiro, 2 de mezclado y el resultado final."""
        if self.is_rolling_dice or self.is_watering_flower or self.is_blowing_bubbles or self.is_dancing or self.is_doing_balloon or self.is_doing_backflip or self.is_dragging:
            return
        if self.is_sleeping:
            self.wake_up()

        self.is_rolling_dice = True
        self.dice_tick = 0
        self.dice_result = target_result if (isinstance(target_result, int) and target_result in range(1, 7)) else random.randint(1, 6)
        self.dice_total_ticks = 60
        self.dice_sprite = "dice_throw_0"
        self.vx = 0.0
        self.vy = 0.0
        self.hop_offset = 0.0
        self._update_sprite_image()

    def _update_dice_roll(self):
        t = self.dice_tick
        res = self.dice_result

        # Fase 3: Final con el resultado (dice_result)
        if t >= self.dice_total_ticks:
            self.is_rolling_dice = False
            self.dice_sprite = "dice_result"
            self.hop_offset = 0.0
            self.alert_duration = 38
            self.do_hop(height=-10.0)

            try:
                import winsound
                winsound.Beep(988, 45)
                winsound.Beep(1318, 120)
            except Exception:
                pass

            dice_msgs = {
                1: "¡Salió un 1! 🎲 Ojo de serpiente... ¡A la próxima seguro sale más alto!",
                2: "¡Salió un 2! 🎲 ¡Un pasito marciano a la vez!",
                3: "¡Salió un 3! 🎲 ¡Número impar y con buena energía!",
                4: "¡Salió un 4! 🎲 ¡Tiro sólido y equilibrado!",
                5: "¡Salió un 5! 🎲✨ ¡Casi la cima! ¡Gran tirada!",
                6: "¡Salió un 6! 🎲🎉 ¡PLENO TOTAL! ¡La suerte marciana está de tu lado!"
            }
            msg = dice_msgs.get(res, f"¡Salió un {res}! 🎲✨")
            self.show_speech_bubble(msg, duration_ms=4000)
            if self.dialog_window and self.dialog_window.winfo_exists():
                self.response_lbl.config(text=msg)
                self._reposition_dialog()
            self._update_sprite_image()
            return

        # Fase 1: 3 frames tirándolo (dice_throw_0, dice_throw_1, dice_throw_2)
        if t < 8:
            self.dice_sprite = "dice_throw_0"
            self.hop_offset = -1.0
            if t == 1:
                try: winsound.Beep(880, 30)
                except Exception: pass
        elif t < 16:
            self.dice_sprite = "dice_throw_1"
            self.hop_offset = 0.0
        elif t < 24:
            self.dice_sprite = "dice_throw_2"
            self.hop_offset = 1.0
            if t == 16:
                try: winsound.Beep(520, 30)
                except Exception: pass

        # Fase 2: 2 frames mezclado / rodando cíclicamente (dice_mix_0 y dice_mix_1)
        else:
            mix_idx = ((t - 24) // 4) % 2
            self.dice_sprite = f"dice_mix_{mix_idx}"
            self.hop_offset = -2.0 * math.sin((t - 24) * 0.6)

            if t % 5 == 0:
                try:
                    import winsound
                    freq = 650 + (t % 15) * 35
                    winsound.Beep(freq, 20)
                except Exception:
                    pass

        self._update_sprite_image()
        self._update_window_pos()
        if self.dialog_window and self.dialog_window.winfo_exists():
            self._reposition_dialog()
        self.dice_tick += 1

        self._update_sprite_image()
        self._update_window_pos()
        if self.dialog_window and self.dialog_window.winfo_exists():
            self._reposition_dialog()
        self.dice_tick += 1

    # ----------------------------------------------------
    # SISTEMA DE ECONOMÍA, ALMACÉN Y REGISTRO DE FLORES (v1.1)
    # ----------------------------------------------------
    # ----------------------------------------------------
    # SISTEMA DE CONFIGURACIÓN Y AJUSTES DE USUARIO
    # ----------------------------------------------------
    def _get_settings_path(self):
        return os.path.join(DATA_DIR, "martes_config.json")

    def _load_settings(self):
        p = self._get_settings_path()
        data = None
        try:
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
        except Exception:
            pass

        defaults = {
            "sound_enabled": True,
            "idle_anims_enabled": True,
            "idle_frequency": "normal", # "alta", "normal", "baja"
            "enabled_tricks": {
                "balloon": True,
                "bubbles": True,
                "dance": True,
                "backflip": True,
                "coffee": True,
                "calabaza_boo": True
            },
            "speed": 1.6,
            "auto_sleep_delay": 90.0,
            "speech_bubbles": True,
            "desktop_shop_enabled": False,
            "enhanced_deliveries": True,
            "movement_indicator": True,
            "pin_desktop_objects": False,
            "antenna_control_mode": None,
            "pet_needs_enabled": True,
            "quick_menu_persistent": True,
            "quick_menu_remember_pos": True,
            "quick_menu_x": None,
            "quick_menu_y": None
        }

        if not isinstance(data, dict):
            return defaults

        # Merge defaults
        for k, v in defaults.items():
            if k not in data:
                data[k] = v
            elif isinstance(v, dict) and isinstance(data[k], dict):
                for sub_k, sub_v in v.items():
                    data[k].setdefault(sub_k, sub_v)
        return data

    def _save_settings(self, data):
        p = self._get_settings_path()
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _apply_settings(self):
        """Aplica la configuración cargada a las variables en vivo de Martes."""
        self.speed = float(self.settings.get("speed", 1.6))
        self.inactivity_sleep_delay = float(self.settings.get("auto_sleep_delay", 90.0))
        self._sync_desktop_shop_widget()

    def _apply_desktop_pin_mode(self, win):
        """Aplica modo fijado al fondo del escritorio o siempre encima a un objeto de escritorio."""
        if not win or not win.winfo_exists():
            return
        pinned = getattr(self, "settings", {}).get("pin_desktop_objects", False)
        try:
            win.attributes("-topmost", not pinned)
            if pinned:
                win.update_idletasks()
                win.lower()
                user32 = ctypes.windll.user32
                hwnd = user32.GetAncestor(win.winfo_id(), 2) or win.winfo_id()
                # HWND_BOTTOM = 1, SWP_NOSIZE|SWP_NOMOVE|SWP_NOACTIVATE = 0x0013
                user32.SetWindowPos(hwnd, 1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
                self.root.after(80, lambda: win.winfo_exists() and user32.SetWindowPos(
                    user32.GetAncestor(win.winfo_id(), 2) or win.winfo_id(),
                    1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010
                ))
        except Exception:
            pass

    def _sync_desktop_shop_widget(self):
        """Muestra u oculta el mini puesto flotante pixel-art de Mart-Mart en el escritorio."""
        enabled = getattr(self, "settings", {}).get("desktop_shop_enabled", False)
        existing = getattr(self, "desktop_shop_window", None)
        if existing and existing.winfo_exists():
            try:
                existing.destroy()
            except Exception:
                pass
        self.desktop_shop_window = None

        if not enabled or not hasattr(self, "frames"):
            return

        dw = tk.Toplevel(self.root)
        self.desktop_shop_window = dw
        dw.title("Mart-Mart Mini")
        dw.overrideredirect(True)
        trans_col = "#010101"
        dw.config(bg=trans_col)
        try:
            dw.attributes("-transparentcolor", trans_col)
        except Exception:
            pass

        pw, ph = 80, 80
        sx = self.settings.get("desktop_shop_x")
        sy = self.settings.get("desktop_shop_y")
        if sx is None or sy is None:
            sx = max(20, self.screen_w - pw - 30)
            sy = max(20, self.screen_h - ph - 90)
        sx = max(5, min(int(sx), self.screen_w - pw - 5))
        sy = max(5, min(int(sy), self.screen_h - ph - 40))
        dw.geometry(f"{pw}x{ph}+{sx}+{sy}")

        shop_img = self.frames.get(self.current_palette, {}).get("desktop_shop")
        dw._shop_img_ref = shop_img

        canvas_w = tk.Canvas(dw, width=pw, height=ph, bg=trans_col, highlightthickness=0, cursor="hand2")
        canvas_w.pack(fill=tk.BOTH, expand=True)
        if shop_img:
            canvas_w.create_image(0, 0, anchor="nw", image=shop_img)
        else:
            canvas_w.create_text(pw // 2, ph // 2, text="🏪", font=("Segoe UI Emoji", 24), fill="#ffffff")

        def start_drag(event):
            dw._dsx = event.x
            dw._dsy = event.y

        def do_drag(event):
            nx = dw.winfo_x() + (event.x - dw._dsx)
            ny = dw.winfo_y() + (event.y - dw._dsy)
            nx = max(5, min(nx, self.screen_w - pw - 5))
            ny = max(5, min(ny, self.screen_h - ph - 40))
            dw.geometry(f"{pw}x{ph}+{nx}+{ny}")

        def stop_drag(event):
            self.settings["desktop_shop_x"] = dw.winfo_x()
            self.settings["desktop_shop_y"] = dw.winfo_y()
            self._save_settings(self.settings)
            if self.settings.get("pin_desktop_objects", False):
                self._apply_desktop_pin_mode(dw)

        def on_double_click(event):
            self.open_mart_mart(anchor_widget=dw)

        def toggle_pin_quick():
            self.settings["pin_desktop_objects"] = not self.settings.get("pin_desktop_objects", False)
            self._save_settings(self.settings)
            self._apply_desktop_pin_mode(dw)
            st = "fijada al escritorio 📌" if self.settings["pin_desktop_objects"] else "siempre visible 🔝"
            self.show_speech_bubble(f"¡Tienda en modo {st}!", duration_ms=2500)

        def hide_shop_quick():
            self.settings["desktop_shop_enabled"] = False
            self._save_settings(self.settings)
            self._sync_desktop_shop_widget()

        def show_shop_menu(event):
            m = tk.Menu(dw, tearoff=0, bg="#1a110a", fg="#ffe5cc", activebackground="#ff7b00", activeforeground="#000")
            m.add_command(label="🏪 Abrir Mart-Mart", command=lambda: self.open_mart_mart(anchor_widget=dw))
            pin_lbl = "🔝 Poner Siempre Encima" if self.settings.get("pin_desktop_objects", False) else "📌 Fijar al Escritorio (Fondo)"
            m.add_command(label=pin_lbl, command=toggle_pin_quick)
            m.add_separator()
            m.add_command(label="❌ Ocultar del Escritorio", command=hide_shop_quick)
            try:
                m.tk_popup(event.x_root, event.y_root)
            finally:
                m.grab_release()

        canvas_w.bind("<Button-1>", start_drag)
        canvas_w.bind("<B1-Motion>", do_drag)
        canvas_w.bind("<ButtonRelease-1>", stop_drag)
        canvas_w.bind("<Double-Button-1>", on_double_click)
        canvas_w.bind("<Button-3>", show_shop_menu)
        dw.bind("<FocusIn>", lambda e: self._apply_desktop_pin_mode(dw) if self.settings.get("pin_desktop_objects", False) else None)

        self._apply_desktop_pin_mode(dw)

    def _get_memory_path(self):
        return os.path.join(DATA_DIR, "martes_memory.json")

    def _load_memory(self):
        p = self._get_memory_path()
        data = None
        try:
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
        except Exception:
            pass
        if not isinstance(data, dict):
            data = {"user_name": "", "facts": []}
        data.setdefault("user_name", "")
        data.setdefault("facts", [])
        return data

    def _save_memory(self, data):
        p = self._get_memory_path()
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def open_memory_chip(self):
        """Abre la interfaz retro del Chip de Memoria IA de Martes (v1.1.4)."""
        if hasattr(self, 'memory_window') and self.memory_window and self.memory_window.winfo_exists():
            self.memory_window.lift()
            self.memory_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        mw = tk.Toplevel(self.root)
        self.memory_window = mw
        mw.title("Chip de Memoria IA - Martes")
        mw.attributes("-topmost", True)
        mw.overrideredirect(True)
        mw.config(bg=theme["border"])

        pw, ph = 390, 420
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = int(self.pos_y - ph - 10)
        if py < 10:
            py = int(self.pos_y + self.win_h + 10)
        mw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            mw._dx, mw._dy = e.x, e.y
        def do_drag(e):
            mw.geometry(f"+{mw.winfo_x() + e.x - mw._dx}+{mw.winfo_y() + e.y - mw._dy}")

        inner = tk.Frame(mw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        top_f.bind("<Button-1>", start_drag)
        top_f.bind("<B1-Motion>", do_drag)
        tl = tk.Label(top_f, text="🧠 CHIP DE MEMORIA IA 💾", font=("Consolas", 10, "bold"), fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        tl.bind("<Button-1>", start_drag)
        tl.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: mw.destroy())

        # Nombre del usuario
        name_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        name_f.pack(fill=tk.X, padx=10, pady=(2, 6))
        tk.Label(name_f, text="Tu nombre:", font=("Consolas", 8, "bold"), fg=theme["text"], bg=theme["input_bg"]).pack(side=tk.LEFT, padx=6, pady=4)
        name_ent = tk.Entry(name_f, font=("Consolas", 8), bg=theme["bg"], fg=theme["accent"], insertbackground=theme["accent"], bd=1, relief="solid")
        name_ent.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4, pady=4)

        def save_name():
            d = self._load_memory()
            d["user_name"] = name_ent.get().strip()
            self._save_memory(d)
            self.show_speech_bubble(f"¡Chip actualizado! Te recordaré como {d['user_name'] or 'amigo'} 🧠✨", duration_ms=3000)

        tk.Button(name_f, text="Guardar", font=("Consolas", 7, "bold"), bg=theme["accent"], fg="#000",
                  bd=0, cursor="hand2", padx=8, pady=3, command=save_name).pack(side=tk.RIGHT, padx=6, pady=4)

        # Lista de recuerdos
        list_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        list_f.pack(fill=tk.BOTH, expand=True, padx=10, pady=2)
        cv = tk.Canvas(list_f, bg=theme["input_bg"], highlightthickness=0)
        sb = tk.Scrollbar(list_f, orient="vertical", command=cv.yview)
        cont = tk.Frame(cv, bg=theme["input_bg"])
        cont.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cwid = cv.create_window((0, 0), window=cont, anchor="nw")
        cv.bind("<Configure>", lambda e: cv.itemconfig(cwid, width=e.width))
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        def refresh_list():
            d = self._load_memory()
            name_ent.delete(0, tk.END)
            name_ent.insert(0, d.get("user_name", ""))
            for w in cont.winfo_children():
                w.destroy()
            facts = d.get("facts", [])
            if not facts:
                tk.Label(cont, text="Chip vacío. En el chat dime:\n'recuerda que ...' o agrega uno abajo.",
                         font=("Consolas", 8), fg=theme["border"], bg=theme["input_bg"], justify=tk.CENTER).pack(pady=18)
            else:
                for idx, fact in enumerate(facts):
                    row = tk.Frame(cont, bg=theme["bg"], bd=1, relief="solid")
                    row.pack(fill=tk.X, padx=4, pady=2)
                    tk.Label(row, text=f"• {fact}", font=("Consolas", 8), fg=theme["text"], bg=theme["bg"],
                             anchor="w", wraplength=280, justify=tk.LEFT).pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6, pady=4)
                    tk.Button(row, text="✕", font=("Consolas", 7, "bold"), bg="#da3633", fg="#fff",
                              bd=0, cursor="hand2", padx=6, pady=2,
                              command=lambda i=idx: delete_fact(i)).pack(side=tk.RIGHT, padx=4, pady=4)

        def delete_fact(idx):
            d = self._load_memory()
            facts = d.get("facts", [])
            if 0 <= idx < len(facts):
                facts.pop(idx)
                self._save_memory(d)
            refresh_list()

        # Agregar nuevo recuerdo
        add_f = tk.Frame(inner, bg=theme["bg"])
        add_f.pack(fill=tk.X, padx=10, pady=(6, 4))
        add_ent = tk.Entry(add_f, font=("Consolas", 8), bg=theme["input_bg"], fg=theme["text"], insertbackground=theme["accent"], bd=1, relief="solid")
        add_ent.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6), ipady=3)

        def add_fact(event=None):
            val = add_ent.get().strip()
            if not val:
                return
            d = self._load_memory()
            facts = d.setdefault("facts", [])
            if val not in facts:
                facts.append(val)
                self._save_memory(d)
            add_ent.delete(0, tk.END)
            refresh_list()

        add_ent.bind("<Return>", add_fact)
        tk.Button(add_f, text="+ Recordar", font=("Consolas", 8, "bold"), bg="#346856", fg="#fff",
                  bd=0, cursor="hand2", padx=8, pady=3, command=add_fact).pack(side=tk.RIGHT)

        btn_bar = tk.Frame(inner, bg=theme["bg"])
        btn_bar.pack(fill=tk.X, padx=10, pady=(2, 8))
        tk.Label(btn_bar, text="Tip: en el chat di 'recuerda que...'", font=("Consolas", 7), fg=theme["border"], bg=theme["bg"]).pack(side=tk.LEFT)
        tk.Button(btn_bar, text="Cerrar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=10, pady=3, command=mw.destroy).pack(side=tk.RIGHT)

        mw.bind("<Escape>", lambda e: mw.destroy())
        refresh_list()
        mw.focus_force()

    def _get_cerebro_martes(self):
        """Obtiene o inicializa la instancia persistente del cerebro local (martes_cerebro.py)."""
        cerebro = getattr(self, "_cerebro_martes", None)
        mem = self._load_memory()
        uname = mem.get("user_name", "").strip()
        if cerebro is None:
            import shutil as _shutil
            import martes_cerebro as _mc
            kn_data = os.path.join(DATA_DIR, "martes_conocimiento.json")
            kn_base = os.path.join(BASE_DIR, "martes_conocimiento.json")
            if not os.path.exists(kn_data) and os.path.exists(kn_base):
                try:
                    os.makedirs(DATA_DIR, exist_ok=True)
                    _shutil.copy2(kn_base, kn_data)
                except Exception:
                    kn_data = kn_base
            cerebro = _mc.CerebroMartes(
                user_name=uname,
                mem_path=os.path.join(DATA_DIR, "martes_cerebro_mem.json"),
                conv_path=os.path.join(DATA_DIR, "martes_conversaciones.json"),
                model_path=os.path.join(DATA_DIR, "martes_cerebro_model.json"),
                knowledge_path=kn_data,
            )
            self._cerebro_martes = cerebro
        elif uname and cerebro.user_name != uname:
            cerebro.user_name = uname
        return cerebro

    def _build_brain_state(self):
        """Snapshot del estado actual de Martes para respuestas con conciencia en vivo (Paso 3)."""
        eco = self._load_economy_data()
        eq = eco.get("equipped", {})
        pn = eco.get("pet_needs", {"hunger": 100.0, "energy": 100.0, "happiness": 100.0})
        costume = "calabaza" if eq.get("calabaza") else ("pijama" if eq.get("pijama") else None)
        return {
            "coins": eco.get("mart_coins", 0),
            "flowers": len(eco.get("harvested_flowers", [])),
            "fragments": eco.get("inventory", {}).get("code_fragments", 0),
            "hunger": pn.get("hunger", 100.0),
            "energy": pn.get("energy", 100.0),
            "happiness": pn.get("happiness", 100.0),
            "palette": self.current_palette,
            "costume": costume,
            "tiny_mode": bool(getattr(self, "tiny_mode_active", False)),
            "low_grav": bool(getattr(self, "low_grav_active", False)),
            "is_wandering": bool(self.is_wandering),
        }

    def _execute_brain_action(self, action):
        """Ejecuta una acción estructurada devuelta por martes_cerebro.py en el hilo principal de Tkinter."""
        if not isinstance(action, dict):
            return
        atype = action.get("type")
        eco = self._load_economy_data()
        sat = self._ensure_satellite_fleet(eco)
        inv = eco.get("inventory", {})

        if atype == "set_palette":
            pal = action.get("palette")
            if pal in PALETTE_THEMES:
                self.set_palette(pal)
        elif atype == "toggle_tiny":
            if sat.get("tinymartes_unlocked") or DEV_DEBUG:
                self.toggle_tiny_martes(force=action.get("force"))
            else:
                self.show_speech_bubble("🔒 Descifra el código secreto en la Radio para usar Modo Mini.", duration_ms=2800)
        elif atype == "toggle_low_grav":
            if sat.get("lowgrav_unlocked") or DEV_DEBUG:
                self.toggle_low_grav(force=action.get("force"))
            else:
                self.show_speech_bubble("🔒 Descifra el código secreto en la Radio para usar Baja Gravedad.", duration_ms=2800)
        elif atype == "retro_dance":
            if sat.get("retrodance_unlocked") or DEV_DEBUG:
                self.start_retro_dance()
            else:
                self.show_speech_bubble("🔒 Descifra el código secreto en la Radio para el Baile Retro.", duration_ms=2800)
        elif atype == "coffee_overdrive":
            if sat.get("coffeeover_unlocked") or DEV_DEBUG:
                self.start_coffee_overdrive()
            else:
                self.show_speech_bubble("🔒 Descifra el código secreto en la Radio para Sobredosis de Café.", duration_ms=2800)
        elif atype == "backflip":
            self.start_backflip(force_double=bool(action.get("double", False)))
        elif atype == "dance":
            self.start_dance()
        elif atype == "balloon":
            self.start_balloon()
        elif atype == "bubbles":
            self.start_bubbles()
        elif atype == "dice":
            self.start_dice_roll()
        elif atype == "sleep":
            if not self.is_sleeping:
                self.toggle_sleep()
        elif atype == "set_wander":
            want = bool(action.get("enabled", True))
            if self.is_wandering != want:
                self.toggle_wander()
        elif atype == "open_rc_plane":
            if inv.get("rc_plane", 0) > 0 or DEV_DEBUG:
                self.open_rc_plane_game()
            else:
                self.show_speech_bubble("🔒 Compra el Avión RC en la Tienda Secreta primero.", duration_ms=2800)
        elif atype == "open_shop":
            tab = action.get("tab", "normal")
            if tab == "secret" and (sat.get("sectstore_unlocked") or DEV_DEBUG):
                self.open_mart_mart(initial_tab="secret")
            else:
                self.open_mart_mart()
        elif atype == "open_radio":
            self.open_antenna_radio_window(debug_unlock=bool(DEV_DEBUG))
        elif atype == "open_satellite":
            self.open_satellite_workshop()
        elif atype == "open_brain_hub":
            self.open_brain_hub(initial_tab=action.get("tab", "history"))
        elif atype == "set_timer":
            secs = max(1, int(action.get("seconds", 60)))
            lbl = action.get("label", "Temporizador")
            def _fire_timer():
                if self.is_sleeping:
                    self.wake_up()
                self.do_hop(height=-13.0)
                try:
                    import winsound
                    winsound.Beep(880, 120)
                    winsound.Beep(1175, 160)
                except Exception:
                    pass
                self.show_speech_bubble(f"⏰ ¡Tiempo cumplido! ({lbl})", duration_ms=5200)
            self.root.after(secs * 1000, _fire_timer)

    def open_brain_hub(self, initial_tab="history"):
        """🧠 Panel visual del Cerebro IA propio (Paso 4): Historial, Tareas, Memoria y Enseñanza en vivo."""
        if hasattr(self, "brain_hub_win") and self.brain_hub_win and self.brain_hub_win.winfo_exists():
            try:
                self.brain_hub_win.destroy()
            except Exception:
                pass
        try:
            cerebro = self._get_cerebro_martes()
        except Exception:
            self.show_speech_bubble("No encontré martes_cerebro.py junto a Martes.", duration_ms=2600)
            return

        theme = PALETTE_THEMES[self.current_palette]
        bw = tk.Toplevel(self.root)
        self.brain_hub_win = bw
        bw.title("Cerebro IA Local — Martes v1.5")
        bw.attributes("-topmost", True)
        bw.overrideredirect(True)
        bw.config(bg=theme["accent"])

        pw, ph = 486, 448
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        bw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            bw._dx, bw._dy = e.x, e.y
        def do_drag(e):
            bw.geometry(f"+{bw.winfo_x() + e.x - bw._dx}+{bw.winfo_y() + e.y - bw._dy}")

        inner = tk.Frame(bw, bg=theme["bg"])
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🧠 CEREBRO IA LOCAL — MARTES v1.5", font=("Consolas", 9, "bold"),
                      fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: bw.destroy())

        tab_bar = tk.Frame(inner, bg=theme["bg"])
        tab_bar.pack(fill=tk.X, padx=10, pady=(0, 6))
        content = tk.Frame(inner, bg=theme["bg"])
        content.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 8))

        cur_tab = {"k": initial_tab}
        tab_btns = {}

        def render_tab(key):
            cur_tab["k"] = key
            for k, btn in tab_btns.items():
                sel = (k == key)
                btn.config(
                    bg=theme["accent"] if sel else theme["input_bg"],
                    fg="#000000" if sel else theme["text"]
                )
            for ch in content.winfo_children():
                ch.destroy()

            if key == "history":
                hdr = tk.Frame(content, bg=theme["bg"])
                hdr.pack(fill=tk.X, pady=(0, 4))
                tk.Label(hdr, text="Conversaciones guardadas (martes_conversaciones.json)",
                         font=("Consolas", 7), fg=theme["border"], bg=theme["bg"]).pack(side=tk.LEFT)
                def _save_now():
                    cerebro.save_current_conversation()
                    render_tab("history")
                tk.Button(hdr, text="💾 Guardar actual", font=("Consolas", 7, "bold"),
                          bg=theme["accent"], fg="#000000", bd=0, cursor="hand2", padx=6, pady=2,
                          command=_save_now).pack(side=tk.RIGHT)

                sessions = cerebro.list_conversations(limit=15)
                pane = tk.Frame(content, bg=theme["bg"])
                pane.pack(fill=tk.BOTH, expand=True)

                lb = tk.Listbox(pane, width=22, font=("Consolas", 7), bg=theme["input_bg"], fg=theme["text"],
                                selectbackground=theme["accent"], selectforeground="#000000", bd=1, relief="solid")
                lb.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 6))

                txt = tk.Text(pane, font=("Consolas", 7), bg=theme["input_bg"], fg=theme["text"],
                              wrap=tk.WORD, bd=1, relief="solid", padx=6, pady=4)
                txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

                for i, s in enumerate(sessions, 1):
                    lb.insert(tk.END, f"{i}. {s.get('title', 'Charla')[:22]}")

                def _show_sess(evt=None):
                    sel = lb.curselection()
                    if not sel or sel[0] >= len(sessions):
                        return
                    s = sessions[sel[0]]
                    txt.config(state=tk.NORMAL)
                    txt.delete("1.0", tk.END)
                    txt.insert(tk.END, f"📖 {s.get('title', 'Charla')}\n[{s.get('saved_at', '')}]\n" + "─" * 34 + "\n")
                    for m in s.get("messages", []):
                        who = "Tú" if m.get("role") == "user" else "Martes"
                        txt.insert(tk.END, f"{who}: {m.get('text', '')}\n\n")
                    txt.config(state=tk.DISABLED)

                lb.bind("<<ListboxSelect>>", _show_sess)
                if sessions:
                    lb.selection_set(0)
                    _show_sess()
                else:
                    txt.insert(tk.END, "Aún no hay conversaciones guardadas.\nHabla con Martes y se guardarán aquí.")
                    txt.config(state=tk.DISABLED)

            elif key == "tasks":
                tk.Label(content, text="Lista de pendientes (también puedes decir «apunta tarea: ...» en el chat):",
                         font=("Consolas", 7), fg=theme["border"], bg=theme["bg"]).pack(anchor="w", pady=(0, 4))
                add_t = tk.Frame(content, bg=theme["bg"])
                add_t.pack(fill=tk.X, pady=(0, 6))
                t_var = tk.StringVar()
                t_ent = tk.Entry(add_t, textvariable=t_var, font=("Consolas", 8),
                                 bg=theme["input_bg"], fg=theme["text"], insertbackground=theme["accent"], bd=1, relief="solid")
                t_ent.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
                def _add_t(evt=None):
                    if cerebro.add_task(t_var.get()):
                        t_var.set("")
                        render_tab("tasks")
                t_ent.bind("<Return>", _add_t)
                tk.Button(add_t, text="+ Añadir", font=("Consolas", 7, "bold"),
                          bg="#58ff8a", fg="#000000", bd=0, cursor="hand2", padx=8, pady=3,
                          command=_add_t).pack(side=tk.RIGHT)

                tasks = cerebro.list_tasks()
                tlist = tk.Frame(content, bg=theme["bg"])
                tlist.pack(fill=tk.BOTH, expand=True)
                if not tasks:
                    tk.Label(tlist, text="No tienes tareas pendientes todavía.",
                             font=("Consolas", 8), fg=theme["border"], bg=theme["bg"]).pack(pady=18)
                else:
                    for idx, t in enumerate(tasks[-10:], max(1, len(tasks) - 9)):
                        done = bool(t.get("done"))
                        row = tk.Frame(tlist, bg=theme["input_bg"], bd=1, relief="solid")
                        row.pack(fill=tk.X, pady=2)
                        tk.Button(
                            row, text="✅" if done else "⬜", font=("Consolas", 8),
                            bg=theme["input_bg"], fg="#58ff8a" if done else theme["text"],
                            bd=0, cursor="hand2", padx=4,
                            command=lambda i=idx: [cerebro.toggle_task(i), render_tab("tasks")]
                        ).pack(side=tk.LEFT, padx=(4, 2))
                        tk.Label(
                            row, text=f"{idx}. {t.get('text', '')}", font=("Consolas", 8),
                            fg="#58ff8a" if done else theme["text"], bg=theme["input_bg"],
                            anchor="w", wraplength=340, justify=tk.LEFT
                        ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2, pady=3)
                        tk.Button(
                            row, text="✕", font=("Consolas", 7, "bold"), bg="#5c1a1a", fg="#fff",
                            bd=0, cursor="hand2", padx=5,
                            command=lambda i=idx: [cerebro.delete_task(i), render_tab("tasks")]
                        ).pack(side=tk.RIGHT, padx=4, pady=2)

            elif key == "memory":
                mem_box = tk.Text(content, height=12, font=("Consolas", 8), bg=theme["input_bg"], fg=theme["text"],
                                  wrap=tk.WORD, bd=1, relief="solid", padx=8, pady=6)
                mem_box.pack(fill=tk.BOTH, expand=True, pady=(0, 6))
                mem_box.insert(tk.END, cerebro.get_memory_summary())
                mem_box.config(state=tk.DISABLED)

                add_f = tk.Frame(content, bg=theme["bg"])
                add_f.pack(fill=tk.X, pady=(0, 4))
                fact_var = tk.StringVar()
                ent = tk.Entry(add_f, textvariable=fact_var, font=("Consolas", 8),
                               bg=theme["input_bg"], fg=theme["text"], insertbackground=theme["accent"], bd=1, relief="solid")
                ent.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
                def _add_f():
                    if cerebro.add_fact(fact_var.get()):
                        fact_var.set("")
                        render_tab("memory")
                tk.Button(add_f, text="+ Recordar", font=("Consolas", 7, "bold"),
                          bg=theme["accent"], fg="#000000", bd=0, cursor="hand2", padx=8, pady=3,
                          command=_add_f).pack(side=tk.RIGHT)

                tk.Button(content, text="🗑️ Reiniciar memoria personal", font=("Consolas", 7, "bold"),
                          bg="#5c1a1a", fg="#ffffff", bd=0, cursor="hand2", pady=3,
                          command=lambda: [cerebro.reset_memory(), render_tab("memory")]).pack(fill=tk.X)

            elif key == "teach":
                tk.Label(content, text="Enséñale respuestas exactas en vivo (sin reiniciar):",
                         font=("Consolas", 7), fg=theme["border"], bg=theme["bg"]).pack(anchor="w", pady=(0, 4))
                form = tk.Frame(content, bg=theme["input_bg"], bd=1, relief="solid", padx=6, pady=6)
                form.pack(fill=tk.X, pady=(0, 6))
                trig_v, ans_v = tk.StringVar(), tk.StringVar()
                tk.Label(form, text="Cuando diga:", font=("Consolas", 7, "bold"), fg=theme["accent"], bg=theme["input_bg"]).grid(row=0, column=0, sticky="w", pady=2)
                tk.Entry(form, textvariable=trig_v, font=("Consolas", 8), bg=theme["bg"], fg=theme["text"],
                         insertbackground=theme["accent"], width=34).grid(row=0, column=1, padx=(6, 0), pady=2, sticky="ew")
                tk.Label(form, text="Responde:", font=("Consolas", 7, "bold"), fg=theme["accent"], bg=theme["input_bg"]).grid(row=1, column=0, sticky="w", pady=2)
                tk.Entry(form, textvariable=ans_v, font=("Consolas", 8), bg=theme["bg"], fg=theme["text"],
                         insertbackground=theme["accent"], width=34).grid(row=1, column=1, padx=(6, 0), pady=2, sticky="ew")
                form.columnconfigure(1, weight=1)
                def _save_rule():
                    if cerebro.add_learned_rule(trig_v.get(), ans_v.get()):
                        trig_v.set("")
                        ans_v.set("")
                        render_tab("teach")
                tk.Button(form, text="🎓 Guardar frase", font=("Consolas", 7, "bold"),
                          bg="#58ff8a", fg="#000000", bd=0, cursor="hand2", pady=3,
                          command=_save_rule).grid(row=2, column=0, columnspan=2, sticky="ew", pady=(5, 0))

                rules = cerebro.memory.get("learned_rules", [])
                rlist = tk.Frame(content, bg=theme["bg"])
                rlist.pack(fill=tk.BOTH, expand=True)
                if not rules:
                    tk.Label(rlist, text="Aún no has enseñado frases personalizadas.",
                             font=("Consolas", 7), fg=theme["border"], bg=theme["bg"]).pack(pady=12)
                else:
                    for r in rules[-6:]:
                        row = tk.Frame(rlist, bg=theme["input_bg"], bd=1, relief="solid")
                        row.pack(fill=tk.X, pady=2)
                        tk.Label(row, text=f"«{r['trigger']}» → {r['reply']}", font=("Consolas", 7),
                                 fg=theme["text"], bg=theme["input_bg"], anchor="w", wraplength=340, justify=tk.LEFT).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6, pady=3)
                        tk.Button(row, text="✕", font=("Consolas", 7, "bold"), bg="#5c1a1a", fg="#fff",
                                  bd=0, cursor="hand2", padx=5,
                                  command=lambda tr=r["trigger"]: [cerebro.delete_learned_rule(tr), render_tab("teach")]).pack(side=tk.RIGHT, padx=4, pady=2)

        for tk_key, tk_lbl in (("history", "📚 Historial"), ("tasks", "📝 Tareas"), ("memory", "🧠 Memoria"), ("teach", "🎓 Enseñar")):
            b = tk.Button(tab_bar, text=tk_lbl, font=("Consolas", 7, "bold"),
                          bg=theme["input_bg"], fg=theme["text"], bd=1, relief="solid", cursor="hand2", pady=3,
                          command=lambda k=tk_key: render_tab(k))
            b.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
            tab_btns[tk_key] = b

        bw._debug_render_tab = render_tab
        render_tab(initial_tab)
        bw.bind("<Escape>", lambda e: bw.destroy())
        bw.focus_force()

    def _offline_smart_reply(self, question, q_lower):
        """Motor de conversación offline enriquecido + Cerebro IA propio (Paso 3)."""
        mem = self._load_memory()
        uname = mem.get("user_name", "").strip()
        facts = mem.get("facts", [])
        who = uname if uname else "humano"
        eco = self._load_economy_data()
        eq = eco.get("equipped", {})
        self._pending_brain_action = None

        # Reacción rápida al disfraz si preguntan cómo está Martes (sin pisar consultas de energía/estado)
        if eq.get("pijama") and any(k in q_lower for k in ["como estas", "cómo estás", "que tal", "qué tal"]) and "energ" not in q_lower:
            return f"Cómodo con mi pijama estelar, {who}. Listo para un café tranquilo."
        if eq.get("calabaza") and any(k in q_lower for k in ["como estas", "cómo estás", "que tal", "qué tal"]) and "energ" not in q_lower:
            return f"En modo espectral con mi calabaza, {who}. Sobrio pero inquietante."

        # Adivinanzas rápidas
        if any(k in q_lower for k in ["adivinanza", "acertijo"]):
            return random.choice([
                "Tiene teclas pero no abre puertas, tiene espacio pero no orbita... el teclado.",
                "Me ves en tu pantalla, doy saltos mortales y tomo café en pijama. Soy yo, Martes.",
            ])

        try:
            cerebro = self._get_cerebro_martes()
            state = self._build_brain_state()
            reply, meta = cerebro.responder(question, return_meta=True, state=state)
            if meta.get("intent") == "presentacion" and meta.get("user_name"):
                mem["user_name"] = meta["user_name"]
                self._save_memory(mem)
            elif meta.get("intent") == "guardar_memoria" and meta.get("fact"):
                if meta["fact"] not in facts:
                    facts.append(meta["fact"])
                    mem["facts"] = facts[-40:]
                    self._save_memory(mem)
            if meta.get("action"):
                self._pending_brain_action = meta["action"]
            # Guardar conversación de escritorio automáticamente
            cerebro.save_current_conversation()
            if meta.get("intent") != "desconocido":
                return reply
            if facts and random.random() < 0.35:
                return f"{reply} (Por cierto, sigo recordando que {random.choice(facts)}.)"
            return reply
        except Exception:
            pass

        # Fallback básico si martes_cerebro.py no está junto al script
        if facts and random.random() < 0.5:
            return f"Interesante, {who}. Sigo recordando en mi chip que {random.choice(facts)}."
        return random.choice([
            f"Te escucho, {who}. ¿Charlamos, te cuento un chiste o probamos un dato curioso?",
            f"Recibido, {who}. Si quieres guardar algo en mi memoria, dime 'recuerda que...'.",
        ])

    def _get_economy_path(self):
        return os.path.join(DATA_DIR, "martes_registro_flores.json")

    def _load_economy_data(self):
        p = self._get_economy_path()
        data = None
        try:
            if os.path.exists(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
        except Exception:
            pass
        if not isinstance(data, dict):
            data = {
                "mart_coins": 30,
                "seeds": {
                    "comun": 3,
                    "marte": 1,
                    "cyber": 1,
                    "glaciar": 1
                },
                "harvested_flowers": [],
                "inventory": {
                    "chip_silicio": 0,
                    "bateria_plasma": 0,
                    "aceite_sintetico": 0,
                    "galleta_ram": 0,
                    "pijama_estelar": 0,
                    "casco_calabaza": 0,
                    "code_fragments": 0,
                    "metal_sheets": 0,
                    "solar_panels": 0,
                    "space_antenna": 0
                },
                "equipped": {
                    "pijama": False,
                    "calabaza": False
                },
                "satellite": {
                    "stage": 0,
                    "launched_count": 0,
                    "orbit_active": False,
                    "last_signal": 0
                },
                "pet_needs": {
                    "hunger": 85.0,
                    "energy": 85.0,
                    "happiness": 85.0
                }
            }
        else:
            data.setdefault("mart_coins", 30)
            data.setdefault("seeds", {"comun": 3, "marte": 1, "cyber": 1, "glaciar": 1})
            data.setdefault("harvested_flowers", [])
            data.setdefault("inventory", {
                "chip_silicio": 0,
                "bateria_plasma": 0,
                "aceite_sintetico": 0,
                "galleta_ram": 0,
                "pijama_estelar": 0,
                "casco_calabaza": 0,
                "code_fragments": 0,
                "metal_sheets": 0
            })
            data["inventory"].setdefault("code_fragments", 0)
            data["inventory"].setdefault("metal_sheets", 0)
            data["inventory"].setdefault("solar_panels", 0)
            data["inventory"].setdefault("space_antenna", 0)
            data.setdefault("equipped", {"pijama": False, "calabaza": False})
            data.setdefault("satellite", {"stage": 0, "launched_count": 0, "orbit_active": False, "last_signal": 0})
            pn = data.setdefault("pet_needs", {"hunger": 85.0, "energy": 85.0, "happiness": 85.0})
            pn.setdefault("hunger", 85.0)
            pn.setdefault("energy", 85.0)
            pn.setdefault("happiness", 85.0)
            st_d = data.setdefault("stats", {})
            st_defaults = {
                "coins_earned": 0,
                "coins_spent": 0,
                "flowers_grown": len(data.get("harvested_flowers", [])),
                "minigames_won": 0,
                "satellites_launched": data.get("satellite", {}).get("launched_count", 0),
                "signals_received": 0,
                "times_petted": 0,
                "snacks_eaten": 0,
            }
            for sk, sv in st_defaults.items():
                st_d.setdefault(sk, sv)
            data.setdefault("achievements", [])
        return data

    def _save_economy_data(self, data):
        p = self._get_economy_path()
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _get_achievements_defs(self):
        return [
            ("first_flower", "🌱 Primer Brote", "Cosecha tu primera flor marciana", "flowers_grown", 1, 15),
            ("gardener_10", "🌸 Jardinero Espacial", "Cosecha 10 flores marcianas", "flowers_grown", 10, 40),
            ("best_friend", "🤗 Mejor Amigo", "Acaricia a Martes 10 veces", "times_petted", 10, 20),
            ("gourmet_bot", "🍪 Gourmet Robot", "Alimenta a Martes con 5 snacks", "snacks_eaten", 5, 25),
            ("gamer_5", "🎮 Gamer Marciano", "Completa 5 minijuegos", "minigames_won", 5, 30),
            ("arcade_20", "🏆 Campeón Arcade", "Completa 20 minijuegos", "minigames_won", 20, 60),
            ("sat_1", "🚀 Ingeniero Orbital", "Lanza tu primer satélite al espacio", "satellites_launched", 1, 50),
            ("sat_3", "🛸 Flota Galáctica", "Lanza 3 satélites", "satellites_launched", 3, 100),
            ("signals_5", "📡 Cazador de Señales", "Recibe 5 señales de tus satélites", "signals_received", 5, 35),
            ("rich_200", "🪙 Magnate Marciano", "Gana 200 Mart-Coins en total", "coins_earned", 200, 50),
            # --- Nuevos logros v1.3.4 ---
            ("parts_1", "🔧 Mecánico Orbital", "Desbloquea tu primera expansión del satélite", "sat_parts_owned", 1, 30),
            ("parts_all", "🛠️ Hangar Completo", "Consigue las 7 expansiones del satélite", "sat_parts_owned", 7, 100),
            ("photos_1", "📷 Fotógrafo Cósmico", "Guarda tu primera foto espacial en el Álbum", "space_photos_count", 1, 30),
            ("photos_5", "🌌 Astro-Coleccionista", "Reúne 5 fotos espaciales en tu Álbum", "space_photos_count", 5, 60),
            ("radio_unlock", "🔓 Frecuencia Secreta", "Abre el compartimento secreto de la Radio Espacial", "radio_unlocked_flag", 1, 40),
            ("codes_3", "📻 Criptógrafo Amateur", "Descubre 3 códigos secretos en la Radio", "radio_codes_count", 3, 45),
            ("codes_all", "👑 Maestro de Códigos", "Descubre los 10 códigos secretos de la Radio", "radio_codes_count", 10, 120),
            ("rasect_1", "🔐 Descifrador Inicial", "Resuelve tu primer nivel en RASECTFINDER", "decrypted_signals_count", 1, 35),
            ("rasect_all", "🧠 Mente de Señales", "Completa los 11 niveles de RASECTFINDER", "decrypted_signals_count", 11, 120),
            ("rich_1000", "💎 Leyenda de Marte", "Gana 1,000 Mart-Coins en total", "coins_earned", 1000, 100),
        ]

    def _get_achievement_progress(self, data, stat_k):
        """Obtiene el progreso actual de un logro combinando estadísticas clásicas y progreso v1.3.x."""
        st_d = data.get("stats", {})
        if stat_k == "sat_parts_owned":
            sat = data.get("satellite", {})
            return len(set(sat.get("parts", [])))
        if stat_k == "space_photos_count":
            sat = data.get("satellite", {})
            return len(set(sat.get("photos", [])))
        if stat_k == "radio_unlocked_flag":
            sat = data.get("satellite", {})
            return 1 if sat.get("radio_unlocked") else 0
        if stat_k == "radio_codes_count":
            sat = data.get("satellite", {})
            return len(set(sat.get("radio_codes_found", [])))
        if stat_k == "decrypted_signals_count":
            sat = data.get("satellite", {})
            return len(set(sat.get("decrypted_signals", [])))
        return st_d.get(stat_k, 0)

    def _check_achievements(self, data=None):
        """Comprueba si se desbloqueó algún logro nuevo y entrega su recompensa."""
        own = (data is None)
        d = self._load_economy_data() if own else data
        unlocked = d.setdefault("achievements", [])
        st_d = d.setdefault("stats", {})
        newly = []
        # Segunda pasada si las monedas de un logro recién otorgado desbloquean rich_200/rich_1000
        for _ in range(2):
            added_pass = False
            for aid, title, desc, stat_k, req, reward in self._get_achievements_defs():
                if aid not in unlocked and self._get_achievement_progress(d, stat_k) >= req:
                    unlocked.append(aid)
                    d["mart_coins"] = d.get("mart_coins", 0) + reward
                    st_d["coins_earned"] = st_d.get("coins_earned", 0) + reward
                    newly.append((title, reward))
                    added_pass = True
            if not added_pass:
                break
        if newly:
            self._save_economy_data(d)
            last_t, last_r = newly[-1]
            extra = f" (+{len(newly)-1} más)" if len(newly) > 1 else ""
            if hasattr(self, "root") and self.root:
                self.root.after(150, lambda: self.show_speech_bubble(
                    f"🏆 ¡LOGRO DESBLOQUEADO: {last_t}! (+{last_r} 🪙){extra}", duration_ms=4200
                ))
                def _fanfare():
                    try:
                        import winsound
                        if getattr(self, "sound_enabled", True):
                            winsound.Beep(784, 65)
                            winsound.Beep(1046, 75)
                            winsound.Beep(1318, 120)
                    except Exception:
                        pass
                threading.Thread(target=_fanfare, daemon=True).start()
        self._sync_trading_cards(d, silent=(not newly))
        return newly

    # ----------------------------------------------------
    # CROMOS COLECCIONABLES TIPO STEAM (v1.4.3 — Retos Parte 3)
    # ----------------------------------------------------
    def _get_trading_cards_defs(self):
        """Catálogo de 10 cromos coleccionables desbloqueables por logros clave."""
        return [
            {
                "id": "card_brote", "num": "#01", "title": "Botánico de Marte",
                "rarity": "Común", "color": "#9aa5b1", "ach_id": "first_flower",
                "ach_hint": "Logro: 🌱 Primer Brote", "sprite": "flower_5",
                "lore": "La primera flor en suelo marciano siempre se riega con paciencia.",
            },
            {
                "id": "card_amigo", "num": "#02", "title": "Compañero Fiel",
                "rarity": "Común", "color": "#9aa5b1", "ach_id": "best_friend",
                "ach_hint": "Logro: 🤗 Mejor Amigo", "sprite": "center",
                "lore": "Diez caricias bastan para afinar la órbita de cualquier escritorio.",
            },
            {
                "id": "card_gamer", "num": "#03", "title": "Piloto Arcade",
                "rarity": "Raro", "color": "#58d5ff", "ach_id": "gamer_5",
                "ach_hint": "Logro: 🎮 Gamer Marciano", "sprite": "bopit_jump",
                "lore": "Reflejos de 8 bits y cero lag en la memoria.",
            },
            {
                "id": "card_sat", "num": "#04", "title": "Lanzamiento Orbital",
                "rarity": "Raro", "color": "#58d5ff", "ach_id": "sat_1",
                "ach_hint": "Logro: 🚀 Ingeniero Orbital", "sprite": "sat_4",
                "lore": "Desde la mesa hasta la órbita baja en un solo impulso.",
            },
            {
                "id": "card_foto", "num": "#05", "title": "Ojo del Telescopio",
                "rarity": "Raro", "color": "#58d5ff", "ach_id": "photos_1",
                "ach_hint": "Logro: 📷 Fotógrafo Cósmico", "sprite": "balloon_4",
                "lore": "Cada píxel del espacio guarda una historia silenciosa.",
            },
            {
                "id": "card_radio", "num": "#06", "title": "Frecuencia Oculta",
                "rarity": "Épico", "color": "#c77dff", "ach_id": "radio_unlock",
                "ach_hint": "Logro: 🔓 Frecuencia Secreta", "sprite": "radio_0",
                "lore": "Entre la estática y las ondas FM vive el compartimento morado.",
            },
            {
                "id": "card_rasect", "num": "#07", "title": "Descifrador Pro",
                "rarity": "Épico", "color": "#c77dff", "ach_id": "rasect_1",
                "ach_hint": "Logro: 🔐 Descifrador Inicial", "sprite": "thinking_2",
                "lore": "Verde exacto, amarillo cerca, rojo señuelo: lógica pura.",
            },
            {
                "id": "card_hangar", "num": "#08", "title": "Hangar al 100%",
                "rarity": "Legendario", "color": "#ffd54f", "ach_id": "parts_all",
                "ach_hint": "Logro: 🛠️ Hangar Completo", "sprite": "rocket_fire",
                "lore": "Siete expansiones modulares listas para explorar el cosmos.",
            },
            {
                "id": "card_codes", "num": "#09", "title": "Maestro de Señales",
                "rarity": "Legendario", "color": "#ffd54f", "ach_id": "codes_all",
                "ach_hint": "Logro: 👑 Maestro de Códigos", "sprite": "dance_2",
                "lore": "Quien domina diez códigos secretos conoce el alma de la Radio.",
            },
            {
                "id": "card_leyenda", "num": "#10", "title": "Leyenda Holográfica",
                "rarity": "Holográfico ✨", "color": "#58ff8a", "ach_id": "rich_1000",
                "ach_hint": "Logro: 💎 Leyenda de Marte", "sprite": "rc_plane",
                "lore": "Mil Mart-Coins forjadas en aventuras, minijuegos y secretos.",
            },
        ]

    def _sync_trading_cards(self, data=None, silent=False):
        """Sincroniza cromos coleccionables e insignias de colección (retroactivo con logros ya desbloqueados)."""
        own = (data is None)
        d = self._load_economy_data() if own else data
        unlocked_ach = set(d.get("achievements", []))
        cards = d.setdefault("trading_cards", [])
        badges = d.setdefault("card_badges", [])
        new_cards = []
        dirty = False
        for c in self._get_trading_cards_defs():
            if c["ach_id"] in unlocked_ach and c["id"] not in cards:
                cards.append(c["id"])
                new_cards.append(c)
                dirty = True
        # Insignias tipo Steam por completar hitos de colección (5/10 y 10/10)
        new_badges = []
        if len(cards) >= 5 and "bronze_collector" not in badges:
            badges.append("bronze_collector")
            d["mart_coins"] = d.get("mart_coins", 0) + 80
            new_badges.append(("🥉 Insignia Coleccionista Bronce", 80))
            dirty = True
        if len(cards) >= 10 and "holo_master" not in badges:
            badges.append("holo_master")
            d["mart_coins"] = d.get("mart_coins", 0) + 200
            new_badges.append(("🏆 Insignia Holográfica Maestra", 200))
            dirty = True
        if dirty:
            self._save_economy_data(d)
        if not silent and new_cards and hasattr(self, "root") and self.root:
            c0 = new_cards[-1]
            extra = f" (+{len(new_cards)-1} más)" if len(new_cards) > 1 else ""
            msg = f"🃏 ¡Nuevo cromo obtenido: «{c0['title']}» ({c0['rarity']})!{extra}"
            if new_badges:
                b_t, b_r = new_badges[-1]
                msg += f" · {b_t} (+{b_r} 🪙)"
            self.root.after(700, lambda m=msg: self.show_speech_bubble(m, duration_ms=4400))
        return new_cards

    def _load_card_thumb(self, sprite_key, box_px=46):
        """Carga miniatura pixel-art nítida de un cromo (soporta sprites con paleta o compartidos)."""
        pal = self.current_palette
        cand_paths = [
            os.path.join(ASSETS_DIR, f"{pal}_{sprite_key}.png"),
            os.path.join(ASSETS_DIR, f"marte_{sprite_key}.png"),
            os.path.join(ASSETS_DIR, f"{sprite_key}.png"),
        ]
        chosen = next((p for p in cand_paths if os.path.exists(p)), None)
        if not chosen:
            return None
        try:
            from PIL import Image, ImageTk
            with Image.open(chosen) as raw:
                im = raw.convert("RGBA")
                bbox = im.getbbox()
                if bbox:
                    im = im.crop(bbox)
                w, h = im.size
                scale = min(box_px / max(1, w), box_px / max(1, h))
                nw, nh = max(8, int(w * scale)), max(8, int(h * scale))
                im = im.resize((nw, nh), Image.NEAREST)
                return ImageTk.PhotoImage(im, master=self.root)
        except Exception:
            try:
                return tk.PhotoImage(file=chosen, master=self.root)
            except Exception:
                return None

    def open_trading_cards_album(self):
        """🃏 Álbum de Cromos Coleccionables tipo Steam (v1.4.3)."""
        if hasattr(self, "cards_win") and self.cards_win and self.cards_win.winfo_exists():
            self.cards_win.lift()
            self.cards_win.focus_force()
            return

        d = self._load_economy_data()
        self._check_achievements(d)
        self._sync_trading_cards(d, silent=True)
        owned = set(d.get("trading_cards", []))
        badges = set(d.get("card_badges", []))
        defs = self._get_trading_cards_defs()

        theme = PALETTE_THEMES[self.current_palette]
        cw = tk.Toplevel(self.root)
        self.cards_win = cw
        cw.title("Álbum de Cromos - Martes")
        cw.attributes("-topmost", True)
        cw.overrideredirect(True)
        cw.config(bg="#ffd54f")

        pw, ph = 504, 492
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        cw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            cw._dx, cw._dy = e.x, e.y
        def do_drag(e):
            cw.geometry(f"+{cw.winfo_x() + e.x - cw._dx}+{cw.winfo_y() + e.y - cw._dy}")

        inner = tk.Frame(cw, bg=theme["bg"])
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🃏 ÁLBUM DE CROMOS — MARTES", font=("Consolas", 10, "bold"),
                      fg="#ffd54f", bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: cw.destroy())

        badge_txt = "🏆 Insignia Holográfica Maestra" if "holo_master" in badges else (
            "🥉 Insignia Coleccionista Bronce" if "bronze_collector" in badges else "Sin insignia aún (5/10 Bronce · 10/10 Maestra)"
        )
        hdr_bar = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        hdr_bar.pack(fill=tk.X, padx=10, pady=(0, 6))
        tk.Label(
            hdr_bar, text=f"COLECCIÓN: {len(owned)}/{len(defs)} CROMOS   |   {badge_txt}",
            font=("Consolas", 7, "bold"), fg="#58ff8a" if len(owned) == len(defs) else "#ffd54f",
            bg=theme["input_bg"], pady=5
        ).pack()

        grid_f = tk.Frame(inner, bg=theme["bg"])
        grid_f.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 4))
        cw._img_refs = []

        def open_card_detail(card_def, is_owned):
            if hasattr(self, "card_detail_win") and self.card_detail_win and self.card_detail_win.winfo_exists():
                try:
                    self.card_detail_win.destroy()
                except Exception:
                    pass
            dw = tk.Toplevel(self.root)
            self.card_detail_win = dw
            dw.overrideredirect(True)
            dw.attributes("-topmost", True)
            border_col = card_def["color"] if is_owned else theme["border"]
            dw.config(bg=border_col)

            dw_w, dw_h = 286, 336
            dx = max(10, min(cw.winfo_x() + (pw - dw_w) // 2, self.screen_w - dw_w - 10))
            dy = max(10, min(cw.winfo_y() + (ph - dw_h) // 2, self.screen_h - dw_h - 10))
            dw.geometry(f"{dw_w}x{dw_h}+{dx}+{dy}")

            din = tk.Frame(dw, bg=theme["bg"])
            din.pack(fill=tk.BOTH, expand=True, padx=3, pady=3)
            dtop = tk.Frame(din, bg=theme["bg"])
            dtop.pack(fill=tk.X, padx=8, pady=(6, 2))
            tk.Label(dtop, text=f"{card_def['num']} · {card_def['rarity'].upper()}",
                     font=("Consolas", 8, "bold"), fg=border_col, bg=theme["bg"]).pack(side=tk.LEFT)
            dcb = tk.Label(dtop, text="✕", font=("Consolas", 10, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
            dcb.pack(side=tk.RIGHT)
            dcb.bind("<Button-1>", lambda e: dw.destroy())

            art_box = tk.Frame(din, bg=theme["input_bg"], bd=2, relief="solid", width=136, height=136)
            art_box.pack_propagate(False)
            art_box.pack(pady=(6, 6))
            if is_owned:
                big_im = self._load_card_thumb(card_def["sprite"], box_px=108)
                dw._big_ref = big_im
                if big_im:
                    tk.Label(art_box, image=big_im, bg=theme["input_bg"]).pack(expand=True)
                else:
                    tk.Label(art_box, text="🃏", font=("Consolas", 28), fg=border_col, bg=theme["input_bg"]).pack(expand=True)
            else:
                tk.Label(art_box, text="❓", font=("Consolas", 32, "bold"), fg=theme["border"], bg=theme["input_bg"]).pack(expand=True)

            tk.Label(
                din, text=card_def["title"] if is_owned else "??? Cromo Bloqueado",
                font=("Consolas", 10, "bold"), fg="#ffd54f" if is_owned else theme["border"], bg=theme["bg"]
            ).pack(pady=(2, 4))

            tk.Label(
                din,
                text=f"«{card_def['lore']}»" if is_owned else f"Desbloquea el logro correspondiente para obtener este cromo.",
                font=("Consolas", 8, "italic" if is_owned else "normal"),
                fg=theme["text"], bg=theme["bg"], wraplength=248, justify=tk.CENTER
            ).pack(padx=12, pady=(0, 6))

            tk.Label(
                din, text=card_def["ach_hint"], font=("Consolas", 7, "bold"),
                fg="#58ff8a" if is_owned else "#ff7b72", bg=theme["input_bg"], padx=8, pady=3
            ).pack(pady=(2, 6))

            # Brillo holográfico animado en borde para Legendario / Holográfico
            if is_owned and card_def["rarity"] in ("Legendario", "Holográfico ✨"):
                shimmer_cols = ["#58ff8a", "#58d5ff", "#ffd54f", "#c77dff"]
                sh_i = {"i": 0}
                def _shimmer():
                    if not dw.winfo_exists():
                        return
                    sh_i["i"] = (sh_i["i"] + 1) % len(shimmer_cols)
                    dw.config(bg=shimmer_cols[sh_i["i"]])
                    dw.after(320, _shimmer)
                dw.after(320, _shimmer)

            dw.bind("<Escape>", lambda e: dw.destroy())
            dw.focus_force()

        for idx, cdef in enumerate(defs):
            r, col = divmod(idx, 5)
            is_own = (cdef["id"] in owned)
            bcol = cdef["color"] if is_own else theme["border"]
            card_wrap = tk.Frame(grid_f, bg=bcol, cursor="hand2")
            card_wrap.grid(row=r, column=col, padx=3, pady=4, sticky="nsew")
            grid_f.columnconfigure(col, weight=1)
            grid_f.rowconfigure(r, weight=1)

            c_in = tk.Frame(card_wrap, bg=theme["input_bg"] if is_own else theme["bg"])
            c_in.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

            lbl_num = tk.Label(c_in, text=cdef["num"], font=("Consolas", 7, "bold"),
                               fg=bcol, bg=c_in["bg"])
            lbl_num.pack(anchor="w", padx=4, pady=(2, 0))

            if is_own:
                th = self._load_card_thumb(cdef["sprite"], box_px=48)
                cw._img_refs.append(th)
                if th:
                    art_lbl = tk.Label(c_in, image=th, bg=c_in["bg"])
                else:
                    art_lbl = tk.Label(c_in, text="🃏", font=("Consolas", 18), fg=bcol, bg=c_in["bg"])
            else:
                art_lbl = tk.Label(c_in, text="❓", font=("Consolas", 18, "bold"), fg=theme["border"], bg=c_in["bg"])
            art_lbl.pack(expand=True, pady=2)

            t_short = cdef["title"] if is_own else "Bloqueado"
            lbl_t = tk.Label(c_in, text=t_short, font=("Consolas", 6, "bold"),
                             fg=theme["text"] if is_own else theme["border"], bg=c_in["bg"],
                             wraplength=80, justify=tk.CENTER)
            lbl_t.pack(padx=2, pady=(0, 3))

            for widget in (card_wrap, c_in, lbl_num, art_lbl, lbl_t):
                widget.bind("<Button-1>", lambda e, cd=cdef, ow=is_own: open_card_detail(cd, ow))

        tk.Label(
            inner, text="💡 Haz clic en cualquier cromo para inspeccionarlo · Se obtienen al desbloquear logros",
            font=("Consolas", 6), fg=theme["border"], bg=theme["bg"]
        ).pack(pady=(0, 6))

        cw._debug_open_detail = open_card_detail
        cw.bind("<Escape>", lambda e: cw.destroy())
        cw.focus_force()

    def _inc_stat(self, key, amount=1, data=None):
        """Incrementa una estadística del jugador; si no se pasa data, guarda al instante."""
        own = (data is None)
        d = self._load_economy_data() if own else data
        st_d = d.setdefault("stats", {})
        st_d[key] = st_d.get(key, 0) + amount
        self._check_achievements(d)
        if own:
            self._save_economy_data(d)
        return st_d[key]

    # ----------------------------------------------------
    # MART-MART: SUPERMERCADO MARCIANO Y TIENDA ROBOT-IA (v1.1)
    # ----------------------------------------------------
    def feed_martes(self, item_key):
        """Alimenta a Martes con una comida para robot-IA desde su inventario."""
        data = self._load_economy_data()
        inv = data.get("inventory", {})
        if inv.get(item_key, 0) <= 0:
            self.show_speech_bubble("¡No tienes de ese snack en tu inventario! Consigue más en el Mart-Mart 🏪", duration_ms=4000)
            self.open_mart_mart()
            return

        inv[item_key] -= 1
        self._inc_stat("snacks_eaten", 1, data)
        self._save_economy_data(data)

        # Efecto de sonido y mensaje personalizado
        self.do_hop(height=-10.0)
        self.alert_duration = 24
        try:
            import winsound
            if item_key == "chip_silicio":
                winsound.Beep(987, 40)
                winsound.Beep(1318, 50)
                winsound.Beep(1760, 60)
                msg = "¡CRUNCH! 💾 Mmm... ¡transistores frescos de 3nm! Mi bus de datos vuela a 5 GHz."
            elif item_key == "bateria_plasma":
                winsound.Beep(523, 50)
                winsound.Beep(880, 70)
                winsound.Beep(1568, 120)
                msg = "¡BZZZT! ⚡🔋 ¡Energía de plasma al 100%! Mis condensadores están al máximo."
            elif item_key == "aceite_sintetico":
                winsound.Beep(523, 60)
                winsound.Beep(587, 60)
                winsound.Beep(659, 90)
                msg = "¡SLURP! 🛢️ ¡Qué delicia de lubricante sintético! Mis pistones ya no rechinan."
            elif item_key == "galleta_ram":
                winsound.Beep(659, 45)
                winsound.Beep(784, 45)
                winsound.Beep(1046, 80)
                msg = "¡ÑAM ÑAM! 🍪 ¡Galletitas de memoria DDR5! Pensando al doble de velocidad."
            else:
                winsound.Beep(880, 80)
                msg = "¡Ñam! ¡Qué rico snack robótico! 🤖✨"
        except Exception:
            msg = "¡Ñam! ¡Qué rico snack robótico! 🤖✨"

        self.show_speech_bubble(msg, duration_ms=4500)
        # Actualizar necesidades de mascota virtual según el snack
        if item_key == "chip_silicio":
            self._adjust_pet_needs(hunger=30.0, happiness=10.0)
        elif item_key == "bateria_plasma":
            self._adjust_pet_needs(hunger=20.0, energy=40.0, happiness=8.0)
        elif item_key == "aceite_sintetico":
            self._adjust_pet_needs(hunger=25.0, happiness=25.0)
        elif item_key == "galleta_ram":
            self._adjust_pet_needs(hunger=35.0, happiness=20.0)
        else:
            self._adjust_pet_needs(hunger=20.0, happiness=10.0)

        if self.dialog_window and self.dialog_window.winfo_exists():
            self.response_lbl.config(text=msg)
            self._reposition_dialog()
        self._update_sprite_image()

    def _get_pet_needs(self):
        if not hasattr(self, "pet_needs") or not isinstance(self.pet_needs, dict):
            d = self._load_economy_data()
            self.pet_needs = dict(d.get("pet_needs", {"hunger": 85.0, "energy": 85.0, "happiness": 85.0}))
        return self.pet_needs

    def _adjust_pet_needs(self, hunger=0.0, energy=0.0, happiness=0.0, save=True):
        pn = self._get_pet_needs()
        pn["hunger"] = max(0.0, min(100.0, pn.get("hunger", 85.0) + hunger))
        pn["energy"] = max(0.0, min(100.0, pn.get("energy", 85.0) + energy))
        pn["happiness"] = max(0.0, min(100.0, pn.get("happiness", 85.0) + happiness))
        if save:
            d = self._load_economy_data()
            d["pet_needs"] = dict(pn)
            self._save_economy_data(d)
        return pn

    def pet_martes(self):
        """Acaricia a Martes para subir su felicidad."""
        if self.is_sleeping:
            self.wake_up()
        self._adjust_pet_needs(happiness=15.0)
        self._inc_stat("times_petted", 1)
        self.do_hop(height=-10.0)
        self.alert_duration = 20
        try:
            import winsound
            if getattr(self, "sound_enabled", True):
                winsound.Beep(784, 45)
                winsound.Beep(1046, 75)
        except Exception:
            pass
        self.show_speech_bubble(random.choice([
            "💛 ¡Hehe, gracias por los mimos!",
            "✨ ¡Bip-bup! ¡Eso se siente genial!",
            "🤗 ¡Martes está súper feliz contigo!"
        ]), duration_ms=3000)

    def open_pet_status_dialog(self):
        """Ventana de estado y cuidados de Martes (Mascota Virtual v1.2.0)."""
        if hasattr(self, 'pet_status_window') and self.pet_status_window and self.pet_status_window.winfo_exists():
            self.pet_status_window.lift()
            self.pet_status_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        pw_win = tk.Toplevel(self.root)
        self.pet_status_window = pw_win
        pw_win.title("Estado de Martes")
        pw_win.attributes("-topmost", True)
        pw_win.overrideredirect(True)
        pw_win.config(bg=theme["border"])

        w, h = 340, 345
        px = max(10, min(int(self.pos_x + self.win_w / 2 - w / 2), self.screen_w - w - 10))
        py = max(10, int(self.pos_y - h - 10))
        pw_win.geometry(f"{w}x{h}+{px}+{py}")

        def start_drag(e):
            pw_win._dx, pw_win._dy = e.x, e.y
        def do_drag(e):
            pw_win.geometry(f"+{pw_win.winfo_x() + e.x - pw_win._dx}+{pw_win.winfo_y() + e.y - pw_win._dy}")

        inner = tk.Frame(pw_win, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="❤️ ESTADO DE MARTES", font=("Consolas", 10, "bold"), fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: pw_win.destroy())

        mood_lbl = tk.Label(inner, text="", font=("Consolas", 9, "bold"), fg="#88ff88", bg=theme["input_bg"], pady=5)
        mood_lbl.pack(fill=tk.X, padx=10, pady=(0, 6))

        bars_f = tk.Frame(inner, bg=theme["bg"])
        bars_f.pack(fill=tk.X, padx=10, pady=2)

        bar_widgets = {}
        for key, label_txt, col in [
            ("hunger", "🍔 Hambre", "#ff9f43"),
            ("energy", "⚡ Energía", "#58a6ff"),
            ("happiness", "😊 Felicidad", "#88ff88"),
        ]:
            row = tk.Frame(bars_f, bg=theme["bg"])
            row.pack(fill=tk.X, pady=3)
            lbl = tk.Label(row, text=label_txt, font=("Consolas", 8, "bold"), fg=theme["text"], bg=theme["bg"], width=13, anchor="w")
            lbl.pack(side=tk.LEFT)
            cv = tk.Canvas(row, width=140, height=16, bg="#0d1117", highlightthickness=1, highlightbackground=theme["border"])
            cv.pack(side=tk.LEFT, padx=4)
            pct = tk.Label(row, text="85%", font=("Consolas", 8, "bold"), fg=col, bg=theme["bg"], width=5, anchor="e")
            pct.pack(side=tk.RIGHT)
            bar_widgets[key] = (cv, pct, col)

        act_f = tk.Frame(inner, bg=theme["bg"])
        act_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tk.Button(act_f, text="🤗 Acariciar (+15 😊)", font=("Consolas", 8, "bold"), bg="#238636", fg="#ffffff",
                  bd=0, cursor="hand2", pady=4,
                  command=lambda: [self.pet_martes(), refresh_status()]).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))
        sleep_btn = tk.Button(act_f, text="💤 Siesta", font=("Consolas", 8, "bold"), bg=theme["input_bg"], fg=theme["text"],
                              bd=1, relief="solid", cursor="hand2", pady=4,
                              command=lambda: [self.toggle_sleep(), refresh_status()])
        sleep_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(4, 0))

        snack_box = tk.LabelFrame(inner, text=" 🍪 SNACKS RÁPIDOS ", font=("Consolas", 8, "bold"),
                                  fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
        snack_box.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 8))

        def refresh_status():
            if not pw_win.winfo_exists():
                return
            pn = self._get_pet_needs()
            h_v = pn.get("hunger", 85.0)
            e_v = pn.get("energy", 85.0)
            f_v = pn.get("happiness", 85.0)

            if self.is_sleeping:
                mood_lbl.config(text="😴 Durmiendo... (recargando ⚡ Energía)", fg="#58a6ff")
            elif h_v < 25:
                mood_lbl.config(text="🍔 ¡Tiene hambre! Dale un snack", fg="#ff7b72")
            elif e_v < 25:
                mood_lbl.config(text="⚡ ¡Batería baja! Necesita siesta o batería", fg="#ffd33d")
            elif f_v < 25:
                mood_lbl.config(text="🥺 ¡Quiere mimos o jugar contigo!", fg="#ffd33d")
            elif h_v >= 75 and e_v >= 75 and f_v >= 75:
                mood_lbl.config(text="😄 ¡Martes está al 100% feliz!", fg="#88ff88")
            else:
                mood_lbl.config(text="🙂 Martes se siente bien", fg=theme["text"])

            sleep_btn.config(text="☀️ Despertar" if self.is_sleeping else "💤 Siesta")

            for key, val in [("hunger", h_v), ("energy", e_v), ("happiness", f_v)]:
                cv, pct, col = bar_widgets[key]
                cv.delete("all")
                fw = int(140 * max(0.0, min(1.0, val / 100.0)))
                draw_c = "#ff4d4d" if val < 25 else col
                if fw > 0:
                    cv.create_rectangle(0, 0, fw, 16, fill=draw_c, width=0)
                pct.config(text=f"{int(val)}%", fg=draw_c)

            for w_ch in snack_box.winfo_children():
                w_ch.destroy()
            inv = self._load_economy_data().get("inventory", {})
            snacks = [
                ("chip_silicio", "💾 Chip"),
                ("bateria_plasma", "🔋 Batería"),
                ("aceite_sintetico", "🛢️ Aceite"),
                ("galleta_ram", "🍪 Galleta"),
            ]
            has_any = False
            s_row = tk.Frame(snack_box, bg=theme["input_bg"])
            s_row.pack(fill=tk.X, padx=6, pady=6)
            for sk, slbl in snacks:
                cnt = inv.get(sk, 0)
                if cnt > 0:
                    has_any = True
                    tk.Button(s_row, text=f"{slbl} x{cnt}", font=("Consolas", 7, "bold"),
                              bg=theme["bg"], fg=theme["accent"], bd=1, relief="solid", cursor="hand2", pady=3,
                              command=lambda k=sk: [self.feed_martes(k), refresh_status()]).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
            if not has_any:
                tk.Button(s_row, text="🏪 Comprar Snacks en Mart-Mart", font=("Consolas", 8, "bold"),
                          bg=theme["accent"], fg="#000000", bd=0, cursor="hand2", pady=4,
                          command=self.open_mart_mart).pack(fill=tk.X)

        def auto_tick():
            if pw_win.winfo_exists():
                refresh_status()
                pw_win.after(1000, auto_tick)

        pw_win.bind("<Escape>", lambda e: pw_win.destroy())
        auto_tick()
        pw_win.focus_force()

    def open_stats_dialog(self):
        """Ventana de Estadísticas del Jugador (v1.2.1)."""
        if hasattr(self, 'stats_window') and self.stats_window and self.stats_window.winfo_exists():
            self.stats_window.lift()
            self.stats_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        stw = tk.Toplevel(self.root)
        self.stats_window = stw
        stw.title("Estadísticas - Martes")
        stw.attributes("-topmost", True)
        stw.overrideredirect(True)
        stw.config(bg=theme["accent"])

        w, h = 345, 360
        px = max(10, min(int(self.pos_x + self.win_w / 2 - w / 2), self.screen_w - w - 10))
        py = max(10, int(self.pos_y - h - 10))
        stw.geometry(f"{w}x{h}+{px}+{py}")

        def start_drag(e):
            stw._dx, stw._dy = e.x, e.y
        def do_drag(e):
            nx = max(5, min(stw.winfo_x() + e.x - stw._dx, self.screen_w - w - 5))
            ny = max(5, min(stw.winfo_y() + e.y - stw._dy, self.screen_h - h - 5))
            stw.geometry(f"+{nx}+{ny}")

        inner = tk.Frame(stw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="📊 ESTADÍSTICAS", font=("Consolas", 10, "bold"), fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["accent"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: stw.destroy())

        summary_lbl = tk.Label(inner, text="", font=("Consolas", 8, "bold"), fg="#ffd33d", bg=theme["input_bg"], pady=5)
        summary_lbl.pack(fill=tk.X, padx=10, pady=(0, 6))

        list_box = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        list_box.pack(fill=tk.BOTH, expand=True, padx=10, pady=2)

        val_labels = {}
        rows_spec = [
            ("coins_earned", "🪙 Monedas ganadas"),
            ("coins_spent", "💸 Monedas gastadas"),
            ("minigames_won", "🎮 Minijuegos completados"),
            ("flowers_grown", "🌸 Flores cosechadas"),
            ("satellites_launched", "🚀 Satélites lanzados"),
            ("signals_received", "📡 Señales recibidas"),
            ("times_petted", "🤗 Veces acariciado"),
            ("snacks_eaten", "🍪 Snacks comidos"),
        ]
        for k, label_txt in rows_spec:
            r = tk.Frame(list_box, bg=theme["input_bg"])
            r.pack(fill=tk.X, padx=8, pady=3)
            tk.Label(r, text=label_txt, font=("Consolas", 8), fg=theme["text"], bg=theme["input_bg"], anchor="w").pack(side=tk.LEFT)
            vl = tk.Label(r, text="0", font=("Consolas", 9, "bold"), fg=theme["accent"], bg=theme["input_bg"], anchor="e")
            vl.pack(side=tk.RIGHT)
            val_labels[k] = vl

        def refresh_stats():
            if not stw.winfo_exists():
                return
            d = self._load_economy_data()
            st_d = d.get("stats", {})
            coins = d.get("mart_coins", 0)
            frags = d.get("inventory", {}).get("code_fragments", 0)
            fleet_cnt = len(self._ensure_satellite_fleet(d).get("fleet", []))
            summary_lbl.config(text=f"🪙 {coins}  |  🧩 {frags} Frag.  |  🛰️ {fleet_cnt} Satélites")
            for k, vl in val_labels.items():
                vl.config(text=str(st_d.get(k, 0)))

        bot_f = tk.Frame(inner, bg=theme["bg"])
        bot_f.pack(fill=tk.X, padx=10, pady=(6, 8))
        tk.Button(bot_f, text="🔄 Actualizar", font=("Consolas", 8, "bold"), bg=theme["input_bg"], fg=theme["accent"],
                  bd=0, relief="flat", highlightthickness=0, cursor="hand2", padx=10, pady=4,
                  command=refresh_stats).pack(side=tk.LEFT)
        tk.Button(bot_f, text="Cerrar", font=("Consolas", 8, "bold"), bg=theme["border"], fg=theme["text"],
                  bd=0, relief="flat", highlightthickness=0, cursor="hand2", padx=10, pady=4,
                  command=stw.destroy).pack(side=tk.RIGHT)

        def auto_tick_stats():
            if stw.winfo_exists():
                refresh_stats()
                stw.after(1000, auto_tick_stats)

        auto_tick_stats()
        stw.bind("<Escape>", lambda e: stw.destroy())
        stw.focus_force()

    def open_achievements_dialog(self):
        """Ventana de Logros desbloqueables con recompensas (v1.2.2)."""
        if hasattr(self, 'ach_window') and self.ach_window and self.ach_window.winfo_exists():
            self.ach_window.lift()
            self.ach_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        aw = tk.Toplevel(self.root)
        self.ach_window = aw
        aw.title("Logros - Martes")
        aw.attributes("-topmost", True)
        aw.overrideredirect(True)
        aw.config(bg=theme["accent"])

        w, h = 370, 395
        px = max(10, min(int(self.pos_x + self.win_w / 2 - w / 2), self.screen_w - w - 10))
        py = max(10, int(self.pos_y - h - 10))
        aw.geometry(f"{w}x{h}+{px}+{py}")

        def start_drag(e):
            aw._dx, aw._dy = e.x, e.y
        def do_drag(e):
            nx = max(5, min(aw.winfo_x() + e.x - aw._dx, self.screen_w - w - 5))
            ny = max(5, min(aw.winfo_y() + e.y - aw._dy, self.screen_h - h - 5))
            aw.geometry(f"+{nx}+{ny}")

        inner = tk.Frame(aw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🏆 LOGROS", font=("Consolas", 10, "bold"), fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        tk.Button(
            top_f, text="🃏 Cromos", font=("Consolas", 7, "bold"),
            bg=theme["input_bg"], fg="#ffd54f", bd=1, relief="solid", cursor="hand2", padx=6, pady=1,
            command=self.open_trading_cards_album
        ).pack(side=tk.LEFT, padx=(8, 0))
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["accent"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: aw.destroy())

        prog_lbl = tk.Label(inner, text="", font=("Consolas", 8, "bold"), fg="#ffd33d", bg=theme["input_bg"], pady=5)
        prog_lbl.pack(fill=tk.X, padx=10, pady=(0, 6))

        scroll_wrap = tk.Frame(inner, bg=theme["bg"])
        scroll_wrap.pack(fill=tk.BOTH, expand=True, padx=10, pady=2)
        cv = tk.Canvas(scroll_wrap, bg=theme["bg"], highlightthickness=0)
        sb = tk.Scrollbar(scroll_wrap, orient="vertical", command=cv.yview)
        list_f = tk.Frame(cv, bg=theme["bg"])
        list_f.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cw_id = cv.create_window((0, 0), window=list_f, anchor="nw")
        cv.bind("<Configure>", lambda e: cv.itemconfig(cw_id, width=e.width))
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        def _on_wheel(e):
            if cv.winfo_exists():
                if getattr(e, "num", None) == 4:
                    cv.yview_scroll(-1, "units")
                elif getattr(e, "num", None) == 5:
                    cv.yview_scroll(1, "units")
                elif e.delta:
                    cv.yview_scroll(int(-1 * (e.delta / 120)), "units")
        cv.bind_all("<MouseWheel>", _on_wheel)
        cv.bind_all("<Button-4>", _on_wheel)
        cv.bind_all("<Button-5>", _on_wheel)
        def _unbind_wheel(e):
            if e.widget == aw:
                for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                    try: cv.unbind_all(seq)
                    except Exception: pass
        aw.bind("<Destroy>", _unbind_wheel)

        def render_ach():
            if not aw.winfo_exists():
                return
            for ch in list_f.winfo_children():
                ch.destroy()
            d = self._load_economy_data()
            self._check_achievements(d)
            unlocked = set(d.get("achievements", []))
            defs = self._get_achievements_defs()
            tl.config(text=f"🏆 LOGROS ({len(unlocked)}/{len(defs)})")
            prog_lbl.config(text=f"Desbloqueados: {len(unlocked)} de {len(defs)}  |  🪙 {d.get('mart_coins', 0)}")

            for aid, title, desc, stat_k, req, reward in defs:
                is_un = aid in unlocked
                cur_val = min(req, self._get_achievement_progress(d, stat_k))
                card = tk.Frame(list_f, bg=theme["input_bg"], bd=1, relief="solid",
                                highlightbackground="#88ff88" if is_un else theme["border"], highlightthickness=1)
                card.pack(fill=tk.X, pady=3)
                r1 = tk.Frame(card, bg=theme["input_bg"])
                r1.pack(fill=tk.X, padx=6, pady=(4, 1))
                tk.Label(r1, text=title, font=("Consolas", 8, "bold"),
                         fg="#88ff88" if is_un else theme["text"], bg=theme["input_bg"]).pack(side=tk.LEFT)
                badge_txt = f"✅ +{reward} 🪙" if is_un else f"{cur_val}/{req} (+{reward} 🪙)"
                tk.Label(r1, text=badge_txt, font=("Consolas", 7, "bold"),
                         fg="#ffd33d" if is_un else theme["border"], bg=theme["input_bg"]).pack(side=tk.RIGHT)
                tk.Label(card, text=desc, font=("Consolas", 7),
                         fg=theme["text"] if is_un else theme["border"], bg=theme["input_bg"],
                         anchor="w", justify=tk.LEFT, wraplength=330).pack(fill=tk.X, padx=6, pady=(0, 4))

        render_ach()
        tk.Button(inner, text="Cerrar", font=("Consolas", 8, "bold"), bg=theme["border"], fg=theme["text"],
                  bd=0, relief="flat", highlightthickness=0, cursor="hand2", padx=10, pady=4,
                  command=aw.destroy).pack(anchor="e", padx=10, pady=(4, 8))
        aw.bind("<Escape>", lambda e: aw.destroy())
        aw.focus_force()

    def toggle_cosmetic(self, cosmetic_key):
        """Equipa o desequipa un cosmético (pijama o calabaza)."""
        data = self._load_economy_data()
        eq = data.setdefault("equipped", {"pijama": False, "calabaza": False})
        current_state = eq.get(cosmetic_key, False)
        new_state = not current_state
        eq[cosmetic_key] = new_state
        if new_state:
            other = "calabaza" if cosmetic_key == "pijama" else "pijama"
            eq[other] = False
        self.equipped_cosmetics = eq
        self._save_economy_data(data)

        try:
            import winsound
            winsound.Beep(784, 60)
            winsound.Beep(1046, 100)
        except Exception:
            pass

        self.do_hop(height=-8.0)
        if cosmetic_key == "pijama":
            msg = "¡A ponerse cómodos! 👕✨ Pijama estelar activada." if new_state else "Pijama guardada. ¡De vuelta al traje normal! 🪐"
        else:
            msg = "¡BOO! 🎃 Casco de calabaza espeluznante equipado." if new_state else "Casco de calabaza retirado. ¡Hola de nuevo!"
        self.show_speech_bubble(msg, duration_ms=4000)
        self._update_sprite_image()

    def open_simon_minigame(self):
        """Minijuego Simón Dice (4 luces, secuencia de 5 pasos) para ganar Fragmentos de Código."""
        if hasattr(self, 'simon_window') and self.simon_window and self.simon_window.winfo_exists():
            self.simon_window.lift()
            self.simon_window.focus_force()
            return

        if self.is_sleeping:
            self.wake_up()

        theme = PALETTE_THEMES[self.current_palette]
        sw = tk.Toplevel(self.root)
        self.simon_window = sw
        sw.title("Simón Dice - Memoria Marciana")
        sw.attributes("-topmost", True)
        sw.overrideredirect(True)
        sw.config(bg=theme["border"])

        ico_path = os.path.join(ASSETS_DIR, "martes.ico")
        if os.path.exists(ico_path):
            try: sw.iconbitmap(ico_path)
            except Exception: pass

        pw, ph = 330, 395
        px = int(self.pos_x + (self.win_w / 2) - (pw / 2))
        py = int(self.pos_y - ph - 10)
        if py < 10:
            py = int(self.pos_y + self.win_h + 10)
        px = max(10, min(px, self.screen_w - pw - 10))
        sw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(event):
            sw._drag_start_x = event.x
            sw._drag_start_y = event.y
        def do_drag(event):
            dx = event.x - sw._drag_start_x
            dy = event.y - sw._drag_start_y
            sw.geometry(f"+{sw.winfo_x() + dx}+{sw.winfo_y() + dy}")

        inner = tk.Frame(sw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        top_f.bind("<Button-1>", start_drag)
        top_f.bind("<B1-Motion>", do_drag)

        title_lbl = tk.Label(top_f, text="🧠 SIMÓN DICE (5 LUCES) ✨", font=("Consolas", 9, "bold"), fg=theme["accent"], bg=theme["bg"])
        title_lbl.pack(side=tk.LEFT)
        title_lbl.bind("<Button-1>", start_drag)
        title_lbl.bind("<B1-Motion>", do_drag)

        close_btn = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        close_btn.pack(side=tk.RIGHT)
        close_btn.bind("<Button-1>", lambda e: sw.destroy())

        # Barra de estado y fragmentos
        info_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        info_f.pack(fill=tk.X, padx=10, pady=(2, 6))

        round_lbl = tk.Label(info_f, text="Ronda: 0 / 5", font=("Consolas", 8, "bold"), fg=theme["text"], bg=theme["input_bg"])
        round_lbl.pack(side=tk.LEFT, padx=8, pady=4)

        frag_lbl = tk.Label(info_f, text="🧩 Fragmentos: 0", font=("Consolas", 8, "bold"), fg=theme["accent"], bg=theme["input_bg"])
        frag_lbl.pack(side=tk.RIGHT, padx=8, pady=4)

        status_lbl = tk.Label(inner, text="Recuerda 5 luces para ganar 1 🧩 Fragmento", font=("Consolas", 8), fg=theme["text"], bg=theme["bg"])
        status_lbl.pack(pady=(0, 6))

        # 4 Luces (Verde, Marte, Cyber, Hielo)
        pads_cfg = [
            {"name": "[1] VERDE", "off": "#184229", "on": "#4cff88", "freq": 523},
            {"name": "[2] MARTE", "off": "#5e2409", "on": "#ff8822", "freq": 659},
            {"name": "[3] CYBER", "off": "#3e1257", "on": "#d955ff", "freq": 784},
            {"name": "[4] HIELO", "off": "#0e3e59", "on": "#3be2ff", "freq": 1046},
        ]

        grid_f = tk.Frame(inner, bg=theme["bg"])
        grid_f.pack(padx=14, pady=4)

        pad_btns = []
        state = {
            "sequence": [],
            "round": 0,
            "user_idx": 0,
            "accepting": False,
            "playing_seq": False,
        }

        def refresh_fragments():
            d = self._load_economy_data()
            qty = d.get("inventory", {}).get("code_fragments", 0)
            frag_lbl.config(text=f"🧩 Fragmentos: {qty}")

        def beep_async(freq, dur):
            def _b():
                try:
                    import winsound
                    winsound.Beep(freq, dur)
                except Exception:
                    pass
            threading.Thread(target=_b, daemon=True).start()

        def flash_pad(idx, duration_ms=320):
            if not sw.winfo_exists():
                return
            cfg = pads_cfg[idx]
            btn = pad_btns[idx]
            btn.config(bg=cfg["on"], fg="#000000")
            beep_async(cfg["freq"], max(80, duration_ms - 60))
            sw.after(duration_ms, lambda: btn.winfo_exists() and btn.config(bg=cfg["off"], fg="#ffffff"))

        def play_round_sequence(step=0):
            if not sw.winfo_exists():
                return
            r = state["round"]
            if step >= r:
                state["playing_seq"] = False
                state["accepting"] = True
                state["user_idx"] = 0
                status_lbl.config(text=f"¡Tu turno! Repite {r} luz/luces (0/{r})", fg=theme["accent"])
                return

            pad_idx = state["sequence"][step]
            flash_pad(pad_idx, duration_ms=340)
            sw.after(520, lambda: play_round_sequence(step + 1))

        def start_game():
            if state["playing_seq"]:
                return
            state["sequence"] = [random.randint(0, 3) for _ in range(5)]
            state["round"] = 1
            state["user_idx"] = 0
            state["accepting"] = False
            state["playing_seq"] = True
            start_btn.config(text="⏳ Jugando...", state=tk.DISABLED)
            round_lbl.config(text="Ronda: 1 / 5")
            status_lbl.config(text="Observa la secuencia...", fg=theme["text"])
            sw.after(400, lambda: play_round_sequence(0))

        def on_pad_press(idx):
            if not state["accepting"] or state["playing_seq"]:
                return
            flash_pad(idx, duration_ms=220)
            expected = state["sequence"][state["user_idx"]]
            if idx != expected:
                # Fallo
                state["accepting"] = False
                beep_async(220, 260)
                status_lbl.config(text=f"¡Ups! Fallaste en la ronda {state['round']}.", fg="#ff6666")
                start_btn.config(text="🔄 Reintentar", state=tk.NORMAL)
                return

            state["user_idx"] += 1
            r = state["round"]
            if state["user_idx"] < r:
                status_lbl.config(text=f"¡Bien! ({state['user_idx']}/{r})", fg=theme["accent"])
                return

            # Completó la ronda actual
            state["accepting"] = False
            if r >= 5:
                # ¡Victoria! +1 Fragmento de Código
                d = self._load_economy_data()
                inv = d.setdefault("inventory", {})
                inv["code_fragments"] = inv.get("code_fragments", 0) + 1
                self._inc_stat("minigames_won", 1, d)
                self._save_economy_data(d)
                refresh_fragments()

                def victory_fanfare():
                    try:
                        import winsound
                        for f_hz, ms in [(523, 70), (659, 70), (784, 70), (1046, 160)]:
                            winsound.Beep(f_hz, ms)
                    except Exception:
                        pass
                threading.Thread(target=victory_fanfare, daemon=True).start()

                self.do_hop(height=-8.0)
                self.show_speech_bubble("¡Increíble memoria! 🧠✨ Ganaste +1 🧩 Fragmento de Código (útil para el Satélite o Mart-Mart).", duration_ms=4500)
                status_lbl.config(text="🎉 ¡GANASTE! +1 🧩 Fragmento de Código", fg="#88ff88")
                start_btn.config(text="▶ Jugar otra vez", state=tk.NORMAL)
            else:
                state["round"] += 1
                state["playing_seq"] = True
                round_lbl.config(text=f"Ronda: {state['round']} / 5")
                status_lbl.config(text="¡Correcto! Siguiente ronda...", fg="#88ff88")
                sw.after(700, lambda: play_round_sequence(0))

        for i, cfg in enumerate(pads_cfg):
            r_idx, c_idx = divmod(i, 2)
            btn = tk.Button(
                grid_f, text=cfg["name"], font=("Consolas", 9, "bold"),
                width=14, height=4, bg=cfg["off"], fg="#ffffff",
                activebackground=cfg["on"], activeforeground="#000000",
                bd=2, relief="ridge", cursor="hand2",
                command=lambda idx=i: on_pad_press(idx)
            )
            btn.grid(row=r_idx, column=c_idx, padx=5, pady=5)
            pad_btns.append(btn)

        # Atajos de teclado 1, 2, 3, 4 y Escape
        sw.bind("1", lambda e: on_pad_press(0))
        sw.bind("2", lambda e: on_pad_press(1))
        sw.bind("3", lambda e: on_pad_press(2))
        sw.bind("4", lambda e: on_pad_press(3))
        sw.bind("<Escape>", lambda e: sw.destroy())

        btn_bar = tk.Frame(inner, bg=theme["bg"])
        btn_bar.pack(fill=tk.X, padx=14, pady=(8, 10))

        start_btn = tk.Button(btn_bar, text="▶ Jugar", font=("Consolas", 9, "bold"),
                              bg=theme["accent"], fg="#000000", bd=0, cursor="hand2",
                              padx=14, pady=5, command=start_game)
        start_btn.pack(side=tk.LEFT)

        close_btn2 = tk.Button(btn_bar, text="Cerrar", font=("Consolas", 8),
                               bg=theme["border"], fg=theme["text"], bd=0, cursor="hand2",
                               padx=10, pady=5, command=sw.destroy)
        close_btn2.pack(side=tk.RIGHT)

        refresh_fragments()
        sw.focus_force()

    def open_wardrobe(self):
        """Abre el Armario de Martes para cambiar de disfraz al instante (v1.1.0)."""
        if hasattr(self, 'wardrobe_window') and self.wardrobe_window and self.wardrobe_window.winfo_exists():
            self.wardrobe_window.lift()
            self.wardrobe_window.focus_force()
            return

        if self.is_sleeping:
            self.wake_up()

        theme = PALETTE_THEMES[self.current_palette]
        ww = tk.Toplevel(self.root)
        self.wardrobe_window = ww
        ww.title("Armario de Martes")
        ww.attributes("-topmost", True)
        ww.overrideredirect(True)
        ww.config(bg=theme["border"])

        ico_path = os.path.join(ASSETS_DIR, "martes.ico")
        if os.path.exists(ico_path):
            try: ww.iconbitmap(ico_path)
            except Exception: pass

        pw, ph = 390, 415
        px = int(self.pos_x + (self.win_w / 2) - (pw / 2))
        py = int(self.pos_y - ph - 10)
        if py < 10:
            py = int(self.pos_y + self.win_h + 10)
        px = max(10, min(px, self.screen_w - pw - 10))
        ww.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(event):
            ww._drag_start_x = event.x
            ww._drag_start_y = event.y
        def do_drag(event):
            dx = event.x - ww._drag_start_x
            dy = event.y - ww._drag_start_y
            ww.geometry(f"+{ww.winfo_x() + dx}+{ww.winfo_y() + dy}")

        inner = tk.Frame(ww, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        top_f.bind("<Button-1>", start_drag)
        top_f.bind("<B1-Motion>", do_drag)

        title_lbl = tk.Label(top_f, text="👕 ARMARIO DE MARTES 🎃", font=("Consolas", 10, "bold"), fg=theme["accent"], bg=theme["bg"])
        title_lbl.pack(side=tk.LEFT)
        title_lbl.bind("<Button-1>", start_drag)
        title_lbl.bind("<B1-Motion>", do_drag)

        close_btn = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        close_btn.pack(side=tk.RIGHT)
        close_btn.bind("<Button-1>", lambda e: ww.destroy())

        # Vista previa en vivo
        preview_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        preview_f.pack(fill=tk.X, padx=10, pady=(2, 6))

        preview_img_lbl = tk.Label(preview_f, bg=theme["input_bg"])
        preview_img_lbl.pack(side=tk.LEFT, padx=10, pady=4)

        preview_txt_f = tk.Frame(preview_f, bg=theme["input_bg"])
        preview_txt_f.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4, pady=6)
        active_name_lbl = tk.Label(preview_txt_f, text="", font=("Consolas", 9, "bold"), fg=theme["accent"], bg=theme["input_bg"], anchor="w")
        active_name_lbl.pack(fill=tk.X)
        active_desc_lbl = tk.Label(preview_txt_f, text="", font=("Consolas", 7), fg=theme["text"], bg=theme["input_bg"], anchor="w", wraplength=230, justify=tk.LEFT)
        active_desc_lbl.pack(fill=tk.X, pady=(2, 0))

        cards_frame = tk.Frame(inner, bg=theme["bg"])
        cards_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=2)

        def equip_classic():
            d = self._load_economy_data()
            eq = d.setdefault("equipped", {"pijama": False, "calabaza": False})
            eq["pijama"] = False
            eq["calabaza"] = False
            self.equipped_cosmetics = eq
            self._save_economy_data(d)
            self.do_hop(height=-6.0)
            self.show_speech_bubble("¡De vuelta al traje espacial clásico! 🪐", duration_ms=3000)
            self._update_sprite_image()
            refresh_wardrobe()

        def equip_costume(cos_k):
            d = self._load_economy_data()
            eq = d.setdefault("equipped", {"pijama": False, "calabaza": False})
            if not eq.get(cos_k, False):
                self.toggle_cosmetic(cos_k)
            refresh_wardrobe()

        def open_shop_from_wardrobe():
            ww.destroy()
            self.open_mart_mart()

        def refresh_wardrobe():
            for w in cards_frame.winfo_children():
                w.destroy()

            d = self._load_economy_data()
            inv = d.get("inventory", {})
            eq = d.get("equipped", {})
            pal = self.current_palette

            if eq.get("calabaza"):
                prev_key = "calabaza_center"
                active_name_lbl.config(text="🎃 Casco de Calabaza")
                active_desc_lbl.config(text="¡Modo espeluznante! Incluye animación exclusiva ¡BOO!.")
            elif eq.get("pijama"):
                prev_key = "pijama_center"
                active_name_lbl.config(text="👕 Pijama Estelar")
                active_desc_lbl.config(text="¡Modo acogedor! Incluye animación exclusiva de café caliente.")
            else:
                prev_key = "center"
                active_name_lbl.config(text="🪐 Traje Clásico")
                active_desc_lbl.config(text="El look marciano original listo para cualquier aventura.")

            ww._thumbs = []
            try:
                p_img = self.frames[pal].get(prev_key, self.frames[pal]["center"]).subsample(2, 2)
                ww._thumbs.append(p_img)
                preview_img_lbl.config(image=p_img)
            except Exception:
                pass

            # Tarjeta 1: Clásico
            is_classic = not eq.get("pijama") and not eq.get("calabaza")
            c1 = tk.Frame(cards_frame, bg=theme["input_bg"], bd=1, relief="solid")
            c1.pack(fill=tk.X, pady=3)
            try:
                th0 = self.frames[pal]["center"].subsample(3, 3)
                ww._thumbs.append(th0)
                tk.Label(c1, image=th0, bg=theme["input_bg"]).pack(side=tk.LEFT, padx=6, pady=2)
            except Exception:
                pass
            t1 = tk.Frame(c1, bg=theme["input_bg"])
            t1.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4, pady=4)
            tk.Label(t1, text="🪐 Traje Clásico (Sin disfraz)", font=("Consolas", 8, "bold"), fg=theme["text"], bg=theme["input_bg"], anchor="w").pack(fill=tk.X)
            tk.Label(t1, text="Siempre disponible en tu armario.", font=("Consolas", 6), fg=theme["border"], bg=theme["input_bg"], anchor="w").pack(fill=tk.X)
            if is_classic:
                tk.Label(c1, text="✓ Puesto", font=("Consolas", 7, "bold"), fg="#88ff88", bg=theme["input_bg"]).pack(side=tk.RIGHT, padx=8)
            else:
                tk.Button(c1, text="Ponerse", font=("Consolas", 7, "bold"), bg=theme["accent"], fg="#000",
                          bd=0, cursor="hand2", padx=8, pady=3, command=equip_classic).pack(side=tk.RIGHT, padx=8)

            # Tarjetas 2 y 3: Pijama & Calabaza
            outfits = [
                ("pijama", "pijama_estelar", "pijama_center", "👕 Pijama Estelar", "35 🪙 en Mart-Mart", "☕ Café", self.start_pijama_coffee),
                ("calabaza", "casco_calabaza", "calabaza_center", "🎃 Casco de Calabaza", "40 🪙 en Mart-Mart", "🎃 ¡BOO!", self.start_calabaza_boo),
            ]
            for cos_k, inv_k, spr_k, name, price_txt, anim_lbl, anim_fn in outfits:
                owned = inv.get(inv_k, 0) > 0
                equipped = eq.get(cos_k, False)
                card = tk.Frame(cards_frame, bg=theme["input_bg"], bd=1, relief="solid")
                card.pack(fill=tk.X, pady=3)
                try:
                    th = self.frames[pal].get(spr_k, self.frames[pal]["center"]).subsample(3, 3)
                    ww._thumbs.append(th)
                    tk.Label(card, image=th, bg=theme["input_bg"]).pack(side=tk.LEFT, padx=6, pady=2)
                except Exception:
                    pass
                tf = tk.Frame(card, bg=theme["input_bg"])
                tf.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4, pady=4)
                tk.Label(tf, text=name, font=("Consolas", 8, "bold"),
                         fg=theme["accent"] if owned else theme["border"], bg=theme["input_bg"], anchor="w").pack(fill=tk.X)
                st_txt = "Desbloqueado en tu armario" if owned else f"Bloqueado ({price_txt})"
                tk.Label(tf, text=st_txt, font=("Consolas", 6), fg=theme["text"] if owned else theme["border"], bg=theme["input_bg"], anchor="w").pack(fill=tk.X)

                if owned:
                    if equipped:
                        tk.Button(card, text=anim_lbl, font=("Consolas", 7, "bold"), bg="#346856", fg="#fff",
                                  bd=0, cursor="hand2", padx=6, pady=3, command=anim_fn).pack(side=tk.RIGHT, padx=(2, 8))
                        tk.Label(card, text="✓ Puesto", font=("Consolas", 7, "bold"), fg="#88ff88", bg=theme["input_bg"]).pack(side=tk.RIGHT, padx=4)
                    else:
                        tk.Button(card, text="Equipar", font=("Consolas", 7, "bold"), bg=theme["accent"], fg="#000",
                                  bd=0, cursor="hand2", padx=8, pady=3, command=lambda k=cos_k: equip_costume(k)).pack(side=tk.RIGHT, padx=8)
                else:
                    tk.Button(card, text="🏪 Tienda", font=("Consolas", 7, "bold"), bg=theme["border"], fg=theme["text"],
                              bd=0, cursor="hand2", padx=6, pady=3, command=open_shop_from_wardrobe).pack(side=tk.RIGHT, padx=8)

        btn_bar = tk.Frame(inner, bg=theme["bg"])
        btn_bar.pack(fill=tk.X, padx=10, pady=(4, 8))
        tk.Button(btn_bar, text="🏪 Ir a Mart-Mart", font=("Consolas", 8, "bold"), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=8, pady=4, command=open_shop_from_wardrobe).pack(side=tk.LEFT)
        tk.Button(btn_bar, text="Cerrar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=10, pady=4, command=ww.destroy).pack(side=tk.RIGHT)

        ww.bind("<Escape>", lambda e: ww.destroy())
        refresh_wardrobe()
        ww.focus_force()

    def _reposition_bug_game(self):
        bw = getattr(self, "bug_window", None)
        if not bw or not bw.winfo_exists():
            return
        pw, ph = 350, 365
        tx = int(self.pos_x + (self.win_w / 2) - (pw / 2))
        ty = int(self.pos_y - ph - 10)
        if ty < 10:
            ty = int(self.pos_y + self.win_h + 10)
        tx = max(10, min(tx, self.screen_w - pw - 10))
        bw.geometry(f"{pw}x{ph}+{tx}+{ty}")

    def open_bug_squash_minigame(self):
        """Minijuego 3x3 estilo Duck OS: instrucciones cortas (MOVE, DRAW, IF...) donde brotan bugs."""
        if hasattr(self, 'bug_window') and self.bug_window and self.bug_window.winfo_exists():
            self.bug_window.lift()
            self.bug_window.focus_force()
            return

        if self.is_sleeping:
            self.wake_up()

        theme = PALETTE_THEMES[self.current_palette]
        bw = tk.Toplevel(self.root)
        self.bug_window = bw
        bw.title("Duck-OS Depurador - Aplasta el Bug")
        bw.attributes("-topmost", True)
        bw.overrideredirect(True)
        bw.config(bg=theme["border"])

        ico_path = os.path.join(ASSETS_DIR, "martes.ico")
        if os.path.exists(ico_path):
            try: bw.iconbitmap(ico_path)
            except Exception: pass

        self._reposition_bug_game()

        inner = tk.Frame(bw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tk.Label(top_f, text="👾 DUCK-OS DEPURADOR (3x3) 💻", font=("Consolas", 9, "bold"),
                 fg=theme["accent"], bg=theme["bg"]).pack(side=tk.LEFT)

        close_btn = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"),
                             fg=theme["border"], bg=theme["bg"], cursor="hand2")
        close_btn.pack(side=tk.RIGHT)
        close_btn.bind("<Button-1>", lambda e: bw.destroy())

        hud_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        hud_f.pack(fill=tk.X, padx=10, pady=(2, 6))
        score_lbl = tk.Label(hud_f, text="Bugs: 0", font=("Consolas", 8, "bold"), fg="#88ff88", bg=theme["input_bg"])
        score_lbl.pack(side=tk.LEFT, padx=8, pady=4)
        time_lbl = tk.Label(hud_f, text="Tiempo: 20s", font=("Consolas", 8, "bold"), fg=theme["accent"], bg=theme["input_bg"])
        time_lbl.pack(side=tk.RIGHT, padx=8, pady=4)

        grid_box = tk.Frame(inner, bg="#0d1117", bd=1, relief="solid", padx=6, pady=6)
        grid_box.pack(padx=10, pady=2)

        instructions = ["MOVE", "DRAW", "IF", "LOOP", "JUMP", "WAIT", "PLAY", "SAVE", "END"]
        bug_img = self.frames.get(self.current_palette, {}).get("bug_sprite")
        bw._bug_img_ref = bug_img

        slots = []
        state = {"running": False, "score": 0, "time_left": 20}

        def beep_async(freq, dur):
            def _b():
                try:
                    import winsound
                    winsound.Beep(freq, dur)
                except Exception:
                    pass
            threading.Thread(target=_b, daemon=True).start()

        def clear_slot(idx, expected_gen=None):
            if not bw.winfo_exists():
                return
            s = slots[idx]
            if expected_gen is not None and s["gen"] != expected_gen:
                return
            s["active"] = False
            s["btn"].config(
                image="", text=s["op"], bg="#161b22", fg="#9ecbff",
                cursor="arrow", state=tk.DISABLED
            )

        def hit_slot(idx):
            if not state["running"] or not bw.winfo_exists():
                return
            s = slots[idx]
            if not s["active"]:
                return
            s["active"] = False
            s["gen"] += 1
            fix_gen = s["gen"]
            s["btn"].config(image="", text="✓ FIX", bg="#238636", fg="#ffffff", state=tk.DISABLED)
            state["score"] += 1
            score_lbl.config(text=f"Bugs: {state['score']}")
            beep_async(988, 45)
            bw.after(200, lambda i=idx, g=fix_gen: clear_slot(i, g))

        for idx, op in enumerate(instructions):
            r, c = divmod(idx, 3)
            cell = tk.Frame(grid_box, width=88, height=60, bg="#0d1117")
            cell.pack_propagate(False)
            cell.grid(row=r, column=c, padx=4, pady=4)
            btn = tk.Button(
                cell, text=op, font=("Consolas", 9, "bold"),
                bg="#161b22", fg="#9ecbff", activebackground="#da3633",
                bd=1, relief="ridge",
                state=tk.DISABLED, disabledforeground="#9ecbff",
                command=lambda i=idx: hit_slot(i)
            )
            btn.pack(fill=tk.BOTH, expand=True)
            slots.append({"op": op, "btn": btn, "active": False, "gen": 0})

        status_lbl = tk.Label(inner, text="¡Aplasta los bugs que aparecen en las instrucciones!",
                              font=("Consolas", 7), fg=theme["text"], bg=theme["bg"])
        status_lbl.pack(pady=(6, 2))

        def spawn_bug():
            if not state["running"] or not bw.winfo_exists():
                return
            free = [i for i, s in enumerate(slots) if not s["active"]]
            if free:
                idx = random.choice(free)
                s = slots[idx]
                s["active"] = True
                s["gen"] += 1
                cur_gen = s["gen"]
                if bug_img:
                    s["btn"].config(
                        image=bug_img, text="", bg="#3b1219",
                        cursor="hand2", state=tk.NORMAL
                    )
                else:
                    s["btn"].config(
                        text="👾 BUG", bg="#da3633", fg="#ffffff",
                        cursor="hand2", state=tk.NORMAL
                    )
                bw.after(1500, lambda i=idx, g=cur_gen: clear_slot(i, g) if slots[i]["active"] and slots[i]["gen"] == g else None)
            if state["running"]:
                bw.after(random.randint(450, 720), spawn_bug)

        def tick_timer():
            if not state["running"] or not bw.winfo_exists():
                return
            state["time_left"] -= 1
            time_lbl.config(text=f"Tiempo: {state['time_left']}s")
            if state["time_left"] <= 0:
                finish_game()
            else:
                bw.after(1000, tick_timer)

        def finish_game():
            state["running"] = False
            for i in range(len(slots)):
                clear_slot(i)
            sc = state["score"]
            coins_won = min(25, max(2, sc)) if sc > 0 else 0
            bonus_frag = sc >= 12
            if coins_won > 0:
                d = self._load_economy_data()
                d["mart_coins"] = d.get("mart_coins", 0) + coins_won
                self._inc_stat("coins_earned", coins_won, d)
                self._inc_stat("minigames_won", 1, d)
                if bonus_frag:
                    inv = d.setdefault("inventory", {})
                    inv["code_fragments"] = inv.get("code_fragments", 0) + 1
                self._save_economy_data(d)
                beep_async(1046, 120)
                self.do_hop(height=-8.0)

            extra = " + 1 🧩 Fragmento!" if bonus_frag else ""
            if coins_won > 0:
                status_lbl.config(text=f"🎉 ¡Depurado! {sc} bugs -> +{coins_won} 🪙{extra}", fg="#88ff88")
                self.show_speech_bubble(f"¡Instrucciones limpias! 👾 Aplastaste {sc} bugs y ganaste +{coins_won} 🪙{extra}", duration_ms=4500)
            else:
                status_lbl.config(text="Se acabó el tiempo. ¡Intenta cazar más bugs!", fg="#ff7b72")
            start_btn.config(text="▶ Jugar otra vez", state=tk.NORMAL)

        def start_game():
            if state["running"]:
                return
            state["running"] = True
            state["score"] = 0
            self.bopit_sprite = "bopit_idle"
            self._update_sprite_image()
            state["time_left"] = 20
            score_lbl.config(text="Bugs: 0")
            time_lbl.config(text="Tiempo: 20s")
            status_lbl.config(text="¡Haz clic en el bug antes de que desaparezca!", fg=theme["accent"])
            start_btn.config(text="⏳ Depurando...", state=tk.DISABLED)
            spawn_bug()
            bw.after(1000, tick_timer)

        btn_bar = tk.Frame(inner, bg=theme["bg"])
        btn_bar.pack(fill=tk.X, padx=10, pady=(4, 8))
        start_btn = tk.Button(btn_bar, text="▶ Empezar", font=("Consolas", 8, "bold"),
                              bg=theme["accent"], fg="#000", bd=0, cursor="hand2",
                              padx=12, pady=4, command=start_game)
        start_btn.pack(side=tk.LEFT)
        tk.Button(btn_bar, text="Cerrar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=10, pady=4, command=bw.destroy).pack(side=tk.RIGHT)

        bw.bind("<Escape>", lambda e: bw.destroy())
        bw.focus_force()

    def _make_overlay_sprite_win(self, x, y, photo_img=None, w=80, h=80):
        win = tk.Toplevel(self.root)
        win.attributes("-topmost", True)
        win.overrideredirect(True)
        trans_col = "#010101"
        win.config(bg=trans_col)
        try:
            win.attributes("-transparentcolor", trans_col)
        except Exception:
            pass
        x = max(5, min(int(x), self.screen_w - w - 5))
        y = max(5, min(int(y), self.screen_h - h - 5))
        win.geometry(f"{w}x{h}+{x}+{y}")
        cv = tk.Canvas(win, width=w, height=h, bg=trans_col, highlightthickness=0)
        cv.pack(fill=tk.BOTH, expand=True)
        item = cv.create_image(0, 0, anchor="nw", image=photo_img) if photo_img else None
        win._img_ref = photo_img
        if photo_img and os.name != 'nt' and sys.platform != 'darwin':
            win.after(50, lambda: apply_x11_sprite_mask(win, win._img_ref, 0, 0))
        return win, cv, item

    def _delivery_anchor_x(self):
        rx = int(self.pos_x + self.win_w + 8)
        if rx + 85 > self.screen_w:
            rx = int(self.pos_x - 88)
        return max(10, min(rx, self.screen_w - 90))

    def _launch_sell_rocket(self, coins_gain, item_desc, on_complete=None):
        """Lanza un cohete desde al lado de Martes; tras 3s despega hacia el portal azul arriba y acredita monedas."""
        pal = self.current_palette
        img_idle = self.frames.get(pal, {}).get("rocket_idle")
        img_fire = self.frames.get(pal, {}).get("rocket_fire")
        img_portal = self.portal_frames.get("launch")

        rx = self._delivery_anchor_x()
        ry = max(60, int(self.pos_y + 20))
        r_win, r_cv, r_item = self._make_overlay_sprite_win(rx, ry, img_idle)
        reward_entry = {"coins": coins_gain, "claimed": False}
        self._pending_sell_rewards.append(reward_entry)

        self.show_speech_bubble(f"🚀 ¡Cargando cohete de venta ({item_desc})! Despegue en 3s...", duration_ms=3000)

        def credit_reward():
            if reward_entry["claimed"]:
                return
            reward_entry["claimed"] = True
            d = self._load_economy_data()
            d["mart_coins"] = d.get("mart_coins", 0) + coins_gain
            self._inc_stat("coins_earned", coins_gain, d)
            self._save_economy_data(d)
            try:
                import winsound
                winsound.Beep(1046, 55)
                winsound.Beep(1318, 100)
            except Exception:
                pass
            self.do_hop(height=-8.0)
            self.show_speech_bubble(f"🌀🚀 ¡Entrega en el portal azul! +{coins_gain} 🪙 por {item_desc}", duration_ms=4000)
            if on_complete:
                try: on_complete()
                except Exception: pass

        def ignite():
            if not r_win.winfo_exists():
                credit_reward()
                return
            if img_fire and r_item:
                r_cv.itemconfig(r_item, image=img_fire)
                r_win._img_ref = img_fire
            try:
                import winsound
                winsound.Beep(440, 60)
                winsound.Beep(660, 80)
            except Exception:
                pass

            state = {"y": ry, "portal_win": None}

            def fly_step():
                if not r_win.winfo_exists():
                    credit_reward()
                    return
                state["y"] -= 10
                if state["y"] <= 95 and state["portal_win"] is None:
                    pw, _, _ = self._make_overlay_sprite_win(rx, 8, img_portal)
                    state["portal_win"] = pw
                if state["y"] <= 28:
                    try: r_win.destroy()
                    except Exception: pass
                    credit_reward()
                    if state["portal_win"] and state["portal_win"].winfo_exists():
                        self.root.after(450, lambda: state["portal_win"].winfo_exists() and state["portal_win"].destroy())
                    return
                r_win.geometry(f"80x80+{rx}+{int(state['y'])}")
                self.root.after(28, fly_step)

            fly_step()

        self.root.after(3000, ignite)

    def _launch_buy_delivery(self, apply_reward_fn, item_label, on_opened=None):
        """Portal verde -> baja cohete -> aterriza -> deja caja clicable y se va -> clic abre la compra."""
        pal = self.current_palette
        img_idle = self.frames.get(pal, {}).get("rocket_idle")
        img_fire = self.frames.get(pal, {}).get("rocket_fire")
        img_box = self.frames.get(pal, {}).get("delivery_box")
        img_portal = self.portal_frames.get("receive")

        rx = self._delivery_anchor_x()
        land_y = max(90, int(self.pos_y + 20))
        portal_y = max(10, land_y - 210)

        box_entry = {"apply": apply_reward_fn, "claimed": False}
        self._pending_buy_boxes.append(box_entry)

        p_win, _, _ = self._make_overlay_sprite_win(rx, portal_y, img_portal)
        r_win, r_cv, r_item = self._make_overlay_sprite_win(rx, portal_y + 16, img_fire)

        try:
            import winsound
            winsound.Beep(587, 50)
            winsound.Beep(880, 70)
        except Exception:
            pass

        state = {"y": portal_y + 16}

        def spawn_crate_and_leave():
            if r_win.winfo_exists() and img_idle and r_item:
                r_cv.itemconfig(r_item, image=img_idle)
                r_win._img_ref = img_idle
            if p_win.winfo_exists():
                self.root.after(350, lambda: p_win.winfo_exists() and p_win.destroy())

            box_x = rx
            box_y = land_y
            b_win, b_cv, _ = self._make_overlay_sprite_win(box_x, box_y, img_box)
            b_cv.config(cursor="hand2")
            self.show_speech_bubble(f"📦 ¡Llegó tu pedido ({item_label})! Haz clic en la caja para abrirlo.", duration_ms=4000)

            def open_crate(event=None):
                if box_entry["claimed"]:
                    return
                box_entry["claimed"] = True
                try:
                    apply_reward_fn()
                except Exception:
                    pass
                try:
                    import winsound
                    winsound.Beep(1046, 55)
                    winsound.Beep(1318, 95)
                except Exception:
                    pass
                self.do_hop(height=-8.0)
                self.show_speech_bubble(f"🎉 ¡Paquete abierto! Recibiste: {item_label} ✨", duration_ms=3500)
                if b_win.winfo_exists():
                    b_win.destroy()
                if on_opened:
                    try: on_opened()
                    except Exception: pass
                sat_cb = getattr(self, "_sat_refresh_cb", None)
                sat_w = getattr(self, "sat_window", None)
                if sat_cb and sat_w and sat_w.winfo_exists():
                    try: sat_cb()
                    except Exception: pass

            b_cv.bind("<Button-1>", open_crate)

            # Cohete vuelve a encenderse y se va arriba
            def rocket_depart():
                if not r_win.winfo_exists():
                    return
                if img_fire and r_item:
                    r_cv.itemconfig(r_item, image=img_fire)
                    r_win._img_ref = img_fire
                dep = {"y": land_y}
                def up_step():
                    if not r_win.winfo_exists():
                        return
                    dep["y"] -= 11
                    if dep["y"] <= -85:
                        r_win.destroy()
                        return
                    r_win.geometry(f"80x80+{rx}+{int(dep['y'])}")
                    self.root.after(26, up_step)
                up_step()

            self.root.after(450, rocket_depart)

        def descend_step():
            if not r_win.winfo_exists():
                spawn_crate_and_leave()
                return
            state["y"] += 9
            if state["y"] >= land_y:
                r_win.geometry(f"80x80+{rx}+{land_y}")
                spawn_crate_and_leave()
                return
            r_win.geometry(f"80x80+{rx}+{int(state['y'])}")
            self.root.after(28, descend_step)

        descend_step()

    def open_bopit_minigame(self):
        """Minijuego rápido ¡Bop-It! Marciano (4 acciones + tiempo decreciente) (v1.1.5)."""
        if hasattr(self, 'bopit_window') and self.bopit_window and self.bopit_window.winfo_exists():
            self.bopit_window.lift()
            self.bopit_window.focus_force()
            return

        if self.is_sleeping:
            self.wake_up()

        theme = PALETTE_THEMES[self.current_palette]
        bp = tk.Toplevel(self.root)
        self.bopit_window = bp
        self.bopit_sprite = "bopit_jump"
        self._update_sprite_image()
        bp.bind("<Destroy>", lambda e: self._update_sprite_image() if e.widget == bp else None)
        bp.title("¡Bop-It! Marciano")
        bp.attributes("-topmost", True)
        bp.overrideredirect(True)
        bp.config(bg=theme["border"])

        pw, ph = 350, 390
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = int(self.pos_y - ph - 10)
        if py < 10:
            py = int(self.pos_y + self.win_h + 10)
        bp.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            bp._dx, bp._dy = e.x, e.y
        def do_drag(e):
            bp.geometry(f"+{bp.winfo_x() + e.x - bp._dx}+{bp.winfo_y() + e.y - bp._dy}")

        inner = tk.Frame(bp, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        top_f.bind("<Button-1>", start_drag)
        top_f.bind("<B1-Motion>", do_drag)
        tl = tk.Label(top_f, text="🕹️ ¡MART-IT! MARCIANO ⚡", font=("Consolas", 10, "bold"), fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        tl.bind("<Button-1>", start_drag)
        tl.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: bp.destroy())

        hud_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        hud_f.pack(fill=tk.X, padx=10, pady=(2, 6))
        score_lbl = tk.Label(hud_f, text="Puntos: 0", font=("Consolas", 8, "bold"), fg="#88ff88", bg=theme["input_bg"])
        score_lbl.pack(side=tk.LEFT, padx=8, pady=4)
        best_lbl = tk.Label(hud_f, text="Meta: 5+ 🪙", font=("Consolas", 8, "bold"), fg=theme["accent"], bg=theme["input_bg"])
        best_lbl.pack(side=tk.RIGHT, padx=8, pady=4)

        # Pantalla de orden actual
        cmd_box = tk.Frame(inner, bg="#0d1117", bd=2, relief="ridge")
        cmd_box.pack(fill=tk.X, padx=14, pady=4)
        cmd_lbl = tk.Label(cmd_box, text="¿LISTO?", font=("Consolas", 18, "bold"), fg="#ffffff", bg="#0d1117", pady=14)
        cmd_lbl.pack()

        # Barra de tiempo
        bar_bg = tk.Canvas(inner, width=310, height=12, bg=theme["input_bg"], highlightthickness=1, highlightbackground=theme["border"])
        bar_bg.pack(pady=(4, 8))
        bar_fill = bar_bg.create_rectangle(0, 0, 310, 12, fill="#88ff88", width=0)

        actions = [
            {"id": "pulsa", "label": "🟢 ¡PULSA!", "btn": "🟢 PULSA\n[Espacio]", "bg": "#238636", "fg": "#ffffff", "freq": 523},
            {"id": "gira",  "label": "🔄 ¡GIRA!",  "btn": "🔄 GIRA\n[→ / D]",    "bg": "#1f6feb", "fg": "#ffffff", "freq": 659},
            {"id": "tira",  "label": "⬇️ ¡TIRA!",  "btn": "⬇️ TIRA\n[↓ / S]",    "bg": "#d29922", "fg": "#000000", "freq": 784},
            {"id": "salta", "label": "🚀 ¡SALTA!", "btn": "🚀 SALTA\n[↑ / W]",   "bg": "#8957e5", "fg": "#ffffff", "freq": 988},
        ]

        grid_f = tk.Frame(inner, bg=theme["bg"])
        grid_f.pack(padx=12, pady=2)

        state = {
            "running": False,
            "score": 0,
            "target": None,
            "gen": 0,
            "deadline": 0.0,
            "limit": 2.4,
        }

        def beep_async(freq, dur):
            def _b():
                try:
                    import winsound
                    winsound.Beep(freq, dur)
                except Exception:
                    pass
            threading.Thread(target=_b, daemon=True).start()

        def finish_game(reason):
            state["running"] = False
            state["gen"] += 1
            beep_async(200, 260)
            sc = state["score"]
            cmd_lbl.config(text=f"FIN ({sc} pts)", fg="#ff7b72")
            bar_bg.coords(bar_fill, 0, 0, 0, 12)

            if sc >= 5:
                coins = min(25, sc)
                bonus_f = sc >= 15
                d = self._load_economy_data()
                d["mart_coins"] = d.get("mart_coins", 0) + coins
                self._inc_stat("coins_earned", coins, d)
                self._inc_stat("minigames_won", 1, d)
                if bonus_f:
                    inv = d.setdefault("inventory", {})
                    inv["code_fragments"] = inv.get("code_fragments", 0) + 1
                self._save_economy_data(d)
                extra = " + 1 🧩!" if bonus_f else ""
                status_lbl.config(text=f"{reason} ¡Ganaste +{coins} 🪙{extra}", fg="#88ff88")
                self.do_hop(height=-8.0)
                self.show_speech_bubble(f"¡Buena partida de Bop-It! 🕹️ {sc} pts -> +{coins} 🪙{extra}", duration_ms=4000)
            else:
                status_lbl.config(text=f"{reason} Consigue 5+ pts para ganar 🪙.", fg="#ff7b72")
            start_btn.config(text="▶ Jugar otra vez", state=tk.NORMAL)

        def next_command():
            if not state["running"] or not bp.winfo_exists():
                return
            act = random.choice(actions)
            state["target"] = act["id"]
            state["gen"] += 1
            cur_gen = state["gen"]
            state["limit"] = max(1.05, 2.5 - state["score"] * 0.075)
            state["deadline"] = time.time() + state["limit"]
            cmd_lbl.config(text=act["label"], fg=act["bg"] if act["bg"] != "#d29922" else "#ffd33d")
            beep_async(act["freq"], 75)

            def tick_bar():
                if not state["running"] or state["gen"] != cur_gen or not bp.winfo_exists():
                    return
                rem = state["deadline"] - time.time()
                if rem <= 0:
                    finish_game("⏰ ¡Se acabó el tiempo!")
                    return
                frac = max(0.0, min(1.0, rem / state["limit"]))
                w_px = int(310 * frac)
                col = "#88ff88" if frac > 0.45 else ("#ffd33d" if frac > 0.22 else "#ff7b72")
                bar_bg.coords(bar_fill, 0, 0, w_px, 12)
                bar_bg.itemconfig(bar_fill, fill=col)
                bp.after(30, tick_bar)

            tick_bar()

        def press_action(act_id):
            if not state["running"] or not bp.winfo_exists():
                return
            if act_id == state["target"]:
                state["score"] += 1
                state["gen"] += 1
                cur_g = state["gen"]
                score_lbl.config(text=f"Puntos: {state['score']}")
                cmd_lbl.config(text="✓ ¡BIEN!", fg="#88ff88")
                sprite_map = {"pulsa": "bopit_pulsa", "gira": "bopit_gira", "tira": "bopit_tira", "salta": "bopit_jump"}
                self.bopit_sprite = sprite_map.get(act_id, "bopit_idle")
                self._update_sprite_image()
                self.do_hop(height=-10.0 if act_id == "salta" else -4.0)
                def back_to_idle():
                    if state["running"] and bp.winfo_exists() and state["gen"] == cur_g:
                        self.bopit_sprite = "bopit_idle"
                        self._update_sprite_image()
                bp.after(200, back_to_idle)
                bp.after(220, next_command)
            else:
                finish_game("❌ ¡Botón equivocado!")

        def start_game():
            if state["running"]:
                return
            state["running"] = True
            state["score"] = 0
            score_lbl.config(text="Puntos: 0")
            status_lbl.config(text="¡Sigue las órdenes rápido con clic o teclado!", fg=theme["text"])
            start_btn.config(text="⏳ En juego...", state=tk.DISABLED)
            bp.after(300, next_command)

        for i, act in enumerate(actions):
            r, c = divmod(i, 2)
            tk.Button(
                grid_f, text=act["btn"], font=("Consolas", 8, "bold"),
                width=16, height=3, bg=act["bg"], fg=act["fg"],
                activebackground="#ffffff", activeforeground="#000000",
                bd=2, relief="raised", cursor="hand2",
                command=lambda aid=act["id"]: press_action(aid)
            ).grid(row=r, column=c, padx=5, pady=5)

        status_lbl = tk.Label(inner, text="Pulsa ▶ Empezar y reacciona antes que acabe la barra.",
                              font=("Consolas", 7), fg=theme["text"], bg=theme["bg"])
        status_lbl.pack(pady=(6, 2))

        btn_bar = tk.Frame(inner, bg=theme["bg"])
        btn_bar.pack(fill=tk.X, padx=12, pady=(4, 8))
        start_btn = tk.Button(btn_bar, text="▶ Empezar", font=("Consolas", 8, "bold"),
                              bg=theme["accent"], fg="#000", bd=0, cursor="hand2",
                              padx=12, pady=4, command=start_game)
        start_btn.pack(side=tk.LEFT)
        tk.Button(btn_bar, text="Cerrar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=10, pady=4, command=bp.destroy).pack(side=tk.RIGHT)

        bp.bind("<space>", lambda e: press_action("pulsa"))
        bp.bind("<Right>", lambda e: press_action("gira"))
        bp.bind("d", lambda e: press_action("gira"))
        bp.bind("D", lambda e: press_action("gira"))
        bp.bind("<Down>", lambda e: press_action("tira"))
        bp.bind("s", lambda e: press_action("tira"))
        bp.bind("S", lambda e: press_action("tira"))
        bp.bind("<Up>", lambda e: press_action("salta"))
        bp.bind("w", lambda e: press_action("salta"))
        bp.bind("W", lambda e: press_action("salta"))
        bp.bind("<Escape>", lambda e: bp.destroy())
        bp.focus_force()

    def _ensure_satellite_fleet(self, d):
        """Asegura que satellite tenga lista de satélites nombrables, partes y bodega."""
        sat = d.setdefault("satellite", {"stage": 0, "launched_count": 0, "orbit_active": False, "last_signal": 0})
        fleet = sat.setdefault("fleet", [])
        sat.setdefault("photos", [])
        sat.setdefault("parts", [])
        sat.setdefault("cargo", [])
        sat.setdefault("pending_debris", None)
        sat.setdefault("telescope_discoveries", [])
        sat.setdefault("solar_turbo", False)
        sat.setdefault("solar_red_panels", False)
        sat.setdefault("radio_unlocked", False)
        sat.setdefault("radio_codes_found", [])
        sat.setdefault("ram_chip_unlocked", False)
        lc = sat.get("launched_count", 0)
        if lc > 0 and len(fleet) == 0:
            for i in range(lc):
                fleet.append({"id": i + 1, "name": f"Mart-Sat #{i + 1}"})
            sat["selected_id"] = fleet[-1]["id"]
        if sat.get("orbit_active", False) and sat.get("selected_id") is None and fleet:
            sat["selected_id"] = fleet[-1]["id"]
        return sat

    def _get_sat_parts_catalog(self):
        return [
            {"id": "camera", "name": "📷 Cámara Óptica", "cost": 40,
             "desc": "Toma fotos espaciales nítidas al instante (+25 🪙) sin reconstruirlas desde cero."},
            {"id": "antenna", "name": "📡 Antena Largo Alcance", "cost": 30,
             "desc": "Reduce espera (45s → 20s), premio doble y desbloquea la 📻 Radio Espacial."},
            {"id": "solar", "name": "☀️ Paneles Solares Pro", "cost": 35,
             "desc": "Auto-recolectan señales, activan ⚡ Avance Rápido y opción de 🔴 Paneles Rojos."},
            {"id": "magnet", "name": "🧲 Imán Polvo Estelar", "cost": 30,
             "desc": "Minijuego magnético al escanear piezas con contorno (+4 🪙/señal y combo con Recolector)."},
            {"id": "analyzer", "name": "🔬 Analizador Espectral", "cost": 45,
             "desc": "Analiza fotos en tu Álbum Espacial para revelar datos y ganar +15 🪙 extra."},
            {"id": "telescope", "name": "🔭 Telescopio Orbital", "cost": 50,
             "desc": "Abre una ventanita interactiva para mirar el espacio y descubrir objetos celestes."},
            {"id": "collector", "name": "🦾 Recolector + 🚀 Cohete", "cost": 55,
             "desc": "Recoge fragmentos para recuperarlos en cohete (con Imán es rápido y da más recompensa)."},
        ]

    def _get_orbital_sat_photoimage(self, red_panels=False):
        """Devuelve el sprite del satélite orbital (opcionalmente con paneles solares rojos en pixel art)."""
        pal = self.current_palette
        base = self.frames.get(pal, {}).get("sat_4")
        if not base or not red_panels:
            return base
        cache = getattr(self, "_sat_red_cache", None)
        if cache is None:
            cache = {}
            self._sat_red_cache = cache
        if pal not in cache:
            try:
                red_img = base.copy()
                # Alas solares de sat_4 (80x80 = 16x16 x5): interior izquierdo y derecho
                red_img.put("#d93829", to=(5, 30, 20, 45))
                red_img.put("#ff6b57", to=(10, 35, 15, 40))
                red_img.put("#d93829", to=(60, 30, 75, 45))
                red_img.put("#ff6b57", to=(65, 35, 70, 40))
                cache[pal] = red_img
            except Exception:
                return base
        return cache[pal]

    def _get_effective_version(self):
        return getattr(self, "_debug_version_override", None) or APP_VERSION

    def _ver_tuple(self, v=None):
        raw = str(v or self._get_effective_version()).strip()
        parts = []
        for seg in raw.split("."):
            digits = "".join(ch for ch in seg if ch.isdigit())
            parts.append(int(digits) if digits else 0)
        while len(parts) < 3:
            parts.append(0)
        return tuple(parts[:3])

    def _get_enabled_parts_for_version(self):
        vt = self._ver_tuple()
        if vt >= (1, 3, 0):
            return {"camera", "antenna", "solar", "magnet", "analyzer", "telescope", "collector"}
        if vt >= (1, 2, 8):
            return {"telescope", "camera", "solar"}
        if vt >= (1, 2, 7):
            return {"telescope", "camera"}
        if vt >= (1, 2, 6):
            return {"telescope"}
        return set()

    def _get_radio_stage(self):
        vt = self._ver_tuple()
        if vt >= (1, 3, 0):
            return "full"
        if vt == (1, 2, 9):
            return "mid_leaks"
        if vt == (1, 2, 8):
            return "mid_wave"
        if vt == (1, 2, 7):
            return "broken"
        return "none"

    def _sat_has_part(self, part_id, d=None):
        if part_id not in self._get_enabled_parts_for_version():
            return False
        if d is None:
            d = self._load_economy_data()
        sat = self._ensure_satellite_fleet(d)
        return part_id in sat.get("parts", [])

    def _get_active_satellite(self, d=None):
        if d is None:
            d = self._load_economy_data()
        sat = self._ensure_satellite_fleet(d)
        sid = sat.get("selected_id")
        for item in sat.get("fleet", []):
            if item.get("id") == sid:
                return item
        return None

    def _animate_satellite_rename(self, new_name, go_msg=None, dock_msg=None, done_msg=None):
        """Detiene el satélite, envía un cohete hasta él, espera ~2.2s y vuelve."""
        sw = getattr(self, "satellite_orbit_window", None)
        if not sw or not sw.winfo_exists():
            self._sync_orbital_satellite()
            sw = getattr(self, "satellite_orbit_window", None)
        if not sw or not sw.winfo_exists():
            return

        self._sat_rename_paused = True
        sx, sy = sw.winfo_x(), sw.winfo_y()
        pal = self.current_palette
        img_fire = self.frames.get(pal, {}).get("rocket_fire")
        img_idle = self.frames.get(pal, {}).get("rocket_idle") or img_fire

        rx0 = float(self._delivery_anchor_x())
        ry0 = float(max(20, int(self.pos_y)))
        tx = float(max(10, min(sx - 56, self.screen_w - 90)))
        ty = float(max(10, min(sy + 4, self.screen_h - 90)))

        r_win, r_cv, r_item = self._make_overlay_sprite_win(rx0, ry0, img_fire, 80, 80)

        def beep_async(f, d_ms=60):
            def _b():
                try:
                    import winsound
                    if getattr(self, "sound_enabled", True):
                        winsound.Beep(f, d_ms)
                except Exception:
                    pass
            threading.Thread(target=_b, daemon=True).start()

        beep_async(523, 80)
        self.show_speech_bubble(go_msg or f"🚀 ¡Cohete en camino para renombrar a «{new_name}»!", duration_ms=3000)

        anim = {"step": 0, "total": 28, "phase": "go"}

        def step_anim():
            if not r_win.winfo_exists():
                self._sat_rename_paused = False
                return
            if anim["phase"] == "go":
                anim["step"] += 1
                t = anim["step"] / anim["total"]
                cx = rx0 + (tx - rx0) * t
                cy = ry0 + (ty - ry0) * t
                r_win.geometry(f"80x80+{int(cx)}+{int(cy)}")
                if anim["step"] >= anim["total"]:
                    anim["phase"] = "dock"
                    if img_idle and r_item:
                        r_cv.itemconfig(r_item, image=img_idle)
                        r_win._img_ref = img_idle
                    beep_async(880, 90)
                    self.show_speech_bubble(dock_msg or f"✏️ Acoplado... pintando nombre «{new_name}» 🛰️", duration_ms=2400)
                    r_win.after(2200, start_return)
                    return
                r_win.after(28, step_anim)
            elif anim["phase"] == "back":
                anim["step"] += 1
                t = anim["step"] / anim["total"]
                cx = tx + (rx0 - tx) * t
                cy = ty + (ry0 - ty) * t
                r_win.geometry(f"80x80+{int(cx)}+{int(cy)}")
                if anim["step"] >= anim["total"]:
                    try:
                        r_win.destroy()
                    except Exception:
                        pass
                    self._sat_rename_paused = False
                    beep_async(1046, 120)
                    self.do_hop(height=-8.0)
                    self.show_speech_bubble(done_msg or f"🛰️✨ ¡Listo! Satélite renombrado a «{new_name}»!", duration_ms=3500)
                    return
                r_win.after(28, step_anim)

        def start_return():
            if not r_win.winfo_exists():
                self._sat_rename_paused = False
                return
            anim["phase"] = "back"
            anim["step"] = 0
            if img_fire and r_item:
                r_cv.itemconfig(r_item, image=img_fire)
                r_win._img_ref = img_fire
            beep_async(659, 70)
            step_anim()

        step_anim()

    def open_rename_satellite_dialog(self, sat_id):
        """Pide el nuevo nombre y cobra 15 🪙 para enviar el cohete de renombrado."""
        RENAME_COST = 15
        d = self._load_economy_data()
        sat = self._ensure_satellite_fleet(d)
        target = None
        for item in sat.get("fleet", []):
            if item.get("id") == sat_id:
                target = item
                break
        if not target:
            return
        if d.get("mart_coins", 0) < RENAME_COST:
            self.show_speech_bubble(f"¡Necesitas {RENAME_COST} 🪙 para enviar el cohete de renombrado! 🚀", duration_ms=3200)
            return

        theme = PALETTE_THEMES[self.current_palette]
        rw = tk.Toplevel(self.root)
        rw.title("Renombrar Satélite")
        rw.attributes("-topmost", True)
        rw.overrideredirect(True)
        rw.config(bg=theme["border"])
        w, h = 300, 145
        px = max(10, min(int(self.pos_x + self.win_w / 2 - w / 2), self.screen_w - w - 10))
        py = max(10, int(self.pos_y - h - 10))
        rw.geometry(f"{w}x{h}+{px}+{py}")

        inner = tk.Frame(rw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        rw_tl = tk.Label(inner, text=f"🚀 RENOMBRAR SATÉLITE ({RENAME_COST} 🪙)", font=("Consolas", 8, "bold"),
                         fg=theme["accent"], bg=theme["bg"])
        rw_tl.pack(pady=(8, 4))
        def start_rw_drag(e):
            rw._dx, rw._dy = e.x, e.y
        def do_rw_drag(e):
            rw.geometry(f"+{rw.winfo_x() + e.x - rw._dx}+{rw.winfo_y() + e.y - rw._dy}")
        for wd in (inner, rw_tl):
            wd.bind("<Button-1>", start_rw_drag)
            wd.bind("<B1-Motion>", do_rw_drag)
        var = tk.StringVar(value=target.get("name", "Mart-Sat"))
        ent = tk.Entry(inner, textvariable=var, font=("Consolas", 10, "bold"),
                       bg=theme["input_bg"], fg=theme["text"], insertbackground=theme["accent"], bd=1, relief="solid")
        ent.pack(fill=tk.X, padx=14, pady=4)
        ent.selection_range(0, tk.END)
        ent.focus_force()

        def confirm():
            new_name = var.get().strip()[:24]
            if not new_name:
                return
            d2 = self._load_economy_data()
            if d2.get("mart_coins", 0) < RENAME_COST:
                rw.destroy()
                self.show_speech_bubble(f"¡Necesitas {RENAME_COST} 🪙 para renombrar!", duration_ms=3000)
                return
            d2["mart_coins"] -= RENAME_COST
            self._inc_stat("coins_spent", RENAME_COST, d2)
            s2 = self._ensure_satellite_fleet(d2)
            for it in s2.get("fleet", []):
                if it.get("id") == sat_id:
                    it["name"] = new_name
                    break
            s2["selected_id"] = sat_id
            s2["orbit_active"] = True
            self._save_economy_data(d2)
            rw.destroy()
            self._sync_orbital_satellite()
            if hasattr(self, "_sat_refresh_cb") and callable(self._sat_refresh_cb):
                try:
                    self._sat_refresh_cb()
                except Exception:
                    pass
            self._animate_satellite_rename(new_name)

        bf = tk.Frame(inner, bg=theme["bg"])
        bf.pack(fill=tk.X, padx=14, pady=(6, 8))
        tk.Button(bf, text=f"🚀 Enviar ({RENAME_COST} 🪙)", font=("Consolas", 8, "bold"),
                  bg="#238636", fg="#ffffff", bd=0, cursor="hand2", pady=4, command=confirm).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))
        tk.Button(bf, text="Cancelar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", pady=4, command=rw.destroy).pack(side=tk.LEFT, padx=(4, 0))
        ent.bind("<Return>", lambda e: confirm())
        rw.bind("<Escape>", lambda e: rw.destroy())

    def open_satellite_selector(self):
        """Permite elegir qué satélite ver en pantalla (o ninguno) y renombrarlos con cohete."""
        if hasattr(self, 'sat_sel_window') and self.sat_sel_window and self.sat_sel_window.winfo_exists():
            self.sat_sel_window.lift()
            self.sat_sel_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        ssw = tk.Toplevel(self.root)
        self.sat_sel_window = ssw
        ssw.title("Flota de Satélites")
        ssw.attributes("-topmost", True)
        ssw.overrideredirect(True)
        ssw.config(bg=theme["border"])

        w, h = 340, 290
        px = max(10, min(int(self.pos_x + self.win_w / 2 - w / 2), self.screen_w - w - 10))
        py = max(10, int(self.pos_y - h - 10))
        ssw.geometry(f"{w}x{h}+{px}+{py}")

        inner = tk.Frame(ssw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        ss_tl = tk.Label(top_f, text="🛰️ ELEGIR SATÉLITE EN PANTALLA", font=("Consolas", 9, "bold"),
                         fg=theme["accent"], bg=theme["bg"])
        ss_tl.pack(side=tk.LEFT)
        def start_ss_drag(e):
            ssw._dx, ssw._dy = e.x, e.y
        def do_ss_drag(e):
            ssw.geometry(f"+{ssw.winfo_x() + e.x - ssw._dx}+{ssw.winfo_y() + e.y - ssw._dy}")
        for wd in (inner, top_f, ss_tl):
            wd.bind("<Button-1>", start_ss_drag)
            wd.bind("<B1-Motion>", do_ss_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: ssw.destroy())

        list_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        list_f.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)

        def render_list():
            if not ssw.winfo_exists():
                return
            for ch in list_f.winfo_children():
                ch.destroy()
            d = self._load_economy_data()
            sat = self._ensure_satellite_fleet(d)
            fleet = sat.get("fleet", [])
            orbit_on = sat.get("orbit_active", False)
            sel_id = sat.get("selected_id") if orbit_on else None

            def pick(sid):
                d2 = self._load_economy_data()
                s2 = self._ensure_satellite_fleet(d2)
                if sid is None:
                    s2["orbit_active"] = False
                    s2["selected_id"] = None
                else:
                    s2["orbit_active"] = True
                    s2["selected_id"] = sid
                self._save_economy_data(d2)
                self._sync_orbital_satellite()
                if hasattr(self, "_sat_refresh_cb") and callable(self._sat_refresh_cb):
                    try:
                        self._sat_refresh_cb()
                    except Exception:
                        pass
                render_list()

            # Opción Ninguno
            none_sel = (sel_id is None)
            tk.Button(list_f, text="🚫 Ninguno (Ocultar satélite en pantalla)",
                      font=("Consolas", 8, "bold"),
                      bg="#346856" if none_sel else theme["bg"],
                      fg="#ffffff" if none_sel else theme["text"],
                      bd=1, relief="solid", cursor="hand2", pady=3,
                      command=lambda: pick(None)).pack(fill=tk.X, padx=6, pady=(6, 4))

            if not fleet:
                tk.Label(list_f, text="Aún no has lanzado satélites 🚀", font=("Consolas", 8),
                         fg=theme["border"], bg=theme["input_bg"]).pack(pady=16)
            else:
                for item in fleet:
                    iid = item["id"]
                    iname = item["name"]
                    is_act = (sel_id == iid)
                    row = tk.Frame(list_f, bg=theme["input_bg"])
                    row.pack(fill=tk.X, padx=6, pady=2)
                    tk.Button(row, text=f"{'✅ ' if is_act else '🛰️ '}{iname}",
                              font=("Consolas", 8, "bold"),
                              bg="#238636" if is_act else theme["bg"],
                              fg="#ffffff" if is_act else theme["text"],
                              bd=1, relief="solid", cursor="hand2", anchor="w", padx=6, pady=3,
                              command=lambda s_id=iid: pick(s_id)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 3))
                    tk.Button(row, text="✏️ 15 🪙", font=("Consolas", 7, "bold"),
                              bg=theme["accent"], fg="#000000", bd=0, cursor="hand2", padx=6, pady=4,
                              command=lambda s_id=iid: [ssw.destroy(), self.open_rename_satellite_dialog(s_id)]).pack(side=tk.RIGHT)

        render_list()
        ssw.bind("<Escape>", lambda e: ssw.destroy())
        ssw.focus_force()

    def toggle_solar_turbo(self):
        """⚡ Activa o desactiva el modo de avance rápido (Turbo) del satélite (requiere Paneles Solares Pro)."""
        d = self._load_economy_data()
        sat = self._ensure_satellite_fleet(d)
        if not self._sat_has_part("solar", d):
            self.show_speech_bubble("¡Necesitas comprar ☀️ Paneles Solares Pro en Expansiones!", duration_ms=2600)
            return False
        new_val = not bool(sat.get("solar_turbo", False))
        sat["solar_turbo"] = new_val
        self._save_economy_data(d)
        self._sat_turbo_live = new_val
        self.do_hop(height=-8.0)
        msg = "☀️⚡ ¡Modo Avance Rápido ACTIVADO porque sí! ¡Fiuuu!" if new_val else "☀️ Velocidad orbital normal restaurada."
        self.show_speech_bubble(msg, duration_ms=2800)
        return new_val

    def toggle_solar_red_panels(self):
        """🔴 Activa o desactiva el color rojo opcional para los paneles solares del satélite."""
        d = self._load_economy_data()
        sat = self._ensure_satellite_fleet(d)
        if not self._sat_has_part("solar", d):
            self.show_speech_bubble("¡Necesitas comprar ☀️ Paneles Solares Pro en Expansiones!", duration_ms=2600)
            return False
        new_val = not bool(sat.get("solar_red_panels", False))
        sat["solar_red_panels"] = new_val
        self._save_economy_data(d)
        self._sat_red_live = new_val
        sw = getattr(self, "satellite_orbit_window", None)
        if sw and sw.winfo_exists() and hasattr(sw, "_refresh_sat_sprite"):
            try:
                sw._refresh_sat_sprite(new_val)
            except Exception:
                pass
        msg = "🔴 ¡Paneles solares rojos equipados en el satélite!" if new_val else "🔵 Paneles solares clásicos restaurados."
        self.show_speech_bubble(msg, duration_ms=2600)
        return new_val

    def _sync_orbital_satellite(self):
        """Muestra u oculta el satélite construido orbitando de derecha a izquierda en la pantalla."""
        if not hasattr(self, "frames"):
            return
        d = self._load_economy_data()
        sat = self._ensure_satellite_fleet(d)
        active = sat.get("orbit_active", False) and sat.get("selected_id") is not None
        existing = getattr(self, "satellite_orbit_window", None)
        if existing and existing.winfo_exists():
            try:
                existing.destroy()
            except Exception:
                pass
        self.satellite_orbit_window = None
        if not active:
            return

        sw = tk.Toplevel(self.root)
        self.satellite_orbit_window = sw
        sw.title("Satélite Orbital Martes")
        sw.overrideredirect(True)
        trans_col = "#010101"
        sw.config(bg=trans_col)
        try:
            sw.attributes("-transparentcolor", trans_col)
        except Exception:
            pass

        pw, ph = 80, 80
        sx = self.settings.get("sat_orbit_x")
        sy = self.settings.get("sat_orbit_y")
        if sx is None or sy is None:
            sx = max(40, self.screen_w - pw - 40)
            sy = 24
        has_solar_init = self._sat_has_part("solar", d)
        self._sat_turbo_live = bool(has_solar_init and sat.get("solar_turbo", False))
        self._sat_red_live = bool(has_solar_init and sat.get("solar_red_panels", False))
        orbit_state = {
            "x": float(sx),
            "y": float(max(6, min(int(sy), self.screen_h - ph - 45))),
            "dragging": False,
        }
        sw.geometry(f"{pw}x{ph}+{int(orbit_state['x'])}+{int(orbit_state['y'])}")

        sat_img = self._get_orbital_sat_photoimage(red_panels=self._sat_red_live)
        sw._sat_img_ref = sat_img
        cv = tk.Canvas(sw, width=pw, height=ph, bg=trans_col, highlightthickness=0, cursor="hand2")
        cv.pack(fill=tk.BOTH, expand=True)
        sat_img_item = cv.create_image(0, 0, anchor="nw", image=sat_img) if sat_img else None
        turbo_streak = cv.create_line(0, 0, 0, 0, fill="#ff5533", width=2, state="hidden")

        def _refresh_sat_sprite(use_red=None):
            if use_red is None:
                use_red = bool(getattr(self, "_sat_red_live", False))
            img_new = self._get_orbital_sat_photoimage(red_panels=use_red)
            if img_new and sat_img_item is not None and cv.winfo_exists():
                sw._sat_img_ref = img_new
                cv.itemconfig(sat_img_item, image=img_new)

        sw._refresh_sat_sprite = _refresh_sat_sprite

        def collect_signal(event=None, auto=False):
            d_now = self._load_economy_data()
            s_now = self._ensure_satellite_fleet(d_now)
            now = time.time()
            last = float(s_now.get("last_signal", 0))
            has_ant = self._sat_has_part("antenna", d_now)
            has_mag = self._sat_has_part("magnet", d_now)
            has_col = self._sat_has_part("collector", d_now)
            has_sol = self._sat_has_part("solar", d_now)
            turbo_on = bool(has_sol and s_now.get("solar_turbo", False))
            cooldown = 20.0 if has_ant else 45.0
            if turbo_on:
                cooldown = max(10.0, cooldown * 0.65)
            if now - last < cooldown:
                if not auto:
                    rem = int(cooldown - (now - last))
                    self.show_speech_bubble(f"🛰️ Satélite cargando señal... ({rem}s)", duration_ms=2500)
                return
            s_now["last_signal"] = now
            self._inc_stat("signals_received", 1, d_now)
            act_s = self._get_active_satellite(d_now)
            sat_label = act_s["name"] if act_s else "Satélite"
            debris_note = ""
            if has_col and not s_now.get("pending_debris") and random.random() < 0.45:
                pool = [
                    {"name": "☄️ Pedazo de Meteorito", "coins": 12},
                    {"name": "💎 Cristal Estelar", "coins": 18},
                    {"name": "🛸 Pieza Alienígena", "coins": 22},
                    {"name": "🔩 Placa Solar Antigua", "coins": 14},
                    {"name": "🌑 Roca Lunar", "coins": 15},
                ]
                pick_d = dict(random.choice(pool))
                if not has_mag:
                    pick_d["coins"] = max(6, int(round(pick_d["coins"] * 0.6)))
                    pick_d["magnet_boosted"] = False
                else:
                    pick_d["magnet_boosted"] = True
                s_now["pending_debris"] = pick_d
                debris_note = f"\n🦾 ¡Detectó {pick_d['name']} cerca! (clic derecho → Recolector)"
            if random.random() < 0.3:
                inv = d_now.setdefault("inventory", {})
                inv["code_fragments"] = inv.get("code_fragments", 0) + 1
                self._save_economy_data(d_now)
                self.do_hop(height=-8.0)
                frag_msgs = [
                    f"🛰️📡 ¡{sat_label} interceptó un código de Duck OS! +1 🧩 Fragmento!",
                    f"🛰️📡 ¡{sat_label} captó telemetría de una nebulosa! +1 🧩 Fragmento!",
                    f"🛰️📡 ¡Eco cuántico detectado por {sat_label}! +1 🧩 Fragmento!",
                ]
                self.show_speech_bubble(random.choice(frag_msgs) + debris_note, duration_ms=4200)
            else:
                bonus = random.randint(6, 14)
                if has_ant and random.random() < 0.30:
                    bonus *= 2
                if has_mag:
                    bonus += 4
                    if random.random() < 0.25:
                        d_now["mart_stars"] = d_now.get("mart_stars", 0) + 1
                d_now["mart_coins"] = d_now.get("mart_coins", 0) + bonus
                self._inc_stat("coins_earned", bonus, d_now)
                self._save_economy_data(d_now)
                self.do_hop(height=-8.0)
                prefix = "☀️ Auto-señal" if auto else "🛰️📡"
                coin_msgs = [
                    f"{prefix} {sat_label} escaneó polvo de meteorito: +{bonus} 🪙 Mart-Coins!",
                    f"{prefix} ¡Lectura de sensores de {sat_label}! Ganaste +{bonus} 🪙 Mart-Coins!",
                    f"{prefix} {sat_label} encontró chatarra espacial brillante: +{bonus} 🪙!",
                    f"{prefix} ¡Señal de radio profunda en {sat_label}! Recompensa: +{bonus} 🪙!",
                ]
                self.show_speech_bubble(random.choice(coin_msgs) + debris_note, duration_ms=4200)
                if not auto and random.random() < 0.35:
                    self.root.after(1200, self.open_photo_mode_chooser)
            try:
                import winsound
                winsound.Beep(988, 55)
                winsound.Beep(1318, 95)
            except Exception:
                pass

        def start_drag(e):
            orbit_state["dragging"] = True
            sw._dx, sw._dy = e.x, e.y

        def do_drag(e):
            nx = max(-40, min(sw.winfo_x() + e.x - sw._dx, self.screen_w - 20))
            ny = max(5, min(sw.winfo_y() + e.y - sw._dy, self.screen_h - ph - 40))
            orbit_state["x"] = float(nx)
            orbit_state["y"] = float(ny)
            sw.geometry(f"{pw}x{ph}+{nx}+{ny}")

        def stop_drag(e):
            orbit_state["dragging"] = False
            self.settings["sat_orbit_x"] = int(orbit_state["x"])
            self.settings["sat_orbit_y"] = int(orbit_state["y"])
            self._save_settings(self.settings)
            self._apply_desktop_pin_mode(sw)

        def toggle_orbit_motion():
            cur = self.settings.get("sat_orbit_moving", True)
            self.settings["sat_orbit_moving"] = not cur
            self._save_settings(self.settings)
            st_txt = "orbitando tu pantalla 🛰️" if self.settings["sat_orbit_moving"] else "en posición fija 📌"
            self.show_speech_bubble(f"¡Satélite {st_txt}!", duration_ms=2500)

        def toggle_orbit_dir():
            cur_d = self.settings.get("sat_orbit_dir", "rtl")
            new_d = "ltr" if cur_d == "rtl" else "rtl"
            self.settings["sat_orbit_dir"] = new_d
            self._save_settings(self.settings)
            dir_txt = "Izquierda → Derecha ➡️" if new_d == "ltr" else "Derecha → Izquierda ⬅️"
            self.show_speech_bubble(f"¡Órbita cambiada a {dir_txt}! 🛰️", duration_ms=2500)

        def toggle_pin_sat():
            self.settings["pin_desktop_objects"] = not self.settings.get("pin_desktop_objects", False)
            self._save_settings(self.settings)
            self._apply_desktop_pin_mode(sw)
            if getattr(self, "desktop_shop_window", None) and self.desktop_shop_window.winfo_exists():
                self._apply_desktop_pin_mode(self.desktop_shop_window)

        def hide_sat():
            d_now = self._load_economy_data()
            d_now.setdefault("satellite", {})["orbit_active"] = False
            self._save_economy_data(d_now)
            self._sync_orbital_satellite()

        def show_sat_menu(event):
            d_m = self._load_economy_data()
            s_m = self._ensure_satellite_fleet(d_m)
            act = self._get_active_satellite(d_m)
            act_name = act["name"] if act else "Satélite"
            m_cfg = dict(tearoff=0, bg="#1a110a", fg="#ffe5cc", activebackground="#ff7b00", activeforeground="#000")
            m = tk.Menu(sw, **m_cfg)
            m.add_command(label=f"🛰️ {act_name}", state=tk.DISABLED)
            m.add_separator()

            # 1) Acciones principales directas
            m.add_command(label="📡 Recibir Señal (Premio)", command=collect_signal)
            r_stage = self._get_radio_stage()
            if r_stage == "broken":
                m.add_command(label="📻 Radio Destrozada (⚠️ Rota)", command=self.open_antenna_radio_window)
            elif r_stage == "mid_wave":
                m.add_command(label="📻 Radio Medio Funcional (Gratis)", command=self.open_antenna_radio_window)
            elif r_stage == "mid_leaks":
                m.add_command(label="📻 Radio Medio Funcional (3 Estaciones)", command=self.open_antenna_radio_window)
            elif r_stage == "full" and self._sat_has_part("antenna", d_m):
                m.add_command(label="📻 Radio Espacial (Antena)", command=self.open_antenna_radio_window)

            # 2) Submenú: Fotos Espaciales
            photos_menu = tk.Menu(m, **m_cfg)
            photos_menu.add_command(label="📸 Reconstruir Foto (Sensor)", command=self.open_photo_mode_chooser)
            if self._sat_has_part("camera", d_m):
                photos_menu.add_command(label="📷 Tomar Foto Directa (+25 🪙)", command=self.open_camera_capture_dialog)
            photos_menu.add_separator()
            photos_menu.add_command(label="🖼️ Álbum de Fotos Espaciales", command=self.open_photo_album_dialog)
            m.add_cascade(label="📸 Fotos Espaciales", menu=photos_menu)

            # 3) Submenú: Expansiones y Módulos
            mods_menu = tk.Menu(m, **m_cfg)
            has_any_mod = False
            if r_stage == "full" and self._sat_has_part("antenna", d_m):
                dec_cnt = len(s_m.get("decrypted_signals", []))
                tot_lv = len(self._get_rasectfinder_levels())
                dec_lbl = f"🔐 Rasectfinder ({dec_cnt}/{tot_lv} 📜)" if dec_cnt > 0 else "🔐 Rasectfinder"
                mods_menu.add_command(label=dec_lbl, command=self.open_signal_decryptor_minigame)
                has_any_mod = True
            if self._sat_has_part("telescope", d_m):
                mods_menu.add_command(label="🔭 Telescopio Orbital", command=self.open_telescope_window)
                has_any_mod = True
            if self._sat_has_part("magnet", d_m):
                mods_menu.add_command(label="🧲 Escanear Alrededores (Imán)", command=self.open_magnet_minigame)
                has_any_mod = True
            pend_debris = bool(s_m.get("pending_debris"))
            if self._sat_has_part("collector", d_m):
                pend_mark = " 🔴" if pend_debris else ""
                cargo_n = len(s_m.get("cargo", []))
                mods_menu.add_command(label=f"🦾 Recolector / Cohete ({cargo_n}){pend_mark}", command=self.open_collector_cargo_dialog)
                has_any_mod = True
            if self._sat_has_part("solar", d_m):
                if has_any_mod:
                    mods_menu.add_separator()
                t_on = bool(s_m.get("solar_turbo", False))
                r_on = bool(s_m.get("solar_red_panels", False))
                mods_menu.add_command(label=f"⚡ Avance Rápido (Turbo): {'ON' if t_on else 'OFF'}", command=self.toggle_solar_turbo)
                mods_menu.add_command(label=f"🔴 Paneles Solares Rojos: {'ON' if r_on else 'OFF'}", command=self.toggle_solar_red_panels)
                has_any_mod = True
            if has_any_mod:
                mods_menu.add_separator()
            mods_menu.add_command(label="🛒 Tienda de Expansiones...", command=self.open_satellite_expansions)
            mods_badge = " 🔴" if (pend_debris and self._sat_has_part("collector", d_m)) else ""
            m.add_cascade(label=f"🧩 Expansiones y Módulos{mods_badge}", menu=mods_menu)

            m.add_separator()

            # 4) Submenú: Taller y Flota
            fleet_menu = tk.Menu(m, **m_cfg)
            fleet_menu.add_command(label="🛠️ Abrir Taller del Satélite", command=self.open_satellite_workshop)
            fleet_menu.add_command(label="🔄 Elegir Satélite / Ninguno...", command=self.open_satellite_selector)
            if act:
                fleet_menu.add_separator()
                fleet_menu.add_command(label="✏️ Renombrar con Cohete (15 🪙)", command=lambda: self.open_rename_satellite_dialog(act["id"]))
            m.add_cascade(label="🛠️ Taller y Flota", menu=fleet_menu)

            # 5) Submenú: Control de Órbita
            orbit_menu = tk.Menu(m, **m_cfg)
            orb_on = self.settings.get("sat_orbit_moving", True)
            orbit_menu.add_command(label="⏸️ Pausar Órbita (Fijo)" if orb_on else "🔄 Activar Órbita", command=toggle_orbit_motion)
            cur_d = self.settings.get("sat_orbit_dir", "rtl")
            orbit_menu.add_command(label="➡️ Dirección: Izq → Der" if cur_d == "rtl" else "⬅️ Dirección: Der → Izq", command=toggle_orbit_dir)
            pin_on = self.settings.get("pin_desktop_objects", False)
            orbit_menu.add_separator()
            orbit_menu.add_command(label="🔝 Poner Siempre Encima" if pin_on else "📌 Fijar al Escritorio (Fondo)", command=toggle_pin_sat)
            m.add_cascade(label="⚙️ Control de Órbita", menu=orbit_menu)

            m.add_separator()
            m.add_command(label="❌ Ocultar Satélite", command=hide_sat)
            try:
                m.tk_popup(event.x_root, event.y_root)
            finally:
                m.grab_release()

        solar_tick = {"n": 0}
        def orbit_tick():
            if not sw.winfo_exists():
                return
            solar_tick["n"] += 1
            turbo_on = bool(getattr(self, "_sat_turbo_live", False))
            auto_mod = 500 if turbo_on else 1250
            if solar_tick["n"] % auto_mod == 0 and self._sat_has_part("solar"):
                collect_signal(auto=True)
            moving = self.settings.get("sat_orbit_moving", True) and not orbit_state["dragging"] and not getattr(self, "_sat_rename_paused", False)
            if moving:
                step_px = 5.2 if turbo_on else 1.8
                if self.settings.get("sat_orbit_dir", "rtl") == "ltr":
                    orbit_state["x"] += step_px
                    if orbit_state["x"] > self.screen_w + 5:
                        orbit_state["x"] = float(-pw)
                    if turbo_on:
                        cv.coords(turbo_streak, 2, 38, 16, 38)
                        cv.itemconfig(turbo_streak, state="normal", fill="#ff6b57" if getattr(self, "_sat_red_live", False) else "#ffd54f")
                    else:
                        cv.itemconfig(turbo_streak, state="hidden")
                else:
                    orbit_state["x"] -= step_px
                    if orbit_state["x"] < -pw:
                        orbit_state["x"] = float(self.screen_w + 5)
                    if turbo_on:
                        cv.coords(turbo_streak, 64, 38, 78, 38)
                        cv.itemconfig(turbo_streak, state="normal", fill="#ff6b57" if getattr(self, "_sat_red_live", False) else "#ffd54f")
                    else:
                        cv.itemconfig(turbo_streak, state="hidden")
                sw.geometry(f"{pw}x{ph}+{int(orbit_state['x'])}+{int(orbit_state['y'])}")
            else:
                cv.itemconfig(turbo_streak, state="hidden")
            sw.after(40, orbit_tick)

        cv.bind("<Button-1>", start_drag)
        cv.bind("<B1-Motion>", do_drag)
        cv.bind("<ButtonRelease-1>", stop_drag)
        cv.bind("<Double-Button-1>", collect_signal)
        cv.bind("<Button-3>", show_sat_menu)
        sw.bind("<FocusIn>", lambda e: self._apply_desktop_pin_mode(sw) if self.settings.get("pin_desktop_objects", False) else None)
        self._apply_desktop_pin_mode(sw)
        orbit_tick()

    def open_weld_minigame(self, on_complete=None):
        """Minijuego de soldadura: guía a Martes con el mouse sobre líneas rectas y diagonales (3 láminas)."""
        if hasattr(self, 'weld_window') and self.weld_window and self.weld_window.winfo_exists():
            self.weld_window.lift()
            self.weld_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        ww = tk.Toplevel(self.root)
        self.weld_window = ww
        ww.title("Soldar Chasis - Martes")
        ww.attributes("-topmost", True)
        ww.overrideredirect(True)
        ww.config(bg=theme["border"])

        pw, ph = 390, 395
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = int(self.pos_y - ph - 10)
        if py < 10:
            py = 10
        ww.geometry(f"{pw}x{ph}+{px}+{py}")

        inner = tk.Frame(ww, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tk.Label(top_f, text="🔥 SOLDAR CHASIS (3 LÁMINAS) 🔩", font=("Consolas", 9, "bold"),
                 fg=theme["accent"], bg=theme["bg"]).pack(side=tk.LEFT)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: ww.destroy())

        info_lbl = tk.Label(inner, text="Lámina 1/3 — Mantén clic izquierdo y guía a Martes sobre la línea",
                            font=("Consolas", 7, "bold"), fg=theme["text"], bg=theme["input_bg"], pady=4)
        info_lbl.pack(fill=tk.X, padx=10, pady=(0, 6))

        cv = tk.Canvas(inner, width=356, height=275, bg="#0d1117", highlightthickness=1, highlightbackground=theme["border"], cursor="none")
        cv.pack(padx=10, pady=2)

        # 3 patrones simples (rectas y diagonales)
        patterns = [
            {"name": "Lámina 1/3: Soldadura Recta", "pts": [(50, 140), (115, 140), (180, 140), (245, 140), (310, 140)]},
            {"name": "Lámina 2/3: Soldadura Diagonal", "pts": [(55, 225), (118, 180), (180, 135), (242, 90), (305, 45)]},
            {"name": "Lámina 3/3: Escuadra (Recta + Diagonal)", "pts": [(55, 65), (55, 135), (55, 205), (140, 205), (225, 145), (305, 85)]},
        ]

        martes_mini = self.frames.get(self.current_palette, {}).get("center")
        if martes_mini:
            martes_mini = martes_mini.subsample(2, 2)
        ww._mini_ref = martes_mini

        st = {"sheet": 0, "done_nodes": set(), "sparks": [], "welding": False, "finished": False}
        node_items = []
        martes_cursor_id = None

        def beep_zap(freq=880):
            def _b():
                try:
                    import winsound
                    winsound.Beep(freq, 35)
                except Exception:
                    pass
            threading.Thread(target=_b, daemon=True).start()

        def draw_pattern():
            nonlocal node_items, martes_cursor_id
            cv.delete("all")
            node_items = []
            st["done_nodes"] = set()
            pat = patterns[st["sheet"]]
            pts = pat["pts"]
            info_lbl.config(text=f"{pat['name']} — ¡Mantén clic y sigue los puntos!")

            # Placa metálica de fondo
            cv.create_rectangle(24, 24, 332, 250, fill="#161b22", outline="#30363d", width=2)
            # Guía punteada
            for i in range(len(pts) - 1):
                x1, y1 = pts[i]
                x2, y2 = pts[i + 1]
                cv.create_line(x1, y1, x2, y2, fill="#484f58", width=6, dash=(6, 4))

            for idx, (nx, ny) in enumerate(pts):
                oid = cv.create_oval(nx - 10, ny - 10, nx + 10, ny + 10, fill="#21262d", outline="#58a6ff", width=2)
                node_items.append(oid)

            if martes_mini:
                martes_cursor_id = cv.create_image(180, 140, image=martes_mini)
            else:
                martes_cursor_id = cv.create_oval(172, 132, 188, 148, fill="#88ff88")

        def spawn_spark(x, y):
            for _ in range(2):
                sx = x + random.randint(-12, 12)
                sy = y + random.randint(-12, 12)
                col = random.choice(["#ffd33d", "#ff7b00", "#ffffff"])
                sp = cv.create_rectangle(sx, sy, sx + 3, sy + 3, fill=col, width=0)
                ww.after(140, lambda item=sp: cv.winfo_exists() and cv.delete(item))

        def dist_to_segment(px0, py0, x1, y1, x2, y2):
            dx, dy = x2 - x1, y2 - y1
            if dx == 0 and dy == 0:
                return math.hypot(px0 - x1, py0 - y1)
            t = max(0.0, min(1.0, ((px0 - x1) * dx + (py0 - y1) * dy) / (dx * dx + dy * dy)))
            return math.hypot(px0 - (x1 + t * dx), py0 - (y1 + t * dy))

        def check_weld(x, y):
            if st["finished"] or not st["welding"]:
                return
            pts = patterns[st["sheet"]]["pts"]
            min_d = min(
                dist_to_segment(x, y, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
                for i in range(len(pts) - 1)
            )
            if min_d > 38.0:
                st["welding"] = False
                beep_zap(220)
                info_lbl.config(text="❌ ¡Te saliste demasiado de la línea! Repite esta lámina...", fg="#ff7b72")
                cv.create_rectangle(24, 24, 332, 250, outline="#ff7b72", width=3)
                ww.after(650, lambda: ww.winfo_exists() and [info_lbl.config(fg=theme["text"]), draw_pattern()])
                return
            for idx, (nx, ny) in enumerate(pts):
                if idx not in st["done_nodes"] and math.hypot(x - nx, y - ny) <= 22:
                    st["done_nodes"].add(idx)
                    cv.itemconfig(node_items[idx], fill="#ffd33d", outline="#ff7b00")
                    if idx > 0 and (idx - 1) in st["done_nodes"]:
                        px0, py0 = pts[idx - 1]
                        cv.create_line(px0, py0, nx, ny, fill="#ffd33d", width=5)
                        cv.tag_raise(martes_cursor_id)
                    spawn_spark(nx, ny)
                    beep_zap(660 + idx * 80)

            if len(st["done_nodes"]) == len(pts):
                if st["sheet"] + 1 < len(patterns):
                    st["sheet"] += 1
                    st["welding"] = False
                    info_lbl.config(text="✨ ¡Lámina soldada! Cargando la siguiente...", fg="#88ff88")
                    ww.after(450, lambda: [info_lbl.config(fg=theme["text"]), draw_pattern()])
                else:
                    st["finished"] = True
                    st["welding"] = False
                    info_lbl.config(text="🎉 ¡Chasis soldado con éxito!", fg="#88ff88")
                    if on_complete:
                        ww.after(500, lambda: [ww.destroy() if ww.winfo_exists() else None, on_complete()])
                    else:
                        ww.after(700, ww.destroy)

        def on_move(e):
            if martes_cursor_id:
                cv.coords(martes_cursor_id, e.x, e.y)
            if st["welding"]:
                spawn_spark(e.x, e.y)
                check_weld(e.x, e.y)

        def on_press(e):
            st["welding"] = True
            on_move(e)

        def on_release(e):
            st["welding"] = False

        cv.bind("<Motion>", on_move)
        cv.bind("<ButtonPress-1>", on_press)
        cv.bind("<B1-Motion>", on_move)
        cv.bind("<ButtonRelease-1>", on_release)

        tk.Button(inner, text="Cancelar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=10, pady=3, command=ww.destroy).pack(anchor="e", padx=10, pady=(6, 8))

        ww.bind("<Escape>", lambda e: ww.destroy())
        draw_pattern()
        ww.focus_force()

    def open_solar_test_minigame(self, on_complete=None):
        """Minijuego 2-en-1 flotante en escritorio: 1) Alinear panel a 45° con el Sol, 2) Calibración 20s."""
        if hasattr(self, 'solar_window') and self.solar_window and self.solar_window.winfo_exists():
            self.solar_window.lift()
            self.solar_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        sf = getattr(self, "solar_frames", {})
        img_sun = sf.get("sun")
        img_flat = sf.get("panel_flat")

        panel_x = self._delivery_anchor_x()
        panel_y = max(90, min(int(self.pos_y + self.win_h - 80), self.screen_h - 160))

        # Sol flotante a 45° arriba-derecha del panel (si no cabe, arriba-izquierda)
        sun_x = panel_x + 145
        sun_y = panel_y - 145
        if sun_x + 85 > self.screen_w:
            sun_x = max(10, panel_x - 145)
        if sun_y < 10:
            sun_y = 10

        panel_win, panel_cv, panel_item = self._make_overlay_sprite_win(panel_x, panel_y, img_flat, 80, 80)
        sun_win, sun_cv, sun_item = self._make_overlay_sprite_win(sun_x, sun_y, img_sun, 80, 80)

        hud_w, hud_h = 236, 68
        hud_x = max(10, min(panel_x + 40 - hud_w // 2, self.screen_w - hud_w - 10))
        hud_y = panel_y + 86
        if hud_y + hud_h > self.screen_h - 10:
            hud_y = max(10, panel_y - hud_h - 8)

        hud_win = tk.Toplevel(self.root)
        self.solar_window = hud_win
        hud_win.title("Prueba de Sol - Martes")
        hud_win.attributes("-topmost", True)
        hud_win.overrideredirect(True)
        hud_win.config(bg=theme["border"])
        hud_win.geometry(f"{hud_w}x{hud_h}+{hud_x}+{hud_y}")

        inner = tk.Frame(hud_win, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=6, pady=(3, 1))
        title_lbl = tk.Label(top_f, text="PRUEBA DE SOL (1/2)", font=("Consolas", 8, "bold"),
                             fg=theme["accent"], bg=theme["bg"])
        title_lbl.pack(side=tk.LEFT)
        status_lbl = tk.Label(top_f, text="45°", font=("Consolas", 8, "bold"),
                              fg="#ffd33d", bg=theme["bg"])
        status_lbl.pack(side=tk.LEFT, padx=(6, 0))

        st = {
            "phase": 1,
            "angle": 0.0,
            "align_hold": 0.0,
            "cal_val": 50.0,
            "holding": False,
            "time_left": 20.0,
            "done": False,
            "cur_sprite": "flat",
        }

        def close_all():
            st["done"] = True
            for w in (sun_win, panel_win, hud_win):
                try:
                    if w and w.winfo_exists():
                        w.destroy()
                except Exception:
                    pass
            self.solar_window = None

        cb = tk.Label(top_f, text="✕", font=("Consolas", 9, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: close_all())

        sub_lbl = tk.Label(inner, text="Mueve el mouse a 45° hacia el Sol", font=("Consolas", 7),
                           fg=theme["text"], bg=theme["bg"])
        sub_lbl.pack(fill=tk.X, padx=6)

        bar_cv = tk.Canvas(inner, width=216, height=20, bg="#0d1117", highlightthickness=1, highlightbackground=theme["border"])
        bar_cv.pack(padx=6, pady=(2, 4))

        def make_draggable(win, cv_w, allow_in_phase2=True):
            drag = {"x": 0, "y": 0}
            def on_down(e):
                if st["phase"] == 2 and not allow_in_phase2:
                    st["holding"] = True
                    st["cal_val"] = max(5.0, st["cal_val"] - 4.5)
                    beep_async(680, 28)
                    return
                drag["x"] = e.x
                drag["y"] = e.y
            def on_move(e):
                if st["phase"] == 2 and not allow_in_phase2:
                    return
                nx = max(5, min(win.winfo_x() + e.x - drag["x"], self.screen_w - win.winfo_width() - 5))
                ny = max(5, min(win.winfo_y() + e.y - drag["y"], self.screen_h - win.winfo_height() - 5))
                win.geometry(f"+{nx}+{ny}")
            def on_up(e):
                if st["phase"] == 2 and not allow_in_phase2:
                    st["holding"] = False
            for target in (win, cv_w):
                target.bind("<ButtonPress-1>", on_down)
                target.bind("<B1-Motion>", on_move)
                target.bind("<ButtonRelease-1>", on_up)

        make_draggable(sun_win, sun_cv, allow_in_phase2=True)
        make_draggable(panel_win, panel_cv, allow_in_phase2=False)

        # Permitir mover el HUD en fase 1 y usarlo para bajar la barra en fase 2
        hud_drag = {"x": 0, "y": 0}
        def on_hud_down(e):
            if st["phase"] == 2:
                st["holding"] = True
                st["cal_val"] = max(5.0, st["cal_val"] - 4.5)
                beep_async(680, 28)
            else:
                hud_drag["x"] = e.x
                hud_drag["y"] = e.y
        def on_hud_move(e):
            if st["phase"] == 1:
                nx = max(5, min(hud_win.winfo_x() + e.x - hud_drag["x"], self.screen_w - hud_w - 5))
                ny = max(5, min(hud_win.winfo_y() + e.y - hud_drag["y"], self.screen_h - hud_h - 5))
                hud_win.geometry(f"+{nx}+{ny}")
        def on_hud_up(e):
            if st["phase"] == 2:
                st["holding"] = False

        for w in (hud_win, inner, bar_cv, sub_lbl, title_lbl, status_lbl):
            w.bind("<ButtonPress-1>", on_hud_down)
            w.bind("<B1-Motion>", on_hud_move)
            w.bind("<ButtonRelease-1>", on_hud_up)

        def beep_async(freq, dur=55):
            def _b():
                try:
                    import winsound
                    winsound.Beep(freq, dur)
                except Exception:
                    pass
            threading.Thread(target=_b, daemon=True).start()

        def set_panel_sprite(kind):
            if st["cur_sprite"] == kind or not panel_win.winfo_exists():
                return
            st["cur_sprite"] = kind
            img = sf.get(kind) or img_flat
            if img and panel_item:
                panel_cv.itemconfig(panel_item, image=img)
                panel_win._img_ref = img

        def angle_to_sprite_key(ang):
            # Mapea el ángulo del puntero (90° = arriba/recto, 45° = der, 135° = izq) al sprite correspondiente
            if 78.0 <= ang <= 102.0:
                return "panel_flat"
            if 56.0 <= ang < 78.0:
                return "panel_right_22"
            if 32.0 <= ang < 56.0:
                return "panel_45"
            if -45.0 <= ang < 32.0:
                return "panel_right_65"
            if 102.0 < ang <= 124.0:
                return "panel_left_22"
            if 124.0 < ang <= 148.0:
                return "panel_left_45"
            if ang > 148.0 or ang < -135.0:
                return "panel_left_65"
            return "panel_flat"

        def start_phase2():
            st["phase"] = 2
            st["cal_val"] = 50.0
            st["holding"] = False
            st["time_left"] = 20.0
            st["fails"] = 0
            px_c = panel_win.winfo_rootx() + 40
            py_c = panel_win.winfo_rooty() + 40
            sx_c = sun_win.winfo_rootx() + 40
            sy_c = sun_win.winfo_rooty() + 40
            t_ang = math.degrees(math.atan2(py_c - sy_c, sx_c - px_c))
            st["base_sprite"] = angle_to_sprite_key(t_ang)
            set_panel_sprite(st["base_sprite"])
            title_lbl.config(text="CALIBRACIÓN (2/2)")
            sub_lbl.config(text="Haz clic o mantén en el panel para bajar", fg=theme["accent"])
            beep_async(988, 90)

        def render_hud():
            if not hud_win.winfo_exists():
                return
            bar_cv.delete("all")
            if st["phase"] == 1:
                aligned = st.get("aligned_now", False)
                status_lbl.config(text=f"{int(st['angle'])}°", fg="#88ff88" if aligned else "#ffd33d")
                fill_w = int(216 * min(1.0, st["align_hold"]))
                if fill_w > 0:
                    bar_cv.create_rectangle(0, 0, fill_w, 20, fill="#88ff88", width=0)
                bar_cv.create_text(108, 10, text=f"Alineación: {int(st['align_hold']*100)}%",
                                   font=("Consolas", 8, "bold"), fill="#ffffff")
            elif st["phase"] == 2:
                status_lbl.config(text=f"{st['time_left']:.1f}s", fg="#ffd33d")
                # Zonas peligrosas (<15% y >85%) y zona segura (15%-85%)
                bar_cv.create_rectangle(0, 0, int(216 * 0.15), 20, fill="#4a1619", width=0)
                bar_cv.create_rectangle(int(216 * 0.85), 0, 216, 20, fill="#4a1619", width=0)
                bar_cv.create_rectangle(int(216 * 0.15), 0, int(216 * 0.85), 20, fill="#163b24", width=0)
                mx = int(216 * (st["cal_val"] / 100.0))
                in_safe = 15.0 <= st["cal_val"] <= 85.0
                mcol = "#88ff88" if in_safe else "#ff7b72"
                bar_cv.create_rectangle(mx - 4, 1, mx + 4, 19, fill=mcol, outline="#ffffff", width=1)

        def loop_tick():
            if st["done"] or not hud_win.winfo_exists() or not panel_win.winfo_exists() or not sun_win.winfo_exists():
                return
            if st["phase"] == 1:
                px_c = panel_win.winfo_rootx() + 40
                py_c = panel_win.winfo_rooty() + 40
                sx_c = sun_win.winfo_rootx() + 40
                sy_c = sun_win.winfo_rooty() + 40
                mx_p = self.root.winfo_pointerx()
                my_p = self.root.winfo_pointery()

                ang = math.degrees(math.atan2(py_c - my_p, mx_p - px_c))
                target_ang = math.degrees(math.atan2(py_c - sy_c, sx_c - px_c))
                st["angle"] = ang
                diff = abs((ang - target_ang + 180) % 360 - 180)

                set_panel_sprite(angle_to_sprite_key(ang))
                if diff <= 18.0:
                    st["aligned_now"] = True
                    st["align_hold"] += 0.045
                    if st["align_hold"] >= 1.0:
                        start_phase2()
                        hud_win.after(35, loop_tick)
                        return
                else:
                    st["aligned_now"] = False
                    st["align_hold"] = max(0.0, st["align_hold"] - 0.025)
                render_hud()
            elif st["phase"] == 2:
                if st["holding"]:
                    st["cal_val"] -= 1.65
                else:
                    st["cal_val"] += 1.25

                base_sp = st.get("base_sprite", "panel_45")
                if st["cal_val"] <= 22.0 or st["cal_val"] >= 78.0:
                    set_panel_sprite(f"{base_sp}_red")
                else:
                    set_panel_sprite(base_sp)

                if st["cal_val"] <= 4.0 or st["cal_val"] >= 96.0:
                    beep_async(220, 200)
                    st["cal_val"] = 50.0
                    st["time_left"] = 20.0
                    st["holding"] = False
                    st["fails"] = st.get("fails", 0) + 1
                    set_panel_sprite(base_sp)
                    sub_lbl.config(text="¡Fuera de rango! Reiniciando 20s...", fg="#ff7b72")
                    if st["fails"] >= 2 and st["fails"] % 2 == 0:
                        self.show_speech_bubble("¡Haz clic o mantén el panel solar para mantenerlo en el centro!", duration_ms=3800)
                else:
                    st["time_left"] -= 0.035
                    if st["time_left"] <= 0.0:
                        st["done"] = True
                        set_panel_sprite(base_sp)
                        beep_async(1046, 150)
                        sub_lbl.config(text="¡Paneles alineados y calibrados!", fg="#88ff88")
                        render_hud()
                        if on_complete:
                            hud_win.after(450, lambda: [close_all(), on_complete()])
                        else:
                            hud_win.after(650, close_all)
                        return
                render_hud()
            hud_win.after(35, loop_tick)

        for w in (hud_win, panel_win, sun_win):
            w.bind("<Escape>", lambda e: close_all())

        loop_tick()
        hud_win.focus_force()

    def open_antenna_minigame(self, on_complete=None):
        """Minijuego Fase 3 (2 partes): 1) Código rápido en DuckyScript, 2) Guiar a Martes a buena señal."""
        if hasattr(self, 'antenna_window') and self.antenna_window and self.antenna_window.winfo_exists():
            self.antenna_window.lift()
            self.antenna_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        aw = tk.Toplevel(self.root)
        self.antenna_window = aw
        aw.title("Antena Espacial - Martes")
        aw.attributes("-topmost", True)
        aw.overrideredirect(True)
        aw.config(bg=theme["border"])

        st = {
            "stage": "choose",
            "done": False,
            "snippets": [
                ["ON INIT:", "QUACK"],
                ["__CODE__", "BEEP 440, 0.1"],
                ["ON TICK:", "MOVE 1, 2, -1"],
                ["ON DRAW:", "BG 0"],
                ["TIER: MID", "DESTROY 1"],
            ],
            "cur_lines": [],
            "line_idx": 0,
            "time_left": 12.0,
            "keys": set(),
            "lock": 0.0,
            "last_sonar": 0.0,
        }

        def beep_async(freq, dur=45):
            def _b():
                try:
                    import winsound
                    winsound.Beep(freq, dur)
                except Exception:
                    pass
            threading.Thread(target=_b, daemon=True).start()

        def close_all():
            st["done"] = True
            for w in (aw, st.get("ant_win")):
                try:
                    if w and w.winfo_exists():
                        w.destroy()
                except Exception:
                    pass
            self.antenna_window = None

        pw, ph = 390, 210
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        aw.geometry(f"{pw}x{ph}+{px}+{py}")

        inner = tk.Frame(aw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        title_lbl = tk.Label(top_f, text="📡 ANTENA ESPACIAL (1/2)", font=("Consolas", 9, "bold"),
                             fg=theme["accent"], bg=theme["bg"])
        title_lbl.pack(side=tk.LEFT)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: close_all())

        aw_drag = {"x": 0, "y": 0}
        def on_aw_down(e):
            aw_drag["x"] = e.x
            aw_drag["y"] = e.y
        def on_aw_move(e):
            nx = max(5, min(aw.winfo_x() + e.x - aw_drag["x"], self.screen_w - aw.winfo_width() - 5))
            ny = max(5, min(aw.winfo_y() + e.y - aw_drag["y"], self.screen_h - aw.winfo_height() - 5))
            aw.geometry(f"+{nx}+{ny}")
        for w_d in (top_f, title_lbl):
            w_d.bind("<ButtonPress-1>", on_aw_down)
            w_d.bind("<B1-Motion>", on_aw_move)

        body = tk.Frame(inner, bg=theme["bg"])
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 8))

        def clear_body():
            for w in body.winfo_children():
                w.destroy()

        def start_phase1_ducky():
            st["stage"] = "ducky"
            st["cur_lines"] = list(random.choice(st["snippets"]))
            st["line_idx"] = 0
            st["time_left"] = 12.0
            clear_body()
            title_lbl.config(text="📡 CÓDIGO DUCK OS (1/2)")

            timer_lbl = tk.Label(body, text="⏱️ 12.0s", font=("Consolas", 10, "bold"), fg="#ffd33d", bg=theme["bg"])
            timer_lbl.pack(anchor="e")

            tk.Label(body, text="¡Escribe rápido el código de Duck OS!", font=("Consolas", 8),
                     fg=theme["text"], bg=theme["bg"]).pack(anchor="w")

            code_lbl = tk.Label(body, text="", font=("Consolas", 13, "bold"), fg="#88ff88",
                                bg="#0d1117", bd=1, relief="solid", pady=8)
            code_lbl.pack(fill=tk.X, pady=(6, 6))

            hint_lbl = tk.Label(body, text="Línea 1/2", font=("Consolas", 7, "bold"), fg=theme["accent"], bg=theme["bg"])
            hint_lbl.pack(anchor="w")

            entry_var = tk.StringVar()
            ent = tk.Entry(body, textvariable=entry_var, font=("Consolas", 11, "bold"),
                           bg=theme["input_bg"], fg=theme["text"], insertbackground=theme["accent"],
                           bd=1, relief="solid")
            ent.pack(fill=tk.X, pady=(4, 2))
            ent.focus_force()

            def refresh_code_display(*_):
                if st["stage"] != "ducky" or st["done"] or st.get("auto_case") or not aw.winfo_exists():
                    return
                target = st["cur_lines"][st["line_idx"]]
                typed = entry_var.get()
                # Ajustar mayúsculas/minúsculas automáticamente si coincide con el objetivo
                if typed and target.lower().startswith(typed.lower()):
                    fixed = target[:len(typed)]
                    if typed != fixed:
                        st["auto_case"] = True
                        entry_var.set(fixed)
                        ent.icursor(tk.END)
                        st["auto_case"] = False
                        typed = fixed
                hint_lbl.config(text=f"Línea {st['line_idx']+1}/{len(st['cur_lines'])}  ({len(typed)}/{len(target)})")
                if target.lower().startswith(typed.lower()):
                    code_lbl.config(text=target, fg="#88ff88")
                    ent.config(fg=theme["text"])
                else:
                    code_lbl.config(text=target, fg="#ff7b72")
                    ent.config(fg="#ff7b72")

                if typed.lower() == target.lower():
                    beep_async(880, 40)
                    st["line_idx"] += 1
                    st["auto_case"] = True
                    entry_var.set("")
                    st["auto_case"] = False
                    if st["line_idx"] >= len(st["cur_lines"]):
                        aw.after(10, start_phase2_signal)
                    else:
                        st["time_left"] = 12.0
                        timer_lbl.config(text="⏱️ 12.0s", fg="#88ff88")
                        refresh_code_display()

            entry_var.trace_add("write", refresh_code_display)
            refresh_code_display()

            def tick_ducky():
                if st["stage"] != "ducky" or st["done"] or not aw.winfo_exists():
                    return
                st["time_left"] -= 0.05
                if st["time_left"] <= 0.0:
                    beep_async(220, 180)
                    st["cur_lines"] = list(random.choice(st["snippets"]))
                    st["line_idx"] = 0
                    st["time_left"] = 12.0
                    entry_var.set("")
                    timer_lbl.config(text="¡Tiempo! Nuevo código ⏱️ 12.0s", fg="#ff7b72")
                    refresh_code_display()
                else:
                    timer_lbl.config(text=f"⏱️ {st['time_left']:.1f}s", fg="#ff7b72" if st["time_left"] < 3.5 else "#ffd33d")
                aw.after(50, tick_ducky)

            aw.after(50, tick_ducky)

        def start_phase2_signal():
            st["stage"] = "signal"
            st["lock"] = 0.0
            st["keys"] = set()
            beep_async(988, 90)

            zw, zh = 440, 320
            zx = max(10, min(int(self.screen_w / 2 - zw / 2), self.screen_w - zw - 10))
            zy = max(10, min(int(self.screen_h / 2 - zh / 2), self.screen_h - zh - 10))

            # Convertir la ventana en zona delimitada con centro transparente en el escritorio
            for w in aw.winfo_children():
                w.destroy()
            trans_col = "#010101"
            aw.config(bg=trans_col)
            try:
                aw.attributes("-transparentcolor", trans_col)
            except Exception:
                pass
            aw.geometry(f"{zw}x{zh}+{zx}+{zy}")

            hud = tk.Frame(aw, bg=theme["bg"], bd=2, relief="solid")
            hud.pack(fill=tk.X)
            mode = self.settings.get("antenna_control_mode", "teclado")
            mode_txt = "WASD/Flechas" if mode == "teclado" else "Mouse"
            sig_lbl = tk.Label(hud, text=f"📡 BUSCAR SEÑAL ({mode_txt})", font=("Consolas", 8, "bold"),
                               fg=theme["accent"], bg=theme["bg"])
            sig_lbl.pack(side=tk.LEFT, padx=8, pady=4)
            bar_lbl = tk.Label(hud, text="▁ 0%", font=("Consolas", 9, "bold"), fg="#ffd33d", bg=theme["bg"])
            bar_lbl.pack(side=tk.LEFT, padx=6)
            xb = tk.Label(hud, text="✕", font=("Consolas", 10, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
            xb.pack(side=tk.RIGHT, padx=8)
            xb.bind("<Button-1>", lambda e: close_all())

            zone_cv = tk.Canvas(aw, width=zw, height=zh - 32, bg=trans_col, highlightthickness=3,
                                highlightbackground=theme["accent"])
            zone_cv.pack(fill=tk.BOTH, expand=True)

            # Colocar a Martes dentro de la zona y elegir punto oculto de buena señal
            zstate = {
                "zx": zx, "zy": zy,
                "min_x": zx + 12, "max_x": zx + zw - self.win_w - 12,
                "min_y": zy + 14, "max_y": zy + zh - self.win_h - 12,
            }

            self.pos_x = float((zstate["min_x"] + zstate["max_x"]) // 2)
            self.pos_y = float((zstate["min_y"] + zstate["max_y"]) // 2)
            self.root.geometry(f"{self.win_w}x{self.win_h}+{int(self.pos_x)}+{int(self.pos_y)}")
            self.root.lift()

            af = getattr(self, "antenna_frames", {})
            ant_win, ant_cv, ant_item = self._make_overlay_sprite_win(
                int(self.pos_x + self.win_w / 2 + 18), int(self.pos_y + self.win_h - 82), af.get("red"), 80, 80
            )
            st["ant_win"] = ant_win
            st["ant_state"] = "red"
            st["green_time"] = 0.0

            while True:
                tx = random.randint(zstate["min_x"] + 20, zstate["max_x"] - 20) + self.win_w / 2
                ty = random.randint(zstate["min_y"] + 20, zstate["max_y"] - 20) + self.win_h / 2
                dist0 = math.hypot(tx - (self.pos_x + self.win_w / 2), ty - (self.pos_y + self.win_h / 2))
                if dist0 >= 95:
                    break
            zstate["tx"] = tx
            zstate["ty"] = ty

            z_drag = {"x": 0, "y": 0}
            def on_z_down(e):
                z_drag["x"] = e.x
                z_drag["y"] = e.y
            def on_z_move(e):
                old_x, old_y = aw.winfo_x(), aw.winfo_y()
                nx = max(5, min(old_x + e.x - z_drag["x"], self.screen_w - zw - 5))
                ny = max(5, min(old_y + e.y - z_drag["y"], self.screen_h - zh - 5))
                dx_w = nx - old_x
                dy_w = ny - old_y
                if dx_w == 0 and dy_w == 0:
                    return
                aw.geometry(f"{zw}x{zh}+{nx}+{ny}")
                zstate["zx"] = nx
                zstate["zy"] = ny
                zstate["min_x"] += dx_w
                zstate["max_x"] += dx_w
                zstate["min_y"] += dy_w
                zstate["max_y"] += dy_w
                zstate["tx"] += dx_w
                zstate["ty"] += dy_w
                self.pos_x += dx_w
                self.pos_y += dy_w
                self.root.geometry(f"{self.win_w}x{self.win_h}+{int(self.pos_x)}+{int(self.pos_y)}")
                if ant_win.winfo_exists():
                    ant_win.geometry(f"80x80+{int(self.pos_x + self.win_w / 2 + 18)}+{max(5, int(self.pos_y + self.win_h - 82))}")

            for w_z in (hud, sig_lbl, bar_lbl):
                w_z.bind("<ButtonPress-1>", on_z_down)
                w_z.bind("<B1-Motion>", on_z_move)

            max_dist = math.hypot(zw, zh)

            def on_kp(e):
                st["keys"].add(e.keysym.lower())
            def on_kr(e):
                st["keys"].discard(e.keysym.lower())

            aw.bind("<KeyPress>", on_kp)
            aw.bind("<KeyRelease>", on_kr)
            self.root.bind("<KeyPress>", on_kp)
            self.root.bind("<KeyRelease>", on_kr)
            aw.focus_force()

            def tick_signal():
                if st["stage"] != "signal" or st["done"] or not aw.winfo_exists():
                    return
                dx, dy = 0.0, 0.0
                if mode == "teclado":
                    ks = st["keys"]
                    spd = 5.5
                    if "a" in ks or "left" in ks: dx -= spd
                    if "d" in ks or "right" in ks: dx += spd
                    if "w" in ks or "up" in ks: dy -= spd
                    if "s" in ks or "down" in ks: dy += spd
                else:
                    mx_p = self.root.winfo_pointerx() - self.win_w / 2
                    my_p = self.root.winfo_pointery() - self.win_h / 2
                    vx = mx_p - self.pos_x
                    vy = my_p - self.pos_y
                    d_m = math.hypot(vx, vy)
                    if d_m > 4.0:
                        step = min(6.0, d_m * 0.25)
                        dx = (vx / d_m) * step
                        dy = (vy / d_m) * step

                self.pos_x = max(zstate["min_x"], min(self.pos_x + dx, zstate["max_x"]))
                self.pos_y = max(zstate["min_y"], min(self.pos_y + dy, zstate["max_y"]))
                self.root.geometry(f"{self.win_w}x{self.win_h}+{int(self.pos_x)}+{int(self.pos_y)}")
                if ant_win.winfo_exists():
                    ax = max(5, min(int(self.pos_x + self.win_w / 2 + 18), self.screen_w - 85))
                    ay = max(5, int(self.pos_y + self.win_h - 82))
                    ant_win.geometry(f"80x80+{ax}+{ay}")

                # Actualizar sprite de dirección de Martes
                if abs(dx) > 0.5 or abs(dy) > 0.5:
                    if abs(dx) >= abs(dy):
                        sp_dir = "right" if dx > 0 else "left"
                    else:
                        sp_dir = "down" if dy > 0 else "up"
                else:
                    sp_dir = "center"
                pal = self.current_palette
                if pal in self.frames and sp_dir in self.frames[pal]:
                    self.canvas.itemconfig(self.sprite_item, image=self.frames[pal][sp_dir])

                cx_m = self.pos_x + self.win_w / 2
                cy_m = self.pos_y + self.win_h / 2
                dist = math.hypot(zstate["tx"] - cx_m, zstate["ty"] - cy_m)
                sig = max(5, min(100, int(100 * (1.0 - dist / max_dist))))

                bars = "▁"
                if sig >= 25: bars = "▁▂"
                if sig >= 45: bars = "▁▂▃"
                if sig >= 65: bars = "▁▂▃▄"
                if sig >= 80: bars = "▁▂▃▄▅"
                scol = "#88ff88" if sig >= 80 else ("#ffd33d" if sig >= 50 else "#ff7b72")
                bar_lbl.config(text=f"{bars} {sig}%", fg=scol)

                # Cambiar sprite de antena: rojo (mala), amarillo (cerca), verde (buena)
                new_ant = "green" if sig >= 80 else ("yellow" if sig >= 50 else "red")
                if new_ant != st["ant_state"] and ant_win.winfo_exists():
                    st["ant_state"] = new_ant
                    a_img = af.get(new_ant)
                    if a_img and ant_item:
                        ant_cv.itemconfig(ant_item, image=a_img)
                        ant_win._img_ref = a_img

                now_t = time.time()
                sonar_int = max(0.16, 0.9 - (sig / 100.0) * 0.72)
                if now_t - st["last_sonar"] >= sonar_int:
                    st["last_sonar"] = now_t
                    beep_async(420 + int(sig * 6), 25)

                zone_cv.delete("all")
                if sig >= 80:
                    st["green_time"] += 0.035
                    sig_lbl.config(text=f"📡 ¡VERDE! {min(5.0, st['green_time']):.1f}s / 5.0s", fg="#88ff88")
                    # Barra de fijación en la parte inferior del canvas (5 segundos)
                    bw = int((zw - 40) * min(1.0, st["green_time"] / 5.0))
                    zone_cv.create_rectangle(20, zh - 52, zw - 20, zh - 40, fill="#161b22", outline="#88ff88")
                    if bw > 0:
                        zone_cv.create_rectangle(20, zh - 52, 20 + bw, zh - 40, fill="#88ff88", width=0)
                    if st["green_time"] >= 5.0:
                        st["done"] = True
                        beep_async(1046, 160)
                        if on_complete:
                            aw.after(300, lambda: [close_all(), on_complete()])
                        else:
                            aw.after(450, close_all)
                        return
                else:
                    st["green_time"] = max(0.0, st["green_time"] - 0.025)
                    sig_lbl.config(text=f"📡 BUSCAR SEÑAL ({mode_txt})", fg=theme["accent"])

                aw.after(35, tick_signal)

            aw.after(35, tick_signal)

        def choose_control_first_time():
            clear_body()
            title_lbl.config(text="📡 CONFIGURAR CONTROL")
            tk.Label(body, text="Primera vez: ¿cómo quieres guiar a Martes\npara buscar la señal de la antena?",
                     font=("Consolas", 8, "bold"), fg=theme["text"], bg=theme["bg"], justify=tk.CENTER).pack(pady=(6, 10))

            def pick(mode_val):
                self.settings["antenna_control_mode"] = mode_val
                self._save_settings(self.settings)
                start_phase1_ducky()

            btn_f = tk.Frame(body, bg=theme["bg"])
            btn_f.pack(fill=tk.X, pady=4)
            tk.Button(btn_f, text="⌨️ Teclado\n(WASD / Flechas)", font=("Consolas", 8, "bold"),
                      bg="#238636", fg="#ffffff", bd=0, cursor="hand2", pady=8,
                      command=lambda: pick("teclado")).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))
            tk.Button(btn_f, text="🖱️ Mouse\n(Seguir cursor)", font=("Consolas", 8, "bold"),
                      bg=theme["accent"], fg="#000000", bd=0, cursor="hand2", pady=8,
                      command=lambda: pick("mouse")).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(4, 0))

            tk.Label(body, text="(Luego podrás cambiarlo en Configuración ⚙️)",
                     font=("Consolas", 7), fg=theme["border"], bg=theme["bg"]).pack(pady=(8, 0))

        aw.bind("<Escape>", lambda e: close_all())
        if self.settings.get("antenna_control_mode") in ("teclado", "mouse"):
            start_phase1_ducky()
        else:
            choose_control_first_time()
        aw.focus_force()

    def open_core_defense_minigame(self, on_complete=None):
        """Minijuego Fase 4 (estilo Bloons TD): Defiende el Núcleo IA de los bugs mientras carga al 100%."""
        if hasattr(self, 'core_window') and self.core_window and self.core_window.winfo_exists():
            self.core_window.lift()
            self.core_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        cw = tk.Toplevel(self.root)
        self.core_window = cw
        cw.title("Defensa del Núcleo IA - Martes")
        cw.attributes("-topmost", True)
        cw.overrideredirect(True)
        cw.config(bg=theme["border"])

        pw, ph = 420, 355
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = int(self.pos_y - ph - 10)
        if py < 10:
            py = 10
        cw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            cw._dx, cw._dy = e.x, e.y
        def do_drag(e):
            nx = max(5, min(cw.winfo_x() + e.x - cw._dx, self.screen_w - pw - 5))
            ny = max(5, min(cw.winfo_y() + e.y - cw._dy, self.screen_h - ph - 5))
            cw.geometry(f"+{nx}+{ny}")

        inner = tk.Frame(cw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🧠 DEFENSA DEL NÚCLEO IA (4/4)", font=("Consolas", 9, "bold"),
                      fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for w_d in (top_f, tl):
            w_d.bind("<Button-1>", start_drag)
            w_d.bind("<B1-Motion>", do_drag)

        def close_all():
            st["done"] = True
            try:
                if cw.winfo_exists():
                    cw.destroy()
            except Exception:
                pass
            self.core_window = None

        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: close_all())

        stat_f = tk.Frame(inner, bg=theme["input_bg"], pady=3)
        stat_f.pack(fill=tk.X, padx=10, pady=(0, 4))
        charge_lbl = tk.Label(stat_f, text="⚡ Carga: 0%", font=("Consolas", 8, "bold"), fg="#58a6ff", bg=theme["input_bg"])
        charge_lbl.pack(side=tk.LEFT, padx=8)
        pop_lbl = tk.Label(stat_f, text="🐛 Eliminados: 0", font=("Consolas", 8, "bold"), fg="#88ff88", bg=theme["input_bg"])
        pop_lbl.pack(side=tk.RIGHT, padx=8)

        can_w, can_h = 396, 255
        cv = tk.Canvas(inner, width=can_w, height=can_h, bg="#0d1117", highlightthickness=1, highlightbackground=theme["border"], cursor="crosshair")
        cv.pack(padx=10, pady=2)

        tk.Label(inner, text="Haz clic en los bugs antes de que toquen el Núcleo IA", font=("Consolas", 7),
                 fg=theme["text"], bg=theme["bg"]).pack(pady=(3, 5))

        core_x, core_y = can_w // 2, can_h // 2 + 6
        cf = getattr(self, "core_frames", {})
        img_idle = cf.get("idle")
        img_hit = cf.get("hit")

        st = {
            "charge": 0.0,
            "popped": 0,
            "bugs": [],
            "pops": [],
            "spawn_cd": 0.6,
            "hit_flash": 0.0,
            "done": False,
            "next_id": 1,
        }

        def beep_async(freq, dur=40):
            def _b():
                try:
                    import winsound
                    winsound.Beep(freq, dur)
                except Exception:
                    pass
            threading.Thread(target=_b, daemon=True).start()

        def spawn_bug():
            side = random.choice(["left", "right", "top", "bottom"])
            if side == "left":
                bx, by = -10.0, float(random.randint(25, can_h - 20))
            elif side == "right":
                bx, by = float(can_w + 10), float(random.randint(25, can_h - 20))
            elif side == "top":
                bx, by = float(random.randint(20, can_w - 20)), 10.0
            else:
                bx, by = float(random.randint(20, can_w - 20)), float(can_h + 10)

            tier = "red"
            hp = 1
            spd = random.uniform(1.6, 2.3)
            r = 13
            if st["charge"] >= 45.0 and random.random() < 0.30:
                tier = "purple"
                hp = 2
                spd = random.uniform(1.3, 1.8)
                r = 15
            elif st["charge"] >= 20.0 and random.random() < 0.35:
                tier = "yellow"
                hp = 1
                spd = random.uniform(2.4, 3.1)
                r = 11

            st["bugs"].append({
                "id": st["next_id"],
                "x": bx, "y": by,
                "hp": hp, "tier": tier, "spd": spd, "r": r
            })
            st["next_id"] += 1

        def on_canvas_click(e):
            if st["done"]:
                return
            mx, my = e.x, e.y
            hit_any = False
            for b in reversed(st["bugs"]):
                if math.hypot(mx - b["x"], my - b["y"]) <= b["r"] + 10:
                    b["hp"] -= 1
                    hit_any = True
                    if b["hp"] <= 0:
                        st["bugs"].remove(b)
                        st["popped"] += 1
                        st["pops"].append({"x": b["x"], "y": b["y"], "t": 0.25})
                        beep_async(920, 28)
                    else:
                        b["tier"] = "red"
                        beep_async(620, 25)
                    break
            if hit_any:
                pop_lbl.config(text=f"🐛 Eliminados: {st['popped']}")

        cv.bind("<Button-1>", on_canvas_click)

        def render_frame():
            if not cw.winfo_exists():
                return
            cv.delete("all")

            # Barra de carga en la parte superior del canvas
            bw = int((can_w - 24) * min(1.0, st["charge"] / 100.0))
            cv.create_rectangle(12, 8, can_w - 12, 20, fill="#161b22", outline="#30363d")
            if bw > 0:
                cv.create_rectangle(12, 8, 12 + bw, 20, fill="#58a6ff" if st["hit_flash"] <= 0 else "#ff7b72", width=0)

            # Aura y Núcleo IA
            aura_col = "#ff4d4d" if st["hit_flash"] > 0 else "#00a5e1"
            cv.create_oval(core_x - 36, core_y - 36, core_x + 36, core_y + 36, outline=aura_col, width=2, dash=(4, 4))
            c_img = img_hit if (st["hit_flash"] > 0 and img_hit) else img_idle
            if c_img:
                cv.create_image(core_x, core_y, image=c_img)
                cw._core_img_ref = c_img
            else:
                cv.create_oval(core_x - 24, core_y - 24, core_x + 24, core_y + 24, fill=aura_col, outline="#ffffff", width=2)

            # Bugs estilo Bloons (sprites recoloreados de marte_bug_sprite)
            colors = {"red": ("#ff4d4d", "#a81c1c"), "yellow": ("#ffd33d", "#b58900"), "purple": ("#b37feb", "#531dab")}
            cw._bug_img_refs = []
            for b in st["bugs"]:
                b_img = cf.get(f"bug_{b['tier']}")
                if b_img:
                    cv.create_image(b["x"], b["y"], image=b_img)
                    cw._bug_img_refs.append(b_img)
                else:
                    fill_c, out_c = colors.get(b["tier"], ("#ff4d4d", "#a81c1c"))
                    r = b["r"]
                    cv.create_oval(b["x"] - r, b["y"] - r, b["x"] + r, b["y"] + r, fill=fill_c, outline=out_c, width=2)

            # Explosiones pop
            for p in st["pops"]:
                cv.create_text(p["x"], p["y"], text="💥", font=("Segoe UI Emoji", 12))

        def tick_core():
            if st["done"] or not cw.winfo_exists():
                return
            dt = 0.035
            st["charge"] = min(100.0, st["charge"] + 5.8 * dt)
            if st["hit_flash"] > 0:
                st["hit_flash"] = max(0.0, st["hit_flash"] - dt)

            st["spawn_cd"] -= dt
            if st["spawn_cd"] <= 0:
                spawn_bug()
                st["spawn_cd"] = max(0.48, 1.05 - (st["charge"] / 100.0) * 0.5)

            for b in list(st["bugs"]):
                vx = core_x - b["x"]
                vy = core_y - b["y"]
                d = math.hypot(vx, vy)
                if d <= 30.0:
                    st["bugs"].remove(b)
                    st["charge"] = max(0.0, st["charge"] - 12.0)
                    st["hit_flash"] = 0.30
                    beep_async(200, 120)
                else:
                    b["x"] += (vx / d) * b["spd"]
                    b["y"] += (vy / d) * b["spd"]

            st["pops"] = [p for p in st["pops"] if (p.__setitem__("t", p["t"] - dt) or True) and p["t"] > 0]

            charge_lbl.config(text=f"⚡ Carga: {int(st['charge'])}%", fg="#ff7b72" if st["hit_flash"] > 0 else "#58a6ff")
            render_frame()

            if st["charge"] >= 100.0:
                st["done"] = True
                beep_async(1046, 180)
                charge_lbl.config(text="⚡ ¡NÚCLEO AL 100%!", fg="#88ff88")
                if on_complete:
                    cw.after(450, lambda: [close_all(), on_complete()])
                else:
                    cw.after(650, close_all)
                return

            cw.after(35, tick_core)

        cw.bind("<Escape>", lambda e: close_all())
        tick_core()
        cw.focus_force()

    def _get_space_photos_catalog(self):
        """Catálogo de 5 fotos espaciales pixel-art (24x24) reconstruibles desde sensores (v1.2.5)."""
        def mk_grid(bg="#090c18"):
            return [[bg for _ in range(24)] for _ in range(24)]

        def plot_stars(g, pts):
            for sx, sy, col in pts:
                if 0 <= sx < 24 and 0 <= sy < 24:
                    g[sy][sx] = col

        # 0: Planeta Anillado
        g0 = mk_grid("#080b18")
        plot_stars(g0, [(2, 3, "#ffffff"), (20, 4, "#ffd33d"), (4, 19, "#88ccff"), (21, 18, "#ffffff"), (18, 2, "#aaaaff"), (3, 10, "#ffd33d")])
        for y in range(24):
            for x in range(24):
                dx, dy = x - 11.5, y - 11.5
                d = math.hypot(dx, dy)
                if d <= 5.8:
                    g0[y][x] = "#ff9f43" if (x + y) % 3 != 0 else "#e67e22"
                    if dy < -1.5 and dx < 1.5:
                        g0[y][x] = "#ffd33d"
                # Anillo inclinado
                rx = dx * 0.85 + dy * 0.5
                ry = -dx * 0.5 + dy * 0.85
                if 6.8 <= math.hypot(rx * 0.75, ry * 2.2) <= 9.2:
                    if not (d <= 5.8 and dy < 0):
                        g0[y][x] = "#58a6ff" if (x % 2 == 0) else "#9be9ff"

        # 1: Cometa Estelar
        g1 = mk_grid("#060916")
        plot_stars(g1, [(2, 2, "#ffffff"), (5, 19, "#ffd33d"), (19, 19, "#ffffff"), (21, 5, "#88ff88"), (14, 3, "#ffffff")])
        for i in range(13):
            cx, cy = 18 - i, 6 + i
            for oy in range(-2, 3):
                for ox in range(-2, 3):
                    nx, ny = cx + ox, cy + oy
                    if 0 <= nx < 24 and 0 <= ny < 24 and abs(ox) + abs(oy) <= (3 - i // 5):
                        g1[ny][nx] = "#3be2ff" if i > 3 else "#b8f4ff"
        for y in range(14, 21):
            for x in range(4, 11):
                if math.hypot(x - 7, y - 17) <= 2.6:
                    g1[y][x] = "#ffffff" if math.hypot(x - 7, y - 17) <= 1.4 else "#79f2ff"

        # 2: OVNI Marciano
        g2 = mk_grid("#0a081a")
        plot_stars(g2, [(3, 3, "#ffd33d"), (20, 4, "#ffffff"), (2, 18, "#88ff88"), (21, 20, "#ffd33d"), (12, 2, "#ffffff")])
        for y in range(13, 23):
            hw = 1 + (y - 13) * 0.45
            for x in range(24):
                if abs(x - 11.5) <= hw:
                    g2[y][x] = "#2a6f4e" if (y % 2 == 0) else "#4cff88"
        for y in range(6, 14):
            for x in range(4, 20):
                dx, dy = x - 11.5, y - 10.5
                if (dx / 7.5) ** 2 + (dy / 2.2) ** 2 <= 1.0:
                    g2[y][x] = "#b0bec5" if y < 11 else "#607d8b"
                elif 6 <= y <= 9 and 8 <= x <= 15 and math.hypot(x - 11.5, y - 9) <= 3.6:
                    g2[y][x] = "#58d5ff"
        for lx in (6, 9, 12, 15, 17):
            g2[11][lx] = "#ffd33d"

        # 3: Nebulosa Cósmica
        g3 = mk_grid("#090414")
        plot_stars(g3, [(3, 4, "#ffffff"), (20, 3, "#ffffff"), (5, 20, "#ffd33d"), (19, 19, "#ffffff"), (12, 12, "#ffffff")])
        for y in range(24):
            for x in range(24):
                d1 = math.hypot(x - 9, y - 10)
                d2 = math.hypot(x - 15, y - 14)
                if d1 < 7.5 or d2 < 7.0:
                    v = min(d1, d2)
                    if v < 2.6:
                        g3[y][x] = "#ffd6ff"
                    elif v < 4.5:
                        g3[y][x] = "#d955ff"
                    elif v < 6.2:
                        g3[y][x] = "#7b2cbf"
                    else:
                        g3[y][x] = "#3c096c"

        # 4: Patito Espacial (Duck OS)
        g4 = mk_grid("#07101f")
        plot_stars(g4, [(2, 3, "#ffffff"), (20, 3, "#ffd33d"), (3, 20, "#58a6ff"), (21, 18, "#ffffff"), (18, 21, "#ffd33d")])
        for y in range(5, 19):
            for x in range(5, 19):
                d = math.hypot(x - 11.5, y - 11.5)
                if 6.2 <= d <= 7.2:
                    g4[y][x] = "#8be9fd"  # casco espacial
        for y in range(9, 17):
            for x in range(8, 16):
                if math.hypot(x - 11.5, y - 13.5) <= 3.4 or math.hypot(x - 11.5, y - 9.8) <= 2.3:
                    g4[y][x] = "#ffd33d"
        g4[9][10] = "#111111"
        g4[9][13] = "#111111"
        g4[10][11] = "#ff7b00"
        g4[10][12] = "#ff7b00"

        return [
            {"id": "planet", "title": "🪐 Planeta Anillado", "grid": g0},
            {"id": "comet", "title": "☄️ Cometa Estelar", "grid": g1},
            {"id": "ufo", "title": "🛸 OVNI Marciano", "grid": g2},
            {"id": "nebula", "title": "🌌 Nebulosa Cósmica", "grid": g3},
            {"id": "duck", "title": "🦆 Patito Espacial (Duck OS)", "grid": g4},
        ]

    def _draw_photo_region(self, cv, grid, gx0, gy0, gw, gh, cx0, cy0, px_sz):
        for py in range(gh):
            row = grid[gy0 + py]
            for px in range(gw):
                x = cx0 + px * px_sz
                y = cy0 + py * px_sz
                cv.create_rectangle(x, y, x + px_sz, y + px_sz, fill=row[gx0 + px], outline="")

    def _save_reconstructed_photo(self, photo_def, reward_coins=15):
        d = self._load_economy_data()
        sat = self._ensure_satellite_fleet(d)
        act = self._get_active_satellite(d)
        sat_name = act["name"] if act else "Satélite Orbital"
        photos = sat.setdefault("photos", [])
        photos.append({
            "photo_id": photo_def["id"],
            "title": photo_def["title"],
            "sat_name": sat_name,
            "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        d["mart_coins"] = d.get("mart_coins", 0) + reward_coins
        self._inc_stat("coins_earned", reward_coins, d)
        self._inc_stat("minigames_won", 1, d)
        self._save_economy_data(d)

    def open_photo_mode_chooser(self, photo_id=None, on_complete=None):
        """Pregunta al jugador con cuál de los 2 métodos reconstruir la foto espacial (v1.2.5)."""
        if hasattr(self, 'photo_mode_win') and self.photo_mode_win and self.photo_mode_win.winfo_exists():
            self.photo_mode_win.lift()
            self.photo_mode_win.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        pmw = tk.Toplevel(self.root)
        self.photo_mode_win = pmw
        pmw.title("Modo de Reconstrucción - Martes")
        pmw.attributes("-topmost", True)
        pmw.overrideredirect(True)
        pmw.config(bg=theme["accent"])

        has_cam = self._sat_has_part("camera")
        w, h = (360 if has_cam else 320), 185
        px = max(10, min(int(self.pos_x + self.win_w / 2 - w / 2), self.screen_w - w - 10))
        py = max(10, int(self.pos_y - h - 10))
        pmw.geometry(f"{w}x{h}+{px}+{py}")

        def start_drag(e):
            pmw._dx, pmw._dy = e.x, e.y
        def do_drag(e):
            pmw.geometry(f"+{pmw.winfo_x() + e.x - pmw._dx}+{pmw.winfo_y() + e.y - pmw._dy}")

        inner = tk.Frame(pmw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="📸 RECONSTRUIR FOTO", font=("Consolas", 9, "bold"), fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["accent"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: pmw.destroy())

        tk.Label(inner, text="El satélite captó datos de sensores.\n¿Cómo quieres reconstruir la foto?",
                 font=("Consolas", 8), fg=theme["text"], bg=theme["bg"], justify=tk.CENTER).pack(pady=(2, 8))

        btn_f = tk.Frame(inner, bg=theme["bg"])
        btn_f.pack(fill=tk.X, padx=10, pady=(0, 8))
        tk.Button(btn_f, text="🧩 Bloques 3×3\n(+15 🪙)", font=("Consolas", 8, "bold"),
                  bg="#238636", fg="#ffffff", bd=0, relief="flat", highlightthickness=0, cursor="hand2", pady=6,
                  command=lambda: [pmw.destroy(), self.open_photo_puzzle_minigame(photo_id=photo_id, on_complete=on_complete)]
                  ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))
        tk.Button(btn_f, text="🎯 Escáner 4×4\n(+20 🪙)", font=("Consolas", 8, "bold"),
                  bg=theme["accent"], fg="#000000", bd=0, relief="flat", highlightthickness=0, cursor="hand2", pady=6,
                  command=lambda: [pmw.destroy(), self.open_photo_scanner_minigame(photo_id=photo_id, on_complete=on_complete)]
                  ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(4, 0))
        if has_cam:
            tk.Button(btn_f, text="📷 Cámara\n(+25 🪙)", font=("Consolas", 8, "bold"),
                      bg="#1f6feb", fg="#ffffff", bd=0, relief="flat", highlightthickness=0, cursor="hand2", pady=6,
                      command=lambda: [pmw.destroy(), self.open_camera_capture_dialog(photo_id=photo_id, on_complete=on_complete)]
                      ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(4, 0))

        pmw.bind("<Escape>", lambda e: pmw.destroy())
        pmw.focus_force()

    def open_photo_puzzle_minigame(self, photo_id=None, on_complete=None):
        """Minijuego Foto Espacial #1: 🧩 Bloques de Telemetría 3x3 (intercambiar bloques)."""
        if hasattr(self, 'photo_game_win') and self.photo_game_win and self.photo_game_win.winfo_exists():
            self.photo_game_win.lift()
            self.photo_game_win.focus_force()
            return

        catalog = self._get_space_photos_catalog()
        pdef = next((p for p in catalog if p["id"] == photo_id), None) or random.choice(catalog)
        grid = pdef["grid"]

        theme = PALETTE_THEMES[self.current_palette]
        pw_win = tk.Toplevel(self.root)
        self.photo_game_win = pw_win
        pw_win.title("Reconstruir Foto (3x3)")
        pw_win.attributes("-topmost", True)
        pw_win.overrideredirect(True)
        pw_win.config(bg=theme["accent"])

        w, h = 300, 345
        px = max(10, min(int(self.pos_x + self.win_w / 2 - w / 2), self.screen_w - w - 10))
        py = max(10, int(self.pos_y - h - 10))
        pw_win.geometry(f"{w}x{h}+{px}+{py}")

        def start_drag(e):
            pw_win._dx, pw_win._dy = e.x, e.y
        def do_drag(e):
            pw_win.geometry(f"+{pw_win.winfo_x() + e.x - pw_win._dx}+{pw_win.winfo_y() + e.y - pw_win._dy}")

        inner = tk.Frame(pw_win, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🧩 RECONSTRUIR FOTO (3×3)", font=("Consolas", 9, "bold"), fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["accent"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: pw_win.destroy())

        info_lbl = tk.Label(inner, text="Intercambia 2 bloques para armar la foto", font=("Consolas", 7, "bold"),
                            fg=theme["text"], bg=theme["input_bg"], pady=4)
        info_lbl.pack(fill=tk.X, padx=10, pady=(0, 8))

        cv = tk.Canvas(inner, width=216, height=216, bg="#0d1117", highlightthickness=1, highlightbackground=theme["border"], cursor="hand2")
        cv.pack(pady=2)

        tiles = list(range(9))
        while tiles == list(range(9)):
            random.shuffle(tiles)
        st = {"sel": None, "moves": 0, "done": False}

        def beep_async(f, d_ms=40):
            def _b():
                try:
                    import winsound
                    if getattr(self, "sound_enabled", True):
                        winsound.Beep(f, d_ms)
                except Exception:
                    pass
            threading.Thread(target=_b, daemon=True).start()

        def render_board():
            if not pw_win.winfo_exists():
                return
            cv.delete("all")
            tile_px = 72
            cell_px = 9  # 8x8 = 24/3, 8*9 = 72
            for pos_idx, src_idx in enumerate(tiles):
                pr, pc = divmod(pos_idx, 3)
                sr, sc = divmod(src_idx, 3)
                x0, y0 = pc * tile_px, pr * tile_px
                self._draw_photo_region(cv, grid, sc * 8, sr * 8, 8, 8, x0, y0, cell_px)
                if not st["done"]:
                    bcol = "#ffd33d" if st["sel"] == pos_idx else ("#88ff88" if pos_idx == src_idx else "#30363d")
                    bw = 3 if st["sel"] == pos_idx else 1
                    cv.create_rectangle(x0 + 1, y0 + 1, x0 + tile_px - 1, y0 + tile_px - 1, outline=bcol, width=bw)

        def on_click(e):
            if st["done"]:
                return
            c = max(0, min(2, e.x // 72))
            r = max(0, min(2, e.y // 72))
            idx = r * 3 + c
            if st["sel"] is None:
                st["sel"] = idx
                beep_async(620, 25)
            elif st["sel"] == idx:
                st["sel"] = None
            else:
                a, b = st["sel"], idx
                tiles[a], tiles[b] = tiles[b], tiles[a]
                st["sel"] = None
                st["moves"] += 1
                beep_async(780, 30)
                if tiles == list(range(9)):
                    st["done"] = True
                    beep_async(1046, 150)
                    self._save_reconstructed_photo(pdef, reward_coins=15)
                    info_lbl.config(text=f"🎉 ¡{pdef['title']}! (+15 🪙)", fg="#88ff88")
                    self.do_hop(height=-10.0)
                    self.show_speech_bubble(f"📸 ¡Foto reconstruida: {pdef['title']}! (+15 🪙)", duration_ms=4000)
                    render_board()
                    if on_complete:
                        pw_win.after(900, lambda: [pw_win.destroy() if pw_win.winfo_exists() else None, on_complete()])
                    else:
                        pw_win.after(1400, lambda: pw_win.destroy() if pw_win.winfo_exists() else None)
                    return
            render_board()

        cv.bind("<Button-1>", on_click)
        tk.Button(inner, text="Cerrar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, relief="flat", highlightthickness=0, cursor="hand2", padx=10, pady=3,
                  command=pw_win.destroy).pack(anchor="e", padx=10, pady=(6, 8))
        render_board()
        pw_win.bind("<Escape>", lambda e: pw_win.destroy())
        pw_win.focus_force()

    def open_photo_scanner_minigame(self, photo_id=None, on_complete=None):
        """Minijuego Foto Espacial #3 (Prueba en Debug): 🎯 Escáner de Coordenadas 4x4."""
        if hasattr(self, 'photo_scan_win') and self.photo_scan_win and self.photo_scan_win.winfo_exists():
            self.photo_scan_win.lift()
            self.photo_scan_win.focus_force()
            return

        catalog = self._get_space_photos_catalog()
        pdef = next((p for p in catalog if p["id"] == photo_id), None) or random.choice(catalog)
        grid = pdef["grid"]

        theme = PALETTE_THEMES[self.current_palette]
        sw = tk.Toplevel(self.root)
        self.photo_scan_win = sw
        sw.title("Escáner de Coordenadas (4x4)")
        sw.attributes("-topmost", True)
        sw.overrideredirect(True)
        sw.config(bg=theme["accent"])

        w, h = 310, 365
        px = max(10, min(int(self.pos_x + self.win_w / 2 - w / 2), self.screen_w - w - 10))
        py = max(10, int(self.pos_y - h - 10))
        sw.geometry(f"{w}x{h}+{px}+{py}")

        def start_drag(e):
            sw._dx, sw._dy = e.x, e.y
        def do_drag(e):
            sw.geometry(f"+{sw.winfo_x() + e.x - sw._dx}+{sw.winfo_y() + e.y - sw._dy}")

        inner = tk.Frame(sw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🎯 ESCÁNER SENSOR (4×4)", font=("Consolas", 9, "bold"), fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["accent"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: sw.destroy())

        cmd_lbl = tk.Label(inner, text="", font=("Consolas", 9, "bold"), fg="#ffd33d", bg=theme["input_bg"], pady=4)
        cmd_lbl.pack(fill=tk.X, padx=10, pady=(0, 6))

        cv = tk.Canvas(inner, width=216, height=216, bg="#0d1117", highlightthickness=1, highlightbackground=theme["border"], cursor="crosshair")
        cv.pack(pady=2)

        cols_lbl = ["A", "B", "C", "D"]
        targets = [(r, c) for r in range(4) for c in range(4)]
        random.shuffle(targets)
        targets = targets[:6]
        st = {"revealed": set(), "idx": 0, "done": False}

        def beep_async(f, d_ms=40):
            def _b():
                try:
                    import winsound
                    if getattr(self, "sound_enabled", True):
                        winsound.Beep(f, d_ms)
                except Exception:
                    pass
            threading.Thread(target=_b, daemon=True).start()

        def coord_name(r, c):
            return f"{cols_lbl[c]}{r + 1}"

        def render_scan():
            if not sw.winfo_exists():
                return
            cv.delete("all")
            sec_px = 54
            cell_px = 9  # 6*9 = 54 (24/4 = 6)
            for r in range(4):
                for c in range(4):
                    x0, y0 = c * sec_px, r * sec_px
                    if st["done"] or (r, c) in st["revealed"]:
                        self._draw_photo_region(cv, grid, c * 6, r * 6, 6, 6, x0, y0, cell_px)
                        cv.create_rectangle(x0, y0, x0 + sec_px, y0 + sec_px, outline="#30363d", width=1)
                    else:
                        cv.create_rectangle(x0, y0, x0 + sec_px, y0 + sec_px, fill="#161b22", outline="#30363d", width=1)
                        cv.create_text(x0 + sec_px // 2, y0 + sec_px // 2, text=coord_name(r, c),
                                       font=("Consolas", 9, "bold"), fill="#58a6ff")
            if not st["done"]:
                tr, tc = targets[st["idx"]]
                cmd_lbl.config(text=f"📡 Escanea sector: {coord_name(tr, tc)}  ({st['idx']}/{len(targets)})", fg="#ffd33d")

        def on_click(e):
            if st["done"]:
                return
            c = max(0, min(3, e.x // 54))
            r = max(0, min(3, e.y // 54))
            tr, tc = targets[st["idx"]]
            if (r, c) == (tr, tc):
                st["revealed"].add((r, c))
                st["idx"] += 1
                beep_async(920, 35)
                if st["idx"] >= len(targets):
                    st["done"] = True
                    beep_async(1046, 150)
                    self._save_reconstructed_photo(pdef, reward_coins=20)
                    cmd_lbl.config(text=f"🎉 ¡{pdef['title']}! (+20 🪙)", fg="#88ff88")
                    self.do_hop(height=-10.0)
                    self.show_speech_bubble(f"🎯📸 ¡Escaneo completo: {pdef['title']}! (+20 🪙)", duration_ms=4000)
                    render_scan()
                    if on_complete:
                        sw.after(900, lambda: [sw.destroy() if sw.winfo_exists() else None, on_complete()])
                    else:
                        sw.after(1400, lambda: sw.destroy() if sw.winfo_exists() else None)
                    return
                render_scan()
            else:
                beep_async(220, 80)

        cv.bind("<Button-1>", on_click)
        tk.Button(inner, text="Cerrar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, relief="flat", highlightthickness=0, cursor="hand2", padx=10, pady=3,
                  command=sw.destroy).pack(anchor="e", padx=10, pady=(6, 8))
        render_scan()
        sw.bind("<Escape>", lambda e: sw.destroy())
        sw.focus_force()

    def open_photo_album_dialog(self, show_all_debug=False):
        """Álbum de Fotos Espaciales reconstruidas por el satélite (v1.2.5)."""
        if hasattr(self, 'album_window') and self.album_window and self.album_window.winfo_exists():
            try:
                self.album_window.destroy()
            except Exception:
                pass

        theme = PALETTE_THEMES[self.current_palette]
        alw = tk.Toplevel(self.root)
        self.album_window = alw
        alw.title("Álbum Espacial - Martes")
        alw.attributes("-topmost", True)
        alw.overrideredirect(True)
        alw.config(bg=theme["accent"])

        w, h = 365, 390
        px = max(10, min(int(self.pos_x + self.win_w / 2 - w / 2), self.screen_w - w - 10))
        py = max(10, int(self.pos_y - h - 10))
        alw.geometry(f"{w}x{h}+{px}+{py}")

        def start_drag(e):
            alw._dx, alw._dy = e.x, e.y
        def do_drag(e):
            alw.geometry(f"+{alw.winfo_x() + e.x - alw._dx}+{alw.winfo_y() + e.y - alw._dy}")

        inner = tk.Frame(alw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="📸 ÁLBUM ESPACIAL", font=("Consolas", 10, "bold"), fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["accent"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: alw.destroy())

        scroll_wrap = tk.Frame(inner, bg=theme["bg"])
        scroll_wrap.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)
        cv = tk.Canvas(scroll_wrap, bg=theme["bg"], highlightthickness=0)
        sb = tk.Scrollbar(scroll_wrap, orient="vertical", command=cv.yview)
        list_f = tk.Frame(cv, bg=theme["bg"])
        list_f.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cw_id = cv.create_window((0, 0), window=list_f, anchor="nw")
        cv.bind("<Configure>", lambda e: cv.itemconfig(cw_id, width=e.width))
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        def _on_wheel(e):
            if cv.winfo_exists():
                if getattr(e, "num", None) == 4: cv.yview_scroll(-1, "units")
                elif getattr(e, "num", None) == 5: cv.yview_scroll(1, "units")
                elif e.delta: cv.yview_scroll(int(-1 * (e.delta / 120)), "units")
        cv.bind_all("<MouseWheel>", _on_wheel)
        cv.bind_all("<Button-4>", _on_wheel)
        cv.bind_all("<Button-5>", _on_wheel)
        alw.bind("<Destroy>", lambda e: [cv.unbind_all(s) for s in ("<MouseWheel>", "<Button-4>", "<Button-5>")] if e.widget == alw else None)

        d = self._load_economy_data()
        catalog_list = self._get_space_photos_catalog()
        catalog = {p["id"]: p for p in catalog_list}
        if show_all_debug:
            photos = [{"photo_id": p["id"], "title": p["title"], "sat_name": "DEV PREVIEW", "date": "Todas"} for p in catalog_list]
            tl.config(text=f"📸 ÁLBUM COMPLETO DEV ({len(photos)})")
        else:
            photos = list(reversed(self._ensure_satellite_fleet(d).get("photos", [])))
            tl.config(text=f"📸 ÁLBUM ESPACIAL ({len(photos)})")

        if not photos:
            tk.Label(list_f, text="Aún no hay fotos reconstruidas.\n¡Recibe señales del satélite para captar una!",
                     font=("Consolas", 8), fg=theme["border"], bg=theme["bg"], justify=tk.CENTER).pack(pady=30)
        else:
            has_analyzer = (not show_all_debug) and self._sat_has_part("analyzer", d)
            raw_photos = self._ensure_satellite_fleet(d).get("photos", [])
            spectral_notes = {
                "nebula": "Espectro: Hidrógeno alfa + polvo estelar ionizado.",
                "saturn": "Espectro: Anillos de hielo puro (99.4%) y silicato.",
                "earth": "Espectro: Nitrógeno, oxígeno y firma oceánica azul.",
                "comet": "Espectro: Cola de CO+ brillante y núcleo helado.",
                "ufo": "Espectro: ¡Señal anómala de plasma no identificado! 🛸",
                "galaxy": "Espectro: Cúmulo espiral con miles de millones de soles.",
            }
            for rev_idx, item in enumerate(photos):
                orig_idx = len(raw_photos) - 1 - rev_idx
                pdef = catalog.get(item.get("photo_id"))
                card = tk.Frame(list_f, bg=theme["input_bg"], bd=1, relief="solid")
                card.pack(fill=tk.X, pady=3)
                if pdef:
                    pcv = tk.Canvas(card, width=72, height=72, bg="#080b18", highlightthickness=0)
                    pcv.pack(side=tk.LEFT, padx=6, pady=6)
                    self._draw_photo_region(pcv, pdef["grid"], 0, 0, 24, 24, 0, 0, 3)
                info = tk.Frame(card, bg=theme["input_bg"])
                info.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4, pady=6)
                title_txt = item.get("title", "Foto") + (" ✨" if item.get("analyzed") else "")
                tk.Label(info, text=title_txt, font=("Consolas", 9, "bold"), fg=theme["accent"], bg=theme["input_bg"], anchor="w").pack(fill=tk.X)
                tk.Label(info, text=f"🛰️ {item.get('sat_name', 'Satélite')}", font=("Consolas", 7), fg=theme["text"], bg=theme["input_bg"], anchor="w").pack(fill=tk.X)
                tk.Label(info, text=f"📅 {item.get('date', '')}", font=("Consolas", 7), fg=theme["border"], bg=theme["input_bg"], anchor="w").pack(fill=tk.X)
                if item.get("analyzed"):
                    sn = spectral_notes.get(item.get("photo_id"), "Espectro: Radiación cósmica estable.")
                    tk.Label(info, text=f"🔬 {sn}", font=("Consolas", 7), fg="#88ff88", bg=theme["input_bg"], anchor="w", wraplength=210, justify=tk.LEFT).pack(fill=tk.X, pady=(2, 0))
                elif has_analyzer:
                    def do_analyze(idx=orig_idx):
                        d_an = self._load_economy_data()
                        ph_list = self._ensure_satellite_fleet(d_an).get("photos", [])
                        if 0 <= idx < len(ph_list) and not ph_list[idx].get("analyzed"):
                            ph_list[idx]["analyzed"] = True
                            d_an["mart_coins"] = d_an.get("mart_coins", 0) + 15
                            self._inc_stat("coins_earned", 15, d_an)
                            self._save_economy_data(d_an)
                            self.show_speech_bubble("🔬 ¡Foto analizada! +15 🪙 Mart-Coins", duration_ms=2600)
                            alw.destroy()
                            self.open_photo_album_dialog()
                    tk.Button(info, text="🔬 Analizar (+15 🪙)", font=("Consolas", 7, "bold"),
                              bg="#1f6feb", fg="#ffffff", bd=0, cursor="hand2", padx=6, pady=2,
                              command=do_analyze).pack(anchor="w", pady=(3, 0))

        tk.Button(inner, text="Cerrar", font=("Consolas", 8, "bold"), bg=theme["border"], fg=theme["text"],
                  bd=0, relief="flat", highlightthickness=0, cursor="hand2", padx=10, pady=4,
                  command=alw.destroy).pack(anchor="e", padx=10, pady=(4, 8))
        alw.bind("<Escape>", lambda e: alw.destroy())
        alw.focus_force()

    def open_camera_capture_dialog(self, photo_id=None, on_complete=None):
        """📷 Cámara Óptica: captura una foto espacial directa sin reconstrucción (+25 🪙)."""
        catalog = self._get_space_photos_catalog()
        pdef = next((p for p in catalog if p["id"] == photo_id), None) or random.choice(catalog)
        self._save_reconstructed_photo(pdef, reward_coins=25)
        self.do_hop(height=-8.0)

        theme = PALETTE_THEMES[self.current_palette]
        cw = tk.Toplevel(self.root)
        cw.title("Cámara Óptica - Martes")
        cw.attributes("-topmost", True)
        cw.overrideredirect(True)
        cw.config(bg="#1f6feb")
        w, h = 280, 270
        px = max(10, min(int(self.pos_x + self.win_w / 2 - w / 2), self.screen_w - w - 10))
        py = max(10, int(self.pos_y - h - 10))
        cw.geometry(f"{w}x{h}+{px}+{py}")

        inner = tk.Frame(cw, bg=theme["bg"])
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        tk.Label(inner, text="📷 ¡FOTO CAPTURADA!", font=("Consolas", 10, "bold"), fg="#58a6ff", bg=theme["bg"]).pack(pady=(10, 4))
        cv = tk.Canvas(inner, width=144, height=144, bg="#ffffff", highlightthickness=1, highlightbackground="#58a6ff")
        cv.pack(pady=4)
        cw.after(140, lambda: cv.winfo_exists() and (cv.config(bg="#080b18"), self._draw_photo_region(cv, pdef["grid"], 0, 0, 24, 24, 0, 0, 6)))
        tk.Label(inner, text=f"{pdef['title']}  (+25 🪙)", font=("Consolas", 8, "bold"), fg="#88ff88", bg=theme["bg"]).pack(pady=4)
        tk.Button(inner, text="🖼️ Ver Álbum", font=("Consolas", 8, "bold"), bg="#238636", fg="#ffffff",
                  bd=0, cursor="hand2", padx=10, pady=4,
                  command=lambda: [cw.destroy(), self.open_photo_album_dialog()]).pack(side=tk.LEFT, padx=(24, 6), pady=(2, 10))
        tk.Button(inner, text="Cerrar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=10, pady=4, command=cw.destroy).pack(side=tk.RIGHT, padx=(6, 24), pady=(2, 10))
        if callable(on_complete):
            on_complete()
        cw.bind("<Escape>", lambda e: cw.destroy())

    def open_satellite_expansions(self):
        """🧩 Hangar de Expansiones del Satélite (v1.3)."""
        if hasattr(self, 'sat_exp_win') and self.sat_exp_win and self.sat_exp_win.winfo_exists():
            self.sat_exp_win.lift()
            self.sat_exp_win.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        ew = tk.Toplevel(self.root)
        self.sat_exp_win = ew
        ew.title("Expansiones del Satélite - Martes")
        ew.attributes("-topmost", True)
        ew.overrideredirect(True)
        ew.config(bg=theme["accent"])

        pw, ph = 400, 460
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        ew.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            ew._dx, ew._dy = e.x, e.y
        def do_drag(e):
            ew.geometry(f"+{ew.winfo_x() + e.x - ew._dx}+{ew.winfo_y() + e.y - ew._dy}")

        inner = tk.Frame(ew, bg=theme["bg"])
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🧩 EXPANSIONES DEL SATÉLITE", font=("Consolas", 9, "bold"), fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: ew.destroy())

        wallet_lbl = tk.Label(inner, text="", font=("Consolas", 8, "bold"), fg=theme["text"], bg=theme["input_bg"], bd=1, relief="solid", pady=4)
        wallet_lbl.pack(fill=tk.X, padx=10, pady=(0, 6))

        wrap = tk.Frame(inner, bg=theme["bg"])
        wrap.pack(fill=tk.BOTH, expand=True, padx=10, pady=2)
        sc = tk.Canvas(wrap, bg=theme["bg"], highlightthickness=0)
        sb = tk.Scrollbar(wrap, orient="vertical", command=sc.yview, width=14)
        list_f = tk.Frame(sc, bg=theme["bg"])
        list_f.bind("<Configure>", lambda e: sc.configure(scrollregion=sc.bbox("all")))
        sc.create_window((0, 0), window=list_f, anchor="nw", width=352)
        sc.configure(yscrollcommand=sb.set)

        def _on_wheel(e):
            if not ew.winfo_exists():
                return
            if getattr(e, "num", None) == 4:
                sc.yview_scroll(-3, "units")
            elif getattr(e, "num", None) == 5:
                sc.yview_scroll(3, "units")
            elif getattr(e, "delta", 0):
                sc.yview_scroll(int(-1 * (e.delta / 120)) * 3, "units")

        def _bind_wheel(_e=None):
            ew.bind_all("<MouseWheel>", _on_wheel)
            ew.bind_all("<Button-4>", _on_wheel)
            ew.bind_all("<Button-5>", _on_wheel)

        def _unbind_wheel(_e=None):
            try:
                ew.unbind_all("<MouseWheel>")
                ew.unbind_all("<Button-4>")
                ew.unbind_all("<Button-5>")
            except Exception:
                pass

        wrap.bind("<Enter>", _bind_wheel)
        wrap.bind("<Leave>", _unbind_wheel)
        ew.bind("<Destroy>", lambda e: e.widget is ew and _unbind_wheel())
        sc.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        def refresh_exp():
            for ch in list_f.winfo_children():
                ch.destroy()
            d = self._load_economy_data()
            sat = self._ensure_satellite_fleet(d)
            owned = sat.get("parts", [])
            coins = d.get("mart_coins", 0)
            enabled_parts = self._get_enabled_parts_for_version()
            r_stage = self._get_radio_stage()
            eff_ver = self._get_effective_version()
            is_leak_build = self._ver_tuple(eff_ver) < (1, 3, 0)
            owned_enabled = [p for p in owned if p in enabled_parts]
            if is_leak_build:
                tl.config(text=f"🧩 EXPANSIONES (🚧 EN CONSTRUCCIÓN v{eff_ver})")
                wallet_lbl.config(text=f"🪙 Mart-Coins: {coins}   |   🚧 Hangar: {len(owned_enabled)}/{len(enabled_parts)} disponibles")
            else:
                tl.config(text="🧩 EXPANSIONES DEL SATÉLITE")
                wallet_lbl.config(text=f"🪙 Mart-Coins: {coins}   |   🧩 Partes: {len(owned)}/{len(self._get_sat_parts_catalog())}")

            # Tarjeta especial de la Radio en las Leaks 1.2.7, 1.2.8 y 1.2.9
            if r_stage in ("broken", "mid_wave", "mid_leaks"):
                r_meta = {
                    "broken": (
                        "📻 Radio Destrozada (Hallazgo)",
                        "⚠️ ROTA",
                        "#ff7b72",
                        "Encontrada entre chatarra orbital. No enciende todavía — cables sueltos y antena partida.",
                        "📻 Inspeccionar Radio Rota",
                    ),
                    "mid_wave": (
                        "📻 Radio Medio Funcional (Gratis)",
                        "🎁 GRATIS",
                        "#ffd54f",
                        "Parcheada a medias: enciende gratis, pero por ahora solo reproduce una onda misteriosa.",
                        "📻 Escuchar Onda",
                    ),
                    "mid_leaks": (
                        "📻 Radio Medio Funcional (Gratis)",
                        "🎁 3 ESTACIONES",
                        "#58ff8a",
                        "Ya capta exactamente 3 frecuencias experimentales (RAM, Gravedad y Satélite fantasma).",
                        "📻 Abrir Radio (v1.2.9)",
                    ),
                }[r_stage]
                rcard = tk.Frame(list_f, bg="#141824", bd=1, relief="solid")
                rcard.pack(fill=tk.X, pady=3)
                rhf = tk.Frame(rcard, bg="#141824")
                rhf.pack(fill=tk.X, padx=8, pady=(6, 2))
                tk.Label(rhf, text=r_meta[0], font=("Consolas", 9, "bold"), fg=r_meta[2], bg="#141824").pack(side=tk.LEFT)
                tk.Label(rhf, text=r_meta[1], font=("Consolas", 7, "bold"), fg=r_meta[2], bg="#141824").pack(side=tk.RIGHT)
                tk.Label(rcard, text=r_meta[3], font=("Consolas", 7), fg=theme["text"], bg="#141824",
                         wraplength=336, justify=tk.LEFT, anchor="w").pack(fill=tk.X, padx=8, pady=(0, 6))
                tk.Button(rcard, text=r_meta[4], font=("Consolas", 7, "bold"), bg="#6e268c", fg="#ffffff",
                          bd=0, cursor="hand2", padx=8, pady=2,
                          command=lambda: [ew.destroy(), self.open_antenna_radio_window()]).pack(anchor="e", padx=8, pady=(0, 6))

            catalog_ordered = sorted(
                self._get_sat_parts_catalog(),
                key=lambda p: 0 if p["id"] in enabled_parts else 1
            )
            for part in catalog_ordered:
                pid = part["id"]
                is_available = pid in enabled_parts
                is_owned = is_available and (pid in owned)
                card = tk.Frame(list_f, bg=theme["input_bg"], bd=1, relief="solid")
                card.pack(fill=tk.X, pady=3)
                hf = tk.Frame(card, bg=theme["input_bg"])
                hf.pack(fill=tk.X, padx=8, pady=(6, 2))
                if not is_available:
                    tk.Label(hf, text="🔒 ??? (En construcción)", font=("Consolas", 9, "bold"),
                             fg=theme["border"], bg=theme["input_bg"]).pack(side=tk.LEFT)
                    tk.Label(hf, text="🚧 PRÓXIMAMENTE", font=("Consolas", 7, "bold"),
                             fg="#ffd54f", bg=theme["input_bg"]).pack(side=tk.RIGHT)
                    tk.Label(card, text="Módulo aún incompleto en el taller. Disponible en próximas actualizaciones rumbo a v1.3.0.",
                             font=("Consolas", 7), fg=theme["border"], bg=theme["input_bg"],
                             wraplength=336, justify=tk.LEFT, anchor="w").pack(fill=tk.X, padx=8, pady=(0, 6))
                    continue

                tk.Label(hf, text=part["name"], font=("Consolas", 9, "bold"),
                         fg="#88ff88" if is_owned else theme["accent"], bg=theme["input_bg"]).pack(side=tk.LEFT)
                if is_owned:
                    tk.Label(hf, text="✅ EQUIPADA", font=("Consolas", 7, "bold"), fg="#88ff88", bg=theme["input_bg"]).pack(side=tk.RIGHT)
                else:
                    can = coins >= part["cost"]
                    def buy_part(p=part):
                        d2 = self._load_economy_data()
                        s2 = self._ensure_satellite_fleet(d2)
                        if p["id"] in s2.get("parts", []):
                            return
                        if d2.get("mart_coins", 0) < p["cost"]:
                            self.show_speech_bubble(f"Necesitas {p['cost']} 🪙 para {p['name']}!", duration_ms=2500)
                            return
                        d2["mart_coins"] = d2.get("mart_coins", 0) - p["cost"]
                        s2.setdefault("parts", []).append(p["id"])
                        self._save_economy_data(d2)
                        self.do_hop(height=-8.0)
                        self.show_speech_bubble(f"🛰️ ¡{p['name']} instalada en tu satélite!", duration_ms=3000)
                        refresh_exp()
                    tk.Button(hf, text=f"🛒 {part['cost']} 🪙", font=("Consolas", 7, "bold"),
                              bg="#238636" if can else theme["border"], fg="#ffffff", bd=0, cursor="hand2",
                              padx=6, pady=2, command=buy_part).pack(side=tk.RIGHT)
                tk.Label(card, text=part["desc"], font=("Consolas", 7), fg=theme["text"], bg=theme["input_bg"],
                         wraplength=336, justify=tk.LEFT, anchor="w").pack(fill=tk.X, padx=8, pady=(0, 6))
                if is_owned:
                    if pid == "solar":
                        sol_row = tk.Frame(card, bg=theme["input_bg"])
                        sol_row.pack(fill=tk.X, padx=8, pady=(0, 6))
                        t_on = bool(sat.get("solar_turbo", False))
                        r_on = bool(sat.get("solar_red_panels", False))
                        tk.Button(
                            sol_row,
                            text=f"⚡ Avance Rápido: {'ON' if t_on else 'OFF'}",
                            font=("Consolas", 7, "bold"),
                            bg="#f0883e" if t_on else "#1f6feb",
                            fg="#000000" if t_on else "#ffffff",
                            bd=0, cursor="hand2", padx=7, pady=2,
                            command=lambda: [self.toggle_solar_turbo(), refresh_exp()]
                        ).pack(side=tk.LEFT, padx=(0, 4))
                        tk.Button(
                            sol_row,
                            text=f"🔴 Paneles Rojos: {'ON' if r_on else 'OFF'}",
                            font=("Consolas", 7, "bold"),
                            bg="#d93829" if r_on else theme["border"],
                            fg="#ffffff",
                            bd=0, cursor="hand2", padx=7, pady=2,
                            command=lambda: [self.toggle_solar_red_panels(), refresh_exp()]
                        ).pack(side=tk.LEFT)
                    elif pid in ("camera", "antenna", "magnet", "telescope", "collector", "analyzer"):
                        act_map = {
                            "camera": ("📷 Tomar Foto Directa", lambda: [ew.destroy(), self.open_camera_capture_dialog()]),
                            "antenna": ("📻 Abrir Radio Espacial", lambda: [ew.destroy(), self.open_antenna_radio_window()]),
                            "magnet": ("🧲 Escanear con Imán", lambda: [ew.destroy(), self.open_magnet_minigame()]),
                            "telescope": ("🔭 Abrir Telescopio", lambda: [ew.destroy(), self.open_telescope_window()]),
                            "collector": ("🦾 Bodega / 🚀 Cohete", lambda: [ew.destroy(), self.open_collector_cargo_dialog()]),
                            "analyzer": ("🔬 Ir al Álbum a Analizar", lambda: [ew.destroy(), self.open_photo_album_dialog()]),
                        }
                        lbl_b, fn_b = act_map[pid]
                        tk.Button(card, text=lbl_b, font=("Consolas", 7, "bold"), bg="#1f6feb", fg="#ffffff",
                                  bd=0, cursor="hand2", padx=8, pady=2, command=fn_b).pack(anchor="e", padx=8, pady=(0, 6))

        refresh_exp()
        tk.Button(inner, text="Cerrar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=10, pady=4, command=ew.destroy).pack(anchor="e", padx=10, pady=(4, 8))
        ew.bind("<Escape>", lambda e: ew.destroy())
        ew.focus_force()

    def open_telescope_window(self):
        """🔭 Telescopio Orbital: ventanita interactiva para observar el espacio y descubrir objetos (v1.3)."""
        if not self._sat_has_part("telescope"):
            self.show_speech_bubble("¡Necesitas comprar el 🔭 Telescopio Orbital en Expansiones!", duration_ms=3000)
            self.open_satellite_expansions()
            return
        if hasattr(self, 'telescope_win') and self.telescope_win and self.telescope_win.winfo_exists():
            self.telescope_win.lift()
            self.telescope_win.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        tw = tk.Toplevel(self.root)
        self.telescope_win = tw
        tw.title("Telescopio Orbital - Martes")
        tw.attributes("-topmost", True)
        tw.overrideredirect(True)
        tw.config(bg="#58a6ff")

        pw, ph = 350, 350
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        tw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            tw._dx, tw._dy = e.x, e.y
        def do_drag(e):
            tw.geometry(f"+{tw.winfo_x() + e.x - tw._dx}+{tw.winfo_y() + e.y - tw._dy}")

        inner = tk.Frame(tw, bg=theme["bg"])
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🔭 TELESCOPIO ORBITAL", font=("Consolas", 9, "bold"), fg="#58a6ff", bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: tw.destroy())

        info_lbl = tk.Label(inner, text="Arrastra la mira para explorar el espacio (clic en objetos brillantes)",
                            font=("Consolas", 7), fg=theme["text"], bg=theme["bg"])
        info_lbl.pack(padx=8)

        cv = tk.Canvas(inner, width=316, height=220, bg="#040714", highlightthickness=1, highlightbackground="#30363d", cursor="crosshair")
        cv.pack(padx=10, pady=6)

        rng = random.Random(42)
        bg_stars = [(rng.randint(10, 630), rng.randint(10, 430), rng.choice([2, 2, 3, 4]), rng.choice(["#ffffff", "#aaccff", "#ffe6aa"])) for _ in range(105)]

        # Sprites pixel art 12x12 para cada objeto del telescopio
        pixel_sprites = {
            "saturn_v": (
                [
                    "............",
                    "....OOOO....",
                    "...OYYYYO...",
                    "..OYYYYYYO..",
                    ".RRRRRRRRRR.",
                    "RROYYYYYYORR",
                    "RR.OYYYYO.RR",
                    "..RRRRRRRR..",
                    "...OYYYYO...",
                    "....OOOO....",
                    "............",
                    "............",
                ],
                {"O": "#b8860b", "Y": "#f2cc60", "R": "#ffd580"}
            ),
            "comet_x": (
                [
                    ".........CCC",
                    ".......CCWW.",
                    ".....CCWW...",
                    "....CWWB....",
                    "...CWWBB....",
                    "..OOOBB.....",
                    ".OIIIO......",
                    ".OIIIO......",
                    "..OOO.......",
                    "............",
                    "............",
                    "............",
                ],
                {"O": "#1f6feb", "I": "#79c0ff", "B": "#58a6ff", "W": "#ffffff", "C": "#a5d6ff"}
            ),
            "nebula_z": (
                [
                    "....PPPP....",
                    "..PPPMMMP...",
                    ".PPMWWWWMP..",
                    ".PMWWLLWWMP.",
                    "PPMWLLLLWMP.",
                    "PMMWLLLLWMMP",
                    ".PMWWLLWWMP.",
                    ".PPMWWWWMP..",
                    "..PPMMMMPP..",
                    "....PPPP....",
                    "............",
                    "............",
                ],
                {"P": "#8957e5", "M": "#ff7b72", "L": "#ffa198", "W": "#ffdce0"}
            ),
            "ufo_egg": (
                [
                    "............",
                    "....CCCC....",
                    "...CWWWWC...",
                    "...CCCCCC...",
                    "..GGGGGGGG..",
                    ".GYYGGGGYYG.",
                    "GGGGGGGGGGGG",
                    ".GGGGGGGGGG.",
                    "...Y....Y...",
                    "..Y......Y..",
                    "............",
                    "............",
                ],
                {"C": "#79c0ff", "W": "#ffffff", "G": "#56d364", "Y": "#f2cc60"}
            ),
            "mars_moon": (
                [
                    "...OOOOOO...",
                    "..OGGGGGGO..",
                    ".OGDDGGGOGO.",
                    ".OGDDGGGGGO.",
                    ".OGGGGGDDGO.",
                    ".OGGOGGDDGO.",
                    ".OGGGGGGGGO.",
                    "..OGGDDGGO..",
                    "...OOOOOO...",
                    "............",
                    "............",
                    "............",
                ],
                {"O": "#6e7681", "G": "#c9d1d9", "D": "#8b949e"}
            ),
        }

        targets = [
            {"id": "saturn_v", "name": "🪐 Planeta Anillado", "x": 140, "y": 110, "r": 20, "desc": "¡Anillos brillantes de hielo estelar!"},
            {"id": "comet_x", "name": "☄️ Cometa Helado", "x": 420, "y": 95, "r": 18, "desc": "¡Cola azul viajando a 60 km/s!"},
            {"id": "nebula_z", "name": "🌌 Nebulosa Rosada", "x": 270, "y": 290, "r": 22, "desc": "¡Cuna de estrellas recién nacidas!"},
            {"id": "ufo_egg", "name": "🛸 Nave Misteriosa", "x": 520, "y": 260, "r": 20, "desc": "¡Emitiendo saludos hacia Martes!"},
            {"id": "mars_moon", "name": "🌑 Luna Cráteres", "x": 95, "y": 330, "r": 18, "desc": "¡Cráteres antiguos en la oscuridad!"},
        ]
        state = {"ox": 0, "oy": 0, "zoom": 1.0, "drag_x": 0, "drag_y": 0, "moved": False}

        def draw_sky():
            cv.delete("all")
            z = state["zoom"]
            ox, oy = state["ox"], state["oy"]
            for sx, sy, sr, scol in bg_stars:
                vx, vy = int((sx - ox) * z), int((sy - oy) * z)
                if -5 <= vx <= 325 and -5 <= vy <= 225:
                    sz = max(2, int(sr * z))
                    cv.create_rectangle(vx, vy, vx + sz, vy + sz, fill=scol, outline="")
                    if sr >= 4:
                        cv.create_rectangle(vx - sz, vy + sz // 3, vx + sz * 2, vy + (sz * 2) // 3, fill=scol, outline="")
            px_sz = max(3, int(3 * z))
            for tg in targets:
                vx, vy = int((tg["x"] - ox) * z), int((tg["y"] - oy) * z)
                if -48 <= vx <= 364 and -48 <= vy <= 268:
                    rows, pal = pixel_sprites[tg["id"]]
                    half = (len(rows) * px_sz) // 2
                    x0, y0 = vx - half, vy - half
                    for ry, row in enumerate(rows):
                        for rx, ch in enumerate(row):
                            col = pal.get(ch)
                            if col:
                                cv.create_rectangle(
                                    x0 + rx * px_sz, y0 + ry * px_sz,
                                    x0 + (rx + 1) * px_sz, y0 + (ry + 1) * px_sz,
                                    fill=col, outline=""
                                )
            # Marco y mirilla pixel art del telescopio
            for bx, by, bw, bh in [
                (8, 8, 28, 3), (8, 8, 3, 28),
                (280, 8, 28, 3), (305, 8, 3, 28),
                (8, 209, 28, 3), (8, 184, 3, 28),
                (280, 209, 28, 3), (305, 184, 3, 28),
            ]:
                cv.create_rectangle(bx, by, bx + bw, by + bh, fill="#58a6ff", outline="")
            for cx, cy, cw_r, ch_r in [(156, 94, 4, 10), (156, 116, 4, 10), (142, 108, 10, 4), (164, 108, 10, 4)]:
                cv.create_rectangle(cx, cy, cx + cw_r, cy + ch_r, fill="#58a6ff", outline="")

        def on_press(e):
            state["drag_x"], state["drag_y"] = e.x, e.y
            state["moved"] = False

        def on_drag(e):
            dx, dy = e.x - state["drag_x"], e.y - state["drag_y"]
            if abs(dx) > 2 or abs(dy) > 2:
                state["moved"] = True
            state["ox"] = max(0, min(340, state["ox"] - dx / state["zoom"]))
            state["oy"] = max(0, min(230, state["oy"] - dy / state["zoom"]))
            state["drag_x"], state["drag_y"] = e.x, e.y
            draw_sky()

        def on_release(e):
            if state["moved"]:
                return
            wx = e.x / state["zoom"] + state["ox"]
            wy = e.y / state["zoom"] + state["oy"]
            for tg in targets:
                if ((wx - tg["x"]) ** 2 + (wy - tg["y"]) ** 2) <= (tg["r"] + 12) ** 2:
                    d_t = self._load_economy_data()
                    s_t = self._ensure_satellite_fleet(d_t)
                    disc = s_t.setdefault("telescope_discoveries", [])
                    if tg["id"] not in disc:
                        disc.append(tg["id"])
                        d_t["mart_coins"] = d_t.get("mart_coins", 0) + 10
                        self._inc_stat("coins_earned", 10, d_t)
                        self._save_economy_data(d_t)
                        info_lbl.config(text=f"✨ ¡Nuevo hallazgo: {tg['name']}! (+10 🪙)", fg="#88ff88")
                    else:
                        info_lbl.config(text=f"{tg['name']}: {tg['desc']}", fg="#58a6ff")
                    return
            info_lbl.config(text="Solo espacio profundo por aquí... sigue explorando ✨", fg=theme["text"])

        cv.bind("<Button-1>", on_press)
        cv.bind("<B1-Motion>", on_drag)
        cv.bind("<ButtonRelease-1>", on_release)

        ctrl = tk.Frame(inner, bg=theme["bg"])
        ctrl.pack(fill=tk.X, padx=10, pady=(0, 8))
        def toggle_zoom():
            state["zoom"] = 1.6 if state["zoom"] == 1.0 else 1.0
            z_btn.config(text=f"🔍 Zoom: {state['zoom']:.1f}x")
            draw_sky()
        z_btn = tk.Button(ctrl, text="🔍 Zoom: 1.0x", font=("Consolas", 8, "bold"), bg="#1f6feb", fg="#ffffff",
                          bd=0, cursor="hand2", padx=8, pady=4, command=toggle_zoom)
        z_btn.pack(side=tk.LEFT)
        tk.Button(ctrl, text="Cerrar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=10, pady=4, command=tw.destroy).pack(side=tk.RIGHT)
        draw_sky()
        tw.bind("<Escape>", lambda e: tw.destroy())

    def open_magnet_minigame(self, on_complete=None, debug_bypass=False):
        """🧲 Minijuego Magnético: atrae solo las piezas valiosas remarcadas con contorno brillante (v1.3)."""
        d_chk = self._load_economy_data()
        has_mag = self._sat_has_part("magnet", d_chk) or debug_bypass
        has_col = self._sat_has_part("collector", d_chk)
        if not has_mag:
            self.show_speech_bubble("¡Necesitas comprar el 🧲 Imán Polvo Estelar en Expansiones!", duration_ms=2800)
            self.open_satellite_expansions()
            return
        if hasattr(self, "magnet_win") and self.magnet_win and self.magnet_win.winfo_exists():
            self.magnet_win.lift()
            self.magnet_win.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        mw = tk.Toplevel(self.root)
        self.magnet_win = mw
        mw.title("Imán de Polvo Estelar - Martes")
        mw.attributes("-topmost", True)
        mw.overrideredirect(True)
        mw.config(bg="#58ff8a")

        pw, ph = 370, 395
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        mw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            mw._dx, mw._dy = e.x, e.y
        def do_drag(e):
            mw.geometry(f"+{mw.winfo_x() + e.x - mw._dx}+{mw.winfo_y() + e.y - mw._dy}")

        inner = tk.Frame(mw, bg=theme["bg"])
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🧲 ESCÁNER MAGNÉTICO ESPACIAL", font=("Consolas", 9, "bold"), fg="#58ff8a", bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: mw.destroy())

        mode_hint = (
            "Combo 🧲+🦾 activo: las piezas atraídas pasan listas para recoger!"
            if has_col else
            "Solo 🧲 Imán: atrae piezas con contorno para ganar monedas directas."
        )
        tk.Label(inner, text=mode_hint, font=("Consolas", 7), fg="#ffd580" if has_col else theme["text"],
                 bg=theme["bg"], wraplength=340).pack(anchor="w", padx=10, pady=(0, 3))

        hud_lbl = tk.Label(inner, text="", font=("Consolas", 8, "bold"), fg="#88ff88",
                           bg=theme["input_bg"], bd=1, relief="solid", pady=3)
        hud_lbl.pack(fill=tk.X, padx=10, pady=(0, 4))

        cw_px, ch_px = 342, 240
        cv = tk.Canvas(inner, width=cw_px, height=ch_px, bg="#060916", highlightthickness=1,
                       highlightbackground="#58ff8a", cursor="crosshair")
        cv.pack(padx=10, pady=2)

        status_lbl = tk.Label(inner, text="Haz clic en las piezas REMARCADAS con contorno brillante.",
                              font=("Consolas", 7), fg=theme["text"], bg=theme["bg"])
        status_lbl.pack(pady=(3, 4))

        good_pool = [
            {"name": "☄️ Meteorito Dorado", "coins": 16, "shape": "rock", "col": "#ffae42"},
            {"name": "💎 Cristal Estelar", "coins": 22, "shape": "gem", "col": "#58d5ff"},
            {"name": "🛸 Pieza Alienígena", "coins": 26, "shape": "chip", "col": "#a8ff60"},
            {"name": "🔩 Placa Solar Pura", "coins": 18, "shape": "plate", "col": "#ffd54f"},
            {"name": "🌑 Roca Lunar Rara", "coins": 20, "shape": "rock", "col": "#d0e8ff"},
        ]
        junk_pool = [
            {"name": "Chatarra Oxidada", "shape": "rock", "col": "#5a5e6b"},
            {"name": "Tuerca Rota", "shape": "plate", "col": "#685c54"},
            {"name": "Polvo Inerte", "shape": "gem", "col": "#4f5666"},
            {"name": "Cable Quemado", "shape": "chip", "col": "#5c5358"},
        ]

        target_good = 4
        items = []
        used_pos = []

        def _pick_pos():
            for _ in range(40):
                rx = random.randint(36, cw_px - 36)
                ry = random.randint(28, ch_px - 76)
                if all(abs(rx - ux) > 42 or abs(ry - uy) > 34 for ux, uy in used_pos):
                    used_pos.append((rx, ry))
                    return float(rx), float(ry)
            return float(random.randint(36, cw_px - 36)), float(random.randint(28, ch_px - 76))

        for g in random.sample(good_pool, target_good):
            ix, iy = _pick_pos()
            items.append({
                "x": ix, "y": iy,
                "vx": random.choice([-1, 1]) * random.uniform(0.55, 1.15),
                "vy": random.choice([-1, 1]) * random.uniform(0.35, 0.85),
                "good": True, "meta": dict(g), "state": "float", "flash": 0,
            })
        for _ in range(5):
            jk = random.choice(junk_pool)
            ix, iy = _pick_pos()
            items.append({
                "x": ix, "y": iy,
                "vx": random.choice([-1, 1]) * random.uniform(0.5, 1.1),
                "vy": random.choice([-1, 1]) * random.uniform(0.35, 0.85),
                "good": False, "meta": dict(jk), "state": "float", "flash": 0,
            })

        stars = [(random.randint(4, cw_px - 4), random.randint(4, ch_px - 4), random.choice(["#2a3558", "#4d5e8a", "#7f94c4"])) for _ in range(36)]
        st = {
            "time_left": 18.0,
            "caught": [],
            "tick": 0,
            "beam": None,
            "finished": False,
        }
        sat_x, sat_y = cw_px // 2, ch_px - 22

        def _draw_pixel_obj(x, y, shape, col, outline_col=None):
            ix, iy = int(x), int(y)
            if outline_col:
                cv.create_rectangle(ix - 13, iy - 11, ix + 13, iy + 11, outline=outline_col, width=2)
                # Esquinas pixel art tipo mira magnética
                cv.create_rectangle(ix - 15, iy - 13, ix - 11, iy - 9, fill=outline_col, outline="")
                cv.create_rectangle(ix + 11, iy - 13, ix + 15, iy - 9, fill=outline_col, outline="")
                cv.create_rectangle(ix - 15, iy + 9, ix - 11, iy + 13, fill=outline_col, outline="")
                cv.create_rectangle(ix + 11, iy + 9, ix + 15, iy + 13, fill=outline_col, outline="")
            if shape == "gem":
                cv.create_rectangle(ix - 3, iy - 8, ix + 3, iy + 8, fill=col, outline="")
                cv.create_rectangle(ix - 7, iy - 4, ix + 7, iy + 4, fill=col, outline="")
                cv.create_rectangle(ix - 3, iy - 4, ix + 1, iy, fill="#ffffff", outline="")
            elif shape == "chip":
                cv.create_rectangle(ix - 8, iy - 6, ix + 8, iy + 6, fill="#1a2233", outline=col, width=2)
                cv.create_rectangle(ix - 4, iy - 2, ix + 4, iy + 2, fill=col, outline="")
                for dx in (-6, 0, 6):
                    cv.create_rectangle(ix + dx - 1, iy - 9, ix + dx + 1, iy - 6, fill="#ffd54f", outline="")
                    cv.create_rectangle(ix + dx - 1, iy + 6, ix + dx + 1, iy + 9, fill="#ffd54f", outline="")
            elif shape == "plate":
                cv.create_rectangle(ix - 9, iy - 5, ix + 9, iy + 5, fill=col, outline="#182030", width=1)
                cv.create_line(ix - 9, iy, ix + 9, iy, fill="#182030")
                cv.create_line(ix, iy - 5, ix, iy + 5, fill="#182030")
            else:
                cv.create_rectangle(ix - 8, iy - 5, ix + 8, iy + 5, fill=col, outline="")
                cv.create_rectangle(ix - 5, iy - 8, ix + 5, iy + 8, fill=col, outline="")
                cv.create_rectangle(ix - 4, iy - 4, ix - 1, iy - 1, fill="#fff3d6", outline="")

        def finish_minigame():
            if st["finished"]:
                return
            st["finished"] = True
            caught = st["caught"]
            d_f = self._load_economy_data()
            s_f = self._ensure_satellite_fleet(d_f)
            has_col_now = self._sat_has_part("collector", d_f)
            if not caught:
                self.show_speech_bubble("🧲 No se atrajo ninguna pieza remarcada. ¡Intenta otra vez!", duration_ms=2600)
                if mw.winfo_exists():
                    mw.destroy()
                return
            if has_col_now:
                total_val = sum(it["coins"] for it in caught)
                batch_name = f"🧲 {len(caught)} pieza(s) magnéticas ({caught[0]['name']}...)" if len(caught) > 1 else caught[0]["name"]
                s_f["pending_debris"] = {
                    "name": batch_name,
                    "coins": total_val,
                    "items": [{"name": it["name"], "coins": it["coins"]} for it in caught],
                    "magnet_boosted": True,
                }
                self._save_economy_data(d_f)
                self.do_hop(height=-9.0)
                self.show_speech_bubble(
                    f"🧲✨ ¡{len(caught)} pieza(s) atraídas (~{total_val} 🪙)! ¡Listas para recolectar en bodega!",
                    duration_ms=3400
                )
                if mw.winfo_exists():
                    mw.destroy()
                if callable(on_complete):
                    on_complete()
                else:
                    self.open_collector_cargo_dialog()
            else:
                small_coins = len(caught) * 3
                d_f["mart_coins"] = d_f.get("mart_coins", 0) + small_coins
                self._inc_stat("coins_earned", small_coins, d_f)
                self._save_economy_data(d_f)
                self.do_hop(height=-7.0)
                self.show_speech_bubble(
                    f"🧲 ¡Atrajiste {len(caught)} pieza(s)! +{small_coins} 🪙 (Sin 🦾 Recolector solo da monedas directas)",
                    duration_ms=3600
                )
                if mw.winfo_exists():
                    mw.destroy()
                if callable(on_complete):
                    on_complete()

        def on_canvas_click(e):
            if st["finished"]:
                return
            cx, cy = e.x, e.y
            hit = None
            best_d = 9999.0
            for it in items:
                if it["state"] != "float":
                    continue
                dist = ((it["x"] - cx) ** 2 + (it["y"] - cy) ** 2) ** 0.5
                if dist <= 22 and dist < best_d:
                    best_d = dist
                    hit = it
            if not hit:
                st["beam"] = {"x": cx, "y": cy, "col": "#38bdf8", "ttl": 5}
                return
            if hit["good"]:
                hit["state"] = "pulling"
                st["beam"] = {"x": hit["x"], "y": hit["y"], "col": "#58ff8a", "ttl": 9}
                status_lbl.config(text=f"🧲 ¡Atrayendo {hit['meta']['name']}!", fg="#58ff8a")
            else:
                hit["flash"] = 10
                hit["vx"] = -hit["vx"] * 1.4
                hit["vy"] = -abs(hit["vy"]) - 0.6
                st["time_left"] = max(0.0, st["time_left"] - 2.0)
                st["beam"] = {"x": hit["x"], "y": hit["y"], "col": "#ff5555", "ttl": 8}
                status_lbl.config(text="⚠️ ¡Chatarra sin contorno! -2s. Atrae solo las remarcadas.", fg="#ff7b72")

        cv.bind("<Button-1>", on_canvas_click)

        def step_loop():
            if not mw.winfo_exists() or st["finished"]:
                return
            st["tick"] += 1
            st["time_left"] = max(0.0, st["time_left"] - 0.05)

            for it in items:
                if it["state"] == "done":
                    continue
                if it["flash"] > 0:
                    it["flash"] -= 1
                if it["state"] == "float":
                    it["x"] += it["vx"]
                    it["y"] += it["vy"]
                    if it["x"] < 20 or it["x"] > cw_px - 20:
                        it["vx"] = -it["vx"]
                        it["x"] = max(20, min(cw_px - 20, it["x"]))
                    if it["y"] < 20 or it["y"] > ch_px - 62:
                        it["vy"] = -it["vy"]
                        it["y"] = max(20, min(ch_px - 62, it["y"]))
                elif it["state"] == "pulling":
                    dx = sat_x - it["x"]
                    dy = (sat_y - 10) - it["y"]
                    dist = max(1.0, (dx * dx + dy * dy) ** 0.5)
                    if dist < 14:
                        it["state"] = "done"
                        st["caught"].append(it["meta"])
                    else:
                        it["x"] += (dx / dist) * 9.5
                        it["y"] += (dy / dist) * 9.5

            cv.delete("all")
            for sx_p, sy_p, scol in stars:
                cv.create_rectangle(sx_p, sy_p, sx_p + 2, sy_p + 2, fill=scol, outline="")

            # Pulso de campo magnético desde el emisor
            pulse_r = 14 + (st["tick"] % 16) * 2
            cv.create_oval(sat_x - pulse_r, sat_y - pulse_r, sat_x + pulse_r, sat_y + pulse_r,
                           outline="#1f4d3a", width=1)

            # Rayo magnético activo
            if st["beam"] and st["beam"]["ttl"] > 0:
                b = st["beam"]
                cv.create_line(sat_x, sat_y - 10, b["x"], b["y"], fill=b["col"], width=3, dash=(4, 2))
                b["ttl"] -= 1

            # Objetos flotantes
            pulse_outline = "#58ff8a" if (st["tick"] // 5) % 2 == 0 else "#ffd54f"
            for it in items:
                if it["state"] == "done":
                    continue
                if it["state"] == "pulling":
                    cv.create_line(sat_x, sat_y - 10, it["x"], it["y"], fill="#58ff8a", width=2)
                out_c = pulse_outline if it["good"] else ("#ff5555" if it["flash"] > 0 else None)
                _draw_pixel_obj(it["x"], it["y"], it["meta"]["shape"], it["meta"]["col"], outline_col=out_c)

            # Imán pixel art en el fondo centro
            cv.create_rectangle(sat_x - 16, sat_y - 8, sat_x + 16, sat_y + 10, fill="#1f2937", outline="#58ff8a", width=2)
            cv.create_rectangle(sat_x - 12, sat_y - 12, sat_x - 6, sat_y - 4, fill="#e53935", outline="")
            cv.create_rectangle(sat_x + 6, sat_y - 12, sat_x + 12, sat_y - 4, fill="#38bdf8", outline="")
            cv.create_text(sat_x, sat_y + 2, text="🧲", font=("Consolas", 9), fill="#ffffff")

            hud_lbl.config(text=f"🎯 Piezas: {len(st['caught'])}/{target_good}   |   ⏱️ {st['time_left']:.1f}s")

            if len(st["caught"]) >= target_good or st["time_left"] <= 0.0:
                mw.after(180, finish_minigame)
                return
            mw.after(50, step_loop)

        tk.Button(inner, text="Cerrar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=10, pady=3, command=mw.destroy).pack(anchor="e", padx=10, pady=(0, 6))
        mw.bind("<Escape>", lambda e: mw.destroy())
        mw.focus_force()
        step_loop()

    def open_collector_cargo_dialog(self):
        """🦾 Recolector + 🚀 Cohete de Recuperación: sinergia completa con 🧲 Imán (v1.3)."""
        if not self._sat_has_part("collector"):
            self.show_speech_bubble("¡Necesitas comprar el 🦾 Recolector + 🚀 Cohete en Expansiones!", duration_ms=3000)
            self.open_satellite_expansions()
            return
        if hasattr(self, 'collector_win') and self.collector_win and self.collector_win.winfo_exists():
            self.collector_win.lift()
            self.collector_win.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        cw = tk.Toplevel(self.root)
        self.collector_win = cw
        cw.title("Recolector Espacial - Martes")
        cw.attributes("-topmost", True)
        cw.overrideredirect(True)
        cw.config(bg="#f0883e")

        pw, ph = 370, 390
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        cw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            cw._dx, cw._dy = e.x, e.y
        def do_drag(e):
            cw.geometry(f"+{cw.winfo_x() + e.x - cw._dx}+{cw.winfo_y() + e.y - cw._dy}")

        inner = tk.Frame(cw, bg=theme["bg"])
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🦾 RECOLECTOR & 🚀 COHETE", font=("Consolas", 9, "bold"), fg="#f0883e", bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: cw.destroy())

        body_f = tk.Frame(inner, bg=theme["bg"])
        body_f.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)
        busy_state = {"active": False}

        def refresh_cargo():
            if not cw.winfo_exists():
                return
            for ch in body_f.winfo_children():
                ch.destroy()
            d = self._load_economy_data()
            sat = self._ensure_satellite_fleet(d)
            has_mag = self._sat_has_part("magnet", d)
            pending = sat.get("pending_debris")
            cargo = sat.get("cargo", [])

            syn_txt = (
                "🧲+🦾 COMBO IMÁN ACTIVO: atracción rápida y recompensa completa."
                if has_mag else
                "⚠️ Sin 🧲 Imán: escanear/recoger tarda más y da menos recompensa."
            )
            tk.Label(body_f, text=syn_txt, font=("Consolas", 7, "bold"),
                     fg="#58ff8a" if has_mag else "#ffd580", bg=theme["input_bg"],
                     bd=1, relief="solid", pady=3, wraplength=332).pack(fill=tk.X, pady=(0, 6))

            det_box = tk.LabelFrame(body_f, text=" 📡 RADAR DE FRAGMENTOS ", font=("Consolas", 8, "bold"),
                                    fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
            det_box.pack(fill=tk.X, pady=(0, 8))
            prog_lbl = tk.Label(det_box, text="", font=("Consolas", 7, "bold"), fg="#ffd580", bg=theme["input_bg"])

            if pending:
                is_boosted = bool(pending.get("magnet_boosted", False))
                tag_txt = "🧲 Atraído con Imán (recolección rápida)" if is_boosted else "⏳ Sin Imán (brazo lento, valor reducido)"
                tk.Label(det_box, text=f"Listo cerca: {pending['name']} (~{pending['coins']} 🪙)",
                         font=("Consolas", 8, "bold"), fg="#88ff88" if is_boosted else "#ffd580",
                         bg=theme["input_bg"], wraplength=324).pack(padx=8, pady=(6, 1))
                tk.Label(det_box, text=tag_txt, font=("Consolas", 7), fg=theme["border"],
                         bg=theme["input_bg"]).pack(padx=8, pady=(0, 4))

                def commit_collect():
                    d2 = self._load_economy_data()
                    s2 = self._ensure_satellite_fleet(d2)
                    pend2 = s2.get("pending_debris")
                    if pend2:
                        if isinstance(pend2.get("items"), list) and pend2["items"]:
                            for sub_it in pend2["items"]:
                                s2.setdefault("cargo", []).append(sub_it)
                        else:
                            s2.setdefault("cargo", []).append({"name": pend2["name"], "coins": pend2.get("coins", 10)})
                        s2["pending_debris"] = None
                        self._save_economy_data(d2)
                        self.show_speech_bubble(f"🦾 ¡Satélite guardó {pend2['name']} en la bodega!", duration_ms=2800)
                    busy_state["active"] = False
                    refresh_cargo()

                def do_collect_debris():
                    if busy_state["active"]:
                        return
                    if is_boosted:
                        commit_collect()
                    else:
                        busy_state["active"] = True
                        collect_btn.config(state=tk.DISABLED, text="⏳ Recogiendo sin Imán...")
                        prog_lbl.pack(padx=8, pady=(0, 4))
                        steps_total = 20  # 20 * 200ms = 4.0s
                        def tick_slow(k=0):
                            if not cw.winfo_exists():
                                return
                            bar = "█" * k + "░" * (steps_total - k)
                            prog_lbl.config(text=f"🦾 Brazo lento [{bar}] {int(k * 100 / steps_total)}%")
                            if k >= steps_total:
                                commit_collect()
                            else:
                                cw.after(200, lambda: tick_slow(k + 1))
                        tick_slow(0)

                collect_btn = tk.Button(det_box, text="🦾 Indicar al Satélite: ¡Recoger!", font=("Consolas", 8, "bold"),
                                        bg="#238636", fg="#ffffff", bd=0, cursor="hand2", pady=4,
                                        command=do_collect_debris)
                collect_btn.pack(fill=tk.X, padx=8, pady=(0, 6))
            else:
                tk.Label(det_box, text="Sin fragmentos listos para recoger ahora mismo.",
                         font=("Consolas", 8), fg=theme["border"], bg=theme["input_bg"]).pack(padx=8, pady=(6, 4))

                if has_mag:
                    def launch_mag_scan():
                        if busy_state["active"]:
                            return
                        self.open_magnet_minigame(on_complete=refresh_cargo)
                    tk.Button(det_box, text="🧲 Escanear Alrededores (Minijuego Imán)", font=("Consolas", 8, "bold"),
                              bg="#238636", fg="#ffffff", bd=0, cursor="hand2", pady=5,
                              command=launch_mag_scan).pack(fill=tk.X, padx=8, pady=(0, 6))
                else:
                    def do_slow_scan():
                        if busy_state["active"]:
                            return
                        busy_state["active"] = True
                        scan_btn.config(state=tk.DISABLED, text="⏳ Escaneando sin Imán...")
                        prog_lbl.pack(padx=8, pady=(0, 4))
                        steps_total = 18  # 18 * 190ms = ~3.4s
                        def tick_scan(k=0):
                            if not cw.winfo_exists():
                                return
                            bar = "█" * k + "░" * (steps_total - k)
                            prog_lbl.config(text=f"📡 Radar lento [{bar}] {int(k * 100 / steps_total)}%")
                            if k >= steps_total:
                                d2 = self._load_economy_data()
                                s2 = self._ensure_satellite_fleet(d2)
                                pool_low = [
                                    {"name": "☄️ Fragmento Pequeño", "coins": 7, "magnet_boosted": False},
                                    {"name": "💎 Astilla de Cristal", "coins": 10, "magnet_boosted": False},
                                    {"name": "🔩 Resto Metálico", "coins": 8, "magnet_boosted": False},
                                    {"name": "🌑 Polvo Lunar", "coins": 9, "magnet_boosted": False},
                                ]
                                s2["pending_debris"] = random.choice(pool_low)
                                self._save_economy_data(d2)
                                busy_state["active"] = False
                                refresh_cargo()
                            else:
                                cw.after(190, lambda: tick_scan(k + 1))
                        tick_scan(0)

                    scan_btn = tk.Button(det_box, text="🔍 Escanear Alrededores (Lento, sin Imán)", font=("Consolas", 8, "bold"),
                                         bg="#1f6feb", fg="#ffffff", bd=0, cursor="hand2", pady=4,
                                         command=do_slow_scan)
                    scan_btn.pack(fill=tk.X, padx=8, pady=(0, 6))

            bag_box = tk.LabelFrame(body_f, text=f" 📦 BODEGA DEL SATÉLITE ({len(cargo)} pedazos) ",
                                    font=("Consolas", 8, "bold"), fg="#f0883e", bg=theme["input_bg"], bd=1, relief="solid")
            bag_box.pack(fill=tk.BOTH, expand=True)
            if not cargo:
                tk.Label(bag_box, text="La bodega está vacía.\nRecoge fragmentos y envía un cohete para recuperarlos.",
                         font=("Consolas", 7), fg=theme["border"], bg=theme["input_bg"], justify=tk.CENTER).pack(pady=16)
            else:
                total_c = sum(it.get("coins", 10) for it in cargo)
                preview = ", ".join(it["name"] for it in cargo[:4]) + ("..." if len(cargo) > 4 else "")
                tk.Label(bag_box, text=preview, font=("Consolas", 7), fg=theme["text"], bg=theme["input_bg"],
                         wraplength=316, justify=tk.CENTER).pack(padx=8, pady=(8, 4))
                tk.Label(bag_box, text=f"Valor estimado: +{total_c} 🪙 Mart-Coins",
                         font=("Consolas", 8, "bold"), fg="#ffd580", bg=theme["input_bg"]).pack(pady=(0, 6))
                def launch_recovery_rocket():
                    d2 = self._load_economy_data()
                    s2 = self._ensure_satellite_fleet(d2)
                    c2 = s2.get("cargo", [])
                    if not c2:
                        return
                    gain = sum(it.get("coins", 10) for it in c2)
                    cnt = len(c2)
                    s2["cargo"] = []
                    d2["mart_coins"] = d2.get("mart_coins", 0) + gain
                    self._inc_stat("coins_earned", gain, d2)
                    self._save_economy_data(d2)
                    cw.destroy()
                    self.do_hop(height=-12.0)
                    act_s = self._get_active_satellite(d2)
                    sat_n = act_s["name"] if act_s else "Satélite"
                    self._animate_satellite_rename(
                        sat_n,
                        go_msg=f"🚀 ¡Cohete en camino a recoger {cnt} pedazo(s) de {sat_n}!",
                        dock_msg=f"🦾 Acoplado... ¡cargando {cnt} fragmento(s) espaciales!",
                        done_msg=f"🚀✨ ¡Cohete regresó con {cnt} pedazo(s)! +{gain} 🪙 Mart-Coins!",
                    )
                tk.Button(bag_box, text="🚀 Enviar Cohete de Recuperación", font=("Consolas", 8, "bold"),
                          bg="#f0883e", fg="#000000", bd=0, cursor="hand2", pady=6,
                          command=launch_recovery_rocket).pack(fill=tk.X, padx=8, pady=(0, 8))

        refresh_cargo()
        tk.Button(inner, text="Cerrar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=10, pady=4, command=cw.destroy).pack(anchor="e", padx=10, pady=(0, 8))
        cw.bind("<Escape>", lambda e: cw.destroy())

    def _flip_photoimage_180(self, img, pixel_scale=1):
        """Voltea un tk.PhotoImage 180° en puro Tkinter (con paso rápido por escala pixel art) para SETGRAVITY."""
        if not img:
            return None
        try:
            src = img.subsample(pixel_scale, pixel_scale) if pixel_scale > 1 else img
            w, h = src.width(), src.height()
            out = tk.PhotoImage(width=w, height=h)
            for y in range(h):
                ny = h - 1 - y
                for x in range(w):
                    nx = w - 1 - x
                    if src.transparency_get(nx, y):
                        continue
                    px = src.get(nx, y)
                    if isinstance(px, tuple) and len(px) >= 3:
                        col = f"#{int(px[0]):02x}{int(px[1]):02x}{int(px[2]):02x}"
                    elif isinstance(px, str):
                        parts = px.split()
                        if len(parts) < 3:
                            continue
                        col = f"#{int(parts[0]):02x}{int(parts[1]):02x}{int(parts[2]):02x}"
                    else:
                        continue
                    out.put(col, (x, ny))
            return out.zoom(pixel_scale, pixel_scale) if pixel_scale > 1 else out
        except Exception:
            return img

    @staticmethod
    def _upside_down_text(text):
        """Convierte texto a caracteres invertidos boca abajo para el efecto SETGRAVITY."""
        tbl = str.maketrans(
            "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,!?()[]{}",
            "ɐqɔpǝɟƃɥᴉɾʞlɯuodbɹsʇuʌʍxʎz∀qƆpƎℲפHIſʞ˥WNOԀQɹS┴∩ΛMX⅄Z0ƖᄅƐㄣϛ9ㄥ86˙'¡¿)(][}{"
        )
        return str(text).translate(tbl)[::-1]

    def play_ramart_animation(self):
        """💾 Código secreto RAMART: despliega una pantallita extendible con un chip de RAM y Martes lo mira 3s."""
        if self.is_sleeping:
            self.wake_up()
        if hasattr(self, "ramart_win") and self.ramart_win and self.ramart_win.winfo_exists():
            try:
                self.ramart_win.destroy()
            except Exception:
                pass

        theme = PALETTE_THEMES[self.current_palette]
        target_w, target_h = 152, 118
        place_right = (self.pos_x + self.win_w + target_w + 16) < self.screen_w
        stare_dir = "right" if place_right else "left"
        self._ram_stare_dir = stare_dir
        self._ram_stare_until = time.time() + 3.65

        rw = tk.Toplevel(self.root)
        self.ramart_win = rw
        rw.title("RAMART Chip")
        rw.attributes("-topmost", True)
        rw.overrideredirect(True)
        rw.config(bg="#58ff8a")

        base_y = max(12, min(int(self.pos_y + 12), self.screen_h - target_h - 45))
        anchor_x = int(self.pos_x + self.win_w + 6) if place_right else int(self.pos_x - 6)

        inner = tk.Frame(rw, bg="#08131a")
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        tk.Label(inner, text="💾 MART-RAM 64K", font=("Consolas", 7, "bold"), fg="#58ff8a", bg="#08131a").pack(pady=(4, 2))

        cv = tk.Canvas(inner, width=136, height=74, bg="#050b12", highlightthickness=1, highlightbackground="#2a6f97")
        cv.pack(padx=4, pady=2)
        foot_lbl = tk.Label(inner, text="...", font=("Consolas", 7), fg="#88d4ff", bg="#08131a")
        foot_lbl.pack(pady=(0, 3))

        # Dibujo pixel art del pequeño chip de RAM
        def draw_ram_chip(led_on=True):
            if not cv.winfo_exists():
                return
            cv.delete("all")
            for gx in range(0, 136, 12):
                cv.create_line(gx, 0, gx, 74, fill="#0c1b29")
            for gy in range(0, 74, 12):
                cv.create_line(0, gy, 136, gy, fill="#0c1b29")
            cv.create_rectangle(24, 18, 112, 54, fill="#1b5e3a", outline="#58ff8a", width=2)
            cv.create_rectangle(24, 32, 28, 40, fill="#050b12", outline="")
            cv.create_rectangle(108, 32, 112, 40, fill="#050b12", outline="")
            for cx0 in (34, 58, 82):
                cv.create_rectangle(cx0, 24, cx0 + 18, 44, fill="#12161f", outline="#384459", width=1)
                cv.create_rectangle(cx0 + 3, 27, cx0 + 7, 30, fill="#38bdf8", outline="")
            for px_i in range(30, 106, 6):
                if px_i == 66:
                    continue
                cv.create_rectangle(px_i, 52, px_i + 4, 60, fill="#ffd54f", outline="#b8860b")
            cv.create_rectangle(102, 21, 106, 25, fill="#58ff8a" if led_on else "#194d33", outline="")

        draw_ram_chip(True)

        def set_ext_geom(cur_w):
            cw_i = max(12, int(cur_w))
            x_pos = anchor_x if place_right else max(6, anchor_x - cw_i)
            rw.geometry(f"{cw_i}x{target_h}+{x_pos}+{base_y}")

        def anim_open(step=1):
            if not rw.winfo_exists():
                return
            frac = step / 8.0
            set_ext_geom(12 + (target_w - 12) * frac)
            if step < 8:
                rw.after(32, lambda: anim_open(step + 1))
            else:
                set_ext_geom(target_w)
                stare_blink(0)

        def stare_blink(tick=0):
            if not rw.winfo_exists():
                return
            draw_ram_chip(led_on=(tick % 2 == 0))
            dots = "." * ((tick % 3) + 1)
            foot_lbl.config(text=f"👀 {dots}")
            if tick < 10:
                rw.after(300, lambda: stare_blink(tick + 1))
            else:
                anim_close(8)

        def anim_close(step=8):
            if not rw.winfo_exists():
                return
            frac = step / 8.0
            set_ext_geom(12 + (target_w - 12) * frac)
            if step > 1:
                rw.after(28, lambda: anim_close(step - 1))
            else:
                self._ram_stare_until = 0
                try:
                    rw.destroy()
                except Exception:
                    pass

        set_ext_geom(12)
        anim_open(1)

    def open_extremeleak7_blueprint(self):
        """📐 Código secreto EXTREMELEAK7: Plano azul pixel art (Blueprint al 7% — NO MOSTRAR A MARTES)."""
        if hasattr(self, "leak7_win") and self.leak7_win and self.leak7_win.winfo_exists():
            self.leak7_win.lift()
            self.leak7_win.focus_force()
            return

        bw = tk.Toplevel(self.root)
        self.leak7_win = bw
        bw.title("BLUEPRINT CLASIFICADO - 7%")
        bw.attributes("-topmost", True)
        bw.overrideredirect(True)
        bw.config(bg="#58d5ff")

        pw, ph = 390, 365
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        bw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            bw._dx, bw._dy = e.x, e.y
        def do_drag(e):
            bw.geometry(f"+{bw.winfo_x() + e.x - bw._dx}+{bw.winfo_y() + e.y - bw._dy}")

        inner = tk.Frame(bw, bg="#0a2540")
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg="#0a2540")
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="📐 BLUEPRINT CLASIFICADO — PROYECTO ???", font=("Consolas", 9, "bold"),
                      fg="#d0f4ff", bg="#0a2540")
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg="#58d5ff", bg="#0a2540", cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: bw.destroy())

        cv = tk.Canvas(inner, width=362, height=250, bg="#0b2d52", highlightthickness=1, highlightbackground="#58d5ff")
        cv.pack(padx=10, pady=4)

        for gx in range(0, 362, 16):
            cv.create_line(gx, 0, gx, 250, fill="#123d6b")
        for gy in range(0, 250, 16):
            cv.create_line(0, gy, 362, gy, fill="#123d6b")
        cv.create_rectangle(6, 6, 356, 244, outline="#58d5ff", width=1, dash=(6, 3))

        def px_box(x0, y0, x1, y1, fill="", outline="#d0f4ff", width=2):
            cv.create_rectangle(x0, y0, x1, y1, fill=fill, outline=outline, width=width)

        px_box(84, 152, 232, 188, fill="#0e3b68", outline="#d0f4ff", width=2)
        px_box(104, 122, 212, 152, fill="#104478", outline="#d0f4ff", width=2)
        px_box(126, 102, 190, 122, fill="#124e8a", outline="#d0f4ff", width=2)
        px_box(142, 112, 174, 134, fill="#071b33", outline="#58d5ff", width=2)
        cv.create_text(158, 123, text="?", font=("Consolas", 11, "bold"), fill="#58d5ff")
        px_box(144, 158, 172, 188, fill="#071b33", outline="#58d5ff", width=2)
        cv.create_line(198, 102, 198, 74, fill="#d0f4ff", width=2)
        px_box(193, 68, 203, 76, fill="#58d5ff", outline="#d0f4ff", width=1)
        cv.create_line(98, 188, 86, 206, fill="#d0f4ff", width=2)
        cv.create_line(218, 188, 230, 206, fill="#d0f4ff", width=2)
        cv.create_line(76, 206, 96, 206, fill="#d0f4ff", width=2)
        cv.create_line(220, 206, 240, 206, fill="#d0f4ff", width=2)

        px_box(262, 68, 306, 98, fill="#104478", outline="#d0f4ff", width=2)
        px_box(272, 76, 282, 86, fill="#58d5ff", outline="#d0f4ff", width=1)
        px_box(288, 76, 298, 86, fill="#58d5ff", outline="#d0f4ff", width=1)
        cv.create_line(250, 82, 262, 82, fill="#d0f4ff", width=2)
        cv.create_line(306, 82, 318, 82, fill="#d0f4ff", width=2)
        cv.create_line(284, 56, 284, 68, fill="#58d5ff", width=2)

        cv.create_text(18, 22, text="EXPEDIENTE: #007-M", font=("Consolas", 7, "bold"), fill="#58d5ff", anchor="w")
        cv.create_text(346, 22, text="PROGRESO: 7%", font=("Consolas", 8, "bold"), fill="#ffd54f", anchor="e")
        cv.create_line(214, 130, 250, 130, fill="#58d5ff", dash=(2, 2))
        cv.create_text(254, 130, text="MODULO-X", font=("Consolas", 7), fill="#d0f4ff", anchor="w")
        cv.create_line(284, 98, 284, 114, fill="#58d5ff", dash=(2, 2))
        cv.create_text(284, 121, text="DRON v2.?", font=("Consolas", 7), fill="#d0f4ff")
        cv.create_text(181, 226, text="PROYECTO: [CLASIFICADO]  •  NO MOSTRAR A MARTES",
                       font=("Consolas", 7, "bold"), fill="#ff7b72")

        scan_line = cv.create_line(8, 10, 354, 10, fill="#58d5ff", width=1)
        sc_st = {"y": 10}
        def anim_scan():
            if not bw.winfo_exists() or not cv.winfo_exists():
                return
            sc_st["y"] = 10 if sc_st["y"] > 240 else sc_st["y"] + 4
            cv.coords(scan_line, 8, sc_st["y"], 354, sc_st["y"])
            bw.after(70, anim_scan)
        anim_scan()

        pbar = tk.Label(inner, text="ESTADO DE PLANOS: [█░░░░░░░░░░░░░░]  7%   —   SEÑAL ENCRIPTADA",
                        font=("Consolas", 7, "bold"), fg="#ffd54f", bg="#071b33", bd=1, relief="solid", pady=4)
        pbar.pack(fill=tk.X, padx=10, pady=(2, 6))

        tk.Button(inner, text="Cerrar Expediente", font=("Consolas", 8, "bold"), bg="#1f6feb", fg="#ffffff",
                  bd=0, cursor="hand2", padx=10, pady=4, command=bw.destroy).pack(anchor="e", padx=10, pady=(0, 8))
        bw.bind("<Escape>", lambda e: bw.destroy())
        bw.focus_force()

    def open_ghostsat_radar(self):
        """👻 Código secreto GHOSTSAT: radar pixel art interceptando un misterioso Satélite #00 fantasma (v1.4 teaser)."""
        if hasattr(self, "ghostsat_win") and self.ghostsat_win and self.ghostsat_win.winfo_exists():
            self.ghostsat_win.lift()
            self.ghostsat_win.focus_force()
            return

        gw = tk.Toplevel(self.root)
        self.ghostsat_win = gw
        gw.title("RADAR FANTASMA - SAT-00")
        gw.attributes("-topmost", True)
        gw.overrideredirect(True)
        gw.config(bg="#b388ff")

        pw, ph = 370, 385
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        gw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            gw._dx, gw._dy = e.x, e.y
        def do_drag(e):
            gw.geometry(f"+{gw.winfo_x() + e.x - gw._dx}+{gw.winfo_y() + e.y - gw._dy}")

        inner = tk.Frame(gw, bg="#0b0816")
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg="#0b0816")
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="👻 INTERCEPCIÓN — SATÉLITE #00", font=("Consolas", 9, "bold"),
                      fg="#d1a6ff", bg="#0b0816")
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg="#b388ff", bg="#0b0816", cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: gw.destroy())

        cv = tk.Canvas(inner, width=342, height=240, bg="#06040d", highlightthickness=1, highlightbackground="#6e268c")
        cv.pack(padx=10, pady=4)

        log_lbl = tk.Label(
            inner,
            text="📡 OBJETO: SAT-00 [NO LANZADO POR MARTES]\nORIGEN: DESCONOCIDO  •  FRECUENCIA RESERVADA PARA v1.4",
            font=("Consolas", 7, "bold"), fg="#cb97a9", bg="#130c24",
            bd=1, relief="solid", pady=5, justify=tk.CENTER
        )
        log_lbl.pack(fill=tk.X, padx=10, pady=(2, 6))

        cx, cy = 171, 120
        gst = {"angle": 0.0, "gx": 85.0, "gy": 76.0, "tick": 0}

        def anim_radar():
            if not gw.winfo_exists() or not cv.winfo_exists():
                return
            gst["tick"] += 1
            gst["angle"] = (gst["angle"] + 0.14) % (math.pi * 2)
            # Eco fantasma orbitando despacio en la oscuridad
            gst["gx"] = cx + math.cos(gst["tick"] * 0.03) * 66
            gst["gy"] = cy + math.sin(gst["tick"] * 0.045) * 44

            cv.delete("all")
            # Cuadrícula y anillos del radar pixel art
            for r_rad in (34, 68, 102):
                cv.create_oval(cx - r_rad, cy - r_rad, cx + r_rad, cy + r_rad, outline="#261745", width=1)
            cv.create_line(cx - 108, cy, cx + 108, cy, fill="#1f1238")
            cv.create_line(cx, cy - 108, cx, cy + 108, fill="#1f1238")

            # Estela del haz giratorio
            for k in range(4):
                ang = gst["angle"] - k * 0.11
                ex = cx + math.cos(ang) * 102
                ey = cy + math.sin(ang) * 102
                col_beam = ["#d1a6ff", "#8e44ad", "#512673", "#2b1340"][k]
                cv.create_line(cx, cy, ex, ey, fill=col_beam, width=2 if k == 0 else 1)

            # Eco del Satélite #00 fantasma (parpadea con glitch morado)
            gx, gy = int(gst["gx"]), int(gst["gy"])
            if (gst["tick"] % 9) != 0:
                # Silueta pixelada del satélite fantasma
                cv.create_rectangle(gx - 12, gy - 4, gx - 5, gy + 4, fill="#48265f", outline="#d1a6ff", width=1)
                cv.create_rectangle(gx + 5, gy - 4, gx + 12, gy + 4, fill="#48265f", outline="#d1a6ff", width=1)
                cv.create_rectangle(gx - 5, gy - 6, gx + 5, gy + 6, fill="#1f072f", outline="#ff7bff", width=1)
                cv.create_rectangle(gx - 2, gy - 2, gx + 2, gy + 2, fill="#ff4d6d" if (gst["tick"] // 4) % 2 == 0 else "#ffffff", outline="")
                cv.create_text(gx, gy - 14, text="SAT-00?", font=("Consolas", 7, "bold"), fill="#ff7bff")

            # Glitch sutil ocasional
            if gst["tick"] % 15 == 0:
                ry_g = random.randint(14, 224)
                cv.create_line(10, ry_g, 332, ry_g, fill="#6e268c", width=2)

            cv.create_text(14, 14, text="RADAR PROFUNDO", font=("Consolas", 7, "bold"), fill="#8e44ad", anchor="w")
            cv.create_text(328, 14, text="ECO: 1 [ANÓMALO]", font=("Consolas", 7, "bold"), fill="#ff7b72", anchor="e")
            cv.create_text(171, 226, text="\"...alguien encendió una baliza antes de tiempo...\"",
                           font=("Consolas", 7), fill="#b388ff")
            gw.after(60, anim_radar)

        anim_radar()
        tk.Button(inner, text="Cerrar Radar", font=("Consolas", 8, "bold"), bg="#6e268c", fg="#ffffff",
                  bd=0, cursor="hand2", padx=10, pady=4, command=gw.destroy).pack(anchor="e", padx=10, pady=(0, 8))
        gw.bind("<Escape>", lambda e: gw.destroy())
        gw.focus_force()

    def open_moonbase_map(self):
        """🌙 Código secreto MOONBASE: mapa pixel art de cráteres con punto rojo en Sector 04 (Base en construcción)."""
        if hasattr(self, "moonbase_win") and self.moonbase_win and self.moonbase_win.winfo_exists():
            self.moonbase_win.lift()
            self.moonbase_win.focus_force()
            return

        mbw = tk.Toplevel(self.root)
        self.moonbase_win = mbw
        mbw.title("MAPA LUNAR — SECTOR 04")
        mbw.attributes("-topmost", True)
        mbw.overrideredirect(True)
        mbw.config(bg="#ffd54f")

        pw, ph = 385, 385
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        mbw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            mbw._dx, mbw._dy = e.x, e.y
        def do_drag(e):
            mbw.geometry(f"+{mbw.winfo_x() + e.x - mbw._dx}+{mbw.winfo_y() + e.y - mbw._dy}")

        inner = tk.Frame(mbw, bg="#14131c")
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg="#14131c")
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🌙 MAPA DE CRÁTERES — LADO OCULTO", font=("Consolas", 9, "bold"),
                      fg="#ffd54f", bg="#14131c")
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg="#ffd54f", bg="#14131c", cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: mbw.destroy())

        cv = tk.Canvas(inner, width=356, height=232, bg="#1e222d", highlightthickness=1, highlightbackground="#ffd54f")
        cv.pack(padx=10, pady=4)

        # Superficie lunar pixelada + cuadrícula de coordenadas
        for gx in range(0, 356, 24):
            cv.create_line(gx, 0, gx, 232, fill="#282d3b")
        for gy in range(0, 232, 24):
            cv.create_line(0, gy, 356, gy, fill="#282d3b")

        # Cráteres lunares en bloques pixel art
        craters = [
            (62, 66, 26), (138, 152, 34), (274, 58, 22),
            (296, 168, 28), (74, 178, 18), (186, 54, 16), (236, 122, 20),
        ]
        for crx, cry, crr in craters:
            cv.create_rectangle(crx - crr, cry - crr + 6, crx + crr, cry + crr - 6, fill="#2d3345", outline="#434c63", width=2)
            cv.create_rectangle(crx - crr + 6, cry - crr, crx + crr - 6, cry + crr, fill="#2d3345", outline="#434c63", width=2)
            cv.create_rectangle(crx - crr + 8, cry - crr + 8, crx + crr - 8, cry + crr - 8, fill="#1a1e28", outline="")

        # Coordenadas laterales
        for idx, col_l in enumerate(["A", "B", "C", "D", "E"]):
            cv.create_text(28 + idx * 72, 12, text=col_l, font=("Consolas", 7, "bold"), fill="#6e7a96")
        cv.create_text(14, 218, text="COORD: 04°S 172°W", font=("Consolas", 7, "bold"), fill="#88c0d0", anchor="w")
        cv.create_text(342, 218, text="SECTOR 04", font=("Consolas", 7, "bold"), fill="#ff7b72", anchor="e")

        # Punto rojo parpadeante: SECTOR 04 — BASE EN CONSTRUCCIÓN
        bx, by = 228, 118
        ring_item = cv.create_rectangle(bx - 16, by - 16, bx + 16, by + 16, outline="#ff4d4d", width=2)
        dot_item = cv.create_rectangle(bx - 5, by - 5, bx + 5, by + 5, fill="#ff4d4d", outline="#ffffff", width=1)
        cv.create_line(bx + 12, by - 12, bx + 34, by - 30, fill="#ffd54f", width=2)
        cv.create_rectangle(bx + 34, by - 46, bx + 122, by - 16, fill="#0c0f17", outline="#ffd54f", width=1)
        cv.create_text(bx + 78, by - 36, text="SECTOR 04", font=("Consolas", 7, "bold"), fill="#ff7b72")
        cv.create_text(bx + 78, by - 24, text="BASE EN OBRA", font=("Consolas", 6, "bold"), fill="#ffd54f")

        full_msg = "🛰️ Señal detectada desde el lado oculto... ¿quién construyó esto?"
        msg_box = tk.Label(
            inner, text="", font=("Consolas", 7, "bold"), fg="#e0f8d0", bg="#0d111a",
            bd=1, relief="solid", pady=6, padx=8, wraplength=340, justify=tk.LEFT, anchor="w"
        )
        msg_box.pack(fill=tk.X, padx=10, pady=(2, 6))

        mb_st = {"tick": 0, "char": 0}
        def anim_moon():
            if not mbw.winfo_exists() or not cv.winfo_exists():
                return
            mb_st["tick"] += 1
            on = (mb_st["tick"] // 4) % 2 == 0
            rad = 10 + (mb_st["tick"] % 8) * 2
            cv.coords(ring_item, bx - rad, by - rad, bx + rad, by + rad)
            cv.itemconfig(ring_item, outline="#ff4d4d" if on else "#ffd54f")
            cv.itemconfig(dot_item, fill="#ff4d4d" if on else "#ffd54f")
            if mb_st["char"] < len(full_msg):
                mb_st["char"] += 2
                msg_box.config(text=full_msg[:mb_st["char"]])
            mbw.after(80, anim_moon)

        anim_moon()
        tk.Button(inner, text="Cerrar Mapa", font=("Consolas", 8, "bold"), bg="#ffd54f", fg="#000000",
                  bd=0, cursor="hand2", padx=10, pady=4, command=mbw.destroy).pack(anchor="e", padx=10, pady=(0, 8))
        mbw.bind("<Escape>", lambda e: mbw.destroy())
        mbw.focus_force()

    def open_duckos99_bsod(self):
        """🦆 Código secreto DUCKOS99: Pantallazo Azul Retro de Duck OS con patito pixel art y botón troll."""
        if hasattr(self, "duckos_win") and self.duckos_win and self.duckos_win.winfo_exists():
            try:
                self.duckos_win.destroy()
            except Exception:
                pass

        bsod_bg = "#0037b8"
        bsod_dark = "#00237a"
        dw = tk.Toplevel(self.root)
        self.duckos_win = dw
        dw.title("DUCK OS v0.99 - BSOD")
        dw.attributes("-topmost", True)
        dw.overrideredirect(True)
        dw.config(bg="#ffffff")

        pw, ph = 394, 336
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        dw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            dw._dx, dw._dy = e.x, e.y
        def do_drag(e):
            dw.geometry(f"+{dw.winfo_x() + e.x - dw._dx}+{dw.winfo_y() + e.y - dw._dy}")

        inner = tk.Frame(dw, bg=bsod_bg)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg="#ffffff")
        top_f.pack(fill=tk.X, padx=8, pady=(8, 6))
        tl = tk.Label(top_f, text=" 🦆 DUCK OS v0.99 — ERROR FATAL DE PLUMAS ", font=("Consolas", 8, "bold"),
                      fg=bsod_bg, bg="#ffffff")
        tl.pack(side=tk.LEFT, pady=1)
        for w_d in (top_f, tl):
            w_d.bind("<Button-1>", start_drag)
            w_d.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕ ", font=("Consolas", 10, "bold"), fg=bsod_bg, bg="#ffffff", cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: dw.destroy())

        # Canvas pixel art del patito de Duck OS haciendo CUAC
        cv = tk.Canvas(inner, width=370, height=116, bg=bsod_dark, highlightthickness=1, highlightbackground="#88b4ff")
        cv.pack(padx=10, pady=(2, 6))

        # Dibujar patito pixel art (bloques de 6x6 px)
        P = 6
        ox, oy = 34, 18
        duck_body = [
            "....YYYY....",
            "...YYYYYY...",
            "..YYKYYYYO..",
            "..YYYYYYOOO.",
            "...YYYYYY...",
            ".YYYYYYYY...",
            "YYYYWYYYY...",
            "YYYYWWYYY...",
            ".YYYYYYYY...",
            "..YYYYYY....",
            "...O...O....",
            "..OO..OO....",
        ]
        cmap = {"Y": "#ffd54f", "K": "#081820", "O": "#ff7b00", "W": "#fff3b0"}
        wing_items = []
        for ry, row in enumerate(duck_body):
            for rx, ch in enumerate(row):
                if ch in cmap:
                    it = cv.create_rectangle(
                        ox + rx * P, oy + ry * P, ox + (rx + 1) * P, oy + (ry + 1) * P,
                        fill=cmap[ch], outline=""
                    )
                    if ch == "W":
                        wing_items.append(it)

        # Globo pixelado de CUAC + texto :( gigante
        cv.create_text(136, 30, text=":(", font=("Consolas", 22, "bold"), fill="#ffffff", anchor="w")
        cuac_bg = cv.create_rectangle(178, 16, 268, 44, fill="#ffffff", outline="#ffd54f", width=2)
        cuac_txt = cv.create_text(223, 30, text="¡CUAC!", font=("Consolas", 10, "bold"), fill=bsod_bg)
        cv.create_text(
            136, 66, text="STOP: QUACK_OVERFLOW_0x0099",
            font=("Consolas", 8, "bold"), fill="#ffd54f", anchor="w"
        )
        cv.create_text(
            136, 86, text="Migajas en RAM: 100% volcadas",
            font=("Consolas", 8), fill="#cfe2ff", anchor="w"
        )

        # Dump técnico gracioso
        dump_lbl = tk.Label(
            inner,
            text=(
                "Se produjo una excepción crítica en el núcleo orbital:\n"
                "• Causa: Demasiado estilo detectado en el satélite.\n"
                "• Módulo afectado: patito_espacial.sys (línea 99)\n"
                "• Recomendación: Darle pan al pato o reiniciar el universo."
            ),
            font=("Consolas", 7), fg="#e8f1ff", bg=bsod_bg,
            justify=tk.LEFT, anchor="w", wraplength=368
        )
        dump_lbl.pack(fill=tk.X, padx=12, pady=(2, 6))

        troll_lbl = tk.Label(
            inner, text="> Esperando órdenes del comandante...",
            font=("Consolas", 7, "bold"), fg="#ffd54f", bg=bsod_dark,
            bd=1, relief="solid", padx=8, pady=5, wraplength=364, justify=tk.LEFT, anchor="w"
        )
        troll_lbl.pack(fill=tk.X, padx=10, pady=(0, 6))

        troll_msgs = [
            "🦆 ¡CUAC! Universo reiniciado... espera, todo sigue exactamente igual.",
            "🦆 Error 404: No se encontró otro universo libre. Nos quedamos con este.",
            "🦆 Reinicio cancelado: el patito se quedó dormido sobre el botón.",
            "🦆 Advertencia: Si sigues pulsando esto, Martes se volverá 100% pato.",
        ]
        d_st = {"tick": 0, "clicks": 0}

        def troll_reboot():
            idx = d_st["clicks"] % len(troll_msgs)
            d_st["clicks"] += 1
            msg = troll_msgs[idx]
            troll_lbl.config(text=msg, fg="#58ff8a" if idx % 2 == 0 else "#ffd54f")
            self.show_speech_bubble(msg, duration_ms=3000)
            # Pequeño temblor retro de la ventana
            cx, cy = dw.winfo_x(), dw.winfo_y()
            dw.geometry(f"+{cx + 6}+{cy - 4}")
            dw.after(60, lambda: dw.winfo_exists() and dw.geometry(f"+{cx - 6}+{cy + 3}"))
            dw.after(120, lambda: dw.winfo_exists() and dw.geometry(f"+{cx}+{cy}"))

        btn_row = tk.Frame(inner, bg=bsod_bg)
        btn_row.pack(fill=tk.X, padx=10, pady=(0, 8))
        tk.Button(
            btn_row, text="🔄 Reiniciar Universo", font=("Consolas", 8, "bold"),
            bg="#ffd54f", fg="#000000", bd=0, cursor="hand2", padx=10, pady=4,
            command=troll_reboot
        ).pack(side=tk.LEFT)
        tk.Button(
            btn_row, text="Ignorar y Cerrar", font=("Consolas", 8, "bold"),
            bg="#ffffff", fg=bsod_bg, bd=0, cursor="hand2", padx=10, pady=4,
            command=dw.destroy
        ).pack(side=tk.RIGHT)

        def anim_duck():
            if not dw.winfo_exists() or not cv.winfo_exists():
                return
            d_st["tick"] += 1
            up = (d_st["tick"] % 2 == 0)
            for wi in wing_items:
                cv.itemconfig(wi, fill="#ffffff" if up else "#f59e0b")
            cv.itemconfig(cuac_txt, text="¡CUAC!" if up else "CUAC...")
            cv.itemconfig(cuac_bg, outline="#ffd54f" if up else "#58ff8a")
            dw.after(420, anim_duck)

        anim_duck()
        dw.bind("<Escape>", lambda e: dw.destroy())
        dw.focus_force()

    def open_meteorrain_minigame(self):
        """☄️ Código secreto METEORRAIN: Lluvia de meteoritos pixel art (6s) — haz clic para atrapar Mart-Coins extra."""
        if hasattr(self, "meteor_win") and self.meteor_win and self.meteor_win.winfo_exists():
            try:
                self.meteor_win.destroy()
            except Exception:
                pass

        mw = tk.Toplevel(self.root)
        self.meteor_win = mw
        mw.title("METEORRAIN - Lluvia de Meteoritos")
        mw.attributes("-topmost", True)
        mw.overrideredirect(True)
        mw.config(bg="#ff7b00")

        pw, ph = 394, 336
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        mw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            mw._dx, mw._dy = e.x, e.y
        def do_drag(e):
            mw.geometry(f"+{mw.winfo_x() + e.x - mw._dx}+{mw.winfo_y() + e.y - mw._dy}")

        inner = tk.Frame(mw, bg="#070a14")
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg="#070a14")
        top_f.pack(fill=tk.X, padx=10, pady=(7, 4))
        tl = tk.Label(top_f, text="☄️ METEORRAIN", font=("Consolas", 9, "bold"), fg="#ff9e44", bg="#070a14")
        tl.pack(side=tk.LEFT)
        hud_lbl = tk.Label(top_f, text="⏱️ 6.0s  |  💥 0  |  +0 🪙", font=("Consolas", 8, "bold"), fg="#ffd54f", bg="#070a14")
        hud_lbl.pack(side=tk.LEFT, padx=(10, 0))
        for w_d in (top_f, tl, hud_lbl):
            w_d.bind("<Button-1>", start_drag)
            w_d.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg="#ff7b00", bg="#070a14", cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: mw.destroy())

        cw, ch = 374, 240
        cv = tk.Canvas(inner, width=cw, height=ch, bg="#050812", highlightthickness=1, highlightbackground="#293656", cursor="crosshair")
        cv.pack(padx=8, pady=(0, 6))

        # Estrellas pixel art de fondo
        for _ in range(42):
            sx, sy = random.randint(4, cw - 6), random.randint(4, ch - 6)
            sc = random.choice(["#3b4b75", "#7f96cc", "#ffffff", "#ffd54f"])
            sz = 2 if random.random() < 0.8 else 3
            cv.create_rectangle(sx, sy, sx + sz, sy + sz, fill=sc, outline="")

        # Horizonte pixelado de Marte abajo
        cv.create_rectangle(0, ch - 18, cw, ch, fill="#24130d", outline="")
        cv.create_rectangle(0, ch - 20, cw, ch - 18, fill="#7c3a1d", outline="")

        now_t = time.time()
        last_reward_t = getattr(self, "_last_meteorrain_reward_ts", 0.0)
        coins_allowed = (now_t - last_reward_t) >= 45.0

        info_lbl = tk.Label(
            inner,
            text="🖱️ ¡Atrapa los meteoritos al vuelo! (+2/+4 🪙, máx. +20)"
                 if coins_allowed else
                 "🖱️ ¡Atrapa los meteoritos! (Modo práctica — recargando)",
            font=("Consolas", 7), fg="#cfe2ff", bg="#0d1324",
            bd=1, relief="solid", padx=8, pady=4, anchor="w"
        )
        info_lbl.pack(fill=tk.X, padx=8, pady=(0, 6))

        m_st = {
            "t_start": time.time(),
            "duration": 6.0,
            "meteors": [],
            "sparks": [],
            "caught": 0,
            "coins": 0,
            "done": False,
            "tick": 0,
            "next_id": 1,
        }

        def spawn_meteor():
            x0 = random.randint(40, cw + 30)
            y0 = random.randint(-12, 30)
            vx = -random.uniform(4.2, 6.8)
            vy = random.uniform(3.2, 5.4)
            is_gold = random.random() < 0.28
            core_col = "#58d5ff" if is_gold else "#ffd54f"
            tail_col = "#2b7de9" if is_gold else "#ff6b35"
            tail = cv.create_line(x0, y0, x0 - vx * 3.5, y0 - vy * 3.5, fill=tail_col, width=4)
            head = cv.create_rectangle(x0 - 6, y0 - 6, x0 + 6, y0 + 6, fill=core_col, outline="#ffffff", width=1)
            m_st["meteors"].append({
                "id": m_st["next_id"], "x": float(x0), "y": float(y0),
                "vx": vx, "vy": vy, "head": head, "tail": tail, "gold": is_gold
            })
            m_st["next_id"] += 1

        def spawn_boom(bx, by, txt_pop):
            items = []
            for _ in range(6):
                dx, dy = random.randint(-16, 16), random.randint(-16, 16)
                c = random.choice(["#ffd54f", "#ff6b35", "#58ff8a", "#ffffff"])
                items.append(cv.create_rectangle(bx + dx, by + dy, bx + dx + 4, by + dy + 4, fill=c, outline=""))
            items.append(cv.create_text(bx, by - 10, text=txt_pop, font=("Consolas", 8, "bold"), fill="#58ff8a"))
            m_st["sparks"].append({"items": items, "ttl": 8})

        def on_click_sky(e):
            if m_st["done"]:
                return
            for met in list(m_st["meteors"]):
                if abs(e.x - met["x"]) <= 22 and abs(e.y - met["y"]) <= 22:
                    cv.delete(met["head"])
                    cv.delete(met["tail"])
                    m_st["meteors"].remove(met)
                    m_st["caught"] += 1
                    gain = 0
                    if coins_allowed and m_st["coins"] < 20:
                        gain = min(4 if met["gold"] else 2, 20 - m_st["coins"])
                        m_st["coins"] += gain
                    spawn_boom(met["x"], met["y"], f"+{gain} 🪙" if gain > 0 else "💥")
                    return

        cv.bind("<Button-1>", on_click_sky)

        def finish_shower():
            m_st["done"] = True
            for met in m_st["meteors"]:
                cv.delete(met["head"])
                cv.delete(met["tail"])
            m_st["meteors"].clear()
            if m_st["coins"] > 0:
                self._last_meteorrain_reward_ts = time.time()
                d_r = self._load_economy_data()
                d_r["mart_coins"] = d_r.get("mart_coins", 0) + m_st["coins"]
                self._inc_stat("coins_earned", m_st["coins"], d_r)
                self._save_economy_data(d_r)
            hud_lbl.config(text=f"⏱️ 0.0s  |  💥 {m_st['caught']}  |  +{m_st['coins']} 🪙", fg="#58ff8a")
            cv.create_rectangle(44, 78, cw - 44, 160, fill="#0c1222", outline="#ffd54f", width=2)
            cv.create_text(cw // 2, 102, text="✨ ¡LLUVIA COMPLETADA! ✨", font=("Consolas", 10, "bold"), fill="#ffd54f")
            cv.create_text(
                cw // 2, 126,
                text=f"Meteoritos atrapados: {m_st['caught']}   |   Premio: +{m_st['coins']} 🪙",
                font=("Consolas", 8, "bold"), fill="#58ff8a"
            )
            info_lbl.config(text="☄️ ¡Espectáculo estelar terminado! Pulsa ✕ o Escape para cerrar.", fg="#58ff8a")

        def tick_meteor():
            if not mw.winfo_exists() or not cv.winfo_exists():
                return
            m_st["tick"] += 1
            elapsed = time.time() - m_st["t_start"]
            rem = max(0.0, m_st["duration"] - elapsed)

            # Actualizar partículas de explosión
            for sp in list(m_st["sparks"]):
                sp["ttl"] -= 1
                if sp["ttl"] <= 0:
                    for it in sp["items"]:
                        cv.delete(it)
                    m_st["sparks"].remove(sp)

            if not m_st["done"]:
                if m_st["tick"] % 5 == 0 and len(m_st["meteors"]) < 7:
                    spawn_meteor()
                for met in list(m_st["meteors"]):
                    met["x"] += met["vx"]
                    met["y"] += met["vy"]
                    x, y = met["x"], met["y"]
                    cv.coords(met["head"], x - 6, y - 6, x + 6, y + 6)
                    cv.coords(met["tail"], x, y, x - met["vx"] * 3.8, y - met["vy"] * 3.8)
                    if x < -20 or y > ch - 14:
                        cv.delete(met["head"])
                        cv.delete(met["tail"])
                        m_st["meteors"].remove(met)
                hud_lbl.config(text=f"⏱️ {rem:.1f}s  |  💥 {m_st['caught']}  |  +{m_st['coins']} 🪙")
                if rem <= 0.0:
                    finish_shower()
                    return
            mw.after(45, tick_meteor)

        # Lanzar 2 meteoritos inmediatos para que haya acción desde el primer instante
        spawn_meteor()
        spawn_meteor()
        mw._debug_state = m_st
        mw._debug_click = on_click_sky
        tick_meteor()
        mw.bind("<Escape>", lambda e: mw.destroy())
        mw.focus_force()

    def open_watertree_window(self):
        """💧🌳 Código secreto WATERTREE: Un árbol de agua pixel art porque la IA toma agua pa' enfriarse."""
        if hasattr(self, "watertree_win") and self.watertree_win and self.watertree_win.winfo_exists():
            try:
                self.watertree_win.destroy()
            except Exception:
                pass

        wt = tk.Toplevel(self.root)
        self.watertree_win = wt
        wt.title("WATERTREE - Refrigeración IA")
        wt.attributes("-topmost", True)
        wt.overrideredirect(True)
        wt.config(bg="#58d5ff")

        pw, ph = 396, 344
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        wt.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            wt._dx, wt._dy = e.x, e.y
        def do_drag(e):
            wt.geometry(f"+{wt.winfo_x() + e.x - wt._dx}+{wt.winfo_y() + e.y - wt._dy}")

        inner = tk.Frame(wt, bg="#061a26")
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg="#061a26")
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="💧🌳 WATERTREE — REFRIGERACIÓN IA", font=("Consolas", 8, "bold"),
                      fg="#58d5ff", bg="#061a26")
        tl.pack(side=tk.LEFT)
        temp_lbl = tk.Label(top_f, text="🌡️ 92°C", font=("Consolas", 8, "bold"), fg="#ff6b57", bg="#061a26")
        temp_lbl.pack(side=tk.LEFT, padx=(10, 0))
        for w_d in (top_f, tl, temp_lbl):
            w_d.bind("<Button-1>", start_drag)
            w_d.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg="#58d5ff", bg="#061a26", cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: wt.destroy())

        cw, ch = 372, 198
        cv = tk.Canvas(inner, width=cw, height=ch, bg="#04111a", highlightthickness=1, highlightbackground="#1c5d7a")
        cv.pack(padx=10, pady=(0, 6))

        # Suelo/estanque brillante de enfriamiento en la parte baja
        cv.create_rectangle(0, ch - 26, cw, ch, fill="#0b3c5d", outline="")
        cv.create_rectangle(0, ch - 28, cw, ch - 26, fill="#58d5ff", outline="")

        # Árbol de Agua pixel art (bloques de 8x8 px)
        P = 8
        ox, oy = 32, 18
        tree_art = [
            ".....LLLLL.....",
            "...LLWWWWWLL...",
            "..LWWBBBBWWLL..",
            ".LWBBBBWWBBWWL.",
            ".LWBBWWBBBBWWL.",
            "..LBBBBWWBBBL..",
            "...LLBBBBBLL...",
            ".....LTTTL.....",
            "......TTT......",
            "......TTT......",
            "......TTT......",
            ".....TTTTT.....",
            "....TTTTTTT....",
            "...BBBBBBBBB...",
        ]
        t_colors = {
            "L": "#b3e5fc",
            "W": "#ffffff",
            "B": "#29b6f6",
            "T": "#0288d1",
        }
        shimmer_items = []
        for ry, row in enumerate(tree_art):
            for rx, ch_p in enumerate(row):
                if ch_p in t_colors:
                    it = cv.create_rectangle(
                        ox + rx * P, oy + ry * P, ox + (rx + 1) * P, oy + (ry + 1) * P,
                        fill=t_colors[ch_p], outline=""
                    )
                    if ch_p in ("L", "W", "B"):
                        shimmer_items.append((it, ch_p))

        # Tubería pixel art llevando agua del árbol al chip de IA
        cv.create_rectangle(144, 152, 232, 162, fill="#1c5d7a", outline="#58d5ff", width=1)
        pipe_pulse = cv.create_rectangle(150, 154, 174, 160, fill="#b3e5fc", outline="")

        # Chip de IA sobrecalentado a la derecha (se enfría al tomar agua!)
        chip_x, chip_y = 236, 94
        # Patitas del chip
        for k in range(5):
            px_pin = chip_x + 12 + k * 16
            cv.create_rectangle(px_pin, chip_y - 8, px_pin + 6, chip_y, fill="#90a4ae", outline="")
            cv.create_rectangle(px_pin, chip_y + 72, px_pin + 6, chip_y + 80, fill="#90a4ae", outline="")
        chip_body = cv.create_rectangle(chip_x, chip_y, chip_x + 96, chip_y + 72, fill="#3b1414", outline="#ff6b57", width=2)
        chip_core = cv.create_rectangle(chip_x + 14, chip_y + 14, chip_x + 82, chip_y + 58, fill="#ff4d4d", outline="#ffd54f", width=1)
        chip_txt = cv.create_text(chip_x + 48, chip_y + 30, text="NÚCLEO IA", font=("Consolas", 8, "bold"), fill="#ffffff")
        chip_sub = cv.create_text(chip_x + 48, chip_y + 46, text="🔥 CALIENTE", font=("Consolas", 7, "bold"), fill="#ffd54f")

        # Gotas cayendo del árbol + vapor/hielo del chip
        drops = []
        for _ in range(7):
            dx = random.randint(46, 134)
            dy = random.randint(70, 160)
            drops.append([cv.create_rectangle(dx, dy, dx + 4, dy + 8, fill="#58d5ff", outline=""), dx, dy])
        steam_items = []
        for k in range(4):
            sx = chip_x + 16 + k * 20
            sy = chip_y - 16 - (k % 2) * 8
            steam_items.append([cv.create_rectangle(sx, sy, sx + 6, sy + 6, fill="#ff6b57", outline=""), sx, sy])

        msg_lbl = tk.Label(
            inner,
            text="🌳 Un árbol hecho 100% de agua... porque la IA toma agua pa' enfriarse.",
            font=("Consolas", 7), fg="#d0f4ff", bg="#0a2638",
            bd=1, relief="solid", padx=8, pady=5, wraplength=364, justify=tk.LEFT, anchor="w"
        )
        msg_lbl.pack(fill=tk.X, padx=10, pady=(0, 6))

        w_st = {"temp": 92, "drinks": 0, "tick": 0, "pipe_x": 150}
        drink_msgs = [
            "💧 *GLUG GLUG* — La IA tomó un vaso del Árbol de Agua. ¡Temperatura bajando!",
            "🌳 Dato científico: cada respuesta épica de Martes consume 3 gotitas de este árbol.",
            "❄️ ¡Refrigeración óptima (21°C)! El núcleo IA ya piensa fresquito sin derretirse.",
            "💧 El Árbol de Agua sigue goteando... ¡Recuerda tomar agua tú también! 🚰",
        ]

        def hydrate_ai():
            w_st["drinks"] += 1
            w_st["temp"] = max(21, w_st["temp"] - 24)
            t_v = w_st["temp"]
            if t_v <= 24:
                temp_lbl.config(text=f"❄️ {t_v}°C", fg="#58ff8a")
                cv.itemconfig(chip_body, fill="#0c2d42", outline="#58d5ff")
                cv.itemconfig(chip_core, fill="#0288d1", outline="#b3e5fc")
                cv.itemconfig(chip_sub, text="❄️ FRESQUITO", fill="#e0f8d0")
            elif t_v <= 55:
                temp_lbl.config(text=f"🌡️ {t_v}°C", fg="#ffd54f")
                cv.itemconfig(chip_body, fill="#2e240d", outline="#ffd54f")
                cv.itemconfig(chip_core, fill="#c97b00", outline="#fff3b0")
                cv.itemconfig(chip_sub, text="💧 TIBIO", fill="#fff3b0")
            else:
                temp_lbl.config(text=f"🌡️ {t_v}°C", fg="#ff9e44")
            m_txt = drink_msgs[min(w_st["drinks"] - 1, len(drink_msgs) - 1)]
            msg_lbl.config(text=m_txt, fg="#58ff8a" if t_v <= 24 else "#58d5ff")
            self.show_speech_bubble("💧 *glug glug* ¡Qué rica agüita fría!", duration_ms=2200)

        brow = tk.Frame(inner, bg="#061a26")
        brow.pack(fill=tk.X, padx=10, pady=(0, 8))
        tk.Button(
            brow, text="💧 Dar Agua a la IA", font=("Consolas", 8, "bold"),
            bg="#58d5ff", fg="#000000", bd=0, cursor="hand2", padx=10, pady=4,
            command=hydrate_ai
        ).pack(side=tk.LEFT)
        tk.Button(
            brow, text="Cerrar", font=("Consolas", 8, "bold"),
            bg="#0a2638", fg="#d0f4ff", bd=1, relief="solid", cursor="hand2", padx=10, pady=3,
            command=wt.destroy
        ).pack(side=tk.RIGHT)

        def anim_water():
            if not wt.winfo_exists() or not cv.winfo_exists():
                return
            w_st["tick"] += 1
            # Brillo líquido en la copa del árbol
            for it, orig_c in random.sample(shimmer_items, min(14, len(shimmer_items))):
                col_s = random.choice(["#ffffff", "#b3e5fc", "#58d5ff", "#29b6f6"])
                cv.itemconfig(it, fill=col_s)
            # Gotas cayendo al estanque
            for dr in drops:
                dr[2] += 5
                if dr[2] > ch - 30:
                    dr[1] = random.randint(44, 134)
                    dr[2] = random.randint(58, 86)
                cv.coords(dr[0], dr[1], dr[2], dr[1] + 4, dr[2] + 8)
            # Pulso de agua corriendo por la tubería hacia la IA
            w_st["pipe_x"] += 8
            if w_st["pipe_x"] > 212:
                w_st["pipe_x"] = 148
            cv.coords(pipe_pulse, w_st["pipe_x"], 154, w_st["pipe_x"] + 20, 160)
            # Vapor caliente o destellos fríos sobre el chip
            st_col = "#58d5ff" if w_st["temp"] <= 24 else ("#ffd54f" if w_st["temp"] <= 55 else "#ff6b57")
            for st_it in steam_items:
                st_it[2] -= 3
                if st_it[2] < chip_y - 34:
                    st_it[2] = chip_y - 12
                cv.coords(st_it[0], st_it[1], st_it[2], st_it[1] + 5, st_it[2] + 5)
                cv.itemconfig(st_it[0], fill=st_col)
            wt.after(95, anim_water)

        wt._debug_hydrate = hydrate_ai
        wt._debug_state = w_st
        anim_water()
        wt.bind("<Escape>", lambda e: wt.destroy())
        wt.focus_force()

    def open_sectstore_window(self, first_time=False):
        """🛍️ Código secreto SECTSTORE: llave anticipada de la futura Tienda Secreta (v1.3.5) — en v1.3.2 otorga +50 🪙."""
        if hasattr(self, "sectstore_win") and self.sectstore_win and self.sectstore_win.winfo_exists():
            try:
                self.sectstore_win.destroy()
            except Exception:
                pass

        sw = tk.Toplevel(self.root)
        self.sectstore_win = sw
        sw.title("SECTSTORE - Llave de Tienda Secreta")
        sw.attributes("-topmost", True)
        sw.overrideredirect(True)
        sw.config(bg="#cb97a9")

        pw, ph = 396, 326
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        sw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            sw._dx, sw._dy = e.x, e.y
        def do_drag(e):
            sw.geometry(f"+{sw.winfo_x() + e.x - sw._dx}+{sw.winfo_y() + e.y - sw._dy}")

        inner = tk.Frame(sw, bg="#170a24")
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg="#170a24")
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🛍️🔐 SECTSTORE — TIENDA SECRETA", font=("Consolas", 8, "bold"),
                      fg="#ffd54f", bg="#170a24")
        tl.pack(side=tk.LEFT)
        for w_d in (top_f, tl):
            w_d.bind("<Button-1>", start_drag)
            w_d.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg="#cb97a9", bg="#170a24", cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: sw.destroy())

        cw, ch = 372, 162
        cv = tk.Canvas(inner, width=cw, height=ch, bg="#0d0517", highlightthickness=1, highlightbackground="#6e268c")
        cv.pack(padx=10, pady=(0, 6))

        # Toldo pixel art morado/dorado de la tienda secreta
        for i in range(12):
            col_aw = "#6e268c" if i % 2 == 0 else "#cb97a9"
            cv.create_rectangle(18 + i * 28, 18, 46 + i * 28, 38, fill=col_aw, outline="#1f072f", width=1)
        cv.create_rectangle(18, 38, 354, 44, fill="#ffd54f", outline="")

        # Estanterías en construcción / cajas misteriosas
        cv.create_rectangle(28, 52, 344, 146, fill="#1f0c33", outline="#48265f", width=2)
        for sx in (52, 152, 252):
            cv.create_rectangle(sx, 72, sx + 68, 126, fill="#2b1244", outline="#ffd54f", width=1)
            cv.create_text(sx + 34, 92, text="?", font=("Consolas", 18, "bold"), fill="#ffd54f")
            cv.create_text(sx + 34, 114, text="PRONTO", font=("Consolas", 6, "bold"), fill="#cb97a9")

        badge_bg = cv.create_rectangle(82, 130, 290, 152, fill="#170a24", outline="#58ff8a", width=1)
        badge_txt = cv.create_text(
            186, 141,
            text="🔓 TIENDA SECRETA ABIERTA (v1.4.0)",
            font=("Consolas", 7, "bold"), fill="#58ff8a"
        )

        reward_txt = (
            "🎉 ¡Código SECTSTORE descifrado! Recibiste +50 🪙.\n"
            "La pestaña «🛍️ SECRETO» ya está abierta dentro de Mart-Mart."
            if first_time else
            "🔑 Tu Tienda Secreta ya está abierta en Mart-Mart (+50 🪙 ya cobrados).\n"
            "Descifra códigos especiales en la Radio para desbloquear nuevos artículos."
        )
        msg_lbl = tk.Label(
            inner, text=reward_txt,
            font=("Consolas", 7), fg="#f7e7ff", bg="#241038",
            bd=1, relief="solid", padx=8, pady=6, wraplength=360, justify=tk.LEFT, anchor="w"
        )
        msg_lbl.pack(fill=tk.X, padx=10, pady=(0, 6))

        tk.Label(
            inner, text="🛍️ ¡Sección secreta activa en Mart-Mart!",
            font=("Consolas", 7, "bold"), fg="#58ff8a", bg="#170a24"
        ).pack(anchor="w", padx=12, pady=(0, 4))

        btn_row = tk.Frame(inner, bg="#170a24")
        btn_row.pack(fill=tk.X, padx=10, pady=(0, 8))
        tk.Button(
            btn_row, text="🛍️ Abrir Tienda Secreta", font=("Consolas", 8, "bold"),
            bg="#cb97a9", fg="#170a24", bd=0, cursor="hand2", padx=10, pady=4,
            command=lambda: [sw.destroy(), self.open_mart_mart(initial_tab="secret")]
        ).pack(side=tk.LEFT)
        tk.Button(
            btn_row, text="Cerrar", font=("Consolas", 8, "bold"),
            bg="#ffd54f", fg="#000000", bd=0, cursor="hand2", padx=12, pady=4,
            command=sw.destroy
        ).pack(side=tk.RIGHT)

        s_st = {"tick": 0}
        def anim_store():
            if not sw.winfo_exists() or not cv.winfo_exists():
                return
            s_st["tick"] += 1
            on = (s_st["tick"] % 2 == 0)
            cv.itemconfig(badge_bg, outline="#58ff8a" if on else "#ffd54f")
            cv.itemconfig(badge_txt, fill="#58ff8a" if on else "#ffd54f")
            sw.after(480, anim_store)

        anim_store()
        sw.bind("<Escape>", lambda e: sw.destroy())
        sw.focus_force()

    def _get_secret_store_catalog(self):
        """Catálogo modular de la Tienda Secreta (SECTSTORE — v1.4.x, expandible)."""
        return [
            {
                "id": "rc_plane",
                "name": "✈️ Avión de Escritorio (Control Remoto)",
                "price": 120,
                "unlock_key": "chaseplane_unlocked",
                "hint": "Código #11",
                "desc": "Minijuego de avión a control remoto sobre tu escritorio: arranca, acelera/frena, gira 360° y aterriza con el teclado.",
                "use_label": "✈️ Volar Avión",
                "on_use": self.open_rc_plane_game,
            },
            {
                "id": "martpedia",
                "name": "📖 Mart-Pedia (Mini Enciclopedia)",
                "price": 90,
                "unlock_key": "martpedia_unlocked",
                "hint": "Código #16",
                "desc": "Mini enciclopedia de bolsillo con 36 datos selectos de Martes (Espacio, Ciencia, Tech, Juegos y Animales), buscador y botón Dato al azar.",
                "use_label": "📖 Abrir Mart-Pedia",
                "on_use": self.open_martpedia_window,
            },
            {
                "id": "bouncy_ball",
                "name": "⚽ Pelota Rebotadora",
                "price": 75,
                "unlock_key": None,
                "hint": "Sin código",
                "desc": "Pelota física para tu escritorio: agárrala y lánzala, dale clic para patearla, cambia su color o haz que Martes la persiga y la rebote.",
                "use_label": "⚽ Sacar Pelota",
                "on_use": self.open_bouncy_ball_game,
            },
        ]

    def open_bouncy_ball_game(self):
        """⚽ Pelota Rebotadora (v1.4.2): juguete físico de escritorio comprable sin código en la Tienda Secreta."""
        if hasattr(self, "bouncy_ball_win") and self.bouncy_ball_win and self.bouncy_ball_win.winfo_exists():
            try:
                self.bouncy_ball_win.destroy()
            except Exception:
                pass

        trans_col = self.trans_color if os.name == "nt" else "#101018"
        bw = tk.Toplevel(self.root)
        self.bouncy_ball_win = bw
        bw.title("Pelota Rebotadora - Martes")
        bw.attributes("-topmost", True)
        bw.overrideredirect(True)
        bw.config(bg=trans_col)
        if os.name == "nt":
            try:
                bw.attributes("-transparentcolor", trans_col)
            except Exception:
                pass

        sz = 52
        cv = tk.Canvas(bw, width=sz, height=sz, bg=trans_col, highlightthickness=0, cursor="hand2")
        cv.pack(fill=tk.BOTH, expand=True)

        BALL_COLORS = [
            ("#ff7b00", "#ffd54f", "#8a2f00"),  # Marte Naranja
            ("#58d5ff", "#d0f4ff", "#1c5a7a"),  # Cian Neón
            ("#58ff8a", "#d8ffe4", "#1b6b37"),  # Verde Retro
            ("#ff5ca8", "#ffc2e0", "#7a1a49"),  # Rosa Arcade
            ("#ffd54f", "#fff6cc", "#8c6b12"),  # Dorado
        ]

        st = {
            "x": float(max(30, min(self.pos_x - 70, self.screen_w - sz - 30))),
            "y": float(max(40, min(self.pos_y - 30, self.screen_h - sz - 100))),
            "vx": random.choice([-6.5, 6.5]),
            "vy": -8.5,
            "angle": 0.0,
            "dragging": False,
            "drag_moved": False,
            "last_mx": 0,
            "last_my": 0,
            "color_idx": 0,
            "chase_martes": True,
            "hit_cooldown": 0,
        }

        def draw_ball():
            cv.delete("all")
            c_main, c_hi, c_dark = BALL_COLORS[st["color_idx"] % len(BALL_COLORS)]
            # Contorno pixel + esfera base
            cv.create_oval(5, 5, sz - 5, sz - 5, fill=c_dark, outline="#080808", width=2)
            cv.create_oval(7, 6, sz - 7, sz - 8, fill=c_main, outline="")
            # Franja giratoria para sensación de rotación real
            ang = math.radians(st["angle"])
            cx, cy, r = sz / 2.0, sz / 2.0, 14.0
            x1 = cx + math.cos(ang) * r
            y1 = cy + math.sin(ang) * r
            x2 = cx - math.cos(ang) * r
            y2 = cy - math.sin(ang) * r
            cv.create_line(x1, y1, x2, y2, fill=c_hi, width=4, capstyle=tk.ROUND)
            # Brillo superior
            cv.create_oval(13, 11, 22, 18, fill=c_hi, outline="")

        def kick_ball():
            st["vx"] = random.uniform(-11.0, 11.0)
            if abs(st["vx"]) < 3.5:
                st["vx"] = 6.5 if st["vx"] >= 0 else -6.5
            st["vy"] = -random.uniform(11.0, 15.5)
            try:
                import winsound
                winsound.Beep(660, 28)
            except Exception:
                pass

        def next_color():
            st["color_idx"] = (st["color_idx"] + 1) % len(BALL_COLORS)
            draw_ball()

        def toggle_chase():
            st["chase_martes"] = not st["chase_martes"]
            self.show_speech_bubble(
                "⚽ ¡Voy tras la pelota!" if st["chase_martes"] else "⚽ La miro rebotar desde aquí.",
                duration_ms=2000
            )

        def close_ball():
            try:
                bw.destroy()
            except Exception:
                pass
            self.bouncy_ball_win = None

        def on_press(e):
            st["dragging"] = True
            st["drag_moved"] = False
            st["vx"] = 0.0
            st["vy"] = 0.0
            st["last_mx"] = e.x_root
            st["last_my"] = e.y_root
            bw._dx, bw._dy = e.x, e.y

        def on_motion(e):
            if not st["dragging"]:
                return
            dx = e.x_root - st["last_mx"]
            dy = e.y_root - st["last_my"]
            if abs(dx) > 2 or abs(dy) > 2:
                st["drag_moved"] = True
            st["vx"] = max(-22.0, min(22.0, dx * 0.95))
            st["vy"] = max(-22.0, min(22.0, dy * 0.95))
            st["last_mx"] = e.x_root
            st["last_my"] = e.y_root
            st["x"] = float(max(4, min(e.x_root - bw._dx, self.screen_w - sz - 4)))
            st["y"] = float(max(4, min(e.y_root - bw._dy, self.screen_h - sz - 42)))
            bw.geometry(f"{sz}x{sz}+{int(st['x'])}+{int(st['y'])}")

        def on_release(e):
            st["dragging"] = False
            if not st["drag_moved"]:
                kick_ball()

        def close_ball_menu():
            bm = getattr(bw, "_ball_menu", None)
            if bm and bm.winfo_exists():
                try:
                    bm.destroy()
                except Exception:
                    pass
            bw._ball_menu = None

        def on_right_click(e):
            close_ball_menu()
            t_now = PALETTE_THEMES[self.current_palette]
            bm = tk.Toplevel(self.root)
            bw._ball_menu = bm
            bm.overrideredirect(True)
            bm.attributes("-topmost", True)
            bm.config(bg=t_now["accent"])

            inner = tk.Frame(bm, bg=t_now["bg"])
            inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

            tk.Label(
                inner, text="⚽ PELOTA REBOTADORA", font=("Consolas", 7, "bold"),
                fg=t_now["accent"], bg=t_now["bg"], anchor="w"
            ).pack(fill=tk.X, padx=8, pady=(5, 3))

            def _add_opt(lbl, fn, fg_col=None):
                b = tk.Button(
                    inner, text=lbl, font=("Consolas", 8),
                    bg=t_now["bg"], fg=fg_col or t_now["text"],
                    activebackground=t_now["accent"], activeforeground="#000000",
                    bd=0, relief="flat", highlightthickness=0, cursor="hand2",
                    anchor="w", padx=10, pady=3,
                    command=lambda: [close_ball_menu(), fn()]
                )
                b.pack(fill=tk.X)

            _add_opt("🚀 Impulsar / Patear", kick_ball)
            _add_opt(f"🪐 Martes persigue: {'ON' if st['chase_martes'] else 'OFF'}", toggle_chase)
            _add_opt("🎨 Cambiar color", next_color)
            tk.Frame(inner, bg=t_now["border"], height=1).pack(fill=tk.X, padx=6, pady=3)
            _add_opt("✕ Guardar pelota", close_ball, fg_col="#ff7b72")

            bm.update_idletasks()
            mw = max(188, bm.winfo_reqwidth())
            mh = bm.winfo_reqheight()
            mx = max(6, min(e.x_root, self.screen_w - mw - 6))
            my = max(6, min(e.y_root, self.screen_h - mh - 42))
            bm.geometry(f"{mw}x{mh}+{mx}+{my}")
            bm.bind("<Escape>", lambda ev: close_ball_menu())
            bm.bind("<FocusOut>", lambda ev: bm.after(80, lambda: close_ball_menu() if (bm.winfo_exists() and bm.focus_get() is None) else None))
            bm.focus_force()

        cv.bind("<ButtonPress-1>", on_press)
        cv.bind("<B1-Motion>", on_motion)
        cv.bind("<ButtonRelease-1>", on_release)
        cv.bind("<Button-3>", on_right_click)
        bw.bind("<Escape>", lambda e: [close_ball_menu(), close_ball()])

        bw._ball_state = st
        bw._ball_kick = kick_ball
        bw._ball_next_color = next_color
        bw._ball_open_menu = on_right_click

        draw_ball()
        bw.geometry(f"{sz}x{sz}+{int(st['x'])}+{int(st['y'])}")

        def tick_ball():
            if not bw.winfo_exists():
                return
            if st["hit_cooldown"] > 0:
                st["hit_cooldown"] -= 1
            if not st["dragging"]:
                grav = 0.16 if getattr(self, "low_grav_active", False) else 0.56
                st["vy"] += grav
                st["x"] += st["vx"]
                st["y"] += st["vy"]
                st["vx"] *= 0.992

                max_x = float(self.screen_w - sz - 4)
                max_y = float(self.screen_h - sz - 44)
                bounced = False
                if st["x"] <= 4.0:
                    st["x"] = 4.0
                    st["vx"] = abs(st["vx"]) * 0.84
                    bounced = True
                elif st["x"] >= max_x:
                    st["x"] = max_x
                    st["vx"] = -abs(st["vx"]) * 0.84
                    bounced = True

                if st["y"] <= 4.0:
                    st["y"] = 4.0
                    st["vy"] = abs(st["vy"]) * 0.82
                    bounced = True
                elif st["y"] >= max_y:
                    st["y"] = max_y
                    if abs(st["vy"]) > 1.8:
                        st["vy"] = -abs(st["vy"]) * 0.80
                        bounced = True
                    else:
                        st["vy"] = 0.0
                        st["vx"] *= 0.94

                if bounced and (abs(st["vx"]) > 4.0 or abs(st["vy"]) > 4.5):
                    try:
                        import winsound
                        winsound.Beep(440, 18)
                    except Exception:
                        pass

                st["angle"] = (st["angle"] + st["vx"] * 2.6) % 360.0
                draw_ball()
                bw.geometry(f"{sz}x{sz}+{int(st['x'])}+{int(st['y'])}")

                # Colisión / interacción con Martes
                mcx = self.pos_x + self.win_w / 2.0
                mcy = self.pos_y + self.win_h / 2.0
                bcx = st["x"] + sz / 2.0
                bcy = st["y"] + sz / 2.0
                dx_b = bcx - mcx
                dy_b = bcy - mcy
                dist_b = math.hypot(dx_b, dy_b)

                if dist_b < 54 and st["hit_cooldown"] == 0 and not self.is_dragging:
                    st["hit_cooldown"] = 18
                    st["vy"] = -max(9.5, abs(st["vy"]) + 4.0)
                    st["vx"] = (6.5 if dx_b >= 0 else -6.5) + random.uniform(-2.0, 2.0)
                    if not self.is_sleeping:
                        self.do_hop(height=-10.0)
                elif st["chase_martes"] and not self.is_dragging and not self.is_sleeping and not self._in_minigame() and dist_b > 58:
                    step = min(3.2, self.speed * 1.45)
                    self.pos_x += (dx_b / dist_b) * step
                    self.pos_y += (dy_b / dist_b) * step * 0.45
                    self._clamp_to_screen()
                    nd = "right" if dx_b >= 0 else "left"
                    if nd != self.current_dir:
                        self.current_dir = nd
                        self._update_sprite_image()
                    self._update_window_pos()

            bw.after(28, tick_ball)

        tick_ball()

    def open_martpedia_window(self):
        """📖 Mart-Pedia (v1.4.1): Mini enciclopedia de bolsillo desbloqueable en la Tienda Secreta (MARTPEDIA)."""
        if hasattr(self, "martpedia_win") and self.martpedia_win and self.martpedia_win.winfo_exists():
            self.martpedia_win.lift()
            self.martpedia_win.focus_force()
            return

        POCKET_ENTRIES = [
            # Espacio
            ("Marte", "Espacio", "Cuarto planeta del sistema solar, famoso por su óxido de hierro rojizo, el volcán Monte Olimpo y, modestia aparte, por inspirar mi nombre."),
            ("Agujero Negro", "Espacio", "Región del espacio con gravedad tan intensa que ni la luz puede escapar una vez cruza su horizonte de sucesos."),
            ("Supernova", "Espacio", "Explosión colosal al final de la vida de una estrella masiva, capaz de brillar más que toda su galaxia y forjar elementos pesados."),
            ("Año Luz", "Espacio", "No mide tiempo sino distancia: es lo que recorre la luz en un año completo, unos 9.46 billones de kilómetros."),
            ("Saturno", "Espacio", "Gigante gaseoso famoso por sus anillos de hielo y roca; su densidad media es menor que la del agua."),
            ("Aurora Boreal", "Espacio", "Cortinas de luz en el cielo polar causadas por partículas del viento solar chocando con el campo magnético terrestre."),
            # Ciencia
            ("Átomo", "Ciencia", "Unidad básica de la materia química: un núcleo de protones y neutrones rodeado por una nube de electrones."),
            ("ADN", "Ciencia", "Molécula en doble hélice que guarda las instrucciones genéticas para construir y hacer funcionar a casi todos los seres vivos."),
            ("Fotosíntesis", "Ciencia", "Proceso con el que las plantas usan luz solar, agua y CO2 para producir su alimento y liberar oxígeno."),
            ("Dinosaurios", "Ciencia", "Dominaron la Tierra más de 160 millones de años hasta el impacto de un asteroide hace 66 millones de años; las aves modernas son sus descendientes."),
            ("Relatividad", "Ciencia", "Teoría de Einstein que mostró que el tiempo y el espacio se curvan con la gravedad y que masa y energía equivalen (E = mc²)."),
            ("Arcoíris", "Ciencia", "Aparece cuando la luz solar entra en gotas de lluvia, se refracta, rebota dentro y se separa en el espectro de colores."),
            # Tech
            ("Python", "Tech", "Lenguaje de programación legible y versátil usado en IA, ciencia de datos, automatización y para darme vida a mí."),
            ("Memoria RAM", "Tech", "El escritorio de trabajo ultrarrápido de tu PC: guarda los programas activos temporalmente y se borra al apagar."),
            ("Shader", "Tech", "Pequeño programa que calcula el color y la iluminación de cada píxel en pantalla, como el cel-shading de mi Mini Jet 3D."),
            ("Pixel Art", "Tech", "Arte digital donde cada píxel se coloca con intención y paletas limitadas, heredando el encanto clásico de las consolas retro."),
            ("Bug", "Tech", "Error en un programa que lo hace comportarse de forma inesperada; el nombre se popularizó tras hallar una polilla real en un relé en 1947."),
            ("Sistema Binario", "Tech", "Usa solo 0 y 1 para representar cualquier número, texto o imagen, encajando perfecto con circuitos eléctricos."),
            # Juegos
            ("Easter Egg", "Juegos", "Secreto o guiño escondido por los desarrolladores para los jugadores curiosos, como los códigos de mi Radio Espacial."),
            ("Sprite", "Juegos", "Imagen 2D de un personaje u objeto; un spritesheet reúne varios frames en una sola hoja para animarlo."),
            ("Chiptune", "Juegos", "Música retro creada con ondas simples (cuadrada, triangular, ruido) como las de los chips de sonido clásicos."),
            ("Speedrun", "Juegos", "Completar un videojuego en el menor tiempo posible dominando rutas óptimas, reflejos y mecánicas avanzadas."),
            ("Minecraft", "Juegos", "Juego sandbox de bloques donde puedes explorar, sobrevivir, construir mundos infinitos y crear circuitos con redstone."),
            ("Terraria", "Juegos", "Aventura sandbox 2D llena de exploración subterránea, jefes épicos, construcción y cientos de objetos y biomas."),
            # Animales
            ("Ajolote", "Animales", "Anfibio mexicano fascinante que conserva rasgos juveniles toda su vida y puede regenerar extremidades, cola y hasta partes del corazón."),
            ("Pulpo", "Animales", "Tiene tres corazones, sangre azul con cobre y una inteligencia asombrosa para camuflarse y resolver acertijos."),
            ("Tardígrado", "Animales", "Animal microscópico («oso de agua») casi indestructible, capaz de sobrevivir a radiación, frío extremo y el vacío espacial."),
            ("Pato", "Animales", "Sus plumas son impermeables gracias a un aceite natural y sus patas palmeadas lo vuelven un nadador experto. ¡Cuac elegante!"),
            ("Colibrí", "Animales", "Bate sus alas docenas de veces por segundo y es la única ave capaz de volar sostenidamente hacia atrás."),
            ("Búho", "Animales", "Puede girar la cabeza hasta 270° y sus plumas especiales amortiguan el aire para volar casi en silencio absoluto."),
            # Curiosidades
            ("Origami Espacial", "Curio.", "El arte japonés de doblar papel inspiró el diseño de paneles solares plegables que se despliegan en satélites reales."),
            ("Número Pi", "Curio.", "π ≈ 3.14159... es la relación entre la circunferencia de un círculo y su diámetro; sus decimales nunca terminan ni se repiten."),
            ("Ajedrez", "Curio.", "Juego milenario de estrategia con más posiciones posibles que átomos estimados en el universo observable."),
            ("Café", "Curio.", "Su cafeína bloquea temporalmente la adenosina para darte alerta, aunque conviene no pasarse como en mi modo COFFEEOVER."),
            ("Regla 20-20-20", "Curio.", "Para descansar la vista frente a la PC: cada 20 minutos mira algo a 6 metros de distancia durante 20 segundos."),
            ("Técnica Pomodoro", "Curio.", "Divide el estudio o trabajo en bloques de 25 minutos de foco total y 5 minutos de pausa para rendir sin agotarte."),
        ]

        theme = PALETTE_THEMES[self.current_palette]
        mw = tk.Toplevel(self.root)
        self.martpedia_win = mw
        mw.title("Mart-Pedia — Mini Enciclopedia")
        mw.attributes("-topmost", True)
        mw.overrideredirect(True)
        mw.config(bg="#ffd54f")

        pw, ph = 472, 424
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        mw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            mw._dx, mw._dy = e.x, e.y
        def do_drag(e):
            mw.geometry(f"+{mw.winfo_x() + e.x - mw._dx}+{mw.winfo_y() + e.y - mw._dy}")

        inner = tk.Frame(mw, bg=theme["bg"])
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text=f"📖 MART-PEDIA — EDICIÓN BOLSILLO ({len(POCKET_ENTRIES)} fichas)",
                      font=("Consolas", 8, "bold"), fg="#ffd54f", bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: mw.destroy())

        # Barra de categorías
        cat_f = tk.Frame(inner, bg=theme["bg"])
        cat_f.pack(fill=tk.X, padx=10, pady=(0, 4))
        cur_cat = {"v": "Todo"}
        cat_btns = {}

        # Buscador rápido + botón Dato al azar
        srch_f = tk.Frame(inner, bg=theme["bg"])
        srch_f.pack(fill=tk.X, padx=10, pady=(0, 5))
        q_var = tk.StringVar()
        tk.Label(srch_f, text="🔍", font=("Consolas", 9), fg=theme["accent"], bg=theme["bg"]).pack(side=tk.LEFT)
        q_ent = tk.Entry(srch_f, textvariable=q_var, font=("Consolas", 8),
                         bg=theme["input_bg"], fg=theme["text"], insertbackground=theme["accent"], bd=1, relief="solid")
        q_ent.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 6))

        # Cuerpo dividido: lista izquierda + ficha derecha
        pane = tk.Frame(inner, bg=theme["bg"])
        pane.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 4))
        lb = tk.Listbox(pane, width=20, font=("Consolas", 8), bg=theme["input_bg"], fg=theme["text"],
                        selectbackground="#ffd54f", selectforeground="#000000", bd=1, relief="solid")
        lb.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 6))

        card = tk.Frame(pane, bg=theme["input_bg"], bd=1, relief="solid", padx=8, pady=8)
        card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        c_cat = tk.Label(card, text="", font=("Consolas", 7, "bold"), fg="#58d5ff", bg=theme["input_bg"], anchor="w")
        c_cat.pack(fill=tk.X)
        c_title = tk.Label(card, text="", font=("Consolas", 11, "bold"), fg="#ffd54f", bg=theme["input_bg"], anchor="w")
        c_title.pack(fill=tk.X, pady=(2, 6))
        c_body = tk.Label(card, text="", font=("Consolas", 8), fg=theme["text"], bg=theme["input_bg"],
                          wraplength=255, justify=tk.LEFT, anchor="nw")
        c_body.pack(fill=tk.BOTH, expand=True)

        filtered = {"items": list(POCKET_ENTRIES)}

        def show_entry(item):
            t_s, cat_s, ans_s = item
            c_cat.config(text=f"CATEGORÍA: {cat_s.upper()}")
            c_title.config(text=t_s)
            c_body.config(text=ans_s)

        def refresh_list(*_):
            q = q_var.get().strip().lower()
            cat = cur_cat["v"]
            res = []
            for it in POCKET_ENTRIES:
                if cat != "Todo" and it[1] != cat:
                    continue
                if q and (q not in it[0].lower() and q not in it[2].lower() and q not in it[1].lower()):
                    continue
                res.append(it)
            filtered["items"] = res
            lb.delete(0, tk.END)
            for it in res:
                lb.insert(tk.END, it[0])
            if res:
                lb.selection_set(0)
                show_entry(res[0])
            else:
                c_cat.config(text="SIN RESULTADOS")
                c_title.config(text="—")
                c_body.config(text="No encontré ese tema en la edición de bolsillo.")

        def on_select(evt=None):
            sel = lb.curselection()
            if sel and sel[0] < len(filtered["items"]):
                show_entry(filtered["items"][sel[0]])

        lb.bind("<<ListboxSelect>>", on_select)
        q_var.trace_add("write", refresh_list)

        def pick_random():
            it = random.choice(POCKET_ENTRIES)
            show_entry(it)
            self.do_hop(height=-9.0)
            self.show_speech_bubble(f"📖 {it[0]}: {it[2]}", duration_ms=5200)

        tk.Button(srch_f, text="🎲 Dato al azar", font=("Consolas", 7, "bold"),
                  bg="#ffd54f", fg="#000000", bd=0, cursor="hand2", padx=8, pady=3,
                  command=pick_random).pack(side=tk.RIGHT)

        def set_cat(c_name):
            cur_cat["v"] = c_name
            for k, btn in cat_btns.items():
                sel = (k == c_name)
                btn.config(
                    bg="#ffd54f" if sel else theme["input_bg"],
                    fg="#000000" if sel else theme["text"]
                )
            refresh_list()

        for cname in ("Todo", "Espacio", "Ciencia", "Tech", "Juegos", "Animales", "Curio."):
            b = tk.Button(cat_f, text=cname, font=("Consolas", 6, "bold"),
                          bg=theme["input_bg"], fg=theme["text"], bd=1, relief="solid", cursor="hand2", pady=2, padx=3,
                          command=lambda c=cname: set_cat(c))
            b.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
            cat_btns[cname] = b

        tk.Label(
            inner, text="✨ Edición de Bolsillo — Conectada con el Cerebro IA Local v1.5.0",
            font=("Consolas", 6), fg=theme["border"], bg=theme["bg"]
        ).pack(pady=(0, 6))

        mw._debug_set_cat = set_cat
        mw._debug_random = pick_random
        set_cat("Todo")
        mw.bind("<Escape>", lambda e: mw.destroy())
        mw.focus_force()

    def open_chaseplane_window(self, first_time=False):
        """✈️ Código secreto CHASEPLANE: desbloquea el Avión de Escritorio (RC) en la Tienda Secreta."""
        if hasattr(self, "chaseplane_win") and self.chaseplane_win and self.chaseplane_win.winfo_exists():
            try:
                self.chaseplane_win.destroy()
            except Exception:
                pass

        cw_top = tk.Toplevel(self.root)
        self.chaseplane_win = cw_top
        cw_top.title("CHASEPLANE - Avión RC Desbloqueado")
        cw_top.attributes("-topmost", True)
        cw_top.overrideredirect(True)
        cw_top.config(bg="#58d5ff")

        pw, ph = 396, 306
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        cw_top.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            cw_top._dx, cw_top._dy = e.x, e.y
        def do_drag(e):
            cw_top.geometry(f"+{cw_top.winfo_x() + e.x - cw_top._dx}+{cw_top.winfo_y() + e.y - cw_top._dy}")

        inner = tk.Frame(cw_top, bg="#0d1824")
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg="#0d1824")
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="✈️📡 CHASEPLANE — AVIÓN RC", font=("Consolas", 8, "bold"),
                      fg="#58d5ff", bg="#0d1824")
        tl.pack(side=tk.LEFT)
        for w_d in (top_f, tl):
            w_d.bind("<Button-1>", start_drag)
            w_d.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg="#58d5ff", bg="#0d1824", cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: cw_top.destroy())

        cv = tk.Canvas(inner, width=372, height=136, bg="#07111a", highlightthickness=1, highlightbackground="#2a6f97")
        cv.pack(padx=10, pady=(0, 6))
        # Pista de aterrizaje pixel art
        cv.create_rectangle(14, 96, 358, 122, fill="#1a2530", outline="#2a6f97", width=1)
        for rx in range(28, 344, 34):
            cv.create_rectangle(rx, 107, rx + 18, 111, fill="#ffd54f", outline="")

        plane_path = os.path.join(ASSETS_DIR, "rc_plane.png")
        p_img = None
        if os.path.exists(plane_path):
            try:
                p_img = tk.PhotoImage(file=plane_path, master=self.root)
                cw_top._plane_img = p_img
            except Exception:
                p_img = None
        if p_img:
            plane_item = cv.create_image(60, 56, image=p_img)
        else:
            plane_item = cv.create_text(60, 56, text="✈️", font=("Consolas", 26), fill="#ffd54f")

        d_now = self._load_economy_data()
        sat_now = self._ensure_satellite_fleet(d_now)
        ss_open = bool(sat_now.get("sectstore_unlocked", False)) or bool(DEV_DEBUG)
        msg = (
            "🎉 ¡Código CHASEPLANE descifrado!\n"
            "El «✈️ Avión de Escritorio (Control Remoto)» ya está disponible para comprar en la Tienda Secreta."
            if first_time else
            "✈️ El «Avión de Escritorio (Control Remoto)» ya está desbloqueado en tu Tienda Secreta."
        )
        tk.Label(
            inner, text=msg, font=("Consolas", 7), fg="#e0f4ff", bg="#132638",
            bd=1, relief="solid", padx=8, pady=6, wraplength=360, justify=tk.LEFT, anchor="w"
        ).pack(fill=tk.X, padx=10, pady=(0, 6))

        btn_r = tk.Frame(inner, bg="#0d1824")
        btn_r.pack(fill=tk.X, padx=10, pady=(0, 8))
        if ss_open:
            tk.Button(
                btn_r, text="🛍️ Ir a Tienda Secreta", font=("Consolas", 8, "bold"),
                bg="#ffd54f", fg="#000000", bd=0, cursor="hand2", padx=10, pady=4,
                command=lambda: [cw_top.destroy(), self.open_mart_mart(initial_tab="secret")]
            ).pack(side=tk.LEFT)
        else:
            tk.Label(btn_r, text="🔒 Abre primero la Tienda Secreta (SECTSTORE)",
                     font=("Consolas", 7), fg="#cb97a9", bg="#0d1824").pack(side=tk.LEFT)
        tk.Button(
            btn_r, text="Cerrar", font=("Consolas", 8, "bold"),
            bg="#2a6f97", fg="#ffffff", bd=0, cursor="hand2", padx=12, pady=4,
            command=cw_top.destroy
        ).pack(side=tk.RIGHT)

        p_st = {"x": 50}
        def anim_fly():
            if not cw_top.winfo_exists() or not cv.winfo_exists():
                return
            p_st["x"] = (p_st["x"] + 6) % 410
            cy = 52 + int(math.sin(p_st["x"] * 0.06) * 8)
            cv.coords(plane_item, p_st["x"] - 20, cy)
            cw_top.after(40, anim_fly)
        anim_fly()
        cw_top.bind("<Escape>", lambda e: cw_top.destroy())
        cw_top.focus_force()

    def open_rc_plane_game(self):
        """✈️ Minijuego Avión de Escritorio a Control Remoto (v1.4.0): arranca, acelera/frena, gira 360° y aterriza."""
        for attr in ("rc_plane_win", "rc_hud_win"):
            w_old = getattr(self, attr, None)
            if w_old and w_old.winfo_exists():
                try:
                    w_old.destroy()
                except Exception:
                    pass

        theme = PALETTE_THEMES[self.current_palette]
        trans_col = "#010101"

        # 1. Ventana flotante transparente del avión sobre el escritorio
        pw = tk.Toplevel(self.root)
        self.rc_plane_win = pw
        pw.title("Avión RC - Martes")
        pw.overrideredirect(True)
        pw.attributes("-topmost", True)
        pw.config(bg=trans_col)
        try:
            pw.attributes("-transparentcolor", trans_col)
        except Exception:
            pass

        box = 72
        p_cv = tk.Canvas(pw, width=box, height=box, bg=trans_col, highlightthickness=0)
        p_cv.pack(fill=tk.BOTH, expand=True)

        # Cargar spritesheets 3D prerenderizados del Mini Jet (4 paletas x 36 ángulos x 3 inclinaciones, 60x60)
        sheet_pil_cache = {}
        frame_tk_cache = {}
        fallback_tk = None
        fb_path = os.path.join(ASSETS_DIR, "rc_plane.png")
        if os.path.exists(fb_path):
            try:
                fallback_tk = tk.PhotoImage(file=fb_path, master=self.root)
            except Exception:
                fallback_tk = None

        def _load_sheet_pil(pal_k):
            if pal_k in sheet_pil_cache:
                return sheet_pil_cache[pal_k]
            sp = os.path.join(ASSETS_DIR, f"{pal_k}_rc_plane_sheet.png")
            if not os.path.exists(sp):
                sp = os.path.join(ASSETS_DIR, "marte_rc_plane_sheet.png")
            im_s = None
            if os.path.exists(sp):
                try:
                    from PIL import Image
                    with Image.open(sp) as raw_s:
                        im_s = raw_s.convert("RGBA")
                except Exception:
                    im_s = None
            sheet_pil_cache[pal_k] = im_s
            return im_s

        def get_plane_frame(ang_idx, bank_row=0, pal_key=None):
            pk = pal_key or self.current_palette
            ck = (pk, int(ang_idx) % 36, int(bank_row) % 3)
            if ck in frame_tk_cache:
                return frame_tk_cache[ck]
            sh = _load_sheet_pil(pk)
            if sh is not None:
                try:
                    from PIL import ImageTk
                    fw = sh.width // 36
                    fh = sh.height // 3
                    x0 = ck[1] * fw
                    y0 = ck[2] * fh
                    crop = sh.crop((x0, y0, x0 + fw, y0 + fh))
                    if os.name == "nt":
                        px_s = list(crop.get_flattened_data()) if hasattr(crop, "get_flattened_data") else list(crop.getdata())
                        crop.putdata([(1, 1, 1, 255) if a < 128 else ((8, 8, 8, 255) if (r, g, b) == (1, 1, 1) else (r, g, b, 255)) for r, g, b, a in px_s])
                    ph_img = ImageTk.PhotoImage(crop, master=self.root)
                    frame_tk_cache[ck] = ph_img
                    return ph_img
                except Exception:
                    pass
            return fallback_tk

        init_pal = self.current_palette
        init_img = get_plane_frame(0, bank_row=0, pal_key=init_pal)
        pw._plane_img_ref = init_img
        if init_img is not None:
            plane_item = p_cv.create_image(box // 2, box // 2, image=init_img)
        else:
            plane_item = p_cv.create_polygon(18, 26, 54, 36, 18, 46, 26, 36, fill="#d68e49", outline="#1e0f0a", width=2)
        shadow_item = p_cv.create_oval(20, 54, 52, 62, fill="#1a1a24", outline="", state="normal")
        p_cv.tag_lower(shadow_item)

        state = {
            "x": float(max(40, min(self.pos_x - 90, self.screen_w - box - 40))),
            "y": float(max(40, min(self.pos_y + 30, self.screen_h - box - 60))),
            "angle": 0.0,       # grados (0=derecha, 90=abajo, 180=izquierda, 270=arriba)
            "speed": 0.0,       # 0.0 .. 11.0 px/frame
            "max_speed": 11.0,
            "mode": "parked",   # parked | takeoff | flying | landing
            "altitude": 0.0,    # 0.0 (suelo) .. 1.0 (en vuelo)
            "keys": set(),
            "chase_martes": False,
            "last_frame_key": (init_pal, 0, 0),
            "tick": 0,
        }
        pw.geometry(f"{box}x{box}+{int(state['x'])}+{int(state['y'])}")

        # 2. Control Remoto HUD flotante (captura teclado y permite botones clicables)
        hud = tk.Toplevel(self.root)
        self.rc_hud_win = hud
        hud.title("Control Remoto — Avión RC")
        hud.attributes("-topmost", True)
        hud.overrideredirect(True)
        hud.config(bg="#58d5ff")

        hw, hh = 286, 224
        hx = max(12, min(int(self.pos_x + self.win_w + 16), self.screen_w - hw - 12))
        hy = max(12, min(int(self.pos_y - 40), self.screen_h - hh - 40))
        hud.geometry(f"{hw}x{hh}+{hx}+{hy}")

        def h_start_drag(e):
            hud._dx, hud._dy = e.x, e.y
        def h_do_drag(e):
            nx = max(6, min(hud.winfo_x() + e.x - hud._dx, self.screen_w - hw - 6))
            ny = max(6, min(hud.winfo_y() + e.y - hud._dy, self.screen_h - hh - 6))
            hud.geometry(f"+{nx}+{ny}")

        def close_all():
            for w_c in (pw, hud):
                if w_c and w_c.winfo_exists():
                    try:
                        w_c.destroy()
                    except Exception:
                        pass
            self.rc_plane_win = None
            self.rc_hud_win = None

        inner = tk.Frame(hud, bg=theme["bg"])
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=8, pady=(6, 4))
        tl = tk.Label(top_f, text="🕹️ CONTROL REMOTO — AVIÓN RC", font=("Consolas", 8, "bold"),
                      fg="#58d5ff", bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", h_start_drag)
            wd.bind("<B1-Motion>", h_do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg="#ff7b72", bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: close_all())

        # Telemetría en vivo
        tel_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        tel_f.pack(fill=tk.X, padx=8, pady=(0, 6))
        status_lbl = tk.Label(tel_f, text="ESTADO: 🅿️ APAGADO", font=("Consolas", 8, "bold"),
                              fg="#ffd54f", bg=theme["input_bg"], anchor="w")
        status_lbl.pack(fill=tk.X, padx=6, pady=(4, 1))
        speed_lbl = tk.Label(tel_f, text="VELOCIDAD: 0%   |   RUMBO: 0°", font=("Consolas", 7),
                             fg=theme["text"], bg=theme["input_bg"], anchor="w")
        speed_lbl.pack(fill=tk.X, padx=6, pady=(0, 2))
        bar_cv = tk.Canvas(tel_f, width=250, height=10, bg="#0b141e", highlightthickness=0)
        bar_cv.pack(padx=6, pady=(0, 5))
        bar_fill = bar_cv.create_rectangle(0, 0, 0, 10, fill="#58ff8a", outline="")

        def toggle_engine():
            m = state["mode"]
            if m in ("parked", "landing"):
                state["mode"] = "takeoff"
                if state["speed"] < 2.2:
                    state["speed"] = 2.2
            else:
                state["mode"] = "landing"
            hud.focus_force()

        def toggle_chase():
            state["chase_martes"] = not state["chase_martes"]
            chase_btn.config(
                bg="#58ff8a" if state["chase_martes"] else theme["input_bg"],
                fg="#000000" if state["chase_martes"] else theme["text"]
            )
            hud.focus_force()

        # Botones interactivos (también sirven con ratón)
        row_a = tk.Frame(inner, bg=theme["bg"])
        row_a.pack(fill=tk.X, padx=8, pady=(0, 4))
        eng_btn = tk.Button(row_a, text="🚀 Arrancar / Aterrizar [Espacio]", font=("Consolas", 7, "bold"),
                            bg="#58d5ff", fg="#07131b", bd=0, cursor="hand2", pady=4, command=toggle_engine)
        eng_btn.pack(fill=tk.X)

        row_b = tk.Frame(inner, bg=theme["bg"])
        row_b.pack(fill=tk.X, padx=8, pady=(0, 4))
        def _bind_hold(btn, key_name):
            btn.bind("<ButtonPress-1>", lambda e: state["keys"].add(key_name))
            btn.bind("<ButtonRelease-1>", lambda e: state["keys"].discard(key_name))
        for txt_b, kn in (("⬅️ A", "left"), ("⬆️ W+", "up"), ("⬇️ S-", "down"), ("➡️ D", "right")):
            b_ctl = tk.Button(row_b, text=txt_b, font=("Consolas", 7, "bold"),
                              bg=theme["input_bg"], fg=theme["text"], bd=1, relief="solid", cursor="hand2", pady=3)
            b_ctl.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
            _bind_hold(b_ctl, kn)

        row_c = tk.Frame(inner, bg=theme["bg"])
        row_c.pack(fill=tk.X, padx=8, pady=(0, 4))
        chase_btn = tk.Button(row_c, text="🪐 Martes persigue", font=("Consolas", 7, "bold"),
                              bg=theme["input_bg"], fg=theme["text"], bd=1, relief="solid", cursor="hand2", pady=2,
                              command=toggle_chase)
        chase_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 3))
        tk.Button(row_c, text="✕ Guardar", font=("Consolas", 7, "bold"),
                  bg="#3a1654", fg="#ffd54f", bd=0, cursor="hand2", padx=10, pady=3,
                  command=close_all).pack(side=tk.RIGHT)

        tk.Label(
            inner, text="[Espacio] Motor · [W/S] Vel · [A/D] Girar",
            font=("Consolas", 6), fg=theme["border"], bg=theme["bg"]
        ).pack(pady=(0, 4))

        # Bindings de teclado (en HUD y en el avión)
        KEY_MAP = {
            "w": "up", "up": "up",
            "s": "down", "down": "down",
            "a": "left", "left": "left",
            "d": "right", "right": "right",
        }
        def on_key_down(e):
            ks = (e.keysym or "").lower()
            if ks in ("space", "e", "return"):
                toggle_engine()
                return
            if ks == "escape":
                close_all()
                return
            if ks in KEY_MAP:
                state["keys"].add(KEY_MAP[ks])

        def on_key_up(e):
            ks = (e.keysym or "").lower()
            if ks in KEY_MAP:
                state["keys"].discard(KEY_MAP[ks])

        for w_k in (hud, pw):
            w_k.bind("<KeyPress>", on_key_down)
            w_k.bind("<KeyRelease>", on_key_up)

        # Exponer helpers para pruebas/debug
        hud._rc_state = state
        hud._rc_toggle_engine = toggle_engine

        def tick_plane():
            if not pw.winfo_exists() or not hud.winfo_exists():
                return
            state["tick"] += 1
            keys = state["keys"]
            mode = state["mode"]

            if mode == "takeoff":
                state["speed"] = min(state["max_speed"], state["speed"] + 0.18)
                state["altitude"] = min(1.0, state["altitude"] + 0.04)
                if state["altitude"] >= 1.0 and state["speed"] >= 4.2:
                    state["mode"] = "flying"
            elif mode == "flying":
                if "up" in keys:
                    state["speed"] = min(state["max_speed"], state["speed"] + 0.28)
                if "down" in keys:
                    state["speed"] = max(1.8, state["speed"] - 0.28)
                if "left" in keys:
                    state["angle"] = (state["angle"] - 5.5) % 360.0
                if "right" in keys:
                    state["angle"] = (state["angle"] + 5.5) % 360.0
            elif mode == "landing":
                state["speed"] = max(0.0, state["speed"] - 0.22)
                state["altitude"] = max(0.0, state["altitude"] - 0.045)
                if "left" in keys and state["speed"] > 0.6:
                    state["angle"] = (state["angle"] - 3.0) % 360.0
                if "right" in keys and state["speed"] > 0.6:
                    state["angle"] = (state["angle"] + 3.0) % 360.0
                if state["speed"] <= 0.05 and state["altitude"] <= 0.02:
                    state["speed"] = 0.0
                    state["altitude"] = 0.0
                    state["mode"] = "parked"
            else:
                # En suelo apagado: permite orientar el morro suavemente si gira
                if "left" in keys:
                    state["angle"] = (state["angle"] - 3.5) % 360.0
                if "right" in keys:
                    state["angle"] = (state["angle"] + 3.5) % 360.0

            # Avanzar según rumbo y velocidad (con wrap suave en bordes del escritorio)
            if state["speed"] > 0.01:
                rad = math.radians(state["angle"])
                state["x"] += math.cos(rad) * state["speed"]
                state["y"] += math.sin(rad) * state["speed"]
                if state["x"] < -box + 12:
                    state["x"] = float(self.screen_w - 12)
                elif state["x"] > self.screen_w - 12:
                    state["x"] = float(-box + 12)
                if state["y"] < -box + 12:
                    state["y"] = float(self.screen_h - 40)
                elif state["y"] > self.screen_h - 40:
                    state["y"] = float(-box + 12)

            # Actualizar sprite 3D prerenderizado según paleta activa, rumbo (36 ángulos) e inclinación (bank)
            ang_idx = int(round(state["angle"] / 10.0)) % 36
            if state["speed"] > 0.6 and state["mode"] in ("takeoff", "flying", "landing"):
                bank_row = 1 if "left" in keys else (2 if "right" in keys else 0)
            else:
                bank_row = 0
            pal_now = self.current_palette
            frame_key = (pal_now, ang_idx, bank_row)
            if frame_key != state["last_frame_key"]:
                state["last_frame_key"] = frame_key
                new_im = get_plane_frame(ang_idx, bank_row=bank_row, pal_key=pal_now)
                if new_im is not None:
                    pw._plane_img_ref = new_im
                    p_cv.itemconfig(plane_item, image=new_im)

            # Sombra en suelo vs vuelo
            alt = state["altitude"]
            if alt > 0.05:
                p_cv.itemconfig(shadow_item, state="hidden" if alt > 0.65 else "normal")
                p_cv.coords(plane_item, box // 2, int(box // 2 - alt * 6))
            else:
                p_cv.itemconfig(shadow_item, state="normal")
                p_cv.coords(plane_item, box // 2, box // 2 + 2)

            pw.geometry(f"{box}x{box}+{int(round(state['x']))}+{int(round(state['y']))}")

            # Modo opcional: Martes persigue suavemente al avión
            if state["chase_martes"] and state["mode"] in ("takeoff", "flying"):
                dx_m = (state["x"] + box / 2.0) - (self.pos_x + self.win_w / 2.0)
                dy_m = (state["y"] + box / 2.0) - (self.pos_y + self.win_h / 2.0)
                dist_m = math.hypot(dx_m, dy_m)
                if dist_m > 48:
                    step = min(4.0, dist_m * 0.06)
                    self.pos_x = max(0.0, min(self.pos_x + (dx_m / dist_m) * step, float(self.screen_w - self.win_w)))
                    self.pos_y = max(0.0, min(self.pos_y + (dy_m / dist_m) * step, float(self.screen_h - self.win_h)))
                    try:
                        self.root.geometry(f"+{int(self.pos_x)}+{int(self.pos_y)}")
                    except Exception:
                        pass

            # Actualizar telemetría del HUD
            pct = int(round((state["speed"] / state["max_speed"]) * 100))
            mode_names = {
                "parked": ("🅿️ APAGADO", "#ffd54f"),
                "takeoff": ("🛫 DESPEGANDO...", "#58d5ff"),
                "flying": ("✈️ VOLANDO", "#58ff8a"),
                "landing": ("🛬 ATERRIZANDO...", "#ff9e44"),
            }
            m_txt, m_col = mode_names.get(state["mode"], ("✈️", "#58ff8a"))
            status_lbl.config(text=f"ESTADO: {m_txt}", fg=m_col)
            speed_lbl.config(text=f"VELOCIDAD: {pct}%   |   RUMBO: {int(state['angle']) % 360}°")
            bar_cv.coords(bar_fill, 0, 0, int(250 * pct / 100), 10)
            bar_cv.itemconfig(bar_fill, fill="#ff7b72" if pct >= 85 else ("#58ff8a" if pct > 0 else "#445566"))

            hud.after(33, tick_plane)

        hud._rc_tick = tick_plane
        tick_plane()
        hud.focus_force()

    def open_cozybuddy_window(self, first_time=False):
        """🧸 Código secreto COZYBUDDY: camita anticipada del futuro Modo Peluche Acompañante (v1.3.5) — en v1.3.3 otorga +50 🪙."""
        if hasattr(self, "cozybuddy_win") and self.cozybuddy_win and self.cozybuddy_win.winfo_exists():
            try:
                self.cozybuddy_win.destroy()
            except Exception:
                pass

        bw = tk.Toplevel(self.root)
        self.cozybuddy_win = bw
        bw.title("COZYBUDDY - Camita del Peluche")
        bw.attributes("-topmost", True)
        bw.overrideredirect(True)
        bw.config(bg="#ffd54f")

        pw, ph = 396, 326
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        bw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            bw._dx, bw._dy = e.x, e.y
        def do_drag(e):
            bw.geometry(f"+{bw.winfo_x() + e.x - bw._dx}+{bw.winfo_y() + e.y - bw._dy}")

        inner = tk.Frame(bw, bg="#1e1424")
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg="#1e1424")
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🧸🛏️ COZYBUDDY — CAMITA DEL PELUCHE", font=("Consolas", 8, "bold"),
                      fg="#ffd54f", bg="#1e1424")
        tl.pack(side=tk.LEFT)
        for w_d in (top_f, tl):
            w_d.bind("<Button-1>", start_drag)
            w_d.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg="#cb97a9", bg="#1e1424", cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: bw.destroy())

        cw, ch = 372, 162
        cv = tk.Canvas(inner, width=cw, height=ch, bg="#120c18", highlightthickness=1, highlightbackground="#b87d4b")
        cv.pack(padx=10, pady=(0, 6))

        # Estrellitas suaves de fondo
        for sx, sy in ((32, 24), (78, 38), (298, 28), (336, 46), (144, 22), (242, 34)):
            cv.create_rectangle(sx, sy, sx + 3, sy + 3, fill="#ffd54f", outline="")

        # Camita de peluche real hecha en Martes Pixel Studio (assets/cama_de_peluche.png, 80x80 -> 160x160)
        bed_path = os.path.join(ASSETS_DIR, "cama_de_peluche.png")
        bed_photo = None
        if os.path.exists(bed_path):
            try:
                raw_bed = tk.PhotoImage(file=bed_path)
                bed_photo = raw_bed.zoom(2, 2)
                bw._bed_raw = raw_bed
                bw._bed_photo = bed_photo
            except Exception:
                bed_photo = None
        if bed_photo is not None:
            cv.create_image(186, -28, image=bed_photo, anchor="n")
        else:
            cv.create_rectangle(106, 92, 266, 118, fill="#2a6f97", outline="#07131b", width=2)
            cv.create_rectangle(120, 86, 252, 102, fill="#61a5c2", outline="#1c445c", width=1)
        # Silueta interrogación de tu futuro peluche
        cv.create_text(186, 56, text="?", font=("Consolas", 22, "bold"), fill="#ffd54f")
        zzz_id = cv.create_text(268, 46, text="Zzz", font=("Consolas", 9, "bold"), fill="#96d2eb")

        badge_bg = cv.create_rectangle(86, 130, 286, 152, fill="#1e1424", outline="#58ff8a", width=1)
        badge_txt = cv.create_text(
            186, 141,
            text="🛏️ CAMITA GUARDADA (v1.3.5)",
            font=("Consolas", 7, "bold"), fill="#58ff8a"
        )

        reward_txt = (
            "🎉 ¡Código COZYBUDDY descifrado! Recibiste +50 🪙.\n"
            "En la v1.3.5 tu peluche podrá ir a su cama a descansar o cambiarse desde tu registro local."
            if first_time else
            "🛏️ Ya tienes la camita del peluche guardada (+50 🪙 ya cobrados).\n"
            "En la v1.3.5 podrás guardar y cargar peluches desde tu registro local en el PC."
        )
        tk.Label(
            inner, text=reward_txt,
            font=("Consolas", 7), fg="#fff2dc", bg="#2c1d33",
            bd=1, relief="solid", padx=8, pady=6, wraplength=360, justify=tk.LEFT, anchor="w"
        ).pack(fill=tk.X, padx=10, pady=(0, 6))

        tk.Label(
            inner, text="🧸 ¡Camita independiente lista! Clic derecho sobre ella.",
            font=("Consolas", 7, "bold"), fg="#ffd54f", bg="#1e1424"
        ).pack(anchor="w", padx=12, pady=(0, 4))

        btn_row = tk.Frame(inner, bg="#1e1424")
        btn_row.pack(fill=tk.X, padx=10, pady=(0, 8))
        tk.Button(
            btn_row, text="🛏️ Colocar Camita", font=("Consolas", 8, "bold"),
            bg="#61a5c2", fg="#07131b", bd=0, cursor="hand2", padx=10, pady=4,
            command=lambda: [self.show_plush_bed(force_enable=True), bw.destroy()]
        ).pack(side=tk.LEFT)
        tk.Button(
            btn_row, text="Cerrar", font=("Consolas", 8, "bold"),
            bg="#ffd54f", fg="#000000", bd=0, cursor="hand2", padx=12, pady=4,
            command=bw.destroy
        ).pack(side=tk.RIGHT)

        b_st = {"tick": 0}
        def anim_bed():
            if not bw.winfo_exists() or not cv.winfo_exists():
                return
            b_st["tick"] += 1
            on = (b_st["tick"] % 2 == 0)
            cv.itemconfig(badge_bg, outline="#58ff8a" if on else "#ffd54f")
            cv.itemconfig(badge_txt, fill="#58ff8a" if on else "#ffd54f")
            cv.move(zzz_id, 0, -3 if on else 3)
            bw.after(520, anim_bed)

        anim_bed()
        bw.bind("<Escape>", lambda e: bw.destroy())
        bw.focus_force()

    # ----------------------------------------------------
    # MODO PELUCHE ACOMPAÑANTE + CAMITA INDEPENDIENTE + REGISTRO LOCAL (v1.3.5)
    # ----------------------------------------------------
    def _get_plush_dir(self):
        p_dir = os.path.join(DATA_DIR, "peluches")
        try:
            os.makedirs(p_dir, exist_ok=True)
        except Exception:
            pass
        return p_dir

    def _get_plush_registry_path(self):
        return os.path.join(DATA_DIR, "martes_peluches.json")

    def _load_plush_registry(self):
        defaults = {
            "active_id": None,
            "enabled": True,
            "bed_visible": False,
            "resting_in_bed": False,
            "move_mode": "saltar",
            "size_px": 64,
            "follow_delay": 0.14,
            "entries": [],
        }
        p = self._get_plush_registry_path()
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    defaults.update(data)
            except Exception:
                pass
        if not isinstance(defaults.get("entries"), list):
            defaults["entries"] = []
        if defaults.get("move_mode") not in ("saltar", "flotar", "deslizar"):
            defaults["move_mode"] = "saltar"
        if defaults.get("size_px") not in (48, 64, 82):
            defaults["size_px"] = 64
        # Si active_id no existe en entries, elegir primero o None
        valid_ids = {e.get("id") for e in defaults["entries"] if isinstance(e, dict)}
        if defaults.get("active_id") not in valid_ids:
            defaults["active_id"] = defaults["entries"][0]["id"] if defaults["entries"] else None
        return defaults

    def _save_plush_registry(self, reg):
        p = self._get_plush_registry_path()
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(reg, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _get_active_plush_entry(self, reg=None):
        if reg is None:
            reg = self._load_plush_registry()
        aid = reg.get("active_id")
        if not aid:
            return None
        for e in reg.get("entries", []):
            if e.get("id") == aid:
                return e
        return None

    def _sanitize_rgba_for_tk(self, im):
        """Evita #010101 visible (transparencia Windows) y limpia alfa muy bajo."""
        im = im.convert("RGBA")
        px_data = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
        out = []
        for r, g, b, a in px_data:
            if a < 24:
                out.append((0, 0, 0, 0))
            elif r == 1 and g == 1 and b == 1:
                out.append((8, 8, 8, a))
            else:
                out.append((r, g, b, a))
        im.putdata(out)
        return im

    def _import_plush_image(self, src_path, name=None):
        """Copia y normaliza una imagen al registro local peluches/ en el PC."""
        import shutil
        if not src_path or not os.path.exists(src_path):
            return None, "No se encontró el archivo seleccionado."
        base = os.path.splitext(os.path.basename(src_path))[0].strip() or "Peluche"
        clean_name = (name or base).strip()[:24] or "Peluche"
        pid = f"p_{int(time.time() * 1000)}_{random.randint(10, 99)}"
        dest_file = f"{pid}.png"
        dest_path = os.path.join(self._get_plush_dir(), dest_file)
        try:
            from PIL import Image
            with Image.open(src_path) as raw_im:
                im = self._sanitize_rgba_for_tk(raw_im)
                bbox = im.getbbox()
                if bbox:
                    pad = 2
                    l = max(0, bbox[0] - pad)
                    t = max(0, bbox[1] - pad)
                    r = min(im.width, bbox[2] + pad)
                    b = min(im.height, bbox[3] + pad)
                    im = im.crop((l, t, r, b))
                if max(im.width, im.height) > 256:
                    im.thumbnail((256, 256), Image.Resampling.LANCZOS)
                im.save(dest_path, "PNG")
        except ImportError:
            ext = os.path.splitext(src_path)[1].lower()
            if ext != ".png":
                return None, "Para JPG/WEBP instala Pillow (pip install pillow) o usa una imagen .PNG."
            shutil.copy2(src_path, dest_path)
        except Exception as exc:
            return None, f"No se pudo cargar la imagen: {exc}"

        reg = self._load_plush_registry()
        entry = {
            "id": pid,
            "name": clean_name,
            "file": dest_file,
            "orig_name": os.path.basename(src_path),
            "added_at": int(time.time()),
        }
        reg.setdefault("entries", []).append(entry)
        reg["active_id"] = pid
        reg["enabled"] = True
        self._save_plush_registry(reg)
        if hasattr(self, "_plush_img_cache"):
            self._plush_img_cache.clear()
        self._sync_plush_companion()
        return entry, None

    def _get_plush_photo(self, entry, size_px=64, flipped=False):
        """Devuelve (PhotoImage, w, h) escalado proporcionalmente y volteado opcionalmente."""
        if not entry:
            return None, 0, 0
        cache = getattr(self, "_plush_img_cache", None)
        if cache is None:
            cache = {}
            self._plush_img_cache = cache
        key = (entry.get("id"), int(size_px), bool(flipped))
        if key in cache:
            return cache[key]
        img_path = os.path.join(self._get_plush_dir(), entry.get("file", ""))
        if not os.path.exists(img_path):
            return None, 0, 0
        photo = None
        pw, ph = 0, 0
        try:
            from PIL import Image, ImageTk
            with Image.open(img_path) as raw_im:
                im = self._sanitize_rgba_for_tk(raw_im)
                if flipped:
                    im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                im.thumbnail((int(size_px), int(size_px)), Image.Resampling.LANCZOS)
                # En Windows, componer sobre #010101 para transparencia limpia sin halos
                if os.name == "nt":
                    bg = Image.new("RGBA", im.size, (1, 1, 1, 255))
                    px_s = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
                    comp = []
                    for r, g, b, a in px_s:
                        if a < 128:
                            comp.append((1, 1, 1, 255))
                        elif r == 1 and g == 1 and b == 1:
                            comp.append((8, 8, 8, 255))
                        else:
                            comp.append((r, g, b, 255))
                    bg.putdata(comp)
                    im_final = bg
                else:
                    im_final = im
                pw, ph = im_final.size
                photo = ImageTk.PhotoImage(im_final, master=self.root)
        except ImportError:
            try:
                raw_tk = tk.PhotoImage(file=img_path, master=self.root)
                max_d = max(raw_tk.width(), raw_tk.height())
                if max_d > size_px:
                    fac = max(1, int(math.ceil(max_d / float(size_px))))
                    raw_tk = raw_tk.subsample(fac, fac)
                photo = raw_tk
                pw, ph = photo.width(), photo.height()
            except Exception:
                return None, 0, 0
        except Exception:
            return None, 0, 0
        cache[key] = (photo, pw, ph)
        return photo, pw, ph

    def _get_plush_bed_photo(self, scale=1):
        """Carga assets/cama_de_peluche.png recortada a la camita real (80x25)."""
        bed_path = os.path.join(ASSETS_DIR, "cama_de_peluche.png")
        if not os.path.exists(bed_path):
            return None, 0, 0
        try:
            from PIL import Image, ImageTk
            with Image.open(bed_path) as im:
                im = self._sanitize_rgba_for_tk(im)
                bbox = im.getbbox()
                if bbox:
                    im = im.crop(bbox)
                if scale != 1:
                    im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.Resampling.NEAREST)
                if os.name == "nt":
                    px_s = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
                    im.putdata([(1, 1, 1, 255) if a < 128 else (r, g, b, 255) for r, g, b, a in px_s])
                return ImageTk.PhotoImage(im, master=self.root), im.width, im.height
        except Exception:
            try:
                raw = tk.PhotoImage(file=bed_path, master=self.root)
                return raw, raw.width(), raw.height()
            except Exception:
                return None, 0, 0

    def show_plush_bed(self, force_enable=False):
        """Muestra la camita de peluche independiente en el escritorio (y opcionalmente activa el registro)."""
        if force_enable:
            self._plush_bed_force_unlocked = True
        reg = self._load_plush_registry()
        reg["bed_visible"] = True
        if force_enable:
            reg["enabled"] = True
        self._save_plush_registry(reg)
        self._sync_plush_bed(force_show=force_enable)
        self._sync_plush_companion()

    def _hide_plush_bed(self):
        reg = self._load_plush_registry()
        reg["bed_visible"] = False
        self._save_plush_registry(reg)
        self._sync_plush_bed()

    def _set_plush_option(self, key, val, notify_msg=None):
        reg = self._load_plush_registry()
        reg[key] = val
        self._save_plush_registry(reg)
        if key == "size_px" and hasattr(self, "_plush_img_cache"):
            self._plush_img_cache.clear()
        self._sync_plush_bed()
        self._sync_plush_companion()
        if notify_msg:
            self.show_speech_bubble(notify_msg, duration_ms=2300)

    def _build_plush_context_menu(self, parent_win):
        """Menú desplegable de la Camita y del Peluche (exclusivo v1.3.5)."""
        reg = self._load_plush_registry()
        act = self._get_active_plush_entry(reg)
        act_name = act["name"] if act else "Sin peluche"
        m_cfg = dict(tearoff=0, bg="#1a110a", fg="#ffe5cc", activebackground="#61a5c2", activeforeground="#07131b")
        m = tk.Menu(parent_win, **m_cfg)
        m.add_command(label=f"🛏️ Camita · {act_name}", state=tk.DISABLED)
        m.add_separator()

        # 1) Mostrar / guardar peluche
        if act:
            en = bool(reg.get("enabled", True))
            m.add_command(
                label="📦 Guardar peluche" if en else "🧸 Sacar peluche",
                command=lambda: self._set_plush_option("enabled", not en, "🧸 ¡Peluche listo!" if not en else "📦 Peluche guardado en tu registro.")
            )
            resting = bool(reg.get("resting_in_bed", False))
            m.add_command(
                label="🐾 Llamar junto a Martes" if resting else "🛏️ Ir a la cama y descansar",
                command=lambda: self._set_plush_option(
                    "resting_in_bed", not resting,
                    f"🐾 ¡{act_name} sigue a Martes!" if resting else f"🛏️ {act_name} se fue a descansar a su camita."
                )
            )
        else:
            m.add_command(label="➕ Cargar primer peluche...", command=self.open_plush_registry_dialog)

        # 2) Submenú cambiar peluche rápido desde el registro local
        sw_menu = tk.Menu(m, **m_cfg)
        entries = reg.get("entries", [])
        if entries:
            for e in entries:
                eid = e.get("id")
                mark = "✓ " if eid == reg.get("active_id") else "   "
                def _pick(_id=eid, _nm=e.get("name", "Peluche")):
                    r2 = self._load_plush_registry()
                    r2["active_id"] = _id
                    r2["enabled"] = True
                    self._save_plush_registry(r2)
                    self._sync_plush_companion()
                    self.show_speech_bubble(f"🧸 ¡Cambiado a {_nm}!", duration_ms=2200)
                sw_menu.add_command(label=f"{mark}{e.get('name', 'Peluche')}", command=_pick)
            sw_menu.add_separator()
        sw_menu.add_command(label="📂 Gestionar registro...", command=self.open_plush_registry_dialog)
        m.add_cascade(label="🔄 Cambiar peluche", menu=sw_menu)

        m.add_command(label="📂 Registro de peluches (Cargar / Guardar)...", command=self.open_plush_registry_dialog)

        # 3) Movimiento (por defecto: saltar)
        mv_menu = tk.Menu(m, **m_cfg)
        cur_mv = reg.get("move_mode", "saltar")
        for mv_k, mv_lbl in (
            ("saltar", "🦘 Saltar (Por defecto)"),
            ("flotar", "✨ Flotar"),
            ("deslizar", "🛷 Deslizar"),
        ):
            mark = "✓ " if mv_k == cur_mv else "   "
            mv_menu.add_command(
                label=f"{mark}{mv_lbl}",
                command=lambda k=mv_k, l=mv_lbl: self._set_plush_option("move_mode", k, f"🏃 Movimiento: {l}")
            )
        m.add_cascade(label="🏃 Movimiento", menu=mv_menu)

        # 4) Tamaño
        sz_menu = tk.Menu(m, **m_cfg)
        cur_sz = int(reg.get("size_px", 64))
        for sz_v, sz_lbl in ((48, "Pequeño (48 px)"), (64, "Mediano (64 px)"), (82, "Grande (82 px)")):
            mark = "✓ " if sz_v == cur_sz else "   "
            sz_menu.add_command(
                label=f"{mark}{sz_lbl}",
                command=lambda v=sz_v, l=sz_lbl: self._set_plush_option("size_px", v, f"📏 Tamaño: {l}")
            )
        m.add_cascade(label="📏 Tamaño", menu=sz_menu)

        m.add_separator()
        def toggle_pin_bed():
            self.settings["pin_desktop_objects"] = not self.settings.get("pin_desktop_objects", False)
            self._save_settings(self.settings)
            bw_o = getattr(self, "plush_bed_window", None)
            if bw_o and bw_o.winfo_exists():
                self._apply_desktop_pin_mode(bw_o)
            pw_o = getattr(self, "plush_companion_window", None)
            if pw_o and pw_o.winfo_exists():
                self._keep_plush_topmost(pw_o)
        pinned = self.settings.get("pin_desktop_objects", False)
        m.add_command(label=("✓ " if pinned else "   ") + "📌 Fijar objetos en escritorio", command=toggle_pin_bed)
        m.add_command(label="🙈 Ocultar camita", command=self._hide_plush_bed)
        return m

    def _sync_plush_bed(self, force_show=False):
        """Sincroniza la ventana flotante independiente de la Camita de Peluche (igual que el satélite)."""
        d = self._load_economy_data()
        sat = self._ensure_satellite_fleet(d)
        unlocked = bool(sat.get("cozybuddy_unlocked", False)) or force_show or bool(getattr(self, "_plush_bed_force_unlocked", False))
        reg = self._load_plush_registry()
        show = unlocked and bool(reg.get("bed_visible", False))

        existing = getattr(self, "plush_bed_window", None)
        if not show:
            if existing and existing.winfo_exists():
                try:
                    existing.destroy()
                except Exception:
                    pass
            self.plush_bed_window = None
            return

        if existing and existing.winfo_exists():
            self._apply_desktop_pin_mode(existing)
            return

        bw = tk.Toplevel(self.root)
        self.plush_bed_window = bw
        bw.title("Camita de Peluche Martes")
        bw.overrideredirect(True)
        trans_col = "#010101"
        bw.config(bg=trans_col)
        try:
            bw.attributes("-transparentcolor", trans_col)
        except Exception:
            pass

        pw, ph = 92, 52
        bx = self.settings.get("plush_bed_x")
        by = self.settings.get("plush_bed_y")
        if bx is None or by is None:
            bx = max(20, int(self.pos_x - pw - 22))
            by = max(20, int(self.pos_y + self.win_h - ph))
        bx = max(6, min(int(bx), self.screen_w - pw - 6))
        by = max(6, min(int(by), self.screen_h - ph - 36))
        bw.geometry(f"{pw}x{ph}+{bx}+{by}")
        bw._bed_w, bw._bed_h = pw, ph

        cv = tk.Canvas(bw, width=pw, height=ph, bg=trans_col, highlightthickness=0, cursor="hand2")
        cv.pack(fill=tk.BOTH, expand=True)

        bed_photo, bw_img, bh_img = self._get_plush_bed_photo(scale=1)
        bw._bed_photo_ref = bed_photo
        if bed_photo:
            cv.create_image(pw // 2, ph - 2, anchor="s", image=bed_photo)
        else:
            cv.create_rectangle(6, ph - 27, pw - 6, ph - 2, fill="#2a6f97", outline="#07131b", width=2)
        zzz_item = cv.create_text(pw - 18, 12, text="Zzz", font=("Consolas", 8, "bold"), fill="#96d2eb", state="hidden")

        drag_st = {"dx": 0, "dy": 0, "moved": False}
        def start_drag(e):
            drag_st["dx"], drag_st["dy"], drag_st["moved"] = e.x, e.y, False
        def do_drag(e):
            drag_st["moved"] = True
            nx = max(6, min(bw.winfo_x() + e.x - drag_st["dx"], self.screen_w - pw - 6))
            ny = max(6, min(bw.winfo_y() + e.y - drag_st["dy"], self.screen_h - ph - 24))
            bw.geometry(f"+{nx}+{ny}")
        def stop_drag(e):
            if drag_st["moved"]:
                self.settings["plush_bed_x"] = bw.winfo_x()
                self.settings["plush_bed_y"] = bw.winfo_y()
                self._save_settings(self.settings)
                self._apply_desktop_pin_mode(bw)
        def open_menu(e):
            m = self._build_plush_context_menu(bw)
            try:
                m.tk_popup(e.x_root, e.y_root)
            finally:
                m.grab_release()

        cv.bind("<Button-1>", start_drag)
        cv.bind("<B1-Motion>", do_drag)
        cv.bind("<ButtonRelease-1>", stop_drag)
        cv.bind("<Button-3>", open_menu)
        if sys.platform == "darwin":
            cv.bind("<Button-2>", open_menu)
        cv.bind("<Double-Button-1>", lambda e: self.open_plush_registry_dialog())

        self._apply_desktop_pin_mode(bw)

        z_st = {"tick": 0}
        def anim_zzz():
            if not bw.winfo_exists() or not cv.winfo_exists():
                return
            r_now = self._load_plush_registry()
            is_rest = bool(r_now.get("enabled") and self._get_active_plush_entry(r_now) and r_now.get("resting_in_bed"))
            if is_rest:
                z_st["tick"] += 1
                cv.itemconfig(zzz_item, state="normal")
                dy = -3 if (z_st["tick"] % 2 == 0) else 3
                cv.coords(zzz_item, pw - 18, 12 + dy)
            else:
                cv.itemconfig(zzz_item, state="hidden")
            bw.after(550, anim_zzz)
        anim_zzz()

    def _sync_plush_companion(self):
        """Crea, actualiza o destruye la ventana flotante independiente del Peluche Acompañante."""
        reg = self._load_plush_registry()
        entry = self._get_active_plush_entry(reg)
        show = bool(reg.get("enabled", True)) and entry is not None

        existing = getattr(self, "plush_companion_window", None)
        if not show:
            if existing and existing.winfo_exists():
                try:
                    existing.destroy()
                except Exception:
                    pass
            self.plush_companion_window = None
            return

        size_px = int(reg.get("size_px", 64))
        photo, iw, ih = self._get_plush_photo(entry, size_px=size_px, flipped=False)
        if photo is None:
            if existing and existing.winfo_exists():
                try:
                    existing.destroy()
                except Exception:
                    pass
            self.plush_companion_window = None
            return

        cw = max(size_px, iw) + 8
        ch = max(size_px, ih) + 20  # espacio vertical para el arco de salto

        if not existing or not existing.winfo_exists():
            pw_win = tk.Toplevel(self.root)
            self.plush_companion_window = pw_win
            pw_win.title("Peluche Acompañante Martes")
            pw_win.overrideredirect(True)
            trans_col = "#010101"
            pw_win.config(bg=trans_col)
            try:
                pw_win.attributes("-transparentcolor", trans_col)
            except Exception:
                pass
            cv = tk.Canvas(pw_win, width=cw, height=ch, bg=trans_col, highlightthickness=0, cursor="hand2")
            cv.pack(fill=tk.BOTH, expand=True)
            img_item = cv.create_image(cw // 2, ch - 2, anchor="s", image=photo)
            pw_win._cv = cv
            pw_win._img_item = img_item
            pw_win._photo_ref = photo
            pw_win._state = {
                "x": float(self.pos_x - cw - 8),
                "y": float(self.pos_y + self.win_h - ch),
                "flipped": False,
                "phase": 0.0,
                "dragging": False,
                "dx": 0,
                "dy": 0,
                "cw": cw,
                "ch": ch,
                "entry_id": entry.get("id"),
                "size_px": size_px,
            }
            pw_win.geometry(f"{cw}x{ch}+{int(pw_win._state['x'])}+{int(pw_win._state['y'])}")

            def p_start_drag(e):
                pw_win._state["dragging"] = True
                pw_win._state["dx"], pw_win._state["dy"] = e.x, e.y
            def p_do_drag(e):
                nx = max(4, min(pw_win.winfo_x() + e.x - pw_win._state["dx"], self.screen_w - pw_win._state["cw"] - 4))
                ny = max(4, min(pw_win.winfo_y() + e.y - pw_win._state["dy"], self.screen_h - pw_win._state["ch"] - 4))
                pw_win._state["x"], pw_win._state["y"] = float(nx), float(ny)
                pw_win.geometry(f"+{nx}+{ny}")
            def p_stop_drag(e):
                pw_win._state["dragging"] = False
            def p_open_menu(e):
                m = self._build_plush_context_menu(pw_win)
                try:
                    m.tk_popup(e.x_root, e.y_root)
                finally:
                    m.grab_release()
            def p_dbl_click(e):
                r2 = self._load_plush_registry()
                new_rest = not bool(r2.get("resting_in_bed", False))
                r2["resting_in_bed"] = new_rest
                self._save_plush_registry(r2)
                self.show_speech_bubble(
                    f"🛏️ {entry.get('name', 'Peluche')} va a su camita." if new_rest else f"🐾 ¡{entry.get('name', 'Peluche')} vuelve contigo!",
                    duration_ms=2200
                )

            cv.bind("<Button-1>", p_start_drag)
            cv.bind("<B1-Motion>", p_do_drag)
            cv.bind("<ButtonRelease-1>", p_stop_drag)
            cv.bind("<Button-3>", p_open_menu)
            if sys.platform == "darwin":
                cv.bind("<Button-2>", p_open_menu)
            cv.bind("<Double-Button-1>", p_dbl_click)
            self._keep_plush_topmost(pw_win)
            self._tick_plush_companion()
        else:
            st = existing._state
            st["cw"], st["ch"] = cw, ch
            st["entry_id"] = entry.get("id")
            st["size_px"] = size_px
            existing._cv.config(width=cw, height=ch)
            existing.geometry(f"{cw}x{ch}+{int(st['x'])}+{int(st['y'])}")
            p_cur, _, _ = self._get_plush_photo(entry, size_px=size_px, flipped=st["flipped"])
            if p_cur:
                existing._photo_ref = p_cur
                existing._cv.itemconfig(existing._img_item, image=p_cur)
                existing._cv.coords(existing._img_item, cw // 2, ch - 2)
            self._keep_plush_topmost(existing)

    def _keep_plush_topmost(self, win):
        """Mantiene al peluche siempre por encima de las ventanas (igual que Martes), incluso con pin_desktop_objects activo."""
        if not win or not win.winfo_exists():
            return
        try:
            win.attributes("-topmost", True)
            if os.name == "nt":
                user32 = ctypes.windll.user32
                hwnd = user32.GetAncestor(win.winfo_id(), 2) or win.winfo_id()
                # HWND_TOPMOST = -1, SWP_NOSIZE|SWP_NOMOVE|SWP_NOACTIVATE = 0x0013
                user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
        except Exception:
            pass

    def _tick_plush_companion(self):
        """Loop de seguimiento suave con retraso, volteo horizontal y movimiento configurable (saltar/flotar/deslizar)."""
        pw_win = getattr(self, "plush_companion_window", None)
        if not pw_win or not pw_win.winfo_exists():
            return
        st = pw_win._state
        reg = self._load_plush_registry()
        entry = self._get_active_plush_entry(reg)
        if not reg.get("enabled", True) or not entry:
            pw_win.destroy()
            self.plush_companion_window = None
            return

        cw, ch = st["cw"], st["ch"]
        resting = bool(reg.get("resting_in_bed", False))
        bed_w = getattr(self, "plush_bed_window", None)
        if resting and bed_w and bed_w.winfo_exists():
            bx = bed_w.winfo_x()
            by = bed_w.winfo_y()
            bw_s = getattr(bed_w, "_bed_w", 92)
            bh_s = getattr(bed_w, "_bed_h", 52)
            target_x = float(bx + (bw_s - cw) / 2.0)
            target_y = float(by + bh_s - ch - 10)
        else:
            # Seguir ligeramente detrás de Martes con retraso suave
            mart_cx = float(self.pos_x + self.win_w / 2.0)
            offset_x = -62.0 if st["x"] + cw / 2.0 <= mart_cx else 62.0
            target_x = max(4.0, min(mart_cx + offset_x - cw / 2.0, float(self.screen_w - cw - 4)))
            target_y = max(4.0, min(float(self.pos_y + self.win_h - ch), float(self.screen_h - ch - 4)))

        if not st["dragging"]:
            delay = max(0.05, float(reg.get("follow_delay", 0.14)))
            alpha = min(0.35, max(0.08, 0.03 / delay))
            dx = target_x - st["x"]
            dy = target_y - st["y"]
            dist = math.hypot(dx, dy)
            st["x"] += dx * alpha
            st["y"] += dy * alpha

            if abs(dx) > 4.0:
                want_flip = dx < 0
                if want_flip != st["flipped"]:
                    st["flipped"] = want_flip
                    p_new, _, _ = self._get_plush_photo(entry, size_px=st["size_px"], flipped=want_flip)
                    if p_new:
                        pw_win._photo_ref = p_new
                        pw_win._cv.itemconfig(pw_win._img_item, image=p_new)

            mode = reg.get("move_mode", "saltar")
            bob_y = 0.0
            if resting and dist < 8.0:
                # Descansando tranquilo dentro de la camita
                st["phase"] += 0.12
                bob_y = math.sin(st["phase"]) * 1.2
                try:
                    if not self.settings.get("pin_desktop_objects", False) and bed_w and bed_w.winfo_exists():
                        pw_win.lift(bed_w)
                    else:
                        self._keep_plush_topmost(pw_win)
                except Exception:
                    pass
            elif mode == "saltar":
                if dist > 6.0:
                    st["phase"] += 0.34
                    bob_y = -abs(math.sin(st["phase"])) * min(16.0, 5.0 + dist * 0.14)
                else:
                    st["phase"] += 0.09
                    bob_y = -abs(math.sin(st["phase"])) * 1.8
            elif mode == "flotar":
                st["phase"] += 0.16
                bob_y = math.sin(st["phase"]) * 6.0 - 4.0
            else:  # deslizar
                bob_y = 0.0

            pw_win.geometry(f"{cw}x{ch}+{int(round(st['x']))}+{int(round(st['y']))}")
            pw_win._cv.coords(pw_win._img_item, cw // 2, int(round(ch - 2 + bob_y)))

        pw_win.after(33, self._tick_plush_companion)

    def open_plush_registry_dialog(self):
        """Ventana local para cargar, guardar, cambiar, renombrar y eliminar peluches en el PC."""
        if hasattr(self, "plush_reg_win") and self.plush_reg_win and self.plush_reg_win.winfo_exists():
            self.plush_reg_win.lift()
            self.plush_reg_win.focus_force()
            return

        from tkinter import filedialog, simpledialog
        theme = PALETTE_THEMES[self.current_palette]
        rw = tk.Toplevel(self.root)
        self.plush_reg_win = rw
        rw.title("Registro de Peluches")
        rw.attributes("-topmost", True)
        rw.overrideredirect(True)
        rw.config(bg=theme["accent"])

        w, h = 420, 440
        px = max(10, min(int(self.pos_x + self.win_w / 2 - w / 2), self.screen_w - w - 10))
        py = max(10, int(self.pos_y - h - 10))
        rw.geometry(f"{w}x{h}+{px}+{py}")

        def start_drag(e):
            rw._dx, rw._dy = e.x, e.y
        def do_drag(e):
            nx = max(5, min(rw.winfo_x() + e.x - rw._dx, self.screen_w - w - 5))
            ny = max(5, min(rw.winfo_y() + e.y - rw._dy, self.screen_h - h - 5))
            rw.geometry(f"+{nx}+{ny}")

        inner = tk.Frame(rw, bg=theme["bg"])
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🧸 REGISTRO DE PELUCHES (PC)", font=("Consolas", 9, "bold"),
                      fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: rw.destroy())

        tk.Label(
            inner, text=f"Guardados localmente en: peluches/ · martes_peluches.json",
            font=("Consolas", 7), fg=theme["border"], bg=theme["bg"], anchor="w"
        ).pack(fill=tk.X, padx=10, pady=(0, 4))

        top_btns = tk.Frame(inner, bg=theme["bg"])
        top_btns.pack(fill=tk.X, padx=10, pady=(0, 6))

        def add_plush():
            src = filedialog.askopenfilename(
                parent=rw,
                title="Elegir imagen para tu peluche",
                filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.webp *.gif *.bmp"), ("Todos", "*.*")],
            )
            if not src:
                return
            default_nm = os.path.splitext(os.path.basename(src))[0].replace("_", " ").strip()[:24]
            nm = simpledialog.askstring("Nombre del Peluche", "Ponle un nombre a tu peluche:", initialvalue=default_nm, parent=rw)
            if nm is None:
                return
            entry, err = self._import_plush_image(src, name=nm)
            if err:
                messagebox.showerror("Registro de Peluches", err, parent=rw)
                return
            self.show_plush_bed(force_enable=True)
            render_list()
            self.show_speech_bubble(f"🧸✨ ¡{entry['name']} guardado y listo!", duration_ms=2600)

        tk.Button(
            top_btns, text="➕ Agregar peluche (PNG/JPG/WEBP)", font=("Consolas", 8, "bold"),
            bg="#61a5c2", fg="#07131b", bd=0, cursor="hand2", padx=10, pady=4,
            command=add_plush
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))
        tk.Button(
            top_btns, text="🛏️ Mostrar Camita", font=("Consolas", 8, "bold"),
            bg=theme["input_bg"], fg=theme["text"], bd=1, relief="solid", cursor="hand2", padx=8, pady=4,
            command=lambda: self.show_plush_bed(force_enable=True)
        ).pack(side=tk.RIGHT)

        scroll_wrap = tk.Frame(inner, bg=theme["bg"])
        scroll_wrap.pack(fill=tk.BOTH, expand=True, padx=10, pady=2)
        cv = tk.Canvas(scroll_wrap, bg=theme["bg"], highlightthickness=0)
        sb = tk.Scrollbar(scroll_wrap, orient="vertical", command=cv.yview)
        list_f = tk.Frame(cv, bg=theme["bg"])
        list_f.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cw_id = cv.create_window((0, 0), window=list_f, anchor="nw")
        cv.bind("<Configure>", lambda e: cv.itemconfig(cw_id, width=e.width))
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        rw._thumb_refs = []
        opts_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        opts_f.pack(fill=tk.X, padx=10, pady=(6, 4))

        def render_opts():
            for ch in opts_f.winfo_children():
                ch.destroy()
            reg = self._load_plush_registry()
            r1 = tk.Frame(opts_f, bg=theme["input_bg"])
            r1.pack(fill=tk.X, padx=6, pady=(4, 2))
            tk.Label(r1, text="Movimiento:", font=("Consolas", 7, "bold"), fg=theme["text"], bg=theme["input_bg"]).pack(side=tk.LEFT)
            for mk, ml in (("saltar", "🦘 Saltar"), ("flotar", "✨ Flotar"), ("deslizar", "🛷 Deslizar")):
                sel = reg.get("move_mode", "saltar") == mk
                tk.Button(
                    r1, text=ml, font=("Consolas", 7, "bold"),
                    bg="#ffd54f" if sel else theme["bg"], fg="#000000" if sel else theme["text"],
                    bd=1, relief="solid", cursor="hand2", padx=6, pady=1,
                    command=lambda k=mk: [self._set_plush_option("move_mode", k), render_opts()]
                ).pack(side=tk.LEFT, padx=3)
            r2 = tk.Frame(opts_f, bg=theme["input_bg"])
            r2.pack(fill=tk.X, padx=6, pady=(2, 4))
            tk.Label(r2, text="Tamaño:", font=("Consolas", 7, "bold"), fg=theme["text"], bg=theme["input_bg"]).pack(side=tk.LEFT)
            for sv, sl in ((48, "S"), (64, "M"), (82, "L")):
                sel = int(reg.get("size_px", 64)) == sv
                tk.Button(
                    r2, text=f"{sl} ({sv}px)", font=("Consolas", 7, "bold"),
                    bg="#ffd54f" if sel else theme["bg"], fg="#000000" if sel else theme["text"],
                    bd=1, relief="solid", cursor="hand2", padx=6, pady=1,
                    command=lambda v=sv: [self._set_plush_option("size_px", v), render_opts()]
                ).pack(side=tk.LEFT, padx=3)
            resting = bool(reg.get("resting_in_bed", False))
            tk.Button(
                r2, text="🐾 Seguir" if resting else "🛏️ A la cama", font=("Consolas", 7, "bold"),
                bg="#61a5c2" if resting else theme["bg"], fg="#07131b" if resting else theme["text"],
                bd=1, relief="solid", cursor="hand2", padx=6, pady=1,
                command=lambda: [self._set_plush_option("resting_in_bed", not resting), render_opts()]
            ).pack(side=tk.RIGHT)

        def render_list():
            if not rw.winfo_exists():
                return
            rw._thumb_refs.clear()
            for ch in list_f.winfo_children():
                ch.destroy()
            reg = self._load_plush_registry()
            entries = reg.get("entries", [])
            if not entries:
                tk.Label(
                    list_f,
                    text="Aún no tienes peluches guardados.\nPulsa «➕ Agregar peluche» para cargar una imagen.",
                    font=("Consolas", 8), fg=theme["border"], bg=theme["bg"], justify=tk.CENTER, pady=24
                ).pack(fill=tk.X)
                render_opts()
                return
            for e in entries:
                eid = e.get("id")
                is_act = (eid == reg.get("active_id")) and bool(reg.get("enabled", True))
                card = tk.Frame(list_f, bg=theme["input_bg"], bd=1, relief="solid",
                                highlightbackground="#88ff88" if is_act else theme["border"], highlightthickness=1)
                card.pack(fill=tk.X, pady=3)
                th, _, _ = self._get_plush_photo(e, size_px=38, flipped=False)
                if th:
                    rw._thumb_refs.append(th)
                    tk.Label(card, image=th, bg=theme["input_bg"]).pack(side=tk.LEFT, padx=6, pady=4)
                else:
                    tk.Label(card, text="🧸", font=("Consolas", 14), bg=theme["input_bg"], fg=theme["text"]).pack(side=tk.LEFT, padx=8)
                info = tk.Frame(card, bg=theme["input_bg"])
                info.pack(side=tk.LEFT, fill=tk.X, expand=True, pady=4)
                tk.Label(info, text=e.get("name", "Peluche"), font=("Consolas", 8, "bold"),
                         fg="#88ff88" if is_act else theme["text"], bg=theme["input_bg"], anchor="w").pack(fill=tk.X)
                tk.Label(info, text=e.get("orig_name", e.get("file", "")), font=("Consolas", 6),
                         fg=theme["border"], bg=theme["input_bg"], anchor="w").pack(fill=tk.X)

                btns = tk.Frame(card, bg=theme["input_bg"])
                btns.pack(side=tk.RIGHT, padx=6)
                def _use(_id=eid):
                    r2 = self._load_plush_registry()
                    r2["active_id"] = _id
                    r2["enabled"] = True
                    self._save_plush_registry(r2)
                    self._sync_plush_companion()
                    render_list()
                def _ren(_id=eid, _cur=e.get("name", "")):
                    nn = simpledialog.askstring("Renombrar", "Nuevo nombre:", initialvalue=_cur, parent=rw)
                    if nn and nn.strip():
                        r2 = self._load_plush_registry()
                        for it in r2.get("entries", []):
                            if it.get("id") == _id:
                                it["name"] = nn.strip()[:24]
                        self._save_plush_registry(r2)
                        render_list()
                def _del(_id=eid, _fn=e.get("file", "")):
                    r2 = self._load_plush_registry()
                    r2["entries"] = [it for it in r2.get("entries", []) if it.get("id") != _id]
                    if r2.get("active_id") == _id:
                        r2["active_id"] = r2["entries"][0]["id"] if r2["entries"] else None
                    self._save_plush_registry(r2)
                    fp = os.path.join(self._get_plush_dir(), _fn)
                    if _fn and os.path.exists(fp):
                        try:
                            os.remove(fp)
                        except Exception:
                            pass
                    if hasattr(self, "_plush_img_cache"):
                        self._plush_img_cache.clear()
                    self._sync_plush_companion()
                    render_list()

                tk.Button(btns, text="✓" if is_act else "Usar", font=("Consolas", 7, "bold"),
                          bg="#88ff88" if is_act else "#ffd54f", fg="#000000", bd=0, cursor="hand2",
                          padx=6, pady=2, command=_use).pack(side=tk.LEFT, padx=1)
                tk.Button(btns, text="✎", font=("Consolas", 8, "bold"), bg=theme["bg"], fg=theme["text"],
                          bd=1, relief="solid", cursor="hand2", padx=5, pady=0, command=_ren).pack(side=tk.LEFT, padx=1)
                tk.Button(btns, text="🗑", font=("Consolas", 7), bg=theme["bg"], fg="#ff7b72",
                          bd=1, relief="solid", cursor="hand2", padx=4, pady=1, command=_del).pack(side=tk.LEFT, padx=1)
            render_opts()

        render_list()
        tk.Button(inner, text="Cerrar", font=("Consolas", 8, "bold"), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=12, pady=4, command=rw.destroy).pack(anchor="e", padx=10, pady=(2, 8))
        rw.bind("<Escape>", lambda e: rw.destroy())
        rw.lift()
        rw.focus_force()

    def _get_rasectfinder_levels(self):
        """Catálogo modular de niveles para RASECTFINDER (Antena v1.3.x): Nivel 0 (Desbloqueador) + Niveles 1–10 (Códigos)."""
        return [
            {
                "id": "radio_unlocker",
                "tab": "#0 Radio",
                "title": "Nivel 0: Desbloqueador de Radio (6 frecuencias + 4 señuelos)",
                "bank_title": "📡 FRECUENCIAS INTERCEPTADAS (clic para colocar)",
                "target": ["6.4", "61", "72", "74", "65", "73"],
                "allow_repeat": False,
                "decoy_groups": [(["6.8", "7.2", "6.1"], 1), (["63", "70", "68", "76", "59", "71", "66", "62"], 3)],
                "reward": 25,
                "hints": [
                    "🔍 Pista 1/2: Solo UNA frecuencia válida lleva punto decimal, y abre la secuencia (#1).",
                    "🔍 Pista 2/2: El bloque #4 tiene el número más alto de los 6, y el #2 es el entero más bajo.",
                ],
                "note_title": "📜 NOTA #00 — ACCESO RADIO",
                "note_code": "6.4  →  61  →  72  →  74  →  65  →  73",
                "note_desc": "Marca estas 6 estaciones en orden en la Radio Espacial (máx. 10s entre cada una).",
            },
            {
                "id": "code_ramart",
                "tab": "#1 RAM",
                "title": "Nivel 1: Código #01 (6 letras repetibles + 6 señuelos)",
                "bank_title": "🔤 LETRAS INTERCEPTADAS (clic para colocar — repetibles)",
                "target": ["R", "A", "M", "A", "R", "T"],
                "allow_repeat": True,
                "decoy_groups": [(["S", "E", "K", "O", "P", "N", "C", "I", "L", "U"], 6)],
                "reward": 30,
                "hints": [
                    "🔍 Pista 1/2: Empieza con una memoria de PC (3 letras) y puedes repetir letras.",
                    "🔍 Pista 2/2: Solo usa 4 letras distintas; la #1 y la #5 son iguales, y termina en 'T'.",
                ],
                "note_title": "📜 NOTA #01 — CÓDIGO RAMART",
                "note_code": "RAMART",
                "note_desc": "Escribe RAMART en el compartimento morado de la Radio para ver el chip RAM.",
            },
            {
                "id": "code_setgravity",
                "tab": "#2 Grav.",
                "title": "Nivel 2: Código #02 (5 pares de letras + 5 señuelos)",
                "bank_title": "🧩 FRAGMENTOS DE 2 LETRAS (clic para colocar)",
                "target": ["SE", "TG", "RA", "VI", "TY"],
                "allow_repeat": False,
                "decoy_groups": [(["GR", "NO", "UP", "0G", "FL", "AT", "ON", "XY", "LO", "ZZ"], 5)],
                "reward": 35,
                "hints": [
                    "🔍 Pista 1/2: Son 5 pares de letras que al unirse forman un comando en inglés de gravedad.",
                    "🔍 Pista 2/2: Empieza por 'SE' y termina por 'TY'.",
                ],
                "note_title": "📜 NOTA #02 — CÓDIGO SETGRAVITY",
                "note_code": "SETGRAVITY",
                "note_desc": "Escribe SETGRAVITY en el compartimento morado de la Radio para voltearla 5s.",
            },
            {
                "id": "code_meteorrain",
                "tab": "#3 Meteor",
                "title": "Nivel 3: Código #03 (5 pares de letras + 5 señuelos)",
                "bank_title": "☄️ FRAGMENTOS ESTELARES (clic para colocar)",
                "target": ["ME", "TE", "OR", "RA", "IN"],
                "allow_repeat": False,
                "decoy_groups": [(["ST", "AR", "SK", "RO", "CK", "FA", "LL", "SP", "EX", "09"], 5)],
                "reward": 40,
                "hints": [
                    "🔍 Pista 1/2: Es un fenómeno que cae del cielo espacial (2 palabras en inglés unidas).",
                    "🔍 Pista 2/2: Empieza por 'ME' y los últimos dos fragmentos forman 'RAIN'.",
                ],
                "note_title": "📜 NOTA #03 — CÓDIGO METEORRAIN",
                "note_code": "METEORRAIN",
                "note_desc": "Escribe METEORRAIN en el compartimento morado para activar la lluvia de meteoritos.",
            },
            {
                "id": "code_extremeleak7",
                "tab": "#4 Leak7",
                "title": "Nivel 4: Código #04 — Leak (6 fragmentos + 4 señuelos)",
                "bank_title": "📐 FRAGMENTOS CLASIFICADOS (clic para colocar)",
                "target": ["EX", "TR", "EM", "EL", "EA", "K7"],
                "allow_repeat": False,
                "decoy_groups": [(["LE", "AK", "V2", "07", "X7", "M2", "ER", "K9"], 4)],
                "reward": 50,
                "hints": [
                    "🔍 Pista 1/2: Es una filtración extrema del futuro... termina con un número de 1 dígito.",
                    "🔍 Pista 2/2: Empieza por 'EX', el último bloque es 'K7' y el #4 es 'EL'.",
                ],
                "note_title": "📜 NOTA #04 — LEAK EXTREMELEAK7",
                "note_code": "EXTREMELEAK7",
                "note_desc": "Escribe EXTREMELEAK7 en el compartimento morado para decodificar el plano secreto (7%).",
            },
            {
                "id": "code_duckos99",
                "tab": "#5 DuckOS",
                "title": "Nivel 5: Código #05 (8 caracteres repetibles + 3 señuelos)",
                "bank_title": "🦆 CARACTERES INTERCEPTADOS (clic para colocar — repetibles)",
                "target": ["D", "U", "C", "K", "O", "S", "9", "9"],
                "allow_repeat": True,
                "decoy_groups": [(["0", "8", "X", "E", "A", "7", "B", "P"], 3)],
                "reward": 45,
                "hints": [
                    "🔍 Pista 1/2: Es el sistema operativo del pato + su número de versión (2 dígitos iguales).",
                    "🔍 Pista 2/2: Empieza por 'DUCK' y termina con el mismo dígito repetido dos veces.",
                ],
                "note_title": "📜 NOTA #05 — CÓDIGO DUCKOS99",
                "note_code": "DUCKOS99",
                "note_desc": "Escribe DUCKOS99 en el compartimento morado para activar el pantallazo azul retro.",
            },
            {
                "id": "code_ghostsat",
                "tab": "#6 Ghost",
                "title": "Nivel 6: Código #06 — Fantasma (8 letras repetibles + 4 señuelos)",
                "bank_title": "👻 LETRAS DEL RADAR (clic para colocar — repetibles)",
                "target": ["G", "H", "O", "S", "T", "S", "A", "T"],
                "allow_repeat": True,
                "decoy_groups": [(["R", "E", "N", "M", "X", "L", "P", "I"], 4)],
                "reward": 55,
                "hints": [
                    "🔍 Pista 1/2: Un satélite fantasma en inglés (2 palabras pegadas: 5 letras + 3 letras).",
                    "🔍 Pista 2/2: Las letras 'S' y 'T' aparecen dos veces; empieza por 'G' y acaba en 'SAT'.",
                ],
                "note_title": "📜 NOTA #06 — LEAK GHOSTSAT",
                "note_code": "GHOSTSAT",
                "note_desc": "Escribe GHOSTSAT en el compartimento morado para abrir el radar del satélite fantasma.",
            },
            {
                "id": "code_moonbase",
                "tab": "#7 Moon",
                "title": "Nivel 7: Código #07 — Lunar (8 letras repetibles + 3 señuelos)",
                "bank_title": "🌙 LETRAS LUNARES (clic para colocar — repetibles)",
                "target": ["M", "O", "O", "N", "B", "A", "S", "E"],
                "allow_repeat": True,
                "decoy_groups": [(["R", "T", "X", "4", "L", "K", "U", "C"], 3)],
                "reward": 50,
                "hints": [
                    "🔍 Pista 1/2: Una base secreta en el satélite natural de la Tierra (2 palabras en inglés).",
                    "🔍 Pista 2/2: La letra 'O' se repite seguida (#2 y #3), y termina en 'BASE'.",
                ],
                "note_title": "📜 NOTA #07 — LEAK MOONBASE",
                "note_code": "MOONBASE",
                "note_desc": "Escribe MOONBASE en el compartimento morado para ver el mapa lunar del Sector 04.",
            },
            {
                "id": "code_watertree",
                "tab": "#8 Water",
                "title": "Nivel 8: Código #08 — Agua (9 letras repetibles + 5 señuelos)",
                "bank_title": "💧 LETRAS REFRIGERANTES (clic para colocar — repetibles)",
                "target": ["W", "A", "T", "E", "R", "T", "R", "E", "E"],
                "allow_repeat": True,
                "decoy_groups": [(["H", "2", "O", "I", "C", "L", "N", "S", "P"], 5)],
                "reward": 60,
                "hints": [
                    "🔍 Pista 1/2: Un árbol hecho de agua en inglés (2 palabras pegadas: 5 letras + 4 letras).",
                    "🔍 Pista 2/2: Solo usa 5 letras distintas (W, A, T, E, R); las últimas 2 letras son iguales ('E').",
                ],
                "note_title": "📜 NOTA #08 — CÓDIGO WATERTREE",
                "note_code": "WATERTREE",
                "note_desc": "Escribe WATERTREE en el compartimento morado para enfriar el núcleo IA con agua.",
            },
            {
                "id": "code_sectstore",
                "tab": "#9 Store",
                "title": "Nivel 9: Código #09 — Tienda (9 letras repetibles + 4 señuelos)",
                "bank_title": "🛍️ CLAVES DE TIENDA (clic para colocar — repetibles)",
                "target": ["S", "E", "C", "T", "S", "T", "O", "R", "E"],
                "allow_repeat": True,
                "decoy_groups": [(["A", "M", "P", "L", "N", "K", "U", "D"], 4)],
                "reward": 50,
                "hints": [
                    "🔍 Pista 1/2: Una tienda secreta abreviada (SECT + STORE, 9 letras en total).",
                    "🔍 Pista 2/2: Empieza por 'S', termina en 'STORE' y repite S, E y T.",
                ],
                "note_title": "📜 NOTA #09 — CÓDIGO SECTSTORE",
                "note_code": "SECTSTORE",
                "note_desc": "Escribe SECTSTORE en el compartimento morado (+50 🪙 y llave de la Tienda Secreta v1.3.5).",
            },
            {
                "id": "code_cozybuddy",
                "tab": "#10 Buddy",
                "title": "Nivel 10: Código #10 — Peluche (9 letras repetibles + 4 señuelos)",
                "bank_title": "🧸 HILOS DE PELUCHE (clic para colocar — repetibles)",
                "target": ["C", "O", "Z", "Y", "B", "U", "D", "D", "Y"],
                "allow_repeat": True,
                "decoy_groups": [(["A", "E", "M", "P", "S", "T", "R", "L"], 4)],
                "reward": 50,
                "hints": [
                    "🔍 Pista 1/2: Un amigo acogedor en inglés (COZY + BUDDY, 9 letras en total).",
                    "🔍 Pista 2/2: Empieza por 'C', repite 'Y' (posiciones 4 y 9) y 'D' doble antes del final.",
                ],
                "note_title": "📜 NOTA #10 — CÓDIGO COZYBUDDY",
                "note_code": "COZYBUDDY",
                "note_desc": "Escribe COZYBUDDY en el compartimento morado (+50 🪙 y camita del peluche v1.3.5).",
            },
            {
                "id": "code_chaseplane",
                "tab": "#11 Plane",
                "title": "Nivel 11: Código #11 — Avión RC (10 letras repetibles + 4 señuelos)",
                "bank_title": "✈️ SEÑALES DE VUELO (clic para colocar — repetibles)",
                "target": ["C", "H", "A", "S", "E", "P", "L", "A", "N", "E"],
                "allow_repeat": True,
                "decoy_groups": [(["R", "T", "O", "M", "K", "D", "U", "B"], 4)],
                "reward": 55,
                "hints": [
                    "🔍 Pista 1/2: Perseguir un avión en inglés (CHASE + PLANE, 10 letras en total).",
                    "🔍 Pista 2/2: Empieza por 'C', termina en 'PLANE' y repite 'A' y 'E'.",
                ],
                "note_title": "📜 NOTA #11 — CÓDIGO CHASEPLANE",
                "note_code": "CHASEPLANE",
                "note_desc": "Escribe CHASEPLANE en el compartimento morado para desbloquear el Avión RC en la Tienda Secreta.",
            },
            {
                "id": "code_coffeeover",
                "tab": "#12 Coffee",
                "title": "Nivel 12: Código #12 — Sobredosis de Café (10 letras repetibles + 4 señuelos)",
                "bank_title": "☕ SEÑALES DE CAFEÍNA (clic para colocar — repetibles)",
                "target": ["C", "O", "F", "F", "E", "E", "O", "V", "E", "R"],
                "allow_repeat": True,
                "decoy_groups": [(["A", "M", "T", "S", "L", "N", "P", "K"], 4)],
                "reward": 55,
                "hints": [
                    "🔍 Pista 1/2: Café + exceso en inglés (COFFEE + OVER, 10 letras).",
                    "🔍 Pista 2/2: Repite la 'F' (2 veces), la 'O' (2 veces) y la 'E' (3 veces).",
                ],
                "note_title": "📜 NOTA #12 — CÓDIGO COFFEEOVER",
                "note_code": "COFFEEOVER",
                "note_desc": "Escribe COFFEEOVER en el compartimento morado: Martes toma café a turbo, camina a 2× y luego le da sueño.",
            },
            {
                "id": "code_tinymartes",
                "tab": "#13 Tiny",
                "title": "Nivel 13: Código #13 — Modo Mini Martes (10 letras repetibles + 4 señuelos)",
                "bank_title": "🔬 SEÑALES MINIATURA (clic para colocar — repetibles)",
                "target": ["T", "I", "N", "Y", "M", "A", "R", "T", "E", "S"],
                "allow_repeat": True,
                "decoy_groups": [(["O", "P", "L", "C", "U", "D", "B", "G"], 4)],
                "reward": 55,
                "hints": [
                    "🔍 Pista 1/2: Pequeñito en inglés + el nombre de tu mascota (TINY + MARTES).",
                    "🔍 Pista 2/2: Empieza con 'TINY', repite la 'T' y termina en 'MARTES'.",
                ],
                "note_title": "📜 NOTA #13 — CÓDIGO TINYMARTES",
                "note_code": "TINYMARTES",
                "note_desc": "Escribe TINYMARTES en el compartimento morado para alternar el Modo Mini Martes (60% tamaño).",
            },
            {
                "id": "code_lowgrav",
                "tab": "#14 LowGrav",
                "title": "Nivel 14: Código #14 — Baja Gravedad (7 letras + 3 señuelos)",
                "bank_title": "🌙 SEÑALES LUNARES (clic para colocar)",
                "target": ["L", "O", "W", "G", "R", "A", "V"],
                "allow_repeat": False,
                "decoy_groups": [(["E", "T", "S", "M", "N", "P", "K"], 3)],
                "reward": 50,
                "hints": [
                    "🔍 Pista 1/2: Baja gravedad abreviada en inglés (LOW + GRAV, 7 letras sin repetir).",
                    "🔍 Pista 2/2: Empieza por 'LOW' y termina con 'GRAV'.",
                ],
                "note_title": "📜 NOTA #14 — CÓDIGO LOWGRAV",
                "note_code": "LOWGRAV",
                "note_desc": "Escribe LOWGRAV en el compartimento morado para activar gravedad lunar al saltar o soltar a Martes.",
            },
            {
                "id": "code_retrodance",
                "tab": "#15 Dance",
                "title": "Nivel 15: Código #15 — Baile Retro Combo (10 letras repetibles + 4 señuelos)",
                "bank_title": "🕺 SEÑALES DE RITMO (clic para colocar — repetibles)",
                "target": ["R", "E", "T", "R", "O", "D", "A", "N", "C", "E"],
                "allow_repeat": True,
                "decoy_groups": [(["M", "S", "L", "U", "P", "K", "B", "I"], 4)],
                "reward": 55,
                "hints": [
                    "🔍 Pista 1/2: Estilo clásico + baile en inglés (RETRO + DANCE, 10 letras).",
                    "🔍 Pista 2/2: Repite la 'R' y la 'E'; empieza con 'RETRO' y acaba en 'DANCE'.",
                ],
                "note_title": "📜 NOTA #15 — CÓDIGO RETRODANCE",
                "note_code": "RETRODANCE",
                "note_desc": "Escribe RETRODANCE en el compartimento morado para desbloquear el Baile Retro Combo de Martes.",
            },
            {
                "id": "code_martpedia",
                "tab": "#16 Pedia",
                "title": "Nivel 16: Código #16 — Mart-Pedia (9 letras repetibles + 4 señuelos)",
                "bank_title": "📖 SEÑALES DE ENCICLOPEDIA (clic para colocar — repetibles)",
                "target": ["M", "A", "R", "T", "P", "E", "D", "I", "A"],
                "allow_repeat": True,
                "decoy_groups": [(["O", "S", "N", "L", "U", "C", "K", "B"], 4)],
                "reward": 55,
                "hints": [
                    "🔍 Pista 1/2: Martes + enciclopedia en un solo nombre (MART + PEDIA, 9 letras).",
                    "🔍 Pista 2/2: Empieza con 'MART', repite la 'A' y termina en 'PEDIA'.",
                ],
                "note_title": "📜 NOTA #16 — CÓDIGO MARTPEDIA",
                "note_code": "MARTPEDIA",
                "note_desc": "Escribe MARTPEDIA en el compartimento morado para desbloquear la Mini Enciclopedia en la Tienda Secreta.",
            },
        ]

    def open_rasectfinder_notes_popup(self):
        """📜 Libreta rápida scrollable de notas descifradas en RASECTFINDER (accesible desde la Radio)."""
        if hasattr(self, "rasect_notes_win") and self.rasect_notes_win and self.rasect_notes_win.winfo_exists():
            try:
                self.rasect_notes_win.destroy()
            except Exception:
                pass
        d = self._load_economy_data()
        s = self._ensure_satellite_fleet(d)
        dec = set(s.get("decrypted_signals", []))
        levels = self._get_rasectfinder_levels()

        theme = PALETTE_THEMES[self.current_palette]
        nw = tk.Toplevel(self.root)
        self.rasect_notes_win = nw
        nw.title("Notas RASECTFINDER")
        nw.attributes("-topmost", True)
        nw.overrideredirect(True)
        nw.config(bg="#ffd54f")

        pw, ph = 392, 412
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        nw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            nw._dx, nw._dy = e.x, e.y
        def do_drag(e):
            nw.geometry(f"+{nw.winfo_x() + e.x - nw._dx}+{nw.winfo_y() + e.y - nw._dy}")

        inner = tk.Frame(nw, bg=theme["bg"])
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text=f"📜 NOTAS RASECTFINDER ({len(dec)}/{len(levels)})",
                      font=("Consolas", 9, "bold"), fg="#ffd54f", bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for w_d in (top_f, tl):
            w_d.bind("<Button-1>", start_drag)
            w_d.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: nw.destroy())

        # Área desplazable para soportar 5+ notas sin recortes
        scroll_wrap = tk.Frame(inner, bg=theme["bg"])
        scroll_wrap.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 4))
        ncv = tk.Canvas(scroll_wrap, bg=theme["bg"], highlightthickness=0)
        nsb = tk.Scrollbar(scroll_wrap, orient="vertical", command=ncv.yview)
        list_f = tk.Frame(ncv, bg=theme["bg"])
        list_f.bind("<Configure>", lambda e: ncv.configure(scrollregion=ncv.bbox("all")))
        win_id = ncv.create_window((0, 0), window=list_f, anchor="nw")
        ncv.bind("<Configure>", lambda e: ncv.itemconfig(win_id, width=e.width))
        ncv.configure(yscrollcommand=nsb.set)
        ncv.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        nsb.pack(side=tk.RIGHT, fill=tk.Y)

        def _on_wheel(e):
            if getattr(e, "num", None) == 4 or getattr(e, "delta", 0) > 0:
                ncv.yview_scroll(-1, "units")
            elif getattr(e, "num", None) == 5 or getattr(e, "delta", 0) < 0:
                ncv.yview_scroll(1, "units")
        ncv.bind("<MouseWheel>", _on_wheel)
        ncv.bind("<Button-4>", _on_wheel)
        ncv.bind("<Button-5>", _on_wheel)

        for lv in levels:
            unlocked = lv["id"] in dec
            card_bg = "#261f0d" if unlocked else theme["input_bg"]
            card = tk.Frame(list_f, bg=card_bg, bd=1, relief="solid")
            card.pack(fill=tk.X, padx=2, pady=3)
            if unlocked:
                tk.Label(card, text=lv["note_title"], font=("Consolas", 7, "bold"), fg="#ffd54f", bg=card_bg).pack(anchor="w", padx=8, pady=(4, 0))
                tk.Label(card, text=lv["note_code"], font=("Consolas", 9, "bold"), fg="#58ff8a", bg=card_bg).pack(anchor="w", padx=8, pady=(1, 0))
                tk.Label(card, text=lv["note_desc"], font=("Consolas", 7), fg="#f7e7c6", bg=card_bg,
                         wraplength=330, justify=tk.LEFT, anchor="w").pack(fill=tk.X, padx=8, pady=(0, 4))
            else:
                tk.Label(card, text=f"🔒 {lv['tab']} — Aún sin descifrar en RASECTFINDER",
                         font=("Consolas", 7), fg=theme["border"], bg=card_bg).pack(anchor="w", padx=8, pady=7)

        brow = tk.Frame(inner, bg=theme["bg"])
        brow.pack(fill=tk.X, padx=10, pady=(4, 8))
        tk.Button(
            brow, text="🔐 Abrir Rasectfinder", font=("Consolas", 8, "bold"),
            bg="#58d5ff", fg="#000000", bd=0, cursor="hand2", padx=8, pady=3,
            command=lambda: [nw.destroy(), self.open_signal_decryptor_minigame()]
        ).pack(side=tk.LEFT)
        tk.Button(
            brow, text="Cerrar", font=("Consolas", 8, "bold"),
            bg=theme["input_bg"], fg=theme["text"], bd=1, relief="solid", cursor="hand2", padx=8, pady=2,
            command=nw.destroy
        ).pack(side=tk.RIGHT)
        nw.bind("<Escape>", lambda e: nw.destroy())
        nw.focus_force()

    def open_signal_decryptor_minigame(self, debug_bypass=False, start_level_idx=0):
        """🔐 RASECTFINDER (Antena v1.3.0): minijuego multinivel estilo Mastermind/Wordle para revelar notas con códigos."""
        d_init = self._load_economy_data()
        if not debug_bypass and (self._get_radio_stage() != "full" or not self._sat_has_part("antenna", d_init)):
            self.show_speech_bubble("¡Necesitas la 📡 Antena Largo Alcance (v1.3.0) para usar RASECTFINDER!", duration_ms=2800)
            return
        if hasattr(self, "decryptor_win") and self.decryptor_win and self.decryptor_win.winfo_exists():
            try:
                self.decryptor_win.destroy()
            except Exception:
                pass

        LEVELS = self._get_rasectfinder_levels()
        MAX_ATTEMPTS = 6

        theme = PALETTE_THEMES[self.current_palette]
        dw = tk.Toplevel(self.root)
        self.decryptor_win = dw
        dw.title("RASECTFINDER - Martes")
        dw.attributes("-topmost", True)
        dw.overrideredirect(True)
        dw.config(bg="#ffd54f")

        pw, ph = 492, 638
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        dw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            dw._dx, dw._dy = e.x, e.y
        def do_drag(e):
            dw.geometry(f"+{dw.winfo_x() + e.x - dw._dx}+{dw.winfo_y() + e.y - dw._dy}")

        inner = tk.Frame(dw, bg=theme["bg"])
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        # Barra superior
        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 2))
        tl = tk.Label(top_f, text="🔐 RASECTFINDER", font=("Consolas", 10, "bold"), fg="#ffd54f", bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        att_lbl = tk.Label(top_f, text="INTENTO 1/6", font=("Consolas", 8, "bold"), fg="#58d5ff", bg=theme["bg"])
        att_lbl.pack(side=tk.LEFT, padx=(10, 0))
        for w_d in (top_f, tl, att_lbl):
            w_d.bind("<Button-1>", start_drag)
            w_d.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: dw.destroy())

        # Selector de niveles (Nivel 1, Nivel 2, Nivel 3)
        tabs_row = tk.Frame(inner, bg=theme["bg"])
        tabs_row.pack(fill=tk.X, padx=10, pady=(2, 4))
        tab_btns = []

        subtitle_lbl = tk.Label(inner, text="", font=("Consolas", 7), fg=theme["border"], bg=theme["bg"])
        subtitle_lbl.pack(anchor="w", padx=10, pady=(0, 4))

        # Cuadrícula dinámica de intentos (6 filas x SLOTS columnas)
        grid_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid", padx=6, pady=6)
        grid_f.pack(fill=tk.X, padx=10, pady=(0, 4))

        # Leyenda compacta
        leg_f = tk.Frame(inner, bg=theme["bg"])
        leg_f.pack(fill=tk.X, padx=10, pady=(0, 4))
        for txt_l, fg_l in [
            ("🟢 Exacto", "#58ff8a"),
            ("🟡 Otra posición", "#ffd54f"),
            ("🔴 Señuelo falso", "#ff7b72"),
        ]:
            tk.Label(leg_f, text=txt_l, font=("Consolas", 7, "bold"), fg=fg_l, bg=theme["bg"]).pack(side=tk.LEFT, expand=True)

        # Banco de 10 fichas interceptadas (2 filas x 5 botones)
        bank_box = tk.LabelFrame(
            inner, text=" 📡 SEÑALES INTERCEPTADAS ",
            font=("Consolas", 7, "bold"), fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid"
        )
        bank_box.pack(fill=tk.X, padx=10, pady=(0, 5))
        bank_rows = [tk.Frame(bank_box, bg=theme["input_bg"]), tk.Frame(bank_box, bg=theme["input_bg"])]
        bank_rows[0].pack(fill=tk.X, padx=5, pady=(4, 2))
        bank_rows[1].pack(fill=tk.X, padx=5, pady=(0, 5))

        # Botones de acción
        act_row = tk.Frame(inner, bg=theme["bg"])
        act_row.pack(fill=tk.X, padx=10, pady=(0, 4))

        # Mensaje / Pista
        status_lbl = tk.Label(
            inner, text="", font=("Consolas", 7), fg=theme["text"], bg=theme["input_bg"],
            bd=1, relief="solid", padx=8, pady=5, wraplength=386, justify=tk.LEFT, anchor="w"
        )
        status_lbl.pack(fill=tk.X, padx=10, pady=(0, 5))

        # Tarjeta persistente de Nota Descifrada
        note_frame = tk.Frame(inner, bg="#201a0c", bd=1, relief="solid")
        note_frame.pack(fill=tk.X, padx=10, pady=(0, 8))

        st = {
            "level_idx": max(0, min(int(start_level_idx), len(LEVELS) - 1)),
            "attempt": 0,
            "current": [],
            "bank": [],
            "decoys_found": set(),
            "hints_used": 0,
            "over": False,
            "won": False,
            "bank_btns": {},
            "tile_labels": [],
        }

        def _cur_level():
            return LEVELS[st["level_idx"]]

        def _get_decrypted_set():
            d_n = self._load_economy_data()
            s_n = self._ensure_satellite_fleet(d_n)
            return set(s_n.get("decrypted_signals", []))

        def _refresh_tabs():
            dec_set = _get_decrypted_set()
            for idx, btn in enumerate(tab_btns):
                lv = LEVELS[idx]
                done_mark = " ✅" if lv["id"] in dec_set else ""
                is_sel = (idx == st["level_idx"])
                btn.config(
                    text=f"{lv['tab']}{done_mark}",
                    bg="#ffd54f" if is_sel else theme["input_bg"],
                    fg="#000000" if is_sel else ("#58ff8a" if lv["id"] in dec_set else theme["text"])
                )

        def _render_note_card():
            for ch in note_frame.winfo_children():
                ch.destroy()
            lv = _cur_level()
            if lv["id"] in _get_decrypted_set():
                note_frame.config(bg="#261f0d")
                hdr = tk.Frame(note_frame, bg="#261f0d")
                hdr.pack(fill=tk.X, padx=8, pady=(5, 1))
                tk.Label(hdr, text=lv["note_title"], font=("Consolas", 7, "bold"),
                         fg="#ffd54f", bg="#261f0d").pack(side=tk.LEFT)
                tk.Button(
                    hdr, text="📻 Abrir Radio", font=("Consolas", 7, "bold"),
                    bg="#ffd54f", fg="#000000", bd=0, cursor="hand2", padx=6, pady=1,
                    command=lambda: [dw.destroy(), self.open_antenna_radio_window()]
                ).pack(side=tk.RIGHT)
                tk.Label(note_frame, text=lv["note_code"], font=("Consolas", 10, "bold"),
                         fg="#58ff8a", bg="#261f0d").pack(anchor="w", padx=8, pady=(1, 1))
                tk.Label(note_frame, text=lv["note_desc"], font=("Consolas", 7),
                         fg="#f7e7c6", bg="#261f0d", wraplength=382, justify=tk.LEFT, anchor="w").pack(fill=tk.X, padx=8, pady=(0, 5))
            else:
                note_frame.config(bg=theme["input_bg"])
                tk.Label(
                    note_frame,
                    text="🔒 Nota bloqueada — descifra este nivel para guardar el código aquí.\n(También puedes probar el código directo en la Radio si tienes suerte.)",
                    font=("Consolas", 7), fg=theme["border"], bg=theme["input_bg"],
                    wraplength=382, justify=tk.LEFT, anchor="w"
                ).pack(fill=tk.X, padx=8, pady=6)

        def _refresh_bank_buttons():
            lv = _cur_level()
            used_now = set(x for x in st["current"] if x is not None)
            for token, btn in st["bank_btns"].items():
                if token in st["decoys_found"]:
                    btn.config(text=f"✕ {token}", bg="#2b1212", fg="#8b4a4a", state=tk.DISABLED)
                elif (not lv["allow_repeat"]) and (token in used_now):
                    btn.config(text=token, bg=theme["accent"], fg="#000000", state=tk.DISABLED)
                else:
                    is_hl = lv["allow_repeat"] and (token in used_now)
                    btn.config(
                        text=token,
                        bg="#23374d" if is_hl else theme["bg"],
                        fg="#ffd54f" if is_hl else theme["text"],
                        state=tk.DISABLED if st["over"] else tk.NORMAL
                    )

        def _refresh_active_row():
            if st["attempt"] >= MAX_ATTEMPTS or st["over"]:
                return
            r = st["attempt"]
            slots = len(_cur_level()["target"])
            for c in range(slots):
                val = st["current"][c]
                if val is not None:
                    st["tile_labels"][r][c].config(text=val, bg="#1f2d3d", fg="#ffffff", bd=2)
                else:
                    st["tile_labels"][r][c].config(text="??", bg=theme["bg"], fg=theme["border"], bd=1)

        def pick_token(token):
            lv = _cur_level()
            if st["over"] or token in st["decoys_found"]:
                return
            if (not lv["allow_repeat"]) and (token in st["current"]):
                return
            try:
                idx = st["current"].index(None)
            except ValueError:
                return
            st["current"][idx] = token
            _refresh_active_row()
            _refresh_bank_buttons()

        def remove_slot(r, c):
            if st["over"] or r != st["attempt"]:
                return
            if st["current"][c] is not None:
                st["current"][c] = None
                _refresh_active_row()
                _refresh_bank_buttons()

        def backspace_slot():
            if st["over"]:
                return
            for c in range(len(st["current"]) - 1, -1, -1):
                if st["current"][c] is not None:
                    st["current"][c] = None
                    _refresh_active_row()
                    _refresh_bank_buttons()
                    return

        def use_hint():
            if st["over"]:
                return
            lv = _cur_level()
            if st["hints_used"] >= len(lv["hints"]):
                status_lbl.config(text="📡 Ya usaste los 2 escaneos de pista en esta transmisión.", fg="#ffd54f")
                return
            h_txt = lv["hints"][st["hints_used"]]
            st["hints_used"] += 1
            left = len(lv["hints"]) - st["hints_used"]
            hint_btn.config(text=f"📡 Pista ({left})", state=tk.NORMAL if left > 0 else tk.DISABLED)
            status_lbl.config(text=h_txt, fg="#58d5ff")

        def submit_attempt(event=None):
            if st["over"]:
                return
            lv = _cur_level()
            target = lv["target"]
            slots = len(target)
            target_set = set(target)
            if any(x is None for x in st["current"]):
                status_lbl.config(text=f"⚠️ Completa las {slots} ranuras antes de probar la señal.", fg="#ffd54f")
                return

            r = st["attempt"]
            guess = list(st["current"])

            # Evaluación exacta estilo Wordle (soporta letras repetidas sin falsos positivos)
            marks = [None] * slots
            remaining = {}
            for c in range(slots):
                if guess[c] == target[c]:
                    marks[c] = "exact"
                else:
                    remaining[target[c]] = remaining.get(target[c], 0) + 1

            exact = 0
            misplaced = 0
            noise = 0
            for c in range(slots):
                val = guess[c]
                if marks[c] == "exact":
                    exact += 1
                    st["tile_labels"][r][c].config(text=val, bg="#1f6f3d", fg="#e0f8d0", bd=1)
                elif remaining.get(val, 0) > 0:
                    remaining[val] -= 1
                    misplaced += 1
                    st["tile_labels"][r][c].config(text=val, bg="#8a6500", fg="#fff3b0", bd=1)
                elif val in target_set:
                    # Existe en el código pero ya se cubrieron todas sus apariciones
                    st["tile_labels"][r][c].config(text=val, bg="#2f3542", fg="#a4b0be", bd=1)
                else:
                    noise += 1
                    st["decoys_found"].add(val)
                    st["tile_labels"][r][c].config(text=val, bg="#4a1c1c", fg="#ff8a80", bd=1)

            st["attempt"] += 1
            st["current"] = [None] * slots

            if exact == slots:
                st["over"] = True
                st["won"] = True
                att_lbl.config(text="¡DESCIFRADA! 🔓", fg="#58ff8a")
                d_w = self._load_economy_data()
                s_w = self._ensure_satellite_fleet(d_w)
                dec = s_w.setdefault("decrypted_signals", [])
                first_time = lv["id"] not in dec
                if first_time:
                    dec.append(lv["id"])
                    rew = lv.get("reward", 25)
                    d_w["mart_coins"] = d_w.get("mart_coins", 0) + rew
                    self._inc_stat("coins_earned", rew, d_w)
                self._save_economy_data(d_w)
                bonus_txt = f" (+{lv.get('reward', 25)} 🪙)" if first_time else ""
                status_lbl.config(
                    text=f"🎉 ¡Nivel descifrado en {r + 1} intento(s)!{bonus_txt} La nota quedó guardada abajo y en la Radio.",
                    fg="#58ff8a"
                )
                _refresh_tabs()
                _render_note_card()
                _refresh_bank_buttons()
                submit_btn.config(state=tk.DISABLED)
                return

            if st["attempt"] >= MAX_ATTEMPTS:
                st["over"] = True
                att_lbl.config(text="SEÑAL PERDIDA", fg="#ff7b72")
                status_lbl.config(
                    text="💥 Sin intentos: la señal se perdió y los señuelos cambiaron. Pulsa 🔄 para reintentar.",
                    fg="#ff7b72"
                )
                _refresh_bank_buttons()
                submit_btn.config(state=tk.DISABLED)
                return

            att_lbl.config(text=f"INTENTO {st['attempt'] + 1}/{MAX_ATTEMPTS}", fg="#58d5ff")
            status_lbl.config(
                text=f"📊 Resultado: 🟢 {exact} exactas  |  🟡 {misplaced} mal ubicadas  |  🔴 {noise} señuelos descartados.",
                fg=theme["text"]
            )
            _refresh_active_row()
            _refresh_bank_buttons()

        def load_level(idx=None):
            if idx is not None:
                st["level_idx"] = max(0, min(int(idx), len(LEVELS) - 1))
            lv = _cur_level()
            slots = len(lv["target"])
            st["attempt"] = 0
            st["current"] = [None] * slots
            st["decoys_found"] = set()
            st["hints_used"] = 0
            st["over"] = False
            st["won"] = False

            subtitle_lbl.config(text=lv["title"])
            bank_box.config(text=f" {lv['bank_title']} ")

            # Reconstruir cuadrícula 6 x SLOTS
            for ch in grid_f.winfo_children():
                ch.destroy()
            st["tile_labels"] = []
            tile_w = 2 if slots >= 9 else (3 if slots >= 7 else 5)
            for r in range(MAX_ATTEMPTS):
                row_f = tk.Frame(grid_f, bg=theme["input_bg"])
                row_f.pack(fill=tk.X, pady=2)
                tk.Label(row_f, text=f"{r + 1}.", font=("Consolas", 7, "bold"), width=2,
                         fg=theme["border"], bg=theme["input_bg"]).pack(side=tk.LEFT, padx=(0, 3))
                row_tiles = []
                for c in range(slots):
                    lbl = tk.Label(
                        row_f, text="──", font=("Consolas", 9, "bold"), width=tile_w, pady=4,
                        bg=theme["bg"], fg=theme["text"], bd=1, relief="solid", cursor="hand2"
                    )
                    lbl.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
                    lbl.bind("<Button-1>", lambda e, rr=r, cc=c: remove_slot(rr, cc))
                    row_tiles.append(lbl)
                st["tile_labels"].append(row_tiles)

            # Construir banco de 10 fichas (únicas + señuelos)
            unique_real = list(dict.fromkeys(lv["target"]))
            decoys = []
            for pool, cnt in lv["decoy_groups"]:
                decoys.extend(random.sample(pool, cnt))
            bank = unique_real + decoys
            random.shuffle(bank)
            st["bank"] = bank

            for br in bank_rows:
                for ch in br.winfo_children():
                    ch.destroy()
            st["bank_btns"].clear()
            for i_b, tok in enumerate(bank):
                row_parent = bank_rows[0] if i_b < 5 else bank_rows[1]
                b = tk.Button(
                    row_parent, text=tok, font=("Consolas", 9, "bold"),
                    bg=theme["bg"], fg=theme["text"], bd=1, relief="solid",
                    cursor="hand2", pady=3, command=lambda tk_v=tok: pick_token(tk_v)
                )
                b.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
                st["bank_btns"][tok] = b

            att_lbl.config(text=f"INTENTO 1/{MAX_ATTEMPTS}", fg="#58d5ff")
            hint_btn.config(text=f"📡 Pista ({len(lv['hints'])})", state=tk.NORMAL)
            submit_btn.config(state=tk.NORMAL)
            rep_tip = " (puedes repetir fichas)" if lv["allow_repeat"] else ""
            status_lbl.config(
                text=f"Coloca {slots} fichas en orden{rep_tip} y pulsa ⚡ Probar Señal.",
                fg=theme["text"]
            )
            _refresh_tabs()
            _refresh_active_row()
            _refresh_bank_buttons()
            _render_note_card()

        # Disponer pestañas de niveles en 2 filas limpias (10 niveles = 5+5, 11+ niveles = 6 por fila)
        per_row = 6 if len(LEVELS) > 10 else 5
        tab_font = ("Consolas", 6, "bold") if per_row >= 6 else ("Consolas", 7, "bold")
        tab_padx = 1 if per_row >= 6 else 2
        tab_row_frames = []
        for idx, lv in enumerate(LEVELS):
            row_i = idx // per_row
            if row_i >= len(tab_row_frames):
                rf = tk.Frame(tabs_row, bg=theme["bg"])
                rf.pack(fill=tk.X, pady=(0, 2))
                tab_row_frames.append(rf)
            tb = tk.Button(
                tab_row_frames[row_i], text=lv["tab"], font=tab_font,
                bg=theme["input_bg"], fg=theme["text"], bd=1, relief="solid",
                cursor="hand2", pady=2, padx=tab_padx, command=lambda i=idx: load_level(i)
            )
            tb.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=tab_padx)
            tab_btns.append(tb)

        tk.Button(
            act_row, text="⌫ Borrar", font=("Consolas", 8, "bold"),
            bg=theme["bg"], fg=theme["text"], bd=1, relief="solid", cursor="hand2", pady=3,
            command=backspace_slot
        ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        hint_btn = tk.Button(
            act_row, text="📡 Pista (2)", font=("Consolas", 8, "bold"),
            bg=theme["bg"], fg="#58d5ff", bd=1, relief="solid", cursor="hand2", pady=3,
            command=use_hint
        )
        hint_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        submit_btn = tk.Button(
            act_row, text="⚡ Probar Señal", font=("Consolas", 8, "bold"),
            bg="#238636", fg="#ffffff", bd=0, cursor="hand2", pady=4,
            command=submit_attempt
        )
        submit_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        tk.Button(
            act_row, text="🔄", font=("Consolas", 8, "bold"), width=3,
            bg=theme["bg"], fg="#ffd54f", bd=1, relief="solid", cursor="hand2", pady=3,
            command=lambda: load_level()
        ).pack(side=tk.LEFT, padx=(2, 0))

        dw._debug_load_level = load_level
        dw._debug_submit = submit_attempt
        dw._debug_pick = pick_token
        dw._debug_hint = use_hint
        dw._debug_state = st
        load_level(st["level_idx"])
        dw.bind("<Return>", submit_attempt)
        dw.bind("<BackSpace>", lambda e: backspace_slot())
        dw.bind("<Escape>", lambda e: dw.destroy())
        dw.focus_force()

    def open_antenna_radio_window(self, debug_unlock=False):
        """📻 Radio Espacial Pixel Art (soporta leaks v1.2.7–v1.2.9 y Radio completa v1.3.0)."""
        r_stage = "full" if debug_unlock else self._get_radio_stage()
        if r_stage == "none":
            self.show_speech_bubble("🚧 La Radio aún no está disponible en esta versión.", duration_ms=2600)
            return
        d_init = self._load_economy_data()
        if r_stage == "full" and not self._sat_has_part("antenna", d_init) and not debug_unlock:
            self.show_speech_bubble("¡Necesitas comprar la 📡 Antena Largo Alcance en Expansiones!", duration_ms=2800)
            self.open_satellite_expansions()
            return
        if hasattr(self, "radio_win") and self.radio_win and self.radio_win.winfo_exists():
            try:
                self.radio_win.destroy()
            except Exception:
                pass

        pal = self.current_palette
        theme = PALETTE_THEMES[pal]
        lcd_colors = {
            "verde": ("#e0f8d0", "#081820"),
            "marte": ("#f7e7c6", "#1e0f0a"),
            "cyber": ("#ffffc8", "#0c0e0b"),
            "hielo": ("#d0f4ff", "#07131b"),
        }
        mid_lcd_colors = {
            "verde": ("#b7d9a0", "#081820"),
            "marte": ("#f0aa64", "#1e0f0a"),
            "cyber": ("#fae678", "#0c0e0b"),
            "hielo": ("#96d2eb", "#07131b"),
        }
        lcd_bg, lcd_fg = (mid_lcd_colors if r_stage in ("mid_wave", "mid_leaks") else lcd_colors).get(pal, ("#e0f8d0", "#081820"))
        sky_colors = {
            "verde": "#142a36",
            "marte": "#2d1a14",
            "cyber": "#1a1f18",
            "hielo": "#102838",
        }
        sky_bg = sky_colors.get(pal, "#142a36")

        rw = tk.Toplevel(self.root)
        self.radio_win = rw
        rw.title("Radio Espacial - Martes")
        rw.attributes("-topmost", True)
        rw.overrideredirect(True)
        rw.config(bg=theme["border"])

        pw = 396
        ph = 388 if r_stage in ("broken", "mid_wave") else 434
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        rw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            rw._dx, rw._dy = e.x, e.y
        def do_drag(e):
            rw.geometry(f"+{rw.winfo_x() + e.x - rw._dx}+{rw.winfo_y() + e.y - rw._dy}")

        inner = tk.Frame(rw, bg=theme["bg"])
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        # 1) Canvas principal de la Radio Pixel Art (384x320 = 48x40 x8)
        radio_cv = tk.Canvas(inner, width=384, height=320, bg=sky_bg, highlightthickness=0)
        radio_cv.pack(padx=4, pady=(4, 0))

        # Barra superior discreta dentro del cielo transparente del canvas (y=0..48)
        title_map = {
            "broken": "📻 RADIO DESTROZADA",
            "mid_wave": "📻 RADIO (PROTOTIPO)",
            "mid_leaks": "📻 RADIO (v1.2.9)",
            "full": "📻 RADIO ESPACIAL",
        }
        badge_map = {
            "broken": ("SIN ENERGÍA", "#ff7b72"),
            "mid_wave": ("ONDA ÚNICA", "#58ff8a"),
            "mid_leaks": ("3 FRECUENCIAS", "#ffd54f"),
            "full": ("DUCK OS FM", "#58ff8a"),
        }
        b_txt, b_col = badge_map.get(r_stage, ("DUCK OS FM", "#58ff8a"))
        title_txt = radio_cv.create_text(
            14, 16, text=title_map.get(r_stage, "📻 RADIO ESPACIAL"),
            font=("Consolas", 8, "bold"),
            fill="#ff7b72" if r_stage == "broken" else theme["accent"], anchor="w"
        )
        station_badge = radio_cv.create_text(215, 16, text=b_txt, font=("Consolas", 8, "bold"),
                                             fill=b_col, anchor="center")
        close_lbl = tk.Label(radio_cv, text="✕", font=("Consolas", 11, "bold"),
                             fg=theme["border"], bg=sky_bg, cursor="hand2")
        close_win_id = radio_cv.create_window(370, 16, window=close_lbl, anchor="center")
        close_lbl.bind("<Button-1>", lambda e: rw.destroy())

        pal_frames = self.frames.get(pal, {})

        # =====================================================================
        # MODO LEAK v1.2.7: RADIO DESTROZADA (NO FUNCIONA, CHISPAS)
        # =====================================================================
        if r_stage == "broken":
            broken_spr = pal_frames.get("radio_broken") or pal_frames.get("radio_0")
            if broken_spr:
                radio_cv._spr_ref = broken_spr
                radio_cv.create_image(0, 0, anchor="nw", image=broken_spr)

            info_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
            info_f.pack(fill=tk.X, padx=6, pady=(4, 6))
            msg_lbl = tk.Label(
                info_f,
                text="⚠️ Radio destrozada (v1.2.7): no enciende, tiene cables sueltos y la antena está partida.",
                font=("Consolas", 7), fg="#ff7b72", bg=theme["input_bg"],
                wraplength=364, justify=tk.LEFT, anchor="w"
            )
            msg_lbl.pack(fill=tk.X, padx=8, pady=7)

            spark_spots = [
                (344, 120), (336, 126), (72, 174), (176, 168), (206, 178), (192, 224)
            ]
            broken_msgs = [
                "⚠️ *BZZZT* — Radio destrozada. No responde, le faltan piezas y la antena está partida.",
                "💥 *CHISPAS* — Los cables internos están sueltos... habrá que esperar una reparación.",
                "🔌 *CLIC* — El dial está roto y la pantalla ni siquiera prende.",
            ]
            b_st = {"tick": 0, "msg_i": 0, "sparks": [], "burst": 0}

            def spawn_sparks(count=3):
                for sid in b_st["sparks"]:
                    radio_cv.delete(sid)
                b_st["sparks"].clear()
                for _ in range(count):
                    sx, sy = random.choice(spark_spots)
                    ox = sx + random.randint(-12, 12)
                    oy = sy + random.randint(-10, 10)
                    sc = random.choice(["#ffd54f", "#ff6e5a", "#58d5ff", "#ffffff"])
                    b_st["sparks"].append(
                        radio_cv.create_rectangle(ox, oy, ox + 4, oy + 4, fill=sc, outline="")
                    )

            def on_broken_down(e):
                if e.y >= 70:
                    b_st["burst"] = 3
                    spawn_sparks(7)
                    msg_lbl.config(text=broken_msgs[b_st["msg_i"] % len(broken_msgs)], fg="#ffd54f")
                    b_st["msg_i"] += 1
                    radio_cv.itemconfig(station_badge, text="*BZZZT*", fill="#ffd54f")
                start_drag(e)

            radio_cv.bind("<Button-1>", on_broken_down)
            radio_cv.bind("<B1-Motion>", do_drag)

            def anim_broken():
                if not rw.winfo_exists() or not radio_cv.winfo_exists():
                    return
                b_st["tick"] += 1
                if b_st["burst"] > 0:
                    b_st["burst"] -= 1
                    spawn_sparks(5)
                elif b_st["tick"] % 4 == 0:
                    spawn_sparks(2)
                    radio_cv.itemconfig(station_badge, text="SIN ENERGÍA", fill="#ff7b72")
                else:
                    for sid in b_st["sparks"]:
                        radio_cv.delete(sid)
                    b_st["sparks"].clear()
                rw.after(220, anim_broken)

            anim_broken()
            rw.bind("<Escape>", lambda e: rw.destroy())
            rw.focus_force()
            return

        # =====================================================================
        # MODO LEAK v1.2.8: RADIO GRATIS QUE SOLO REPRODUCE UNA ONDA
        # =====================================================================
        if r_stage == "mid_wave":
            mid_spr = pal_frames.get("radio_mid") or pal_frames.get("radio_0")
            if mid_spr:
                radio_cv._spr_ref = mid_spr
                radio_cv.create_image(0, 0, anchor="nw", image=mid_spr)

            # Pantalla LCD fija indicando solo señal de onda
            radio_cv.create_text(135, 276, text="~ ~ ~ ~", font=("Consolas", 11, "bold"), fill=lcd_fg)
            wave_line = radio_cv.create_line(46, 219, 338, 219, fill="#081820", width=3)
            wave_glow = radio_cv.create_line(46, 219, 338, 219, fill="#58ff8a", width=2)

            info_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
            info_f.pack(fill=tk.X, padx=6, pady=(4, 6))
            msg_lbl = tk.Label(
                info_f,
                text="📻 Radio gratuita (v1.2.8): solo reproduce una onda constante. Aún no puede sintonizar estaciones.",
                font=("Consolas", 7), fg=theme["text"], bg=theme["input_bg"],
                wraplength=364, justify=tk.LEFT, anchor="w"
            )
            msg_lbl.pack(fill=tk.X, padx=8, pady=7)

            w_st = {"phase": 0.0, "amp": 6.5}

            def on_wave_down(e):
                if 40 <= e.x <= 344 and 204 <= e.y <= 296:
                    w_st["amp"] = 9.0
                    msg_lbl.config(
                        text="📡 *bzzzz-oooooh* — La onda sigue fija... parece esperar una futura actualización.",
                        fg="#58ff8a"
                    )
                start_drag(e)

            radio_cv.bind("<Button-1>", on_wave_down)
            radio_cv.bind("<B1-Motion>", do_drag)

            def anim_wave():
                if not rw.winfo_exists() or not radio_cv.winfo_exists():
                    return
                w_st["phase"] += 0.42
                if w_st["amp"] > 6.5:
                    w_st["amp"] = max(6.5, w_st["amp"] - 0.35)
                pts = []
                for x in range(46, 339, 6):
                    y = 218.5 + math.sin((x - 46) * 0.065 + w_st["phase"]) * w_st["amp"]
                    pts.extend((x, y))
                radio_cv.coords(wave_line, *pts)
                radio_cv.coords(wave_glow, *pts)
                rw.after(65, anim_wave)

            anim_wave()
            rw.bind("<Escape>", lambda e: rw.destroy())
            rw.focus_force()
            return

        # =====================================================================
        # MODO LEAK v1.2.9: RADIO MEDIO FUNCIONAL (SOLO 3 ESTACIONES: RAM, GRAVEDAD, SATÉLITE)
        # =====================================================================
        if r_stage == "mid_leaks":
            mid_spr = pal_frames.get("radio_mid") or pal_frames.get("radio_0")
            radio_img_item = radio_cv.create_image(0, 0, anchor="nw", image=mid_spr) if mid_spr else None
            if mid_spr:
                radio_cv._spr_ref = mid_spr

            # Aguja sobre la barra de dial (x=42..342, y=208..232)
            needle_item = radio_cv.create_rectangle(204, 210, 210, 230, fill="#e53935", outline="#081820", width=1)
            static_dots = []

            freq_var = tk.StringVar(value="64.0")
            freq_ent = tk.Entry(
                radio_cv, textvariable=freq_var, font=("Consolas", 11, "bold"),
                justify="right", bd=0, highlightthickness=0,
                bg=lcd_bg, fg=lcd_fg, insertbackground=lcd_fg
            )
            freq_win_id = radio_cv.create_window(135, 276, window=freq_ent, width=102, height=22)

            tune_btn = tk.Button(
                radio_cv, text="📡 Sintonizar", font=("Consolas", 8, "bold"),
                bg=theme["input_bg"], fg=theme["accent"], activebackground=theme["accent"], activeforeground="#000000",
                bd=1, relief="solid", cursor="hand2"
            )
            tune_win_id = radio_cv.create_window(302, 275, window=tune_btn, width=114, height=26)

            info_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
            info_f.pack(fill=tk.X, padx=6, pady=(4, 6))

            msg_lbl = tk.Label(
                info_f,
                text="📻 Radio medio funcional (v1.2.9): solo captan señal 3 estaciones secretas (marcas del dial).",
                font=("Consolas", 7), fg=theme["text"], bg=theme["input_bg"],
                wraplength=364, justify=tk.LEFT, anchor="w"
            )
            msg_lbl.pack(fill=tk.X, padx=8, pady=(5, 4))

            ctrl_row = tk.Frame(info_f, bg=theme["input_bg"])
            ctrl_row.pack(fill=tk.X, padx=6, pady=(0, 3))

            presets_row = tk.Frame(info_f, bg=theme["input_bg"])
            presets_row.pack(fill=tk.X, padx=6, pady=(0, 5))

            # 3 únicas estaciones activas en v1.2.9 (alineadas con las 3 marcas verdes del sprite)
            LEAK_STATIONS = {
                "9.8": ("GRAVEDAD 9.8", "gravity"),
                "64": ("RAMART 64.0", "ram"),
                "110": ("GHOSTSAT 110", "ghostsat"),
            }
            flipped_mid_cache = {"img": None}
            ml_st = {
                "freq": "64",
                "mode": "static",
                "flipped": False,
                "drag_scale": False,
                "saved_texts": {},
            }

            def _norm_ml_freq(raw):
                s = str(raw or "").strip().lower().replace("fm", "").replace("mhz", "").replace(",", ".").strip()
                if not s:
                    return ""
                try:
                    val = float(s)
                except Exception:
                    return s
                if abs(val - round(val)) < 1e-6:
                    return str(int(round(val)))
                return f"{val:.1f}"

            def _update_ml_needle(f_str):
                try:
                    fv = float(f_str)
                except Exception:
                    fv = 50.0
                frac = max(0.0, min(1.0, fv / 115.0))
                nx = int(46 + frac * 290)
                col_n = "#58ff8a" if ml_st["mode"] == "signal" else "#e53935"
                radio_cv.coords(needle_item, nx - 3, 210, nx + 3, 230)
                radio_cv.itemconfig(needle_item, fill=col_n, state="hidden" if ml_st["flipped"] else "normal")

            def _set_ml_flipped(is_flipped):
                if not radio_img_item or not mid_spr or not radio_cv.winfo_exists():
                    return
                if is_flipped:
                    if flipped_mid_cache["img"] is None:
                        flipped_mid_cache["img"] = self._flip_photoimage_180(mid_spr, pixel_scale=8)
                    spr_use = flipped_mid_cache["img"]
                else:
                    spr_use = mid_spr
                radio_cv._spr_ref = spr_use
                radio_cv.itemconfig(radio_img_item, image=spr_use)

            def trigger_ml_gravity():
                if ml_st["flipped"]:
                    return
                ml_st["flipped"] = True
                for wid in (freq_win_id, tune_win_id, needle_item):
                    radio_cv.itemconfig(wid, state="hidden")
                _set_ml_flipped(True)
                ml_st["saved_texts"] = {
                    "title": radio_cv.itemcget(title_txt, "text"),
                    "badge": radio_cv.itemcget(station_badge, "text"),
                }
                radio_cv.itemconfig(title_txt, text=self._upside_down_text(ml_st["saved_texts"]["title"]))
                radio_cv.itemconfig(station_badge, text=self._upside_down_text("GRAVEDAD INVERTIDA"), fill="#ff7b72")
                radio_cv.pack_forget()
                info_f.pack_forget()
                info_f.pack(fill=tk.X, padx=6, pady=(6, 4))
                radio_cv.pack(padx=4, pady=(0, 4))
                orig_x, orig_y = rw.winfo_x(), rw.winfo_y()
                rw.config(bg="#ff7b72")
                rw.geometry(f"{pw}x{ph}+{orig_x}+{max(6, orig_y - 16)}")

                def countdown_ml_grav(sec_left=5):
                    if not rw.winfo_exists():
                        return
                    if sec_left > 0:
                        msg_lbl.config(
                            text=self._upside_down_text(f"GRAVEDAD INVERTIDA: {sec_left}s"),
                            fg="#ff7b72"
                        )
                        rw.after(1000, lambda: countdown_ml_grav(sec_left - 1))
                    else:
                        ml_st["flipped"] = False
                        rw.config(bg=theme["border"])
                        info_f.pack_forget()
                        radio_cv.pack_forget()
                        radio_cv.pack(padx=4, pady=(4, 0))
                        info_f.pack(fill=tk.X, padx=6, pady=(4, 6))
                        _set_ml_flipped(False)
                        radio_cv.itemconfig(freq_win_id, state="normal")
                        radio_cv.itemconfig(tune_win_id, state="normal")
                        _update_ml_needle(ml_st["freq"])
                        radio_cv.itemconfig(title_txt, text=ml_st["saved_texts"]["title"])
                        radio_cv.itemconfig(station_badge, text="GRAVEDAD 9.8", fill="#ffd54f")
                        msg_lbl.config(text="🙃 Gravedad restaurada en la radio (v1.2.9).", fg="#88ff88")
                        rw.geometry(f"{pw}x{ph}+{orig_x}+{orig_y}")

                countdown_ml_grav(5)

            def tune_ml(raw_freq, trigger_action=True):
                if ml_st["flipped"]:
                    return
                nf = _norm_ml_freq(raw_freq)
                if not nf:
                    return
                ml_st["freq"] = nf
                freq_var.set(nf if "." in nf else f"{nf}.0")

                if nf in LEAK_STATIONS:
                    ml_st["mode"] = "signal"
                    st_name, action = LEAK_STATIONS[nf]
                    radio_cv.itemconfig(station_badge, text=st_name, fill="#58ff8a")
                    _update_ml_needle(nf)
                    if not trigger_action:
                        msg_lbl.config(
                            text="📻 Radio v1.2.9: prueba sintonizar las 3 marcas del dial (9.8, 64.0 o 110.0).",
                            fg="#ffd54f"
                        )
                        return
                    if action == "ram":
                        d_k = self._load_economy_data()
                        s_k = self._ensure_satellite_fleet(d_k)
                        s_k["ram_chip_unlocked"] = True
                        self._save_economy_data(d_k)
                        msg_lbl.config(text="💾 Frecuencia 64.0 FM: ¡Chip RAM detectado! Martes lo observa...", fg="#58ff8a")
                        self.play_ramart_animation()
                    elif action == "gravity":
                        trigger_ml_gravity()
                    elif action == "ghostsat":
                        msg_lbl.config(text="👻 Frecuencia 110.0 FM: ¡Eco del satélite fantasma interceptado!", fg="#d1a6ff")
                        self.open_ghostsat_radar()
                else:
                    ml_st["mode"] = "static"
                    radio_cv.itemconfig(station_badge, text="ESTÁTICA", fill="#ff7b72")
                    msg_lbl.config(
                        text="📡 Solo estática... esta radio (v1.2.9) únicamente capta 3 frecuencias.",
                        fg="#8b949e"
                    )
                    _update_ml_needle(nf)

            def nudge_ml(delta):
                try:
                    v = float(str(freq_var.get()).replace(",", "."))
                except Exception:
                    v = 64.0
                v = max(0.0, min(115.0, round(v + delta, 1)))
                tune_ml(f"{v:.1f}", trigger_action=True)

            tune_btn.config(command=lambda: tune_ml(freq_var.get(), trigger_action=True))
            freq_ent.bind("<Return>", lambda e: tune_ml(freq_var.get(), trigger_action=True))

            def on_ml_down(e):
                if ml_st["flipped"]:
                    start_drag(e)
                    return
                # Clic directo en las 3 marcas verdes de radio_mid (x=48..63, 192..207, 320..335)
                if 40 <= e.x <= 344 and 204 <= e.y <= 236:
                    if 44 <= e.x <= 74:
                        tune_ml("9.8", trigger_action=True)
                        return
                    if 186 <= e.x <= 214:
                        tune_ml("64.0", trigger_action=True)
                        return
                    if 314 <= e.x <= 342:
                        tune_ml("110.0", trigger_action=True)
                        return
                    ml_st["drag_scale"] = True
                    f_val = round(max(0.0, min(115.0, ((e.x - 46.0) / 290.0) * 115.0)), 1)
                    tune_ml(f"{f_val:.1f}", trigger_action=True)
                    return
                if 24 <= e.x <= 64 and 256 <= e.y <= 296:
                    nudge_ml(-0.1 if e.x < 44 else 0.1)
                    return
                ml_st["drag_scale"] = False
                start_drag(e)

            def on_ml_move(e):
                if ml_st["drag_scale"] and not ml_st["flipped"]:
                    f_val = round(max(0.0, min(115.0, ((e.x - 46.0) / 290.0) * 115.0)), 1)
                    tune_ml(f"{f_val:.1f}", trigger_action=False)
                else:
                    do_drag(e)

            def on_ml_up(e):
                if ml_st["drag_scale"]:
                    ml_st["drag_scale"] = False
                    tune_ml(freq_var.get(), trigger_action=True)

            def on_ml_wheel(e):
                if ml_st["flipped"]:
                    return
                step = 1.0 if (getattr(e, "state", 0) & 0x0001) else 0.1
                if getattr(e, "num", None) == 4 or getattr(e, "delta", 0) > 0:
                    nudge_ml(step)
                elif getattr(e, "num", None) == 5 or getattr(e, "delta", 0) < 0:
                    nudge_ml(-step)

            radio_cv.bind("<Button-1>", on_ml_down)
            radio_cv.bind("<B1-Motion>", on_ml_move)
            radio_cv.bind("<ButtonRelease-1>", on_ml_up)
            radio_cv.bind("<MouseWheel>", on_ml_wheel)
            radio_cv.bind("<Button-4>", on_ml_wheel)
            radio_cv.bind("<Button-5>", on_ml_wheel)

            for lbl_d, dlt in [("-1", -1.0), ("-0.1", -0.1), ("+0.1", 0.1), ("+1", 1.0)]:
                tk.Button(ctrl_row, text=lbl_d, font=("Consolas", 7, "bold"), bg=theme["bg"], fg=theme["text"],
                          bd=1, relief="solid", cursor="hand2", pady=1,
                          command=lambda dv=dlt: nudge_ml(dv)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)

            for p_freq, p_lbl in [("9.8", "9.8 🙃 Gravedad"), ("64.0", "64.0 💾 RAM"), ("110.0", "110.0 👻 Satélite")]:
                tk.Button(presets_row, text=p_lbl, font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#ffd54f",
                          bd=1, relief="solid", cursor="hand2", pady=1,
                          command=lambda pf=p_freq: tune_ml(pf, trigger_action=True)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)

            def anim_ml_static():
                if not rw.winfo_exists() or not radio_cv.winfo_exists():
                    return
                for did in static_dots:
                    radio_cv.delete(did)
                static_dots.clear()
                if not ml_st["flipped"] and ml_st["mode"] == "static":
                    for _ in range(14):
                        sx_p = random.randint(46, 336)
                        sy_p = random.randint(211, 224)
                        static_dots.append(radio_cv.create_rectangle(sx_p, sy_p, sx_p + 4, sy_p + 3, fill="#346856", outline=""))
                rw.after(260, anim_ml_static)

            tune_ml("64.0", trigger_action=False)
            anim_ml_static()
            rw.bind("<Escape>", lambda e: rw.destroy())
            rw.focus_force()
            return

        # =====================================================================
        # MODO COMPLETO v1.3.0: RADIO ESPACIAL (6 FRAMES + ARG + COMPARTIMENTO MORADO)
        # =====================================================================
        radio_sprites = [pal_frames.get(f"radio_{i}") for i in range(6)]
        radio_img_item = radio_cv.create_image(0, 0, anchor="nw", image=radio_sprites[0]) if radio_sprites[0] else None

        # Aguja animada sobre la barra de dial (x=42..342, y=208..232)
        needle_item = radio_cv.create_rectangle(240, 210, 246, 230, fill="#ff4d4d", outline="#1f072f", width=1)
        static_dots = []

        # Entrada de frecuencia DENTRO de la pantalla LCD de la propia radio (x=82..182, y=264..288)
        freq_var = tk.StringVar(value="95.6")
        freq_ent = tk.Entry(
            radio_cv, textvariable=freq_var, font=("Consolas", 11, "bold"),
            justify="right", bd=0, highlightthickness=0,
            bg=lcd_bg, fg=lcd_fg, insertbackground=lcd_fg
        )
        freq_win_id = radio_cv.create_window(131, 276, window=freq_ent, width=96, height=22)

        # Botón Sintonizar sobre el espacio libre inferior derecho del chasis (x=244..360, y=260..290)
        tune_btn = tk.Button(
            radio_cv, text="📡 Sintonizar", font=("Consolas", 8, "bold"),
            bg=theme["input_bg"], fg=theme["accent"], activebackground=theme["accent"], activeforeground="#000000",
            bd=1, relief="solid", cursor="hand2"
        )
        tune_win_id = radio_cv.create_window(302, 275, window=tune_btn, width=114, height=26)

        # Compartimento Secreto: Entry de 12 caracteres DENTRO de la pantalla morada superior (x=58..206, y=82..110)
        code_var = tk.StringVar(value="")
        def _val_code(new_val):
            return len(new_val) <= 12
        vcmd = (rw.register(_val_code), "%P")
        code_ent = tk.Entry(
            radio_cv, textvariable=code_var, font=("Consolas", 11, "bold"),
            justify="center", validate="key", validatecommand=vcmd,
            bd=0, highlightthickness=0,
            bg="#48265f", fg="#ffd54f", insertbackground="#ffd54f"
        )
        send_code_btn = tk.Button(
            radio_cv, text="⚡", font=("Consolas", 10, "bold"),
            bg="#6e268c", fg="#ffd54f", activebackground="#ffd54f", activeforeground="#1f072f",
            bd=1, relief="solid", cursor="hand2"
        )
        code_win_id = radio_cv.create_window(132, 96, window=code_ent, width=144, height=26, state="hidden")
        send_win_id = radio_cv.create_window(228, 96, window=send_code_btn, width=28, height=26, state="hidden")

        # 2) Franja inferior compacta de transmisión + presets rápidos + micro-dial
        info_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        info_f.pack(fill=tk.X, padx=6, pady=(4, 6))

        msg_lbl = tk.Label(
            info_f, text="📡 Sintoniza una estación FM (o gira la perilla / barra).",
            font=("Consolas", 7), fg=theme["text"], bg=theme["input_bg"],
            wraplength=364, justify=tk.LEFT, anchor="w"
        )
        msg_lbl.pack(fill=tk.X, padx=8, pady=(5, 4))

        ctrl_row = tk.Frame(info_f, bg=theme["input_bg"])
        ctrl_row.pack(fill=tk.X, padx=6, pady=(0, 3))

        presets_row = tk.Frame(info_f, bg=theme["input_bg"])
        presets_row.pack(fill=tk.X, padx=6, pady=(0, 5))

        # Secuencia ARG exacta: 6.4 -> 61 -> 72 -> 74 -> 65 -> 73 ("martes" en hex)
        SECRET_SEQ = ["6.4", "61", "72", "74", "65", "73"]
        NORMAL_STATIONS = {
            "88.5": (
                "MARTE CLÁSICA",
                [
                    "🪐 Noticias de Marte: tormenta de polvo ligera sobre el cráter Jezero.",
                    "🪐 Curiosidad: un día marciano dura 24h 39m. ¡Más tiempo para dormir!",
                    "🪐 Anuncio: las semillas estelares crecieron un 12% más brillantes hoy.",
                ],
            ),
            "95.6": (
                "DUCK OS FM",
                [
                    "🦆 Boletín Duck OS: ¡no olvides revisar tus fragmentos de código!",
                    "🦆 Radio Duck OS: transmitiendo en 8 bits desde la órbita baja.",
                    "🦆 Dato técnico: si escuchas estática rara en frecuencias bajas... tal vez haya un patrón.",
                ],
            ),
            "101.4": (
                "CRÁTER COMEDY",
                [
                    "😂 ¿Por qué el astronauta rompió con su novia? Necesitaba más espacio.",
                    "😂 ¿Qué come un satélite en el desayuno? ¡Ondas con leche!",
                    "😂 Dos marcianos miran una PC: '¡Mira, tienen un Martes atrapado en la pantalla!'",
                ],
            ),
            "104.2": (
                "CLIMA ORBITAL",
                [
                    "☀️ Clima orbital: viento solar moderado, ideal para paneles solares.",
                    "☄️ Alerta de meteoritos pequeños cerca del sector norte.",
                    "🌌 Noche despejada: perfecta para usar el Telescopio Orbital.",
                ],
            ),
        }

        flipped_sprite_cache = {}
        r_state = {
            "freq": "95.6",
            "mode": "signal",  # "signal" | "static" | "arg_static" | "opening" | "secret"
            "frame_idx": 0,
            "arg_step": 0,
            "arg_timer": None,
            "unlocked": bool(debug_unlock),
            "tick": 0,
            "flipped": False,
            "flip_saved_texts": {},
            "last_weather_bonus": 0.0,
            "drag_scale": False,
        }

        def _norm_freq(raw):
            s = str(raw or "").strip().lower().replace("fm", "").replace("mhz", "").replace(",", ".").strip()
            if not s:
                return ""
            try:
                val = float(s)
            except Exception:
                return s
            if abs(val - round(val)) < 1e-6:
                return str(int(round(val)))
            return f"{val:.1f}"

        def _set_radio_frame(idx):
            r_state["frame_idx"] = idx
            if not radio_img_item or not radio_cv.winfo_exists():
                return
            spr = radio_sprites[idx] if 0 <= idx < len(radio_sprites) else None
            if not spr:
                return
            if r_state["flipped"]:
                if idx not in flipped_sprite_cache:
                    flipped_sprite_cache[idx] = self._flip_photoimage_180(spr, pixel_scale=8)
                spr_use = flipped_sprite_cache[idx]
            else:
                spr_use = spr
            radio_cv._spr_ref = spr_use
            radio_cv.itemconfig(radio_img_item, image=spr_use)

        def _update_needle(freq_str):
            try:
                fv = float(freq_str)
            except Exception:
                fv = 50.0
            frac = max(0.0, min(1.0, fv / 115.0))
            nx = int(46 + frac * 290)
            col_n = "#6e268c" if r_state["mode"] in ("arg_static", "opening", "secret") else "#e53935"
            radio_cv.coords(needle_item, nx - 3, 210, nx + 3, 230)
            radio_cv.itemconfig(needle_item, fill=col_n, state="hidden" if r_state["flipped"] else "normal")

        def _update_codes_counter():
            d_c = self._load_economy_data()
            found = self._ensure_satellite_fleet(d_c).get("radio_codes_found", [])
            return f"({len(found)}/16)"

        def open_secret_compartment(animate=True):
            if r_state["unlocked"] and radio_cv.itemcget(code_win_id, "state") == "normal":
                return
            r_state["unlocked"] = True
            d_u = self._load_economy_data()
            self._ensure_satellite_fleet(d_u)["radio_unlocked"] = True
            self._save_economy_data(d_u)
            self._check_achievements(d_u)

            def finish_open():
                if not rw.winfo_exists():
                    return
                r_state["mode"] = "secret"
                _set_radio_frame(5)
                radio_cv.itemconfig(code_win_id, state="normal")
                radio_cv.itemconfig(send_win_id, state="normal")
                radio_cv.itemconfig(station_badge, text="SECRETO 🔓", fill="#ffd54f")
                msg_lbl.config(
                    text=f"🔓 *CLIC* — Compartimento superior abierto {_update_codes_counter()}. Escribe un código (máx. 12) arriba.",
                    fg="#ffd54f"
                )
                _update_needle(r_state["freq"])
                code_ent.focus_set()

            if animate:
                r_state["mode"] = "opening"
                _set_radio_frame(2)
                radio_cv.itemconfig(station_badge, text="SEÑAL FIJADA", fill="#cb97a9")
                msg_lbl.config(text="🔓 *CLIC MECÁNICO...*", fg="#ffd54f")
                rw.after(250, lambda: rw.winfo_exists() and _set_radio_frame(3))
                def step_half_open():
                    if not rw.winfo_exists():
                        return
                    _set_radio_frame(4)
                    radio_cv.itemconfig(station_badge, text="ABRIENDO...", fill="#ffd54f")
                    msg_lbl.config(text="⚙️ Desplegando compartimento secreto...", fg="#ffd54f")
                rw.after(550, step_half_open)
                rw.after(1250, finish_open)
            else:
                finish_open()

        def _cancel_arg_timer():
            if r_state["arg_timer"] is not None:
                try:
                    rw.after_cancel(r_state["arg_timer"])
                except Exception:
                    pass
                r_state["arg_timer"] = None

        def _reset_arg_silent():
            r_state["arg_timer"] = None
            r_state["arg_step"] = 0
            if rw.winfo_exists() and not r_state["unlocked"] and r_state["mode"] == "arg_static":
                r_state["mode"] = "static"
                _set_radio_frame(0)
                radio_cv.itemconfig(station_badge, text="SIN SEÑAL", fill="#ff7b72")
                msg_lbl.config(text="📡 Solo estática cósmica... prueba otra estación FM.", fg="#8b949e")

        def tune_to(raw_freq):
            if r_state["flipped"]:
                return
            nf = _norm_freq(raw_freq)
            if not nf:
                return
            r_state["freq"] = nf
            freq_var.set(nf)

            # Secuencia secreta de 6 estaciones (10s de estática por cada una)
            if not r_state["unlocked"]:
                expected = SECRET_SEQ[r_state["arg_step"]]
                if nf == expected:
                    _cancel_arg_timer()
                    r_state["arg_step"] += 1
                    if r_state["arg_step"] >= len(SECRET_SEQ):
                        open_secret_compartment(animate=True)
                        return
                    r_state["mode"] = "arg_static"
                    _set_radio_frame(2)
                    _update_needle(nf)
                    radio_cv.itemconfig(station_badge, text="ESTÁTICA", fill="#cb97a9")
                    msg_lbl.config(text="📡 ~~~ kssshhh... estática... ~~~", fg="#ffd580")
                    r_state["arg_timer"] = rw.after(10000, _reset_arg_silent)
                    return
                elif nf == SECRET_SEQ[0]:
                    _cancel_arg_timer()
                    r_state["arg_step"] = 1
                    r_state["mode"] = "arg_static"
                    _set_radio_frame(2)
                    _update_needle(nf)
                    radio_cv.itemconfig(station_badge, text="ESTÁTICA", fill="#cb97a9")
                    msg_lbl.config(text="📡 ~~~ kssshhh... estática... ~~~", fg="#ffd580")
                    r_state["arg_timer"] = rw.after(10000, _reset_arg_silent)
                    return
                else:
                    _cancel_arg_timer()
                    r_state["arg_step"] = 0

            # Estaciones normales
            if nf in NORMAL_STATIONS:
                if not r_state["unlocked"]:
                    r_state["mode"] = "signal"
                    _set_radio_frame(0)
                st_name, msgs = NORMAL_STATIONS[nf]
                radio_cv.itemconfig(station_badge, text=st_name, fill="#58ff8a")
                extra = ""
                if nf == "104.2" and (time.time() - r_state["last_weather_bonus"]) > 45:
                    r_state["last_weather_bonus"] = time.time()
                    d_w = self._load_economy_data()
                    d_w["mart_coins"] = d_w.get("mart_coins", 0) + 3
                    self._inc_stat("coins_earned", 3, d_w)
                    self._save_economy_data(d_w)
                    extra = " (+3 🪙 bonus climático)"
                msg_lbl.config(text=random.choice(msgs) + extra, fg=theme["text"])
            else:
                if not r_state["unlocked"]:
                    r_state["mode"] = "static"
                    _set_radio_frame(0)
                radio_cv.itemconfig(station_badge, text="ESTÁTICA", fill="#ff7b72")
                msg_lbl.config(text="📡 Solo estática cósmica... prueba otra estación FM.", fg="#8b949e")
            _update_needle(nf)

        def nudge_freq(delta):
            try:
                v = float(str(freq_var.get()).replace(",", "."))
            except Exception:
                v = 95.6
            v = max(0.0, min(115.0, round(v + delta, 1)))
            tune_to(f"{v:.1f}")

        tune_btn.config(command=lambda: tune_to(freq_var.get()))
        freq_ent.bind("<Return>", lambda e: tune_to(freq_var.get()))

        # Interacción directa con el sprite de la radio (barra de dial, perilla y arrastre)
        def on_canvas_down(e):
            if r_state["flipped"]:
                start_drag(e)
                return
            # Clic en la barra larga de frecuencia (x=40..344, y=204..236)
            if 40 <= e.x <= 344 and 204 <= e.y <= 236:
                r_state["drag_scale"] = True
                f_val = round(max(0.0, min(115.0, ((e.x - 46.0) / 290.0) * 115.0)), 1)
                tune_to(f"{f_val:.1f}")
                return
            # Clic en la perilla giratoria (x=24..64, y=256..296)
            if 24 <= e.x <= 64 and 256 <= e.y <= 296:
                nudge_freq(-0.1 if e.x < 44 else 0.1)
                return
            r_state["drag_scale"] = False
            start_drag(e)

        def on_canvas_move(e):
            if r_state["drag_scale"] and not r_state["flipped"]:
                f_val = round(max(0.0, min(115.0, ((e.x - 46.0) / 290.0) * 115.0)), 1)
                tune_to(f"{f_val:.1f}")
            else:
                do_drag(e)

        def on_canvas_up(e):
            r_state["drag_scale"] = False

        def on_wheel_tune(e):
            if r_state["flipped"]:
                return
            step = 1.0 if (getattr(e, "state", 0) & 0x0001) else 0.1
            if getattr(e, "num", None) == 4 or getattr(e, "delta", 0) > 0:
                nudge_freq(step)
            elif getattr(e, "num", None) == 5 or getattr(e, "delta", 0) < 0:
                nudge_freq(-step)

        radio_cv.bind("<Button-1>", on_canvas_down)
        radio_cv.bind("<B1-Motion>", on_canvas_move)
        radio_cv.bind("<ButtonRelease-1>", on_canvas_up)
        radio_cv.bind("<MouseWheel>", on_wheel_tune)
        radio_cv.bind("<Button-4>", on_wheel_tune)
        radio_cv.bind("<Button-5>", on_wheel_tune)

        for lbl_d, dlt in [("-1", -1.0), ("-0.1", -0.1), ("+0.1", 0.1), ("+1", 1.0)]:
            tk.Button(ctrl_row, text=lbl_d, font=("Consolas", 7, "bold"), bg=theme["bg"], fg=theme["text"],
                      bd=1, relief="solid", cursor="hand2", pady=1,
                      command=lambda dv=dlt: nudge_freq(dv)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)

        _dec_list = self._ensure_satellite_fleet(self._load_economy_data()).get("decrypted_signals", [])
        if len(_dec_list) > 0:
            tk.Button(ctrl_row, text=f"📜 Notas ({len(_dec_list)})", font=("Consolas", 7, "bold"), bg="#261f0d", fg="#ffd54f",
                      bd=1, relief="solid", cursor="hand2", pady=1, padx=4,
                      command=self.open_rasectfinder_notes_popup).pack(side=tk.LEFT, padx=(2, 1))
        else:
            tk.Button(ctrl_row, text="🔐", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#58d5ff",
                      bd=1, relief="solid", cursor="hand2", pady=1, padx=4,
                      command=self.open_signal_decryptor_minigame).pack(side=tk.LEFT, padx=(2, 1))

        for p_freq, p_lbl in [("88.5", "88.5 Marte"), ("95.6", "95.6 DuckOS"), ("101.4", "101.4 Humor"), ("104.2", "104.2 Clima")]:
            tk.Button(presets_row, text=p_lbl, font=("Consolas", 7), bg=theme["bg"], fg=theme["accent"],
                      bd=1, relief="solid", cursor="hand2", pady=1,
                      command=lambda pf=p_freq: tune_to(pf)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)

        def trigger_setgravity():
            """🙃 SETGRAVITY: voltea el sprite pixel art de la radio y su panel 180° boca abajo durante 5s."""
            if r_state["flipped"]:
                return
            r_state["flipped"] = True
            # Ocultar overlays mientras la radio está invertida
            for wid in (freq_win_id, tune_win_id, code_win_id, send_win_id, needle_item):
                radio_cv.itemconfig(wid, state="hidden")
            _set_radio_frame(r_state["frame_idx"])
            r_state["flip_saved_texts"] = {
                "msg": msg_lbl.cget("text"),
                "title": radio_cv.itemcget(title_txt, "text"),
                "badge": radio_cv.itemcget(station_badge, "text"),
            }
            radio_cv.itemconfig(title_txt, text=self._upside_down_text(r_state["flip_saved_texts"]["title"]))
            radio_cv.itemconfig(station_badge, text=self._upside_down_text("GRAVEDAD INVERTIDA"), fill="#ff7b72")
            # Mover la franja inferior arriba de la radio (boca abajo!)
            radio_cv.pack_forget()
            info_f.pack_forget()
            info_f.pack(fill=tk.X, padx=6, pady=(6, 4))
            radio_cv.pack(padx=4, pady=(0, 4))
            orig_x, orig_y = rw.winfo_x(), rw.winfo_y()
            rw.config(bg="#ff7b72")
            rw.geometry(f"{pw}x{ph}+{orig_x}+{max(6, orig_y - 16)}")

            def countdown_gravity(sec_left=5):
                if not rw.winfo_exists():
                    return
                if sec_left > 0:
                    msg_lbl.config(
                        text=self._upside_down_text(f"GRAVEDAD INVERTIDA: {sec_left}s"),
                        fg="#ff7b72"
                    )
                    rw.after(1000, lambda: countdown_gravity(sec_left - 1))
                else:
                    r_state["flipped"] = False
                    rw.config(bg=theme["border"])
                    info_f.pack_forget()
                    radio_cv.pack_forget()
                    radio_cv.pack(padx=4, pady=(4, 0))
                    info_f.pack(fill=tk.X, padx=6, pady=(4, 6))
                    _set_radio_frame(r_state["frame_idx"])
                    radio_cv.itemconfig(freq_win_id, state="normal")
                    radio_cv.itemconfig(tune_win_id, state="normal")
                    if r_state["unlocked"]:
                        radio_cv.itemconfig(code_win_id, state="normal")
                        radio_cv.itemconfig(send_win_id, state="normal")
                    _update_needle(r_state["freq"])
                    radio_cv.itemconfig(title_txt, text=r_state["flip_saved_texts"]["title"])
                    radio_cv.itemconfig(station_badge, text=r_state["flip_saved_texts"]["badge"], fill="#ffd54f")
                    msg_lbl.config(text=f"🙃 Gravedad restaurada {_update_codes_counter()}", fg="#88ff88")
                    rw.geometry(f"{pw}x{ph}+{orig_x}+{orig_y}")

            countdown_gravity(5)

        def submit_secret_code(event=None):
            if r_state["flipped"]:
                return
            code = code_var.get().strip().upper()[:12]
            code_var.set(code)
            if not code:
                return
            d_k = self._load_economy_data()
            s_k = self._ensure_satellite_fleet(d_k)
            found = s_k.setdefault("radio_codes_found", [])

            if code == "RAMART":
                if "RAMART" not in found:
                    found.append("RAMART")
                s_k["ram_chip_unlocked"] = True
                self._save_economy_data(d_k)
                msg_lbl.config(text=f"💾 RAMART aceptado! Martes observa el chip... {_update_codes_counter()}", fg="#58ff8a")
                code_var.set("")
                self.play_ramart_animation()
            elif code == "SETGRAVITY":
                if "SETGRAVITY" not in found:
                    found.append("SETGRAVITY")
                    self._save_economy_data(d_k)
                code_var.set("")
                trigger_setgravity()
            elif code == "EXTREMELEAK7":
                if "EXTREMELEAK7" not in found:
                    found.append("EXTREMELEAK7")
                    self._save_economy_data(d_k)
                msg_lbl.config(text=f"📐 EXTREMELEAK7 decodificado (7%)! {_update_codes_counter()}", fg="#58d5ff")
                code_var.set("")
                self.open_extremeleak7_blueprint()
            elif code == "GHOSTSAT":
                if "GHOSTSAT" not in found:
                    found.append("GHOSTSAT")
                    self._save_economy_data(d_k)
                msg_lbl.config(text=f"👻 GHOSTSAT interceptado! Eco anómalo en radar {_update_codes_counter()}", fg="#d1a6ff")
                code_var.set("")
                self.open_ghostsat_radar()
            elif code == "MOONBASE":
                if "MOONBASE" not in found:
                    found.append("MOONBASE")
                    self._save_economy_data(d_k)
                msg_lbl.config(text=f"🌙 MOONBASE decodificado! Coordenadas del Sector 04 {_update_codes_counter()}", fg="#ffd54f")
                code_var.set("")
                self.open_moonbase_map()
            elif code == "DUCKOS99":
                if "DUCKOS99" not in found:
                    found.append("DUCKOS99")
                    self._save_economy_data(d_k)
                msg_lbl.config(text=f"🦆 DUCKOS99 ejecutado! Error fatal de plumas {_update_codes_counter()}", fg="#58d5ff")
                code_var.set("")
                self.open_duckos99_bsod()
            elif code == "METEORRAIN":
                if "METEORRAIN" not in found:
                    found.append("METEORRAIN")
                    self._save_economy_data(d_k)
                msg_lbl.config(text=f"☄️ METEORRAIN activado! ¡Atrapa los meteoritos! {_update_codes_counter()}", fg="#ff9e44")
                code_var.set("")
                self.open_meteorrain_minigame()
            elif code == "WATERTREE":
                if "WATERTREE" not in found:
                    found.append("WATERTREE")
                    self._save_economy_data(d_k)
                msg_lbl.config(text=f"💧🌳 WATERTREE activado! Enfriando el núcleo IA... {_update_codes_counter()}", fg="#58d5ff")
                code_var.set("")
                self.open_watertree_window()
            elif code == "SECTSTORE":
                first_time = (not s_k.get("sectstore_unlocked")) and ("SECTSTORE" not in found)
                dirty = False
                if first_time:
                    d_k["mart_coins"] = d_k.get("mart_coins", 0) + 50
                    self._inc_stat("coins_earned", 50, d_k)
                    dirty = True
                if not s_k.get("sectstore_unlocked"):
                    s_k["sectstore_unlocked"] = True
                    dirty = True
                if "SECTSTORE" not in found:
                    found.append("SECTSTORE")
                    dirty = True
                if dirty:
                    self._save_economy_data(d_k)
                if first_time:
                    msg_lbl.config(
                        text=f"🛍️ SECTSTORE aceptado! +50 🪙 y llave v1.3.5 {_update_codes_counter()}",
                        fg="#cb97a9"
                    )
                else:
                    msg_lbl.config(
                        text=f"🛍️ SECTSTORE ya desbloqueado (llave v1.3.5 lista) {_update_codes_counter()}",
                        fg="#cb97a9"
                    )
                code_var.set("")
                self.open_sectstore_window(first_time=first_time)
            elif code == "COZYBUDDY":
                first_time = (not s_k.get("cozybuddy_unlocked")) and ("COZYBUDDY" not in found)
                dirty = False
                if first_time:
                    d_k["mart_coins"] = d_k.get("mart_coins", 0) + 50
                    self._inc_stat("coins_earned", 50, d_k)
                    dirty = True
                if not s_k.get("cozybuddy_unlocked"):
                    s_k["cozybuddy_unlocked"] = True
                    dirty = True
                if "COZYBUDDY" not in found:
                    found.append("COZYBUDDY")
                    dirty = True
                if dirty:
                    self._save_economy_data(d_k)
                if first_time:
                    msg_lbl.config(
                        text=f"🧸 COZYBUDDY aceptado! +50 🪙 y camita v1.3.5 {_update_codes_counter()}",
                        fg="#ffd54f"
                    )
                else:
                    msg_lbl.config(
                        text=f"🧸 COZYBUDDY ya desbloqueado (camita v1.3.5 lista) {_update_codes_counter()}",
                        fg="#ffd54f"
                    )
                code_var.set("")
                self.open_cozybuddy_window(first_time=first_time)
                self.show_plush_bed()
            elif code == "CHASEPLANE":
                first_time = (not s_k.get("chaseplane_unlocked")) and ("CHASEPLANE" not in found)
                dirty = False
                if not s_k.get("chaseplane_unlocked"):
                    s_k["chaseplane_unlocked"] = True
                    dirty = True
                if "CHASEPLANE" not in found:
                    found.append("CHASEPLANE")
                    dirty = True
                if dirty:
                    self._save_economy_data(d_k)
                if first_time:
                    msg_lbl.config(
                        text=f"✈️ CHASEPLANE aceptado! Avión RC desbloqueado en Tienda Secreta {_update_codes_counter()}",
                        fg="#58d5ff"
                    )
                else:
                    msg_lbl.config(
                        text=f"✈️ CHASEPLANE ya activo — Avión RC disponible en Tienda Secreta {_update_codes_counter()}",
                        fg="#58d5ff"
                    )
                code_var.set("")
                self.open_chaseplane_window(first_time=first_time)
            elif code == "COFFEEOVER":
                first_time = (not s_k.get("coffeeover_unlocked")) and ("COFFEEOVER" not in found)
                dirty = False
                if not s_k.get("coffeeover_unlocked"):
                    s_k["coffeeover_unlocked"] = True
                    dirty = True
                if "COFFEEOVER" not in found:
                    found.append("COFFEEOVER")
                    dirty = True
                if dirty:
                    self._save_economy_data(d_k)
                msg_lbl.config(
                    text=f"☕⚡ COFFEEOVER {'desbloqueado' if first_time else 'activado'}! Turbo café x2 {_update_codes_counter()}",
                    fg="#ffd54f"
                )
                code_var.set("")
                self.start_coffee_overdrive()
            elif code == "TINYMARTES":
                first_time = (not s_k.get("tinymartes_unlocked")) and ("TINYMARTES" not in found)
                dirty = False
                if not s_k.get("tinymartes_unlocked"):
                    s_k["tinymartes_unlocked"] = True
                    dirty = True
                if "TINYMARTES" not in found:
                    found.append("TINYMARTES")
                    dirty = True
                if dirty:
                    self._save_economy_data(d_k)
                self.toggle_tiny_martes(force=True if first_time else None)
                st_txt = "ON (60%)" if self.tiny_mode_active else "OFF (100%)"
                msg_lbl.config(
                    text=f"🔬 TINYMARTES {st_txt}! Disponible en Animaciones {_update_codes_counter()}",
                    fg="#58ff8a"
                )
                code_var.set("")
            elif code == "LOWGRAV":
                first_time = (not s_k.get("lowgrav_unlocked")) and ("LOWGRAV" not in found)
                dirty = False
                if not s_k.get("lowgrav_unlocked"):
                    s_k["lowgrav_unlocked"] = True
                    dirty = True
                if "LOWGRAV" not in found:
                    found.append("LOWGRAV")
                    dirty = True
                if dirty:
                    self._save_economy_data(d_k)
                self.toggle_low_grav(force=True if first_time else None)
                st_txt = "ON 🌙" if self.low_grav_active else "OFF 🌍"
                msg_lbl.config(
                    text=f"🌙 LOWGRAV {st_txt}! Disponible en Animaciones {_update_codes_counter()}",
                    fg="#58d5ff"
                )
                code_var.set("")
            elif code == "RETRODANCE":
                first_time = (not s_k.get("retrodance_unlocked")) and ("RETRODANCE" not in found)
                dirty = False
                if not s_k.get("retrodance_unlocked"):
                    s_k["retrodance_unlocked"] = True
                    dirty = True
                if "RETRODANCE" not in found:
                    found.append("RETRODANCE")
                    dirty = True
                if dirty:
                    self._save_economy_data(d_k)
                msg_lbl.config(
                    text=f"🕺🕹️ RETRODANCE {'desbloqueado' if first_time else 'activado'}! Combo retro {_update_codes_counter()}",
                    fg="#ff66cc"
                )
                code_var.set("")
                self.start_retro_dance()
            elif code == "MARTPEDIA":
                first_time = (not s_k.get("martpedia_unlocked")) and ("MARTPEDIA" not in found)
                dirty = False
                if not s_k.get("martpedia_unlocked"):
                    s_k["martpedia_unlocked"] = True
                    dirty = True
                if "MARTPEDIA" not in found:
                    found.append("MARTPEDIA")
                    dirty = True
                if dirty:
                    self._save_economy_data(d_k)
                msg_lbl.config(
                    text=f"📖 MARTPEDIA {'aceptado! Mart-Pedia desbloqueada' if first_time else 'ya activo'} en Tienda Secreta {_update_codes_counter()}",
                    fg="#ffd54f"
                )
                code_var.set("")
                self.show_speech_bubble(
                    "📖 ¡MARTPEDIA descifrado! Ahora puedes comprar Mart-Pedia en la 🛍️ Tienda Secreta.",
                    duration_ms=3600
                )
            else:
                msg_lbl.config(text=f"❌ Código '{code}' sin respuesta en la frecuencia.", fg="#ff7b72")
                return
            self._check_achievements(d_k)

        rw._debug_submit_code = submit_secret_code
        rw._debug_code_var = code_var

        send_code_btn.config(command=submit_secret_code)
        code_ent.bind("<Return>", submit_secret_code)

        # Animación viva de los sprites de la radio (0<->1 normal, 2<->3 secuencia secreta, 5 compartimento abierto)
        def anim_radio():
            if not rw.winfo_exists() or not radio_cv.winfo_exists():
                return
            r_state["tick"] += 1
            for did in static_dots:
                radio_cv.delete(did)
            static_dots.clear()

            if not r_state["flipped"]:
                if r_state["mode"] in ("signal", "static") and not r_state["unlocked"]:
                    _set_radio_frame(0 if (r_state["tick"] % 2 == 0) else 1)
                elif r_state["mode"] == "arg_static":
                    _set_radio_frame(2 if (r_state["tick"] % 2 == 0) else 3)

                if r_state["mode"] in ("static", "arg_static"):
                    for _ in range(18):
                        sx_p = random.randint(46, 336)
                        sy_p = random.randint(211, 227)
                        sc_p = random.choice(["#6e268c", "#cb97a9", "#081820"]) if r_state["mode"] == "arg_static" else "#346856"
                        static_dots.append(radio_cv.create_rectangle(sx_p, sy_p, sx_p + 4, sy_p + 3, fill=sc_p, outline=""))
            rw.after(260, anim_radio)

        if debug_unlock:
            open_secret_compartment(animate=True)
        else:
            tune_to("95.6")

        anim_radio()
        rw.bind("<Escape>", lambda e: rw.destroy())
        rw.focus_force()

    def open_duckos_crossover_dev(self, open_browser=True):
        """🦆 Puente privado Crossover Martes × DuckOS / QUACK-8 (Opción B, solo DEV_DEBUG / F12)."""
        if not DEV_DEBUG:
            return None
        duckos_dir = os.path.join(BASE_DIR, "duckos")
        launcher_py = os.path.join(duckos_dir, "launcher.py")
        if not os.path.exists(launcher_py):
            self.show_speech_bubble("🦆 No encontré duckos/launcher.py en el workspace.", duration_ms=2800)
            return None
        try:
            import importlib.util
            bridge = getattr(self, "_duckos_bridge", None)
            if bridge is None:
                spec = importlib.util.spec_from_file_location("duckos_launcher", launcher_py)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)

                def _get_state():
                    d = self._load_economy_data()
                    sat = self._ensure_satellite_fleet(d)
                    mem = self._load_memory()
                    pal = self.current_palette
                    return {
                        "user_name": mem.get("user_name", ""),
                        "palette_id": pal,
                        "theme": dict(PALETTE_THEMES.get(pal, PALETTE_THEMES["marte"])),
                        "mart_coins": d.get("mart_coins", 0),
                        "app_version": APP_VERSION,
                        "duckos99_unlocked": "DUCKOS99" in sat.get("radio_codes_found", []),
                    }

                def _add_coins(amount, reason="QUACK-8"):
                    d = self._load_economy_data()
                    d["mart_coins"] = d.get("mart_coins", 0) + int(amount)
                    self._inc_stat("coins_earned", int(amount), d)
                    self._save_economy_data(d)
                    self.do_hop(height=-10.0)
                    self.show_speech_bubble(f"🦆 +{int(amount)} 🪙 desde DuckOS ({reason})!", duration_ms=2800)

                def _notify(msg):
                    self.do_hop(height=-8.0)
                    self.show_speech_bubble(str(msg), duration_ms=3400)

                bridge = mod.DuckOSBridge(
                    duckos_dir=duckos_dir,
                    data_dir=os.path.join(DATA_DIR, "duckos_data"),
                    host_api={"get_state": _get_state, "add_coins": _add_coins, "notify": _notify},
                    parent_root=self.root,
                )
                self._duckos_bridge = bridge

            url = bridge.open_window(page="embed.html", open_browser=open_browser)
            if open_browser:
                self.show_speech_bubble("🦆 Puente DuckOS / QUACK-8 abierto (DEV).", duration_ms=2600)
            return url
        except Exception as ex:
            self.show_speech_bubble(f"🦆 Error abriendo puente DuckOS: {ex}", duration_ms=3200)
            return None

    def open_dev_debug_menu(self):
        """Menú de debug (F12) exclusivo para versiones en desarrollo (DEV_DEBUG = True)."""
        if not DEV_DEBUG:
            return
        if hasattr(self, 'dev_debug_window') and self.dev_debug_window and self.dev_debug_window.winfo_exists():
            self.dev_debug_window.lift()
            self.dev_debug_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        dw = tk.Toplevel(self.root)
        self.dev_debug_window = dw
        dw.title("DEV DEBUG (F12)")
        dw.attributes("-topmost", True)
        dw.overrideredirect(True)
        dw.config(bg="#ff7b72")

        pw, ph = 340, 746
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = max(10, int(self.pos_y - ph - 10))
        dw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            dw._dx, dw._dy = e.x, e.y
        def do_drag(e):
            dw.geometry(f"+{dw.winfo_x() + e.x - dw._dx}+{dw.winfo_y() + e.y - dw._dy}")

        inner = tk.Frame(dw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text="🛠️ DEV DEBUG (F12)", font=("Consolas", 9, "bold"), fg="#ff7b72", bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for w_d in (top_f, tl):
            w_d.bind("<Button-1>", start_drag)
            w_d.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: dw.destroy())

        tk.Label(inner, text="Solo desarrollo (DEV_DEBUG=True)", font=("Consolas", 7),
                 fg=theme["border"], bg=theme["bg"]).pack(anchor="w", padx=10)

        sec1 = tk.LabelFrame(inner, text=" 🛰️ MINIJUEGOS DEL SATÉLITE ", font=("Consolas", 8, "bold"),
                             fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
        sec1.pack(fill=tk.X, padx=10, pady=4)
        for lbl, fn in [
            ("🔥 Fase 1: Soldar Chasis", lambda: self.open_weld_minigame()),
            ("☀️ Fase 2: Prueba de Sol (2-en-1)", lambda: self.open_solar_test_minigame()),
            ("📡 Fase 3: Antena (Duck OS + Señal)", lambda: self.open_antenna_minigame()),
            ("🧠 Fase 4: Defensa del Núcleo IA", lambda: self.open_core_defense_minigame()),
        ]:
            tk.Button(sec1, text=lbl, font=("Consolas", 8, "bold"), bg=theme["bg"], fg=theme["text"],
                      bd=1, relief="solid", cursor="hand2", pady=3, command=fn).pack(fill=tk.X, padx=6, pady=2)

        sec2 = tk.LabelFrame(inner, text=" 🎮 OTROS MINIJUEGOS ", font=("Consolas", 8, "bold"),
                             fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
        sec2.pack(fill=tk.X, padx=10, pady=4)
        row2 = tk.Frame(sec2, bg=theme["input_bg"])
        row2.pack(fill=tk.X, padx=6, pady=4)
        for lbl, fn in [
            ("Simón", lambda: self.open_simon_minigame()),
            ("Bugs", lambda: self.open_bug_squash_minigame()),
            ("Bop-It", lambda: self.open_bopit_minigame()),
        ]:
            tk.Button(row2, text=lbl, font=("Consolas", 8, "bold"), bg=theme["bg"], fg=theme["text"],
                      bd=1, relief="solid", cursor="hand2", pady=3, command=fn).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)

        sec2b = tk.LabelFrame(inner, text=" 📸 FOTOS ESPACIALES (1.2.5) ", font=("Consolas", 8, "bold"),
                              fg="#88ff88", bg=theme["input_bg"], bd=1, relief="solid")
        sec2b.pack(fill=tk.X, padx=10, pady=4)
        for lbl, fn in [
            ("🧩 Foto 3×3 (Idea #1)", lambda: self.open_photo_puzzle_minigame()),
            ("🎯 Escáner 4×4 (Idea #3 - Prueba)", lambda: self.open_photo_scanner_minigame()),
            ("📸 Álbum Completo (Todas - Dev)", lambda: self.open_photo_album_dialog(show_all_debug=True)),
        ]:
            tk.Button(sec2b, text=lbl, font=("Consolas", 8, "bold"), bg=theme["bg"], fg="#88ff88",
                      bd=1, relief="solid", cursor="hand2", pady=2, command=fn).pack(fill=tk.X, padx=6, pady=2)

        sec2c = tk.LabelFrame(inner, text=" 🛰️ EXPANSIONES v1.3 Y LEAKS (DEV) ", font=("Consolas", 8, "bold"),
                              fg="#58d5ff", bg=theme["input_bg"], bd=1, relief="solid")
        sec2c.pack(fill=tk.X, padx=10, pady=4)
        def unlock_all_parts():
            d_p = self._load_economy_data()
            s_p = self._ensure_satellite_fleet(d_p)
            s_p["parts"] = [p["id"] for p in self._get_sat_parts_catalog()]
            self._save_economy_data(d_p)
            self.show_speech_bubble("🛠️ ¡Todas las 7 expansiones del satélite desbloqueadas!", duration_ms=2600)
        r_v13_a = tk.Frame(sec2c, bg=theme["input_bg"])
        r_v13_a.pack(fill=tk.X, padx=6, pady=(3, 2))
        tk.Button(r_v13_a, text="🧩 Todas (7/7)", font=("Consolas", 7, "bold"), bg="#1f6feb", fg="#ffffff",
                  bd=0, cursor="hand2", pady=2, command=unlock_all_parts).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(r_v13_a, text="🧲 Minijuego Imán", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#58ff8a",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_magnet_minigame(debug_bypass=True)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        r_v13_b = tk.Frame(sec2c, bg=theme["input_bg"])
        r_v13_b.pack(fill=tk.X, padx=6, pady=(0, 2))
        tk.Button(r_v13_b, text="📻 Radio (🔓)", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#ffd54f",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_antenna_radio_window(debug_unlock=True)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(r_v13_b, text="💾 RAMART", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#58ff8a",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.play_ramart_animation()).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(r_v13_b, text="📐 LEAK7", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#58d5ff",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_extremeleak7_blueprint()).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        r_v13_c = tk.Frame(sec2c, bg=theme["input_bg"])
        r_v13_c.pack(fill=tk.X, padx=6, pady=(0, 3))
        tk.Button(r_v13_c, text="👻 GHOSTSAT", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#d1a6ff",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_ghostsat_radar()).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(r_v13_c, text="🌙 MOONBASE", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#ffd54f",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_moonbase_map()).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(r_v13_c, text="🔐 Rasectfinder", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#58d5ff",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_signal_decryptor_minigame(debug_bypass=True)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        r_v13_d = tk.Frame(sec2c, bg=theme["input_bg"])
        r_v13_d.pack(fill=tk.X, padx=6, pady=(0, 3))
        tk.Button(r_v13_d, text="🦆 DUCKOS99", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#58d5ff",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_duckos99_bsod()).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(r_v13_d, text="☄️ METEORRAIN", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#ff9e44",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_meteorrain_minigame()).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(r_v13_d, text="💧 WATERTREE", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#58d5ff",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_watertree_window()).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        r_v13_e = tk.Frame(sec2c, bg=theme["input_bg"])
        r_v13_e.pack(fill=tk.X, padx=6, pady=(0, 3))
        tk.Button(r_v13_e, text="🛍️ SECTSTORE (v1.3.2)", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#cb97a9",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_sectstore_window(first_time=True)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(r_v13_e, text="🧸 COZYBUDDY (v1.3.3)", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#ffd54f",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_cozybuddy_window(first_time=True)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        r_v13_f = tk.Frame(sec2c, bg=theme["input_bg"])
        r_v13_f.pack(fill=tk.X, padx=6, pady=(0, 3))
        tk.Button(r_v13_f, text="🛏️ Camita (v1.3.5)", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#61a5c2",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.show_plush_bed(force_enable=True)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(r_v13_f, text="📂 Peluches (Registro)", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#88ff88",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_plush_registry_dialog()).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        r_v14_a = tk.Frame(sec2c, bg=theme["input_bg"])
        r_v14_a.pack(fill=tk.X, padx=6, pady=(0, 3))
        tk.Button(r_v14_a, text="🛍️ Tienda Secreta", font=("Consolas", 7, "bold"), bg="#3a1654", fg="#ffd54f",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_mart_mart(initial_tab="secret")).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(r_v14_a, text="✈️ Avión RC (v1.4)", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#58d5ff",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: self.open_rc_plane_game()).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        r_v14_b = tk.Frame(sec2c, bg=theme["input_bg"])
        r_v14_b.pack(fill=tk.X, padx=6, pady=(0, 3))
        tk.Button(r_v14_b, text="🦆 Abrir Mini Consola DuckOS (Crossover DEV)", font=("Consolas", 7, "bold"),
                  bg="#10291e", fg="#58ff8a", bd=1, relief="solid", cursor="hand2", pady=3,
                  command=lambda: self.open_duckos_crossover_dev()).pack(fill=tk.X, padx=1)

        leak_lbl = tk.Label(
            sec2c, text=f"👀 SIMULAR LEAK: v{self._get_effective_version()}",
            font=("Consolas", 7, "bold"), fg="#ffd54f", bg=theme["input_bg"]
        )
        leak_lbl.pack(anchor="w", padx=6, pady=(1, 1))
        r_leaks = tk.Frame(sec2c, bg=theme["input_bg"])
        r_leaks.pack(fill=tk.X, padx=6, pady=(0, 4))
        leak_btns = {}
        def set_sim_version(ver):
            self._debug_version_override = None if ver == APP_VERSION else ver
            eff = self._get_effective_version()
            leak_lbl.config(text=f"👀 SIMULAR LEAK: v{eff}")
            for v_k, btn_k in leak_btns.items():
                is_act = (v_k == eff)
                btn_k.config(bg="#ffd54f" if is_act else theme["bg"], fg="#000000" if is_act else theme["text"])
            self.show_speech_bubble(f"👀 Modo simulado: v{eff} (abre Expansiones o Radio para probar)", duration_ms=2600)
        for v_opt in ("1.2.6", "1.2.7", "1.2.8", "1.2.9", "1.3.0"):
            is_cur = (v_opt == self._get_effective_version())
            b_v = tk.Button(
                r_leaks, text=v_opt, font=("Consolas", 7, "bold"),
                bg="#ffd54f" if is_cur else theme["bg"], fg="#000000" if is_cur else theme["text"],
                bd=1, relief="solid", cursor="hand2", pady=2,
                command=lambda vo=v_opt: set_sim_version(vo)
            )
            b_v.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
            leak_btns[v_opt] = b_v

        sec3 = tk.LabelFrame(inner, text=" 💰 RECURSOS Y FASE (DEV) ", font=("Consolas", 8, "bold"),
                             fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
        sec3.pack(fill=tk.X, padx=10, pady=4)

        def give_dev_pack():
            d = self._load_economy_data()
            d["mart_coins"] = d.get("mart_coins", 0) + 200
            inv = d.setdefault("inventory", {})
            inv["code_fragments"] = inv.get("code_fragments", 0) + 5
            inv["metal_sheets"] = inv.get("metal_sheets", 0) + 3
            inv["solar_panels"] = inv.get("solar_panels", 0) + 2
            inv["space_antenna"] = inv.get("space_antenna", 0) + 1
            self._save_economy_data(d)
            self.show_speech_bubble("🛠️ +200 🪙, +5 🧩 y piezas de satélite!", duration_ms=2600)

        tk.Button(sec3, text="➕ +200 🪙 + 5 🧩 + Piezas Satélite", font=("Consolas", 7, "bold"),
                  bg="#238636", fg="#ffffff", bd=0, cursor="hand2", pady=4,
                  command=give_dev_pack).pack(fill=tk.X, padx=6, pady=(4, 3))

        st_row = tk.Frame(sec3, bg=theme["input_bg"])
        st_row.pack(fill=tk.X, padx=6, pady=(0, 5))
        def set_sat_stage(s):
            d = self._load_economy_data()
            sat = d.setdefault("satellite", {"stage": 0, "launched_count": 0, "orbit_active": False, "last_signal": 0})
            sat["stage"] = s
            self._save_economy_data(d)
            self.show_speech_bubble(f"🛠️ Satélite fijado en Fase {s}/4", duration_ms=2200)
        for s_idx in range(5):
            tk.Button(st_row, text=f"{s_idx}/4", font=("Consolas", 7, "bold"), bg=theme["bg"], fg=theme["accent"],
                      bd=1, relief="solid", cursor="hand2", pady=2,
                      command=lambda si=s_idx: set_sat_stage(si)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)

        needs_row = tk.Frame(sec3, bg=theme["input_bg"])
        needs_row.pack(fill=tk.X, padx=6, pady=(0, 5))
        tk.Button(needs_row, text="❤️ Bajar Necesidades (20%)", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#ff7b72",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: [self._adjust_pet_needs(-65, -65, -65), self.open_pet_status_dialog()]).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        tk.Button(needs_row, text="💯 Llenar (100%)", font=("Consolas", 7, "bold"), bg=theme["bg"], fg="#88ff88",
                  bd=1, relief="solid", cursor="hand2", pady=2,
                  command=lambda: [self._adjust_pet_needs(100, 100, 100), self.open_pet_status_dialog()]).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)

        dw.bind("<Escape>", lambda e: dw.destroy())
        dw.focus_force()

    def open_satellite_workshop(self):
        """Taller del Proyecto Satélite: Martes construye su satélite en 4 fases y lo lanza al espacio (v1.2.0)."""
        if hasattr(self, 'sat_window') and self.sat_window and self.sat_window.winfo_exists():
            self.sat_window.lift()
            self.sat_window.focus_force()
            return

        if self.is_sleeping:
            self.wake_up()

        theme = PALETTE_THEMES[self.current_palette]
        sw = tk.Toplevel(self.root)
        self.sat_window = sw
        sw.title("Proyecto Satélite - Martes")
        sw.attributes("-topmost", True)
        sw.overrideredirect(True)
        sw.config(bg=theme["border"])

        pw, ph = 395, 420
        px = max(10, min(int(self.pos_x + self.win_w / 2 - pw / 2), self.screen_w - pw - 10))
        py = int(self.pos_y - ph - 10)
        if py < 10:
            py = int(self.pos_y + self.win_h + 10)
        sw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(e):
            sw._dx, sw._dy = e.x, e.y
        def do_drag(e):
            sw.geometry(f"+{sw.winfo_x() + e.x - sw._dx}+{sw.winfo_y() + e.y - sw._dy}")

        inner = tk.Frame(sw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        top_f.bind("<Button-1>", start_drag)
        top_f.bind("<B1-Motion>", do_drag)
        tl = tk.Label(top_f, text="🛰️ PROYECTO SATÉLITE 🚀", font=("Consolas", 10, "bold"), fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        tl.bind("<Button-1>", start_drag)
        tl.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: sw.destroy())

        wallet_lbl = tk.Label(inner, text="", font=("Consolas", 8, "bold"), fg=theme["text"], bg=theme["input_bg"], bd=1, relief="solid", pady=4)
        wallet_lbl.pack(fill=tk.X, padx=10, pady=(0, 6))

        stage_box = tk.Frame(inner, bg="#0d1117", bd=1, relief="solid")
        stage_box.pack(fill=tk.BOTH, expand=True, padx=10, pady=2)

        preview_lbl = tk.Label(stage_box, bg="#0d1117")
        preview_lbl.pack(pady=(12, 4))

        phase_title = tk.Label(stage_box, text="", font=("Consolas", 10, "bold"), fg="#88ff88", bg="#0d1117")
        phase_title.pack()
        phase_desc = tk.Label(stage_box, text="", font=("Consolas", 8), fg="#c9d1d9", bg="#0d1117", wraplength=340, justify=tk.CENTER)
        phase_desc.pack(pady=(4, 8))

        action_btn = tk.Button(inner, text="", font=("Consolas", 9, "bold"), bd=0, cursor="hand2", pady=6)
        action_btn.pack(fill=tk.X, padx=10, pady=(6, 4))

        orbit_btn = tk.Button(inner, text="", font=("Consolas", 8, "bold"), bd=1, relief="solid", cursor="hand2", pady=4)
        orbit_btn.pack(fill=tk.X, padx=10, pady=(0, 6))

        phases = [
            ("Fase 1/4: Chasis Orbital", "Compra 3 Láminas Metálicas (5 🪙 c/u en Mart-Mart) y suéldalas.", 0, 0),
            ("Fase 2/4: Paneles Solares", "Compra 2 Paneles Solares (10 🪙 c/u en Mart-Mart) y haz la Prueba de Sol.", 0, 0),
            ("Fase 3/4: Antena Espacial", "Compra la Antena Espacial (30 🪙 en Mart-Mart), prográmala en Duck OS y busca señal.", 0, 0),
            ("Fase 4/4: Núcleo IA Orbital", "Programa el satélite con Fragmentos de Código.", 40, 2),
        ]

        def complete_chassis_weld():
            d = self._load_economy_data()
            inv = d.setdefault("inventory", {})
            if inv.get("metal_sheets", 0) < 3:
                return
            inv["metal_sheets"] = inv.get("metal_sheets", 0) - 3
            sat = d.setdefault("satellite", {"stage": 0, "launched_count": 0, "orbit_active": False, "last_signal": 0})
            sat["stage"] = 1
            self._inc_stat("minigames_won", 1, d)
            self._save_economy_data(d)
            self.do_hop(height=-10.0)
            self.show_speech_bubble("🔥 ¡Chasis soldado! Satélite al 1/4 🛰️", duration_ms=3500)
            if sw.winfo_exists():
                refresh_ui()

        def complete_solar_test():
            d = self._load_economy_data()
            inv = d.setdefault("inventory", {})
            if inv.get("solar_panels", 0) < 2:
                return
            inv["solar_panels"] = inv.get("solar_panels", 0) - 2
            sat = d.setdefault("satellite", {"stage": 0, "launched_count": 0, "orbit_active": False, "last_signal": 0})
            sat["stage"] = 2
            self._inc_stat("minigames_won", 1, d)
            self._save_economy_data(d)
            self.do_hop(height=-10.0)
            self.show_speech_bubble("☀️ ¡Paneles solares calibrados e instalados! Satélite al 2/4 🛰️", duration_ms=3500)
            if sw.winfo_exists():
                refresh_ui()

        def complete_antenna_install():
            d = self._load_economy_data()
            inv = d.setdefault("inventory", {})
            if inv.get("space_antenna", 0) < 1:
                return
            inv["space_antenna"] = inv.get("space_antenna", 0) - 1
            sat = d.setdefault("satellite", {"stage": 0, "launched_count": 0, "orbit_active": False, "last_signal": 0})
            sat["stage"] = 3
            self._inc_stat("minigames_won", 1, d)
            self._save_economy_data(d)
            self.do_hop(height=-10.0)
            self.show_speech_bubble("📡 ¡Antena instalada y sintonizada! Satélite al 3/4 🛰️", duration_ms=3500)
            if sw.winfo_exists():
                refresh_ui()

        def complete_ai_core():
            d = self._load_economy_data()
            inv = d.setdefault("inventory", {})
            if d.get("mart_coins", 0) < 40 or inv.get("code_fragments", 0) < 2:
                return
            d["mart_coins"] = d.get("mart_coins", 0) - 40
            inv["code_fragments"] = inv.get("code_fragments", 0) - 2
            sat = d.setdefault("satellite", {"stage": 0, "launched_count": 0, "orbit_active": False, "last_signal": 0})
            sat["stage"] = 4
            self._inc_stat("coins_spent", 40, d)
            self._inc_stat("minigames_won", 1, d)
            self._save_economy_data(d)
            self.do_hop(height=-12.0)
            self.show_speech_bubble("🧠 ¡Núcleo IA activado! Satélite 4/4 listo para lanzar 🚀", duration_ms=3800)
            if sw.winfo_exists():
                refresh_ui()

        def refresh_ui():
            d = self._load_economy_data()
            coins = d.get("mart_coins", 0)
            inv = d.get("inventory", {})
            frags = inv.get("code_fragments", 0)
            sheets = inv.get("metal_sheets", 0)
            sat = d.setdefault("satellite", {"stage": 0, "launched_count": 0, "orbit_active": False, "last_signal": 0})
            st = sat.get("stage", 0)
            launched = sat.get("launched_count", 0)
            orbit_on = sat.get("orbit_active", False)

            wallet_lbl.config(text=f"🪙 {coins}   |   🔩 {sheets}/3 Láminas   |   🧩 {frags}   |   🚀 {launched}")

            pal = self.current_palette
            if st == 0:
                preview_lbl.config(image="", text="[ PLANO VACÍO 0/4 ]", font=("Consolas", 11, "bold"), fg="#58a6ff")
            else:
                img = self.frames.get(pal, {}).get(f"sat_{min(4, st)}")
                sw._sat_prev = img
                preview_lbl.config(image=img, text="")

            if st == 0:
                ptitle, pdesc, _, _ = phases[0]
                phase_title.config(text=ptitle, fg=theme["accent"])
                phase_desc.config(text=f"{pdesc}\nLáminas listas: {sheets} / 3")
                if sheets >= 3:
                    action_btn.config(
                        text="🔥 Soldar Chasis (Minijuego)",
                        bg="#238636", fg="#ffffff",
                        command=lambda: self.open_weld_minigame(on_complete=complete_chassis_weld)
                    )
                else:
                    action_btn.config(
                        text=f"🏪 Comprar Láminas en Mart-Mart ({sheets}/3)",
                        bg=theme["accent"], fg="#000000",
                        command=lambda: self.open_mart_mart()
                    )
            elif st == 1:
                panels = inv.get("solar_panels", 0)
                ptitle, pdesc, _, _ = phases[1]
                phase_title.config(text=ptitle, fg=theme["accent"])
                phase_desc.config(text=f"{pdesc}\nPaneles listos: {panels} / 2")
                if panels >= 2:
                    action_btn.config(
                        text="☀️ Prueba de Sol (Minijuego 2-en-1)",
                        bg="#238636", fg="#ffffff",
                        command=lambda: self.open_solar_test_minigame(on_complete=complete_solar_test)
                    )
                else:
                    action_btn.config(
                        text=f"🏪 Comprar Paneles en Mart-Mart ({panels}/2)",
                        bg=theme["accent"], fg="#000000",
                        command=lambda: self.open_mart_mart()
                    )
            elif st == 2:
                antennas = inv.get("space_antenna", 0)
                ptitle, pdesc, _, _ = phases[2]
                phase_title.config(text=ptitle, fg=theme["accent"])
                phase_desc.config(text=f"{pdesc}\nAntena lista: {antennas} / 1")
                if antennas >= 1:
                    action_btn.config(
                        text="📡 Instalar Antena (Minijuego 2-en-1)",
                        bg="#238636", fg="#ffffff",
                        command=lambda: self.open_antenna_minigame(on_complete=complete_antenna_install)
                    )
                else:
                    action_btn.config(
                        text=f"🏪 Comprar Antena en Mart-Mart ({antennas}/1)",
                        bg=theme["accent"], fg="#000000",
                        command=lambda: self.open_mart_mart()
                    )
            elif st == 3:
                ptitle, pdesc, c_cost, f_cost = phases[3]
                phase_title.config(text=ptitle, fg=theme["accent"])
                req = f"{c_cost} 🪙 + {f_cost} 🧩"
                phase_desc.config(text=f"{pdesc}\nCosto: {req}")
                can = (coins >= c_cost and frags >= f_cost)
                action_btn.config(
                    text=f"🧠 Activar Núcleo IA (Minijuego | {req})",
                    bg="#238636" if can else theme["input_bg"],
                    fg="#ffffff" if can else theme["border"],
                    command=lambda: self.open_core_defense_minigame(on_complete=complete_ai_core) if can else self.show_speech_bubble("¡Te faltan Mart-Coins o Fragmentos 🧩 para el Núcleo IA!", duration_ms=3000)
                )
            elif st < 4:
                ptitle, pdesc, c_cost, f_cost = phases[st]
                phase_title.config(text=ptitle, fg=theme["accent"])
                req = f"{c_cost} 🪙" + (f" + {f_cost} 🧩" if f_cost > 0 else "")
                phase_desc.config(text=f"{pdesc}\nCosto: {req}")
                can = (coins >= c_cost and frags >= f_cost)
                action_btn.config(
                    text=f"🔨 Construir ({req})",
                    bg="#238636" if can else theme["input_bg"],
                    fg="#ffffff" if can else theme["border"],
                    command=lambda: build_next(c_cost, f_cost)
                )
            else:
                phase_title.config(text="✅ ¡SATÉLITE LISTO (4/4)!", fg="#88ff88")
                phase_desc.config(text="¡Martes terminó de construir el satélite!\nLánzalo al espacio para recibir señales de Mart-Coins y Fragmentos.")
                action_btn.config(
                    text="🚀 ¡LANZAR SATÉLITE AL ESPACIO!",
                    bg=theme["accent"], fg="#000000",
                    command=launch_satellite
                )

            if launched > 0 or orbit_on:
                act = self._get_active_satellite(d)
                act_txt = act["name"] if (orbit_on and act) else "NINGUNO (Oculto)"
                orbit_btn.config(
                    text=f"🛰️ En pantalla: {act_txt} (Elegir / Renombrar)",
                    bg="#346856" if (orbit_on and act) else theme["input_bg"], fg="#ffffff",
                    command=self.open_satellite_selector
                )
            else:
                orbit_btn.config(
                    text="🛰️ Lanza tu primer satélite para verlo orbitar",
                    bg=theme["input_bg"], fg=theme["border"],
                    command=lambda: None
                )

        def build_next(c_cost, f_cost):
            d = self._load_economy_data()
            coins = d.get("mart_coins", 0)
            inv = d.setdefault("inventory", {})
            frags = inv.get("code_fragments", 0)
            if coins < c_cost or frags < f_cost:
                self.show_speech_bubble("¡Te faltan Mart-Coins o Fragmentos 🧩 para esta pieza!", duration_ms=3000)
                return
            d["mart_coins"] = coins - c_cost
            inv["code_fragments"] = frags - f_cost
            sat = d.setdefault("satellite", {"stage": 0, "launched_count": 0, "orbit_active": False, "last_signal": 0})
            sat["stage"] = sat.get("stage", 0) + 1
            self._save_economy_data(d)
            try:
                import winsound
                winsound.Beep(659, 60)
                winsound.Beep(988, 90)
            except Exception:
                pass
            self.do_hop(height=-8.0)
            self.show_speech_bubble(f"🔨 ¡Pieza instalada! Satélite al {sat['stage']}/4 🛰️", duration_ms=3000)
            refresh_ui()

        def launch_satellite():
            d0 = self._load_economy_data()
            sat0 = self._ensure_satellite_fleet(d0)
            next_num = len(sat0.get("fleet", [])) + 1

            nw = tk.Toplevel(sw)
            nw.title("Nombrar Satélite")
            nw.attributes("-topmost", True)
            nw.overrideredirect(True)
            nw.config(bg=theme["border"])
            nw_w, nw_h = 300, 140
            nx = max(10, min(int(self.pos_x + self.win_w / 2 - nw_w / 2), self.screen_w - nw_w - 10))
            ny = max(10, int(self.pos_y - nw_h - 10))
            nw.geometry(f"{nw_w}x{nw_h}+{nx}+{ny}")

            n_in = tk.Frame(nw, bg=theme["bg"], bd=0)
            n_in.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
            tk.Label(n_in, text="🚀 NOMBRE DEL NUEVO SATÉLITE", font=("Consolas", 8, "bold"),
                     fg=theme["accent"], bg=theme["bg"]).pack(pady=(8, 4))
            n_var = tk.StringVar(value=f"Mart-Sat #{next_num}")
            n_ent = tk.Entry(n_in, textvariable=n_var, font=("Consolas", 10, "bold"),
                             bg=theme["input_bg"], fg=theme["text"], insertbackground=theme["accent"], bd=1, relief="solid")
            n_ent.pack(fill=tk.X, padx=14, pady=4)
            n_ent.selection_range(0, tk.END)
            n_ent.focus_force()

            def do_launch_final():
                sname = n_var.get().strip()[:24] or f"Mart-Sat #{next_num}"
                d = self._load_economy_data()
                sat = self._ensure_satellite_fleet(d)
                fleet = sat.setdefault("fleet", [])
                new_id = max([it.get("id", 0) for it in fleet] + [0]) + 1
                fleet.append({"id": new_id, "name": sname})
                sat["stage"] = 0
                sat["launched_count"] = len(fleet)
                sat["selected_id"] = new_id
                sat["orbit_active"] = True
                sat["last_signal"] = 0
                self._inc_stat("satellites_launched", 1, d)
                self._save_economy_data(d)
                nw.destroy()
                sw.destroy()
                self.do_hop(height=-12.0)
                self._sync_orbital_satellite()
                self.show_speech_bubble(f"🚀🛰️ ¡«{sname}» EN ÓRBITA! Clic derecho en él para opciones.", duration_ms=4500)
                try:
                    import winsound
                    for f_hz, ms in [(523, 70), (659, 70), (784, 70), (1046, 160)]:
                        winsound.Beep(f_hz, ms)
                except Exception:
                    pass

            tk.Button(n_in, text="🚀 ¡DESPEGAR!", font=("Consolas", 8, "bold"), bg="#238636", fg="#ffffff",
                      bd=0, cursor="hand2", pady=4, command=do_launch_final).pack(fill=tk.X, padx=14, pady=(6, 8))
            n_ent.bind("<Return>", lambda e: do_launch_final())
            nw.bind("<Escape>", lambda e: nw.destroy())

        def toggle_orbit():
            d = self._load_economy_data()
            sat = d.setdefault("satellite", {})
            sat["orbit_active"] = not sat.get("orbit_active", False)
            self._save_economy_data(d)
            self._sync_orbital_satellite()
            refresh_ui()

        bot_row = tk.Frame(inner, bg=theme["bg"])
        bot_row.pack(fill=tk.X, padx=10, pady=(0, 8))
        tk.Button(bot_row, text="🧩 Expansiones del Satélite", font=("Consolas", 8, "bold"), bg="#1f6feb", fg="#ffffff",
                  bd=0, cursor="hand2", padx=10, pady=3,
                  command=lambda: [sw.destroy(), self.open_satellite_expansions()]).pack(side=tk.LEFT)
        tk.Button(bot_row, text="Cerrar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"],
                  bd=0, cursor="hand2", padx=10, pady=3, command=sw.destroy).pack(side=tk.RIGHT)

        self._sat_refresh_cb = refresh_ui
        sw.bind("<Escape>", lambda e: sw.destroy())
        refresh_ui()
        sw.focus_force()

    def open_mart_mart(self, anchor_widget=None, initial_tab="buy"):
        """Abre la tienda retro Mart-Mart: venta de flores, compras de alimentos, semillas, cosméticos y Tienda Secreta."""
        if hasattr(self, 'shop_window') and self.shop_window and self.shop_window.winfo_exists():
            if initial_tab and hasattr(self.shop_window, "_set_tab"):
                try:
                    self.shop_window._set_tab(initial_tab)
                except Exception:
                    pass
            self.shop_window.lift()
            self.shop_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        mw = tk.Toplevel(self.root)
        self.shop_window = mw
        mw.title("Mart-Mart Marciano")
        mw.attributes("-topmost", True)
        mw.overrideredirect(True)
        mw.config(bg=theme["border"])

        ico_path = os.path.join(ASSETS_DIR, "martes.ico")
        if os.path.exists(ico_path):
            try: mw.iconbitmap(ico_path)
            except Exception: pass

        pw, ph = 420, 520
        if anchor_widget is not None and anchor_widget.winfo_exists():
            anchor_widget.update_idletasks()
            ax = anchor_widget.winfo_rootx()
            ay = anchor_widget.winfo_rooty()
            aw = anchor_widget.winfo_width() or 80
            ah = anchor_widget.winfo_height() or 80
        else:
            ax, ay, aw, ah = self.pos_x, self.pos_y, self.win_w, self.win_h

        px = int(ax + (aw / 2) - (pw / 2))
        py = int(ay - ph - 10)
        if py < 10:
            py = int(ay + ah + 10)
        py = max(10, min(py, self.screen_h - ph - 45))
        px = max(10, min(px, self.screen_w - pw - 10))
        mw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(event):
            mw._drag_start_x = event.x
            mw._drag_start_y = event.y
        def do_drag(event):
            dx = event.x - mw._drag_start_x
            dy = event.y - mw._drag_start_y
            mw.geometry(f"+{mw.winfo_x() + dx}+{mw.winfo_y() + dy}")

        inner = tk.Frame(mw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        # Encabezado draggable
        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        top_f.bind("<Button-1>", start_drag)
        top_f.bind("<B1-Motion>", do_drag)

        title_lbl = tk.Label(top_f, text="🏪 MART-MART MARCIANO 🛒", font=("Consolas", 10, "bold"), fg=theme["accent"], bg=theme["bg"])
        title_lbl.pack(side=tk.LEFT)
        title_lbl.bind("<Button-1>", start_drag)
        title_lbl.bind("<B1-Motion>", do_drag)

        close_btn = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        close_btn.pack(side=tk.RIGHT)
        close_btn.bind("<Button-1>", lambda e: mw.destroy())

        # Barra de Monedero
        wallet_f = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief="solid")
        wallet_f.pack(fill=tk.X, padx=8, pady=(0, 6))

        coins_var = tk.StringVar()
        def update_wallet():
            d = self._load_economy_data()
            coins_var.set(f"🪙 {d.get('mart_coins', 0)} Mart-Coins")
        update_wallet()

        tk.Label(wallet_f, text="Tu Billetera:", font=("Consolas", 8), fg=theme["text"], bg=theme["input_bg"]).pack(side=tk.LEFT, padx=8, pady=4)
        coins_lbl = tk.Label(wallet_f, textvariable=coins_var, font=("Consolas", 9, "bold"), fg=theme["accent"], bg=theme["input_bg"])
        coins_lbl.pack(side=tk.RIGHT, padx=8, pady=4)

        # Pestañas Comprar / Vender (+ Tienda Secreta si está desbloqueada con SECTSTORE)
        d_init = self._load_economy_data()
        sat_init = self._ensure_satellite_fleet(d_init)
        has_secret_tab = bool(sat_init.get("sectstore_unlocked", False)) or (initial_tab == "secret") or bool(DEV_DEBUG)
        start_tab = initial_tab if (initial_tab in ("buy", "sell") or (initial_tab == "secret" and has_secret_tab)) else "buy"
        active_tab = [start_tab]
        open_cats = {"food": True, "seeds": False, "clothes": False, "satparts": True, "flowers": True, "code": True}

        def toggle_cat(cat_k):
            open_cats[cat_k] = not open_cats.get(cat_k, True)
            refresh_shop_view()
        tab_bar = tk.Frame(inner, bg=theme["bg"])
        tab_bar.pack(fill=tk.X, padx=8, pady=(0, 6))

        def set_tab(t_name):
            if t_name == "secret" and not has_secret_tab:
                return
            active_tab[0] = t_name
            update_tab_buttons()
            refresh_shop_view()
            canvas.yview_moveto(0)
        mw._set_tab = set_tab

        buy_tab_btn = tk.Button(tab_bar, text="🛒 COMPRAR", font=("Consolas", 8, "bold"),
                                bd=0, cursor="hand2", pady=5, command=lambda: set_tab("buy"))
        buy_tab_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 2))

        sell_tab_btn = tk.Button(tab_bar, text="💰 VENDER", font=("Consolas", 8, "bold"),
                                 bd=0, cursor="hand2", pady=5, command=lambda: set_tab("sell"))
        sell_tab_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)

        secret_tab_btn = None
        if has_secret_tab:
            secret_tab_btn = tk.Button(tab_bar, text="🛍️ SECRETO", font=("Consolas", 8, "bold"),
                                       bd=0, cursor="hand2", pady=5, command=lambda: set_tab("secret"))
            secret_tab_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(2, 0))

        def update_tab_buttons():
            buy_tab_btn.config(
                bg=theme["accent"] if active_tab[0] == "buy" else theme["input_bg"],
                fg="#000000" if active_tab[0] == "buy" else theme["text"]
            )
            sell_tab_btn.config(
                bg=theme["accent"] if active_tab[0] == "sell" else theme["input_bg"],
                fg="#000000" if active_tab[0] == "sell" else theme["text"]
            )
            if secret_tab_btn is not None:
                secret_tab_btn.config(
                    bg="#ffd54f" if active_tab[0] == "secret" else "#3a1654",
                    fg="#000000" if active_tab[0] == "secret" else "#ffd54f"
                )
        update_tab_buttons()

        # Contenedor Scrolleable con Secciones
        container = tk.Frame(inner, bg=theme["bg"])
        container.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 6))

        canvas = tk.Canvas(container, bg=theme["input_bg"], highlightthickness=1, highlightbackground=theme["border"])
        scrollbar = tk.Scrollbar(container, orient="vertical", command=canvas.yview, bg=theme["bg"])
        content = tk.Frame(canvas, bg=theme["input_bg"])

        content.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas_win = canvas.create_window((0, 0), window=content, anchor="nw")

        def on_canvas_configure(event):
            canvas.itemconfig(canvas_win, width=event.width)
        canvas.bind("<Configure>", on_canvas_configure)

        canvas.configure(xscrollcommand=None, yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        canvas.bind_all("<MouseWheel>", on_mousewheel)
        mw.bind("<Destroy>", lambda e: canvas.unbind_all("<MouseWheel>") if e.widget == mw else None)

        # Funciones auxiliares de compra y venta
        def play_coin_sound():
            try:
                import winsound
                winsound.Beep(1046, 50)
                winsound.Beep(1318, 90)
            except Exception:
                pass

        def refresh_shop_view():
            update_wallet()
            # Reconstruir la tienda para reflejar cantidades
            for widget in content.winfo_children():
                widget.destroy()
            build_sections()
            content.update_idletasks()
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.bind_all("<MouseWheel>", on_mousewheel)

        def safe_refresh():
            if mw.winfo_exists():
                refresh_shop_view()
            cb = getattr(self, "_sat_refresh_cb", None)
            sw_w = getattr(self, "sat_window", None)
            if cb and sw_w and sw_w.winfo_exists():
                try: cb()
                except Exception: pass

        def buy_food(item_k, price):
            d = self._load_economy_data()
            coins = d.get("mart_coins", 0)
            if coins < price:
                self.show_speech_bubble(f"¡Te faltan Mart-Coins! Necesitas {price} 🪙", duration_ms=3000)
                return
            d["mart_coins"] = coins - price
            self._inc_stat("coins_spent", price, d)
            if self.settings.get("enhanced_deliveries", True):
                self._save_economy_data(d)
                play_coin_sound()
                refresh_shop_view()
                def grant():
                    d2 = self._load_economy_data()
                    inv2 = d2.setdefault("inventory", {})
                    inv2[item_k] = inv2.get(item_k, 0) + 1
                    self._save_economy_data(d2)
                self._launch_buy_delivery(grant, item_k.replace("_", " "), on_opened=safe_refresh)
            else:
                inv = d.setdefault("inventory", {})
                inv[item_k] = inv.get(item_k, 0) + 1
                self._save_economy_data(d)
                play_coin_sound()
                refresh_shop_view()

        def buy_seed(seed_k, price):
            d = self._load_economy_data()
            coins = d.get("mart_coins", 0)
            if coins < price:
                self.show_speech_bubble(f"¡Te faltan Mart-Coins! Necesitas {price} 🪙", duration_ms=3000)
                return
            d["mart_coins"] = coins - price
            self._inc_stat("coins_spent", price, d)
            if self.settings.get("enhanced_deliveries", True):
                self._save_economy_data(d)
                play_coin_sound()
                refresh_shop_view()
                def grant():
                    d2 = self._load_economy_data()
                    s2 = d2.setdefault("seeds", {})
                    s2[seed_k] = s2.get(seed_k, 0) + 1
                    self._save_economy_data(d2)
                self._launch_buy_delivery(grant, f"Semilla {seed_k}", on_opened=safe_refresh)
            else:
                s = d.setdefault("seeds", {})
                s[seed_k] = s.get(seed_k, 0) + 1
                self._save_economy_data(d)
                play_coin_sound()
                refresh_shop_view()

        def buy_cosmetic(cos_k, price):
            d = self._load_economy_data()
            coins = d.get("mart_coins", 0)
            if coins < price:
                self.show_speech_bubble(f"¡Te faltan Mart-Coins! Necesitas {price} 🪙", duration_ms=3000)
                return
            d["mart_coins"] = coins - price
            self._inc_stat("coins_spent", price, d)
            inv_key = "pijama_estelar" if cos_k == "pijama" else "casco_calabaza"
            if self.settings.get("enhanced_deliveries", True):
                self._save_economy_data(d)
                play_coin_sound()
                refresh_shop_view()
                def grant():
                    d2 = self._load_economy_data()
                    inv2 = d2.setdefault("inventory", {})
                    inv2[inv_key] = 1
                    self._save_economy_data(d2)
                self._launch_buy_delivery(grant, inv_key.replace("_", " "), on_opened=safe_refresh)
            else:
                inv = d.setdefault("inventory", {})
                inv[inv_key] = 1
                self._save_economy_data(d)
                play_coin_sound()
                refresh_shop_view()

        def buy_part(part_k, label_txt, price):
            d = self._load_economy_data()
            coins = d.get("mart_coins", 0)
            if coins < price:
                self.show_speech_bubble(f"¡Te faltan Mart-Coins! Necesitas {price} 🪙", duration_ms=3000)
                return
            d["mart_coins"] = coins - price
            self._inc_stat("coins_spent", price, d)
            if self.settings.get("enhanced_deliveries", True):
                self._save_economy_data(d)
                play_coin_sound()
                refresh_shop_view()
                def grant():
                    d2 = self._load_economy_data()
                    inv2 = d2.setdefault("inventory", {})
                    inv2[part_k] = inv2.get(part_k, 0) + 1
                    self._save_economy_data(d2)
                self._launch_buy_delivery(grant, label_txt, on_opened=safe_refresh)
            else:
                inv = d.setdefault("inventory", {})
                inv[part_k] = inv.get(part_k, 0) + 1
                self._save_economy_data(d)
                play_coin_sound()
                safe_refresh()

        def sell_one_flower(flower_idx):
            d = self._load_economy_data()
            fls = d.get("harvested_flowers", [])
            if 0 <= flower_idx < len(fls):
                sold = fls.pop(flower_idx)
                gain = sold.get("value", 15)
                d["mart_coins"] = d.get("mart_coins", 0) + gain
                self._inc_stat("coins_earned", gain, d)
                self._save_economy_data(d)
                play_coin_sound()
                refresh_shop_view()

        def sell_all_flowers():
            d = self._load_economy_data()
            fls = d.get("harvested_flowers", [])
            if not fls:
                return
            cnt = len(fls)
            total_gain = sum(f.get("value", 15) for f in fls)
            d["harvested_flowers"] = []
            if cnt >= 2 and self.settings.get("enhanced_deliveries", True):
                self._save_economy_data(d)
                refresh_shop_view()
                self._launch_sell_rocket(total_gain, f"{cnt} flores", on_complete=safe_refresh)
            else:
                d["mart_coins"] = d.get("mart_coins", 0) + total_gain
                self._inc_stat("coins_earned", total_gain, d)
                self._save_economy_data(d)
                play_coin_sound()
                self.show_speech_bubble(f"¡Vendiste todas las flores por +{total_gain} 🪙 Mart-Coins! 🎉", duration_ms=4000)
                refresh_shop_view()

        def sell_code_fragments(sell_all=False):
            d = self._load_economy_data()
            inv = d.setdefault("inventory", {})
            qty = inv.get("code_fragments", 0)
            if qty <= 0:
                return
            count = qty if sell_all else 1
            gain = count * 15
            inv["code_fragments"] = qty - count
            if count >= 2 and self.settings.get("enhanced_deliveries", True):
                self._save_economy_data(d)
                refresh_shop_view()
                self._launch_sell_rocket(gain, f"{count} fragmentos", on_complete=safe_refresh)
            else:
                d["mart_coins"] = d.get("mart_coins", 0) + gain
                self._inc_stat("coins_earned", gain, d)
                self._save_economy_data(d)
                play_coin_sound()
                self.show_speech_bubble(f"¡Vendiste {count} Fragmento(s) de Código por +{gain} 🪙 Mart-Coins! 🧩", duration_ms=3500)
                refresh_shop_view()

        def build_sections():
            cur_data = self._load_economy_data()
            inv = cur_data.get("inventory", {})
            seeds = cur_data.get("seeds", {})
            fls = cur_data.get("harvested_flowers", [])
            eq = cur_data.get("equipped", {})

            if active_tab[0] == "buy":
                # -----------------------------------------------
                # 1. SECCIÓN COMIDAS ROBOT-IA
                # -----------------------------------------------
                f_open = open_cats.get("food", True)
                tk.Button(
                    content,
                    text=f"{'▼' if f_open else '▶'}  🍱  COMIDA ROBOT-IA  (4)",
                    font=("Consolas", 8, "bold"), anchor="w", padx=8, pady=5,
                    bg=theme["bg"], fg=theme["accent"], activebackground=theme["border"],
                    bd=1, relief="solid", cursor="hand2",
                    command=lambda: toggle_cat("food")
                ).pack(fill=tk.X, padx=6, pady=(4, 1))
                if f_open:
                    sec1 = tk.Frame(content, bg=theme["input_bg"], bd=1, relief="solid")
                    sec1.pack(fill=tk.X, padx=6, pady=(0, 4))
                else:
                    sec1 = None
                if sec1:

                    foods = [
                        ("chip_silicio", "💾 Chip de Silicio Crujiente", "Transistores 3nm frescos. ¡Sube el bus a 5GHz!", 10),
                        ("bateria_plasma", "🔋 Batería de Plasma Iónica", "Electrolitos marcianos. ¡Energía 100%!", 15),
                        ("aceite_sintetico", "🛢️ Aceite Sintético de Engranajes", "Lubricante fino para pistones silenciosos.", 20),
                        ("galleta_ram", "🍪 Galletitas de Memoria RAM", "Chips DDR5 horneados. Pensamiento veloz.", 12),
                    ]

                    for fk, fname, fdesc, fprice in foods:
                        fcard = tk.Frame(sec1, bg=theme["bg"], bd=1, relief="solid")
                        fcard.pack(fill=tk.X, padx=4, pady=3)

                        owned = inv.get(fk, 0)
                        txt_f = tk.Frame(fcard, bg=theme["bg"])
                        txt_f.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6, pady=4)

                        tk.Label(txt_f, text=f"{fname}  ({fprice} 🪙)", font=("Consolas", 8, "bold"), fg=theme["accent"], bg=theme["bg"], anchor="w").pack(fill=tk.X)
                        tk.Label(txt_f, text=fdesc, font=("Consolas", 6), fg=theme["text"], bg=theme["bg"], anchor="w").pack(fill=tk.X)
                        if owned > 0:
                            tk.Label(txt_f, text=f"Tienes en mochila: {owned} uds.", font=("Consolas", 6, "italic"), fg="#88c070", bg=theme["bg"], anchor="w").pack(fill=tk.X)

                        act_f = tk.Frame(fcard, bg=theme["bg"])
                        act_f.pack(side=tk.RIGHT, padx=6, pady=4)

                        tk.Button(act_f, text=f"Comprar ({fprice} 🪙)", font=("Consolas", 7, "bold"),
                                  bg=theme["accent"], fg="#000", bd=0, cursor="hand2", padx=4, pady=2,
                                  command=lambda k=fk, p=fprice: buy_food(k, p)).pack(side=tk.TOP, pady=1)

                        if owned > 0:
                            tk.Button(act_f, text="🍽️ Comer", font=("Consolas", 6, "bold"),
                                      bg="#346856", fg="#fff", bd=0, cursor="hand2", padx=3, pady=1,
                                      command=lambda k=fk: [self.feed_martes(k), refresh_shop_view()]).pack(side=tk.TOP, pady=1)

                # -----------------------------------------------
                # 2. SECCIÓN SEMILLAS MARCIANAS
                # -----------------------------------------------
                s_open = open_cats.get("seeds", False)
                tk.Button(
                    content,
                    text=f"{'▼' if s_open else '▶'}  🌱  SEMILLAS MARCIANAS  (4)",
                    font=("Consolas", 8, "bold"), anchor="w", padx=8, pady=5,
                    bg=theme["bg"], fg=theme["accent"], activebackground=theme["border"],
                    bd=1, relief="solid", cursor="hand2",
                    command=lambda: toggle_cat("seeds")
                ).pack(fill=tk.X, padx=6, pady=(4, 1))
                if s_open:
                    sec2 = tk.Frame(content, bg=theme["input_bg"], bd=1, relief="solid")
                    sec2.pack(fill=tk.X, padx=6, pady=(0, 4))
                else:
                    sec2 = None
                if sec2:

                    seed_items = [
                        ("comun", "🌱 Semilla Silvestre", "Para cultivar flores silvestres rosa.", 8),
                        ("marte", "🔥 Semilla de Fuego", "Para cultivar flores de arena celeste.", 10),
                        ("cyber", "⚡ Semilla de Neón", "Para flores sintéticas violeta eléctrico.", 12),
                        ("glaciar", "❄️ Semilla de Cristal", "Para flores de hielo glaciar ámbar.", 12),
                    ]

                    for sk, sname, sdesc, sprice in seed_items:
                        scard = tk.Frame(sec2, bg=theme["bg"], bd=1, relief="solid")
                        scard.pack(fill=tk.X, padx=4, pady=2)

                        s_owned = seeds.get(sk, 0)
                        stxt_f = tk.Frame(scard, bg=theme["bg"])
                        stxt_f.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6, pady=3)

                        tk.Label(stxt_f, text=f"{sname}  ({sprice} 🪙)", font=("Consolas", 8, "bold"), fg=theme["accent"], bg=theme["bg"], anchor="w").pack(fill=tk.X)
                        tk.Label(stxt_f, text=f"{sdesc} | En almacén: x{s_owned}", font=("Consolas", 6), fg=theme["text"], bg=theme["bg"], anchor="w").pack(fill=tk.X)

                        tk.Button(scard, text=f"Comprar ({sprice} 🪙)", font=("Consolas", 7, "bold"),
                                  bg=theme["border"], fg=theme["text"], activebackground=theme["accent"],
                                  bd=0, cursor="hand2", padx=6, pady=2,
                                  command=lambda k=sk, p=sprice: buy_seed(k, p)).pack(side=tk.RIGHT, padx=6, pady=3)

                # -----------------------------------------------
                # 4. SECCIÓN ARMARIO Y COSMÉTICOS
                # -----------------------------------------------
                c_open = open_cats.get("clothes", False)
                tk.Button(
                    content,
                    text=f"{'▼' if c_open else '▶'}  👕  ROPA Y COSMÉTICOS  (2)",
                    font=("Consolas", 8, "bold"), anchor="w", padx=8, pady=5,
                    bg=theme["bg"], fg=theme["accent"], activebackground=theme["border"],
                    bd=1, relief="solid", cursor="hand2",
                    command=lambda: toggle_cat("clothes")
                ).pack(fill=tk.X, padx=6, pady=(4, 1))
                if c_open:
                    sec4 = tk.Frame(content, bg=theme["input_bg"], bd=1, relief="solid")
                    sec4.pack(fill=tk.X, padx=6, pady=(0, 4))
                else:
                    sec4 = None
                if sec4:

                    cosmetics = [
                        ("pijama", "pijama_estelar", "👕 Pijama Estelar de Martes", "Modo acogedor para siestas marcianas.", 35),
                        ("calabaza", "casco_calabaza", "🎃 Casco de Calabaza Espeluznante", "Accesorio festivo de Halloween.", 40),
                    ]

                    for cos_k, inv_k, cname, cdesc, cprice in cosmetics:
                        ccard = tk.Frame(sec4, bg=theme["bg"], bd=1, relief="solid")
                        ccard.pack(fill=tk.X, padx=4, pady=3)

                        has_it = inv.get(inv_k, 0) > 0
                        is_on = eq.get(cos_k, False)

                        ctxt_f = tk.Frame(ccard, bg=theme["bg"])
                        ctxt_f.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6, pady=3)

                        status_txt = " (EQUIPADO)" if is_on else ""
                        tk.Label(ctxt_f, text=f"{cname}{status_txt}", font=("Consolas", 8, "bold"),
                                 fg="#ff7b00" if is_on else theme["accent"], bg=theme["bg"], anchor="w").pack(fill=tk.X)
                        tk.Label(ctxt_f, text=cdesc, font=("Consolas", 6), fg=theme["text"], bg=theme["bg"], anchor="w").pack(fill=tk.X)

                        cact_f = tk.Frame(ccard, bg=theme["bg"])
                        cact_f.pack(side=tk.RIGHT, padx=6, pady=3)

                        if not has_it:
                            tk.Button(cact_f, text=f"Comprar ({cprice} 🪙)", font=("Consolas", 7, "bold"),
                                      bg=theme["accent"], fg="#000", bd=0, cursor="hand2", padx=4, pady=2,
                                      command=lambda ck=cos_k, p=cprice: buy_cosmetic(ck, p)).pack()
                        else:
                            eq_txt = "Quitar" if is_on else "Equipar"
                            eq_bg = "#346856" if not is_on else "#d68e49"
                            tk.Button(cact_f, text=eq_txt, font=("Consolas", 7, "bold"),
                                      bg=eq_bg, fg="#fff", bd=0, cursor="hand2", padx=6, pady=2,
                                      command=lambda ck=cos_k: [self.toggle_cosmetic(ck), refresh_shop_view()]).pack()

                # -----------------------------------------------
                # 4.5 SECCIÓN PIEZAS DE SATÉLITE
                # -----------------------------------------------
                sp_open = open_cats.get("satparts", True)
                tk.Button(
                    content,
                    text=f"{'▼' if sp_open else '▶'}  🛰️  PIEZAS DE SATÉLITE  (2)",
                    font=("Consolas", 8, "bold"), anchor="w", padx=8, pady=5,
                    bg=theme["bg"], fg=theme["accent"], activebackground=theme["border"],
                    bd=1, relief="solid", cursor="hand2",
                    command=lambda: toggle_cat("satparts")
                ).pack(fill=tk.X, padx=6, pady=(4, 1))
                if sp_open:
                    sec_sp = tk.Frame(content, bg=theme["input_bg"], bd=1, relief="solid")
                    sec_sp.pack(fill=tk.X, padx=6, pady=(0, 4))
                    sp_owned = inv.get("metal_sheets", 0)
                    sp_card = tk.Frame(sec_sp, bg=theme["bg"], bd=1, relief="solid")
                    sp_card.pack(fill=tk.X, padx=4, pady=3)
                    sp_txt = tk.Frame(sp_card, bg=theme["bg"])
                    sp_txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6, pady=3)
                    tk.Label(sp_txt, text="🔩 Lámina Metálica  (5 🪙)", font=("Consolas", 8, "bold"),
                             fg=theme["accent"], bg=theme["bg"], anchor="w").pack(fill=tk.X)
                    tk.Label(sp_txt, text=f"Necesitas 3 para soldar el Chasis del Satélite. | Tienes: x{sp_owned}",
                             font=("Consolas", 6), fg=theme["text"], bg=theme["bg"], anchor="w").pack(fill=tk.X)
                    tk.Button(sp_card, text="Comprar (5 🪙)", font=("Consolas", 7, "bold"),
                              bg=theme["border"], fg=theme["text"], activebackground=theme["accent"],
                              bd=0, cursor="hand2", padx=6, pady=2,
                              command=lambda: buy_part("metal_sheets", "Lámina Metálica", 5)).pack(side=tk.RIGHT, padx=6, pady=3)

                    sol_owned = inv.get("solar_panels", 0)
                    sol_card = tk.Frame(sec_sp, bg=theme["bg"], bd=1, relief="solid")
                    sol_card.pack(fill=tk.X, padx=4, pady=3)
                    sol_txt = tk.Frame(sol_card, bg=theme["bg"])
                    sol_txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6, pady=3)
                    tk.Label(sol_txt, text="☀️ Panel Solar  (10 🪙)", font=("Consolas", 8, "bold"),
                             fg=theme["accent"], bg=theme["bg"], anchor="w").pack(fill=tk.X)
                    tk.Label(sol_txt, text=f"Necesitas 2 para la Prueba de Sol (Fase 2). | Tienes: x{sol_owned}",
                             font=("Consolas", 6), fg=theme["text"], bg=theme["bg"], anchor="w").pack(fill=tk.X)
                    tk.Button(sol_card, text="Comprar (10 🪙)", font=("Consolas", 7, "bold"),
                              bg=theme["border"], fg=theme["text"], activebackground=theme["accent"],
                              bd=0, cursor="hand2", padx=6, pady=2,
                              command=lambda: buy_part("solar_panels", "Panel Solar", 10)).pack(side=tk.RIGHT, padx=6, pady=3)

                    ant_owned = inv.get("space_antenna", 0)
                    ant_card = tk.Frame(sec_sp, bg=theme["bg"], bd=1, relief="solid")
                    ant_card.pack(fill=tk.X, padx=4, pady=3)
                    ant_txt = tk.Frame(ant_card, bg=theme["bg"])
                    ant_txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6, pady=3)
                    tk.Label(ant_txt, text="📡 Antena Espacial  (30 🪙)", font=("Consolas", 8, "bold"),
                             fg=theme["accent"], bg=theme["bg"], anchor="w").pack(fill=tk.X)
                    tk.Label(ant_txt, text=f"Necesitas 1 para la Fase 3 del Satélite. | Tienes: x{ant_owned}",
                             font=("Consolas", 6), fg=theme["text"], bg=theme["bg"], anchor="w").pack(fill=tk.X)
                    tk.Button(ant_card, text="Comprar (30 🪙)", font=("Consolas", 7, "bold"),
                              bg=theme["border"], fg=theme["text"], activebackground=theme["accent"],
                              bd=0, cursor="hand2", padx=6, pady=2,
                              command=lambda: buy_part("space_antenna", "Antena Espacial", 30)).pack(side=tk.RIGHT, padx=6, pady=3)

            elif active_tab[0] == "secret":
                # -----------------------------------------------
                # 🛍️ TIENDA SECRETA (SECTSTORE — v1.4.0+)
                # -----------------------------------------------
                sat_ss = self._ensure_satellite_fleet(cur_data)
                sec_hdr = tk.Frame(content, bg="#1f0c33", bd=1, relief="solid")
                sec_hdr.pack(fill=tk.X, padx=6, pady=(6, 4))
                tk.Label(
                    sec_hdr, text="🛍️🔐 TIENDA SECRETA (SECTSTORE)",
                    font=("Consolas", 9, "bold"), fg="#ffd54f", bg="#1f0c33"
                ).pack(anchor="w", padx=8, pady=(6, 1))
                tk.Label(
                    sec_hdr,
                    text="Artículos exclusivos que se desbloquean con códigos de la Radio Espacial.\nEsta sección se irá expandiendo en futuras actualizaciones.",
                    font=("Consolas", 7), fg="#cb97a9", bg="#1f0c33", justify=tk.LEFT, wraplength=365
                ).pack(anchor="w", padx=8, pady=(0, 6))

                for item in self._get_secret_store_catalog():
                    iid = item["id"]
                    unlock_key = item["unlock_key"]
                    is_unlocked = True if not unlock_key else bool(sat_ss.get(unlock_key, False))
                    is_owned = inv.get(iid, 0) >= 1
                    price = item["price"]

                    card = tk.Frame(
                        content, bg="#170a24" if is_unlocked else theme["bg"],
                        bd=1, relief="solid",
                        highlightbackground="#ffd54f" if is_owned else ("#cb97a9" if is_unlocked else theme["border"]),
                        highlightthickness=1
                    )
                    card.pack(fill=tk.X, padx=6, pady=4)

                    top_r = tk.Frame(card, bg=card["bg"])
                    top_r.pack(fill=tk.X, padx=8, pady=(6, 2))
                    tk.Label(
                        top_r, text=item["name"] if is_unlocked else "🔒 Artículo Secreto Bloqueado",
                        font=("Consolas", 8, "bold"),
                        fg="#58ff8a" if is_owned else ("#ffd54f" if is_unlocked else theme["border"]),
                        bg=card["bg"]
                    ).pack(side=tk.LEFT)
                    status_txt = "✅ TUYO" if is_owned else (f"{price} 🪙" if is_unlocked else "🔒 RADIO")
                    tk.Label(
                        top_r, text=status_txt, font=("Consolas", 7, "bold"),
                        fg="#58ff8a" if is_owned else ("#ffd54f" if is_unlocked else "#ff7b72"),
                        bg=card["bg"]
                    ).pack(side=tk.RIGHT)

                    desc_txt = (
                        item["desc"] if is_unlocked else
                        f"Descifra su código secreto en la Radio Espacial ({item['hint']}) para desbloquearlo aquí."
                    )
                    tk.Label(
                        card, text=desc_txt, font=("Consolas", 7),
                        fg="#f7e7ff" if is_unlocked else theme["border"],
                        bg=card["bg"], justify=tk.LEFT, anchor="w", wraplength=360
                    ).pack(fill=tk.X, padx=8, pady=(0, 6))

                    act_r = tk.Frame(card, bg=card["bg"])
                    act_r.pack(fill=tk.X, padx=8, pady=(0, 6))
                    if is_owned:
                        tk.Button(
                            act_r, text=item.get("use_label", "▶ Usar"),
                            font=("Consolas", 8, "bold"), bg="#58ff8a", fg="#000000",
                            bd=0, cursor="hand2", padx=10, pady=3,
                            command=lambda fn=item["on_use"]: fn()
                        ).pack(side=tk.RIGHT)
                    elif is_unlocked:
                        def _buy_secret(_iid=iid, _nm=item["name"], _pr=price):
                            d_s = self._load_economy_data()
                            if d_s.get("mart_coins", 0) < _pr:
                                self.show_speech_bubble(f"¡Te faltan Mart-Coins! Necesitas {_pr} 🪙", duration_ms=3000)
                                return
                            d_s["mart_coins"] = d_s.get("mart_coins", 0) - _pr
                            self._inc_stat("coins_spent", _pr, d_s)
                            d_s.setdefault("inventory", {})[_iid] = 1
                            self._save_economy_data(d_s)
                            play_coin_sound()
                            self.show_speech_bubble(f"🛍️✨ ¡Compraste {_nm}! Listo para usar.", duration_ms=3000)
                            refresh_shop_view()
                        tk.Button(
                            act_r, text=f"🛒 Comprar ({price} 🪙)",
                            font=("Consolas", 8, "bold"), bg="#ffd54f", fg="#000000",
                            bd=0, cursor="hand2", padx=10, pady=3, command=_buy_secret
                        ).pack(side=tk.RIGHT)
                    else:
                        tk.Label(
                            act_r, text="💡 Pista: búscala en RASECTFINDER o la Radio Espacial.",
                            font=("Consolas", 6), fg="#cb97a9", bg=card["bg"]
                        ).pack(side=tk.LEFT)

            else:
                # -----------------------------------------------
                # 3. SECCIÓN VENDER FLORES
                # -----------------------------------------------
                sec3 = tk.LabelFrame(content, text=" 🌸 PUESTO DE VENTA DE FLORES ", font=("Consolas", 8, "bold"),
                                     fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
                sec3.pack(fill=tk.X, padx=6, pady=4)

                if not fls:
                    tk.Label(sec3, text="No tienes flores cosechadas para vender.\n¡Planta y riega semillas en tu almacén!",
                             font=("Consolas", 7), fg=theme["border"], bg=theme["input_bg"], justify=tk.CENTER).pack(pady=8)
                else:
                    total_harvest_val = sum(f.get("value", 15) for f in fls)
                    sell_all_btn = tk.Button(sec3, text=f"💰 VENDER TODAS LAS FLORES (+{total_harvest_val} 🪙)",
                                             font=("Consolas", 8, "bold"), bg="#88c070", fg="#000",
                                             bd=0, cursor="hand2", pady=3, command=sell_all_flowers)
                    sell_all_btn.pack(fill=tk.X, padx=6, pady=(4, 6))

                    mw._thumbs = []
                    for idx, fl in enumerate(fls):
                        fl_card = tk.Frame(sec3, bg=theme["bg"], bd=1, relief="solid")
                        fl_card.pack(fill=tk.X, padx=4, pady=2)

                        f_pal = fl.get("palette", "verde")
                        f_val = fl.get("value", 15)
                        f_name = fl.get("name", "Flor")

                        if f_pal in self.frames and "flower_6" in self.frames[f_pal]:
                            try:
                                th = self.frames[f_pal]["flower_6"].subsample(4, 4)
                                mw._thumbs.append(th)
                                tk.Label(fl_card, image=th, bg=theme["bg"]).pack(side=tk.LEFT, padx=4)
                            except Exception:
                                pass

                        tk.Label(fl_card, text=f"{f_name} (+{f_val} 🪙)", font=("Consolas", 7, "bold"),
                                 fg=theme["text"], bg=theme["bg"], anchor="w", justify=tk.LEFT).pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4)

                        tk.Button(fl_card, text=f"Vender (+{f_val} 🪙)", font=("Consolas", 6, "bold"),
                                  bg=theme["accent"], fg="#000", bd=0, cursor="hand2", padx=4, pady=2,
                                  command=lambda i=idx: sell_one_flower(i)).pack(side=tk.RIGHT, padx=4, pady=2)

                # -----------------------------------------------
                # 3.5 SECCIÓN VENDER FRAGMENTOS DE CÓDIGO
                # -----------------------------------------------
                cf_qty = inv.get("code_fragments", 0)
                sec_cf = tk.LabelFrame(content, text=" 🧩 COMPRA DE FRAGMENTOS DE CÓDIGO ", font=("Consolas", 8, "bold"),
                                       fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
                sec_cf.pack(fill=tk.X, padx=6, pady=4)

                cf_card = tk.Frame(sec_cf, bg=theme["bg"], bd=1, relief="solid")
                cf_card.pack(fill=tk.X, padx=4, pady=3)
                cf_txt = tk.Frame(cf_card, bg=theme["bg"])
                cf_txt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6, pady=3)
                tk.Label(cf_txt, text=f"🧩 Fragmento de Código  (x{cf_qty})", font=("Consolas", 8, "bold"),
                         fg=theme["accent"], bg=theme["bg"], anchor="w").pack(fill=tk.X)
                tk.Label(cf_txt, text="Obtenidos en Simón Dice (5 luces). Valor: 15 🪙 c/u",
                         font=("Consolas", 6), fg=theme["text"], bg=theme["bg"], anchor="w").pack(fill=tk.X)

                if cf_qty > 0:
                    tk.Button(cf_card, text="Vender 1 (+15 🪙)", font=("Consolas", 7, "bold"),
                              bg="#88c070", fg="#000", bd=0, cursor="hand2", padx=6, pady=2,
                              command=lambda: sell_code_fragments(False)).pack(side=tk.RIGHT, padx=(2, 6), pady=3)
                    if cf_qty > 1:
                        tk.Button(cf_card, text=f"Todos (+{cf_qty*15} 🪙)", font=("Consolas", 7, "bold"),
                                  bg=theme["accent"], fg="#000", bd=0, cursor="hand2", padx=6, pady=2,
                                  command=lambda: sell_code_fragments(True)).pack(side=tk.RIGHT, padx=2, pady=3)
                else:
                    tk.Label(cf_card, text="Sin stock", font=("Consolas", 7), fg=theme["border"], bg=theme["bg"]).pack(side=tk.RIGHT, padx=8)

        build_sections()

        # Barra inferior de navegación
        btn_bar = tk.Frame(inner, bg=theme["bg"])
        btn_bar.pack(fill=tk.X, padx=10, pady=(2, 8))

        storage_btn = tk.Button(btn_bar, text="📦 Ver Almacén de Flores", font=("Consolas", 8, "bold"),
                                bg=theme["accent"], fg="#000000", activebackground=theme["border"],
                                bd=0, relief="flat", cursor="hand2", padx=6, pady=3,
                                command=lambda: [mw.destroy(), self.open_flower_storage()])
        storage_btn.pack(side=tk.LEFT)

        close_btn2 = tk.Button(btn_bar, text="Cerrar", font=("Consolas", 8),
                               bg=theme["border"], fg=theme["text"], activebackground=theme["accent"],
                               bd=0, relief="flat", cursor="hand2", padx=6, pady=3,
                               command=mw.destroy)
        close_btn2.pack(side=tk.RIGHT)

    def open_flower_storage(self):
        """Abre la ventana retro del Almacén de Flores y Semillas Marcianas."""
        if hasattr(self, 'storage_window') and self.storage_window and self.storage_window.winfo_exists():
            self.storage_window.lift()
            self.storage_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        sw = tk.Toplevel(self.root)
        self.storage_window = sw
        sw.title("Almacén de Flores Marcianas")
        sw.attributes("-topmost", True)
        sw.overrideredirect(True)
        sw.config(bg=theme["border"])

        ico_path = os.path.join(ASSETS_DIR, "martes.ico")
        if os.path.exists(ico_path):
            try: sw.iconbitmap(ico_path)
            except Exception: pass

        pw, ph = 380, 440
        px = int(self.pos_x + (self.win_w / 2) - (pw / 2))
        py = int(self.pos_y - ph - 10)
        if py < 10:
            py = int(self.pos_y + self.win_h + 10)
        px = max(10, min(px, self.screen_w - pw - 10))
        sw.geometry(f"{pw}x{ph}+{px}+{py}")

        def start_drag(event):
            sw._drag_start_x = event.x
            sw._drag_start_y = event.y
        def do_drag(event):
            dx = event.x - sw._drag_start_x
            dy = event.y - sw._drag_start_y
            sw.geometry(f"+{sw.winfo_x() + dx}+{sw.winfo_y() + dy}")

        inner = tk.Frame(sw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        # Header
        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        top_f.bind("<Button-1>", start_drag)
        top_f.bind("<B1-Motion>", do_drag)

        title_lbl = tk.Label(top_f, text="🌸 ALMACÉN DE FLORES Y SEMILLAS 🌿", font=("Consolas", 9, "bold"), fg=theme["accent"], bg=theme["bg"])
        title_lbl.pack(side=tk.LEFT)
        title_lbl.bind("<Button-1>", start_drag)
        title_lbl.bind("<B1-Motion>", do_drag)

        close_btn = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        close_btn.pack(side=tk.RIGHT)
        close_btn.bind("<Button-1>", lambda e: sw.destroy())

        data = self._load_economy_data()
        seeds = data.get("seeds", {})
        flowers = data.get("harvested_flowers", [])
        total_val = sum(f.get("value", 15) for f in flowers)
        coins = data.get("mart_coins", 0)

        # Barra de Saldo y Resumen
        summary_f = tk.Frame(inner, bg=theme["bg"])
        summary_f.pack(fill=tk.X, padx=10, pady=(0, 4))
        tk.Label(summary_f, text=f"Flores: {len(flowers)} cosechadas (~{total_val} 🪙)", font=("Consolas", 7), fg=theme["text"], bg=theme["bg"]).pack(side=tk.LEFT)
        tk.Label(summary_f, text=f"Saldo: {coins} 🪙", font=("Consolas", 8, "bold"), fg=theme["accent"], bg=theme["bg"]).pack(side=tk.RIGHT)

        # Sección de Bolsita de Semillas
        seeds_box = tk.LabelFrame(inner, text=" 🌱 BOLSITA DE SEMILLAS DISPONIBLES ", font=("Consolas", 7, "bold"),
                                  fg=theme["accent"], bg=theme["input_bg"], bd=1, relief="solid")
        seeds_box.pack(fill=tk.X, padx=8, pady=(0, 6))

        seed_cfg = [
            ("comun", "Silvestre", "🌱", "#88c070"),
            ("marte", "Fuego", "🔥", "#ff7b00"),
            ("cyber", "Neón", "⚡", "#f9d75c"),
            ("glaciar", "Cristal", "❄️", "#61a5c2")
        ]

        seeds_btn_f = tk.Frame(seeds_box, bg=theme["input_bg"])
        seeds_btn_f.pack(fill=tk.X, padx=4, pady=4)

        def plant_variety(v_key):
            sw.destroy()
            self.start_flower(variety=v_key)

        for v_key, label_str, emoji, col in seed_cfg:
            qty = seeds.get(v_key, 0)
            btn_txt = f"{emoji} {label_str} (x{qty})"
            btn_state = tk.NORMAL if qty > 0 else tk.DISABLED
            bg_col = theme["bg"] if qty > 0 else theme["input_bg"]
            fg_col = col if qty > 0 else theme["border"]

            b = tk.Button(seeds_btn_f, text=btn_txt, font=("Consolas", 7, "bold"),
                          bg=bg_col, fg=fg_col, bd=1, relief="solid",
                          activebackground=theme["accent"], activeforeground="#000",
                          state=btn_state, cursor="hand2" if qty > 0 else "arrow",
                          command=lambda k=v_key: plant_variety(k))
            b.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2)

        # Contenedor Scrolleable de Flores
        container = tk.Frame(inner, bg=theme["bg"])
        container.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 6))

        canvas = tk.Canvas(container, bg=theme["input_bg"], highlightthickness=1, highlightbackground=theme["border"])
        scrollbar = tk.Scrollbar(container, orient="vertical", command=canvas.yview, bg=theme["bg"])
        scroll_content = tk.Frame(canvas, bg=theme["input_bg"])

        scroll_content.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas_win = canvas.create_window((0, 0), window=scroll_content, anchor="nw")

        def on_canvas_configure(event):
            canvas.itemconfig(canvas_win, width=event.width)
        canvas.bind("<Configure>", on_canvas_configure)

        canvas.configure(xscrollcommand=None, yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        if len(flowers) > 2:
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        def on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        canvas.bind_all("<MouseWheel>", on_mousewheel)
        sw.bind("<Destroy>", lambda e: canvas.unbind_all("<MouseWheel>") if e.widget == sw else None)

        if not flowers:
            empty_frame = tk.Frame(scroll_content, bg=theme["input_bg"])
            empty_frame.pack(fill=tk.BOTH, expand=True, padx=12, pady=30)
            tk.Label(empty_frame, text="🌸 No hay flores cosechadas todavía 🌸", font=("Consolas", 8, "bold"), fg=theme["accent"], bg=theme["input_bg"]).pack(pady=(0, 4))
            tk.Label(empty_frame, text="Elige una semilla arriba para plantar y regar.\n¡Al florecer se guardará aquí!", font=("Consolas", 7), fg=theme["text"], bg=theme["input_bg"], justify=tk.CENTER).pack()
        else:
            sw._flower_thumbs = []
            for f in reversed(flowers):
                card = tk.Frame(scroll_content, bg=theme["bg"], bd=1, relief="solid")
                card.pack(fill=tk.X, padx=4, pady=3)

                f_pal = f.get("palette", "verde")
                thumb_lbl = None
                if f_pal in self.frames and "flower_6" in self.frames[f_pal]:
                    try:
                        thumb = self.frames[f_pal]["flower_6"].subsample(3, 3)
                        sw._flower_thumbs.append(thumb)
                        thumb_lbl = tk.Label(card, image=thumb, bg=theme["bg"], bd=0)
                        thumb_lbl.pack(side=tk.LEFT, padx=6, pady=3)
                    except Exception:
                        pass
                if not thumb_lbl:
                    tk.Label(card, text="🌸", font=("Consolas", 12), bg=theme["bg"], fg=theme["accent"]).pack(side=tk.LEFT, padx=6)

                info_f = tk.Frame(card, bg=theme["bg"])
                info_f.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=2, pady=2)

                name_txt = f.get("name", "Flor Marciana")
                petals_txt = f.get("petals", "Rosa")
                val = f.get("value", 15)
                date_txt = f.get("date", "")

                tk.Label(info_f, text=name_txt, font=("Consolas", 8, "bold"), fg=theme["accent"], bg=theme["bg"], anchor="w").pack(fill=tk.X)
                details = f"Pétalos: {petals_txt} | Valor: {val} 🪙"
                tk.Label(info_f, text=details, font=("Consolas", 7), fg=theme["text"], bg=theme["bg"], anchor="w").pack(fill=tk.X)
                if date_txt:
                    tk.Label(info_f, text=date_txt, font=("Consolas", 6), fg=theme["border"], bg=theme["bg"], anchor="w").pack(fill=tk.X)

        # Barra de botones inferior
        btn_bar = tk.Frame(inner, bg=theme["bg"])
        btn_bar.pack(fill=tk.X, padx=10, pady=(2, 8))

        plant_btn = tk.Button(btn_bar, text="🌱 Plantar Flor", font=("Consolas", 8, "bold"),
                              bg=theme["accent"], fg="#000000", activebackground=theme["border"],
                              bd=0, relief="flat", cursor="hand2", padx=6, pady=3,
                              command=lambda: [sw.destroy(), self.start_flower()])
        plant_btn.pack(side=tk.LEFT, padx=(0, 4))

        shop_btn = tk.Button(btn_bar, text="🏪 Ir al Mart-Mart", font=("Consolas", 8, "bold"),
                             bg="#d68e49", fg="#000000", activebackground="#ff7b00",
                             bd=0, relief="flat", cursor="hand2", padx=6, pady=3,
                             command=lambda: [sw.destroy(), self.open_mart_mart()])
        shop_btn.pack(side=tk.LEFT)

        close_btn2 = tk.Button(btn_bar, text="Cerrar", font=("Consolas", 8),
                               bg=theme["border"], fg=theme["text"], activebackground=theme["accent"],
                               bd=0, relief="flat", cursor="hand2", padx=6, pady=3,
                               command=sw.destroy)
        close_btn2.pack(side=tk.RIGHT)

    def _register_harvested_flower(self):
        data = self._load_economy_data()
        pal = getattr(self, "_active_flower_pal", self.current_palette)
        meta = {
            "verde": {"name": "Flor Silvestre Marciana", "petals": "Rosa Pastel", "val": 15},
            "marte": {"name": "Flor de Fuego de las Arenas", "petals": "Celeste Espacial", "val": 20},
            "cyber": {"name": "Flor de Neón Sintética", "petals": "Violeta Eléctrico", "val": 25},
            "hielo": {"name": "Flor Cristal del Glaciar", "petals": "Coral Ámbar", "val": 25},
        }.get(pal, {"name": "Flor Espacial", "petals": "Rosa", "val": 15})

        entry = {
            "id": len(data.get("harvested_flowers", [])) + 1,
            "name": meta["name"],
            "palette": pal,
            "petals": meta["petals"],
            "value": meta["val"],
            "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        }
        data.setdefault("harvested_flowers", []).append(entry)
        self._inc_stat("flowers_grown", 1, data)
        self._save_economy_data(data)
        return entry

    def start_flower(self, variety=None):
        """Inicia la animación de la flor consumiendo 1 semilla del almacén."""
        if self.is_watering_flower or self.is_blowing_bubbles or self.is_rolling_dice or self.is_dancing or self.is_doing_balloon or self.is_doing_backflip or self.is_dragging:
            return
        if self.is_sleeping:
            self.wake_up()

        pal_to_seed = {"verde": "comun", "marte": "marte", "cyber": "cyber", "hielo": "glaciar"}
        seed_to_pal = {"comun": "verde", "marte": "marte", "cyber": "cyber", "glaciar": "hielo"}
        seed_names = {
            "comun": "Silvestre Marciana",
            "marte": "Fuego de las Arenas",
            "cyber": "Neón Sintética",
            "glaciar": "Cristal del Glaciar"
        }

        econ = self._load_economy_data()
        seeds = econ.get("seeds", {})
        total_seeds = sum(seeds.values())

        if total_seeds <= 0:
            msg = "¡Oh! No nos quedan semillas en el almacén 🌱📦 Consigue más en el Mart-Mart."
            self.show_speech_bubble(msg, duration_ms=4500)
            try:
                import winsound
                winsound.Beep(440, 70)
                winsound.Beep(370, 100)
            except Exception:
                pass
            self.open_mart_mart()
            return

        # Determinar qué semilla usar
        target_var = None
        if variety and seeds.get(variety, 0) > 0:
            target_var = variety
        else:
            curr_target = pal_to_seed.get(self.current_palette, "comun")
            if seeds.get(curr_target, 0) > 0:
                target_var = curr_target
            else:
                for k, count in seeds.items():
                    if count > 0:
                        target_var = k
                        break

        if not target_var:
            self.show_speech_bubble("¡No tienes semillas disponibles! Consigue más en Mart-Mart 🏪🌱", duration_ms=4000)
            self.open_mart_mart()
            return

        # Consumir semilla
        seeds[target_var] -= 1
        self._save_economy_data(econ)

        # Guardar paleta de la semilla solo para la flor sin cambiar la paleta del usuario
        req_pal = seed_to_pal.get(target_var, self.current_palette)
        self._active_flower_pal = req_pal

        self.is_watering_flower = True
        self.flower_tick = 0
        self.flower_total_ticks = 135
        self.flower_sprite = "flower_0"
        self.vx = 0.0
        self.vy = 0.0
        self.hop_offset = 0.0
        self._update_sprite_image()

    def _update_flower(self):
        t = self.flower_tick

        if t >= self.flower_total_ticks:
            self.is_watering_flower = False
            self.flower_sprite = "flower_6"
            self.hop_offset = 0.0
            self.alert_duration = 32
            self.do_hop(height=-12.0)
            try:
                import winsound
                winsound.Beep(523, 60)
                winsound.Beep(659, 60)
                winsound.Beep(784, 80)
                winsound.Beep(1046, 160)
            except Exception:
                pass
            flower_entry = self._register_harvested_flower()
            fl_name = flower_entry.get("name", "Flor")
            fl_petals = flower_entry.get("petals", "Rosa")
            msg = f"¡Floreció una {fl_name} ({fl_petals})! 🌸✨ Guardada en el registro del Almacén."
            self.show_speech_bubble(msg, duration_ms=4500)
            if self.dialog_window and self.dialog_window.winfo_exists():
                self.response_lbl.config(text=msg)
                self._reposition_dialog()
            self._update_sprite_image()
            return

        if t < 18:
            self.flower_sprite = "flower_0"
            self.hop_offset = 0.0
            if t == 1:
                try: winsound.Beep(523, 40)
                except Exception: pass
        elif t < 45:
            self.flower_sprite = "flower_1"
            self.hop_offset = 0.0
            if (t - 18) % 7 == 0:
                try: winsound.Beep(1100 + ((t - 18) % 21) * 35, 25)
                except Exception: pass
        elif t < 62:
            self.flower_sprite = "flower_2"
            self.hop_offset = 0.0
            if t == 45:
                try: winsound.Beep(440, 45)
                except Exception: pass
        elif t < 78:
            self.flower_sprite = "flower_3"
            self.hop_offset = 0.0
            if t == 62:
                try: winsound.Beep(523, 45)
                except Exception: pass
        elif t < 94:
            self.flower_sprite = "flower_4"
            self.hop_offset = 0.0
            if t == 78:
                try: winsound.Beep(659, 50)
                except Exception: pass
        elif t < 110:
            self.flower_sprite = "flower_5"
            self.hop_offset = 0.0
            if t == 94:
                try: winsound.Beep(784, 55)
                except Exception: pass
        else:
            self.flower_sprite = "flower_6"
            self.hop_offset = -2.0 + 1.5 * math.sin((t - 110) * 0.4)
            if t == 110:
                try:
                    winsound.Beep(880, 70)
                    winsound.Beep(1046, 120)
                except Exception: pass

        self._update_sprite_image()
        self._update_window_pos()
        if self.dialog_window and self.dialog_window.winfo_exists():
            self._reposition_dialog()
        self.flower_tick += 1

    def start_bubbles(self):
        """Inicia la animación de Soplar Burbujas (Reto v1.0.5)."""
        if self.is_blowing_bubbles or self.is_doing_balloon or self.is_doing_backflip or self.is_dancing or self.is_rolling_dice or self.is_watering_flower or self.is_dragging:
            return
            
        if self.is_sleeping:
            self.wake_up()

        self.is_blowing_bubbles = True
        self.bubble_tick = 0
        self.bubble_total_ticks = 105
        self.bubble_sprite = "bubble_0"
        self.vx = 0.0
        self.vy = 0.0
        self.hop_offset = 0.0
        self._update_sprite_image()

    def _update_bubbles(self):
        t = self.bubble_tick

        if t >= self.bubble_total_ticks:
            self.is_blowing_bubbles = False
            self.bubble_sprite = "bubble_6"
            self.hop_offset = 0.0
            self.alert_duration = 32
            self.do_hop(height=-8.0)
            try:
                import winsound
                winsound.Beep(988, 50)
                winsound.Beep(1318, 120)
            except Exception:
                pass
            msg = "¡Mira qué lindas burbujitas espaciales! 🫧✨ Flotan tan suave..."
            self.show_speech_bubble(msg, duration_ms=4000)
            if self.dialog_window and self.dialog_window.winfo_exists():
                self.response_lbl.config(text=msg)
                self._reposition_dialog()
            self._update_sprite_image()
            return

        if t < 15:
            self.bubble_sprite = "bubble_0"
            self.hop_offset = 0.0
            if t == 1:
                try: winsound.Beep(587, 40)
                except Exception: pass
        elif t < 30:
            self.bubble_sprite = "bubble_1"
            self.hop_offset = 0.0
            if t == 15:
                try: winsound.Beep(659, 40)
                except Exception: pass
        elif t < 45:
            self.bubble_sprite = "bubble_2"
            self.hop_offset = 0.0
            if t == 30:
                try:
                    winsound.Beep(494, 50)
                    winsound.Beep(659, 70)
                except Exception: pass
        elif t < 60:
            self.bubble_sprite = "bubble_3"
            self.hop_offset = -1.0
            if t == 45:
                try: winsound.Beep(784, 45)
                except Exception: pass
        elif t < 75:
            self.bubble_sprite = "bubble_4"
            self.hop_offset = -2.0
            if t == 60:
                try: winsound.Beep(880, 45)
                except Exception: pass
        elif t < 90:
            self.bubble_sprite = "bubble_5"
            self.hop_offset = -1.5
            if t == 75:
                try:
                    winsound.Beep(1046, 40)
                    winsound.Beep(1175, 40)
                except Exception: pass
        else:
            self.bubble_sprite = "bubble_6"
            self.hop_offset = -1.0 + 1.2 * math.sin((t - 90) * 0.4)
            if t == 90:
                try: winsound.Beep(1318, 90)
                except Exception: pass

        self._update_sprite_image()
        self._update_window_pos()
        if self.dialog_window and self.dialog_window.winfo_exists():
            self._reposition_dialog()

        self.bubble_tick += 1

    def start_pijama_coffee(self):
        """Inicia la animación exclusiva de Tomar Café con la Pijama Estelar (v1.1.0)."""
        if (self.is_drinking_coffee or self.is_blowing_bubbles or self.is_doing_balloon 
                or self.is_doing_backflip or self.is_dancing or self.is_rolling_dice 
                or self.is_watering_flower or self.is_dragging):
            return
            
        if self.is_sleeping:
            self.wake_up()

        d_eco = self._load_economy_data()
        if d_eco.get("inventory", {}).get("pijama_estelar", 0) <= 0:
            self.show_speech_bubble("¡Necesitas comprar la Pijama Estelar en Mart-Mart (35 🪙) para tomar café! ☕", duration_ms=3500)
            return

        # Asegurar que la pijama esté visualmente equipada durante la animación
        eq = getattr(self, 'equipped_cosmetics', None)
        if eq is None:
            eq = d_eco.get("equipped", {})
            self.equipped_cosmetics = eq
        
        self.was_wearing_pijama = eq.get("pijama", False)
        if not self.was_wearing_pijama:
            eq["pijama"] = True
            eq["calabaza"] = False

        self.is_drinking_coffee = True
        self.coffee_tick = 0
        self.coffee_total_ticks = 145
        self.coffee_sprite = "pijama_coffee_0"
        self.vx = 0.0
        self.vy = 0.0
        self.hop_offset = 0.0
        self._update_sprite_image()

    def _update_pijama_coffee(self):
        t = self.coffee_tick

        if t >= self.coffee_total_ticks:
            self.is_drinking_coffee = False
            self.coffee_sprite = "pijama_coffee_0"
            self.hop_offset = 0.0
            self.alert_duration = 24
            self.do_hop(height=-7.0)
            try:
                import winsound
                winsound.Beep(1046, 70)
                winsound.Beep(1318, 110)
            except Exception:
                pass
            msg = "¡Ahhh, qué rico café marciano! ☕✨ Baterías recargadas y circuitos listos."
            self.show_speech_bubble(msg, duration_ms=4000)
            if self.dialog_window and self.dialog_window.winfo_exists():
                self.response_lbl.config(text=msg)
                self._reposition_dialog()
            if not getattr(self, 'was_wearing_pijama', True):
                eq = getattr(self, 'equipped_cosmetics', {})
                eq["pijama"] = False
            self._update_sprite_image()
            return

        # Cuadro 1 a 3: sacando el café
        if t < 12:
            self.coffee_sprite = "pijama_coffee_0"
        elif t < 24:
            self.coffee_sprite = "pijama_coffee_1"
        elif t < 36:
            self.coffee_sprite = "pijama_coffee_2"
        # Cuadro 4: tomando el café (ojos cerrados, café en la taza)
        elif t < 65:
            self.coffee_sprite = "pijama_coffee_3"
            if t == 36:
                try:
                    import winsound
                    winsound.Beep(880, 50)
                    winsound.Beep(1174, 90)
                except Exception:
                    pass
        # Cuadro 5: se le acaba el café (taza vacía, saboreando)
        elif t < 92:
            self.coffee_sprite = "pijama_coffee_4"
        # Cuadro 6 a 7: guardando la taza
        elif t < 105:
            self.coffee_sprite = "pijama_coffee_5"
        elif t < 118:
            self.coffee_sprite = "pijama_coffee_6"
        # Volver al cuadro 1
        elif t < 130:
            self.coffee_sprite = "pijama_coffee_0"
        # Y a thinking 2 con pijama (mirada complaciente hacia un lado con pijama)
        else:
            self.coffee_sprite = "pijama_right"

        self.coffee_tick += 1
        self._update_sprite_image()
        self._update_window_pos()
        if self.dialog_window and self.dialog_window.winfo_exists():
            self._reposition_dialog()

    def start_calabaza_boo(self):
        """Inicia la animación exclusiva de Susto con Casco de Calabaza (v1.1.0)."""
        if (self.is_doing_calabaza_boo or self.is_drinking_coffee or self.is_blowing_bubbles
                or self.is_doing_balloon or self.is_doing_backflip or self.is_dancing
                or self.is_rolling_dice or self.is_watering_flower or self.is_dragging):
            return

        if self.is_sleeping:
            self.wake_up()

        d_eco = self._load_economy_data()
        if d_eco.get("inventory", {}).get("casco_calabaza", 0) <= 0:
            self.show_speech_bubble("¡Necesitas comprar el Casco de Calabaza en Mart-Mart (40 🪙) para hacer ¡BOO!! 🎃", duration_ms=3500)
            return

        eq = getattr(self, 'equipped_cosmetics', None)
        if eq is None:
            eq = d_eco.get("equipped", {})
            self.equipped_cosmetics = eq

        self.was_wearing_calabaza = eq.get("calabaza", False)
        self.prev_pijama_before_boo = eq.get("pijama", False)
        if not self.was_wearing_calabaza:
            eq["calabaza"] = True
            eq["pijama"] = False

        self.is_doing_calabaza_boo = True
        self.calabaza_tick = 0
        self.calabaza_total_ticks = 148
        self.calabaza_sprite = "calabaza_boo_0"
        self.vx = 0.0
        self.vy = 0.0
        self.hop_offset = 0.0
        self._update_sprite_image()

    def _update_calabaza_boo(self):
        t = self.calabaza_tick

        if t >= self.calabaza_total_ticks:
            self.is_doing_calabaza_boo = False
            self.calabaza_sprite = "calabaza_boo_0"
            self.hop_offset = 0.0
            self.alert_duration = 20
            self.do_hop(height=-5.0)
            msg = "¡BOO! 🎃 ...Ups, se me desinfló el disfraz 😅"
            self.show_speech_bubble(msg, duration_ms=4000)
            if self.dialog_window and self.dialog_window.winfo_exists():
                self.response_lbl.config(text=msg)
                self._reposition_dialog()
            if not getattr(self, 'was_wearing_calabaza', True):
                eq = getattr(self, 'equipped_cosmetics', {})
                eq["calabaza"] = False
                eq["pijama"] = getattr(self, 'prev_pijama_before_boo', False)
            self._update_sprite_image()
            return

        # Frames 1 a 3: poniéndose la calabaza
        if t < 10:
            self.calabaza_sprite = "calabaza_boo_0"
        elif t < 20:
            self.calabaza_sprite = "calabaza_boo_1"
        elif t < 30:
            self.calabaza_sprite = "calabaza_boo_2"
        # Frames 4 y 5: sonrisa quisquillosa
        elif t < 45:
            self.calabaza_sprite = "calabaza_boo_3"
        elif t < 60:
            self.calabaza_sprite = "calabaza_boo_4"
        # Frames 6 y 7: ¡grita BOO!
        elif t < 73:
            self.calabaza_sprite = "calabaza_boo_5"
            if t == 60:
                self.do_hop(height=-6.5)
                try:
                    import winsound
                    winsound.Beep(660, 60)
                    winsound.Beep(880, 110)
                except Exception:
                    pass
        elif t < 86:
            self.calabaza_sprite = "calabaza_boo_6"
        # Frames 8 y 9: se le cae el traje y cara de confundido
        elif t < 102:
            self.calabaza_sprite = "calabaza_boo_7"
            if t == 86:
                try:
                    import winsound
                    winsound.Beep(440, 60)
                    winsound.Beep(294, 120)
                except Exception:
                    pass
        elif t < 126:
            self.calabaza_sprite = "calabaza_boo_8"
        # Frame 10: thinking 2 con el traje desinflado antes del fin
        else:
            self.calabaza_sprite = "calabaza_boo_9"

        self.calabaza_tick += 1
        self._update_sprite_image()
        self._update_window_pos()
        if self.dialog_window and self.dialog_window.winfo_exists():
            self._reposition_dialog()

    def start_balloon(self):
        """Inicia la animación del Globo (Inflado, flotación suave y ¡POP!)."""
        if self.is_doing_balloon or self.is_doing_backflip or self.is_dancing or self.is_rolling_dice or self.is_watering_flower or self.is_blowing_bubbles or self.is_dragging:
            return

        if self.is_sleeping:
            self.wake_up()

        self.is_doing_balloon = True
        self.balloon_tick = 0
        self.balloon_sprite = "balloon_0"
        self.vx = 0.0
        self.vy = 0.0
        self.hop_offset = 0.0
        self._update_sprite_image()

    def _update_balloon(self):
        t = self.balloon_tick

        # Fase 1: Inflado del globo (Frames 0 al 5) - ~0.3s por frame (9 ticks c/u)
        if t < 9:
            self.balloon_sprite = "balloon_0"
            self.hop_offset = 0.0
            if t == 1:
                try: winsound.Beep(440, 35)
                except Exception: pass
        elif t < 18:
            self.balloon_sprite = "balloon_1"
            self.hop_offset = 0.0
            if t == 9:
                try: winsound.Beep(494, 35)
                except Exception: pass
        elif t < 27:
            self.balloon_sprite = "balloon_2"
            self.hop_offset = 0.0
            if t == 18:
                try: winsound.Beep(554, 35)
                except Exception: pass
        elif t < 36:
            self.balloon_sprite = "balloon_3"
            self.hop_offset = 0.0
            if t == 27:
                try: winsound.Beep(622, 35)
                except Exception: pass
        elif t < 45:
            self.balloon_sprite = "balloon_4"
            self.hop_offset = 0.0
            if t == 36:
                try: winsound.Beep(698, 35)
                except Exception: pass
        elif t < 54:
            self.balloon_sprite = "balloon_5"
            self.hop_offset = 0.0
            if t == 45:
                try: winsound.Beep(784, 40)
                except Exception: pass

        # Fase 2: Flotación en el aire (Frames 6 y 7)
        elif t < 75:
            self.balloon_sprite = "balloon_6"
            # Elevación suave hacia el aire
            progress = (t - 54) / 20.0
            self.hop_offset = -14.0 * progress
            if t == 54:
                try: winsound.Beep(880, 50)
                except Exception: pass
        elif t < 96:
            self.balloon_sprite = "balloon_7"
            # Vaivén flotante en el aire
            self.hop_offset = -14.0 - 4.0 * math.sin((t - 75) * 0.25)
            if t == 75:
                try: winsound.Beep(988, 50)
                except Exception: pass

        # Fase 3: ¡POP! Explosión (Frame 8)
        elif t < 107:
            self.balloon_sprite = "balloon_8"
            self.hop_offset = 0.0
            if t == 96:
                try:
                    import winsound
                    winsound.Beep(1318, 30)
                    winsound.Beep(260, 70)
                except Exception:
                    pass

        # Fase 4: Reacción de sorpresa y aterrizaje (thinking_2)
        elif t < 136:
            self.balloon_sprite = "thinking_2"
            if t == 107:
                self.hop_offset = 3.0  # Rebote de impacto en el suelo
            elif t == 110:
                self.hop_offset = -2.0
            elif t >= 115:
                self.hop_offset = 0.0

        # Fase 5: Fin de la animación y vuelta a la normalidad
        else:
            self.is_doing_balloon = False
            self.balloon_sprite = "center"
            self.current_dir = "center"
            self.hop_offset = 0.0
            self.alert_duration = 18
            self.next_idle_flavor = "backflip"  # Alterna a backflip para la próxima espera
            self.do_hop(height=-10.0)
            self._update_sprite_image()
            return

        self._update_sprite_image()
        self._update_window_pos()
        if self.dialog_window and self.dialog_window.winfo_exists():
            self._reposition_dialog()

        self.balloon_tick += 1

    def start_backflip(self, force_double=False, force_style=None):
        """Inicia la acrobacia del Backflip (Salto Mortal 360° o Doble Backflip Especial)."""
        if self.is_doing_backflip or self.is_doing_balloon or self.is_dancing or self.is_rolling_dice or self.is_watering_flower or self.is_blowing_bubbles or self.is_dragging:
            return
            
        if self.is_sleeping:
            self.wake_up()

        # Determinar si este salto es un Doble Backflip (por comando o cada 3 a 5 saltos)
        if force_double or ((self.backflip_counter + 1) >= self.backflip_threshold):
            self.is_double_backflip = True
            if force_style in (1, 2):
                self.double_flip_style = force_style
            self.backflip_counter = 0
            self.backflip_threshold = random.randint(3, 5)
            self.double_flip_phase = 1
            if self.double_flip_style == 1:
                self.backflip_total_ticks = 30
            else:
                self.backflip_total_ticks = 44
        else:
            self.is_double_backflip = False
            self.backflip_counter += 1
            self.backflip_total_ticks = 32

        self.is_doing_backflip = True
        self.backflip_tick = 0
        self.backflip_sprite = "center"
        self.vx = 0.0
        self.vy = 0.0

        if self.current_dir == "right":
            self.backflip_dir_x = -1.0
        elif self.current_dir == "left":
            self.backflip_dir_x = 1.0
        else:
            self.backflip_dir_x = -1.0 if self.pos_x > (self.screen_w / 2) else 1.0

        if self.pos_x < 65:
            self.backflip_dir_x = 1.0
        elif self.pos_x > (self.screen_w - self.win_w - 65):
            self.backflip_dir_x = -1.0

        self._update_sprite_image()

    def _update_backflip(self):
        t = self.backflip_tick

        if not self.is_double_backflip:
            # ----------------------------------------------------
            # MODO 0: BACKFLIP NORMAL (360° clásico)
            # ----------------------------------------------------
            if t == 4:
                try:
                    import winsound
                    winsound.Beep(587, 60)
                except Exception:
                    pass

            if t < 4:
                self.hop_offset = 3.0 * (t / 3.0)
                self.backflip_sprite = "center"
            elif t < 27:
                flight_t = (t - 4) / 23.0
                apex = 52.0
                self.hop_offset = -apex * (4.0 * flight_t * (1.0 - flight_t))
                self.pos_x += self.backflip_dir_x * 0.95
                self._clamp_to_screen()

                rot_angles = [45, 90, 135, 180, 225, 270, 315]
                if self.backflip_dir_x < 0:
                    frame_idx = min(6, int(flight_t * 7))
                else:
                    frame_idx = 6 - min(6, int(flight_t * 7))

                ang = rot_angles[frame_idx]
                self.backflip_sprite = f"flip_{ang}"
            else:
                if t == 27:
                    self.hop_offset = 0.0
                    try:
                        import winsound
                        winsound.Beep(880, 70)
                        winsound.Beep(1175, 90)
                    except Exception:
                        pass
                elif t == 28:
                    self.hop_offset = 2.0
                elif t == 29:
                    self.hop_offset = -3.0
                else:
                    self.hop_offset = 0.0

                self.backflip_sprite = "center"

            self._update_sprite_image()
            self._update_window_pos()
            if self.dialog_window and self.dialog_window.winfo_exists():
                self._reposition_dialog()

            self.backflip_tick += 1
            if self.backflip_tick >= self.backflip_total_ticks:
                self.is_doing_backflip = False
                self.hop_offset = 0.0
                self.alert_duration = 18
                self.current_dir = "center"
                self._update_sprite_image()

        elif self.double_flip_style == 1:
            # ----------------------------------------------------
            # MODO 1: DOBLE BACKFLIP - COMBO x2 ENCADENADO
            # ----------------------------------------------------
            rot_angles = [45, 90, 135, 180, 225, 270, 315]

            if self.double_flip_phase == 1:
                # FASE 1: Primer mortal
                if t == 4:
                    try:
                        import winsound
                        winsound.Beep(587, 60)
                    except Exception:
                        pass

                if t < 4:
                    self.hop_offset = 3.0 * (t / 3.0)
                    self.backflip_sprite = "center"
                elif t < 26:
                    flight_t = (t - 4) / 22.0
                    apex = 52.0
                    self.hop_offset = -apex * (4.0 * flight_t * (1.0 - flight_t))
                    self.pos_x += self.backflip_dir_x * 0.95
                    self._clamp_to_screen()

                    if self.backflip_dir_x < 0:
                        frame_idx = min(6, int(flight_t * 7))
                    else:
                        frame_idx = 6 - min(6, int(flight_t * 7))
                    self.backflip_sprite = f"flip_{rot_angles[frame_idx]}"
                else:
                    # Contacto con el suelo y rebote elástico inmediato para el segundo salto
                    if t == 26:
                        self.hop_offset = 3.0
                        self.backflip_sprite = "center"
                        try:
                            import winsound
                            winsound.Beep(740, 50)
                        except Exception:
                            pass
                        # Rebotar en sentido opuesto si hay espacio para efecto combo ping-pong
                        if self.backflip_dir_x > 0 and (self.screen_w - self.pos_x < 130):
                            self.backflip_dir_x = -1.0
                        elif self.backflip_dir_x < 0 and (self.pos_x < 130):
                            self.backflip_dir_x = 1.0
                        else:
                            self.backflip_dir_x = -self.backflip_dir_x

                        self.double_flip_phase = 2
                        self.backflip_tick = 3  # siguiente tick será 4 e impulsará el segundo salto
                        self._update_sprite_image()
                        self._update_window_pos()
                        return

            else:
                # FASE 2: Segundo mortal encadenado (más alto, potente y triunfal)
                if t == 4:
                    try:
                        import winsound
                        winsound.Beep(784, 65)
                    except Exception:
                        pass

                if t < 4:
                    self.hop_offset = 3.5 * (t / 3.0)
                    self.backflip_sprite = "center"
                elif t < 26:
                    flight_t = (t - 4) / 22.0
                    apex = 68.0  # ¡Más alto en el segundo salto!
                    self.hop_offset = -apex * (4.0 * flight_t * (1.0 - flight_t))
                    self.pos_x += self.backflip_dir_x * 1.15
                    self._clamp_to_screen()

                    if self.backflip_dir_x < 0:
                        frame_idx = min(6, int(flight_t * 7))
                    else:
                        frame_idx = 6 - min(6, int(flight_t * 7))
                    self.backflip_sprite = f"flip_{rot_angles[frame_idx]}"
                else:
                    if t == 26:
                        self.hop_offset = 2.0
                        try:
                            import winsound
                            winsound.Beep(880, 60)
                            winsound.Beep(1175, 70)
                            winsound.Beep(1568, 120)
                        except Exception:
                            pass
                    elif t == 27:
                        self.hop_offset = -4.0
                    elif t == 28:
                        self.hop_offset = 1.0
                    else:
                        self.hop_offset = 0.0

                    self.backflip_sprite = "center"

            self._update_sprite_image()
            self._update_window_pos()
            if self.dialog_window and self.dialog_window.winfo_exists():
                self._reposition_dialog()

            self.backflip_tick += 1
            if self.double_flip_phase == 2 and self.backflip_tick >= self.backflip_total_ticks:
                self.is_doing_backflip = False
                self.is_double_backflip = False
                self.double_flip_phase = 1
                self.double_flip_style = 2  # ¡Alterna al estilo 2 (720°) para el próximo!
                self.hop_offset = 0.0
                self.alert_duration = 24
                self.current_dir = "center"
                self.do_hop(height=-16.0)
                self._update_sprite_image()

        else:
            # ----------------------------------------------------
            # MODO 2: DOBLE BACKFLIP - MEGA SALTO 720° EN EL AIRE
            # ----------------------------------------------------
            rot_angles = [45, 90, 135, 180, 225, 270, 315]

            if t == 4:
                try:
                    import winsound
                    winsound.Beep(659, 80)
                except Exception:
                    pass

            if t < 5:
                self.hop_offset = 4.5 * (t / 4.0)
                self.backflip_sprite = "center"
            elif t < 37:
                # Vuelo extendido de 32 ticks con gran altura
                flight_t = (t - 5) / 32.0
                apex = 84.0  # ¡Gran altitud para dar dos vueltas completas!
                self.hop_offset = -apex * (4.0 * flight_t * (1.0 - flight_t))
                self.pos_x += self.backflip_dir_x * 1.35
                self._clamp_to_screen()

                # Dos giros completos (720°) continuos
                rot_phase = (flight_t * 2.0) % 1.0
                if self.backflip_dir_x < 0:
                    frame_idx = min(6, int(rot_phase * 7))
                else:
                    frame_idx = 6 - min(6, int(rot_phase * 7))
                self.backflip_sprite = f"flip_{rot_angles[frame_idx]}"

                # Sonido de destello entre vuelta 1 y vuelta 2 (a mitad del vuelo)
                if t == 21:
                    try:
                        import winsound
                        winsound.Beep(1318, 50)
                    except Exception:
                        pass
            else:
                if t == 37:
                    self.hop_offset = 3.0
                    try:
                        import winsound
                        winsound.Beep(1046, 60)
                        winsound.Beep(1318, 70)
                        winsound.Beep(1760, 140)
                    except Exception:
                        pass
                elif t == 38:
                    self.hop_offset = -5.0
                elif t == 39:
                    self.hop_offset = 2.0
                else:
                    self.hop_offset = 0.0

                self.backflip_sprite = "center"

            self._update_sprite_image()
            self._update_window_pos()
            if self.dialog_window and self.dialog_window.winfo_exists():
                self._reposition_dialog()

            self.backflip_tick += 1
            if self.backflip_tick >= self.backflip_total_ticks:
                self.is_doing_backflip = False
                self.is_double_backflip = False
                self.double_flip_style = 1  # ¡Alterna al estilo 1 (Combo x2) para el próximo!
                self.hop_offset = 0.0
                self.alert_duration = 24
                self.current_dir = "center"
                self.do_hop(height=-18.0)
                self._update_sprite_image()
            self.current_dir = "center"
            self._update_sprite_image()

    def quit_app(self):
        for r in getattr(self, "_pending_sell_rewards", []):
            if not r.get("claimed"):
                r["claimed"] = True
                d = self._load_economy_data()
                d["mart_coins"] = d.get("mart_coins", 0) + r["coins"]
                self._save_economy_data(d)
        for b in getattr(self, "_pending_buy_boxes", []):
            if not b.get("claimed"):
                b["claimed"] = True
                try: b["apply"]()
                except Exception: pass
        if self.dialog_window and self.dialog_window.winfo_exists():
            self.dialog_window.destroy()
        self.root.destroy()
        sys.exit(0)

    # ----------------------------------------------------
    # GESTIÓN DEL CEREBRO ONLINE (CONEXIÓN REMOTA)
    # ----------------------------------------------------
    def _get_config_path(self):
        return os.path.join(DATA_DIR, "config.json")

    def _load_cached_brain_url(self):
        try:
            cfg_path = self._get_config_path()
            if os.path.exists(cfg_path):
                with open(cfg_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                    return cfg.get("custom_brain_url") or cfg.get("cached_brain_url")
        except Exception:
            pass
        return None

    def _save_cached_brain_url(self, url, is_custom=False):
        try:
            cfg_path = self._get_config_path()
            cfg = {}
            if os.path.exists(cfg_path):
                with open(cfg_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
            if is_custom:
                cfg["custom_brain_url"] = url
            else:
                cfg["cached_brain_url"] = url
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2)
        except Exception:
            pass

    def get_online_brain_url(self):
        cached = getattr(self, "online_brain_url", None)
        if cached:
            return cached
        loaded = self._load_cached_brain_url()
        if loaded:
            self.online_brain_url = loaded
            return loaded

        # Intentar obtener de GitHub rápidamente
        try:
            req = urllib.request.Request(UPDATE_CHECK_URL, headers={"User-Agent": f"Martes-Mini/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                burl = data.get("online_brain_url", "").strip()
                if burl:
                    self.online_brain_url = burl
                    self._save_cached_brain_url(burl)
                    return burl
        except Exception:
            pass
        return None

    def show_brain_status_dialog(self):
        theme = PALETTE_THEMES[self.current_palette]
        bw = tk.Toplevel(self.root)
        bw.title("Cerebro Online")
        bw.attributes("-topmost", True)
        bw.overrideredirect(True)
        bw.config(bg=theme["border"])

        ico_path = os.path.join(ASSETS_DIR, "martes.ico")
        if os.path.exists(ico_path):
            try:
                bw.iconbitmap(ico_path)
            except Exception:
                pass

        pw, ph = 320, 210
        px = int(self.pos_x + (self.win_w / 2) - (pw / 2))
        py = int(self.pos_y - ph - 10)
        if py < 10:
            py = int(self.pos_y + self.win_h + 10)
        px = max(10, min(px, self.screen_w - pw - 10))
        bw.geometry(f"{pw}x{ph}+{px}+{py}")

        inner = tk.Frame(bw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=8, pady=(8, 4))
        tk.Label(top_f, text="◈ CEREBRO ONLINE 🪐", font=("Consolas", 9, "bold"), fg=theme["accent"], bg=theme["bg"]).pack(side=tk.LEFT)
        close_btn = tk.Label(top_f, text="✕", font=("Consolas", 10, "bold"), fg=theme["border"], bg=theme["bg"], cursor="hand2")
        close_btn.pack(side=tk.RIGHT)
        close_btn.bind("<Button-1>", lambda e: bw.destroy())

        status_lbl = tk.Label(inner, text="Comprobando conexión...", font=("Consolas", 8), fg=theme["text"], bg=theme["bg"], justify=tk.LEFT, wraplength=300)
        status_lbl.pack(padx=8, pady=4, anchor="w")

        url_frame = tk.Frame(inner, bg=theme["bg"])
        url_frame.pack(fill=tk.X, padx=8, pady=4)
        tk.Label(url_frame, text="URL Anfitrión:", font=("Consolas", 7), fg=theme["border"], bg=theme["bg"]).pack(anchor="w")
        url_entry = tk.Entry(url_frame, font=("Consolas", 8), bg=theme["input_bg"], fg=theme["text"], insertbackground=theme["accent"], bd=1, relief="solid")
        url_entry.pack(fill=tk.X, pady=(2, 4))
        
        current_burl = self.get_online_brain_url() or ""
        url_entry.insert(0, current_burl)

        btn_frame = tk.Frame(inner, bg=theme["bg"])
        btn_frame.pack(fill=tk.X, padx=8, pady=6)

        def save_custom_url():
            u = url_entry.get().strip()
            self._save_cached_brain_url(u, is_custom=True)
            self.online_brain_url = u
            check_status()

        save_btn = tk.Button(btn_frame, text="Guardar URL", font=("Consolas", 8), bg=theme["accent"], fg="#000", bd=0, padx=6, pady=2, cursor="hand2", command=save_custom_url)
        save_btn.pack(side=tk.LEFT, padx=(0, 6))

        test_btn = tk.Button(btn_frame, text="Probar", font=("Consolas", 8), bg=theme["border"], fg=theme["text"], bd=0, padx=6, pady=2, cursor="hand2", command=lambda: check_status())
        test_btn.pack(side=tk.LEFT)

        def check_status():
            status_lbl.config(text="Verificando disponibilidad...")
            def worker():
                # 1. Probar local
                local_ok = False
                try:
                    with urllib.request.urlopen(f"{OLLAMA_API_URL.replace('/api/chat', '/api/tags')}", timeout=1) as r:
                        if r.status == 200: local_ok = True
                except Exception:
                    pass

                if local_ok:
                    msg = "🟢 Conectado a Ollama Local\n(Tu PC tiene el motor activo)."
                    self.root.after(0, lambda: status_lbl.config(text=msg, fg=theme["accent"]))
                    return

                # 2. Probar online
                target_url = url_entry.get().strip() or self.get_online_brain_url()
                if target_url:
                    test_ep = target_url.replace("/api/chat", "/")
                    online_ok = False
                    try:
                        with urllib.request.urlopen(test_ep, timeout=4) as r:
                            if r.status == 200: online_ok = True
                    except Exception:
                        pass

                    if online_ok:
                        msg = f"🟢 Conectado al Cerebro Online!\nIA generativa remota lista."
                        self.root.after(0, lambda: status_lbl.config(text=msg, fg=theme["accent"]))
                        return

                msg = "⚪ Modo Offline Autónomo.\nEl anfitrión no está transmitiendo ahora.\n(Martes responderá con su personalidad offline)."
                self.root.after(0, lambda: status_lbl.config(text=msg, fg=theme["text"]))

            threading.Thread(target=worker, daemon=True).start()

        self.root.after(100, check_status)

    # ----------------------------------------------------
    # SISTEMA DE ACTUALIZACIÓN AUTOMÁTICA VÍA GITHUB
    # ----------------------------------------------------
    def check_for_updates_silent(self):
        """Comprobación silenciosa en segundo plano al iniciar."""
        threading.Thread(target=self._check_updates_worker, args=(False,), daemon=True).start()

    def check_for_updates_manual(self):
        """Comprobación manual invocada desde el menú contextual."""
        try:
            self.show_speech_bubble("🔍 Buscando actualizaciones...", duration_ms=2500)
        except Exception:
            pass
        threading.Thread(target=self._check_updates_worker, args=(True,), daemon=True).start()

    def _check_updates_worker(self, manual=False):
        if GITHUB_USER == "TU_USUARIO":
            if manual:
                self.root.after(0, lambda: messagebox.showinfo(
                    "Martes - Actualizaciones",
                    f"Martes Mini v{APP_VERSION} ✨\n\n"
                    "El repositorio de GitHub aún no está vinculado.\n"
                    "Para activar las actualizaciones automáticas, indica tu usuario\n"
                    "y repositorio de GitHub en mini_martes.py."
                ))
            return

        try:
            req = urllib.request.Request(
                UPDATE_CHECK_URL,
                headers={"User-Agent": f"Martes-Mini/{APP_VERSION}"}
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))

            remote_ver = str(data.get("version", "")).strip()
            notes = str(data.get("notes", "Mejoras de rendimiento y correcciones.")).strip()
            download_url = str(data.get("download_url", "")).strip()
            brain_url = str(data.get("online_brain_url", "")).strip()
            if brain_url:
                self.online_brain_url = brain_url
                self._save_cached_brain_url(brain_url)

            def parse_ver(v):
                nums = [int(x) for x in re.findall(r'\d+', str(v))]
                return nums if nums else [0]

            if parse_ver(remote_ver) > parse_ver(APP_VERSION):
                self.root.after(0, lambda: self._prompt_update(remote_ver, notes, download_url))
            else:
                if manual:
                    self.root.after(0, lambda: self.show_speech_bubble(
                        f"✨ ¡Tienes la versión más reciente! (v{APP_VERSION})", duration_ms=3500
                    ))
        except Exception as e:
            if manual:
                self.root.after(0, lambda err=e: self.show_speech_bubble(
                    f"⚠️ No se pudo comprobar actualizaciones: {err}", duration_ms=4000
                ))

    def _prompt_update(self, new_ver, notes, download_url):
        """Ventana retro no-bloqueante de actualización disponible (compatible con Linux/macOS/Windows)."""
        if hasattr(self, 'update_prompt_window') and self.update_prompt_window and self.update_prompt_window.winfo_exists():
            self.update_prompt_window.lift()
            self.update_prompt_window.focus_force()
            return

        theme = PALETTE_THEMES[self.current_palette]
        uw = tk.Toplevel(self.root)
        self.update_prompt_window = uw
        uw.title("Actualización Disponible - Martes")
        uw.attributes("-topmost", True)
        uw.overrideredirect(True)
        uw.config(bg=theme["accent"])

        w, h = 360, 260
        px = max(10, min(int(self.pos_x + self.win_w / 2 - w / 2), self.screen_w - w - 10))
        py = max(10, int(self.pos_y - h - 10))
        uw.geometry(f"{w}x{h}+{px}+{py}")

        def start_drag(e):
            uw._dx, uw._dy = e.x, e.y
        def do_drag(e):
            nx = max(5, min(uw.winfo_x() + e.x - uw._dx, self.screen_w - w - 5))
            ny = max(5, min(uw.winfo_y() + e.y - uw._dy, self.screen_h - h - 5))
            uw.geometry(f"+{nx}+{ny}")

        inner = tk.Frame(uw, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_f = tk.Frame(inner, bg=theme["bg"])
        top_f.pack(fill=tk.X, padx=10, pady=(8, 4))
        tl = tk.Label(top_f, text=f"🚀 ACTUALIZACIÓN v{new_ver}", font=("Consolas", 9, "bold"),
                      fg=theme["accent"], bg=theme["bg"])
        tl.pack(side=tk.LEFT)
        for wd in (top_f, tl):
            wd.bind("<Button-1>", start_drag)
            wd.bind("<B1-Motion>", do_drag)
        cb = tk.Label(top_f, text="✕", font=("Consolas", 11, "bold"), fg=theme["accent"], bg=theme["bg"], cursor="hand2")
        cb.pack(side=tk.RIGHT)
        cb.bind("<Button-1>", lambda e: uw.destroy())

        ver_lbl = tk.Label(inner, text=f"Instalada: v{APP_VERSION}   →   Nueva: v{new_ver}",
                           font=("Consolas", 8, "bold"), fg="#88ff88", bg=theme["input_bg"], pady=4)
        ver_lbl.pack(fill=tk.X, padx=10, pady=(0, 6))

        notes_lbl = tk.Label(inner, text=notes, font=("Consolas", 8), fg=theme["text"], bg=theme["bg"],
                             wraplength=330, justify=tk.LEFT, anchor="nw")
        notes_lbl.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 8))

        btn_f = tk.Frame(inner, bg=theme["bg"])
        btn_f.pack(fill=tk.X, padx=10, pady=(0, 10))
        tk.Button(btn_f, text="🚀 Actualizar ahora", font=("Consolas", 8, "bold"),
                  bg="#238636", fg="#ffffff", bd=0, relief="flat", highlightthickness=0,
                  cursor="hand2", padx=10, pady=5,
                  command=lambda: [uw.destroy(), self._start_download_update(new_ver, download_url)]
                  ).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))
        tk.Button(btn_f, text="Más tarde", font=("Consolas", 8, "bold"),
                  bg=theme["input_bg"], fg=theme["text"], bd=0, relief="flat", highlightthickness=0,
                  cursor="hand2", padx=10, pady=5, command=uw.destroy
                  ).pack(side=tk.LEFT, padx=(4, 0))

        uw.bind("<Escape>", lambda e: uw.destroy())
        uw.focus_force()

    def _start_download_update(self, new_ver, download_url):
        theme = PALETTE_THEMES[self.current_palette]
        prog_win = tk.Toplevel(self.root)
        prog_win.title("Actualizando Martes")
        prog_win.attributes("-topmost", True)
        prog_win.overrideredirect(True)
        prog_win.config(bg=theme["border"])

        ico_path = os.path.join(ASSETS_DIR, "martes.ico")
        if os.path.exists(ico_path):
            try:
                prog_win.iconbitmap(ico_path)
            except Exception:
                pass

        pw, ph = 290, 105
        px = int(self.pos_x + (self.win_w / 2) - (pw / 2))
        py = int(self.pos_y - ph - 10)
        if py < 10:
            py = int(self.pos_y + self.win_h + 10)
        px = max(10, min(px, self.screen_w - pw - 10))
        prog_win.geometry(f"{pw}x{ph}+{px}+{py}")

        inner = tk.Frame(prog_win, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        lbl = tk.Label(
            inner,
            text=f"◈ Actualizando a v{new_ver} 🚀",
            font=("Consolas", 9, "bold"),
            fg=theme["accent"],
            bg=theme["bg"]
        )
        lbl.pack(pady=(8, 2))

        status_lbl = tk.Label(
            inner,
            text="Conectando...",
            font=("Consolas", 8),
            fg=theme["text"],
            bg=theme["bg"]
        )
        status_lbl.pack(pady=(0, 6))

        bar_canvas = tk.Canvas(inner, width=250, height=8, bg=theme["input_bg"], highlightthickness=1, highlightbackground=theme["border"])
        bar_canvas.pack(pady=(0, 6))
        bar_rect = bar_canvas.create_rectangle(0, 0, 0, 8, fill=theme["accent"], width=0)

        def worker():
            if os.name != 'nt':
                import zipfile
                temp_py = os.path.join(BASE_DIR, f"mini_martes_update_{os.getpid()}.py.part")
                temp_zip = os.path.join(BASE_DIR, f"martes_update_{os.getpid()}.zip.part")
                try:
                    py_urls = [
                        f"https://github.com/{GITHUB_USER}/{GITHUB_REPO}/releases/download/v{new_ver}/mini_martes.py",
                        f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/main/mini_martes.py",
                    ]
                    py_data = None
                    for purl in py_urls:
                        try:
                            req = urllib.request.Request(purl, headers={"User-Agent": f"Martes-Mini/{APP_VERSION}"})
                            with urllib.request.urlopen(req, timeout=20) as resp:
                                py_data = resp.read()
                            if py_data and b"APP_VERSION" in py_data:
                                break
                        except Exception:
                            py_data = None
                    if not py_data or b"APP_VERSION" not in py_data:
                        raise Exception("No se encontró mini_martes.py en el release.")
                    compile(py_data.decode("utf-8"), "mini_martes.py", "exec")
                    with open(temp_py, "wb") as f:
                        f.write(py_data)

                    zip_url = f"https://github.com/{GITHUB_USER}/{GITHUB_REPO}/releases/download/v{new_ver}/Martes-Mini-Portable.zip"
                    req_z = urllib.request.Request(zip_url, headers={"User-Agent": f"Martes-Mini/{APP_VERSION}"})
                    with urllib.request.urlopen(req_z, timeout=30) as resp:
                        total_size = int(resp.headers.get("content-length", 0))
                        downloaded = 0
                        with open(temp_zip, "wb") as f:
                            while True:
                                chunk = resp.read(64 * 1024)
                                if not chunk:
                                    break
                                f.write(chunk)
                                downloaded += len(chunk)
                                if total_size > 0:
                                    frac = min(1.0, downloaded / total_size)
                                    pct = int(frac * 100)
                                    msg = f"{downloaded / (1024*1024):.1f} MB / {total_size / (1024*1024):.1f} MB ({pct}%)"
                                    self.root.after(0, lambda m=msg, w=frac * 250: (status_lbl.config(text=m), bar_canvas.coords(bar_rect, 0, 0, w, 8)) if prog_win.winfo_exists() else None)

                    with zipfile.ZipFile(temp_zip, "r") as zf:
                        for name in zf.namelist():
                            if name.startswith("assets/") or name in ("version.json", "README.md"):
                                if not name.endswith("/"):
                                    target_p = os.path.join(BASE_DIR, name)
                                    os.makedirs(os.path.dirname(target_p), exist_ok=True)
                                    with zf.open(name) as src, open(target_p, "wb") as dst:
                                        dst.write(src.read())

                    try: os.remove(temp_zip)
                    except Exception: pass

                    cur_script = os.path.abspath(__file__)
                    os.replace(temp_py, cur_script)

                    def restart_posix():
                        if prog_win.winfo_exists():
                            prog_win.destroy()
                        try:
                            self.root.destroy()
                        except Exception:
                            pass
                        os.execv(sys.executable, [sys.executable, cur_script])

                    self.root.after(0, lambda: status_lbl.config(text="¡Instalado! Reiniciando...") if prog_win.winfo_exists() else None)
                    self.root.after(600, restart_posix)
                except Exception as e:
                    for tp in (temp_py, temp_zip):
                        if os.path.exists(tp):
                            try: os.remove(tp)
                            except Exception: pass
                    self.root.after(0, lambda err=e: (prog_win.destroy() if prog_win.winfo_exists() else None, messagebox.showerror("Error al actualizar", f"No se pudo actualizar:\n{err}")))
                return

            is_zip_pkg = download_url.lower().split("?")[0].endswith(".zip")
            temp_part = os.path.join(
                EXE_DIR,
                f"Martes_update_{os.getpid()}.zip.part" if is_zip_pkg else f"Martes_update_{os.getpid()}.part"
            )
            final_update_exe = os.path.join(EXE_DIR, "Martes_update.exe")
            staging_dir = os.path.join(EXE_DIR, f"_martes_update_stage_{os.getpid()}")
            try:
                # Limpiar cualquier residuo previo
                if os.path.exists(temp_part):
                    try: os.remove(temp_part)
                    except Exception: pass

                req = urllib.request.Request(
                    download_url,
                    headers={"User-Agent": f"Martes-Mini/{APP_VERSION}"}
                )
                with urllib.request.urlopen(req, timeout=45) as resp:
                    total_size = int(resp.headers.get("content-length", 0))
                    downloaded = 0
                    chunk_size = 64 * 1024
                    with open(temp_part, "wb") as f:
                        while True:
                            chunk = resp.read(chunk_size)
                            if not chunk:
                                break
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total_size > 0:
                                frac = min(1.0, downloaded / total_size)
                                pct = int(frac * 100)
                                mb_down = downloaded / (1024 * 1024)
                                mb_tot = total_size / (1024 * 1024)
                                msg = f"{mb_down:.1f} MB / {mb_tot:.1f} MB ({pct}%)"
                                def update_ui(m=msg, w=frac * 250):
                                    if prog_win.winfo_exists():
                                        status_lbl.config(text=m)
                                        bar_canvas.coords(bar_rect, 0, 0, w, 8)
                                self.root.after(0, update_ui)
                            else:
                                mb_down = downloaded / (1024 * 1024)
                                msg = f"{mb_down:.1f} MB descargados..."
                                self.root.after(0, lambda m=msg: status_lbl.config(text=m) if prog_win.winfo_exists() else None)

                # VERIFICACIÓN RIGUROSA DE INTEGRIDAD
                if total_size > 0 and downloaded < total_size:
                    raise Exception(f"Descarga incompleta ({downloaded}/{total_size} bytes).")

                if downloaded < 5 * 1024 * 1024:
                    raise Exception(f"El archivo descargado es demasiado pequeño o está corrupto ({downloaded} bytes).")

                if is_zip_pkg:
                    import zipfile, shutil as _shutil
                    self.root.after(0, lambda: status_lbl.config(text="Extrayendo paquete portable...") if prog_win.winfo_exists() else None)
                    if os.path.exists(staging_dir):
                        _shutil.rmtree(staging_dir, ignore_errors=True)
                    os.makedirs(staging_dir, exist_ok=True)
                    with zipfile.ZipFile(temp_part, "r") as zf:
                        names = [n.lower() for n in zf.namelist()]
                        has_entry = any(n.endswith("martes.exe") for n in names) or any(n.endswith("mini_martes.py") for n in names)
                        if not has_entry:
                            raise Exception("El ZIP descargado no contiene Martes.")
                        zf.extractall(staging_dir)
                    try: os.remove(temp_part)
                    except Exception: pass

                    def on_done_zip():
                        if prog_win.winfo_exists():
                            status_lbl.config(text="¡Instalando y reiniciando...")
                            bar_canvas.coords(bar_rect, 0, 0, 250, 8)
                        self.root.after(600, lambda: self._apply_zip_update_and_restart(staging_dir))

                    self.root.after(0, on_done_zip)
                else:
                    # Comprobar cabecera PE válida de Windows (MZ)
                    with open(temp_part, "rb") as vf:
                        header = vf.read(2)
                        if header != b"MZ":
                            raise Exception("El archivo descargado no es un ejecutable válido de Windows.")

                    if os.path.exists(final_update_exe):
                        try: os.remove(final_update_exe)
                        except Exception: pass
                    os.rename(temp_part, final_update_exe)

                    def on_done():
                        if prog_win.winfo_exists():
                            status_lbl.config(text="¡Instalando y reiniciando...")
                            bar_canvas.coords(bar_rect, 0, 0, 250, 8)
                        self.root.after(600, lambda: self._apply_update_and_restart(final_update_exe))

                    self.root.after(0, on_done)
            except Exception as e:
                err_msg = str(e)
                if os.path.exists(temp_part):
                    try: os.remove(temp_part)
                    except Exception: pass
                if os.path.exists(staging_dir):
                    try:
                        import shutil as _shutil
                        _shutil.rmtree(staging_dir, ignore_errors=True)
                    except Exception:
                        pass
                def on_err(msg=err_msg):
                    if prog_win.winfo_exists():
                        prog_win.destroy()
                    if messagebox.askyesno(
                        "Error al actualizar",
                        f"No se pudo descargar la actualización:\n{msg}\n\n"
                        "¿Quieres abrir la página de descargas en tu navegador?"
                    ):
                        import webbrowser
                        webbrowser.open(f"https://github.com/{GITHUB_USER}/{GITHUB_REPO}/releases/latest")
                self.root.after(0, on_err)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_zip_update_and_restart(self, staging_dir):
        """Aplica actualización desde paquete portable ZIP conservando partidas/JSON del usuario."""
        target_dir = EXE_DIR
        updater_bat = os.path.join(EXE_DIR, "updater.bat")

        bat_script = (
            "@echo off\r\n"
            "chcp 65001 >nul\r\n"
            "set \"STAGE=" + staging_dir + "\"\r\n"
            "set \"DST=" + target_dir + "\"\r\n"
            "ping -n 3 127.0.0.1 >nul\r\n"
            "robocopy \"%STAGE%\" \"%DST%\" /E /IS /IT /XF martes_conocimiento.json /R:15 /W:1 >nul 2>&1\r\n"
            "rmdir /s /q \"%STAGE%\" >nul 2>&1\r\n"
            "if exist \"%DST%\\python\\pythonw.exe\" (\r\n"
            "    start \"\" /D \"%DST%\" \"%DST%\\python\\pythonw.exe\" \"%DST%\\mini_martes.py\"\r\n"
            ") else if exist \"%DST%\\Martes.exe\" (\r\n"
            "    start \"\" /D \"%DST%\" \"%DST%\\Martes.exe\"\r\n"
            ")\r\n"
            "del \"%~f0\" >nul 2>&1\r\n"
        )
        with open(updater_bat, "w", encoding="utf-8", newline="") as f:
            f.write(bat_script)

        CREATE_NO_WINDOW = 0x08000000
        CREATE_NEW_PROCESS_GROUP = 0x00000200
        subprocess.Popen(
            ["cmd.exe", "/c", updater_bat],
            cwd=EXE_DIR,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
        )
        try:
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass
        os._exit(0)

    def _apply_update_and_restart(self, temp_exe):
        if IS_NUITKA:
            target_exe = os.path.abspath(sys.argv[0])
        elif getattr(sys, 'frozen', False):
            target_exe = sys.executable
        else:
            target_exe = os.path.join(EXE_DIR, "Martes.exe")
        target_dir = os.path.dirname(target_exe)
        updater_bat = os.path.join(EXE_DIR, "updater.bat")

        bat_script = (
            "@echo off\r\n"
            "chcp 65001 >nul\r\n"
            "set \"SRC=" + temp_exe + "\"\r\n"
            "set \"DST=" + target_exe + "\"\r\n"
            "set /a TRIES=0\r\n"
            ":retry_move\r\n"
            "ping -n 2 127.0.0.1 >nul\r\n"
            "if not exist \"%SRC%\" goto done\r\n"
            "move /y \"%SRC%\" \"%DST%\" >nul 2>&1\r\n"
            "if errorlevel 1 (\r\n"
            "    set /a TRIES+=1\r\n"
            "    if %TRIES% LSS 20 goto retry_move\r\n"
            "    goto done\r\n"
            ")\r\n"
            "start \"\" /D \"" + target_dir + "\" \"%DST%\"\r\n"
            ":done\r\n"
            "del \"%~f0\" >nul 2>&1\r\n"
        )
        with open(updater_bat, "w", encoding="utf-8", newline="") as f:
            f.write(bat_script)

        CREATE_NO_WINDOW = 0x08000000
        CREATE_NEW_PROCESS_GROUP = 0x00000200
        subprocess.Popen(
            ["cmd.exe", "/c", updater_bat],
            cwd=EXE_DIR,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
        )
        try:
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass
        os._exit(0)

    def _on_press(self, event):
        self.drag_start_x = event.x
        self.drag_start_y = event.y
        self.is_dragging = True
        self.has_dragged = False
        if self.is_sleeping:
            self.wake_up()
        if self.is_getting_sleepy:
            self.is_getting_sleepy = False
            if self.bubble_window and self.bubble_window.winfo_exists():
                try: self.bubble_window.destroy()
                except Exception: pass
                self.bubble_window = None
        if self.is_doing_balloon:
            self.is_doing_balloon = False
            self.hop_offset = 0.0
            self._update_sprite_image()
        if self.is_dancing:
            self.is_dancing = False
            self.hop_offset = 0.0
            self._update_sprite_image()
        if self.is_rolling_dice:
            self.is_rolling_dice = False
            self.hop_offset = 0.0
            self._update_sprite_image()
        if self.is_watering_flower:
            self.is_watering_flower = False
        if self.is_blowing_bubbles:
            self.is_blowing_bubbles = False
            self.hop_offset = 0.0
            self._update_sprite_image()
        if self.is_doing_calabaza_boo:
            self.is_doing_calabaza_boo = False
            self.hop_offset = 0.0
            if not getattr(self, "was_wearing_calabaza", True):
                eq = getattr(self, "equipped_cosmetics", {})
                eq["calabaza"] = False
                eq["pijama"] = getattr(self, "prev_pijama_before_boo", False)
            self._update_sprite_image()
        if self.is_drinking_coffee:
            self.is_drinking_coffee = False
            self.hop_offset = 0.0
            if not getattr(self, 'was_wearing_pijama', True):
                eq = getattr(self, 'equipped_cosmetics', {})
                eq["pijama"] = False
            self._update_sprite_image()

    def _on_motion(self, event):
        if self.is_dragging:
            dx = event.x - self.drag_start_x
            dy = event.y - self.drag_start_y
            if abs(dx) > 3 or abs(dy) > 3:
                self.has_dragged = True
                self.pos_x += dx
                self.pos_y += dy
                self._clamp_to_screen()
                self._update_window_pos()
                if self.dialog_window and self.dialog_window.winfo_exists():
                    self._reposition_dialog()

    def _on_release(self, event):
        self.is_dragging = False
        if not self.has_dragged:
            self.toggle_dialog()
        elif getattr(self, "low_grav_active", False):
            # En baja gravedad, al soltar a Martes cae flotando despacito como en la Luna
            max_y = float(self.screen_h - self.win_h - 55)
            if self.pos_y < max_y - 12:
                self.low_grav_fall_vy = 0.25
                self.low_grav_fall_target_y = min(max_y, self.pos_y + 180.0)
            else:
                self.do_hop(height=-9.0)

    def _on_double_click(self, event):
        if self.is_sleeping:
            self.wake_up()
        else:
            self.start_backflip()

    def _clamp_to_screen(self):
        max_x = self.screen_w - self.win_w
        max_y = self.screen_h - self.win_h - 45
        self.pos_x = max(10, min(self.pos_x, max_x - 10))
        self.pos_y = max(10, min(self.pos_y, max_y - 10))

    def _update_window_pos(self):
        if not self.is_dragging and not self.is_sleeping and not self.is_doing_backflip and not self.is_doing_balloon and not self.is_dancing and not self.is_retro_dancing and not self.is_coffee_overdrive and not self.is_rolling_dice and not self.is_watering_flower:
            if getattr(self, "low_grav_active", False):
                bob_offset = int(math.sin(self.bob_phase * 0.55) * 6)
            else:
                bob_offset = int(math.sin(self.bob_phase) * 3)
        else:
            bob_offset = 0
        # Temblor energético durante sobredosis de café (COFFEEOVER)
        jitter_x = 0
        jitter_y = 0
        if getattr(self, "is_coffee_overdrive", False) or time.time() < getattr(self, "coffee_hyper_until", 0.0):
            jitter_x = random.randint(-3, 3)
            jitter_y = random.randint(-2, 2)
        cur_x = int(self.pos_x + jitter_x)
        cur_y = int(self.pos_y + bob_offset + self.hop_offset + jitter_y)
        self.root.geometry(f"{self.win_w}x{self.win_h}+{cur_x}+{cur_y}")
        if getattr(self, "bug_window", None) and self.bug_window.winfo_exists():
            self._reposition_bug_game()
        if self.bubble_window and self.bubble_window.winfo_exists():
            self._reposition_bubble()

    def _update_sprite_image(self):
        active_sprite = "center"

        bp_win = getattr(self, "bopit_window", None)
        in_bopit = bool(bp_win and bp_win.winfo_exists())
        if in_bopit:
            active_sprite = getattr(self, "bopit_sprite", "bopit_jump")
        elif getattr(self, "is_coffee_overdrive", False):
            active_sprite = getattr(self, "coffee_over_sprite", "pijama_coffee_0")
        elif getattr(self, "is_retro_dancing", False):
            active_sprite = getattr(self, "retro_dance_sprite", "dance_0")
        elif self.is_doing_balloon:
            active_sprite = self.balloon_sprite
        elif self.is_drinking_coffee:
            active_sprite = self.coffee_sprite
        elif self.is_doing_calabaza_boo:
            active_sprite = self.calabaza_sprite
        elif self.is_dancing:
            active_sprite = self.dance_sprite
        elif self.is_rolling_dice:
            active_sprite = self.dice_sprite
        elif self.is_watering_flower:
            active_sprite = self.flower_sprite
        elif self.is_blowing_bubbles:
            active_sprite = self.bubble_sprite
        elif self.is_doing_backflip:
            active_sprite = self.backflip_sprite
        elif self.alert_duration > 0:
            active_sprite = "alert"
        elif self.is_sleeping:
            active_sprite = "sleep"
        elif self.is_thinking:
            if self.thinking_timer <= 15:
                active_sprite = "thinking_1"
            else:
                active_sprite = "thinking_2"
        elif self.is_blinking:
            active_sprite = f"blink_{self.current_dir}"
            if active_sprite not in self.frames[self.current_palette]:
                active_sprite = "blink_center"
        else:
            active_sprite = self.current_dir

        # Aplicar disfraz equipado (pijama o calabaza) en reposo / siesta
        eq = getattr(self, 'equipped_cosmetics', None)
        if eq is None:
            eq = self._load_economy_data().get("equipped", {})
            self.equipped_cosmetics = eq

        costume = None
        if eq.get("calabaza"):
            costume = "calabaza"
        elif eq.get("pijama"):
            costume = "pijama"

        if time.time() < getattr(self, "_ram_stare_until", 0):
            active_sprite = getattr(self, "_ram_stare_dir", "right")

        if costume and not in_bopit and not getattr(self, "is_coffee_overdrive", False) and not getattr(self, "is_retro_dancing", False):
            if self.is_sleeping:
                csleep = f"{costume}_sleep"
                if csleep in self.frames[self.current_palette]:
                    active_sprite = csleep
            elif self.is_blinking:
                csleep = f"{costume}_sleep"
                if csleep in self.frames[self.current_palette]:
                    active_sprite = csleep
            elif active_sprite == "thinking_1":
                active_sprite = f"{costume}_left" if f"{costume}_left" in self.frames[self.current_palette] else f"{costume}_center"
            elif active_sprite == "thinking_2":
                active_sprite = f"{costume}_right" if f"{costume}_right" in self.frames[self.current_palette] else f"{costume}_center"
            elif active_sprite in ["center", "up", "down", "left", "right"]:
                cdir = f"{costume}_{active_sprite}"
                if cdir in self.frames[self.current_palette]:
                    active_sprite = cdir

        if getattr(self, "tiny_mode_active", False):
            img = self._get_tiny_sprite_image(self.current_palette, active_sprite)
        else:
            img = self.frames[self.current_palette].get(active_sprite)
            if not img:
                img = self.frames[self.current_palette].get("center")
        if img:
            self.canvas.itemconfig(self.sprite_item, image=img)
        self._update_movement_indicator()

    def _update_zzz(self):
        theme = PALETTE_THEMES[self.current_palette]
        if self.tick_count % 35 == 0:
            tx = (self.win_w // 2) + random.randint(10, 25)
            ty = (self.win_h // 2) - 10
            char = random.choice(["z", "Z", "·"])
            item = self.canvas.create_text(
                tx, ty,
                text=char,
                font=("Consolas", 10, "bold"),
                fill=theme["accent"]
            )
            self.zzz_items.append({"id": item, "life": 40, "vx": random.uniform(0.3, 0.7), "vy": -0.8})

        remaining = []
        for z in self.zzz_items:
            self.canvas.move(z["id"], z["vx"], z["vy"])
            z["life"] -= 1
            if z["life"] > 0:
                remaining.append(z)
            else:
                self.canvas.delete(z["id"])
        self.zzz_items = remaining

    def _clear_zzz(self):
        for z in self.zzz_items:
            self.canvas.delete(z["id"])
        self.zzz_items.clear()

    def _in_minigame(self):
        sw = getattr(self, "simon_window", None)
        bw = getattr(self, "bug_window", None)
        bp = getattr(self, "bopit_window", None)
        wl = getattr(self, "weld_window", None)
        sl = getattr(self, "solar_window", None)
        aw = getattr(self, "antenna_window", None)
        cw = getattr(self, "core_window", None)
        return bool((sw and sw.winfo_exists()) or (bw and bw.winfo_exists()) or (bp and bp.winfo_exists()) or (wl and wl.winfo_exists()) or (sl and sl.winfo_exists()) or (aw and aw.winfo_exists()) or (cw and cw.winfo_exists()))

    def _update_loop(self):
        self.tick_count += 1
        self.bob_phase += 0.10

        if DEV_DEBUG and os.name == 'nt':
            try:
                f12_now = bool(ctypes.windll.user32.GetAsyncKeyState(0x7B) & 0x8000)
                if f12_now and not getattr(self, "_f12_prev", False):
                    self.open_dev_debug_menu()
                self._f12_prev = f12_now
            except Exception:
                pass

        # Necesidades de Mascota Virtual (decaimiento suave cada ~3.5s)
        if self.settings.get("pet_needs_enabled", True) and self.tick_count % 100 == 0 and not self._in_minigame():
            e_delta = 0.65 if self.is_sleeping else -0.12
            pn = self._adjust_pet_needs(hunger=-0.18, energy=e_delta, happiness=-0.14, save=(self.tick_count % 500 == 0))
            now_n = time.time()
            if not self.is_sleeping and now_n - getattr(self, "_last_need_alert", 0.0) >= 180.0:
                if pn["hunger"] < 20.0:
                    self._last_need_alert = now_n
                    self.show_speech_bubble("🍔 ¡Tengo hambre! Dame un snack en ❤️ Estado o Mart-Mart.", duration_ms=3600)
                elif pn["energy"] < 20.0:
                    self._last_need_alert = now_n
                    self.show_speech_bubble("⚡ ¡Batería baja! Necesito una siesta o Batería de Plasma.", duration_ms=3600)
                elif pn["happiness"] < 20.0:
                    self._last_need_alert = now_n
                    self.show_speech_bubble("🥺 ¡Quiero mimos o jugar un minijuego!", duration_ms=3600)

        if getattr(self, "is_coffee_overdrive", False):
            self._update_coffee_overdrive()
            self.root.after(33, self._update_loop)
            return

        if getattr(self, "is_retro_dancing", False):
            self._update_retro_dance()
            self.root.after(33, self._update_loop)
            return

        # Bajón de cafeína tras el modo hiperactivo de COFFEEOVER
        if getattr(self, "_coffee_crash_pending", False) and time.time() >= getattr(self, "coffee_hyper_until", 0.0):
            self._coffee_crash_pending = False
            self.coffee_hyper_until = 0.0
            if not self.is_sleeping and not self.is_dragging and not self._in_minigame():
                self.is_sleeping = True
                self.vx = 0.0
                self.vy = 0.0
                self.show_speech_bubble("🥱 Ufff... me dio el bajón del café... Zzz", duration_ms=2600)
                self._update_sprite_image()
                self._update_window_pos()

        if self.is_doing_balloon:
            self._update_balloon()
            self.root.after(33, self._update_loop)
            return

        if self.is_dancing:
            self._update_dance()
            self.root.after(33, self._update_loop)
            return

        if self.is_rolling_dice:
            self._update_dice_roll()
            self.root.after(33, self._update_loop)
            return

        if self.is_watering_flower:
            self._update_flower()
        if self.is_blowing_bubbles:
            self._update_bubbles()
            self.root.after(33, self._update_loop)
            return

        if self.is_drinking_coffee:
            self._update_pijama_coffee()
            self.root.after(33, self._update_loop)
            return

        if self.is_doing_calabaza_boo:
            self._update_calabaza_boo()
            self.root.after(33, self._update_loop)
            return

        if self.is_doing_backflip:
            self._update_backflip()
            self.root.after(33, self._update_loop)
            return

        if self.alert_duration > 0:
            self.alert_duration -= 1
            if self.alert_duration == 0:
                self._update_sprite_image()

        if self.hop_vel != 0.0 or self.hop_offset < 0.0:
            self.hop_offset += self.hop_vel
            self.hop_vel += 0.32 if getattr(self, "low_grav_active", False) else 1.4
            if self.hop_offset >= 0.0:
                self.hop_offset = 0.0
                self.hop_vel = 0.0

        # Caída flotante lunar al soltar a Martes en modo LOWGRAV
        if getattr(self, "low_grav_active", False) and not self.is_dragging and getattr(self, "low_grav_fall_target_y", None) is not None:
            self.low_grav_fall_vy = min(3.2, self.low_grav_fall_vy + 0.16)
            self.pos_y += self.low_grav_fall_vy
            self.pos_x += math.sin(self.tick_count * 0.18) * 0.75
            if self.pos_y >= self.low_grav_fall_target_y:
                self.pos_y = self.low_grav_fall_target_y
                self.low_grav_fall_vy = 0.0
                self.low_grav_fall_target_y = None
                self.do_hop(height=-5.5)
            self._clamp_to_screen()

        mx, my = get_mouse_pos()
        center_x = self.pos_x + (self.win_w / 2.0)
        center_y = self.pos_y + (self.win_h / 2.0)
        dx = mx - center_x
        dy = my - center_y
        dist = math.hypot(dx, dy)

        if abs(mx - self.last_mouse_pos[0]) > 4 or abs(my - self.last_mouse_pos[1]) > 4:
            self.last_activity_time = time.time()
            self.last_mouse_pos = (mx, my)
            if self.is_getting_sleepy:
                self.is_getting_sleepy = False
                if self.bubble_window and self.bubble_window.winfo_exists():
                    try: self.bubble_window.destroy()
                    except Exception: pass
                    self.bubble_window = None
            if self.is_sleeping and dist <= self.proximity_radius:
                self.wake_up()

        if not self.is_sleeping and not self.is_thinking and not self.is_getting_sleepy:
            if time.time() - self.last_activity_time > self.inactivity_sleep_delay:
                self.start_sleepy_transition()

        if self.is_sleeping:
            self._update_zzz()
            self._update_sprite_image()
            self._update_window_pos()
            self.root.after(33, self._update_loop)
            return
        else:
            if self.zzz_items:
                self._clear_zzz()

        if self.is_thinking:
            self.thinking_timer += 1
            self.vx = 0
            self.vy = 0
            self._update_sprite_image()
            self._update_window_pos()
            self.root.after(33, self._update_loop)
            return

        # Animación autónoma de intermedio respetando configuración de trucos y frecuencia
        if not self.is_sleeping and not self.is_thinking and not self.is_dragging and not self.is_doing_balloon and not self.is_dancing and not self.is_rolling_dice and not self.is_watering_flower and not self.is_blowing_bubbles and not self.is_drinking_coffee and not self.is_doing_calabaza_boo and not self.is_getting_sleepy:
            if not self._in_minigame() and (not self.dialog_window or not self.dialog_window.winfo_exists()) and dist > self.proximity_radius:
                if getattr(self, 'settings', {}).get("idle_anims_enabled", True):
                    self.idle_flavor_countdown -= 1
                    if self.idle_flavor_countdown <= 0:
                        tricks_cfg = self.settings.get("enabled_tricks", {})
                        available = [k for k, v in tricks_cfg.items() if v]
                        if not available:
                            available = ["balloon", "bubbles", "dance", "backflip"]

                        # Si la pijama está equipada y el café habilitado, incluir en selección
                        eq_cos = getattr(self, 'equipped_cosmetics', {})
                        eq_pij = eq_cos.get("pijama", False)
                        eq_cal = eq_cos.get("calabaza", False)
                        if eq_pij and tricks_cfg.get("coffee", True) and "coffee" not in available:
                            available.append("coffee")
                        if eq_cal and tricks_cfg.get("calabaza_boo", True) and "calabaza_boo" not in available:
                            available.append("calabaza_boo")

                        chosen = self.next_idle_flavor if self.next_idle_flavor in available else random.choice(available)
                        if chosen == "balloon":
                            self.start_balloon()
                            self.next_idle_flavor = "bubbles"
                        elif chosen == "bubbles":
                            self.start_bubbles()
                            self.next_idle_flavor = "dance"
                        elif chosen == "dance":
                            self.start_dance()
                            self.next_idle_flavor = "coffee" if eq_pij else "backflip"
                        elif chosen == "coffee":
                            self.start_pijama_coffee()
                            self.next_idle_flavor = "backflip"
                        elif chosen == "calabaza_boo":
                            self.start_calabaza_boo()
                            self.next_idle_flavor = "backflip"
                        else:
                            self.start_backflip()
                            self.next_idle_flavor = "balloon"

                        freq = self.settings.get("idle_frequency", "normal")
                        if freq == "alta":
                            self.idle_flavor_countdown = random.randint(350, 650)
                        elif freq == "baja":
                            self.idle_flavor_countdown = random.randint(1800, 3200)
                        else:
                            self.idle_flavor_countdown = random.randint(700, 1400)
                        self.root.after(33, self._update_loop)
                        return

        # Parpadeo natural
        if not self.is_blinking:
            self.blink_countdown -= 1
            if self.blink_countdown <= 0:
                self.is_blinking = True
                self.blink_duration = random.randint(4, 7)
                self.blink_countdown = random.randint(80, 180)
                self._update_sprite_image()
        else:
            self.blink_duration -= 1
            if self.blink_duration <= 0:
                self.is_blinking = False
                self._update_sprite_image()

        if not self.is_dragging:
            if self._in_minigame():
                self.vx = 0
                self.vy = 0
                self.last_interaction_time = time.time()
                if self.current_dir != "center":
                    self.current_dir = "center"
                    self._update_sprite_image()
            elif self.walk_target is not None:
                wt = self.walk_target
                if wt["type"] == "window":
                    rect = self._get_window_rect(wt["hwnd"])
                    if not rect:
                        self.walk_target = None
                    else:
                        l, t, r, b = rect
                        wt["x"] = max(10, min(l + self.perch_offset_x, self.screen_w - self.win_w - 10))
                        wt["y"] = max(5, t - 124)
                if self.walk_target is not None:
                    dx_t = wt["x"] - self.pos_x
                    dy_t = wt["y"] - self.pos_y
                    d_t = math.hypot(dx_t, dy_t)
                    if d_t <= 6.0:
                        self.pos_x = wt["x"]
                        self.pos_y = wt["y"]
                        self.vx = 0
                        self.vy = 0
                        self.perched_target = wt
                        self.walk_target = None
                        self.current_dir = "center"
                        self.do_hop(height=-5.0)
                        self._update_sprite_image()
                    else:
                        step_spd = max(3.2, self.speed * 1.8)
                        self.vx = (dx_t / d_t) * step_spd
                        self.vy = (dy_t / d_t) * step_spd
                        self.pos_x += self.vx
                        self.pos_y += self.vy
                        nd = ("right" if self.vx > 0 else "left") if abs(self.vx) >= abs(self.vy) else ("down" if self.vy > 0 else "up")
                        if nd != self.current_dir:
                            self.current_dir = nd
                            self._update_sprite_image()
            elif self.perched_target is not None:
                pt = self.perched_target
                if pt["type"] == "window":
                    rect = self._get_window_rect(pt["hwnd"])
                    if not rect:
                        self.perched_target = None
                        self.do_hop(height=-5.0)
                        self.show_speech_bubble("¡Cerraron la ventana donde estaba! 🪟", duration_ms=2500)
                    else:
                        l, t, r, b = rect
                        # Walk gently along top edge or stay perched if wander is off
                        if self.is_wandering and self.idle_pause_timer <= 0:
                            if self.wander_timer <= 0:
                                if random.random() < 0.45:
                                    self.idle_pause_timer = random.randint(50, 110)
                                    self.vx = 0
                                else:
                                    self.vx = random.choice([-1, 1]) * max(1.0, self.speed * 0.7)
                                    self.wander_timer = random.randint(40, 100)
                            else:
                                self.wander_timer -= 1
                                self.perch_offset_x += self.vx
                                max_off = max(12, (r - l) - self.win_w - 12)
                                if self.perch_offset_x < 12:
                                    self.perch_offset_x = 12
                                    self.vx = abs(self.vx)
                                elif self.perch_offset_x > max_off:
                                    self.perch_offset_x = max_off
                                    self.vx = -abs(self.vx)
                                nd = "right" if self.vx > 0 else "left"
                                if nd != self.current_dir:
                                    self.current_dir = nd
                                    self._update_sprite_image()
                        else:
                            if self.idle_pause_timer > 0:
                                self.idle_pause_timer -= 1
                            if self.current_dir != "center":
                                self.current_dir = "center"
                                self._update_sprite_image()
                        self.pos_x = max(10, min(l + self.perch_offset_x, self.screen_w - self.win_w - 10))
                        self.pos_y = max(5, t - 124)
                else:
                    # Perched on taskbar
                    l, t, r, b = self._get_taskbar_rect()
                    self.pos_y = max(10, t - 124)
                    if self.is_wandering and self.idle_pause_timer <= 0:
                        if self.wander_timer <= 0:
                            if random.random() < 0.45:
                                self.idle_pause_timer = random.randint(50, 110)
                                self.vx = 0
                            else:
                                self.vx = random.choice([-1, 1]) * max(1.0, self.speed * 0.8)
                                self.wander_timer = random.randint(50, 120)
                        else:
                            self.wander_timer -= 1
                            self.pos_x += self.vx
                            if self.pos_x < 15:
                                self.pos_x = 15
                                self.vx = abs(self.vx)
                            elif self.pos_x > self.screen_w - self.win_w - 15:
                                self.pos_x = self.screen_w - self.win_w - 15
                                self.vx = -abs(self.vx)
                            nd = "right" if self.vx > 0 else "left"
                            if nd != self.current_dir:
                                self.current_dir = nd
                                self._update_sprite_image()
                    else:
                        if self.idle_pause_timer > 0:
                            self.idle_pause_timer -= 1
                        if self.current_dir != "center":
                            self.current_dir = "center"
                            self._update_sprite_image()
            elif dist <= self.proximity_radius and mx >= 0 and my >= 0:
                self.vx = 0
                self.vy = 0
                new_dir = "center"
                if abs(dx) < 28 and abs(dy) < 28:
                    new_dir = "center"
                elif abs(dx) > abs(dy):
                    new_dir = "right" if dx > 0 else "left"
                else:
                    new_dir = "down" if dy > 0 else "up"

                if new_dir != self.current_dir:
                    self.current_dir = new_dir
                    self._update_sprite_image()
            elif self.is_wandering:
                self._update_wandering()

            self._update_window_pos()

        self.root.after(33, self._update_loop)

    def _update_wandering(self):
        hyper_coffee = time.time() < getattr(self, "coffee_hyper_until", 0.0)
        if hyper_coffee:
            self.idle_pause_timer = 0
        if self.idle_pause_timer > 0:
            self.idle_pause_timer -= 1
            self.vx = 0
            self.vy = 0
            if self.current_dir != "center":
                self.current_dir = "center"
                self._update_sprite_image()
            return

        self.wander_timer -= 1
        if self.wander_timer <= 0:
            if (not hyper_coffee) and random.random() < 0.35:
                self.idle_pause_timer = random.randint(60, 120)
                self.current_dir = "center"
                self._update_sprite_image()
                return
            else:
                angle = random.uniform(0, 2 * math.pi)
                spd = self.speed * random.uniform(0.7, 1.2) * (2.0 if hyper_coffee else 1.0)
                self.vx = math.cos(angle) * spd
                self.vy = math.sin(angle) * spd
                self.wander_timer = random.randint(24, 52) if hyper_coffee else random.randint(90, 200)

        self.pos_x += self.vx
        self.pos_y += self.vy

        max_x = self.screen_w - self.win_w - 10
        max_y = self.screen_h - self.win_h - 45

        if self.pos_x <= 15:
            self.pos_x = 15
            self.vx = abs(self.vx)
        elif self.pos_x >= max_x:
            self.pos_x = max_x
            self.vx = -abs(self.vx)

        if self.pos_y <= 20:
            self.pos_y = 20
            self.vy = abs(self.vy)
        elif self.pos_y >= max_y:
            self.pos_y = max_y
            self.vy = -abs(self.vy)

        new_dir = "center"
        if abs(self.vx) > 0.3 or abs(self.vy) > 0.3:
            if abs(self.vx) >= abs(self.vy):
                new_dir = "right" if self.vx > 0 else "left"
            else:
                new_dir = "down" if self.vy > 0 else "up"

        if new_dir != self.current_dir:
            self.current_dir = new_dir
            self._update_sprite_image()

        if self.dialog_window and self.dialog_window.winfo_exists():
            self._reposition_dialog()

    def toggle_dialog(self):
        if self.dialog_window and self.dialog_window.winfo_exists():
            self.dialog_window.destroy()
            self.dialog_window = None
        else:
            self.open_dialog()

    def open_dialog(self, initial_text=None):
        if self.dialog_window and self.dialog_window.winfo_exists():
            self.dialog_window.destroy()

        if self.is_sleeping:
            self.wake_up()

        theme = PALETTE_THEMES[self.current_palette]

        self.dialog_window = tk.Toplevel(self.root)
        self.dialog_window.title("Martes Chat")
        self.dialog_window.attributes("-topmost", True)
        self.dialog_window.overrideredirect(True)
        self.dialog_window.config(bg=theme["border"])

        ico_path = os.path.join(ASSETS_DIR, "martes.ico")
        if os.path.exists(ico_path):
            try:
                self.dialog_window.iconbitmap(ico_path)
            except Exception:
                pass

        inner = tk.Frame(self.dialog_window, bg=theme["bg"], bd=0)
        inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        top_bar = tk.Frame(inner, bg=theme["bg"])
        top_bar.pack(fill=tk.X, padx=8, pady=(6, 2))

        title_lbl = tk.Label(
            top_bar,
            text="◈ MARTES 🪐",
            font=("Consolas", 10, "bold"),
            fg=theme["accent"],
            bg=theme["bg"]
        )
        title_lbl.pack(side=tk.LEFT)

        flip_btn = tk.Label(
            top_bar,
            text="[🤸 Flip]",
            font=("Consolas", 8, "bold"),
            fg=theme["accent"],
            bg=theme["bg"],
            cursor="hand2"
        )
        flip_btn.pack(side=tk.LEFT, padx=(10, 0))
        flip_btn.bind("<Button-1>", lambda e: self.start_backflip())

        close_btn = tk.Label(
            top_bar,
            text="✕",
            font=("Consolas", 10, "bold"),
            fg=theme["accent"],
            bg=theme["bg"],
            cursor="hand2"
        )
        close_btn.pack(side=tk.RIGHT)
        close_btn.bind("<Button-1>", lambda e: self.dialog_window.destroy())

        self.response_lbl = tk.Label(
            inner,
            text=initial_text if initial_text else "¿En qué te ayudo?",
            font=("Consolas", 9),
            fg=theme["text"],
            bg=theme["bg"],
            wraplength=260,
            justify=tk.LEFT
        )
        self.response_lbl.pack(fill=tk.BOTH, padx=8, pady=(4, 6))

        input_frame = tk.Frame(inner, bg=theme["input_bg"], bd=1, relief=tk.SOLID)
        input_frame.pack(fill=tk.X, padx=8, pady=(0, 8))

        self.entry = tk.Entry(
            input_frame,
            font=("Consolas", 9),
            fg=theme["text"],
            bg=theme["input_bg"],
            insertbackground=theme["accent"],
            bd=0
        )
        self.entry.pack(fill=tk.X, padx=6, pady=4)
        self.entry.focus_set()
        self.entry.bind("<Return>", self._send_question)
        self.entry.bind("<Escape>", lambda e: self.dialog_window.destroy())

        self._reposition_dialog()
        self.entry.focus_force()

    def _reposition_dialog(self):
        if not self.dialog_window or not self.dialog_window.winfo_exists():
            return
        
        self.dialog_window.update_idletasks()
        dw = self.dialog_window.winfo_width()
        dh = self.dialog_window.winfo_height()
        if dw <= 1:
            dw = 280
            dh = 120

        target_x = int(self.pos_x + (self.win_w / 2) - (dw / 2))
        target_y = int(self.pos_y - dh - 10)

        if target_y < 10:
            target_y = int(self.pos_y + self.win_h + 10)

        target_x = max(10, min(target_x, self.screen_w - dw - 10))
        self.dialog_window.geometry(f"+{target_x}+{target_y}")

    def _send_question(self, event=None):
        if self.is_thinking or self.is_doing_backflip or self.is_doing_balloon or self.is_dancing or self.is_rolling_dice or self.is_watering_flower or self.is_blowing_bubbles:
            return
        
        question = self.entry.get().strip()
        if not question:
            return

        self.is_thinking = True
        self.thinking_timer = 0
        self.vx = 0
        self.vy = 0
        self.entry.delete(0, tk.END)
        self.response_lbl.config(text="Pensando...")
        self._update_sprite_image()
        self._reposition_dialog()

        threading.Thread(target=self._query_ai, args=(question,), daemon=True).start()

    def _speak_ai(self, reply):
        self.is_thinking = False
        self.current_dir = "center"
        self.do_hop(height=-10.0)
        self._update_sprite_image()
        if self.dialog_window and self.dialog_window.winfo_exists():
            self.response_lbl.config(text=reply if reply else "¿En qué te ayudo?")
            self._reposition_dialog()
        else:
            self.show_speech_bubble(reply, duration_ms=4000)

    def _query_ai(self, question):
        q_lower = question.lower()
        is_dice = any(k in q_lower for k in [
            "dado", "dados", "tira un dado", "tirar un dado", "tira el dado", "tirar el dado",
            "lanza un dado", "lanzar un dado", "lanza el dado", "lanzar el dado", "tírame un dado",
            "tirame un dado", "lanzame un dado", "lánzame un dado", "tira dado", "lanza dado",
            "tirar dado", "lanzar dado", "rueda el dado", "rodar el dado", "rodar dado", "rueda un dado",
            "juega a los dados", "jugar dados", "juego de dados", "número del 1 al 6", "numero del 1 al 6",
            "dame un numero del 1 al 6", "dame un número del 1 al 6", "un numero del 1 al 6", "un número del 1 al 6",
            "dice", "roll dice", "roll a dice", "roll the dice"
        ])
        is_flower = any(k in q_lower for k in [
            "flor", "flores", "planta", "plantar", "plantita", "regar", "riega", "regar planta",
            "regar la flor", "echa agua", "echar agua", "echarle agua", "semilla", "semillita",
            "jardin", "jardín", "florecer", "planta una flor", "plantar una flor", "riega la flor",
            "flower", "flowers", "plant", "water plant"
        ])
        is_coffee = any(k in q_lower for k in [
            "cafe", "café", "cafecito", "tomar cafe", "tomar café", "toma cafe", "toma café",
            "un café", "un cafe", "taza de cafe", "taza de café", "coffee", "sirve cafe", "sirvete cafe"
        ])
        is_simon = any(k in q_lower for k in [
            "simon", "simón", "simon dice", "simón dice", "memoria marciana", "minijuego", "luces"
        ])
        if is_simon:
            self.root.after(0, self.open_simon_minigame)
            ans = "¡A entrenar la memoria! 🧠✨ Recuerda las 5 luces en Simón Dice para ganar un Fragmento de Código 🧩."
            self.root.after(0, lambda: self._speak_ai(ans))
            return

        is_boo = any(k in q_lower for k in [
            "boo", "buu", "susto", "asusta", "asustar", "asustame", "asústame", "calabaza", "halloween"
        ])
        is_wardrobe = any(k in q_lower for k in [
            "armario", "vestidor", "ropa", "disfraz", "disfraces", "cambiar ropa", "cambiarse", "vestir"
        ])
        is_bugs = any(k in q_lower for k in [
            "bug", "bugs", "aplasta el bug", "depurar", "depurador", "código", "codigo"
        ])
        if any(k in q_lower for k in ["chip de memoria", "ver memoria", "abrir memoria"]):
            self.root.after(0, self.open_memory_chip)
            self.root.after(0, lambda: self._speak_ai("¡Abriendo mi Chip de Memoria IA! 🧠💾"))
            return

        # Guardar nombre: "me llamo X" / "mi nombre es X"
        m_name = re.search(r'(?:me llamo|mi nombre es)\s+([a-zA-ZáéíóúÁÉÍÓÚñÑ0-9_ ]{2,25})', question, re.IGNORECASE)
        if m_name:
            new_name = m_name.group(1).strip(" .!?,")
            d_mem = self._load_memory()
            d_mem["user_name"] = new_name
            self._save_memory(d_mem)
            self.root.after(0, lambda n=new_name: self._speak_ai(f"¡Mucho gusto, **{n}**! 🧠✨ Guardado en mi Chip de Memoria."))
            return

        # Guardar recuerdo: "recuerda que X" / "acuerdate que X" / "no olvides que X"
        m_rem = re.search(r'(?:recuerda que|acu[eé]rdate que|no olvides que|guarda que)\s+(.+)', question, re.IGNORECASE)
        if m_rem:
            fact = m_rem.group(1).strip()
            if fact:
                d_mem = self._load_memory()
                facts = d_mem.setdefault("facts", [])
                if fact not in facts:
                    facts.append(fact)
                    self._save_memory(d_mem)
                self.root.after(0, lambda f_t=fact: self._speak_ai(f"¡Anotado en mi Chip! 🧠💾 Recordaré que: *{f_t}*"))
                return

        # Consultar memoria
        if any(k in q_lower for k in ["que recuerdas", "qué recuerdas", "que sabes de mi", "qué sabes de mí", "mis recuerdos"]):
            d_mem = self._load_memory()
            un = d_mem.get("user_name", "")
            fs = d_mem.get("facts", [])
            parts = []
            if un: parts.append(f"Te llamas **{un}**")
            if fs: parts.append("Recuerdo: " + " | ".join(fs[-4:]))
            msg = ("🧠 " + ". ".join(parts)) if parts else "Mi Chip de Memoria está vacío todavía. ¡Dime *'me llamo...'* o *'recuerda que...'*!"
            self.root.after(0, lambda m=msg: self._speak_ai(m))
            return

        # Olvidar recuerdo
        m_forg = re.search(r'(?:olvida|borra de tu memoria)\s+(.+)', question, re.IGNORECASE)
        if m_forg:
            target_f = m_forg.group(1).strip().lower()
            d_mem = self._load_memory()
            old_len = len(d_mem.get("facts", []))
            d_mem["facts"] = [x for x in d_mem.get("facts", []) if target_f not in x.lower()]
            if len(d_mem["facts"]) < old_len:
                self._save_memory(d_mem)
                self.root.after(0, lambda: self._speak_ai("¡Listo! Borré ese dato de mi Chip de Memoria 🧹🧠"))
            else:
                self.root.after(0, lambda: self._speak_ai("No encontré ese recuerdo exacto en mi chip (puedes verlo en 🧠 Chip de Memoria IA)."))
            return

        if any(k in q_lower for k in ["barra de tareas", "ve a la barra", "baja a la barra", "ir a la barra"]):
            self.root.after(0, self.walk_to_taskbar)
            self.root.after(0, lambda: self._speak_ai("¡Allá voy! Camino directo a la barra de tareas ⬇️🐾"))
            return

        if any(k in q_lower for k in ["elegir ventana", "ver ventanas", "lista de ventanas"]):
            self.root.after(0, self.open_window_picker)
            self.root.after(0, lambda: self._speak_ai("¡Elige a qué ventana quieres que me suba! 🪟✨"))
            return

        if any(k in q_lower for k in ["baja al escritorio", "paseo libre", "suéltate", "sueltate"]):
            self.root.after(0, self.clear_perch)
            self.root.after(0, lambda: self._speak_ai("¡Listo! De vuelta a pasear por el escritorio 🌍"))
            return

        for prefix in ("ve a ", "ir a ", "sube a ", "súbete a ", "subete a "):
            if prefix in q_lower:
                target_q = q_lower.split(prefix, 1)[1].strip()
                if target_q:
                    wins = self._get_open_windows()
                    match = next(((h, t) for h, t, _ in wins if target_q in t.lower()), None)
                    if match:
                        h, t = match
                        self.root.after(0, lambda hw=h, tt=t: self.walk_to_window(hw, tt))
                        self.root.after(0, lambda tt=t: self._speak_ai(f"¡Entendido! Voy directo a «{tt}» 🪟🐾"))
                        return

        if any(k in q_lower for k in ["satelite", "satélite", "construir satelite", "proyecto satelite"]):
            self.root.after(0, self.open_satellite_workshop)
            self.root.after(0, lambda: self._speak_ai("¡Manos a la obra! 🛰️🚀 Abriendo el taller del Proyecto Satélite."))
            return

        if any(k in q_lower for k in ["bop it", "bop-it", "bopit", "mart-it", "mart it"]):
            self.root.after(0, self.open_bopit_minigame)
            self.root.after(0, lambda: self._speak_ai("¡A poner a prueba esos reflejos! 🕹️⚡ Abriendo ¡Bop-It! Marciano."))
            return

        if is_bugs:
            self.root.after(0, self.open_bug_squash_minigame)
            ans = "¡Alerta de bugs en mi código! 👾💻 Ayúdame a aplastarlos (¡la pantalla se mueve conmigo!)."
            self.root.after(0, lambda: self._speak_ai(ans))
            return

        if is_wardrobe:
            self.root.after(0, self.open_wardrobe)
            ans = "¡Hora de elegir estilo! 👕🎃 Abriendo tu Armario de Martes."
            self.root.after(0, lambda: self._speak_ai(ans))
            return

        if is_boo:
            self.root.after(0, self.start_calabaza_boo)
            ans = "¡Prepárate para el susto marciano más espeluznante! 🎃👻"
            self.root.after(0, lambda: self._speak_ai(ans))
            return

        if is_coffee:
            self.root.after(0, self.start_pijama_coffee)
            ans = "¡Por supuesto! ☕✨ Nada como una deliciosa taza de café humeante en pijama para calentar circuitos."
            self.root.after(0, lambda: self._speak_ai(ans))
            return

        is_dance = any(k in q_lower for k in [
            "baila", "baile", "dance", "a bailar", "bailar", "danzar", "danza", "mueve el esqueleto", "fiesta", "musica", "música", "ritmo"
        ])
        is_balloon = any(k in q_lower for k in [
            "globo", "balloon", "infla", "flota", "volar en globo", "saca un globo", "revienta", "pop"
        ])
        is_flip_double = any(k in q_lower for k in [
            "doble backflip", "doble flip", "mortal doble", "doble voltereta", "combo", "720", 
            "doble salto", "dos mortales", "dos vueltas", "dos saltos", "salto doble"
        ])
        is_flip = is_flip_double or any(k in q_lower for k in ["backflip", "mortal", "voltereta", "maroma", "acrobacia", "salto mortal", "flip", "gira", "salta"])
        is_palette_marte = any(k in q_lower for k in ["paleta marte", "color ambar", "ambar", "terracota", "naranja", "rojo marte"])
        is_palette_verde = any(k in q_lower for k in ["paleta verde", "game boy", "retro", "color verde"])
        is_palette_cyber = any(k in q_lower for k in ["paleta cyber", "cyberpunk", "color oro", "amarillo", "dorado"])
        is_palette_hielo = any(k in q_lower for k in ["paleta hielo", "hielo", "ice", "azul", "glaciar", "celeste", "frio", "frío"])
        is_sleep_cmd = any(k in q_lower for k in ["duermete", "duérmete", "a dormir", "siesta", "descansa", "sleep"])
        is_wander_cmd = any(k in q_lower for k in ["pasea", "camina", "camina un rato", "quieto", "detente", "no te muevas"])

        action_callback = None
        reply = None

        if is_dice:
            res = random.randint(1, 6)
            reply = "¡A rodar los dados espaciales! 🎲✨ ¡Que la suerte marciana te acompañe!"
            action_callback = lambda: self.start_dice_roll(res)
        elif is_flower:
            reply = "¡Hora de cuidar nuestro jardín espacial! 🌱💧 ¡Mira cómo crece la flor!"
            action_callback = self.start_flower
        elif is_dance:
            reply = "¡Que empiece la música! 🎶💃 ¡Mira este ritmo marciano!"
            action_callback = self.start_dance
        elif is_balloon:
            reply = "¡Mira mi globo marciano! 🎈✨ ¡A ver cuánto aguanta antes de hacer POP!"
            action_callback = self.start_balloon
        elif is_flip_double:
            if self.double_flip_style == 1:
                reply = "¡Afírmate que viene el combo! 🤸💨 ¡Doble Backflip encadenado x2!"
            else:
                reply = "¡Toma impulso que nos vamos al cielo! 🚀🌀 ¡Mega Salto 720° en el aire!"
            action_callback = lambda: self.start_backflip(force_double=True)
        elif is_flip:
            will_double = (self.backflip_counter + 1) >= self.backflip_threshold
            if will_double:
                if self.double_flip_style == 1:
                    reply = "¡Sentí un golpe de energía extra! 🤸✨ ¡Combo Doble Backflip x2!"
                else:
                    reply = "¡Sentí un golpe de energía extra! 🌀✨ ¡Mega Salto 720° en el aire!"
            else:
                reply = "¡Afírmate que ahí va! 🤸💨 ¡Mira este mortal hacia atrás!"
            action_callback = self.start_backflip
        elif is_palette_marte:
            reply = "¡Cambiando a paleta Marte Ámbar (Terracota)! 🪐"
            action_callback = lambda: self.set_palette("marte")
        elif is_palette_verde:
            reply = "¡Activando paleta Verde Clásico (Retro Game Boy)! 🟩"
            action_callback = lambda: self.set_palette("verde")
        elif is_palette_cyber:
            reply = "¡Cambiando a paleta Cyberpunk (Oro & Oliva)! ✨"
            action_callback = lambda: self.set_palette("cyber")
        elif is_palette_hielo:
            reply = "¡Cambiando a paleta Hielo Glaciar (Ice Blue)! ❄️ Brrr... ¡un soplo de aire polar!"
            action_callback = lambda: self.set_palette("hielo")
        elif is_sleep_cmd:
            reply = "Zzz... me voy a echar una pequeña siesta marciana... (v v)"
            action_callback = self.fall_asleep
        elif is_wander_cmd:
            self.toggle_wander()
            estado = "paseando libremente" if self.is_wandering else "en modo quieto"
            reply = f"¡Entendido! Ahora estoy {estado} en tu escritorio. 🐾"
        else:
            d_mem = self._load_memory()
            mem_ctx = ""
            if d_mem.get("user_name"):
                mem_ctx += f" El usuario se llama {d_mem['user_name']}."
            if d_mem.get("facts"):
                mem_ctx += " Recuerdos guardados: " + "; ".join(d_mem["facts"][-5:]) + "."
            prompt = (
                "Instrucción estricta: Eres mart-es en modo mini compañero de escritorio. "
                f"Responde de forma muy concisa, ingeniosa y directa (máximo 2 a 3 frases cortas).{mem_ctx} "
                f"Pregunta del usuario: {question}"
            )
            payload = {
                "model": MODEL_NAME,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False
            }

            # Nivel 1: Verificar si Ollama local está activo con ping ultrarrápido (0.8s)
            is_local_ollama = False
            try:
                with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=0.8) as r:
                    if r.status == 200: is_local_ollama = True
            except Exception:
                is_local_ollama = False

            if is_local_ollama:
                try:
                    req = urllib.request.Request(
                        OLLAMA_API_URL,
                        data=json.dumps(payload).encode("utf-8"),
                        headers={"Content-Type": "application/json"}
                    )
                    with urllib.request.urlopen(req, timeout=30) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                        reply = data.get("message", {}).get("content", "").strip()
                except Exception:
                    pass

            # Nivel 2: Intentar Cerebro Online remoto (si no hay Ollama local)
            if not reply:
                burl = self.get_online_brain_url()
                if burl:
                    endpoint = burl if burl.endswith("/api/chat") else burl.rstrip("/") + "/api/chat"
                    try:
                        req = urllib.request.Request(
                            endpoint,
                            data=json.dumps(payload).encode("utf-8"),
                            headers={"Content-Type": "application/json"}
                        )
                        with urllib.request.urlopen(req, timeout=18) as resp:
                            data = json.loads(resp.read().decode("utf-8"))
                            reply = data.get("message", {}).get("content", "").strip()
                    except Exception:
                        pass

            # Nivel 3: Motor autónomo offline enriquecido + Chip de Memoria IA
            if not reply:
                reply = self._offline_smart_reply(question, q_lower)

        def update_ui():
            self.is_thinking = False
            self.current_dir = "center"
            self.do_hop(height=-12.0)
            self._update_sprite_image()
            if self.dialog_window and self.dialog_window.winfo_exists():
                self.response_lbl.config(text=reply if reply else "¿En qué te ayudo?")
                self._reposition_dialog()
            if action_callback:
                self.root.after(350, action_callback)
            brain_act = getattr(self, "_pending_brain_action", None)
            if brain_act:
                self._pending_brain_action = None
                self.root.after(260, lambda a=brain_act: self._execute_brain_action(a))

        self.root.after(0, update_ui)

    def run(self):
        self.root.mainloop()

if __name__ == "__main__":
    app = MiniMartesPet()
    app.run()
