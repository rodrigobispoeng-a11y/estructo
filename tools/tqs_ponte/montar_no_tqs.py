"""T.11e: monta no TQS V26 o edifício do pacote de ida (`ida.json`, `estructo.tqs.ida`). Roda no Python do TQS.

Pedido do Eng. Rodrigo (27/11/2026): «para a V26», «o mais fácil possível, utilizando um modelo padrão». Os critérios
(vento, segunda ordem, combinações, critérios de vigas e pilares) vêm do modelo padrão; o Estructo só lança plantas,
pilares, vigas, lajes e cargas.

Uso (no Prompt, com o Python que vem com o TQS V26):

    python montar_no_tqs.py C:\\caminho\\EST-Obra-20261127-1800\\ida.json
        ensaio: só lista o que faria; não importa o pacote TQS e não grava nada (padrão)
    python montar_no_tqs.py ...\\ida.json --gravar [--modelo MODELO-PADRÃO-ESTRUCTO] [--nome EST-OBRA]
        cria o edifício NOVO na árvore do TQS e lança os elementos
    python montar_no_tqs.py ...\\ida.json --tudo
        cria, lança e processa em lote (T.11f); grava tqs_edificio.json ao lado do ida.json
    Mais fácil: dois cliques no MONTAR-NO-TQS.bat que o «Enviar ao TQS» grava na pasta.

Regras (D-681):
- Nunca abre nem grava por cima de edifício existente: recusa se a pasta do nome novo já existe na árvore.
- Modelo padrão: um edifício da árvore do TQS (aberto e salvo com o nome novo, que o duplica com os critérios) ou,
  se não houver edifício com esse nome, um modelo de edifício cadastrado (`TQSBuild.Building(nomodelo)`).
- Critérios de comparação (D-658, decidida em 27/11/2026): modelo IV e vento desligado, salvo `--manter-criterios`.
- Plantas refeitas de baixo para cima (`FloorsPlan.Clear` e `CreateAbove`), com pé-direito, classe e repetições.
- Pilar: um lançamento por trecho de lances com a mesma seção, na primeira planta do trecho, com a lista de plantas
  do trecho (a do nascimento entra no primeiro trecho; D-590, a seção da planta é a do lance que chega a ela);
  retangular e circular pelo centro; poligonal fica para depois, com aviso.
- Viga pelo eixo no centroide (alinhamento «Eixo», sem excentricidade), b, h e rebaixo do pacote; carga da viga inteira.
- Laje maciça pelo ponto interno, espessura, rebaixo e carga por área (caso 1: permanente e variável).
- Cargas da planta: concentrada (FX, FY, FZ, MX, MY), linear e por área numa região (polígono).
- PB.1 (05/12/2026, pedido do Eng. Rodrigo: ponte «sem perda de dados»): fck de vigas e lajes, de pilares (base e
  variações por piso) e de fundações, CAA de projeto e cobrimentos do Estructo (`Materials`, `Covers`); cada caso de
  carga do usuário vira um caso adicional do TQS com o título, o grupo (permanente ou acidental) e os ψ do Estructo
  (γf e os demais parâmetros copiados do PERM ou do ACID do modelo padrão, para nada ser inventado), e as cargas dele
  vão no caso de grelha próprio (hipótese D-1111: caso 1 = permanente e acidental do Estructo; o k-ésimo caso do
  usuário = caso 1 + k), nunca mais somadas no caso 1.
- O pacote está em cm e tf (`ida.UNIDADES`), as unidades do Modelador: nenhuma conversão aqui.

Este arquivo não traz nada do pacote `TQS` (licença: uso só com o TQS); ele é importado na hora, na máquina do TQS.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace

MODELO_PADRAO = "MODELO-PADRÃO-ESTRUCTO"
MODELO_VI = 5          # TQSBuild: `model.structuralModel` 5 = modelo VI (tabela de `ler_do_tqs.MODELO`)
NATUREZA_VARIAVEL = ("Variável", "Variavel", "Acidental")


# --- plano (puro: testado sem o TQS) ---------------------------------------------------------------------------------

def numero_e_titulo(nome: str, prefixo: str) -> tuple[int, str]:
    """«P12» → (12, ""): o TQS numera; outro nome (P12A, PA) → (0, nome) e vai como título."""
    m = re.fullmatch(prefixo + r"(\d+)", (nome or "").strip(), flags=re.IGNORECASE)
    return (int(m.group(1)), "") if m else (0, nome)


def _numeros_livres(nomes, prefixo: str = "V"):
    """PB.2b: números para os elementos que não se chamam «V<n>» (VA1, VB2, V3A): o título leva o nome e o número
    vem depois do maior «V<n>» da planta. Na rodada PB.2 a viga alavanca com número 0 parou a extração gráfica
    (FXEXTME) da Fundação; sem ela, o lote passou."""
    usados = [n for n, _ in (numero_e_titulo(x, prefixo) for x in nomes) if n]
    n = max(usados, default=0)
    while True:
        n += 1
        yield n


def _variavel(casos: dict[str, str], caso: str) -> bool:
    return caso == "Q" or casos.get(caso, "") in NATUREZA_VARIAVEL


def _distribuidas_juntas(cargas) -> list[dict]:
    """Rodada EST-PB6C: cargas lineares da planta na mesma linha (e no mesmo nível auxiliar) vão num objeto só do TQS,
    com os casos em «itens»; duas cargas lineares sobrepostas derrubam o FXEXTME. D-3792 (OBRA-12, 02-SUPERIOR): o mesmo com
    duas cargas por área no mesmo polígono (G 0,10 e Q 0,72). As concentradas ficam como estão."""
    saida, junta = [], {}
    for c in cargas:
        if c["tipo"] not in ("linear", "area"):
            saida.append(c)
            continue
        pontos = c["poligono"] if c["tipo"] == "area" else c["pontos"]
        pontos = tuple(tuple(round(x, 4) for x in pt) for pt in pontos)
        if c["tipo"] == "area" and pontos:              # o mesmo polígono, comece onde começar e em qualquer sentido
            pontos = min(lado[i:] + lado[:i] for lado in (pontos, pontos[::-1]) for i in range(len(pontos)))
        chave = (c["tipo"], pontos, c.get("nivel_auxiliar"))
        if chave in junta:
            junta[chave]["itens"].append((c["caso"], c.get("valor", 0.0)))
            continue
        junta[chave] = {**c, "itens": [(c["caso"], c.get("valor", 0.0))]}
        saida.append(junta[chave])
    return saida


def _soma(itens, casos) -> tuple[float, float]:
    """(permanente, variável) do caso 1 do TQS: só os casos padrão do Estructo («G» e «Q»); os do usuário vão em
    `_adicionais`, no caso próprio (PB.1)."""
    g = q = 0.0
    for caso, valor in itens:
        if caso not in ("G", "Q"):
            continue
        if _variavel(casos, caso):
            q += valor
        else:
            g += valor
    return round(g, 6), round(q, 6)


# Casos de grelha fixos do TQS no modelo padrão (rodada PB.1 na V26.8.42, 05/12/2026, EST-TESTE-SEM-PERDA): 1 = total
# (soma de 2 a 4), 2 = peso próprio, 3 = permanentes, 4 = acidentais; os casos adicionais vêm depois (D-1111)
CASOS_FIXOS_TQS = 4


def casos_de_grelha(dados: dict) -> dict[str, int]:
    """Caso de grelha do TQS de cada caso do Estructo (D-1111, conferida na rodada PB.1): «G» e «Q» no caso 1 (o TQS
    leva as parcelas permanente e acidental aos casos 3 e 4); os do usuário, na ordem do pacote, nos casos 5, 6…"""
    mapa = {"G": 1, "Q": 1}
    k = CASOS_FIXOS_TQS
    if tem_empuxo(dados):
        # PB.7 (hipótese D-1175, a conferir na rodada EST-PB7): o caso EMPU ligado (numcasos = 1) é o 1º depois dos
        # fixos, como no exemplo TSTMODEL1.PY do TQS (icaso = 5); os do usuário vêm depois dele
        k += 1
        mapa[EMPUXO] = k
    for c in dados.get("casos", ()):
        if c["nome"] not in mapa:
            k += 1
            mapa[c["nome"]] = k
    return mapa


EMPUXO = "EMPU"                  # TQSBuild.PREFIXOEMPU
NUMERO_CORTINA = 901             # o escritório numera as vigas-cortina na série 900 (V901 'PAR1', OBRA-5)


def tem_empuxo(dados: dict) -> bool:
    """Há carga no caso EMPU: empuxo de muro (PB.7), reação de laje de cortina (PB.7b) ou carga de empuxo solta
    (EMP.1, D-2274)."""
    return any(any(e for m in p.get("muros", ()) for e in m.get("empuxo", ())) or p.get("reacoes_cortina")
               or p.get("empuxos") for p in dados.get("plantas", ()))


def _no_sentido_do_tqs(pontos, aterro_a_esquerda: bool) -> list:
    """PB.7 (hipótese D-1175, a conferir na rodada EST-PB7): a carga de empuxo do TQS vai do primeiro para o segundo
    ponto com o solo à ESQUERDA; a ida inverte a linha quando o aterro está à direita."""
    return list(pontos) if aterro_a_esquerda else list(reversed(pontos))


# Rodada das variantes EST-PB7A–D (06/12/2026): com a linha de empuxo sobre o eixo da viga-cortina (e pelos centros dos
# pilares) o FXEXTME para no Piso 1; sem a carga processa. O exemplo TSTMODEL1.PY do pacote põe a linha 25 cm fora da
# viga. A ida afasta a linha para o lado do aterro: meia largura da viga + 15 cm (20 cm de viga → 25 cm do eixo, como
# o exemplo; hipótese D-1175, a conferir na rodada EST-PB7E). O TQS liga a carga aos pilares a até 1 m (PARFOR.DAT).
FOLGA_EMPUXO = 15.0


def _afastada(a, b, d: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """O trecho a→b deslocado de d (cm) para a ESQUERDA do sentido (o lado do aterro na linha do TQS)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * d, dx / L * d
    return ((round(a[0] + nx, 4) + 0.0, round(a[1] + ny, 4) + 0.0), (round(b[0] + nx, 4) + 0.0, round(b[1] + ny, 4) + 0.0))


def _contencoes(dados: dict, p: dict, avisos: list[str]) -> list[tuple]:
    """PB.7 (D-1175): muros (viga-cortina + cargas de empuxo) e cortinas de estacas (viga de coroamento) da planta."""
    ops: list[tuple] = []
    usados = {n for n, _ in (numero_e_titulo(v["nome"], "V") for v in p["vigas"]) if n}
    numero = NUMERO_CORTINA
    pilares = pilares_da_planta(dados, p["nome"])
    for c in (*p.get("muros", ()), *p.get("cortinas", ())):
        while numero in usados:
            numero += 1
        usados.add(numero)
        pontos = tuple(tuple(x) for x in c["pontos"])
        ops.append(("viga", p["nome"], c["nome"], numero, c["nome"], pontos, c["b"], c["h"], c.get("dfs", 0.0),
                    0.0, 0.0, ()))
        ops.append(("viga_detalhe", p["nome"], c["nome"], c["tipo"] == "muro", True))
        for e in c.get("empuxo", ()):
            linha = _no_sentido_do_tqs(pontos, c["aterro_a_esquerda"])
            # o EMPU é um caso permanente do TQS: a sobrecarga no aterro (variável no Estructo) vai somada a ele, a
            # favor da segurança (D-1175)
            g = (round(e["g"][0] + e["q"][0], 6), round(e["g"][1] + e["q"][1], 6))
            for a, b in zip(linha, linha[1:]):
                a, b = _afastada(tuple(a), tuple(b), float(c["b"]) / 2.0 + FOLGA_EMPUXO)
                ops.append(("empuxo", e["topo"], e["base"], c["nome"], a, b, g))
        if c.get("empuxo"):
            if any(e["q"][0] or e["q"][1] for e in c["empuxo"]):
                avisos.append(f"{p['nome']}, muro {c['nome']}: a sobrecarga no aterro vai somada ao caso EMPU do TQS "
                              "(permanente), a favor da segurança (D-1175)")
            perto = [q for q in pilares if any(_dist_segmento(q[:2], a, b) <= q[2] + 100.0
                                               for a, b in zip(pontos, pontos[1:]))]
            if not perto:
                avisos.append(f"{p['nome']}, muro {c['nome']}: nenhum pilar a até 1 m da linha; o TQS liga a carga de "
                              "empuxo aos pilares próximos (PARFOR.DAT) e ela fica sem destino no pórtico dele")
    # EMP.1 (D-2274): a carga de empuxo solta vai como está (pontos e sentido do Estructo, que são os do TQS), com a
    # parte acidental no SetLiveLoad do mesmo caso EMPU
    for e in p.get("empuxos", ()):
        a, b = (tuple(x) for x in e["pontos"])
        ops.append(("empuxo", e["topo"], e["base"], e["nome"], a, b, tuple(e["g"]), tuple(e["q"])))
        perto = [q for q in pilares if _dist_segmento(q[:2], a, b) <= q[2] + 100.0]
        if not perto:
            avisos.append(f"{p['nome']}, empuxo {e['nome']}: nenhum pilar a até 1 m da linha; o TQS liga a carga de "
                          "empuxo aos pilares próximos (PARFOR.DAT) e ela fica sem destino no pórtico dele")
    # PB.7b (hipótese D-1176, a conferir na rodada EST-PB7B): as reações das lajes que travam a cortina como cargas
    # concentradas só com FX e FY (TPLOAD_FORCFX/FY, sinal do Estructo, D-1113) no caso EMPU, nos centros dos pilares
    k = casos_de_grelha(dados).get(EMPUXO)
    for r in p.get("reacoes_cortina", ()):
        for c in r["cargas"]:
            adic = tuple((comp, k, round(c[comp.lower()], 6), 0.0) for comp in ("FX", "FY") if c[comp.lower()])
            if adic:
                ops.append(("carga_concentrada", p["nome"], tuple(c["ponto"]), 0.0, 0.0, adic))
    return ops


def _adicionais(itens, casos, grelha, componente: str = "") -> tuple:
    """((componente, caso de grelha, permanente, acidental), ...) das cargas dos casos do usuário, somadas por caso;
    a parcela vai na permanente ou na acidental pela natureza do caso."""
    por: dict[int, list[float]] = {}
    for caso, valor in itens:
        if caso in ("G", "Q") or not valor:
            continue
        g_q = por.setdefault(grelha[caso], [0.0, 0.0])
        g_q[_variavel(casos, caso)] += valor
    return tuple((componente, k, round(g, 6), round(q, 6)) for k, (g, q) in sorted(por.items()))


def variacoes_fck_pilares(dados: dict) -> tuple[float | None, tuple[tuple[float, int], ...]]:
    """fck base dos pilares e as variações por piso do TQS (`Materials.SetColumnConcreteVariantion`: o fck vale até o
    piso dado, pisos numerados de 0 a partir da planta de baixo, cada repetição um piso; manual Programação TQS Python,
    9.7). Plantas seguidas com o mesmo fck formam um grupo; o grupo de cima é a base, os outros são as variações."""
    grupos: list[list] = []                             # [fck, último piso]
    piso = -1
    for p in dados["plantas"]:
        piso += max(int(p.get("repeticoes", 1)), 1)
        fck = p.get("fck_pilares")
        if fck is None:
            continue
        if grupos and grupos[-1][0] == fck:
            grupos[-1][1] = piso
        else:
            grupos.append([fck, piso])
    if not grupos:
        return dados["edificio"].get("fck_pilares"), ()
    return grupos[-1][0], tuple((f, ate) for f, ate in grupos[:-1])


def redutores_por_piso(dados: dict) -> tuple[tuple[int, float], ...]:
    """VI.11d3 (D-2450): o redutor de sobrecarga de cada piso do TQS (`Loads.SetLiveLoadReduction`: piso do edifício
    a partir de zero, a fração reduzida, 0 não reduz e 1 reduz 100 %; manual Programação TQS Python) pelo do pavimento
    do Estructo, que vale em todas as repetições. Pisos numerados como em `variacoes_fck_pilares` (a planta de baixo é
    o piso 0, cada repetição um piso). Só os pisos com redução; vazio = o edifício não reduz."""
    saida, piso = [], -1
    for p in dados["plantas"]:
        r = float(p.get("redutor_sobrecarga") or 0.0)
        for _ in range(max(int(p.get("repeticoes", 1)), 1)):
            piso += 1
            if r > 0.0:
                saida.append((piso, round(r, 4)))
    return tuple(saida)


def trechos_do_pilar(pilar: dict, ordem: list[str]) -> list[dict]:
    """Lances consecutivos com a mesma seção viram um lançamento: {secao, b, h, angulo, centro, plantas}."""
    pos = {n: i for i, n in enumerate(ordem)}
    lances = sorted((lc for lc in pilar["lances"] if lc["planta"] in pos), key=lambda lc: pos[lc["planta"]])
    trechos: list[dict] = []
    for lc in lances:
        chave = (lc["secao"], lc.get("b"), lc.get("h"), lc.get("angulo"), tuple(lc["centro"]),
                 tuple(map(tuple, lc.get("poligono") or ())), (lc.get("perfil") or {}).get("nome"))
        if trechos and trechos[-1]["_chave"] == chave and pos[lc["planta"]] == pos[trechos[-1]["plantas"][-1]] + 1:
            trechos[-1]["plantas"].append(lc["planta"])
        else:
            trechos.append({"_chave": chave, "secao": lc["secao"], "b": lc.get("b"), "h": lc.get("h"),
                            "angulo": lc.get("angulo", 0.0), "centro": lc["centro"], "plantas": [lc["planta"]],
                            "poligono": lc.get("poligono"), "perfil": lc.get("perfil")})
    if trechos and pilar.get("nasce") in pos and pos[pilar["nasce"]] < pos[trechos[0]["plantas"][0]]:
        base = (pilar.get("inclinado") or {}).get("base")
        if base and math.dist(base, trechos[0]["centro"]) > 1e-6:
            # PB.5: no pilar inclinado a planta do nascimento tem seção própria, no ponto de inserção da base
            t0 = trechos[0]
            pol = t0.get("poligono")
            dx, dy = base[0] - t0["centro"][0], base[1] - t0["centro"][1]
            trechos.insert(0, {**t0, "_chave": None, "centro": list(base), "plantas": [pilar["nasce"]],
                               "poligono": [[x + dx, y + dy] for x, y in pol] if pol else pol})
        else:
            trechos[0]["plantas"].insert(0, pilar["nasce"])
    for t in trechos:
        del t["_chave"]
    return trechos


NUMERO_BASE_FUNDACAO = 8000      # o TQS soma 8000 ao objectNumber da fundação no LDF (rodada EST-PB8D-MODELO)


def ordem_de_criacao(dados: dict) -> list[dict]:
    """PB.8d (D-1255, hipótese a conferir na rodada): os pilares na ordem de criação. Os que nascem numa fundação com
    a ordem dos RP lida do original («FUNDACAO RP25 RP26 RP21 RP20»; na rodada EST-PB8C2 o TQS listou RP20 RP21 RP25
    RP26, a ordem de criação, e amarrou o nó no P20) vão nessa ordem, no lugar do primeiro deles; os demais, como
    vieram."""
    pilares = list(dados.get("pilares", ()))
    por_nome = {p["nome"]: p for p in pilares}
    for pl in dados.get("plantas", ()):
        for fu in pl.get("fundacoes", ()):
            rp = [n for n in fu.get("ordem_rp", ()) if n in por_nome]
            if len(rp) < 2:
                continue
            k = min(i for i, p in enumerate(pilares) if p["nome"] in rp)
            resto = [p for p in pilares if p["nome"] not in rp]
            antes = [p for p in pilares[:k] if p["nome"] not in rp]
            pilares = antes + [por_nome[n] for n in rp] + resto[len(antes):]
    return pilares


def fundacao(planta: str, fu: dict) -> tuple:
    """PB.2: op («fundacao», planta, nome, tipo, centro, seção do «pilar» da fundação (tipo R/C, b, h, ângulo), pilar
    fictício (1 com mais de um pilar), DFS, colarinho, dados) com os dados do `FoundationData` do TQS (cm) como pares ordenados (nome, valor):
    sapata = base, topo, excentricidade do topo, altura e rodapé, e o colarinho (folga); bloco = caixa, altura, estacas
    (número, diâmetro, embutimento, espaçamento, distância à face, comprimento), dimensões fornecidas (modo 0) e
    formato 0 (malha) ou 1 (fora da malha, PB.2b; hipótese D-1117)."""
    if fu["tipo"] == "sapata":
        (bx, by), (tx, ty), (ex, ey) = fu["base"], fu["topo"], fu["excentricidade"]
        dados = (("footingXDim", bx), ("footingYDim", by), ("footingTopXDim", tx), ("footingTopYDim", ty),
                 ("footingTopXExc", ex), ("footingTopYExc", ey), ("footingHeight", fu["altura"]),
                 ("footingXBaseBoard", fu["rodape"]), ("footingYBaseBoard", fu["rodape"]))
        colar = fu["folga"]
    else:
        (dx, dy), (sx, sy) = fu["dim"], fu["espacamento"]
        # PB.8b (rodada EST-PB8B-OBRA-1O, B11 e B18 triangulares): no modo 0 (caixa fornecida) o TQS refaz a DisF e o
        # SX pela caixa (38,92 e 91,12) e corta os cantos noutro lugar; o original tem DisF 35, SX 100,17 e a mesma
        # caixa. Hipótese (D-1117): o formato 1 vai no modo 1 (distâncias fornecidas), e o TQS faz a caixa pela DisF
        formato = int(fu.get("formato", 0))
        dados = (("pileCapDistMode", 1 if formato == 1 else 0), ("pileCapFormat", formato),
                 ("pileCapPiles", int(fu["estacas"])),
                 ("pileCapX", dx), ("pileCapY", dy), ("pileCapHeight", fu["altura"]),
                 ("pileCapDiameter", fu["diametro"]), ("pileCapHeightW", fu["embutimento"]),
                 ("pileCapPileFaceDist", fu["face"]), ("pileCapPileXDist", sx),
                 ("pileCapPileYDist", fu.get("sy_tqs", sy)))     # PB.8c: o SY do formato 1 lido do LDF volta igual
        dados += (("pileCapPileHeight", fu.get("comprimento") or 0.0),)    # sempre: os dados atuais ficam
        colar = None
    # PB.8b (B18 da OBRA-1N): o bloco sob um pilar fora do sistema dele (pela caixa) também vai com fictício
    fict = 1 if len(fu.get("pilares", ())) > 1 or fu.get("ficticio") else 0
    if fu.get("ficticio_tqs"):
        # PB.8c: o pilar fictício do LDF do original (flag e B × H nos eixos do pilar) ou o calculado pela ida
        f0, fx, fy = fu["ficticio_tqs"]
        fict = max(fict, int(f0))
        dados += (("ficticiousColumnXDim", fx), ("ficticiousColumnYDim", fy))
    # PB.8d (D-1255): o número do «pilar» da fundação (8000 + pilar, ou o lido do original) no fim da op
    return ("fundacao", planta, fu["nome"], fu["tipo"], tuple(fu["centro"]), tuple(fu["secao"]), fict, fu["dfs"],
            colar, dados, int(fu.get("numero_tqs") or 0))


def sem_numero_de_fundacao(dados: dict) -> None:
    """D-3798 (OBRA-6): tira da ida o número fixo das fundações (D-1255), para o TQS numerar. Com os números de 24 blocos, o
    FXEXTME da 04-ATICO parava sem mensagem; com qualquer metade dos blocos, ou com todos sem o número, a planta sai."""
    for p in dados.get("plantas", ()):
        for fu in p.get("fundacoes", ()):
            fu.pop("numero_tqs", None)


# apoio da base do pilar no Estructo (APOIOS_PILAR) → columnStarts do TQS (TQSModel: 0 solo, 1 viga, 2 pilar ou
# fundação, 3 laje)
NASCE_EM_FUNDACAO = "Pilar, sapata, bloco, tubulão ou cortina"
# D-1625: `Pilar.trabalho` (TRABALHO_PILAR) → constante ColumnData.columnModel do TQSModel (tqs-3.0.23: COMPRESSAO 0,
# TRACAO 1 «principalmente tração, pode compressão», COMPAT 2, ESCORA 3 «só compressão», TIRANTE 4 «só tração»). Antes
# só «Tirante» (o rótulo da viga, que o pilar nunca tem) e «Compatibilização» eram mapeados: o tirante da OBRA-9 ia
# como pilar comprimido
COLUMNUSE_TQS = {"Compressão": "COLUMNUSE_COMPRESSAO", "Tração e compressão": "COLUMNUSE_TRACAO",
                 "Compatibilização": "COLUMNUSE_COMPAT", "Só compressão (escora)": "COLUMNUSE_ESCORA",
                 "Só tração (tirante)": "COLUMNUSE_TIRANTE"}
COLUMNUSE_NUMERO = {"COLUMNUSE_COMPRESSAO": 0, "COLUMNUSE_TRACAO": 1, "COLUMNUSE_COMPAT": 2, "COLUMNUSE_ESCORA": 3,
                    "COLUMNUSE_TIRANTE": 4}
NASCE_TQS = {"Vinculado no solo": "COLUMNSTART_NASCEDIRT", "Viga": "COLUMNSTART_NASCEVIGA",
             "Laje": "COLUMNSTART_NASCELAJE", "Pilar, sapata, bloco, tubulão ou cortina": "COLUMNSTART_NASCEPIFU"}

TOL_NO = 1.0          # cm: nó do TQS e encontro calculado aqui são o mesmo ponto


def _encontro(a, b, c, d):
    """Ponto comum dos segmentos ab e cd (cm) e os parâmetros t, u em [0, 1]; None se paralelos ou sem encontro."""
    rx, ry, sx, sy = b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]
    den = rx * sy - ry * sx
    if abs(den) < 1e-9:
        return None
    t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / den
    u = ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / den
    e = 1e-6
    if -e <= t <= 1 + e and -e <= u <= 1 + e:
        return (a[0] + t * rx, a[1] + t * ry), t, u
    return None


