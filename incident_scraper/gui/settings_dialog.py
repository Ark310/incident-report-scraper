"""Settings dialog: portal credentials (password -> keyring only) + run options."""
from __future__ import annotations
import keyring
from PySide6.QtWidgets import (QDialog, QFormLayout, QLineEdit, QSpinBox, QCheckBox,
                               QPushButton, QHBoxLayout, QWidget, QFileDialog, QDialogButtonBox)

from .. import appconfig
from ..creds import KEYRING_SERVICE

class SettingsDialog(QDialog):
    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self._cfg = dict(cfg)
        form = QFormLayout(self)

        self.url_edit = QLineEdit(cfg.get("portal_url") or "")
        self.user_edit = QLineEdit(cfg.get("username") or "")
        self.pw_edit = QLineEdit()
        self.pw_edit.setEchoMode(QLineEdit.Password)
        self.pw_edit.setPlaceholderText("(leave blank to keep the saved password)")

        out_row = QWidget(); out_lay = QHBoxLayout(out_row); out_lay.setContentsMargins(0, 0, 0, 0)
        self.out_edit = QLineEdit(cfg.get("output_dir") or "output")
        browse = QPushButton("Browse…"); browse.clicked.connect(self._browse)
        out_lay.addWidget(self.out_edit); out_lay.addWidget(browse)

        self.workers_spin = QSpinBox(); self.workers_spin.setRange(1, 10)
        self.workers_spin.setValue(int(cfg.get("workers") or 4))
        self.pseudo_check = QCheckBox("Pseudonymize client names in outputs")
        self.pseudo_check.setChecked(bool(cfg.get("pseudonymize")))

        form.addRow("Portal URL", self.url_edit)
        form.addRow("Username", self.user_edit)
        form.addRow("Password", self.pw_edit)
        form.addRow("Output folder", out_row)
        form.addRow("Workers", self.workers_spin)
        form.addRow("", self.pseudo_check)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Select output folder", self.out_edit.text())
        if d:
            self.out_edit.setText(d)

    def values(self) -> dict:
        return {
            "portal_url": self.url_edit.text().strip() or "https://portal.contoso.example",
            "username": self.user_edit.text().strip() or None,
            "output_dir": self.out_edit.text().strip() or "output",
            "workers": self.workers_spin.value(),
            "pseudonymize": self.pseudo_check.isChecked(),
        }

    def save(self):
        vals = self.values()
        appconfig.save(vals)
        pw = self.pw_edit.text()
        if pw and vals["username"]:
            keyring.set_password(KEYRING_SERVICE, vals["username"], pw)
        return vals

    def _on_save(self):
        self.save()
        self.accept()
