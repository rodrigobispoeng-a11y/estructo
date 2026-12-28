"""AS.4e: o I de altura variável na calculadora de ligação e no detalhe em DXF."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import ligacao_guardada as gu
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo_ui.janelas import calculadora_ligacao_metalica as cj

VIGA, PILAR = "IV 400/800 × 200 × 8 × 12,5", "IV 300/800 × 200 × 8 × 12,5"


@pytest.fixture
def calc(qtbot):
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    _escolher(c.tipo, lt.JOELHO)
    c._por_perfil(c.viga, VIGA)
    c._por_perfil(c.pilar, PILAR)
    return c


def _escolher(w, dado) -> None:
    assert w.findData(dado) >= 0
    w.setCurrentIndex(w.findData(dado))


def test_perfil_variavel_pede_a_ponta_e_o_comprimento(calc):
    """No joelho a altura de partida é a maior das duas; o comprimento de 8 m dá 0,4/8 = 0,05 m/m."""
    calc.comprimento_viga.setValue(8.0)
    p = calc.dados()
    assert (p.viga.secao.h, p.pilar.secao.h) == pytest.approx((0.800, 0.800)) and p.viga.cone == pytest.approx(-0.05)
    assert calc.atualizar_previa(), calc.erro.text()
    form = calc.secoes[cj.VIGA].layout_conteudo.itemAt(0).layout()
    assert all(form.isRowVisible(w) for w in (calc.variavel_viga, calc.ponta_viga, calc.comprimento_viga))
    _escolher(calc.ponta_viga, 0)
    assert calc.dados().viga.secao.h == pytest.approx(0.400) and calc.dados().viga.cone == pytest.approx(0.05)
    calc.viga.setCurrentText("W 360 × 44,6")
    assert calc.dados().viga.cone == 0.0 and not form.isRowVisible(calc.ponta_viga) and form.isRowVisible(calc.variavel_viga)
    assert calc.atualizar_previa(), calc.erro.text()


def test_misula_cortada_sai_da_lista(calc):
    assert calc.misula.findData(po.CORTADA) < 0 and calc.dados().portico.misula == po.NENHUMA
    _escolher(calc.misula, po.SOLDADA)
    assert calc.atualizar_previa(), calc.erro.text()
    calc.viga.setCurrentText("W 360 × 44,6")
    assert calc.misula.findData(po.CORTADA) >= 0


def test_na_base_entra_o_pe(calc):
    _escolher(calc.tipo, lt.BASE)
    assert calc.pilar.currentText() == PILAR and calc.dados().pilar.secao.h == pytest.approx(0.300)
    assert calc.atualizar_previa(), calc.erro.text()


def test_tipo_que_ainda_nao_aceita_diz_isso(calc):
    _escolher(calc.tipo, lt.TOPO)
    assert not calc.atualizar_previa() and "altura variável" in calc.erro.text()


def test_janela_de_medidas_poe_o_perfil_no_campo(calc, monkeypatch):
    from estructo_ui.janelas import perfil_variavel as pv
    monkeypatch.setattr(pv.JanelaPerfilVariavel, "exec", lambda self: self.campos[0].definir_valor(500) or self._atualizar() or 1)
    calc.variavel_viga.click()
    assert calc.viga.currentText() == "IV 500/800 × 200 × 8 × 12,5" and calc.dados().viga.secao.h == pytest.approx(0.800)


def test_abrir_o_que_se_guardou(calc, qtbot):
    """Todas as escolhas do joelho voltam aos campos: ponta, comprimento, inclinação, posição da chapa e fim do pilar."""
    calc.comprimento_pilar.setValue(7.5)
    calc.inclinacao.setValue(15)
    _escolher(calc.fim_pilar, po.INCLINADO)
    _escolher(calc.misula, po.SOLDADA)
    p = calc.dados()
    outra = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(outra)
    outra.abrir_dados(gu.ler(gu.guardar(p)), 5.0, 5.0)
    q = outra.dados()
    assert (q.viga, q.pilar) == (p.viga, p.pilar)
    assert (q.portico.fim, q.portico.misula, q.portico.chapa) == (po.INCLINADO, po.SOLDADA, po.VERTICAL)
    assert q.portico.angulo == pytest.approx(math.degrees(math.atan(0.15)), abs=1e-3)
    assert q.furos.posicoes == p.furos.posicoes


@pytest.mark.parametrize("tipo, k", [(lt.JOELHO, {}), (lt.JOELHO, {"chapa": po.HORIZONTAL}), (lt.JOELHO, {"chapa": po.DIAGONAL}), (lt.CUMEEIRA, {"angulo": -5.71, "chapa": po.DIAGONAL}), (lt.BASE, {})])
def test_detalhe_traz_o_perfil_inteiro(tipo, k):
    aco = lm.Aco("aço", 345.0, 450.0)
    viga, pilar = lt.barra_do_perfil("Viga", VIGA, aco, 1, 6.0), lt.barra_do_perfil("Pilar", PILAR, aco, int(tipo != lt.BASE), 6.0)
    p = lt.sugerir(lt.BASE, None, pilar) if tipo == lt.BASE else po.sugerir(tipo, viga, pilar, po.Portico(**k))
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 60.0, 0.0)}
    caso = lm.ResultadoCaso("ELU 1", 1.0, "", *(np.zeros(0),) * 3, {}, {}, np.zeros(6), 0.0)
    doc = de.documento(lm.Resultado(lt.montar(p), np.zeros(0), np.zeros(0), np.zeros(0), [caso], []), "LM1", de.perfis_dos(p))
    t = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert any("300/800" in x for x in t) or tipo == lt.CUMEEIRA
    assert any("400/800" in x for x in t) or tipo == lt.BASE
