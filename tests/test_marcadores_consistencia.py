"""J.6 consistência do lançamento como marcadores clicáveis (5.1, MOD-04): pilar sem apoio (C-05), nós quase
coincidentes (C-06), laje aberta (C-07) e o lugar de cada marcador. Oráculos à mão em geometria simples (modelo de
tests/test_elementos_fisicos: P1 (0;0) e P2 (6;0), 20 × 40 cm, de Fundação a Tipo; V1 (0;0)-(6;0); V2 (3;0)-(3;4))."""
from __future__ import annotations

import pytest

from estructo.modelo import consistencia_planta as cp
from estructo.modelo import elementos as el
from tests.test_elementos_fisicos import _erros, _modelo, _pav, _pilar


def _codigos(e):
    return {(m.codigo, m.ids) for m in cp.ocorrencias(e)}


def test_modelo_consistente_sem_marcadores():
    assert cp.ocorrencias(_modelo()) == []


def test_pilar_sem_apoio_pelo_nasce_em():
    e = _modelo()
    tipo, terreo = _pav(e, "Tipo"), _pav(e, "Térreo")
    # P5 nasce no Tipo em (3; 2), no eixo da V2 (x = 3): "Vinculado no solo" acima da fundação não tem apoio
    p5 = _pilar(e, "P5", "Tipo", "Cobertura", 3.0, 2.0)
    p5.lances = []
    el.sincronizar_lances(e, p5)
    assert cp.pilares_sem_apoio(e, tipo) == [p5.id]
    # nasce na V2: centro (3; 2) a 0 do eixo ≤ b/2 → apoiado (transição)
    p5.nasce_em = "Viga"
    assert cp.pilares_sem_apoio(e, tipo) == []
    p5.x = 3.07                         # centro a 7 cm do eixo; b/2 = 7 cm (viga de 14 cm) → ainda na faixa
    assert cp.pilares_sem_apoio(e, tipo) == []
    p5.x = 3.20                         # centro a 20 cm do eixo, fora da faixa → sem apoio
    assert cp.pilares_sem_apoio(e, tipo) == [p5.id]
    # nasce na laje L1 (contorno em L de (0;0) a (6;6)): centro (1,5; 2,5) dentro; (5; 5) no recorte do L, fora
    p5.nasce_em, p5.x, p5.y = "Laje", 1.5, 2.5
    assert cp.apoio_do_pilar(e, p5)
    p5.x, p5.y = 5.0, 5.0
    assert not cp.apoio_do_pilar(e, p5)
    # sobre outro pilar: P6 nasce no Tipo sobre o P1, que tem seção no Térreo (a planta logo abaixo)
    p6 = _pilar(e, "P6", "Tipo", "Cobertura", 0.05, 0.10)
    p6.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
    assert p6.id not in cp.pilares_sem_apoio(e, tipo)
    p6.x = 2.0                          # longe do P1: nada embaixo
    assert p6.id in cp.pilares_sem_apoio(e, tipo)
    # na fundação, qualquer apoio de fundação vale
    assert cp.pilares_sem_apoio(e, _pav(e, "Fundação")) == []
    # é erro grave (impede o processamento) com a chave estável
    assert any(x.chave == f"C-05:{tipo.id}:{p6.id}" for x in _erros(e))
    # P7 nasce no Térreo sobre o P1, que tem seção na Fundação (a planta logo abaixo) mas fica longe: sem apoio
    p7 = _pilar(e, "P7", "Térreo", "Tipo", 4.0, 3.0)
    p7.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
    assert cp.pilares_sem_apoio(e, terreo) == [p7.id]


