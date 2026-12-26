"""Revisão das telas (26/12/2026): os avisos de cada elemento nas janelas de resultados e na Central na unidade da tela.

Oráculo à mão: 1 tf = 9,80665 kN. 1.000,00 kN = 101,97 tf; 98,07 kN·m = 10,00 tf·m; 245,2 kN = 25,00 tf."""
from types import SimpleNamespace as NS

import pytest

from estructo import avisos as av
from estructo import unidades as un
from estructo_ui.textos_tela import nas_unidades_da_tela


@pytest.fixture(autouse=True)
def tqs():
    antes = {g: un.unidade_de_apresentacao(g) for g in ("forca", "momento", "forca_por_comprimento", "pressao")}
    un.definir_apresentacao(un.tabela_de_unidades("TQS"))
    yield
    un.definir_apresentacao(antes)


def _textos(lista):
    return [lista.item(i).text() for i in range(lista.count())]


@pytest.mark.parametrize("texto, esperado", [
    ("Ni = 245.2 kN com Md = 98.07 kN·m", "Ni = 25,00 tf com Md = 10,00 tf·m"),       # ponto decimal do núcleo
    ("N = -245.2 kN", "N = -25,00 tf"),
    ("1.000,00 kN e 1.500 kN", "101,97 tf e 1.500 kN"),                               # «1.500»: 1,5 ou 1500? fica como veio
    ("item 11.3 kNx e 3.1416 kN", "item 11.3 kNx e 3.1416 kN"),                       # quatro casas: não é nenhum dos dois
])
def test_numero_com_ponto_decimal(texto, esperado):
    assert nas_unidades_da_tela(texto) == esperado


def test_resultados_dos_pilares(qtbot):
    from estructo_ui.janelas.resultados_pilares import JanelaResultadosPilares
    p = NS(nome="P1", avisos=["MSd = 98.07 kN·m"], lances=[])
    j = JanelaResultadosPilares(NS(avisos=[], ordenados=lambda: [p]), "Edifício")
    qtbot.addWidget(j)
    assert _textos(j.avisos) == ["P1: MSd = 10,00 tf·m"]


def test_resultados_das_vigas_com_os_avisos_do_processamento(qtbot):
    from estructo_ui.janelas.resultados_vigas import JanelaResultadosVigas
    v = NS(nome="V1", avisos=["VSd = 245,2 kN maior que VRd2"], calculada=False, erro="Md = 98,07 kN·m", erro_calculo="")
    j = JanelaResultadosVigas(NS(avisos=["combinação sem vento"], vigas={"v": v}), "Tipo")
    qtbot.addWidget(j)
    assert _textos(j.avisos) == ["combinação sem vento", "V1: VSd = 25,00 tf maior que VRd2"]


def test_resultados_das_sapatas(qtbot):
    from estructo_ui.janelas import resultados_sapatas as rs
    s = NS(sapata_id="s", nome="S1", armadura={"avisos": ["Nk = 245.2 kN"]}, resultado=None, erro="V = 245,2 kN")
    proc = NS(avisos=[], ordenadas=lambda: [s], sapatas={"s": s})
    antes, rs.linhas = rs.linhas, lambda _e, _p: [("S1",) + ("",) * (len(rs.colunas()) - 1)]
    try:
        j = rs.JanelaResultadosSapatas(proc, NS(nome="Edifício"))
    finally:
        rs.linhas = antes
    qtbot.addWidget(j)
    assert _textos(j.avisos) == ["S1: Nk = 25,00 tf"] and _textos(j.lista) == ["V = 25,00 tf"]


def test_resultados_dos_blocos():
    from estructo_ui.janelas.resultados_blocos import verificacoes
    b = NS(avisos_central=lambda: [NS(gravidade="erro", codigo="B-1", mensagem="R = 245.2 kN")], avisos=["98,07 kN·m"], erro="N = 245,2 kN")
    assert verificacoes(NS(blocos={"b": b}), "b") == ["Erro B-1: R = 25,00 tf", "Detalhe: 10,00 tf·m", "Erro: N = 25,00 tf"]


def test_central_de_avisos(qtbot):
    from estructo_ui.central_avisos import PainelCentral
    central = av.Central()
    central.registrar("blocos", [av.Aviso("X", av.ERRO, "R = 245.2 kN", "b", "blocos")])
    p = PainelCentral()
    qtbot.addWidget(p)
    p.mostrar(central)
    item = p.lista.topLevelItem(0)
    assert item.text(2) == "R = 25,00 tf" and item.toolTip(2).startswith("R = 25,00 tf")
