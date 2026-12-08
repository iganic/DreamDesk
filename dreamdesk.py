# -*- coding: utf-8 -*-
"""
DreamDesk 0.1 — генератор обоев для рабочего стола Windows.
Создаёт обои по запросу через нейросеть (Runware), ставит их на рабочий стол,
хранит галерею и умеет менять обои по расписанию (карусель).
"""
import ctypes
import json
import os
import random
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import requests

import i18n
from i18n import t
from PIL import Image, ImageDraw, ImageFilter, ImageOps
from PySide6.QtCore import QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import (QAction, QColor, QFont, QIcon, QLinearGradient,
                           QPainter, QPixmap)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox,
                               QColorDialog, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QMenu, QMessageBox, QProgressBar, QPushButton,
                               QScrollArea,
                               QSlider, QSpinBox, QSystemTrayIcon, QTabWidget,
                               QTextEdit, QVBoxLayout, QWidget)

APP_NAME = "DreamDesk"
APP_VERSION = "1.0"

DATA_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / APP_NAME
GALLERY_DIR = DATA_DIR / "gallery"
CONFIG_FILE = DATA_DIR / "config.json"
GALLERY_FILE = DATA_DIR / "gallery.json"

RUNWARE_URL = "https://api.runware.ai/v1"
CLAUDE_URL = "https://api.anthropic.com/v1/messages"

# Стили: название на экране -> что добавляем к запросу для нейросети
STYLES = {
    "Без стиля": "",
    "3D": "3D render, volumetric lighting, depth of field, glossy materials, "
          "octane render, ultra detailed, cinematic",
    "Космос": "deep space, nebulae, galaxies, stars, cosmic colors, epic scale",
    "Природа": "breathtaking nature landscape, golden hour light, "
               "photorealistic, high detail",
    "Эзотерика": "mystical atmosphere, sacred geometry, ethereal glow, "
                 "magical symbols, spiritual, dreamlike",
    "Фэнтези": "fantasy art, epic landscape, magical world, rich colors",
    "Минимализм": "minimalist, clean composition, soft gradients, "
                  "lots of negative space, calm",
}
WALLPAPER_SUFFIX = "desktop wallpaper, wide composition, no text, no watermark, no letters"

# Встроенный список моделей. Цены Runware через API не отдаёт, поэтому
# здесь известные цены, а реальную цену программа запоминает после генерации.
MODEL_CATALOG = [
    {"air": "runware:100@1", "name": "FLUX schnell — быстро и дёшево", "price": ""},
    {"air": "runware:101@1", "name": "FLUX dev — хорошее качество", "price": ""},
    {"air": "google:nano-banana@2.1", "name": "Nano Banana 2.1 (Google) — понимает сложные сюжеты",
     "price": "$0.034 (1K) · $0.050 (2K)"},
    {"air": "xai:grok-imagine@image", "name": "Grok Imagine (xAI) — дёшево, хорошо понимает запросы",
     "price": "≈ $0.02"},
    {"air": "google:4@2", "name": "Nano Banana Pro (Google)", "price": ""},
    {"air": "google:2@1", "name": "Imagen 4 (Google)", "price": ""},
]

UNITS = {"часов": 1, "дней": 24, "недель": 24 * 7}
SOURCES = {
    "gallery": "Из галереи (без интернета)",
    "favorites": "Только избранные",
    "generate": "Создавать новые по теме",
    "mixed": "Новые по теме, без интернета — из галереи",
}

DEFAULT_CONFIG = {
    "runware_key": "",
    "claude_key": "",
    "elevenlabs_key": "",
    "stt_mode": "local",
    "whisper_size": "small",
    "mic_name": "",
    "frame_enabled": False,
    "frame_color": "#6fa8dc",
    "frame_width": 140,
    "frame_left": 8,
    "frame_right": 8,
    "frame_top": 12,
    "frame_bottom": 12,
    "frame_opacity": 45,
    "frame_blur": True,
    "frame_line": True,
    "speech_lang": "",
    "runware_model": "runware:101@1",
    "config_version": 2,
    "my_models": [],
    "model_costs": {},
    "model_sizes": {},
    "spent_total": 0.0,
    "claude_model": "claude-haiku-5-5",
    "auto_set": True,
    "autostart": False,
    "carousel_enabled": False,
    "interval_value": 1,
    "interval_unit": "недель",
    "source": "gallery",
    "theme": "",
    "theme_style": "Без стиля",
    "order": "random",
    "last_change": None,
    "seq_index": 0,
    "tray_hint_shown": False,
    "confirm_above": 0.05,
    "month_limit": 3.0,
    "spent_months": {},
    "debug_log": False,
    "welcome_done": False,
    "comfy_url": "http://127.0.0.1:8188",
    "comfy_workflow": "",
    "comfy_steps": 0,
    "ui_lang": "",
}

IS_WINDOWS = sys.platform == "win32"


# ---------------------------------------------------------------- хранилище
def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


SECRET_KEYS = ("runware_key", "claude_key", "elevenlabs_key")


def _keyring():
    """Защищённое хранилище Windows (Диспетчер учётных данных). None — если недоступно."""
    try:
        import keyring
        backend = keyring.get_keyring()
        if "fail" in type(backend).__module__.lower() or "null" in type(backend).__name__.lower():
            return None
        return keyring
    except Exception:
        return None


class Store:
    def __init__(self):
        GALLERY_DIR.mkdir(parents=True, exist_ok=True)
        self.config = dict(DEFAULT_CONFIG)
        saved = load_json(CONFIG_FILE, {})
        self.config.update(saved)
        if saved and "debug_log" not in saved:
            self.config["debug_log"] = True     # у тех, кто тестировал раньше, журнал оставляем
            self.config["welcome_done"] = True
        self.keyring = _keyring()
        self._saved_secrets = {}
        if self.keyring:
            for k in SECRET_KEYS:
                try:
                    value = self.keyring.get_password(APP_NAME, k)
                except Exception:
                    value = None
                if value:
                    self.config[k] = value
                    self._saved_secrets[k] = value
            # старые ключи из файла переедут в хранилище при первом сохранении
            if any(saved.get(k) for k in SECRET_KEYS):
                self.save_config()
        if saved and saved.get("config_version", 1) < 2:
            self.config["runware_model"] = "runware:101@1"  # лучше качество по умолчанию
            self.config["config_version"] = 2
        self.gallery = load_json(GALLERY_FILE, [])
        # убираем записи, у которых пропал файл
        self.gallery = [g for g in self.gallery if (GALLERY_DIR / g["file"]).exists()]

    def save_config(self):
        data = dict(self.config)
        if self.keyring:
            for k in SECRET_KEYS:
                value = data.get(k, "")
                try:
                    if value != self._saved_secrets.get(k, ""):
                        if value:
                            self.keyring.set_password(APP_NAME, k, value)
                        else:
                            try:
                                self.keyring.delete_password(APP_NAME, k)
                            except Exception:
                                pass
                        self._saved_secrets[k] = value
                    data[k] = ""      # в файл настроек ключи больше не пишем
                except Exception:
                    pass              # хранилище не сработало — ключ останется в файле
        save_json(CONFIG_FILE, data)

    def save_gallery(self):
        save_json(GALLERY_FILE, self.gallery)

    def add_image(self, item):
        self.gallery.insert(0, item)
        self.save_gallery()

    def remove_image(self, item):
        for name in (item["file"], item.get("thumb", "")):
            if name:
                try:
                    (GALLERY_DIR / name).unlink()
                except Exception:
                    pass
        self.gallery = [g for g in self.gallery if g["file"] != item["file"]]
        self.save_gallery()


# ---------------------------------------------------------------- Windows
def set_wallpaper(path):
    """Ставит картинку на рабочий стол Windows."""
    if not IS_WINDOWS:
        print("[тест] обои были бы установлены:", path)
        return True
    import winreg
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop",
                             0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, "WallpaperStyle", 0, winreg.REG_SZ, "10")  # «Заполнение»
        winreg.SetValueEx(key, "TileWallpaper", 0, winreg.REG_SZ, "0")
        winreg.CloseKey(key)
    except Exception:
        pass
    SPI_SETDESKWALLPAPER = 20
    flags = 0x01 | 0x02  # сохранить в профиле и оповестить систему
    return bool(ctypes.windll.user32.SystemParametersInfoW(
        SPI_SETDESKWALLPAPER, 0, str(path), flags))


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def set_autostart(enabled):
    if not IS_WINDOWS:
        return
    import winreg
    if getattr(sys, "frozen", False):
        command = f'"{sys.executable}" --tray'
    else:
        pyw = Path(sys.executable).with_name("pythonw.exe")
        exe = pyw if pyw.exists() else Path(sys.executable)
        command = f'"{exe}" "{Path(__file__).resolve()}" --tray'
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE)
    try:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
    finally:
        winreg.CloseKey(key)


def screen_size():
    screen = QApplication.primaryScreen()
    ratio = screen.devicePixelRatio()
    size = screen.size()
    w, h = int(size.width() * ratio), int(size.height() * ratio)
    return max(w, 640), max(h, 480)


def generation_size(sw, sh, area=1_150_000):
    """Размер для нейросети: около 1 мегапикселя (на нём FLUX рисует лучше всего),
    пропорции экрана, кратно 64. Потом картинка подгоняется под экран."""
    def r64(v):
        return max(256, min(2048, int(round(v / 64.0)) * 64))
    ratio = sw / sh
    h = (area / ratio) ** 0.5
    return r64(h * ratio), r64(h)


IMAGE_FILTER = "Картинки (*.jpg *.jpeg *.png *.bmp *.webp *.gif *.tif *.tiff)"
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".gif", ".tif", ".tiff", ""}


def current_wallpaper_path():
    """Путь к картинке, которая сейчас стоит на рабочем столе Windows."""
    if not IS_WINDOWS:
        return None
    buf = ctypes.create_unicode_buffer(1024)
    SPI_GETDESKWALLPAPER = 0x0073
    ctypes.windll.user32.SystemParametersInfoW(SPI_GETDESKWALLPAPER, 1024, buf, 0)
    candidates = [buf.value,
                  os.path.join(os.environ.get("APPDATA", ""),
                               r"Microsoft\Windows\Themes\TranscodedWallpaper")]
    for c in candidates:
        if c and os.path.isfile(c):
            return Path(c)
    return None


def import_image(src, screen):
    """Копирует свою картинку в галерею, подгоняя под размер экрана."""
    src = Path(src)
    sw, sh = screen
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    name = f"own_{stamp}_{uuid.uuid4().hex[:6]}"
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        fitted = ImageOps.fit(im, (sw, sh), Image.LANCZOS)
        fitted.save(GALLERY_DIR / f"{name}.jpg", quality=95)
        thumb = fitted.copy()
        thumb.thumbnail((360, 360))
        thumb.save(GALLERY_DIR / f"{name}_thumb.jpg", quality=85)
    title = src.stem if src.name != "TranscodedWallpaper" else "Мои прежние обои"
    return {
        "file": f"{name}.jpg",
        "thumb": f"{name}_thumb.jpg",
        "prompt": title,
        "style": "Своя картинка",
        "source": "own",
        "created": datetime.now().isoformat(timespec="seconds"),
        "favorite": False,
    }


# ---------------------------------------------------------------- нейросети
def has_cyrillic(text):
    return any("а" <= ch.lower() <= "я" or ch.lower() in "ёіїєґ" for ch in text)


def improve_prompt(text, cfg):
    """Переводит запрос на английский и делает его подробнее (через Claude).
    Если ключа нет или ошибка — возвращает текст как есть."""
    key = cfg.get("claude_key", "").strip()
    if not key:
        return text
    instruction = (
        "You write prompts for an image generation model that makes desktop wallpapers. "
        "Turn the user's request (it may be in Russian or Ukrainian) into one vivid English "
        "prompt. Keep every detail the user asked for. If the request is short, expand it to "
        "30-60 words: subject, setting, lighting, colors, mood. "
        "Reply with the prompt only, no quotes, no explanations.\n\nRequest: " + text)
    try:
        r = requests.post(
            CLAUDE_URL,
            headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": cfg.get("claude_model") or "claude-haiku-5-5",
                  "max_tokens": 300,
                  "messages": [{"role": "user", "content": instruction}]},
            timeout=40)
        r.raise_for_status()
        out = "".join(b.get("text", "") for b in r.json().get("content", []))
        return out.strip() or text
    except Exception:
        return text


def size_options(model, w, h):
    """Разные модели принимают разные размеры. Пробуем по очереди."""
    landscape = w >= h
    def o(a, b):
        return {"width": a, "height": b} if landscape else {"width": b, "height": a}
    opts = [{"width": w, "height": h}, o(1344, 768), o(1408, 768), {"resolution": "2K"},
            o(1024, 576), {"width": 1024, "height": 1024}]
    if model.startswith("google:"):
        opts = [o(1408, 768), {"resolution": "2K"}] + opts
    unique = []
    for x in opts:
        if x not in unique:
            unique.append(x)
    return unique


PHOTO_MODEL = "google:nano-banana@2.1"   # модель по умолчанию для работы с фото
MAX_REFS = 6

VISION_BOARD_TEMPLATE = (
    "Доска желаний в виде обоев для рабочего стола. В центре — я, человек с фото: "
    "сохрани моё лицо и внешность точь-в-точь, я улыбаюсь и выгляжу уверенно. "
    "Вокруг меня красивым коллажем мои мечты: "
    "[впишите свои мечты через запятую — например: белый катамаран в океане, "
    "дом у моря, путешествие вокруг света]. "
    "Тёплый вдохновляющий свет, гармоничная композиция, без надписей.")


def understands_any_language(model):
    """Модели, которые понимают русский/украинский и умеют работать с фото-образцами."""
    return (model or "").startswith(("google:", "xai:"))


def upload_reference(path, key):
    """Загружает фото в хранилище Runware и возвращает ссылку на него."""
    import base64
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((2048, 2048))
        buf = __import__("io").BytesIO()
        im.save(buf, "JPEG", quality=92)
    data_uri = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    items = runware_request([{"taskType": "mediaStorage", "taskUUID": str(uuid.uuid4()),
                              "operation": "upload", "media": data_uri}], key, timeout=120)
    if not items:
        raise RuntimeError("Не удалось загрузить фото.")
    return items[0].get("mediaURL") or items[0].get("mediaUUID")


SIZE_WORDS = ("width", "height", "dimension", "resolution", "size", "aspect")


def runware_request(tasks, key, timeout=180):
    try:
        r = requests.post(RUNWARE_URL, json=tasks,
                          headers={"Authorization": f"Bearer {key}"}, timeout=timeout)
    except requests.RequestException:
        raise RuntimeError("Нет связи с сервером. Проверьте интернет.")
    try:
        data = r.json()
    except ValueError:
        raise RuntimeError(f"Сервер ответил странно (код {r.status_code}).")
    if data.get("errors"):
        msg = data["errors"][0].get("message", "неизвестная ошибка")
        raise RuntimeError(f"Runware: {msg}")
    return data.get("data") or []


# ---------------------------------------------------------------- ComfyUI (локально)
COMFY_PREFIX = "comfy:"
NEGATIVE = "text, watermark, letters, logo, signature, blurry, low quality, deformed"


def is_comfy(model):
    return (model or "").startswith(COMFY_PREFIX)


def comfy_url(cfg):
    return (cfg.get("comfy_url") or "http://127.0.0.1:8188").rstrip("/")


def comfy_checkpoints(cfg):
    """Список моделей (checkpoint), которые лежат в ComfyUI."""
    try:
        r = requests.get(f"{comfy_url(cfg)}/object_info/CheckpointLoaderSimple", timeout=8)
        r.raise_for_status()
    except requests.RequestException:
        raise RuntimeError("ComfyUI не отвечает. Запущен ли он и верный ли адрес?")
    info = r.json().get("CheckpointLoaderSimple", {})
    names = info.get("input", {}).get("required", {}).get("ckpt_name", [[]])[0]
    return list(names) if isinstance(names, list) else []


def comfy_size(ckpt, sw, sh):
    """Размер под тип модели: SD 1.5 рисует маленькие картинки, SDXL/FLUX — около 1 Мп."""
    low = ckpt.lower()
    area = 1_150_000 if any(x in low for x in ("xl", "flux", "sd3", "pony", "illustrious")) else 420_000
    return generation_size(sw, sh, area)


