"""Planta de locação das estacas (Eng. Rodrigo, 10/12/2026, OBRA-7). Sem Qt.

Regra geral do Eng. Rodrigo: obra em bloco sobre estacas sai com DUAS plantas de locação, como a entrega real do
escritório (OBRA-7 002 e 003): uma das estacas (pilares e estacas numeradas, com as cotas de locação de cada estaca,
sem os blocos nem as vigas) e outra dos blocos e pilares (a planta de fôrmas do pavimento Fundação de sempre).

Este módulo dá o que a planta das estacas tem além da planta de fôrmas no estilo `ESTILO_FOLHA`: o número de cada estaca
(«E1», «E2»…, `numeros_das_estacas`) e as cotas de locação das estacas de cada bloco (`tracos_das_estacas`).

Hipóteses (D-1492): a numeração corre pelos blocos em ordem natural do nome (BE1, BE2… BE10) e, dentro do bloco, pela
ordem das estacas do arranjo (de cima para baixo, da esquerda para a direita), como a entrega (BE3 → E5 e E6, BE4 → E7 e
E8); o número fica embaixo da estaca, à esquerda do eixo vertical dela; as cotas de cada bloco são uma cadeia
horizontal pelos centros das estacas e o do pilar, embaixo das estacas, e uma vertical quando as estacas não estão
numa linha só, à esquerda (com a total quando a cadeia tem mais de um trecho).
"""
from __future__ import annotations

import re

LOCACAO_ESTACAS = "estacas"            # Folha.locacao: a planta de locação das estacas
ESTILO_FOLHA = "Locação das estacas na folha"   # estilo de plotagem da planta dessa folha (`estilos_plotagem`)

TEXTO_NUMERO_MM = 2.0                  # altura impressa do «E5» (mm de papel; a cota da entrega)
FOLGA_NUMERO_MM = 1.0                  # do círculo da estaca à linha de cima do número
AFASTAMENTO_COTA_MM = 6.0              # da estaca mais baixa (ou mais à esquerda) à linha da cadeia
ENTRE_COTAS_MM = 5.0                   # da cadeia à linha da total
TOL = 1e-4                             # m: centros na mesma linha


def _chave_natural(nome: str):
    return [(0, int(t), "") if t.isdigit() else (1, 0, t.casefold()) for t in re.split(r"(\d+)", nome or "") if t]


def blocos_com_estacas(edificio) -> list:
    """(pavimento, bloco) de todos os blocos com estacas do edifício, na ordem da numeração: por pavimento (o de baixo,
    a Fundação, primeiro) e, nele, pela ordem natural dos nomes (OBRA-7 002: os BE do 01-TOPO-FUND1 levam E1…E100,
    e os B do nível de cima seguem dali, D-1492)."""
    ordem = {p.id: i for i, p in enumerate(edificio.pavimentos)}
    pares = [(p, b) for p in edificio.pavimentos for b in getattr(p, "blocos", []) or [] if b.estacas]
    return sorted(pares, key=lambda pb: (ordem[pb[0].id], _chave_natural(pb[1].nome), pb[1].id))


def tem_estacas(edificio) -> bool:
    return bool(blocos_com_estacas(edificio))


def outras_fundacoes(edificio, pavimento) -> list:
    """Os outros pavimentos com blocos ou sapatas que entram na planta de locação do pavimento Fundação (OBRA-7:
    os blocos da torre no 03-TOPO-FUND2, topo −0,38, e os da periferia no 01-TOPO-FUND1, topo −3,82, na mesma locação
    da entrega, 002 e 003; hipótese D-1494). Outro pavimento que não é Fundação: nenhum."""
    from estructo.modelo.emissao import TIPO_FUNDACAO
    if getattr(pavimento, "tipo", "") != TIPO_FUNDACAO:
        return []
    return [p for p in sorted(edificio.pavimentos, key=lambda x: x.cota)
            if p is not pavimento and getattr(p, "tipo", "") != TIPO_FUNDACAO
            and (getattr(p, "blocos", None) or getattr(p, "sapatas", None))]


