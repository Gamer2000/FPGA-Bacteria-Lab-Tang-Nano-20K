"""Regenerate simulated demonstration CSVs; does not connect to a real FPGA."""
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'examples'
sys.path[:0] = [str(ROOT / 'pc'), str(ROOT / 'tests')]
from app import HEADER, write_frame
from link import SIZE, decode


def main():
    raw = (ROOT / 'tests' / 'rules_packets.bin').read_bytes()
    with (OUT / 'rtl_kinship.csv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        for n, index in enumerate((6, 7)):
            packet = decode(raw[index * SIZE:(index + 1) * SIZE])
            assert packet is not None
            step, run, world = packet
            assert world.config.hunt_mode == 3
            # Synthetic relative timestamps, not measured host time.
            write_frame(writer, (n, step / 10, step, run, world, 1))


if __name__ == '__main__':
    main()
