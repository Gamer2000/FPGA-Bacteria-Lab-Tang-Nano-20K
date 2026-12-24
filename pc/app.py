import csv
from pathlib import Path
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import serial
from serial.tools import list_ports
from link import Link, Config
from lab import Lab, counts, configs
from presentation import elapsed, stats, config_description, profile_name, RULES, shade, PRESETS, WORLD_FIELDS, INITIAL_FIELDS, ECO_LABELS, ECO_TIPS, ecology_stats, death_counts, display_number, death_text, HUNT_MODES, POISON_MODES, HUNT_TIPS, POISON_TIPS, lineage_population, lineage_detail
from hints import hint
from rule_guide import RuleGuide
from observations import mode_guide_index, PRESET_GUIDE, INITIAL_GUIDE, TIME_GUIDE
from usage_guide import UsageGuide
from replay import ReplayWindow
from genome import summary as genome_summary, mutation_text, traits_for
from genome_guide import GenomeGuide
from highlight import LINEAGE, GENOME, HighlightSelector, matches_group, draw_group_ring, genome_group_detail

HEADER = ['frame','unix_time','step','running','id','x','y','type','energy','active','generation','births','max_generation','signal',
          'genes','parent_uid','parent_genes','mutation','range','turn_denominator','division_threshold',
          'uid','founder','remains','session',*Config._fields,'kills','poisoned','recycled']

MUTATIONS = ('none','range','turn','threshold')

def traits(dna):
    t=traits_for(dna)
    return t.radius,t.turn,t.threshold



def write_frame(writer, frame):
    n,t,step,run,w,session=frame
    suffix=(session,*w.config,w.kills,w.toxins,w.meals)
    for i,(x,y,e,h,g,level,dna,change,parent,uid,root,dead) in enumerate(w.cells):
        writer.writerow((n,t,step,run,i,x,y,'bacteria',e,h,g,w.births,w.peak,level,
                      dna,parent if g else '',dna^(0,1,2,4)[change] if g else '',
                      MUTATIONS[change],*traits(dna),uid if uid!=65535 else '',
                      root if uid!=65535 else '',dead)+suffix)
    for i,(x,y,h,toxic) in enumerate(w.food):
        writer.writerow((n,t,step,run,i,x,y,'poison' if toxic else 'food','',h,'',w.births,w.peak)+('',)*11+suffix)


