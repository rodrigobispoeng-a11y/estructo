"""PG.64 (24/12/2026): `combinacoes.acoes_na_fundacao` soma só as reações e as barras que chegam aos nós dos blocos.
Oráculo: a conta de antes, com `combinar` (o pórtico inteiro somado a cada combinação), bit a bit."""

from test_andamento_global import _caso

from estructo.analitico import combinacoes as cm
from estructo.aplicacoes import pilares_do_modelo as pm


def _de_antes(snap, resultados, combs):
    bases, bloco = cm._nos_das_bases(snap)
    eixos = {k: v for r in resultados.values() for k, v in r.eixos.items()}
    saida = {}
    for c in combs:
        comb = cm.combinar(resultados, c)
        r = dict(comb.reacoes)
        for no in bloco.values():
            r[no] = _elo(snap, comb.esforcos, eixos, no, dict(c.parcelas))
        saida[c.nome] = {p: (r[no][2], *(-r[no][k] for k in (0, 1, 3, 4, 5)))
                         for p, no in sorted({**bases, **bloco}.items())}
    return saida


def _elo(snap, esforcos, eixos, no, fatores):
    """O equilíbrio do nó varrendo todas as barras e cargas nodais do pórtico, na ordem dele."""
    nd = snap.no(no)
    f = [0.0] * 6
    for b in snap.barras:
        if b.tipo == "elo_rigido" or no not in (b.no_i, b.no_j) or b.id not in esforcos:
            continue
        lado = "i" if b.no_i == no else "j"
        e = esforcos[b.id][:6] if lado == "i" else esforcos[b.id][6:]
        fg, mg = cm._global(e[:3], eixos[b.id]), cm._global(e[3:6], eixos[b.id])
        x, y, z = (p - n for p, n in zip(cm._ponta(snap, b, lado), (nd.x, nd.y, nd.z)))
        m = (mg[0] + y * fg[2] - z * fg[1], mg[1] + z * fg[0] - x * fg[2], mg[2] + x * fg[1] - y * fg[0])
        for k in range(3):
            f[k] += fg[k]
            f[3 + k] += m[k]
    for q in snap.cargas_nodais:
        if q.no == no and q.caso in fatores:
            for k in range(3):
                f[k] -= fatores[q.caso] * q.forca[k]
                f[3 + k] -= fatores[q.caso] * q.momento[k]
    return f


def _numeros(x):
    return [float(v).hex() for v in (x.N, x.Vx, x.Vy, x.Mx, x.My, x.T)]


def _conferir(snap, resultados, combs):
    novas, antes = cm.acoes_na_fundacao(snap, resultados, combs), _de_antes(snap, resultados, combs)
    assert novas.keys() == antes.keys() and novas
    for nome, por_pilar in novas.items():
        assert list(por_pilar) == list(antes[nome]) and por_pilar
        for p, esf in por_pilar.items():
            assert _numeros(esf) == [float(v).hex() for v in antes[nome][p]]


def test_acoes_iguais_nos_apoios_dos_pilares():
    proj, ed = _caso()
    snap, resultados, combs, _av = pm.portico_resolvido(proj, ed, "teste")
    _conferir(snap, resultados, combs)


def test_acoes_iguais_no_no_ligado_ao_apoio_do_bloco(monkeypatch):
    """O nó de base como nó de bloco (D-1964): a ação sai do equilíbrio das barras e cargas nodais que chegam a ele."""
    proj, ed = _caso()
    snap, resultados, combs, _av = pm.portico_resolvido(proj, ed, "teste")
    bases, _ = cm._nos_das_bases(snap)
    # dois pilares com os nós de base e um terceiro num nó interno do pórtico
    interno = next(b.no_j for b in snap.barras if b.no_i == next(iter(bases.values())))
    blocos = {**dict(list(bases.items())[:2]), "outro": interno}
    monkeypatch.setattr(cm, "_nos_das_bases", lambda _s: (bases, blocos))
    _conferir(snap, resultados, combs)
