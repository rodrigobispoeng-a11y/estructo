"""MET.14l: as emendas de pilar e de cantoneira na calculadora. O cálculo é conferido em test_ligacao_emendas_met14l.py."""
from __future__ import annotations

import numpy as np
import pytest

from estructo.aco import ligacao_emendas as em
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo_ui.janelas import calculadora_ligacao_emendas as ce
from estructo_ui.janelas import calculadora_ligacao_metalica as cj
from estructo_ui.janelas import vista_ligacao as vl

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)


@pytest.fixture()
def janela(qapp):
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    yield c
    c.deleteLater()


def _por(c, w, dado) -> None:
    w.setCurrentIndex(w.findData(dado))
    assert w.currentData() == dado


def _visivel(c, secao: str, w) -> bool:
    return c.secoes[secao].layout_conteudo.itemAt(0).layout().isRowVisible(w)


def _iguais(q: lt.Parametros, p: lt.Parametros) -> None:
    """O que a tela devolve é o que se escreveu nela, até a casa que os campos mostram."""
    assert q.emenda == p.emenda
    for a, b in ((q.furos, p.furos), (q.furos_mesa, p.furos_mesa)):
        assert (a.d == b.d or not b.posicoes) and np.array(sorted(a.posicoes)) == pytest.approx(np.array(sorted(b.posicoes)), abs=0.06)
    p.casos = p.casos or q.casos
    g, h = lt.montar(p), lt.montar(q)
    assert [x.nome for x in g.pecas] == [x.nome for x in h.pecas] and [b.nome for b in g.parafusos] == [b.nome for b in h.parafusos]
    assert [x.t for x in g.pecas] == pytest.approx([x.t for x in h.pecas], abs=6e-5)


def test_escolher_a_emenda_de_pilar_parte_de_dois_perfis_iguais(janela):
    """A viga de partida, W 310, não se emenda no pilar W 250: o pilar de cima parte do perfil do de baixo, e a viga volta ao perfil dela quando o tipo volta."""
    antes = janela.viga.currentText()
    _por(janela, janela.tipo, lt.EMENDA_PILAR)
    p = janela.dados()
    assert (p.viga.nome, p.pilar.nome) == ("Pilar de cima", "Pilar de baixo") and p.viga.secao.nome == p.pilar.secao.nome
    assert janela.atualizar_previa(), janela.erro.text()
    _iguais(p, lt.sugerir(lt.EMENDA_PILAR, p.viga, p.pilar, emenda=em.Emenda(t_dentro=p.emenda.t_dentro)))
    _por(janela, janela.tipo, lt.TOPO)
    assert janela.viga.currentText() == antes and janela.dados().viga.nome == "Viga"


def test_escolher_a_emenda_de_cantoneira_lista_cantoneiras_e_so_pede_a_normal(janela):
    _por(janela, janela.tipo, lt.EMENDA_L)
    p = janela.dados()
    assert p.viga.secao.forma == "L" and p.pilar is None
    assert janela._nomes_dos_esforcos() == ["N"] and janela.casos.columnCount() == 2 and p.casos == {"ELU 1": pytest.approx((80.0,), rel=1e-3)}
    assert cj.PILAR not in janela._itens and cj.SOLDAS not in janela._itens
    assert janela.atualizar_previa(), janela.erro.text()
    _por(janela, janela.tipo, lt.EMENDA_PILAR)
    assert janela.casos.columnCount() == 7 and janela.dados().viga.secao.forma == "I"


@pytest.mark.parametrize("como", em.DA_CANTONEIRA)
def test_cada_emenda_de_cantoneira_desenha_a_previa(janela, como):
    _por(janela, janela.tipo, lt.EMENDA_L)
    _por(janela, janela.emenda.barra, como)
    assert janela.atualizar_previa(), janela.erro.text()
    assert (cj.CHAPA in janela._itens) is (como != em.TRASPASSE)
    assert _visivel(janela, cj.CHAPA, janela.folga) is (como != em.TRASPASSE)
    p = janela.dados()
    _iguais(p, lt.sugerir(lt.EMENDA_L, p.viga, None, emenda=p.emenda))


def test_cada_escolha_do_pilar_mostra_os_campos_dela(janela):
    _por(janela, janela.tipo, lt.EMENDA_PILAR)
    q = janela.emenda
    assert _visivel(janela, ce.EMENDA, q.encostadas) and not _visivel(janela, ce.EMENDA, q.t_dentro) and not _visivel(janela, ce.EMENDA, q.barra)
    assert not _visivel(janela, cj.CHAPA, janela.folga) and _visivel(janela, cj.CHAPA, janela.t_tala) and cj.SOLDAS not in janela._itens
    q.encostadas.setChecked(False)
    assert _visivel(janela, cj.CHAPA, janela.folga) and janela.folga.value() == 10
    _por(janela, q.mesas, em.DENTRO)
    assert _visivel(janela, ce.EMENDA, q.t_dentro) and not _visivel(janela, cj.CHAPA, janela.t_tala)
    q.alma.setChecked(False)
    assert not _visivel(janela, cj.CHAPA, janela.t_chapa) and not _visivel(janela, cj.PARAFUSOS, janela.colunas)
    assert janela.atualizar_previa(), janela.erro.text()
    _por(janela, q.como, em.CHAPAS)
    assert cj.SOLDAS in janela._itens and _visivel(janela, cj.CHAPA, janela.placa_x) and _visivel(janela, cj.PARAFUSOS, janela.gabarito)
    assert not _visivel(janela, cj.PARAFUSOS, janela.mesa_colunas)
    assert janela.atualizar_previa(), janela.erro.text()


