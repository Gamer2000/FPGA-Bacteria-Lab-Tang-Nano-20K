"""Decode the actual three inherited bits of FPGA firmware 1.6.7."""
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
        return 'Геном: нет данных'
    if flags is None:
        sensor = f'дальность {t.radius} / вычет поля {t.field_offset}'
    elif flags&16:
        sensor = f'поле −{t.field_offset} (минимум 0)'
    else:
        sensor = f'дальность {t.radius}'
    h = active_hunter(dna,flags)
    hunting = ('охота активна' if h else
               'ген охоты есть, правило выключено' if t.hunt_gene and h is False else
               'ген охоты есть, правило неизвестно' if t.hunt_gene else 'без гена охоты')
    return f'Геном {dna:03b}: {sensor}; поворот 1/{t.turn}*; деление E≥{t.threshold}; {hunting}'

def mutation_text(dna, change, generation):
    if generation == 0:
        return 'Основатель: исходный геном, не новая мутация'
    if traits_for(dna) is None or change is None or change not in (0,1,2,3):
        return 'Мутация при рождении: нет данных'
    if not change:
        return 'При рождении: геном унаследован без изменения'
    mask = (0,1,2,4)[change]
    parent = dna ^ mask
    return f'При рождении: {parent:03b} → {dna:03b} ({("","чувствительность","поворот","деление/охота")[change]})'

def genome_rows():
    for dna in range(8):
        t = traits_for(dna)
        yield (f'{dna:03b}', t.radius, t.field_offset, f'1/{t.turn}', t.threshold,
               'есть' if t.hunt_gene else 'нет')
