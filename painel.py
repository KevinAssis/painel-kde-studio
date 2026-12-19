#!/usr/bin/env python3
"""Estúdio de perfis para KDE Plasma 6."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import random
import subprocess
import sys

from PyQt6.QtCore import QObject, QRectF, QSize, Qt, QThread, pyqtSignal
from PyQt6.QtGui import (QAction, QColor, QFont, QImage, QImageReader, QKeySequence,
                         QLinearGradient, QPainter, QPainterPath)
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QColorDialog, QComboBox, QDialog, QFileDialog, QFormLayout, QInputDialog,
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMainWindow,
    QMessageBox, QPushButton, QScrollArea, QSpinBox, QSplitter, QVBoxLayout,
    QWidget,
)

import plasma
from integracoes_ui import IntegrationsDialog
from rotacao import SETTINGS as ROTATION_SETTINGS, read as read_rotation
from rotacao_ui import RotationDialog
from workstation import DARK_SCHEMES, missing_integrations
from presets import (ALIGNMENTS, EDGES, LENGTHS, OPACITIES, PALETTES, PRESETS, SCHEMES,
                     THEMES, VISIBILITY, WIDGETS, panel)

STYLES = """
QMainWindow, QWidget#root, QWidget#editorPage { background: #101419; color: #eaf0f0; }
QWidget { font-family: "Inter", "Noto Sans"; font-size: 13px; color: #eaf0f0; }
QLabel#brand { font-size: 25px; font-weight: 700; }
QLabel#title { font-size: 26px; font-weight: 700; }
QLabel[muted="true"] { color: #a9b9bb; }
QLabel[section="true"] { color: #c7d7d3; font-weight: 700; }
QListWidget, QLineEdit, QComboBox, QSpinBox, QTextEdit {
    background: #171e24; border: 1px solid #303b43; border-radius: 6px; padding: 5px;
    selection-background-color: #344c49; selection-color: #f0faf5;
}
QListWidget#profiles { padding: 5px; }
QListWidget#profiles::item { padding: 9px 8px; border-radius: 4px; }
QComboBox QAbstractItemView { background: #182127; color: #eaf0f0; }
QFrame#card { background: #141a20; border: 1px solid #29363e; border-radius: 10px; }
QPushButton { background: #202a31; border: 1px solid #35444a; border-radius: 6px; padding: 7px 11px; }
QPushButton:hover { background: #293b41; border-color: #516767; }
QPushButton:focus, QComboBox:focus, QLineEdit:focus { border-color: #8fd5bd; }
QPushButton#primary { background: #9ce1c6; border-color: #9ce1c6; color: #102621; font-weight: 700; }
QPushButton#primary:hover { background: #b9f1da; }
QPushButton:disabled { color: #819295; background: #20282d; }
QScrollArea { background: #101419; border: 0; }
QScrollBar:vertical { background: #171e24; width: 9px; }
QScrollBar:horizontal { background: #171e24; height: 9px; }
QScrollBar::handle { background: #485b61; min-height: 24px; min-width: 24px; border-radius: 4px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0px; height: 0px; }
QSplitter::handle { background: #26333a; }
"""


def label(value, role="muted"):
    item = QLabel(value)
    item.setProperty(role, True)
    return item


def button(caption, callback, name=""):
    result = QPushButton(caption)
    result.setObjectName(name)
    result.clicked.connect(callback)
    return result


def combo(choices):
    result = QComboBox()
    result.setMinimumContentsLength(8)
    result.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    for value, title in choices.items():
        result.addItem(title, value)
    return result


def choose(control, value):
    control.setCurrentIndex(control.findData(value))


def spin(low, high):
    item = QSpinBox()
    item.setRange(low, high)
    item.setSuffix(" px")
    return item


class Preview(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(310, 183)
        self.profile = PRESETS[0]
        self.file = None
        self.picture = QImage()
        self.symbols = ("◆", "◈", "◉", "▣", "✦")

    def show_profile(self, profile):
        self.profile = profile
        if self.file != profile["wallpaper"]:
            self.file = profile["wallpaper"]
            self.picture = QImage()
            if self.file:
                reader = QImageReader(self.file)
                reader.setAutoTransform(True)
                size = reader.size()
                if size.isValid():
                    size.scale(QSize(960, 640), Qt.AspectRatioMode.KeepAspectRatio)
                    reader.setScaledSize(size)
                self.picture = reader.read()
        self.update()

    def paintEvent(self, event):
        canvas = QPainter(self)
        canvas.setRenderHint(QPainter.RenderHint.Antialiasing)
        canvas.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        area = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        clipping = QPainterPath()
        clipping.addRoundedRect(area, 9, 9)
        canvas.setClipPath(clipping)
        accent = QColor(self.profile["accent"])
        if not accent.isValid():
            accent = QColor("#91a8e3")
        light = self.profile["scheme"] not in DARK_SCHEMES
        if self.picture.isNull():
            gradient = QLinearGradient(area.topLeft(), area.bottomRight())
            gradient.setColorAt(0, QColor("#17272f") if not light else QColor("#dce5df"))
            gradient.setColorAt(1, accent.darker(280) if not light else accent.lighter(205))
            canvas.fillRect(area, gradient)
        else:
            source = QRectF(self.picture.rect())
            scale = max(area.width() / source.width(), area.height() / source.height())
            crop = QRectF(0, 0, area.width() / scale, area.height() / scale)
            crop.moveCenter(source.center())
            canvas.drawImage(area, self.picture, crop)

        scale = max(0.30, area.width() / 1280)
        for spec in self.profile["panels"]:
            vertical = spec["location"] in ("left", "right")
            available = area.height() if vertical else area.width()
            width = max(15, spec["height"] * scale)
            margin = 6 if spec["floating"] else 0
            fit = max(52, sum(4 if w == "icontasks" else 1 for w in spec["widgets"]) * width)
            lengths = {"fill": available - margin * 2, "fit": fit, "custom": spec["length"] * scale}
            length = min(available - margin * 2, lengths[spec["lengthMode"]])
            offset = {"left": margin, "right": available - margin - length,
                      "center": (available - length) / 2}[spec["alignment"]]
            if vertical:
                x = area.left() + margin if spec["location"] == "left" else area.right() - width - margin
                rect = QRectF(x, area.top() + offset, width, length)
            else:
                y = area.top() + margin if spec["location"] == "top" else area.bottom() - width - margin
                rect = QRectF(area.left() + offset, y, length, width)
            ink = QColor("#222e33" if light else "#eef5f3")
            background = QColor("#edf5f0" if light else "#121b25")
            background.setAlpha({"opaque": 255, "adaptive": 235, "translucent": 175}[spec["opacity"]])
            canvas.setPen(Qt.PenStyle.NoPen)
            canvas.setBrush(background)
            radius = min(width / 3, 7) if spec["floating"] else 0
            canvas.drawRoundedRect(rect, radius, radius)
            widgets = [plasma.widget_id(widget).removeprefix("org.kde.plasma.") for widget in spec["widgets"]]
            self.draw_widgets(canvas, rect, widgets, vertical, accent, ink)

        dock = self.profile.get("integrations", {})
        if dock.get("dock") == "krema":
            self.draw_dock(canvas, area, scale, dock, accent, light)

    def draw_dock(self, canvas, area, scale, options, accent, light):
        icon = max(13, options.get("size", 48) * scale)
        spacing = max(3, options.get("spacing", 6) * scale)
        zoom = options.get("zoom", 172) / 100
        sizes = [icon, icon * (1 + (zoom - 1) / 2), icon * zoom,
                 icon * (1 + (zoom - 1) / 2), icon]
        length = sum(sizes) + spacing * (len(sizes) + 1)
        thickness = icon + spacing * 2
        edge = options.get("edge", 1)
        vertical = edge in (2, 3)
        margin = options.get("margin", 8) * scale if options.get("float", True) else 0
        if vertical:
            x = area.left() + margin if edge == 2 else area.right() - margin - thickness
            rect = QRectF(x, area.center().y() - length / 2, thickness, length)
        else:
            y = area.top() + margin if edge == 0 else area.bottom() - margin - thickness
            rect = QRectF(area.center().x() - length / 2, y, length, thickness)
        if options.get("background", 2) != 1:
            body = QColor("#ecf5f1" if light else "#132126")
            body.setAlphaF(options.get("dock_opacity", 72) / 100)
            canvas.setPen(Qt.PenStyle.NoPen)
            canvas.setBrush(body)
            canvas.drawRoundedRect(rect, 8, 8)
        offset = spacing
        swatches = [accent, QColor("#7fc4a2"), QColor("#dfab77"), QColor("#8da9d9"), QColor("#ca8fc5")]
        for size, symbol, swatch in zip(sizes, self.symbols, swatches):
            if vertical:
                x = rect.left() + spacing if edge == 2 else rect.right() - spacing - size
                tile = QRectF(x, rect.top() + offset, size, size)
            else:
                y = rect.top() + spacing if edge == 0 else rect.bottom() - spacing - size
                tile = QRectF(rect.left() + offset, y, size, size)
            canvas.setPen(Qt.PenStyle.NoPen)
            canvas.setBrush(swatch)
            canvas.drawRoundedRect(tile, size / 4, size / 4)
            font = QFont()
            font.setPixelSize(max(7, round(size * 0.48)))
            canvas.setFont(font)
            canvas.setPen(QColor("#18252b"))
            canvas.drawText(tile, Qt.AlignmentFlag.AlignCenter, symbol)
            offset += size + spacing

    def draw_widgets(self, canvas, rect, widgets, vertical, accent, ink):
        canvas.save()
        canvas.setClipRect(rect, Qt.ClipOperation.IntersectClip)
        symbols = {"kickoff": "◆", "kicker": "◆", "digitalclock": "18:42", "systemtray": "▾ ◦",
                   "pager": "▦", "milou": "⌕", "showdesktop": "□", "systemmonitor.cpu": "▥"}
        length = rect.height() if vertical else rect.width()
        thickness = rect.width() if vertical else rect.height()
        units = sum(len(self.symbols) if w == "icontasks" else 1 for w in widgets)
        if units:
            step = min(thickness * 0.96, length / units)
            leftover = max(0, length - (units - widgets.count("panelspacer")) * step)
            position = 0 if "panelspacer" in widgets or vertical else (length - units * step) / 2
            font = QFont()
            font.setPixelSize(max(7, int(min(step, thickness) * 0.48)))
            canvas.setFont(font)
            for widget in widgets:
                if widget == "panelspacer":
                    position += leftover / widgets.count("panelspacer")
                    continue
                icons = self.symbols if widget == "icontasks" else (symbols.get(widget, "◦"),)
                for symbol in icons:
                    if vertical:
                        box = QRectF(rect.x(), rect.y() + position, thickness, step)
                    else:
                        box = QRectF(rect.x() + position, rect.y(), step, thickness)
                    canvas.setPen(accent if widget in ("icontasks", "kickoff", "kicker") else ink)
                    canvas.drawText(box, Qt.AlignmentFlag.AlignCenter, symbol)
                    position += step
        canvas.restore()


class Job(QObject):
    done = pyqtSignal(str)

    def __init__(self, operation):
        super().__init__()
        self.operation = operation

    def run(self):
        try:
            self.operation()
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            self.done.emit(str(error))
        else:
            self.done.emit("")


class Studio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Painel KDE")
        self.resize(1170, 810)
        self.setMinimumSize(790, 620)
        self.profile = deepcopy(PRESETS[0])
        self.selected_panel = 0
        self.loading = False
        self.thread = None
        self.entries = []
        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(22, 17, 22, 15)
        outer.setSpacing(14)
        header = QHBoxLayout()
        header.addWidget(QLabel("Painel KDE", objectName="brand"))
        header.addStretch()
        header.addWidget(button("Abrir KRunner", self.open_krunner))
        header.addWidget(button("Rotação de imagens", self.rotation_settings))
        outer.addLayout(header)
        splitter = QSplitter()
        outer.addWidget(splitter, 1)
        splitter.addWidget(self.sidebar())
        splitter.addWidget(self.editor())
        splitter.setSizes([219, 850])
        splitter.setStretchFactor(1, 1)
        footer = QHBoxLayout()
        self.status = label("Selecione um perfil para começar.")
        self.status.setWordWrap(True)
        footer.addWidget(self.status, 1)
        self.restore_button = button("Desfazer aplicação", self.restore)
        footer.addWidget(self.restore_button)
        self.apply_button = button("Aplicar ao Plasma", self.apply, "primary")
        footer.addWidget(self.apply_button)
        outer.addLayout(footer)
        action = QAction("Aplicar ao Plasma", self, shortcut=QKeySequence("Ctrl+Return"))
        action.triggered.connect(self.apply)
        self.addAction(action)
        self.load_entries()
        initial = next((index for index, profile in enumerate(PRESETS) if not missing_integrations(profile)), 0)
        self.profiles.setCurrentRow(initial)
        self.refresh_restore()

    def sidebar(self):
        widget = QWidget()
        widget.setMinimumWidth(190)
        widget.setMaximumWidth(290)
        column = QVBoxLayout(widget)
        column.setContentsMargins(0, 0, 13, 0)
        column.addWidget(label("PERFIS", "section"))
        self.profiles = QListWidget(objectName="profiles")
        self.profiles.currentRowChanged.connect(self.select_profile)
        column.addWidget(self.profiles, 1)
        column.addWidget(button("Novo a partir deste", self.duplicate))
        column.addWidget(button("Salvar layout atual do KDE…", self.capture))
        column.addWidget(button("Salvar nos meus perfis", self.save))
        import_export = QHBoxLayout()
        import_export.addWidget(button("Importar", self.import_profile))
        import_export.addWidget(button("Exportar", self.export_profile))
        column.addLayout(import_export)
        return widget

    def editor(self):
        scrolling = QScrollArea()
        scrolling.setWidgetResizable(True)
        page = QWidget(objectName="editorPage")
        scrolling.setWidget(page)
        column = QVBoxLayout(page)
        column.setContentsMargins(14, 0, 3, 1)
        column.setSpacing(11)
        self.title = QLabel(objectName="title")
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        column.addWidget(self.title)
        self.description = label("")
        self.description.setWordWrap(True)
        self.description.setTextFormat(Qt.TextFormat.PlainText)
        column.addWidget(self.description)
        self.preview = Preview()
        column.addWidget(self.preview, 1)
        columns = QHBoxLayout()
        columns.setSpacing(10)
        columns.addWidget(self.style_editor(), 4)
        columns.addWidget(self.panel_editor(), 6)
        column.addLayout(columns)
        return scrolling

    def style_editor(self):
        box = QFrame(objectName="card")
        column = QVBoxLayout(box)
        column.addWidget(label("APARÊNCIA", "section"))
        form = QFormLayout()
        self.name = QLineEdit()
        self.scheme = combo(SCHEMES)
        self.theme = combo(THEMES)
        self.palette = combo({None: "Escolher uma paleta…", **{name: name for name in PALETTES}})
        self.accent = QLineEdit()
        self.accent.setMaxLength(7)
        color_picker = button("Escolher", self.pick_color)
        accent_row = QHBoxLayout()
        accent_row.addWidget(self.accent)
        accent_row.addWidget(color_picker)
        form.addRow("Nome", self.name)
        form.addRow("Paleta", self.palette)
        form.addRow("Cores", self.scheme)
        form.addRow("Estilo", self.theme)
        form.addRow("Destaque", accent_row)
        column.addLayout(form)
        self.wallpaper = label("Papel de parede atual")
        self.wallpaper.setWordWrap(True)
        column.addWidget(self.wallpaper)
        wallpaper_row = QHBoxLayout()
        wallpaper_row.addWidget(button("Escolher", self.pick_wallpaper))
        wallpaper_row.addWidget(button("Sortear", self.shuffle_wallpaper))
        wallpaper_row.addWidget(button("Manter atual", lambda: self.set_wallpaper("")))
        column.addLayout(wallpaper_row)
        self.replace = QCheckBox("Substituir painéis da tela principal")
        self.replace.setChecked(True)
        column.addWidget(self.replace)
        column.addWidget(button("Dock, aplicativos e janelas…", self.integrations))
        column.addStretch()
        self.name.textChanged.connect(self.update_appearance)
        self.accent.textChanged.connect(self.update_appearance)
        self.scheme.currentIndexChanged.connect(self.update_appearance)
        self.theme.currentIndexChanged.connect(self.update_appearance)
        self.palette.activated.connect(self.set_palette)
        return box

    def panel_editor(self):
        box = QFrame(objectName="card")
        column = QVBoxLayout(box)
        column.addWidget(label("PAINÉIS E DOCKS", "section"))
        options = QHBoxLayout()
        self.panels = QComboBox()
        options.addWidget(self.panels, 1)
        options.addWidget(button("Adicionar", self.add_panel))
        options.addWidget(button("Remover", self.remove_panel))
        column.addLayout(options)
        layouts = QHBoxLayout()
        self.layout_source = combo({p["name"]: p["name"] for p in PRESETS})
        layouts.addWidget(self.layout_source, 1)
        layouts.addWidget(button("Copiar layout", self.mix_layout))
        column.addLayout(layouts)
        controls = QGridLayout()
        self.fields = {
            "location": combo(EDGES), "hiding": combo(VISIBILITY),
            "lengthMode": combo(LENGTHS), "alignment": combo(ALIGNMENTS),
            "height": spin(1, 1000), "length": spin(1, 16384), "opacity": combo(OPACITIES),
            "floating": QCheckBox("Flutuante"),
        }
        for index, (key, title) in enumerate(zip(self.fields, (
            "Borda", "Visibilidade", "Comprimento", "Alinhamento", "Espessura", "Fixo", "Opacidade", "",
        ))):
            control = self.fields[key]
            row, group = divmod(index, 2)
            controls.addWidget(QLabel(title), row, group * 2)
            controls.addWidget(control, row, group * 2 + 1)
            signal = control.currentIndexChanged if isinstance(control, QComboBox) else (
                control.valueChanged if isinstance(control, QSpinBox) else control.toggled
            )
            signal.connect(self.update_panel)
        column.addLayout(controls)
        self.widgets = QListWidget()
        self.widgets.setMinimumHeight(62)
        self.widgets.setMaximumHeight(83)
        column.addWidget(self.widgets)
        widget_row = QHBoxLayout()
        self.widget_source = combo(WIDGETS)
        widget_row.addWidget(self.widget_source, 1)
        for title, callback in (("+", self.add_widget), ("−", self.remove_widget),
                                ("↑", lambda: self.move_widget(-1)), ("↓", lambda: self.move_widget(1))):
            widget_row.addWidget(button(title, callback))
        column.addLayout(widget_row)
        self.panels.currentIndexChanged.connect(self.select_panel)
        return box

    def load_entries(self):
        self.entries = [(profile, None) for profile in PRESETS]
        for path in sorted(plasma.PERSONAL.glob("*.json")):
            try:
                profile = self.read_profile(path)
            except (ValueError, KeyError, TypeError, OSError):
                continue
            self.entries.append((profile, path))
        self.profiles.blockSignals(True)
        self.profiles.clear()
        for profile, path in self.entries:
            self.profiles.addItem(profile["name"] + ("  ·  meu perfil" if path else ""))
        self.profiles.blockSignals(False)

    def select_profile(self, row):
        if row >= 0:
            self.profile = deepcopy(self.entries[row][0])
            self.load_profile()
            self.status.setText("Perfil pronto para editar ou aplicar.")

    def load_profile(self):
        self.loading = True
        self.title.setText(self.profile["name"])
        self.name.setText(self.profile["name"])
        self.description.setText(self.profile.get("description", ""))
        self.description.setVisible(bool(self.description.text()))
        for control, key in ((self.scheme, "scheme"), (self.theme, "theme")):
            value = self.profile[key]
            if control.findData(value) < 0:
                control.addItem(value, value)
            choose(control, value)
        choose(self.palette, None)
        self.accent.setText(self.profile["accent"])
        self.set_wallpaper(self.profile["wallpaper"])
        self.loading = False
        self.refresh_panels()

    def refresh_panels(self, index=0):
        self.panels.blockSignals(True)
        self.panels.clear()
        for number, details in enumerate(self.profile["panels"], 1):
            self.panels.addItem(f"{number}. {EDGES[details['location']]}")
        self.panels.setCurrentIndex(index if self.panels.count() else -1)
        self.panels.blockSignals(False)
        self.select_panel(self.panels.currentIndex())

    def select_panel(self, index):
        self.selected_panel = index
        self.loading = True
        self.widgets.clear()
        for key, control in self.fields.items():
            control.setEnabled(index >= 0)
            if index < 0:
                continue
            value = self.profile["panels"][index][key]
            if isinstance(control, QComboBox):
                choose(control, value)
            elif isinstance(control, QSpinBox):
                control.setValue(value)
            else:
                control.setChecked(value)
        if index >= 0:
            controls = self.profile["panels"][index]
            self.fields["length"].setEnabled(controls["lengthMode"] == "custom")
            identifiers = [plasma.widget_id(widget) for widget in controls["widgets"]]
            self.widgets.addItems([WIDGETS.get(identifier.removeprefix("org.kde.plasma."), identifier)
                                   for identifier in identifiers])
        self.loading = False
        self.preview.show_profile(self.profile)

    def update_panel(self):
        if self.loading or self.selected_panel < 0:
            return
        details = self.profile["panels"][self.selected_panel]
        for key, control in self.fields.items():
            if isinstance(control, QComboBox):
                details[key] = control.currentData()
            elif isinstance(control, QSpinBox):
                details[key] = control.value()
            else:
                details[key] = control.isChecked()
        self.panels.setItemText(self.selected_panel, f"{self.selected_panel + 1}. {EDGES[details['location']]}")
        self.fields["length"].setEnabled(details["lengthMode"] == "custom")
        self.preview.show_profile(self.profile)

    def add_panel(self):
        self.profile["panels"].append(panel())
        self.refresh_panels(len(self.profile["panels"]) - 1)

    def remove_panel(self):
        if self.selected_panel >= 0:
            self.profile["panels"].pop(self.selected_panel)
            index = min(self.selected_panel, len(self.profile["panels"]) - 1)
            self.refresh_panels(index)

    def mix_layout(self):
        source = next(p for p in PRESETS if p["name"] == self.layout_source.currentData())
        self.profile["panels"] = deepcopy(source["panels"])
        dock_keys = {"dock", "launchers", "edge", "visibility", "size", "spacing", "zoom", "dock_opacity",
                     "background", "margin", "show_delay", "hide_delay", "animation", "float",
                     "peek", "reserve"}
        integration = self.profile.setdefault("integrations", {})
        for key in dock_keys:
            integration.pop(key, None)
        integration.update({key: value for key, value in source.get("integrations", {}).items()
                            if key in dock_keys})
        if "dock" not in integration:
            integration["dock"] = "native"
        self.refresh_panels()

    def add_widget(self):
        if self.selected_panel >= 0:
            widgets = self.profile["panels"][self.selected_panel]["widgets"]
            widgets.append(self.widget_source.currentData())
            self.select_panel(self.selected_panel)
            self.widgets.setCurrentRow(len(widgets) - 1)

    def remove_widget(self):
        row = self.widgets.currentRow()
        if row >= 0 and self.selected_panel >= 0:
            widgets = self.profile["panels"][self.selected_panel]["widgets"]
            widgets.pop(row)
            self.select_panel(self.selected_panel)
            self.widgets.setCurrentRow(min(row, len(widgets) - 1))

    def move_widget(self, step):
        row = self.widgets.currentRow()
        if row >= 0 and 0 <= row + step < self.widgets.count():
            widgets = self.profile["panels"][self.selected_panel]["widgets"]
            widgets.insert(row + step, widgets.pop(row))
            self.select_panel(self.selected_panel)
            self.widgets.setCurrentRow(row + step)

    def update_appearance(self):
        if not self.loading:
            self.profile.update(name=self.name.text(), scheme=self.scheme.currentData(),
                                theme=self.theme.currentData(), accent=self.accent.text())
            self.title.setText(self.name.text() or "Novo perfil")
            self.preview.show_profile(self.profile)

    def set_palette(self):
        palette = self.palette.currentData()
        if palette:
            scheme, theme, accent = PALETTES[palette]
            self.loading = True
            choose(self.scheme, scheme)
            choose(self.theme, theme)
            self.accent.setText(accent)
            self.loading = False
            self.update_appearance()

    def pick_color(self):
        color = QColorDialog.getColor(QColor(self.accent.text()), self, "Cor de destaque")
        if color.isValid():
            self.accent.setText(color.name())

    def set_wallpaper(self, filename):
        self.profile["wallpaper"] = filename
        self.wallpaper.setText(Path(filename).name if filename else "Papel de parede atual")
        self.wallpaper.setToolTip(filename)
        self.preview.show_profile(self.profile)

    def library_path(self):
        folders = read_rotation(ROTATION_SETTINGS, {}).get("folders", ())
        if folders:
            common = Path(os.path.commonpath([entry["path"] for entry in folders]))
            if common.is_dir() and common not in (Path("/"), Path.home()):
                return common
        try:
            pictures = Path(plasma.command("xdg-user-dir", "PICTURES"))
        except (OSError, RuntimeError, subprocess.SubprocessError):
            pictures = Path.home() / "Pictures"
        return (pictures if pictures != Path.home() else pictures / "Pictures") / "Papéis de parede"

    def pick_wallpaper(self):
        path = self.library_path()
        filename, _ = QFileDialog.getOpenFileName(self, "Papel de parede",
                                                   str(path if path.exists() else path.parent),
                                                   "Imagens (*.png *.jpg *.jpeg *.webp *.avif *.bmp *.svg *.jxl *.heic *.tiff);;Todos (*)")
        if filename:
            self.set_wallpaper(filename)

    def shuffle_wallpaper(self):
        extensions = {f".{bytes(value).decode().lower()}" for value in QImageReader.supportedImageFormats()}
        selected, count = None, 0
        for root, _, files in os.walk(self.library_path()):
            for filename in files:
                candidate = Path(root) / filename
                if candidate.suffix.lower() in extensions:
                    count += 1
                    if random.randrange(count) == 0:
                        selected = candidate
        if selected:
            self.set_wallpaper(str(selected))
        else:
            self.status.setText("Adicione uma pasta com imagens em Rotação de imagens.")

    def duplicate(self):
        self.profiles.setCurrentRow(-1)
        self.profile["name"] += " (meu perfil)"
        self.profile["description"] = ""
        self.load_profile()
        self.name.setFocus()
        self.name.selectAll()

    @staticmethod
    def read_profile(path):
        data = json.loads(path.read_text(encoding="utf-8"))
        plasma.validate(data)
        return data

    def import_profile(self):
        filename, _ = QFileDialog.getOpenFileName(self, "Importar perfil", "", "Perfil JSON (*.json)")
        if filename:
            try:
                profile = self.read_profile(Path(filename))
            except (ValueError, KeyError, TypeError, OSError) as error:
                self.status.setText(f"Perfil inválido. {error}")
            else:
                self.profiles.setCurrentRow(-1)
                self.profile = profile
                self.load_profile()

    def capture(self):
        if self.thread is not None:
            return
        row = self.profiles.currentRow()
        selected = self.entries[row] if row >= 0 and self.entries[row][1] else None
        suggestion = selected[0]["name"] if selected else "Meu layout do KDE"
        name, accepted = QInputDialog.getText(self, "Salvar layout atual do KDE", "Nome do perfil",
                                               text=suggestion)
        if not accepted or not name.strip():
            return
        update = selected is not None and name.strip() == suggestion
        if update and QMessageBox.question(
            self, "Atualizar perfil salvo?",
            f'O layout atual do KDE substituirá o layout salvo em “{suggestion}”.',
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            profile = plasma.capture_profile(name.strip())
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            self.status.setText(str(error))
            return
        if not update:
            self.profiles.setCurrentRow(-1)
        self.profile = profile
        self.load_profile()
        self.save()

    def write_profile(self, path):
        plasma.validate(self.profile)
        temporary = path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(self.profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)

    def save(self):
        from uuid import uuid4

        try:
            row = self.profiles.currentRow()
            selected = self.entries[row][1] if row >= 0 else None
            plasma.PERSONAL.mkdir(parents=True, exist_ok=True)
            path = selected or plasma.PERSONAL / f"{uuid4()}.json"
            self.write_profile(path)
            self.load_entries()
            self.profiles.setCurrentRow(next(i for i, (_, file) in enumerate(self.entries) if file == path))
            self.status.setText("Perfil salvo.")
        except (OSError, ValueError) as error:
            self.status.setText(str(error))

    def export_profile(self):
        filename, _ = QFileDialog.getSaveFileName(self, "Exportar perfil", "perfil.json", "Perfil JSON (*.json)")
        if filename:
            try:
                self.write_profile(Path(filename))
                self.status.setText("Perfil exportado.")
            except (OSError, ValueError) as error:
                self.status.setText(str(error))

    def integrations(self):
        dialog = IntegrationsDialog(self, self.profile.get("integrations", {}))
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.profile["integrations"] = dialog.result_options()
            self.preview.show_profile(self.profile)
            self.status.setText("Integrações preparadas para a próxima aplicação.")

    def rotation_settings(self):
        RotationDialog(self).exec()

    def open_krunner(self):
        try:
            subprocess.Popen([plasma.qt_dbus(), "org.kde.krunner", "/App", "org.kde.krunner.App.display"])
        except (RuntimeError, OSError) as error:
            self.status.setText(str(error))

    def apply(self):
        if self.thread is not None:
            return
        profile, replace = deepcopy(self.profile), self.replace.isChecked()
        try:
            plasma.validate(profile)
        except ValueError as error:
            self.status.setText(str(error))
            return
        if replace and QMessageBox.question(
            self, "Substituir os painéis?",
            "A configuração atual será guardada para desfazer a aplicação.",
        ) != QMessageBox.StandardButton.Yes:
            return
        self.start(lambda: plasma.apply(profile, replace), "Aplicando perfil…", "Perfil aplicado.")

    def restore(self):
        if self.thread is None and QMessageBox.question(
            self, "Desfazer a última aplicação?",
            "A restauração reinicia o Plasma Shell por alguns segundos.",
        ) == QMessageBox.StandardButton.Yes:
            self.start(plasma.restore, "Restaurando configurações…", "Configuração anterior restaurada.")

    def start(self, operation, working, complete):
        self.thread = QThread(self)
        self.job = Job(operation)
        self.job.moveToThread(self.thread)
        self.status.setText(working)
        self.apply_button.setEnabled(False)
        self.restore_button.setEnabled(False)
        self.thread.started.connect(self.job.run)
        self.job.done.connect(self.thread.quit)
        self.job.done.connect(lambda error: self.status.setText(error or complete))
        self.thread.finished.connect(self.job.deleteLater)
        self.thread.finished.connect(self.finished)
        self.thread.start()

    def finished(self):
        self.thread.deleteLater()
        self.thread = None
        self.apply_button.setEnabled(True)
        self.refresh_restore()

    def refresh_restore(self):
        self.restore_button.setEnabled((plasma.BACKUP / "aparencia.json").is_file())

    def closeEvent(self, event):
        if self.thread is not None:
            self.status.setText("Aguarde a alteração em andamento.")
            event.ignore()
        else:
            event.accept()


def main():
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument("--restore", action="store_true", help="Restaura a última aplicação pelo terminal")
    args = options.parse_args()
    if args.restore:
        plasma.restore()
        return
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLES)
    window = Studio()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
