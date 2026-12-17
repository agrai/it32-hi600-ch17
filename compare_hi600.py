"""Offline comparison of the two official Hi600 V1.0.1 images. No device I/O."""
import dual_rf as d
from unicorn.arm_const import *
from hashlib import sha256
from pathlib import Path
B=0x8010000
def test(image,delta,mode,ch,cmd,role,status,group=0):
    u=d.machine(image,B)
    d.call(u,0x8010214,0x8010226)
    shift=12 if delta else 0
    u.mem_write(0x200049c8+shift,bytes([mode,0]))
    u.mem_write(0x200049d0+shift,bytes([ch]))
    u.mem_write(0x200049d1+shift,bytes([group]))
    u.mem_write(0x20000938+shift,bytes([role]))
    u.mem_write(0x20000924+shift,(0x20058000).to_bytes(4,'little'))
    regs={}
    spi=[]
    calls=[]
    def hook(u,a,n,_):
        r,s,l=(u.reg_read(k) for k in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2))
        if a==0x801f8d6+delta:regs[r-32]=s
        elif a==0x801f8fe+delta:regs[r-32]=bytes(u.mem_read(s,l))
        elif a==0x801f8b0+delta:
            assert r==7
            u.reg_write(UC_ARM_REG_R0,status)
        elif a==0x802364a+delta:
            spi.append(r)
            payload=cmd if isinstance(cmd,bytes) else bytes([cmd])
            u.reg_write(UC_ARM_REG_R0,payload[len(spi)-2] if 2<=len(spi)<=len(payload)+1 else 0)
        elif a==(0x8025174 if delta else 0x8024ffc):calls.append('dispatch')
        elif a!=0x8022244+delta:return
        u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
    u.hook_add(d.UC_HOOK_CODE,hook)
    d.call(u,0x80231cc+delta)
    spi.clear()
    if mode==128:d.call(u,0x8021308+delta)
    return regs,spi,calls
