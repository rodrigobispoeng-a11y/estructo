"""Item 11 do 3º ranking de desempenho (13/12/2026): o Calcular da calculadora de bloco desenha o 3D uma vez só.

Antes, o 3D era desenhado na montagem do visualizador e de novo ao repor as camadas, a combinação e a aba de antes
(`aplicar_contexto`: a camada e a combinação repostas, cada uma com o seu quadro; 4 quadros neste exemplo). Agora os dois pedidos viram um quadro só, desenhado no fim (`vista3d_bloco.desenho_adiado`).
Sem cálculo novo: o oráculo é o próprio Calcular de antes (sem juntar os quadros), e o quadro que fica tem de ser o
MESMO, pixel a pixel, com as mesmas escolhas repostas.
"""
from __future__ import annotations

import contextlib
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")


def _calculadora(qtbot):
    from estructo_ui.blocos.calculadora import CalculadoraBloco
    c = CalculadoraBloco()
    qtbot.addWidget(c)
    v = c.visualizador
    v.combinacao.setCurrentIndex(v.combinacao.findData("ELU3"))
    v.camadas["setas"].setChecked(False)                  # uma camada desligada: o contexto muda o 3D
    c.fck.setValue(30)
    return c


def _quadros(c, monkeypatch):
    """Quantos quadros o Calcular desenha (todas as vistas 3D de bloco)."""
    from estructo_ui.blocos import vista3d_bloco as v3
    contagem = []
    original = v3.Vista3DBloco.desenhar

    def contar(self):
        if v3._ADIADAS is None:
            contagem.append(self)
        original(self)
    monkeypatch.setattr(v3.Vista3DBloco, "desenhar", contar)
    c.calcular()
    return contagem


def test_um_quadro_por_calcular(qtbot, monkeypatch):
    c = _calculadora(qtbot)
    quadros = _quadros(c, monkeypatch)
    assert len(quadros) == 1 and quadros[0] is c.visualizador.vista3d


def test_antes_eram_quatro_quadros(qtbot, monkeypatch):
    from estructo_ui.blocos import calculadora as calc
    monkeypatch.setattr(calc, "desenho_adiado", contextlib.nullcontext)
    c = _calculadora(qtbot)
    assert len(_quadros(c, monkeypatch)) == 4   # montagem, camada reposta, combinação reposta e o fim


def test_mesmo_quadro_que_antes(qtbot, monkeypatch):
    c = _calculadora(qtbot)
    c.calcular()
    agora = c.visualizador.vista3d.imagem(400, 300)
    assert not c.visualizador.camadas["setas"].isChecked()
    from estructo_ui.blocos import calculadora as calc
    monkeypatch.setattr(calc, "desenho_adiado", contextlib.nullcontext)
    c2 = _calculadora(qtbot)
    c2.calcular()
    antes = c2.visualizador.vista3d.imagem(400, 300)
    assert agora == antes
