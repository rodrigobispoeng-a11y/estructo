"""MET.14h: joelho e cumeeira no detalhe em DXF e na calculadora. O cálculo é conferido em test_ligacao_portico_met14h.py; aqui, medidas do desenho e dos campos,
com as contas à mão nas docstrings."""
from __future__ import annotations

import math
import re
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo_ui.janelas import calculadora_ligacao_metalica as cj

ACO = lm.Aco("aço", 345.0, 450.0)
VIGA, PILAR = lt.Barra("Viga", se.secao("W 360 × 44,6"), ACO), lt.Barra("Pilar", se.secao("W 360 × 64,0"), ACO)


def _p(tipo: str, **k) -> lt.Parametros:
    base = po.Portico() if tipo == lt.JOELHO else po.Portico(angulo=-po.INCLINACAO_USUAL, chapa=po.DIAGONAL)
    p = po.sugerir(tipo, VIGA, PILAR, replace(base, **k))
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 60.0, 0.0)}
    return p


def _textos(p: lt.Parametros) -> list[str]:
    g = lt.montar(p)
    caso = lm.ResultadoCaso("ELU 1", 1.0, "", *(np.zeros(0),) * 3, {}, {}, np.zeros(6), 0.0)
    doc = de.documento(lm.Resultado(g, np.zeros(0), np.zeros(0), np.zeros(0), [caso], []), "LM1", de.perfis_dos(p))
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def test_misula_cortada_e_uma_peca_so_com_o_peso_do_perfil():
    """Cumeeira simétrica: as duas mísulas são a mesma peça (um T é igual ao seu espelho). Peso de uma, à mão: mesa b·tf no comprimento dela e alma tw na área do quadrilátero
    entre a viga e a mesa, 7.850 kg/m³."""
    p = _p(lt.CUMEEIRA, angulo=0.0, angulo_outro=0.0)
    q, s = p.portico, p.viga.secao
    m = next(x for x in de.posicoes(lt.montar(p)) if x.nome == po.MISULA)
    assert m.n == 2 and m.na_etiqueta == "Mísula de W 360x44,6"
    h, comp = q.misula_h / 1000 - s.tf / 2, q.misula_l / 1000
    corte = 1 - po.NARIZ / h
    alma = (h + po.NARIZ) / 2 * corte * comp
    assert m.peso == pytest.approx(7850 * (s.b * s.tf * math.hypot(h, comp) + s.tw * alma), rel=0.02)


def test_detalhe_da_inclinacao_do_comprimento_e_da_solda_em_angulo():
    """10 % na barra; comprimento da mísula, da chapa à ponta; e a nota da mesa da mísula, que chega à viga a 18°, com a garganta de 5 mm da perna de 7."""
    p = _p(lt.JOELHO)
    t = _textos(p)
    assert "W 360x44,6  i = 10 %" in t and "W 360x64,0" in t
    assert de._mm(p.portico.misula_l / 1000) in t
    garganta = de._num(round(p.solda_mesa, 1))
    assert any(x.startswith("Mesa da mísula:") for x in t) and f"usar penetração parcial com garganta efetiva de {garganta} mm no lugar do filete." in t
    assert any(x.endswith(" - Mísula de W 360x44,6") for x in t)


@pytest.mark.parametrize("tipo, k", [(lt.JOELHO, {"chapa": po.DIAGONAL, "misula": po.NENHUMA}), (lt.JOELHO, {"chapa": po.HORIZONTAL}),
                                     (lt.CUMEEIRA, {"angulo": 20.0, "angulo_outro": 0.0, "misula": po.NENHUMA})])
def test_corte_da_chapa_inclinada_e_paralelo_a_ela(tipo, k):
    """A chapa sai em verdadeira grandeza no corte: os lados dela no papel são os do contorno; e os furos da chapa solta ficam às distâncias digitadas."""
    p = _p(tipo, **k)
    g = lt.montar(p)
    vista, _ = de._plano_do_corte(g)
    chapa = g.peca("Chapa de topo").poligonos[0]
    no_papel = np.array([vista.no_papel(x) for x in chapa])
    assert np.linalg.norm(np.roll(no_papel, -1, axis=0) - no_papel, axis=1) == pytest.approx(np.linalg.norm(np.roll(chapa, -1, axis=0) - chapa, axis=1))
    furos = next(x for x in de.posicoes(g) if x.nome == "Chapa de topo").folhas[0].furos
    eixo = max((0, 1), key=lambda i: len({round(f[i], 4) for f in furos}))
    vistos, dados = sorted({round(1000 * f[eixo], 1) for f in furos}), sorted({z for _, z in p.furos.posicoes})
    assert np.diff(vistos) == pytest.approx(np.diff(dados), abs=0.11) or np.diff(vistos)[::-1] == pytest.approx(np.diff(dados), abs=0.11)


@pytest.mark.parametrize("tipo, k", [(lt.JOELHO, {"angulo": a}) for a in (-30.0, -20.0, 0.0, 30.0)] + [
    (lt.JOELHO, {"chapa": po.HORIZONTAL}), (lt.JOELHO, {"chapa": po.HORIZONTAL, "parafusada": False}), (lt.JOELHO, {"chapa": po.DIAGONAL, "misula": po.NENHUMA}),
    (lt.CUMEEIRA, {"misula_lado": po.DOIS_LADOS})])
