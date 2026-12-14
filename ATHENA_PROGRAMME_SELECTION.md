# Athena programme selection

## Business rule

Athena programme files must first match a named project in `prod_projectcontrols_linkedsitereports.dbo_project`. For exact numeric C/J codes, a nonblank name on either alias validates the project family. Other codes require their own exact registry match. Missing, null, empty or whitespace-only names do not validate a project. Files that fail this check are excluded from every XER import.

For each valid project and each programme type (Contract `C`, Target `T`), use the entire J-coded programme series whenever it exists in the eligible Athena project metadata. Use C only when no eligible J series exists for that programme type. A J series does not need to be newer than C and does not need to contain a baseline to take precedence. C-only earlier updates and C baselines are deliberately excluded once J exists. The winning series still uses the report's latest-baseline-plus-later-updates window, optionally trimmed by `LatestUpdateCount`; this change does not load every historical baseline.

Exception: For project 6012 (`CJ:6012`), when both `C6012` and `J6012` exist for a programme type, `C6012` is preferred over `J6012`. If only `J6012` exists, it is retained; if only `C6012` exists, it is retained. This is the only exception to the J-over-C preference rule.

`J4017-C-2608_20260831.xer` means project J4017, Contract programme, update 2608. Project prefix and programme type are independent. J Contract must not suppress C Target.

Only exact `C<digits>` and `J<digits>` forms are aliases. Preserve leading zeroes: `C04017` and `J04017` match each other, not `C4017`. Bare `4017`, `CNZ01` and underscore-containing codes remain separate exact identities. Filename project codes are trimmed and uppercased; original filenames and snapshot IDs are retained for source joins. Registry keys retain the existing exact native lookup semantics: `dbo_project.projectno` must match the canonical code or its numeric C/J alias. Registry keys are not rewritten or merged, avoiding new duplicate metadata matches.

For example, C1046 is excluded if neither C1046 nor J1046 has a usable registry name. C4018B requires a named C4018B entry: C4018 and J4018B are not aliases of it. These are lookup rules, not a hardcoded skip list. A corrected registry entry becomes eligible on the next full refresh.

## Parameters and source ownership

- `SelectedProjects`: selecting either C4017 or J4017 considers both aliases. `ALL` considers every eligible named project. An explicit selection cannot bypass the registry check; an entirely unrecognised selection returns no XER rows. This is an intentional change from exact Athena inclusion.
- `SelectedProgrammeType`: `C`, `T`, or `ALL`; preference and comparisons are independent per type.
- `ExcludedProjects`: continues to exclude the entire numeric C/J project family. It is not a way to force the C series.
- `LatestUpdateCount`: `ALL` (default) or a whole number from 1 to 999. It trims each project's Athena history to the latest baseline plus that many latest updates; see [Latest-update limit](#latest-update-limit). It does not affect CSV-routed projects.
- CSV ownership remains explicit. An active routed project excludes both aliases from Athena; J preference does not override a selected CSV bundle. The new registry gate applies to Athena-owned files. Existing CSV routing, files, headers, keys and manifest contracts are unchanged.
- No wildcard parameter or manually maintained J-project list is needed.

## Query-side prefiltering

`AthenaScopeSql` uses only read-only SELECT/CTE logic:

