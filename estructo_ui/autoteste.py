"""Conferência da cópia instalada (G15.3, 02/01/2027): `Estructo.exe --estructo-autoteste saida.json [projeto.estr]`.

Roda dentro do executável gerado pelo instalador, numa máquina sem Python, para achar cedo o que o empacotamento deixou
de fora: bibliotecas, arquivos de dados, processos de trabalho do cálculo, emissão e abertura da janela principal.
Cada etapa grava o seu resultado no JSON assim que termina, então uma queda do processo mostra onde parou. Não confere
engenharia (isso é da suíte de testes) e não grava nada nos projetos.
"""
from __future__ import annotations

import importlib
import json
import sys
import time
import traceback
from pathlib import Path

ARGUMENTO = "--estructo-autoteste"
# importadas só dentro de funções: se faltarem no pacote, o programa abre e só falha quando alguém usa o comando
BIBLIOTECAS = ("numpy", "scipy.sparse.linalg", "vtkmodules.vtkRenderingOpenGL2", "ezdxf", "reportlab.pdfgen.canvas",
               "ifcopenshell", "ifcopenshell.geom", "manifold3d", "pyclipper", "shapely", "pypdf", "segno", "xlsxwriter",
               "mitsuba", "drjit", "mcp")


def _bibliotecas() -> dict:
    falhas = {}
    for nome in BIBLIOTECAS:
        try:
            importlib.import_module(nome)
        except Exception as erro:             # noqa: BLE001 - o relatório lista todas as que faltam
            falhas[nome] = f"{type(erro).__name__}: {erro}"
    if falhas:
        raise RuntimeError(json.dumps(falhas, ensure_ascii=False))
    return {"conferidas": len(BIBLIOTECAS)}


def _nucleo() -> dict:
    # por nome: a biblioteca compilada só existe na cópia instalada e em quem a compilou (`tools/conferir_chamadas.py`)
    return {"versao": str(importlib.import_module("estructo_nucleo").VERSAO)}


def _render() -> dict:
    """Um render mínimo no processador: o Mitsuba carrega os módulos dele por nome, fora do alcance do empacotador."""
    import numpy as np

    from estructo.render import raytracing as rt
    tri = rt.MalhaRender(np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], float),
                         np.array([[0, 1, 2], [0, 1, 3], [0, 2, 3], [1, 2, 3]]))
    imagem = rt.renderizar([tri], rt.CameraRender(posicao=(3.0, -4.0, 3.0), alvo=(0.3, 0.3, 0.3)),
                           rt.OpcoesRender(largura=8, altura=8, amostras=1, passadas=1, motor="cpu", remover_ruido=False))
    return {"tamanho": list(imagem.shape)}


def _calculo(projeto: str) -> dict:
    """O processamento global do exemplo com dois processos de trabalho (o caminho que só existe no executável)."""
    from estructo import execucao_global as eg
    from estructo.modelo import arquivo
    p = arquivo.abrir(projeto)
    r = eg.executar(p, p.edificios[0], ("portico", "vigas", "pilares"), processos=2)
    if r.cancelado or r.erros or r.erros_vigas or not r.vigas or r.pilares is None:
        raise RuntimeError(f"processamento global incompleto: {r.erros} {r.erros_vigas}")
    return {"passos": list(r.passos)}


def _janela(projeto: str, captura: Path) -> dict:
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("Estructo")
    app.setOrganizationName("EstructoCalc")
    from estructo import versao
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app, "claro")
    janela = JanelaPrincipal()
    janela.resize(1600, 900)
    janela.show()
    if projeto:
        if not janela.abrir_projeto(projeto):
            raise RuntimeError("a janela principal não abriu o projeto")
    espera = QEventLoop()
    QTimer.singleShot(4000, espera.quit)
    espera.exec()
    janela.grab().save(str(captura))
    return {"titulo": janela.windowTitle(), "versao": versao.atual().numero, "captura": captura.name}


def rodar(saida: str, projeto: str = "") -> int:
    """0 = todas as etapas passaram. O JSON traz, por etapa, os segundos e o erro completo."""
    destino = Path(saida)
    etapas = [("bibliotecas", _bibliotecas), ("nucleo", _nucleo), ("render", _render)]
    if projeto:
        etapas.append(("calculo", lambda: _calculo(projeto)))
    etapas.append(("janela", lambda: _janela(projeto, destino.with_suffix(".png"))))
    import faulthandler
    # uma queda nativa (VTK, Qt, driver de vídeo) não passa pelo except: o rastro fica neste arquivo, ao lado do relatório
    quedas = open(destino.with_suffix(".queda.log"), "w", encoding="utf-8")   # noqa: SIM115 (aberto até o fim)
    faulthandler.enable(quedas)
    relatorio: dict = {"instalado": bool(getattr(sys, "frozen", False)), "etapas": {}}

    def gravar() -> None:
        destino.write_text(json.dumps(relatorio, ensure_ascii=False, indent=1), encoding="utf-8")

    for nome, acao in etapas:
        relatorio["etapas"][nome] = {"ok": False, "erro": "não terminou"}
        gravar()
        inicio = time.perf_counter()
        try:
            registro = {"ok": True, **acao()}
        except Exception:                     # noqa: BLE001 - uma etapa com erro não impede conferir as outras
            registro = {"ok": False, "erro": traceback.format_exc()}
        relatorio["etapas"][nome] = {**registro, "segundos": round(time.perf_counter() - inicio, 1)}
        gravar()
    return 0 if all(e["ok"] for e in relatorio["etapas"].values()) else 1
