"""The radio's eighteen themes on off-white keys: digits, value colour, trace, waterfall and grid from its own screen (r/NAME.png), the rest from their hues."""
import sys; import concurrent.futures as cf
ORDER=['YAESU','RED','ICE','AMBER','NEON','PLASMA','FOREST','OCEAN','SUNSET','EMBER','CANDY','AURORA','CHROME','NIGHT','TOXIC','MIDNIGHT','ARCTIC','DARK']
import numpy as np
from ice import *
from bone import K, base
def lin(c): c=np.asarray(c,float)/255; return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
def unlin(c): c=np.clip(c,0,1); return 255*np.where(c<=.0031308,12.92*c,1.055*c**(1/2.4)-.055)
M1=np.array([[.4122214708,.5363325363,.0514459929],[.2119034982,.6806995451,.1073969566],[.0883024619,.2817188376,.6299787005]])
M2=np.array([[.2104542553,.793617785,-.0040720468],[1.9779984951,-2.428592205,.4505937099],[.0259040371,.7827717662,-.808675766]])
def lch(c): L,a,b=M2@np.cbrt(M1@lin(c)); return L,np.hypot(a,b),np.arctan2(b,a)
def rgb(L,C,h):                                      # the hue and lightness kept, the colour as strong as the screen can show
    for k in np.linspace(1,0,41):
        v=np.linalg.inv(M1)@(np.linalg.inv(M2)@np.array([L,C*k*np.cos(h),C*k*np.sin(h)]))**3
        if v.min()>-.002 and v.max()<1.002: break
    return tuple(float(x) for x in unlin(v))
Y=lambda c: float(lin(c)@np.array([.2126,.7152,.0722])); con=lambda a,b: (max(Y(a),Y(b))+.05)/(min(Y(a),Y(b))+.05)
def upto(C,h,face,want,L=.75):                       # the lightest shade of a hue that still reads on the key
    while L>.15 and con(rgb(L,C,h),face)<want: L-=.01
    return rgb(L,C,h)
WHITES={'MILK':((242,240,234),(229,227,220),(214,211,203),(229,226,219),(250,249,245),(156,152,142),(236,234,228)),
 'PORCELAIN':((238,239,240),(225,227,229),(209,212,215),(225,228,230),(249,250,250),(146,151,156),(232,235,237)),
 'FROST':((230,237,242),(214,224,232),(196,209,220),(214,226,235),(246,250,252),(134,150,164),(226,234,240))}
