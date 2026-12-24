"""SE.5b: as estacas do radier na tela, na planta, no 3D, nos resultados e na prancha.

Oráculos à mão: malha de 3 × 2 numa laje 12 × 7 com 1 m de borda: x = 1; 6; 11 e y = 6; 1. A cadeia da locação vai de borda a borda pelos x e y das estacas."""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo import planta as pl
from estructo.aplicacoes import radier_desenho as rd
from estructo.desenho import locacao_estacas as le
from estructo.fundacoes import radier as ra
from estructo.fundacoes import radier_resultados as rr
from estructo.geometria import solidos
from estructo.modelo import comandos as cm
from estructo.modelo import comandos_modelador as cmd
from estructo.modelo.elementos import EstacaRadier
from tests.test_lancamento import _pav, janela_planta  # noqa: F401
from tests.test_radier_estaqueado_se5 import KE, _projeto, _puncao_com
from tools.obra_padrao_radier_tqs import projeto_radier


def _radier():
    ed = projeto_radier().edificios[0]
    return ed, ed.pavimentos[0], ed.pavimentos[0].lajes[0]


def test_malha_e_nomes():
    ed, _fund, laje = _radier()
    assert cmd.malha_de_estacas(laje, 3, 2, 1.0, 0.4) == [(1.0, 6.0), (6.0, 6.0), (11.0, 6.0), (1.0, 1.0), (6.0, 1.0), (11.0, 1.0)]
    assert cmd.malha_de_estacas(laje, 1, 1, 1.0, 0.4) == [(6.0, 3.5)]
    laje.furos = [[(5.0, 3.0), (7.0, 3.0), (7.0, 4.0), (5.0, 4.0)]]
    assert cmd.malha_de_estacas(laje, 1, 1, 1.0, 0.4) == []
    laje.estacas = [EstacaRadier("E2", x=1.0, y=1.0)]
    assert cmd.nomes_de_estacas(ed, 3) == ["E1", "E3", "E4"]


def test_inserir_e_recusas():
    ed, _fund, laje = _radier()
    cm.aplicar(ed, cmd.inserir_estaca_radier(ed, laje.id, (3.0, 3.0), EstacaRadier(diametro=0.5, mola_vertical=KE)))
    cm.aplicar(ed, cmd.inserir_estaca_radier(ed, laje.id, (6.0, 3.0)))
    laje = ed.pavimentos[0].lajes[0]
    assert [(e.nome, e.x, e.diametro, e.mola_vertical) for e in laje.estacas] == [("E1", 3.0, 0.5, KE), ("E2", 6.0, 0.5, KE)]
    assert laje.estacas[0].id != laje.estacas[1].id
    with pytest.raises(cm.ComandoRecusado, match="sobreposta"):
        cmd.inserir_estaca_radier(ed, laje.id, (6.2, 3.0))
    with pytest.raises(cm.ComandoRecusado, match="sai do contorno"):
        cmd.inserir_estaca_radier(ed, laje.id, (0.1, 3.0))
    with pytest.raises(cm.ComandoRecusado, match="mais de uma estaca E1"):
        cmd.definir_estacas_radier(ed, laje.id, [EstacaRadier("E1", x=3.0, y=3.0), EstacaRadier("E1", x=6.0, y=3.0)])


def test_estaca_em_shaft_e_recusada():
    from estructo.fundacoes import radier_estacas as re
    from estructo.modelo.elementos import Abertura
    proj = projeto_radier()
    ed = proj.edificios[0]
    pav = ed.pavimentos[0]
    laje = pav.lajes[0]
    pav.aberturas.append(Abertura("A1", laje_id=laje.id, contorno=[(5.0, 3.0), (7.0, 3.0), (7.0, 4.0), (5.0, 4.0)]))
    assert cmd.malha_de_estacas(cmd.com_aberturas(ed, laje), 1, 1, 1.0, 0.4) == []
    with pytest.raises(cm.ComandoRecusado, match="furo do radier"):
        cmd.inserir_estaca_radier(ed, laje.id, (6.0, 3.5))
    laje.estacas = [EstacaRadier("E1", x=7.1, y=3.5, mola_vertical=KE)]              # o shaft lançado depois da estaca
    with pytest.raises(ValueError, match="E1: a estaca cai na abertura A1"):
        re.do_radier(proj, ed, pav, laje, 0.0)


