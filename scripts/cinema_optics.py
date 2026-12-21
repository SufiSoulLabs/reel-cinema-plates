#!/usr/bin/env python3
"""Color & Look Single Source of Truth (v6.1 — Non-Destructive Look Presets + OKLab Palette Lock).

Provides:
  - `LOOK_PRESETS`: Non-destructive tone/color/grain presets shared with `cinema_worker.py` H100 GPU finish.
  - `EXHIBIT_B_BANNED_LIGHT_EVENTS`: Brand safety guard for `exhibit-b` (`graphic_twilight`).
  - `srgb_to_oklab` / `oklab_to_srgb` / `match_shot_palette`: Perceptual cross-shot OKLab pigment lock ($0.00 CPU).
"""
from __future__ import annotations

import numpy as np

_SRGB_U8_GRID = np.linspace(0.0, 1.0, 256, dtype=np.float32)
_SRGB_TO_LIN_U8_LUT = np.where(
    _SRGB_U8_GRID <= 0.04045,
    _SRGB_U8_GRID / 12.92,
    np.power((_SRGB_U8_GRID + 0.055) / 1.055, 2.4),
).astype(np.float32)

ALLOWED_PAINTED_LIGHT_EVENTS = frozenset({
    "hearth_breath",
    "passing_lantern",
    "lighthouse_sweep",
    "storm_flash",
    "venetian_drift",
})
EXHIBIT_B_BANNED_LIGHT_EVENTS = frozenset({"venetian_drift"})

# Single Source of Truth: Non-destructive v6.1 Look Presets (no sRGB blue-kill or 0.82 peak crush!)
# `grain_strength` adds subtle luma-weighted organic paper/film micro-grain on H100 (<0.5ms/f) to kill plastic RIFE sheen.
LOOK_PRESETS: dict[str, dict[str, float | bool]] = {
    "graphic_twilight": {
        "blue_restraint": 0.0,
        "sat_scale": 1.02,
        "black_floor": 0.012,
        "white_scale": 0.968,
        "gamma": 1.02,
        "halation": 0.04,
        "vignette_strength": 0.12,
        "grain_strength": 0.008,
        "exhibit_b_safe": True,
    },
    "optical_nocturne": {
        "blue_restraint": 0.0,
        "sat_scale": 1.04,
        "black_floor": 0.008,
        "white_scale": 0.980,
        "gamma": 1.00,
        "halation": 0.07,
        "vignette_strength": 0.14,
        "grain_strength": 0.007,
        "exhibit_b_safe": False,
    },
    "noir_painted": {
        "blue_restraint": 0.08,
        "sat_scale": 0.95,
        "black_floor": 0.016,
        "white_scale": 0.900,
        "gamma": 1.04,
        "halation": 0.03,
        "vignette_strength": 0.16,
        "grain_strength": 0.012,
        "exhibit_b_safe": False,
    },
    "custom": {
        "blue_restraint": 0.0,
        "sat_scale": 1.00,
        "black_floor": 0.000,
        "white_scale": 1.000,
        "gamma": 1.00,
        "halation": 0.02,
        "vignette_strength": 0.08,
        "grain_strength": 0.000,
        "exhibit_b_safe": False,
    },
}


def srgb_to_oklab(rgb: np.ndarray) -> np.ndarray:
    """Convert uint8 [0, 255] or float32 sRGB [0, 1] (..., 3) to perceptual OKLab (L in [0,1], a, b)."""
    if rgb.dtype == np.uint8:
        lin = _SRGB_TO_LIN_U8_LUT[rgb]
    else:
        c = np.clip(rgb.astype(np.float32), 0.0, 1.0)
        lin = np.where(c <= 0.04045, c / 12.92, np.power((c + 0.055) / 1.055, 2.4))
    r, g, b = lin[..., 0], lin[..., 1], lin[..., 2]
    l = np.cbrt(np.maximum(0.0, 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b))
    m = np.cbrt(np.maximum(0.0, 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b))
    s = np.cbrt(np.maximum(0.0, 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b))
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return np.stack([L, A, B], axis=-1).astype(np.float32)


def oklab_to_srgb(lab: np.ndarray) -> np.ndarray:
    """Convert perceptual OKLab (..., 3) back to clipped float32 sRGB [0, 1]."""
    L, A, B = lab[..., 0], lab[..., 1], lab[..., 2]
    l_ = L + 0.3963377774 * A + 0.2158037573 * B
    m_ = L - 0.1055613458 * A - 0.0638541728 * B
    s_ = L - 0.0894841775 * A - 1.2914855480 * B
    l, m, s = l_ * l_ * l_, m_ * m_ * m_, s_ * s_ * s_
    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    lin = np.clip(np.stack([r, g, b], axis=-1), 0.0, 1.0)
    srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1.0 / 2.4) - 0.055)
    return np.clip(srgb, 0.0, 1.0).astype(np.float32)