def comfy_workflow(prompt, ckpt, width, height, cfg):
    seed = random.randint(1, 2**31 - 1)
    custom = (cfg.get("comfy_workflow") or "").strip()
    if custom and os.path.isfile(custom):
        text = open(custom, encoding="utf-8").read()
        safe = json.dumps(prompt)[1:-1]  # экранируем кавычки для вставки в JSON
        for k, v in (("%PROMPT%", safe), ("%NEGATIVE%", NEGATIVE), ("%WIDTH%", str(width)),
                     ("%HEIGHT%", str(height)), ("%SEED%", str(seed)), ("%CHECKPOINT%", ckpt)):
            text = text.replace(k, v)
        return json.loads(text)
    low = ckpt.lower()
    if "flux" in low:
        steps, cfg_scale, sampler, scheduler = (4 if "schnell" in low else 20), 1.0, "euler", "simple"
    elif "lcm" in low:
        steps, cfg_scale, sampler, scheduler = 6, 1.5, "lcm", "sgm_uniform"
    elif "turbo" in low or "lightning" in low:
        steps, cfg_scale, sampler, scheduler = 6, 2.0, "euler_ancestral", "normal"
    else:
        steps, cfg_scale, sampler, scheduler = 28, 6.5, "dpmpp_2m", "karras"
    if int(cfg.get("comfy_steps") or 0) > 0:
        steps = int(cfg["comfy_steps"])
    return {
        "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["4", 1]}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"text": NEGATIVE, "clip": ["4", 1]}},
        "5": {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
        "3": {"class_type": "KSampler", "inputs": {
            "seed": seed, "steps": steps, "cfg": cfg_scale, "sampler_name": sampler,
            "scheduler": scheduler, "denoise": 1.0, "model": ["4", 0],
            "positive": ["6", 0], "negative": ["7", 0], "latent_image": ["5", 0]}},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": "DreamDesk", "images": ["8", 0]}},
    }


def comfy_generate(prompt, ckpt, width, height, cfg, progress=None, timeout=900):
    import time
    base = comfy_url(cfg)
    workflow = comfy_workflow(prompt, ckpt, width, height, cfg)
    try:
        r = requests.post(f"{base}/prompt", json={"prompt": workflow, "client_id": str(uuid.uuid4())}, timeout=20)
    except requests.RequestException:
        raise RuntimeError("ComfyUI не отвечает. Запущен ли он и верный ли адрес?")
    if r.status_code != 200:
        try:
            err = r.json().get("error", {})
            msg = err.get("message") if isinstance(err, dict) else str(err)
        except Exception:
            msg = r.text[:200]
        raise RuntimeError(f"ComfyUI: {msg}")
    prompt_id = r.json().get("prompt_id")
    started = time.time()
    while time.time() - started < timeout:
        time.sleep(1.5)
        if progress:
            progress(f"Рисует компьютер (ComfyUI)… {int(time.time() - started)} сек")
        try:
            h = requests.get(f"{base}/history/{prompt_id}", timeout=10).json()
        except requests.RequestException:
            continue
        job = h.get(prompt_id)
        if not job:
            continue
        status = job.get("status", {})
        if status.get("status_str") == "error":
            raise RuntimeError("ComfyUI не смог нарисовать картинку — посмотрите его окно.")
        for node in job.get("outputs", {}).values():
            for img in node.get("images", []):
                v = requests.get(f"{base}/view", params={"filename": img["filename"],
                                                        "subfolder": img.get("subfolder", ""),
                                                        "type": img.get("type", "output")}, timeout=60)
                v.raise_for_status()
                return v.content
    raise RuntimeError("ComfyUI рисует слишком долго — попробуйте модель полегче.")


def generate_image(prompt, width, height, cfg, refs=None, progress=None):
    """Возвращает (картинка, цена, какой размер подошёл)."""
    model = cfg.get("runware_model") or ""
    if is_comfy(model):
        if refs:
            raise RuntimeError("Фото-образцы с ComfyUI пока не работают — выберите облачную модель.")
        return comfy_generate(prompt, model[len(COMFY_PREFIX):], width, height, cfg, progress), 0.0, None
    key = cfg.get("runware_key", "").strip()
    if not key:
        raise RuntimeError("Не указан ключ Runware. Откройте вкладку «Настройки».")
    model = cfg.get("runware_model") or "runware:101@1"
    options = size_options(model, width, height)
    known = cfg.get("model_sizes", {}).get(model)
    if known in options:
        options.remove(known)
        options.insert(0, known)
    last_error = None
    for size in options:
        task = {
            "taskType": "imageInference",
            "taskUUID": str(uuid.uuid4()),
            "positivePrompt": prompt[:2900],
            "model": model,
            "numberResults": 1,
            "outputType": "URL",
            "outputFormat": "JPG",
            "includeCost": True,
        }
        task.update(size)
        if refs:
            task["inputs"] = {"referenceImages": list(refs)}
        try:
            items = runware_request([task], key)
        except RuntimeError as e:
            last_error = e
            if any(word in str(e).lower() for word in SIZE_WORDS):
                continue  # модель не приняла размер — пробуем другой
            raise
        if not items or not items[0].get("imageURL"):
            raise RuntimeError("Нейросеть не вернула картинку. Попробуйте ещё раз.")
        img = requests.get(items[0]["imageURL"], timeout=120)
        img.raise_for_status()
        return img.content, items[0].get("cost"), size
    raise last_error or RuntimeError("Модель не приняла ни один размер.")


MODEL_SOURCES = {"official": "Официальные (Google, xAI, FLUX, OpenAI…)",
                 "community": "Сообщество (тысячи моделей энтузиастов)", "": "Все"}


def search_models(query, key, source="official", offset=0, limit=20):
    """Каталог моделей Runware, которые рисуют картинки по тексту.
    Возвращает (список моделей, всего найдено)."""
    task = {"taskType": "modelSearch", "taskUUID": str(uuid.uuid4()),
            "offset": offset, "limit": limit, "capabilities": ["io:text-to-image"]}
    if query and len(query) >= 2:
        task["search"] = query[:48]
    if source:
        task["source"] = source
    if source == "community":
        task["category"] = "checkpoint"
    try:
        items = runware_request([task], key, timeout=30)
    except RuntimeError as e:
        if "capabilit" not in str(e).lower():
            raise
        task.pop("capabilities")  # если фильтр не принят — ищем без него
        items = runware_request([task], key, timeout=30)
    total = None
    if items and isinstance(items[0], dict) and "results" in items[0]:
        total = items[0].get("totalResults")
        items = items[0]["results"]
    models = [m for m in items if isinstance(m, dict) and m.get("air")]
    return models, (total if isinstance(total, int) else len(models))


# ---------------------------------------------------------------- деньги
def estimate_cost(model, cfg):
    """Примерная цена одной картинки: по факту прошлых генераций или из встроенного списка."""
    import re
    if is_comfy(model):
        return 0.0
    known = cfg.get("model_costs", {}).get(model)
    if isinstance(known, (int, float)):
        return float(known)
    for m in MODEL_CATALOG:
        if m["air"] == model and m.get("price"):
            found = re.findall(r"\$\s*([0-9]*\.?[0-9]+)", m["price"])
            if found:
                return max(float(x) for x in found)
    return None


def month_key():
    return datetime.now().strftime("%Y-%m")


def spent_this_month(cfg):
    return float(cfg.get("spent_months", {}).get(month_key(), 0.0))


def fmt_money(v):
    return f"${v:.2f}" if v >= 0.1 else f"${v:.3f}"


# ---------------------------------------------------------------- рамка под значками
FRAME_COLORS = {"Голубой": "#6fa8dc", "Серый": "#8a8f99", "Тёмный": "#1c1f26",
                "Белый": "#ffffff", "Фиолетовый": "#8e6cff"}


def apply_frame(img, cfg):
    """Полупрозрачная рамка по краям экрана, чтобы значки хорошо читались."""
    img = img.convert("RGB")
    w, h = img.size
    # ширина каждой стороны — в процентах от экрана
    L = int(w * cfg.get("frame_left", 8) / 100)
    R = int(w * cfg.get("frame_right", 8) / 100)
    T = int(h * cfg.get("frame_top", 12) / 100)
    B = int(h * cfg.get("frame_bottom", 12) / 100)
    inner = (L, T, max(L + 10, w - R), max(T + 10, h - B))
    t = max(20, min(x for x in (L, R, T, B) if x > 0) if any((L, R, T, B)) else 20)
    radius = int(min(t * 0.6, 80 * w / 1920))
    band = Image.new("L", (w, h), 255)
    ImageDraw.Draw(band).rounded_rectangle(inner, radius=radius, fill=0)
    result = img
    if cfg.get("frame_blur", True):
        blurred = img.filter(ImageFilter.GaussianBlur(max(6, t // 8)))
        result = Image.composite(blurred, img, band)
    color = cfg.get("frame_color", "#6fa8dc").lstrip("#")
    rgb = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))
    alpha = int(255 * cfg.get("frame_opacity", 45) / 100)
    layer = Image.new("RGBA", (w, h), rgb + (0,))
    layer.putalpha(band.point(lambda v: alpha if v else 0))
    result = Image.alpha_composite(result.convert("RGBA"), layer)
    if cfg.get("frame_line", True):
        line = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(line).rounded_rectangle(inner, radius=radius,
                                               outline=(255, 255, 255, 110), width=max(2, w // 900))
        result = Image.alpha_composite(result, line)
    return result.convert("RGB")


def desktop_icon_rects():
    """Где стоят значки на рабочем столе Windows: список прямоугольников (л, в, п, н)
    в пикселях экрана. Если узнать не удалось — пустой список."""
    if not IS_WINDOWS:
        return []
    from ctypes import wintypes
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    user32.FindWindowW.restype = wintypes.HWND
    user32.FindWindowExW.restype = wintypes.HWND
    user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.SendMessageW.restype = ctypes.c_ssize_t
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.VirtualAllocEx.restype = ctypes.c_void_p
    kernel32.VirtualAllocEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t,
                                        wintypes.DWORD, wintypes.DWORD]
    kernel32.VirtualFreeEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
    kernel32.WriteProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                            ctypes.c_size_t, ctypes.c_void_p]
    kernel32.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                           ctypes.c_size_t, ctypes.c_void_p]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    # список значков живёт в окне SysListView32 внутри Progman или одного из WorkerW
    defview = user32.FindWindowExW(user32.FindWindowW("Progman", None), None, "SHELLDLL_DefView", None)
    if not defview:
        worker = None
        while True:
            worker = user32.FindWindowExW(None, worker, "WorkerW", None)
            if not worker:
                break
            defview = user32.FindWindowExW(worker, None, "SHELLDLL_DefView", None)
            if defview:
                break
    if not defview:
        return []
    listview = user32.FindWindowExW(defview, None, "SysListView32", None)
    if not listview:
        return []
    count = user32.SendMessageW(listview, 0x1004, 0, 0)  # LVM_GETITEMCOUNT
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(listview, ctypes.byref(pid))
    proc = kernel32.OpenProcess(0x0438, False, pid.value)
    if not proc:
        return []
    rects = []
    remote = kernel32.VirtualAllocEx(proc, None, ctypes.sizeof(wintypes.RECT), 0x3000, 0x04)
    try:
        for i in range(min(count, 500)):
            rect = wintypes.RECT(0, 0, 0, 0)  # left = LVIR_BOUNDS
            kernel32.WriteProcessMemory(proc, remote, ctypes.byref(rect), ctypes.sizeof(rect), None)
            if user32.SendMessageW(listview, 0x100E, i, remote):  # LVM_GETITEMRECT
                kernel32.ReadProcessMemory(proc, remote, ctypes.byref(rect), ctypes.sizeof(rect), None)
                if rect.right > rect.left and rect.bottom > rect.top:
                    rects.append((rect.left, rect.top, rect.right, rect.bottom))
    finally:
        kernel32.VirtualFreeEx(proc, remote, 0, 0x8000)
        kernel32.CloseHandle(proc)
    return rects


def fit_frame_to_icons(rects, screen):
    """Подбирает ширину каждой стороны рамки (в %) так, чтобы закрыть все значки."""
    import math
    w, h = screen
    need = {"frame_left": 0, "frame_right": 0, "frame_top": 0, "frame_bottom": 0}
    for l, t, r, b in rects:
        dist = {"frame_left": l, "frame_right": w - r, "frame_top": t, "frame_bottom": h - b}
        side = min(dist, key=dist.get)
        size = {"frame_left": r, "frame_right": w - l, "frame_top": b, "frame_bottom": h - t}[side]
        base = w if side in ("frame_left", "frame_right") else h
        need[side] = max(need[side], math.ceil(size / base * 100) + 1)
    return need


def draw_icon_marks(img, rects, screen):
    """Рисует в предпросмотре места значков — полупрозрачные прямоугольники."""
    if not rects:
        return img
    sw, sh = screen
    kx, ky = img.width / sw, img.height / sh
    over = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    for l, t, r, b in rects:
        box = (l * kx + 2, t * ky + 2, r * kx - 2, b * ky - 2)
        d.rounded_rectangle(box, radius=4, fill=(255, 255, 255, 70), outline=(255, 214, 90, 255), width=2)
    return Image.alpha_composite(img.convert("RGBA"), over).convert("RGB")


# ---------------------------------------------------------------- «отдалить»
ZOOM_LEVELS = {"Немного (75%)": 0.75, "Средне (60%)": 0.60, "Сильно (45%)": 0.45}
OUTPAINT_MODEL = "bfl:flux@outpainting"   # специальная модель Runware: только достраивает края


def r64(v):
    return max(0, int(round(v / 64.0)) * 64)


def outpaint_plan(scale, screen):
    """Размер исходника и сколько пикселей дорисовать с каждой стороны,
    чтобы картинка оказалась в центре и итог был в пропорциях экрана."""
    sw, sh = screen
    for src_w in range(1024, 255, -64):   # модель принимает итог не больше 2048 px
        src_h = r64(src_w * sh / sw) or 64
        side = r64((src_w / scale - src_w) / 2)
        final_w = src_w + 2 * side
        top = r64((final_w * sh / sw - src_h) / 2)
        if final_w <= 2048 and src_h + 2 * top <= 2048:
            break
    return (src_w, src_h), {"left": side, "right": side, "top": top, "bottom": top}


def paste_back(result, original, box_size, box_pos):
    """Возвращает исходную картинку в центр в полном качестве, с мягким краем."""
    small = original.resize(box_size, Image.LANCZOS)
    feather = max(6, int(min(box_size) * 0.03))
    mask = Image.new("L", box_size, 0)
    ImageDraw.Draw(mask).rectangle((feather, feather, box_size[0] - feather, box_size[1] - feather), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(feather / 2))
    out = result.copy()
    out.paste(small, box_pos, mask)
    return out


class OutpaintWorker(QThread):
    done = Signal(dict)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, item, scale, extra, cfg, screen):
        super().__init__()
        self.item, self.scale, self.extra = item, scale, extra
        self.cfg, self.screen = dict(cfg), screen

    def run(self):
        try:
            import io
            sw, sh = self.screen
            with Image.open(GALLERY_DIR / self.item["file"]) as im:
                original = ImageOps.fit(im.convert("RGB"), (sw, sh), Image.LANCZOS)
            (src_w, src_h), ext = outpaint_plan(self.scale, self.screen)
            src = original.resize((src_w, src_h), Image.LANCZOS)
            tmp = DATA_DIR / "outpaint_source.jpg"
            src.save(tmp, quality=95)
            self.progress.emit("Загружаю картинку…")
            url = upload_reference(tmp, self.cfg["runware_key"])
            task = {
                "taskType": "imageInference", "taskUUID": str(uuid.uuid4()),
                "model": OUTPAINT_MODEL,
                "inputs": {"image": url}, "outpaint": ext,
                "settings": {"autoCrop": False},
                "numberResults": 1, "outputType": "URL", "outputFormat": "JPG", "includeCost": True,
            }
            self.progress.emit("Дорисовываю края… (обычно 20–60 секунд)")
            log(f"Отдалить: исходник {src_w}x{src_h}, края {ext}")
            items = runware_request([task], self.cfg["runware_key"])
            if not items or not items[0].get("imageURL"):
                raise RuntimeError("Нейросеть не вернула картинку. Попробуйте ещё раз.")
            img = requests.get(items[0]["imageURL"], timeout=120)
            img.raise_for_status()
            with Image.open(io.BytesIO(img.content)) as im:
                out = im.convert("RGB")
            log(f"Отдалить: нейросеть вернула {out.size[0]}x{out.size[1]}, "
                f"ожидалось {src_w + ext['left'] + ext['right']}x{src_h + ext['top'] + ext['bottom']}")
            try:
                if DEBUG["on"]:
                    out.save(LOG_DIR / "last_outpaint_raw.jpg", quality=90)
            except Exception:
                pass
            full_w = src_w + ext["left"] + ext["right"]
            full_h = src_h + ext["top"] + ext["bottom"]
            if out.size != (full_w, full_h):
                out = out.resize((full_w, full_h), Image.LANCZOS)
            # переводим в размер экрана и возвращаем оригинал в центр в полном качестве
            fitted = ImageOps.fit(out, (sw, sh), Image.LANCZOS)
            # точная геометрия после ImageOps.fit (обрезка по центру)
            scale_fit = max(sw / full_w, sh / full_h)
            crop_x = (full_w * scale_fit - sw) / 2
            crop_y = (full_h * scale_fit - sh) / 2
            box_size = (int(src_w * scale_fit), int(src_h * scale_fit))
            box_pos = (int(ext["left"] * scale_fit - crop_x), int(ext["top"] * scale_fit - crop_y))
            final = paste_back(fitted, original, box_size, box_pos)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            name = f"zoom_{stamp}_{uuid.uuid4().hex[:6]}"
            final.save(GALLERY_DIR / f"{name}.jpg", quality=95)
            thumb = final.copy()
            thumb.thumbnail((360, 360))
            thumb.save(GALLERY_DIR / f"{name}_thumb.jpg", quality=85)
            self.done.emit({
                "file": f"{name}.jpg", "thumb": f"{name}_thumb.jpg",
                "prompt": "Отдалено: " + self.item.get("prompt", "")[:60],
                "style": "Отдалить", "source": "outpaint",
                "model": OUTPAINT_MODEL, "cost": items[0].get("cost"),
                "created": datetime.now().isoformat(timespec="seconds"), "favorite": False,
            })
        except Exception as e:
            log(f"Ошибка «Отдалить»: {e}")
            self.failed.emit(str(e))


class GenerateWorker(QThread):
    done = Signal(dict)
    failed = Signal(str)
    progress = Signal(str)

    upload_cache = {}  # путь к фото -> ссылка в Runware (чтобы не грузить повторно)

    def __init__(self, text, style, cfg, screen, refs=None):
        super().__init__()
        self.text, self.style, self.cfg, self.screen = text, style, dict(cfg), screen
        self.refs = list(refs or [])

    def run(self):
        try:
            prompt = self.text
            ref_urls = []
            for i, path in enumerate(self.refs, 1):
                self.progress.emit(f"Загружаю фото {i} из {len(self.refs)}…")
                cache_key = (str(path), os.path.getmtime(path))
                if cache_key not in self.upload_cache:
                    self.upload_cache[cache_key] = upload_reference(path, self.cfg["runware_key"])
                ref_urls.append(self.upload_cache[cache_key])
            detailed = len(self.text.split()) >= 15
            smart_model = understands_any_language(self.cfg.get("runware_model"))
            if (self.cfg.get("claude_key") and not smart_model and not self.refs
                    and (has_cyrillic(self.text) or not detailed)):
                self.progress.emit("Перевожу и улучшаю запрос…")
                prompt = improve_prompt(self.text, self.cfg)
            parts = [prompt, STYLES.get(self.style, ""), WALLPAPER_SUFFIX]
            full = ", ".join(p for p in parts if p)
            self.final_prompt = prompt
            sw, sh = self.screen
            gw, gh = generation_size(sw, sh)
            self.progress.emit("Рисую обои… (обычно 10–40 секунд)")
            if is_comfy(self.cfg.get("runware_model")):
                gw, gh = comfy_size(self.cfg["runware_model"], sw, sh)
            raw, cost, size_used = generate_image(full, gw, gh, self.cfg, ref_urls, self.progress.emit)

            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            name = f"dream_{stamp}_{uuid.uuid4().hex[:6]}"
            tmp = GALLERY_DIR / f"{name}_raw"
            tmp.write_bytes(raw)
            with Image.open(tmp) as im:
                im = im.convert("RGB")
                fitted = ImageOps.fit(im, (sw, sh), Image.LANCZOS)
                fitted.save(GALLERY_DIR / f"{name}.jpg", quality=95)
                thumb = fitted.copy()
                thumb.thumbnail((360, 360))
                thumb.save(GALLERY_DIR / f"{name}_thumb.jpg", quality=85)
            tmp.unlink(missing_ok=True)
            self.done.emit({
                "file": f"{name}.jpg",
                "thumb": f"{name}_thumb.jpg",
                "prompt": self.text,
                "final_prompt": self.final_prompt,
                "style": self.style,
                "model": self.cfg.get("runware_model"),
                "cost": cost,
                "size_used": size_used,
                "created": datetime.now().isoformat(timespec="seconds"),
                "favorite": False,
            })
        except Exception as e:
            self.failed.emit(str(e))


