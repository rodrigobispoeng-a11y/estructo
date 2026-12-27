"""MET.9p: os chanfros da nervura do suporte da terça, na macro, no cálculo e na importação (D-3329). Oráculo: contas à mão nas docstrings, em mm, com a
chapa de 120 × 6,3 e a nervura de 60 × 180 × 6,3 da MET.9j, e a seção integrada faixa a faixa."""
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import suporte_terca as st
from estructo.aco.barras import NaoPrevisto
from estructo.aplicacoes import importar_suportes as sp
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from tests.test_aco_suporte_terca_met9j import DUPLA, FLAT, _um
from tests.test_nervura_do_suporte_met9n import COM
from tests.test_suporte_da_terca_met9m import _de, _nas_vigas, _por, _resultado, _tercas, janela  # noqa: F401

N = st.Nervura(0.0063, 0.060, 0.180)
CHANFROS = {"chanfro_x": 30.0, "chanfro_y": 60.0, "canto": 15.0}


def _tensao(comprimento: float, m: float) -> float:
    """MPa na chapa de 120 × 6,3 com a nervura de 6,3 e `m` em kN·m, por faixas de 0,01 mm."""
    y = np.arange(0.005, 6.3 + comprimento, 0.01)
    b = np.where(y < 6.3, 120.0, 6.3)
    yg = (b * y).sum() / b.sum()
    return m * 1e6 * max(yg, 6.3 + comprimento - yg) / ((b * (y - yg) ** 2).sum() * 0.01)


# --- a conta ----------------------------------------------------------------------------------------------------------
def test_canto_das_soldas_encurta_a_nervura_no_pe():
    """Canto de 20 e t = 1 kN a 210 mm: M = 0,21 kN·m. Na solda sobram 40 da nervura: A = 756 + 252 = 1008; yg = 252·43,15/1008 = 10,79; Ix = 2500 +
    756·10,79² + 6,3·40³/12 + 252·32,36² = 388.000; ponta a 63,15 − 10,79 = 52,36: 28,34 MPa. Na chapa, a solda da nervura tem 180 − 20 = 160 mm:
    0,21/0,04 = 5,25 kN em dois cordões de 160, 16,41 kN/m."""
    v = _um(replace(FLAT, nervura=replace(N, canto=0.020)), pontas=DUPLA, t=0.5)
    assert v[st.CHAPA].solicitante == pytest.approx(28.34, abs=0.01)
    assert v[st.SOLDA_NERVURA].solicitante == pytest.approx(16.41, abs=0.01)
    assert v[st.NERVURA].solicitante == pytest.approx(32.81, abs=0.01)
    inteira = _um(replace(FLAT, nervura=N), pontas=DUPLA, t=0.5)
    assert v[st.SOLDA].solicitante > inteira[st.SOLDA].solicitante and st.NO_CHANFRO not in v


def test_chanfro_do_alto_tira_secao_onde_o_momento_ainda_conta():
    """Chanfro de 40 × 140: começa a 40 mm da solda e o último parafuso está a 150. A z mm da solda restam 60 − 40·(z − 40)/140 da nervura, com
    M = 1 kN·(210 − z)."""
    v = _um(replace(FLAT, nervura=replace(N, chanfro=(0.040, 0.140))), pontas=DUPLA, t=0.5)
    esperada = max(_tensao(60 - 40 * (z - 40) / 140, (210 - z) / 1000) for z in np.linspace(40, 150, 9)[1:])
    assert v[st.NO_CHANFRO].solicitante == pytest.approx(esperada, rel=2e-3)
    assert v[st.NO_CHANFRO].resistente == pytest.approx(250 / 1.1)
    inteira = _um(replace(FLAT, nervura=N), pontas=DUPLA, t=0.5)
    assert {k: q.solicitante for k, q in v.items() if k != st.NO_CHANFRO} == {k: q.solicitante for k, q in inteira.items()}


def test_chanfro_acima_do_ultimo_parafuso_nao_muda_a_conta():
    """O último parafuso está a 150 mm e o chanfro de 30 começa ali."""
    assert st.NO_CHANFRO not in _um(replace(FLAT, nervura=replace(N, chanfro=(0.030, 0.030))), pontas=DUPLA, t=0.5)


@pytest.mark.parametrize("muda", [{"chanfro": (0.055, 0.03)}, {"chanfro": (0.03, 0.175)}, {"chanfro": (0.03, 0.0)}, {"canto": 0.035},
                                  {"canto": 0.03, "chanfro": (0.03, 0.145)}, {"canto": -0.01}])
def test_chanfro_que_nao_cabe_na_conta(muda):
    with pytest.raises(NaoPrevisto, match="chanfro"):
        _um(replace(FLAT, nervura=replace(N, **muda)), pontas=DUPLA, t=0.5)


# --- a macro ----------------------------------------------------------------------------------------------------------
def test_contorno_e_peso():
    """60 × 180 menos 30·60/2 no alto e 15²/2 no canto: 10800 − 900 − 112,5 = 9787,5 mm², × 6,3 × 7850 = 0,4840 kg."""
    p, e = _nas_vigas()
    _por(p, e, **COM, **CHANFROS)
    n = next(_de(e, x, "NE") for x in e.ligacoes_metalicas if "NE-2" not in x.criadas)
    pontos = np.array(n.contorno) * 1000
    pontos[:, 1] -= pontos[:, 1].min()
    assert pontos == pytest.approx(np.array([(0, 15), (15, 0), (60, 0), (60, 120), (30, 180), (0, 180)], float), abs=1e-3)
    pesos = []
    for v in ({}, COM, {**COM, **CHANFROS}):
        p, e = _nas_vigas()
        _por(p, e, **v)
        pesos.append(sum(m.peca.peso * len(m.elementos) for m in fb.fabricacao(e).barras))
    # a fabricação tira o canto e o chanfro das cinco nervuras
    assert pesos[1] - pesos[2] == pytest.approx(5 * 1012.5 * 6.3 * 7850e-9, rel=0.02)


