"""CSV playback tests; uses real RTL captures and never requires the board."""
import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from app import HEADER, write_frame
from link import decode,SIZE
from replay import RecordedLog, FRAME_ROWS, timeline_bins, timeline_series, ReplayWindow
from presentation import ecology_stats, death_counts

RAW=Path(__file__).with_name('packets.bin').read_bytes()
CAPTURES=[decode(RAW[i:i+SIZE]) for i in range(0,len(RAW),SIZE)]

def write_log(path,indices=(12,13,39,40,66,67),header=HEADER):
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(header)
        class Project:
            def writerow(self,row):
                writer.writerow([row[HEADER.index(k)] for k in header])
        out=writer if header==HEADER else Project()
        for i,k in enumerate(indices):
            step,run,w=CAPTURES[k]
            write_frame(out,(i,1700000000+i,step,run,w,i//2))

class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/'universe.csv'
    def tearDown(self):
        self.temp.cleanup()
    def test_exact_captures(self):
        ids=(12,13,39,40,66,67)
        write_log(self.path,ids)
        rec=RecordedLog(self.path)
        self.assertEqual(len(rec.frames),6)
        self.assertFalse(rec.warning)
        for i in (5,0,2,1,4,3):
            f=rec.read(i);step,run,w=CAPTURES[ids[i]]
            self.assertEqual(f.info.step,step)
            self.assertEqual(f.info.session,str(i//2))
            self.assertEqual((f.info.alive,f.info.food,f.info.births,f.info.peak),
                 (sum(c[3] for c in w.cells),sum(p[2] and not p[3] for p in w.food),w.births,w.peak))
            self.assertEqual(f.settings,w.config._asdict())
            self.assertEqual(f.info.ecology,ecology_stats(w))
            self.assertEqual(f.info.deaths,death_counts(w))
            self.assertEqual(f.counters,{'kills':w.kills,'poisoned':w.toxins,'recycled':w.meals})
            for b,c in zip(f.cells,w.cells):
                self.assertEqual((b.x,b.y,b.energy,b.active,b.generation,b.signal,b.genes,b.remains),
                                 (c[0],c[1],c[2],bool(c[3]),c[4],c[5],c[6],bool(c[11])))
                self.assertEqual(b.uid,None if c[9]==65535 else c[9])
            self.assertEqual([(p.x,p.y,p.active,p.toxic) for p in f.food],[(x,y,bool(on),bool(tox)) for x,y,on,tox in w.food])
    def test_snapshot(self):
        write_log(self.path,(67,))
        rec=RecordedLog(self.path)
        self.assertEqual(len(rec.frames),1)
        self.assertEqual(rec.read(0).info.alive,2)
    def test_partial_tail(self):
        write_log(self.path,(12,13))
        data=self.path.read_bytes().splitlines(keepends=True)
        self.path.write_bytes(b''.join(data[:-19]))
        rec=RecordedLog(self.path)
        self.assertEqual(len(rec.frames),1)
        self.assertIn('неполный',rec.warning)
        self.assertEqual(rec.read(0).info.step,0)
    def test_series_rejected(self):
        self.path.write_text('run,layout,step,alive\n1,123,600,42\n',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'снимок'):
            RecordedLog(self.path)
    def test_corrupted_key(self):
        write_log(self.path,(12,13))
        data=self.path.read_bytes().splitlines(keepends=True)
        row=data[140].split(b',');row[2]=b'9999';data[140]=b','.join(row)
        self.path.write_bytes(b''.join(data))
        rec=RecordedLog(self.path)
        self.assertEqual(len(rec.frames),1)
        self.assertIn('граница',rec.warning)
    def test_legacy_columns(self):
        legacy=HEADER[:21]
        write_log(self.path,(0,1),legacy)
        rec=RecordedLog(self.path)
        f=rec.read(0)
        self.assertEqual(f.info.session,'—')
        self.assertEqual(f.settings,{})
        self.assertIsNone(f.cells[0].uid)
        self.assertEqual(f.info.alive,16)
        self.assertEqual(f.info.ecology,(None,None,0,None))
        self.assertEqual(f.info.deaths,(None,None,None,None))
    def test_ecology_old_columns(self):
        # Even with an available gene column, the actual flag is needed.
        write_log(self.path,(12,),[k for k in HEADER if k not in ('flags','initial_bacteria','remains')])
        f=RecordedLog(self.path).read(0)
        self.assertEqual(f.info.ecology,(None,None,4,None))
        self.assertEqual(f.info.deaths,(None,None,0,0))
        # If hunting is OFF, known flags alone suffice, even without genes.
        write_log(self.path,(0,),[k for k in HEADER if k!='genes'])
        self.assertEqual(RecordedLog(self.path).read(0).info.ecology,(16,0,0,0))
    def test_timeline(self):
        write_log(self.path)
        frames=RecordedLog(self.path).frames
        for mode in ('Популяция','Обычные и хищники','Ресурсы','Причины гибели'):
            for _,_,getter in timeline_series(mode):
                bins=timeline_bins(frames,getter,0,100)
                self.assertEqual(len(bins),6)
                self.assertEqual(bins[0][2],getter(frames[0]))
                self.assertEqual(bins[100][2],getter(frames[-1]))
                self.assertNotEqual(bins[20][3],bins[40][3]) # new session
        sparse=[frames[0],frames[1]._replace(ecology=frames[1].ecology._replace(hunters=None)),frames[2]._replace(session=frames[0].session,step=500)]
        bins=timeline_bins(sparse,lambda f:f.ecology.hunters,0,10)
        self.assertEqual(list(bins),[0,10])
        self.assertNotEqual(bins[0][3],bins[10][3])
    def test_timeline_draw_and_cursor(self):
        write_log(self.path)
        player=ReplayWindow.__new__(ReplayWindow)
        player.log=RecordedLog(self.path);player.index=2;player.chart=Mock()
        player.chart.winfo_width.return_value=720;player.chart.winfo_height.return_value=78
        player.timeline_mode=Mock()
        for mode in ('Популяция','Обычные и хищники','Ресурсы','Причины гибели'):
            player.timeline_mode.get.return_value=mode
            player.chart.reset_mock()
            player.draw_timeline()
            self.assertGreater(player.chart.create_line.call_count,3)
            player.chart.find_withtag.return_value=(1,)
            player.chart.reset_mock()
            player.draw_timeline(cursor_only=True)
            self.assertEqual(player.chart.create_line.call_count,1)
    def test_demo_old_record(self):
        rec=RecordedLog(Path(__file__).with_name('demo_replay.csv'))
        self.assertEqual(len(rec.frames),31)
        self.assertFalse(rec.warning)
        f=rec.read(0)
        self.assertEqual(f.info.ecology,(12,4,4,0))
        rec.read(30)
    def test_index_fixed_during_append(self):
        write_log(self.path,(0,13))
        rec=RecordedLog(self.path)
        data=self.path.read_bytes().splitlines(keepends=True)
        with self.path.open('ab') as out:out.write(b''.join(data[1:]))
        self.assertEqual(len(rec.frames),2)
        self.assertEqual(rec.read(1).info.step,400)
        self.assertEqual(len(RecordedLog(self.path).frames),4)
    def test_cancellation(self):
        write_log(self.path)
        with self.assertRaises(InterruptedError):
            RecordedLog(self.path,cancelled=lambda:True)
    def test_quoted_csv(self):
        write_log(self.path,(0,))
        with self.path.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.reader(f))
        with self.path.open('w',encoding='utf-8-sig',newline='') as f:
            csv.writer(f,quoting=csv.QUOTE_ALL).writerows(rows)
        rec=RecordedLog(self.path)
        self.assertEqual(rec.read(0).info.alive,16)

if __name__=='__main__':unittest.main(verbosity=2)
