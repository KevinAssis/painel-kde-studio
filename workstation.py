"""Integrações opcionais dos perfis com Krema, Konsole, Dolphin e Firefox."""
import json
from pathlib import Path
import re
import shutil

from plasma import (CONFIG, DATA, PALETTE_BASELINE, PALETTE_PROFILE, PALETTE_SCHEME,
                    command, dbus, installed_appearance)
import terminal

DOCK_SERVICE = "painel-kde-krema.service"
AUTOSTART = CONFIG / "autostart/com.bhyoo.krema.autostart.desktop"
DOLPHIN_ENTRY = DATA.parent / "applications/org.kde.dolphin.desktop"
KVANTUM = CONFIG / "Kvantum"
KONSOLE = DATA.parent / "konsole"
GTK = ("org.gnome.desktop.interface", "color-scheme")
ROTATION_PRIORITIES = {"rotation_accent": "accent", "rotation_surfaces": "surfaces",
                       "rotation_titlebars": "titlebars", "rotation_terminal": "terminal"}
FILES = {
    "palette_profile": PALETTE_PROFILE,
    "palette_baseline": PALETTE_BASELINE,
    "palette_scheme": PALETTE_SCHEME,
    "krema": CONFIG / "kremarc",
    "autostart": AUTOSTART,
    "dolphin": DOLPHIN_ENTRY,
    "ghostty_config": terminal.GHOSTTY / "config",
    "ghostty_config_modern": terminal.GHOSTTY / "config.ghostty",
    "ghostty_settings": terminal.PREFERENCES,
    "ghostty_options": terminal.OPTIONS,
    "ghostty_colors": terminal.DYNAMIC_COLORS,
    "ghostty_css": terminal.ADAPTIVE,
    "konsole_profile": KONSOLE / "PainelKDE.profile",
    "konsole_colors": KONSOLE / "PainelKDE.colorscheme",
    "kvantum": KVANTUM / "kvantum.kvconfig",
    "kvantum_style": KVANTUM / "PainelKDE/PainelKDE.kvconfig",
    "kvantum_art": KVANTUM / "PainelKDE/PainelKDE.svg",
}
KEYS = {
    "terminal": ("kdeglobals", "General", "TerminalApplication"),
    "terminal_service": ("kdeglobals", "General", "TerminalService"),
    "terminal_profile": ("konsolerc", "Desktop Entry", "DefaultProfile"),
    "borderless": ("kwinrc", "Windows", "BorderlessMaximizedWindows"),
    "blur": ("kwinrc", "Plugins", "blurEnabled"),
}
DOCK_VALUES = {
    "edge": ("Edge", 0, 3), "visibility": ("VisibilityMode", 0, 2),
    "size": ("IconSize", 24, 96), "spacing": ("IconSpacing", 0, 64),
    "zoom": ("MaxZoomFactor", 100, 200), "dock_opacity": ("BackgroundOpacity", 0, 100),
    "background": ("BackgroundStyle", 0, 3), "margin": ("FloatingMargin", 1, 128),
    "show_delay": ("ShowDelay", 0, 2000), "hide_delay": ("HideDelay", 0, 2000),
    "animation": ("ZoomAnimationPreset", 0, 3),
}
KV_THEMES = ("KvMojave", "KvMojaveLight", "KvRoughGlass", "KvArcDark", "KvCyan", "KvDarkRed",
             "KvYaru", "KvOxygen", "KvSimplicityDarkLight", "KvFlat", "KvFlatLight")
DARK_SCHEMES = {"BreezeDark", "OxygenDark", "KvMojave", "KvArcDark", "KvDarkRed", "KvCyan", "KvRoughGlass"}


def integration(**values):
    return dict({**dict.fromkeys(ROTATION_PRIORITIES, "inherit"), "dock": "keep", "launchers": "", "edge": 1, "visibility": 2, "size": 48, "spacing": 6, "zoom": 172,
                 "dock_opacity": 72, "background": 2, "margin": 8, "show_delay": 90, "hide_delay": 300,
                 "animation": 0, "float": True, "peek": False, "reserve": False, "terminal": False,
                 "terminal_engine": "konsole", "terminal_header": "tabs", "terminal_opacity": 87, "terminal_size": 11, "terminal_font": "monospace",
                 "dolphin": "keep", "dolphin_theme": "KvMojave", "dolphin_opacity": 88,
                 "firefox": False, "borderless": "keep", "blur": False}, **values)


