"""Q.2b2: bloco do arranjo padrão sob um ou vários pilares (domínio do lançamento). Oráculos de geometria à mão."""
from __future__ import annotations

import math

import pytest

from estructo.fundacoes.blocos import arranjos as ar
from estructo.geometria import poligonos as pg
from estructo.modelo import ERRO, Edificio, Pavimento, Projeto, validar
from estructo.modelo import blocos as bl
from estructo.modelo import elementos as el


def _caso(posicoes, b=0.20, h=0.50):
    ed = Edificio("Blocos", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    fund, tipo = ed.pavimentos
    for i, (x, y) in enumerate(posicoes, 1):
        p = el.Pilar(f"P{i}", id=f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id,
                     nasce_em="Pilar, bloco, sapata ou tubulão")
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        ed.pilares.append(p)
    return Projeto(edificios=[ed]), ed, fund


def _plano(pts):
    return [c for q in sorted(pts) for c in q]


def _lados(secao):
    xs, ys = [q[0] for q in secao], [q[1] for q in secao]
    return max(xs) - min(xs), max(ys) - min(ys)


def test_um_pilar_quatro_estacas():
    proj, ed, fund = _caso([(5.0, 2.0)])                  # pilar 0,20 (x) × 0,50 (y), ângulo 0
    lx, ly = 0.20, 0.50
    assert _lados(bl.secao_do_pilar(ed, ed.pilares[0], fund.id)) == pytest.approx((lx, ly))
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[4][0], 0.5)
    # centro no centroide do pilar; eixos a ±3·D/2 = ±0,75; contorno a D/2 + 0,15 = 0,40 dos eixos → ±1,15
    assert b.origem == pytest.approx((5.0, 2.0)) and b.angulo == 0.0 and b.pilares == ["P1"]
    assert _plano((e.x, e.y) for e in b.estacas) == pytest.approx(
        _plano([(-0.75, -0.75), (0.75, -0.75), (-0.75, 0.75), (0.75, 0.75)]))
    assert _plano(b.contorno) == pytest.approx(_plano([(-1.15, -1.15), (1.15, -1.15), (1.15, 1.15), (-1.15, 1.15)]))
    # altura rígida (D-211, o maior dos dois critérios):
    #   por estaca: c = distância do eixo (0,75; 0,75) ao canto do pilar (0,10; 0,25) = √(0,65² + 0,50²) = 0,8201
    #               → 2c/3 = 0,5467
    #   por direção: x (2,30 − 0,20)/3 = 0,70; y (2,30 − 0,50)/3 = 0,60
    #   máximo 0,70 → 0,70 m (já múltiplo de 5 cm)
    assert 2 * math.hypot(0.65, 0.50) / 3 == pytest.approx(0.5467, abs=1e-4)
    assert b.altura == pytest.approx(0.70)
    fund.blocos.append(b)
    assert not [p for p in validar(proj) if p.severidade == ERRO and "blocos" in p.caminho]


def test_dois_pilares_alinhados_pelo_eixo_e_contorno_ampliado():
    # P1 (0; 0) e P2 (3; 4): centro (1,5; 2), eixo x do bloco a atan(4/3) = 53,13°; 2 estacas a ±0,6 m no eixo
    proj, ed, fund = _caso([(0.0, 0.0), (3.0, 4.0)])
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1", "P2"], ar.CATALOGO[2][0], 0.4, altura=1.2)
    assert b.origem == pytest.approx((1.5, 2.0)) and b.angulo == pytest.approx(math.atan2(4, 3))
    assert _plano(q for _, q in bl.estacas_na_planta(b)) == pytest.approx(
        _plano([(1.5 - 0.36, 2.0 - 0.48), (1.5 + 0.36, 2.0 + 0.48)]))
    # os pilares (a ±2,5 m do centro) saem do contorno das estacas: retângulo que envolve tudo, com a folga de 0,15
    for p in ed.pilares:
        for q in bl.secao_do_pilar(ed, p, fund.id):
            u, v = bl.para_local(b, q)
            assert pg.ponto_no_poligono((u, v), b.contorno) == pg.DENTRO
            assert min(pg.distancia_ponto_segmento((u, v), a, c) for a, c in
                       zip(b.contorno, b.contorno[1:] + b.contorno[:1])) >= 0.15 - 1e-9
    assert b.altura == 1.2
    fund.blocos.append(b)
    assert not [p for p in validar(proj) if p.severidade == ERRO and "blocos" in p.caminho]


def test_criterios_do_projeto_no_lancamento():
    # espaçamento 2,5·D e folga 0,20 sobrescritos no projeto: eixos a ±2,5·0,4/2 = ±0,5; contorno a 0,2 + 0,2 = ±0,9
    from estructo.fundacoes.blocos.criterios import parametros
    from estructo.modelo import Criterio
    _proj, ed, fund = _caso([(0.0, 0.0)])
    crit = parametros([Criterio("blocos_espacamento_min_d", 2.5), Criterio("blocos_folga_borda", 0.20)])
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[2][0], 0.4, criterios=crit)
    assert _plano((e.x, e.y) for e in b.estacas) == pytest.approx(_plano([(-0.5, 0.0), (0.5, 0.0)]))
    assert max(q[0] for q in b.contorno) == pytest.approx(0.9)


