"""MET.28g: vigas de alturas muito diferentes nos dois lados da mesma alma, com filas de parafusos que não se alinham (D-4200).

Medidas do catálogo, em mm: W 310 × 38,7 (d 310), W 150 × 13,0 (d 148), W 530 × 66,0 (d 525), W 410 × 60,0 (d 407, tf 12,8)."""
from __future__ import annotations

import copy

import pytest
from test_chapa_de_topo_na_viga_met28f import W31, W41, A, _sugerida
from test_ligacoes_do_projeto_met29 import do_projeto, galpao, importar, leitura
from test_ligacoes_do_projeto_met29d import aprovada, na_v1, parafusos

from estructo.aco import ligacao_guardada as lgu
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_modelo as lgm

W15, W53 = "W 150 × 13,0", "W 530 × 66,0"


def _dois(viga: str, outra: str, apoio: str = W41, desnivel: float = 0.0, tipo: str = lt.TOPO, vz: float = -60.0) -> lt.Parametros:
    p = lt.sugerir(tipo, lgu.barra("Viga", viga, A), lgu.barra("Viga de apoio", apoio, A), apoio=lt.VIGA)
    p.casos = {"A": (0.0, 0.0, vz, 0.0, 0.0, 0.0)}
    return lt.sugerir_outra(p, lgu.barra("Viga", outra, A), desnivel)


def _filas(f: lt.Furacao) -> list[float]:
    return sorted({z for _y, z in f.posicoes})


def test_filas_a_mao():
    """Parafuso de 19,05, filas a 60 mm. Faixas de −120 a 95 e de 15 a 85: em comum, 70 mm, duas filas, no meio (50 ± 30). Abaixo, a 60 das comuns daria −40;
    a outra chapa acaba em −20 e, com a porca de 0,866·19,05 + 2 = 18,5, deixa de −38,5 para baixo: fica −40, e a seguinte em −100."""
    a, b = lt.filas_dos_dois(19.05, [(-120.0, 95.0), (15.0, 85.0)], [(-155.0, 130.0), (-20.0, 120.0)])
    assert b == [20.0, 80.0] and a == [-100.0, -40.0, 20.0, 80.0]


def test_chapas_que_nao_se_cobrem_ficam_cada_uma_com_as_suas():
    a, b = lt.filas_dos_dois(12.7, [(0.0, 60.0), (-160.0, -90.0)], [(-25.0, 85.0), (-185.0, -65.0)])
    assert len(a) >= 2 and len(b) >= 2 and not set(a) & set(b)


def test_sem_lugar_para_duas_filas_nao_ha_reparticao():
    assert lt.filas_dos_dois(19.05, [(0.0, 30.0), (0.0, 100.0)], [(-35.0, 65.0), (-35.0, 135.0)]) is None


@pytest.mark.parametrize("viga, outra, apoio, desnivel", [
    (W31, W15, W41, 0.0), (W31, W15, "W 610 × 101,0", 0.0), (W41, W15, W41, 0.0), (W53, W15, W41, 0.0), (W53, "W 200 × 15,0", W41, 0.0), (W31, W15, W41, 60.0)])
def test_alturas_muito_diferentes_se_montam(viga, outra, apoio, desnivel):
    p = _dois(viga, outra, apoio, desnivel)
    g, dz = lt.montar(p), 1000 * lt.altura_da_outra(p)
    assert all(v.conferencia.ok for v in lm._disposicao(g))  # noqa: SLF001
    daqui, dela = _filas(p.furos), [z + dz for z in _filas(p.outra.furos)]
    comuns = [z for z in daqui if any(abs(z - q) < 0.01 for q in dela)]
    assert min(len(daqui), len(dela)) >= 2 and len(comuns) >= 1 and len(daqui) > len(comuns)
    # o parafuso só desta viga passa da chapa da outra com a porca inteira
    fundo, topo = (1000 * z + dz for z in lt._altura_da_chapa(p.outra))  # noqa: SLF001
    assert all(z < fundo - 0.866 * p.furos.d or z > topo + 0.866 * p.furos.d for z in daqui if z not in comuns)
    assert sum(len(b.pecas) == 3 for b in g.parafusos) == 2 * len(comuns)


def test_as_vigas_de_alturas_parecidas_ficam_como_estavam():
    p = _sugerida()
    q = lt.sugerir_outra(p, lgu.barra("Viga", "W 250 × 32,7", A), 0.0)
    assert set(_filas(q.furos)) <= set(_filas(p.furos)) and q.furos.d == p.furos.d


def test_a_ordem_das_vigas_nao_impede():
    """A baixa primeiro: a alta ganha as filas dela abaixo da chapa pequena."""
    p = _dois(W15, W31)
    assert len(_filas(p.outra.furos)) > len(_filas(p.furos)) >= 2
    lt.montar(p)


@pytest.mark.lento
def test_os_parafusos_levam_a_soma_das_duas_vigas():
    """60 kN desta e 30 da outra, na face da alma: o apoio devolve 90 e cada chapa passa a sua carga inteira pelos parafusos dela."""
    p = _dois(W31, W15)
    p.elemento = 60.0
    p.outra.casos = {"A": (0.0, 0.0, -30.0, 0.0, 0.0, 0.0)}
    r = lm.calcular(lt.montar(p), rigidez=False)
    c = r.casos[0]
    assert c.fator == 1.0 and c.reacoes.reshape(-1, 6)[:, :3].sum(axis=0) == pytest.approx([0, 0, 90], abs=0.1)


