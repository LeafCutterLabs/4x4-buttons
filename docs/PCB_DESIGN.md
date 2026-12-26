# PCB design and review guide

Working checklist. A clean design rule check (DRC) alone cannot establish readiness to order. Verify limits against the selected parts, manufacturing process and project requirements.

## How to use this guide

1. Identify the board revision, design stage, intended operating conditions, and fabrication and assembly constraints. Record unknowns that affect the review.
2. Before making a design choice, read the applicable checks below. Follow each source's conditions and distinguish requirements from recommendations.
3. After editing, rerun affected checks. Record results against the board revision in the project's review notes. Keep board-specific results out of this reusable guide.
4. Report failures, unresolved questions and checks skipped. If sources disagree, cite both and explain which conditions differ. Leave the decision open when applicability is unclear.

## Checks by design stage

| Stage | Check IDs |
| --- | --- |
| Requirements and part selection | PCB-001, PCB-002, PCB-003, PCB-012, PCB-013 |
| Schematic and footprint review | PCB-001, PCB-002, PCB-003, PCB-004, PCB-006, PCB-009, PCB-013 |
| Stackup and placement | PCB-002, PCB-003, PCB-004, PCB-006, PCB-007, PCB-009, PCB-010, PCB-012 |
| Routing and copper pours | PCB-005, PCB-008, PCB-009, PCB-010, PCB-011, PCB-012, PCB-013 |
| Fabrication, assembly and test | PCB-002, PCB-003, PCB-004, PCB-005, PCB-006, PCB-007, PCB-008, PCB-010, PCB-012 |
| Final verification and release files | Reconcile all applicable results for the release revision, then run PCB-014 |

## Pre-order checks

All checks below are recommendations from S01. Each section number refers to the corresponding question in that article. The evidence column describes what to record for a pass. Mark missing inputs or pending measurements as Unverified.

| Check and source | When and what to inspect | Evidence and follow-up |
| --- | --- | --- |
| PCB-001 · S01 §1 | Before placement, group ICs by function and evaluate integrated alternatives. | Compare availability, cost at build quantity, performance and shared failure modes. Document the decision, especially where protection channels would lose independence. |
| PCB-002 · S01 §2 | Plan probe access for each rail, critical signal and bring-up measurement. Consider isolation links where supplies need separate testing. | Map each measurement to an accessible pad, nearby ground, test conditions and expected reading. Resolve probe obstructions before routing. |
| PCB-003 · S01 §3 | For each programmable device, trace first programming, routine updates and recovery after interruption. | Document tools, pin states, reset sequence and physical access at each assembly stage. Check cable and fixture clearance with the enclosure fitted where required. Flag untested recovery steps. |
| PCB-004 · S01 §4 | For optional tuning footprints, review both empty and populated configurations. | Record the symptom, starting value, parasitic effects and combined component limits. Reconcile do-not-populate (DNP) flags with the variant BOM and exclude unfitted parts from placement exports. |
| PCB-005 · S01 §5 | Compare exported Gerbers and drill data with current fabricator limits for the ordered stackup and options. Include same-net gaps and plated slot length versus width. | Log the limit, source revision, measured worst case, units and location per feature. Correct violations, regenerate files and measure again. |
| PCB-006 · S01 §6 | Check each oriented part against the exact datasheet, footprint, visible silkscreen, placement rotation and assembler preview. Repeat for substitutions. | Verify pin 1 or polarity agrees across artifacts and marks clear pads and bodies. Prioritize damaging reversals. Request confirmation for missing preview parts. |
| PCB-007 · S01 §7 | Measure body clearance from board edges and depaneling lines using the chosen assembly process. Inspect ceramic capacitors for flex risk. | List distances and exceptions. Move vulnerable parts inward or evaluate long-axis alignment parallel to the edge. Document acceptance of unavoidable exceptions. |
| PCB-008 · S01 §8 | Inspect filled copper at soldered pads for heat loss and unequal heating across small passives. | Justify reliefs or solid connections against solderability, current and heat-flow needs. Review exposed pads and vias separately. Rebalance uneven connections and refill pours. |
| PCB-009 · S01 §9 | For each bypass capacitor, trace the complete supply and return loop, including vias. | List capacitor, served pin, routed distance and return geometry, longest loops first. Check against device layout guidance and shorten avoidable detours. |
| PCB-010 · S01 §10 | Overlay worst-case screw, washer and standoff outlines on both faces, including corners and positional tolerances. | Record minimum clearance to unintended copper and components at each hole. Resolve overlaps without relying on solder mask for isolation. Document intended chassis contacts. |
| PCB-011 · S01 §11 | After rerouting, look for overlapping tracks, parallel remnants, dead-end vias, stubs and unintended loops. | Show locations and intended function before removal. Preserve deliberate structures. After cleanup, refill pours and verify connectivity and DRC. |
| PCB-012 · S01 §12 | Before placement and after routing, assess fast-signal returns, reference changes, switching loops, edge stitching and cable filtering. | Rank electromagnetic compatibility risks and document mitigations. Specify measurements and cable configurations for unresolved risks. Layout review cannot establish compliance. |
| PCB-013 · S01 §13 | Compare rules, exclusions and net classes with the agreed baseline before changing constraints and again at release. | Record old and new values, affected nets and reasons. Seek approval before changing rules. Resolve unexplained differences and rerun DRC against the agreed settings. |
| PCB-014 · S01 §14 | Before ordering, arrange a fresh review of the schematic, layout and exports without leading with previous conclusions. | Independently check pinouts, limits, shared references, firmware fault states and fabrication geometry. Compare findings afterward, resolve blockers and turn confirmed defects into repeatable checks. Record any unavailable review. |

## Check format

Copy this block for each new check and list its ID in every relevant stage.

### PCB-NNN — Short action

- **Applies when** — Identify the circuit, component, process or operating condition.
- **Authority** — Requirement or recommendation. Cite the source ID and exact section, figure, page or timestamp.
- **Design action** — Describe what to do and why. Preserve units, tolerances and limits on applicability.
- **Verification** — Name the artifact to inspect, the method and the observable pass criterion.
- **If unsuccessful** — Describe the correction or missing information and what to recheck.

## Review record

Use one row per check and affected item. A pass needs evidence. Give a reason for N/A and identify missing evidence for an unverified check.

| Board revision | Check ID | Part, net or region | Result (Pass / Fail / Unverified / N/A) | Evidence or reason | Follow-up |
| --- | --- | --- | --- | --- | --- |

## Source register

| ID | Title and link or relative path | Author or publisher | Revision or date | Scope and limitations |
| --- | --- | --- | --- | --- |
| S01 | [14 things to ask your AI agent before you order the PCB](https://x.com/michaelskywal/status/2136121216729510228) | @michaelskywal | 2026-12-24 | Pre-build reviews of two designs. Neither had been built at publication. Example dimensions and simulations do not define acceptance limits. |
