"""Rebuild an APK with one dex replaced: stored entries, 4-byte aligned (4096 for .so), old v1 signature dropped."""
import sys, zipfile
src, dex_name, dex_path, dst = sys.argv[1:5]
zin = zipfile.ZipFile(src)
with open(dst, 'wb') as f, zipfile.ZipFile(f, 'w', zipfile.ZIP_STORED) as zout:
    for i in zin.infolist():
        n = i.filename
        if n in ('META-INF/MANIFEST.MF',) or (n.startswith('META-INF/') and n.rsplit('.', 1)[-1] in ('SF', 'RSA', 'EC', 'DSA')):
            continue
        data = open(dex_path, 'rb').read() if n == dex_name else zin.read(n)
        zi = zipfile.ZipInfo(n, date_time=(1980, 1, 1, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_STORED
        align = 4096 if n.endswith('.so') else 4
        hdr = f.tell() + 30 + len(n.encode())
        pad = (-hdr) % align
        zi.extra = b'\x00' * pad if pad == 0 or pad >= 4 else b'\x00' * (pad + align)
        if pad and pad < 4:
            zi.extra = b'\x00' * (pad + align)
        zout.writestr(zi, data)
print('ok', dst)
