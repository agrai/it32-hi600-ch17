from verify_reverse import *
def v3():
    # Only the accepted Q4 short packet enters this stub. Restore PB0 before dispatch.
    im=bytearray(build(True))
    pc=0x807bc40
    tail=pc+2+4+2+4*4
    assert im[tail-B:tail-B+2]==d.asm('pop {r4,pc}',tail)
    code=d.asm("""
        movw r1,#0x418
        movt r1,#0x4002
        movs r0,#1
        str r0,[r1]
        nop
        nop
        nop
        nop
        nop
        pop {r4,pc}
    """,tail)
    assert im[tail-B+2:tail-B+len(code)]==b'\xff'*(len(code)-2)
    im[tail-B:tail-B+len(code)]=code
    im[0xe1000:0xe1010]=md5(im[:0xe1000]).digest()
    assert im[0xa0000:0xe1000]==base[0xa0000:0xe1000]
    assert im[0xe1010:]==base[0xe1010:]
    return bytes(im)
def test(img):
    verify(img,True)
    put,run,feed,regs,sent,calls,u,bus=machine(img)
    ev=[]
    def order(u,a,n,_):
        if a==0x803121c:ev.append('local')
        if a==0x8030d40:ev.append('relay')
    def pin(u,access,a,size,v,_):
        if a==0x40020418:ev.append(v)
    u.hook_add(d.UC_HOOK_CODE,order)
    u.hook_add(d.UC_HOOK_MEM_WRITE,pin)
    run(0x8023128,4,31)
    for i in range(50):
        ev.clear()
        feed(frame(i+30,0)[3:])
        assert not ev
        feed(bytes.fromhex('500149')+bytes([170])*14+bytes([92]))
        assert ev==['relay',65536,65536,1,'local'],ev
        assert bus[-2:]==[[58],[52]],bus[-3:]
        assert u.mem_read(0x1000ff20,1)[0]==60-i
        assert sent[-1][1]==bytes.fromhex('7fd519')
    assert len(sent)==len(calls)==50
    put(0x20000829,16)
    run(0x8023128,4,16)
    ev.clear()
    feed(bytes.fromhex('d5190000'))
    assert ev==['local'],ev
    print('50 ordered cycles and native CH17 passed')

from verify_reverse import *
def v4():
    old=v3()
    assert sha256(old).hexdigest()=='901ca2aaccc3007c357ec1f3fe1e3fb24fc4de702fb1863067d7976ac60971e1'
    img=bytearray(old)
    def patch(a,code,expected=None):
        data=d.asm(code,a)
        assert img[a-B:a-B+len(data)]==(d.asm(expected,a) if expected else b'\xff'*len(data)),hex(a)
        img[a-B:a-B+len(data)]=data
    # Separate relay-only config. Native ID and mode transition paths remain intact.
    patch(0x807bc42,'bl 0x807bc80','bl 0x807ba80')
    patch(0x807bc80,"""
        push {r4,lr}
        movs r0,#0x36
        bl 0x807a0c0
        movs r0,#6
        movs r1,#4
        bl 0x803e3c4
        movs r0,#18
        movs r1,#0x73
        bl 0x803e3c4
        movs r0,#21
        movs r1,#0
        bl 0x803e3c4
        movw r0,#0x82b
        movt r0,#0x2000
        ldrb r0,[r0]
        movw r1,#0xc368
        adds r0,#1
        nop.w
        lsrs r1,r4,#8
        movs r0,#4
        bl 0x803e3c4
        uxtb r1,r4
        movs r0,#5
        bl 0x803e3c4
        pop {r4,pc}
    """)
    assert img[0x807bcb0-B:0x807bcb4-B]==d.asm('nop.w',0x807bcb0)
    img[0x807bcb0-B:0x807bcb4-B]=old[0x802ead0-B:0x802ead4-B] # udiv r4,r1,r0
    # Start RX calibration before local dispatch. Keep the whole wait after local.
    patch(0x807bc54,'bl 0x807bcd0','bl 0x807a0ae')
    patch(0x807bcd0,'movs r0,#0x33; b.w 0x807a0c0')
    patch(0x8023000,'b.w 0x807bce0','strb r5,[r7]; cpsie i')
    patch(0x807bce0,"""
        strb r5,[r7]
        cpsie i
        ldrb r0,[r4,#1]
        cmp r0,#31
        bne done
        ldrb r0,[r4]
        cmp r0,#4
        bne done
        movw r0,#1000
        bl 0x8036c28
    done:
        b.w 0x8023004
    """)
    img[0xe1000:0xe1010]=md5(img[:0xe1000]).digest()
    assert len(img)==len(old) and img[0xa0000:0xe1000]==old[0xa0000:0xe1000] and img[0xe1010:]==old[0xe1010:]
    return bytes(img)
def trace(img,ident):
    put,run,feed,regs,sent,calls,u,bus=machine(img)
    put(0x2000082b,ident)
    run(0x8023128,4,31)
    bus.clear()
    events=[]
    def watch(u,a,n,_):
        if a==0x8036c28:events.append(u.reg_read(UC_ARM_REG_R0))
        if a==0x803121c:events.append('local')
        if a==0x8030d40:events.append('relay')
    u.hook_add(d.UC_HOOK_CODE,watch)
    feed(bytes.fromhex('500149')+bytes([170])*14+b'\x5c')
    return bus,sent,events
if __name__=='__main__':
    im=v4()
    test(im)
    old=v3()
    for ident in (0,1,2,17,79,99,100,255):
        a,b,c=trace(old,ident)
        x,y,z=trace(im,ident)
        assert a[7]==[51] and a[:7]+a[8:]==x and b==y
        assert c==[20,1000,20,1000,'relay',500,1000,'local',1,1],c
        assert z==[20,1000,'relay',500,'local',1000,1,1],z
    print(c,z)

    from build_x5 import export
    export('relay4','iT32_V1.18.bin',im,'58160886e18a345ef056696b59b23216e929977b3b4346bff7a3fbdef267d46e')
