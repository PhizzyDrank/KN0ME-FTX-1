"""The light theme sets as tables: patches/kn0me/display/src/light_sets.h (colours, names for the dialogs) and NAMES for MAIN.
A further set is one more entry in SETS: a page, and its F, T, D, A colours and themes."""
import sys, os, numpy as np
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]; cwd=os.getcwd(); os.chdir(HERE); sys.path.insert(0,str(HERE))
from full import F,D_,TXT,TH,FI,DI,deep,mix,look,lch,rgb,con
os.chdir(cwd)
c8=lambda c: '{%d,%d,%d}'%tuple(int(min(255,max(0,round(float(x))))) for x in c)
def h(c): r,g,b=(int(min(255,max(0,round(float(x))))) for x in c); v=min(31,(r*31+127)//255)<<11|min(63,(g*63+127)//255)<<5|min(31,(b*31+127)//255); return '0x%04X'%(v or 1)
def ramp(st,n):
    P=[p for p,_ in st]; C=np.array([c for _,c in st],float); return [tuple(np.interp(i/(n-1),P,C[:,k]) for k in range(3)) for i in range(n)]
# T-COLOR by its saved value: value v is tile (v+2)%10 of the dialog, so these run CERULEAN, NAVY, GLACIER, COBALT ... on the screen
TO=['GLACIER','COBALT','TEAL','PINE','EMERALD','IRIS','VIOLET','BERRY','CERULEAN','NAVY','COPPER','ORANGE','HONEY','STEEL','CHARCOAL']
# What the light styles share: the light pool of frequency, text, scope and audio colours and themes.  The dark pool is the radio's own.  A style is page, boxes, keys and bars only: one more entry in STYLES (its look() gives them).
POOL=dict(freq=F[:30]+[('RED',[(196,16,24)]),('LIME',[(76,124,0)])],text=[next(t for t in TXT if t[0]==n) for n in TO],scope=D_,audio=D_,themes=[(n,FI[f],TO.index(t),DI[d],DI[a],g) for n,f,t,d,a,g in TH])
def style(name,p0,p1,pane,key,seam,b0,b1,line,label,dim,off,koff,sel=None,barink=None,glow=0,tint=0): return dict(name=name,p0=p0,p1=p1,pane=pane,key=key,seam=seam,b0=b0,b1=b1,line=line,label=label,dim=dim,off=off,koff=koff,sel=sel,barink=barink,glow=glow,tint=tint)
# colours only, on DARK's own shapes: the dark ones first; they take text, frequency, scope and audio colours from the radio's own tables
DARKS=[style("BLACKICE",(8,14,21),(4,7,11),(6,12,20),(15,25,36),(9,16,23),(30,46,62),(16,27,39),(104,140,166),(236,244,250),(150,172,190),(38,54,70),(116,138,157),sel=(20,31,44)),
 style("LAKE",(10,33,45),(8,25,35),(4,9,16),(5,10,16),(20,42,54),(28,48,68),(18,34,50),(12,24,36),(238,243,247),(170,188,202),(36,52,68),(112,128,142),sel=(18,34,50)),
 style("GHOST",(0,0,0),(0,0,0),(0,0,0),(18,19,21),(59,61,67),(0,0,0),(0,0,0),(92,96,104),(232,233,236),(140,143,150),(42,44,49),(126,129,137),sel=(29,30,33)),
 style("SLATE",(6,8,10),(9,11,13),(12,15,19),(20,24,28),(12,15,18),(30,36,42),(18,22,27),(66,75,84),(228,232,236),(146,156,166),(42,49,57),(124,134,144),sel=(33,38,43))]
BASE=look(POOL["text"][0][1])[0]["bg"]                   # the page LIGHT_POOL's frequency colours are made deep enough for
LIGHTS=[style("TUNDRA",(134,172,206),(96,138,180),(248,252,248),(240,244,248),(66,96,124),(16,40,74),(16,40,74),(10,24,44),(6,22,44),(15,22,29),(61,88,115),(67,97,126),sel=(16,40,74),barink=(250,250,250),glow=1),
 style("STRATA",(140,154,168),(166,178,189),(248,250,251),(221,228,234),(112,129,146),(52,72,92),(52,72,92),(36,54,72),(20,36,52),(28,42,56),(98,114,130),(76,91,105),sel=(52,72,92),barink=(240,246,250),glow=1),
 style("TINT",(246,247,248),(246,247,248),(246,247,248),(250,251,252),(250,251,252),(40,80,120),(40,80,120),(30,60,90),(22,26,32),(34,40,48),(112,119,128),(80,88,98),barink=(250,251,252),glow=1,tint=1),
 style("CERAMIC",(192,208,222),(120,148,173),(248,250,251),(252,253,254),(126,146,166),(255,255,255),(226,234,241),(120,142,164),(20,36,54),(18,32,50),(102,124,146),(78,94,110),glow=1),
 style("DRIFT",(146,151,153),(168,173,175),(248,249,250),(219,221,224),(118,122,128),(254,254,254),(243,244,245),(134,139,146),(24,27,32),(36,41,48),(106,111,118),(80,85,92),sel=(255,255,255)),
 style("TELETYPE",(240,244,248),(222,230,238),(248,252,248),(248,252,248),(136,140,144),(20,22,26),(20,22,26),(12,13,16),(0,0,0),(92,95,98),(134,138,143),(103,106,110),sel=(20,22,26),barink=(250,250,250),glow=1),
 style("BLISS",(96,152,236),(196,222,252),(250,252,255),(244,248,255),(70,116,190),(28,88,222),(28,88,222),(12,52,152),(0,0,0),(16,24,44),(92,122,168),(60,84,124),sel=(49,106,197),barink=(255,255,255),glow=1)]
OWN=("TUNDRA",)                                           # a page darker than CERAMIC's: frequency colours of its own depth, a darker red
REST=("TUNDRA","TELETYPE")                               # Yaesu's dimmed VFO in the style's own dim ink
BLACK=("TELETYPE","BLISS")                              # their INK and CHARCOAL are black
def q565(c):                                                  # a flat colour as the screen can show it: the nearest of 565's, hue before brightness
    r,g,b=c; best=None
    for R in {int(r)>>3,min(31,(int(r)>>3)+1)}:
        for G in {int(g)>>2,min(63,(int(g)>>2)+1)}:
            for B in {int(b)>>3,min(31,(int(b)>>3)+1)}:
                x=(R*255/31,G*255/63,B*255/31); e=[a-o for a,o in zip(x,c)]; s=sum(v*v for v in e)+2*((e[1]-e[0])**2+(e[1]-e[2])**2)
                if best is None or s<best[0]: best=(s,(R<<3,G<<2,B<<3))
    return best[1]
for s_ in DARKS:
    for k_ in ('pane','key','seam','sel','off','koff','line'): s_[k_]=q565(s_[k_])
for s_ in LIGHTS:
    for k_ in ('pane','key','seam'): s_[k_]=q565(s_[k_])
STYLES=DARKS+LIGHTS; PALE=1+len(DARKS)
OPEN=[2]                                                     # STYLE's numbers whose ATT row and header stand open, without keys (light.h, OPEN)
RULED=[10]                                                   # ... whose page is as white as the keys: the lines between the soft keys drawn (lt_soft_rules)
def chrome(s):
    if 'base' not in s:
        dark=s in DARKS; k=s['key']; W=(255,255,255); lift=lambda q,a: tuple(c+(w-c)*a for c,w in zip(q,W))
        sel=s['sel'] or k; o=['{ %s, %s, %s,'%tuple(map(c8,(s['p0'],s['p1'],s['pane'])))]
        o.append(' {%s},'%','.join([c8(k)]*16)); o.append(' {%s},'%','.join(c8(c) for c in ramp([(0,s['b0']),(1,s['b1'])],16)))
        o.append(' %s, %s, %s, %s, %s, %s, %s, %s, %s,'%tuple(c8(c) for c in (s['seam'],s['line'],s['label'],s['dim'],s['off'],s['koff'],*(((152,0,12),(152,0,12)) if s['name'] in OWN else ((214,16,28),(197,12,16))),s['dim'] if s['name'] in REST else (132,150,165))))
        o.append(' %s, %s, %s, %s, %s, %s, %s, %d, %d,'%(c8(k if s['glow'] else sel),c8(sel if not s['glow'] else k),c8(s['off']),c8(mix(s['off'],s['koff'],.5)),c8(s['pane']),c8(s['sel'] if s['glow'] and s['sel'] else (0,0,0)),c8(s['barink'] or s['label']),s['glow'],s['tint']))
        o.append(' "%s", %s },'%(s['name'],'0' if dark else '&%s_POOL'%(s['name'] if s['name'] in OWN else 'BLACK' if s['name'] in BLACK else 'LIGHT'))); return '\n'.join(o)
def pool(s,page=None):                                       # page: a style's own, darker than BASE's: its frequency colours deeper
    p0,p1=page or (BASE[0][1],BASE[1][1]); pane=mix(p0,(248,249,250),.85); o=['{ {']
    for n,c in s['freq']:
        k=c*2 if len(c)==1 else c; m=len(k); k=[deep(q,[mix(p0,p1,.12+.18*i/(m-1))],4.8 if n=='CHROME' else 3.2) for i,q in enumerate(k)]; k=k[:1] if len(c)==1 else k
        o.append('  {%d, {%s}, "%s"},'%(len(k),','.join(c8(q) for q in k),n))
    o.append(' }, {')
    for n,c in s['text']: t,_=look(c); o.append('  {%s, {%s}, "%s"},'%(h(t['value']),','.join(h(q) for q in ramp(t['lit'],16)),n))
    for key in ('scope','audio'):
        o.append(' }, {')
        for n,d in s[key]: tr=deep(mix(d[-2],d[-1],.35),[pane],6.0); d=[mix(d[0],d[1],.35)]+list(d[1:]); o.append('  {%d, {%s}, %s, "%s"},'%(len(d),','.join(c8(q) for q in d),c8(tr),n))
    o.append(' }, {'); o+=['  {%d,%d,%d, "%s"},'%(f,d,a,n) for n,f,t,d,a,g in s['themes']]; o.append(' } }'); return '\n'.join(o)
def header():
    black=dict(POOL,freq=[(n,[(0,0,0)] if n=='INK' else c) for n,c in POOL['freq']],text=[(n,(0,0,0) if n=='CHARCOAL' else c) for n,c in POOL['text']])
    txt='/* Built by tools/light/sets.py. */\nstatic const lpool LIGHT_POOL LDATA = '+pool(POOL)+';\nstatic const lpool BLACK_POOL LDATA = '+pool(black)+''.join(';\nstatic const lpool %s_POOL LDATA = '%s_['name']+pool(black if s_['name'] in BLACK else POOL,(s_['p0'],s_['p1'])) for s_ in LIGHTS if s_['name'] in OWN)+';\n#define OPEN_SETS '+hex(sum(1<<n for n in OPEN))+'\n#define RULED_SETS '+hex(sum(1<<n for n in RULED))+'\n#define LSETS %d\nstatic const lset SETS[LSETS] LDATA = {\n'%len(STYLES)+'\n'.join(chrome(s) for s in STYLES)+'\n};\n'; (ROOT/'patches/kn0me/display/src/light_sets.h').write_text(txt)
NAMES=lambda s: dict(F=[n for n,_ in s['freq']],T=[n for n,_ in s['text']],D=[n for n,_ in s['scope']],A=[n for n,_ in s['audio']],TH=[t[0] for t in s['themes']])
if __name__=='__main__':
    header(); s=POOL; print({k:(len(v),max(map(len,v))) for k,v in NAMES(s).items()},max(len(d) for _,d in s['scope']),max(len(c) for _,c in s['freq']))
