from __future__ import annotations
import csv, json, sys
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QPixmap
from io import BytesIO
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QLineEdit,QTableWidget,QTableWidgetItem,QSplitter,QFrame,QTextEdit,QFileDialog,QMessageBox,QDialog,QFormLayout,QDialogButtonBox,QCheckBox,QHeaderView,QTabWidget,QGridLayout)
from better_breeding import __version__
from better_breeding.ark_export import parse_export
from better_breeding.database import CreatureDatabase, APP_DIR
from better_breeding.watcher import ExportWatcher
from better_breeding.species_images import ensure_species_images
from better_breeding.portraits import render_portrait

DARK = """
QWidget { background:#111318; color:#E7EAF0; font-family:'Segoe UI'; font-size:10pt; }
QMainWindow { background:#0D0F13; }
QFrame#Panel { background:#181C24; border:1px solid #292F3A; border-radius:10px; }
QLabel#Muted { color:#8C96A8; }
QLabel#Heading { color:#F3F5F8; font-size:15pt; font-weight:600; }
QPushButton { background:#242B36; border:1px solid #343D4B; border-radius:7px; padding:8px 13px; }
QPushButton:hover { background:#303A49; border-color:#58677C; }
QPushButton#Primary { background:#2878D0; border:0; color:white; font-weight:600; }
QPushButton#Primary:hover { background:#368BE8; }
QLineEdit, QTextEdit { background:#0F1218; border:1px solid #303846; border-radius:7px; padding:8px; selection-background-color:#2878D0; }
QTableWidget { background:#141820; alternate-background-color:#191F29; border:1px solid #29313D; border-radius:8px; gridline-color:#242B35; }
QHeaderView::section { background:#1D232D; color:#AEB8C8; padding:8px; border:0; border-bottom:1px solid #303846; }
QTableWidget::item { padding:6px; }
QTableWidget::item:selected { background:#203D5F; }
QTabWidget::pane { border:1px solid #2A313D; border-radius:8px; }
QTabBar::tab { background:#171B22; color:#AAB3C1; padding:9px 16px; margin-right:4px; }
QTabBar::tab:selected { background:#26364A; color:#FFFFFF; border-bottom:2px solid #398DE5; }
QCheckBox { spacing:8px; }
"""

def default_export_folder():
    for drive in ["C:", "D:", "E:", "F:", "G:"]:
        for suffix in ["/Program Files (x86)/Steam/steamapps/common/ARK Survival Ascended/ShooterGame/Saved/DinoExports", "/SteamLibrary/steamapps/common/ARK Survival Ascended/ShooterGame/Saved/DinoExports"]:
            path = Path(drive + suffix)
            if path.exists():
                return str(path)
    return ""

class ImportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Paste ARK export")
        self.resize(680, 480)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Paste the complete contents of the exported .ini file:"))
        self.editor = QTextEdit()
        self.editor.setPlaceholderText("[Dino Data]\nDinoClass=...\n...")
        layout.addWidget(self.editor, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel | QDialogButtonBox.Ok)
        buttons.button(QDialogButtonBox.Ok).setText("Import creature")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class PortraitWorker(QThread):
    completed = Signal(int, object, str)
    def __init__(self, creature_id, tag, species, blueprint, colors, parent=None):
        super().__init__(parent)
        self.creature_id, self.tag, self.species = creature_id, tag, species
        self.blueprint, self.colors = blueprint, colors
    def run(self):
        try:
            art = ensure_species_images(self.tag, self.species, self.blueprint)
            if not art:
                self.completed.emit(self.creature_id, None, "No ASA portrait found for this species")
                return
            image = render_portrait(art[0], art[1], self.colors)
            if image is None:
                self.completed.emit(self.creature_id, None, "Portrait rendering unavailable")
                return
            buffer = BytesIO()
            image.save(buffer, format="PNG")
            self.completed.emit(self.creature_id, buffer.getvalue(), "")
        except Exception as exc:
            self.completed.emit(self.creature_id, None, "Portrait unavailable — " + str(exc))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.db = CreatureDatabase()
        self.settings_path = APP_DIR / "settings.json"
        self.settings = self.load_settings()
        self.watcher = None
        self._portrait_request_id = None
        self._portrait_workers = []
        self.setWindowTitle("Better Breeding")
        self.resize(1320, 820)
        self.setMinimumSize(980, 650)
        self.build_ui()
        self.refresh()
        self.configure_watcher()

    def load_settings(self):
        try:
            return json.loads(self.settings_path.read_text(encoding="utf-8"))
        except Exception:
            folder = default_export_folder()
            return {"watch_folder": folder, "auto_import": bool(folder)}

    def save_settings(self):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        self.settings_path.write_text(json.dumps(self.settings, indent=2), encoding="utf-8")

    def build_ui(self):
        root = QWidget()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(20, 16, 20, 16)
        top = QHBoxLayout()
        brand = QVBoxLayout()
        title = QLabel("BETTER BREEDING")
        title.setObjectName("Heading")
        brand.addWidget(title)
        subtitle = QLabel("ARK: SURVIVAL ASCENDED  /  CREATURE LIBRARY")
        subtitle.setObjectName("Muted")
        brand.addWidget(subtitle)
        top.addLayout(brand)
        top.addStretch()
        self.status = QLabel("Local library")
        self.status.setObjectName("Muted")
        top.addWidget(self.status)
        outer.addLayout(top)
        actions = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search species, creature name or ID…")
        self.search.textChanged.connect(self.refresh)
        actions.addWidget(self.search, 1)
        paste = QPushButton("Paste export")
        paste.setObjectName("Primary")
        paste.clicked.connect(self.paste_import)
        actions.addWidget(paste)
        actions.addWidget(self.button("Import files", self.import_files))
        actions.addWidget(self.button("Import folder", self.import_folder))
        actions.addWidget(self.button("Export CSV", self.export_csv))
        actions.addWidget(self.button("Export JSON", self.export_json))
        actions.addWidget(self.button("Settings", self.settings_dialog))
        outer.addLayout(actions)
        split = QSplitter(Qt.Horizontal)
        left = QFrame()
        left.setObjectName("Panel")
        lv = QVBoxLayout(left)
        lv.addWidget(QLabel("CREATURE LIBRARY"))
        self.count_label = QLabel("0 creatures")
        self.count_label.setObjectName("Muted")
        lv.addWidget(self.count_label)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Species", "Name", "Level", "Sex", "Imprint", "Mutations"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for col in range(1, 6):
            self.table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        self.table.itemSelectionChanged.connect(self.show_selected)
        lv.addWidget(self.table, 1)
        right = QFrame()
        right.setObjectName("Panel")
        rv = QVBoxLayout(right)
        self.detail_title = QLabel("Select a creature")
        self.detail_title.setObjectName("Heading")
        rv.addWidget(self.detail_title)
        self.detail_sub = QLabel("Imported creatures remain in your local library between sessions.")
        self.detail_sub.setObjectName("Muted")
        rv.addWidget(self.detail_sub)
        self.creature_meta = QLabel("Imprint: —    •    Mutations: —")
        self.creature_meta.setObjectName("Muted")
        rv.addWidget(self.creature_meta)
        self.tabs = QTabWidget()
        self.overview = QWidget()
        ov = QHBoxLayout(self.overview)
        ov.setContentsMargins(8, 8, 8, 8)
        ov.setSpacing(14)
        stat_panel = QVBoxLayout()
        stat_heading = QLabel("STATISTICS & LEVEL ALLOCATION")
        stat_heading.setObjectName("Muted")
        stat_panel.addWidget(stat_heading)
        self.points_table = QTableWidget(0, 4)
        self.points_table.setHorizontalHeaderLabels(["Stat", "Value", "Wild", "Domestic"])
        self.points_table.verticalHeader().setVisible(False)
        self.points_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.points_table.setSelectionMode(QTableWidget.NoSelection)
        self.points_table.setAlternatingRowColors(True)
        self.points_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for column in (1, 2, 3):
            self.points_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeToContents)
        stat_panel.addWidget(self.points_table, 1)
        self.allocation_summary = QLabel("Stat point allocation will appear here.")
        self.allocation_summary.setObjectName("Muted")
        self.allocation_summary.setWordWrap(True)
        stat_panel.addWidget(self.allocation_summary)
        ov.addLayout(stat_panel, 6)
        visual_panel = QVBoxLayout()
        self.portrait = QLabel("Species portrait not installed")
        self.portrait.setAlignment(Qt.AlignCenter)
        self.portrait.setMinimumSize(250, 210)
        self.portrait.setStyleSheet("background:#10141B;border:1px dashed #3A4554;border-radius:8px;color:#7E899A;")
        visual_panel.addWidget(self.portrait, 1)
        colors_title = QLabel("COLOR REGIONS")
        colors_title.setObjectName("Muted")
        visual_panel.addWidget(colors_title)
        color_grid = QGridLayout()
        color_grid.setContentsMargins(0, 0, 0, 0)
        color_grid.setHorizontalSpacing(8)
        color_grid.setVerticalSpacing(6)
        self.color_labels = []
        self.color_region_labels = []
        for i in range(6):
            cell = QVBoxLayout()
            swatch = QLabel("—")
            swatch.setAlignment(Qt.AlignCenter)
            swatch.setFixedSize(76, 34)
            swatch.setStyleSheet("background:#252B35;border:1px solid #465061;border-radius:6px;")
            label = QLabel(f"Region {i}")
            label.setObjectName("Muted")
            label.setAlignment(Qt.AlignCenter)
            label.setWordWrap(True)
            cell.addWidget(swatch, 0, Qt.AlignCenter)
            cell.addWidget(label)
            color_grid.addLayout(cell, i // 3, i % 3)
            self.color_labels.append(swatch)
            self.color_region_labels.append(label)
        visual_panel.addLayout(color_grid)
        ov.addLayout(visual_panel, 4)
        self.tabs.addTab(self.overview, "Overview")
        self.stats_text = QTextEdit()
        self.stats_text.setReadOnly(True)
        self.tabs.addTab(self.stats_text, "Stats")
        self.ancestry_text = QTextEdit()
        self.ancestry_text.setReadOnly(True)
        self.tabs.addTab(self.ancestry_text, "Ancestry")
        self.raw_text = QTextEdit()
        self.raw_text.setReadOnly(True)
        self.tabs.addTab(self.raw_text, "Raw export")
        rv.addWidget(self.tabs, 1)
        split.addWidget(right)
        split.addWidget(left)
        split.setStretchFactor(0, 7)
        split.setStretchFactor(1, 3)
        split.setSizes([820, 460])
        outer.addWidget(split, 1)
        footer = QHBoxLayout()
        footer.addWidget(QLabel("Local-only database  •  Updates via Better Breeding Launcher"))
        footer.addStretch()
        version = QLabel("v" + __version__)
        version.setObjectName("Muted")
        footer.addWidget(version)
        outer.addLayout(footer)
        self.setCentralWidget(root)

    def button(self, text, callback):
        button = QPushButton(text)
        button.clicked.connect(callback)
        return button

    def configure_watcher(self):
        folder = self.settings.get("watch_folder", "")
        self.watcher = ExportWatcher(folder, self)
        self.watcher.discovered.connect(self.import_path)
        if self.settings.get("auto_import") and folder:
            self.watcher.start()
            self.status.setText("Auto-import active")

    def paste_import(self):
        dialog = ImportDialog(self)
        if dialog.exec() == QDialog.Accepted:
            self.import_text(dialog.editor.toPlainText(), "Pasted export")

    def import_text(self, text, source):
        try:
            creature = parse_export(text, source)
            cid, changed = self.db.upsert(creature, source)
            self.refresh(select_id=cid)
            self.status.setText("Creature imported" if changed else "Creature already up to date")
        except Exception as exc:
            QMessageBox.warning(self, "Import failed", str(exc))

    def import_path(self, path):
        p = Path(path)
        try:
            text = p.read_text(encoding="utf-8-sig", errors="replace")
            creature = parse_export(text, p.name)
            cid, changed = self.db.upsert(creature, str(p))
            if changed:
                self.refresh(select_id=cid)
                self.status.setText(f"Auto-imported: {creature.species}")
        except Exception as exc:
            self.status.setText(f"Skipped {p.name}: {exc}")

    def import_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Select ARK exports", self.settings.get("watch_folder", ""), "ARK exports (*.ini);;All files (*.*)")
        for path in files:
            self.import_path(path)

    def import_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select DinoExports folder", self.settings.get("watch_folder", ""))
        if not folder:
            return
        for path in Path(folder).rglob("*.ini"):
            self.import_path(str(path))
        self.settings["watch_folder"] = folder
        self.save_settings()
        if self.watcher:
            self.watcher.stop()
            self.watcher.set_folder(folder)
            if self.settings.get("auto_import") and folder:
                self.watcher.start()
        else:
            self.configure_watcher()

    def export_json(self):
        rows = self.db.list(self.search.text())
        if not rows:
            QMessageBox.information(self, "Export JSON", "The current library filter has no creatures.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export complete creature library", "BetterBreeding-library.json",
            "JSON files (*.json)"
        )
        if not path:
            return
        try:
            creatures = []
            for row in rows:
                item = dict(row)
                item["payload"] = json.loads(item.pop("payload_json"))
                item["stats"] = json.loads(item.pop("stats_json"))
                item["colors"] = json.loads(item.pop("colors_json"))
                item["ancestry"] = json.loads(item.pop("ancestry_json"))
                creatures.append(item)
            payload = {"format": "better-breeding-library", "version": __version__, "creatures": creatures}
            Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            self.status.setText(f"Exported {len(rows)} creatures to JSON")
        except OSError as exc:
            QMessageBox.warning(self, "JSON export failed", str(exc))

    def export_csv(self):
        rows = self.db.list(self.search.text())
        if not rows:
            QMessageBox.information(self, "Export CSV", "The current library filter has no creatures.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export creature library", "BetterBreeding-library.csv", "CSV files (*.csv)")
        if not path:
            return
        fields = ["species", "name", "level", "sex", "imprint", "mutations_male", "mutations_female", "identity", "stats_json", "colors_json", "ancestry_json", "source_file", "imported_at"]
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
                writer.writeheader()
                for row in rows:
                    writer.writerow(row)
            self.status.setText(f"Exported {len(rows)} creatures to CSV")
        except OSError as exc:
            QMessageBox.warning(self, "CSV export failed", str(exc))

    def settings_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Settings")
        dialog.resize(600, 190)
        form = QFormLayout(dialog)
        path_row = QHBoxLayout()
        path_edit = QLineEdit(self.settings.get("watch_folder", ""))
        browse = QPushButton("Browse…")
        browse.clicked.connect(lambda: path_edit.setText(QFileDialog.getExistingDirectory(dialog, "DinoExports folder", path_edit.text())))
        path_row.addWidget(path_edit, 1)
        path_row.addWidget(browse)
        form.addRow("ARK DinoExports folder", path_row)
        auto = QCheckBox("Automatically import new/changed exports")
        auto.setChecked(bool(self.settings.get("auto_import")))
        form.addRow("", auto)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() == QDialog.Accepted:
            self.settings.update({"watch_folder": path_edit.text().strip(), "auto_import": auto.isChecked()})
            self.save_settings()
            if self.watcher:
                self.watcher.stop()
                self.watcher.set_folder(self.settings["watch_folder"])
                if auto.isChecked() and self.settings["watch_folder"]:
                    self.watcher.start()
            self.status.setText("Auto-import active" if auto.isChecked() else "Auto-import disabled")

    def refresh(self, select_id=None):
        rows = self.db.list(self.search.text() if hasattr(self, "search") else "")
        self.table.setRowCount(len(rows))
        self.count_label.setText(f"{len(rows)} creatures")
        for r, row in enumerate(rows):
            values = [row["species"], row["name"] or "—", row["level"] or "—", row["sex"], f'{row["imprint"]*100:.0f}%' if row["imprint"] is not None else "—", str(row["mutations_male"] + row["mutations_female"])]
            for c, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(Qt.UserRole, row["id"])
                self.table.setItem(r, c, item)
            if select_id and row["id"] == select_id:
                self.table.selectRow(r)
        if not rows or (not select_id and not self.table.selectionModel().selectedRows()):
            self.clear_detail()

    def clear_detail(self):
        self._portrait_request_id = None
        self.detail_title.setText("Select a creature")
        self.detail_sub.setText("Import an ARK export to begin.")
        self.creature_meta.setText("Imprint: —    •    Mutations: —")
        self.portrait.clear()
        self.portrait.setText("Species portrait not installed")
        self.stats_text.clear()
        self.points_table.setRowCount(0)
        self.allocation_summary.setText("Stat point allocation will appear here.")
        self.ancestry_text.clear()
        self.raw_text.clear()
        for index, label in enumerate(self.color_labels):
            label.setText("—")
            label.setStyleSheet("background:#252B35;border:1px solid #465061;border-radius:6px;color:#7E899A;")
            label.setToolTip(f"Region {index}")
            self.color_region_labels[index].setText(f"Region {index}")


    def apply_portrait_result(self, creature_id, image_bytes, message):
        if creature_id != self._portrait_request_id:
            return
        if image_bytes:
            pixmap = QPixmap()
            if pixmap.loadFromData(image_bytes, "PNG"):
                self.portrait.setPixmap(pixmap)
                self.portrait.setText("")
                return
            message = "Downloaded portrait could not be decoded"
        self.portrait.setPixmap(QPixmap())
        self.portrait.setText(message or "Portrait unavailable")

    def _cleanup_portrait_worker(self, worker):
        if worker in self._portrait_workers:
            self._portrait_workers.remove(worker)

    def show_selected(self):
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            return
        row = self.table.item(selected[0].row(), 0)
        data = self.db.get(row.data(Qt.UserRole))
        if not data:
            return
        payload = json.loads(data["payload_json"])
        # Upgrade already-imported library entries in memory: older releases
        # stored the raw export but did not calculate stat allocations.
        if payload.get("raw_text"):
            try:
                upgraded = parse_export(payload["raw_text"], data.get("source_file") or "")
                payload = upgraded.to_dict()
            except Exception:
                pass
        self.detail_title.setText(f'{data["species"]}  ·  {data["name"] or "Unnamed"}')
        self.detail_sub.setText(f'Level {data["level"] or "?"}  ·  {data["sex"]}  ·  ID {data["identity"]}')
        self.creature_meta.setText(f"Imprint: {((data['imprint'] or 0) * 100):.0f}%    •    Mutations: {data['mutations_male'] + data['mutations_female']}")
        colors = json.loads(data["colors_json"])
        self._portrait_request_id = data["id"]
        self.portrait.setPixmap(QPixmap())
        self.portrait.setText("Loading species portrait…")
        worker = PortraitWorker(data["id"], payload.get("species_tag", ""), data["species"],
                                payload.get("species_path", ""), colors, self)
        self._portrait_workers.append(worker)
        worker.completed.connect(self.apply_portrait_result)
        worker.finished.connect(lambda w=worker: self._cleanup_portrait_worker(w))
        worker.start()
        for i, label in enumerate(self.color_labels):
            color = colors.get(str(i))
            if color:
                label.setText(color["hex"])
                label.setStyleSheet(f'background:{color["hex"]};color:#101318;border:1px solid #657080;border-radius:6px;font-weight:600;')
                color_id = color.get("ark_color_id")
                color_name = color.get("ark_color_name")
                exact = color.get("ark_color_exact", False)
                if color_id is not None and color_name:
                    prefix = "" if exact else "≈ "
                    self.color_region_labels[i].setText(f"Region {i}\n{prefix}ID {color_id} · {color_name}")
                    match_info = "Exact ARK color match" if exact else f"Closest ARK color (approximate, distance {color.get('ark_color_distance', 0):.4f})"
                else:
                    self.color_region_labels[i].setText(f"Region {i}\nCustom color")
                    match_info = "No ARK color reference available"
                label.setToolTip(f'Region {i} • {match_info} • {color["hex"]} • sRGB: {color["rgba"]} • source linear RGBA: {color.get("linear_rgba", color["rgba"])}')
            else:
                label.setText("—")
                label.setStyleSheet("background:#252B35;border:1px solid #465061;border-radius:6px;color:#7E899A;")
                self.color_region_labels[i].setText(f"Region {i}\nUnset")
        stats = json.loads(data["stats_json"])
        stat_points = payload.get("stat_points", {})
        domestic_points = payload.get("domestic_points", {})
        point_ranges = payload.get("stat_point_ranges", {})
        point_status = payload.get("stat_point_status", "unavailable")
        point_message = payload.get("stat_point_message", "")
        wild_pool = payload.get("stat_point_pool")
        unallocated = payload.get("stat_point_unallocated", {})
        if point_status == "exact" and wild_pool is not None:
            domestic_pool = max(0, int(payload.get("level") or data["level"] or 1) - 1 - int(wild_pool))
            stat_lines = [f"Allocation: exact  ·  {wild_pool} wild + {domestic_pool} domestic points", ""]
        elif point_status == "ambiguous":
            stat_lines = ["Allocation: ambiguous  ·  more than one distribution matches the export", ""]
        elif point_status == "direct":
            stat_lines = ["Allocation: read directly from export", ""]
        elif point_status == "partial":
            stat_lines = [f"Allocation: partial  ·  {point_message}", ""]
        else:
            stat_lines = [f"Allocation: unavailable  ·  {point_message}", ""]

        self.points_table.setRowCount(0)
        for key, value in stats.items():
            if key in ("Torpidity", "Water", "Temperature", "Fortitude", "Crafting Skill"):
                continue
            row_index = self.points_table.rowCount()
            self.points_table.insertRow(row_index)
            display_value = f"{(value + 1.0) * 100:.1f}%" if key in ("Melee Damage", "Movement Speed") else f"{value:g}"
            cells = [key, display_value]
            if key in point_ranges:
                wr = point_ranges[key]["wild"]
                dr = point_ranges[key]["domestic"]
                cells.extend([f"{wr[0]}–{wr[1]}", f"{dr[0]}–{dr[1]}"])
            else:
                cells.extend([str(stat_points[key]) if key in stat_points else "—",
                              str(domestic_points[key]) if key in domestic_points else "—"])
            for column, cell in enumerate(cells):
                item = QTableWidgetItem(cell)
                if column in (1, 2, 3):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.points_table.setItem(row_index, column, item)

        if point_status == "partial":
            w_left = unallocated.get("wild", [0, 0])
            d_left = unallocated.get("domestic", [0, 0])
            self.allocation_summary.setText(f"Partial allocation  ·  unassigned: wild {w_left[0]}–{w_left[1]} / domestic {d_left[0]}–{d_left[1]}")
        elif point_status == "exact":
            self.allocation_summary.setText(f"{wild_pool} wild points  ·  {max(0, int(payload.get('level') or data['level'] or 1) - 1 - int(wild_pool))} domestic points")
        elif point_status == "direct":
            self.allocation_summary.setText("Point values read directly from the export")
        else:
            self.allocation_summary.setText(point_message or "Point allocation unavailable")

        for key, value in stats.items():
            if key == "Torpidity" and wild_pool is not None:
                suffix = f"  ·  determines {wild_pool} wild levels (not allocated to Torpidity)"
            elif key in point_ranges:
                wild_range = point_ranges[key]["wild"]
                dom_range = point_ranges[key]["domestic"]
                suffix = f"  ·  wild {wild_range[0]}–{wild_range[1]} / domestic {dom_range[0]}–{dom_range[1]} (ambiguous)"
            elif key in stat_points:
                wild = stat_points[key]
                if key in domestic_points:
                    suffix = f"  ·  wild {wild} / domestic {domestic_points[key]}"
                else:
                    suffix = f"  ·  {wild} points"
            elif point_status in ("exact", "direct") and key != "Torpidity":
                suffix = "  ·  not a level-up stat"
            else:
                suffix = "  ·  points unresolved"
            shown = f"{(value + 1.0) * 100:.1f}%" if key in ("Melee Damage", "Movement Speed", "Crafting Skill") else f"{value:g}"
            stat_lines.append(f"{key}: {shown}{suffix}")
        self.stats_text.setPlainText("\n".join(stat_lines) or "No stat values found in this export.")
        ancestry = json.loads(data["ancestry_json"])
        self.ancestry_text.setPlainText(json.dumps(ancestry, indent=2, ensure_ascii=False) or "No ancestry values were included in this export.")
        self.raw_text.setPlainText(payload.get("raw_text", "Raw export unavailable."))

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Better Breeding")
    app.setStyle("Fusion")
    app.setStyleSheet(DARK)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
