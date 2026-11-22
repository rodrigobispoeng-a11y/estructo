"""Desenho do detalhamento em DXF (decisão D24): o mesmo modelo da tela (detalhamento.Desenho),
em camadas com cores próprias, unidade cm, textos com 2 mm no papel na escala escolhida e
cotas como entidades de cota (DIMENSION alinhada, com o estilo de cota "PUNC": traços oblíquos,
texto acima da linha, vírgula decimal). Vários pilares ficam lado a lado no mesmo arquivo. Sem
Streamlit.

O arquivo é DXF R2010 (AutoCAD 2010 em diante), em UTF-8. O "Ø" dos textos vira "%%c", o
código do AutoCAD para o símbolo de diâmetro.
"""

from __future__ import annotations

import io
import math

import ezdxf
from ezdxf.enums import TextEntityAlignment

from . import detalhamento as dt

VERSAO_DXF = "R2010"
ESTILO = "PUNC"                 # estilo de texto e de cota
FONTE = "arial.ttf"             # o AutoCAD troca por outra se não houver Arial
TRACEJADO = "DASHED"
# padrão do tracejado: traço 1 e intervalo 0,5 (multiplicados pelo ltscale de cada entidade,
# que dá o traço de dt.tracejado em cm)
PADRAO_TRACEJADO = [1.5, 1.0, -0.5]
SEPARA = 10.0                   # espaço entre pilares lado a lado, em alturas de texto
COR_PREENCHIMENTO = 8           # ACI: cinza da seção do pilar (HATCH sólido por baixo de tudo)

_ALINHA = {
    ("esquerda", "base"): TextEntityAlignment.LEFT,
    ("centro", "base"): TextEntityAlignment.CENTER,
    ("direita", "base"): TextEntityAlignment.RIGHT,
    ("esquerda", "meio"): TextEntityAlignment.MIDDLE_LEFT,
    ("centro", "meio"): TextEntityAlignment.MIDDLE_CENTER,
    ("direita", "meio"): TextEntityAlignment.MIDDLE_RIGHT,
    ("esquerda", "topo"): TextEntityAlignment.TOP_LEFT,
    ("centro", "topo"): TextEntityAlignment.TOP_CENTER,
    ("direita", "topo"): TextEntityAlignment.TOP_RIGHT,
}


def texto_cad(texto: str) -> str:
    """Texto como o AutoCAD lê: "Ø" (e "ø") → "%%c"."""
    return str(texto).replace("Ø", "%%c").replace("ø", "%%c")


def _documento() -> ezdxf.document.Drawing:
    doc = ezdxf.new(VERSAO_DXF, units=5)                 # $INSUNITS = 5: centímetros
    doc.header["$MEASUREMENT"] = 1                        # métrico
    doc.header["$LUNITS"] = 2                             # decimal
    doc.header["$LTSCALE"] = 1.0
    doc.linetypes.add(TRACEJADO, pattern=PADRAO_TRACEJADO, description="Dashed __ __ __ __")
    doc.styles.add(ESTILO, font=FONTE)
    doc.header["$TEXTSTYLE"] = ESTILO
    for nome, (aci, _, _) in dt.CAMADAS.items():
        doc.layers.add(nome, color=aci,
                       linetype=TRACEJADO if nome in dt.TRACEJADAS else "Continuous")
    return doc


def _estilo_cota(doc, nome: str, t: float) -> str:
    """Estilo de cota com textos de altura t (cm): traços oblíquos (ARCHTICK), texto acima da
    linha de cota, uma casa decimal sem zeros à direita e vírgula decimal."""
    if nome in doc.dimstyles:
        return nome
    estilo = doc.dimstyles.new(nome, dxfattribs={
        "dimtxsty": ESTILO, "dimtxt": t, "dimasz": 0.4 * t, "dimexe": 0.3 * t, "dimexo": 0.0,
        "dimdle": 0.25 * t, "dimgap": 0.25 * t, "dimtad": 1, "dimtih": 0, "dimtoh": 0,
        "dimtix": 1, "dimtofl": 1, "dimdec": 1, "dimzin": 8, "dimdsep": ord(","),
        "dimlunit": 2, "dimscale": 1.0, "dimlfac": 1.0, "dimclrd": 256, "dimclre": 256,
        "dimclrt": 256})
    estilo.set_arrows(blk="ARCHTICK")
    return nome


def _ltscale(comprimento: float | None, t: float) -> float:
    """ltscale de uma entidade tracejada: o traço de dt.tracejado (cm) sobre o do padrão."""
    return dt.tracejado(comprimento, t)[0] / PADRAO_TRACEJADO[1]


def _preencher(msp, pontos=None, centro=None, raio: float = 0.0) -> None:
    """Seção do pilar preenchida de cinza (HATCH sólido na camada PUNC-PILAR, escrito antes do
    contorno e da armadura), como no detalhe de referência: os porta-estribos, que passam nas
    faces, não escondem o pilar."""
    hachura = msp.add_hatch(color=COR_PREENCHIMENTO, dxfattribs={"layer": dt.PILAR})
    if pontos is not None:
        hachura.paths.add_polyline_path(pontos, is_closed=True)
    else:
        hachura.paths.add_edge_path().add_arc(centro, raio, 0.0, 360.0)


