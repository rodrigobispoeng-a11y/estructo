"""AS.4k: a calculadora e as «Ligações do projeto» com joelho dos dois lados do pilar."""
from __future__ import annotations

import math

import pytest
from test_joelho_dois_lados_3d_as4k import PILAR, S, dois_vaos
from test_joelho_e_cumeeira_as4h import VIGA

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.modelo import ligacoes_projeto as lgp


@pytest.fixture
def c(qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    w = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(w)
    w.tipo.setCurrentIndex(w.tipo.findData(lt.JOELHO))
    return w


def test_ligar_os_dois_lados_poe_a_chapa_em_pe(c):
    c.posicao_chapa.setCurrentIndex(c.posicao_chapa.findData(po.DIAGONAL))
    c.dois_lados.setChecked(True)
    p = c.dados()
    assert p.outra is not None and p.portico.chapa == po.VERTICAL == p.outra.portico.chapa and c.posicao_chapa.count() == 1
    assert p.outra.portico.angulo == p.portico.angulo
    assert c.fim_pilar.findData(po.INCLINADO) < 0
    lt.montar(p)
    c.dois_lados.setChecked(False)
    assert c.dados().outra is None and c.posicao_chapa.count() == 3


def test_cada_viga_com_a_sua_inclinacao_e_o_pilar_em_comum(c):
    c.dois_lados.setChecked(True)
    c.trocar_lado(True)
    c.inclinacao.setValue(-10.0)
    c.rebaixo.setValue(40.0)
    c.sobra_pilar.setValue(25.0)                            # a ponta do pilar é da ligação toda, com qualquer viga à vista
    p = c.dados()
    assert (p.portico.angulo, p.outra.portico.angulo) == pytest.approx((math.degrees(math.atan(0.1)), -math.degrees(math.atan(0.1))))
    assert p.outra.desnivel == 40.0 and p.portico.sobra_pilar == 25.0
    antes = gd.guardar(p)
    c.trocar_lado(False)
    assert c.inclinacao.value() == 10.0 and c.sobra_pilar.value() == 25.0 and gd.guardar(c.dados()) == antes
    c.trocar_lado(True)
    assert c.inclinacao.value() == -10.0 and gd.guardar(c.dados()) == antes


def test_trocar_o_tipo_com_duas_vigas(c):
    """Da chapa de topo com duas vigas ao joelho e à cumeeira, e de volta."""
    c.tipo.setCurrentIndex(c.tipo.findData(lt.TOPO))
    c.dois_lados.setChecked(True)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.JOELHO))
    assert c.dados().outra.portico is not None
    lt.montar(c.dados())
    c.tipo.setCurrentIndex(c.tipo.findData(lt.CUMEEIRA))
    assert c.dados().outra is None and not c.dois_lados.isChecked()
    c.tipo.setCurrentIndex(c.tipo.findData(lt.JOELHO))
    c.dois_lados.setChecked(True)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.SOLDADA))
    assert c.dados().outra is not None
    lt.montar(c.dados())


def test_memorial_descreve_a_outra(c):
    c.dois_lados.setChecked(True)
    texto = c._descrever_a_outra()
    assert "Inclinação de 10,0 %" in texto and "parafusos" in texto


@pytest.fixture
def j(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    g = dois_vaos(PILAR, VIGA, sobe=-S)
    for v in (g.V1, g.V2, g.V3):
        v.carga_permanente = 10.0
    janela.definir_projeto(g.projeto)
    janela.g = g
    yield janela
    janela.ligacoes.fechar()


def test_do_projeto_cada_lado_com_o_angulo_do_no(j):
    e = j.projeto.edificios[0]
    j.ligacoes.abrir_lista().sugerir_bt.click()
    x = next(x for x in e.ligacoes_projeto if x.dois_detalhes)
    assert x.no == lgp.JOELHO
    j.ligacoes.abrir(x.id)
    v = j.ligacoes.calculadoras[x.id]
    p = gd.ler(x.entrada)
    for outro in (False, True, False):
        v.calc.trocar_lado(outro)
        q = v.calc.dados()
        assert (q.portico.angulo, q.outra.portico.angulo, q.outra.desnivel) == (p.portico.angulo, p.outra.portico.angulo, p.outra.desnivel)
        assert (q.viga.secao.h, q.outra.viga.secao.h) == (p.viga.secao.h, p.outra.viga.secao.h)
        assert not v.mudada, outro
    assert "cada uma com o seu detalhe" in v.calc.faixa.texto.text() and "Não vai ao 3D" not in v.calc.faixa.texto.text()


# --- o detalhe em DXF ---------------------------------------------------------------------------------------------------
def _quadros_do_corte(p):
    import numpy as np

    from estructo.aco import ligacao_mef as lm
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    g = lt.montar(p)
    caso = lm.ResultadoCaso("ELU 1", 1.0, "", *(np.zeros(0),) * 3, {}, {}, np.zeros(6), 0.0)
    doc = de.documento(lm.Resultado(g, np.zeros(0), np.zeros(0), np.zeros(0), [caso], []), "LG1", de.perfis_dos(p))
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"], g, de


def test_vigas_iguais_tem_um_corte_so_e_as_diferentes_dois():
    from test_joelho_dois_lados_as4k import dois
    textos, _g, _de = _quadros_do_corte(dois())
    assert "CORTE A-A" in textos and "CORTE B-B" not in textos
    textos, g, de = _quadros_do_corte(dois(5.0, -5.0, desnivel=20.0))
    assert "CORTE A-A" in textos and "CORTE B-B" in textos
    # o corte B-B passa rente à chapa da outra viga, do lado dela, olhando para o pilar
    vista, ponto = de._corte_do_outro_lado(g)
    x = g.peca("Chapa de topo (outro lado)").poligonos[0][:, 0].mean()
    assert ponto[0] < x < 0 and ponto[0] == pytest.approx(x - g.peca("Chapa de topo (outro lado)").t / 2, abs=0.003)
    assert vista.fundo[0] == pytest.approx(1.0)
