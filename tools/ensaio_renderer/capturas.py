"""Capturas visuais VTK × three.js lado a lado (I.2, ADR-0005; pedido do Eng. Rodrigo em 09/11/2026).

Roda cada candidato num processo próprio (`captura_vtk`, `captura_three`) e monta, para cada vista, uma imagem
com o VTK à esquerda e o three.js à direita, com o título e a nota da vista. Saída padrão:
`docs/hardware/capturas-renderer/` (LADO-A-LADO-<vista>.png, as imagens de cada um e LEIA-ME.md).

Uso no Predator, na pasta do repositório:
    .venv\\Scripts\\python -m tools.ensaio_renderer.capturas --preferir-gpu-dedicada
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from tools.ensaio_renderer import capturas_cena as cc

RAIZ = Path(__file__).resolve().parents[2]
SAIDA = RAIZ / "docs" / "hardware" / "capturas-renderer"
CANDIDATOS = {"VTK": "tools.ensaio_renderer.captura_vtk", "three.js": "tools.ensaio_renderer.captura_three"}


def rodar_candidato(modulo: str, pasta: Path) -> str:
    from tools.ensaio_renderer.medicao import AMBIENTE_SEM_ESCALA
    from tools.ensaio_renderer.rodar import _matar_arvore
    proc = subprocess.Popen([sys.executable, "-m", modulo, "--saida", str(pasta)], cwd=RAIZ,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            env={**os.environ, **AMBIENTE_SEM_ESCALA})
    try:
        _, erro = proc.communicate(timeout=600)
    except subprocess.TimeoutExpired:
        _matar_arvore(proc)
        proc.communicate()
        return "passou de 10 min (travou?)"
    return "" if proc.returncode == 0 else f"código {proc.returncode}: {(erro or '')[-800:]}"


def montar(pasta: Path) -> list[Path]:
    """Uma imagem por vista: faixa de título, VTK à esquerda, three.js à direita (metade do tamanho cada)."""
    from PySide6.QtCore import QRect, Qt
    from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter
    # no Windows o "offscreen" do Qt não acha as fontes do sistema (texto sai em quadradinhos): usa o padrão,
    # que também não abre janela para montar imagens
    args = ["capturas"] if sys.platform == "win32" else ["capturas", "-platform", "offscreen"]
    QGuiApplication.instance() or QGuiApplication(args)
    infos = {}
    for nome in ("vtk", "three"):
        arq = pasta / f"{nome}.json"
        infos[nome] = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
    w, h, faixa, rotulo = cc.LARGURA, cc.ALTURA, 70, 34
    saidas = []
    for v in cc.VISTAS:
        img = QImage(2 * w + 10, h + faixa + rotulo, QImage.Format.Format_RGB32)
        img.fill(QColor("#ffffff"))
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.setPen(QColor("#202D29"))
        f = QFont("Segoe UI", 18)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRect(16, 6, 2 * w, 34), Qt.AlignmentFlag.AlignVCenter, v.titulo)
        p.setFont(QFont("Segoe UI", 12))
        p.setPen(QColor("#4a5550"))
        p.drawText(QRect(16, 38, 2 * w, 26), Qt.AlignmentFlag.AlignVCenter, v.nota)
        for k, (nome, chave) in enumerate((("VTK", "vtk"), ("three.js", "three"))):
            x = k * (w + 10)
            f = QFont("Segoe UI", 14)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#28604D"))
            p.drawText(QRect(x + 16, faixa, w, rotulo), Qt.AlignmentFlag.AlignVCenter,
                       infos[chave].get("candidato", nome))
            arq = pasta / f"{chave}-{v.nome}.png"
            if arq.exists():
                p.drawImage(x, faixa + rotulo, QImage(str(arq)))
            else:
                p.setPen(QColor("#a33"))
                p.drawText(QRect(x, faixa + rotulo, w, h), Qt.AlignmentFlag.AlignCenter, "sem imagem (falhou)")
        p.end()
        destino = pasta / f"LADO-A-LADO-{v.nome}.png"
        img.save(str(destino))
        saidas.append(destino)
    return saidas


def leia_me(pasta: Path, falhas: dict[str, str]) -> None:
    infos = {n: json.loads((pasta / f"{n}.json").read_text(encoding="utf-8"))
             for n in ("vtk", "three") if (pasta / f"{n}.json").exists()}
    linhas = ["# Capturas visuais VTK × three.js (I.2, ADR-0005)", "",
              "Gerado por `tools/ensaio_renderer/capturas.py`. Mesmo edifício (modelador do Estructo), mesmas câmeras,",
              "cores e luz nos dois; acabamento pela prática recomendada de cada biblioteca: suavização de bordas,",
              f"arestas de {cc.LARGURA_ARESTA:g} px (seleção {cc.LARGURA_ARESTA_SELECAO:g} px), oclusão ambiente,",
              "lajes transparentes por mistura alfa nos dois, corte por plano.", "",
              "| Candidato | Placa | Framebuffer | Amostras MSAA |", "|---|---|---|---|"]
    for n, r in infos.items():
        fb = " × ".join(str(c) for c in r.get("framebuffer") or [])
        linhas.append(f"| {r.get('candidato', n)} | {r.get('opengl', '?')} | {fb} | {r.get('amostras_msaa', '?')} |")
    for n, erro in falhas.items():
        linhas.append(f"| {n} | falhou: {erro.splitlines()[-1] if erro else ''} | | |")
    linhas += ["", "| Vista | O que olhar | Imagem |", "|---|---|---|"]
    linhas += [f"| {v.titulo} | {v.nota} | `LADO-A-LADO-{v.nome}.png` |" for v in cc.VISTAS]
    (pasta / "LEIA-ME.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--saida", default=str(SAIDA))
    a.add_argument("--preferir-gpu-dedicada", action="store_true")
    a.add_argument("--so-montar", action="store_true", help="só remonta as imagens lado a lado")
    args = a.parse_args()
    pasta = Path(args.saida)
    pasta.mkdir(parents=True, exist_ok=True)
    falhas = {}
    if not args.so_montar:
        from tools.ensaio_renderer import rodar
        if args.preferir_gpu_dedicada and sys.platform == "win32":
            rodar.preferir_gpu()
        try:
            for nome, modulo in CANDIDATOS.items():
                print(f"{nome}...", flush=True)
                erro = rodar_candidato(modulo, pasta)
                if erro:
                    falhas[nome] = erro
                    print(f"  falhou: {erro}", flush=True)
        finally:
            if args.preferir_gpu_dedicada and sys.platform == "win32":
                rodar.restaurar_gpu()
    for s in montar(pasta):
        print(s)
    leia_me(pasta, falhas)


if __name__ == "__main__":
    main()
