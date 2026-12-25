"""Excentricidade por trecho da viga (D-2927): a do trecho vale no lugar da excentricidade da viga, medida do eixo desenhado,
como no TQS, em que a geometria própria do trecho (largura, altura, excentricidade e rebaixo) substitui a geral da viga.

Oráculo à mão. V1 20/50 em +x, de (0; 0) a (9; 0), vértice em x = 4, com a excentricidade da viga de 0,05 m para a esquerda (+y):
faces em y = 0,05 ± 0,10, de −0,05 a 0,15. Trecho 0 digitado com 0,12: faces de 0,02 a 0,22 e eixo em 0,12. Somando, como antes,
o eixo iria a 0,17.
"""
import pytest

from estructo.analitico import cargas, grelha, portico
from estructo.geometria.solidos import solidos_da_viga
from estructo.modelo import Edificio, Pavimento, Projeto, comandos
from estructo.modelo import elementos as el
from estructo.modelo import trechos_viga as tv
from estructo.planta import figuras_da_planta
from tests.test_grelha_degrau_excentricidade_d2052 import _pilar

DA_VIGA, DO_TRECHO = 0.05, 0.12


def _obra(exc=DO_TRECHO, topo_do_pilar=1):
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    projeto = Projeto(edificios=[ed])
    fund, ter = ed.pavimentos
    for nome, x in (("P1", 0.0), ("P2", 9.0)):
        _pilar(ed, nome, x, 0.0, fund, ed.pavimentos[topo_do_pilar], b=0.40, h=0.40)
    v = el.Viga("V1", b=0.20, h=0.50, excentricidade=DA_VIGA, pontos=[(0.0, 0.0), (4.0, 0.0), (9.0, 0.0)])
    ter.vigas.append(v)
    if exc is not None:
        comandos.aplicar(ed, tv.alterar_trecho_viga(ed, v.id, 0, exc=exc))
    return projeto, ed, ed.pavimentos[1].vigas[0]


def _faces(solido):
    ys = [y for _x, y in solido.contorno]
    return min(ys), max(ys)


@pytest.mark.parametrize("exc, eixo", [(DO_TRECHO, 0.12), (0.0, 0.0), (-0.03, -0.03), (None, 0.05)])
def test_o_valor_digitado_e_o_lugar_do_trecho(exc, eixo):
    _p, ed, v = _obra(exc)
    assert [el.excentricidade_do_trecho(v, i) for i in (0, 1)] == pytest.approx([eixo, DA_VIGA])
    assert tv.secao_do_trecho(v, 0)["exc"] == pytest.approx(eixo)                     # o painel mostra o mesmo valor
    s0, s1 = solidos_da_viga(ed, v, ed.pavimentos[1].id)
    assert _faces(s0) == pytest.approx((eixo - 0.10, eixo + 0.10)) and _faces(s1) == pytest.approx((-0.05, 0.15))


def test_planta_desenha_no_valor_digitado():
    _p, ed, v = _obra()
    figura = next(f for f in figuras_da_planta(ed, ed.pavimentos[1].id) if f.elemento_id == v.id)
    ys = [y for contorno in figura.contornos for x, y in contorno if x < 3.9]       # só o trecho 0
    assert (min(ys), max(ys)) == pytest.approx((0.02, 0.22))


def test_grelha_e_portico_no_eixo_digitado():
    projeto, ed, v = _obra(topo_do_pilar=0)
    s = cargas.carregar_grelha(projeto, ed, grelha.gerar(projeto, ed, ed.pavimentos[1].id), ed.pavimentos[1].id)
    nos = {n.id: n for n in s.nos}
    ys = {(round(nos[n].y, 6), (nos[b.no_i].x + nos[b.no_j].x) / 2 < 4.0) for b in s.barras if b.tipo == "grelha_viga" for n in (b.no_i, b.no_j)}
    assert s.erros == [] and ys == {(DO_TRECHO, True), (DA_VIGA, False)}

    projeto, ed, v = _obra()
    s = cargas.carregar_portico(projeto, ed, portico.gerar(projeto, ed))
    nos = {n.id: n for n in s.nos}
    (degrau,) = [b for b in s.barras if any(o.motivo == "degrau_excentricidade" for o in b.origem)]
    assert s.erros == [] and sorted(nos[n].y for n in (degrau.no_i, degrau.no_j)) == pytest.approx([DA_VIGA, DO_TRECHO])


def test_trecho_sem_valor_proprio_acompanha_a_viga_e_o_digitado_fica():
    _p, ed, v = _obra()
    comandos.aplicar(ed, comandos.alterar(ed, v.id, excentricidade=0.0))
    v = ed.pavimentos[1].vigas[0]
    assert [el.excentricidade_do_trecho(v, i) for i in (0, 1)] == pytest.approx([DO_TRECHO, 0.0])


@pytest.mark.parametrize("lado", ["Eixo", "Face superior", "Face inferior"])
def test_unir_vigas_com_excentricidade_mantem_as_faces(lado):
    """V1 de 0 a 4 com excentricidade 0,05 e V2 de 4 a 9 com 0,12, ou a mesma viga ao contrário (−0,12): nada anda ao unir."""
    for contrario in (False, True):
        ed = Edificio("E", "Residencial", pavimentos=[Pavimento("Tipo", 3.0, 3.0, "Tipo")])
        a = el.Viga("V1", b=0.20, h=0.50, excentricidade=0.05, alinhamento=lado, pontos=[(0.0, 0.0), (4.0, 0.0)])
        pontos = [(4.0, 0.0), (9.0, 0.0)]
        b = el.Viga("V2", b=0.20, h=0.50, excentricidade=-0.12 if contrario else 0.12, alinhamento=lado, pontos=pontos[::-1] if contrario else pontos)
        ed.pavimentos[0].vigas.extend([a, b])
        antes = [_faces(solidos_da_viga(ed, x, ed.pavimentos[0].id)[0]) for x in (a, b)]
        comandos.aplicar(ed, comandos.unir_vigas(ed, a.id, b.id))
        (unida,) = ed.pavimentos[0].vigas
        assert [_faces(s) for s in solidos_da_viga(ed, unida, ed.pavimentos[0].id)] == [pytest.approx(f) for f in antes]
