"""Presentation helpers, separate from the UART protocol and the simulation."""
from link import Config
from typing import NamedTuple, Optional

PRESETS = (
    ('Базовый мир', Config(), 'Контрольный опыт: пища исчерпаема, дополнительные правила выключены.'),
    ('Простой мир', Config(0x12345678,0,0,2,0,0), 'Пища каждые два шага, без дополнительных правил.'),
    ('Все функции', Config(0x12345678,0x87654321,31,2,80,400),
     'Все правила включены. Предел 400 шагов.'),
    ('Долгий опыт', Config(0x12345678,0x87654321,15,1,0,0),
     'Пища каждый шаг. Диффузия выключена. Без предела.'),
)

HUNT_MODES = ('Все против всех', 'Защита хищников', 'Сильный против слабого', 'Защита сородичей')
POISON_MODES = ('Одноразовый', 'Возобновляемый', 'Постоянный')
HUNT_TIPS = (
    'Хищник может поедать обычных и других хищников. Смотрите число обеих групп и гибель от охоты. Кнопка «?» — схема и проверка.',
    'Хищники не поедают других хищников. Если остались только розовые и не возникают обычные, число жертв охоты не растёт. Смотрите график состава популяции.',
    'Атакующий должен иметь строго больше энергии в момент контакта. На паузе выбирайте отдельные особи и смотрите E; снимки не фиксируют все атаки.',
    'Хищник не атакует особей с тем же номером основателя. Поставьте мир на паузу и выберите бактерию: пунктирные бирюзовые кольца показывают живых сородичей. Сравните с другими линиями; одинаковый цвет или ген не означает родство.',
)
POISON_TIPS = (
    'Яд исчезает после отравления и не возвращается. «Яд остался» только уменьшается, счётчик отравлений растёт. Смотрите красные точки.',
    'Яд исчезает после отравления; каждые N шагов восстанавливается одна отсутствующая порция. «Яд остался» может расти и падать. Проверьте график ресурсов.',
    'Красные точки и их количество сохраняются после контакта, а число отравлений может расти. Сравните «Яд остался» и гибель от яда.',
)
RULES = (
    ('Цена способностей', 'Развитая чувствительность или активное хищничество требуют ещё 1 единицу энергии каждый четвёртый шаг. Смотрите энергию выбранных бактерий и сравните голод, рождения и график генов при одинаковых Seed.'),
    ('Яд', 'При контакте с ядом бактерия теряет всю энергию. Смотрите «Яд остался» и накопленные отравления; число точек и способ восстановления выбираются ниже.'),
    ('Питание останками', 'Останки погибших от истощения и яда дают 32 единицы энергии при контакте. Смотрите крестики, «Останки» и recycled в CSV.'),
    ('Хищничество', 'Бактерии с геном охоты могут поглощать других при контакте и получать 48 единиц энергии. Кто может стать жертвой, зависит от режима охоты. Смотрите обычных, хищников и гибель от охоты.'),
    ('Диффузия', 'Пища создаёт химическое поле на сетке 16 × 16. Сигнал распространяется и затухает; бактерия считывает интерполяцию четырёх соседних узлов. Без галочки — местный сигнал. Включите «Поле сигнала», сравните голод, число живых и сигнал выбранной особи.'),
)

INITIAL_FIELDS = (
    ('Бактерий в начале', '1…64. Число основателей в новом мире. Максимум живых одновременно — 64. На шаге 0 проверьте число живых; далее смотрите рождения и выжившие линии.'),
    ('Порций пищи в начале', '0…64. При включённом яде заданное число порций занимают яд и обычная пища вместе. Пополнение настраивается отдельно. На шаге 0 проверьте пищу и «Яд остался».'),
    ('Энергия бактерии', '1…255. Начальная энергия каждой бактерии. При 128 без питания и дополнительных затрат энергии хватает на 128 шагов. Выберите особь и проверьте её энергию на шаге 0.'),
)

WORLD_FIELDS = (
    ('Пополнение пищи (шаги)', 'Интервал появления новых обычных порций: 0…255 шагов. 0 — не пополнять, 1 — каждый шаг, 2 — каждые два шага (примерно 0,2 с). Начальная пища остаётся. Смотрите график «Ресурсы» и голод.'),
    ('Кризис с шага', 'С указанного шага интервал пополнения пищи увеличивается в четыре раза. 0 — без кризиса. Допустимо 0…65535. Сравните пищу и живых до и после кризиса.'),
    ('Предел шагов', 'Мир останавливается на этом шаге. 0 — без ограничения. 10 шагов ≈ 1 секунда. Для серии опытов нужен ненулевой предел. Смотрите номер шага и состояние мира.'),
)

def elapsed(step):
    sec=step//10
    return f'{sec//3600:02d}:{sec//60%60:02d}:{sec%60:02d}.{step%10}'

def profile_name(cfg):
    return next((name for name,c,_ in PRESETS if cfg==c),'Свои параметры')

# Shared, read-only accounting. All counts describe a recorded/received snapshot.
class Ecology(NamedTuple):
    ordinary: Optional[int]
    hunters: Optional[int]
    poison: Optional[int]
    remains: Optional[int]

