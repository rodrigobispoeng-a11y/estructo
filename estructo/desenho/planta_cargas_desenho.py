"""Tabela global da planta de cargas desenhada (PORLID.DXF do TQS) e o documento dela para a prancha de locação.

Formato do PORLID.DXF da V26 (OBRA-1, E26010-RES-RANGEL-MOD-2_0, medido no arquivo; 1 unidade = 10 mm de papel):
coluna «Elem» de 12 mm, uma coluna de 18 mm por componente, faixa do título do caso de 16 mm (até três linhas), faixa
do nome e da unidade da componente de 8 mm («Fz» e «tf»), linhas de 4 mm, texto de 2 mm em Romans. Cada caso escolhido
é um grupo de colunas com o título por cima. Melhoria sobre o TQS: a coluna «Elem» cresce até caber o nome (a do TQS
deixava «B20/B21/B25/B26» passar sobre os valores).

Como na entrega do escritório (OBRA-1, folha 002, «TABELA GERAL DE CARGAS»): a tabela vai no alto da prancha de
locação, ao lado da planta, com as «OBSERVAÇÕES IMPORTANTES» embaixo; com mais de três casos, a tabela se divide em
blocos de três casos, um embaixo do outro (D-2264, hipótese: a entrega fala em «as tabelas» com 6 séries).
"""
from __future__ import annotations

from estructo.desenho import planta_dxf as pd
from estructo.desenho.planta_folha import TIPO_PLANTA_CARGAS
from estructo.fundacoes import planta_cargas as pc

TEXTO_MM = 2.0
LINHA_MM = 4.0
TITULO_CASO_MM = 16.0
CABECALHO_MM = 8.0
COLUNA_MM = 18.0
ELEM_MM = 12.0
CASOS_POR_BLOCO = 3
ENTRE_BLOCOS_MM = 8.0
TITULO_TABELA_MM = 3.5
NOMES = {"FX": ("Fx", "tf"), "FY": ("Fy", "tf"), "FZ": ("Fz", "tf"), "MX": ("Mx", "tfm"), "MY": ("My", "tfm"),
         "MZ": ("Mz", "tfm")}
TITULO = "TABELA GERAL DE CARGAS"


def _largura(texto: str, altura: float) -> float:
    from estructo.desenho.fonte_romans import largura_do_texto
    return largura_do_texto(texto, altura)


def _quebrar(texto: str, largura_mm: float, linhas: int = 3) -> list[str]:
    """O título do caso em até `linhas` linhas que cabem na largura do grupo (quebra nos espaços e nos «-» e «/»)."""
    import re
    pedacos = [p for p in re.split(r"(?<=[ \-/+])", texto) if p]
    saida, atual = [], ""
    for p in pedacos:
        if atual and _largura((atual + p).rstrip(), TEXTO_MM) > largura_mm - 2.0:
            saida.append(atual.rstrip())
            atual = p
        else:
            atual += p
    if atual:
        saida.append(atual.rstrip())
    if len(saida) > linhas:
        saida = saida[:linhas - 1] + [" ".join(saida[linhas - 1:])]
    return saida


def _numero(v: float) -> str:
    t = f"{v:.2f}"
    return "0.00" if t == "-0.00" else t


