"""PC.4: a planta de cargas pela NBR 6122 desenhada (PORLID2.DWG do TQS): os grupos A, B e C um embaixo do outro, cada um
com as séries «Fz Máximo», «Fz Mínimo», «Fx Máximo»… lado a lado, e em cada série Fz, Fx, Fy, Mx e My concomitantes.

Do PORLID2 (medido no desenho da V26, 1:50): a ordem dos grupos, das séries e das colunas, o texto de 2 mm e o extremo
em pena mais forte. Da tabela geral do Estructo (`planta_cargas_desenho`): a moldura, a grade, as linhas de 4 mm e a
unidade no cabeçalho. A coluna tem a largura do maior valor (o TQS usa 16 mm fixos), para a planta caber na prancha.
No crescimento «empilhado» cada fileira tem quatro séries (dois pares de máximo e mínimo).
"""
from __future__ import annotations

from estructo.desenho import planta_cargas_desenho as pcd
from estructo.desenho import planta_dxf as pd
from estructo.fundacoes import planta_cargas as pc
from estructo.fundacoes import planta_cargas_6122 as p6

TITULO = "PLANTA DE CARGAS NA FUNDAÇÃO - NBR 6122"
TITULO_MM, TITULO_GRUPO_MM, TEXTO_MM = 3.5, 2.5, 2.0
FAIXA_MM = 6.0                       # títulos da planta, do estado e do grupo
CABECALHO_MM = 5.0                   # nome da série; nome e unidade da componente
LINHA_MM = 4.0
COLUNA_MIN_MM, FOLGA_MM = 13.5, 2.5
ENTRE_MM = 4.0
SERIES_POR_FILEIRA = 4               # empilhado
PENA_TITULO, PENA_EXTREMO = 0.3, 0.3


def _colunas(linhas, chaves) -> tuple[float, float]:
    """(largura da coluna do elemento, largura da coluna de valor), mm de papel."""
    elem = max([pcd._largura("Elem.", TEXTO_MM)] + [pcd._largura(ln.elemento, TEXTO_MM) for ln in linhas]) + 2.0
    indices = [pc.COMPONENTES.index(m) for m in p6.COMPONENTES]
    textos = {pcd._numero(v[k]) for ln in linhas for c in chaves if (v := ln.valores.get(c)) is not None
              for k in indices}
    # os mais compridos bastam: na Romans a largura cresce com o número de letras
    maior = max((len(t) for t in textos), default=0)
    valor = max([pcd._largura(t, TEXTO_MM) for t in textos if len(t) >= maior - 1] or [0.0]) + FOLGA_MM
    return elem, max(COLUNA_MIN_MM, valor)


def _estados(casos) -> list[tuple[str, dict[str, list]]]:
    """[(estado, {grupo: [séries]})] na ordem das séries."""
    saida: dict[str, dict[str, list]] = {}
    for c in casos:
        estado, g = c.grupo.split("/")
        saida.setdefault(estado, {}).setdefault(g, []).append(c)
    return list(saida.items())


def tracos(casos: list[pc.CasoPlanta], linhas: list[pc.LinhaPlanta], opcoes: pc.OpcoesPlantaCargas, escala: float,
           canto=(0.0, 0.0)) -> list:
    """A planta de cargas em traços (m do modelo), canto superior esquerdo em `canto`, na escala 1:`escala`."""
    k = escala / 1000.0
    x0, y0 = canto
    elem, coluna = _colunas(linhas, [c.curto for c in casos])
    larg_serie = len(p6.COMPONENTES) * coluna
    por_fileira = SERIES_POR_FILEIRA if opcoes.crescimento == "empilhado" else len(p6.series())
    saida = []

    def linha(*pts, fechada=False):
        saida.append(pd.Traco("Nota", "caixa", "linha", (tuple((x0 + x * k, y0 - y * k) for x, y in pts),),
                              fechada=fechada))

    def texto(t, x, y, alt=TEXTO_MM, esp=None):
        saida.append(pd.Traco("Nota", "texto", "texto", (((x0 + x * k, y0 - y * k),),), texto=t, altura=alt * k,
                              espessura_mm=esp))

    def faixa(t, y, largura, alt):
        linha((0, y), (largura, y), (largura, y + FAIXA_MM), (0, y + FAIXA_MM), fechada=True)
        texto(t, 1.0, y + (FAIXA_MM + alt) / 2, alt, PENA_TITULO)
        return y + FAIXA_MM

    def fileira(series, y):
        largura = elem + len(series) * larg_serie
        y1, y2 = y + CABECALHO_MM, y + 2 * CABECALHO_MM
        fim = y2 + len(linhas) * LINHA_MM
        linha((0, y), (largura, y), (largura, fim), (0, fim), fechada=True)
        linha((elem, y1), (largura, y1))
        for i in range(len(linhas)):
            linha((0, y2 + i * LINHA_MM), (largura, y2 + i * LINHA_MM))
        texto("Elem.", 1.0, y2 - (CABECALHO_MM - TEXTO_MM) / 2)
        for i, ln in enumerate(linhas):
            texto(ln.elemento, 1.0, y2 + (i + 1) * LINHA_MM - 1.0)
        x = elem
        for s in series:
            linha((x, y), (x, fim))
            texto(s.titulo, x + 1.0, y1 - (CABECALHO_MM - TEXTO_MM) / 2, TEXTO_MM, PENA_TITULO)
            for m in p6.COMPONENTES:
                nome, unidade = pcd.NOMES[m]
                if m != p6.COMPONENTES[0]:
                    linha((x, y1), (x, fim))
                t = f"{nome} ({unidade})"
                texto(t, x + (coluna - pcd._largura(t, TEXTO_MM)) / 2, y2 - (CABECALHO_MM - TEXTO_MM) / 2)
                for i, ln in enumerate(linhas):
                    v = ln.valores.get(s.curto)
                    if v is not None:
                        t = pcd._numero(v[pc.COMPONENTES.index(m)])
                        texto(t, x + coluna - 1.0 - pcd._largura(t, TEXTO_MM), y2 + (i + 1) * LINHA_MM - 1.0,
                              TEXTO_MM, PENA_EXTREMO if m == s.componente else None)
                x += coluna
        return fim

    estados = _estados(casos)
    maior = max((min(por_fileira, len(ss)) for _e, gs in estados for ss in gs.values()), default=0)
    gama_f = next((c.gama_f for c in casos), 1.0)
    nota = p6.nota_dos_valores(opcoes, gama_f)
    titulos = [(TITULO, TITULO_MM), (nota, TEXTO_MM)] + [(p6.GRUPOS[g], TITULO_GRUPO_MM) for _e, gs in estados for g in gs] \
        + [(p6.ESTADOS[e], TITULO_GRUPO_MM) for e, _gs in estados]
    total = max([elem + maior * larg_serie] + [pcd._largura(t, alt) + 2.0 for t, alt in titulos])
    y = faixa(TITULO, 0.0, total, TITULO_MM)
    y = faixa(nota, y, total, TEXTO_MM)
    for estado, grupos in estados:
        if len(estados) > 1:
            y = faixa(p6.ESTADOS[estado], y + ENTRE_MM, total, TITULO_GRUPO_MM)
        for g, series in grupos.items():
            y = faixa(p6.GRUPOS[g], y + ENTRE_MM, total, TITULO_GRUPO_MM)
            for i in range(0, len(series), por_fileira):
                y = fileira(series[i:i + por_fileira], y + (ENTRE_MM if i else 0.0))
    return saida
