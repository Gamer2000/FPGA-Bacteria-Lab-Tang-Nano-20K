"""Offline CSV playback. No UART, FPGA writes, or model recomputation."""
from i18n import tr
import csv
import math
import os
import queue
import threading
from pathlib import Path
from typing import NamedTuple, Optional
from bisect import bisect_right
from evolution import Evolution, measure, mutation_code
from evolution_view import EvolutionWindow
from genome import summary as genome_summary, mutation_text
from genome_guide import GenomeGuide
from highlight import LINEAGE, GENOME, HighlightSelector, matches_group, draw_group_ring, genome_group_detail
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from presentation import Ecology, ECO_LABELS, population_split, death_breakdown, death_text, display_number, HUNT_MODES, POISON_MODES, lineage_population, lineage_detail

REQUIRED = ('frame','unix_time','step','id','x','y','type','active','energy',
            'generation','births','max_generation')
FRAME_ROWS = 128
MAX_LINE = 65536
BACKGROUND = '#10201e'
COLORS = {'bacteria':'#65df91','food':'#e7b64c','poison':'#ff555e',
          'hunter':'#ff72ba','remains':'#bac1ba'}


class FrameIndex(NamedTuple):
    offset: int
    end: int
    key: tuple
    step: int
    session: str
    alive: int
    food: int
    births: int
    peak: int
    ecology: Ecology
    deaths: tuple
    evolution: Evolution


class Cell(NamedTuple):
    slot: int
    x: int
    y: int
    active: bool
    energy: int
    generation: int
    signal: Optional[int]
    genes: Optional[int]
    uid: Optional[int]
    parent: Optional[int]
    founder: Optional[int]
    remains: bool
    mutation: Optional[str]


class Food(NamedTuple):
    x: int
    y: int
    active: bool
    toxic: bool


class ReplayFrame(NamedTuple):
    info: FrameIndex
    cells: list
    food: list
    settings: dict
    counters: dict


def split_row(raw):
    raw = raw.rstrip(b'\r\n')
    # Fast path for the native writer; standard quoted single-line CSV also works.
    if b'"' not in raw:
        return raw.split(b',')
    return [s.encode('utf-8') for s in next(csv.reader([raw.decode('utf-8')], strict=True))]


def bounded_int(value, lo, hi, label):
    n = int(value)
    if not lo <= n <= hi:
        raise ValueError(tr('Некорректное значение {0}: {1}').format(format(label, ''), format(n, '')))
    return n


