from pathlib import Path


APP = Path(__file__).resolve().parents[1] / "src" / "better_breeding" / "app.py"


def test_recent_exports_are_limited_to_fifteen():
    source = APP.read_text(encoding="utf-8")
    assert 'self.db.list(self.search.text() if hasattr(self, "search") else "", limit=15)' in source
    assert 'lv.addWidget(QLabel("LAST 15 EXPORTS"))' in source


def test_stats_and_ancestry_are_not_separate_tabs():
    source = APP.read_text(encoding="utf-8")
    assert 'self.tabs.addTab(self.stats_text, "Stats")' not in source
    assert 'self.tabs.addTab(self.ancestry_text, "Ancestry")' not in source


def test_library_has_full_collection_search_and_steam_style_selection():
    source = APP.read_text(encoding="utf-8")
    assert 'self.main_tabs.addTab(page, "Library")' in source
    assert 'self.db.list(self.library_search.text() if hasattr(self, "library_search") else "")' in source
    assert 'self.library_list.currentItemChanged.connect(self.show_library_selection)' in source
    assert 'self.library_open_button.clicked.connect(self.open_library_details)' in source


def test_library_detail_card_uses_center_preview_and_overview_style_swatches():
    source = APP.read_text(encoding="utf-8")
    assert 'self.library_points_table = QTableWidget(0, 4)' in source
    assert '["Stat", "Wild", "Mutations", "Value"]' in source
    assert 'def populate_library_stats(self, payload, stats):' in source
    assert 'QProgressBar()' in source
    assert 'QFont("Consolas", 9)' in source
    assert 'QPropertyAnimation(bar, b"value", bar)' in source
    assert 'mutation_points = payload.get("stat_mutations", {}) or {}' in source
    assert 'float(value) - mutation' in source
    assert 'self.library_color_layout = QHBoxLayout()' in source
    assert 'self.library_color_labels.append(swatch)' in source
    assert 'self.library_color_region_labels.append(region_label)' in source
    assert 'def populate_library_color_swatches(self, colors, active_regions=None):' in source
    assert 'self.set_color_swatches(' in source
    assert 'self.populate_library_color_swatches(colors, active_regions)' in source
    assert source.index('body_layout.addWidget(visual_panel, 4)') < source.index('body_layout.addWidget(stats_panel, 7)')
    assert 'self.library_meta.setText' in source and 'Imported:' in source and 'imported_at' in source
    assert 'QPushButton("Full export")' in source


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
    assert 'self.table = QListWidget()' in source
    assert 'self.table.setItemWidget(item, card)' in source
    assert "f'Imprint'" not in source


def test_overview_keeps_species_aware_color_swatches_and_consistent_sex_display():
    source = APP.read_text(encoding="utf-8")
    assert 'self.set_color_swatches(self.color_labels, self.color_region_labels, colors, active_regions)' in source
    assert 'def set_color_swatches(swatch_labels, region_labels, colors, active_regions=None):' in source
    assert 'get_active_color_regions(' in source
    assert 'def display_sex(species, sex):' in source
    assert 'if "maelizard" in normalized_species or "maeguana" in normalized_species:' in source
    assert 'return "—"' in source
    assert 'self.display_sex(data["species"], data["sex"])' in source
    assert 'self.display_sex(data["species"], data["sex"])' in source


def test_application_library_ui_is_english_only():
    source = APP.read_text(encoding="utf-8")
    for polish in ("Wybierz dinozaura", "Pełny eksport", "Statystyka", "Dzikie", "Mutacje", "Życie", "Energia", "Tlen", "Jedzenie", "Waga", "Obrażenia", "Szybkość", "PODGLĄD", "KOLORY REGIONÓW", "Twoja biblioteka jest pusta", "Nie zaimportowano dinozaurów"):
        assert polish not in source


def test_color_breeding_tab_uses_library_species_and_pure_inheritance():
    source = APP.read_text(encoding="utf-8")
    assert 'self.main_tabs.addTab(page, "Color Breeding")' in source
    assert "self.database.list()" in source
    assert "class BreedingLibraryWorker(QThread)" in source
    assert 'self.breeding_species_list.currentItemChanged.connect(self.show_color_breeding_species)' in source
    assert 'get_active_color_regions(' in source
    assert 'grid.addWidget(tile, index // 5, index % 5)' in source
    assert 'plan_color_breeding(' in source
    assert 'allow_sexless=allow_sexless' in source
    assert 'self._breeding_pairs = []' in source
    assert 'if (len(creatures) < 2) if allow_sexless else (not males or not females):' in source
    assert 'self.main_tabs.addTab(page, "Library")' in source
    assert 'points_heading = QLabel' not in source


