using System.Text.Json;
using ARKBreedingStats;
using ARKBreedingStats.Library;
using ARKBreedingStats.importExported;
using ARKBreedingStats.miscClasses;
using ARKBreedingStats.values;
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
    // Match the upstream ASB test/portable initialization path: no mod manifest
    // is required for the built-in official ASA species values.
    values.SetModsManifest(null);
    values = values.LoadValues(true, out var loadError, out var loadTitle);
    if (!string.IsNullOrWhiteSpace(loadError))
        throw new InvalidOperationException((loadTitle ?? "ASB values") + ": " + loadError);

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
    extraction.ExtractLevels(
        creature.Species,
        creature.level,
        creature.statValues,
        new bool[Stats.StatsCount],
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

    var statNames = new[] { "Health", "Stamina", "Torpidity", "Oxygen", "Food", "Water", "Temperature", "Weight", "Melee Damage", "Movement Speed", "Fortitude", "Crafting Skill" };
    var stats = Enumerable.Range(0, Stats.StatsCount)
        .Where(index => index != Stats.Torpidity)
        .Select(index => new
        {
            name = index < statNames.Length ? statNames[index] : "Stat " + index,
            value = creature.statValues[index],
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
        validResults = extraction.ValidResults,
        uniqueResults = extraction.UniqueResults,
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
