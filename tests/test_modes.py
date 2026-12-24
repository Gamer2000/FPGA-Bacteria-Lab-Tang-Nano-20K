"""New rule modes: compare all UART snapshots against the integer model."""
from pathlib import Path
from itertools import islice
from unittest.mock import Mock
import unittest
from test_host import App, SIZE, decode
from link import Config
from model import model
from lab import MODES, configs
from presentation import HUNT_MODES, POISON_MODES, ecology_stats, config_description

class ModesTest(unittest.TestCase):
    def test_wire_and_reference(self):
        raw=Path(__file__).with_name('rules_packets.bin').read_bytes()
        frames=[raw[i:i+SIZE] for i in range(0,len(raw),SIZE)]
        self.assertEqual(len(frames),19)
        for i in range(0,18,3):
            a,b,c=map(decode,frames[i:i+3])
            self.assertEqual(a,c)
            self.assertFalse(a[1]); self.assertFalse(b[1])
            self.assertEqual(a[0],0)
            self.assertEqual(a[2],next(model(a[2].config)))
            self.assertEqual(b[2],next(islice(model(b[2].config),b[0],None)))
        self.assertEqual(frames[17],frames[18])
        self.assertEqual(ecology_stats(decode(frames[10])[2]).poison,3)
        self.assertEqual(ecology_stats(decode(frames[13])[2]).poison,64)
        self.assertEqual(ecology_stats(decode(frames[16])[2]).poison,0)
        # CSV captures actual board configuration and playback preserves it.
        import csv, tempfile
        from app import HEADER, write_frame
        from replay import RecordedLog
        from check_csv import check
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'rules.csv'
            with path.open('w',newline='',encoding='utf-8-sig') as file:
                writer=csv.writer(file);writer.writerow(HEADER)
                for idx,i in enumerate((3,4,9,10,12,13)):
                    step,run,w=decode(frames[i])
                    write_frame(writer,(idx,1700000000+idx,step,run,w,idx//2))
            log=RecordedLog(path)
            for idx,i in enumerate((3,4,9,10,12,13)):
                self.assertEqual(log.read(idx).settings,decode(frames[i])[2].config._asdict())
            check(path)


    def test_new_config_ui(self):
        from lab import FIELDS
        class Var:
            def set(self,v):self.v=v
            def get(self):return self.v
        app=App.__new__(App)
        app.values=[Var() for _ in FIELDS]; app.options=[Var() for _ in range(5)]
        app.mode=Var();app.fixed_map=Var();app.hunt_choice=Var();app.poison_choice=Var()
        cfg=Config(flags=31,hunt_mode=3,poison_mode=1,poison_count=12,poison_period=5,behavior=1)
        app.preset(cfg)
        self.assertEqual(app.draft_config(),(cfg,2))
        app.applied_signature=app.signature()
        self.assertFalse(app.draft_dirty())
        app.poison_choice.set(POISON_MODES[2])
        self.assertTrue(app.draft_dirty())
        self.assertEqual(app.draft_config()[0],cfg._replace(poison_mode=2))
        app.values[9].set('65')
        with self.assertRaises(ValueError):app.draft_config()
        self.assertIn(HUNT_MODES[3],config_description(cfg))
        self.assertIn('12',config_description(cfg))
        self.assertEqual(list(configs(cfg,2,2,True))[1],cfg._replace(behavior=2))

    def test_ranges(self):
        for kw in ({'hunt_mode':4},{'poison_mode':3},{'poison_count':65},{'poison_period':0},{'poison_period':256}):
            with self.assertRaises(ValueError):Config(**kw).command()
        self.assertEqual(len(Config(poison_count=64,poison_period=255).command()),50)