def test_import_refreshes_color_breeding_species_folders():
    source = APP.read_text(encoding="utf-8")
    assert source.count('self.refresh_color_breeding()') >= 2


def test_color_picker_uses_five_column_id_swatches():
    source = APP.read_text(encoding="utf-8")
    assert 'tile = ColorSwatchButton(color_id)' in source
    assert 'index // 5, index % 5' in source
    assert 'ColorPickerPopup(self, Qt.Popup | Qt.FramelessWindowHint)' in source
    assert 'QCursor.pos()' in source
    assert 'QScrollArea()' in source
    assert 'content_height = rows * 42' in source
    assert 'scroll_height = min(content_height, max_scroll_height)' in source
    assert 'tile.hovered.connect' in source
    assert 'def preview_breeding_color(self, region, color_id):' in source
    assert 'preview = getattr(self, "_breeding_preview", None)' in source


def test_breeding_colors_merge_payload_database_and_raw_export_sources():
    source = APP.read_text(encoding="utf-8")
    assert 'for source in (payload.get("colors"), row.get("colors_json")):' in source
    assert 'parse_color_regions(payload["raw_text"])' in source


def test_breeding_planner_is_visual_and_selectable():
    source = APP.read_text(encoding="utf-8")
    assert 'self.breeding_plan_scene.selectionChanged.connect(self.show_breeding_plan_step)' in source
    assert 'plan_color_breeding(' in source and 'allow_sexless=allow_sexless' in source
    assert 'self.setFlag(QGraphicsRectItem.ItemIsSelectable, True)' in source
    assert 'QGraphicsPixmapItem(QPixmap(), card)' in source


def test_color_breeding_planner_supports_drag_zoom_and_pedigree_arrows():
    source = APP.read_text(encoding="utf-8")
    assert 'class PedigreeGraphicsView(QGraphicsView)' in source
    assert 'QGraphicsView.ScrollHandDrag' in source
    assert 'def wheelEvent(self, event):' in source
    assert 'class PlannerEdgeItem(QGraphicsLineItem):' in source
    assert 'QGraphicsPolygonItem(QPolygonF(), self)' in source
    assert 'parent["node_id"]' in source
    assert 'PlannerEdgeItem(parent_item, child_item, probability)' in source


def test_color_breeding_stat_preview_contains_only_integer_points():
    source = APP.read_text(encoding="utf-8")
    assert 'QTableWidget(0, 3)' in source
    assert '["Stat", "Male points", "Female points"]' in source
    assert 'float(value).is_integer()' in source
    assert 'Higher value' not in source
    assert 'ASA WILD STAT INHERITANCE' not in source


def test_export_filenames_get_persistent_display_names():
    source = APP.read_text(encoding="utf-8")
    assert 'def display_creature_name(self, row):' in source
    assert 'self.db._is_export_filename(original)' in source
    database = (APP.parents[0] / "database.py").read_text(encoding="utf-8")
    assert 'ALTER TABLE creatures ADD COLUMN display_name TEXT' in database
    assert 'self._backfill_display_names(con)' in database
    assert '_EXPORT_NAME_RE' in database
    assert 'display_name=COALESCE(creatures.display_name,excluded.display_name)' in database


def test_quick_color_is_a_visual_gallery_ranked_by_solid_region_colors():
    source = APP.read_text(encoding="utf-8")
    assert 'self.main_tabs.addTab(page, "Quick Color")' in source
    assert 'self.quick_color_grid = QGridLayout(self.quick_color_grid_host)' in source
    assert 'rank_quick_color_variants(' in source
    assert 'possible new offspring variants' in source
    assert 'def select_quick_color_variant(self, variant):' in source
    assert 'setCurrentWidget(self.color_breeding_page)' in source
    assert 'quick_color_table' not in source