def test_vertical_vazia_repete_a_horizontal():
    p, e = _nas_vigas()
    _por(p, e, **COM, chanfro_x=25.0)
    x, y = np.array(_de(e, e.ligacoes_metalicas[0], "NE").contorno).T * 1000
    assert len(x) == 5 and sorted(zip(x.round(3), (y - y.min()).round(3)))[-2:] == [(60.0, 0.0), (60.0, 155.0)]


@pytest.mark.parametrize("muda", [{"chanfro_x": 55.0}, {"chanfro_x": 30.0, "chanfro_y": 175.0}, {"chanfro_y": 20.0}, {"canto": 35.0}])
def test_chanfro_que_nao_cabe_na_macro(muda):
    p, e = _nas_vigas()
    with pytest.raises(cm.ComandoRecusado, match="(?i)chanfro"):
        _por(p, e, **COM, **muda)


# --- o cálculo e a importação -----------------------------------------------------------------------------------------
def test_o_calculo_conta_e_a_importacao_mantem_os_chanfros():
    p, e = _nas_vigas(3, continua=True)
    for b in _tercas(e):
        b.carga_variavel *= 1.8
    h = cm.Historico(p)
    h.executar(sp.importar(e, _resultado(p, e)).diferenca)
    um = e.ligacoes_metalicas[0]
    h.executar(lgm.lancar(e, replace(um, parametros={**um.parametros, **CHANFROS})))
    r = _resultado(p, e)
    com = [s for s in r.suportes if s.detalhe.chapa.nervura.canto]
    assert len(com) == 1 and len(r.suportes) > 1                                          # os outros seguem inteiros
    assert com[0].detalhe.chapa.nervura.chanfro == pytest.approx((0.030, 0.060)) and com[0].detalhe.chapa.nervura.canto == pytest.approx(0.015)
    assert any("Nervura com chanfro de 30 × 60 mm no alto e de 15 mm no canto das soldas" in a for a in com[0].avisos)
    assert sp.importar(e, r).diferenca is None                                            # nada a refazer: os chanfros ficam
    um = next(x for x in e.ligacoes_metalicas if x.id == um.id)
    certa = um.parametros["c_nervura"]
    h.executar(lgm.lancar(e, replace(um, parametros={**um.parametros, "c_nervura": certa + 40})))
    h.executar(sp.importar(e, _resultado(p, e)).diferenca)                                # a nervura volta à do cálculo, com os chanfros
    um = next(x for x in e.ligacoes_metalicas if x.id == um.id)
    assert um.parametros["c_nervura"] == certa and {k: um.parametros[k] for k in CHANFROS} == CHANFROS


def test_avisa_quando_a_nervura_com_chanfro_vai_sair():
    """O cálculo que dispensa a nervura, e o chanfro de 200 que não cabe em nenhuma nervura da lista (até 150)."""
    for fator, postos, trecho in ((1.0, CHANFROS, ""), (1.8, {"c_nervura": 300.0, "t_nervura": 19.0, "chanfro_x": 200.0, "chanfro_y": 60.0}, "não coube")):
        p, e = _nas_vigas(3, continua=True)
        for b in _tercas(e):
            b.carga_variavel *= fator
        h = cm.Historico(p)
        h.executar(sp.importar(e, _resultado(p, e)).diferenca)
        um = e.ligacoes_metalicas[1]
        h.executar(lgm.lancar(e, replace(um, parametros={**um.parametros, **COM, **postos})))
        s, = _resultado(p, e).suportes
        assert s.ok and s.detalhe.chapa.nervura is None
        assert any("sai a nervura com chanfro que está no 3D em 1 suporte" in a for a in s.avisos) and any(trecho in a for a in s.avisos)


def test_suporte_antigo_sem_os_campos_nao_e_refeito():
    p, e = _nas_vigas(3, continua=True)
    r = _resultado(p, e)
    cm.Historico(p).executar(sp.importar(e, r).diferenca)
    for x in e.ligacoes_metalicas:
        for k in CHANFROS:
            x.parametros.pop(k)
    assert sp.importar(e, r).diferenca is None


# --- a tela -----------------------------------------------------------------------------------------------------------
def test_levar_os_chanfros_aos_outros_suportes(janela):  # noqa: F811
    j, e = janela
    v = j.abrir_vista_de_trabalho()
    v.painel_ligacao.guardados[lgm.SUPORTE] = {**lgm.padroes(lgm.SUPORTE), **COM}
    v.usar(lgm.SUPORTE)
    assert v.painel_ligacao.botao_chanfros.isHidden()
    v._pecas_da_ligacao({b.id for b in _tercas(e)}, True)
    v.aplicar_ligacao()
    assert len(e.ligacoes_metalicas) > 1
    v._mostrar_ligacao(e.ligacoes_metalicas[0], escolher=True)
    assert not v.painel_ligacao.botao_chanfros.isHidden()
    for k, x in CHANFROS.items():
        v.painel_ligacao.campos[k].definir_valor(x)
    v.painel_ligacao.botao_chanfros.click()
    assert all({k: x.parametros[k] for k in CHANFROS} == CHANFROS for x in e.ligacoes_metalicas)
    j.desfazer_modelo()                                                                          # um passo só
    assert not any(x.parametros.get("canto") for x in e.ligacoes_metalicas)
