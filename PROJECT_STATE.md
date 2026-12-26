# Project state

**Project name**
4x4 Silicone Button Pad (RP2040 Pico + Per-Button RGB + Haptics)

**Current objective**
Design a 100x100 mm single-sided (bottom-assembled) KiCad 10 PCB for the SparkFun 4x4 silicone button pad (COM-07835) using an official Raspberry Pi Pico (Micro-USB), 16x SK6812MINI-E reverse-mount LEDs (C5149201), and a DRV2605LDGSR haptic driver (C527464) for the 0619AAC LRA, prioritizing JLCPCB inventory and Basic parts.

**Coordinator during parallel work**
Single owner (Gemini 4 Neon)

## Model preferences

| Task type | Preferred model | User's reason or comparison |
| --- | --- | --- |

## Tasks

| Task | Owner | Status | Files or scope | Done when | Work so far | Dependencies or blockers | Next action |
| --- | --- | --- | --- | --- | --- | --- | --- |

## Decisions

| Date | Decision | Reason |
| --- | --- | --- |
| 2026-12-24 | Keep PCB checks in a reusable guide with source references | Separate design guidance from board-specific results |
| 2026-12-25 | Use Direct GPIO (16 pins) instead of matrix or shift registers | Pico has 26 GPIOs; direct GPIO needs 0 diodes/ICs, gives full NKRO and best margin with carbon-pill resistance |
| 2026-12-25 | Use Official Raspberry Pi Pico (Micro-USB) castellated SMD on B.Cu | User has plenty on hand; eliminates bare RP2040/flash/crystal/LDO BOM and keeps F.Cu flat |
| 2026-12-25 | 100x100 mm single-sided bottom assembly with SK6812MINI-E (C5149201) + DRV2605LDGSR (C527464) | Matches COM-07835 footprint, uses JLCPCB inventory LEDs shining through cutouts, zero nub collisions along Y=50 mm corridor |

## Open questions

## Completed work

| Date | Task and owner | Output paths | Verification |
| --- | --- | --- | --- |
| 2026-12-25 | UI preferences, Codex | ../_Shared/ui-layout/SKILL.md, references/design.md and references/evaluations.md within the skill | Validator and preference links passed |
| 2026-12-25 | Evaluate UI critique post, Codex | ../_Shared/ui-layout/references/evaluations.md and design.md | Checked W3C guidance, skill validation, reference and table |
| 2026-12-25 | Shared UI layout skill, Codex | ../_Shared/ui-layout/SKILL.md, ../_Shared/ui-layout/references/design.md, ../_Shared/ui-layout/agents/openai.yaml | Skill validator, six source URLs, internal link, prompt and tables passed |
| 2026-12-20 | Bob setup, Codex | ~/.local/bin/bob.cmd and bob-mcp.py | Ubuntu WSL1, version 0.1.10, MCP handshake and keycap PNG verified |
| 2026-12-24 | Usage audit, Codex | docs/usage-2026-12-24.md | Checked T3 totals and official family guides |
| 2026-12-24 | Efficiency defaults, Codex | AGENTS.md, ../_Shared/AGENT_RULES.md, ../_Shared/MODEL_ROLES.md, ../_Shared/MODEL_EVALUATIONS.md | Checked tables, routing and safeguards |
| 2026-12-24 | PCB guide scaffold, Codex | docs/PCB_DESIGN.md | Verified table widths and six stage entries |
| 2026-12-24 | Integrate S01, Codex | docs/PCB_DESIGN.md | Verified 14 section mappings, stage index and table widths |
| 2026-12-25 | 4x4 Pico + Haptic KiCad 10 PCB, Gemini 4 Neon | hardware/4x4_pico_haptic/ (project, schematic, routed PCB, Gerbers ZIP, JLCPCB BOM/CPL, renders) | ERC: 0 violations; DRC: 0 errors, 0 warnings, 0 schematic parity issues, 0 failed routes (removed H1-H4 standoffs; added 7 plated M3 perimeter holes at 2.5 mm inset; 8 BOM lines / 41 placements) |
| 2026-12-25 | Neon planar primary design, Gemini 4 Neon | hardware/4x4_pico_haptic/ (promoted primary; autorouter archived in hardware/4x4_pico_haptic_autorouter/), ../_Shared/MODEL_EVALUATIONS.md | ERC: 0, DRC errors: 0, DRC warnings: 0, Unconnected: 0, Schematic parity: 0; 100x100 mm R1.0 mm corners, 7 plated M3 holes, 8 BOM lines / 41 placements |

## Next steps and handoff

Keep practitioner advice optional unless adopted by the user. Flat design without gradients and three concepts before major UI implementation are defaults. No blockers. Check future sources against these preferences.

UI layout is opt-in by shared path. Keep existing project tokens and select guidance by task. No blockers. Next use, test the relevant example against a real screen at its layout transition.

S01 recorded as recommendations from unbuilt boards. No blockers. Merge the next source against PCB-001 through PCB-014 and preserve source references.

Efficiency guidance adopted. Existing role table retained. Exact release guidance and plan deductions unverified. Next, compare similar tasks over one week.
Codex | Active | Primary PCB and CAM economic assembly review | No overlapping tasks | Verify against JLCPCB
