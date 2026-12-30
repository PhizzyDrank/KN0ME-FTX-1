"""Light mode's own colours: page, digits, values, signals chosen for light; the painter is ice.py's."""
import numpy as np, os, sys, concurrent.futures as cf
from ice import *; import ice as I
light_scope=I.scope
from bone import K, base
from set18 import lch, rgb, con, WHITES
I.scope=light_scope                                 # set18 puts its own there
#  name        page top       page bottom     digits, top to bottom                               values         signals (weak to strong)
DAY=[('GLACIER',(196,212,224),(150,175,196),[(8,28,56),(18,96,164)],(0,94,168),[(140,190,224),(24,118,194),(4,36,86)]),
 ('COBALT',(208,212,220),(168,174,188),[(22,18,104),(38,72,222)],(186,66,8),[(160,176,232),(52,84,224),(20,16,100)]),
 ('IRIS',(208,208,228),(168,170,204),[(34,20,108),(96,66,216)],(82,50,192),[(186,176,234),(110,78,220),(36,18,112)]),
 ('PLUM',(216,206,222),(182,166,194),[(50,10,70),(138,40,170)],(120,26,146),[(212,168,224),(150,52,182),(54,8,76)]),
 ('BERRY',(226,208,214),(200,170,182),[(80,4,40),(182,16,100)],(154,10,84),[(232,166,194),(196,32,112),(80,0,44)]),
 ('SUNRISE',(228,212,204),(200,174,172),[(92,16,116),(186,20,92),(206,84,0)],(112,28,134),[(244,186,150),(214,68,60),(92,12,104)]),
 ('RUST',(224,212,194),(196,176,152),[(68,20,6),(184,70,12)],(162,62,8),[(236,186,146),(200,88,24),(74,22,4)]),
 ('HONEY',(230,216,180),(208,186,138),[(84,42,0),(170,96,0)],(138,76,0),[(234,196,110),(190,118,0),(82,40,0)]),
 ('SEPIA',(224,214,192),(196,180,150),[(50,32,14),(120,80,34)],(112,68,18),[(206,184,146),(136,96,46),(50,30,10)]),
 ('OLIVE',(214,214,190),(180,180,146),[(44,48,6),(100,108,10)],(84,90,0),[(204,208,132),(126,134,20),(42,46,0)]),
 ('MEADOW',(208,218,200),(170,188,158),[(10,72,34),(70,122,0)],(150,18,92),[(182,216,144),(78,146,20),(6,64,30)]),
 ('PINE',(202,214,202),(162,182,164),[(4,40,26),(16,112,66)],(6,100,56),[(160,208,180),(24,132,82),(0,42,26)]),
 ('LAGOON',(194,216,214),(150,184,184),[(0,48,56),(0,118,128)],(0,100,110),[(140,208,208),(0,142,150),(0,46,56)]),
 ('PEACOCK',(200,214,220),(158,180,190),[(6,40,128),(0,104,126),(20,112,46)],(0,88,134),[(150,210,190),(0,136,136),(6,40,120)]),
 ('COPPER',(200,208,212),(158,170,178),[(86,32,10),(176,80,28)],(0,96,108),[(232,188,160),(196,98,44),(78,28,8)]),
 ('DUSK',(210,202,218),(174,162,192),[(22,30,98),(112,28,140),(180,34,96)],(28,62,156),[(206,176,222),(150,50,160),(24,24,96)]),
 ('GRAPHITE',(194,198,202),(150,156,162),[(22,26,32),(66,76,88)],(0,92,164),[(168,176,184),(92,102,114),(20,24,30)]),
 ('INK',(216,214,208),(182,179,172),[(12,12,14),(48,48,52)],(24,24,28),[(180,178,172),(98,96,94),(10,10,12)])]
def deep(c,faces,want):                              # darker until it reads on every one of its surfaces
    L,C,h=lch(np.maximum(c,1)); c=tuple(map(float,c))
    while min(con(c,f) for f in faces)<want and L>.1: L-=.01; c=rgb(L,C,h)
    return c
