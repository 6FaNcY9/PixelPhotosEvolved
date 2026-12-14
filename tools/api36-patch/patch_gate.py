"""Patch PPE's exact-API gate (SDK_INT ^ 37, loaded via const/16) to another API level in a dex file."""
import sys, struct, zlib, hashlib
src, dst, old, new = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
b = bytearray(open(src, 'rb').read())
def u32(o): return struct.unpack_from('<I', b, o)[0]
def uleb(o):
    r = s = 0
    while True:
        x = b[o]; o += 1; r |= (x & 0x7f) << s; s += 7
        if x < 0x80: return r, o
def string(i):
    _, o = uleb(u32(u32(0x3c) + 4 * i)); return bytes(b[o:b.index(0, o)]).decode('utf-8', 'replace')
def typ(i): return string(u32(u32(0x44) + 4 * i))
fsz, foff = u32(0x50), u32(0x54)
sdk = [i for i in range(fsz)
       if typ(struct.unpack_from('<H', b, foff + 8 * i)[0]) == 'Landroid/os/Build$VERSION;'
       and string(u32(foff + 8 * i + 4)) == 'SDK_INT']
assert len(sdk) == 1, sdk
idx = sdk[0]
hits = []
# sget vAA, field@SDK_INT = 60 AA BBBB ; the gate then loads const/16 vX, #old = 13 X old16
for o in range(0x70, len(b) - 4, 2):
    if b[o] == 0x60 and struct.unpack_from('<H', b, o + 2)[0] == idx:
        site = [p for p in range(o + 4, o + 0x80, 2)
                if b[p] == 0x13 and struct.unpack_from('<h', b, p + 2)[0] == old]
        if site:
            assert len(site) == 1, [hex(x) for x in site]
            hits.append(site[0])
print('SDK_INT gate sites:', [hex(h) for h in hits])
assert len(hits) == int(sys.argv[5]), 'unexpected site count'
for p in hits: struct.pack_into('<h', b, p + 2, new)
b[12:32] = hashlib.sha1(b[32:]).digest()
b[8:12] = struct.pack('<I', zlib.adler32(bytes(b[12:])) & 0xffffffff)
open(dst, 'wb').write(b)
