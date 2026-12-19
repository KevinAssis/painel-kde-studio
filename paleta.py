"""Cores do papel de parede aplicadas pelo mecanismo de esquemas do Plasma."""
from collections import defaultdict
import colorsys
from configparser import RawConfigParser
from io import StringIO
import json
from pathlib import Path
import re
import struct
from urllib.parse import unquote, urlparse

from PIL import Image

from plasma import (DATA, STATE, PALETTE_PROFILE, PALETTE_BASELINE as BASELINE, PALETTE_SCHEME as SCHEME_FILE,
                    command, dbus, evaluate, lock)
from terminal import blend, contrast, hex_color, save, tint_terminal
from workstation import read_key, write_key

SCHEME = "PainelKDEWallpaper"
APPLIED = STATE / "paleta-ativa.json"
GLOBAL_GROUP = ("kdeglobals", "General")
DECORATION_GROUP = ("kwinrc", "org.kde.kdecoration2")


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


def parse_rgb(value):
    if re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
        return tuple(int(value[index:index + 2], 16) for index in (1, 3, 5))
    channels = value.split(",")[:3]
    if len(channels) == 3 and all(part.isdecimal() and int(part) <= 255 for part in channels):
        return tuple(map(int, channels))
    return None


def rgb_value(color):
    return ",".join(map(str, color))


def harmonize(base, image, amount):
    _, lightness, _ = colorsys.rgb_to_hls(*(value / 255 for value in base))
    hue, _, saturation = colorsys.rgb_to_hls(*(value / 255 for value in image))
    same_lightness = tuple(round(value * 255) for value in colorsys.hls_to_rgb(hue, lightness, saturation))
    return blend(base, same_lightness, amount)


def recolor_background(section, key, text_key, color, amount):
    background = parse_rgb(section.get(key, ""))
    if background is None:
        return
    tuned = harmonize(background, color, amount)
    foreground = parse_rgb(section.get(text_key, ""))
    if foreground and contrast(background, foreground) >= 4.5:
        while contrast(tuned, foreground) < 4.5:
            amount /= 2
            tuned = harmonize(background, color, amount)
    section[key] = rgb_value(tuned)


HEADER_ROLES = ("BackgroundNormal", "BackgroundAlternate", "ForegroundNormal", "ForegroundInactive")
WINDOW_ROLES = ("activeBackground", "activeForeground", "activeBlend",
                "inactiveBackground", "inactiveForeground", "inactiveBlend")


def theme_titles():
    return {group: {key: value for key in keys if (value := read_key("kdeglobals", group, key))}
            for group, keys in (("Colors:Header", HEADER_ROLES), ("WM", WINDOW_ROLES))}


def compose_prioritized_scheme(base, roles, color, amount, saved_titles):
    if roles["accent"] and roles["titlebars"]:
        return compose_scheme(base, "tint" if roles["surfaces"] else "accent", amount)

    scheme = RawConfigParser(interpolation=None, delimiters=("=",), strict=False)
    scheme.optionxform = str
    scheme.read(base, encoding="utf-8")
    general = scheme["General"]
    for key in list(general):
        if key.startswith("Name[") or key in ("accentActiveTitlebar", "TintFactor"):
            del general[key]
    general["Name"] = "Painel KDE · papel de parede"
    general["TitlebarIsAccentColored"] = "false"

    if not roles["titlebars"]:
        for group, entries in saved_titles.items():
            if group not in scheme:
                scheme.add_section(group)
            scheme[group].update(entries)
    else:
        if not scheme.has_section("Colors:Header"):
            scheme["Colors:Header"] = dict(scheme["Colors:Window"]) if scheme.has_section("Colors:Window") else {}
        header = scheme["Colors:Header"]
        # Estilos sem cores WM explícitas usam o cabeçalho como base.
        if not scheme.has_section("WM"):
            scheme.add_section("WM")
        wm = scheme["WM"]
        for state in ("active", "inactive"):
            wm.setdefault(f"{state}Background", header.get("BackgroundNormal", ""))
            wm.setdefault(f"{state}Foreground", header.get("ForegroundNormal", ""))
            recolor_background(wm, f"{state}Background", f"{state}Foreground", color, amount / 100)
        for key in ("BackgroundNormal", "BackgroundAlternate"):
            recolor_background(header, key, "ForegroundNormal", color, amount / 100)
    if roles["surfaces"]:
        for name in ("Window", "View", "Button", "Tooltip", "Complementary"):
            group = f"Colors:{name}"
            if scheme.has_section(group):
                for key in ("BackgroundNormal", "BackgroundAlternate"):
                    recolor_background(scheme[group], key, "ForegroundNormal", color, amount / 100)
    output = StringIO()
    scheme.write(output, space_around_delimiters=False)
    return output.getvalue()


