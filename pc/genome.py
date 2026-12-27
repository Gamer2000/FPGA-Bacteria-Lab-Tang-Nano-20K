"""Decode the actual three inherited bits of FPGA firmware 1.6.7."""
from i18n import tr
from typing import NamedTuple

class Traits(NamedTuple):
    radius: int
    turn: int
    threshold: int
    field_offset: int
    hunt_gene: bool

def traits_for(dna):
    if dna is None or not 0 <= dna <= 7:
        return None
    return Traits(40 if dna&1 else 32, 16 if dna&2 else 8,
                  184 if dna&4 else 200, 0 if dna&1 else 8, bool(dna&4))

def active_hunter(dna, flags):
    if traits_for(dna) is None or flags is None:
        return None
    return bool(dna&4 and flags&8)

def extra_cost(dna, flags):
    if traits_for(dna) is None or flags is None:
        return None
    return bool(flags&1 and (dna&1 or (flags&8 and dna&4)))

def summary(dna, flags):
    t = traits_for(dna)
    if t is None:
        return tr('Геном: нет данных')
    if flags is None:
        sensor = tr('дальность {0} / вычет поля {1}').format(format(t.radius, ''), format(t.field_offset, ''))
    elif flags&16:
        sensor = tr('поле −{0} (минимум 0)').format(format(t.field_offset, ''))
    else:
        sensor = tr('дальность {0}').format(format(t.radius, ''))
    h = active_hunter(dna,flags)
    hunting = (tr('охота активна') if h else
               tr('ген охоты есть, правило выключено') if t.hunt_gene and h is False else
               tr('ген охоты есть, правило неизвестно') if t.hunt_gene else tr('без гена охоты'))
    return tr('Геном {0}: {1}; поворот 1/{2}*; деление E≥{3}; {4}').format(format(dna, '03b'), format(sensor, ''), format(t.turn, ''), format(t.threshold, ''), format(hunting, ''))

def mutation_text(dna, change, generation):
    if generation == 0:
        return tr('Основатель: исходный геном, не новая мутация')
    if traits_for(dna) is None or change is None or change not in (0,1,2,3):
        return tr('Мутация при рождении: нет данных')
    if not change:
        return tr('При рождении: геном унаследован без изменения')
    mask = (0,1,2,4)[change]
    parent = dna ^ mask
    return tr('При рождении: {0} → {1} ({2})').format(format(parent, '03b'), format(dna, '03b'), format(('', tr('чувствительность'), tr('поворот'), tr('деление/охота'))[change], ''))

def genome_rows():
    for dna in range(8):
        t = traits_for(dna)
        yield (f'{dna:03b}', t.radius, t.field_offset, f'1/{t.turn}', t.threshold,
               tr('есть') if t.hunt_gene else tr('нет'))
