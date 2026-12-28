"""The glyphs beside CALL's plate, before a C4FM caller's call, in FUNC's row and value box, on the start-up screen and the screen saver.
Writes src/glyphs.h: outlines, not pixels.  The display fills them at the size it needs with soft edges (chaotic_glyph in splash.c).  Drawn here in
a field 19 high; a glyph is its width, then outlines (even-odd): number of points, start x / 2, y, then dx, dy as signed bytes, in twelfths; 0 ends it.
A new one: a function here and its line in GLYPHS (at most 63), then make_main_custom.py, make_usb_menu.py and the payload.

    .venv/bin/python tools/dev/make_glyphs.py [--sheet FILE]"""
import math, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
H, S = 19, 16                                                    # rows ; drawn S times as large
q = lambda *v: tuple(a * S for a in v)
import numpy as np
from PIL import Image, ImageDraw                                  # noqa: E402

R = math.radians
def mask(p,f): W,H=p.im.size; Y,X=np.mgrid[0:H,0:W]/16.; p.im=Image.fromarray((f(X,Y,np.asarray(p.im)>127)*255).astype('u1')); p.d=ImageDraw.Draw(p.im); return p
def big_front():
    p=P(19).c((9.5,0),(11.6,.6),(12.8,2.6),(13.4,4),(16.6,5),(18.4,7.6),(18.9,11.4),(18.6,14.4),(16.8,15),(15.8,13.6),(15.8,10.4),(14.8,9.4),(14.4,12.6),(14.6,16),(15.2,18.9),(10.4,18.9),(10.2,15.6),(9.5,14.2),(8.8,15.6),(8.6,18.9),(3.8,18.9),(4.4,16),(4.6,12.6),(4.2,9.4),(3.2,10.4),(3.2,13.6),(2.2,15),(.4,14.4),(.1,11.4),(.6,7.6),(2.4,5),(5.6,4),(6.2,2.6),(7.4,.6))
    p.c((9.5,2.4),(11.4,2),(11.8,3.6),(10.9,5.4),(9.5,6),(8.1,5.4),(7.2,3.6),(7.6,2),v=0); return p.e(8,2.9,9.1,4).e(9.9,2.9,11,4).done()
def owl_barn():
    p=P(16).c((8,.2),(12,.6),(14.8,3.4),(15,7),(14.4,10),(14.8,13.4),(12,17.2),(8,19),(4,17.2),(1.2,13.4),(1.6,10),(1,7),(1.2,3.4),(4,.6)).c((8,3.4),(10.4,1.9),(13,3.4),(13.2,6.6),(11,9.6),(8,11.4),(5,9.6),(2.8,6.6),(3,3.4),(5.6,1.9),v=0)
    for s in (1,-1): p.e(8+s*2.5-1.2,4.6,8+s*2.5+1.2,7.2); curve(p,.7,(8+s*4.6,11.4),(8+s*4.4,14),(8+s*2,16.8),v=0)
    return p.p((8,6.6),(8.9,8.2),(8,9.8),(7.1,8.2)).done()
def rob_dome():
    p=P(18).e(2,1.2,16,15.2).r(0,8.2,18,19,0).r(2,7,16,17,k=1.6).r(.2,8.6,1.6,13.4,k=.6).r(16.4,8.6,17.8,13.4,k=.6).r(8.5,0,9.5,2).r(6,17.4,12,19,k=.4)
    p.r(3.8,6.2,14.2,10.6,0,k=2.1).e(5.2,7.1,7.8,9.7).e(10.2,7.1,12.8,9.7); [p.r(x,12.4,x+.9,15.2,0) for x in (5,7,9,11)]; return p.r(5,12.4,12.9,12.9,0).done()
def plague():
    p=P(25).c((3,7.6),(5,3.8),(10,2.8),(14,4),(15.6,7),(18,9),(22,12.4),(24.8,17.4),(20,15.4),(15.6,13.8),(12,14),(9,15.8),(5.4,14.6),(3.2,11.6)).c((0,4.9),(8,3.6),(18.6,4.7),(18.6,6),(9,5.6),(.2,6.4)).r(4,0,14,4.6,k=1.2).r(3.6,3.2,14.4,3.8,0).e(8.4,6.8,13,11.4,0).e(9.5,7.9,11.9,10.3)
    curve(p,.7,(15,11.2),(18.6,12.4),(21.6,14.8),v=0); return p.p((3,14.4),(9,17),(12,15.6),(12.6,18.9),(1,18.9)).done()
def atom():
    p=P(20)
    for a in (0,60,120):
        c,s=math.cos(R(a)),math.sin(R(a)); f=lambda X,Y,A,B:(((X-10)*c+(Y-9.5)*s)/A)**2+((-(X-10)*s+(Y-9.5)*c)/B)**2<1
        mask(p,lambda X,Y,m:m|(f(X,Y,9.6,3.9)&~f(X,Y,8.4,2.7)))
    return p.e(8,7.5,12,11.5).done()