def tracos_da_tabela(casos: list[pc.CasoPlanta], escolhidos: list[str], linhas: list[pc.LinhaPlanta],
                     opcoes: pc.OpcoesPlantaCargas, escala: float, canto=(0.0, 0.0)) -> list:
    """A tabela global em traços da planta (m do modelo), canto superior esquerdo em `canto`, na escala 1:`escala`."""
    k = escala / 1000.0
    x0, y0 = canto
    por_curto = {c.curto: c for c in casos}
    elem = max([ELEM_MM] + [_largura(l.elemento, TEXTO_MM) + 2.0 for l in linhas] + [_largura("Elem", TEXTO_MM) + 2])
    saida = []
    total_series = len(escolhidos)

    def linha(pts, fechada=False):
        saida.append(pd.Traco("Nota", "caixa", "linha", (tuple(pts),), fechada=fechada))

    def texto(t, x, y, alt=TEXTO_MM, esp=None):
        saida.append(pd.Traco("Nota", "texto", "texto", (((x, y),),), texto=t, altura=alt * k, espessura_mm=esp))

    largura_total = 0.0
    blocos = [escolhidos[i:i + CASOS_POR_BLOCO] for i in range(0, len(escolhidos), CASOS_POR_BLOCO)] or [[]]
    comps_de = {c: [m for m in pc.COMPONENTES if m in (opcoes.selecao.get(c) or [])] or list(pc.COMPONENTES)
                for c in escolhidos}
    for bloco in blocos:
        largura_total = max(largura_total, elem + sum(len(comps_de[c]) * COLUNA_MM for c in bloco))
    # título da tabela, emoldurado, como o «CONSUMO PREVISTO DE MATERIAIS» (07/12/2026)
    topo = y0
    yb = topo - 6.0 * k
    linha([(x0, topo), (x0 + largura_total * k, topo), (x0 + largura_total * k, yb), (x0, yb)], fechada=True)
    texto(TITULO, x0 + (largura_total - _largura(TITULO, TITULO_TABELA_MM)) / 2 * k, yb + 1.25 * k,
          TITULO_TABELA_MM, 0.3)
    y = yb
    for bloco in blocos:
        cols = [(c, m) for c in bloco for m in comps_de[c]]
        largura = elem + len(cols) * COLUNA_MM
        n = len(linhas)
        alto = TITULO_CASO_MM + CABECALHO_MM + n * LINHA_MM
        xs, ys = x0, y
        xr = xs + largura * k
        yf = ys - alto * k
        linha([(xs, ys), (xr, ys), (xr, yf), (xs, yf)], fechada=True)
        y1 = ys - TITULO_CASO_MM * k
        y2 = y1 - CABECALHO_MM * k
        linha([(xs + elem * k, y1), (xr, y1)])
        linha([(xs, y2), (xr, y2)])
        for i in range(1, n):
            yy = y2 - i * LINHA_MM * k
            linha([(xs, yy), (xr, yy)])
        # colunas: elem, cada componente; separação forte entre casos (até o topo)
        x = xs + elem * k
        linha([(x, ys), (x, yf)])
        texto("Elem", xs + 1.0 * k, ys - 3.0 * k - TEXTO_MM * k / 2)        # no alto, como o PORLID
        for c in bloco:
            larg_caso = len(comps_de[c]) * COLUNA_MM
            caso = por_curto.get(c)
            titulo = caso.titulo if caso is not None else c
            for j, t in enumerate(_quebrar(titulo, larg_caso)):
                texto(t, x + 1.0 * k, ys - (3.0 + 4.0 * j) * k - TEXTO_MM * k / 2)
            for m in comps_de[c]:
                nome, unidade = NOMES[m]
                texto(nome, x + 3.0 * k, y1 - 3.0 * k)
                texto(unidade, x + 3.0 * k, y1 - 7.0 * k)
                x += COLUNA_MM * k
                linha([(x, y1 if m != comps_de[c][-1] else ys), (x, yf)])
        for i, ln in enumerate(linhas):
            base = y2 - (i + 1) * LINHA_MM * k + 1.0 * k
            texto(ln.elemento, xs + 1.0 * k, base)
            x = xs + elem * k
            for c in bloco:
                v = ln.valores.get(c)
                for m in comps_de[c]:
                    if v is not None:
                        t = _numero(v[pc.COMPONENTES.index(m)])
                        texto(t, x + (COLUNA_MM - 1.5 - _largura(t, TEXTO_MM)) * k, base)
                    x += COLUNA_MM * k
        y = yf - ENTRE_BLOCOS_MM * k
    saida += _observacoes(x0, y + (ENTRE_BLOCOS_MM - 4.0) * k, largura_total, k, total_series, opcoes)
    return saida