def so_na_locacao(edificio, pavimento) -> bool:
    """O pavimento só de fundações (blocos ou sapatas, sem lajes) que já sai inteiro na planta de locação: não tem
    folha de fôrmas própria (a entrega do OBRA-7 não tem folha do 03-TOPO-FUND2)."""
    from estructo.modelo.emissao import TIPO_FUNDACAO
    if getattr(pavimento, "lajes", None):
        return False
    return any(pavimento in outras_fundacoes(edificio, f) for f in edificio.pavimentos
               if getattr(f, "tipo", "") == TIPO_FUNDACAO)


def numeros_das_estacas(edificio) -> dict[tuple[str, int], int]:
    """{(id do bloco, índice da estaca no bloco): número} de todas as estacas do edifício, de 1 em diante."""
    saida, n = {}, 0
    for _p, b in blocos_com_estacas(edificio):
        for i in range(len(b.estacas)):
            n += 1
            saida[(b.id, i)] = n
    return saida


def _centros_dos_pilares(edificio, pavimento, bloco) -> list[tuple[float, float]]:
    from estructo.geometria import poligonos as pg
    from estructo.modelo import blocos as bl
    por_id = {p.id: p for p in edificio.pilares}
    saida = []
    for ident in bloco.pilares:
        pilar = por_id.get(ident)
        if pilar is None:
            continue
        try:
            secao = bl.secao_do_pilar(edificio, pilar, pavimento.id)
        except (ValueError, TypeError, IndexError):
            continue
        if len(secao) >= 3:
            saida.append(tuple(pg.centroide(secao)))
    return saida


def _cadeia(valores: list[float], tol: float = TOL) -> list[float]:
    saida = []
    for v in sorted(valores):
        if not saida or v - saida[-1] > tol:
            saida.append(v)
    return saida


def tracos_das_estacas(edificio, pavimento, escala: float) -> list:
    """Os números («E5») e as cotas de locação das estacas dos blocos do `pavimento` (traços da planta, m do modelo),
    na escala 1:`escala`."""
    from estructo.desenho import planta_dxf as pd
    from estructo.modelo import blocos as bl
    k = float(escala) / 1000.0
    numeros = numeros_das_estacas(edificio)
    h = TEXTO_NUMERO_MM * k
    saida = []
    blocos = [(p, b) for p in [pavimento] + outras_fundacoes(edificio, pavimento)
              for b in getattr(p, "blocos", []) or [] if b.estacas]
    for pav_b, b in blocos:
        try:
            centros = [(e, c) for e, c in bl.estacas_na_planta(b)]
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        for i, (e, (cx, cy)) in enumerate(centros):
            r = float(e.diametro) / 2
            n = numeros.get((b.id, i))
            if n is None:
                continue
            texto = f"E{n}"
            largura = 0.8 * h * len(texto)
            base = (cx - largura - 0.15 * h, cy - r - FOLGA_NUMERO_MM * k - h)
            saida.append(pd.Traco("Texto", "texto", "texto", ((base,),), texto=texto, altura=h,
                                  elemento_id=b.id))
        pontos = [c for _e, c in centros] + _centros_dos_pilares(edificio, pav_b, b)
        raio = max(float(e.diametro) / 2 for e in b.estacas)
        ex, ey = _eixos_perto(edificio, pavimento, [c for _e, c in centros])
        xs = _cadeia([p[0] for p in pontos] + ex)
        ys = _cadeia([p[1] for p in pontos] + ey)
        if len(xs) >= 2:
            linha = min(c[1] for _e, c in centros) - raio - (AFASTAMENTO_COTA_MM + TEXTO_NUMERO_MM) * k
            saida += _cotas(pd, xs, linha, "horizontal", k)
        if len(ys) >= 2:
            linha = min(c[0] for _e, c in centros) - raio - AFASTAMENTO_COTA_MM * k
            saida += _cotas(pd, ys, linha, "vertical", k)
    return saida


EIXO_PERTO_M = 1.5        # o eixo a até 1,5 m das estacas do bloco entra na cadeia (a entrega cota a estaca ao eixo)