def test_rock_drake_uses_five_active_color_regions():
    import json
    regions = json.loads((APP.parent / "color_regions_asa.json").read_text(encoding="utf-8"))
    expected = [0, 1, 3, 4, 5]
    assert regions["names"]["rockdrake"] == expected
    assert regions["blueprints"]["/game/aberration/dinos/rockdrake/rockdrake_character_bp.rockdrake_character_bp"] == expected


def test_planner_canvas_hides_scrollbars_but_keeps_hand_pan_and_zoom():
    source = APP.read_text(encoding="utf-8")
    assert 'setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)' in source
    assert 'setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)' in source
    assert 'QGraphicsView.ScrollHandDrag' in source
    assert '0.005 <= next_zoom <= 100.0' in source


def test_planner_cards_are_draggable_and_connected_edges_follow_them():
    source = APP.read_text(encoding="utf-8")
    assert 'class PlannerNodeItem(QGraphicsRectItem):' in source
    assert 'QGraphicsRectItem.ItemIsMovable' in source
    assert 'QGraphicsRectItem.ItemSendsGeometryChanges' in source
    assert 'for edge in tuple(self.edges):' in source
    assert 'edge.update_position()' in source


def test_planner_double_click_toggles_green_outline():
    source = APP.read_text(encoding="utf-8")
    assert 'def mouseDoubleClickEvent(self, event):' in source
    assert 'self.highlighted = not self.highlighted' in source
    assert 'QColor("#42D878")' in source


def test_planners_can_be_saved_loaded_and_renamed_with_layout():
    source = APP.read_text(encoding="utf-8")
    assert 'color_breeding_planners.json' in source
    assert 'def save_breeding_planner(self):' in source
    assert 'def load_breeding_planner(self, name=None):' in source
    assert 'def rename_breeding_planner(self):' in source
    assert '"positions": positions' in source
    assert '"highlighted": highlighted' in source
    assert '"view": {"zoom": self.breeding_plan_view._zoom' in source
    assert 'self.breeding_plan_view.centerOn(float(center[0]), float(center[1]))' in source


def test_each_parent_offspring_arrow_displays_conditional_probability():
    source = APP.read_text(encoding="utf-8")
    assert 'self.label = QGraphicsTextItem(f"{self.probability:.0%}", self)' in source
    assert 'probability = float(step.get("conditional_probability", 0.0))' in source
    assert 'PlannerEdgeItem(parent_item, child_item, probability)' in source


def test_planner_tracks_actual_fit_zoom_for_save_and_restore():
    source = APP.read_text(encoding="utf-8")
    assert 'self._zoom = self.transform().m11()' in source
    assert '"zoom": self.breeding_plan_view._zoom' in source


def test_planner_portraits_are_applied_to_cards():
    source = APP.read_text(encoding="utf-8")
    assert 'def apply_planner_portrait(self, item, image_bytes, render_id):' in source
    assert 'item.setPixmap(pixmap.scaled(126, 126, Qt.KeepAspectRatio, Qt.SmoothTransformation))' in source
    assert 'self.apply_planner_portrait(item, image_bytes, token)' in source


def test_planner_stats_are_populated_for_initial_selected_offspring():
    source = APP.read_text(encoding="utf-8")
    assert 'self.breeding_stats_table = QTableWidget(0, 3)' in source
    assert 'self.show_breeding_plan_step()' in source
    assert 'self._populate_breeding_stats(male, female)' in source


def test_redundant_parent_pair_table_is_removed():
    source = APP.read_text(encoding="utf-8")
    assert 'breeding_pairs_table' not in source
    assert 'self.breeding_plan_view' in source


def test_heavy_breeding_and_library_loading_is_lazy_on_tab_activation():
    source = APP.read_text(encoding="utf-8")
    assert 'self.main_tabs.currentChanged.connect(self._handle_main_tab_changed)' in source
    assert 'def _handle_main_tab_changed(self, index):' in source
    assert 'elif page is self.color_breeding_page and not self._breeding_data_loaded:' in source
    assert 'if not self._quick_color_data_loaded:' in source
    assert 'self._library_data_dirty = True' in source
    assert 'if self.main_tabs.currentWidget() is self.library_page:' in source



def test_recent_export_refresh_uses_database_limit():
    source = APP.read_text(encoding="utf-8")
    assert 'self.db.list(self.search.text() if hasattr(self, "search") else "", limit=15)' in source


