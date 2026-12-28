"""MET.9v: a nervura central do suporte na terça que passa sozinha por ele, com uma coluna de parafusos de cada lado (D-4070). Pedido do Eng. Rodrigo em
26/12/2026. Oráculo: contas à mão nas docstrings, em mm, com a chapa de 6,3, a nervura de 60 × 180 × 6,3 e a terça da MET.9j."""
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import suporte_terca as st
from estructo.aco import suportes_do_edificio as sd
from estructo.aco.barras import NaoPrevisto
from estructo.aplicacoes import importar_suportes as sp
from estructo.criterios.catalogo import metalicas as cat
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from tests.test_aco_suporte_terca_met9j import FLAT, PONTA, A36, _um
from tests.test_suporte_da_longarina_met9q import _lancar, _longarinas, _no, _pilar, galpao
from tests.test_suporte_da_terca_met9m import _de, _no_meio, _por, _resultado, _tercas, janela  # noqa: F401
from tests.test_suporte_no_edificio_met9l import VAO, _nas_vigas
from tests.test_terca_continua_edificio_met9g import _criterio

CENTRAL = {"nervura": lgm.NERVURA_CENTRAL}
N = st.Nervura(0.0063, 0.060, 0.180, chanfro=(0.030, 0.030))
DUAS = replace(PONTA, entre_colunas=0.060)
CHAPA = replace(FLAT, nervura=N)


# --- a conta ----------------------------------------------------------------------------------------------------------
def test_medidas_automaticas():
    """6,3/2 + 5 + 1,5·12,7 = 27,2 mm do meio a cada coluna: 30, e 60 entre elas. Da coluna à borda, dois diâmetros: 30 + 25,4 = 55,4; de 10 em 10, 120 mm."""
    assert st.colunas_automaticas(0.0127, 0.0063, 0.005) == pytest.approx(0.060)
    assert DUAS.colunas == pytest.approx((-0.030, 0.030)) and PONTA.colunas == (0.0,)
    assert st.largura_automatica([DUAS]) == pytest.approx(0.120) and st.largura_automatica([PONTA]) == pytest.approx(0.100)


def test_quatro_parafusos_dividem_a_forca():
    """p = 8 kN: 2 kN em cada um dos quatro, contra 4 na coluna única. t = 1 kN na mesa de cima, a 100 do centro do grupo: em cada coluna 0,5 kN e
    0,05 kN·m sobre 80 mm entre centros: 0,5/2 + 0,05/0,08 = 0,875 kN no parafuso de cima."""
    v = _um(CHAPA, (DUAS,), p=8.0, t=1.0)
    passos = {q.simbolo: q.valor for q in v[st.PARAFUSOS].passos}
    assert passos["Corte em cada parafuso"] == pytest.approx(2.0)
    assert passos["Tração no parafuso"] == pytest.approx(0.875)
    uma = _um(FLAT, (PONTA,), p=8.0, t=1.0)
    assert v[st.FUROS].solicitante == pytest.approx(2.0) and uma[st.FUROS].solicitante == pytest.approx(4.0)


def test_chapa_entre_a_nervura_e_as_colunas():
    """Da face da nervura ao parafuso: 30 − 3,15 = 26,85 mm. Faixa a 45°: 26,85 para cada lado, 53,7 mm (meio caminho até o vizinho, 40; ao alto da nervura,
    180 − 150 = 30). M = 0,875·0,02685 = 0,02349 kN·m; Mrd = 53,7·6,3²/4·250/1,1 = 0,12110 kN·m."""
    v = _um(CHAPA, (DUAS,), t=1.0)[st.ATE_O_PARAFUSO]
    assert v.solicitante == pytest.approx(0.875 * 0.02685, rel=1e-6)
    assert v.resistente == pytest.approx(0.0537 * 0.0063 ** 2 / 4 * 250e3 / 1.1, rel=1e-6)


