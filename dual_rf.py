"""Offline only. Run with standard Python assertions enabled."""
if not __debug__:
    raise RuntimeError("Run without -O")
from pathlib import Path
import hashlib
ROOT=Path(__file__).resolve().parent
from unicorn import *
from unicorn.arm_const import *

def load_input(name, digest):
    path=ROOT/'inputs'/name
    if not path.is_file():
        raise SystemExit(f"Missing inputs/{name}. See README.md for supported firmware.")
    data=path.read_bytes()
    actual=hashlib.sha256(data).hexdigest()
    if actual!=digest:
        raise SystemExit(f"Wrong SHA256 for {name}: {actual}. Expected {digest}.")
    return data

def machine(data,base):
    u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
    u.mem_map(0x8000000,0x100000)
    u.mem_write(base,data)
    u.mem_map(0x20000000,0x60000)
    u.reg_write(UC_ARM_REG_SP,0x2005df58)
    return u
def call(u,start,end=0x8004000):
    u.reg_write(UC_ARM_REG_LR,end|1)
    u.emu_start(start|1,end,count=200000)
    assert u.reg_read(UC_ARM_REG_PC)==end
from keystone import Ks,KS_ARCH_ARM,KS_MODE_THUMB
def asm(code,addr):
    return bytes(Ks(KS_ARCH_ARM,KS_MODE_THUMB).asm(code,addr)[0])
# Keep the original channel bounds check and the special CH0 path.
def hi_patch():
    start=0x8023384
    code=asm("""
        mov r2,r0
        ldr r3,[pc,#0x1f8]
        ldrb r0,[r3,#2]
        adds r0,r0,r2
        strb r0,[r3,#2]
        ldrb r0,[r3,#7]
        adds r0,r0,r2
        strb r0,[r3,#7]
        cmp r2,#17
        bne keep
        movs r0,#0x27
        strb r0,[r1,#2]
    keep:
        mov r0,r2
    """,start)
    return code+b'\x00\xbf'*((0x80233a6-start-len(code))//2)
IT_BASE=0x800c000
STUB=0x807a000
HOOK=0x802310c
it=load_input("iT32_V1.18.bin","3a1f360d00064bb645ec6fee0e6b09741e436c1cc6f065c816b680e39d41673a")
hi=load_input("Hi600_V1.0.1_202611161450.bin","4c8cad2a388b1bc2b4ab868717656af77ccffa2dc0f53bfa62c93a240b397820")
FRAME=bytes.fromhex('aa d1 a0 50 01 49')
SET={6:6,7:0,8:0,10:0,12:0,13:0x5e,14:0x9d,15:0x8a,
     16:0x1d,17:0x3b,18:0x10,19:0x22,21:0x65,23:0,24:8}
def tx_patch():
    code="""
        cmp r0,#9
        bne normal
        ldrb r2,[r1]
        cmp r2,#0xd5
        beq test
    normal:
        b.w 0x8030d40
    test:
        push {r4,r5,r6,r7,lr}
        sub sp,#20
        mov r7,sp
        bl 0x808b62a
        movs r0,#0x36
        bl strobe
        movs r0,#0x3b
        bl strobe
        adr r4,params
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
        movs r5,#6
    fifo:
        ldrb r0,[r4],#1
        bl 0x803e484
        subs r5,#1
        bne fifo
        bl release
        movs r0,#0x35
        bl strobe
        movw r0,#1000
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
        add sp,#20
        pop.w {r4,r5,r6,r7,lr}
        b.w 0x8022430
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
    """
    payload=asm(code,STUB)+bytes(x for pair in SET.items() for x in pair)+FRAME
    assert it[STUB-IT_BASE:STUB-IT_BASE+len(payload)]==b'\xff'*len(payload)
    assert it[HOOK-IT_BASE:HOOK-IT_BASE+4]==bytes.fromhex('0df018be')
    return payload
