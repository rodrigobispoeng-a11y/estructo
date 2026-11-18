"""Exportação em DXF dos diagramas da viga (pedido do Eng. Rodrigo, 18/11/2026). Sem Qt.

O desenho segue a tela «Diagramas da viga» e o modelo do TQS:
- esquema da viga: linha entre os apoios, triângulo e nome de cada apoio, seção b/h e vão por trecho;
- um diagrama por grandeza ligada (Mk, Vk, Nk, Tk, w), um abaixo do outro, no mesmo x;
- rótulo à esquerda («Mk» e a unidade embaixo) e, sobre o diagrama, as combinações que o originaram;
- uma polilinha por combinação (cor própria), só o valor escrito nos máximos e mínimos e, se pedido, nos décimos do vão.

Unidades do desenho: x em metros reais do eixo da viga; a amplitude de cada diagrama é normalizada (MEIA_ALTURA m para o
maior |valor| do diagrama). Textos no estilo Romans (regra de 16/11/2026), sem reproduzir nada de norma.
"""
from __future__ import annotations

import ezdxf

from estructo import unidades as un
from estructo.desenho.dxf_documento import FONTE_ROMANS
from estructo.vigas import diagramas as dg

ROTULO = {"M": "Mk", "V": "Vk", "N": "Nk", "T": "Tk", "w": "w"}
SINAL_PARA_BAIXO = {"M": True, "V": False, "N": False, "T": False, "w": True}
CORES_ACI = (5, 1, 3, 6, 30, 4, 140, 8)         # azul, vermelho, verde, magenta, laranja, ciano, ...
ALT_TEXTO, ALT_ROTULO = 0.08, 0.14
DIVISOES, DIVISOES_AUX = 12, 24                  # por trecho: valores intermediários e linhas auxiliares
MEIA_ALTURA, PASSO = 0.45, 1.40                  # m no desenho
CAMADAS = {"DIAG-ORDENADA": 8, "DIAG-AUXILIAR": 8, "DIAG-VIGA": 7, "DIAG-EIXO": 8, "DIAG-CURVA": 5, "DIAG-TEXTO": 2, "DIAG-ROTULO": 7}


def unidade(chave: str) -> str:
    tipo = dg.GRANDEZAS[chave][1]
    return "cm" if tipo == "comprimento" else un.unidade_de_apresentacao(tipo)


def na_unidade(chave: str, valor: float) -> float:
    """Valor interno (kN, kN·m, m) na unidade de apresentação (w em cm)."""
    tipo = dg.GRANDEZAS[chave][1]
    return valor * 100.0 if tipo == "comprimento" else un.de_interna(valor, tipo, un.unidade_de_apresentacao(tipo))


def _fmt(v: float, casas: int = 2) -> str:
    v = round(v, casas)
    return un.formatar_numero(v if v != 0 else 0.0, casas)