def _ponta(pontos, k, t) -> bool:
    return (k == 0 and t <= 1e-6) or (k == len(pontos) - 2 and t >= 1 - 1e-6)


def _no_pilar(x: float, y: float, pilares: list[tuple]) -> bool:
    """Encontro dentro da seção de um pilar da planta (lá o TQS apoia no pilar), com folga TOL_NO. PB.8 (obra real,
    V202 × V216 a 13 cm do eixo do P3 19 × 40 a 270°): pela seção de verdade, não pelo círculo que a envolve, que
    engolia o encontro de fora do pilar; sem o cruzamento definido o nó ficou «B»/«N» e o FXEXTME parou."""
    for q in pilares:
        cx, cy, r = q[:3]
        contorno = q[3] if len(q) > 3 else None
        if not contorno:
            if math.hypot(x - cx, y - cy) <= r + TOL_NO:
                return True
            continue
        if _dentro(x, y, contorno) or any(_dist_segmento((x, y), a, b) <= TOL_NO
                                          for a, b in zip(contorno, contorno[1:] + contorno[:1])):
            return True
    return False


def _dentro(x: float, y: float, pol: list) -> bool:
    dentro = False
    for (x0, y0), (x1, y1) in zip(pol, pol[1:] + pol[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            dentro = not dentro
    return dentro


def _lances_da_planta(dados: dict, planta: str) -> list[dict]:
    """Os pilares, na mesma ordem de `pilares_da_planta` (um por lance que chega à planta)."""
    return [pil for pil in (*dados.get("pilares", ()), *_apoios_como_pilares(dados, planta)) for lc in pil["lances"]
            if lc["planta"] == planta]


def _apoios_como_pilares(dados: dict, planta: str) -> list[dict]:
    """D-2940: os apoios elásticos na planta na forma dos pilares, para os cruzamentos e cantos os verem como apoio."""
    return [{"nome": a["nome"], "morre": "", "lances": [{**a, "planta": planta}]}
            for p in dados.get("plantas", ()) if p["nome"] == planta for a in p.get("apoios_planta", ())]


def pilares_da_planta(dados: dict, planta: str) -> list[tuple]:
    """(x, y, raio que envolve a seção) dos lances que chegam à planta (cm)."""
    saida = []
    for pil in (*dados.get("pilares", ()), *_apoios_como_pilares(dados, planta)):
        for lc in pil["lances"]:
            if lc["planta"] != planta:
                continue
            cx, cy = lc["centro"]
            contorno = None
            if lc["secao"] == "P":
                r = max(math.hypot(px - cx, py - cy) for px, py in lc["poligono"])
                contorno = [tuple(q) for q in lc["poligono"]]
            elif lc["secao"] == "C":
                r = lc["b"] / 2
            else:
                r = math.hypot(lc["b"], lc["h"]) / 2
                # a seção girada (solidos.retangulo_pilar: b no x local, ângulo anti-horário)
                a = math.radians(lc.get("angulo", 0.0))
                c, sn = math.cos(a), math.sin(a)
                contorno = [(cx + u * c - v * sn, cy + u * sn + v * c)
                            for u, v in ((-lc["b"] / 2, -lc["h"] / 2), (lc["b"] / 2, -lc["h"] / 2),
                                         (lc["b"] / 2, lc["h"] / 2), (-lc["b"] / 2, lc["h"] / 2))]
            saida.append((cx, cy, r, contorno))
    return saida


def _escolhido(va: dict, vb: dict) -> tuple[str, str] | None:
    """(quem recebe, quem apoia) escolhido no Estructo (`Viga.apoios`), ou None."""
    if va["nome"] in vb.get("apoios", ()):
        return va["nome"], vb["nome"]
    return (vb["nome"], va["nome"]) if vb["nome"] in va.get("apoios", ()) else None


def _topo_e_fundo(v: dict, k: int, t: float) -> tuple[float, float]:
    """Topo e fundo (cm para baixo do piso) da viga no ponto t (0 a 1) do trecho k: seção e DFS do trecho, ou o DFS da rampa."""
    tr = next((x for x in v.get("trechos", ()) if x["trecho"] == k), {})
    dfs, h = float(tr.get("dfs", v.get("dfs") or 0.0)), float(tr.get("h", v["h"]))
    if v.get("dfs_fim") is not None:
        lados = [math.dist(a, b) for a, b in zip(v["pontos"], v["pontos"][1:])]
        dfs += (float(v["dfs_fim"]) - dfs) * (sum(lados[:k]) + t * lados[k]) / (sum(lados) or 1.0)
    return dfs, dfs + h


def _alturas_separadas(va: dict, k: int, t: float, vb: dict, m: int, u: float) -> bool:
    """D-3799 (OBRA-4, 08-RESERVA): vigas que se cruzam em planta com folga entre o fundo de uma e o topo da outra no ponto do
    encontro (V713 com DFS 176 cm sob a V714 e a V723, de 40 cm com DFS −20) não se tocam, e no LDF da obra o nó fica «N».
    Tratá-las como apoio deixava a V714 sem quem a receba e o TQS parava. O muro e a cortina não entram na conta."""
    if va.get("contencao") or vb.get("contencao"):
        return False
    (ta, fa), (tb, fb) = _topo_e_fundo(va, k, t), _topo_e_fundo(vb, m, u)
    return fa < tb - TOL_NO or fb < ta - TOL_NO


def cruzamentos(vigas: list[dict], planta: str, avisos: list[str], pilares: list[tuple] = (),
                cantos: list | None = None) -> list[tuple]:
    """Quem recebe quem nos encontros de vigas da planta: [(x, y, viga que recebe, viga que apoia)] (cm).

    O TQS deixa «cruzamento sem apoio identificado» nos nós de vigas criadas pela ponte (1ª rodada na V26,
    28/11/2026: a V20 da Cobertura ficou pendente e o Eng. Rodrigo definiu à mão). Decisão do Eng. Rodrigo por cartão
    (28/11/2026, D-990): a ponte leva os apoios escolhidos pelo usuário no Estructo (`Viga.apoios`, J.2c). Nos
    cruzamentos em X sem escolha, a viga mais alta recebe a mais baixa (D-991, cartão de 29/11/2026, para o ciclo
    automático), com aviso; vigas iguais ficam pendentes. Encontro em T (ponta de uma no meio da
    outra): a que termina apoia na que passa, sem escolha a fazer. A 3ª rodada na V26 (29/11/2026) mostrou que o TQS
    também deixa esse nó indefinido («Cruzamento da viga V4 indefinido», V4 × V20 na Cobertura). Canto em L fora de
    pilar (as duas terminam, ex.: ponta de balanço): pela regra do X, como hipótese com aviso."""
    saida = []
    for (x, y), pares in _encontros(vigas, pilares):
        resolvidos, papel = _apoios_do_no(pares)
        for va, vb, escolha, ponta_a, ponta_b in pares:
            na, nb, onde = va["nome"], vb["nome"], f"{va['nome']} × {vb['nome']} em ({x:g}; {y:g})"
            par = (na, nb) if (na, nb) in resolvidos else (nb, na) if (nb, na) in resolvidos else None
            if par:
                saida.append((round(x, 4), round(y, 4)) + par)
            if par and not escolha and ponta_a != ponta_b and par[1] == (nb if ponta_a else na):
                avisos.append(f"{planta}: {onde}: a {par[1]} passa e ficou apoiada na {par[0]}, que termina ali e já recebe outra; "
                              "confira no TQS (D-3797)")
            if not par and papel.get(na) == papel.get(nb) == "R":
                avisos.append(f"{planta}: cruzamento {onde}: as duas recebem outra viga no mesmo nó; defina no TQS quem recebe quem")
            if escolha or ponta_a != ponta_b:
                continue
            if par and _rigidez(va if par[0] == na else vb) > _rigidez(vb if par[0] == na else va):
                # canto em L fora de pilar (ponta de balanço que recebe a viga de borda): o TQS também deixa o nó
                # indefinido; vai pela regra do X (D-991, estendida ao L como hipótese, com aviso)
                avisos.append(f"{planta}: canto {onde} fora de pilar; {par[0]} (mais alta) recebe {par[1]} (D-991 estendida ao L, "
                              "hipótese)" if ponta_a else f"{planta}: cruzamento {onde} sem apoio escolhido no Estructo; {par[0]} "
                              f"(mais alta) recebe {par[1]} (D-991)")
            elif not par and na not in papel and nb not in papel:
                if ponta_a and cantos is not None:
                    # PB.8 (OBRA-2 V130 × V142, OBRA-3 V204 × V208): as pontas soltas («B» no LDF) derrubam o FXEXTME; o
                    # original liga o canto como cruzamento («C» nas duas): vai assim (hipótese D-1179)
                    cantos.append((round(x, 4), round(y, 4), na, nb))
                    avisos.append(f"{planta}: canto {onde} fora de pilar e vigas iguais; vai ligado como cruzamento, como o TQS "
                                  "grava (D-1179)")
                elif ponta_a:
                    avisos.append(f"{planta}: canto {onde} fora de pilar e vigas iguais; defina no TQS quem recebe quem")
                else:
                    avisos.append(f"{planta}: cruzamento {onde} sem apoio escolhido no Estructo e vigas iguais; defina no TQS quem "
                                  "recebe quem")
        no_no = {q["nome"]: q for p in pares for q in p[:2]}
        avisos += [f"{planta}: a escolha {a} apoiada em {r} não vale no nó ({x:g}; {y:g}): contraria outro apoio escolhido ali; defina no "
                   "TQS (D-3797)" for a, v in no_no.items() for r in v.get("apoios", ()) if r in no_no and (r, a) not in resolvidos]
        for v in no_no.values():
            if v["nome"] not in papel and papel:
                avisos.append(f"{planta}: a {v['nome']} fica sem apoio definido no nó ({x:g}; {y:g}), com outras vigas; defina no TQS "
                              "(D-3797)")
        dos_pares = {n for q in pares for n in ((q[0]["nome"], q[1]["nome"]), (q[1]["nome"], q[0]["nome"]))}
        saida += [(round(x, 4), round(y, 4), *par) for par in sorted(resolvidos - dos_pares)]
    return saida


def _encontros(vigas: list[dict], pilares: list[tuple]) -> list[tuple]:
    """Os nós fora de pilar em que as vigas se encontram: [((x, y), [(va, vb, escolha, ponta_a, ponta_b)])] (cm), um par por nó."""
    nos: list[tuple] = []
    for i, va in enumerate(vigas):
        for vb in vigas[i + 1:]:
            escolha = _escolhido(va, vb)                # vale sempre, também nas D-3790 e D-3799
            if not escolha and not (va.get("contencao") or vb.get("contencao")) and (
                    int(va.get("nivel_auxiliar") or 0) != int(vb.get("nivel_auxiliar") or 0)):
                continue        # D-3790: níveis auxiliares diferentes não se apoiam (o nó fica «N», como no LDF da obra)
            pa, pb = va["pontos"], vb["pontos"]
            for k in range(len(pa) - 1):
                for m in range(len(pb) - 1):
                    r = _encontro(pa[k], pa[k + 1], pb[m], pb[m + 1])
                    if r is None:
                        continue
                    ponto, t, u = r
                    if _no_pilar(*ponto, pilares) or (not escolha and _alturas_separadas(va, k, t, vb, m, u)):
                        continue
                    no = next((n for n in nos if abs(n[0][0] - ponto[0]) <= TOL_NO and abs(n[0][1] - ponto[1]) <= TOL_NO), None)
                    if no is None:
                        nos.append(no := (ponto, []))
                    if not any(p[0] is va and p[1] is vb for p in no[1]):
                        no[1].append((va, vb, escolha, _ponta(pa, k, t), _ponta(pb, m, u)))
    return nos


def _rigidez(v: dict) -> tuple[float, float]:
    """A mais alta recebe; com a mesma altura, a mais rígida (b·h³) (D-991)."""
    return v["h"], v["b"] * v["h"] ** 3


def _apoios_do_no(pares: list[tuple]) -> tuple[set, dict]:
    """D-3797: os apoios (quem recebe, quem apoia) de um nó e o papel de cada viga nele. No TQS cada viga recebe ou se apoia
    no nó, nunca as duas coisas, então o nó é decidido inteiro, sem depender da ordem das vigas: a escolha do Estructo, a mais alta
    das que passam (D-991), o encontro em T (a que termina se apoia na que passa), a mais alta das que terminam e, por fim, a que
    sobrou se apoia em quem já recebe (OBRA-4, V802 × V803 × V811: sem isso o TQS para com «Cruzamento da viga V811 indefinido»)."""
    no_no = {v["nome"]: v for p in pares for v in p[:2]}
    # pela viga, não pelo par: a escolha entre duas no mesmo eixo não tem encontro calculado (OBRA-12, V7 que continua a V6)
    ordem = [(0, 0.0, 0.0, r, a) for a, v in no_no.items() for r in v.get("apoios", ()) if r in no_no]
    for va, vb, escolha, ponta_a, ponta_b in pares:
        if escolha:
            continue
        a, b = va["nome"], vb["nome"]
        if ponta_a != ponta_b:
            ordem.append((2, 0.0, 0.0, *((b, a) if ponta_a else (a, b))))
        elif _rigidez(va) != _rigidez(vb):
            maior, menor = (va, vb) if _rigidez(va) > _rigidez(vb) else (vb, va)
            ordem.append((3 if ponta_a else 1, *(-x for x in _rigidez(maior)), maior["nome"], menor["nome"]))
    papel, saida = {}, set()
    for *_, recebe, apoia in sorted(ordem):
        if papel.get(recebe, "R") == "R" and papel.get(apoia, "A") == "A":
            papel[recebe], papel[apoia] = "R", "A"
            saida.add((recebe, apoia))
    sobras = [(tuple(-x for x in _rigidez(r)), r["nome"], a["nome"]) for p in pares for r, a in (p[:2], p[1::-1])]
    for _, r, a in sorted(sobras):
        if papel.get(r) == "R" and a not in papel:
            papel[a] = "A"
            saida.add((r, a))
    return saida, papel


# D-1522 (OBRA-9, 10/12/2026): o FXEXTME da V26 confere a espessura das lajes em balanço contra o critério do edifício
# (PARFOR.DAT, «Espessura mínima de laje em balanço», 10 cm no modelo padrão, NBR 6118:2014 item 13.2.4.1) e, abaixo
# dele, para com ERRO na lista de mensagens, que o gerenciador só mostra como «erro inesperado» (lido com depurador:
# «A Laje L1 tem h=8 cm, que é menor que o mínimo normativo de 10 cm»). O TQS acha o balanço pela parte do contorno sem
# apoio («% bordos livres p/considr laje em balanço», 30 % no padrão). A obra de origem tinha o critério em 8 cm.
BALANCO_MIN_TQS_CM = 10.0
BALANCO_FRACAO_LIVRE_TQS = 0.30
PARFOR_BALANCO_MIN = "Espessura mínima de laje em balanço"

# D-3030 (OBRA-10, 25/12/2026, medido no TQS V25 com EST-SA4-*): com o critério «Libera rebaixo de 60 cm da fundação» do
# PARFOR.DAT desligado (0, o de fábrica), o FXEXTME para na planta com a fundação rebaixada (DFS) mais de 60 cm: 60
# passa, 61 e 70 param, com um ou quatro pilares. A obra de origem tinha o critério ligado (1), e com ele a de 70 passa
DFS_FUNDACAO_LIVRE_TQS_CM = 60.0
PARFOR_LIBERA_REBAIXO = "Libera rebaixo de 60 cm"


def lajes_em_balanco_finas(lajes: list[dict], minimo: float = BALANCO_MIN_TQS_CM) -> list[tuple[str, float]]:
    """Lajes maciças que o TQS toma por balanço (bordos livres ≥ 30 % do perímetro do contorno) com h < `minimo` cm."""
    finas = []
    for lj in lajes:
        c = lj.get("contorno") or ()
        if lj.get("nervura") or len(c) < 3 or not lj["espessura"] < minimo - 1e-9:
            continue
        perimetro = sum(math.dist(c[i], c[(i + 1) % len(c)]) for i in range(len(c)))
        livre = sum(math.dist(a, b) for a, b in lj.get("bordos_livres", ()))
        if perimetro > 0 and livre / perimetro >= BALANCO_FRACAO_LIVRE_TQS - 1e-9:
            finas.append((lj["nome"], float(lj["espessura"])))
    return finas


def analise_do_pacote(dados: dict) -> dict | None:
    """Os tipos de análise do pacote, com o P-Δ obrigatório quando há pilar tirante ou escora (D-1626, rodada
    EST-OBRA9-R3 de 10/12/2026: o FXEXTME para com «Elementos com escoras ou tirantes somente podem ser lançados em
    edifícios calculados com P-Delta»; a obra de origem tinha o P-Δ ligado)."""
    analise = dados.get("analise")
    if any(p.get("trabalho") in TRABALHO_SO_P_DELTA for p in dados.get("pilares", ())):
        analise = {**(analise or {}), "tirante_ou_escora": True}
    if (dados.get("edificio") or {}).get("modelo_estrutural") == "VI":
        # VI.11d2: edifício do Estructo em modelo VI (lajes no pórtico; pilar nascendo em laje só nele, VI.4) vai em
        # modelo VI também no TQS, com qualquer opção de critérios
        analise = {**(analise or {}), "modelo_vi": True}
    return analise


TRABALHO_SO_P_DELTA = ("Só tração (tirante)", "Só compressão (escora)")


def _gravar_parfor(pasta_tqs, rotulo: str, novo: str) -> bool:
    """Troca o valor da linha do `rotulo` no PARFOR.DAT do edifício montado, na mesma coluna; o arquivo é do TQS em
    cp1252. Devolve False se a linha não existe."""
    arq = Path(pasta_tqs) / "PARFOR.DAT"
    linhas = arq.read_text(encoding="cp1252").splitlines()
    for i, ln in enumerate(linhas):
        if rotulo in ln:
            brancos, valor, resto = re.match(r"(\s*)(\S+)(.*)$", ln).groups()
            linhas[i] = novo.rjust(len(brancos) + len(valor)) + resto
            arq.write_text("\n".join(linhas) + "\n", encoding="cp1252", newline="\r\n")
            return True
    return False


def gravar_balanco_min(pasta_tqs, cm: float) -> bool:
    """Grava no PARFOR.DAT do edifício montado a espessura mínima de laje em balanço (cm)."""
    return _gravar_parfor(pasta_tqs, PARFOR_BALANCO_MIN, f"{cm:.3f}")


def menores_pecas(dados: dict) -> dict[str, float]:
    """D-3794: a menor dimensão de cada tipo de peça da ida, pelo rótulo do critério do PARFOR.DAT que a recusa (cm, cm²)."""
    pil = [lc for p in dados.get("pilares", ()) for lc in p["lances"] if lc.get("secao") == "R"]
    vigas = [v["b"] for p in dados["plantas"] for v in p["vigas"] if v.get("b")]
    lajes = [(lj["espessura"], bool(p.get("protendido"))) for p in dados["plantas"] for lj in p["lajes"]
             if lj.get("espessura") and not lj.get("nervura")]
    menores = {
        "Larg min absoluta pilares": min((min(lc["b"], lc["h"]) for lc in pil), default=None),
        "Área mínima de pilares": min((lc["b"] * lc["h"] for lc in pil), default=None),
        "Larg mín de vigas": min(vigas, default=None),
        "Esp min lajes protendidas": min((e for e, prot in lajes if prot), default=None),
        **dict.fromkeys(("Esp min absoluta lajes", "Esp min lajes cm", "Esp min lajes planas",
                         "Esp min lajes planas c/capit", PARFOR_BALANCO_MIN), min((e for e, _ in lajes), default=None)),
    }
    return {k: v for k, v in menores.items() if v is not None}


def baixar_minimos(pasta_tqs, dados: dict) -> list[str]:
    """D-3794: o FXEXTME para, sem dizer por quê, com peça menor que o mínimo do PARFOR.DAT, e o edifício novo nasce com os
    mínimos do modelo padrão. Baixa cada mínimo até a menor peça da ida (nunca sobe) e devolve o que mudou."""
    linhas = (Path(pasta_tqs) / "PARFOR.DAT").read_text(encoding="cp1252").splitlines()
    mudou = []
    for rotulo, menor in menores_pecas(dados).items():
        atual = next((float(ln.split()[0]) for ln in linhas if rotulo in ln), None)
        if atual is not None and menor < atual - 1e-6:
            _gravar_parfor(pasta_tqs, rotulo, f"{menor:.3f}")
            mudou.append(f"PARFOR.DAT: {rotulo} de {atual:g} para {menor:g}, a menor peça da ida (--minimos-das-pecas, D-3794)")
    return mudou


TOL_VAO_CURTO_CM = 5.0


def _nos_da_viga(v: dict, vigas: list[dict]) -> list[tuple[float, tuple, dict | None]]:
    """(abscissa, ponto, viga que chega ali ou None se é vértice próprio) dos nós que o TQS cria na viga, em ordem (cm)."""
    nos, base = [], 0.0
    for a, b in zip(v["pontos"], v["pontos"][1:]):
        lado = math.dist(a, b)
        nos += [(base, tuple(a), None), (base + lado, tuple(b), None)]
        for w in vigas:
            if w is v or int(w.get("nivel_auxiliar") or 0) != int(v.get("nivel_auxiliar") or 0):
                continue                                     # em níveis auxiliares diferentes não há nó comum (D-3790)
            achados = [r[0] for c, d in zip(w["pontos"], w["pontos"][1:]) if (r := _encontro(a, b, c, d))]
            achados += [q for q in (w["pontos"][0], w["pontos"][-1]) if _dist_segmento(q, a, b) <= TOL_NO]
            nos += [(base + min(math.dist(a, q), lado), tuple(q), w) for q in achados]
        base += lado
    return sorted(nos, key=lambda n: n[0])


def unir_nos_proximos(vigas: list[dict], pilares: list[tuple], planta: str) -> tuple[list[dict], list[str]]:
    """D-3795: vão de viga de poucos centímetros entre dois nós fora de pilar (o eixo de uma viga que chega a 3 cm do eixo
    de outra) para o FXEXTME sem dizer por quê (OBRA-4, OBRA-6, OBRA-7, OBRA-8 e OBRA-11; as obras que passam não têm
    nenhum). A ponta da viga que chega vai para o nó vizinho; a que só cruza anda inteira; o vértice próprio sai. Só mexe
    na cópia que vai ao TQS e devolve um aviso por mudança."""
    vigas, avisos = [dict(v, pontos=[tuple(q) for q in v["pontos"]]) for v in vigas], []
    antes = _pares_que_se_encontram(vigas, pilares)
    feitos: set[tuple] = set()                          # cada viga anda uma vez por causa da mesma vizinha: não oscila
    while True:
        curto = next(((v, i) for v in vigas for i in range(len(v["pontos"]) - 1)
                      if len(v["pontos"]) > 2 and math.dist(*v["pontos"][i:i + 2]) < TOL_VAO_CURTO_CM
                      and not any(_no_pilar(*q, pilares) for q in v["pontos"][i:i + 2])
                      and not any(n[2] and math.dist(n[1], v["pontos"][i or 1]) <= 0.1 for n in _nos_da_viga(v, vigas))), None)
        if curto:                                    # dois vértices próprios: sai o de dentro, com o trecho curto
            v, i = curto
            avisos.append(f"{planta}, {v['nome']}: vértice a {math.dist(*v['pontos'][i:i + 2]):.1f} cm do vizinho retirado, "
                          "o TQS para com vão tão curto (D-3795)")
            v["pontos"] = v["pontos"][:i or 1] + v["pontos"][(i or 1) + 1:]
            if v.get("trechos"):
                v["trechos"] = [dict(t, trecho=t["trecho"] - (t["trecho"] > i)) for t in v["trechos"] if t["trecho"] != i]
            continue
        par = next(((v, x, y) for v in vigas for x, y in pairwise(_nos_da_viga(v, vigas))
                    if 0.1 < y[0] - x[0] < TOL_VAO_CURTO_CM and x[1] != y[1]
                    and (v["nome"], x[2] and x[2]["nome"], y[2] and y[2]["nome"]) not in feitos
                    and not _no_pilar(*x[1], pilares) and not _no_pilar(*y[1], pilares)), None)
        if par is None:
            break
        v, x, y = par
        feitos.add((v["nome"], x[2] and x[2]["nome"], y[2] and y[2]["nome"]))
        na_ponta = [min(math.dist(n[1], v["pontos"][k]) for k in (0, -1)) <= 0.1 for n in par[1:]]
        if na_ponta[0] != na_ponta[1]:              # a ponta da própria viga é a âncora
            anda, fica = (y, x) if na_ponta[0] else (x, y)
        else:
            anda, fica = (y, x) if x[2] is None or (y[2] and _comprimento(y[2]) <= _comprimento(x[2])) else (x, y)
        if anda[2] is None:                         # vértice próprio: quem anda é a viga que chega nele
            anda = next((n for n in _nos_da_viga(v, vigas) if n[2] and math.dist(n[1], anda[1]) <= 0.1), None)
            if anda is None or anda is fica:
                continue
        w, d = anda[2], (fica[1][0] - anda[1][0], fica[1][1] - anda[1][1])
        pontas = [k for k in (0, len(w["pontos"]) - 1) if math.dist(w["pontos"][k], anda[1]) <= TOL_NO]
        if not pontas:                              # inteira, só de lado: ao longo do eixo ela soltaria as próprias pontas
            a, b = min(zip(w["pontos"], w["pontos"][1:]), key=lambda t: _dist_segmento(anda[1], *t))
            u = ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b))
            ao_longo = d[0] * u[0] + d[1] * u[1]
            d = (d[0] - ao_longo * u[0], d[1] - ao_longo * u[1])
        _levar(w, [(q[0] + d[0], q[1] + d[1]) if not pontas or k in pontas else q for k, q in enumerate(w["pontos"])], vigas, pilares, [v], fica[1])
        avisos.append(f"{planta}, {w['nome']}: {'ponta' if pontas else 'eixo'} a {math.hypot(*d):.1f} cm do nó vizinho na "
                      f"{v['nome']}, levada até ele: o TQS para com vão tão curto (D-3795)")
    for v in vigas:
        for x, y in pairwise(_nos_da_viga(v, vigas)):
            if 0.1 < y[0] - x[0] < TOL_VAO_CURTO_CM and not _no_pilar(*x[1], pilares) and not _no_pilar(*y[1], pilares):
                avisos.append(f"{planta}, {v['nome']}: ficou um vão de {y[0] - x[0]:.1f} cm em ({x[1][0]:g}; {x[1][1]:g}); o TQS pode "
                              "parar com ele (D-3795)")
    for a, b in sorted(antes - _pares_que_se_encontram(vigas, pilares)):
        avisos.append(f"{planta}: {a} × {b} deixaram de se encontrar com o ajuste dos vãos curtos; confira no TQS (D-3795)")
    return vigas, avisos


