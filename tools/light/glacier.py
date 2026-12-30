"""GLACIER, the start of light mode: keys and bars a little off pure white, and the text colours that suit it; page, digits and scope stay."""
from day import *; import day as Q
TXT=[('GLACIER',(0,94,168)),('COBALT',(34,70,214)),('NAVY',(18,46,104)),('CERULEAN',(0,112,176)),('STEEL',(66,94,122)),
     ('TEAL',(0,108,118)),('PINE',(0,108,78)),('EMERALD',(0,124,58)),('IRIS',(88,54,200)),('VIOLET',(126,42,176)),
     ('BERRY',(168,16,96)),('COPPER',(160,74,30)),('ORANGE',(196,78,0)),('HONEY',(142,88,0)),('CHARCOAL',(46,54,62))]
KEY=[(0,(253,254,254)),(.46,(245,248,250)),(.5,(236,241,245)),(1,(247,250,251))]
def look(col):
    t,_=day(DAY[0]); t['bg']=[(0,(166,188,207)),(1,(140,166,191))]; page0,page1=t['bg'][0][1],t['bg'][1][1]; brk=KEY[2][1]
    v=deep(col,[brk],4.6 if col[0]>col[2]+50 and col[0]>col[1]+40 and col[2]<60 else 6.0)      # deeper for the radio's panel; the browns stay, darker is only browner
    L,C,h=lch(v); lc=min(C,.17)
    t.update(key=[(0,(245,249,252)),(1,(245,249,252))],hi=(255,255,255),lo=(128,154,178),bar=[(0,(252,253,254)),(1,(234,240,245))],barline=(92,120,146),win=[(0,mix(page0,page1,.1)),(1,mix(page0,page1,.7))],
      value=v,vol=v,page=v,tval=(v,v),off=(108,134,157),track=(240,245,248),segoff=[(0,(249,251,252)),(1,(234,240,245))],koff=(78,96,114),dim=(32,48,72),
      lit=[(0,rgb(.54,lc,h)),(1,rgb(.54,lc,h))],litedge=(rgb(.22,min(C,.06),h),.8,[(0,1),(1,1)]))
    return t,con(v,brk)
def one(a): i,k=a; t,c=look(TXT[i][1]); s=D(k,t); getattr(I,k)(s); s.save(f's/gl_{TXT[i][0]}_{k}.png'); return TXT[i][0],round(c,1),tuple(round(x) for x in t['value'])
if __name__=='__main__':
    with cf.ProcessPoolExecutor(8) as ex: R=list(ex.map(one,[(i,k) for k in ('home','func','mode') for i in range(len(TXT))]))
    for r in R[:len(TXT)]: print(*r)
    ft=ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc',20)
    for k in ('home','func','mode'):
        o=Image.new('RGB',(2460,14+512*5),(96,96,100)); d=ImageDraw.Draw(o)
        for i,e in enumerate(TXT): x,y=15+815*(i%3),32+512*(i//3); o.paste(Image.open(f's/gl_{e[0]}_{k}.png'),(x,y)); d.text((x,y-25),f'GLACIER, text {e[0]}',fill=(255,255,255),font=ft)
        o.save(f'glacier_{k}.png')
    o=Image.new('RGB',(1610,490)); o.paste(Image.open('s/gl_COBALT_home.png'),(0,0)); o.paste(Image.open('s/gl_ORANGE_mode.png'),(810,0)); o.save('chk.png')
