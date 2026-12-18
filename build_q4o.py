"""Q4O V101: 250k on normal CH17; padded fire pulse for both receivers."""
from q4o_check import d,sha256
import q4o_check as q4
from pathlib import Path
from compare_hi600 import test
from verify_reverse import machine,build,frame
from build_x5 import hi,export
from build_relay import v4
native=q4.q
base=0x8006000
def make():
 buf=bytearray(native)
 def fill(start,end,data):
    print(hex(start),len(data),end-start)
    assert len(data)<=end-start and len(data)%2==0
    buf[start-base:end-base]=data+b'\x00\xbf'*((end-start-len(data))//2)
 # Copy at most five bytes into the original address cache. Preserve peripheral transfer.
 addr=0x800a36a
 seq=d.asm("""
    push {r3,r4,r5,lr}
    uxtb r2,r1
    mov r1,r0
    movs r3,#0
    ldr r4,cache
 again:
    cmp r3,r2
    bhs finish
    ldrb r5,[r1,r3]
    strb r5,[r4,r3]
    adds r3,#1
    cmp r3,#5
    blo again
 finish:
    movs r0,#16
    bl 0x800a6fa
    pop {r0,r4,r5,pc}
    .align 2
 cache: .word 0x200018e0
 """,addr)
 fill(addr,0x800a390,seq)
 buf[0x4390:0x43a8]=bytes.fromhex('50 a0 d1 aa aa 00 00 00 01 49')+bytes([170])*14
 # Compact the original config initialization to reclaim space.
 a=0x8009d2e
 setup=d.asm("""
    movs r0,#0
    strb r0,[r4,#12]
    movs r0,#1
    strb.w r0,[r4,#45]
    lsls r0,r0,#24
    adds r0,#122
    str r0,[r4,#8]
    ldr r1,channel
    ldrb r0,[r1,#2]
    cmp r0,#0
    ite eq
    ldrbeq r0,[r1,#1]
    ldrbne r0,[r1,#3]
    bl 0x800a788
    strb r0,[r4,#13]
    movs r0,#112
    strb r0,[r4,#15]
    bl 0x800a52e
    pop {r4,pc}
    .align 2
 channel: .word 0x20001b48
 """,a)
 s=a+len(setup)
 tx=d.asm("""
    ldr r2,[pc,#OFFSET]
    ldrb r3,[r2,#2]
    cbnz r3,normal
    ldrb r3,[r2,#1]
    cmp r3,#17
    beq special
 normal:
    b.w 0x800a3a8
 special:
    push {r4,r5,r6,lr}
    ldrb r1,[r6,#14]
    orr r1,r1,#32
    movs r0,#6
    bl 0x800a6b4
    cmp r5,#1
    itt eq
    ldrbeq r0,[r4]
    cmpeq r0,#1
    bne regular
    movs r0,#3
    movs r1,#3
    bl 0x800a6b4
    movs r0,#16
    ldr r1,fire
    movs r2,#5
    bl 0x800a6fa
    ldr r4,fire
    adds r4,#8
    movs r5,#16
 regular:
    mov r0,r4
    mov r1,r5
    bl 0x800a3a8
    movw r0,#600
    bl 0x80096ec
    movs r0,#3
    ldrb r1,[r6,#11]
    bl 0x800a6b4
    movs r0,#6
    ldrb r1,[r6,#14]
    bl 0x800a6b4
    pop {r4,r5,r6,pc}

    .align 2
 fire: .word 0x800a390
 """.replace("OFFSET",str(0x8009f84-((s+4)&~3))),s)
 fill(a,0x8009dc8,setup+tx)
 buf[0x3f5a:0x3f5e]=d.asm(f'bl {s}',0x8009f5a)
 assert len(buf)==len(native)
 return bytes(buf)
def verify():
 candidate=make()
 for ch in range(1,33):
    for n in (1,16):
        for override in (None,0x56):
            payload=frame(40,0)[4:-1]
            a1,f,end1=q4.tx(native,ch,override,n,payload)
            a2,g,end2=q4.tx(candidate,ch,override,n,payload)
            if ch==17 and override is None:
                a1[6]=35
                if n==1:
                    a1[3]=3
                    a1[16]=bytes.fromhex('50a0d1aaaa')
                    f=bytes.fromhex('b00149')+bytes([170])*14
                    end2[16]=end2[16][:3]
            assert end1==end2,(end1,end2)
            assert (a1,f)==(a2,g),(ch,n,a1,a2,f,g)
 print('128 modes passed')
 def air(payload):
    r,f,after=q4.tx(candidate,17,n=len(payload),payload=payload)
    addr=r[16][::-1]
    assert r[3]==len(addr)-2 and r[6]==35
    b=addr+f[1:]
    crc=255
    for a in b:
        crc^=a
        for i in range(8):crc=((crc<<1)^(7 if crc&128 else 0))&255
    return b+bytes([crc])
 for relay in (False,True):
    put,run,feed,regs,sent,calls,u,bus=machine(v4() if relay else build(False))
    run(0x8023128,4,31)
    for value in (30,40,71,72,73,74,30):
        b=air(frame(value,0)[4:-1])
        feed(b[2:])
        assert u.mem_read(0x1000ff20,1)[0]==90-value
    trigger=air(b'\x01')
    print(trigger.hex())
    assert trigger[:7]==bytes.fromhex('aaaad1a0500149')
    assert test(hi,0x160,128,17,trigger[5],2,64,1)[2]==['dispatch']
    feed(trigger[4:])
    assert calls==[0x803121c] and len(sent)==int(relay)
 return candidate

if __name__=='__main__':
    export('q4o','Q4O_V101_20261204.bin',verify(),'c10f1472f2f709d9e47f814a5a749dabc77463c7d327eb8a09a08382b12da82e')
