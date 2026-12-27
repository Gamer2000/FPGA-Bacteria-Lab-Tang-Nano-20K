# Changelog

## v1.8.0 — Russian / English localization

- Complete English catalog for the desktop UI, help, charts, diagnostics and CSV playback.
- Toolbar language selector; selection persists locally. Restart required while disconnected.
- 5 localization tests (catalog coverage, preference, safe switching, byte-identical UART configuration and CSV).
- Firmware, protocol and simulation unchanged. Windows Russian/English screenshots supplied; prolonged macOS M1 operation without errors reported by the project owner. Full manual scenario coverage is not claimed.

## v1.7.5 — UI terminology only

- Rename the original control preset to «Базовый мир» (Basic world).
- Rename batch experiment launch to «Запустить серию опытов» and clarify that CSV holds one summary row per experiment.
- Clarify Seed zero, the fixed Seed mode, and UART protocol identification.
- Keep the hardware design, rules, wire protocol and recording format byte-for-byte unchanged.

## v1.7.4 BRAM — experimental routing relief

- Share body and food read address multiplexers with snapshot capture.
- Synchronous one-read/one-write RAMs for genealogy metadata and field banks.
- Wait for registered field reads; prefetch field bytes during snapshot capture.
- Preserve the !167 wire protocol, frame layout, population and model rules.
- Gowin place-and-route and physical board validation pending; not a stable release.

## v1.7.3 — Map highlighting

- Live and replay selection modes: founder lineage, exact genome, selected individual only.
- Genome group counts and distinct founder count where known; missing data is not matched.
- Separate ring colors with dynamic legend; FPGA model and UART unchanged.

## v1.7.2 — Simplified analysis

- Removed automatic comparison of batch summary files and its dedicated examples and help. Batch execution, CSV logging, playback and all live evolution views remain. Firmware and UART unchanged.

## v1.7.1 — Genome guide

- Read-only reference for all eight genomes, actual rule context, selected-cell traits and birth mutation.
- Clear distinction between genomes, mutation at birth and founder lineages.
- Bilingual detailed gene documentation. Firmware and UART unchanged.

## v1.7.0 — GitHub release candidate

- Desktop evolution dashboard: lineage population, dominance, genome distribution, birth mutation statistics and descriptive stability metrics.
- Comparison of matched, completed batch trials with identical seeds/settings except hunting mode.
- Live history and CSV playback support; no fabricated values when historical data is missing.
- Firmware remains v1.6.7 without changes.
- Release preparation adds bilingual documentation, example datasets and a repeatable regression workflow.

## Earlier milestones

- v1.6.8–v1.6.9: observation guides and host-side improvements to rule/lineage interpretation.
- v1.6.7: four hunting modes and three poison modes, configurable poison slots/replenishment, updated UART.
- v1.6.5: predator-versus-predator hunting.
- v1.6.4: integrated CSV replay.
- v1.6.3: revised diffusion sampling.
- v1.6 / v1.5: configurable world preparation, initial conditions, experiments, recording and visualisation.

For detailed historical notes and checks, consult README.txt and docs/ORIGINAL_README_RU.md. These entries are a summary rather than a reconstruction of every intermediate revision.
