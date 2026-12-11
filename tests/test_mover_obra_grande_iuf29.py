"""IU.F29 (fluidez, 11/12/2026): os vizinhos do recorte 3D de uma edição (`encontros.vizinhos`) em vetor, com as caixas
guardadas nos prismas: o mesmo conjunto do laço de antes (escrito aqui como oráculo)."""
from __future__ import annotations

import random

from estructo.geometria import encontros as en
from estructo.geometria.solidos import Prisma


def _vizinhos_antes(prismas, alterados):
    caixas = []
    for q in alterados:
        x0, y0, x1, y1 = en._caixa(q)
        caixas.append(((x0 - 1e-3, y0 - 1e-3, x1 + 1e-3, y1 + 1e-3), q.z0, q.z1, q.elemento_id))
    saida = {c[3] for c in caixas}
    if not caixas:
        return saida
    uniao = (min(c[0][0] for c in caixas), min(c[0][1] for c in caixas),
             max(c[0][2] for c in caixas), max(c[0][3] for c in caixas))
    for p in prismas:
        if p.elemento_id in saida:
            continue
        cp = en._caixa(p)
        if not en._caixas_tocam(uniao, cp):
            continue
        if any(en._caixas_tocam(c, cp) and z0 <= p.z1 + en.TOL_Z and p.z0 <= z1 + en.TOL_Z for c, z0, z1, _ in caixas):
            saida.add(p.elemento_id)
    return saida


def _prisma(rnd, k, grade=False):
    if grade:                               # caixas encostadas exatamente (o caso de fronteira das comparações)
        x, y = rnd.randrange(10) * 1.0, rnd.randrange(10) * 1.0
        w, h = 1.0, 1.0
    else:
        x, y, w, h = rnd.uniform(0, 10), rnd.uniform(0, 10), rnd.uniform(0.1, 2), rnd.uniform(0.1, 2)
    z0 = rnd.choice((0.0, 3.0, 6.0))
    z1 = z0 + rnd.choice((0.12, 3.0, 2.999999))
    el = f"E{rnd.randrange(0, 400)}" if k % 3 else f"E{k}"
    return Prisma(f"{el}:{k}", el, rnd.choice(("Pilar", "Viga", "Laje")), "P", 1,
                  ((x, y), (x + w, y), (x + w, y + h), (x, y + h)), z0=z0, z1=z1)


def test_vizinhos_em_vetor_iguais_ao_laco():
    rnd = random.Random(29)
    for rodada in range(40):
        grade = rodada % 2 == 0
        prismas = [_prisma(rnd, k, grade) for k in range(rnd.randrange(1, 6000 if rodada < 4 else 300))]
        alterados = rnd.sample(prismas, min(len(prismas), rnd.randrange(0, 30)))
        alterados += [_prisma(rnd, 10_000 + j, grade) for j in range(rnd.randrange(0, 4))]
        assert en._vizinhos(prismas, alterados) == _vizinhos_antes(prismas, alterados)


def test_caixa_guardada_no_prisma():
    p = Prisma("A:1", "A", "Viga", "P", 1, ((0.0, 0.0), (2.0, 0.0), (2.0, 1.0)), z0=0.0, z1=1.0)
    assert en._caixa_guardada(p) == en._caixa(p) == (0.0, 0.0, 2.0, 1.0)
    assert en._caixa_guardada(p) is en._caixa_guardada(p)
    assert p == Prisma("A:1", "A", "Viga", "P", 1, ((0.0, 0.0), (2.0, 0.0), (2.0, 1.0)), z0=0.0, z1=1.0)
