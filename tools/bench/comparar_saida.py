"""Compara duas pastas de emissão: DXF por entidades e tabelas (sem handle/owner), PDF sem datas e ID. Uso: comparar_saida.py <a> <b>"""
import sys, os, re, ezdxf, hashlib
a, b = sys.argv[1], sys.argv[2]
def ent(p):
    d = ezdxf.readfile(p)
    return [(e.dxftype(), repr(sorted((k, v) for k, v in e.dxfattribs().items() if k != 'handle' and k != 'owner'), )) for e in d.modelspace()] + \
           [(blk.name, e.dxftype(), repr(sorted((k, v) for k, v in e.dxfattribs().items() if k not in ('handle','owner')))) for blk in d.blocks for e in blk] + \
           [(t.name, repr(sorted((k, v) for k, v in e.dxfattribs().items() if k not in ('handle', 'owner')))
             + (repr(e.pattern_tags.tags) if t.name == 'LTYPE' else ''))
            for t in (d.layers, d.linetypes, d.styles, d.dimstyles) for e in t] + \
           [('$LTSCALE', d.header.get('$LTSCALE'))]
def pdf(p):
    s = open(p, 'rb').read()
    s = re.sub(rb'/(CreationDate|ModDate) \(D:[^)]*\)', b'', s)
    s = re.sub(rb'/ID\s*\[<[^\]]*\]', b'', s)
    return hashlib.sha1(s).hexdigest()
for n in sorted(os.listdir(a)):
    pa, pb = os.path.join(a, n), os.path.join(b, n)
    if n.endswith('.dxf'):
        x, y = ent(pa), ent(pb)
        print(n, 'DXF igual' if x == y else f'DXF DIFERENTE {len(x)} {len(y)}', len(x))
    elif n.endswith('.pdf'):
        print(n, 'PDF igual' if pdf(pa) == pdf(pb) else 'PDF DIFERENTE')
