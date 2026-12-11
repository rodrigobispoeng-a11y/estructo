"""Estilos de plotagem (pedidos do Eng. Rodrigo de 21/11/2026 23h40–23h41): estilos com nome sobre o estado fôrmas do
esquema (o que aparece e o estilo da linha de cada parte); os do programa (fôrmas, locação de pilares, de estacas,
corte), os salvos pelo usuário e o estilo de cada categoria de pavimento, aplicado sozinho na planta. Locação de
estacas, como ele descreveu: blocos pontilhados, sem a seção do pilar nem a dimensão dele."""
import pytest

from estructo.desenho import esquema_plotagem as ep
from estructo.desenho import estilos_plotagem as es
from estructo.fundacoes.blocos import arranjos as ar
from estructo.modelo import blocos as bl

from tests.test_bloco_q2b2 import _caso


def _bloco():
    proj, ed, fund = _caso([(5.0, 2.0)])
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[4][0], 0.5, nome="B1")
    fund.blocos.append(b)
    return proj, ed, fund, b


def test_padroes_e_locacao_de_estacas():
    assert list(es.PADROES) == ["Planta de fôrmas", "Locação de pilares", "Locação de estacas",
                                "Locação das estacas na folha", "Corte"]
    est = es.PADROES["Locação de estacas"]
    assert est["Bloco.contorno"] == {"estilo_linha": "Pontilhada"}
    assert est["Pilar.contorno"] == {"visivel": False} and est["Pilar.dimensao"] == {"visivel": False}
    assert "Pilar.titulo" not in est                                 # o título do pilar continua
    for nome, estilo in es.PADROES.items():
        assert es.validar({"estilos": {}, "por_categoria": {}}) == [] and es.validar(
            {"estilos": {f"{nome} 2": estilo}}) == []
    p = ep.padrao().propriedades("Bloco", "contorno", "formas")
    novo = es.aplicar(p, est, "Bloco", "contorno")
    assert novo.estilo_linha == "Pontilhada" and novo.nivel == p.nivel and p.estilo_linha != "Pontilhada"


def test_salvar_apagar_e_categorias():
    with pytest.raises(es.EstilosInvalidos):
        es.com_estilo_salvo({}, "Corte", {})                         # nome do programa
    with pytest.raises(es.EstilosInvalidos):
        es.com_estilo_salvo({}, "X", {"Pilar.nada": {"visivel": False}})
    dados = es.com_estilo_salvo({}, "Meu", {"Viga.face": {"estilo_linha": "Tracejada"}})
    dados = es.com_categoria(dados, "Fundação", "Meu")
    assert es.da_categoria(dados, "Fundação") == "Meu" and es.da_categoria(dados, "Tipo") == "Planta de fôrmas"
    assert es.validar(dados) == []
    assert es.validar({"por_categoria": {"Tipo": "Nenhum"}}) != []
    sem = es.sem_estilo(dados, "Meu")
    assert es.da_categoria(sem, "Fundação") == "Planta de fôrmas" and "Meu" not in es.todos(sem)


def test_vista_aplica_o_estilo_so_na_plotagem(qtbot):
    from estructo_ui.planta.vista import VistaPlanta
    _proj, ed, fund, b = _bloco()
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, fund.id)
    v.definir_estilo_plotagem("Locação de estacas")
    assert v.parte("Bloco", "contorno").estilo_linha != "Pontilhada"      # modelador: o estilo não vale
    v.definir_estado_plotagem("formas")
    assert v.parte("Bloco", "contorno").estilo_linha == "Pontilhada"
    assert not v.itens["P1"][0].isVisible()                         # sem a seção do pilar
    dim, _sup = v.rotulos_dim["P1"]
    assert not dim.isVisible() and v.rotulos["P1"].isVisible()      # sem a dimensão; o título fica
    v.definir_estilo_plotagem(None)                                 # volta ao da categoria (fôrmas)
    assert v.estilo_plotagem() == "Planta de fôrmas" and v.itens["P1"][0].isVisible()