# ---------------------------------------------------------------- интерфейс
def make_app_icon():
    pm = QPixmap(256, 256)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, 256, 256)
    g.setColorAt(0, QColor("#7c5cff"))
    g.setColorAt(1, QColor("#22d3ee"))
    p.setBrush(g)
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(8, 8, 240, 240, 56, 56)
    p.setPen(QColor("white"))
    f = QFont("Segoe UI", 120, QFont.Bold)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignCenter, "D")
    p.end()
    return QIcon(pm)


# ---------------------------------------------------------------- оформление
C = {
    "bg": "#0e1016", "side": "#12141c", "card": "#171a24", "raised": "#1f2330",
    "border": "#252a39", "border2": "#313748", "text": "#e7e9f0", "muted": "#8a90a6",
    "accent": "#7c5cff", "accent2": "#9a80ff", "accent_dim": "#272049", "ok": "#2fbf71",
    "danger": "#e5484d",
}

STYLE_SHEET = f"""
* {{ font-family: 'Segoe UI Variable Text', 'Segoe UI', sans-serif; font-size: 10pt; }}
QMainWindow, QDialog, QStackedWidget, QScrollArea {{ background: {C["bg"]}; }}
QWidget#page {{ background: {C["bg"]}; }}
QWidget {{ color: {C["text"]}; }}
QWidget#sidebar {{ background: {C["side"]}; border-right: 1px solid {C["border"]}; }}
QLabel {{ background: transparent; }}
QLabel#logo {{ font-size: 14pt; font-weight: 700; color: white; }}
QLabel#title {{ font-size: 17pt; font-weight: 600; color: white; padding-bottom: 2px; }}
QLabel#hint {{ color: {C["muted"]}; font-size: 9pt; }}
QLabel#section {{ color: {C["muted"]}; font-size: 8pt; font-weight: 600; }}
QLabel#card {{ background: {C["card"]}; border: 1px solid {C["border"]}; border-radius: 12px; padding: 14px; }}
QLabel#preview {{ background: {C["card"]}; border: 1px solid {C["border"]}; border-radius: 14px; color: #4f5570; }}
QWidget#spend {{ background: {C["card"]}; border: 1px solid {C["border"]}; border-radius: 12px; }}
QPushButton#nav {{ background: transparent; border: none; border-radius: 8px; padding: 9px 12px;
    text-align: left; color: {C["muted"]}; font-size: 10.5pt; }}
QPushButton#nav:hover {{ background: {C["raised"]}; color: {C["text"]}; }}
QPushButton#nav:checked {{ background: {C["accent_dim"]}; color: white; font-weight: 600; }}
QTextEdit, QLineEdit, QSpinBox, QComboBox {{ background: {C["card"]}; border: 1px solid {C["border2"]};
    border-radius: 8px; padding: 7px 10px; color: {C["text"]};
    selection-background-color: {C["accent"]}; }}
QTextEdit:focus, QLineEdit:focus, QComboBox:focus {{ border: 1px solid {C["accent"]}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{ background: {C["raised"]}; border: 1px solid {C["border2"]};
    selection-background-color: {C["accent_dim"]}; outline: none; padding: 4px; }}
QPushButton {{ background: {C["raised"]}; border: 1px solid {C["border2"]}; border-radius: 8px;
    padding: 7px 14px; color: {C["text"]}; }}
QPushButton:hover {{ background: #283044; border-color: #3d4560; }}
QPushButton:pressed {{ background: #1b2030; }}
QPushButton:disabled {{ color: #5b6178; }}
QPushButton:checked {{ background: {C["accent_dim"]}; border-color: {C["accent"]}; color: white; }}
QPushButton#primary {{ background: {C["accent"]}; color: white; font-size: 11pt; font-weight: 600;
    padding: 11px; border: none; border-radius: 10px; }}
QPushButton#primary:hover {{ background: {C["accent2"]}; }}
QPushButton#primary:disabled {{ background: #3a3360; color: #c9c2f0; }}
QPushButton#mic {{ border-radius: 12px; }}
QPushButton#micRec {{ background: {C["danger"]}; border: none; border-radius: 12px; }}
QPushButton#ok {{ background: {C["ok"]}; border: none; color: white; }}
QListWidget {{ background: {C["card"]}; border: 1px solid {C["border"]}; border-radius: 12px;
    padding: 6px; outline: none; }}
QListWidget::item {{ border-radius: 8px; padding: 4px; }}
QListWidget::item:hover {{ background: {C["raised"]}; }}
QListWidget::item:selected {{ background: {C["accent_dim"]}; color: white; }}
QCheckBox {{ spacing: 9px; background: transparent; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 1.5px solid #4a5170; border-radius: 5px;
    background: {C["card"]}; }}
QCheckBox::indicator:hover {{ border-color: {C["accent"]}; }}
QListWidget::indicator {{ width: 18px; height: 18px; border: 1.5px solid #4a5170; border-radius: 5px;
    background: {C["bg"]}; }}
QListWidget::indicator:checked {{ background: {C["accent"]}; border-color: {C["accent"]}; image: url(%CHECK%); }}
QCheckBox::indicator:checked {{ background: {C["accent"]}; border-color: {C["accent"]};
    image: url(%CHECK%); }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}
QLabel#formlabel {{ color: #b9bdcc; }}
QSlider {{ background: transparent; }}
QSlider::groove:horizontal {{ height: 4px; background: {C["border2"]}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {C["accent"]}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: white; width: 14px; height: 14px; margin: -6px 0; border-radius: 7px; }}
QProgressBar {{ background: {C["raised"]}; border: none; border-radius: 3px; }}
QProgressBar::chunk {{ background: {C["accent"]}; border-radius: 3px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {C["border2"]}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #465070; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    height: 0; width: 0; background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {C["border2"]}; border-radius: 4px; min-width: 30px; }}
QMenu {{ background: {C["raised"]}; border: 1px solid {C["border2"]}; border-radius: 8px; padding: 6px; }}
QMenu::item {{ padding: 7px 22px 7px 10px; border-radius: 6px; }}
QMenu::item:selected {{ background: {C["accent_dim"]}; }}
QMenu::separator {{ height: 1px; background: {C["border2"]}; margin: 5px 8px; }}
QToolTip {{ background: {C["raised"]}; color: {C["text"]}; border: 1px solid {C["border2"]};
    border-radius: 6px; padding: 5px 8px; font-size: 9pt; }}
QMessageBox {{ background: {C["bg"]}; }}
"""

# эмодзи на кнопках -> аккуратные векторные иконки
EMOJI_ICONS = [
    ("✨", "creation"), ("🖥", "monitor"), ("❤", "heart-outline"), ("💔", "heart-broken"),
    ("📂", "folder-open-outline"), ("➕", "plus"), ("📎", "paperclip"), ("🌟", "star-four-points-outline"),
    ("💾", "content-save-outline"), ("⏭", "skip-next"), ("🔍", "magnify"), ("📚", "book-open-variant"),
    ("🔌", "lan-connect"), ("🎙", "microphone-outline"), ("🎨", "palette-outline"), ("↔", "arrow-left-right"),
    ("🎯", "target"), ("🔄", "refresh"), ("✅", "check"), ("🖼", "image-outline"), ("⚖", "scale-balance"),
    ("🗑", "delete-outline"), ("✏", "pencil-outline"), ("🔲", "image-frame"), ("▶", "play"),
    ("◀", "chevron-left"), ("⏸", "pause"), ("⬇", "download"),
]


def qicon(name, color=None, **kw):
    try:
        import qtawesome as qta
        return qta.icon("mdi6." + name, color=color or C["text"], **kw)
    except Exception:
        return QIcon()


def strip_emoji(text):
    t = text.lstrip()
    for emo, name in EMOJI_ICONS:
        if t.startswith(emo):
            return t[len(emo):].lstrip("️ ").strip(), name
    return text, None


def iconize(widget):
    """Меняет эмодзи в начале подписи кнопок на векторные иконки."""
    for btn in widget.findChildren(QPushButton):
        if btn.objectName() == "nav":
            continue
        text, name = strip_emoji(btn.text())
        if name:
            color = "white" if btn.objectName() == "primary" else C["text"]
            btn.setText(text)
            btn.setIcon(qicon(name, color))
        if btn.text().startswith("Вперёд"):
            btn.setText("Вперёд")
            btn.setLayoutDirection(Qt.RightToLeft)
            btn.setIcon(qicon("chevron-right"))


def iconize_menu(menu):
    for a in menu.actions():
        a.setText(a.text())  # перевод
        text, name = strip_emoji(a.text())
        if name:
            a.setText(text)
            a.setIcon(qicon(name))


def dark_title_bar(widget):
    """Тёмная рамка окна в Windows 10/11."""
    if not IS_WINDOWS:
        return
    try:
        value = ctypes.c_int(1)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(int(widget.winId()), attr,
                                                          ctypes.byref(value), ctypes.sizeof(value)) == 0:
                break
    except Exception:
        pass


def ui_stylesheet():
    """Стиль с картинкой галочки (рисуется из векторной иконки один раз)."""
    path = DATA_DIR / "ui" / "check.png"
    try:
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            qicon("check-bold", "white").pixmap(32, 32).save(str(path))
    except Exception:
        pass
    return STYLE_SHEET.replace("%CHECK%", path.as_posix())


def polish_forms(widget):
    """Единый вид форм: подписи по центру строки, ровные отступы."""
    from PySide6.QtWidgets import QFormLayout as _F
    for form in widget.findChildren(_F):
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        form.setHorizontalSpacing(22)
        form.setFormAlignment(Qt.AlignLeft | Qt.AlignTop)


def section(text):
    lab = QLabel(t(text).upper())
    lab.setObjectName("section")
    lab.setContentsMargins(0, 14, 0, 2)
    return lab


def scrolled(widget):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QScrollArea.NoFrame)
    area.setWidget(widget)
    return area



# ---------------------------------------------------------------- журнал
LOG_DIR = DATA_DIR if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
LOG_FILE = LOG_DIR / "dreamdesk.log"
LAST_VOICE = LOG_DIR / "last_voice.wav"


DEBUG = {"on": False}


def log(msg):
    if not DEBUG["on"]:
        return
    try:
        if LOG_FILE.exists() and LOG_FILE.stat().st_size > 1_000_000:
            LOG_FILE.unlink()
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}\n")
    except Exception:
        pass


# ---------------------------------------------------------------- голос
ELEVEN_STT_URL = "https://api.elevenlabs.io/v1/speech-to-text"
MAX_RECORD_SECONDS = 120


SPEECH_LANGS = {"": "Определять автоматически", "ru": "Русский", "uk": "Українська", "en": "English"}


def list_microphones():
    """Список микрофонов: [(название, номер устройства)]."""
    import sounddevice as sd
    result, seen = [], set()
    default_api = sd.default.hostapi if hasattr(sd.default, "hostapi") else None
    for idx, dev in enumerate(sd.query_devices()):
        if dev.get("max_input_channels", 0) < 1:
            continue
        if default_api is not None and dev.get("hostapi") != default_api:
            continue
        name = dev["name"].strip()
        if name not in seen:
            seen.add(name)
            result.append((name, idx))
    return result


class Recorder:
    """Запись с микрофона (моно)."""

    def __init__(self):
        self.frames = []
        self.stream = None
        self.rate = 16000
        self.level = 0.0       # текущая громкость 0..1
        self.peak = 0.0        # максимальная громкость за запись
        self.device_name = ""

    def start(self, mic_name=""):
        import sounddevice as sd
        import numpy as np
        device = None
        if mic_name:
            for name, idx in list_microphones():
                if name == mic_name:
                    device = idx
                    break
        info = sd.query_devices(device, "input")
        self.device_name = info["name"]
        self.rate = int(info.get("default_samplerate") or 16000)
        self.frames = []
        self.level = self.peak = 0.0

        def callback(data, n, t, status):
            self.frames.append(data.copy())
            lvl = float(np.abs(data).max()) / 32768.0
            self.level = lvl
            self.peak = max(self.peak, lvl)

        self.stream = sd.InputStream(device=device, samplerate=self.rate, channels=1,
                                     dtype="int16", callback=callback)
        self.stream.start()
        log(f"Запись: микрофон «{self.device_name}», {self.rate} Гц")

    def stop(self):
        """Останавливает запись и возвращает WAV-файл в байтах."""
        import io
        import wave
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        if not self.frames:
            return b""
        import numpy as np
        audio = np.concatenate(self.frames)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(self.rate)
            w.writeframes(audio.tobytes())
        return buf.getvalue()


def transcribe(wav_bytes, key):
    try:
        r = requests.post(ELEVEN_STT_URL, headers={"xi-api-key": key},
                          data={"model_id": "scribe_v2"},
                          files={"file": ("voice.wav", wav_bytes, "audio/wav")}, timeout=120)
    except requests.RequestException:
        raise RuntimeError("Нет связи с ElevenLabs. Проверьте интернет.")
    if r.status_code != 200:
        try:
            detail = r.json().get("detail")
            msg = detail.get("message") if isinstance(detail, dict) else detail
        except Exception:
            msg = r.text[:200]
        raise RuntimeError(f"ElevenLabs: {msg or r.status_code}")
    return (r.json().get("text") or "").strip()


WHISPER_SIZES = {
    "base": "Быстрая (≈150 МБ) — проще, но иногда ошибается",
    "small": "Точная (≈500 МБ) — рекомендую",
}
MODELS_DIR = DATA_DIR / "models"
_whisper_cache = {}


WHISPER_MB = {"base": 145, "small": 485}


def whisper_downloaded(size):
    return any(MODELS_DIR.glob(f"*faster-whisper-{size}/snapshots/*/model.bin"))


def models_dir_mb():
    total = 0
    if MODELS_DIR.exists():
        for f in MODELS_DIR.rglob("*"):
            try:
                if f.is_file():
                    total += f.stat().st_size
            except OSError:
                pass
    return total / 1024 / 1024


def wav_to_whisper_audio(wav_bytes):
    """WAV -> массив 16 кГц для Whisper (без библиотеки PyAV, с которой бывают сбои)."""
    import io
    import wave
    import numpy as np
    with wave.open(io.BytesIO(wav_bytes)) as w:
        rate, channels = w.getframerate(), w.getnchannels()
        audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)
    if rate != 16000 and len(audio):
        new_len = int(len(audio) * 16000 / rate)
        audio = np.interp(np.linspace(0, len(audio) - 1, new_len), np.arange(len(audio)), audio)
    return audio.astype(np.float32)


def transcribe_local(wav_bytes, size, progress=None, language=None):
    """Распознавание речи прямо на компьютере (Whisper), без интернета."""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise RuntimeError("Не установлен модуль распознавания (faster-whisper).")
    if size not in _whisper_cache:
        if progress:
            progress("Загружаю модель распознавания…" if whisper_downloaded(size) else
                     "Первый раз скачиваю модель распознавания (нужен интернет, один раз)…")
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        try:
            _whisper_cache[size] = WhisperModel(size, device="cpu", compute_type="int8",
                                                download_root=str(MODELS_DIR))
        except Exception as e:
            raise RuntimeError(f"Не удалось загрузить модель распознавания: {e}")
    if progress:
        progress("Распознаю речь на компьютере…")
    import io
    model = _whisper_cache[size]
    audio = wav_to_whisper_audio(wav_bytes)
    segments, info = model.transcribe(audio, beam_size=1, vad_filter=True,
                                      language=language or None)
    text = " ".join(seg.text.strip() for seg in segments).strip()
    log(f"Whisper: язык {getattr(info, 'language', '?')}, текст: {text!r}")
    if not text:  # фильтр тишины мог отрезать тихую речь — пробуем без него
        segments, info = model.transcribe(audio, beam_size=1, vad_filter=False,
                                          language=language or None)
        text = " ".join(seg.text.strip() for seg in segments).strip()
        log(f"Whisper без фильтра тишины: {text!r}")
    return text


class TranscribeWorker(QThread):
    done = Signal(str)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, wav, cfg):
        super().__init__()
        self.wav, self.cfg = wav, dict(cfg)

    def run(self):
        try:
            if self.cfg.get("stt_mode") == "elevenlabs":
                self.progress.emit("Распознаю речь (ElevenLabs)…")
                text = transcribe(self.wav, self.cfg.get("elevenlabs_key", ""))
            else:
                text = transcribe_local(self.wav, self.cfg.get("whisper_size", "small"),
                                        self.progress.emit, self.cfg.get("speech_lang") or None)
            self.done.emit(text)
        except Exception as e:
            log(f"Ошибка распознавания: {e}")
            self.failed.emit(str(e))


def check_runware_key(key):
    """Бесплатная проверка ключа: короткий поиск по каталогу моделей."""
    runware_request([{"taskType": "modelSearch", "taskUUID": str(uuid.uuid4()),
                      "search": "flux", "limit": 1}], key, timeout=20)


