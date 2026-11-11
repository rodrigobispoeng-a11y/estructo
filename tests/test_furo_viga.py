"""J.3b Furo em viga (PLA-09, pedido de 09/11/2026 15h21): elemento hospedado na viga. Oráculos à mão nos comentários
(Tipo do exemplo: V1 de (0; 0) a (14; 0), 15 × 50 cm; V5 de (4,5; 0) a (4,5; 10,5))."""
from __future__ import annotations

import pytest

from estructo.modelo import FuroViga, Obra, Projeto, Viga, arquivo_provisorio, validar
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import ponto_na_viga, posicao_na_viga, validar_furo_viga
from tests.test_vista_planta import _pav
from tools.exemplo_3d import edificio_exemplo


def _modelo():
    ed = edificio_exemplo()
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    tipo = _pav(ed, "Tipo")
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    return projeto, ed, tipo, v1, cm.Historico(projeto)


def _erros(furo, viga):
    return {p.caminho.split(".")[-1] for p in validar_furo_viga(furo, viga, "f")}


def test_titulo_e_profundidade_pelas_tres_referencias():
    furo = FuroViga(largura=0.20, altura=0.20, distancia=0.25)
    assert furo.titulo() == "Furo 20×20 H25"
    assert FuroViga(formato="Circular", largura=0.15, distancia=0.125).titulo() == "Furo Ø15 H12,5"
    # viga de h = 50 cm, furo de 20 cm de altura:
    # Topo, H = 10: topo do furo a 10 cm do topo da viga
    assert FuroViga(referencia="Topo", distancia=0.10).profundidade_topo(0.50) == pytest.approx(0.10)
    # Base, H = 10: fundo do furo a 10 cm do fundo → topo do furo a 50 − 10 − 20 = 20 cm do topo
    assert FuroViga(referencia="Base", distancia=0.10).profundidade_topo(0.50) == pytest.approx(0.20)
    # Eixo, H = 5 (para cima): centro a 25 − 5 = 20 cm do topo → topo do furo a 20 − 10 = 10 cm
    assert FuroViga(referencia="Eixo", distancia=0.05).profundidade_topo(0.50) == pytest.approx(0.10)
    # circular: a altura é o diâmetro (largura), não o campo altura
    assert FuroViga(formato="Circular", largura=0.10, altura=0.40, referencia="Base",
                    distancia=0.0).profundidade_topo(0.50) == pytest.approx(0.40)


def test_posicao_ao_longo_da_viga_poligonal():
    viga = Viga(pontos=[(0.0, 0.0), (3.0, 0.0), (3.0, 4.0)])         # 3 m + 4 m = 7 m
    assert ponto_na_viga(viga, 1.0) == ((1.0, 0.0), (1.0, 0.0))
    assert ponto_na_viga(viga, 5.0) == ((3.0, 2.0), (0.0, 1.0))       # 3 m no 1º trecho + 2 m no 2º
    assert ponto_na_viga(viga, 7.5) is None and ponto_na_viga(viga, -1.0) is None
    assert posicao_na_viga(viga, (3.4, 2.0)) == pytest.approx(5.0)   # projeção no 2º trecho
    assert posicao_na_viga(viga, (-1.0, 0.3)) == pytest.approx(0.0)  # antes do início: a ponta


def test_validacao_do_furo():
    viga = Viga("V1", pontos=[(0.0, 0.0), (14.0, 0.0)], h=0.50)
    assert _erros(FuroViga(viga_id=viga.id, posicao=7.0), viga) == set()
    # comprimento: largura 20 cm com o centro a 5 cm da ponta sai 5 cm da viga
    assert "posicao" in _erros(FuroViga(posicao=0.05), viga)
    assert "posicao" not in _erros(FuroViga(posicao=0.10), viga)       # encosta na ponta: vale
    # altura: Topo H40 + 20 cm = 60 cm > 50 cm
    assert "distancia" in _erros(FuroViga(posicao=7.0, distancia=0.40), viga)
    assert "distancia" not in _erros(FuroViga(posicao=7.0, distancia=0.30), viga)   # 30 + 20 = 50: no fundo
    assert "distancia" in _erros(FuroViga(posicao=7.0, referencia="Eixo", distancia=0.20), viga)  # topo a −5 cm
    assert {"largura", "formato", "referencia"} <= _erros(FuroViga(largura=0.0, formato="Oval", referencia="Meio"),
                                                          viga)
    assert "viga_id" in _erros(FuroViga(), None)


