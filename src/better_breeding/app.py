from __future__ import annotations
import csv, json, sys, math
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal, QPropertyAnimation, QEasingCurve, QPointF, QTimer
from PySide6.QtGui import QPixmap, QIcon, QFont, QColor, QPen, QBrush, QPolygonF, QPainter, QCursor
from io import BytesIO
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QLineEdit,QTableWidget,QTableWidgetItem,QSplitter,QFrame,QTextEdit,QFileDialog,QMessageBox,QDialog,QFormLayout,QDialogButtonBox,QCheckBox,QHeaderView,QTabWidget,QGridLayout,QListWidget,QListWidgetItem,QProgressBar,QBoxLayout,QSizePolicy,QScrollArea,QComboBox,QGraphicsView,QGraphicsScene,QGraphicsRectItem,QGraphicsTextItem,QGraphicsLineItem,QGraphicsPolygonItem,QGraphicsPixmapItem,QGraphicsProxyWidget,QInputDialog)
from better_breeding import __version__
from better_breeding.ark_export import parse_export, parse_color_regions, get_active_color_regions, get_ark_color_palette
from better_breeding.database import CreatureDatabase, APP_DIR
from better_breeding.watcher import ExportWatcher
from better_breeding.species_images import ensure_species_images
from better_breeding.portraits import render_portrait
from better_breeding.breeding import rank_breeding_pairs, stat_inheritance_preview, plan_color_breeding, rank_quick_color_variants

DARK = """
QWidget { background:#111318; color:#E7EAF0; font-family:'Segoe UI'; font-size:10pt; }
QMainWindow { background:#0D0F13; }
QFrame#Panel { background:#181C24; border:1px solid #292F3A; border-radius:10px; }
QLabel#Muted { color:#8C96A8; }
QListWidget { background:#111720; border:1px solid #29313D; border-radius:8px; padding:5px; outline:0; }
QListWidget::item { color:#C8D0DC; padding:12px 10px; border-bottom:1px solid #202936; }
QListWidget::item:selected { background:#263D56; color:#FFFFFF; border-left:3px solid #398DE5; }
QListWidget::item:hover:!selected { background:#1C2632; }
QPushButton#LibraryAction { background:#242B36; color:#E7EAF0; border:1px solid #343D4B; border-radius:6px; padding:7px 14px; font-weight:600; }
QPushButton#LibraryAction:hover { background:#303A49; border-color:#58677C; }
QFrame#LibraryHero { background:#171E28; border:1px solid #293544; border-radius:10px; }
QLabel#LibraryCreatureTitle { color:#F3F5F8; font-size:13pt; font-weight:600; }
QLabel#LibraryChip { background:#222A35; color:#B8C2D0; border:1px solid #394454; border-radius:9px; padding:4px 9px; font-size:9pt; }
QLabel#LibrarySection { color:#8C96A8; font-size:8pt; font-weight:700; letter-spacing:1px; }
QTableWidget#LibraryStats { background:transparent; alternate-background-color:#1B222D; border:1px solid #29313D; border-radius:7px; gridline-color:#242B35; }
QTableWidget#LibraryStats QHeaderView::section { background:#1D232D; color:#AEB8C8; padding:5px 7px; border:0; border-bottom:1px solid #303846; }
QTableWidget#LibraryStats::item { padding:2px 6px; }
QProgressBar#WildShare { background:#29313A; border:0; border-radius:2px; }
QProgressBar#WildShare::chunk { background:#55A879; border-radius:2px; }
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

class FitPixmapLabel(QLabel):
    """Keep the source creature artwork fitted when the Library panel resizes."""
    def __init__(self, text="", parent=None):
        self._source_pixmap = QPixmap()
        super().__init__(text, parent)

    def setPixmap(self, pixmap):
        self._source_pixmap = QPixmap(pixmap)
        self._fit_source_pixmap()

    def clear(self):
        self._source_pixmap = QPixmap()
        super().clear()

    def resizeEvent(self, event):
        self._fit_source_pixmap()
        super().resizeEvent(event)

    def _fit_source_pixmap(self):
        if self._source_pixmap.isNull():
            return
        size = self.contentsRect().size()
        if size.width() <= 0 or size.height() <= 0:
            return
        QLabel.setPixmap(self, self._source_pixmap.scaled(
            size, Qt.KeepAspectRatio, Qt.SmoothTransformation
        ))


class ResponsiveBody(QWidget):
    """Two-column Library content that stacks when the detail card is narrow."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.box_layout = QBoxLayout(QBoxLayout.LeftToRight, self)
        self.box_layout.setContentsMargins(0, 0, 0, 0)
        self.box_layout.setSpacing(12)
        self._stacked = False

    def resizeEvent(self, event):
        stacked = self.width() < 560
        if stacked != self._stacked:
            self._stacked = stacked
            self.box_layout.setDirection(QBoxLayout.TopToBottom if stacked else QBoxLayout.LeftToRight)
        super().resizeEvent(event)


class PlannerNodeItem(QGraphicsRectItem):
    """Movable creature card; connected edges are refreshed after every move."""
    def __init__(self, width, height, step=None, parent=None):
        super().__init__(0, 0, width, height, parent)
        self.edges = []
        self.highlighted = False
        self.setFlag(QGraphicsRectItem.ItemIsMovable, True)
        self.setFlag(QGraphicsRectItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsRectItem.ItemSendsGeometryChanges, True)
        self.setData(0, step)
        self.setZValue(1)

    def itemChange(self, change, value):
        result = super().itemChange(change, value)
        if change == QGraphicsRectItem.ItemPositionHasChanged:
            for edge in tuple(self.edges):
                edge.update_position()
        return result

    def mouseDoubleClickEvent(self, event):
        self.highlighted = not self.highlighted
        if self.highlighted:
            self.setPen(QPen(QColor("#42D878"), 4))
        else:
            generated = bool(self.data(1))
            self.setPen(QPen(QColor("#398DE5" if generated else "#465363"), 2 if generated else 1))
        super().mouseDoubleClickEvent(event)


class PlannerEdgeItem(QGraphicsLineItem):
    """Parent-to-offspring connector with a live arrowhead and probability label."""
    def __init__(self, source, target, probability):
        super().__init__()
        self.source = source
        self.target = target
        self.probability = max(0.0, min(1.0, float(probability)))
        self.setPen(QPen(QColor("#52677F"), 2))
        self.setZValue(-2)
        self.arrow = QGraphicsPolygonItem(QPolygonF(), self)
        self.arrow.setBrush(QBrush(QColor("#70A9E8")))
        self.arrow.setPen(QPen(QColor("#70A9E8"), 1))
        self.label = QGraphicsTextItem(f"{self.probability:.0%}", self)
        self.label.setDefaultTextColor(QColor("#DCE8F7"))
        self.label.setFont(QFont("Segoe UI", 8, QFont.DemiBold))
        self.label.setAcceptedMouseButtons(Qt.NoButton)
        self.label.setToolTip("Chance of this offspring color combination")
        self.source.edges.append(self)
        self.target.edges.append(self)
        self.update_position()

    def update_position(self):
        start = self.source.mapToScene(QPointF(self.source.rect().width(), self.source.rect().height() / 2))
        end = self.target.mapToScene(QPointF(0, self.target.rect().height() / 2))
        self.setLine(start.x(), start.y(), end.x(), end.y())
        angle = math.atan2(end.y() - start.y(), end.x() - start.x())
        size = 11
        left = QPointF(end.x() - size * math.cos(angle - 0.48), end.y() - size * math.sin(angle - 0.48))
        right = QPointF(end.x() - size * math.cos(angle + 0.48), end.y() - size * math.sin(angle + 0.48))
        self.arrow.setPolygon(QPolygonF([end, left, right]))
        midpoint = QPointF((start.x() + end.x()) / 2, (start.y() + end.y()) / 2)
        self.label.setPos(midpoint.x() - 13, midpoint.y() - 19)


