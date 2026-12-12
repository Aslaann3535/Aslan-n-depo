"""Ayarlar: tema, dil, tarama, hariç tutulan klasörler, güvenlik, veritabanı yedeği, sürüm bilgisi."""
from __future__ import annotations

import logging
import os
import sys

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLineEdit, QListWidget,
                               QMessageBox, QSpinBox, QVBoxLayout, QWidget)

from config import APP_NAME, APP_VERSION, data_dir, database_path, logs_dir
from core.formatting import human_size
from core.system_info import system_summary

from . import i18n, theme
from .context import AppContext
from .i18n import t
from .widgets.common import Panel, button, make_label, page_header
from .widgets.scroll import scroll_page


class SettingsPage(QWidget):
    themeChanged = Signal()

    def __init__(self, ctx: AppContext, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        s = ctx.settings
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(18)
        head, _ = page_header(t("Ayarlar"), "Değişiklikler anında kaydedilir.")
        root.addWidget(head)

        # --- Görünüm -------------------------------------------------------------
        p = Panel("Görünüm")
        form = QFormLayout()
        form.setHorizontalSpacing(24)
        form.setVerticalSpacing(12)
        self.theme = QComboBox()
        for key, label in theme.theme_choices():
            self.theme.addItem(label, key)
        self.theme.setCurrentIndex(max(0, self.theme.findData(s.theme)))
        self.lang = QComboBox()
        for code, label in i18n.LANGUAGES.items():
            self.lang.addItem(label, code)
        self.lang.setCurrentIndex(max(0, self.lang.findData(s.language)))
        self.theme.setMaximumWidth(280)
        self.lang.setMaximumWidth(280)
        form.addRow(make_label(t("Tema"), "muted"), self.theme)
        form.addRow(make_label(t("Dil"), "muted"), self.lang)
        self.lang_note = make_label("Dil değişikliği uygulama yeniden başlatıldığında uygulanır "
                                    "(İngilizce çeviri kapsamı kısmidir).", "faint", wrap=True)
        form.addRow("", self.lang_note)
        p.body.addLayout(form)
        root.addWidget(p)

        # --- Tarama --------------------------------------------------------------
        p = Panel("Tarama")
        form = QFormLayout()
        form.setHorizontalSpacing(24)
        form.setVerticalSpacing(12)
        row = QHBoxLayout()
        self.folder = QLineEdit(s.default_scan_folder)
        browse = button("Seç…")
        row.addWidget(self.folder, 1)
        row.addWidget(browse)
        form.addRow(make_label("Varsayılan tarama klasörü", "muted"), row)
        self.top_limit = QSpinBox()
        self.top_limit.setRange(100, 200000)
        self.top_limit.setSingleStep(500)
        self.top_limit.setValue(s.top_files_limit)
        self.top_limit.setToolTip("Taramada bellekte tutulan en büyük dosya sayısı (RAM kullanımını sınırlar).")
        form.addRow(make_label("Bellekte tutulan en büyük dosya sayısı", "muted"), self.top_limit)
        self.min_dup = QSpinBox()
        self.min_dup.setRange(0, 10_000_000)
        self.min_dup.setSuffix(" KB")
        self.min_dup.setSingleStep(100)
        self.min_dup.setValue(s.min_duplicate_size_kb)
        form.addRow(make_label("Yinelenen aramada alt boyut sınırı", "muted"), self.min_dup)
        self.skip_sys = QCheckBox("Sanal/özel sistem klasörlerini atla ($Recycle.Bin, System Volume Information, /proc…)")
        self.skip_sys.setChecked(s.skip_system_folders)
        self.skip_hidden = QCheckBox("Gizli dosya ve klasörleri atla")
        self.skip_hidden.setChecked(s.skip_hidden)
        self.save_scans = QCheckBox("Tamamlanan taramaları geçmişe kaydet")
        self.save_scans.setChecked(s.save_scans)
        for cb in (self.skip_sys, self.skip_hidden, self.save_scans):
            form.addRow("", cb)
        p.body.addLayout(form)
        root.addWidget(p)

        # --- Hariç tutulanlar ------------------------------------------------------
        p = Panel("Hariç tutulan klasörler")
        p.body.addWidget(make_label("Bu klasörler (ve altları) taramalarda ve yinelenen aramada atlanır.", "muted", wrap=True))
        self.excl = QListWidget()
        self.excl.setMinimumHeight(110)
        self.excl.setMaximumHeight(160)
        self.excl.addItems(s.excluded_folders)
        p.body.addWidget(self.excl)
        row = QHBoxLayout()
        self.add_excl = button("Klasör ekle…")
        self.rm_excl = button("Seçileni kaldır", "ghost")
        row.addWidget(self.add_excl)
        row.addWidget(self.rm_excl)
        row.addStretch(1)
        p.body.addLayout(row)
        root.addWidget(p)

        # --- Güvenlik --------------------------------------------------------------
        p = Panel("Güvenlik")
        self.allow_delete = QCheckBox("Silme özelliğini etkinleştir (varsayılan: kapalı)")
        self.allow_delete.setChecked(s.allow_delete)
        p.body.addWidget(self.allow_delete)
        p.body.addWidget(make_label(
            "Etkinleştirilse bile: dosyalar yalnızca Geri Dönüşüm Kutusu'na taşınır, her işlem için ayrıca onay istenir, "
            "sistem klasörleri korunur ve bir gruptaki tüm kopyalar silinemez. Program hiçbir dosyayı kendiliğinden silmez.",
            "muted", wrap=True))
        root.addWidget(p)

        # --- Veritabanı ------------------------------------------------------------
        p = Panel("Veritabanı")
        self.db_info = make_label("", "mono", wrap=True)
        p.body.addWidget(self.db_info)
        row = QHBoxLayout()
        self.backup_btn = button("Yedek al")
        self.backup_as_btn = button("Farklı konuma yedekle…")
        self.open_data = button("Veri klasörünü aç", "ghost")
        self.open_logs = button("Günlük klasörünü aç", "ghost")
        for b in (self.backup_btn, self.backup_as_btn, self.open_data, self.open_logs):
            row.addWidget(b)
        row.addStretch(1)
        p.body.addLayout(row)
        root.addWidget(p)

        # --- Hakkında --------------------------------------------------------------
        p = Panel("Sürüm bilgisi")
        info = system_summary()
        p.body.addWidget(make_label(f"{APP_NAME} {APP_VERSION}", "h2"))
        p.body.addWidget(make_label(f"Python {info['python']}  ·  {info['os']}  ·  {info['cpu_count']} çekirdek  ·  "
                                    f"{human_size(info['ram_total'])} RAM", "muted"))
        from PySide6 import __version__ as pyside_ver
        p.body.addWidget(make_label(f"PySide6 {pyside_ver}", "muted"))
        root.addWidget(p)
        root.addStretch(1)
        outer.addWidget(scroll_page(content))

        # --- bağlantılar -----------------------------------------------------------
        self.theme.currentIndexChanged.connect(self._theme)
        self.lang.currentIndexChanged.connect(self._lang)
        browse.clicked.connect(self._browse)
        self.folder.editingFinished.connect(self._folder)
        self.top_limit.valueChanged.connect(lambda v: self._set("top_files_limit", v))
        self.min_dup.valueChanged.connect(lambda v: self._set("min_duplicate_size_kb", v))
        self.skip_sys.toggled.connect(lambda v: self._set("skip_system_folders", v))
        self.skip_hidden.toggled.connect(lambda v: self._set("skip_hidden", v))
        self.save_scans.toggled.connect(lambda v: self._set("save_scans", v))
        self.add_excl.clicked.connect(self._add_excl)
        self.rm_excl.clicked.connect(self._rm_excl)
        self.allow_delete.toggled.connect(self._allow_delete)
        self.backup_btn.clicked.connect(lambda: self._backup(None))
        self.backup_as_btn.clicked.connect(self._backup_as)
        self.open_data.clicked.connect(lambda: self._open_dir(data_dir()))
        self.open_logs.clicked.connect(lambda: self._open_dir(logs_dir()))
        ctx.data_changed.connect(self._refresh_db_info)
        self._refresh_db_info()

    # ------------------------------------------------------------------ ayar
    def _set(self, key: str, value) -> None:
        setattr(self.ctx.settings, key, value)
        self.ctx.save_settings()

    def _theme(self) -> None:
        self._set("theme", self.theme.currentData())
        self.themeChanged.emit()

    def _lang(self) -> None:
        self._set("language", self.lang.currentData())
        QMessageBox.information(self, "Dil", "Dil değişikliği uygulama yeniden başlatıldığında uygulanacak.")

    def _browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Varsayılan tarama klasörü", self.folder.text() or os.path.expanduser("~"))
        if d:
            self.folder.setText(os.path.normpath(d))
            self._folder()

    def _folder(self) -> None:
        path = self.folder.text().strip()
        if path and not os.path.isdir(path):
            QMessageBox.warning(self, "Klasör bulunamadı", f"Geçerli bir klasör değil:\n{path}")
            self.folder.setText(self.ctx.settings.default_scan_folder)
            return
        self._set("default_scan_folder", path)

    def _add_excl(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Hariç tutulacak klasör", os.path.expanduser("~"))
        if d:
            d = os.path.normpath(d)
            if d not in self.ctx.settings.excluded_folders:
                self.ctx.settings.excluded_folders.append(d)
                self.excl.addItem(d)
                self.ctx.save_settings()

    def _rm_excl(self) -> None:
        for it in self.excl.selectedItems():
            self.excl.takeItem(self.excl.row(it))
            if it.text() in self.ctx.settings.excluded_folders:
                self.ctx.settings.excluded_folders.remove(it.text())
        self.ctx.save_settings()

    def _allow_delete(self, on: bool) -> None:
        if on:
            r = QMessageBox.warning(
                self, "Silme özelliği", "Silme özelliğini etkinleştirmek üzeresiniz.\n\n"
                "Dosyalar yalnızca Geri Dönüşüm Kutusu'na taşınır ve her işlemde onayınız istenir. "
                "Yine de etkinleştirilsin mi?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if r != QMessageBox.StandardButton.Yes:
                self.allow_delete.blockSignals(True)
                self.allow_delete.setChecked(False)
                self.allow_delete.blockSignals(False)
                return
        self._set("allow_delete", on)

    # -------------------------------------------------------------- veritabanı
    def _refresh_db_info(self) -> None:
        p = database_path()
        size = p.stat().st_size if p.exists() else 0
        n = len(self.ctx.db.list_scans(100000))
        self.db_info.setText(f"{p}\n{human_size(size)}  ·  {n} kayıtlı tarama")

    def _backup(self, dest) -> None:
        try:
            out = self.ctx.db.backup(dest)
        except Exception as exc:  # noqa: BLE001
            logging.getLogger(__name__).exception("Yedekleme başarısız")
            QMessageBox.critical(self, "Yedekleme başarısız", str(exc))
            return
        QMessageBox.information(self, "Yedek alındı", f"Veritabanı yedeği:\n{out}")

    def _backup_as(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Yedeği kaydet", os.path.join(os.path.expanduser("~"), "filescope-yedek.db"),
                                              "SQLite (*.db)")
        if path:
            self._backup(path)

    def _open_dir(self, p) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
