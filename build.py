"""Build ordinary iT32 V5 from the verified V4 pair, offline only."""

from itertools import product
from hashlib import md5, sha256
import build_groups as v4
from build_groups import d, tx, short

out=d.ROOT/'dist'

def build():
    old=v4.make_tx()
    assert len(old)==921640 and sha256(old).hexdigest()=='5770bff06e66fd0f0a44e9907ddb8b8413f21e402d5ce1d84460c79146241db7'

    image=bytearray(old)
    site,stub=0x807a00e,0x807a400
    # Enter only on CH17 D5 09/19. Run stock D5 before changing radio settings.
    prologue='push {r4,r5,r6,r7,lr}\nsub sp,#20'
    code=d.asm(f"""
        push.w {{r0,r1,r2,r3,ip,lr}}
        bl 0x8030d40
        pop.w {{r0,r1,r2,r3,ip,lr}}
        {prologue}
        b.w {site+4}
    """,stub)
    a,b=site-d.IT_BASE,stub-d.IT_BASE
    assert old[a:a+4]==d.asm(prologue,site)
    assert stub+len(code)<=0x807a508 and old[b:b+len(code)]==b'\xff'*len(code)
    image[a:a+4]=d.asm(f'b.w {stub}',site)
    image[b:b+len(code)]=code
    image[0xe1000:0xe1010]=md5(image[:0xe1000]).digest()
    assert len(image)==len(old) and image[0xe1010:]==old[0xe1010:]
    return bytes(image)

def check(it):
    hi=v4.make_rx()
    calls=[0x800f84e,0x800f8ce,0x8010084,0x8010582,0x8010654,0x8010852,0x80108fe,0x801125c,0x80112dc,0x8011a5e,0x8011f62,0x80120d2,0x8013ab8,0x8013ac2,0x8013be4,0x8013c1a,0x8013cf8,0x8014106,0x80141c2,0x8016b94,0x8018196,0x801823a,0x8030430]
    assert len(calls)==23
    for call in calls:
        off=call-d.IT_BASE
        start=call-4 if it[off-4:off]==bytes.fromhex('4ff01900') else call-2
        cmd=it[off-2]
        assert cmd in (9,25)
        for mode,speed,block,mount in product((0,3),(0,1),(True,False),(0,1)):
            tx.verify(it,cmd,mode,speed,converted=(9,25),entry=start,end=call+4,blocked=block,
                      channel_index=16,mount=mount,group_modes=[1,1,2,0],expected_frame=short(3),mixed=True)
    print('368 call-site checks passed')
    for modes in product(range(3),repeat=4):
        mask=sum((m==1)<<g for g,m in enumerate(modes))
        for mount,cmd in product((0,1),(9,25)):
            tx.verify(it,cmd,0,0,converted=(9,25),channel_index=16,mount=mount,group_modes=modes,expected_frame=short(mask),mixed=True)
    for cmd in range(256):
        if cmd not in (9,25):
            tx.verify(it,cmd,0,0,converted=(),channel_index=16)
    print('324 group combinations and 254 unrelated commands passed')
    v4.check(it,hi,mixed=True)


    return hi

if __name__=="__main__":
    image=build()
    hi=check(image)
    pair=[
        (tx.name,image,"75437b1d168ac92ac632a27d821278082447eb21000f483139fac4157b72012b"),
        ("Hi600_V1.0.1_202611161450.bin",hi,"bb18eddd7c309ef64c65c9525f9ec6bacb5c7969ef6c7de17c69df4bd195adfb"),
    ]
    for name,data,digest in pair:
        assert sha256(data).hexdigest()==digest,name
    out.mkdir(exist_ok=True)
    for name,data,digest in pair:
        file=out/name
        if file.exists() and file.read_bytes()!=data:
            raise SystemExit(f"Refusing to overwrite {file}")
    for name,data,digest in pair:
        file=out/name
        if not file.exists():
            with file.open('xb') as f: f.write(data)
        assert file.read_bytes()==data
        print(digest, "dist/"+name)
