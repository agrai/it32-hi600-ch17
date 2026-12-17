"""Build matched iT32 and Hi600 four-group firmware in local directories only."""
from hashlib import sha256,md5

import itertools
import dual_rf as d
import build_power as power
import build_tx250 as tx
import compare_hi600 as rx
from power_check import lamp,hi_check
if not __debug__: raise RuntimeError('Assertions required')
assert sha256(lamp).hexdigest()=='58f3366d28c62f33434742e4a80b645da3536b066368831b34499be6cdc3c559'
assert sha256(power.build()).hexdigest()=='e4b05bc24149004e476fa2210982fdd5db6572aec8f867ad51e35cbad0ed08d9'
def short(mask):
    body=bytes([0xd1,0xa0,0x50,0xe0|mask])
    crc=255
    for x in body:
        crc^=x
        for _ in range(8):
            crc=((crc<<1)^(7 if crc&128 else 0))&255
    return b'\xaa'+body+bytes([crc])
def make_tx():
    b=bytearray(power.build(groups=True))
    site=0x807a05c
    stub=0x807a340
    # Choose one of 16 constant 6-byte frames. Preserve original timing and FIFO length.
    code=d.asm("""
        bl 0x803e484
        movw r1,#0xc9
        movt r1,#0x2000
        ldrb r2,[r1]
        movs r0,#0
        cmp r2,#1
        bhi ready
        movw r1,#0xafa
        movt r1,#0x2000
        add r1,r2
        movs r3,#4
    next:
        subs r3,#1
        lsls r0,r0,#1
        ldrb r2,[r1,r3]
        cmp r2,#1
        it eq
        addeq r0,#1
        cmp r3,#0
        bne next
    ready:
        adr r4,frames
        movs r5,#6
        mla r4,r5,r0,r4
        b.w 0x807a060
        .align 2
    frames:
    """,stub)+b''.join(short(i) for i in range(16))
    a=site-d.IT_BASE
    s=stub-d.IT_BASE
    assert stub+len(code)<=0x807a508 and b[s:s+len(code)]==b'\xff'*len(code)
    assert b[a:a+4]==d.asm('bl 0x803e484',site)
    b[a:a+4]=d.asm(f'b.w {stub}',site)
    b[s:s+len(code)]=code
    b[0xe1000:0xe1010]=md5(b[:0xe1000]).digest()
    assert len(b)==921640 and b[0xe1010:]==d.it[0xe1010:]
    return bytes(b)
def make_rx():
    b=bytearray(lamp)
    site=0x80214d6
    stub=0x806d400
    # Intercept only CH17 custom short frames. Unselected packets return before
    # native dispatch and before insertion into the later command queue.
    code=d.asm("""
        cmp r0,#1
        bne original
        ldrb r2,[r1]
        lsrs r3,r2,#4
        cmp r3,#14
        bne original
        movw r3,#0x49d0
        movt r3,#0x2000
        ldrb.w ip,[r3,#12]
        cmp.w ip,#17
        bne original
        ldrb.w ip,[r3,#4]
        tst.w ip,#128
        beq original
        ldrb r3,[r3,#13]
        cmp r3,#4
        bhs ignore
        lsrs r2,r3
        tst.w r2,#1
        beq ignore
        strb r0,[r1]
    original:
        b.w 0x80133f0
    ignore:
        bx lr
    """,stub)
    a=site-rx.B
    s=stub-rx.B
    assert b[a:a+4]==d.asm('bl 0x80133f0',site)
    assert b[s:s+len(code)]==b'\xff'*len(code) and len(code)<=128
    b[a:a+4]=d.asm(f'bl {stub}',site)
    b[s:s+len(code)]=code
    assert len(b)==705420 and b[:a]==lamp[:a] and b[a+4:s]==lamp[a+4:s] and b[s+len(code):]==lamp[s+len(code):]
    return bytes(b)
def check(it,hi,*,mixed=False):
    for mask in range(16):
        for mount,cmd,other in itertools.product(range(2),(9,25),(0,2)):
            groups=[1 if mask>>i&1 else other for i in range(4)]
            packet=tx.verify(it,cmd,0,0,converted=(9,25),channel_index=16,group_modes=groups,mount=mount,expected_frame=short(mask),mixed=mixed)[-1][1][1:]
            assert packet==short(mask)
        for g in range(16):
            regs,spi,calls=rx.test(hi,0x160,128,17,packet[4],2,64,g)
            assert calls==(['dispatch'] if mask>>g&1 else []),(mask,g,calls)
            assert regs[6]==39 and spi==[97,0]
    print('16 masks, 2 mounts, TEST and shutter, RX groups 0..15 passed',flush=True)
    for g in range(4):
        for raw in range(101):
            for mount in (0,1):
                sent=power.verify(it,raw,mount=mount,group=g,groups=True,entry=0x8022dbc)
            data=sent[-1][1][5:-1]
            v=max(0,90-raw)
            for dst in (range(4) if raw==30 else (g,)):
                changed,trace=hi_check(data,dst,hi)
                want=v if g==dst else 25
                assert changed==bytes([want,0,0,want]).hex() and '0x8025174' not in trace
            if raw==30:
                _,spi,calls=rx.test(hi,0x160,128,17,data,2,66,g)
                assert spi==[97]+[0]*16 and not calls
        for m in (0,2): power.verify(it,group=g,mode=m,groups=True)
        power.verify(it,raw=255,group=g,groups=True)
    print('808 power transmissions, lamp group isolation and long-frame handling passed',flush=True)
    for ch in range(1,33):
        if ch!=17:
            for cmd in (9,25):tx.verify(it,cmd,0,0,converted=(),channel_index=ch-1)
            power.verify(it,ch=ch,groups=True)
        for cmd in (1,0,0xef):
            if ch==17 and cmd==0xef:continue
            args=(0x160,128,ch,cmd,2,64)
            assert rx.test(hi,*args)==rx.test(lamp,*args)
    for g in (4,5):power.verify(it,group=g,groups=True)
    print('Legacy and non-CH17 tests passed',flush=True)