class WelcomeDialog(QDialog):
    def __init__(self, parent, cfg):
        super().__init__(parent)
        self.cfg = cfg
        self.key = ""
        self.setWindowTitle("Добро пожаловать в DreamDesk")
        dark_title_bar(self)
        self.resize(640, 520)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(12)
        title = QLabel("✨ Добро пожаловать в DreamDesk!")
        title.setObjectName("title")
        lay.addWidget(title)
        intro = QLabel("Опишите словами обои своей мечты — нейросеть нарисует их под ваш экран "
                       "и сама поставит на рабочий стол. Можно надиктовать голосом, добавить свои фото, "
                       "сделать доску желаний и включить карусель, чтобы обои менялись сами.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        step = QLabel("<b>Остался один шаг — ключ Runware.</b> Это сервис, который рисует картинки. "
                      "Платите только за то, что нарисовали: обычно 1–5 центов за картинку.<br><br>"
                      "1. Зайдите на <a style='color:#9d7bff' href='https://runware.ai'>runware.ai</a> и зарегистрируйтесь.<br>"
                      "2. Пополните баланс (хватит и $5).<br>"
                      "3. В личном кабинете откройте раздел <b>API Keys</b> и создайте ключ.<br>"
                      "4. Скопируйте его и вставьте сюда:")
        step.setWordWrap(True)
        step.setOpenExternalLinks(True)
        step.setTextFormat(Qt.RichText)
        lay.addWidget(step)
        self.edit = QLineEdit()
        self.edit.setEchoMode(QLineEdit.Password)
        self.edit.setPlaceholderText("Вставьте ключ Runware")
        lay.addWidget(self.edit)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        note = QLabel("🔒 Ключ хранится только на вашем компьютере, в защищённом хранилище Windows. "
                      "Лимит трат по умолчанию — $3 в месяц, его можно изменить в Настройках.")
        note.setObjectName("hint")
        note.setWordWrap(True)
        lay.addWidget(note)
        lay.addStretch()
        row = QHBoxLayout()
        later = QPushButton("Позже")
        later.clicked.connect(self.reject)
        row.addWidget(later)
        row.addStretch()
        self.ok = QPushButton("Проверить ключ и начать")
        self.ok.setObjectName("primary")
        self.ok.clicked.connect(self.check)
        row.addWidget(self.ok)
        lay.addLayout(row)
        i18n.translate_tree(self)
        iconize(self)

    def check(self):
        key = self.edit.text().strip()
        if not key:
            self.status.setText("Вставьте ключ.")
            return
        self.ok.setEnabled(False)
        self.status.setText("Проверяю ключ…")
        QApplication.processEvents()
        try:
            check_runware_key(key)
        except Exception as e:
            self.ok.setEnabled(True)
            msg = str(e)
            if "нет связи" in msg.lower():
                self.status.setText("⚠ Нет связи с Runware — проверьте интернет.")
            else:
                self.status.setText(f"⚠ Ключ не подошёл: {msg}")
            return
        self.key = key
        self.accept()