def test_nas_cantoneiras_as_desta_viga_sobem_ate_a_baixa():
    """W 530 e W 150 numa W 410: nenhuma fila cabia na alma da baixa; as cantoneiras da alta andam o mínimo, de 5 em 5 mm, até uma caber."""
    p = _dois(W53, W15, tipo=lt.CANTONEIRAS)
    g = lt.montar(p)
    sem = lt.sugerir(lt.CANTONEIRAS, lgu.barra("Viga", W53, A), lgu.barra("Viga de apoio", W41, A), apoio=lt.VIGA)
    assert p.chapa_z - sem.chapa_z == 35.0
    assert all(v.conferencia.ok for v in lm._disposicao(g)) and any(len(b.pecas) == 3 for b in g.parafusos)  # noqa: SLF001


# --- no 3D --------------------------------------------------------------------------------------------------------------
def _obra(alta: str = W31, baixa: str = W15):
    """A viga alta e a baixa em lados opostos da V1, uma W 410, com os topos no mesmo nível."""
    g = galpao()
    vigas = g.e.pavimentos[1].vigas
    vigas[0] = el.Viga(nome=vigas[0].nome, pontos=vigas[0].pontos, perfil=W41)
    vigas += [el.Viga(nome="V3", pontos=[(3.0, 0.0), (3.0, 5.0)], perfil=alta), el.Viga(nome="V5", pontos=[(3.0, -2.0), (3.0, 0.0)], perfil=baixa)]
    return g, vigas[0], vigas[-2], vigas[-1]


def _lancar(g, viga, apoio, **parametros):
    [x] = gl.candidatas(g.e, lgm.TOPO, [viga.id, apoio.id], {"diametro": '5/8"', **parametros})
    feito = gl.gerar(g.e, x)
    g.h.executar(lgm.lancar(g.e, x))
    return x, feito


def _na_obra(g, x):
    return next(q for q in g.e.ligacoes_metalicas if q.id == x.id)


def test_a_calculada_vai_ao_3d_com_as_filas_de_cada_viga():
    """W 310 com três filas e W 150 com duas, as de cima em comum: seis parafusos ao todo, no 3D como na calculadora."""
    g, *_ = _obra()
    lugares = sorted(na_v1(g), key=lambda q: q.perfis[0] != W31)
    x = aprovada(g, lj.nova(leitura(g), lugares, lt.TOPO))
    r, p = importar(g), lgu.ler(x.entrada)
    assert not r.fora and r.lugares == 2 and il.situacao(g.e, do_projeto(g, x.id)).nome == il.NO_3D
    assert len(parafusos(g)) == len(lt.montar(p).parafusos) == 2 * len(_filas(p.furos))
    # cada macro, refeita sozinha, não acusa parafuso sem furo
    assert not any("sem furo" in a for m in g.e.ligacoes_metalicas for a in gl.gerar(g.e, m).avisos)


def test_a_macro_automatica_usa_as_filas_da_outra_onde_as_chapas_se_cobrem():
    """A W 150 primeiro. A W 310, no automático, pega as duas filas dela e põe as suas abaixo da chapa pequena, sem parafuso que saia na outra sem furo."""
    g, v1, alta, baixa = _obra()
    _pequena, a = _lancar(g, baixa, v1)
    _grande, b = _lancar(g, alta, v1)
    alturas = lambda f: {round(1000 * q[2], 1) for k in f.parafusos.values() for q in k.lugares}  # noqa: E731
    assert a.auto["linhas"] == 2 and b.auto["linhas"] >= 3 and not any("sem furo" in t for t in b.avisos)
    assert max(alturas(b)) < min(alturas(a))                                          # só as de baixo são novas: as de cima já existem
    assert b.auto["gabarito"] == pytest.approx(a.auto["gabarito"], abs=0.1)
    # mudar a primeira refaz a segunda por ela, e o desfazer volta
    antes = parafusos(g)
    x = copy.deepcopy(_na_obra(g, _pequena))
    x.parametros["gabarito"] = a.auto["gabarito"] + 10.0
    g.h.executar(lgm.ajustar_ligacoes(g.e, lgm.lancar(g.e, x)))
    assert len(parafusos(g)) == len(antes) and parafusos(g) != antes
    g.h.desfazer()
    assert parafusos(g) == antes


def test_filas_dadas_que_saem_na_outra_chapa_sao_avisadas():
    g, v1, alta, baixa = _obra()
    _lancar(g, baixa, v1)
    _x, f = _lancar(g, alta, v1, linhas=2, borda=60.0, passos="125")
    assert any("sem furo" in t for t in f.avisos)


def test_macros_iguais_continuam_com_as_filas_de_sempre():
    g, v1, alta, baixa = _obra(baixa=W31)
    _x, a = _lancar(g, alta, v1)
    _y, b = _lancar(g, baixa, v1)
    assert not b.parafusos and all(a.auto[k] == b.auto[k] for k in ("linhas", "borda", "passos", "gabarito")) and not any("sem furo" in t for t in b.avisos)
