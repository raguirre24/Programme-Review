---
name: powerbi-performance
description: Diagnose and fix slow Power BI reports, slow refreshes, and oversized models using Performance Analyzer, DAX Studio, VertiPaq Analyzer, and Query Diagnostics. Use this skill whenever the user says a report, visual, refresh, or model is slow, too big, timing out, or hitting capacity/memory limits — or asks how to profile anything in Power BI. Use it before proposing fixes — measure first, then optimise the actual bottleneck.
---

# Power BI Performance & Troubleshooting

Never optimise blind. Every performance problem lives in exactly one of four layers — identify the layer first, then apply that layer's fixes.

## Step 0: Which layer?

| Symptom | Layer | Tool |
|---|---|---|
| Report slow to interact, visuals spin | Query/DAX or visuals | Performance Analyzer → DAX Studio |
| Refresh slow or failing | Power Query / source | Query Diagnostics, gateway logs, source profiling |
| Model too big / memory errors | Storage | VertiPaq Analyzer (DAX Studio → Advanced → View Metrics) |
| Slow only in Service, fine in Desktop | Capacity/gateway/network | Capacity metrics app, gateway performance logs |

## Report/visual layer

- Performance Analyzer splits each visual into **DAX query / visual display / other**. "Other" dominating usually means too many visuals queuing — each visual is ≥1 query, and pages with 30+ visuals are slow regardless of DAX quality.
- Fixes at this layer: fewer visuals per page (consolidate cards into multi-row cards/tables), avoid top-N via visual-level filters on huge dimensions, reduce slicers (each slicer queries), turn off unnecessary interactions between visuals, and prefer buttons/bookmarks over always-rendered hidden visuals.
- Copy the slowest visual's query from Performance Analyzer → run in DAX Studio with **Server Timings** on.

## DAX layer (in DAX Studio)

Read server timings:
- **SE (storage engine) % high, few queries, fast**: healthy.
- **FE (formula engine) % high**: expression too complex for SE — look for iterators with measure references, ALLSELECTED nests, SWITCH over many measures inside iterators.
- **Many SE queries (hundreds) or CallbackDataID present**: per-row context transition or IF/error-handling inside an iterator pushing callbacks into SE scans. Hoist logic out of the iterator, replace `IF` inside SUMX with filtered CALCULATEs, pre-compute flags as columns.
- **Large materialisation (rows spooled ≫ rows returned)**: a table filter or crossjoin materialising the fact — replace `FILTER(Fact,...)` with column predicates; check bi-directional relationships expanding the query.
- Re-test after each single change; keep a benchmark query set.

## Model/storage layer

