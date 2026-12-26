"""Planta de locação das estacas (Eng. Rodrigo, 10/12/2026, OBRA-7). Sem Qt.

Regra geral do Eng. Rodrigo: obra em bloco sobre estacas sai com DUAS plantas de locação, como a entrega real do
escritório (OBRA-7 002 e 003): uma das estacas (estacas numeradas, com as cotas de locação de cada estaca, sem os
blocos, as vigas e, desde 10/12/2026 17h21 UTC, os pilares, D-1603) e outra dos blocos e pilares (a planta de fôrmas do pavimento Fundação de sempre).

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
from dataclasses import dataclass
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao

LOCACAO_ESTACAS = "estacas"            # Folha.locacao: a planta de locação das estacas
ESTILO_FOLHA = "Locação das estacas na folha"   # estilo de plotagem da planta dessa folha (`estilos_plotagem`)

TEXTO_NUMERO_MM = 2.0                  # altura impressa do «E5» (mm de papel; a cota da entrega)
FOLGA_NUMERO_MM = 1.0                  # do círculo da estaca à linha de cima do número
AFASTAMENTO_COTA_MM = 6.0              # da estaca mais baixa (ou mais à esquerda) à linha da cadeia
ENTRE_COTAS_MM = 5.0                   # da cadeia à linha da total
TOL = 1e-4                             # m: centros na mesma linha
# o que a planta das estacas não leva: vigas, lajes e, desde 10/12/2026 17h21 UTC (D-1603), os pilares (seção, título,
# dimensão); o estilo `ESTILO_FOLHA` já os esconde, e aqui sai o que vier de outro estilo ou de um traço sem parte
FORA_DA_LOCACAO = ("Viga", "Laje", "Pilar")


def _chave_natural(nome: str):
    return [(0, int(t), "") if t.isdigit() else (1, 0, t.casefold()) for t in re.split(r"(\d+)", nome or "") if t]


def blocos_com_estacas(edificio) -> list:
    """(pavimento, bloco) de todos os blocos com estacas do edifício, na ordem da numeração: por pavimento (o de baixo,
    a Fundação, primeiro) e, nele, pela ordem natural dos nomes (OBRA-7 002: os BE do 01-TOPO-FUND1 levam E1…E100,
    e os B do nível de cima seguem dali, D-1492)."""
    ordem = {p.id: i for i, p in enumerate(edificio.pavimentos)}
    pares = [(p, b) for p in edificio.pavimentos for b in getattr(p, "blocos", []) or [] if b.estacas]
    return sorted(pares, key=lambda pb: (ordem[pb[0].id], _chave_natural(pb[1].nome), pb[1].id))


def radiers_com_estacas(edificio) -> list:
    """SE.5b: (pavimento, laje) de todos os radiers estaqueados, na ordem de `blocos_com_estacas`."""
    ordem = {p.id: i for i, p in enumerate(edificio.pavimentos)}
    pares = [(p, lj) for p in edificio.pavimentos for lj in p.lajes if lj.estacas]
    return sorted(pares, key=lambda pl: (ordem[pl[0].id], _chave_natural(pl[1].nome), pl[1].id))


def nomes_nos_radiers(edificio) -> set[str]:
    return {e.nome for _p, lj in radiers_com_estacas(edificio) for e in lj.estacas}


def tem_estacas(edificio) -> bool:
    return bool(blocos_com_estacas(edificio) or radiers_com_estacas(edificio))


def outras_fundacoes(edificio, pavimento) -> list:
    """Os outros pavimentos com blocos, sapatas ou tubulões que entram na planta de locação do pavimento Fundação (OBRA-7:
    os blocos da torre no 03-TOPO-FUND2, topo −0,38, e os da periferia no 01-TOPO-FUND1, topo −3,82, na mesma locação
    da entrega, 002 e 003; hipótese D-1494). Outro pavimento que não é Fundação: nenhum."""
    from estructo.modelo.emissao import TIPO_FUNDACAO
    if getattr(pavimento, "tipo", "") != TIPO_FUNDACAO:
        return []
    return [p for p in sorted(edificio.pavimentos, key=lambda x: x.cota)
            if p is not pavimento and getattr(p, "tipo", "") != TIPO_FUNDACAO
            and (getattr(p, "blocos", None) or getattr(p, "sapatas", None) or getattr(p, "tubuloes", None)
                 or any(lj.estacas for lj in p.lajes))]


def so_na_locacao(edificio, pavimento) -> bool:
    """O pavimento só de fundações (blocos ou sapatas, sem lajes) que já sai inteiro na planta de locação: não tem
    folha de fôrmas própria (a entrega do OBRA-7 não tem folha do 03-TOPO-FUND2). D-1691 (OBRA-9): o pavimento com
    vigas tem fôrmas (o Subsolo, sapatas e as vigas V1–V4, sai na entrega como «PLANTA DE FÔRMAS DO PAV. SUBSOLO»)."""
    from estructo.modelo.emissao import TIPO_FUNDACAO
    if getattr(pavimento, "lajes", None) or getattr(pavimento, "vigas", None):
        return False
    return any(pavimento in outras_fundacoes(edificio, f) for f in edificio.pavimentos
               if getattr(f, "tipo", "") == TIPO_FUNDACAO)


def figuras_da_forma(edificio, pavimento, figuras: list) -> list:
    """D-1691 (OBRA-9, 010 da entrega «PLANTA DE FÔRMAS DO PAV. SUBSOLO»): a planta de fôrmas do pavimento que também
    entra na locação (sapatas ou blocos e vigas, `outras_fundacoes`) leva só as vigas e os pilares em que elas tocam;
    as sapatas, os blocos e os outros pilares ficam na locação. Outro pavimento: as figuras como estão."""
    if not getattr(pavimento, "vigas", None) or not any(
            pavimento in outras_fundacoes(edificio, f) for f in edificio.pavimentos):
        return figuras
    caixas = [_caixa(f, 0.05) for f in figuras if f.tipo == "Viga" and f.camada == "ativo" and f.contornos]

    def toca(f) -> bool:
        a = _caixa(f, 0.0)
        return any(a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3] for b in caixas)

    return [f for f in figuras if f.tipo not in ("Sapata", "Bloco", "Tubulão") and (f.tipo != "Pilar" or toca(f))]


def _caixa(figura, folga: float) -> tuple[float, float, float, float]:
    pts = [p for c in figura.contornos for p in c] or list(figura.eixo)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs) - folga, min(ys) - folga, max(xs) + folga, max(ys) + folga)


def numeros_das_estacas(edificio) -> dict[tuple[str, int], int]:
    """{(id do bloco, índice da estaca no bloco): número} de todas as estacas dos blocos do edifício, de 1 em diante. Os nomes das estacas dos
    radiers são do usuário: a numeração dos blocos pula os que eles usam (SE.5b)."""
    saida, n, tomados = {}, 0, nomes_nos_radiers(edificio)
    for _p, b in blocos_com_estacas(edificio):
        for i in range(len(b.estacas)):
            n += 1
            while f"E{n}" in tomados:
                n += 1
            saida[(b.id, i)] = n
    return saida


def _centros_dos_pilares(edificio, pavimento, bloco) -> list[tuple[float, float]]:
    from estructo.geometria import poligonos as pg
    from estructo.modelo import blocos as bl
    por_id = {p.id: p for p in pilares_da_fundacao(edificio)}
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
    pavs = [pavimento] + outras_fundacoes(edificio, pavimento)
    grupos = []                             # (id do dono, [(estaca, centro, texto)], centros dos pilares, contorno do radier)
    for pav_b, b in [(p, b) for p in pavs for b in getattr(p, "blocos", []) or [] if b.estacas]:
        try:
            centros = list(bl.estacas_na_planta(b))
        except (TypeError, ValueError, ZeroDivisionError, IndexError):
            continue
        grupos.append((b.id, [(e, c, f"E{numeros[b.id, i]}" if (b.id, i) in numeros else "") for i, (e, c) in enumerate(centros)],
                       _centros_dos_pilares(edificio, pav_b, b), None))
    grupos += [(lj.id, [(e, (e.x, e.y), e.nome) for e in lj.estacas], [], lj.contorno)
               for p in pavs for lj in p.lajes if lj.estacas]                                              # SE.5b
    for dono, estacas, pilares, radier in grupos:
        for e, (cx, cy), texto in estacas:
            r = float(e.diametro) / 2
            if not texto:
                continue
            largura = (0.8 if radier is None else 1.05) * h * len(texto)
            base = (cx - largura - 0.15 * h, cy - r - FOLGA_NUMERO_MM * k - h)
            saida.append(pd.Traco("Texto", "texto", "texto", ((base,),), texto=texto, altura=h,
                                  elemento_id=dono))
        centros = [c for _e, c, _t in estacas]
        pontos = centros + pilares
        if radier is not None:
            saida += _locacao_no_radier(pd, dono, radier, centros, k)
            continue
        raio = max(float(e.diametro) / 2 for e, _c, _t in estacas)
        ex, ey = _eixos_perto(edificio, pavimento, centros)
        xs = _cadeia([p[0] for p in pontos] + ex)
        ys = _cadeia([p[1] for p in pontos] + ey)
        if len(xs) >= 2:
            linha = min(c[1] for c in centros) - raio - (AFASTAMENTO_COTA_MM + TEXTO_NUMERO_MM) * k
            saida += _cotas(pd, xs, linha, "horizontal", k)
        if len(ys) >= 2:
            linha = min(c[0] for c in centros) - raio - AFASTAMENTO_COTA_MM * k
            saida += _cotas(pd, ys, linha, "vertical", k)
    return saida


def _locacao_no_radier(pd, dono: str, contorno, centros: list, k: float) -> list:
    """SE.5b: o contorno do radier (tracejado, como o do bloco) e as cadeias das estacas de borda a borda dele, em cima
    e à direita, porque embaixo e à esquerda ficam as cadeias de fora da planta."""
    x0, x1 = min(p[0] for p in contorno), max(p[0] for p in contorno)
    y0, y1 = min(p[1] for p in contorno), max(p[1] for p in contorno)
    saida = [pd.Traco("Bloco", "contorno", "linha", (tuple((float(x), float(y)) for x, y in contorno),), fechada=True, elemento_id=dono)]
    saida += _cotas(pd, _cadeia([x0, x1] + [c[0] for c in centros]), y1 + AFASTAMENTO_COTA_MM * k, "horizontal", k, para_fora=1)
    return saida + _cotas(pd, _cadeia([y0, y1] + [c[1] for c in centros]), x1 + (AFASTAMENTO_COTA_MM + TEXTO_NUMERO_MM) * k, "vertical", k, para_fora=1)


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


def _cotas(pd, valores: list[float], linha: float, orientacao: str, k: float, para_fora: int = -1) -> list:
    """A cadeia entre `valores` na `linha` e, com mais de um trecho, a total `ENTRE_COTAS_MM` mais para fora
    (`para_fora` −1: para baixo ou para a esquerda; 1: para cima ou para a direita)."""
    def cota(a, b, pos):
        if orientacao == "horizontal":
            pts = ((a, pos), (b, pos), ((a + b) / 2, pos))
        else:
            pts = ((pos, a), (pos, b), (pos, (a + b) / 2))
        return pd.Traco("Cota", "linha", "cota", (pts,), padrao="linear", orientacao=orientacao)
    saida = [cota(a, b, linha) for a, b in zip(valores, valores[1:])]
    if len(valores) > 2:
        saida.append(cota(valores[0], valores[-1], linha + para_fora * ENTRE_COTAS_MM * k))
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


def config_da_locacao(cfg):
    """D-1603 (Eng. Rodrigo, 10/12/2026 17h22 UTC: «mantenha o contorno do bloco em linha tracejada»): a configuração
    do DXF da planta das estacas com o contorno do bloco numa layer própria («<layer>-TRACEJADO») de linha tracejada
    (o tracejado da face oculta, `planta_dxf.LINHA_VIGA_OCULTA`). O estilo de plotagem só muda a tela; no arquivo, o
    tipo de linha vem da layer. A configuração recebida não muda."""
    from estructo.desenho import config_dwg as cd
    saida = cd.ConfigDwg({o: {p: cd.LayerDwg(c.layer, c.cor, c.tipo_linha, c.espessura_mm, c.nivel_tqs)
                              for p, c in partes.items()} for o, partes in cfg.partes.items()})
    atual = saida.partes.setdefault("Bloco", {}).get("contorno") or cd.LayerDwg(cd.nome_padrao("Bloco", "contorno"))
    saida.partes["Bloco"]["contorno"] = cd.LayerDwg(f"{atual.layer}-TRACEJADO", atual.cor, "DASHED",
                                                     atual.espessura_mm, 0)
    return saida


def so_o_da_locacao(tracos: list) -> list:
    """10/12/2026 (OBRA-7 002, D-1495): a planta de locação das estacas leva só os eixos com as cadeias de cota de
    fora do prédio e as estacas (os pilares saem desde as 17h21 UTC, D-1603); tira as vigas, lajes e pilares (de
    qualquer nível de fundação) e as cotas internas da planta de fôrmas (as que ficam dentro do retângulo dos pilares e
    blocos, estacas incluídas). As cotas de cada estaca (`tracos_das_estacas`) entram depois."""
    xs, ys = [], []
    for t in tracos:
        if t.objeto in ("Pilar", "Bloco") and t.tipo == "linha":
            for anel in t.pontos:
                for x, y in anel:
                    xs.append(x)
                    ys.append(y)
    if not xs:
        return [t for t in tracos if t.objeto not in FORA_DA_LOCACAO]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)

    def de_fora(t) -> bool:
        p1, p2, linha = t.pontos[0][:3]
        horizontal = t.orientacao == "horizontal" or (
            t.orientacao != "vertical" and abs(p2[0] - p1[0]) >= abs(p2[1] - p1[1]))
        return not (y0 <= linha[1] <= y1) if horizontal else not (x0 <= linha[0] <= x1)
    return [t for t in tracos if t.objeto not in FORA_DA_LOCACAO and not (t.tipo == "cota" and not de_fora(t))]


# ---------------------------------------------------------------- tabela «FUNDAÇÃO» (OBRA-7 002, D-1497)
ESCALA_TABELA = 50                      # o desenho da tabela (mm do modelo = mm de papel × 50, como as notas)
TEXTO_TABELA_MM = 2.0
LINHA_TABELA_MM = 4.5                   # altura de cada linha de texto da tabela
COLUNAS_TABELA_MM = (80.0, 26.0, 24.0, 30.0, 30.0)
CABECALHO_TABELA = ("PILAR", "DIÂMETRO", "NÚMERO DE\nESTACAS", "COMPRIMENTO\nUNITÁRIO (m)", "COMPRIMENTO\nTOTAL (m)")
LETRAS_POR_LINHA = 44                   # nomes dos blocos quebrados na largura da 1ª coluna


@dataclass(frozen=True)
class LinhaFundacao:
    blocos: tuple[str, ...]
    diametro: float                     # m
    estacas: int                        # por bloco
    comprimento: float                  # m, de cada estaca

    @property
    def total(self) -> float:
        return len(self.blocos) * self.estacas * self.comprimento


def linhas_da_fundacao(edificio, pavimento, criterios=()) -> list[LinhaFundacao]:
    """As linhas da tabela «FUNDAÇÃO» da entrega (OBRA-7 002): os blocos do `pavimento` e dos outros níveis de fundação
    juntos por diâmetro, número de estacas e comprimento; o diâmetro maior primeiro e, nele, pelo primeiro bloco."""
    from estructo.aplicacoes import estacas_do_modelo as em
    grupos: dict[tuple, list[str]] = {}
    for _pav, b in [(p, b) for p in [pavimento] + outras_fundacoes(edificio, pavimento)
                    for b in sorted([*(getattr(p, "blocos", []) or []), *p.lajes], key=lambda b: _chave_natural(b.nome))
                    if b.estacas]:
        padrao = float(em._valor("estacas_comprimento", criterios, edificio, b.id))
        por_l: dict[tuple, int] = {}
        for e in b.estacas:
            chave = (round(float(e.diametro), 4), round(float(e.comprimento or padrao), 3))
            por_l[chave] = por_l.get(chave, 0) + 1
        for (d, comp), n in por_l.items():
            grupos.setdefault((d, n, comp), []).append(b.nome)
    linhas = [LinhaFundacao(tuple(sorted(nomes, key=_chave_natural)), d, n, comp)
              for (d, n, comp), nomes in grupos.items()]
    return sorted(linhas, key=lambda ln: (-ln.diametro, _chave_natural(ln.blocos[0])))


def _numero(v: float, casas: int) -> str:
    """«4.115,00»: milhar com ponto e decimal com vírgula, como a entrega."""
    return f"{v:,.{casas}f}".replace(",", "#").replace(".", ",").replace("#", ".")


def _quebrar(nomes: tuple[str, ...]) -> list[str]:
    linhas, atual = [], ""
    for i, n in enumerate(nomes):
        pedaco = n + ("," if i < len(nomes) - 1 else "")
        if atual and len(atual) + 1 + len(pedaco) > LETRAS_POR_LINHA:
            linhas.append(atual)
            atual = pedaco
        else:
            atual = f"{atual} {pedaco}".strip()
    return linhas + ([atual] if atual else [])


def dxf_da_tabela(edificio, pavimento, linhas: list[LinhaFundacao]):
    """O desenho (ezdxf, mm do modelo em 1:`ESCALA_TABELA`) da tabela «FUNDAÇÃO», com os totais por diâmetro e a nota
    dos níveis de topo dos blocos. None sem linhas."""
    import ezdxf
    from ezdxf.enums import TextEntityAlignment
    if not linhas:
        return None
    k = float(ESCALA_TABELA)
    h, lh = TEXTO_TABELA_MM * k, LINHA_TABELA_MM * k
    doc = ezdxf.new("R2018")
    msp = doc.modelspace()
    largura = sum(COLUNAS_TABELA_MM) * k
    xs = [0.0]
    for c in COLUNAS_TABELA_MM:
        xs.append(xs[-1] + c * k)

    def texto(s, x, y, centro=True, direita=False):
        t = msp.add_text(s, height=h, dxfattribs={"layer": "TEXTO"})
        t.set_placement((x, y), align=TextEntityAlignment.MIDDLE_RIGHT if direita else
                        TextEntityAlignment.MIDDLE_CENTER if centro else TextEntityAlignment.MIDDLE_LEFT)

    def linha(a, b):
        msp.add_line(a, b, dxfattribs={"layer": "TABELA"})
    y = 0.0
    titulo = "FUNDAÇÃO"
    texto(titulo, 0.0, y + lh / 2, centro=False)
    linha((0.0, y + 0.1 * lh), (len(titulo) * 0.95 * h, y + 0.1 * lh))
    y -= 0.6 * lh
    topo = y
    cab = 2 * lh
    pavs = [pavimento] + outras_fundacoes(edificio, pavimento)
    com_radier = any(lj.estacas for p in pavs for lj in p.lajes)                                           # SE.5b
    com_bloco = any(b.estacas for p in pavs for b in getattr(p, "blocos", []) or [])
    primeira = (CABECALHO_TABELA[0],) if not com_radier else ("PILAR OU RADIER",) if com_bloco else ("RADIER",)
    for i, s in enumerate(primeira + CABECALHO_TABELA[1:]):
        partes = s.split("\n")
        for j, p in enumerate(partes):
            texto(p, (xs[i] + xs[i + 1]) / 2, y - cab / 2 + (len(partes) / 2 - j - 0.5) * lh * 0.8)
    y -= cab
    linha((0.0, y), (largura, y))
    for ln in linhas:
        nomes = _quebrar(ln.blocos)
        alt = lh * len(nomes)
        meio = y - alt / 2
        for j, s in enumerate(nomes):
            texto(s, xs[0] + 1.5 * k, y - lh * (j + 0.5), centro=False)
        valores = (f"{ln.diametro * 1000:g} mm", f"{ln.estacas:02d}", _numero(ln.comprimento, 1), _numero(ln.total, 1))
        for i, s in enumerate(valores, start=1):
            texto(s, (xs[i] + xs[i + 1]) / 2, meio)
        y -= alt
        linha((0.0, y), (largura, y))
    for x in xs:
        linha((x, topo), (x, y))
    linha((0.0, topo), (largura, topo))
    y -= 1.0 * lh
    linha((0.0, y + 0.5 * lh), (largura, y + 0.5 * lh))
    for d in sorted({ln.diametro for ln in linhas}, reverse=True):
        n = sum(len(ln.blocos) * ln.estacas for ln in linhas if ln.diametro == d)
        total = sum(ln.total for ln in linhas if ln.diametro == d)
        texto(f"TOTAL ESTACAS Ø{d * 100:g} = {n} ESTACAS", xs[3] + 6.0 * k, y - lh / 2, direita=True)
        texto(f"TOTAL = {_numero(total, 2)} m", xs[4] - 6.0 * k, y - lh / 2, centro=False)
        y -= lh
    niveis = sorted({p.cota for p in pavs}, reverse=True)
    dono = "DOS BLOCOS" if not com_radier else "DOS BLOCOS E DO RADIER" if com_bloco else "DO RADIER"
    if niveis:
        texto(f"(*) CONSIDERANDO O TOPO {dono} NO NÍVEL " +
              " e ".join(f"{v:+.2f}".replace(".", ",") + "m" for v in niveis) + ".", 0.0, y - lh / 2, centro=False)
    return doc