def _escrever(msp, item, dx: float, dy: float, t: float, estilo_cota: str) -> None:
    camada = item.camada
    base = {"layer": camada}
    tracejada = getattr(item, "tracejada", False)
    if isinstance(item, dt.Linha):
        attrs = dict(base)
        if tracejada:
            comp = math.hypot(item.x2 - item.x1, item.y2 - item.y1)
            attrs.update(linetype=TRACEJADO, ltscale=_ltscale(comp, t))
        msp.add_line((item.x1 + dx, item.y1 + dy), (item.x2 + dx, item.y2 + dy),
                     dxfattribs=attrs)
    elif isinstance(item, dt.Polilinha):
        if camada == dt.PILAR and item.fechada:
            _preencher(msp, [(x + dx, y + dy) for x, y in item.pontos])
        attrs = dict(base)
        if tracejada or camada in dt.TRACEJADAS:
            attrs.update(ltscale=_ltscale(None, t))
            if tracejada:
                attrs["linetype"] = TRACEJADO
        msp.add_lwpolyline([(x + dx, y + dy) for x, y in item.pontos], close=item.fechada,
                           dxfattribs=attrs)
    elif isinstance(item, dt.Circulo):
        if camada == dt.PILAR:
            _preencher(msp, centro=(item.x + dx, item.y + dy), raio=item.r)
        msp.add_circle((item.x + dx, item.y + dy), item.r, dxfattribs=base)
    elif isinstance(item, dt.Arco):
        attrs = dict(base)
        if tracejada or camada in dt.TRACEJADAS:
            attrs.update(ltscale=_ltscale(None, t))
            if tracejada:
                attrs["linetype"] = TRACEJADO
        if item.a1 - item.a0 >= 360.0 - 1e-6:
            msp.add_circle((item.cx + dx, item.cy + dy), item.r, dxfattribs=attrs)
        else:
            msp.add_arc((item.cx + dx, item.cy + dy), item.r, item.a0, item.a1,
                        dxfattribs=attrs)
    elif isinstance(item, dt.Texto):
        alinha = _ALINHA.get((item.alinhar, item.vertical), TextEntityAlignment.LEFT)
        txt = msp.add_text(texto_cad(item.texto), height=item.altura, rotation=item.angulo,
                           dxfattribs={**base, "style": ESTILO})
        txt.set_placement((item.x + dx, item.y + dy), align=alinha)
    elif isinstance(item, dt.Cota):
        cota = msp.add_aligned_dim(p1=(item.x1 + dx, item.y1 + dy),
                                   p2=(item.x2 + dx, item.y2 + dy), distance=item.distancia,
                                   text=texto_cad(item.texto) if item.texto else "<>",
                                   dimstyle=estilo_cota, dxfattribs=base)
        cota.render()
    else:
        raise TypeError(f"primitiva desconhecida: {type(item).__name__}")


def deslocamentos(desenhos: list[dt.Desenho]) -> list[tuple[float, float]]:
    """(dx, dy) de cada desenho lado a lado: o primeiro fica no lugar (origem no centro do
    pilar); cada um dos seguintes começa SEPARA alturas de texto depois da caixa do anterior,
    com o alto das caixas alinhado."""
    saida: list[tuple[float, float]] = []
    x_fim = topo = 0.0
    for i, des in enumerate(desenhos):
        x0, _, x1, y1 = des.caixa
        if i == 0:
            dx, dy, topo = 0.0, 0.0, y1
        else:
            dx, dy = x_fim + SEPARA * des.altura_texto - x0, topo - y1
        saida.append((dx, dy))
        x_fim = x1 + dx
    return saida


def dxf_bytes(desenhos: list[dt.Desenho]) -> bytes:
    """Arquivo DXF (UTF-8) com os desenhos lado a lado, em cm: camadas PUNC-* com as cores ACI de
    dt.CAMADAS, PUNC-CONTORNOS e os estribos fechados em planta tracejados (DASHED), textos no
    estilo "PUNC" (Arial) e cotas alinhadas no estilo de cota "PUNC" (um por escala)."""
    doc = _documento()
    msp = doc.modelspace()
    escalas: list[int] = []
    for des, (dx, dy) in zip(desenhos, deslocamentos(desenhos)):
        t = des.altura_texto
        if des.escala not in escalas:
            escalas.append(des.escala)
        nome = ESTILO if des.escala == escalas[0] else f"{ESTILO}-{des.escala}"
        estilo_cota = _estilo_cota(doc, nome, t)
        for item in des.itens:
            _escrever(msp, item, dx, dy, t, estilo_cota)
    if ESTILO in doc.dimstyles:
        doc.header["$DIMSTYLE"] = ESTILO
    fluxo = io.StringIO()
    doc.write(fluxo)
    return fluxo.getvalue().encode("utf-8")
