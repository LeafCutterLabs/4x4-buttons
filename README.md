# 4×4 Silicone Button Pad (RP2040 Pico + RGB + Haptics)

Single-sided (bottom-assembled) `100 × 100 mm` 2-layer KiCad 10 PCB for the SparkFun 4×4 translucent silicone button pad (`COM-07835`), powered by an official **Raspberry Pi Pico (Micro-USB)** with per-button reverse-mount addressable RGB LEDs (**`SK6812MINI-E`**) and an onboard **`DRV2605LDGSR`** I2C haptic motor driver for an **`0619AAC`** X-axis LRA.

![Top view](hardware/4x4_pico_haptic/cam/render_top.png)
![Bottom view mirrored](hardware/4x4_pico_haptic/cam/render_bottom.png)

## Key Specifications

- **Board size:** `100.0 × 100.0 mm`, `1.0 mm` corner radius, 2-layer, `1.6 mm`, **ENIG finish**
- **Assembly:** Single-sided bottom assembly (JLCPCB Standard PCBA — 8 BOM lines, 41 bottom placements); top side has 0 SMD parts so the silicone pad sits flush
- **Mounting:** 7× plated M3 perimeter holes (`Ø 3.2 mm` drill, `2.5 mm` inset: 4 corners + top center + bottom center + right center opposite USB) + 16× `Ø 3.2 mm` NPTH silicone locating nub holes
- **Buttons:** 16× direct GPIO active-low inputs (internal pull-ups, full NKRO, zero diodes) with `ID 7.6 mm / OD 10.8 mm` ENIG interdigitated contact rings
- **LEDs:** 16× reverse-mount `SK6812MINI-E` (`C5149201`) in serpentine order (`1–4`, `8–5`, `9–12`, `16–13`) driven from `VBUS` (`+5V`) via a `2N7002` 3.3 V→5 V level shifter; matching `1`–`16` silkscreen labels on top and bottom
- **Haptics:** TI `DRV2605LDGSR` (`C527464`) on `I2C1` (`0x5A`, `3V3` supply, `EN` tied high) with solder pads and VHB bonding outline for a `0619AAC` X-axis LRA
- **Verification:** KiCad 10 ERC **0 violations**, DRC **0 errors / 0 warnings / 0 unconnected / 0 schematic parity issues**

## Pinout (Raspberry Pi Pico)

| Function | Pico GPIO (Pin) |
| --- | --- |
| **Buttons 1–4** (Row 0, L→R) | `GP0` (1), `GP2` (4), `GP8` (11), `GP10` (14) |
| **Buttons 8–5** (Row 1, L→R) | `GP1` (2), `GP3` (5), `GP9` (12), `GP11` (15) |
| **Buttons 9–12** (Row 2, L→R) | `GP28` (34), `GP26` (31), `GP21` (27), `GP19` (25) |
| **Buttons 16–13** (Row 3, L→R) | `GP27` (32), `GP22` (29), `GP20` (26), `GP18` (24) |
| **DRV2605LDGSR I2C1 (`0x5A`)** | `GP14` (19) = `SDA`, `GP15` (20) = `SCL` |
| **SK6812MINI-E Data** | `GP16` (21) → `2N7002` → `LED1`..`LED16` |

## JLCPCB Manufacturing Files

Upload from [`hardware/4x4_pico_haptic/cam/`](hardware/4x4_pico_haptic/cam/):
- `4x4_pico_haptic_gerbers.zip` (2-layer, `1.6 mm`, **ENIG**)
- `4x4_pico_haptic_JLCPCB_BOM.csv` (8 lines)
- `4x4_pico_haptic_JLCPCB_CPL.csv` (41 bottom placements, Standard PCBA)