class RecordedLog:
    """One compact index entry per saved frame; object rows read on demand."""
    def __init__(self, path, progress=None, cancelled=None):
        self.path = Path(path)
        self.frames = []
        self.segment_starts = []
        self.warning = ''
        self.columns = {}
        # Capture length at open: appended frames do not move the playback range.
        with self.path.open('rb') as f:
            self.size = os.fstat(f.fileno()).st_size
            header = f.readline(MAX_LINE + 1)
            if len(header)>MAX_LINE:
                raise ValueError(tr('Слишком длинный заголовок CSV.'))
            names = next(csv.reader([header.decode('utf-8-sig').strip()]))
            if len(set(names)) != len(names) or not set(REQUIRED).issubset(names):
                raise ValueError(tr('Нужен снимок snapshot_*.csv или журнал universe_*.csv FPGA Bacteria Lab. Итоги series_*.csv не содержат координат.'))
            self.columns = {name:i for i,name in enumerate(names)}
            self.width = len(names)
            c=self.columns
            key_indices=tuple(c[k] for k in ('session','frame','unix_time','step') if k in c)
            self.key_indices=key_indices
            # Verify row structure, ordering, and key while indexing. Ignore only
            # the incomplete/damaged tail, with an explicit warning; no resynthesis.
            while f.tell()<self.size:
                if cancelled and cancelled():
                    raise InterruptedError()
                start=f.tell()
                key=None
                alive=food=poison=carriers=remains=0
                genes_known=remains_known=True
                evolution_cells=[]
                try:
                    for i in range(FRAME_ROWS):
                        line=f.readline(min(MAX_LINE+1,self.size-f.tell()))
                        if not line:
                            raise ValueError(tr('неполный кадр'))
                        if len(line)>MAX_LINE:
                            raise ValueError(tr('слишком длинная строка'))
                        row=split_row(line)
                        if len(row)!=self.width:
                            raise ValueError(tr('неполная или повреждённая строка'))
                        k=tuple(row[j] for j in key_indices)
                        if i==0:
                            key=k
                            step=bounded_int(row[c['step']],0,0xffffffff,'step')
                            session=row[c['session']].decode('utf-8') if 'session' in c else '—'
                            births=bounded_int(row[c['births']],0,0xffffffff,'births')
                            peak=bounded_int(row[c['max_generation']],0,0xffffffff,'max_generation')
                            def optional(name,hi):
                                return bounded_int(row[c[name]],0,hi,name) if name in c and row[c[name]] else None
                            flags=optional('flags',31)
                            initial=optional('initial_bacteria',64)
                            kills=optional('kills',0xffffffff)
                            toxins=optional('poisoned',0xffffffff)
                        elif k!=key:
                            raise ValueError(tr('нарушена граница кадра'))
                        if int(row[c['id']]) != i%64:
                            raise ValueError(tr('нарушен порядок объектов'))
                        active=bounded_int(row[c['active']],0,1,'active')
                        typ=row[c['type']]
                        if i<64:
                            if typ!=b'bacteria':raise ValueError(tr('ожидалась бактерия'))
                            alive+=active
                            if active:
                                dna=bounded_int(row[c['genes']],0,255,'genes') if 'genes' in c and row[c['genes']] else None
                                if dna is not None:carriers+=bool(dna&4)
                                else:genes_known=False
                                founder=bounded_int(row[c['founder']],0,63,'founder') if 'founder' in c and row[c['founder']] else None
                                m=mutation_code(row[c['mutation']].decode('utf-8')) if 'mutation' in c and row[c['mutation']] else None
                                evolution_cells.append((founder,dna,m))
                            if 'remains' in c and row[c['remains']]:
                                remains+=bounded_int(row[c['remains']],0,1,'remains')
                            else:remains_known=False
                        else:
                            if typ not in (b'food',b'poison'):raise ValueError(tr('ожидалась пища или яд'))
                            food+=active*(typ==b'food')
                            poison+=active*(typ==b'poison')
                        bounded_int(row[c['x']],0,255,'x')
                        bounded_int(row[c['y']],0,255,'y')
                except (ValueError,UnicodeError,csv.Error,IndexError) as exc:
                    self.warning=tr('Чтение остановлено после {0} полных кадров: {1}.').format(format(len(self.frames), ''), format(exc, ''))
                    break
                ordinary,hunters=population_split(alive,carriers if genes_known else None,flags)
                ecology=Ecology(ordinary,hunters,poison,remains if remains_known else None)
                deaths=death_breakdown(initial,births,alive,kills,toxins)
                if not self.frames or self.frames[-1].session!=session or self.frames[-1].step>step:
                    self.segment_starts.append(len(self.frames))
                self.frames.append(FrameIndex(start,f.tell(),key,step,session,alive,food,births,peak,ecology,deaths,measure(evolution_cells)))
                if progress and len(self.frames)%128==0:
                    progress(f.tell()/max(1,self.size),len(self.frames))
        if not self.frames:
            raise ValueError(self.warning or tr('В файле нет полных кадров.'))
        if progress:progress(1,len(self.frames))

    def read(self,index):
        info=self.frames[index]
        c=self.columns
        with self.path.open('rb') as f:
            f.seek(info.offset)
            raw=f.read(info.end-info.offset)
        rows=[split_row(line) for line in raw.splitlines()]
        if len(rows)!=FRAME_ROWS or any(len(r)!=self.width or tuple(r[j] for j in self.key_indices)!=info.key for r in rows):
            raise ValueError(tr('Файл изменился после загрузки. Откройте его заново.'))
        def get(r,name,default=None):
            return r[c[name]].decode('utf-8') if name in c and r[c[name]] else default
        def num(r,name,lo=0,hi=0xffffffff,default=None):
            v=get(r,name)
            return default if v is None else bounded_int(v,lo,hi,name)
        cells=[];food=[]
        for i,r in enumerate(rows):
            x=num(r,'x',0,255);y=num(r,'y',0,255)
            active=bool(num(r,'active',0,1))
            if num(r,'id',0,63)!=i%64:
                raise ValueError(tr('Файл изменился: неверный ID объекта.'))
            if i<64:
                if get(r,'type')!='bacteria':raise ValueError(tr('Неверный тип объекта.'))
                cells.append(Cell(i,x,y,active,num(r,'energy',0,255,0),num(r,'generation',default=0),
                                  num(r,'signal',0,255),num(r,'genes',0,255),num(r,'uid',0,65535),
                                  num(r,'parent_uid',0,65535),num(r,'founder',0,63),
                                  bool(num(r,'remains',0,1,0)),get(r,'mutation')))
            else:
                typ=get(r,'type')
                if typ not in ('food','poison'):raise ValueError(tr('Неверный тип объекта.'))
                food.append(Food(x,y,active,typ=='poison'))
        if info.alive!=sum(b.active for b in cells) or info.food!=sum(p.active and not p.toxic for p in food):
            raise ValueError(tr('Файл изменился после загрузки. Откройте его заново.'))
        settings={k:num(rows[0],k) for k in ('layout','behavior','flags','period','crisis','limit',
                                               'initial_bacteria','initial_food','initial_energy','hunt_mode','poison_mode','poison_count','poison_period') if k in c}
        counters={k:num(rows[0],k) for k in ('kills','poisoned','recycled') if k in c}
        active_cells=[b for b in cells if b.active]
        carriers=sum(bool(b.genes&4) for b in active_cells) if all(b.genes is not None for b in active_cells) else None
        ordinary,hunters=population_split(info.alive,carriers,settings.get('flags'))
        remains=sum(b.remains for b in cells) if 'remains' in c and all(r[c['remains']] for r in rows[:64]) else None
        eco=Ecology(ordinary,hunters,sum(p.active and p.toxic for p in food),remains)
        deaths=death_breakdown(settings.get('initial_bacteria'),info.births,info.alive,counters.get('kills'),counters.get('poisoned'))
        if info.ecology!=eco or info.deaths!=deaths or info.evolution!=measure((b.founder,b.genes,mutation_code(b.mutation)) for b in active_cells):
            raise ValueError(tr('Файл изменился после загрузки. Откройте его заново.'))
        return ReplayFrame(info,cells,food,settings,counters)


