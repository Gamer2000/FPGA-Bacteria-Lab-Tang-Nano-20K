"""Presentation helpers, separate from the UART protocol and the simulation."""
from i18n import tr
from link import Config
from typing import NamedTuple, Optional

PRESETS = (
    (tr('Базовый мир'), Config(), tr('Контрольный опыт: пища исчерпаема, дополнительные правила выключены.')),
    (tr('Простой мир'), Config(0x12345678,0,0,2,0,0), tr('Пища каждые два шага, без дополнительных правил.')),
    (tr('Все функции'), Config(0x12345678,0x87654321,31,2,80,400),
     tr('Все правила включены. Предел 400 шагов.')),
    (tr('Долгий опыт'), Config(0x12345678,0x87654321,15,1,0,0),
     tr('Пища каждый шаг. Диффузия выключена. Без предела.')),
)

HUNT_MODES = (tr('Все против всех'), tr('Защита хищников'), tr('Сильный против слабого'), tr('Защита сородичей'))
POISON_MODES = (tr('Одноразовый'), tr('Возобновляемый'), tr('Постоянный'))
HUNT_TIPS = (
    tr('Хищник может поедать обычных и других хищников. Смотрите число обеих групп и гибель от охоты. Кнопка «?» — схема и проверка.'),
    tr('Хищники не поедают других хищников. Если остались только розовые и не возникают обычные, число жертв охоты не растёт. Смотрите график состава популяции.'),
    tr('Атакующий должен иметь строго больше энергии в момент контакта. На паузе выбирайте отдельные особи и смотрите E; снимки не фиксируют все атаки.'),
    tr('Хищник не атакует особей с тем же номером основателя. Поставьте мир на паузу и выберите бактерию: пунктирные бирюзовые кольца показывают живых сородичей. Сравните с другими линиями; одинаковый цвет или ген не означает родство.'),
)
POISON_TIPS = (
    tr('Яд исчезает после отравления и не возвращается. «Яд остался» только уменьшается, счётчик отравлений растёт. Смотрите красные точки.'),
    tr('Яд исчезает после отравления; каждые N шагов восстанавливается одна отсутствующая порция. «Яд остался» может расти и падать. Проверьте график ресурсов.'),
    tr('Красные точки и их количество сохраняются после контакта, а число отравлений может расти. Сравните «Яд остался» и гибель от яда.'),
)
RULES = (
    (tr('Цена способностей'), tr('Развитая чувствительность или активное хищничество требуют ещё 1 единицу энергии каждый четвёртый шаг. Смотрите энергию выбранных бактерий и сравните голод, рождения и график генов при одинаковых Seed.')),
    (tr('Яд'), tr('При контакте с ядом бактерия теряет всю энергию. Смотрите «Яд остался» и накопленные отравления; число точек и способ восстановления выбираются ниже.')),
    (tr('Питание останками'), tr('Останки погибших от истощения и яда дают 32 единицы энергии при контакте. Смотрите крестики, «Останки» и recycled в CSV.')),
    (tr('Хищничество'), tr('Бактерии с геном охоты могут поглощать других при контакте и получать 48 единиц энергии. Кто может стать жертвой, зависит от режима охоты. Смотрите обычных, хищников и гибель от охоты.')),
    (tr('Диффузия'), tr('Пища создаёт химическое поле на сетке 16 × 16. Сигнал распространяется и затухает; бактерия считывает интерполяцию четырёх соседних узлов. Без галочки — местный сигнал. Включите «Поле сигнала», сравните голод, число живых и сигнал выбранной особи.')),
)

INITIAL_FIELDS = (
    (tr('Бактерий в начале'), tr('1…64. Число основателей в новом мире. Максимум живых одновременно — 64. На шаге 0 проверьте число живых; далее смотрите рождения и выжившие линии.')),
    (tr('Порций пищи в начале'), tr('0…64. При включённом яде заданное число порций занимают яд и обычная пища вместе. Пополнение настраивается отдельно. На шаге 0 проверьте пищу и «Яд остался».')),
    (tr('Энергия бактерии'), tr('1…255. Начальная энергия каждой бактерии. При 128 без питания и дополнительных затрат энергии хватает на 128 шагов. Выберите особь и проверьте её энергию на шаге 0.')),
)

