"""Perfil Ghostty com cabeçalho, abas e menus translúcidos."""
import json
import os
from pathlib import Path
import signal
import subprocess
from tempfile import NamedTemporaryFile

from plasma import CONFIG, command

GHOSTTY = CONFIG / "ghostty"
MANAGED = CONFIG / "painel-kde"
PREFERENCES = MANAGED / "ghostty.json"
OPTIONS = MANAGED / "ghostty.conf"
DYNAMIC_COLORS = MANAGED / "ghostty-cores.conf"
ADAPTIVE = MANAGED / "ghostty-cores.css"


def save(path, contents):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.read_text(encoding="utf-8") == contents:
        return False
    with NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as stream:
        stream.write(contents)
        temporary = Path(stream.name)
    temporary.replace(path)
    return True


def blend(base, color, fraction):
    return tuple(round(a + (b - a) * fraction) for a, b in zip(base, color))


def hex_color(rgb):
    return "#" + "".join(f"{component:02x}" for component in rgb)


def reload_running():
    process = subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "ghostty"],
                             capture_output=True, text=True)
    for value in process.stdout.split():
        # A recém-inicializada pode ainda não ter registrado o manipulador.
        try:
            status = (Path("/proc") / value / "status").read_text()
            caught = next(line.split()[1] for line in status.splitlines() if line.startswith("SigCgt:"))
            if int(caught, 16) & (1 << (signal.SIGUSR2 - 1)):
                os.kill(int(value), signal.SIGUSR2)
        except (OSError, StopIteration):
            continue


def contrast(first, second):
    def luminance(color):
        value = [component / 255 for component in color]
        linear = [component / 12.92 if component <= 0.04045 else
                  ((component + 0.055) / 1.055) ** 2.4 for component in value]
        return sum(component * coefficient for component, coefficient in zip(
            linear, (0.2126, 0.7152, 0.0722)
        )) + 0.05

    low, high = sorted((luminance(first), luminance(second)))
    return high / low


def render_colors(data, tint=None):
    dark = data["dark"]
    shade = (18, 25, 32) if dark else (239, 244, 241)
    background = blend(shade, tint, 0.23 if dark else 0.16) if tint else shade
    rgb = ", ".join(map(str, background))
    bg = hex_color(background)
    foreground = (241, 245, 243) if dark else (32, 43, 48)
    ink = hex_color(foreground)
    accent = hex_color(tint) if tint else data["accent"]
    raw = tint or tuple(int(accent[index:index + 2], 16) for index in (1, 3, 5))
    cursor = next((blend(raw, foreground, mix / 10) for mix in range(10)
                   if contrast(blend(raw, foreground, mix / 10), background) >= 3), foreground)
    opacity = data["opacity"] / 100
    selected = f"alpha({accent}, 0.26)"
    css = f"""window.csd, window.csd.background, .window toolbarview,
.window headerbar, .window windowhandle, .window windowhandle:backdrop,
.window tabbar, .window tabbar tabbox {{
  background-color: transparent;
  background-image: none;
  box-shadow: none;
}}
.window toolbarview > .top-bar {{
  background-color: rgba({rgb}, {opacity:.2f});
  background-image: none;
  color: {ink};
}}
headerbar label, headerbar button, headerbar image, tabbar tabbox tab {{
  color: {ink};
}}
tabbar tabbox tab:selected, headerbar tab:selected {{
  background-color: {selected};
}}
popover > contents, popover.menu > contents {{
  background-color: rgba({rgb}, {max(0.90, opacity):.2f});
  background-image: none;
  color: {ink};
}}
popover modelbutton:hover {{
  background-color: {selected};
}}
"""
    config = f"""background = {bg}
foreground = {ink}
cursor-color = {hex_color(cursor)}
window-titlebar-background = {bg}
window-titlebar-foreground = {ink}
"""
    return config, css


def tint_terminal(color=None):
    if not PREFERENCES.is_file():
        return
    data = json.loads(PREFERENCES.read_text(encoding="utf-8"))
    config, css = render_colors(data, color)
    changed = save(DYNAMIC_COLORS, config) | save(ADAPTIVE, css)
    if changed:
        reload_running()


def configure_ghostty(dark, accent, font, size, opacity, header):
    settings = {"dark": dark, "accent": accent, "opacity": opacity}
    save(PREFERENCES, json.dumps(settings) + "\n")
    save(OPTIONS, f"""font-family = {font}
font-size = {size}
background-opacity = {opacity / 100}
background-blur = true
window-decoration = client
window-theme = ghostty
gtk-titlebar = {str(header != 'hidden').lower()}
gtk-titlebar-style = {'tabs' if header == 'tabs' else 'native'}
gtk-toolbar-style = flat
window-padding-x = 12
window-padding-y = 10
window-padding-color = extend
gtk-custom-css = {ADAPTIVE}
config-file = {DYNAMIC_COLORS}
""")
    modern = GHOSTTY / "config.ghostty"
    legacy = GHOSTTY / "config"
    main = legacy if legacy.is_file() and not modern.is_file() else modern
    include = f"config-file = {OPTIONS}"
    current = main.read_text(encoding="utf-8") if main.is_file() else ""
    if include not in current.splitlines():
        save(main, current.rstrip() + ("\n\n" if current.strip() else "") + include + "\n")
    tint_terminal()
    command("ghostty", "+validate-config")
    reload_running()