VertiPaq Analyzer, read in this order: total size → largest tables → largest columns → cardinality. Actions, highest yield first:
1. Drop or narrow the top offending columns (usually high-cardinality text/datetime on facts).
2. Split datetimes; strip time where unused.
3. Check dictionary vs data size — huge dictionaries mean high-cardinality strings; recode to integers upstream.
4. Verify Auto date/time is off (hidden LocalDateTables in the metrics = it's on).
5. Relationship columns: integers, matching types both sides.
6. Partitioning: incremental refresh partitions refresh less data and parallelise.

## Power Query / refresh layer

- Query Diagnostics shows where time goes per step; the "Data Source Query" events reveal actual native queries — confirm folding happened where expected.
- Common refresh killers: broken folding on large sources (full download), referenced base queries evaluating multiple times, correlated per-row source calls, combine-files over thousands of files, privacy-level partitioning splitting otherwise-foldable work.
- Refresh in the Service is more memory-constrained than Desktop: a refresh that fits locally can exceed capacity limits (whole model + new data during refresh). Incremental refresh reduces peak memory.
- Gateway: check spooling to disk, CPU during refresh windows, and stagger scheduled refreshes; gateway performance logging can be enabled for per-query timing.
- Sources billed per scan (Athena): performance work is also cost work — partition pruning and Parquet reduce both.

## Service/capacity layer

- Fabric/Premium capacity metrics app: identify interactive vs background operation load, throttling events, and which items consume Capacity Units.
- Symptoms of throttling: reports fast at 7am, slow at 10am; intermittent visual errors. Fix load (above layers) before buying capacity.
- Large semantic model storage format: enable for models >1GB needs; be aware of the download-PBIX restriction.

## Systematic method

1. Reproduce with a specific, named scenario ("Page 3, Period slicer = latest, 8s").
2. Identify the layer (table above). Capture baseline numbers.
3. Apply **one** change. Re-measure. Keep a log — performance work without a log becomes folklore.
4. Stop when the target is met; further optimisation trades maintainability for nothing.

## Quick wins checklist (safe to apply almost always)

- Auto date/time off; unused columns removed; datetimes split.
- Top N visuals limited; page visual count < ~15.
- Slicers converted to filter pane where interactivity isn't needed.
- All fact filters in CALCULATE are column predicates, not table filters.
- Incremental refresh on any fact > a few million rows with a reliable date column.
- Measure sub-expressions hoisted into variables.


## This workspace: Performance & Memory Guardrails

1. **No Materialised Calendar-by-Date Expansion (`Resources` page, Simulator view)**:
   - `11 XER_CALENDAR_DETAILED` stores only 7 undated `WEEKDAY` rows plus sparse dated `EXCEPTION` rows per calendar. `Resource Scenario Measures` computes working hours, capacities, and finish dates on the fly from weekday counts and exception deltas. Never materialise a calendar × date table in Power Query or DAX.
2. **Avoid Visual-Level Row Measure Filters on `Scenario Date`**:
   - Adding a visual-level measure filter (`Scenario Show Period Row` or `Scenario Show Daily Row`, now fixture-only measures) to the Simulator view's chart or daily table caused native queries to exceed the memory budget. Suppress out-of-window rows inside the projected display wrapper measures (`Scenario Chart Quantity`, `Scenario Chart Cumulative Quantity`, `Comparison Chart Quantity`, `Scenario Daily Display *`) and keep totals disabled on the daily detail table.
3. **Scalar Bounds for Calculated Date Tables**:
   - In `Resource Calendar.tmdl`, compute `MinDate` and `MaxDate` as scalar `VAR` values over `'15_XER_RESOURCE_DISTRIBUTION'[distribution_month]` and `'Monthly Resource Distribution Baseline'[distribution_month]`, then guard empty/header-only inputs with `HasDates = NOT ISBLANK(MinDate) && NOT ISBLANK(MaxDate) && MinDate <= MaxDate`, safe `DATE(1900, 1, 1)` fallback bounds (`SafeMinDate`/`SafeMaxDate`), and `FILTER(DISTINCT(SELECTCOLUMNS(CALENDAR(SafeMinDate, SafeMaxDate), "Month", ...)), HasDates)` — never materialise a `UNION` of fact rows to find date bounds.
   - Omit near-unique surrogate keys that have no report or relationship use (for example, `task_pred_id_key` is excluded from `06 XER_PREDECESSOR` and `06a XER_SUCCESSOR`).
4. **Portfolio Scale (`SelectedProjects = "ALL"` in Service) vs. Local Desktop Subset**:
   - Local Desktop work uses a reduced `SelectedProjects` subset, whereas the Power BI Service switches `SelectedProjects` to `"ALL"` and loads the full multi-project portfolio. Every calculated table, relationship, and DAX measure must scale across all projects without cross-project Cartesian expansion.
5. **Refresh Memory & Parallelism Targets**:
   - Target refresh wall duration: **≤ 25 minutes** (hard maximum **40 minutes**); M-engine peak memory **≤ 0.938 GiB**; total peak memory **≤ 7.5 GiB**.
   - Never add `Table.Buffer` or large-file `Binary.Buffer` to the 11 SharePoint CSV loader queries in `expressions.tmdl`.
6. **Row Iterators for Per-Activity Maths (`Calendar` page activities table)**:
   - Compute a value derived from several columns of the same activity (start, finish, data date, remaining duration, calendar) inside `MAXX('01 XER_TASK', …)` on row values. Taking `MIN`/`MAX`/`SUM`/`SELECTEDVALUE` of those columns as separate variables inside an `IF` made the engine look up each activity separately: J5068's 10,310 activities took 19 s, against 0.3 s with the row iterator and identical results. Profile one column at a time before blaming the visual or the filters.
7. **Top N Filter Pattern (`Calendar` page, Delay view)**:
   - On the Delay view (`cs21workbar000000021`, `cs22timeline00000022`), the visual `TopN(15)` filter orders by `'XER Measures'[CA Activity Stretch Ratio]` paired with the storage-engine column predicate `Calendar Delay Days > 0` (no visual-level measure filters). Keep row-local ranking inputs precomputed as calculated columns (`Finish Without Exceptions`, `Calendar Delay Days`) so KPIs and predicates stay in the storage engine.
   - Per-date measures bound their own window (BLANK outside 60 days of the remaining start) and exit before any table-11 access, so the 4,000-date `'Scenario Date'` axis stays cheap.
   - Profile per-date kernels stage by stage with query-scoped `DEFINE MEASURE` overrides and interleaved repeats (`Invoke-ReadOnlyDax.ps1`): background load on the dev machine swings single timings by 2-3x.
8. **Model Memory Budget (Power BI Pro 1 GB)**:
   - The full-portfolio Service model measured 1.8 GB uncapped and failed to commit against the 1 GB Pro limit (October 2026). The Service runs `LatestUpdateCount = 8`. Measured in the Service on 2026-10-25 with `SelectedProjects = ALL` and Contract: `12` updates produced 164.8 M VertiPaq rows and a 1,110,327,473-byte model, 3.4% over the 1,073,741,824-byte limit, so the commit failed; `8` produced 140.6 M rows and refreshed in 18.1 min (peak memory 5.6 GiB, M engine 0.16 GiB). Model size grows roughly with VertiPaq rows, so every extra update per project costs about 41 MB (4% of the limit); the goal is 700 MB or less.
   - Measure, never guess: run `pwsh -File scripts/model_size/Measure-ModelMemory.ps1` (read-only) against Desktop with the Service parameters loaded (`SelectedProjects = ALL`). It reports dictionary/data/hierarchy size and cardinality per column, rows per project, and each column's usage (report, measure, relationship, RLS, calculated table or `UNUSED`), and `-MaxModelMB 700` fails when the model is too big. Measure after saving, closing and reopening Desktop: straight after a refresh each text dictionary holds about 1 MB of working allocation (the local model read 214 MB against about 100 MB compacted), and the script warns about it.
   - Text `<filename>.<native_id>` keys are about 45% of memory and two-thirds of the model is dictionaries. Hide high-cardinality keys with `isAvailableInMdx: false` (only this report uses the model; `LOOKUPVALUE`, `RELATED`, `TREATAS` and relationships work without attribute hierarchies), except columns `PATH` reads: `03[wbs_id_key]` and `03[parent_wbs_id_key]` keep theirs, or every WBS `Level_N` column fails with "Cannot query internal supporting structures". Integer keys (hash of the full key in Athena SQL, a manifest-ordinal composite for CSV keys) are the next lever if the budget is exceeded.
   - Drop an unused source column through the contract's `ModelColumns` in `XerCsvTableContracts` (the CSV file contract stays intact for parser validation), and do not reintroduce stored copies of activity text on link tables; a measure such as `WBS Measures[Predecessor Name]` can supply a display column instead.
   - Time calculated-column rewrites with query-scoped `DEFINE COLUMN` before changing them: the `FILTER(ALL(...))` forms of `06[Is Driving Predecessor]`, `06[Predecessor_Level_2]`, `01[No Successor]` and `01[No Predecessor]` were as fast as their rewrites, while `06[Successor_Level_2]` went from 3.0 s to 1.0 s with `RELATED`.
