"""Concept renders: the radio's own letters and shapes (neutral captures n/*.png), every surface painted anew, light from above.  RGB565 with an ordered dither, native size."""
import numpy as np, sys
from PIL import Image, ImageDraw, ImageFont
D='n/'
load=lambda n: np.asarray(Image.open(D+n+'.png').convert('RGB')).astype(float)
A=lambda *c: np.array(c,float)
def ramp(h,stops):                                  # stops: (place 0-1, colour)
    y=np.linspace(0,1,h); s=np.array([p for p,_ in stops]); c=np.array([q for _,q in stops],float); return np.stack([np.interp(y,s,c[:,k]) for k in range(3)],1)
class S:
    def __init__(s,src,t): s.a=load(src); s.t=t; s.o=np.repeat(ramp(480,t['bg'])[:,None],800,1)
    def cover(s,x0,y0,x1,y1,top=255.):                 # how much ink is on a pixel: against the surface's own darkest of the row
        g=s.a[y0:y1,x0:x1].max(-1); b=np.percentile(g,8,axis=1)[:,None]; return np.clip((g-b-6)/(top-b-6),0,1)
    def ink(s,x0,y0,x1,y1,col,top=255.,m=None):
        m=s.cover(x0,y0,x1,y1,top) if m is None else m; c=np.asarray(col,float); c=c[:,None] if c.ndim==2 else c
        r=s.o[y0:y1,x0:x1]; s.o[y0:y1,x0:x1]=r+(c-r)*m[...,None]
    def box(s,x0,y0,x1,y1,grad,rad=5,hi=None,lo=None,shadow=0):
        h,w=y1-y0,x1-x0; k=8; im=Image.new('L',(w*k,h*k),0); ImageDraw.Draw(im).rounded_rectangle((0,0,w*k-1,h*k-1),rad*k,fill=255); m=np.asarray(im.resize((w,h),Image.BOX)).astype(float)/255
        for d in range(shadow,0,-1):
            ye=min(480,y1+d); r=s.o[y0+d:ye,x0:x1]; mm=m[:ye-y0-d,:,None]*s.t['shade']*(1-(d-1)/(shadow+1)); s.o[y0+d:ye,x0:x1]=r*(1-mm)
        f=np.repeat(ramp(h,grad)[:,None],w,1)
        if hi is not None: f[0]=hi; f[1]=(f[1]+A(*hi))/2
        if lo is not None: f[-1]=lo
        r=s.o[y0:y1,x0:x1]; s.o[y0:y1,x0:x1]=r+(f-r)*m[...,None]
    def key(s,*b,rad=5,sh=2,lit=False): t=s.t; s.box(*b,t['lit'] if lit else t['key'],rad,t['hi'],t['lo'],sh)
    def save(s,n):
        b=np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]])/16.; d=np.tile(b,(120,200))[...,None]; q=A(31,63,31); v=np.clip(np.floor(s.o/255*q+d),0,q)*255/q
        im=Image.fromarray(np.round(v).astype(np.uint8)); im.save(n); return im
def status(s):
    t=s.t; s.box(0,0,800,30,t['bar'],0); s.o[29]=t['barline']; s.ink(66,2,800,28,t['label'])
    g=s.a[0:29,0:66].max(-1); s.ink(0,0,66,29,t['label'],m=np.clip((g-34)/221,0,1))
def soft(s):
    t=s.t
    for k in range(6):
        x=round(k*133.3)+2; s.key(x,422,min(798,x+130),476,rad=5)
        if k: s.ink(x+3,427,x+126,450,t['label']); s.ink(x+3,450,x+126,473,t['value'])
        else:
            for j in range(4): X=21+24*j; s.box(X,443,X+20,455,[(0,t.get('page',t['value']) if not j else t['off']),(1,t.get('page',t['value']) if not j else t['off'])],2)
