# Reproducible validation

## Python regression suite

Run from the root (Python 3 with Tkinter available, no board required):

```sh
python -m pip install --no-index --find-links=wheels -r requirements.txt
python -m unittest discover -s tests -p "test_*.py" -v
```

Use a virtual environment. On macOS, use python3 or the launcher-created .venv/bin/python; on Windows, .venv\Scripts\python.exe. The v1.8.0 suite should report 65 tests (60 regression + 5 localization tests). Run with FPGA_BACTERIA_LANG=ru. It checks simulated UART capture decoding, serial control and recovery, ecological state against a reference, saved CSVs and replay, lineage/evolution metrics. This does not open or inspect actual desktop windows.

The v1.8.0 packaging run produced **65 tests, OK**. Localization tests verify English catalog coverage, preferences, safe switching and unchanged UART commands and CSV data. The previous v1.7.5 packaging run produced **60 tests, OK**. The unchanged v1.7.4 BRAM RTL has passed Verilator lint and selected RTL tests. The GUI smoke test could not be run in this environment because a display was unavailable. Earlier RTL fixtures are checked against the independent integer reference model. Full Gowin synthesis, P&R, timing and physical board behaviour were not rerun for packaging.

### Verify included example data

```sh
python examples/generate_examples.py
python tests/check_csv.py examples/rtl_kinship.csv
```

The example generator extracts two snapshots from the included simulated RTL fixture. Do not treat generated data as board measurements.

### Existing RTL benches (Linux, Verilator and C++ toolchain)

These commands are retained from the project's previous developer tests; run in a disposable copy if regenerating fixture files.

```sh
verilator --binary --timing --top-module rules_modes --Mdir obj_rules fpga/top.v tests/rules_modes.sv
./obj_rules/Vrules_modes
verilator --binary --timing --top-module predator_war --Mdir obj_war fpga/top.v tests/predator_war.sv
./obj_war/Vpredator_war
verilator --cc --exe --build "-GWAIT_LAST=22'd5000" --top-module top fpga/top.v tests/uart.cpp
./obj_dir/Vtop
cmp packets.bin tests/packets.bin
cmp rules_packets.bin tests/rules_packets.bin
verilator --cc --exe --build --Mdir obj_real -CFLAGS -DREAL_TIMER --top-module top fpga/top.v tests/uart.cpp
./obj_real/Vtop
```

More historical benches: [README.txt](../README.txt). The current packaging did not recompile RTL. Do not substitute Verilator for Gowin timing closure.

### Desktop and board checklist

Run `python tests/smoke_gui.py` and `python tests/smoke_replay.py` on a system with a graphical display, then manually perform [the release checklist](RELEASE_CHECKLIST_RU.md) on Windows and macOS with real hardware.
