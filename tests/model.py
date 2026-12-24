"""Independent integer reference for the v1.6.7 toy world, one yield per tick."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from link import Config,World

def scramble(s):
    return (((s<<8)|(s>>24))^(s<<13)^(s>>7)^0x9e3779b9)&0xffffffff

def distance(a,b):
    return abs((a-b+128)%256-128)

def interpolate(grid,x,y):
    # Cell values are at centers (8, 24, ..., 248); positions wrap.
    gx,gy=(x-8)%256,(y-8)%256
    ix,iy=gx//16,gy//16
    fx,fy=gx%16,gy%16
    return (grid[iy*16+ix]*(16-fx)*(16-fy)
            +grid[iy*16+(ix+1)%16]*fx*(16-fy)
            +grid[((iy+1)%16)*16+ix]*(16-fx)*fy
            +grid[((iy+1)%16)*16+(ix+1)%16]*fx*fy)//256

def model(cfg, smooth=True, predator_war=True):
    s,behavior,flags,period,crisis,limit,n,portions,energy,hunt_mode,poison_mode,poison_count,poison_period=cfg
    bad_count=min(poison_count,portions) if flags&2 else 0
    poison_start=64-poison_count
    poison_supply=s^0xb4d2a793
    regular=portions-bad_count
    supply=s^0x51a9beef
    b=[]; food=[]; heading=[]
    for i in range(64):
        live=int(i<n)
        genes=4 if flags&8 and live and i%4==3 else 0
        b.append([s&255,(s>>8)&255,energy*live,live,0,0,genes,0,65535,i if live else 65535,i,0])
        food.append([(s>>16)&255,s>>24,int(i<regular or poison_start<=i<poison_start+bad_count),int(i>=poison_start and flags&2!=0)])
        heading.append(i%4)
        s=scramble(s)
    s=behavior or s
    tick=births=peak=kills=toxins=meals=timer=0
    grid=[0]*256
    while True:
        yield World(list(map(tuple,b)),list(map(tuple,food)),births,peak,cfg,kills,toxins,meals,bytes(grid))
        if period:
            if not timer:
                timer=period*(4 if crisis and tick>=crisis else 1)
                supply=scramble(supply)
                for f in food:
                    if not f[2] and not f[3]:
                        f[:3]=[supply&255,(supply>>16)&255,1]
                        break
            timer-=1
        if flags&2 and poison_mode==1 and poison_count and (tick+1)%poison_period==0:
            poison_supply=scramble(poison_supply)
            for f in food:
                if not f[2] and f[3]:
                    f[:3]=[poison_supply&255,(poison_supply>>16)&255,1]
                    break
        if flags&16:
            grid=[(3*grid[i]+grid[i-16]+grid[(i+16)%256]+grid[(i&240)+(i+1)%16]+grid[(i&240)+(i-1)%16])//8 for i in range(256)]
            for u,v,on,bad in food:
                if on and not bad:grid[(v&240)+u//16]=40
        active=[c[3] for c in b]
        for i,c in enumerate(b):
            r=s
            s=((s<<1)&0xffffffff)|((s^(s>>1)^(s>>21)^(s>>31))&1)
            if not active[i]:continue
            dna=c[6]; h=heading[i]
            x=c[0]=(c[0]+(1,-1,0,0)[h])%256
            y=c[1]=(c[1]+(0,0,1,-1)[h])%256
            extra=bool(flags&1 and (dna&1 or (flags&8 and dna&4)) and tick%4==3)
            e=max(0,c[2]-1-extra)
            ate=False; signal=0
            for j,(u,v,on,bad) in enumerate(food):
                dx,dy=distance(x,u),distance(y,v)
                victim=b[j]
                close=not ate and distance(x,victim[0])<=3 and distance(y,victim[1])<=3
                if not ate and on and max(dx,dy)<=8:
                    ate=True
                    if not bad or poison_mode!=2:food[j][2]=0
                    e=0 if bad else min(255,e+64)
                    toxins+=bad
                elif close and flags&4 and victim[11]:
                    ate=True; victim[11]=0; meals=min(32767,meals+1); e=min(255,e+32)
                elif close and flags&8 and dna&4 and active[j] and i!=j and (
                    (hunt_mode==0 and predator_war) or
                    ((hunt_mode==1 or not predator_war) and not victim[6]&4) or
                    (hunt_mode==2 and predator_war and e>victim[2]) or
                    (hunt_mode==3 and predator_war and c[10]!=victim[10])):
                    ate=True; active[j]=victim[3]=victim[2]=0
                    kills+=1;e=min(255,e+48)
                elif on and not bad:
                    signal=max(signal,(40 if dna&1 else 32)-dx-dy)
            if flags&16:signal=max(0,(interpolate(grid,x,y) if smooth else grid[(y&240)+x//16])-(0 if dna&1 else 8))
            if signal<c[5] or (signal==c[5] and not ((r>>4)&(15 if dna&2 else 7))):
                heading[i]^=(1,2,3,1)[r&3]
            c[2]=e;c[5]=signal
            if not e:
                c[3]=active[i]=0;c[11]=int(bool(flags&4))
            if e>=(184 if dna&4 else 200) and births<65535-n:
                for j,q in enumerate(b):
                    if q[3]:continue
                    change=(s>>12)&15
                    if change>3:change=0
                    child=dna^(0,1,2,4)[change]
                    b[j]=[(x+1)%256,y,e//2,1,c[4]+1,0,child,change,c[9],n+births,c[10],0]
                    active[j]=0;heading[j]=(heading[i]+1)%4
                    c[2]-=e//2;births+=1;peak=max(peak,c[4]+1)
                    break
        tick+=1
