"""Pedido do Eng. Rodrigo (22/11/2026 01h22 de Cuiabá, D-470): reservatório circular (caixa d'água) com lista dos
modelos comuns (Fortlev).

Oráculos à mão:
- peso da água: γw = 10 kN/m³ (NBR 6120:2019, tabela 1) × 1.000 L = 1 m³ → 10 kN; 15.000 L → 150 kN;
- pressão na base de 1,16 m (1.000 L): 10 / (π·1,16²/4) = 10 / 1,056832 = 9,4622 kN/m²;
- na L1 = [0; 4] × [0; 2,5], centro em (2,0; 1,25): balanço da grelha (F, Σ F·y, Σ F·x) = (10; 12,5; 20);
  centro em (1,0; 1,0), 500 L: F = 5 → (5; 5; 5).
"""
import math

import pytest
from PySide6.QtCore import Qt

from estructo.analitico import cargas as cg
from estructo.analitico import grelha
from estructo.cargas import reservatorios as rs
from estructo.cargas import somatorios as som
from estructo.modelo import ERRO, CasoCarga, arquivo, comandos as cmd, validar
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso


def _erros(proj):
    return [p for p in validar(proj) if p.severidade == ERRO and p.caminho != "obra.nome"]


def _grelha(proj, ed, tipo):
    return cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, 1), tipo.id, 1)


def _rs(ponto, modelo="FTL1000", **kw):
    r = rs.POR_CODIGO[modelo]
    return el.CargaReservatorio("RS1", pontos=[ponto], modelo=modelo, capacidade=r.capacidade,
                                diametro=r.diametro_base, altura=r.altura, **kw)


def test_catalogo_e_peso():
    assert len(rs.RESERVATORIOS) == 14
    assert rs.peso_agua(1000) == pytest.approx(10.0) and rs.peso_agua(15000) == pytest.approx(150.0)
    assert rs.pressao_na_base(1000, 1.16) == pytest.approx(10 / (math.pi * 1.16 ** 2 / 4), rel=1e-12)
    assert rs.pressao_na_base(1000, 1.16) == pytest.approx(9.4622, abs=1e-4)
    r = rs.POR_CODIGO["FTL1000"]
    assert (r.diametro_base, r.diametro_tampa, r.altura) == (1.16, 1.52, 0.97)


@pytest.mark.parametrize("ponto,modelo,esperado", [((2.0, 1.25), "FTL1000", (10.0, 12.5, 20.0)),
                                                   ((1.0, 1.0), "FTL500", (5.0, 5.0, 5.0))])
def test_grelha_peso_no_centro(ponto, modelo, esperado):
    proj, ed, tipo, _laje = _caso()
    tipo.cargas_reservatorio.append(_rs(ponto, modelo))
    assert not _erros(proj)
    g = _grelha(proj, ed, tipo)
    assert cg.balanco(g)["Permanente"] == pytest.approx(esperado, rel=1e-9)
    assert any(c.origem[0].motivo == "carga_reservatorio" for c in g.cargas_concentradas)


def test_somatorio_caso_do_usuario_e_arquivo(tmp_path):
    proj, ed, tipo, _laje = _caso()
    agua = CasoCarga("Água", "Variável")
    ed.casos_carga.append(agua)
    tipo.cargas_reservatorio.append(_rs((2.0, 1.25), natureza="Variável", caso_id=agua.id))
    assert not _erros(proj)
    s = som.somar(proj, ed, tipo.id)
    p, = [x for x in s.parcelas if x.parte == "reservatorio"]
    assert (p.caso, p.total) == ("Água", pytest.approx(10.0)) and "1.000 L" in p.descricao
    assert cg.balanco(_grelha(proj, ed, tipo))["Água"] == pytest.approx((10.0, 12.5, 20.0), rel=1e-9)
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "r.estr"))
    c, = lido.edificios[0].pavimentos[1].cargas_reservatorio
    assert (c.pontos, c.modelo, c.diametro, c.caso_id) == ([(2.0, 1.25)], "FTL1000", 1.16, agua.id)


@pytest.mark.parametrize("campo,valor", [("diametro", 0.0), ("capacidade", -1.0), ("modelo", "XYZ"),
                                         ("natureza", "Outra")])
def test_validacao(campo, valor):
    proj, _ed, tipo, _laje = _caso()
    r = _rs((2.0, 1.25))
    setattr(r, campo, valor)
    tipo.cargas_reservatorio.append(r)
    assert any(p.caminho.endswith(f".{campo}") for p in _erros(proj))


def test_comando_recusa_sobre_furo_e_fora_e_anda_com_mover():
    _proj, ed, tipo, laje = _caso()
    laje.furos = [[(1.0, 1.0), (1.5, 1.0), (1.5, 1.5), (1.0, 1.5)]]
    with pytest.raises(cmd.ComandoRecusado):
        cmd.criar(ed, _rs((1.25, 1.25)), tipo.id)
    with pytest.raises(cmd.ComandoRecusado):
        cmd.criar(ed, _rs((8.0, 8.0)), tipo.id)
    dif = cmd.criar(ed, _rs((3.0, 1.25)), tipo.id)
    cmd.aplicar(ed, dif)
    c, = tipo.cargas_reservatorio
    cmd.aplicar(ed, cmd.mover(ed, [c.id], 0.5, 0.0))
    assert tipo.cargas_reservatorio[0].pontos == [(3.5, 1.25)]