def test_a_chapa_e_a_solda_sao_as_de_duas_tercas():
    """A seção é a mesma das duas biapoiadas com a nervura no meio: a mesma força total dá as mesmas tensões na chapa, na nervura e na solda."""
    meias = tuple(replace(PONTA, x=x) for x in (-0.030, 0.030))
    a = _um(CHAPA, (DUAS,), p=6.0, t=0.8, a=1.0)
    b = _um(CHAPA, tuple(replace(q, borda=0.020) for q in meias), p=3.0, t=0.4, a=0.5)
    for nome in (st.CHAPA, st.SOLDA, st.NERVURA, st.SOLDA_NERVURA, "Tração na linha de furos"):
        assert (nome in a) == (nome in b) and (nome not in a or a[nome].aproveitamento == pytest.approx(b[nome].aproveitamento))


def test_furos_das_duas_colunas_saem_da_secao_liquida():
    """Dois furos de 12,7 + 1,6 (padrão) e mais 2 mm cada, na chapa de 120 × 6,3."""
    v = _um(CHAPA, (DUAS,), p=-5.0)["Tração na linha de furos"]
    furo = st.pt.furo_padrao(0.0127) + 0.002
    assert v.resistente == pytest.approx((0.120 - 2 * furo) * 0.0063 * A36.fu * 1000 / 1.35)


def test_binario_da_chapa_nos_quatro_parafusos():
    """Momento de 0,6 kN·m que volta à terça: quatro parafusos a ±30 e ±40 mm, a 50 do centro. 0,6/(4·0,050) = 3 kN em cada, de lado 3·30/50 = 1,8 na vertical e
    2,4 ao longo da terça. Com p = 4 (1 em cada) e a = 0: (1 + 1,8; 2,4) → 3,688 kN."""
    pego = {}
    st._parafusos(CHAPA, DUAS, *(np.array([x]) for x in (4.0, 0.0, 0.0, 0.6, 0.0)), lambda nome, sd, *_r, **_k: pego.setdefault(nome, float(np.max(sd))))
    assert pego[st.FUROS] == pytest.approx(np.hypot(2.8, 2.4))


def test_binario_na_coluna_unica_segue_o_de_antes():
    """Dois parafusos a ±40: 0,6/0,08 = 7,5 kN ao longo da terça, com p/2 = 2 na vertical."""
    pego = {}
    st._parafusos(FLAT, PONTA, *(np.array([x]) for x in (4.0, 0.0, 0.0, 0.6, 0.0)), lambda nome, sd, *_r, **_k: pego.setdefault(nome, float(np.max(sd))))
    assert pego[st.FUROS] == pytest.approx(np.hypot(2.0, 7.5))


@pytest.mark.parametrize("ponta, muda, motivo", [
    (replace(DUAS, entre_colunas=0.030), {}, "entre centros"),
    (replace(DUAS, entre_colunas=0.040), {}, "lugar para a porca"),
    (replace(DUAS, entre_colunas=0.090), {}, "borda lateral"),
    (DUAS, {"nervura": replace(N, x=0.045)}, "linha só")])
def test_o_que_nao_cabe(ponta, muda, motivo):
    with pytest.raises(NaoPrevisto, match=motivo):
        _um(replace(CHAPA, **muda), (ponta,), t=0.5)


# --- a macro ----------------------------------------------------------------------------------------------------------
def test_uma_no_meio_com_quatro_parafusos_e_chanfro():
    p, e = _nas_vigas(continua=True)
    _h, macros = _por(p, e, **CENTRAL)
    x = _no_meio(e, macros)
    assert {c for c in x.criadas if c.startswith("NE")} == {"NE"}
    n, ch, furos = _de(e, x, "NE"), _de(e, x, "CH"), _de(e, x, "PF")
    assert n.origem[1] == pytest.approx(VAO, abs=1e-6)
    ys = sorted(q[1] - VAO for q in furos.lugares)
    assert len(furos.lugares) == 4 and ys == pytest.approx([-0.030, -0.030, 0.030, 0.030], abs=1e-6)
    xs, zs = zip(*n.contorno)
    assert len(n.contorno) == 5 and max(xs) - min(xs) == pytest.approx(0.060)
    alto = max(zs)
    assert sorted(q for q, z in n.contorno if abs(z - alto) < 1e-6) == pytest.approx([0.0, 0.030])            # 30 × 30 no alto, do lado de fora
    assert max(z for q, z in n.contorno if q > 0.059) == pytest.approx(alto - 0.030)
    assert max(q[0] for q in ch.contorno) - min(q[0] for q in ch.contorno) == pytest.approx(0.120)
    todos = {q.id: q for q in pa.prismas(e)}
    assert pa.folga([todos[n.id]], [todos[ch.id]]) < 1e-3


