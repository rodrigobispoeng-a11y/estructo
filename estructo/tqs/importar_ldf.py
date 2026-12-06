"""K.7b: edifício do Estructo a partir dos LDF das plantas do TQS (lidos por `estructo.tqs.ldf`). Sem Qt.

Serve para montar o edifício de validação com a geometria exata do TQS (Mod-Padrão, pedido do Eng. Rodrigo em
12/11/2026). As cotas e os pés-direitos não estão no LDF: vêm de quem chama (no Mod-Padrão, da tela de dados do
edifício do TQS). Regras (D-98):
- Pilar: no TQS a seção dada numa planta é a do lance que CHEGA a ela (a da Fundação é o trecho sobre o bloco, com
  HFUN); desde 27/11/2026 (D-590) o Estructo guarda o lance do mesmo jeito, na planta a que ele chega, com a seção
  dela (ou, se o pilar falta nela, a da mais próxima abaixo); posição e ângulo do pilar vêm da seção do primeiro
  lance. Planta repetida: todos os lances que chegam às repetições dela usam a seção dela. Nasce na planta do
  `NAS`; morre na planta do `MOR`.
  O pilar sobre bloco de fundação (`FUNDACAO`) nasce "Vinculado no solo" (D-276) com a HFUN como altura da fundação;
  o bloco vira `BlocoEstacas` da planta (T.1c, D-527): contorno do LDF, altura, DFS e estacas do catálogo.
- Viga: o eixo pelos nós do LDF; seção variável numa viga só, a predominante e as outras por trecho (D-411, T.1b
  D-523); trecho com menos de 1 cm sai do eixo. `AV<n>` (apoia na viga V<n>) vira apoio declarado (`Viga.apoios`).
- Laje: contorno pelos nós (eixos das vigas), espessura, DFS como rebaixo; nervurada como "Nervurada" com a
  espessura total (a fôrma do catálogo entra no K.3d8). Escada (`LANCE`) vira `Escada` pelos DFS dos quatro cantos
  (K.9b2); sem eles, fica fora com aviso. PAX n (n > 0): viga e laje no nível auxiliar n (K.9a3, D-112).
- Cargas: caso 3 do LDF = permanentes, caso 4 = variáveis (como os comentários do próprio LDF); o caso 1 (total) só
  é conferido contra a soma dos casos 2 (cargas explícitas do peso próprio), 3 e 4. Carga linear em laje (`DIP` na laje, parede sobre laje) vira `Laje.cargas_lineares` (K.4d), reta entre os dois nós.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace

from estructo.modelo import Edificio, Pavimento, pes_direitos_de_alturas
from estructo.geometria import poligonos as pg
from estructo.modelo import elementos as el
from estructo.modelo.elementos import Abertura, CargaAplicada, CargaLinearLaje, CargaPontual, LancePilar, Laje, NervuraLaje, Pilar, VazioLaje, Viga
from estructo.modelo.formas_nervura import FormaNervura
from estructo.unidades import KN_POR_TF
from estructo.tqs.ldf import PilarLDF, PlantaLDF

CASO_PERMANENTE, CASO_VARIAVEL, CASO_TOTAL, CASO_PESO_PROPRIO = 3, 4, 1, 2
CM_LDF = 0.01   # m por cm (dados numéricos do LDF)
TOL = 1e-3      # m
TRECHO_MINIMO = 0.01    # m: trecho de eixo menor que isto (dentro do pilar, no fim de viga curva) é descartado


def _pax(extras: str) -> int:
    """PAX n: elemento num nível auxiliar da planta (patamar de escada, D-98); 0 = no nível da planta."""
    m = re.search(r"(?<!\S)PAX\s+(-?\d+)", extras or "")
    return int(m.group(1)) if m else 0


@dataclass
class PlantaTQS:
    nome: str
    tipo: str                # um de TIPOS_PAVIMENTO
    cota: float              # m
    altura: float            # m, até a planta de cima
    planta: PlantaLDF
    repeticoes: int = 1
    # K.9a3 (D-112): desnível (m, positivo para baixo) de cada nível auxiliar (PAX n). O LDF não traz: o TQS o guarda
    # nos dados do edifício. Sem o valor, hipótese: meia altura da planta de baixo (patamar no meio da escada), com aviso
    niveis_auxiliares: dict[int, float] = field(default_factory=dict)
    # PB.6: vigas fictícias (FIC) lidas e não importadas: (nome, pontos do eixo em m, DFS dos nós em m)
    ficticias: list = field(default_factory=list)


def _centro(pts):
    return (sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts))


def _secao(p: PilarLDF, ponto) -> LancePilar:
    """Seção do lance; no poligonal, os vértices relativos ao ponto de inserção do pilar (posição exata)."""
    if p.forma in ("R", "C"):
        return LancePilar("", p.b, p.h)
    xs = [x for x, _ in p.poligono]
    ys = [y for _, y in p.poligono]
    return LancePilar("", max(xs) - min(xs), max(ys) - min(ys),
                      poligono=[(x - ponto[0], y - ponto[1]) for x, y in p.poligono])


def _diferem(a: LancePilar, b: LancePilar) -> bool:
    return abs(a.b - b.b) > TOL or abs(a.h - b.h) > TOL


def _pilares(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    nomes = []
    for pt in plantas:
        for p in pt.planta.pilares:
            if not p.fundacao and p.nome not in nomes:
                nomes.append(p.nome)
    for nome in nomes:
        ocorr = [(i, pt, next(p for p in pt.planta.pilares if p.nome == nome))
                 for i, pt in enumerate(plantas) if any(p.nome == nome for p in pt.planta.pilares)]
        i0, pt0, p0 = ocorr[0]
        iu, ptu, pu = ocorr[-1]
        if [i for i, _, _ in ocorr] != list(range(i0, iu + 1)):
            avisos.append(f"{nome}: falta em planta intermediária; a seção da planta mais próxima abaixo vale nela")
        if p0.situacao != "NAS":
            avisos.append(f"{nome}: na primeira planta ({pt0.nome}) a situação é {p0.situacao}, não NAS")
        if iu == i0:
            avisos.append(f"{nome}: só aparece em {pt0.nome}; não importado")
            continue
        if pu.situacao != "MOR":
            avisos.append(f"{nome}: termina em {ptu.nome} com {pu.situacao}, não MOR")
        por_planta = {i: (pt, p) for i, pt, p in ocorr}

        def fonte(k):
            """Planta que dá a seção do lance que chega à planta k: ela mesma ou, se o pilar falta nela, a mais
            próxima abaixo em que ele aparece."""
            return por_planta[max(j for j in por_planta if j <= k)]

        # posição e ângulo: os da seção do primeiro lance (a da planta acima da que nasce, D-98)
        pt1, p1 = fonte(i0 + 1)
        cx, cy = _centro(pt1.planta.contorno_pilar(p1))
        retangular = p1.forma == "R"
        forma = {"R": "Retangular", "C": "Circular"}.get(p1.forma, "Poligonal")
        pil = Pilar(nome, x=cx, y=cy, angulo=math.radians(p1.angulo) if retangular else 0.0,
                    forma=forma, insercao="Centro",
                    # D-276: o bloco do TQS não vem na importação; o pilar fica "Vinculado no solo" (sem C-05) e a
                    # HFUN fica na altura_fundacao, para quando a fundação for lançada
                    nasce_em=el.APOIOS_PILAR[0],
                    nasce_pavimento_id=_id_do_pavimento(e, pt0),
                    morre_pavimento_id=_id_do_pavimento(e, plantas[iu]),     # D-590: onde o último lance chega
                    altura_fundacao=p0.altura_fundacao)
        # PB.5b (rodada PB.5b, 06/12/2026, EST-PB5-INC): o pilar inclinado do TQS tem «INCLINADO» na linha de
        # dimensões e uma seção por planta no ponto dela (1000 → 1010 cm de Fundação a Cobertura). No Estructo (D-576):
        # x; y = a base, no nível em que nasce, e topo_dx/dy até o da última planta; os lances se derivam
        # (`pilar_inclinado.atualizar`). Só retangular e circular; o poligonal fica no eixo do primeiro lance, com aviso
        inclinado = any("INCLINADO" in p.extras.split() for _, _, p in ocorr)
        if inclinado and p1.forma not in ("R", "C"):
            avisos.append(f"{nome}: pilar inclinado poligonal no TQS; importado no eixo do primeiro lance")
            inclinado = False
        # PB.6 (D-1174): «FICTICIO» depois da situação (EST-ENC-FICTICIA: «P14 7 MOR FICTICIO») é o pilar fictício do
        # TQS (`ColumnDetailing.isFictitious`, ao lado do `isDetailable`): fica em `Pilar.ficticio` para voltar na
        # ida; hipótese: o fictício não se detalha, então vem com «Detalhar» desligado
        if any("FICTICIO" in p.extras.split() for _, _, p in ocorr):
            pil.ficticio, pil.detalhar = True, False
            avisos.append(f"{nome}: pilar fictício do TQS; importado com «Detalhar» desligado (D-1174)")
        if inclinado:
            bx, by = _centro(pt0.planta.contorno_pilar(p0))
            tx, ty = _centro(ptu.planta.contorno_pilar(pu))
            pil.x, pil.y = bx, by
            pil.inclinado, pil.topo_dx, pil.topo_dy = True, tx - bx, ty - by
        if p0.altura_fundacao and (_diferem(_secao(p0, (cx, cy)), _secao(p1, (cx, cy)))
                                   or abs(p0.angulo - p1.angulo) > 1e-6):
            avisos.append(f"{nome}: seção sobre o bloco ({pt0.nome}) diferente da do primeiro lance; o trecho da "
                          "fundação fica com a do primeiro lance")
        # D-590 (como o TQS): o lance da planta i é o que chega a ela, com a seção dela; na planta repetida, os
        # lances entre as repetições também (uma seção por planta)
        for i in range(i0 if plantas[i0].repeticoes > 1 else i0 + 1, iu + 1):   # nasce em repetida: os de dentro
            pt_lance, p_lance = fonte(i)
            if p_lance.forma != p1.forma or (retangular and abs(p_lance.angulo - p1.angulo) > 1e-6):
                avisos.append(f"{nome}: forma ou ângulo em {pt_lance.nome} diferente do primeiro lance; "
                              "o Estructo tem um ângulo por pilar e fica o do primeiro")
            if p1.forma in ("R", "C") and not inclinado:
                c = _centro(pt_lance.planta.contorno_pilar(p_lance))
                if math.dist(c, (cx, cy)) > TOL:
                    avisos.append(f"{nome}: seção em {pt_lance.nome} fora do eixo do primeiro lance "
                                  f"({math.dist(c, (cx, cy)) * 100:.1f} cm); importada no eixo do primeiro")
            lance = _secao(p_lance, (cx, cy))
            lance.pavimento_id = _id_do_pavimento(e, plantas[i])
            pil.lances.append(lance)
        e.pilares.append(pil)
        if inclinado:
            from estructo.modelo import pilar_inclinado
            pilar_inclinado.atualizar(e, pil)
            for i in range(i0 + 1, iu + 1):
                if i not in por_planta:
                    continue
                pt_l, p_l = por_planta[i]
                c = _centro(pt_l.planta.contorno_pilar(p_l))
                lc = next((x for x in pil.lances if x.pavimento_id == _id_do_pavimento(e, plantas[i])), None)
                if lc is not None and math.dist(c, (bx + lc.dx_topo, by + lc.dy_topo)) > 0.01:
                    avisos.append(f"{nome}: inclinado; a seção em {pt_l.nome} sai da reta entre a base e o topo "
                                  f"({math.dist(c, (bx + lc.dx_topo, by + lc.dy_topo)) * 100:.1f} cm); importada "
                                  "na reta")


def _ao_longo(planta: PlantaLDF, nos: list[int], i: int, j: int) -> float:
    """Comprimento (m) do eixo da viga entre as posições i e j da lista de nós."""
    return sum(math.dist(planta.nos[nos[k]], planta.nos[nos[k + 1]]) for k in range(i, j))


def _projetar(eixo: list[tuple[float, float]], ponto) -> tuple[float, float]:
    """(posição ao longo da polilinha, distância até ela) do ponto, em m."""
    melhor, acumulado = (0.0, math.inf), 0.0
    for p, q in zip(eixo, eixo[1:]):
        dx, dy = q[0] - p[0], q[1] - p[1]
        comp = math.hypot(dx, dy)
        u = 0.0 if comp == 0 else max(0.0, min(1.0, ((ponto[0] - p[0]) * dx + (ponto[1] - p[1]) * dy) / comp ** 2))
        d = math.dist(ponto, (p[0] + u * dx, p[1] + u * dy))
        if d < melhor[1] - 1e-9:
            melhor = (acumulado + u * comp, d)
        acumulado += comp
    return melhor


def _pontuais(pav: Pavimento, pt: PlantaTQS, avisos: list[str]) -> None:
    """T.1 (D-521): cargas concentradas do LDF como `CargaPontual` da planta (D-461, quem recebe se acha pela
    posição): `CON` no nó da viga e as do pilar (`P12 0.98`) no centro da seção. FZ para baixo; permanente do caso 3
    e variável do caso 4 na mesma carga por ponto."""
    planta = pt.planta
    pilares = {p.nome: p for p in planta.pilares}
    por_ponto: dict[tuple, CargaPontual] = {}
    for c in planta.cargas:
        if c.tipo not in ("CON", "PIL") or c.caso not in (CASO_PERMANENTE, CASO_VARIAVEL) or c.valor == 0:
            continue
        if c.tipo == "CON":
            ponto = planta.nos[c.nos[0]]
        elif c.elemento in pilares:
            ponto = _centro(planta.contorno_pilar(pilares[c.elemento]))
        else:
            avisos.append(f"{pt.nome} {c.elemento}: carga no pilar sem o pilar na planta; não importada")
            continue
        chave = (c.elemento, round(ponto[0], 6), round(ponto[1], 6))
        carga = por_ponto.get(chave)
        if carga is None:
            carga = CargaPontual(f"{c.elemento}-C{len(por_ponto) + 1}", pontos=[ponto],
                                 descricao=f"LDF {c.tipo} em {c.elemento}", origem={"programa": "TQS (LDF)"})
            por_ponto[chave] = carga
            pav.cargas_pontuais.append(carga)
        parcela = carga.permanente if c.caso == CASO_PERMANENTE else carga.variavel
        parcela[2] += c.valor


def _id_do_pavimento(e: Edificio, pt: PlantaTQS) -> str:
    return next(p.id for p in e.pavimentos if p.nome == pt.nome)


def _cargas(planta: PlantaLDF, elemento: str, caso: int, tipo: str):
    # T.1: parcela nula (ex.: alvenaria da tabela no caso das acidentais) não vira carga
    return [c for c in planta.cargas if c.elemento == elemento and c.caso == caso and c.tipo == tipo and c.valor != 0]


def _vigas(pav: Pavimento, pt: PlantaTQS, avisos: list[str]) -> None:
    planta = pt.planta
    pedacos, faixas = {}, {}
    for v in list(planta.vigas):
        if v.ficticia:
            # PB.6 (D-1174; docs.tqs.com.br id 3800, «Modelo Estrutural - Escadas e Inclinados»): a viga fictícia
            # («FIC») e os pilares fictícios dos nós («PF») são GERADOS pelo TQS quando um lance de escada ou laje
            # inclinada apoia numa viga do pavimento de baixo (V904 do Guilherme-Anna, a 3,40 m abaixo do Térreo). Não
            # são elementos do projeto: a viga não entra; o apoio da escada vai à viga real (`_apoios_das_escadas`)
            pt.ficticias.append((v.nome, [planta.nos[a.no] for a in v.nos],
                                 max((a.dfs or 0.0) for a in v.nos)))
            avisos.append(f"{pt.nome} {v.nome}: viga fictícia (FIC) gerada pelo TQS para o apoio de escada ou "
                          "inclinado no pavimento de baixo; não importada, o apoio vai à viga real (D-1174)")
            continue
        nivel = _pax(v.extras)
        if nivel < 0:
            avisos.append(f"{pt.nome} {v.nome}: viga com PAX {nivel} não importada (sentido desconhecido, D-98)")
            continue
        # T.1b: seção de cada trecho do LDF. O nó repetido (dois apoios no mesmo nó, como em V312 «3RP301 3RV303»)
        # forma um trecho nulo que não tem seção no LDF; o trecho curto (< 1 cm) às vezes tem
        todos_nos = list(v.nos)
        comps = [math.dist(planta.nos[a.no], planta.nos[b.no]) for a, b in zip(todos_nos, todos_nos[1:])]
        uteis = [k for k, c in enumerate(comps) if c >= TRECHO_MINIMO]
        if len(v.secoes) == len(comps):
            indice_do = {k: k for k in range(len(comps))}
        elif len(v.secoes) == len(uteis):
            indice_do = dict(zip(uteis, range(len(uteis))))
        else:
            avisos.append(f"{pt.nome} {v.nome}: {len(v.secoes)} seções para {len(comps)} trechos; "
                          "a última seção vale para o resto")
            indice_do = {k: min(k, len(v.secoes) - 1) for k in range(len(comps))}
        secao_do = {k: v.secoes[i] for k, i in indice_do.items()}
        # trechos com menos de 1 cm saem do eixo (o nó de cada um se funde ao vizinho)
        if comps and len(uteis) < len(comps):
            nulos = len(comps) - len(uteis)
            avisos.append(f"{pt.nome} {v.nome}: {nulos} trecho(s) com menos de 1 cm descartado(s)")
        if not uteis:
            avisos.append(f"{pt.nome} {v.nome}: eixo sem trecho com 1 cm ou mais; não importada")
            continue
        manter = [uteis[0]] + uteis           # índices em v.nos: início do 1º trecho útil e fim de cada um
        nos_v = [todos_nos[uteis[0]]] + [todos_nos[k + 1] for k in uteis]
        secoes = [secao_do.get(k, v.secoes[-1]) for k in uteis]
        # T.1b (D-523): uma viga só, como o «Alterar trecho» do TQS (D-411): a seção predominante (a de maior
        # comprimento somado) é a da viga; as outras ficam em `secoes_trecho`, topo alinhado
        por_secao: dict[tuple[float, float], float] = {}
        for k, sec in zip(uteis, secoes):
            por_secao[sec] = por_secao.get(sec, 0.0) + comps[k]
        b, h = max(por_secao, key=lambda sec: (por_secao[sec], -secoes.index(sec)))
        # T.4a e D-798: «DFS d» por trecho no DIMENSOES (achado na FOR0004.DXF do Guilherme-Anna). Igual em todos os
        # trechos vale para a viga; diferente (V209: DFS 20 só no S1), o do maior comprimento somado (empate: o primeiro)
        # é o da viga e os outros ficam no "dfs" do trecho em `secoes_trecho`, a viga continua uma só, como no TQS
        # (recomendação da D-798). O «DFS» do nó, abaixo, vale sobre o do trecho
        dfs_por_secao = list(getattr(v, "dfs_secoes", []) or [])
        dfs_trechos = [0.0] * len(uteis)
        dfs_viga = 0.0
        if any(d is not None for d in dfs_por_secao):
            dfs_do = {k: (dfs_por_secao[i] if i < len(dfs_por_secao) else None) or 0.0 for k, i in indice_do.items()}
            dfs_trechos = [round(dfs_do.get(k, 0.0), 6) for k in uteis]
            por_dfs: dict[float, float] = {}
            for k, d in zip(uteis, dfs_trechos):
                por_dfs[d] = por_dfs.get(d, 0.0) + comps[k]
            dfs_viga = max(por_dfs, key=lambda d: (round(por_dfs[d], 6), -dfs_trechos.index(d)))
        nova = Viga(v.nome, b=b, h=h, pontos=[planta.nos[a.no] for a in nos_v], nivel_auxiliar=nivel, dfs=dfs_viga)
        # PB.7 (D-1175): «CORTINA» nas dimensões (`V901 S1 19.0/340.0 … COBR 4.00 CORTINA`) é o «Simula cortina» do TQS
        # (`BeamDetailing.simulatesCurtain`)
        nova.simula_cortina = "CORTINA" in (v.extras or "").split()
        if "EMCONTSOL" in (v.extras or "").split():     # «Em contato com o solo» (exposure 1), rodada EST-PB7
            nova.ambiente = "Solo"
        for t, ((sb, sh), d) in enumerate(zip(secoes, dfs_trechos)):
            if (sb, sh) != (b, h) or abs(d - dfs_viga) > TOL:
                nova.secoes_trecho.append({"trecho": t, "b": sb, "h": sh} | ({"dfs": d} if abs(d - dfs_viga) > TOL
                                                                             else {}))
        # T.1b: «DFS x» por nó (viga do patamar, V904): desnível do topo; pontas diferentes viram rampa (dfs_fim)
        dfs_nos = [a.dfs for a in nos_v if a.dfs is not None]
        if dfs_nos:
            if any("dfs" in t for t in nova.secoes_trecho):       # D-798: o desnível do nó vale sobre o do trecho
                avisos.append(f"{pt.nome} {v.nome}: desnível nos nós e por trecho; ficam os dos nós")
                nova.secoes_trecho = [{c: x for c, x in t.items() if c != "dfs"} for t in nova.secoes_trecho
                                      if (t["b"], t["h"]) != (b, h)]
            nova.dfs = nos_v[0].dfs if nos_v[0].dfs is not None else dfs_nos[0]
            fim = nos_v[-1].dfs if nos_v[-1].dfs is not None else dfs_nos[-1]
            if abs(fim - nova.dfs) > TOL:
                nova.dfs_fim = fim
            if any(abs(x - nova.dfs) > TOL and abs(x - fim) > TOL for x in dfs_nos):
                avisos.append(f"{pt.nome} {v.nome}: desnível diferente nos nós do meio; ficam o do início e o do fim")
        if any(a.tipo == "PF" for a in nos_v):
            avisos.append(f"{pt.nome} {v.nome}: apoio em pilar fictício do TQS (PF) nos nós "
                          f"{[a.no for a in nos_v if a.tipo == 'PF']}; o Estructo não tem esse apoio e a viga fica "
                          "sem apoio nesses pontos (D-523)")
        pedacos[v.nome] = [(nova, [a.no for a in nos_v])]
        faixas[v.nome] = [(nova, (manter[0], manter[-1] + 1))]
        pav.vigas.append(nova)
        for caso, natureza in ((CASO_PERMANENTE, "Permanente"), (CASO_VARIAVEL, "Variável")):
            for c in _cargas(planta, v.nome, caso, "DIS"):
                for nova, _ in pedacos[v.nome]:
                    nova.cargas.append(CargaAplicada(natureza, c.valor, f"LDF caso {caso}"))
            for c in _cargas(planta, v.nome, caso, "DIP"):
                todos = [a.no for a in v.nos]
                eixo = [planta.nos[x] for x in todos]
                # T.1 (D-521): os nós da DIP podem ser do eixo ou nós soltos sobre a viga; vale a projeção no eixo
                projecoes = [_projetar(eixo, planta.nos[x]) for x in c.nos]
                if any(d > max(b for b, _h in v.secoes) / 2 + 0.05 for _s, d in projecoes):
                    avisos.append(f"{pt.nome} {v.nome}: carga DIP {c.nos} fora do eixo; não importada")
                    continue
                s_i, s_j = sorted(s for s, _d in projecoes)
                for nova, (a, b) in faixas[v.nome]:
                    s_a, s_b = _ao_longo(planta, todos, 0, a), _ao_longo(planta, todos, 0, b)
                    ini, fim = max(s_i, s_a), min(s_j, s_b)
                    if fim - ini <= TOL:
                        continue                  # só encosta na ponta do pedaço
                    if ini - s_a <= TOL and s_b - fim <= TOL:
                        nova.cargas.append(CargaAplicada(natureza, c.valor, f"LDF caso {caso}, nós {c.nos}"))
                    else:
                        # parte da viga: carga com trecho (D-467), medido no eixo do pedaço a partir do 1º ponto
                        comp = sum(math.dist(p, q) for p, q in zip(nova.pontos, nova.pontos[1:]))
                        trecho = (max(0.0, round(ini - s_a, 6)), min(comp, round(fim - s_a, 6)))
                        if trecho[1] - trecho[0] > TOL:
                            nova.cargas.append(CargaAplicada(natureza, c.valor, f"LDF caso {caso}, nós {c.nos}",
                                                             trecho=trecho))
    for v in planta.vigas:
        if v.nome not in pedacos:
            continue                 # AV<n>: o pedaço que contém o nó apoia na viga V<n>
        for a in v.nos:
            if a.tipo == "AV" and a.ref not in pedacos:
                avisos.append(f"{pt.nome} {v.nome}: apoio na {a.ref}, que não foi importada; fica pela geometria")
            elif a.tipo == "AV" and _pax(v.extras) != _pax(next(x for x in planta.vigas if x.nome == a.ref).extras):
                avisos.append(f"{pt.nome} {v.nome}: apoio na {a.ref}, que está em outro nível (PAX); fica pela "
                              "geometria")
            elif a.tipo == "AV":
                for nova, nos in pedacos[v.nome]:
                    if a.no in nos:
                        alvo = next((o for o, nos_o in pedacos[a.ref] if a.no in nos_o), pedacos[a.ref][0][0])
                        if alvo.id not in nova.apoios:
                            nova.apoios.append(alvo.id)


def _escada(laje, planta: PlantaLDF):
    """K.9b2 (D-115): o lance pelo contorno de quatro vértices com DFS (desnível de cada canto, cm no LDF): o pé é o lado
    dos dois cantos mais baixos (maior DFS) e o topo o dos dois mais altos; a linha de subida vai do meio de um ao meio
    do outro, a largura é o lado do pé. Espelho e piso pelos números do `LANCE` (`LajeLDF.degraus`); espessura da laje.
    O `INC` não é lido. Devolve a `Escada` ou o motivo de não importar."""
    from estructo.modelo.elementos import Escada
    vs = laje.vertices
    if laje.degraus is None:
        return "sem espelho e piso no LANCE"
    if len(vs) != 4 or any(v.dfs is None or v.no not in planta.nos for v in vs):
        return "contorno sem quatro vértices com DFS"
    dfs = sorted({round(v.dfs, 6) for v in vs})
    if len(dfs) != 2:
        return "os cantos não estão em dois níveis"
    baixo = [k for k, v in enumerate(vs) if round(v.dfs, 6) == dfs[1]]
    if len(baixo) != 2 or (baixo[1] - baixo[0]) % 4 not in (1, 3):
        return "o pé não é um lado do contorno"
    pe = [planta.nos[vs[k].no] for k in baixo]
    topo = [planta.nos[v.no] for k, v in enumerate(vs) if k not in baixo]
    meio = (lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
    piso, espelho, n = laje.degraus
    desnivel = abs(dfs[1] - dfs[0])
    if n and desnivel > 0:
        # T.1b (D-523): o espelho do LANCE é o nominal; o TQS recalcula o real pelo desnível entre o pé e o topo
        # (docs.tqs.com.br id 3801: a calculadora deduz o outro valor a partir do fixo); 19 espelhos em 3,40 m = 17,9 cm
        espelho = desnivel / n
    # T.1: o nome da escada na fôrma do TQS é o título da laje do lance (`L8001 'E1' GRE LANCE ...`)
    return Escada(laje.titulo or laje.nome, pontos=[meio(*pe), meio(*topo)], largura=math.dist(*pe), espessura=laje.espessura,
                  espelho=espelho, piso=piso, desnivel_inicio=dfs[1], desnivel_fim=dfs[0])


TOL_APOIO_ESCADA_Z = 0.05      # m: o topo da viga de apoio a até 5 cm do nível da ponta do lance
FOLGA_APOIO_ESCADA = 0.10      # m: além da meia largura da viga, entre o meio da ponta do lance e o eixo dela


def _dist_ponto_eixo(p, pontos) -> float:
    melhor = math.inf
    for a, b in zip(pontos, pontos[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
        melhor = min(melhor, math.dist(p, (a[0] + t * dx, a[1] + t * dy)))
    return melhor


def _apoios_das_escadas(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    """PB.6 (D-1174): apoios de cada escada importada pela geometria. A ponta do lance (o pé, no `desnivel_inicio`, e o
    topo, no `desnivel_fim`) apoia na viga cujo eixo passa a até meia largura + 10 cm do meio da ponta e cujo topo está
    a até 5 cm do nível dela, em qualquer planta (o pé da escada do Térreo pode cair na viga da planta de baixo, que o
    TQS representa no Térreo com a viga fictícia FIC). Ligação articulada (o padrão do `ApoioEscada`). Ponta sem viga:
    a escada fica sem apoio nela, com aviso (como antes da PB.6)."""
    from estructo.modelo.elementos import ApoioEscada
    vigas = []                       # (viga, cota do topo, planta)
    for pav in e.pavimentos:
        desnivel = {n.numero: n.desnivel for n in getattr(pav, "niveis_auxiliares", ())}
        for v in pav.vigas:
            vigas.append((v, pav.cota - desnivel.get(v.nivel_auxiliar, 0.0) - v.dfs, pav))
    fic = {pt.nome: pt.ficticias for pt in plantas}
    for pav in e.pavimentos:
        for esc in pav.escadas:
            if len(esc.pontos) < 2:
                continue
            for extremo, ponto, desnivel in (("Início", esc.pontos[0], esc.desnivel_inicio),
                                             ("Fim", esc.pontos[-1], esc.desnivel_fim)):
                z = pav.cota - desnivel
                achadas = [(v, p) for v, zt, p in vigas if v.dfs_fim is None and abs(zt - z) <= TOL_APOIO_ESCADA_Z
                           and _dist_ponto_eixo(ponto, v.pontos) <= v.b / 2 + FOLGA_APOIO_ESCADA]
                if achadas:
                    v, p = min(achadas, key=lambda vp: _dist_ponto_eixo(ponto, vp[0].pontos))
                    esc.apoios.append(ApoioEscada(v.id, "Viga", extremo))
                    if p is not pav:
                        avisos.append(f"{pav.nome} {esc.nome}: {'pé' if extremo == 'Início' else 'topo'} apoiado na "
                                      f"{v.nome} de {p.nome} (D-1174)")
                    continue
                f = next((nome for nome, pts, _d in fic.get(pav.nome, ())
                          if _dist_ponto_eixo(ponto, pts) <= FOLGA_APOIO_ESCADA), None)
                avisos.append(f"{pav.nome} {esc.nome}: {'pé' if extremo == 'Início' else 'topo'} sem viga de apoio no "
                              f"nível dele" + (f" (o TQS o apoia na viga fictícia {f})" if f else "")
                              + "; escolha o apoio na escada (D-1174)")


def _lajes(pav: Pavimento, pt: PlantaTQS, avisos: list[str]) -> None:
    planta = pt.planta
    usados: set[int] = set()
    for laje in planta.lajes:
        if laje.escada:
            escada = _escada(laje, planta)
            if isinstance(escada, str):
                avisos.append(f"{pt.nome} {laje.nome}: escada (LANCE/INC) não importada: {escada}")
                continue
            if abs(escada.espelho - laje.degraus[1]) > 5e-4:
                avisos.append(f"{pt.nome} {escada.nome}: espelho {escada.espelho * 100:.2f} cm pelo desnível "
                              f"(nominal do lance {laje.degraus[1] * 100:.2f} cm), como o TQS")
            for caso, natureza in ((CASO_PERMANENTE, "Permanente"), (CASO_VARIAVEL, "Variável")):
                for c in _cargas(planta, laje.nome, caso, "ADI"):
                    escada.cargas.append(CargaAplicada(natureza, c.valor, f"LDF caso {caso}"))
            pav.escadas.append(escada)
            continue
        nivel = _pax(laje.extras)
        if nivel < 0:
            avisos.append(f"{pt.nome} {laje.nome}: laje com PAX {nivel} não importada (sentido desconhecido, D-98)")
            continue
        trelicada = laje.nervura is not None and laje.nervura.trelicada is not None
        nova = Laje(laje.nome, tipo="Treliçada" if trelicada else ("Nervurada" if laje.nervura else "Maciça"),
                    contorno=planta.contorno_laje(laje), espessura=laje.espessura, rebaixo=laje.dfs,
                    nivel_auxiliar=nivel)
        if laje.nervura:
            nova.nervura = _nervura(laje, nova.contorno, planta, usados)
        for caso, natureza in ((CASO_PERMANENTE, "Permanente"), (CASO_VARIAVEL, "Variável")):
            for c in _cargas(planta, laje.nome, caso, "ADI"):
                nova.cargas.append(CargaAplicada(natureza, c.valor, f"LDF caso {caso}"))
            for c in _cargas(planta, laje.nome, caso, "ARE"):      # T.1: carga numa região da laje (D-468)
                nova.cargas.append(CargaAplicada(natureza, c.valor, f"LDF caso {caso}, região",
                                                 regiao=[tuple(x) for x in c.regiao]))
            for c in _cargas(planta, laje.nome, caso, "DIP"):      # parede sobre a laje (K.4d): reta entre os dois nós
                if any(n not in planta.nos for n in c.nos):
                    avisos.append(f"{pt.nome} {laje.nome}: carga linear na laje (DIP {c.nos}, caso {caso}) com nó "
                                  "não definido; não importada")
                    continue
                nova.cargas_lineares.append(CargaLinearLaje([planta.nos[n] for n in c.nos], natureza, c.valor,
                                                            f"LDF caso {caso}, nós {c.nos}"))
        pav.lajes.append(nova)
    # PB.5: furo de laje do TQS (BURACO) vira abertura do Estructo hospedada na laje que contém o centro dele
    for pts in planta.buracos:
        c = pg.centroide(pts)
        laje = next((lj for lj in pav.lajes if pg.ponto_no_poligono(c, lj.contorno) != pg.FORA), None)
        if laje is None:
            avisos.append(f"{pt.nome}: furo de laje em ({c[0]:g}, {c[1]:g}) fora de laje; não importado")
            continue
        pav.aberturas.append(Abertura(f"A{len(pav.aberturas) + 1}", laje_id=laje.id, contorno=[tuple(q) for q in pts]))
    for k, v in enumerate(planta.vazios_nervura):
        if k not in usados:
            avisos.append(f"{pt.nome}: vazio de nervura em ({v.centro[0]:g}, {v.centro[1]:g}) fora de laje nervurada; "
                          "não importado")


def _nervura(laje, contorno, planta: PlantaLDF, usados: set[int]) -> NervuraLaje:
    """K.3d8a (D-99): fôrma pelas medidas do NERV (nervura embaixo LN, vazio médio DN, nervura em cima LS por direção;
    intereixo = DN + (LN + LS)/2, vazio embaixo = intereixo − LN, em cima = intereixo − LS), capa, ângulo da laje,
    enchimento (ENCH lido como tf/m³, hipótese da D-99) e os vazios (VNERV) com o centro dentro do contorno.
    As medidas X do NERV (DNX = ESX do VNERV) são ao longo de x: nervuras que correm em y, os campos `_y` da fôrma
    (convenção de `formas_nervura.extensoes_do_vazio`, D-99). Eixos da fôrma: os da laje (ANG); o VNERV girado de 90°
    em relação a ela troca ESX e ESY."""
    n = laje.nervura
    medidas = {}
    for d in ("x", "y"):
        inf, vazio, sup = getattr(n, d)
        if inf > 0 and sup <= 0 < vazio:
            sup = inf          # T.1 (D-521, hipótese): LS = 0 com LN > 0 = nervura de faces verticais
        e = vazio + (inf + sup) / 2 if vazio > 0 else n.intereixo(d)
        medidas[d] = (e, e - inf, e - sup)
    angulo = laje.angulo
    if medidas["y"][0] <= 0 < medidas["x"][0] or medidas["x"][0] <= 0 < medidas["y"][0]:
        # T.1 (D-521): nervura numa direção só (o NERV com as medidas da outra zeradas) = fôrma unidirecional, que no
        # Estructo tem as nervuras correndo em x da fôrma: medidas X do NERV (nervuras correndo em y) giram a fôrma 90°
        if medidas["x"][0] > 0:
            if n.trelicada is None:
                angulo += 90.0
            medidas["y"] = medidas["x"]
        elif n.trelicada is not None:
            angulo += 90.0
        # T.1b (D-792): na treliçada do TQS o contrário: as medidas X do NERV são o vão entre vigotas que correm em x
        # da laje (Guilherme-Anna: o VNERV com ESY = DNX = 40 empilhado a cada 49 cm na direção y da laje; as contagens
        # de vigotas da TREFER.LST conferem)
        forma = FormaNervura(f"LDF {laje.nome}", "TQS (LDF)", "unidirecional", n.altura, *medidas["y"], 0.0, 0.0, 0.0)
        if n.trelicada is not None:
            # T.1b (D-792, hipótese): treliçada do TQS; o bloco «H<altura>/<largura>/<comprimento>» (cm) dá o comprimento
            # da peça de enchimento ao longo da vigota; o catálogo e o bloco ficam no nome da fôrma
            m = re.fullmatch(r"\s*H?\s*[\d.]+\s*/\s*[\d.]+\s*/\s*([\d.]+)\s*", n.trelicada[1])
            forma = replace(forma, nome=f"LDF {laje.nome} {n.trelicada[1]}", fabricante=n.trelicada[0],
                            comprimento=float(m.group(1)) / 100.0 if m else 0.0)
    else:
        forma = FormaNervura(f"LDF {laje.nome}", "TQS (LDF)", "bidirecional", n.altura, *medidas["y"], *medidas["x"])
    proprios = [(k, v) for k, v in enumerate(planta.vazios_nervura)
                if k not in usados and pg.ponto_no_poligono(tuple(v.centro), contorno) == pg.DENTRO]
    medias = ((forma.vazio_inferior_y + forma.vazio_superior_y) / 2, (forma.vazio_inferior_x + forma.vazio_superior_x) / 2)
    vazios = []
    for k, v in proprios:
        usados.add(k)
        dx, dy = v.dx, v.dy
        if n.trelicada is None and round((v.angulo - angulo) / 90.0) % 2:     # vazio girado de 90° em relação à fôrma
            dx, dy = dy, dx                     # (treliçada, D-792: ESX é sempre o comprimento do bloco, ESY a largura)
        mx, my = (0.0 if abs(d - m) <= 1e-3 else d for d, m in zip((dx, dy), medias))   # inteiro: 0
        if forma.tipo == "unidirecional" and forma.comprimento > 0:
            # T.1b (D-792): treliçada: o bloco inteiro (ESX = comprimento, ESY = vão entre vigotas) ou cortado em
            # qualquer das duas medidas (Guilherme-Anna: 56 × 40, 100 × 12,9 junto da borda)
            mx = 0.0 if abs(dx - forma.comprimento) <= 1e-3 else dx
            my = 0.0 if abs(dy - forma.vazio_inferior_x) <= 1e-3 else dy
        elif forma.tipo == "unidirecional":
            mx = my = 0.0      # T.1 (D-521): faixa contínua entre nervuras, vazio inteiro (sem bloco recortado)
        vazios.append(VazioLaje(tuple(v.centro), mx, my))
    capiteis = []
    for poli in planta.capiteis:
        pts = [tuple(q) for q in poli]
        if len(pts) > 3 and math.dist(pts[0], pts[-1]) < 1e-6:
            pts = pts[:-1]                               # o LDF fecha o polígono repetindo o primeiro ponto
        if len(pts) >= 3 and pg.ponto_no_poligono(pg.centroide(pts), contorno) != pg.FORA:
            capiteis.append(pts)
    return NervuraLaje(forma, n.capa, angulo, n.enchimento * KN_POR_TF, vazios, capiteis)


def _conferir_total(pt: PlantaTQS, avisos: list[str]) -> None:
    soma = {}
    for c in pt.planta.cargas:
        if c.caso in (CASO_PESO_PROPRIO, CASO_PERMANENTE, CASO_VARIAVEL, CASO_TOTAL):
            chave = (c.elemento, c.tipo, c.nos)
            soma.setdefault(chave + (c.regiao,), [0.0, 0.0])[c.caso == CASO_TOTAL] += c.valor
    for (elemento, tipo, nos, _regiao), (parcelas, total) in soma.items():
        if abs(parcelas - total) > 1e-6:
            unidade = {"ADI": "kN/m²", "ARE": "kN/m²", "CON": "kN", "PIL": "kN"}.get(tipo, "kN/m")
            avisos.append(f"{pt.nome} {elemento}: caso 1 ({tipo}) ≠ casos 2 + 3 + 4 "
                          f"({total:.3f} ≠ {parcelas:.3f} {unidade})")


def _niveis_auxiliares(pav: Pavimento, pt: PlantaTQS, baixo: PlantaTQS | None, avisos: list[str]) -> None:
    """K.9a3 (D-112): um `NivelAuxiliar` por PAX usado nas vigas e lajes importadas da planta, com o desnível dado;
    sem ele, a altura dos lances de escada da planta (um só nível e lances iguais) ou a meia altura da planta de baixo
    (hipóteses, com aviso)."""
    from estructo.modelo import NivelAuxiliar
    usados = sorted({x.nivel_auxiliar for x in (*pav.vigas, *pav.lajes) if x.nivel_auxiliar > 0})
    lances = [lj for lj in pt.planta.lajes if lj.degraus]
    alturas = {round(lj.degraus[1] * lj.degraus[2], 4) for lj in lances}
    for n in usados:
        desnivel = pt.niveis_auxiliares.get(n)
        if desnivel is None and len(usados) == 1 and len(alturas) == 1:
            # hipótese (D-112): o patamar fica a um lance de escada abaixo da planta (lances iguais na planta)
            desnivel = alturas.pop()
            _piso, espelho, k = lances[0].degraus
            nomes = ", ".join(lj.nome for lj in lances)
            avisos.append(f"{pt.nome}: desnível do nível auxiliar {n} (PAX {n}) pelos degraus dos lances {nomes}: "
                          f"{k} × {round(espelho * 100, 2):g} cm = {desnivel:.3f} m (hipótese, confira nos dados do edifício "
                          "do TQS)")
        if desnivel is None and baixo is not None:
            desnivel = baixo.altura / 2
            avisos.append(f"{pt.nome}: desnível do nível auxiliar {n} (PAX {n}) não informado; adotada a meia altura "
                          f"da planta de baixo, {desnivel:.3f} m (hipótese, confira nos dados do edifício do TQS)")
        if desnivel is None:
            avisos.append(f"{pt.nome}: PAX {n} sem desnível e sem planta abaixo; elementos voltam ao nível da planta")
            for x in (*pav.vigas, *pav.lajes):
                if x.nivel_auxiliar == n:
                    x.nivel_auxiliar = 0
            continue
        pav.niveis_auxiliares.append(NivelAuxiliar(n, float(desnivel), f"PAX {n}"))


def edificio_de_ldf(nome: str, plantas: list[PlantaTQS], fck: float) -> tuple[Edificio, list[str]]:
    """Edifício com as plantas dadas (de baixo para cima) e os avisos da importação."""
    plantas = sorted(plantas, key=lambda p: p.cota)
    # a altura da planta (até a de cima) vira o pé-direito do Estructo, até a de baixo, como no TQS (26/11/2026)
    pes = pes_direitos_de_alturas([p.cota for p in plantas], [p.altura for p in plantas],
                                  [p.repeticoes for p in plantas])
    e = Edificio(nome, pavimentos=[Pavimento(p.nome, p.cota, pd, p.tipo, repeticoes=p.repeticoes)
                                   for p, pd in zip(plantas, pes)], fck=fck, fck_pilares=fck, fck_fundacoes=fck)
    avisos: list[str] = []
    for baixo, cima in zip(plantas, plantas[1:]):
        if abs(baixo.cota + baixo.altura * max(baixo.repeticoes, 1) - cima.cota) > TOL:
            avisos.append(f"{baixo.nome}: cota + altura × repetições não chega à cota de {cima.nome}")
    for k, pt in enumerate(plantas):
        avisos += [f"{pt.nome}: {a}" for a in pt.planta.avisos]
        pav = next(p for p in e.pavimentos if p.nome == pt.nome)
        _vigas(pav, pt, avisos)
        _lajes(pav, pt, avisos)
        _pontuais(pav, pt, avisos)
        _niveis_auxiliares(pav, pt, plantas[k - 1] if k > 0 else None, avisos)
        _conferir_total(pt, avisos)
    _pilares(e, plantas, avisos)
    _apoios_das_escadas(e, plantas, avisos)
    _apoio_de_nascimento(e, plantas, avisos)
    _blocos(e, plantas, avisos)
    _sapatas(e, plantas, avisos)
    _empuxos(e, plantas, avisos)
    return e, avisos


def _empuxos(e, plantas, avisos: list[str]) -> None:
    """PB.7 (D-1175): as cargas de empuxo do LDF (a API do TQS não as devolve) conferidas com as vigas-cortina: o
    Estructo calcula o empuxo pelo muro, então a que não está sobre uma viga-cortina vira aviso com os valores."""
    from estructo.tqs import volta
    lista = [{"planta": pt.nome, "inicio": [x * 100.0 for x in em.pontos[0]], "fim": [x * 100.0 for x in em.pontos[1]],
              "topo": em.topo, "base": em.base, "valores": [em.valor_base, em.valor_topo]}
             for pt in plantas for em in pt.planta.empuxos]
    volta._empuxos(e, lista, avisos)


# T.1c: dados do bloco do TQS depois da palavra FUNDACAO no LDF (Mod-Padrão, conferidos nos 12 blocos com a listagem
# BLOCO.LST e o desenho FUNDAC\0001B0NN.DWG): 5 números de controle, dimensões L e B do retângulo envolvente (cm),
# altura H, número de estacas, forma (0 retangular, 1 triangular/poligonal), 2 números não usados, espaçamento entre
# eixos em x e em y (cm), diâmetro da estaca (cm), comprimento da estaca (cm) e ângulo do arranjo (graus).
# Rodada PB.4b (06/12/2026, EST-PB4B, D-1171): o 12º número (índice 11) é o embutimento da estaca no bloco (cm; 8 com
# 8 cm enviados, 5 com 5) e o 16º (índice 15) é o COMPRIMENTO da estaca em cm (1200 com 12 m enviados, 1000 com 10 m),
# não a carga; no formato 1 (triangular) o TQS refaz o SX (80,72 com 90 enviados) e guarda o espaçamento enviado no SY
# (no Mod-Padrão, B4 de formato 1 com SY 0, o espaçamento está no SX). O 11º (índice 10) ainda não é identificado.
_F_ALTURA, _F_N, _F_FORMA, _F_EMB, _F_SX, _F_SY, _F_D, _F_COMP = 7, 8, 9, 11, 12, 13, 14, 15
# T.1d: sapata do TQS (1º número 0; o bloco é 1), conferida com a DIMSAP.LST do edifício Guilherme-Anna: tipo, ?, Xpil,
# Ypil, em contato com o solo, Xsap, Ysap, colar em x e em y (pilar + 2·colar), ExcX, ExcY, altura, H0x, H0y, ângulo,
# área de fôrmas, volume
_F_TIPO_SAPATA = 0
_S_PX, _S_PY, _S_B, _S_L, _S_CX, _S_CY, _S_EX, _S_EY, _S_H, _S_H0X, _S_H0Y = 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13


def _numeros_fundacao(extras: str) -> list[float] | None:
    m = re.search(r"(?<!\S)FUNDACAO\s+(.*)$", extras)
    if not m:
        return None
    nums = []
    for t in m.group(1).split():
        try:
            nums.append(float(t))
        except ValueError:
            break
    return nums


def _area_centroide(poli):
    return pg.centroide(poli) if abs(pg.area_assinada(poli)) > 1e-12 else _centro(poli)


def _dentro(poli, x, y) -> float:
    """Distância com sinal de (x, y) ao contorno (positiva dentro)."""
    menor = math.inf
    for (x0, y0), (x1, y1) in zip(poli, poli[1:] + poli[:1]):
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy or 1.0)))
        menor = min(menor, math.hypot(x - x0 - t * dx, y - y0 - t * dy))
    return menor if pg.ponto_no_poligono((x, y), poli) != pg.FORA else -menor


def _blocos(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    """T.1c: os blocos de fundação do TQS (elementos `FUNDACAO` do LDF) viram `BlocoEstacas` da planta, com o contorno
    do LDF, a altura, o desnível do topo (DFS) e as estacas do arranjo do catálogo com o número, o diâmetro e o
    espaçamento do TQS, giradas para ficarem dentro do contorno (o arranjo e o giro de maior folga até a borda)."""
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.fundacoes.blocos.contrato import Estaca
    por_nome = {p.nome: p for p in e.pilares}
    for pt in plantas:
        pav = next(p for p in e.pavimentos if p.nome == pt.nome)
        for p in pt.planta.pilares:
            if not p.fundacao:
                continue
            nome = p.titulo or p.nome
            nums = _numeros_fundacao(p.extras)
            if nums and nums[0] == _F_TIPO_SAPATA:
                continue                                 # sapata do TQS (`_sapatas`)
            if not nums or len(nums) <= _F_D:
                avisos.append(f"{pt.nome}: fundação {nome} sem os dados do bloco no LDF; não importada")
                continue
            n, d = int(nums[_F_N]), nums[_F_D] * CM_LDF
            sx = nums[_F_SX] * CM_LDF or 3.0 * d
            if int(nums[_F_FORMA]) == 1 and len(nums) > _F_SY and nums[_F_SY] > 0:
                sx = nums[_F_SY] * CM_LDF          # D-1171: triangular, o enviado fica no SY
            emb = nums[_F_EMB] * CM_LDF if len(nums) > _F_EMB else 0.05
            comp = nums[_F_COMP] * CM_LDF if len(nums) > _F_COMP and nums[_F_COMP] > 0 else None
            if n < 1 or d <= 0 or n not in ar.CATALOGO:
                avisos.append(f"{pt.nome}: bloco {nome} com {n} estacas de ø{d * 100:g} fora do catálogo; não importado")
                continue
            cont = pt.planta.contorno_pilar(p)
            ox, oy = _area_centroide(cont)
            local = [(x - ox, y - oy) for x, y in cont]
            melhor = None
            for arr in ar.CATALOGO[n]:
                pts = arr.coordenadas(d, sx / d)
                for k in range(24):
                    a = math.radians(15.0 * k)
                    c, s = math.cos(a), math.sin(a)
                    rod = [(c * x - s * y, s * x + c * y) for x, y in pts]
                    folga = min(_dentro(local, x, y) for x, y in rod)
                    if melhor is None or folga > melhor[0] + 1e-6:
                        melhor = (folga, arr, pts, a)
            folga, arr, pts, a = melhor
            # sistema local do bloco no do arranjo (as 2 estacas ao longo do x local, como o lançamento do Estructo):
            # o contorno do TQS girado de −a; as estacas nas coordenadas do catálogo
            c, s = math.cos(a), math.sin(a)
            local = [(round(c * x + s * y, 9) + 0.0, round(-s * x + c * y, 9) + 0.0) for x, y in local]
            if folga < d / 2 - 1e-3:
                avisos.append(f"{pt.nome}: bloco {nome}: as estacas do arranjo não cabem no contorno do TQS; confira")
            pilares = [por_nome[q.nome].id for q in pt.planta.pilares
                       if q.apoio == p.nome and q.nome in por_nome]
            pav.blocos.append(el.BlocoEstacas(
                nome=nome, origem=(ox, oy), angulo=a, contorno=local, altura=nums[_F_ALTURA] * CM_LDF,
                desnivel_topo=p.dfs or 0.0, embutimento=round(emb, 4),
                estacas=[Estaca(f"E{i}", x, y, d, comprimento=comp) for i, (x, y) in enumerate(pts, 1)],
                pilares=pilares,
                arranjo=arr.nome, espacamento_d=round(sx / d, 4), folga_borda=round(folga - d / 2, 4)))


def _sapatas(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    """T.1d: as sapatas do TQS (elementos `FUNDACAO` do LDF com o 1º número 0) viram `Sapata` da planta. Sistema local
    da sapata = o do colar no LDF (o ângulo do elemento; Xsap ao longo do x local, conferido na FOR0002.DXF do
    Guilherme-Anna: S12, 120 × 170 a 270°, desenhada com 170 em x e 120 em y na planta); origem no centro do colar
    mais a excentricidade (ExcX, ExcY) no sistema local (hipótese D-790). Altura = a do TQS; altura na borda = a menor
    de H0x e H0y (D-790); folga da plataforma = a largura do colar; DFS = desnível do topo. Isolada com um pilar,
    associada com mais."""
    por_nome = {p.nome: p for p in e.pilares}
    for pt in plantas:
        pav = next(p for p in e.pavimentos if p.nome == pt.nome)
        for p in pt.planta.pilares:
            nums = _numeros_fundacao(p.extras) if p.fundacao else None
            if not nums or nums[0] != _F_TIPO_SAPATA:
                continue
            nome = p.titulo or p.nome
            if len(nums) <= _S_H0Y or min(nums[_S_B], nums[_S_L], nums[_S_H]) <= 0:
                avisos.append(f"{pt.nome}: sapata {nome} sem as dimensões no LDF; não importada")
                continue
            B, L, h = (nums[k] * CM_LDF for k in (_S_B, _S_L, _S_H))
            h0x, h0y = nums[_S_H0X] * CM_LDF, nums[_S_H0Y] * CM_LDF
            h0 = min(h0x, h0y) if min(h0x, h0y) > 0 else h
            if abs(h0x - h0y) > 1e-6:
                avisos.append(f"{pt.nome}: sapata {nome} com H0x {h0x * 100:g} e H0y {h0y * 100:g} cm no TQS; "
                              f"importada com h0 = {h0 * 100:g} (D-790)")
            h0 = min(h0, h)
            cont = pt.planta.contorno_pilar(p)
            cx, cy = _area_centroide(cont)
            a = math.radians(p.angulo)
            c, s = math.cos(a), math.sin(a)
            ex, ey = nums[_S_EX] * CM_LDF, nums[_S_EY] * CM_LDF
            if ex or ey:
                avisos.append(f"{pt.nome}: sapata {nome} com excentricidade ({ex * 100:g}; {ey * 100:g}) cm do TQS, "
                              "aplicada no sistema local; confira (D-790)")
            folga = max(0.0, (nums[_S_CX] - nums[_S_PX]) / 2 * CM_LDF) if nums[_S_PX] > 0 else 0.05
            # T.4b (29/11/2026): a fôrma do TQS desenha o colar (o contorno do elemento FUNDACAO) como topo da sapata;
            # o «PX» do LDF pode ser de uma seção antiga do pilar (S7 do Guilherme-Anna: PX 12, pilar 19/30, colar
            # 29/40 → topo 36/47 no Estructo). A folga sai então da seção real dos pilares dentro do colar
            nascem = [q for q in pt.planta.pilares if q.apoio == p.nome]
            folga_real = _folga_do_colar(cont, [pt.planta.contorno_pilar(q) for q in nascem], a)
            if folga_real is not None:
                g, uniforme = folga_real
                if not uniforme:
                    avisos.append(f"{pt.nome}: sapata {nome} com o colar do TQS a distâncias diferentes das faces do "
                                  f"pilar; importada com a menor, {g * 100:.1f} cm (D-799)")
                folga = g
            pilares = [por_nome[q.nome].id for q in nascem if q.nome in por_nome]
            pav.sapatas.append(el.Sapata(
                nome=nome, tipo=el.TIPOS_SAPATA[0] if len(pilares) <= 1 else el.TIPOS_SAPATA[1],
                origem=(cx + c * ex - s * ey, cy + s * ex + c * ey), angulo=a,
                contorno=[(-B / 2, -L / 2), (B / 2, -L / 2), (B / 2, L / 2), (-B / 2, L / 2)],
                altura=h, altura_borda=h0, desnivel_topo=p.dfs or 0.0, folga=round(folga, 4), pilares=pilares))


def _folga_do_colar(colar, pilares, angulo: float) -> tuple[float, bool] | None:
    """T.4b: a distância do colar do TQS às faces dos pilares que nascem nele, no sistema local da sapata: (a menor das
    quatro, se as quatro são iguais até 1 mm). None sem pilar ou com pilar fora do colar."""
    pts = [q for c in pilares for q in c]
    if not pts or not colar:
        return None
    c, s = math.cos(angulo), math.sin(angulo)

    def local(q):
        return (c * q[0] + s * q[1], -s * q[0] + c * q[1])

    def caixa(qs):
        xs, ys = zip(*(local(q) for q in qs))
        return min(xs), max(xs), min(ys), max(ys)
    a0, a1, b0, b1 = caixa(colar)
    p0, p1, q0, q1 = caixa(pts)
    folgas = (p0 - a0, a1 - p1, q0 - b0, b1 - q1)
    if min(folgas) < -1e-6:
        return None
    return round(max(0.0, min(folgas)), 4), max(folgas) - min(folgas) <= 1e-3


def _apoio_de_nascimento(e: Edificio, plantas: list[PlantaTQS], avisos: list[str]) -> None:
    """T.1b (D-523): o pilar que nasce acima da planta mais baixa se apoia no que estiver embaixo dele, como o TQS acha
    sozinho: outro pilar (`AP<pilar>` ou seção da planta de baixo), uma viga (de transição) ou uma laje da planta em que
    nasce, nessa ordem, pela consistência C-05 (`apoio_do_pilar`). Nasce em fundação do TQS (`AP` num elemento
    `FUNDACAO`): «Vinculado no solo» (D-276). Sem nada embaixo: «Vinculado no solo», com aviso."""
    from estructo.modelo.consistencia_planta import apoio_do_pilar
    solo, viga, laje, abaixo = el.APOIOS_PILAR
    for pil in e.pilares:
        i0, pt0, p0 = next((i, pt, p) for i, pt in enumerate(plantas) for p in pt.planta.pilares if p.nome == pil.nome)
        if i0 == 0:
            continue
        ref = next((p for p in pt0.planta.pilares if p.nome == p0.apoio), None) if p0.apoio else None
        if ref is not None and ref.fundacao:
            # nasce no bloco ou sapata do TQS: «Vinculado no solo» (D-276); numa planta intermediária vale pela altura
            # da fundação (HFUN), decisão do Eng. Rodrigo de 23/11/2026 (D-523)
            if pil.altura_fundacao is None:
                avisos.append(f"{pil.nome}: nasce na fundação {ref.titulo or ref.nome} do TQS em {pt0.nome} sem HFUN; "
                              "preencha a altura da fundação")
            continue
        for candidato in (abaixo, viga, laje):
            pil.nasce_em = candidato
            if apoio_do_pilar(e, pil):
                break
        else:
            pil.nasce_em = solo
            avisos.append(f"{pil.nome}: nasce em {pt0.nome} sem apoio embaixo (pilar, viga ou laje); importado como "
                          "vinculado no solo")
