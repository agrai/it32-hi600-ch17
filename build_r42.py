"""Offline port of the tested relay4 code to ordinary iT32 Multi R42."""
from hashlib import sha256, md5
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from build_relay import test,trace,v4,d
import build_x5 as x5
import build
cs=Cs(CS_ARCH_ARM,CS_MODE_THUMB)
a=d.it
b=d.load_input('iT32_R42.bin','7f6672a1cfa42cf86b8162e8e80158dd43e6243e2f35bcfc111a5ed4e427ee4b')
c=v4()
assert sha256(c).hexdigest()=='58160886e18a345ef056696b59b23216e929977b3b4346bff7a3fbdef267d46e'
assert md5(b[:0xe1000]).digest()==b[0xe1000:0xe1010]
img=bytearray(b)
nikon=x5.patch(True,b,r42=True)
o=x5.patch(False,b,r42=True)
img[0xa0000:0xa8000]=nikon
img[0xb0000:0xb8000]=o
# Keep relative distances, including PC-relative constants, within each region.
blocks=[]
for start,end,code_end in [
(0x79fe8,0x7a108,0x7a0e4),
(0x7a120,0x7a325,0x7a292),
(0x7a37c,0x7a3dc,0x7a37c),
(0x7a340,0x7a37c,0x7a37c),
(0x7a400,0x7a414,0x7a414),
(0x7b950,0x7b98e,0x7b98e),
(0x7b9a0,0x7b9ac,0x7b9ac),
(0x7b9b0,0x7b9c8,0x7b9c8),
(0x7b9d0,0x7b9e8,0x7b9e8),
(0x7ba00,0x7ba30,0x7ba1e),
(0x7ba80,0x7bab2,0x7baac),
(0x7bc40,0x7bc70,0x7bc70),
(0x7bc80,0x7bcc6,0x7bcc6),
(0x7bcd0,0x7bcd6,0x7bcd6),
(0x7bce0,0x7bcfc,0x7bcfc),
(0x7bb00,0x7bbfa,0x7bbfa)]:
    dest=start-0x79fe8+0x6ec00 if start<0x7b950 else start-0x7b950+0x6f040
    blocks.append((start,end,dest,code_end))
def loc(x):
 for s,e,t,_ in blocks:
    if s<=x<e:return x-s+t
 assert not 0x79fe8<=x<0x7bd00,hex(x)
 return x
def write(pc,data):
 k=pc-0xc000
 assert img[k:k+len(data)]==bytes([255])*len(data),hex(pc)
 img[k:k+len(data)]=data
def asm(pc,s):return d.asm(s,pc+0x8000000)
def branch(pc,m,t):
 v=asm(pc,f'{m} {t+0x8000000}')
 i=next(cs.disasm(v,pc+0x8000000))
 assert int(i.op_str[1:],16)==t+0x8000000
 return v
for s,e,t,end in blocks:
 v=bytearray(c[s-0xc000:e-0xc000])
 n=0
 for i in cs.disasm(bytes(v[:end-s]),s+0x8000000):
    n+=i.size
    x=i.address-0x8000000
    if i.mnemonic in ('bl','b.w'):
        target=int(i.op_str[1:],16)-0x8000000
        v[x-s:x-s+4]=branch(loc(x),i.mnemonic,loc(target))
    elif i.mnemonic.startswith('b') and i.op_str.startswith('#'):
        target=int(i.op_str[1:],16)-0x8000000
        assert s<=target<e
 assert n==end-s and len(v)==e-s,(hex(s),n)
 write(t,v)
for pc in (0x22ecc,0x23000,0x2310c,0x23128,0x2321e,0x232a4,0x27574,0x30bb0):
 k=pc-0xc000
 size=6 if pc==0x22ecc else 4
 assert a[k:k+size]==b[k:k+size]
 i=next(cs.disasm(c[k:k+4],pc+0x8000000))
 img[k:k+4]=branch(pc,i.mnemonic,loc(int(i.op_str[1:],16)-0x8000000))
 if size==6:img[k+4:k+6]=c[k+4:k+6]
img[0xe1000:0xe1010]=md5(img[:0xe1000]).digest()
im=bytes(img)
assert len(im)==len(b)
test(im)
assert trace(im,79)==trace(c,79)
build.check(im)
assert im[0xa8000:0xb0000]==b[0xa8000:0xb0000]
assert im[0xb8000:0xe1000]==b[0xb8000:0xe1000]
x5.buf=im
for mode,z in ((4,o),(2,nikon)):
 for request in (0,1):x5.transfer(mode,z,request)
for ident in [0,1,17,79,99]:
 assert trace(im,ident)==trace(c,ident)
assert im[0xe1010:]==b[0xe1010:] and im[0xe1000:0xe1010]==md5(im[:0xe1000]).digest()
x5.export('r42','iT32_V1.18.bin',im,'08f65b3db57d2999ed2ebe3fb8e1347c2bb7703a5c63bd483869a24f36642c44')