def goose():
    p=P(25).c((.4,9.4),(5,10.4),(10,9.8),(13,9),(13.4,6),(12.8,3),(14.6,.5),(17.2,.6),(18.4,2.8),(17.4,5),(17.2,9),(16.4,13),(12.4,16),(7,15.8),(3,13)).p((17.6,1.4),(21.6,3.2),(17.6,4.4)).e(15.2,1.6,16.6,3,0); curve(p,.7,(6,12),(9.6,13.2),(13,11.4),v=0)
    p.l(2.6,(22,1.4),(22,5),v=0).l(1.8,(22,1.2),(22,5)).r(20,5.6,24,6.6).p((20.8,7.2),(23.2,7.2),(23.2,16),(20.8,12.6)).l(1.1,(8.6,15.4),(8,18.4)).l(1.1,(12,15.4),(12.6,18.4)).p((7.6,17.6),(11,18.9),(6.6,18.9)); return p.p((12.2,17.6),(15.8,18.9),(11.4,18.9)).done()
def trefoil():
    def f(X,Y,m): x,y=X-9.5,Y-9.5; r=np.hypot(x,y); t=(np.degrees(np.arctan2(-y,x))-30)%120; return (r<2)|((r>3)&(r<9.5)&((t>120-0-30)|(t<30)))
    return mask(P(19),f).done()
def drone():
    p=P(26).c((.8,8.6),(3.4,7.4),(4.8,5.4),(7.4,4.4),(10,5.6),(11,8.4),(15,10),(20,12.2),(25.6,15.6),(25,16.6),(19.4,15.6),(14.6,17),(9.4,16.4),(6.2,13.4),(5.2,9.8),(3.4,9.2)).e(5.6,5.6,9.4,9.4,0).e(6.4,6.4,8.6,8.6).e(7.1,7.1,7.9,7.9,0).l(.8,(8.6,5),(9.6,1.4)).e(8.8,.2,10.6,2)
    for r in (3,5): curve(p,.8,*[(9.7+r*math.cos(t),1.4+r*math.sin(t)*.8) for t in (-.45,0,.55)])
    curve(p,.7,(10.4,11.6),(14.6,13.4),(20,13.6),v=0); return p.l(.9,(11.4,16),(11.2,18.4)).l(.9,(14,16),(14.2,18.4)).l(.9,(9.6,18.5),(12,18.5)).l(.9,(12.8,18.5),(15.2,18.5)).done()
def axolotl():
    p=P(30)
    for s in (1,-1):
        for a,b,c in (((5.6,6),(9.6,3.8),(11.4,.9)),((7,9.4),(11,8.6),(14,6.6)),((6.4,12.6),(10.4,13.6),(13.4,13.2))): curve(p,(2.4,1.4),*[(15+s*x,y) for x,y in (a,b,c)]); p.e(15+s*c[0]-1,c[1]-.9,15+s*c[0]+1,c[1]+1.1)
    p.c((15,2.6),(20,3.4),(23,7.2),(23.2,11.4),(20.6,15),(15,16.4),(9.4,15),(6.8,11.4),(7,7.2),(10,3.4)).e(9.4,7.4,11.4,9.4,0).e(18.6,7.4,20.6,9.4,0); curve(p,.8,(12,11),(13.4,12.2),(15,12.4),(16.6,12.2),(18,11),v=0)
    return p.r(11,16.4,13.4,19,k=1).r(16.6,16.4,19,19,k=1).done()
def spider():
    p=P(23).e(7,8,16,18).e(8.3,3.6,14.7,9.6)
    for s in (1,-1):
        for a in (((2,6),(6,2.6),(7.4,.4)),((2.4,7),(7.6,5.4),(10.6,8.4)),((2.4,8.2),(8,9.4),(10,14.8)),((2,8.8),(6.2,12.4),(7,18.6))): curve(p,1,*[(11.5+s*x,y) for x,y in a])
    return p.p((11.5,12.6),(13.2,10.6),(9.8,10.6),v=0).p((11.5,12.4),(13.2,14.8),(9.8,14.8),v=0).done()

def sm(p,n=8):                                  # closed Catmull-Rom through p
    o=[];k=len(p)
    for i in range(k):
        a,b,c,d=(p[(i+j)%k] for j in (-1,0,1,2))
        for t in range(n):
            t/=n; o.append(tuple(.5*(2*b[z]+(c[z]-a[z])*t+(2*a[z]-5*b[z]+4*c[z]-d[z])*t*t+(3*b[z]-a[z]-3*c[z]+d[z])*t**3) for z in (0,1)))
    return o
class P:
    def __init__(s,w): s.im=Image.new('L',(w*S,H*S)); s.d=ImageDraw.Draw(s.im)
    def e(s,x0,y0,x1,y1,v=255): s.d.ellipse(q(x0,y0,x1,y1),fill=v); return s
    def r(s,x0,y0,x1,y1,v=255,k=0): s.d.rounded_rectangle(q(x0,y0,x1,y1),radius=k*S,fill=v); return s
    def p(s,*a,v=255): s.d.polygon([q(*t) for t in a],fill=v); return s
    def c(s,*a,v=255): s.d.polygon([q(*t) for t in sm(a)],fill=v); return s
    def l(s,w,*a,v=255):
        s.d.line([q(*t) for t in a],fill=v,width=int(w*S),joint='curve')
        for x,y in (a[0],a[-1]): s.e(x-w/2,y-w/2,x+w/2,y+w/2,v)
        return s
    def done(s): return s.im
