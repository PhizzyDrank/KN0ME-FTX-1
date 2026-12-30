"""Bone keys, ice letters; the painter is ice.py's."""
from ice import *; import ice
class K(S):
    def __init__(s,src,t): super().__init__(src,t); s.keys=[]
    def key(s,*b,rad=5,sh=2,lit=False): s.keys.append((b,lit)); super().key(*b,rad=rad,sh=sh,lit=lit)
    def ink(s,x0,y0,x1,y1,col,top=255.,m=None):
        t=s.t; k=next((l for (a,b,c,d),l in reversed(s.keys) if a<=x0 and b<=y0 and c>=x1-3 and d>=y1),None)
        if k is None or not isinstance(col,tuple): return super().ink(x0,y0,x1,y1,col,top,m)
        m=s.cover(x0,y0,x1,y1,top) if m is None else m; r=s.o[y0:y1,x0:x1]
        if k: ed,fill,under=t['litedge'],(t['litink'],)*2,None
        elif col==t['dim']: ed,fill,under=None,(t['koff'],)*2,None
        else: ed,fill,under=t['tedge'],t['tval'] if col==t['value'] else t['tlab'],t.get('under')
        sh=lambda dx,dy: np.pad(m,1)[1-dy:1-dy+m.shape[0],1-dx:1-dx+m.shape[1]]
        def lay(c,a):
            nonlocal r; r=r+(np.asarray(c,float)-r)*a[...,None]
        if under: lay(under,np.clip(sh(0,1)-m,0,1)*.9)                      # the light lower lip of a cut
        if ed: lay(ed[0],np.maximum.reduce([sh(*d) for d in ed[2]])*ed[1])
        ys=np.where(m.max(1)>.5)[0]; g=np.zeros(m.shape[0]); 
        if len(ys): g=np.clip((np.arange(m.shape[0])-ys[0])/max(1,ys[-1]-ys[0]),0,1)
        lay((A(*fill[0])[None]*(1-g[:,None])+A(*fill[1])[None]*g[:,None])[:,None],m); s.o[y0:y1,x0:x1]=r
RING=[(-1,0),(1,0),(0,-1),(0,1),(1,1)]; TOP=[(0,-1)]; DROP=[(0,1),(1,1)]
BONEK=[(0,(253,248,234)),(.46,(238,228,206)),(.5,(222,210,184)),(1,(240,231,211))]
base=dict(F,                                                 # night over the ice: cold and dark, so that the bone is the warm thing on it
 bg=[(0,(44,66,86)),(1,(18,32,48))],bar=[(0,(38,58,76)),(1,(22,38,54))],barline=(216,204,178),key=BONEK,hi=(255,254,246),lo=(168,152,122),shade=.5,
 lit=[(0,(176,230,250)),(.46,(74,164,208)),(.5,(34,118,168)),(1,(84,172,212))],litink=(255,250,236),litedge=((8,48,78),.8,DROP),
 label=(240,232,214),value=(130,216,246),dim=(158,176,188),off=(186,172,144),koff=(150,136,108),dig=((255,255,255),(150,220,248)),edge=(8,20,32),
 segon=[(0,(240,252,255)),(1,(124,208,242))],segoff=[(0,(58,74,88)),(1,(68,86,100))],vol=(130,216,246),fil=((150,206,232),(44,72,94)),
 pane=[(0,(8,18,30)),(1,(12,26,40))],paneedge=((20,34,48),(168,156,130)),grid=(170,160,138),ga=.28,
 fall=[(0,(8,18,32,0)),(.3,(20,84,136,.9)),(.65,(96,204,244,1)),(1,(255,248,228,1))],rib=(232,222,198),page=(0,122,182))
T=[('DEEP ICE',dict(base,tlab=((14,58,88),(20,84,122)),tval=((0,102,160),(0,140,196)),tedge=None,under=(255,253,244))),
   ('INLAID ICE',dict(base,tlab=((206,240,252),(96,184,222)),tval=((236,252,255),(84,200,244)),tedge=((10,52,82),.92,RING),under=None)),
   ('OLD BONE',dict(base,key=[(0,(200,184,154)),(.46,(164,146,116)),(.5,(142,124,96)),(1,(172,154,124))],hi=(236,224,198),lo=(84,70,50),koff=(214,202,178),off=(112,96,72),
      tlab=((250,254,255),(226,244,252)),tval=((226,250,255),(150,226,252)),tedge=((38,40,42),.72,DROP),under=None,page=(170,234,255)))]
if __name__=='__main__':
    W={}
    for n,t in T:
        for w,fn in (('home',home),('func',func),('mode',mode)):
            s=K(w,dict(t)); fn(s); W[n,w]=s.save(f"bone_{n.replace(' ','_')}_{w}.png")
    ft=ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc',20)
    o=Image.new('RGB',(2460,1552),(112,112,116)); d=ImageDraw.Draw(o); h=Image.new('RGB',(830,1552),(112,112,116)); e=ImageDraw.Draw(h)
    for i,(n,_) in enumerate(T):
        for j,w in enumerate(('home','func','mode')): x,y=15+815*i,34+512*j; o.paste(W[n,w],(x,y)); d.text((x,y-26),n+{'home':'','func':', FUNC','mode':', MODE'}[w],fill=(255,255,255),font=ft)
        h.paste(W[n,'home'],(15,34+512*i)); e.text((15,8+512*i),n,fill=(255,255,255),font=ft)
    o.save('bone_all.png'); h.save('bone_home.png')
