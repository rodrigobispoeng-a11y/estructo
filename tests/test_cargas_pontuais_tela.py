"""Fatia 1 da frente de cargas (22/11/2026), na tela: janela da carga pontual, janela dos casos de carga, comando
«Carga pontual» na planta e o desenho das cargas (modelo do TQS enviado pelo Eng. Rodrigo; D-460 a D-462).

Oráculo das unidades: 1 tf = 9,80665 kN (`estructo.unidades`, g padrão); 0,85 tf/m = 8,3356525 kN/m.
"""
import pytest
from PySide6.QtWidgets import QGraphicsSimpleTextItem

from estructo.desenho import cargas_planta as cp
from estructo.modelo import CasoCarga, Obra, Projeto
from estructo.modelo import elementos as el
from estructo_ui.janelas.carga_pontual import JanelaCargaPontual
from estructo_ui.janelas.casos_carga import JanelaCasosCarga

from test_cargas_k4a import _caso

TF = 9.80665


def test_textos_no_formato_do_tqs():
    """«CD g/q tf/m2» (3 casas), «CL g tf/m» (2 casas), uma linha por componente da pontual (2 casas)."""
    laje = [el.CargaAplicada("Permanente", 0.1 * TF), el.CargaAplicada("Variável", 0.15 * TF)]
    assert cp.rotulo_area(laje) == "CD 0.100/0.150 tf/m2"
    assert cp.rotulo_area(laje[:1]) == "CD 0.100 tf/m2"
    assert cp.rotulo_linear([el.CargaAplicada("Permanente", 0.85 * TF)]) == "CL 0.85 tf/m"
    c = el.CargaPontual(permanente=[TF, TF, TF, 25 * TF, 50 * TF], variavel=[0, 2 * TF, 0, 0, 0])
    assert cp.linhas_pontual(c) == ["FX 1.00 tf", "FY 1.00/2.00 tf", "FZ 1.00 tf", "MX 25.00 tfm", "MY 50.00 tfm"]
    assert cp.linhas_pontual(el.CargaPontual(permanente=[0, 0, 2 * TF, 0, 0])) == ["FZ 2.00 tf"]


def test_janela_da_pontual_le_tf_e_caso(qtbot):
    _proj, ed, _tipo, _laje = _caso()
    uso = CasoCarga("Equipamento", "Variável")
    ed.casos_carga.append(uso)
    j = JanelaCargaPontual(el.CargaPontual("C1", pontos=[(1.0, 1.0)]), ed, "TQS")
    qtbot.addWidget(j)
    assert not j.barra.botao_aplicar.isEnabled()                  # tudo zero: nada a lançar
    j.campos[2][0].setText("1")                                   # FZ permanente 1 tf
    j.campos[2][1].setText("0,5")                                 # FZ acidental 0,5 tf
    j.campos[3][0].setText("x")
    assert not j.barra.botao_aplicar.isEnabled() and "MX" in j.barra.motivo.text()
    j.campos[3][0].setText("2")                                   # MX 2 tf·m
    j.caso_q.setCurrentIndex(j.caso_q.findData(uso.id))
    c = j.carga()
    assert c.permanente == pytest.approx([0, 0, TF, 2 * TF, 0], rel=1e-12)
    assert c.variavel == pytest.approx([0, 0, 0.5 * TF, 0, 0], rel=1e-12)
    assert (c.caso_permanente, c.caso_variavel, c.ponto) == ("", uso.id, (1.0, 1.0))


def test_janela_dos_casos_nao_remove_caso_em_uso(qtbot):
    _proj, ed, _tipo, laje = _caso()
    paredes, livre = CasoCarga("Paredes", "Permanente"), CasoCarga("Livre", "Variável")
    ed.casos_carga += [paredes, livre]
    laje.cargas.append(el.CargaAplicada("Permanente", 1.0, "alvenaria", caso=paredes.id))
    j = JanelaCasosCarga(ed)
    qtbot.addWidget(j)
    assert j.tabela.rowCount() == 4 and j.tabela.item(2, 3).text() == "1"
    j.tabela.selectRow(2)
    assert not j.botao_remover.isEnabled()                        # em uso
    j.tabela.selectRow(0)
    assert not j.botao_remover.isEnabled()                        # padrão
    j.tabela.selectRow(3)
    j.remover()
    j.adicionar("Permanente")
    assert "repetido" in j.barra.motivo.text().lower()
    j.tabela.item(3, 0).setText("Revestimento")
    assert [(c.nome, c.natureza, c.id) for c in j.casos()][0] == ("Paredes", "Permanente", paredes.id)
    assert [c.nome for c in j.casos()] == ["Paredes", "Revestimento"] and j.barra.botao_aplicar.isEnabled()