def test_validacao_da_rigidez_da_cabeca():
    from estructo.fundacoes.blocos import contrato as ct
    proj, ed, fund = _caso([(0.0, 0.0)])
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[1][0], 0.4)
    b.estacas = [ct.Estaca("E1", 0.0, 0.0, 0.4, rigidez_axial=1e5, rigidez_transversal=0.0, rigidez_acoplada=5.0)]
    fund.blocos.append(b)
    erros = [p for p in validar(proj) if p.severidade == ERRO and "blocos" in p.caminho]
    assert any("rigidez da cabeça" in p.mensagem for p in erros)


def test_recusas():
    proj, ed, fund = _caso([(0.0, 0.0)])
    tipo = ed.pavimentos[1]
    with pytest.raises(ValueError, match="não nasce"):
        bl.bloco_sob_pilares(ed, tipo.id, ["P1"], ar.CATALOGO[1][0], 0.4)
    with pytest.raises(ValueError, match="ao menos um"):
        bl.bloco_sob_pilares(ed, fund.id, [], ar.CATALOGO[1][0], 0.4)
    with pytest.raises(ValueError, match="inexistente"):
        bl.bloco_sob_pilares(ed, fund.id, ["X"], ar.CATALOGO[1][0], 0.4)


# --- tela -----------------------------------------------------------------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_figura_do_bloco_na_planta():
    from estructo import planta as pl
    _proj, ed, fund = _caso([(5.0, 2.0)])
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[3][0], 0.4, nome="B1")
    fund.blocos.append(b)
    (f,) = [x for x in pl.figuras_da_planta(ed, fund.id) if x.tipo == "Bloco"]
    assert f.titulo == "B1" and f.dimensao == f"h={round(b.altura * 100)}"
    assert len(f.arestas) == 3 * pl.LADOS_ESTACA                 # 3 estacas, cada uma um polígono de 32 lados
    raio = {round(math.dist(a, q), 9) for a, _ in f.arestas for _, q in bl.estacas_na_planta(b)
            if math.dist(a, q) < 0.3}
    assert raio == {0.2}


def test_lancar_bloco_pela_tela(janela_planta):
    """Q.2b4 (fluxo do Eng. Rodrigo, 13/11/2026): Modelagem › Fundação abre a janela com as dimensões (espaçamento e
    folga vindos dos critérios do projeto); Aplicar passa à planta, que pede os pilares; o Enter sem pilar avisa e
    continua esperando; com o pilar escolhido, o Enter cria o bloco pelo comando de domínio, a planta o desenha e
    seleciona; Ctrl+Z desfaz; pilar já num bloco é recusado; Esc cancela."""
    janela, planta, ed, _tipo = janela_planta
    fund = next(p for p in ed.pavimentos if p.nome == "Fundação")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(fund.id))
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    from estructo.modelo import Criterio
    janela.projeto.criterios.append(Criterio("blocos_espacamento_min_d", 2.5))     # vale na janela
    assert janela.registro.implementado("modelagem.fundacao")
    vistos = {}

    def aceitar(d):
        vistos["espacamento"] = d.espacamento.value()
        d.n.setCurrentIndex(list(ar.CATALOGO).index(2))
        return True
    assert janela.lancar_bloco(aceitar)
    assert vistos["espacamento"] == pytest.approx(2.5)
    assert planta.confirma_selecao and not fund.blocos            # espera os pilares
    janela._selecionar_do_3d(frozenset())
    planta.repetirPedido.emit()                                    # Enter sem pilar
    assert not fund.blocos and "pilar" in janela.statusBar().currentMessage().lower()
    janela._selecionar_do_3d(frozenset({p1.id}))
    planta.repetirPedido.emit()                                    # o Enter (ou o botão direito) insere
    (b,) = fund.blocos
    assert b.nome == "B1" and b.pilares == [p1.id] and len(b.estacas) == 2
    assert abs(b.estacas[1].x - b.estacas[0].x) == pytest.approx(2.5 * 0.40)
    assert any(f.tipo == "Bloco" and f.elemento_id == b.id for f in planta.figuras)
    assert planta.selecao == frozenset({b.id}) and not planta.confirma_selecao

    def repete(d):                                                  # a janela repete as escolhas do último
        vistos["n"], vistos["folga"] = d.n.currentData(), d.folga.value()
        d.folga.setValue(0.25)
        return True
    assert janela.lancar_bloco(repete)
    assert vistos["n"] == 2
    janela._selecionar_do_3d(frozenset({p1.id}))
    assert not janela.concluir_bloco() and "já tem bloco" in janela.statusBar().currentMessage()
    planta.escNoSelecionar.emit()                                   # Esc cancela
    assert janela._bloco_por_selecao is None and not planta.confirma_selecao
    assert janela.desfazer_modelo()
    assert not fund.blocos


