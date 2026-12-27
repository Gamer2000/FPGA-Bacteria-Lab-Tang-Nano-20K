"""Host tools. The board remains authoritative for all simulation state."""
from i18n import tr
import csv
import secrets
from collections import deque
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from link import Config
from hints import hint
from presentation import PRESETS, RULES, death_counts, ancestors, elapsed, stats, ecology_stats, display_number, predator_share, HUNT_MODES, POISON_MODES
from collections import Counter
from evolution import from_world
from evolution_view import EvolutionWindow

OPTIONS=tuple(name for name,_ in RULES)
MODES=(tr('Фиксированный'),tr('Случайный'),tr('Заданный'))
FIELDS=(tr('Seed расстановки'),tr('Seed поведения'),tr('Пополнение пищи (шаги)'),tr('Кризис с шага'),tr('Предел шагов'),tr('Опытов в серии'),tr('Бактерий в начале'),tr('Порций пищи в начале'),tr('Начальная энергия'),tr('Мест для яда'),tr('Возврат яда (шаги)'))
COLORS=('#57dfad','#f4bd50','#69b9ff','#eb90ed','#ff8169')
DEFAULT=Config(0x12345678,0x87654321,31,2,80,400)
def counts(w):
    alive=[c for c in w.cells if c[3]]
    return (len(alive),sum(a and not t for _,_,a,t in w.food),
            *(sum(bool(c[6]&bit) for c in alive) for bit in (1,2,4)))

def configs(base,n,mode,fixed_map):
    for i in range(n):
        world,behavior=base[:2]
        if mode==1:
            if not fixed_map: world=secrets.randbits(32)
            behavior=secrets.randbelow(0xffffffff)+1
        elif mode==2 and i:
            if not fixed_map: world=(world+i)&0xffffffff
            behavior=((behavior+i-1)%0xffffffff)+1
        yield base._replace(layout=world,behavior=behavior)