# --- Tela (D-470) ---------------------------------------------------------------------------------------------------

TF = 9.80665


def test_janela_do_reservatorio(qtbot):
    """Modelo 5.000 L: base 1,85 m; peso 50 kN = 50 / 9,80665 = 5,099 tf. Dimensões digitadas: 2.000 L, ø 1,50 m."""
    from estructo_ui.janelas.reservatorio import JanelaReservatorio
    _proj, ed, _tipo, _laje = _caso()
    j = JanelaReservatorio(_rs((2.0, 1.25)), ed, "TQS")
    qtbot.addWidget(j)
    j.modelo.setCurrentIndex(j.modelo.findData("FTL5000"))
    c = j.carga()
    assert (c.modelo, c.capacidade, c.diametro, c.peso) == ("FTL5000", 5000, 1.85, pytest.approx(50.0))
    assert "5,099 tf" in j.conta.text().replace(".", ",")
    j.modelo.setCurrentIndex(j.modelo.findData(""))
    j.capacidade.setText("2000")
    j.diametro.setText("1,50")
    c = j.carga()
    assert (c.modelo, c.capacidade, c.diametro) == ("", 2000, 1.5)


def test_comando_cria_desenha_e_edita(qtbot):
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.planta import vista as vp
    _proj, ed, tipo, _laje = _caso()
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    planta = vp.VistaPlanta()
    qtbot.addWidget(planta)
    planta.carregar(ed, tipo.id)
    jp._executar_dominio = lambda dif, _orig=jp._executar_dominio: (_orig(dif), planta.carregar(ed, tipo.id,
                                                                                               False))[0]
    jp.perguntar_reservatorio = lambda carga, edificio, titulo="": carga
    assert jp.criar_reservatorio(planta, (2.0, 1.25))
    c, = tipo.cargas_reservatorio
    assert (c.nome, c.modelo, c.pontos) == ("RS1", "FTL1000", [(2.0, 1.25)])
    textos = [i.text() for i in planta.itens_desenho[c.id] if isinstance(i, QGraphicsSimpleTextItem)]
    assert textos == ["RS1 1.000 L", "1.02 tf"]
    assert not jp.criar_reservatorio(planta, (8.0, 8.0))          # fora da estrutura (D-466)

    def maior(carga, edificio, titulo=""):
        import copy
        nova = copy.deepcopy(carga)                       # a janela devolve uma cópia, não o objeto do modelo
        nova.modelo, nova.capacidade, nova.diametro = "FTL2000", 2000, 1.55
        return nova
    jp.perguntar_reservatorio = maior
    assert jp.editar_reservatorio(c.id)
    assert tipo.cargas_reservatorio[0].capacidade == 2000
    jp.pilha_desfazer.undo()
    assert tipo.cargas_reservatorio[0].capacidade == 1000


def test_reservatorio_escolhido_antes_preso_ao_cursor_e_so_dentro_da_laje(qtbot):
    """Pedido de 23/11/2026 10h33: primeiro a carga (a janela), depois ela fica presa ao cursor (prévia tracejada do
    diâmetro) e o clique só posiciona; no vazio ou passando da laje, erro «a carga deve estar contida inteiramente na
    laje» e o comando continua. 10h33: depois de inserida, move livremente (Mover). Oráculo: L1 = [0; 4] × [0; 2,5],
    FTL1000 de base 1,16 m (raio 0,58): centro (2,0; 1,25) cabe; (0,3; 1,25) passa da borda x = 0."""
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import comandos as cm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.planta import vista as vp
    _proj, ed, tipo, _laje = _caso()
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    planta = vp.VistaPlanta()
    qtbot.addWidget(planta)
    planta.carregar(ed, tipo.id)
    jp._executar_dominio = lambda dif, _orig=jp._executar_dominio: (_orig(dif), planta.carregar(ed, tipo.id,
                                                                                               False))[0]
    perguntas = []
    jp.perguntar_reservatorio = lambda carga, edificio, titulo="": perguntas.append(titulo) or carga
    assert jp._escolher_reservatorio(planta) and perguntas == ["Reservatório RS1"]
    planta.iniciar_anotacao("reservatorio")
    planta.ponto_cursor = (2.0, 1.25)
    planta._desenhar_previa()
    r = planta.previa.path().boundingRect()
    assert (r.width(), r.height()) == (pytest.approx(1.16), pytest.approx(1.16))
    assert r.center().x() == pytest.approx(2.0) and r.center().y() == pytest.approx(1.25)
    assert planta.previa.pen().style() != Qt.PenStyle.SolidLine        # tracejada, como a do pilar
    assert not jp.criar_reservatorio(planta, (0.3, 1.25))               # passa da borda: recusa
    assert "contida inteiramente na laje" in jp.texto_estado.text()
    assert not jp.criar_reservatorio(planta, (8.0, 8.0))               # no vazio
    assert tipo.cargas_reservatorio == [] and len(perguntas) == 1       # o clique não reabre a janela
    assert jp.criar_reservatorio(planta, (2.0, 1.25))
    c, = tipo.cargas_reservatorio
    assert (c.nome, c.pontos) == ("RS1", [(2.0, 1.25)])
    jp._executar_dominio(cm.mover(ed, [c.id], 0.3, -0.2))              # Mover: anda livremente
    assert tipo.cargas_reservatorio[0].pontos == [pytest.approx((2.3, 1.05))]
