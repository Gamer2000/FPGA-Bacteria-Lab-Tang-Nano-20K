# UART protocol — firmware !167

Source of truth: [fpga/top.v](../fpga/top.v) and [pc/link.py](../pc/link.py).

115200 baud, 8 data bits, no parity, 1 stop bit. One request at a time; there is no unsolicited stream. Commands are ASCII bytes:

| Command | Action |
|---|---|
| `?` | Check firmware |
| `G` | Run / resume |
| `P` | Pause |
| `R` | Reset world with applied settings, paused at zero |
| `K` + HEX + LF | Apply complete new configuration and prepare paused world |
| `S` | Return one consistent binary snapshot |

Control acknowledgements: ASCII `!167`, echoed command byte, LF (for valid K, the echoed command is K). S has the binary response below. Wait for replies before sending another instruction. Reset can take priority over other operations.

## Configuration command

Pack 23 bytes in order, big-endian for multi-byte fields (`>IIBBHIBBBBBBB` in Python). Append XOR of all 23 bytes; encode all 24 as 48 uppercase hexadecimal ASCII characters. Prefix K and terminate with LF (50 bytes total). Invalid checksum/ranges do not apply settings.

| Field | Bytes | Valid values |
|---|---:|---|
| layout | 4 | uint32, map seed |
| behavior | 4 | uint32, behaviour seed; zero uses derived state |
| flags | 1 | 0–31 (bit 0 cost, 1 poison, 2 remains, 3 hunting, 4 diffusion) |
| period | 1 | 0–255, ordinary replenishment interval, zero disables |
| crisis | 2 | 0–65535, crisis starts at this step, zero disables |
| limit | 4 | uint32, step limit, zero disables |
| initial_bacteria | 1 | 1–64 |
| initial_food | 1 | 0–64, includes poison |
| initial_energy | 1 | 1–255 |
| hunt_mode | 1 | 0 free-for-all, 1 protect predators, 2 stronger vs weaker, 3 protect kin |
| poison_mode | 1 | 0 single-use, 1 renewable, 2 persistent |
| poison_count | 1 | 0–64, reserved resource slots |
| poison_period | 1 | 1–255, return interval |

## Snapshot S

Length = 1320 bytes. Zero-based offsets:

| Offset | Length | Value |
|---|---:|---|
| 0 | 2 | BA 5A header |
| 2 | 4 | step, LE |
| 6 | 2 | births, LE |
| 8 | 2 | max generation, LE |
| 10 | 2 | hunting deaths, LE |
| 12 | 2 | poison deaths, LE |
| 14 | 1 | bit0 running; bits1–7 high 7 bits of recycled count |
| 15 | 1 | low 8 bits of recycled count |
| 16 | 16 | first six configuration fields, big-endian as above |
| 32 | 1024 | 64 × 16-byte slot records |
| 1056 | 256 | scalar field grid, row-major |
| 1312 | 7 | remaining seven single-byte configuration fields |
| 1319 | 1 | XOR of bytes 2–1318; XOR of bytes 2–1319 must equal zero |

Each record has the Python layout `<6B3H4B`:

| Relative offset | Value |
|---|---|
| 0,1,2 | x,y,energy |
| 3 | status bit0 alive, bit1 remains |
| 4 | sensed signal (0–40) |
| 5 | bits0–2 genome, bits3–4 birth mutation code (0 none, 1 range, 2 turn, 3 threshold) |
| 6–7 | individual UID (FFFF = unused), LE |
| 8–9 | ancestor UID, LE |
| 10–11 | generation, LE |
| 12 | founder (0–63) |
| 13,14 | resource x,y |
| 15 | bit0 resource active, bit1 poison |

Do not treat an unoccupied slot as a living organism. The transport uses a lightweight XOR checksum, not a cryptographic integrity check. Do not mix host versions that expect a different firmware marker or frame format.

## CSV

`pc/app.py` exports 128 rows per frame: organism slots and resources. Frame number, session, step, running state and repeated configuration distinguish observed states and reset boundaries. The field grid is absent in CSV. `pc/lab.py` outputs one row per completed experiment in the batch summary; this is a different file format. Keeping the firmware version with experimental data is important for comparisons.
