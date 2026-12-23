"""Desenho DXF convertido em gráfico vetorial do ReportLab (para o memorial em PDF).

O frontend de desenho do ezdxf resolve camadas, cores, hachuras, cotas e textos (os textos
viram contornos preenchidos); este backend só guarda as linhas e áreas e, no fim, as escala
para caber na largura e altura pedidas. As cores claras, feitas para a tela preta do CAD, são
escurecidas para o papel branco.
"""

import io

import ezdxf
from ezdxf.addons.drawing import Frontend, RenderContext
from ezdxf.addons.drawing.backend import BackendInterface
from ezdxf.addons.drawing.config import Configuration, LineweightPolicy
from ezdxf.fonts import fonts
from reportlab.graphics.shapes import FILL_EVEN_ODD, Drawing, Group, Path, PolyLine
from reportlab.lib import colors

ESPESSURA_PT = 0.5           # traço padrão (textos, cotas, contornos)
ESPESSURA_FERRO_PT = 1.0     # barras e estribos
ESPESSURA_HACHURA_PT = 0.3   # hachura do solo
LUMINANCIA_MAX = 0.28        # cores mais claras que isto são escurecidas (legíveis no branco)
CINZA_MAX = 0.2              # monocromia: do preto até este cinza-escuro
CINZA_HACHURA = 0.62         # a hachura do solo fica clara, atrás do desenho
HACHURA = "HATCH"
ALERTA = "ALERTA"            # tarja «VERIFICAR DIMENSIONAMENTO!»: vermelha também no alto contraste
VERMELHO_ALERTA = "#A1372D"


def _cor(hexa: str, cinza: bool = False, camada: str = "") -> colors.Color:
    if camada == HACHURA:
        return colors.Color(CINZA_HACHURA, CINZA_HACHURA, CINZA_HACHURA)
    c = colors.HexColor(hexa[:7])
    lum = 0.299 * c.red + 0.587 * c.green + 0.114 * c.blue
    if cinza:                             # monocromia: tons escuros, legíveis reduzidos
        g = min(lum, 1.0) * CINZA_MAX
        return colors.Color(g, g, g)
    if lum > LUMINANCIA_MAX:              # amarelo, ciano, verde-claro, branco → tons escuros
        f = LUMINANCIA_MAX / lum
        c = colors.Color(c.red * f, c.green * f, c.blue * f)
    return c


FONTE_TELA = "arial.ttf"     # sem ela vale a txt.shx → txt_____.ttf, de letras vazadas


def _ler(dxf: bytes):
    """O DXF com os textos numa fonte cheia: a fonte "txt" do AutoCAD vira, no Windows com o
    AutoCAD instalado, a txt_____.ttf, de traço duplo, que reduzida some."""
    from estructo.desenho.fonte_romans import registrar_no_ezdxf
    registrar_no_ezdxf()
    doc = ezdxf.read(io.StringIO(dxf.decode("utf8")))
    for estilo in doc.styles:
        if fonts.is_shx_font_name(estilo.dxf.font):
            estilo.dxf.font = FONTE_TELA
    return doc


class _Coletor(BackendInterface):
    """Guarda as primitivas em coordenadas do desenho."""

    def __init__(self) -> None:
        self.linhas: list[tuple[list, str, str]] = []      # (pontos, cor, camada)
        self.areas: list[tuple[list[list], str, str]] = []  # (contornos, cor, camada)

    def configure(self, config) -> None:
        pass

    def enter_entity(self, entity, properties) -> None:
        pass

    def exit_entity(self, entity) -> None:
        pass

    def set_background(self, color) -> None:
        pass

    def clear(self) -> None:
        pass

    def finalize(self) -> None:
        pass

    def draw_image(self, image_data, properties) -> None:
        pass

    def draw_point(self, pos, properties) -> None:
        pass

    def draw_line(self, start, end, properties) -> None:
        self.linhas.append(([start, end], properties.color, properties.layer))

    def draw_solid_lines(self, lines, properties) -> None:
        for a, b in lines:
            self.draw_line(a, b, properties)

    def draw_path(self, path, properties) -> None:
        pts = list(path.flattening(0.05))
        if len(pts) > 1:
            self.linhas.append((pts, properties.color, properties.layer))

    def draw_filled_paths(self, paths, properties) -> None:
        contornos = [list(p.flattening(0.05)) for p in paths]
        contornos = [c for c in contornos if len(c) > 2]
        if contornos:
            self.areas.append((contornos, properties.color, properties.layer))

    def draw_filled_polygon(self, points, properties) -> None:
        pts = list(points.vertices())
        if len(pts) > 2:
            self.areas.append(([pts], properties.color, properties.layer))


