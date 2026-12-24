"""Actual Tk smoke test with recorded FPGA packets and a fake UART transport."""
from pathlib import Path
import tempfile
import csv
import tkinter as tk
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from app import App
from link import decode,SIZE,Link,Config
from lab import DEFAULT
from test_host import FakePort

root=tk.Tk(); errors=[]
root.report_callback_exception=lambda exc,val,tb:errors.append(str(val))
# The scripted smoke test injects frames directly; do not interleave the
# wall-clock UART timeout machinery with these artificial timestamps.
with patch.object(App,'poll',lambda self:None):
    app=App(root)
raw=Path(__file__).with_name('packets.bin').read_bytes()
frames=[decode(raw[i:i+SIZE]) for i in range(0,len(raw),SIZE)]
app.accept_frame(frames[0])
root.update_idletasks();root.update()
assert app.headline[0].get()=='16/64'
assert 'ожидает пуск' in app.run_state.get()
assert [v.get() for v in app.ecology]==['16','0','0','0']
assert not app.draft_dirty()
port=FakePort();app.link=Link(port,0);app.link.ready=True
app.preset_choice.set('Все функции');app.choose_preset()
assert app.draft_dirty()
app.update_controls(True)
assert str(app.buttons[0].cget('state'))=='disabled'
app.launch(False)
assert app.link.queued==DEFAULT.command()
assert app.await_world and app.wait_ack
assert 'Базовый мир' in app.current.get()
app.link.queued=None
app.wait_ack=False;app.last=None;app.clear_history()
app.accept_frame(frames[12])
assert not app.await_world and not app.draft_dirty()
assert app.link.queued is None
assert 'Все функции' in app.current.get()
assert [v.get() for v in app.ecology]==['12','4','4','0']
# A recording started before G contains the actual FPGA initial frame.
with tempfile.TemporaryDirectory() as d:
    path=str(Path(d)/'data.csv')
    with patch.object(app,'path',return_value=path):
        app.record()
    assert app.file
    app.command(b'G');assert app.link.queued==b'G'
    app.stop_record()
    with open(path,encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f));assert len(rows)==128
        assert {r['step'] for r in rows}=={'0'}
app.link.queued=None
# Read-only guide works while connected and from both entry points.
app.usage_btn.invoke();root.update()
guide=app.usage_guide
assert guide.window.winfo_ismapped() and guide.index==0
before=(app.signature(),app.last,app.link.queued,app.batch,app.await_world)
for i, word in enumerate(('Подготовить мир','Сохранять расстановку','Стоп серии','series_demo.csv','Снимок CSV')):
    guide.topics.selection_clear(0,'end')
    guide.topics.selection_set(i)
    guide.topics.event_generate('<<ListboxSelect>>')
    root.update()
    assert guide.index==i and word in guide.body.get('1.0','end')
    assert guide.window.grab_current() is None
    assert (app.signature(),app.last,app.link.queued,app.batch,app.await_world)==before
guide.window.destroy()
app.research();root.update()
app.research_help.invoke();root.update()
assert app.usage_guide.index==1 and app.usage_guide.window.winfo_ismapped()
assert (app.signature(),app.last,app.link.queued,app.batch,app.await_world)==before
app.usage_guide.window.destroy()
app.dialog.destroy()

# The new research window can start and stop a series and remains open.
app.research()
app.update_research_controls(True)
assert str(app.research_start.cget('state'))=='normal'
assert app.research_start.cget('text')=='Запустить серию опытов'
with tempfile.TemporaryDirectory() as d:
    path=str(Path(d)/'series.csv')
    with patch.object(app,'path',return_value=path):
        app.research_start.invoke()
    assert app.batch and app.link.queued==DEFAULT.command()
    assert app.dialog.winfo_exists()
    assert str(app.research_stop.cget('state'))=='normal'
    app.link.queued=None
    app.wait_ack=False
    app.accept_frame(frames[12])
    assert app.link.queued==b'G'
    app.research_stop.invoke()
    assert app.batch is None and app.link.queued is None
app.dialog.destroy()
app.link=None
app.accept_frame(frames[13]);root.update()
app.brightness.set(30);app.draw()
app.research();root.update()
assert str(app.research_start.cget('state'))=='disabled'
assert str(app.research_stop.cget('state'))=='disabled'
assert app.dialog.winfo_ismapped()
app.new_seed();assert 0<int(app.values[1].get())<2**32
assert 'заданный' in app.research_label.get()
app.preset(DEFAULT);assert app.values[0].get()==str(DEFAULT.layout)
app.dialog.destroy()
app.research();root.update()
assert app.dialog.winfo_reqheight()<=root.winfo_screenheight()
app.dialog.destroy()
app.analysis();root.update()
for mode in ('Гены','Причины гибели','Популяция','Обычные и хищники','Ресурсы'):
    app.graph_kind.set(mode);app.render_analysis();root.update()
