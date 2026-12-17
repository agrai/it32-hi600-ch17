"""Ordinary iT32 manual power packets for V3 (A) and V4 (A-D)."""
from string import Template
from hashlib import sha256,md5
import dual_rf as d
import build_tx250 as base
from unicorn.arm_const import *
from power_check import hi_check
if not __debug__:raise RuntimeError('Enable assertions')
import channel
src=channel.build()
assert sha256(src).hexdigest()=='1e4bc94f705295a93b247470b0d6b77d4cb9f127d8436f709526fba26181c1a1'
hook=0x8030bb0
stub=0x807a120
regs={**d.SET,6:21}
def frame(v,group=0):
    body=bytes.fromhex('d1 a0 91')+bytes([0xb1+group,2,24,0,v])+bytes.fromhex('00 01 64 00 ff ff ff ff ff ff ff')
    crc=255
    for x in body:
        crc^=x
        for i in range(8):
            crc=((crc<<1)^(7 if crc&128 else 0))&255
    return b'\xaa'+body+bytes([crc])
def build(groups=False):
    assembly=Template("""
        push {r0,r1,r2,r3,r4,r5,r6,r7,r8,lr}
        movw r1,#0x828
        movt r1,#0x2000
        ldrb r0,[r1,#1]
        cmp r0,#16
        bne skip
        ldrb r0,[r1]
        cmp r0,#3
        bne skip
        movw r1,#0xfc80
        movt r1,#0x1000
        ldrb r0,[r1]
        cmp r0,#0xa9
        bne skip
        ldrb r0,[r1,#1]
        $decode_group
        ldrb r0,[r1,#2]
        cmp r0,#0xbc
        bne skip
        ldrb r3,[r1,#3]
        cmp r3,#100
        bhi skip
        movw r1,#0xc9
        movt r1,#0x2000
        ldrb r2,[r1]
        cmp r2,#1
        bhi skip
        $offset_slot
        movw r1,#0xafa
        movt r1,#0x2000
        ldrb r0,[r1,r2]
        cmp r0,#1
        bne skip
        movw r1,#0xff20
        movt r1,#0x1000
        ldrb r0,[r1,r2]
        cmp r0,r3
        bne skip
        cmp r3,#90
        it hi
        movhi r3,#90
        rsb.w r8,r3,#90
        b send
    skip:
        pop.w {r0,r1,r2,r3,r4,r5,r6,r7,r8,lr}
        b.w 0x808e014
    send:
        sub sp,#40
        mov r7,sp
        $save_group
        adr r4,params
        add.w r1,r4,#30
        movs r2,#0
    copy:
        ldrb r0,[r1,r2]
        strb r0,[r7,r2]
        adds r2,#1
        cmp r2,#20
        blo copy
        strb.w r8,[r7,#8]
        adds r1,#20
        ldrb.w r0,[r1,r8]
        $finish_packet
        movs r0,#0x36
        bl strobe
        movs r0,#0x3b
        bl strobe
        adds r7,#24
        movs r5,#0
    save:
        ldrb r6,[r4],#1
        bl 0x803e508
        adds r0,r6,#128
        bl 0x803e484
        bl 0x803e3f8
        strb r0,[r7,r5]
        bl release
        mov r0,r6
        ldrb r1,[r4],#1
        bl 0x803e3c4
        adds r5,#1
        cmp r5,#15
        blo save
        bl calibrate
        bl 0x803e508
        movs r0,#0x7f
        bl 0x803e484
        mov r4,sp
        movs r5,#21
    fifo:
        ldrb r0,[r4],#1
        bl 0x803e484
        subs r5,#1
        bne fifo
        bl release
        movs r0,#0x35
        bl strobe
        movw r0,#1200
        bl 0x8036c28
        movs r0,#0x36
        bl strobe
        movs r0,#0x3b
        bl strobe
        adr r4,params
        movs r5,#0
    restore:
        ldrb r0,[r4],#2
        ldrb r1,[r7,r5]
        bl 0x803e3c4
        adds r5,#1
        cmp r5,#15
        blo restore
        bl calibrate
        add sp,#40
        b skip
    calibrate:
        push {r4,lr}
        movs r0,#0x33
        bl strobe
        movw r0,#1000
        bl 0x8036c28
        pop {r4,pc}
    strobe:
        push {r4,lr}
        mov r4,r0
        bl 0x803e508
        mov r0,r4
        bl 0x803e484
        pop.w {r4,lr}
    release:
        movw r0,#0x0800
        movt r0,#0x4002
        mov.w r1,#0x8000
        b.w 0x803d982
        .align 2
    params:
    """).substitute(
        decode_group='''subs r0,#10
        cmp r0,#3
        bhi skip
        mov r4,r0''' if groups else 'cmp r0,#10; bne skip',
        offset_slot='add r2,r4' if groups else '',
        save_group='strb r4,[r7,#21]' if groups else '',
        finish_packet='''ldrb r2,[r7,#21]
        adds r1,#91
        ldrb r3,[r1,r2]
        eors r0,r3
        strb r0,[r7,#20]
        adds r2,#0xb1
        strb r2,[r7,#4]''' if groups else 'strb r0,[r7,#20]',
    )
    code=d.asm(assembly,stub)
    code+=bytes(v for pair in regs.items() for v in pair)+frame(0)[:-1]+bytes(frame(i)[-1] for i in range(91))
    if groups:
        # CRC8 is affine on equal-length packets. Adjust byte B1 to B1..B4.
        code+=bytes(frame(0,g)[-1]^frame(0)[-1] for g in range(4))
        assert stub+len(code)<=0x807a340
    a=hook-d.IT_BASE
    b=stub-d.IT_BASE
    assert src[a:a+4]==d.asm('b.w 0x808e014',hook) and src[b:b+len(code)]==b'\xff'*len(code)
    assert stub+len(code)<=0x807a508
    buf=bytearray(src)
    buf[a:a+4]=d.asm(f'b.w {stub}',hook)
    buf[b:b+len(code)]=code
    buf[0xe1000:0xe1010]=md5(buf[:0xe1000]).digest()
    assert buf[0xe1010:]==src[0xe1010:] and len(buf)==len(src)
    return bytes(buf)
