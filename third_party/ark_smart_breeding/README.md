# Vendored ARK Smart Breeding extraction core

This directory contains source files copied from the MIT-licensed project
[ cadon/ARKStatsExtractor ](https://github.com/cadon/ARKStatsExtractor),
also known as ARK Smart Breeding.

Upstream branch: `dev`
Upstream files and blob revisions:
- `ARKBreedingStats/Extraction.cs` — `0f95e086aba882a8877d375bdc8b49b04e92e22c`
- `ARKBreedingStats/Stats.cs` — `5cb1dc247c9a1d167765c5b68a1424b36fad769f`
- `ARKBreedingStats/StatResult.cs` — `c8ae0bd152015a3635a401197c322e5d7b9c0872`
- `ARKBreedingStats/miscClasses/ValueMinMax.cs` — `3d7f4f6fbcb00ca3422f5d7e4c9eb1808112a973`
- `ARKBreedingStats/species/SpeciesStat.cs` — `62e9488cacd07a66b2a1421e3e097bd4d5a303ce`
- `ARKBreedingStats/species/Troodonism.cs` — `d3698400ed7fca6b9741a1c21e80f0920196885b`

The upstream MIT license is included as `LICENSE`. Preserve this notice and
license when redistributing these files or derivative works.

These files are vendored source only at this stage. They are not yet wired into
the Better Breeding runtime. Integration must preserve the upstream extraction
semantics and be validated against ASB on identical ASA exports before the
existing extractor is replaced.

Upstream project: https://github.com/cadon/ARKStatsExtractor