def test_na_ponta_da_linha_a_terca_passa_das_duas_colunas():
    """Do parafuso de fora à ponta da terça ficam os 40 mm: ela passa 30 + 40 = 70 mm do meio da chapa."""
    p, e = _nas_vigas()
    _h, macros = _por(p, e, **CENTRAL)
    x = min(macros, key=lambda m: _de(e, m, "CH").origem[1])
    terca = [q for q in pa.prismas(e) if q.id == x.pecas[1]]
    ponta = min(q.caixa[0][1] for q in terca)
    fora = min(q[1] for q in _de(e, x, "PF").lugares)
    assert fora - ponta == pytest.approx(0.040, abs=1e-4)


def test_com_duas_tercas_so_muda_o_chanfro():
    p, e = _nas_vigas()
    _h, macros = _por(p, e, **CENTRAL)
    x = _no_meio(e, macros)
    assert len(_de(e, x, "PF").lugares) == 2 and len(_de(e, x, "NE").contorno) == 5


@pytest.mark.parametrize("valores, lados", [({"chanfro_x": 0.0}, 4), ({"chanfro_x": 20.0, "chanfro_y": 50.0}, 5), ({"canto": 15.0}, 6), ({"c_nervura": 80.0}, 5)])
def test_chanfro_editavel(valores, lados):
    p, e = _nas_vigas(continua=True)
    _h, macros = _por(p, e, **CENTRAL, **valores)
    c = _de(e, _no_meio(e, macros), "NE").contorno
    alto = max(z for _x, z in c)
    esperado = {"chanfro_x": 60 - valores.get("chanfro_x", 0), "c_nervura": 40.0}.get(next(iter(valores)), 30.0) / 1000
    assert len(c) == lados and max(q for q, z in c if abs(z - alto) < 1e-6) == pytest.approx(esperado)


def test_as_outras_nervuras_seguem_sem_chanfro():
    assert lgm.chanfros_da_nervura({"nervura": lgm.COM_NERVURA}) == (0.0, 0.0, 0.0)
    assert lgm.chanfros_da_nervura(CENTRAL) == (30.0, 30.0, 0.0)
    assert lgm.chanfros_da_nervura({**CENTRAL, "chanfro_x": 0.0}) == (0.0, 0.0, 0.0)


def test_colunas_mais_afastadas_alargam_a_chapa():
    """100 mm entre colunas: 50 + 25,4 = 75,4 de cada lado; a chapa passaria a 160, mas a mesa da viga tem 133 mm: fica na borda
    mínima do parafuso de 1/2", de 19 mm, 2·(50 + 19) = 138, em múltiplo de 5 mm, 140."""
    p, e = _nas_vigas(continua=True)
    _h, macros = _por(p, e, **CENTRAL, gabarito=100.0)
    x = _no_meio(e, macros)
    assert sorted({round(q[1] - VAO, 4) for q in _de(e, x, "PF").lugares}) == [-0.05, 0.05]
    xs = [q[0] for q in _de(e, x, "CH").contorno]
    assert max(xs) - min(xs) == pytest.approx(0.140, abs=1e-6)


