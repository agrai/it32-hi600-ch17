from reverse_q4 import *
def machine(img):
 u=d.machine(img,B)
 for a,n in [(0x10000000,0x10000),(0x40000000,0x30000),(0xe000e000,4096)]:u.mem_map(a,n)
 def put(a,v):u.mem_write(a,bytes([v]))
 for a,v in [(0x828,4),(0x829,31),(0x82a,10),(0x82b,79),(0xb3b,0),(0xbc,4),(0xa23,1),(0xb87,4),(0xa4,4),(0xb44,1),(0xaf9,1)]:put(0x20000000+a,v)
 put(0x1000ff20,50)
 u.mem_write(0x20000b42,(495).to_bytes(2,'little'))
 fifo=[];bus=[];sent=[];calls=[]
 regs={18:115,4:2,5:113,6:4,21:0}
 def hook(u,a,n,_):
    r=u.reg_read(UC_ARM_REG_R0)
    if a==0x803e508:bus.append([])
    elif a==0x803e484:bus[-1].append(r&255)
    elif a==0x803e3f8:
        k=bus[-1][0]
        u.reg_write(UC_ARM_REG_R0,fifo.pop(0) if k==255 else regs[k&127])
    elif a==0x803d982:
        if r==0x40020800 and u.reg_read(UC_ARM_REG_R1)==0x8000:
            m=bus[-1]
            if len(m)==2 and m[0]<48:regs[m[0]]=m[1]
            if m==[53]:sent.append((regs.copy(),bytes(bus[-2])))
        return
    elif a in (0x803121c,0x8025174):calls.append(a)
    elif a not in (0x8036c28,0x8018874,0x802a1d4,0x80533fc,0x803da38,0x803b9c4,0x803b9b8):return
    u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
 u.hook_add(d.UC_HOOK_CODE,hook)
 def run(pc,*args):
    for i,v in enumerate(args):u.reg_write(UC_ARM_REG_R0+i,v)
    try:d.call(u,pc)
    except Exception:
        print(hex(u.reg_read(UC_ARM_REG_PC)),bus[-4:],fifo);raise
    assert u.reg_read(UC_ARM_REG_SP)==0x2005df58
 def feed(packet):
    assert not fifo
    fifo[:]=packet
    run(0x8022e94)
    assert not fifo
 return put,run,feed,regs,sent,calls,u,bus

def verify(img,relay):
 put,run,feed,regs,sent,calls,u,bus=machine(img)
 def config(ch,role=4):
    put(0x20000828,role)
    put(0x20000829,ch-1)
    run(0x8023128,role,ch-1)
 def check_rx():
    assert all(regs[k]==v for k,v in {4:209,5:160,6:18,13:94,14:157,15:138,18:18,21:101}.items()),regs
 config(32);check_rx()
 for ch in (17,27,1,31):
    config(ch)
    assert all(regs[k]==v for k,v in {4:2,5:113,6:4,18:115,21:0}.items()),regs
    config(32);check_rx()
 config(17,3)
 assert regs[18]==115 and regs[5]==113
 config(32);check_rx()
 def power():return u.mem_read(0x1000ff20,1)[0]
 for v in range(91):
    feed(frame(v,0)[3:])
    assert power()==90-v,(power(),v)
 before=power()
 for g in (1,2,3):feed(frame(35,g)[3:])
 for i in range(144):
    b=bytearray(frame(35,0)[3:]);b[i//8]^=1<<(i%8);feed(b)
 assert power()==before
 good=bytes.fromhex('500149')+bytes(15)
 for i in range(24):
    bad=bytearray(good);bad[i//8]^=1<<(i%8);feed(bad)
 assert not calls and not sent
 for mode in (0,2):
    put(0x20000af9,mode);feed(good)
 put(0x20000af9,1);put(0x200000a5,128);feed(good)
 put(0x200000a5,0)
 assert not calls and not sent
 feed(good)
 assert calls==[0x803121c],calls
 assert len(sent)==int(relay)
 if relay:
    r,f=sent[0]
    assert f==bytes.fromhex('7fd519') and r[18]==115 and r[4]==2 and r[5]==113
    assert bytes(r[k] for k in (13,14,15))==bytes(base[0x80620a2-B+16+32*j] for j in range(3))
 check_rx()
 print('passed',relay,regs,flush=True)
