# Resource Playground

> **Page merge (23 October 2026)**: the Playground is the **Simulator** and **Compare** views of the **Resources** page (`4c53a34bba9dcc7f3e8c`, 58 visuals). The former Resources page became its **Histogram** view (the saved view), switched by header view buttons; `scripts/resource_playground/merge_resources_page.py` owns the switch.

The **Resource Playground** forms the **Simulator** and **Compare** views on the **Resources** page (`4c53a34bba9dcc7f3e8c`). It distributes a hypothetical quantity using the selected version of `11 XER_CALENDAR_DETAILED`. The existing Histogram calculations are unchanged (four card-display wrapper measures `Actual Quantity Card`, `Remaining Quantity Card`, `Total Quantity Card`, and `Total Baseline Quantity Card` were added in `Resources.tmdl` so cards show `0` rather than `(Blank)`). This is a planning estimate, not a P6 scheduling or resource-levelling calculation.

## Using the page

1. Select the **Project** and **Monthly update**. These controls share the same context as the other report pages. Choose a calendar from that project and update; only its name is displayed.
2. Enter a quantity, quantity multiplier, unit and start date. Dates use exact **DD-MM-YYYY** text. Start on or after the selected update's **data date** (`Scenario Anchor Date`, falling back to `TODAY()` only when no single project/update is selected); there is no fixed twelve-month cap. The page displays the full available date range, currently through **31-12-2036**.
3. In **Find finish date**, enter production per working day or working hour and optionally enable a daily quantity limit.
4. In **Meet target date**, enter the inclusive target date. The page calculates the required daily rate, or the required hourly rate with no daily cap. Hourly target solving with a daily cap is explicitly unavailable in this version.
5. Compare period quantities and cumulative quantity by **Week** or **Month**. Month is the default. The separate daily audit shows calendar hours, available capacity, allocated quantity and quantity remaining.

The finish card reports a day, not a time within a shift. A partial final day receives only the remaining quantity. **Per working day** assigns the same quantity to every positive-hour working date; use **Per working hour** when shorter shifts must reduce production. Units are labels; no implicit labour-hour, currency or material conversion is performed.

## Comparing calendars

Use **Simulator** and **Compare** on the same page (`Histogram` | `Simulator` | `Compare`). Both views retain the shared quantity, unit, dates, rate, production basis, daily cap, Project and Monthly update. The view buttons change visibility only; they do not restore saved input values.

In Compare, clear **Calendars to compare** to include every available calendar in the selected project/update, or select a subset. Each calendar receives the **full scenario quantity independently**. The clustered columns show that calendar's allocation by the existing Week/Month selection; columns across calendars are alternatives and must not be summed as one resource demand. The original Simulator calendar selection does not restrict comparison calculations.

The results table shows each calendar's required rate, remaining quantity at the target and a bounded validation message. Invalid calendars remain visible with their own explanation while valid calendars continue to calculate. Select one results-table row to inspect its finish and full status in the two cards. Selecting a calendar in the slicer alone does not run the finish solver, and results-table selection does not filter the comparison chart. Clear the row selection to clear completion inspection.

**Reset scenario** also clears the comparison selection and inspected row. It preserves Project, State, Monthly update and the current Histogram/Simulator/Compare view. Duplicate calendar names receive an ID or source qualifier. If an original name also matches a generated label, an additional uniqueness check resolves the collision; unusually conflicting contexts receive a numbered suffix. Calendar identities, not display names, drive the calculation.

If the daily cap makes a target infeasible, the page shows the required rate and the attainable forecast under the cap. Known allocation is retained when later calendar data becomes unresolved. Remaining quantity at the last known date can therefore refer to a date earlier than the planning horizon. An explicitly invalid start or target blocks the scenario and displays a validation message.

## Inputs and bounds

Native Power BI Input slicers filter disconnected numeric columns. They do not supply unrestricted scalar values or write back to a model. Values are exact within these explicit domains; unmatched or ambiguous entries produce a validation message rather than a rounded selection.

| Input | Supported values |
|---|---|
| Quantity entry | Whole numbers from 0 to 100,000 |
| Quantity multiplier | 0.01, 0.1, 1, 1,000 or 1,000,000 |
| Rate | 0 to 10,000 in increments of 0.1 |
| Daily quantity limit | 0 to 10,000 in increments of 0.1 |
| Start and target | Selected update's data date (`Scenario Anchor Date`) through the last date in the shared `Scenario Date` axis, inclusive; exact DD-MM-YYYY entry |
| Chart | Week or Month; Month by default |
| Daily audit | Known dates in the permitted window, ending at completion or unresolved availability |