1. Read `filename` and `monthupdate` from `02_xer_project`; apply programme/project/exclusion/CSV filters there.
2. Derive a stable project identity (`CJ:<digits>` or `EXACT:<code>`).
3. Build a distinct set of named project identities from `dbo_project` and join the candidate file metadata to it. Duplicate registry entries cannot multiply the filename scope. This gate runs before J/C preference and baseline ranking.
4. Select the preferred code per identity and programme type with `MAX(project_code) OVER (PARTITION BY ...)` (`MIN` for `CJ:6012`). Each CJ family contains only its C/J aliases, so `MAX` selects J without a ranking window; each exact identity has one code. `preferred_projects` exposes the result for the audit only.
5. Remove the losing C history before parsing baseline tags and ranking baselines. Preserve full tags such as `BL1-A`, including when project codes contain underscores. `ranked_baselines` ranks the baselines and `anchored_files` carries the winner's filename and date on every row (window `MAX`, not a join), so `window_files` holds the latest baseline and the updates after it.
6. When `LatestUpdateCount` is a number, `ranked_updates` ranks the dated updates in that window (`DENSE_RANK` on each file's `MAX(monthupdate)`) and the scope keeps only the baseline plus the latest `N`; with `ALL` the whole window is kept.
7. Produce `scoped_files`, the whole window with each file flagged `is_kept`, and from it the distinct `kept_filenames` scope. Ten XER consumers join their source tables against `kept_filenames` before their downstream transformations. TASK joins `scoped_files` instead, so its cross-update comparisons see the whole window, and its final `SELECT` keeps only `is_kept` rows. TASK also reuses its parsed metadata instead of parsing filenames for every activity.

No views, tables, CTAS, staging writes, database configuration or permission changes are required. There is no local download of all fact tables followed by a C/J filter.

**Keep every CTE in the scope chain to a single reference.** Athena (Trino) inlines each CTE reference rather than materialising it, and TASK reuses its own CTEs so heavily that it expands this scope about 30 times. Steps 4–6 therefore use window functions rather than self-joins: each metadata table is read once per scope copy, which puts 30 `02_xer_project` scans in the TASK plan. The first `LatestUpdateCount` version referenced `window_files` twice. That doubled TASK to 240 scans, from the 120 it had when the Service refresh last worked, and the full-portfolio Service refresh then failed immediately with `Query exhausted resources at this scale factor`. `ScopePlanTests` in `scripts/test_prefilter.py` guards these counts.

Each native table query executes independently. Neither a shared M expression nor a SQL CTE guarantees one evaluation across an entire refresh. Do not add a large `Table.Buffer`/`Binary.Buffer` or claim cross-query caching. Athena's optimiser decides physical execution order. This design reduces the eligible rows and avoids unnecessary parsing in the activity query; actual scan-byte/time savings depend on source format, partitions and plans and require measurement.

The registry gate excludes rejected XER rows inside SQL; it does not guarantee that Athena scans no underlying files or makes no source request for an empty result. No new model-level project filter is used to hide already imported invalid rows. Project metadata names are trimmed and blank names become null consistently in `dbo_project` and TASK, allowing a usable C name to provide the existing fallback when the J name is blank. In the current working tree, `dbo_project.tmdl` additionally scopes loaded registry rows with `WHERE REGEXP_LIKE("projectno", '^[CJ]')`, and `dbo_userpermission.tmdl` reads `prod_projectcontrols_linkedsitereports."dbo_userpermission_anz"` filtered to `WHERE u.projectno IS NULL OR REGEXP_LIKE(u.projectno, '^[CJ]')` (preserving null-`projectno` rows for All/State grants while scoping project-specific grants to `C`/`J` codes). Registry keys, IDs, and role logic remain unchanged.

References: [AWS query optimisation](https://docs.aws.amazon.com/athena/latest/ug/performance-tuning-query-optimization-techniques.html), [Power Query multiple evaluations](https://learn.microsoft.com/en-us/power-query/multiple-queries).

## Latest-update limit

`LatestUpdateCount` defaults conceptually to `ALL`, which keeps the whole window described above (local Desktop dev currently holds `"3"`; the Power BI Service runs `"8"`). A whole number `N` from 1 to 999 keeps, for each project identity and programme type, the latest (anchor) baseline plus the `N` latest updates after it. Anything else (blank, `0`, decimals, text other than `ALL`) stops the refresh with `LatestUpdateCount must be ALL or a whole number from 1 to 999.`

- **Shorter histories.** The count is applied to each project and programme type on its own. With `N = 5`, a project that has a baseline and 3 updates loads the baseline and 3 updates, and no error is raised.
- **Ranking.** Updates are ranked by `02_xer_project.monthupdate`, newest first, using each file's latest metadata date. Files with the same date count as one update and are kept together, as they are today.
- **What is dropped.** Updates on or before the anchor are outside the window, so they never count towards `N`. Under a number, undated files and non-anchor baselines are also dropped, because they cannot be ranked; `ALL` still keeps them. A project with no baseline keeps its `N` latest updates.
- **TASK comparisons use the whole window.** TASK reads `scoped_files`, computes every cross-update column over the whole baseline window and returns only the kept files, so each loaded row equals the row an `ALL` refresh would load (`UpdateLimitTests` asserts this). That covers `Finish_Variance_Previous_Month`, `Start_Variance_Previous_Month`, `Previous Month Start/Finish`, the *Last Period* flags, `Adjusted Baseline *` and the baseline's reporting `update_date`. Before October 2026 TASK read only the kept files, so the oldest loaded update compared against the baseline and tasks added before the oldest kept update took their adjusted baseline from it. TASK's Athena work therefore matches an `ALL` load; the other ten tables read only the kept files.
- **What still reflects only the loaded window.** Model-side logic sees only loaded rows: for a project with no baseline, `04 XER_BASELINE` uses the oldest loaded update, and DAX that looks back across loaded updates (for example `Activity Completion[PreviousDataDate]` and the trend-by-update measures) starts at the oldest loaded update.
- **Report history is shortened.** `CurrentDate` and `UpdateHistory` list only the loaded months, so trend visuals start at the baseline and the first loaded update.
- **Service setting.** The Power BI Service runs `LatestUpdateCount = 8` so the full-portfolio model fits the Pro 1 GB semantic-model limit; an uncapped load measured 1.8 GB. Measured in the Service on 2026-10-25 with `SelectedProjects = ALL` and Contract: `12` updates produced 164.8 M VertiPaq rows and a 1,110,327,473-byte model, 3.4% over the 1,073,741,824-byte limit, so the commit failed; `8` produced 140.6 M rows and refreshed in 18.1 min (peak memory 5.6 GiB, M engine 0.16 GiB). At 8 the model is estimated at about 88% of the limit, so raise the cap only after a further memory reduction.
- **Scope.** The limit applies only to Athena-owned projects. CSV-routed projects always load every snapshot in their selected bundle, and `XER CSV Refresh Audit` is unchanged.
- **Diagnosis.** `AthenaProgrammeSelectionAudit` labels the trimmed files `OUTSIDE_UPDATE_LIMIT`.

## Baseline reporting-date calculation

TASK assigns each baseline row a calculated reporting `update_date`. Starting at the row's filled month-end date, it searches backwards for the nearest month-end not occupied by a nonbaseline update for the same project and programme type. The search includes the original month and 240 earlier months. This reporting date does not change the source activity start/finish dates or write to Athena.

The query now performs this search for each distinct `(project_group_key, programme_type, update_date_filled)` baseline date, then joins the one-row result back to the activities. Dates come from TASK, preserving different dates within one filename. It generates candidate months only for dated baseline groups; nonbaseline rows retain their filled date. `MAX` of the unoccupied candidate dates gives the nearest available month, replacing the old per-activity ranking and its temporary global `task_row_id` sort.

Null baseline dates remain null. If all 241 months are occupied, the result remains null. Duplicate activity rows and project-metadata join multiplicity are preserved. Project/programme separation, J/C preference, baseline selection, activity dates, downstream calculations and the exported SQL columns are unchanged.

For 10,000 baseline activities sharing one project/programme/date, the candidate search is 241 rows instead of 2,410,000; all 10,000 activities remain in the output. This is a reduction in a logical SQL intermediate, not a measured speed-up or an Athena materialisation guarantee. It primarily targets Athena execution work; the final Power BI model size is unchanged. Measure Service/gateway peak memory and refresh duration separately.

## Comparison and model consistency

- TASK SQL groups history by stable project identity and programme type rather than project display name.
- A hidden `ProgrammeType` is derived after Athena/CSV combination. Baseline selection and baseline-resource matches include it, avoiding Contract/Target mixing under `ALL`.
- PROJECT and WBS carry the same hidden canonical `ProjectKey`. Project_Dimension contains one row per project family even when J Contract and C Target both load. It chooses J as the representative when J survives for any type; otherwise it retains C. Existing metadata fallbacks are retained, and alias substitution is limited to numeric C/J codes.
- Original task/project/WBS/resource snapshot keys stay unchanged. Existing relationship IDs and RLS grant logic remain unchanged.

## Selection diagnostic

`AthenaProgrammeSelectionAudit` is a load-disabled shared expression. Preview it in Power Query to inspect candidate filenames, project identity, programme type, metadata date, preferred code and reason:

- `KEPT`: included in the selected history window.
- `NO_NAMED_PROJECT_MATCH`: no named registry entry matches this canonical code or its recognised numeric C/J alias. The preferred project code is null because preference is not evaluated for this family.
- `J_HISTORY_PREFERRED`: excluded because this project's programme type has a J series.
- `C_HISTORY_PREFERRED`: excluded because project 6012's programme type has a preferred C series.
- `OUTSIDE_UPDATE_LIMIT`: inside the baseline/history window, but removed because `LatestUpdateCount` keeps only the latest `N` updates (or because it is undated or a non-anchor baseline under a number).
- `OUTSIDE_BASELINE_WINDOW`: belongs to the winning code but is outside the existing baseline/history window.

The audit only sees candidates surviving the parameter filters, exclusions and CSV ownership. It includes candidates rejected by the named-project gate so their original filenames remain reviewable. It does not infer records absent from the queried metadata or grant project access. Previewing it issues a metadata query; it is not a new loaded model table.

## Validation and rollout

Automated checks: execute the extracted SQL on synthetic fixtures (Trino syntax translated to DuckDB), parse all TMDL and M, verify model relationships and preserve existing lineage IDs, check JSON and run `git diff --check`. SQL translation does not prove live Athena connector behaviour; syntax parsing does not execute M/DAX.

Run the SQL fixtures from the report repository with `python -m pip install -r scripts/requirements-prefilter.txt`, then `python scripts/test_prefilter.py`. The harness extracts SQL from the current TMDL; only parameter-to-predicate helpers are mirrored in Python. It supports `--definition` for an alternate model. The fixtures cover named-registry eligibility across all eleven native source consumers, including `11_xer_calendar_detailed`, missing/blank names, exact codes, alias fallback, audit reasons, whole-history preference, scope/ownership, baseline selection, original filenames, activity comparison isolation and baseline reporting-date equivalence against the former per-activity SQL. Boundary cases include occupied months, null dates, duplicate rows, differing dates within one filename and exhaustion of the 240-month search. `UpdateLimitTests` covers `LatestUpdateCount`: the latest-`N` trim, histories shorter than `N`, per-project and per-programme-type isolation, pre-anchor updates, projects without a baseline, undated files, same-date files, files with several metadata rows, invalid values, all eleven consumers, TASK previous-month values within the loaded window, and the `OUTSIDE_UPDATE_LIMIT` audit reason. Runtime M/DAX and performance checks remain manual.

After external edits, reopen the PBIP in Power BI Desktop before refreshing. Do not save an older open model over the edited files.

1. Preview the metadata audit for 4017, a confirmed C-only project, both programme types, a J series with missing C-era history, and the suspected miscoded C1046/C4018B files. Confirm named-registry eligibility, the preferred code and excluded filenames with the project owner. Check that rejected projects contribute no XER rows after a full refresh.
2. Run Athena-only full refresh for `C`, `T`, then `ALL`. Confirm TASK baseline/previous values, baseline-resource totals, and no duplicate dimension keys. Inspect a mixed J-Contract/C-Target project to verify both programme types remain isolated under one `Project_Dimension` row.
3. Repeat with an active CSV-owned project. Confirm all eleven XER tables have consistent source ownership and keys.
4. Use View as for C-granted/J-selected, J-granted/C-fallback, state/company/global and no-access cases. Representative metadata for a combined family comes from loaded J when available.
5. Inspect actual Athena requests and EXPLAIN plans; compare retained row counts, scanned bytes and execution time. No performance percentage is asserted without these measurements.
6. Verify Service refresh with its actual parameter values and gateway credentials before publishing this as validated behaviour.
7. Refresh with `LatestUpdateCount = 3`. Preview the audit, check that `CurrentDate` lists each project's baseline plus its latest 3 months, and check that a project with fewer updates still loads all of them. Then set `ALL` and confirm the row counts match the previous refresh.

Rollback is the pre-change versions of the changed report files, preserving any unrelated local edits. No database rollback is needed.