def test_nos_quase_coincidentes():
    e = _modelo()
    tipo = _pav(e, "Tipo")
    # V3 começa a 1,5 cm da ponta da V1 (6; 0): quase coincide → aviso no meio do par (6,0075; 0)
    v3 = el.Viga("V3", pontos=[(6.015, 0.0), (6.015, 3.0)])
    tipo.vigas.append(v3)
    (a, b, ponto), = cp.nos_quase_coincidentes(tipo)
    assert {a, b} == {tipo.vigas[0].id, v3.id} and ponto == pytest.approx((6.0075, 0.0))
    v3.pontos = [(6.0, 0.0), (6.0, 3.0)]               # coincidente: nó comum, sem aviso
    assert cp.nos_quase_coincidentes(tipo) == []
    v3.pontos = [(6.03, 0.0), (6.03, 3.0)]             # 3 cm: distância de projeto, sem aviso
    assert cp.nos_quase_coincidentes(tipo) == []
    v3.pontos = [(6.0005, 0.0), (6.0005, 3.0)]         # 0,5 mm: dentro da tolerância de contato, é o mesmo nó
    assert cp.nos_quase_coincidentes(tipo) == []
    v3.pontos = [(6.015, 0.0), (6.015, 3.0)]
    assert not [x for x in _erros(e) if "C-06" in x.mensagem]       # aviso, não erro


def test_lugar_dos_marcadores():
    e = _modelo()
    tipo = _pav(e, "Tipo")
    # C-04: V5 solta de (10; 10) a (12; 10) → marcador no meio, (11; 10)
    v5 = el.Viga("V5", pontos=[(10.0, 10.0), (12.0, 10.0)])
    # C-02: V4 de (5; 0) a (8; 0) com a V1 (0;0)-(6;0): trecho comum de 5 a 6 → meio (5,5; 0)
    v4 = el.Viga("V4", pontos=[(5.0, 0.0), (8.0, 0.0)])
    tipo.vigas += [v5, v4]
    # C-07: laje aberta, marcador no título
    tipo.lajes.append(el.Laje("L9", contorno=[], ponto_titulo=(20.0, 20.0)))
    marc = {m.codigo: m for m in cp.ocorrencias(e)}
    assert marc["C-04"].ponto == pytest.approx((11.0, 10.0)) and marc["C-04"].ids == (v5.id,)
    assert marc["C-02"].ponto == pytest.approx((5.5, 0.0)) and set(marc["C-02"].ids) == {tipo.vigas[0].id, v4.id}
    assert marc["C-07"].ponto == (20.0, 20.0) and marc["C-07"].severidade == cp.AVISO_C
    assert all(m.pavimento_id == tipo.id for m in marc.values())
    # C-01: P3 sobreposto ao P1 → meio dos centros
    p3 = _pilar(e, "P3", "Fundação", "Tipo", 0.10, 0.0)
    c01 = [m for m in cp.ocorrencias(e) if m.codigo == "C-01" and m.pavimento_id == tipo.id]
    assert c01 and c01[0].ponto == pytest.approx((0.05, 0.0)) and p3.id in c01[0].ids


