"""Illustrated reference for the model rules. No serial or simulation control."""
from i18n import tr
import tkinter as tk
from tkinter import ttk
from presentation import RULES, KIN_COLOR
from observations import EXTRA_NAMES, EXTRA_EXPLANATIONS

GUIDE_NAMES=tuple(label for label,_ in RULES)+(tr('Защита сородичей'),)+EXTRA_NAMES

EXPLANATIONS = (
    (
        tr('Некоторые полезные мутации требуют больше энергии. Эта галочка добавляет им цену.'),
        tr('Включено: дополнительно −1 энергия на каждом четвёртом шаге у бактерий с расширенной чувствительностью или активными способностями хищника. Если есть обе способности, плата всё равно списывает только одну дополнительную единицу.'),
        tr('Выключено: у всех обычный расход −1 за шаг. Полезные признаки не требуют дополнительной энергии.'),
        tr('Как проверить: выберите «Долгий опыт», отключите яд, подготовьте мир с ценой способностей. Запишите опыт. Повторите с теми же Seed, отключив только цену.'),
        tr('Что смотреть: энергия выбранной особи и её ген (розовая особь при включённой охоте или ген чувствительности). В отсутствие питания на каждом четвёртом шаге расход способной особи выше на 1. Сравните голод, рождения, численность и график генов; начальные энергии одинаковы.'),
        tr('Ожидаемое отличие: полезные способности становятся дороже, поэтому результат отбора может меняться. Питание или размножение могут скрывать расход между полученными снимками.'),
    ),
    (
        tr('Красная точка похожа на порцию пищи, но при контакте обнуляет энергию бактерии.'),
        tr('Включено: часть начальных порций — яд. Одноразовый исчезает после контакта; возобновляемый возвращается по интервалу (по одной порции); постоянный не исчезает. Яд не создаёт пищевого сигнала. Пища и яд делят 64 места.'),
        tr('Выключено: начальные порции являются обычной пищей. Питание даёт +64 энергии, но энергия не может превысить 255.'),
        tr('Как проверить: подготовьте мир с 12 начальными порциями и 4 местами яда, оставьте галочку «Яд». На шаге 0 ожидается 8 обычных и 4 красных точки.'),
        tr('Что смотреть: «Яд остался» показывает активные точки, а «яд» в причинах гибели — накопленные отравления. Откройте раздел выбранного режима яда слева: у каждого своё ожидаемое поведение.'),
        tr('Важно: резерв яда уменьшает доступные места для пищи. Сравнение яда вкл./выкл. меняет и запас пищи, поэтому одно лишь изменение выживаемости не доказывает прямое влияние отравлений.'),
    ),
    (
        tr('Останки погибших бактерий становятся дополнительным ресурсом.'),
        tr('Включено: гибель от истощения или яда оставляет крестик на карте. Другая особь при контакте получает +32 энергии. Останки исчезают после питания или использования ячейки для нового потомка. У жертвы хищника в этой модели останки не создаются.'),
        tr('Выключено: погибшая особь не оставляет пищевой ресурс.'),
        tr('Как проверить: выберите «Долгий опыт», установите пополнение пищи 0 и небольшое начальное количество пищи (например 16). Выключите охоту и яд. Сравните два одинаковых мира с галочкой останков и без неё.'),
        tr('Что смотреть: крестики, «Останки», голод и число живых. В CSV recycled — накоплено случаев питания останками, а не число крестиков. При контакте с останками энергия может увеличиться на 32 (с ограничением 255).'),
        tr('Ожидаемое отличие: доступен дополнительный ресурс, но не гарантировано более долгое выживание. Крестик может исчезнуть при рождении потомка в его ячейке, поэтому исчезновение крестика не всегда означает питание.'),
    ),
    (
        tr('Некоторые бактерии с наследуемым геном могут питаться другими бактериями.'),
        tr('Включено: носители гена 100 (третий бит) выделяются розовым цветом. При контакте хищник получает +48 энергии за жертву. Режимы: все против всех; защита хищников друг от друга; сильный против слабого (строго больше энергии после движения); защита потомков одного основателя. Атаки последовательны, самопоедание исключено.'),
        tr('Выключено: охота запрещена, но сам третий бит по-прежнему снижает порог деления с 200 до 184. Эти свойства в текущей модели связаны.'),
        tr('Как проверить: подготовьте два мира с хищничеством и без него, одинаковыми Seed и остальными параметрами. Включение охоты также задаёт начальных носителей гена — каждый четвёртый основатель. Для сравнения именно правил охоты оставьте галочку включённой в обоих опытах.'),
        tr('Что смотреть: «Обычные», «Хищники», гибель от охоты и геном при выборе отдельной особи. При выключенной охоте все живые считаются обычными, даже если имеют третий бит.'),
        tr('Сравнение: для каждого режима есть отдельный раздел слева и кнопка «?» возле списка режима. Не судите о преимуществах охоты только по розовому цвету или одному опыту.'),
    ),
    (
        tr('Диффузия имитирует постепенное распространение химического сигнала от пищи.'),
        tr('Включено: FPGA обновляет поле на сетке 16 × 16. Пища служит источником; соседние клетки получают часть сигнала, след исчезает постепенно. Бактерия ощущает плавное изменение концентрации: четыре ближайших узла поля взвешиваются по положению бактерии. Порог чувствительности прежний (8 для обычных, 0 для чувствительных).'),
        tr('Выключено: сигнал вычисляется локально от близлежащих порций (максимум по порциям). Он меняется сразу при появлении или исчезновении пищи; прямое направление к пище не передаётся.'),
        tr('Как проверить: выберите «Долгий опыт». Запишите A без диффузии, затем B с диффузией, с одинаковыми Seed и остальными правилами. Включите «Поле сигнала» под картой.'),
        tr('Что смотреть: синий фон показывает концентрацию в узлах поля; выберите бактерию и смотрите «Сигнал». Сравните число живых, пищи, рождений и голод. При высокой концентрации бактерия не обязательно знает направление к пище.'),
        tr('Ожидаемое отличие: поле распространяется и сохраняет след после исчезновения пищи. Диффузия может и улучшать, и ухудшать результат; более яркий фон не доказывает лучшего поиска. Ползунок яркости меняет только изображение.'),
    ),
    (
        tr('В защите сородичей важен номер основателя (founder), а не цвет, геном или поколение. Мутации не меняют номер линии.'),
        tr('Правило: хищник не может поедать особей собственной линии, включая основателя, независимо от их энергии и генов. Другую линию он может атаковать при близком контакте. От яда и голода родство не защищает.'),
        tr('Как включить: выберите «Долгий опыт», оставьте галочку «Хищничество» и выберите режим «Защита сородичей». Нажмите «Подготовить мир», затем «Пуск». Убедитесь, что режим указан в блоке «Фактически на плате».'),
        tr('Что смотреть: дождитесь рождений, поставьте мир на паузу и щёлкните по розовой бактерии. Белое кольцо — выбранный хищник, бирюзовый пунктир — живые сородичи. Под картой указан номер линии и число живых в ней, включая выбранного. Если число равно 1, других живых родственников пока нет.'),
        tr('Сравнение: запишите две серии или два мира с одинаковыми Seed, меняя только режим охоты. Смотрите число живых линий, размер выбранной линии и гибель от охоты. Можно изучать родство и в «Просмотр CSV». Одинаковый розовый цвет не означает родство. Снимки передаются реже шагов FPGA; отдельное отсутствие атаки на экране само по себе не доказывает правило.'),
    ),
)+EXTRA_EXPLANATIONS