def test_corte_cota_a_barra_onde_ela_se_solda(tipo, k):
    """Na peça em que se solda, a barra de altura h, a φ da perpendicular, ocupa h/cos φ, e a mísula soma a altura dela. A chapa passa as sobras digitadas."""
    p = _p(tipo, **k)
    fi, q, h = po.angulos(p)[0], p.portico, (p.pilar if k.get("chapa") == po.HORIZONTAL else p.viga).secao.h
    t, lados = _textos(p), 0 if q.misula == po.NENHUMA else 2 if q.misula_lado == po.DOIS_LADOS else 1
    barra = h / math.cos(fi)
    assert de._mm(barra) in t
    total = barra + lados * q.misula_h / 1000
    if q.chapa == po.DIAGONAL and tipo == lt.JOELHO:        # e a chapa cobre também o pilar, que chega com outro ângulo
        # cada barra encosta na face da chapa dela, a 16 mm da junta: o meio dela desce ou sobe 16 · tan φ
        lados_ = [(p.t_chapa / 1000 * math.tan(v), x.secao.h / 2 / math.cos(v)) for v, x in zip(po.angulos(p), (p.viga, p.pilar))]
        total = max(m + a for m, a in lados_) - min(m - a for m, a in lados_)
    total += (p.sobra_sup + p.sobra_inf) / 1000 if q.parafusada else 0.0
    assert min(abs(float(x.replace(",", ".")) - 1000 * total) for x in t if re.fullmatch(r"[\d,]+", x)) < 0.15


@pytest.fixture
def calc(qtbot):
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.JOELHO))
    return c


def _escolher(w, dado) -> None:
    assert w.findData(dado) >= 0
    w.setCurrentIndex(w.findData(dado))


def test_campos_chegam_ao_calculo(calc):
    """Inclinação em %: 20 % são atan(0,2) = 11,31°."""
    calc.inclinacao.setValue(20)
    calc.misula_perfil.setCurrentText("W 410 × 46,1")
    calc.misula_l.setValue(800)
    calc.diagonal.setValue(9.5)
    q = calc.dados().portico
    assert q.angulo == pytest.approx(11.31, abs=0.005) and q.misula_perfil.nome == "W 410 × 46,1" and (q.misula_l, q.diagonal) == (800, 9.5)
    assert calc.atualizar_previa(), calc.erro.text()
    assert {"Mísula, alma", "Diagonal do painel esquerdo", "Chapa de fechamento"} <= {p.nome for p in calc._malha[0].pecas}


def test_arranjo_muda_a_arvore_e_o_que_se_pede(calc):
    assert {cj.PORTICO, cj.MISULA, cj.CHAPA, cj.PARAFUSOS, cj.ENRIJECEDORES} <= set(calc._itens)
    _escolher(calc.posicao_chapa, po.DIAGONAL)              # sem mísula nem enrijecedor, e a mísula volta com a chapa em pé
    assert not {cj.MISULA, cj.ENRIJECEDORES} & set(calc._itens) and calc.dados().portico.misula == po.NENHUMA
    assert calc.atualizar_previa(), calc.erro.text()
    _escolher(calc.posicao_chapa, po.HORIZONTAL)
    assert calc.fim_pilar.count() == 1 and "Enrijecedores da viga" in calc._itens[cj.ENRIJECEDORES].text(0)
    assert calc.dados().portico.misula == po.CORTADA and calc.atualizar_previa(), calc.erro.text()
    _escolher(calc.posicao_chapa, po.VERTICAL)
    _escolher(calc.junta, "soldada")
    assert not {cj.CHAPA, cj.PARAFUSOS} & set(calc._itens) and not calc.dados().furos.posicoes
    assert calc.atualizar_previa(), calc.erro.text()
    _escolher(calc.tipo, lt.CUMEEIRA)
    assert [calc.posicao_chapa.itemData(i) for i in range(calc.posicao_chapa.count())] == list(po.CHAPAS_DA_CUMEEIRA)
    assert cj.PILAR not in calc._itens and "Chapa do canto" in calc._itens[cj.CHAPA].text(0)
    assert calc.atualizar_previa(), calc.erro.text()
    _escolher(calc.tipo, lt.TOPO)                           # e nada disso fica para os outros tipos
    assert calc.dados().portico is None and not {cj.PORTICO, cj.MISULA} & set(calc._itens) and calc.atualizar_previa()


def test_cumeeira_abre_com_as_duas_aguas_descendo(calc):
    calc.inclinacao.setValue(15)
    _escolher(calc.tipo, lt.CUMEEIRA)
    q = calc.dados().portico
    assert q.angulo == q.angulo_outro == pytest.approx(-po.INCLINACAO_USUAL) and q.chapa == po.DIAGONAL
    _escolher(calc.tipo, lt.JOELHO)
    assert calc.dados().portico.angulo == pytest.approx(po.INCLINACAO_USUAL) and calc.dados().portico.chapa == po.VERTICAL


def test_soldada_nao_leva_nervura_nem_ponta_inclinada(calc):
    calc.nervura.setValue(8)
    _escolher(calc.fim_pilar, po.INCLINADO)
    _escolher(calc.junta, "soldada")
    q = calc.dados().portico
    assert q.nervura == 0 and q.fim == po.RETO and calc.fim_pilar.findData(po.INCLINADO) < 0
    assert calc.atualizar_previa(), calc.erro.text()
    _escolher(calc.junta, "parafusada")
    assert calc.fim_pilar.findData(po.INCLINADO) >= 0 and calc.dados().portico.nervura == 0


def test_cumeeira_soldada_calculada_pela_janela(calc):
    _escolher(calc.tipo, lt.CUMEEIRA)
    _escolher(calc.junta, "soldada")
    _escolher(calc.misula, po.NENHUMA)
    assert calc.calcular(), calc.erro.text()
    assert not calc.abas.isTabVisible(calc.abas.indexOf(calc.parafusos)) and "D-3350" in calc.nota.text()
    assert len(calc.documentos_do_detalhe()) == 1
