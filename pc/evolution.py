"""Read-only evolution metrics from complete snapshots; no simulation or UART."""
from i18n import tr
from typing import NamedTuple, Optional
import colorsys

MUTATION_NAMES=('none','range','turn','threshold')
MUTATION_LABELS=(tr('Дальность'),tr('Поворот'),tr('Порог деления'))
MODES=(tr('Генетические линии'),tr('Доминирование'),tr('Геномы'),tr('Мутации при рождении'),tr('Устойчивость'))
MOD_COLORS=('#69b9ff','#eb90ed','#ff8169')
GENOME_COLORS=('#acb7b1','#66dd98','#79c7ff','#f2ca65','#ff7abb','#bd94ff','#ff9965','#50e2dc')

class Evolution(NamedTuple):
    lineages: Optional[bytes]
    genomes: Optional[bytes]
    mutations: Optional[bytes]

class Sample(NamedTuple):
    step:int
    alive:int
    evolution:Evolution

def tally(values,n):
    counts=bytearray(n)
    for v in values:
        if v is None or not 0<=v<n:return None
        counts[v]+=1
    return bytes(counts)

def mutation_code(value):
    return MUTATION_NAMES.index(value) if value in MUTATION_NAMES else None

def measure(cells):
    """Iterable of triples (founder, 3-bit genome, mutation at own birth), living only."""
    data=list(cells)
    return Evolution(tally((c[0] for c in data),64),
                     tally((c[1] for c in data),8),
                     tally((c[2] for c in data),4))

def from_world(step,w):
    live=[c for c in w.cells if c[3]]
    return Sample(step,len(live),measure((c[10],c[6],c[7]) for c in live))

def richness(counts):
    return sum(bool(k) for k in counts) if counts is not None else None

def leaders(sample):
    """All tied leaders, count, share. Extinction has no defined dominant share."""
    counts=sample.evolution.lineages
    if counts is None or not sample.alive:return (),None,None
    m=max(counts)
    return tuple(i for i,v in enumerate(counts) if v==m),m,100*m/sample.alive

def lineage_color(i):
    # Golden-angle hue, with a fixed identity over the entire experiment.
    rgb=colorsys.hsv_to_rgb((i*0.61803398875+0.38)%1,.58,.96)
    return '#'+''.join(f'{round(x*255):02x}' for x in rgb)

def peak_counts(samples,kind,n):
    out=[0]*n
    known=False
    for s in samples:
        values=getattr(s.evolution,kind)
        if values is not None:
            known=True
            for i,v in enumerate(values):out[i]=max(out[i],v)
    return out if known else None

def top_lineages(samples,limit=5):
    peaks=peak_counts(samples,'lineages',64)
    if peaks is None:return ()
    return tuple(sorted((i for i,v in enumerate(peaks) if v),key=lambda i:(-peaks[i],i))[:limit])

def describe(sample):
    e=sample.evolution
    ids,m,p=leaders(sample)
    if not sample.alive:dom=tr('Вымирание · доминирование не определено')
    elif e.lineages is None:dom=tr('Доминирование неизвестно')
    else:
        names=', '.join('№'+str(i) for i in ids[:5])
        if len(ids)>5:names+=tr(' и ещё {0}').format(format(len(ids) - 5, ''))
        dom=tr('Лидер')+(tr('ы') if len(ids)>1 else '')+f': {names} · {m}/{sample.alive} ({p:.1f} %)'
    n=richness(e.lineages);g=richness(e.genomes)
    return tr('Шаг {0} · Живых {1}/64 · Линий {2} · Геномов {3}\n{4}').format(format(sample.step, ''), format(sample.alive, ''), format(n if n is not None else '—', ''), format(g if g is not None else '—', ''), format(dom, ''))

def stability(samples):
    if not samples:return tr('Нет снимков')
    n=len(samples);vals=[s.alive for s in samples]
    return (tr('Наблюдение: шаги {0}…{1} · {2} кадров · Живых: мин {3}, среднее {4}, макс {5}. Среднее по кадрам, не по всем шагам; это описание наблюдения, не прогноз.').format(format(samples[0].step, ''), format(samples[-1].step, ''), format(n, ''), format(min(vals), ''), format(sum(vals) / n, '.1f'), format(max(vals), '')))

def count_at(s,kind,i):
    v=getattr(s.evolution,kind)
    return None if v is None else v[i]

def series_for(samples,mode,selected=None):
    """(label, color, accessor) pairs; absent metadata is a gap, never zero."""
    if mode==MODES[0]:
        peaks=peak_counts(samples,'lineages',64)
        ids=(selected,) if selected is not None else top_lineages(samples)
        series=[(f'№{i}',lineage_color(i),lambda s,i=i:count_at(s,'lineages',i)) for i in ids]
        if selected is None and peaks is not None and sum(bool(k) for k in peaks)>len(ids):
            def remaining(s):
                v=s.evolution.lineages
                return None if v is None else sum(v)-sum(v[i] for i in ids)
            series.append((tr('Другие'),'#aebdb6',remaining))
        return 64,series
    if mode==MODES[1]:
        return 100,[(tr('Доля лидера, %'),'#f2ca65',lambda s:leaders(s)[2])]
    if mode==MODES[2]:
        ids=tuple(i for i,v in enumerate(peak_counts(samples,'genomes',8) or []) if v)
        return 64,[(f'{i:03b}',GENOME_COLORS[i],lambda s,i=i:count_at(s,'genomes',i)) for i in ids]
    if mode==MODES[3]:
        return 64,[(label,color,lambda s,i=i:count_at(s,'mutations',i+1)) for i,(label,color) in enumerate(zip(MUTATION_LABELS,MOD_COLORS))]
    return 64,[(tr('Живые'),'#65df91',lambda s:s.alive),(tr('Линии'),'#69b9ff',lambda s:richness(s.evolution.lineages)),(tr('Размер лидера'),'#f2ca65',lambda s:leaders(s)[1] if s.alive else 0)]

def pixel_groups(samples,getter,left,right):
    """Keep extrema and last sample per screen column; never bridge missing data."""
    bins={};seg=0
    if not samples:return bins
    a,b=samples[0].step,samples[-1].step
    for s in samples:
        value=getter(s)
        if value is None:
            seg+=1;continue
        x=left+round((s.step-a)*(right-left)/max(1,b-a))
        old=bins.get(x)
        bins[x]=(min(old[0],value),max(old[1],value),value,seg) if old and old[3]==seg else (value,value,value,seg)
    return bins

def table_rows(samples,current,mode,peaks=None):
    if mode==MODES[2]:
        kind,n='genomes',8;label=lambda i:f'{i:03b}'
    elif mode==MODES[3]:
        kind,n='mutations',4;label=lambda i:(tr('Без мутации'),*MUTATION_LABELS)[i]
    else:
        kind,n='lineages',64;label=lambda i:f'№{i}'
    peak=peaks if peaks is not None else peak_counts(samples,kind,n)
    values=getattr(current.evolution,kind)
    if peak is None:return []
    ids=range(n) if kind!='lineages' else [i for i,v in enumerate(peak) if v]
    if kind=='lineages':ids=sorted(ids,key=lambda i:(-(values[i] if values is not None else 0),-peak[i],i))
    return [(i,label(i),values[i] if values is not None else None,
             (100*values[i]/current.alive if values is not None and current.alive else None),peak[i]) for i in ids]