def _eixos_perto(edificio, pavimento, centros: list) -> tuple[list[float], list[float]]:
    """D-1492 (2ª comparação com a OBRA-7 002): o x do eixo vertical e o y do eixo horizontal mais próximos das
    estacas do bloco, a até `EIXO_PERTO_M` delas, para a cadeia partir do eixo («65», «106,1» da entrega)."""
    if not centros:
        return [], []
    x0, x1 = min(c[0] for c in centros), max(c[0] for c in centros)
    y0, y1 = min(c[1] for c in centros), max(c[1] for c in centros)
    verticais, horizontais = [], []
    for e in getattr(edificio, "eixos", []) or []:
        if pavimento is not None and pavimento.id in (getattr(e, "ocultos", None) or []):
            continue
        pts = list(getattr(e, "pontos", []) or [])
        if len(pts) < 2:
            continue
        (a, b), (c, d) = pts[0], pts[-1]
        if abs(a - c) < 1e-6:
            verticais.append(a)
        elif abs(b - d) < 1e-6:
            horizontais.append(b)

    def mais_perto(valores, v0, v1):
        dist = [(max(v0 - v, v - v1, 0.0), v) for v in valores]
        dist = [dv for dv in dist if dv[0] <= EIXO_PERTO_M]
        return [min(dist)[1]] if dist else []
    return mais_perto(verticais, x0, x1), mais_perto(horizontais, y0, y1)


def _cotas(pd, valores: list[float], linha: float, orientacao: str, k: float) -> list:
    """A cadeia entre `valores` na `linha` e, com mais de um trecho, a total `ENTRE_COTAS_MM` mais para fora."""
    def cota(a, b, pos):
        if orientacao == "horizontal":
            pts = ((a, pos), (b, pos), ((a + b) / 2, pos))
        else:
            pts = ((pos, a), (pos, b), (pos, (a + b) / 2))
        return pd.Traco("Cota", "linha", "cota", (pts,), padrao="linear", orientacao=orientacao)
    saida = [cota(a, b, linha) for a, b in zip(valores, valores[1:])]
    if len(valores) > 2:
        saida.append(cota(valores[0], valores[-1], linha - ENTRE_COTAS_MM * k))
    return saida


def e_detalhe_de_estaca(doc) -> bool:
    """O detalhe da armação das estacas dos blocos (`aplicacoes.estacas_do_modelo`, «Estacas Ø40…»)."""
    from estructo.aplicacoes import estacas_do_modelo as em
    ap = getattr(doc, "aplicacao", None)
    return isinstance(ap, dict) and ap.get("detalhe") == em.MARCA


def locacao_do_documento(edificio, documento_id: str) -> str:
    """A `Folha.locacao` da folha onde está a vista do documento (a planta), "" se nenhuma."""
    folhas = {f.id: f for f in edificio.folhas}
    for v in edificio.vistas_folha:
        if v.documento_id == documento_id and v.folha_id in folhas:
            return getattr(folhas[v.folha_id], "locacao", "")
    return ""


def so_o_da_locacao(tracos: list) -> list:
    """10/12/2026 (OBRA-7 002, D-1495): a planta de locação das estacas da entrega leva só os eixos com as cadeias
    de cota de fora do prédio, os pilares e as estacas; tira as vigas e lajes (de qualquer nível de fundação) e as
    cotas internas da planta de fôrmas (as que ficam dentro do retângulo dos pilares e blocos). As cotas de cada
    estaca (`tracos_das_estacas`) entram depois."""
    xs, ys = [], []
    for t in tracos:
        if t.objeto in ("Pilar", "Bloco") and t.tipo == "linha":
            for anel in t.pontos:
                for x, y in anel:
                    xs.append(x)
                    ys.append(y)
    if not xs:
        return [t for t in tracos if t.objeto not in ("Viga", "Laje")]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)

    def de_fora(t) -> bool:
        p1, p2, linha = t.pontos[0][:3]
        horizontal = t.orientacao == "horizontal" or (
            t.orientacao != "vertical" and abs(p2[0] - p1[0]) >= abs(p2[1] - p1[1]))
        return not (y0 <= linha[1] <= y1) if horizontal else not (x0 <= linha[0] <= x1)
    return [t for t in tracos if t.objeto not in ("Viga", "Laje") and not (t.tipo == "cota" and not de_fora(t))]
