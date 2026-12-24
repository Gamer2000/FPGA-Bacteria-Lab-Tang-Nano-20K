import sys
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from genome import traits_for,active_hunter,extra_cost,summary,mutation_text,genome_rows
from app import App,traits
from replay import ReplayWindow
from link import decode,SIZE

class GenomeTest(unittest.TestCase):
    def test_eight_combinations(self):
        rows=list(genome_rows())
        self.assertEqual(len(rows),8)
        self.assertEqual(rows[0],('000',32,8,'1/8',200,'нет'))
        self.assertEqual(rows[7],('111',40,0,'1/16',184,'есть'))
        for code in range(8):
            t=traits_for(code)
            self.assertEqual(traits(code),t[:3])
            self.assertEqual(t.field_offset,40-t.radius)

    def test_active_hunting_depends_on_actual_rule(self):
        self.assertFalse(active_hunter(4,0))
        self.assertTrue(active_hunter(4,8))
        self.assertFalse(active_hunter(3,8))
        self.assertIsNone(active_hunter(4,None))
        self.assertIn('правило выключено',summary(4,0))
        self.assertIn('E≥184',summary(4,0))

    def test_cost_not_additive_or_turn_cost(self):
        self.assertFalse(extra_cost(2,9))
        self.assertTrue(extra_cost(5,9))
        self.assertFalse(extra_cost(4,1))
        self.assertTrue(extra_cost(1,1))
        self.assertFalse(extra_cost(7,8))

    def test_diffusion_and_unknown(self):
        self.assertIn('поле −8',summary(0,16))
        self.assertIn('поле −0',summary(1,16))
        self.assertIn('дальность 40',summary(1,0))
        self.assertIn('нет данных',summary(None,None))
        self.assertIn('неизвестно',summary(4,None))

    def test_mutation_both_directions(self):
        self.assertIn('100 → 101',mutation_text(5,1,1))
        self.assertIn('101 → 001',mutation_text(1,3,2))
        self.assertIn('Основатель',mutation_text(4,0,0))
        self.assertIn('без изменения',mutation_text(4,0,1))
        self.assertIn('нет данных',mutation_text(None,None,1))

    def test_guide_from_real_rtl_snapshot(self):
        raw=Path(__file__).with_name('rules_packets.bin').read_bytes()
        step,run,w=decode(raw[6*SIZE:7*SIZE])
        cell=next(c for c in w.cells if c[3] and c[6]&4)
        app=App.__new__(App);app.root=Mock();app.last=(0,0,step,run,w,0);app.focus_id=cell[9]
        with patch('app.GenomeGuide') as guide:
            app.show_genomes()
            guide.assert_called_once_with(app.root,cell[6],w.config.flags)
        self.assertEqual(app.last[4],w)

    def test_no_board_or_csv(self):
        app=App.__new__(App);app.last=None;app.root=Mock()
        replay=ReplayWindow.__new__(ReplayWindow);replay.current=None;replay.window=Mock()
        with patch('app.GenomeGuide') as guide:
            app.show_genomes();guide.assert_called_once_with(app.root,None,None)
        with patch('replay.GenomeGuide') as guide:
            replay.show_genomes();guide.assert_called_once_with(replay.window,None,None)

if __name__=='__main__':unittest.main()