class ModelSearchDialog(QDialog):
    """Каталог моделей Runware: листать страницами, отмечать галочками, добавлять."""
    PAGE = 20

    def __init__(self, parent, key, known_airs):
        super().__init__(parent)
        self.key, self.known = key, set(known_airs)
        self.chosen = []
        self.page = 0
        self.total = 0
        self.setWindowTitle("Каталог моделей Runware")
        dark_title_bar(self)
        self.resize(860, 640)
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.source = QComboBox()
        for code, label in MODEL_SOURCES.items():
            self.source.addItem(label, code)
        self.source.currentIndexChanged.connect(lambda _: self.load(0))
        row.addWidget(self.source)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Поиск (необязательно): grok, flux, realistic, anime…")
        self.query.returnPressed.connect(lambda: self.load(0))
        row.addWidget(self.query, 1)
        btn = QPushButton("🔍 Искать")
        btn.clicked.connect(lambda: self.load(0))
        row.addWidget(btn)
        lay.addLayout(row)
        self.info = QLabel("")
        self.info.setObjectName("hint")
        self.info.setWordWrap(True)
        self.info.setMinimumHeight(40)
        lay.addWidget(self.info)
        self.results = QListWidget()
        self.results.itemChanged.connect(self.on_mark)
        lay.addWidget(self.results, 1)
        nav = QHBoxLayout()
        self.prev_btn = QPushButton("◀ Назад")
        self.prev_btn.clicked.connect(lambda: self.load(self.page - 1))
        self.next_btn = QPushButton("Вперёд ▶")
        self.next_btn.clicked.connect(lambda: self.load(self.page + 1))
        self.page_label = QLabel("")
        nav.addWidget(self.prev_btn)
        nav.addStretch()
        nav.addWidget(self.page_label)
        nav.addStretch()
        nav.addWidget(self.next_btn)
        lay.addLayout(nav)
        add = QPushButton("➕ Добавить отмеченные в мой список")
        add.setObjectName("primary")
        add.clicked.connect(self.accept_choice)
        lay.addWidget(add)
        i18n.translate_tree(self)
        iconize(self)
        self.marked = {}  # air -> name, отмеченные на любых страницах
        QTimer.singleShot(100, lambda: self.load(0))

    def load(self, page):
        page = max(0, page)
        self.results.clear()
        self.info.setText("Загружаю…")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            found, total = search_models(self.query.text().strip(), self.key,
                                         self.source.currentData(), page * self.PAGE, self.PAGE)
        except Exception as e:
            self.info.setText(f"Не получилось: {e}")
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.page, self.total = page, total
        for m in found:
            name = f"{m.get('name') or m['air']} {m.get('version') or ''}".strip()
            provider = m.get("provider") or m.get("architecture") or ""
            already = m["air"] in self.known
            li = QListWidgetItem(f"{'✓ ' if already else ''}{name}   ·   {provider}   ·   {m['air']}")
            li.setToolTip(m.get("comment") or m.get("shortDescription") or "")
            li.setData(Qt.UserRole, {"air": m["air"], "name": name})
            if already:
                li.setFlags(li.flags() & ~Qt.ItemIsUserCheckable)
                li.setForeground(QColor("#8f8aa8"))
            else:
                li.setFlags(li.flags() | Qt.ItemIsUserCheckable)
                li.setCheckState(Qt.Checked if m["air"] in self.marked else Qt.Unchecked)
            self.results.addItem(li)
        pages = max(1, -(-total // self.PAGE))
        self.page_label.setText(f"Страница {page + 1} из {pages}   ·   всего моделей: {total}")
        self.prev_btn.setEnabled(page > 0)
        self.next_btn.setEnabled(page + 1 < pages)
        self.info.setText("Отметьте галочками модели, которые хотите попробовать (можно на разных "
                          "страницах). ✓ — уже есть в вашем списке. Цену программа покажет после первой "
                          "картинки этой моделью." if found else "Ничего не нашлось — попробуйте другое слово.")

    def on_mark(self, li):
        data = li.data(Qt.UserRole)
        if not data:
            return
        if li.checkState() == Qt.Checked:
            self.marked[data["air"]] = data["name"]
        else:
            self.marked.pop(data["air"], None)
        self.setWindowTitle(f"Каталог моделей Runware — отмечено: {len(self.marked)}")

    def accept_choice(self):
        self.chosen = [{"air": a, "name": n} for a, n in self.marked.items()]
        if not self.chosen and self.results.currentItem():
            data = self.results.currentItem().data(Qt.UserRole)
            if data and data["air"] not in self.known:
                self.chosen = [data]
        self.accept()


# ---------------------------------------------------------------- сравнение моделей
class CompareWorker(QThread):
    one_done = Signal(dict)
    one_failed = Signal(str, str)
    progress = Signal(str)
    all_done = Signal()

    def __init__(self, prompt, models, cfg, screen):
        super().__init__()
        self.prompt, self.models, self.cfg, self.screen = prompt, models, dict(cfg), screen

    def run(self):
        import io
        import time
        sw, sh = self.screen
        gw, gh = generation_size(sw, sh)
        for n, (air, name) in enumerate(self.models, 1):
            self.progress.emit(f"Рисует {name}… ({n} из {len(self.models)})")
            cfg = dict(self.cfg, runware_model=air)
            prompt = self.prompt
            if (cfg.get("claude_key") and not understands_any_language(air) and has_cyrillic(prompt)):
                prompt = improve_prompt(prompt, cfg)
            started = time.time()
            try:
                w_, h_ = comfy_size(air, sw, sh) if is_comfy(air) else (gw, gh)
                raw, cost, size_used = generate_image(f"{prompt}, {WALLPAPER_SUFFIX}", w_, h_, cfg)
                with Image.open(io.BytesIO(raw)) as im:
                    fitted = ImageOps.fit(im.convert("RGB"), (sw, sh), Image.LANCZOS)
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                fname = f"cmp_{stamp}_{uuid.uuid4().hex[:6]}"
                fitted.save(GALLERY_DIR / f"{fname}.jpg", quality=95)
                thumb = fitted.copy()
                thumb.thumbnail((360, 360))
                thumb.save(GALLERY_DIR / f"{fname}_thumb.jpg", quality=85)
                self.one_done.emit({
                    "file": f"{fname}.jpg", "thumb": f"{fname}_thumb.jpg", "prompt": self.prompt,
                    "style": "Сравнение", "model": air, "model_name": name, "cost": cost,
                    "size_used": size_used, "seconds": round(time.time() - started),
                    "created": datetime.now().isoformat(timespec="seconds"), "favorite": False,
                })
            except Exception as e:
                log(f"Сравнение: {air} — ошибка {e}")
                self.one_failed.emit(name, str(e))
        self.all_done.emit()


class MainWindow(QMainWindow):
    def __init__(self, store, start_hidden=False):
        super().__init__()
        self.store = store
        self.cfg = store.config
        self.worker = None
        self.current = None  # последняя созданная картинка
        self.carousel_job = False

        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.setWindowIcon(make_app_icon())
        self.resize(1000, 720)
        self.setAcceptDrops(True)

        tabs = QTabWidget()
        tabs.tabBar().hide()
        tabs.setDocumentMode(True)
        tabs.addTab(self.build_create_tab(), "Создать")
        tabs.addTab(self.build_gallery_tab(), "Галерея")
        tabs.addTab(self.build_carousel_tab(), "Карусель")
        tabs.addTab(scrolled(self.build_frame_tab()), "Рамка")
        tabs.addTab(self.build_compare_tab(), "Сравнить")
        self.settings_page = scrolled(self.build_settings_tab())
        tabs.addTab(self.settings_page, "Настройки")
        self.tabs = tabs
        for i in range(tabs.count()):
            page = tabs.widget(i)
            inner = page.widget() if isinstance(page, QScrollArea) else page
            inner.setObjectName("page")

        root = QWidget()
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self.build_sidebar())
        h.addWidget(tabs, 1)
        self.setCentralWidget(root)
        tabs.currentChanged.connect(self.on_page_changed)
        self.on_page_changed(0)
        i18n.translate_tree(self)
        iconize(self)
        polish_forms(self)
        self.setMinimumSize(1080, 720)

        self.build_tray()
        self.refresh_gallery()
        self.update_price_hint()
        self.update_carousel_status()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.carousel_tick)
        self.timer.start(60 * 1000)
        QTimer.singleShot(5000, self.carousel_tick)  # догоняем пропущенную смену

        dark_title_bar(self)
        if not start_hidden:
            self.show()
        if not self.cfg["runware_key"] and not self.cfg.get("welcome_done") and not start_hidden:
            QTimer.singleShot(400, self.show_welcome)
        elif not self.cfg["runware_key"]:
            self.tabs.setCurrentWidget(self.settings_page)

    def show_welcome(self):
        dlg = WelcomeDialog(self, self.cfg)
        self.cfg["welcome_done"] = True
        if dlg.exec() and dlg.key:
            self.cfg["runware_key"] = dlg.key
            self.runware_edit.setText(dlg.key)
            self.update_keys_status()
            self.status_label.setText("✅ Ключ сохранён. Напишите или надиктуйте, какие обои хотите!")
            self.tabs.setCurrentIndex(0)
        else:
            self.tabs.setCurrentWidget(self.settings_page)
        self.store.save_config()

    # ------------------------------------------------ боковая панель
    NAV = [("Создать", "creation"), ("Галерея", "image-multiple-outline"), ("Карусель", "sync"),
           ("Рамка", "image-frame"), ("Сравнить", "scale-balance"), ("Настройки", "cog-outline")]

    def build_sidebar(self):
        side = QWidget()
        side.setObjectName("sidebar")
        side.setAttribute(Qt.WA_StyledBackground, True)
        side.setFixedWidth(224)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(14, 18, 14, 16)
        lay.setSpacing(4)
        top = QHBoxLayout()
        top.setSpacing(10)
        logo_icon = QLabel()
        logo_icon.setPixmap(make_app_icon().pixmap(30, 30))
        top.addWidget(logo_icon)
        logo = QLabel(APP_NAME)
        logo.setObjectName("logo")
        top.addWidget(logo)
        top.addStretch()
        lay.addLayout(top)
        lay.addSpacing(18)
        self.nav_buttons = []
        for i, (label, icon) in enumerate(self.NAV):
            b = QPushButton("  " + label)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setIcon(qicon(icon, C["muted"]))
            b.setIconSize(QSize(20, 20))
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, n=i: self.tabs.setCurrentIndex(n))
            lay.addWidget(b)
            self.nav_buttons.append(b)
        lay.addStretch()
        spend = QWidget()
        spend.setObjectName("spend")
        spend.setAttribute(Qt.WA_StyledBackground, True)
        sl = QVBoxLayout(spend)
        sl.setContentsMargins(12, 10, 12, 12)
        sl.setSpacing(6)
        cap = QLabel("ТРАТЫ ЗА МЕСЯЦ")
        cap.setObjectName("section")
        sl.addWidget(cap)
        self.side_spend = QLabel("")
        sl.addWidget(self.side_spend)
        self.side_bar = QProgressBar()
        self.side_bar.setTextVisible(False)
        self.side_bar.setFixedHeight(6)
        sl.addWidget(self.side_bar)
        lay.addWidget(spend)
        ver = QLabel(f"Версия {APP_VERSION}")
        ver.setObjectName("hint")
        ver.setAlignment(Qt.AlignCenter)
        lay.addSpacing(6)
        lay.addWidget(ver)
        self.update_side_spend()
        return side

    def update_side_spend(self):
        if not hasattr(self, "side_spend"):
            return
        spent = spent_this_month(self.cfg)
        limit = float(self.cfg.get("month_limit", 0) or 0)
        muted = C["muted"]
        if limit > 0:
            self.side_spend.setText(f"<b>{fmt_money(spent)}</b>&nbsp;&nbsp;<span style='color:{muted}'>из {fmt_money(limit)}</span>")
            self.side_bar.setRange(0, 1000)
            self.side_bar.setValue(int(min(1.0, spent / limit) * 1000))
            self.side_bar.show()
        else:
            self.side_spend.setText(f"<b>{fmt_money(spent)}</b>&nbsp;&nbsp;<span style='color:{muted}'>без лимита</span>")
            self.side_bar.hide()

    def on_page_changed(self, index):
        for i, b in enumerate(getattr(self, "nav_buttons", [])):
            b.setChecked(i == index)
            b.setIcon(qicon(self.NAV[i][1], "white" if i == index else C["muted"]))
        if index == 3:
            self.update_frame_preview()

    # ------------------------------------------------ вкладка «Создать»
    def build_create_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(20, 20, 20, 20)
        title = QLabel("Опишите обои своей мечты")
        title.setObjectName("title")
        lay.addWidget(title)

        self.prompt_edit = QTextEdit()
        self.prompt_edit.setPlaceholderText(
            "Например: осенний лес в тумане, лучи солнца сквозь деревья, тишина")
        self.prompt_edit.setFixedHeight(80)
        prompt_row = QHBoxLayout()
        prompt_row.addWidget(self.prompt_edit, 1)
        self.mic_btn = QPushButton()
        self.mic_btn.setFixedSize(80, 80)
        self.mic_btn.setObjectName("mic")
        self.mic_btn.setIconSize(QSize(30, 30))
        self.mic_btn.setIcon(qicon("microphone", C["text"]))
        self.mic_btn.setToolTip("Надиктовать запрос голосом: нажмите, говорите, нажмите ещё раз")
        self.mic_btn.clicked.connect(self.toggle_recording)
        prompt_row.addWidget(self.mic_btn)
        lay.addLayout(prompt_row)
        self.recorder = Recorder()
        self.recording = False
        self.record_seconds = 0
        self.record_timer = QTimer(self)
        self.record_timer.timeout.connect(self.record_tick)
        self.stt_worker = None
        self.stt_busy = False
        self.stt_seconds = 0
        self.stt_downloading = False
        self.stt_timer = QTimer(self)
        self.stt_timer.timeout.connect(self.stt_tick)

        style_row = QHBoxLayout()
        style_row.addWidget(QLabel("Стиль:"))
        self.style_group = QButtonGroup(self)
        self.style_group.setExclusive(True)
        for i, name in enumerate(STYLES):
            b = QPushButton(name)
            b.setProperty("key", name)
            b.setCheckable(True)
            if i == 0:
                b.setChecked(True)
            self.style_group.addButton(b)
            style_row.addWidget(b)
        style_row.addStretch()
        lay.addLayout(style_row)

        model_row = QHBoxLayout()
        model_row.addWidget(QLabel("Нейросеть:"))
        self.model_combo = QComboBox()
        self.model_combo.setMinimumWidth(520)
        self.model_combo.activated.connect(self.on_model_chosen)
        model_row.addWidget(self.model_combo, 1)
        self.spent_label = QLabel("")
        self.spent_label.hide()
        self.spent_label.setObjectName("hint")
        model_row.addWidget(self.spent_label)
        lay.addLayout(model_row)
        self.fill_model_combo()

        self.refs = []
        refs_row = QHBoxLayout()
        attach_btn = QPushButton("📎 Добавить фото")
        attach_btn.setToolTip("Своё фото или любая картинка — нейросеть возьмёт её за основу")
        attach_btn.clicked.connect(self.pick_refs)
        refs_row.addWidget(attach_btn)
        board_btn = QPushButton("🌟 Доска желаний")
        board_btn.setToolTip("Подставить шаблон запроса для доски желаний с вашим фото")
        board_btn.clicked.connect(self.vision_board_template)
        refs_row.addWidget(board_btn)
        self.refs_box = QHBoxLayout()
        refs_row.addLayout(self.refs_box)
        self.refs_hint = QLabel("Фото можно и просто перетащить в это окно")
        self.refs_hint.setObjectName("hint")
        refs_row.addWidget(self.refs_hint)
        refs_row.addStretch()
        lay.addLayout(refs_row)

        row = QHBoxLayout()
        self.auto_set_cb = QCheckBox("Сразу поставить на рабочий стол")
        self.auto_set_cb.setChecked(self.cfg["auto_set"])
        self.auto_set_cb.toggled.connect(lambda v: self.set_cfg("auto_set", v))
        row.addWidget(self.auto_set_cb)
        row.addStretch()
        lay.addLayout(row)

        self.create_btn = QPushButton("Создать обои")
        self.create_btn.setObjectName("primary")
        self.create_btn.clicked.connect(self.on_create)
        self.busy_timer = QTimer(self)
        self.busy_timer.timeout.connect(self.busy_tick)
        lay.addWidget(self.create_btn)

        self.status_label = QLabel("")
        self.status_label.setObjectName("hint")
        lay.addWidget(self.status_label)

        self.preview = QLabel("Здесь появится картинка")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumHeight(300)
        self.preview.setObjectName("preview")
        lay.addWidget(self.preview, 1)

        actions = QHBoxLayout()
        self.set_btn = QPushButton("🖥 Поставить на рабочий стол")
        self.set_btn.clicked.connect(lambda: self.current and self.apply_wallpaper(self.current))
        self.fav_btn = QPushButton("❤ В избранное")
        self.fav_btn.clicked.connect(self.toggle_current_favorite)
        for b in (self.set_btn, self.fav_btn):
            b.setEnabled(False)
            actions.addWidget(b)
        actions.addStretch()
        lay.addLayout(actions)
        return w

    def all_models(self):
        models = [dict(m) for m in MODEL_CATALOG]
        known = {m["air"] for m in models}
        for m in self.cfg.get("my_models", []):
            if m["air"] not in known:
                models.append(dict(m, mine=True))
                known.add(m["air"])
        current = self.cfg.get("runware_model")
        if current and current not in known:
            models.append({"air": current, "name": current, "price": "", "mine": True})
        for m in models:
            m["name"] = t(m["name"])
        return models

    def price_text(self, m):
        if is_comfy(m["air"]):
            return t("бесплатно, без интернета")
        cost = self.cfg.get("model_costs", {}).get(m["air"])
        if isinstance(cost, (int, float)):
            return t(f"≈ ${cost:.4f} за картинку (по факту)")
        return m.get("price") or t("цена узнается после первой картинки")

    def fill_model_combo(self):
        if not hasattr(self, "model_combo"):
            return
        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        for m in self.all_models():
            star = "⭐ " if m.get("mine") and not is_comfy(m["air"]) else ""
            label = f"{star}{m['name']}   ·   {self.price_text(m)}"
            self.model_combo.addItem(label, m["air"])
            self.model_combo.setItemData(self.model_combo.count() - 1,
                                         f"ID: {m['air']}", Qt.ToolTipRole)
        idx = self.model_combo.findData(self.cfg.get("runware_model"))
        self.model_combo.setCurrentIndex(max(idx, 0))
        self.model_combo.blockSignals(False)
        limit = float(self.cfg.get("month_limit", 0) or 0)
        self.spent_label.setText(f"За месяц: {fmt_money(spent_this_month(self.cfg))}"
                                 + (f" из {fmt_money(limit)}" if limit > 0 else ""))
        self.spent_label.setToolTip(f"Всего потрачено: ${float(self.cfg.get('spent_total', 0)):.2f}")
        self.update_side_spend()
        self.update_price_hint()
        self.fill_compare_models()

    def on_model_chosen(self, index):
        self.set_cfg("runware_model", self.model_combo.itemData(index))

    # ---- голосовой ввод
    def toggle_recording(self):
        if self.recording:
            self.finish_recording()
            return
        if self.stt_busy:
            self.cancel_stt()
            return
        if self.stt_worker and self.stt_worker.isRunning():
            self.status_label.setText("Подождите — модель распознавания ещё скачивается "
                                      f"({models_dir_mb():.0f} из ~{WHISPER_MB.get(self.cfg.get('whisper_size', 'small'), 485)} МБ).")
            return
        if self.cfg.get("stt_mode") == "elevenlabs" and not self.cfg.get("elevenlabs_key"):
            QMessageBox.information(self, APP_NAME,
                                    "Выбрано распознавание через ElevenLabs, но ключ не указан.\n"
                                    "Вставьте ключ или выберите «На компьютере» во вкладке «Настройки».")
            self.tabs.setCurrentWidget(self.settings_page)
            return
        try:
            self.recorder.start(self.cfg.get("mic_name", ""))
        except Exception as e:
            log(f"Микрофон не включился: {e}")
            QMessageBox.warning(self, APP_NAME, f"Не получилось включить микрофон.\n\n{e}")
            return
        self.recording = True
        self.record_seconds = 0
        self.set_mic("rec")
        self.mic_btn.setToolTip("Закончить запись")
        self.status_label.setText("🔴 Говорите… Нажмите кнопку ещё раз, когда закончите.")
        self.record_ticks = 0
        self.record_timer.start(200)

    def record_tick(self):
        self.record_ticks += 1
        self.record_seconds = self.record_ticks // 5
        bars = min(10, int(self.recorder.level * 25 + 0.5))
        meter = "▮" * bars + "▯" * (10 - bars)
        text = f"🔴 Запись {self.record_seconds} сек   {meter}   — говорите, потом нажмите кнопку ещё раз"
        if self.record_seconds >= 3 and self.recorder.peak < 0.01:
            text = ("⚠ Микрофон не слышит звук! Проверьте, тот ли микрофон выбран "
                    "в Настройках, и не выключен ли он в Windows.")
        self.status_label.setText(text)
        if self.record_seconds >= MAX_RECORD_SECONDS:
            self.finish_recording()

    def finish_recording(self):
        self.record_timer.stop()
        self.recording = False
        wav = self.recorder.stop()
        seconds = self.record_ticks / 5
        log(f"Запись остановлена: {seconds:.1f} сек, пик громкости {self.recorder.peak:.3f}, {len(wav)} байт")
        try:
            if DEBUG["on"]:
                LAST_VOICE.write_bytes(wav)
        except Exception:
            pass
        self.last_peak = self.recorder.peak
        if self.recorder.peak < 0.01 and len(wav) >= 16000:
            self.reset_mic()
            self.status_label.setText("⚠ В записи тишина — микрофон не слышит. Выберите другой "
                                      "микрофон в Настройках и нажмите «🎙 Проверить».")
            return
        self.set_mic("busy")
        self.mic_btn.setToolTip("Отменить распознавание")
        if len(wav) < 16000:  # меньше полсекунды
            self.reset_mic()
            self.status_label.setText("Ничего не записалось — попробуйте ещё раз.")
            return
        local = self.cfg.get("stt_mode", "local") == "local"
        self.stt_downloading = local and not whisper_downloaded(self.cfg.get("whisper_size", "small"))
        self.stt_busy = True
        self.stt_seconds = 0
        self.stt_tick()
        self.stt_timer.start(1000)
        worker = TranscribeWorker(wav, self.cfg)
        worker.done.connect(lambda text, w=worker: self.on_transcribed(text, w))
        worker.failed.connect(lambda m, w=worker: self.on_stt_failed(m, w))
        self.stt_worker = worker
        worker.start()

    def stt_tick(self):
        self.stt_seconds += 1
        size = self.cfg.get("whisper_size", "small")
        if self.stt_downloading and not whisper_downloaded(size):
            self.status_label.setText(
                f"⬇ Скачиваю модель распознавания: {models_dir_mb():.0f} из ~{WHISPER_MB.get(size, 485)} МБ "
                "(только в первый раз). Нажмите кнопку, чтобы отменить.")
        else:
            self.status_label.setText(f"Распознаю речь… {self.stt_seconds} сек. Нажмите кнопку, чтобы отменить.")

    def cancel_stt(self):
        self.stt_busy = False
        self.stt_timer.stop()
        self.reset_mic()
        if self.stt_downloading:
            self.status_label.setText("Отменено. Модель докачается в фоне — потом 🎤 будет работать сразу.")
        else:
            self.status_label.setText("Отменено.")

    def on_stt_failed(self, message, worker):
        if worker is not self.stt_worker or not self.stt_busy:
            return
        self.stt_busy = False
        self.stt_timer.stop()
        self.reset_mic()
        self.status_label.setText(f"Голос: {message}")

    def on_transcribed(self, text, worker=None):
        if worker is not self.stt_worker or not self.stt_busy:
            return  # пользователь отменил
        self.stt_busy = False
        self.stt_timer.stop()
        self.reset_mic()
        if not text:
            if getattr(self, "last_peak", 1) < 0.01:
                self.status_label.setText("⚠ В записи тишина — микрофон не слышит. "
                                          "Выберите другой микрофон в Настройках.")
            else:
                self.status_label.setText("Звук записался, но слова не разобрались. Говорите чуть громче "
                                          "и ближе к микрофону, или выберите язык в Настройках.")
            return
        current = self.prompt_edit.toPlainText().rstrip()
        self.prompt_edit.setPlainText(f"{current} {text}".strip())
        self.status_label.setText("✅ Текст добавлен. Можно поправить руками или надиктовать ещё.")

    def set_mic(self, state):
        icons = {"idle": ("microphone", C["text"], "mic"), "rec": ("stop", "white", "micRec"),
                 "busy": ("close", C["text"], "mic")}
        name, color, obj = icons[state]
        self.mic_btn.setText("")
        self.mic_btn.setIcon(qicon(name, color))
        self.mic_btn.setObjectName(obj)
        self.mic_btn.style().unpolish(self.mic_btn)
        self.mic_btn.style().polish(self.mic_btn)

    def reset_mic(self):
        self.mic_btn.setToolTip("Надиктовать запрос голосом: нажмите, говорите, нажмите ещё раз")
        self.mic_btn.setEnabled(True)
        self.set_mic("idle")

    # ---- фото для нейросети
    def pick_refs(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Выберите фото", str(Path.home() / "Pictures"), IMAGE_FILTER)
        self.add_refs(paths)

    def add_refs(self, paths):
        for p in paths:
            if p and os.path.isfile(p) and str(p) not in map(str, self.refs) and len(self.refs) < MAX_REFS:
                self.refs.append(str(p))
        self.redraw_refs()
        if self.refs and not understands_any_language(self.cfg.get("runware_model")):
            self.select_model(PHOTO_MODEL)
            self.status_label.setText("С фото работает Nano Banana — переключил на неё.")

    def remove_ref(self, path):
        self.refs = [r for r in self.refs if r != path]
        self.redraw_refs()

    def redraw_refs(self):
        while self.refs_box.count():
            w = self.refs_box.takeAt(0).widget()
            if w:
                w.deleteLater()
        for path in self.refs:
            b = QPushButton()
            pm = QPixmap(path)
            if not pm.isNull():
                b.setIcon(QIcon(pm.scaled(64, 64, Qt.KeepAspectRatioByExpanding,
                                          Qt.SmoothTransformation)))
                b.setIconSize(QSize(40, 40))
            b.setText(" ✕")
            b.setToolTip(f"{Path(path).name}\nНажмите, чтобы убрать")
            b.clicked.connect(lambda _=False, p=path: self.remove_ref(p))
            self.refs_box.addWidget(b)
        self.refs_hint.setVisible(not self.refs)

    def select_model(self, air):
        if self.model_combo.findData(air) < 0:
            self.add_my_model(air)
        self.set_cfg("runware_model", air)
        self.fill_model_combo()

    def vision_board_template(self):
        self.prompt_edit.setPlainText(t(VISION_BOARD_TEMPLATE))
        for b in self.style_group.buttons():
            b.setChecked(b.property("key") == "Без стиля")
        if not self.refs:
            self.status_label.setText("Теперь добавьте своё фото кнопкой «📎 Добавить фото» "
                                      "и впишите мечты вместо текста в квадратных скобках.")
        else:
            self.status_label.setText("Впишите свои мечты вместо текста в квадратных скобках.")
        self.prompt_edit.setFocus()

    def edit_from_gallery(self, item):
        self.refs = [str(GALLERY_DIR / item["file"])]
        self.redraw_refs()
        self.select_model(PHOTO_MODEL if not understands_any_language(self.cfg.get("runware_model"))
                          else self.cfg["runware_model"])
        self.prompt_edit.clear()
        self.prompt_edit.setPlaceholderText(
            "Что изменить? Например: добавь маршрут кругосветки и катамаран в Атлантике")
        for b in self.style_group.buttons():
            b.setChecked(b.property("key") == "Без стиля")
        self.tabs.setCurrentIndex(0)
        self.prompt_edit.setFocus()

    def selected_style(self):
        b = self.style_group.checkedButton()
        return b.property("key") if b else "Без стиля"

    def on_create(self):
        text = self.prompt_edit.toPlainText().strip()
        if not text:
            self.status_label.setText("Сначала напишите, что нарисовать.")
            return
        if not self.cfg.get("runware_key") and not is_comfy(self.cfg.get("runware_model")):
            QMessageBox.warning(self, APP_NAME, "Сначала вставьте ключ Runware во вкладке «Настройки».")
            self.tabs.setCurrentWidget(self.settings_page)
            return
        if (has_cyrillic(text) and not self.cfg.get("claude_key")
                and not understands_any_language(self.cfg.get("runware_model"))):
            answer = QMessageBox.question(
                self, APP_NAME,
                "Нейросеть-художник плохо понимает русский и украинский — "
                "картинка может получиться совсем не той.\n\n"
                "Добавьте ключ Claude в настройках, и DreamDesk будет сам переводить "
                "и расписывать запрос. Или напишите запрос по-английски.\n\n"
                "Всё равно рисовать с русским запросом?")
            if answer != QMessageBox.Yes:
                return
        if not self.money_ok(self.cfg.get("runware_model")):
            return
        self.start_generation(text, self.selected_style(), from_carousel=False, refs=self.refs)

    def start_generation(self, text, style, from_carousel, refs=None):
        if self.worker and self.worker.isRunning():
            return False
        self.carousel_job = from_carousel
        self.create_btn.setEnabled(False)
        self.busy_step = 0
        self.busy_timer.start(400)
        self.worker = GenerateWorker(text, style, self.cfg, screen_size(), refs)
        self.worker.progress.connect(self.status_label.setText)
        self.worker.done.connect(self.on_generated)
        self.worker.failed.connect(self.on_failed)
        self.worker.start()
        return True

    def start_outpaint(self, item):
        if self.worker and self.worker.isRunning():
            QMessageBox.information(self, APP_NAME, "Подождите, пока закончится текущая генерация.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Отдалить картинку")
        lay = QVBoxLayout(dlg)
        info = QLabel("Картинка уменьшится и встанет точно в центр, а специальная нейросеть "
                      "дорисует вокруг неё края.\nЦентр (лица, машина) останется точно таким же, как был.")
        info.setWordWrap(True)
        lay.addWidget(info)
        form = QFormLayout()
        zoom = QComboBox()
        for label, value in ZOOM_LEVELS.items():
            zoom.addItem(label, value)
        zoom.setCurrentIndex(1)
        form.addRow("Насколько отдалить:", zoom)
        lay.addLayout(form)
        go = QPushButton("🔍 Отдалить")
        go.setObjectName("primary")
        go.clicked.connect(dlg.accept)
        lay.addWidget(go)
        dlg.resize(560, 200)
        i18n.translate_tree(dlg)
        iconize(dlg)
        if not dlg.exec():
            return
        if not self.cfg.get("runware_key"):
            QMessageBox.warning(self, APP_NAME, "Сначала вставьте ключ Runware во вкладке «Настройки».")
            return
        self.tabs.setCurrentIndex(0)
        self.carousel_job = False
        self.create_btn.setEnabled(False)
        self.busy_step = 0
        self.busy_timer.start(400)
        if not self.money_ok(OUTPAINT_MODEL):
            self.stop_busy()
            return
        self.worker = OutpaintWorker(item, zoom.currentData(), "", self.cfg, screen_size())
        self.worker.progress.connect(self.status_label.setText)
        self.worker.done.connect(self.on_generated)
        self.worker.failed.connect(self.on_failed)
        self.worker.start()

    # ---- деньги
    def record_cost(self, model, cost):
        if model and isinstance(cost, (int, float)):
            self.cfg.setdefault("model_costs", {})[model] = cost
            self.cfg["spent_total"] = float(self.cfg.get("spent_total", 0)) + cost
            months = self.cfg.setdefault("spent_months", {})
            months[month_key()] = float(months.get(month_key(), 0)) + cost
        if hasattr(self, "limit_info"):
            self.limit_info.setText(f"В этом месяце потрачено: {fmt_money(spent_this_month(self.cfg))}")

    def money_ok(self, model, count=1, silent=False):
        """Проверка перед генерацией: месячный лимит и подтверждение дорогих моделей.
        silent=True — для карусели: никаких вопросов, просто «можно/нельзя»."""
        limit = float(self.cfg.get("month_limit", 0) or 0)
        spent = spent_this_month(self.cfg)
        one = estimate_cost(model, self.cfg)
        total = (one or 0) * count
        if limit > 0 and spent + total > limit:
            if not silent:
                QMessageBox.warning(
                    self, APP_NAME,
                    f"Достигнут лимит трат на этот месяц: потрачено {fmt_money(spent)} из {fmt_money(limit)}.\n\n"
                    "Лимит можно увеличить во вкладке «Настройки».")
            return False
        threshold = float(self.cfg.get("confirm_above", 0.05) or 0)
        if silent:
            return one is not None and (threshold <= 0 or one <= threshold)
        if one is None:
            text = ("Цена этой нейросети пока неизвестна — программа узнает её после первой картинки.\n\n"
                    "Продолжить?")
        elif threshold > 0 and one > threshold:
            text = (f"Эта нейросеть дороже обычного: примерно {fmt_money(one)} за картинку"
                    + (f", всего около {fmt_money(total)}" if count > 1 else "") + ".\n\nПродолжить?")
        else:
            return True
        return QMessageBox.question(self, APP_NAME, text) == QMessageBox.Yes

    def update_price_hint(self):
        if not hasattr(self, "create_btn") or (self.worker and self.worker.isRunning()):
            return
        one = estimate_cost(self.cfg.get("runware_model"), self.cfg)
        if one == 0:
            hint = "   ·   бесплатно"
        elif one is not None:
            hint = f"   ·   ≈ {fmt_money(one)}"
        else:
            hint = ""
        self.create_btn.setText("Создать обои" + hint)

    def stop_busy(self):
        self.busy_timer.stop()
        self.create_btn.setIcon(qicon("creation", "white"))
        self.create_btn.setEnabled(True)
        self.update_price_hint()

    def busy_tick(self):
        self.busy_step += 1
        if self.busy_step == 1:
            try:
                import qtawesome as qta
                self.create_btn.setIcon(qta.icon("mdi6.loading", color="white",
                                                 animation=qta.Spin(self.create_btn)))
            except Exception:
                pass
        dots = "." * (self.busy_step % 4)
        self.create_btn.setText(f"Рисую{dots}")

    def on_generated(self, item):
        self.stop_busy()
        model = item.get("model")
        size_used = item.pop("size_used", None)
        if model and size_used:
            self.cfg.setdefault("model_sizes", {})[model] = size_used
        self.record_cost(model, item.get("cost"))
        self.store.save_config()
        self.fill_model_combo()
        self.store.add_image(item)
        self.current = item
        self.show_preview(item)
        self.refresh_gallery()
        if self.carousel_job or self.cfg["auto_set"]:
            self.apply_wallpaper(item, from_carousel=self.carousel_job)
            self.status_label.setText("Готово! Обои стоят на рабочем столе.")
        else:
            self.status_label.setText("Готово! Картинка сохранена в галерею.")

    def on_failed(self, message):
        self.stop_busy()
        if self.carousel_job:
            self.carousel_job = False
            if self.cfg["source"] == "mixed" and self.change_from_gallery(any_image=True):
                self.status_label.setText("Нет связи — обои взяты из галереи.")
                return
            self.status_label.setText(f"Карусель: не получилось — {message}")
            return
        self.status_label.setText(f"Ошибка: {message}")

    def show_preview(self, item):
        pm = QPixmap(str(GALLERY_DIR / item["file"]))
        if not pm.isNull():
            self.preview.setPixmap(pm.scaled(self.preview.size(), Qt.KeepAspectRatio,
                                             Qt.SmoothTransformation))
        self.set_btn.setEnabled(True)
        self.fav_btn.setEnabled(True)
        fav = item.get("favorite")
        self.fav_btn.setText("Убрать из избранного" if fav else "В избранное")
        self.fav_btn.setIcon(qicon("heart" if fav else "heart-outline", "#ff6b8b" if fav else C["text"]))

    def toggle_current_favorite(self):
        if self.current:
            self.toggle_favorite(self.current)
            self.show_preview(self.current)

    # ------------------------------------------------ вкладка «Галерея»
    def build_gallery_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(20, 20, 20, 20)
        title = QLabel("Галерея")
        title.setObjectName("title")
        lay.addWidget(title)
        self.gallery_info = QLabel("")
        self.gallery_info.setObjectName("hint")
        lay.addWidget(self.gallery_info)
        top = QHBoxLayout()
        self.fav_only_cb = QCheckBox("Только избранные")
        self.fav_only_cb.toggled.connect(self.refresh_gallery)
        top.addWidget(self.fav_only_cb)
        add_btn = QPushButton("➕ Добавить свои")
        add_btn.clicked.connect(self.add_own_images)
        top.addWidget(add_btn)
        cur_btn = QPushButton("🖥 Добавить текущие обои")
        cur_btn.setToolTip("Забрать в галерею картинку, которая сейчас стоит на рабочем столе")
        cur_btn.clicked.connect(self.add_current_wallpaper)
        top.addWidget(cur_btn)
        open_btn = QPushButton("📂 Открыть папку")
        open_btn.clicked.connect(lambda: IS_WINDOWS and os.startfile(str(GALLERY_DIR)))
        top.addWidget(open_btn)
        top.addStretch()
        lay.addLayout(top)

        hint = QLabel("Двойной щелчок — поставить на рабочий стол. Правая кнопка — меню. "
                      "Свои картинки можно просто перетащить мышкой в это окно.")
        hint.setObjectName("hint")
        lay.addWidget(hint)

        self.gallery_list = QListWidget()
        self.gallery_list.setViewMode(QListWidget.IconMode)
        self.gallery_list.setIconSize(QSize(240, 135))
        self.gallery_list.setGridSize(QSize(262, 175))
        self.gallery_list.setResizeMode(QListWidget.Adjust)
        self.gallery_list.setMovement(QListWidget.Static)
        self.gallery_list.setSpacing(6)
        self.gallery_list.setWordWrap(True)
        self.gallery_list.setDragDropMode(QListWidget.NoDragDrop)
        self.gallery_list.itemDoubleClicked.connect(
            lambda it: self.apply_wallpaper(it.data(Qt.UserRole)))
        self.gallery_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.gallery_list.customContextMenuRequested.connect(self.gallery_menu)
        lay.addWidget(self.gallery_list, 1)
        return w

    def refresh_gallery(self):
        self.gallery_list.clear()
        only_fav = self.fav_only_cb.isChecked()
        shown = 0
        for item in self.store.gallery:
            if only_fav and not item.get("favorite"):
                continue
            thumb = GALLERY_DIR / item.get("thumb", item["file"])
            if not thumb.exists():
                thumb = GALLERY_DIR / item["file"]
            caption = (("❤ " if item.get("favorite") else "")
                       + ("📁 " if item.get("source") == "own" else "")
                       + item["prompt"][:40])
            li = QListWidgetItem(QIcon(str(thumb)), caption)
            tip = f"{item['prompt']}\nСтиль: {item.get('style', '')}\n{item['created']}"
            if item.get("model"):
                tip += f"\nНейросеть: {item['model']}"
            if isinstance(item.get("cost"), (int, float)):
                tip += f"   ·   цена: ${item['cost']:.4f}"
            if item.get("final_prompt") and item["final_prompt"] != item["prompt"]:
                tip += f"\n\nЗапрос для нейросети:\n{item['final_prompt']}"
            li.setToolTip(tip)
            li.setData(Qt.UserRole, item)
            self.gallery_list.addItem(li)
            shown += 1
        total = len(self.store.gallery)
        favs = sum(1 for g in self.store.gallery if g.get("favorite"))
        self.gallery_info.setText(f"Всего обоев: {total}   ❤ избранных: {favs}")

    def gallery_menu(self, pos):
        li = self.gallery_list.itemAt(pos)
        if not li:
            return
        item = li.data(Qt.UserRole)
        menu = QMenu(self)
        a_set = menu.addAction("🖥 Поставить на рабочий стол")
        a_fav = menu.addAction("💔 Убрать из избранного" if item.get("favorite") else "❤ В избранное")
        a_edit = menu.addAction("✏ Доработать эту картинку…")
        a_zoom = menu.addAction("🔍 Отдалить (дорисовать края)…")
        a_frame = menu.addAction("🔲 Рамка для этой картинки…")
        a_again = None
        if item.get("source") != "own":
            a_again = menu.addAction("✨ Создать похожие (тот же запрос)")
        menu.addSeparator()
        a_export = menu.addAction("💾 Сохранить копию в папку…")
        a_del = menu.addAction("🗑 Удалить")
        iconize_menu(menu)
        chosen = menu.exec(self.gallery_list.mapToGlobal(pos))
        if chosen == a_set:
            self.apply_wallpaper(item)
        elif chosen == a_fav:
            self.toggle_favorite(item)
        elif a_again is not None and chosen == a_again:
            self.prompt_edit.setPlainText(item["prompt"])
            for b in self.style_group.buttons():
                b.setChecked(b.property("key") == item.get("style"))
            self.tabs.setCurrentIndex(0)
        elif chosen == a_frame:
            self.frame_for(item)
        elif chosen == a_zoom:
            self.start_outpaint(item)
        elif chosen == a_edit:
            self.edit_from_gallery(item)
        elif chosen == a_export:
            self.export_image(item)
        elif chosen == a_del:
            if QMessageBox.question(self, APP_NAME, "Удалить эти обои из галереи?") == QMessageBox.Yes:
                self.store.remove_image(item)
                self.refresh_gallery()

    def export_image(self, item):
        import shutil
        default = str(Path.home() / "Desktop" / f"DreamDesk_{item['file']}")
        target, _ = QFileDialog.getSaveFileName(self, "Сохранить копию", default, "JPEG (*.jpg)")
        if target:
            shutil.copy2(GALLERY_DIR / item["file"], target)
            QMessageBox.information(self, APP_NAME, f"Сохранено:\n{target}")

    def import_files(self, paths):
        added, failed = 0, 0
        for path in paths:
            try:
                self.store.add_image(import_image(path, screen_size()))
                added += 1
            except Exception:
                failed += 1
        self.refresh_gallery()
        msg = f"Добавлено картинок: {added}."
        if failed:
            msg += f" Не удалось открыть: {failed}."
        self.gallery_info.setText(self.gallery_info.text() + "   ·   " + msg)
        return added

    def add_own_images(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Выберите свои картинки", str(Path.home() / "Pictures"), IMAGE_FILTER)
        if paths:
            self.import_files(paths)

    def add_current_wallpaper(self):
        path = current_wallpaper_path()
        if not path:
            QMessageBox.information(self, APP_NAME,
                                    "Не удалось найти текущие обои рабочего стола.\n"
                                    "Добавьте картинку кнопкой «Добавить свои».")
            return
        if path.parent == GALLERY_DIR:
            QMessageBox.information(self, APP_NAME, "Эти обои уже есть в галерее DreamDesk 🙂")
            return
        if self.import_files([path]):
            self.cfg["current_file"] = self.store.gallery[0]["file"]
            self.store.save_config()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        paths = [p for p in paths if Path(p).suffix.lower() in IMAGE_EXT and os.path.isfile(p)]
        if paths and self.tabs.currentIndex() == 0:
            self.add_refs(paths)
        elif paths:
            self.import_files(paths)
            self.tabs.setCurrentIndex(1)

    def toggle_favorite(self, item):
        for g in self.store.gallery:
            if g["file"] == item["file"]:
                g["favorite"] = not g.get("favorite")
                item["favorite"] = g["favorite"]
        self.store.save_gallery()
        self.refresh_gallery()

    # ------------------------------------------------ вкладка «Карусель»
    def build_carousel_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(20, 20, 20, 20)
        title = QLabel("Карусель — обои меняются сами")
        title.setObjectName("title")
        lay.addWidget(title)

        form = QFormLayout()
        form.setVerticalSpacing(12)

        self.car_enabled = QCheckBox("Включить карусель")
        self.car_enabled.setChecked(self.cfg["carousel_enabled"])
        self.car_enabled.toggled.connect(self.on_carousel_toggle)
        form.addRow(self.car_enabled)

        every = QHBoxLayout()
        self.car_value = QSpinBox()
        self.car_value.setRange(1, 365)
        self.car_value.setValue(int(self.cfg["interval_value"]))
        self.car_value.valueChanged.connect(lambda v: self.set_cfg("interval_value", v, True))
        self.car_unit = QComboBox()
        for u in UNITS:
            self.car_unit.addItem(u, u)
        self.car_unit.setCurrentIndex(max(0, self.car_unit.findData(self.cfg["interval_unit"])))
        self.car_unit.currentIndexChanged.connect(
            lambda i: self.set_cfg("interval_unit", self.car_unit.itemData(i), True))
        every.addWidget(self.car_value)
        every.addWidget(self.car_unit)
        every.addStretch()
        form.addRow("Менять каждые:", every)

        self.car_source = QComboBox()
        for key, label in SOURCES.items():
            self.car_source.addItem(label, key)
        self.car_source.setCurrentIndex(list(SOURCES).index(self.cfg["source"]))
        self.car_source.currentIndexChanged.connect(self.on_source_changed)
        form.addRow("Откуда брать:", self.car_source)

        self.car_order = QComboBox()
        self.car_order.addItem("В случайном порядке", "random")
        self.car_order.addItem("По очереди", "sequence")
        self.car_order.setCurrentIndex(0 if self.cfg["order"] == "random" else 1)
        self.car_order.currentIndexChanged.connect(
            lambda i: self.set_cfg("order", self.car_order.itemData(i)))
        form.addRow("Порядок:", self.car_order)

        self.car_theme = QLineEdit(self.cfg["theme"])
        self.car_theme.setPlaceholderText("Например: зимняя сказка, горы, уютный дом")
        self.car_theme.textChanged.connect(lambda v: self.set_cfg("theme", v))
        form.addRow("Тема для новых:", self.car_theme)

        self.car_style = QComboBox()
        for st in STYLES:
            self.car_style.addItem(st, st)
        self.car_style.setCurrentIndex(max(0, self.car_style.findData(self.cfg["theme_style"])))
        self.car_style.currentIndexChanged.connect(
            lambda i: self.set_cfg("theme_style", self.car_style.itemData(i)))
        form.addRow("Стиль для новых:", self.car_style)
        lay.addLayout(form)

        self.car_status = QLabel("")
        self.car_status.setObjectName("card")
        self.car_status.setWordWrap(True)
        lay.addWidget(self.car_status)

        now_btn = QPushButton("⏭ Сменить обои сейчас")
        now_btn.clicked.connect(lambda: self.carousel_change(manual=True))
        lay.addWidget(now_btn, 0, Qt.AlignLeft)

        hint = QLabel("Чтобы карусель работала, DreamDesk должен быть запущен — он тихо "
                      "живёт значком возле часов. Включите автозапуск в настройках. "
                      "Если компьютер был выключен в момент смены, обои сменятся сразу после включения.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        lay.addStretch()
        self.on_source_changed(self.car_source.currentIndex(), save=False)
        return w

    def on_source_changed(self, index, save=True):
        source = self.car_source.itemData(index)
        if save:
            self.set_cfg("source", source)
        uses_theme = source in ("generate", "mixed")
        self.car_theme.setEnabled(uses_theme)
        self.car_style.setEnabled(uses_theme)
        self.car_order.setEnabled(not uses_theme)

    def on_carousel_toggle(self, enabled):
        self.cfg["carousel_enabled"] = enabled
        if enabled and not self.cfg.get("last_change"):
            self.cfg["last_change"] = datetime.now().isoformat(timespec="seconds")
        self.store.save_config()
        self.update_carousel_status()
        self.tray_pause.setText("⏸ Пауза карусели" if enabled else "▶ Включить карусель")

    def interval(self):
        return timedelta(hours=int(self.cfg["interval_value"]) * UNITS.get(self.cfg["interval_unit"], 24))

    def next_change(self):
        last = self.cfg.get("last_change")
        if not last:
            return datetime.now()
        try:
            return datetime.fromisoformat(last) + self.interval()
        except ValueError:
            return datetime.now()

    def update_carousel_status(self):
        if not self.cfg["carousel_enabled"]:
            self.car_status.setText("Карусель выключена.")
            return
        nxt = self.next_change()
        self.car_status.setText(
            f"Карусель включена ✅\nСледующая смена обоев: {nxt.strftime(t('%d.%m.%Y в %H:%M'))}")

    def carousel_tick(self):
        if self.cfg["carousel_enabled"] and datetime.now() >= self.next_change():
            self.carousel_change()

    def carousel_change(self, manual=False):
        source = self.cfg["source"]
        if source in ("generate", "mixed"):
            theme = self.cfg["theme"].strip()
            if not theme:
                if source == "mixed" and self.change_from_gallery(any_image=True):
                    return
                self.car_status.setText("Укажите тему для новых обоев.")
                return
            if not self.money_ok(self.cfg.get("runware_model"), silent=True):
                # дорого, неизвестная цена или лимит — карусель не тратит деньги, берёт из галереи
                log("Карусель: новая картинка не создана (лимит/цена), беру из галереи")
                if not self.change_from_gallery(any_image=True):
                    self.car_status.setText("Лимит трат или дорогая модель — новые обои не созданы.")
                return
            self.mark_changed()
            self.start_generation(theme, self.cfg["theme_style"], from_carousel=True)
            return
        if not self.change_from_gallery():
            msg = ("В избранном пока пусто — отметьте ❤ понравившиеся обои."
                   if source == "favorites" else "В галерее пока нет обоев — создайте первые.")
            if manual:
                self.car_status.setText(msg)

    def change_from_gallery(self, any_image=False):
        pool = self.store.gallery
        if self.cfg["source"] == "favorites" and not any_image:
            pool = [g for g in pool if g.get("favorite")]
        if not pool:
            return False
        if self.cfg["order"] == "sequence":
            ordered = list(reversed(pool))  # от старых к новым
            idx = int(self.cfg.get("seq_index", 0)) % len(ordered)
            item = ordered[idx]
            self.cfg["seq_index"] = idx + 1
        else:
            current = self.cfg.get("current_file")
            choices = [g for g in pool if g["file"] != current] or pool
            item = random.choice(choices)
        self.apply_wallpaper(item, from_carousel=True)
        return True

    def mark_changed(self):
        self.cfg["last_change"] = datetime.now().isoformat(timespec="seconds")
        self.store.save_config()
        self.update_carousel_status()

    # ------------------------------------------------ вкладка «Настройки»
    def build_settings_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(20, 20, 20, 20)
        title = QLabel("Настройки")
        title.setObjectName("title")
        lay.addWidget(title)

        form = QFormLayout()
        form.setVerticalSpacing(12)
        form.addRow(section("Облако — Runware"))
        self.runware_edit = QLineEdit(self.cfg["runware_key"])
        self.runware_edit.setEchoMode(QLineEdit.Password)
        self.runware_edit.setPlaceholderText("Обязательно — ключ с сайта runware.ai")
        form.addRow("Ключ Runware:", self.runware_edit)

        models_row = QHBoxLayout()
        find_btn = QPushButton("📚 Каталог моделей Runware")
        find_btn.clicked.connect(self.open_model_search)
        models_row.addWidget(find_btn)
        self.add_id_edit = QLineEdit()
        self.add_id_edit.setPlaceholderText("или вставьте ID модели, например google:4@3")
        models_row.addWidget(self.add_id_edit, 1)
        add_id_btn = QPushButton("➕ Добавить")
        add_id_btn.clicked.connect(self.add_model_by_id)
        models_row.addWidget(add_id_btn)
        form.addRow("Модели:", models_row)
        models_hint = QLabel("Добавленные модели появляются со ⭐ в списке «Нейросеть» на вкладке «Создать». "
                             "Каталог моделей с описаниями: runware.ai/models")
        models_hint.setObjectName("hint")
        models_hint.setWordWrap(True)
        form.addRow("", models_hint)

        comfy_row = QHBoxLayout()
        self.comfy_edit = QLineEdit(self.cfg.get("comfy_url", "http://127.0.0.1:8188"))
        self.comfy_edit.setPlaceholderText("Адрес ComfyUI, обычно http://127.0.0.1:8188")
        comfy_row.addWidget(self.comfy_edit, 1)
        comfy_btn = QPushButton("🔌 Подключить ComfyUI")
        comfy_btn.clicked.connect(self.connect_comfy)
        comfy_row.addWidget(comfy_btn)
        form.addRow(section("На своём компьютере — ComfyUI"))
        form.addRow("Адрес ComfyUI:", comfy_row)
        wf_row = QHBoxLayout()
        self.comfy_wf_edit = QLineEdit(self.cfg.get("comfy_workflow", ""))
        self.comfy_wf_edit.setPlaceholderText("Необязательно: свой workflow ComfyUI (API JSON с %PROMPT% %WIDTH% %HEIGHT% %SEED%)")
        wf_row.addWidget(self.comfy_wf_edit, 1)
        wf_btn = QPushButton("📂")
        wf_btn.setFixedWidth(44)
        wf_btn.clicked.connect(lambda: self.comfy_wf_edit.setText(
            QFileDialog.getOpenFileName(self, "Workflow ComfyUI", "", "JSON (*.json)")[0] or self.comfy_wf_edit.text()))
        wf_row.addWidget(wf_btn)
        form.addRow("", wf_row)
        self.comfy_status = QLabel("Рисуйте бесплатно и без интернета на своей видеокарте через ComfyUI. "
                                   "Запустите ComfyUI и нажмите «Подключить» — его модели появятся в списке «Нейросеть».")
        self.comfy_status.setObjectName("hint")
        self.comfy_status.setWordWrap(True)
        form.addRow("", self.comfy_status)

        self.claude_edit = QLineEdit(self.cfg["claude_key"])
        self.claude_edit.setEchoMode(QLineEdit.Password)
        self.claude_edit.setPlaceholderText("Необязательно — для перевода и улучшения запросов")
        form.addRow(section("Перевод и улучшение запросов"))
        form.addRow("Ключ Claude:", self.claude_edit)

        self.stt_combo = QComboBox()
        self.stt_combo.addItem(qicon("monitor"), "На компьютере — бесплатно, работает без интернета", "local")
        self.stt_combo.addItem(qicon("cloud-outline"), "ElevenLabs — нужен ключ и интернет", "elevenlabs")
        self.stt_combo.setCurrentIndex(self.stt_combo.findData(self.cfg.get("stt_mode", "local")))
        form.addRow(section("Голосовой ввод"))
        form.addRow("Распознавание:", self.stt_combo)
        self.whisper_combo = QComboBox()
        for size, label in WHISPER_SIZES.items():
            self.whisper_combo.addItem(label, size)
        self.whisper_combo.setCurrentIndex(self.whisper_combo.findData(self.cfg.get("whisper_size", "small")))
        form.addRow("Модель на компьютере:", self.whisper_combo)
        stt_hint = QLabel("Модель на компьютере скачивается один раз при первом использовании, "
                          "дальше распознавание работает даже без интернета.")
        stt_hint.setObjectName("hint")
        stt_hint.setWordWrap(True)
        form.addRow("", stt_hint)
        self.stt_combo.currentIndexChanged.connect(
            lambda _: self.whisper_combo.setEnabled(self.stt_combo.currentData() == "local"))
        self.whisper_combo.setEnabled(self.stt_combo.currentData() == "local")

        mic_row = QHBoxLayout()
        self.mic_combo = QComboBox()
        mic_row.addWidget(self.mic_combo, 1)
        test_mic = QPushButton("🎙 Проверить")
        test_mic.clicked.connect(self.test_microphone)
        mic_row.addWidget(test_mic)
        form.addRow("Микрофон:", mic_row)
        self.mic_test_label = QLabel("")
        self.mic_test_label.setObjectName("hint")
        form.addRow("", self.mic_test_label)
        self.fill_mic_combo()
        self.lang_combo = QComboBox()
        for code, label in SPEECH_LANGS.items():
            self.lang_combo.addItem(label, code)
        self.lang_combo.setCurrentIndex(max(0, self.lang_combo.findData(self.cfg.get("speech_lang", ""))))
        form.addRow("Язык речи:", self.lang_combo)

        self.eleven_edit = QLineEdit(self.cfg.get("elevenlabs_key", ""))
        self.eleven_edit.setEchoMode(QLineEdit.Password)
        self.eleven_edit.setPlaceholderText("Нужен, только если выбран голосовой ввод через ElevenLabs")
        form.addRow("Ключ ElevenLabs:", self.eleven_edit)

        form.addRow(section("Деньги"))
        self.confirm_spin = QComboBox()
        for label, v in (("дороже $0.03", 0.03), ("дороже $0.05 (рекомендую)", 0.05),
                         ("дороже $0.10", 0.10), ("дороже $0.25", 0.25), ("никогда не спрашивать", 0.0)):
            self.confirm_spin.addItem(label, v)
        self.confirm_spin.setCurrentIndex(max(0, self.confirm_spin.findData(self.cfg.get("confirm_above", 0.05))))
        form.addRow("Спрашивать, если картинка:", self.confirm_spin)
        limit_row = QHBoxLayout()
        self.limit_spin = QComboBox()
        for v in (1, 2, 3, 5, 10, 20, 50, 0):
            self.limit_spin.addItem("без лимита" if v == 0 else f"${v} в месяц", float(v))
        idx = self.limit_spin.findData(float(self.cfg.get("month_limit", 3.0)))
        if idx < 0:
            self.limit_spin.addItem(f"${self.cfg.get('month_limit')} в месяц", float(self.cfg.get("month_limit")))
            idx = self.limit_spin.count() - 1
        self.limit_spin.setCurrentIndex(idx)
        limit_row.addWidget(self.limit_spin)
        self.limit_info = QLabel("")
        self.limit_info.setObjectName("hint")
        limit_row.addWidget(self.limit_info, 1)
        form.addRow("Лимит трат:", limit_row)

        form.addRow(section("Система"))
        self.lang_ui = QComboBox()
        self.lang_ui.addItem("Как в Windows", "")
        for code, label in i18n.LANGS.items():
            self.lang_ui.addItem(label, code)
        self.lang_ui.setCurrentIndex(max(0, self.lang_ui.findData(self.cfg.get("ui_lang", ""))))
        form.addRow("Язык интерфейса:", self.lang_ui)
        self.debug_cb = QCheckBox("Вести журнал для поиска ошибок (вместе с последней записью голоса)")
        self.debug_cb.setChecked(self.cfg.get("debug_log", False))
        form.addRow(self.debug_cb)

        self.autostart_cb = QCheckBox("Запускать DreamDesk вместе с Windows (нужно для карусели)")
        self.autostart_cb.setChecked(self.cfg["autostart"])
        form.addRow(self.autostart_cb)
        lay.addLayout(form)

        self.save_btn = QPushButton("💾 Сохранить настройки")
        self.save_btn.setMinimumWidth(260)
        self.save_btn.clicked.connect(self.save_settings)
        lay.addWidget(self.save_btn, 0, Qt.AlignLeft)

        self.settings_status = QLabel("")
        self.settings_status.setWordWrap(True)
        lay.addWidget(self.settings_status)

        self.keys_status = QLabel("")
        self.keys_status.setObjectName("card")
        lay.addWidget(self.keys_status)
        self.update_keys_status()

        about = QLabel(f"{APP_NAME} {APP_VERSION}\nОбои и настройки хранятся здесь:\n{DATA_DIR}")
        about.setObjectName("hint")
        about.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addStretch()
        lay.addWidget(about)
        return w

    def save_settings(self):
        self.save_btn.setEnabled(False)
        self.save_btn.setText("Сохраняю…")
        QApplication.processEvents()
        self.cfg["runware_key"] = self.runware_edit.text().strip()
        self.cfg["claude_key"] = self.claude_edit.text().strip()
        self.cfg["elevenlabs_key"] = self.eleven_edit.text().strip()
        self.cfg["stt_mode"] = self.stt_combo.currentData()
        self.cfg["mic_name"] = self.mic_combo.currentData() or ""
        self.cfg["speech_lang"] = self.lang_combo.currentData() or ""
        self.cfg["whisper_size"] = self.whisper_combo.currentData()
        self.cfg["autostart"] = self.autostart_cb.isChecked()
        self.cfg["comfy_url"] = self.comfy_edit.text().strip() or "http://127.0.0.1:8188"
        self.cfg["comfy_workflow"] = self.comfy_wf_edit.text().strip()
        self.cfg["confirm_above"] = self.confirm_spin.currentData()
        self.cfg["month_limit"] = self.limit_spin.currentData()
        self.cfg["debug_log"] = self.debug_cb.isChecked()
        lang_changed = (self.lang_ui.currentData() or "") != (self.cfg.get("ui_lang") or "")
        self.cfg["ui_lang"] = self.lang_ui.currentData() or ""
        if lang_changed:
            QTimer.singleShot(900, self.ask_restart)
        DEBUG["on"] = self.cfg["debug_log"]
        if not DEBUG["on"]:
            for f in (LAST_VOICE, LOG_DIR / "last_outpaint_raw.jpg"):
                try:
                    f.unlink()
                except Exception:
                    pass
        self.fill_model_combo()
        problem = ""
        try:
            set_autostart(self.cfg["autostart"])
        except Exception as e:
            problem = f"Автозапуск настроить не удалось: {e}"
        try:
            self.store.save_config()
        except Exception as e:
            problem = f"Не удалось сохранить: {e}"
        self.update_keys_status()
        QTimer.singleShot(500, lambda: self.finish_save(problem))

    def fill_mic_combo(self):
        self.mic_combo.clear()
        self.mic_combo.addItem("Микрофон Windows по умолчанию", "")
        try:
            for name, _idx in list_microphones():
                self.mic_combo.addItem(name, name)
        except Exception as e:
            self.mic_test_label.setText(f"Не удалось получить список микрофонов: {e}")
        self.mic_combo.setCurrentIndex(max(0, self.mic_combo.findData(self.cfg.get("mic_name", ""))))

    def test_microphone(self):
        """Пишем 3 секунды и показываем громкость."""
        rec = Recorder()
        try:
            rec.start(self.mic_combo.currentData() or "")
        except Exception as e:
            self.mic_test_label.setText(f"⚠ Микрофон не включился: {e}")
            return
        self.mic_test_label.setText("Скажите что-нибудь… 3 секунды")
        ticks = {"n": 0, "peak": 0.0}
        timer = QTimer(self)

        def tick():
            ticks["n"] += 1
            bars = min(10, int(rec.level * 25 + 0.5))
            self.mic_test_label.setText(f"Скажите что-нибудь…   {'▮' * bars}{'▯' * (10 - bars)}")
            if ticks["n"] >= 15:
                timer.stop()
                rec.stop()
                if rec.peak < 0.01:
                    self.mic_test_label.setText(f"⚠ «{rec.device_name}» не слышит звук — выберите другой микрофон.")
                else:
                    self.mic_test_label.setText(f"✅ «{rec.device_name}» слышит вас. Не забудьте сохранить настройки.")
        timer.timeout.connect(tick)
        timer.start(200)

    def connect_comfy(self):
        self.cfg["comfy_url"] = self.comfy_edit.text().strip() or "http://127.0.0.1:8188"
        self.comfy_status.setText("Подключаюсь к ComfyUI…")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QApplication.processEvents()
        try:
            names = comfy_checkpoints(self.cfg)
        except Exception as e:
            self.comfy_status.setText(f"⚠ {e}")
            return
        finally:
            QApplication.restoreOverrideCursor()
        if not names:
            self.comfy_status.setText("ComfyUI отвечает, но моделей в нём нет. Положите модель (.safetensors) "
                                      "в папку ComfyUI/models/checkpoints и нажмите ещё раз.")
            return
        mine = self.cfg.setdefault("my_models", [])
        mine[:] = [m for m in mine if not is_comfy(m["air"])]
        for n in names:
            mine.append({"air": COMFY_PREFIX + n, "name": f"🖥 {Path(n).stem} (на компьютере)", "price": ""})
        self.store.save_config()
        self.fill_model_combo()
        self.comfy_status.setText(f"✅ ComfyUI подключён. Моделей: {len(names)} — они в списке «Нейросеть» "
                                  "со значком 🖥. Рисуют бесплатно и без интернета.")

    def add_my_model(self, air, name=None):
        air = air.strip()
        if not air:
            return
        mine = self.cfg.setdefault("my_models", [])
        if air not in [m["air"] for m in mine] and air not in [m["air"] for m in MODEL_CATALOG]:
            mine.append({"air": air, "name": name or air, "price": ""})
        self.cfg["runware_model"] = air
        self.store.save_config()
        self.fill_model_combo()

    def add_model_by_id(self):
        air = self.add_id_edit.text().strip()
        if air:
            self.add_my_model(air)
            self.add_id_edit.clear()
            QMessageBox.information(self, APP_NAME, f"Модель {air} добавлена и выбрана.")

    def open_model_search(self):
        key = self.runware_edit.text().strip() or self.cfg["runware_key"]
        if not key:
            QMessageBox.warning(self, APP_NAME, "Сначала вставьте ключ Runware.")
            return
        dlg = ModelSearchDialog(self, key, [m["air"] for m in self.all_models()])
        if dlg.exec() and dlg.chosen:
            for m in dlg.chosen:
                self.add_my_model(m["air"], m["name"])
            names = "\n".join(f"• {m['name']}" for m in dlg.chosen)
            QMessageBox.information(self, APP_NAME, f"Добавлено в список «Нейросеть»:\n{names}")

    def finish_save(self, problem):
        if problem:
            self.save_btn.setText("Ошибка")
            self.settings_status.setText(problem)
        else:
            self.save_btn.setText("Сохранено")
            self.save_btn.setIcon(qicon("check", "white"))
            self.save_btn.setObjectName("ok")
            self.save_btn.style().unpolish(self.save_btn)
            self.save_btn.style().polish(self.save_btn)
            self.settings_status.setText("")
        def reset():
            self.save_btn.setText("Сохранить настройки")
            self.save_btn.setIcon(qicon("content-save-outline"))
            self.save_btn.setObjectName("")
            self.save_btn.style().unpolish(self.save_btn)
            self.save_btn.style().polish(self.save_btn)
            self.save_btn.setEnabled(True)
        QTimer.singleShot(2500, reset)

    def update_keys_status(self):
        if hasattr(self, "limit_info"):
            self.limit_info.setText(f"В этом месяце потрачено: {fmt_money(spent_this_month(self.cfg))}")
        safe = ("🔒 Ключи хранятся в защищённом хранилище Windows (Диспетчер учётных данных)."
                if self.store.keyring else "⚠ Защищённое хранилище недоступно — ключи хранятся в файле настроек.")
        def show(key):
            return f"✅ сохранён (…{key[-4:]})" if len(key) >= 8 else ("✅ сохранён" if key else "❌ не указан")
        self.keys_status.setText(
            f"🔑 Ключ Runware: {show(self.cfg['runware_key'])}\n"
            f"🔑 Ключ Claude: {show(self.cfg['claude_key'])}"
            + ("" if self.cfg["claude_key"] else "  — без него для FLUX пишите по-английски")
            + ("\n🎤 Голос: распознаётся на компьютере, бесплатно"
               if self.cfg.get("stt_mode", "local") == "local"
               else f"\n🎤 Голос через ElevenLabs, ключ: {show(self.cfg.get('elevenlabs_key', ''))}")
            + f"\n{safe}")

    # ------------------------------------------------ общее
    def set_cfg(self, key, value, refresh_status=False):
        self.cfg[key] = value
        self.store.save_config()
        if refresh_status:
            self.update_carousel_status()

    def apply_wallpaper(self, item, from_carousel=False):
        path = GALLERY_DIR / item["file"]
        if not path.exists():
            self.status_label.setText("Файл не найден.")
            return
        set_wallpaper(self.framed_path(path))
        self.cfg["current_file"] = item["file"]
        if from_carousel:
            self.mark_changed()
        else:
            self.store.save_config()

    def framed_path(self, path):
        """Если включена рамка — готовит копию обоев с рамкой (оригинал не трогаем)."""
        if not self.cfg.get("frame_enabled"):
            return path
        try:
            with Image.open(path) as im:
                framed = apply_frame(ImageOps.fit(im.convert("RGB"), screen_size(), Image.LANCZOS), self.cfg)
            # чередуем два имени, чтобы Windows точно обновил картинку
            n = 1 - int(self.cfg.get("frame_slot", 0))
            self.cfg["frame_slot"] = n
            target = DATA_DIR / f"wallpaper_framed_{n}.jpg"
            framed.save(target, quality=95)
            return target
        except Exception as e:
            log(f"Рамка не наложилась: {e}")
            return path

    # ------------------------------------------------ вкладка «Рамка»
    def build_frame_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(20, 20, 20, 20)
        title = QLabel("Рамка под значками рабочего стола")
        title.setObjectName("title")
        lay.addWidget(title)
        hint = QLabel("Полупрозрачная полоса по краям экрана — там, где стоят папки и ярлыки. "
                      "Подписи значков на ней читаются лучше. Сами обои в галерее не меняются.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        form = QFormLayout()
        form.setVerticalSpacing(12)
        self.fr_enabled = QCheckBox("Включить рамку")
        self.fr_enabled.setChecked(self.cfg.get("frame_enabled", False))
        form.addRow(self.fr_enabled)

        colors = QHBoxLayout()
        self.fr_color_group = QButtonGroup(self)
        for name, code in FRAME_COLORS.items():
            b = QPushButton(name)
            b.setCheckable(True)
            b.setProperty("code", code)
            b.setChecked(code.lower() == self.cfg.get("frame_color", "").lower())
            self.fr_color_group.addButton(b)
            colors.addWidget(b)
        other = QPushButton("🎨 Свой цвет…")
        other.clicked.connect(self.pick_frame_color)
        colors.addWidget(other)
        colors.addStretch()
        form.addRow("Цвет:", colors)

        def slider(lo, hi, value):
            sl = QSlider(Qt.Horizontal)
            sl.setRange(lo, hi)
            sl.setValue(int(value))
            return sl
        self.fr_sides = {}
        for key, label, hi in (("frame_left", "Слева", 35), ("frame_right", "Справа", 35),
                               ("frame_top", "Сверху", 40), ("frame_bottom", "Снизу", 40)):
            row = QHBoxLayout()
            sl = slider(0, hi, self.cfg.get(key, 8))
            value = QLabel(f"{sl.value()}%")
            value.setFixedWidth(44)
            sl.valueChanged.connect(lambda v, lab=value: lab.setText(f"{v}%"))
            row.addWidget(sl, 1)
            row.addWidget(value)
            form.addRow(f"{label}:", row)
            self.fr_sides[key] = sl
        same = QPushButton("↔ Все стороны как «Слева»")
        same.clicked.connect(lambda: [sl.setValue(self.fr_sides["frame_left"].value())
                                      for k, sl in self.fr_sides.items() if k != "frame_left"])
        auto = QPushButton("🎯 Подобрать по моим значкам")
        auto.setToolTip("Программа сама выставит ширину каждой стороны так, чтобы закрыть все значки")
        auto.clicked.connect(self.auto_fit_frame)
        refresh = QPushButton("🔄 Обновить значки")
        refresh.setToolTip("Если вы переставили значки на рабочем столе")
        refresh.clicked.connect(lambda: self.load_icon_rects(force=True))
        btns = QHBoxLayout()
        for b in (auto, same, refresh):
            btns.addWidget(b)
        btns.addStretch()
        form.addRow("", btns)
        self.icon_rects = None
        self.fr_opacity = slider(10, 90, self.cfg.get("frame_opacity", 45))
        form.addRow("Прозрачность:", self.fr_opacity)
        self.fr_blur = QCheckBox("Размыть картинку под рамкой (эффект матового стекла)")
        self.fr_blur.setChecked(self.cfg.get("frame_blur", True))
        form.addRow(self.fr_blur)
        self.fr_line = QCheckBox("Тонкая светлая линия по краю рамки")
        self.fr_line.setChecked(self.cfg.get("frame_line", True))
        form.addRow(self.fr_line)
        lay.addLayout(form)

        pick_row = QHBoxLayout()
        self.fr_pic_label = QLabel("")
        self.fr_pic_label.setObjectName("hint")
        pick_btn = QPushButton("🖼 Выбрать другую картинку…")
        pick_btn.clicked.connect(self.pick_frame_picture)
        pick_row.addWidget(pick_btn)
        pick_row.addWidget(self.fr_pic_label, 1)
        lay.addLayout(pick_row)
        self.fr_file = None  # какая картинка в предпросмотре (по умолчанию — текущие обои)

        self.fr_preview = QLabel("Здесь будет предпросмотр текущих обоев с рамкой")
        self.fr_preview.setAlignment(Qt.AlignCenter)
        self.fr_preview.setMinimumHeight(260)
        self.fr_preview.setObjectName("preview")
        lay.addWidget(self.fr_preview, 1)

        apply_btn = QPushButton("✅ Применить к рабочему столу")
        apply_btn.setObjectName("primary")
        apply_btn.clicked.connect(self.apply_frame_now)
        lay.addWidget(apply_btn)

        self.fr_timer = QTimer(self)
        self.fr_timer.setSingleShot(True)
        self.fr_timer.timeout.connect(self.update_frame_preview)
        for sig in (self.fr_enabled.toggled, self.fr_blur.toggled, self.fr_line.toggled,
                    *[sl.valueChanged for sl in self.fr_sides.values()], self.fr_opacity.valueChanged,
                    self.fr_color_group.buttonClicked):
            sig.connect(lambda *_: self.on_frame_changed())
        return w

    # ------------------------------------------------ вкладка «Сравнить»
    def build_compare_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(20, 20, 20, 20)
        title = QLabel("Сравнить нейросети на одном запросе")
        title.setObjectName("title")
        lay.addWidget(title)
        hint = QLabel("Отметьте 2–6 моделей — каждая нарисует картинку по одному и тому же запросу. "
                      "Под каждой будет цена и время. Все картинки попадут в галерею.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.cmp_prompt = QTextEdit()
        self.cmp_prompt.setFixedHeight(70)
        self.cmp_prompt.setPlaceholderText("Например: тропический остров на закате, дом у моря с пирсом")
        lay.addWidget(self.cmp_prompt)
        row = QHBoxLayout()
        self.cmp_models = QListWidget()
        self.cmp_models.setFixedWidth(430)
        self.cmp_models.setWordWrap(True)
        self.cmp_models.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.cmp_models.setSpacing(3)
        row.addWidget(self.cmp_models)
        self.cmp_results = QListWidget()
        self.cmp_results.setViewMode(QListWidget.IconMode)
        self.cmp_results.setIconSize(QSize(300, 170))
        self.cmp_results.setGridSize(QSize(320, 240))
        self.cmp_results.setResizeMode(QListWidget.Adjust)
        self.cmp_results.setMovement(QListWidget.Static)
        self.cmp_results.setWordWrap(True)
        self.cmp_results.itemDoubleClicked.connect(lambda li: self.apply_wallpaper(li.data(Qt.UserRole)))
        self.cmp_results.setToolTip("Двойной щелчок — поставить на рабочий стол")
        row.addWidget(self.cmp_results, 1)
        lay.addLayout(row, 1)
        self.cmp_status = QLabel("")
        self.cmp_status.setObjectName("hint")
        lay.addWidget(self.cmp_status)
        self.cmp_btn = QPushButton("⚖ Сравнить")
        self.cmp_btn.setObjectName("primary")
        self.cmp_btn.clicked.connect(self.run_compare)
        lay.addWidget(self.cmp_btn)
        self.cmp_worker = None
        self.fill_compare_models()
        return w

    def fill_compare_models(self):
        if not hasattr(self, "cmp_models"):
            return
        checked = {self.cmp_models.item(i).data(Qt.UserRole)
                   for i in range(self.cmp_models.count())
                   if self.cmp_models.item(i).checkState() == Qt.Checked}
        self.cmp_models.clear()
        for m in self.all_models():
            li = QListWidgetItem(f"{m['name']}\n{self.price_text(m)}")
            li.setData(Qt.UserRole, m["air"])
            li.setData(Qt.UserRole + 1, m["name"])
            li.setFlags(li.flags() | Qt.ItemIsUserCheckable)
            li.setCheckState(Qt.Checked if m["air"] in checked else Qt.Unchecked)
            self.cmp_models.addItem(li)

    def run_compare(self):
        if self.cmp_worker and self.cmp_worker.isRunning():
            return
        prompt = self.cmp_prompt.toPlainText().strip()
        models = [(self.cmp_models.item(i).data(Qt.UserRole), self.cmp_models.item(i).data(Qt.UserRole + 1))
                  for i in range(self.cmp_models.count())
                  if self.cmp_models.item(i).checkState() == Qt.Checked]
        if not prompt:
            self.cmp_status.setText("Напишите запрос.")
            return
        if len(models) < 2:
            self.cmp_status.setText("Отметьте хотя бы две модели слева.")
            return
        if not self.cfg.get("runware_key") and not all(is_comfy(a) for a, _ in models):
            self.cmp_status.setText("Сначала вставьте ключ Runware в Настройках.")
            return
        known = [estimate_cost(a, self.cfg) for a, _ in models[:6]]
        unknown = sum(1 for k in known if k is None)
        total = sum(k for k in known if k is not None)
        limit = float(self.cfg.get("month_limit", 0) or 0)
        spent = spent_this_month(self.cfg)
        if limit > 0 and spent + total > limit:
            QMessageBox.warning(self, APP_NAME, f"Не хватит месячного лимита: потрачено {fmt_money(spent)} "
                                f"из {fmt_money(limit)}, а сравнение стоит около {fmt_money(total)}.")
            return
        text = f"Сравнение {len(models[:6])} моделей обойдётся примерно в {fmt_money(total)}"
        if unknown:
            text += f" (плюс {unknown} с пока неизвестной ценой)"
        if QMessageBox.question(self, APP_NAME, text + ".\n\nНачать?") != QMessageBox.Yes:
            return
        self.cmp_results.clear()
        self.cmp_btn.setEnabled(False)
        self.cmp_worker = CompareWorker(prompt, models[:6], self.cfg, screen_size())
        self.cmp_worker.progress.connect(self.cmp_status.setText)
        self.cmp_worker.one_done.connect(self.on_compare_result)
        self.cmp_worker.one_failed.connect(
            lambda name, err: self.cmp_results.addItem(QListWidgetItem(f"❌ {name}\n{t(err[:80])}")))
        self.cmp_worker.all_done.connect(self.on_compare_done)
        self.cmp_worker.start()

    def on_compare_result(self, item):
        model = item.get("model")
        size_used = item.pop("size_used", None)
        if model and size_used:
            self.cfg.setdefault("model_sizes", {})[model] = size_used
        cost = item.get("cost")
        self.record_cost(model, cost)
        self.store.save_config()
        self.store.add_image(item)
        price = f"${cost:.4f}" if isinstance(cost, (int, float)) else "цена неизвестна"
        li = QListWidgetItem(QIcon(str(GALLERY_DIR / item["thumb"])),
                             t(f"{item.get('model_name', model)}\n{price} · {item.get('seconds', '?')} сек"))
        li.setData(Qt.UserRole, item)
        self.cmp_results.addItem(li)

    def on_compare_done(self):
        self.cmp_btn.setEnabled(True)
        self.cmp_status.setText("Готово. Двойной щелчок по картинке — поставить на рабочий стол. "
                                "Все картинки сохранены в галерее.")
        self.refresh_gallery()
        self.fill_model_combo()

    def pick_frame_color(self):
        color = QColorDialog.getColor(QColor(self.cfg.get("frame_color", "#6fa8dc")), self, "Цвет рамки")
        if color.isValid():
            for b in self.fr_color_group.buttons():
                b.setChecked(False)
            self.cfg["frame_color"] = color.name()
            self.on_frame_changed()

    def on_frame_changed(self):
        b = self.fr_color_group.checkedButton()
        if b is not None:
            self.cfg["frame_color"] = b.property("code")
        self.cfg["frame_enabled"] = self.fr_enabled.isChecked()
        for key, sl in self.fr_sides.items():
            self.cfg[key] = sl.value()
        self.cfg["frame_opacity"] = self.fr_opacity.value()
        self.cfg["frame_blur"] = self.fr_blur.isChecked()
        self.cfg["frame_line"] = self.fr_line.isChecked()
        self.store.save_config()
        self.fr_timer.start(150)

    def frame_item(self):
        name = self.fr_file or self.cfg.get("current_file")
        return next((g for g in self.store.gallery if g["file"] == name), None)

    def pick_frame_picture(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Какую картинку взять?")
        dlg.resize(820, 560)
        i18n.translate_tree(dlg)
        iconize(dlg)
        lay = QVBoxLayout(dlg)
        lst = QListWidget()
        lst.setViewMode(QListWidget.IconMode)
        lst.setIconSize(QSize(240, 135))
        lst.setGridSize(QSize(262, 175))
        lst.setResizeMode(QListWidget.Adjust)
        lst.setMovement(QListWidget.Static)
        for item in self.store.gallery:
            thumb = GALLERY_DIR / item.get("thumb", item["file"])
            li = QListWidgetItem(QIcon(str(thumb)), item["prompt"][:40])
            li.setData(Qt.UserRole, item)
            lst.addItem(li)
        lst.itemDoubleClicked.connect(lambda _: dlg.accept())
        lay.addWidget(lst, 1)
        ok = QPushButton("Выбрать")
        ok.setObjectName("primary")
        ok.clicked.connect(dlg.accept)
        lay.addWidget(ok)
        if dlg.exec() and lst.currentItem():
            self.frame_for(lst.currentItem().data(Qt.UserRole))

    def frame_for(self, item):
        """Открыть вкладку «Рамка» с этой картинкой."""
        self.fr_file = item["file"]
        self.tabs.setCurrentIndex(3)
        self.update_frame_preview()

    def update_frame_preview(self):
        item = self.frame_item()
        current = item["file"] if item else None
        path = GALLERY_DIR / current if current else None
        if item:
            on_desk = current == self.cfg.get("current_file")
            self.fr_pic_label.setText(("Сейчас на рабочем столе: " if on_desk else "Выбрана: ")
                                      + item["prompt"][:50])
        if not path or not path.exists():
            self.fr_preview.setText("Сначала поставьте какие-нибудь обои из галереи — тут появится предпросмотр.")
            return
        sw, sh = screen_size()
        with Image.open(path) as im:
            img = ImageOps.fit(im.convert("RGB"), (sw, sh), Image.LANCZOS)
        if self.cfg.get("frame_enabled"):
            img = apply_frame(img, self.cfg)
        img = draw_icon_marks(img, self.load_icon_rects(), (sw, sh))
        img.thumbnail((900, 500))
        import io
        buf = io.BytesIO()
        img.save(buf, "PNG")
        pm = QPixmap()
        pm.loadFromData(buf.getvalue())
        self.fr_preview.setPixmap(pm.scaled(self.fr_preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def load_icon_rects(self, force=False):
        if self.icon_rects is None or force:
            try:
                self.icon_rects = desktop_icon_rects()
                log(f"Значков на рабочем столе найдено: {len(self.icon_rects)}")
            except Exception as e:
                log(f"Не удалось узнать положение значков: {e}")
                self.icon_rects = []
            if force:
                self.update_frame_preview()
        return self.icon_rects

    def auto_fit_frame(self):
        rects = self.load_icon_rects(force=True)
        if not rects:
            QMessageBox.information(self, APP_NAME, "Не удалось определить, где стоят значки. "
                                    "Подберите ширину ползунками.")
            return
        for key, value in fit_frame_to_icons(rects, screen_size()).items():
            self.fr_sides[key].setValue(min(value, self.fr_sides[key].maximum()))
        if not self.fr_enabled.isChecked():
            self.fr_enabled.setChecked(True)

    def apply_frame_now(self):
        item = self.frame_item()
        if not item:
            QMessageBox.information(self, APP_NAME, "Сначала поставьте обои из галереи.")
            return
        self.apply_wallpaper(item)
        QMessageBox.information(self, APP_NAME, "Готово ✅" if self.cfg.get("frame_enabled")
                                else "Рамка выключена — обои поставлены без неё.")

    def build_tray(self):
        self.tray = QSystemTrayIcon(make_app_icon(), self)
        self.tray.setToolTip(APP_NAME)
        menu = QMenu()
        a_open = QAction("Открыть DreamDesk", self)
        a_open.triggered.connect(self.show_window)
        a_next = QAction("⏭ Следующие обои", self)
        a_next.triggered.connect(lambda: self.carousel_change(manual=True))
        self.tray_pause = QAction(
            "⏸ Пауза карусели" if self.cfg["carousel_enabled"] else "▶ Включить карусель", self)
        self.tray_pause.triggered.connect(
            lambda: self.car_enabled.setChecked(not self.car_enabled.isChecked()))
        a_quit = QAction("Выход", self)
        a_quit.triggered.connect(self.quit_app)
        for a in (a_open, a_next, self.tray_pause):
            menu.addAction(a)
        menu.addSeparator()
        menu.addAction(a_quit)
        iconize_menu(menu)
        a_open.setIcon(qicon("application-outline"))
        a_quit.setIcon(qicon("exit-to-app"))
        self.tray_menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick)
            and self.show_window())
        self.tray.show()

    def show_window(self):
        self.show()
        self.setWindowState((self.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive)
        self.raise_()
        self.activateWindow()
        if IS_WINDOWS:
            try:  # Windows не всегда пускает окно наверх — просим явно
                hwnd = int(self.winId())
                ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                ctypes.windll.user32.SetForegroundWindow(hwnd)
            except Exception:
                pass

    def closeEvent(self, event):
        event.ignore()
        self.hide()
        if not self.cfg.get("tray_hint_shown"):
            self.tray.showMessage(APP_NAME, "DreamDesk продолжает работать здесь, возле часов. "
                                  "Выход — через правую кнопку на значке.",
                                  QSystemTrayIcon.Information, 5000)
            self.set_cfg("tray_hint_shown", True)

    def ask_restart(self):
        if QMessageBox.question(self, APP_NAME, t("Язык интерфейса изменится после перезапуска DreamDesk.")
                                + "\n\n" + t("Перезапустить сейчас?")) == QMessageBox.Yes:
            self.restart_app()

    def restart_app(self):
        from PySide6.QtCore import QProcess
        self.store.save_config()
        if SERVER.get("server"):
            SERVER["server"].close()
        args = sys.argv[1:] if getattr(sys, "frozen", False) else sys.argv
        log(f"Перезапуск для смены языка: {self.cfg.get('ui_lang')}")
        QProcess.startDetached(sys.executable, [a for a in args if a not in ("--tray", "--restart")] + ["--restart"])
        self.quit_app()

    def quit_app(self):
        self.tray.hide()
        QApplication.quit()


SERVER = {}


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    from PySide6.QtGui import QPalette
    pal = QPalette()
    for role, color in ((QPalette.Window, C["bg"]), (QPalette.Base, C["card"]), (QPalette.AlternateBase, C["raised"]),
                        (QPalette.Text, C["text"]), (QPalette.WindowText, C["text"]), (QPalette.Button, C["raised"]),
                        (QPalette.ButtonText, C["text"]), (QPalette.Highlight, C["accent"]),
                        (QPalette.HighlightedText, "#ffffff"), (QPalette.ToolTipBase, C["raised"]),
                        (QPalette.ToolTipText, C["text"]), (QPalette.PlaceholderText, "#5d6380")):
        pal.setColor(role, QColor(color))
    app.setPalette(pal)
    app.setStyleSheet(ui_stylesheet())

    # только одна копия программы
    if "--restart" in sys.argv:
        # перезапуск: ждём, пока старая копия полностью закроется (до 10 секунд)
        import time
        for _ in range(50):
            probe = QLocalSocket()
            probe.connectToServer(APP_NAME + "_instance")
            if not probe.waitForConnected(150):
                break
            probe.abort()
            time.sleep(0.2)
    socket = QLocalSocket()
    socket.connectToServer(APP_NAME + "_instance")
    if "--restart" not in sys.argv and socket.waitForConnected(300):
        print("DreamDesk уже запущен — показываю его окно.")
        if IS_WINDOWS:
            try:
                ctypes.windll.user32.AllowSetForegroundWindow(-1)
            except Exception:
                pass
        socket.write(b"show")
        socket.flush()
        socket.waitForBytesWritten(300)
        return 0
    QLocalServer.removeServer(APP_NAME + "_instance")
    server = QLocalServer()
    server.listen(APP_NAME + "_instance")
    SERVER["server"] = server

    if IS_WINDOWS:
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Iganic.DreamDesk")
        except Exception:
            pass

    store = Store()
    DEBUG["on"] = bool(store.config.get("debug_log"))
    lang = store.config.get("ui_lang") or i18n.detect_windows_lang()
    i18n.setup(lang)
    i18n.install()
    if lang in ("ru", "uk"):
        from PySide6.QtCore import QLibraryInfo, QTranslator
        qt_tr = QTranslator(app)
        if qt_tr.load(f"qtbase_{lang}", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
            app.installTranslator(qt_tr)
    window = MainWindow(store, start_hidden="--tray" in sys.argv)
    if "--tray" not in sys.argv:
        QTimer.singleShot(300, window.show_window)
        print("DreamDesk запущен. Значок — возле часов. Это окно не закрывайте, пока работаете.")
    server.newConnection.connect(lambda: (server.nextPendingConnection(), window.show_window()))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