BG = '#10201e'
INK = '#e8f4f0'
MUTED = '#a9c1bb'
GREEN = '#65df91'
FOOD = '#e7b64c'
RED = '#ff555e'
PINK = '#ff72ba'
BLUE = '#72bfe9'


class Diagram:
    """Scale a logical 600×230 schematic to any Tk canvas size."""
    def __init__(self, canvas):
        self.c = canvas
        w,h = canvas.winfo_width(),canvas.winfo_height()
        if w<10 or h<10:
            w,h=600,230
        self.s = min(w/600,h/230)
        self.x0 = (w-600*self.s)/2
        self.y0 = (h-230*self.s)/2

    def coords(self,*xy):
        return [v*self.s+(self.x0 if i%2==0 else self.y0) for i,v in enumerate(xy)]

    def rect(self,x,y,x2,y2,**kw):
        return self.c.create_rectangle(*self.coords(x,y,x2,y2),**kw)

    def oval(self,x,y,r,**kw):
        return self.c.create_oval(*self.coords(x-r,y-r,x+r,y+r),**kw)

    def line(self,*xy,**kw):
        return self.c.create_line(*self.coords(*xy),**kw)

    def text(self,x,y,t,color=INK,size=14,bold=False,anchor='center'):
        self.c.create_text(*self.coords(x,y),text=t,fill=color,
                           font=('TkDefaultFont',-max(9,round(size*self.s)),'bold' if bold else 'normal'),anchor=anchor,justify='center')

    def cell(self,x,y,color=GREEN):
        self.oval(x,y,13,fill=color,outline='#cce8de',width=max(1,self.s))
        self.oval(x,y,4,fill='#285747',outline='')

    def spot(self,x,y,color=FOOD):
        self.oval(x,y,7,fill=color,outline='')

    def cross(self,x,y,color=MUTED):
        self.line(x-7,y-7,x+7,y+7,fill=color,width=3)
        self.line(x-7,y+7,x+7,y-7,fill=color,width=3)

    def arrow(self,x,y,x2,y2,color=MUTED):
        self.line(x,y,x2,y2,fill=color,width=max(1,2*self.s),arrow='last')

    def panel(self,x,title):
        self.rect(x,5,x+285,224,fill=BG,outline='#3a5853')
        self.text(x+142.5,26,title,size=16,bold=True)

    def render(self,index):
        c=self.c;c.delete('all')
        if index==0:
            self.panel(5,tr('Обычная бактерия'));self.panel(310,tr('Развитая способность'))
            for x,extra in ((147,False),(452,True)):
                self.oval(x,85,40 if extra else 28,outline=BLUE,dash=(4,4))
                self.cell(x,85)
                for k in range(4+int(extra)):
                    xx=x-(4+int(extra))*13+26*k
                    self.rect(xx,135,xx+20,153,fill=RED if k==4 else FOOD,outline='')
                self.text(x,174,tr('−5 энергии') if extra else tr('−4 энергии'),RED if extra else GREEN,20,True)
                self.text(x,201,tr('За 4 шага'),MUTED,13)
        elif index==1:
            self.panel(5,tr('Обычная пища'));self.panel(310,tr('Яд'))
            for x,color,n in ((5,FOOD,tr('+64 энергии')),(310,RED,tr('Энергия → 0'))):
                self.cell(x+72,94);self.spot(x+215,94,color);self.arrow(x+92,94,x+202,94)
                self.text(x+142,151,n,color,19,True)
                self.text(x+142,181,tr('Питание') if color==FOOD else tr('Гибель бактерии'),MUTED)
        elif index==2:
            self.panel(5,tr('Без останков'));self.panel(310,tr('С останками'))
            self.cell(82,90);self.arrow(105,90,204,90)
            self.oval(221,90,13,outline='#506b64',dash=(3,3))
            self.text(147,154,tr('Ресурс не остаётся'),MUTED,15)
            self.cross(368,90);self.arrow(388,90,502,90);self.cell(522,90)
            self.text(452,151,tr('+32 энергии'),GREEN,20,True)
            self.text(452,181,tr('Останки исчезают'),MUTED)
        elif index==3:
            self.panel(5,tr('Охота выключена'));self.panel(310,tr('Война всех против всех'))
            self.cell(84,91);self.cell(210,91)
            self.line(112,91,182,91,fill=MUTED,dash=(4,4))
            self.text(147,151,tr('Не поедают друг друга'),MUTED,15)
            self.cell(371,91,PINK);self.cell(534,91,PINK)
            self.arrow(391,91,514,91,PINK)
            self.text(452,151,tr('+48 энергии'),PINK,20,True)
            self.text(452,181,tr('Пример: все против всех'),MUTED)
        elif index==5:
            self.panel(5,tr('Одна линия №3'));self.panel(310,tr('Разные линии'))
            # White ring denotes selection; dashed turquoise denotes a relative.
            self.cell(82,92,PINK);self.cell(214,92,GREEN)
            self.oval(82,92,19,outline='#fff',width=2)
            self.oval(214,92,19,outline=KIN_COLOR,width=2,dash=(3,2))
            self.arrow(108,92,188,92,MUTED)
            self.cross(148,92,RED)
            self.text(82,126,'№3',MUTED,13);self.text(214,126,'№3',MUTED,13)
            self.text(147,168,tr('Охота запрещена'),KIN_COLOR,17,True)
            self.cell(374,92,PINK);self.cell(534,92,GREEN)
            self.oval(374,92,19,outline='#fff',width=2)
            self.arrow(398,92,510,92,PINK)
            self.text(374,126,'№3',MUTED,13);self.text(534,126,'№7',MUTED,13)
            self.text(452,168,tr('Охота разрешена'),PINK,17,True)
            self.text(452,198,tr('Если произошёл контакт'),MUTED,12)
        elif index in (6,7,8):
            # Two contrasting contacts, not an animation or a simulated event.
            if index==8:
                cases=((tr('Сильнее жертвы'),GREEN,'120','80',True),(tr('Слабее жертвы'),PINK,'80','120',False))
            else:
                cases=((tr('Хищник и обычная'),GREEN,'','',True),(tr('Два хищника'),PINK,'','',index==6))
            for x,(title,color,e1,e2,allowed) in zip((5,310),cases):
                self.panel(x,title)
                self.cell(x+72,91,PINK);self.cell(x+215,91,color)
                self.arrow(x+94,91,x+192,91,PINK if allowed else MUTED)
                if not allowed:self.cross(x+144,91,RED)
                if e1:
                    self.text(x+72,126,'E='+e1,MUTED,13)
                    self.text(x+215,126,'E='+e2,MUTED,13)
                self.text(x+142,164,tr('Охота разрешена') if allowed else tr('Охота запрещена'),PINK if allowed else KIN_COLOR,17,True)
                self.text(x+142,195,tr('+48 энергии') if allowed else tr('Жертва защищена'),MUTED,13)
        elif index in (9,10,11):
            self.panel(5,tr('До отравления'))
            self.cell(82,92);self.spot(212,92,RED);self.arrow(105,92,192,92)
            self.text(147,154,tr('Красная точка'),RED,17,True)
            self.text(147,183,tr('При контакте E → 0'),MUTED,13)
            self.panel(310,tr('После отравления'))
            self.cross(378,92)
            if index==11:
                self.spot(517,92,RED)
                self.text(452,154,tr('Яд остался'),RED,18,True)
                self.text(452,182,tr('Следующая жертва возможна'),MUTED,12)
            else:
                self.oval(517,92,7,outline=RED,dash=(2,2))
                if index==10:
                    self.arrow(507,105,467,131)
                    self.spot(453,137,RED)
                    self.text(452,177,tr('Возврат по интервалу'),RED,15,True)
                    self.text(452,200,tr('Не более 1 порции за раз'),MUTED,12)
                else:
                    self.text(452,154,tr('Яд исчез'),RED,18,True)
                    self.text(452,182,tr('Не восстанавливается'),MUTED,13)
        elif index==12:
            self.panel(5,tr('Шаблон мира'));self.panel(310,tr('Опыт с изменениями'))
            for n,label in enumerate((tr('16 бактерий'),tr('64 порции'),tr('128 энергии'),tr('Набор правил'))):
                self.text(147,65+n*30,label,INK,16)
            self.text(452,75,tr('Выберите шаблон'),INK,17,True)
            self.text(452,119,'↓',MUTED,20)
            self.text(452,150,tr('Измените 1 параметр'),INK,16)
            self.text(452,196,tr('Подготовьте мир'),KIN_COLOR,15,True)
        elif index==13:
            self.panel(5,tr('Начальная популяция'));self.panel(310,tr('64 порции, 8 мест яда'))
            for row in range(2):
                for col in range(8):
                    self.cell(44+col*29,78+row*35)
            self.text(147,175,tr('16 разных основателей'),MUTED,14)
            for i in range(64):
                self.oval(350+(i%8)*29,53+(i//8)*17,5,fill=RED if i>=56 else FOOD,outline='')
            self.text(452,201,tr('56 еды + 8 яда'),MUTED,14)
        elif index==14:
            self.panel(5,tr('Обычное пополнение'));self.panel(310,tr('После кризиса'))
            for x,count in ((5,5),(310,2)):
                self.line(x+25,115,x+255,115,fill=MUTED,width=1,arrow='last')
                for i in range(count):
                    self.spot(x+30+i*(48 if count==5 else 192),115,FOOD)
                self.text(x+142,162,tr('Интервал 2 шага') if count==5 else tr('Интервал 8 шагов'),FOOD,17,True)
                self.text(x+142,192,tr('Если есть свободные места'),MUTED,12)
        else:
            self.panel(5,tr('Без диффузии'));self.panel(310,tr('Диффузия поля'))
            x,y=147,115
            self.line(x,y-58,x+72,y,x,y+58,x-72,y,x,y-58,fill=BLUE,dash=(4,4),width=2)
            self.spot(x,y);self.cell(x-31,y+35)
            self.text(147,196,tr('Местный сигнал от пищи'),MUTED,13)
            # Illustrative grid, not a numerical solution of the stencil.
            size=9
            gx,gy=380,45
            for row in range(16):
                for col in range(16):
                    dist=abs(row-7)+abs(col-8)
                    level=max(0,40-6*dist)
                    shade=f'#{int(16+level*.5):02x}{int(32+level*1.5):02x}{int(30+level*2.7):02x}'
                    self.rect(gx+size*col,gy+size*row,gx+size*(col+1),gy+size*(row+1),fill=shade,outline='#263f3e')
            self.spot(gx+size*8.5,gy+size*7.5)
            self.cell(gx+size*5.5,gy+size*10.5)
            self.text(452,204,tr('Сетка 16 × 16: плавное считывание'),MUTED,12)


class RuleGuide:
    def __init__(self,root,index):
        self.index=index
        d=self.window=tk.Toplevel(root)
        d.title(tr('Правила мира · FPGA Bacteria Lab'))
        d.transient(root)
        d.geometry(f'{min(820,root.winfo_screenwidth()-60)}x{min(590,root.winfo_screenheight()-90)}')
        d.minsize(700,500)
        d.bind('<Escape>',lambda _:d.destroy())
        frame=ttk.Frame(d,padding=12);frame.pack(fill='both',expand=True)
        sidebar=ttk.Frame(frame);sidebar.pack(side='left',fill='y',padx=(0,12))
        navbox=ttk.Frame(sidebar);navbox.pack(fill='both',expand=True)
        navscroll=ttk.Scrollbar(navbox,orient='vertical')
        self.nav=tk.Listbox(navbox,width=25,height=15,exportselection=False,activestyle='none',selectmode='browse',yscrollcommand=navscroll.set)
        for label in GUIDE_NAMES:self.nav.insert('end',label)
        navscroll.configure(command=self.nav.yview);navscroll.pack(side='right',fill='y')
        self.nav.pack(side='left',fill='both',expand=True)
        self.nav.bind('<<ListboxSelect>>',self.on_select)
        ttk.Button(sidebar,text=tr('Закрыть'),command=d.destroy).pack(fill='x',side='bottom')
        content=ttk.Frame(frame);content.pack(side='left',fill='both',expand=True)
        self.title=tk.StringVar()
        heading=ttk.Label(content,textvariable=self.title,font=('TkDefaultFont',16,'bold'),wraplength=500)
        heading.pack(fill='x',anchor='w',pady=(0,6))
        content.bind('<Configure>',lambda e:heading.configure(wraplength=max(200,e.width-4)))
        self.canvas=tk.Canvas(content,bg='#0b171b',width=600,height=230,highlightthickness=0)
        self.canvas.pack(fill='x')
        self.canvas.bind('<Configure>',lambda _:self.draw())
        # Scrollable explanatory text also works at larger system font sizes.
        area=ttk.Frame(content);area.pack(fill='both',expand=True,pady=(8,0))
        scroll=ttk.Scrollbar(area,orient='vertical')
        scroll.pack(side='right',fill='y')
        self.body=tk.Text(area,height=11,wrap='word',relief='flat',bd=0,padx=4,pady=4,
                          font='TkDefaultFont',yscrollcommand=scroll.set,cursor='arrow')
        self.body.pack(side='left',fill='both',expand=True);scroll.configure(command=self.body.yview)
        self.body.tag_configure('section',font=('TkDefaultFont',10,'bold'))
        ttk.Label(content,text=tr('Схема условная. Просмотр справки не изменяет текущий мир.'),wraplength=550).pack(anchor='w',pady=(5,0))
        self.select(index)

    def on_select(self,_event=None):
        sel=self.nav.curselection()
        if sel and sel[0]!=self.index:self.select(sel[0])

    def select(self,index):
        self.index=index
        self.nav.selection_clear(0,'end');self.nav.selection_set(index);self.nav.see(index)
        self.title.set(GUIDE_NAMES[index])
        self.body.configure(state='normal');self.body.delete('1.0','end')
        for i,t in enumerate(EXPLANATIONS[index]):
            if i:
                head,rest=t.split(':',1)
                self.body.insert('end',head+':','section')
                self.body.insert('end',rest+'\n\n')
            else:self.body.insert('end',t+'\n\n')
        self.body.configure(state='disabled');self.body.yview_moveto(0)
        self.draw()
        self.window.lift()

    def draw(self):
        Diagram(self.canvas).render(self.index)