class App(Lab):
    def __init__(self, root):
        self.root = root
        self.ser = self.link = self.file = self.last = None
        self.focus_id = None
        self.highlight_mode = LINEAGE
        self.detail = tk.StringVar(value='Щёлкните по бактерии, чтобы увидеть уровень сигнала и энергию')
        self.frame = 0
        self.next_display = 0
        root.title('FPGA Bacteria Lab · Tang Nano 20K · v1.7.5 · BRAM')
        root.geometry(f'{min(1120,root.winfo_screenwidth()-40)}x{min(830,root.winfo_screenheight()-70)}')
        root.minsize(850, 680)
        self.init_lab()
        self.status = tk.StringVar(value='Нет подключения')
        self.diag = tk.StringVar(value='')
        self.stats = tk.StringVar(value='')
        self.world = tk.StringVar(value='Нет снимка')
        self.current = tk.StringVar(value='Подключите плату')
        self.rule_states = [tk.StringVar(value='—') for _ in RULES]
        self.headline = [tk.StringVar(value='—') for _ in range(5)]
        self.ecology = [tk.StringVar(value='—') for _ in ECO_LABELS]
        self.deaths = tk.StringVar(value=death_text((None,)*4))
        self.run_state = tk.StringVar(value='Ожидание подключения')
        self.diagnostic_window = None
        self.rule_guide = None
        self.usage_guide = None
        self.replay_window = None
        self.brightness = tk.DoubleVar(value=75)
        style = ttk.Style(root)
        style.configure('Metric.TLabel', font=('TkDefaultFont', 18, 'bold'))
        style.configure('Section.TLabel', font=('TkDefaultFont', 10, 'bold'))
        style.configure('Action.TButton', padding=(8,5))
        style.configure('Help.TButton', padding=(2,0))

        bar=ttk.Frame(root,padding=(12,9))
        bar.pack(fill='x')
        ttk.Label(bar,text='Tang Nano 20K').pack(side='left',padx=(0,8))
        self.port=ttk.Combobox(bar,width=26,state='readonly')
        self.port.pack(side='left',fill='x',expand=True)
        hint(self.port,'Выберите USB-UART порт вашей Tang Nano 20K.')
        for label,fn,tip in [('Обновить',self.ports,'Обновить список доступных последовательных портов.'),('Подключить',self.connect,'Открыть порт и запросить состояние FPGA. Подключение само не запускает мир.'),('Отключить',self.disconnect,'Закрыть порт. Уже запущенный мир продолжит работать автономно. Перед отключением можно поставить его на паузу.')]:
            hint(ttk.Button(bar,text=label,command=fn),tip).pack(side='left',padx=2)
        hint(ttk.Button(bar,text='Связь…',command=self.diagnostics),'Диагностика UART: байты, снимки, ошибки и подтверждения команд.').pack(side='right',padx=(8,0))

        foot=ttk.Frame(root,padding=(12,6)); foot.pack(side='bottom',fill='x')
        ttk.Label(foot,textvariable=self.status,wraplength=730).pack(side='left',fill='x',expand=True)
        ttk.Label(foot,textvariable=self.series).pack(side='right')
        body=ttk.Frame(root,padding=(12,0,12,0)); body.pack(fill='both',expand=True)
        body.columnconfigure(0,weight=1); body.rowconfigure(1,weight=1)
        overview=ttk.Frame(body); overview.grid(row=0,column=0,columnspan=2,sticky='ew',pady=(0,9))
        metric_tips=(
            'Живые бактерии из 64 доступных мест. При одинаковом времени опыта сравнивайте выживаемость и число рождений; 0 означает вымирание.',
            'Активные обычные порции. Яд сюда не входит. Сравните с «Яд остался» и голодом; много еды не гарантирует, что бактерии её найдут.',
            'Накопленные рождения за текущий опыт, не численность. Сравнивайте при одинаковом пределе шагов.',
            'Наибольшее поколение за текущий опыт; 0 означает основателей. Высокое поколение само по себе не доказывает преимущество генома.',
            'Время мира по шагам (10 шагов примерно 1 секунда). На паузе не растёт. Сравнивайте опыты по шагам, а не времени работы ПК.',
        )
        for i,(label,value,tip) in enumerate(zip(('Живые / 64','Пища','Рождения','Макс. поколение','Время мира ≈'),self.headline,metric_tips)):
            overview.columnconfigure(i,weight=1,uniform='metric')
            item=ttk.Frame(overview,padding=(10,5),relief='ridge')
            item.grid(row=0,column=i,sticky='ew',padx=2)
            hint(ttk.Label(item,text=label),tip).pack(anchor='w')
            hint(ttk.Label(item,textvariable=value,style='Metric.TLabel'),tip).pack(anchor='w')

        ecology_bar=ttk.Frame(overview)
        ecology_bar.grid(row=1,column=0,columnspan=5,sticky='ew',pady=(5,0))
        for i,(label,var,tip) in enumerate(zip(ECO_LABELS,self.ecology,ECO_TIPS)):
            ecology_bar.columnconfigure(i,weight=1,uniform='eco')
            item=ttk.Frame(ecology_bar,padding=(7,3),relief='ridge')
            item.grid(row=0,column=i,sticky='ew',padx=2)
            hint(ttk.Label(item,text=label),tip).pack(side='left')
            hint(ttk.Label(item,textvariable=var,style='Section.TLabel'),tip).pack(side='right',padx=(4,0))
        hint(ttk.Label(overview,textvariable=self.deaths),
             'Накопленные причины гибели за опыт. «Яд» и «охота» — аппаратные счётчики. Голод* = начальные бактерии + рождения − живые − отравления − жертвы охоты. Сравнивайте в одинаковых мирах на одном шаге.').grid(row=2,column=0,columnspan=5,sticky='w',padx=4,pady=(4,0))

        left=ttk.Frame(body);left.grid(row=1,column=0,sticky='nsew',padx=(0,12))
        map_header=ttk.Frame(left);map_header.pack(fill='x',pady=(0,4))
        self.usage_btn=hint(ttk.Button(map_header,text='Как пользоваться…',command=self.show_usage),
                            'Пошаговая инструкция: пуск, Seed, серии и запись.')
        self.usage_btn.pack(side='right')
        self.genome_btn=hint(ttk.Button(map_header,text='Гены…',command=self.show_genomes),'Расшифровка всех восьми геномов. Не изменяет мир.')
        self.genome_btn.pack(side='right',padx=4)
        run_label=ttk.Label(map_header,textvariable=self.run_state,style='Section.TLabel')
        run_label.pack(side='left',anchor='w',fill='x',expand=True)
        map_header.bind('<Configure>',lambda e:run_label.configure(wraplength=max(100,e.width-self.usage_btn.winfo_reqwidth()-self.genome_btn.winfo_reqwidth()-16)))
        self.canvas=tk.Canvas(left,bg='#0b171b',highlightthickness=0,width=390,height=300)
        # Pack controls first so they remain visible when the map shrinks.
        lower=ttk.Frame(left);lower.pack(side='bottom',fill='x')
        self.canvas.pack(fill='both',expand=True)
        self.canvas.bind('<Configure>',lambda e:self.draw())
        self.canvas.bind('<Button-1>',self.select_cell)
        legend=ttk.Frame(lower);legend.pack(fill='x',pady=(5,2))
        for i,(color,label) in enumerate((('#65df91','Бактерия'),('#e7b64c','Пища'),('#ff555e','Яд'),('#ff72ba','Хищник'),('#a8b5b1','Останки'))):
            mark=tk.Canvas(legend,width=12,height=12,highlightthickness=0,bg='#10201e')
            if i==4:mark.create_text(6,6,text='×',fill=color)
            else:mark.create_oval(2,2,10,10,fill=color,outline='')
            mark.pack(side='left',padx=(2,3))
            ttk.Label(legend,text=label).pack(side='left',padx=(0,5))
        self.highlight_selector=HighlightSelector(lower,self.set_highlight)
        self.highlight_selector.pack(fill='x',pady=(0,2))
        fieldbar=ttk.Frame(lower);fieldbar.pack(fill='x',pady=2)
        hint(ttk.Checkbutton(fieldbar,text='Поле сигнала',variable=self.field,command=self.draw),'Показывать химическое поле, если на плате включена диффузия. Не меняет расчёт мира.').pack(side='left')
        hint(ttk.Button(fieldbar,text='Цвета…',command=self.colors_help),'Обозначения цветов и колец на карте.').pack(side='right',padx=(8,0))
        ttk.Label(fieldbar,text='Яркость').pack(side='left',padx=(12,4))
        hint(ttk.Scale(fieldbar,from_=0,to=100,variable=self.brightness,command=lambda _:self.draw()),'Яркость изображения поля. На поведение бактерий не влияет.').pack(side='left',fill='x',expand=True)
        controls=ttk.Frame(lower);controls.pack(fill='x',pady=(6,5))
        self.buttons=[]
        for label,cmd in [('2. Пуск',b'G'),('Пауза',b'P'),('Сброс к шагу 0',b'R')]:
            btn=ttk.Button(controls,text=label,style='Action.TButton',command=lambda c=cmd:self.command(c))
            hint(btn,{b'G':'Пуск подготовленного мира или продолжение текущего опыта.',b'P':'Остановить ход времени, сохранив текущее состояние.',b'R':'Создать мир заново по действующим параметрам платы. Результат ждёт пуска на шаге 0.'}[cmd])
            btn.pack(side='left',fill='x',expand=True,padx=2); self.buttons.append(btn)
        records=ttk.Frame(lower);records.pack(fill='x')
        self.snap=ttk.Button(records,text='Снимок CSV',command=self.snapshot)
        hint(self.snap,'Сохранить один текущий снимок мира в CSV.').pack(side='left',fill='x',expand=True,padx=2)
        self.rec=ttk.Button(records,text='Запись CSV',command=self.record)
        hint(self.rec,'Записывать полученные состояния мира в CSV. Включите до пуска, чтобы сохранить шаг 0. Повторное нажатие завершает запись.').pack(side='left',fill='x',expand=True,padx=2)
        self.replay_btn=hint(ttk.Button(records,text='Просмотр CSV…',command=self.open_replay),
                             'Открыть записанный мир, независимо от FPGA и текущего опыта.')
        self.replay_btn.pack(side='left',fill='x',expand=True,padx=2)

        # The added metrics must not hide world settings on small screens.
        side_shell=ttk.Frame(body);side_shell.grid(row=1,column=1,sticky='nsew')
        side_shell.rowconfigure(0,weight=1);side_shell.columnconfigure(0,weight=1)
        side_scroll=ttk.Scrollbar(side_shell,orient='vertical')
        side_scroll.grid(row=0,column=1,sticky='ns')
        settings_canvas=tk.Canvas(side_shell,width=305,height=350,highlightthickness=0,bd=0,
                                 bg=style.lookup('TFrame','background') or '#f0f0f0',
                                 yscrollcommand=side_scroll.set)
        settings_canvas.grid(row=0,column=0,sticky='nsew')
        side_scroll.configure(command=settings_canvas.yview)
        side=ttk.Frame(settings_canvas)
        settings_id=settings_canvas.create_window(0,0,anchor='nw',window=side)
        side.bind('<Configure>',lambda _:settings_canvas.configure(scrollregion=settings_canvas.bbox('all')))
        settings_canvas.bind('<Configure>',lambda e:settings_canvas.itemconfigure(settings_id,width=e.width))
        self.settings_canvas=settings_canvas
        setup=ttk.LabelFrame(side,text='1. Настройте мир',padding=8)
        setup.pack(fill='x')
        presetrow=ttk.Frame(setup);presetrow.pack(fill='x',pady=(0,5))
        select=ttk.Combobox(presetrow,state='readonly',textvariable=self.preset_choice,
                            values=tuple(name for name,_,_ in PRESETS),width=23)
        select.pack(side='left',fill='x',expand=True)
        self.preset_help=hint(ttk.Button(presetrow,text='?',width=3,style='Help.TButton',command=lambda:self.show_rule(PRESET_GUIDE)),
                              'Что меняет каждый шаблон и какие показатели сравнивать.')
        self.preset_help.pack(side='right',padx=(4,0))
        select.bind('<<ComboboxSelected>>',self.choose_preset)
        hint(select,lambda: next(('Шаблон: '+desc+' После выбора параметры можно менять вручную.' for name,_,desc in PRESETS if name==self.preset_choice.get()),'Выберите готовый шаблон мира.'))
        ttk.Label(setup,text='Кнопки «?» — как проверить и на что смотреть.',wraplength=270).pack(anchor='w',pady=(0,4))
        initialrow=ttk.Frame(setup);initialrow.pack(fill='x')
        ttk.Label(initialrow,text='Начальные условия',style='Section.TLabel').pack(side='left')
        self.initial_help=hint(ttk.Button(initialrow,text='?',width=3,style='Help.TButton',command=lambda:self.show_rule(INITIAL_GUIDE)),
                              'Как проверить число основателей, пищу и энергию на шаге 0.')
        self.initial_help.pack(side='right')
        for j,(label,tip) in enumerate(INITIAL_FIELDS,6):
            row=ttk.Frame(setup);row.pack(fill='x',pady=1)
            hint(ttk.Label(row,text=label),tip).pack(side='left')
            hint(ttk.Spinbox(row,from_=(0 if j==7 else 1),to=(255 if j==8 else 64),textvariable=self.values[j],width=9),tip).pack(side='right')
        ttk.Separator(setup).pack(fill='x',pady=4)
        self.rule_help_buttons=[]
        for i,(label,tip) in enumerate(RULES):
            row=ttk.Frame(setup);row.pack(fill='x',pady=0)
            hint(ttk.Checkbutton(row,text=label,variable=self.options[i]),tip).pack(side='left',anchor='w')
            b=hint(ttk.Button(row,text='?',width=3,style='Help.TButton',command=lambda index=i:self.show_rule(index)),
                   'Открыть рисунок и объяснение: '+label)
            b.pack(side='right');self.rule_help_buttons.append(b)
        ttk.Separator(setup).pack(fill='x',pady=4)
        self.mode_help_buttons={}
        for kind,label,var,modes,tips in (
                ('hunt','Режим хищничества',self.hunt_choice,HUNT_MODES,HUNT_TIPS),
                ('poison','Режим яда',self.poison_choice,POISON_MODES,POISON_TIPS)):
            heading=ttk.Frame(setup);heading.pack(fill='x')
            ttk.Label(heading,text=label,style='Section.TLabel').pack(side='left')
            self.mode_help_buttons[kind]=hint(ttk.Button(heading,text='?',width=3,style='Help.TButton',
                                command=lambda k=kind,v=var:self.show_rule(mode_guide_index(k,v.get()))),
                                lambda v=var: 'Открыть схему и наблюдения для выбранного режима: '+v.get())
            self.mode_help_buttons[kind].pack(side='right')
            combo=ttk.Combobox(setup,state='readonly',textvariable=var,values=modes,width=26)
            hint(combo,lambda v=var,m=modes,t=tips:t[m.index(v.get())]).pack(fill='x',pady=(1,3))
        for j,label,lo,hi,tip in (
                (9,'Мест для яда',0,64,'0…64. Столько мест из общего лимита 64 резервируется для яда при включённой галочке. На шаге 0 проверьте число красных точек; обычная пища не занимает зарезервированные места.'),
                (10,'Возврат яда (шаги)',1,255,'1…255. Только для возобновляемого яда: раз в столько шагов появляется одна отсутствующая порция. Смотрите «Яд остался» и «Ресурсы». При заполнении всех мест ничего не добавляется.')):
            row=ttk.Frame(setup);row.pack(fill='x',pady=1)
            hint(ttk.Label(row,text=label),tip).pack(side='left')
            hint(ttk.Spinbox(row,from_=lo,to=hi,textvariable=self.values[j],width=9),tip).pack(side='right')
        ttk.Label(setup,text='Режимы действуют только с галочками. Пища + яд ≤ 64.',wraplength=275).pack(anchor='w',pady=2)
        ttk.Separator(setup).pack(fill='x',pady=4)
        timerow=ttk.Frame(setup);timerow.pack(fill='x')
        ttk.Label(timerow,text='Пища и время',style='Section.TLabel').pack(side='left')
        self.time_help=hint(ttk.Button(timerow,text='?',width=3,style='Help.TButton',command=lambda:self.show_rule(TIME_GUIDE)),
                           'Проверка пополнения пищи, кризиса и предела шагов.')
        self.time_help.pack(side='right')
        for j,(label,tip) in enumerate(WORLD_FIELDS,2):
            row=ttk.Frame(setup);row.pack(fill='x',pady=2)
            hint(ttk.Label(row,text=label),tip).pack(side='left')
            hint(ttk.Entry(row,textvariable=self.values[j],width=9),tip).pack(side='right')
        ttk.Label(setup,text='0 — отключить. 10 шагов ≈ 1 сек.',wraplength=275).pack(anchor='w',pady=2)
        self.read_btn=hint(ttk.Button(setup,text='Считать настройки с платы',command=self.use_current),
             'Вернуть в редактор параметры последнего снимка FPGA. Несохранённые в редакторе изменения будут заменены. Мир не перезапускается.')
        self.read_btn.pack(fill='x',pady=(3,2))
        fixed=ttk.Frame(side_shell,padding=(4,4));fixed.grid(row=1,column=0,columnspan=2,sticky="ew")
        self.prepare_btn=ttk.Button(fixed,text='Подготовить мир (шаг 0)',style='Action.TButton',command=self.launch)
        hint(self.prepare_btn,'Передать выбранные правила в FPGA и создать новый мир. Старый мир будет заменён. Время остановится на шаге 0.').pack(fill='x',pady=(3,0))
        ttk.Label(fixed,textvariable=self.setup_hint,wraplength=265,justify='left').pack(anchor='w',pady=(4,0))
        current=ttk.LabelFrame(side,text='Фактически на плате',padding=7)
        current.pack(fill='x',pady=(6,0))
        ttk.Label(current,textvariable=self.current,justify='left',wraplength=275).pack(anchor='w')
        hint(ttk.Button(current,text='Все параметры на плате…',command=self.actual_config),'Открыть параметры, подтверждённые последним снимком FPGA.').pack(fill='x',pady=(2,0))
        # These tools must stay visible even when the rules panel is tall.
        actions=ttk.Frame(lower);actions.pack(fill='x',pady=(5,2))
        for i,(label,fn,tip) in enumerate([('Графики…',self.analysis,'Численность, гены и причины гибели по полученным снимкам.'),
                         ('Родословная…',self.genealogy,'Дерево родства замеченных бактерий.'),
                         ('Эволюция…',self.evolution,'Линии, доминирование, геномы, мутации при рождении, устойчивость.')]):
            actions.columnconfigure(i,weight=1)
            hint(ttk.Button(actions,text=label,command=fn),tip).grid(row=0,column=i,sticky='ew',padx=2)
        actions.columnconfigure(3,weight=1)
        self.research_btn=hint(ttk.Button(actions,text='Исследования…',command=self.research),
                               lambda:'Случайность ('+self.mode.get().lower()+'), воспроизводимые эксперименты и автоматические серии опытов.')
        self.research_btn.grid(row=0,column=3,sticky='ew',padx=2)
        # Keep individual observations adjacent to the world, not in the settings.
        self.detail=tk.StringVar(value='Выберите живую бактерию на карте.')
        detail_label=ttk.Label(lower,textvariable=self.detail,justify='left',wraplength=500)
        detail_label.pack(fill='x',pady=(3,0))
        lower.bind('<Configure>',lambda e:detail_label.configure(wraplength=max(200,e.width-4)))
        self.ports()
        self.disconnect()
        root.after(10, self.poll)
        root.protocol('WM_DELETE_WINDOW', self.close)

    def show_genomes(self):
        world=self.last[4] if self.last else None
        cell=next((c for c in world.cells if c[3] and c[9]==self.focus_id),None) if world else None
        self.genome_guide=GenomeGuide(self.root,cell[6] if cell else None,world.config.flags if world else None)

    def ports(self):
        choices = [p.device for p in list_ports.comports()]
        choices.sort(key=lambda s: ('Bluetooth' in s, s))
        self.port['values'] = choices
        if not self.ser and self.port.get() not in choices:
            self.port.set(choices[0] if choices else '')

    def connect(self):
        if self.ser:
            self.status.set('Порт уже открыт. Для смены нажмите «Отключить».')
            return
        if not self.port.get():
            self.status.set('Выберите порт Tang Nano 20K')
            return
        try:
            self.ser = serial.Serial(self.port.get(), 115200, timeout=0, write_timeout=0.2)
            self.link = Link(self.ser, time.monotonic())
            self.port.config(state='disabled')
            self.frame = 0
            self.first_connection=True
        except Exception as exc:
            self.disconnect()
            messagebox.showerror('UART', str(exc))

    def disconnect(self):
        self.cancel()
        self.wait_ack=False
        self.await_world=False
        self.first_connection=False
        self.random_reset=None
        self.setup_hint.set("Подключите плату, затем подготовьте мир.")
        self.prepare_btn.config(state="disabled")
        self.read_btn.config(state='disabled')
        self.series.set('')
        self.clear_history()
        self.stop_record()
        if self.ser is not None:
            try:
                self.ser.close()
            except OSError:
                pass
        self.ser = self.link = self.last = None
        self.port.config(state='readonly')
        self.canvas.delete('all')
        self.focus_id = None
        self.detail.set('Выберите живую бактерию на карте.')
        self.world.set('Нет снимка')
        self.run_state.set('Ожидание подключения')
        self.current.set('Подключите плату')
        for value in self.headline + self.ecology + self.rule_states: value.set('—')
        self.deaths.set(death_text((None,)*4))
        self.refresh_views()
        self.status.set('Нет подключения')
        self.diag.set('Проверка передачи с платы — после подключения нажмите S1')
        self.stats.set('Запрос снимка каждые 200 мс')
        for btn in self.buttons + [self.snap, self.rec]:
            btn.config(state='disabled')
        self.update_research_controls(False)

    def command(self, cmd):
        if not self.link or not self.link.ready:return
        if self.await_world or self.wait_ack:return
        if cmd==b'G' and self.last and self.last[2]==0 and self.draft_dirty():
            self.setup_hint.set('Сначала нажмите «Подготовить мир».')
            return
        if cmd==b'R':
            self.cancel()
            if self.random_reset and not self.link.queued:
                cfg,keep=self.random_reset
                self.start_config(next(configs(cfg,1,1,keep)))
                # R reuses the already applied settings; pending draft edits remain unapplied.
                self.setup_signature=self.applied_signature
                return
            if self.last and self.link.control(cmd):
                self.target=self.last[4].config
                self.setup_signature=self.applied_signature
                self.wait_ack=True;self.await_world=True
                self.setup_hint.set('Сбрасываю мир на шаг 0…')
            return
        self.link.control(cmd)

    def accept_frame(self, data):
        step,run,w=data
        cells,food,births,peak=w[:4]
        if self.first_connection:
            self.first_connection=False
            if not self.draft_dirty():
                self.preset(w.config)
                self.preset_choice.set(next((name for name,c,_ in PRESETS if c==w.config),'Свои настройки'))
                self.applied_signature=self.signature()
        if self.last and (step<self.last[2] or w.config!=self.last[4].config):
            self.clear_history()
            self.last=None
            self.focus_id=None
        changed = self.last is None or step != self.last[2]
        if changed and run:
            self.frame += 1
        self.last = (self.frame, time.time(), step,run,w,self.session)
        if changed:
            self.observe(step,run,w)
        if self.file and changed:
            try:
                write_frame(self.writer, self.last)
                self.file.flush()
            except OSError as exc:
                self.stop_record()
                messagebox.showerror('Ошибка записи CSV', str(exc))
        alive = sum(b[3] for b in cells)
        left = counts(w)[1]
        mode = 'Пуск' if run else ('Предел' if w.config.limit==step and step else 'Пауза')
        if w.config.crisis and step>=w.config.crisis: mode+=' • Кризис'
        self.world.set(f'{mode}   •   Бактерии {alive}/64   •   Пища {left}   •   Рождений {births}'
                       f'   •   Макс. поколение {peak}   •   Шаг {step}   •   Кадр {self.frame}')
        self.confirm_prepared(step,run,w)
        self.update_dashboard(step,run,w)
        self.draw()
        self.refresh_views()

    def update_dashboard(self,step,run,w):
        alive,food,deaths,hunger=stats(w)
        for var,value in zip(self.headline,(f'{alive}/64',food,w.births,w.peak,elapsed(step))):
            var.set(str(value))
        for var,value in zip(self.ecology,ecology_stats(w)):
            var.set(display_number(value))
        self.deaths.set(death_text(death_counts(w)))
        state='Мир работает' if run else ('Мир готов · ожидает пуск' if step==0 else 'Достигнут предел' if w.config.limit==step else 'Пауза')
        if not alive: state+=' · вымирание'
        if w.config.crisis and step>=w.config.crisis:state+=' · кризис'
        self.run_state.set(f'{state}   |   Шаг {step}   |   Кадр {self.frame}')
        self.current.set(f'{profile_name(w.config)} · шаг {step}\nСтарт: {w.config.initial_bacteria} бак. · {w.config.initial_food} порц. · E={w.config.initial_energy}\nПополнение: {w.config.period if w.config.period else "выкл."} · Кризис: {w.config.crisis or "нет"} · Предел: {w.config.limit or "нет"}\nОхота: {HUNT_MODES[w.config.hunt_mode] if w.config.flags&8 else "выкл."}\nЯд: {POISON_MODES[w.config.poison_mode] if w.config.flags&2 else "выкл."}')
        for i,v in enumerate(self.rule_states):v.set('Вкл.' if w.config.flags&(1<<i) else 'Выкл.')

    def actual_config(self):
        if not self.last:
            messagebox.showinfo('Параметры на плате','Снимок ещё не получен.',parent=self.root)
            return
        cfg=self.last[4].config
        messagebox.showinfo('Параметры на плате',
            profile_name(cfg)+'\n'+config_description(cfg)+'\n\n'+
            '\n'.join(name+(' — вкл.' if cfg.flags&(1<<i) else ' — выкл.') for i,(name,_) in enumerate(RULES)),parent=self.root)

    def update_controls(self,fresh):
        idle=fresh and not self.link.queued and not self.wait_ack and not self.await_world
        self.prepare_btn.config(state='normal' if idle and not self.batch else 'disabled')
        self.read_btn.config(state='normal' if idle and not self.batch else 'disabled')
        self.update_research_controls(bool(idle))
        if self.await_world:
            hint='Ожидаю подтверждённый мир на шаге 0…'
        elif not fresh:
            hint='Подключите плату или дождитесь ответа.'
        elif self.draft_dirty():
            hint='Изменения не применены. Нажмите «Подготовить мир».'
        elif self.last[2]==0 and not self.last[3]:
            hint='Мир готов. Можно включить CSV и нажать «2. Пуск».'
        else:
            hint='Настройки применены. Подготовка создаст новый мир.'
        self.setup_hint.set(hint)
        run=bool(fresh and self.last[3])
        step=self.last[2] if fresh else 0
        limit=self.last[4].config.limit if fresh else 0
        start=idle and not run and (step>0 or not self.draft_dirty()) and (not limit or step<limit)
        self.buttons[0].config(state='normal' if start else 'disabled',text='Продолжить' if step else '2. Пуск')
        self.buttons[1].config(state='normal' if idle and run else 'disabled')
        self.buttons[2].config(state='normal' if idle else 'disabled')

    def open_replay(self):
        if self.replay_window is not None and self.replay_window.window.winfo_exists():
            self.replay_window.window.lift()
        else:
            self.replay_window=ReplayWindow(self.root)

    def show_usage(self,index=0,parent=None):
        if self.usage_guide is not None and self.usage_guide.window.winfo_exists():
            self.usage_guide.select(index,parent or self.root)
        else:
            self.usage_guide=UsageGuide(self.root,index,parent)

    def show_rule(self,index):
        if self.rule_guide is not None and self.rule_guide.window.winfo_exists():
            self.rule_guide.select(index)
        else:
            self.rule_guide=RuleGuide(self.root,index)

    def colors_help(self):
        messagebox.showinfo('Обозначения мира',
            'Точки\nЗелёные — бактерии, жёлтые — пища, красные — яд, розовые — хищники.\nКрестик — останки.\n\n'
            'Кольца\nОранжевое — мутация при рождении.\nФиолетовое — унаследованный ненулевой геном без новой мутации.\n'
            'Голубое — потомок с исходным кодом.\nБелое — выбранная особь.\nБирюзовое пунктирное — сородичи по основателю в режиме «По линии».\nСинее пунктирное — одинаковый геном в режиме «По геному», независимо от родства.\n«Только особь» оставляет белое кольцо только у выбранной бактерии.\n\n'
            'Синий фон — концентрация сигнала (при включённой диффузии). Яркость меняет только изображение.',
            parent=self.root)

    def diagnostics(self):
        if self.diagnostic_window and self.diagnostic_window.winfo_exists():
            self.diagnostic_window.lift();return
        d=self.diagnostic_window=tk.Toplevel(self.root)
        d.title('Диагностика UART · протокол !167')
        panel=ttk.Frame(d,padding=16);panel.pack(fill='both',expand=True)
        ttk.Label(panel,text='115200 бод · 8N1 · пакет 1320 байт',style='Section.TLabel').pack(anchor='w')
        for var in (self.status,self.diag,self.stats):
            ttk.Label(panel,textvariable=var,wraplength=460,justify='left').pack(anchor='w',pady=8)
        ttk.Label(panel,text='S1 на плате отправляет тестовые байты.\nСчётчики относятся к текущему подключению.',justify='left').pack(anchor='w')
        ttk.Button(panel,text='Закрыть',command=d.destroy).pack(anchor='e',pady=(12,0))

    def poll(self):
        try:
            link = self.link
            if link:
                now = time.monotonic()
                event = link.poll(now)
                if (self.wait_ack or self.await_world) and not link.ready:
                    self.wait_ack=False
                    self.await_world=False
                    self.applied_signature=None
                    self.cancel()
                    self.series.set('Нет подтверждения')
                if event:
                    if event[0] == b'S':
                        self.accept_frame(event[1])
                    elif event[0] in (b'R',b'K'):
                        self.wait_ack=False
                        if not self.batch:self.series.set('')
                        self.clear_history()
                        self.last = None
                        self.focus_id = None
                        self.detail.set('Выберите живую бактерию на карте.')
                        self.canvas.delete('all')
                        self.world.set('Сброс выполнен. Ожидаю новый снимок…')
                        self.run_state.set('Ожидаю новый мир…')
                        self.current.set('Ожидание подтверждённого снимка')
                        for value in self.headline + self.ecology + self.rule_states: value.set('—')
                        self.deaths.set(death_text((None,)*4))
                        self.refresh_views()
                if self.link is link and (event or now >= self.next_display):
                    self.next_display = now + 0.1
                    fresh = link.ready and self.last is not None and now-link.last_good < 1
                    self.update_controls(fresh)
                    self.snap.config(state='normal' if fresh else 'disabled')
                    self.rec.config(state='normal' if fresh or self.file else 'disabled')
                    test = 'S1 получен ✓' if link.s1_seen else 'S1 пока не получен'
                    self.diag.set(f'{test}    •    Команд отправлено с ПК {link.tx}')
                    self.status.set(f'{link.note}    •    {link.last_ack}')
                    self.stats.set(f'Получено {link.rx:,} байт\nСнимков {link.good}\nОшибки кадров {link.bad}\nТайм-ауты {link.timeouts}')
        except Exception as exc:
            self.disconnect()
            self.status.set('Ошибка связи — ' + str(exc))
        finally:
            self.root.after(10, self.poll)

    def set_highlight(self,mode):
        self.highlight_mode=mode
        self.draw()

    def select_cell(self, event):
        if not self.last:
            return
        w,h = self.canvas.winfo_width(), self.canvas.winfo_height()
        side = min(w,h)-12
        if side <= 0:
            return
        ox,oy = (w-side)/2,(h-side)/2
        dist,idx = min((((ox+(p[0]+0.5)*side/256-event.x)**2 +
                         (oy+(p[1]+0.5)*side/256-event.y)**2,i)
                        for i,p in enumerate(self.last[4][0]) if p[3]), default=(9999,None))
        self.focus_id = self.last[4].cells[idx][9] if idx is not None and dist <= 15**2 else None
        self.draw()

    def draw(self):
        if not self.last:
            return
        w=self.last[4]
        cells, food, births, peak = w[:4]
        c = self.canvas
        c.delete('all')
        width,h = c.winfo_width(), c.winfo_height()
        side = min(width,h)-12
        if side < 2:
            return
        ox,oy = (width-side)/2,(h-side)/2
        c.create_rectangle(ox,oy,ox+side,oy+side,outline='#41645b',fill='#10201e')
        if self.field.get() and w.config.flags&16:
            for i,v in enumerate(w.grid):
                if not v:continue
                xx=ox+(i%16)*side/16
                yy=oy+(i//16)*side/16
                c.create_rectangle(xx,yy,xx+side/16,yy+side/16,outline='',fill=shade(v,self.brightness.get()))
        for p in cells:
            if p[11]:
                xx,yy=ox+(p[0]+.5)*side/256,oy+(p[1]+.5)*side/256
                c.create_text(xx,yy,text='×',fill='#bac1ba')
        for points, radius, color in [(food,2,'#e7b64c'),(cells,3,'#65df91')]:
            for p in points:
                if p[3 if points is cells else 2]:
                    x,y = ox+(p[0]+0.5)*side/256, oy+(p[1]+0.5)*side/256
                    if points is cells and p[4]:
                        c.create_oval(x-5,y-5,x+5,y+5,outline=('#ff9c54' if p[7] else '#d79aff' if p[6] else '#75d9ef'),width=1)
                    if points is food and p[3]:
                        c.create_oval(x-4,y-4,x+4,y+4,fill='#ff555e',outline='#ffb0ac',width=1)
                    else:
                        c.create_oval(x-radius,y-radius,x+radius,y+radius,fill=('#ff72ba' if points is cells and w.config.flags&8 and p[6]&4 else color),outline='')
        if self.focus_id is not None:
            selected=next((p for p in cells if p[9]==self.focus_id and p[3]),None)
            if selected:
                x,y,e,alive,g,level,dna,change,parent,uid,root,corpse=selected
                for p in cells:
                    if p[3] and p[9]!=uid and matches_group(self.highlight_mode,root,dna,p[10],p[6]):
                        xx,yy=ox+(p[0]+.5)*side/256,oy+(p[1]+.5)*side/256
                        draw_group_ring(c,xx,yy,self.highlight_mode)
                px,py = ox+(x+0.5)*side/256, oy+(y+0.5)*side/256
                c.create_oval(px-9,py-9,px+9,py+9,outline='#fff',width=2)
                self.detail.set(f'UID {uid} · Поколение {g} · Энергия {e}/255 · Сигнал {level} · X {x}, Y {y}\n'
                                +genome_summary(dna,w.config.flags)+'\n'
                                +mutation_text(dna,change,g)+(f' · Родитель №{parent}' if g else '')+'\n'
                                +lineage_detail(root,(p[10] for p in cells if p[3]),w.config.flags,w.config.hunt_mode)
                                +('\n'+genome_group_detail(dna,((p[10],p[6]) for p in cells if p[3])) if self.highlight_mode==GENOME else ''))
            else:
                self.detail.set(f'Особь №{self.focus_id} погибла. Щёлкните по другой бактерии.')
        else:
            count = sum(1 for b in cells if b[3] and b[5])
            variants = sum(1 for b in cells if b[3] and b[6])
            self.detail.set(f'Чувствуют пищу: {count} · Геном ≠ 000: {variants}\nЖивых линий: {lineage_population(p[10] for p in cells if p[3])}/{w.config.initial_bacteria}\nВыберите бактерию; режим «Выделять» задаёт группу.')
        if not any(b[3] for b in cells):
            c.create_text(width/2,h/2,text='Все бактерии погибли. Нажмите «Сброс».',fill='#e8f3f0')

    def path(self, prefix):
        return filedialog.asksaveasfilename(defaultextension='.csv',
                    initialfile=time.strftime(prefix+'_%Y%m%d_%H%M%S.csv'))

    def snapshot(self):
        frame = self.last
        if not frame:
            return
        path = self.path('snapshot')
        if not path:
            return
        try:
            if self.file and Path(path).resolve() == Path(self.file.name).resolve():
                raise OSError('Идёт запись в этот файл. Выберите другое имя.')
            if self.batch and Path(path).resolve()==Path(self.batch.name).resolve():raise OSError("Идёт запись серии")
            with open(path,'w',newline='',encoding='utf-8-sig') as out:
                writer = csv.writer(out)
                writer.writerow(HEADER)
                write_frame(writer, frame)
        except OSError as exc:
            messagebox.showerror('CSV', str(exc))

    def record(self):
        if self.file:
            self.stop_record()
            return
        path = self.path('universe')
        if path and self.link:
            try:
                if self.batch and Path(path).resolve()==Path(self.batch.name).resolve():raise OSError('Идёт запись серии')
                self.file = open(path,'w',newline='',encoding='utf-8-sig')
                self.writer = csv.writer(self.file)
                self.writer.writerow(HEADER)
                if self.last:
                    write_frame(self.writer,self.last)
                    self.file.flush()
                self.rec.config(text='Стоп записи')
            except OSError as exc:
                self.stop_record()
                messagebox.showerror('CSV', str(exc))

    def stop_record(self):
        old, self.file = self.file, None
        self.rec.config(text='Запись CSV')
        if old:
            try:
                old.close()
            except OSError as exc:
                messagebox.showerror('CSV', str(exc))

    def close(self):
        if self.replay_window is not None and self.replay_window.window.winfo_exists():
            self.replay_window.close()
        self.disconnect()
        self.root.destroy()


if __name__ == '__main__':
    window = tk.Tk()
    App(window)
    window.mainloop()
