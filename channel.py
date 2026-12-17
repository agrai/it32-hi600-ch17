from hashlib import sha256,md5
import dual_rf as d
import build_tx250 as base

def build():
    it=base.build()
    # Add CMP/BEQ immediately before the tested TEST handler. Both paths still check D5.
    h=d.HOOK-d.IT_BASE
    s=d.STUB-d.IT_BASE
    assert it[s-4:s]==bytes([255])*4 and it[s:s+2]==bytes.fromhex('0928')
    buf=bytearray(it)
    buf[h:h+4]=d.asm(f'b.w {d.STUB-4}',d.HOOK)
    buf[s-4:s]=d.asm(f'cmp r0,#0x19; beq {d.STUB+4}',d.STUB-4)
    assert buf[s-4:s].hex()=='192801d0'
    buf[0xe1000:0xe1010]=md5(buf[:0xe1000]).digest()
    image=bytes(buf)
    assert len(image)==len(it) and image[:h]==it[:h] and image[h+4:s-4]==it[h+4:s-4]
    assert image[s:0xe1000]==it[s:0xe1000] and image[0xe1010:]==it[0xe1010:]
    original=image
    assert sha256(original).hexdigest()=='335ffa807e43af516fa0706b41f36c525e3ea7820c74f400c700b8c694b1e3c5'
    assert md5(original[:0xe1000]).digest()==original[0xe1000:0xe1010]
    start=d.STUB-24
    h=d.HOOK-d.IT_BASE
    s=start-d.IT_BASE
    assert original[s:s+20]==b'\xff'*20
    assert original[s+20:s+34].hex()=='192801d0092802d10a78d52a01d0'
    assert original[h:h+4]==d.asm(f'b.w {d.STUB-4}',d.HOOK)
    # UI draws the zero-based channel at 0x20000829 plus one.
    # Non-CH17 -> original Godox sender. CH17 -> field-tested shutter v1.
    code=d.asm("""
        movw ip,#0x0829
        movt ip,#0x2000
        ldrb.w ip,[ip]
        cmp.w ip,#16
        nop
        bne 0x807a00a
    """,start)
    assert len(code)==20,code.hex()
    buf=bytearray(original)
    buf[h:h+4]=d.asm(f'b.w {start}',d.HOOK)
    buf[s:s+20]=code
    buf[0xe1000:0xe1010]=md5(buf[:0xe1000]).digest()
    image=bytes(buf)
    assert len(image)==len(original)
    assert image[:h]==original[:h] and image[h+4:s]==original[h+4:s]
    assert image[s+20:0xe1000]==original[s+20:0xe1000] and image[0xe1010:]==original[0xe1010:]
    return image