WORLD_FIELDS = (
    (tr('Пополнение пищи (шаги)'), tr('Интервал появления новых обычных порций: 0…255 шагов. 0 — не пополнять, 1 — каждый шаг, 2 — каждые два шага (примерно 0,2 с). Начальная пища остаётся. Смотрите график «Ресурсы» и голод.')),
    (tr('Кризис с шага'), tr('С указанного шага интервал пополнения пищи увеличивается в четыре раза. 0 — без кризиса. Допустимо 0…65535. Сравните пищу и живых до и после кризиса.')),
    (tr('Предел шагов'), tr('Мир останавливается на этом шаге. 0 — без ограничения. 10 шагов ≈ 1 секунда. Для серии опытов нужен ненулевой предел. Смотрите номер шага и состояние мира.')),
)

def elapsed(step):
    sec=step//10
    return f'{sec//3600:02d}:{sec//60%60:02d}:{sec%60:02d}.{step%10}'

def profile_name(cfg):
    return next((name for name,c,_ in PRESETS if cfg==c),tr('Свои параметры'))

# Shared, read-only accounting. All counts describe a recorded/received snapshot.
class Ecology(NamedTuple):
    ordinary: Optional[int]
    hunters: Optional[int]
    poison: Optional[int]
    remains: Optional[int]

ECO_LABELS = (tr('Обычные'), tr('Хищники'), tr('Яд остался'), tr('Останки'))
ECO_TIPS = (
    tr('Живые особи без активной способности охоты. Если хищничество выключено, все живые считаются обычными.'),
    tr('Живые носители третьего бита гена при включённом хищничестве. Настройки берутся из снимка мира, а не из редактора.'),
    tr('Активные красные точки сейчас. Одноразовый яд уменьшается, возобновляемый может расти и падать, постоянный сохраняется. Сравните с накопленными отравлениями.'),
    tr('Останки, ещё доступные для питания. Не путать с числом погибших за весь опыт или накопленным recycled в CSV.'),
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
        return tr('Основатель не записан — родство неизвестно.')
    founders=list(founders)
    count=sum(related(founder,v) for v in founders)
    text=tr('Линия №{0}: {1} живых (включая выбранную)').format(format(founder, ''), format(count, ''))
    if None in founders:text=tr('Линия №{0}: известно {1} живых').format(format(founder, ''), format(count, ''))
    if flags is None or (flags&8 and hunt_mode is None):
        return text+tr(' · Режим защиты неизвестен')
    if flags&8 and hunt_mode==3:
        return text+tr(' · Сородичи защищены от охоты друг друга')
    return text+tr(' · Защита сородичей не включена')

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
    return tr('Гибель: всего {0}  ·  голод* {1}  ·  яд {2}  ·  охота {3}').format(format(total, ''), format(hunger, ''), format(toxins, ''), format(kills, ''))

def predator_share(ecology):
    a,b=ecology[:2]
    return None if a is None or b is None or a+b==0 else round(100*b/(a+b),1)

def period_text(n):
    return tr('каждые {0} шаг.').format(format(n, '')) if n else tr('выключено')

def seed_text(cfg):
    return f'{cfg.layout} / {cfg.behavior}'

def config_description(cfg):
    return (tr('Расстановка: {0}\nПоведение: {1}{2}\nНачало: {3} бактерий, {4} порций, энергия {5}\nПополнение пищи: {6}\nКризис: {7}\nПредел: {8}\nОхота: {9}\nЯд: {10}').format(format(cfg.layout, ''), format(cfg.behavior, ''), format(tr(' (продолжение последовательности расстановки)') if not cfg.behavior else '', ''), format(cfg.initial_bacteria, ''), format(cfg.initial_food, ''), format(cfg.initial_energy, ''), format(period_text(cfg.period), ''), format(tr('с шага ') + str(cfg.crisis) if cfg.crisis else tr('нет'), ''), format(cfg.limit if cfg.limit else tr('без ограничения'), ''), format(HUNT_MODES[cfg.hunt_mode] if cfg.flags & 8 else tr('выкл.'), ''), format(POISON_MODES[cfg.poison_mode] if cfg.flags & 2 else tr('выкл.'), ''))
            + (tr(' · старт {0}, мест {1}').format(format(min(cfg.initial_food, cfg.poison_count), ''), format(cfg.poison_count, ''))
               + (tr(' · каждые {0} шаг.').format(format(cfg.poison_period, '')) if cfg.poison_mode==1 else '') if cfg.flags&2 else ''))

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
