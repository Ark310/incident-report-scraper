"""Settings dialog: portal credentials (password -> keyring only) + run options."""
from __future__ import annotations
import keyring
from PySide6.QtWidgets import (QDialog, QFormLayout, QLineEdit, QSpinBox, QCheckBox,
                               QPushButton, QHBoxLayout, QWidget, QFileDialog, QDialogButtonBox,
                               QDoubleSpinBox, QGroupBox, QVBoxLayout, QTableWidget,
                               QTableWidgetItem, QLabel)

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

        def _spin(val):
            s = QDoubleSpinBox(); s.setRange(0.0, 1.0); s.setSingleStep(0.05)
            s.setDecimals(2); s.setValue(float(val)); return s

        eff = cfg.get("effort_weights") or {}
        self.effort_spins = {k: _spin(eff.get(k, d)) for k, d in
                             (("quality", 0.45), ("volume", 0.25), ("recurrence", 0.30))}
        snt = cfg.get("sentiment_weights") or {}
        self.sentiment_spins = {k: _spin(snt.get(k, d)) for k, d in
                                (("description", 0.25), ("initial_review", 0.20),
                                 ("resolution", 0.45), ("comments", 0.10))}

        box = QGroupBox("Analysis weights"); bl = QVBoxLayout(box)
        bl.addWidget(QLabel(
            "Effort score — how 'positive contributors' are ranked (resolvers of Closed "
            "incidents). quality = richness/tone of the resolution text; volume = how many "
            "they resolved; recurrence = fewer fault marks scores higher."))
        ef = QFormLayout()
        for k, s in self.effort_spins.items():
            ef.addRow(k.replace("_", " "), s)
        bl.addLayout(ef)
        bl.addWidget(QLabel(
            "Sentiment — how much each text field counts toward an incident's sentiment. "
            "Empty fields are ignored and the rest are renormalised."))
        sf = QFormLayout()
        for k, s in self.sentiment_spins.items():
            sf.addRow(k.replace("_", " "), s)
        bl.addLayout(sf)
        bl.addWidget(QLabel(
            "Fault reason weights — how heavily each reason counts toward the troublemaker "
            "ranking. Any reason not listed counts as 1.0."))
        self.reason_table = QTableWidget(0, 2)
        self.reason_table.setHorizontalHeaderLabels(["Reason", "Weight"])
        for r, (name, val) in enumerate(sorted((cfg.get("reason_weights") or {}).items())):
            self.reason_table.insertRow(r)
            self.reason_table.setItem(r, 0, QTableWidgetItem(str(name)))
            self.reason_table.setItem(r, 1, QTableWidgetItem(str(val)))
        bl.addWidget(self.reason_table)
        btns = QWidget(); bh = QHBoxLayout(btns); bh.setContentsMargins(0, 0, 0, 0)
        add_b = QPushButton("Add reason"); rm_b = QPushButton("Remove selected")
        add_b.clicked.connect(lambda: self.reason_table.insertRow(self.reason_table.rowCount()))
        rm_b.clicked.connect(lambda: self.reason_table.removeRow(self.reason_table.currentRow())
                             if self.reason_table.currentRow() >= 0 else None)
        bh.addWidget(add_b); bh.addWidget(rm_b); bh.addStretch(1)
        bl.addWidget(btns)
        form.addRow(box)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Select output folder", self.out_edit.text())
        if d:
            self.out_edit.setText(d)

    def _reason_weights(self) -> dict:
        out = {}
        for r in range(self.reason_table.rowCount()):
            name = self.reason_table.item(r, 0)
            val = self.reason_table.item(r, 1)
            if name and name.text().strip():
                try:
                    out[name.text().strip()] = float(val.text()) if val and val.text() else 1.0
                except ValueError:
                    out[name.text().strip()] = 1.0
        return out

    def values(self) -> dict:
        return {
            "portal_url": self.url_edit.text().strip() or "https://portal.contoso.example",
            "username": self.user_edit.text().strip() or None,
            "output_dir": self.out_edit.text().strip() or "output",
            "workers": self.workers_spin.value(),
            "pseudonymize": self.pseudo_check.isChecked(),
            "effort_weights": {k: s.value() for k, s in self.effort_spins.items()},
            "sentiment_weights": {k: s.value() for k, s in self.sentiment_spins.items()},
            "reason_weights": self._reason_weights(),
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