def test_locacao_com_nomes_cadeias_e_tabela():
    ed, fund, laje = _radier()
    assert not le.tem_estacas(ed)
    laje.estacas = [EstacaRadier(f"E{k}", x=x, y=y, comprimento=12.0) for k, (x, y) in enumerate(cmd.malha_de_estacas(laje, 3, 2, 1.0, 0.4), 1)]
    assert le.tem_estacas(ed)
    tracos = le.tracos_das_estacas(ed, fund, 50.0)
    assert [t.texto for t in tracos if t.objeto == "Texto"] == ["E1", "E2", "E3", "E4", "E5", "E6"]
    cotas = [(t.orientacao, round(math.dist(*t.pontos[0][:2]), 3)) for t in tracos if t.objeto == "Cota"]
    # de borda a borda do radier 12 × 7, em cima e à direita
    assert cotas == [*(("horizontal", v) for v in (1.0, 5.0, 5.0, 1.0, 12.0)), *(("vertical", v) for v in (1.0, 5.0, 1.0, 7.0))]
    assert min(t.pontos[0][2][1] for t in tracos if t.orientacao == "horizontal") > 7.0
    assert min(t.pontos[0][2][0] for t in tracos if t.orientacao == "vertical") > 12.0
    [contorno] = [t for t in tracos if t.parte == "contorno"]
    assert contorno.fechada and set(contorno.pontos[0]) == {(0.0, 0.0), (12.0, 0.0), (12.0, 7.0), (0.0, 7.0)}
    [linha] = le.linhas_da_fundacao(ed, fund)
    assert (linha.blocos, linha.diametro, linha.estacas, linha.total) == (("L1",), 0.40, 6, 72.0)
    textos = [t.dxf.text for t in le.dxf_da_tabela(ed, fund, [linha]).modelspace().query("TEXT")]
    assert "RADIER" in textos and "PILAR" not in textos and "(*) CONSIDERANDO O TOPO DO RADIER NO NÍVEL +0,00m." in textos


def test_planta_e_3d():
    ed, fund, laje = _radier()
    laje.estacas = [EstacaRadier("E1", x=3.0, y=3.0, comprimento=10.0), EstacaRadier("E2", x=6.0, y=3.0)]
    [f] = [f for f in pl.figuras_da_planta(ed, fund.id, "Nenhum") if f.tipo == "Laje"]
    assert f.nomes_estacas == (("E1", (3.0, 3.0), 0.2), ("E2", (6.0, 3.0), 0.2)) and f.arestas
    estacas = [p for p in solidos.solidos_do_elemento(ed, laje.id) if p.tipo == "Estaca"]
    # fundo do radier em −0,60 e 5 cm de embutimento: cabeça em −0,55
    assert [(round(p.z0, 3), round(p.z1, 3)) for p in estacas] == [(-10.55, -0.55), (-1.55, -0.55)]
    assert [p.tipo for p in solidos.solidos_da_laje(ed, laje, fund.id)] == ["Laje"]          # fora do volume de concreto da laje


@pytest.fixture(scope="module")
def calculado():
    proj, ed = _projeto([(x, y, {"comprimento": 9.0}) for x in (-2.4, 2.4) for y in (-1.9, 1.9)])
    return proj, ed, ra.do_edificio(proj, ed)[0]


