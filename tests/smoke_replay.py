"""Actual Tk smoke test: replay, seek, play, inspect, close without UART commands."""
import sys
import time
import tempfile
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from app import App
from link import Link
from test_host import FakePort
from test_replay import write_log, CAPTURES

root=tk.Tk(); errors=[]
root.report_callback_exception=lambda exc,val,tb:errors.append(str(val))
with patch.object(App,'poll',lambda self:None):
    app=App(root)
root.geometry('850x740')
root.update()
assert app.replay_btn.winfo_ismapped() and str(app.replay_btn.cget('state'))=='normal'
# A live world and staged parameters stay unchanged during playback.
app.accept_frame(CAPTURES[40])
port=FakePort();app.link=Link(port,0);app.link.ready=True
before=(app.last,app.signature(),app.link.queued,app.batch,tuple(port.tx))
app.replay_btn.invoke()
root.update()
player=app.replay_window
assert player.window.winfo_ismapped()
def wait_loaded():
    until=time.monotonic()+5
    while player.loading and time.monotonic()<until:
        root.update();time.sleep(.01)
    assert not player.loading
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'universe.csv';write_log(p)
    player.load(p);wait_loaded()
    assert len(player.log.frames)==6
    assert player.metrics[0].get()=='16/64'
    assert player.index==0
    assert [v.get() for v in player.ecology]==['12','4','4','0']
    for mode in ('Обычные и хищники','Ресурсы','Причины гибели','Популяция'):
        player.timeline_mode.set(mode);player.draw_timeline();root.update()
        assert player.chart.find_withtag('timeline')
    player.next.invoke();root.update();assert player.index==1
    player.slider.set(3);root.update();assert player.index==3
    player.last.invoke();root.update();assert player.metrics[0].get()=='2/64'
    assert player.index==5 and player.current.info.step==1500
    # click a displayed bacterium; inspect actual UID and energy
    ox,oy,side=player.map_geometry()
    b=next(c for c in player.current.cells if c.active)
    from types import SimpleNamespace
    player.select_cell(SimpleNamespace(x=ox+(b.x+.5)*side/256,y=oy+(b.y+.5)*side/256))
    assert f'UID {b.uid}' in player.detail.get()
    from highlight import MODES as HIGHLIGHT_MODES
    before=(player.index,player.selected,player.current)
    for mode in HIGHLIGHT_MODES:
        player.highlight_selector.mode.set(mode)
        player.highlight_selector.select.event_generate('<<ComboboxSelected>>')
        root.update()
        assert player.highlight_mode==mode and player.highlight_selector.winfo_ismapped()
        assert (player.index,player.selected,player.current)==before

    player.first.invoke();root.update();assert player.index==0
    assert player.selected is None
    player.speed.set('8×');player.toggle()
    assert player.playing and player.job is not None
    # Actual timer callback advances; capped gap ≤2s.
    until=time.monotonic()+3
    while player.index==0 and time.monotonic()<until:
        root.update();time.sleep(.01)
    assert player.index>0
    player.pause();k=player.index;root.update();assert not player.playing and player.job is None
    assert player.index==k
    # Invalid new file preserves the previous usable recording.
    bad=Path(d)/'series.csv';bad.write_text('run,step,alive\n1,400,9\n')
    player.load(bad);wait_loaded()
    assert player.log.path==p and 'Не удалось' in player.note.get()
    assert (app.last,app.signature(),app.link.queued,app.batch,tuple(port.tx))==before
    player.close();root.update();assert not player.window.winfo_exists()
app.link=None
app.replay_btn.invoke();root.update()
assert app.replay_window.window.winfo_ismapped()
app.replay_window.close()
assert not errors,errors
root.destroy();print('Actual replay Tk PASS')
