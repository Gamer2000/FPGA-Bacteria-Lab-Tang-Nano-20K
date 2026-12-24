"""Metrics from real RTL captures and CSV, not a second simulation."""
import sys
import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from link import decode,SIZE,Config
from app import HEADER,write_frame
from evolution import (measure,from_world,leaders,richness,MODES,series_for,top_lineages,table_rows,pixel_groups,stability)
from evolution_view import EvolutionWindow
from replay import RecordedLog, ReplayWindow

raw=Path(__file__).with_name('rules_packets.bin').read_bytes()
frames=[decode(raw[i:i+SIZE]) for i in range(0,len(raw),SIZE)]

class EvolutionTest(unittest.TestCase):
    def test_world_counts(self):
        for step,run,w in frames:
            s=from_world(step,w)
            for counts in s.evolution:
                self.assertEqual(sum(counts),s.alive)
        step,run,w=frames[7]
        s=from_world(step,w)
        self.assertEqual(richness(s.evolution.lineages),7)
        self.assertEqual(leaders(s),((0,),4,100*4/12))
        self.assertEqual(s.evolution.lineages[0],4)
        self.assertEqual(measure([(None,0,0)]).lineages,None)
        self.assertEqual(measure([(0,None,0)]).genomes,None)
        self.assertEqual(measure([(0,0,None)]).mutations,None)

    def test_extinction_and_ties(self):
        s=from_world(*frames[6][::2]) # initial 16 distinct founders
        ids,maxcount,share=leaders(s)
        self.assertEqual(ids,tuple(range(16)))
        self.assertEqual((maxcount,share),(1,6.25))
        s=s._replace(alive=0,evolution=measure([]))
        self.assertEqual(leaders(s),((),None,None))
        self.assertEqual(richness(s.evolution.lineages),0)

    def test_series_and_table(self):
        samples=[from_world(frames[i][0],frames[i][2]) for i in (6,7)]
        self.assertEqual(top_lineages(samples)[0],0)
        ymax,series=series_for(samples,MODES[0])
        self.assertEqual(ymax,64)
        self.assertEqual(sum(f(samples[1]) for _,_,f in series),samples[1].alive)
        _,selected=series_for(samples,MODES[0],0)
        self.assertEqual(selected[0][2](samples[1]),4)
        rows=table_rows(samples,samples[1],MODES[0])
        self.assertEqual(rows[0][:3],(0,'№0',4))
        self.assertIn('среднее',stability(samples))
        for mode in MODES:
            view=EvolutionWindow.__new__(EvolutionWindow)
            view.chart=Mock()
            view.draw_chart(samples,mode,None,540,270)
            self.assertGreater(view.chart.create_line.call_count,4)
        gap=samples[0]._replace(step=100,evolution=measure([(None,0,0)]))
        bins=pixel_groups([samples[0],gap,samples[1]],lambda s:s.evolution.lineages[0] if s.evolution.lineages else None,0,100)
        self.assertNotEqual(bins[0][3],bins[100][3])

    def test_refresh(self):
        samples=[from_world(frames[i][0],frames[i][2]) for i in (6,7)]
        view=EvolutionWindow.__new__(EvolutionWindow)
        view.source=Mock(return_value=(samples,0,'CSV',(1,0,2)))
        for key in ('context','summary','note','detail','table_title','table','line_select','chart','line','mode'):
            setattr(view,key,Mock())
        view.mode.get.return_value=MODES[0]
        view.line.get.return_value='Топ-5 + другие'
        view.chart.winfo_width.return_value=520
        view.chart.winfo_height.return_value=290
        view.table.get_children.return_value=()
        view.cache=view.table_cache=view.data_key=view.peaks=None
        view.refresh()
        self.assertIn('Линий 16',view.summary.set.call_args.args[0])
        view.chart.reset_mock()
        view.source.return_value=(samples,1,'CSV',(1,0,2))
        view.refresh()
        self.assertIn('Лидер: №0',view.summary.set.call_args.args[0])
        self.assertEqual(view.chart.create_line.call_count,1) # cursor-only redraw
        view.mode.get.return_value=MODES[3]
        view.refresh()
        self.assertEqual(view.table_title.set.call_args.args[0],'Мутация при рождении')

    def test_csv_and_segments(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'data.csv'
            for legacy in (False,True):
                header=[k for k in HEADER if not legacy or k not in ('founder','mutation','genes')]
                with path.open('w',newline='',encoding='utf-8-sig') as f:
                    writer=csv.writer(f);writer.writerow(header)
                    class Project:
                        def writerow(self,row):writer.writerow([row[HEADER.index(k)] for k in header])
                    for j,i in enumerate((6,7,8,7)):
                        step,run,w=frames[i];write_frame(Project(),(j,j,step,run,w,0))
                rec=RecordedLog(path)
                self.assertEqual(rec.segment_starts,[0,2])
                for j,i in enumerate((6,7,8,7)):
                    f=rec.read(j);expected=from_world(frames[i][0],frames[i][2])
                    self.assertEqual(f.info.evolution,(None,None,None) if legacy else expected.evolution)
                player=ReplayWindow.__new__(ReplayWindow);player.log=rec;player.index=2;player.current=rec.read(2)
                samples,index,_,_=player.evolution_source()
                self.assertEqual((len(samples),index),(2,0))
