"""Offline Q4O file cross-check. No device access."""
import dual_rf as d
from unicorn.arm_const import *
from hashlib import sha256
q=d.load_input('Q4O_V101_20261204.bin','4095de9766feb1cf2efd7c33917e00494e188731d9bff8101b4f0d281832d522')
def tx(q,ch,override=None,n=1,payload=None):
    u=d.machine(q,0x8006000)
    u.mem_map(0x40010000,0x2000)
    d.call(u,0x800f600)
    addr=0x20001b48
    u.mem_write(addr,bytes([0,ch,int(override is not None),ch,0,override or 0]))
    regs={}
    fifo=[]; during={}
    def hook(u,a,size,_):
        r,s,l=[u.reg_read(k) for k in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2)]
        if a==0x800a6b4:regs[r]=s
        elif a==0x800a6fa:regs[r]=bytes(u.mem_read(s,l))
        elif a==0x800a664:during.update(regs);fifo.append(r)
        elif a not in (0x80096ec,0x800a40c):return
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    u.hook_add(d.UC_HOOK_CODE,hook)
    def run(pc,*args):
        for i,arg in enumerate(args):u.reg_write(UC_ARM_REG_R0+i,arg)
        d.call(u,pc)
    # The four constants at 0x0800EB8C, stopping before hardware register readback.
    for pc,arg in [(0x800a1de,1),(0x800a206,0),(0x800a24c,3),(0x800a2bc,0)]:
        run(pc,arg)
    run(0x8009d26)
    if n==1:
        # Replay the firmware's own immediate arguments and call through 0x08008C88.
        d.call(u,0x80064b4,0x80064be)
    else:
        u.mem_write(0x20003000,payload)
        run(0x8009dfe,0x20003000,n)
    return during,bytes(fifo),regs