mix=lambda a,b,k: tuple(np.array(a,float)*(1-k)+np.array(b,float)*k)
def day(e):
    n,p0,p1,dig,val,fall=e; pg=mix(p0,p1,.2); top,mid,brk,end,hi,lo,_=[mix(c,p0,.10) for c in WHITES['PORCELAIN']]
    dig=[deep(c,[mix(p0,p1,.12+.18*i/(len(dig)-1))],4.0) for i,c in enumerate(dig)]; val=deep(val,[brk],5.0); L,C,h=lch(dig[0]); vl,vc,vh=lch(val)
    lab=deep(rgb(.30,min(C,.06),h),[brk,p1],6.0); dim=deep(rgb(.46,min(C,.05),h),[mix(p0,p1,.45)],3.6); pane=mix(p0,(244,245,246),.45); st=lambda c: list(zip(np.linspace(0,1,len(c)),c))
    lit=min(vc,.17); fl=[(0,(*pane,0)),(.25,(*fall[0],.75)),(.6,(*fall[1],1)),(1,(*fall[2],1))]
    return dict(base,bg=[(0,p0),(1,p1)],bar=[(0,mix(p0,(250,250,250),.45)),(1,mix(p0,p1,.35))],barline=mix(p1,(0,0,0),.22),key=[(0,top),(.46,mid),(.5,brk),(1,end)],hi=(252,252,252),lo=mix(p1,(0,0,0),.12),shade=.34,
      lit=[(0,rgb(.78,lit*.6,vh)),(.46,rgb(.58,lit,vh)),(.5,rgb(.45,lit,vh)),(1,rgb(.58,lit,vh))],litink=(252,252,252),litedge=(rgb(.2,.05,vh),.8,[(0,1),(1,1)]),
      label=lab,value=val,dim=dim,off=mix(p1,(0,0,0),.10),koff=mix(p1,(0,0,0),.32),tlab=(lab,lab),tval=(val,rgb(vl+.05,vc,vh)),tedge=None,under=(252,252,252),page=val,vol=val,
      dig=(dig[0],dig[-1]),edge=mix(p0,(255,255,255),.6),segon=st(dig),segoff=[(0,mix(p1,(0,0,0),.03)),(1,mix(p1,p0,.25))],fil=(mix(p0,(255,255,255),.65),mix(p1,dig[-1],.12)),
      pane=[(0,mix(pane,p0,.35)),(1,pane)],paneedge=(mix(p1,(0,0,0),.14),mix(p0,(255,255,255),.7)),grid=mix(p1,(0,0,0),.12),ga=.5,trace=st(dig),fall=fl,rib=lab,_dig=st(dig)), (n,min(con(d,pg) for d in dig),con(val,brk),con(lab,p1),con(dim,mix(p0,p1,.45)))
class D(K):
    def ink(s,x0,y0,x1,y1,col,top=255.,m=None):
        if (x0,y0,x1,y1)==(330,60,800,146): col=ramp(86,[(.08+.86*p,c) for p,c in s.t['_dig']])
        super().ink(x0,y0,x1,y1,col,top,m)
def one(a): i,k=a; t,c=day(DAY[i]); s=D(k,t); getattr(I,k)(s); s.save(f's/day_{DAY[i][0]}_{k}.png'); return c
if __name__=='__main__':
    os.makedirs('s',exist_ok=True)
    with cf.ProcessPoolExecutor(8) as ex: R=list(ex.map(one,[(i,k) for k in ('home','func','mode') for i in range(len(DAY))]))
    for r in R[:len(DAY)]: print(r[0],*(f'{x:.1f}' for x in r[1:]))
    ft=ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc',20)
    for k in ('home','func','mode'):
        o=Image.new('RGB',(2460,14+512*6),(96,96,100)); d=ImageDraw.Draw(o)
        for i,e in enumerate(DAY): x,y=15+815*(i%3),32+512*(i//3); o.paste(Image.open(f's/day_{e[0]}_{k}.png'),(x,y)); d.text((x,y-25),e[0],fill=(255,255,255),font=ft)
        o.save(f'day_{k}.png')
