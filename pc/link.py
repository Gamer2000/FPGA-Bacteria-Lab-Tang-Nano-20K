"""One outstanding request on a nonblocking 115200 baud port."""
from i18n import tr
import struct
from functools import reduce
from operator import xor

from typing import NamedTuple
HEADER=b'\xba\x5a'
PERIOD=0.2
TIMEOUT=0.8
SIZE=1320
NAMES={b'P':tr('Пауза'), b'G':tr('Пуск'), b'R':tr('Сброс'), b'?':tr('Проверка'), b'S':tr('Снимок'), b'K':tr('Новый опыт')}

class Config(NamedTuple):
    layout:int=0x12345678
    behavior:int=0
    flags:int=0
    period:int=0
    crisis:int=0
    limit:int=0
    initial_bacteria:int=16
    initial_food:int=64
    initial_energy:int=128
    hunt_mode:int=0
    poison_mode:int=0
    poison_count:int=4
    poison_period:int=10

    def valid(self):
        return (0<=self.layout<2**32 and 0<=self.behavior<2**32 and
                0<=self.flags<=31 and 0<=self.period<=255 and 0<=self.crisis<=65535 and
                0<=self.limit<2**32 and 1<=self.initial_bacteria<=64 and
                0<=self.initial_food<=64 and 1<=self.initial_energy<=255 and 0<=self.hunt_mode<=3 and
                0<=self.poison_mode<=2 and 0<=self.poison_count<=64 and 1<=self.poison_period<=255)

    def command(self):
        if not self.valid():raise ValueError(tr('Недопустимые параметры мира'))
        raw=struct.pack('>IIBBHIBBBBBBB',*self)
        return b'K'+(raw+bytes([reduce(xor,raw)])).hex().upper().encode()+b'\n'

class World(NamedTuple):
    cells:list
    food:list
    births:int
    peak:int
    config:Config
    kills:int
    toxins:int
    meals:int
    grid:bytes

def decode(packet):
    if len(packet)!=SIZE or packet[:2]!=HEADER or reduce(xor,packet[2:],0):
        return None
    step,births,peak,kills,toxins,state,low=struct.unpack_from('<IHHHHBB',packet,2)
    cfg=Config(*struct.unpack_from('>IIBBHI',packet,16),*packet[1312:1319])
    if not cfg.valid():return None
    cells=[]; food=[]
    for x,y,e,status,signal,dna,uid,parent,gen,root,u,v,f in struct.iter_unpack('<6B3H4B',packet[32:1056]):
        if status>2 or bool(e)!=(status==1) or gen>peak or root>63 or (uid!=65535 and root>=cfg.initial_bacteria) or signal>40 or dna>31 or f>3:
            return None
        cells.append((x,y,e,status&1,gen,signal,dna&7,dna>>3,parent,uid,root,status>>1))
        food.append((u,v,f&1,f>>1))
    grid=bytes(packet[1056:1312])
    if max(grid)>40 or peak>births or cfg.flags>31:
        return None
    return step,state&1,World(cells,food,births,peak,cfg,kills,toxins,low+((state>>1)<<8),grid)

class Link:
    def __init__(self, port, now):
        self.port = port
        port.reset_input_buffer()
        self.buf = bytearray()
        self.ready = False
        self.pending = self.queued = None
        self.next_poll = self.probe_at = now
        self.rx = self.good = self.bad = self.timeouts = 0
        self.last_good = None
        self.s1_seen = False
        self.marker_tail = b''
        self.tx = 0
        self.last_ack = '—'
        self.note = tr('Проверяю версию FPGA…')

    def control(self, cmd):
        if cmd not in (b'P', b'G', b'R', b'?') and not (cmd.startswith(b'K') and len(cmd)==50):
            raise ValueError(cmd)
        if self.queued is None or cmd == b'R':
            self.queued = cmd
            return True
        return False

    def _send(self, cmd, now):
        self.buf.clear()
        if self.port.write(cmd) != len(cmd):
            raise OSError(tr('Команда не отправлена'))
        self.tx += 1
        cmd = cmd[:1]
        self.pending = cmd
        self.deadline = now + TIMEOUT
        if cmd == b'S':
            self.next_poll = now + PERIOD
        elif cmd != b'?':
            self.last_ack = NAMES[cmd] + tr(' — ожидание')

    def _read_frame(self):
        while True:
            index = self.buf.find(HEADER)
            if index < 0:
                self.buf[:] = self.buf[-1:]
                return None
            del self.buf[:index]
            if len(self.buf) < SIZE:
                return None
            frame = decode(self.buf[:SIZE])
            if frame is not None:
                self.buf.clear()
                return frame
            self.bad += 1
            del self.buf[0]

    def poll(self, now):
        # Drop orphaned data between transactions. Never replay a command on timeout.
        n = min(self.port.in_waiting, 65536)
        if n:
            chunk = self.port.read(n)
            self.rx += len(chunk)
            # Detect two consecutive copies even when USB reads split the pattern.
            # An S1 marker must never be treated as an ACK to a host request.
            probe = self.marker_tail + chunk
            if b'!S1TEST\n' * 2 in probe:
                self.s1_seen = True
            self.marker_tail = probe[-15:]
            if self.pending:
                self.buf.extend(chunk)
        event = None
        cmd = self.pending
        if cmd == b'S':
            frame = self._read_frame()
            if frame is not None:
                self.good += 1
                self.last_good = now
                self.note = tr('Связь есть')
                self.pending = None
                event = cmd, frame
        elif cmd:
            token = b'!167' + cmd + b'\n'
            if token in self.buf:
                self.ready = True
                self.pending = None
                self.note = tr('FPGA отвечает (протокол !167)')
                if cmd != b'?' or self.last_ack == '—':
                    self.last_ack = NAMES[cmd] + ' ✓'
                self.buf.clear()
                event = cmd, None
            else:
                self.buf[:] = self.buf[-5:]
        if self.pending and now >= self.deadline:
            self.timeouts += 1
            self.ready = False
            self.note = (tr('Нет ответа на ') + cmd.decode() +
                         (tr(' • проверьте порт и версию 1.6.7') if cmd == b'?' else tr(' • проверяю связь')))
            if cmd not in (b'S', b'?'):
                self.last_ack = NAMES[cmd] + tr(' — нет подтверждения')
            self.pending = None
            self.buf.clear()
            self.probe_at = now + (0.25 if cmd == b'?' else 0)
        if not self.pending:
            if self.queued is not None:
                cmd, self.queued = self.queued, None
                self._send(cmd, now)
            elif not self.ready and now >= self.probe_at:
                self._send(b'?', now)
            elif self.ready and now >= self.next_poll:
                self._send(b'S', now)
        return event
