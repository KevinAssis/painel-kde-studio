"""Aplicação dos perfis via D-Bus, com recuperação da configuração do Plasma."""
from contextlib import contextmanager
import fcntl
from functools import cache
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from presets import ALIGNMENTS, EDGES, LENGTHS, OPACITIES, SCHEMES, THEMES, VISIBILITY

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
STATE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "painel-kde"
DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "painel-kde"
PERSONAL = DATA / "perfis"
SERVICE = "plasma-plasmashell.service"
LAYOUT_FILES = ("plasma-org.kde.plasma.desktop-appletsrc", "plasmashellrc")
BACKUP = STATE / "anterior"
PALETTE_PROFILE = STATE / "paleta-perfil.json"
PALETTE_BASELINE = STATE / "paleta-fixa.json"
PALETTE_SCHEME = DATA.parent / "color-schemes" / "PainelKDEWallpaper.colors"
FLAGS = dict(location=EDGES, lengthMode=LENGTHS, alignment=ALIGNMENTS, hiding=VISIBILITY,
             opacity=OPACITIES)


def command(*args):
    process = subprocess.run(args, capture_output=True, text=True, timeout=35)
    if process.returncode:
        raise RuntimeError(process.stderr.strip() or process.stdout.strip()
                           or f"Falha ao executar {args[0]} ({process.returncode}).")
    return process.stdout.strip()


@cache
def qt_dbus():
    for candidate in ("qdbus6", "qdbus-qt6", "/usr/lib/qt6/bin/qdbus", "/usr/lib64/qt6/bin/qdbus"):
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    raise RuntimeError("Instale o utilitário qdbus do Qt 6 para se comunicar com o Plasma.")


def dbus(*args):
    return command(qt_dbus(), *args)


def evaluate(script):
    return dbus("org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", script)


@contextmanager
def lock():
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "alteracao.lock").open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("Outra alteração do Plasma está em andamento.") from error
        yield


def snapshot(target):
    from workstation import save_state

    save_state(target)
    for name in LAYOUT_FILES:
        source = CONFIG / name
        if source.is_file():
            shutil.copy2(source, target / name)
    values = {
        "scheme": command("kreadconfig6", "--file", "kdeglobals", "--group", "General",
                          "--key", "ColorScheme", "--default", "BreezeLight"),
        "accent": command("kreadconfig6", "--file", "kdeglobals", "--group", "General",
                          "--key", "AccentColor"),
        "theme": command("kreadconfig6", "--file", "plasmarc", "--group", "Theme",
                         "--key", "name", "--default", "default"),
    }
    (target / "aparencia.json").write_text(json.dumps(values), encoding="utf-8")


def restore_from(source):
    from workstation import restore_state

    former = json.loads((source / "aparencia.json").read_text(encoding="utf-8"))
    command("systemctl", "--user", "stop", SERVICE)
    try:
        for name in LAYOUT_FILES:
            saved = source / name
            if saved.is_file():
                with tempfile.NamedTemporaryFile(dir=CONFIG, delete=False) as output:
                    temporary = Path(output.name)
                try:
                    shutil.copy2(saved, temporary)
                    temporary.replace(CONFIG / name)
                finally:
                    temporary.unlink(missing_ok=True)
            else:
                (CONFIG / name).unlink(missing_ok=True)
    finally:
        command("systemctl", "--user", "start", SERVICE)
    for _ in range(40):
        try:
            evaluate("print('ready');")
            break
        except RuntimeError:
            time.sleep(0.25)
    else:
        raise RuntimeError("O Plasma Shell não voltou a responder.")
    command("plasma-apply-desktoptheme", former["theme"])
    saved_scheme = source / "integracoes" / "palette_scheme"
    if saved_scheme.is_file() and former["scheme"] == PALETTE_SCHEME.stem:
        PALETTE_SCHEME.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(saved_scheme, PALETTE_SCHEME)
    command("plasma-apply-colorscheme", former["scheme"])
    channels = former["accent"].split(",")
    if len(channels) >= 3 and all(part.isdecimal() and int(part) <= 255 for part in channels[:3]):
        accent = "#" + "".join(f"{int(part):02x}" for part in channels[:3])
        command("plasma-apply-colorscheme", "-a", accent)
    restore_state(source)


def restore():
    with lock():
        if not (BACKUP / "aparencia.json").exists():
            raise RuntimeError("Ainda não há um perfil anterior para restaurar.")
        restore_from(BACKUP)


def widget_id(widget):
    return widget["id"] if isinstance(widget, dict) else widget


def capture_profile(name):
    from paleta import BASELINE, SCHEME, read_state
    from workstation import ROTATION_PRIORITIES, capture_dock, read_key

    script = (Path(__file__).parent / "plasma-capture.js").read_text(encoding="utf-8")
    with lock():
        panels = json.loads(evaluate(script))
        scheme = read_key("kdeglobals", "General", "ColorScheme") or "BreezeLight"
        theme = read_key("plasmarc", "Theme", "name") or "default"
        accent = read_key("kdeglobals", "General", "AccentColor")
        if scheme == SCHEME:
            base = read_state(BASELINE)
            scheme = base.get("scheme", "BreezeDark")
            accent = base.get("accent", accent)
        channels = accent.split(",")[:3]
        accent = "#" + "".join(f"{int(value):02x}" for value in channels) if (
            len(channels) == 3 and all(value.isdecimal() and int(value) <= 255 for value in channels)
        ) else "#3daee9"
        integrations = capture_dock()
        priorities = read_state(PALETTE_PROFILE).get("priorities", {})
        integrations.update({option: priorities.get(role, "inherit")
                             for option, role in ROTATION_PRIORITIES.items()})
        profile = {"name": name, "description": "Capturado do layout atual do Plasma.",
                   "scheme": scheme, "theme": theme, "accent": accent, "wallpaper": "",
                   "panels": panels, "integrations": integrations}
        validate(profile)
        return profile