def test_planner_cards_show_species_and_parental_stat_inheritance():
    source = APP.read_text(encoding="utf-8")
    assert 'species_name = node.get("species")' in source
    assert 'node.get("stat_preview")' in source
    assert 'high_chance' in source
    assert 'No breedable stat data available' in source



def test_planner_cards_use_embedded_visible_details_and_stat_value_fallback():
    source = APP.read_text(encoding="utf-8")
    assert "QGraphicsProxyWidget(card)" in source
    assert "identity_label = QLabel" in source
    assert 'No breedable stat data available' in source
    assert 'planner_stats = ("Health", "Stamina", "Oxygen", "Food", "Weight", "Melee Damage")' in source
    assert 'stat in ("Health", "Stamina", "Oxygen", "Food", "Weight", "Melee Damage")' in source
    assert 'LIBRARY' not in source[source.index("def render_breeding_plan"):source.index("def _read_saved_planners")]


def test_quick_color_uses_color_breeding_style_independent_region_targets():
    source = APP.read_text(encoding="utf-8")
    assert "self.quick_color_region_buttons = {}" in source
    assert "def choose_quick_color_region(self, region):" in source
    assert "def clear_quick_color_targets(self):" in source
    assert "all(variant.get(\"combo\", {}).get(region) == color_id" in source
    assert "grid.addWidget(tile, index // 5, index % 5)" in source
    assert "def choose_quick_color_any_region(self, slot):" in source
    assert "self._quick_color_any_region_targets = []" in source
    assert "slot_count = min(6, len(targets) + 1)" in source
    assert "color_id == target" in source


def test_quick_color_has_six_any_region_filters_and_six_numbered_filters():
    source = APP.read_text(encoding="utf-8")
    assert "slot_count = min(6, len(targets) + 1)" in source
    assert "quick_color_any_region_buttons" in source
    assert "quick_color_region_buttons" in source
    assert "all(any(color_id == target" in source


def test_planner_cards_exclude_movement_speed_and_stats_table_is_hidden():
    source = APP.read_text(encoding="utf-8")
    planner = source[source.index("def render_breeding_plan"):source.index("def _read_saved_planners")]
    assert '"Movement Speed"' not in planner
    assert "self.breeding_stats_table.hide()" in source
    assert "self.breeding_stats_table.setVisible(True)" not in source


def test_color_breeding_library_load_uses_background_worker():
    source = APP.read_text(encoding="utf-8")
    assert "class BreedingLibraryWorker(QThread)" in source
    refresh = source[source.index("def refresh_color_breeding"):source.index("def show_color_breeding_species")]
    assert "BreedingLibraryWorker(self.db" in refresh
    assert "self.db.list()" not in refresh


def test_settings_include_persisted_color_themes():
    source = APP.read_text(encoding="utf-8")
    assert '"Emerald"' in source and '"Amethyst"' in source and '"Arctic"' in source
    assert 'self.apply_color_theme(theme.currentText())' in source



def test_color_breeding_streams_each_creature_into_species_list():
    source = APP.read_text(encoding="utf-8")
    worker = source[source.index("class BreedingLibraryWorker"):source.index("class MainWindow")]
    refresh = source[source.index("def refresh_color_breeding"):source.index("def show_color_breeding_species")]
    assert "creature_loaded = Signal(dict)" in worker
    assert "self.creature_loaded.emit(creature)" in worker
    assert "worker.creature_loaded.connect" in refresh
    assert "def _append_breeding_creature(self, token, creature):" in refresh
    assert "self.breeding_species_list.setEnabled(False)" not in refresh
    assert 'item = QListWidgetItem(f"{species}\\n1 creature")' in refresh


def test_color_breeding_species_counts_use_real_line_break_and_planner_sex_is_compact():
    source = APP.read_text(encoding="utf-8")
    refresh = source[source.index("def refresh_color_breeding"):source.index("def show_color_breeding_species")]
    planner = source[source.index("def render_breeding_plan"):source.index("def _read_saved_planners")]
    assert 'QListWidgetItem(f"{species}\\\\n{len(creatures)} creatures")' not in refresh
    assert 'QListWidgetItem(f"{species}\\n{len(creatures)} creatures")' in refresh
    assert 'else "—"' in planner
    assert 'else "SEX —"' not in planner
    assert "self._breeding_refresh_pending = True" in refresh
    assert "QTimer.singleShot(0, self.refresh_color_breeding)" in refresh


