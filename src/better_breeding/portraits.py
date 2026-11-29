"""Colorizes community ARK species portraits using the six RGB/CMY mask channels."""
from PIL import Image, ImageChops

def _region_masks(mask):
    red, green, blue = mask.convert("RGB").split()
    max_gb = ImageChops.lighter(green, blue)
    max_rb = ImageChops.lighter(red, blue)
    max_rg = ImageChops.lighter(red, green)
    min_gb = ImageChops.darker(green, blue)
    min_rb = ImageChops.darker(red, blue)
    min_rg = ImageChops.darker(red, green)
    return [
        ImageChops.subtract(red, max_gb),       # red
        ImageChops.subtract(green, max_rb),     # green
        ImageChops.subtract(blue, max_rg),      # blue
        ImageChops.subtract(min_gb, red),       # cyan
        ImageChops.subtract(min_rb, green),     # magenta
        ImageChops.subtract(min_rg, blue),      # yellow
    ]

def render_portrait(base_path, mask_path, colors, size=(520, 390)):
    base = Image.open(base_path).convert("RGBA")
    mask = Image.open(mask_path).convert("RGB")
    if mask.size != base.size:
        mask = mask.resize(base.size, Image.Resampling.LANCZOS)
    gray = Image.merge("RGB", base.convert("RGB").split()).convert("L")
    for region, region_mask in enumerate(_region_masks(mask)):
        color = colors.get(region, colors.get(str(region)))
        if not color:
            continue
        rgb = tuple(max(0, min(255, round(v * 255))) for v in color["rgba"][:3])
        tint = Image.new("RGB", base.size, rgb)
        shaded = ImageChops.multiply(tint, Image.merge("RGB", (gray, gray, gray)))
        layer = Image.new("RGBA", base.size)
        layer.paste(shaded, (0, 0))
        alpha = ImageChops.multiply(region_mask, base.getchannel("A"))
        layer.putalpha(alpha)
        base = Image.alpha_composite(base, layer)
    base.thumbnail(size, Image.Resampling.LANCZOS)
    return base
