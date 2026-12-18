"""Apply ACCIONA DCS Frameless Editorial Chrome, Restyled Home Landing Page, Project Picker Overlays,
Drill-Through Chrome, and Bookmark Hygiene across Programme-Review (Multi-Project, 3-Theme Ready).

Strictly respects Wave 2A ownership:
1. Home landing page (2cc544dc10a1e237ae90, 17 -> 19 visuals):
   - Frameless top header: 'PROGRAMME REVIEW' left title, frameless Datalake icon + Refresh Note metadata,
     static ACCIONA_Logo.png at (1732, 6, 148x36) above the theme PNG Mode Pill, and 4px ThemeDataColor(2) rule.
   - SelectedTitle context bar + Clear Filters pill button with the built-in eraser icon (preserving Clear Filters bookmark link).
   - Two crisp rounded white cards ('PROGRAMME UPDATE' & 'STATE / PROJECT') with theme-inheriting section titles
     (visualContainerObjects.title without fontColor -> inherits theme title_ink across Contract/Target/Development),
     cleaned UpdateDate tile slicer, State & Project advancedSlicerVisuals (preserving Project Has Data accentBar),
     and muted footnote.
   - Right-hand vertical pageNavigator card ('REPORT PAGES', hiding Home & hidden pages, omitting fill/outline/fontColor
     so 1-click theme switching atomically swaps active fill AND contrasting text across all 3 modes).
   - Fixes missing syncGroup 'actv_code_name' on hidden Home reset slicer 67844db4aa0b44856794.
   - Preserves all 5 Home visualInteractions and 0 page filters untouched.

2. All 10 analytical pages (ZERO net visual-count change; leaves body visuals at y >= 132 untouched):
   - Frameless left title (18, 8, 520x54, z=12000), repurposing Programme's 41395727d41e857462b1 in-place as 'Programme'.
   - Synced CurrentDate[UpdateDate] dropdown (550, 14, 182x40, z=17000), moving Programme's 94c3d990b39a785535ce to header.
   - Right 3-line metadata stack (744, 6/25/44, 790x19, z=19000..19002): SelectedTitle, Data Date Title, SelectedFile.
   - 'Select Project ▾' theme-accent outlined pill (1544, 16, 152x36, z=25000), preserving bookmark visualLink.
   - Static ACCIONA_Logo.png (1732, 6, 148x36, z=27001).
   - Single unsplit 11-tab horizontal pageNavigator (18, 76, 1884x34, z=26000) with explicit orientation=2D,
     cellPadding=3L, fontSize=9.5D, and theme-driven colours (no hardcoded #D12330).
   - Full-width 4px ThemeDataColor(2) rule (0, 110, 1920x4, z=27000).
   - Clean 4-visual Project Picker overlay (z=54000..57000, strictly above Sched. Metrics Metric Guide z=48000..53000),
     fixing rounded corners and stray 'Status' text on Programme 93830d99485684facd9e while preserving accentBar.

3. All 10 hidden DCMA drill-through pages (10 -> 11 visuals each):
   - Back icon button (12, 12, 44x44, z=1000) with ThemeDataColor(2) icon stroke.
   - Frameless left title (64, 8, 860x54, z=2000), 3-line SM Drill metadata (936, 6/25/44, 764x19, z=3000..3200),
     static ACCIONA_Logo.png (1732, 6, 148x36, z=27001), new 4px ThemeDataColor(2) rule (0, 70, 1920x4, z=5000),
     rounded white SM Drill * Header strip (18, 80, 1884x40, z=6000), and P6WBSMatrix position (18, 128, 1884x940, z=11000)
     ONLY (leaving matrix styling/wbsBands to Wave 2B).
   - Preserves both hidden synced State & Project slicers and pageBinding/page filters completely untouched.

4. Bookmark hygiene (38 -> 36 clean bookmarks):
   - Deletes 2 orphaned LinkedSite Events bookmarks (26964cc22a9a41a4b93e, 612ea8d6304c201d6dea) from disk & bookmarks.json.
   - Removes dangling target 84866ab77b4a247fc84b from the 3 Analysis view bookmarks.
   - Registers Sched. Metrics' 3 metadata shapes in Open/Close Metric Guide (hidden/visible) and Open/Close Project Menu.
   - Scopes Summary, Programme, Gantt Chart, Completion Progress, and Schedule Adherence Project Menu bookmarks strictly
     to their 4 overlay visuals (applyOnlyToTargetVisuals, suppressActiveSection, suppressData).
   - Synchronises stale visualType entries (including Programme Show Relationships/Variance and HOME_NAV shapes).

Usage:
  python scripts/apply_pr_chrome.py            # Apply changes and run full validation
  python scripts/apply_pr_chrome.py --dry-run  # Preview changes without writing files
  python scripts/apply_pr_chrome.py --check    # Verify zero drift and all invariants (exit 1 on failure)
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
REPORT_DIR = REPO_ROOT / "Project Review - Programme (datalake).Report"
DEFINITION_DIR = REPORT_DIR / "definition"
PAGES_DIR = DEFINITION_DIR / "pages"
BOOKMARKS_DIR = DEFINITION_DIR / "bookmarks"

VISUAL_SCHEMA = (
    "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
    "visualContainer/2.14.0/schema.json"
)
BOOKMARK_SCHEMA = (
    "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
    "bookmark/2.1.0/schema.json"
)

# Fonts (Power BI PBIR string literals)
FONT_SEGOE = "'Segoe UI', wf_segoe-ui_normal, helvetica, arial, sans-serif"
FONT_SEMIBOLD = "'Segoe UI Semibold', wf_segoe-ui_semibold, helvetica, arial, sans-serif"

# Shared neutral editorial palette (NEVER hardcode #D12330 in multi-theme chrome!)
COLORS: dict[str, str] = {
    "white": "#FFFFFF",
    "canvas": "#FAFAFA",
    "subtle_bg": "#F8FAFC",
    "neutral": "#EDF0F4",
    "neutral_hover": "#E2E8F0",
    "border_light": "#E2E8F0",
    "card_border": "#DCDCDC",
    "control_border": "#CBD5E1",
    "slate_light": "#94A3B8",
    "muted": "#595959",
    "slate": "#334155",
    "dark_text": "#252423",
    "black": "#000000",
}

ACCIONA_LOGO_ASSET = "ACCIONA_Logo.png"

# Page IDs
HOME_PAGE_ID = "2cc544dc10a1e237ae90"
SUMMARY_PAGE_ID = "1351c9e89c045d35e160"
PROGRAMME_PAGE_ID = "90b784e28b9f50741b0b"
GANTT_PAGE_ID = "349fceb1aa22881316d8"
COMPLETION_PAGE_ID = "60269a73141469b06603"
ADHERENCE_PAGE_ID = "584ca37745f48e8b6958"
RESOURCES_PAGE_ID = "4c53a34bba9dcc7f3e8c"
CALENDAR_PAGE_ID = "ca1da4a175154c398f01"
CROSS_WBS_PAGE_ID = "eb4b0a43085cad901574"
SCHED_METRICS_PAGE_ID = "327b48a7fbd37ce0a51c"
ANALYSIS_PAGE_ID = "ea24ab599f13f4ea4572"

# Home new deterministic IDs
HOME_HEADER_TITLE_ID = "homehdrtitle00000001"
HOME_HEADER_RULE_ID = "homehdrrule000000001"

HOME_IDS = {
    "logo": "c6f8439209d12d070017",
    "datalake_icon": "a0f7c2b3d4e5f6a7b8c9",
    "refresh_note": "b0f7c2b3d4e5f6a7b8c9",
    "selected_title": "bda1305658764350217f",
    "clear_filters": "1dffccbf36381f9ff820",
    "card1_bg": "b31dc3d512c9206e91d0",
    "card1_title": "e159f34e8111c2e5cb75",
    "update_slicer": "d0f42d6f6db694358c27",
    "card2_bg": "f952af9be720e3804201",
    "card2_title": "669bea40aa0c0dc569b0",
    "state_slicer": "2100ef824bc0dc3d94b4",
    "project_slicer": "e473b21d676622c41e5d",
    "footnote": "f8c97089b9cb17b49dda",
    "launch_nav": "74ef3f106a880b56a2ad",
    "hidden_level2": "df7cac4b5b3f696b209c",
    "hidden_rsrc": "e742a20d110490d2031e",
    "hidden_actv": "67844db4aa0b44856794",
}

# Exact visual map for all 10 analytical pages (ZERO net visual-count change)
ANALYTICAL_PAGES: list[dict[str, Any]] = [
    {
        "page_id": SUMMARY_PAGE_ID,
        "name": "Summary",
        "expected_count": 23,
        "logo": "96cfe1aaa5da694d93c7",
        "titles": [
            ("c445f6b821a597c7db03", ("Dynamic Titles & Formatting", "SummaryTitle"), False, 12000),
        ],
        "meta": ("d22ee062727934210b2c", "8ca99c7666839eab4ada", "9bd88eac72339d01b378"),
        "update_slicer": "6ddb9f1cc011d51baf88",
        "page_nav": "00512552024169605546",
        "rule": "a80bca4d98e425e7069c",
        "select_btn": "6acb130ed1d561354ef5",
        "menu": ("1b0199ca6ac8d14eab79", "be200f14d934dae1bec0", "3a91548c4ddc2ccbc6ba", "908b7eab1f23dc85a87c"),
        "menu_bms": ("7ba233f17b73db50f64d", "ee89dfac45f8e8775b22"),
        "scope_menu_bms": True,
    },
    {
        "page_id": PROGRAMME_PAGE_ID,
        "name": "Programme",
        "expected_count": 58,
        "logo": "dc0df07c3a47efd32617",
        "titles": [
            ("41395727d41e857462b1", "Programme", False, 12000),
        ],
        "meta": ("d470ac6c263d3751e4ef", "4588a8cef0d959c7b59b", "2dca3b68c7b62066c4e4"),
        "update_slicer": "94c3d990b39a785535ce",
        "page_nav": "849d94e92cb76b0402ae",
        "rule": "8378d1671a136231aa76",
        "select_btn": "4f78d5e267656a0ac8ca",
        "menu": ("93830d99485684facd9e", "e0f72f806623530a071e", "ef4cb267530e2d6ab185", "8ba2c330dc3cf686c85c"),
        "menu_bms": ("0317001e2c7eb8038b82", "39fae1e9fa924881f6b5"),
        "scope_menu_bms": True,
    },
    {
        "page_id": GANTT_PAGE_ID,
        "name": "Gantt Chart",
        "expected_count": 17,
        "logo": "a7df91b435d88c21e9ff",
        "titles": [
            ("bfc8175228a674cd93db", "Gantt Chart", False, 12000),
        ],
        "meta": ("0c1c8ad8b15a28427514", "4e574447dc273bffbbed", "94ff5a50b39092f6beb3"),
        "update_slicer": "1385101dc026933eed63",
        "page_nav": "048aaeb06ec0c8669559",
        "rule": "97f39455dd60046e8bd2",
        "select_btn": "90ce65d26722436d05c0",
        "menu": ("0ccb95af1982b18b4e88", "cf60987be92fd9c7a222", "598c8b38c59c411ffead", "b95be6f48a5ff7f9024b"),
        "menu_bms": ("b4aa68ee7594a5aafe7a", "73e5d9b1f82cceb30417"),
        "scope_menu_bms": True,
    },
    {
        "page_id": COMPLETION_PAGE_ID,
        "name": "Completion Progress",
        "expected_count": 23,
        "logo": "9e2f07e9ea3e0eb34cf1",
        "titles": [
            ("471b496a2ada06eaef27", "Activity Completion Progress", False, 12000),
        ],
        "meta": ("c12093dc5f36017cf572", "2be516777a22b5d7445a", "e3e9d7887b1a73382ee9"),
        "update_slicer": "49e78e73ffa150d909c0",
        "page_nav": "3ada7de485b17c8b66b4",
        "rule": "8b050eb7306cbe1c563c",
        "select_btn": "9157df83a554288c317e",
        "menu": ("911ce61bd36b9e766de8", "4be5a607758f7dd44a48", "779fbcd804ee942584c0", "b5f57fbb4bb3b6465687"),
        "menu_bms": ("e1c6187c9fa0a09398db", "c0cbdf107072d1aa9c58"),
        "scope_menu_bms": True,
    },
    {
        "page_id": ADHERENCE_PAGE_ID,
        "name": "Schedule Adherence",
        "expected_count": 23,
        "logo": "047fdb51b07e3516b0e4",
        "titles": [
            ("0dc9092779f5a31e723a", "Schedule Adherence Scorecard", False, 12000),
        ],
        "meta": ("f6b9c34f997e212663f3", "76788d6422f55abff853", "c1d3063a979cd9f396a2"),
        "update_slicer": "bb5ebc004c5b96514bc1",
        "page_nav": "55cee430e4b337d80530",
        "rule": "414d44089a4b3905ed88",
        "select_btn": "c6d6faf7e69cc744a28a",
        "menu": ("d4cfbbae03a346fd26c8", "f44524754c3dbf4319a3", "6a6c3b8d4eeecc0a83a3", "4012a7016af92e987485"),
        "menu_bms": ("bd066f67193abba45aaa", "309d79863eece02435eb"),
        "scope_menu_bms": True,
    },
    {
        "page_id": RESOURCES_PAGE_ID,
        "name": "Resources",
        "expected_count": 59,
        "logo": "0205468805ab90499de6",
        "titles": [
            ("c3fd436b960b0d6d8f8c", "Resources", False, 12000),
        ],
        "meta": ("5458accb56d4d8d5021f", "ed8a0f227cae4407aed0", "66bd8c645138cbe3dbf6"),
        "update_slicer": "ad7400649f94db2c6276",
        "page_nav": "74e2064f8f7b491836ed",
        "rule": "f65942cc79122e1d5341",
        "select_btn": "42028c831190ced43922",
        "menu": ("f07b62160a6bcaded91e", "bf2c5a9d2aaf3cf456d7", "d80c22aa4fc16a4ee9d2", "fa323b6b39cecca295b5"),
        "menu_bms": ("429a3fbda5b6c0afc60d", "1303d0d710f546c0f530"),
        "scope_menu_bms": False,
    },
    {
        "page_id": CALENDAR_PAGE_ID,
        "name": "Calendar",
        "expected_count": 37,
        "logo": "ca01logo000000000001",
        "titles": [
            ("ca02title00000000002", "Calendar Analysis", False, 12000),
        ],
        "meta": ("1a514c1b56a515141c10", "8310e856593ebc1716b0", "00e0e56332dfd481ff0f"),
        "update_slicer": "ca03update0000000003",
        "page_nav": "ca09navpage000000009",
        "rule": "ca08navhome000000008",
        "select_btn": "ca07openbtn000000007",
        "menu": ("ca10menubg0000000010", "ca11state00000000011", "ca12proj000000000012", "ca13closebt000000013"),
        "menu_bms": ("ca91openbm0000000091", "ca92closebm000000092"),
        "scope_menu_bms": False,
    },
    {
        "page_id": CROSS_WBS_PAGE_ID,
        "name": "Cross-WBS Analysis",
        "expected_count": 27,
        "logo": "b28b1f271cb925756fc2",
        "titles": [
            ("f48dbc7f27139d1e5861", "Cross-WBS Analysis", False, 12000),
        ],
        "meta": ("20d83d73e779f9d02e65", "75f81e7e3cd87cf46e5e", "604d75c75c954aaf1c43"),
        "update_slicer": "20a217eb520400e1b9b8",
        "page_nav": "a70586e08033a1060c0e",
        "rule": "612b3664c4a0011ddadb",
        "select_btn": "868fe50f0be7e3d59f79",
        "menu": ("f7d730a81623609efa7f", "b5b9e58ac61e23e6960f", "a080ddcc97529e047055", "0b8551c19458f13c9d1f"),
        "menu_bms": ("4811b33dc17bc4c98b1b", "577b6b2c226d54c39e00"),
        "scope_menu_bms": False,
    },
    {
        "page_id": SCHED_METRICS_PAGE_ID,
        "name": "Sched. Metrics",
        "expected_count": 57,
        "logo": "2795d4a9d1fa42ede388",
        "titles": [
            ("d83c275a893591ff2744", "Schedule Quality", False, 12000),
        ],
        "meta": ("8191c0e60c06e7e06e3d", "933e871248e87806e601", "c3c986a1170d260ef9a8"),
        "update_slicer": "92f6f22e7132b588160e",
        "page_nav": "702daf49280b8a448783",
        "rule": "e4ac7038c18417cc04e2",
        "select_btn": "27a3320fc07793cec13a",
        "menu": ("9003403baa60d58e5d3b", "d778f258649d6153fd4c", "39bf0f694c30cb5529b0", "e417356479b02aac4464"),
        "menu_bms": ("1a93e9bf0e2fc3eaa8d3", "cb5d862970d6a9512370"),
        "scope_menu_bms": False,
    },
    {
        "page_id": ANALYSIS_PAGE_ID,
        "name": "Analysis",
        "expected_count": 35,
        "logo": "db5991d570977da944d7",
        "titles": [
            ("49e872ccee5ff973eea3", "Float Analysis", False, 12000),
            ("90274c44b981ead054c2", "Rem. Duration Analysis", True, 12001),
            ("2c9a96d5ea55dd693008", "Constraint Analysis", True, 12002),
        ],
        "meta": ("f1a3fe970c43cc550a91", "dd509fb7f9c60ca73955", "b7475581382e73ebba98"),
        "update_slicer": "c22b2438bbd9d00fd0e1",
        "page_nav": "61e0db864305eb370d9a",
        "rule": "aa8dc15c7c240e9067a0",
        "select_btn": "e45bc3c225dae6d2d3a9",
        "menu": ("eaf7e2cc480bee8a5d49", "519501f73536aa481135", "fba8bc780d88aab07dd2", "0ba2331cc30004d87ab1"),
        "menu_bms": ("9218d93701ca451431aa", "70b568f01f42cfebb6b7"),
        "scope_menu_bms": False,
    },
]

DRILL_THROUGH_PAGE_IDS: list[str] = [
    "4da217e10ae952b9b4a4",  # Missing Logic
    "566c6f848f9c58ccae18",  # Leads
    "2dc1210d106d519e8c33",  # Lags >5d
    "a4aae77cfb0f528bb352",  # Non-FS Relationships
    "4e84ddebb9405ac18f9d",  # Hard Constraints
    "0ce34782f4f350ad83b5",  # Out-of-Sequence
    "1650221e71f2522ca403",  # Negative Float
    "381cf6286aea5f0a94f6",  # Remaining Duration >44d
    "7a03ed9cacd75d91903e",  # Date Integrity
    "68cba7045a475d22afb7",  # Baseline Coverage
]

# Bookmark maintenance constants
ORPHAN_BOOKMARK_IDS = ("26964cc22a9a41a4b93e", "612ea8d6304c201d6dea")
ANALYSIS_VIEW_BOOKMARKS = ("7faf074f3bb198b3db9f", "2e9174319be7b5f95c47", "8f59f8159387c6c7df79")
ANALYSIS_DANGLING_VISUAL_ID = "84866ab77b4a247fc84b"

SCHED_METRICS_META_IDS = (
    "8191c0e60c06e7e06e3d",  # SelectedTitle
    "933e871248e87806e601",  # Data Date Title
    "c3c986a1170d260ef9a8",  # SelectedFile
)
SCHED_METRICS_BOOKMARK_META_MODE: dict[str, bool] = {
    "2fd7cfa3db915ff3b54e": True,   # Open Metric Guide -> hide metadata
    "909e6c8546c6587d82b9": False,  # Close Metric Guide -> show metadata
    "1a93e9bf0e2fc3eaa8d3": False,  # Open Project Menu -> show metadata
    "cb5d862970d6a9512370": False,  # Close Project Menu -> show metadata
}

# ---------------------------------------------------------------------------
# PBIR Expression & Container Helpers
# ---------------------------------------------------------------------------
def make_id(seed: str) -> str:
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:20]


def lit_str(value: str) -> dict[str, Any]:
    escaped = value.replace("'", "''")
    return {"expr": {"Literal": {"Value": f"'{escaped}'"}}}


def lit_bool(value: bool) -> dict[str, Any]:
    return {"expr": {"Literal": {"Value": "true" if value else "false"}}}


def lit_num(value: int | float) -> dict[str, Any]:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return {"expr": {"Literal": {"Value": f"{value}D"}}}


def lit_int(value: int) -> dict[str, Any]:
    return {"expr": {"Literal": {"Value": f"{value}L"}}}


def solid_color(hex_color: str) -> dict[str, Any]:
    return {"solid": {"color": lit_str(hex_color)}}


def theme_color(color_id: int = 2, percent: float | int = 0) -> dict[str, Any]:
    return {"solid": {"color": {"expr": {"ThemeDataColor": {"ColorId": color_id, "Percent": percent}}}}}


def measure_expr(entity: str, prop: str) -> dict[str, Any]:
    return {
        "expr": {
            "Measure": {
                "Expression": {"SourceRef": {"Entity": entity}},
                "Property": prop,
            }
        }
    }


def _clean_vco(
    *,
    show_background: bool = False,
    bg_color: str | None = None,
    show_border: bool = False,
    border_color: str | None = None,
    border_radius: int | float = 12,
    border_width: int | float = 1,
    drop_shadow: str | None = None,  # None | "card" | "modal"
    padding: tuple[int, int, int, int] = (0, 0, 0, 0),
    title_text: str | None = None,
    title_size: float = 12.0,
    title_bold: bool = True,
    keep_layer_order: bool = True,
    visual_link: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    vco: dict[str, Any] = {}
    if visual_link is not None:
        vco["visualLink"] = copy.deepcopy(visual_link)

    if show_background and bg_color:
        vco["background"] = [
            {
                "properties": {
                    "show": lit_bool(True),
                    "color": solid_color(bg_color),
                    "transparency": lit_num(0),
                }
            }
        ]
    else:
        vco["background"] = [{"properties": {"show": lit_bool(False)}}]

    if show_border and border_color:
        vco["border"] = [
            {
                "properties": {
                    "show": lit_bool(True),
                    "color": solid_color(border_color),
                    "radius": lit_num(border_radius),
                    "width": lit_num(border_width),
                }
            }
        ]
    else:
        vco["border"] = [{"properties": {"show": lit_bool(False)}}]

    if drop_shadow == "card":
        vco["dropShadow"] = [
            {
                "properties": {
                    "show": lit_bool(True),
                    "preset": lit_str("Custom"),
                    "position": lit_str("Outer"),
                    "color": solid_color(COLORS["black"]),
                    "transparency": lit_num(95),
                    "shadowSpread": lit_num(3),
                    "shadowBlur": lit_num(10),
                    "angle": lit_num(90),
                    "shadowDistance": lit_num(10),
                }
            }
        ]
    elif drop_shadow == "modal":
        vco["dropShadow"] = [
            {
                "properties": {
                    "show": lit_bool(True),
                    "preset": lit_str("Custom"),
                    "position": lit_str("Outer"),
                    "color": solid_color(COLORS["black"]),
                    "transparency": lit_num(82),
                    "shadowSpread": lit_num(4),
                    "shadowBlur": lit_num(18),
                    "angle": lit_num(90),
                    "shadowDistance": lit_num(8),
                }
            }
        ]
    else:
        vco["dropShadow"] = [{"properties": {"show": lit_bool(False)}}]

    if title_text is not None:
        # Intentionally OMIT fontColor so title inherits theme title_ink (#D12330 / #0F172A / #B45309)!
        vco["title"] = [
            {
                "properties": {
                    "show": lit_bool(True),
                    "text": lit_str(title_text),
                    "fontFamily": lit_str(FONT_SEMIBOLD),
                    "fontSize": lit_num(title_size),
                    "bold": lit_bool(title_bold),
                    "alignment": lit_str("left"),
                }
            }
        ]
    else:
        vco["title"] = [{"properties": {"show": lit_bool(False)}}]

    vco["subTitle"] = [{"properties": {"show": lit_bool(False)}}]
    vco["visualHeader"] = [{"properties": {"show": lit_bool(False)}}]

    pt, pb, pl, pr = padding
    vco["padding"] = [
        {
            "properties": {
                "top": lit_num(pt),
                "bottom": lit_num(pb),
                "left": lit_num(pl),
                "right": lit_num(pr),
            }
        }
    ]
    vco["general"] = [{"properties": {"keepLayerOrder": lit_bool(keep_layer_order)}}]
    return vco


def _pos(x: float, y: float, w: float, h: float, z: int) -> dict[str, Any]:
    return {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z}


# ---------------------------------------------------------------------------
# Visual Builders
# ---------------------------------------------------------------------------
def build_static_logo(visual_id: str, z: int, schema_url: str | None = None) -> dict[str, Any]:
    """Static ACCIONA_Logo.png positioned at (1732, 6, 148x36) above the theme Mode Pill."""
    return {
        "$schema": schema_url or VISUAL_SCHEMA,
        "name": visual_id,
        "position": _pos(1732, 6, 148, 36, z),
        "visual": {
            "visualType": "image",
            "objects": {
                "image": [
                    {
                        "properties": {
                            "sourceFile": {
                                "image": {
                                    "name": lit_str(ACCIONA_LOGO_ASSET),
                                    "url": {
                                        "expr": {
                                            "ResourcePackageItem": {
                                                "PackageName": "RegisteredResources",
                                                "PackageType": 1,
                                                "ItemName": ACCIONA_LOGO_ASSET,
                                            }
                                        }
                                    },
                                    "scaling": lit_str("Normal"),
                                }
                            },
                            "fit": lit_str("Fit"),
                        }
                    }
                ]
            },
            "visualContainerObjects": _clean_vco(keep_layer_order=True),
            "drillFilterOtherVisuals": True,
        },
    }


def build_theme_rule(visual_id: str, y: float, z: int, schema_url: str | None = None) -> dict[str, Any]:
    """Full-width 4px theme-accent horizontal rule driven by ThemeDataColor(ColorId=2, Percent=0)."""
    return {
        "$schema": schema_url or VISUAL_SCHEMA,
        "name": visual_id,
        "position": _pos(0, y, 1920, 4, z),
        "visual": {
            "visualType": "shape",
            "objects": {
                "shape": [{"properties": {"tileShape": lit_str("rectangle")}}],
                "rotation": [{"properties": {"shapeAngle": lit_int(0)}}],
                "fill": [
                    {"properties": {"show": lit_bool(True)}},
                    {
                        "properties": {
                            "fillColor": theme_color(2, 0),
                            "transparency": lit_num(0),
                        },
                        "selector": {"id": "default"},
                    },
                ],
                "outline": [{"properties": {"show": lit_bool(False)}}],
                "text": [{"properties": {"show": lit_bool(False)}}],
            },
            "visualContainerObjects": _clean_vco(keep_layer_order=True),
            "drillFilterOtherVisuals": True,
        },
    }


def build_text_shape(
    visual_id: str,
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    text_spec: str | tuple[str, str],
    *,
    font_size: float = 17.0,
    font_family: str = FONT_SEMIBOLD,
    font_color: str = COLORS["dark_text"],
    h_align: str = "left",
    v_align: str = "middle",
    margins: tuple[int, int, int, int] = (0, 0, 0, 0),  # top, bottom, left, right
    fill_color: str | None = None,
    outline_color: str | None = None,
    outline_weight: float = 1.0,
    corner_radius: int | None = None,
    drop_shadow: str | None = None,
    is_hidden: bool = False,
    schema_url: str | None = None,
) -> dict[str, Any]:
    """Build a frameless or card-styled shape visual holding literal or measure-bound text."""
    shape_props: dict[str, Any] = {}
    if corner_radius is not None:
        shape_props["tileShape"] = lit_str("rectangleRoundedByPixel")
        shape_props["rectangleRoundedCurve"] = lit_int(corner_radius)
    else:
        shape_props["tileShape"] = lit_str("rectangle")

    if fill_color is not None:
        fill_block: list[dict[str, Any]] = [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "fillColor": solid_color(fill_color),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "default"},
            },
        ]
    else:
        fill_block = [{"properties": {"show": lit_bool(False)}}]

    if outline_color is not None:
        outline_block: list[dict[str, Any]] = [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "lineColor": solid_color(outline_color),
                    "weight": lit_num(outline_weight),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "default"},
            },
        ]
    else:
        outline_block = [{"properties": {"show": lit_bool(False)}}]

    mt, mb, ml, mr = margins
    text_expr = measure_expr(*text_spec) if isinstance(text_spec, tuple) else lit_str(text_spec)
    text_props: dict[str, Any] = {
        "text": text_expr,
        "fontColor": solid_color(font_color),
        "fontSize": lit_num(font_size),
        "fontFamily": lit_str(font_family),
        "horizontalAlignment": lit_str(h_align),
        "verticalAlignment": lit_str(v_align),
        "topMargin": lit_int(mt),
        "bottomMargin": lit_int(mb),
        "leftMargin": lit_int(ml),
        "rightMargin": lit_int(mr),
    }

    vis: dict[str, Any] = {
        "$schema": schema_url or VISUAL_SCHEMA,
        "name": visual_id,
        "position": _pos(x, y, w, h, z),
        "visual": {
            "visualType": "shape",
            "objects": {
                "shape": [{"properties": shape_props}],
                "rotation": [{"properties": {"shapeAngle": lit_int(0)}}],
                "fill": fill_block,
                "outline": outline_block,
                "text": [
                    {"properties": {"show": lit_bool(True)}},
                    {"properties": text_props, "selector": {"id": "default"}},
                ],
            },
            "visualContainerObjects": _clean_vco(drop_shadow=drop_shadow, keep_layer_order=True),
            "drillFilterOtherVisuals": True,
        },
    }
    if is_hidden:
        vis["isHidden"] = True
    return vis


def build_card_bg_shape(
    visual_id: str,
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    *,
    border_color: str = COLORS["card_border"],
    corner_radius: int = 12,
    drop_shadow: str | None = "card",
    top_left_caption: str | None = None,
    is_hidden: bool = False,
    schema_url: str | None = None,
) -> dict[str, Any]:
    """Rounded white surface card backdrop shape (for Home cards and Project Picker modal)."""
    if top_left_caption is not None:
        text_block: list[dict[str, Any]] = [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "text": lit_str(top_left_caption),
                    "fontColor": solid_color(COLORS["dark_text"]),
                    "fontSize": lit_num(11),
                    "fontFamily": lit_str(FONT_SEMIBOLD),
                    "horizontalAlignment": lit_str("left"),
                    "verticalAlignment": lit_str("top"),
                    "topMargin": lit_int(14),
                    "bottomMargin": lit_int(0),
                    "leftMargin": lit_int(20),
                    "rightMargin": lit_int(100),
                },
                "selector": {"id": "default"},
            },
        ]
    else:
        text_block = [{"properties": {"show": lit_bool(False)}}]

    vis: dict[str, Any] = {
        "$schema": schema_url or VISUAL_SCHEMA,
        "name": visual_id,
        "position": _pos(x, y, w, h, z),
        "visual": {
            "visualType": "shape",
            "objects": {
                "shape": [
                    {
                        "properties": {
                            "tileShape": lit_str("rectangleRoundedByPixel"),
                            "rectangleRoundedCurve": lit_int(corner_radius),
                        }
                    }
                ],
                "rotation": [{"properties": {"shapeAngle": lit_int(0)}}],
                "fill": [
                    {"properties": {"show": lit_bool(True)}},
                    {
                        "properties": {
                            "fillColor": solid_color(COLORS["white"]),
                            "transparency": lit_num(0),
                        },
                        "selector": {"id": "default"},
                    },
                ],
                "outline": [
                    {"properties": {"show": lit_bool(True)}},
                    {
                        "properties": {
                            "lineColor": solid_color(border_color),
                            "weight": lit_num(1),
                            "transparency": lit_num(0),
                        },
                        "selector": {"id": "default"},
                    },
                ],
                "text": text_block,
            },
            "visualContainerObjects": _clean_vco(drop_shadow=drop_shadow, keep_layer_order=True),
            "drillFilterOtherVisuals": True,
        },
    }
    if is_hidden:
        vis["isHidden"] = True
    return vis


def build_theme_section_title_shape(
    visual_id: str,
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    title_text: str,
    schema_url: str | None = None,
) -> dict[str, Any]:
    """Transparent shape whose visualContainerObjects.title inherits theme title_ink across all 3 modes."""
    return {
        "$schema": schema_url or VISUAL_SCHEMA,
        "name": visual_id,
        "position": _pos(x, y, w, h, z),
        "visual": {
            "visualType": "shape",
            "objects": {
                "shape": [{"properties": {"tileShape": lit_str("rectangle")}}],
                "rotation": [{"properties": {"shapeAngle": lit_int(0)}}],
                "fill": [{"properties": {"show": lit_bool(False)}}],
                "outline": [{"properties": {"show": lit_bool(False)}}],
                "text": [{"properties": {"show": lit_bool(False)}}],
            },
            "visualContainerObjects": _clean_vco(
                title_text=title_text,
                title_size=12.0,
                title_bold=True,
                keep_layer_order=True,
            ),
            "drillFilterOtherVisuals": True,
        },
    }


def build_analytical_page_nav(visual_id: str, schema_url: str | None = None) -> dict[str, Any]:
    """Single unsplit 11-tab horizontal pageNavigator driven by theme visualStyles.pageNavigator."""
    return {
        "$schema": schema_url or VISUAL_SCHEMA,
        "name": visual_id,
        "position": _pos(18, 76, 1884, 34, 26000),
        "visual": {
            "visualType": "pageNavigator",
            "objects": {
                "pages": [{"properties": {"showHiddenPages": lit_bool(False)}}],
                "layout": [
                    {
                        "properties": {
                            "orientation": lit_num(2),
                            "cellPadding": lit_int(3),
                        }
                    }
                ],
                "shape": [
                    {
                        "properties": {
                            "tileShape": lit_str("tabRoundTopCorners"),
                            "tabRoundCornerTop": lit_int(10),
                        },
                        "selector": {"id": "default"},
                    }
                ],
                # Intentionally OMIT fill, outline, and text.fontColor so 1-click theme switching
                # atomically swaps active fill AND contrasting text across Contract/Target/Development!
                "text": [
                    {
                        "properties": {
                            "fontSize": lit_num(9.5),
                            "fontFamily": lit_str(FONT_SEMIBOLD),
                        },
                        "selector": {"id": "default"},
                    }
                ],
            },
            "visualContainerObjects": _clean_vco(keep_layer_order=True),
            "drillFilterOtherVisuals": True,
        },
    }


def style_update_dropdown_slicer(existing: dict[str, Any]) -> dict[str, Any]:
    """Restyle header CurrentDate[UpdateDate] dropdown in-place, preserving query/sort/filter/syncGroup/selection."""
    vis = copy.deepcopy(existing)
    vis["position"] = _pos(550, 14, 182, 40, 17000)
    vis.pop("isHidden", None)

    vbody = vis["visual"]
    objs = vbody.setdefault("objects", {})
    objs["data"] = [{"properties": {"mode": lit_str("Dropdown")}}]
    objs["header"] = [{"properties": {"show": lit_bool(False)}}]

    # Preserve saved filter inside general[0].properties, update outlineColor to neutral #CBD5E1
    gen_list = objs.get("general") or [{"properties": {}}]
    gen_props = gen_list[0].setdefault("properties", {})
    gen_props["outlineColor"] = solid_color(COLORS["control_border"])
    gen_props.pop("outlineWeight", None)
    objs["general"] = gen_list

    objs["items"] = [
        {
            "properties": {
                "fontColor": solid_color(COLORS["dark_text"]),
                "fontFamily": lit_str(FONT_SEMIBOLD),
                "bold": lit_bool(False),
                "textSize": lit_num(11.5),
                "background": solid_color(COLORS["white"]),
            }
        }
    ]
    vbody["visualContainerObjects"] = _clean_vco(keep_layer_order=True)
    return vis


def style_select_project_button(existing: dict[str, Any]) -> dict[str, Any]:
    """Restyle 'Select Project ▾' pill button, preserving its Open Project Menu bookmark link."""
    vis = copy.deepcopy(existing)
    vis["position"] = _pos(1544, 16, 152, 36, 25000)
    vis.pop("isHidden", None)

    vbody = vis["visual"]
    vlink = vbody.get("visualContainerObjects", {}).get("visualLink")
    if not vlink:
        raise RuntimeError(f"Select Project button {vis['name']} is missing visualLink!")

    vbody["objects"] = {
        "shape": [
            {
                "properties": {
                    "tileShape": lit_str("rectangleRoundedByPixel"),
                    "rectangleRoundedCurve": lit_int(8),
                },
                "selector": {"id": "default"},
            }
        ],
        "icon": [
            {
                "properties": {"shapeType": lit_str("blank")},
                "selector": {"id": "default"},
            }
        ],
        "fill": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "fillColor": solid_color(COLORS["white"]),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {
                    "fillColor": solid_color(COLORS["subtle_bg"]),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "hover"},
            },
        ],
        "outline": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "lineColor": theme_color(2, 0),
                    "weight": lit_num(1.5),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {
                    "lineColor": theme_color(2, 0),
                    "weight": lit_num(2),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "hover"},
            },
        ],
        "text": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "text": lit_str("Select Project ▾"),
                    "fontSize": lit_num(10),
                    "fontFamily": lit_str(FONT_SEMIBOLD),
                    "fontColor": solid_color(COLORS["dark_text"]),
                    "horizontalAlignment": lit_str("center"),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {
                    "fontColor": theme_color(2, 0),
                },
                "selector": {"id": "hover"},
            },
        ],
    }
    vbody["visualContainerObjects"] = _clean_vco(keep_layer_order=True, visual_link=vlink)
    return vis


def style_close_menu_button(existing: dict[str, Any]) -> dict[str, Any]:
    """Restyle Project Picker '✕ Close' button, preserving its Close Project Menu bookmark link."""
    vis = copy.deepcopy(existing)
    vis["position"] = _pos(1808, 82, 80, 32, 57000)
    vis["isHidden"] = True

    vbody = vis["visual"]
    vlink = vbody.get("visualContainerObjects", {}).get("visualLink")
    if not vlink:
        raise RuntimeError(f"Close Project Menu button {vis['name']} is missing visualLink!")

    vbody["objects"] = {
        "shape": [
            {
                "properties": {
                    "tileShape": lit_str("rectangleRoundedByPixel"),
                    "rectangleRoundedCurve": lit_int(8),
                },
                "selector": {"id": "default"},
            }
        ],
        "icon": [
            {
                "properties": {"shapeType": lit_str("blank")},
                "selector": {"id": "default"},
            }
        ],
        "fill": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "fillColor": solid_color(COLORS["subtle_bg"]),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {
                    "fillColor": solid_color(COLORS["neutral"]),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "hover"},
            },
        ],
        "outline": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "lineColor": solid_color(COLORS["control_border"]),
                    "weight": lit_num(1),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {
                    "lineColor": solid_color(COLORS["slate_light"]),
                    "weight": lit_num(1),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "hover"},
            },
        ],
        "text": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "text": lit_str("✕ Close"),
                    "fontSize": lit_num(9.5),
                    "fontFamily": lit_str(FONT_SEMIBOLD),
                    "fontColor": solid_color(COLORS["slate"]),
                    "horizontalAlignment": lit_str("center"),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {
                    "fontColor": solid_color(COLORS["dark_text"]),
                },
                "selector": {"id": "hover"},
            },
        ],
    }
    vbody["visualContainerObjects"] = _clean_vco(keep_layer_order=True, visual_link=vlink)
    return vis


def style_state_slicer(
    existing: dict[str, Any],
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    *,
    font_size: float,
    is_hidden: bool,
) -> dict[str, Any]:
    """Restyle State advancedSlicerVisual while inheriting selection:selected fill/text from theme."""
    vis = copy.deepcopy(existing)
    vis["position"] = _pos(x, y, w, h, z)
    if is_hidden:
        vis["isHidden"] = True
    else:
        vis.pop("isHidden", None)

    vbody = vis["visual"]
    old_objs = vbody.get("objects", {})
    new_objs: dict[str, Any] = {}
    if "selection" in old_objs:
        new_objs["selection"] = copy.deepcopy(old_objs["selection"])
    if "general" in old_objs:
        new_objs["general"] = copy.deepcopy(old_objs["general"])
    else:
        new_objs["general"] = [{"properties": {}}]

    new_objs["shapeCustomRectangle"] = [
        {
            "properties": {
                "tileShape": lit_str("rectangleRoundedByPixel"),
                "rectangleRoundedCurve": lit_int(8),
                "rectangleRoundedCurveCustomStyle": lit_bool(False),
            },
            "selector": {"id": "default"},
        }
    ]
    new_objs["layout"] = [
        {
            "properties": {
                "rowCount": lit_int(1),
                "columnCount": lit_int(6),
                "cellPadding": lit_int(6),
            }
        }
    ]
    # Intentionally OMIT selection:selected in value/fillCustom/outline so theme drives active state!
    new_objs["value"] = [
        {
            "properties": {
                "horizontalAlignment": lit_str("center"),
                "fontFamily": lit_str(FONT_SEMIBOLD),
                "fontSize": lit_num(font_size),
                "fontColor": solid_color(COLORS["dark_text"]),
            },
            "selector": {"id": "default"},
        }
    ]
    new_objs["fillCustom"] = [
        {
            "properties": {
                "show": lit_bool(True),
                "fillColor": solid_color(COLORS["neutral"]),
                "transparency": lit_num(0),
            },
            "selector": {"id": "default"},
        },
        {
            "properties": {
                "show": lit_bool(True),
                "fillColor": solid_color(COLORS["neutral_hover"]),
                "transparency": lit_num(0),
            },
            "selector": {"id": "interaction:hover"},
        },
    ]
    new_objs["outline"] = [
        {
            "properties": {
                "show": lit_bool(True),
                "lineColor": solid_color(COLORS["control_border"]),
                "weight": lit_num(1),
            },
            "selector": {"id": "default"},
        },
        {
            "properties": {
                "show": lit_bool(True),
                "lineColor": solid_color(COLORS["slate_light"]),
                "weight": lit_num(1),
            },
            "selector": {"id": "interaction:hover"},
        },
    ]
    new_objs["padding"] = [
        {
            "properties": {
                "paddingSelection": lit_str("Custom"),
                "topMargin": lit_int(0),
                "bottomMargin": lit_int(0),
                "leftMargin": lit_int(0),
                "rightMargin": lit_int(0),
            },
            "selector": {"id": "default"},
        }
    ]

    vbody["objects"] = new_objs
    # Explicitly turn OFF container background/border/dropShadow/title inherited from advancedSlicerVisual theme!
    vbody["visualContainerObjects"] = _clean_vco(keep_layer_order=True)
    return vis


def style_project_slicer(
    existing: dict[str, Any],
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    *,
    font_size: float,
    cell_padding: int,
    is_hidden: bool,
) -> dict[str, Any]:
    """Restyle Project advancedSlicerVisual preserving Project Has Data Bottom accentBar and theme selection."""
    vis = copy.deepcopy(existing)
    vis["position"] = _pos(x, y, w, h, z)
    if is_hidden:
        vis["isHidden"] = True
    else:
        vis.pop("isHidden", None)

    vbody = vis["visual"]
    old_objs = vbody.get("objects", {})
    if "accentBar" not in old_objs:
        raise RuntimeError(f"Project slicer {vis['name']} is missing accentBar conditional formatting!")

    new_objs: dict[str, Any] = {}
    if "selection" in old_objs:
        new_objs["selection"] = copy.deepcopy(old_objs["selection"])
    if "general" in old_objs:
        new_objs["general"] = copy.deepcopy(old_objs["general"])
    else:
        new_objs["general"] = [{"properties": {}}]

    new_objs["shapeCustomRectangle"] = [
        {
            "properties": {
                "tileShape": lit_str("rectangleRoundedByPixel"),
                "rectangleRoundedCurve": lit_int(10),
                "rectangleRoundedCurveCustomStyle": lit_bool(False),
            },
            "selector": {"id": "default"},
        }
    ]
    new_objs["layout"] = [
        {
            "properties": {
                "rowCount": lit_int(6),
                "columnCount": lit_int(4),
                "cellPadding": lit_int(cell_padding),
            }
        }
    ]
    # Intentionally OMIT selection:selected in value/fillCustom/outline so theme drives active state!
    new_objs["value"] = [
        {
            "properties": {
                "horizontalAlignment": lit_str("center"),
                "fontFamily": lit_str(FONT_SEMIBOLD),
                "fontSize": lit_num(font_size),
                "textWrap": lit_bool(True),
                "fontColor": solid_color(COLORS["dark_text"]),
            },
            "selector": {"id": "default"},
        }
    ]
    new_objs["fillCustom"] = [
        {
            "properties": {
                "show": lit_bool(True),
                "fillColor": solid_color(COLORS["white"]),
                "transparency": lit_num(0),
            },
            "selector": {"id": "default"},
        },
        {
            "properties": {
                "show": lit_bool(True),
                "fillColor": solid_color(COLORS["subtle_bg"]),
                "transparency": lit_num(0),
            },
            "selector": {"id": "interaction:hover"},
        },
    ]
    new_objs["outline"] = [
        {
            "properties": {
                "show": lit_bool(True),
                "lineColor": solid_color(COLORS["card_border"]),
                "weight": lit_num(1),
            },
            "selector": {"id": "default"},
        },
        {
            "properties": {
                "show": lit_bool(True),
                "lineColor": solid_color(COLORS["slate_light"]),
                "weight": lit_num(1),
            },
            "selector": {"id": "interaction:hover"},
        },
    ]
    new_objs["padding"] = [
        {
            "properties": {
                "paddingSelection": lit_str("Custom"),
                "topMargin": lit_int(4),
                "bottomMargin": lit_int(4),
                "leftMargin": lit_int(4),
                "rightMargin": lit_int(4),
            },
            "selector": {"id": "default"},
        }
    ]

    # Preserve exact Project Has Data accentBar binding, tidying bottom bar width to 5px
    accent_bar = copy.deepcopy(old_objs["accentBar"])
    for entry in accent_bar:
        props = entry.get("properties", {})
        if "width" in props:
            props["width"] = lit_num(5)
    new_objs["accentBar"] = accent_bar

    vbody["objects"] = new_objs
    vbody["visualContainerObjects"] = _clean_vco(keep_layer_order=True)
    return vis


def build_dt_back_button(visual_id: str, schema_url: str | None = None) -> dict[str, Any]:
    """44x44 back-arrow actionButton using ThemeDataColor(ColorId=2) for 3-mode accent alignment."""
    return {
        "$schema": schema_url or VISUAL_SCHEMA,
        "name": visual_id,
        "position": _pos(12, 12, 44, 44, 1000),
        "visual": {
            "visualType": "actionButton",
            "objects": {
                "icon": [
                    {
                        "properties": {
                            "shapeType": lit_str("back"),
                            "lineColor": theme_color(2, 0),
                            "lineWeight": lit_num(2.5),
                        },
                        "selector": {"id": "default"},
                    },
                    {
                        "properties": {
                            "shapeType": lit_str("back"),
                            "lineColor": solid_color(COLORS["slate"]),
                            "lineWeight": lit_num(2.5),
                        },
                        "selector": {"id": "hover"},
                    },
                ],
                "text": [{"properties": {"show": lit_bool(False)}}],
                "fill": [{"properties": {"show": lit_bool(False)}}],
                "outline": [{"properties": {"show": lit_bool(False)}}],
                "glow": [{"properties": {"show": lit_bool(False)}}],
                "shadow": [{"properties": {"show": lit_bool(False)}}],
            },
            "visualContainerObjects": _clean_vco(
                keep_layer_order=True,
                visual_link=[
                    {
                        "properties": {
                            "show": lit_bool(True),
                            "type": lit_str("Back"),
                        }
                    }
                ],
            ),
            "drillFilterOtherVisuals": True,
        },
    }


# ---------------------------------------------------------------------------
# Page Patchers
# ---------------------------------------------------------------------------
def build_home_updates(pages_dir: Path) -> dict[Path, dict[str, Any]]:
    """Build all Home landing page visual updates (17 -> 19 visuals)."""
    pdir = pages_dir / HOME_PAGE_ID
    vdir = pdir / "visuals"
    rel_base = Path("pages") / HOME_PAGE_ID / "visuals"

    def load_vis(vid: str) -> dict[str, Any]:
        return _read_json(vdir / vid / "visual.json")

    updates: dict[Path, dict[str, Any]] = {}

    # 1. NEW left header title & NEW 4px theme rule
    updates[rel_base / HOME_HEADER_TITLE_ID / "visual.json"] = build_text_shape(
        HOME_HEADER_TITLE_ID,
        24, 12, 480, 48, 12000,
        "PROGRAMME REVIEW",
        font_size=20.0,
        font_family=FONT_SEMIBOLD,
        font_color=COLORS["dark_text"],
        h_align="left",
        v_align="middle",
    )
    updates[rel_base / HOME_HEADER_RULE_ID / "visual.json"] = build_theme_rule(
        HOME_HEADER_RULE_ID, y=70, z=17000
    )

    # 2. Top-right ACCIONA Logo (static RegisteredResources/ACCIONA_Logo.png)
    logo_cur = load_vis(HOME_IDS["logo"])
    updates[rel_base / HOME_IDS["logo"] / "visual.json"] = build_static_logo(
        HOME_IDS["logo"], z=14000, schema_url=logo_cur.get("$schema")
    )

    # 3. Datalake Symbol icon (preserve measure imageData binding)
    dl_icon = copy.deepcopy(load_vis(HOME_IDS["datalake_icon"]))
    dl_icon["position"] = _pos(1342, 21, 22, 22, 15000)
    dl_icon["visual"]["visualContainerObjects"] = _clean_vco(keep_layer_order=True)
    updates[rel_base / HOME_IDS["datalake_icon"] / "visual.json"] = dl_icon

    # 4. Datalake Refresh Note (frameless muted metadata flush beside icon)
    dl_note_cur = load_vis(HOME_IDS["refresh_note"])
    updates[rel_base / HOME_IDS["refresh_note"] / "visual.json"] = build_text_shape(
        HOME_IDS["refresh_note"],
        1368, 17, 326, 30, 16000,
        ("Dynamic Titles & Formatting", "Datalake Refresh Note"),
        font_size=9.5,
        font_family=FONT_SEMIBOLD,
        font_color=COLORS["muted"],
        h_align="left",
        v_align="middle",
        schema_url=dl_note_cur.get("$schema"),
    )

    # 5. SelectedTitle context prompt bar
    sel_cur = load_vis(HOME_IDS["selected_title"])
    updates[rel_base / HOME_IDS["selected_title"] / "visual.json"] = build_text_shape(
        HOME_IDS["selected_title"],
        24, 88, 1140, 46, 7000,
        ("Dynamic Titles & Formatting", "SelectedTitle"),
        font_size=16.0,
        font_family=FONT_SEMIBOLD,
        font_color=COLORS["dark_text"],
        h_align="left",
        v_align="middle",
        margins=(0, 0, 16, 16),
        fill_color=COLORS["white"],
        outline_color=COLORS["card_border"],
        outline_weight=1.0,
        corner_radius=10,
        drop_shadow="card",
        schema_url=sel_cur.get("$schema"),
    )

    # 6. Clear Filters button (preserve Clear Filters bookmark visualLink)
    cf = copy.deepcopy(load_vis(HOME_IDS["clear_filters"]))
    cf["position"] = _pos(1180, 92, 144, 38, 9000)
    cf_vlink = cf["visual"].get("visualContainerObjects", {}).get("visualLink")
    if not cf_vlink:
        raise RuntimeError("Home Clear Filters button is missing visualLink!")
    cf["visual"]["objects"] = {
        "shape": [
            {
                "properties": {
                    "tileShape": lit_str("rectangleRoundedByPixel"),
                    "rectangleRoundedCurve": lit_int(8),
                },
                "selector": {"id": "default"},
            }
        ],
        # Built-in eraser glyph (the icon of Power BI's "Clear all slicers" button), left of the text;
        # the action stays the Clear Filters bookmark link.
        "icon": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "shapeType": lit_str("clearAllSlicers"),
                    "placement": lit_str("left"),
                    "iconSize": lit_num(18),
                    "lineColor": theme_color(2, 0),
                    "lineWeight": lit_int(2),
                    "lineTransparency": lit_num(0),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {"lineColor": solid_color(COLORS["slate"])},
                "selector": {"id": "hover"},
            },
        ],
        "fill": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "fillColor": solid_color(COLORS["white"]),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {
                    "fillColor": solid_color(COLORS["subtle_bg"]),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "hover"},
            },
        ],
        "outline": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "lineColor": theme_color(2, 0),
                    "weight": lit_num(1.5),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {
                    "lineColor": theme_color(2, 0),
                    "weight": lit_num(1.5),
                    "transparency": lit_num(0),
                },
                "selector": {"id": "hover"},
            },
        ],
        "text": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "text": lit_str("Clear Filters"),
                    "fontSize": lit_num(10.5),
                    "fontFamily": lit_str(FONT_SEMIBOLD),
                    "fontColor": solid_color(COLORS["slate"]),
                    "horizontalAlignment": lit_str("center"),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {
                    "fontColor": theme_color(2, 0),
                },
                "selector": {"id": "hover"},
            },
        ],
    }
    cf["visual"]["visualContainerObjects"] = _clean_vco(keep_layer_order=True, visual_link=cf_vlink)
    updates[rel_base / HOME_IDS["clear_filters"] / "visual.json"] = cf

    # 7. Card 1 — PROGRAMME UPDATE
    c1_bg_cur = load_vis(HOME_IDS["card1_bg"])
    updates[rel_base / HOME_IDS["card1_bg"] / "visual.json"] = build_card_bg_shape(
        HOME_IDS["card1_bg"], 24, 150, 1300, 166, 1000, schema_url=c1_bg_cur.get("$schema")
    )
    c1_ttl_cur = load_vis(HOME_IDS["card1_title"])
    updates[rel_base / HOME_IDS["card1_title"] / "visual.json"] = build_theme_section_title_shape(
        HOME_IDS["card1_title"], 44, 160, 500, 30, 2000, "PROGRAMME UPDATE", schema_url=c1_ttl_cur.get("$schema")
    )

    # UpdateDate horizontal tile slicer (preserve query/sort/filter/syncGroup/selection)
    upd = copy.deepcopy(load_vis(HOME_IDS["update_slicer"]))
    upd["position"] = _pos(44, 198, 1260, 102, 3000)
    u_objs = upd["visual"].setdefault("objects", {})
    u_objs["data"] = [{"properties": {"mode": lit_str("Basic")}}]
    u_objs["header"] = [{"properties": {"show": lit_bool(False)}}]
    u_gen = u_objs.get("general") or [{"properties": {}}]
    u_gen_props = u_gen[0].setdefault("properties", {})
    u_gen_props["orientation"] = lit_num(1)
    u_gen_props["responsive"] = lit_bool(True)
    u_gen_props["outlineColor"] = solid_color(COLORS["control_border"])
    u_objs["general"] = u_gen
    u_objs["items"] = [
        {
            "properties": {
                "fontFamily": lit_str(FONT_SEMIBOLD),
                "textSize": lit_num(10.5),
                "fontColor": solid_color(COLORS["dark_text"]),
                "padding": lit_num(4),
            }
        }
    ]
    upd["visual"]["visualContainerObjects"] = _clean_vco(keep_layer_order=True)
    updates[rel_base / HOME_IDS["update_slicer"] / "visual.json"] = upd

    # 8. Card 2 — STATE / PROJECT
    c2_bg_cur = load_vis(HOME_IDS["card2_bg"])
    updates[rel_base / HOME_IDS["card2_bg"] / "visual.json"] = build_card_bg_shape(
        HOME_IDS["card2_bg"], 24, 332, 1300, 720, 1000, schema_url=c2_bg_cur.get("$schema")
    )
    c2_ttl_cur = load_vis(HOME_IDS["card2_title"])
    updates[rel_base / HOME_IDS["card2_title"] / "visual.json"] = build_theme_section_title_shape(
        HOME_IDS["card2_title"], 44, 342, 500, 30, 2000, "STATE / PROJECT", schema_url=c2_ttl_cur.get("$schema")
    )
    updates[rel_base / HOME_IDS["state_slicer"] / "visual.json"] = style_state_slicer(
        load_vis(HOME_IDS["state_slicer"]),
        44, 382, 1260, 68, 3000,
        font_size=12.0,
        is_hidden=False,
    )
    updates[rel_base / HOME_IDS["project_slicer"] / "visual.json"] = style_project_slicer(
        load_vis(HOME_IDS["project_slicer"]),
        44, 462, 1260, 534, 3000,
        font_size=12.0,
        cell_padding=8,
        is_hidden=False,
    )

    # Footnote textbox
    foot = copy.deepcopy(load_vis(HOME_IDS["footnote"]))
    foot["position"] = _pos(44, 1006, 1260, 34, 4000)
    foot["visual"]["objects"] = {
        "general": [
            {
                "properties": {
                    "paragraphs": [
                        {
                            "textRuns": [
                                {
                                    "value": "Projects available for the selected month appear in green.",
                                    "textStyle": {
                                        "fontFamily": "Segoe UI",
                                        "fontSize": "10.5pt",
                                        "color": COLORS["muted"],
                                    },
                                }
                            ]
                        }
                    ]
                }
            }
        ]
    }
    foot["visual"]["visualContainerObjects"] = _clean_vco(keep_layer_order=True)
    updates[rel_base / HOME_IDS["footnote"] / "visual.json"] = foot

    # 9. Right-hand vertical launch panel pageNavigator ('REPORT PAGES')
    nav_cur = load_vis(HOME_IDS["launch_nav"])
    launch_nav: dict[str, Any] = {
        "$schema": nav_cur.get("$schema", VISUAL_SCHEMA),
        "name": HOME_IDS["launch_nav"],
        "position": _pos(1344, 88, 552, 964, 5000),
        "visual": {
            "visualType": "pageNavigator",
            "objects": {
                "layout": [
                    {
                        "properties": {
                            "orientation": lit_num(1),
                            "cellPadding": lit_int(8),
                        }
                    }
                ],
                "pages": [
                    {
                        "properties": {"showPage": lit_bool(False)},
                        "selector": {"id": HOME_PAGE_ID},
                    },
                    {"properties": {"showHiddenPages": lit_bool(False)}},
                ],
                "shape": [
                    {
                        "properties": {
                            "tileShape": lit_str("rectangleRoundedByPixel"),
                            "rectangleRoundedCurve": lit_int(10),
                        },
                        "selector": {"id": "default"},
                    }
                ],
                # OMIT fill, outline, and text.fontColor so 3-theme pageNavigator styles drive all states!
                "text": [
                    {
                        "properties": {
                            "fontSize": lit_num(12),
                            "fontFamily": lit_str(FONT_SEMIBOLD),
                        },
                        "selector": {"id": "default"},
                    }
                ],
            },
            "visualContainerObjects": _clean_vco(
                show_background=True,
                bg_color=COLORS["white"],
                show_border=True,
                border_color=COLORS["card_border"],
                border_radius=12,
                border_width=1,
                drop_shadow="card",
                padding=(14, 14, 16, 16),
                title_text="REPORT PAGES",
                title_size=12.0,
                title_bold=True,
                keep_layer_order=True,
            ),
            "drillFilterOtherVisuals": True,
        },
    }
    updates[rel_base / HOME_IDS["launch_nav"] / "visual.json"] = launch_nav

    # 10. Hidden Home reset slicers: clean legacy ColorId: 9 fontColor & ColorId: 2 outlineColor,
    #     and wire missing syncGroup 'actv_code_name' on 67844db4aa0b44856794.
    for key in ("hidden_level2", "hidden_rsrc", "hidden_actv"):
        hid_id = HOME_IDS[key]
        hs = copy.deepcopy(load_vis(hid_id))
        h_objs = hs["visual"].setdefault("objects", {})
        if h_objs.get("items"):
            h_objs["items"][0].setdefault("properties", {})["fontColor"] = solid_color(COLORS["dark_text"])
        if h_objs.get("general"):
            h_objs["general"][0].setdefault("properties", {})["outlineColor"] = solid_color(COLORS["control_border"])
        if key == "hidden_actv":
            hs["visual"]["syncGroup"] = {
                "groupName": "actv_code_name",
                "fieldChanges": True,
                "filterChanges": True,
            }
        hs["isHidden"] = True
        updates[rel_base / hid_id / "visual.json"] = hs

    return updates


def build_analytical_updates(pages_dir: Path) -> dict[Path, dict[str, Any]]:
    """Build chrome & Project Picker overlay updates for all 10 analytical pages."""
    updates: dict[Path, dict[str, Any]] = {}

    for spec in ANALYTICAL_PAGES:
        pid = spec["page_id"]
        vdir = pages_dir / pid / "visuals"
        rel_base = Path("pages") / pid / "visuals"

        def load_vis(vid: str) -> dict[str, Any]:
            return _read_json(vdir / vid / "visual.json")

        # 1. Left Header Title(s)
        for tid, text_spec, is_hid, tz in spec["titles"]:
            t_cur = load_vis(tid)
            updates[rel_base / tid / "visual.json"] = build_text_shape(
                tid,
                18, 8, 520, 54, tz,
                text_spec,
                font_size=17.0,
                font_family=FONT_SEMIBOLD,
                font_color=COLORS["dark_text"],
                h_align="left",
                v_align="middle",
                is_hidden=is_hid,
                schema_url=t_cur.get("$schema"),
            )

        # 2. Synced UpdateDate Dropdown
        upd_id = spec["update_slicer"]
        updates[rel_base / upd_id / "visual.json"] = style_update_dropdown_slicer(load_vis(upd_id))

        # 3. 3-Line Right Metadata Stack
        sel_id, dd_id, file_id = spec["meta"]
        meta_specs = [
            (sel_id, 6, 19000, ("Dynamic Titles & Formatting", "SelectedTitle"), 10.5, FONT_SEMIBOLD, COLORS["dark_text"]),
            (dd_id, 25, 19001, ("Dynamic Titles & Formatting", "Data Date Title"), 9.5, FONT_SEGOE, COLORS["muted"]),
            (file_id, 44, 19002, ("Dynamic Titles & Formatting", "SelectedFile"), 9.5, FONT_SEGOE, COLORS["muted"]),
        ]
        for mid, my, mz, m_meas, m_size, m_font, m_col in meta_specs:
            m_cur = load_vis(mid)
            updates[rel_base / mid / "visual.json"] = build_text_shape(
                mid,
                744, my, 790, 19, mz,
                m_meas,
                font_size=m_size,
                font_family=m_font,
                font_color=m_col,
                h_align="right",
                v_align="middle",
                schema_url=m_cur.get("$schema"),
            )

        # 4. Select Project ▾ pill button
        btn_id = spec["select_btn"]
        updates[rel_base / btn_id / "visual.json"] = style_select_project_button(load_vis(btn_id))

        # 5. Static ACCIONA Logo
        logo_id = spec["logo"]
        logo_cur = load_vis(logo_id)
        updates[rel_base / logo_id / "visual.json"] = build_static_logo(
            logo_id, z=27001, schema_url=logo_cur.get("$schema")
        )

        # 6. Single Unsplit 11-Tab Horizontal pageNavigator
        nav_id = spec["page_nav"]
        nav_cur = load_vis(nav_id)
        updates[rel_base / nav_id / "visual.json"] = build_analytical_page_nav(
            nav_id, schema_url=nav_cur.get("$schema")
        )

        # 7. Full-width 4px Theme-Accent Rule
        rule_id = spec["rule"]
        rule_cur = load_vis(rule_id)
        updates[rel_base / rule_id / "visual.json"] = build_theme_rule(
            rule_id, y=110, z=27000, schema_url=rule_cur.get("$schema")
        )

        # 8. 4-Visual Project Picker Overlay (z=54000..57000, hidden)
        menu_bg, menu_state, menu_proj, menu_close = spec["menu"]
        bg_cur = load_vis(menu_bg)
        updates[rel_base / menu_bg / "visual.json"] = build_card_bg_shape(
            menu_bg,
            988, 72, 920, 500, 54000,
            border_color=COLORS["control_border"],
            corner_radius=12,
            drop_shadow="modal",
            top_left_caption="SELECT PROJECT",
            is_hidden=True,
            schema_url=bg_cur.get("$schema"),
        )
        updates[rel_base / menu_state / "visual.json"] = style_state_slicer(
            load_vis(menu_state),
            1008, 122, 880, 60, 55000,
            font_size=11.0,
            is_hidden=True,
        )
        updates[rel_base / menu_proj / "visual.json"] = style_project_slicer(
            load_vis(menu_proj),
            1008, 192, 880, 360, 56000,
            font_size=11.0,
            cell_padding=6,
            is_hidden=True,
        )
        updates[rel_base / menu_close / "visual.json"] = style_close_menu_button(load_vis(menu_close))

    return updates


def _extract_shape_text_spec(vis: dict[str, Any]) -> tuple[str | None, tuple[str, str] | None]:
    for entry in vis.get("visual", {}).get("objects", {}).get("text", []):
        props = entry.get("properties", {})
        if "text" in props:
            expr = props["text"].get("expr", {})
            if "Literal" in expr:
                val = expr["Literal"]["Value"]
                if len(val) >= 2 and val[0] == "'" and val[-1] == "'":
                    val = val[1:-1].replace("''", "'")
                return val, None
            if "Measure" in expr:
                m = expr["Measure"]
                return None, (m["Expression"]["SourceRef"]["Entity"], m["Property"])
    return None, None


def build_drill_through_updates(pages_dir: Path) -> dict[Path, dict[str, Any]]:
    """Build chrome + P6WBSMatrix position-only updates for all 10 hidden drill-through pages."""
    updates: dict[Path, dict[str, Any]] = {}

    for pid in DRILL_THROUGH_PAGE_IDS:
        vdir = pages_dir / pid / "visuals"
        rel_base = Path("pages") / pid / "visuals"
        rule_id = make_id(f"{pid}:chrome:rule")

        visuals = {vf.parent.name: _read_json(vf) for vf in sorted(vdir.glob("*/visual.json"))}

        back_id: str | None = None
        logo_id: str | None = None
        title_id: str | None = None
        title_text: str | None = None
        ctx_id: str | None = None
        dd_id: str | None = None
        file_id: str | None = None
        hdr_id: str | None = None
        hdr_meas: tuple[str, str] | None = None
        matrix_id: str | None = None
        hidden_slicers: list[str] = []

        for vid, vobj in visuals.items():
            if vid == rule_id:
                continue
            vt = vobj.get("visual", {}).get("visualType")
            if vt == "actionButton":
                back_id = vid
            elif vt == "image":
                logo_id = vid
            elif vt == "advancedSlicerVisual":
                hidden_slicers.append(vid)
            elif vt and vt.startswith("P6WBSMatrix"):
                matrix_id = vid
            elif vt == "shape":
                lit_val, meas_val = _extract_shape_text_spec(vobj)
                if lit_val is not None:
                    title_id = vid
                    title_text = lit_val
                elif meas_val is not None:
                    _, prop = meas_val
                    if prop == "SM Drill Context":
                        ctx_id = vid
                    elif prop == "SM Drill Data Date":
                        dd_id = vid
                    elif prop == "SM Drill Source File":
                        file_id = vid
                    elif prop.endswith(" Header"):
                        hdr_id = vid
                        hdr_meas = meas_val

        missing = [
            k for k, val in [
                ("back", back_id), ("logo", logo_id), ("title", title_id),
                ("ctx", ctx_id), ("dd", dd_id), ("file", file_id),
                ("header", hdr_id), ("matrix", matrix_id),
            ]
            if val is None
        ]
        if missing or len(hidden_slicers) != 2:
            raise RuntimeError(
                f"Drill-through page {pid} unexpected visual inventory: missing={missing}, hidden_slicers={hidden_slicers}"
            )

        assert back_id and logo_id and title_id and title_text is not None
        assert ctx_id and dd_id and file_id and hdr_id and hdr_meas and matrix_id

        # 1. Back button
        updates[rel_base / back_id / "visual.json"] = build_dt_back_button(
            back_id, schema_url=visuals[back_id].get("$schema")
        )
        # 2. Frameless left title
        updates[rel_base / title_id / "visual.json"] = build_text_shape(
            title_id,
            64, 8, 860, 54, 2000,
            title_text,
            font_size=17.0,
            font_family=FONT_SEMIBOLD,
            font_color=COLORS["dark_text"],
            h_align="left",
            v_align="middle",
            schema_url=visuals[title_id].get("$schema"),
        )
        # 3. 3-line right metadata
        dt_meta = [
            (ctx_id, 6, 3000, ("XER Metrics", "SM Drill Context"), 10.5, FONT_SEMIBOLD, COLORS["dark_text"]),
            (dd_id, 25, 3100, ("XER Metrics", "SM Drill Data Date"), 9.5, FONT_SEGOE, COLORS["muted"]),
            (file_id, 44, 3200, ("XER Metrics", "SM Drill Source File"), 9.5, FONT_SEGOE, COLORS["muted"]),
        ]
        for mid, my, mz, m_meas, m_size, m_font, m_col in dt_meta:
            updates[rel_base / mid / "visual.json"] = build_text_shape(
                mid,
                936, my, 764, 19, mz,
                m_meas,
                font_size=m_size,
                font_family=m_font,
                font_color=m_col,
                h_align="right",
                v_align="middle",
                schema_url=visuals[mid].get("$schema"),
            )
        # 4. Static ACCIONA Logo
        updates[rel_base / logo_id / "visual.json"] = build_static_logo(
            logo_id, z=27001, schema_url=visuals[logo_id].get("$schema")
        )
        # 5. NEW 4px theme-accent rule
        updates[rel_base / rule_id / "visual.json"] = build_theme_rule(
            rule_id, y=70, z=5000
        )
        # 6. Rounded white SM Drill * Header strip
        updates[rel_base / hdr_id / "visual.json"] = build_text_shape(
            hdr_id,
            18, 80, 1884, 40, 6000,
            hdr_meas,
            font_size=14.0,
            font_family=FONT_SEMIBOLD,
            font_color=COLORS["dark_text"],
            h_align="left",
            v_align="middle",
            margins=(0, 0, 12, 12),
            fill_color=COLORS["white"],
            outline_color=COLORS["card_border"],
            outline_weight=1.0,
            corner_radius=8,
            schema_url=visuals[hdr_id].get("$schema"),
        )
        # 7. P6WBSMatrix: update POSITION ONLY (leave internal wbsBands/objects to Wave 2B)
        mat = copy.deepcopy(visuals[matrix_id])
        mat["position"] = _pos(18, 128, 1884, 940, 11000)
        updates[rel_base / matrix_id / "visual.json"] = mat
        # Hidden synced State & Project slicers intentionally untouched!

    return updates


# ---------------------------------------------------------------------------
# Bookmark Hygiene
# ---------------------------------------------------------------------------
def _build_scoped_menu_bookmark(
    existing: dict[str, Any],
    page_id: str,
    menu_ids: tuple[str, str, str, str],
    *,
    is_close: bool,
) -> dict[str, Any]:
    bg_id, state_id, proj_id, close_id = menu_ids
    types = [
        (bg_id, "shape"),
        (state_id, "advancedSlicerVisual"),
        (proj_id, "advancedSlicerVisual"),
        (close_id, "actionButton"),
    ]
    vcs: dict[str, Any] = {}
    for vid, vtype in types:
        sv: dict[str, Any] = {"visualType": vtype, "objects": {}}
        if is_close:
            sv["display"] = {"mode": "hidden"}
        vcs[vid] = {"singleVisual": sv}

    return {
        "$schema": existing.get("$schema", BOOKMARK_SCHEMA),
        "displayName": existing["displayName"],
        "name": existing["name"],
        "options": {
            "applyOnlyToTargetVisuals": True,
            "targetVisualNames": [bg_id, state_id, proj_id, close_id],
            "suppressActiveSection": True,
            "suppressData": True,
        },
        "explorationState": {
            "version": "1.0",
            "activeSection": page_id,
            "sections": {
                page_id: {
                    "visualContainers": vcs,
                }
            },
        },
    }


def build_bookmark_updates(
    definition_dir: Path,
    page_visual_types: dict[str, dict[str, str]],
) -> tuple[dict[Path, dict[str, Any]], list[Path]]:
    """Build all bookmark hygiene updates and list of orphaned bookmark files to remove."""
    bdir = definition_dir / "bookmarks"
    updates: dict[Path, dict[str, Any]] = {}
    deletions: list[Path] = []

    # 1. Remove 2 orphaned LinkedSite Events bookmarks from bookmarks.json and disk
    meta_rel = Path("bookmarks") / "bookmarks.json"
    bm_meta = _read_json(definition_dir / meta_rel)
    bm_meta["items"] = [
        item for item in bm_meta.get("items", []) if item.get("name") not in ORPHAN_BOOKMARK_IDS
    ]
    updates[meta_rel] = bm_meta

    for oid in ORPHAN_BOOKMARK_IDS:
        rel = Path("bookmarks") / f"{oid}.bookmark.json"
        if (definition_dir / rel).exists():
            deletions.append(rel)

    # Load all surviving bookmarks
    bookmarks: dict[str, dict[str, Any]] = {}
    for bf in sorted(bdir.glob("*.bookmark.json")):
        b = _read_json(bf)
        if b["name"] in ORPHAN_BOOKMARK_IDS:
            continue
        bookmarks[b["name"]] = b

    # 2. Scope Summary, Programme, Gantt, Completion Progress, Schedule Adherence Project Menu bookmarks
    for spec in ANALYTICAL_PAGES:
        if not spec["scope_menu_bms"]:
            continue
        open_id, close_id = spec["menu_bms"]
        bookmarks[open_id] = _build_scoped_menu_bookmark(
            bookmarks[open_id], spec["page_id"], spec["menu"], is_close=False
        )
        bookmarks[close_id] = _build_scoped_menu_bookmark(
            bookmarks[close_id], spec["page_id"], spec["menu"], is_close=True
        )

    # 3. Remove dangling target 84866ab77b4a247fc84b from Analysis 3 view bookmarks
    for bid in ANALYSIS_VIEW_BOOKMARKS:
        bm = copy.deepcopy(bookmarks[bid])
        opts = bm.get("options", {})
        if "targetVisualNames" in opts:
            opts["targetVisualNames"] = [
                v for v in opts["targetVisualNames"] if v != ANALYSIS_DANGLING_VISUAL_ID
            ]
        for sdata in bm.get("explorationState", {}).get("sections", {}).values():
            sdata.get("visualContainers", {}).pop(ANALYSIS_DANGLING_VISUAL_ID, None)
        bookmarks[bid] = bm

    # 4. Register Sched. Metrics 3 metadata shapes in Metric Guide & Project Menu bookmarks
    for bid, hide_meta in SCHED_METRICS_BOOKMARK_META_MODE.items():
        bm = copy.deepcopy(bookmarks[bid])
        opts = bm.setdefault("options", {})
        tvn = opts.setdefault("targetVisualNames", [])
        vcs = bm["explorationState"]["sections"][SCHED_METRICS_PAGE_ID]["visualContainers"]
        for mid in SCHED_METRICS_META_IDS:
            if mid not in tvn:
                tvn.append(mid)
            sv: dict[str, Any] = {"visualType": "shape", "objects": {}}
            if hide_meta:
                sv["display"] = {"mode": "hidden"}
            vcs[mid] = {"singleVisual": sv}
        bookmarks[bid] = bm

    # 5. Synchronise any drifted visualType entries (e.g., HOME_NAV shape, Programme P6WBSMatrix/menu)
    for bid, bm in list(bookmarks.items()):
        bm_copy = copy.deepcopy(bm)
        for sid, sdata in bm_copy.get("explorationState", {}).get("sections", {}).items():
            pv = page_visual_types.get(sid, {})
            for vid, vc in sdata.get("visualContainers", {}).items():
                if vid in pv and "singleVisual" in vc:
                    actual_vt = pv[vid]
                    if actual_vt != "visualGroup" and vc["singleVisual"].get("visualType") != actual_vt:
                        vc["singleVisual"]["visualType"] = actual_vt
        bookmarks[bid] = bm_copy

    # Collect all managed bookmarks (always include managed IDs so --check verifies BOM & drift deterministically)
    managed_ids: set[str] = set(ANALYSIS_VIEW_BOOKMARKS) | set(SCHED_METRICS_BOOKMARK_META_MODE.keys())
    for spec in ANALYTICAL_PAGES:
        if spec["scope_menu_bms"]:
            managed_ids.update(spec["menu_bms"])
    for bid, bm in bookmarks.items():
        rel = Path("bookmarks") / f"{bid}.bookmark.json"
        orig = _read_json(definition_dir / rel)
        if bid in managed_ids or orig != bm:
            updates[rel] = bm

    return updates, deletions


# ---------------------------------------------------------------------------
# I/O & Validation
# ---------------------------------------------------------------------------
def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _serialize_json(obj: dict[str, Any]) -> bytes:
    """UTF-8 without BOM, 2-space indent, LF line endings, trailing newline."""
    return (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _write_bytes_safe(path: Path, data: bytes) -> bool:
    if path.exists():
        try:
            if path.read_bytes() == data:
                return False
        except OSError:
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(5):
        try:
            path.write_bytes(data)
            return True
        except OSError:
            if attempt == 4:
                raise
            time.sleep(0.05 * (attempt + 1))
    return False


def desktop_is_running() -> bool:
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq PBIDesktop.exe", "/FO", "CSV", "/V"],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout
    except Exception:
        return False
    return any("PBIDesktop.exe" in line for line in out.splitlines()[1:])


def _resolve_bounds(visuals: dict[str, dict[str, Any]]) -> dict[str, tuple[float, float, float, float]]:
    bounds: dict[str, tuple[float, float, float, float]] = {}
    for vid, v in visuals.items():
        pos = v["position"]
        x, y, w, h = float(pos["x"]), float(pos["y"]), float(pos["width"]), float(pos["height"])
        grp = v.get("parentGroupName")
        seen: set[str] = set()
        while grp and grp in visuals and grp not in seen:
            seen.add(grp)
            gp = visuals[grp]["position"]
            x += float(gp["x"])
            y += float(gp["y"])
            grp = visuals[grp].get("parentGroupName")
        bounds[vid] = (x, y, x + w, y + h)
    return bounds


def _rects_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float], eps: float = 0.5) -> bool:
    return (a[0] < b[2] - eps) and (b[0] < a[2] - eps) and (a[1] < b[3] - eps) and (b[1] < a[3] - eps)


def validate_report(definition_dir: Path, touched_files: set[Path]) -> list[str]:
    """Run exhaustive structural, geometry, overlap, z-order, theme, and bookmark checks."""
    errors: list[str] = []
    pages_dir = definition_dir / "pages"
    bookmarks_dir = definition_dir / "bookmarks"

    # 1. Expected visual counts & per-page visuals map
    expected_counts: dict[str, int] = {HOME_PAGE_ID: 19}
    for spec in ANALYTICAL_PAGES:
        expected_counts[spec["page_id"]] = spec["expected_count"]
    for pid in DRILL_THROUGH_PAGE_IDS:
        expected_counts[pid] = 11

    all_page_visuals: dict[str, dict[str, dict[str, Any]]] = {}
    for pid, exp_cnt in expected_counts.items():
        pdir = pages_dir / pid
        pj = _read_json(pdir / "page.json")
        vmap = {vf.parent.name: _read_json(vf) for vf in sorted((pdir / "visuals").glob("*/visual.json"))}
        all_page_visuals[pid] = vmap

        if len(vmap) != exp_cnt:
            errors.append(f"Page {pid} ({pj.get('displayName')}): expected {exp_cnt} visuals, found {len(vmap)}")

        # Canvas bounds check for every visual
        bounds = _resolve_bounds(vmap)
        pw, ph = float(pj["width"]), float(pj["height"])
        for vid, (x1, y1, x2, y2) in bounds.items():
            if x1 < -0.5 or y1 < -0.5 or x2 > pw + 0.5 or y2 > ph + 0.5:
                errors.append(f"OOB on {pid}/{vid}: ({x1:.1f},{y1:.1f})-({x2:.1f},{y2:.1f}) outside {pw}x{ph}")

    # 2. Home specific checks
    home_v = all_page_visuals[HOME_PAGE_ID]
    home_bounds = _resolve_bounds(home_v)
    home_page = _read_json(pages_dir / HOME_PAGE_ID / "page.json")
    if len(home_page.get("visualInteractions", [])) != 5:
        errors.append(f"Home visualInteractions count drifted: {len(home_page.get('visualInteractions', []))}")
    if home_page.get("filterConfig", {}).get("filters"):
        errors.append("Home page must keep 0 page-level filters")
    if home_v[HOME_IDS["hidden_actv"]]["visual"].get("syncGroup", {}).get("groupName") != "actv_code_name":
        errors.append("Home hidden slicer 67844db4aa0b44856794 missing syncGroup actv_code_name")
    if "Project Has Data" not in json.dumps(home_v[HOME_IDS["project_slicer"]]["visual"]["objects"].get("accentBar", [])):
        errors.append("Home Project slicer missing Project Has Data accentBar")
    home_logo_pos = home_v[HOME_IDS["logo"]]["position"]
    if (home_logo_pos["x"], home_logo_pos["y"], home_logo_pos["width"], home_logo_pos["height"]) != (1732, 6, 148, 36):
        errors.append(f"Home: Logo position drifted: {home_logo_pos}")
    home_nav_orient = (
        home_v[HOME_IDS["launch_nav"]]["visual"]["objects"]["layout"][0]["properties"]["orientation"]["expr"]["Literal"]["Value"]
    )
    if home_nav_orient != "1D":
        errors.append(f"Home: launch_nav orientation={home_nav_orient!r}, expected '1D'")

    # Home visible sibling overlap check (allow children inside Card 1 & Card 2 backdrops)
    card_bgs = {HOME_IDS["card1_bg"], HOME_IDS["card2_bg"]}
    home_vis_ids = [vid for vid, v in home_v.items() if not v.get("isHidden") and vid not in card_bgs]
    for i, a in enumerate(home_vis_ids):
        for b in home_vis_ids[i + 1 :]:
            if _rects_overlap(home_bounds[a], home_bounds[b]):
                errors.append(f"Home overlap between {a} {home_bounds[a]} and {b} {home_bounds[b]}")
    if _rects_overlap(home_bounds[HOME_IDS["card1_bg"]], home_bounds[HOME_IDS["card2_bg"]]):
        errors.append("Home Card 1 and Card 2 backdrops overlap")

    # 3. Analytical pages chrome & overlap & z-order checks
    for spec in ANALYTICAL_PAGES:
        pid = spec["page_id"]
        pname = spec["name"]
        vmap = all_page_visuals[pid]
        bounds = _resolve_bounds(vmap)

        logo_v = vmap[spec["logo"]]
        lpos = logo_v["position"]
        if (lpos["x"], lpos["y"], lpos["width"], lpos["height"]) != (1732, 6, 148, 36):
            errors.append(f"{pname}: Logo position drifted: {lpos}")
        if "query" in logo_v["visual"]:
            errors.append(f"{pname}: Logo still has query field")
        if ACCIONA_LOGO_ASSET not in json.dumps(logo_v["visual"].get("objects", {})):
            errors.append(f"{pname}: Logo missing {ACCIONA_LOGO_ASSET}")

        nav_objs = vmap[spec["page_nav"]]["visual"]["objects"]
        nav_orient = nav_objs["layout"][0]["properties"]["orientation"]["expr"]["Literal"]["Value"]
        nav_pad = nav_objs["layout"][0]["properties"]["cellPadding"]["expr"]["Literal"]["Value"]
        nav_fsize = nav_objs["text"][0]["properties"]["fontSize"]["expr"]["Literal"]["Value"]
        if nav_orient != "2D" or nav_pad != "3L" or nav_fsize != "9.5D":
            errors.append(
                f"{pname}: pageNavigator drifted (orientation={nav_orient!r}, cellPadding={nav_pad!r}, fontSize={nav_fsize!r})"
            )

        nav_z = vmap[spec["page_nav"]]["position"]["z"]
        rule_z = vmap[spec["rule"]]["position"]["z"]
        logo_z = vmap[spec["logo"]]["position"]["z"]
        if not (nav_z < rule_z < logo_z):
            errors.append(f"{pname}: z-order nav({nav_z}) < rule({rule_z}) < logo({logo_z}) violated")
        if pid == SCHED_METRICS_PAGE_ID and logo_z >= 48000:
            errors.append(f"{pname}: chrome z ({logo_z}) must stay below Metric Guide modal (48000)")
        for mid in spec["menu"]:
            mz = vmap[mid]["position"]["z"]
            if mz <= logo_z or (pid == SCHED_METRICS_PAGE_ID and mz <= 53000):
                errors.append(f"{pname}: Project Picker {mid} z ({mz}) must sit above chrome/Metric Guide")

        # Verify Project Picker Project slicer retains accentBar
        menu_proj = vmap[spec["menu"][2]]
        if "Project Has Data" not in json.dumps(menu_proj["visual"]["objects"].get("accentBar", [])):
            errors.append(f"{pname}: Project Picker slicer missing Project Has Data accentBar")

        # Verify visible chrome visuals do not overlap each other
        vis_chrome = [
            tid for tid, _, is_hid, _ in spec["titles"] if not is_hid
        ] + [
            spec["update_slicer"],
            *spec["meta"],
            spec["select_btn"],
            spec["logo"],
            spec["page_nav"],
            spec["rule"],
        ]
        for i, a in enumerate(vis_chrome):
            for b in vis_chrome[i + 1 :]:
                if _rects_overlap(bounds[a], bounds[b]):
                    errors.append(f"{pname}: chrome overlap between {a} {bounds[a]} and {b} {bounds[b]}")

    # 4. Drill-through pages checks
    for pid in DRILL_THROUGH_PAGE_IDS:
        vmap = all_page_visuals[pid]
        bounds = _resolve_bounds(vmap)
        for vid, v in vmap.items():
            if v.get("visual", {}).get("visualType") == "image":
                lp = v["position"]
                if (lp["x"], lp["y"], lp["width"], lp["height"]) != (1732, 6, 148, 36):
                    errors.append(f"DT {pid}: Logo {vid} position drifted: {lp}")
        vis_ids = [vid for vid, v in vmap.items() if not v.get("isHidden")]
        for i, a in enumerate(vis_ids):
            for b in vis_ids[i + 1 :]:
                if _rects_overlap(bounds[a], bounds[b]):
                    errors.append(f"DT {pid}: overlap between {a} {bounds[a]} and {b} {bounds[b]}")
        hidden_slicers = [
            v["visual"].get("syncGroup", {}).get("groupName")
            for v in vmap.values()
            if v.get("isHidden") and v.get("visual", {}).get("visualType") == "advancedSlicerVisual"
        ]
        if sorted(str(g) for g in hidden_slicers) != ["Project", "State"]:
            errors.append(f"DT {pid}: hidden synced State/Project slicers drifted: {hidden_slicers}")

    # 5. Touched files: zero BOM, zero hardcoded #D12330 (exempting DT P6WBSMatrix wbsBands
    #    owned by restyle_pr_visuals.py); zero legacy ColorId 3..9 across all 21 pages
    for rel in sorted(touched_files):
        fpath = definition_dir / rel
        if not fpath.exists():
            continue
        raw = fpath.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            errors.append(f"UTF-8 BOM present in {rel.as_posix()}")
        if b"#D12330" in raw or b"#d12330" in raw:
            # Drill-through P6WBSMatrix visuals are position-only in apply_pr_chrome.py;
            # their W2TH WBS L1 band (objects.wbsBands) is owned by restyle_pr_visuals.py.
            is_dt_matrix_wbs_only = False
            if len(rel.parts) == 5 and rel.parts[0] == "pages" and rel.parts[1] in DRILL_THROUGH_PAGE_IDS:
                vobj = all_page_visuals.get(rel.parts[1], {}).get(rel.parts[3], {})
                if str(vobj.get("visual", {}).get("visualType", "")).startswith("P6WBSMatrix"):
                    scrubbed = copy.deepcopy(vobj)
                    scrubbed.get("visual", {}).get("objects", {}).pop("wbsBands", None)
                    scrubbed_raw = json.dumps(scrubbed)
                    if "#D12330" not in scrubbed_raw and "#d12330" not in scrubbed_raw:
                        is_dt_matrix_wbs_only = True
            if not is_dt_matrix_wbs_only:
                errors.append(f"Hardcoded #D12330 found in {rel.as_posix()}")
    for pid, vmap in all_page_visuals.items():
        for vid, vobj in vmap.items():
            raw_v = json.dumps(vobj)
            for cid in (3, 4, 5, 6, 7, 8, 9):
                if f'"ColorId": {cid}' in raw_v:
                    errors.append(f"Legacy ThemeDataColor ColorId:{cid} remains in {pid}/{vid}")

    # 6. Full Bookmark Integrity across all remaining bookmarks
    bm_meta = _read_json(bookmarks_dir / "bookmarks.json")
    meta_ids: list[str] = []
    for item in bm_meta.get("items", []):
        if "children" in item:
            meta_ids.extend(item["children"])
        else:
            meta_ids.append(item["name"])

    bm_files = {bf.name.removesuffix(".bookmark.json"): bf for bf in sorted(bookmarks_dir.glob("*.bookmark.json"))}
    if len(bm_files) != 36:
        errors.append(f"Expected 36 surviving bookmarks, found {len(bm_files)}")
    if sorted(meta_ids) != sorted(bm_files.keys()):
        errors.append(
            f"bookmarks.json mismatch: only_in_meta={sorted(set(meta_ids) - set(bm_files))}, "
            f"only_on_disk={sorted(set(bm_files) - set(meta_ids))}"
        )
    for oid in ORPHAN_BOOKMARK_IDS:
        if oid in bm_files or oid in meta_ids:
            errors.append(f"Orphan bookmark {oid} still present")

    for bid, bf in bm_files.items():
        b = _read_json(bf)
        es = b.get("explorationState", {})
        sec = es.get("activeSection")
        if sec not in all_page_visuals:
            errors.append(f"Bookmark {bid} references missing activeSection {sec}")
            continue
        pv = all_page_visuals[sec]
        for tid in b.get("options", {}).get("targetVisualNames", []):
            if tid not in pv:
                errors.append(f"Bookmark {bid} ({b.get('displayName')}) has dangling targetVisualName {tid}")
        for sid, sdata in es.get("sections", {}).items():
            if sid not in all_page_visuals:
                errors.append(f"Bookmark {bid} references missing section {sid}")
                continue
            spv = all_page_visuals[sid]
            for vid, vc in sdata.get("visualContainers", {}).items():
                if vid not in spv:
                    errors.append(f"Bookmark {bid} ({b.get('displayName')}) has dangling visualContainer {vid}")
                    continue
                actual_vt = spv[vid].get("visual", {}).get("visualType", "visualGroup")
                bm_vt = vc.get("singleVisual", {}).get("visualType")
                if bm_vt and actual_vt != "visualGroup" and bm_vt != actual_vt:
                    errors.append(f"Bookmark {bid} visualType mismatch on {vid}: {bm_vt} != {actual_vt}")

    for bid, must_hide in SCHED_METRICS_BOOKMARK_META_MODE.items():
        b = _read_json(bookmarks_dir / f"{bid}.bookmark.json")
        vcs = b["explorationState"]["sections"][SCHED_METRICS_PAGE_ID]["visualContainers"]
        tvn = set(b.get("options", {}).get("targetVisualNames", []))
        for mid in SCHED_METRICS_META_IDS:
            if mid not in tvn or mid not in vcs:
                errors.append(f"Sched. Metrics bookmark {bid} missing metadata shape {mid}")
                continue
            is_hid = vcs[mid]["singleVisual"].get("display", {}).get("mode") == "hidden"
            if is_hid != must_hide:
                errors.append(f"Sched. Metrics bookmark {bid} metadata {mid} hidden={is_hid}, expected {must_hide}")

    return errors


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Compute changes without writing files.")
    mode.add_argument("--check", action="store_true", help="Verify zero drift and all invariants (exit 1 on failure).")
    parser.add_argument("--allow-desktop", action="store_true", help="Allow running while PBIDesktop.exe is open.")
    parser.add_argument("--definition", type=Path, default=DEFINITION_DIR)
    args = parser.parse_args()

    definition_dir = args.definition.resolve()
    pages_dir = definition_dir / "pages"

    if not args.dry_run and not args.check and not args.allow_desktop and desktop_is_running():
        print("ERROR: PBIDesktop.exe is running. Close Power BI Desktop or pass --allow-desktop.", file=sys.stderr)
        sys.exit(2)

    # Gather all visual updates first
    visual_updates: dict[Path, dict[str, Any]] = {}
    visual_updates.update(build_home_updates(pages_dir))
    visual_updates.update(build_analytical_updates(pages_dir))
    visual_updates.update(build_drill_through_updates(pages_dir))

    # Build post-update page visualType map for bookmark synchronisation
    page_visual_types: dict[str, dict[str, str]] = {}
    for pdir in sorted(pages_dir.iterdir()):
        if not pdir.is_dir():
            continue
        vmap: dict[str, str] = {}
        for vf in (pdir / "visuals").glob("*/visual.json"):
            v = _read_json(vf)
            vmap[v["name"]] = v.get("visual", {}).get("visualType", "visualGroup")
        page_visual_types[pdir.name] = vmap
    for rel, vobj in visual_updates.items():
        pid = rel.parts[1]
        page_visual_types.setdefault(pid, {})[vobj["name"]] = vobj.get("visual", {}).get("visualType", "visualGroup")

    bookmark_updates, bookmark_deletions = build_bookmark_updates(definition_dir, page_visual_types)

    all_updates: dict[Path, dict[str, Any]] = {}
    all_updates.update(visual_updates)
    all_updates.update(bookmark_updates)

    changed_files: list[str] = []
    written = 0
    deleted = 0

    for rel, obj in sorted(all_updates.items()):
        path = definition_dir / rel
        data = _serialize_json(obj)
        differs = (not path.exists()) or (path.read_bytes() != data)
        if differs:
            changed_files.append(rel.as_posix())
            if not args.dry_run and not args.check:
                if _write_bytes_safe(path, data):
                    written += 1

    for rel in bookmark_deletions:
        path = definition_dir / rel
        if path.exists():
            changed_files.append(f"DELETE:{rel.as_posix()}")
            if not args.dry_run and not args.check:
                path.unlink()
                deleted += 1

    if args.check:
        errors: list[str] = []
        if changed_files:
            errors.extend(f"Drift: {f}" for f in changed_files)
        errors.extend(validate_report(definition_dir, set(all_updates.keys())))
        if errors:
            for err in errors:
                print(err, file=sys.stderr)
            sys.exit(1)
        print(
            json.dumps(
                {
                    "status": "PASS",
                    "mode": "check",
                    "files_verified": len(all_updates),
                    "drift_count": 0,
                    "pages_validated": 21,
                    "bookmarks_validated": 36,
                },
                indent=2,
            )
        )
        return

    if args.dry_run:
        print(
            json.dumps(
                {
                    "status": "DRY_RUN",
                    "files_checked": len(all_updates),
                    "files_would_change": len(changed_files),
                    "bookmarks_would_delete": len(bookmark_deletions),
                    "sample_changes": changed_files[:15],
                },
                indent=2,
            )
        )
        return

    # Full validation post-apply
    errors = validate_report(definition_dir, set(all_updates.keys()))
    if errors:
        for err in errors:
            print(err, file=sys.stderr)
        sys.exit(1)

    print(
        json.dumps(
            {
                "status": "PASS",
                "mode": "apply",
                "files_checked": len(all_updates),
                "files_written": written,
                "bookmarks_deleted": deleted,
                "pages_validated": 21,
                "bookmarks_validated": 36,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
