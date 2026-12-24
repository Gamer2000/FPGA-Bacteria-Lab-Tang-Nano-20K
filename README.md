# FPGA Bacteria Lab — Tang Nano 20K

[Русский README](README.ru.md) · [Architecture](docs/ARCHITECTURE.md) · [Testing](docs/TESTING.md) · [Examples](examples/README.md)

An experimental artificial-life world running directly in the FPGA fabric of a Tang Nano 20K. A Python/Tkinter desktop application configures, observes and records the world via USB-UART. The computer does not simulate the live hardware world.

**Desktop app: v1.7.5 · FPGA firmware: v1.7.4 BRAM · wire protocol: !167.** UI wording and help only; reprogramming is not required if the BRAM firmware is running. The application UI is currently in Russian.

## Screenshots

![Live experiment on macOS, with diffusion and predation enabled](docs/screenshots/macos-world.webp)

*Actual v1.7.5 running on a MacBook connected to a Tang Nano 20K. The paused experiment shows 20 living bacteria at step 61.*

[View the complete bilingual screenshot gallery](docs/SCREENSHOTS.md) — experiment setup, population chart, genealogy and genetic lineages.

## What can be studied?

- A wrapping 256 × 256 world, up to 64 bacteria and 64 combined food/poison slots.
- Energy, feeding, reproduction, inherited three-bit genomes, mutations and founder lineages.
- Scalar food sensing with optional diffusion on a 16 × 16 grid.
- Four hunting policies: free-for-all, predator protection, stronger-versus-weaker and kin protection.
- Three poison policies: single-use, renewable and persistent.
- Adjustable initial population, energy, resources, two random seeds, food replenishment, crisis and experiment limit.
- Live population/resource/death graphs, organism inspection, lineage highlighting and evolution statistics.
- Repeatable batch experiments with configurable seeds.
- CSV snapshots, recording and offline playback in the same application.

## Understand the genome

Use **Гены…** to decode every code and the selected individual in live or replay mode. See [the full gene guide](docs/GENES.md).

### Map highlight

Click a living bacterium and choose **Выделять**: **По линии** (cyan, common founder), **По геному** (blue, exact same three-bit genome) or **Только особь** (only the white outline of the selected individual). Genome mode shows the number of living carriers, including the selected bacterium, and the number of founder lines when known. Available in both live view and replay. No FPGA commands are issued.

## Architecture

```mermaid
flowchart LR
  subgraph FPGA["Tang Nano 20K · Verilog"]
    W["World engine · ~10 steps/s"] --> S["Coherent snapshot"]
    U["UART command controller"] --> W
    S --> U
  end
  subgraph PC["Computer · Python / Tkinter"]
    L["Serial link"] --> V["Map · statistics · graphs"]
    V --> R["CSV recording"]
    R --> P["Offline replay"]
    V --> L
  end
  U <-->|"USB-UART · 115200 baud"| L
```

A newly prepared world waits at step zero for a Start command. An already running world continues after the host disconnects; automatic batches require a connected host. The FPGA processes slots in a hardware state machine, not 64 independent parallel processors.

## 1. Prepare the board

- Hardware: Sipeed Tang Nano 20K, GW2AR-LV18QN88C8/I7, device GW2AR-18C, 27 MHz clock.
- **Ready-to-program option:** [download the v1.7.4 BRAM bitstream ZIP](firmware/FPGA_Bacteria_Host_v1_7_4_BRAM.zip), extract the `.fs` and load it into SRAM with Gowin Programmer. See [firmware details and SHA-256](firmware/README.md). The file was supplied by the project owner; the device header and archive integrity were checked, but this exact file has not been independently tested on hardware.
- **Build from source:** open `FPGA_Bacteria_Host_v1_7_4_BRAM.gprj` in Gowin EDA. Recommended tested historical toolchain: Gowin 1.9.12 (64-bit), build 82029. An older Education build 81398 failed routing in a previous revision. Run All (synthesis and place & route); check the timing report. Load the resulting `.fs` into SRAM using Gowin Programmer.
- If the working v1.7.4 BRAM bitstream is already running, do not reprogram just for the v1.7.5 UI update.

## 2. Run the application

Install Python 3 with Tkinter, venv and pip. The bundled pySerial 3.5 wheel enables offline dependency installation.

| Platform | From the extracted project directory |
|---|---|
| Windows | Double-click `START.bat` |
| macOS (including M1) | Run `bash START.command` in Terminal |

The first launch creates a local virtual environment. Select the board's serial port in the application and click **Подключить** (Connect). If there is no reply, check the selected port and firmware version, close other serial tools and read the connection diagnostics.

## 3. Run an experiment

1. Choose a preset or edit the world parameters in the right-hand panel.
2. Click **Подготовить мир (шаг 0)** (Prepare world). This replaces the existing world; save any experiment that is still needed first.
3. Click **Пуск** (Start). **Пауза** pauses the simulation; **Продолжить** resumes it.
4. Use **Запись CSV** to record observations, **Графики** for charts and **Эволюция** for genetic lines, genome distributions and observed population stability.
5. Optionally use **Исследования** to run automatic batches and save their summaries.
6. Use **Как пользоваться…** and the **?** buttons for diagrams and explanations of the selected rules.

To reconnect to an existing experiment, connect without preparing or resetting the world.

### No FPGA available?

Launch the application and choose **Просмотр CSV…** (View CSV). Open `examples/rtl_kinship.csv` (two simulated RTL snapshots) or `tests/demo_replay.csv` (older software-model recording). See [example provenance](examples/README.md). Replay does not synthesize missing steps or run the live FPGA model.

## Source layout

| Path | Contents |
|---|---|
| `fpga/` | Verilog, board constraints and clock constraint |
| `pc/` | Desktop UI, serial protocol, CSV playback, analysis |
| `tests/` | Integer reference model, regression tests, RTL/UART benches and fixtures |
| `examples/` | Reproducible, explicitly labelled simulated example data |
| `docs/` | Architecture, protocol, instructions and validation |
| `START.bat`, `START.command` | Windows and macOS launchers |

## Status and limitations

The unchanged v1.7.4 BRAM RTL was successfully routed in the user's Gowin 1.9.12 environment. The report showed 11,080 logic resources (54%), 6,810 CLS (66%), four BSRAM blocks and no setup/hold violations at 27 MHz; Fmax 31.302 MHz. Three sampled CSV intervals are consistent with about 2 h 52 min of operation and 103,230 steps. They are not a continuous three-hour recording. Earlier RTL fixtures are checked against the integer reference model. All 60 automated Python regression tests passed for v1.7.5. The Python interface still needs a Windows/macOS visual check. See [checklist](docs/RELEASE_CHECKLIST_RU.md).

This is a discrete toy model, not a simulator of actual biological organisms. Host frames sample the running world; they do not capture every encounter or mutation event. The population ceiling and limited counters constrain long experiments.

## License

This project's original Verilog, Python, tests and documentation are licensed under the [MIT License](LICENSE), Copyright (c) 2026 Andrey Bobylev.

The bundled third-party pySerial wheel retains its own [license](wheels/pyserial-LICENSE.txt). Gowin EDA and other vendor tools are not included and are not licensed by this project.