def test_longarina_com_a_nervura_deitada():
    """No oitão, uma nervura só, entre as duas colunas; no pilar de lado para a parede ela segue sem ter onde se apoiar."""
    p, e = galpao()
    montante = next(b for b in e.barras_metalicas if b.funcao == bm.MONTANTE)
    de_frente = [q for q in _longarinas(e) if q.nome.startswith("FE2")]
    with pytest.raises(cm.ComandoRecusado, match="de lado para a parede"):
        _lancar(p, e, [q for q in _longarinas(e) if q.nome.startswith("FE1")], **CENTRAL)
    _lancar(p, e, de_frente, **CENTRAL)
    no_canto = next(x for x in e.ligacoes_metalicas if x.pecas[0] == _pilar(e, 0.0, 0.0).id)
    for x, quantos in ((no_canto, 4), (_no(e, montante.id), 4)):               # uma longarina com duas colunas; duas, com uma cada
        n, lugares = _de(e, x, "NE"), [q for k in ("PF", "PF-2") if k in x.criadas for q in _de(e, x, k).lugares]
        assert "NE-2" not in x.criadas and len(n.contorno) == 5 and len(lugares) == quantos
        assert np.mean([q[0] for q in lugares]) == pytest.approx(n.origem[0], abs=1e-6)
        assert ("PF-2" in x.criadas) == (len(x.pecas) == 3)
    assert len(no_canto.pecas) == 2


# --- o edifício -------------------------------------------------------------------------------------------------------
def test_ordem_quando_e_sempre():
    lista = [0.0063, 0.0125, 0.016]
    assert sd._opcoes(lista, True, True)[:3] == [(0.0063, 0.060), (0.0125, 0.060), (0.0063, 0.080)]
    assert all(c for _t, c in sd._opcoes(lista, True, True)) and sd._opcoes(lista, True, True)[-1] == (0.016, 0.150)


def test_criterio_central_em_todos():
    p, e = _nas_vigas(3, continua=True)
    _criterio(p, "metalicas_suporte_nervura", cat.NERVURA_CENTRAL_SEMPRE)
    r = _resultado(p, e)
    s, = r.suportes
    n = s.detalhe.chapa.nervura
    assert s.ok and n.x == 0 and n.chanfro == pytest.approx((0.030, 0.030)) and s.detalhe.central
    assert s.detalhe.chapa.largura == pytest.approx(0.120) and "com nervura de 60 × 6,3 mm" in s.perfil
    assert any("2 parafusos ASTM A307 de 1/2\" de cada lado da nervura" in a for a in s.avisos)
    assert any("Nervura com chanfro de 30 × 30 mm no alto." in a for a in s.avisos)
    h = cm.Historico(p)
    feito = sp.importar(e, r)
    assert feito.lugares == 4 and not feito.fora
    h.executar(feito.diferenca)
    for x in e.ligacoes_metalicas:
        assert x.parametros["nervura"] == lgm.NERVURA_CENTRAL and len(_de(e, x, "PF").lugares) == 4
        xs, ys = zip(*_de(e, x, "CH").contorno)
        assert (max(xs) - min(xs), max(ys) - min(ys)) == pytest.approx((s.detalhe.chapa.largura, s.detalhe.chapa.altura), abs=1e-3)
    assert sp.importar(e, _resultado(p, e)).diferenca is None


def test_criterio_central_so_quando_precisa():
    p, e = _nas_vigas(3, continua=True)
    _criterio(p, "metalicas_suporte_nervura", cat.NERVURA_CENTRAL)
    assert _resultado(p, e).suportes[0].detalhe.chapa.nervura is None
    for b in _tercas(e):
        b.carga_variavel *= 1.8
    s, = _resultado(p, e).suportes
    assert s.ok and s.detalhe.central and s.detalhe.chapa.nervura.x == 0


def test_a_central_do_3d_entra_na_conta():
    """Com o critério de sempre, o nó que já tem a nervura central no 3D não a troca pelas duas dos lados."""
    p, e = _nas_vigas(3, continua=True)
    for b in _tercas(e):
        b.carga_variavel *= 1.8
    _por(p, e, **CENTRAL)
    suportes = _resultado(p, e).suportes
    assert suportes and all(s.detalhe.central and s.detalhe.chapa.nervura.x == 0 for s in suportes)


def _importar(p, e) -> int:
    feito = sp.importar(e, _resultado(p, e))
    if feito.diferenca is not None:
        cm.Historico(p).executar(feito.diferenca)
    return feito.lugares