def write_key(file, group, key, value):
    base = ("kwriteconfig6", "--file", file, "--group", group, "--key", key)
    command(*base, "--delete") if value == "" else command(*base, str(value))


def read_key(file, group, key):
    return command("kreadconfig6", "--file", file, "--group", group, "--key", key)


def write_file(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data, encoding="utf-8")


def set_dock_mode(start):
    if start:
        command("systemctl", "--user", "restart", DOCK_SERVICE)
    else:
        command("systemctl", "--user", "stop", DOCK_SERVICE)


def dock_active():
    try:
        return command("systemctl", "--user", "is-active", DOCK_SERVICE) == "active"
    except RuntimeError:
        return False


def save_state(target):
    directory = target / "integracoes"
    directory.mkdir()
    for name, path in FILES.items():
        if path.is_file():
            shutil.copy2(path, directory / name)
    payload = {"keys": {name: read_key(*key) for name, key in KEYS.items()},
               "dock": dock_active(), "palette_state": True}
    if shutil.which("gsettings"):
        try:
            payload["gtk"] = command("gsettings", "get", *GTK).strip("'")
        except RuntimeError:
            pass
    (directory / "estado.json").write_text(json.dumps(payload), encoding="utf-8")


def restore_state(target):
    directory = target / "integracoes"
    if not directory.is_dir():
        return
    data = json.loads((directory / "estado.json").read_text(encoding="utf-8"))
    for name, path in FILES.items():
        if name.startswith("palette_") and not data.get("palette_state"):
            continue
        previous = directory / name
        if previous.is_file():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(previous, path)
        else:
            path.unlink(missing_ok=True)
    for name, value in data["keys"].items():
        write_key(*KEYS[name], value)
    if "gtk" in data:
        command("gsettings", "set", *GTK, data["gtk"])
    if data["dock"] or dock_active():
        set_dock_mode(data["dock"])
    reconfigure_kwin()
    terminal.reload_running()


def capture_dock():
    if not dock_active():
        return {"dock": "native"}
    values = integration(dock="krema")
    for name, (key, minimum, maximum) in DOCK_VALUES.items():
        raw = read_key("kremarc", "General", key)
        if raw:
            scaled = round(float(raw) * (100 if name in ("zoom", "dock_opacity") else 1))
            values[name] = max(minimum, min(maximum, scaled))
    for option, key in (("float", "Floating"), ("peek", "PreviewEnabled"),
                        ("reserve", "ReserveScreenSpace")):
        raw = read_key("kremarc", "General", key)
        if raw:
            values[option] = raw.casefold() in ("1", "true")
    values["launchers"] = read_key("kremarc", "General", "PinnedLaunchers")
    return values


def configure_dock(options):
    if not shutil.which("krema"):
        raise RuntimeError("Instale o Krema para usar o dock animado.")
    mode = options["dock"]
    if mode == "krema":
        for name, (key, lower, upper) in DOCK_VALUES.items():
            value = max(lower, min(upper, int(options[name])))
            if name in ("zoom", "dock_opacity"):
                value /= 100
            write_key("kremarc", "General", key, value)
        launchers = options["launchers"].strip()
        if not launchers and not read_key("kremarc", "General", "PinnedLaunchers"):
            terminal_id = "com.mitchellh.ghostty.desktop" if options["terminal"] and (
                options["terminal_engine"] == "ghostty"
            ) else "org.kde.konsole.desktop"
            launchers = f"org.kde.dolphin.desktop,{terminal_id},firefox.desktop,systemsettings.desktop"
        if launchers:
            identifiers = [item.strip().removeprefix("applications:") for item in launchers.split(",")]
            if not all(re.fullmatch(r"[A-Za-z0-9_.-]+\.desktop", item) for item in identifiers):
                raise ValueError("Use IDs de aplicativos .desktop separados por vírgula.")
            write_key("kremarc", "General", "PinnedLaunchers",
                      ",".join(f"applications:{item}" for item in dict.fromkeys(identifiers)))
        for key, value in (("Floating", options["float"]), ("PreviewEnabled", options["peek"]),
                           ("ReserveScreenSpace", options["reserve"]), ("UseSystemColor", True),
                           ("ZoomStyle", 0)):
            write_key("kremarc", "General", key, str(value).lower() if isinstance(value, bool) else value)
    command("systemctl", "--user", "cat", DOCK_SERVICE)
    hidden = "true" if mode == "native" else "false"
    write_file(AUTOSTART, "[Desktop Entry]\nType=Application\nName=Krema\nOnlyShowIn=KDE;\n"
               f"Hidden={hidden}\nExec=systemctl --user start {DOCK_SERVICE}\n")
    set_dock_mode(mode == "krema")


