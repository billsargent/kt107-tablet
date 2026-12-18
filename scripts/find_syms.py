import os, glob, sys
from elftools.elf.elffile import ELFFile

base = r'D:/hermes/work/kt107-rom/stock_system'
targets = sys.argv[1:] or ['_ZN7CPQDSFWD1Ev','nvram_ecci_c2k_support','audio_func_swtich_param_custom_default']
found = {t: [] for t in targets}
libs = []
for d in ('lib', 'lib/hw', 'lib/egl', 'vendor/lib', 'bin', 'xbin'):
    libs += glob.glob(os.path.join(base, d, '*'))
print('scan files', len(libs))
for lp in libs:
    try:
        with open(lp, 'rb') as f:
            if f.read(4) != b'\x7fELF':
                continue
        with open(lp, 'rb') as f:
            e = ELFFile(f)
            for secname in ('.dynsym', '.symtab'):
                s = e.get_section_by_name(secname)
                if not s:
                    continue
                names = {sym.name for sym in s.iter_symbols()}
                for t in targets:
                    if t in names and lp not in found[t]:
                        found[t].append(lp)
    except Exception:
        pass
for t, v in found.items():
    print(t, [os.path.relpath(x, base).replace('\\', '/') for x in v])

donor = r'D:/hermes/work/kt107-rom/donor/system_tree'
only = []
for root, dirs, files in os.walk(os.path.join(base, 'lib')):
    for fn in files:
        rel = os.path.relpath(os.path.join(root, fn), base).replace('\\', '/')
        if not os.path.exists(os.path.join(donor, rel)):
            only.append(rel)
print('stock-only under lib*:', len(only))
print('\n'.join(only[:80]))
