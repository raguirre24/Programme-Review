---
name: powerbi-deployment-alm
description: Manage Power BI application lifecycle — PBIP projects, TMDL, git version control, deployment pipelines, XMLA endpoint, Tabular Editor, workspace strategy, and documentation. Use this skill whenever the user mentions version control for Power BI, PBIP/PBIX files, TMDL, deploying between dev/test/prod, deployment pipeline rules, Tabular Editor, XMLA, code review of models, CI/CD, or asks how a team should collaborate on reports. Use it also when generating or editing model definitions as code.
---

# Power BI Deployment & ALM

Treat semantic models and reports as code. The enabling technology is the **PBIP** project format with **TMDL** model definitions — plain-text, diffable, git-friendly. Everything else (pipelines, review, automation) builds on that.

## PBIP + TMDL

- Save as `.pbip` (Desktop: enable *Power BI Project save option* and *TMDL format* preview features if not default). Output structure:

```
MyReport.pbip
MyReport.SemanticModel/
  definition/
    model.tmdl
    tables/*.tmdl        # one file per table: columns, partitions (M), measures
    relationships.tmdl
    expressions.tmdl     # shared parameters/expressions
MyReport.Report/
  definition/            # PBIR: pages/visuals as individual JSON files
```

- TMDL is human-writable. Agents can safely edit measures, add columns, and adjust partitions directly in `tables/*.tmdl` — preserve indentation (tab-based hierarchy matters) and property casing.
- **PBIR** (report definition, JSON-per-visual) makes report diffs reviewable too; enable it. Without PBIR, report layout is a single opaque file.
- `.gitignore`: exclude `*.pbix`, cache folders (`.pbi/localSettings.json`, `cache.abf`). Commit the PBIP tree only — no data lives in it, which is exactly the point.

## Git workflow

- One PBIP per repo folder; branch per change; PR review reads TMDL diffs (measure changes, relationship changes are line-diffs).
- Merge conflicts in TMDL are resolvable by hand precisely because it's one-file-per-table — smaller blast radius than a monolithic model.bim, though model.bim (TMSL/JSON) remains valid for tooling that needs it.
- Fabric **git integration** can sync a workspace directly to Azure DevOps/GitHub branches: dev workspace ↔ dev branch. Combine with deployment pipelines: git feeds Dev, pipeline promotes Dev→Test→Prod. Don't let people edit Prod in the browser — promotion is the only path.

## Deployment pipelines

- Stages: Dev → Test → Prod. Promotion copies items and preserves stage-specific settings.
- **Deployment rules** rewrite data source values and **parameter values** per stage — this is why every connection component must be a parameter (see powerbi-data-connections). Rule pattern: `pEnvironment = "prod"`, `pS3Staging = s3://prod-athena-results/`, `pSiteUrl = …/sites/ProjectX`.
- First deployment to a stage creates items; rules must then be set before first refresh. Automate promotion via the pipelines REST API in CI when maturity warrants.
- Thin reports: keep the semantic model and reports as separate items; reports rebind to the promoted model per stage automatically within the pipeline.

## XMLA endpoint & external tools

