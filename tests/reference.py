"""Small independent reference for the deterministic 256 x 256 world."""
import struct
from pathlib import Path


def world(mode='genes',seed=0x12345678):
    s=seed
    cells=[]
    food=[]
    for i in range(64):
        x,y,u,v=struct.pack('<I',s)
        cells.append([x,y,128 if i<16 else 0,int(i<16),0,0,i%4,0,0,65535])
        food.append([u,v,1])
        s=((s<<8)^(s>>24)^(s<<13)^(s>>7)^0x9e3779b9)&0xffffffff
    births=peak=0
    ids=list(range(64))
    while True:
        yield ([tuple(c) for c in cells],[tuple(p) for p in food],births,peak)
        for i,(x,y,e,h,g,last,heading,dna,change,parent) in enumerate([tuple(c) for c in cells]):
            noise=s
            s=((s<<1)&0xffffffff)|((s^(s>>1)^(s>>21)^(s>>31))&1)
            if not h:
                continue
            if mode=='random':
                heading=noise&3
            x=(x+[1,-1,0,0][heading])%256
            y=(y+[0,0,1,-1][heading])%256
            e-=1
            sense=0
            ate=False
            for j,(u,v,active) in enumerate(food):
                if not active:
                    continue
                dx=abs((x-u+128)%256-128)
                dy=abs((y-v+128)%256-128)
                if not ate and max(dx,dy)<=8:
                    food[j][2]=0
                    e=min(255,e+64)
                    ate=True
                else:
                    sense=max(sense,(40 if dna&1 else 32)-dx-dy)
            if mode=='straight':
                sense=0
            if sense<last or (sense==last and (noise>>4)&(15 if dna&2 else 7)==0):
                heading ^= (1,2,3,1)[noise&3]
            cells[i]=[x,y,e,int(e>0),g,sense,heading,dna,change,parent]
            if e>=(184 if dna&4 else 200):
                for j,other in enumerate(cells):
                    if not other[3]:
                        change=((s>>12)&15) if mode=='genes' else 0
                        change=change if change<=3 else 0
                        child=dna ^ (0,1,2,4)[change]
                        if mode=='genes' and __name__=='__main__': print("birth",births+1,i,j,dna,child,change)
                        cells[j]=[(x+1)%256,y,e//2,1,g+1,0,(heading+1)%4,child,change,ids[i]]
                        ids[j]=16+births
                        cells[i][2]=e-e//2
                        births+=1
                        peak=max(peak,g+1)
                        break


def summary(mode):
    old=None
    for step,(b,f,n,g) in enumerate(world(mode)):
        alive=sum(x[3] for x in b)
        left=sum(x[2] for x in f)
        if old!=alive or step in (0,2,3,4,5,50,100,128,192,256,300):
            print(mode,step,alive,left,n,g)
        old=alive
        if not alive:break


if __name__=='__main__':
    for m in ['sense','genes']:
        summary(m)


def verify(path):
    with open(path) as src:
        ref=world()
        for k in range(544):
            cells,food,n,g=next(ref)
            assert list(map(int,src.readline().split()))==[k,n,g],k
            for i in range(64):
                data=tuple(map(int,src.readline().split()))
                assert data==cells[i]+food[i],(k,i,data,cells[i]+food[i])
        assert not src.read().strip()
    print("544 states verified")
