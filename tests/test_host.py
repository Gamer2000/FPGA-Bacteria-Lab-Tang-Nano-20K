"""Run from the project directory with Python 3 and pyserial. No board required."""
import csv
import io
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'pc'))
from app import App, HEADER
from link import Link, decode, SIZE
import serial
raw = (HERE/'packets.bin').read_bytes()
frames = [raw[i:i+SIZE] for i in range(0,len(raw),SIZE)]


class FakePort:
    def __init__(self):
        self.data = bytearray(b'leftover')
        self.tx = []
    def write(self, c):
        self.tx.append(c)
        return len(c)
    def reset_input_buffer(self):
        self.data.clear()
    @property
    def in_waiting(self):
        return len(self.data)
    def read(self, n):
        out = self.data[:n]
        del self.data[:n]
        return bytes(out)


class HostTest(unittest.TestCase):
    def setUp(self):
        self.port = FakePort()
        self.l = Link(self.port, 0)
        self.l.poll(0)
        self.assertEqual(self.port.tx, [b'?'])
        self.assertFalse(self.port.data)

    def push(self, data, now):
        self.port.data.extend(data)
        return self.l.poll(now)

    def test_s1_distinct_from_ack(self):
        marker = b'!S1TEST\n' * 16
        for i in range(len(marker)):
            self.assertIsNone(self.push(marker[i:i+1], i/1000))
        self.assertTrue(self.l.s1_seen)
        self.assertEqual(self.l.rx, 128)
        self.assertEqual(self.l.tx, 1)
        self.assertEqual(self.l.pending, b'?')
        self.assertFalse(self.l.ready)
        self.assertEqual(self.push(b'!167?\n',.2), (b'?',None))
        self.assertTrue(self.l.ready)
        self.assertEqual(self.port.tx[-1], b'S')

    def test_reference(self):
        from model import model
        from itertools import islice
        cache={}
        self.assertEqual(len(frames),68)
        for f in frames:
            step,run,w=decode(f)
            key=step,w.config
            if key not in cache:cache[key]=next(islice(model(w.config),step,None))
            self.assertEqual(cache[key],w)
        self.assertEqual(frames[0],frames[1])
        self.assertEqual(frames[0],frames[6])
        self.assertEqual(frames[6],frames[7])
        self.assertEqual(frames[12],frames[15])
        self.assertEqual(frames[13],frames[16])
        self.assertEqual(frames[13],frames[37])
        for i in [0,1,6,7,8,11,*range(12,40,3),39]:
            step,run,w=decode(frames[i])
            self.assertEqual((step,run,w.births),(0,0,0))

    def test_interpolated_long_run(self):
        from model import interpolate
        grid=[0]*256
        grid[0]=40
        self.assertEqual(interpolate(grid,8,8),40)
        self.assertEqual(interpolate(grid,16,8),20)
        self.assertEqual(interpolate(grid,0,8),20)
        self.assertEqual(interpolate(grid,0,0),10)
        self.assertEqual(interpolate(grid,24,8),0)
        step,run,w=decode(frames[-1])
        self.assertEqual((step,run,sum(c[3] for c in w.cells),w.births,w.peak),
                         (1500,False,2,86,4))

    def test_config(self):
        from lab import DEFAULT,configs
        self.assertEqual(next(configs(DEFAULT,1,2,True)),DEFAULT)
        self.assertEqual(list(configs(DEFAULT,2,2,True))[1].behavior,DEFAULT.behavior+1)
        self.assertEqual(len(set(configs(DEFAULT,3,0,False))),1)
        self.assertTrue(all(c.layout==DEFAULT.layout for c in configs(DEFAULT,3,1,True)))
        self.push(b'!167?\n',.01)
        self.l.control(DEFAULT.command())
        self.push(frames[0],.1)
        self.assertEqual(self.port.tx[-1],DEFAULT.command())
        self.assertEqual(self.push(b'!167K\n',.13),(b'K',None))

    def test_initial_conditions(self):
        from link import Config
        from presentation import stats
        from lab import counts
        cases=[(1,0,1),(1,0,255),(63,0,255),(64,64,255),(64,3,128),(37,17,75)]
        for i,(n,f,e) in enumerate(cases):
            start=41+4*i
            step,run,w=decode(frames[start])
            self.assertEqual((step,run,w.config.initial_bacteria,w.config.initial_food,w.config.initial_energy),(0,0,n,f,e))
            self.assertEqual(sum(c[3] for c in w.cells),n)
            self.assertEqual(sum(q[2] for q in w.food),f)
            self.assertEqual([c[9] for c in w.cells if c[3]],list(range(n)))
            self.assertEqual([c[10] for c in w.cells if c[3]],list(range(n)))
            self.assertEqual({c[2] for c in w.cells if c[3]},{e})
            self.assertEqual(stats(w)[2:],(0,0))
            self.assertEqual(frames[start],frames[start+1])
            self.assertEqual(frames[start],frames[start+3])
        self.assertEqual(stats(decode(frames[43])[2]),(0,0,1,1))
        born=decode(frames[47])[2]
        self.assertEqual(born.births,1)
        self.assertEqual(sorted(c[9] for c in born.cells if c[3]),[0,1])
        self.assertEqual(counts(decode(frames[57])[2])[:2],(64,0))
        for kw in ({'initial_bacteria':0},{'initial_bacteria':65},{'initial_food':65},{'initial_energy':0},{'initial_energy':256}):
            with self.assertRaises(ValueError): Config(**kw).command()
        self.assertEqual(len(Config().command()),50)

    def test_invalid_firmware(self):
        self.assertIsNone(self.push(b'!160?\n',.01))
        self.assertIsNone(self.push(b'!163?\n',.02))
        self.assertIsNone(self.push(b'!165?\n',.03))
        self.assertFalse(self.l.ready)

    def test_batch(self):
        from lab import DEFAULT
        app=App.__new__(App)
        app.batch=io.StringIO();app.summary=csv.writer(app.batch)
        app.link=self.l;app.number=1;app.amount=2;app.series=Mock()
        app.runs=iter([DEFAULT]);app.wait_ack=False;app.await_world=False;app.target=DEFAULT
        app.signature=Mock(return_value=('edited draft',));app.series_signature=('draft',);app.setup_hint=Mock()
        app.history=[];app.death_history=[];app.family={};app.observed_peak=0;app.viewer=None
        app.observe(*decode(frames[13]))
        self.assertEqual(app.number,2)
        self.assertEqual(self.l.queued,DEFAULT.command())
        self.assertEqual(len(app.batch.getvalue().splitlines()),1)
        # Config ACK is not sufficient. No G before a matching paused snapshot.
        app.wait_ack=False
        app.link.queued=None
        app.confirm_prepared(*decode(frames[12]))
        self.assertEqual(app.link.queued,b'G')
        app.link.queued=None
        app.observe(*decode(frames[13]))
        self.assertIsNone(app.batch)

    def test_prepare_gate(self):
        from lab import DEFAULT
        app=App.__new__(App);app.link=self.l
        app.batch=None;app.await_world=True;app.wait_ack=True;app.target=DEFAULT
        app.setup_signature=('draft',);app.setup_hint=Mock()
        app.confirm_prepared(*decode(frames[12]))
        self.assertTrue(app.await_world)
        self.assertIsNone(self.l.queued)
        app.wait_ack=False
        app.confirm_prepared(*decode(frames[12]))
        self.assertFalse(app.await_world)
        self.assertEqual(app.applied_signature,('draft',))
        self.assertIsNone(self.l.queued) # ordinary experiment waits for manual G
        app.await_world=True
        app.confirm_prepared(*decode(frames[13]))
        self.assertIsNone(app.applied_signature)
        self.assertIsNone(self.l.queued)


    def test_display(self):
        app=App.__new__(App)
        app.highlight_mode="По линии"
        app.canvas=Mock();app.field=Mock();app.brightness=Mock();app.brightness.get.return_value=75
        app.canvas.winfo_width.return_value=app.canvas.winfo_height.return_value=524
        app.detail=Mock()
        app.last=(0,0)+decode(frames[13])
        cell=next(c for c in app.last[4].cells if c[3])
        app.select_cell(Mock(x=7+2*cell[0],y=7+2*cell[1]))
        self.assertEqual(app.focus_id,cell[9])
        self.assertIn('Сигнал',app.detail.set.call_args[0][0])
        app.last=(0,0)+decode(frames[9]);app.draw()
        self.assertIn('погибли',app.canvas.create_text.call_args[1]['text'])

    def test_graph(self):
        app=App.__new__(App)
        app.viewer=Mock();app.caption=Mock();app.graph=Mock();app.graph_kind=Mock();app.graph_kind.get.return_value="Популяция"
        app.graph.winfo_width.return_value=720
        app.graph.winfo_height.return_value=280
        app.last=(0,0)+decode(frames[-1])
        app.history=[(0,16,60,0,0,4),(3000,48,20,10,5,7)]
        app.observed_peak=48;app.family={}
        app.render_analysis()
        self.assertEqual(app.graph.create_line.call_count,7)
        self.assertIn("Погибло",app.caption.set.call_args[0][0])

    def test_ui_state(self):
        from presentation import stats,death_counts,profile_name,elapsed,ancestors,shade
        from lab import DEFAULT
        step,run,w=decode(frames[13])
        self.assertEqual(stats(w),(6,53,33,15))
        self.assertEqual(death_counts(w),(33,15,2,16))
        self.assertEqual(profile_name(w.config),'Все функции')
        self.assertEqual(elapsed(step),'00:00:40.0')
        self.assertEqual(shade(40,0),shade(0,100))
        self.assertEqual(ancestors({24:(17,1,2,1)},[24]),{24:(17,1,2,1),17:None})
        app=App.__new__(App)
        app.values=[Mock() for _ in range(11)]
        app.options=[Mock() for _ in range(5)]
        app.mode=Mock();app.fixed_map=Mock();app.hunt_choice=Mock();app.poison_choice=Mock()
        app.preset(DEFAULT)
        self.assertEqual(app.values[0].set.call_args[0][0],str(DEFAULT.layout))
        self.assertEqual(app.values[1].set.call_args[0][0],str(DEFAULT.behavior))
        app.headline=[Mock() for _ in range(5)];app.rule_states=[Mock() for _ in range(5)]
        app.ecology=[Mock() for _ in range(4)];app.deaths=Mock()
        app.current=Mock();app.run_state=Mock();app.frame=1
        app.update_dashboard(step,run,w)
        self.assertEqual(app.headline[0].set.call_args[0][0],'6/64')
        from presentation import ecology_stats, death_text
        self.assertEqual([m.set.call_args[0][0] for m in app.ecology],list(map(str,ecology_stats(w))))
        self.assertEqual(app.deaths.set.call_args[0][0],death_text(death_counts(w)))
        self.assertIn('Все функции',app.current.set.call_args[0][0])

    def test_fragmentation(self):
        self.push(b'junk!16', .01)
        self.assertEqual(self.push(b'7?\n',.02), (b'?',None))
        self.assertEqual(self.port.tx[-1], b'S')
        self.push(b'noise'+frames[0][:1],.03)
        self.push(frames[0][1:400],.04)
        self.assertEqual(self.push(frames[0][400:],.05)[1][0], 0)
        self.l.poll(.17)
        self.assertEqual(self.port.tx.count(b'S'), 1)
        self.l.poll(.23)
        self.assertEqual(self.port.tx.count(b'S'), 2)
        self.l.poll(.59)
        self.assertEqual(self.port.tx.count(b'S'), 2)

    def test_drop_and_recover(self):
        self.push(b'!167?\n', .01)
        broken = bytearray(frames[0])
        broken[16] ^= 128
        self.assertIsNone(self.push(broken, .06))
        self.assertGreater(self.l.bad, 0)
        self.l.poll(.82)
        self.assertEqual(self.l.timeouts, 1)
        self.assertEqual(self.port.tx[-1], b'?')
        self.push(b'!167?\n', .85)
        self.assertEqual(self.push(frames[9], .91)[1][0],542)
        self.assertEqual(self.l.good, 1)

    def test_command_ack(self):
        self.push(b'!167?\n',.01)
        self.l.control(b'P')
        self.push(frames[0],.06)
        self.assertEqual(self.port.tx[-1], b'P')
        self.assertIsNone(self.push(b'!167G\n',.07))
        self.assertEqual(self.push(b'!167P\n',.08), (b'P',None))
        self.l.control(b'R')
        self.l.poll(.10)
        self.l.poll(.75)
        self.l.poll(1.50)
        self.assertEqual(self.port.tx.count(b'R'),1)
        self.assertIn('нет подтверждения',self.l.last_ack)

    def test_late_connection(self):
        self.push(b'!167?\n',.01)
        snap = self.push(frames[9],.06)[1]
        self.assertEqual(sum(b[3] for b in snap[2][0]),0)
        self.l.control(b'R')
        self.l.poll(.1)
        self.assertEqual(self.push(b'!167R\n',.12), (b'R',None))
        self.l.poll(.22)
        self.assertEqual(self.push(frames[11],.28)[1][0],0)

    def test_csv_and_pause(self):
        import tempfile
        from check_csv import check
        app=App.__new__(App)
        app.world=Mock();app.frame=0;app.last=None;app.session=0;app.history=[];app.family={}
        app.viewer=None;app.draw=Mock();app.observed_peak=0;app.batch=None;app.death_history=[]
        app.refresh_views=Mock();app.update_dashboard=Mock();app.first_connection=False;app.await_world=False;app.wait_ack=False
        with tempfile.TemporaryDirectory() as d:
            file=Path(d)/'data.csv'
            with file.open('w',newline='') as app.file:
                app.writer=csv.writer(app.file);app.writer.writerow(HEADER)
                for f in frames:app.accept_frame(decode(f))
            with file.open() as src:
                rows=list(csv.DictReader(src))
            self.assertTrue(all(None not in r and None not in r.values() for r in rows))
            self.assertEqual(len(rows)%128,0)
            self.assertEqual(app.frame,2)
            check(file)

    @unittest.skipUnless(os.name=='posix','pseudo-terminal test uses POSIX')
    def test_real_serial_reopen(self):
        import pty, select, time
        master, slave = pty.openpty()
        try:
            for j in range(10):
                with serial.Serial(os.ttyname(slave),115200,timeout=0,write_timeout=.2) as port:
                    link = Link(port,0)
                    link.poll(0)
                    for i,(command, response) in enumerate([(b'?',b'!167?\n'),(b'S',frames[9]),(b'R',b'!167R\n')]):
                        if i==2:
                            link.control(b'R')
                            link.poll(.10)
                        self.assertTrue(select.select([master],[],[],.5)[0])
                        self.assertEqual(os.read(master,16),command)
                        os.write(master,response)
                        for attempt in range(100):
                            event=link.poll(.01+.05*i)
                            if event:
                                break
                            time.sleep(.001)
                        self.assertEqual(event[0],command)
                    self.assertEqual(link.timeouts,0)
        finally:
            os.close(slave)
            os.close(master)


if __name__ == '__main__':
    unittest.main(verbosity=2)