def eye(im,cx,cy,w,h,a,v=0):
    e=Image.new('L',(int(w*S),int(h*S))); ImageDraw.Draw(e).ellipse((0,0,e.width-1,e.height-1),fill=255); e=e.rotate(a,expand=True,resample=Image.BICUBIC); im.paste(v,(int(cx*S-e.width/2),int(cy*S-e.height/2)),e)
def ufo():                                                        # Lazar's Sport Model, 52 ft by 16: a sharp rim, a raised deck with square ports, a flat cap
    p, X, Y = P(38), lambda u: 19 * (1 + u), lambda v: 3.5 + 12 * v
    half = [(.17, 0), (.24, .03), (.27, .115), (.33, .13), (.375, .17), (.4, .36), (.44, .375), (.6, .43), (.8, .51), (1, .62), (1, .68), (.86, .78), (.68, .87), (.5, .94), (.36, .985), (.3, 1)]
    p.p(*[(X(u), Y(v)) for u, v in half], *[(X(-u), Y(v)) for u, v in half[::-1]]).p(*[(X(u), Y(v)) for u, v in ((-.9, .667), (.9, .667), (.86, .709), (-.86, .709))], v=0)      # one row of the 38
    for x in (14, 17.75, 21.5): p.r(x, 5.5, x + 2.5, 7.5, 0)
    return p.done()
def alien():                                                      # a grey: an egg of a head, tilted oval eyes
    egg = [(0, .1), (4, .8), (7.1, 3.3), (8.2, 7), (7.4, 10.8), (5.2, 14.6), (2.6, 17.8), (0, 18.9)]
    p, c, k = P(17).c(*[(8.5 + x, y) for x, y in egg], *[(8.5 - x, y) for x, y in egg[-2:0:-1]]), math.cos(math.radians(34)), math.sin(math.radians(34))
    for s in (1, -1):
        o = [(3.3 * math.cos(t * math.pi / 48), 2.15 * math.sin(t * math.pi / 48)) for t in range(96)]
        p.p(*[(8.5 + s * (3.75 + x * c + y * k), 9.8 - x * k + y * c) for x, y in o], v=0)
    return p.done()
def gnome():                                    # hat with a bent tip, a big nose, the beard, boots
    p=P(19).c((3.2,8.2),(5.4,4.4),(8,1.6),(12,.2),(15.4,2.2),(12.6,3),(14,5.4),(15.8,8.2),(9.5,8.6)).r(1.4,7,17.6,9.2,k=1.1)
    p.c((2.6,10.4),(9.5,10.2),(16.4,10.4),(15.4,14),(12,16.6),(9.5,18.4),(7,16.6),(3.6,14)).e(6.2,8.6,12.8,14.6,0).e(7.2,9.6,11.8,13.6)
    return p.r(3,16.8,7,19,k=1).r(12,16.8,16,19,k=1).done()
def foot(): return P(15).c((3.6,9.4),(7,7.2),(11.4,7.6),(12.4,10.6),(10.4,14),(9.8,17.6),(7.4,19),(5,17.4),(4.6,13.6)).e(.6,5.6,3,8.2).e(2.6,3.2,5.2,6.2).e(5.6,1.8,8.2,5).e(8.6,1,11.2,4.4).e(11.4,.2,15,5).done()
def nessie(): return P(33).l(2.6,(6.6,16),(6,11),(7.6,6),(6.6,3.6)).c((1,4.4),(3,2),(7,1.4),(8.6,3.4),(7,5.6),(3,5.8)).c((10.5,16.4),(12,11),(15,9),(18,11),(19.5,16.4)).c((21.5,16.4),(22.6,13),(24.6,11.8),(26.6,13),(27.7,16.4)).c((28.8,16.4),(29.6,12),(32.6,8.6),(31.8,12),(31.6,16.4)).r(0,15.6,33,20,0).r(1,16.9,32,18.2).e(4.4,2.7,5.7,4,0).done()
def ghost():
    p=P(15).e(.6,0,14.4,14).r(.6,7,14.4,16.4)
    for x in (.6,5.2,9.8): p.e(x,14,x+4.6,18.9)
    return p.e(3.6,5,6.4,9.4,0).e(8.6,5,11.4,9.4,0).done()