def test_prancha_com_as_estacas(calculado):
    _proj, ed, r = calculado
    doc = rd.planta(ed, ed.pavimentos[0], r, ra.INFERIOR)
    arcos = [o.primitiva for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Arco"]
    assert {tuple(p.pontos[0]) for p in arcos} == {(e.mola.x, e.mola.y) for e in r.estacas} and {p.raio for p in arcos} == {0.20}
    assert {"E1", "E2", "E3", "E4"} <= {o.anotacao.texto for o in doc.objetos if o.anotacao is not None}


def test_detalhe_de_puncao_da_estaca():
    """Estaca armada à punção: detalhe próprio, com a estaca redonda no lugar do quadrado de mesmo perímetro da conta."""
    proj, ed = _projeto([], h=0.40)
    r = ra.do_edificio(proj, ed)[0]
    e, _faltam = _puncao_com(proj, ed, r, [("ELU1", 1000.0, 0.0, 0.0)], x=0.0)
    assert e.puncao.detalhamento is not None
    r.estacas = [e]
    docs, _avisos = rd.documentos(proj, ed, SimpleNamespace(radiers={r.laje_id: r}, erros={}))
    [doc] = [d for d in docs if "Punção" in d.nome and "E1" in d.nome]
    secao = [o.primitiva for o in doc.objetos if o.nivel == rd.NIVEL_PILAR and o.primitiva is not None]
    assert {(p.tipo, p.raio, tuple(p.pontos[0])) for p in secao} == {("Arco", 0.20, (0.0, 0.0))}


def test_memoria_so_com_a_estaca_que_conta(calculado):
    _proj, _ed, r = calculado
    m = rr.memoria(r)
    assert len({s.titulo.split(":")[0] for s in m.secoes if s.titulo.startswith("Punção estaca")}) == 1
    [dados] = [s for s in m.secoes if s.titulo.startswith("Punção estaca") and s.titulo.endswith("Dados")]
    pares = dict(dados.blocos[0].pares)
    assert "31,4 cm de lado" in pares["Estaca"] and "Pilar" not in pares
    assert not any("face do pilar" in s.titulo for s in m.secoes if s.titulo.startswith("Punção estaca"))


def test_janela_de_resultados(calculado, qtbot):
    from estructo_ui.janelas import resultados_radier as jr
    _proj, ed, r = calculado
    j = jr.JanelaResultadosRadier(SimpleNamespace(radiers={r.laje_id: r}, erros={}), ed)
    qtbot.addWidget(j)
    assert j.abas.isTabVisible(1) and j.tabela_estacas.rowCount() == 4
    assert j.tabela_estacas.item(0, 0).text() == "E1" and j.tabela_estacas.item(0, 2).text() == "9,00"
    j.combinacao.setCurrentIndex(1)
    j.mapa.grab()


def test_janela_das_estacas(qtbot):
    from estructo_ui.janelas.estacas_radier import JanelaEstacasRadier
    ed, _fund, laje = _radier()
    j = JanelaEstacasRadier(ed, laje, 12.0)
    qtbot.addWidget(j)
    j.nx.setValue(3)
    j.ny.setValue(2)
    j.distribuir()
    assert [(e.nome, e.x, e.y) for e in j.estacas()][:2] == [("E1", 1.0, 6.0), ("E2", 6.0, 6.0)]
    j.linhas[0][3]["mola_vertical"].definir_valor(KE)
    j.tabela.selectRow(0)
    j.repetir()
    assert {e.mola_vertical for e in j.estacas()} == {KE}
    j.tabela.selectRow(1)
    j.excluir()
    assert [e.nome for e in j.estacas()] == ["E1", "E3", "E4", "E5", "E6"]
    j.adicionar()                                       # na mesma posição da última: a janela não fecha
    assert j.estacas()[-1].nome == "E2"
    j.accept()
    assert j.result() == 0 and "sobreposta" in j.erro.text()


def test_comandos_na_planta(janela_planta, monkeypatch):  # noqa: F811
    janela, planta, ed, _tipo = janela_planta
    fund = _pav(ed, "Fundação")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(fund.id))
    n = len(fund.lajes)
    janela.registro.executar("lajes.radier")
    planta.ponto_escolhido((-1.0, -1.0))
    planta.ponto_escolhido((15.0, 11.5))
    janela.registro.executar("lajes.estaca_radier")
    planta.ponto_escolhido((2.0, 2.0))
    assert [(e.x, e.y) for e in fund.lajes[n].estacas] == [(2.0, 2.0)]
    assert len([i for i in planta.cena.items() if i.data(1) == "estacas_radier"]) == 1
    janela._selecionar_do_3d(frozenset({fund.lajes[n].id}))
    monkeypatch.setattr(janela.comandos_modelador, "pedir_estacas", lambda e, laje: [EstacaRadier("E1", x=5.0, y=5.0)])
    janela.registro.executar("lajes.estacas_radier")
    assert [(e.x, e.y) for e in fund.lajes[n].estacas] == [(5.0, 5.0)]
    janela.pilha_desfazer.undo()
    assert [(e.x, e.y) for e in fund.lajes[n].estacas] == [(2.0, 2.0)]


def test_ifc_com_as_estacas(tmp_path):
    ifcopenshell = pytest.importorskip("ifcopenshell")
    from estructo.bim import exportar_ifc
    ed, _fund, laje = _radier()
    laje.estacas = [EstacaRadier("E1", x=3.0, y=3.0, comprimento=10.0), EstacaRadier("E2", x=6.0, y=3.0, comprimento=10.0)]
    exportar_ifc.exportar_edificio(ed, tmp_path / "radier.ifc")
    assert len(ifcopenshell.open(str(tmp_path / "radier.ifc")).by_type("IfcPile")) == 2
