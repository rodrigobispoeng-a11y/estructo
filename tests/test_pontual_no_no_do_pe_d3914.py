"""D-3914 (VI.11j5, 26/12/2026): no pórtico, a carga pontual no pé do pilar que nasce na viga é força no nó.

Oráculo do TQS V25: FOR0001.POR e .RSX da OBRA-9 (só no material privado): os 37,9 kN no pé de um tirante que nasce numa viga
contínua estão em FORCAS, no nó. Na ponta da barra eles viravam um degrau do cortante dentro do vão.

À mão, no prédio da D-3851 (V1 de 8 m sobre P1 e P2, PC no meio): 40 kN no pé do PC dão 20 kN em cada pilar, com a carga no nó
ou na barra. A diferença é o cortante lido na barra: a soma dos cortantes das duas barras no nó do PC é o que vai ao nó."""
import pytest

from estructo import criterios as cr
from estructo.analitico import cargas, portico
from estructo.analitico.solver import snapshot as ss
from test_pilar_compatibilizacao_d3133 import COMUM
from test_pontual_no_pe_do_pilar_d3851 import _com_carga


def _carregado(no_no, ponto=(4.0, 0.0)):
    proj, ed, _pavs = _com_carga(COMUM, ponto, no_no)
    return cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))


def _na_barra(p):
    return [c for c in p.cargas_concentradas if c.origem and c.origem[0].motivo == "carga_pontual"]


def _no_no(p):
    return [c for c in p.cargas_nodais if c.origem and c.origem[0].motivo == "carga_pontual"]


def _reacoes(p, caso):
    por_x = {}
    for no, v in ss.resolver_snapshot(p, caso).reacoes.items():
        por_x[round(p.no(no).x)] = por_x.get(round(p.no(no).x), 0.0) + v[2]
    return por_x


def test_criterio_ligado_por_padrao():
    assert cr.POR_CHAVE["cargas_pontual_no_no_do_pe"].padrao == 1.0


def test_a_carga_vai_ao_no_do_pe():
    p = _carregado(1.0)
    (c,) = _no_no(p)
    no = p.no(c.no)
    assert _na_barra(p) == [] and c.forca == pytest.approx((0.0, 0.0, -40.0))
    assert (no.x, no.y) == pytest.approx((4.0, 0.0)) and no.z == pytest.approx(3.0, abs=0.35)
    assert _reacoes(p, c.caso) == {0: pytest.approx(20.0, rel=1e-3), 8: pytest.approx(20.0, rel=1e-3)}


def test_sem_o_criterio_fica_na_barra_com_as_mesmas_reacoes():
    p = _carregado(0.0)
    (c,) = _na_barra(p)
    assert _no_no(p) == []
    assert _reacoes(p, c.caso) == {0: pytest.approx(20.0, rel=1e-3), 8: pytest.approx(20.0, rel=1e-3)}


def test_carga_no_meio_do_vao_continua_na_barra():
    p = _carregado(1.0, ponto=(2.0, 0.0))
    assert len(_na_barra(p)) == 1 and _no_no(p) == []


@pytest.mark.parametrize(("centro", "ponto"), [(0.0, 0.15), (0.11, 0.0), (0.25, 0.0), (0.15, 0.30)])
def test_pilar_ou_carga_fora_do_eixo_da_viga_mantem_a_soma(centro, ponto):
    proj, ed, _pavs = _com_carga(COMUM, (4.0, ponto), 1.0)
    pc = next(p for p in ed.pilares if p.nome == "PC")
    pc.y = centro
    for lance in pc.lances:
        lance.b, lance.h = 0.20, 0.60
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    todas = _na_barra(p) + _no_no(p)
    assert sum(c.forca[2] for c in todas) == pytest.approx(-40.0)
    assert sum(v[2] for v in ss.resolver_snapshot(p, todas[0].caso).reacoes.values()) == pytest.approx(40.0)
