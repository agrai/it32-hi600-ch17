from build_power import frame as power_frame, regs as power_regs
from build_groups import d
from unicorn.arm_const import *
B=0x8000000

def relative(v):
    # Distinct opcode, signature and direction. Legacy V4 has no B-group setting here.
    body=bytes.fromhex('d1 a0 91 f7 58 35 42')+bytes([v])+bytes.fromhex('00 01 64 00 ff ff ff ff ff ff ff')
    crc=255
    for x in body:
        crc^=x
        for _ in range(8):crc=((crc<<1)^(7 if crc&128 else 0))&255
    return b'\xaa'+body+bytes([crc])

def receiver(base,step):
    assert step in (1,3)
    site=0x802038c
    stub=0x806d500
    # Validate the whole marker before touching the original packet.
    src=f"""
    push {{r4,lr}}
    ldr r0,packet
    ldrb r1,[r0]
    cmp r1,#0xf7
    bne original
    ldrb r1,[r0,#1]
    cmp r1,#0x58
    bne original
    ldrb r1,[r0,#2]
    cmp r1,#0x35
    bne original
    ldrb r1,[r0,#3]
    cmp r1,#0x42
    bne original
    ldrb r1,[r0,#4]
    cmp r1,#1
    bhi ignore
    ldr r2,radio
    ldrb r3,[r2,#12]
    cmp r3,#17
    bne ignore
    ldrb r3,[r2,#13]
    cmp r3,#1
    bne ignore
    ldrb r3,[r2,#4]
    tst.w r3,#128
    beq ignore
    ldr r2,settings
    ldrb r3,[r2,#20]
    cmp r3,#2
    bne ignore
    ldr r2,[r2]
    cmp r2,#0
    beq ignore
    ldrb r3,[r2,#4]
    cmp r3,#90
    bhi ignore
    cmp r1,#0
    bne minus
    adds r3,#{step}
    cmp r3,#90
    bls set
    movs r3,#90
    b set
minus:
    subs r3,#{step}
    bcs set
    movs r3,#0
set:
    movs r1,#0xb2
    strb r1,[r0]
    movs r1,#2
    strb r1,[r0,#1]
    movs r1,#24
    strb r1,[r0,#2]
    movs r1,#0
    strb r1,[r0,#3]
    strb r3,[r0,#4]
original:
    ldr r0,flag
    b.w 0x8020390
ignore:
    pop {{r4,pc}}
    .align 2
packet: .word 0x20005097
radio: .word 0x200049d0
settings: .word 0x20000930
flag: .word 0x20005c78
    """
    code=d.asm(src,stub)
    image=bytearray(base)
    a=site-0x8010000
    b=stub-0x8010000
    assert image[a:a+4].hex()=='10b5eb48' and image[b:b+len(code)]==bytes([255])*len(code)
    image[a:a+4]=d.asm(f'b.w {stub}',site)
    image[b:b+len(code)]=code
    assert len(image)==len(base)
    return bytes(image)

def check_lamp(hi,step):
    def run(group=1,ch=17,mode=128,role=2):
        u=d.machine(hi,0x8010000)
        d.call(u,0x8010214,0x8010226)
        ptr=0x20058000
        def w(a,v):u.mem_write(a,bytes([v]))
        for a,v in [(0x20000944,role),(0x200049d4,mode),(0x200049dd,group),(0x200049dc,ch),(ptr+0x4b,1),(ptr+0x1f,2),(0x200049aa,1)]:w(a,v)
        u.mem_write(0x20000930,ptr.to_bytes(4,'little'))
        def stop(*_):raise AssertionError('unexpected flash dispatch')
        u.hook_add(d.UC_HOOK_CODE,stop,begin=0x8025174,end=0x8025174)
        def key(v,expected):
            u.mem_write(0x20005097,relative(v)[4:-1])
            d.call(u,0x802038c)
            assert u.mem_read(ptr+4,1)[0]==expected,(v,expected,u.mem_read(ptr+4,1))
        enabled=(group,ch,mode,role)==(1,17,128,2)
        for v in (0,1):
            for value in range(91):
                w(ptr+4,value)
                w(ptr+7,value)
                want=min(90,max(0,value+(-step if v else step))) if enabled else value
                key(v,want)
        if enabled:
            for value in (74,40,63):
                w(ptr+4,value)
                for v in (0,0,1,1):
                    value+=(-step if v else step)
                    key(v,value)
    for g in range(4):run(group=g)
    run(ch=16);run(ch=18);run(mode=0);run(role=0)
    print('1468 relative checks passed')

