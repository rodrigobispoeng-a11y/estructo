"""Candidato 2 do ensaio (I.2, ADR-0005): QWebEngine com three.js r170 (MIT), ponte pelo QWebChannel.

A carga inicial vai por arquivo (servidor HTTP local, só 127.0.0.1); cada edição atravessa a ponte em
base64, como faria o modelador. Seleção por buffer de IDs na GPU (cor = índice do elemento), corte pelo plano
global do WebGLRenderer. Os tempos do Python incluem a ida e a volta pela ponte; os do JavaScript, só o desenho.

Uso: python -m tools.ensaio_renderer.ensaio_three --conjunto 10k --saida resultado.json
"""
from __future__ import annotations

import argparse
import base64
import functools
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading
from pathlib import Path

import numpy as np

from tools.ensaio_renderer import cargas
from tools.ensaio_renderer import medicao as md

WEB = Path(__file__).with_name("web")


class _Servidor(http.server.SimpleHTTPRequestHandler):
    # tipos fixos: no Windows o mimetypes lê o registro, e ".js" como text/plain derruba o módulo ES
    extensions_map = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".bin": "application/octet-stream",
                      "": "application/octet-stream"}

    def log_message(self, *a):
        pass


def _servir(pasta: Path) -> tuple[http.server.ThreadingHTTPServer, int]:
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Servidor, directory=str(pasta)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def _cam(olho, alvo, perto, longe) -> dict:
    return {"olho": [float(c) for c in olho], "alvo": [float(c) for c in alvo], "perto": perto, "longe": longe}