def desenho(dxf: bytes, largura: float, altura: float, sem_textos: tuple[str, ...] = (),
            cinza: bool = False) -> Drawing:
    """Desenho do model space do DXF, em escala para caber em largura × altura (pt), sem os
    textos que começam por `sem_textos` (ex.: a escala, que deixa de valer reduzido); com
    `cinza`, em tons de cinza."""
    doc = _ler(dxf)
    msp = doc.modelspace()
    for t in msp.query("TEXT"):
        if sem_textos and t.dxf.text.startswith(sem_textos):
            msp.delete_entity(t)
    col = _Coletor()
    cfg = Configuration(lineweight_policy=LineweightPolicy.ABSOLUTE)
    Frontend(RenderContext(doc), col, config=cfg).draw_layout(msp)
    todos = [p for pts, *_ in col.linhas for p in pts] + \
            [p for cs, *_ in col.areas for c in cs for p in c]
    x0, x1 = min(p.x for p in todos), max(p.x for p in todos)
    y0, y1 = min(p.y for p in todos), max(p.y for p in todos)
    esc = min(largura / (x1 - x0), altura / (y1 - y0))
    d = Drawing((x1 - x0) * esc, (y1 - y0) * esc)
    g = Group()

    def xy(p):
        return [(p.x - x0) * esc, (p.y - y0) * esc]

    for contornos, cor, camada in col.areas:
        caminho = Path(fillColor=_cor(cor, cinza, camada), strokeColor=None,
                       fillMode=FILL_EVEN_ODD)   # furos das letras (O, A, 0...)
        for c in contornos:
            caminho.moveTo(*xy(c[0]))
            for p in c[1:]:
                caminho.lineTo(*xy(p))
            caminho.closePath()
        g.add(caminho)
    for pts, cor, camada in col.linhas:
        larg = {"FERRO": ESPESSURA_FERRO_PT, HACHURA: ESPESSURA_HACHURA_PT,
                ALERTA: 2 * ESPESSURA_FERRO_PT}.get(camada, ESPESSURA_PT)
        g.add(PolyLine([v for p in pts for v in xy(p)], strokeColor=_cor(cor, cinza, camada),
                       strokeWidth=larg,
                       strokeLineCap=1, strokeLineJoin=1))
    d.add(g)
    return d


# ------------------------------------------------------------------ prancha na tela (SVG)

PAPEL, CONTRASTE, CAD = "papel", "contraste", "cad"
FUNDO_CAD = "#000000"


def _hex(c: colors.Color) -> str:
    return "#%02x%02x%02x" % tuple(round(255 * v) for v in (c.red, c.green, c.blue))


def svg(dxf: bytes, modo: str = PAPEL, largura_pct: int = 100) -> str:
    """O desenho do DXF num <svg> para a tela, na largura `largura_pct` % da coluna (com
    rolagem lateral acima de 100 %). Papel: cores do CAD escurecidas no branco; alto contraste:
    tudo preto no branco; CAD: fundo preto com as cores originais das camadas."""
    doc = _ler(dxf)
    col = _Coletor()
    cfg = Configuration(lineweight_policy=LineweightPolicy.ABSOLUTE)
    Frontend(RenderContext(doc), col, config=cfg).draw_layout(doc.modelspace())
    todos = [p for pts, *_ in col.linhas for p in pts] + \
            [p for cs, *_ in col.areas for c in cs for p in c]
    if not todos:
        return ""
    folga = 0.02 * max(max(p.x for p in todos) - min(p.x for p in todos), 1.0)
    x0, x1 = min(p.x for p in todos) - folga, max(p.x for p in todos) + folga
    y0, y1 = min(p.y for p in todos) - folga, max(p.y for p in todos) + folga

    def cor(hexa: str, camada: str) -> str:
        if modo == CAD:
            return hexa[:7]
        if camada == HACHURA:
            return _hex(_cor(hexa, camada=camada))
        if camada == ALERTA:
            return VERMELHO_ALERTA
        if modo == CONTRASTE:
            return "#000000"
        return _hex(_cor(hexa))

    def pt(p) -> str:
        return f"{p.x - x0:.2f},{y1 - p.y:.2f}"     # y do DXF para cima, do SVG para baixo

    partes = []
    for contornos, c, camada in col.areas:
        d = " ".join("M" + " L".join(pt(p) for p in cont) + " Z" for cont in contornos)
        partes.append(f'<path d="{d}" fill="{cor(c, camada)}" fill-rule="evenodd"/>')
    for pts, c, camada in col.linhas:
        larg = {"FERRO": 1.8, HACHURA: 0.6, ALERTA: 2.6}.get(camada, 1.1)
        partes.append(f'<polyline points="{" ".join(pt(p) for p in pts)}" fill="none" '
                      f'stroke="{cor(c, camada)}" stroke-width="{larg}" stroke-linecap="round" '
                      'stroke-linejoin="round" vector-effect="non-scaling-stroke"/>')
    fundo = FUNDO_CAD if modo == CAD else "#FFFFFF"
    w, h = x1 - x0, y1 - y0
    return (f'<div style="overflow-x:auto;background:{fundo};border:1px solid #D8D8D8;'
            f'border-radius:4px"><svg viewBox="0 0 {w:.2f} {h:.2f}" '
            f'style="width:{largura_pct}%;height:auto;display:block;background:{fundo}" '
            'xmlns="http://www.w3.org/2000/svg" role="img" '
            f'aria-label="Detalhamento da armadura (DXF)">{"".join(partes)}</svg></div>')
