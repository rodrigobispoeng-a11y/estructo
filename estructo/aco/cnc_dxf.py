"""O DXF das chapas para o corte (MET.31): a mesma peça do arquivo NC, em escala 1:1 e em mm. Sem Qt; ezdxf (MIT).

As camadas são as do conversor do Tekla Structures 2025 (NC para DXF, configuração padrão): o contorno, as janelas e os textos cada um na sua, e
os furos numa camada por diâmetro, que é o que a máquina usa para escolher a ferramenta.
"""
from __future__ import annotations

import math
from pathlib import Path

from estructo.aco.cnc_dstv import EXTERNO, PecaCNC, simples

CORTE, JANELA, TEXTO, GRAVACAO, DOBRA = "CUT", "CUTOUT", "TEXT", "SCRIBE", "BEND"
CORES = {CORTE: 7, JANELA: 4, TEXTO: 7, GRAVACAO: 3, DOBRA: 1}
# até este diâmetro (mm), a camada
FUROS = ((3.49, "UNDERSIZE"), (4.49, "4"), (5.49, "5"), (7.0, "6"), (9.0, "8"), (11.0, "10"), (13.0, "12"), (15.0, "14"), (17.0, "16"), (19.0, "18"),
         (21.0, "20"), (23.0, "22"), (25.5, "24"), (28.5, "27"), (32.0, "30"))
FURO_GRANDE = "OVERSIZE"
ALTURA_DO_TEXTO = 10.0


def camada_do_furo(d: float) -> str:
    return next((c for limite, c in FUROS if d <= limite + 1e-9), FURO_GRANDE)


def _polilinha(c) -> list[tuple[float, float, float]]:
    """[(x, y, curvatura)] como o DXF pede: a tangente de um quarto do ângulo do arco."""
    saida = []
    for p, q in zip(c.pontos, c.pontos[1:]):
        corda = math.dist((p.x, p.y), (q.x, q.y))
        if corda < 1e-6:                                     # a marca do canto reentrante
            continue
        meio = math.asin(min(1.0, corda / 2 / abs(p.raio))) if p.raio else 0.0
        saida.append((p.x, p.y, math.copysign(math.tan(meio / 2), p.raio)))
    return saida


def exportar(p: PecaCNC, caminho) -> None:
    import ezdxf
    from ezdxf import units
    doc = ezdxf.new("R2010")
    doc.units = units.MM
    ms = doc.modelspace()

    def camada(nome: str) -> dict:
        if nome not in doc.layers:
            doc.layers.add(nome, color=CORES.get(nome, 7))
        return {"layer": nome}
    for c in p.contornos:
        if c.face == "v":
            ms.add_lwpolyline(_polilinha(c), format="xyb", close=True, dxfattribs=camada(CORTE if c.bloco == EXTERNO else JANELA))
    for f in p.furos:
        if f.face != "v":
            continue
        if not f.alongado:
            ms.add_circle((f.x, f.y), f.d / 2, dxfattribs=camada(camada_do_furo(f.d)))
            continue
        a, r = math.radians(f.angulo), f.d / 2
        e, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        cantos = [(f.x + k * f.alongado * e[0] + s * r * n[0], f.y + k * f.alongado * e[1] + s * r * n[1], b)
                  for k, s, b in ((0, -1, 0.0), (1, -1, 1.0), (1, 1, 0.0), (0, 1, 1.0))]
        ms.add_lwpolyline(cantos, format="xyb", close=True, dxfattribs=camada(camada_do_furo(f.d)))
    for d in p.dobras:
        ms.add_line((d.x1, d.y1), (d.x2, d.y2), dxfattribs=camada(DOBRA))
    for g in p.gravacoes:
        ms.add_text(g.texto, height=g.altura, dxfattribs={**camada(GRAVACAO), "insert": (g.x, g.y)})
    # ao lado da chapa, para não ficar em cima do corte
    linhas = (f"Peça: {p.marca}", f"Aço: {p.aco}", f"Quantidade: {p.quantidade}", f"Chapa: {simples(p.perfil)}",
              *(f"Dobra {k}: {'para cima' if d.angulo > 0 else 'para baixo'}, {abs(d.angulo):.4g} graus, raio interno {d.raio:.4g}" for k, d in enumerate(p.dobras, 1)),
              *(f"Escarear furo de {f.d:.4g} em x = {f.x:.5g}, y = {f.y:.5g}: boca {f.escareado[0]:.4g}, {f.escareado[2]:.4g} graus" for f in p.furos if f.escareado))
    for k, texto in enumerate(linhas):
        ms.add_text(texto, height=ALTURA_DO_TEXTO, dxfattribs={**camada(TEXTO), "insert": (0.0, -2.5 * ALTURA_DO_TEXTO * (k + 1))})
    doc.saveas(Path(caminho))
