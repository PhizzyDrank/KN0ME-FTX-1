"""Everything the radio lets one colour, for GLACIER's light page.  The page, keys and bars are glacier.py's and never change."""
from glacier import *; import glacier as Gl
# frequency: colours top to bottom.  Ten plain, ten deepening to a richer shade, ten of several colours.  No plain red: that is transmit
F=[('ICE BLUE',[(0,86,162)]),('INK',[(20,30,42)]),('NAVY',[(20,44,112)]),('COBALT',[(34,70,214)]),('TEAL',[(0,100,112)]),('PINE',[(0,98,68)]),('VIOLET',[(112,40,176)]),('BERRY',[(150,14,92)]),('COPPER',[(150,66,22)]),('STEEL',[(70,92,116)]),
 ('GLACIER',[(8,28,56),(18,96,164)]),('ABYSS',[(66,22,120),(0,116,130)]),('SAPPHIRE',[(18,14,96),(30,84,236)]),('INDIGO',[(30,16,90),(104,70,226)]),('ORCHID',[(56,8,78),(160,44,190)]),('SPRUCE',[(2,36,30),(10,118,70)]),('LAGOON',[(0,40,56),(0,124,136)]),('RUST',[(58,16,6),(184,72,14)]),('HONEY',[(70,34,0),(158,92,0)]),('GRAPHITE',[(14,18,24),(84,98,114)]),
 ('AURORA',[(76,30,160),(0,84,190),(0,122,92)]),('PEACOCK',[(6,40,128),(0,104,126),(20,112,46)]),('DUSK',[(22,30,98),(112,28,140),(180,34,96)]),('SUNRISE',[(92,16,116),(186,20,92),(206,84,0)]),('CANDY',[(196,18,120),(128,50,210),(0,104,200)]),('NEON',[(0,92,214),(110,50,224),(196,0,150)]),('CHROME',[(74,104,136),(40,62,90),(6,12,22),(52,92,134),(84,112,140)]),('CREVASSE',[(0,96,168),(0,104,150),(4,22,52),(6,40,84),(0,92,160)]),('EMBER',[(186,78,0),(150,40,6),(40,8,14),(120,30,6),(186,78,0)]),('MEADOW',[(0,80,104),(0,108,62),(88,112,0)]),('ON THE AIR: always this red',[(196,14,26)])]
# scope and audio: weak to strong signals; the trace takes the strong end
D_=[('GLACIER',[(140,190,224),(24,118,194),(4,36,86)]),('COBALT',[(160,176,232),(52,84,224),(20,16,100)]),('INDIGO',[(180,174,234),(104,76,222),(34,18,110)]),('ORCHID',[(212,168,224),(150,52,182),(54,8,76)]),('BERRY',[(230,166,196),(190,34,114),(78,0,46)]),('COPPER',[(232,188,160),(196,98,44),(78,28,8)]),
 ('HONEY',[(232,198,118),(188,118,0),(82,40,0)]),('OLIVE',[(196,204,128),(122,132,20),(42,46,0)]),('PINE',[(156,206,178),(24,132,82),(0,42,26)]),('LAGOON',[(136,206,206),(0,142,150),(0,46,56)]),('GRAPHITE',[(164,174,184),(90,102,116),(20,26,34)]),('INK',[(150,154,160),(66,70,76),(8,10,12)]),
 ('AURORA',[(120,204,170),(0,130,180),(76,30,150)]),('PEACOCK',[(150,212,160),(0,136,140),(6,40,120)]),('DUSK',[(232,160,190),(150,50,170),(24,24,96)]),('SUNRISE',[(246,190,120),(214,68,60),(92,12,104)]),('EMBER',[(248,200,96),(222,96,16),(84,10,10)]),('SPECTRUM',[(130,176,236),(0,150,150),(120,150,0),(224,116,0),(150,0,60)])]
G_=['YAESU','QUIET','HORIZON','OPEN','RULER','LADDER','BLUEPRNT','AMBER','WATER']
FI,DI,TI=[{e[0]:i for i,e in enumerate(L)} for L in (F,D_,TXT)]
#        name       freq        text       scope      audio     grid
TH=[('GLACIER','GLACIER','GLACIER','GLACIER','GLACIER',1),('COBALT','SAPPHIRE','COBALT','COBALT','COBALT',3),('FJORD','ABYSS','TEAL','PEACOCK','LAGOON',8),('NAVY','NAVY','CERULEAN','GLACIER','COBALT',1),('AURORA','AURORA','PINE','AURORA','AURORA',2),('CREVASSE','CREVASSE','CERULEAN','LAGOON','GLACIER',8),
 ('DUSK','DUSK','VIOLET','DUSK','DUSK',2),('ORCHID','ORCHID','VIOLET','ORCHID','ORCHID',1),('INDIGO','INDIGO','IRIS','INDIGO','INDIGO',1),('CANDY','CANDY','BERRY','DUSK','BERRY',2),('NEON','NEON','COBALT','SPECTRUM','SUNRISE',2),('SUNRISE','SUNRISE','ORANGE','SUNRISE','SUNRISE',2),
 ('COPPER','COPPER','TEAL','COPPER','COPPER',7),('EMBER','EMBER','COPPER','EMBER','EMBER',7),('HONEY','HONEY','HONEY','HONEY','HONEY',3),('PINE','SPRUCE','EMERALD','PINE','PINE',1),('CHROME','CHROME','STEEL','GRAPHITE','GRAPHITE',4),('INK','INK','CHARCOAL','INK','INK',5)]
