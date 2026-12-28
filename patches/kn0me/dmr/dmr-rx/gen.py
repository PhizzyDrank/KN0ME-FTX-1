# Independent DMR transmitter for tests: matrices are parsed from the ETSI text, nothing shared with dmr_rx.c
import sys,pathlib; sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1])); import inputs
import re,random,pickle
T=open(inputs.data('etsi25/t.txt')).read(); OLD=open(inputs.data('etsi12/t.txt')).read()
def mat(title,k,n):
    for txt in (T,OLD):
        for m in re.finditer(re.escape(title),txt):
            rows=[list(map(int,l.split())) for l in txt[m.end():m.end()+1500].split('\n') if re.fullmatch(r'([01] ){%d}[01]'%(n-1),l.strip())]
            if len(rows)>=k: return rows[:k]
    raise SystemExit('no '+title)
GOL=mat('Golay (20,8) generator matrix',8,20); QR=mat('Quadratic Residue (16,7,6) generator matrix',7,16)
H13=mat('Hamming (13,9,3) generator matrix',9,13); H15=mat('Hamming (15,11,3) generator matrix',11,15)
H16=mat('Hamming (16,11,4) generator matrix',11,16); H7=mat('Hamming (7,4,3) generator matrix',4,7)
RS=[l.split()[9:] for l in re.findall(r'^((?:[0-9A-F]{2} ){11}[0-9A-F]{2})$',OLD,re.M)][:9]
def enc(G,d): return [sum(a*G[i][j] for i,a in enumerate(d))%2 for j in range(len(G[0]))]
def bits(v,n): return [v>>i&1 for i in range(n-1,-1,-1)]
def gmul(a,b):
    r=0
    while b:
        if b&1: r^=a
        a=(a<<1)^(0x11D if a&128 else 0); b>>=1
    return r
def bptc(i96):
    it=iter([0,0,0]+i96); rows=[enc(H15,[next(it) for _ in range(11)]) for _ in range(9)]
    cols=[enc(H13,[r[c] for r in rows]) for c in range(15)]
    m=[0]+[cols[c][r] for r in range(13) for c in range(15)]; tx=[0]*196
    for i,v in enumerate(m): tx[i*181%196]=v
    return tx
def lcbytes(flco,dst,src,opts=0): return [flco,0,opts]+list(dst.to_bytes(3,'big'))+list(src.to_bytes(3,'big'))
def full(lc,mask):
    p=[0,0,0]
    for i,m in enumerate(lc):
        for j in range(3): p[j]^=gmul(m,int(RS[i][j],16))
    return [b for x in lc+[q^mask for q in p] for b in bits(x,8)]
def emb(lc):
    b=[y for x in lc for y in bits(x,8)]; cs=bits(sum(lc)%31,5); rows=[]
    for r in range(7):
        n=11 if r<2 else 10; d=b[:n]; b=b[n:]
        rows.append(enc(H16,d+([] if r<2 else [cs[r-2]])))
    rows.append([sum(r[c] for r in rows)%2 for c in range(16)])
    return [rows[r][c] for c in range(16) for r in range(8)]
S={k:[y for c in v for y in bits(int(c,16),4)] for k,v in dict(bv='755FD7DF75F7',bd='DFF57D75DF5D',mv='7F7D5DD57DFD',md='D5D7F77FD757').items()}
def data(tx,cc,dt,sync): g=enc(GOL,bits(cc,4)+bits(dt,4)); return tx[:98]+g[:10]+sync+g[10:]+tx[98:]
def voice(fr,mid): return fr[0]+fr[1][:36]+mid+fr[1][36:]+fr[2]
def embf(cc,lcss,p32): q=enc(QR,bits(cc,4)+[0]+bits(lcss,2)); return q[:8]+p32+q[8:]
def call(frames,cc,dst,src,bs=True,flco=0,opts=0,header=True):
    v,d=('bv','bd') if bs else ('mv','md'); lc=lcbytes(flco,dst,src,opts); e=emb(lc); out=[]
    if header: out+=[data(bptc(full(lc,0x96)),cc,1,S[d])]*2
    for i in range(0,len(frames)-17,18):
        f=frames[i:i+18]
        for k in range(6):
            mid=S[v] if k==0 else embf(cc,[1,3,3,2,0][k-1],e[32*(k-1):32*k] if k<5 else [0]*32)
            out.append(voice(f[3*k:3*k+3],mid))
    return out+[data(bptc(full(lc,0x99)),cc,2,S[d])]
IDLE=[int(x) for x in re.findall(r'1','')] 
def idle_bits():
    t=OLD[OLD.index('Table D.2: Information bits'):]; t=t[:t.index('Table D.3')]
    m={int(a):int(b) for a,b in re.findall(r'I\((\d+)\) ([01])',t)}; return [m[i] for i in range(95,-1,-1)]
def cach(tc):
    h=enc(H7,[1,tc,0,0]); c=[random.getrandbits(1) for _ in range(24)]
    for p,b in zip((0,4,8,12,14,18,22),h): c[p]=b
    return c
def dib(b): return [b[i]*2+b[i+1] for i in range(0,len(b),2)]
def bs_stream(a,b):
    idle=lambda cc:data(bptc(idle_bits()),cc,9,S['bd']); n=max(len(a),len(b)); o=[]
    for i in range(n):
        for tc,x in ((0,a),(1,b)): o+=dib(cach(tc)+(x[i] if i<len(x) else idle(1)))
    return o
def ms_stream(a):
    o=[]
    for x in a: o+=dib(x)+[random.getrandbits(2) for _ in range(156)]
    return o
