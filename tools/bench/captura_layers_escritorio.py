"""Captura da planta exportada nas layers do modelo do escritório (20/12/2026): o DXF do pavimento Tipo do edifício de
exemplo desenhado como no CAD (fundo preto, cor pela layer) e a tabela de layers do arquivo (nome, cor, tipo de
linha, espessura), para conferir com o «LAYERS-DXF.dxf» do Eng. Rodrigo.

Uso (QT_QPA_PLATFORM=offscreen): python tools/bench/captura_layers_escritorio.py <pasta de saída> [modelo.dxf]
Grava planta-layers-escritorio.dxf, planta-layers-escritorio.png e tabela-layers-escritorio.png; com o modelo, a
tabela mostra lado a lado o modelo e o arquivo do Estructo.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
SAIDA = Path(sys.argv[1])
MODELO = sys.argv[2] if len(sys.argv) > 2 else None
SAIDA.mkdir(parents=True, exist_ok=True)

from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
import ezdxf  # noqa: E402
from ezdxf.colors import aci2rgb  # noqa: E402

from estructo_ui.planta import VistaPlanta  # noqa: E402
from estructo_ui.planta import exportar_dxf as ex  # noqa: E402
from tools.exemplo_3d import edificio_exemplo  # noqa: E402

ed = edificio_exemplo()
tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
v = VistaPlanta(None)
v.resize(1200, 900)
v.carregar(ed, tipo.id)
for _ in range(10):
    app.processEvents()
arquivo = SAIDA / "planta-layers-escritorio.dxf"
ex.exportar_planta_formas(v, str(arquivo), layers_escritorio=True)
dxf = ezdxf.readfile(str(arquivo))


def desenho(doc, destino: Path, largura: int = 2000) -> None:
    """O desenho como no CAD: fundo preto, cada entidade na cor ACI da layer (7 = branco)."""
    from ezdxf import bbox
    caixa = bbox.extents(doc.modelspace(), fast=True)
    k = (largura - 80) / caixa.size.x
    altura = int(caixa.size.y * k) + 80
    img = QImage(largura, altura, QImage.Format.Format_RGB32)
    img.fill(QColor("black"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    def xy(pt):
        return 40 + (pt[0] - caixa.extmin.x) * k, altura - 40 - (pt[1] - caixa.extmin.y) * k

    def cor(e):
        aci = doc.layers.get(e.dxf.layer).dxf.color if e.dxf.get("color", 256) == 256 else e.dxf.color
        r, g, b = aci2rgb(abs(aci))
        return QColor(r, g, b)
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QPen, QPolygonF
    for e in doc.modelspace():
        p.setPen(QPen(cor(e), 1.2))
        t = e.dxftype()
        if t == "LINE":
            p.drawLine(QPointF(*xy(e.dxf.start)), QPointF(*xy(e.dxf.end)))
        elif t == "LWPOLYLINE":
            pts = [QPointF(*xy(q)) for q in e.get_points("xy")]
            if e.closed:
                pts.append(pts[0])
            p.drawPolyline(QPolygonF(pts))
        elif t == "HATCH":
            for caminho in e.paths:
                if hasattr(caminho, "vertices"):
                    c = cor(e)
                    c.setAlpha(110)
                    p.setBrush(c)
                    p.drawPolygon(QPolygonF([QPointF(*xy(q)) for q in caminho.vertices]))
                    p.setBrush(Qt.BrushStyle.NoBrush)
        elif t == "TEXT":
            x, y = xy(e.dxf.insert)
            f = QFont("Sans")
            f.setPixelSize(max(6, int(e.dxf.height * k)))
            p.setFont(f)
            p.save()
            p.translate(x, y)
            p.rotate(-e.dxf.rotation)
            p.drawText(QPointF(0, 0), e.dxf.text)
            p.restore()
        elif t == "INSERT":
            for sub in e.virtual_entities():
                if sub.dxftype() in ("LINE", "LWPOLYLINE"):
                    p.setPen(QPen(cor(e), 1.0))
                    if sub.dxftype() == "LINE":
                        p.drawLine(QPointF(*xy(sub.dxf.start)), QPointF(*xy(sub.dxf.end)))
                    else:
                        pts = [QPointF(*xy(q)) for q in sub.get_points("xy")]
                        p.drawPolyline(QPolygonF(pts + ([pts[0]] if sub.closed else [])))
        elif t == "DIMENSION":
            for sub in e.virtual_entities():
                if sub.dxftype() == "LINE":
                    p.drawLine(QPointF(*xy(sub.dxf.start)), QPointF(*xy(sub.dxf.end)))
    p.end()
    img.save(str(destino))


def linhas(doc):
    return [(l.dxf.name, abs(l.dxf.color), l.dxf.get("linetype", "CONTINUOUS"),
             "Padrão" if l.dxf.get("lineweight", -3) == -3 else f"{l.dxf.lineweight / 100:.2f} mm") for l in doc.layers]


def tabela(colunas, destino: Path) -> None:
    n = max(len(c[1]) for c in colunas)
    lh, larg_col = 22, 470
    img = QImage(larg_col * len(colunas) + 20, lh * (n + 2) + 20, QImage.Format.Format_RGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    f = QFont("Sans")
    f.setPixelSize(13)
    p.setFont(f)
    for j, (titulo, dados) in enumerate(colunas):
        x0 = 10 + j * larg_col
        fb = QFont(f)
        fb.setBold(True)
        p.setFont(fb)
        p.drawText(QRectF(x0, 10, larg_col, lh), titulo)
        p.drawText(QRectF(x0, 10 + lh, larg_col, lh), "Layer · cor · tipo de linha · espessura")
        p.setFont(f)
        for i, (nome, aci, tipo, peso) in enumerate(dados):
            y = 10 + lh * (i + 2)
            r, g, b = aci2rgb(aci)
            p.fillRect(QRectF(x0, y + 4, 14, 14), QColor(r, g, b))
            p.setPen(QColor("black"))
            p.drawRect(QRectF(x0, y + 4, 14, 14))
            p.drawText(QRectF(x0 + 20, y, larg_col - 20, lh), Qt.AlignmentFlag.AlignVCenter,
                       f"{nome}  ·  {aci}  ·  {tipo}  ·  {peso}")
    p.end()
    img.save(str(destino))


desenho(dxf, SAIDA / "planta-layers-escritorio.png")
colunas = []
if MODELO:
    colunas.append(("Modelo do escritório (LAYERS-DXF.dxf)", linhas(ezdxf.readfile(MODELO))))
colunas.append(("DXF exportado pelo Estructo", linhas(dxf)))
tabela(colunas, SAIDA / "tabela-layers-escritorio.png")
print("gravadas em", SAIDA)