For example, quantity `1050` with multiplier `1` means 1,050 units; `12345` with multiplier `0.01` means 123.45 units. The supported domains do not represent every possible decimal at every magnitude. The evaluated quantity and assumptions appear on the page.

**Reset scenario** restores the sample: quantity 1,050, rate 120 per working day, daily limit 100, unit m³, monthly chart; the calendar and dates clear. Completely cleared inputs use quantity 1,000, multiplier 1, rate 100, no limit, per working day, items, start at the data date (`Scenario Anchor Date`) and no assumed target date (`BLANK()`). When no target date is set, target-dependent metrics (`Required production`, `Quantity by target`, `Remaining at target` in Simulator view, and `Required rate` / `Remaining at target` in Compare view) remain blank (`"—"` on cards), while `"Find finish date"` calculations proceed without assuming a target and `"Meet target date"` prompts for a target date. Result cards bind `* Display` text wrapper measures so unavailable states render `"—"` rather than `(Blank)`. A filtered input with no match never receives a default. Reset affects only the 14 scenario/comparison target visuals; it preserves Project, State, Monthly update and report filters.

## Calendar calculation and storage

Table 11 is consumed in its existing grain: seven undated `Standard` weekday rules and sparse dated exceptions. A dated exception replaces that date's ordinary weekday hours. The model does not store or calculate a calendar-by-date cross join.

For an inclusive interval from start to endpoint, a weekday's occurrence count is its complete-week count plus its occurrence in the final partial week. Interval capacity is:

```text
sum over 7 weekdays (occurrences × daily capacity from standard hours)
+ sum over dated exceptions (replacement daily capacity − ordinary daily capacity)
```

Daily capacity is rate for a positive-hour working day, or rate × hours for hourly production. The optional cap applies to each daily capacity before summation. Allocation through an endpoint is the lesser of quantity and known capacity. A period uses two allocation endpoints. Non-contiguous visible periods are summed without filling their gaps; explicitly sparse date selections are evaluated only for those selected dates.

The finish solver checks month boundaries, including the final partial month of known coverage, then checks at most 31 dates in the first qualifying month. It is not called for every chart point or daily row. The completion comparison allows only `max(1e-8, quantity × 1e-14)` floating-point tolerance; raw daily capacities are not rounded.

Exact numeric input selection uses fixed-decimal columns. Quantity and production arithmetic then explicitly use double precision so calculated target rates are not truncated to four decimal places. Two chart display measures and five daily-detail display measures share a generator template that calculates the selected rate, seven weekday capacities and sparse exception corrections once per bucket, reusing them for its required endpoints. This avoids repeatedly expanding the target-rate calculation through nested measures or visual filters. They preserve the underlying allocation and cumulative measures used by totals and target comparisons. Choose one display period; an empty or ambiguous period selection shows a prompt and does not run the chart calculation. The daily table remains independent of that period selection.

The daily table shows known dates through completion within the available date range, including its final date. No fixed one-year or 365-row restriction is used. Unknown dates have blank numeric results and are omitted; the scenario status identifies the first unknown date. No unknown hours or capacity are changed to zero.

Storage added by the playground is independent of project or update counts except for the calendar selector:

- One shared date axis, plus two disconnected date-input projections: roughly 4,383 dates each.
- Three bounded numeric-input tables: 300,003 rows in total across the whole model, independent of calendars.
- Two calendar selectors (`Scenario Calendar` and `Scenario Comparison Calendar`) with one row per `ProjectKey`, scoped calendar key and source tuple.
- Small option tables, one native axis field parameter, and a measure table (`Resource Scenario Measures`, 56 measures: 48 `Scenario *` + 8 `Comparison *`). Ten fixture-only measures (daily hours/capacity/remaining, period/bucket/boundary/cumulative quantity, the two row predicates and `Comparison Selection Summary`) live in `scripts/resource_playground/audit_measures.json` and are added only to fixture databases.

Both selectors have direct, one-way relationships from `Project_Dimension` and `CurrentDate`. They inherit the existing Project Access role through the project relationship. Their hidden Report Update Date is resolved from the existing Task source-to-UpdateDate mapping, not from the calendar's source date or a guessed month end. A compact grouping is built before source-key parsing, and calendars unused by tasks remain available when their source snapshot is mapped. Missing or conflicting mappings remain unresolved. Measures apply the selected project/key/source tuple to table 11 with `KEEPFILTERS` and `TREATAS`.

Calendar names may repeat across projects and updates; the shared context resolves those versions. Names repeated inside one project/update are disambiguated with their native ID and, only when needed, source identity. An unresolved or ambiguous identity still blocks calculation instead of choosing an arbitrary calendar. RLS must still be checked with **View as** and a restricted Service account before release.