def rgb_hex(color):
    return ",".join(str(int(color[index:index + 2], 16)) for index in (1, 3, 5))


def configure_terminal(profile, options):
    engine = options["terminal_engine"]
    dark = profile["scheme"] in DARK_SCHEMES
    font = re.sub(r"[,\r\n]", "", options["terminal_font"]).strip() or "monospace"
    if engine == "ghostty":
        if not shutil.which(engine):
            raise RuntimeError("Instale o Ghostty para usar o cabeçalho integrado.")
        terminal.configure_ghostty(dark, profile["accent"], font, options["terminal_size"],
                                   options["terminal_opacity"], options["terminal_header"])
        write_key(*KEYS["terminal"], engine)
        write_key(*KEYS["terminal_service"], "com.mitchellh.ghostty.desktop")
        return
    if not shutil.which("konsole"):
        raise RuntimeError("Instale o Konsole para aplicar o perfil de terminal.")
    background = "18,25,32" if dark else "239,244,241"
    foreground = "230,238,232" if dark else "33,45,49"
    accent = rgb_hex(profile["accent"])
    ansi = (background, "230,112,118", "117,187,136", "219,178,104", "104,156,222",
            "179,137,209", "98,187,185", foreground)
    tones = "".join(f"\n[Color{index}{level}]\nColor={value}\n"
                    for index, value in enumerate(ansi) for level in ("", "Intense", "Faint"))
    write_file(FILES["konsole_colors"],
               "[General]\nDescription=Painel KDE\n"
               f"Opacity={int(options['terminal_opacity']) / 100}\nBlur=true\n"
               f"\n[Background]\nColor={background}\n"
               f"\n[BackgroundIntense]\nColor={background}\n"
               f"\n[Foreground]\nColor={foreground}\n"
               f"\n[ForegroundIntense]\nColor={foreground}\n{tones}")
    write_file(FILES["konsole_profile"], "[General]\nName=Painel KDE\nParent=FALLBACK/\n"
               f"\n[Appearance]\nColorScheme=PainelKDE\n"
               f"Font={font},{int(options['terminal_size'])},-1,5,400,0,0,0,0,0,0,0,0,0,0,1\n"
               "UseCustomCursorColor=true\n"
               "CustomCursorColor=" + accent + "\n"
               "\n[Interaction Options]\nAutoCopySelectedText=false\nMiddleClickPasteMode=0\n")
    write_key(*KEYS["terminal"], "konsole")
    write_key(*KEYS["terminal_service"], "org.kde.konsole.desktop")
    write_key(*KEYS["terminal_profile"], "PainelKDE.profile")


