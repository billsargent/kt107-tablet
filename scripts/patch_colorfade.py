#!/usr/bin/env python3
"""patch_colorfade.py <in_services.jar> <out_services.jar>
DEX-patch com.android.server.display.ColorFade.prepare(Context,int)Z -> return false
so screen-off uses the no-animation fallback (the stock Mali EGL stack crashes in
eglMakeCurrent from ColorFade)."""
import struct, sys, zlib, hashlib, zipfile

def uleb(b, o):
    r = 0; s = 0
    while True:
        x = b[o]; o += 1
        r |= (x & 0x7f) << s
        if not (x & 0x80): return r, o
        s += 7

def mstr(b, o):
    n, o = uleb(b, o)
    return o

def sdata(b, off):
    n, o = uleb(b, off)
    e = b.index(0, o)
    return b[o:e].decode('utf-8', 'replace')

def patch_dex(d):
    d = bytearray(d)
    assert d[:4] == b'dex\n', 'not dex'
    str_sz, str_off = struct.unpack_from('<II', d, 56)
    typ_sz, typ_off = struct.unpack_from('<II', d, 64)
    pro_sz, pro_off = struct.unpack_from('<II', d, 72)
    meth_sz, meth_off = struct.unpack_from('<II', d, 88)
    cls_sz, cls_off = struct.unpack_from('<II', d, 96)

    def string(i):
        (o,) = struct.unpack_from('<I', d, str_off + 4 * i)
        return sdata(d, o)
    def type_name(i):
        (s,) = struct.unpack_from('<I', d, typ_off + 4 * i)
        return string(s)
    def method(i):
        c, p, n = struct.unpack_from('<HHI', d, meth_off + 8 * i)
        return type_name(c), string(n), p

    target = 'Lcom/android/server/display/ColorFade;'
    found = {}
    for ci in range(cls_sz):
        base = cls_off + 32 * ci
        cidx, acc, sup, ifs, src, ann, cdo, sv = struct.unpack_from('<8I', d, base)
        if type_name(cidx) != target or cdo == 0:
            continue
        o = cdo
        sf, o = uleb(d, o); inf, o = uleb(d, o); dm, o = uleb(d, o); vm, o = uleb(d, o)
        for _ in range(sf + inf):
            _, o = uleb(d, o); _, o = uleb(d, o)
        midx = 0
        for sect, cnt in ((0, dm), (1, vm)):
            midx = 0
            for _ in range(cnt):
                diff, o = uleb(d, o)
                midx += diff
                accf, o = uleb(d, o)
                coff, o = uleb(d, o)
                cls, nm, pidx = method(midx)
                if nm == 'prepare':
                    found[pidx] = coff
        break
    assert found, 'ColorFade class/method not found'
    print('methods named prepare at code offsets:', found)
    for pidx, coff in found.items():
        # descriptor of proto pidx: params
        shorty, ret, params_off = struct.unpack_from('<III', d, pro_off + 12 * pidx)
        params = []
        if params_off:
            (psz,) = struct.unpack_from('<I', d, params_off)
            for k in range(psz):
                (t,) = struct.unpack_from('<H', d, params_off + 4 + 2 * k)
                params.append(type_name(t))
        desc = '(' + ''.join(params) + ')' + type_name(ret)
        print('  proto', desc, 'code_off', hex(coff))
        if desc == '(Landroid/content/Context;I)Z':
            regs, ins, outs, tries, dbg, nins = struct.unpack_from('<HHHHII', d, coff)
            print('  code: regs=%d ins=%d outs=%d tries=%d insns=%d' % (regs, ins, outs, tries, nins))
            io = coff + 16
            if nins < 2: raise SystemExit('insns too small')
            struct.pack_into('<H', d, io, 0x0012)      # const/4 v0, 0
            struct.pack_into('<H', d, io + 2, 0x000f)  # return v0
            for k in range(2, nins):
                struct.pack_into('<H', d, io + 2 * k, 0x0000)  # nop
            # fix header checksum & signature
            d[12:32] = hashlib.sha1(bytes(d[32:])).digest()
            struct.pack_into('<I', d, 8, zlib.adler32(bytes(d[12:])) & 0xffffffff)
            print('  patched OK')
    return bytes(d)

src, dst = sys.argv[1], sys.argv[2]
zin = zipfile.ZipFile(src)
zout = zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED)
for it in zin.infolist():
    data = zin.read(it.filename)
    if it.filename == 'classes.dex':
        data = patch_dex(data)
    zout.writestr(it, data)
zout.close()
print('wrote', dst)
