"""Build, apply, and validate the 3-theme ACCIONA DCS system for Programme-Review.

Generates three byte-deterministic, UTF-8 (no BOM), LF-terminated Power BI Report
Theme JSON files for 1-click `View -> Themes -> Browse for themes` switching across
all 21 report pages (1920x1080):

  1. Themes/Contract_Theme.json     (ACCIONA DCS - Contract    | Crimson #D12330)
  2. Themes/Target_Theme.json       (ACCIONA DCS - Target      | Slate-900 #0F172A)
  3. Themes/Development_Theme.json  (ACCIONA DCS - Development | Amber-Gold #F59E0B / #D97706 / #B45309)

Each theme embeds a crisp 1920x1080 opaque 8-bit indexed PNG (#FAFAFA canvas,
4px top accent bar, 4x supersampled capsule Mode Pill at (1710, 45, 192x20)) in
`visualStyles.page.*.background[0].image` (transparency: 0, scaling: "Fill") so
swapping themes atomically flips BOTH the report's primary accent palette AND
the Programme Mode legend with zero semantic-model edits and zero extra visuals.

Usage:
  python scripts/build_pr_themes.py                        # Generate all 3 themes & validate
  python scripts/build_pr_themes.py --apply contract       # Generate & install Contract theme in report.json
  python scripts/build_pr_themes.py --apply target         # Generate & install Target theme in report.json
  python scripts/build_pr_themes.py --apply development    # Generate & install Development theme in report.json
  python scripts/build_pr_themes.py --check                # Read-only validation (schema, PNG, WCAG, wiring)
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True

PROJECT_ROOT = Path(__file__).resolve().parent.parent
THEMES_DIR = PROJECT_ROOT / "Themes"
REPORT_DIR = PROJECT_ROOT / "Project Review - Programme (datalake).Report"
REGISTERED_RESOURCES_DIR = REPORT_DIR / "StaticResources" / "RegisteredResources"
REPORT_JSON_PATH = REPORT_DIR / "definition" / "report.json"
CUSTOM_VISUALS_DIR = REPORT_DIR / "CustomVisuals"

SCHEMA_VERSION = "2.159"
SCHEMA_FILENAME = f"reportThemeSchema-{SCHEMA_VERSION}.json"
SCHEMA_URL = (
    "https://raw.githubusercontent.com/microsoft/powerbi-desktop-samples/main/"
    f"Report%20Theme%20JSON%20Schema/{SCHEMA_FILENAME}"
)

LOGO_FILENAME = "ACCIONA_Logo.png"
ORPHAN_CUSTOM_VISUAL = "timelineOfEvents1E8747A536B74AB586FADD94AE72B347"
LEGACY_SWITCH_SCRIPT = PROJECT_ROOT / "scripts" / "switch_theme.js"
LEGACY_REG_ORPHANS: tuple[str, ...] = (
    "Contract.png",
    "Target.png",
    "Contract_Theme.json",
    "Target_Theme.json",
    "Contract_Theme32403823944141485.json",
)

# ---------------------------------------------------------------------------
# Shared ACCIONA DCS Editorial Surfaces, Typography & Fixed Semantic Palette
# ---------------------------------------------------------------------------
FONT_DIN = "DIN"
FONT_SEGOE = "Segoe UI"
FONT_SEGOE_SEMIBOLD = (
    "'Segoe UI Semibold', wf_segoe-ui_semibold, helvetica, arial, sans-serif"
)
BOLD_TTF_CANDIDATES: tuple[Path, ...] = (
    Path(r"C:\Windows\Fonts\segoeuib.ttf"),
    Path(r"C:\Windows\Fonts\arialbd.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
)

BASE_COLORS: dict[str, str] = {
    "crimson": "#D12330",
    "crimson_dark": "#B91C1C",
    "soft_crimson": "#FCE8EA",
    "petrol_teal": "#1F4E5F",
    "deep_teal": "#264653",
    "slate": "#334155",
    "dark_text": "#252423",
    "dark_axis": "#111827",
    "dark_nav": "#0F172A",
    "muted": "#595959",
    "muted_slate": "#64748B",
    "slate_light": "#94A3B8",
    "sand": "#E0A96D",
    "amber": "#D97706",
    "emerald": "#15803D",
    "neutral": "#EDF0F4",
    "neutral_hover": "#E2E8F0",
    "row_subtle": "#F8FAFC",
    "canvas_bg": "#FAFAFA",
    "card_bg": "#FFFFFF",
    "border": "#DCDCDC",
    "border_light": "#E5E7EB",
    "border_nav": "#CBD5E1",
    "white": "#FFFFFF",
    "black": "#000000",
}

# dataColors[1..9] stay 100% identical across all 3 modes so multi-series charts remain harmonious.
SHARED_DATA_COLORS_TAIL: list[str] = [
    BASE_COLORS["petrol_teal"],   # 1: #1F4E5F Petrol Teal
    BASE_COLORS["sand"],          # 2: #E0A96D Warm Sand
    BASE_COLORS["slate"],         # 3: #334155 Slate
    BASE_COLORS["emerald"],       # 4: #15803D Emerald
    BASE_COLORS["amber"],         # 5: #D97706 Amber
    BASE_COLORS["deep_teal"],     # 6: #264653 Deep Teal
    BASE_COLORS["muted_slate"],   # 7: #64748B Muted Slate
    BASE_COLORS["slate_light"],   # 8: #94A3B8 Light Slate
    BASE_COLORS["crimson_dark"],  # 9: #B91C1C Deep Crimson
]

CHROME_RESET_VISUALS: tuple[str, ...] = (
    "shape",
    "basicShape",
    "image",
    "textbox",
    "actionButton",
    "pageNavigator",
    "bookmarkNavigator",
    "slicer",
    "listSlicer",
    "textSlicer",
)

# Canvas & Mode Pill Geometry (exact 1:1 1920x1080)
CANVAS_W = 1920
CANVAS_H = 1080
TOP_BAR_H = 4
PILL_X = 1710
PILL_Y = 45
PILL_W = 192
PILL_H = 20
PILL_RADIUS = 10
PILL_FONT_PX = 11.5
PILL_MIN_PAD_X = 8.0
PILL_SUPERSAMPLE = 4

# ---------------------------------------------------------------------------
# 3-Mode Theme Token Definitions
# ---------------------------------------------------------------------------
THEME_MODES: dict[str, dict[str, Any]] = {
    "contract": {
        "name": "ACCIONA DCS - Contract",
        "standalone_filename": "Contract_Theme.json",
        "registered_filename": "ACCIONA_DCS_Contract_Theme.json",
        "bg_image_name": "ACCIONA_DCS_Contract_Bg.png",
        "data_color_0": "#D12330",
        "table_accent": "#D12330",
        "title_ink": "#D12330",
        "accent_bar": "#D12330",
        "active_fill": "#D12330",
        "active_text": "#FFFFFF",
        "active_border": "#D12330",
        "soft_tint": "#FCE8EA",
        "png_top_bar": "#D12330",
        "png_pill_fill": "#D12330",
        "png_pill_border": None,
        "png_pill_text": "#FFFFFF",
        "png_pill_label": "CONTRACT PROGRAMME",
    },
    "target": {
        "name": "ACCIONA DCS - Target",
        "standalone_filename": "Target_Theme.json",
        "registered_filename": "ACCIONA_DCS_Target_Theme.json",
        "bg_image_name": "ACCIONA_DCS_Target_Bg.png",
        "data_color_0": "#0F172A",
        "table_accent": "#0F172A",
        "title_ink": "#0F172A",
        "accent_bar": "#0F172A",
        "active_fill": "#0F172A",
        "active_text": "#FFFFFF",
        "active_border": "#0F172A",
        "soft_tint": "#E2E8F0",
        "png_top_bar": "#0F172A",
        "png_pill_fill": "#0F172A",
        "png_pill_border": None,
        "png_pill_text": "#FFFFFF",
        "png_pill_label": "TARGET PROGRAMME",
    },
    "development": {
        "name": "ACCIONA DCS - Development",
        "standalone_filename": "Development_Theme.json",
        "registered_filename": "ACCIONA_DCS_Development_Theme.json",
        "bg_image_name": "ACCIONA_DCS_Development_Bg.png",
        "data_color_0": "#D97706",
        "table_accent": "#D97706",
        "title_ink": "#B45309",
        "accent_bar": "#D97706",
        "active_fill": "#F59E0B",
        "active_text": "#111827",
        "active_border": "#D97706",
        "soft_tint": "#FEF3C7",
        "png_top_bar": "#F59E0B",
        "png_pill_fill": "#F59E0B",
        "png_pill_border": "#D97706",
        "png_pill_text": "#111827",
        "png_pill_label": "DEVELOPMENT PROGRAMME",
    },
}

REGISTERED_TO_MODE: dict[str, str] = {
    cfg["registered_filename"]: mode for mode, cfg in THEME_MODES.items()
}


# ---------------------------------------------------------------------------
# Color & WCAG 2.1 Contrast Utilities
# ---------------------------------------------------------------------------
def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    hx = hex_color.lstrip("#")
    return (int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16))


def relative_luminance(hex_color: str) -> float:
    r, g, b = (c / 255.0 for c in hex_to_rgb(hex_color))

    def _lin(ch: float) -> float:
        return ch / 12.92 if ch <= 0.03928 else ((ch + 0.055) / 1.055) ** 2.4

    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(hex_a: str, hex_b: str) -> float:
    la, lb = relative_luminance(hex_a), relative_luminance(hex_b)
    hi, lo = (la, lb) if la >= lb else (lb, la)
    return (hi + 0.05) / (lo + 0.05)


def solid(hex_color: str) -> dict[str, Any]:
    return {"solid": {"color": hex_color}}


# ---------------------------------------------------------------------------
# Crisp 1920x1080 Opaque 8-bit Indexed PNG Synthesizer (Zero Color Drift)
# ---------------------------------------------------------------------------
def _resolve_bold_font_path() -> Path:
    for candidate in BOLD_TTF_CANDIDATES:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(
        f"No bold TrueType font found among: {[str(p) for p in BOLD_TTF_CANDIDATES]}"
    )


def build_background_png(mode: str) -> tuple[bytes, dict[str, float]]:
    """Synthesize a deterministic 1920x1080 opaque indexed PNG with 4x supersampled Mode Pill."""
    cfg = THEME_MODES[mode]
    canvas_rgb = hex_to_rgb(BASE_COLORS["canvas_bg"])
    top_rgb = hex_to_rgb(cfg["png_top_bar"])
    fill_rgb = hex_to_rgb(cfg["png_pill_fill"])
    text_rgb = hex_to_rgb(cfg["png_pill_text"])
    border_rgb = hex_to_rgb(cfg["png_pill_border"]) if cfg["png_pill_border"] else None

    ss = PILL_SUPERSAMPLE
    pad = 2
    cw, ch = PILL_W + 2 * pad, PILL_H + 2 * pad

    hi = Image.new("RGB", (cw * ss, ch * ss), canvas_rgb)
    draw = ImageDraw.Draw(hi)
    x0, y0 = pad * ss, pad * ss
    x1, y1 = (pad + PILL_W) * ss - 1, (pad + PILL_H) * ss - 1
    draw.rounded_rectangle(
        [x0, y0, x1, y1],
        radius=PILL_RADIUS * ss,
        fill=fill_rgb,
        outline=border_rgb,
        width=(1 * ss) if border_rgb else 0,
    )

    font = ImageFont.truetype(str(_resolve_bold_font_path()), int(round(PILL_FONT_PX * ss)))
    label = cfg["png_pill_label"]
    bbox = draw.textbbox((0, 0), label, font=font)
    tw_hi = bbox[2] - bbox[0]
    th_hi = bbox[3] - bbox[1]
    tx = x0 + ((x1 - x0 + 1) - tw_hi) / 2.0 - bbox[0]
    ty = y0 + ((y1 - y0 + 1) - th_hi) / 2.0 - bbox[1]
    draw.text((tx, ty), label, font=font, fill=text_rgb)

    # BOX downsampling averages exact 4x4 subpixel blocks: zero Lanczos ringing & exact interior RGBs.
    pill_rgb = hi.resize((cw, ch), Image.Resampling.BOX)
    pixels = list(pill_rgb.getdata())

    # Pin required exact solid colors first so palette indices 0..4 are guaranteed drift-free.
    pinned: list[tuple[int, int, int]] = [canvas_rgb, top_rgb, fill_rgb, text_rgb]
    if border_rgb and border_rgb not in pinned:
        pinned.append(border_rgb)

    unique_colors = sorted(set(pixels))
    if len(set(pinned) | set(unique_colors)) <= 256:
        # 100% lossless exact palette for the pill crop!
        palette_colors = list(pinned)
        for col in unique_colors:
            if col not in palette_colors:
                palette_colors.append(col)
    else:
        q_pill = pill_rgb.quantize(
            colors=max(16, 256 - len(pinned)),
            method=Image.Quantize.MEDIANCUT,
            dither=Image.Dither.NONE,
        )
        raw_pal = q_pill.getpalette()[: (256 - len(pinned)) * 3]
        palette_colors = list(pinned)
        for i in range(0, len(raw_pal), 3):
            col = (raw_pal[i], raw_pal[i + 1], raw_pal[i + 2])
            if col not in palette_colors:
                palette_colors.append(col)
        palette_colors = palette_colors[:256]

    color_to_idx: dict[tuple[int, int, int], int] = {
        col: idx for idx, col in enumerate(palette_colors)
    }

    # Exact nearest-RGB mapping (avoids Pillow's lossy 5-bit octree cache in quantize(palette=...))
    mapped_indices: list[int] = []
    nearest_cache: dict[tuple[int, int, int], int] = dict(color_to_idx)
    for px in pixels:
        idx = nearest_cache.get(px)
        if idx is None:
            pr, pg, pb = px
            best_idx = 0
            best_dist = 1 << 30
            for ci, (cr, cg, cb) in enumerate(palette_colors):
                d = (pr - cr) ** 2 + (pg - cg) ** 2 + (pb - cb) ** 2
                if d < best_dist:
                    best_dist = d
                    best_idx = ci
            nearest_cache[px] = best_idx
            idx = best_idx
        mapped_indices.append(idx)

    flat_palette: list[int] = []
    for col in palette_colors:
        flat_palette.extend(col)
    flat_palette.extend([0, 0, 0] * (256 - len(palette_colors)))

    pill_p = Image.new("P", (cw, ch))
    pill_p.putpalette(flat_palette)
    pill_p.putdata(mapped_indices)

    full = Image.new("P", (CANVAS_W, CANVAS_H), 0)  # index 0 = exact #FAFAFA
    full.putpalette(flat_palette)
    full.paste(Image.new("P", (CANVAS_W, TOP_BAR_H), 1), (0, 0))  # index 1 = exact top bar
    full.paste(pill_p, (PILL_X - pad, PILL_Y - pad))

    buf = io.BytesIO()
    full.save(buf, format="PNG", optimize=True, compress_level=9)
    metrics = {
        "text_w": tw_hi / ss,
        "text_h": th_hi / ss,
        "pad_x": (PILL_W - tw_hi / ss) / 2.0,
        "palette_size": float(len(palette_colors)),
    }
    return buf.getvalue(), metrics


# ---------------------------------------------------------------------------
# ACCIONA DCS Report Theme JSON Builder
# ---------------------------------------------------------------------------
def _subtle_drop_shadow() -> dict[str, Any]:
    return {
        "show": True,
        "preset": "Custom",
        "position": "Outer",
        "color": solid(BASE_COLORS["black"]),
        "transparency": 95,
        "shadowSpread": 3,
        "shadowBlur": 10,
        "angle": 90,
        "shadowDistance": 10,
    }


def _chrome_container_reset(
    *,
    keep_layer_order: bool = False,
    lock_aspect: bool = False,
) -> dict[str, Any]:
    block: dict[str, Any] = {
        "background": [{"show": False}],
        "border": [{"show": False}],
        "dropShadow": [{"show": False}],
        "title": [{"show": False}],
        "subTitle": [{"show": False}],
        "padding": [{"top": 0, "bottom": 0, "left": 0, "right": 0}],
        "visualHeader": [{"show": False}],
    }
    if keep_layer_order:
        block["general"] = [{"keepLayerOrder": True}]
    if lock_aspect:
        block["lockAspect"] = [{"show": True}]
    return block


def _bar_or_column_style() -> dict[str, Any]:
    return {
        "general": [{"responsive": True}],
        "categoryAxis": [{"gridlineShow": False, "innerPadding": 40}],
        "valueAxis": [
            {
                "gridlineStyle": "dotted",
                "gridlineColor": solid(BASE_COLORS["border_light"]),
            }
        ],
        "legend": [
            {
                "show": True,
                "position": "TopCenter",
                "showTitle": False,
                "showGradientLegend": False,
                "fontFamily": FONT_SEGOE,
                "fontSize": 10,
                "labelColor": solid(BASE_COLORS["dark_text"]),
            }
        ],
        "labels": [
            {
                "show": False,
                "fontFamily": FONT_SEGOE_SEMIBOLD,
                "fontSize": 9.5,
                "color": solid(BASE_COLORS["dark_text"]),
                "enableBackground": False,
            }
        ],
    }


def _line_or_combo_style(*, is_area: bool = False) -> dict[str, Any]:
    line_props: dict[str, Any] = {
        "strokeWidth": 2.5,
        "lineChartType": "smooth",
        "showMarker": True,
        "markerSize": 3,
    }
    if not is_area:
        line_props["areaShow"] = False
    return {
        "general": [{"responsive": True}],
        "categoryAxis": [{"gridlineShow": False}],
        "valueAxis": [
            {
                "gridlineStyle": "dotted",
                "gridlineColor": solid(BASE_COLORS["border_light"]),
            }
        ],
        "legend": [
            {
                "show": True,
                "position": "TopCenter",
                "showTitle": False,
                "fontFamily": FONT_SEGOE,
                "fontSize": 10,
                "labelColor": solid(BASE_COLORS["dark_text"]),
            }
        ],
        "labels": [
            {
                "show": False,
                "fontFamily": FONT_SEGOE_SEMIBOLD,
                "fontSize": 9.5,
                "color": solid(BASE_COLORS["dark_text"]),
                "enableBackground": False,
            }
        ],
        "lineStyles": [line_props],
    }


def _navigator_style(cfg: dict[str, Any]) -> dict[str, Any]:
    """Theme-driven styling for pageNavigator & bookmarkNavigator.

    Removing per-visual fill/outline/text overrides lets 1-click Browse-for-themes
    atomically swap BOTH active fill AND contrasting text color (e.g. white on
    Crimson/Slate-900, dark #111827 on Development Amber-Gold #F59E0B).
    """
    style = _chrome_container_reset()
    style.update(
        {
            "layout": [{"orientation": 2, "cellPadding": 6}],
            "shape": [
                {
                    "$id": "default",
                    "tileShape": "rectangle",
                    "roundEdge": 8,
                }
            ],
            "fill": [
                {"show": True},
                {
                    "$id": "default",
                    "fillColor": solid(BASE_COLORS["neutral"]),
                    "transparency": 0,
                },
                {
                    "$id": "hover",
                    "fillColor": solid(BASE_COLORS["neutral_hover"]),
                    "transparency": 0,
                },
                {
                    "$id": "press",
                    "fillColor": solid(cfg["active_fill"]),
                    "transparency": 0,
                },
                {
                    "$id": "selected",
                    "fillColor": solid(cfg["active_fill"]),
                    "transparency": 0,
                },
            ],
            "outline": [
                {"show": True},
                {
                    "$id": "default",
                    "lineColor": solid(BASE_COLORS["border_nav"]),
                    "weight": 1,
                    "transparency": 0,
                },
                {
                    "$id": "hover",
                    "lineColor": solid(BASE_COLORS["slate_light"]),
                    "weight": 1,
                    "transparency": 0,
                },
                {
                    "$id": "press",
                    "lineColor": solid(cfg["active_border"]),
                    "weight": 1,
                    "transparency": 0,
                },
                {
                    "$id": "selected",
                    "lineColor": solid(cfg["active_border"]),
                    "weight": 1,
                    "transparency": 0,
                },
            ],
            "text": [
                {
                    "$id": "default",
                    "fontFamily": FONT_SEGOE_SEMIBOLD,
                    "fontSize": 10.5,
                    "fontColor": solid(BASE_COLORS["slate"]),
                },
                {
                    "$id": "hover",
                    "fontColor": solid(BASE_COLORS["dark_text"]),
                },
                {
                    "$id": "press",
                    "fontColor": solid(cfg["active_text"]),
                    "bold": True,
                },
                {
                    "$id": "selected",
                    "fontColor": solid(cfg["active_text"]),
                    "bold": True,
                },
            ],
        }
    )
    return style


def build_theme(mode: str) -> tuple[dict[str, Any], bytes, dict[str, float]]:
    """Construct the complete reportThemeSchema-2.159 compliant theme dict for `mode`."""
    if mode not in THEME_MODES:
        raise ValueError(f"Unknown theme mode {mode!r}; expected one of {list(THEME_MODES)}.")

    cfg = THEME_MODES[mode]
    png_bytes, png_metrics = build_background_png(mode)
    b64_png = base64.b64encode(png_bytes).decode("ascii")
    data_colors = [cfg["data_color_0"], *SHARED_DATA_COLORS_TAIL]

    table_common: dict[str, Any] = {
        "stylePreset": [{"name": "Minimal"}],
        "grid": [
            {
                "gridVertical": False,
                "gridHorizontal": True,
                "gridHorizontalColor": solid(BASE_COLORS["border_light"]),
                "gridHorizontalWeight": 1,
                "rowPadding": 4,
                "outlineColor": solid(cfg["table_accent"]),
                "outlineWeight": 2,
            }
        ],
        "columnHeaders": [
            {
                "bold": True,
                "fontFamily": FONT_SEGOE_SEMIBOLD,
                "fontSize": 11,
                "fontColor": solid(BASE_COLORS["dark_text"]),
                "backColor": solid(BASE_COLORS["canvas_bg"]),
                "wordWrap": True,
                "alignment": "Left",
            }
        ],
        "values": [
            {
                "fontFamily": FONT_SEGOE,
                "fontSize": 10.5,
                "fontColorPrimary": solid(BASE_COLORS["dark_text"]),
                "fontColorSecondary": solid(BASE_COLORS["dark_text"]),
                "backColorPrimary": solid(BASE_COLORS["white"]),
                "backColorSecondary": solid(BASE_COLORS["row_subtle"]),
                "wordWrap": True,
            }
        ],
        "total": [
            {
                "bold": True,
                "fontFamily": FONT_SEGOE_SEMIBOLD,
                "fontSize": 10.5,
                "fontColor": solid(BASE_COLORS["dark_text"]),
                "backColor": solid(BASE_COLORS["neutral"]),
            }
        ],
    }

    pivot_style = json.loads(json.dumps(table_common))
    pivot_style["rowHeaders"] = [
        {
            "showExpandCollapseButtons": True,
            "fontFamily": FONT_SEGOE_SEMIBOLD,
            "fontSize": 10.5,
            "fontColor": solid(BASE_COLORS["dark_text"]),
            "backColor": solid(BASE_COLORS["white"]),
        }
    ]
    pivot_style["subTotals"] = [
        {
            "fontColor": solid(BASE_COLORS["dark_text"]),
            "backColor": solid(BASE_COLORS["row_subtle"]),
        }
    ]

    slicer_style = _chrome_container_reset()
    slicer_style.update(
        {
            "general": [
                {
                    "responsive": True,
                    "outlineColor": solid(BASE_COLORS["border"]),
                }
            ],
            "header": [
                {
                    "fontFamily": FONT_SEGOE_SEMIBOLD,
                    "textSize": 10.5,
                    "fontColor": solid(BASE_COLORS["dark_text"]),
                }
            ],
            "items": [
                {
                    "fontFamily": FONT_SEGOE_SEMIBOLD,
                    "textSize": 10.5,
                    "fontColor": solid(BASE_COLORS["dark_text"]),
                    "padding": 4,
                    "accessibilityContrastProperties": True,
                }
            ],
            "dropdown": [
                {
                    "borderColor": solid(BASE_COLORS["border_nav"]),
                    "borderRadius": 6,
                }
            ],
            "date": [{"hideDatePickerButton": False}],
            "slider": [{"color": solid(cfg["accent_bar"])}],
        }
    )

    list_slicer_style = _chrome_container_reset()
    list_slicer_style.update(
        {
            "layout": [{"showFixedSize": True}],
            "value": [
                {
                    "$id": "default",
                    "fontFamily": FONT_SEGOE_SEMIBOLD,
                    "fontSize": 10.5,
                    "fontColor": solid(BASE_COLORS["dark_text"]),
                }
            ],
            "selectionBox": [{"borderColor": solid(BASE_COLORS["border_light"])}],
        }
    )

    text_slicer_style = _chrome_container_reset()
    text_slicer_style.update(
        {
            "inputText": [
                {
                    "backShow": True,
                    "backColor": solid(cfg["soft_tint"]),
                    "backTransparency": 0,
                    "pillCornerRadius": 6,
                    "dismissSize": 10,
                    "dismissColor": solid(BASE_COLORS["dark_text"]),
                    "borderShow": True,
                    "borderColor": solid(BASE_COLORS["border_nav"]),
                    "borderWidth": 1,
                    "fontColor": solid(BASE_COLORS["dark_text"]),
                    "fontSize": 10.5,
                }
            ],
            "filterOperator": [{"backShow": False}],
        }
    )

    action_button_style = _chrome_container_reset()
    action_button_style.update(
        {
            "shape": [
                {
                    "$id": "default",
                    "tileShape": "rectangle",
                    "roundEdge": 8,
                }
            ],
            "fill": [
                {"show": True},
                {
                    "$id": "default",
                    "fillColor": solid(BASE_COLORS["white"]),
                    "transparency": 0,
                },
                {
                    "$id": "hover",
                    "fillColor": solid(BASE_COLORS["neutral_hover"]),
                    "transparency": 0,
                },
                {
                    "$id": "press",
                    "fillColor": solid(cfg["active_fill"]),
                    "transparency": 0,
                },
                {
                    "$id": "selected",
                    "fillColor": solid(cfg["active_fill"]),
                    "transparency": 0,
                },
                {
                    "$id": "disabled",
                    "fillColor": solid(BASE_COLORS["neutral"]),
                    "transparency": 0,
                },
            ],
            "outline": [
                {"show": True},
                {
                    "$id": "default",
                    "lineColor": solid(BASE_COLORS["border_nav"]),
                    "weight": 1,
                },
                {
                    "$id": "hover",
                    "lineColor": solid(BASE_COLORS["slate_light"]),
                    "weight": 1,
                },
                {
                    "$id": "press",
                    "lineColor": solid(cfg["active_border"]),
                    "weight": 1,
                },
                {
                    "$id": "selected",
                    "lineColor": solid(cfg["active_border"]),
                    "weight": 1,
                },
            ],
            "text": [
                {
                    "$id": "default",
                    "fontFamily": FONT_SEGOE_SEMIBOLD,
                    "fontSize": 11,
                    "fontColor": solid(BASE_COLORS["dark_nav"]),
                    "horizontalAlignment": "center",
                },
                {
                    "$id": "hover",
                    "fontColor": solid(BASE_COLORS["dark_nav"]),
                },
                {
                    "$id": "press",
                    "fontColor": solid(cfg["active_text"]),
                    "bold": True,
                },
                {
                    "$id": "selected",
                    "fontColor": solid(cfg["active_text"]),
                    "bold": True,
                },
                {
                    "$id": "disabled",
                    "fontColor": solid(BASE_COLORS["slate_light"]),
                },
            ],
            "icon": [
                {
                    "$id": "default",
                    "lineColor": solid(cfg["title_ink"]),
                    "lineWeight": 2,
                },
                {
                    "$id": "disabled",
                    "lineColor": solid(BASE_COLORS["slate_light"]),
                },
            ],
        }
    )

    # Top-level "$schema" intentionally omitted for Power BI Desktop Browse-for-themes compatibility.
    theme: dict[str, Any] = {
        "name": cfg["name"],
        "dataColors": data_colors,
        "foreground": BASE_COLORS["dark_text"],
        "foregroundNeutralSecondary": BASE_COLORS["muted"],
        "foregroundNeutralTertiary": BASE_COLORS["muted_slate"],
        "background": BASE_COLORS["card_bg"],
        "backgroundLight": BASE_COLORS["canvas_bg"],
        "backgroundNeutral": BASE_COLORS["neutral"],
        "tableAccent": cfg["table_accent"],
        "good": BASE_COLORS["emerald"],
        "neutral": BASE_COLORS["amber"],
        "bad": BASE_COLORS["crimson"],
        "maximum": BASE_COLORS["crimson"],
        "center": BASE_COLORS["sand"],
        "minimum": BASE_COLORS["soft_crimson"],
        "null": BASE_COLORS["slate_light"],
        "hyperlink": BASE_COLORS["petrol_teal"],
        "visitedHyperlink": BASE_COLORS["deep_teal"],
        "textClasses": {
            "callout": {
                "fontSize": 28,
                "fontFace": FONT_DIN,
                "color": cfg["title_ink"],
            },
            "title": {
                "fontSize": 13,
                "fontFace": "Segoe UI Semibold",
                "color": cfg["title_ink"],
            },
            "header": {
                "fontSize": 11,
                "fontFace": "Segoe UI Semibold",
                "color": BASE_COLORS["dark_text"],
            },
            "label": {
                "fontSize": 10,
                "fontFace": FONT_SEGOE,
                "color": BASE_COLORS["dark_text"],
            },
        },
        "visualStyles": {
            "*": {
                "*": {
                    "*": [{"wordWrap": True}],
                    "background": [
                        {
                            "show": True,
                            "color": solid(BASE_COLORS["card_bg"]),
                            "transparency": 0,
                        }
                    ],
                    "border": [
                        {
                            "show": True,
                            "color": solid(BASE_COLORS["border"]),
                            "radius": 12,
                            "width": 1,
                        }
                    ],
                    "dropShadow": [_subtle_drop_shadow()],
                    "padding": [
                        {
                            "top": 12,
                            "bottom": 10,
                            "left": 14,
                            "right": 14,
                        }
                    ],
                    "title": [
                        {
                            "show": True,
                            "titleWrap": True,
                            "fontFamily": FONT_SEGOE_SEMIBOLD,
                            "fontSize": 13,
                            "fontColor": solid(cfg["title_ink"]),
                            "alignment": "left",
                        }
                    ],
                    "subTitle": [
                        {
                            "show": False,
                            "titleWrap": True,
                            "fontFamily": FONT_SEGOE,
                            "fontSize": 9.5,
                            "fontColor": solid(BASE_COLORS["muted"]),
                            "alignment": "left",
                        }
                    ],
                    "visualHeader": [
                        {
                            "show": True,
                            "background": solid(BASE_COLORS["white"]),
                            "border": solid(BASE_COLORS["border"]),
                            "foreground": solid(BASE_COLORS["muted"]),
                            "transparency": 0,
                        }
                    ],
                    "categoryAxis": [
                        {
                            "showAxisTitle": False,
                            "concatenateLabels": False,
                            "fontFamily": FONT_SEGOE_SEMIBOLD,
                            "fontSize": 10,
                            "labelColor": solid(BASE_COLORS["dark_axis"]),
                            "titleFontSize": 10.5,
                            "gridlineStyle": "dotted",
                            "gridlineColor": solid(BASE_COLORS["border_light"]),
                        }
                    ],
                    "valueAxis": [
                        {
                            "showAxisTitle": False,
                            "fontFamily": FONT_SEGOE_SEMIBOLD,
                            "fontSize": 10,
                            "labelColor": solid(BASE_COLORS["dark_axis"]),
                            "titleFontSize": 10.5,
                            "gridlineStyle": "dotted",
                            "gridlineColor": solid(BASE_COLORS["border_light"]),
                        }
                    ],
                    "y2Axis": [{"show": True}],
                    "legend": [
                        {
                            "show": True,
                            "position": "TopCenter",
                            "showTitle": False,
                            "fontFamily": FONT_SEGOE,
                            "fontSize": 10,
                            "labelColor": solid(BASE_COLORS["dark_text"]),
                        }
                    ],
                    "lineStyles": [{"strokeWidth": 2.5}],
                    "plotArea": [{"transparency": 0}],
                    "wordWrap": [{"show": True}],
                    "outspacePane": [
                        {
                            "backgroundColor": solid(BASE_COLORS["white"]),
                            "foregroundColor": solid(BASE_COLORS["dark_text"]),
                            "border": True,
                            "borderColor": solid(BASE_COLORS["border"]),
                            "transparency": 0,
                        }
                    ],
                    "filterCard": [
                        {
                            "$id": "Applied",
                            "backgroundColor": solid(cfg["soft_tint"]),
                            "foregroundColor": solid(BASE_COLORS["dark_text"]),
                            "border": True,
                            "borderColor": solid(cfg["active_border"]),
                            "inputBoxColor": solid(BASE_COLORS["white"]),
                            "transparency": 0,
                            "textSize": 10,
                            "fontFamily": FONT_SEGOE,
                        },
                        {
                            "$id": "Available",
                            "backgroundColor": solid(BASE_COLORS["white"]),
                            "foregroundColor": solid(BASE_COLORS["dark_text"]),
                            "border": True,
                            "borderColor": solid(BASE_COLORS["border"]),
                            "inputBoxColor": solid(BASE_COLORS["white"]),
                            "transparency": 0,
                            "textSize": 10,
                            "fontFamily": FONT_SEGOE,
                        },
                    ],
                }
            },
            "page": {
                "*": {
                    "background": [
                        {
                            "color": solid(BASE_COLORS["canvas_bg"]),
                            "transparency": 0,
                            "image": {
                                "name": cfg["bg_image_name"],
                                "url": f"data:image/png;base64,{b64_png}",
                                "scaling": "Fill",
                            },
                        }
                    ],
                    "outspace": [
                        {
                            "color": solid(BASE_COLORS["neutral"]),
                            "transparency": 0,
                        }
                    ],
                }
            },
            "cardVisual": {
                "*": {
                    "background": [
                        {
                            "show": True,
                            "color": solid(BASE_COLORS["card_bg"]),
                            "transparency": 0,
                        }
                    ],
                    "border": [
                        {
                            "show": True,
                            "color": solid(BASE_COLORS["border_light"]),
                            "radius": 12,
                            "width": 1.5,
                        }
                    ],
                    "dropShadow": [_subtle_drop_shadow()],
                    "padding": [
                        {
                            "top": 6,
                            "bottom": 4,
                            "left": 6,
                            "right": 6,
                        },
                        {
                            "$id": "default",
                            "paddingUniform": 4,
                            "paddingIndividual": False,
                        },
                    ],
                    "title": [
                        {
                            "show": True,
                            "titleWrap": True,
                            "fontFamily": FONT_SEGOE_SEMIBOLD,
                            "fontSize": 11.5,
                            "fontColor": solid(BASE_COLORS["dark_text"]),
                            "alignment": "center",
                        }
                    ],
                    "subTitle": [{"show": False}],
                    "visualHeader": [{"show": False}],
                    "layout": [
                        {
                            "$id": "default",
                            "backgroundShow": False,
                            "cellPadding": 4,
                        }
                    ],
                    "value": [
                        {
                            "$id": "default",
                            "fontFamily": FONT_DIN,
                            "fontSize": 28,
                            "bold": True,
                            "fontColor": solid(cfg["title_ink"]),
                            "horizontalAlignment": "center",
                        }
                    ],
                    "label": [
                        {
                            "$id": "default",
                            "position": "aboveValue",
                            "fontFamily": FONT_SEGOE_SEMIBOLD,
                            "fontSize": 10.5,
                            "fontColor": solid(BASE_COLORS["muted"]),
                            "horizontalAlignment": "center",
                            "textWrap": True,
                        }
                    ],
                    "accentBar": [
                        {
                            "$id": "default",
                            "show": True,
                            "position": "Top",
                            "width": 4,
                            "color": solid(cfg["accent_bar"]),
                        }
                    ],
                    "outline": [{"$id": "default", "show": False}],
                    "divider": [{"$id": "default", "show": False}],
                    "fillCustom": [{"$id": "default", "show": False}],
                    "shadowCustom": [{"$id": "default", "show": False}],
                    "shapeCustomRectangle": [
                        {
                            "$id": "default",
                            "tileShape": "rectangleRoundedByPixel",
                            "rectangleRoundedCurve": 12,
                        }
                    ],
                    "spacing": [{"$id": "default", "verticalSpacing": 2}],
                }
            },
            "card": {
                "*": {
                    "background": [
                        {
                            "show": True,
                            "color": solid(BASE_COLORS["card_bg"]),
                            "transparency": 0,
                        }
                    ],
                    "border": [
                        {
                            "show": True,
                            "color": solid(BASE_COLORS["border_light"]),
                            "radius": 12,
                            "width": 1.5,
                        }
                    ],
                    "dropShadow": [_subtle_drop_shadow()],
                    "padding": [
                        {
                            "top": 8,
                            "bottom": 8,
                            "left": 10,
                            "right": 10,
                        }
                    ],
                    "title": [{"show": False}],
                    "subTitle": [{"show": False}],
                    "visualHeader": [{"show": False}],
                    "labels": [
                        {
                            "fontFamily": FONT_DIN,
                            "fontSize": 28,
                            "color": solid(cfg["title_ink"]),
                        }
                    ],
                    "categoryLabels": [
                        {
                            "show": True,
                            "fontFamily": FONT_SEGOE_SEMIBOLD,
                            "fontSize": 10.5,
                            "color": solid(BASE_COLORS["muted"]),
                        }
                    ],
                }
            },
            "slicer": {"*": slicer_style},
            "advancedSlicerVisual": {
                "*": {
                    "background": [
                        {
                            "show": True,
                            "color": solid(BASE_COLORS["card_bg"]),
                            "transparency": 0,
                        }
                    ],
                    "border": [
                        {
                            "show": True,
                            "color": solid(BASE_COLORS["border"]),
                            "radius": 12,
                            "width": 1,
                        }
                    ],
                    "dropShadow": [_subtle_drop_shadow()],
                    "padding": [
                        {
                            "top": 4,
                            "bottom": 4,
                            "left": 6,
                            "right": 6,
                        },
                        {
                            "$id": "default",
                            "paddingSelection": "Narrow",
                        },
                    ],
                    "title": [
                        {
                            "show": True,
                            "titleWrap": True,
                            "fontFamily": FONT_SEGOE_SEMIBOLD,
                            "fontSize": 10.5,
                            "fontColor": solid(BASE_COLORS["dark_text"]),
                            "alignment": "left",
                        }
                    ],
                    "subTitle": [{"show": False}],
                    "visualHeader": [{"show": False}],
                    "layout": [{"cellPadding": 2}],
                    "shapeCustomRectangle": [
                        {
                            "$id": "default",
                            "tileShape": "rectangleRoundedByPixel",
                            "rectangleRoundedCurve": 10,
                        }
                    ],
                    "fillCustom": [
                        {
                            "$id": "default",
                            "show": True,
                            "fillColor": solid(BASE_COLORS["white"]),
                            "transparency": 0,
                        },
                        {
                            "$id": "interaction:hover",
                            "show": True,
                            "fillColor": solid(BASE_COLORS["neutral"]),
                            "transparency": 0,
                        },
                        {
                            "$id": "interaction:press",
                            "show": True,
                            "fillColor": solid(BASE_COLORS["neutral_hover"]),
                            "transparency": 0,
                        },
                        {
                            "$id": "selection:selected",
                            "show": True,
                            "fillColor": solid(cfg["active_fill"]),
                            "transparency": 0,
                        },
                    ],
                    "outline": [
                        {
                            "$id": "default",
                            "show": True,
                            "lineColor": solid(BASE_COLORS["border_light"]),
                            "weight": 1,
                        },
                        {
                            "$id": "interaction:hover",
                            "show": True,
                            "lineColor": solid(BASE_COLORS["border_nav"]),
                            "weight": 1,
                        },
                        {
                            "$id": "selection:selected",
                            "show": True,
                            "lineColor": solid(cfg["active_border"]),
                            "weight": 1,
                        },
                    ],
                    "shadowCustom": [{"$id": "default", "show": False}],
                    "value": [
                        {
                            "$id": "default",
                            "fontFamily": FONT_SEGOE_SEMIBOLD,
                            "fontSize": 10.5,
                            "horizontalAlignment": "center",
                            "fontColor": solid(BASE_COLORS["dark_text"]),
                        },
                        {
                            "$id": "selection:selected",
                            "bold": True,
                            "fontColor": solid(cfg["active_text"]),
                        },
                    ],
                    "label": [
                        {
                            "$id": "default",
                            "fontSize": 9,
                            "fontColor": solid(BASE_COLORS["muted"]),
                        },
                        {
                            "$id": "selection:selected",
                            "fontColor": solid(cfg["active_text"]),
                        },
                    ],
                }
            },
            "listSlicer": {"*": list_slicer_style},
            "textSlicer": {"*": text_slicer_style},
            "tableEx": {"*": table_common},
            "pivotTable": {"*": pivot_style},
            "clusteredBarChart": {"*": _bar_or_column_style()},
            "barChart": {"*": _bar_or_column_style()},
            "clusteredColumnChart": {"*": _bar_or_column_style()},
            "columnChart": {"*": _bar_or_column_style()},
            "lineChart": {"*": _line_or_combo_style(is_area=False)},
            "lineClusteredColumnComboChart": {"*": _line_or_combo_style(is_area=False)},
            "lineStackedColumnComboChart": {"*": _line_or_combo_style(is_area=False)},
            "areaChart": {"*": _line_or_combo_style(is_area=True)},
            "stackedAreaChart": {"*": _line_or_combo_style(is_area=True)},
            "actionButton": {"*": action_button_style},
            "pageNavigator": {"*": _navigator_style(cfg)},
            "bookmarkNavigator": {"*": _navigator_style(cfg)},
            "shape": {"*": _chrome_container_reset(keep_layer_order=True)},
            "basicShape": {"*": _chrome_container_reset(keep_layer_order=True)},
            "image": {
                "*": _chrome_container_reset(keep_layer_order=True, lock_aspect=True)
            },
            "textbox": {"*": _chrome_container_reset(keep_layer_order=True)},
            "group": {"*": {"background": [{"show": False}]}},
        },
    }
    return theme, png_bytes, png_metrics


def serialize_json(obj: dict[str, Any]) -> bytes:
    """UTF-8 without BOM, 2-space indent, LF line endings, trailing newline."""
    return (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


# ---------------------------------------------------------------------------
# Built-in Pure-Python JSON Schema Validator (reportThemeSchema-2.159.json)
# ---------------------------------------------------------------------------
def _resolve_schema(root_schema: dict[str, Any], node: Any) -> Any:
    while isinstance(node, dict) and "$ref" in node:
        cur: Any = root_schema
        for part in node["$ref"].lstrip("#/").split("/"):
            cur = cur[part]
        node = cur
    return node


def _matches_json_type(val: Any, expected: str | list[str]) -> bool:
    if isinstance(expected, list):
        return any(_matches_json_type(val, item) for item in expected)
    if expected == "object":
        return isinstance(val, dict)
    if expected == "array":
        return isinstance(val, list)
    if expected == "string":
        return isinstance(val, str)
    if expected == "boolean":
        return isinstance(val, bool)
    if expected == "integer":
        return isinstance(val, int) and not isinstance(val, bool)
    if expected == "number":
        return isinstance(val, (int, float)) and not isinstance(val, bool)
    if expected == "null":
        return val is None
    return True


def validate_against_schema(
    root_schema: dict[str, Any],
    val: Any,
    node: Any,
    path: str = "$",
) -> list[str]:
    node = _resolve_schema(root_schema, node)
    errs: list[str] = []
    if not isinstance(node, dict):
        return errs

    if "const" in node and val != node["const"]:
        errs.append(f"{path}: expected const {node['const']!r}, got {val!r}")
    if "enum" in node and val not in node["enum"]:
        errs.append(f"{path}: {val!r} not in enum {node['enum'][:10]}")
    if "type" in node and not _matches_json_type(val, node["type"]):
        errs.append(f"{path}: expected type {node['type']}, got {type(val).__name__}")
        return errs
    if "pattern" in node and isinstance(val, str):
        if not re.search(node["pattern"], val):
            errs.append(f"{path}: {val!r} failed pattern {node['pattern']!r}")
    if "minimum" in node and isinstance(val, (int, float)) and val < node["minimum"]:
        errs.append(f"{path}: {val} < minimum {node['minimum']}")
    if "maximum" in node and isinstance(val, (int, float)) and val > node["maximum"]:
        errs.append(f"{path}: {val} > maximum {node['maximum']}")

    if "allOf" in node:
        for sub in node["allOf"]:
            errs.extend(validate_against_schema(root_schema, val, sub, path))
    if "anyOf" in node:
        branch_errs = [validate_against_schema(root_schema, val, sub, path) for sub in node["anyOf"]]
        if all(branch_errs):
            errs.append(f"{path}: failed all anyOf branches (e.g. {branch_errs[0][0]})")
    if "oneOf" in node:
        branch_errs = [validate_against_schema(root_schema, val, sub, path) for sub in node["oneOf"]]
        matched = sum(1 for e in branch_errs if not e)
        if matched != 1:
            sample = branch_errs[0][0] if branch_errs and branch_errs[0] else "multiple branches matched"
            errs.append(f"{path}: matched {matched}/{len(branch_errs)} oneOf branches ({sample})")

    if isinstance(val, dict):
        for req in node.get("required", []):
            if req not in val:
                errs.append(f"{path}: missing required key {req!r}")
        props = node.get("properties", {})
        pprops = node.get("patternProperties", {})
        addp = node.get("additionalProperties", True)
        for k, v in val.items():
            matched_prop = False
            if k in props:
                matched_prop = True
                errs.extend(validate_against_schema(root_schema, v, props[k], f"{path}.{k}"))
            for pat, ps in pprops.items():
                if re.search(pat, k):
                    matched_prop = True
                    errs.extend(validate_against_schema(root_schema, v, ps, f"{path}.{k}"))
            if not matched_prop:
                if addp is False:
                    errs.append(f"{path}: unexpected additional property {k!r}")
                elif isinstance(addp, dict):
                    errs.extend(validate_against_schema(root_schema, v, addp, f"{path}.{k}"))

    if isinstance(val, list) and "items" in node:
        it = node["items"]
        for i, item in enumerate(val):
            errs.extend(validate_against_schema(root_schema, item, it, f"{path}[{i}]"))

    return errs


def load_theme_schema(explicit_path: Path | None = None, *, offline: bool = False) -> tuple[dict[str, Any] | None, str]:
    """Load reportThemeSchema-2.159.json from explicit path, temp cache, or Microsoft GitHub."""
    candidates: list[Path] = []
    if explicit_path is not None:
        candidates.append(explicit_path)
    cache_path = Path(tempfile.gettempdir()) / SCHEMA_FILENAME
    candidates.append(cache_path)

    for p in candidates:
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8-sig")), str(p)

    if offline:
        return None, "offline (skipped external schema fetch)"

    try:
        with urllib.request.urlopen(SCHEMA_URL, timeout=20) as resp:
            raw = resp.read()
        cache_path.write_bytes(raw)
        return json.loads(raw.decode("utf-8-sig")), f"{cache_path} (fetched)"
    except Exception as exc:
        return None, f"unavailable ({exc})"


# ---------------------------------------------------------------------------
# Structural, PNG, WCAG & Report-Wiring Validators
# ---------------------------------------------------------------------------
def validate_theme_mode(
    mode: str,
    theme: dict[str, Any],
    schema: dict[str, Any] | None,
) -> tuple[list[str], dict[str, Any]]:
    """Validate one theme dictionary (schema, PNG geometry, WCAG contrast, chrome resets)."""
    cfg = THEME_MODES[mode]
    errors: list[str] = []

    if "$schema" in theme:
        errors.append("Top-level '$schema' must be omitted for Power BI Desktop Browse-for-themes compatibility.")
    if theme.get("name") != cfg["name"]:
        errors.append(f"name={theme.get('name')!r}, expected {cfg['name']!r}.")
    expected_dc = [cfg["data_color_0"], *SHARED_DATA_COLORS_TAIL]
    if theme.get("dataColors") != expected_dc:
        errors.append("dataColors does not match canonical 10-color mode palette.")
    if theme.get("tableAccent") != cfg["table_accent"]:
        errors.append(f"tableAccent={theme.get('tableAccent')!r}, expected {cfg['table_accent']!r}.")

    vs = theme.get("visualStyles", {})
    for vt in CHROME_RESET_VISUALS:
        blk = vs.get(vt, {}).get("*", {})
        for flag in ("background", "border", "dropShadow", "title", "subTitle", "visualHeader"):
            entries = blk.get(flag, [])
            if not entries or entries[0].get("show") is not False:
                errors.append(f"Chrome reset missing: visualStyles.{vt}.*.{flag}[0].show must be false.")
        pad_entries = blk.get("padding", [])
        if not pad_entries or any(pad_entries[0].get(s) != 0 for s in ("top", "bottom", "left", "right")):
            errors.append(f"Chrome reset missing: visualStyles.{vt}.*.padding[0] must be 0 on all sides.")

    group_star = vs.get("group", {}).get("*", {})
    if not group_star.get("background") or group_star["background"][0].get("show") is not False:
        errors.append("visualStyles.group.*.background[0].show must be false.")
    unsupported_group = set(group_star.keys()) - {"*", "background", "general", "lockAspect"}
    if unsupported_group:
        errors.append(f"Unsupported visualStyles.group.* cards: {sorted(unsupported_group)}")

    for entry in vs.get("actionButton", {}).get("*", {}).get("text", []):
        if "alignment" in entry:
            errors.append("visualStyles.actionButton.*.text must use 'horizontalAlignment', not 'alignment'.")

    for part in ("header", "items"):
        entry = vs.get("slicer", {}).get("*", {}).get(part, [{}])[0]
        if "fontSize" in entry or "textSize" not in entry:
            errors.append(f"visualStyles.slicer.*.{part} must use 'textSize' (not 'fontSize').")

    # Verify embedded PNG background
    page_bg = vs.get("page", {}).get("*", {}).get("background", [{}])[0]
    if page_bg.get("color", {}).get("solid", {}).get("color") != BASE_COLORS["canvas_bg"]:
        errors.append("page.*.background[0].color must be #FAFAFA.")
    if page_bg.get("transparency") != 0:
        errors.append("page.*.background[0].transparency must be 0.")
    img_block = page_bg.get("image", {})
    if img_block.get("scaling") != "Fill":
        errors.append(f"page.*.background[0].image.scaling={img_block.get('scaling')!r}, expected 'Fill'.")
    url = img_block.get("url", "")
    png_size = 0
    if not url.startswith("data:image/png;base64,"):
        errors.append("page.*.background[0].image.url must be a base64 PNG data URI.")
    else:
        raw_png = base64.b64decode(url.split(",", 1)[1])
        png_size = len(raw_png)
        im = Image.open(io.BytesIO(raw_png))
        if im.size != (CANVAS_W, CANVAS_H):
            errors.append(f"Embedded PNG size={im.size}, expected ({CANVAS_W}, {CANVAS_H}).")
        if im.mode not in ("P", "RGB"):
            errors.append(f"Embedded PNG mode={im.mode!r}, expected opaque 'P' or 'RGB'.")
        if "transparency" in im.info:
            errors.append("Embedded PNG must be fully opaque (found 'transparency' chunk).")
        rgb = im.convert("RGB")
        px = rgb.load()
        if px[CANVAS_W // 2, 0] != hex_to_rgb(cfg["png_top_bar"]):
            errors.append(f"Top bar pixel {px[CANVAS_W // 2, 0]} != {hex_to_rgb(cfg['png_top_bar'])}.")
        if px[CANVAS_W // 2, 500] != hex_to_rgb(BASE_COLORS["canvas_bg"]):
            errors.append(f"Canvas pixel {px[CANVAS_W // 2, 500]} != {hex_to_rgb(BASE_COLORS['canvas_bg'])}.")
        # Sample interior of pill (just inside left rounded edge, away from text)
        pill_sample = px[PILL_X + 6, PILL_Y + PILL_H // 2]
        if pill_sample != hex_to_rgb(cfg["png_pill_fill"]):
            errors.append(f"Pill interior pixel {pill_sample} != {hex_to_rgb(cfg['png_pill_fill'])}.")
        if cfg["png_pill_border"]:
            border_sample = px[PILL_X + PILL_W // 2, PILL_Y]
            if border_sample != hex_to_rgb(cfg["png_pill_border"]):
                errors.append(f"Pill top border pixel {border_sample} != {hex_to_rgb(cfg['png_pill_border'])}.")

    # Verify WCAG 2.1 contrast ratios
    cr_title_white = contrast_ratio(cfg["title_ink"], "#FFFFFF")
    cr_title_canvas = contrast_ratio(cfg["title_ink"], BASE_COLORS["canvas_bg"])
    cr_pill_text = contrast_ratio(cfg["active_text"], cfg["active_fill"])
    cr_ui_white = contrast_ratio(cfg["data_color_0"], "#FFFFFF")
    cr_ui_canvas = contrast_ratio(cfg["data_color_0"], BASE_COLORS["canvas_bg"])
    cr_filter_applied = contrast_ratio(BASE_COLORS["dark_text"], cfg["soft_tint"])

    if cr_title_white < 4.5:
        errors.append(f"WCAG FAIL: title_ink {cfg['title_ink']} on #FFFFFF = {cr_title_white:.2f}:1 (<4.5:1).")
    if cr_title_canvas < 4.5:
        errors.append(f"WCAG FAIL: title_ink {cfg['title_ink']} on #FAFAFA = {cr_title_canvas:.2f}:1 (<4.5:1).")
    if cr_pill_text < 4.5:
        errors.append(f"WCAG FAIL: active_text {cfg['active_text']} on {cfg['active_fill']} = {cr_pill_text:.2f}:1 (<4.5:1).")
    if cr_ui_white < 3.0 or cr_ui_canvas < 3.0:
        errors.append(f"WCAG FAIL: dataColors[0] {cfg['data_color_0']} UI contrast = {cr_ui_white:.2f}:1 / {cr_ui_canvas:.2f}:1 (<3.0:1).")
    if cr_filter_applied < 4.5:
        errors.append(f"WCAG FAIL: filterCard Applied text on {cfg['soft_tint']} = {cr_filter_applied:.2f}:1 (<4.5:1).")

    # Full Microsoft reportThemeSchema-2.159.json validation
    schema_errors = 0
    if schema is not None:
        s_errs = validate_against_schema(schema, theme, schema)
        schema_errors = len(s_errs)
        errors.extend(f"schema: {e}" for e in s_errs[:25])

    stats = {
        "png_bytes": png_size,
        "schema_errors": schema_errors,
        "cr_title_white": round(cr_title_white, 2),
        "cr_title_canvas": round(cr_title_canvas, 2),
        "cr_pill_text": round(cr_pill_text, 2),
        "cr_ui_white": round(cr_ui_white, 2),
        "cr_filter_applied": round(cr_filter_applied, 2),
    }
    return errors, stats


def check_all(schema_path: Path | None = None, *, offline: bool = False) -> tuple[list[str], dict[str, Any]]:
    """Read-only verification of all 3 theme JSONs, active report wiring, and orphan cleanup."""
    errors: list[str] = []
    report_summary: dict[str, Any] = {"modes": {}}

    schema, schema_src = load_theme_schema(schema_path, offline=offline)
    report_summary["schema_source"] = schema_src
    if schema is None and not offline:
        errors.append(f"Could not load {SCHEMA_FILENAME}: {schema_src}")

    expected_payloads: dict[str, bytes] = {}
    for mode, cfg in THEME_MODES.items():
        theme_dict, _, png_metrics = build_theme(mode)
        if png_metrics["pad_x"] < PILL_MIN_PAD_X:
            errors.append(
                f"[{mode}] Pill horizontal padding {png_metrics['pad_x']:.1f}px < {PILL_MIN_PAD_X}px."
            )
        payload = serialize_json(theme_dict)
        expected_payloads[mode] = payload

        path = THEMES_DIR / cfg["standalone_filename"]
        if not path.exists():
            errors.append(f"Missing theme file: {path.relative_to(PROJECT_ROOT)}")
            continue
        raw = path.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            errors.append(f"UTF-8 BOM detected in {path.relative_to(PROJECT_ROOT)}.")
        if b"\r\n" in raw:
            errors.append(f"CRLF line endings detected in {path.relative_to(PROJECT_ROOT)}.")
        if not raw.endswith(b"\n"):
            errors.append(f"Missing trailing LF in {path.relative_to(PROJECT_ROOT)}.")
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            errors.append(f"Invalid JSON in {path.relative_to(PROJECT_ROOT)}: {exc}")
            continue

        m_errs, m_stats = validate_theme_mode(mode, parsed, schema)
        errors.extend(f"[{mode}] {e}" for e in m_errs)
        if raw != payload:
            errors.append(
                f"{path.relative_to(PROJECT_ROOT)} is out of sync with build_pr_themes.py; re-run generator."
            )
        m_stats["json_bytes"] = len(raw)
        m_stats["pill_pad_x_px"] = round(png_metrics["pad_x"], 1)
        report_summary["modes"][mode] = m_stats

    # Validate report.json & RegisteredResources wiring
    if not REPORT_JSON_PATH.exists():
        errors.append(f"Missing report.json: {REPORT_JSON_PATH}")
    else:
        rep = json.loads(REPORT_JSON_PATH.read_text(encoding="utf-8-sig"))
        ct_name = rep.get("themeCollection", {}).get("customTheme", {}).get("name")
        if ct_name not in REGISTERED_TO_MODE:
            errors.append(
                f"report.json customTheme.name={ct_name!r}, expected one of {sorted(REGISTERED_TO_MODE)}."
            )
        else:
            active_mode = REGISTERED_TO_MODE[ct_name]
            report_summary["active_mode"] = active_mode
            report_summary["active_registered_theme"] = ct_name
            reg_theme_path = REGISTERED_RESOURCES_DIR / ct_name
            if not reg_theme_path.exists():
                errors.append(f"Missing registered theme file: {reg_theme_path.relative_to(PROJECT_ROOT)}")
            elif reg_theme_path.read_bytes() != expected_payloads[active_mode]:
                errors.append(
                    f"Registered theme {ct_name} is NOT byte-for-byte identical to Themes/{THEME_MODES[active_mode]['standalone_filename']}."
                )

            # Check RegisteredResources items in report.json
            reg_pkg = next(
                (p for p in rep.get("resourcePackages", []) if p.get("name") == "RegisteredResources"),
                None,
            )
            if reg_pkg is None:
                errors.append("report.json missing RegisteredResources resourcePackage.")
            else:
                items = {(it.get("name"), it.get("type")): it.get("path") for it in reg_pkg.get("items", [])}
                if (ct_name, "CustomTheme") not in items:
                    errors.append(f"report.json RegisteredResources missing CustomTheme entry for {ct_name}.")
                if (LOGO_FILENAME, "Image") not in items:
                    errors.append(f"report.json RegisteredResources missing Image entry for {LOGO_FILENAME}.")

        # Ensure unused orphan custom visual removed from report.json & disk
        pkg_names = {p.get("name") for p in rep.get("resourcePackages", [])}
        if ORPHAN_CUSTOM_VISUAL in pkg_names:
            errors.append(f"Orphan custom visual {ORPHAN_CUSTOM_VISUAL} still registered in report.json.")

    if not (REGISTERED_RESOURCES_DIR / LOGO_FILENAME).exists():
        errors.append(f"Missing {LOGO_FILENAME} in StaticResources/RegisteredResources/.")

    if (CUSTOM_VISUALS_DIR / ORPHAN_CUSTOM_VISUAL).exists():
        errors.append(f"Orphan custom visual folder still exists: CustomVisuals/{ORPHAN_CUSTOM_VISUAL}.")

    if LEGACY_SWITCH_SCRIPT.exists():
        errors.append("Legacy broken scripts/switch_theme.js still exists.")

    for orphan in LEGACY_REG_ORPHANS:
        if (REGISTERED_RESOURCES_DIR / orphan).exists():
            errors.append(f"Orphan RegisteredResources file still exists: {orphan}.")

    # Ensure only the active ACCIONA_DCS_*_Theme.json lives in RegisteredResources
    active_reg = report_summary.get("active_registered_theme")
    for cfg in THEME_MODES.values():
        rf = cfg["registered_filename"]
        if rf != active_reg and (REGISTERED_RESOURCES_DIR / rf).exists():
            errors.append(f"Inactive theme file left in RegisteredResources: {rf}.")

    return errors, report_summary


# ---------------------------------------------------------------------------
# Generators & Theme Applicator
# ---------------------------------------------------------------------------
def write_all_themes() -> dict[str, bytes]:
    THEMES_DIR.mkdir(parents=True, exist_ok=True)
    payloads: dict[str, bytes] = {}
    for mode, cfg in THEME_MODES.items():
        theme_dict, _, _ = build_theme(mode)
        payload = serialize_json(theme_dict)
        out = THEMES_DIR / cfg["standalone_filename"]
        out.write_bytes(payload)
        payloads[mode] = payload
    return payloads


def apply_theme_mode(mode: str, payloads: dict[str, bytes]) -> None:
    """Install `mode` into RegisteredResources/ and wire report.json cleanly."""
    if mode not in THEME_MODES:
        raise ValueError(f"Unknown mode {mode!r}; expected one of {list(THEME_MODES)}.")

    cfg = THEME_MODES[mode]
    reg_name = cfg["registered_filename"]
    REGISTERED_RESOURCES_DIR.mkdir(parents=True, exist_ok=True)

    # Remove inactive ACCIONA_DCS_* themes from RegisteredResources so only the active one stays
    for other_cfg in THEME_MODES.values():
        other_path = REGISTERED_RESOURCES_DIR / other_cfg["registered_filename"]
        if other_cfg["registered_filename"] != reg_name and other_path.exists():
            other_path.unlink()

    (REGISTERED_RESOURCES_DIR / reg_name).write_bytes(payloads[mode])

    # Update report.json cleanly (preserving all filters, settings, and non-orphan packages)
    rep = json.loads(REPORT_JSON_PATH.read_text(encoding="utf-8-sig"))
    rep.setdefault("themeCollection", {}).setdefault("customTheme", {})
    rep["themeCollection"]["customTheme"]["name"] = reg_name
    rep["themeCollection"]["customTheme"]["type"] = "RegisteredResources"

    new_packages: list[dict[str, Any]] = []
    reg_updated = False
    for pkg in rep.get("resourcePackages", []):
        if pkg.get("name") == ORPHAN_CUSTOM_VISUAL:
            continue
        if pkg.get("name") == "RegisteredResources":
            reg_items: list[dict[str, str]] = [
                {
                    "name": reg_name,
                    "path": reg_name,
                    "type": "CustomTheme",
                },
                {
                    "name": LOGO_FILENAME,
                    "path": LOGO_FILENAME,
                    "type": "Image",
                },
            ]
            # Preserve any non-theme, non-logo RegisteredResources items if added in future
            for it in pkg.get("items", []):
                it_name = it.get("name")
                it_type = it.get("type")
                if it_type == "CustomTheme" or it_name == LOGO_FILENAME or it_name in LEGACY_REG_ORPHANS:
                    continue
                reg_items.append(it)
            pkg["items"] = reg_items
            reg_updated = True
        new_packages.append(pkg)

    if not reg_updated:
        new_packages.insert(
            0,
            {
                "name": "RegisteredResources",
                "type": "RegisteredResources",
                "items": [
                    {"name": reg_name, "path": reg_name, "type": "CustomTheme"},
                    {"name": LOGO_FILENAME, "path": LOGO_FILENAME, "type": "Image"},
                ],
            },
        )

    rep["resourcePackages"] = new_packages
    REPORT_JSON_PATH.write_bytes(serialize_json(rep))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build, apply, and validate the 3-theme ACCIONA DCS system for Programme-Review."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate existing theme files, PNGs, WCAG contrast, schema, and report.json without modifying disk.",
    )
    parser.add_argument(
        "--apply",
        choices=list(THEME_MODES.keys()),
        help="Generate all 3 themes and install the specified mode as the active report theme.",
    )
    parser.add_argument(
        "--schema",
        type=Path,
        default=None,
        help=f"Optional explicit path to {SCHEMA_FILENAME}.",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Do not attempt to fetch reportThemeSchema from GitHub if not cached locally.",
    )
    args = parser.parse_args()

    if args.check and args.apply:
        parser.error("--check and --apply are mutually exclusive.")

    if not args.check:
        payloads = write_all_themes()
        if args.apply:
            apply_theme_mode(args.apply, payloads)
        else:
            # Sync active registered theme if report.json already points to one of our 3 modes
            if REPORT_JSON_PATH.exists():
                rep = json.loads(REPORT_JSON_PATH.read_text(encoding="utf-8-sig"))
                ct = rep.get("themeCollection", {}).get("customTheme", {}).get("name")
                if ct in REGISTERED_TO_MODE:
                    apply_theme_mode(REGISTERED_TO_MODE[ct], payloads)

    errors, summary = check_all(args.schema, offline=args.offline)
    if errors:
        print("ACCIONA DCS 3-THEME CHECK FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  [FAIL] {err}", file=sys.stderr)
        raise SystemExit(1)

    print(json.dumps({"status": "PASS", **summary}, indent=2))


if __name__ == "__main__":
    main()
