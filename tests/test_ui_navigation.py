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


def test_library_displays_stat_points_and_region_color_ids():
    source = APP.read_text(encoding="utf-8")
    assert 'self.library_points_table = QTableWidget(0, 4)' in source
    assert 'self.library_color_labels = []' in source
    assert 'def set_color_swatches(swatch_labels, region_labels, colors, active_regions=None):' in source
    assert 'get_active_color_regions(' in source
    assert 'self.set_color_swatches(self.library_color_labels, self.library_color_region_labels, colors, active_regions)' in source
    assert 'region_labels[index].setText(f"Region {index}\\nID' in source


def test_recent_exports_hide_imprint_mutations_and_colors_columns():
    source = APP.read_text(encoding="utf-8")
    assert 'self.table = QTableWidget(0, 4)' in source
    assert '["Species", "Name", "Level", "Sex"]' in source
    assert 'f\'Imprint\'' not in source


def test_both_views_use_color_swatches_and_consistent_sex_display():
    source = APP.read_text(encoding="utf-8")
    assert 'self.set_color_swatches(self.color_labels, self.color_region_labels, colors, active_regions)' in source
    assert 'self.set_color_swatches(self.library_color_labels, self.library_color_region_labels, colors, active_regions)' in source
    assert 'self.library_color_labels = []' in source
    assert 'def display_sex(species, sex):' in source
    assert 'if "maelizard" in normalized_species:' in source
    assert 'return "—"' in source
    assert 'self.display_sex(row["species"], row["sex"])' in source
    assert 'self.display_sex(data["species"], data["sex"])' in source
