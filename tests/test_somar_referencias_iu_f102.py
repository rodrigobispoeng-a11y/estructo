"""IU.F102 (15/12/2026): `snaps.somar` junta duas referências já normalizadas sem refazer a conta; o resultado é o de
`snaps.referencias` com as listas das duas somadas (a conta de antes, reproduzida aqui como oráculo)."""
import random

from estructo.geometria import snaps as sn


def _antes(a, b):
    return sn.referencias(list(a.pontos) + list(b.pontos), list(a.segmentos) + list(b.segmentos),
                          list(a.eixos) + list(b.eixos), circulos=list(a.circulos) + list(b.circulos),
                          curvas=list(a.curvas) + list(b.curvas), poligonos=list(a.poligonos) + list(b.poligonos),
                          insercoes=list(a.insercoes) + list(b.insercoes), nos=list(a.nos) + list(b.nos),
                          centros=list(a.centros) + list(b.centros), quadrantes=list(a.quadrantes) + list(b.quadrantes),
                          desenhados=list(a.desenhados) + list(b.desenhados),
                          medios_extra=list(a.medios_extra) + list(b.medios_extra))


def _refs(rnd, n):
    def pt():
        return (rnd.choice([0, 1, 2.5, 3]) + rnd.choice([0.0, 1e-12, 0.1]), rnd.choice([0, 1, 4]))
    pts = [pt() for _ in range(n)]
    segs = [(pt(), pt()) for _ in range(n)]
    return sn.referencias(pts, segs, segs[:2], circulos=[(pt(), 1, 0, 6.28)][:n % 2], curvas=segs[:1],
                          poligonos=[[pt(), pt(), pt()], [pt(), pt()]], insercoes=pts[:3], nos=pts[1:4],
                          centros=pts[:1], quadrantes=pts[2:5], desenhados=[[pt(), pt(), pt()]], medios_extra=pts[::2])


def test_somar_igual_a_conta_de_antes():
    rnd = random.Random(7)
    for _ in range(200):
        a, b = _refs(rnd, rnd.randint(0, 8)), _refs(rnd, rnd.randint(0, 8))
        assert sn.somar(a, b) == _antes(a, b)
        assert sn.somar(a, sn.Referencias()) == _antes(a, sn.Referencias())
        assert sn.somar(sn.Referencias(), b) == _antes(sn.Referencias(), b)