def test_criar_validar_salvar_e_apagar_com_a_viga(tmp_path):
    projeto, ed, tipo, v1, hist = _modelo()
    furo = FuroViga("F1", viga_id=v1.id, posicao=7.0)
    hist.executar(cm.criar(ed, furo, tipo.id))
    assert tipo.furos_viga == [furo] and not [p for p in validar(projeto) if "furo" in p.caminho]
    # o furo fora da altura é recusado pelo histórico (erro novo)
    with pytest.raises(cm.ComandoRecusado):
        hist.executar(cm.alterar(ed, furo.id, distancia=0.45))
    # arquivo: vai e volta igual
    lido = arquivo_provisorio.abrir(arquivo_provisorio.salvar(projeto, tmp_path / "p"))
    assert _pav(lido.edificios[0], "Tipo").furos_viga == [furo]
    # apagar a viga: o furo depende dela; com propagar, sai junto e o Ctrl+Z volta os dois
    with pytest.raises(cm.ComandoRecusado):
        cm.apagar(ed, [v1.id])
    dif = cm.apagar(ed, [v1.id], propagar=True)
    assert {e.id for e in dif.apagados} == {v1.id, furo.id}
    hist.executar(dif)
    assert tipo.furos_viga == []
    hist.desfazer()
    assert tipo.furos_viga == [furo]


def test_furo_acompanha_a_viga_movida():
    projeto, ed, tipo, v1, hist = _modelo()
    furo = FuroViga("F1", viga_id=v1.id, posicao=7.0)
    hist.executar(cm.criar(ed, furo, tipo.id))
    hist.executar(cm.mover(ed, [v1.id], 0.0, 1.0))
    # a posição é ao longo do eixo: o centro continua a 7 m do início, agora em (7; 1)
    assert ponto_na_viga(v1, furo.posicao)[0] == pytest.approx((7.0, 1.0))


def test_titulo_e_chamada_fora_da_assinatura_das_formas():
    from estructo import processamento as prc
    projeto, ed, tipo, v1, hist = _modelo()
    furo = FuroViga("F1", viga_id=v1.id, posicao=7.0)
    hist.executar(cm.criar(ed, furo, tipo.id))
    antes = prc.assinatura_formas(ed, tipo)
    hist.executar(cm.alterar(ed, furo.id, deslocamento_titulo=(1.0, 1.0), chamada=False))
    assert prc.assinatura_formas(ed, tipo) == antes                     # só desenho
    hist.executar(cm.alterar(ed, furo.id, distancia=0.20))
    assert prc.assinatura_formas(ed, tipo) != antes                     # o furo é modelo


def test_contorno_do_furo_na_faixa_da_viga():
    from estructo import planta as pl
    projeto, ed, tipo, v1, hist = _modelo()
    # V1 do Tipo: 15 cm de largura, pelo eixo; furo de 20 cm com centro a 7 m → x de 6,9 a 7,1; y de −0,075 a 0,075
    contorno = pl.contorno_do_furo(v1, FuroViga(viga_id=v1.id, posicao=7.0))
    xs, ys = sorted(q[0] for q in contorno), sorted(q[1] for q in contorno)
    assert (xs[0], xs[-1], ys[0], ys[-1]) == pytest.approx((6.9, 7.1, -0.075, 0.075))
    assert pl.contorno_do_furo(v1, FuroViga(viga_id=v1.id, posicao=20.0)) is None