def read_state(path):
    return json.loads(path.read_text()) if path.is_file() else {}


def settings(config, profile=None):
    return {"mode": config.get("palette_mode", "fixed"),
            "strength": int(config.get("palette_strength", 36)),
            "terminal": bool(config.get("palette_terminal", False)),
            "priorities": (profile or {}).get("priorities", {}),
            **({"revision": profile.get("revision")} if profile is not None else {})}


def wallpaper_roles(options):
    active = options["mode"] != "fixed"
    inherited = {"accent": active, "surfaces": options["mode"] == "tint",
                 "titlebars": active, "terminal": active and options["terminal"]}
    decisions = options.get("priorities", {})
    return {role: value if decisions.get(role, "inherit") == "inherit" else decisions[role] == "wallpaper"
            for role, value in inherited.items()}


def restore_legacy_style(baseline, current):
    """Recupera uma vez o estilo substituído por versões antigas da rotação."""
    keys = ("theme", "decoration", "decoration_theme")
    if not any(key in baseline for key in keys):
        return
    if current == SCHEME:
        theme = baseline.get("theme")
        if theme and theme != "default" and read_key("plasmarc", "Theme", "name") in ("", "default"):
            command("plasma-apply-desktoptheme", theme)
        decoration = (baseline.get("decoration", ""), baseline.get("decoration_theme", ""))
        active = tuple(read_key(*DECORATION_GROUP, key) for key in ("library", "theme"))
        if "decoration" in baseline and active == ("org.kde.breeze", "Breeze") and decoration != active:
            for key, value in zip(("library", "theme"), decoration):
                write_key(*DECORATION_GROUP, key, value)
            dbus("org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure")
    for key in keys:
        baseline.pop(key, None)
    save(BASELINE, json.dumps(baseline) + "\n")


def restore_base_scheme(current, baseline):
    if current == SCHEME and baseline:
        write_key(*GLOBAL_GROUP, "AccentColor", baseline["accent"])
        command("plasma-apply-colorscheme", baseline["scheme"])
        write_key(*GLOBAL_GROUP, "accentColorFromWallpaper", baseline["native_accent"])
    BASELINE.unlink(missing_ok=True)


def apply_wallpaper_palette(filename, options):
    """Atualiza os grupos que seguem a imagem, usando o esquema escolhido como base."""
    roles = wallpaper_roles(options)
    plasma_color = any(roles[key] for key in ("accent", "surfaces", "titlebars"))
    with lock():
        if "revision" in options and options["revision"] != read_state(PALETTE_PROFILE).get("revision"):
            raise RuntimeError("Outra alteração do Plasma está em andamento.")
        current = read_key(*GLOBAL_GROUP, "ColorScheme") or "BreezeDark"
        baseline = read_state(BASELINE)
        restore_legacy_style(baseline, current)
        if not any(roles.values()):
            if baseline or APPLIED.is_file():
                restore_base_scheme(current, baseline)
                tint_terminal()
            APPLIED.unlink(missing_ok=True)
            return None

        color = dominant_color(filename)
        accent = hex_color(color)
        if plasma_color:
            if current != SCHEME:
                baseline = {"scheme": current, "accent": read_key(*GLOBAL_GROUP, "AccentColor"),
                            "native_accent": read_key(*GLOBAL_GROUP, "accentColorFromWallpaper"),
                            "titles": theme_titles()}
            if "scheme" not in baseline:
                baseline.update(scheme="BreezeDark", accent="", native_accent="")
            save(BASELINE, json.dumps(baseline) + "\n")
            save(SCHEME_FILE, compose_prioritized_scheme(scheme_source(baseline["scheme"]), roles, color,
                                                        options["strength"], baseline.get("titles", {})))
            if current != SCHEME:
                command("plasma-apply-colorscheme", SCHEME)
            theme_accent = parse_rgb(baseline["accent"])
            chosen = accent if roles["accent"] else hex_color(theme_accent) if theme_accent else "transparent"
            command("plasma-apply-colorscheme", "-a", chosen)
        else:
            restore_base_scheme(current, baseline)
        terminal_now = read_key(*GLOBAL_GROUP, "TerminalApplication")
        tint_terminal(color if roles["terminal"] and terminal_now == "ghostty" else None)
        save(APPLIED, json.dumps({"color": accent, "mode": options["mode"],
                                  "filename": filename, "roles": roles}) + "\n")
        return accent