app.genealogy();root.update();assert app.tree.get_children()
uid=next(c[9] for c in app.last[4].cells if c[3])
app.tree.selection_set(f'cell:{uid}');app.select_tree();root.update();assert app.focus_id==uid
from highlight import MODES as HIGHLIGHT_MODES
before=(app.last,app.link.queued,app.focus_id)
for mode in HIGHLIGHT_MODES:
    app.highlight_selector.mode.set(mode)
    app.highlight_selector.select.event_generate('<<ComboboxSelected>>')
    root.update()
    assert app.highlight_mode==mode and app.highlight_selector.winfo_ismapped()
    assert (app.last,app.link.queued,app.focus_id)==before

# A full world exposes every founder, then a smaller world resets the filter.
app.accept_frame(frames[53]);root.update()
assert len(app.tree.get_children())==64 and 'root:63' in app.tree.get_children()
app.tree_founder.set('63');app.render_genealogy()
app.accept_frame(frames[41]);root.update()
assert app.tree_founder.get()=='Все линии'
assert len(app.tree.get_children())==1
app.use_current()
assert [v.get() for v in app.values[6:9]]==['1','0','1']
assert app.draft_config()[0]==frames[41][2].config
# New values are transmitted and verified before enabling start.
app.link=Link(FakePort(),0);app.link.ready=True
app.values[8].set('255')
app.update_controls(True)
assert str(app.buttons[0].cget('state'))=='disabled'
app.launch()
assert app.link.queued==frames[45][2].config.command()
app.link.queued=None;app.wait_ack=False
app.accept_frame(frames[45])
assert not app.await_world and not app.draft_dirty()
assert app.link.queued is None
app.link=None
app.diagnostics();root.update()
app.tree_window.destroy();app.viewer.destroy();app.diagnostic_window.destroy()
root.geometry('850x740');root.update()
print('Main window min:',root.winfo_width(),root.winfo_height(),'canvas',app.canvas.winfo_height(),'prepare',app.prepare_btn.winfo_ismapped())
assert app.prepare_btn.winfo_ismapped()
assert app.research_btn.winfo_ismapped()
assert all(b.winfo_ismapped() for b in app.rule_help_buttons)
assert app.usage_btn.winfo_ismapped()
app.usage_btn.invoke();root.update()
assert app.usage_guide.window.winfo_ismapped()
app.usage_guide.window.destroy()
# Help must be readable, non-modal, and never submit changes to the board.
signature=app.signature();last=app.last
for i,b in enumerate(app.rule_help_buttons):
    b.invoke();root.update()
    guide=app.rule_guide
    assert guide.index==i and guide.window.winfo_ismapped()
    assert len(guide.canvas.find_all())>=5
    assert 'Включено:' in guide.body.get('1.0','end')
    assert guide.window.grab_current() is None
    assert app.last is last and app.signature()==signature
guide.window.destroy();root.update()
app.rule_help_buttons[4].invoke();root.update()
assert app.rule_guide.index==4
app.rule_guide.window.destroy()
# Each help button opens the corresponding currently selected mode.
from presentation import HUNT_MODES, POISON_MODES
from observations import HUNT_GUIDE, POISON_GUIDE, PRESET_GUIDE, INITIAL_GUIDE, TIME_GUIDE
for kind,var,modes,indices in (('hunt',app.hunt_choice,HUNT_MODES,HUNT_GUIDE),('poison',app.poison_choice,POISON_MODES,POISON_GUIDE)):
    saved=var.get()
    for mode,index in zip(modes,indices):
        var.set(mode)
        before=app.signature()
        app.mode_help_buttons[kind].invoke();root.update()
        assert app.rule_guide.index==index
        assert 'Что смотреть:' in app.rule_guide.body.get('1.0','end')
        assert app.last is last and app.signature()==before
    var.set(saved)
for button,index in ((app.preset_help,PRESET_GUIDE),(app.initial_help,INITIAL_GUIDE),(app.time_help,TIME_GUIDE)):
    button.invoke();root.update()
    assert app.rule_guide.index==index
    assert 'Что смотреть:' in app.rule_guide.body.get('1.0','end')
    assert app.last is last and app.signature()==signature
app.rule_guide.window.destroy()

app.prepare_btn.hover_hint.show()
root.update()
assert app.prepare_btn.hover_hint.popup.winfo_ismapped()
app.prepare_btn.hover_hint.hide()
assert app.prepare_btn.hover_hint.popup is None
assert app.canvas.winfo_height()>120
app.disconnect();root.update()
assert not errors,errors
root.destroy();print('Actual Tk smoke PASS')