def test_recalcular_depois_de_importar_uma_nervura_comprida():
    """O chanfro de 60 mm da nervura de 120 não cabe na primeira que se tenta, de 60 mm: a conta segue até a de 120 e nada muda no 3D."""
    p, e = _nas_vigas(3, continua=True)
    _criterio(p, "metalicas_suporte_nervura", cat.NERVURA_CENTRAL_SEMPRE)
    for b in _tercas(e):
        b.carga_variavel *= 4
    assert _importar(p, e) == 4 and {x.parametros["chanfro_x"] for x in e.ligacoes_metalicas} == {None}
    s, = _resultado(p, e).suportes
    assert s.ok and (s.detalhe.chapa.nervura.comprimento, *s.detalhe.chapa.nervura.chanfro) == pytest.approx((0.120, 0.060, 0.060))
    assert _importar(p, e) == 0


def test_chanfro_do_usuario_escolhe_a_nervura_em_que_cabe():
    p, e = _nas_vigas(3, continua=True)
    _por(p, e, **CENTRAL, c_nervura=120.0, t_nervura=8.0, chanfro_x=65.0)
    _criterio(p, "metalicas_suporte_nervura", cat.NERVURA_CENTRAL_SEMPRE)
    s, = _resultado(p, e).suportes
    assert s.ok and s.detalhe.chapa.nervura.chanfro == pytest.approx((0.065, 0.065))
    assert s.detalhe.chapa.nervura.comprimento == pytest.approx(0.080)


def test_a_dos_lados_que_vira_central_ganha_o_chanfro():
    p, e = _nas_vigas(3, continua=True)
    _por(p, e, nervura=lgm.COM_NERVURA)
    _criterio(p, "metalicas_suporte_nervura", cat.NERVURA_CENTRAL_SEMPRE)
    assert _importar(p, e) == 4
    assert {lgm.chanfros_da_nervura(x.parametros) for x in e.ligacoes_metalicas} == {(30.0, 30.0, 0.0)}
    for x in e.ligacoes_metalicas:                               # a central em que o usuário tirou o chanfro segue sem ele
        x.parametros["chanfro_x"] = 0.0
    assert _importar(p, e) == 0


def test_central_que_nao_precisa_sai_com_aviso():
    p, e = _nas_vigas(3, continua=True)
    _por(p, e, **CENTRAL)
    s, = _resultado(p, e).suportes
    assert s.detalhe.chapa.nervura is None and any("sai a nervura central que está no 3D em 4 suportes" in a for a in s.avisos)


def test_suporte_sem_nervura_de_projeto_antigo_segue_em_dia():
    p, e = _nas_vigas(3, continua=True)
    assert _importar(p, e) == 4
    for x in e.ligacoes_metalicas:
        x.parametros["chanfro_x"] = 0.0
        x.parametros.pop("gabarito")
    assert _importar(p, e) == 0


def test_fabricacao_conta_os_parafusos():
    p, e = _nas_vigas(3, continua=True)
    antes = sum(len(q.lugares) for q in e.parafusos_metalicos)
    _por(p, e, **CENTRAL)
    assert sum(len(q.lugares) for q in e.parafusos_metalicos) - antes >= 16
    assert fb.fabricacao(e).chapas


# --- a tela -----------------------------------------------------------------------------------------------------------
def test_painel_mostra_os_campos_da_central(janela):  # noqa: F811
    v = janela[0].abrir_vista_de_trabalho()
    v.usar(lgm.SUPORTE)
    q = v.painel_ligacao
    vale = lambda nervura: lgm.valendo(lgm.SUPORTE, {**lgm.padroes(lgm.SUPORTE), "nervura": nervura})  # noqa: E731
    assert "gabarito" in q.campos
    assert {"gabarito", "chanfro_x", "t_nervura"} <= set(vale(lgm.NERVURA_CENTRAL))
    assert "gabarito" not in vale(lgm.COM_NERVURA) and "chanfro_x" not in vale(lgm.SEM_NERVURA)
