"""MET.14j: o contraventamento no detalhe em DXF e na calculadora. O cálculo é conferido em test_ligacao_contravento_met14j.py."""
from __future__ import annotations

import math

import numpy as np
import pytest
from shapely.geometry import LineString, box

from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo_ui.janelas import calculadora_ligacao_contravento as cx
from estructo_ui.janelas import calculadora_ligacao_metalica as cj

ACO, A36 = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0), lm.Aco("ASTM A36", 250.0, 400.0)
VIGA, PILAR = lt.Barra("Viga", se.secao("W 310 × 38,7"), ACO), lt.Barra("Pilar", se.secao("W 250 × 73,0"), ACO)


def _l(nome: str, graus: float, n: int = 3, pecas: int = 2) -> lt.Diagonal:
    return lt.Diagonal(cv.barra(nome, 'L 2.1/2" × 1/4"', A36), graus, n, pecas=pecas)


def _r(nome: str, graus: float) -> lt.Diagonal:
    return lt.Diagonal(cv.barra(nome, 'Ø 3/4"', A36), graus, 2, pecas=1, redonda=cv.ponta_usual(19.05))


def _no_canto(diagonais, forcas) -> lt.Parametros:
    p = cv.sugerir(lt.sugerir(lt.CHAPA_SIMPLES, VIGA, PILAR), diagonais)
    p.casos = {"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0, *forcas)}
    return p


def _objetos(p: lt.Parametros) -> list:
    g = lt.montar(p)
    caso = lm.ResultadoCaso("ELU 1", 1.0, "", *(np.zeros(0),) * 3, {}, {}, np.zeros(6), 0.0)
    return de.documento(lm.Resultado(g, np.zeros(0), np.zeros(0), np.zeros(0), [caso], []), "LM1", de.perfis_dos(p)).objetos


def _textos(p: lt.Parametros) -> list[str]:
    return [o.anotacao.texto for o in _objetos(p) if o.anotacao is not None and o.anotacao.tipo == "Texto"]


# ------------------------------------------------------------------------------------------------ detalhe
def test_detalhe_do_canto_nomeia_as_diagonais_e_da_os_angulos():
    p = _no_canto([_l("D1", 45), _l("D2", -40)], (80.0, -60.0))
    t = _textos(p)
    assert sum(x.startswith("D1 - 2 L") for x in t) == sum(x.startswith("D2 - 2 L") for x in t) == 1, t
    assert t.count("45°") == t.count("40°") == 1
    assert any(x.startswith("Chapa de nó CH") for x in t)
    assert any(x.startswith("6x ASTM A325 ø 5/8\"") for x in t)                            # três por diagonal


@pytest.mark.parametrize("diagonal", [_l("D1", 35), _l("D1", 45), _l("D1", 55), _r("D1", 40), _r("D1", 50)], ids=("L35", "L45", "L55", "R40", "R50"))
def test_a_cota_da_folga_nao_encosta_em_linha_nenhuma(diagonal):
    """O «10» entre a viga e o pilar fica entre a diagonal e a cota do eixo dela, cuja posição muda com o ângulo."""
    objetos = _objetos(_no_canto([diagonal], (30.0,)))
    m = de._Prancha(de.ESCALA, de.ESCALA_CHAPA, de.pd.ESTILOS[de.pd.MODELO_LANCE]).m
    dez = [o.anotacao for o in objetos if o.anotacao is not None and o.anotacao.tipo == "Texto" and o.anotacao.texto == "10"]
    assert dez
    (x, y), h = np.array(dez[0].pontos[0]) / m, dez[0].altura_texto / 10
    area = box(x, y, x + de.largura("10", h), y + h)
    tracos = [LineString(np.array(o.primitiva.pontos) / m) for o in objetos if o.primitiva is not None and o.primitiva.tipo in ("Linha", "Polilinha")]
    assert not any(t.intersects(area) for t in tracos)


def test_detalhe_da_barra_redonda_junta_as_chapas_de_ponta_iguais():
    """As duas chapas de ponta são a mesma posição, com o rasgo; a lista traz as barras, e as notas a solda e o esticador: 1,5 · 5.200 lbf = 34,7 kN."""
    t = _textos(_no_canto([_r("D1", 40), _r("D2", -40)], (30.0, 25.0)))
    ponta = [x for x in t if x.startswith("Chapa de ponta CH")]
    assert len(ponta) == 1 and "9,5 x 70 x" in ponta[0]
    assert sum(x.startswith("Barra redonda D") and "com rosca e esticador" in x for x in t) == 2
    assert any("quatro cordões de 5 mm de perna" in x and "34,7 kN" in x for x in t)


def test_detalhe_do_cruzamento_nao_fala_da_outra_metade():
    p = cv.sugerir(lt.Parametros(tipo=lt.CRUZAMENTO), [_l("D1", 45), _l("D2", -45)])
    p.casos = {"ELU 1": (80.0, -60.0)}
    t = _textos(p)
    assert not any("metade" in x for x in t) and any(x.startswith("D1 - 2 L") for x in t) and any(x.startswith("D2 - 2 L") for x in t)
    assert any(x.startswith("9x ASTM A325") for x in t)                                     # 3 na contínua e 3 em cada metade


# ------------------------------------------------------------------------------------------------ calculadora
@pytest.fixture
def calc(qapp):
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    yield c
    c.close()


def _tipo(c, t: str) -> None:
    c.tipo.setCurrentIndex(c.tipo.findData(t))


def _cabecalho(c) -> list[str]:
    return [c.casos.horizontalHeaderItem(j).text().split("\n")[0] for j in range(c.casos.columnCount())]


def _igual_ao_reabrir(c) -> None:
    d = gd.guardar(c.dados())
    outra = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    outra.abrir_dados(gd.ler(d), 5.0, 5.0)
    e = gd.guardar(outra.dados())
    outra.close()
    assert {k: d[k] for k in ("contra", "diagonais", "casos", "tipo", "apoio")} == {k: e[k] for k in ("contra", "diagonais", "casos", "tipo", "apoio")}


@pytest.mark.parametrize("tipo", cv.COM_CONTRAVENTO)
def test_marcar_o_contraventamento_monta_a_chapa_no_canto(calc, tipo):
    c = calc
    _tipo(c, tipo)
    assert cx.CONTRA in c._itens and cj.BARRAS not in c._itens and c.dados().contra is None
    c.contra.com.setChecked(True)
    assert c.atualizar_previa(), c.erro.text()
    assert sum(q.nome == lt.CHAPA_DE_NO for q in c._malha[0].pecas) == 1
    assert _cabecalho(c) == ["Caso", *cj.ESFORCOS, "N D1"] and {cj.BARRAS, cx.FUROS} <= set(c._itens) and cx.REDONDA not in c._itens
    assert len(next(iter(c.dados().casos.values()))) == 7
    _igual_ao_reabrir(c)
    c.contra.com.setChecked(False)
    assert c.atualizar_previa() and _cabecalho(c) == ["Caso", *cj.ESFORCOS] and not c.dados().diagonais


def test_segunda_diagonal_vai_para_o_outro_canto(calc):
    c = calc
    _tipo(c, lt.CHAPA_SIMPLES)
    c.contra.com.setChecked(True)
    c.acrescentar_barra()
    assert [d.angulo for d in c.dados().diagonais] == [45, -45] and not c.mais_barra.isEnabled()
    assert c.atualizar_previa() and [q.nome for q in c._malha[0].pecas if q.nome.startswith(lt.CHAPA_DE_NO)] == ["Chapa de nó superior", "Chapa de nó inferior"]
    # tirar a primeira leva a coluna dela, e não a de um esforço da viga
    c.casos.item(0, 8).setText("-3")
    c.barras.setCurrentCell(0, 0)
    c.tirar_barra()
    assert _cabecalho(c) == ["Caso", *cj.ESFORCOS, "N D2"] and c.casos.item(0, 7).text() == "-3" and c.casos.item(0, 3).text() == "-6,12"


def test_na_base_so_uma_diagonal_na_mesa_ou_na_alma(calc):
    c = calc
    _tipo(c, lt.BASE)
    c.contra.com.setChecked(True)
    assert not c.mais_barra.isEnabled()
    c.contra.apoio.setCurrentIndex(c.contra.apoio.findData(lt.ALMA))
    assert c.atualizar_previa(), c.erro.text()
    p = c.dados()
    assert p.contra.apoio == lt.ALMA and p.contra.no_x == pytest.approx(500 * PILAR.secao.tw, abs=0.51)
    _igual_ao_reabrir(c)


def test_barra_redonda_tem_os_campos_da_ponta_de_cada_uma(calc):
    c = calc
    _tipo(c, lt.CHAPA_SIMPLES)
    c.contra.com.setChecked(True)
    c.acrescentar_barra()
    for i in (0, 1):
        c.barras.cellWidget(i, 4).setCurrentText(cx.UMA_REDONDA)
    assert cx.REDONDA in c._itens and c.barras.cellWidget(0, 1).currentText() == 'Ø 3/4"'
    c.contra.qual.setCurrentIndex(1)
    c.contra.largura.setValue(100)
    c.contra.esticador.setChecked(False)
    a, b = (d.redonda for d in c.dados().diagonais)
    assert (a.largura, a.esticador, b.largura, b.esticador) == (70.0, True, 100.0, False)
    assert min(next(iter(c.dados().casos.values()))[6:]) > 0                                 # o exemplo não comprime a redonda
    assert c.atualizar_previa(), c.erro.text()
    _igual_ao_reabrir(c)
    assert "D2, Ø 3/4\": chapa de ponta de 100 x 9,5 mm" in c.contra.descrever(c.dados())
    c.sugerir(False)
    assert [d.redonda.largura for d in c.dados().diagonais] == [70.0, 70.0]


def test_trocar_o_diametro_traz_a_ponta_usual_dele(calc):
    c = calc
    _tipo(c, lt.CHAPA_SIMPLES)
    c.contra.com.setChecked(True)
    c.barras.cellWidget(0, 4).setCurrentText(cx.UMA_REDONDA)
    c.barras.cellWidget(0, 1).setCurrentText('Ø 1"')
    assert c.dados().diagonais[0].redonda == cv.ponta_usual(25.4)


def test_cruzamento_nos_dois_modos(calc):
    c = calc
    _tipo(c, lt.CRUZAMENTO)
    assert c.atualizar_previa(), c.erro.text()
    assert _cabecalho(c) == ["Caso", "N D1", "N D2"] and set(c._itens) == {cj.BARRAS, cj.ESFORCOS_ITEM, cx.CRUZAMENTO, cj.CHAPA, cj.PARAFUSOS, cj.ANALISE}
    c.t_chapa.setValue(12.5)
    assert c.dados().contra.t == 12.5
    _igual_ao_reabrir(c)
    c.contra.como.setCurrentIndex(c.contra.como.findData(cv.POR_PARAFUSO))
    assert c.atualizar_previa(), c.erro.text()
    assert len(c._malha[0].parafusos) == 1 and cj.CHAPA not in c._itens and [d.pecas for d in c.dados().diagonais] == [1, 1]
    _igual_ao_reabrir(c)


def test_as_barras_da_trelica_ficam_quando_o_tipo_volta(calc):
    c = calc
    _tipo(c, lt.TRELICA)
    c.barras.item(0, 2).setText("30")
    _tipo(c, lt.CRUZAMENTO)
    assert [d.angulo for d in c.dados().diagonais] == [45, -45]
    _tipo(c, lt.TRELICA)
    assert [d.angulo for d in c.dados().diagonais] == [30, -45] and c.barras.cellWidget(0, 4).findText(cx.UMA_REDONDA) < 0


def test_duas_vigas_e_contraventamento_nao_vao_juntos(calc):
    c = calc
    _tipo(c, lt.TOPO)
    c.dois_lados.setChecked(True)
    assert cx.CONTRA not in c._itens and c.atualizar_previa(), c.erro.text()
    c.dois_lados.setChecked(False)
    c.contra.com.setChecked(True)
    assert not c.secao_ligacao.layout_conteudo.itemAt(0).layout().isRowVisible(c.dois_lados)


def test_clique_no_3d_abre_o_item_da_peca(calc):
    c = calc
    _tipo(c, lt.CHAPA_SIMPLES)
    c.contra.com.setChecked(True)
    c.barras.cellWidget(0, 4).setCurrentText(cx.UMA_REDONDA)
    assert c.atualizar_previa(), c.erro.text()
    vl = cj.vl
    for grupo, nome, item in ((vl.CHAPAS, lt.CHAPA_DE_NO, cx.CONTRA), (vl.CHAPAS, "D1 chapa de ponta", cx.REDONDA), (vl.PERFIS, "D1 barra redonda", cj.BARRAS), (vl.PARAFUSOS, "D1-1", cx.FUROS),
                              (vl.PARAFUSOS, "P1", cj.PARAFUSOS), (vl.SOLDAS, "Chapa de nó, na viga, direita", cx.CONTRA), (vl.CHAPAS, "Chapa simples", cj.CHAPA), (vl.PERFIS, "Viga alma", cj.VIGA)):
        c.escolher(grupo, nome)
        assert c.item == item, nome


def test_calcular_a_redonda_mostra_a_solda_do_rasgo_e_a_nota(calc):
    """Quatro cordões de 5 mm em 50 mm e 20 kN: 5 kN em cada um, contra 0,6 · 485 · 3,54 · 50/1,35 = 38,1 kN: 13 %."""
    c = calc
    _tipo(c, lt.CHAPA_SIMPLES)
    c.contra.com.setChecked(True)
    c.barras.cellWidget(0, 4).setCurrentText(cx.UMA_REDONDA)
    c.casos.item(0, 7).setText(cj.un.formatar_numero(cj.un.de_interna(20.0, "forca", c.u_f), 2))
    c.elemento.setValue(60)
    assert c.calcular(), c.erro.text()
    linha = next(i for i in range(c.soldas.rowCount()) if c.soldas.item(i, 0).text() == "D1 na chapa de ponta")
    esperado = 5.0 / (0.6 * 485 * 5 / math.sqrt(2) * 50 / 1.35 / 1000)
    assert c.soldas.item(linha, 4).text() == cj._pct(esperado)
    barra = next(i for i in range(c.resumo.rowCount()) if c.resumo.item(i, 0).text() == "Barra redonda e esticador")
    assert c.resumo.item(barra, 1).text() == "57,7 %"                                        # o esticador: 2,04 tf, os 20 kN na tela, são 20,006 kN; sobre 1,5 · 5.200 lbf = 34,696 kN
    assert any(t == cx.NOTA_REDONDA for _, t in c._notas) and any(t == cx.NOTA_CANTO for _, t in c._notas)


def test_tirar_a_primeira_redonda_nao_troca_a_ponta_da_outra(calc):
    c = calc
    _tipo(c, lt.CHAPA_SIMPLES)
    c.contra.com.setChecked(True)
    c.acrescentar_barra()
    for i in (0, 1):
        c.barras.cellWidget(i, 4).setCurrentText(cx.UMA_REDONDA)
    c.contra.qual.setCurrentIndex(0)
    c.contra.esticador_rd.setValue(8.0)
    c.contra.qual.setCurrentIndex(1)
    c.contra.largura.setValue(100)
    c.barras.setCurrentCell(0, 0)
    c.tirar_barra()
    q = c.dados().diagonais[0]
    assert (q.barra.nome, q.redonda.largura, q.redonda.esticador_rd) == ("D2", 100.0, 0.0)


def test_diagonal_sem_forca_e_avisada(calc):
    c = calc
    _tipo(c, lt.CHAPA_SIMPLES)
    c.casos.item(0, 3).setText("-5")                                                         # digitado: a coluna nova nasce vazia
    c.contra.com.setChecked(True)
    c.elemento.setValue(60)
    assert c.calcular(), c.erro.text()
    assert any(t.startswith("Diagonal sem força: D1 em todos os casos") for _, t in c._notas)


def test_a_escolha_fica_ao_passar_por_outro_tipo(calc):
    c = calc
    _tipo(c, lt.CHAPA_SIMPLES)
    c.contra.com.setChecked(True)
    _tipo(c, lt.CRUZAMENTO)
    assert not c._com_contravento()
    _tipo(c, lt.CHAPA_SIMPLES)
    assert c.dados().contra is not None
    outra = gd.ler({**gd.guardar(c.dados())})
    outra.contra, outra.diagonais, outra.casos = None, [], {"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}
    c.abrir_dados(outra, 5.0, 5.0)
    assert c.dados().contra is None
