## 0.1.42
- Fixed a startup crash in Last 15: restored the missing recent-export portrait result handler, including stale-request protection and fallback text.
- Added a regression test for recent-export portrait rendering.
## 0.1.41
- Restored the original Color Breeding picker behavior: selectable colors are gathered from the imported Library creatures of the selected species, not the global ASA palette.
- Quick Color keeps its separate color palette behavior.
## 0.1.40
- Color Breeding and Quick Color pickers use the complete ASA color palette, not only colors already present in imported Library creatures.
- Quick Color limits original founders to six, preserves male/female representation where required, bounds expensive planner searches, and caches rankings per species until the Library changes.
- Quick Color Any Region swatches match numbered region swatches in square dimensions, contrast and hover styling.
- Quick Color results reflow into a compact grid after filtering; hidden cards no longer leave blank holes.
- Library and Last 15 use consistent creature cards with portrait thumbnails, species, creature name, level and sex.
- Moved Library and Last 15 delete controls to the top-right of the selected creature detail cards; thumbnail rendering is serialized in a background queue.

- Color Breeding and Quick Color pickers now use the complete ASA color palette, not only colors already present in imported Library creatures.
- Quick Color limits original founders to six, preserves male/female representation where required, and evaluates a much smaller bounded candidate shortlist through the multi-generation planner.
- Quick Color Any Region swatches now use the same square dimensions, contrast and hover styling as numbered region swatches.
- Quick Color results reflow into a compact grid after filtering; hidden cards no longer leave blank holes.
- Library and Last 15 now use consistent creature cards with portrait thumbnails, species, creature name, level and sex.
- Moved the Library and Last 15 delete controls to the top-right of the selected creature detail cards.
## 0.1.39
- Quick Color now builds and renders its result cards once per species; changing region or Any Region filters only toggles cached card visibility and no longer destroys/recreates up to 48 cards or restarts portrait rendering.
- Theme switching now recolors existing locally styled portrait canvases, planner cards and tab surfaces, and subsequent theme changes correctly replace the previous palette.
- Removed the redundant Saved Planners heading and increased saved target portrait thumbnails and cards by approximately 50%.
- Moved the Library delete action out of the creature list rows into the selected-creature detail footer, keeping the list and scrollbar layout clean.

## 0.1.38
- Fixed saved planner target thumbnails by initializing and retaining their portrait workers, then refreshing previews after the Library cache is ready.
- Aligned Quick Color numbered region squares in a compact horizontal row.
- Reworked Quick Color suggestions to search multi-generation breeding routes using the full species Library, not only direct two-creature pairings; route ranking runs in a background worker and supports up to four generations.
- Quick Color cards now show route probability, generation count, mating count and the Library founders used.

## 0.1.37
- Added a persistent parsed Color Breeding cache in the local app data folder. The cache is reused across tab switches and application restarts, and is rebuilt automatically when the creature library changes.
- Reworked Quick Color Any Region filters into progressive square swatches: one empty square is shown first, and selecting a color reveals the next optional square, up to six.
- Changed numbered Quick Color and Color Breeding region selectors into compact square swatches; Color Breeding regions now fit in one row below the target portrait.
- Added red remove controls to both Library and Last 15 Exports, with confirmation before deleting a creature from the local database.
- Replaced the saved planner dropdown with a horizontally scrollable gallery showing each planner name and a thumbnail of its target-color creature.

## 0.1.36
- Color Breeding now streams each parsed creature into the species list as soon as it is ready, rather than waiting for the entire library to finish.
- Species list counts render on a real second line; the list stays usable during background loading.
- Planner cards show a compact em dash instead of the misleading "SEX —" label when sex is unavailable or not applicable.
- Refresh requests received during a load are queued and processed after the current load, so newly imported creatures are not silently missed.

## 0.1.35
- Removed Movement Speed from planner node summaries and kept the separate stat table beneath the planner hidden.
- Expanded Quick Color to six independent Any Region filters plus six numbered region filters; multiple Any Region color requirements are combined.
- Added six selectable color themes in Settings, persisted and applied immediately.
- Moved Color Breeding database reads, raw export parsing and color extraction to a background worker.

