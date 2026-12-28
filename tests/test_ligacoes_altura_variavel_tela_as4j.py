"""AS.4j: a emenda e as chapas do perfil de altura variável na janela da calculadora, solta e aberta por uma ligação do projeto."""
from __future__ import annotations

from dataclasses import replace

import pytest
from test_ligacoes_do_projeto_altura_variavel_as4j import emendada
from test_macros_altura_variavel_as4j import VIGA, com_viga

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.modelo import ligacoes_projeto as lgp

A572 = "ASTM A572 Gr. 50"


@pytest.fixture
def c(qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    janela = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(janela)
    return janela


def escolher(w, dado):
    assert w.findData(dado) >= 0
    w.setCurrentIndex(w.findData(dado))


def visivel(c, secao, w):
    return c.secoes[secao].layout_conteudo.itemAt(0).layout().isRowVisible(w)


def test_a_mesa_reta_e_o_outro_lado_da_emenda(c):
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    escolher(c.tipo, lt.EMENDA_TOPO)
    assert visivel(c, cj.VIGA, c.variavel_viga) and not visivel(c, cj.VIGA, c.reta_viga)
    c._por_perfil(c.viga, VIGA)
    c.comprimento_viga.setValue(8.0)
    assert visivel(c, cj.VIGA, c.reta_viga) and visivel(c, cj.VIGA, c.outro_lado) and not visivel(c, cj.VIGA, c.abre_outro)
    p = c.dados()
    assert p.viga.cunha == lt.Cunha(0.8, 0.0, 0.05) and p.cone_outro is None
    escolher(c.reta_viga, lt.BAIXO)
    assert c.dados().viga.cunha == lt.Cunha(0.8, -0.05, 0.0)
    for como, vale in ((cj.CONSTANTE, 0.0), (cj.ESPELHO, -0.05)):
        escolher(c.outro_lado, como)
        assert c.dados().cone_outro == pytest.approx(vale)
    escolher(c.outro_lado, cj.OUTRA_ABERTURA)
    c.abre_outro.setValue(30.0)
    assert visivel(c, cj.VIGA, c.abre_outro) and c.dados().cone_outro == pytest.approx(0.03)
    assert c.atualizar_previa(), c.erro.text()
    # no joelho a mesa reta é sempre a de fora
    escolher(c.tipo, lt.JOELHO)
    assert not visivel(c, cj.VIGA, c.reta_viga) and c.dados().viga.reta == lt.CIMA


def test_o_pilar_variavel_so_entra_pela_alma(c):
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    escolher(c.tipo, lt.TOPO)
    assert not visivel(c, cj.PILAR, c.variavel_pilar)
    escolher(c.apoio, lt.ALMA)
    assert visivel(c, cj.PILAR, c.variavel_pilar)
    c._por_perfil(c.pilar, "IV 800/400 × 300 × 9,5 × 16")
    lt.montar(c.dados())
    assert visivel(c, cj.PILAR, c.comprimento_pilar)
    escolher(c.apoio, lt.MESA)
    assert not c.atualizar_previa() and "joelho de pórtico" in c.erro.text()


def test_abrir_nao_arredonda_as_medidas(c):
    """O comprimento tem três casas no projeto e duas na tela, e a altura no nó não é nenhuma das duas do nome."""
    viga = gd.barra("Viga", VIGA, A572, 0, 7.123, 653.2, lt.NENHUMA)
    p = replace(lt.sugerir(lt.EMENDA_TOPO, viga, cone_outro=-0.01234), casos={"A": (0.0, 0.0, -30.0, 0.0, 20.0, 0.0)})
    c.abrir_dados(p, 5.0, 5.0)
    assert gd.guardar(c.dados(), 5.0, 5.0) == gd.guardar(p, 5.0, 5.0)
    assert "653 mm, no nó" in c.ponta_viga.currentText()
    c.comprimento_viga.setValue(7.5)                        # mexeu: valem os campos
    q = c.dados()
    assert q.viga.comprimento == 7.5 and q.viga.secao.h == pytest.approx(0.8) and q.viga.reta == lt.NENHUMA


def test_duas_vigas_variaveis_trocam_de_lado(c):
    a, b = (gd.barra("Viga", n, A572, 0, 8.0, 0.0, r) for n, r in ((VIGA, lt.CIMA), ("IV 700/400 × 200 × 8 × 12,5", lt.BAIXO)))
    p = replace(lt.sugerir(lt.TOPO, a, gd.barra("Pilar", "W 610 × 174,0", A572), apoio=lt.ALMA), casos={"A": (0.0, 0.0, -30.0, 0.0, 20.0, 0.0)})
    p = lt.sugerir_outra(p, b)
    c.mesmo_detalhe = False
    c.abrir_dados(p, 5.0, 5.0)
    antes = gd.guardar(c.dados(), 5.0, 5.0)
    c.trocar_lado(True)
    assert c.viga.currentText() == b.secao.nome and c.reta_viga.currentData() == lt.BAIXO
    assert gd.guardar(c.dados(), 5.0, 5.0)["outra"]["viga"] == antes["outra"]["viga"]
    c.trocar_lado(False)
    assert c.viga.currentText() == VIGA and gd.guardar(c.dados(), 5.0, 5.0)["viga"] == antes["viga"]


@pytest.mark.parametrize("no", [lgp.EMENDA, lgp.ALMA])
def test_aberta_pelo_projeto(qtbot, no):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    g = emendada(posicao="Acima") if no == lgp.EMENDA else com_viga("Acima", giro="alma")
    j.definir_projeto(g.projeto)
    j.ligacoes.abrir_lista().sugerir_bt.click()
    x = next(x for x in g.e.ligacoes_projeto if x.no == no and "IV" in x.entrada["viga"]["perfil"])
    j.ligacoes.abrir(x.id)
    v = j.ligacoes.calculadoras[x.id]
    try:
        assert not v.mudada and "Não vai ao 3D" not in v.calc.faixa.texto.text(), v.calc.faixa.texto.text()
        assert v.calc.reta_viga.currentData() == lt.BAIXO
        assert not any(w.isEnabled() for w in (v.calc.viga, v.calc.variavel_viga, v.calc.ponta_viga, v.calc.comprimento_viga, v.calc.reta_viga, v.calc.outro_lado))
    finally:
        j.ligacoes.fechar()


def montagens():
    """Um exemplo de cada tipo com a viga de altura variável."""
    from estructo.aco import ligacao_mef as lm
    viga = gd.barra("Viga", VIGA, A572, 0, 8.0)
    alma, apoio = gd.barra("Pilar", "W 610 × 174,0", A572), gd.barra("Pilar", "IV 1000/800 × 300 × 9,5 × 16", A572, 0, 8.0)
    for tipo, v, a, k in ((lt.TOPO, viga, alma, {"apoio": lt.ALMA}), (lt.CHAPA_SIMPLES, viga, alma, {"apoio": lt.ALMA}), (lt.CHAPA_SIMPLES, viga, apoio, {"apoio": lt.VIGA}),
                          (lt.EMENDA_TOPO, viga, None, {}), (lt.EMENDA_TALAS, viga, None, {}), (lt.EMENDA_TOPO, viga, None, {"cone_outro": -0.05})):
        p = replace(lt.sugerir(tipo, v, a, **k), casos={"A": (0.0, 0.0, -60.0, 0.0, 0.0 if tipo == lt.CHAPA_SIMPLES else 60.0, 0.0)})
        yield p, lt.montar(p), lm


def test_detalhe_traz_a_altura_e_o_perfil():
    import numpy as np

    from estructo.aplicacoes import ligacao_metalica_desenho as de
    for p, g, lm in montagens():
        caso = lm.ResultadoCaso("A", 1.0, "", *(np.zeros(0),) * 3, {}, {}, np.zeros(6), 0.0)
        doc = de.documento(lm.Resultado(g, np.zeros(0), np.zeros(0), np.zeros(0), [caso], []), "L1", de.perfis_dos(p))
        t = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
        assert any("800/400" in x for x in t), p.tipo


def test_a_furacao_da_barra_para_na_linha_de_ruptura():
    """Da mesa inclinada e da alma que se estreita só sai o trecho dos furos, como no perfil de altura constante: a última fila e mais 60 mm."""
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    p, g, _lm = next(m for m in montagens() if m[0].tipo == lt.EMENDA_TALAS)
    folhas = dict(de.pontas_furadas(g))
    assert len(folhas) >= 4 and all(f.abertas in (("dir",), ("esq",)) for f in folhas.values()), {k: f.abertas for k, f in folhas.items()}
    ultima = max(x for x, _y in p.furos_mesa.posicoes)
    larguras = [1000 * f.largura for k, f in folhas.items() if "mesa" in k]
    assert larguras == pytest.approx([ultima + 60.0] * len(larguras), abs=1.0)
