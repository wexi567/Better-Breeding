using System.Text.Json;
using ARKBreedingStats;
using ARKBreedingStats.Library;
using ARKBreedingStats.importExported;
using ARKBreedingStats.miscClasses;
using ARKBreedingStats.values;
using ARKBreedingStats.mods;
using ARKBreedingStats.species;

static void WriteError(string message)
{
    Console.WriteLine(JsonSerializer.Serialize(new { ok = false, error = message }));
}

try
{
    if (args.Length != 1)
    {
        WriteError("Expected one DinoExport .ini file path.");
        return;
    }

    var exportPath = Path.GetFullPath(args[0]);
    if (!File.Exists(exportPath))
    {
        WriteError("Export file does not exist: " + exportPath);
        return;
    }

    Ark.SetUndefinedColorId(true);
    var values = Values.V;
    // Reproduce the upstream startup sequence. The manifest must be initialized
    // before loading values, and ASA-values.json is a non-expansion official file,
    // so Values.LoadValues() does not load it automatically.
    var modsManifest = ModsManifest.TryLoadModManifestFile().GetAwaiter().GetResult();
    modsManifest.Initialize();
    values.SetModsManifest(modsManifest);
    values = values.LoadValues(true, out var loadError, out var loadTitle);
    if (!string.IsNullOrWhiteSpace(loadError))
        throw new InvalidOperationException((loadTitle ?? "ASB values") + ": " + loadError);

    if (!values.LoadModValues(new[] { "ASA-values.json" }, false, out var loadedMods, out var modLoadMessage)
        || !loadedMods.Any(mod => mod.Id == Ark.Asa))
    {
        throw new InvalidDataException(
            "ASB could not load official ASA species values from ASA-values.json. " + modLoadMessage);
    }

    var collection = new CreatureCollection
    {
        Game = Ark.Asa,
        serverMultipliers = values.serverMultipliersPresets.GetPreset(ServerMultipliersPresets.Official)
    };
    values.ApplyMultipliers(collection);

    var creature = ImportExported.ReadExportedCreature(exportPath);
    if (creature?.Species == null)
        throw new InvalidDataException("ASB could not identify the creature species from this export.");

    var extraction = new Extraction();
    var changed = false;
    // Match ASB's desktop defaults: domestic levels for Oxygen and Food
    // are locked to zero unless an imported creature explicitly has levels there.
    // The WinForms StatIO controls enable these two locks during initialization.
    var domLevelsLockedToZero = new bool[Stats.StatsCount];
    domLevelsLockedToZero[Stats.Oxygen] = true;
    domLevelsLockedToZero[Stats.Food] = true;
    extraction.ExtractLevels(
        creature.Species,
        creature.level,
        creature.statValues,
        domLevelsLockedToZero,
        new MinMaxDouble(creature.tamingEffMin, creature.tamingEffMax),
        creature.isTamed,
        creature.isBred,
        creature.imprintingBonus,
        true,
        collection.allowMoreThanHundredImprinting,
        values.currentServerMultipliers.BabyImprintingStatScaleMultiplier,
        collection.considerWildLevelSteps,
        collection.wildLevelStep,
        true,
        creature.flags.HasFlag(CreatureFlags.MutagenApplied),
        out changed,
        Troodonism.AffectedStats.None);

    // Mirror the desktop ASB extractor's post-processing. ExtractLevels() alone
    // returns raw possibilities; the GUI additionally filters impossible level
    // distributions and selects the most probable candidate nearest the mean.
    extraction.RemoveImpossibleTEsAccordingToMaxWildLevel(collection.maxWildLevel);
    if (!extraction.SetStatLevelBoundsAndFilter(out var statIssue))
        throw new InvalidDataException("ASB level-bound filtering failed for stat index " + statIssue);

    var statsWithLevels = Enumerable.Range(0, Stats.StatsCount)
        .Count(index => index != Stats.Torpidity && creature.Species.CanLevelUpWildOrHaveMutations(index));
    var meanWildLevel = statsWithLevels > 0
        ? Math.Round((double)extraction.LevelWildMutSum / statsWithLevels, 1)
        : 0;
    for (var index = 0; index < Stats.StatsCount; index++)
    {
        if (index == Stats.Torpidity || extraction.Results[index].Count == 0)
            continue;
        var chosen = 0;
        for (var candidate = 1; candidate < extraction.Results[index].Count; candidate++)
        {
            if (Math.Abs(meanWildLevel - extraction.Results[index][candidate].LevelWild)
                < Math.Abs(meanWildLevel - extraction.Results[index][chosen].LevelWild))
                chosen = candidate;
        }
        extraction.ChosenResults[index] = chosen;
    }

    // ASB adjusts the selected melee domestic result if it is the one that makes
    // the domestic pool sum valid after the mean-level selections.
    var domesticChosenSum = Enumerable.Range(0, Stats.StatsCount)
        .Where(index => index != Stats.Torpidity && extraction.Results[index].Count > 0)
        .Sum(index => extraction.Results[index][extraction.ChosenResults[index]].LevelDom);
    if (domesticChosenSum != extraction.LevelDomSum
        && extraction.Results[Stats.MeleeDamageMultiplier].Count > 0)
    {
        domesticChosenSum -= extraction.Results[Stats.MeleeDamageMultiplier]
            [extraction.ChosenResults[Stats.MeleeDamageMultiplier]].LevelDom;
        for (var candidate = 0; candidate < extraction.Results[Stats.MeleeDamageMultiplier].Count; candidate++)
        {
            if (domesticChosenSum + extraction.Results[Stats.MeleeDamageMultiplier][candidate].LevelDom
                == extraction.LevelDomSum)
            {
                extraction.ChosenResults[Stats.MeleeDamageMultiplier] = candidate;
                break;
            }
        }
    }

    // Match ASB's special case: if every stat is known and only one stat has
    // multiple possibilities, use the remaining wild-level pool to resolve it.
    if (extraction.Results.All(results => results.Count >= 1 && results[0].LevelWild != -1))
    {
        var nonUnique = extraction.Results.Select((results, index) => (results, index))
            .Where(item => item.results.Count != 1).ToArray();
        if (nonUnique.Length == 1)
        {
            var statIndex = nonUnique[0].index;
            var wildLevelsToDistribute = extraction.Results[Stats.Torpidity][0].LevelWild;
            for (var index = 0; index < Stats.StatsCount; index++)
            {
                if (index != Stats.Torpidity && index != statIndex)
                    wildLevelsToDistribute -= extraction.Results[index][0].LevelWild
                        + extraction.Results[index][0].LevelMut;
            }
            var selectedDomestic = extraction.Results[statIndex][extraction.ChosenResults[statIndex]].LevelDom;
            if (wildLevelsToDistribute >= 0)
            {
                for (var candidate = 0; candidate < extraction.Results[statIndex].Count; candidate++)
                {
                    var item = extraction.Results[statIndex][candidate];
                    if (item.LevelWild == wildLevelsToDistribute && item.LevelDom == selectedDomestic)
                    {
                        extraction.ChosenResults[statIndex] = candidate;
                        break;
                    }
                }
            }
        }
    }

    // If exactly one stat value is unavailable, but every other stat has
    // one unambiguous result, recover that stat from the remaining wild and
    // domestic level pools. This is conservation-based inference, not guessing.
    var unknownStatIndices = Enumerable.Range(0, Stats.StatsCount)
        .Where(index => index != Stats.Torpidity
            && creature.Species.UsesStat(index)
            && (extraction.Results[index].Count == 0
                || (creature.statValues[index] <= 0
                    && extraction.Results[index].Count == 1
                    && extraction.Results[index][0].LevelWild < 0)))
        .ToArray();
    var inferredRemainderStatIndex = -1;
    var inferredRemainderWild = 0;
    var inferredRemainderDomestic = 0;
    var inferredRemainder = false;
    if (unknownStatIndices.Length == 1
        && extraction.Results[Stats.Torpidity].Count > 0)
    {
        var unknownIndex = unknownStatIndices[0];
        var allOtherStatsAreCertain = Enumerable.Range(0, Stats.StatsCount)
            .Where(index => index != Stats.Torpidity && index != unknownIndex)
            .All(index => extraction.Results[index].Count == 1
                && (extraction.Results[index][0].LevelWild >= 0
                    || !creature.Species.CanLevelUpWildOrHaveMutations(index))
                && extraction.Results[index][0].LevelMut >= 0
                && extraction.Results[index][0].LevelDom >= 0);
        if (allOtherStatsAreCertain)
        {
            var knownWild = Enumerable.Range(0, Stats.StatsCount)
                .Where(index => index != Stats.Torpidity && index != unknownIndex)
                .Sum(index => Math.Max(0, extraction.Results[index][0].LevelWild)
                    + extraction.Results[index][0].LevelMut);
            var knownDomestic = Enumerable.Range(0, Stats.StatsCount)
                .Where(index => index != Stats.Torpidity && index != unknownIndex)
                .Sum(index => extraction.Results[index][0].LevelDom);
            var remainingWild = extraction.LevelWildMutSum - knownWild;
            var remainingDomestic = extraction.LevelDomSum - knownDomestic;
            if (remainingWild >= 0 && remainingDomestic >= 0)
            {
                inferredRemainderStatIndex = unknownIndex;
                inferredRemainderWild = remainingWild;
                inferredRemainderDomestic = remainingDomestic;
                inferredRemainder = true;
            }
        }
    }

    extraction.UniqueResults = extraction.Results
        .Where((results, index) => index != Stats.Torpidity)
        .All(results => results.Count <= 1);

    var statNames = new[] { "Health", "Stamina", "Torpidity", "Oxygen", "Food", "Water", "Temperature", "Weight", "Melee Damage", "Movement Speed", "Fortitude", "Crafting Skill" };
    var stats = Enumerable.Range(0, Stats.StatsCount)
        .Where(index => index != Stats.Torpidity)
        .Select(index => new
        {
            name = index < statNames.Length ? statNames[index] : "Stat " + index,
            value = creature.statValues[index],
            selected = inferredRemainder && index == inferredRemainderStatIndex
                ? new
                {
                    wild = inferredRemainderWild,
                    mutation = 0,
                    domestic = inferredRemainderDomestic
                }
                : extraction.Results[index].Count > 0
                    ? new
                    {
                        wild = extraction.Results[index][extraction.ChosenResults[index]].LevelWild,
                        mutation = extraction.Results[index][extraction.ChosenResults[index]].LevelMut,
                        domestic = extraction.Results[index][extraction.ChosenResults[index]].LevelDom
                    }
                    : null,
            candidates = extraction.Results[index].Select(result => new
            {
                wild = result.LevelWild,
                mutation = result.LevelMut,
                domestic = result.LevelDom
            }).ToArray()
        }).ToArray();

    Console.WriteLine(JsonSerializer.Serialize(new
    {
        ok = true,
        engine = "ARK Smart Breeding",
        engineVersion = "0.74.2",
        species = creature.Species.name,
        name = creature.name,
        level = creature.level,
        bred = creature.isBred,
        imprint = creature.imprintingBonus,
        validResults = extraction.ValidResults || inferredRemainder,
        uniqueResults = extraction.UniqueResults || inferredRemainder,
        inferredRemainder,
        wildLevelSum = extraction.LevelWildMutSum,
        domesticLevelSum = extraction.LevelDomSum,
        stats,
        colors = creature.colorIDs.Select((id, region) => new { region, id }).ToArray()
    }));
}
catch (Exception ex)
{
    WriteError(ex.ToString());
    Environment.ExitCode = 1;
}