def test_botao_direito_confirma_o_bloco(janela_planta):
    """Com a janela esperando os pilares, o botão direito confirma como o Enter (e não abre o menu de contexto)."""
    janela, planta, ed, _tipo = janela_planta
    fund = next(p for p in ed.pavimentos if p.nome == "Fundação")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(fund.id))
    p1, p2 = (next(p for p in ed.pilares if p.nome == n) for n in ("P1", "P2"))
    assert janela.lancar_bloco(lambda d: True)
    janela._selecionar_do_3d(frozenset({p1.id, p2.id}))
    menus = []
    planta.menuPedido.connect(lambda *a: menus.append(a))
    from PySide6.QtCore import QPointF
    assert planta.botao_direito(QPointF(5, 5))
    (b,) = fund.blocos
    assert set(b.pilares) == {p1.id, p2.id} and not menus


def test_botao_direito_conclui_a_viga_entre_pilares(janela_planta):
    """Regra de 11/11/2026 (Enter e botão direito concluem), estendida no Q.2b4 à viga entre pilares."""
    janela, planta, ed, tipo = janela_planta
    janela.iniciar_comando("modelagem.viga")
    assert janela.iniciar_viga_entre_pilares() and planta.confirma_selecao
    a = ed.pilares[0]
    b = next(p for p in ed.pilares if abs(p.x - a.x) > 1e-6 and abs(p.y - a.y) > 1e-6)
    nv = len(tipo.vigas)
    janela._selecionar_do_3d(frozenset({a.id, b.id}))
    from PySide6.QtCore import QPointF
    assert planta.botao_direito(QPointF(5, 5))
    assert len(tipo.vigas) == nv + 1 and not planta.confirma_selecao


def test_previa_do_bloco_na_janela(qtbot):
    """Prévia em planta na janela das dimensões (Eng. Rodrigo, 13/11/2026), acompanhando os campos. 4 estacas em
    quadrado, D = 0,40 m, espaçamento 3·D = 1,20 m, folga 0,15 m: lado = 1,20 + 2·(0,20 + 0,15) = 1,90 m (à mão).
    Com 2,5·D: lado = 1,00 + 0,70 = 1,70 m."""
    from estructo_ui.blocos.lancamento import DialogoBloco
    d = DialogoBloco(anteriores={"n": 4, "diametro": 0.40, "espacamento": 3.0, "folga": 0.15})
    qtbot.addWidget(d)
    assert len(d.previa.estacas) == 4
    assert d.previa.medidas() == pytest.approx((1.90, 1.90))
    # cotas em cadeia: borda–eixo = D/2 + folga = 0,35; eixo–eixo = 1,20; eixo–borda = 0,35 (à mão)
    cx = d.previa.cadeia_x()
    assert [b - a for a, b in zip(cx, cx[1:])] == pytest.approx([0.35, 1.20, 0.35])
    d.espacamento.setValue(2.5)
    assert d.previa.medidas() == pytest.approx((1.70, 1.70))
    d.n.setCurrentIndex(list(ar.CATALOGO).index(2))
    assert len(d.previa.estacas) == 2
    assert d.previa.medidas() == pytest.approx((1.70, 0.70))
    d.previa.grab()                                                  # desenha sem erro


def test_associar_pilares(janela_planta):
    """Fundações › Associar pilares (Eng. Rodrigo, 13/11/2026): a barra de comando pede os pilares; com um só, avisa e
    espera; com dois, o Enter abre a janela (pilares listados, tipo com a sapata ainda bloqueada) e Aplicar insere o
    bloco associado sob os dois, com desfazer. Esc encerra."""
    janela, planta, ed, _tipo = janela_planta
    fund = next(p for p in ed.pavimentos if p.nome == "Fundação")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(fund.id))
    p1, p2 = (next(p for p in ed.pilares if p.nome == n) for n in ("P1", "P2"))
    assert janela.registro.implementado("fundacoes.associar_pilares")
    janela.registro.executar("fundacoes.associar_pilares")
    assert planta.confirma_selecao
    assert "pilares" in janela.dica_comando.text().lower()
    vistos = {}

    def aceitar(d):
        vistos["tipo"] = d.tipo.currentData()
        vistos["sapata"] = d.tipo.model().item(1).isEnabled()
        d.n.setCurrentIndex(list(ar.CATALOGO).index(6))
        return True
    janela._aceitar_dialogo_teste = aceitar
    janela._selecionar_do_3d(frozenset({p1.id}))
    planta.repetirPedido.emit()                                   # um pilar só: avisa e espera
    assert not fund.blocos and "2 pilares" in janela.statusBar().currentMessage()
    janela._selecionar_do_3d(frozenset({p1.id, p2.id}))
    planta.repetirPedido.emit()
    (b,) = fund.blocos
    assert set(b.pilares) == {p1.id, p2.id} and len(b.estacas) == 6
    assert vistos == {"tipo": "bloco", "sapata": False}
    assert not planta.confirma_selecao and not janela._associar_pilares
    assert janela.desfazer_modelo() and not fund.blocos
    janela.registro.executar("fundacoes.associar_pilares")
    planta.escNoSelecionar.emit()
    assert not janela._associar_pilares and not planta.confirma_selecao
