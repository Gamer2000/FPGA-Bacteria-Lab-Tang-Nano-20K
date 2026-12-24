"""Reproduce historical v1.6.3 diffusion comparisons (no predator-on-predator attacks)."""
from model import model
from link import Config

SEEDS=((305419896,2271560481),(305419896,2271560482),(305419896,2271560483),
       (12345,54321),(12346,54322))

def run():
    print('layout,behavior,mode,step,alive,births,max_generation',flush=True)
    for layout,behavior in SEEDS:
        cfg=Config(layout,behavior,31,1,0,0,16,64,128)
        for smooth in (False,True):
            for i,w in enumerate(model(cfg,smooth=smooth,predator_war=False)):
                n=sum(c[3] for c in w.cells)
                if i==1500 or not n:
                    print(layout,behavior,'smooth' if smooth else 'old',
                          i,n,w.births,w.peak,sep=',',flush=True)
                    break

if __name__=='__main__':
    run()
