from dual_rf import *
offset=0x134e4
lamp=hi[:offset]+hi_patch()+hi[offset+34:]
def hi_check(data,group=0,image=lamp):
    u=machine(image,0x8010000)
    call(u,0x8010214,0x8010226)
    settings=0x20058000
    def byte(addr,v):u.mem_write(addr,bytes([v]))
    byte(0x20000944,2)
    byte(0x200049d4,128)
    byte(0x200049dd,group)
    u.mem_write(0x20000930,settings.to_bytes(4,'little'))
    byte(settings+0x4b,1)
    byte(settings+0x1f,2)
    byte(settings+4,25)
    byte(settings+7,25)
    byte(0x200049aa,1)
    u.mem_write(0x20005097,data)
    trace=[]
    def h(u,a,n,_):
        if a in (0x8020cf4,0x80213b4,0x8025174) or u.mem_read(a,2)[1]==0xb5:trace.append(hex(a))
    u.hook_add(UC_HOOK_CODE,h)
    try:call(u,0x802038c)
    except Exception:
        print(trace[-10:],hex(u.reg_read(UC_ARM_REG_PC)))
        raise
    return u.mem_read(settings+4,4).hex(),trace
