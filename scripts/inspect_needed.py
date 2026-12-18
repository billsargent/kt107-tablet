import os, sys
from elftools.elf.elffile import ELFFile

def needed(path):
    with open(path, 'rb') as f:
        e = ELFFile(f)
        out = []
        for s in e.iter_sections():
            if s.header['sh_type'] == 'SHT_DYNAMIC':
                for t in s.iter_tags():
                    if t.entry.d_tag == 'DT_NEEDED':
                        out.append(t.needed)
        return out

def exports(path, want):
    res = []
    try:
        with open(path, 'rb') as f:
            e = ELFFile(f)
            s = e.get_section_by_name('.dynsym')
            if not s:
                return res
            for sym in s.iter_symbols():
                if sym.name in want and sym['st_info']['type'] != 'STT_SECTION' and sym['st_value'] != 0:
                    res.append((sym.name, hex(sym['st_value']), sym['st_info']['type']))
    except Exception:
        pass
    return res

base = r'D:/hermes/work/kt107-rom'
stock = base + '/stock_system'
donor = base + '/donor/system_tree'
for rel in sys.argv[1:]:
    p = os.path.join(stock, rel)
    print('==', rel, 'NEEDED:', needed(p))
want = set()
for rel in sys.argv[1:]:
    with open(os.path.join(stock, rel), 'rb') as f:
        e = ELFFile(f)
        s = e.get_section_by_name('.dynsym')
        for sym in s.iter_symbols():
            if sym.name.startswith('_Z') or 'nvram' in sym.name or 'audio_func' in sym.name:
                pass
targets = ['_ZN7CPQDSFWD1Ev', 'nvram_ecci_c2k_support', 'audio_func_swtich_param_custom_default']
for tree, name in ((stock, 'stock'), (donor, 'donor')):
    for root, dirs, files in os.walk(os.path.join(tree, 'lib')):
        for fn in files:
            if not fn.endswith('.so'):
                continue
            r = exports(os.path.join(root, fn), set(targets))
            if r:
                print(name, os.path.relpath(os.path.join(root, fn), tree), r)