ECO_LABELS = ('Обычные', 'Хищники', 'Яд остался', 'Останки')
ECO_TIPS = (
    'Живые особи без активной способности охоты. Если хищничество выключено, все живые считаются обычными.',
    'Живые носители третьего бита гена при включённом хищничестве. Настройки берутся из снимка мира, а не из редактора.',
    'Активные красные точки сейчас. Одноразовый яд уменьшается, возобновляемый может расти и падать, постоянный сохраняется. Сравните с накопленными отравлениями.',
    'Останки, ещё доступные для питания. Не путать с числом погибших за весь опыт или накопленным recycled в CSV.',
)

def population_split(alive, carriers, flags):
    if not alive or (flags is not None and not flags & 8):
        return alive, 0
    if flags is None or carriers is None:
        return None, None
    return alive-carriers, carriers

def ecology_stats(w):
    alive=[c for c in w.cells if c[3]]
    ordinary,hunters=population_split(len(alive),sum(bool(c[6]&4) for c in alive),w.config.flags)
    return Ecology(ordinary,hunters,sum(bool(p[2] and p[3]) for p in w.food),sum(bool(c[11]) for c in w.cells))

def death_breakdown(initial,births,alive,kills,toxins):
    total=None if initial is None else initial+births-alive
    if total is not None and total<0:total=None
    hunger=None if None in (total,kills,toxins) else total-kills-toxins
    return total,hunger if hunger is not None and hunger>=0 else None,toxins,kills

KIN_COLOR = '#47f6e2'

def related(a,b):
    """Founder ID is the inherited lineage, not a gene or slot."""
    return a is not None and b is not None and a==b

def lineage_population(founders):
    founders=list(founders)
    return len(set(founders)) if None not in founders else None

def lineage_detail(founder,founders,flags,hunt_mode):
    if founder is None:
        return 'Основатель не записан — родство неизвестно.'
    founders=list(founders)
    count=sum(related(founder,v) for v in founders)
    text=f'Линия №{founder}: {count} живых (включая выбранную)'
    if None in founders:text=f'Линия №{founder}: известно {count} живых'
    if flags is None or (flags&8 and hunt_mode is None):
        return text+' · Режим защиты неизвестен'
    if flags&8 and hunt_mode==3:
        return text+' · Сородичи защищены от охоты друг друга'
    return text+' · Защита сородичей не включена'

def draw_kin_ring(canvas,x,y):
    canvas.create_oval(x-9,y-9,x+9,y+9,outline=KIN_COLOR,width=2,dash=(3,2))

def stats(w):
    alive=sum(c[3] for c in w.cells)
    food=sum(f[2] and not f[3] for f in w.food)
    total,hunger,_,_=death_breakdown(w.config.initial_bacteria,w.births,alive,w.kills,w.toxins)
    return alive,food,total,hunger

def death_counts(w):
    alive=sum(c[3] for c in w.cells)
    return death_breakdown(w.config.initial_bacteria,w.births,alive,w.kills,w.toxins)

def display_number(n):
    return '—' if n is None else str(n)

def death_text(counts):
    total,hunger,toxins,kills=map(display_number,counts)
    return f'Гибель: всего {total}  ·  голод* {hunger}  ·  яд {toxins}  ·  охота {kills}'

def predator_share(ecology):
    a,b=ecology[:2]
    return None if a is None or b is None or a+b==0 else round(100*b/(a+b),1)

def period_text(n):
    return f'каждые {n} шаг.' if n else 'выключено'

def seed_text(cfg):
    return f'{cfg.layout} / {cfg.behavior}'

def config_description(cfg):
    return (f'Расстановка: {cfg.layout}\nПоведение: {cfg.behavior}'
            f'{" (продолжение последовательности расстановки)" if not cfg.behavior else ""}\n'
            f'Начало: {cfg.initial_bacteria} бактерий, {cfg.initial_food} порций, энергия {cfg.initial_energy}\n'
            f'Пополнение пищи: {period_text(cfg.period)}\n'
            f'Кризис: {"с шага "+str(cfg.crisis) if cfg.crisis else "нет"}\n'
            f'Предел: {cfg.limit if cfg.limit else "без ограничения"}\n'
            f'Охота: {HUNT_MODES[cfg.hunt_mode] if cfg.flags&8 else "выкл."}\n'
            f'Яд: {POISON_MODES[cfg.poison_mode] if cfg.flags&2 else "выкл."}'
            + (f' · старт {min(cfg.initial_food,cfg.poison_count)}, мест {cfg.poison_count}'
               + (f' · каждые {cfg.poison_period} шаг.' if cfg.poison_mode==1 else '') if cfg.flags&2 else ''))

def ancestors(family, roots, limit=100):
    """Known nodes and missing parent placeholders, with no manufactured links."""
    nodes={}
    for uid in roots:
        seen=set()
        for _ in range(limit):
            if uid==65535 or uid in seen: break
            seen.add(uid)
            if uid not in family:
                nodes[uid]=None
                break
            parent,founder,g,genes=family[uid]
            nodes[uid]=(parent,founder,g,genes)
            uid=parent
    return nodes

def shade(value,brightness):
    # Contrast over the neutral dark-green world at zero concentration.
    v=max(0,min(40,value))*max(0,min(100,brightness))/100
    return f'#{int(16+v*.5):02x}{int(32+v):02x}{int(30+v*2):02x}'
