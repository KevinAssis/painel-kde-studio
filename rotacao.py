"""Rotação do papel de parede com uma fila ponderada por ciclo."""
import argparse
from collections import Counter
from hashlib import file_digest
import heapq
import json
from pathlib import Path
import random
import signal
import subprocess
from threading import Event
import time

from plasma import CONFIG, PALETTE_PROFILE, STATE, evaluate

SETTINGS = CONFIG / "painel-kde" / "rotacao.json"
PROGRESS = STATE / "rotacao-ciclo.json"
SERVICE = "painel-kde-rotacao.service"
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".avif", ".jxl", ".bmp", ".gif", ".tiff", ".tif", ".svg", ".heic", ".heif"}


def read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def write(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(document, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def library(entries, deduplicate=False):
    """Uma imagem em listas sobrepostas recebe o peso da pasta mais específica."""
    groups = {}
    seen = set()
    ordered = sorted(entries, key=lambda entry: len(Path(entry["path"]).resolve().parts), reverse=True)
    for entry in ordered:
        root = Path(entry["path"]).expanduser().resolve()
        files = root.rglob("*") if entry.get("recursive", True) else root.glob("*")
        images = []
        for path in sorted(files):
            if path.suffix.lower() not in EXTENSIONS or not path.is_file():
                continue
            canonical = str(path.resolve())
            if canonical not in seen:
                images.append(canonical)
                seen.add(canonical)
        if images:
            groups[str(root)] = (images, entry["weight"])
    if deduplicate:
        groups = distinct_images(groups)
    return groups


def distinct_images(groups):
    sizes = {}
    for images, _ in groups.values():
        for image in images:
            try:
                sizes[image] = Path(image).stat().st_size
            except OSError:
                continue
    counts = Counter(sizes.values())
    seen = set()
    distinct = {}
    for group, (images, weight) in groups.items():
        unique = []
        for image in images:
            if image not in sizes:
                continue
            size = sizes[image]
            if counts[size] > 1:
                try:
                    with Path(image).open("rb") as source:
                        identity = (size, file_digest(source, "sha256").digest())
                except OSError:
                    continue
                if identity in seen:
                    continue
                seen.add(identity)
            unique.append(image)
        if unique:
            distinct[group] = (unique, weight)
    return distinct


def group_order(counts, previous=None, rng=random):
    """Minimize adjacências e distribua repetições inevitáveis ao longo do ciclo."""
    if not counts:
        return
    largest = max(counts, key=counts.get)
    others = sum(counts.values()) - counts[largest]
    if counts[largest] > others + 1:
        remainder = dict(counts)
        dominant = remainder.pop(largest)
        gaps, extra = divmod(dominant, others + 1)
        longer = set(rng.sample(range(others + 1), extra))
        for index, other in enumerate(group_order(remainder, previous, rng)):
            yield from (largest for _ in range(gaps + (index in longer)))
            yield other
        yield from (largest for _ in range(gaps + (others in longer)))
        return
    heap = [(-count, rng.random(), group) for group, count in counts.items()]
    heapq.heapify(heap)
    while heap:
        count, tie, group = heapq.heappop(heap)
        if group == previous and heap:
            alternative = heapq.heappop(heap)
            heapq.heappush(heap, (count, tie, group))
            count, tie, group = alternative
        yield group
        previous = group
        if count < -1:
            heapq.heappush(heap, (count + 1, rng.random(), group))


def image_order(images, weight, last=None, rng=random):
    """Cada rodada interna visita todas as imagens da pasta uma vez."""
    last_index = {last: len(images) - 1}
    for _ in range(weight):
        current = list(images)
        rng.shuffle(current)
        # A primeira metade evita a segunda metade da rodada anterior.
        midpoint = len(current) // 2
        current.sort(key=lambda path: last_index.get(path, -1) >= midpoint)
        yield from current
        last_index = {path: index for index, path in enumerate(current)}


def cycle(groups, previous=None, rng=random):
    counts = {group: len(images) * weight for group, (images, weight) in groups.items()}
    last_group, last_file = previous or (None, None)
    images = {group: image_order(paths, weight, last_file if group == last_group else None, rng)
              for group, (paths, weight) in groups.items()}
    return [(group, next(images[group])) for group in group_order(counts, last_group, rng)]


def wallpaper(filename):
    uri = json.dumps(Path(filename).as_uri())
    return evaluate(f"""
        const targets = desktopsForActivity(currentActivity()).filter(d => d.screen >= 0);
        if (!targets.length) throw new Error("Nenhuma tela no Plasma.");
        for (const desktop of targets) {{
            desktop.wallpaperPlugin = "org.kde.image";
            desktop.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
            desktop.writeConfig("Image", {uri});
            desktop.reloadConfig();
        }}
        print("ROTACAO_OK");
    """).strip() == "ROTACAO_OK"


def run():
    wake = Event()
    signal.signal(signal.SIGUSR1, lambda *_: wake.set())
    progress = read(PROGRESS, {})
    notified = None
    last_palette = None
    while True:
        forced = wake.is_set()
        wake.clear()
        config = read(SETTINGS, {"folders": [], "minutes": 15})
        folders = config["folders"]
        if "palette_mode" in config or PALETTE_PROFILE.is_file():
            from paleta import apply_wallpaper_palette, current_wallpaper, settings, wallpaper_roles

            options = settings(config, read(PALETTE_PROFILE, {}))
            follows_wallpaper = any(wallpaper_roles(options).values())
            filename = None
            if follows_wallpaper:
                try:
                    filename = current_wallpaper()
                except (RuntimeError, ValueError, OSError, subprocess.SubprocessError):
                    pass
            signature = (filename, options)
            if signature != last_palette and (filename or not follows_wallpaper):
                try:
                    accent = apply_wallpaper_palette(filename, options)
                    if accent:
                        print(f"Paleta · {accent}", flush=True)
                except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as error:
                    if str(error) != "Outra alteração do Plasma está em andamento.":
                        print(f"Paleta · {str(error).splitlines()[0]}", flush=True)
                        last_palette = signature
                else:
                    last_palette = signature
        if not folders:
            message = "À espera de pastas configuradas no Painel KDE."
            if notified != message:
                print(message, flush=True)
                notified = message
            wake.wait(15)
            continue
        deduplicate = config.get("deduplicate", False)
        unchanged = (progress.get("folders") == folders
                     and progress.get("deduplicate", False) == deduplicate)
        delay = progress.get("at", 0) + config["minutes"] * 60 - time.time() if unchanged else 0
        if delay > 0 and not forced:
            wake.wait(min(15, delay))
            continue
        if not unchanged or progress.get("index", 0) >= len(progress.get("queue", [])):
            queue = cycle(library(folders, deduplicate), progress.get("last"))
            if not queue:
                message = "Aguardando imagens nas pastas configuradas."
                if notified != message:
                    print(message, flush=True)
                    notified = message
                wake.wait(30)
                continue
            progress = {"folders": folders, "deduplicate": deduplicate, "queue": queue, "index": 0,
                        "last": progress.get("last"), "at": 0,
                        "cycle": progress.get("cycle", 0) + 1}
            write(PROGRESS, progress)
        index = progress["index"]
        group, filename = progress["queue"][index]
        if not Path(filename).is_file():
            progress["index"] += 1
            progress["at"] = 0
            write(PROGRESS, progress)
            continue
        try:
            if not wallpaper(filename):
                raise RuntimeError("O Plasma não confirmou o papel de parede.")
        except (RuntimeError, OSError, subprocess.SubprocessError):
            message = "Aguardando uma sessão Plasma Wayland disponível."
            if notified != message:
                print(message, flush=True)
                notified = message
            wake.wait(15)
            continue
        progress.update(index=index + 1, last=(group, filename), at=time.time())
        write(PROGRESS, progress)
        notified = None
        print(f"Ciclo {progress['cycle']} · {index + 1}/{len(progress['queue'])} · {Path(filename).name}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    run()
