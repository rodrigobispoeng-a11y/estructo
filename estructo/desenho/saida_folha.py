"""Saída da folha (P.7f): DXF multiescala e PDF vetorial. Sem Qt; ezdxf (MIT) e reportlab (BSD).

DXF em mm de papel ($INSUNITS = 4), no espaço do modelo, 1:1 com a folha impressa:
- camada FOLHA-MOLDURA: o contorno do papel e a moldura;
- camada FOLHA-CARIMBO: as linhas e os textos do carimbo (P.7b), textos à esquerda na base, em Romans;
- camada FOLHA-TABELA-ACO: a relação e o resumo do aço da folha (P.7d, modelo do escritório em `tabela_aco`);
- cada vista é um bloco com o documento (sem as tabelas de ferros dele: na prancha fica só a tabela geral) como sai do DXF do documento (`dxf_documento.exportar`, em mm do
  modelo: camadas por nível, ferros, tabelas, cotas, textos) e entra por um INSERT na escala 1/N, com o ponto
  `origem` do documento caindo em `posicao`. É o desenho multiescala: cada vista com a sua escala, os textos com a
  altura de papel. O recorte da vista vira um XCLIP do INSERT.
As áreas reservadas são guia de montagem e não saem no desenho.

PDF: o DXF da folha desenhado pelo `ezdxf.addons.drawing` (o mesmo desenho, sem rasterizar) numa página do tamanho
do papel, em preto (a espessura por cor da plotagem do escritório fica para quando chegar a tabela de penas).
"""
from __future__ import annotations

import re

from estructo.desenho import folha as fl

CAMADA_MOLDURA = "FOLHA-MOLDURA"
CAMADA_CARIMBO = "FOLHA-CARIMBO"
CAMADA_TABELA = "FOLHA-TABELA-ACO"
ESTILO_ROMANS = "Romans"
MM_POR_PONTO = 25.4 / 72.0
_NAO_NOME = re.compile(r"[^A-Za-z0-9_\-]+")


def _bloco_da_vista(dxf, v, doc, k: int, tabelas=None, criterios=None) -> str:
    from ezdxf.addons.importer import Importer

    from estructo.desenho import dxf_documento as dx
    origem, _ = dx.exportar(fl.na_folha(doc, criterios), unidade="mm", tabelas=tabelas)
    nome = f"VISTA_{k:02d}_{_NAO_NOME.sub('_', doc.nome).strip('_') or 'DOC'}"[:250]
    bloco = dxf.blocks.new(nome)
    imp = Importer(origem, dxf)
    imp.import_entities(origem.modelspace(), target_layout=bloco)
    imp.finalize()
    return nome