def mothman(): return P(29).c((14.5,3.5),(18.4,5),(23,1.6),(28.6,2),(26.6,8),(25,13),(20.6,11.6),(17.6,14),(14.5,19),(11.4,14),(8.4,11.6),(4,13),(2.4,8),(.4,2),(6,1.6),(10.6,5)).e(11.2,1.4,17.8,8.4).e(12,3.6,14,5.8,0).e(15,3.6,17,5.8,0).done()
def jackalope(): return P(19).c((2,12),(4,9.4),(9,9.8),(13,9),(14,12),(12.4,18.6),(3,18.6),(1.4,16)).e(10.4,6.2,18,12.6).l(2,(12.6,7),(10.8,2.6)).l(1.1,(14.4,7),(14.6,1)).l(1.1,(14.5,4.4),(12.9,2)).l(1.1,(14.5,3.8),(16.8,1)).e(0,12,3.6,15.6).e(14.6,8.2,16,9.6,0).r(9.6,16.8,15,18.8,k=1).done()
def mushroom(): return P(19).c((.4,9.4),(3,3),(9.5,.2),(16,3),(18.6,9.4),(15,11.4),(9.5,11.8),(4,11.4)).c((7,10.6),(12,10.6),(12.4,15),(13.4,18.6),(5.6,18.6),(6.6,15)).l(1,(5.6,12),(13.4,12),v=0).e(3.6,5,7,8.4,0).e(9,2.4,12.2,5.6,0).e(12.2,6.6,15.2,9.4,0).done()
def octopus():
    p=P(21).e(4,0,17,12.4)
    for s in (-1,1):
        f=lambda x:10.5+s*x
        p.l(2,(f(5),9),(f(7),13),(f(9.2),12.6)).l(2,(f(3.4),10),(f(5),16),(f(8),17.4)).l(2,(f(1.4),10),(f(1.8),15.6),(f(3.4),18))
    return p.e(6.6,5.4,9.4,8.8,0).e(11.6,5.4,14.4,8.8,0).done()
def trex(): return P(23).r(11,0,21.6,7,k=1.6).r(15.6,4.6,22,5.6,0).c((11,3),(16,6),(15.4,11),(12.4,14.4),(7,14),(3.6,10.6),(.6,5),(4.6,8.4),(9,7.4)).l(2.4,(8.4,12.6),(8.2,17.6)).l(2.4,(12.6,12),(12.8,17.6)).r(8,17,11,19).r(12.4,17,15.4,19).l(1.2,(15,9),(18,9.4),(18,10.8)).e(13.4,1.6,15,3.2,0).done()
def cactus(): return P(17).r(6.2,0,10.8,19,k=2.3).l(2.8,(8,12.4),(2.4,12.4),(2.4,6.4)).l(2.8,(8,9.8),(14.6,9.8),(14.6,3.8)).done()
def cat(): return P(17).p((1.4,0),(7,4.6),(1,9)).p((15.6,0),(10,4.6),(16,9)).e(.6,3.4,16.4,18.2).e(3.6,8,6.6,12,0).e(10.4,8,13.4,12,0).p((7.2,12.8),(9.8,12.8),(8.5,14.4),v=0).done()
def duck(): return P(21).e(9,0,17.4,8.6).p((16.4,3.4),(21,4.6),(16.4,6.6)).c((.4,8.6),(4,10),(9,9.4),(12,7),(17,9),(18,13.4),(14.6,18),(6,18),(2,14.6)).e(12.8,2.6,14.4,4.2,0).l(1,(6,12.4),(9,14.4),(13,13),v=0).done()
def snail(): return P(25).e(4,1,18.6,15.4).c((.6,18.4),(4,14.4),(16,14.6),(19.4,12),(20,7.6),(24,7.6),(24,13),(20.6,18.4)).l(1.1,(21,8.4),(19.6,4)).l(1.1,(23,8.4),(23.8,4)).l(1.2,(11.6,8.2),(13.4,9.4),(11.4,11.2),(8.4,9.2),(9.4,5.4),(13.4,4.6),(16,8),(15,11.8),v=0).done()
def taco(): return P(25).c((2,9),(5,4.4),(8,5),(10,2.6),(13,3.6),(16,2.4),(18,5),(21,5),(23,9),(20,12),(5,12)).c((.4,17.4),(2,9.6),(7,5.8),(12.5,4.9),(18,5.8),(23,9.6),(24.6,17.4),(12.5,17.9),v=0).c((.4,17.8),(2.4,11),(7,7.4),(12.5,6.4),(18,7.4),(22.6,11),(24.6,17.8),(12.5,18.2)).e(7,11,8.8,12.8,0).e(12,9.4,13.8,11.2,0).e(16.6,11.6,18.4,13.4,0).done()
def chili(): return P(25).c((3,4.4),(8,3.6),(12,8),(17,12.6),(24.6,14),(18,17.6),(9,16.4),(3.4,11)).l(1.6,(4.8,4),(4,1.8),(1.4,.8)).l(1,(1.8,6.6),(6,6.6),(8.8,4),v=0).done()
def bolt(): return P(13).p((8.6,0),(.6,10.6),(5.4,10.6),(3.6,19),(12.4,7.4),(7.4,7.4)).done()
def yeti(): return P(21).c((10.5,0),(15.6,2.4),(16.6,6.6),(20.4,10),(19.6,16),(16.8,15),(15.4,19),(11.6,19),(10.5,16.6),(9.4,19),(5.6,19),(4.2,15),(1.4,16),(.6,10),(4.4,6.6),(5.4,2.4)).r(6.6,3.6,14.4,9,0,k=2.4).e(7.9,4.8,9.9,6.8).e(11.1,4.8,13.1,6.8).done()
def radio(): return P(25).r(0,3.6,25,17,k=1.6).e(3,16,7,19).e(18,16,22,19).r(2,5.8,11.6,10,0).e(13.4,5.6,22.6,14.8,0).e(15.2,7.4,20.8,13,255).r(2.2,12.2,4.6,14.6,0).r(5.8,12.2,8.2,14.6,0).r(9.4,12.2,11.8,14.6,0).done()
def ring(p,x,y,r,w): return p.e(x-r,y-r,x+r,y+r).e(x-r+w,y-r+w,x+r-w,y+r-w,0)
def curve(p,w,*a,v=255):                         # an open smooth line, round ends; w: a width, or from and to
    k=[a[0],*a,a[-1]]; o=[]
    for i in range(len(a)-1):
        A,B,C,D=k[i:i+4]
        for j in range(12): t=j/12; o.append(tuple(.5*(2*B[n]+(C[n]-A[n])*t+(2*A[n]-5*B[n]+4*C[n]-D[n])*t*t+(3*B[n]-A[n]-3*C[n]+D[n])*t**3) for n in (0,1)))
    o.append(a[-1]); w0,w1=w if isinstance(w,tuple) else (w,w)
    for i,(x,y) in enumerate(o):
        r=(w0+(w1-w0)*i/(len(o)-1))/2; p.e(x-r,y-r,x+r,y+r,v)
        if i: p.d.line([x*16,y*16,o[i-1][0]*16,o[i-1][1]*16],fill=v,width=int(r*32))
    return p