assert len({t[1:] for t in TH})==len(TH)==18
def fall(c): n=len(c); return [(0,(*c[0],0)),(.22,(*c[0],.7))]+[((.22+.78*k/(n-1)),(*c[k],1)) for k in range(1,n)]
def build(f,tx,dc,au,g):
    t,_=look(TXT[tx][1]); p0,p1=t['bg'][0][1],t['bg'][1][1]; c=F[f][1]; c=c*2 if len(c)==1 else c; n=len(c)
    c=[deep(q,[mix(p0,p1,.12+.18*i/(n-1))],4.0) for i,q in enumerate(c)]; d=D_[dc][1]; pane=t['pane'][1][1]; tr=deep(mix(d[-2],d[-1],.35),[pane],4.5)
    t.update(_dig=list(zip(np.linspace(0,1,n),c)),dig=(c[0],c[-1]),trace=[(0,d[-1]),(.45,mix(d[-2],d[-1],.6)),(1,tr)],fall=fall(d),_au=fall(D_[au][1]),_ad=D_[au][1],_g=g,_tr=tr); return t,min(con(q,mix(p0,p1,.12+.18*i/(n-1))) for i,q in enumerate(c))
NAVYINK=(52,84,116); ga=None
class W(D):
    def past(s):                                     # the meter past S9 is the frequency's own colour, as on the radio
        for k in range(9,16):
            x=24+13*k
            if s.a[100,x+4].max()>200: s.box(x,84,x+10,115,s.t['_dig'],2)
def grid(s,y0,y1,G):
    t=s.t; g=t['_g']; c=G[238:238+y1-y0,4:796]; hi=c.max(-1); lo=c.min(-1); ch=hi-lo; m=np.where((hi>=230)|((c[...,0]>120)&(c[...,1]<40)),0,hi)
    hid=hi>=230; m=np.where(hid,np.nanmedian(np.where(hid,np.nan,hi),axis=1,keepdims=True),m); m=np.nan_to_num(m)
    m[:,386:402]=m[:,376:377]                        # the marker's own place
    ink=np.empty(c.shape); ink[:]=NAVYINK
    if g==8: ink[:]=mix(t['_tr'],NAVYINK,.25)
    if g==6: ink[:]=(24,84,186)
    if g==7: ink[ch>30]=(196,92,0)
    if g==2: ink[:]=mix(t['_tr'],NAVYINK,.4)
    a=np.clip(np.clip((m-4)/255.,0,1)**(.75)*(1.35 if g==6 else 1.),0,.8)[...,None]; r=s.o[y0:y1,4:796]; s.o[y0:y1,4:796]=r+(ink-r)*a
def heat(s,x0,y0,x1,y1,v,F): 
    P=np.array([p for p,_ in F]); C=np.array([c for _,c in F],float); al=np.interp(v,P,C[:,3]); rgb_=np.stack([np.interp(v,P,C[:,k]) for k in range(3)],-1); r=s.o[y0:y1,x0:x1]; s.o[y0:y1,x0:x1]=r+(rgb_-r)*al[...,None]
def scope(s,yt=317,yb=403,rib=406,end=417):
    t=s.t; s.box(2,237,798,end,t['pane'],5); s.o[237:239,6:794]=t['paneedge'][0]; s.o[end-1,6:794]=t['paneedge'][1]
    G=load(f"g{t['_g']}"); 
    if yt==317: grid(s,238,yt,G)
    else: s.o[238:yt,[83,162,241,320,478,557,636,715]]=s.o[238:yt,[83,162,241,320,478,557,636,715]]*.8+A(*NAVYINK)*.2
    g=s.a[238:yt].max(-1); f=ramp(yt-238,t['trace'])
    for x in range(4,796):
        o=14 if 393<=x<=406 else 0; ys=np.where(g[o:,x]>235)[0]+o
        if len(ys): s.o[238+ys[0]:yt,x]=f[ys[0]:]
    heat(s,4,yt,796,yb,np.clip(s.a[yt:yb,4:796].max(-1)/170,0,1)**.8,t['fall'])
    r=s.a[238:yt,392:408]; s.ink(392,238,408,yt,(232,32,40),m=np.clip((r[...,0]-r[...,1])/255,0,1)); s.o[250:yt,399]=s.o[250:yt,399]*.4+A(232,32,40)*.6
    g=s.a[rib:rib+8,4:796].max(-1)/255; s.ink(4,rib,796,rib+8,t['rib'],m=np.clip(g*1.1,0,1))
