"""Idempotent 3-theme ACCIONA DCS body-visual & bookmark restyler for Programme-Review.

Applies the approved ACCIONA DCS editorial design system across all 10 visible analytical
pages' body visuals and all 10 hidden DCMA drill-through pages' P6WBSMatrix visuals while
strictly preserving:
- Home landing page (2cc544dc10a1e237ae90) — 100% untouched (managed by apply_pr_chrome.py)
- All header chrome, pageNavigator, 4px ThemeDataColor(2) rule, and 4-visual Project Picker
  overlays managed by scripts/apply_pr_chrome.py
- All 3-theme instant-swap invariants (Contract Crimson / Target Charcoal / Development Gold):
  * Card container titles OMIT fontColor -> inherit theme visualStyles."*".*title.fontColor
  * bookmarkNavigator & advancedSlicerVisual OMIT selected/press overrides -> inherit theme
    fill + contrasting text (#FFFFFF vs #111827) atomically
  * tableEx / pivotTable OMIT grid.outlineColor -> inherit theme outlineColor
  * Explicit non-semantic brand accents bind to ThemeDataColor(ColorId=2, Percent=0)
  * Schedule-engineering RAG / delay / criticality / float / blackout / DCMA semantics use
    fixed ACCIONA DCS hexes (never ColorId=2) so "Critical / Fail / Delayed >6m" stays red
    even in Target (Charcoal) and Development (Amber-Gold) themes
- All visual IDs (except deleting stray black down-arrow 73113836ca69a3aba1a0 on Sched. Metrics),
  parentGroupName, isHidden, syncGroup, query, filterConfig, expansionStates, saved slicer
  filters, and columnWidth settings (except explicit width polish on Resources & Sched. Metrics)

Usage:
    python scripts/restyle_pr_visuals.py --dry-run
    python scripts/restyle_pr_visuals.py
    python scripts/restyle_pr_visuals.py --check
    python scripts/restyle_pr_visuals.py --allow-desktop-open
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
REPORT_DIR = PROJECT_DIR / "Project Review - Programme (datalake).Report"
DEF_DIR = REPORT_DIR / "definition"
PAGES_DIR = DEF_DIR / "pages"
BOOKMARKS_DIR = DEF_DIR / "bookmarks"

# ---------------------------------------------------------------------------
# Acciona DCS Design Tokens (mirrors Themes/Contract|Target|Development_Theme.json)
# ---------------------------------------------------------------------------
FONT_DIN = "DIN"
FONT_SEGOE = "Segoe UI"
FONT_SEGOE_SEMIBOLD = "'Segoe UI Semibold', wf_segoe-ui_semibold, helvetica, arial, sans-serif"

C: dict[str, str] = {
    # Fixed semantic RAG / schedule-engineering palette (NEVER theme-swapped)
    "crimson": "#D12330",
    "crimson_bright": "#E30613",
    "crimson_dark": "#B91C1C",
    "crimson_deep": "#991B1B",
    "soft_tint": "#FCE8EA",
    "crimson_mid_tint": "#F5C2C7",
    "crimson_soft": "#E35D67",
    "emerald": "#15803D",
    "emerald_tint": "#ECFDF5",
    "emerald_soft": "#DCFCE7",
    "amber": "#D97706",
    "amber_dark": "#92400E",
    "amber_tint": "#FEF3C7",
    "sand": "#E0A96D",
    "petrol_teal": "#1F4E5F",
    "deep_teal": "#264653",
    "teal_tint": "#E6F0F3",
    # Neutral editorial slate / surface tokens (identical across all 3 themes)
    "charcoal": "#1D1D1B",
    "dark_nav": "#0F172A",
    "slate_800": "#1E293B",
    "slate": "#334155",
    "slate_mid": "#475569",
    "muted_slate": "#64748B",
    "slate_light": "#94A3B8",
    "border_nav": "#CBD5E1",
    "neutral_hover": "#E2E8F0",
    "border_light": "#E5E7EB",
    "border": "#DCDCDC",
    "neutral": "#EDF0F4",
    "row_subtle": "#F8FAFC",
    "canvas_bg": "#FAFAFA",
    "card_bg": "#FFFFFF",
    "white": "#FFFFFF",
    "black": "#000000",
    "dark_text": "#252423",
    "dark_axis": "#111827",
    "muted": "#595959",
}

DCS_SERIES_PALETTE: list[str] = [
    C["crimson"],
    C["petrol_teal"],
    C["sand"],
    C["slate"],
    C["emerald"],
    C["amber"],
    C["deep_teal"],
    C["muted_slate"],
    C["slate_light"],
    C["crimson_dark"],
]

LEGACY_FORBIDDEN_HEXES: set[str] = {
    "#D50000",
    "#BE281D",
    "#FF30AF",
    "#4B6110",
    "#6F0516",
    "#FFC7CE",
    "#FFEB9C",
    "#DDEBF7",
    "#D40000",
    "#CF2E26",
    "#0F4C5C",
    "#FDE047",
    "#FED7AA",
    "#FAF9F6",
    "#007B0A",
    "#709117",
    "#28A745",
    "#C00000",
    "#A00000",
}

# Page IDs
PAGE_HOME = "2cc544dc10a1e237ae90"
PAGE_SUMMARY = "1351c9e89c045d35e160"
PAGE_PROGRAMME = "90b784e28b9f50741b0b"
PAGE_GANTT = "349fceb1aa22881316d8"
PAGE_ACP = "60269a73141469b06603"
PAGE_SAS = "584ca37745f48e8b6958"
PAGE_RESOURCES = "4c53a34bba9dcc7f3e8c"
PAGE_CALENDAR = "ca1da4a175154c398f01"
PAGE_CROSS_WBS = "eb4b0a43085cad901574"
PAGE_SCHED_METRICS = "327b48a7fbd37ce0a51c"
PAGE_ANALYSIS = "ea24ab599f13f4ea4572"

# Explicit set of ALL analytical chrome & Project Picker overlay visual IDs managed by apply_pr_chrome.py
# (Wave 2B NEVER modifies any of these!)
CHROME_SKIP_IDS: set[str] = {
    # Summary chrome + menu
    "96cfe1aaa5da694d93c7", "c445f6b821a597c7db03",
    "d22ee062727934210b2c", "8ca99c7666839eab4ada", "9bd88eac72339d01b378",
    "6ddb9f1cc011d51baf88", "00512552024169605546", "a80bca4d98e425e7069c", "6acb130ed1d561354ef5",
    "1b0199ca6ac8d14eab79", "be200f14d934dae1bec0", "3a91548c4ddc2ccbc6ba", "908b7eab1f23dc85a87c",
    # Programme chrome + menu
    "dc0df07c3a47efd32617", "41395727d41e857462b1",
    "d470ac6c263d3751e4ef", "4588a8cef0d959c7b59b", "2dca3b68c7b62066c4e4",
    "94c3d990b39a785535ce", "849d94e92cb76b0402ae", "8378d1671a136231aa76", "4f78d5e267656a0ac8ca",
    "93830d99485684facd9e", "e0f72f806623530a071e", "ef4cb267530e2d6ab185", "8ba2c330dc3cf686c85c",
    # Gantt Chart chrome + menu
    "a7df91b435d88c21e9ff", "bfc8175228a674cd93db",
    "0c1c8ad8b15a28427514", "4e574447dc273bffbbed", "94ff5a50b39092f6beb3",
    "1385101dc026933eed63", "048aaeb06ec0c8669559", "97f39455dd60046e8bd2", "90ce65d26722436d05c0",
    "0ccb95af1982b18b4e88", "cf60987be92fd9c7a222", "598c8b38c59c411ffead", "b95be6f48a5ff7f9024b",
    # Completion Progress chrome + menu
    "9e2f07e9ea3e0eb34cf1", "471b496a2ada06eaef27",
    "c12093dc5f36017cf572", "2be516777a22b5d7445a", "e3e9d7887b1a73382ee9",
    "49e78e73ffa150d909c0", "3ada7de485b17c8b66b4", "8b050eb7306cbe1c563c", "9157df83a554288c317e",
    "911ce61bd36b9e766de8", "4be5a607758f7dd44a48", "779fbcd804ee942584c0", "b5f57fbb4bb3b6465687",
    # Schedule Adherence chrome + menu
    "047fdb51b07e3516b0e4", "0dc9092779f5a31e723a",
    "f6b9c34f997e212663f3", "76788d6422f55abff853", "c1d3063a979cd9f396a2",
    "bb5ebc004c5b96514bc1", "55cee430e4b337d80530", "414d44089a4b3905ed88", "c6d6faf7e69cc744a28a",
    "d4cfbbae03a346fd26c8", "f44524754c3dbf4319a3", "6a6c3b8d4eeecc0a83a3", "4012a7016af92e987485",
    # Resources chrome + menu + hidden legacy State slicer at (0,0)
    "0205468805ab90499de6", "c3fd436b960b0d6d8f8c",
    "5458accb56d4d8d5021f", "ed8a0f227cae4407aed0", "66bd8c645138cbe3dbf6",
    "ad7400649f94db2c6276", "74e2064f8f7b491836ed", "f65942cc79122e1d5341", "42028c831190ced43922",
    "f07b62160a6bcaded91e", "bf2c5a9d2aaf3cf456d7", "d80c22aa4fc16a4ee9d2", "fa323b6b39cecca295b5",
    "4592d52d0bff5fb7bdda",
    # Calendar chrome + menu
    "ca01logo000000000001", "ca02title00000000002",
    "1a514c1b56a515141c10", "8310e856593ebc1716b0", "00e0e56332dfd481ff0f",
    "ca03update0000000003", "ca09navpage000000009", "ca08navhome000000008", "ca07openbtn000000007",
    "ca10menubg0000000010", "ca11state00000000011", "ca12proj000000000012", "ca13closebt000000013",
    # Cross-WBS chrome + menu
    "b28b1f271cb925756fc2", "f48dbc7f27139d1e5861",
    "20d83d73e779f9d02e65", "75f81e7e3cd87cf46e5e", "604d75c75c954aaf1c43",
    "20a217eb520400e1b9b8", "a70586e08033a1060c0e", "612b3664c4a0011ddadb", "868fe50f0be7e3d59f79",
    "f7d730a81623609efa7f", "b5b9e58ac61e23e6960f", "a080ddcc97529e047055", "0b8551c19458f13c9d1f",
    # Sched. Metrics chrome + menu
    "2795d4a9d1fa42ede388", "d83c275a893591ff2744",
    "8191c0e60c06e7e06e3d", "933e871248e87806e601", "c3c986a1170d260ef9a8",
    "92f6f22e7132b588160e", "702daf49280b8a448783", "e4ac7038c18417cc04e2", "27a3320fc07793cec13a",
    "9003403baa60d58e5d3b", "d778f258649d6153fd4c", "39bf0f694c30cb5529b0", "e417356479b02aac4464",
    # Analysis chrome + menu (incl. all 3 stacked header title shapes)
    "db5991d570977da944d7",
    "49e872ccee5ff973eea3", "90274c44b981ead054c2", "2c9a96d5ea55dd693008",
    "f1a3fe970c43cc550a91", "dd509fb7f9c60ca73955", "b7475581382e73ebba98",
    "c22b2438bbd9d00fd0e1", "61e0db864305eb370d9a", "aa8dc15c7c240e9067a0", "e45bc3c225dae6d2d3a9",
    "eaf7e2cc480bee8a5d49", "519501f73536aa481135", "fba8bc780d88aab07dd2", "0ba2331cc30004d87ab1",
}

# Stray legacy visual to delete cleanly (and prune from all 4 Sched. Metrics bookmarks)
VISUALS_TO_DELETE: dict[str, set[str]] = {
    PAGE_SCHED_METRICS: {
        "73113836ca69a3aba1a0",  # Stray black down-arrow above Sched. Metrics table
    },
}

# Programme-Review "Excluding Milestones" badge shapes (distinct IDs from W2TH!)
EXCLUDING_MILESTONES_IDS: set[str] = {
    "f98bf7f08e85176bdb4e",  # Summary
    "5d21bc5ccaac95aed440",  # Completion Progress
    "82b57352834a00bdc327",  # Schedule Adherence
    "e32cc918801e99f8610f",  # Analysis (Float view)
    "88d7b628ca5bdd710039",  # Analysis (Duration view, hidden)
}

# Explicit idempotent position overrides tuned to PR's y=114 rule & y=132 body geometry
POSITION_OVERRIDES: dict[str, dict[str, float | int]] = {
    # Summary: clean top filter/pill strip above matrix (y=188) & centered Monthly|Baseline toggle over MONTHLY DELAY TRACKER
    "fa788fd06207b700e655": {"y": 130, "height": 54},
    "f98bf7f08e85176bdb4e": {"x": 1722, "y": 132, "width": 180, "height": 26},
    "ddc7316973d6dacc70c1": {"x": 1692, "y": 160, "width": 210, "height": 24},
    "9e0f36670d147185628d": {"x": 818, "y": 560, "width": 284, "height": 30},
    # Programme: reflow vacated (638,132,246x110) slot + clear Show Relationships/Variance above waterfall (abs y=788)
    "d4894ebada1958a5682a": {"x": 638, "y": 132, "width": 246, "height": 110},
    "nc01thrslc0000000001": {"x": 721, "y": 246, "width": 154, "height": 28},  # Near Critical threshold dropdown, directly above the Near Critical tile
    "c62b6113b423248ae720": {"x": 396, "y": 278, "width": 158, "height": 36},
    "a1a7438c410b77910b59": {"x": 396, "y": 318, "width": 158, "height": 42},
    "279e78bbcfa0590c5610": {"x": 562, "y": 278, "width": 322, "height": 36},
    "f27dcdf4dad86d916a22": {"x": 562, "y": 318, "width": 322, "height": 42},
    "6e49a460604369390e81": {"height": 376},  # Variance grp (y=132): rel 236..612 -> abs 368..744
    "f774059108c00da45949": {"height": 376},  # Relationships grp (y=132): rel 236..612 -> abs 368..744
    "34f36213a59818baab7d": {"x": 18, "y": 750, "width": 340, "height": 30},
    # Gantt Chart: unclip Activity Code & WBS dropdowns above y=190 textbox
    "1a9986d3b27938c5c381": {"y": 130, "height": 54},
    "31523302b69ed1baf714": {"y": 130, "height": 54},
    # Completion Progress: unclip dropdowns & right-align Excluding Milestones pill
    "b69cec0ece46636c641b": {"y": 130, "height": 54},
    "c8145b1f8b1c2246ee50": {"y": 130, "height": 54},
    "5d21bc5ccaac95aed440": {"x": 1722, "y": 143, "width": 180, "height": 28},
    # Schedule Adherence (Scorecard): align top strip, expand description (58->72), lift (Planned + Not Planned)
    "574349ee065f44a32ff9": {"y": 124, "height": 52},
    "8504390d4b7f381d862a": {"y": 124, "height": 52},
    "82b57352834a00bdc327": {"x": 1722, "y": 136, "width": 180, "height": 28},
    "dfc9ced18c83a83df2ac": {"x": 18, "y": 180, "width": 1884, "height": 72},
    "476b5f235aa7753aa708": {"x": 22, "y": 362, "width": 260, "height": 26, "z": 10000},
    "995d324eaea185250982": {"x": 718, "y": 362, "width": 234, "height": 26, "z": 10500},
    # Resources: balanced Histogram|Simulator|Compare pill, unclipped WBS/Resource dropdowns & 4-row Task Type slicer
    "03e21a133719c93400ba": {"x": 18, "y": 132, "width": 320, "height": 38},
    "42e5e3dd0509ccb14090": {"y": 124, "height": 54},
    "e9af69e6897909605e00": {"y": 124, "height": 54},
    "4b282f020b022db79006": {"y": 218, "height": 119},
    "00fd2ccccacc893aaab0": {"y": 218, "height": 119},
    # Calendar: align top control strip cleanly in y=130..184 above y=192 KPIs (ca26 x2=258 < ca14 x=350)
    "ca26viewnav000000026": {"x": 18, "y": 135, "width": 240, "height": 44},
    "ca14wbsslic000000014": {"y": 130, "height": 54},
    "ca15critslc000000015": {"y": 136, "height": 42},
    "ca16drivslc000000016": {"y": 136, "height": 42},
    "ca24fltslic000000024": {"y": 130, "height": 54},
    # Sched. Metrics: unclip WBS dropdown above y=184 composite cards & center Metric guide pill
    "d6e060209ec3bec10758": {"y": 124, "height": 54},
    "e71eb4152395599d98d2": {"y": 133, "height": 36},
    # Analysis: balanced Float|Duration|Constraint pill & right-aligned Excluding Milestones muted pills on top strip
    "aa01viewnav000000001": {"x": 18, "y": 134, "width": 320, "height": 40},
    "e32cc918801e99f8610f": {"x": 1722, "y": 140, "width": 180, "height": 28},
    "88d7b628ca5bdd710039": {"x": 1722, "y": 140, "width": 180, "height": 28},
}

# Per-bookmarkNavigator horizontal layout & typography specs (orientation=2D Horizontal, zero colour overrides!)
BOOKMARK_NAV_SPECS: dict[str, dict[str, int | float]] = {
    "9e0f36670d147185628d": {"cell_padding": 3, "font_size": 9.5},  # Summary: Show Monthly | Show Baseline
    "34f36213a59818baab7d": {"cell_padding": 3, "font_size": 9.5},  # Programme: Show Relationships | Show Variance
    "03e21a133719c93400ba": {"cell_padding": 4, "font_size": 9.5},  # Resources: Histogram | Simulator | Compare
    "ca26viewnav000000026": {"cell_padding": 4, "font_size": 10},   # Calendar: Calendars | Delay
    "aa01viewnav000000001": {"cell_padding": 4, "font_size": 10},   # Analysis: Float | Duration | Constraint
}

# Bookmarks affected strictly by Wave 2B body changes
CALENDAR_VIEW_BOOKMARK_IDS: tuple[str, ...] = (
    "ca93calview000000093",
    "ca94delayvw000000094",
)

# All 4 Sched. Metrics bookmarks that reference deleted stray arrow 73113836ca69a3aba1a0
PRUNE_BOOKMARK_IDS: tuple[str, ...] = (
    "1a93e9bf0e2fc3eaa8d3",  # Open Project Menu - Sched. Metrics
    "cb5d862970d6a9512370",  # Close Project Menu - Sched. Metrics
    "2fd7cfa3db915ff3b54e",  # Open Metric Guide - Sched. Metrics
    "909e6c8546c6587d82b9",  # Close Metric Guide - Sched. Metrics
)

# Sched. Metrics 11 composite box shapes
SM_COMPOSITE_BOX_IDS: set[str] = {
    "11d0ac2398a5f654bee5",
    "2db34fa48df200c3d587",
    "34f41c0fc9ff2dbff1cc",
    "3c70c887f7bcbb43ccd3",
    "4ffd94cf285c31985cba",
    "6f630afca7b80ce0a026",  # Health score box (ThemeDataColor(2) border)
    "7a3cbe2060125ac64c5c",
    "8626df1f206f6c59ba84",
    "9fd4722f71ef2ac31205",
    "ae06bd72d522fde5d7e0",
    "ce14589ca97dacfb8ed1",
}

# Activity Completion Progress wrapper shapes (wrapping cardVisual + lineChart)
ACP_WRAPPER_SHAPE_IDS: set[str] = {
    "95695a697905c0b569c3",
    "9f281f04302cc160130b",
}

# Programme compact count-badge cardVisual IDs
PROG_COMPACT_HEAT_IDS: set[str] = {
    "2daa77a015085723e18a",  # Previous month start variance 5-tile strip (semantic RAG)
    "65a6007546842d400d14",  # Previous month finish variance 5-tile strip (semantic RAG)
}
PROG_COMPACT_CRIT_ID = "f27dcdf4dad86d916a22"  # Critical / Near-Critical (semantic RAG)
PROG_COMPACT_NEUTRAL_PRIMARY_IDS: set[str] = {
    "6f442076ee0cdb81abc0",
    "7bd7de7fe6e025b5d387",
    "7cc256102c1e04285e43",
    "ac82df11da36002c52a3",
    "c5dd58f4011bbe14a099",
}
PROG_COMPACT_NEUTRAL_TEAL_IDS: set[str] = {
    "7d702ee253b1535c1904",
    "a1a7438c410b77910b59",
}
PROG_COMPACT_NEUTRAL_IDS: set[str] = PROG_COMPACT_NEUTRAL_PRIMARY_IDS | PROG_COMPACT_NEUTRAL_TEAL_IDS

# Analysis 4 hidden 9-column constraint count rows
ANALYSIS_CONSTRAINT_ROW_IDS: set[str] = {
    "51f3c27d80d54a9852a8",
    "7e92ee6a3b8c6b1c0b4d",
    "85d9a29b54cb54003334",
    "fc64d8be0e0201a8612b",  # Total row (ThemeDataColor(2) accent)
}

# Resources 8 hidden single-KPI Scenario cardVisuals: value is hex or "THEME"
RES_SCENARIO_KPI_ACCENTS: dict[str, str] = {
    "03410ac18c0fb7b35af1": "THEME",          # Potential finish (brand accent)
    "6989681937a36a7c31bf": C["petrol_teal"], # Required production
    "b8131dcaa0d2fd84ea2c": C["slate"],       # First working date
    "f1268db2c25979d9b9c3": C["slate"],       # Working dates used
    "f62b2a2433a4e7baa768": C["slate"],       # Elapsed days
    "dea161918df8bfd0fc62": C["petrol_teal"], # Quantity by target
    "f138b12e316741ce70dd": C["slate"],       # Remaining at target
    "72af6b2274a8e97ddc2e": C["slate"],       # Remaining at last known date
}

# Calendar (8) + Cross-WBS (4) compact h=66px hero cardVisual accent mapping
# Critical/blackout/stretch KPIs stay FIXED semantic RAG (#D12330 / #D97706); info KPIs use Petrol Teal / Slate!
COMPACT_HERO_ACCENTS: dict[str, str] = {
    "ca17kpi1cal000000017": C["petrol_teal"],
    "ca18kpi2crt000000018": C["crimson"],     # Semantic: Critical activities
    "ca19kpi3blk000000019": C["amber"],       # Semantic: Blackout/paused warning
    "ca20kpi4str000000020": C["crimson"],     # Semantic: Stretch severity
    "cs17kpi1dly000000017": C["petrol_teal"],
    "cs18kpi2crt000000018": C["crimson"],     # Semantic: Critical delayed
    "cs19kpi3max000000019": C["amber"],       # Semantic: Max stretch warning
    "cs20kpi4rat000000020": C["crimson"],     # Semantic: Stretch ratio severity
    "cwbs17kpi1lnk0000017": C["petrol_teal"],
    "cwbs18kpi2drv0000018": C["amber"],       # Semantic: Driving links
    "cwbs19kpi3crt0000019": C["crimson"],     # Semantic: Critical handoffs
    "cwbs20kpi4act0000020": C["slate"],
}

# ---------------------------------------------------------------------------
# PBIR Literal & Expression Helpers
# ---------------------------------------------------------------------------
def lit_str(value: str) -> dict[str, Any]:
    escaped = value.replace("'", "''")
    return {"expr": {"Literal": {"Value": f"'{escaped}'"}}}


def lit_bool(value: bool) -> dict[str, Any]:
    return {"expr": {"Literal": {"Value": "true" if value else "false"}}}


def lit_num(value: float | int) -> dict[str, Any]:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return {"expr": {"Literal": {"Value": f"{value}D"}}}


def lit_int(value: int) -> dict[str, Any]:
    return {"expr": {"Literal": {"Value": f"{int(value)}L"}}}


def solid_color(hex_color: str) -> dict[str, Any]:
    return {"solid": {"color": lit_str(hex_color)}}


def theme_color(color_id: int = 2, percent: float | int = 0) -> dict[str, Any]:
    return {"solid": {"color": {"expr": {"ThemeDataColor": {"ColorId": color_id, "Percent": percent}}}}}


def accent_color(token: str) -> dict[str, Any]:
    return theme_color(2, 0) if token == "THEME" else solid_color(token)


def dcs_drop_shadow(show: bool = True) -> list[dict[str, Any]]:
    if not show:
        return [{"properties": {"show": lit_bool(False)}}]
    return [
        {
            "properties": {
                "show": lit_bool(True),
                "preset": lit_str("Custom"),
                "position": lit_str("Outer"),
                "transparency": lit_num(95),
                "shadowSpread": lit_int(3),
                "shadowBlur": lit_int(10),
                "angle": lit_int(90),
                "shadowDistance": lit_int(10),
                "color": solid_color(C["black"]),
            }
        }
    ]


def get_lit_str(node: Any) -> str | None:
    if isinstance(node, dict):
        val = node.get("expr", {}).get("Literal", {}).get("Value")
        if isinstance(val, str) and len(val) >= 2 and val[0] == "'" and val[-1] == "'":
            return val[1:-1].replace("''", "'")
    return None


def get_lit_bool(node: Any) -> bool | None:
    if isinstance(node, dict):
        val = node.get("expr", {}).get("Literal", {}).get("Value")
        if val == "true":
            return True
        if val == "false":
            return False
    return None


def is_measure_expr(node: Any) -> bool:
    return isinstance(node, dict) and isinstance(node.get("expr"), dict) and (
        "Measure" in node["expr"] or "Column" in node["expr"]
    )


def find_tdc_ge3(node: Any) -> list[tuple[str, int, Any]]:
    """Return any ThemeDataColor with ColorId >= 3 (all legacy palette slots should be 0)."""
    out: list[tuple[str, int, Any]] = []

    def _walk(cur: Any, path: str) -> None:
        if isinstance(cur, dict):
            if "ThemeDataColor" in cur and isinstance(cur["ThemeDataColor"], dict):
                cid = cur["ThemeDataColor"].get("ColorId")
                pct = cur["ThemeDataColor"].get("Percent", 0)
                if isinstance(cid, int) and cid >= 3:
                    out.append((path, cid, pct))
                return
            for k, v in cur.items():
                _walk(v, f"{path}.{k}" if path else k)
        elif isinstance(cur, list):
            for idx, item in enumerate(cur):
                _walk(item, f"{path}[{idx}]")

    _walk(node, "")
    return out


def count_object_object(node: Any) -> int:
    return json.dumps(node, ensure_ascii=False).count("[object Object]")


def replace_tdc_01_with_hex(node: Any) -> Any:
    """Convert remaining ThemeDataColor ColorId 0/1 inside styled objects to explicit DCS neutral hex.
    Preserves intentional ColorId=2 (theme brand accent) untouched!
    """
    if isinstance(node, dict):
        if (
            len(node) == 1
            and "expr" in node
            and isinstance(node["expr"], dict)
            and "ThemeDataColor" in node["expr"]
        ):
            tdc = node["expr"]["ThemeDataColor"]
            cid = tdc.get("ColorId")
            pct = float(tdc.get("Percent", 0) or 0)
            if cid == 0:
                if pct <= -0.4:
                    return lit_str(C["muted_slate"])
                if pct <= -0.15:
                    return lit_str(C["border"])
                if pct < 0:
                    return lit_str(C["row_subtle"])
                return lit_str(C["white"])
            if cid == 1:
                if pct >= 0.5:
                    return lit_str(C["border"])
                if pct >= 0.3:
                    return lit_str(C["muted"])
                if pct > 0:
                    return lit_str(C["slate"])
                return lit_str(C["dark_text"])
        return {k: replace_tdc_01_with_hex(v) for k, v in node.items()}
    if isinstance(node, list):
        return [replace_tdc_01_with_hex(x) for x in node]
    return node


# ---------------------------------------------------------------------------
# Container Chrome Helpers (Multi-Theme Title Inheritance!)
# ---------------------------------------------------------------------------
def apply_dcs_card_container(
    vis: dict[str, Any],
    *,
    show_bg: bool = True,
    bg_color: str = C["card_bg"],
    show_border: bool = True,
    border_color: str = C["border"],
    border_radius: int = 12,
    border_width: int = 1,
    show_shadow: bool = True,
    visual_header_show: bool | None = None,
    title_mode: str = "preserve",  # "preserve" | "force_show" | "force_hide"
    title_text_override: str | None = None,
    title_color: str | None = None,  # None => OMIT fontColor so theme visualStyles."*".*title swaps across 3 modes!
    title_size: float = 13.0,
    title_align: str = "left",
    title_uppercase: bool = True,
    padding: tuple[int, int, int, int] | None = (10, 8, 12, 12),
    strip_divider: bool = True,
) -> None:
    vco = vis.setdefault("visualContainerObjects", {})

    if show_bg:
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

    if show_border:
        vco["border"] = [
            {
                "properties": {
                    "show": lit_bool(True),
                    "color": accent_color(border_color),
                    "radius": lit_num(border_radius),
                    "width": lit_num(border_width),
                }
            }
        ]
    else:
        vco["border"] = [{"properties": {"show": lit_bool(False)}}]

    vco["dropShadow"] = dcs_drop_shadow(show_shadow)

    if padding is not None:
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

    if visual_header_show is not None:
        vco["visualHeader"] = [{"properties": {"show": lit_bool(visual_header_show)}}]

    if strip_divider and "divider" in vco:
        del vco["divider"]

    existing_title = vco.get("title", [{}])[0].get("properties", {}) if vco.get("title") else {}
    existing_show = get_lit_bool(existing_title.get("show"))
    existing_text = existing_title.get("text")

    if title_mode == "force_hide":
        show_t = False
    elif title_mode == "force_show":
        show_t = True
    else:
        if existing_show is not None:
            show_t = existing_show
        else:
            show_t = bool(existing_title)

    if show_t:
        t_props: dict[str, Any] = {
            "show": lit_bool(True),
            "titleWrap": lit_bool(True),
            "alignment": lit_str(title_align),
            "fontFamily": lit_str(FONT_SEGOE_SEMIBOLD),
            "fontSize": lit_num(title_size),
            "bold": lit_bool(True),
        }
        if title_color is not None:
            t_props["fontColor"] = accent_color(title_color)
        # When title_color is None, intentionally OMIT fontColor -> inherits theme title_ink (#D12330 / #0F172A / #B45309)!
        if title_text_override is not None:
            t_props["text"] = lit_str(title_text_override)
        elif existing_text is not None:
            if is_measure_expr(existing_text):
                t_props["text"] = existing_text
            else:
                raw_t = get_lit_str(existing_text)
                if raw_t is not None:
                    t_props["text"] = lit_str(raw_t.upper() if title_uppercase else raw_t)
                else:
                    t_props["text"] = existing_text
        vco["title"] = [{"properties": t_props}]
    else:
        vco["title"] = [{"properties": {"show": lit_bool(False)}}]

    if "subTitle" in vco and vco["subTitle"]:
        sub_props = vco["subTitle"][0].get("properties", {})
        sub_show = get_lit_bool(sub_props.get("show"))
        if sub_show is False:
            vco["subTitle"] = [{"properties": {"show": lit_bool(False)}}]
        else:
            new_sub: dict[str, Any] = {
                "show": lit_bool(True),
                "titleWrap": lit_bool(True),
                "alignment": lit_str(title_align),
                "fontFamily": lit_str(FONT_SEGOE),
                "fontSize": lit_num(9.5),
                "fontColor": solid_color(C["muted"]),
            }
            if "text" in sub_props:
                new_sub["text"] = sub_props["text"]
            vco["subTitle"] = [{"properties": new_sub}]


def set_transparent_chrome(vis: dict[str, Any], *, visual_header_show: bool = False) -> None:
    vco = vis.setdefault("visualContainerObjects", {})
    vco["background"] = [{"properties": {"show": lit_bool(False)}}]
    vco["border"] = [{"properties": {"show": lit_bool(False)}}]
    vco["dropShadow"] = dcs_drop_shadow(False)
    vco["visualHeader"] = [{"properties": {"show": lit_bool(visual_header_show)}}]
    if "title" in vco:
        t_props = vco["title"][0].get("properties", {})
        if get_lit_bool(t_props.get("show")) is not True:
            vco["title"] = [{"properties": {"show": lit_bool(False)}}]


# ---------------------------------------------------------------------------
# 1. KPI Visuals (cardVisual, card, gauge)
# ---------------------------------------------------------------------------
def _extract_value_unit_overrides(objs: dict[str, Any]) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    for entry in objs.get("value", []):
        sel = entry.get("selector")
        if sel and "metadata" in sel:
            props = entry.get("properties", {})
            clean: dict[str, Any] = {}
            for k in ("labelDisplayUnits", "labelPrecision"):
                if k in props:
                    clean[k] = props[k]
            if clean:
                kept.append({"properties": clean, "selector": sel})
    return kept


def restyle_card_visual(vj: dict[str, Any], page_id: str) -> None:
    vid = vj["name"]
    vis = vj["visual"]
    objs = vis.setdefault("objects", {})
    qstate = vis.get("query", {}).get("queryState", {})
    data_projs = [p.get("queryRef") for p in qstate.get("Data", {}).get("projections", []) if p.get("queryRef")]
    unit_entries = _extract_value_unit_overrides(objs)

    # ---- Tier B1: Programme compact variance heat strips (FIXED SEMANTIC RAG) ----
    if vid in PROG_COMPACT_HEAT_IDS:
        set_transparent_chrome(vis, visual_header_show=False)
        vis["visualContainerObjects"]["title"] = [{"properties": {"show": lit_bool(False)}}]

        heat_map: list[tuple[str, str, str]] = [
            ("Ahead", C["emerald_soft"], C["emerald"]),
            ("<1_Month", C["amber_tint"], C["amber_dark"]),
            ("<3_Month", C["soft_tint"], C["crimson_deep"]),
            ("<6_Month", C["crimson_mid_tint"], C["crimson_deep"]),
            (">6_Month", C["crimson_soft"], C["white"]),
        ]
        fill_entries: list[dict[str, Any]] = [
            {"properties": {"show": lit_bool(True), "fillColor": solid_color(C["card_bg"])}, "selector": {"id": "default"}}
        ]
        val_entries: list[dict[str, Any]] = [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "fontFamily": lit_str(FONT_DIN),
                    "fontSize": lit_num(18),
                    "bold": lit_bool(True),
                    "horizontalAlignment": lit_str("center"),
                    "fontColor": solid_color(C["dark_text"]),
                },
                "selector": {"id": "default"},
            },
        ] + unit_entries

        for qref in data_projs:
            for token, bg_hex, fg_hex in heat_map:
                if token in qref:
                    fill_entries.append(
                        {"properties": {"show": lit_bool(True), "fillColor": solid_color(bg_hex)}, "selector": {"metadata": qref}}
                    )
                    val_entries.append(
                        {"properties": {"fontColor": solid_color(fg_hex)}, "selector": {"metadata": qref}}
                    )
                    break

        objs["fillCustom"] = fill_entries
        objs["value"] = val_entries
        objs["label"] = [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}]
        objs["outline"] = [
            {"properties": {"show": lit_bool(True), "lineColor": solid_color(C["border"]), "weight": lit_num(1)}, "selector": {"id": "default"}}
        ]
        objs["shapeCustomRectangle"] = [{"properties": {"rectangleRoundedCurve": lit_int(8)}, "selector": {"id": "default"}}]
        objs["shadowCustom"] = [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}]
        objs.pop("accentBar", None)
        return

    # ---- Tier B2: Programme Critical / Near-Critical compact badge (FIXED SEMANTIC RAG) ----
    if vid == PROG_COMPACT_CRIT_ID:
        set_transparent_chrome(vis, visual_header_show=False)
        vis["visualContainerObjects"]["title"] = [{"properties": {"show": lit_bool(False)}}]
        objs["fillCustom"] = [
            {"properties": {"show": lit_bool(True), "fillColor": solid_color(C["card_bg"])}, "selector": {"id": "default"}},
            {"properties": {"show": lit_bool(True), "fillColor": solid_color(C["soft_tint"])}, "selector": {"metadata": "XER  Counts.Count_Critical_Tasks"}},
            {"properties": {"show": lit_bool(True), "fillColor": solid_color(C["amber_tint"])}, "selector": {"metadata": "XER  Counts.Count_NearCritical_Tasks"}},
        ]
        objs["value"] = [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "fontFamily": lit_str(FONT_DIN),
                    "fontSize": lit_num(18),
                    "bold": lit_bool(True),
                    "horizontalAlignment": lit_str("center"),
                    "fontColor": solid_color(C["dark_text"]),
                },
                "selector": {"id": "default"},
            },
            {"properties": {"fontColor": solid_color(C["crimson_deep"])}, "selector": {"metadata": "XER  Counts.Count_Critical_Tasks"}},
            {"properties": {"fontColor": solid_color(C["amber_dark"])}, "selector": {"metadata": "XER  Counts.Count_NearCritical_Tasks"}},
        ] + unit_entries
        objs["label"] = [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}]
        objs["outline"] = [
            {"properties": {"show": lit_bool(True), "lineColor": solid_color(C["border"]), "weight": lit_num(1)}, "selector": {"id": "default"}}
        ]
        objs["shapeCustomRectangle"] = [{"properties": {"rectangleRoundedCurve": lit_int(8)}, "selector": {"id": "default"}}]
        objs["shadowCustom"] = [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}]
        objs.pop("accentBar", None)
        return

    # ---- Tier B3: Programme neutral count-badge strips (ThemeDataColor(2) / Petrol Teal top bar) ----
    if vid in PROG_COMPACT_NEUTRAL_IDS:
        set_transparent_chrome(vis, visual_header_show=False)
        vis["visualContainerObjects"]["title"] = [{"properties": {"show": lit_bool(False)}}]
        accent_tok = "THEME" if vid in PROG_COMPACT_NEUTRAL_PRIMARY_IDS else C["petrol_teal"]
        objs["fillCustom"] = [
            {"properties": {"show": lit_bool(True), "fillColor": solid_color(C["card_bg"])}, "selector": {"id": "default"}}
        ]
        objs["value"] = [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "fontFamily": lit_str(FONT_DIN),
                    "fontSize": lit_num(18),
                    "bold": lit_bool(True),
                    "horizontalAlignment": lit_str("center"),
                    "fontColor": solid_color(C["dark_text"]),
                },
                "selector": {"id": "default"},
            },
        ] + unit_entries
        objs["label"] = [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}]
        objs["outline"] = [
            {"properties": {"show": lit_bool(True), "lineColor": solid_color(C["border"]), "weight": lit_num(1)}, "selector": {"id": "default"}}
        ]
        objs["accentBar"] = [
            {"properties": {"show": lit_bool(True), "position": lit_str("Top"), "width": lit_num(3), "color": accent_color(accent_tok)}, "selector": {"id": "default"}}
        ]
        objs["shapeCustomRectangle"] = [{"properties": {"rectangleRoundedCurve": lit_int(8)}, "selector": {"id": "default"}}]
        objs["shadowCustom"] = [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}]
        return

    # ---- Tier B4: Analysis 4 hidden 9-column Constraint count rows (Total uses ThemeDataColor(2)) ----
    if vid in ANALYSIS_CONSTRAINT_ROW_IDS:
        is_total = vid == "fc64d8be0e0201a8612b"
        apply_dcs_card_container(
            vis,
            show_bg=False,
            show_border=False,
            show_shadow=False,
            visual_header_show=False,
            title_mode="preserve",
            title_color=None if is_total else C["dark_text"],  # Total title inherits theme title_ink!
            title_size=11.0,
            title_align="left",
            title_uppercase=False,
            padding=(0, 0, 0, 0),
        )
        tile_bg = C["row_subtle"] if is_total else C["card_bg"]
        objs["fillCustom"] = [
            {"properties": {"show": lit_bool(True), "fillColor": solid_color(tile_bg), "transparency": lit_num(0)}, "selector": {"id": "default"}},
        ]
        objs["outline"] = [
            {
                "properties": {
                    "show": lit_bool(True),
                    "lineColor": theme_color(2, 0) if is_total else solid_color(C["border"]),
                    "weight": lit_num(1.5 if is_total else 1),
                },
                "selector": {"id": "default"},
            }
        ]
        objs["value"] = [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "fontFamily": lit_str(FONT_DIN),
                    "fontSize": lit_num(18),
                    "bold": lit_bool(True),
                    "horizontalAlignment": lit_str("center"),
                    "fontColor": solid_color(C["dark_text"]),
                    "textWrap": lit_bool(True),
                },
                "selector": {"id": "default"},
            },
        ] + unit_entries
        objs["label"] = [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}]
        objs["shapeCustomRectangle"] = [{"properties": {"rectangleRoundedCurve": lit_int(6)}, "selector": {"id": "default"}}]
        objs["shadowCustom"] = [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}]
        objs.pop("accentBar", None)
        return

    # ---- Tier A1: ACP 2x3-tile strips, SAS 4-tile strip, Resources 4-tile hero strip ----
    if vid in ("cb3b582b5e59eb099307", "9765a10937036950061a", "f72480fa3e7acadca7ee", "771dc5360ec0ec8ceaa6"):
        set_transparent_chrome(vis, visual_header_show=False)
        vis["visualContainerObjects"]["title"] = [{"properties": {"show": lit_bool(False)}}]

        val_size = 30
        if vid == "f72480fa3e7acadca7ee":
            val_size = 28
        elif vid in ("cb3b582b5e59eb099307", "9765a10937036950061a"):
            val_size = 32

        val_entries = [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "fontFamily": lit_str(FONT_DIN),
                    "fontSize": lit_num(val_size),
                    "bold": lit_bool(True),
                    "horizontalAlignment": lit_str("center"),
                    "fontColor": solid_color(C["dark_text"]),
                },
                "selector": {"id": "default"},
            },
        ] + unit_entries

        accent_entries: list[dict[str, Any]] = [
            {
                "properties": {
                    "show": lit_bool(True),
                    "position": lit_str("Top"),
                    "width": lit_num(4),
                    "color": solid_color(C["petrol_teal"]),
                },
                "selector": {"id": "default"},
            }
        ]

        if vid == "cb3b582b5e59eb099307":
            # Semantic Behind_Schedule_Flag conditional color: #709117 -> #15803D, #D50000 -> #D12330
            cond_expr = {
                "Conditional": {
                    "Cases": [
                        {
                            "Condition": {
                                "Comparison": {
                                    "ComparisonKind": 0,
                                    "Left": {
                                        "Measure": {
                                            "Expression": {"SourceRef": {"Entity": "Dynamic Titles & Formatting"}},
                                            "Property": "Behind_Schedule_Flag",
                                        }
                                    },
                                    "Right": {"Literal": {"Value": "0D"}},
                                }
                            },
                            "Value": {"Literal": {"Value": f"'{C['emerald']}'"}},
                        },
                        {
                            "Condition": {
                                "Comparison": {
                                    "ComparisonKind": 0,
                                    "Left": {
                                        "Measure": {
                                            "Expression": {"SourceRef": {"Entity": "Dynamic Titles & Formatting"}},
                                            "Property": "Behind_Schedule_Flag",
                                        }
                                    },
                                    "Right": {"Literal": {"Value": "1D"}},
                                }
                            },
                            "Value": {"Literal": {"Value": f"'{C['crimson']}'"}},
                        },
                    ]
                }
            }
            val_entries.append(
                {
                    "properties": {"fontColor": {"solid": {"color": {"expr": cond_expr}}}},
                    "selector": {"metadata": "XER S-Curve.Percentage_Actual_Finish"},
                }
            )
            accent_entries.extend([
                {"properties": {"color": solid_color(C["slate"])}, "selector": {"metadata": "XER S-Curve.Percentage_Baseline_Finish"}},
                {"properties": {"color": theme_color(2, 0)}, "selector": {"metadata": "XER S-Curve.Percentage_Actual_Finish"}},
                {"properties": {"color": solid_color(C["petrol_teal"])}, "selector": {"metadata": "XER S-Curve.Percentage_ToComplete"}},
            ])
        elif vid == "9765a10937036950061a":
            accent_entries.extend([
                {"properties": {"color": solid_color(C["emerald"])}, "selector": {"metadata": "XER S-Curve.Count_Actual_Finish"}},
                {"properties": {"color": solid_color(C["petrol_teal"])}, "selector": {"metadata": "XER S-Curve.Count_Remaining_Tasks_"}},
                {"properties": {"color": solid_color(C["slate"])}, "selector": {"metadata": "XER S-Curve.Count_Total_Tasks_"}},
            ])
        elif vid == "f72480fa3e7acadca7ee":
            # Accent bars use ThemeDataColor(2) so non-RAG Scorecard KPIs adapt across all 3 themes
            accent_entries.extend([
                {"properties": {"color": solid_color(C["petrol_teal"])}, "selector": {"metadata": "XER  Counts.Activities Planned"}},
                {"properties": {"color": theme_color(2, 0)}, "selector": {"metadata": "XER  Counts.Activities Achieved"}},
                {"properties": {"color": theme_color(2, 0)}, "selector": {"metadata": "XER Metrics.Completion Score"}},
                {"properties": {"color": solid_color(C["slate"])}, "selector": {"metadata": "Activity Completion.Activities Completed Last Period"}},
            ])
        elif vid == "771dc5360ec0ec8ceaa6":
            accent_entries.extend([
                {"properties": {"color": theme_color(2, 0)}, "selector": {"metadata": "Resources.Actual Quantity"}},
                {"properties": {"color": solid_color(C["petrol_teal"])}, "selector": {"metadata": "Resources.Remaining Quantity"}},
                {"properties": {"color": solid_color(C["slate"])}, "selector": {"metadata": "Resources.Total Quantity"}},
                {"properties": {"color": solid_color(C["muted_slate"])}, "selector": {"metadata": "Resources.Total Baseline Quantity"}},
            ])

        objs["value"] = val_entries
        objs["label"] = [
            {
                "properties": {
                    "show": lit_bool(True),
                    "fontFamily": lit_str(FONT_SEGOE_SEMIBOLD),
                    "fontSize": lit_num(10.5),
                    "fontColor": solid_color(C["muted"]),
                    "bold": lit_bool(True),
                    "textWrap": lit_bool(True),
                },
                "selector": {"id": "default"},
            }
        ]
        objs["fillCustom"] = [
            {"properties": {"show": lit_bool(True), "fillColor": solid_color(C["card_bg"]), "transparency": lit_num(0)}, "selector": {"id": "default"}}
        ]
        objs["outline"] = [
            {"properties": {"show": lit_bool(True), "lineColor": solid_color(C["border"]), "weight": lit_num(1)}, "selector": {"id": "default"}}
        ]
        objs["accentBar"] = accent_entries
        objs["shapeCustomRectangle"] = [{"properties": {"rectangleRoundedCurve": lit_int(12)}, "selector": {"id": "default"}}]
        objs["shadowCustom"] = [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}]
        if "layout" in objs and objs["layout"]:
            lprops = objs["layout"][0].setdefault("properties", {})
            lprops.setdefault("cellPadding", lit_int(8))
            lprops["backgroundShow"] = lit_bool(False)
        else:
            objs["layout"] = [{"properties": {"backgroundShow": lit_bool(False), "cellPadding": lit_int(8)}}]
        return

    # ---- Tier A2: Single/Dual Hero KPI cards (Resources Scenario x8, Calendar x8, Cross-WBS x4) ----
    accent_tok = RES_SCENARIO_KPI_ACCENTS.get(vid) or COMPACT_HERO_ACCENTS.get(vid, "THEME")
    is_compact_66 = vid in COMPACT_HERO_ACCENTS
    is_multi = len(data_projs) > 1

    if is_multi:
        set_transparent_chrome(vis, visual_header_show=False)
        vis["visualContainerObjects"]["title"] = [{"properties": {"show": lit_bool(False)}}]
        objs["fillCustom"] = [
            {"properties": {"show": lit_bool(True), "fillColor": solid_color(C["card_bg"]), "transparency": lit_num(0)}, "selector": {"id": "default"}}
        ]
        objs["outline"] = [
            {"properties": {"show": lit_bool(True), "lineColor": solid_color(C["border"]), "weight": lit_num(1)}, "selector": {"id": "default"}}
        ]
        objs["shapeCustomRectangle"] = [{"properties": {"rectangleRoundedCurve": lit_int(12)}, "selector": {"id": "default"}}]
    else:
        apply_dcs_card_container(
            vis,
            show_bg=True,
            bg_color=C["card_bg"],
            show_border=True,
            border_color=C["border"],
            border_radius=12,
            border_width=1,
            show_shadow=True,
            visual_header_show=False,
            title_mode="force_hide",
            padding=(2, 2, 4, 4),
        )
        objs["fillCustom"] = [{"properties": {"show": lit_bool(False)}}]
        objs["outline"] = [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}]

    # Critical semantic KPIs (Calendar/Cross-WBS crimson) keep crimson callout; neutral/theme KPIs use crisp dark_text
    val_color = solid_color(C["crimson"]) if accent_tok == C["crimson"] else solid_color(C["dark_text"])
    objs["value"] = [
        {"properties": {"show": lit_bool(True)}},
        {
            "properties": {
                "fontFamily": lit_str(FONT_DIN),
                "fontSize": lit_num(17 if is_compact_66 else 18),
                "bold": lit_bool(True),
                "horizontalAlignment": lit_str("center"),
                "fontColor": val_color,
            },
            "selector": {"id": "default"},
        },
    ] + unit_entries
    objs["label"] = [
        {
            "properties": {
                "show": lit_bool(True),
                "fontFamily": lit_str(FONT_SEGOE_SEMIBOLD),
                "fontSize": lit_num(9.5 if is_compact_66 else 10.0),
                "fontColor": solid_color(C["muted"]),
                "horizontalAlignment": lit_str("center"),
                "textWrap": lit_bool(True),
            },
            "selector": {"id": "default"},
        }
    ]
    objs["accentBar"] = [
        {
            "properties": {
                "show": lit_bool(True),
                "position": lit_str("Top"),
                "width": lit_num(3 if is_compact_66 else 4),
                "color": accent_color(accent_tok),
            },
            "selector": {"id": "default"},
        }
    ]
    objs["shadowCustom"] = [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}]
    objs["layout"] = [
        {
            "properties": {
                "backgroundShow": lit_bool(False),
                "cellPadding": lit_int(2 if is_compact_66 else 4),
            },
            "selector": {"id": "default"},
        }
    ]


def restyle_classic_card(vj: dict[str, Any], page_id: str) -> None:
    vid = vj["name"]
    vis = vj["visual"]
    objs = vis.setdefault("objects", {})

    if page_id == PAGE_SCHED_METRICS:
        set_transparent_chrome(vis, visual_header_show=False)
        if vid == "81ad6771956ff5d1741f":
            # Main Score card: preserves SM Score Colour measure binding; title inherits theme title_ink!
            apply_dcs_card_container(
                vis,
                show_bg=False,
                show_border=False,
                show_shadow=False,
                visual_header_show=False,
                title_mode="preserve",
                title_color=None,  # Inherit theme title_ink (#D12330 / #0F172A / #B45309)
                title_size=11.0,
                title_align="center",
                title_uppercase=True,
                padding=(4, 0, 4, 4),
            )
            lbl_props = objs.get("labels", [{}])[0].get("properties", {})
            lbl_props["fontFamily"] = lit_str(FONT_DIN)
            lbl_props["bold"] = lit_bool(True)
            objs["labels"] = [{"properties": lbl_props}]
            objs["categoryLabels"] = [{"properties": {"show": lit_bool(False), "color": solid_color(C["muted"])}}]
        elif vid == "70df662118bf4276a18e":
            vis["visualContainerObjects"]["title"] = [{"properties": {"show": lit_bool(False)}}]
            objs["labels"] = [{"properties": {"color": solid_color(C["muted"]), "fontFamily": lit_str(FONT_SEGOE), "fontSize": lit_num(10)}}]
            objs["categoryLabels"] = [{"properties": {"show": lit_bool(False), "color": solid_color(C["muted"])}}]
        return

    # Resources (5 hidden status/banner cards) & Calendar (1 hidden cliff callout)
    is_primary_accent = vid in ("8ccd002fac5dfe15fae1", "dfe45a9f6ada77e1e968")
    is_secondary_note = vid in ("267a11031012e4ad4e48", "43a8c411f9ebd9675ed5", "d0ef1452175fcccbadc7")
    apply_dcs_card_container(
        vis,
        show_bg=True,
        bg_color=C["row_subtle"] if is_secondary_note else C["card_bg"],
        show_border=True,
        border_color="THEME" if is_primary_accent else C["border"],
        border_radius=12,
        border_width=1,
        show_shadow=True,
        visual_header_show=False,
        title_mode="preserve",
        title_color=None if is_primary_accent else C["dark_text"],  # Primary cards inherit theme title_ink!
        title_size=10.5,
        title_align="left",
        title_uppercase=False,
        padding=(4, 4, 8, 8),
    )
    lbl_props = objs.get("labels", [{}])[0].get("properties", {})
    lbl_props["color"] = solid_color(C["dark_text"])
    lbl_props["fontFamily"] = lit_str(FONT_DIN if vid == "8ccd002fac5dfe15fae1" else FONT_SEGOE)
    objs["labels"] = [{"properties": lbl_props}]
    objs["categoryLabels"] = [{"properties": {"show": lit_bool(False)}}]


def restyle_gauge(vj: dict[str, Any]) -> None:
    vis = vj["visual"]
    objs = vis.setdefault("objects", {})
    set_transparent_chrome(vis, visual_header_show=False)
    vis["visualContainerObjects"]["title"] = [{"properties": {"show": lit_bool(False)}}]

    # Preserve DAX colour measure binding on dataPoint.fill & calloutValue.color
    if "dataPoint" in objs and objs["dataPoint"]:
        dp = objs["dataPoint"][0].setdefault("properties", {})
        dp["target"] = solid_color(C["dark_text"])
    if "calloutValue" in objs and objs["calloutValue"]:
        cv = objs["calloutValue"][0].setdefault("properties", {})
        cv["fontFamily"] = lit_str(FONT_DIN)
        cv["bold"] = lit_bool(True)


# ---------------------------------------------------------------------------
# 2. Slicers (slicer, advancedSlicerVisual, textSlicer) — Theme-Inheriting Active State!
# ---------------------------------------------------------------------------
def restyle_calendar_period_toggle(vj: dict[str, Any]) -> None:
    """Convert/style Calendar Monthly | Weekly toggle (ca27periodslc0000027) as 3-theme button slicer.

    Omits selection:selected & interaction:press overrides so theme.visualStyles.advancedSlicerVisual
    atomically swaps active pill fill AND contrasting text (#FFFFFF vs #111827) across all 3 themes!
    Preserves Field Parameter binding, strictSingleSelect=true, and saved 'Monthly' general.filter.
    """
    vis = vj["visual"]
    old_objs = vis.get("objects", {})

    saved_filter = None
    for ge in old_objs.get("general", []):
        if "filter" in ge.get("properties", {}):
            saved_filter = ge["properties"]["filter"]
            break

    vis["visualType"] = "advancedSlicerVisual"
    set_transparent_chrome(vis, visual_header_show=False)
    vis["visualContainerObjects"]["title"] = [{"properties": {"show": lit_bool(False)}}]
    vis["visualContainerObjects"]["padding"] = [
        {"properties": {"top": lit_num(0), "bottom": lit_num(0), "left": lit_num(0), "right": lit_num(0)}}
    ]

    gen_props: dict[str, Any] = {}
    if saved_filter is not None:
        gen_props["filter"] = saved_filter

    vis["objects"] = {
        "data": [{"properties": {}}],
        "general": [{"properties": gen_props}],
        "selection": [
            {
                "properties": {
                    "strictSingleSelect": lit_bool(True),
                    "singleSelect": lit_bool(False),
                }
            }
        ],
        "layout": [
            {
                "properties": {
                    "rowCount": lit_int(1),
                    "columnCount": lit_int(2),
                    "cellPadding": lit_int(4),
                }
            }
        ],
        "padding": [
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
        ],
        "shapeCustomRectangle": [
            {"properties": {"rectangleRoundedCurve": lit_int(6)}, "selector": {"id": "default"}}
        ],
        "shadowCustom": [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}],
        # Intentionally OMIT selection:selected / interaction:press so theme drives active pill + text!
        "fillCustom": [
            {"properties": {"show": lit_bool(True), "fillColor": solid_color(C["neutral"])}, "selector": {"id": "default"}},
            {"properties": {"show": lit_bool(True), "fillColor": solid_color(C["neutral_hover"])}, "selector": {"id": "interaction:hover"}},
        ],
        "outline": [
            {"properties": {"show": lit_bool(True)}},
            {"properties": {"show": lit_bool(True), "lineColor": solid_color(C["border_nav"]), "weight": lit_num(1)}, "selector": {"id": "default"}},
            {"properties": {"show": lit_bool(True), "lineColor": solid_color(C["slate_light"]), "weight": lit_num(1)}, "selector": {"id": "interaction:hover"}},
        ],
        "value": [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "fontFamily": lit_str(FONT_SEGOE_SEMIBOLD),
                    "fontSize": lit_num(9.5),
                    "horizontalAlignment": lit_str("center"),
                    "textWrap": lit_bool(False),
                    "fontColor": solid_color(C["slate"]),
                    "bold": lit_bool(False),
                },
                "selector": {"id": "default"},
            },
            {"properties": {"fontColor": solid_color(C["dark_nav"])}, "selector": {"id": "interaction:hover"}},
        ],
    }


def restyle_slicer(vj: dict[str, Any], stats: Counter) -> None:
    vid = vj["name"]
    vis = vj["visual"]
    objs = vis.setdefault("objects", {})

    broken = count_object_object(objs)
    if broken:
        stats["corrupted_slicer_fontColor_repaired"] += 1

    if vid == "ca27periodslc0000027":
        restyle_calendar_period_toggle(vj)
        return

    # Numeric range slider on Calendar (ca24fltslic000000024) — omit slider.color to inherit theme accent!
    if vid == "ca24fltslic000000024":
        apply_dcs_card_container(
            vis,
            show_bg=True,
            bg_color=C["card_bg"],
            show_border=True,
            border_color=C["border"],
            border_radius=8,
            border_width=1,
            show_shadow=False,
            visual_header_show=False,
            title_mode="force_hide",
            padding=(2, 2, 8, 8),
        )
        if "header" in objs and objs["header"]:
            hp = objs["header"][0].setdefault("properties", {})
            hp["fontColor"] = solid_color(C["muted"])
            hp["fontFamily"] = lit_str(FONT_SEGOE_SEMIBOLD)
        if "numericInputStyle" in objs and objs["numericInputStyle"]:
            np = objs["numericInputStyle"][0].setdefault("properties", {})
            np["fontColor"] = solid_color(C["dark_text"])
            np["fontFamily"] = lit_str(FONT_SEGOE)
        if "slider" in objs and objs["slider"]:
            objs["slider"][0].get("properties", {}).pop("color", None)
        return

    # Standard dropdown slicers (WBS, Activity Code, Resource Selection, 8 hidden Resources Scenario slicers)
    is_scenario_card = vj.get("isHidden", False)
    apply_dcs_card_container(
        vis,
        show_bg=True,
        bg_color=C["card_bg"],
        show_border=True,
        border_color=C["border"],
        border_radius=10 if is_scenario_card else 8,
        border_width=1,
        show_shadow=False,
        visual_header_show=False,
        title_mode="preserve",
        title_color=C["muted"],
        title_size=9.5 if not is_scenario_card else 10.5,
        title_align="left",
        title_uppercase=False,
        padding=(2, 2, 6, 6) if is_scenario_card else (0, 0, 0, 0),
    )
    if not is_scenario_card:
        vis["visualContainerObjects"]["spacing"] = [{"properties": {"verticalSpacing": lit_num(0)}}]

    # Preserve objects.general.filter & selfFilterEnabled; rewrite outlineColor (#0073BD -> #CBD5E1)
    if "general" in objs and objs["general"]:
        gp = objs["general"][0].setdefault("properties", {})
        gp["outlineColor"] = solid_color(C["border_nav"])
        gp["outlineWeight"] = lit_num(1)
    else:
        objs["general"] = [{"properties": {"outlineColor": solid_color(C["border_nav"]), "outlineWeight": lit_num(1)}}]

    # Rewrite items (remove #D50000 red text & '[object Object]' corruption -> crisp #252423, zero clipping)
    ip = objs.get("items", [{}])[0].get("properties", {}) if objs.get("items") else {}
    ip["fontColor"] = solid_color(C["dark_text"])
    ip["fontFamily"] = lit_str(FONT_SEGOE_SEMIBOLD)
    ip["background"] = solid_color(C["card_bg"])
    ip["bold"] = lit_bool(False)
    if not is_scenario_card:
        ip["padding"] = lit_num(0)
        ip["textSize"] = lit_num(10.5)
    if "Near Critical Threshold" in json.dumps(vis.get("query", {})):
        # Near Critical threshold dropdown: semantic amber, matching the Near Critical tile and count it drives
        ip["fontColor"] = solid_color(C["amber_dark"])
        ip["background"] = solid_color(C["amber_tint"])
        objs["general"][0]["properties"]["outlineColor"] = solid_color(C["amber_dark"])
    objs["items"] = [{"properties": ip}]

    if "header" in objs and objs["header"]:
        hp = objs["header"][0].setdefault("properties", {})
        if "fontColor" in hp:
            hp["fontColor"] = solid_color(C["muted"])


def restyle_advanced_slicer(vj: dict[str, Any]) -> None:
    vid = vj["name"]
    if vid == "ca27periodslc0000027":
        restyle_calendar_period_toggle(vj)
        return

    vis = vj["visual"]
    objs = vis.setdefault("objects", {})

    apply_dcs_card_container(
        vis,
        show_bg=False,
        show_border=False,
        show_shadow=False,
        visual_header_show=False,
        title_mode="preserve",
        title_color=C["muted"],
        title_size=10.0,
        title_align="left",
        title_uppercase=False,
        padding=(0, 0, 0, 0),
    )

    is_res_task_type = vid == "00fd2ccccacc893aaab0"
    def_font_size = lit_num(9.5) if is_res_task_type else lit_num(11)
    if not is_res_task_type:
        for ve in objs.get("value", []):
            if (ve.get("selector") or {}).get("id") == "default":
                if "fontSize" in ve.get("properties", {}):
                    def_font_size = ve["properties"]["fontSize"]
                break

    if is_res_task_type:
        objs["layout"] = [
            {
                "properties": {
                    "rowCount": lit_int(4),
                    "columnCount": lit_int(1),
                    "cellPadding": lit_int(1),
                }
            }
        ]
        objs["padding"] = [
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

    # Intentionally OMIT selection:selected / interaction:press / selection:mixed so theme drives active pill + text!
    objs["value"] = [
        {"properties": {"show": lit_bool(True)}},
        {
            "properties": {
                "fontFamily": lit_str(FONT_SEGOE_SEMIBOLD),
                "fontSize": def_font_size,
                "horizontalAlignment": lit_str("center"),
                "textWrap": lit_bool(not is_res_task_type),
                "fontColor": solid_color(C["slate"]),
                "bold": lit_bool(False),
            },
            "selector": {"id": "default"},
        },
        {
            "properties": {"fontColor": solid_color(C["dark_text"])},
            "selector": {"id": "interaction:hover"},
        },
    ]
    objs["fillCustom"] = [
        {"properties": {"show": lit_bool(True), "fillColor": solid_color(C["card_bg"])}, "selector": {"id": "default"}},
        {"properties": {"show": lit_bool(True), "fillColor": solid_color(C["neutral"])}, "selector": {"id": "interaction:hover"}},
    ]
    objs["outline"] = [
        {"properties": {"show": lit_bool(True)}},
        {"properties": {"show": lit_bool(True), "lineColor": solid_color(C["border_nav"]), "weight": lit_num(1)}, "selector": {"id": "default"}},
        {"properties": {"show": lit_bool(True), "lineColor": solid_color(C["slate_light"]), "weight": lit_num(1)}, "selector": {"id": "interaction:hover"}},
    ]
    objs["shapeCustomRectangle"] = [
        {"properties": {"rectangleRoundedCurve": lit_int(8)}, "selector": {"id": "default"}}
    ]
    objs["shadowCustom"] = [{"properties": {"show": lit_bool(False)}, "selector": {"id": "default"}}]


def restyle_text_slicer(vj: dict[str, Any]) -> None:
    vis = vj["visual"]
    objs = vis.setdefault("objects", {})
    is_hidden = vj.get("isHidden", False)
    apply_dcs_card_container(
        vis,
        show_bg=True,
        bg_color=C["card_bg"],
        show_border=True,
        border_color=C["border"],
        border_radius=10 if is_hidden else 8,
        border_width=1,
        show_shadow=False,
        visual_header_show=False,
        title_mode="preserve",
        title_color=C["muted"],
        title_size=10.5 if is_hidden else 9.5,
        title_align="left",
        title_uppercase=False,
        padding=(2, 2, 6, 6) if is_hidden else (0, 0, 0, 0),
    )
    if not is_hidden:
        vis["visualContainerObjects"]["spacing"] = [{"properties": {"verticalSpacing": lit_num(0)}}]
    if "inputText" in objs and objs["inputText"]:
        itp = objs["inputText"][0].setdefault("properties", {})
        itp["fontColor"] = solid_color(C["dark_text"])
        itp["fontFamily"] = lit_str(FONT_SEGOE)
        itp["borderShow"] = lit_bool(True)
        itp["borderColor"] = solid_color(C["border_nav"])
        itp["borderWidth"] = lit_num(1)
        itp["pillCornerRadius"] = lit_int(6)
    else:
        objs["inputText"] = [
            {
                "properties": {
                    "fontColor": solid_color(C["dark_text"]),
                    "fontFamily": lit_str(FONT_SEGOE),
                    "fontSize": lit_num(10.5),
                    "borderShow": lit_bool(True),
                    "borderColor": solid_color(C["border_nav"]),
                    "borderWidth": lit_num(1),
                    "pillCornerRadius": lit_int(6),
                }
            }
        ]


# ---------------------------------------------------------------------------
# 3. Native Tables & Matrices (tableEx, pivotTable) — Omit outlineColor to inherit Theme!
# ---------------------------------------------------------------------------
def restyle_table_or_matrix(vj: dict[str, Any], page_id: str) -> None:
    vid = vj["name"]
    vis = vj["visual"]
    objs = vis.setdefault("objects", {})
    vco = vis.setdefault("visualContainerObjects", {})

    # ---- Special Case 1: Sched. Metrics Metric Guide Modal Table ----
    if vid == "3417fca7eb12552c805f":
        apply_dcs_card_container(
            vis,
            show_bg=True,
            bg_color=C["card_bg"],
            show_border=True,
            border_color=C["border"],
            border_radius=12,
            border_width=1,
            show_shadow=False,
            visual_header_show=False,
            title_mode="force_hide",
            padding=(8, 8, 10, 10),
        )
        vco["stylePreset"] = [{"properties": {"name": lit_str("Minimal")}}]
        if "columnHeaders" in objs and objs["columnHeaders"]:
            ch = objs["columnHeaders"][0].setdefault("properties", {})
            ch["backColor"] = solid_color(C["row_subtle"])
            ch["fontColor"] = solid_color(C["dark_text"])
            ch["fontFamily"] = lit_str(FONT_SEGOE_SEMIBOLD)
            ch["bold"] = lit_bool(True)
        if "values" in objs and objs["values"]:
            vp = objs["values"][0].setdefault("properties", {})
            vp["fontColor"] = solid_color(C["dark_text"])
            vp["backColor"] = solid_color(C["card_bg"])
            vp["fontFamily"] = lit_str(FONT_SEGOE)
        # OMIT outlineColor so theme visualStyles.tableEx drives the 2px accent underline!
        objs["grid"] = [
            {
                "properties": {
                    "gridHorizontal": lit_bool(True),
                    "gridHorizontalColor": solid_color(C["border_light"]),
                    "gridVertical": lit_bool(False),
                    "outlineWeight": lit_num(2),
                }
            }
        ]
        # Fixed semantic RAG columns (Green / Amber / Red)
        for cf in objs.get("columnFormatting", []):
            meta = (cf.get("selector") or {}).get("metadata", "")
            p = cf.get("properties", {})
            if "Green" in meta:
                p["backColor"] = solid_color(C["emerald_tint"])
                p["fontColor"] = solid_color(C["emerald"])
            elif "Amber" in meta:
                p["backColor"] = solid_color(C["amber_tint"])
                p["fontColor"] = solid_color(C["amber_dark"])
            elif "Red" in meta:
                p["backColor"] = solid_color(C["soft_tint"])
                p["fontColor"] = solid_color(C["crimson_deep"])
        return

    # ---- Special Case 2: Heatmap Matrices (Calendar ca22calmatx & Cross-WBS 673df869) ----
    if vid in ("ca22calmatx000000022", "673df8690a32f9fdfeff"):
        apply_dcs_card_container(
            vis,
            show_bg=True,
            bg_color=C["card_bg"],
            show_border=True,
            border_color=C["border"],
            border_radius=12,
            border_width=1,
            show_shadow=True,
            visual_header_show=None,
            title_mode="preserve",
            title_color=None,  # Inherit theme title_ink
            title_size=13.0,
            title_align="left",
            title_uppercase=True,
            padding=(10, 8, 12, 12),
        )
        vco["stylePreset"] = [{"properties": {"name": lit_str("None")}}]
        if "columnHeaders" in objs and objs["columnHeaders"]:
            ch = objs["columnHeaders"][0].setdefault("properties", {})
            ch["backColor"] = solid_color(C["petrol_teal"])
            ch["fontColor"] = solid_color(C["white"])
            ch["fontFamily"] = lit_str(FONT_SEGOE_SEMIBOLD)
            ch["bold"] = lit_bool(True)
        if "rowHeaders" in objs and objs["rowHeaders"]:
            rh = objs["rowHeaders"][0].setdefault("properties", {})
            rh["backColor"] = solid_color(C["petrol_teal"])
            rh["fontColor"] = solid_color(C["white"])
            rh["fontFamily"] = lit_str(FONT_SEGOE_SEMIBOLD)
            rh["bold"] = lit_bool(True)
        # OMIT outlineColor -> inherits theme accent underline
        objs["grid"] = [
            {
                "properties": {
                    "gridHorizontal": lit_bool(True),
                    "gridHorizontalColor": solid_color(C["border_light"]),
                    "gridVertical": lit_bool(True),
                    "gridVerticalColor": solid_color(C["border_light"]),
                    "outlineWeight": lit_num(2),
                }
            }
        ]
        return

    # ---- Special Case 3: Summary pivotTable (PRESERVE expansionStates & columnWidth!) ----
    if vid == "f0d83bea745d929136aa":
        apply_dcs_card_container(
            vis,
            show_bg=True,
            bg_color=C["card_bg"],
            show_border=True,
            border_color=C["border"],
            border_radius=12,
            border_width=1,
            show_shadow=True,
            visual_header_show=None,
            title_mode="force_hide",
            padding=(8, 8, 10, 10),
        )
        vco["stylePreset"] = [{"properties": {"name": lit_str("Minimal")}}]
        if "columnHeaders" in objs and objs["columnHeaders"]:
            ch = objs["columnHeaders"][0].setdefault("properties", {})
            ch["backColor"] = solid_color(C["card_bg"])
            ch["fontColor"] = solid_color(C["dark_text"])
            ch["fontFamily"] = lit_str(FONT_SEGOE_SEMIBOLD)
            ch["bold"] = lit_bool(True)
        if "rowHeaders" in objs and objs["rowHeaders"]:
            rh = objs["rowHeaders"][0].setdefault("properties", {})
            rh["fontColor"] = solid_color(C["dark_text"])
            rh["fontFamily"] = lit_str(FONT_SEGOE)
        # Clean 9 half-shaded ColorId=9 Monthly Variance header backgrounds while preserving labelPrecision
        cleaned_cf: list[dict[str, Any]] = []
        for cf in objs.get("columnFormatting", []):
            p = dict(cf.get("properties", {}))
            if "backColor" in p:
                for k in ("backColor", "fontColor", "styleHeader", "styleTotal", "styleValues", "styleSubtotals"):
                    p.pop(k, None)
            if p:
                entry = dict(cf)
                entry["properties"] = p
                cleaned_cf.append(entry)
        objs["columnFormatting"] = cleaned_cf

        objs["rowTotal"] = [
            {
                "properties": {
                    "applyToHeaders": lit_bool(False),
                    "backColor": solid_color(C["row_subtle"]),
                    "fontColor": solid_color(C["dark_text"]),
                    "bold": lit_bool(True),
                }
            }
        ]
        # OMIT outlineColor -> inherits theme 2px accent underline
        objs["grid"] = [
            {
                "properties": {
                    "gridHorizontal": lit_bool(True),
                    "gridHorizontalColor": solid_color(C["border_light"]),
                    "gridVertical": lit_bool(False),
                    "outlineWeight": lit_num(2),
                }
            }
        ]
        # Semantic Behind_Schedule_Flag conditional #D50000 -> #D12330
        for ve in objs.get("values", []):
            fc = ve.get("properties", {}).get("fontColor", {}).get("solid", {}).get("color", {}).get("expr", {})
            if "Conditional" in fc:
                for case in fc["Conditional"].get("Cases", []):
                    val_lit = case.get("Value", {}).get("Literal", {})
                    if val_lit.get("Value", "").upper() == "'#D50000'":
                        val_lit["Value"] = f"'{C['crimson']}'"
        return

    # ---- Standard tableEx visuals (Programme x2, Resources x3, Calendar x2, Cross-WBS x2, Sched. Metrics 58fbc09d..) ----
    apply_dcs_card_container(
        vis,
        show_bg=True,
        bg_color=C["card_bg"],
        show_border=True,
        border_color=C["border"],
        border_radius=12,
        border_width=1,
        show_shadow=True,
        visual_header_show=None,
        title_mode="preserve",
        title_color=None,  # Inherit theme title_ink
        title_size=13.0,
        title_align="left",
        title_uppercase=True,
        padding=(10, 8, 12, 12),
    )
    vco["stylePreset"] = [{"properties": {"name": lit_str("Minimal")}}]

    ch = objs.get("columnHeaders", [{}])[0].get("properties", {}) if objs.get("columnHeaders") else {}
    ch["backColor"] = solid_color(C["card_bg"])
    ch["fontColor"] = solid_color(C["dark_text"])
    ch["fontFamily"] = lit_str(FONT_SEGOE_SEMIBOLD)
    ch["bold"] = lit_bool(True)
    objs["columnHeaders"] = [{"properties": ch}]

    if "values" in objs and objs["values"]:
        vp = objs["values"][0].setdefault("properties", {})
        vp["fontFamily"] = lit_str(FONT_SEGOE)
        vp["fontColorPrimary"] = solid_color(C["dark_text"])
        vp["backColorPrimary"] = solid_color(C["card_bg"])
        vp["backColorSecondary"] = solid_color(C["row_subtle"])
    else:
        objs["values"] = [
            {
                "properties": {
                    "fontFamily": lit_str(FONT_SEGOE),
                    "fontColorPrimary": solid_color(C["dark_text"]),
                    "backColorPrimary": solid_color(C["card_bg"]),
                    "backColorSecondary": solid_color(C["row_subtle"]),
                }
            }
        ]

    # OMIT outlineColor -> inherits theme 2px accent underline
    objs["grid"] = [
        {
            "properties": {
                "gridHorizontal": lit_bool(True),
                "gridHorizontalColor": solid_color(C["border_light"]),
                "gridVertical": lit_bool(False),
                "outlineWeight": lit_num(2),
            }
        }
    ]
    # Explicit idempotent column width polish:
    if vid == "224fd832199fc5bc1ac1":
        for cw in objs.get("columnWidth", []):
            meta = (cw.get("selector") or {}).get("metadata")
            if meta == "01 XER_TASK.task_code":
                cw.setdefault("properties", {})["value"] = lit_num(186)
            elif meta == "01 XER_TASK.task_name":
                cw.setdefault("properties", {})["value"] = lit_num(401)
    elif vid == "58fbc09d197fe53515d8":
        for cw in objs.get("columnWidth", []):
            if (cw.get("selector") or {}).get("metadata") == "XER Metrics.SM Restrictive Primary Count":
                cw.setdefault("properties", {})["value"] = lit_num(108)

    if "total" in objs and objs["total"]:
        tp = objs["total"][0].setdefault("properties", {})
        if get_lit_bool(tp.get("totals")) is not False:
            tp["fontColor"] = solid_color(C["dark_text"])
            tp["backColor"] = solid_color(C["row_subtle"])
            tp["bold"] = lit_bool(True)


# ---------------------------------------------------------------------------
# 4. Native Charts (32 across 8 Visible Pages)
# ---------------------------------------------------------------------------
def _style_chart_axes_and_legend(objs: dict[str, Any], *, is_sparkline: bool = False) -> None:
    if is_sparkline:
        return
    if "categoryAxis" in objs and objs["categoryAxis"]:
        ca = objs["categoryAxis"][0].setdefault("properties", {})
        ca["labelColor"] = solid_color(C["dark_axis"])
        ca["fontFamily"] = lit_str(FONT_SEGOE)
        ca["titleColor"] = solid_color(C["muted"])
        ca["gridlineShow"] = lit_bool(False)
    if "valueAxis" in objs and objs["valueAxis"]:
        va = objs["valueAxis"][0].setdefault("properties", {})
        va["labelColor"] = solid_color(C["dark_axis"])
        va["fontFamily"] = lit_str(FONT_SEGOE)
        va["titleColor"] = solid_color(C["muted"])
        va["gridlineStyle"] = lit_str("dotted")
        va["gridlineColor"] = solid_color(C["border_light"])
        if get_lit_bool(va.get("secShow")) is True:
            va["secLabelColor"] = solid_color(C["dark_axis"])
            va["secFontFamily"] = lit_str(FONT_SEGOE)
    if "legend" in objs and objs["legend"]:
        lg = objs["legend"][0].setdefault("properties", {})
        lg["labelColor"] = solid_color(C["dark_text"])
        lg["fontFamily"] = lit_str(FONT_SEGOE)


def _set_datapoint_colors(
    objs: dict[str, Any],
    mapping: list[tuple[str, str]],
    *,
    preserve_transparent_qref: str | None = None,
    transparent_color: str = C["white"],
) -> None:
    dps: list[dict[str, Any]] = []
    for qref, token in mapping:
        dps.append({"properties": {"fill": accent_color(token)}, "selector": {"metadata": qref}})
    if preserve_transparent_qref:
        dps.append(
            {
                "properties": {"fill": solid_color(transparent_color), "transparency": lit_num(100)},
                "selector": {"metadata": preserve_transparent_qref},
            }
        )
    objs["dataPoint"] = dps


def restyle_chart(vj: dict[str, Any], page_id: str) -> None:
    vid = vj["name"]
    vis = vj["visual"]
    vt = vis["visualType"]
    objs = vis.setdefault("objects", {})
    qstate = vis.get("query", {}).get("queryState", {})

    # ---- Sched. Metrics 11 Sparklines ----
    if page_id == PAGE_SCHED_METRICS and vt == "lineChart":
        set_transparent_chrome(vis, visual_header_show=False)
        vis["visualContainerObjects"]["title"] = [{"properties": {"show": lit_bool(False)}}]
        y_qrefs = [p["queryRef"] for p in qstate.get("Y", {}).get("projections", []) if "queryRef" in p]
        # Score sparkline (c7f71fd2..) uses ThemeDataColor(2) (fixing white-on-white & adapting to 3 themes!);
        # 10 individual DCMA metric sparklines use Petrol Teal
        stroke_tok = "THEME" if vid == "c7f71fd2e347b3f85c92" else C["petrol_teal"]

        objs["lineStyles"] = [
            {
                "properties": {
                    "showMarker": lit_bool(True),
                    "strokeWidth": lit_num(2),
                    "strokeColor": accent_color(stroke_tok),
                    "markerColor": solid_color(C["dark_text"]),
                    "markerSize": lit_num(3),
                }
            }
        ]
        objs["dataPoint"] = [
            {"properties": {"fill": accent_color(stroke_tok)}, "selector": {"metadata": qr}} for qr in y_qrefs
        ]
        if "labels" in objs and objs["labels"]:
            lp = objs["labels"][0].setdefault("properties", {})
            lp["color"] = solid_color(C["dark_text"])
            lp["fontFamily"] = lit_str(FONT_SEGOE_SEMIBOLD)
            lp["enableBackground"] = lit_bool(True)
            lp["backgroundColor"] = solid_color(C["white"])
            lp["backgroundTransparency"] = lit_num(15)
        return

    # ---- Activity Completion Progress 2 S-Curve lineCharts ----
    if page_id == PAGE_ACP and vid in ("3a684d5bf7914a28f880", "c31a9c8d66fe65940159"):
        apply_dcs_card_container(
            vis,
            show_bg=False,
            show_border=False,
            show_shadow=False,
            visual_header_show=None,
            title_mode="force_hide",
            padding=(0, 4, 6, 6),
        )
        _style_chart_axes_and_legend(objs)
        if "zoom" in objs:
            objs["zoom"] = [{"properties": {"show": lit_bool(False)}}]
        if vid == "c31a9c8d66fe65940159":
            _set_datapoint_colors(
                objs,
                [
                    ("XER S-Curve.Percentage_Cumulative_Actual_Finish", "THEME"),
                    ("XER S-Curve.Percentage_Cumulative_Early", C["petrol_teal"]),
                    ("XER S-Curve.Percentage_Cumulative_Late", C["sand"]),
                    ("XER S-Curve.Percentage_Cumulative_BL_Early", C["slate"]),
                    ("XER S-Curve.Percentage_Cumulative_BL_Late", C["slate_light"]),
                ],
            )
        else:
            _set_datapoint_colors(
                objs,
                [
                    ("XER S-Curve.Cumulative_Count_Actual_Finish", "THEME"),
                    ("XER S-Curve.Cumulative_Count_Early_TT_Task", C["petrol_teal"]),
                    ("XER S-Curve.Cumulative_Count_Late_TT_Task", C["sand"]),
                    ("XER S-Curve.Cumulative_Count_BL_Early_TT_Task", C["slate"]),
                    ("XER S-Curve.Cumulative_Count_BL_Late_TT_Task", C["slate_light"]),
                ],
            )
        if "labels" in objs:
            objs["labels"] = [e for e in objs["labels"] if "status_code" not in json.dumps(e.get("selector") or {})]
        return

    # ---- All remaining 19 full-card charts (title_color=None inherits theme title_ink!) ----
    apply_dcs_card_container(
        vis,
        show_bg=True,
        bg_color=C["card_bg"],
        show_border=True,
        border_color=C["border"],
        border_radius=12,
        border_width=1,
        show_shadow=True,
        visual_header_show=None,
        title_mode="preserve",
        title_color=None,  # Inherit theme title_ink (#D12330 / #0F172A / #B45309)
        title_size=13.0,
        title_align="left",
        title_uppercase=True,
        padding=(10, 8, 12, 12),
    )
    _style_chart_axes_and_legend(objs)

    # Disable zoom sliders cleanly across all Cartesian/area/line/combo charts (incl. all 5 Analysis charts)
    if "zoom" in objs:
        objs["zoom"] = [{"properties": {"show": lit_bool(False)}}]

    if "labels" in objs and objs["labels"]:
        lp0 = objs["labels"][0].setdefault("properties", {})
        if get_lit_bool(lp0.get("show")) is True or "enableBackground" in lp0:
            lp0["enableBackground"] = lit_bool(False)
            lp0.pop("backgroundTransparency", None)
            lp0.pop("backgroundColor", None)
            lp0["color"] = solid_color(C["dark_text"])
            lp0["fontFamily"] = lit_str(FONT_SEGOE_SEMIBOLD)

    # Per-chart series palettes (ThemeDataColor(2) for non-semantic brand primary; fixed hex for semantic RAG)
    if vid == "5a895a790b0217498ab6":  # Summary: Activity Completion Score
        _set_datapoint_colors(objs, [("XER Metrics.Completion Score", "THEME")])
    elif vid == "9759c3afd759048e617e":  # Summary: Activity Completion %
        _set_datapoint_colors(
            objs,
            [
                ("XER S-Curve.Percentage_Cumulative_Actual_Finish", "THEME"),
                ("XER S-Curve.Percentage_Cumulative_Early", C["petrol_teal"]),
                ("XER S-Curve.Percentage_Cumulative_BL_Early", C["muted_slate"]),
            ],
        )
        if "labels" in objs:
            objs["labels"] = [e for e in objs["labels"] if "status_code" not in json.dumps(e.get("selector") or {})]
    elif vid == "7d73fb0095030dc00414":  # Summary: Monthly Delay Tracker (FIXED SEMANTIC RAG + hide stray ● 0)
        helper_qref = "XER  Counts.PreviousMonth_FinishVariance_Ahead_TT_Task"
        for proj in qstate.get("Y", {}).get("projections", []):
            if proj.get("queryRef") == helper_qref:
                proj["displayName"] = "\u200B"
        _set_datapoint_colors(
            objs,
            [
                ("XER  Counts.PreviousMonth_FinishVariance_Ahead_TT_Task (-1)", C["emerald"]),
                ("XER  Counts.PreviousMonth_FinishVariance_<1_Month_TT_Task", C["sand"]),
                ("XER  Counts.PreviousMonth_FinishVariance_<3_Month_TT_Task", C["amber"]),
                ("XER  Counts.PreviousMonth_FinishVariance_<6_Month_TT_Task", C["crimson_bright"]),
                ("XER  Counts.PreviousMonth_FinishVariance_>6_Month_TT_Task", C["crimson_deep"]),
            ],
            preserve_transparent_qref=helper_qref,
            transparent_color=C["white"],
        )
        objs["lineStyles"] = [
            {"properties": {"showMarker": lit_bool(True), "areaShow": lit_bool(True)}},
            {
                "properties": {
                    "areaShow": lit_bool(False),
                    "showMarker": lit_bool(False),
                    "strokeWidth": lit_num(0),
                },
                "selector": {"metadata": helper_qref},
            },
        ]
        objs["y1AxisReferenceLine"] = [
            {
                "properties": {
                    "show": lit_bool(True),
                    "displayName": lit_str("Zero baseline"),
                    "value": lit_num(0),
                    "lineColor": solid_color(C["slate_light"]),
                    "style": lit_str("dashed"),
                    "position": lit_str("front"),
                    "dataLabelShow": lit_bool(False),
                },
                "selector": {"id": "1"},
            }
        ]
    elif vid == "a62d522cc32a6e801038":  # Summary (hidden): Baseline Delay Tracker (FIXED SEMANTIC RAG)
        for proj in qstate.get("Y", {}).get("projections", []):
            if proj.get("queryRef") == "XER  Counts.Baseline_FinishVariance_All_Other":
                proj["displayName"] = "On Track / Ahead"
        _set_datapoint_colors(
            objs,
            [
                ("XER  Counts.Baseline_FinishVariance_<1_Month_TT_Task", C["sand"]),
                ("XER  Counts.Baseline_FinishVariance_<3_Month_TT_Task", C["amber"]),
                ("XER  Counts.Baseline_FinishVariance_<6_Month_TT_Task", C["crimson_bright"]),
                ("XER  Counts.Baseline_FinishVariance_>6_Month_TT_Task", C["crimson_deep"]),
                ("XER  Counts.Baseline_FinishVariance_All_Other", C["slate_light"]),
            ],
        )
    elif vid == "9d12bdba2dd507e3b52d":  # Programme: Waterfall (FIXED SEMANTIC RAG + Slate Charcoal Total)
        objs["sentimentColors"] = [
            {
                "properties": {
                    "decreaseFill": solid_color(C["emerald"]),
                    "increaseFill": solid_color(C["crimson"]),
                    "totalFill": solid_color(C["slate"]),
                }
            }
        ]
        if "y1AxisReferenceLine" in objs:
            for rl in objs["y1AxisReferenceLine"]:
                rl.setdefault("properties", {})["lineColor"] = solid_color(C["muted_slate"])
    elif vid == "c508fae91e99331aa7e0":  # Schedule Adherence Scorecard: Combo (deduplicate status_code selectors!)
        def _status_sel(val: str) -> dict[str, Any]:
            return {
                "data": [
                    {
                        "scopeId": {
                            "Comparison": {
                                "ComparisonKind": 0,
                                "Left": {
                                    "Column": {
                                        "Expression": {"SourceRef": {"Entity": "01 XER_TASK"}},
                                        "Property": "status_code",
                                    }
                                },
                                "Right": {"Literal": {"Value": f"'{val}'"}},
                            }
                        }
                    }
                ]
            }

        objs["dataPoint"] = [
            {"properties": {"fill": solid_color(C["emerald"])}, "selector": _status_sel("Complete")},
            {"properties": {"fill": solid_color(C["petrol_teal"])}, "selector": _status_sel("In Progress")},
            {"properties": {"fill": solid_color(C["border_nav"])}, "selector": _status_sel("Not Started")},
            {"properties": {"fill": theme_color(2, 0)}, "selector": {"metadata": "XER S-Curve.Cumulative_Count_Actual_Finish"}},
            {"properties": {"fill": solid_color(C["amber"])}, "selector": {"metadata": "XER S-Curve.Cumulative_Count_Finish_TT_Task"}},
            {"properties": {"fill": solid_color(C["slate"])}, "selector": {"metadata": "XER S-Curve.Cumulative_Count_BL_Finish_TT_Task"}},
        ]
        if "xAxisReferenceLine" in objs:
            for rl in objs["xAxisReferenceLine"]:
                p = rl.setdefault("properties", {})
                p["lineColor"] = solid_color(C["crimson"])
                p["dataLabelColor"] = solid_color(C["crimson"])
        if "totals" in objs and objs["totals"]:
            tp = objs["totals"][0].setdefault("properties", {})
            tp["enableBackground"] = lit_bool(False)
            tp["color"] = solid_color(C["dark_text"])
    elif vid == "d72aba6b4758fe6616f2":  # Schedule Adherence Scorecard: Score sparkline
        apply_dcs_card_container(
            vis,
            show_bg=True,
            bg_color=C["card_bg"],
            show_border=True,
            border_color=C["border"],
            border_radius=12,
            border_width=1,
            show_shadow=True,
            visual_header_show=None,
            title_mode="force_show",
            title_text_override="COMPLETION SCORE TREND",
            title_color=None,  # Inherit theme title_ink
            title_size=11.0,
            title_align="left",
            title_uppercase=True,
            padding=(6, 4, 12, 26),
        )
        objs["lineStyles"] = [
            {
                "properties": {
                    "showMarker": lit_bool(True),
                    "strokeWidth": lit_num(2),
                    "strokeColor": theme_color(2, 0),
                    "markerColor": solid_color(C["dark_text"]),
                }
            }
        ]
        _set_datapoint_colors(objs, [("XER Metrics.Completion Score", "THEME")])
        if "labels" in objs and objs["labels"]:
            lp = objs["labels"][0].setdefault("properties", {})
            lp["show"] = lit_bool(True)
            lp["enableBackground"] = lit_bool(True)
            lp["backgroundColor"] = solid_color(C["white"])
            lp["backgroundTransparency"] = lit_num(15)
            lp["color"] = solid_color(C["dark_text"])
            lp["fontFamily"] = lit_str(FONT_SEGOE_SEMIBOLD)
            lp["fontSize"] = lit_num(8.5)
            lp["bold"] = lit_bool(True)
    elif vid == "bb2e46e5dbae497008e6":  # Resources: Main Combo
        _set_datapoint_colors(
            objs,
            [
                ("Resources.Actual Quantity", "THEME"),
                ("Resources.Remaining Quantity", C["petrol_teal"]),
                ("Resources.Cumulative Quantity", C["slate"]),
                ("Resources.Cumulative Baseline Quantity", C["sand"]),
            ],
        )
        for er in objs.get("error", []):
            p = er.get("properties", {})
            if "barColor" in p:
                p["barColor"] = theme_color(2, 0)
    elif vid == "fa2eaf106e8ead20b935":  # Resources (hidden): Scenario Combo
        _set_datapoint_colors(
            objs,
            [
                ("Resource Scenario Measures.Scenario Chart Quantity", "THEME"),
                ("Resource Scenario Measures.Scenario Chart Cumulative Quantity", C["petrol_teal"]),
            ],
        )
    elif vid == "cs21workbar000000021":  # Calendar (hidden): Work vs Wait barChart (FIXED SEMANTIC blackout)
        _set_datapoint_colors(
            objs,
            [
                ("XER Measures.CA Activity Remaining Working Days", C["petrol_teal"]),
                ("XER Measures.CA Activity Standard Non-Working Days", C["border_nav"]),
                ("XER Measures.CA Activity Exception Blackout Days", C["crimson"]),
            ],
        )
        if "totals" in objs and objs["totals"]:
            tp = objs["totals"][0].setdefault("properties", {})
            tp["enableBackground"] = lit_bool(False)
            tp["color"] = solid_color(C["dark_text"])
    elif vid == "cs23scatter000000023":  # Calendar (hidden): Outlier scatter (FIXED SEMANTIC criticality)
        def _crit_sel(val: str) -> dict[str, Any]:
            return {
                "data": [
                    {
                        "scopeId": {
                            "Comparison": {
                                "ComparisonKind": 0,
                                "Left": {
                                    "Column": {
                                        "Expression": {"SourceRef": {"Entity": "Filter_Critical_Status"}},
                                        "Property": "CriticalStatus",
                                    }
                                },
                                "Right": {"Literal": {"Value": f"'{val}'"}},
                            }
                        }
                    }
                ]
            }

        objs["dataPoint"] = [
            {"properties": {"fill": solid_color(C["crimson"])}, "selector": _crit_sel("Critical")},
            {"properties": {"fill": solid_color(C["amber"])}, "selector": _crit_sel("Near Critical")},
            {"properties": {"fill": solid_color(C["slate_light"])}, "selector": _crit_sel("Non-Critical")},
        ]
    elif vid == "cs26cliffch000000026":  # Calendar (hidden): Cliff step lineChart (preserve yAxis titleText!)
        _set_datapoint_colors(objs, [("XER Measures.CS Cliff Finish Shift Days", C["crimson"])])
        for rl in objs.get("xAxisReferenceLine", []):
            p = rl.get("properties", {})
            rid = (rl.get("selector") or {}).get("id")
            if rid == "1":
                p["lineColor"] = solid_color(C["slate"])
                p["dataLabelColor"] = solid_color(C["dark_text"])
            elif rid == "2":
                p["lineColor"] = solid_color(C["crimson"])
                p["dataLabelColor"] = solid_color(C["crimson"])
        for rl in objs.get("y1AxisReferenceLine", []):
            p = rl.get("properties", {})
            p["lineColor"] = solid_color(C["slate"])
            p["dataLabelColor"] = solid_color(C["dark_text"])
    elif vid == "7ad5b8e76591c9b749e7":  # Cross-WBS: Top 15 Interfaces (FIXED SEMANTIC driving links)
        _set_datapoint_colors(
            objs,
            [
                ("WBS Measures.CWBS Interface Driving Links", C["crimson"]),
                ("WBS Measures.CWBS Interface Non-Driving Links", C["border_nav"]),
            ],
        )
        if "totals" in objs and objs["totals"]:
            tp = objs["totals"][0].setdefault("properties", {})
            tp["enableBackground"] = lit_bool(False)
            tp["color"] = solid_color(C["dark_text"])
    elif vid == "a443a42b6ed02244a6dc":  # Analysis: Float % 100% stacked area (FIXED SEMANTIC float bands)
        _set_datapoint_colors(
            objs,
            [
                ("XER  Counts.Count_Incomplete_Float_Less_0", C["crimson_deep"]),
                ("XER  Counts.Count_Incomplete_Float_0_to_10", C["crimson"]),
                ("XER  Counts.Count_Incomplete_Float_10_to_30", C["amber"]),
                ("XER  Counts.Count_Incomplete_Float_30_to_50", C["sand"]),
                ("XER  Counts.Count_Incomplete_Float_More_50", C["petrol_teal"]),
            ],
        )
    elif vid == "92a3e137070d4b221c37":  # Analysis: Float Count lineChart (FIXED SEMANTIC float bands)
        _set_datapoint_colors(
            objs,
            [
                ("XER  Counts.Count_Tasks", C["slate"]),
                ("XER  Counts.Count_Remaining_Tasks", C["petrol_teal"]),
                ("XER  Counts.Count_Incomplete_Float_Less_50", C["sand"]),
                ("XER  Counts.Count_Incomplete_Float_Less_30", C["amber"]),
                ("XER  Counts.Count_Incomplete_Float_Less_10", C["crimson"]),
                ("XER  Counts.Count_Incomplete_Float_Less_0", C["crimson_deep"]),
            ],
        )
    elif vid == "f0c9695069063ce1e7a5":  # Analysis (hidden): Rem Dur % 100% stacked area (FIXED SEMANTIC duration bands)
        _set_datapoint_colors(
            objs,
            [
                ("XER  Counts.Count_Rem_Duration_0_to_10", C["emerald"]),
                ("XER  Counts.Count_Rem_Duration_10_to_20", C["petrol_teal"]),
                ("XER  Counts.Count_Rem_Duration_20_to_30", C["sand"]),
                ("XER  Counts.Count_Rem_Duration_30_to_44", C["amber"]),
                ("XER  Counts.Count_Rem_Duration_>44d", C["crimson"]),
            ],
        )
    elif vid == "8d4942bbdcedd4a00594":  # Analysis (hidden): Rem Dur Count lineChart (FIXED SEMANTIC duration bands)
        _set_datapoint_colors(
            objs,
            [
                ("XER  Counts.Count_Tasks", C["slate"]),
                ("XER  Counts.Count_Remaining_Tasks", C["muted_slate"]),
                ("XER  Counts.Count_Rem_Duration_Less_44", C["amber"]),
                ("XER  Counts.Count_Rem_Duration_Less_30", C["sand"]),
                ("XER  Counts.Count_Rem_Duration_Less_20", C["petrol_teal"]),
                ("XER  Counts.Count_Rem_Duration_Less_10", C["crimson"]),
            ],
        )
    elif vid == "5da707f9b0d8db0d2b6e":  # Analysis (hidden): Constraints % lineChart (9 series)
        y_qrefs = [p["queryRef"] for p in qstate.get("Y", {}).get("projections", []) if "queryRef" in p]
        _set_datapoint_colors(
            objs,
            [(qr, DCS_SERIES_PALETTE[idx % len(DCS_SERIES_PALETTE)]) for idx, qr in enumerate(y_qrefs)],
        )
        if "lineStyles" in objs:
            objs["lineStyles"] = [
                e for e in objs["lineStyles"] if (e.get("selector") or {}).get("metadata") != "XER  Counts.CS_MEOB_Count"
            ]


# ---------------------------------------------------------------------------
# 5. Custom Visuals (P6WBSMatrix x17, LongestPathVisual x1, Deneb x1)
# ---------------------------------------------------------------------------
def restyle_p6_wbs_matrix(vj: dict[str, Any], is_drillthrough: bool) -> None:
    vis = vj["visual"]
    objs = vis.setdefault("objects", {})

    apply_dcs_card_container(
        vis,
        show_bg=True,
        bg_color=C["card_bg"],
        show_border=True,
        border_color=C["border"],
        border_radius=12,
        border_width=1,
        show_shadow=True,
        visual_header_show=None,
        title_mode="preserve",
        title_color=None,  # Inherit theme title_ink
        title_size=13.0,
        title_align="left",
        title_uppercase=True,
        padding=(8, 8, 10, 10) if not is_drillthrough else (6, 6, 8, 8),
    )

    # W2TH multi-hue WBS Hierarchy Colour Ladder (all 7 WBS levels clearly distinguishable!)
    objs["wbsBands"] = [
        {
            "properties": {
                "level0Background": solid_color(C["petrol_teal"]),  # #1F4E5F Deep Slate Teal
                "level0Colour": solid_color(C["white"]),            # #FFFFFF
                "level1Background": solid_color(C["crimson"]),      # #D12330 ACCIONA Crimson
                "level1Colour": solid_color(C["white"]),            # #FFFFFF
                "level2Background": solid_color(C["slate"]),        # #334155 Slate Charcoal
                "level2Colour": solid_color(C["white"]),            # #FFFFFF
                "level3Background": solid_color(C["sand"]),         # #E0A96D Warm Amber-Sand
                "level3Colour": solid_color(C["dark_text"]),        # #252423
                "level4Background": solid_color(C["soft_tint"]),    # #FCE8EA Soft Crimson Blush
                "level4Colour": solid_color(C["dark_text"]),        # #252423
                "level5Background": solid_color(C["teal_tint"]),    # #E6F0F3 Soft Teal Tint
                "level5Colour": solid_color(C["dark_text"]),        # #252423
                "level6Background": solid_color(C["neutral"]),      # #EDF0F4 Cool Slate Mist
                "level6Colour": solid_color(C["dark_text"]),        # #252423
            }
        }
    ]

    ch = objs.get("columnHeaders", [{}])[0].get("properties", {}) if objs.get("columnHeaders") else {}
    ch["background"] = solid_color(C["card_bg"])
    ch["colour"] = solid_color(C["dark_text"])
    ch["bold"] = lit_bool(True)
    objs["columnHeaders"] = [{"properties": ch}]

    gp = objs.get("grid", [{}])[0].get("properties", {}) if objs.get("grid") else {}
    gp["colour"] = solid_color(C["border_light"])
    objs["grid"] = [{"properties": gp}]

    # Fixed semantic sign-rule colors inside values (preserve all widths, alignments, wrapping!)
    for entry in objs.get("values", []):
        p = entry.get("properties", {})
        if "rule" in p:
            if "belowColour" in p:
                p["belowColour"] = solid_color(C["crimson"])
            if "equalColour" in p:
                p["equalColour"] = solid_color(C["crimson"])
            if "aboveColour" in p:
                old_raw = json.dumps(p["aboveColour"])
                if '"ColorId": 3' in old_raw or C["emerald"] in old_raw:
                    p["aboveColour"] = solid_color(C["emerald"])
                else:
                    p["aboveColour"] = solid_color(C["dark_text"])


def restyle_longest_path(vj: dict[str, Any], stats: Counter) -> None:
    """Option A approved: pin every ColorId 2..9 to fixed ACCIONA DCS semantic hexes, fix L1-L3 dark-on-dark
    with neutral slate ladder, replace #FF30AF/#007B0A, and clear stale M80 Ring Road wbsExpandedState.
    """
    vis = vj["visual"]
    objs = vis.setdefault("objects", {})

    apply_dcs_card_container(
        vis,
        show_bg=True,
        bg_color=C["card_bg"],
        show_border=True,
        border_color=C["border"],
        border_radius=12,
        border_width=1,
        show_shadow=True,
        visual_header_show=None,
        title_mode="force_hide",
        padding=(6, 6, 8, 8),
    )

    if "dataDateLine" in objs and objs["dataDateLine"]:
        objs["dataDateLine"][0].setdefault("properties", {})["lineColor"] = solid_color(C["crimson"])
    if "comparisonBars" in objs and objs["comparisonBars"]:
        cb = objs["comparisonBars"][0].setdefault("properties", {})
        cb["baselineColor"] = solid_color(C["emerald"])
        cb["previousUpdateColor"] = solid_color(C["muted_slate"])  # Matches textbox "(in slate grey)"
    if "criticalPath" in objs and objs["criticalPath"]:
        cp = objs["criticalPath"][0].setdefault("properties", {})
        cp["criticalPathColor"] = solid_color(C["crimson"])
        cp["nearCriticalColor"] = solid_color(C["amber"])
    if "connectorLines" in objs and objs["connectorLines"]:
        objs["connectorLines"][0].setdefault("properties", {})["connectorColor"] = solid_color(C["slate"])
    if "projectEndLine" in objs and objs["projectEndLine"]:
        objs["projectEndLine"][0].setdefault("properties", {})["lineColor"] = solid_color(C["petrol_teal"])
    if "legendColors" in objs and objs["legendColors"]:
        # legendCategoryOrder: ["<1 Month", ">6 Months", "1-3 Months", "3-6 Months", "Ahead", "No Variance"]
        lc = objs["legendColors"][0].setdefault("properties", {})
        lc["color1"] = solid_color(C["sand"])
        lc["color2"] = solid_color(C["crimson_deep"])
        lc["color3"] = solid_color(C["amber"])
        lc["color4"] = solid_color(C["crimson"])
        lc["color5"] = solid_color(C["emerald"])
        lc["color6"] = solid_color(C["petrol_teal"])
    if "textAndLabels" in objs and objs["textAndLabels"]:
        objs["textAndLabels"][0].setdefault("properties", {})["labelColor"] = solid_color(C["dark_text"])
    if "gridLines" in objs and objs["gridLines"]:
        gl = objs["gridLines"][0].setdefault("properties", {})
        gl["timelineLabelColor"] = solid_color(C["white"])
        gl["gridLineColor"] = solid_color(C["border_light"])
    if "wbsGrouping" in objs and objs["wbsGrouping"]:
        objs["wbsGrouping"][0].setdefault("properties", {})["groupSummaryColor"] = solid_color(C["muted_slate"])

    # W2TH multi-hue WBS Hierarchy Colour Ladder (matching P6WBSMatrix L0..L6 -> Gantt L1..L7)
    objs["wbsLevelStyles"] = [
        {
            "properties": {
                "level1Background": solid_color(C["petrol_teal"]),  # #1F4E5F Deep Slate Teal
                "level1Text": solid_color(C["white"]),              # #FFFFFF
                "level2Background": solid_color(C["crimson"]),      # #D12330 ACCIONA Crimson
                "level2Text": solid_color(C["white"]),              # #FFFFFF
                "level3Background": solid_color(C["slate"]),        # #334155 Slate Charcoal
                "level3Text": solid_color(C["white"]),              # #FFFFFF
                "level4Background": solid_color(C["sand"]),         # #E0A96D Warm Amber-Sand
                "level4Text": solid_color(C["dark_text"]),          # #252423
                "level5Background": solid_color(C["soft_tint"]),    # #FCE8EA Soft Crimson Blush
                "level5Text": solid_color(C["dark_text"]),          # #252423
                "level6Background": solid_color(C["teal_tint"]),    # #E6F0F3 Soft Teal Tint
                "level6Text": solid_color(C["dark_text"]),          # #252423
                "level7Background": solid_color(C["neutral"]),      # #EDF0F4 Cool Slate Mist
                "level7Text": solid_color(C["dark_text"]),          # #252423
            }
        }
    ]

    # Reset stale M80 Ring Road wbsExpandedState -> '{}'
    if "persistedState" in objs and objs["persistedState"]:
        ps = objs["persistedState"][0].setdefault("properties", {})
        raw_state = get_lit_str(ps.get("wbsExpandedState"))
        if raw_state and ("M80 Ring Road" in raw_state or raw_state != "{}"):
            ps["wbsExpandedState"] = lit_str("{}")
            stats["m80_wbsExpandedState_reset"] += 1


def restyle_deneb(vj: dict[str, Any]) -> None:
    vis = vj["visual"]
    objs = vis.setdefault("objects", {})

    apply_dcs_card_container(
        vis,
        show_bg=True,
        bg_color=C["card_bg"],
        show_border=True,
        border_color=C["border"],
        border_radius=12,
        border_width=1,
        show_shadow=True,
        visual_header_show=None,
        title_mode="preserve",
        title_color=None,  # Inherit theme title_ink
        title_size=12.5,
        title_align="left",
        title_uppercase=True,
        padding=(8, 6, 10, 10),
    )

    if "vega" in objs and objs["vega"]:
        vp = objs["vega"][0].get("properties", {})
        raw_spec = get_lit_str(vp.get("jsonSpec"))
        if raw_spec:
            spec = json.loads(raw_spec)
            hex_map = {
                "#404040": C["petrol_teal"],
                "#C00000": C["crimson"],
                "#595959": C["muted_slate"],
                "#7F7F7F": C["slate_light"],
            }

            def _swap_hex(node: Any) -> Any:
                if isinstance(node, str):
                    return hex_map.get(node.upper(), node)
                if isinstance(node, dict):
                    return {k: _swap_hex(v) for k, v in node.items()}
                if isinstance(node, list):
                    return [_swap_hex(x) for x in node]
                return node

            updated_spec = _swap_hex(spec)
            vp["jsonSpec"] = lit_str(json.dumps(updated_spec, ensure_ascii=False))


# ---------------------------------------------------------------------------
# 6. Bookmark Navigators, Action Buttons, Textboxes, Body Shapes
# ---------------------------------------------------------------------------
def restyle_bookmark_navigator(vj: dict[str, Any]) -> None:
    """Restyle body bookmarkNavigator to horizontal (2D) inheriting active fill + contrasting ink from 3-theme visualStyles."""
    vid = vj["name"]
    vis = vj["visual"]
    objs = vis.setdefault("objects", {})
    spec = BOOKMARK_NAV_SPECS.get(vid, {"cell_padding": 4, "font_size": 10})

    set_transparent_chrome(vis, visual_header_show=False)
    vis["visualContainerObjects"]["title"] = [{"properties": {"show": lit_bool(False)}}]

    # Preserve objects.bookmarks verbatim; enforce horizontal orientation=2D (0D is 5-col Grid, 1D is Vertical!)
    objs["layout"] = [
        {
            "properties": {
                "orientation": lit_num(2),
                "cellPadding": lit_int(int(spec["cell_padding"])),
            }
        }
    ]

    objs["shape"] = [
        {
            "properties": {
                "tileShape": lit_str("rectangleRoundedByPixel"),
                "rectangleRoundedCurve": lit_int(8),
            },
            "selector": {"id": "default"},
        }
    ]
    # Intentionally OMIT fill, outline, and text.fontColor so theme.visualStyles.bookmarkNavigator
    # atomically swaps default/hover/press/selected fill, border, AND contrasting text (#FFF vs #111827)!
    objs.pop("fill", None)
    objs.pop("outline", None)
    objs["text"] = [
        {
            "properties": {
                "fontSize": lit_num(spec["font_size"]),
                "fontFamily": lit_str(FONT_SEGOE_SEMIBOLD),
            },
            "selector": {"id": "default"},
        }
    ]


def restyle_action_button(vj: dict[str, Any]) -> None:
    vid = vj["name"]
    vis = vj["visual"]
    objs = vis.setdefault("objects", {})
    set_transparent_chrome(vis, visual_header_show=False)

    if vid == "e71eb4152395599d98d2":  # Sched. Metrics: Metric guide -> ThemeDataColor(2) outlined pill
        objs["shape"] = [
            {
                "properties": {
                    "tileShape": lit_str("rectangleRoundedByPixel"),
                    "rectangleRoundedCurve": lit_int(8),
                },
                "selector": {"id": "default"},
            }
        ]
        objs["fill"] = [
            {"properties": {"show": lit_bool(True)}},
            {"properties": {"fillColor": solid_color(C["white"]), "transparency": lit_num(0)}, "selector": {"id": "default"}},
            {"properties": {"fillColor": solid_color(C["neutral"]), "transparency": lit_num(0)}, "selector": {"id": "hover"}},
        ]
        objs["outline"] = [
            {"properties": {"show": lit_bool(True)}},
            {"properties": {"lineColor": theme_color(2, 0), "weight": lit_num(1.5)}, "selector": {"id": "default"}},
            {"properties": {"lineColor": theme_color(2, 0), "weight": lit_num(1.5)}, "selector": {"id": "hover"}},
        ]
        objs["text"] = [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "text": lit_str("Metric guide"),
                    "fontColor": solid_color(C["dark_text"]),
                    "fontFamily": lit_str(FONT_SEGOE_SEMIBOLD),
                    "fontSize": lit_num(10.5),
                    "bold": lit_bool(True),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {"text": lit_str("Metric guide"), "fontColor": solid_color(C["dark_nav"])},
                "selector": {"id": "hover"},
            },
        ]
    elif vid == "6857152451b45c128976":  # Sched. Metrics modal: Close guide -> dark slate executive pill (all 3 themes)
        objs["shape"] = [
            {
                "properties": {
                    "tileShape": lit_str("rectangleRoundedByPixel"),
                    "rectangleRoundedCurve": lit_int(8),
                },
                "selector": {"id": "default"},
            }
        ]
        objs["fill"] = [
            {"properties": {"show": lit_bool(True)}},
            {"properties": {"fillColor": solid_color(C["slate_800"]), "transparency": lit_num(0)}, "selector": {"id": "default"}},
            {"properties": {"fillColor": solid_color(C["slate"]), "transparency": lit_num(0)}, "selector": {"id": "hover"}},
        ]
        objs["outline"] = [
            {"properties": {"show": lit_bool(True)}},
            {"properties": {"lineColor": solid_color(C["slate_800"]), "weight": lit_num(1)}, "selector": {"id": "default"}},
            {"properties": {"lineColor": solid_color(C["slate"]), "weight": lit_num(1)}, "selector": {"id": "hover"}},
        ]
        objs["text"] = [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "text": lit_str("Close guide"),
                    "fontColor": solid_color(C["white"]),
                    "fontFamily": lit_str(FONT_SEGOE_SEMIBOLD),
                    "fontSize": lit_num(12),
                    "bold": lit_bool(True),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {"text": lit_str("Close guide"), "fontColor": solid_color(C["white"])},
                "selector": {"id": "hover"},
            },
        ]
    elif vid == "2d84bec282bacc9e7c9c":  # Resources: Reset scenario -> ThemeDataColor(2) hover outline pill
        objs["shape"] = [
            {
                "properties": {
                    "tileShape": lit_str("rectangleRoundedByPixel"),
                    "rectangleRoundedCurve": lit_int(8),
                },
                "selector": {"id": "default"},
            }
        ]
        objs["fill"] = [
            {"properties": {"show": lit_bool(True)}},
            {"properties": {"fillColor": solid_color(C["card_bg"]), "transparency": lit_num(0)}, "selector": {"id": "default"}},
            {"properties": {"fillColor": solid_color(C["neutral"]), "transparency": lit_num(0)}, "selector": {"id": "hover"}},
        ]
        objs["outline"] = [
            {"properties": {"show": lit_bool(True)}},
            {"properties": {"lineColor": solid_color(C["border_nav"]), "weight": lit_num(1)}, "selector": {"id": "default"}},
            {"properties": {"lineColor": theme_color(2, 0), "weight": lit_num(1.5)}, "selector": {"id": "hover"}},
        ]
        objs["text"] = [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "text": lit_str("Reset scenario"),
                    "fontColor": solid_color(C["slate"]),
                    "fontFamily": lit_str(FONT_SEGOE_SEMIBOLD),
                    "fontSize": lit_num(10.5),
                    "bold": lit_bool(True),
                },
                "selector": {"id": "default"},
            },
            {
                "properties": {"text": lit_str("Reset scenario"), "fontColor": solid_color(C["dark_nav"])},
                "selector": {"id": "hover"},
            },
        ]


def restyle_textbox(vj: dict[str, Any]) -> None:
    vid = vj["name"]
    vis = vj["visual"]
    objs = vis.setdefault("objects", {})

    def _remap_textruns(hex_map: dict[str, str]) -> None:
        paras = objs.get("general", [{}])[0].get("properties", {}).get("paragraphs", [])
        for p in paras:
            for run in p.get("textRuns", []):
                ts = run.get("textStyle")
                if isinstance(ts, dict) and isinstance(ts.get("color"), str):
                    up = ts["color"].upper()
                    if up in hex_map:
                        ts["color"] = hex_map[up]

    def _recolor_legend_swatches(label_to_hex: list[tuple[str, str]]) -> None:
        """Idempotently align swatch glyph colors with Wave 1B DAX cell hexes and set 13pt swatches / 9pt labels."""
        paras = objs.get("general", [{}])[0].get("properties", {}).get("paragraphs", [])
        for p in paras:
            runs = p.get("textRuns", [])
            for idx, run in enumerate(runs):
                val = run.get("value", "")
                ts = run.get("textStyle")
                if not isinstance(ts, dict):
                    continue
                if val in ("\u25a0", "\u25a1") and idx + 1 < len(runs):
                    ts["fontSize"] = "13pt"
                    next_val = runs[idx + 1].get("value", "")
                    for token, hex_col in label_to_hex:
                        if token in next_val:
                            ts["color"] = hex_col
                            break
                else:
                    ts["fontSize"] = "9pt"
                    if val == "0":
                        ts["color"] = C["crimson_dark"]

    if vid == "ca25matxleg000000025":
        # Exact parity with Wave 1B CA Monthly Working Days Colour (#EDF0F4, #D12330, #FCE8EA, #FEF3C7)
        apply_dcs_card_container(
            vis,
            show_bg=True,
            bg_color=C["row_subtle"],
            show_border=True,
            border_color=C["border_nav"],
            border_radius=6,
            border_width=1,
            show_shadow=False,
            visual_header_show=False,
            title_mode="force_hide",
            padding=(4, 4, 10, 10),
        )
        _remap_textruns({"#252525": C["dark_text"], "#687078": C["muted_slate"]})
        _recolor_legend_swatches([
            ("Critical", C["soft_tint"]),      # #FCE8EA (exact DAX match)
            ("Near-critical", C["amber_tint"]), # #FEF3C7 (exact DAX match)
            ("Non-critical", C["muted_slate"]), # #64748B
            ("No activities", C["neutral"]),    # #EDF0F4 (exact DAX match)
            ("Work paused", C["crimson"]),      # #D12330 (exact DAX match)
        ])
        return

    if vid == "cwbs25matxleg0000025":
        # Exact parity with Wave 1B CWBS Matrix Cell Colour (#EDF0F4, #FCE8EA, #FEF3C7, #E6F0F3)
        apply_dcs_card_container(
            vis,
            show_bg=True,
            bg_color=C["row_subtle"],
            show_border=True,
            border_color=C["border_nav"],
            border_radius=6,
            border_width=1,
            show_shadow=False,
            visual_header_show=False,
            title_mode="force_hide",
            padding=(4, 4, 10, 10),
        )
        _remap_textruns({"#252525": C["dark_text"]})
        _recolor_legend_swatches([
            ("Critical driving", C["soft_tint"]),        # #FCE8EA (exact DAX match)
            ("Driving / near-critical", C["amber_tint"]), # #FEF3C7 (exact DAX match)
            ("Buffered cross-WBS", C["teal_tint"]),       # #E6F0F3 (exact DAX match)
            ("Internal", C["neutral"]),                   # #EDF0F4 (exact DAX match)
        ])
        return

    if vid == "407f5328598cd59e9ccb":  # Gantt Chart description textbox: fix '(in violet)' -> '(in slate grey)'
        set_transparent_chrome(vis, visual_header_show=False)
        _remap_textruns({"#252525": C["muted"]})
        paras = objs.get("general", [{}])[0].get("properties", {}).get("paragraphs", [])
        for p in paras:
            for run in p.get("textRuns", []):
                if isinstance(run.get("value"), str) and "(in violet)" in run["value"]:
                    run["value"] = run["value"].replace("(in violet)", "(in slate grey)")
        return

    if vid == "d6730e81cc2759769303":  # Sched. Metrics modal heading: eliminate #BE281D -> crisp #252423
        set_transparent_chrome(vis, visual_header_show=False)
        _remap_textruns({"#BE281D": C["dark_text"], "#252525": C["dark_text"]})
        return

    if vid in ("c8cc0477639e5511b87f", "1493a602e8915d90b8c0"):
        set_transparent_chrome(vis, visual_header_show=False)
        _remap_textruns({"#252525": C["dark_text"]})
        return

    if vid == "4de2ffc08e51a2b74f2f":  # Resources helper card
        apply_dcs_card_container(
            vis,
            show_bg=True,
            bg_color=C["row_subtle"],
            show_border=True,
            border_color=C["border_light"],
            border_radius=8,
            border_width=1,
            show_shadow=False,
            visual_header_show=False,
            title_mode="force_hide",
            padding=(6, 6, 8, 8),
        )
        _remap_textruns({"#252525": C["muted"]})
        return

    set_transparent_chrome(vis, visual_header_show=False)
    _remap_textruns({"#252525": C["muted"]})


def restyle_body_shape(vj: dict[str, Any], page_id: str) -> None:
    vid = vj["name"]
    vis = vj["visual"]
    objs = vis.setdefault("objects", {})

    # ---- Sched. Metrics 11 composite box shapes ----
    if vid in SM_COMPOSITE_BOX_IDS:
        is_score_box = vid == "6f630afca7b80ce0a026"
        if is_score_box:
            # Health Score box wraps nested card 81ad6771 -> ThemeDataColor(2) border!
            set_transparent_chrome(vis, visual_header_show=False)
            vis["visualContainerObjects"]["dropShadow"] = dcs_drop_shadow(True)
            vis["visualContainerObjects"]["title"] = [{"properties": {"show": lit_bool(False)}}]
            objs["shape"] = [
                {
                    "properties": {
                        "tileShape": lit_str("rectangleRoundedByPixel"),
                        "rectangleRoundedCurve": lit_int(12),
                    }
                }
            ]
            objs["fill"] = [
                {"properties": {"show": lit_bool(True)}},
                {"properties": {"fillColor": solid_color(C["card_bg"]), "transparency": lit_num(0)}, "selector": {"id": "default"}},
            ]
            objs["outline"] = [
                {"properties": {"show": lit_bool(True)}},
                {"properties": {"lineColor": theme_color(2, 0), "weight": lit_num(1.5)}, "selector": {"id": "default"}},
            ]
            objs["text"] = [{"properties": {"show": lit_bool(False)}}]
            return

        # Extract metric title text (idempotent: reads from objects.text on pass 1 or vco.title on pass 2)
        title_str: str | None = None
        for te in objs.get("text", []):
            raw_t = get_lit_str(te.get("properties", {}).get("text"))
            if raw_t:
                title_str = raw_t.upper()
                break
        if title_str is None:
            vco_t = vis.get("visualContainerObjects", {}).get("title", [{}])[0].get("properties", {})
            raw_t = get_lit_str(vco_t.get("text"))
            if raw_t:
                title_str = raw_t.upper()

        # Render rounded white card via vco (so vco.title sits INSIDE the border and inherits theme title_ink!)
        apply_dcs_card_container(
            vis,
            show_bg=True,
            bg_color=C["card_bg"],
            show_border=True,
            border_color=C["border"],
            border_radius=12,
            border_width=1,
            show_shadow=True,
            visual_header_show=False,
            title_mode="force_show" if title_str else "force_hide",
            title_text_override=title_str,
            title_color=None,  # Inherit theme title_ink (#D12330 / #0F172A / #B45309)!
            title_size=9.5 if vid == "4ffd94cf285c31985cba" else 10.5,
            title_align="center",
            title_uppercase=True,
            padding=(4, 4, 6, 6),
        )
        objs["shape"] = [{"properties": {"tileShape": lit_str("rectangle")}}]
        objs["fill"] = [{"properties": {"show": lit_bool(False)}}]
        objs["outline"] = [{"properties": {"show": lit_bool(False)}}]
        objs["text"] = [{"properties": {"show": lit_bool(False)}}]
        return

    # ---- Sched. Metrics hidden modal backdrop ----
    if vid == "5fbf6bb45a3959aca15a":
        set_transparent_chrome(vis, visual_header_show=False)
        objs["fill"] = [
            {"properties": {"show": lit_bool(True)}},
            {"properties": {"fillColor": solid_color(C["canvas_bg"]), "transparency": lit_num(0)}, "selector": {"id": "default"}},
        ]
        objs["outline"] = [
            {"properties": {"show": lit_bool(True)}},
            {"properties": {"lineColor": solid_color(C["border"]), "weight": lit_num(1)}, "selector": {"id": "default"}},
        ]
        return

    # ---- Activity Completion Progress 2 wrapper shapes -> white 12px cards (theme-inheriting title!) ----
    if vid in ACP_WRAPPER_SHAPE_IDS:
        apply_dcs_card_container(
            vis,
            show_bg=True,
            bg_color=C["card_bg"],
            show_border=True,
            border_color=C["border"],
            border_radius=12,
            border_width=1,
            show_shadow=True,
            visual_header_show=False,
            title_mode="preserve",
            title_color=None,  # Inherit theme title_ink
            title_size=13.0,
            title_align="left",
            title_uppercase=True,
            padding=(10, 8, 12, 12),
        )
        objs["fill"] = [{"properties": {"show": lit_bool(False)}}]
        objs["outline"] = [{"properties": {"show": lit_bool(False)}}]
        return

    # ---- "Excluding Milestones" subtle muted pills (#F8FAFC / #CBD5E1 / #475569) ----
    if vid in EXCLUDING_MILESTONES_IDS:
        set_transparent_chrome(vis, visual_header_show=False)
        vis["visualContainerObjects"].pop("padding", None)
        vis["visualContainerObjects"].pop("divider", None)
        objs["shape"] = [
            {
                "properties": {
                    "tileShape": lit_str("rectangleRoundedByPixel"),
                    "rectangleRoundedCurve": lit_int(6),
                }
            }
        ]
        objs["fill"] = [
            {"properties": {"show": lit_bool(True)}},
            {"properties": {"fillColor": solid_color(C["row_subtle"]), "transparency": lit_num(0)}, "selector": {"id": "default"}},
        ]
        objs["outline"] = [
            {"properties": {"show": lit_bool(True)}},
            {"properties": {"lineColor": solid_color(C["border_nav"]), "weight": lit_num(1)}, "selector": {"id": "default"}},
        ]
        objs["text"] = [
            {"properties": {"show": lit_bool(True)}},
            {
                "properties": {
                    "text": lit_str("Excluding Milestones"),
                    "fontFamily": lit_str(FONT_SEGOE_SEMIBOLD),
                    "fontSize": lit_num(9.5),
                    "fontColor": solid_color(C["slate_mid"]),
                    "bold": lit_bool(False),
                    "underline": lit_bool(False),
                    "italic": lit_bool(False),
                    "horizontalAlignment": lit_str("center"),
                    "verticalAlignment": lit_str("middle"),
                },
                "selector": {"id": "default"},
            },
        ]
        return

    # ---- Summary "Monthly Variance" badge shape (ddc73169..) -> ThemeDataColor(2) accent border ----
    if vid == "ddc7316973d6dacc70c1":
        set_transparent_chrome(vis, visual_header_show=False)
        vis["visualContainerObjects"].pop("padding", None)
        objs["shape"] = [
            {
                "properties": {
                    "tileShape": lit_str("rectangleRoundedByPixel"),
                    "rectangleRoundedCurve": lit_int(6),
                }
            }
        ]
        objs["fill"] = [
            {"properties": {"show": lit_bool(True)}},
            {"properties": {"fillColor": solid_color(C["row_subtle"]), "transparency": lit_num(0)}, "selector": {"id": "default"}},
        ]
        objs["outline"] = [
            {"properties": {"show": lit_bool(True)}},
            {"properties": {"lineColor": theme_color(2, 0), "weight": lit_num(1.5)}, "selector": {"id": "default"}},
        ]
        for te in objs.get("text", []):
            tp = te.get("properties", {})
            if "text" in tp or "fontColor" in tp:
                tp["fontColor"] = solid_color(C["dark_text"])
                tp["fontFamily"] = lit_str(FONT_SEGOE_SEMIBOLD)
                tp["fontSize"] = lit_num(10.0)
                tp["bold"] = lit_bool(True)
                tp["horizontalAlignment"] = lit_str("center")
                tp["verticalAlignment"] = lit_str("middle")
        return

    # ---- Schedule Adherence description shape (dfc9ced1..) ----
    if vid == "dfc9ced18c83a83df2ac":
        set_transparent_chrome(vis, visual_header_show=False)
        for te in objs.get("text", []):
            tp = te.get("properties", {})
            if "text" in tp or "fontColor" in tp:
                tp["fontColor"] = solid_color(C["muted"])
                tp["fontFamily"] = lit_str(FONT_SEGOE)
                tp["fontSize"] = lit_num(9.5)
                tp["bold"] = lit_bool(False)
                tp["horizontalAlignment"] = lit_str("left")
                tp["verticalAlignment"] = lit_str("middle")
        return

    # ---- Schedule Adherence KPI subtitle shapes: Period label & (Planned + Not Planned) ----
    if vid in ("476b5f235aa7753aa708", "995d324eaea185250982"):
        set_transparent_chrome(vis, visual_header_show=False)
        is_period = vid == "476b5f235aa7753aa708"
        for te in objs.get("text", []):
            tp = te.get("properties", {})
            if "text" in tp or "fontColor" in tp:
                tp["fontColor"] = solid_color(C["muted"])
                tp["fontFamily"] = lit_str(FONT_SEGOE_SEMIBOLD if is_period else FONT_SEGOE)
                tp["fontSize"] = lit_num(9.5)
                tp["bold"] = lit_bool(is_period)
                tp["horizontalAlignment"] = lit_str("left" if is_period else "center")
                tp["verticalAlignment"] = lit_str("middle")
        return

    # ---- Programme hidden Relationships container header (b6fae443..) -> theme-inheriting vco.title! ----
    if vid == "b6fae443439cccaa3f27":
        apply_dcs_card_container(
            vis,
            show_bg=False,
            show_border=False,
            show_shadow=False,
            visual_header_show=False,
            title_mode="force_show",
            title_text_override="RELATIONSHIP DETAILS",
            title_color=None,  # Inherit theme title_ink
            title_size=13.0,
            title_align="left",
            title_uppercase=True,
            padding=(4, 0, 4, 4),
        )
        objs["fill"] = [{"properties": {"show": lit_bool(False)}}]
        objs["outline"] = [{"properties": {"show": lit_bool(False)}}]
        objs["text"] = [{"properties": {"show": lit_bool(False)}}]
        return

    # ---- All other body label/subtitle shapes (Programme filter group headers, ACP/SM notes) ----
    set_transparent_chrome(vis, visual_header_show=False)
    for te in objs.get("text", []):
        tp = te.get("properties", {})
        if "fontColor" in tp:
            tp["fontColor"] = solid_color(C["dark_text"])
    if "fill" in objs:
        for fe in objs["fill"]:
            fp = fe.get("properties", {})
            if "fillColor" in fp:
                fp["fillColor"] = solid_color(C["dark_text"])


# ---------------------------------------------------------------------------
# 7. Bookmark Hygiene (Strictly Wave 2B Scope: 6 Bookmarks)
# ---------------------------------------------------------------------------
def prune_bookmark_visual_ids(bm_obj: dict[str, Any], page_id: str, remove_ids: set[str]) -> tuple[dict[str, Any], int]:
    """Remove deleted visual IDs from targetVisualNames and explorationState.sections[page_id]."""
    updated = copy.deepcopy(bm_obj)
    removed = 0
    opts = updated.get("options", {})
    tvn = opts.get("targetVisualNames")
    if isinstance(tvn, list):
        new_tvn = [v for v in tvn if v not in remove_ids]
        removed += len(tvn) - len(new_tvn)
        opts["targetVisualNames"] = new_tvn
    sec = updated.get("explorationState", {}).get("sections", {}).get(page_id, {})
    vcs = sec.get("visualContainers")
    if isinstance(vcs, dict):
        for rid in list(remove_ids):
            if rid in vcs:
                del vcs[rid]
                removed += 1
    return updated, removed


def sync_calendar_period_bookmark(bm_obj: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """Ensure Calendar view bookmarks reflect ca27periodslc0000027 visualType = advancedSlicerVisual."""
    updated = copy.deepcopy(bm_obj)
    changes = 0
    vc = (
        updated.get("explorationState", {})
        .get("sections", {})
        .get(PAGE_CALENDAR, {})
        .get("visualContainers", {})
        .get("ca27periodslc0000027", {})
    )
    sv = vc.get("singleVisual")
    if isinstance(sv, dict) and sv.get("visualType") == "slicer":
        sv["visualType"] = "advancedSlicerVisual"
        changes += 1
    return updated, changes


# ---------------------------------------------------------------------------
# Dispatcher & Guardrails
# ---------------------------------------------------------------------------
CHART_TYPES: set[str] = {
    "lineChart",
    "lineStackedColumnComboChart",
    "stackedAreaChart",
    "barChart",
    "hundredPercentStackedAreaChart",
    "waterfallChart",
    "clusteredColumnChart",
    "scatterChart",
    "columnChart",
    "clusteredBarChart",
    "areaChart",
}


def should_skip_visual(vj: dict[str, Any], page_id: str, is_drillthrough: bool) -> bool:
    if page_id == PAGE_HOME:
        return True
    if "visualGroup" in vj:
        return True
    vid = vj["name"]
    if vid in CHROME_SKIP_IDS:
        return True
    if vid in VISUALS_TO_DELETE.get(page_id, set()):
        return True
    vis = vj.get("visual", {})
    vt = vis.get("visualType")
    if is_drillthrough:
        # On hidden drill-through pages, Wave 2B ONLY styles P6WBSMatrix internals (preserving chrome & hidden slicers!)
        return vt != "P6WBSMatrix8BDB3B26BB4B497EA3E044ADBDE081D0"
    if vt in ("pageNavigator", "image"):
        return True
    return False


def transform_visual(vj: dict[str, Any], page_id: str, is_drillthrough: bool, stats: Counter) -> dict[str, Any]:
    out = copy.deepcopy(vj)
    vid = out["name"]
    vis = out["visual"]
    vt = vis["visualType"]

    if vt == "cardVisual":
        restyle_card_visual(out, page_id)
    elif vt == "card":
        restyle_classic_card(out, page_id)
    elif vt == "gauge":
        restyle_gauge(out)
    elif vt == "slicer":
        restyle_slicer(out, stats)
    elif vt == "advancedSlicerVisual":
        restyle_advanced_slicer(out)
    elif vt == "textSlicer":
        restyle_text_slicer(out)
    elif vt in ("tableEx", "pivotTable"):
        restyle_table_or_matrix(out, page_id)
    elif vt in CHART_TYPES:
        restyle_chart(out, page_id)
    elif vt == "P6WBSMatrix8BDB3B26BB4B497EA3E044ADBDE081D0":
        restyle_p6_wbs_matrix(out, is_drillthrough)
    elif vt == "LongestPathVisual":
        restyle_longest_path(out, stats)
    elif vt == "deneb7E15AEF80B9E4D4F8E12924291ECE89A":
        restyle_deneb(out)
    elif vt == "bookmarkNavigator":
        restyle_bookmark_navigator(out)
    elif vt == "actionButton":
        restyle_action_button(out)
    elif vt == "textbox":
        restyle_textbox(out)
    elif vt == "shape":
        restyle_body_shape(out, page_id)
    else:
        raise RuntimeError(f"Unhandled visualType {vt!r} on page {page_id} visual {vid}")

    # Apply explicit idempotent position/size polish overrides
    if vid in POSITION_OVERRIDES:
        pos = out.setdefault("position", {})
        for k, v in POSITION_OVERRIDES[vid].items():
            pos[k] = v

    # Convert leftover ColorId 0/1 to explicit neutral DCS hex while preserving intentional ColorId=2!
    if "objects" in vis:
        vis["objects"] = replace_tdc_01_with_hex(vis["objects"])
    if "visualContainerObjects" in vis:
        vis["visualContainerObjects"] = replace_tdc_01_with_hex(vis["visualContainerObjects"])

    # Hard assertions: ZERO ColorId >= 3, ZERO legacy hexes, ZERO '[object Object]' corruption!
    leftover_cid3 = find_tdc_ge3(vis)
    if leftover_cid3:
        raise AssertionError(
            f"[{page_id}:{vid} ({vt})] leftover ThemeDataColor ColorId>=3 after restyle: {leftover_cid3}"
        )
    if count_object_object(vis) > 0:
        raise AssertionError(f"[{page_id}:{vid} ({vt})] leftover '[object Object]' corruption!")
    raw_vis = json.dumps(vis, ensure_ascii=False)
    bad_hexes = sorted({h.upper() for h in re.findall(r"#[0-9A-Fa-f]{6}\b", raw_vis)} & LEGACY_FORBIDDEN_HEXES)
    if bad_hexes:
        raise AssertionError(f"[{page_id}:{vid} ({vt})] leftover legacy hexes: {bad_hexes}")

    return out


def check_pbi_desktop_running() -> bool:
    if sys.platform != "win32":
        return False
    res = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq PBIDesktop.exe"],
        capture_output=True,
        text=True,
        check=False,
    )
    return "PBIDesktop.exe" in res.stdout


def serialize_json(payload: dict[str, Any]) -> bytes:
    """UTF-8 without BOM, 2-space indent, LF line endings, trailing newline (matches apply_pr_chrome.py)."""
    return (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Restyle Programme-Review body visuals & bookmarks for 3-theme ACCIONA DCS.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Compute & verify all changes without writing files.")
    mode.add_argument("--check", action="store_true", help="Verify zero drift (exit 1 if any file would change).")
    parser.add_argument("--allow-desktop-open", action="store_true", help="Allow writes while PBIDesktop.exe is running.")
    args = parser.parse_args()

    if not args.dry_run and not args.check and not args.allow_desktop_open and check_pbi_desktop_running():
        print("[ERROR] PBIDesktop.exe is currently running. Close Power BI Desktop or pass --allow-desktop-open.", file=sys.stderr)
        raise SystemExit(2)

    pages_meta = json.loads((PAGES_DIR / "pages.json").read_text(encoding="utf-8-sig"))
    stats: Counter = Counter()
    vtype_counts: Counter = Counter()
    drift_files: list[str] = []

    for pid in pages_meta["pageOrder"]:
        if pid == PAGE_HOME:
            stats["pages_skipped_home"] += 1
            continue

        pdir = PAGES_DIR / pid
        pj = json.loads((pdir / "page.json").read_text(encoding="utf-8-sig"))
        dname = pj.get("displayName", pid)
        is_dt = pj.get("type") == "Drillthrough" or pj.get("visibility") == "HiddenInViewMode"

        # Delete stray retired visuals cleanly & idempotently
        page_del = 0
        for del_vid in sorted(VISUALS_TO_DELETE.get(pid, set())):
            del_dir = pdir / "visuals" / del_vid
            if del_dir.exists():
                stats["visuals_deleted"] += 1
                page_del += 1
                drift_files.append(f"DELETE:pages/{pid}/visuals/{del_vid}")
                if not args.dry_run and not args.check:
                    shutil.rmtree(del_dir)

        vfiles = sorted((pdir / "visuals").glob("*/visual.json"))
        loaded = [(vf, json.loads(vf.read_text(encoding="utf-8-sig"))) for vf in vfiles]

        page_mod = 0
        for vf, vj in loaded:
            if should_skip_visual(vj, pid, is_dt):
                stats["visuals_skipped_chrome_or_group"] += 1
                continue

            transformed = transform_visual(vj, pid, is_dt, stats)

            # Idempotency self-check
            second_pass = transform_visual(transformed, pid, is_dt, Counter())
            if json.dumps(transformed, sort_keys=True) != json.dumps(second_pass, sort_keys=True):
                raise AssertionError(f"Non-idempotent transform on {dname}:{vj['name']}")

            new_bytes = serialize_json(transformed)
            changed = vf.read_bytes() != new_bytes
            stats["visuals_processed"] += 1
            vtype_counts[transformed["visual"]["visualType"]] += 1

            if changed:
                stats["visuals_modified"] += 1
                page_mod += 1
                drift_files.append(vf.relative_to(DEF_DIR).as_posix())
                if not args.dry_run and not args.check:
                    vf.write_bytes(new_bytes)

        stats["pages_processed"] += 1
        del_note = f" | deleted={page_del}" if page_del else ""
        print(f"  {dname:26s} ({pid}): modified={page_mod:2d}{del_note}")

    # Sync Calendar view bookmarks for ca27periodslc0000027 (slicer -> advancedSlicerVisual)
    cal_bm_mod = 0
    for bmid in CALENDAR_VIEW_BOOKMARK_IDS:
        bm_path = BOOKMARKS_DIR / f"{bmid}.bookmark.json"
        if bm_path.exists():
            bm_obj = json.loads(bm_path.read_text(encoding="utf-8-sig"))
            bm_new, changes = sync_calendar_period_bookmark(bm_obj)
            new_bytes = serialize_json(bm_new)
            if changes and bm_path.read_bytes() != new_bytes:
                cal_bm_mod += 1
                drift_files.append(bm_path.relative_to(DEF_DIR).as_posix())
                if not args.dry_run and not args.check:
                    bm_path.write_bytes(new_bytes)

    # Prune deleted Sched. Metrics stray arrow from all 4 Sched. Metrics bookmarks
    sm_deleted = VISUALS_TO_DELETE.get(PAGE_SCHED_METRICS, set())
    bm_pruned_refs = 0
    bm_pruned_files = 0
    for bmid in PRUNE_BOOKMARK_IDS:
        bm_path = BOOKMARKS_DIR / f"{bmid}.bookmark.json"
        if bm_path.exists():
            bm_obj = json.loads(bm_path.read_text(encoding="utf-8-sig"))
            bm_new, removed = prune_bookmark_visual_ids(bm_obj, PAGE_SCHED_METRICS, sm_deleted)
            new_bytes = serialize_json(bm_new)
            if removed and bm_path.read_bytes() != new_bytes:
                bm_pruned_refs += removed
                bm_pruned_files += 1
                drift_files.append(bm_path.relative_to(DEF_DIR).as_posix())
                if not args.dry_run and not args.check:
                    bm_path.write_bytes(new_bytes)

    print(
        f"\nSUMMARY ({'CHECK' if args.check else 'DRY-RUN' if args.dry_run else 'APPLIED'}): "
        f"pages_processed={stats['pages_processed']}, home_skipped={stats['pages_skipped_home']}, "
        f"visuals_processed={stats['visuals_processed']}, visuals_modified={stats['visuals_modified']}, "
        f"visuals_deleted={stats['visuals_deleted']}, skipped_chrome_or_group={stats['visuals_skipped_chrome_or_group']}, "
        f"corrupted_slicers_repaired={stats['corrupted_slicer_fontColor_repaired']}, "
        f"m80_state_reset={stats['m80_wbsExpandedState_reset']}, "
        f"cal_bm_synced={cal_bm_mod}, sm_bm_pruned={bm_pruned_files} ({bm_pruned_refs} refs)"
    )
    print("Visual types restyled:", dict(sorted(vtype_counts.items())))

    if args.check and drift_files:
        print(f"[FAIL] {len(drift_files)} drifted files: {drift_files[:15]}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
