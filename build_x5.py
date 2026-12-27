"""Local V5 based X5O/X5N experimental builder. Does not access hardware."""
from build_groups import d,short,rx,make_rx
from unicorn.arm_const import *
from hashlib import sha256,md5
from pathlib import Path
if not __debug__: raise RuntimeError("assertions required")
data=__import__('build').build()
assert sha256(data).hexdigest()=='75437b1d168ac92ac632a27d821278082447eb21000f483139fac4157b72012b'
B=0x8000000
packet=short(2)
def patch(nik, data=data, *, r42=False):
 off=0xa0000 if nik else 0xb0000
 z=data[off:off+32768]
 if nik:
    if not r42: assert sha256(z).hexdigest()=='398b690963f09bd4f668ab0fa32afcf1f7d0fdf10501036925a5531896181419'
    channel,frame,entry,test_pc,shot_pc=0x2000013c,0x20000189,0x5c44,0x2f68,0x2c94
    read,write,fifo_fn,strobe,delay_fn=0x8928,0x89b2,0x89a4,0x8a70,0x8758
    hook,stub=B+0x794e,B+(0x9800 if r42 else 0x9400)
 else:
    if not r42: assert sha256(z).hexdigest()=='39974ef7f121315102a4d0a2f8627a63db1889c32682555518db90eae987847c'
    channel,frame,entry,test_pc,shot_pc=0x20000184,0x200001d9,0x5c78,0x30ea,0x2df4
    read,write,fifo_fn,strobe,delay_fn=0x846c,0x84f6,0x84e8,0x85b4,0x829a
    hook,stub=B+0x6df6,B+0x9000
 a=hook-B-0x2000
 b=stub-B-0x2000
 assert z[a:a+4]==d.asm('str r4,[r5,#24]; pop {r4,r5,r6,pc}',hook)
 source=""" movs r6,#0
check:
 ldr r0,channel
 ldrb r0,[r0]
 cmp r0,#16
 bne finish
 cmp r6,#1
 beq begin
 ldr r0,frame
 ldrb r1,[r0]
 cmp r1,#0xd5
 bne finish
 ldrb r1,[r0,#1]
 cmp r1,#9
 beq begin
 cmp r1,#25
 bne finish
begin:
 push {r4,r5,r6,r7}
 sub sp,#16
 mov r7,sp
 movs r0,#54
 bl 0x80085b4
 movs r0,#59
 bl 0x80085b4
 adr r4,settings
 movs r5,#0
save:
 ldrb r6,[r4]
 mov r0,r6
 bl 0x800846c
 strb r0,[r7,r5]
 ldrb r1,[r4,#1]
 mov r0,r6
 bl 0x80084f6
 adds r4,#2
 adds r5,#1
 cmp r5,#15
 blo save
 bl calibrate
 mov r0,r4
 movs r1,#6
 bl 0x80084e8
 movs r0,#53
 bl 0x80085b4
 bl wait
 movs r0,#54
 bl 0x80085b4
 movs r0,#59
 bl 0x80085b4
 adr r4,settings
 movs r5,#0
restore:
 ldrb r0,[r4]
 ldrb r1,[r7,r5]
 bl 0x80084f6
 adds r4,#2
 adds r5,#1
 cmp r5,#15
 blo restore
 bl calibrate
 add sp,#16
 pop {r4,r5,r6,r7}
finish:
 str r4,[r5,#24]
 pop {r4,r5,r6,pc}
calibrate:
 push {r4,lr}
 movs r0,#51
 bl 0x80085b4
 bl wait
 pop {r4,pc}
wait:
 push {r4,lr}
 movs r0,#125
 lsls r0,r0,#3
 bl 0x800829a
 pop {r4,pc}
 .align 2
channel: .word 0x20000184
frame: .word 0x200001d9
settings:
"""
 for old,new in zip([0x20000184,0x200001d9,0x800846c,0x80084f6,0x80084e8,0x80085b4,0x800829a],
                    [channel,frame,B+read,B+write,B+fifo_fn,B+strobe,B+delay_fn]):
    source=source.replace(hex(old),hex(new))
 code=d.asm(source,stub)+bytes(x for pair in d.SET.items() for x in pair)+packet
 assert z[b:b+len(code)]==b'\xff'*len(code)
 image=bytearray(z)
 image[a:a+4]=d.asm(f'bl {stub}',hook)
 image[b:b+len(code)]=code
 if nik:
    offset=0x7900 if r42 else 0x7500
    fast=B+0x2000+offset
    extra=d.asm(f"""
        ldr r1,flag
        movs r0,#0
        strb r0,[r1]
        movs r6,#1
        b {stub+2}
        .align 2
        flag: .word 0x2000013e
    """,fast)
    assert z[0x58da:0x58de].hex()=='ac610249'
    assert image[offset:offset+len(extra)]==b'\xff'*len(extra)
    image[0x58da:0x58de]=d.asm(f'bl {fast}',B+0x78da)
    image[offset:offset+len(extra)]=extra
 from x5relative import add_buttons
 add_buttons(image,nik,source,channel,frame,read,write,fifo_fn,strobe,delay_fn,r42=r42)
 def probe(ch,cmd,fast=False):
  u=d.machine(bytes(image),B+0x2000)
  u.mem_map(0x48000000,0x1000)
  u.mem_write(hook,d.asm(f'bl {stub}',hook))
  u.mem_write(stub,code)
  u.mem_write(channel,bytes([ch-1]))
  u.reg_write(UC_ARM_REG_R0,cmd)
  initial={a:(a*13+ch)&255 for a in d.SET}
  regs=initial.copy()
  sent=[]; fifo=[]; delay=[]
  def trace(u,a,n,_):
     r=u.reg_read(UC_ARM_REG_R0)
     if a==B+read:u.reg_write(UC_ARM_REG_R0,regs[r])
     elif a==B+write:regs[r]=u.reg_read(UC_ARM_REG_R1)
     elif a==B+fifo_fn:fifo.append(bytes(u.mem_read(r,u.reg_read(UC_ARM_REG_R1))))
     elif a==B+strobe:
         if r==53:sent.append((regs.copy(),fifo.pop()))
     elif a==B+delay_fn:delay.append(r)
     else:return
     u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
  u.hook_add(d.UC_HOOK_CODE,trace)
  start,end={9:(test_pc,test_pc+6),25:(shot_pc,shot_pc+6)}.get(cmd,(entry,0x1000))
  if fast:
     start,end=0x2c86,0x2c9a
     u.mem_write(0x2000013e,b'\x64')
     fifo.append(b'\xd5')
     initial[6]=1
     regs[6]=1
  d.call(u,B+start,B+end)
  active=ch==17 and cmd in (9,25)
  if fast:
     assert not u.mem_read(0x2000013e,1)[0]
     assert sent.pop(0)==(initial.copy(),b'\xd5')
     initial[6]=4
     assert sent==[(d.SET,packet)]*active
  else:assert sent==[(initial,bytes([213,cmd]))]+([(d.SET,packet)] if active else []),sent
  assert regs==initial and delay==[320 if fast else 500]+[1000]*3*active
  assert u.reg_read(UC_ARM_REG_SP)==0x2005df58 and int.from_bytes(u.mem_read(0x48000818,4),'little')==8192
 for ch in range(1,33):
  if nik:probe(ch,25,True)
  for cmd in (9,25):probe(ch,cmd)
 for cmd in range(256):
  if cmd not in (9,25):probe(17,cmd)

 assert len(image)==32768
 print('X5N' if nik else 'X5O','TX passed',hex(sum(image)))
 return bytes(image)
