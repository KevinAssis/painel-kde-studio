"""Cores do papel de parede aplicadas pelo mecanismo de esquemas do Plasma."""
from collections import defaultdict
import colorsys
import json
from pathlib import Path
import re
import struct
from urllib.parse import unquote, urlparse

from PIL import Image

from plasma import DATA, STATE, command, dbus, evaluate, lock
from terminal import hex_color, save, tint_terminal
from workstation import read_key, write_key

SCHEME = "PainelKDEWallpaper"
SCHEME_FILE = DATA.parent / "color-schemes" / f"{SCHEME}.colors"
BASELINE = STATE / "paleta-fixa.json"
APPLIED = STATE / "paleta-ativa.json"
GLOBAL_GROUP = ("kdeglobals", "General")
DECORATION_GROUP = ("kwinrc", "org.kde.kdecoration2")
ADAPTIVE_THEME = "default"
BREEZE_DECORATION = "org.kde.breeze"


def current_wallpaper():
    uri = json.loads(evaluate("""
        const desktop = desktopsForActivity(currentActivity()).find(d => d.screen === 0);
        if (!desktop) {
            print('""');
        } else {
            desktop.currentConfigGroup = ["Wallpaper", desktop.wallpaperPlugin, "General"];
            print(JSON.stringify(desktop.readConfig("Image", "")));
        }
    """))
    parsed = urlparse(uri)
    return unquote(parsed.path) if parsed.scheme == "file" and not parsed.netloc else None


def dominant_color(filename):
    buckets = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    with Image.open(filename) as picture:
        picture.draft("RGB", (96, 96))
        picture.thumbnail((96, 96))
        sample = picture.convert("RGBA")
    for red, green, blue, opacity in struct.iter_unpack("BBBB", sample.tobytes()):
        if opacity < 38:
            continue
        hue, saturation, brightness = colorsys.rgb_to_hsv(red / 255, green / 255, blue / 255)
        key = (round(hue * 18) % 18) if saturation > 0.16 else -1
        score = (0.45 + saturation) * (0.65 + 0.35 * brightness) * (opacity / 255)
        bucket = buckets[key]
        bucket[0] += score
        for index, channel in enumerate((red, green, blue), 1):
            bucket[index] += channel * score
    if not buckets:
        raise ValueError("Imagem transparente sem uma cor predominante.")
    score, *sums = max(buckets.values(), key=lambda bucket: bucket[0])
    color = tuple(round(value / score) for value in sums)
    if max(color) < 85:
        ceiling = max(color) or 1
        color = tuple(round(value * 100 / ceiling) for value in color) if max(color) else (100, 100, 100)
    return color


def scheme_source(name):
    for directory in (DATA.parent, Path("/usr/local/share"), Path("/usr/share")):
        candidate = directory / "color-schemes" / (Path(name).name + ".colors")
        if candidate.is_file() and candidate != SCHEME_FILE:
            return candidate
    return Path("/usr/share/color-schemes/BreezeDark.colors")


def compose_scheme(base, mode, amount):
    text = base.read_text(encoding="utf-8")
    start = text.index("[General]")
    stop = text.find("\n[", start + len("[General]"))
    stop = len(text) if stop < 0 else stop
    general = re.sub(r"^(?:Name(?:\[[^\]]+\])?|TitlebarIsAccentColored|accentActiveTitlebar|TintFactor)=.*\n?",
                     "", text[start:stop], flags=re.M).rstrip()
    general += "\nName=Painel KDE · papel de parede\nTitlebarIsAccentColored=true\n"
    if mode == "tint":
        general += f"TintFactor={amount / 100:.2f}\n"
    return text[:start] + general + text[stop:]


def read_state(path):
    return json.loads(path.read_text()) if path.is_file() else {}


def settings(config):
    return {"mode": config.get("palette_mode", "fixed"),
            "strength": int(config.get("palette_strength", 36)),
            "terminal": bool(config.get("palette_terminal", False))}


def change_decoration(library, theme):
    library_before = read_key(*DECORATION_GROUP, "library")
    theme_before = read_key(*DECORATION_GROUP, "theme")
    if (library_before, theme_before) != (library, theme):
        write_key(*DECORATION_GROUP, "library", library)
        write_key(*DECORATION_GROUP, "theme", theme)
        dbus("org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure")


def apply_wallpaper_palette(filename, options):
    """Preserva a aparência anterior e reutiliza a mesma base a cada imagem."""
    with lock():
        current = read_key(*GLOBAL_GROUP, "ColorScheme") or "BreezeDark"
        baseline = read_state(BASELINE)
        if options["mode"] == "fixed":
            if baseline:
                if current == SCHEME:
                    write_key(*GLOBAL_GROUP, "AccentColor", baseline["accent"])
                    command("plasma-apply-colorscheme", baseline["scheme"])
                    write_key(*GLOBAL_GROUP, "accentColorFromWallpaper", baseline["native_accent"])
                    if read_key("plasmarc", "Theme", "name") in ("", ADAPTIVE_THEME):
                        command("plasma-apply-desktoptheme", baseline["theme"])
                    if read_key(*DECORATION_GROUP, "library") == BREEZE_DECORATION:
                        change_decoration(baseline["decoration"], baseline["decoration_theme"])
                tint_terminal()
                BASELINE.unlink()
            APPLIED.unlink(missing_ok=True)
            return None

        color = dominant_color(filename)
        accent = hex_color(color)
        terminal_now = read_key(*GLOBAL_GROUP, "TerminalApplication")
        desktop_theme = read_key("plasmarc", "Theme", "name") or ADAPTIVE_THEME
        if current != SCHEME:
            baseline.update(scheme=current, accent=read_key(*GLOBAL_GROUP, "AccentColor"),
                            native_accent=read_key(*GLOBAL_GROUP, "accentColorFromWallpaper"),
                            theme=desktop_theme)
        if "decoration" not in baseline:
            baseline.update(decoration=read_key(*DECORATION_GROUP, "library"),
                            decoration_theme=read_key(*DECORATION_GROUP, "theme"))
        if "scheme" not in baseline:
            baseline.update(scheme="BreezeDark", accent="", native_accent="", theme=ADAPTIVE_THEME)
        save(BASELINE, json.dumps(baseline) + "\n")
        save(SCHEME_FILE, compose_scheme(scheme_source(baseline["scheme"]),
                                         options["mode"], options["strength"]))
        change_decoration(BREEZE_DECORATION, "Breeze")
        if desktop_theme != ADAPTIVE_THEME:
            command("plasma-apply-desktoptheme", ADAPTIVE_THEME)
        if current != SCHEME:
            command("plasma-apply-colorscheme", SCHEME)
        command("plasma-apply-colorscheme", "-a", accent)
        tint_terminal(color if options["terminal"] and terminal_now == "ghostty" else None)
        save(APPLIED, json.dumps({"color": accent, "mode": options["mode"],
                                  "filename": filename}) + "\n")
        return accent