def horus():
    p=P(31).c((.8,5.4),(6,1.8),(13,.4),(21,1.4),(30.4,3.4),(30.2,5),(21,3.9),(13,2.9),(6.6,4.2),(1.6,6.9))
    p.c((.6,9.4),(5.6,6.4),(12,5.4),(18,6.3),(23.4,8.2),(30.4,8.8),(30.4,10.3),(23,10.4),(17.4,12.2),(11.4,12.9),(5.4,11.7)).c((4,9.4),(8,7.5),(12,7),(16.6,7.7),(20.4,9.3),(16.4,10.9),(11.6,11.4),(7.4,10.9),v=0).e(9.6,6.6,14.4,11.4)
    p.p((8.6,12),(11.8,12.4),(10.8,18.9),(9.4,18.9)); return curve(p,1.7,(14.6,12.2),(17,14.9),(20.6,17),(24.4,17.4),(27,15.7),(26.4,13.3),(24,13),(23.2,14.6)).done()
def deadair():   # the operator who called CQ too long: headphones and a boom mike
    p=P(24).c((12,2.4),(17.4,3.6),(19.4,8),(18.4,11.6),(16,13),(15.6,16.4),(8.4,16.4),(8,13),(5.6,11.6),(4.6,8),(6.6,3.6)).e(6.8,6.8,10.8,11,0).e(13.2,6.8,17.2,11,0).p((12,10.6),(13,12.8),(11,12.8),v=0)
    [p.r(x,13.9,x+.6,16.4,0) for x in (9.8,11.7,13.6)]; curve(p,1.3,(3.6,8),(5.6,2.4),(12,.7),(18.4,2.4),(20.4,8)); p.r(1.6,6.4,4.8,12.4,k=1.2).r(19.2,6.4,22.4,12.4,k=1.2); curve(p,.8,(3.4,12),(4.4,17),(9,18)); return p.e(8.4,16.9,12,19).done()
def camp():
    p=P(25).p((9,0),(12.6,5.4),(11,5.4),(14.6,10.4),(12.6,10.4),(17,16),(1,16),(5.4,10.4),(3.4,10.4),(7,5.4),(5.4,5.4)).r(7.9,15.5,10.1,19)
    p.p((18.8,9.6),(26,19),(11.6,19),v=0).p((18.8,11.4),(24.8,19),(12.8,19)).p((18.8,14.4),(20.8,19),(16.8,19),v=0); return p.done()
def saturn():
    p=P(30); W,H=p.im.size; Y,X=np.mgrid[0:H,0:W]/16.; X=X-15; Y=Y-9.5; a=math.radians(-20); u,v=X*math.cos(a)+Y*math.sin(a),-X*math.sin(a)+Y*math.cos(a)
    ring=lambda A,B:(u/A)**2+(v/B)**2<1
    r=ring(14.8,4.4)&~ring(11.6,2.5); ball=X*X+Y*Y<6.7**2; fat=ring(15.8,5.4)&~ring(10.6,1.6); f=v>0
    m=(ball&~(fat&f))|(r&(f|~(X*X+Y*Y<7.6**2))); p.im=Image.fromarray((m*255).astype('u1')); return p.done()
def moon():
    p=P(18).e(0,.2,18.6,18.8).e(5.6,-2.2,22.4,14.6,0); s=lambda x,y,r:p.p(*[(x+(r if k%2==0 else r*.36)*math.sin(k*math.pi/4),y-(r if k%2==0 else r*.36)*math.cos(k*math.pi/4)) for k in range(8)]); s(12.4,6.4,3.4); return p.done()
def raven():
    p=P(28).c((27.6,6.4),(24,4),(21.4,1.4),(17.6,1.2),(14.8,3.4),(11.4,6),(7,9.4),(.2,14.6),(.8,16),(6.4,14.4),(11,14.6),(16,13.8),(19.8,10.8),(21.2,7.6),(24,6.8)).e(19.6,3,21,4.4,0)
    curve(p,.7,(8.4,12),(12.6,11.8),(16.2,9.2),v=0); return p.l(.9,(13,14),(13.8,18.2)).l(.9,(15.8,13.6),(16.8,18.2)).l(.9,(11.8,18.5),(19.4,18.5)).done()