I.scope=scope
def audio(s):                                        # the filter's spectrum: over the filter's body, from the capture
    t=s.t; g=s.a[165:210,524:722].max(-1); c=ramp(45,[(0,t['_ad'][-1]),(1,mix(t['_ad'][-2],t['_ad'][-1],.15))])
    for x in range(198):
        ys=np.where(g[8:,x]>235)[0]+8
        if len(ys) and ys[0]<43: s.o[165+ys[0]:209,524+x]=c[ys[0]:44]*.85+s.o[165+ys[0]:209,524+x]*.15
def multi(s):
    t=s.t; I.scope=lambda q: scope(q,271,300,305,315); I.home(s); I.scope=scope; audio(s)
    # Yaesu's figures of the other page of soft keys come with the capture
    for x0,x1 in ((2,396),(403,798)): s.box(x0,318,x1,418,t['pane'],5,None,t['paneedge'][1]); s.o[318,x0+4:x1-4]=t['paneedge'][0]
    for x0,x1,c,top in ((6,180,'dim',150.),(280,394,'label',255.),(407,560,'dim',150.),(680,735,'dim',150.),(740,797,'label',255.)): s.ink(x0,320,x1,340,t[c],top)
    for y in (350,372,388,404): s.o[y,4:394]=s.o[y,4:394]*.75+A(*NAVYINK)*.25
    for x in (101,199,297): s.o[343:404,x]=s.o[343:404,x]*.8+A(*NAVYINK)*.2
    g=s.a[343:404,4:396].max(-1); m=np.clip((g-150)/105,0,1); m[:,:]=np.where((g>235).sum(1)[:,None]>150,0,m); c=ramp(61,[(0,t['_ad'][-1]),(1,t['_ad'][-2])]); s.ink(4,343,396,404,c,m=np.clip(m+.75*np.pad(m,((1,0),(0,0)))[:-1],0,1))
    g=s.a[341:404,408:796].max(-1); c=ramp(33,[(0,t['_ad'][-1]),(1,mix(t['_ad'][-2],t['_ad'][-1],.2))])
    for x in range(4,388):
        ys=np.where(g[:33,x]>235)[0]
        if len(ys): s.o[341+ys[0]:374,408+x]=c[ys[0]:]
    s.o[341:404,408:411]=t['label']; heat(s,412,374,796,404,np.clip(g[33:,4:]/255,0,1),t['_au'])
    g=s.a[405:417,404:797].max(-1); s.ink(404,405,797,417,t['label'],m=np.clip((g-60)/195,0,1))
def pic(a):
    k,i=a; f,tx,d,au,g=0,0,0,0,1
    if k=='F': f=i
    elif k=='D': d=i
    elif k=='A': au=i
    elif k=='G': g=i
    else: _,f,tx,d,au,g=TH[i]; f,tx,d,au=FI[f],TI[tx],DI[d],DI[au]
    if k!='F': f=10 if k in 'DAG' else f
    t,c=build(f,tx,d,au,g); s=W('multi' if k in 'AM' else 'home',t); (multi if k in 'AM' else I.home)(s); s.past(); s.save(f's/full_{k}{i}.png'); return k,i,round(c,1)
FT=lambda n: ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc',n)
def sheet(out,k,names,crop,cols):
    x0,y0,x1,y1=crop; w,h=x1-x0,y1-y0; rows=11 if k=='F' else -(-len(names)//cols); q=10 if k=='F' else rows; o=Image.new('RGB',(15+(w+15)*cols,10+(h+34)*rows),(96,96,100)); d=ImageDraw.Draw(o)
    for i,n in enumerate(names): c,r=((1,10) if i==30 else (i//q,i%q)) if k=='F' else (i%cols,i//cols); x,y=15+(w+15)*c,32+(h+34)*r; o.paste(Image.open(f's/full_{k}{i}.png').crop(crop),(x,y)); d.text((x,y-25),n,fill=(255,255,255),font=FT(20))
    o.save(out)
if __name__=='__main__':
    J=[('F',i) for i in range(len(F))]+[(k,i) for k in 'DA' for i in range(18)]+[('G',i) for i in range(9)]+[(k,i) for k in 'TM' for i in range(18)]
    with cf.ProcessPoolExecutor(8) as ex: R=list(ex.map(pic,J,chunksize=3))
    print('digits, least contrast:',min((c,F[i][0]) for k,i,c in R if k=='F'))
    sheet('full_freq.png','F',[e[0] for e in F],(0,58,800,146),3); sheet('full_scope.png','D',[e[0] for e in D_],(0,236,800,418),3); sheet('full_audio.png','A',[e[0] for e in D_],(0,150,800,418),3); sheet('full_grid.png','G',G_,(0,236,800,418),3)
    sheet('full_themes.png','T',[f'{t[0]}   freq {t[1]}, text {t[2]}, scope {t[3]}, grid {G_[t[5]]}' for t in TH],(0,0,800,480),3)
