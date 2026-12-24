# Architecture — v1.7.4 BRAM (experimental) / firmware v1.6.7

BRAM implementation notes: [BRAM_TEST_RU.md](BRAM_TEST_RU.md). The following describes the logical model and wire protocol, not the physical RAM layout.

## FPGA datapath and control

`fpga/top.v` is the world engine, UART command controller and snapshot builder. Separate `uart_sender` and `uart_receiver` modules implement 115200 baud 8N1. The board constraints and 27 MHz clock specification live in `fpga/board.cst` and `fpga/clock.sdc`.

The model has 64 organism slots, 64 resource slots, a 256-entry scalar signal grid and a coherent snapshot buffer. Organism coordinates wrap at 256. State is held in FPGA registers/memory inferred by synthesis; this is not a soft CPU executing Python.

```mermaid
flowchart TD
  INIT["INIT → CLEAR_MAP"] --> READY["READY · wait for G / timer"]
  READY --> REFILL["Refill food / renewable poison when due"]
  REFILL --> DIFF["Optional diffusion + source injection"]
  DIFF --> MOVE["Move · scan resources and organisms"]
  MOVE --> SAMPLE["Sample signal · update energy and direction"]
  SAMPLE --> CHILD["Optional offspring in free slot"]
  CHILD --> NEXT["Next organism"]
  NEXT -->|more slots| MOVE
  NEXT --> ADV["Advance step / step limit"]
  ADV --> READY
```

This is a conceptual view of the FSM, not an exact state-transition netlist. The nominal period is 2,700,000 clock cycles (0.1 s at 27 MHz); processing and snapshot overhead add to it. A scan is sequential within each step. Newborns are not processed as active-at-start individuals in the same step. Order matters when resources or victims are contested.

### Toy ecology
- Movement: one coordinate increment/decrement per step, wrapping boundaries.
- Energy: −1 per step; an enabled ability cost adds −1 on every fourth step for specified traits. Energy saturates at 255.
- Contact: normal food adds 64 energy, poison sets energy to zero. Remains can add 32, a successful hunt adds 48 (if enabled).
- Three gene bits encode sensitivity range (32/40), turning tendency (1/8 or 1/16 at equal signal), and division threshold (200/184); the last bit also enables hunting when that rule is active.
- Offspring inherit the parent's genome with a possible one-bit change and inherit the founding lineage. The model stores parent and individual IDs; tracked birth IDs are bounded.
- With diffusion disabled, sensing uses the maximum local food signal. With diffusion enabled, a 16 × 16 field updates by integer stencil (3C+N+S+W+E)/8, with food injecting a value of 40; bacteria sample a bilinearly interpolated signal. Weaker sensitivity subtracts 8 with saturation at zero.
- Initial food count includes poison if enabled. Poison reserves the last N resource slots; ordinary replenishment never fills those slots. Renewable poison restores at most one absent reserved portion per due interval. Persistent poison is not consumed on contact.

### Hunting policies
An eligible predator can consume a live target at close range. Policy 0 allows all other individuals; 1 excludes predator-genome targets; 2 requires strictly higher attacker energy at the comparison; 3 excludes the same founder ID. The rules are not a simultaneous combat simulation.

## Snapshot and serial isolation

The model and transmitter use separate state machines on the FPGA clock. A snapshot request waits for a consistent world boundary and copies a frame before transmission. UART is request/response rather than a stream from the world loop. The reset command has priority; software checks frame length, XOR, version and ranges. The host detects extinction in snapshots and ends batch trials on extinction or their configured limit. The hardware step limit pauses the world, but reaching zero living organisms does not itself stop the FPGA timer. This architecture is intended to keep control available even after complete extinction. See [protocol](PROTOCOL.md).

## Desktop software

| File | Role |
|---|---|
| link.py | UART requests, timeout/recovery, config validation, packet decoding |
| app.py | Main Tk interface, world map, selection, CSV writes |
| lab.py | Batch experiments and metrics |
| presentation.py | Presets, rule labels and derived visual statistics |
| replay.py | CSV indexing and playback, independent of board |
| evolution.py / evolution_view.py | Population/genome/lineage history and UI |
| rule_guide.py / usage_guide.py / observations.py / hints.py | Help and observation instructions |

The live controller periodically requests frames (nominal 5 requests/s). Data for plotting and export are the sampled hardware observations, not a Python implementation of the live model. The independent Python test reference in tests/model.py is used by regression tests and simulated examples only.

## Limits

The 64-slot ceiling, counter widths, sequential encounter order, quantised signal and observation cadence are model choices. They should not be confused with real bacterial physiology or hardware benchmark results. Replay cannot reconstruct unrecorded states, and CSV does not store the field grid.