def test_furo_pela_aba_vigas_com_a_janela(qtbot):
    from PySide6.QtWidgets import QGraphicsSimpleTextItem

    from estructo_ui.janelas.furo_viga import JanelaFuroViga
    from estructo_ui.tema import CORES
    from tests.test_cortes_edicao import _janela, _pixel
    janela, planta, ed, tipo = _janela(qtbot)
    v5 = next(v for v in tipo.vigas if v.nome == "V5")          # (4,5; 0) → (4,5; 10,5)
    vistos = []

    def responder(furo, viga):
        vistos.append((furo.nome, viga.nome, furo.posicao))
        dialogo = JanelaFuroViga(furo, viga, janela)
        dialogo.largura.setValue(30.0)
        dialogo.altura.setValue(15.0)
        dialogo.referencia.setCurrentText("Base")
        dialogo.distancia.setValue(10.0)
        assert dialogo.previa.text() == "Na planta: Furo 30×15 H10"
        dialogo.distancia.setValue(45.0)                          # 45 + 15 = 60 > 50 cm: OK desligado
        assert not dialogo.barra.botao_aplicar.isEnabled()
        dialogo.distancia.setValue(10.0)
        assert dialogo.barra.botao_aplicar.isEnabled()
        return dialogo.furo()

    janela.perguntar_furo = responder
    janela.registro.executar("vigas.furos")
    planta.ponto_escolhido((8.0, 8.0))                              # longe das vigas: nada
    assert tipo.furos_viga == []
    planta.ponto_escolhido((4.53, 3.0))                             # sobre a V5, a 3 m do início
    assert vistos == [("F1", "V5", pytest.approx(3.0))]
    furo, = tipo.furos_viga
    assert (furo.viga_id, furo.largura, furo.altura, furo.referencia, furo.distancia) == (v5.id, 0.30, 0.15,
                                                                                       "Base", 0.10)
    # título embaixo do furo, três linhas, 2 mm no papel, sem chamada (pedido de 11/11/2026); justificado à esquerda no
    # vértice inferior direito do furo (pedido de 11/11/2026 01h25): a V5 vertical em x = 4,5, a borda direita do
    # quadro é a face direita da viga
    linhas = [i for i in planta.itens_desenho[furo.id] if isinstance(i, QGraphicsSimpleTextItem)]
    assert [t.text() for t in linhas] == ["Furo", "30×15", "H10"]
    assert all(t.brush().color().name().upper() == CORES.vermelho.upper() for t in linhas)
    caixas = [t.sceneBoundingRect() for t in linhas]
    from estructo import planta as pl
    direita = max(q[0] for q in pl.contorno_do_furo(v5, furo))
    assert direita > 4.5
    assert all(c.left() == pytest.approx(direita, abs=1e-6) for c in caixas)               # à esquerda, no vértice
    assert caixas[0].top() > caixas[1].top() > caixas[2].top()      # y do modelo para cima: a 1ª linha mais alta
    assert caixas[0].bottom() < 3.0 - 0.15 / 2                      # inteiramente abaixo do furo (y 2,85 a 3,15)
    from estructo import planta as pl
    k = linhas[0].transform().m11()
    from PySide6.QtGui import QFontMetricsF
    altura = QFontMetricsF(linhas[0].font()).capHeight() * k
    assert altura == pytest.approx(pl.altura_no_modelo(2.0, planta.escala_vista), rel=1e-9)
    raiz = planta.itens_desenho[furo.id][0]
    assert raiz.path().elementCount() == 5 + 4                    # quadro e X, sem a linha de chamada
    # o clique no quadro escolhe o furo e o painel mostra a viga e o título
    planta.ativar_selecionar()
    assert planta.elemento_em(_pixel(planta, 4.5, 3.0)) == furo.id
    janela._selecionar_do_3d(frozenset({furo.id}))
    assert janela.inspector.objetos[0].get("viga") == "V5"
    assert janela.inspector.objetos[0].get("titulo") == "Furo 30×15 H10"
    # apagar a viga leva o furo junto (Ctrl+Z volta os dois)
    janela._selecionar_do_3d(frozenset({v5.id}))
    janela.apagar_selecao()
    assert tipo.furos_viga == [] and v5 not in tipo.vigas
    janela.pilha_desfazer.undo()
    assert tipo.furos_viga == [furo] and furo.id in planta.itens_desenho
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