def test_estilo_pela_categoria_do_pavimento(qtbot):
    from estructo_ui.planta.vista import VistaPlanta
    _proj, ed, fund, b = _bloco()
    ed.estilos_plotagem = {"por_categoria": {"Fundação": "Locação de estacas"}}
    assert fund.tipo == "Fundação"
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, fund.id)
    v.definir_estado_plotagem("formas")
    assert v.estilo_plotagem() == "Locação de estacas" and not v.itens["P1"][0].isVisible()
    v.definir_pavimento(ed.pavimentos[1].id)                         # o Tipo continua nas fôrmas
    assert v.estilo_plotagem() == "Planta de fôrmas"


def test_janela_salva_estilo_e_categoria(qtbot):
    from estructo_ui.janelas.estilos_plotagem import JanelaEstilosPlotagem
    j = JanelaEstilosPlotagem({}, "Locação de estacas", perguntar_nome=lambda t, r, x: ("Estacas da obra", True))
    qtbot.addWidget(j)
    assert j.estilo_atual() == "Locação de estacas" and not j.botao_apagar.isEnabled()
    assert j.salvar_como() and j.estilo_atual() == "Estacas da obra"
    j.definir_parte("Eixo", "bolha", visivel=False)
    j.definir_categoria("Fundação", "Estacas da obra")
    dados = j.dados()
    estilo = dados["estilos"]["Estacas da obra"]
    assert estilo["Bloco.contorno"] == {"estilo_linha": "Pontilhada"} and estilo["Eixo.bolha"] == {"visivel": False}
    assert dados["por_categoria"] == {"Fundação": "Estacas da obra"} and j.alterado()


def test_janela_principal_aplica_e_grava(qtbot, tmp_path):
    from estructo.modelo import Obra, Projeto
    from estructo.modelo.arquivo import abrir, salvar
    from estructo_ui.janela_principal import JanelaPrincipal
    _proj, ed, fund, b = _bloco()
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.abrir_modelador(("pavimento", ed.id, fund.id))
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]

    def executar(dialogo):
        dialogo.definir_categoria("Fundação", "Locação de estacas")
        dialogo.lista.setCurrentRow(dialogo.nomes().index("Corte"))
        dialogo._aplicar_na_planta()
        return True
    janela.executar_janela_esquema = executar
    assert janela.editar_estilos_plotagem()
    assert ed.estilos_plotagem == {"por_categoria": {"Fundação": "Locação de estacas"}}
    assert planta.estilo_plotagem() == "Corte"                       # a escolha da planta vale sobre a categoria
    caminho = tmp_path / "p.estr"
    salvar(janela.projeto, caminho)
    assert abrir(caminho).edificios[0].estilos_plotagem == ed.estilos_plotagem


def test_hachura_de_preenchimento_no_estilo(qtbot):
    """22/11/2026 00h28: «inclua inclusive a opção de alterar o estilo de hachura de preenchimento dos elementos»."""
    from PySide6.QtCore import Qt
    from estructo_ui.janelas.estilos_plotagem import JanelaEstilosPlotagem
    from estructo_ui.planta.vista import VistaPlanta
    assert es.validar({"estilos": {"H": {"Bloco.preenchimento": {"hachura_padrao": "Diagonal",
                                                                  "hachura_nivel": 8}}}}) == []
    assert es.validar({"estilos": {"H": {"Bloco.preenchimento": {"hachura_padrao": "Xadrez"}}}}) != []
    assert es.validar({"estilos": {"H": {"Bloco.preenchimento": {"hachura_nivel": 300}}}}) != []
    j = JanelaEstilosPlotagem({}, "Planta de fôrmas", perguntar_nome=lambda t, r, x: ("Hachurado", True))
    qtbot.addWidget(j)
    assert j.salvar_como()
    j.definir_parte("Bloco", "preenchimento", visivel=True, hachura="Diagonal", cor_hachura=8)
    assert j.dados()["estilos"]["Hachurado"]["Bloco.preenchimento"] == {      # liga o que o esquema esconde
        "visivel": True, "hachura_padrao": "Diagonal", "hachura_nivel": 8}
    _proj, ed, fund, b = _bloco()
    ed.estilos_plotagem = j.dados()
    v = VistaPlanta()
    qtbot.addWidget(v)
    v.carregar(ed, fund.id)
    v.definir_estilo_plotagem("Hachurado")
    v.definir_estado_plotagem("formas")
    p = v.parte("Bloco", "preenchimento")
    assert p.hachura_padrao == "Diagonal" and p.hachura_nivel == 8
    assert v.itens[b.id][0].brush().style() != Qt.BrushStyle.SolidPattern