def exportar_dxf(d: dg.DiagramasViga, caminho: str, chaves=dg.ORDEM, combinacoes=None, comb_w: str | None = None,
                 intermediarios: bool = True, escala_fixa: dict | None = None, reacoes: bool = False,
                 auxiliares: bool = False) -> str:
    """Grava o DXF dos diagramas e devolve o caminho. `combinacoes`: as escolhidas (todas sem filtro); `comb_w`: a
    combinação do w (a quase permanente se omitida); `escala_fixa`: {chave: meia altura na unidade de apresentação}."""
    doc = ezdxf.new("R2018", setup=False)
    doc.header["$INSUNITS"] = 6
    if "Romans" not in doc.styles:
        doc.styles.new("Romans", dxfattribs={"font": FONTE_ROMANS})
    for nome, cor in CAMADAS.items():
        doc.layers.add(nome, color=cor)
    msp = doc.modelspace()
    nomes = [n for n, _ in d.combinacoes]
    sel = list(combinacoes) if combinacoes is not None else nomes
    if comb_w is None:
        comb_w = next((n for n, t in d.combinacoes if t == "ELS-QP"), sel[0] if sel else "")
    escala_fixa = escala_fixa or {}

    def texto(t, x, y, alt=ALT_TEXTO, camada="DIAG-TEXTO", alinhar="BOTTOM_CENTER", cor=None):
        at = {"layer": camada, "height": alt, "style": "Romans"}
        if cor is not None:
            at["color"] = cor
        e = msp.add_text(t, dxfattribs=at)
        e.set_placement((x, y), align=getattr(ezdxf.enums.TextEntityAlignment, alinhar))
        return e

    # esquema da viga (y = 0 na linha da viga)
    apoios = sorted(d.apoios, key=lambda a: a.centro)
    xs = [a.centro for a in apoios] or [0.0, d.comprimento]
    msp.add_line((min(xs[0], 0.0), 0), (max(xs[-1], d.comprimento), 0), dxfattribs={"layer": "DIAG-VIGA"})
    texto(d.nome, xs[0], 0.62, ALT_ROTULO, "DIAG-ROTULO", "BOTTOM_LEFT")
    secao = f"{_fmt(d.b * 100, 0)}/{_fmt(d.h * 100, 0)}"
    for a, b in zip(apoios, apoios[1:]) if len(apoios) > 1 else [(None, None)]:
        x0, x1 = (a.centro, b.centro) if a else (0.0, d.comprimento)
        texto(secao, (x0 + x1) / 2, 0.42, ALT_ROTULO, "DIAG-ROTULO")
        texto(f"{_fmt(x1 - x0)}m", (x0 + x1) / 2, 0.06, ALT_TEXTO, "DIAG-ROTULO")
    for a in apoios:
        c = a.centro
        msp.add_lwpolyline([(c, 0), (c - 0.06, -0.11), (c + 0.06, -0.11)], close=True,
                           dxfattribs={"layer": "DIAG-VIGA"})
        texto(a.nome, c, 0.20, ALT_ROTULO, "DIAG-ROTULO")
    if reacoes:                                  # seta para cima sob o apoio e «máx / mín» à esquerda (como o TQS)
        doc.layers.add("DIAG-REACAO", color=3)
        uf = un.unidade_de_apresentacao("forca")
        for a, mx, mn in d.reacoes(sel):
            if mx is None:
                continue
            c = a.centro
            msp.add_line((c, -0.45), (c, -0.14), dxfattribs={"layer": "DIAG-REACAO"})
            msp.add_lwpolyline([(c - 0.03, -0.20), (c, -0.14), (c + 0.03, -0.20)], dxfattribs={"layer": "DIAG-REACAO"})
            vmx, vmn = (un.de_interna(e.valor, "forca", uf) for e in (mx, mn))
            t = f"{_fmt(vmx)}{uf}" if abs(vmx - vmn) < 0.005 else f"{_fmt(vmx)}{uf} / {_fmt(vmn)}{uf}"
            texto(t, c - 0.05, -0.40, ALT_TEXTO, "DIAG-REACAO", "BOTTOM_RIGHT")
    # diagramas
    ks = [k for k in dg.ORDEM if k in chaves and k in d.grandezas]
    for i, k in enumerate(ks):
        y0 = -0.9 - PASSO * (i + 0.5)
        curvas = [c for c in d.grandezas[k].curvas if (c.combinacao == comb_w if k == "w" else c.combinacao in sel)]
        lim = escala_fixa.get(k) or max((abs(na_unidade(k, v)) for c in curvas for v in c.valores), default=0.0)
        lim = lim if lim > 1e-9 else 1.0
        sinal = -1.0 if SINAL_PARA_BAIXO[k] else 1.0

        def y(v, _y0=y0, _lim=lim, _s=sinal):
            return _y0 + _s * v / _lim * MEIA_ALTURA

        msp.add_line((0, y0), (d.comprimento, y0), dxfattribs={"layer": "DIAG-EIXO"})
        for a in apoios:
            msp.add_line((a.centro, y0 - MEIA_ALTURA), (a.centro, y0 + MEIA_ALTURA), dxfattribs={"layer": "DIAG-EIXO"})
        texto(ROTULO[k], -0.9, y0 + 0.04, ALT_ROTULO, "DIAG-ROTULO", "BOTTOM_LEFT")
        texto(f"({unidade(k)})", -0.9, y0 - 0.04, ALT_ROTULO, "DIAG-ROTULO", "TOP_LEFT")
        texto(", ".join(c.combinacao for c in curvas), 0.0, y0 + MEIA_ALTURA + 0.08, ALT_TEXTO, "DIAG-ROTULO",
              "BOTTOM_LEFT")
        for c in curvas:
            cor = CORES_ACI[nomes.index(c.combinacao) % len(CORES_ACI)] if c.combinacao in nomes else 7
            pts = [(s, y(na_unidade(k, v))) for s, v in zip(c.s, c.valores)]
            msp.add_lwpolyline(pts, dxfattribs={"layer": "DIAG-CURVA", "color": cor})
            if intermediarios:
                for s in d.pontos_divisao(DIVISOES):          # 1/12 de cada trecho, com a ordenada (como o TQS)
                    v = na_unidade(k, c.valor(s))
                    yy = y(v)
                    msp.add_line((s, y0), (s, yy), dxfattribs={"layer": "DIAG-ORDENADA", "color": cor})
                    texto(_fmt(v), s, yy + 0.03 if yy >= y0 else yy - 0.03, ALT_TEXTO * 0.8, "DIAG-TEXTO",
                          "BOTTOM_CENTER" if yy >= y0 else "TOP_CENTER", cor)
        mx, mn = d.grandezas[k].extremos([c.combinacao for c in curvas]) if curvas else (None, None)
        feitos = set()
        for e in (mx, mn):
            if e is None or (round(e.s, 3), round(e.valor, 6)) in feitos:
                continue
            feitos.add((round(e.s, 3), round(e.valor, 6)))
            v = na_unidade(k, e.valor)
            yy = y(v)
            texto(_fmt(v), e.s, yy + 0.04 if yy >= y0 else yy - 0.04, ALT_TEXTO,
                  alinhar="BOTTOM_CENTER" if yy >= y0 else "TOP_CENTER")
    if auxiliares and ks:                        # tracejadas a cada 1/24 de cada trecho, da viga ao último diagrama
        if "DASHED" not in doc.linetypes:
            doc.linetypes.add("DASHED", pattern=[0.06, 0.04, -0.02])
        y_fim = -0.9 - PASSO * len(ks)
        for s in d.pontos_divisao(DIVISOES_AUX, internos=False):
            msp.add_line((s, -0.15), (s, y_fim), dxfattribs={"layer": "DIAG-AUXILIAR", "linetype": "DASHED",
                                                             "lineweight": 9})
    doc.saveas(caminho)
    return caminho