def test_marcadores_na_planta_no_3d_e_nas_ocorrencias(qtbot):
    from PySide6.QtCore import Qt

    from estructo.modelo import comandos as cm
    from tests.test_cortes_edicao import _janela, _pixel
    janela, planta, ed, tipo = _janela(qtbot)
    janela.definir_arranjo("Planta e 3D")
    editor = janela.abas_centrais.currentWidget()
    planta = editor.plantas["Planta"]
    qtbot.wait(10)                                             # os marcadores entram depois de as vistas nascerem
    assert planta.itens_marcadores == []                       # exemplo consistente: nenhum marcador
    # V99 solta de (1; 2) a (3; 2): C-04, marcador vermelho no meio da viga, (2; 2)
    viga = el.Viga("V99", pontos=[(1.0, 2.0), (3.0, 2.0)], b=0.15, h=0.5)
    assert janela._executar_dominio(cm.criar(ed, viga, tipo.id))
    bola, = planta.itens_marcadores
    assert (bola.pos().x(), bola.pos().y()) == pytest.approx((2.0, 2.0)) and "C-04" in bola.toolTip()
    m = planta.marcador_em(_pixel(planta, 2.0, 2.0))
    assert m is not None and m.codigo == "C-04" and m.ids == (viga.id,)
    assert planta.elemento_em(_pixel(planta, 2.0, 2.0)) == viga.id          # o clique no marcador escolhe a viga
    # no 3D: o mesmo marcador, 10 cm acima da cota do Tipo, e o clique nele escolhe a viga
    vista = editor.vistas3d.get("3D")
    if vista is not None:
        (m3, ponto), = vista.marcadores
        assert m3.ids == (viga.id,) and ponto == pytest.approx((2.0, 2.0, tipo.cota + 0.10))
        assert len(vista._atores_marcadores) == 1
        x, y = vista.pixel_do_ponto(ponto)
        assert vista.marcador_no_pixel(round(x) + 5, round(y)) is m3
        assert vista.marcador_no_pixel(round(x) + 40, round(y)) is None        # fora do raio de 12 px
        assert vista.clicar(round(x), round(y)) == viga.id
    # Ocorrências: dois cliques vão ao pavimento e selecionam a viga
    itens = [janela.lista_ocorrencias.item(k) for k in range(janela.lista_ocorrencias.count())]
    item = next(i for i in itens if i.data(Qt.ItemDataRole.UserRole)
                and viga.id in i.data(Qt.ItemDataRole.UserRole)[1])
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(_pav(ed, "Fundação").id))
    assert planta.itens_marcadores == []                       # só os do pavimento ativo
    assert janela.ir_para_ocorrencia(item)
    assert janela.pavimento_atual == tipo.id and len(planta.itens_marcadores) == 1
    assert janela._selecao_3d == frozenset({viga.id})
    # desligar pelo botão da aba Modelo e religar
    janela.registro.executar("modelagem.marcadores")
    assert planta.itens_marcadores == [] and (vista is None or vista.marcadores == [])
    janela.registro.executar("modelagem.marcadores")
    assert len(planta.itens_marcadores) == 1
    # Ctrl+Z: a viga sai e o marcador também
    janela.pilha_desfazer.undo()
    assert planta.itens_marcadores == [] and (vista is None or vista.marcadores == [])
    if vista is not None:
        vista.fechar()


def test_linha_do_erro_presa_ao_cursor(qtbot):
    """22/11/2026 (Eng. Rodrigo): «a linha fica com origem na posição do erro e a extremidade presa junto ao cursor».
    Dois cliques na ocorrência: a planta liga a linha do ponto do erro ao cursor; ela acompanha o mouse, sobrevive ao
    redesenho e some no clique ou no Esc."""
    from PySide6.QtCore import QPointF, Qt

    from estructo.modelo import comandos as cm
    from tests.test_cortes_edicao import _janela, _pixel
    janela, planta, ed, tipo = _janela(qtbot)
    qtbot.wait(10)
    viga = el.Viga("V99", pontos=[(1.0, 2.0), (3.0, 2.0)], b=0.15, h=0.5)
    assert janela._executar_dominio(cm.criar(ed, viga, tipo.id))
    janela.consistencia_da_planta()
    itens = [janela.lista_ocorrencias.item(k) for k in range(janela.lista_ocorrencias.count())]
    item = next(i for i in itens if i.data(Qt.ItemDataRole.UserRole)
                and viga.id in i.data(Qt.ItemDataRole.UserRole)[1])
    assert janela.ir_para_ocorrencia(item)
    assert planta.ponto_erro == pytest.approx((2.0, 2.0))          # o marcador C-04, no meio da viga
    linha = planta.linha_erro
    assert linha is not None and linha.scene() is planta.cena
    destino = _pixel(planta, 5.0, 4.0)
    planta.mover_cursor(destino)
    fim = planta.canvas.mapToScene(round(destino.x()), round(destino.y()))
    assert (linha.line().x1(), linha.line().y1()) == pytest.approx((2.0, 2.0))   # origem no erro
    assert (linha.line().x2(), linha.line().y2()) == pytest.approx((fim.x(), fim.y()))   # ponta no cursor
    planta.redesenhar()                                         # o redesenho não apaga a linha
    assert planta.linha_erro is not None and planta.linha_erro.scene() is planta.cena
    planta.cancelar()                                           # Esc solta
    assert planta.linha_erro is None and planta.ponto_erro is None
    assert planta.apontar_erro((2.0, 2.0))
    planta.clique(QPointF(_pixel(planta, 9.0, 9.0)))            # o clique também solta
    assert planta.linha_erro is None