class PedigreeGraphicsView(QGraphicsView):
    """Large navigable pedigree canvas with pointer-centred wheel zoom."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._zoom = 1.0
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.BoundingRectViewportUpdate)
        self.setRenderHint(QPainter.Antialiasing, True)
        # A deliberately expansive scene keeps hand-panning available well beyond the graph.
        self.setSceneRect(-10000000, -10000000, 20000000, 20000000)

    def wheelEvent(self, event):
        factor = 1.15 if event.angleDelta().y() > 0 else (1.0 / 1.15)
        next_zoom = self._zoom * factor
        if 0.005 <= next_zoom <= 100.0:
            self.scale(factor, factor)
            self._zoom = next_zoom
        event.accept()

    def fit_scene(self):
        if self.scene() and self.scene().itemsBoundingRect().isValid():
            bounds = self.scene().itemsBoundingRect().adjusted(-60, -60, 60, 60)
            self.resetTransform()
            self.fitInView(bounds, Qt.KeepAspectRatio)
            self._zoom = self.transform().m11()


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


class ColorPickerPopup(QFrame):
    pointer_left = Signal()
    def hideEvent(self, event):
        self.pointer_left.emit()
        super().hideEvent(event)


class ColorSwatchButton(QPushButton):
    hovered = Signal(int)
    def __init__(self, color_id, parent=None):
        super().__init__(str(color_id), parent)
        self.color_id = int(color_id)
    def enterEvent(self, event):
        self.hovered.emit(self.color_id)
        super().enterEvent(event)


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


class QuickColorGalleryWorker(QThread):
    completed = Signal(int, object, str)

    def __init__(self, tag, species, blueprint, variants, parent=None):
        super().__init__(parent)
        self.tag, self.species, self.blueprint = tag, species, blueprint
        self.variants = variants

    def run(self):
        try:
            art = ensure_species_images(self.tag, self.species, self.blueprint)
            if not art:
                for index, _colors in self.variants:
                    self.completed.emit(index, None, "No ASA portrait found for this species")
                return
            for index, colors in self.variants:
                if self.isInterruptionRequested():
                    break
                try:
                    rendered = render_portrait(art[0], art[1], colors)
                    if rendered is None:
                        self.completed.emit(index, None, "Portrait rendering unavailable")
                        continue
                    buffer = BytesIO()
                    rendered.save(buffer, format="PNG")
                    self.completed.emit(index, buffer.getvalue(), "")
                except Exception as exc:
                    self.completed.emit(index, None, "Portrait unavailable — " + str(exc))
        except Exception as exc:
            message = "Portrait unavailable — " + str(exc)
            for index, _colors in self.variants:
                self.completed.emit(index, None, message)




class BreedingLibraryWorker(QThread):
    completed = Signal(dict)
    creature_loaded = Signal(dict)

    def __init__(self, database, query="", cache_path=None, parent=None):
        super().__init__(parent)
        self.database, self.query = database, query
        self.cache_path = Path(cache_path) if cache_path else None

    def _emit_groups(self, creatures):
        groups = {}
        for creature in creatures:
            if self.isInterruptionRequested():
                return {}
            species = creature.get("species") or "Unknown species"
            if self.query and self.query not in species.casefold():
                continue
            groups.setdefault(species, []).append(creature)
            self.creature_loaded.emit(creature)
        return dict(sorted(groups.items(), key=lambda x: x[0].casefold()))

    def run(self):
        try:
            signature = self.database.breeding_cache_signature()
            if self.cache_path and self.cache_path.exists():
                try:
                    cached = json.loads(self.cache_path.read_text(encoding="utf-8"))
                    if isinstance(cached, dict) and cached.get("version") == 1 and cached.get("signature") == signature:
                        groups = self._emit_groups(cached.get("creatures") or [])
                        if not self.isInterruptionRequested():
                            self.completed.emit(groups)
                        return
                except (OSError, ValueError, TypeError):
                    pass

            all_creatures = []
            groups = {}
            for row in self.database.list():
                if self.isInterruptionRequested():
                    return
                try:
                    payload = json.loads(row.get("payload_json") or "{}")
                except (TypeError, ValueError):
                    payload = {}
                raw = payload.get("raw_text", "")
                if raw:
                    try:
                        parsed = parse_export(raw, row.get("source_file") or "").to_dict()
                        for key in ("stat_points", "stat_point_ranges", "stat_mutations", "stats", "species_path", "species_tag"):
                            if not payload.get(key) and parsed.get(key):
                                payload[key] = parsed[key]
                    except Exception:
                        pass
                colors = {}
                for source in (payload.get("colors"), row.get("colors_json")):
                    if isinstance(source, str):
                        try:
                            source = json.loads(source)
                        except (TypeError, ValueError):
                            source = {}
                    if isinstance(source, dict):
                        for region, color in source.items():
                            if isinstance(color, dict) and color.get("ark_color_id") is not None:
                                colors[str(region)] = dict(color)
                if raw:
                    try:
                        for region, color in parse_color_regions(raw).items():
                            if isinstance(color, dict) and color.get("ark_color_id") is not None:
                                colors[str(region)] = {**color, **colors.get(str(region), {})}
                    except Exception:
                        pass
                stats, mutations = payload.get("stat_points") or {}, payload.get("stat_mutations") or {}
                if stats:
                    stats = {k: max(0, int(v or 0) - int(mutations.get(k, 0) or 0)) for k, v in stats.items()}
                elif payload.get("stat_point_ranges"):
                    stats = {k: (v.get("wild") or [0])[0] for k, v in payload["stat_point_ranges"].items()}
                original = row.get("name")
                name = ((row.get("display_name") or original) if CreatureDatabase._is_export_filename(original)
                        else original or row.get("display_name") or "Unnamed")
                creature = {
                    "id": row["id"], "name": name, "species": row.get("species") or "Unknown species",
                    "sex": row.get("sex") or "Unknown", "level": row.get("level"), "colors": colors,
                    "stat_points": stats, "stats": payload.get("stats") or {},
                    "species_path": payload.get("species_path", ""), "species_tag": payload.get("species_tag", "")
                }
                all_creatures.append(creature)
                species = creature["species"]
                if not self.query or self.query in species.casefold():
                    groups.setdefault(species, []).append(creature)
                    self.creature_loaded.emit(creature)
            if self.isInterruptionRequested():
                return
            if self.cache_path:
                try:
                    self.cache_path.parent.mkdir(parents=True, exist_ok=True)
                    temporary = self.cache_path.with_suffix(".tmp")
                    temporary.write_text(json.dumps({"version": 1, "signature": signature, "creatures": all_creatures},
                                                    ensure_ascii=False), encoding="utf-8")
                    temporary.replace(self.cache_path)
                except (OSError, TypeError, ValueError):
                    pass
            groups = dict(sorted(groups.items(), key=lambda x: x[0].casefold()))
            if not self.isInterruptionRequested():
                self.completed.emit(groups)
        except Exception:
            if not self.isInterruptionRequested():
                self.completed.emit({})

class QuickColorRankingWorker(QThread):
    completed = Signal(int, object)

    def __init__(self, token, creatures, regions, allow_sexless=False, parent=None):
        super().__init__(parent)
        self.token = token
        self.creatures = list(creatures)
        self.regions = list(regions)
        self.allow_sexless = allow_sexless

    @staticmethod
    def _founder_score(creature, regions, selected):
        score = 0
        for region in regions:
            color = creature.get("colors", {}).get(str(region), creature.get("colors", {}).get(region, {})) or {}
            color_id = color.get("ark_color_id")
            if color_id is not None:
                present = {
                    (item.get("colors", {}).get(str(region), item.get("colors", {}).get(region, {})) or {}).get("ark_color_id")
                    for item in selected
                }
                if int(color_id) not in present:
                    score += 3
        return score

    def _select_founders(self):
        # Use at most six original Library creatures; descendants generated by the
        # planner do not count as founders. Preserve both sexes where required.
        pool = list(self.creatures)
        if self.allow_sexless:
            candidates = pool
        else:
            males = [c for c in pool if str(c.get("sex", "")).strip().lower() == "male"]
            females = [c for c in pool if str(c.get("sex", "")).strip().lower() == "female"]
            if not males or not females:
                return pool[:6]
            selected = [
                max(males, key=lambda c: self._founder_score(c, self.regions, [])),
                max(females, key=lambda c: self._founder_score(c, self.regions, [])),
            ]
            pool = [c for c in pool if c not in selected]
            candidates = pool
            # Seed both sexes, then greedily add the most color-diverse founders.
            while len(selected) < 6 and candidates:
                candidate = max(
                    candidates,
                    key=lambda c: (
                        self._founder_score(c, self.regions, selected),
                        sum(1 for r in self.regions
                            if (c.get("colors", {}).get(str(r), {}) or {}).get("ark_color_id") is not None),
                    ),
                )
                selected.append(candidate)
                candidates.remove(candidate)
            return selected
        selected = []
        while len(selected) < min(6, len(candidates)):
            candidate = max(candidates, key=lambda c: self._founder_score(c, self.regions, selected))
            selected.append(candidate)
            candidates.remove(candidate)
        return selected

    def run(self):
        try:
            founders = self._select_founders()
            variants = rank_quick_color_variants(
                founders, self.regions, allow_sexless=self.allow_sexless,
                limit=30, max_generations=4
            )
        except Exception:
            variants = []
        if not self.isInterruptionRequested():
            self.completed.emit(self.token, variants)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.db = CreatureDatabase()
        self.settings_path = APP_DIR / "settings.json"
        self.settings = self.load_settings()
        self.watcher = None
        self._portrait_request_id = None
        self._portrait_workers = []
        self._collection_thumb_workers = []
        self._collection_thumb_labels = {}
        self._collection_thumb_pending = []
        self._collection_thumb_active = None
        self.setWindowTitle("Better Breeding")
        self.resize(1320, 820)
        self.setMinimumSize(980, 650)
        self.build_ui()
        self.apply_color_theme(self.settings.get("theme", "Midnight Blue"))
        self.refresh()
        self.configure_watcher()

    def load_settings(self):
        try:
            settings = json.loads(self.settings_path.read_text(encoding="utf-8"))
            if not isinstance(settings, dict):
                settings = {}
        except Exception:
            folder = default_export_folder()
            settings = {"watch_folder": folder, "auto_import": bool(folder)}
        settings.setdefault("theme", "Midnight Blue")
        return settings

    def apply_color_theme(self, name):
        palettes = {
            "Midnight Blue": ("#111318","#0D0F13","#181C24","#263D56","#398DE5","#2878D0","#171E28","#293544"),
            "Obsidian": ("#101012","#09090B","#19191E","#34343D","#A0A0B0","#666675","#202027","#373740"),
            "Emerald": ("#101714","#090F0C","#17231D","#244638","#42B883","#27865D","#192A22","#2C493B"),
            "Amethyst": ("#15111A","#0D0912","#211A2B","#403050","#B58AE8","#8154B8","#261F32","#443752"),
            "Crimson": ("#191113","#10090B","#28191D","#4A252D","#E36B78","#B83D50","#2B1D22","#4A3038"),
            "Arctic": ("#111820","#0A1118","#1B2935","#2B4B60","#67BCEB","#328EBB","#1D2D3A","#38566A"),
        }
        colors = palettes.get(name, palettes["Midnight Blue"])
        previous_theme = getattr(self, "_theme_colors", {})
        self._theme_colors = {
            "window": colors[1], "base": colors[0], "panel": colors[2],
            "selection": colors[3], "accent": colors[4], "primary": colors[5],
            "card": colors[6], "border": colors[7],
        }
        stylesheet = DARK
        for old, new in zip(("#111318","#0D0F13","#181C24","#263D56","#398DE5","#2878D0","#171E28","#293544"), colors):
            stylesheet = stylesheet.replace(old, new)
        for old, new in {
            "#26364A": colors[3], "#171B22": colors[6], "#1D232D": colors[2],
            "#2A313D": colors[7], "#202936": colors[7],
        }.items():
            stylesheet = stylesheet.replace(old, new)
        QApplication.instance().setStyleSheet(stylesheet)
        replacements = {
            "#10151D": colors[1], "#10141B": colors[1], "#111720": colors[0],
            "#171E28": colors[6], "#181C24": colors[2], "#293544": colors[7],
            "#303B49": colors[7], "#303846": colors[7], "#29313D": colors[7],
            "#303844": colors[7], "#465061": colors[7],
            "#171B22": colors[6], "#1D232D": colors[2], "#202936": colors[7],
            "#2A313D": colors[7],
        }
        for key, new_color in self._theme_colors.items():
            old_color = previous_theme.get(key)
            if old_color and old_color != new_color:
                replacements[old_color] = new_color
        for widget in self.findChildren(QWidget):
            local = widget.styleSheet()
            updated = local
            for old, new in replacements.items():
                updated = updated.replace(old, new)
            if updated != local:
                widget.setStyleSheet(updated)
        self.settings["theme"] = name

    def themed_style(self, stylesheet):
        colors = getattr(self, "_theme_colors", {})
        replacements = {
            "#10151D": colors.get("window", "#0D0F13"),
            "#10141B": colors.get("window", "#0D0F13"),
            "#111720": colors.get("base", "#111318"),
            "#171E28": colors.get("card", "#171E28"),
            "#181C24": colors.get("panel", "#181C24"),
            "#293544": colors.get("border", "#293544"),
            "#303B49": colors.get("border", "#293544"),
            "#303846": colors.get("border", "#293544"),
            "#29313D": colors.get("border", "#293544"),
        }
        for old, new in replacements.items():
            stylesheet = stylesheet.replace(old, new)
        return stylesheet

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
        subtitle = QLabel("ARK: SURVIVAL ASCENDED  /  DINO EXPORT MANAGER")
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
        self.main_tabs = QTabWidget()
        recent_page = QWidget()
        recent_layout = QVBoxLayout(recent_page)
        recent_layout.setContentsMargins(0, 0, 0, 0)
        split = QSplitter(Qt.Horizontal)
        left = QFrame()
        left.setObjectName("Panel")
        lv = QVBoxLayout(left)
        lv.addWidget(QLabel("LAST 15 EXPORTS"))
        self.count_label = QLabel("0 creatures")
        self.count_label.setObjectName("Muted")
        lv.addWidget(self.count_label)
        self.table = QListWidget()
        self.table.setSpacing(6)
        self.table.currentItemChanged.connect(lambda current, previous=None: self.show_selected())
        lv.addWidget(self.table, 1)
        right = QFrame()
        right.setObjectName("LibraryHero")
        rv = QVBoxLayout(right)
        detail_header = QHBoxLayout()
        self.detail_title = QLabel("Select a creature")
        self.detail_title.setObjectName("LibraryCreatureTitle")
        detail_header.addWidget(self.detail_title, 1)
        self.recent_delete_button = QPushButton("×")
        self.recent_delete_button.setFixedSize(30, 30)
        self.recent_delete_button.setToolTip("Remove selected creature from Library")
        self.recent_delete_button.setStyleSheet(
            "QPushButton { background:#7B2630;color:white;border:1px solid #B94450;"
            "border-radius:5px;font-weight:800;padding:0; }"
            "QPushButton:hover { background:#A83240; }"
        )
        self.recent_delete_button.setEnabled(False)
        self.recent_delete_button.clicked.connect(
            lambda: self.delete_creature(self._recent_selected_id)
            if getattr(self, "_recent_selected_id", None) is not None else None
        )
        detail_header.addWidget(self.recent_delete_button)
        rv.addLayout(detail_header)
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
        
        self.ancestry_text = QTextEdit()
        self.ancestry_text.setReadOnly(True)
        
        self.raw_text = QTextEdit()
        self.raw_text.setReadOnly(True)
        self.tabs.addTab(self.raw_text, "Raw export")
        rv.addWidget(self.tabs, 1)
        split.addWidget(right)
        split.addWidget(left)
        split.setStretchFactor(0, 7)
        split.setStretchFactor(1, 3)
        split.setSizes([820, 460])
        recent_layout.addWidget(split, 1)
        self.main_tabs.addTab(recent_page, "Last 15 Exports")
        self.build_library_tab()
        self.build_color_breeding_tab()
        self.build_quick_color_tab()
        self.main_tabs.currentChanged.connect(self._handle_main_tab_changed)
        self._library_data_dirty = True
        outer.addWidget(self.main_tabs, 1)
        footer = QHBoxLayout()
        footer.addWidget(QLabel("Local-only database  •  Updates via Better Breeding Launcher"))
        footer.addStretch()
        version = QLabel("v" + __version__)
        version.setObjectName("Muted")
        footer.addWidget(version)
        outer.addLayout(footer)
        self.setCentralWidget(root)

    def build_library_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 14, 16, 14)
        header = QHBoxLayout()
        heading = QLabel("LIBRARY")
        heading.setObjectName("Heading")
        header.addWidget(heading)
        header.addStretch()
        self.library_count = QLabel("0 creatures")
        self.library_count.setObjectName("Muted")
        header.addWidget(self.library_count)
        layout.addLayout(header)

        split = QSplitter(Qt.Horizontal)
        sidebar = QFrame()
        sidebar.setObjectName("Panel")
        sidebar.setMinimumWidth(280)
        side_layout = QVBoxLayout(sidebar)
        side_title = QLabel("YOUR COLLECTION")
        side_title.setObjectName("Muted")
        side_layout.addWidget(side_title)
        self.library_search = QLineEdit()
        self.library_search.setPlaceholderText("Search your creatures…")
        self.library_search.textChanged.connect(self.refresh_library)
        side_layout.addWidget(self.library_search)
        self.library_list = QListWidget()
        self.library_list.currentItemChanged.connect(self.show_library_selection)
        side_layout.addWidget(self.library_list, 1)
        split.addWidget(sidebar)

        hero = QFrame()
        hero.setObjectName("LibraryHero")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(16, 14, 16, 14)
        hero_layout.setSpacing(8)

        identity_row = QHBoxLayout()
        identity_row.setSpacing(10)
        self.library_title = QLabel("Select a creature")
        self.library_title.setObjectName("LibraryCreatureTitle")
        self.library_title.setMinimumWidth(0)
        self.library_title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        identity_row.addWidget(self.library_title, 1)
        self.library_subtitle = QLabel("Poziom —  ·  —")
        self.library_subtitle.setObjectName("Muted")
        identity_row.addWidget(self.library_subtitle, 0)
        self.library_identity_chip = QLabel("ID —")
        self.library_identity_chip.setObjectName("LibraryChip")
        identity_row.addWidget(self.library_identity_chip, 0)
        self.library_delete_button = QPushButton("×")
        self.library_delete_button.setFixedSize(30, 30)
        self.library_delete_button.setToolTip("Remove selected creature from Library")
        self.library_delete_button.setStyleSheet(
            "QPushButton { background:#7B2630;color:white;border:1px solid #B94450;"
            "border-radius:5px;font-weight:800;padding:0; }"
            "QPushButton:hover { background:#A83240; }"
        )
        self.library_delete_button.setEnabled(False)
        self.library_delete_button.clicked.connect(
            lambda: self.delete_creature(self._library_selected_id)
            if self._library_selected_id is not None else None
        )
        identity_row.addWidget(self.library_delete_button, 0)
        hero_layout.addLayout(identity_row)

        self.library_body = ResponsiveBody()
        body_layout = self.library_body.box_layout

        stats_panel = QWidget()
        stats_layout = QVBoxLayout(stats_panel)
        stats_layout.setContentsMargins(0, 0, 0, 0)
        stats_layout.setSpacing(5)
        self.library_points_table = QTableWidget(0, 4)
        self.library_points_table.setObjectName("LibraryStats")
        self.library_points_table.setHorizontalHeaderLabels(["Stat", "Wild", "Mutations", "Value"])
        self.library_points_table.verticalHeader().setVisible(False)
        self.library_points_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.library_points_table.setSelectionMode(QTableWidget.NoSelection)
        self.library_points_table.setAlternatingRowColors(True)
        self.library_points_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for column in (1, 2, 3):
            self.library_points_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeToContents)
        self.library_points_table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.library_points_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.library_points_table.setFixedHeight(250)
        self.library_points_table.setToolTip("Mutations shows the mutation levels assigned to this stat; not every domestic level comes from a mutation.")
        stats_layout.addWidget(self.library_points_table)

        visual_panel = QWidget()
        visual_layout = QVBoxLayout(visual_panel)
        visual_layout.setContentsMargins(0, 0, 0, 0)
        visual_layout.setSpacing(6)
        visual_layout.setAlignment(Qt.AlignHCenter)
        preview_heading = QLabel("CREATURE PREVIEW")
        preview_heading.setObjectName("LibrarySection")
        visual_layout.addWidget(preview_heading)
        self.library_portrait = FitPixmapLabel("Select a creature from your library")
        self.library_portrait.setAlignment(Qt.AlignCenter)
        self.library_portrait.setMinimumSize(140, 110)
        self.library_portrait.setMaximumHeight(190)
        self.library_portrait.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.library_portrait.setStyleSheet("background:#10151D;border:1px solid #303B49;border-radius:8px;color:#8995A6;")
        visual_layout.addWidget(self.library_portrait)
        colors_heading = QLabel("COLOR REGIONS")
        colors_heading.setObjectName("LibrarySection")
        visual_layout.addWidget(colors_heading)
        self.library_color_layout = QHBoxLayout()
        self.library_color_layout.setContentsMargins(0, 0, 0, 0)
        self.library_color_layout.setSpacing(4)
        self.library_color_labels = []
        self.library_color_region_labels = []
        for index in range(6):
            cell = QVBoxLayout()
            cell.setContentsMargins(0, 0, 0, 0)
            cell.setSpacing(2)
            swatch = QLabel("—")
            swatch.setAlignment(Qt.AlignCenter)
            swatch.setFixedSize(42, 24)
            swatch.setStyleSheet("background:#252B35;border:1px solid #465061;border-radius:6px;")
            region_label = QLabel(f"Region {index}")
            region_label.setObjectName("Muted")
            region_label.setAlignment(Qt.AlignCenter)
            region_label.setWordWrap(True)
            region_label.setStyleSheet("font-size:8px;background:transparent;")
            cell.addWidget(swatch, 0, Qt.AlignCenter)
            cell.addWidget(region_label)
            self.library_color_layout.addLayout(cell, 1)
            self.library_color_labels.append(swatch)
            self.library_color_region_labels.append(region_label)
        visual_layout.addLayout(self.library_color_layout)
        visual_layout.addStretch(1)
        body_layout.addWidget(visual_panel, 4)
        body_layout.addWidget(stats_panel, 7)
        hero_layout.addWidget(self.library_body, 1)

        footer = QHBoxLayout()
        self.library_meta = QLabel("Imported: —")
        self.library_meta.setObjectName("Muted")
        footer.addWidget(self.library_meta, 1)
        self.library_open_button = QPushButton("Full export")
        self.library_open_button.setObjectName("LibraryAction")
        self.library_open_button.setEnabled(False)
        self.library_open_button.clicked.connect(self.open_library_details)
        footer.addWidget(self.library_open_button, 0, Qt.AlignRight)
        hero_layout.addLayout(footer)
        self._library_bar_animations = []
        self._library_payload_cache = {}
        split.addWidget(hero)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 5)
        split.setSizes([330, 900])
        layout.addWidget(split, 1)
        self.library_page = page
        self.main_tabs.addTab(page, "Library")
        self._library_selected_id = None
        self._library_portrait_request_id = None

    def build_color_breeding_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 14, 16, 14)
        header = QHBoxLayout()
        title = QLabel("COLOR BREEDING")
        title.setObjectName("Heading")
        header.addWidget(title)
        header.addStretch()
        layout.addLayout(header)

        split = QSplitter(Qt.Horizontal)
        sidebar = QFrame()
        sidebar.setObjectName("Panel")
        side = QVBoxLayout(sidebar)
        self.breeding_search = QLineEdit()
        self.breeding_search.setPlaceholderText("Search species…")
        self.breeding_search.textChanged.connect(self.refresh_color_breeding)
        side.addWidget(self.breeding_search)
        self.breeding_species_list = QListWidget()
        self.breeding_species_list.currentItemChanged.connect(self.show_color_breeding_species)
        side.addWidget(self.breeding_species_list, 1)
        split.addWidget(sidebar)

        content = QFrame()
        content.setObjectName("LibraryHero")
        right = QVBoxLayout(content)
        right.setContentsMargins(16, 14, 16, 14)
        species_header = QHBoxLayout()
        self.breeding_species_title = QLabel("Select a species")
        self.breeding_species_title.setObjectName("LibraryCreatureTitle")
        species_header.addWidget(self.breeding_species_title)
        species_header.addStretch()
        right.addLayout(species_header)

        body = QHBoxLayout()
        body.setSpacing(14)
        left_visual = QVBoxLayout()
        left_visual.setSpacing(8)
        self.breeding_portrait = FitPixmapLabel("Species artwork will appear here")
        self.breeding_portrait.setAlignment(Qt.AlignCenter)
        self.breeding_portrait.setMinimumSize(250, 210)
        self.breeding_portrait.setMaximumHeight(285)
        self.breeding_portrait.setStyleSheet("background:#10151D;border:1px solid #303B49;border-radius:8px;color:#8995A6;")
        left_visual.addWidget(self.breeding_portrait, 1)
        self.breeding_region_grid = QGridLayout()
        self.breeding_region_grid.setContentsMargins(0, 0, 0, 0)
        self.breeding_region_grid.setSpacing(5)
        self.breeding_region_buttons = {}
        for region in range(6):
            button = QPushButton(f"R{region}")
            button.setFixedSize(44, 44)
            button.setToolTip(f"Target color for region {region}")
            self.breeding_region_grid.addWidget(button, 0, region)
            self.breeding_region_buttons[region] = button
        left_visual.addLayout(self.breeding_region_grid)
        controls = QHBoxLayout()
        controls.addStretch()
        reset = QPushButton("Clear targets")
        reset.clicked.connect(self.clear_breeding_targets)
        controls.addWidget(reset)
        left_visual.addLayout(controls)
        body.addLayout(left_visual, 4)

        right_results = QVBoxLayout()
        right_results.setSpacing(7)
        planner_controls = QHBoxLayout()
        planner_controls.addStretch()
        save_planner = QPushButton("Save planner")
        rename_planner = QPushButton("Rename selected")
        save_planner.clicked.connect(self.save_breeding_planner)
        rename_planner.clicked.connect(self.rename_breeding_planner)
        planner_controls.addWidget(save_planner)
        planner_controls.addWidget(rename_planner)
        right_results.addLayout(planner_controls)
        self.saved_planners_scroll = QScrollArea()
        self.saved_planners_scroll.setWidgetResizable(True)
        self.saved_planners_scroll.setFrameShape(QFrame.NoFrame)
        self.saved_planners_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.saved_planners_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.saved_planners_scroll.setFixedHeight(166)
        self.saved_planners_host = QWidget()
        self.saved_planners_layout = QHBoxLayout(self.saved_planners_host)
        self.saved_planners_layout.setContentsMargins(2, 2, 2, 2)
        self.saved_planners_layout.setSpacing(8)
        self.saved_planners_scroll.setWidget(self.saved_planners_host)
        right_results.addWidget(self.saved_planners_scroll)
        self.breeding_plan_view = PedigreeGraphicsView()
        self.breeding_plan_scene = QGraphicsScene(self)
        self.breeding_plan_view.setScene(self.breeding_plan_scene)
        self.breeding_plan_view.setMinimumHeight(370)
        self.breeding_plan_view.setMinimumWidth(420)
        self.breeding_plan_view.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.breeding_plan_view.setStyleSheet("background:#10151D;border:1px solid #293544;border-radius:7px;")
        self.breeding_plan_scene.selectionChanged.connect(self.show_breeding_plan_step)
        right_results.addWidget(self.breeding_plan_view, 1)
        self.breeding_plan_detail = QLabel("Choose target colors to generate a breeding tree.")
        self.breeding_plan_detail.setObjectName("Muted")
        self.breeding_plan_detail.setMaximumHeight(24)
        self.breeding_plan_detail.setWordWrap(False)
        right_results.addWidget(self.breeding_plan_detail, 0)
        self.breeding_stats_table = QTableWidget(0, 3)
        self.breeding_stats_table.setHorizontalHeaderLabels(["Stat", "Male points", "Female points"])
        self.breeding_stats_table.verticalHeader().setVisible(False)
        self.breeding_stats_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.breeding_stats_table.setSelectionMode(QTableWidget.NoSelection)
        self.breeding_stats_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for col in (1, 2):
            self.breeding_stats_table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeToContents)
        self.breeding_stats_table.setMinimumHeight(112)
        self.breeding_stats_table.setMaximumHeight(145)
        right_results.addWidget(self.breeding_stats_table, 0)
        self.breeding_stats_table.hide()
        body.addLayout(right_results, 6)
        right.addLayout(body, 1)
        split.addWidget(content)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 7)
        split.setSizes([300, 930])
        layout.addWidget(split, 1)
        self.color_breeding_page = page
        self._breeding_data_loaded = False
        self._breeding_species = {}
        self._breeding_targets = {}
        self._breeding_pairs = []
        self._breeding_portrait_request_id = 0
        self._breeding_workers = []
        self._planner_node_items = {}
        self._planner_restore_state = None
        self._planner_store_path = APP_DIR / "color_breeding_planners.json"
        self._saved_planners = self._read_saved_planners()
        self._saved_planner_thumb_workers = []
        self._refresh_saved_planner_combo()
        self.main_tabs.addTab(page, "Color Breeding")

    def build_quick_color_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 14, 16, 14)
        header = QHBoxLayout()
        title = QLabel("QUICK COLOR")
        title.setObjectName("Heading")
        header.addWidget(title)
        header.addSpacing(16)
        self.quick_color_species_combo = QComboBox()
        self.quick_color_species_combo.setMinimumWidth(220)
        self.quick_color_species_combo.currentIndexChanged.connect(self.show_quick_color_species)
        header.addWidget(self.quick_color_species_combo)
        header.addStretch()
        layout.addLayout(header)

        filter_header = QHBoxLayout()
        filter_header.addWidget(QLabel("TARGET COLORS"))
        filter_header.addStretch()
        clear_targets = QPushButton("Clear targets")
        clear_targets.clicked.connect(self.clear_quick_color_targets)
        filter_header.addWidget(clear_targets)
        layout.addLayout(filter_header)
        self.quick_color_any_region_grid = QHBoxLayout()
        self.quick_color_any_region_grid.setSpacing(6)
        self.quick_color_any_region_buttons = []
        self._quick_color_any_region_targets = []
        self._rebuild_quick_color_any_region_buttons()
        layout.addLayout(self.quick_color_any_region_grid)
        self.quick_color_region_grid = QHBoxLayout()
        self.quick_color_region_grid.setContentsMargins(0, 0, 0, 0)
        self.quick_color_region_grid.setSpacing(6)
        self.quick_color_region_buttons = {}
        for region in range(6):
            button = QPushButton(f"R{region}")
            button.setFixedSize(44, 44)
            button.setToolTip(f"Filter by numbered region {region}")
            button.clicked.connect(lambda checked=False, r=region: self.choose_quick_color_region(r))
            self.quick_color_region_grid.addWidget(button)
            self.quick_color_region_buttons[region] = button
        self.quick_color_region_grid.addStretch(1)

        layout.addLayout(self.quick_color_region_grid)
        layout.addWidget(QLabel("Browse possible new offspring variants"))
        self.quick_color_summary = QLabel("Select a species to browse its available color lines.")
        self.quick_color_summary.setObjectName("Muted")
        layout.addWidget(self.quick_color_summary)
        self.quick_color_scroll = QScrollArea()
        self.quick_color_scroll.setWidgetResizable(True)
        self.quick_color_scroll.setFrameShape(QFrame.NoFrame)
        self.quick_color_grid_host = QWidget()
        self.quick_color_grid = QGridLayout(self.quick_color_grid_host)
        self.quick_color_grid.setContentsMargins(4, 4, 4, 4)
        self.quick_color_grid.setSpacing(12)
        self.quick_color_scroll.setWidget(self.quick_color_grid_host)
        layout.addWidget(self.quick_color_scroll, 1)
        self._quick_color_workers = []
        self._quick_color_rank_workers = []
        self._quick_color_rank_token = 0
        self._quick_color_rank_cache = {}
        self._quick_color_portrait_request_id = 0
        self._quick_color_card_labels = {}
        self._quick_color_card_widgets = {}
        self._quick_color_portrait_cache = {}
        self._quick_color_render_keys = {}
        self.quick_color_page = page
        self._quick_color_data_loaded = False
        self.main_tabs.addTab(page, "Quick Color")

    def refresh_quick_color_species(self):
        if not hasattr(self, "quick_color_species_combo"):
            return
        species_names = list(getattr(self, "_breeding_species", {}).keys())
        previous = self.quick_color_species_combo.currentText()
        self.quick_color_species_combo.blockSignals(True)
        self.quick_color_species_combo.clear()
        self.quick_color_species_combo.addItems(species_names)
        if previous in species_names:
            self.quick_color_species_combo.setCurrentText(previous)
        self.quick_color_species_combo.blockSignals(False)
        if species_names:
            self.show_quick_color_species(self.quick_color_species_combo.currentIndex())
        else:
            self._quick_color_card_labels = {}
            while self.quick_color_grid.count():
                item = self.quick_color_grid.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
            self.quick_color_summary.setText("No species in your Library")

    def show_quick_color_species(self, index):
        if index < 0 or not hasattr(self, "quick_color_species_combo"):
            return
        species = self.quick_color_species_combo.currentText()
        creatures = self._breeding_species.get(species, [])
        self._quick_color_species = species
        self._quick_color_card_widgets = {}
        self._quick_color_card_labels = {}
        while self.quick_color_grid.count():
            item = self.quick_color_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._quick_color_portrait_request_id += 1
        if not creatures:
            self._quick_color_variants = []
            self._render_quick_color_variants([])
            self.quick_color_summary.setText("No creatures available for this species.")
            return
        first = creatures[0]
        active = get_active_color_regions(first.get("species_path", ""), first.get("species_tag", ""), species)
        regions = list(range(6)) if active is None else list(active)
        self._quick_color_regions = regions
        self._quick_color_targets = {}
        self._quick_color_any_region_targets = list(getattr(self, "_quick_color_any_region_targets", []))
        self._rebuild_quick_color_any_region_buttons()
        self._quick_color_color_options = {}
        palette = get_ark_color_palette()
        for region, button in self.quick_color_region_buttons.items():
            enabled = region in regions
            button.setVisible(enabled)
            button.setEnabled(enabled)
            options = {int(color_id): dict(color) for color_id, color in palette.items()}
            if enabled:
                for creature in creatures:
                    color = creature.get("colors", {}).get(str(region), {}) or {}
                    color_id = color.get("ark_color_id")
                    if color_id is not None:
                        options[int(color_id)] = {**options.get(int(color_id), {}), **color}
            self._quick_color_color_options[region] = options
            self._update_quick_color_region_button(region)
        self._update_quick_color_any_region_buttons()
        normalized_species = (species or "").replace(" ", "").replace("-", "").lower()
        allow_sexless = "maelizard" in normalized_species or "maeguana" in normalized_species
        self._quick_color_rank_token += 1
        token = self._quick_color_rank_token
        for worker in tuple(self._quick_color_rank_workers):
            worker.requestInterruption()
        cached_variants = self._quick_color_rank_cache.get(species)
        if cached_variants is not None:
            self._finish_quick_color_ranking(token, cached_variants)
            return
        self._quick_color_variants = []
        self.quick_color_summary.setText(
            f"Searching multi-generation breeding routes using up to 6 of {len(creatures)} Library creatures…"
        )
        worker = QuickColorRankingWorker(token, creatures, regions, allow_sexless, self)
        self._quick_color_rank_workers.append(worker)
        worker.completed.connect(self._finish_quick_color_ranking)
        worker.finished.connect(
            lambda w=worker: self._quick_color_rank_workers.remove(w)
            if w in self._quick_color_rank_workers else None
        )
        worker.start()

    def _finish_quick_color_ranking(self, token, variants):
        if token != getattr(self, "_quick_color_rank_token", None):
            return
        self._quick_color_variants = variants
        self._quick_color_rank_cache[self._quick_color_species] = variants
        self._render_quick_color_variants(variants[:48])
        self.apply_quick_color_filters()

    def _update_quick_color_region_button(self, region):
        button = self.quick_color_region_buttons[region]
        target = self._quick_color_targets.get(region)
        button.setText(f"R{region}")
        color = self._quick_color_color_options.get(region, {}).get(target, {}) if target is not None else {}
        hex_color = color.get("hex")
        if hex_color:
            qcolor = QColor(hex_color)
            luminance = (0.299*qcolor.red() + 0.587*qcolor.green() + 0.114*qcolor.blue()) / 255
            foreground = "#111318" if luminance > 0.56 else "#FFFFFF"
            button.setStyleSheet(f"QPushButton {{ background:{hex_color}; color:{foreground}; border:2px solid #398DE5; border-radius:5px; font-weight:700; }}")
            button.setToolTip(f"Region {region} · Color ID {target}")
        else:
            button.setStyleSheet("")
            button.setToolTip(f"Region {region} · Any color")

    def choose_quick_color_region(self, region):
        options = self._quick_color_color_options.get(region, {})
        if not options:
            return
        popup = ColorPickerPopup(self, Qt.Popup | Qt.FramelessWindowHint)
        popup.setObjectName("Panel")
        popup.setFixedWidth(5 * 44 + 6 * 5 + 16)
        outer = QVBoxLayout(popup)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(6)
        clear = QPushButton("Any color · Clear")
        clear.setFixedHeight(28)
        outer.addWidget(clear)
        host = QWidget()
        grid = QGridLayout(host)
        grid.setContentsMargins(2, 2, 2, 2)
        grid.setSpacing(5)
        selected = self._quick_color_targets.get(region)
        def pick(color_id):
            popup.close()
            if color_id is None:
                self._quick_color_targets.pop(region, None)
            else:
                self._quick_color_targets[region] = int(color_id)
            self._update_quick_color_region_button(region)
            self.apply_quick_color_filters()
        clear.clicked.connect(lambda: pick(None))
        for index, (color_id, data) in enumerate(sorted(options.items())):
            qcolor = QColor(data.get("hex") or "#343B46")
            if not qcolor.isValid():
                qcolor = QColor("#343B46")
            luminance = (0.299*qcolor.red() + 0.587*qcolor.green() + 0.114*qcolor.blue()) / 255
            foreground = "#111318" if luminance > 0.56 else "#FFFFFF"
            tile = ColorSwatchButton(color_id)
            tile.setFixedSize(44, 44)
            border = "#55A7FF" if color_id == selected else "#657080"
            thickness = 3 if color_id == selected else 1
            tile.setStyleSheet(f"QPushButton {{ background:{qcolor.name()}; color:{foreground}; border:{thickness}px solid {border}; border-radius:5px; font-weight:700; }} QPushButton:hover {{ border:3px solid #80C0FF; }}")
            tile.setToolTip(data.get("ark_color_name") or f"ARK Color ID {color_id}")
            tile.clicked.connect(lambda checked=False, value=color_id: pick(value))
            grid.addWidget(tile, index // 5, index % 5)
        rows = (len(options) + 4) // 5
        content_height = rows * 44 + max(0, rows - 1) * 5 + 4
        screen = popup.screen().availableGeometry()
        max_scroll_height = max(80, min(360, int(screen.height() * 0.55)))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setFixedHeight(min(content_height, max_scroll_height))
        scroll.setWidget(host)
        outer.addWidget(scroll)
        popup.adjustSize()
        x = min(max(screen.left(), QCursor.pos().x()), screen.right() - popup.width())
        y = QCursor.pos().y() + 8
        if y + popup.height() > screen.bottom():
            y = max(screen.top(), QCursor.pos().y() - popup.height() - 8)
        popup.move(x, y)
        popup.show()

    def _rebuild_quick_color_any_region_buttons(self):
        if not hasattr(self, "quick_color_any_region_grid"):
            return
        while self.quick_color_any_region_grid.count():
            item = self.quick_color_any_region_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.quick_color_any_region_buttons = []
        targets = getattr(self, "_quick_color_any_region_targets", [])
        # One empty slot is always visible; each selected color reveals the next slot.
        slot_count = min(6, len(targets) + 1)
        for slot in range(slot_count):
            target = targets[slot] if slot < len(targets) else None
            button = QPushButton("+" if target is None else str(target))
            button.setFixedSize(44, 44)
            button.setToolTip("Choose a color that may appear in any active region" if target is None
                              else f"Any active region · Color ID {target}")
            if target is not None:
                color = next((opts[target] for opts in self._quick_color_color_options.values() if target in opts), {})
                hex_color = color.get("hex", "#343B46")
                qcolor = QColor(hex_color)
                luminance = (0.299*qcolor.red() + 0.587*qcolor.green() + 0.114*qcolor.blue()) / 255
                foreground = "#111318" if luminance > 0.56 else "#FFFFFF"
                button.setStyleSheet(f"QPushButton {{ background:{hex_color}; color:{foreground}; border:2px solid #398DE5; border-radius:5px; font-weight:700; }} QPushButton:hover {{ border:3px solid #80C0FF; }}")
            else:
                button.setStyleSheet("QPushButton { border:1px dashed #657080; border-radius:5px; font-size:16pt; }")
            button.clicked.connect(lambda checked=False, s=slot: self.choose_quick_color_any_region(s))
            self.quick_color_any_region_grid.addWidget(button)
            self.quick_color_any_region_buttons.append(button)

    def choose_quick_color_any_region(self, slot):
        options = get_ark_color_palette()
        for group in self._quick_color_color_options.values():
            for color_id, data in group.items():
                options[int(color_id)] = {**options.get(int(color_id), {}), **data}
        if not options:
            return
        popup = ColorPickerPopup(self, Qt.Popup | Qt.FramelessWindowHint)
        popup.setObjectName("Panel")
        popup.setFixedWidth(5 * 44 + 46)
        outer = QVBoxLayout(popup)
        clear = QPushButton("Remove this filter")
        outer.addWidget(clear)
        host = QWidget()
        grid = QGridLayout(host)
        grid.setSpacing(5)
        targets = getattr(self, "_quick_color_any_region_targets", [])
        selected = targets[slot] if slot < len(targets) else None
        def pick(value):
            popup.close()
            targets = list(getattr(self, "_quick_color_any_region_targets", []))
            if value is None:
                if slot < len(targets):
                    targets.pop(slot)
            else:
                while len(targets) <= slot:
                    targets.append(None)
                targets[slot] = int(value)
            while targets and targets[-1] is None:
                targets.pop()
            self._quick_color_any_region_targets = targets[:6]
            self._rebuild_quick_color_any_region_buttons()
            self.apply_quick_color_filters()
        clear.clicked.connect(lambda: pick(None))
        for index, (color_id, data) in enumerate(sorted(options.items())):
            qc = QColor(data.get("hex") or "#343B46")
            tile = ColorSwatchButton(color_id)
            tile.setFixedSize(44, 44)
            luminance = (0.299*qc.red() + 0.587*qc.green() + 0.114*qc.blue()) / 255
            foreground = "#111318" if luminance > 0.56 else "#FFFFFF"
            tile.setStyleSheet(f"QPushButton {{ background:{qc.name()}; color:{foreground}; border:{3 if color_id == selected else 1}px solid {'#55A7FF' if color_id == selected else '#657080'}; border-radius:5px; font-weight:700; }} QPushButton:hover {{ border:3px solid #80C0FF; }}")
            tile.setToolTip(data.get("ark_color_name") or f"ARK Color ID {color_id}")
            tile.clicked.connect(lambda checked=False, value=color_id: pick(value))
            grid.addWidget(tile, index // 5, index % 5)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFixedHeight(min(((len(options)+4)//5)*49+4, 360))
        scroll.setWidget(host)
        outer.addWidget(scroll)
        popup.adjustSize()
        screen = popup.screen().availableGeometry()
        popup.move(min(max(screen.left(), QCursor.pos().x()), screen.right()-popup.width()),
                   min(QCursor.pos().y()+8, screen.bottom()-popup.height()))
        popup.show()

    def _update_quick_color_any_region_buttons(self):
        self._rebuild_quick_color_any_region_buttons()

    def clear_quick_color_targets(self):
        self._quick_color_targets = {}
        self._quick_color_any_region_targets = []
        for region in self._quick_color_regions:
            self._update_quick_color_region_button(region)
        self._update_quick_color_any_region_buttons()
        self.apply_quick_color_filters()

    def apply_quick_color_filters(self, *_):
        variants = getattr(self, "_quick_color_variants", [])
        targets = getattr(self, "_quick_color_targets", {})
        any_targets = [v for v in getattr(self, "_quick_color_any_region_targets", []) if v is not None]
        filtered = [
            variant for variant in variants
            if all(variant.get("combo", {}).get(region) == color_id
                   for region, color_id in targets.items())
            and all(any(color_id == target for color_id in variant.get("combo", {}).values())
                    for target in any_targets)
        ]
        visible = filtered[:48]
        visible_keys = {tuple(sorted(variant["combo"].items())) for variant in visible}
        # Reposition visible cards into a compact grid; hidden results must not
        # leave empty cells behind after a filter change.
        for index, variant in enumerate(visible):
            key = tuple(sorted(variant["combo"].items()))
            card = self._quick_color_card_widgets.get(key)
            if card is not None:
                self.quick_color_grid.addWidget(card, index // 3, index % 3)
                card.setVisible(True)
        for key, card in getattr(self, "_quick_color_card_widgets", {}).items():
            if key not in visible_keys:
                card.setVisible(False)
        if not variants:
            self.quick_color_summary.setText("No color combinations have been calculated yet.")
        elif not filtered:
            self.quick_color_summary.setText("No variants match the selected color filters.")
        else:
            self.quick_color_summary.setText(
                f"{len(filtered)} matching offspring variants · showing {min(48, len(filtered))} · "
                "most solid combinations first"
            )

    def _render_quick_color_variants(self, variants):
        self._quick_color_portrait_request_id += 1
        render_id = self._quick_color_portrait_request_id
        for worker in tuple(self._quick_color_workers):
            worker.requestInterruption()
        while self.quick_color_grid.count():
            item = self.quick_color_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._quick_color_card_labels = {}
        total = len(variants)
        shown = variants[:48]
        if not shown:
            self.quick_color_summary.setText("No variants match the selected color filters.")
            return
        self.quick_color_summary.setText(
            f"{total} matching offspring variants · showing {len(shown)} · most solid combinations first"
        )
        for index, variant in enumerate(shown):
            card = QFrame()
            card.setObjectName("LibraryHero")
            card.setStyleSheet(self.themed_style(
                "QFrame#LibraryHero { background:#171E28; border:1px solid #303B49; border-radius:9px; }"
                "QLabel { background:transparent; border:0; }"
            ))
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(10, 10, 10, 10)
            card_layout.setSpacing(6)
            name = QLabel(f"Variant {index + 1} · {self._quick_color_species}")
            name.setStyleSheet("color:#F3F5F8;font-weight:600;")
            card_layout.addWidget(name)
            portrait = QLabel("Rendering offspring variant…")
            portrait.setAlignment(Qt.AlignCenter)
            portrait.setFixedSize(220, 150)
            portrait.setStyleSheet(self.themed_style(
                "background:#10151D;border:1px solid #303B49;border-radius:6px;color:#8995A6;"
            ))
            card_layout.addWidget(portrait, 0, Qt.AlignHCenter)
            solid = QLabel(
                f"Solid color: {variant['dominant_count']}/{variant['region_count']} regions · "
                f"Color ID {variant['dominant_color_id']} · {variant['probability']:.1%} route chance · {variant.get('generations', 1)} generation(s)"
            )
            solid.setStyleSheet("color:#B8C5D5;font-size:9pt;")
            card_layout.addWidget(solid)
            swatches = QHBoxLayout()
            swatches.setSpacing(4)
            for region in self._quick_color_regions:
                color = variant["colors"].get(str(region), {})
                swatch = QLabel(f"R{region}")
                swatch.setAlignment(Qt.AlignCenter)
                swatch.setFixedSize(38, 24)
                swatch.setToolTip(f"Region {region} · Color ID {variant['combo'][region]}")
                swatch.setStyleSheet(
                    f"background:{color.get('hex', '#303844')};color:#FFFFFF;"
                    "border:1px solid #647184;border-radius:4px;font-size:8pt;"
                )
                swatches.addWidget(swatch)
            swatches.addStretch()
            card_layout.addLayout(swatches)
            plan = variant.get("plan") or {}
            founders = []
            for step in plan.get("steps", []):
                for parent in (step.get("male"), step.get("female")):
                    if parent and parent.get("generation", 0) == 0:
                        founder_name = parent.get("name", "Library creature")
                        if founder_name not in founders:
                            founders.append(founder_name)
            route_text = (
                f"{variant.get('generations', 1)} generation(s) · "
                f"{len(plan.get('steps', []))} matings · founders: " + ", ".join(founders[:8])
            )
            parents = QLabel(route_text)
            parents.setStyleSheet("color:#91A1B5;font-size:8pt;")
            parents.setWordWrap(True)
            card_layout.addWidget(parents)
            choose = QPushButton("Use this variant · open planner")
            choose.setObjectName("Primary")
            choose.clicked.connect(lambda checked=False, selected=variant: self.select_quick_color_variant(selected))
            card_layout.addWidget(choose)
            self.quick_color_grid.addWidget(card, index // 3, index % 3)
            self._quick_color_card_labels[index] = portrait
            self._quick_color_card_widgets[tuple(sorted(variant["combo"].items()))] = card

        self._quick_color_render_keys = {
            index: tuple(sorted(variant["combo"].items())) for index, variant in enumerate(shown)
        }
        missing = []
        for index, variant in enumerate(shown):
            cache_key = self._quick_color_render_keys[index]
            image_bytes = self._quick_color_portrait_cache.get(cache_key)
            if image_bytes:
                self.apply_quick_color_gallery_portrait(
                    index, image_bytes, "", self._quick_color_card_labels.get(index), render_id
                )
            else:
                missing.append((index, variant["colors"]))
        if missing:
            first = self._breeding_species.get(self._quick_color_species, [{}])[0]
            worker = QuickColorGalleryWorker(
                first.get("species_tag", ""), self._quick_color_species, first.get("species_path", ""),
                missing, self
            )
            self._quick_color_workers.append(worker)
            worker.completed.connect(
                lambda index, image_bytes, message, token=render_id:
                    self.apply_quick_color_gallery_portrait(
                        index, image_bytes, message, self._quick_color_card_labels.get(index), token
                    )
            )
            worker.finished.connect(
                lambda w=worker: self._quick_color_workers.remove(w) if w in self._quick_color_workers else None
            )
            worker.start()

    def select_quick_color_variant(self, variant):
        """Send a selected Quick Color offspring combination to Color Breeding."""
        species = self._quick_color_species
        if not getattr(self, "_breeding_data_loaded", False):
            self.refresh_color_breeding()
        index = next((i for i in range(self.breeding_species_list.count())
                      if self.breeding_species_list.item(i).data(Qt.UserRole) == species), -1)
        if index < 0:
            self.status.setText("This species is no longer available in your Library.")
            return
        self.breeding_species_list.setCurrentRow(index)
        self._breeding_targets = {int(region): int(color_id) for region, color_id in variant["combo"].items()}
        for region in range(6):
            if region in self._breeding_active_regions:
                self._update_breeding_region_button(region)
        self._request_breeding_portrait()
        self.calculate_color_breeding()
        self.main_tabs.setCurrentWidget(self.color_breeding_page)
        self.status.setText("Quick Color variant loaded into the Color Breeding planner.")

    def apply_quick_color_gallery_portrait(self, creature_id, image_bytes, message, label, render_id):
        if render_id != self._quick_color_portrait_request_id or label is None:
            return
        if image_bytes:
            cache_key = getattr(self, "_quick_color_render_keys", {}).get(creature_id)
            if cache_key is not None:
                self._quick_color_portrait_cache[cache_key] = image_bytes
            pixmap = QPixmap()
            if pixmap.loadFromData(image_bytes, "PNG"):
                label.setPixmap(pixmap.scaled(label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
                label.setText("")
                return
        label.setText(message or "Creature artwork unavailable")

    def display_creature_name(self, row):
        original = row.get("name")
        if self.db._is_export_filename(original):
            return row.get("display_name") or original
        return original or row.get("display_name") or "Unnamed"

    def _breeding_payload(self, row):
        payload_json = row.get("payload_json") or "{}"
        try:
            cache = getattr(self, "_breeding_payload_cache", None)
            if cache is None:
                self._breeding_payload_cache = {}
                cache = self._breeding_payload_cache
            cached = cache.get(row["id"])
            if cached and cached[0] == payload_json:
                return cached[1]
            payload = json.loads(payload_json)
        except (TypeError, ValueError):
            payload = {}
        if payload.get("raw_text"):
            try:
                extracted = parse_export(payload["raw_text"], row.get("source_file") or "").to_dict()
                for key in ("stat_points", "stat_point_ranges", "stat_mutations", "stats",
                            "species_path", "species_tag"):
                    if not payload.get(key) and extracted.get(key):
                        payload[key] = extracted[key]
            except Exception:
                pass
        colors = {}
        for source in (payload.get("colors"), row.get("colors_json")):
            if isinstance(source, str):
                try:
                    source = json.loads(source)
                except (TypeError, ValueError):
                    source = {}
            if isinstance(source, dict):
                for region, color in source.items():
                    if isinstance(color, dict) and color.get("ark_color_id") is not None:
                        colors[str(region)] = dict(color)
        if payload.get("raw_text"):
            for region, color in parse_color_regions(payload["raw_text"]).items():
                if isinstance(color, dict) and color.get("ark_color_id") is not None:
                    colors[str(region)] = {**color, **colors.get(str(region), {})}
        stats = payload.get("stat_points") or {}
        mutations = payload.get("stat_mutations") or {}
        if stats:
            stats = {key: max(0, int(value or 0) - int(mutations.get(key, 0) or 0))
                     for key, value in stats.items()}
        elif payload.get("stat_point_ranges"):
            stats = {key: (value.get("wild") or [0])[0] for key, value in payload["stat_point_ranges"].items()}
        result = {
            "id": row["id"], "name": self.display_creature_name(row), "species": row.get("species") or "Unknown species",
            "sex": row.get("sex") or "Unknown", "level": row.get("level"), "colors": colors,
            "stat_points": stats, "stats": payload.get("stats") or {},
            "species_path": payload.get("species_path", ""), "species_tag": payload.get("species_tag", ""),
        }
        self._breeding_payload_cache[row["id"]] = (payload_json, result)
        return result

    def _handle_main_tab_changed(self, index):
        page = self.main_tabs.widget(index)
        if page is self.library_page and getattr(self, "_library_data_dirty", True):
            self.refresh_library()
        elif page is self.color_breeding_page and not self._breeding_data_loaded:
            self.refresh_color_breeding()
        elif page is self.quick_color_page:
            if not self._breeding_data_loaded:
                self.refresh_color_breeding()
            if not self._quick_color_data_loaded:
                self._quick_color_data_loaded = True
                self.refresh_quick_color_species()

    def refresh_color_breeding(self):
        if not hasattr(self, "breeding_species_list"):
            return
        if getattr(self, "_breeding_loading", False):
            self._breeding_refresh_pending = True
            return
        self._breeding_loading = True
        self._breeding_refresh_pending = False
        self._breeding_load_token = getattr(self, "_breeding_load_token", 0) + 1
        token = self._breeding_load_token
        self._breeding_previous_species = getattr(self, "_breeding_current_species", "") or self.breeding_species_title.text()
        self._breeding_query = self.breeding_search.text().strip().casefold()
        self._breeding_species = {}
        if hasattr(self, "_quick_color_rank_cache"):
            self._quick_color_rank_cache.clear()
        self.breeding_species_list.clear()
        self.breeding_species_title.setText("Loading creature library…")
        self.breeding_species_list.setEnabled(True)
        worker = BreedingLibraryWorker(self.db, self._breeding_query, APP_DIR / "breeding_library_cache.json", self)
        self._breeding_library_worker = worker
        worker.creature_loaded.connect(lambda creature, t=token: self._append_breeding_creature(t, creature))
        worker.completed.connect(lambda groups, t=token: self._finish_color_breeding_load(t, groups))
        worker.start()

    def _append_breeding_creature(self, token, creature):
        if token != getattr(self, "_breeding_load_token", None):
            return
        species = creature.get("species") or "Unknown species"
        creatures = self._breeding_species.setdefault(species, [])
        creatures.append(creature)
        item = next((self.breeding_species_list.item(i) for i in range(self.breeding_species_list.count())
                     if self.breeding_species_list.item(i).data(Qt.UserRole) == species), None)
        if item is None:
            item = QListWidgetItem(f"{species}\n1 creature")
            item.setData(Qt.UserRole, species)
            self.breeding_species_list.addItem(item)
            if self.breeding_species_list.currentRow() < 0:
                self.breeding_species_list.setCurrentItem(item)
        else:
            count = len(creatures)
            item.setText(f"{species}\n{count} creature{'s' if count != 1 else ''}")

    def _finish_color_breeding_load(self, token, groups):
        if token != getattr(self, "_breeding_load_token", None):
            return
        self._breeding_species = groups
        self._breeding_data_loaded = True
        self._breeding_loading = False
        self.breeding_species_list.setEnabled(True)
        self.breeding_species_list.blockSignals(True)
        self.breeding_species_list.clear()
        for species, creatures in groups.items():
            item = QListWidgetItem(f"{species}\n{len(creatures)} creatures")
            item.setData(Qt.UserRole, species)
            self.breeding_species_list.addItem(item)
        row = next((i for i in range(self.breeding_species_list.count())
                    if self.breeding_species_list.item(i).data(Qt.UserRole) == self._breeding_previous_species), 0)
        if self.breeding_species_list.count():
            self.breeding_species_list.setCurrentRow(row)
        self.breeding_species_list.blockSignals(False)
        if self.breeding_species_list.count():
            self.show_color_breeding_species(self.breeding_species_list.currentItem(), None)
        else:
            self.breeding_species_title.setText("No species in your library")
            self.breeding_portrait.clear()
            self.breeding_portrait.setText("Your library is empty")
        self._refresh_saved_planner_combo(getattr(self, "_selected_saved_planner_name", None))
        if getattr(self, "_quick_color_data_loaded", False):
            self.refresh_quick_color_species()
        if getattr(self, "_breeding_refresh_pending", False):
            QTimer.singleShot(0, self.refresh_color_breeding)

    def show_color_breeding_species(self, current, previous=None):
        if current is None:
            return
        species = current.data(Qt.UserRole)
        creatures = self._breeding_species.get(species, [])
        if not creatures:
            return
        self._breeding_current_species = species
        self._breeding_targets = {}
        self._breeding_preview = None
        self.breeding_species_title.setText(species)
        first = creatures[0]
        active = get_active_color_regions(first.get("species_path", ""), first.get("species_tag", ""), species)
        self._breeding_active_regions = list(range(6)) if active is None else list(active)
        self._breeding_color_options = {}
        for region in range(6):
            button = self.breeding_region_buttons[region]
            enabled = region in self._breeding_active_regions
            button.setVisible(enabled)
            button.setEnabled(enabled)
            # Keep the original Library-based picker: only colors actually
            # present on imported creatures of this species are selectable.
            options = {}
            if enabled:
                for creature in creatures:
                    color = creature["colors"].get(str(region), creature["colors"].get(region)) or {}
                    color_id = color.get("ark_color_id")
                    if color_id is None:
                        continue
                    options[int(color_id)] = {**options.get(int(color_id), {}), **color}
            self._breeding_color_options[region] = options
            self._update_breeding_region_button(region)
        self._breeding_species_path = first.get("species_path", "")
        self._breeding_species_tag = first.get("species_tag", "")
        self._breeding_portrait_colors = {}
        self._request_breeding_portrait()
        self.calculate_color_breeding()

    def _update_breeding_region_button(self, region):
        button = self.breeding_region_buttons[region]
        target = self._breeding_targets.get(region)
        button.setText(f"R{region}")
        if target is None:
            button.setStyleSheet("")
            button.setToolTip(f"Region {region} · Any color")
            return
        color = self._breeding_color_options.get(region, {}).get(target, {})
        hex_color = color.get("hex")
        if hex_color:
            qcolor = QColor(hex_color)
            luminance = (0.299*qcolor.red() + 0.587*qcolor.green() + 0.114*qcolor.blue()) / 255
            foreground = "#111318" if luminance > 0.56 else "#FFFFFF"
            button.setStyleSheet(f"QPushButton {{ background:{hex_color}; color:{foreground}; border:2px solid #398DE5; border-radius:5px; font-weight:700; }}")
        else:
            button.setStyleSheet("border:2px solid #398DE5;")
        button.setToolTip(f"Region {region} · Color ID {target}")

    def choose_breeding_color(self, region):
        options = self._breeding_color_options.get(region, {})
        if not options:
            return
        popup = ColorPickerPopup(self, Qt.Popup | Qt.FramelessWindowHint)
        popup.setObjectName("Panel")
        popup.setFixedWidth(5 * 58 + 6 * 5 + 16)
        outer = QVBoxLayout(popup)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(6)
        clear = QPushButton("Any color · Clear")
        clear.setFixedHeight(28)
        outer.addWidget(clear)
        host = QWidget()
        grid = QGridLayout(host)
        grid.setContentsMargins(2, 2, 2, 2)
        grid.setSpacing(5)
        selected = self._breeding_targets.get(region)
        def pick(color_id):
            self._breeding_preview = None
            popup.close()
            if color_id is None:
                self._breeding_targets.pop(region, None)
            else:
                self._breeding_targets[region] = int(color_id)
            self._update_breeding_region_button(region)
            self._request_breeding_portrait()
            self.calculate_color_breeding()
        clear.clicked.connect(lambda: pick(None))
        for index, (color_id, data) in enumerate(sorted(options.items())):
            qcolor = QColor(data.get("hex") or "#343B46")
            if not qcolor.isValid():
                qcolor = QColor("#343B46")
            luminance = (0.299*qcolor.red() + 0.587*qcolor.green() + 0.114*qcolor.blue()) / 255
            foreground = "#111318" if luminance > 0.56 else "#FFFFFF"
            tile = ColorSwatchButton(color_id)
            tile.setFixedSize(58, 42)
            border = "#55A7FF" if color_id == selected else "#657080"
            thickness = 3 if color_id == selected else 1
            tile.setStyleSheet(f"QPushButton {{ background:{qcolor.name()}; color:{foreground}; border:{thickness}px solid {border}; border-radius:5px; font-weight:700; }} QPushButton:hover {{ border:3px solid #80C0FF; }}")
            tile.setToolTip(data.get("ark_color_name") or f"ARK Color ID {color_id}")
            tile.hovered.connect(lambda value, r=region: self.preview_breeding_color(r, value))
            tile.clicked.connect(lambda checked=False, value=color_id: pick(value))
            grid.addWidget(tile, index // 5, index % 5)
        rows = (len(options) + 4) // 5
        content_height = rows * 42 + max(0, rows - 1) * 5 + 4
        screen = popup.screen().availableGeometry()
        max_scroll_height = max(80, min(360, int(screen.height() * 0.55)))
        scroll_height = min(content_height, max_scroll_height)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setFixedHeight(scroll_height)
        scroll.setWidget(host)
        outer.addWidget(scroll)
        popup.pointer_left.connect(lambda r=region: self.clear_breeding_preview(r))
        popup.adjustSize()
        x = min(max(screen.left(), QCursor.pos().x()), screen.right() - popup.width())
        y = QCursor.pos().y() + 8
        if y + popup.height() > screen.bottom():
            y = max(screen.top(), QCursor.pos().y() - popup.height() - 8)
        popup.move(x, y)
        popup.show()

    def preview_breeding_color(self, region, color_id):
        if self._breeding_preview == (region, int(color_id)):
            return
        self._breeding_preview = (region, int(color_id))
        self._request_breeding_portrait()

    def clear_breeding_preview(self, region):
        if getattr(self, "_breeding_preview", None) and self._breeding_preview[0] == region:
            self._breeding_preview = None
            self._request_breeding_portrait()

    def clear_breeding_targets(self):
        self._breeding_targets = {}
        for region in range(6):
            if region in self._breeding_active_regions:
                self._update_breeding_region_button(region)
        self._request_breeding_portrait()
        self.calculate_color_breeding()

    def _request_breeding_portrait(self):
        self._breeding_portrait_request_id += 1
        request_id = self._breeding_portrait_request_id
        self.breeding_portrait.setPixmap(QPixmap())
        self.breeding_portrait.setText("Rendering target colors…")
        colors = {}
        creatures = self._breeding_species.get(getattr(self, "_breeding_current_species", ""), [])
        preview = getattr(self, "_breeding_preview", None)
        for region in self._breeding_active_regions:
            target = preview[1] if preview and preview[0] == region else self._breeding_targets.get(region)
            color = self._breeding_color_options.get(region, {}).get(target) if target is not None else None
            if color is None:
                color = next((c["colors"].get(str(region), c["colors"].get(region)) for c in creatures
                              if c["colors"].get(str(region), c["colors"].get(region))), None)
            if color:
                colors[region] = color
        worker = PortraitWorker(request_id, self._breeding_species_tag, self._breeding_current_species,
                                self._breeding_species_path, colors, self)
        self._breeding_workers.append(worker)
        worker.completed.connect(self.apply_breeding_portrait_result)
        worker.finished.connect(lambda w=worker: self._breeding_workers.remove(w) if w in self._breeding_workers else None)
        worker.start()

    def apply_breeding_portrait_result(self, request_id, image_bytes, message):
        if request_id != self._breeding_portrait_request_id:
            return
        if image_bytes:
            pixmap = QPixmap()
            if pixmap.loadFromData(image_bytes, "PNG"):
                self.breeding_portrait.setPixmap(pixmap)
                self.breeding_portrait.setText("")
                return
        self.breeding_portrait.setPixmap(QPixmap())
        self.breeding_portrait.setText(message or "Creature artwork unavailable")

    def calculate_color_breeding(self):
        species = getattr(self, "_breeding_current_species", None)
        creatures = self._breeding_species.get(species, []) if species else []
        if not self._breeding_targets:
            self._breeding_plan = None
            self._planner_node_items = {}
            self.breeding_stats_table.setRowCount(0)
            self._breeding_pairs = []
            self.breeding_plan_scene.clear()
            self.breeding_plan_detail.setText("Choose target colors to generate a breeding tree.")
            return
        targets = {region: color_id for region, color_id in self._breeding_targets.items()}
        normalized_species = (species or "").replace(" ", "").replace("-", "").lower()
        allow_sexless = "maelizard" in normalized_species or "maeguana" in normalized_species
        males = [c for c in creatures if c["sex"].lower() == "male"]
        females = [c for c in creatures if c["sex"].lower() == "female"]
        if (len(creatures) < 2) if allow_sexless else (not males or not females):
            self._breeding_plan = None
            self._planner_node_items = {}
            self.breeding_stats_table.setRowCount(0)
            self._breeding_pairs = []
            self.breeding_plan_scene.clear()
            self.breeding_plan_detail.setText("At least two creatures are required." if allow_sexless else "Both sexes are required.")
            return
        self._breeding_pairs = []
        self._breeding_plan = plan_color_breeding(
            creatures, targets, max_generations=4, allow_sexless=allow_sexless
        )
        self.render_breeding_plan()

    def apply_planner_portrait(self, item, image_bytes, render_id):
        """Apply an asynchronously rendered portrait to its planner card."""
        if render_id != getattr(self, "_planner_render_id", None) or not image_bytes:
            return
        pixmap = QPixmap()
        if not pixmap.loadFromData(image_bytes, "PNG"):
            return
        try:
            item.setPixmap(pixmap.scaled(126, 126, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        except RuntimeError:
            # The scene may have been rebuilt while this worker was finishing.
            return

    def render_breeding_plan(self):
        self._planner_render_id = getattr(self, "_planner_render_id", 0) + 1
        render_id = self._planner_render_id
        scene = self.breeding_plan_scene
        scene.clear()
        plan = getattr(self, "_breeding_plan", None)
        if not plan:
            scene.addText("No route found")
            self.breeding_plan_detail.setText("No route in this Library.")
            self._planner_node_items = {}
            return

        steps = plan["steps"]
        nodes, node_steps = {}, {}
        for step in steps:
            for parent in (step["male"], step["female"]):
                nodes[parent["node_id"]] = parent
                node_steps.setdefault(parent["node_id"], step)
            child = step["offspring"]
            nodes[child["node_id"]] = child
            node_steps[child["node_id"]] = step

        generations = {}
        for node in nodes.values():
            generations.setdefault(node["generation"], []).append(node)
        positions = {}
        card_width, card_height, column_gap, row_gap = 372, 214, 150, 42
        for generation, group in generations.items():
            group.sort(key=lambda node: node["node_id"])
            for index, node in enumerate(group):
                positions[node["node_id"]] = (generation * (card_width + column_gap), index * (card_height + row_gap))

        restore = self._planner_restore_state or {}
        for node_id, point in restore.get("positions", {}).items():
            if node_id in positions and isinstance(point, (list, tuple)) and len(point) == 2:
                positions[node_id] = (float(point[0]), float(point[1]))

        self._planner_node_items = {}
        self._planner_portrait_workers = []
        for node_id, node in nodes.items():
            x, y = positions[node_id]
            generated = node["generation"] > 0
            card = PlannerNodeItem(card_width, card_height, node_steps.get(node_id))
            card.setPos(x, y)
            card.setBrush(QBrush(QColor("#1C2938" if generated else "#19212B")))
            card.setPen(QPen(QColor("#465363"), 1))
            card.setData(1, generated)
            scene.addItem(card)
            self._planner_node_items[node_id] = card

            creature_data = node.get("creature") or {}
            species_name = node.get("species") or creature_data.get("species") or self._breeding_current_species or "Creature"
            sex = node.get("sex", "unknown")
            sex_label = sex.upper() if sex in ("male", "female") else "—"
            individual_name = node.get("name") or creature_data.get("name") or "Unnamed"
            planner_stats = ("Health", "Stamina", "Oxygen", "Food", "Weight", "Melee Damage")
            stat_points = {key: value for key, value in (creature_data.get("stat_points") or {}).items() if key in planner_stats}
            stat_preview = {key: value for key, value in (node.get("stat_preview") or {}).items() if key in planner_stats}
            if generated and stat_preview:
                stat_lines = [f"{stat}: {values['high']} / {values['low']} ({values['high_chance']:.0%})"
                              for stat, values in stat_preview.items()]
            elif stat_points:
                stat_lines = [f"{stat}: {value}" for stat, value in stat_points.items()]
            else:
                raw_stats = creature_data.get("stats") or {}
                stat_lines = [f"{stat}: {value:g}" if isinstance(value, (int, float)) else f"{stat}: {value}"
                              for stat, value in raw_stats.items()
                              if stat in ("Health", "Stamina", "Oxygen", "Food", "Weight", "Melee Damage")][:6]
            if not stat_lines:
                stat_lines = ["No breedable stat data available"]
            panel = QWidget()
            panel.setFixedSize(214, 154)
            panel.setStyleSheet("background:#111923;border:1px solid #344355;border-radius:5px;")
            panel_layout = QVBoxLayout(panel)
            panel_layout.setContentsMargins(7, 5, 7, 5)
            panel_layout.setSpacing(2)
            identity_label = QLabel(f"{individual_name} · {sex_label}")
            identity_label.setStyleSheet("color:#F3F5F8;font-size:10pt;font-weight:700;border:0;")
            identity_label.setWordWrap(True)
            panel_layout.addWidget(identity_label)
            species_label = QLabel(species_name)
            species_label.setStyleSheet("color:#AFC0D4;font-size:8pt;border:0;")
            species_label.setWordWrap(True)
            panel_layout.addWidget(species_label)
            stats_label = QLabel("\n".join(stat_lines))
            stats_label.setStyleSheet("color:#E0E6EF;font-size:8pt;border:0;")
            stats_label.setWordWrap(False)
            stats_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            stats_label.setToolTip("\n".join(stat_lines))
            panel_layout.addWidget(stats_label, 1)
            panel_proxy = QGraphicsProxyWidget(card)
            panel_proxy.setWidget(panel)
            panel_proxy.setPos(146, 8)
            panel_proxy.setZValue(20)

            portrait_item = QGraphicsPixmapItem(QPixmap(), card)
            portrait_item.setAcceptedMouseButtons(Qt.NoButton)
            portrait_item.setPos(12, 38)
            portrait_item.setZValue(2)
            creature_data = node.get("creature") or {}
            colors = creature_data.get("colors") or {}
            display_colors = {}
            for region in getattr(self, "_breeding_active_regions", range(6)):
                color = colors.get(str(region), colors.get(region)) or {}
                color_id = color.get("ark_color_id")
                if color_id is not None and not color.get("rgba"):
                    color = self._breeding_color_options.get(region, {}).get(int(color_id), color)
                if color:
                    display_colors[region] = color
            portrait_worker = PortraitWorker(
                node_id, getattr(self, "_breeding_species_tag", ""),
                getattr(self, "_breeding_current_species", ""),
                getattr(self, "_breeding_species_path", ""), display_colors, self
            )
            self._planner_portrait_workers.append(portrait_worker)
            portrait_worker.completed.connect(
                lambda _node, image_bytes, _message, item=portrait_item, token=render_id:
                    self.apply_planner_portrait(item, image_bytes, token)
            )
            portrait_worker.finished.connect(
                lambda worker=portrait_worker: self._planner_portrait_workers.remove(worker)
                if worker in self._planner_portrait_workers else None
            )
            portrait_worker.start()

            chip_x, chip_y = 12, 174
            for region in getattr(self, "_breeding_active_regions", range(6)):
                color = display_colors.get(region, {})
                swatch = QGraphicsRectItem(0, 0, 43, 16, card)
                swatch.setPos(chip_x, chip_y)
                swatch.setBrush(QBrush(QColor(color.get("hex", "#303844"))))
                swatch.setPen(QPen(QColor("#647184"), 1))
                swatch.setZValue(2)
                swatch.setAcceptedMouseButtons(Qt.NoButton)
                swatch_label = QGraphicsTextItem(f"R{region} · {color.get('ark_color_id', '—')}", card)
                swatch_label.setDefaultTextColor(QColor("#AEB8C8"))
                swatch_label.setFont(QFont("Segoe UI", 7))
                swatch_label.setPos(chip_x, chip_y + 17)
                swatch_label.setAcceptedMouseButtons(Qt.NoButton)
                swatch_label.setZValue(2)
                chip_x += 58

        for step in steps:
            probability = float(step.get("conditional_probability", 0.0))
            child_item = self._planner_node_items[step["offspring"]["node_id"]]
            for parent in (step["male"], step["female"]):
                parent_item = self._planner_node_items[parent["node_id"]]
                PlannerEdgeItem(parent_item, child_item, probability)
                # The edge is added to the scene after construction so it sits behind cards.
                edge = parent_item.edges[-1]
                scene.addItem(edge)

        highlighted = set(restore.get("highlighted", []))
        for node_id in highlighted:
            item = self._planner_node_items.get(node_id)
            if item:
                item.highlighted = True
                item.setPen(QPen(QColor("#42D878"), 4))
        scene.setSceneRect(-10000000, -10000000, 20000000, 20000000)
        self.breeding_plan_view.fit_scene()
        self._planner_restore_state = None
        first_item = next((self._planner_node_items[node_id] for node_id, node in nodes.items()
                           if node.get("generation") == 1), None)
        if first_item is not None:
            first_item.setSelected(True)
            step = first_item.data(0)
            if step:
                self._populate_breeding_stats(step["male"], step["female"])
            self.show_breeding_plan_step()
        else:
            self.breeding_stats_table.setRowCount(0)
        self.breeding_plan_detail.setText(
            f"{plan['generations']} generation(s) · {plan['probability']:.1%} chance of the target colors"
        )

    def _read_saved_planners(self):
        try:
            data = json.loads(self._planner_store_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError, TypeError):
            return {}

    def _write_saved_planners(self):
        self._planner_store_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._planner_store_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self._saved_planners, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(self._planner_store_path)

    def _refresh_saved_planner_combo(self, selected=None):
        if not hasattr(self, "saved_planners_layout"):
            return
        if selected:
            self._selected_saved_planner_name = selected
        while self.saved_planners_layout.count():
            item = self.saved_planners_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._saved_planner_thumb_labels = {}
        if not self._saved_planners:
            empty = QLabel("No saved planners yet")
            empty.setObjectName("Muted")
            self.saved_planners_layout.addWidget(empty)
            self.saved_planners_layout.addStretch(1)
            return
        for name, snapshot in sorted(self._saved_planners.items(), key=lambda pair: pair[0].casefold()):
            card = QFrame()
            card.setObjectName("LibraryHero")
            card.setFixedWidth(240)
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(7, 6, 7, 6)
            card_layout.setSpacing(4)
            thumb = QLabel("Loading target…")
            thumb.setAlignment(Qt.AlignCenter)
            thumb.setFixedSize(222, 93)
            thumb.setStyleSheet(self.themed_style(
                "background:#10151D;border:1px solid #303B49;border-radius:5px;color:#8995A6;"
            ))
            card_layout.addWidget(thumb, 0, Qt.AlignHCenter)
            title = QLabel(name)
            title.setToolTip(name)
            title.setWordWrap(False)
            title.setTextInteractionFlags(Qt.TextSelectableByMouse)
            title.setStyleSheet("font-weight:600;color:#E7EAF0;")
            card_layout.addWidget(title)
            open_button = QPushButton("Open planner")
            open_button.setFixedHeight(26)
            open_button.clicked.connect(lambda checked=False, planner_name=name: self.load_breeding_planner(planner_name))
            card_layout.addWidget(open_button)
            card.setStyleSheet(self.themed_style(
                "QFrame#LibraryHero { background:#171E28;border:1px solid #303B49;border-radius:7px; }"
            ))
            self.saved_planners_layout.addWidget(card)
            self._saved_planner_thumb_labels[name] = thumb
            species = snapshot.get("species", "")
            creatures = self._breeding_species.get(species, [])
            if creatures:
                base = creatures[0]
                colors = dict(base.get("colors") or {})
                options = {}
                for creature in creatures:
                    for region, color in (creature.get("colors") or {}).items():
                        if isinstance(color, dict) and color.get("ark_color_id") is not None:
                            options.setdefault(int(color["ark_color_id"]), color)
                for region, color_id in snapshot.get("targets", {}).items():
                    color = options.get(int(color_id))
                    if color:
                        colors[str(region)] = color
                worker = PortraitWorker(-len(self._saved_planner_thumb_workers)-1,
                    base.get("species_tag", ""), species, base.get("species_path", ""), colors, self)
                worker.completed.connect(
                    lambda _cid, image_bytes, message, planner_name=name:
                        self._apply_saved_planner_thumbnail(planner_name, image_bytes, message)
                )
                self._saved_planner_thumb_workers.append(worker)
                worker.finished.connect(lambda w=worker: self._saved_planner_thumb_workers.remove(w)
                                        if w in self._saved_planner_thumb_workers else None)
                worker.start()
        self.saved_planners_layout.addStretch(1)

    def _apply_saved_planner_thumbnail(self, name, image_bytes, message):
        label = self._saved_planner_thumb_labels.get(name)
        if label is None:
            return
        pixmap = QPixmap()
        if image_bytes and pixmap.loadFromData(image_bytes, "PNG"):
            label.setPixmap(pixmap.scaled(label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            label.setText("")
        else:
            label.setText(message or "Target artwork unavailable")

    def _current_planner_snapshot(self):
        if not getattr(self, "_breeding_plan", None):
            QMessageBox.information(self, "Save planner", "Choose target colors and generate a breeding plan first.")
            return None
        positions = {node_id: [round(item.pos().x(), 2), round(item.pos().y(), 2)]
                     for node_id, item in self._planner_node_items.items()}
        highlighted = [node_id for node_id, item in self._planner_node_items.items() if item.highlighted]
        view_center = self.breeding_plan_view.mapToScene(self.breeding_plan_view.viewport().rect().center())
        return {"species": self._breeding_current_species,
                "targets": {str(k): int(v) for k, v in self._breeding_targets.items()},
                "positions": positions, "highlighted": highlighted,
                "view": {"zoom": self.breeding_plan_view._zoom,
                         "center": [round(view_center.x(), 2), round(view_center.y(), 2)]}}

    def save_breeding_planner(self):
        snapshot = self._current_planner_snapshot()
        if snapshot is None:
            return
        name, ok = QInputDialog.getText(self, "Save planner", "Planner name:")
        name = name.strip()
        if not ok or not name:
            return
        existing = next((key for key in self._saved_planners if key.casefold() == name.casefold()), None)
        if existing and QMessageBox.question(self, "Overwrite planner", f"Replace '{existing}'?") != QMessageBox.Yes:
            return
        if existing and existing != name:
            del self._saved_planners[existing]
        self._saved_planners[name] = snapshot
        self._write_saved_planners()
        self._refresh_saved_planner_combo(name)

    def load_breeding_planner(self, name=None):
        name = name or self._selected_saved_planner_name
        self._selected_saved_planner_name = name
        snapshot = self._saved_planners.get(name)
        if not snapshot:
            QMessageBox.information(self, "Load planner", "Select a saved planner first.")
            return
        species = snapshot.get("species", "")
        index = next((i for i in range(self.breeding_species_list.count())
                      if self.breeding_species_list.item(i).data(Qt.UserRole) == species), -1)
        if index < 0:
            QMessageBox.warning(self, "Load planner", "This species is no longer available in your Library.")
            return
        self._planner_restore_state = snapshot
        self.breeding_species_list.setCurrentRow(index)
        self._breeding_targets = {int(k): int(v) for k, v in snapshot.get("targets", {}).items()}
        for region in range(6):
            if region in self._breeding_active_regions:
                self._update_breeding_region_button(region)
        self._request_breeding_portrait()
        self.calculate_color_breeding()
        view = snapshot.get("view", {})
        try:
            zoom = float(view.get("zoom", 1.0))
            center = view.get("center", [])
            if 0.005 <= zoom <= 100.0 and len(center) == 2:
                self.breeding_plan_view.resetTransform()
                self.breeding_plan_view.scale(zoom, zoom)
                self.breeding_plan_view._zoom = zoom
                self.breeding_plan_view.centerOn(float(center[0]), float(center[1]))
        except (TypeError, ValueError):
            pass
        self._refresh_saved_planner_combo(name)

    def rename_breeding_planner(self):
        old_name = self._selected_saved_planner_name
        if old_name not in self._saved_planners:
            QMessageBox.information(self, "Rename planner", "Select a saved planner first.")
            return
        new_name, ok = QInputDialog.getText(self, "Rename planner", "New name:", text=old_name)
        new_name = new_name.strip()
        if not ok or not new_name or new_name == old_name:
            return
        collision = next((key for key in self._saved_planners if key.casefold() == new_name.casefold() and key != old_name), None)
        if collision:
            QMessageBox.warning(self, "Rename planner", "A planner with that name already exists.")
            return
        self._saved_planners[new_name] = self._saved_planners.pop(old_name)
        self._write_saved_planners()
        self._refresh_saved_planner_combo(new_name)

    def show_breeding_plan_step(self):
        selected = self.breeding_plan_scene.selectedItems()
        if not selected:
            return
        step = selected[0].data(0)
        if not step:
            return
        male, female, child = step["male"], step["female"], step["offspring"]
        if male.get("sex") == "unknown" or female.get("sex") == "unknown":
            pairing = f"{male['name']} + {female['name']}"
        else:
            pairing = f"{male['name']} ♂ + {female['name']} ♀"
        self.breeding_plan_detail.setText(
            f"{pairing} → {child['name']} · {step['conditional_probability']:.0%} hatch chance"
        )
        self._populate_breeding_stats(male, female)

    def _populate_breeding_stats(self, male, female):
        preview = stat_inheritance_preview(male, female)
        breedable_stats = {"Health", "Stamina", "Oxygen", "Food", "Weight", "Melee Damage", "Movement Speed"}
        preview = [row for row in preview if row[0] in breedable_stats]
        if not preview:
            male_stats = male.get("stat_points") or {}
            female_stats = female.get("stat_points") or {}
            breedable_stats = {"Health", "Stamina", "Oxygen", "Food", "Weight", "Melee Damage", "Movement Speed"}
            keys = [key for key in dict.fromkeys([*male_stats.keys(), *female_stats.keys()])
                    if key in breedable_stats]
            def find_value(values, key):
                return next((value for name, value in values.items()
                             if str(name).casefold() == str(key).casefold()), None)
            preview = [(key, find_value(male_stats, key), find_value(female_stats, key), None, None)
                       for key in keys]
        if not preview:
            preview = [("Stat points unavailable", "—", "—", None, None)]
        self.breeding_stats_table.setRowCount(len(preview))
        for row_index, (name, male_value, female_value, _higher, _chance) in enumerate(preview):
            def display_points(value):
                if value is None:
                    return "—"
                try:
                    number = float(value)
                    return str(int(number)) if float(value).is_integer() else str(round(number))
                except (TypeError, ValueError):
                    return str(value)
            for col, value in enumerate((name, display_points(male_value), display_points(female_value))):
                self.breeding_stats_table.setItem(row_index, col, QTableWidgetItem(value))
            self.breeding_stats_table.setRowHeight(row_index, 20)

    @staticmethod
    def display_sex(species, sex):
        normalized_species = (species or "").replace(" ", "").lower()
        normalized_sex = (sex or "").strip().lower()
        if "maelizard" in normalized_species or "maeguana" in normalized_species:
            return "—"
        if normalized_sex in ("male", "female"):
            return normalized_sex.title()
        return "—"

    @staticmethod
    def set_color_swatches(swatch_labels, region_labels, colors, active_regions=None):
        colors = colors or {}
        for index, label in enumerate(swatch_labels):
            visible = active_regions is None or index in active_regions
            label.setVisible(visible)
            region_labels[index].setVisible(visible)
            if not visible:
                continue
            color = colors.get(str(index), colors.get(index, {})) or {}
            color_id = color.get("ark_color_id")
            region_labels[index].setText(f"Region {index}\nID {color_id if color_id is not None else '—'}")
            hex_color = color.get("hex")
            if hex_color:
                label.setText("")
                label.setStyleSheet(
                    f"background:{hex_color};border:1px solid #657080;border-radius:6px;"
                )
                exact = color.get("ark_color_exact", False)
                match_info = "Exact ARK color ID" if exact else "Closest ARK color ID (approximate)"
                label.setToolTip(f"Region {index} · ID {color_id if color_id is not None else '—'} · {match_info}")
            else:
                label.setText("")
                label.setStyleSheet("background:#252B35;border:1px solid #465061;border-radius:6px;")
                label.setToolTip(f"Region {index} · ID —")

    @staticmethod
    def format_color_summary(colors):
        return "  ·  ".join(
            f"Region {i} · ID {colors.get(str(i), colors.get(i, {})).get('ark_color_id', '—')}"
            for i in range(6)
        )

    def populate_points_table(self, table, payload, stats):
        stat_points = payload.get("stat_points", {})
        domestic_points = payload.get("domestic_points", {})
        point_ranges = payload.get("stat_point_ranges", {})
        table.setRowCount(0)
        for key, value in stats.items():
            if key in ("Torpidity", "Water", "Temperature", "Fortitude", "Crafting Skill"):
                continue
            row_index = table.rowCount()
            table.insertRow(row_index)
            display_value = f"{(value + 1.0) * 100:.1f}%" if key in ("Melee Damage", "Movement Speed") else f"{value:g}"
            if key in point_ranges:
                wr, dr = point_ranges[key]["wild"], point_ranges[key]["domestic"]
                cells = [key, display_value, f"{wr[0]}–{wr[1]}", f"{dr[0]}–{dr[1]}"]
            else:
                cells = [key, display_value, str(stat_points[key]) if key in stat_points else "—",
                         str(domestic_points[key]) if key in domestic_points else "—"]
            for column, cell in enumerate(cells):
                item = QTableWidgetItem(cell)
                if column in (1, 2, 3):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                table.setItem(row_index, column, item)

    @staticmethod
    def format_local_number(value):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return "—"
        if abs(number - round(number)) < 1e-9:
            return f"{int(round(number)):,}".replace(",", " ")
        return f"{number:,.1f}".replace(",", " ").replace(".", ",")

    @staticmethod
    def _point_display(value):
        if value is None:
            return "—"
        if isinstance(value, (list, tuple)) and len(value) >= 2:
            return f"{value[0]}–{value[1]}"
        return str(value)

    def populate_library_stats(self, payload, stats):
        stat_points = payload.get("stat_points", {}) or {}
        mutation_points = payload.get("stat_mutations", {}) or {}
        ranges = payload.get("stat_point_ranges", {}) or {}
        rows = [
            ("Health", "Health"), ("Stamina", "Stamina"), ("Oxygen", "Oxygen"),
            ("Food", "Food"), ("Weight", "Weight"),
            ("Melee Damage", "Melee Damage"), ("Movement Speed", "Movement Speed"),
        ]
        wild_estimates = {}
        for key, value in stat_points.items():
            try:
                mutation = float(mutation_points.get(key, 0) or 0)
                wild_estimates[key] = max(0.0, float(value) - mutation)
            except (TypeError, ValueError):
                pass
        for key, point_range in ranges.items():
            if key not in wild_estimates:
                wild_range = point_range.get("wild", [0, 0])
                try:
                    wild_estimates[key] = max(0.0, (float(wild_range[0]) + float(wild_range[1])) / 2.0)
                except (TypeError, ValueError, IndexError):
                    pass
        total_wild = sum(wild_estimates.values())
        self.library_points_table.setRowCount(len(rows))
        for row_index, (key, label) in enumerate(rows):
            point_range = ranges.get(key, {}) or {}
            if key in stat_points:
                wild_value = max(0, int(stat_points[key]) - int(mutation_points.get(key, 0) or 0))
            else:
                wild_value = point_range.get("wild")
            mutation_value = mutation_points.get(key)
            wild_estimate = wild_estimates.get(key, 0.0)
            share = wild_estimate / total_wild if total_wild > 0 else 0.0

            stat_cell = QWidget()
            stat_layout = QVBoxLayout(stat_cell)
            stat_layout.setContentsMargins(1, 1, 4, 1)
            stat_layout.setSpacing(1)
            stat_name = QLabel(label)
            stat_name.setStyleSheet("color:#D8DEE8;background:transparent;")
            stat_layout.addWidget(stat_name)
            bar = QProgressBar()
            bar.setObjectName("WildShare")
            bar.setTextVisible(False)
            bar.setRange(0, 1000)
            bar.setFixedHeight(4)
            bar.setVisible(wild_estimate > 0 and total_wild > 0)
            stat_layout.addWidget(bar)
            self.library_points_table.setCellWidget(row_index, 0, stat_cell)

            wild_item = QTableWidgetItem(self._point_display(wild_value))
            mutation_item = QTableWidgetItem(self._point_display(mutation_value))
            raw_value = stats.get(key)
            if raw_value is None:
                value_text = "—"
            elif key in ("Melee Damage", "Movement Speed"):
                value_text = self.format_local_number((float(raw_value) + 1.0) * 100) + "%"
            else:
                value_text = self.format_local_number(raw_value)
            value_item = QTableWidgetItem(value_text)
            numeric_font = QFont("Consolas", 9)
            for item in (wild_item, mutation_item, value_item):
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                item.setFont(numeric_font)
            mutation_item.setToolTip("Mutation levels assigned to this stat, when recognized by ARK Smart Breeding.")
            self.library_points_table.setItem(row_index, 1, wild_item)
            self.library_points_table.setItem(row_index, 2, mutation_item)
            self.library_points_table.setItem(row_index, 3, value_item)
            self.library_points_table.setRowHeight(row_index, 31)

            if not bar.isHidden():
                target = min(950, max(0, round(share * 1000)))
                animation = QPropertyAnimation(bar, b"value", bar)
                animation.setDuration(250)
                animation.setStartValue(0)
                animation.setEndValue(target)
                animation.setEasingCurve(QEasingCurve.OutCubic)
                self._library_bar_animations.append(animation)
                animation.start()

    def populate_library_color_swatches(self, colors, active_regions=None):
        self.set_color_swatches(
            self.library_color_labels,
            self.library_color_region_labels,
            colors,
            active_regions,
        )

    def _create_collection_card(self, row, kind):
        row = dict(row)
        item = QListWidgetItem()
        item.setData(Qt.UserRole, row['id'])
        card = QFrame()
        card.setObjectName('LibraryHero')
        card.setStyleSheet(self.themed_style('QFrame#LibraryHero { background:#171E28;border:1px solid #303B49;border-radius:7px; } QLabel { background:transparent;border:0; }'))
        layout = QHBoxLayout(card)
        layout.setContentsMargins(7, 6, 8, 6)
        layout.setSpacing(9)
        portrait = QLabel(' ')
        portrait.setAlignment(Qt.AlignCenter)
        portrait.setFixedSize(56, 56)
        portrait.setStyleSheet(self.themed_style('background:#10151D;border:1px solid #303B49;border-radius:6px;color:#8995A6;'))
        layout.addWidget(portrait)
        details = QVBoxLayout()
        details.setContentsMargins(0, 0, 0, 0)
        details.setSpacing(2)
        species = QLabel(str(row.get('species') or 'Unknown species'))
        species.setStyleSheet('color:#9EACC0;font-size:8pt;font-weight:600;')
        name = QLabel(self.display_creature_name(row))
        name.setStyleSheet('color:#F3F5F8;font-size:10pt;font-weight:600;')
        meta = QLabel('Lv {}  ·  {}'.format(row.get('level') or '—', self.display_sex(row.get('species', ''), row.get('sex', ''))))
        meta.setStyleSheet('color:#8995A6;font-size:8pt;')
        details.addWidget(species)
        details.addWidget(name)
        details.addWidget(meta)
        layout.addLayout(details, 1)
        item.setSizeHint(card.sizeHint())
        self._collection_thumb_labels[(kind, row['id'])] = portrait
        self._start_collection_thumbnail(kind, row, portrait)
        return item, card

    def _start_collection_thumbnail(self, kind, row, label):
        self._collection_thumb_pending.append((kind, row, label))
        if self._collection_thumb_active is None:
            QTimer.singleShot(0, self._run_next_collection_thumbnail)

    def _run_next_collection_thumbnail(self):
        if self._collection_thumb_active is not None:
            return
        while self._collection_thumb_pending:
            kind, row, label = self._collection_thumb_pending.pop(0)
            if self._collection_thumb_labels.get((kind, row["id"])) is not label:
                continue
            try:
                payload = json.loads(row.get("payload_json") or "{}")
                colors = payload.get("colors") or json.loads(row.get("colors_json") or "{}")
                if payload.get("raw_text") and not payload.get("colors"):
                    colors = parse_color_regions(payload["raw_text"])
                worker = PortraitWorker(
                    row["id"], payload.get("species_tag", ""), row.get("species", ""),
                    payload.get("species_path", ""), colors, self
                )
                self._collection_thumb_active = worker
                self._collection_thumb_workers.append(worker)
                worker.completed.connect(
                    lambda cid, data, message, k=kind, target=label:
                        self._apply_collection_thumbnail(k, cid, target, data)
                )
                worker.finished.connect(lambda w=worker: self._finish_collection_thumbnail(w))
                worker.start()
                return
            except (TypeError, ValueError, KeyError):
                continue

    def _finish_collection_thumbnail(self, worker):
        if worker in self._collection_thumb_workers:
            self._collection_thumb_workers.remove(worker)
        if self._collection_thumb_active is worker:
            self._collection_thumb_active = None
        QTimer.singleShot(0, self._run_next_collection_thumbnail)

    def _apply_collection_thumbnail(self, kind, creature_id, label, image_bytes):
        if self._collection_thumb_labels.get((kind, creature_id)) is not label or not image_bytes:
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(image_bytes, 'PNG'):
            try:
                label.setPixmap(pixmap.scaled(56, 56, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            except RuntimeError:
                pass
    def refresh_library(self):
        if not hasattr(self, "library_list"):
            return
        self._library_data_dirty = False
        rows = self.db.list(self.library_search.text() if hasattr(self, "library_search") else "")
        self.library_count.setText("{} creatures".format(len(rows)))
        previous_id = self._library_selected_id
        self.library_list.blockSignals(True)
        self.library_list.clear()
        for key in [key for key in self._collection_thumb_labels if key[0] == "library"]:
            self._collection_thumb_labels.pop(key, None)
        selected_row = -1
        for index, row in enumerate(rows):
            item, card = self._create_collection_card(row, "library")
            self.library_list.addItem(item)
            self.library_list.setItemWidget(item, card)
            if row["id"] == previous_id:
                selected_row = index
        if rows and selected_row < 0:
            selected_row = 0
        if selected_row >= 0:
            self.library_list.setCurrentRow(selected_row)
        self.library_list.blockSignals(False)
        if selected_row >= 0:
            self.show_library_selection(self.library_list.currentItem(), None)
        else:
            self._library_selected_id = None
            self.library_portrait.clear()
            self.library_portrait.setText("Your library is empty")
            self.library_title.setText("No creatures imported")
            self.library_subtitle.setText("—")
            self.library_identity_chip.setText("ID —")
            self.library_meta.setText("")
            self.library_points_table.setRowCount(0)
            self.populate_library_color_swatches({})
            self.library_open_button.setEnabled(False)
            self.library_delete_button.setEnabled(False)

    def delete_creature(self, creature_id):
        row = self.db.get(creature_id)
        if not row:
            return
        label = f"{row.get('species') or 'Creature'} · {self.display_creature_name(row)}"
        answer = QMessageBox.question(
            self, "Remove creature", f"Remove '{label}' from your local Library?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if answer != QMessageBox.Yes:
            return
        if not self.db.delete(creature_id):
            return
        self._library_payload_cache.pop(creature_id, None)
        self._breeding_data_loaded = False
        self._library_data_dirty = True
        self.refresh()
        self.refresh_library()
        if self.main_tabs.currentWidget() is self.color_breeding_page:
            self.refresh_color_breeding()
        self.status.setText("Creature removed from your local Library.")

    def show_library_selection(self, current, previous=None):
        if current is None:
            return
        creature_id = current.data(Qt.UserRole)
        data = self.db.get(creature_id)
        if not data:
            return
        self._library_selected_id = creature_id
        self.library_title.setText(f"{data['species']}  ·  {self.display_creature_name(data)}")
        self.library_title.setToolTip(self.library_title.text())
        self.library_subtitle.setText(f"Lv {data['level'] or '?'}  ·  {self.display_sex(data['species'], data['sex'])}")
        self.library_identity_chip.setText(f"ID {data['identity']}")
        self.library_meta.setText(f"Imported: {data['imported_at'][:10]}")
        self.library_open_button.setEnabled(True)
        self.library_delete_button.setEnabled(True)
        payload = self._library_payload_cache.get(creature_id)
        if payload is None:
            payload = json.loads(data["payload_json"])
            if "stat_mutations" not in payload and payload.get("raw_text"):
                try:
                    payload = parse_export(payload["raw_text"], data.get("source_file") or "").to_dict()
                except Exception:
                    payload["stat_mutations"] = {}
            self._library_payload_cache[creature_id] = payload
        colors = payload.get("colors") or json.loads(data["colors_json"])
        if payload.get("raw_text") and not payload.get("colors"):
            colors = parse_color_regions(payload["raw_text"])
        stats = payload.get("stats") or json.loads(data["stats_json"])
        for animation in self._library_bar_animations:
            animation.stop()
        self._library_bar_animations.clear()
        self.populate_library_stats(payload, stats)
        active_regions = get_active_color_regions(
            payload.get("species_path", ""), payload.get("species_tag", ""), data.get("species", "")
        )
        self.populate_library_color_swatches(colors, active_regions)
        self._library_portrait_request_id = creature_id
        self.library_portrait.setPixmap(QPixmap())
        self.library_portrait.setText("Loading creature artwork…")
        worker = PortraitWorker(creature_id, payload.get("species_tag", ""), data["species"],
                                payload.get("species_path", ""), colors, self)
        self._portrait_workers.append(worker)
        worker.completed.connect(self.apply_library_portrait_result)
        worker.finished.connect(lambda w=worker: self._cleanup_portrait_worker(w))
        worker.start()

    def apply_library_portrait_result(self, creature_id, image_bytes, message):
        if creature_id != self._library_portrait_request_id:
            return
        if image_bytes:
            pixmap = QPixmap()
            if pixmap.loadFromData(image_bytes, "PNG"):
                self.library_portrait.setPixmap(pixmap)
                self.library_portrait.setText("")
                return
        self.library_portrait.setPixmap(QPixmap())
        self.library_portrait.setText(message or "Creature artwork unavailable")

    def apply_portrait_result(self, creature_id, image_bytes, message):
        if creature_id != self._portrait_request_id:
            return
        if image_bytes:
            pixmap = QPixmap()
            if pixmap.loadFromData(image_bytes, "PNG"):
                self.portrait.setPixmap(pixmap)
                self.portrait.setText("")
                return
        self.portrait.setPixmap(QPixmap())
        self.portrait.setText(message or "Species portrait unavailable")

    def open_library_details(self):
        if self._library_selected_id is None:
            return
        self.show_creature(self.db.get(self._library_selected_id))
        self.main_tabs.setCurrentWidget(self.main_tabs.widget(0))

    def button(self, text, callback):
        button = QPushButton(text)
        button.clicked.connect(callback)
        return button

    def closeEvent(self, event):
        if self.watcher is not None:
            self.watcher.stop()
        super().closeEvent(event)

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
            if changed:
                self._library_payload_cache.pop(cid, None)
            self.refresh(select_id=cid)
            if changed:
                self.refresh_color_breeding()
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
                self._library_payload_cache.pop(cid, None)
                self.refresh(select_id=cid)
                self.refresh_color_breeding()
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
        fields = ["species", "name", "display_name", "level", "sex", "imprint", "mutations_male", "mutations_female", "identity", "stats_json", "colors_json", "ancestry_json", "source_file", "imported_at"]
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
        dialog.resize(620, 250)
        form = QFormLayout(dialog)
        theme = QComboBox()
        theme.addItems(["Midnight Blue", "Obsidian", "Emerald", "Amethyst", "Crimson", "Arctic"])
        theme.setCurrentText(self.settings.get("theme", "Midnight Blue"))
        form.addRow("Color theme", theme)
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
            self.settings.update({"watch_folder": path_edit.text().strip(), "auto_import": auto.isChecked(), "theme": theme.currentText()})
            self.apply_color_theme(theme.currentText())
            self.save_settings()
            if self.watcher:
                self.watcher.stop()
                self.watcher.set_folder(self.settings["watch_folder"])
                if auto.isChecked() and self.settings["watch_folder"]:
                    self.watcher.start()
            self.status.setText("Auto-import active" if auto.isChecked() else "Auto-import disabled")

    def refresh(self, select_id=None):
        rows = self.db.list(self.search.text() if hasattr(self, "search") else "", limit=15)
        self.count_label.setText("{} latest exports".format(len(rows)))
        self.table.blockSignals(True)
        self.table.clear()
        for key in [key for key in self._collection_thumb_labels if key[0] == "recent"]:
            self._collection_thumb_labels.pop(key, None)
        selected_row = -1
        for index, row in enumerate(rows):
            item, card = self._create_collection_card(row, "recent")
            self.table.addItem(item)
            self.table.setItemWidget(item, card)
            if select_id and row["id"] == select_id:
                selected_row = index
        if rows and selected_row < 0:
            selected_row = 0
        if selected_row >= 0:
            self.table.setCurrentRow(selected_row)
        self.table.blockSignals(False)
        if selected_row >= 0:
            self.show_selected()
        else:
            self._recent_selected_id = None
            self.recent_delete_button.setEnabled(False)
            self.clear_detail()
        if self.main_tabs.currentWidget() is self.library_page:
            self.refresh_library()
        else:
            self._library_data_dirty = True

    def clear_detail(self):
        self._recent_selected_id = None
        if hasattr(self, "recent_delete_button"):
            self.recent_delete_button.setEnabled(False)
        self.detail_title.setText("Select a creature")
        self.detail_sub.setText("Imported creatures remain in your local library between sessions.")
        self.creature_meta.setText("Imprint: —    •    Mutations: —")
        self.portrait.setPixmap(QPixmap())
        self.portrait.setText("Species portrait not installed")
        self.points_table.setRowCount(0)
        self.allocation_summary.setText("Stat point allocation will appear here.")
        self.color_labels and self.set_color_swatches(self.color_labels, self.color_region_labels, {})

    def show_selected(self):
        item = self.table.currentItem()
        if item is None:
            return
        creature_id = item.data(Qt.UserRole)
        self._recent_selected_id = creature_id
        self.recent_delete_button.setEnabled(True)
        self.show_creature(self.db.get(creature_id))

    def show_creature(self, data):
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
        self.detail_title.setText(f'{data["species"]}  ·  {self.display_creature_name(data)}')
        self.detail_sub.setText(f'Level {data["level"] or "?"}  ·  {self.display_sex(data["species"], data["sex"])}  ·  ID {data["identity"]}')
        self.creature_meta.setText(f"Imprint: {((data['imprint'] or 0) * 100):.0f}%    •    Mutations: {data['mutations_male'] + data['mutations_female']}")
        colors = payload.get("colors", json.loads(data["colors_json"]))
        stats = payload.get("stats", json.loads(data["stats_json"]))
        self._portrait_request_id = data["id"]
        self.portrait.setPixmap(QPixmap())
        self.portrait.setText("Loading species portrait…")
        worker = PortraitWorker(data["id"], payload.get("species_tag", ""), data["species"],
                                payload.get("species_path", ""), colors, self)
        self._portrait_workers.append(worker)
        worker.completed.connect(self.apply_portrait_result)
        worker.finished.connect(lambda w=worker: self._cleanup_portrait_worker(w))
        worker.start()
        active_regions = get_active_color_regions(
            payload.get("species_path", ""), payload.get("species_tag", ""), data.get("species", "")
        )
        self.set_color_swatches(self.color_labels, self.color_region_labels, colors, active_regions)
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