def head(s):
    t=s.t
    for x0,x1 in ((4,55),(56,108),(624,719),(720,797)): s.key(x0,32,x1,55,rad=4,sh=1); s.ink(x0+2,33,x1-2,54,t['label'])
    s.ink(114,34,320,55,t['dim'],150.)
def home(s):
    t=s.t; status(s); head(s)
    # meter: figures, bar
    s.ink(2,60,23,140,t['label']); s.ink(232,78,310,104,t['label']); s.ink(232,104,310,121,t['dim'],150.); s.ink(2,122,34,137,t['dim'],150.)
    g=s.a[100,:,:].max(-1); on=[x for x in range(24,232) if g[x]>200]; 
    for k in range(16):
        x=24+13*k; l=g[x+4]>200; s.box(x,84,x+10,115,t['segon'] if l else t['segoff'],2,shadow=0)
    if on: s.o[82:117,on[-1]:on[-1]+1]=t['label']
    k=t.get('track',t['off']); s.box(43,129,304,132,[(0,k),(1,k)],1); v=t.get('vol',t['value']); s.box(43,128,63,133,[(0,v),(1,v)],2)
    # digits: a soft light edge under them, as cut in
    m=s.cover(330,60,800,146); 
    if t.get('edge') is not None: s.ink(330,61,800,147,t['edge'],m=m*.8)
    s.ink(330,60,800,146,ramp(86,[(0,t['dig'][0]),(.1,t['dig'][0]),(.95,t['dig'][1]),(1,t['dig'][1])]),m=m)
    for k in range(4): x=2+109*k; s.key(x,147,x+106,213); s.ink(x+3,152,x+103,180,t['label'],225.); s.ink(x+3,180,x+103,210,t['value'])
    # filter: body under the curve, the curve
    g=s.a[158:214,446:796].max(-1); line=g>150; body=ramp(56,[(0,t['fil'][0]),(1,t['fil'][1])])
    for x in range(350):
        ys=np.where(line[:,x])[0]
        if len(ys) and ys[0]<48: s.o[158+ys[0]:158+52,446+x]=s.o[158+ys[0]:210,446+x]*.35+body[ys[0]:52]*.65
    s.ink(446,158,796,214,t['label'],m=np.clip((g-110)/145,0,1))
    s.ink(505,216,585,236,t['dim'],150.); s.ink(588,216,656,236,t['label']); s.ink(660,216,714,236,t['dim'],150.); s.ink(716,216,798,236,t['label'])
    scope(s); soft(s)
def scope(s):
    t=s.t; s.box(2,237,798,417,t['pane'],5); s.o[237:239,6:794]=t['paneedge'][0]; s.o[416,6:794]=t['paneedge'][1]
    for y in (252,267,283,299): s.o[y,4:796]=s.o[y,4:796]*(1-t['ga'])+A(*t['grid'])*t['ga']
    for x in (83,162,241,320,478,557,636,715): s.o[240:316,x]=s.o[240:316,x]*(1-t['ga'])+A(*t['grid'])*t['ga']
    g=s.a[238:317].max(-1); f=ramp(79,t['trace'])
    for x in range(4,796):
        if 393<=x<=406: ys=np.where((g[14:,x]>235))[0]+14
        else: ys=np.where(g[:,x]>235)[0]
        if len(ys): s.o[238+ys[0]:317,x]=f[ys[0]:]
    w=np.clip(s.a[317:403,4:796].max(-1)/170,0,1)**.8; P=np.array([p for p,_ in t['fall']]); C=np.array([c for _,c in t['fall']],float); al=np.interp(w,P,C[:,3]); rgb=np.stack([np.interp(w,P,C[:,k]) for k in range(3)],-1)
    r=s.o[317:403,4:796]; s.o[317:403,4:796]=r+(rgb-r)*al[...,None]
    r=s.a[238:317,392:408]; red=np.clip((r[...,0]-r[...,1])/255,0,1); s.ink(392,238,408,317,(232,32,40),m=red)
    s.o[250:317,399]=s.o[250:317,399]*.4+A(232,32,40)*.6
    g=s.a[406:414,4:796].max(-1)/255; s.ink(4,406,796,414,t['rib'],m=np.clip(g*1.1,0,1))