def dxf_da_folha(projeto, edificio, folha, criterios=None, tabelas=None):
    """O documento do ezdxf com a folha montada, em mm de papel."""
    import ezdxf
    from ezdxf.enums import TextEntityAlignment

    from estructo.desenho import carimbo as cb
    from estructo.desenho import relacao_prancha as rp
    p = fl.papel_da_folha(folha, criterios)
    dxf = ezdxf.new("R2018", setup=True)
    dxf.header["$INSUNITS"] = 4
    dxf.appids.add("ESTRUCTO")
    if ESTILO_ROMANS not in dxf.styles:
        dxf.styles.add(ESTILO_ROMANS, font="romans.shx")
    for nome in (CAMADA_MOLDURA, CAMADA_CARIMBO, CAMADA_TABELA):
        dxf.layers.add(nome, color=7)
    msp = dxf.modelspace()

    def retangulo(r, camada):
        msp.add_lwpolyline([(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])], close=True,
                           dxfattribs={"layer": camada})

    retangulo((0.0, 0.0, p.largura, p.altura), CAMADA_MOLDURA)
    retangulo(p.moldura, CAMADA_MOLDURA)
    for e in cb.desenhar(p, cb.dados_do_carimbo(projeto, edificio, folha, criterios), criterios):
        if e.tipo == "linha":
            msp.add_line(e.pontos[0], e.pontos[1], dxfattribs={"layer": CAMADA_CARIMBO})
        elif e.texto:
            t = msp.add_text(e.texto, height=e.altura, dxfattribs={"layer": CAMADA_CARIMBO, "style": ESTILO_ROMANS})
            t.set_placement(e.pontos[0], align=TextEntityAlignment.LEFT)
    relacao = rp.desenho(edificio, folha, criterios)
    if relacao is not None:
        for l in relacao.linhas:
            msp.add_line(l.pontos[0], l.pontos[-1], dxfattribs={"layer": CAMADA_TABELA})
        for t in relacao.textos:
            e = msp.add_text(t.texto, height=t.altura_texto, dxfattribs={"layer": CAMADA_TABELA,
                                                                         "style": ESTILO_ROMANS})
            e.set_placement(t.pontos[0], align=TextEntityAlignment.CENTER)
    docs = {d.id: d for d in edificio.documentos}
    for k, v in enumerate(fl.vistas_da_folha(edificio, folha.id), 1):
        doc = docs.get(v.documento_id)
        if doc is None:
            continue
        nome = _bloco_da_vista(dxf, v, doc, k, tabelas, criterios)
        s = 1.0 / v.escala                                  # mm do modelo → mm de papel
        ins = msp.add_blockref(nome, (v.posicao[0] - v.origem[0] * 1000.0 * s, v.posicao[1] - v.origem[1] * 1000.0 * s),
                               dxfattribs={"xscale": s, "yscale": s, "layer": CAMADA_MOLDURA})
        if v.recorte:
            from ezdxf import xclip
            x0, y0, x1, y1 = (c * 1000.0 for c in v.recorte)     # m do documento → unidades do bloco (mm)
            xclip.XClip(ins).set_block_clipping_path([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    return dxf


def exportar_dxf(projeto, edificio, folha, caminho, criterios=None, tabelas=None):
    dxf = dxf_da_folha(projeto, edificio, folha, criterios, tabelas)
    dxf.saveas(str(caminho))
    return dxf


from ezdxf.addons.drawing.backend import BackendInterface  # noqa: E402


class _FundoReportLab(BackendInterface):
    """Backend do `ezdxf.addons.drawing` que desenha num canvas do reportlab (unidades do DXF em mm)."""

    def __init__(self, canvas, k: float) -> None:
        self.c = canvas
        self.k = k                                          # pontos por mm

    # a interface do ezdxf.addons.drawing.backend.BackendInterface
    def configure(self, config) -> None:
        self.config = config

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

    def _caneta(self, properties) -> None:
        from reportlab.lib.colors import HexColor
        cor = HexColor(properties.color[:7])
        self.c.setStrokeColor(cor)
        self.c.setFillColor(cor)
        self.c.setLineWidth(max(float(properties.lineweight), 0.13) * self.k)

    def draw_point(self, pos, properties) -> None:
        self._caneta(properties)
        self.c.circle(pos.x * self.k, pos.y * self.k, 0.1 * self.k, stroke=0, fill=1)

    def draw_line(self, start, end, properties) -> None:
        self._caneta(properties)
        self.c.line(start.x * self.k, start.y * self.k, end.x * self.k, end.y * self.k)

    def draw_solid_lines(self, lines, properties) -> None:
        self._caneta(properties)
        for a, b in lines:
            self.c.line(a.x * self.k, a.y * self.k, b.x * self.k, b.y * self.k)

    def _caminho(self, paths):
        cam = self.c.beginPath()
        for path in paths:
            for sub in (path.sub_paths() if path.has_sub_paths else [path]):
                pts = list(sub.flattening(0.01))
                if not pts:
                    continue
                cam.moveTo(pts[0].x * self.k, pts[0].y * self.k)
                for q in pts[1:]:
                    cam.lineTo(q.x * self.k, q.y * self.k)
                if sub.is_closed:
                    cam.close()
        return cam

    def draw_path(self, path, properties) -> None:
        self._caneta(properties)
        self.c.drawPath(self._caminho([path]), stroke=1, fill=0)

    def draw_filled_paths(self, paths, properties) -> None:
        self._caneta(properties)
        self.c.drawPath(self._caminho(list(paths)), stroke=0, fill=1, fillMode=0)

    def draw_filled_polygon(self, points, properties) -> None:
        self._caneta(properties)
        pts = list(points.vertices())
        if len(pts) < 3:
            return
        cam = self.c.beginPath()
        cam.moveTo(pts[0].x * self.k, pts[0].y * self.k)
        for q in pts[1:]:
            cam.lineTo(q.x * self.k, q.y * self.k)
        cam.close()
        self.c.drawPath(cam, stroke=0, fill=1)

    def draw_image(self, image_data, properties) -> None:
        pass                                                # a folha não tem imagens


def exportar_pdf(projeto, edificio, folha, caminho, criterios=None, tabelas=None):
    """PDF vetorial de uma página do tamanho do papel, em preto."""
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import ColorPolicy, Configuration
    from reportlab.pdfgen.canvas import Canvas
    p = fl.papel_da_folha(folha, criterios)
    dxf = dxf_da_folha(projeto, edificio, folha, criterios, tabelas)
    k = 1.0 / MM_POR_PONTO
    c = Canvas(str(caminho), pagesize=(p.largura * k, p.altura * k))
    c.setTitle(f"{folha.titulo} ({folha.formato})")
    c.setCreator("Estructo")
    c.setLineCap(1)
    c.setLineJoin(1)
    fundo = _FundoReportLab(c, k)
    config = Configuration(color_policy=ColorPolicy.BLACK)
    Frontend(RenderContext(dxf), fundo, config=config).draw_layout(dxf.modelspace(), finalize=True)
    c.showPage()
    c.save()
    return dxf