def test_color_breeding_parsed_library_is_cached_between_app_launches():
    source = APP.read_text(encoding="utf-8")
    database = (APP.parents[0] / "database.py").read_text(encoding="utf-8")
    assert 'APP_DIR / "breeding_library_cache.json"' in source
    assert "breeding_cache_signature" in source
    assert 'cached.get("signature") == signature' in source
    assert 'temporary.replace(self.cache_path)' in source
    assert "def breeding_cache_signature(self):" in database
    assert 'SELECT id,export_hash,species,sex,level,name,display_name FROM creatures ORDER BY id' in database


def test_creatures_can_be_removed_from_library_and_recent_exports():
    source = APP.read_text(encoding="utf-8")
    database = (APP.parents[0] / "database.py").read_text(encoding="utf-8")
    assert 'def delete_creature(self, creature_id):' in source
    assert 'self.db.delete(creature_id)' in source
    assert 'self.library_list.setItemWidget(item, card)' in source
    assert 'self.library_delete_button.clicked.connect' in source
    assert 'self.library_delete_button.setEnabled(True)' in source
    assert 'self.recent_delete_button.clicked.connect' in source
    assert 'def _create_collection_card(self, row, kind):' in source
    assert 'def _apply_collection_thumbnail(self, kind, creature_id, label, image_bytes):' in source
    assert 'def delete(self, creature_id):' in database


def test_quick_color_uses_progressive_any_region_squares_and_square_region_filters():
    source = APP.read_text(encoding="utf-8")
    assert 'self.quick_color_any_region_grid = QHBoxLayout()' in source
    assert 'self._quick_color_any_region_targets = []' in source
    assert 'slot_count = min(6, len(targets) + 1)' in source
    assert 'button.setFixedSize(44, 44)' in source
    assert 'self.quick_color_region_grid.addWidget(button)' in source
    assert 'self.quick_color_region_grid.addStretch(1)' in source
    assert 'def _rebuild_quick_color_any_region_buttons(self):' in source


def test_saved_planners_are_scrollable_cards_with_target_previews():
    source = APP.read_text(encoding="utf-8")
    assert 'self.saved_planners_scroll = QScrollArea()' in source
    assert 'self.saved_planners_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)' in source
    assert 'self._apply_saved_planner_thumbnail' in source
    assert 'def load_breeding_planner(self, name=None):' in source
    assert 'self._selected_saved_planner_name' in source



def test_quick_color_ranking_runs_in_background_and_uses_multi_generation_routes():
    source = APP.read_text(encoding="utf-8")
    assert "class QuickColorRankingWorker(QThread)" in source
    assert "limit=30, max_generations=4" in source
    assert "self._quick_color_rank_workers.append(worker)" in source
    assert "def _finish_quick_color_ranking(self, token, variants):" in source
    assert "founders:" in source


def test_saved_planner_thumbnail_workers_are_initialized_before_gallery_refresh():
    source = APP.read_text(encoding="utf-8")
    assert source.index("self._saved_planner_thumb_workers = []") < source.index("self._refresh_saved_planner_combo()")



def test_quick_color_filter_changes_reuse_existing_cards_without_rebuilding_portraits():
    source = APP.read_text(encoding="utf-8")
    apply_filters = source[source.index("def apply_quick_color_filters"):source.index("def _render_quick_color_variants")]
    assert "self.quick_color_grid.addWidget(card, index // 3, index % 3)" in apply_filters
    assert "_render_quick_color_variants(" not in apply_filters
    assert "_quick_color_card_widgets" in apply_filters
    assert "_render_quick_color_variants(variants[:48])" in source


def test_saved_planner_gallery_uses_larger_thumbnails_without_header_label():
    source = APP.read_text(encoding="utf-8")
    planner = source[source.index("def build_color_breeding_tab"):source.index("def build_quick_color_tab")]
    refresh = source[source.index("def _refresh_saved_planner_combo"):source.index("def _apply_saved_planner_thumbnail")]
    assert 'planner_controls.addWidget(QLabel("SAVED PLANNERS"))' not in planner
    assert "self.saved_planners_scroll.setFixedHeight(166)" in planner
    assert "card.setFixedWidth(240)" in refresh
    assert "thumb.setFixedSize(222, 93)" in refresh