def func(s):
    t=s.t; status(s); T=[(1,158),(161,318),(321,478),(481,638),(641,799)]
    for k,(x0,x1) in enumerate(T):
        s.key(x0+1,33,x1,93,lit=not k); s.ink(x0+4,40,x1-4,84,t['litink'] if not k else t['label'],190. if not k else 150.)
        if not k: s.box(x0+12,87,x1-10,90,[(0,t['value']),(1,t['value'])],1)
    for c in range(4): s.ink(4+200*c,97,200+200*c,114,t['dim'],150.)
    s.ink(604,315,800,332,t['dim'],150.)
    rows=[(2+200*c,123+66*r) for c in range(3) for r in range(5)]+[(602,123),(602,189),(602,255),(602,341),(602,407)]
    for x,y in rows:
        s.key(x,y,x+195,y+60,lit=(x,y)==(2,123)); g=s.a[y+30:y+58,x+6:x+190].max(); off=g<170
        L=(x,y)==(2,123); s.ink(x+6,y+5,x+190,y+30,t['litink'] if L else t['label'],225.); s.ink(x+6,y+31,x+190,y+57,t['litink'] if L else t['dim'] if off else t['value'],100. if off else 255.)
    s.box(2,124,6,182,[(0,t['value']),(1,t['value'])],1)
def mode(s):
    home(s); t=s.t; s.o[:]=s.o                                          # the window over it
    s.box(98,106,704,419,t.get('win',t['bar']),8,t['hi'],t['lo'],4); s.ink(106,114,694,140,t['label'],m=np.clip((s.a[114:140,106:694].max(-1)-60)/195,0,1))
    for r in range(4):
        for c in range(5):
            x,y=105+120*c,149+70*r
            if s.a[y+20:y+30,x:x+110].max()<60: continue
            lit=(r,c)==(0,1); s.key(x,y,x+110,y+50,lit=lit,sh=3); m=np.clip((s.a[y+10:y+41,x+4:x+106].max(-1)-130)/125,0,1); s.ink(x+4,y+10,x+106,y+41,t['litink'] if lit else t['label'],m=m)
SNOW=[(0,(252,254,255)),(.46,(226,237,245)),(.5,(204,221,234)),(1,(232,243,250))]
G=dict(                                                      # GLACIER: daylight on ice; the page a cool blue grey, never white
 bg=[(0,(190,207,220)),(1,(146,171,192))],bar=[(0,(214,226,235)),(1,(178,198,213))],barline=(122,150,174),key=SNOW,lit=[(0,(196,232,252)),(.46,(122,196,238)),(.5,(84,170,222)),(1,(140,212,246))],hi=(255,255,255),lo=(150,176,198),shade=.38,
 label=(20,42,64),value=(0,96,172),dim=(70,98,124),off=(162,186,204),litink=(8,34,62),dig=((8,28,56),(18,96,164)),edge=(232,242,248),segon=[(0,(10,60,112)),(1,(24,120,190))],segoff=[(0,(142,167,187)),(1,(158,181,199))],
 fil=((236,246,252),(166,190,208)),pane=[(0,(206,220,230)),(1,(222,233,241))],paneedge=((128,154,176),(238,246,250)),grid=(130,156,178),ga=.45,trace=[(0,(4,40,84)),(1,(20,112,184))],
 fall=[(0,(222,233,241,0)),(.25,(150,196,226,.7)),(.6,(24,120,196,1)),(1,(4,36,86,1))],rib=(24,60,96))
