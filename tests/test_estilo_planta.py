"""Estilos da planta, eixos de locação (pedido do Eng. Rodrigo, 10/11/2026 05h11): altura da letra da bolha, raio da
bolha, tipo, espessura e cor da linha. Oráculo à mão: mm de papel × denominador / 1000 = metros no modelo."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsEllipseItem, QGraphicsSimpleTextItem

from estructo.estilo_planta import EstiloPlanta, construir_estilo_planta
from estructo.modelo import arquivo_provisorio, validar
from tests.test_cortes_edicao import _janela


def test_validacao_e_arquivo(tmp_path):
    assert EstiloPlanta().validar() == []
    assert len(EstiloPlanta(eixo_texto_mm=0.5, eixo_tipo_linha="Ondulada", eixo_cor="vermelho").validar()) == 3
    assert construir_estilo_planta({"eixo_cor": "#FF0000"}).eixo_cor == "#FF0000"     # campos que faltam: padrão
    with pytest.raises(TypeError):
        construir_estilo_planta({"cor_do_eixo": "#FF0000"})


def test_estilo_vai_para_o_arquivo(qtbot, tmp_path):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.projeto.estilo_planta = EstiloPlanta(eixo_texto_mm=5.0, eixo_tipo_linha="Tracejada", eixo_cor="#00FFFF")
    assert not [p for p in validar(janela.projeto) if p.caminho == "estilo_planta"]
    caminho = arquivo_provisorio.salvar(janela.projeto, tmp_path / "x")
    assert arquivo_provisorio.abrir(caminho).estilo_planta == janela.projeto.estilo_planta
    janela.projeto.estilo_planta.eixo_cor = "azul"
    assert [p for p in validar(janela.projeto) if p.caminho == "estilo_planta"]
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_janela_muda_letra_bolha_linha_e_cor_dos_eixos(qtbot):
    from estructo_ui.janelas.estilos_planta import JanelaEstilosPlanta
    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import Eixo
    janela, planta, ed, tipo = _janela(qtbot)
    eixo = Eixo("A", pontos=[(-1.0, 0.0), (15.0, 0.0)])
    assert janela._executar_dominio(cm.criar(ed, eixo))
    planta.definir_escala(50)

    def partes():
        itens = planta.itens_desenho[eixo.id]
        bolha = next(i for i in itens if isinstance(i, QGraphicsEllipseItem))
        texto = next(i for i in itens if isinstance(i, QGraphicsSimpleTextItem))
        return itens[0], bolha, texto

    raiz, bolha, texto = partes()
    assert bolha.rect().width() == pytest.approx(2 * 8.0 * 50 / 1000)      # raio de 8 mm a 1:50: círculo de 0,80 m
    altura_antes = texto.sceneBoundingRect().height()
    dialogo = JanelaEstilosPlanta(janela.projeto.estilo_planta, janela)
    assert not dialogo.barra.botao_aplicar.isEnabled()                    # nada alterado
    dialogo.campos["eixo_texto_mm"].setValue(6.0)
    dialogo.campos["eixo_raio_bolha_mm"].setValue(6.0)
    dialogo.campos["eixo_espessura_mm"].setValue(0.5)
    dialogo.campos["eixo_tipo_linha"].setCurrentText("Tracejada")
    dialogo.definir_cor("#FF0000")
    assert dialogo.barra.botao_aplicar.isEnabled()
    janela.aplicar_estilo_planta(dialogo.estilo())
    raiz, bolha, texto = partes()
    assert janela.projeto.estilo_planta.eixo_cor == "#FF0000"
    assert bolha.rect().width() == pytest.approx(2 * 6.0 * 50 / 1000)      # 6 mm a 1:50 = 0,30 m
    # mesma fonte: a altura do texto cresce na razão 6 / 4 (padrão de 4 mm, cartão de 08/12/2026)
    assert texto.sceneBoundingRect().height() / altura_antes == pytest.approx(6.0 / 4.0, rel=1e-6)
    assert raiz.pen().style() == Qt.PenStyle.CustomDashLine and not raiz.pen().isCosmetic()
    # tracejada 4 mm + 2 mm no papel; o Qt guarda em larguras da caneta (0,5 mm): 8 e 4
    assert raiz.pen().dashPattern() == pytest.approx([8.0, 4.0])
    assert raiz.pen().widthF() == pytest.approx(0.5 * 50 / 1000)           # 0,5 mm a 1:50 = 0,025 m
    assert raiz.pen().color() == QColor("#FF0000") and texto.brush().color() == QColor("#FF0000")
    # desfazer pela pilha das configurações volta ao padrão
    janela.pilha_configuracoes.undo()
    raiz, bolha, texto = partes()
    assert janela.projeto.estilo_planta == EstiloPlanta()
    assert raiz.pen().dashPattern() == pytest.approx([6 / 0.18, 1.5 / 0.18, 0.5 / 0.18, 1.5 / 0.18])
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
