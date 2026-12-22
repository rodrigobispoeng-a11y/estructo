"""G.17 (pedido do Eng. Rodrigo, 16/11 e 05/12/2026; PLANEJAMENTO 13.4): cotagem automática das plantas de fôrmas. Sem Qt.

Linhas de cota, de dentro para fora, abaixo da planta (cotas horizontais) e à esquerda dela (verticais), como nas plantas
de fôrmas do TQS (D-1123):
1. faces dos pilares: cadeia entre as faces dos pilares vistos da linha de cota (o da frente esconde o de trás), com o
   eixo de locação entre as faces do pilar que está fora dele (face ao eixo);
2. eixos dos pilares: cadeia entre os eixos de locação, se a planta tem eixos; senão, entre os alinhamentos dos centros
   dos pilares (pilares com o centro na mesma coordenada, a menos de `TOL_ALINHAMENTO`, são um alinhamento);
3. acumulada: do primeiro eixo (ou alinhamento) a cada um dos seguintes, no estilo da cota acumulada (21/11/2026);
4. total: entre os extremos dos pilares e das vigas;
5. aberturas (shafts e furos em laje): largura embaixo e altura à esquerda de cada uma, junto dela;
6. vigas internas (pedido do Eng. Rodrigo, 05/12/2026 17h41 Cuiabá): em cada trecho ortogonal de viga que não está no
   contorno da planta, uma cadeia de través, a 1/4 (trecho em x) ou 1/3 (em y) do trecho: vão livre até a viga paralela anterior, largura da viga e,
   se a seguinte está no contorno, o vão livre até ela. A largura fica presa às faces da viga (pontos a 1/4 ou 1/3 dos
   lados da faixa); a face da vizinha entra pelo ponto na linha da cota (refeito ao cotar de novo; D-1124).

Toda cota é linear e paramétrica (âncoras nos vértices, no centro do pilar ou nas pontas dos eixos; `cotas.
mapa_de_ancoras`): mover um pilar leva as cotas dele. Cada cota tem uma chave estável (`DesenhoPlanta.cota_auto`, feita
das âncoras), que a regeneração usa para preservar o que o usuário fez (G.17c):
- cota automática movida ou editada à mão fica travada (`cota_travada`) e «Cotar automaticamente» não a refaz;
- cota automática apagada fica lembrada no registro da planta (`CotagemPlanta.apagadas`) e não volta;
- cota que deixou de existir no modelo (pilar apagado) sai, a não ser que esteja travada.
A trava e a lembrança entram na mesma diferença do comando do usuário (`completar_diferenca`, chamada pelo `Historico`).
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass

from estructo.desenho import cotagem_cadeias as cc
from estructo.desenho import cotas as ct
from estructo.desenho.cotas import PREFIXO_COTA

# CA.1 (10/12/2026, D-1480..D-1483): as entregas reais e o TQS cotam os 4 lados e por dentro em cadeias corridas pelos
# painéis; as cadeias de través de cada viga interna (G.17d) e os alinhamentos dos centros sem eixos ficam como opção
QUATRO_LADOS = "Quatro lados"
CADEIAS_INTERNAS = "Cadeias internas"
ALINHAMENTOS_SEM_EIXOS = "Alinhamentos sem eixos"
TITULOS_FORA = "Linhas além dos títulos"
ESPECIES = ("Faces dos pilares", "Eixos dos pilares", "Acumulada", "Total", "Aberturas", QUATRO_LADOS,
            CADEIAS_INTERNAS, TITULOS_FORA)
# o padrão do G.17 (05/12/2026, D-1123/D-1124), mantido como opção e nos testes daquela fatia
ESPECIES_G17 = ("Faces dos pilares", "Eixos dos pilares", "Acumulada", "Total", "Aberturas", "Vigas internas",
                ALINHAMENTOS_SEM_EIXOS)
TODAS_AS_ESPECIES = (*ESPECIES[:5], "Vigas internas", ALINHAMENTOS_SEM_EIXOS, *ESPECIES[5:])
TOL_ORTOGONAL = 1e-3          # m: trecho de viga com as pontas a menos disso na mesma coordenada é ortogonal
TOL_ALINHAMENTO = 0.02          # m: centros de pilar a menos disso estão no mesmo alinhamento (hipótese D-1123)
TOL_COORDENADA = 1e-4           # m: faces na mesma coordenada viram uma só
AFASTAMENTO_ABERTURA_MM = 4.0   # mm de papel da abertura até a linha de cota dela
# D-1470 (10/12/2026, OBRA-1 × entrega real): sem eixos de locação, alinhamentos de centros a menos disso (mm de papel)
# do anterior entram no mesmo elo (passos de 3 a 16 cm em 1:50 saíam com os números sobrepostos)
PASSO_MINIMO_ALINHAMENTO_MM = 3.5
DESCRICAO = "Cotar automaticamente"
CAMPOS_DA_TRAVA = ("pontos", "texto", "orientacao", "ancoras", "modo_cota")

Ponto = tuple[float, float]
_VERTICE = re.compile(r"n\d+(f\d+)?v\d+")


@dataclass(frozen=True)
class CotaAuto:
    chave: str
    pontos: tuple[Ponto, Ponto, Ponto]      # medido 1, medido 2, posição da linha
    orientacao: str                         # "horizontal" (mede em x) ou "vertical" (mede em y)
    ancoras: tuple[str, str]
    acumulada: bool = False
    cadeia: str = ""
    deslocamento: float = 0.0               # texto deslocado ao longo da linha, m do modelo (CA.1, D-1486)


# --- geração ---------------------------------------------------------------------------------------------------------
def _pilares(figuras) -> list[tuple[str, tuple[Ponto, ...]]]:
    return [(f.elemento_id, f.contornos[0]) for f in figuras if f.tipo == "Pilar" and f.camada == "ativo" and f.contornos]


def _caixa(figuras) -> tuple[float, float, float, float] | None:
    xs, ys = [], []
    for f in figuras:
        if f.tipo in ("Pilar", "Viga", "Laje") and f.camada == "ativo":
            for anel in f.contornos:
                xs += [q[0] for q in anel]
                ys += [q[1] for q in anel]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def _chave(especie: str, ori: str, a: str, b: str) -> str:
    return f"{especie}|{ori}|{a}|{b}"


def _solta(q) -> str:
    """Parte da chave de um ponto sem âncora (a posição, em mm)."""
    return f"@{round(q[0] * 1000)},{round(q[1] * 1000)}"


def _cadeia(pontos: list[tuple[float, str, Ponto]]) -> list[tuple[str, Ponto, str, Ponto]]:
    """Elos entre coordenadas vizinhas distintas (pontos: (coordenada, âncora, ponto), já ordenados)."""
    unicos = []
    for c, a, q in pontos:
        if not unicos or c - unicos[-1][0] > TOL_COORDENADA:
            unicos.append((c, a, q))
    return [(a1, q1, a2, q2) for (_c1, a1, q1), (_c2, a2, q2) in zip(unicos, unicos[1:])]


def _da_fileira_de_fora(pilares, k: int, outro: int):
    """Os pilares vistos da linha de cota (abaixo ou à esquerda da planta, D-1123): do mais perto ao mais longe, entra o
    pilar cuja faixa na direção k não encosta na de um pilar já escolhido (o da frente esconde o de trás)."""
    ordem = sorted(pilares, key=lambda t: min(q[outro] for q in t[1]))
    faixas, saida = [], []
    for ident, anel in ordem:
        a, b = min(q[k] for q in anel), max(q[k] for q in anel)
        if any(a < d - TOL_COORDENADA and b > c + TOL_COORDENADA for c, d in faixas):
            continue
        faixas.append((a, b))
        saida.append((ident, anel))
    return saida


def _espacados(refs, passo: float):
    """Os alinhamentos (ordenados) a pelo menos `passo` (m) do último mantido (D-1470)."""
    saida = []
    for r in refs:
        if not saida or r[0] - saida[-1][0] >= passo - TOL_COORDENADA:
            saida.append(r)
    return saida


def _acumulada_legivel(refs, metros_por_mm: float):
    """Os pontos da cota acumulada (sem a origem) cujo texto, posto à direita da seta (`cotas._cota_acumulada`), não
    encosta no texto do ponto anterior mantido (D-1470, OBRA-1: números sobrepostos na cadeia acumulada). Texto em cm
    na altura padrão das cotas de fôrma, largura estimada com 60 % de margem (na folha o texto se afasta das linhas
    e anda até meia largura) e a folga do afastamento de cada lado."""
    from estructo.desenho.cotas import _FORMA, largura_do_texto_mm
    saida, fim = [], refs[0][0]
    for r in refs[1:]:
        if r[0] - fim >= -TOL_COORDENADA:
            saida.append(r)
            texto = f"{round((r[0] - refs[0][0]) * 100, 1):g}".replace(".", ",")
            fim = r[0] + (1.6 * largura_do_texto_mm(texto, _FORMA.texto_mm) + 2 * _FORMA.afastamento_texto_mm) * metros_por_mm
    return saida


def _alinhamentos(itens):
    """Agrupa (coordenada, ...) ordenando pela coordenada: vizinhos a menos de `TOL_ALINHAMENTO` ficam juntos."""
    grupos: list[list] = []
    for t in sorted(itens, key=lambda t: t[0]):
        if grupos and t[0] - grupos[-1][-1][0] <= TOL_ALINHAMENTO:
            grupos[-1].append(t)
        else:
            grupos.append([t])
    return grupos


def cotas_da_planta(edificio, pavimento, metros_por_mm: float, especies=ESPECIES, afastamento_mm: float = 12.0,
                    passo_mm: float = 7.0, figuras=None, parametros=None) -> list[CotaAuto]:
    """As cotas automáticas da planta, na escala 1:N (`metros_por_mm` = N/1000)."""
    from estructo.modelo.elementos import eixo_visivel, orientacao_do_eixo
    if figuras is None:
        from estructo.planta import figuras_da_planta
        figuras = figuras_da_planta(edificio, pavimento.id)
    mapa = ct.mapa_de_ancoras(edificio, pavimento, figuras)
    # D-1484: degrau mínimo e profundidades da envoltória (critérios formas_cotagem_degrau/profundidade*)
    par = {k: float(v) for k, v in (parametros or {}).items() if k in ("degrau", "profundidade", "profundidade_pontas")}
    caixa = _caixa(figuras)
    if caixa is None:
        return []
    pilares = _pilares(figuras)
    saida: list[CotaAuto] = []
    eixos = [x for x in getattr(edificio, "eixos", None) or () if len(x.pontos) == 2 and eixo_visivel(x, pavimento.id)]
    trechos = _trechos(mapa)
    titulos = [f.posicao_rotulo for f in figuras if f.tipo in ("Laje", "Pilar") and f.camada == "ativo"]
    sol = cc.solidos(figuras)
    envolt = cc.com_bordas(sol, figuras)
    caixas = cc.caixas_de_texto(figuras, metros_por_mm)
    ocupadas = list(caixas)          # D-1486: títulos e textos de cota já postos, para deslocar os números das internas
    for ori, k, outro in (("horizontal", 0, 1), ("vertical", 1, 0)):
        base = caixa[outro]                          # y mínimo (cotas horizontais) ou x mínimo (verticais)
        if TITULOS_FORA in especies:                 # R6 (D-1482): a 1ª linha passa além dos títulos de fora
            base = cc.extremo_dos_titulos(caixas, -1, outro, base)
        linhas: list[tuple[str, list[tuple[str, Ponto, str, Ponto]], bool]] = []

        # eixos de locação na direção (os verticais medem em x) ou, sem eles, os alinhamentos dos centros dos pilares
        ori_eixo = "Vertical" if k == 0 else "Horizontal"
        alinhados = sorted((x for x in eixos if orientacao_do_eixo(x) == ori_eixo), key=lambda x: x.pontos[0][k])
        de_eixos = len(alinhados) >= 2
        if de_eixos:
            refs = []
            for x in alinhados:
                j = 0 if x.pontos[0][outro] <= x.pontos[1][outro] else 1      # a ponta do lado da linha de cota
                refs.append((x.pontos[j][k], f"{x.id}|n2x{j}", tuple(x.pontos[j])))
        else:
            centros = []
            for ident, anel in pilares:
                chave = f"{ident}|n{len(anel)}c"
                if chave in mapa:
                    centros.append((mapa[chave][k], chave, mapa[chave]))
            # um por alinhamento: o mais perto da linha de cota
            refs = [min(g, key=lambda t: t[2][outro]) for g in _alinhamentos(centros)]
            refs = _espacados(refs, PASSO_MINIMO_ALINHAMENTO_MM * metros_por_mm)
        if "Faces dos pilares" in especies and pilares:
            # R2 (CA.1, D-1480): os pilares vistos da linha de cota, com as vigas e muros tapando o que está atrás
            # delas, e os degraus do contorno; no pilar fora do eixo de locação, o eixo também (a cota da face ao
            # eixo, que loca o pilar excêntrico, D-1123)
            faces = [(p.c, 0, p.ancora, p.ponto) for p in cc.envoltoria(envolt, k, outro, -1, mapa, **par)]
            for ident, anel in pilares:
                n = len(anel)
                centro = mapa.get(f"{ident}|n{n}c")
                a, b = min(q[k] for q in anel), max(q[k] for q in anel)
                if not de_eixos or centro is None or not any(abs(c - a) <= TOL_COORDENADA for c, *_r in faces):
                    continue
                e = min(refs, key=lambda r: abs(r[0] - centro[k]))
                perto = a - TOL_ALINHAMENTO <= e[0] <= b + TOL_ALINHAMENTO
                # o eixo a menos de 5 cm de uma face do pilar daria um trecho miúdo («4,7»): a face já loca o pilar
                if perto and abs(e[0] - centro[k]) > TOL_ALINHAMENTO \
                        and min(abs(e[0] - a), abs(e[0] - b)) >= cc.TRECHO_EIXO_MINIMO:
                    faces.append((e[0], 1, e[1], e[2]))
            faces.sort(key=lambda t: (t[0], t[1]))
            linhas.append(("faces", _cadeia([(c, a, q) for c, _o, a, q in faces]), False))

        if len(refs) >= 2 and (de_eixos or ALINHAMENTOS_SEM_EIXOS in especies):
            # R5 (CA.1, D-1481): sem eixos de locação, as entregas não cotam os centros dos pilares
            if "Eixos dos pilares" in especies:
                linhas.append(("eixos", [(a1, q1, a2, q2) for (_c1, a1, q1), (_c2, a2, q2) in zip(refs, refs[1:])],
                               False))
            if "Acumulada" in especies:
                linhas.append(("acumulada", [(refs[0][1], refs[0][2], a, q)
                                             for _c, a, q in _acumulada_legivel(refs, metros_por_mm)], True))

        if "Total" in especies:
            # R4 (CA.1, D-1484): de ponta a ponta da cadeia externa do lado (o que se vê dele, até a profundidade
            # máxima), como o TQS (OBRA-1 010: 809 à esquerda, 1199 à direita, não a altura toda da planta)
            pts = cc.envoltoria(envolt, k, outro, -1, mapa, **par)
            if len(pts) >= 2 and pts[-1].c - pts[0].c > TOL_COORDENADA:
                linhas.append(("total", [(pts[0].ancora, pts[0].ponto, pts[-1].ancora, pts[-1].ponto)], False))

        nivel = 0
        for especie, elos, acum in linhas:
            if not elos:
                continue
            pos = base - (afastamento_mm + nivel * passo_mm) * metros_por_mm
            nivel += 1
            for a1, q1, a2, q2 in elos:
                meio = (q1[k] + q2[k]) / 2
                linha = (meio, pos) if k == 0 else (pos, meio)
                saida.append(CotaAuto(_chave(especie, ori, a1 or _solta(q1), a2 or _solta(q2)),
                                      (tuple(q1), tuple(q2), linha), ori, (a1, a2),
                                      acum, "" if acum else f"auto|{especie}|{ori}"))

        if QUATRO_LADOS in especies:
            # R1/R4 (CA.1, D-1480): do lado oposto (em cima e à direita) as faces vistas de lá e a total, como nas
            # entregas e no TQS
            topo = caixa[outro + 2]
            if TITULOS_FORA in especies:
                topo = cc.extremo_dos_titulos(caixas, +1, outro, topo)
            opostas = []
            if "Faces dos pilares" in especies and pilares:
                pts = cc.envoltoria(envolt, k, outro, +1, mapa, **par)
                opostas.append(("faces_oposto", _cadeia([(p.c, p.ancora, p.ponto) for p in pts])))
            if "Total" in especies:
                pts = cc.envoltoria(envolt, k, outro, +1, mapa, **par)
                if len(pts) >= 2 and pts[-1].c - pts[0].c > TOL_COORDENADA:
                    opostas.append(("total_oposto", [(pts[0].ancora, pts[0].ponto, pts[-1].ancora, pts[-1].ponto)]))
            nivel = 0
            for especie, elos in opostas:
                if not elos:
                    continue
                pos = topo + (afastamento_mm + nivel * passo_mm) * metros_por_mm
                nivel += 1
                for a1, q1, a2, q2 in elos:
                    meio = (q1[k] + q2[k]) / 2
                    linha = (meio, pos) if k == 0 else (pos, meio)
                    saida.append(CotaAuto(_chave(especie, ori, a1 or _solta(q1), a2 or _solta(q2)),
                                          (tuple(q1), tuple(q2), linha), ori, (a1, a2), False,
                                          f"auto|{especie}|{ori}"))

        if CADEIAS_INTERNAS in especies:
            # R7 (CA.1, D-1483): cadeias corridas pelos painéis, largura dos sólidos cortados e vãos livres
            internas = cc.cadeias_internas(sol, figuras, k, outro, metros_por_mm, caixas)
            caixas += cc.caixas_das_cotas(internas, k, metros_por_mm)     # as da outra direção desviam dos textos
            # R8 (D-1485): todo pilar localizado nas duas direções
            medidos = {q[k] for c in saida if c.orientacao == ori for q in c.pontos[:2]}
            medidos.update(v for _p, cr in internas for cs in cr for v in cs)
            ja = [(c.pontos[2][outro], *sorted((c.pontos[0][k], c.pontos[1][k]))) for c in saida if c.orientacao == ori]
            ja += [(p_, cs[0], cs[-1]) for p_, cr in internas for cs in cr]
            dos_pilares = cc.cadeias_dos_pilares(sol, figuras, k, outro, metros_por_mm, medidos, caixas, ja)
            caixas += cc.caixas_das_cotas(dos_pilares, k, metros_por_mm)
            for n, (pos, corridas) in enumerate([*internas, *dos_pilares]):
                for j, cs in enumerate(corridas):
                    cadeia = f"auto|interna|{ori}|{round(pos, 3)}|{j}" if n < len(internas) else \
                        f"auto|pilar|{ori}|{round(pos, 3)}|{cs[0]:.3f}"
                    for c1, c2 in zip(cs, cs[1:]):
                        if c2 - c1 < cc.MEDIDA_MINIMA:
                            continue
                        q1 = (c1, pos) if k == 0 else (pos, c1)
                        q2 = (c2, pos) if k == 0 else (pos, c2)
                        meio = (c1 + c2) / 2
                        linha = (meio, pos) if k == 0 else (pos, meio)
                        saida.append(CotaAuto(f"interna|{ori}|{_solta(q1)}|{_solta(q2)}", (q1, q2, linha), ori,
                                              ("", ""), False, cadeia))

        if "Aberturas" in especies:
            vazios = [(ab.contorno, f"{ab.id}|n{len(ab.contorno)}a{{}}")
                      for ab in getattr(pavimento, "aberturas", None) or ()]
            vazios += [(furo, f"{laje.id}|n{len(furo)}h{j}v{{}}") for laje in pavimento.lajes
                       for j, furo in enumerate(getattr(laje, "furos", None) or ())]
            vz = []
            for contorno, molde in vazios:             # shafts, furos em laje e furos do contorno das lajes
                if len(contorno) < 3:
                    continue
                vz += _cotas_do_vazio(contorno, molde, trechos, ori, k, outro, metros_por_mm, titulos)
            saida += _juntar_aberturas(vz, k)

    if CADEIAS_INTERNAS in especies:
        saida = _numeros_livres(saida, metros_por_mm, ocupadas)

    if "Vigas internas" in especies:
        vazios_planta = [[(float(x), float(y)) for x, y in c] for c in
                         [*(ab.contorno for ab in getattr(pavimento, "aberturas", None) or ()),
                          *(f for laje in pavimento.lajes for f in getattr(laje, "furos", None) or ())] if len(c) >= 3]
        saida += _vigas_internas(mapa, trechos, pilares, metros_por_mm, vazios_planta, titulos)
    return saida


def _numeros_livres(saida, metros_por_mm, ocupadas):
    """D-1486 (CA.1): o número das cotas internas e das dos pilares que cairia sobre um título, sobre outro número ou
    sobre a linha de uma cota interna da outra direção anda ao longo da linha (`cotagem_cadeias.deslocamento_livre`)."""
    from dataclasses import replace
    from shapely.geometry import LineString
    m = metros_por_mm
    internas = [i for i, c in enumerate(saida) if c.cadeia.startswith(("auto|interna|", "auto|pilar|"))
                or c.chave.startswith("abertura|")]
    linhas = {"horizontal": [], "vertical": []}
    for i in internas:
        c = saida[i]
        linhas[c.orientacao].append(LineString([(c.pontos[0][0], c.pontos[2][1]), (c.pontos[1][0], c.pontos[2][1])]
                                               if c.orientacao == "horizontal" else
                                               [(c.pontos[2][0], c.pontos[0][1]), (c.pontos[2][0], c.pontos[1][1])])
                                    .buffer(0.3 * m))
    saida = list(saida)

    def folga(i):                                      # os números sem lugar para andar entram primeiro
        c = saida[i]
        k = 0 if c.orientacao == "horizontal" else 1
        v = abs(c.pontos[1][k] - c.pontos[0][k])
        return v - ct.largura_do_texto_mm(f"{round(v * 100, 1):g}", cc.ALTURA_COTA_MM) * m
    for i in sorted(internas, key=folga):
        c = saida[i]
        k = 0 if c.orientacao == "horizontal" else 1
        c1, c2 = sorted((c.pontos[0][k], c.pontos[1][k]))
        pos = c.pontos[2][1 - k]
        outra = linhas["vertical" if k == 0 else "horizontal"]
        desl = cc.deslocamento_livre(c1, c2, pos, k, m, ocupadas, outra)   # a caixa escolhida entra em ocupadas
        if desl:
            saida[i] = replace(c, deslocamento=desl)
    return saida


def _juntar_aberturas(cotas, k: int) -> list[CotaAuto]:
    """D-1487 (CA.1): vazios lado a lado na mesma linha de cota (shafts gêmeos, laje lisa sem viga entre eles) davam
    cadeias sobrepostas, da mesma viga a cada vazio, com os números um sobre o outro (OBRA-7, Tipo: «1644,7» sobre
    «1597,7»). Como nas entregas, vira uma cadeia só: face da viga → vazio 1 → vazio 2 → face da viga."""
    grupos: list[list[CotaAuto]] = []
    for c in cotas:
        pos = c.pontos[2][1 - k]
        a, b = sorted((c.pontos[0][k], c.pontos[1][k]))
        g = next((g for g in grupos if abs(g[0].pontos[2][1 - k] - pos) <= TOL_COORDENADA
                  and any(min(x.pontos[0][k], x.pontos[1][k]) < b - TOL_COORDENADA
                          and a + TOL_COORDENADA < max(x.pontos[0][k], x.pontos[1][k]) for x in g)), None)
        if g is None:
            grupos.append([c])
        else:
            g.append(c)
    # grupos que só se encostam depois de crescer
    mudou = True
    while mudou:
        mudou = False
        for i in range(len(grupos)):
            for j in range(i + 1, len(grupos)):
                gi, gj = grupos[i], grupos[j]
                if abs(gi[0].pontos[2][1 - k] - gj[0].pontos[2][1 - k]) > TOL_COORDENADA:
                    continue
                ai = (min(min(x.pontos[0][k], x.pontos[1][k]) for x in gi), max(max(x.pontos[0][k], x.pontos[1][k]) for x in gi))
                aj = (min(min(x.pontos[0][k], x.pontos[1][k]) for x in gj), max(max(x.pontos[0][k], x.pontos[1][k]) for x in gj))
                if ai[0] < aj[1] - TOL_COORDENADA and aj[0] < ai[1] - TOL_COORDENADA:
                    gi += gj
                    del grupos[j]
                    mudou = True
                    break
            if mudou:
                break
    saida = []
    for g in grupos:
        bases = {x.cadeia or x.chave for x in g}
        if len(bases) < 2:
            saida += g
            continue
        pontos: dict[float, tuple[str, Ponto]] = {}
        for x in g:
            for anc, q in zip(x.ancoras, x.pontos[:2]):
                ch = round(q[k], 4)
                if ch not in pontos or (anc and not pontos[ch][0]):     # o vértice do vazio manda sobre a viga
                    pontos[ch] = (anc, tuple(q))
        ordem = sorted(pontos)
        ordem = [c for i, c in enumerate(ordem) if i == 0 or c - ordem[i - 1] >= cc.MEDIDA_MINIMA]
        cadeia = "auto|abertura|" + min(bases).removeprefix("auto|abertura|") + "|junta"
        pos = g[0].pontos[2][1 - k]
        for c1, c2 in zip(ordem, ordem[1:]):
            (b1, q1), (b2, q2) = pontos[c1], pontos[c2]
            meio = (c1 + c2) / 2
            linha = (meio, pos) if k == 0 else (pos, meio)
            saida.append(CotaAuto(f"abertura|{g[0].orientacao}|{b1 or round(c1, 3)}|{b2 or round(c2, 3)}",
                                  (q1, q2, linha), g[0].orientacao, (b1, b2), cadeia=cadeia))
    return saida


def _cotas_do_vazio(contorno, molde, trechos, ori, k, outro, metros_por_mm, titulos=()) -> list[CotaAuto]:
    """Pedido do Eng. Rodrigo (05/12/2026 17h46 Cuiabá, croqui no SH1): o furo cotado em relação às vigas. Cadeia a 4 mm
    de papel acima do vazio (cotas horizontais) ou à direita dele (verticais): face da viga → borda do furo, largura do
    furo, borda do furo → face da viga; se ali há título de laje ou de pilar, abaixo ou à esquerda. Sem viga de um lado (ou trecho inclinado), esse elo não entra. As bordas do furo
    ficam presas aos vértices; a face da viga entra pelo ponto na linha da cota (refeito ao cotar de novo, D-1124)."""
    pts = [(float(x), float(y)) for x, y in contorno]
    c_min, c_max = min(q[k] for q in pts), max(q[k] for q in pts)
    folga = AFASTAMENTO_ABERTURA_MM * metros_por_mm
    lado = max(q[outro] for q in pts) + folga
    if any(_na_caixa_do_titulo(p, outro, k, lado, c_min, c_max, metros_por_mm) for p in titulos):
        lado = min(q[outro] for q in pts) - folga
    sinal = 1 if lado > min(q[outro] for q in pts) else -1         # o vértice do lado da linha
    i1 = max((i for i, q in enumerate(pts) if abs(q[k] - c_min) <= TOL_COORDENADA), key=lambda i: sinal * pts[i][outro])
    i2 = max((i for i, q in enumerate(pts) if abs(q[k] - c_max) <= TOL_COORDENADA), key=lambda i: sinal * pts[i][outro])

    def ponto(c):
        return (c, lado) if k == 0 else (lado, c)
    a1, a2 = molde.format(i1), molde.format(i2)
    base = f"abertura|{ori}|{a1}|{a2}"
    elos = [(a1, pts[i1], a2, pts[i2], base)]
    # vigas que correm na direção `outro` e passam pela linha da cota: a de antes e a de depois do vazio
    paralelas = [t for t in trechos if t[2] == outro and t[4] < lado < t[5]]
    antes = max((t for t in paralelas if t[7] <= c_min + TOL_COORDENADA), key=lambda t: t[7], default=None)
    depois = min((t for t in paralelas if t[6] >= c_max - TOL_COORDENADA), key=lambda t: t[6], default=None)
    if antes is not None and c_min - antes[7] > TOL_COORDENADA:
        elos.insert(0, ("", ponto(antes[7]), a1, pts[i1], f"{base}|viga|{antes[0]}"))
    if depois is not None and depois[6] - c_max > TOL_COORDENADA:
        elos.append((a2, pts[i2], "", ponto(depois[6]), f"{base}|{depois[0]}|viga"))
    saida = []
    for b1, q1, b2, q2, chave in elos:
        meio = (q1[k] + q2[k]) / 2
        saida.append(CotaAuto(chave, (tuple(q1), tuple(q2), ponto(meio)), ori, (b1, b2),
                              cadeia=f"auto|abertura|{base}" if len(elos) > 1 else ""))
    return saida


def _pilares_ao_longo(prefixo, k, outro, ini, fim, f0, f1, pilares, metros_por_mm) -> list[CotaAuto]:
    """Pedido do Eng. Rodrigo (05/12/2026 17h47 Cuiabá, croqui da V6): ao lado da viga interna, a cadeia de face a face
    dos pilares que ela atravessa, da face interna do primeiro à face interna do último (vãos livres entre pilares e a
    dimensão dos pilares do meio, na direção da viga). Linha a 4 mm de papel do pilar mais largo, acima da viga em x e à
    esquerda da viga em y (longe do título do pilar, embaixo à direita); pontos presos aos vértices dos pilares."""
    acima = k == 0           # viga em x: cadeia acima (o título do pilar fica embaixo, à direita); em y: à esquerda
    faces, menor, maior = [], f0, f1
    for ident, anel in pilares:
        a, b = min(q[outro] for q in anel), max(q[outro] for q in anel)
        c0, c1 = min(q[k] for q in anel), max(q[k] for q in anel)
        if b < f0 - TOL_COORDENADA or a > f1 + TOL_COORDENADA or c1 < ini - TOL_COORDENADA or c0 > fim + TOL_COORDENADA:
            continue                                          # o pilar não está na faixa da viga
        menor, maior = min(menor, a), max(maior, b)
        n = len(anel)
        for alvo in (min, max):
            c = alvo(q[k] for q in anel)
            i = min((i for i, q in enumerate(anel) if abs(q[k] - c) <= TOL_COORDENADA),
                    key=lambda i: -anel[i][outro] if acima else anel[i][outro])
            faces.append((c, f"{ident}|n{n}v{i}", tuple(anel[i])))
    if len({f[1].split("|")[0] for f in faces}) < 2:
        return []
    faces.sort(key=lambda t: t[0])
    faces = faces[1:-1]                    # como no croqui: da face interna do 1º pilar à face interna do último
    folga = AFASTAMENTO_ABERTURA_MM * metros_por_mm               # fora do pilar mais largo
    lado = maior + folga if acima else menor - folga
    ori = "vertical" if k == 1 else "horizontal"
    saida = []
    for a1, q1, a2, q2 in _cadeia(faces):
        meio = (q1[k] + q2[k]) / 2
        linha = (meio, lado) if k == 0 else (lado, meio)
        saida.append(CotaAuto(f"viga|{ori}|{prefixo}|pilares|{a1}|{a2}", (q1, q2, linha), ori, (a1, a2),
                              cadeia=f"auto|viga-pilares|{prefixo}"))
    return saida


def _posicao_de_traves(ini, fim, k, outro, de, ate, metros_por_mm, vazios, titulos, paralelas=()) -> float | None:
    """Onde passa a cadeia de través da viga interna (D-1124): o ponto dos lados da faixa mais perto de 1/4 (viga em x) ou
    de 1/3 (viga em y) que não cai sobre um furo (nem sobre a cadeia dele, 12 mm de papel) nem sobre o título de uma
    laje ou de um pilar do caminho (caixa de ±22 mm em x e de −18 a +7 mm em y em volta do ponto do título), nem junto de
    uma viga paralela à cadeia (14 mm de papel das faces, onde fica a cadeia dos pilares dela)."""
    m = metros_por_mm
    alvo = 0.25 if k == 0 else 1 / 3
    lo, hi = min(de, ate), max(de, ate)
    for t in sorted(ct.FRACOES_LADO, key=lambda t: (abs(t - alvo), t)):
        if not 0.1 <= t <= 0.9:
            continue
        pos = ini + (fim - ini) * t
        if any(min(q[k] for q in v) - 12 * m < pos < max(q[k] for q in v) + 12 * m for v in vazios):
            continue
        if any(_na_caixa_do_titulo(p, k, outro, pos, lo, hi, m) for p in titulos):
            continue
        if any(a - 14 * m < pos < b + 14 * m for a, b in paralelas):
            continue
        return pos
    return None


def _na_caixa_do_titulo(p, k, outro, pos, lo, hi, m) -> bool:
    caixa = {0: (p[0] - 22 * m, p[0] + 22 * m), 1: (p[1] - 18 * m, p[1] + 7 * m)}
    a, b = caixa[k]
    c, d = caixa[outro]
    return a < pos < b and d > lo and c < hi


def _no_lado(mapa, prefixo: str, lado: int, k: int, pos: float) -> str:
    """A âncora do ponto do lado `lado` da faixa (`cotas.FRACOES_LADO`) que está na coordenada `pos`."""
    for j in range(1, len(ct.FRACOES_LADO) + 1):
        chave = f"{prefixo}s{lado}_{j}"
        if chave in mapa and abs(mapa[chave][k] - pos) <= TOL_ORTOGONAL:
            return chave
    return ""


def _vizinhas(trechos, ident, k, pos, f0, f1):
    """(anterior, seguinte): os trechos paralelos que passam pela posição `pos` logo antes de f0 e logo depois de f1."""
    paralelas = [t for t in trechos if t[2] == k and t[0] != ident and t[4] < pos < t[5]]
    antes = max((t for t in paralelas if t[7] <= f0 + TOL_ORTOGONAL), key=lambda t: t[7], default=None)
    depois = min((t for t in paralelas if t[6] >= f1 - TOL_ORTOGONAL), key=lambda t: t[6], default=None)
    return antes, depois


def _trechos(mapa) -> list[tuple]:
    """Trechos de viga com a faixa de 4 lados e eixo paralelo a x ou a y (vigas internas e furos)."""
    trechos = []          # (viga_id, prefixo da âncora, k ao longo, outro (de través), ini, fim, face_min, face_max, âncoras)
    for chave in mapa:
        ident, resto = chave.split("|", 1)
        if not resto.endswith("m0") or "f" not in resto:
            continue
        prefixo = chave[:-2]                                    # "<id>|n<N>f<i>"
        vs = [mapa.get(f"{prefixo}v{k}") for k in range(4)]
        if any(v is None for v in vs) or f"{prefixo}v4" in mapa:
            continue
        n_vig, i_tr = resto.split("f", 1)[0], int(resto.split("f", 1)[1][:-2])
        e0, e1 = mapa.get(f"{ident}|{n_vig}e{i_tr}"), mapa.get(f"{ident}|{n_vig}e{i_tr + 1}")
        if e0 is None or e1 is None:
            continue
        direcoes = [(0, 1)] if abs(e1[1] - e0[1]) <= TOL_ORTOGONAL else [(1, 0)] if abs(e1[0] - e0[0]) <= TOL_ORTOGONAL \
            else []
        for k, outro in direcoes:                               # k: direção do trecho
            faces = sorted({round(v[outro], 6) for v in vs})
            if len(faces) != 2:
                continue
            ms = {j: mapa[f"{prefixo}m{j}"] for j in range(4)}
            lados = [j for j, m in ms.items() if min(abs(m[outro] - f) for f in faces) <= TOL_ORTOGONAL
                     and abs(ms[j][outro] - ms[(j + 2) % 4][outro]) > TOL_ORTOGONAL]
            if len(lados) != 2:
                continue
            j_min = min(lados, key=lambda j: ms[j][outro])
            j_max = max(lados, key=lambda j: ms[j][outro])
            ini, fim = min(v[k] for v in vs), max(v[k] for v in vs)
            trechos.append((ident, prefixo, k, outro, ini, fim, faces[0], faces[1], (j_min, j_max), ms))
    return trechos


def _vigas_internas(mapa, trechos, pilares=(), metros_por_mm: float = 0.05, vazios=(), titulos=()) -> list[CotaAuto]:
    """Item 6 da docstring do módulo."""
    saida = []
    for ident, prefixo, k, outro, ini, fim, f0, f1, (j_min, j_max), ms in trechos:
        # perto de 1/4 (trecho em x) ou de 1/3 (em y), fora de furos e de títulos de laje (D-1124); a faixa de través
        # para conferir os títulos vem das vizinhas no meio do trecho
        prov = _vizinhas(trechos, ident, k, (ini + fim) / 2, f0, f1)
        de = prov[0][7] if prov[0] is not None else f0
        ate = prov[1][6] if prov[1] is not None else f1
        atravessadas = [(t[6], t[7]) for t in trechos if t[2] == outro]     # vigas na direção da cadeia
        pos = _posicao_de_traves(ini, fim, k, outro, de, ate, metros_por_mm, vazios, titulos, atravessadas)
        if pos is None:
            continue
        antes, depois = _vizinhas(trechos, ident, k, pos, f0, f1)
        if antes is None or depois is None:
            continue                                            # viga do contorno: as cotas de fora já dão
        borda = None in _vizinhas(trechos, depois[0], k, pos, depois[6], depois[7])[1:]
        ori = "horizontal" if outro == 0 else "vertical"

        def ponto(c):
            return (c, pos) if outro == 0 else (pos, c)
        a_min, a_max = _no_lado(mapa, prefixo, j_min, k, pos), _no_lado(mapa, prefixo, j_max, k, pos)
        if not a_min or not a_max:
            continue
        q_min, q_max = mapa[a_min], mapa[a_max]
        elos = [("", ponto(antes[7]), a_min, q_min, f"vao|{antes[0]}"), (a_min, q_min, a_max, q_max, "largura")]
        if borda:
            elos.append((a_max, q_max, "", ponto(depois[6]), f"vao|{depois[0]}"))
        for a1, q1, a2, q2, nome in elos:
            meio = (q1[outro] + q2[outro]) / 2
            saida.append(CotaAuto(f"viga|{ori}|{prefixo}|{nome}",
                                  (tuple(q1), tuple(q2), ponto(meio)), ori, (a1, a2),
                                  cadeia=f"auto|viga|{prefixo}"))
        saida += _pilares_ao_longo(prefixo, k, outro, ini, fim, f0, f1, pilares, metros_por_mm)
    return saida


# --- comando ---------------------------------------------------------------------------------------------------------
def _desenho(c: CotaAuto, nome: str):
    from estructo.modelo.elementos import DesenhoPlanta
    extra = {"modo_cota": "acumulada"} if c.acumulada else {"cadeia": c.cadeia}
    return DesenhoPlanta("Cota linear", nome, pontos=list(c.pontos), estilo="planta", orientacao=c.orientacao,
                         ancoras=list(c.ancoras), cota_auto=c.chave, deslocamento_texto=c.deslocamento, **extra)


def registro_da_planta(edificio, pavimento_id: str):
    return next((c for c in getattr(edificio, "cotagens", None) or () if c.pavimento_id == pavimento_id), None)


def cotar(edificio, pavimento_ids, metros_por_mm: float, especies=ESPECIES, afastamento_mm: float = 12.0,
          passo_mm: float = 7.0, parametros=None):
    """«cotar_automaticamente»: (re)faz as cotas automáticas das plantas. Mantém as travadas, não devolve as apagadas,
    tira as que o modelo não tem mais; as que mudaram de lugar saem e entram de novo (a chave é a mesma). Um Ctrl+Z
    desfaz o comando inteiro."""
    from estructo.modelo.comandos import ComandoRecusado, Diferenca, Entrada
    from estructo.modelo.elementos import CotagemPlanta
    criados, apagados = [], []
    for pav_id in pavimento_ids:
        pav = next((p for p in edificio.pavimentos if p.id == pav_id), None)
        if pav is None:
            raise ComandoRecusado("planta inexistente")
        reg = registro_da_planta(edificio, pav.id)
        if reg is None:
            reg = CotagemPlanta(pavimento_id=pav.id)
            criados.append(Entrada(reg.id, "CotagemPlanta", "", len(edificio.cotagens) + sum(
                1 for e in criados if e.tipo == "CotagemPlanta"), reg))
        lembradas = set(reg.apagadas)
        existentes = {d.cota_auto: d for d in pav.desenhos if d.cota_auto}
        desejadas = {c.chave: c for c in cotas_da_planta(edificio, pav, metros_por_mm, especies, afastamento_mm,
                                                         passo_mm, parametros=parametros)}
        sair = []
        for chave, d in existentes.items():
            if d.cota_travada:
                continue
            c = desejadas.get(chave)
            if c is None or [tuple(q) for q in d.pontos] != list(c.pontos) or list(d.ancoras) != list(c.ancoras) \
                    or abs(float(getattr(d, "deslocamento_texto", 0.0) or 0.0) - c.deslocamento) > 1e-6:
                sair.append(d)
        usados = {d.nome for d in pav.desenhos if d not in sair}
        n, indice = 1, len(pav.desenhos) - len(sair)
        for chave, c in desejadas.items():
            if chave in lembradas or (chave in existentes and existentes[chave] not in sair):
                continue
            while f"{PREFIXO_COTA}{n}" in usados:
                n += 1
            usados.add(f"{PREFIXO_COTA}{n}")
            d = _desenho(c, f"{PREFIXO_COTA}{n}")
            criados.append(Entrada(d.id, "DesenhoPlanta", pav.id, indice, d))
            indice += 1
        apagados += [Entrada(d.id, "DesenhoPlanta", pav.id, pav.desenhos.index(d), d) for d in sair]
    return Diferenca(DESCRICAO, edificio.id, criados=tuple(criados), apagados=tuple(apagados))


# --- trava e lembrança (chamada pelo Historico na mesma diferença) ---------------------------------------------------
def _editada(antes, depois, so_desenho: bool) -> bool:
    """A cota foi mexida pelo usuário. Comando só de anotação: qualquer campo da trava. Comando que mexe no modelo
    (mover a cota junto com o pilar, soltar as cotas de uma viga apagada): só a posição da linha, o texto ou o modo;
    a âncora e os pontos medidos que mudam por causa do modelo não travam."""
    if so_desenho:
        return any(getattr(antes, c) != getattr(depois, c) for c in CAMPOS_DA_TRAVA)
    k = ct.MEDIDOS_COTA.get(depois.tipo, 2)
    linha = [tuple(q) for q in antes.pontos[k:]] != [tuple(q) for q in depois.pontos[k:]]
    return linha or any(getattr(antes, c) != getattr(depois, c) for c in ("texto", "orientacao", "modo_cota"))


def completar_diferenca(edificio, dif):
    """O edifício já está com `dif` aplicada. Cota automática alterada pelo usuário (pontos, texto, orientação, âncoras)
    passa a travada; cota automática apagada fora do «Cotar automaticamente» fica lembrada no registro da planta (o
    registro nasce na mesma diferença se a planta ainda não tem)."""
    from estructo.modelo.comandos import Diferenca, Entrada
    from estructo.modelo.elementos import CotagemPlanta
    from estructo.modelo.comandos import so_anotacao
    if dif.descricao.startswith(DESCRICAO):
        return dif
    so_desenho = so_anotacao(dif)
    alterados = list(dif.alterados)
    criados = list(dif.criados)
    mudou = False
    for k, e in enumerate(alterados):
        d = e.depois
        if e.tipo != "DesenhoPlanta" or not getattr(d, "cota_auto", "") or d.cota_travada:
            continue
        if not _editada(e.antes, d, so_desenho):
            continue
        obj = next((x for p in edificio.pavimentos if p.id == e.pavimento_id for x in p.desenhos if x.id == e.id), None)
        if obj is None:
            continue
        obj.cota_travada = True
        alterados[k] = Entrada(e.id, e.tipo, e.pavimento_id, antes=e.antes, depois=copy.deepcopy(obj))
        mudou = True
    recriadas = {getattr(e.objeto, "cota_auto", "") for e in dif.criados if e.tipo == "DesenhoPlanta"}
    trocadas = {getattr(e.objeto, "cota_auto", "") for e in dif.apagados if e.tipo == "DesenhoPlanta"}
    # A cotagem que entra noutra diferença (o «Gerar detalhamento», EO.3: `gerar_folhas._cotar_planta`) traz o registro
    # da planta nascendo junto; as cotas dela são automáticas, não cópias (achado do LE.1, 16/12/2026: perdiam a marca
    # e o «Cotar automaticamente» as tratava como lançadas à mão)
    cotadas = {e.objeto.pavimento_id for e in dif.criados if e.tipo == "CotagemPlanta"}
    for e in dif.criados:          # cópia (copiar, matriz, colar) de cota automática é cota comum do usuário
        chave = getattr(e.objeto, "cota_auto", "") if e.tipo == "DesenhoPlanta" else ""
        if chave and chave not in trocadas and e.pavimento_id not in cotadas:
            e.objeto.cota_auto, e.objeto.cota_travada = "", False
            mudou = True
    novas: dict[str, list[str]] = {}
    for e in dif.apagados:
        chave = getattr(e.objeto, "cota_auto", "") if e.tipo == "DesenhoPlanta" else ""
        if chave and chave not in recriadas:
            novas.setdefault(e.pavimento_id, []).append(chave)
    posicao = {e.id: i for i, e in enumerate(alterados)}
    for pav_id, chaves in novas.items():
        reg = registro_da_planta(edificio, pav_id)
        if reg is None:
            reg = CotagemPlanta(pavimento_id=pav_id, apagadas=sorted(set(chaves)))
            edificio.cotagens.append(reg)
            criados.append(Entrada(reg.id, "CotagemPlanta", "", len(edificio.cotagens) - 1, reg))
        else:
            antes = alterados[posicao[reg.id]].antes if reg.id in posicao else copy.deepcopy(reg)
            reg.apagadas = sorted(set(reg.apagadas) | set(chaves))      # setattr: o rollback guarda o valor
            entrada = Entrada(reg.id, "CotagemPlanta", "", antes=antes, depois=copy.deepcopy(reg))
            if reg.id in posicao:
                alterados[posicao[reg.id]] = entrada
            else:
                posicao[reg.id] = len(alterados)
                alterados.append(entrada)
        mudou = True
    if not mudou:
        return dif
    return Diferenca(dif.descricao, dif.edificio_id, criados=tuple(criados), alterados=tuple(alterados),
                     apagados=dif.apagados)