def test_os_outros_tipos_voltam_aos_rotulos_deles(janela):
    rotulo = lambda w: janela.secoes[cj.PARAFUSOS].layout_conteudo.itemAt(0).layout().labelForField(w).text()  # noqa: E731
    _por(janela, janela.tipo, lt.EMENDA_TALAS)
    campos = janela.alturas, janela.colunas, janela.mesa_colunas, janela.gabarito_mesa, janela.gabarito
    antes, dicas = [rotulo(w) for w in campos], [w.toolTip() for w in campos]
    for t in ce.TIPOS:
        _por(janela, janela.tipo, t)
    _por(janela, janela.tipo, lt.EMENDA_TALAS)
    assert [rotulo(w) for w in campos] == antes and [w.toolTip() for w in campos] == dicas
    assert janela.secoes[cj.CHAPA].rotulo.text() == "Chapa"


def test_pilar_que_nao_cabe_avisa_e_diz_o_que_fazer(janela):
    _por(janela, janela.tipo, lt.EMENDA_PILAR)
    janela.pilar.setCurrentText("W 310 × 97,0")
    assert not janela.atualizar_previa() and "chapas de topo" in janela.erro.text()
    _por(janela, janela.emenda.como, em.CHAPAS)
    assert janela.atualizar_previa(), janela.erro.text()


@pytest.mark.parametrize("cima,baixo,escolhas", [("W 310 × 38,7", "W 310 × 52,0", {"alinhado": em.DIREITA, "encostadas": False}), ("W 310 × 97,0", "W 310 × 97,0", {"mesas": em.DUPLAS}),
                                                 ("W 250 × 73,0", "W 310 × 97,0", {"como": em.CHAPAS}), ('L 4" × 3/8"', "", {"barra": em.L_DUPLA})])
def test_a_ligacao_guardada_abre_igual(janela, cima, baixo, escolhas):
    tipo = lt.EMENDA_PILAR if baixo else lt.EMENDA_L
    b = lambda n, s: lt.Barra(n, se.secao(s), ACO)  # noqa: E731
    p = lt.sugerir(tipo, b(ce.NOMES[tipo][0], cima), b(ce.NOMES[tipo][1], baixo) if baixo else None, emenda=em.Emenda(**escolhas))
    p.casos = {"ELU 1": (-200.0, 0.0, 10.0, 0.0, 20.0, 0.0) if baixo else (55.0,)}
    janela.abrir_dados(p, 5.0, 6.0)
    q = janela.dados()
    assert q.casos == p.casos
    _iguais(q, p)


def test_os_calcos_aparecem_no_3d(janela):
    _por(janela, janela.tipo, lt.EMENDA_PILAR)
    janela.viga.setCurrentText("W 310 × 38,7")
    janela.pilar.setCurrentText("W 310 × 52,0")
    assert janela.atualizar_previa(), janela.erro.text()
    calcos = [c for c in vl.corpos(*janela._malha) if c.nome.startswith("Calço")]
    assert len(calcos) == 4 and {c.grupo for c in calcos} == {vl.CHAPAS}


def test_a_peca_clicada_abre_o_item_dela(janela):
    _por(janela, janela.tipo, lt.EMENDA_PILAR)
    assert janela.atualizar_previa()
    for peca, item in (("Pilar de cima alma", cj.VIGA), ("Pilar de baixo mesa direita", cj.PILAR), ("Tala de fora, direita", cj.CHAPA)):
        janela.escolher(vl.PERFIS if peca.startswith("Pilar") else vl.CHAPAS, peca)
        assert janela.item == item, peca
    _por(janela, janela.tipo, lt.EMENDA_L)
    assert janela.atualizar_previa()
    janela.escolher(vl.PERFIS, "Barra" + lt.OUTRO + " aba da altura")
    assert janela.item == cj.VIGA


def test_o_resultado_da_cantoneira_traz_a_hipotese(janela):
    _por(janela, janela.tipo, lt.EMENDA_L)
    assert janela.calcular(), janela.erro.text()
    assert any("centro de gravidade" in t for _, t in janela._notas)
    assert not janela.abas.isTabVisible(janela.abas.indexOf(janela.pagina_rigidez))


def test_as_notas_do_pilar_dizem_quanto_passa_por_contato():
    """880 de 900 kN por contato: 98 %."""
    p = lt.sugerir(lt.EMENDA_PILAR, lt.Barra("Pilar de cima", se.secao("W 310 × 38,7"), ACO), lt.Barra("Pilar de baixo", se.secao("W 310 × 52,0"), ACO), emenda=em.Emenda())
    p.casos = {"ELU 1": (-900.0, 0.0, 0.0, 0.0, 0.0, 0.0)}

    class Resultado:
        ligacao = lt.montar(p)
        casos = [type("Caso", (), {"caso": "ELU 1", "encostos": {"a": 440.0, "b": 440.0}})]
    notas = ce.EmendaDaLigacao.notas(p, Resultado)
    assert "leva 98 % da compressão" in notas[0] and "3,5 mm" in notas[1] and "não reduzem" in notas[1]
