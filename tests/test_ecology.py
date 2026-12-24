"""Read-only live and offline statistics, including legacy metadata."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from link import Config,decode,SIZE
from presentation import (ecology_stats,population_split,death_breakdown,
                          death_counts,predator_share,death_text)
from test_host import frames
from app import App

class EcologyTest(unittest.TestCase):
    def test_all_captured_states(self):
        for packet in frames:
            step,run,w=decode(packet)
            eco=ecology_stats(w)
            self.assertEqual(eco.ordinary+eco.hunters,sum(c[3] for c in w.cells))
            self.assertEqual(eco.hunters,sum(c[3] and bool(c[6]&4) and bool(w.config.flags&8) for c in w.cells))
            self.assertEqual(eco.poison,sum(f[2] and f[3] for f in w.food))
            self.assertEqual(eco.remains,sum(c[11] for c in w.cells))
            total,hunger,poison,kills=death_counts(w)
            self.assertEqual(total,hunger+poison+kills)
    def test_hunting_off_and_draft(self):
        _,_,w=decode(frames[12])
        self.assertEqual(ecology_stats(w),(12,4,4,0))
        off=w._replace(config=w.config._replace(flags=w.config.flags&~8))
        self.assertEqual(ecology_stats(off),(16,0,4,0))
        # Dashboard must use the actual frame, never the editable checkbox.
        app=App.__new__(App);app.frame=0
        app.headline=[Mock() for _ in range(5)];app.ecology=[Mock() for _ in range(4)]
        app.deaths=Mock();app.run_state=Mock();app.current=Mock()
        app.rule_states=[Mock() for _ in range(5)]
        app.options=[Mock() for _ in range(5)]
        for opt in app.options:opt.get.return_value=False
        app.update_dashboard(0,False,w)
        self.assertEqual([m.set.call_args[0][0] for m in app.ecology],['12','4','4','0'])
        for opt in app.options:opt.get.assert_not_called()
    def test_unknowns(self):
        self.assertEqual(population_split(16,4,None),(None,None))
        self.assertEqual(population_split(16,None,8),(None,None))
        self.assertEqual(population_split(16,None,0),(16,0))
        self.assertEqual(population_split(0,None,None),(0,0))
        self.assertEqual(death_breakdown(None,5,4,2,1),(None,None,1,2))
        self.assertEqual(death_breakdown(4,0,3,2,1),(1,None,1,2))
        self.assertEqual(death_breakdown(4,0,5,0,0),(None,None,0,0))
        self.assertIn('голод* —',death_text((1,None,1,2)))
        self.assertIsNone(predator_share((0,0,0,0)))
        self.assertEqual(predator_share((12,4,4,0)),25)
    def test_graph_modes(self):
        app=App.__new__(App)
        app.viewer=Mock();app.caption=Mock();app.graph=Mock();app.graph_kind=Mock()
        app.graph.winfo_width.return_value=760;app.graph.winfo_height.return_value=290
        from lab import counts
        rows=[decode(frames[i]) for i in (12,13)]
        app.history=[(step,*counts(w),*ecology_stats(w)) for step,run,w in rows]
        app.death_history=[(step,*death_counts(w)) for step,run,w in rows]
        app.last=(0,0,*rows[-1]);app.observed_peak=16
        for mode,expected in [('Обычные и хищники',2),('Ресурсы',3),('Причины гибели',4)]:
            app.graph.reset_mock();app.graph_kind.get.return_value=mode
            app.render_analysis()
            self.assertEqual(app.graph.create_line.call_count,5+expected)
            self.assertIn('Хищники',app.caption.set.call_args[0][0])

if __name__=='__main__':unittest.main(verbosity=2)