def add_buttons(image,nik,source,channel,frame,read,write,fifo_fn,strobe,delay_fn,r42=False):
 mode=0x2000014a if nik else 0x20000193
 addr=B+((0x9a00 if r42 else 0x9600) if nik else 0x9200)
 site=B+(0x78a6 if nik else 0x6dc2)
 # Preserve TX GPIO state until both packets have been transmitted.
 prefix=f"""
 ldr r0,channel
 ldrb r0,[r0]
 cmp r0,#16
 bne skip
 ldr r0,mode
 ldrb r0,[r0]
 cmp r0,#1
 bne skip
 ldr r0,frame
 ldrb r1,[r0]
 cmp r1,#0xa9
 bne skip
 ldrb r1,[r0,#1]
 cmp r1,#10
 bne skip
 ldrb r1,[r0,#2]
 cmp r1,#0xc2
 bne skip
 ldrb r1,[r0,#3]
 cmp r1,#1
 bhi skip
 movs r3,#21
 muls r3,r1
 b begin
skip:
 str r4,[r5,#24]
 pop {{r4,r5,r6,pc}}
begin:
 """
 body=source.split('begin:')[1].split('channel:')[0]
 body=body.replace('push {r4,r5,r6,r7}', 'push {r4,r5,r6,r7}').replace('sub sp,#16','sub sp,#24\n str r3,[sp,#16]').replace('add sp,#16','add sp,#24').replace('mov r0,r4\n movs r1,#6','ldr r0,[sp,#16]\n adds r0,r0,r4\n movs r1,#21')
 src=prefix+body+f"""
channel: .word {channel}
frame: .word {frame}
mode: .word {mode}
settings:
"""
 blob=d.asm(src,addr)+bytes(x for kv in power_regs.items() for x in kv)+relative(0)+relative(1)
 i=addr-B-0x2000
 j=site-B-0x2000
 assert image[i:i+len(blob)]==bytes([255])*len(blob)
 assert image[j:j+4]==d.asm('str r4,[r5,#24]; pop {r4,r5,r6,pc}',site)
 image[i:i+len(blob)]=blob
 image[j:j+4]=d.asm(f'bl {addr}',site)
 def check(ch,m,raw,direction,repeat=False):
    u=d.machine(bytes(image),B+0x2000)
    u.mem_map(0x48000000,0x1000)
    u.reg_write(UC_ARM_REG_SP,int.from_bytes(image[:4],'little'))
    u.mem_write(channel,bytes([ch-1]))
    u.mem_write(mode,bytes([m]))

    initial={k:(k*13+ch)&255 for k in power_regs}
    regs=initial.copy()
    sent=[]; fifo=[]
    def trace(u,a,n,_):
        r=u.reg_read(UC_ARM_REG_R0)
        if a==B+read:u.reg_write(UC_ARM_REG_R0,regs[r])
        elif a==B+write:regs[r]=u.reg_read(UC_ARM_REG_R1)
        elif a==B+fifo_fn:fifo.append(bytes(u.mem_read(r,u.reg_read(UC_ARM_REG_R1))))
        elif a==B+strobe:
            if r==53:sent.append((regs.copy(),fifo.pop()))
        elif a not in (B+delay_fn,B+(0x8320 if nik else 0x7f08)):return
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    u.hook_add(d.UC_HOOK_CODE,trace)
    for v in ([0,0,1,1]*3 if repeat else [direction]):
        sent.clear()
        entry=((0x28bc,0x75b4) if nik else (0x282c,0x6aec))[v]
        d.call(u,B+entry)
        expect=[(initial,bytes([169,10,177,m])),(initial,bytes([169,10,194,v]))]
        if ch==17 and m==1:
            raw=min(90,max(0,(40 if raw==-1 else raw)+(3 if v==0 else -3)))
            expect.append((power_regs,relative(v)))
        assert sent==expect,(sent,expect)
        assert regs==initial
        assert u.reg_read(UC_ARM_REG_SP)==int.from_bytes(image[:4],'little')
 for v in (0,1):
    for ch in range(1,33):
        for m in (0,1,2):check(ch,m,39,v)
 check(17,1,-1,0,True)
 print('relative button tests passed',nik,len(blob))
