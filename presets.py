"""Perfis prontos do Plasma e opções do editor."""
from pathlib import Path

WIDGETS = {
    "kickoff": "Menu de aplicativos",
    "kicker": "Menu compacto",
    "icontasks": "Dock de aplicativos",
    "panelspacer": "Espaçador flexível",
    "systemtray": "Bandeja do sistema",
    "digitalclock": "Relógio",
    "pager": "Áreas de trabalho",
    "showdesktop": "Mostrar área de trabalho",
    "milou": "Busca",
    "systemmonitor.cpu": "Uso da CPU",
}

EDGES = {"top": "Topo", "bottom": "Base", "left": "Esquerda", "right": "Direita"}
LENGTHS = {"fit": "Ajustar ao conteúdo", "fill": "Toda a borda", "custom": "Fixo"}
ALIGNMENTS = {"center": "Centro", "left": "Início da borda", "right": "Fim da borda"}
VISIBILITY = {"none": "Sempre visível", "autohide": "Recolher com animação",
              "dodgewindows": "Desviar de janelas", "windowsgobelow": "Sobrepor janelas"}
OPACITIES = {"adaptive": "Adaptável", "translucent": "Translúcida", "opaque": "Opaca"}
THEMES = {"default": "Brisa adaptável", "breeze-dark": "Brisa escura",
          "breeze-light": "Brisa clara", "oxygen": "Oxigênio", "air": "Air"}
SCHEMES = {"BreezeDark": "Brisa escura", "BreezeLight": "Brisa clara",
           "BreezeClassic": "Brisa clássica", "OxygenDark": "Oxigênio escuro",
           "OxygenCold": "Oxigênio frio", "Oxygen": "Oxigênio"}

PALETTES = {
    "Ardósia": ("BreezeDark", "breeze-dark", "#91a8e3"),
    "Geada": ("BreezeLight", "breeze-light", "#24647b"),
    "Musgo": ("BreezeDark", "breeze-dark", "#9cc88e"),
    "Âmbar": ("OxygenDark", "oxygen", "#e3af69"),
    "Íris": ("BreezeDark", "breeze-dark", "#b8a2fc"),
    "Papel": ("BreezeClassic", "air", "#9e532f"),
    "Aço": ("OxygenCold", "default", "#3979a2"),
    "Coral": ("BreezeDark", "default", "#ff938b"),
}


def panel(location="bottom", widgets=("kickoff", "icontasks"), *, height=48,
          hiding="autohide", floating=True, lengthMode="fit", alignment="center",
          opacity="adaptive", length=480):
    return dict(location=location, widgets=list(widgets), height=height, hiding=hiding,
                floating=floating, lengthMode=lengthMode, alignment=alignment,
                opacity=opacity, length=length)


def preset(name, description, palette, *panels):
    scheme, theme, accent = PALETTES[palette]
    return dict(name=name, description=description, scheme=scheme, theme=theme, accent=accent,
                wallpaper="", panels=list(panels), integrations={"dock": "native"})


PRESETS = [
    preset("Horizonte", "Barra fina no topo e dock central que se recolhe.", "Ardósia",
           panel("top", ("kickoff", "pager", "panelspacer", "systemtray", "digitalclock"),
                 height=30, hiding="none", lengthMode="fill"),
           panel(widgets=("icontasks",), height=54)),
    preset("Silêncio", "Dock compacto sob demanda e busca pelo teclado.", "Musgo",
           panel(widgets=("kicker", "icontasks"), height=42, opacity="translucent")),
    preset("Margem", "Faixa esquerda contínua. Maximiza o espaço vertical das janelas.", "Geada",
           panel("left", ("kickoff", "icontasks", "panelspacer", "systemtray", "digitalclock"),
                 height=50, hiding="none", floating=False, lengthMode="fill")),
    preset("Constelação", "Dois painéis pequenos em bordas opostas.", "Íris",
           panel("top", ("pager", "digitalclock"), height=34, hiding="none",
                 alignment="right", opacity="translucent"),
           panel("left", ("kickoff", "icontasks", "systemtray"), height=49, hiding="dodgewindows")),
    preset("Estação", "Barra inferior única com aplicativos, áreas e bandeja.", "Aço",
           panel("bottom", ("kickoff", "pager", "icontasks", "panelspacer", "systemtray", "digitalclock"),
                 height=36, hiding="none", floating=False, lengthMode="fill", opacity="opaque")),
    preset("Mostrador", "Relógio e bandeja centralizados em cima. Apps no KRunner.", "Papel",
           panel("top", ("systemtray", "digitalclock"), height=34,
                 hiding="windowsgobelow", opacity="translucent")),
    preset("Arcade", "Dock largo no topo e monitor de CPU em um canto.", "Âmbar",
           panel("top", ("kickoff", "icontasks", "systemtray"), height=60,
                 hiding="dodgewindows", lengthMode="custom", length=660),
           panel("bottom", ("systemmonitor.cpu", "digitalclock"), height=34,
                 hiding="none", alignment="right")),
    preset("Coral", "Dock que se recolhe à direita e faixa inferior no outro canto.", "Coral",
           panel("right", ("kickoff", "icontasks"), height=58, opacity="translucent"),
           panel("bottom", ("showdesktop", "pager", "digitalclock"), height=34,
                 hiding="none", alignment="left")),
]