def test_theme_switch_recolors_local_panels_and_saved_planner_portraits():
    source = APP.read_text(encoding="utf-8")
    theme = source[source.index("def apply_color_theme"):source.index("def save_settings")]
    assert "previous_theme = getattr(self, \"_theme_colors\", {})" in theme
    assert "for widget in self.findChildren(QWidget):" in theme
    assert '"#26364A": colors[3]' in theme
    assert "def themed_style(self, stylesheet):" in theme
    assert "self.themed_style(" in source[source.index("def _refresh_saved_planner_combo"):source.index("def _apply_saved_planner_thumbnail")]



def test_quick_color_uses_full_asa_palette():
    source = APP.read_text(encoding="utf-8")
    parser = (APP.parents[0] / "ark_export.py").read_text(encoding="utf-8")
    assert "palette = get_ark_color_palette()" in source
    assert "options = {int(color_id): dict(color) for color_id, color in palette.items()}" in source
    assert "def get_ark_color_palette():" in parser
    assert "ark_color_name" in parser


def test_quick_color_limits_founders_and_bounds_expensive_planner_searches():
    source = APP.read_text(encoding="utf-8")
    breeding = (APP.parents[0] / "breeding.py").read_text(encoding="utf-8")
    assert "founders = self._select_founders()" in source
    assert "while len(selected) < 6" in source
    assert "limit=30, max_generations=4" in source
    assert "search_limit = min(len(candidate_list), max(24, int(limit)))" in breeding


def test_quick_color_filter_reflows_visible_cards_without_empty_grid_cells():
    source = APP.read_text(encoding="utf-8")
    filters = source[source.index("def apply_quick_color_filters"):source.index("def _render_quick_color_variants")]
    assert "self.quick_color_grid.addWidget(card, index // 3, index % 3)" in filters
    assert "card.setVisible(False)" in filters



def test_library_and_recent_lists_use_shared_creature_cards_with_queued_thumbnails():
    source = APP.read_text(encoding="utf-8")
    assert 'self.table = QListWidget()' in source
    assert 'self._create_collection_card(row, "recent")' in source
    assert 'self._create_collection_card(row, "library")' in source
    assert 'def _run_next_collection_thumbnail(self):' in source
    assert 'self._collection_thumb_active = worker' in source
    assert 'self.library_delete_button.clicked.connect' in source
    assert 'self.recent_delete_button.clicked.connect' in source


def test_quick_color_reuses_rankings_until_library_changes():
    source = APP.read_text(encoding="utf-8")
    assert 'self._quick_color_rank_cache = {}' in source
    assert 'cached_variants = self._quick_color_rank_cache.get(species)' in source
    assert 'self._quick_color_rank_cache[self._quick_color_species] = variants' in source
    assert 'self._quick_color_rank_cache.clear()' in source



def test_collection_cards_normalize_sqlite_rows_before_using_mapping_access():
    source = APP.read_text(encoding="utf-8")
    assert "def _create_collection_card(self, row, kind):\n        row = dict(row)" in source



def test_color_breeding_picker_uses_only_colors_present_in_species_library():
    source = APP.read_text(encoding="utf-8")
    start = source.index("def show_color_breeding_species")
    end = source.index("def _update_breeding_region_button", start)
    picker_setup = source[start:end]
    assert "options = {}" in picker_setup
    assert 'creature["colors"].get(str(region), creature["colors"].get(region))' in picker_setup
    assert "get_ark_color_palette()" not in picker_setup


def test_recent_export_portrait_worker_has_dedicated_result_handler():
    source = APP.read_text(encoding="utf-8")
    assert "worker.completed.connect(self.apply_portrait_result)" in source
    assert "def apply_portrait_result(self, creature_id, image_bytes, message):" in source
    handler = source[source.index("def apply_portrait_result"):source.index("def open_library_details")]
    assert "creature_id != self._portrait_request_id" in handler
    assert "self.portrait.setPixmap(pixmap)" in handler
    assert 'self.portrait.setText(message or "Species portrait unavailable")' in handler
