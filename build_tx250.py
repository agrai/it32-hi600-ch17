"""Build the ordinary iT32 Test7 V1.18 TEST-only experimental image."""
import dual_rf as d
from dual_rf import (ROOT, it, IT_BASE, STUB, HOOK, FRAME, SET, hashlib,
                     UC_ARM_REG_SP, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_LR,
                     UC_ARM_REG_PC, UC_ARM_REG_R4, UC_ARM_REG_R11)
if not __debug__:
    raise RuntimeError("Assertions required")
name='iT32_V1.18.bin'

def build():
    assert len(it)==921640 and it[0xe1000:0xe1010]==hashlib.md5(it[:0xe1000]).digest()
    code=d.tx_patch()
    branch=d.asm(f'b.w {STUB}',HOOK)
    assert len(branch)==4 and STUB+len(code)<=0x807a508
    buf=bytearray(it)
    buf[HOOK-IT_BASE:HOOK-IT_BASE+4]=branch
    buf[STUB-IT_BASE:STUB-IT_BASE+len(code)]=code
    buf[0xe1000:0xe1010]=hashlib.md5(buf[:0xe1000]).digest()
    return bytes(buf)

def verify(image,cmd,mode,speed,*,converted=(9,),entry=0x808e0a8,end=0x8010000,blocked=False,channel_index=0,group_modes=None,mount=0,expected_frame=FRAME,mixed=False):
    u=d.machine(image,IT_BASE)
    u.mem_map(0x10000000,0x10000)
    u.mem_map(0x40020000,0x2000)
    u.mem_write(0x200000bb,bytes([speed,mode]))
    u.mem_write(0x20000829,bytes([channel_index]))
    if group_modes is not None:
        u.mem_write(0x200000c9,bytes([mount]))
        u.mem_write(0x20000afa+mount,bytes(group_modes))
    if blocked:
        u.mem_write(0x200000a5,b'\x80')
    u.reg_write(UC_ARM_REG_SP,0x2001fff0)
    saved={r:0x44550000+r for r in range(UC_ARM_REG_R4,UC_ARM_REG_R11+1)}
    for r,v in saved.items(): u.reg_write(r,v)
    u.reg_write(UC_ARM_REG_R0,cmd)
    bus=[]
    delays=[]
    initial={k:(k*13+mode+speed*111)&255 for k in SET}
    regs=initial.copy()
    sent=[]
    def observe(u,a,size,_):
        r=u.reg_read(UC_ARM_REG_R0)
        if a==0x803e508:bus.append([])
        elif a==0x803e484:bus[-1].append(r&255)
        elif a==0x803e3f8:u.reg_write(UC_ARM_REG_R0,regs[bus[-1][0]&127])
        elif a==0x803d982:
            if r==0x40020800 and u.reg_read(UC_ARM_REG_R1)==0x8000:
                m=bus[-1]
                if m[0] in SET:regs[m[0]]=m[1]
                if m==[0x35]:sent.append((regs.copy(),bytes(bus[-2])))
            return
        elif a==0x8036c28:delays.append(r)
        elif a!=0x80533fc:return
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    u.hook_add(d.UC_HOOK_CODE,observe)
    d.call(u,entry,end)
    assert u.reg_read(UC_ARM_REG_SP)==0x2001fff0
    assert all(u.reg_read(r)==v for r,v in saved.items())
    assert regs==initial
    assert u.mem_read(0x20000829,1)==bytes([channel_index])
    if blocked:
        assert not bus
    elif cmd in converted:
        native=[]
        wait=[]
        if mixed:
            assert bus[:3]==[[127,213,cmd],[53],[59]],bus
            native=[(initial,bytes([127,213,cmd]))]
            first=11 if speed else 36
            wait=[first,500-first] if mode==3 else [500]
        assert sent==native+[(SET,b'\x7f'+expected_frame)],sent
        assert delays==wait+[1000]*3,delays
        assert [m[0] for m in bus if m[0] in range(0x30,0x40)]==([53,59] if mixed else [])+[54,59,51,53,54,59,51]
    else:
        assert bus==[[127,213,cmd],[53],[59]],bus
    return sent
