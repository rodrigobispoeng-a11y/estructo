"""13/12/2026 (Eng. Rodrigo: «o botão de pavimento não troca, o pavimento fica fixo; às vezes troca»; também a
pré-seleção e o Mover sem o elemento preso ao cursor).

Causa: com a planta pela placa de vídeo (ligada por padrão desde o IU.F78) e a cena guardada por pavimento (M2b), a troca
de pavimento põe OUTRA cena no canvas. A placa monta a `CenaNaPlaca` nova, mas o `DesenhadorPlaca` só reenviava os
buffers quando o número da versão mudava, e o número começa igual em toda cena nova: com as duas cenas na mesma versão
(o caso comum, logo depois de cada montagem) a placa continuava pintando os traços do pavimento de antes.

Oráculo, pixel a pixel, com a placa LIGADA e as cenas guardadas: depois de cada troca pelos botões, o quadro na tela é o
da primeira vez que aquele pavimento foi mostrado (a menos da fase do tracejado: abaixo de 0,5 % dos pixels), e dois pavimentos diferentes dão quadros diferentes.

Roda num processo filho com janela de verdade (xvfb + Qt «xcb»), como `test_placa_camada_m1c`.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

TOLERANCIA_COR = 8


def _janela_com_opengl() -> bool:
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication.platformName() not in ("offscreen", "minimal")


def test_em_janela_real():
    """Roda os testes deste arquivo num processo filho com janela de verdade (xvfb + Qt «xcb»)."""
    from PySide6.QtGui import QGuiApplication
    if QGuiApplication.instance() is not None and _janela_com_opengl():
        pytest.skip("já numa janela com OpenGL: os testes rodam aqui mesmo")
    if not sys.platform.startswith("linux") or shutil.which("xvfb-run") is None:
        pytest.skip("sem X virtual (xvfb-run) nesta máquina")
    raiz = Path(__file__).resolve().parents[1]
    ambiente = dict(os.environ, QT_QPA_PLATFORM="xcb", PYTHONPATH=str(raiz))
    ambiente.pop("CI_PARTE", None)            # a parte da suíte deste job tiraria os testes do filho (conftest)
    saida = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1600x1000x24", sys.executable, "-m", "pytest", "-q",
                            "-rA", "-p", "no:cacheprovider", "-p", "no:randomly", str(Path(__file__)), "-k",
                            "not test_em_janela_real"], cwd=raiz, env=ambiente, capture_output=True, text=True,
                           timeout=600)
    fim = saida.stdout[-3000:] + saida.stderr[-3000:]
    assert saida.returncode == 0, fim
    assert saida.stdout.count("PASSED tests") == 2 and "SKIPPED" not in saida.stdout, fim


def _esperar(qtbot, ms: int = 40) -> None:
    from PySide6.QtWidgets import QApplication
    QApplication.processEvents()
    qtbot.wait(ms)
    QApplication.processEvents()


def _tela(janela, vista) -> np.ndarray:
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QImage
    vp = vista.canvas.viewport()
    canto = vp.mapTo(janela, QPoint(0, 0))
    tela = janela.screen().grabWindow(janela.winId(), canto.x(), canto.y(), vp.width(), vp.height())
    imagem = tela.toImage().convertToFormat(QImage.Format.Format_RGB32)
    largura = imagem.width()
    dados = np.frombuffer(imagem.constBits(), np.uint8).reshape(imagem.height(), imagem.bytesPerLine())
    return dados[:, :largura * 4].reshape(imagem.height(), largura, 4)[:, :, :3].astype(int).copy()


def _quadro_pronto(qtbot, janela, vista) -> np.ndarray:
    pintor = vista.canvas._pintor_placa
    for _ in range(400):                          # a placa monta a cena nova em fatias no tempo ocioso
        _esperar(qtbot, 5)
        cp = pintor.cena_placa
        if cp is not None and cp.pronta and cp.cena is vista.canvas.scene():
            break
    vista.canvas.viewport().repaint()
    _esperar(qtbot)
    assert pintor.falhou is None, pintor.falhou
    assert pintor.cena_placa.pronta and pintor.cena_placa.cena is vista.canvas.scene()
    return _tela(janela, vista)


def _diferentes(a: np.ndarray, b: np.ndarray) -> int:
    return int((np.abs(a - b).max(axis=2) > TOLERANCIA_COR).sum())


def test_botoes_de_pavimento_trocam_o_desenho_da_placa(qtbot, monkeypatch):
    from PySide6.QtWidgets import QToolButton
    if not _janela_com_opengl():
        pytest.skip("roda no processo filho com janela de verdade (test_em_janela_real)")
    from estructo_ui.desenho2d import placa
    if not placa.disponivel():
        pytest.skip("sem OpenGL 3.3 nesta máquina")
    monkeypatch.setenv("ESTRUCTO_PLANTA_PLACA", "1")
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from tools.exemplo_3d import edificio_exemplo
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.resize(1500, 900)
    j.show()
    qtbot.waitExposed(j)
    j.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[edificio_exemplo()]))
    j.definir_arranjo("Só planta")
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    planta = j.abas_centrais.currentWidget().plantas["Planta"]
    assert planta.guardar_cenas and planta.canvas._pintor_placa is not None
    abaixo = j.linha_contexto.findChild(QToolButton, "botao_pavimento_abaixo")
    acima = j.linha_contexto.findChild(QToolButton, "botao_pavimento_acima")
    primeiro: dict[str, np.ndarray] = {planta.pavimento_ativo: _quadro_pronto(qtbot, j, planta)}
    trocas = []
    for botao in (abaixo, abaixo, acima, acima, abaixo, abaixo, acima, acima):
        antes = planta.pavimento_ativo
        botao.click()
        assert planta.pavimento_ativo != antes
        quadro = _quadro_pronto(qtbot, j, planta)
        trocas.append((planta.ultima_troca, planta.pavimento_ativo))
        referencia = primeiro.setdefault(planta.pavimento_ativo, quadro)
        # o tracejado dos eixos das vigas muda de fase de um quadro para outro também sem a placa (lição da M1a): o
        # mesmo pavimento fica abaixo de 0,5 % dos pixels; o desenho de outro pavimento passa de 2 %
        assert _diferentes(quadro, referencia) < 0.005 * quadro.shape[0] * quadro.shape[1], trocas
    assert any(t == "rapida" for t, _ in trocas)      # as cenas guardadas entraram em jogo
    quadros = list(primeiro.values())
    assert len(quadros) == 3
    for i in range(len(quadros)):
        for k in range(i + 1, len(quadros)):
            assert _diferentes(quadros[i], quadros[k]) > 0.02 * quadros[i].shape[0] * quadros[i].shape[1], trocas


def test_item_escondido_que_aparece_vai_para_a_placa(qtbot, monkeypatch):
    """13/12/2026 (Eng. Rodrigo: «a pré-seleção também não está funcionando»): o brilho da pré-seleção é um item que
    fica na cena escondido. A `CenaNaPlaca` não guarda caixa de item escondido; quando ele aparece numa região que os
    itens guardados de lá já «explicam» (o brilho do pilar cai dentro da caixa do pilar), ninguém o lia de novo e a
    placa seguia sem ele. Oráculo: com o cursor sobre um pilar, o quadro muda dentro da caixa do pilar e o registro
    do brilho deixa de ser «nada»; com o cursor longe, volta ao quadro de antes."""
    from PySide6.QtCore import QPointF
    if not _janela_com_opengl():
        pytest.skip("roda no processo filho com janela de verdade (test_em_janela_real)")
    from estructo_ui.desenho2d import placa
    from estructo_ui.desenho2d import placa_tracos as pt
    if not placa.disponivel():
        pytest.skip("sem OpenGL 3.3 nesta máquina")
    monkeypatch.setenv("ESTRUCTO_PLANTA_PLACA", "1")
    from estructo_ui.planta import VistaPlanta
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    pav = max(ed.pavimentos, key=lambda p: p.cota)
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(1100, 760)
    vista.show()
    qtbot.waitExposed(vista)
    vista.carregar(ed, pav.id)
    vista.enquadrar()
    longe = QPointF(3, 3)
    vista.mover_cursor(longe)
    antes = _quadro_pronto(qtbot, vista.window(), vista)
    pilar = next(f for f in vista.figuras if f.tipo == "Pilar" and f.camada == "ativo")
    contorno = pilar.contornos[0]
    centro = QPointF(sum(p[0] for p in contorno) / len(contorno), sum(p[1] for p in contorno) / len(contorno))
    vista.mover_cursor(QPointF(vista.canvas.mapFromScene(centro)))
    assert vista.brilho_id == pilar.elemento_id and vista.brilho.isVisible()
    sobre = _quadro_pronto(qtbot, vista.window(), vista)
    cp = vista.canvas._pintor_placa.cena_placa
    assert cp.itens[id(vista.brilho)][1] != pt.NADA
    assert _diferentes(sobre, antes) > 20
    vista.mover_cursor(longe)
    assert not vista.brilho.isVisible()
    depois = _quadro_pronto(qtbot, vista.window(), vista)
    assert _diferentes(depois, antes) < 0.005 * antes.shape[0] * antes.shape[1]