def elapsed(step):
    sec=step//10
    return f'{sec//3600:02d}:{sec//60%60:02d}:{sec%60:02d}.{step%10}'


def timeline_series(kind):
    if kind==tr('Обычные и хищники'):
        return ((tr('Обычные'),COLORS['bacteria'],lambda f:f.ecology.ordinary),
                (tr('Хищники'),COLORS['hunter'],lambda f:f.ecology.hunters))
    if kind==tr('Ресурсы'):
        return ((tr('Пища'),COLORS['food'],lambda f:f.food),
                (tr('Яд'),COLORS['poison'],lambda f:f.ecology.poison),
                (tr('Останки'),COLORS['remains'],lambda f:f.ecology.remains))
    if kind==tr('Причины гибели'):
        return ((tr('Всего'),'#e1e9e7',lambda f:f.deaths[0]),(tr('Голод*'),'#f4bd50',lambda f:f.deaths[1]),
                (tr('Отравление'),COLORS['poison'],lambda f:f.deaths[2]),(tr('Охота'),COLORS['hunter'],lambda f:f.deaths[3]))
    return ((tr('Живые'),COLORS['bacteria'],lambda f:f.alive),(tr('Пища'),COLORS['food'],lambda f:f.food))

def timeline_bins(frames,getter,left,right):
    """Min/max and last value per pixel, without bridging unavailable data or resets."""
    bins={}; previous=None; segment=0
    n=len(frames)
    for i,f in enumerate(frames):
        value=getter(f)
        if previous is not None and (f.session!=previous.session or f.step<previous.step):
            segment+=1
        previous=f
        if value is None:
            segment+=1
            continue
        x=left+round(i*(right-left)/max(1,n-1))
        old=bins.get(x)
        if old is not None and old[3]==segment:
            bins[x]=(min(old[0],value),max(old[1],value),value,segment)
        else:
            bins[x]=(value,value,value,segment)
    return bins