def observacoes(total_series: int, opcoes: pc.OpcoesPlantaCargas) -> list[str]:
    """O texto das «OBSERVAÇÕES IMPORTANTES» da entrega do escritório (OBRA-1, 002), com o sistema e as séries."""
    sistema = "GLOBAL" if opcoes.sistema == "global" else "LOCAL DE CADA PILAR"
    linhas = ["1) LEGENDA:",
              "   FZ - CARGA VERTICAL (tf);",
              "   FX/FY - CARGA HORIZONTAL NA DIREÇÃO DO EIXO X/Y (tf);",
              "   MX/MY - MOMENTO EM TORNO DO EIXO X/Y (tf.m);",
              f"2) VALORES CARACTERÍSTICOS NO SISTEMA {sistema}; FZ POSITIVA = COMPRESSÃO.",
              f"3) AS TABELAS POSSUEM {total_series} SÉRIES DE ESFORÇOS (VALORES CARACTERÍSTICOS)",
              "   MÁXIMOS E MÍNIMOS COM OS SEUS RESPECTIVOS CONCOMITANTES."]
    if abs(opcoes.majorador - 1.0) > 1e-9:
        linhas.append(f"4) VALORES MULTIPLICADOS PELO MAJORADOR {opcoes.majorador:g}.")
    if opcoes.modulo:
        linhas.append(f"{len(linhas) - 2}) VALORES EM MÓDULO.")
    return linhas


def _observacoes(x0, ytop, largura_mm, k, total_series, opcoes) -> list:
    linhas = observacoes(total_series, opcoes)
    alto = 9.0 + len(linhas) * 4.0 + 2.0
    largura = max(largura_mm, max(_largura(t, TEXTO_MM) for t in linhas) + 4.0)
    xr, yf = x0 + largura * k, ytop - alto * k
    saida = [pd.Traco("Nota", "caixa", "linha", (((x0, ytop), (xr, ytop), (xr, yf), (x0, yf)),), fechada=True)]
    tit = "OBSERVAÇÕES IMPORTANTES:"
    saida.append(pd.Traco("Nota", "texto", "texto", (((x0 + 2.0 * k, ytop - 5.5 * k),),), texto=tit,
                          altura=3.0 * k, espessura_mm=0.3))
    for i, t in enumerate(linhas):
        saida.append(pd.Traco("Nota", "texto", "texto", (((x0 + 2.0 * k, ytop - (11.0 + 4.0 * i) * k),),), texto=t,
                              altura=TEXTO_MM * k))
    return saida


def documento(edificio, pavimento_id: str, casos, escolhidos, linhas, opcoes: pc.OpcoesPlantaCargas):
    """O documento de desenho da tabela (tipo `TIPO_PLANTA_CARGAS`), na escala das opções (padrão do TQS 1:50)."""
    from estructo.desenho import config_dwg as cd
    from estructo.desenho import esquema_plotagem as ep
    from estructo.desenho import planta_folha as plf
    n = int(opcoes.escala or 50)
    tracos = tracos_da_tabela(casos, escolhidos, linhas, opcoes, n)
    try:
        config = cd.do_edificio(edificio.config_dwg, ep.do_edificio(edificio.esquema_plotagem))
    except Exception:  # noqa: BLE001 (configuração inválida: a de fábrica)
        config = cd.padrao()
    dxf, _rel = pd.gravar(tracos, config, None, "mm", n)
    return plf.documento(TIPO_PLANTA_CARGAS, "Tabela geral de cargas", dxf, n, pavimento_id)


def pavimento_da_fundacao(edificio):
    from estructo.modelo.emissao import TIPO_FUNDACAO
    pavs = [p for p in edificio.pavimentos if getattr(p, "tipo", "") == TIPO_FUNDACAO]
    return min(pavs, key=lambda p: p.cota) if pavs else min(edificio.pavimentos, key=lambda p: p.cota)