def _pares_que_se_encontram(vigas: list[dict], pilares: list[tuple]) -> set[tuple[str, str]]:
    return {(q[0]["nome"], q[1]["nome"]) for _, pares in _encontros(vigas, pilares) for q in pares}


def _levar(w: dict, pontos: list, vigas: list[dict], pilares: list[tuple], paradas: list[dict],
           destino: tuple) -> None:
    """Troca os pontos da viga e leva junto as pontas, fora de pilar, das vigas que chegam nela, no mesmo lugar do trecho; as vigas
    que chegam nessas também, para nenhum encontro se perder. As `paradas` não andam."""
    trechos = list(zip(w["pontos"], w["pontos"][1:], pontos, pontos[1:]))
    w["pontos"] = pontos
    paradas = [*paradas, w]
    for z in vigas:
        if any(z is x for x in paradas) or int(z.get("nivel_auxiliar") or 0) != int(w.get("nivel_auxiliar") or 0):
            continue
        novos = list(z["pontos"])
        for k in (0, len(novos) - 1):
            q = novos[k]
            tr = next((x for x in trechos if _dist_segmento(q, x[0], x[1]) <= TOL_NO), None)
            if tr and not _no_pilar(*q, pilares) and math.dist(q, destino) > 0.1:      # a que já está no nó de destino fica
                a, b, a2, b2 = tr
                t = min(math.dist(a, q) / (math.dist(a, b) or 1.0), 1.0)
                novos[k] = (a2[0] + t * (b2[0] - a2[0]), a2[1] + t * (b2[1] - a2[1]))
        if max(math.dist(p, q) for p, q in zip(novos, z["pontos"])) > 1e-9:
            _levar(z, novos, vigas, pilares, paradas, destino)


def _comprimento(v: dict) -> float:
    return sum(math.dist(a, b) for a, b in zip(v["pontos"], v["pontos"][1:]))


CARGA_LINEAR_MIN_CM = 1.0


def afastar_linhas_iguais(ops: list[tuple]) -> list[tuple]:
    """D-3796: duas cargas lineares nas mesmas coordenadas param o FXEXTME («Carga linear duplicada nas mesmas
    coordenadas»), também quando são de vigas em níveis auxiliares diferentes, no mesmo eixo (OBRA-13). A repetida encurta
    1 cm em cada ponta, com o valor corrigido para o total ficar igual. A de menos de 1 cm (o resto de um trecho de carga que
    acaba junto do vértice da viga, 0,02 cm na OBRA-6) também para o FXEXTME, sem mensagem: não vai."""
    vistas: dict[tuple, int] = {}
    saida, fora = [], False
    for op in ops:
        if op[0] == "pax" and fora:                     # o nível auxiliar da carga que não foi
            continue
        fora = False
        if op[0] == "carga_linear":
            _, planta, a, b, g, q, adic = op
            chave = (planta, *sorted((tuple(round(z, 1) for z in a), tuple(round(z, 1) for z in b))))
            n = vistas[chave] = vistas.get(chave, -1) + 1
            lado = math.dist(a, b)
            if lado < CARGA_LINEAR_MIN_CM:              # D-3796: pedaço de milímetros num vértice da viga (OBRA-6)
                fora = True
                continue
            if n and lado > 4.0 * n:
                t, f = n / lado, lado / (lado - 2.0 * n)
                ux, uy = (b[0] - a[0]) * t, (b[1] - a[1]) * t
                op = ("carga_linear", planta, (a[0] + ux, a[1] + uy), (b[0] - ux, b[1] - uy), g * f, q * f,
                      tuple((*x[:2], x[2] * f, x[3] * f) for x in adic))
        saida.append(op)
    return saida


def fundacoes_rebaixadas(ops) -> list[tuple[str, str, float]]:
    """D-3030: (planta, fundação, DFS) das que passam do rebaixo que o TQS aceita sem o critério ligado."""
    return [(op[1], op[2], op[3]) for op in ops
            if op[0] == "fundacao_dfs" and op[3] > DFS_FUNDACAO_LIVRE_TQS_CM + 1e-9]


def liberar_rebaixo_fundacao(pasta_tqs, ops) -> list[str]:
    """D-3030: liga no PARFOR.DAT o critério que libera a fundação rebaixada mais de 60 cm, só quando há alguma.
    Devolve as linhas do registro da montagem."""
    fundas = fundacoes_rebaixadas(ops)
    if not fundas:
        return []
    quais = ", ".join(f"{nome} ({pl}, DFS {dfs:g})" for pl, nome, dfs in fundas)
    if _gravar_parfor(pasta_tqs, PARFOR_LIBERA_REBAIXO, "1"):
        return [f"PARFOR.DAT: «{PARFOR_LIBERA_REBAIXO} da fundação» ligado por causa de {quais} (D-3030)"]
    return [f"AVISO: o PARFOR.DAT não tem a linha «{PARFOR_LIBERA_REBAIXO}»; com {quais} a extração de fôrmas do TQS "
            "pode parar: ligue o critério no TQS (D-3030)"]


def _aco():
    """O módulo dos perfis de aço, ao lado deste."""
    aqui = str(Path(__file__).resolve().parent)
    if aqui not in sys.path:
        sys.path.insert(0, aqui)
    import aco_no_tqs
    return aco_no_tqs


def _escada():
    aqui = str(Path(__file__).resolve().parent)
    if aqui not in sys.path:
        sys.path.insert(0, aqui)
    import escadas_no_tqs
    return escadas_no_tqs


def _completar_ldf(dados: dict, perfis: list[dict], com_escada: list[tuple[int, dict]]):
    """O que entra no texto de cada planta entre a extração e as fôrmas: as tabelas do aço (MET.21d) e a escada inteira (D-3871)."""
    escadas = {p["nome"]: (indice, p) for indice, p in com_escada}

    def completar(planta: str, texto: str) -> str:
        if perfis:
            texto = _aco().completar_ldf(texto, perfis)
        if planta in escadas:
            indice, p = escadas[planta]
            texto = _escada().completar_ldf(texto, p, indice)
        return texto
    return completar


def _perfis(dados: dict) -> list[dict]:
    tem = any(v.get("perfil") for p in dados["plantas"] for v in p["vigas"]) or any(
        lc.get("perfil") for p in dados.get("pilares", ()) for lc in p["lances"])
    return _aco().perfis_do_pacote(dados) if tem else []


def plano(dados: dict) -> tuple[list[tuple], list[str]]:
    """Operações em ordem (tuplas com nome e parâmetros, nas unidades do Modelador) e avisos."""
    if dados.get("formato") != "estructo-ida-tqs":
        raise ValueError("não é um pacote de ida do Estructo (ida.json)")
    casos = {c["nome"]: c.get("natureza", "") for c in dados.get("casos", ())}
    grelha = casos_de_grelha(dados)
    avisos = list(dados.get("avisos", ()))
    ops: list[tuple] = []
    # MET.21d (D-3079): antes de cada pilar e viga, o perfil dele (None no concreto), porque os dados atuais do Modelador ficam de um
    # elemento para o outro; o edifício sem aço não ganha operação nenhuma
    aco = bool(_perfis(dados))
    if aco:
        avisos.append(_aco().SEM_CADASTRO)
    ordem = [p["nome"] for p in dados["plantas"]]
    plantas = []
    for p in dados["plantas"]:                 # D-3795: antes de tudo, porque os cruzamentos e as cargas usam os eixos
        vigas, unidos = unir_nos_proximos(p["vigas"], pilares_da_planta(dados, p["nome"]), p["nome"])
        plantas.append(dict(p, vigas=vigas) if unidos else p)
        avisos += unidos
    dados = dict(dados, plantas=plantas)
    ed = dados.get("edificio", {})
    if ed.get("caa_projeto") or ed.get("cobrimentos"):
        base, variacoes = variacoes_fck_pilares(dados)
        ops.append(("materiais", ed.get("fck_vigas_lajes"), base, variacoes, ed.get("fck_fundacoes"),
                    ed.get("caa_projeto"), tuple(sorted((ed.get("cobrimentos") or {}).items()))))
    if EMPUXO in grelha:
        ops.append(("caso_empuxo", grelha[EMPUXO]))
    if redutores := redutores_por_piso(dados):
        ops.append(("redutores", redutores))
    ops += [("acoes_indiretas", i, p["nome"], p["acoes_indiretas"]) for i, p in enumerate(dados["plantas"])
            if p.get("acoes_indiretas")]
    for c in dados.get("casos", ()):
        if c["nome"] not in ("G", "Q"):
            ops.append(("caso", grelha[c["nome"]], c["nome"], _variavel(casos, c["nome"]),
                        tuple(c["psi"]) if c.get("psi") else None))
    for p in dados["plantas"]:
        ops.append(("planta", p["nome"], p["pe_direito"], p["classe"], p["repeticoes"], p.get("fck")))
    for i, p in enumerate(dados["plantas"]):
        # PB.6 (D-1174): níveis auxiliares do Estructo = pisos auxiliares (PAX) da planta no TQS. Hipótese: o PAX n do
        # elemento (`auxiliaryFloor`, o «PAX n» do LDF) é o índice n − 1 da lista de rebaixos (m) da planta
        if p.get("niveis_auxiliares") and not p.get("escadas_ldf"):          # os da escada inteira entram depois (D-3871)
            ops.append(("pisos_auxiliares", i, p["nome"],
                        tuple((n["numero"], round(n["desnivel"] / 100.0, 6)) for n in p["niveis_auxiliares"])))
        if p.get("protendido"):
            ops.append(("protendido", i, p["nome"]))
    sobre_fundacao = {(p["nome"], n) for p in dados["plantas"] for fu in p.get("fundacoes", ())
                      for n in fu.get("pilares", ())}
    nascem_em_laje: dict[str, list[tuple]] = {}   # D-1720: planta → (pilar, centro) dos que nascem em laje
    for pil in ordem_de_criacao(dados):
        num, tit = numero_e_titulo(pil["nome"], "P")
        if pil.get("titulo") and num:
            tit = pil["titulo"]          # PB.8c: o título próprio do TQS ('PB1' do P901) volta com o número
        trechos = trechos_do_pilar(pil, ordem)
        nasce_em = pil.get("nasce_em", "")
        # PB.2d (rodada 05/12/2026): pilar «nascendo em fundação» na planta mais baixa sem fundação embaixo derruba a
        # extração gráfica (FXEXTME) da planta; vai vinculado no solo, com aviso
        if (nasce_em == NASCE_EM_FUNDACAO and trechos and ordem and trechos[0]["plantas"][0] == ordem[0]
                and (ordem[0], pil["nome"]) not in sobre_fundacao):
            nasce_em = "Vinculado no solo"
            avisos.append(f"{pil['nome']}: marcado para nascer em fundação, mas não há sapata ou bloco sob ele em "
                          f"{ordem[0]}; vai vinculado no solo (a extração gráfica do TQS para sem o apoio)")
        # Um pilar só no TQS, com uma seção por trecho (ColumnCreateSection): lançado como pilar novo, o trecho de cima
        # ganhava outro número e nascia sem fundação (1ª rodada na V26, 29/11/2026; D-681, hipótese).
        topo = trechos[-1]["plantas"][-1] if trechos else ""
        acima = nasce_em == NASCE_EM_FUNDACAO and trechos and ordem and trechos[0]["plantas"][0] != ordem[0]
        for k, t in enumerate(trechos):
            # poligonal (pilar em L, U, T ou polígono): vértices relativos ao centro, que é o ponto de inserção
            # (hipótese D-681 a conferir no TQS: Polygon() da seção em coordenadas locais da inserção)
            rel = (tuple((round(x - t["centro"][0], 4), round(y - t["centro"][1], 4)) for x, y in t["poligono"])
                   if t["secao"] == "P" else None)
            if aco:
                ops.append(("perfil", t.get("perfil")))
            centro = _aco().insercao(t["perfil"], t["angulo"], t["centro"]) if t.get("perfil") else tuple(t["centro"])
            ops.append(("pilar", t["plantas"][0], pil["nome"], num, tit, t["secao"], t["b"], t["h"], t["angulo"],
                        centro, t["plantas"][0], t["plantas"][-1], pil.get("trabalho", ""), k, topo, rel,
                        "Vinculado no solo" if acima and (trechos[0]["plantas"][0], pil["nome"]) not in sobre_fundacao
                        else nasce_em, bool(pil.get("inclinado"))))
        if acima:
            # PB.8b (OBRA-3, P103 «NAS AP2» na 02-SUPERIOR, sobre o P2; D-1250): o pilar que nasce em pilar acima da
            # planta de fundação. Com columnStarts 2 e sem mais nada, o lote perdia o nó da V304 no P103 e o FXEXTME
            # parava; com «nasce em viga» ia até o fim. Hipótese: falta `ColumnDetailing.canStartOutOfFoundation` 1
            # («pode nascer fora do piso fundação»)
            ops.append(("pilar_fora_fundacao", pil["nome"]))
            # D-3791: com o pilar já marcado «nasce em pilar», as interseções da planta em que ele morre perdem o nó da viga
            # nele (V304 × P103 da OBRA-3, V203 × P107 da OBRA-11) e o FXEXTME para; a marca vai depois dos nós, no fim
            if (trechos[0]["plantas"][0], pil["nome"]) not in sobre_fundacao:
                ops.append(("pilar_nasce_em_pilar", pil["nome"]))
        if nasce_em == "Laje" and trechos and pil.get("nasce"):
            nascem_em_laje.setdefault(pil["nasce"], []).append((pil["nome"], tuple(trechos[0]["centro"])))
        if pil.get("dft"):                     # PB.8b (D-1252): rebaixo do topo («DFT» no LDF)
            ops.append(("pilar_topo", pil["nome"], float(pil["dft"])))
        if pil.get("dfs"):                     # BR.4 (D-1406): base rebaixada da estaca broca («DFS» no LDF)
            ops.append(("pilar_base", pil["nome"], float(pil["dfs"])))
        if pil.get("ficticio") or pil.get("detalhar") is False:
            # PB.6 (D-1174): `ColumnDetailing.isFictitious` e `isDetailable` no pilar criado
            ops.append(("pilar_detalhe", pil["nome"], bool(pil.get("ficticio")), pil.get("detalhar", True) is not False))
        if pil.get("cortina"):
            # PB.7b (D-1176): `ColumnDetailing.isCurtain` («Simula cortina»)
            ops.append(("pilar_cortina", pil["nome"], True, False))
        if pil.get("solo"):
            # rodada EST-PB7BQ: a API do TQS V26 não tem a exposição do pilar (o ColumnDetailing só tem `isCurtain`)
            avisos.append(f"{pil['nome']}: pilar em contato com o solo no Estructo; a API do TQS não tem esse dado do "
                          "pilar, marque à mão no TQS se precisar (D-1176)")
        repetidas = [p["nome"] for p in dados["plantas"] if p.get("repeticoes", 1) > 1]
        if pil.get("inclinado") and any(n in repetidas for t in trechos for n in t["plantas"]):
            avisos.append(f"{pil['nome']}: pilar inclinado em planta repetida ({', '.join(repetidas)}): o TQS guarda "
                          "uma seção por planta, no ponto do primeiro nível dela (D-1172)")
        if pil.get("inclinado"):
            avisos.append(f"{pil['nome']}: pilar inclinado vai com uma seção por planta no ponto de inserção do nível "
                          "dela e a seção transversal do Estructo (hipótese D-1172, confira no TQS)")
    for p in dados["plantas"]:
        for a in p.get("apoios_planta", ()):
            num, tit = numero_e_titulo(a["nome"], "P")
            ops.append(("apoio_planta", p["nome"], a["nome"], num, tit, a["secao"], a["b"], a["h"], a["angulo"],
                        tuple(a["centro"]), tuple(a["ela"]), tuple(a["cml"]), bool(a["ficticio"]), bool(a["detalhar"])))
    # PB.2: fundações depois dos pilares (o número dos pilares fica com eles; a fundação vai só com o título)
    for p in dados["plantas"]:
        for fu in p.get("fundacoes", ()):
            ops.append(fundacao(p["nome"], fu))
            if fu.get("dfs"):
                # PB.8 (sonda da rodada 9): o DFS da fundação no TQS é o ColumnDetailing.baseRecess (DFSPIL) do
                # «pilar» da fundação e dos pilares que nascem nela (LDF: «P8020 … DFS 60», «P20 … HFUN 70 DFS 60»); o
                # foundationsTopFaceRecess é dado atual global e não fica no objeto
                ops.append(("fundacao_dfs", p["nome"], fu["nome"], float(fu["dfs"]), tuple(fu.get("pilares", ()))))
    for p in dados["plantas"]:
        livres = _numeros_livres(v["nome"] for v in p["vigas"])
        for v in p["vigas"]:
            num, tit = numero_e_titulo(v["nome"], "V")
            if not num:                     # PB.2b: número 0 derruba o FXEXTME (VA1 na Fundação, rodada PB.2)
                num = next(livres)
            itens = [(c["caso"], c["valor"]) for c in v.get("cargas", ()) if c.get("trecho") is None]
            g, q = _soma(itens, casos)
            if aco:
                ops.append(("perfil", v.get("perfil")))
            ops.append(("viga", p["nome"], v["nome"], num, tit, tuple(tuple(x) for x in v["pontos"]), v["b"], v["h"],
                        v.get("dfs", 0.0), g, q, _adicionais(itens, casos, grelha)))
            if v.get("nivel_auxiliar"):
                ops.append(("pax", p["nome"], "viga", v["nome"], int(v["nivel_auxiliar"])))
            if v.get("cortina") or v.get("solo"):           # PB.7: «Simula cortina» e contato com o solo
                # logo depois da viga: o Montador grava no último objeto criado, e _viga_pb5 cria cargas
                ops.append(("viga_detalhe", p["nome"], v["nome"], bool(v.get("cortina")), bool(v.get("solo"))))
            if v.get("divisor_torcao") or v.get("divisor_flexao") or v.get("compat"):
                # PB.8b (D-1252): «TOR»/«FLE»/«COMPAT» do LDF; também logo depois da viga (último objeto criado)
                ops.append(("viga_inercia", p["nome"], v["nome"], v.get("divisor_torcao"), v.get("divisor_flexao"),
                            bool(v.get("compat"))))
            if v.get("protendida"):
                ops.append(("viga_protendida", p["nome"], v["nome"]))
            if v.get("transicao"):
                # D-1624: «Considerar como viga de transição» (BeamBond.transferGirder 1 sim, 2 não), no último objeto
                ops.append(("viga_transicao", p["nome"], v["nome"], int(v["transicao"])))
            ops += _viga_pb5(p["nome"], v, casos, grelha, avisos)
        ops += _contencoes(dados, p, avisos)
        # PB.7b (rodada EST-PB7B, variantes P e C): a viga-cortina/de coroamento entra nos cruzamentos como as outras;
        # sem isso a V9 que termina na CE1 deixou o nó solto («18N») e o FXEXTME do Piso 2 parou
        contencoes = [{"nome": c["nome"], "pontos": c["pontos"], "b": c["b"], "h": c["h"], "apoios": [], "contencao": True}
                      for c in (*p.get("muros", ()), *p.get("cortinas", ()))]
        cantos: list = []
        for x, y, recebe, apoia in cruzamentos([*p["vigas"], *contencoes], p["nome"], avisos,
                                               pilares_da_planta(dados, p["nome"]), cantos):
            if recebe:
                ops.append(("cruzamento", p["nome"], (x, y), recebe, apoia))
        for x, y, va, vb in cantos:
            ops.append(("canto", p["nome"], (x, y), va, vb))
        # PB.8 (OBRA-3, V304 × P103): pilar que morre nesta planta; o nó da viga nele vai «apoia em pilar» (D-1179)
        morrem = [q[3] for q, pil in zip(pilares_da_planta(dados, p["nome"]), _lances_da_planta(dados, p["nome"]))
                  if pil["morre"] == p["nome"] and q[3]]
        if morrem:
            ops.append(("pilares_que_morrem", p["nome"], tuple(tuple(map(tuple, c)) for c in morrem)))
        # PB.8 (D-1178): contornos auxiliares nos bordos livres das lajes (uma vez cada, mesmo se dois lajes o
        # dividem) e as interseções refeitas antes das lajes, para o CreateSlab achar o contorno fechado
        feitos = set()
        for lj in p["lajes"]:
            for a, b in lj.get("bordos_livres", ()):
                chave = tuple(sorted((tuple(round(x, 1) for x in a), tuple(round(x, 1) for x in b))))
                ops.append(("contorno_livre", p["nome"], lj["nome"], tuple(a), tuple(b), chave in feitos))
                feitos.add(chave)
        if feitos:
            ops.append(("intersecoes", p["nome"]))
        for lj in p["lajes"]:
            num, tit = numero_e_titulo(lj["nome"], "L")
            g, q = _soma(lj.get("cargas", {}).items(), casos)
            adic = _adicionais(lj.get("cargas", {}).items(), casos, grelha)
            # R1 das rodadas de validação (29/11/2026): o TQS calculou com 0,10 e 0,15 tf/m² as cargas de 0,101972 e
            # 0,152957 (1 e 1,5 kN/m²), conferido pela soma das cargas verticais; ele guarda a carga de laje com duas
            # casas
            for caso, v in (("G", g), ("Q", q), *((f"caso {k}", a + b) for _, k, a, b in adic)):
                if abs(v * 100 - round(v * 100)) > 1e-6:
                    avisos.append(f"{p['nome']}, {lj['nome']}: carga {caso} {v:.4f} tf/m² vai arredondada para "
                                  f"{round(v, 2):.2f} no TQS (ele guarda duas casas); para comparar, use valores "
                                  "redondos em tf/m²")
            nerv = lj.get("nervura")
            # PB.8 (rodada 8): o contorno da laje, para a montagem não criar as cargas dentro de uma laje que não nasce
            ops.append(("laje_contorno", p["nome"], lj["nome"], tuple(tuple(q_) for q_ in lj.get("contorno", ()))))
            ops.append(("laje", p["nome"], lj["nome"], num, tit, tuple(lj["ponto"]), lj["espessura"],
                        lj.get("rebaixo", 0.0), g, q, nerv, adic))
            apoiados = [n for n, (x, y) in nascem_em_laje.get(p["nome"], ())
                        if _dentro(x, y, [tuple(q_) for q_ in lj.get("contorno", ())])]
            if apoiados:
                # D-1720 (VI.5, rodada EST-VI5-MACICA no TQS V26): com um pilar «nasce em laje» sobre uma laje que
                # não é plana, o FXEXTME (extração de fôrmas) da planta cai sem mensagem; com `flatSlab` 1 na laje de
                # apoio processa (conferido nos dois sentidos na mesma rodada)
                ops.append(("laje_plana", p["nome"], lj["nome"], tuple(apoiados)))
            if lj.get("base_elastica"):
                # BE.2 (D-2093): laje sobre base elástica, «BEL k, kx, ky» = SlabGrid.elstBase/elstBaseT?Spring (tf/m
                # por nó; TQSModel.py 2.1.7, classe SlabGrid, CGreLaj), na laje recém-criada
                ops.append(("laje_base_elastica", p["nome"], lj["nome"],
                            *(float(x) for x in lj["base_elastica"][:3])))
            if lj.get("estacas"):
                # SE.5g (D-2853): a API não cria estaca de radier; `estacas_radier.py` as insere pelo comando do Modelador
                ops.append(("estacas_radier", p["nome"], lj["nome"], tuple(lj["estacas"])))
            if lj.get("nivel_auxiliar"):
                ops.append(("pax", p["nome"], "laje", lj["nome"], int(lj["nivel_auxiliar"])))
            for furo in lj.get("furos", ()):
                ops.append(("furo", p["nome"], lj["nome"], tuple(tuple(q_) for q_ in furo)))
            for cap in (nerv or {}).get("capiteis", ()):
                ops.append(("capitel", p["nome"], lj["nome"], tuple(tuple(q_) for q_ in cap),
                            nerv["capa"] + nerv["altura"]))
            for cap in lj.get("capiteis_macica", ()):
                # VI.11e (D-2460): capitel da maciça lisa com a espessura total dele (dropPanelThickness, cm)
                ops.append(("capitel", p["nome"], lj["nome"], tuple(tuple(q_) for q_ in cap),
                            float(lj["espessura_capitel"])))
        for lj, h in lajes_em_balanco_finas(p["lajes"]):
            avisos.append(f"{p['nome']}, {lj}: laje em balanço com h = {h:g} cm, abaixo do mínimo de "
                          f"{BALANCO_MIN_TQS_CM:g} cm do critério do TQS: o FXEXTME para com «erro inesperado» "
                          "(D-1522); se o edifício de origem tinha o critério menor, monte com --balanco-min")
        # PB.5: abertura (shaft, furo em laje) como furo de laje do TQS (CreateSlabOpening, tipo 0 «Shaft», normal)
        for a in p.get("aberturas", ()):
            ops.append(("furo", p["nome"], f"{a['laje']} (abertura {a['nome']})",
                        tuple(tuple(q_) for q_ in a["contorno"])))
        # PB.5: furo horizontal em viga (CreateBeamOpening pelo centro em planta no eixo, referência no topo)
        for fv in p.get("furos_viga", ()):
            outras = [v["nome"] for v in p["vigas"] if v["nome"] != fv["viga"] and any(
                _dist_segmento(fv["centro"], a, b) <= v["b"] / 2 for a, b in zip(v["pontos"], v["pontos"][1:]))]
            if outras:
                # rodada PB.5: o TQS não criou o furo no cruzamento da V5 com a V9, sem erro nenhum
                avisos.append(f"{p['nome']}, furo {fv['nome']} da {fv['viga']}: no cruzamento com {', '.join(outras)}; "
                              "o TQS não cria furo ali (rodada PB.5): mude a posição ou lance à mão")
            ops.append(("furo_viga", p["nome"], fv["viga"], fv["nome"], tuple(fv["centro"]),
                        fv["largura"], fv["altura"], fv["topo"], 1 if fv.get("formato") == "Circular" else 0))
        for c in _distribuidas_juntas(p.get("cargas", ())):
            item = c.get("itens") or [(c["caso"], c.get("fz", c.get("valor", 0.0)))]
            g, q = _soma(item, casos)
            adic = _adicionais(item, casos, grelha, "FZ" if c["tipo"] == "concentrada" else "")
            if c["tipo"] == "concentrada":
                # PB.1: FX, FY, MX e MY no mesmo ponto (TPLOAD_FORCFX…FORCMY; mesmo sinal do Estructo, D-462,
                # hipótese D-1113 a conferir na rodada), no caso de grelha da parcela
                for comp in ("FX", "FY", "MX", "MY"):
                    adic += _componente(c, comp, casos, grelha)
                ops.append(("carga_concentrada", p["nome"], tuple(c["ponto"]), g, q, adic))
            elif c["tipo"] == "linear":
                for a, b in zip(c["pontos"], c["pontos"][1:]):
                    ops.append(("carga_linear", p["nome"], tuple(a), tuple(b), g, q, adic))
                    if c.get("nivel_auxiliar"):              # PB.6: ponta de escada num piso auxiliar
                        ops.append(("pax", p["nome"], "carga", c.get("escada", ""), int(c["nivel_auxiliar"])))
            else:
                for caso, v in (("G", g), ("Q", q), *((f"caso {k}", a + b) for _, k, a, b in adic)):
                    if abs(v * 100 - round(v * 100)) > 1e-6:          # D-1110, como a carga de laje acima
                        avisos.append(f"{p['nome']}, {c.get('nome') or 'carga por área'}: carga {caso} {v:.4f} tf/m² "
                                      f"pode ir arredondada para {round(v, 2):.2f} no TQS (D-1110)")
                ops.append(("carga_area", p["nome"], tuple(tuple(x) for x in c["poligono"]), g, q, adic,
                            c.get("nome", "")))
    curtas = [op for op in ops if op[0] == "carga_linear" and math.dist(op[2], op[3]) < CARGA_LINEAR_MIN_CM]
    avisos += [f"{op[1]}: carga linear de {math.dist(op[2], op[3]):.2f} cm em ({op[2][0]:g}; {op[2][1]:g}) não vai: o TQS para "
               "com ela (D-3796)" for op in curtas]
    return afastar_linhas_iguais(ops), avisos


