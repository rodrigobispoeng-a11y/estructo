"""D-1694 (OBRA-9 R02, 10/12/2026): apoios das vigas protendidas que o TQS reconhece e a entrada não via (folhas
032–035 da entrega): viga escolhida como apoio com pilar que nasce no encontro (VPROT206/207), pilar que entra no
corpo da viga sem tocar o eixo (VPROT204: P9, P23) e viga apoiada nela junto de um pilar (VPROT203: V216/P14)."""
from types import SimpleNamespace as NS

from estructo.vigas import entrada as en


def _ret(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _viga(i, nome, pontos, b=0.3, apoios=()):
    return NS(id=i, nome=nome, pontos=pontos, b=b, apoios=list(apoios))


def test_pilar_no_corpo_da_viga_vira_apoio():
    # V904: eixo em x = -3,79, b = 0,30; P9 de -3,94 a -3,80 (face 1 cm fora do eixo): a largura cobre 14 cm dele
    v = _viga("a", "V904", [(-3.79, -13.34), (-3.79, -4.27)])
    p9 = ("P9", _ret(-3.94, -3.80, -6.44, -6.04))
    # do outro lado, a largura cobre só 0,5 cm (< 1 cm, a sobreposição mínima da grelha, D-1525)
    longe = ("P99", _ret(-3.645, -3.40, -9.0, -8.6))
    extra = en._pilares_no_corpo(v, [p9, longe])
    assert [n for n, _c in extra] == ["P9"]
    apoios = en.apoios_no_eixo(v.pontos, extra)
    assert len(apoios) == 1 and abs(apoios[0].s0 - (-6.44 + 13.34)) < 1e-6 and abs(apoios[0].s1 - 7.30) < 1e-6


def test_pilar_que_ja_toca_o_eixo_nao_repete():
    v = _viga("a", "V1", [(0.0, 0.0), (5.0, 0.0)])
    assert en._pilares_no_corpo(v, [("P1", _ret(-0.2, 0.2, -0.2, 0.2))]) == []


def test_viga_escolhida_sob_pilar_que_nasce_vale():
    # V906 escolhe V903 e V901 (LDF); no encontro com a V901 nasce o P204 (não está entre os pilares de apoio)
    v903 = _viga("b", "V903", [(7.5, -8.69), (20.41, -8.69)], b=0.4)
    v901 = _viga("c", "V901", [(-1.97, -2.57), (25.35, -2.57)], b=0.19)
    v906 = _viga("a", "V906", [(12.23, -8.69), (12.23, -2.57)], apoios=["b", "c"])
    pav = NS(vigas=[v906, v903, v901])
    achadas = en._vigas_escolhidas_sob_pilar_que_nasce(v906, pav, [], {"V903"})
    assert [(n, round(p[0], 2), round(p[1], 2)) for n, p, _b, _a in achadas] == [("V901", 12.23, -2.57)]
    # com um pilar que passa no ponto, o apoio é o pilar (não repete a viga)
    assert en._vigas_escolhidas_sob_pilar_que_nasce(v906, pav, [("P3", _ret(12.0, 12.4, -2.7, -2.4))], {"V903"}) == []


def test_viga_apoiada_junto_de_pilar_vira_apoio():
    # V903 só no P15; a V216 apoia nela (escolha) e tem o P14 a 0,27 m do encontro
    v903 = _viga("b", "V903", [(7.5, -8.69), (20.41, -8.69)], b=0.4)
    v216 = _viga("d", "V216", [(8.09, -8.69), (8.09, -2.57)], b=0.4, apoios=["b"])
    p14 = ("P14", _ret(7.94, 8.24, -8.42, -8.12))
    pav = NS(vigas=[v903, v216])
    achadas = en._vigas_apoiadas_junto_de_pilar(v903, pav, [p14], set())
    assert [n for n, *_ in achadas] == ["V216"]
    # pilar longe (2 m) do encontro: não
    assert en._vigas_apoiadas_junto_de_pilar(v903, pav, [("P14", _ret(7.94, 8.24, -6.6, -6.3))], set()) == []