# Use as imagens distribuídas com Plasma quando o pacote está instalado.

WALLPAPER_PACKAGES = (
    "MilkyWay", "Canopee", "IceCold", "DarkestHour", "Grey", "Honeywave", "EveningGlow", "Coast",
)
for profile, package in zip(PRESETS, WALLPAPER_PACKAGES):
    images = Path("/usr/share/wallpapers") / package / "contents/images"
    landscape = sorted(path for path in images.glob("*") if path.stem.split("x")[0].isdigit()
                       and int(path.stem.split("x")[0]) >= 2400)
    if landscape:
        profile["wallpaper"] = str(landscape[0])

# Os perfis com dock de zoom usam o Krema e deixam o painel nativo para status.
SCHEMES.update({
    "KvMojave": "Mojave escuro", "KvMojaveLight": "Mojave claro", "KvRoughGlass": "Vidro",
    "KvArcDark": "Arc escuro", "KvDarkRed": "Vermelho escuro", "KvCyan": "Ciano",
    "KvFlatLight": "Claro plano", "KvYaru": "Yaru",
})
PALETTES.update({
    "Vidro": ("KvMojave", "breeze-dark", "#80dfcb"),
    "Marfim": ("KvMojaveLight", "breeze-light", "#357eab"),
    "Brasa": ("KvDarkRed", "breeze-dark", "#fb7b76"),
    "Cobalto": ("KvArcDark", "default", "#73aaf4"),
    "Lago": ("KvCyan", "breeze-dark", "#7fdad9"),
    "Açafrão": ("KvYaru", "default", "#f49764"),
})


def expanded(name, description, palette_name, app_theme, *panels, **options):
    result = preset(name, description, palette_name, *panels)
    result["integrations"] = dict({
        "dock": "krema", "terminal": True, "dolphin": "glass", "dolphin_theme": app_theme,
        "firefox": True, "blur": True,
    }, **options)
    return result


PRESETS[0:0] = [
    expanded("Maré de Vidro", "Dock parabólico que se esconde, faixa superior rente e aplicativos translúcidos.",
             "Vidro", "KvMojave",
             panel("top", ("kickoff", "pager", "panelspacer", "systemtray", "digitalclock"),
                   height=29, floating=False, hiding="none", lengthMode="fill"),
             visibility=2, zoom=180, terminal_engine="ghostty", terminal_opacity=84, dolphin_opacity=91, background=2),
    expanded("Órbita", "Tela inteira para janelas maximizadas. Dock lateral e barra revelados na borda.",
             "Cobalto", "KvArcDark",
             panel("top", ("kickoff", "pager", "panelspacer", "systemtray", "digitalclock"),
                   height=28, floating=False, hiding="autohide", lengthMode="fill"),
             edge=2, size=44, visibility=1, borderless="true", zoom=175, margin=6),
    expanded("Marfim", "Tema claro, dock com zoom suave e relógio compacto no topo.",
             "Marfim", "KvMojaveLight",
             panel("top", ("systemtray", "digitalclock"), height=30, floating=False, hiding="autohide",
                   alignment="right"),
             zoom=160, animation=2, dock_opacity=84, terminal_opacity=89, background=3),
    expanded("Brasa", "Dock à direita sem fundo e faixa de status que desvia das janelas.",
             "Brasa", "KvDarkRed",
             panel("bottom", ("pager", "systemtray", "digitalclock"), height=33,
                   hiding="dodgewindows", floating=False, alignment="left"),
             edge=3, size=53, zoom=188, background=1, borderless="true", terminal_opacity=83),
    expanded("Lago", "Faixa mínima rente no topo, dock estreito com zoom rápido e terminal azulado.",
             "Lago", "KvCyan",
             panel("top", ("kickoff", "panelspacer", "systemtray", "digitalclock"),
                   height=25, floating=False, hiding="none", lengthMode="fill"),
             size=36, spacing=2, zoom=152, animation=1, float=False, terminal_opacity=90),
    expanded("Mesa tipográfica", "Perfil sem dock, navegação pelo teclado e terminal em primeiro plano.",
             "Açafrão", "KvYaru",
             panel("top", ("pager", "panelspacer", "digitalclock"), height=26,
                   floating=False, hiding="none", lengthMode="fill"),
             dock="native", terminal_font="monospace", terminal_size=13, terminal_opacity=97,
             dolphin="normal"),
]