F=dict(                                                      # FROZEN LAKE: snow keys on deep blue grey, the scope a hole in the ice
 bg=[(0,(104,130,152)),(1,(58,82,106))],bar=[(0,(82,108,132)),(1,(58,82,106))],barline=(34,54,76),key=SNOW,lit=G['lit'],hi=(255,255,255),lo=(140,166,190),shade=.45,
 label=(20,42,64),value=(0,96,172),dim=(196,214,226),off=(150,176,196),litink=(8,34,62),dig=((255,255,255),(178,226,250)),edge=(26,44,64),segon=[(0,(255,255,255)),(1,(170,222,248))],segoff=[(0,(66,90,113)),(1,(78,103,127))],vol=(170,226,252),
 fil=((176,214,236),(88,116,140)),pane=[(0,(12,24,38)),(1,(18,34,52))],paneedge=((24,42,60),(134,160,182)),grid=(110,146,172),ga=.35,trace=[(0,(255,255,255)),(1,(120,200,240))],
 fall=[(0,(8,18,32,0)),(.3,(24,84,140,.9)),(.65,(110,204,246,1)),(1,(255,255,255,1))],rib=(214,234,246))
B=dict(F,                                                    # BLACK ICE: snow and ice as the letters, on keys of blue ice
 bg=[(0,(50,68,86)),(1,(28,42,58))],bar=[(0,(46,64,82)),(1,(30,44,60))],barline=(92,124,148),key=[(0,(124,160,186)),(.46,(82,118,146)),(.5,(58,92,120)),(1,(82,122,152))],hi=(206,232,246),lo=(22,40,58),
 lit=[(0,(236,250,255)),(.46,(178,226,248)),(.5,(136,204,238)),(1,(188,236,252))],label=(246,251,255),value=(164,236,255),dim=(158,182,200),off=(44,70,94),litink=(8,34,62),edge=(12,22,34),segoff=[(0,(62,84,104)),(1,(72,96,118))],vol=(164,236,255),fil=((128,182,212),(48,70,92)))
B2=B
T=[('GLACIER',G),('FROZEN LAKE',F),('BLACK ICE',B)]
def run():
    ft=ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc',20); W={}
    for n,t in T:
        for w,fn in (('home',home),('func',func),('mode',mode)):
            u=dict(t); s=S(w,u)
            if n=='FROZEN LAKE': FL(s)
            fn(s); W[n,w]=s.save(f"ice_{n.replace(' ','_')}_{w}.png")
    return W,ft
def FL(s):                                                   # letters that stand on the lake itself, not on a key: snow
    ink=s.ink; s.t=dict(s.t); lab,snow=s.t['label'],(250,253,255)
    onkey=lambda x0,y0,x1,y1: s.o[(y0+y1)//2,x0:x1].mean()>150
    s.ink=lambda x0,y0,x1,y1,c,top=255.,m=None: ink(x0,y0,x1,y1,(snow if (c is lab or c==lab) and not onkey(x0,y0,x1,y1) else ((92,116,138) if c==s.t['dim'] and onkey(x0,y0,x1,y1) else c)) if isinstance(c,tuple) else c,top,m)
if __name__=='__main__':
    W,ft=run(); o=Image.new('RGB',(2460,1552),(112,112,116)); d=ImageDraw.Draw(o)
    for i,(n,_) in enumerate(T):
        for j,w in enumerate(('home','func','mode')): x,y=15+815*i,34+512*j; o.paste(W[n,w],(x,y)); d.text((x,y-26),n+{'home':'','func':', FUNC','mode':', MODE'}[w],fill=(255,255,255),font=ft)
    o.save('ice_all.png')
    o=Image.new('RGB',(830,1552),(112,112,116)); d=ImageDraw.Draw(o)
    for i,(n,_) in enumerate(T): o.paste(W[n,'home'],(15,34+512*i)); d.text((15,8+512*i),n,fill=(255,255,255),font=ft)
    o.save('ice_home.png')
