"""Capturas visuais do candidato three.js r170 no QWebEngine (I.2, ADR-0005). Ver `capturas_cena.py`.

Uso: python -m tools.ensaio_renderer.captura_three --saida pasta
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

from tools.ensaio_renderer import capturas_cena as cc
from tools.ensaio_renderer import medicao as md   # noqa: F401  (ambiente sem escala de tela)
from tools.ensaio_renderer.ensaio_three import WEB, _servir


def _parametros() -> dict:
    return {"fundo": cc.COR_FUNDO, "concreto": cc.COR_CONCRETO, "laje": cc.COR_LAJE, "selecao": cc.COR_SELECAO,
            "aresta": cc.COR_ARESTA, "aresta_selecao": [c * 0.45 for c in cc.COR_SELECAO],
            "largura": cc.LARGURA_ARESTA, "largura_selecao": cc.LARGURA_ARESTA_SELECAO,
            "opacidade_laje": cc.OPACIDADE_LAJE_TRANSPARENTE}


def rodar(saida: str) -> dict:
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (flags + " --ignore-gpu-blocklist --force-device-scale-factor=1").strip()
    from PySide6.QtCore import QEventLoop, QFile, QIODevice, QObject, QTimer, QUrl, Signal, Slot
    from PySide6.QtWebChannel import QWebChannel
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication

    class Ponte(QObject):
        chegou = Signal()

        def __init__(self):
            super().__init__()
            self.ultimo = None

        @Slot()
        def pronto(self):
            self.ultimo = {}
            self.chegou.emit()

        @Slot(str)
        def resultado(self, texto):
            self.ultimo = json.loads(texto)
            self.chegou.emit()

    class Pagina(QWebEnginePage):
        def javaScriptConsoleMessage(self, nivel, msg, linha, origem):
            print(f"[js] {msg} ({linha})", file=sys.stderr)

    _app = QApplication.instance() or QApplication(sys.argv)  # a referência mantém o app vivo
    destino = Path(saida)
    destino.mkdir(parents=True, exist_ok=True)
    pasta = Path(tempfile.mkdtemp(prefix="capturas-three-"))
    shutil.copy(WEB / "captura.html", pasta / "captura.html")
    shutil.copy(WEB / "three.module.min.js", pasta / "three.module.min.js")
    shutil.copytree(WEB / "addons", pasta / "addons")
    arquivo = QFile(":/qtwebchannel/qwebchannel.js")
    if not arquivo.open(QIODevice.OpenModeFlag.ReadOnly):
        raise RuntimeError("qwebchannel.js não encontrado nos recursos do Qt")
    (pasta / "qwebchannel.js").write_bytes(bytes(arquivo.readAll()))
    arquivo.close()
    ponte = Ponte()

    def esperar(segundos=300.0) -> dict:
        laco = QEventLoop()
        ponte.chegou.connect(laco.quit)
        QTimer.singleShot(int(segundos * 1000), laco.quit)
        ponte.ultimo = None
        laco.exec()
        ponte.chegou.disconnect(laco.quit)
        if ponte.ultimo is None:
            raise TimeoutError("o JavaScript não respondeu")
        return ponte.ultimo

    def chamar(js: str) -> dict:
        vista.page().runJavaScript(js)
        return esperar()

    srv, porta = _servir(pasta)
    vista = QWebEngineView()
    vista.setPage(Pagina(vista))
    vista.resize(cc.LARGURA, cc.ALTURA)
    vista.setWindowTitle("Capturas three.js")
    canal = QWebChannel(vista.page())
    canal.registerObject("ponte", ponte)
    vista.page().setWebChannel(canal)
    vista.settings().setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
    vista.show()
    vista.load(QUrl(f"http://127.0.0.1:{porta}/captura.html"))
    ponte.ultimo = None
    esperar(120)

    resultado = {"candidato": "three.js r170 (QWebEngine)", "vistas": {}}
    carregado_utm = None
    for v in cc.VISTAS:
        if carregado_utm is not v.utm:
            gs = cc.grupos(utm=v.utm)
            for nome, g in gs.items():
                # o three.js guarda posições em float32 (Float32Array): é o caminho padrão, sem origem local
                g.posicoes.astype(np.float32).tofile(pasta / f"{nome}-pos.bin")
                g.triangulos.astype(np.uint32).tofile(pasta / f"{nome}-tri.bin")
            r = chamar(f"carregar('/', {json.dumps(list(gs))}, {json.dumps(_parametros())})")
            resultado.update({"opengl": r.get("opengl"), "framebuffer": r.get("framebuffer"),
                              "amostras_msaa": r.get("amostras")})
            carregado_utm = v.utm
        parametros = {"olho": v.olho, "alvo": v.alvo, "cima": v.cima, "perto": v.perto, "longe": v.longe,
                      "campo_visao": cc.CAMPO_VISAO, "corte": v.corte, "lajes_transparentes": v.lajes_transparentes,
                      "selecao": v.selecao}
        r = chamar(f"desenhar({json.dumps(parametros)})")
        png = base64.b64decode(r["png"].split(",", 1)[1])
        (destino / f"three-{v.nome}.png").write_bytes(png)
        resultado["vistas"][v.nome] = f"three-{v.nome}.png"
    vista.close()
    srv.shutdown()
    shutil.rmtree(pasta, ignore_errors=True)
    (destino / "three.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    return resultado


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--saida", required=True)
    print(rodar(p.parse_args().saida))
