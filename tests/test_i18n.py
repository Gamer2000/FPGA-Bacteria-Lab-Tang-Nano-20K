"""Localization tests, including two independent processes with no FPGA or display."""
import ast
import json
import os
from pathlib import Path
import re
import string
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pc'))
import i18n
from app import App

class LocaleTest(unittest.TestCase):
    def test_preference_and_override(self):
        with tempfile.TemporaryDirectory() as d:
            preference = Path(d) / 'settings' / 'language.json'
            self.assertEqual(i18n.load_language(preference, {}), 'ru')
            i18n.save_language('en', preference)
            self.assertEqual(i18n.load_language(preference, {}), 'en')
            self.assertEqual(i18n.load_language(preference, {i18n.ENV_KEY: 'ru'}), 'ru')
            preference.write_text('broken', encoding='utf-8')
            self.assertEqual(i18n.load_language(preference, {}), 'ru')

    def test_complete_catalog(self):
        catalog = i18n.load_catalog('en')
        keys = set()
        for path in (ROOT / 'pc').glob('*.py'):
            if path.name == 'i18n.py':
                continue
            tree = ast.parse(path.read_text(encoding='utf-8'))
            parents = {id(child): node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.search('[А-Яа-яЁё]', node.value):
                    parent = parents.get(id(node))
                    self.assertIsInstance(parent, ast.Call, (path, node.lineno))
                    self.assertEqual(getattr(parent.func,'id',None), 'tr', (path,node.lineno))
                    keys.add(node.value)
        self.assertEqual(keys, set(catalog))
        for src, dst in catalog.items():
            self.assertTrue(dst.strip(), src)
            self.assertIsNone(re.search('[А-Яа-яЁё]', dst), dst)
            fields = lambda value: sorted(f for _,f,_,_ in string.Formatter().parse(value) if f is not None)
            self.assertEqual(fields(src), fields(dst), src)

    def test_locale_does_not_change_config_uart_or_csv(self):
        script = r'''
import sys, json, csv, io, hashlib, tkinter as tk
from pathlib import Path
sys.path.insert(0,'pc')
from app import HEADER, write_frame
from i18n import LANGUAGE
from lab import Lab, MODES
from presentation import PRESETS, HUNT_MODES, POISON_MODES, config_description
from link import decode, SIZE, Config
from genome import summary
from genome_guide import INTRO, EXPLANATION
from observations import PRESET_GUIDE
from usage_guide import UsageGuide
from replay import RecordedLog
# Tcl variables without opening a native window.
interp=tk.Tcl(); tk._default_root=interp
lab=Lab();lab.init_lab(); configs=[]
for name,cfg,_ in PRESETS:
 lab.preset_choice.set(name); lab.choose_preset(); result,mode=lab.draft_config(); configs.append([list(result),mode,result.command().hex()])
for i in range(len(HUNT_MODES)):
 for j in range(len(POISON_MODES)):
  lab.hunt_choice.set(HUNT_MODES[i]); lab.poison_choice.set(POISON_MODES[j]); cfg,mode=lab.draft_config(); configs.append([list(cfg),mode,cfg.command().hex()])
raw=Path('tests/packets.bin').read_bytes(); step,run,world=decode(raw[:SIZE]); out=io.StringIO(); w=csv.writer(out);w.writerow(HEADER);write_frame(w,(0,0,step,run,world,0))
print(json.dumps({'language':LANGUAGE,'presets':[n for n,_,_ in PRESETS],'modes':list(MODES),'hunting':list(HUNT_MODES),'poison':list(POISON_MODES),'config':configs,'csv':hashlib.sha256(out.getvalue().encode()).hexdigest(),'description':config_description(world.config),'genes':summary(7,world.config.flags),'help':INTRO},ensure_ascii=False))
'''
        def run(code):
            result = subprocess.run([sys.executable, '-c', script], cwd=ROOT, env=dict(os.environ, **{i18n.ENV_KEY:code}), check=True, capture_output=True, text=True, encoding='utf-8')
            return json.loads(result.stdout)
        ru,en=run('ru'),run('en')
        self.assertEqual(ru['config'],en['config'])
        self.assertEqual(ru['csv'],en['csv'])
        self.assertEqual(en['presets'][0],'Baseline world')
        self.assertEqual(ru['presets'][0],'Базовый мир')
        self.assertIn('Genome',en['genes'])
        self.assertIn('Геном',ru['genes'])
        for field in ('presets','modes','hunting','poison','description','genes','help'):
            self.assertNotEqual(ru[field],en[field])
            self.assertIsNone(re.search('[А-Яа-яЁё]', str(en[field])))

    def test_switch_refuses_active_connection(self):
        app = Mock()
        app.language_choice.get.return_value = 'English' if i18n.LANGUAGE=='ru' else 'Русский'
        for name in ('link','ser','file','batch'):
            for attr in ('link','ser','file','batch'): setattr(app,attr,None)
            setattr(app,name,object())
            with patch('app.messagebox.showwarning') as warning, patch('app.save_language') as save, patch('app.os.execve') as restart:
                App.change_language(app)
                warning.assert_called_once();save.assert_not_called();restart.assert_not_called()

    def test_switch_requires_confirmation_and_preserves_choice(self):
        app=Mock();app.language_choice.get.return_value='English' if i18n.LANGUAGE=='ru' else 'Русский'
        app.link=app.ser=app.file=app.batch=None
        dest='en' if i18n.LANGUAGE=='ru' else 'ru'
        with patch('app.messagebox.askyesno', return_value=False), patch('app.save_language') as save, patch('app.os.execve') as restart:
            App.change_language(app);save.assert_not_called();restart.assert_not_called()
        with patch('app.messagebox.askyesno', return_value=True), patch('app.save_language') as save, patch('app.os.execve') as restart:
            App.change_language(app); save.assert_called_once_with(dest)
            self.assertEqual(restart.call_args.args[2][i18n.ENV_KEY],dest)

if __name__ == '__main__':
    unittest.main()