class ReplayWindow:
    """Independent player. The only reference to the host is its Tk root."""
    def __init__(self,root,path=None):
        self.window=d=tk.Toplevel(root)
        d.title(tr('Просмотр записи · FPGA Bacteria Lab'))
        d.geometry(f'{min(960,d.winfo_screenwidth()-40)}x{min(700,d.winfo_screenheight()-70)}')
        d.minsize(720,550)
        d.protocol('WM_DELETE_WINDOW',self.close)
        self.log=self.current=None
        self.evolution_window=None
        self.index=0
        self.selected=None
        self.highlight_mode=LINEAGE
        self.playing=False
        self.job=self.poll_job=None
        self.cancel_event=None
        self.loading=False
        self.updating=False
        self.results=queue.Queue()
        self.token=0
        self.speed=tk.StringVar(value='1×')
        self.file_label=tk.StringVar(value=tr('Откройте снимок или журнал мира'))
        self.note=tk.StringVar(value=tr('Просмотр без подключения FPGA'))
        self.position=tk.StringVar(value=tr('Кадр 0 / 0'))
        self.metrics=[tk.StringVar(value='—') for _ in range(5)]
        self.ecology=[tk.StringVar(value='—') for _ in ECO_LABELS]
        self.deaths=tk.StringVar(value=death_text((None,)*4))
        self.timeline_mode=tk.StringVar(value=tr('Популяция'))
        self.chart_left=29
        self.detail=tk.StringVar(value=tr('Щёлкните по живой бактерии на карте.'))
        self.settings=tk.StringVar(value='')
        self.counts=tk.StringVar(value='')
        panel=ttk.Frame(d,padding=10)
        panel.pack(fill='both',expand=True)
        bar=ttk.Frame(panel);bar.pack(fill='x',pady=(0,8))
        ttk.Button(bar,text=tr('Открыть CSV…'),command=self.open_file).pack(side='left')
        ttk.Label(bar,textvariable=self.file_label).pack(side='left',padx=9,fill='x',expand=True)
        ttk.Button(bar,text=tr('Закрыть'),command=self.close).pack(side='right')
        ttk.Button(bar,text=tr('Эволюция…'),command=self.evolution).pack(side='right',padx=5)
        stats=ttk.Frame(panel);stats.pack(fill='x',pady=(0,8))
        for i,(label,value) in enumerate(zip((tr('Живые / 64'),tr('Пища'),tr('Рождения'),tr('Поколение'),tr('Время мира ≈')),self.metrics)):
            stats.columnconfigure(i,weight=1,uniform='rmetric')
            item=ttk.Frame(stats,relief='ridge',padding=(7,4));item.grid(row=0,column=i,sticky='ew',padx=2)
            ttk.Label(item,text=label).pack(anchor='w')
            ttk.Label(item,textvariable=value,font=('TkDefaultFont',16,'bold')).pack(anchor='w')
        ecology_bar=ttk.Frame(panel);ecology_bar.pack(fill='x',pady=(0,3))
        for i,(label,value) in enumerate(zip(ECO_LABELS,self.ecology)):
            ecology_bar.columnconfigure(i,weight=1,uniform='reco')
            item=ttk.Frame(ecology_bar,relief='ridge',padding=(6,3))
            item.grid(row=0,column=i,sticky='ew',padx=2)
            ttk.Label(item,text=label).pack(side='left')
            ttk.Label(item,textvariable=value,font=('TkDefaultFont',10,'bold')).pack(side='right',padx=(4,0))
        ttk.Label(panel,textvariable=self.deaths).pack(anchor='w',pady=(0,5))
        # Reserve playback controls first; the map absorbs resizing.
        middle=ttk.Frame(panel)
        sidebar=ttk.Frame(middle,width=255,padding=(10,0,0,0))
        sidebar.pack(side='right',fill='y');sidebar.pack_propagate(False)
        scroll=ttk.Scrollbar(sidebar,orient='vertical')
        scroll.pack(side='right',fill='y')
        side_canvas=tk.Canvas(sidebar,highlightthickness=0,bd=0,
                              bg=ttk.Style(d).lookup('TFrame','background') or '#f0f0f0',
                              yscrollcommand=scroll.set)
        side_canvas.pack(side='left',fill='both',expand=True)
        scroll.configure(command=side_canvas.yview)
        side=ttk.Frame(side_canvas)
        sid=side_canvas.create_window(0,0,window=side,anchor='nw')
        side.bind('<Configure>',lambda _:side_canvas.configure(scrollregion=side_canvas.bbox('all')))
        side_canvas.bind('<Configure>',lambda e:side_canvas.itemconfigure(sid,width=e.width))
        ttk.Label(side,textvariable=self.position,font=('TkDefaultFont',11,'bold'),wraplength=230).pack(anchor='w')
        ttk.Separator(side).pack(fill='x',pady=6)
        ttk.Label(side,text=tr('Выбранная бактерия'),font=('TkDefaultFont',10,'bold')).pack(anchor='w')
        ttk.Button(side,text=tr('Гены…'),command=self.show_genomes).pack(fill='x',pady=(2,0))
        ttk.Label(side,textvariable=self.detail,wraplength=230,justify='left').pack(anchor='w',pady=(3,8))
        ttk.Separator(side).pack(fill='x',pady=5)
        ttk.Label(side,text=tr('Параметры записи'),font=('TkDefaultFont',10,'bold')).pack(anchor='w')
        ttk.Label(side,textvariable=self.settings,wraplength=230,justify='left').pack(anchor='w',pady=(3,5))
        ttk.Label(side,textvariable=self.counts,wraplength=230,justify='left').pack(anchor='w')
        mapbox=ttk.Frame(middle);mapbox.pack(side='left',fill='both',expand=True)
        self.canvas=tk.Canvas(mapbox,bg='#0b171b',highlightthickness=0,width=430,height=350)
        self.canvas.bind('<Configure>',lambda _:self.draw())
        self.canvas.bind('<Button-1>',self.select_cell)
        self.highlight_selector=HighlightSelector(mapbox,self.set_highlight)
        self.highlight_selector.pack(side='bottom',fill='x',pady=(3,0))
        legend=ttk.Frame(mapbox);legend.pack(side='bottom',fill='x',pady=(4,0))
        for key,label in (('bacteria',tr('Бактерия')),('food',tr('Пища')),('poison',tr('Яд')),('hunter',tr('Хищник')),('remains',tr('Останки'))):
            mark=tk.Canvas(legend,width=12,height=12,highlightthickness=0,bg=BACKGROUND)
            if key=='remains':mark.create_text(6,6,text='×',fill=COLORS[key])
            else:mark.create_oval(2,2,10,10,fill=COLORS[key],outline='')
            mark.pack(side='left',padx=(1,3));ttk.Label(legend,text=label).pack(side='left',padx=(0,5))
        self.canvas.pack(fill='both',expand=True)
        # Timeline only displays actually stored populations, not invented frames.
        bottom=ttk.Frame(panel);bottom.pack(side='bottom',fill='x')
        graphbar=ttk.Frame(bottom);graphbar.pack(fill='x',pady=(4,0))
        ttk.Label(graphbar,text=tr('График записи')).pack(side='left',padx=(0,6))
        self.timeline_selector=ttk.Combobox(graphbar,textvariable=self.timeline_mode,
                             values=(tr('Популяция'),tr('Обычные и хищники'),tr('Ресурсы'),tr('Причины гибели')),
                             width=23,state='readonly')
        self.timeline_selector.pack(side='left')
        self.timeline_selector.bind('<<ComboboxSelected>>',lambda _:self.draw_timeline())
        ttk.Label(graphbar,text=tr('По сохранённым кадрам')).pack(side='right')
        self.chart=tk.Canvas(bottom,height=78,bg=BACKGROUND,highlightthickness=0)
        self.chart.pack(fill='x',pady=(8,0))
        self.chart.bind('<Configure>',lambda _:self.draw_timeline())
        self.chart.bind('<Button-1>',self.click_timeline)
        self.slider=ttk.Scale(bottom,from_=0,to=1,command=self.slider_changed)
        self.slider.pack(fill='x',pady=(3,4))
        controls=ttk.Frame(bottom);controls.pack(fill='x')
        self.first=ttk.Button(controls,text=tr('В начало'),command=lambda:self.seek(0,True))
        self.prev=ttk.Button(controls,text=tr('Назад'),command=lambda:self.seek(self.index-1,True))
        self.play=ttk.Button(controls,text=tr('Воспроизвести'),command=self.toggle)
        self.next=ttk.Button(controls,text=tr('Вперёд'),command=lambda:self.seek(self.index+1,True))
        self.last=ttk.Button(controls,text=tr('В конец'),command=lambda:self.seek(len(self.log.frames)-1,True) if self.log else None)
        for btn in (self.first,self.prev,self.play,self.next,self.last):
            btn.pack(side='left',padx=(0,4))
        ttk.Label(controls,text=tr('Скорость')).pack(side='left',padx=(8,4))
        ttk.Combobox(controls,textvariable=self.speed,values=('0.25×','0.5×','1×','2×','4×','8×'),
                     width=6,state='readonly').pack(side='left')
        note=ttk.Label(bottom,textvariable=self.note,wraplength=890,justify='left')
        note.pack(anchor='w',pady=(6,0))
        bottom.bind('<Configure>',lambda e:note.configure(wraplength=max(200,e.width-8)))
        middle.pack(fill='both',expand=True)
        self.update_buttons()
        self.draw()
        self.draw_timeline()
        if path:self.load(path)

    def open_file(self):
        path=filedialog.askopenfilename(parent=self.window,title=tr('Открыть запись мира'),
                                       filetypes=[('CSV','*.csv'),(tr('Все файлы'),'*')])
        if path:self.load(path)

    def load(self,path):
        self.pause()
        if self.cancel_event:self.cancel_event.set()
        if self.poll_job:self.window.after_cancel(self.poll_job);self.poll_job=None
        self.token+=1;token=self.token
        stop=self.cancel_event=threading.Event()
        self.loading=True
        self.file_label.set(Path(path).name)
        self.note.set(tr('Индексирую запись…'))
        self.update_buttons()
        out=self.results
        def worker():
            try:
                log=RecordedLog(path,lambda done,n:out.put((token,'progress',(done,n))),stop.is_set)
                if not stop.is_set():out.put((token,'done',log))
            except InterruptedError:pass
            except (OSError,ValueError,UnicodeError,csv.Error,IndexError) as exc:
                if not stop.is_set():out.put((token,'error',str(exc)))
        threading.Thread(target=worker,daemon=True).start()
        self.poll_job=self.window.after(30,self.poll_worker)

    def poll_worker(self):
        self.poll_job=None
        while True:
            try:token,kind,value=self.results.get_nowait()
            except queue.Empty:break
            if token!=self.token:continue
            if kind=='progress':
                done,n=value;self.note.set(tr('Индексирую запись… {0}, кадров {1}').format(format(done, '.0%'), format(n, '')))
            elif kind=='error':
                self.loading=False
                self.file_label.set(self.log.path.name if self.log else tr('Файл не открыт'))
                self.note.set(tr('Не удалось открыть: ')+value)
                self.update_buttons()
            elif kind=='done':
                self.log=value;self.loading=False;self.current=None;self.selected=None;self.index=0
                self.slider.configure(from_=0,to=max(1,len(value.frames)-1))
                self.seek(0);self.draw_timeline()
                self.note.set(value.warning or tr('Открыто {0} кадров. Поле сигнала не записано в CSV; карта показывает сохранённые объекты.').format(format(len(value.frames), '')))
        if self.loading:self.poll_job=self.window.after(30,self.poll_worker)

    def update_buttons(self):
        ok=not self.loading and self.log is not None
        n=len(self.log.frames) if ok else 0
        for button,active in ((self.first,ok and self.index>0),(self.prev,ok and self.index>0),
                              (self.next,ok and self.index<n-1),(self.last,ok and self.index<n-1),
                              (self.play,ok and n>1)):
            button.configure(state='normal' if active else 'disabled')
        self.slider.state(['!disabled'] if ok and n>1 else ['disabled'])
        self.play.configure(text=tr('Пауза') if self.playing else tr('Воспроизвести'))

    def seek(self,index,pause=False):
        if self.loading or not self.log:return
        if pause:self.pause()
        index=max(0,min(int(index),len(self.log.frames)-1))
        if self.current is not None and index==self.index:
            self.update_buttons();return
        try:frame=self.log.read(index)
        except (OSError,ValueError,UnicodeError,csv.Error,IndexError) as exc:
            self.pause();self.note.set(tr('Ошибка кадра: ')+str(exc));return
        if self.current and (frame.info.session!=self.current.info.session or frame.info.step<self.current.info.step and frame.info.session=='—'):
            self.selected=None
        self.current=frame;self.index=index
        self.updating=True
        try:self.slider.set(index)
        finally:self.updating=False
        i=frame.info
        for var,v in zip(self.metrics,(f'{i.alive}/64',i.food,i.births,i.peak,elapsed(i.step))):
            var.set(str(v))
        for var,v in zip(self.ecology,i.ecology):
            var.set(display_number(v))
        self.deaths.set(death_text(i.deaths))
        self.position.set(tr('Кадр записи {0} / {1}\nШаг {2} · опыт {3}').format(format(index + 1, ''), format(len(self.log.frames), ''), format(i.step, ''), format(i.session, '')))
        s=frame.settings
        labels=[tr('Цена способностей'),tr('Яд'),tr('Останки'),tr('Хищничество'),tr('Диффузия')]
        rules=tr('Правила: ')+(', '.join(v for j,v in enumerate(labels) if (s.get('flags') or 0)&(1<<j)) or tr('нет')) if 'flags' in s else tr('Правила не записаны')
        self.settings.set('\n'.join([
            tr('Начало: {0} бак. · {1} порц. · E={2}').format(format(s['initial_bacteria'], ''), format(s['initial_food'], ''), format(s['initial_energy'], '')) if all(k in s for k in ('initial_bacteria','initial_food','initial_energy')) else tr('Начальные условия не записаны'),
            f'Seed: {s["layout"]} / {s["behavior"]}' if 'layout' in s and 'behavior' in s else tr('Seed не записаны'),
            tr('Пополнение: {0} · кризис: {1} · предел: {2}').format(format(s['period'] or tr('выкл.'), ''), format(s['crisis'] or tr('нет'), ''), format(s['limit'] or tr('нет'), '')) if all(k in s for k in ('period','crisis','limit')) else '',
            rules,
            tr('Охота: ')+(HUNT_MODES[s['hunt_mode']] if s.get('hunt_mode') in range(4) else tr('режим не записан')) if (s.get('flags') or 0)&8 else '',
            tr('Яд: ')+(POISON_MODES[s['poison_mode']] + tr(' · мест {0}').format(format(s.get('poison_count', '—'), '')) + (tr(' · возврат {0} шаг.').format(format(s.get('poison_period', '—'), '')) if s['poison_mode']==1 else '') if s.get('poison_mode') in range(3) else tr('режим не записан')) if (s.get('flags') or 0)&2 else '']))
        counter=frame.counters
        self.counts.set(tr('Останков съедено: ')+display_number(counter.get('recycled'))+
                        tr('\n* Голод — расчёт по счётчикам. «—» — данные отсутствуют или не согласуются.'))
        self.draw();self.draw_timeline(cursor_only=True);self.update_buttons()
        if self.evolution_window and self.evolution_window.window.winfo_exists():self.evolution_window.refresh()

    def evolution_source(self):
        if not self.log or self.current is None:return [],-1,tr('Нет записи'),None
        starts=self.log.segment_starts
        n=bisect_right(starts,self.index)-1;start=starts[n]
        end=starts[n+1] if n+1<len(starts) else len(self.log.frames)
        return self.log.frames[start:end],self.index-start,tr('Запись · опыт {0} · часть {1}/{2}').format(format(self.current.info.session, ''), format(n + 1, ''), format(len(starts), '')), (id(self.log),start,end)

    def show_genomes(self):
        f=self.current
        b=next((c for c in f.cells if c.active and self.cell_key(c)==self.selected),None) if f else None
        self.genome_guide=GenomeGuide(self.window,b.genes if b else None,f.settings.get('flags') if f else None)

    def evolution(self):
        view=self.evolution_window
        if view and view.window.winfo_exists():view.window.lift()
        else:self.evolution_window=EvolutionWindow(self.window,self.evolution_source)

    def slider_changed(self,value):
        if not self.updating:self.seek(round(float(value)),True)

    def toggle(self):
        if self.playing:self.pause();return
        if not self.log or self.loading or len(self.log.frames)<2:return
        if self.index==len(self.log.frames)-1:self.seek(0)
        self.playing=True;self.update_buttons();self.schedule()

    def schedule(self):
        if not self.playing:return
        if self.index>=len(self.log.frames)-1:self.pause();return
        a,b=self.log.frames[self.index:self.index+2]
        diff=b.step-a.step if a.session==b.session else 2
        # 10 world ticks/s; cap long gaps to keep playback navigable.
        speed=float(self.speed.get().rstrip('×'))
        delay=max(20,min(2000,round(max(1,diff)*100/speed)))
        self.job=self.window.after(delay,self.advance)

    def advance(self):
        self.job=None
        if not self.playing:return
        old=self.index
        self.seek(self.index+1)
        if self.index==old:self.pause()
        else:self.schedule()

    def pause(self):
        self.playing=False
        if self.job is not None:
            self.window.after_cancel(self.job);self.job=None
        self.update_buttons()

    def map_geometry(self):
        w,h=self.canvas.winfo_width(),self.canvas.winfo_height()
        side=min(w,h)-12
        return (w-side)/2,(h-side)/2,side

    def cell_key(self,b):
        return ('uid',b.uid) if b.uid is not None and b.uid!=65535 else ('slot',b.slot)

    def select_cell(self,event):
        if not self.current:return
        ox,oy,side=self.map_geometry()
        if side<=0:return
        best=min(((math.hypot(event.x-(ox+(b.x+.5)*side/256),event.y-(oy+(b.y+.5)*side/256)),b.slot,b)
                  for b in self.current.cells if b.active),default=None)
        self.selected=self.cell_key(best[2]) if best and best[0]<=15 else None
        self.draw()

    def set_highlight(self,mode):
        self.highlight_mode=mode
        self.draw()

    def draw(self):
        c=self.canvas;c.delete('all')
        ox,oy,side=self.map_geometry()
        if side<2:return
        c.create_rectangle(ox,oy,ox+side,oy+side,outline='#41645b',fill=BACKGROUND)
        if not self.current:
            c.create_text(ox+side/2,oy+side/2,text=tr('Откройте запись CSV'),fill='#e8f3f0')
            return
        f=self.current
        def point(x,y):return ox+(x+.5)*side/256,oy+(y+.5)*side/256
        for b in f.cells:
            if b.remains:
                x,y=point(b.x,b.y);c.create_text(x,y,text='×',fill=COLORS['remains'])
        for p in f.food:
            if p.active:
                x,y=point(p.x,p.y)
                if p.toxic:c.create_oval(x-4,y-4,x+4,y+4,fill=COLORS['poison'],outline='#ffb0ac',width=1)
                else:c.create_oval(x-2,y-2,x+2,y+2,fill=COLORS['food'],outline='')
        selected=None
        for b in f.cells:
            if not b.active:continue
            x,y=point(b.x,b.y)
            if b.generation:
                color='#ff9c54' if b.mutation not in (None,'','none') else '#d79aff' if b.genes else '#75d9ef'
                c.create_oval(x-5,y-5,x+5,y+5,outline=color)
            hunter=bool((f.settings.get('flags') or 0)&8 and (b.genes or 0)&4)
            c.create_oval(x-3,y-3,x+3,y+3,fill=COLORS['hunter' if hunter else 'bacteria'],outline='')
            if self.selected==self.cell_key(b):
                selected=b
        if selected:
            b=selected
            for other in f.cells:
                if other.active and self.cell_key(other)!=self.cell_key(b) and matches_group(self.highlight_mode,b.founder,b.genes,other.founder,other.genes):
                    draw_group_ring(c,*point(other.x,other.y),self.highlight_mode)
            # Repaint selection on top of any outer rings.
            x,y=point(b.x,b.y)
            c.create_oval(x-9,y-9,x+9,y+9,outline='#fff',width=2)
            idtext=f'UID {b.uid}' if self.cell_key(b)[0]=='uid' else tr('Ячейка {0} (не уникальная особь)').format(format(b.slot, ''))
            self.detail.set(tr('{0} · поколение {1}\nЭнергия {2}/255 · X {3}, Y {4}\n').format(format(idtext, ''), format(b.generation, ''), format(b.energy, ''), format(b.x, ''), format(b.y, ''))+
                            (tr('Сигнал: {0}\n').format(format(b.signal, '')) if b.signal is not None else '')+
                            genome_summary(b.genes,f.settings.get('flags'))+'\n'+
                            mutation_text(b.genes,mutation_code(b.mutation),b.generation)+'\n'+
                            (tr('Родитель: {0}\n').format(format(b.parent, '')) if b.parent is not None and b.parent!=65535 else '')+
                            lineage_detail(b.founder,(c.founder for c in f.cells if c.active),f.settings.get('flags'),f.settings.get('hunt_mode'))+
                            ('\n'+genome_group_detail(b.genes,((c.founder,c.genes) for c in f.cells if c.active)) if self.highlight_mode==GENOME else ''))
        elif self.selected:
            self.detail.set(tr('Выбранная особь отсутствует в этом кадре. Выберите другую.'))
        else:
            self.detail.set(tr('Выберите бактерию; режим «Выделять» задаёт группу.\nЖивых линий: ')+display_number(lineage_population(b.founder for b in f.cells if b.active)))
        if not f.info.alive:c.create_text(ox+side/2,oy+side/2,text=tr('В этом кадре все бактерии погибли'),fill='#e8f3f0')

    def draw_timeline(self,cursor_only=False):
        c=self.chart
        width,height=c.winfo_width(),c.winfo_height()
        if width<20:return
        if not cursor_only or not c.find_withtag('timeline'):
            c.delete('all')
            if not self.log:
                c.create_text(8,9,text=tr('Нет записи'),anchor='nw',fill='#dceee6',tags='timeline')
                return
            frames=self.log.frames; n=len(frames);left=29;right=width-9;top=23;bottom=height-6
            kind=self.timeline_mode.get()
            series=timeline_series(kind)
            ymax=64 if kind!=tr('Причины гибели') else max(4,4*((max((v for f in frames for v in f.deaths if v is not None),default=0)+3)//4))
            c.create_text(2,top,text=str(ymax),anchor='nw',fill='#a9bcb5',font=('TkDefaultFont',8),tags='timeline')
            c.create_text(2,bottom,text='0',anchor='sw',fill='#a9bcb5',font=('TkDefaultFont',8),tags='timeline')
            if ymax>=1000:
                left=49
            self.chart_left=left
            for level in (0,ymax/2,ymax):
                y=bottom-level*(bottom-top)/ymax
                c.create_line(left,y,right,y,fill='#304744',tags='timeline')
            visible=False
            for j,(label,color,getter) in enumerate(series):
                c.create_text(left+j*(right-left)/len(series),4,text=label,anchor='nw',fill=color,font=('TkDefaultFont',9),tags='timeline')
                groups=timeline_bins(frames,getter,left,right)
                points=[];previous=None
                def flush():
                    if len(points)>=4:c.create_line(*points,fill=color,width=1.5,tags='timeline')
                    elif points:
                        x,y=points;c.create_oval(x-1,y-1,x+1,y+1,fill=color,outline='',tags='timeline')
                    points.clear()
                for x,(lo,hi,last,segment) in groups.items():
                    visible=True
                    if previous is not None and segment!=previous:flush()
                    y1=bottom-hi*(bottom-top)/ymax;y2=bottom-lo*(bottom-top)/ymax
                    if lo!=hi:c.create_line(x,y1,x,y2,fill=color,tags='timeline')
                    points.extend((x,bottom-last*(bottom-top)/ymax))
                    previous=segment
                flush()
            if not visible:c.create_text((left+right)/2,(top+bottom)/2,text=tr('Нет сохранённых данных для этого графика'),fill='#dceee6',tags='timeline')
        c.delete('cursor')
        if self.log:
            left=self.chart_left
            x=left+self.index*(width-9-left)/max(1,len(self.log.frames)-1)
            c.create_line(x,24,x,height-3,fill='#fff',width=2,tags='cursor')

    def click_timeline(self,event):
        if self.log and not self.loading:
            left=self.chart_left
            self.seek(round((event.x-left)*max(0,len(self.log.frames)-1)/max(1,self.chart.winfo_width()-9-left)),True)

    def close(self):
        self.pause()
        if self.cancel_event:self.cancel_event.set()
        if self.poll_job:self.window.after_cancel(self.poll_job);self.poll_job=None
        self.window.destroy()