def wolf():
    p=P(20).p((2.6,0),(7.4,4),(12.6,4),(17.4,0),(18.4,6.6),(20,11.2),(17,11.6),(17.4,13.6),(14.4,13.8),(12.2,17.6),(10,19),(7.8,17.6),(5.6,13.8),(2.6,13.6),(3,11.6),(0,11.2),(1.6,6.6))
    for s in (1,-1): p.p((10+s*2,10.4),(10+s*5.8,7.7),(10+s*5,10.5),v=0).p((10+s*5.4,4.6),(10+s*6.7,2.6),(10+s*7.2,5.6),v=0)
    return p.p((8.2,14.6),(11.8,14.6),(10.8,16.3),(9.2,16.3),v=0).done()
def tube():
    p=P(14).r(.8,0,13.2,15,k=6).r(2.2,1.4,11.8,14,0,k=4.7).r(4.4,4,9.6,10.6).r(6.6,5.2,7.4,9.4,0).l(.7,(5.2,10.4),(5.2,14)).l(.7,(8.8,10.4),(8.8,14)).l(.7,(7,2.4),(7,4)).r(1.8,13.6,12.2,16.2,k=.6)
    for x in (3,6.4,9.8): p.r(x,16,x+1.2,19,k=.4)
    return p.done()
def sputnik():
    p=P(29)
    for a,b in (((18,4.6),(.6,5)),((17.6,7),(1,12)),((18.4,10),(5,18.4)),((21,11.6),(13.4,18.6))): p.l(1.1,a,b)
    p.e(16,.6,28.8,13.4); curve(p,1,(24.6,3.4),(26.2,5.4),(26.2,7.8),v=0); return p.done()
def d20():
    h=[(9,0),(17.4,4.8),(17.4,14.2),(9,19),(.6,14.2),(.6,4.8)]; t=[(9,4.4),(14,12.8),(4,12.8)]; p=P(18).p(*h)
    for a,b in ((t[0],t[1]),(t[1],t[2]),(t[2],t[0]),(h[0],t[0]),(h[1],t[0]),(h[1],t[1]),(h[2],t[1]),(h[3],t[1]),(h[3],t[2]),(h[4],t[2]),(h[5],t[2]),(h[5],t[0])): p.l(.7,a,b,v=0)
    return p.done()
# after four of Yaesu's APRS pictures
def abduct():   # so long, cow
    p=P(28).e(4,2.6,24,7.4).c((9.6,3.6),(11,.4),(14,0),(17,.4),(18.4,3.6)).r(9.6,3.2,18.4,3.8,0); [p.e(x,4.6,x+1.4,6,0) for x in (7.4,13.3,19.2)]
    p.l(.7,(8,7.8),(3,18.8)).l(.7,(20,7.8),(25,18.8)).r(9.4,11,17.2,14.6,k=1).r(16.4,9.8,19.6,12.6,k=.8).l(.8,(10.4,14),(9,17)).l(.8,(12.4,14),(12,17.4)).l(.8,(14.8,14),(15.6,17.2)).l(.8,(16.6,14),(18.2,16.4))
    p.p((16.6,10.2),(16,8.8),(17.4,9.8)).p((19,10),(20,8.8),(19.6,10.6)); curve(p,.6,(9.6,11.6),(8,11),(7.4,13)); return p.c((11,11.6),(13,11.4),(13.4,13),(11.6,13.6),v=0).done()
def hs(p,cup,band,mic,mid,r=2.3):      # headset: band over the head, one cup, a boom to the mouth; a dark edge keeps it apart from the head
    x,y=cup; curve(p,2.5,(x,y),*band,v=0); curve(p,2.1,(x,y),mid,mic,v=0); p.e(mic[0]-1.7,mic[1]-1.5,mic[0]+1.7,mic[1]+1.5,0).e(x-r-.8,y-r-.8,x+r+.8,y+r+.8,0)
    curve(p,1.1,(x,y),*band); curve(p,.8,(x,y),mid,mic); return p.e(mic[0]-1.1,mic[1]-.9,mic[0]+1.1,mic[1]+.9).e(x-r,y-r,x+r,y+r).e(x-.8,y-.8,x+.8,y+.8,0)
def dot(p,x,y,r=.8): return p.e(x-r,y-r,x+r,y+r,0)
def llama():                                                      # net control
    p=P(20).c((6,6),(8,3.6),(12,3.4),(14.6,5.6),(14.4,9),(14,13),(16,19),(6.4,19),(8,13.4),(7.6,10.8),(3.4,10.6),(2,8.6),(3.4,7)).c((9.4,4.4),(8.8,1.6),(9.6,0),(10.8,1.6),(11.2,4)).c((13,4.6),(13.6,1.8),(14.8,.4),(15.4,2.4),(14.8,5.4))
    dot(p,7.4,6.6); return hs(p,(12,8),((12.6,4.8),(12.4,2.6)),(3.6,13),(8.6,12.4)).done()