def rodar(conjunto: str, saida: str) -> dict:
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (flags + " --ignore-gpu-blocklist --force-device-scale-factor=1").strip()
    from PySide6.QtCore import QEventLoop, QObject, QTimer, QUrl, Signal, Slot
    from PySide6.QtWebChannel import QWebChannel
    from PySide6.QtWebEngineCore import QWebEngineSettings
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

    app = QApplication.instance() or QApplication(sys.argv)
    t_inicio = md.agora()
    malha = cargas.carregar(conjunto)
    resultado = {"candidato": "three.js (QWebEngine)", "versao": "r170", **malha.resumo(),
                 "ambiente": md.ambiente(), "janela": [md.LARGURA, md.ALTURA]}
    vram0 = md.vram_usada_mb()
    mem0 = md.memoria(com_filhos=True)

    pasta = Path(tempfile.mkdtemp(prefix="ensaio-three-"))
    for nome in ("ensaio.html", "three.module.min.js"):
        (pasta / nome).write_bytes((WEB / nome).read_bytes())
    from PySide6.QtCore import QFile, QIODevice
    arquivo = QFile(":/qtwebchannel/qwebchannel.js")       # o cliente do QWebChannel vem do próprio Qt
    if not arquivo.open(QIODevice.OpenModeFlag.ReadOnly):
        raise RuntimeError("qwebchannel.js não encontrado nos recursos do Qt")
    (pasta / "qwebchannel.js").write_bytes(bytes(arquivo.readAll()))
    arquivo.close()
    ponte = Ponte()

    def esperar(segundos=600.0) -> dict:
        laco = QEventLoop()
        ponte.chegou.connect(laco.quit)
        QTimer.singleShot(int(segundos * 1000), laco.quit)
        ponte.ultimo = None
        laco.exec()
        ponte.chegou.disconnect(laco.quit)
        if ponte.ultimo is None:
            raise TimeoutError("o JavaScript não respondeu")
        return ponte.ultimo

    def chamar(js: str) -> tuple[dict, float]:
        t = md.agora()
        vista.page().runJavaScript(js)
        r = esperar()
        return r, md.agora() - t

    srv, porta = _servir(pasta)
    vista = QWebEngineView()
    vista.resize(md.LARGURA, md.ALTURA)
    vista.setWindowTitle(f"Ensaio three.js — {conjunto}")
    canal = QWebChannel(vista.page())
    canal.registerObject("ponte", ponte)
    vista.page().setWebChannel(canal)
    vista.settings().setAttribute(QWebEngineSettings.WebAttribute.WebGLEnabled, True)
    vista.show()
    vista.load(QUrl(f"http://127.0.0.1:{porta}/ensaio.html"))
    ponte.ultimo = None
    esperar(120)                                   # página e canal prontos

    centro, diagonal = md.enquadramento(malha.posicoes)
    d = 1.5 * diagonal
    perto, longe = max(0.05, d - diagonal), d + 2 * diagonal

    t0 = md.agora()
    malha.posicoes.tofile(pasta / "pos.bin")
    malha.triangulos.tofile(pasta / "tri.bin")
    ids = malha.elemento.astype(np.uint32) + 1
    np.stack([(ids >> 16) & 255, (ids >> 8) & 255, ids & 255], axis=1).astype(np.uint8).tofile(pasta / "idcor.bin")
    cam0 = _cam(md.posicao_orbita(centro, diagonal, 0.0), centro, perto, longe)
    r, _ = chamar(f"carregar('/', {json.dumps(cam0)})")
    resultado["carga_malha_ms"] = round((md.agora() - t0) * 1000, 1)
    resultado["primeira_imagem_ms"] = round((md.agora() - t_inicio) * 1000, 1)   # Chromium, página, ponte e malha
    resultado["primeira_imagem_desde_processo_ms"] = md.desde_o_inicio_ms()
    app.processEvents()
    resultado["ate_interacao_ms"] = round((md.agora() - t_inicio) * 1000, 1)
    resultado["opengl"], resultado["webgl2"] = r.get("opengl", ""), r.get("webgl2")
    resultado["framebuffer"] = r.get("framebuffer")
    resultado["memoria_carregado"] = md.memoria(com_filhos=True)
    vram1 = md.vram_usada_mb()
    resultado["vram_mb"] = None if vram0 is None or vram1 is None else round(vram1 - vram0, 1)

    cams = [_cam(md.posicao_orbita(centro, diagonal, float(g)), centro, perto, longe) for g in range(md.QUADROS)]
    r, _ = chamar(f"orbita({json.dumps(cams)})")
    resultado["quadro"] = md.estatisticas([t / 1000 for t in r["tempos"]])

    def editar(elementos, repeticoes):
        a, b = int(malha.inicio[elementos[0]]), int(malha.inicio[elementos[-1] + 1])
        tempos, js = [], []
        for k in range(repeticoes):
            t = md.agora()
            cargas.deslocar(malha, elementos, 0.01 if k % 2 == 0 else -0.01)
            dados = base64.b64encode(malha.posicoes[a:b].tobytes()).decode("ascii")
            r, _ = chamar(f"editar({a}, '{dados}')")
            tempos.append(md.agora() - t)
            js.append(r["js_ms"] / 1000)
        return {**md.estatisticas(tempos), "so_desenho": md.estatisticas(js)}
    resultado["edicao_elemento"] = editar(np.array([malha.n_elementos // 3]), md.REPETICOES_EDICAO)
    resultado["edicao_pavimento"] = editar(md.elementos_pavimento(malha), md.REPETICOES_PAVIMENTO)

    olho, alvo, _ = md.camera_selecao(malha)
    cam_sel = _cam(olho, alvo, 0.05, 200.0)

    def selecionar():
        r, _ = chamar(f"prepararSelecao({json.dumps(cam_sel)}, {json.dumps(list(alvo))})")
        pixel, tempos, js, acertos = r["pixel"], [], [], 0
        for _ in range(md.REPETICOES_SELECAO):     # cada seleção vai e volta pela ponte, como no inspector
            r, dt = chamar("selecionarUm()")
            tempos.append(dt)
            js.append(r["js_ms"] / 1000)
            acertos += r["id"] == malha.alvo
        return {**md.estatisticas(tempos), "acertos": acertos, "pixel": pixel, "so_desenho": md.estatisticas(js)}
    resultado["selecao"] = selecionar()
    origem, normal = md.plano_corte(malha)
    cam30 = _cam(md.posicao_orbita(centro, diagonal, 30.0), centro, perto, longe)
    chamar(f"posicionar({json.dumps(cam30)})")
    r, dt = chamar(f"cortar({json.dumps(origem)}, {json.dumps(normal)})")
    resultado["corte_ms"] = round(dt * 1000, 2)
    resultado["corte_so_desenho_ms"] = round(r["js_ms"], 2)
    resultado["selecao_apos_corte"] = selecionar()

    chamar("descarregar()")
    resultado["memoria_descarregado"] = md.memoria(com_filhos=True)
    vram2 = md.vram_usada_mb()
    resultado["vram_descarregado_mb"] = None if vram0 is None or vram2 is None else round(vram2 - vram0, 1)
    resultado["memoria_inicial"] = mem0
    vista.close()
    srv.shutdown()
    shutil.rmtree(pasta, ignore_errors=True)
    md.gravar(saida, resultado)
    return resultado


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--conjunto", choices=cargas.CONJUNTOS, required=True)
    p.add_argument("--saida", required=True)
    a = p.parse_args()
    r = rodar(a.conjunto, a.saida)
    print({k: r[k] for k in ("conjunto", "primeira_imagem_ms", "quadro", "selecao", "corte_ms", "opengl") if k in r})