class Lab:
    def init_lab(self):
        self.batch=None
        self.viewer=None
        self.tree_window=None
        self.death_history=deque(maxlen=1500)
        self.evolution_history=deque(maxlen=1500)
        self.evolution_window=None
        self.dialog=None
        self.series=tk.StringVar()
        self.history=deque(maxlen=1500)
        self.family={}
        self.field=tk.BooleanVar(value=True)
        self.session=0
        self.mode=tk.StringVar(value=MODES[2])
        self.fixed_map=tk.BooleanVar(value=True)
        self.values=[tk.StringVar() for _ in FIELDS]
        self.options=[tk.BooleanVar() for _ in OPTIONS]
        self.hunt_choice=tk.StringVar()
        self.poison_choice=tk.StringVar()
        self.preset(Config())
        self.applied_signature=self.signature()
        self.await_world=False
        self.wait_ack=False
        self.target=None
        self.setup_signature=None
        self.setup_hint=tk.StringVar(value=tr('Подключите плату'))
        self.preset_choice=tk.StringVar(value=tr('Базовый мир'))
        self.research_label=tk.StringVar()
        self.mode.trace_add('write',lambda *_: self.research_label.set(tr('Исследования… · ')+self.mode.get().lower()))
        self.research_label.set(tr('Исследования… · ')+self.mode.get().lower())
        self.research_start=self.research_stop=None

    def preset(self,c):
        for v,x in zip(self.values,[c.layout,c.behavior,c.period,c.crisis,c.limit,10,c.initial_bacteria,c.initial_food,c.initial_energy,c.poison_count,c.poison_period]):
            v.set(str(x))
        for i,v in enumerate(self.options):v.set(bool(c.flags & (1<<i)))
        self.mode.set(MODES[0] if c==Config() else MODES[2])
        self.fixed_map.set(True)
        self.hunt_choice.set(HUNT_MODES[c.hunt_mode])
        self.poison_choice.set(POISON_MODES[c.poison_mode])

    def signature(self):
        return (tuple(v.get().strip() for v in (self.values[:5]+self.values[6:])), tuple(v.get() for v in self.options),
                self.mode.get(),self.fixed_map.get(),self.hunt_choice.get(),self.poison_choice.get())

    def draft_dirty(self):
        return self.signature()!=self.applied_signature

    def choose_preset(self,event=None):
        for name,c,_ in PRESETS:
            if name==self.preset_choice.get():
                self.preset(c)
                break

    def use_current(self):
        if self.last:
            self.preset(self.last[4].config)
            self.preset_choice.set(next((name for name,c,_ in PRESETS if c==self.last[4].config),tr('Свои настройки')))
            self.applied_signature=self.signature()
            self.random_reset=None

    def new_seed(self):
        self.mode.set(MODES[2])
        if not self.fixed_map.get():self.values[0].set(str(secrets.randbits(32)))
        self.values[1].set(str(secrets.randbelow(0xffffffff)+1))

    def research(self):
        if self.dialog and self.dialog.winfo_exists():
            self.dialog.lift()
            return
        d=self.dialog=tk.Toplevel(self.root)
        d.title(tr('Исследования · FPGA Bacteria Lab'))
        d.transient(self.root)
        f=ttk.Frame(d,padding=12); f.pack(fill='both',expand=True)
        titlebar=ttk.Frame(f);titlebar.pack(fill='x',pady=(0,8))
        self.research_help=hint(ttk.Button(titlebar,text=tr('Как пользоваться…'),
                                           command=lambda:self.show_usage(1,d)),
                                tr('Что означает Seed и в каком порядке проводить исследования.'))
        self.research_help.pack(side='right',padx=(8,0))
        ttk.Label(titlebar,text=tr('Настройка опытов'),
                  style='Section.TLabel').pack(side='left')
        seeds=ttk.LabelFrame(f,text=tr('Случайность мира (Seed)'),padding=9)
        seeds.pack(fill='x')
        ttk.Label(seeds,text=tr('Для одного опыта: выберите Seed → закройте окно → «Подготовить мир» → «Пуск».'),
                  wraplength=480).grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,5))
        seed_desc=(
            tr('Всегда одинаковые числа 305419896 / 0.'),
            tr('Новые числа при подготовке и сбросе после применения режима.'),
            tr('Повтор по вашим числам; в серии Seed меняется последовательно.'),
        )
        for i,(name,desc) in enumerate(zip(MODES,seed_desc),1):
            hint(ttk.Radiobutton(seeds,text=name,variable=self.mode,value=name),desc).grid(row=i,column=0,sticky='w',pady=3)
            ttk.Label(seeds,text=desc,wraplength=310,justify='left').grid(row=i,column=1,sticky='w')
        for i,(label,tip) in enumerate((
                (tr('Seed расстановки'),tr('Определяет начальное размещение бактерий и пищи.')),
                (tr('Seed поведения'),tr('Начальное число генератора поворотов и мутаций. 0 продолжает последовательность генератора расстановки.')))):
            hint(ttk.Label(seeds,text=label),tip).grid(row=4+i,column=0,sticky='w',pady=4)
            hint(ttk.Entry(seeds,textvariable=self.values[i],width=18),tip+tr(' Допустимо 0…4294967295.')).grid(row=4+i,column=1,sticky='w')
        hint(ttk.Checkbutton(seeds,text=tr('Сохранять расстановку при смене Seed'),variable=self.fixed_map),
             tr('В случайном режиме и серии заданных чисел сохраняется начальное расположение объектов. Поведение меняется независимо.')).grid(row=6,column=0,columnspan=2,sticky='w',pady=4)
        hint(ttk.Button(seeds,text=tr('Сгенерировать числа'),command=self.new_seed),
             tr('Выбрать новые случайные числа с учётом флажка расстановки и заданный режим. Плата не запускается.')).grid(row=7,column=0,columnspan=2,sticky='w',pady=(3,0))
        batch=ttk.LabelFrame(f,text=tr('Серия опытов'),padding=9)
        batch.pack(fill='x',pady=(9,0))
        ttk.Label(batch,text=tr('Для серии: настройте главный экран → задайте Seed, число опытов и предел → «Запустить серию опытов». Внимание: текущий мир будет заменён. Каждый опыт запускается автоматически; итог сохраняется в CSV.'),
                  wraplength=480,justify='left').pack(anchor='w',pady=(0,4))
        for label,var,tip,spin in (
                (tr('Количество опытов'),self.values[5],tr('От 1 до 10000 опытов. Программа автоматически создаёт каждый следующий мир.'),True),
                (tr('Предел шагов'),self.values[4],tr('Тот же параметр, что в главном окне. Для серии укажите положительное число.'),False)):
            row=ttk.Frame(batch);row.pack(fill='x',pady=3)
            hint(ttk.Label(row,text=label),tip).pack(side='left')
            item=ttk.Spinbox(row,from_=1,to=10000,textvariable=var,width=11) if spin else ttk.Entry(row,textvariable=var,width=11)
            hint(item,tip).pack(side='right')
        row=ttk.Frame(batch);row.pack(fill='x',pady=(5,0))
        self.research_start=hint(ttk.Button(row,text=tr('Запустить серию опытов'),command=lambda:self.launch(True)),
                                tr('Автоматически провести несколько опытов. Текущий мир будет заменён. В CSV сохраняется одна строка на завершённый опыт.'))
        self.research_start.pack(side='left',fill='x',expand=True)
        self.research_stop=hint(ttk.Button(row,text=tr('Стоп серии'),command=self.cancel),
                               tr('Не создавать следующие миры. Текущий запущенный мир продолжает работу; для остановки нажмите «Пауза» в главном окне.'))
        self.research_stop.pack(side='left',fill='x',expand=True,padx=(5,0))
        ttk.Label(batch,textvariable=self.series,wraplength=480).pack(anchor='w',pady=(3,0))
        ttk.Label(f,text=tr('Закрытие окна не останавливает серию. Seed применяется при следующей подготовке или запуске новой серии.'),
                  wraplength=480,justify='left').pack(anchor='w',pady=(6,4))
        ttk.Button(f,text=tr('Закрыть'),command=d.destroy).pack(anchor='e')
        self.update_research_controls(bool(self.link and self.link.ready and self.last and
                                           not self.link.queued and not self.wait_ack and not self.await_world))

    def update_research_controls(self,idle):
        if self.dialog and self.dialog.winfo_exists() and self.research_start is not None:
            self.research_start.config(state='normal' if idle and not self.batch else 'disabled')
            self.research_stop.config(state='normal' if self.batch else 'disabled')

    def draft_config(self):
        a,b,p,k,l=[int(v.get().strip(),10) for v in self.values[:5]]
        mode=MODES.index(self.mode.get())
        if mode==0:a,b=Config()[:2]
        n,f,e=[int(v.get().strip(),10) for v in self.values[6:9]]
        pc,pp=[int(v.get().strip(),10) for v in self.values[9:11]]
        cfg=Config(a,b,sum(1<<i for i,v in enumerate(self.options) if v.get()),p,k,l,n,f,e,HUNT_MODES.index(self.hunt_choice.get()),POISON_MODES.index(self.poison_choice.get()),pc,pp)
        if not cfg.valid():
            raise ValueError(tr('Бактерий: 1…64, порций: 0…64, энергия: 1…255. Пополнение: 0…255, кризис: 0…65535, Seed и предел: 0…4294967295. Мест для яда: 0…64, возврат: 1…255.'))
        return cfg,mode

    def launch(self,many=False):
        if not self.link or not self.link.ready or self.link.queued or self.batch or self.wait_ack or self.await_world:
            messagebox.showwarning(tr('Опыт'),tr('Подключите FPGA с совместимым протоколом !167 и дождитесь завершения команды или остановите серию.'),parent=self.root)
            return
        try:
            cfg,mode=self.draft_config()
            n=int(self.values[5].get().strip()) if many else 1
            if many and (not 1<=n<=10000 or not cfg.limit):
                raise ValueError(tr('Для серии укажите 1…10000 опытов и ненулевой предел шагов.'))
            runs=iter(configs(cfg,n,mode,self.fixed_map.get()))
            if many:
                path=self.path('series')
                if not path:return
                if self.file and Path(self.file.name).resolve()==Path(path).resolve(): raise ValueError(tr('Выберите отдельный файл для серии.'))
                out=open(path,'w',encoding='utf-8-sig',newline='')
                self.batch=out
                self.summary=csv.writer(out)
                self.summary.writerow(['run',*Config._fields,'step','alive','food','bit0','bit1','bit2','births','generation','kills','poison','carrion','observed_peak'])
                self.runs=runs; self.number=0; self.amount=n
                self.series_signature=self.signature()
            self.random_reset=(cfg,self.fixed_map.get()) if mode==1 else None
            self.start_config(next(runs))
            if many:self.update_research_controls(False)
        except (ValueError,OSError) as exc:
            self.cancel()
            messagebox.showerror(tr('Параметры'),str(exc),parent=self.root)

    def start_config(self,cfg):
        if not self.link or not self.link.control(cfg.command()):raise ValueError(tr('Порт занят'))
        self.target=cfg
        self.wait_ack=True
        self.await_world=True
        self.setup_signature=self.series_signature if self.batch else self.signature()
        self.setup_hint.set(tr('Передаю параметры. Мир будет остановлен на шаге 0.'))
        if self.batch:
            self.number+=1
            self.series.set(tr('Серия {0}/{1}').format(format(self.number, ''), format(self.amount, '')))
        else:self.series.set(tr('Настройка…'))

    def cancel(self,done=False):
        if self.batch:
            out,self.batch=self.batch,None
            self.series.set(tr('Серия завершена') if done else tr('Серия остановлена'))
            out.close()
            # If a series is stopped before G, do not launch the prepared world.
            if self.await_world or (self.link and self.link.queued==b'G'):
                if self.link and self.link.queued==b'G':self.link.queued=None

    def confirm_prepared(self,step,run,w):
        if not self.await_world or self.wait_ack:return
        self.await_world=False
        if step!=0 or run or w.config!=self.target:
            self.cancel()
            self.setup_hint.set(tr('Мир не подтверждён. Нажмите «Подготовить мир» ещё раз.'))
            self.applied_signature=None
            return
        self.applied_signature=self.setup_signature
        self.setup_hint.set(tr('Готово: шаг 0. Теперь можно нажать «Пуск».'))
        if self.batch:
            if not self.link.control(b'G'):
                self.cancel()
                self.setup_hint.set(tr('Пуск серии не отправлен'))

    def clear_history(self):
        self.session+=1
        self.family.clear()
        self.history.clear()
        self.death_history.clear()
        if hasattr(self,"evolution_history"):self.evolution_history.clear()
        self.observed_peak=0

    def observe(self,step,run,w):
        data=counts(w)
        self.history.append((step,*data,*ecology_stats(w)))
        self.death_history.append((step,*death_counts(w)))
        if not hasattr(self,"evolution_history"):self.evolution_history=deque(maxlen=1500)
        self.evolution_history.append(from_world(step,w))
        self.observed_peak=max(self.observed_peak,data[0])
        for c in w.cells:
            uid=c[9]
            if uid!=65535:self.family[uid]=(c[8],c[10],c[4],c[6])
        cfg=w.config
        if self.batch and not self.wait_ack and not self.await_world:
            if cfg!=self.target:
                self.cancel()
                self.series.set(tr('Параметры изменены'))
            elif step>=cfg.limit or not data[0]:
                self.summary.writerow([self.number,*cfg,step,*data,w.births,w.peak,w.kills,w.toxins,w.meals,self.observed_peak])
                self.batch.flush()
                nxt=next(self.runs,None)
                if nxt is None:self.cancel(True)
                else:self.start_config(nxt)

    def refresh_views(self):
        self.render_analysis()
        self.render_genealogy()
        view=getattr(self,'evolution_window',None)
        if view and view.window.winfo_exists():view.refresh()

    def evolution_source(self):
        samples=list(self.evolution_history)
        key=(self.session,len(samples),samples[0].step if samples else None,samples[-1].step if samples else None)
        return samples,len(samples)-1,tr('Текущий опыт · до 1500 последних полученных кадров'),key

    def evolution(self):
        view=self.evolution_window
        if view and view.window.winfo_exists():view.window.lift()
        else:self.evolution_window=EvolutionWindow(self.root,self.evolution_source)

    def analysis(self):
        if self.viewer and self.viewer.winfo_exists():
            self.viewer.lift();return
        d=self.viewer=tk.Toplevel(self.root)
        d.title(tr('Графики текущего опыта'))
        d.geometry('790x490')
        panel=ttk.Frame(d,padding=10);panel.pack(fill='both',expand=True)
        self.graph_kind=tk.StringVar(value=tr('Популяция'))
        selector=ttk.Combobox(panel,values=(tr('Популяция'),tr('Обычные и хищники'),tr('Ресурсы'),tr('Гены'),tr('Причины гибели')),
                              textvariable=self.graph_kind,state='readonly',width=24)
        selector.pack(anchor='w')
        ttk.Button(panel,text=tr('Гены…'),command=self.show_genomes).pack(anchor='w',pady=(3,0))
        selector.bind('<<ComboboxSelected>>',lambda _:self.render_analysis())
        self.graph=tk.Canvas(panel,bg='#10201e',highlightthickness=0,height=300)
        self.graph.pack(fill='both',expand=True,pady=8)
        self.graph.bind('<Configure>',lambda _:self.render_analysis())
        self.caption=tk.StringVar(value='')
        ttk.Label(panel,textvariable=self.caption,justify='left',wraplength=700).pack(anchor='w')
        self.render_analysis()

    def render_analysis(self):
        if not self.viewer or not self.viewer.winfo_exists():return
        g=self.graph;g.delete('all')
        if not self.last or not self.history:
            self.caption.set(tr('Ожидание снимка'));return
        w=self.last[4]
        kind=self.graph_kind.get()
        if kind==tr('Причины гибели'):
            records=self.death_history
            columns=((tr('Все'),1,'#e1e9e7'),(tr('Голод*'),2,'#f4bd50'),(tr('Отравление'),3,'#ff746f'),(tr('Охота'),4,'#ff81be'))
        elif kind==tr('Обычные и хищники'):
            records=self.history
            columns=((tr('Обычные'),6,'#65df91'),(tr('Хищники'),7,'#ff72ba'))
        elif kind==tr('Ресурсы'):
            records=self.history
            columns=((tr('Пища'),2,'#e7b64c'),(tr('Яд'),8,'#ff555e'),(tr('Останки'),9,'#bac1ba'))
        elif kind==tr('Гены'):
            records=self.history
            columns=((tr('G0=1 · Чувств.'),3,COLORS[2]),(tr('G1=1 · Поворот'),4,COLORS[3]),(tr('G2=1 · Деление/охота'),5,COLORS[4]))
        else:
            records=self.history
            columns=((tr('Живые'),1,COLORS[0]),(tr('Пища'),2,COLORS[1]))
        left,right=records[0][0],records[-1][0]
        width=max(100,g.winfo_width()-65);height=max(80,g.winfo_height()-66)
        top=32;bottom=top+height
        ymax=64 if kind!=tr('Причины гибели') else max(4,4*((max((v for r in records for v in r[1:] if v is not None),default=0)+3)//4))
        for n in range(5):
            y=bottom-n*height/4
            g.create_line(42,y,width+42,y,fill='#304744')
            g.create_text(24,y,text=ymax*n//4,fill='white')
        for i,(name,col,color) in enumerate(columns):
            g.create_text(42+i*width/len(columns),14,text=name,anchor='w',fill=color)
            points=[]
            for r in records:
                if r[col] is not None:
                    points.extend((42+(r[0]-left)*width/max(1,right-left),bottom-r[col]*height/ymax))
            if len(points)>2:g.create_line(*points,fill=color,width=2)
            elif points:
                x,y=points;g.create_oval(x-3,y-3,x+3,y+3,fill=color,outline='')
        g.create_text(42,bottom+15,text=elapsed(left),fill='white',anchor='w')
        g.create_text(width+42,bottom+15,text=elapsed(right),fill='white',anchor='e')
        total,hunger,poison,kills=death_counts(w)
        eco=ecology_stats(w); share=predator_share(eco)
        self.caption.set(tr('Обычные {0} · Хищники {1}').format(format(eco.ordinary, ''), format(eco.hunters, ''))+(tr(' ({0} % живых)').format(format(share, 'g')) if share is not None else '')+
                         tr(' · Яд остался {0} · Останки {1}\nПогибло {2} · Голод* {3} · Отравление {4} · Охота {5} · Останков съедено {6}\nПик живых (по снимкам) {7} · Последние 1500 полученных состояний.\n* Голод вычисляется как начальные бактерии + рождения − живые − яд − хищники. Время ≈ шаг/10.').format(format(eco.poison, ''), format(eco.remains, ''), format(display_number(total), ''), format(display_number(hunger), ''), format(poison, ''), format(kills, ''), format(w.meals, ''), format(self.observed_peak, ''))+
                         (tr('\nГены: число живых носителей каждого бита=1. Одна особь может входить в несколько кривых.') if kind==tr('Гены') else ''))

    def genealogy(self):
        if self.tree_window and self.tree_window.winfo_exists():
            self.tree_window.lift();return
        d=self.tree_window=tk.Toplevel(self.root);d.title(tr('Родословная текущего опыта'));d.geometry('780x500')
        panel=ttk.Frame(d,padding=10);panel.pack(fill='both',expand=True)
        self.tree_text=tk.StringVar(value='')
        ttk.Label(panel,textvariable=self.tree_text,wraplength=710,justify='left').pack(anchor='w')
        filters=ttk.Frame(panel);filters.pack(fill='x',pady=5)
        self.tree_filter=tk.StringVar(value=tr('Замеченные особи') if self.last and not any(c[3] for c in self.last[4].cells) else tr('Живые и предки'))
        cb=ttk.Combobox(filters,values=(tr('Живые и предки'),tr('Замеченные особи')),textvariable=self.tree_filter,state='readonly',width=21)
        cb.pack(side='left',padx=(0,8))
        self.tree_founder=tk.StringVar(value=tr('Все линии'))
        cb2=ttk.Combobox(filters,values=(tr('Все линии'),*(str(i) for i in range(64))),textvariable=self.tree_founder,state='readonly',width=12)
        cb2.pack(side='left')
        self.founder_selector=cb2
        for widget in (cb,cb2):widget.bind('<<ComboboxSelected>>',lambda _:self.render_genealogy())
        ttk.Label(panel,text=tr('Раскройте ветку. Выбор живой особи выделяет её и сородичей в мире.')).pack(anchor='w',pady=4)
        tree_frame=ttk.Frame(panel);tree_frame.pack(fill='both',expand=True)
        self.tree=ttk.Treeview(tree_frame,columns=('gen','dna','state'),selectmode='browse')
        for key,label,width in [('#0',tr('Особь / основатель'),295),('gen',tr('Поколение'),90),('dna',tr('Геном'),85),('state',tr('Состояние'),110)]:
            self.tree.heading(key,text=label);self.tree.column(key,width=width,minwidth=60)
        scrollbar=ttk.Scrollbar(tree_frame,orient='vertical',command=self.tree.yview)
        scrollbar.pack(side='right',fill='y')
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side='left',fill='both',expand=True)
        self.tree.bind('<<TreeviewSelect>>',self.select_tree)
        self.tree_key=None
        self.render_genealogy()

    def select_tree(self,event=None):
        sel=self.tree.selection()
        if sel and sel[0].startswith('cell:') and self.last:
            uid=int(sel[0].split(':')[1])
            self.focus_id=uid
            self.draw()

    def render_genealogy(self):
        if not self.tree_window or not self.tree_window.winfo_exists():return
        tree=self.tree
        if not self.last:
            if tree.get_children():tree.delete(*tree.get_children())
            self.tree_text.set(tr('Ожидание снимка'));self.tree_key=None;return
        w=self.last[4];live={c[9]:c for c in w.cells if c[3]}
        choices=(tr('Все линии'),*(str(i) for i in range(w.config.initial_bacteria)))
        self.founder_selector.configure(values=choices)
        if self.tree_founder.get() not in choices:self.tree_founder.set(tr('Все линии'))
        key=(self.session,len(self.family),tuple(sorted(live)),self.tree_filter.get(),self.tree_founder.get())
        if self.tree_key==key:return
        self.tree_key=key
        founder=self.tree_founder.get()
        visible=lambda uid: founder==tr('Все линии') or self.family[uid][1]==int(founder)
        # Limit the number of starting nodes for even a very long experiment.
        if self.tree_filter.get()==tr('Замеченные особи'):
            candidates=sorted((uid for uid in self.family if visible(uid)))[-400:]
        else:
            candidates=[uid for uid in live if uid in self.family and visible(uid)]
        known=ancestors(self.family,candidates)
        seen_counts=Counter(v[1] for v in self.family.values())
        alive_counts=Counter(c[10] for c in live.values())
        prev_selection=tree.selection()
        opened={i for i in tree.get_children() if tree.item(i,'open')}
        if tree.get_children():tree.delete(*tree.get_children())
        self.tree_text.set(tr('Наблюдалось {0} особей · живых {1}. История по полученным снимкам. В режиме замеченных — до 400 последних особей с предками. ? — нет данных.').format(format(len(self.family), ''), format(len(live), '')))
        for root in range(self.last[4].config.initial_bacteria):
            if founder!=tr('Все линии') and root!=int(founder):continue
            tree.insert('','end',iid=f'root:{root}',text=tr('Основатель {0} · замечено {1} · живых {2}').format(format(root, ''), format(seen_counts[root], ''), format(alive_counts[root], '')),
                        open=(f'root:{root}' in opened or bool(alive_counts[root])))
        # UID increases at division, so a known parent can always be inserted first.
        for uid,node in sorted(known.items()):
            if node is None:
                # A missing parent's founder is determined by the known descendant.
                descendant=next((v for v in known.values() if v and v[0]==uid),None)
                root=descendant[1] if descendant else 0
                tree.insert(f'root:{root}','end',iid=f'cell:{uid}',text=f'UID {uid} ?',values=('?','?',tr('Нет данных')),open=True)
                continue
            parent,root,gen,dna=node
            par=f'cell:{parent}' if tree.exists(f'cell:{parent}') else f'root:{root}'
            tree.insert(par,'end',iid=f'cell:{uid}',text=f'UID {uid}',
                        values=(gen,f'{dna:03b}',tr('Живая') if uid in live else tr('Не жива')),open=True)
        if prev_selection and tree.exists(prev_selection[0]):tree.selection_set(prev_selection[0])
