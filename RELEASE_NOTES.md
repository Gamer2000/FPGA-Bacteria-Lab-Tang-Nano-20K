# FPGA Bacteria Lab v1.7.5

The first public release candidate for the Tang Nano 20K (GW2AR-18C). The simulation runs autonomously in Verilog on the FPGA. The Python/Tkinter application communicates via UART and provides configuration, visualization, experiment recording and CSV playback.

## Features
- Up to 64 bacteria, food, poison, carrion, predation, inherited three-bit genomes, mutations, founder lineages and diffusion.
- Reproducible initial conditions, automatic experiment batches, live charts and genealogy.
- Windows and macOS launchers with bundled pySerial wheel.
- BRAM-based genealogy, field and snapshot memory; updated UI vocabulary and help.

## Validation
- Gowin 1.9.12: successful placement, routing and bitstream generation for v1.7.4 BRAM. Logic 11,080/20,736, CLS 6,810/10,368, BSRAM 4/46. At 27 MHz, no setup or hold violations were reported; calculated post-route Fmax 31.302 MHz. Clock-routing and expression-width warnings remain documented.
- 60 automated Python regression tests passed for v1.7.5. The RTL is unchanged from v1.7.4 BRAM. Three sampled CSV recordings are consistent with about 2 h 52 min of operation and 103,230 steps; this is not a continuous full-duration log.
- The v1.7.5 UI still needs visual validation on Windows and macOS.

## Getting started
Read README.md or README.ru.md. The source project and launchers are included. A project-owner-supplied [v1.7.4 BRAM bitstream ZIP](firmware/FPGA_Bacteria_Host_v1_7_4_BRAM.zip) is available; see [firmware details](firmware/README.md) for the target, checksum and validation limits. An already programmed v1.7.4 BRAM board does not require reflashing for the v1.7.5 application.

Licensed under MIT. The third-party pySerial wheel retains its own license.