## 0.1.34
- Changed first-time Color Breeding library preparation to process exports in small GUI event-loop batches, keeping the interface responsive while species data is prepared.
- Restricted planner stat previews and cards to ARK breedable stats: Health, Stamina, Oxygen, Food, Weight, Melee Damage and Movement Speed; Water and Temperature are excluded.
- Removed the LIBRARY and wild-stat-point headings from planner cards and swapped the individual/species name order.
- Restored the Quick Color any-region color filter alongside the independent per-region color filters; filters combine and refresh immediately.

## 0.1.33
- Rebuilt planner card details as embedded Qt widgets so species names, individual names, sex/generation and stat data render visibly beside each portrait.
- Planner cards show wild stat points when available and clearly labelled exported stat values as a fallback when point allocations cannot be resolved.
- Replaced Quick Color dropdown filters with six Color Breeding-style region swatches; multiple region targets can be selected independently and update the gallery immediately.

## 0.1.32
- Added live Quick Color filters for a selected region/color and for a color appearing in any active region; both filters can be combined.
- Reduced Quick Color gallery work by caching species data, limiting the initial variant calculation and rendering fewer portraits per refresh.
- Restored planner stat allocations by deriving missing breeding data from the original raw export when older stored payloads lack calculated stat points.
- Improved planner text visibility and layout for species names, individual names and stat previews.

## 0.1.31
- Fixed startup stalls by establishing a background baseline for existing DinoExports; auto-import now processes only files created or changed after startup/folder selection.
- Reworked Quick Color to enumerate possible new offspring color combinations from Library parent pairs, deduplicate variants, and rank the most solid (most active regions sharing one color) first.
- Each Quick Color variant shows its generated portrait, region colors, best-pair probability and parent names; selecting it transfers all target regions into Color Breeding and opens the planner.
- Planner cards now show the species name and individual/generation label; offspring cards display higher/lower inherited stat values with the 55% higher-value chance.
- Expanded planner stat previews to include every stat available from both parents.

## 0.1.30
- Reworked Quick Color into a visual gallery of Library color lines, prioritizing creatures with the highest number and proportion of matching active-region colors.
- Each color-line card shows the creature portrait, dominant ARK color ID, region coverage and individual active-region swatches.
- Moved the initial and recurring DinoExports folder scans to a background thread, preserving auto-import of existing exports without blocking the GUI during recursive discovery.
- Optimized persistent display-name migration to generate unique aliases without rebuilding the full candidate-name pool for every creature.
- Hardened the planner stat preview so the selected first-generation offspring always populates the table, including explicit unavailable values when parent stat points are missing.

## 0.1.29
- Restored planner-card portraits with a missing asynchronous image-application handler and ensured the selected offspring immediately populates the stat preview.
- Removed the redundant parent-pair table above the planner; retained the selected-step stat preview below the canvas.
- Hid both planner scrollbars while preserving hand-drag panning and wheel zoom.
- Deferred Library, Color Breeding and Quick Color initialization until their tabs are first opened to prevent startup stalls.

## 0.1.28
- Added freely movable planner cards; connected parent/offspring arrows and probability labels follow each card while it is dragged.
- Expanded planner navigation with a large pannable canvas and a wider zoom range.
- Added named planner save, load and rename controls; saved layouts retain card positions and green-highlighted cards.
- Double-clicking a creature card toggles its green outline.

## 0.1.27
- Corrected Rock Drake's active color regions to 0, 1, 3, 4 and 5 across its standard ASA blueprint variants.
- Enabled color breeding, Quick Color pair ranking and multi-generation planning for sexless Maeguana/Maelizard using any two distinct Library creatures.
- Replaced compact planner tiles with detailed creature cards showing portrait, generation, color regions and available wild stat points.
- Expanded planner navigation with horizontal and vertical scrollbars, hand-drag panning and a wider zoom range.

## 0.1.26
- Color picker height now adapts to the number of available colors, keeping five columns and scrolling only when needed.
- Hovering a color swatch previews it directly on the creature artwork without committing the selection.
- Added Quick Color with five ranked male/female pairings based on the probability of producing previously unseen region-color combinations.
- Added an optional preference for offspring with the highest number of matching region colors.

## 0.1.25
- Color Breeding color selector is now a compact five-column popup anchored to the cursor, with vertical scrolling.
- Available target colors are merged from every creature of the selected species in Library, including payload, database color data, and raw export fallback.

