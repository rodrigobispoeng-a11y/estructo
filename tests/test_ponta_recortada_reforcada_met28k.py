"""MET.28k: chapas dos dois lados da alma na ponta recortada da viga em viga, para a torção (D-4048), na calculadora, no ajuste, no detalhe e no 3D.

Medidas do catálogo, em mm: W 410 × 38,8 (d 399, bf 140, tw 6,4, tf 8,8), W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7) e W 200 × 15,0 (d 200, bf 100, tw 4,3, tf 5,2)."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from test_cantoneiras_na_alma_met28d import dimensionada_no
from test_ligacoes_do_projeto_met29 import do_projeto, galpao, importar, macro
from test_ligacoes_do_projeto_met29d import W20, com_viga_em_viga, na_entrada, na_v1
from test_soldas_do_modelo_met25b import _ret, _soldar

from estructo.aco import ligacao_guardada as lgu
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacao_metalica_desenho as dsn
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps

A, W31, W41 = "ASTM A572 Gr. 50", "W 310 × 38,7", "W 410 × 38,8"
ESQ, DIR = "Reforço da alma, esquerdo", "Reforço da alma, direito"


def _sugerida(viga: str = W41, apoio: str = W41, t: float = 2.76, vz: float = -19.2) -> lt.Parametros:
    p = lt.sugerir(lt.TOPO, lgu.barra("Viga", viga, A), lgu.barra("Viga de apoio", apoio, A), apoio=lt.VIGA)
    p.casos = {"A": (0.0, 0.0, vz, t, 0.0, 0.0)}
    return p


# --- as medidas ---------------------------------------------------------------------------------------------------------
def test_onde_ficam_as_chapas():
    """W 410 em W 410: 20 mm tirados em cima e embaixo deixam 399 − 40 = 359 de alma; menos 6 da perna e 2 de sobra de cada lado, 343 → 340 mm. No comprimento,
    da chapa de topo de 9,5 até 80 do recorte mais 200: 270,5 → 275. Cada chapa encosta na alma: (6,4 + 6,3)/2 = 6,35 do meio dela."""
    p = lt.com_reforco(_sugerida())
    assert (p.reforco, p.reforco_comprimento) == (6.3, 200.0) and p.solda_alma * math.sqrt(2) == pytest.approx(6.0)
    g = lt.montar(p)
    face = 1000 * p.pilar.secao.tw / 2
    for nome, y in ((ESQ, -6.35), (DIR, 6.35)):
        q = 1000 * g.peca(nome).poligonos[0]
        assert (np.ptp(q[:, 2]), np.ptp(q[:, 0])) == pytest.approx((340.0, 275.0), abs=0.01)
        assert q[:, 0].min() == pytest.approx(face + 9.5, abs=0.01) and q[:, 1] == pytest.approx([y] * 4, abs=0.05) and q[:, 2].mean() == pytest.approx(0.0, abs=0.01)
    # sem as mesas, só as chapas se soldam na de topo; na alma, nas três bordas livres
    na_chapa = [s for s in g.soldas if s.na == "Chapa de topo"]
    assert sorted(s.de for s in na_chapa) == [DIR, ESQ] and sum(s.na == "Viga alma" for s in g.soldas) == 6
    lm.malhar(g)


def test_com_a_mesa_de_baixo_a_chapa_para_antes_do_raio():
    p = lt.com_reforco(_sugerida(W31))
    s = p.viga.secao
    assert p.recorte_cima == 20 and p.recorte_baixo == 0
    baixo, cima = lt.altura_do_reforco(p)
    livre = -s.h / 2 + s.mesas[1][1] + s.raio if s.mesas else -s.h / 2 + s.tf + s.raio
    assert baixo >= livre + 0.008 - 1e-9 and cima <= s.h / 2 - 0.020 - 0.008 + 1e-9 and 1000 * (cima - baixo) % 5 == pytest.approx(0.0, abs=1e-6)
    g = lt.montar(p)
    assert not any(q.de == "Viga alma" for q in g.soldas) and sum(q.de == "Viga mesa inferior" for q in g.soldas) == 3


@pytest.mark.parametrize("mudar, motivo", (({"tipo": lt.CHAPA_SIMPLES}, ""), ({"recorte_cima": 0.0, "recorte_baixo": 0.0, "desnivel": 60.0, "sobra_sup": 10.0, "sobra_inf": 10.0}, "ponta recortada"),
                                           ({"reforco_comprimento": 40.0}, "50 mm")))
def test_so_na_ponta_recortada_com_chapa_de_topo(mudar, motivo):
    p = replace(lt.com_reforco(_sugerida("W 200 × 15,0" if "desnivel" in mudar else W41)), **mudar)
    if not motivo:
        assert not lt.pode_reforcar(p) and not any("Reforço" in q.nome for q in lt.montar(replace(lt.sugerir(lt.CHAPA_SIMPLES, p.viga, p.pilar, apoio=lt.VIGA), casos=p.casos, reforco=6.3)).pecas)
        return
    with pytest.raises(lm.LigacaoInvalida, match=motivo):
        lt.montar(p)


def test_guarda_e_le():
    p = lt.com_reforco(_sugerida(), 8.0)
    q = lgu.ler(lgu.guardar(p, 5.0, 6.0))
    assert (q.reforco, q.reforco_comprimento) == (8.0, 200.0)
    d = lgu.guardar(p, 5.0, 6.0)
    d.pop("reforco"), d.pop("reforco_comprimento")           # a de antes de o reforço existir
    assert lgu.ler(d).reforco == 0.0


# --- a resistência ------------------------------------------------------------------------------------------------------
@pytest.mark.lento
def test_a_alma_sem_as_mesas_cede_com_a_torcao_plastica_dela():
    """Sem as mesas, a ponta de 359 × 6,4 torce como uma chapa fina. Pela analogia do monte de areia (Nadai; Timoshenko e Goodier, Theory of Elasticity, 3ª ed., seção
    de torção plástica), Tp = τy·t²·(3h − t)/6, com τy = 313,6/√3 = 181,1 MPa: 181,1 · 6,4² · (3 · 359 − 6,4)/6 = 1,32 kN·m. Na elevação a ponta é curta, 80 mm, e os dois
    fins dela presos travam o empenamento, então a análise dá mais que isso. Com as chapas, o equilíbrio é o de
    1,5 kN·m; os 2,76, que passavam com o trecho solto, não passam com a viga comprida (D-4379)."""
    tp = 313.6 / math.sqrt(3) * 6.4 ** 2 * (3 * 359 - 6.4) / 6 / 1e6
    assert tp == pytest.approx(1.32, abs=0.01)
    sem = lm.calcular(lt.montar(_sugerida(vz=0.0)), rigidez=False).casos[0]
    assert "plástica" in sem.parada and tp < 2.76 * sem.fator < 1.6 * tp
    r = lm.calcular(lt.montar(lt.com_reforco(_sugerida(t=1.5, vz=0.0))), rigidez=False)
    assert r.ok
    # equilíbrio: as pontas presas da viga de apoio devolvem a torção inteira
    f = r.casos[0].reacoes.reshape(-1, 6)
    assert np.cross(r.nos, f[:, :3])[:, 0].sum() + f[:, 3].sum() == pytest.approx(-1.5, abs=0.02)


@pytest.mark.lento
def test_o_cortante_passa_pelas_chapas():
    """Sem cordão da alma na chapa de topo, os dois das chapas, de 340 mm, levam os 60 kN: o trecho de 60 mm mais carregado de cada um tem pelo menos a média,
    60 / (2 · 340) · 60 = 5,3 kN."""
    r = lm.calcular(lt.montar(replace(lt.com_reforco(_sugerida(t=0.0, vz=-60.0)), elemento=60.0)), rigidez=False)
    assert r.ok
    na_chapa = [r.casos[0].soldas[s.nome] for s in r.ligacao.soldas if s.na == "Chapa de topo"]
    assert len(na_chapa) == 2 and all(v.trecho == pytest.approx(60, abs=6) and 5.2 * v.trecho / 60 < v.forca < 20 for v in na_chapa)


# --- o ajuste -----------------------------------------------------------------------------------------------------------
@pytest.mark.lento
def test_o_ajuste_reforca_a_alma_que_cede():
    """As chapas vão de 200 a 300 mm desde a MET.28r2: a referência, sem a continuação da viga, está em `test_as_chapas_de_200_nao_bastam_com_a_viga_comprida` (D-4379)."""
    a = aj.ajustar(_sugerida("W 200 × 26,6", t=1.5, vz=-40.0), 5.0, 6.0)
    assert a.ok and a.parametros.reforco == 6.3 and a.parametros.furos == _sugerida("W 200 × 26,6").furos
    assert [(m.o_que, m.antes, m.depois) for m in a.mudancas] == [("Perna da solda da alma", "5 mm", "6 mm"), ("Chapas na alma recortada", "sem", "6,3 mm"),
                                                              ("Chapas da alma além do recorte", "200 mm", "300 mm")]


def test_o_ajuste_alonga_as_chapas_e_so_mexe_na_ponta_recortada():
    a = aj._Ajustador(lt.com_reforco(_sugerida()))
    pecas, soldas = a._donos()
    assert pecas[ESQ] == pecas[DIR] == (0, "reforco") and soldas[f"{ESQ}, ponta"] == (0, "solda_alma")
    assert not a._reforcar("Viga mesa superior", "teste") and a._reforcar("Viga alma", "teste") and a.p.reforco_comprimento == 250.0
    for _ in range(3):
        a.feitos = set()
        assert a._reforcar("Viga alma", "teste")
    a.feitos = set()
    assert not a._reforcar("Viga alma", "teste") and a.p.reforco_comprimento == 400.0
    simples = replace(lt.sugerir(lt.CHAPA_SIMPLES, a.p.viga, a.p.pilar, apoio=lt.VIGA), casos=a.casos)
    assert not aj._Ajustador(simples)._reforcar("Viga alma", "teste")


# --- vigas dos dois lados, o detalhe e o 3D -----------------------------------------------------------------------------
def test_vigas_dos_dois_lados_cada_uma_com_as_chapas_dela():
    p = _sugerida()
    q = lt.sugerir_outra(p, lgu.barra("Viga", W31, A), 0.0)
    g = lt.montar(replace(lt.com_reforco(q), outra=lt.com_reforco(q.outra)))
    lm.malhar(g)
    assert sum(x.nome.startswith("Reforço da alma") for x in g.pecas) == 4 and sum(lt.OUTRO in x.nome and "Reforço" in x.nome for x in g.pecas) == 2


def test_o_detalhe_tem_as_chapas_na_lista_e_as_soldas_delas():
    g = lt.montar(lt.com_reforco(_sugerida()))
    linha = next(x for x in dsn.lista_de_materiais(g) if "Reforço" in x.descricao)
    # 0,34 × 0,275 × 6,3 × 7,85 = 4,62 kg cada
    assert (linha.n, linha.descricao) == (2, "Reforço da alma CH 6,3 x 275 x 340") and linha.peso == pytest.approx(2 * 4.62, abs=0.02)
    assert {(c.na, c.dois_lados, c.trechos) for c in dsn.cordoes(g)} == {("Chapa de topo", False, 1), ("Viga alma", False, 3)}


def test_importar_leva_as_chapas_no_mesmo_lugar():
    g = com_viga_em_viga()
    lugar = na_v1(g)[0]
    p = lt.com_reforco(na_entrada(lgp.VIGA, lt.TOPO, W20, W31))
    x = dimensionada_no(g, lgp.VIGA, p, [lugar.pecas])
    assert not importar(g).fora and il.situacao(g.e, x := do_projeto(g, x.id)).nome == il.NO_3D
    m = macro(g, x)
    v = m.parametros
    assert (v["reforcar"], v["t_reforco"], v["reforco_comprimento"], v["perna_reforco"]) == (True, 6.3, 200.0, 6.0) and not m.problema
    por = {k: next(c for c in g.e.chapas_metalicas if c.id == m.criadas[k]) for k in ("RA1", "RA2")}
    topo = max(q.pontos[0][2] if len(q.pontos[0]) > 2 else 4.0 for q in g.e.pavimentos[1].vigas)
    calculada = lt.montar(p).peca(ESQ).poligonos[0]
    for c in por.values():
        z = [c.origem[2] + a * c.u[2] + b * c.v[2] - topo + 0.100 for a, b in c.contorno]
        assert (min(z), max(z)) == pytest.approx((calculada[:, 2].min(), calculada[:, 2].max()), abs=1e-4) and c.espessura == 6.3
        a = np.array(c.contorno)
        assert np.ptp(a[:, 0]) == pytest.approx(np.ptp(calculada[:, 0]), abs=1e-6)
    soldas = {k: next(s for s in g.e.soldas_metalicas if s.id == m.criadas[k]) for k in ("S", "SR", "ST")}
    assert soldas["SR"].secundarias == soldas["ST"].secundarias == [c.id for c in por.values()] and soldas["ST"].principal == m.criadas["CH"]


# --- a tela -------------------------------------------------------------------------------------------------------------
# --- as soldas no modelo ------------------------------------------------------------------------------------------------
def _soldas_no_modelo(viga: str, forca: float):
    """(verificador, {S, SR ou ST: solda}, chapas) da viga em viga importada com o reforço, com `forca` para baixo, em kN, na ponta, no meio da alma junto da chapa de topo."""
    g = galpao()
    g.e.pavimentos[1].vigas.append(el.Viga(nome="V3", pontos=[(3.0, 0.0), (3.0, 5.0)], perfil=viga))
    x = dimensionada_no(g, lgp.VIGA, lt.com_reforco(na_entrada(lgp.VIGA, lt.TOPO, viga, W31)), [na_v1(g)[0].pecas])
    importar(g)
    por = macro(g, do_projeto(g, x.id)).criadas
    v = sm.Verificador(g.projeto, g.e, None)
    v.esforcos = object()                            # o que o pórtico daria entra direto em `_pontas`
    soldas = {k: next(s for s in g.e.soldas_metalicas if s.id == por[k]) for k in ("S", "SR", "ST") if k in por}
    meio = np.mean([c.a + c.b for k in ("RA1", "RA2") for c in v.das_soldas[(por["ST"], por[k])][0][4][0].cordoes], axis=0) / 2
    for no in [no for no in v.de if len(no) == 3 and no[0] == soldas["SR"].principal]:
        v._pontas[no] = ["ELU"], np.array([[0.0, 0.0, -forca]]), np.zeros((1, 3)), meio
    return v, soldas, por


def test_no_modelo_os_cordoes_das_duas_chapas_levam_a_forca_juntos():
    """W 310 sem as duas mesas, chapas de 250 mm: 60 kN / (2 · 0,250 m) = 120 kN/m no cordão da chapa de topo, igual nas duas."""
    v, soldas, por = _soldas_no_modelo(W31, 60.0)
    assert "S" not in soldas
    for chapa in ("RA1", "RA2"):
        r = v.uma(soldas["ST"], por[chapa])
        metal = next(c for c in r.conferencias if c.titulo == "Metal da solda")
        assert r.situacao == sm.ATENDE and r.comprimento == pytest.approx(250.0, abs=0.5) and metal.sd == pytest.approx(120.0, rel=0.01)
        assert v.uma(soldas["SR"], por[chapa]).situacao == sm.ATENDE
    v, soldas, por = _soldas_no_modelo(W31, 2000.0)
    assert v.uma(soldas["ST"], por["RA1"]).situacao == v.uma(soldas["SR"], por["RA2"]).situacao == sm.NAO_ATENDE


def test_no_modelo_a_alma_coberta_nao_conta_como_soldada():
    """W 200 com a mesa de baixo: na chapa de topo ficam os cordões da mesa e os das chapas, e nenhum em pé na alma, onde as chapas estão."""
    v, soldas, por = _soldas_no_modelo(W20, 20.0)
    (*_, feito), = v.das_soldas[(soldas["S"].id, por["CH"])]
    assert max(c.comprimento for c in feito[0].cordoes if abs((c.b - c.a)[2]) > 0.9 * c.comprimento) < 0.010
    assert v.uma(soldas["S"], por["CH"]).situacao == sm.ATENDE and v.uma(soldas["ST"], por["RA1"]).situacao == sm.ATENDE


@pytest.mark.parametrize("y", (0.05, 0.0077))
def test_nervuras_nas_mesas_nao_sao_chapas_da_alma(y):
    """Com uma nervura de cada lado do eixo, em cima e embaixo, a solda da barra na chapa de topo segue com a força inteira, e as das nervuras, sem esforço."""
    g = galpao()
    g.e.soldas_metalicas = []
    b = bm.BarraMetalica("B", inicio=(50.0, 0.0, 3.0), fim=(52.0, 0.0, 3.0), perfil=W31, funcao="Viga de cobertura")
    g.e.barras_metalicas.append(b)
    topo = _ret("CH", (50.0, 0.0, 3.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 0.30, 0.60, 16.0, ps.ATRAS)
    nervuras = [_ret(f"N{a}{k}", (50.05, k * y, 3.0 + a * 0.205), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.10, 0.10, 9.5) for a in (1, -1) for k in (1, -1)]
    g.e.chapas_metalicas += [topo, *nervuras]
    s = _soldar(g, b.id, topo.id, perna=6.0, lados=ps.CONTORNO)
    outras = [(_soldar(g, de, n.id, perna=6.0, lados=ps.DOIS_LADOS), n.id) for n in nervuras for de in (b.id, topo.id)]
    v = sm.Verificador(g.projeto, g.e, None)
    v.esforcos = object()
    v._da_ponta = lambda no, _casos=(): (["ELU"], np.array([[0.0, 0.0, -60.0]]), np.zeros((1, 3)), np.array([50.0, 0.0, 3.0]))
    r = v.uma(s, topo.id)
    assert r.situacao == sm.ATENDE and sm.FORCA_INTEIRA in r.avisos
    assert {v.uma(q, i).situacao for q, i in outras} == {sm.SEM_ESFORCO}


def test_no_perfil_soldado_as_chapas_livram_o_filete_da_alma():
    """VS 300 × 46, sem raio de laminado: a chapa desconta a perna do filete entre a mesa e a alma (3 mm), a mesma da macro do 3D."""
    p = lt.com_reforco(_sugerida("VS 300 × 46", "W 610 × 174,0"))
    s = p.viga.secao
    baixo, _cima = lt.altura_do_reforco(p)
    assert p.recorte_baixo == 0 and s.raio == 0
    assert baixo >= -s.h / 2 + s.tf + 0.003 + 0.008 - 1e-9


def test_na_tela_o_reforco_so_aparece_na_ponta_recortada(qtbot):
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.TOPO))
    c.apoio.setCurrentIndex(c.apoio.findData(lt.VIGA))
    form = c.secoes[cj.RECORTE].layout_conteudo.itemAt(0).layout()
    assert form.isRowVisible(c.reforco) and not form.isRowVisible(c.reforco_comprimento) and c.dados().reforco == 0.0
    c.reforco.setValue(6.3)
    assert form.isRowVisible(c.reforco_comprimento) and c.atualizar_previa(), c.erro.text()
    assert (c.dados().reforco, c.dados().reforco_comprimento) == (6.3, 200.0)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.CHAPA_SIMPLES))
    assert not form.isRowVisible(c.reforco) and c.dados().reforco == 0.0