def test_comando_na_planta_cria_desenha_e_desfaz(qtbot):
    """Clique em (3,0; 1,2) na laje: a janela devolve FZ = 1 tf e a carga entra pelo comando (Ctrl+Z desfaz); a planta
    mostra os dois círculos e a linha «FZ 1.00 tf», e a laje com carga por área fica verde."""
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.planta import vista as vp
    proj, ed, tipo, laje = _caso()
    proj.obra = Obra("X", autores=["A"])
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    planta = vp.VistaPlanta()
    qtbot.addWidget(planta)
    planta.carregar(ed, tipo.id)
    vistos = []

    def responder(carga, edificio, titulo="Carga pontual"):
        vistos.append((carga.nome, carga.ponto))
        carga.permanente = [0.0, 0.0, TF, 0.0, 0.0]
        return carga
    jp.perguntar_carga_pontual = responder
    jp._executar_dominio = lambda dif, _orig=jp._executar_dominio: (_orig(dif), planta.carregar(ed, tipo.id,
                                                                                               False))[0]
    assert jp.criar_carga_pontual(planta, (3.0, 1.2))
    assert vistos == [("C1", (3.0, 1.2))]
    c, = tipo.cargas_pontuais
    textos = [i.text() for i in planta.itens_desenho[c.id] if isinstance(i, QGraphicsSimpleTextItem)]
    assert textos == ["FZ 1.00 tf"]
    assert planta.itens_desenho[c.id][0].path().elementCount() > 0          # os dois círculos
    assert jp.criar_carga_pontual(planta, (1.0, 1.0)) and tipo.cargas_pontuais[1].nome == "C2"
    jp.pilha_desfazer.undo()
    assert [x.nome for x in tipo.cargas_pontuais] == ["C1"]
    laje.cargas.append(el.CargaAplicada("Permanente", 1.0))
    planta.carregar(ed, tipo.id, False)
    assert planta._lajes_com_carga == {laje.id}
    item = planta.itens[laje.id][0]
    assert item.brush().color().name().upper() == vp.CORES_CARGAS[planta.fundo_e_escuro()]["laje"].upper()


def test_modelo_de_vista_formas_nao_mostra_cargas(qtbot):
    from estructo.vistas import modelos_iniciais
    from estructo_ui.planta import vista as vp
    _proj, ed, tipo, laje = _caso()
    laje.cargas.append(el.CargaAplicada("Permanente", 1.0))
    tipo.cargas_pontuais.append(el.CargaPontual(pontos=[(1.0, 1.0)], permanente=[0, 0, 5, 0, 0]))
    planta = vp.VistaPlanta()
    qtbot.addWidget(planta)
    planta.carregar(ed, tipo.id)
    assert tipo.cargas_pontuais[0].id in planta.itens_desenho
    formas = next(m for m in modelos_iniciais() if m.nome == "Fôrmas")
    planta.modelo_vista = formas
    planta.carregar(ed, tipo.id, False)
    assert tipo.cargas_pontuais[0].id not in planta.itens_desenho and not planta._lajes_com_carga


def test_texto_cd_abaixo_do_titulo_e_da_dimensao_da_laje(qtbot):
    """Pedido do Eng. Rodrigo (22/11/2026 20h22, Cuiabá): «CD» logo abaixo do título e da dimensão da laje, centrado no
    título (antes: canto inferior direito). Oráculo geométrico: centro x do texto = centro x do título; topo do texto
    abaixo da base da dimensão (a distância à marca de nível está no teste seguinte)."""
    from estructo_ui.planta import vista as vp
    _proj, ed, tipo, laje = _caso()
    laje.cargas.append(el.CargaAplicada("Permanente", 1.0))
    planta = vp.VistaPlanta()
    qtbot.addWidget(planta)
    planta.carregar(ed, tipo.id)
    raiz = next(i for i in planta.cena.items() if i.data(1) == "carga_area")
    texto, = [i for i in raiz.childItems() if isinstance(i, QGraphicsSimpleTextItem)]
    assert texto.text() == "CD 0.102 tf/m2"
    titulo = planta.rotulos[laje.id]
    caixa = titulo.sceneBoundingRect()
    for filho in titulo.childItems():
        if filho.isVisible():
            caixa = caixa.united(filho.sceneBoundingRect())
    t = texto.sceneBoundingRect()
    altura = vp.pl.altura_no_modelo(cp.ALTURA_TEXTO_MM, planta.escala_vista)
    assert t.center().x() == pytest.approx(titulo.sceneBoundingRect().center().x(), abs=1e-6)
    assert caixa.top() - 6 * altura < t.bottom() <= caixa.top()          # y para cima: bottom() é o topo do texto



def test_cd_abaixo_da_marca_de_nivel_automatica(qtbot):
    """Pedido do Eng. Rodrigo (22/11/2026 20h46, Cuiabá): o «CD» fica abaixo da marca de nível automática, que não se
    move (oráculo: a posição da marca é a mesma com e sem carga, e as caixas na cena não se cruzam)."""
    from estructo_ui.planta import vista as vp
    _proj, ed, tipo, laje = _caso()
    planta = vp.VistaPlanta()
    qtbot.addWidget(planta)
    planta.carregar(ed, tipo.id)
    f = next(x for x in planta.figuras if x.elemento_id == laje.id)
    antes = planta.posicoes_marcas_nivel(f)
    laje.cargas.append(el.CargaAplicada("Permanente", 1.0))
    planta.carregar(ed, tipo.id, False)
    f = next(x for x in planta.figuras if x.elemento_id == laje.id)
    assert planta.posicoes_marcas_nivel(f) == antes
    raiz = next(i for i in planta.cena.items() if i.data(1) == "carga_area")
    texto, = [i for i in raiz.childItems() if isinstance(i, QGraphicsSimpleTextItem)]
    marca = next(m for m in planta.marcas_nivel_itens.values())
    caixa_marca = marca.sceneBoundingRect()
    for filho in marca.childItems():
        caixa_marca = caixa_marca.united(filho.sceneBoundingRect())
    t = texto.sceneBoundingRect()
    assert t.bottom() <= caixa_marca.top()                    # y para cima: o topo do texto abaixo da marca toda
    assert t.center().x() == pytest.approx(planta.rotulos[laje.id].sceneBoundingRect().center().x(), abs=1e-6)