def verify(img,raw=30,ch=17,mount=0,group=0,mode=1,cmd=188,role=3,entry=0x808e0c8,groups=False):
    u=d.machine(img,d.IT_BASE)
    u.mem_map(0x10000000,0x10000)
    u.mem_map(0x40020000,0x2000)
    u.reg_write(UC_ARM_REG_SP,0x2001fff0)
    u.mem_write(0x20000828,bytes([role,ch-1]))
    u.mem_write(0x200000c9,bytes([mount]))
    u.mem_write(0x20000afa+mount+group,bytes([mode]))
    u.mem_write(0x1000ff20+mount+group,bytes([raw]))
    for k,v in enumerate([mount+group,cmd,raw]):u.reg_write(UC_ARM_REG_R0+k,v)
    init={k:(k*9+raw)%256 for k in regs}
    rf=init.copy()
    bus=[];sent=[];end=[]
    def h(u,a,n,_):
        r=u.reg_read(UC_ARM_REG_R0)
        if a==0x803e508:bus.append([])
        elif a==0x803e484:bus[-1].append(r&255)
        elif a==0x803e3f8:u.reg_write(UC_ARM_REG_R0,rf[bus[-1][0]&127])
        elif a==0x803d982:
            if r==0x40020800 and u.reg_read(UC_ARM_REG_R1)==0x8000:
                msg=bus[-1]
                if msg[0] in regs:rf[msg[0]]=msg[1]
                if msg==[53]:sent.append((rf.copy(),bytes(bus[-2])))
            return
        elif a==0x808e014:end.append(a);return
        elif a not in (0x8036c28,0x80533fc):return
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    u.hook_add(d.UC_HOOK_CODE,h)
    try:d.call(u,entry)
    except Exception:
        print(hex(u.reg_read(UC_ARM_REG_PC)),sent,bus[-2:]);raise
    expected=[(init,bytes([127,169,10+group,cmd,raw]))]
    if role==3 and ch==17 and group in range(4 if groups else 1) and mode==1 and cmd==188 and raw<=100:
        expected.append((regs,b'\x7f'+frame(max(0,90-raw),group)))
    assert sent==expected,(raw,sent,expected)
    assert len(end)==1 and rf==init and u.reg_read(UC_ARM_REG_SP)==0x2001fff0
    return sent
