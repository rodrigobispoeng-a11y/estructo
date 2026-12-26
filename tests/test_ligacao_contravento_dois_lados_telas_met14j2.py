"""MET.14j2: as diagonais dos dois lados e a chapa em volta do pilar na calculadora e no detalhe em DXF. O cálculo está em test_ligacao_contravento_dois_lados_met14j2.py."""
from __future__ import annotations

from itertools import combinations

import pytest
from test_ligacao_contravento_telas_met14j import PILAR, VIGA, _cabecalho, _l, _no_canto, _objetos, _textos, _tipo, calc  # noqa: F401

from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo_ui.janelas import calculadora_ligacao_contravento as cx
from estructo_ui.janelas import calculadora_ligacao_metalica as cj


# ------------------------------------------------------------------------------------------------ detalhe
def _sem_numeros_sobrepostos(p: lt.Parametros) -> None:
    m = de._Prancha(de.ESCALA, de.ESCALA_CHAPA, de.pd.ESTILOS[de.pd.MODELO_LANCE]).m
    t = [o.anotacao for o in _objetos(p) if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    caixas = [(a.texto, de._caixa_do_texto((a.pontos[0][0] / m, a.pontos[0][1] / m), a.texto, a.altura_texto / 10, de.math.degrees(a.angulo)).buffer(-0.02)) for a in t]
    assert not [(a, b) for (a, x), (b, y) in combinations(caixas, 2) if x.intersects(y)]


@pytest.mark.parametrize("la", [35, 45, 55])
def test_detalhe_dos_dois_lados(la):
    p = lt.sugerir_outra(_no_canto([_l("D1", 45), _l("D2", -40)], (80.0, -60.0)))
    p.outra = cv.sugerir(p.outra, [_l("D1", la)])
    p.outra.casos = {"ELU 1": (0.0,) * 6 + (50.0,)}
    t = _textos(p)
    assert sum(x.startswith("D1 (outro lado) - 2 L") for x in t) == sum(x.startswith("D1 - 2 L") for x in t) == 1
    assert any(x.startswith('9x ASTM A325 ø 5/8"') for x in t) and "CORTE B-B" not in t         # as vigas são iguais: um corte serve às duas
    _sem_numeros_sobrepostos(p)


def test_detalhe_com_nomes_que_comecam_iguais():
    """O começo da barra redonda e o da cantoneira distam diferente do encontro dos eixos: cada cota é a da sua."""
    a = _no_canto([_l("D1", 45), _l("D2", -30)], (80.0, -60.0))
    b = _no_canto([_l("Diagonal", 45), _l("Diagonal 2", -30)], (80.0, -60.0))
    numeros = lambda p: sorted(x for x in _textos(p) if x.replace(",", "").isdigit())  # noqa: E731
    assert numeros(a) == numeros(b)
    b = lt.sugerir_outra(b)
    b.outra.casos = {"ELU 1": (0.0,) * 8}
    assert _textos(b)


def test_detalhe_da_base_com_os_dois_lados():
    p = cv.sugerir(lt.sugerir(lt.BASE, None, PILAR), [_l("D1", 50), _l("D2", 125)])
    p.casos = {"ELU 1": (-300.0, 0.0, 0.0, 0.0, 0.0, 0.0, 80.0, -60.0)}
    t = _textos(p)
    assert t.count("50°") == t.count("55°") == 1 and any(x.startswith('6x ASTM A325 ø 5/8"') for x in t)
    _sem_numeros_sobrepostos(p)


def test_detalhe_da_chapa_em_volta_do_pilar_e_a_planta():
    """Topo da chapa: 310/2 − 8/2 = 151 mm abaixo do topo das vigas. Eixo do pilar à chapa, W 250 × 73,0 de 253 × 254 mm: 126,5 + 15 = 141,5 mm e 127 + 15 = 142 mm."""
    p = cv.sugerir(lt.Parametros(tipo=lt.CONTORNO, viga=VIGA, pilar=PILAR, contra=cv.Contravento(segunda=de.replace(VIGA, nome="Segunda viga"))), [_l("D1", 40)])
    p.casos = {"ELU 1": (80.0,)}
    t = _textos(p)
    assert "PLANTA" in t and "ELEVAÇÃO" not in t and {"141,5", "142", "R15", "40°"} <= set(t)
    assert "Topo da chapa 151 mm abaixo do topo das vigas. A chapa não encosta no pilar." in t
    _sem_numeros_sobrepostos(p)


# ------------------------------------------------------------------------------------------------ calculadora
def _igual_ao_reabrir(c) -> None:
    d = gd.guardar(c.dados())
    outra = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    outra.abrir_dados(gd.ler(d), 5.0, 5.0)
    e = gd.guardar(outra.dados())
    outra.close()
    assert d == e


def _dos_dois(c, tipo=lt.CHAPA_SIMPLES) -> None:
    _tipo(c, tipo)
    c.contra.com.setChecked(True)
    c.dois_lados.setChecked(True)


@pytest.mark.parametrize("tipo", [lt.CHAPA_SIMPLES, lt.TOPO])
def test_a_outra_viga_comeca_com_a_mesma_diagonal_e_cada_lado_muda_sozinho(calc, tipo):
    c = calc
    _dos_dois(c, tipo)
    p = c.dados()
    assert p.contra == p.outra.contra and p.diagonais == p.outra.diagonais and p.contra is not p.outra.contra
    assert [len(v) for v in (*p.casos.values(), *p.outra.casos.values())] == [7, 7]
    c.trocar_lado(True)
    c.acrescentar_barra()                                     # a de baixo, só do outro lado
    assert _cabecalho(c) == ["Caso", *cj.ESFORCOS, "N D1", "N D2"]
    c.casos.item(0, 8).setText("-3")
    c.barras.item(0, 2).setText("40")
    c.trocar_lado(False)
    assert _cabecalho(c) == ["Caso", *cj.ESFORCOS, "N D1"] and c.barras.rowCount() == 1 and c.barras.item(0, 2).text() == "45"
    p = c.dados()
    assert [d.angulo for d in p.diagonais] == [45] and [d.angulo for d in p.outra.diagonais] == [40, -45]
    assert next(iter(p.outra.casos.values()))[7] == pytest.approx(-29.42, abs=0.01)       # 3 tf
    assert c.atualizar_previa(), c.erro.text()
    assert sum(q.nome.startswith(lt.CHAPA_DE_NO) for q in c._malha[0].pecas) == 3
    _igual_ao_reabrir(c)


def test_trocar_a_viga_de_um_lado_mantem_a_diagonal_do_outro(calc):
    c = calc
    _dos_dois(c)
    c.trocar_lado(True)
    c.contra.t.setValue(12.5)
    c.trocar_lado(False)
    c.viga.setCurrentText("W 410 × 60,0")
    p = c.dados()
    assert p.outra.contra.t == 12.5 and p.contra.t == 8.0 and p.viga.secao.nome == "W 410 × 60,0" and p.outra.viga.secao.nome == "W 310 × 38,7"
    assert c.atualizar_previa(), c.erro.text()


def test_so_um_dos_lados_com_diagonal(calc):
    c = calc
    _dos_dois(c)
    c.contra.com.setChecked(False)
    p = c.dados()
    assert p.contra is None and not p.diagonais and p.outra.contra is not None and [len(next(iter(x.casos.values()))) for x in (p, p.outra)] == [6, 7]
    assert c.atualizar_previa(), c.erro.text()
    _igual_ao_reabrir(c)
    c.trocar_lado(True)
    assert c.contra.com.isChecked() and cx.FUROS in c._itens
    c.trocar_lado(False)
    assert not c.contra.com.isChecked() and cj.BARRAS not in c._itens
    c.acrescentar_caso()
    assert c.atualizar_previa(), c.erro.text()


def test_o_tipo_que_nao_leva_diagonal_tira_as_dos_dois_lados(calc):
    c = calc
    _dos_dois(c)
    c.trocar_lado(True)
    c.casos.item(0, 7).setText("-3")
    c.trocar_lado(False)
    _tipo(c, lt.CHAPAS_DE_MESA)
    p = c.dados()
    assert p.contra is None and p.outra.contra is None and len(next(iter(p.outra.casos.values()))) == 6
    assert c.atualizar_previa(), c.erro.text()
    _tipo(c, lt.CHAPA_SIMPLES)                                # ao voltar, voltam as dos dois lados
    p = c.dados()
    assert p.contra is not None and [d.angulo for d in p.outra.diagonais] == [45] and next(iter(p.outra.casos.values()))[6] == pytest.approx(-29.42, abs=0.01)
    assert c.atualizar_previa(), c.erro.text()


def test_clicar_na_chapa_do_outro_lado_troca_o_lado(calc):
    c = calc
    _dos_dois(c)
    assert c.atualizar_previa(), c.erro.text()
    c.escolher(cj.vl.CHAPAS, lt.CHAPA_DE_NO + lt.OUTRO)
    assert c._no_outro and c.item == cx.CONTRA
    c.escolher(cj.vl.CHAPAS, lt.CHAPA_DE_NO)
    assert not c._no_outro and c.item == cx.CONTRA


def test_na_base_a_segunda_diagonal_vai_para_o_outro_lado(calc):
    c = calc
    _tipo(c, lt.BASE)
    c.contra.com.setChecked(True)
    c.acrescentar_barra()
    assert [d.angulo for d in c.dados().diagonais] == [50, 130] and not c.mais_barra.isEnabled()
    assert c.atualizar_previa(), c.erro.text()
    assert [q.nome for q in c._malha[0].pecas if q.nome.startswith(lt.CHAPA_DE_NO)] == ["Chapa de nó direita", "Chapa de nó esquerda"]
    _igual_ao_reabrir(c)


def test_chapa_em_volta_do_pilar(calc):
    c = calc
    _tipo(c, lt.CONTORNO)
    assert c.atualizar_previa(), c.erro.text()
    assert _cabecalho(c) == ["Caso", "N D1"] and {cj.VIGA, cx.SEGUNDA, cj.PILAR, cj.BARRAS, cx.CONTRA, cx.FUROS, cj.SOLDAS, cj.CHAPA} <= set(c._itens)
    assert not {cj.PARAFUSOS, cj.ENRIJECEDORES} & set(c._itens)
    c.contra.recorte.setValue(20)
    c.contra.segunda.setCurrentText("W 250 × 32,7")
    p = c.dados()
    assert (p.contra.segunda.secao.nome, p.contra.recorte, p.contra.no_z) == ("W 250 × 32,7", 20, 25)
    assert c.atualizar_previa(), c.erro.text()
    c.escolher(cj.vl.CHAPAS, "Segunda viga alma")
    assert c.item == cx.SEGUNDA
    _igual_ao_reabrir(c)
    _tipo(c, lt.CHAPA_SIMPLES)
    assert c.dados().contra is None and c.atualizar_previa(), c.erro.text()
