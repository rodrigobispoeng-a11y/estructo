"""IU.F111 (15/12/2026): as referências da planta saem com as matrizes da triagem do cursor já montadas por figura
(`planta.referencias_de_snap`) e a soma (`snaps.somar`) as passa adiante. Oráculo: a conta preguiçosa de antes, feita
numa cópia das mesmas listas sem nada guardado (`Referencias(...)` novo), valor a valor; e o snap igual em pontos
sorteados."""
import random

import numpy as np

from estructo import planta as pl
from estructo.geometria import snaps as sn

CAMPOS = ("pontos", "segmentos", "eixos", "circulos", "curvas", "poligonos", "insercoes", "nos", "centros",
          "quadrantes", "desenhados", "medios_extra")


def _limpa(r):
    """As mesmas listas, sem nenhuma conta guardada (a conta de antes do IU.F111)."""
    return sn.Referencias(*(getattr(r, c) for c in CAMPOS))


def _iguais(r):
    o = _limpa(r)
    assert r == o
    if r._matriz is not None:
        assert np.array_equal(r._matriz, o.matriz())
    if r._medios is not None:
        assert r._medios == o.medios()
    if r._centroides is not None:
        assert r._centroides == o.centroides()
    for nome, cx in (r._caixas or {}).items():
        assert np.array_equal(cx, o._caixas_de(nome)), nome
    for nome in ("segmentos", "medios", "centroides", "nos", "eixos", "curvas"):
        assert np.array_equal(r._caixas_de(nome), o._caixas_de(nome)), nome
    assert np.array_equal(r.matriz(), o.matriz()) and r.medios() == o.medios() and r.centroides() == o.centroides()


def _figuras(rnd, n):
    def pt():
        return (rnd.choice([0, 1, 2.5, 7]) + rnd.choice([0.0, 1e-12, 0.3]), float(rnd.choice([0, 1, 4, 5.5])))

    def fig(k):
        tipo = rnd.choice(["Pilar", "Viga", "Laje", "Cubeta", "Abertura"])
        aneis = tuple(tuple(pt() for _ in range(rnd.choice([2, 3, 4, 5]))) for _ in range(rnd.choice([0, 1, 2])))
        return pl.Figura(f"E{k}", tipo, f"E{k}", aneis, eixo=(pt(), pt()), camada=rnd.choice(["ativo", "ativo", "x"]))
    return fig, [fig(k) for k in range(n)]


def _extra(rnd, n):
    def pt():
        return (rnd.choice([0, 1, 2.5]) + rnd.choice([0.0, 0.1]), float(rnd.choice([0, 1, 4])))
    pts = [pt() for _ in range(n)]
    segs = [(pt(), pt()) for _ in range(n)]
    return sn.referencias(pts, segs, segs[:2], curvas=segs[:1], poligonos=[[pt(), pt(), pt()]][: n % 2],
                          insercoes=pts[:2], nos=pts[1:3], desenhados=[[pt(), pt(), pt()]][: n % 3 == 0],
                          medios_extra=pts[:1] if n % 4 == 0 else ())


def test_matrizes_guardadas_iguais_a_conta_preguicosa():
    rnd = random.Random(23)
    fig, figuras = _figuras(rnd, 80)
    for volta in range(40):
        figuras[rnd.randrange(len(figuras))] = fig(1000 + volta)
        r = pl.referencias_de_snap(figuras)
        assert r._matriz is not None and r._caixas and r._medios is not None
        assert r == pl._referencias_de_snap_inteiras(figuras)
        _iguais(r)
        e1, e2 = _extra(rnd, rnd.randint(0, 7)), _extra(rnd, rnd.randint(0, 7))
        s1 = sn.somar(r, e1)
        _iguais(s1)
        s2 = sn.somar(s1, e2)          # a 2ª soma: `a` com desenhados ou médios extras cai na conta preguiçosa
        _iguais(s2)
        for _ in range(20):
            c = (rnd.uniform(-1, 8), rnd.uniform(-1, 6))
            raio = rnd.choice([0.05, 0.4, 1.5])
            for ref in (r, s1, s2):
                assert sn.resolver(c, ref, raio, None, None) == sn.resolver(c, _limpa(ref), raio, None, None)


def test_sem_figuras_e_soma_com_vazias():
    r = pl.referencias_de_snap([])
    _iguais(r)
    _iguais(sn.somar(r, sn.Referencias()))
    _iguais(sn.somar(r, _extra(random.Random(1), 5)))