# Changelog

## 0.1.23 - Color picker and breeding route planner
- Replaced the text list color selector with a compact five-column swatch grid; each tile displays its ARK color ID over the actual color.
- Added an interactive multi-generation breeding route planner that can combine library creatures with simulated offspring from earlier steps.
- Restrict original breeding candidates to creatures in the selected species Library; no external or invented source creatures are introduced.
- Enforce male/female pairings at every step and rank feasible routes by overall color-combination probability, then fewer generations.
- Keep the planner focused on natural color inheritance only; mutations and other modifiers remain excluded.

## 0.1.22 - Color Breeding
- Added a species-folder Color Breeding workspace based on creatures already stored in the local library.
- Select target colors independently for each active species region; available choices come only from colors found in that species library.
- Rank male/female parent pairs by exact no-mutation inheritance odds (50/50 per region; independent region probabilities multiplied). Unknown-sex creatures are excluded from pair recommendations.
- Added a secondary wild-stat inheritance preview using ASA 55/45 higher/lower inheritance rules.
- Kept source exports and stored creature data unchanged; removed the redundant Statistics heading from the integrated Library detail panel.


## 0.1.21 - Centered Library preview and English UI
- Moved the creature preview into the center column between the collection list and the stat table.
- Replaced grouped color dots with six individual horizontal region swatches rendered by the same helper and styling as Overview.
- Translated all remaining Polish Library labels, stat names, tooltips, and empty states into English.

## 0.1.20 - Compact Library creature details
- Reworked the Library detail card into a single-line identity header, compact seven-stat table, smaller creature preview, and grouped color-region rows.
- Added proportional animated green bars based on base wild points, separate per-stat mutation counts, and localized numeric formatting.
- Moved import date to the footer beside the full-export action; kept the complete raw export data and existing export flow unchanged.
- Added responsive stacking for narrow detail panels and regression coverage for the new layout.

## 0.1.19 - Species-aware color regions
- Display only the color regions used by each known ASA species in Overview, Last 15 Exports and Library.
- Keep all six raw ColorSet values available for parsing and portrait rendering; do not infer region usage from alpha.
- Use species blueprint metadata from upstream ARK Smart Breeding, merging its base and ASA values datasets; unknown species retain the six-region fallback.
- Bundle the metadata with the Windows executable and add Griffin, Rex and Maeguana regression tests.


## 0.1.18 - Consistent export and library presentation
- Render ARK color swatches below the portrait in both Last 15 Exports and Library, with region and ID labels.
- Remove Imprint, Mutations and Colors columns from Last 15 Exports.
- Remove Imprint and Mutations from the Library detail metadata.
- Display a dash instead of a sex label when sex is unknown or not unambiguously represented, including Maelizard.
- Use the same color and sex rendering helpers in both views.


## 0.1.17 - Library stat points and exact color IDs
- Add Wild/Domestic stat allocation and value table to the full Library view.
- Show all six color regions and their ARK color IDs in Library and Last 15 Exports.
- Use only region and ID text for color labels; keep swatches as visual previews.
- Match ARK color IDs against all four linear RGBA channels, distinguishing dye IDs with duplicate RGB values and preserving HDR colors such as Dino Albino.
- Recalculate color IDs from stored raw exports so existing library entries receive the corrected mapping without re-importing.


## 0.1.16 - Steam-style creature library
- Remove the separate Stats and Ancestry tabs; retain statistics in the existing Overview and full export data in Raw export.
- Rename the creature list to Last 15 Exports and show only the 15 most recently imported exports.
- Add a separate Library view with a Steam-inspired collection sidebar, creature artwork, selection details and search across the complete local collection.
- Keep the existing local database and import/export workflows unchanged.

## 0.1.15 - Recover stats with no ASB candidates
- Recover a single used stat when ASB cannot produce any wild/domestic allocation candidates, even if its exported stat value is present.
- Mark the inferred allocation as valid and unique so the Python parser can consume it.
- Continue requiring every other used stat to have one unambiguous allocation and both remaining level pools to be non-negative.

