"""Verify every saved v1.6 state, including reset boundaries and configuration changes."""
import csv,sys
from itertools import groupby
from model import Config,model
from app import HEADER,write_frame

def check(path):
    session=None; count=0; runs=0
    with open(path,encoding='utf-8-sig',newline='') as src:
        reader=csv.DictReader(src)
        if reader.fieldnames!=HEADER:raise ValueError('Нужен снимок или журнал мира v1.6')
        for key,records in groupby(reader,lambda r:(r['session'],r['frame'],r['unix_time'],r['step'])):
            rows=list(records)
            first=rows[0]; step=int(key[3]); cfg=Config(*(int(first[k]) for k in Config._fields))
            if step<0 or (cfg.limit and step>cfg.limit):raise ValueError('Неверный шаг')
            if session!=key[0]:
                runs+=1;session=key[0];ref=model(cfg);k=-1;old=cfg
            if cfg!=old or step<k:raise ValueError('Изменились условия внутри одного опыта')
            while k<step:
                w=next(ref);k+=1
                if not any(c[3] for c in w.cells) and not cfg.period and not cfg.flags&16 and not (cfg.flags&2 and cfg.poison_mode==1 and cfg.poison_count):k=step
            if len(rows)!=128:raise ValueError(f'На шаге {step} получено {len(rows)} строк вместо 128')
            class Expected:
                def __init__(self):self.i=0
                def writerow(self,row):
                    for name,v in zip(HEADER,row):
                        if str(v)!=rows[self.i][name]:raise ValueError(f'Опыт {session}, шаг {step}, строка {self.i}, {name} — ожидалось {v}, получено {rows[self.i][name]}')
                    self.i+=1
            write_frame(Expected(),(key[1],key[2],step,first['running'],w,session))
            count+=1
    if not count:raise ValueError('Нет данных')
    print(f'Проверено кадров {count}, опытов {runs}. Все сохранённые состояния совпали.')

if __name__=='__main__':
    if len(sys.argv)!=2:sys.exit('python3 tests/check_csv.py universe.csv')
    try:check(sys.argv[1])
    except (ValueError,OSError,KeyError) as err:sys.exit(str(err))