def match_shot_palette(
    frames: list[np.ndarray],
    ref_rgb: np.ndarray,
    *,
    strength: float = 0.65,
) -> list[np.ndarray]:
    """Harmonize a shot sequence's OKLab pigment board (shadow floor, ceiling, chroma) to a reference painting."""
    if not frames or strength <= 1e-4:
        return frames
    s = float(np.clip(strength, 0.0, 1.0))
    ref_sub = ref_rgb[::2, ::2] if min(ref_rgb.shape[:2]) >= 256 else ref_rgb
    ref_lab = srgb_to_oklab(ref_sub)
    r_mean = ref_lab.reshape(-1, 3).mean(axis=0)
    r_std = np.maximum(ref_lab.reshape(-1, 3).std(axis=0), 1e-3)

    sample_idx = sorted(set([0, len(frames) // 2, len(frames) - 1]))
    src_labs = []
    for si in sample_idx:
        fr = frames[si]
        fr_sub = fr[::2, ::2] if min(fr.shape[:2]) >= 256 else fr
        src_labs.append(srgb_to_oklab(fr_sub).reshape(-1, 3))
    cat = np.concatenate(src_labs, axis=0)
    s_mean = cat.mean(axis=0)
    s_std = np.maximum(cat.std(axis=0), 1e-3)
    gain = np.clip(r_std / s_std, 0.78, 1.30).astype(np.float32)

    out: list[np.ndarray] = []
    for fr in frames:
        is_u8 = fr.dtype == np.uint8
        lab = srgb_to_oklab(fr)
        matched = (lab - s_mean) * gain + r_mean
        blended = lab * (1.0 - s) + matched * s
        rgb_out = oklab_to_srgb(blended)
        if is_u8:
            out.append(np.clip(rgb_out * 255.0, 0.0, 255.0).round().astype(np.uint8))
        else:
            out.append(rgb_out)
    return out


# ---------------------------------------------------------------------------
# v6.5 Vibrant Art-Print Palettes (Anchored to references/taste_anchors/)
# NEVER dull/muddy brown: every palette pairs vivid, luminous lit planes with
# rich jewel-colored shadows (emerald-slate, Prussian indigo, deep plum, teal).
# ---------------------------------------------------------------------------
ART_PRINT_PALETTES: dict[str, dict[str, object]] = {
    "graphic_twilight_vermilion": {
        "anchor_image": "references/taste_anchors/graphic_twilight_vermilion.jpg",
        "dominant_wall": (0.048, 0.135, 0.132),     # Deep forest-emerald / twilight teal
        "secondary_arch": (0.072, 0.215, 0.175),    # Verdigris architectural green
        "wood_dark": (0.075, 0.088, 0.118),         # Cool slate-indigo shadow wood
        "wood_lit": (0.420, 0.275, 0.125),          # Warm sunlit ochre-gold wood
        "ceramic_body": (0.915, 0.875, 0.765),      # Luminous sunlit cream porcelain
        "ceramic_trim": (0.045, 0.175, 0.165),      # Crisp emerald-teal rim band
        "accent_hero": (0.820, 0.165, 0.075),       # Bold vermilion-red signal/accent
        "liquid_body": (0.860, 0.260, 0.065),       # Luminous graphic vermilion-amber tea
        "liquid_rim": (1.000, 0.840, 0.460),        # Crisp warm sunlit highlight band
        "book_spines": [
            (0.065, 0.175, 0.165),  # Forest emerald
            (0.085, 0.135, 0.215),  # Twilight slate-blue
            (0.760, 0.175, 0.090),  # Graphic vermilion accent (sparingly)
            (0.540, 0.385, 0.155),  # Sunlit ochre
            (0.140, 0.220, 0.205),  # Muted sage-teal
        ],
        "key_light": (1.00, 0.90, 0.68),            # Crisp sunlit warm cream shaft
        "shadow_tint": (0.14, 0.24, 0.34),          # Deep twilight-slate / teal shadow color
        "sky_zenith": (0.045, 0.085, 0.155),        # Crisp slate-indigo upper sky
        "sky_horizon": (0.94, 0.74, 0.48),          # Luminous warm golden-peach horizon
        "ink_color": (0.006, 0.012, 0.018),         # Deep pine-indigo linear ink
        "shadow_floor_srgb": (0.014, 0.022, 0.032), # Subtle jewel-slate floor (never dead #000)
        "sat_scale": 1.04,
        "white_scale": 0.975,
    },
    "shin_hanga_indigo_lantern": {
        "anchor_image": "references/taste_anchors/shin_hanga_indigo_lantern.jpg",
        "dominant_wall": (0.045, 0.105, 0.175),     # Luminous Hasui Prussian-indigo
        "secondary_arch": (0.085, 0.185, 0.215),    # Rain-washed jade-slate
        "wood_dark": (0.072, 0.082, 0.095),         # Wet cedar ink-grey
        "wood_lit": (0.285, 0.215, 0.145),          # Warm cedar plank
        "ceramic_body": (0.895, 0.875, 0.815),      # Crisp rice-paper cream stoneware
        "ceramic_trim": (0.048, 0.125, 0.245),      # Woodblock indigo glaze band
        "accent_hero": (0.785, 0.145, 0.075),       # Vermilion lacquer bridge red
        "liquid_body": (0.840, 0.360, 0.080),       # Warm glowing lantern-amber tea
        "liquid_rim": (1.000, 0.880, 0.560),        # Soft paper-lantern highlight
        "book_spines": [
            (0.055, 0.125, 0.215),  # Prussian indigo
            (0.095, 0.205, 0.195),  # Rain-washed jade
            (0.740, 0.155, 0.085),  # Lacquer vermilion
            (0.620, 0.460, 0.205),  # Lantern gold
            (0.165, 0.225, 0.245),  # Misty slate
        ],
        "key_light": (1.00, 0.85, 0.54),            # Warm glowing paper lantern key
        "shadow_tint": (0.10, 0.20, 0.34),          # Luminous Prussian-indigo rain shadow
        "sky_zenith": (0.032, 0.075, 0.145),        # Deep woodblock night indigo
        "sky_horizon": (0.48, 0.60, 0.66),          # Misty silver-jade horizon
        "ink_color": (0.005, 0.009, 0.016),         # Sumi-indigo linear ink
        "shadow_floor_srgb": (0.012, 0.020, 0.036),
        "sat_scale": 1.03,
        "white_scale": 0.970,
    },
    "eyvind_earle_terracotta": {
        "anchor_image": "references/taste_anchors/eyvind_earle_terracotta.jpg",
        "dominant_wall": (0.145, 0.082, 0.138),     # Rich deep plum-violet shadow wall
        "secondary_arch": (0.185, 0.375, 0.415),    # Dusty turquoise-teal architectural accent
        "wood_dark": (0.135, 0.068, 0.095),         # Deep plum-mahogany shadow wood
        "wood_lit": (0.640, 0.285, 0.155),          # Bold sunlit terracotta-ochre
        "ceramic_body": (0.945, 0.855, 0.720),      # Warm sunlit peach-cream ceramic
        "ceramic_trim": (0.165, 0.365, 0.405),      # Dusty turquoise trim
        "accent_hero": (0.820, 0.265, 0.135),       # Vivid desert terracotta-vermilion
        "liquid_body": (0.860, 0.340, 0.110),       # Graphic burnt-coral amber tea
        "liquid_rim": (1.000, 0.885, 0.640),        # Crisp warm peach-gold highlight
        "book_spines": [
            (0.680, 0.265, 0.145),  # Terracotta
            (0.185, 0.385, 0.425),  # Dusty turquoise
            (0.220, 0.115, 0.185),  # Deep plum
            (0.785, 0.560, 0.310),  # Warm peach-ochre
            (0.145, 0.265, 0.255),  # Desert sage-teal
        ],
        "key_light": (1.00, 0.84, 0.62),            # Warm golden-peach sunlight shaft
        "shadow_tint": (0.24, 0.13, 0.25),          # Signature Eyvind Earle deep plum shadow!
        "sky_zenith": (0.185, 0.115, 0.195),        # Plum dusk zenith
        "sky_horizon": (0.96, 0.78, 0.56),          # Luminous peach-gold horizon
        "ink_color": (0.014, 0.006, 0.014),         # Deep plum-charcoal linear ink
        "shadow_floor_srgb": (0.022, 0.012, 0.026),
        "sat_scale": 1.05,
        "white_scale": 0.975,
    },
    "risograph_overprint": {
        "anchor_image": "references/taste_anchors/risograph_overprint.jpg",
        "dominant_wall": (0.068, 0.118, 0.175),     # Risograph Prussian ink-slate
        "secondary_arch": (0.145, 0.205, 0.255),    # Overprinted slate stone arch
        "wood_dark": (0.045, 0.068, 0.105),         # Deep indigo riso ink
        "wood_lit": (0.640, 0.455, 0.195),          # Warm golden-ochre riso vault glow
        "ceramic_body": (0.945, 0.910, 0.815),      # Warm newsprint cream paper
        "ceramic_trim": (0.055, 0.105, 0.185),      # Indigo ink band
        "accent_hero": (0.760, 0.155, 0.115),       # Bold risograph crimson-red awning
        "liquid_body": (0.820, 0.240, 0.085),       # Warm vermilion-amber tea
        "liquid_rim": (1.000, 0.875, 0.540),        # Sunlit ochre paper reserve
        "book_spines": [
            (0.065, 0.125, 0.205),  # Riso indigo
            (0.760, 0.165, 0.120),  # Riso crimson
            (0.680, 0.485, 0.195),  # Riso gold-ochre
            (0.185, 0.245, 0.285),  # Slate gray-blue
            (0.860, 0.780, 0.620),  # Cream paper
        ],
        "key_light": (1.00, 0.86, 0.54),            # Warm golden shopfront lantern light
        "shadow_tint": (0.11, 0.19, 0.30),          # Crisp Prussian-indigo riso shadows
        "sky_zenith": (0.045, 0.085, 0.155),
        "sky_horizon": (0.88, 0.68, 0.38),
        "ink_color": (0.006, 0.010, 0.018),
        "shadow_floor_srgb": (0.016, 0.022, 0.036),
        "sat_scale": 1.04,
        "white_scale": 0.975,
    },
    "wong_kar_wai_rain": {
        "anchor_image": "references/taste_anchors/wong_kar_wai_rain.jpg",
        "dominant_wall": (0.042, 0.145, 0.125),     # Wet Hong Kong tram jade-emerald
        "secondary_arch": (0.085, 0.345, 0.285),    # Rain-streaked fluorescent cyan-mint
        "wood_dark": (0.075, 0.042, 0.028),         # Dark varnished teak tram window frame
        "wood_lit": (0.485, 0.285, 0.085),          # Sodium-vapor amber rain reflection
        "ceramic_body": (0.895, 0.865, 0.765),      # Warm wet neon highlight cream
        "ceramic_trim": (0.065, 0.325, 0.265),      # Jade-teal tram rail trim
        "accent_hero": (0.860, 0.125, 0.095),       # Blurred Hong Kong crimson taillight / neon
        "liquid_body": (0.880, 0.380, 0.065),       # Glowing wet sodium-amber rain streak
        "liquid_rim": (0.580, 0.960, 0.840),        # Mint-emerald neon rim gleam
        "book_spines": [
            (0.055, 0.225, 0.185),  # Neon jade
            (0.840, 0.135, 0.105),  # Crimson taillight
            (0.760, 0.440, 0.085),  # Sodium amber
            (0.115, 0.085, 0.065),  # Wet teak
            (0.145, 0.365, 0.325),  # Fluorescent mint
        ],
        "key_light": (1.00, 0.76, 0.34),            # Warm amber street-lamp glow through rain
        "shadow_tint": (0.05, 0.18, 0.16),          # Signature Wong Kar-Wai emerald shadow
        "sky_zenith": (0.025, 0.065, 0.060),
        "sky_horizon": (0.480, 0.340, 0.140),
        "ink_color": (0.004, 0.010, 0.009),
        "shadow_floor_srgb": (0.010, 0.024, 0.020),
        "sat_scale": 1.05,
        "white_scale": 0.975,
    },
    "sumie_ink_mist": {
        "anchor_image": "references/taste_anchors/sumie_ink_mist.jpg",
        "dominant_wall": (0.885, 0.865, 0.805),     # Warm handmade mulberry rice-paper mist
        "secondary_arch": (0.465, 0.460, 0.435),    # Diluted sumi mountain ink wash
        "wood_dark": (0.085, 0.088, 0.085),         # Rich charcoal sumi pine ink
        "wood_lit": (0.720, 0.700, 0.650),          # Soft warm parchment wash
        "ceramic_body": (0.945, 0.925, 0.865),      # Unpainted rice-paper reserve white
        "ceramic_trim": (0.125, 0.130, 0.125),      # Calligraphic sumi brush stroke
        "accent_hero": (0.840, 0.185, 0.095),       # Single tiny vermilion boat lantern / seal stamp!
        "liquid_body": (0.285, 0.295, 0.285),       # Flowing sumi ink-water wash
        "liquid_rim": (0.955, 0.935, 0.880),        # Pale paper-mist edge
        "book_spines": [
            (0.145, 0.150, 0.145),  # Deep sumi ink
            (0.385, 0.390, 0.375),  # Mid ink wash
            (0.645, 0.635, 0.595),  # Mist wash
            (0.840, 0.195, 0.105),  # Vermilion seal accent (sparingly)
            (0.865, 0.845, 0.785),  # Rice paper
        ],
        "key_light": (0.98, 0.96, 0.90),            # Diffused luminous rice-paper daylight
        "shadow_tint": (0.34, 0.35, 0.34),          # Soft sumi ink-mist shadow
        "sky_zenith": (0.920, 0.905, 0.855),
        "sky_horizon": (0.865, 0.850, 0.800),
        "ink_color": (0.015, 0.016, 0.015),
        "shadow_floor_srgb": (0.025, 0.026, 0.024),
        "sat_scale": 1.03,
        "white_scale": 0.985,
    },
    "monument_valley_escher": {
        "anchor_image": "references/taste_anchors/monument_valley_escher.jpg",
        "dominant_wall": (0.865, 0.655, 0.535),     # Sunlit pastel sandstone peach-blush
        "secondary_arch": (0.185, 0.445, 0.485),    # Crisp architectural teal-cerulean stairs
        "wood_dark": (0.485, 0.315, 0.255),         # Warm terracotta shadow plane
        "wood_lit": (0.925, 0.785, 0.685),          # Soft cream-rose cloud sandstone
        "ceramic_body": (0.955, 0.925, 0.865),      # Sunlit matte chalk-ivory tower
        "ceramic_trim": (0.165, 0.425, 0.465),      # Monument teal balustrade
        "accent_hero": (0.205, 0.505, 0.525),       # Luminous turquoise courtyard pool
        "liquid_body": (0.225, 0.545, 0.565),       # Serene graphic turquoise basin water
        "liquid_rim": (0.965, 0.885, 0.805),        # Soft peach-ivory light lip
        "book_spines": [
            (0.845, 0.615, 0.495),  # Sandstone peach
            (0.185, 0.455, 0.495),  # Monument teal
            (0.935, 0.895, 0.825),  # Chalk ivory
            (0.685, 0.455, 0.365),  # Warm clay
            (0.325, 0.565, 0.585),  # Pool aqua
        ],
        "key_light": (1.00, 0.92, 0.84),            # Soft clean isometric sunlight
        "shadow_tint": (0.46, 0.33, 0.34),          # Soft rose-clay architectural shadow
        "sky_zenith": (0.955, 0.815, 0.725),
        "sky_horizon": (0.975, 0.875, 0.805),
        "ink_color": (0.045, 0.032, 0.035),
        "shadow_floor_srgb": (0.035, 0.025, 0.028),
        "sat_scale": 1.03,
        "white_scale": 0.985,
    },
    "bioluminescent_abyss": {
        "anchor_image": "references/taste_anchors/bioluminescent_abyss.jpg",
        "dominant_wall": (0.018, 0.068, 0.105),     # Deep abyssal ocean teal-navy
        "secondary_arch": (0.045, 0.175, 0.235),    # Luminous cyan-teal water column
        "wood_dark": (0.015, 0.042, 0.072),         # Deep pelagic slate
        "wood_lit": (0.125, 0.285, 0.345),          # Translucent sea-glass rim
        "ceramic_body": (0.760, 0.890, 0.945),      # Translucent opalescent cyan-white
        "ceramic_trim": (0.085, 0.365, 0.465),      # Electric bioluminescent cyan
        "accent_hero": (0.960, 0.680, 0.240),       # Warm glowing amber bioluminescent core
        "liquid_body": (0.180, 0.620, 0.720),       # Glowing translucent aqua-cyan fluid
        "liquid_rim": (1.000, 0.840, 0.480),        # Warm golden internal core gleam
        "book_spines": [
            (0.035, 0.135, 0.205),  # Abyssal navy
            (0.075, 0.275, 0.355),  # Sea-glass cyan
            (0.920, 0.640, 0.220),  # Bioluminescent gold core
            (0.145, 0.345, 0.385),  # Deep aqua
            (0.055, 0.185, 0.265),  # Pelagic blue
        ],
        "key_light": (0.58, 0.88, 0.98),            # Sunlit surface cyan shafts
        "shadow_tint": (0.04, 0.14, 0.22),          # Deep ocean teal shadow
        "sky_zenith": (0.015, 0.060, 0.105),
        "sky_horizon": (0.140, 0.385, 0.465),
        "ink_color": (0.003, 0.008, 0.014),
        "shadow_floor_srgb": (0.008, 0.020, 0.032),
        "sat_scale": 1.05,
        "white_scale": 0.980,
    },
    "stained_glass_jewel": {
        "anchor_image": "references/taste_anchors/stained_glass_jewel.jpg",
        "dominant_wall": (0.135, 0.118, 0.102),     # Carved cathedral limestone shadow
        "secondary_arch": (0.065, 0.225, 0.485),    # Stained-glass cobalt sapphire
        "wood_dark": (0.085, 0.075, 0.068),         # Lead came & dark Gothic stone
        "wood_lit": (0.385, 0.335, 0.245),          # Warm sunlit sandstone ledge
        "ceramic_body": (0.935, 0.895, 0.780),      # Illuminated parchment cream
        "ceramic_trim": (0.085, 0.345, 0.225),      # Stained-glass emerald lead trim
        "accent_hero": (0.760, 0.155, 0.185),       # Stained-glass ruby crimson
        "liquid_body": (0.860, 0.560, 0.085),       # Luminous amber-gold prism beam
        "liquid_rim": (1.000, 0.920, 0.580),        # Sunlight through gold glass
        "book_spines": [
            (0.075, 0.245, 0.520),  # Cobalt sapphire
            (0.740, 0.165, 0.195),  # Ruby rose
            (0.085, 0.365, 0.225),  # Cathedral emerald
            (0.785, 0.585, 0.145),  # Amber gold
            (0.345, 0.175, 0.425),  # Amethyst iris
        ],
        "key_light": (1.00, 0.88, 0.58),            # Warm stained-glass sunbeam
        "shadow_tint": (0.16, 0.16, 0.24),          # Cool cathedral vault shadow
        "sky_zenith": (0.085, 0.195, 0.425),
        "sky_horizon": (0.880, 0.680, 0.285),
        "ink_color": (0.008, 0.008, 0.010),
        "shadow_floor_srgb": (0.015, 0.014, 0.020),
        "sat_scale": 1.05,
        "white_scale": 0.980,
    },
    "aerochrome_crimson": {
        "anchor_image": "references/taste_anchors/aerochrome_crimson.jpg",
        "dominant_wall": (0.385, 0.055, 0.125),     # Infrared Aerochrome deep crimson foliage
        "secondary_arch": (0.685, 0.245, 0.315),    # Luminous coral-rose infrared pines
        "wood_dark": (0.045, 0.032, 0.042),         # Black obsidian mirror lake
        "wood_lit": (0.445, 0.355, 0.315),          # Weathered pale cedar rowboat wood
        "ceramic_body": (0.915, 0.895, 0.885),      # Misty silver-white overcast sky
        "ceramic_trim": (0.585, 0.095, 0.185),      # Deep Aerochrome magenta-crimson band
        "accent_hero": (0.820, 0.165, 0.265),       # Vivid Aerochrome carmine-pink
        "liquid_body": (0.740, 0.115, 0.205),       # Rich ruby-crimson mirror liquid
        "liquid_rim": (0.985, 0.685, 0.720),        # Pale rose mist highlight
        "book_spines": [
            (0.420, 0.065, 0.135),  # Deep Aerochrome crimson
            (0.720, 0.265, 0.335),  # Coral rose
            (0.285, 0.295, 0.315),  # Alpine mist slate
            (0.465, 0.365, 0.315),  # Weathered boat wood
            (0.145, 0.055, 0.085),  # Obsidian wine
        ],
        "key_light": (0.94, 0.92, 0.94),            # Soft crisp overcast silver light
        "shadow_tint": (0.14, 0.05, 0.09),          # Deep wine-obsidian reflection shadow
        "sky_zenith": (0.720, 0.760, 0.785),
        "sky_horizon": (0.885, 0.895, 0.905),
        "ink_color": (0.012, 0.005, 0.008),
        "shadow_floor_srgb": (0.018, 0.008, 0.014),
        "sat_scale": 1.04,
        "white_scale": 0.980,
    },
    "cloisonne_enamel": {
        "anchor_image": "references/taste_anchors/cloisonne_enamel.jpg",
        "dominant_wall": (0.055, 0.135, 0.445),     # Luminous lapis-lazuli enamel sky
        "secondary_arch": (0.065, 0.345, 0.205),    # Rich vitrified malachite pine green
        "wood_dark": (0.045, 0.085, 0.225),         # Deep indigo-lapis water reflection
        "wood_lit": (0.785, 0.625, 0.245),          # Gleaming thin brass-gold cloison wire
        "ceramic_body": (0.915, 0.875, 0.745),      # Warm gilded ivory glaze
        "ceramic_trim": (0.825, 0.665, 0.225),      # Gold-wire outline band
        "accent_hero": (0.840, 0.165, 0.085),       # Vermilion-red shrine lacquer enamel
        "liquid_body": (0.075, 0.245, 0.565),       # Deep luminous cobalt glaze
        "liquid_rim": (0.985, 0.845, 0.385),        # Burnished gold filigree rim
        "book_spines": [
            (0.065, 0.165, 0.485),  # Lapis blue
            (0.075, 0.365, 0.225),  # Malachite emerald
            (0.840, 0.175, 0.095),  # Shrine vermilion
            (0.825, 0.655, 0.235),  # Cloisonne gold
            (0.245, 0.195, 0.425),  # Twilight amethyst
        ],
        "key_light": (1.00, 0.88, 0.56),
        "shadow_tint": (0.10, 0.16, 0.38),
        "sky_zenith": (0.045, 0.115, 0.385),
        "sky_horizon": (0.345, 0.265, 0.465),
        "ink_color": (0.780, 0.620, 0.220),         # Delicate gold-wire cloison line!
        "shadow_floor_srgb": (0.012, 0.018, 0.042),
        "sat_scale": 1.05,
        "white_scale": 0.980,
    },
    "architectural_papercut": {
        "anchor_image": "references/taste_anchors/architectural_papercut.jpg",
        "dominant_wall": (0.905, 0.895, 0.865),     # Crisp archival cotton cardstock white
        "secondary_arch": (0.485, 0.615, 0.745),    # Luminous cool cobalt-blue paper shadow
        "wood_dark": (0.145, 0.265, 0.395),         # Deep recessed Prussian-cobalt shadow
        "wood_lit": (0.965, 0.845, 0.625),          # Warm sunlit golden slit across white paper
        "ceramic_body": (0.955, 0.945, 0.925),      # Pure matte cotton rag paper
        "ceramic_trim": (0.245, 0.385, 0.545),      # Crisp shadow-folded cobalt edge
        "accent_hero": (0.965, 0.725, 0.365),       # Warm golden low-angle sunbeam
        "liquid_body": (0.265, 0.445, 0.625),       # Cool sunlit cobalt reflection
        "liquid_rim": (1.000, 0.925, 0.745),        # Razor sunlit cream paper edge
        "book_spines": [
            (0.925, 0.915, 0.885),  # Cotton cardstock
            (0.525, 0.645, 0.765),  # Cobalt mid-shadow
            (0.225, 0.355, 0.505),  # Deep Prussian fold
            (0.945, 0.785, 0.525),  # Sunlit amber glow
            (0.765, 0.785, 0.805),  # Soft silver-blue paper
        ],
        "key_light": (1.00, 0.84, 0.54),
        "shadow_tint": (0.24, 0.40, 0.58),          # Luminous cobalt shadow bath
        "sky_zenith": (0.285, 0.445, 0.645),
        "sky_horizon": (0.945, 0.885, 0.785),
        "ink_color": (0.045, 0.085, 0.145),
        "shadow_floor_srgb": (0.022, 0.036, 0.056),
        "sat_scale": 1.03,
        "white_scale": 0.985,
    },
    "wet_cyanotype": {
        "anchor_image": "references/taste_anchors/wet_cyanotype.jpg",
        "dominant_wall": (0.045, 0.175, 0.345),     # Deep wet Prussian-blue cyanotype wash
        "secondary_arch": (0.145, 0.365, 0.565),    # Midtone iron-rib cyanotype blue
        "wood_dark": (0.025, 0.105, 0.235),         # Saturated darkroom indigo
        "wood_lit": (0.725, 0.825, 0.885),          # Sun-exposed silver-white rag paper
        "ceramic_body": (0.925, 0.945, 0.955),      # Luminous exposed cotton rag white
        "ceramic_trim": (0.055, 0.205, 0.385),      # Crisp blueprint Prussian-blue line
        "accent_hero": (0.865, 0.915, 0.945),       # Bright sunlit glasshouse rib highlight
        "liquid_body": (0.085, 0.285, 0.485),       # Flowing cyanotype wash
        "liquid_rim": (0.945, 0.965, 0.985),        # Pure white cotton paper reserve
        "book_spines": [
            (0.045, 0.165, 0.325),  # Deep Prussian
            (0.145, 0.345, 0.545),  # Mid cyanotype
            (0.385, 0.585, 0.745),  # Soft cloud blue
            (0.765, 0.855, 0.905),  # Exposed silver-white
            (0.025, 0.115, 0.245),  # Indigo iron
        ],
        "key_light": (0.92, 0.96, 1.00),
        "shadow_tint": (0.06, 0.20, 0.38),
        "sky_zenith": (0.035, 0.135, 0.285),
        "sky_horizon": (0.785, 0.865, 0.915),
        "ink_color": (0.015, 0.065, 0.145),
        "shadow_floor_srgb": (0.010, 0.028, 0.058),
        "sat_scale": 1.04,
        "white_scale": 0.985,
    },
    "dichroic_glass": {
        "anchor_image": "references/taste_anchors/dichroic_glass.jpg",
        "dominant_wall": (0.165, 0.185, 0.195),     # Clean architectural satin slate
        "secondary_arch": (0.145, 0.565, 0.365),    # Luminous refracted dichroic emerald sheet
        "wood_dark": (0.085, 0.095, 0.105),         # Crisp window mullion dark steel
        "wood_lit": (0.885, 0.645, 0.225),          # Projected golden-amber glass sheet
        "ceramic_body": (0.915, 0.915, 0.895),      # Clean sunlit alabaster gallery surface
        "ceramic_trim": (0.645, 0.225, 0.485),      # Refracted dichroic magenta-rose strip
        "accent_hero": (0.185, 0.685, 0.445),       # Vivid emerald light projection
        "liquid_body": (0.785, 0.265, 0.525),       # Iridescent magenta-gold glass reflection
        "liquid_rim": (0.985, 0.845, 0.425),        # Sunlit gold prism edge
        "book_spines": [
            (0.145, 0.585, 0.385),  # Dichroic emerald
            (0.865, 0.625, 0.225),  # Dichroic gold
            (0.685, 0.245, 0.505),  # Dichroic magenta
            (0.225, 0.255, 0.275),  # Architectural slate
            (0.185, 0.465, 0.565),  # Dichroic cyan
        ],
        "key_light": (1.00, 0.92, 0.72),
        "shadow_tint": (0.16, 0.22, 0.26),
        "sky_zenith": (0.185, 0.425, 0.485),
        "sky_horizon": (0.925, 0.765, 0.545),
        "ink_color": (0.012, 0.015, 0.018),
        "shadow_floor_srgb": (0.016, 0.020, 0.024),
        "sat_scale": 1.05,
        "white_scale": 0.980,
    },
    "persian_muqarnas_tilework": {
        "anchor_image": "references/taste_anchors/persian_muqarnas_tilework.jpg",
        "dominant_wall": (0.065, 0.165, 0.365),     # Deep glazed cobalt lapis tile
        "secondary_arch": (0.125, 0.485, 0.505),    # Radiant glazed Persian turquoise
        "wood_dark": (0.045, 0.105, 0.245),         # Shadowed cobalt vault niche
        "wood_lit": (0.845, 0.645, 0.245),          # Sunlit burnished gold tile facet
        "ceramic_body": (0.915, 0.875, 0.765),      # Warm cream mortar & glazed ivory
        "ceramic_trim": (0.105, 0.445, 0.485),      # Crisp turquoise tessellation trim
        "accent_hero": (0.925, 0.725, 0.225),       # Sunlit gold-leaf honeycomb crest
        "liquid_body": (0.085, 0.365, 0.485),       # Luminous glazed turquoise-cobalt
        "liquid_rim": (1.000, 0.885, 0.485),        # Warm diagonal sunbeam highlight
        "book_spines": [
            (0.065, 0.175, 0.385),  # Lapis cobalt
            (0.125, 0.495, 0.515),  # Persian turquoise
            (0.865, 0.665, 0.225),  # Burnished gold
            (0.845, 0.785, 0.665),  # Warm sandstone
            (0.145, 0.325, 0.425),  # Glazed teal
        ],
        "key_light": (1.00, 0.86, 0.54),
        "shadow_tint": (0.09, 0.18, 0.36),
        "sky_zenith": (0.055, 0.145, 0.345),
        "sky_horizon": (0.865, 0.725, 0.485),
        "ink_color": (0.012, 0.022, 0.048),
        "shadow_floor_srgb": (0.012, 0.020, 0.040),
        "sat_scale": 1.05,
        "white_scale": 0.980,
    },
    "backlit_alabaster": {
        "anchor_image": "references/taste_anchors/backlit_alabaster.jpg",
        "dominant_wall": (0.885, 0.785, 0.625),     # Warm sunlit carved travertine-alabaster
        "secondary_arch": (0.145, 0.405, 0.725),    # Vivid saturated cerulean sky aperture
        "wood_dark": (0.445, 0.315, 0.185),         # Warm translucent honey-veined shadow
        "wood_lit": (0.965, 0.725, 0.325),          # Glowing backlit honey-amber alabaster
        "ceramic_body": (0.955, 0.915, 0.825),      # Luminous cream alabaster
        "ceramic_trim": (0.825, 0.565, 0.225),      # Veined amber-gold stone rib
        "accent_hero": (0.985, 0.685, 0.245),       # Radiant backlit honey stone glow
        "liquid_body": (0.925, 0.625, 0.215),       # Translucent warm honey light
        "liquid_rim": (1.000, 0.945, 0.765),        # Pure ivory sunlit stone edge
        "book_spines": [
            (0.925, 0.705, 0.325),  # Backlit honey
            (0.885, 0.825, 0.705),  # Cream alabaster
            (0.145, 0.415, 0.745),  # Cerulean sky
            (0.645, 0.465, 0.265),  # Warm ochre vein
            (0.955, 0.885, 0.765),  # Ivory stone
        ],
        "key_light": (1.00, 0.86, 0.56),
        "shadow_tint": (0.36, 0.32, 0.30),
        "sky_zenith": (0.115, 0.345, 0.685),
        "sky_horizon": (0.445, 0.645, 0.885),
        "ink_color": (0.045, 0.032, 0.020),
        "shadow_floor_srgb": (0.026, 0.020, 0.016),
        "sat_scale": 1.04,
        "white_scale": 0.985,
    },
    "tiffany_artnouveau_glass": {
        "anchor_image": "references/taste_anchors/tiffany_artnouveau_glass.jpg",
        "dominant_wall": (0.145, 0.345, 0.285),     # Patinated Art Nouveau emerald ironwork
        "secondary_arch": (0.165, 0.645, 0.605),    # Opalescent Tiffany peacock-teal glass
        "wood_dark": (0.075, 0.185, 0.155),         # Deep verdigris wrought iron
        "wood_lit": (0.925, 0.765, 0.385),          # Warm backlit amber Tiffany glass
        "ceramic_body": (0.935, 0.905, 0.825),      # Polished sunlit pale marble
        "ceramic_trim": (0.565, 0.345, 0.685),      # Luminous opalescent amethyst-violet glass
        "accent_hero": (0.185, 0.725, 0.645),       # Radiant peacock-turquoise glass pool
        "liquid_body": (0.225, 0.685, 0.625),       # Glowing opalescent teal reflection
        "liquid_rim": (1.000, 0.865, 0.485),        # Warm golden leaded-glass glint
        "book_spines": [
            (0.165, 0.645, 0.605),  # Peacock teal
            (0.925, 0.745, 0.345),  # Opalescent amber
            (0.565, 0.345, 0.685),  # Amethyst violet
            (0.145, 0.365, 0.285),  # Verdigris iron
            (0.885, 0.845, 0.745),  # Pale marble
        ],
        "key_light": (1.00, 0.92, 0.74),
        "shadow_tint": (0.14, 0.26, 0.24),
        "sky_zenith": (0.185, 0.545, 0.565),
        "sky_horizon": (0.945, 0.845, 0.585),
        "ink_color": (0.012, 0.026, 0.022),
        "shadow_floor_srgb": (0.014, 0.024, 0.022),
        "sat_scale": 1.05,
        "white_scale": 0.985,
    },
    "andalusian_lattice_pool": {
        "anchor_image": "references/taste_anchors/andalusian_lattice_pool.jpg",
        "dominant_wall": (0.865, 0.805, 0.705),     # Finely carved warm ivory stucco lace
        "secondary_arch": (0.125, 0.425, 0.425),    # Deep luminous turquoise mosaic pool
        "wood_dark": (0.265, 0.195, 0.145),         # Carved cedar ceiling & warm terracotta
        "wood_lit": (0.945, 0.845, 0.645),          # Lace-filtered warm golden sunlight
        "ceramic_body": (0.935, 0.895, 0.815),      # Sunlit marble column ivory
        "ceramic_trim": (0.145, 0.385, 0.385),      # Glazed zellige teal tile
        "accent_hero": (0.165, 0.505, 0.485),       # Shimmering sunlit turquoise pool
        "liquid_body": (0.145, 0.465, 0.455),       # Tranquil turquoise reflecting water
        "liquid_rim": (1.000, 0.925, 0.745),        # Crisp sun-dappled lattice highlight
        "book_spines": [
            (0.145, 0.445, 0.445),  # Pool turquoise
            (0.865, 0.805, 0.705),  # Carved ivory stucco
            (0.625, 0.405, 0.285),  # Courtyard terracotta
            (0.185, 0.345, 0.205),  # Citrus leaf green
            (0.925, 0.785, 0.485),  # Sunlit lace gold
        ],
        "key_light": (1.00, 0.90, 0.68),
        "shadow_tint": (0.18, 0.26, 0.30),
        "sky_zenith": (0.285, 0.505, 0.745),
        "sky_horizon": (0.925, 0.885, 0.785),
        "ink_color": (0.032, 0.025, 0.020),
        "shadow_floor_srgb": (0.020, 0.022, 0.024),
        "sat_scale": 1.04,
        "white_scale": 0.985,
    },
    "celadon_porcelain_mist": {
        "anchor_image": "references/taste_anchors/celadon_porcelain_mist.jpg",
        "dominant_wall": (0.645, 0.745, 0.685),     # Translucent pale-jade celadon glaze
        "secondary_arch": (0.525, 0.645, 0.605),    # Soft carved celadon filigree shadow
        "wood_dark": (0.245, 0.325, 0.305),         # Deep misty jade-slate water reflection
        "wood_lit": (0.985, 0.825, 0.565),          # Warm backlit peach-gold sunrise glow
        "ceramic_body": (0.785, 0.845, 0.795),      # Paper-thin celadon porcelain white-jade
        "ceramic_trim": (0.445, 0.585, 0.545),      # Delicate celadon rib
        "accent_hero": (1.000, 0.765, 0.425),       # Glowing peach-amber sunrise orb
        "liquid_body": (0.625, 0.685, 0.685),       # Misty mirror-lake peach & jade reflection
        "liquid_rim": (1.000, 0.905, 0.685),        # Backlit golden filigree edge
        "book_spines": [
            (0.645, 0.755, 0.695),  # Pale celadon
            (0.965, 0.785, 0.545),  # Sunrise peach
            (0.565, 0.645, 0.765),  # Misty lavender-blue sky
            (0.425, 0.545, 0.505),  # Deep jade glaze
            (0.885, 0.865, 0.805),  # Porcelain mist
        ],
        "key_light": (1.00, 0.84, 0.58),
        "shadow_tint": (0.34, 0.42, 0.48),
        "sky_zenith": (0.485, 0.585, 0.745),
        "sky_horizon": (0.985, 0.825, 0.645),
        "ink_color": (0.030, 0.042, 0.040),
        "shadow_floor_srgb": (0.022, 0.028, 0.030),
        "sat_scale": 1.04,
        "white_scale": 0.985,
    },
    "murano_glass_caustics": {
        "anchor_image": "references/taste_anchors/murano_glass_caustics.jpg",
        "dominant_wall": (0.865, 0.815, 0.745),     # Luminous pale Venetian marble
        "secondary_arch": (0.285, 0.685, 0.705),    # Translucent blown Murano aquamarine glass
        "wood_dark": (0.425, 0.365, 0.315),         # Warm marble cornice shadow
        "wood_lit": (0.945, 0.745, 0.325),          # Hand-blown golden amber Murano glass
        "ceramic_body": (0.945, 0.915, 0.865),      # Sunlit Venetian limestone
        "ceramic_trim": (0.865, 0.425, 0.445),      # Translucent rose-coral blown glass
        "accent_hero": (0.245, 0.705, 0.725),       # Aquamarine glass refraction caustic
        "liquid_body": (0.885, 0.485, 0.465),       # Shimmering coral-gold glass caustic
        "liquid_rim": (0.985, 0.925, 0.765),        # Crisp glass specular glint
        "book_spines": [
            (0.265, 0.685, 0.705),  # Murano aquamarine
            (0.865, 0.445, 0.465),  # Blown rose-coral
            (0.925, 0.725, 0.305),  # Venetian gold glass
            (0.865, 0.815, 0.745),  # Pale marble
            (0.685, 0.605, 0.525),  # Warm stone
        ],
        "key_light": (1.00, 0.92, 0.76),
        "shadow_tint": (0.38, 0.36, 0.38),
        "sky_zenith": (0.585, 0.745, 0.825),
        "sky_horizon": (0.965, 0.885, 0.765),
        "ink_color": (0.040, 0.032, 0.028),
        "shadow_floor_srgb": (0.024, 0.020, 0.020),
        "sat_scale": 1.04,
        "white_scale": 0.985,
    },
}


def get_art_print_palette(name: str = "graphic_twilight_vermilion") -> dict[str, object]:
    """Return a validated vibrant art-print palette dict (defaults cleanly to graphic_twilight_vermilion)."""
    key = str(name or "graphic_twilight_vermilion").strip()
    if key not in ART_PRINT_PALETTES:
        raise ValueError(f"Unknown art-print palette {key!r}; allowed={sorted(ART_PRINT_PALETTES)}")
    return dict(ART_PRINT_PALETTES[key])


def _build_cold_press_paper_tile(height: int, width: int, *, seed: int = 42) -> np.ndarray:
    """Fast vectorized ($0, ~20ms) cold-press watercolor/woodblock paper & linen tooth field in [-1, +1]."""
    rng = np.random.default_rng(seed)
    # Multi-scale coarse paper dimples + fine linen cross-weave
    sh, sw = max(8, height // 4), max(8, width // 4)
    coarse = rng.standard_normal((sh, sw)).astype(np.float32)
    # Cheap 2x box smooth + nearest-free bilinear resize via numpy repeat/avg
    coarse = np.repeat(np.repeat(coarse, 4, axis=0), 4, axis=1)[:height, :width]
    coarse = 0.25 * (
        coarse
        + np.roll(coarse, 1, axis=0)
        + np.roll(coarse, 1, axis=1)
        + np.roll(np.roll(coarse, 1, axis=0), 1, axis=1)
    )
    fine = rng.standard_normal((height, width)).astype(np.float32)
    # Subtle woven warp/weft linen fiber lines
    yy = np.arange(height, dtype=np.float32)[:, None]
    xx = np.arange(width, dtype=np.float32)[None, :]
    weave = 0.5 * (np.sin(xx * (2.0 * np.pi / 7.0)) * np.sin(yy * (2.0 * np.pi / 7.0)))
    paper = 0.52 * coarse + 0.30 * fine + 0.18 * weave
    std = float(np.std(paper)) or 1.0
    return np.clip(paper / (2.5 * std), -1.0, 1.0).astype(np.float32)


def apply_painted_canvas_finish(
    frames: list[np.ndarray],
    *,
    look: str = "graphic_twilight",
    palette: str = "graphic_twilight_vermilion",
    paper_strength: float = 0.042,
    vignette_strength: float | None = None,
    seed: int = 42,
) -> list[np.ndarray]:
    """Fast (<15ms/frame vectorized) non-dulling cold-press paper-tooth & jewel shadow-floor print finish.

    Preserves vivid highlights & pigment saturation (NEVER crushes blues or turns scenes muddy brown).
    """
    if not frames:
        return frames
    pal = get_art_print_palette(palette)
    preset = LOOK_PRESETS.get(str(look or "graphic_twilight"), LOOK_PRESETS["graphic_twilight"])
    h, w = frames[0].shape[:2]
    paper = _build_cold_press_paper_tile(h, w, seed=seed)[..., None]

    # Gentle radial vignette (computed once for the whole sequence)
    vig_s = float(preset["vignette_strength"]) if vignette_strength is None else float(vignette_strength)
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    r2 = np.clip((xx * xx + yy * yy) * 0.5, 0.0, 1.0)
    vig = (1.0 - vig_s * (r2 ** 1.6))[..., None].astype(np.float32)

    sh_floor = np.array(pal["shadow_floor_srgb"], dtype=np.float32).reshape(1, 1, 3)
    white_scale = float(pal.get("white_scale", preset["white_scale"]))
    sat_scale = float(pal.get("sat_scale", preset["sat_scale"]))
    p_str = float(np.clip(paper_strength, 0.0, 0.15))

    out: list[np.ndarray] = []
    for fr in frames:
        is_u8 = fr.dtype == np.uint8
        rgb = (fr.astype(np.float32) / 255.0) if is_u8 else np.clip(fr.astype(np.float32), 0.0, 1.0)
        # Preserve vibrant saturation around luma axis
        luma = 0.2126 * rgb[..., 0:1] + 0.7152 * rgb[..., 1:2] + 0.0722 * rgb[..., 2:3]
        rgb = np.clip(luma + (rgb - luma) * sat_scale, 0.0, 1.0)
        # Jewel-tinted shadow floor + crisp luminous ceiling (never dulls bright highlights)
        rgb = sh_floor + rgb * (white_scale - sh_floor)
        # Luma-weighted cold-press paper tooth (strongest in midtones & lit paper, quiet in deep shadows)
        tooth_mask = np.clip(0.28 + 0.72 * luma, 0.0, 1.0)
        rgb = rgb * (1.0 + p_str * tooth_mask * paper) * vig
        rgb = np.clip(rgb, 0.0, 1.0)
        if is_u8:
            out.append(np.clip(rgb * 255.0, 0.0, 255.0).round().astype(np.uint8))
        else:
            out.append(rgb.astype(np.float32))
    return out


def make_reference_comparison_strip(
    render_paths: list[str | object],
    palette: str,
    out_png: str | object,
    *,
    labels: list[str] | None = None,
    tile_h: int = 800,
) -> str:
    """Mechanically stitch Target Taste Anchor (`references/taste_anchors/<palette>.jpg`) directly beside our render(s).

    Prevents post-compaction drift by forcing side-by-side visual grading against the user's actual target art.
    """
    from pathlib import Path
    from PIL import Image, ImageDraw

    pal = get_art_print_palette(palette)
    repo_root = Path(__file__).resolve().parent.parent
    anchor_p = repo_root / str(pal["anchor_image"])
    panels: list[tuple[str, Path]] = []
    if anchor_p.is_file():
        panels.append((f"TARGET ANCHOR ({palette})", anchor_p))
    for i, rp in enumerate(render_paths):
        lbl = labels[i] if (labels and i < len(labels)) else f"Render {i + 1}"
        panels.append((lbl, Path(str(rp))))
    if not panels:
        raise ValueError("No images available to build reference comparison strip")

    resized: list[tuple[str, Image.Image]] = []
    for lbl, p in panels:
        im = Image.open(p).convert("RGB")
        tw = max(64, int(round(im.width * (tile_h / float(im.height)))))
        resized.append((lbl, im.resize((tw, tile_h), Image.Resampling.LANCZOS)))

    pad, hdr = 18, 38
    total_w = pad + sum(im.width + pad for _, im in resized)
    total_h = pad + hdr + tile_h + pad
    sheet = Image.new("RGB", (total_w, total_h), (18, 20, 26))
    draw = ImageDraw.Draw(sheet)
    x = pad
    for idx, (lbl, im) in enumerate(resized):
        col = (245, 224, 168) if idx == 0 else (180, 222, 245)
        draw.text((x, pad + 10), lbl, fill=col)
        sheet.paste(im, (x, pad + hdr))
        x += im.width + pad

    out_path = Path(str(out_png))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    return str(out_path)