def installed_appearance(name, folder, suffix, presets):
    if name in presets:
        return True
    if not isinstance(name, str) or not name or Path(name).name != name or name.startswith((".", "-")):
        return False
    return any((root / folder / (name + suffix)).exists()
               for root in (DATA.parent, Path("/usr/local/share"), Path("/usr/share")))


def valid_widget(widget):
    identifier = widget.get("id") if isinstance(widget, dict) else widget
    if not isinstance(identifier, str) or not identifier:
        return False
    if isinstance(widget, str):
        return True
    if not isinstance(widget, dict) or not all(isinstance(widget.get(key, ""), str)
                                               for key in ("shortcut", "background")):
        return False
    return all(isinstance(section["group"], list) and
               all(isinstance(group, str) for group in section["group"]) and
               isinstance(section["entries"], list) and
               all(isinstance(entry, list) and len(entry) == 2 and
                   isinstance(entry[0], str) and isinstance(entry[1], (str, bool, int, float))
                   for entry in section["entries"])
               for section in widget.get("config", []))


def validate(profile):
    from workstation import validate_options

    validate_options(profile.get("integrations", {}))
    if not str(profile["name"]).strip():
        raise ValueError("Dê um nome ao perfil.")
    if not installed_appearance(profile["theme"], "plasma/desktoptheme", "", THEMES) or not (
        installed_appearance(profile["scheme"], "color-schemes", ".colors", SCHEMES)
    ):
        raise ValueError("Selecione um tema e um esquema de cores válidos.")
    accent = profile["accent"]
    if len(accent) != 7 or accent[0] != "#" or any(
        char not in "0123456789abcdefABCDEF" for char in accent[1:]
    ):
        raise ValueError("Use uma cor de destaque no formato #RRGGBB.")
    for details in profile["panels"]:
        if any(details[prop] not in choices for prop, choices in FLAGS.items()):
            raise ValueError("As opções do painel são inválidas.")
        if not 1 <= details["height"] <= 1000 or not 1 <= details["length"] <= 16384:
            raise ValueError("Confirme as dimensões dos painéis.")
        offset = details.get("offset", 0)
        if not isinstance(offset, int) or not -16384 <= offset <= 16384:
            raise ValueError("Confirme as dimensões dos painéis.")
        if not all(valid_widget(widget) for widget in details["widgets"]):
            raise ValueError("Confirme os widgets dos painéis.")
    wallpaper = profile["wallpaper"]
    if wallpaper and not Path(wallpaper).is_file():
        raise ValueError("O arquivo de papel de parede não está disponível.")


def layout_script(profile, replace):
    configuration = {
        "panels": profile["panels"],
        "replace": replace,
        "wallpaper": Path(profile["wallpaper"]).as_uri() if profile["wallpaper"] else "",
    }
    script = (Path(__file__).parent / "plasma-layout.js").read_text(encoding="utf-8")
    return "const profile = " + json.dumps(configuration, ensure_ascii=True) + ";\n" + script


def apply(profile, replace=False):
    from terminal import save
    from workstation import ROTATION_PRIORITIES, configure, missing_integrations

    validate(profile)
    missing = missing_integrations(profile)
    if missing:
        raise RuntimeError(f"Este perfil precisa de {', '.join(missing)}. "
                           "Instale os componentes ou desative as integrações na configuração do perfil.")
    script = layout_script(profile, replace)
    with lock(), tempfile.TemporaryDirectory(dir=STATE) as temporary:
        pending = Path(temporary)
        evaluate("print('ready');")
        command("systemctl", "--user", "is-active", SERVICE)
        snapshot(pending)
        try:
            command("plasma-apply-desktoptheme", profile["theme"])
            command("plasma-apply-colorscheme", profile["scheme"])
            command("plasma-apply-colorscheme", "-a", profile["accent"])
            configure(profile)
            result = evaluate(script)
            if "PAINEL_KDE_OK" not in result:
                raise RuntimeError(result or "O Plasma não confirmou o novo layout.")
            priorities = {role: profile.get("integrations", {}).get(option, "inherit")
                          for option, role in ROTATION_PRIORITIES.items()}
            save(PALETTE_PROFILE, json.dumps({"priorities": priorities, "revision": time.time_ns()}) + "\n")
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as error:
            try:
                restore_from(pending)
            except (RuntimeError, OSError, subprocess.SubprocessError) as recovery:
                preserved = STATE / f"recuperacao-{time.time_ns()}"
                shutil.copytree(pending, preserved)
                raise RuntimeError(f"{error}\n{recovery}\nCópia de recuperação em {preserved}.") from error
            raise
        previous = STATE / "anterior-substituido"
        if previous.exists():
            shutil.rmtree(previous)
        if BACKUP.exists():
            BACKUP.rename(previous)
        pending.rename(BACKUP)
        if previous.exists():
            shutil.rmtree(previous)