## 0.1.14 - Recover missing wild and domestic stat allocations
- Detect a genuinely missing stat from its unavailable exported value, rather than treating every ASB -1 wild-level marker as missing data.
- Allow a non-levelable stat with an ASB -1 marker to remain a known zero contribution to the wild-level pool.
- Require all other stats' wild, mutation and domestic allocations to be unambiguous before recovering both remaining pools.
- Keep the result unresolved if either remaining pool is negative or another allocation is uncertain.

## 0.1.13 - Recover one unresolved stat from level pools
- When exactly one stat value is unavailable and every other stat has a unique allocation, infer the missing stat's wild and domestic points from the remaining level pools.
- Keep the allocation unresolved if more than one stat is unknown, another stat is ambiguous, or either remainder would be negative.
- Explain when a point allocation was recovered by level-pool remainder rather than directly matched to a stat value.

## 0.1.12 - Match ASB desktop stat locks
- Mirror ARK Smart Breeding's default domestic-level zero locks for Food and Oxygen in the headless bridge.
- Preserve the Maeguana AKAGAMI allocation regression checks against the ASB desktop reference.

## 0.1.11 - Official ASA species loading in the ASB bridge
- Load the bundled upstream ARK Smart Breeding mods manifest before initializing species values, ensuring ASA-only creatures such as Maeguana are recognized.
- Add the AKAGAMI Maeguana export as a Windows ASB integration regression test.
- Verify the wild/domestic level pools and the four reported stat allocations against the user's ASB reference.

## 0.1.6 - Single-screen creature Overview
- Rework Overview into a side-by-side layout with stat values and Wild/Domestic allocations on the left, creature portrait and six color regions on the right.
- Show imprint and combined mutation count directly in Overview.
- Keep ambiguous point ranges explicit instead of presenting guessed allocations.


## 0.1.5 - Interface layout and stat recognition
- Move the creature library to the right and give the selected creature details the wider left pane.
- Let the Overview allocation table use the available vertical space instead of leaving a large empty area below it.
- Match species stat profiles case-insensitively against the exported blueprint path.
- Recognize fully matured bred creatures when the export includes BabyAge=1, even if imprint is zero and ImprinterName is empty.
- Stop treating Crafting Skill as a percentage stat during point extraction.


## 0.1.4 - Carcha stat correction, complete portrait matching and Overview allocations
- Correct Carcharodontosaurus Health taming-additive handling using its species-specific ASA multiplier.
- Account for hidden wild Movement Speed levels instead of dropping them from the level pool.
- Preserve partial allocations and explicitly report any remaining unassigned levels instead of marking every stat unavailable.
- Resolve portrait filenames through the species blueprint-to-display-name dataset, including Carcharodontosaurus/Carcha.
- Validate cached/downloaded portrait and mask PNGs and refresh invalid cache files.
- Show stat values and Wild/Domestic points beneath the portrait and colour regions in Overview.
- Display Melee Damage and Movement Speed using the in-game percentage conversion; do not treat Fortitude as a percentage stat.

## 0.1.3 - Accurate stat allocation and portrait matching
- Infer bred creature wild and domestic stat points from species-specific ASA formulas, imprint, torpor and total level.
- Clearly report exact, ambiguous or unavailable allocations instead of presenting a missing raw field as the only source.
- Bundle the ASA species stat dataset and include its MIT attribution/license.
- Fix the species-image index to load the complete upstream image manifest and remove fuzzy prefix matching that could assign the wrong dinosaur portrait.
- Bundle species stat data in the Windows executable.

## 0.1.2 - Portrait matching and stat allocations
- Improve species image matching across ASA naming variants and case differences.
- Display exported level-up point allocations beside each creature stat.
- Add regression coverage for indexed NumberOfLevelUpPoints values.

## 0.1.1 - Reliability and library improvements
- Wait for export files to stabilize before automatic import.
- Disabling auto-import no longer triggers an import scan.
- Avoid accidental record collisions when exports do not contain ARK creature IDs.
- Download and render species portraits in the background to keep the UI responsive.
- Clear stale creature details when a search filter removes the current selection.
- Add complete JSON library export alongside CSV.
- Expand regression tests and compile-check application and launcher modules.

## 0.1.0 - Initial development build
- Public project scaffold.
- ARK Dino Export INI parser.
- Persistent SQLite creature library.
- Paste, file/folder import and automatic export-folder monitoring.
- Dark desktop interface and separate launcher/updater.
- Windows x64 GitHub Actions build pipeline.
