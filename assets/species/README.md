# Species artwork assets

Better Breeding does not redistribute ARK game artwork. The renderer is designed to use separately obtained assets arranged as:

    assets/species/<DinoNameTag>/
      base.png
      region_0.png
      region_1.png
      ...
      region_5.png

base.png is a transparent species portrait. Each region_N.png is a grayscale/alpha mask; white pixels receive the matching exported ColorSet[N] RGB. Only use artwork you are entitled to redistribute.

Potential community reference dataset: https://github.com/arkutils/species-images. The repository is MIT-licensed; verify the provenance and license of individual artwork before bundling.
