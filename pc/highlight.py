"""Read-only group highlighting, shared by live view and offline replay."""
from i18n import tr
import tkinter as tk
from tkinter import ttk

from presentation import KIN_COLOR, related, draw_kin_ring

LINEAGE = tr('По линии')
GENOME = tr('По геному')
INDIVIDUAL = tr('Только особь')
MODES = (LINEAGE, GENOME, INDIVIDUAL)
GENOME_COLOR = '#87b4ff'

def matches_group(mode, selected_founder, selected_genome, founder, genome):
    if mode == LINEAGE:
        return related(selected_founder, founder)
    if mode == GENOME:
        return selected_genome is not None and genome is not None and selected_genome == genome
    return False

def draw_group_ring(canvas, x, y, mode):
    if mode == LINEAGE:
        draw_kin_ring(canvas, x, y)
    elif mode == GENOME:
        canvas.create_oval(x-9,y-9,x+9,y+9,outline=GENOME_COLOR,width=2,dash=(5,2))

def genome_group_detail(dna, individuals):
    """Individuals is an iterable of (founder, genome) for living organisms."""
    if dna is None:
        return tr('Геном неизвестен — группа не выделена.')
    data = list(individuals)
    matched = [founder for founder, gene in data if gene == dna]
    count = len(matched)
    unknown_genome = any(gene is None for _,gene in data)
    unknown_founder = any(founder is None for founder in matched)
    text = tr('Геном {0}: {1}{2} живых (включая выбранную)').format(format(dna, '03b'), format(tr('известно ') if unknown_genome else '', ''), format(count, ''))
    if not unknown_genome and not unknown_founder:
        text += tr(' · Линий: {0}').format(format(len(set(matched)), ''))
    return text

class HighlightSelector(ttk.Frame):
    """Mode change only calls a view redraw callback; no world commands."""
    def __init__(self,parent,change):
        super().__init__(parent)
        self.change=change
        self.mode=tk.StringVar(master=self,value=LINEAGE)
        ttk.Label(self,text=tr('Выделять:')).pack(side='left',padx=(0,4))
        self.select=ttk.Combobox(self,textvariable=self.mode,values=MODES,state='readonly',width=15)
        self.select.pack(side='left')
        self.select.bind('<<ComboboxSelected>>',self.update_mode)
        self.mark=tk.Canvas(self,width=15,height=15,highlightthickness=0,bg='#10201e')
        self.mark.pack(side='left',padx=(8,4))
        self.caption=ttk.Label(self)
        self.caption.pack(side='left',fill='x',expand=True)
        self.update_legend()

    def update_legend(self):
        mode=self.mode.get()
        self.mark.delete('all')
        if mode==LINEAGE:
            self.mark.create_oval(2,2,13,13,outline=KIN_COLOR,width=2,dash=(3,2))
            self.caption.configure(text=tr('Сородичи'))
        elif mode==GENOME:
            self.mark.create_oval(2,2,13,13,outline=GENOME_COLOR,width=2,dash=(5,2))
            self.caption.configure(text=tr('Тот же геном'))
        else:
            self.mark.create_oval(2,2,13,13,outline='#ffffff',width=2)
            self.caption.configure(text=tr('Только выбранная особь'))

    def update_mode(self,event=None):
        self.update_legend()
        self.change(self.mode.get())