def fire(): return P(17).c((8,.1),(11.8,4.4),(14.8,8.6),(15.8,13),(13,17.6),(8.5,18.9),(4,17.6),(1.2,13),(2.8,8.2),(4.8,9.4),(6.6,5)).c((8.9,9.6),(11.4,13),(10.9,16.2),(8.5,17.3),(6.1,16.2),(6,13.4),(7.8,12.6),v=0).done()
def frogwiz():                                                    # a frog wizard
    p=P(21).p((10.5,-.4),(15.6,7.4),(5.4,7.4)).c((.3,7),(5,6),(10.5,5.8),(16,6),(20.7,7),(16,8.4),(10.5,8.7),(5,8.4))
    p.p((10.5,2.2),(11,3.8),(12.6,4.3),(11,4.8),(10.5,6.4),(10,4.8),(8.4,4.3),(10,3.8),v=0)
    for x in (5.4,15.6): p.e(x-3.7,6.5,x+3.7,13.9,0)
    p.c((2.6,13.6),(4.6,10.8),(10.5,9.8),(16.4,10.8),(18.4,13.6),(17.4,17.2),(13.6,19),(7.4,19),(3.6,17.2))
    for x in (5.4,15.6): p.e(x-2.9,7.3,x+2.9,13.1).e(x-1.6,8.7,x+1.6,11.9,0).e(x-.2,9.2,x+1,10.4)
    curve(p,1,(5.2,14.6),(8,16.2),(10.5,16.6),(13,16.2),(15.8,14.6),v=0); return p.done()
# A radio sends only the number (make_main_c4fm_glyph.py): once two radios have it, add at the end, never move or remove one.
GLYPHS = [('UFO', ufo), ('ALIEN', alien), ('GNOME', gnome), ('BIGFOOT', big_front), ('FOOT', foot), ('YETI', yeti), ('NESSIE', nessie), ('MOTH', mothman),
          ('J-LOPE', jackalope), ('KRAKEN', octopus), ('T-REX', trex), ('GHOST', ghost), ('DEADAIR', deadair), ('WOLF', wolf), ('OWL', owl_barn),
          ('RAVEN', raven), ('PLAGUE', plague), ('ROBOT', rob_dome), ('ATOM', atom), ('SPUTNIK', sputnik), ('SATURN', saturn), ('MOON', moon),
          ('EYE', horus), ('BOLT', bolt), ('SHROOM', mushroom), ('CACTUS', cactus), ('CAT', cat), ('DUCK', duck), ('SPIDER', spider), ('SNAIL', snail),
          ('TACO', taco), ('CHILI', chili), ('GOOSE', goose), ('D20', d20), ('RADIO', radio), ('TREFOIL', trefoil), ('TUBE', tube), ('ABDUCT', abduct),
          ('LLAMA', llama), ('CAMP', camp), ('FIRE', fire), ('DRONE', drone), ('AXOLOTL', axolotl), ('FROGWIZ', frogwiz)]
NAMES = ['OFF'] + [n for n, _ in GLYPHS]                         # the setting's values, 0 first; words only in the USB app, the radio shows the glyph
# PARK FUNC's three pictures, after the glyphs in the same table and
# not among GLYPH's choices: the knob turns; a car's parking brake lamp, parked until a function is picked; the same filled in, parked for good
def lamp(p, arrows=False):                                       # the two arcs beside it, r 8.1-9.5 round (13.5, 9.5); arrows: both turning clockwise
    def f(X, Y, m):
        x, y = X - 13.5, Y - 9.5; r = np.hypot(x, y); t = np.degrees(np.arctan2(y, x)); u = np.where(np.abs(t) > 90, (t + 360) % 360 - 180, t)
        o = (r > 8.1) & (r < 9.5) & (np.abs(u) < 46)
        if arrows: o = (r > 8.1) & (r < 9.5) & (u > -46) & (u < 22) | (u >= 20) & (u < 50) & (np.abs(r - 8.8) < (50 - u) * .095)
        return m | o
    return mask(p, f)
def letter_p(p, v): return p.r(11.1, 5.3, 16.6, 11, v, k=2.7).r(11.1, 5.3, 13.6, 11, v).r(12.8, 6.9, 14.9, 9.4, 255 - v, k=1.1).r(11.1, 5.3, 12.8, 13.8, v)
def knob(): return lamp(P(27).e(6.9, 2.9, 20.1, 16.1).e(8.3, 4.3, 18.7, 14.7, 0).r(12.7, 4, 14.3, 9.4), True).done()
def park(): return letter_p(lamp(P(27).e(6.7, 2.7, 20.3, 16.3).e(7.9, 3.9, 19.1, 15.1, 0)), 255).done()
def park_on(): return letter_p(lamp(P(27).e(6.7, 2.7, 20.3, 16.3)), 0).done()
EXTRA = [('KNOB', knob), ('PARK', park), ('PARKED', park_on)]
assert len(GLYPHS) + len(EXTRA) <= 63 and all(len(n) <= 8 for n in NAMES)


