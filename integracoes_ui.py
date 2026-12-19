"""Opções dos componentes que acompanham um perfil."""
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                             QLabel, QLineEdit, QSpinBox, QTabWidget, QVBoxLayout, QWidget)

from workstation import DOCK_VALUES, KV_THEMES, ROTATION_PRIORITIES, integration

PRIORITY_CHOICES = {"inherit": "Seguir a regra global", "theme": "Manter a cor do tema",
                    "wallpaper": "Usar a cor do papel de parede"}

CHOICES = {
    **dict.fromkeys(ROTATION_PRIORITIES, PRIORITY_CHOICES),
    "dock": {"keep": "Manter o atual", "native": "Painéis nativos", "krema": "Krema com zoom parabólico"},
    "edge": {0: "Topo", 1: "Base", 2: "Esquerda", 3: "Direita"},
    "visibility": {0: "Sempre visível", 1: "Recolher com animação", 2: "Desviar de janelas"},
    "background": {0: "Tema do Plasma", 1: "Transparente", 2: "Tonalizado", 3: "Acrílico"},
    "animation": {0: "Natural", 1: "Rápida", 2: "Suave", 3: "Instantânea"},
    "terminal_engine": {"konsole": "Konsole", "ghostty": "Ghostty"},
    "terminal_header": {"tabs": "Integrado às abas", "native": "Título e menu", "hidden": "Oculto"},
    "dolphin": {"keep": "Manter o atual", "normal": "Estilo KDE", "glass": "Translúcido (Kvantum)"},
    "dolphin_theme": {value: value for value in KV_THEMES},
    "borderless": {"keep": "Manter a configuração", "true": "Ocultar a borda ao maximizar",
                   "false": "Preservar a borda ao maximizar"},
}

LABELS = {
    "rotation_accent": "Destaques e seleções", "rotation_surfaces": "Janelas e launcher",
    "rotation_titlebars": "Barras de título", "rotation_terminal": "Ghostty",
    "dock": "Implementação", "launchers": "IDs fixados (.desktop)", "edge": "Borda", "visibility": "Visibilidade", "size": "Ícones",
    "spacing": "Espaço entre ícones", "zoom": "Zoom máximo", "dock_opacity": "Opacidade do fundo",
    "background": "Fundo", "margin": "Margem flutuante", "show_delay": "Atraso para mostrar",
    "hide_delay": "Atraso para recolher", "animation": "Animação", "float": "Dock flutuante",
    "peek": "Prévia de janelas no dock", "reserve": "Reservar espaço para o dock",
    "terminal": "Usar o terminal e as cores deste perfil", "terminal_engine": "Terminal padrão",
    "terminal_header": "Barra do Ghostty", "terminal_opacity": "Opacidade",
    "terminal_size": "Tamanho", "terminal_font": "Fonte", "dolphin": "Aparência",
    "dolphin_theme": "Tema Kvantum", "dolphin_opacity": "Opacidade",
    "firefox": "Sincronizar claro/escuro com o Firefox",
    "borderless": "Janelas maximizadas", "blur": "Ativar desfoque do KWin",
}


class IntegrationsDialog(QDialog):
    def __init__(self, parent, options):
        super().__init__(parent)
        self.setWindowTitle("Dock, aplicativos e janelas")
        self.values = integration(**options)
        self.controls = {}
        outer = QVBoxLayout(self)
        tabs = QTabWidget()
        outer.addWidget(tabs)
        sections = {
            "Krema": ("dock", "edge", "visibility", "size", "spacing", "zoom", "launchers",
                      "reserve", "peek"),
            "Fundo e animação": ("background", "dock_opacity", "float", "margin", "show_delay",
                                "hide_delay", "animation"),
            "Terminal": ("terminal", "terminal_engine", "terminal_header", "terminal_font", "terminal_size", "terminal_opacity"),
            "Dolphin": ("dolphin", "dolphin_theme", "dolphin_opacity", "blur"),
            "Firefox e janelas": ("firefox", "borderless"),
            "Rotação de cores": tuple(ROTATION_PRIORITIES),
        }
        for title, keys in sections.items():
            tab = QWidget()
            form = QFormLayout(tab)
            for key in keys:
                control = self.make_control(key)
                if isinstance(control, QCheckBox):
                    form.addRow(control)
                else:
                    form.addRow(LABELS[key], control)
                self.controls[key] = control
            tabs.addTab(tab, title)
        info = QLabel("O botão Aplicar ao Plasma também aplica estas opções. "
                      "Reabra Dolphin ou Konsole para carregar os seus estilos.")
        info.setWordWrap(True)
        outer.addWidget(info)
        actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        actions.accepted.connect(self.accept)
        actions.rejected.connect(self.reject)
        outer.addWidget(actions)

    def make_control(self, key):
        value = self.values[key]
        if key in CHOICES:
            control = QComboBox()
            for identifier, caption in CHOICES[key].items():
                control.addItem(caption, identifier)
            control.setCurrentIndex(control.findData(value))
        elif isinstance(value, bool):
            control = QCheckBox(LABELS[key])
            control.setChecked(value)
        elif isinstance(value, int):
            control = QSpinBox()
            if key in DOCK_VALUES:
                _, low, high = DOCK_VALUES[key]
            else:
                low, high = (7, 30) if key == "terminal_size" else (35, 100)
            control.setRange(low, high)
            control.setValue(value)
            if key == "zoom" or key.endswith("opacity"):
                control.setSuffix(" %")
            elif key in ("show_delay", "hide_delay"):
                control.setSuffix(" ms")
            elif key == "terminal_size":
                control.setSuffix(" pt")
            else:
                control.setSuffix(" px")
        else:
            control = QLineEdit(value)
        return control

    def result_options(self):
        result = {}
        for key, control in self.controls.items():
            if isinstance(control, QComboBox):
                result[key] = control.currentData()
            elif isinstance(control, QCheckBox):
                result[key] = control.isChecked()
            elif isinstance(control, QSpinBox):
                result[key] = control.value()
            else:
                result[key] = control.text()
        return result
