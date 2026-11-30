from pathlib import Path


APP = Path(__file__).resolve().parents[1] / "src" / "better_breeding" / "app.py"


def test_recent_exports_are_limited_to_fifteen():
    source = APP.read_text(encoding="utf-8")
    assert 'self.db.list(self.search.text() if hasattr(self, "search") else "")[:15]' in source
    assert 'lv.addWidget(QLabel("LAST 15 EXPORTS"))' in source


def test_stats_and_ancestry_are_not_separate_tabs():
    source = APP.read_text(encoding="utf-8")
    assert 'self.tabs.addTab(self.stats_text, "Stats")' not in source
    assert 'self.tabs.addTab(self.ancestry_text, "Ancestry")' not in source


def test_library_has_full_collection_search_and_steam_style_selection():
    source = APP.read_text(encoding="utf-8")
    assert 'self.main_tabs.addTab(page, "Library")' in source
    assert 'self.db.list(query)' in source
    assert 'self.library_list.currentItemChanged.connect(self.show_library_selection)' in source
    assert 'self.library_open_button.clicked.connect(self.open_library_details)' in source


def test_library_detail_card_uses_compact_stats_and_color_groups():
    source = APP.read_text(encoding="utf-8")
    assert 'self.library_points_table = QTableWidget(0, 4)' in source
    assert '["Statystyka", "Dzikie", "Mutacje", "Wartość"]' in source
    assert 'def populate_library_stats(self, payload, stats):' in source
    assert 'QProgressBar()' in source
    assert 'QFont("Consolas", 9)' in source
    assert 'QPropertyAnimation(bar, b"value", bar)' in source
    assert 'mutation_points = payload.get("stat_mutations", {}) or {}' in source
    assert 'float(value) - mutation' in source
    assert 'def populate_library_color_groups(self, colors, active_regions=None):' in source
    assert 'grouped[key]["regions"].append(index)' in source
    assert 'self.populate_library_color_groups(colors, active_regions)' in source
    assert "self.library_meta.setText" in source and "imported_at" in source and "Import:" in source
    assert 'QPushButton("Pełny eksport")' in source


def test_library_detail_card_is_responsive_and_keeps_dark_theme():
    source = APP.read_text(encoding="utf-8")
    assert 'class ResponsiveBody(QWidget):' in source
    assert 'class FitPixmapLabel(QLabel):' in source
    assert 'stacked = self.width() < 560' in source
    assert 'QBoxLayout.TopToBottom if stacked else QBoxLayout.LeftToRight' in source
    assert 'background:#171E28' in source
    assert 'QProgressBar#WildShare::chunk { background:#55A879;' in source


def test_recent_exports_hide_imprint_mutations_and_colors_columns():
    source = APP.read_text(encoding="utf-8")
    assert 'self.table = QTableWidget(0, 4)' in source
    assert '["Species", "Name", "Level", "Sex"]' in source
    assert 'f\'Imprint\'' not in source


def test_overview_keeps_species_aware_color_swatches_and_consistent_sex_display():
    source = APP.read_text(encoding="utf-8")
    assert 'self.set_color_swatches(self.color_labels, self.color_region_labels, colors, active_regions)' in source
    assert 'def set_color_swatches(swatch_labels, region_labels, colors, active_regions=None):' in source
    assert 'get_active_color_regions(' in source
    assert 'def display_sex(species, sex):' in source
    assert 'if "maelizard" in normalized_species:' in source
    assert 'return "—"' in source
    assert 'self.display_sex(row["species"], row["sex"])' in source
    assert 'self.display_sex(data["species"], data["sex"])' in source
