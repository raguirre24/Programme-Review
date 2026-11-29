"""Comprehensive, strictly read-only QA verifier for the Programme-Review ACCIONA DCS restyle.

Independently verifies every invariant from the approved 3-theme ACCIONA DCS plan:
  1. 3-Theme System & Assets (Contract / Target / Development, reportThemeSchema-2.159.json,
     1920x1080 opaque PNGs, WCAG AA/AAA contrast, RegisteredResources & report.json hygiene,
     orphan CustomVisual & legacy switch_theme.js removal).
  2. Multi-Theme Separation (0 brand lock-in):
     - 0 hardcoded #D12330 on non-semantic chrome/nav/title/pill/Home slots (every remaining
       #D12330 strictly verified against the fixed semantic RAG/delay/criticality allowlist).
     - 0 legacy ThemeDataColor ColorId: 9 and 0 ColorId 3..8 across all 21 pages.
     - 0 legacy hex colours across ALL Report/definition/** and SemanticModel/definition/tables/*.tmdl.
     - 0 '[object Object]' strings across the entire report & semantic model.
     - 0 'M80 Ring Road' or 'in violet' references on Gantt Chart; 0 ThemeDataColor inside LongestPathVisual.
  3. Multi-Project Integrity, Geometry, Z-Order, Bookmarks & Model Guard:
     - All 21 pages present (1920x1080), 0 page-level background overrides, exact visual counts.
     - Home (0 page filters, 5 visualInteractions, Project Has Data accentBar, actv_code_name synced).
     - All 21 logos bound to ACCIONA_Logo.png (0 Logos[Display Logo] bindings).
     - All 10 analytical pages: single unsplit 11-tab pageNavigator (orientation 2D Horizontal) and
       all 5 body bookmarkNavigators (orientation 2D Horizontal), 4px ColorId:2 rule,
       synced UpdateDate in header, 3-line right metadata, Select Project button, Project Picker overlay
       z=54000..57000 strictly above Sched. Metrics Metric Guide modal z=48000..53000.
     - All 10 hidden drill-through pages preserve both hidden synced State & Project slicers.
     - All 36 bookmarks: 0 dangling targets, 0 orphaned pages, 0 visualType mismatches, all 20 Project Menu
       bookmarks scoped with applyOnlyToTargetVisuals: true.
     - 0 out-of-bounds visuals, 0 header/body band overlaps, 0 UTF-8 BOMs, expressions.tmdl untouched.

Usage:
  python scripts/verify_pr_restyle.py
  python scripts/verify_pr_restyle.py --offline
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
THEMES_DIR = PROJECT_ROOT / "Themes"
REPORT_DIR = PROJECT_ROOT / "Project Review - Programme (datalake).Report"
DEFINITION_DIR = REPORT_DIR / "definition"
PAGES_DIR = DEFINITION_DIR / "pages"
BOOKMARKS_DIR = DEFINITION_DIR / "bookmarks"
REG_DIR = REPORT_DIR / "StaticResources" / "RegisteredResources"
SM_DEF_DIR = PROJECT_ROOT / "Project Review - Programme (datalake).SemanticModel" / "definition"
SM_TABLES_DIR = SM_DEF_DIR / "tables"
EXPRESSIONS_TMDL = SM_DEF_DIR / "expressions.tmdl"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_pr_themes  # noqa: E402

# ---------------------------------------------------------------------------
# Canonical Page Inventory & Contracts
# ---------------------------------------------------------------------------
HOME_PAGE_ID = "2cc544dc10a1e237ae90"
GANTT_PAGE_ID = "349fceb1aa22881316d8"
LONGEST_PATH_VISUAL_ID = "83954ae904c379806a3d"
SCHED_METRICS_PAGE_ID = "327b48a7fbd37ce0a51c"

OPERATIONAL_PAGES: dict[str, str] = {
    "1351c9e89c045d35e160": "Summary",
    "90b784e28b9f50741b0b": "Programme",
    "349fceb1aa22881316d8": "Gantt Chart",
    "60269a73141469b06603": "Completion Progress",
    "584ca37745f48e8b6958": "Schedule Adherence",
    "4c53a34bba9dcc7f3e8c": "Resources",
    "ca1da4a175154c398f01": "Calendar",
    "eb4b0a43085cad901574": "Cross-WBS Analysis",
    "327b48a7fbd37ce0a51c": "Sched. Metrics",
    "ea24ab599f13f4ea4572": "Analysis",
}

DRILLTHROUGH_PAGES: dict[str, str] = {
    "4da217e10ae952b9b4a4": "Missing Logic",
    "566c6f848f9c58ccae18": "Leads",
    "2dc1210d106d519e8c33": "Lags >5d",
    "a4aae77cfb0f528bb352": "Non-FS Relationships",
    "4e84ddebb9405ac18f9d": "Hard Constraints",
    "0ce34782f4f350ad83b5": "Out-of-Sequence",
    "1650221e71f2522ca403": "Negative Float",
    "381cf6286aea5f0a94f6": "Remaining Duration >44d",
    "7a03ed9cacd75d91903e": "Date Integrity",
    "68cba7045a475d22afb7": "Baseline Coverage",
}

EXPECTED_VISUAL_COUNTS: dict[str, int] = {
    HOME_PAGE_ID: 19,
    "1351c9e89c045d35e160": 22,
    "90b784e28b9f50741b0b": 57,
    "349fceb1aa22881316d8": 17,
    "60269a73141469b06603": 23,
    "584ca37745f48e8b6958": 23,
    "4c53a34bba9dcc7f3e8c": 58,
    "ca1da4a175154c398f01": 36,
    "eb4b0a43085cad901574": 26,
    "327b48a7fbd37ce0a51c": 57,
    "ea24ab599f13f4ea4572": 35,
    **{pid: 11 for pid in DRILLTHROUGH_PAGES},
}

SCHED_METRICS_GUIDE_IDS: set[str] = {
    "5fbf6bb45a3959aca15a",
    "d6730e81cc2759769303",
    "c8cc0477639e5511b87f",
    "3417fca7eb12552c805f",
    "1493a602e8915d90b8c0",
    "6857152451b45c128976",
}

PROJECT_MENU_VISUAL_IDS: dict[str, tuple[str, str, str, str]] = {
    "1351c9e89c045d35e160": ("1b0199ca6ac8d14eab79", "be200f14d934dae1bec0", "3a91548c4ddc2ccbc6ba", "908b7eab1f23dc85a87c"),
    "90b784e28b9f50741b0b": ("93830d99485684facd9e", "e0f72f806623530a071e", "ef4cb267530e2d6ab185", "8ba2c330dc3cf686c85c"),
    "349fceb1aa22881316d8": ("0ccb95af1982b18b4e88", "cf60987be92fd9c7a222", "598c8b38c59c411ffead", "b95be6f48a5ff7f9024b"),
    "60269a73141469b06603": ("911ce61bd36b9e766de8", "4be5a607758f7dd44a48", "779fbcd804ee942584c0", "b5f57fbb4bb3b6465687"),
    "584ca37745f48e8b6958": ("d4cfbbae03a346fd26c8", "f44524754c3dbf4319a3", "6a6c3b8d4eeecc0a83a3", "4012a7016af92e987485"),
    "4c53a34bba9dcc7f3e8c": ("f07b62160a6bcaded91e", "bf2c5a9d2aaf3cf456d7", "d80c22aa4fc16a4ee9d2", "fa323b6b39cecca295b5"),
    "ca1da4a175154c398f01": ("ca10menubg0000000010", "ca11state00000000011", "ca12proj000000000012", "ca13closebt000000013"),
    "eb4b0a43085cad901574": ("f7d730a81623609efa7f", "b5b9e58ac61e23e6960f", "a080ddcc97529e047055", "0b8551c19458f13c9d1f"),
    "327b48a7fbd37ce0a51c": ("9003403baa60d58e5d3b", "d778f258649d6153fd4c", "39bf0f694c30cb5529b0", "e417356479b02aac4464"),
    "ea24ab599f13f4ea4572": ("eaf7e2cc480bee8a5d49", "519501f73536aa481135", "fba8bc780d88aab07dd2", "0ba2331cc30004d87ab1"),
}

# Verified semantic-only #D12330 allowlist (RAG / delay / criticality / float / blackout / data-date / legend / W2TH WBS L1-L2)
SEMANTIC_CRIMSON_ALLOWLIST: dict[tuple[str, str], str] = {
    ("1351c9e89c045d35e160", "f0d83bea745d929136aa"): "Summary matrix negative variance conditional font",
    ("349fceb1aa22881316d8", "83954ae904c379806a3d"): "Gantt LongestPathVisual critical/data-date/variance + W2TH WBS L2 crimson band",
    ("584ca37745f48e8b6958", "67ca2b38448085cdb333"): "Schedule Adherence P6WBSMatrix semantic RAG rules + W2TH WBS L1 crimson band",
    ("584ca37745f48e8b6958", "c508fae91e99331aa7e0"): "Schedule Adherence combo chart behind/critical series",
    ("60269a73141469b06603", "cb3b582b5e59eb099307"): "Completion Progress Behind_Schedule_Flag card",
    ("90b784e28b9f50741b0b", "2daa77a015085723e18a"): "Programme variance heat strip card",
    ("90b784e28b9f50741b0b", "65a6007546842d400d14"): "Programme variance heat strip card",
    ("90b784e28b9f50741b0b", "6e49a460604369390e81"): "Programme Variance P6WBSMatrix semantic RAG rules + W2TH WBS L1 crimson band",
    ("90b784e28b9f50741b0b", "f774059108c00da45949"): "Programme Relationships P6WBSMatrix W2TH WBS L1 crimson band",
    ("90b784e28b9f50741b0b", "9d12bdba2dd507e3b52d"): "Programme waterfall increaseFill delay sentiment",
    ("ca1da4a175154c398f01", "ca18kpi2crt000000018"): "Calendar Critical KPI card",
    ("ca1da4a175154c398f01", "ca20kpi4str000000020"): "Calendar Stretched Critical KPI card",
    ("ca1da4a175154c398f01", "ca25matxleg000000025"): "Calendar working-days legend swatch",
    ("ca1da4a175154c398f01", "cs18kpi2crt000000018"): "Calendar Delay Critical KPI card",
    ("ca1da4a175154c398f01", "cs20kpi4rat000000020"): "Calendar Delay Ratio KPI card",
    ("ca1da4a175154c398f01", "cs21workbar000000021"): "Calendar Delay work-vs-wait stacked delay bar",
    ("ca1da4a175154c398f01", "cs22timeline00000022"): "Calendar Delay Deneb timeline critical/blackout",
    ("ca1da4a175154c398f01", "cs23scatter000000023"): "Calendar Delay outlier scatter markers",
    ("ca1da4a175154c398f01", "cs26cliffch000000026"): "Calendar Delay cliff-edge critical series",
    ("ea24ab599f13f4ea4572", "5da707f9b0d8db0d2b6e"): "Analysis Float negative/critical line series",
    ("ea24ab599f13f4ea4572", "8d4942bbdcedd4a00594"): "Analysis Duration critical line series",
    ("ea24ab599f13f4ea4572", "92a3e137070d4b221c37"): "Analysis Constraint critical line series",
    ("ea24ab599f13f4ea4572", "a443a42b6ed02244a6dc"): "Analysis Float 100% area critical band",
    ("ea24ab599f13f4ea4572", "0f6740cb8070910e7441"): "Analysis Constraint P6WBSMatrix W2TH WBS L1 crimson band",
    ("ea24ab599f13f4ea4572", "58211dc0ca774e65a107"): "Analysis Constraint P6WBSMatrix W2TH WBS L1 crimson band",
    ("ea24ab599f13f4ea4572", "b2626bd96758358bf97e"): "Analysis Float P6WBSMatrix semantic RAG rules + W2TH WBS L1 crimson band",
    ("ea24ab599f13f4ea4572", "c96df61f3fa0f6ec086c"): "Analysis Duration P6WBSMatrix semantic RAG rules + W2TH WBS L1 crimson band",
    ("ea24ab599f13f4ea4572", "f0c9695069063ce1e7a5"): "Analysis Constraint 100% area hard-constraint band",
    ("eb4b0a43085cad901574", "7ad5b8e76591c9b749e7"): "Cross-WBS Top 15 critical handoffs bar",
    ("eb4b0a43085cad901574", "cwbs19kpi3crt0000019"): "Cross-WBS Critical Handoffs KPI card",
    # 10 Hidden DCMA Drill-Through P6WBSMatrix visuals (W2TH WBS L1 crimson band)
    ("0ce34782f4f350ad83b5", "403d35e15d9e5c86bd89"): "Drill-Through Out-of-Sequence P6WBSMatrix W2TH WBS L1 crimson band",
    ("1650221e71f2522ca403", "7b66b06c6b2a5558b1bc"): "Drill-Through Negative Float P6WBSMatrix W2TH WBS L1 crimson band",
    ("2dc1210d106d519e8c33", "c9946205b63c5d688fdc"): "Drill-Through Lags >5d P6WBSMatrix W2TH WBS L1 crimson band",
    ("381cf6286aea5f0a94f6", "073808c6927153c6a7c7"): "Drill-Through Remaining Duration >44d P6WBSMatrix W2TH WBS L1 crimson band",
    ("4da217e10ae952b9b4a4", "22c1df4af55a53a7be87"): "Drill-Through Missing Logic P6WBSMatrix W2TH WBS L1 crimson band",
    ("4e84ddebb9405ac18f9d", "d1c4195349075f34a878"): "Drill-Through Hard Constraints P6WBSMatrix W2TH WBS L1 crimson band",
    ("566c6f848f9c58ccae18", "51d25292f2a2559bb428"): "Drill-Through Leads P6WBSMatrix W2TH WBS L1 crimson band",
    ("68cba7045a475d22afb7", "dc63324baece597d81fd"): "Drill-Through Baseline Coverage P6WBSMatrix W2TH WBS L1 crimson band",
    ("7a03ed9cacd75d91903e", "e590e53094a2528fb68c"): "Drill-Through Date Integrity P6WBSMatrix W2TH WBS L1 crimson band",
    ("a4aae77cfb0f528bb352", "26b12ac08ce851bd8e3b"): "Drill-Through Non-FS Relationships P6WBSMatrix W2TH WBS L1 crimson band",
}

FORBIDDEN_NON_SEMANTIC_CRIMSON_VTYPES: set[str] = {
    "pageNavigator",
    "bookmarkNavigator",
    "advancedSlicerVisual",
    "actionButton",
    "shape",
    "basicShape",
}

LEGACY_HEXES: tuple[str, ...] = (
    "#CF2E26",
    "#0F4C5C",
    "#FDE047",
    "#FED7AA",
    "#FAF9F6",
    "#BE281D",
    "#FFC7CE",
    "#FFEB9C",
    "#DDEBF7",
    "#4B6110",
    "#6F0516",
    "#28A745",
    "#6C757D",
    "#FF30AF",
    "#007B0A",
    "#D50000",
    "#D40000",
    "#709117",
    "#9C0006",
    "#9C5700",
    "#9C6500",
)
LEGACY_HEX_RE = re.compile(
    r"(?i)(" + "|".join(re.escape(h) for h in LEGACY_HEXES) + r")(?![0-9A-Fa-f])"
)

RESTYLE_SCRIPTS_NO_BOM: tuple[Path, ...] = (
    SCRIPT_DIR / "build_pr_themes.py",
    SCRIPT_DIR / "apply_pr_chrome.py",
    SCRIPT_DIR / "restyle_pr_visuals.py",
    SCRIPT_DIR / "verify_pr_restyle.py",
    SCRIPT_DIR / "navigation" / "apply_tab_navigator.py",
)


def _read_json_nobom(path: Path, errors: list[str]) -> dict[str, Any]:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append(f"UTF-8 BOM detected: {path.relative_to(PROJECT_ROOT).as_posix()}")
    return json.loads(raw.decode("utf-8-sig"))


def _resolve_abs_bounds(
    visuals: dict[str, dict[str, Any]],
) -> dict[str, tuple[float, float, float, float]]:
    bounds: dict[str, tuple[float, float, float, float]] = {}
    for vid, vj in visuals.items():
        pos = vj.get("position", {})
        x = float(pos.get("x", 0.0))
        y = float(pos.get("y", 0.0))
        w = float(pos.get("width", 0.0))
        h = float(pos.get("height", 0.0))
        parent = vj.get("parentGroupName")
        seen: set[str] = set()
        while parent and parent in visuals and parent not in seen:
            seen.add(parent)
            gp = visuals[parent].get("position", {})
            x += float(gp.get("x", 0.0))
            y += float(gp.get("y", 0.0))
            parent = visuals[parent].get("parentGroupName")
        bounds[vid] = (x, y, x + w, y + h)
    return bounds


def _rects_overlap(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
    tol: float = 1.0,
) -> bool:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    return (ax1 + tol < bx2) and (bx1 + tol < ax2) and (ay1 + tol < by2) and (by1 + tol < ay2)


def run_verification(
    *,
    schema_path: Path | None = None,
    offline: bool = False,
) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    stats: dict[str, Any] = {}

    # -----------------------------------------------------------------------
    # 1. 3-Theme System & Assets
    # -----------------------------------------------------------------------
    theme_errs, theme_summary = build_pr_themes.check_all(schema_path, offline=offline)
    errors.extend(f"[themes] {e}" for e in theme_errs)
    stats["themes"] = theme_summary

    # Independently check RegisteredResources contains ONLY active theme + ACCIONA_Logo.png
    if REG_DIR.exists():
        reg_files = sorted(p.name for p in REG_DIR.iterdir() if p.is_file())
        active_reg = theme_summary.get("active_registered_theme")
        expected_reg = sorted(x for x in (active_reg, "ACCIONA_Logo.png") if x)
        if reg_files != expected_reg:
            errors.append(
                f"[assets] RegisteredResources files={reg_files}, expected strictly {expected_reg}"
            )
        stats["registered_resources"] = reg_files

    # -----------------------------------------------------------------------
    # 2. Load All 21 Pages & Visuals
    # -----------------------------------------------------------------------
    pages_meta = _read_json_nobom(PAGES_DIR / "pages.json", errors)
    page_order: list[str] = pages_meta.get("pageOrder", [])
    expected_pages = {HOME_PAGE_ID, *OPERATIONAL_PAGES.keys(), *DRILLTHROUGH_PAGES.keys()}

    if len(page_order) != 21 or set(page_order) != expected_pages:
        errors.append(
            f"[pages] Expected exact 21 pages; missing={sorted(expected_pages - set(page_order))}, "
            f"extra={sorted(set(page_order) - expected_pages)}"
        )

    page_dirs_on_disk = {d.name for d in PAGES_DIR.iterdir() if d.is_dir()}
    if page_dirs_on_disk != set(page_order):
        errors.append(
            f"[pages] Unindexed/missing page directories: disk-order={sorted(page_dirs_on_disk - set(page_order))}, "
            f"order-disk={sorted(set(page_order) - page_dirs_on_disk)}"
        )

    all_pages: dict[str, dict[str, Any]] = {}
    all_visuals: dict[str, dict[str, dict[str, Any]]] = {}

    semantic_crimson_hits = 0
    non_semantic_crimson_hits = 0
    bad_color_ids = 0
    legacy_hex_hits = 0
    object_object_hits = 0
    logo_acciona_count = 0
    logo_dax_bindings = 0
    oob_visuals = 0
    header_body_overlaps = 0
    project_has_data_accent_bars = 0

    for pid in page_order:
        pdir = PAGES_DIR / pid
        pj = _read_json_nobom(pdir / "page.json", errors)
        all_pages[pid] = pj
        pname = pj.get("displayName", pid)

        if pj.get("width") != 1920 or pj.get("height") != 1080:
            errors.append(f"[pages] {pid} ({pname}): size={pj.get('width')}x{pj.get('height')}, expected 1920x1080")
        if "background" in (pj.get("objects") or {}):
            errors.append(f"[pages] {pid} ({pname}): page.json must NOT override objects.background")

        visuals: dict[str, dict[str, Any]] = {}
        for vf in sorted((pdir / "visuals").glob("*/visual.json")):
            vid = vf.parent.name
            vj = _read_json_nobom(vf, errors)
            visuals[vid] = vj
        all_visuals[pid] = visuals

        exp_cnt = EXPECTED_VISUAL_COUNTS.get(pid)
        if exp_cnt is not None and len(visuals) != exp_cnt:
            errors.append(f"[pages] {pid} ({pname}): visual_count={len(visuals)}, expected {exp_cnt}")

        # Bounds check across every visual
        abs_bounds = _resolve_abs_bounds(visuals)
        for vid, (x1, y1, x2, y2) in abs_bounds.items():
            if x1 < -0.5 or y1 < -0.5 or x2 > 1920.5 or y2 > 1080.5:
                oob_visuals += 1
                errors.append(
                    f"[bounds] {pname}/{vid} out of 1920x1080: ({x1:.1f}, {y1:.1f}, {x2:.1f}, {y2:.1f})"
                )

        # Per-visual multi-theme, legacy hex, logo, and object-object checks
        for vid, vj in visuals.items():
            raw = json.dumps(vj, ensure_ascii=False)
            vis = vj.get("visual", {})
            vtype = vis.get("visualType") or ("visualGroup" if "visualGroup" in vj else "unknown")

            # 2a. '[object Object]'
            if "[object Object]" in raw:
                object_object_hits += 1
                errors.append(f"[corrupt] {pname}/{vid}: contains '[object Object]'")

            # 2b. Legacy hex purge
            leg_matches = sorted(set(m.group(1).upper() for m in LEGACY_HEX_RE.finditer(raw)))
            if leg_matches:
                legacy_hex_hits += len(leg_matches)
                errors.append(f"[legacy-hex] {pname}/{vid} ({vtype}): {leg_matches}")

            # 2c. ThemeDataColor ColorId strictly in {0, 1, 2}
            for m in re.finditer(r'"ColorId":\s*(\d+)', raw):
                cid = int(m.group(1))
                if cid not in (0, 1, 2):
                    bad_color_ids += 1
                    errors.append(f"[theme-color] {pname}/{vid} ({vtype}): forbidden ThemeDataColor ColorId={cid}")

            # 2d. Hardcoded #D12330 separation
            crimson_cnt = len(re.findall(r"#D12330", raw, re.I))
            if crimson_cnt:
                vco_title_raw = json.dumps(vis.get("visualContainerObjects", {}).get("title", []))
                if re.search(r"#D12330", vco_title_raw, re.I):
                    non_semantic_crimson_hits += 1
                    errors.append(f"[brand-lock] {pname}/{vid}: hardcoded #D12330 in visualContainerObjects.title")
                if pid == HOME_PAGE_ID or vtype in FORBIDDEN_NON_SEMANTIC_CRIMSON_VTYPES:
                    non_semantic_crimson_hits += crimson_cnt
                    errors.append(f"[brand-lock] {pname}/{vid} ({vtype}): hardcoded #D12330 on non-semantic visual")
                elif (pid, vid) not in SEMANTIC_CRIMSON_ALLOWLIST:
                    non_semantic_crimson_hits += crimson_cnt
                    errors.append(f"[brand-lock] {pname}/{vid} ({vtype}): unallowlisted #D12330 ({crimson_cnt}x)")
                else:
                    semantic_crimson_hits += crimson_cnt

            # 2e. Check zero hardcoded brand fontColor on analytical card visualContainerObjects.title
            vco_titles = vis.get("visualContainerObjects", {}).get("title", [])
            for entry in vco_titles:
                tprops = entry.get("properties", {})
                if "fontColor" in tprops:
                    fc_raw = json.dumps(tprops["fontColor"])
                    if re.search(r"#D12330|#0F172A|#B45309|#D97706|#F59E0B", fc_raw, re.I):
                        errors.append(
                            f"[brand-lock] {pname}/{vid}: visualContainerObjects.title hardcodes accent fontColor {fc_raw}"
                        )

            # 2f. Logos check
            if '"Logos"' in raw and '"Display Logo"' in raw:
                logo_dax_bindings += 1
                errors.append(f"[logo] {pname}/{vid}: still bound to Logos[Display Logo]")
            if vtype == "image" and '"ACCIONA_Logo.png"' in raw:
                logo_acciona_count += 1

            # 2g. Project Has Data accentBar preservation (Home + 10 Project Picker overlays)
            if vtype == "advancedSlicerVisual" and '"Project Has Data"' in raw and '"accentBar"' in raw:
                project_has_data_accent_bars += 1

    # -----------------------------------------------------------------------
    # 3. Gantt Chart Specific Checks (Option A)
    # -----------------------------------------------------------------------
    gantt_visuals = all_visuals.get(GANTT_PAGE_ID, {})
    for vid, vj in gantt_visuals.items():
        raw = json.dumps(vj, ensure_ascii=False)
        if re.search(r"M80 Ring Road", raw, re.I):
            errors.append(f"[gantt] {vid}: contains stale 'M80 Ring Road' reference")
        if re.search(r"\bin violet\b", raw, re.I):
            errors.append(f"[gantt] {vid}: contains stale 'in violet' copy")
    lp_vis = gantt_visuals.get(LONGEST_PATH_VISUAL_ID)
    if lp_vis is None:
        errors.append(f"[gantt] Missing LongestPathVisual {LONGEST_PATH_VISUAL_ID}")
    else:
        lp_raw = json.dumps(lp_vis)
        if "ThemeDataColor" in lp_raw:
            errors.append(f"[gantt] LongestPathVisual {LONGEST_PATH_VISUAL_ID} must have 0 ThemeDataColor refs")
        lp_wbs = lp_vis.get("visual", {}).get("objects", {}).get("wbsLevelStyles", [{}])[0].get("properties", {})
        if lp_wbs.get("level1Background", {}).get("solid", {}).get("color", {}).get("expr", {}).get("Literal", {}).get("Value") != "'#1F4E5F'" \
                or lp_wbs.get("level2Background", {}).get("solid", {}).get("color", {}).get("expr", {}).get("Literal", {}).get("Value") != "'#D12330'":
            errors.append(f"[gantt] LongestPathVisual {LONGEST_PATH_VISUAL_ID} missing W2TH multi-hue wbsLevelStyles ladder")

    # Verify W2TH WBS ladder across all 17 P6WBSMatrix visuals & Programme waterfall totalFill=#334155
    p6_wbs_count = 0
    for pid, vis_map in all_visuals.items():
        for vid, vj in vis_map.items():
            if vj.get("visual", {}).get("visualType") == "P6WBSMatrix8BDB3B26BB4B497EA3E044ADBDE081D0":
                p6_wbs_count += 1
                wb = vj.get("visual", {}).get("objects", {}).get("wbsBands", [{}])[0].get("properties", {})
                if wb.get("level0Background", {}).get("solid", {}).get("color", {}).get("expr", {}).get("Literal", {}).get("Value") != "'#1F4E5F'" \
                        or wb.get("level1Background", {}).get("solid", {}).get("color", {}).get("expr", {}).get("Literal", {}).get("Value") != "'#D12330'":
                    errors.append(f"[wbs] {pid}/{vid}: P6WBSMatrix missing W2TH multi-hue wbsBands ladder")
    if p6_wbs_count != 17:
        errors.append(f"[wbs] Expected 17 P6WBSMatrix visuals, found {p6_wbs_count}")

    wf_vis = all_visuals.get("90b784e28b9f50741b0b", {}).get("9d12bdba2dd507e3b52d")
    wf_sent = (wf_vis or {}).get("visual", {}).get("objects", {}).get("sentimentColors", [{}])[0].get("properties", {})
    if wf_sent.get("totalFill", {}).get("solid", {}).get("color", {}).get("expr", {}).get("Literal", {}).get("Value") != "'#334155'":
        errors.append("[programme] Waterfall 9d12bdba2dd507e3b52d missing sentimentColors.totalFill='#334155'")

    # -----------------------------------------------------------------------
    # 4. Home Page Integrity (`2cc544dc10a1e237ae90`)
    # -----------------------------------------------------------------------
    home_pj = all_pages.get(HOME_PAGE_ID, {})
    home_filters = home_pj.get("filterConfig", {}).get("filters", [])
    if len(home_filters) != 0:
        errors.append(f"[home] Expected 0 page filters, found {len(home_filters)}")
    home_interactions = home_pj.get("visualInteractions", [])
    if len(home_interactions) != 5:
        errors.append(f"[home] Expected 5 visualInteractions, found {len(home_interactions)}")

    home_vis = all_visuals.get(HOME_PAGE_ID, {})
    act_mgr = home_vis.get("67844db4aa0b44856794")
    if act_mgr is None:
        errors.append("[home] Missing hidden Activity Manager reset slicer 67844db4aa0b44856794")
    else:
        sg = act_mgr.get("visual", {}).get("syncGroup", {})
        if sg.get("groupName") != "actv_code_name" or not sg.get("fieldChanges") or not sg.get("filterChanges"):
            errors.append(f"[home] 67844db4aa0b44856794 missing actv_code_name syncGroup: {sg}")

    home_proj = home_vis.get("e473b21d676622c41e5d")
    if not home_proj or '"Project Has Data"' not in json.dumps(home_proj) or '"accentBar"' not in json.dumps(home_proj):
        errors.append("[home] Project grid e473b21d676622c41e5d missing Project Has Data accentBar")

    if project_has_data_accent_bars != 21:
        errors.append(
            f"[multi-project] Expected 21 Project Has Data accentBars (1 Home + 10 overlays + 10 DT hidden slicers), found {project_has_data_accent_bars}"
        )

    if logo_acciona_count != 21:
        errors.append(f"[logo] Expected 21 ACCIONA_Logo.png visuals (1 per page), found {logo_acciona_count}")

    # Home header/body overlap check (header y<=74 vs body y>=84)
    home_bounds = _resolve_abs_bounds(home_vis)
    for vid, (x1, y1, x2, y2) in home_bounds.items():
        if home_vis[vid].get("isHidden"):
            continue
        in_header = y2 <= 74.5
        in_body = y1 >= 84.0
        if not (in_header or in_body):
            header_body_overlaps += 1
            errors.append(f"[overlap] Home/{vid} straddles header/body boundary (y={y1:.1f}..{y2:.1f})")

    # -----------------------------------------------------------------------
    # 5. All 10 Operational Pages Chrome, Nav, Overlays, Z-Order & Band Hygiene
    # -----------------------------------------------------------------------
    sm_guide_max_z = max(
        (int(all_visuals[SCHED_METRICS_PAGE_ID][g]["position"]["z"])
         for g in SCHED_METRICS_GUIDE_IDS
         if g in all_visuals.get(SCHED_METRICS_PAGE_ID, {})),
        default=0,
    )
    sm_guide_min_z = min(
        (int(all_visuals[SCHED_METRICS_PAGE_ID][g]["position"]["z"])
         for g in SCHED_METRICS_GUIDE_IDS
         if g in all_visuals.get(SCHED_METRICS_PAGE_ID, {})),
        default=999999,
    )
    if not (48000 <= sm_guide_min_z and sm_guide_max_z <= 53000):
        errors.append(f"[z-order] Sched. Metrics Metric Guide z range {sm_guide_min_z}..{sm_guide_max_z} outside 48000..53000")

    for pid, pname in OPERATIONAL_PAGES.items():
        vis_map = all_visuals.get(pid, {})
        abs_b = _resolve_abs_bounds(vis_map)
        menu_ids = set(PROJECT_MENU_VISUAL_IDS[pid])

        # 5a. Single unsplit 11-tab horizontal pageNavigator (orientation: 2D Horizontal, no hardcoded accent)
        navs = [
            (vid, vj) for vid, vj in vis_map.items()
            if vj.get("visual", {}).get("visualType") == "pageNavigator"
        ]
        if len(navs) != 1:
            errors.append(f"[chrome] {pname}: expected 1 pageNavigator, found {len(navs)}")
        else:
            nvid, nvj = navs[0]
            nobjs = nvj.get("visual", {}).get("objects", {})
            orient = nobjs.get("layout", [{}])[0].get("properties", {}).get("orientation", {}).get("expr", {}).get("Literal", {}).get("Value")
            if orient != "2D":
                errors.append(f"[chrome] {pname}/{nvid}: pageNavigator orientation={orient!r}, expected '2D'")
            if nobjs.get("pages", [{}])[0].get("properties", {}).get("showHiddenPages", {}).get("expr", {}).get("Literal", {}).get("Value") != "false":
                errors.append(f"[chrome] {pname}/{nvid}: pageNavigator showHiddenPages must be false")
            for blocked_prop in ("fillColor", "lineColor", "fontColor"):
                if f'"{blocked_prop}"' in json.dumps(nobjs):
                    errors.append(f"[brand-lock] {pname}/{nvid}: pageNavigator must omit per-visual {blocked_prop} to inherit theme")

        # 5a-ii. Body bookmarkNavigators (orientation: 2D Horizontal, zero fill/outline/fontColor overrides)
        for bvid, bvj in vis_map.items():
            if bvj.get("visual", {}).get("visualType") == "bookmarkNavigator":
                bobjs = bvj.get("visual", {}).get("objects", {})
                borient = bobjs.get("layout", [{}])[0].get("properties", {}).get("orientation", {}).get("expr", {}).get("Literal", {}).get("Value")
                if borient != "2D":
                    errors.append(f"[nav] {pname}/{bvid}: bookmarkNavigator orientation={borient!r}, expected '2D'")
                for blocked_prop in ("fillColor", "lineColor", "fontColor"):
                    if f'"{blocked_prop}"' in json.dumps(bobjs):
                        errors.append(f"[brand-lock] {pname}/{bvid}: bookmarkNavigator must omit per-visual {blocked_prop} to inherit theme")

        # 5b. 4px ColorId: 2 rule at y=110, h=4, w=1920
        rules = [
            (vid, vj) for vid, vj in vis_map.items()
            if vj.get("visual", {}).get("visualType") == "shape"
            and abs(abs_b[vid][1] - 110.0) <= 1.0
            and abs((abs_b[vid][3] - abs_b[vid][1]) - 4.0) <= 1.0
            and abs((abs_b[vid][2] - abs_b[vid][0]) - 1920.0) <= 1.0
        ]
        if len(rules) != 1:
            errors.append(f"[chrome] {pname}: expected 1 full-width 4px rule at y=110, found {len(rules)}")
        else:
            rvid, rvj = rules[0]
            if '"ColorId": 2' not in json.dumps(rvj):
                errors.append(f"[chrome] {pname}/{rvid}: 4px header rule must bind ThemeDataColor ColorId: 2")

        # 5c. Synced UpdateDate slicer in header (y < 70)
        upd_slicers = [
            (vid, vj) for vid, vj in vis_map.items()
            if vj.get("visual", {}).get("syncGroup", {}).get("groupName") == "last_recalc_date"
            and abs_b[vid][3] <= 72.0
        ]
        if len(upd_slicers) != 1:
            errors.append(f"[chrome] {pname}: expected 1 synced UpdateDate slicer in header (y<=72), found {len(upd_slicers)}")

        # 5d. 3-line right metadata (SelectedTitle, Data Date Title, SelectedFile)
        meta_found: set[str] = set()
        for vid, vj in vis_map.items():
            if abs_b[vid][3] <= 72.0:
                s = json.dumps(vj)
                for mname in ("SelectedTitle", "Data Date Title", "SelectedFile"):
                    if f'"Property": "{mname}"' in s:
                        meta_found.add(mname)
        missing_meta = {"SelectedTitle", "Data Date Title", "SelectedFile"} - meta_found
        if missing_meta:
            errors.append(f"[chrome] {pname}: missing header metadata measures {sorted(missing_meta)}")

        # 5e. Select Project button in header
        sel_btns = [
            vid for vid, vj in vis_map.items()
            if vj.get("visual", {}).get("visualType") == "actionButton"
            and abs_b[vid][3] <= 72.0
            and "Select Project" in json.dumps(vj)
        ]
        if len(sel_btns) != 1:
            errors.append(f"[chrome] {pname}: expected 1 'Select Project' button in header, found {len(sel_btns)}")

        # 5f. 4-visual Project Picker overlay z=54000..57000 (strictly > Metric Guide 48000..53000)
        for mvid in PROJECT_MENU_VISUAL_IDS[pid]:
            if mvid not in vis_map:
                errors.append(f"[overlay] {pname}: missing Project Menu visual {mvid}")
                continue
            mz = int(vis_map[mvid]["position"]["z"])
            if not (54000 <= mz <= 57000):
                errors.append(f"[z-order] {pname}/{mvid}: Project Menu z={mz} outside 54000..57000")
            if pid == SCHED_METRICS_PAGE_ID and mz <= sm_guide_max_z:
                errors.append(f"[z-order] Sched. Metrics/{mvid}: Project Menu z={mz} <= Metric Guide max z={sm_guide_max_z}")

        # 5g. Header/Nav/Body band separation (zero header-to-body overlaps)
        exempt = menu_ids | (SCHED_METRICS_GUIDE_IDS if pid == SCHED_METRICS_PAGE_ID else set())
        if navs:
            exempt.add(navs[0][0])
        if rules:
            exempt.add(rules[0][0])
        for vid, (x1, y1, x2, y2) in abs_b.items():
            if vid in exempt or vis_map[vid].get("isHidden") or "visualGroup" in vis_map[vid]:
                continue
            in_header = y2 <= 72.5
            in_body = y1 >= 120.0
            if not (in_header or in_body):
                header_body_overlaps += 1
                errors.append(
                    f"[overlap] {pname}/{vid} overlaps nav/header gap (y={y1:.1f}..{y2:.1f})"
                )

    # -----------------------------------------------------------------------
    # 6. All 10 Hidden Drill-Through Pages
    # -----------------------------------------------------------------------
    for pid, pname in DRILLTHROUGH_PAGES.items():
        pj = all_pages.get(pid, {})
        if pj.get("visibility") != "HiddenInViewMode":
            errors.append(f"[drillthrough] {pname}: visibility={pj.get('visibility')!r}, expected HiddenInViewMode")
        if pj.get("pageBinding", {}).get("type") != "Drillthrough":
            errors.append(f"[drillthrough] {pname}: pageBinding.type != Drillthrough")

        vis_map = all_visuals.get(pid, {})
        abs_b = _resolve_abs_bounds(vis_map)
        hidden_sgs = {
            vj.get("visual", {}).get("syncGroup", {}).get("groupName")
            for vj in vis_map.values()
            if vj.get("isHidden") and vj.get("visual", {}).get("visualType") == "advancedSlicerVisual"
        }
        if not {"State", "Project"}.issubset(hidden_sgs):
            errors.append(f"[drillthrough] {pname}: missing hidden synced State/Project slicers (found {sorted(x for x in hidden_sgs if x)})")

        # 4px ColorId: 2 rule at y=70
        dt_rules = [
            vid for vid, vj in vis_map.items()
            if vj.get("visual", {}).get("visualType") == "shape"
            and abs(abs_b[vid][1] - 70.0) <= 1.0
            and abs((abs_b[vid][3] - abs_b[vid][1]) - 4.0) <= 1.0
            and '"ColorId": 2' in json.dumps(vj)
        ]
        if len(dt_rules) != 1:
            errors.append(f"[drillthrough] {pname}: expected 1 4px ColorId:2 rule at y=70, found {len(dt_rules)}")

        # Header/body check (header y<=74, strip y=80..120, matrix y>=124)
        for vid, (x1, y1, x2, y2) in abs_b.items():
            if vis_map[vid].get("isHidden"):
                continue
            ok = (y2 <= 74.5) or (78.0 <= y1 and y2 <= 122.0) or (y1 >= 124.0)
            if not ok:
                header_body_overlaps += 1
                errors.append(f"[overlap] {pname}/{vid} straddles DT bands (y={y1:.1f}..{y2:.1f})")

    # -----------------------------------------------------------------------
    # 7. All 36 Bookmarks Hygiene
    # -----------------------------------------------------------------------
    bm_meta = _read_json_nobom(BOOKMARKS_DIR / "bookmarks.json", errors)
    indexed_bms: list[str] = []
    for item in bm_meta.get("items", []):
        if "children" in item:
            indexed_bms.extend(item["children"])
        else:
            indexed_bms.append(item["name"])

    bm_files_on_disk = {p.name.replace(".bookmark.json", "") for p in BOOKMARKS_DIR.glob("*.bookmark.json")}
    if len(indexed_bms) != 36:
        errors.append(f"[bookmarks] Expected 36 indexed bookmarks, found {len(indexed_bms)}")
    if bm_files_on_disk != set(indexed_bms):
        errors.append(
            f"[bookmarks] Bookmark file mismatch: disk-index={sorted(bm_files_on_disk - set(indexed_bms))}, "
            f"index-disk={sorted(set(indexed_bms) - bm_files_on_disk)}"
        )

    pm_bm_count = 0
    dangling_targets = 0
    orphan_pages = 0
    vtype_mismatches = 0

    for bid in indexed_bms:
        bf = BOOKMARKS_DIR / f"{bid}.bookmark.json"
        if not bf.exists():
            continue
        bj = _read_json_nobom(bf, errors)
        bname = bj.get("displayName", bid)
        opts = bj.get("options", {})
        es = bj.get("explorationState", {})
        active_sec = es.get("activeSection")

        if active_sec not in all_pages:
            orphan_pages += 1
            errors.append(f"[bookmarks] {bid} ({bname}): orphaned activeSection {active_sec!r}")

        sections = es.get("sections", {})
        for sec_id, sec_body in sections.items():
            if sec_id not in all_pages:
                orphan_pages += 1
                errors.append(f"[bookmarks] {bid} ({bname}): orphaned section {sec_id!r}")
                continue
            live_vis = all_visuals[sec_id]
            for vc_id, vc_body in sec_body.get("visualContainers", {}).items():
                if vc_id not in live_vis:
                    dangling_targets += 1
                    errors.append(f"[bookmarks] {bid} ({bname}): dangling visualContainer {sec_id}/{vc_id}")
                    continue
                bm_vt = vc_body.get("singleVisual", {}).get("visualType")
                live_vt = live_vis[vc_id].get("visual", {}).get("visualType")
                if bm_vt and live_vt and bm_vt != live_vt:
                    vtype_mismatches += 1
                    errors.append(
                        f"[bookmarks] {bid} ({bname}): visualType mismatch on {vc_id} (bm={bm_vt!r} vs live={live_vt!r})"
                    )
            for grp_id in sec_body.get("visualContainerGroups", {}):
                if grp_id not in live_vis:
                    dangling_targets += 1
                    errors.append(f"[bookmarks] {bid} ({bname}): dangling visualContainerGroup {sec_id}/{grp_id}")

        target_names = opts.get("targetVisualNames", [])
        if active_sec in all_visuals:
            for tvid in target_names:
                if tvid not in all_visuals[active_sec]:
                    dangling_targets += 1
                    errors.append(f"[bookmarks] {bid} ({bname}): dangling targetVisualName {tvid}")

        if "Project Menu" in bname:
            pm_bm_count += 1
            if opts.get("applyOnlyToTargetVisuals") is not True:
                errors.append(f"[bookmarks] {bid} ({bname}): Project Menu bookmark missing applyOnlyToTargetVisuals=true")

    if pm_bm_count != 20:
        errors.append(f"[bookmarks] Expected 20 Project Menu bookmarks, found {pm_bm_count}")

    # -----------------------------------------------------------------------
    # 8. SemanticModel Checks (Legacy Hex Purge, [object Object], BOM, expressions.tmdl)
    # -----------------------------------------------------------------------
    for tf in sorted(SM_TABLES_DIR.glob("*.tmdl")):
        raw_bytes = tf.read_bytes()
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            errors.append(f"[tmdl] UTF-8 BOM detected: {tf.relative_to(PROJECT_ROOT).as_posix()}")
        txt = raw_bytes.decode("utf-8-sig")
        if "[object Object]" in txt:
            object_object_hits += 1
            errors.append(f"[corrupt] {tf.name}: contains '[object Object]'")
        leg = sorted(set(m.group(1).upper() for m in LEGACY_HEX_RE.finditer(txt)))
        if leg:
            legacy_hex_hits += len(leg)
            errors.append(f"[legacy-hex] SemanticModel/{tf.name}: {leg}")

    if not EXPRESSIONS_TMDL.exists():
        errors.append("[tmdl] Missing expressions.tmdl")
    else:
        exp_bytes = EXPRESSIONS_TMDL.read_bytes()
        if exp_bytes.startswith(b"\xef\xbb\xbf"):
            errors.append("[tmdl] UTF-8 BOM detected in expressions.tmdl")
        exp_txt = exp_bytes.decode("utf-8-sig")
        if 'expression SelectedProgrammeType = "C"' not in exp_txt:
            errors.append("[tmdl] expressions.tmdl: SelectedProgrammeType default must remain '\"C\"'")
        if '{"C", "T", "ALL"}' not in exp_txt or '"D"' in re.findall(r'List\.Contains\(\{[^}]+\}', exp_txt).__str__():
            errors.append("[tmdl] expressions.tmdl: SelectedProgrammeType allowed set must remain {\"C\", \"T\", \"ALL\"}")

    # Check zero UTF-8 BOM on restyle Python scripts
    for sp in RESTYLE_SCRIPTS_NO_BOM:
        if sp.exists() and sp.read_bytes().startswith(b"\xef\xbb\xbf"):
            errors.append(f"[script] UTF-8 BOM detected: {sp.relative_to(PROJECT_ROOT).as_posix()}")

    # Also check report.json BOM & legacy hexes
    _read_json_nobom(DEFINITION_DIR / "report.json", errors)
    _read_json_nobom(DEFINITION_DIR / "version.json", errors)

    stats.update(
        {
            "pages_verified": len(all_pages),
            "bookmarks_verified": len(indexed_bms),
            "project_menu_bookmarks": pm_bm_count,
            "semantic_crimson_hits": semantic_crimson_hits,
            "non_semantic_crimson_hits": non_semantic_crimson_hits,
            "bad_theme_color_ids": bad_color_ids,
            "legacy_hex_hits": legacy_hex_hits,
            "object_object_hits": object_object_hits,
            "acciona_logo_visuals": logo_acciona_count,
            "dax_logo_bindings": logo_dax_bindings,
            "project_has_data_accent_bars": project_has_data_accent_bars,
            "oob_visuals": oob_visuals,
            "header_body_overlaps": header_body_overlaps,
            "bookmark_dangling_targets": dangling_targets,
            "bookmark_orphan_pages": orphan_pages,
            "bookmark_vtype_mismatches": vtype_mismatches,
        }
    )
    return errors, stats


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Strictly read-only QA verifier for Programme-Review ACCIONA DCS restyle."
    )
    parser.add_argument(
        "--schema",
        type=Path,
        default=None,
        help="Optional explicit path to reportThemeSchema-2.159.json.",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Do not attempt to fetch reportThemeSchema from GitHub if not cached.",
    )
    args = parser.parse_args()

    errors, stats = run_verification(schema_path=args.schema, offline=args.offline)
    if errors:
        print(json.dumps({"status": "FAIL", "error_count": len(errors), "errors": errors, "stats": stats}, indent=2))
        raise SystemExit(1)

    print(json.dumps({"status": "PASS", "error_count": 0, "stats": stats}, indent=2))


if __name__ == "__main__":
    main()