def no_eixo(pontos, s: float) -> tuple[float, float]:
    """Ponto da polilinha (cm) na abscissa s (cm) a partir do 1º ponto; fora dela, a ponta mais próxima."""
    s = max(0.0, s)
    for a, b in zip(pontos, pontos[1:]):
        lado = math.dist(a, b)
        if s <= lado + 1e-9 and lado > 0:
            t = s / lado
            return (round(a[0] + t * (b[0] - a[0]), 4), round(a[1] + t * (b[1] - a[1]), 4))
        s -= lado
    return tuple(pontos[-1])


def pedacos_do_trecho(pontos, s0: float, s1: float) -> list[tuple[tuple, tuple]]:
    """PB.5: o trecho [s0, s1] (cm ao longo do eixo) partido nos vértices: [(início, fim), ...] de cada pedaço reto, para
    a carga linear do TQS (CreateLinearyDistributedLoad, uma reta por carga)."""
    marcos, acum = [s0], 0.0
    for i, (a, b) in enumerate(zip(pontos, pontos[1:])):
        acum += math.dist(a, b)
        if i + 2 >= len(pontos):
            break
        c = pontos[i + 2]
        # PB.8 (rodada 9, V116 da OBRA-1): vértice sem mudança de direção (nó no meio de um eixo reto) não parte a
        # carga; partida, o TQS perdeu o pedaço de 7 cm junto ao pilar (o original tem uma reta só, 23 → 132 cm)
        e, f = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
        reto = abs(e[0] * f[1] - e[1] * f[0]) <= 1e-6 * max(math.hypot(*e) * math.hypot(*f), 1e-12) and \
            e[0] * f[0] + e[1] * f[1] > 0
        if s0 + 1e-6 < acum < s1 - 1e-6 and not reto:
            marcos.append(acum)
    marcos.append(s1)
    return [(no_eixo(pontos, a), no_eixo(pontos, b)) for a, b in zip(marcos, marcos[1:]) if b - a > 1e-6]


def _viga_pb5(planta: str, v: dict, casos, grelha, avisos: list[str]) -> list[tuple]:
    """PB.5: o que a viga leva além da seção geral: seção e DFS por trecho (D-798; `Beam.SetSegmentBeamGeometryDefined`,
    exemplo TSTMODEL1), a rampa (o TQS V26 não cria viga inclinada pela API: vai horizontal com o DFS do início e o DFS
    do fim na seção variável, que o TQS só usa no 3D; hipótese D-1172) e a carga em trecho (carga linear do TQS sobre o
    eixo, `TPLOAD_CARLIN`, partida nos vértices)."""
    ops: list[tuple] = []
    geral = (v["b"], v["h"], v.get("dfs", 0.0), 0.0)
    trechos = [t for t in ((t["trecho"], t["b"], t["h"], t["dfs"], t.get("exc", 0.0)) for t in v.get("trechos", ()))
               if t[1:] != geral]
    if trechos:
        ops.append(("viga_trechos", planta, v["nome"], tuple(tuple(x) for x in v["pontos"]), tuple(trechos)))
    # D-1622: inércia própria do trecho («INE» do LDF), depois dos trechos de seção (mesma passada de interseções)
    inercias = tuple((t["trecho"], tuple(sorted(t["inercia"].items()))) for t in v.get("trechos", ())
                     if t.get("inercia"))
    if inercias:
        ops.append(("viga_inercia_trechos", planta, v["nome"], tuple(tuple(x) for x in v["pontos"]), inercias))
    # AT.2 (D-2293): articulação em trecho (e o engaste parcial das pontas), no nó do TQS mais perto do apoio
    arts = tuple((a["s"], a["lado"], *(float(a.get(r, 1.0)) for r in RESTRICOES_ARTICULACAO))
                 for a in v.get("articulacoes", ()))
    if arts:
        ops.append(("viga_articulacoes", planta, v["nome"], tuple(tuple(x) for x in v["pontos"]), arts))
    if v.get("dfs_fim") is not None and abs(v["dfs_fim"] - v.get("dfs", 0.0)) > 1e-6:
        ops.append(("viga_rampa", planta, v["nome"], v["b"], v["h"], v.get("dfs", 0.0), v["dfs_fim"]))
        avisos.append(f"{planta}, {v['nome']}: viga inclinada (DFS {v.get('dfs', 0.0):g} → {v['dfs_fim']:g} cm) vai "
                      "horizontal com o DFS do início; a API do TQS V26 não cria viga inclinada (o DFS do fim fica na "
                      "seção variável, só no 3D do TQS; D-1172)")
    # rodada EST-PB6C: duas cargas lineares no mesmo trecho da mesma viga (a G e a Q da ponta da escada) derrubam o
    # FXEXTME; as do mesmo trecho vão num objeto só, com a permanente e a acidental juntas
    por_trecho: dict[tuple, list] = {}
    for c in v.get("cargas", ()):
        if c.get("trecho") is not None:
            por_trecho.setdefault((round(c["trecho"][0], 4), round(c["trecho"][1], 4)), []).append(
                (c["caso"], c["valor"]))
    for (s0, s1), item in por_trecho.items():
        g, q = _soma(item, casos)
        for a, b in pedacos_do_trecho(v["pontos"], s0, s1):
            ops.append(("carga_linear", planta, a, b, g, q, _adicionais(item, casos, grelha)))
            if v.get("nivel_auxiliar"):                     # PB.6: a carga no piso auxiliar da viga
                ops.append(("pax", planta, "carga", v["nome"], int(v["nivel_auxiliar"])))
    return ops


def geometria_por_no(pontos, trechos, nos) -> list[tuple[int, float, float, float, float]]:
    """PB.5: os trechos da viga no TQS (nó k → nó k+1, contando os nós das interseções) que têm seção ou DFS próprios:
    [(k, b, h, dfs, exc), ...]. Cada trecho do TQS é casado ao trecho do eixo do Estructo (`pontos`, cm) que contém o meio
    dele; `trechos` = [(i, b, h, dfs, exc)] só dos trechos do Estructo diferentes da geometria geral. A excentricidade é
    positiva à direita do sentido da viga (D-2927): troca de sinal quando o TQS guardou a viga no outro sentido."""
    por = {i: (b, h, d, e) for i, b, h, d, e in trechos}
    saida = []
    for k, (a, b) in enumerate(zip(nos, nos[1:])):
        meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        i = min(range(len(pontos) - 1), key=lambda j: _dist_segmento(meio, pontos[j], pontos[j + 1]))
        if i in por:
            largura, altura, dfs, exc = por[i]
            (x0, y0), (x1, y1) = pontos[i], pontos[i + 1]
            contrario = (x1 - x0) * (b[0] - a[0]) + (y1 - y0) * (b[1] - a[1]) < 0
            saida.append((k, largura, altura, dfs, -exc if exc and contrario else exc))
    return saida


# AT.2 (rodadas EST-ART-… no TQS V26): `BeamNode.GetRestraint(ifinal)` do nó k vale para o trecho k → k+1 (0 no início,
# 1 no fim); `BeamRestraint.SetRestraint(irdir, iartic, coef)` com irdir 0 RX torção, 1 RY flexão, 2 RZ flexão lateral,
# 3 FZ translação (força normal, sem fator)
RESTRICOES_ARTICULACAO = ("flexao", "flexao_lateral", "torcao", "translacao")
DIRECAO_RESTRICAO_TQS = {"torcao": 0, "flexao": 1, "flexao_lateral": 2, "translacao": 3}


def restricoes_por_no(pontos, articulacoes, nos, tolerancia: float = 100.0) -> list[tuple[int, int, int, float]]:
    """AT.2: [(k do nó do trecho, ifinal, irdir, fator)] das articulações da viga. Cada articulação (s em cm ao longo
    de `pontos`, lado, 4 fatores) vai ao nó do TQS (`nos`, cm) mais perto do ponto do eixo em s, a menos de
    `tolerancia`: «inicio» = início do trecho que sai do nó (nó k, ifinal 0), «fim» = fim do trecho que chega (nó k − 1,
    ifinal 1), na ordem dos nós do TQS (viga guardada ao contrário, como na D-1622: os lados trocam). Fator 1 não vai
    (o padrão do TQS); a translação só liga e desliga (abaixo de 0,5 = 0)."""
    saida = []
    if len(nos) < 2:
        return saida

    def perto(q):
        return min(range(len(nos)), key=lambda i: math.dist(q, nos[i]))
    reverso = perto(tuple(pontos[0])) > perto(tuple(pontos[-1]))
    for s, lado, *fatores in articulacoes:
        if reverso:
            lado = "fim" if lado == "inicio" else "inicio"
        x, y = no_eixo(pontos, s)
        k = perto((x, y))
        if math.dist((x, y), nos[k]) > tolerancia:
            continue
        no, ifinal = (k, 0) if lado == "inicio" else (k - 1, 1)
        if not 0 <= no < len(nos) - 1:
            continue
        for nome, f in zip(RESTRICOES_ARTICULACAO, fatores):
            if nome == "translacao":
                f = 0.0 if f < 0.5 else 1.0
            if f < 1.0:
                saida.append((no, ifinal, DIRECAO_RESTRICAO_TQS[nome], round(max(f, 0.0), 4)))
    return saida


def inercia_por_no(pontos, por_trecho, nos) -> list[tuple[int, dict]]:
    """D-1622: os trechos do TQS (nó k → k+1) que recebem a inércia própria de um trecho do Estructo, casados pelo meio
    do trecho como na `geometria_por_no`; `por_trecho` = [(i, ((campo, valor), ...))]."""
    ines = {i: dict(campos) for i, campos in por_trecho}
    return [(k, ines[i]) for k, i, *_ in geometria_por_no(pontos, [(i, i, 0.0, 0.0, 0.0) for i in ines], nos)]


def gravar_inercia(ine, dados: dict) -> None:
    """D-1622: os campos do «INE» do trecho na `BeamInertia` do TQS (formato medido na rodada EST-D1621-INE)."""
    ine.effectiveFlange = 1 if dados.get("mesa", True) else 0
    ine.maxEffectiveFlange = float(dados.get("mesa_max", 0.0))
    ine.fixedEffectiveFlange = float(dados.get("mesa_fixa", 0.0))
    ine.torsionalMomentMode = 1 if dados.get("torcao_propria") else 0
    ine.torsionalMomentDivider = float(dados.get("divisor_torcao", 0.0))
    ine.inertiaMomentDivider = float(dados.get("divisor_flexao", 0.0))


def _dist_segmento(p, a, b) -> float:
    ab = (b[0] - a[0], b[1] - a[1])
    n = ab[0] ** 2 + ab[1] ** 2
    t = 0.0 if n == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1]) / n))
    return math.dist(p, (a[0] + t * ab[0], a[1] + t * ab[1]))


def _componente(c: dict, comp: str, casos, grelha) -> tuple:
    """A componente FX, FY, MX ou MY da carga concentrada como entrada extra (componente, caso de grelha, perm.,
    acid.); a do caso padrão vai no caso 1."""
    v = c.get(comp.lower(), 0.0)
    if not v:
        return ()
    k = grelha.get(c["caso"], 1)
    variavel = _variavel(casos, c["caso"])
    return ((comp, k, 0.0 if variavel else round(v, 6), round(v, 6) if variavel else 0.0),)


def texto_do_plano(ops: list[tuple], avisos: list[str]) -> str:
    linhas = []
    for op in ops:
        tipo = op[0]
        if tipo == "planta":
            linhas.append(f"PLANTA {op[1]}: pé-direito {op[2]:g} m, classe {op[3]}, {op[4]} repetição(ões)")
        elif tipo == "perfil" and op[1]:
            linhas.append(f"  em perfil {op[1]['nome']}, {op[1]['aco']}:")
        elif tipo == "pilar":
            sec = (f"Ø{op[6]:g}" if op[5] == "C" else f"poligonal de {len(op[15])} vértices" if op[5] == "P"
                   else f"{op[6]:g} × {op[7]:g} a {op[8]:g}°")
            linhas.append(f"  {op[1]}: pilar {op[2]} {sec} cm, centro ({op[9][0]:g}; {op[9][1]:g}), "
                          f"de {op[10]} a {op[11]}")
        elif tipo == "viga":
            pts = " → ".join(f"({x:g}; {y:g})" for x, y in op[5])
            linhas.append(f"  {op[1]}: viga {op[2]} {op[6]:g}/{op[7]:g} cm, {pts}, G {op[9]:g} Q {op[10]:g} tf/m"
                          + _texto_adicionais(op[11]))
        elif tipo == "laje":
            linhas.append(f"  {op[1]}: laje {op[2]} h = {op[6]:g} cm pelo ponto ({op[5][0]:g}; {op[5][1]:g}), "
                          f"G {op[8]:g} Q {op[9]:g} tf/m²"
                          + (f", {'treliçada' if op[10].get('trelicada') else 'nervurada'} com "
                             f"{len(op[10]['vazios'])} fôrmas" if op[10] else "") + _texto_adicionais(op[11]))
        elif tipo == "fundacao_dfs":
            linhas.append(f"  {op[1]}: DFS {op[3]:g} cm em {op[2]}" + (f" e {', '.join(op[4])}" if op[4] else ""))
        elif tipo == "contorno_livre":
            if not op[5]:
                linhas.append(f"  {op[1]}: contorno auxiliar da laje {op[2]} ({op[3][0]:g}; {op[3][1]:g}) → "
                              f"({op[4][0]:g}; {op[4][1]:g})")
        elif tipo == "intersecoes":
            linhas.append(f"  {op[1]}: interseções refeitas antes das lajes")
        elif tipo == "furo":
            linhas.append(f"  {op[1]}: furo na laje {op[2]} com {len(op[3])} vértices")
        elif tipo == "capitel":
            linhas.append(f"  {op[1]}: capitel na laje {op[2]} com {len(op[3])} vértices, h = {op[4]:g} cm")
        elif tipo == "carga_concentrada":
            linhas.append(f"  {op[1]}: carga concentrada em ({op[2][0]:g}; {op[2][1]:g}), G {op[3]:g} Q {op[4]:g} tf"
                          + _texto_adicionais(op[5]))
        elif tipo == "carga_area":
            linhas.append(f"  {op[1]}: carga por área {op[6]} em polígono de {len(op[2])} vértices, G {op[3]:g} "
                          f"Q {op[4]:g} tf/m²" + _texto_adicionais(op[5]))
        elif tipo == "materiais":
            variacoes = ", ".join(f"C{f:g} até o piso {ate}" for f, ate in op[3])
            linhas.append(f"MATERIAIS: vigas e lajes C{op[1] or 0:g}, pilares C{op[2] or 0:g}"
                          + (f" ({variacoes})" if variacoes else "") + f", fundações C{op[4] or 0:g}, CAA {op[5]}; "
                          "cobrimentos " + ", ".join(f"{el} {v:g} cm" for el, v in op[6]))
        elif tipo == "caso":
            psi = f", ψ {op[4][0]:g}/{op[4][1]:g}/{op[4][2]:g}" if op[4] else ""
            linhas.append(f"CASO {op[1]} do TQS: «{op[2]}», {'acidental' if op[3] else 'permanente'}{psi}")
        elif tipo == "cruzamento":
            linhas.append(f"  {op[1]}: {op[3]} recebe {op[4]} em ({op[2][0]:g}; {op[2][1]:g})")
        elif tipo == "pilares_que_morrem":
            linhas.append(f"  {op[1]}: {len(op[2])} pilar(es) morrem aqui; nó de viga neles = apoia em pilar")
        elif tipo == "canto":
            linhas.append(f"  {op[1]}: canto {op[3]} × {op[4]} ligado como cruzamento em ({op[2][0]:g}; {op[2][1]:g})")
        elif tipo == "carga_linear":
            linhas.append(f"  {op[1]}: carga linear ({op[2][0]:g}; {op[2][1]:g}) → ({op[3][0]:g}; {op[3][1]:g}), "
                          f"G {op[4]:g} Q {op[5]:g} tf/m" + _texto_adicionais(op[6]))
        elif tipo == "viga_trechos":
            linhas.append(f"  {op[1]}: viga {op[2]}, " + "; ".join(
                f"trecho {i + 1} {b:g}/{h:g} DFS {d:g}" + (f" EXC {e:g}" if e else "") for i, b, h, d, e in op[4]))
        elif tipo == "viga_inercia_trechos":
            linhas.append(f"  {op[1]}: viga {op[2]}, inércia própria nos trechos "
                          + ", ".join(str(i + 1) for i, _ in op[4]))
        elif tipo == "viga_articulacoes":
            linhas.append(f"  {op[1]}: viga {op[2]}, articulação em trecho em " + "; ".join(
                f"s = {a[0]:g} cm ({a[1]}) " + "/".join(f"{f:g}" for f in a[2:]) for a in op[4]))
        elif tipo == "viga_protendida":
            linhas.append(f"  {op[1]}: viga {op[2]} protendida, com interface com o V-PRO")
        elif tipo == "viga_transicao":
            linhas.append(f"  {op[1]}: viga {op[2]} de transição: {'sim' if op[3] == 1 else 'não'}")
        elif tipo == "viga_rampa":
            linhas.append(f"  {op[1]}: viga {op[2]} inclinada, DFS {op[5]:g} → {op[6]:g} cm (seção variável)")
        elif tipo == "pisos_auxiliares":
            linhas.append(f"PISOS AUXILIARES de {op[2]}: " + ", ".join(f"PAX {n} a {d:g} m abaixo" for n, d in op[3]))
        elif tipo == "protendido":
            linhas.append(f"PROTENSÃO ativada em {op[2]} (as RPUs vão pelo editor de lajes protendidas)")
        elif tipo == "pax":
            linhas.append(f"  {op[1]}: {op[2]} {op[3]} no piso auxiliar {op[4]}")
        elif tipo == "laje_plana":
            linhas.append(f"  {op[1]}: laje {op[2]} plana (nela nasce {', '.join(op[3])})")
        elif tipo == "laje_base_elastica":
            linhas.append(f"  {op[1]}: laje {op[2]} sobre base elástica, molas por nó Tz {op[3]:g}, Tx {op[4]:g}, "
                          f"Ty {op[5]:g} tf/m")
        elif tipo == "estacas_radier":
            linhas.append(f"  {op[1]}: {len(op[3])} estacas no radier {op[2]} ({', '.join(e['nome'] for e in op[3])}), pelo Modelador")
        elif tipo == "apoio_planta":
            linhas.append(f"  {op[1]}: {op[2]} {op[6]:g}×{op[7]:g}, fundação com apoio elástico só na planta, molas do "
                          f"pórtico {op[10]}, da grelha {op[11]} (tf/m, tf·m/rad)")
        elif tipo == "pilar_cortina":
            linhas.append(f"  pilar {op[1]}: simula cortina")
        elif tipo == "pilar_fora_fundacao":
            linhas.append(f"  pilar {op[1]}: nasce em pilar acima da fundação (pode nascer fora do piso fundação)")
        elif tipo == "pilar_nasce_em_pilar":
            linhas.append(f"  pilar {op[1]}: passa a nascer em pilar depois dos nós das vigas (D-3791)")
        elif tipo == "pilar_detalhe":
            linhas.append(f"  pilar {op[1]}: fictício {'sim' if op[2] else 'não'}, detalhável {'sim' if op[3] else 'não'}")
        elif tipo == "viga_detalhe":
            linhas.append(f"  {op[1]}: viga {op[2]}" + (" simula cortina," if op[3] else "")
                          + (" em contato com o solo" if op[4] else ""))
        elif tipo == "caso_empuxo":
            linhas.append(f"CASO {op[1]} do TQS: EMPU (empuxo), ligado com um caso")
        elif tipo == "acoes_indiretas":
            linhas.append(f"  {op[2]}: ações indiretas (°C) " + ", ".join(f"{k} {v}" for k, v in op[3].items()))
        elif tipo == "redutores":
            linhas.append("REDUTORES de sobrecarga por piso (pilares e fundações): "
                          + ", ".join(f"piso {k} {r:g}" for k, r in op[1]))
        elif tipo == "empuxo":
            linhas.append(f"  {op[1]}: empuxo {'do muro ' if len(op) == 7 else ''}{op[3]} de {op[2]} a {op[1]}, ({op[4][0]:g}; {op[4][1]:g}) → "
                          f"({op[5][0]:g}; {op[5][1]:g}), {op[6][0]:g} → {op[6][1]:g} tf/m² (base → topo)"
                          + (f", acidental {op[7][0]:g} → {op[7][1]:g}" if len(op) > 7 and any(op[7]) else ""))
        elif tipo == "furo_viga":
            linhas.append(f"  {op[1]}: furo {op[3]} na viga {op[2]}, centro ({op[4][0]:g}; {op[4][1]:g}), "
                          f"{'Ø' + format(op[5], 'g') if op[8] else format(op[5], 'g') + ' × ' + format(op[6], 'g')} "
                          f"cm, a {op[7]:g} cm do topo")
    linhas += [f"AVISO: {a}" for a in avisos]
    return "\n".join(linhas)


def _texto_adicionais(adic) -> str:
    return "".join(f"; {comp + ' ' if comp else ''}caso {k}: G {g:g} Q {q:g}" for comp, k, g, q in adic)


# --- execução no TQS (só com --gravar) -------------------------------------------------------------------------------

# categoria de rugosidade da NBR 6123 como o TQS guarda (I..V = 1..5): o CARRPOR.DAT que o próprio TQS gravou no
# Mod-Padrão (categoria IV) traz 4; com 0..3 a rodada base de 29/11/2026 saiu na III (CARRPOR «3 // Rugosidade»)
FORMA_CATALOGO_TQS = ("Atex", "Atex 800 Capa 5 H 25")   # D-992: existe no FABNER.DAT do modelo-padrão (29/11/2026)
# a mesma fôrma no FABNER.DAT de fábrica (V26.8, edifício criado com --limpos) e a de nervuras numa direção só (VI.11e3e2)
FORMA_CATALOGO_FABRICA = ("Atex", "Atex 800 Capa 5.0 H 25.0")
FORMA_CATALOGO_UNI = ("Atex", "Atex 800U Capa 5.0 H 25.0")
RUGOSIDADE_TQS = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5}


