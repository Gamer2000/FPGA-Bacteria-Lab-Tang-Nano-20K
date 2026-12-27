"""One analysis window shared by the connected host and offline CSV viewer."""
from i18n import tr
import tkinter as tk
from tkinter import ttk
from genome_guide import GenomeGuide
from evolution import (MODES,describe,stability,series_for,pixel_groups,table_rows,peak_counts)

NOTES=(
    tr('Топ-5 — линии с наибольшим пиком в выбранном интервале; «Другие» показывает сумму остальных. Выберите любой номер линии. Общий основатель не означает одинаковый ген.'),
    tr('Доля крупнейшей линии среди живых. При равенстве перечислены лидеры. При вымирании доля не определена; 100 % не гарантирует устойчивость.'),
    tr('Код G2 G1 G0: деление/охота, поворот, чувствительность. Выберите строку и «Гены…» для расшифровки. Код 100 может быть исходным, а не результатом мутации.'),
    tr('Число живых особей, у которых при собственном рождении изменилась способность. Это не число всех мутаций за опыт: пропущенные между снимками рождения не учтены.'),
    tr('Численность, число живых линий и размер крупнейшей линии по снимкам. Диапазон и среднее описывают наблюдаемый интервал, а не доказывают устойчивость.'),
)

class EvolutionWindow:
    def __init__(self,parent,source):
        self.source=source
        self.window=d=tk.Toplevel(parent)
        d.title(tr('Эволюция популяции · FPGA Bacteria Lab'))
        d.geometry(f'{min(960,d.winfo_screenwidth()-40)}x{min(620,d.winfo_screenheight()-70)}')
        d.minsize(720,460)
        self.mode=tk.StringVar(value=MODES[0])
        self.line=tk.StringVar(value=tr('Топ-5 + другие'))
        self.summary=tk.StringVar(value=tr('Нет снимков'))
        self.detail=tk.StringVar(value='')
        self.note=tk.StringVar(value=NOTES[0])
        self.context=tk.StringVar(value='')
        self.table_title=tk.StringVar(value=tr('Численность линий'))
        self.cache=None;self.table_cache=None;self.data_key=None
        self.peaks=None;self.window_summary=''
        panel=ttk.Frame(d,padding=10);panel.pack(fill='both',expand=True)
        toolbar=ttk.Frame(panel);toolbar.pack(fill='x')
        select=ttk.Combobox(toolbar,textvariable=self.mode,values=MODES,width=25,state='readonly')
        select.pack(side='left');select.bind('<<ComboboxSelected>>',lambda _:self.refresh())
        self.line_select=ttk.Combobox(toolbar,textvariable=self.line,values=(tr('Топ-5 + другие'),),width=19,state='readonly')
        self.line_select.pack(side='left',padx=6);self.line_select.bind('<<ComboboxSelected>>',lambda _:self.refresh())
        ttk.Button(toolbar,text=tr('Гены…'),command=self.show_genomes).pack(side='right',padx=4)
        ttk.Label(panel,textvariable=self.context,wraplength=800).pack(anchor='w',pady=(6,1))
        ttk.Label(panel,textvariable=self.summary,font=('TkDefaultFont',11,'bold'),justify='left',wraplength=800).pack(anchor='w',pady=(2,6))
        body=ttk.Frame(panel);body.pack(fill='both',expand=True)
        sidebar=ttk.Frame(body);sidebar.pack(side='right',fill='y',padx=(8,0))
        ttk.Label(sidebar,textvariable=self.table_title,font=('TkDefaultFont',10,'bold')).pack(anchor='w')
        tablebox=ttk.Frame(sidebar);tablebox.pack(fill='both',expand=True)
        self.table=ttk.Treeview(tablebox,columns=('name','alive','share','peak'),show='headings',selectmode='browse',height=10)
        for key,label,width in (('name',tr('Линия / ген'),106),('alive',tr('Живых'),49),('share',tr('Доля %'),59),('peak',tr('Пик*'),48)):
            self.table.heading(key,text=label);self.table.column(key,width=width,minwidth=38,stretch=False,anchor='w' if key=='name' else 'e')
        scroll=ttk.Scrollbar(tablebox,command=self.table.yview);self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y');self.table.pack(side='left',fill='both',expand=True)
        self.table.bind('<Double-1>',self.pick_line)
        ttk.Label(sidebar,text=tr('* Пик — по кадрам интервала.'),wraplength=230).pack(anchor='w',pady=3)
        self.chart=tk.Canvas(body,bg='#10201e',highlightthickness=0,width=410,height=270)
        self.chart.pack(side='left',fill='both',expand=True)
        self.chart.bind('<Configure>',lambda _:self.refresh())
        note=ttk.Label(panel,textvariable=self.note,justify='left',wraplength=840)
        note.pack(fill='x',pady=(5,2))
        info=ttk.Label(panel,textvariable=self.detail,justify='left',wraplength=840)
        info.pack(fill='x')
        panel.bind('<Configure>',lambda e:(note.configure(wraplength=max(200,e.width-4)),info.configure(wraplength=max(200,e.width-4))))
        ttk.Button(panel,text=tr('Закрыть'),command=d.destroy).pack(anchor='e',pady=(4,0))
        self.refresh()

    def show_genomes(self):
        sel=self.table.selection()
        dna=int(sel[0]) if sel and self.mode.get()==MODES[2] else None
        self.genome_guide=GenomeGuide(self.window,dna)

    def pick_line(self,event=None):
        if self.mode.get()!=MODES[0]:return
        sel=self.table.selection()
        if sel:
            self.line.set(tr('Линия №')+sel[0]);self.refresh()

    def refresh(self):
        # source: (sequence of samples or FrameIndex, selected index, description, revision key)
        samples,index,context,key=self.source()
        self.context.set(context)
        mode=self.mode.get()
        self.note.set(NOTES[MODES.index(mode)])
        c=self.chart
        if not samples:
            if self.cache!=('empty',):
                c.delete('all');c.create_text(10,12,text=tr('Нет снимков'),anchor='nw',fill='white')
                self.table.delete(*self.table.get_children());self.cache=('empty',)
            self.summary.set(tr('Нет снимков'));self.detail.set('');self.data_key=self.table_cache=None
            return
        current=samples[index]
        self.summary.set(describe(current))
        islines=mode==MODES[0]
        self.line_select.configure(state='readonly' if islines else 'disabled')
        if self.data_key!=key:
            counts=peak_counts(samples,'lineages',64) or []
            choices=(tr('Топ-5 + другие'),*(tr('Линия №{0}').format(format(i, '')) for i,v in enumerate(counts) if v))
            self.line_select.configure(values=choices)
            if self.line.get() not in choices:self.line.set(choices[0])
            self.window_summary=stability(samples)
            self.data_key=key
        self.detail.set(self.window_summary)
        line=self.line.get()
        selected=int(line.split('№')[1]) if islines and '№' in line else None
        width,height=c.winfo_width(),c.winfo_height()
        chart_key=(key,mode,selected,width,height)
        if chart_key!=self.cache and width>80 and height>80:
            self.draw_chart(samples,mode,selected,width,height)
            self.cache=chart_key
        table_key=(key,index,mode)
        if table_key!=self.table_cache:
            kind,n=('genomes',8) if mode==MODES[2] else ('mutations',4) if mode==MODES[3] else ('lineages',64)
            if not self.peaks or self.peaks[:2]!=(key,kind):
                self.peaks=(key,kind,peak_counts(samples,kind,n))
            self.table_title.set(tr('Геномы') if kind=='genomes' else tr('Мутация при рождении') if kind=='mutations' else tr('Генетические линии'))
            rows=table_rows(samples,current,mode,self.peaks[2]) if self.peaks[2] is not None else []
            self.table.delete(*self.table.get_children())
            for i,label,count,share,peak in rows:
                self.table.insert('','end',iid=str(i),values=(label,'—' if count is None else count,'—' if share is None else f'{share:.1f}',peak))
            self.table_cache=table_key
        c.delete('evo_cursor')
        if self.cache==chart_key:
            left,right,top,bottom=self.plot
            x=left+(current.step-samples[0].step)*(right-left)/max(1,samples[-1].step-samples[0].step)
            c.create_line(x,top,x,bottom,fill='#ffffff',dash=(3,3),width=1,tags='evo_cursor')

    def draw_chart(self,samples,mode,selected,width,height):
        c=self.chart;c.delete('all')
        ymax,series=series_for(samples,mode,selected)
        left,right=42,width-12
        columns=min(4,max(1,len(series)));rows=max(1,(len(series)+columns-1)//columns)
        top=10+rows*18;bottom=max(top+8,height-28)
        self.plot=(left,right,top,bottom)
        for i in range(5):
            y=bottom-i*(bottom-top)/4
            c.create_line(left,y,right,y,fill='#304744')
            c.create_text(left-6,y,text=str(ymax*i//4),anchor='e',fill='#dceee6',font=('TkDefaultFont',9))
        visible=False
        for j,(label,color,getter) in enumerate(series):
            c.create_text(left+(j%columns)*(right-left)/columns,5+18*(j//columns),text=label,anchor='nw',fill=color,font=('TkDefaultFont',9))
            points=[];previous=None
            def flush():
                if len(points)>=4:c.create_line(*points,fill=color,width=1.5)
                elif points:
                    x,y=points;c.create_oval(x-2,y-2,x+2,y+2,fill=color,outline='')
                points.clear()
            for x,(lo,hi,last,segment) in pixel_groups(samples,getter,left,right).items():
                visible=True
                if previous is not None and previous!=segment:flush()
                if lo!=hi:c.create_line(x,bottom-hi*(bottom-top)/ymax,x,bottom-lo*(bottom-top)/ymax,fill=color)
                points.extend((x,bottom-last*(bottom-top)/ymax));previous=segment
            flush()
        if not visible:
            text=tr('Нет данных для этого графика')
            if mode==MODES[1] and not any(s.alive for s in samples):text=tr('Нет живых · доля не определена')
            elif mode in (MODES[0],MODES[2]) and not any(s.alive for s in samples):text=tr('Нет живых бактерий')
            c.create_text((left+right)/2,(top+bottom)/2,text=text,fill='#dceee6')
        c.create_text(left,bottom+16,text=tr('Шаг {0}').format(format(samples[0].step, '')),anchor='w',fill='#dceee6')
        c.create_text(right,bottom+16,text=str(samples[-1].step),anchor='e',fill='#dceee6')
