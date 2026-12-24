"""Read-only gene reference. Does not send commands or change world settings."""
import tkinter as tk
from tkinter import ttk
from genome import traits_for, summary, extra_cost, genome_rows

INTRO = ('Код читается слева направо: G2 G1 G0. G0 — чувствительность, G1 — поворот, '
         'G2 — деление и охота. Значение 0 — базовый вариант, 1 — другой вариант; не оценка качества.')
EXPLANATION = (
    'G0 — чувствительность. Без диффузии сигнал = max(0, дальность − расстояние до еды), '
    'берётся максимум по обычной пище. Дальность 32 или 40 (расстояние по двум осям с замыканием мира). '
    'С диффузией G0=0 вычитает 8 из интерполированного поля, G0=1 использует его полностью. '
    'Бактерия не знает координат пищи. Радиус поедания от G0 не меняется.\n\n'
    'G1 — поворот. Если сигнал ухудшился, бактерия поворачивает независимо от G1. '
    'Если сигнал не изменился, условие случайного поворота — 1/8 (0) или 1/16 (1) при равномерных битах генератора. '
    'При росте сигнала сохраняет направление. Это не скорость и не вероятность поворота на каждом шаге.\n\n'
    'G2 — деление и охота. Порог энергии 200 (0) или 184 (1), при наличии свободного места. '
    'Энергия делится между родителем и потомком. G2=1 разрешает охоту только с включённым правилом '
    '«Хищничество»; жертва зависит от режима охоты. Успешная охота даёт 48 энергии. '
    'Даже без охоты порог 184 сохраняется.\n\n'
    'Цена способностей. Обычно расход 1 энергии на шаг. При включённой цене G0=1 или '
    'активный G2-хищник расходует ещё 1 на каждом четвёртом шаге (одна надбавка, не две). '
    'G1 сам по себе ничего дополнительно не стоит.\n\n'
    'Наследование. В начале все 000, кроме каждого четвёртого основателя 100 при включённой охоте. '
    'При рождении потомок копирует три бита; генератор может инвертировать ровно один. '
    'Из 16 комбинаций управляющих случайных битов 13 дают копию, по одной — изменение G0, G1 или G2 '
    '(номинально 81,25% / 6,25% каждый; фактическая частота зависит от генератора и отбора). '
    'Например 100 → 101: выросла чувствительность, остальные биты неизменны. '
    '101 → 001 тоже мутация: способность охоты выключилась, порог вырос с 184 до 200.\n\n'
    'Что наблюдать. Поставьте мир на паузу, выберите живую бактерию, прочтите геном и изменение при рождении. '
    'В «Эволюция → Геномы» видна доля каждого из восьми кодов, в «Мутации при рождении» — живые носители '
    'изменения при собственном рождении. Это не суммарное число всех мутаций. '
    'Генетическая линия — потомки одного основателя; сородичи могут иметь разные геномы, '
    'а одинаковые геномы могут быть у чужих линий. Сравнивайте одинаковые Seed и меняйте одно правило. '
    'Ни один геном не гарантирует выживание. Старые CSV без нужных полей показывают неизвестные данные.'
)

class GenomeGuide:
    def __init__(self,parent,dna=None,flags=None):
        self.flags = flags
        self.window = d = tk.Toplevel(parent)
        d.title('Гены бактерий · справочник')
        d.geometry(f'{min(820,d.winfo_screenwidth()-40)}x{min(740,d.winfo_screenheight()-70)}')
        d.minsize(630,480)
        d.bind('<Escape>',lambda _:d.destroy())
        panel=ttk.Frame(d,padding=10);panel.pack(fill='both',expand=True)
        ttk.Label(panel,text='Геном: три наследуемых бита',font=('TkDefaultFont',14,'bold')).pack(anchor='w')
        intro=ttk.Label(panel,text=INTRO,wraplength=760,justify='left');intro.pack(fill='x',pady=(4,6))
        self.tree=tree=ttk.Treeview(panel,columns=('code','radius','offset','turn','threshold','hunt'),show='headings',selectmode='browse',height=8)
        for key,label,width in (('code','G2 G1 G0',85),('radius','Дальность',98),('offset','Вычет поля',100),('turn','Поворот*',95),('threshold','Деление E≥',112),('hunt','Ген охоты',98)):
            tree.heading(key,text=label);tree.column(key,width=width,minwidth=60,anchor='center')
        tree.pack(fill='x')
        for row in genome_rows():tree.insert('','end',iid=str(int(row[0],2)),values=row)
        self.detail=tk.StringVar()
        detail=ttk.Label(panel,textvariable=self.detail,wraplength=760,justify='left');detail.pack(fill='x',pady=6)
        body=ttk.Frame(panel);body.pack(fill='both',expand=True)
        scroll=ttk.Scrollbar(body);scroll.pack(side='right',fill='y')
        text=tk.Text(body,wrap='word',font=('TkDefaultFont',10),height=8,padx=6,pady=6,yscrollcommand=scroll.set)
        text.pack(fill='both',expand=True);scroll.configure(command=text.yview)
        text.insert('1.0',EXPLANATION);text.configure(state='disabled')
        ttk.Button(panel,text='Закрыть',command=d.destroy).pack(anchor='e',pady=(6,0))
        panel.bind('<Configure>',lambda e:(intro.configure(wraplength=max(200,e.width-20)),detail.configure(wraplength=max(200,e.width-20))))
        tree.bind('<<TreeviewSelect>>',self.update)
        chosen=dna if traits_for(dna) is not None else 0
        tree.selection_set(str(chosen));tree.focus(str(chosen))
        self.update()
    def update(self,event=None):
        selected=self.tree.selection()
        if not selected:return
        dna=int(selected[0]);cost=extra_cost(dna,self.flags)
        context='Настройки снимка на момент открытия' if self.flags is not None else 'Настройки мира неизвестны'
        cost_text='доплата +1 энергии каждый четвёртый шаг' if cost else 'без доплаты' if cost is False else 'цена зависит от настроек'
        self.detail.set(f'{context}. {summary(dna,self.flags)}. {cost_text}.\n* Поворот при неизменном сигнале. Выбор строки — только справка, не изменение генома.')