- The XMLA read/write endpoint (Premium/Fabric capacities) lets external tools operate on published models: **Tabular Editor** (bulk measure edits, best-practice analyser, C# scripting), **DAX Studio** (profiling), **ALM Toolkit** (schema diff/deploy without touching data — deploy metadata while keeping partitions' data).
- Tabular Editor's **Best Practice Analyzer** with the standard rules set is an automatable code review: run it in CI against the model definition; fail the build on violations you care about (missing format strings, bidirectional relationships, unhidden key columns...).
- Changes deployed via XMLA mean the PBIX can no longer be downloaded — acceptable because the PBIP in git is the source of truth. Establish that rule before first XMLA write, not after.

## Workspace & content strategy

- Separate workspaces per stage; app audiences for consumption (users read the App, never the workspace).
- One **shared, endorsed semantic model** per subject area; many thin reports connect live to it. Copies of models per report is the primary cause of "numbers differ between reports".
- Naming: `[Project] [Area] [Stage]` consistently; contact set on every item; sensitivity labels where mandated.
- Service principals for automation (refresh triggering, pipeline promotion, scanner API) — not personal accounts.

## Automation surface (for CI/CD scripts and agents)

| Task | Mechanism |
|---|---|
| Trigger/monitor refresh | Power BI REST API (`datasets/{id}/refreshes`), or enhanced refresh API for per-table/partition control |
| Promote stages | Deployment pipelines REST API |
| Schema deploy | ALM Toolkit / Tabular Editor CLI over XMLA |
| Rule checks | Tabular Editor CLI + Best Practice Analyzer rules JSON |
| Inventory/lineage | Scanner (admin) APIs |
| Fabric items | Fabric REST APIs / fabric-cicd tooling |

## Documentation as a by-product

- Populate `description` on every table, column, measure in TMDL — it's diffable, reviewable, and surfaces in the Service and to Copilot/agents.
- Generate a data dictionary from the model programmatically (DAX Studio `INFO.` DMV queries, e.g. `EVALUATE INFO.MEASURES()`), or from the TMDL files directly, into markdown committed alongside the model. Regenerate in CI so docs never drift.

## Release checklist

1. BPA clean (or violations consciously waived in the rules file).
2. Refresh succeeds in Test with Test rules — including from-scratch (full) refresh, not just incremental.
3. RLS tested per role with "View as" and a real low-privilege account.
4. Deployment rules verified in each stage (open dataset settings, confirm parameter values).
5. Tag/release in git matching what was promoted to Prod.


## This workspace: PBIP, TMDL, Git & Release Discipline

1. **TMDL Editing Rules**:
   - Preserve tab-based indentation, `lineageTag` GUIDs, relationship IDs, and property casing in `Project Review - Programme (datalake).SemanticModel/definition/`.
   - When adding or modifying DAX expressions that contain multiline formulas or special characters in TMDL, ensure proper indentation and never attach both `formatString` and `formatStringDefinition` to the same measure.
2. **Draft-Only & Page-Owning Code Generators**:
   - The generators in `scripts/resource_playground/` (`generate_scaffold.py`, `generate_measures.py`, `generate_page.py`) must **only** be run with `--output-dir <temp_dir>` to produce review drafts; never overwrite deployed `.SemanticModel` or `.Report` files directly from a generator.
   - Use the dedicated page/chrome/theme generators rather than hand-editing generated artifacts: `merge_resources_page.py` (Resources view switch), `merge_analysis_page.py` (Analysis view switch), `generate_stretch_view.py` (Calendar Delay view), `build_cross_wbs_page.py` (Cross-WBS Analysis page), `apply_tab_navigator.py` (top tab navigator & 4 px rule), `build_pr_themes.py` (3 ACCIONA DCS theme JSONs), `apply_pr_chrome.py` (header/Home/Project Picker/drill-through chrome), and `restyle_pr_visuals.py` (body visual styling).
   - For `Schedule Metric Guide`, update `scripts/schedule_metrics/metric_guide.json` and run `python scripts/schedule_metrics/build_metric_guide.py --content-only` so existing page bookmarks, filters, and layout are preserved.
3. **Mandatory Verification Before Completion**:
   - Run `git status --short` before and after making edits, and `git diff --check` to catch whitespace errors.
   - Run the static verification harnesses matching your changes:
     - `python scripts/test_prefilter.py`
     - `python scripts/schedule_metrics/validate_static.py`
     - `python scripts/resource_playground/verify_rule_calculations.py`
     - `python scripts/resource_playground/verify_integration.py`
     - `python scripts/resource_playground/verify_comparison_integration.py`
     - `python scripts/analysis_page/validate_analysis_page.py`
     - `python scripts/calendar_analysis/validate_calendar_analysis.py`
     - `python scripts/calendar_analysis/validate_calendar_stretch.py`
     - `python scripts/cross_wbs/build_cross_wbs_page.py --check`
     - `python scripts/cross_wbs/validate_cross_wbs.py`
     - `python scripts/rls/validate_rls.py`
     - `python scripts/navigation/apply_tab_navigator.py --check`
     - `python scripts/verify_pr_restyle.py`
   - Remember that `expressions.tmdl` commits reduced Desktop development parameters (`SelectedProjects` currently `"C5001, C6036"` in the working tree / `"C5001, C6036, CNZ01"` in `HEAD`, `LatestUpdateCount = "3"`), while Power BI Service runs `SelectedProjects = "ALL"` and `LatestUpdateCount = "8"` to load the full portfolio within the Pro 1 GB limit.
   - Update `ARCHITECTURE.md` whenever any table, column, measure, parameter, page, visual, or script is added, removed, or re-architected, and remind the user to reopen Power BI Desktop after TMDL/PBIR edits.