def configure_dolphin(options):
    original = Path("/usr/share/applications/org.kde.dolphin.desktop")
    if not original.is_file():
        raise RuntimeError("O Dolphin precisa estar instalado.")
    if options["dolphin"] == "normal":
        write_file(DOLPHIN_ENTRY, original.read_text(encoding="utf-8"))
        return
    theme = options["dolphin_theme"]
    source = Path("/usr/share/Kvantum") / theme
    if theme not in KV_THEMES or not (source / f"{theme}.svg").is_file():
        raise RuntimeError("O tema Kvantum selecionado não está instalado.")
    content = (source / f"{theme}.kvconfig").read_text(encoding="utf-8")
    overrides = {"translucent_windows": "true", "blurring": "true",
                 "transparent_dolphin_view": "true",
                 "reduce_window_opacity": str(100 - int(options["dolphin_opacity"]))}
    for key, value in overrides.items():
        section = "Hacks" if key == "transparent_dolphin_view" else "%General"
        if re.search(rf"^{key}=", content, re.M):
            content = re.sub(rf"^{key}=.*$", f"{key}={value}", content, flags=re.M)
        else:
            content = content.replace(f"[{section}]\n", f"[{section}]\n{key}={value}\n", 1)
    write_file(FILES["kvantum_style"], content)
    shutil.copyfile(source / f"{theme}.svg", FILES["kvantum_art"])
    command("kvantummanager", "--assign", "PainelKDE", "dolphin")
    write_file(DOLPHIN_ENTRY, re.sub(r"^Exec=dolphin(?= |$)", "Exec=dolphin --style kvantum",
                                     original.read_text(encoding="utf-8"), flags=re.M))
    command("kbuildsycoca6")


def reconfigure_kwin():
    dbus("org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure")


def validate_options(raw):
    if not isinstance(raw, dict):
        raise ValueError("As opções de integração precisam ser um objeto.")
    options = integration(**raw)
    reference = integration()
    for name, value in raw.items():
        if name not in reference or type(value) is not type(reference[name]):
            raise ValueError(f"Opção de integração inválida: {name}.")
    for name, (_, low, high) in DOCK_VALUES.items():
        if not low <= options[name] <= high:
            raise ValueError(f"Valor fora da faixa permitida: {name}.")
    for name in ("terminal_opacity", "dolphin_opacity"):
        if not 35 <= options[name] <= 100:
            raise ValueError(f"Opacidade fora da faixa permitida: {name}.")
    if not 7 <= options["terminal_size"] <= 30:
        raise ValueError("O tamanho da fonte do terminal deve ficar entre 7 e 30 pt.")
    if options["dock"] not in ("keep", "krema", "native") or options["dolphin"] not in ("keep", "normal", "glass"):
        raise ValueError("Modo de integração desconhecido.")
    if any(options[key] not in ("inherit", "theme", "wallpaper") for key in ROTATION_PRIORITIES):
        raise ValueError("Prioridade de rotação desconhecida.")
    if options["terminal_engine"] not in ("konsole", "ghostty") or options["terminal_header"] not in ("tabs", "native", "hidden"):
        raise ValueError("Terminal ou cabeçalho desconhecido.")
    if options["borderless"] not in ("keep", "true", "false") or options["dolphin_theme"] not in KV_THEMES:
        raise ValueError("Opção visual desconhecida.")


def missing_integrations(profile):
    options = integration(**profile.get("integrations", {}))
    required = []
    if options["dock"] == "krema":
        required.append(("Krema", "krema"))
    if options["terminal"]:
        engine = options["terminal_engine"]
        required.append((engine.capitalize(), engine))
    if options["dolphin"] == "glass":
        required.extend((("Dolphin", "dolphin"), ("Kvantum", "kvantummanager")))
    missing = [name for name, binary in required if not shutil.which(binary)]
    if not installed_appearance(profile["scheme"], "color-schemes", ".colors", ()):
        missing.append(f"esquema {profile['scheme']}")
    return missing


def configure(profile):
    options = integration(**profile.get("integrations", {}))
    if options["dock"] == "krema" or (options["dock"] == "native" and shutil.which("krema")):
        configure_dock(options)
    if options["terminal"]:
        configure_terminal(profile, options)
    if options["dolphin"] != "keep":
        configure_dolphin(options)
    if options["firefox"] and shutil.which("gsettings"):
        command("gsettings", "set", *GTK, "prefer-dark" if profile["scheme"] in DARK_SCHEMES else "prefer-light")
    if options["borderless"] != "keep":
        write_key(*KEYS["borderless"], options["borderless"])
    if options["blur"]:
        write_key(*KEYS["blur"], "true")
    if options["borderless"] != "keep" or options["blur"]:
        reconfigure_kwin()
