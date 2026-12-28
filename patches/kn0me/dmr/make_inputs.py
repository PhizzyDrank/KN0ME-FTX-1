"""Rebuild the private inputs (decoded image and its two programs) from the stock IFDSP file. Output stays in build/ (gitignored)."""
import pathlib,sys; sys.path[:0]=[str(pathlib.Path(__file__).resolve().parent/"dsp")]; import inputs
import package as pk; R=inputs.ROOT
k=pk.cb.key(); raw=(R/'firmware/stock/FTX-1_IFDSP_V0110.SFL').read_bytes(); assert pk.sha(raw)==pk.STOCK_SHA
i=pk.decode(raw,k); assert len(i)==0x836fc; o=inputs.IN; o.mkdir(parents=True,exist_ok=True)
(o/'ifdsp.bin').write_bytes(i);(o/'hifi.bin').write_bytes(i[0x21e88:0x21e88+0x3a548]);(o/'m33.bin').write_bytes(i[0x61800:0x61800+0x21efc])
print('inputs written to',o,'| decoded image',pk.sha(i)[:16])