The physical shared date tables run from the beginning of the previous year through the end of the refresh year plus ten. Measures calculate `Scenario Anchor Date` (the selected update's data date, falling back to `TODAY()` when no single project/update is selected) for the lower bound and use the full, unfiltered shared date-axis maximum for the upper bound. A Week, Month or sparse-date selection cannot shorten that bound. Longer scenarios add query work without multiplying calendar rows by projects or updates. A scenario that cannot finish within the available range reports the unallocated quantity; it never invents a finish beyond that range.

Invalid or duplicate weekday rules, unresolved undated markers and ambiguous calendar identities block calculation. The first invalid or duplicated dated exception limits verified coverage. Dates after a proven completion retain the completed quantity even when later availability is unknown. Future holidays are only those contained in the selected source calendar; none are inferred.

## Files and regeneration

The 14 `Scenario ...` tables and the `Resource Scenario Measures` measure carrier (56 measures) are registered in the semantic model. Report page ID is `4c53a34bba9dcc7f3e8c` (`Resources`, 58 visuals combining the Histogram, Simulator and Compare views); reset bookmark ID is `e899bf3a9c2d243f33bf` (14 target visuals). Existing Histogram visuals are unchanged.

The source generators under `scripts/resource_playground/` are:

- `generate_scaffold.py`: disconnected input tables, calendar selector, field parameter, table registration and selector relationship.
- `generate_measures.py`: scenario measures, with shared generation of the weekday/exception interval kernels.
- `generate_page.py`: the native page draft and reset bookmark; `merge_resources_page.py`: the Histogram / Simulator / Compare switch. The one-off comparison patch (`patch_comparison_page.py`) was retired in October 2026; git history keeps it.

Keep generators and deployed files together when changing this feature. Once production files exist, generators require an explicit `--output-dir` for review drafts and refuse to overwrite the deployed feature. Compare the draft expressions using TOM, then apply targeted changes that preserve Desktop's metadata, lineage tags and visual IDs.

Key native `textSlicer` control details (verified against Power BI Desktop `2.157.1354.0`):

- Plain numeric input compiles to an equality filter; the DAX engine separately rejects selections that do not resolve to a single supported value.
- Date controls use `Filter_Is_Any` exact string equality against `dd-MM-yyyy` `Date Input` rows (it does not parse regional dates; changing a date format string alone does not affect typed entry).
- `selectedValues` serialises as `kind: "ExprList"` with `exprs`; legacy card wrapping uses `wordWrap.show` (not `labels.wordWrap`).

## Current contract and verification

- **Model**: 14 `Scenario *` tables plus `Resource Scenario Measures` with **56 measures** (`48` `Scenario *` + `8` `Comparison *`), anchored on `Scenario Anchor Date` (`MAX('01 XER_TASK'[data_date])` for a single selected project/update, falling back to `TODAY()` otherwise) and returning `"—"` via the 9 `* Display` card wrappers when unavailable. Ten fixture-only audit measures live in `scripts/resource_playground/audit_measures.json` (added to synthetic fixtures via `FixtureAuditMeasures.ps1`).
- **RLS diamond guard**: Every measure reading `Scenario Calendar` or `Scenario Comparison Calendar` applies `CROSSFILTER('01 XER_TASK'[UpdateDate], 'CurrentDate'[UpdateDate], OneWay)` so RLS evaluation under `Project Access` never creates a second active join path to `Project_Dimension`.
- **Report**: `Resources` (`4c53a34bba9dcc7f3e8c`, **58 visuals**), with 3 display-only view bookmarks (`Histogram` `11900b03b65f2acadf0c`, `Simulator` `3fc3d41f00865b324fc4`, `Compare` `e1c605698b0ada439b54`) targeting the same 43 toggled visuals (`applyOnlyToTargetVisuals`, `suppressData`, `suppressActiveSection`), `NoFilter` both ways between Histogram and Simulator/Compare visuals, and a 14-target Reset bookmark (`e899bf3a9c2d243f33bf`).
- **Comparison fixture guide**: See [test_COMPARISON_README.md](scripts/resource_playground/test_COMPARISON_README.md). Earlier September/October session logs are retained in Git history.

Repeat the offline checks from the repository root:

```powershell
python scripts/resource_playground/merge_resources_page.py --check
python scripts/resource_playground/verify_rule_calculations.py
python scripts/resource_playground/verify_integration.py
python scripts/resource_playground/verify_comparison_integration.py
git diff --check
```

`verify_integration.py` and `verify_comparison_integration.py` require local .NET 8 `Microsoft.AnalysisServices` TOM assemblies in the NuGet cache. Runtime validation commands are documented alongside the scripts in `scripts/resource_playground/`. The arithmetic and merge checks use the Python standard library and do not contact any data source.
