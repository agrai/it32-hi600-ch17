"""Offline Q4O CH17 -> ordinary iT32 RX CH32 experiment. No USB writes."""
import dual_rf as d
from hashlib import sha256,md5
from pathlib import Path
from build_power import frame
from unicorn.arm_const import *
if not __debug__: raise RuntimeError('use assertions')
from build_x5 import buf
base=bytes(buf)
assert sha256(base).hexdigest()=='93fe17be9aeb6862145a29f1c1fabfc2ece1337ca7ab9ae6954f927b32e34df0'
B=d.IT_BASE
def build(relay=False):
 im=bytearray(base)
 def patch(pc,raw,expected=None):
    i=pc-B
    assert im[i:i+len(raw)]==(bytes.fromhex(expected) if expected else b'\xff'*len(raw)),hex(pc)
    im[i:i+len(raw)]=raw
 def branch(pc,target,expected,op='bl'):
    code=d.asm(f'{op} {target}',pc)
    assert len(code)==4
    patch(pc,code,expected)
 # Reserve RX CH32 as explicit alternate input. All other modes keep the native path.
 start=0x807b950
 init=d.asm("""
    push {r4,r5,r6,lr}
    mov r4,r0
    mov r5,r1
    bl 0x803e508
    movs r0,#0x92
    bl 0x803e484
    bl 0x803e3f8
    mov r6,r0
    bl 0x807a0d2
    cmp r6,#0x12
    bne done
    movs r0,#0x36
    bl 0x807a0c0
    bl 0x807ba80
    done:
    mov r0,r4
    mov r1,r5
    pop.w {r4,r5,r6,lr}
    push {r4,r5,r6,lr}
    movw r5,#0x800
    movt r5,#0x4002
    b.w 0x802312c
 """,start)
 patch(start,init)
 branch(0x8023128,start,'70b5634d','b.w')
 # Reconfigure radio only when entering the selected receiver channel.
 patch(0x807b9a0,d.asm("""
    cmp r0,#31
    beq special
    b.w 0x802ea48
 special:
    b.w 0x807ba00
 """,0x807b9a0))
 branch(0x802321e,0x807b9a0,d.asm('bl 0x802ea48',0x802321e).hex())
 patch(0x807b9b0,d.asm("""
    movw r1,#0x829
    movt r1,#0x2000
    ldrb r1,[r1]
    cmp r1,#31
    ite eq
    moveq r1,#18
    movne r1,#4
    movs r0,#6
    b.w 0x803e3c4
 """,0x807b9b0))
 branch(0x80232a4,0x807b9b0,d.asm('bl 0x803e3c4',0x80232a4).hex())
 # A change of Godox ID while in Q4 RX must leave the D1 A0 sync intact.
 patch(0x807b9d0,d.asm("""
    movw r1,#0x828
    movt r1,#0x2000
    ldrh r1,[r1]
    movw r2,#0x1f04
    cmp r1,r2
    beq keep
    b.w 0x802eac8
 keep:
    bx lr
 """,0x807b9d0))
 branch(0x8027574,0x807b9d0,d.asm('bl 0x802eac8',0x8027574).hex())
 def table(pc,settings,tail):
    source=f"""
        push {{r4,r5,r6,lr}}
        movs r0,#0x36
        bl 0x807a0c0
        adr r4,params
        movs r5,#{len(settings)}
    again:
        ldrb r0,[r4],#1
        ldrb r1,[r4],#1
        bl 0x803e3c4
        subs r5,#1
        bne again
        {tail}
        pop {{r4,r5,r6,pc}}
        .align 2
    params:
    """
    data=d.asm(source,pc)+bytes(v for p in settings.items() for v in p)
    assert len(data)<=128
    patch(pc,data)
 table(0x807ba00,{4:209,5:160,6:18,13:94,14:157,15:138,18:0x12,21:0x65},'')
 table(0x807ba80,{6:4,18:0x73,21:0},'''
        movw r0,#0x82b
        movt r0,#0x2000
        ldrb r0,[r0]
        bl 0x802eac8
 ''')
 irq=0x807bb00
 extra='bl 0x807bc40' if relay else ''
 asm=f"""
    add.w r6,r4,#0x3b
    ldrb r0,[r4,#1]
    cmp r0,#31
    beq custom
    movw r0,#0xb87
    movt r0,#0x2000
    b.w 0x8022ed2
 custom:
    sub sp,#24
    mov r10,sp
    bl 0x803e508
    movs r0,#255
    bl 0x803e484
    movs r5,#0
 read:
    bl 0x803e3f8
    strb r0,[r10,r5]
    adds r5,#1
    cmp r5,#18
    blo read
    bl 0x807a0d2
    movs r5,#0
    ldrb r0,[r10]
    cmp r0,#0x50
    bne power
    ldrb r0,[r10,#1]
    cmp r0,#1
    bne drop
    ldrb r0,[r10,#2]
    cmp r0,#0x49
    bne drop
    movw r0,#0xaf9
    movt r0,#0x2000
    ldrb r0,[r0]
    and r0,r0,#3
    cmp r0,#1
    bne drop
    ldrb r0,[r8,#1]
    tst r0,#128
    bne drop
    movs r0,#0xd5
    strb r0,[r6]
    movs r0,#0x19
    strb r0,[r6,#1]
    strh r5,[r6,#2]
    {extra}
    b dispatch
 power:
    cmp r0,#0x91
    bne drop
    ldrb r0,[r10,#1]
    cmp r0,#0xb1
    bne drop
    ldrb r0,[r10,#2]
    and r0,r0,#3
    cmp r0,#2
    bne drop
    movs r1,#17
    movs r2,#0
 next:
    ldrb r0,[r10,r2]
    eors r1,r0
    movs r3,#8
 bitloop:
    lsls r1,r1,#1
    tst r1,#256
    it ne
    eorne r1,r1,#7
    uxtb r1,r1
    subs r3,#1
    bne bitloop
    adds r2,#1
    cmp r2,#17
    blo next
    ldrb r0,[r10,#17]
    cmp r0,r1
    bne drop
    ldrb r0,[r10,#5]
    cmp r0,#90
    bhi drop
    movw r1,#0xaf9
    movt r1,#0x2000
    ldrb r1,[r1]
    and r1,r1,#3
    cmp r1,#1
    bne drop
    rsb r0,r0,#90
    strb r0,[r6,#3]
    movs r0,#0xbc
    strb r0,[r6,#2]
    ldrb r0,[r4,#2]
    strb r0,[r6,#1]
    movs r0,#0xa9
    strb r0,[r6]
 dispatch:
    add sp,#24
    b.w 0x8022f16
 drop:
    add sp,#24
    b.w 0x8023072
 """
 code=d.asm(asm,irq)
 assert len(code)<=320
 patch(irq,code)
 patch(0x8022ecc,d.asm(f'b.w {irq}; nop',0x8022ecc),'7e4804f13b06')
 if relay:
    patch(0x807bc40,d.asm("""
        push {r4,lr}
        bl 0x807ba80
        movs r0,#16
        bl 0x802ea48
        bl 0x8030d40
        bl 0x807ba00
        bl 0x807a0ae
        pop {r4,pc}
    """,0x807bc40))
 im[0xe1000:0xe1010]=md5(im[:0xe1000]).digest()
 assert len(im)==len(base) and im[0xa0000:0xe1000]==base[0xa0000:0xe1000] and im[0xe1010:]==base[0xe1010:]
 return bytes(im)
