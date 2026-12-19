"""Configuração visual das fontes e do intervalo de rotação."""
from pathlib import Path
import subprocess

from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
                             QLabel, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
                             QVBoxLayout)

from rotacao import PROGRESS, SERVICE, SETTINGS, library, read, write


def systemctl(*args):
    result = subprocess.run(["systemctl", "--user", *args, SERVICE], text=True,
                            capture_output=True, timeout=12)
    return result.returncode, result.stdout.strip(), result.stderr.strip()


class RotationDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Rotação de papéis de parede")
        self.resize(790, 535)
        outer = QVBoxLayout(self)
        stored = read(SETTINGS, {"folders": [], "minutes": 15})
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Pasta", "Peso por imagem", "Subpastas", "Exibições por ciclo"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 350)
        self.table.setColumnWidth(1, 115)
        self.table.setColumnWidth(2, 90)
        outer.addWidget(self.table)
        for row in stored["folders"]:
            self.add(row)
        row = QHBoxLayout()
        self.add_button(row, "Adicionar pasta", self.browse)
        self.add_button(row, "Remover pasta", self.remove)
        self.add_button(row, "Contar imagens", self.count)
        self.add_button(row, "Equilibrar pastas", self.balance)
        outer.addLayout(row)
        form = QFormLayout()
        self.interval = QSpinBox()
        self.interval.setRange(1, 1440)
        self.interval.setSuffix(" min")
        self.interval.setValue(stored["minutes"])
        form.addRow("Intervalo", self.interval)
        self.deduplicate = QCheckBox("Ignorar arquivos com conteúdo idêntico")
        self.deduplicate.setChecked(stored.get("deduplicate", True))
        form.addRow(self.deduplicate)
        self.palette = QComboBox()
        for value, caption in (("fixed", "Fixa do perfil"), ("accent", "Destaque e barras de título"),
                               ("tint", "Tonalizar janelas e launcher compatíveis")):
            self.palette.addItem(caption, value)
        self.palette.setCurrentIndex(max(0, self.palette.findData(stored.get("palette_mode", "fixed"))))
        form.addRow("Paleta do papel de parede", self.palette)
        self.strength = QSpinBox()
        self.strength.setRange(10, 75)
        self.strength.setValue(stored.get("palette_strength", 36))
        self.strength.setSuffix(" %")
        form.addRow("Intensidade do tom", self.strength)
        self.palette_terminal = QCheckBox("Tonalizar também o Ghostty")
        self.palette_terminal.setChecked(stored.get("palette_terminal", False))
        form.addRow(self.palette_terminal)
        self.palette.currentIndexChanged.connect(self.update_palette_controls)
        self.update_palette_controls()
        self.enabled = QCheckBox("Iniciar com o sistema")
        self.enabled.setChecked(systemctl("is-enabled")[0] == 0)
        form.addRow(self.enabled)
        outer.addLayout(form)
        info = QLabel("Cada imagem aparece exatamente o número de vezes do peso escolhido para sua pasta.")
        info.setWordWrap(True)
        outer.addWidget(info)
        self.status = QLabel()
        self.status.setWordWrap(True)
        outer.addWidget(self.status)
        actions = QHBoxLayout()
        self.add_button(actions, "Próxima imagem", self.next_image)
        actions.addStretch()
        self.add_button(actions, "Fechar", self.close)
        self.add_button(actions, "Salvar", self.save)
        outer.addLayout(actions)
        self.refresh_status()

    @staticmethod
    def add_button(layout, text, callback):
        button = QPushButton(text)
        button.clicked.connect(callback)
        layout.addWidget(button)

    def add(self, entry):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(entry["path"]))
        weight = QSpinBox()
        weight.setRange(1, 200)
        weight.setValue(entry["weight"])
        self.table.setCellWidget(row, 1, weight)
        recursive = QCheckBox()
        recursive.setChecked(entry.get("recursive", True))
        self.table.setCellWidget(row, 2, recursive)

    def browse(self):
        path = QFileDialog.getExistingDirectory(self, "Pasta de imagens", str(Path.home()))
        if path:
            if path in [entry["path"] for entry in self.entries()]:
                self.status.setText("Essa pasta já está na lista.")
                return
            self.add({"path": path, "weight": 1, "recursive": True})

    def remove(self):
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)

    def entries(self):
        return [{"path": self.table.item(row, 0).text().strip(),
                 "weight": self.table.cellWidget(row, 1).value(),
                 "recursive": self.table.cellWidget(row, 2).isChecked()}
                for row in range(self.table.rowCount())]

    def count(self):
        groups = library(self.entries(), self.deduplicate.isChecked())
        for row, entry in enumerate(self.entries()):
            images, weight = groups.get(str(Path(entry["path"]).expanduser().resolve()), ([], 0))
            self.table.setItem(row, 3, QTableWidgetItem(f"{len(images) * weight:,} · {len(images):,} imagens"))
        return groups

    def balance(self):
        groups = self.count()
        if not groups:
            self.status.setText("Nenhuma imagem disponível nessas pastas.")
            return
        largest = max(len(images) for images, _ in groups.values())
        for row, entry in enumerate(self.entries()):
            images, _ = groups.get(str(Path(entry["path"]).expanduser().resolve()), ([], 1))
            if images:
                self.table.cellWidget(row, 1).setValue(min(200, max(1, round(largest / len(images)))))
        self.count()

    def update_palette_controls(self):
        self.strength.setEnabled(self.palette.currentData() == "tint")
        self.palette_terminal.setEnabled(self.palette.currentData() != "fixed")

    def refresh_status(self):
        progress = read(PROGRESS, {})
        if progress.get("last"):
            self.status.setText(f"Ciclo {progress['cycle']} · {progress['index']}/{len(progress['queue'])} · "
                                f"{Path(progress['last'][1]).name}")

    def save(self):
        entries = self.entries()
        seen = set()
        for entry in entries:
            folder = Path(entry["path"]).expanduser().resolve()
            if not entry["path"] or folder in seen:
                self.status.setText("Informe uma pasta distinta em cada linha.")
                return
            seen.add(folder)
            entry["path"] = str(folder)
        try:
            write(SETTINGS, {"folders": entries, "minutes": self.interval.value(),
                             "deduplicate": self.deduplicate.isChecked(),
                             "palette_mode": self.palette.currentData(),
                             "palette_strength": self.strength.value(),
                             "palette_terminal": self.palette_terminal.isChecked()})
            code, _, error = systemctl("enable" if self.enabled.isChecked() else "disable", "--now")
            if not code and not self.enabled.isChecked() and self.palette.currentData() == "fixed":
                from paleta import apply_wallpaper_palette, settings

                apply_wallpaper_palette(None, settings(read(SETTINGS, {})))
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            self.status.setText(str(error))
            return
        self.status.setText(error if code else "Configuração salva.")

    def next_image(self):
        code, _, error = systemctl("kill", "--signal=USR1")
        self.status.setText(error if code else "Avanço solicitado.")