o=patch(False)
n=patch(True)
from x5relative import receiver,check_lamp,relative
hi=receiver(make_rx(),3)
check_lamp(hi,3)
for v in (0,1):
 reg,spi,calls=rx.test(hi,0x160,128,17,relative(v)[4:-1],2,66,1)
 assert spi==[97]+[0]*16 and not calls

for g in range(16):
 assert rx.test(hi,0x160,128,17,packet[4],2,64,g)[2]==(['dispatch'] if g==1 else [])
buf=bytearray(data)
buf[0xa0000:0xa8000]=n
buf[0xb0000:0xb8000]=o
buf[0xe1000:0xe1010]=md5(buf[:0xe1000]).digest()
assert len(buf)==len(data)
for a,b in [(0,0xa0000),(0xa8000,0xb0000),(0xb8000,0xe1000),(0xe1010,len(data))]:
 assert buf[a:b]==data[a:b]
def transfer(mode,expected,update):
 u=d.machine(bytes(buf),B+0xc000)
 u.mem_map(0x40023000,4096)
 u.mem_write(0x200000bc,bytes([mode]))
 u.mem_write(0x20000a53,b'\x01')
 u.mem_write(0x20000b6c,b'\x7b')
 u.mem_write(0x20000a4c,b'\x01')
 u.mem_write(0x2000160c,(0x20012000).to_bytes(4,'little'))
 packets=[]
 def transport(u,a,size,_):
    if a==B+0x29f38:
        m=bytes(u.mem_read(u.reg_read(UC_ARM_REG_R0),u.reg_read(UC_ARM_REG_R1)))
        packets.append(m)
        if m[0]==0xc8:
            assert m[1:]==sum(expected).to_bytes(4,'little')+b'\x00\x80',m
            u.mem_write(0x20000a4e,bytes([update]))
        elif m[0]==0xc5:u.mem_write(0x20000a4d,b'\x01')
        u.mem_write(0x20000a4f,b'\x00')
        u.reg_write(UC_ARM_REG_R0,0)
    u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
 for a in [0x29f38,0x36bb8,0x36c28,0x3ec74,0x5348c]:
    u.hook_add(d.UC_HOOK_CODE,transport,begin=B+a,end=B+a)
 u.emu_start(B+0x3e715,B+(0x3ebb0 if update else 0x3ec4a),count=1600000)
 print('mount',mode,'request',update,'pc',hex(u.reg_read(UC_ARM_REG_PC)),'messages',len(packets))
 blocks=[m for m in packets if m[0]==0xc0]
 if not update:
    assert not blocks and u.reg_read(UC_ARM_REG_PC)==B+0x3ec4a
    return
 assert u.reg_read(UC_ARM_REG_PC)==B+0x3ebb0
 assert len(blocks)==512
 for i,m in enumerate(blocks):
    assert len(m)==70 and int.from_bytes(m[1:3],'little')==i and m[3]==64
    assert m[4:68]==expected[i*64:i*64+64]
    assert int.from_bytes(m[68:],'little')==1+sum(m[:68])
 sums=[int.from_bytes(m[1:],'little') for m in packets if m[0]==0xc1]
 assert sums==[sum(expected[i:i+1024]) for i in range(0,len(expected),1024)]
for mount,img in [(4,o),(2,n)]:
 for update in (0,1):transfer(mount,img,update)
from build_power import frame as power_frame
from power_check import hi_check
for v in range(91):
 for g in (0,1,2,3):
    got,trace=hi_check(power_frame(v,1)[4:-1],g,hi)
    want=v if g==1 else 25
    assert got==bytes([want,0,0,want]).hex() and '0x8025174' not in trace
print('364 Hi600 checks passed')

def export(folder, name, image, digest):
    assert sha256(image).hexdigest()==digest
    out=d.ROOT/'dist'/folder
    out.mkdir(parents=True,exist_ok=True)
    path=out/name
    if not path.exists():
        with path.open('xb') as f: f.write(image)
    if path.read_bytes()!=image:
        raise SystemExit(f'Refusing to overwrite {path}')
    print(digest,folder,name)

if __name__=='__main__':
    export('x5','iT32_V1.18.bin',buf,'93fe17be9aeb6862145a29f1c1fabfc2ece1337ca7ab9ae6954f927b32e34df0')
    export('x5','Hi600_V1.0.1_202611161450.bin',hi,'f8fdefb76c6c3e789f0b973d295ddf5f72354abda59b50d3125a2468130451b9')
