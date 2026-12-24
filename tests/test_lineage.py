"""Lineage highlighting is based on actually received founder IDs."""
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from test_host import App, SIZE, decode
from app import HEADER, write_frame
from presentation import related, lineage_population, lineage_detail, KIN_COLOR
from replay import RecordedLog, ReplayWindow
from highlight import LINEAGE, GENOME, INDIVIDUAL, GENOME_COLOR, matches_group, genome_group_detail, HighlightSelector
from rule_guide import Diagram, GUIDE_NAMES, EXPLANATIONS

RAW=Path(__file__).with_name('rules_packets.bin').read_bytes()
FRAME=decode(RAW[7*SIZE:8*SIZE])  # protection mode, step 200, line 0 has 4 living

def fake_canvas():
    c=Mock()
    c.winfo_width.return_value=c.winfo_height.return_value=524
    return c

def kin_rings(canvas):
    return [c for c in canvas.create_oval.call_args_list if c.kwargs.get('outline')==KIN_COLOR and c.kwargs.get('dash')==(3,2)]

class LineageTest(unittest.TestCase):
    def test_helpers(self):
        self.assertTrue(related(0,0))
        self.assertFalse(related(None,None))
        self.assertFalse(related(0,1))
        self.assertEqual(lineage_population([0,2,0]),2)
        self.assertIsNone(lineage_population([None,1]))
        self.assertIn('не записан',lineage_detail(None,[None],8,3))
        self.assertIn('неизвестен',lineage_detail(1,[1],8,None))
        self.assertIn('не включена',lineage_detail(1,[1,1],0,3))
        self.assertIn('защищены',lineage_detail(1,[1,1],8,3))

    def test_live_highlighting(self):
        s,r,w=FRAME
        a=App.__new__(App);a.highlight_mode=LINEAGE;a.canvas=fake_canvas();a.detail=Mock()
        a.field=Mock();a.field.get.return_value=False
        a.brightness=Mock();a.last=(1,0,s,r,w)
        cell=next(p for p in w.cells if p[3] and p[10]==0)
        a.focus_id=cell[9];a.draw()
        self.assertEqual(len(kin_rings(a.canvas)),3)
        self.assertIn('Линия №0: 4 живых',a.detail.set.call_args.args[0])
        self.assertIn('защищены',a.detail.set.call_args.args[0])
        a.canvas.reset_mock();a.focus_id=None;a.draw()
        self.assertEqual(len(kin_rings(a.canvas)),0)
        self.assertIn('Живых линий: 7/16',a.detail.set.call_args.args[0])
        a.canvas.reset_mock();a.focus_id=cell[9]
        a.last=(1,0,s,r,w._replace(config=w.config._replace(hunt_mode=0)));a.draw()
        self.assertEqual(len(kin_rings(a.canvas)),3)
        self.assertIn('не включена',a.detail.set.call_args.args[0])

    def test_replay_highlighting(self):
        s,r,w=FRAME
        with tempfile.TemporaryDirectory() as d:
            for legacy in (False,True):
                path=Path(d)/'frame.csv'
                header=[k for k in HEADER if not legacy or k not in ('founder','hunt_mode')]
                with path.open('w',newline='',encoding='utf-8-sig') as f:
                    writer=csv.writer(f);writer.writerow(header)
                    class Writer:
                        def writerow(self,row):writer.writerow([row[HEADER.index(k)] for k in header])
                    write_frame(Writer(),(1,0,s,r,w,0))
                p=ReplayWindow.__new__(ReplayWindow);p.highlight_mode=LINEAGE
                p.current=RecordedLog(path).read(0);p.canvas=fake_canvas();p.detail=Mock()
                cell=next(c for c in w.cells if c[3] and c[10]==0)
                p.selected=('uid',cell[9]);p.draw()
                self.assertEqual(len(kin_rings(p.canvas)),0 if legacy else 3)
                self.assertIn('не записан' if legacy else 'Линия №0: 4 живых',p.detail.set.call_args.args[0])

    def test_group_matching(self):
        self.assertTrue(matches_group(LINEAGE,9,6,9,0))
        self.assertFalse(matches_group(LINEAGE,9,6,1,6))
        self.assertTrue(matches_group(GENOME,9,6,1,6))
        self.assertTrue(matches_group(GENOME,9,0,1,0))
        self.assertFalse(matches_group(GENOME,9,6,9,0))
        self.assertFalse(matches_group(GENOME,9,None,9,None))
        self.assertFalse(matches_group(INDIVIDUAL,9,6,9,6))
        self.assertIn('2 живых',genome_group_detail(0,[(9,0),(1,0),(9,2)]))
        self.assertIn('Линий: 2',genome_group_detail(0,[(9,0),(1,0),(9,2)]))
        self.assertIn('неизвестен',genome_group_detail(None,[(9,None)]))
        self.assertIn('известно',genome_group_detail(0,[(9,0),(1,None)]))

    def test_switch_live(self):
        s,r,w=FRAME
        a=App.__new__(App);a.canvas=fake_canvas();a.detail=Mock()
        a.field=Mock();a.field.get.return_value=False;a.brightness=Mock()
        a.last=(1,0,s,r,w,0)
        live=[p for p in w.cells if p[3]]
        cell=next(p for p in live if any(q[6]==p[6] and q[10]!=p[10] for q in live))
        a.focus_id=cell[9]
        for mode in (LINEAGE,GENOME,INDIVIDUAL,LINEAGE):
            a.canvas.reset_mock();a.set_highlight(mode)
            kin=sum(p[10]==cell[10] and p[9]!=cell[9] for p in live)
            genes=sum(p[6]==cell[6] and p[9]!=cell[9] for p in live)
            self.assertEqual(len(kin_rings(a.canvas)),kin if mode==LINEAGE else 0)
            blue=[c for c in a.canvas.create_oval.call_args_list if c.kwargs.get('outline')==GENOME_COLOR]
            self.assertEqual(len(blue),genes if mode==GENOME else 0)
            self.assertEqual(len([c for c in a.canvas.create_oval.call_args_list if c.kwargs.get('outline')=='#fff']),1)
            self.assertEqual(a.focus_id,cell[9])
            self.assertIs(a.last[4],w)
            if mode==GENOME:self.assertIn(f'Геном {cell[6]:03b}: {genes+1} живых',a.detail.set.call_args.args[0])

    def test_switch_replay_and_unknown(self):
        s,r,w=FRAME
        with tempfile.TemporaryDirectory() as d:
            for missing in ((),('founder',),('genes',)):
                path=Path(d)/'frame.csv';header=[k for k in HEADER if k not in missing]
                with path.open('w',newline='',encoding='utf-8-sig') as f:
                    writer=csv.writer(f);writer.writerow(header)
                    class Writer:
                        def writerow(self,row):writer.writerow([row[HEADER.index(k)] for k in header])
                    write_frame(Writer(),(1,0,s,r,w,0))
                p=ReplayWindow.__new__(ReplayWindow);p.canvas=fake_canvas();p.detail=Mock()
                p.current=RecordedLog(path).read(0)
                c=next(b for b in p.current.cells if b.active)
                p.selected=p.cell_key(c)
                for mode in (LINEAGE,GENOME,INDIVIDUAL):
                    p.canvas.reset_mock();p.set_highlight(mode)
                    blue=[x for x in p.canvas.create_oval.call_args_list if x.kwargs.get('outline')==GENOME_COLOR]
                    matches=sum(b.active and p.cell_key(b)!=p.selected and matches_group(mode,c.founder,c.genes,b.founder,b.genes) for b in p.current.cells)
                    self.assertEqual(len(kin_rings(p.canvas)),matches if mode==LINEAGE else 0)
                    self.assertEqual(len(blue),matches if mode==GENOME else 0)
                    if mode==GENOME and 'genes' in missing:self.assertIn('Геном неизвестен',p.detail.set.call_args.args[0])
                    self.assertEqual(len([x for x in p.canvas.create_oval.call_args_list if x.kwargs.get('outline')=='#fff']),1)

    def test_selector_is_read_only(self):
        view=HighlightSelector.__new__(HighlightSelector)
        view.mode=Mock();view.mode.get.return_value=GENOME
        view.mark=Mock();view.caption=Mock();view.change=Mock()
        view.update_mode()
        view.change.assert_called_once_with(GENOME)
        self.assertEqual(view.mark.create_oval.call_args.kwargs['outline'],GENOME_COLOR)
        view.caption.configure.assert_called_once_with(text='Тот же геном')

    def test_guide(self):
        self.assertEqual(len(GUIDE_NAMES),len(EXPLANATIONS))
        c=fake_canvas();Diagram(c).render(5)
        texts=[k.kwargs.get('text') for k in c.create_text.call_args_list]
        self.assertIn('Охота запрещена',texts)
        self.assertIn('Охота разрешена',texts)