def theme(n,w):
    c=np.asarray(Image.open(f'r/{n}.png').convert('RGB')).astype(float); top,mid,brk,end,hi,lo,tone=WHITES[w]
    r=c[66:142,380:798]; dig=np.array([row[row.max(1).argmax()] for row in r]); T_=c[130,50]                          # digits by row; the VOL bar: T-COLOR
    dm=dig[8:70].mean(0); _,dc,dh=lch(dm); tl,tc,th=lch(T_); grey=tc<.03; dgrey=dc<.03
    bh=dh if not dgrey else (th if not grey else 4.3); bc=.034 if not dgrey else .012 if n=='CHROME' else .004
    if n=='CANDY': bh=lch(dig[8])[2]
    bgm=rgb(.32,bc,bh)                                # a gradient that fades to black stops while it still reads on the colour behind it
    def lift(q):
        L,C,h=lch(np.maximum(q,1)); C=max(C,.6*dc) if L<.3 else C; h=dh if L<.3 else h
        while con(rgb(L,C,h),bgm)<2.6 and L<.9: L+=.01
        return rgb(L,C,h) if con(q,bgm)<2.6 else tuple(q)
    dig=np.array([lift(q) for q in dig])
    warm=not grey and .75<th<1.5; kh=th-.27 if warm else th      # amber goes brown when it is darkened: burnt orange instead
    v0,v1=upto(max(tc,.13) if not grey else tc,kh,brk,4.3 if warm else 5.2),upto(max(tc,.15) if not grey else tc,kh,brk,3.4 if warm else 4.0)
    if grey: v0,v1=(66,70,76),(96,101,108)
    th0,th=th,kh
    l0,l1=rgb(.31,.07 if not grey else .008,th if not grey else bh),rgb(.38,.085 if not grey else .008,th if not grey else bh)
    lh,lc=(th,min(max(tc,.13),.19)) if not grey else (bh,.05 if not dgrey else .006)
    t=dict(base,key=[(0,top),(.46,mid),(.5,brk),(1,end)],hi=hi,lo=lo,label=tone,rib=tone,barline=tuple(v*.8 for v in tone),off=tuple(v*.76 for v in brk),koff=tuple(v*.56 for v in brk),
      bg=[(0,rgb(.365,bc,bh)),(1,rgb(.235,bc*.9,bh))],bar=[(0,rgb(.335,bc,bh)),(1,rgb(.25,bc,bh))],dim=rgb(.74,bc*.8,bh),
      tlab=(l0,l1),tval=(v0,v1),tedge=None,under=hi,litink=(252,252,252),litedge=(rgb(.2,.05*(not grey),lh),.85,[(0,1),(1,1)]),page=v1,
      lit=[(0,rgb(.80,lc*.6,lh)),(.46,rgb(.60,lc,lh)),(.5,rgb(.47,lc,lh)),(1,rgb(.60,lc,lh))],value=tuple(T_),vol=tuple(T_),
      segon=[(0,tone),(1,tuple((np.array(tone)+3*np.array(rgb(.86,.08 if not dgrey else 0,bh)))/4))],segoff=[(0,rgb(.40,bc,bh)),(1,rgb(.44,bc,bh))],
      fil=(rgb(.70,.09 if not dgrey else .01,bh),rgb(.38,bc,bh)),pane=[(0,rgb(.155,bc*.6,bh)),(1,rgb(.175,bc*.6,bh))],paneedge=(rgb(.2,bc*.5,bh),tuple(v*.55 for v in tone)),edge=rgb(.17,bc*.5,bh))
    t['_cap']=c; t['_dig']=dig; return t
class R(K):
    def ink(s,x0,y0,x1,y1,col,top=255.,m=None):
        if (x0,y0,x1,y1)==(330,60,800,146): col=np.pad(s.t['_dig'],((6,4),(0,0)),mode='edge')
        super().ink(x0,y0,x1,y1,col,top,m)
def scope(s):                                        # the radio's own pixels, laid as light over the dark pane
    t=s.t; s.box(2,237,798,417,t['pane'],5); s.o[237:239,6:794]=t['paneedge'][0]; s.o[416,6:794]=t['paneedge'][1]
    c=t['_cap'][237:404,4:796]; b=s.o[237:404,4:796]; s.o[237:404,4:796]=c+b*(1-c/255)
    g=s.a[406:414,4:796].max(-1)/255; s.ink(4,406,796,414,t['rib'],m=np.clip(g*1.1,0,1))
import ice as I; I.scope=scope
def one(a):
    n,w,k=a; s=R(k,theme(n,w)); getattr(I,k)(s); s.save(f's/{w}_{n}_{k}.png'); t=s.t
    return n,w,k,round(con(t['tval'][0],t['key'][2][1]),1),round(con(t['tval'][1],t['key'][2][1]),1)
if __name__=='__main__':
    import os; os.makedirs('s',exist_ok=True); jobs=[(n,w,'home') for w in WHITES for n in ORDER]+[(n,'PORCELAIN',k) for n in ORDER for k in ('func','mode')]
    with cf.ProcessPoolExecutor(8) as ex: res=list(ex.map(one,jobs))
    print(min(r[3] for r in res),min(r[4] for r in res)); ft=ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc',20)
    for w,k in [(w,'home') for w in WHITES]+[('PORCELAIN','func')]:
        o=Image.new('RGB',(2460,14+512*6),(112,112,116)); d=ImageDraw.Draw(o)
        for i,n in enumerate(ORDER): x,y=15+815*(i%3),32+512*(i//3); o.paste(Image.open(f's/{w}_{n}_{k}.png'),(x,y)); d.text((x,y-25),f'{n}  ({w})',fill=(255,255,255),font=ft)
        o.save(f'set_{w}_{k}.png')