class Montador:
    """Traduz as operações do plano em chamadas do pacote `TQS` (TQSBuild e TQSModel, V26)."""

    def __init__(self, TQSBuild, TQSModel, log=print, criterios_comparacao: bool = True, modelo_iv: bool = True):
        self.B, self.M, self.log = TQSBuild, TQSModel, log
        self.criterios_comparacao = criterios_comparacao
        self.modelo_iv = modelo_iv        # False com --limpos: o modelo estrutural fica o padrão do TQS
        # PB.6 (rodada EST-PB6, 06/12/2026): o TQSBuild aceita o PAX em memória, mas o SaveAs não o grava; sem PAX no
        # disco, a viga posta nele some no modelador e a carga nela derruba o FXEXTME. `pax_gravado` diz se a
        # releitura depois do SaveAs achou os pisos; sem eles, o elemento do nível vai no nível da planta com o rebaixo
        # do nível somado ao seu (D-1174)
        self.pax_gravado: dict[str, bool] = {}
        self.desnivel_pax: dict[tuple[str, int], float] = {}           # (planta, k) → m
        # rodada EST-PB6B (06/12/2026): com o PAX gravado (planta «com elementos inclinados») o FXEXTME da planta para,
        # mesmo sem nada no PAX. Padrão: o nível auxiliar vai como rebaixo no nível da planta (`_pax_no_rebaixo`);
        # `--pax-na-api` lança os pisos auxiliares pela API, para as sondas (D-1174)
        self.pax_na_api = False
        self._contornos: dict[tuple, list] = {}          # PB.8: contornos auxiliares por (planta, laje)
        self._lajes_falhas: set[tuple] = set()
        self._contorno_laje: dict[tuple, list] = {}
        self._lajes: dict[tuple, object] = {}             # D-1720: (planta, laje) → Slab criado

    RAIZ_PADRAO = Path(r"C:\TQS")

    def raiz(self) -> Path:
        """Pasta raiz dos edifícios, absoluta. Na rodada PB.1 o `BuildingRoot()` devolveu '' e o pacote TQS muda a pasta
        atual, então o caminho relativo apontava para outro lugar: sem raiz, vale a pasta padrão do TQS."""
        r = self.B.BuildingRoot() or ""
        return Path(r).resolve() if r else self.RAIZ_PADRAO

    def edificio(self, nome: str, modelo: str, plantas: list[tuple], analise: dict | None = None,
                 criterios: list[tuple] = ()) -> None:
        B = self.B
        raiz = self.raiz()
        if (raiz / nome).exists():
            raise FileExistsError(f"já existe {raiz / nome}; nada foi gravado")
        ed = B.Building()
        ed.file.SuppressMessages(1)
        if modelo and ed.file.Open(modelo) == 0:
            self.log(f"modelo padrão: edifício {modelo} (duplicado com o nome {nome})")
        elif modelo:
            ed = B.Building(modelo)
            ed.file.SuppressMessages(1)
            self.log(f"modelo padrão: modelo de edifício cadastrado {modelo}")
        ed.RootFolder(nome)
        fp = ed.floorsplan
        fp.Clear()
        for i, (_, nome_pl, pd, classe, rep, fck) in enumerate(plantas):
            fp.CreateAbove(nome_pl, float(pd), int(classe))
            if int(rep) > 1:
                fp.SetRepetition(i, int(rep))
            if fck:
                ed.materials.SetFloorPlanConcreteStrength(i, f"C{fck:g}")
        if (analise or {}).get("modelo_vi"):
            ed.model.structuralModel = MODELO_VI
            self.log("modelo estrutural VI, como o edifício do Estructo (lajes no pórtico)")
        if self.criterios_comparacao:
            # D-658 (decidida pelo Eng. Rodrigo em 27/11/2026): edifício de comparação com modelo IV e, quando o
            # Estructo não calcula ações horizontais, sem vento (zero casos de direção nos parâmetros NBR 6123).
            if self.modelo_iv and not (analise or {}).get("modelo_vi"):
                ed.model.structuralModel = B.PORTICO_HORVER
            else:
                self.log(f"critérios limpos: modelo estrutural padrão do TQS ({ed.model.structuralModel})")
            self._analise(ed, analise or {})
        elif (analise or {}).get("tirante_ou_escora"):
            ed.model.secondOrderEfect = 1               # D-1626: sem P-Δ o FXEXTME recusa tirante e escora
            self.log("2ª ordem global no TQS: P-Δ (obrigatório com tirante ou escora, D-1626)")
        for op in criterios:                       # PB.1: valem sempre, não só no edifício de comparação
            if op[0] == "materiais":
                self._materiais(ed, op)
            elif op[0] == "caso":
                self._caso(ed, op)
            elif op[0] == "caso_empuxo":
                self._caso_empuxo(ed, op)
            elif op[0] == "redutores":
                self._redutores(ed, op)
            elif op[0] == "pisos_auxiliares":
                if self.pax_na_api:
                    self._pisos_auxiliares(fp, op)
                else:
                    self._pax_no_rebaixo(op)
            elif op[0] == "protendido":
                # VI.11b2: sem a marca o editor de lajes protendidas recusa o pavimento («não está marcado com protensão»)
                fp.SetPreStressed(op[1], 1)
                self.log(f"{op[2]}: pavimento protendido ({fp.GetPreStressed(op[1])})")
        self._acoes_indiretas(ed, fp, [op for op in criterios if op[0] == "acoes_indiretas"])
        if ed.file.SaveAs(nome) != 0:
            raise RuntimeError(f"o TQS não gravou o edifício {nome}")
        if self.pax_na_api:
            self._conferir_pax_gravado(nome, plantas, criterios)
        self.log(f"edifício {nome} gravado com {len(plantas)} plantas em {raiz / nome}")

    # NBR 6118 tabela 7.2 → TQSBuild.covers (cm; manual Programação TQS Python, 9.8); a face superior revestida e os
    # cobrimentos secundários do TQS ficam os do modelo padrão
    COBRIMENTOS_TQS = {"viga/pilar": ("beamCover", "columnCover"), "laje": ("slabLowerCover", "slabUpperCover"),
                       "em contato com o solo": ("foundationCover", "beamAndSlabSoilCover"),
                       # rodada PB.1: o pilar junto à fundação (NBR 6118 tabela 7.2, nota d) é o columnSoilCover
                       "pilar junto à fundação": ("columnSoilCover",)}
    CAA_TQS = {"I": 0, "II": 1, "III": 2, "IV": 3}      # manual 9.7: environmentalClass I..IV = 0..3

    def _conferir_pax_gravado(self, nome: str, plantas, criterios) -> None:
        """PB.6: relê o edifício gravado (outro Building) e marca, por planta, se os pisos auxiliares ficaram no disco."""
        pedidos = [op for op in criterios if op[0] == "pisos_auxiliares"]
        if not pedidos:
            return
        try:
            relido = self.B.Building()
            relido.file.SuppressMessages(1)
            aberto = relido.file.Open(nome)
        except Exception as erro:                    # noqa: BLE001
            aberto, relido = erro, None
        for _, ipla, planta, niveis in pedidos:
            n = 0
            if aberto == 0:
                try:
                    n = relido.floorsplan.GetAuxiliaryFloorsNumber(ipla)
                except Exception:                    # noqa: BLE001
                    n = 0
            self.pax_gravado[planta] = n >= max(k for k, _d in niveis)
            if not self.pax_gravado[planta]:
                self.log(f"{planta}: AVISO os pisos auxiliares não ficaram gravados no edifício (releitura: {n}); os "
                         "elementos dos níveis vão no nível da planta com o rebaixo do nível somado (D-1174)")

    def _pax_no_rebaixo(self, op: tuple) -> None:
        """PB.6 (D-1174, rodada EST-PB6B): sem PAX no TQS; viga e laje do nível auxiliar k vão no nível da planta com o
        desnível do nível somado ao rebaixo delas (`_sem_pax`); a volta desconta (`atualizar_original`)."""
        _, _ipla, nome, niveis = op
        for k, d in niveis:
            self.desnivel_pax[(nome, k)] = float(d)
        self.pax_gravado[nome] = False
        self.log(f"{nome}: níveis auxiliares {[d for _k, d in niveis]} m vão como rebaixo no nível da planta "
                 "(o FXEXTME para numa planta com PAX gravado pela API; D-1174)")

    def _pisos_auxiliares(self, fp, op: tuple) -> None:
        """PB.6 (D-1174): `FloorsPlan.SetAuxiliaryFloorsNumber(ipla, n)` e `SetAuxiliaryFloorUnderneath(ipla, i, m)`
        (exemplo TSTBUILD.PY; índice i de 0 a n − 1, rebaixo em m); o PAX k do Estructo no índice k − 1 (hipótese).
        Número sem nível no Estructo fica com rebaixo 0. Lido de volta para o log da rodada.
        Sonda PB.6 no TQS V26.8.42: o Save só guarda os pisos auxiliares numa planta marcada «contém elementos
        inclinados» (`SetSlopedElements(ipla, 1)`); sem a marca o PAX some, e desmarcar apaga um PAX gravado."""
        _, ipla, nome, niveis = op
        for k, d in niveis:
            self.desnivel_pax[(nome, k)] = float(d)
        n = max(k for k, _d in niveis)
        fp.SetSlopedElements(ipla, 1)
        fp.SetAuxiliaryFloorsNumber(ipla, n)
        desnivel = dict(niveis)
        for k in range(1, n + 1):
            fp.SetAuxiliaryFloorUnderneath(ipla, k - 1, float(desnivel.get(k, 0.0)))
        lidos = [fp.GetAuxiliaryFloorUnderneath(ipla, i) for i in range(fp.GetAuxiliaryFloorsNumber(ipla))]
        self.log(f"{nome}: pisos auxiliares {lidos} m (enviados {[desnivel.get(k, 0.0) for k in range(1, n + 1)]})")

    def _sem_pax(self, pl: str, que: str, nome: str, n: int, obj) -> None:
        """PB.6: PAX não gravado: viga e laje ficam no nível da planta com o rebaixo do nível somado ao delas (cm); a
        carga fica onde está (a da viga já vai pelo eixo dela)."""
        extra = round(self.desnivel_pax.get((pl, n), 0.0) * 100.0, 4)
        try:
            if que == "viga":
                geo = obj.GetBeamGeometry()
            elif que == "laje":
                geo = obj.slabGeometry
            else:
                return
            geo.recess = geo.recess + extra
            self.log(f"{pl}: {que} {nome} do nível auxiliar {n} no nível da planta com rebaixo {geo.recess:g} cm "
                     "(sem PAX gravado, D-1174)")
        except Exception as erro:                    # noqa: BLE001
            self.log(f"{pl}: AVISO {que} {nome} sem o rebaixo do nível {n} ({erro}); ajuste à mão")

    def _materiais(self, ed, op: tuple) -> None:
        """fck de vigas e lajes, de pilares (base e variações por piso) e de fundações, CAA e cobrimentos do Estructo
        (PB.1). Cada valor é lido de volta e vai ao log, para a rodada conferir o que o TQS guardou."""
        _, fck_vl, fck_pil, variacoes, fck_fund, caa, cobr = op
        mat = ed.materials
        if fck_vl:
            mat.beamConcreteStrength = f"C{fck_vl:g}"
        if fck_pil:
            mat.columnConcreteStrength = f"C{fck_pil:g}"
        mat.columnConcreteVariantions = len(variacoes)
        for i, (fck, ate) in enumerate(variacoes):
            mat.SetColumnConcreteVariantion(i, f"C{fck:g}", int(ate))
        if fck_fund:
            mat.foundationConcreteStrength = f"C{fck_fund:g}"
        if caa in self.CAA_TQS:
            mat.environmentalClass = self.CAA_TQS[caa]
        self.log(f"materiais: vigas/lajes {mat.beamConcreteStrength}, pilares {mat.columnConcreteStrength} "
                 f"({len(variacoes)} variação(ões)), fundações {mat.foundationConcreteStrength}, CAA (0..3) "
                 f"{mat.environmentalClass}")
        cov = ed.covers
        for elemento, valor in cobr:
            for campo in self.COBRIMENTOS_TQS.get(elemento, ()):
                setattr(cov, campo, float(valor))
        self.log("cobrimentos no TQS (cm): " + ", ".join(
            f"{c} {getattr(cov, c)}" for cs in self.COBRIMENTOS_TQS.values() for c in cs))

    def _caso(self, ed, op: tuple) -> None:
        """Caso de carga do usuário como caso adicional do TQS (`TQSBuild.Loads.CreateLoad`/`SetLoad`, manual 9.9). O
        γf e os demais parâmetros vêm do PERM ou do ACID do próprio TQS (nada inventado); título, grupo e ψ (se o
        caso tiver os seus, D-469) vêm do Estructo."""
        _, k, titulo, variavel, psi = op
        B, cargas = self.B, ed.loads
        prefixo = f"EST{k}"
        base = cargas.GetLoad(B.PREFIXOACID if variavel else B.PREFIXOPERM)
        _t, _grupo, vigtrans, reduzida, mulaxi, gamaf, igamafd, gamafd, psi0, psi1, psi2, pavimento, _n = base[:13]
        if psi:
            psi0, psi1, psi2 = psi
        if cargas.CreateLoad(prefixo) != 0:
            raise RuntimeError(f"o TQS não criou o caso adicional {prefixo} («{titulo}»)")
        if cargas.SetLoad(prefixo, titulo[:30], 1 if variavel else 0, vigtrans, reduzida, mulaxi, gamaf, igamafd,
                          gamafd, psi0, psi1, psi2, 1, 1, 1) != 0:
            raise RuntimeError(f"o TQS não definiu o caso adicional {prefixo} («{titulo}»)")
        self.log(f"caso adicional {prefixo} «{titulo}» ({'acidental' if variavel else 'permanente'}), caso de grelha "
                 f"esperado {k} (D-1111); lido de volta: {cargas.GetLoad(prefixo)}")

    def _caso_empuxo(self, ed, op: tuple) -> None:
        """PB.7 (D-1175): liga o caso EMPU do edifício com um caso (TSTMODEL1.PY: GetLoad do PREFIXOEMPU, numcasos = 1,
        icasadi = 0); título, grupo, γf e ψ ficam os do TQS."""
        B, cargas = self.B, ed.loads
        v = cargas.GetLoad(B.PREFIXOEMPU)
        if v[13] != 0 or cargas.SetLoad(B.PREFIXOEMPU, *v[:12], 1, 0) != 0:
            raise RuntimeError("o TQS não ligou o caso de empuxo (EMPU)")
        self.log(f"caso EMPU ligado, caso de grelha esperado {op[1]} (D-1175); lido de volta: "
                 f"{cargas.GetLoad(B.PREFIXOEMPU)}")

    def _acoes_indiretas(self, ed, fp, ops: list) -> None:
        """TR.3 (D-2741): temperatura e retração uniformes na planta (`TQSBuild.FloorsPlan`, dados «Avançado» do
        pavimento: análise 2 = valor da planta) e os casos TEMP e RETR do edifício ligados, com o número de casos em
        uso; natureza, γ e ψ ficam os do TQS. Tudo é lido de volta para o log."""
        if not ops:
            return
        B, casos = self.B, ed.loads
        n = {B.PREFIXOTEMP: 0, B.PREFIXORETR: 0}
        for _op, i, nome, v in ops:
            if "temperatura" in v or "temperatura2" in v:
                a, b = v.get("temperatura", (0.0, 0.0)), v.get("temperatura2")
                fp.SetTemperatureAnalysis(i, 2)
                fp.SetTemperatureLongVariation(i, float(a[0]))
                fp.SetTemperatureTransVariation(i, float(a[1]))
                if b:
                    fp.SetTemperatureAnalysis2(i, 1)
                    fp.SetTemperatureLongVariation2(i, float(b[0]))
                    fp.SetTemperatureTransVariation2(i, float(b[1]))
                n[B.PREFIXOTEMP] = max(n[B.PREFIXOTEMP], 2 if b else 1)
            if "retracao" in v:
                fp.SetShrinkageAnalysis(i, 2)
                fp.SetShrinkageVariation(i, float(v["retracao"]))
                n[B.PREFIXORETR] = 1
            lidos = [fp.GetTemperatureLongVariation(i), fp.GetTemperatureTransVariation(i),
                     fp.GetTemperatureLongVariation2(i), fp.GetTemperatureTransVariation2(i), fp.GetShrinkageVariation(i)]
            self.log(f"{nome}: temperatura e retração lidas de volta {lidos}")
        for prefixo, casos_n in n.items():
            if casos_n:
                c = casos.GetLoad(prefixo)
                if c[13] != 0 or casos.SetLoad(prefixo, *c[:12], casos_n, 0) != 0:
                    raise RuntimeError(f"o TQS não ligou o caso {prefixo}")
                self.log(f"caso {prefixo} ligado: {casos.GetLoad(prefixo)}")

    def _redutores(self, ed, op: tuple) -> None:
        """VI.11d3 (D-2450): liga a redução de sobrecargas do edifício (variável inteira «iredacid» = 1 dos dados do
        edifício, TQSBuild.EDL_V_IREDACID) e grava o redutor de cada piso (`Loads.SetLiveLoadReduction`); lê de volta
        para o log. O TQS leva a carga reduzida ao caso ACID_R das combinações de pilares e fundações (FLCARRPO.LST)."""
        ed._SetVarInt(getattr(self.B, "EDL_V_IREDACID", "iredacid"), 1)
        for piso, r in op[1]:
            ed.loads.SetLiveLoadReduction(int(piso), float(r))
        lidos = [(piso, ed.loads.GetLiveLoadReduction(int(piso))) for piso, _ in op[1]]
        self.log(f"redução de sobrecargas ligada (iredacid {ed._GetVarInt(getattr(self.B, 'EDL_V_IREDACID', 'iredacid'))}); "
                 f"redutores lidos de volta: {lidos}")

    def _analise(self, ed, analise: dict) -> None:
        """Tipos de análise iguais aos do Estructo (rodadas de validação, 29/11/2026): vento NBR 6123 com o Ca de cada
        caso do Estructo, ou nenhum caso (D-658); 2ª ordem global por P-Δ quando o critério `p_delta_aplicar` é
        «sempre» (TQSBuild model.secondOrderEfect: 0 γz, 1 P-Δ)."""
        vento = ed.loads.windloads
        v0, s1, rug, s3, classe, _ncasos = vento.GetWindLoadParametersNBR()
        av = analise.get("vento")
        if not av:
            vento.SetWindLoadParametersNBR(v0, s1, rug, s3, classe, 0)
            self.log("critérios de comparação: modelo IV, sem vento (D-658)")
        else:
            # TQS: rugosidade I..V = 1..5 (CARRPOR.DAT) e classe A..C = 0..2 (manual, TQSBuild.loads.windloads)
            if av["categoria"] not in RUGOSIDADE_TQS:
                raise RuntimeError(f"categoria de rugosidade {av['categoria']} não existe no TQS (só I a V)")
            casos = av["casos"]
            if any(c.get("ca") is None for c in casos):
                raise RuntimeError("vento: informe o Ca de cada caso no Estructo; o TQS precisa dele em cada direção")
            exc = float(av.get("excentricidade") or 0.0)
            # D-367 (8 casos, +e e −e por direção): no TQS, dois casos por ângulo, cada um com uma excentricidade
            # porcentual em todos os pisos e pilares (AddWindEccentricity com -1; largura, força, S2 e momento em 0 =
            # calculados pelo TQS; conferido na rodada de fronteira de 29/11/2026: o torsor pelas reações dá e = 7,51 % da
            # largura a 90° e 7,6 % a 0°, com +e no 1º caso de cada ângulo)
            tqs = [(c, s) for c in casos for s in ((+1, -1) if exc > 0 else (0,))]
            vento.SetWindLoadParametersNBR(float(av["v0"]), float(av["s1"]), RUGOSIDADE_TQS[av["categoria"]],
                                           float(av["s3"]), "ABC".index(av["classe"]), len(tqs))
            for i, (c, sinal) in enumerate(tqs):
                cota = c.get("cota_inicial")
                vento.SetWindLoadCase(i, float(c["ca"]), float(c["angulo"]), 1 if cota is not None else 0,
                                      float(cota or 0.0))
                if sinal:
                    vento.InitWindEccentricity(i)
                    vento.AddWindEccentricity(i, -1, -1, -1, sinal * exc, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
                try:
                    lidas = [vento.GetWindEccentricity(i, j) for j in range(vento.GetWindEccentricityNumber(i))]
                except Exception:                   # noqa: BLE001 — só para o log
                    lidas = "?"
                self.log(f"  vento {i + 1}: {c['angulo']:g}°, Ca {c['ca']:g}, excentricidade "
                         f"{sinal * exc:+g} %; lidas no TQS: {lidas}")
            self.log(f"critérios de comparação: modelo IV, vento V0 {av['v0']:g} m/s, S1 {av['s1']:g}, categoria "
                     f"{av['categoria']}, classe {av['classe']}, S3 {av['s3']:g}, {len(tqs)} casos (excentricidade "
                     f"do Estructo {av.get('excentricidade', 0):g} %)")
        if analise.get("acoes_horizontais") is False:
            # D-368: sem ações horizontais no Estructo = sem vento e sem desaprumo; no TQS, zero casos de desaprumo
            # (TQSBuild.loads.outOfPlumbCases, pedido da frente da grelha em 29/11/2026: rodada só vertical)
            ed.loads.outOfPlumbCases = 0
            self.log("critérios de comparação: sem desaprumo (ações horizontais desligadas no Estructo)")
        p_delta = analise.get("p_delta") == "sempre" or bool(analise.get("tirante_ou_escora"))
        ed.model.secondOrderEfect = 1 if p_delta else 0
        self.log(f"2ª ordem global no TQS: {'P-Δ' if p_delta else 'γz'} (critério do Estructo: "
                 f"{analise.get('p_delta', '—')}"
                 f"{'; P-Δ obrigatório com tirante ou escora, D-1626' if analise.get('tirante_ou_escora') else ''})")

    def _cruzamentos(self, f, pl: str, encontros: list[tuple], cantos: list[tuple] = (), morrem=(),
                     refazer: bool = True) -> None:
        """Refaz as interseções da planta e define, nos nós «cruzamento sem apoio identificado», quem recebe e quem
        apoia (manual Python da V26, 12.10.3, BeamNode.crossingType). Hipótese D-681: o nó devolvido por
        GetBeamNode é o do modelo (a alteração vale no Save)."""
        M = self.M
        cruz = getattr(M, "BEAMCROSSING_CRUZAMENTO", 2)
        pendentes = {cruz, getattr(M, "BEAMCROSSING_INDEFINIDO", cruz)}
        if refazer:                                     # a planta com trechos já refez as interseções (PB.8b)
            f.util.DoIntersections()
        for i in range(f.iterator.GetNumObjects(M.TYPE_VIGAS)):
            viga = f.iterator.GetObject(M.TYPE_VIGAS, i)
            if viga is None:
                continue
            ident = viga.beamIdent
            nome = ident.objectTitle or f"V{ident.objectNumber}"
            for k in range(viga.NumNodes()):
                no = viga.GetBeamNode(k)
                canto = next(((va, vb) for (x, y), va, vb in cantos if nome in (va, vb)
                              and abs(no.nodeX - x) <= TOL_NO and abs(no.nodeY - y) <= TOL_NO), None)
                if canto is not None:
                    # PB.8 (D-1179): canto de vigas iguais fora de pilar ligado como cruzamento («C» no original)
                    antes = no.crossingType
                    no.crossingType = cruz
                    self.log(f"{pl}: canto {canto[0]} × {canto[1]}: nó de {nome} de {antes} para cruzamento")
                    continue
                indefinido = getattr(M, "BEAMCROSSING_INDEFINIDO", 0)
                if no.crossingType == indefinido and any(_dentro(no.nodeX, no.nodeY, list(c)) for c in morrem):
                    # PB.8 (OBRA-3): o nó da V304 no P103, que morre na planta, ficava indefinido; no lote o TQS o
                    # perdeu («V304 EIXO 9RV316 11RV319», sem 10P103) e o FXEXTME parou (hipótese D-1179)
                    no.crossingType = getattr(M, "BEAMCROSSING_APOIAPILAR", 4)
                    self.log(f"{pl}: {nome} apoia no pilar que morre em ({no.nodeX:g}; {no.nodeY:g})")
                    continue
                # 3ª rodada na V26 (29/11/2026): na V4 o nó da ponta da V20 ficou «N» (indefinido), não «cruzamento»;
                # marca os dois estados ainda sem decisão
                if no.crossingType not in pendentes:
                    continue
                for (x, y), recebe, apoia in encontros:
                    if abs(no.nodeX - x) <= TOL_NO and abs(no.nodeY - y) <= TOL_NO and nome in (recebe, apoia):
                        no.crossingType = M.BEAMCROSSING_RECEBE if nome == recebe else M.BEAMCROSSING_APOIAVIGA
                        self.log(f"{pl}: {nome} {'recebe' if nome == recebe else 'apoia em'} "
                                 f"{apoia if nome == recebe else recebe} em ({x:g}; {y:g})")
                        break

    @staticmethod
    def _ident(ident, numero: int, titulo: str) -> None:
        ident.objectNumber = numero
        ident.objectTitle = titulo
        # Sem isto o TQS renumera na ordem de criação e ignora o número do Estructo (1ª rodada na V26, 29/11/2026;
        # manual Programação TQS Python, SMObjectIdent.renumerable: (0) não, (1) sim).
        ident.renumerable = 0

    def _geometria(self, geo, poligonal, sec, b, h, ang, rel, base=(0.0, 0.0)) -> None:
        """Seção do pilar: retangular, circular ou poligonal (L, U, T e polígono vão como COLUMNTYPE_P com os vértices
        relativos ao ponto de inserção, hipótese D-681; manual Programação TQS Python, ColumnGeometry e Polygon)."""
        M = self.M
        if getattr(self, "_com_aco", False):
            _aco().no_pilar(geo, self._perfil, self._charset())
        if perfil := getattr(self, "_perfil", None):
            geo.sectionType = M.COLUMNTYPE_N
            geo.sectionAngle = ang
            poligonal.Clear()
            for x, y in _fechado(_aco().contorno(perfil, ang)):
                poligonal.Enter(x + base[0], y + base[1])        # `base`: ver _secao_nova
            return
        if sec == "P":
            geo.sectionType = M.COLUMNTYPE_P
            # PB.8 (rodada EST-PB8-OBRA-1C): a seção criada por ColumnCreateSection é cópia da de baixo e herdava o
            # ângulo dela (P18: R a 270° embaixo, o L de cima saiu girado de −90°, (x, y) → (y, −x)); a sonda
            # EST-PB8-SONDA-POL mostrou que o ângulo 0 não muda o polígono de um pilar só
            geo.sectionAngle = 0.0
            poligonal.Clear()
            for x, y in _fechado(rel):
                poligonal.Enter(x, y)
            return
        geo.sectionType = M.COLUMNTYPE_C if sec == "C" else M.COLUMNTYPE_R
        geo.sectionB1 = b
        geo.sectionH1 = h
        geo.sectionAngle = 0.0 if sec == "C" else ang

    def _charset(self) -> str:
        try:
            from TQS import TQSUtil
            return TQSUtil.CHARSET
        except (ImportError, AttributeError):
            return "cp1252"

    def _contorno_livre(self, f, pl: str, nome: str, a, b) -> None:
        """PB.8 (D-1178): contorno auxiliar de laje no bordo livre (sonda R7 na V26: com ele e DoIntersections antes
        das lajes, as lajes em balanço nascem). A assinatura não está no manual lido; tenta as formas do CreateBeam
        (lista de pontos) e por coordenadas, e a rodada mostra qual o pacote aceita."""
        obj, erros, usada = None, [], 0
        for forma in (lambda: ([tuple(a), tuple(b)],), lambda: (a[0], a[1], b[0], b[1]),
                      lambda: (self._poligono([a, b]),)):
            try:
                obj = f.create.CreateSlabContour(*forma())
                usada = len(erros) + 1
                break
            except Exception as erro:                    # noqa: BLE001 — a rodada mostra o que o pacote aceita
                erros.append(f"{type(erro).__name__}: {erro}")
        self._contornos.setdefault((pl, nome), []).append(obj)
        if obj is None:
            self.log(f"{pl}: AVISO contorno auxiliar da laje {nome} não criado ({'; '.join(erros)})")
        else:
            self.log(f"{pl}: contorno auxiliar da laje {nome} ({a[0]:g}; {a[1]:g}) → ({b[0]:g}; {b[1]:g}) "
                     f"[forma {usada}]")

    def _em_laje_falha(self, op) -> bool:
        """Carga da planta com o ponto (concentrada), o meio (linear) ou o centro (área) dentro de uma laje que não
        nasceu: o TQS a recebe sem laje embaixo e o FXEXTME para (rodada 8, cargas da L201 e da L106). Fica fora."""
        pl = op[1]
        falhas = [self._contorno_laje.get((p_, n)) for p_, n in self._lajes_falhas if p_ == pl]
        if not any(falhas):
            return False
        if op[0] == "carga_concentrada":
            q = op[2]
        elif op[0] == "carga_linear":
            q = ((op[2][0] + op[3][0]) / 2, (op[2][1] + op[3][1]) / 2)
        else:
            q = (sum(x for x, _ in op[2]) / len(op[2]), sum(y for _, y in op[2]) / len(op[2]))
        for c in falhas:
            if c and len(c) >= 3 and _dentro(q[0], q[1], c):
                self.log(f"{pl}: AVISO {op[0].replace('_', ' ')} em ({q[0]:g}; {q[1]:g}) não criada (a laje dela não "
                         "nasceu)")
                return True
        return False

    def _laje_falhou(self, f, pl: str, nome: str) -> None:
        """A laje não nasceu: apaga os contornos auxiliares dela (o contorno solto derruba o FXEXTME) e marca a laje
        para os furos e capitéis dela não irem."""
        self._lajes_falhas.add((pl, nome))
        apagados = 0
        for obj in self._contornos.get((pl, nome), ()):
            if obj is None:
                continue
            try:
                obj.Erase(f)
                apagados += 1
            except Exception as erro:                    # noqa: BLE001
                self.log(f"{pl}: AVISO contorno da laje {nome} não apagado ({erro})")
        self.log(f"{pl}: AVISO laje {nome} não criada (CreateSlab sem contorno fechado); {apagados} contorno(s) "
                 "auxiliar(es) apagado(s); lance-a no TQS")

    def _fundacao(self, modelo, f, op) -> None:
        """PB.2: sapata ou bloco pelo `FoundationData` dos dados atuais e `CreateFoundation` (exemplos TSTMODEL1 e
        TSTMODEL2 do pacote TQS V26): a seção do «pilar» da fundação é a envoltória dos pilares que nascem nela (pilar
        fictício quando são vários), pelo centro e no ângulo do elemento; vigas apoiam na fundação (viga alavanca);
        DFS no rebaixo das fundações e folga no colarinho da sapata. Hipóteses D-1116/D-1117 a conferir na rodada."""
        M = self.M
        _, pl, nome, tipo, centro, (sec, pb, ph, ang), fict, dfs, colar, dados = op[:10]
        numero = op[10] if len(op) > 10 else 0
        g = modelo.current.globalColumnData
        dc = g.foundationColumnData
        self._geometria(dc.columnGeometry, None, sec, pb, ph, ang, None)
        dc.columnInsertion.insertionType = 0                          # pelo centro
        dc.columnStarts = M.COLUMNSTART_NASCEDIRT
        # PB.8c: «EMCONTSOL» das fundações dos originais (OBRA-1/2/3, todas) = pilar-fundação em contato com o solo
        # (ColumnData.columnExposure, ICONTSOLO 1; o FoundationData não tem o atributo). Hipótese a conferir na rodada
        if hasattr(dc, "columnExposure"):
            dc.columnExposure = 1
        g.foundationsTopFaceRecess = dfs
        if colar is not None:
            g.spreadFootingSideWalls = colar
        fd = g.foundationData
        fd.type = M.FOUNDATION_ITIPOFUNDAC_SAPATA if tipo == "sapata" else M.FOUNDATION_ITIPOFUNDAC_BLOCO
        fd.beamSupport = 1
        fd.ficticiousColumn = fict
        # PB.8 (rodada EST-PB8-OBRA-1 R7): os dados atuais ficam de uma fundação para a outra; sem regravar, a caixa do
        # pilar fictício de um bloco ia para os blocos seguintes. PB.8b (rodada EST-PB8B-OBRA-1P): o LDF do original
        # grava a seção do pilar também sem fictício («FUNDACAO 1 0 14.0 50.0» no B11), então vai sempre a do pilar
        fd.ficticiousColumnXDim, fd.ficticiousColumnYDim = pb, ph
        for campo, valor in dados:
            setattr(fd, campo, valor)
        obj = f.create.CreateFoundation(centro[0], centro[1])
        ident = getattr(obj, "columnIdent", None)
        if ident is not None:
            if numero:
                # PB.8d (rodada EST-PB8C2: o TQS numerava em sequência, P8027 'SB1' no lugar de P8901): número, título
                # e sem renumerar, como nos pilares. Rodada EST-PB8D-MODELO: o TQS SOMA 8000 ao objectNumber da
                # fundação (8001 enviado saiu P16001 no LDF): vai o número do LDF menos 8000 (D-1255)
                self._ident(ident, numero - NUMERO_BASE_FUNDACAO if numero > NUMERO_BASE_FUNDACAO else numero, nome)
            else:
                ident.objectTitle = nome
        lido = getattr(obj, "foundationData", None)
        eco = ", ".join(f"{c} {getattr(lido, c, '?')}" for c, _ in dados) if lido is not None else "sem leitura"
        self.log(f"{pl}: {tipo} {nome} em ({centro[0]:g}; {centro[1]:g}), pilar {pb:g}×{ph:g}, DFS {dfs:g}; "
                 f"lido: {eco}")
        return obj

    def _poligono(self, pontos):
        """Polygon do TQS com os vértices dados (cm), como na seção poligonal do pilar."""
        pol = self.M.Polygon(self._mod)
        pol.Clear()
        for x, y in _fechado(pontos):
            pol.Enter(float(x), float(y))
        return pol

    def _nervura(self, geo, n: dict) -> None:
        """Geometria da nervurada (TQSModel.SlabGeometry): medidas do NERV por direção (LN, DN, LS, cm; ida._nervura),
        capa, altura e enchimento. Bidirecional = SLABTYPE_NERVUR; numa direção só, a outra fica zerada."""
        M = self.M
        if n.get("trelicada"):
            self._trelicada(geo, n)
            return
        geo.type = M.SLABTYPE_NERVUR
        # Sem fôrma do catálogo o TQS ignora a altura e a nervura de cima (HN 0 e LS 0 no LDF, «laje nervurada com
        # dados incompletos» no FXFORMAS; rodada da parte 2, 29/11/2026). Como no exemplo oficial TSTMODEL2, carrega
        # uma fôrma do FABNER.DAT DO EDIFÍCIO logo depois do tipo; as medidas do Estructo vêm por cima. D-992: o TQS
        # fica com a inércia tabelada da fôrma do catálogo (INER do LDF), escolhida a mais parecida.
        (lnx, dnx, lsx), (lny, dny, lsy) = n["x"], n["y"]
        uma_direcao = not (dnx > 0 and dny > 0)
        opcoes = [tuple(n["catalogo_tqs"])] if n.get("catalogo_tqs") else \
            [FORMA_CATALOGO_UNI] if uma_direcao else [FORMA_CATALOGO_TQS, FORMA_CATALOGO_FABRICA]
        achada = next((o for o in opcoes if geo.LoadManufacturer(*o) == 0), None)
        if achada is None:
            raise RuntimeError(f"fôrma «{opcoes[-1][1]}» de {opcoes[-1][0]} não está no FABNER.DAT do edifício; escolha "
                               f"outra do catálogo do edifício (D-992)")
        fab, forma = achada
        self.log(f"  nervurada: fôrma do catálogo do TQS «{forma}» ({fab}), medidas do Estructo por cima; INER "
                 f"tabelado da fôrma (D-992)")
        geo.thickness = n["capa"] + n["altura"]
        geo.ribbedTopping, geo.ribHeight, geo.ribbedFill = n["capa"], n["altura"], n["enchimento"]
        if uma_direcao:
            # VI.11e3e2 (rodada EST-OP-LAJES-UNI, 22/12/2026): os campos X da API saem no LNY/DNY do LDF e os Y no
            # LNX/DNX; sem a troca o FXEXTME para. Nas duas direções não foi conferido (as fôrmas usadas são iguais em x e y)
            (lnx, dnx, lsx), (lny, dny, lsy) = (lny, dny, lsy), (lnx, dnx, lsx)
        geo.bottomSpacingX, geo.averageSizeX, geo.topSpacingX = lnx, dnx, lsx
        geo.bottomSpacingY, geo.averageSizeY, geo.topSpacingY = lny, dny, lsy

    def _trelicada(self, geo, n: dict) -> None:
        """Laje treliçada (S.5d, rodada de 30/11/2026, campos conferidos contra uma treliçada lançada à mão no TQS V26):
        SLABTYPE_TRELIC; o enchimento é gravado direto em mouldManufacturer/mouldID, porque LoadManufacturer só procura
        no FABNER.DAT (nervuradas) e o da treliçada está no ENCHTRE.DAT; LNX = intereixo − largura do bloco, DNX =
        largura, LSX 0, direção Y zerada; linha TRELICADA «1 0 3 13 3 0» da referência (nervura transversal a cada 1,
        largura 0, capa inferior 3, vigota 13 × 3, sem minipainel; hipótese: 13 × 3 é a sapata da vigota)."""
        M = self.M
        geo.type = M.SLABTYPE_TRELIC
        geo.mouldManufacturer, geo.mouldID = n["catalogo_tqs"]
        geo.thickness = n["capa"] + n["altura"]
        geo.ribbedTopping, geo.ribHeight, geo.ribbedFill = n["capa"], n["altura"], n["enchimento"]
        (lnx, dnx, lsx), (lny, dny, lsy) = n["x"], n["y"]
        geo.bottomSpacingX, geo.averageSizeX, geo.topSpacingX = lnx, dnx, lsx
        geo.bottomSpacingY, geo.averageSizeY, geo.topSpacingY = lny, dny, lsy
        geo.latticeTraverseRibEvery, geo.latticeTraverseWidth = 1, 0.0
        geo.ribbedBottomTopping = 3.0
        geo.latticeJoistWidth, geo.latticeJoistHeight, geo.latticeMiniPanel = 13.0, 3.0, 0
        linha = n.get("linha_trelicada") or []
        if len(linha) >= 6:
            # PB.8d (D-1255, hipótese a conferir na rodada): a linha TRELICADA lida do original («3 10.0 3 13 3 0» nas
            # obras reais) volta como estava, na ordem da referência «1 0 3 13 3 0» acima
            ev, larg, capa_inf, bw, hv, mini = linha[:6]
            geo.latticeTraverseRibEvery, geo.latticeTraverseWidth = int(ev), float(larg)
            geo.ribbedBottomTopping = float(capa_inf)
            geo.latticeJoistWidth, geo.latticeJoistHeight, geo.latticeMiniPanel = float(bw), float(hv), int(mini)
        self.log(f"  treliçada: enchimento «{n['catalogo_tqs'][1]}» ({n['catalogo_tqs'][0]}) do ENCHTRE.DAT, "
                 f"vigota {lnx:g} cm a cada {n['intereixo']:g}")

    def _formas(self, f, laje, n: dict) -> None:
        """Uma fôrma (VNERV) por vazio do Estructo, pelo centro, com as larguras médias (hipótese a conferir no LDF:
        slabMouldBasePoint 0 = pelo centro; tamanho = vazio médio DN)."""
        dl = f.current.floorSlabData
        dl.slabMouldBasePoint = 0
        if n.get("trelicada"):
            # S.5d: CreateSlabMould ignora slabMouldXSize/YSize e toma o DNX/DNY da laje; na treliçada DNY = 0, a fôrma
            # sai com largura 0 e some do LDF. O tamanho vai na própria fôrma (eixos da laje: X ao longo da vigota).
            # Nunca DistributeSlabMould (entrou em laço na sonda, 30/11/2026).
            for v in n["vazios"]:
                fm = f.create.CreateSlabMould(laje, v["centro"][0], v["centro"][1])
                fm.averageSizeX, fm.averageSizeY = v["dx"], v["dy"]
                if "ang" in v:
                    # PB.8e (D-1256): `SlabMould.rotationAngle` (graus, BASME_FORNER_GEO_ANG_DEF no tqs-3.0.23); sem
                    # ele a fôrma fica no ANG da laje (o VNERV a 270° do original voltava a 90°)
                    fm.rotationAngle = v["ang"]
            return
        dl.slabMouldXSpace, dl.slabMouldYSpace = n["x"][0], n["y"][0]
        uma_direcao = not (n["x"][1] > 0 and n["y"][1] > 0)
        for v in n["vazios"]:
            dl.slabMouldXSize, dl.slabMouldYSize = v["dx"], v["dy"]
            fm = f.create.CreateSlabMould(laje, v["centro"][0], v["centro"][1])
            if uma_direcao:        # VI.11e3e: como na treliçada, o TQS toma o DN da laje (zero) e perde a fôrma
                fm.averageSizeX, fm.averageSizeY = v["dx"], v["dy"]

    def _secao_nova(self, pilar, k, sec, b, h, ang, centro, nome, de, ate, rel=None) -> None:
        """Trecho k (≥ 1) do pilar: corta a seção k-1 na última planta do trecho de baixo e dá à seção k a geometria
        deste trecho. Manual Programação TQS Python, ColumnCreateSection(isec, lastfloor) e o exemplo TSTMODEL2 (uma
        seção por piso: isec = ipla, lastfloor = planta ipla): isec ≥ 1 (isec 0 é recusado, «SECPIL_CRIAR isec==0»,
        2ª rodada na V26, 29/11/2026) e a nova seção é copiada da anterior. Hipótese D-681 a confirmar no TQS."""
        col, fins = pilar
        if col is None:
            raise RuntimeError(f"pilar {nome}: o TQS não devolveu o pilar criado; lance o trecho de {de} à mão")
        antes = col.ColumnNumSections()
        s = col.ColumnCreateSection(k, ate)                # devolve a ColumnSection criada
        if col.ColumnNumSections() != antes + 1 or not s:
            raise RuntimeError(f"pilar {nome}: o TQS não criou a seção de {de} a {ate} (seções antes {antes}, depois "
                               f"{col.ColumnNumSections()}); lance esse trecho à mão")
        fins.append(ate)
        # 4ª rodada na V26 (29/11/2026): com lastfloor = fim do trecho de baixo a seção nova não pegou planta nenhuma e
        # o pilar ficou com seção constante. Grava a última planta das duas seções (ColumnSection.sectionLastFloor tem
        # leitura e gravação no pacote TQS, BASME_SECPIL_PLAMORRE_DEF).
        col.ColumnGetSection(k - 1).sectionLastFloor = fins[k - 1]
        s.sectionLastFloor = ate
        # EST-MET-11: sem o ColumnSectionUpdateGeometry, abaixo, o contorno do perfil tem de vir nas coordenadas da planta
        self._geometria(s.columnGeometry, s.sectionPolig if sec == "P" or getattr(self, "_perfil", None) else None, sec, b, h, ang, rel,
                        centro)
        # rodada PB.5 (06/12/2026): a seção criada por ColumnCreateSection vem com inserção pelo canto
        # (columnInsertion.insertionType 1, insertionCorner 1) e o TQS lia insertionX/Y como canto: o P8 inclinado
        # andou meia seção e o FXEXTME parou na Cobertura. Pelo centro, como a seção 0
        ins = getattr(s, "columnInsertion", None)
        if ins is not None:
            ins.insertionType = 0
        s.insertionX, s.insertionY = centro
        if not getattr(self, "_perfil", None):           # EST-MET-01: no perfil ela troca o tipo da seção e apaga o nome
            col.ColumnSectionUpdateGeometry(s)
        ultimas = []
        for i in range(col.ColumnNumSections()):
            try:
                ultimas.append(str(col.ColumnGetSection(i).sectionLastFloor))
            except Exception:                       # noqa: BLE001 — só para o log
                ultimas.append("?")
        dim = f"poligonal, {len(rel)} vértices" if sec == "P" else f"{b:g} × {h:g}"
        self.log(f"  pilar {nome}: seção {k + 1} de {de} a {ate} ({dim}); seções até {', '.join(ultimas)}")

    def _viga(self, f, titulo: str):
        """A viga da planta pelo nome do Estructo: o título (VA1, V3A) ou «V<número>», como em `_cruzamentos`."""
        M = self.M
        for i in range(f.iterator.GetNumObjects(M.TYPE_VIGAS)):
            viga = f.iterator.GetObject(M.TYPE_VIGAS, i)
            if viga is None:
                continue
            ident = viga.beamIdent
            if titulo in (ident.objectTitle, f"V{ident.objectNumber}"):
                return viga
        return None

    def _nos_e_trechos(self, piso, ops: list[tuple]) -> None:
        """Trechos das vigas ANTES dos tipos dos nós (PB.8b, OBRA-3 V304 × P103). O `_trechos` refaz as interseções da
        planta (`DoIntersections`, para contar os nós), e as interseções refeitas voltam os nós a «indefinido»: com os
        cruzamentos marcados antes, a planta com seção por trecho perdia as marcas (o canto, o «apoia em pilar», quem
        recebe quem) e o lote do TQS tirava o nó da V304 no P103 («V304 EIXO 9RV316 11RV319», sem «10P103»), e o FXEXTME
        parava. Hipótese da PB.8b (D-1250), a conferir na rodada: os trechos e os tipos dos nós sobrevivem um ao outro
        nesta ordem, com uma só passada de interseções por planta."""
        trechos, rampas = _por_planta(ops, "viga_trechos"), _por_planta(ops, "viga_rampa")
        inercias = _por_planta(ops, "viga_inercia_trechos")
        com_trechos = {*trechos, *rampas, *inercias}
        for pl in com_trechos:
            self._trechos(piso(pl), pl, trechos.get(pl, ()), rampas.get(pl, ()))
            self._inercia_trechos(piso(pl), pl, inercias.get(pl, ()))
        cantos = _por_planta(ops, "canto")
        encontros_pl = _por_planta(ops, "cruzamento")
        morrem = {pl: v[0][0] for pl, v in _por_planta(ops, "pilares_que_morrem").items()}
        for pl in {*encontros_pl, *cantos, *morrem}:
            self._cruzamentos(piso(pl), pl, encontros_pl.get(pl, []), cantos.get(pl, []), morrem.get(pl, ()),
                              refazer=pl not in com_trechos)
        # AT.2: as articulações por último, com os nós da planta já contados e os tipos marcados
        for pl, vigas in _por_planta(ops, "viga_articulacoes").items():
            self._articulacoes(piso(pl), pl, vigas)

    def _articulacoes(self, f, pl: str, vigas) -> None:
        """AT.2 (D-2293, rodadas EST-ART-FLE, -LAT, -TOR, -TRA e -F05 no TQS V26): «Articulação em trecho» pela API
        (`BeamNode.GetRestraint(ifinal).SetRestraint(irdir, 1, fator)`). Hipótese: iartic 1 com o fator grava
        «ARE ENG f» e com 0 «ARE» (articulado); a rodada confere no LDF."""
        for titulo, pontos, arts in vigas:
            viga = self._viga(f, titulo)
            if viga is None:
                self.log(f"{pl}: viga {titulo} não achada para a articulação em trecho; ajuste à mão")
                continue
            nos = [(viga.GetBeamNode(k).nodeX, viga.GetBeamNode(k).nodeY) for k in range(viga.NumNodes())]
            pedidos = restricoes_por_no(pontos, arts, nos)
            if len({(k, i) for k, i, *_ in pedidos}) < len({(a[0], a[1]) for a in arts}):
                self.log(f"{pl}: AVISO viga {titulo}: articulação sem nó do TQS perto do apoio; ajuste à mão")
            for k, ifinal, irdir, fator in pedidos:
                try:
                    viga.GetBeamNode(k).GetRestraint(ifinal).SetRestraint(irdir, 1, fator)
                    self.log(f"{pl}: viga {titulo}, trecho {k + 1} {'fim' if ifinal else 'início'}: restrição "
                             f"{irdir} com fator {fator:g}")
                except Exception as erro:                    # noqa: BLE001 — a rodada mostra o que o pacote aceita
                    self.log(f"{pl}: AVISO viga {titulo}, trecho {k + 1} sem a articulação ({erro}); ajuste à mão")

    def _inercia_trechos(self, f, pl: str, vigas) -> None:
        """D-1622: inércia própria dos trechos (`SetSegmentBeamInertiaDefined(ino, 1)` e `GetSegmentBeamInertia(ino)` do
        tqs-3.0.23; rodada EST-OBRA9-R3B: as 16 linhas «INE» da Cobertura saíram iguais às da original). Os nós já
        foram contados pelo `_trechos` (DoIntersections) na mesma planta."""
        if not vigas:
            return
        for titulo, pontos, por_trecho in vigas:
            viga = self._viga(f, titulo)
            if viga is None:
                self.log(f"{pl}: viga {titulo} não achada para a inércia dos trechos; ajuste à mão")
                continue
            nos = [(viga.GetBeamNode(k).nodeX, viga.GetBeamNode(k).nodeY) for k in range(viga.NumNodes())]
            for k, ine in inercia_por_no(pontos, por_trecho, nos):
                try:
                    viga.SetSegmentBeamInertiaDefined(k, 1)
                    gravar_inercia(viga.GetSegmentBeamInertia(k), ine)
                    self.log(f"{pl}: viga {titulo}, trecho {k + 1} do TQS com inércia própria {ine}")
                except Exception as erro:                    # noqa: BLE001 — a rodada mostra o que o pacote aceita
                    self.log(f"{pl}: AVISO viga {titulo}, trecho {k + 1} sem a inércia própria ({erro}); ajuste à mão")

    def _trechos(self, f, pl: str, trechos, rampas) -> None:
        """PB.5: seção e DFS por trecho (`SetSegmentBeamGeometryDefined(ino, 1)` e `GetSegmentBeamGeometry(ino)`, exemplo
        TSTMODEL1; o trecho ino vai do nó ino ao ino+1, contando os nós das interseções, por isso `DoIntersections` antes)
        e a rampa (DFS do início e do fim na `VariableSection` da geometria geral, só 3D no TQS; D-1172)."""
        f.util.DoIntersections()
        for titulo, pontos, por_trecho in trechos:
            viga = self._viga(f, titulo)
            if viga is None:
                self.log(f"{pl}: viga {titulo} não achada para os trechos; altere à mão")
                continue
            nos = [(viga.GetBeamNode(k).nodeX, viga.GetBeamNode(k).nodeY) for k in range(viga.NumNodes())]
            # o sentido em que o TQS guardou a viga não importa: o casamento é pelo meio de cada trecho
            for k, b, h, dfs, exc in geometria_por_no(pontos, por_trecho, nos):
                viga.SetSegmentBeamGeometryDefined(k, 1)
                g = viga.GetSegmentBeamGeometry(k)
                g.width, g.depth, g.eccentricity, g.recess = b, h, exc, dfs
                self.log(f"{pl}: viga {titulo}, trecho {k + 1} do TQS com {b:g}/{h:g} DFS {dfs:g} EXC {exc:g}")
        for titulo, b, h, dfs, dfs_fim in rampas:
            viga = self._viga(f, titulo)
            if viga is None:
                self.log(f"{pl}: viga {titulo} não achada para a rampa")
                continue
            vs = viga.GetBeamGeometry().variableSection
            vs.variableSectionDefined = 1
            vs.startWidth, vs.endWidth, vs.startHeight, vs.endHeight = b, b, h, h
            vs.startRecess, vs.endRecess = dfs, dfs_fim
            self.log(f"{pl}: viga {titulo} com DFS {dfs:g} → {dfs_fim:g} na seção variável (só 3D no TQS)")

    def _furo_viga(self, f, op) -> None:
        """PB.5: furo horizontal em viga pelos dados atuais (`floorBeamData.beamOpening`) e
        `CreateBeamOpening(viga, x, y)`, centro em planta sobre o eixo; rebaixo medido do topo (BEAMOPENINGREFERENCE_TOPO).
        A classe `BeamOpening` do pacote tqs-3.0.23 chama `super().__init__` sem herdar de SMObject (TypeError no
        Python): `_corrigir_beam_opening` a conserta antes do uso (achado da leitura do pacote, 06/12/2026)."""
        M = self.M
        _, pl, titulo, nome, centro, largura, altura, topo, formato = op
        viga = self._viga(f, titulo)
        if viga is None:
            self.log(f"{pl}: furo {nome}: viga {titulo} não achada; lance o furo à mão")
            return
        _corrigir_beam_opening(M)
        dados = f.current.floorBeamData.beamOpening
        dados.width, dados.height, dados.recess = largura, altura, topo
        dados.format = formato
        dados.reference = M.BEAMOPENINGREFERENCE_TOPO
        antes = f.iterator.GetNumObjects(M.TYPE_FUROVIG)
        f.create.CreateBeamOpening(viga, centro[0], centro[1])
        if f.iterator.GetNumObjects(M.TYPE_FUROVIG) == antes:
            # rodada PB.5: o furo no nó de cruzamento de duas vigas não foi criado, sem erro nenhum
            self.log(f"{pl}: AVISO furo {nome} na viga {titulo} NÃO foi criado pelo TQS (cruzamento de vigas?); "
                     "lance à mão")
            return
        self.log(f"{pl}: furo {nome} na viga {titulo}")

    def _empuxo(self, modelo, f, op: tuple) -> None:
        """PB.7 (D-1175): carga de empuxo do TQS (TSTMODEL1.PY): o objeto atual `model.current.globalSoilpress.
        soilPressureLoad` recebe as plantas topo e base e as pressões (tf/m², LOADTYPE_DISARE) no caso EMPU; depois
        `CreateSoilPressureLoad(x1, y1, x2, y2)` (cm) na planta do topo. Os outros casos de grelha usados são zerados (os
        dados atuais ficam de um lançamento para o outro)."""
        M = self.M
        _, topo, base, nome, a, b, (p_base, p_topo), *resto = op
        q_base, q_topo = resto[0] if resto else (0.0, 0.0)    # EMP.1 (D-2274): parte acidental da carga solta
        atual = modelo.current.globalSoilpress.soilPressureLoad
        atual.topFloorName = topo
        atual.baseFloorName = base
        for carga, valor, acidental in ((atual.topLoad, p_topo, q_topo), (atual.baseLoad, p_base, q_base)):
            carga.SetLoad(M.LOADTYPE_DISARE)
            for k in self.casos_grelha:
                carga.SetMainLoad(k, valor if k == self.caso_empuxo else 0.0)
                carga.SetLiveLoad(k, acidental if k == self.caso_empuxo else 0.0)
        f.create.CreateSoilPressureLoad(a[0], a[1], b[0], b[1])
        self.log(f"{topo}: empuxo {'' if resto else 'do muro '}{nome} de {base} a {topo}, {p_base:g} → {p_topo:g} tf/m² (acidental {q_base:g} → "
                 f"{q_topo:g}) no caso {self.caso_empuxo}")

    def _viga_inercia(self, viga, op: tuple) -> None:
        """PB.8b (D-1252): divisores da inércia da viga (`Beam.GetBeamInertia()`, classe BeamInertia do tqs-3.0.23:
        `torsionalMomentMode` 1 = divisor próprio em `torsionalMomentDivider`; `inertiaMomentDivider` ≠ 0 = divisor à
        flexão) e «de compatibilização» (`BeamDetailing.detailable` 2). Hipótese: o LDF grava «TOR»/«FLE» com esses
        divisores como estão."""
        _, pl, nome, tor, fle, compat = op
        try:
            ine = viga.GetBeamInertia()
            if tor:
                ine.torsionalMomentMode = 1
                ine.torsionalMomentDivider = float(tor)
            if fle:
                ine.inertiaMomentDivider = float(fle)
            if compat:
                viga.beamDetailing.detailable = 2
            self.log(f"{pl}: viga {nome}, divisor à torção {tor or '—'}, à flexão {fle or '—'}, "
                     f"compatibilização {1 if compat else 0}")
        except Exception as erro:                            # noqa: BLE001 — a rodada mostra o que o pacote aceita
            self.log(f"{pl}: AVISO viga {nome} sem inércia/compatibilização ({erro}); ajuste à mão")

    def _viga_protendida(self, viga, op: tuple) -> None:
        """VI.11b2: `Beam.beamDetailing.prestressed` e `.vproInterface` (0/1): a viga sai para o V-PRO."""
        det = viga.beamDetailing
        det.prestressed = 1
        det.vproInterface = 1
        self.log(f"{op[1]}: {op[2]} protendida ({det.prestressed}), interface com o V-PRO ({det.vproInterface})")

    def _viga_transicao(self, viga, op: tuple) -> None:
        """D-1624: «Considerar como viga de transição» (`Beam.beamBond.transferGirder` do tqs-3.0.23: 0 pela geometria,
        1 sim, 2 não)."""
        _, pl, nome, valor = op
        try:
            viga.beamBond.transferGirder = int(valor)
            self.log(f"{pl}: viga {nome}, transição {'sim' if valor == 1 else 'não'}")
        except Exception as erro:                            # noqa: BLE001 — a rodada mostra o que o pacote aceita
            self.log(f"{pl}: AVISO viga {nome} sem a marca de transição ({erro}); ajuste à mão")

    def _apoio_planta(self, modelo, f, op) -> None:
        """D-2940: o «pilar» FUNDACAO SVENTO NDETALHAR FICTICIO do TQS com apoio elástico só na planta (IP.1): pilar
        marcado como fundação, com a lista de plantas só dela, `ColumnCoil` elástico nas 6 direções (o ELA do LDF) e
        `ColumnBoundaryCond` elástico contínuo (APO 'EC' e CML). Os dados atuais ficam de um pilar para o outro: tudo
        volta ao que era depois."""
        M = self.M
        _, pl, nome, num, tit, sec, b, h, ang, centro, ela, cml, fict, detalhavel = op
        dados = modelo.current.globalColumnData.columnData
        det, molas = dados.columnDetailing, dados.columnCoil
        contorno = dados.columnBoundaryCond
        direcoes = (M.COLUMNCOIL_IRES_IRX, M.COLUMNCOIL_IRES_IRY, M.COLUMNCOIL_IRES_IRZ, M.COLUMNCOIL_IRES_ITX,
                    M.COLUMNCOIL_IRES_ITY, M.COLUMNCOIL_IRES_ITZ)
        grelha = (M.COLUMNSPRING_IRX, M.COLUMNSPRING_IRY, M.COLUMNSPRING_ITZ)
        antes = (dados.columnIsAFoundation, dados.columnWindSupport, det.isFictitious, det.isDetailable,
                 contorno.bearingModel, [(molas.GetSupportType(d), molas.GetCoil(d)) for d in direcoes],
                 [contorno.GetSpringValue(d) for d in grelha])
        self._geometria(dados.columnGeometry, None, sec, b, h, ang, None)
        dados.columnInsertion.insertionType = 0                              # pelo centro
        dados.columnSloped = 0
        dados.columnStarts = M.COLUMNSTART_NASCEDIRT
        self._ident(dados.columnIdent, num, tit)
        dados.columnIsAFoundation, dados.columnWindSupport = 1, 0
        det.isFictitious, det.isDetailable = int(fict), int(detalhavel)
        for d, k in zip(direcoes, ela):
            molas.SetSupportType(d, M.COLUMNCOIL_IAPOPOR_ELASTICO)
            molas.SetCoil(d, k)
        contorno.bearingModel = M.COLUMNBEARING_ELACONT
        for d, k in zip(grelha, cml):
            contorno.SetSpringValue(d, k)
        lista = f.current.floorColumnData.columnFloorNames
        lista.Clear()
        lista.EnterFloor(0, pl)
        col = f.create.CreateColumn(centro[0], centro[1])
        ident = getattr(col, "columnIdent", None)
        if ident is not None:
            self._ident(ident, num, tit)
        self.log(f"{pl}: {nome} fundação com apoio elástico só na planta (número "
                 f"{getattr(ident, 'objectNumber', '?')})")
        (dados.columnIsAFoundation, dados.columnWindSupport, det.isFictitious, det.isDetailable,
         contorno.bearingModel) = antes[:5]
        for d, (tipo, k) in zip(direcoes, antes[5]):
            molas.SetSupportType(d, tipo)
            molas.SetCoil(d, k)
        for d, k in zip(grelha, antes[6]):
            contorno.SetSpringValue(d, k)

    def _pilar_base(self, pilar, op) -> None:
        """BR.4 (D-1406): o DFS da base da estaca broca no pilar criado, o mesmo `ColumnDetailing.baseRecess` do DFS
        da fundação (PB.8, sonda da rodada 9)."""
        _, nome, dfs = op
        try:
            pilar.columnDetailing.baseRecess = dfs
            self.log(f"pilar {nome}: DFS da base {dfs:g} cm (baseRecess, estaca broca)")
        except Exception as erro:                    # noqa: BLE001 — a rodada mostra o que o pacote aceita
            self.log(f"pilar {nome}: AVISO sem o DFS da base {dfs:g} ({erro}); ajuste à mão")

    def _pilar_cortina(self, col, op: tuple) -> None:
        """PB.7b (D-1176): «Simula cortina» do pilar (`ColumnDetailing.isCurtain`; no LDF «CORTINA» na linha do pilar,
        rodada EST-PB7BQ). O pacote tqs-3.0.23 não tem a exposição do pilar (só a da viga)."""
        nome = op[1]
        try:
            det = col.columnDetailing
            det.isCurtain = 1 if op[2] else 0
            self.log(f"pilar {nome}: simula cortina {det.isCurtain}")
        except Exception as erro:                    # noqa: BLE001 — a rodada mostra o que o pacote aceita
            self.log(f"pilar {nome}: AVISO sem «simula cortina» ({erro}); ajuste à mão")

    COMPONENTES = {"FX": "TPLOAD_FORCFX", "FY": "TPLOAD_FORCFY", "FZ": "TPLOAD_FORCFZ", "MX": "TPLOAD_FORCMX",
                   "MY": "TPLOAD_FORCMY"}

    def _carga(self, floor, tipo: int, g: float, q: float, adicionais: tuple = (), componentes: tuple = ()) -> None:
        """Valores da carga atual da planta: caso 1 (G e Q do Estructo) e os casos de grelha dos casos do usuário
        (PB.1). Os dados atuais ficam de um lançamento para o outro, então todo caso de grelha usado no edifício é
        zerado antes (`self.casos_grelha`); `componentes` = as outras TPLOAD da carga concentrada (FX…MY)."""
        tipos = {"": tipo, **{c: getattr(self.M, self.COMPONENTES[c]) for c in componentes}}
        if "FZ" in tipos:
            tipos.pop("FZ")
        valores = {(tipo, 1): (g, q)}
        for comp, k, gk, qk in adicionais:
            t = tipo if comp in ("", "FZ") else getattr(self.M, self.COMPONENTES[comp])
            antes = valores.get((t, k), (0.0, 0.0))
            valores[(t, k)] = (antes[0] + gk, antes[1] + qk)
        for t in set(tipos.values()):
            carga = floor.current.floorLoadData.GetLoad(t)
            for k in getattr(self, "casos_grelha", (1,)):
                gk, qk = valores.get((t, k), (0.0, 0.0))
                carga.SetAlpha(k, 0)
                carga.SetMainLoad(k, gk)
                carga.SetLiveLoad(k, qk)

    def _base_elastica(self, laje, op) -> None:
        """BE.2 (D-2093): «Laje sobre base elástica» na laje criada (`Slab.slabGrid`, classe SlabGrid do TQSModel.py
        2.1.7: elstBase 1, molas de translação por nó em tf/m; o BEL k, kx, ky do LDF)."""
        _, pl, nome, kz, kx, ky = op
        try:
            g = laje.slabGrid
            g.elstBase = 1
            g.elstBaseTzSpring, g.elstBaseTxSpring, g.elstBaseTySpring = kz, kx, ky
            self.log(f"{pl}: laje {nome} sobre base elástica, molas Tz {g.elstBaseTzSpring:g}, Tx "
                     f"{g.elstBaseTxSpring:g}, Ty {g.elstBaseTySpring:g} tf/m por nó")
        except Exception as erro:                            # noqa: BLE001 — a rodada mostra o que o pacote aceita
            self.log(f"{pl}: AVISO laje {nome} sem base elástica ({erro}); marque à mão «Laje sobre base elástica» "
                     f"com mola de {kz:g} tf/m por nó (D-2093)")

    def modelo(self, ops: list[tuple]) -> None:
        M = self.M
        modelo = M.Model()
        self._mod = modelo
        if modelo.file.OpenNewModel() != 0:
            raise RuntimeError("o TQS não abriu o modelo novo")
        pisos: dict[str, object] = {}
        pilares: dict[str, tuple] = {}                 # nome → (Column do TQS, última planta de cada seção)
        # D-1111: o caso 1 e os casos adicionais; os casos 2 a 4 do TQS (peso próprio, permanentes, acidentais) não
        # são mexidos
        self.casos_grelha = (1, *(op[1] for op in ops if op[0] == "caso"))
        # PB.7: o caso EMPU (a op «caso_empuxo» também vem para cá, só para dar o número)
        self.caso_empuxo = next((op[1] for op in ops if op[0] == "caso_empuxo"), None)
        if self.caso_empuxo is not None:
            self.casos_grelha = (*self.casos_grelha, self.caso_empuxo)

        self._perfil, self._com_aco, proximo = None, False, None       # MET.21d: o perfil de aço do próximo pilar ou viga
        ultimo = None                                  # PB.6: o último objeto criado, para o «pax» seguinte

        def piso(nome):
            if nome not in pisos:
                pisos[nome] = modelo.floors.GetFloor(nome)
            return pisos[nome]
        for op in ops:
            tipo = op[0]
            self._perfil, proximo = proximo, None       # vale só para a operação seguinte (muros e cortinas são de concreto)
            if tipo == "perfil":
                proximo, self._com_aco = op[1], True
            elif tipo == "pilar":
                _, pl, nome, num, tit, sec, b, h, ang, centro, de, ate, trabalho, k, topo, rel, nasce_em, inclinado = op
                if k:
                    self._secao_nova(pilares[nome], k, sec, b, h, ang, centro, nome, de, ate, rel)
                    continue
                dados = modelo.current.globalColumnData.columnData
                # PB.5: os dados atuais ficam de um pilar para o outro: a inclinação é gravada em todos
                dados.columnSloped = 1 if inclinado else 0
                self._geometria(dados.columnGeometry, dados.columnPolygon if sec == "P" or self._perfil else None, sec, b, h, ang, rel)
                dados.columnInsertion.insertionType = 0                      # pelo centro
                # onde o pilar nasce, pelo apoio do Estructo (APOIOS_PILAR); o pilar de transição nasce em viga
                dados.columnStarts = getattr(M, NASCE_TQS.get(nasce_em, "COLUMNSTART_NASCEDIRT"))
                # PB.8b (D-1252) e D-1625: `Pilar.trabalho` → ColumnData.columnModel (COLUMNUSE_xxx do tqs-3.0.23)
                dados.columnModel = getattr(M, COLUMNUSE_TQS.get(trabalho, "COLUMNUSE_COMPRESSAO"),
                                            COLUMNUSE_NUMERO[COLUMNUSE_TQS.get(trabalho, "COLUMNUSE_COMPRESSAO")])
                self._ident(dados.columnIdent, num, tit)
                f = piso(pl)
                lista = f.current.floorColumnData.columnFloorNames
                lista.Clear()
                lista.EnterFloor(0, de)
                lista.EnterFloor(1, topo)
                col = ultimo = f.create.CreateColumn(centro[0], centro[1])
                # o número dos dados atuais não bastou na V26 (renumerou P1..P17): grava também no pilar criado
                ident = getattr(col, "columnIdent", None)
                if ident is not None:
                    self._ident(ident, num, tit)
                pilares[nome] = (col, [ate])
                self.log(f"{pl}: pilar {nome} ({de} a {topo}; lista com {lista.floorNumber} plantas; número "
                         f"{getattr(ident, 'objectNumber', '?')})")
            elif tipo == "apoio_planta":
                self._apoio_planta(modelo, piso(op[1]), op)
            elif tipo == "fundacao":
                ultimo = self._fundacao(modelo, piso(op[1]), op)
            elif tipo == "fundacao_dfs":
                _, pl, nome, dfs, nomes = op
                alvos = [(nome, ultimo)] + [(n, pilares[n][0]) for n in nomes if n in pilares]
                for quem, obj in alvos:
                    try:
                        obj.columnDetailing.baseRecess = dfs
                        self.log(f"{pl}: {quem} DFS {dfs:g} (baseRecess)")
                    except Exception as erro:                # noqa: BLE001 — a rodada mostra o que o pacote aceita
                        self.log(f"{pl}: AVISO {quem} sem DFS {dfs:g} ({erro}); ajuste à mão")
            elif tipo == "viga":
                _, pl, nome, num, tit, pontos, b, h, dfs, g, q, adic = op
                f = piso(pl)
                dv = f.current.floorBeamData
                geo = dv.beamGeometry
                geo.width, geo.depth, geo.eccentricity, geo.recess = b, h, 0.0, dfs
                if self._com_aco:
                    _aco().na_viga(geo, self._perfil, self._charset())
                dv.beamInsertion.insertBy = 2                                 # pelo eixo
                self._ident(dv.beamIdent, num, tit)
                self._carga(f, M.TPLOAD_CARVIG, g, q, adic)
                ultimo = f.create.CreateBeam(pontos)
                self.log(f"{pl}: viga {nome}")
            elif tipo == "contorno_livre":
                _, pl, nome, a, b_, repetido = op
                if not repetido:
                    self._contorno_livre(piso(pl), pl, nome, a, b_)
                else:
                    self._contornos.setdefault((pl, nome), [])
            elif tipo == "intersecoes":
                piso(op[1]).util.DoIntersections()
            elif tipo == "laje_contorno":
                self._contorno_laje[(op[1], op[2])] = list(op[3])
            elif tipo == "laje":
                _, pl, nome, num, tit, ponto, esp, reb, g, q, nerv, adic = op
                f = piso(pl)
                dl = f.current.floorSlabData
                geo = dl.slabGeometry
                geo.type, geo.thickness, geo.recess = M.SLABTYPE_MACICA, esp, reb
                if nerv:
                    self._nervura(geo, nerv)
                self._ident(dl.slabIdent, num, tit)
                self._carga(f, M.TPLOAD_CARLAJ, g, q, adic)
                laje = ultimo = f.create.CreateSlab(ponto[0], ponto[1], float(nerv["angulo"]) if nerv else 0.0)
                if laje is None or (hasattr(laje, "m_laje") and laje.m_laje is None):
                    # PB.8 (sonda R7): o CreateSlab devolve um Slab mesmo sem achar o contorno; m_laje None = falhou
                    self._laje_falhou(f, pl, nome)
                    continue
                self._lajes[(pl, nome)] = laje
                if nerv:
                    self._formas(f, laje, nerv)
                self.log(f"{pl}: laje {nome}" + (f" {'treliçada' if nerv.get('trelicada') else 'nervurada'}, "
                                                  f"{len(nerv['vazios'])} fôrmas" if nerv else ""))
            elif tipo == "furo":
                _, pl, nome, pontos = op
                if (pl, nome.split(" (")[0]) in self._lajes_falhas:
                    self.log(f"{pl}: AVISO furo na laje {nome} não criado (a laje não nasceu; o furo solto derruba o "
                             "FXEXTME)")
                    continue
                f = piso(pl)
                f.create.CreateSlabOpening(self._poligono(pontos), 0, 0)       # 0: furo (respeita nervuras), normal
                self.log(f"{pl}: furo na laje {nome}")
            elif tipo == "furo_viga":
                self._furo_viga(piso(op[1]), op)
            elif tipo == "capitel":
                _, pl, nome, pontos, esp = op
                if (pl, nome) in self._lajes_falhas:
                    continue
                f = piso(pl)
                f.current.floorSlabData.dropPanelThickness = esp               # hipótese: altura total (cm)
                f.create.CreateDropPanel(self._poligono(pontos))
                self.log(f"{pl}: capitel na laje {nome}")
            elif tipo in ("carga_concentrada", "carga_linear", "carga_area") and self._em_laje_falha(op):
                continue
            elif tipo == "carga_concentrada":
                _, pl, ponto, g, q, adic = op
                f = piso(pl)
                self._carga(f, M.TPLOAD_FORCFZ, g, q, adic, componentes=tuple(self.COMPONENTES))
                f.create.CreateConcentratedLoad(ponto[0], ponto[1])
            elif tipo == "carga_linear":
                _, pl, a, b_, g, q, adic = op
                f = piso(pl)
                self._carga(f, M.TPLOAD_CARLIN, g, q, adic)
                ultimo = f.create.CreateLinearyDistributedLoad(a[0], a[1], b_[0], b_[1])
            elif tipo == "pax":
                # PB.6 (D-1174): o elemento recém-criado no piso auxiliar (`auxiliaryFloor`, Beam/Slab/carga; exemplo
                # TSTMODEL3.PY lê o «Pax» da viga)
                _, pl, que, nome, n = op
                if not self.pax_gravado.get(pl, True):
                    self._sem_pax(pl, que, nome, int(n), ultimo)
                    continue
                try:
                    ultimo.auxiliaryFloor = int(n)
                    self.log(f"{pl}: {que} {nome} no piso auxiliar {ultimo.auxiliaryFloor}")
                except Exception as erro:                    # noqa: BLE001 — a rodada mostra o que o pacote aceita
                    self.log(f"{pl}: AVISO {que} {nome} sem piso auxiliar {n} ({erro}); ajuste à mão")
            elif tipo == "viga_detalhe":
                # PB.7 (D-1175): BeamDetailing da viga recém-criada (simulatesCurtain, exposure 1 = contato com o solo)
                _, pl, nome, cortina, solo = op
                try:
                    det = ultimo.beamDetailing
                    if cortina:
                        det.simulatesCurtain = 1
                    if solo:
                        det.exposure = 1
                    self.log(f"{pl}: viga {nome}, simula cortina {det.simulatesCurtain}, exposição {det.exposure}")
                except Exception as erro:                    # noqa: BLE001 — a rodada mostra o que o pacote aceita
                    self.log(f"{pl}: AVISO viga {nome} sem os dados de detalhamento ({erro}); ajuste à mão")
            elif tipo == "empuxo":
                self._empuxo(modelo, piso(op[1]), op)
            elif tipo == "pilar_detalhe":
                _, nome, fict, detalhavel = op
                col = pilares[nome][0]
                try:
                    det = col.columnDetailing
                    det.isFictitious = 1 if fict else 0
                    det.isDetailable = 1 if detalhavel else 0
                    self.log(f"pilar {nome}: fictício {det.isFictitious}, detalhável {det.isDetailable}")
                except Exception as erro:                    # noqa: BLE001
                    self.log(f"pilar {nome}: AVISO sem os dados de detalhamento ({erro}); ajuste à mão")
            elif tipo == "laje_plana":
                _, pl, nome, apoiados = op
                laje = self._lajes.get((pl, nome))
                try:
                    laje.slabDetailing.flatSlab = 1
                    self.log(f"{pl}: laje {nome} plana (apoia o pilar que nasce em laje: {', '.join(apoiados)})")
                except Exception as erro:                    # noqa: BLE001 — a rodada mostra o que o pacote aceita
                    self.log(f"{pl}: AVISO laje {nome} sem «laje plana» ({erro}); marque à mão, senão o FXEXTME "
                             f"para (pilar {', '.join(apoiados)} nasce nela, D-1720)")
            elif tipo == "laje_base_elastica":
                self._base_elastica(self._lajes.get((op[1], op[2])), op)
            elif tipo == "pilar_cortina":
                self._pilar_cortina(pilares[op[1]][0], op)
            elif tipo == "pilar_fora_fundacao":
                try:
                    pilares[op[1]][0].columnDetailing.canStartOutOfFoundation = 1
                    self.log(f"pilar {op[1]}: pode nascer fora do piso fundação (nasce em pilar)")
                except Exception as erro:                    # noqa: BLE001 — a rodada mostra o que o pacote aceita
                    self.log(f"pilar {op[1]}: AVISO sem «pode nascer fora do piso fundação» ({erro})")
            elif tipo == "pilar_topo":
                _, nome, dft = op
                try:
                    pilares[nome][0].columnDetailing.topRecess = dft
                    self.log(f"pilar {nome}: rebaixo do topo {dft:g} cm (topRecess)")
                except Exception as erro:                    # noqa: BLE001 — a rodada mostra o que o pacote aceita
                    self.log(f"pilar {nome}: AVISO sem o rebaixo do topo {dft:g} ({erro}); ajuste à mão")
            elif tipo == "pilar_base":
                self._pilar_base(pilares[op[1]][0], op)
            elif tipo == "viga_inercia":
                self._viga_inercia(ultimo, op)
            elif tipo == "viga_protendida":
                self._viga_protendida(ultimo, op)
            elif tipo == "viga_transicao":
                self._viga_transicao(ultimo, op)
            elif tipo == "carga_area":
                _, pl, pontos, g, q, adic, nome = op
                f = piso(pl)
                self._carga(f, M.TPLOAD_CARARE, g, q, adic)
                f.create.CreateAreaDistributedLoad(self._poligono(pontos))
                self.log(f"{pl}: carga por área {nome}")
        self._nos_e_trechos(piso, ops)
        for op in ops:
            if op[0] == "pilar_nasce_em_pilar":                         # D-3791: só depois de os nós estarem marcados
                pilares[op[1]][0].columnStarts = M.COLUMNSTART_NASCEPIFU
                self.log(f"pilar {op[1]}: nasce em pilar (marcado depois dos nós das vigas)")
        if modelo.file.Save() != 0:
            raise RuntimeError("o TQS não salvou o modelo")
        modelo.file.Close()
        self.log("modelo salvo")


def _corrigir_beam_opening(M) -> None:
    """A classe `BeamOpening` do pacote tqs-3.0.23 (TQSModel.py) não herda de SMObject, mas o `__init__` chama
    `super().__init__(model, furovig)`, que no Python cai em `object.__init__` com argumentos (TypeError) e derruba o
    `floorBeamData.beamOpening` e o retorno do `CreateBeamOpening` (o furo já criado no Modelador). O conserto só refaz o
    `__init__` com os mesmos atributos (`m_model`, `m_furovig`) mais o `m_objme` de SMObject; nada é gravado no pacote."""
    cls = getattr(M, "BeamOpening", None)
    if cls is None or getattr(cls, "_estructo_corrigido", False):
        return
    try:
        cls(None, None)
        return                                          # outra versão do pacote, já sem o defeito
    except TypeError:
        pass

    def __init__(self, model, furovig):
        self.m_model = model
        self.m_furovig = furovig
        self.m_objme = furovig
    cls.__init__ = __init__
    cls._estructo_corrigido = True


def _fechado(pontos) -> list:
    """Polígono fechado, com o primeiro vértice repetido no fim, como no exemplo oficial TSTMODEL2.PY (CriarPilarGen):
    o TQS toma o último ponto do Polygon como fechamento; sem a repetição, o último vértice sumia (rodada L/U de
    29/11/2026: o L de 6 vértices saiu pentágono no LDF, 675 cm² em vez de 975)."""
    pts = [tuple(p) for p in pontos]
    if pts and pts[0] != pts[-1]:
        pts.append(pts[0])
    return pts


def inserir_estacas(B, nome: str, pasta_tqs: str, ests: list[tuple]) -> str | None:
    """SE.5g (D-2853): as estacas do radier, pelo comando do Modelador, com o modelo já salvo e fechado. Devolve o erro, que segura o
    processamento: sem as estacas o TQS calcularia o radier só no solo."""
    try:
        import estacas_radier
        ed = B.Building()
        ed.file.SuppressMessages(1)
        if ed.file.Open(nome) != 0:
            raise RuntimeError(f"o TQS não abriu {nome}")
        fp = ed.floorsplan
        numeros = {fp.GetName(i): fp.GetProjectNumber(i) for i in range(fp.floorsPlanNumber)}
        # o editor roda noutro processo e precisa achar o mesmo pacote TQS deste Python
        estacas_radier.lancar(Path(pasta_tqs), ests, numeros, str(Path(B.__file__).resolve().parent.parent))
        return None
    except Exception as falha:                       # noqa: BLE001 — o edifício já está montado
        return (f"estacas do radier não inseridas ({falha}). Insira-as no Modelador (Lajes, Radier, Dados de estacas e Inserir estacas) "
                "e processe pelo gerenciador (D-2853)")


def conferir_estacas(pasta_tqs: str, ests: list[tuple]) -> list[str]:
    try:
        import estacas_radier
        return estacas_radier.conferir(Path(pasta_tqs), ests)
    except (OSError, ValueError, ImportError) as falha:
        return [f"estacas do radier não conferidas na grelha do TQS ({falha})"]


def _por_planta(ops: list[tuple], tipo: str) -> dict[str, list[tuple]]:
    saida: dict[str, list[tuple]] = {}
    for op in ops:
        if op[0] == tipo:
            saida.setdefault(op[1], []).append(op[2:])
    return saida


# T.11f: processamento em lote na V26 (TQSExec) e o arquivo que liga a pasta da ida ao edifício montado. gridDraw=1:
# sem o desenho da grelha o lote parava na extração da grelha (FGREEXT/FXEXTME, rodada base de 29/11/2026)
PROCESSAMENTO = dict(floorPlan=2, slabs=1, beams=2, columnsData=1, columns=1, columnsReport=1, gridModel=1,
                     gridDraw=1, gridExtr=1, gridAnalysis=1, gridSlabsTrnsf=1, frameModel=1, frameAnalysis=1,
                     frameBeamsTrnsf=1, frameColumnsTrnsf=1, foundations=1)
MONTADO = "tqs_edificio.json"


def processar(TQSExec, nome: str, pasta_tqs=None, vigas_grelha: bool = False, plantas_prontas: bool = False):
    """Processamento global do edifício novo pelo gerenciador do TQS em lote: plantas, grelha, pórtico, vigas
    (dimensionamento: RELGER), pilares (LISPIL) e fundações (BLOCO.LST), as listagens que o «Comparar resultados» lê.

    O `Job` grava o GERENCIADOR.DAT na pasta ATUAL, e o pacote TQS muda a pasta atual para a do último pavimento
    montado (1ª rodada na V26, 28/11/2026: o arquivo foi parar em «Reservatório»); por isso entra antes na raiz do
    edifício novo. Devolve o texto do ERROS.TXT que o gerenciador gravou nesta rodada, ou None se não houve erro.
    `vigas_grelha` (T.12b2): as vigas ficam com os esforços da grelha, só verticais (frameBeamsTrnsf=0: sem a
    transferência dos esforços do pórtico para as vigas, e gridBeamsTrnsf=1: com a da grelha; conferir no cabeçalho do
    VGESFS.LST). `plantas_prontas` (MET.21d): as fôrmas já saíram pelo `aco_no_tqs.formas`."""
    import time
    desde = time.time() - 1.0
    if pasta_tqs:
        os.chdir(pasta_tqs)
    job = TQSExec.Job()
    job.EnterTask(TQSExec.TaskFolder(nome, TQSExec.TaskFolder.FOLDER_FRAMES))
    # achado da ponte (29/11/2026): só frameBeamsTrnsf=0 deixa as vigas como contínuas, sem esforço nenhum; os esforços
    # da grelha só chegam às vigas com gridBeamsTrnsf=1
    grelha = {"frameBeamsTrnsf": 0, "gridBeamsTrnsf": 1} if vigas_grelha else {}
    job.EnterTask(TQSExec.TaskGlobalProc(**{**PROCESSAMENTO, **grelha, **({"floorPlan": 0} if plantas_prontas else {})}))
    # PB.2b: caixas de erro dos programas do TQS fechadas e copiadas para JANELAS-TQS.TXT (sem janela na tela)
    with _vigia(pasta_tqs) as vigia:
        job.Execute()
    if vigia.fechadas:
        print(f"{len(vigia.fechadas)} caixa(s) de erro do TQS fechada(s) no lote; textos em {JANELAS}")
    if SEGUNDO_PLANO and hasattr(vigia, "minimizadas") and not vigia.minimizadas:
        print("AVISO: o lote do TQS rodou sem nenhuma janela minimizada pela vigia; confira se ela reconheceu o lote "
              "(caixas de erro podem ter ficado na tela)")
    erro = erro_do_processamento(pasta_tqs, desde) if pasta_tqs else None
    return erro or (carga_provisoria(pasta_tqs) if plantas_prontas and pasta_tqs else None)


def carga_provisoria(pasta_tqs) -> str | None:
    """D-3850: a etapa de plantas do lote calcula, nas vigas de transição, a carga do pilar que nasce nelas (CTFMOM, «Lançando
    carga de … do pilar … na viga …» no GREFOR.LST). Com as plantas prontas ela não roda, e cada pilar desses entra na grelha com
    10.000 tf provisórias, que estragam a grelha, o pórtico e os pilares sem nenhum erro no TQS."""
    ruins = []
    for lst in sorted(Path(pasta_tqs).glob("*/GREFOR.LST")):
        texto = lst.read_bytes().decode("cp1252", errors="replace")
        somas = [float(x) for x in re.findall(r"cargas verticais\.*\(barras\)\.*\s+(-?[\d.]+)\s*tf", texto)]
        if max(map(abs, somas), default=0.0) >= CARGA_PROVISORIA_TF and "Lançando carga" not in texto:
            ruins.append(lst.parent.name)
    return (f"{', '.join(ruins)}: a carga do pilar que nasce em viga entrou com o valor provisório do TQS (10.000 tf); não use os "
            "resultados deste edifício. Abra-o no TQS, corrija a planta em que a extração de formas para e processe pelo gerenciador, "
            "ou ache as peças com o conserta_formas.py (D-3850)") if ruins else None


CARGA_PROVISORIA_TF = 10000.0


def processar_planta_a_planta(erro_do_lote: str, TQSExec, nome: str, pasta_tqs, plantas: list[str], **opcoes):
    """D-3850: o FXEXTME às vezes grava o LDF completo da planta e sai com erro, e o lote para ali sem dizer por quê. As fôrmas
    saem então planta a planta, com o FXFORMAS conferindo cada LDF: sem erro dele, o lote segue com as plantas prontas; com
    erro, volta a mensagem do TQS (o elemento, ou o limite de área da licença) de todas as plantas de uma vez."""
    print("a extração de formas parou no lote; tentando planta a planta (D-3850)...")
    with _vigia(pasta_tqs):
        erro = _aco().formas(pasta_tqs, plantas[::-1], [],
                             _aco().pasta_dos_programas(sys.executable, getattr(TQSExec, "__file__", sys.executable)))
    return f"{erro_do_lote}\n{erro}" if erro else processar(TQSExec, nome, pasta_tqs, **{**opcoes, "plantas_prontas": True})


SEGUNDO_PLANO = True                        # regra de 05/12: rodadas no TQS em segundo plano (--primeiro-plano desliga)


def _vigia(pasta):
    """PB.2b: caixas de mensagem do TQS fechadas e copiadas para <pasta>/JANELAS-TQS.TXT (`tools/tqs_ponte/janelas.py`)."""
    aqui = str(Path(__file__).resolve().parent)
    if aqui not in sys.path:
        sys.path.insert(0, aqui)
    try:
        from janelas import VigiaDeJanelas
    except ImportError:                     # pasta de ida antiga, sem o janelas.py: monta sem a vigia
        print("aviso: janelas.py não está ao lado do montar_no_tqs.py; caixas de erro do TQS ficarão na tela")
        import contextlib
        return contextlib.nullcontext(SimpleNamespace(fechadas=[]))
    return VigiaDeJanelas(Path(pasta) / JANELAS if pasta else None, segundo_plano=SEGUNDO_PLANO)


JANELAS = "JANELAS-TQS.TXT"


def erro_do_processamento(pasta_tqs, desde: float):
    """ERROS.TXT da raiz do edifício gravado depois de `desde`: o gerenciador do TQS escreve ali o erro que parou o
    processamento global (1ª rodada na V26: FXEXTME, extração gráfica de formas da Cobertura). O texto é ANSI."""
    arq = Path(pasta_tqs) / "ERROS.TXT"
    if not arq.is_file() or arq.stat().st_mtime < desde:
        return None
    return arq.read_bytes().decode("cp1252", errors="replace").strip()


def gravar_volta(B, nome: str, M=None, pasta_tqs: str | None = None) -> None:
    """PB.3: lê de volta pela API os critérios do edifício montado (`ler_do_tqs.py`) e grava o volta.json onde a
    importação do Estructo procura; a conferência «ida e volta» (PB.8) compara os dois lados. Falha só avisa."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import ler_do_tqs
        destino = ler_do_tqs.PASTA_PADRAO / f"{nome}.json"
        ed = B.Building()
        ed.file.SuppressMessages(1)
        if ed.file.Open(nome) != 0:
            raise RuntimeError(f"o TQS não abriu {nome}")
        dados = ler_do_tqs.ler(ed, B)
        if M is not None and pasta_tqs:
            try:                                    # PB.5b: furos de viga, que o LDF não traz
                dados.update(ler_do_tqs.ler_do_modelo(M, pasta_tqs, [p["nome"] for p in dados["plantas"]]))
                print(f"{len(dados['furos_viga'])} furo(s) de viga e {len(dados['empuxos'])} carga(s) de empuxo "
                      "lido(s) do modelo")
            except Exception as erro:               # noqa: BLE001 — sem os furos, a volta deixa os do Estructo
                print(f"aviso: não li os furos de viga do modelo ({erro})")
        dados["edificio"] = nome
        from datetime import datetime
        dados["lido_em"] = datetime.now().strftime("%d/%m/%Y %H:%M")
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"critérios lidos de volta do TQS: {destino}")
    except Exception as erro:                        # noqa: BLE001 — a montagem já terminou
        print(f"aviso: não li os critérios de volta do TQS ({erro}); rode ler_do_tqs.py {nome}")


def gravar_montado(pasta_ida: Path, nome: str, pasta_tqs: str, processado: bool) -> Path:
    """`tqs_edificio.json` ao lado do ida.json: o Estructo acha sozinho o edifício montado («TQS › Trazer do TQS»)."""
    import datetime
    arq = Path(pasta_ida) / MONTADO
    arq.write_text(json.dumps({"formato": "estructo-tqs-montado", "versao": 1, "edificio": nome, "pasta": pasta_tqs,
                               "processado": processado,
                               "data": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    return arq


def usar_pacote_da_instalacao(raiz: Path = Path(r"C:\TQSW"), destino: Path | None = None) -> Path | None:
    """D-3781: o pacote `TQS` deste Python pode ser o de outra versão do TQS, mesmo que o pip mostre a versão certa (a troca
    V26 → V25 regravou os arquivos). O pacote antigo monta sem erro, mas perde a fôrma da nervurada e da treliçada no LDF
    e o FXEXTME para. Se os arquivos instalados não são os do tqs-*.whl da instalação, extrai o .whl numa pasta à parte e
    a põe na frente; o Python do usuário não muda. Devolve a pasta usada, ou None se não precisou."""
    import importlib.util
    import os
    import zipfile
    whl = max((raiz / "EXEC" / "Python").glob("tqs-*.whl"), key=lambda p: p.stat().st_mtime, default=None)
    if whl is None:
        return None
    achado = importlib.util.find_spec("TQS")
    atual = Path(achado.origin).parent if achado is not None and achado.origin else None
    with zipfile.ZipFile(whl) as z:
        modulos = [n for n in z.namelist() if re.fullmatch(r"TQS/\w+\.py", n)]
        if not modulos or (atual is not None and all((atual / Path(n).name).is_file()
                                                     and (atual / Path(n).name).read_bytes() == z.read(n) for n in modulos)):
            return None
        base = destino or Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Estructo" / "pacote-tqs"
        pasta = base / f"{whl.stem}-{whl.stat().st_mtime_ns}"
        for n in modulos:
            alvo = pasta / n
            if not alvo.is_file() or alvo.read_bytes() != z.read(n):
                alvo.parent.mkdir(parents=True, exist_ok=True)
                alvo.write_bytes(z.read(n))
    sys.path.insert(0, str(pasta))
    importlib.invalidate_caches()
    print(f"pacote TQS deste Python diferente do da instalação: usando o {whl.name}, extraído em {pasta} (D-3781)")
    return pasta


def importar_tqs():
    """O pacote `TQS` do Python do TQS; se este Python não o enxerga, procura nas pastas vizinhas do executável."""
    if "TQS" not in sys.modules:
        usar_pacote_da_instalacao()
    try:
        from TQS import TQSBuild, TQSExec, TQSModel
        return TQSBuild, TQSModel, TQSExec
    except ImportError:
        exe = Path(sys.executable).resolve()
        for pasta in (exe.parent, exe.parent.parent, exe.parent.parent / "Python", exe.parent.parent.parent / "Python"):
            if (pasta / "TQS" / "__init__.py").is_file():
                sys.path.insert(0, str(pasta))
                from TQS import TQSBuild, TQSExec, TQSModel
                return TQSBuild, TQSModel, TQSExec
        raise SystemExit("não achei o pacote TQS neste Python: instale o tqs-*.whl de TQSW\\EXEC\\Python pelo pip "
                     "(o MONTAR-NO-TQS.bat oferece isso)")


def nome_do_edificio(dados: dict) -> str:
    base = re.sub(r"[^\w-]+", "-", dados["edificio"]["nome"]).strip("-").upper() or "EDIFICIO"
    return f"EST-{base}"[:40]


def familias_do_catalogo(texto: str) -> dict[str, tuple[str, set[str]]]:
    """D-2942: o ENCHTRE.DAT do TQS por fabricante: {fabricante: (bloco de texto, enchimentos dele)}. As versões
    antigas do TQS preenchem os nomes com nulos, que saem."""
    texto = texto.replace("\0", "")
    familias: dict[str, tuple[str, set[str]]] = {}
    for bloco in re.split(r"(?m)^(?=\[)", texto):
        m = re.match(r"\[([^\]]+)\]", bloco)
        if m:
            familias[m.group(1).strip()] = (bloco, {q.strip() for q in re.findall(r'(?m)^\s*"([^"]*)"', bloco)})
    return familias


def completar_enchimentos(pasta: Path, ops: list[tuple], origem: Path | None) -> list[str]:
    """D-2942: a treliçada com enchimento fora do ENCHTRE.DAT do edifício perde a altura da nervura (HN 0) e derruba o
    FXEXTME sem mensagem. O fabricante que não tem o enchimento usado passa a ser o do ENCHTRE.DAT de origem (o da obra,
    `--enchtre`); devolve os que continuam faltando."""
    usados = {tuple(op[10]["catalogo_tqs"]) for op in ops
              if op[0] == "laje" and op[10] and op[10].get("trelicada") and op[10].get("catalogo_tqs")}
    arquivo = pasta / "ENCHTRE.DAT"
    texto = arquivo.read_text(encoding="latin-1").replace("\0", "") if arquivo.exists() else ""
    da_obra = familias_do_catalogo(origem.read_text(encoding="latin-1")) if origem else {}
    atuais = familias_do_catalogo(texto)
    faltam = []
    trocar = {}
    for fabricante, enchimento in sorted(usados):
        if enchimento in atuais.get(fabricante, ("", set()))[1]:
            continue
        if enchimento in da_obra.get(fabricante, ("", set()))[1]:
            trocar[fabricante] = da_obra[fabricante][0]
        else:
            faltam.append(f"{enchimento} ({fabricante})")
    if trocar:
        for fabricante, bloco in trocar.items():
            if fabricante in atuais:
                texto = texto.replace(atuais[fabricante][0], bloco.rstrip() + "\n\n", 1)
            else:
                texto = texto.rstrip() + "\n\n" + bloco.rstrip() + "\n"
        arquivo.write_text(texto, encoding="latin-1")
    return faltam


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Monta no TQS V26 o edifício do pacote de ida do Estructo")
    ap.add_argument("ida", help="ida.json gravado por «TQS › Enviar ao TQS»")
    ap.add_argument("--gravar", action="store_true", help="cria o edifício (sem isto, só o ensaio)")
    ap.add_argument("--modelo", default=MODELO_PADRAO, help=f"modelo padrão (padrão: {MODELO_PADRAO})")
    ap.add_argument("--nome", help="nome do edifício novo (padrão: EST-<nome do edifício>)")
    ap.add_argument("--processar", action="store_true", help="depois de montar, processa no TQS em lote")
    ap.add_argument("--tudo", action="store_true", help="o mesmo que --gravar --processar")
    ap.add_argument("--manter-criterios", action="store_true",
                    help="não forçar modelo IV e vento desligado (padrão de comparação, D-658)")
    ap.add_argument("--limpos", action="store_true",
                    help="critérios PADRÃO da pasta suporte do TQS (sem modelo padrão e sem forçar o modelo IV); "
                         "vento e 2ª ordem do Estructo (obra-padrão, decisão do Eng. Rodrigo de 13/12/2026)")
    ap.add_argument("--vigas-grelha", action="store_true",
                    help="vigas com os esforços da grelha, sem os do pórtico (T.12b2: comparar com o Estructo)")
    ap.add_argument("--primeiro-plano", action="store_true",
                    help="não minimizar as janelas do TQS (o padrão é segundo plano, sem roubar o foco)")
    ap.add_argument("--pax-na-api", action="store_true",
                    help="lançar os níveis auxiliares como PAX pela API (sondas; o FXEXTME para, D-1174)")
    ap.add_argument("--minimos-das-pecas", action="store_true",
                    help="baixa os mínimos do PARFOR.DAT (pilar, viga, laje) até a menor peça da ida: o FXEXTME para com "
                         "peça abaixo do mínimo (D-3794); para obra que já existe com essas peças")
    ap.add_argument("--numeros-de-fundacao-do-tqs", action="store_true",
                    help="deixa o TQS numerar as fundações (sem a regra 8000 + pilar da D-1255): com o número fixo, o FXEXTME "
                         "de uma planta de cima pode parar sem mensagem (D-3798)")
    ap.add_argument("--balanco-min", type=float, metavar="CM",
                    help="espessura mínima de laje em balanço no PARFOR.DAT do edifício montado (padrão do TQS: 10 cm); "
                         "use o valor do edifício de origem quando ele tinha laje em balanço mais fina (D-1522)")
    ap.add_argument("--enchtre", type=Path, metavar="ARQUIVO",
                    help="ENCHTRE.DAT da obra de origem: completa o catálogo do edifício com os enchimentos das "
                         "treliçadas que a instalação do TQS não tem (D-2942)")
    args = ap.parse_args(argv)
    global SEGUNDO_PLANO
    SEGUNDO_PLANO = not args.primeiro_plano
    if args.tudo:
        args.gravar = args.processar = True
    if args.limpos:
        args.modelo = ""                     # TQSBuild.Building() novo: critérios da pasta suporte
    ida = Path(args.ida).resolve()           # antes do TQS: o pacote TQS muda a pasta atual
    enchtre = args.enchtre.resolve() if args.enchtre else None
    dados = json.loads(ida.read_text(encoding="utf-8"))
    if args.numeros_de_fundacao_do_tqs:
        sem_numero_de_fundacao(dados)
    ops, avisos = plano(dados)
    nome = args.nome or nome_do_edificio(dados)
    print(f"Edifício novo: {nome}; modelo padrão: {args.modelo or '(nenhum)'}")
    print(texto_do_plano(ops, avisos))
    if not args.gravar:
        print("\nENSAIO: nada foi gravado. Para criar o edifício, rode de novo com --gravar.")
        return 0
    TQSBuild, TQSModel, TQSExec = importar_tqs()          # só na máquina do TQS
    m = Montador(TQSBuild, TQSModel, criterios_comparacao=not args.manter_criterios, modelo_iv=not args.limpos)
    m.pax_na_api = args.pax_na_api
    with _vigia(ida.parent) as vigia:        # PB.2b: nenhuma caixa de erro do TQS fica esperando um clique
        m.edificio(nome, args.modelo, [op for op in ops if op[0] == "planta"], analise_do_pacote(dados),
                   [op for op in ops if op[0] in ("materiais", "caso", "caso_empuxo", "redutores", "acoes_indiretas",
                                                "pisos_auxiliares", "protendido")])
        for falta in completar_enchimentos(Path(m.raiz()) / nome, ops, enchtre):
            print(f"AVISO: enchimento {falta} fora do ENCHTRE.DAT do edifício: a laje treliçada fica sem altura e a "
                  "extração de fôrmas do TQS para; passe o da obra com --enchtre (D-2942)")
        if (pasta_nova := Path(m.raiz()) / nome).is_dir():
            os.chdir(pasta_nova)             # fora dela o OpenNewModel para com access violation (EST-MET-01 e 10)
        m.modelo([op for op in ops if op[0] not in ("planta", "materiais", "redutores", "acoes_indiretas",
                                                       "pisos_auxiliares", "protendido", "estacas_radier")])
    if vigia.fechadas:
        print(f"{len(vigia.fechadas)} caixa(s) de erro do TQS fechada(s) na montagem; textos em "
              f"{ida.parent / JANELAS}")
    pasta_tqs = str(m.raiz() / nome)
    if args.minimos_das_pecas:
        for linha in baixar_minimos(pasta_tqs, dados):
            print(linha)
    if args.balanco_min is not None:
        if gravar_balanco_min(pasta_tqs, args.balanco_min):
            print(f"PARFOR.DAT: {PARFOR_BALANCO_MIN} = {args.balanco_min:g} cm (--balanco-min)")
        else:
            print(f"AVISO: o PARFOR.DAT de {pasta_tqs} não tem a linha «{PARFOR_BALANCO_MIN}»; --balanco-min não valeu")
    for linha in liberar_rebaixo_fundacao(pasta_tqs, ops):
        print(linha)
    ests = [op[1:] for op in ops if op[0] == "estacas_radier" and op[1:3] not in m._lajes_falhas]
    erro = inserir_estacas(TQSBuild, nome, pasta_tqs, ests) if ests else None
    if not args.processar and _escada().plantas_com_escada(dados):
        print("AVISO: sem --processar, a escada inteira e os pisos auxiliares dela não entram no edifício (D-3871)")
    if args.processar and not erro:
        print("processando no TQS (lote)...")
        perfis, com_escada = _perfis(dados), _escada().plantas_com_escada(dados)
        if perfis or com_escada:
            with _vigia(pasta_tqs):
                erro = _aco().formas(pasta_tqs, [p["nome"] for p in dados["plantas"]], _completar_ldf(dados, perfis, com_escada),
                                     _aco().pasta_dos_programas(sys.executable, TQSExec.__file__),
                                     **({"depois_da_extracao": lambda: _escada().gravar_pisos(TQSBuild, nome, dados, pasta_tqs)} if com_escada else {}))
        opcoes = {k: True for k, v in (("vigas_grelha", args.vigas_grelha), ("plantas_prontas", perfis or com_escada)) if v}
        erro = erro or processar(TQSExec, nome, pasta_tqs, **opcoes)
        if erro and "FXEXTME" in erro and not (perfis or com_escada):
            erro = processar_planta_a_planta(erro, TQSExec, nome, pasta_tqs, [p["nome"] for p in dados["plantas"]], **opcoes)
        for aviso in conferir_estacas(pasta_tqs, ests) if ests else ():
            print("AVISO:", aviso)
    gravar_montado(ida.parent, nome, pasta_tqs, args.processar and not erro)
    with _vigia(None):                       # rodada EST-PB6D: caixa do TQS depois do lote, na leitura da volta
        gravar_volta(TQSBuild, nome, TQSModel, pasta_tqs)
    if erro:
        print(f"\nO EDIFÍCIO FOI MONTADO em {pasta_tqs}, MAS O PROCESSAMENTO NO TQS PAROU COM ERRO:\n{erro}\n"
              "Abra o edifício no TQS, corrija ou processe pelo gerenciador e depois use «TQS › Trazer do TQS».")
        return 2
    if not args.processar:
        print(f"Depois de processar no TQS, rode ler_do_tqs.py {nome} de novo: a importação ignora critérios lidos "
              "antes do último processamento (PB.3).")
    print(f"\nPronto: {pasta_tqs}. No Estructo, «TQS › Trazer do TQS» confere a montagem e compara os resultados.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