def outlines(im):
    """the white areas' edges as closed loops of pixel corners, straightened to a third of a pixel at the largest size drawn"""
    W, h, b = im.width, im.height, im.tobytes(); on = lambda x, y: 0 <= x < W and 0 <= y < h and b[y * W + x] > 127
    nxt = {}
    for y in range(h):
        for x in range(W):
            if not on(x, y): continue
            for dx, dy, p, r in ((0, -1, (x, y), (x + 1, y)), (1, 0, (x + 1, y), (x + 1, y + 1)), (0, 1, (x + 1, y + 1), (x, y + 1)), (-1, 0, (x, y + 1), (x, y))):
                if not on(x + dx, y + dy): nxt.setdefault(p, []).append(r)
    def thin(p, tol):
        if len(p) < 3: return p
        (x0, y0), (x1, y1) = p[0], p[-1]; L = math.hypot(x1 - x0, y1 - y0)
        d = [abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / L if L else math.hypot(x - x0, y - y0) for x, y in p]; k = max(range(len(p)), key=d.__getitem__)
        return thin(p[:k + 1], tol)[:-1] + thin(p[k:], tol) if d[k] > tol else [p[0], p[-1]]
    out = []
    while nxt:
        a = p = next(iter(nxt)); loop = [a]
        while True:
            n = nxt[p].pop(); 
            if not nxt[p]: del nxt[p]
            p = n
            if p == a: break
            loop.append(p)
        if len(loop) < 24: continue                               # a speck
        mid = [((x + u) / 2, (y + v) / 2) for (x, y), (u, v) in zip(loop, loop[1:] + loop[:1])]      # middles of the pixels' sides: no steps on a slope
        k = max(range(len(mid)), key=lambda i: math.hypot(mid[i][0] - mid[0][0], mid[i][1] - mid[0][1]))
        for tol in (.9, 1.2, 1.6, 2):                             # a count is one byte
            c = thin(mid[:k + 1], tol)[:-1] + thin(mid[k:] + mid[:1], tol)[:-1]
            if len(c) < 250: break
        out.append(c)
    return out


def crossings(im):
    """the most outlines any one line across the picture meets: room for them in chaotic_glyph"""
    lo = [c for c in outlines(im)]
    return max(sum((a[1] <= y) != (b[1] <= y) for c in lo for a, b in zip(c, c[1:] + c[:1])) for y in (k / 4 + .01 for k in range(4 * im.height))) + 2


def pack(im):
    o = bytearray([im.width // S])
    for c in outlines(im):
        c = [(round(x * 12 / S), round(y * 12 / S)) for x, y in c]; c[0] = (c[0][0] & ~1, c[0][1]); p = [c[0]]
        for x, y in c[1:]:
            while (x, y) != p[-1]:                                # a step longer than a byte holds: in two
                dx, dy = x - p[-1][0], y - p[-1][1]; m = max(1, -(-max(abs(dx), abs(dy)) // 127)); p.append((p[-1][0] + round(dx / m), p[-1][1] + round(dy / m)))
        if len(p) < 3: continue
        assert len(p) < 256 and max(abs(p[0][i] - p[-1][i]) for i in (0, 1)) < 1000
        o += bytes([len(p), p[0][0] // 2, p[0][1]]) + bytes(v & 255 for a, b in zip(p, p[1:]) for v in (b[0] - a[0], b[1] - a[1]))
    return bytes(o + b'\0')


if __name__ == '__main__':
    data, at, ims = b'', [], []
    for n, g in GLYPHS + EXTRA: im = g(); assert im.height == H * S, n; at.append(len(data)); data += pack(im); ims.append((n, im))
    rows = lambda v, k: '\n'.join('    ' + ' '.join(f'{x},' for x in v[i:i + k]) for i in range(0, len(v), k))
    (ROOT / 'patches/kn0me/display/src/glyphs.h').write_text('/* made by tools/dev/make_glyphs.py: do not edit */\n#define GLYPH_PARK %d        /* the three pictures of PARK FUNC come after the glyphs */\n#define GLYPH_ROWS %d\n#define GLYPH_UNIT 12\n#define GLYPH_WIDE %d\n#define GLYPH_CROSS %d\n' % (len(GLYPHS), H, max(im.width // S for _, im in ims), max(crossings(im) for _, im in ims))
        + '/* ' + ', '.join(NAMES[1:]) + ' */\nstatic const u16 GLYPH_AT[] = {\n' + rows(at, 20) + '\n};\nstatic const u8 GLYPH_LINE[] = {\n' + rows(list(data), 32) + '\n};\nstatic const char GLYPH_NAMES[] __attribute__((section(".rodata2"))) = "' + '\\0'.join(NAMES[1:]) + '";\n')
    print(len(GLYPHS), 'glyphs,', len(data) + 2 * len(at), 'bytes')
    if '--sheet' in sys.argv:
        s = Image.new('L', (10 * 150, (len(ims) + 9) // 10 * 90), 0); d = ImageDraw.Draw(s)
        for i, (n, im) in enumerate(ims): s.paste(im.resize((im.width * 76 // im.height, 76), Image.LANCZOS), (i % 10 * 150 + 4, i // 10 * 90)); d.text((i % 10 * 150 + 4, i // 10 * 90 + 77), n, fill=150)
        s.save(sys.argv[sys.argv.index('--sheet') + 1])
