"""Consistência geométrica da planta (pedidos do Eng. Rodrigo de 10/11/2026 00h05 e 00h07). Sem Qt.

Regras (erros: impedem o processamento e recusam o comando que os cria):
- C-01 pilar encostado em outro pilar ou sobreposto a ele na mesma planta (seções com borda ou interior em comum);
- C-02 vigas sobre o mesmo alinhamento: trechos colineares de duas vigas com sobreposição de comprimento;
- C-03 laje sem apoio: nenhuma viga no contorno (fechamento de bordo não apoia) e nenhum pilar na laje;
- C-04 viga solta: nenhuma das pontas apoiada em pilar (ponta na seção) ou em outra viga (ponta a até b/2 do eixo
  dela). Viga secundária apoiada em viga vale (resposta ao Eng. Rodrigo, 10/11/2026 00h08); balanço com uma ponta
  apoiada vale. Desde 10/11/2026 05h05 (Eng. Rodrigo) a viga solta pode ser lançada: o C-04 continua erro grave na
  consistência e no processamento, mas não recusa o comando (`comandos.ERROS_QUE_NAO_RECUSAM`).

- C-09 escada espinha de peixe não apoiada: sem apoio em viga, pilar ou bloco no Início e no Fim (K.10f, pedido do
  Eng. Rodrigo de 13/11/2026);
- C-10 escada em balanço com a viga solta no espaço: a viga inclinada não vai de um pilar (Início) a outro (Fim), como a
  C-04 da viga sem pilar (K.10f);
- C-11 escada lisa ou plissada nascendo em laje (apoio Laje no Início) fora do modelo VI (K.10f).
C-09 a C-11 são erros graves que não recusam o comando: a escada é lançada antes de ganhar os apoios.

Tolerância TOL_CONTATO = 1 mm (hipótese, D-48): encostar a menos de 1 mm conta como contato."""
from __future__ import annotations

import functools
import math
from contextlib import contextmanager
from dataclasses import dataclass

from estructo.geometria import poligonos as pg
from estructo.geometria.basicas import caixa as _caixa
from estructo.modelo import requadros_na_planta as rp

TOL_CONTATO = 1e-3


def _secoes(edificio, pav) -> dict[str, tuple]:
    """Seções dos pilares que sobem do nível da planta (D-590: o lance da planta de cima, ou o da própria entre as
    repetições dela). D-1843: no nível da planta, o corte da BASE desse lance (no inclinado, o pé; antes o topo, e o
    P801 da OBRA-3, «NAS AP16», ficava 3,4 m longe do P16 e caía na viga)."""
    guardado = _guardado("_secoes", edificio, pav)
    if guardado is not None:
        return dict(guardado)
    from estructo.modelo.elementos import lances_no_nivel

    def secao(p) -> dict:
        um = {}
        sobe = lances_no_nivel(edificio, p, pav.id)[1]
        _guardar(um, p, p.lance(sobe.topo.pavimento_id) if sobe is not None else None, topo=False)
        return um
    saida = _por_pilar("_secoes", edificio, pav, secao)
    _guardar_no_memo("_secoes", edificio, pav, saida)
    return dict(saida)


# MS.5b (12/12/2026, modelador sem travar): a seção de cada pilar numa planta só lê o próprio pilar e os campos simples
# das plantas (ocorrências e lances, `Edificio.instancias`); fica guardada por esses valores e mover um pilar refaz só a
# dele em cada planta (as 13 plantas por onde o pilar do OBRA-7 passa refaziam as seções dos 143 pilares). Lugar:
# (regra, planta, pilar); o resultado é o pedaço do dicionário daquele pilar ({id: seção} ou vazio).
_MEMO_SECOES = None


def _por_pilar(nome: str, edificio, pav, funcao) -> dict:
    global _MEMO_SECOES
    from estructo.modelo.assinaturas import MemoPeloValor, assinatura, escalares_das_plantas
    if _MEMO_SECOES is None:
        _MEMO_SECOES = MemoPeloValor()
    memo = _MEMO_SECOES
    plantas = escalares_das_plantas(edificio)
    saida: dict = {}
    for p in edificio.pilares:
        lugar, chave = (nome, pav.id, p.id), (assinatura(p), plantas)
        achou, parte = memo.achar(lugar, chave)
        if not achou:
            parte = funcao(p)
            memo.guardar(lugar, chave, parte)
        saida.update(parte)
    return saida


def _guardado(nome: str, edificio, pav):
    """MS.3: dentro de `memorizado` (modelo parado), as seções de uma planta saem uma vez; as regras as pediam de novo
    para cada pilar que nasce nela (`_centro_da_secao`), 110 vezes por validação no OBRA-7."""
    if _MEMO is None:
        return None
    par = _MEMO.get((nome, id(edificio), id(pav)))
    if par is not None and par[0] is edificio and par[1] is pav:
        return par[2]
    return None


def _guardar_no_memo(nome: str, edificio, pav, valor) -> None:
    if _MEMO is not None:
        _MEMO[(nome, id(edificio), id(pav))] = (edificio, pav, valor)


def _secoes_do_lance(edificio, pav) -> dict[str, tuple]:
    """Seções dos lances guardados na planta: os que chegam ao nível dela, de baixo (D-590)."""
    guardado = _guardado("_secoes_do_lance", edificio, pav)
    if guardado is not None:
        return dict(guardado)
    from estructo.modelo.elementos import plantas_do_pilar

    def secao(p) -> dict:
        um = {}
        if pav.id in {x.id for x in plantas_do_pilar(edificio, p)}:
            _guardar(um, p, p.lance(pav.id))
        return um
    saida = _por_pilar("_secoes_do_lance", edificio, pav, secao)
    _guardar_no_memo("_secoes_do_lance", edificio, pav, saida)
    return dict(saida)


def _guardar(saida: dict, p, lance, topo: bool = True) -> None:
    """A seção do lance no nível da planta em que ele chega (`topo`, o corte do inclinado lá, D-576)."""
    from estructo.geometria.solidos import contorno_do_pilar
    if lance is None:
        return
    try:
        sec = contorno_do_pilar(p, lance, topo=topo)
    except (TypeError, ValueError):
        return
    if _secao_valida(tuple(tuple(q) for q in sec)):
        saida[p.id] = sec


@functools.lru_cache(maxsize=4096)
def _secao_valida(sec: tuple) -> bool:
    """Contorno simples com 3 vértices ou mais; guardado pela forma (J.7: cada regra pedia as seções de novo)."""
    return len(sec) >= 3 and not pg.problemas_poligono(list(sec))


def _distancia_poligonos(a, b) -> float:
    if pg.se_sobrepoem(a, b):
        return 0.0
    arestas = lambda c: [(c[k], c[(k + 1) % len(c)]) for k in range(len(c))]   # noqa: E731
    return min(min(pg.distancia_ponto_segmento(p, c, d) for p in a for c, d in arestas(b)),
               min(pg.distancia_ponto_segmento(p, c, d) for p in b for c, d in arestas(a)))


def _caixas_longe(a, b) -> bool:
    """As caixas envolventes estão a mais de TOL_CONTATO: os polígonos também (J.7: evita a conta exata, que era a
    maior parte do tempo de cada comando com 20 pilares em 10 plantas)."""
    return a[0] > b[2] + TOL_CONTATO or b[0] > a[2] + TOL_CONTATO or a[1] > b[3] + TOL_CONTATO or b[1] > a[3] + TOL_CONTATO


def pilares_encostados(edificio, pav) -> list[tuple[str, str]]:
    from estructo.modelo.pilar_inclinado import apoiado_em_pilar
    secoes = list(_secoes(edificio, pav).items())
    caixas = [_caixa(s) for _i, s in secoes]
    por_id = {p.id: p for p in edificio.pilares}
    pares = []
    for i in range(len(secoes)):
        for j in range(i + 1, len(secoes)):
            if _caixas_longe(caixas[i], caixas[j]):
                continue
            if apoiado_em_pilar(edificio, por_id[secoes[i][0]], por_id[secoes[j][0]], pav.id):   # D-576
                continue
            if _distancia_poligonos(secoes[i][1], secoes[j][1]) <= TOL_CONTATO:
                pares.append((secoes[i][0], secoes[j][0]))
    return pares


def _trechos(v):
    pts = [tuple(map(float, p)) for p in v.pontos]
    return [(a, b) for a, b in zip(pts, pts[1:]) if math.dist(a, b) > pg.TOL]


def sobreposicao_colinear(a, b, c, d, tol: float = TOL_CONTATO) -> float:
    """Comprimento em comum de dois segmentos colineares (0 se não são colineares)."""
    comp = math.dist(a, b)
    u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
    for q in (c, d):
        if abs((q[0] - a[0]) * u[1] - (q[1] - a[1]) * u[0]) > tol:
            return 0.0
    tc = (c[0] - a[0]) * u[0] + (c[1] - a[1]) * u[1]
    td = (d[0] - a[0]) * u[0] + (d[1] - a[1]) * u[1]
    return max(0.0, min(comp, max(tc, td)) - max(0.0, min(tc, td)))


def _nivel(v) -> int:
    """Nível auxiliar da viga (K.9a, D-112); vigas em níveis diferentes não se encontram na planta (C-02, C-04, C-06)."""
    n = getattr(v, "nivel_auxiliar", 0)
    return n if isinstance(n, int) else 0


def vigas_sobrepostas(pav) -> list[tuple[str, str]]:
    vigas = [(v.id, _trechos(v), _nivel(v)) for v in pav.vigas]
    pares = []
    for i in range(len(vigas)):
        for j in range(i + 1, len(vigas)):
            if vigas[i][2] == vigas[j][2] and any(sobreposicao_colinear(a, b, c, d) > TOL_CONTATO
                   for a, b in vigas[i][1] for c, d in vigas[j][1]):
                pares.append((vigas[i][0], vigas[j][0]))
    return pares


def _trecho_toca_secao(a, b, s) -> bool:
    """O trecho ab do eixo passa pela seção do pilar (entra nela, cruza ou encosta a até TOL_CONTATO)."""
    if pg.ponto_no_poligono(a, s) != pg.FORA or pg.ponto_no_poligono(b, s) != pg.FORA:
        return True
    lados = [(s[k], s[(k + 1) % len(s)]) for k in range(len(s))]
    return any(pg.segmentos_se_tocam(a, b, c, d) for c, d in lados) or min(
        min(pg.distancia_ponto_segmento(q, c, d) for q in (a, b)) for c, d in lados) <= TOL_CONTATO


def secao_da_ponta(viga, fim: int) -> tuple[tuple[float, float], tuple[float, float]] | None:
    """Linha da seção transversal da viga na ponta (fim 0 = início, −1 = fim do eixo), de face a face, com o
    alinhamento e a excentricidade (mesma convenção de `solidos.faixa_viga`)."""
    trechos = _trechos(viga)
    if not trechos:
        return None
    a, b = trechos[0] if fim == 0 else trechos[-1]
    p = a if fim == 0 else b
    comp = math.dist(a, b)
    n = (-(b[1] - a[1]) / comp, (b[0] - a[0]) / comp)
    largura, e = float(viga.b), float(getattr(viga, "excentricidade", 0.0) or 0.0)
    lados = {"Face superior": (-largura, 0.0), "Face inferior": (0.0, largura)}.get(viga.alinhamento,
                                                                                   (-largura / 2, largura / 2))
    return tuple((p[0] + n[0] * (s + e), p[1] + n[1] * (s + e)) for s in lados)


def ponta_na_face(viga, fim: int, secao, linha=None) -> tuple[float, float] | None:
    """Pedido do Eng. Rodrigo (10/11/2026 09h17): a viga que encosta na face do pilar está apoiada nele, mesmo com
    o eixo fora da seção. Vale quando a seção transversal da ponta toca o pilar (a até TOL_CONTATO); devolve o meio
    do trecho de contato (lugar do símbolo de apoio), ou None."""
    if linha is None:              # quem testa vários pilares calcula a linha uma vez (J.7, latência)
        linha = secao_da_ponta(viga, fim)
    if linha is None or len(secao) < 3:
        return None
    q1, q2 = linha
    if _caixas_longe(_caixa((q1, q2)), _caixa(secao)):
        return None                                    # longe: sem a conta ponto a ponto
    lados = [(secao[k], secao[(k + 1) % len(secao)]) for k in range(len(secao))]
    # atalho (J.7): a linha longe de todos os lados (mais de TOL_CONTATO) fica toda dentro ou toda fora; dentro, as
    # 21 amostras dão o meio da linha, fora, nenhuma (a distância entre segmentos que não se tocam é a menor das
    # quatro de ponta a segmento)
    if not any(pg.segmentos_se_tocam(q1, q2, c, d) for c, d in lados) and min(
            min(pg.distancia_ponto_segmento(q1, c, d), pg.distancia_ponto_segmento(q2, c, d),
                pg.distancia_ponto_segmento(c, q1, q2), pg.distancia_ponto_segmento(d, q1, q2))
            for c, d in lados) > TOL_CONTATO:
        if pg.ponto_no_poligono(q1, secao) == pg.FORA:
            return None
        return ((q1[0] + q2[0]) / 2, (q1[1] + q2[1]) / 2)
    perto = []
    for k in range(21):
        t = k / 20
        q = (q1[0] + (q2[0] - q1[0]) * t, q1[1] + (q2[1] - q1[1]) * t)
        if pg.ponto_no_poligono(q, secao) != pg.FORA or min(pg.distancia_ponto_segmento(q, c, d)
                                                             for c, d in lados) <= TOL_CONTATO:
            perto.append(q)
    if not perto and not any(pg.segmentos_se_tocam(q1, q2, c, d) for c, d in lados):
        return None
    if not perto:
        return ((q1[0] + q2[0]) / 2, (q1[1] + q2[1]) / 2)
    return (sum(q[0] for q in perto) / len(perto), sum(q[1] for q in perto) / len(perto))


def _secoes_no_nivel(edificio, pav, nivel: int) -> dict[str, tuple]:
    """Seções dos pilares que passam pelo nível auxiliar `nivel` da planta (K.9a3, D-112): as do lance que contém a cota
    do nível (cota da 1ª ocorrência da planta menos o desnível, positivo para baixo), na mesma regra do pórtico (K.9a2):
    percorre as ocorrências (`edificio.instancias()`, a repetição k do tipo vai de c + (k − 1)·h a c + k·h) e usa as
    seções da planta daquela ocorrência. Nível na cota de uma planta ou fora de todos os lances: nenhuma seção."""
    from estructo.modelo import desnivel_do_nivel
    z = pav.cota - desnivel_do_nivel(pav, nivel)
    por_id = {p.id: p for p in edificio.pavimentos}
    for inst in edificio.instancias():           # o lance de cada ocorrência vai do nível de baixo até ela (D-590)
        if inst.cota - inst.pe_direito + TOL_CONTATO < z < inst.cota - TOL_CONTATO and inst.pavimento_id in por_id:
            return _secoes_do_lance(edificio, por_id[inst.pavimento_id])
    return {}


def _secoes_que_chegam(edificio, pav) -> dict[str, tuple]:
    """Seções dos pilares que morrem na planta: o último lance chega à cota de `pav` (o pilar sustenta a planta).
    Fatia da viga (17/11/2026): a viga da última planta apoiada só nesses pilares não é solta, como na grelha."""
    from estructo.modelo.elementos import lances_no_nivel

    def secao(p) -> dict:
        um = {}
        if getattr(p, "apoio_na_planta", False):
            if p.nasce_pavimento_id == pav.id and p.lance(pav.id) is not None:
                _guardar(um, p, p.lance(pav.id))                 # IP.1 (D-1370): apoio elástico na planta
            return um
        chega, sobe = lances_no_nivel(edificio, p, pav.id)
        if chega is not None and sobe is None:
            _guardar(um, p, p.lance(pav.id), topo=True)          # D-576: o inclinado chega deslocado
        return um
    return _por_pilar("_secoes_que_chegam", edificio, pav, secao)


def _secoes_dos_trelicados(edificio, pav) -> tuple:
    """MET.20f2: os contornos dos banzos dos pilares treliçados metálicos que passam pela cota da planta ou acabam nela; e os das barras
    «Pilar» (D-3430)."""
    if not getattr(edificio, "barras_metalicas", None):
        return ()
    from estructo.modelo.conjuntos_metalicos import (PERTO_DA_BASE, contornos_do_prumo, contornos_dos_banzos, pilares_trelicados,
                                                     prumos_da_fundacao)
    cotas = [i.cota for i in edificio.instancias() if i.pavimento_id == pav.id]
    prumos = tuple(tuple(c) for q in prumos_da_fundacao(edificio) if q.pilar
                   for z in cotas if q.pe[2] - PERTO_DA_BASE <= z <= q.topo + PERTO_DA_BASE for c in contornos_do_prumo(q, z))
    return prumos + tuple(tuple(c) for q in pilares_trelicados(edificio)[0]
                 if any(q.pe[2] - PERTO_DA_BASE <= z <= q.pe[2] + q.comprimento * q.t[2] + PERTO_DA_BASE for z in cotas)
                 for c in contornos_dos_banzos(q))


def vigas_soltas(edificio, pav) -> list[str]:
    """C-04. Apoio: (1) uma ponta a até b/2 do eixo de outra viga (viga secundária); (2) o eixo, em qualquer
    trecho, passa por um pilar (vale o pilar no meio, com balanço nas duas pontas, revisão M1 de 10/11/2026);
    (3) o eixo cruza ou toca o eixo de outra viga (grelha). Limitação (D-48): o apoio não é seguido até um pilar;
    duas vigas que só se apoiam uma na outra passam. K.9a3: a viga de um nível auxiliar só se apoia em viga do mesmo
    nível e nos pilares que passam pela cota do nível (`_secoes_no_nivel`). O banzo do pilar treliçado metálico e a barra «Pilar» contam como pilar.
    AS.6k: a viga de aço que acaba no requadro de uma abertura do piso metálico se apoia nele (`requadros_na_planta`).

    MS.4 (11/12/2026, modelador sem travar): (1) e (3) só leem as vigas da planta e ficam guardados pelo valor delas
    (`_apoiadas_em_vigas`); mover um pilar refaz só o (2) das vigas que não se apoiam em outra."""
    apoiadas = _apoiadas_em_vigas(pav)
    secoes_do_nivel = requadros = None
    caixas_do_nivel: dict = {}
    soltas = []
    for v in pav.vigas:
        trechos = _trechos(v)
        if not trechos or v.id in apoiadas:
            continue
        if secoes_do_nivel is None:
            secoes_do_nivel = {0: list({**_secoes_que_chegam(edificio, pav), **_secoes(edificio, pav)}.values())
                               + list(_secoes_dos_trelicados(edificio, pav))}
        if _nivel(v) not in secoes_do_nivel:
            secoes_do_nivel[_nivel(v)] = list(_secoes_no_nivel(edificio, pav, _nivel(v)).values())
        secoes = secoes_do_nivel[_nivel(v)]
        if _nivel(v) not in caixas_do_nivel:
            caixas_do_nivel[_nivel(v)] = [(s, _caixa(s)) for s in secoes]
        # MS.5b: a seção com a caixa a mais de TOL_CONTATO da caixa do trecho não toca o trecho (nem ponto dentro, nem
        # lado que toca, nem distância até TOL_CONTATO): fica fora sem a conta ponto a ponto
        if any(_trecho_toca_secao(a, b, s) for a, b in trechos for caixa_ab in (_caixa((a, b)),)
               for s, caixa in caixas_do_nivel[_nivel(v)] if not _caixas_longe(caixa_ab, caixa)):
            continue
        if any(ponta_na_face(v, fim, s, linha) is not None for fim in (0, -1)
               for linha in (secao_da_ponta(v, fim),) for s in secoes):
            continue                                   # a seção da ponta encosta na face de um pilar
        if requadros is None:
            requadros = rp.requadros_da_planta(edificio, pav)
        if requadros and all(rp.pontas_da_viga(edificio, pav, v, requadros, i.indice) for i in edificio.instancias_de(pav.id)):
            continue                                   # no pavimento que se repete, o requadro existe em todas as repetições
        soltas.append(v.id)
    return soltas


_MEMO_APOIADAS = None


def _apoiadas_em_vigas(pav) -> frozenset[str]:
    """IDs das vigas da planta apoiadas noutra viga do mesmo nível pelo (1) ou pelo (3) do C-04, guardados pelo valor
    das vigas (lugar: pav.id, os dois últimos valores)."""
    global _MEMO_APOIADAS
    from estructo.modelo.assinaturas import assinaturas
    if _MEMO_APOIADAS is None:
        _MEMO_APOIADAS = _memo_pelo_valor()
    chave = assinaturas(pav.vigas)
    achou, apoiadas = _MEMO_APOIADAS.achar(pav.id, chave)
    if achou:
        return apoiadas
    trechos_de = {v.id: _trechos(v) for v in pav.vigas}
    saida = set()
    for v in pav.vigas:
        trechos = trechos_de[v.id]
        if not trechos:
            continue
        outras = [(o, c, d) for o in pav.vigas if o.id != v.id and _nivel(o) == _nivel(v)
                  for c, d in trechos_de[o.id]]
        pontas = (trechos[0][0], trechos[-1][1])
        if (any(pg.distancia_ponto_segmento(p, c, d) <= o.b / 2 + TOL_CONTATO for p in pontas for o, c, d in outras)
                or any(pg.segmentos_se_tocam(a, b, c, d) for a, b in trechos for _o, c, d in outras)):
            saida.add(v.id)
    apoiadas = frozenset(saida)
    _MEMO_APOIADAS.guardar(pav.id, chave, apoiadas)
    return apoiadas


def lajes_sem_apoio(edificio, pav) -> list[str]:
    """C-03. K.9a (D-112): a laje só se apoia em viga do mesmo nível auxiliar e em pilar que passa pela cota dele (como
    o C-02, o C-04 e o C-06); laje e vigas todas no nível 0 ficam como antes. O fundo da piscina e do reservatório no solo
    se apoia no terreno, e o do reservatório suspenso, na falta de vigas, nos encontros das paredes (RS.4, D-2683). O patamar em que
    chegam dois lances ou duas rampas da planta se apoia neles (D-1428 e D-4597)."""
    from estructo.modelo.rampas_lancamento import tem_apoio
    fundos = {i for p in getattr(pav, "piscinas", None) or () for i in p.lajes
              if not p.elevada or getattr(p, "uso", "") == "Reservatório"}
    pelas_vigas = _lajes_pelas_vigas(pav)
    por_nivel: dict[int, list] = {}
    saida = []
    for lj, (forma, contorno, sobre_viga) in zip(pav.lajes, pelas_vigas):
        if forma or lj.id in fundos:
            continue
        n = _nivel(lj)
        if n not in por_nivel:
            secoes_n = _secoes(edificio, pav) if n == 0 else _secoes_no_nivel(edificio, pav, n)
            por_nivel[n] = list(secoes_n.values())
        secoes = por_nivel[n]
        if sobre_viga is True and contorno is None:
            continue                                   # viga do contorno (`vigas_contorno`)
        if isinstance(contorno, Exception):
            raise contorno
        if any(pg.se_sobrepoem(s, contorno) for s in secoes):
            continue
        if isinstance(sobre_viga, Exception):
            raise sobre_viga
        if sobre_viga or lj.rampa and tem_apoio(pav, lj):     # VI.10e7: a rampa apoia nas pontas, na cota de cada uma
            continue
        saida.append(lj.id)
    if getattr(pav, "escadas", None) and any(_nivel(lj) for lj in pav.lajes if lj.id in saida):
        from estructo.analitico.escadas import patamares_soltos
        soltos = patamares_soltos(edificio, pav.id, lances=2)  # VI.11k (D-1428): dois lances sustentam o patamar; com um só ele cai
        saida = [i for i in saida if i not in soltos]
    if saida and any(lj.rampa for lj in pav.lajes):            # IFC.2 (D-4597): o mesmo com duas rampas, que a grelha leva junto (D-2910)
        from estructo.analitico import rampas
        juntos, perdidas = rampas.grupo(edificio, pav.id), rampas.ligacoes_perdidas(edificio, pav.id)       # a de ponta solta não sustenta
        soltos = {lj.id for lj in pav.lajes if lj.id in saida and lj.id in juntos and rampas.rampas_no_patamar(pav, lj, perdidas) >= 2}
        saida = [i for i in saida if i not in soltos]
    return saida


_MEMO_LAJES_VIGAS = None


def _lajes_pelas_vigas(pav) -> list:
    """MS.5b (12/12/2026, modelador sem travar): o que o C-03 lê só das lajes e das vigas da planta, por laje, guardado
    pelo valor delas (mover um pilar não refaz): (forma inválida, contorno em float ou None quando uma viga do contorno
    já apoia, apoio numa viga sobre um lado). Uma falha da conta fica guardada no lugar do valor e sobe no mesmo ponto
    em que subia (`lajes_sem_apoio` confere as seções dos pilares entre o contorno e as vigas, como antes)."""
    global _MEMO_LAJES_VIGAS
    from estructo.modelo.assinaturas import assinaturas
    if _MEMO_LAJES_VIGAS is None:
        _MEMO_LAJES_VIGAS = _memo_pelo_valor()
    chave = (assinaturas(pav.lajes), assinaturas(pav.vigas))
    achou, saida = _MEMO_LAJES_VIGAS.achar(pav.id, chave)
    if achou:
        return saida
    saida = []
    por_nivel: dict[int, tuple[list, set]] = {}
    for lj in pav.lajes:
        if len(lj.contorno) < 3 or pg.problemas_poligono([tuple(p) for p in lj.contorno]):
            saida.append((True, None, None))
            continue
        n = _nivel(lj)
        if n not in por_nivel:
            mesmas = [v for v in pav.vigas if _nivel(v) == n]
            por_nivel[n] = (mesmas, {v.id for v in mesmas})
        vigas_n, vigas = por_nivel[n]
        if set(lj.vigas_contorno) & vigas:
            saida.append((False, None, True))
            continue
        try:
            contorno = [tuple(map(float, p)) for p in lj.contorno]
        except (TypeError, ValueError) as erro:
            saida.append((False, erro, None))
            continue
        try:
            lados = [(contorno[k], contorno[(k + 1) % len(contorno)]) for k in range(len(contorno))]
            # viga sobre um lado: eixo no lado ou paralelo a ele a até b/2 (laje desenhada pela face, revisão m2)
            sobre = any(sobreposicao_colinear(a, b, c, d, v.b / 2 + TOL_CONTATO) > TOL_CONTATO
                        for v in vigas_n for c, d in _trechos(v) for a, b in lados if math.dist(a, b) > pg.TOL)
        except (TypeError, ValueError, ZeroDivisionError) as erro:
            sobre = erro
        saida.append((False, contorno, sobre))
    _MEMO_LAJES_VIGAS.guardar(pav.id, chave, saida)
    return saida


# --- J.6 (5.1, MOD-04): pilar sem apoio, nós quase coincidentes e os marcadores clicáveis -----------------------
# Tolerância dos nós quase coincidentes (hipótese D-50): pontos de vigas diferentes a mais de TOL_CONTATO (1 mm) e até
# TOL_QUASE (2 cm) quase certamente queriam ser o mesmo nó; acima disso é distância de projeto.
TOL_QUASE = 0.02


def _plantas_por_cota(edificio) -> list:
    return sorted(edificio.pavimentos, key=lambda p: p.cota)


def _centro_da_secao(edificio, pilar, pav):
    sec = _secoes(edificio, pav).get(pilar.id)
    return pg.centroide(list(sec)) if sec else None


def _que_recebem(edificio, pilar, pav, centro) -> list:
    """As vigas (centro a até b/2 do eixo ou, no aço, o perfil encostado no lado dela, D-4165) ou as lajes (centro no contorno) da planta que
    recebem o pilar que nasce em «Viga» ou em «Laje»."""
    if pilar.nasce_em == "Viga":
        from estructo.modelo.apoio_no_lado import preso_no_lado
        secao, perfil = _secoes(edificio, pav)[pilar.id], pilar.lances[0].perfil if pilar.lances else ""
        return [v for v in pav.vigas if any(pg.distancia_ponto_segmento(centro, a, b) <= v.b / 2 + TOL_CONTATO for a, b in _trechos(v))
                or preso_no_lado(secao, v, perfil)]
    return [lj for lj in pav.lajes if len(lj.contorno) >= 3 and pg.ponto_no_poligono(centro, [tuple(q) for q in lj.contorno]) != pg.FORA]


def base_do_pilar(edificio, pilar, pav) -> list:
    """PRE.9: as vigas ou as lajes que recebem o pilar que nasce em «Viga» ou em «Laje»."""
    centro = _centro_da_secao(edificio, pilar, pav)
    return _que_recebem(edificio, pilar, pav, centro) if centro is not None else []


def apoio_do_pilar(edificio, pilar) -> bool:
    """C-05. O pilar se apoia no que declara em "Nasce em", na planta em que nasce (centro da seção nela):
    - Vinculado no solo (padrão): a planta é a mais baixa do edifício ou uma planta de fundação; não exige fundação
      lançada (D-276, decisão do Eng. Rodrigo de 14/11/2026); em outra planta, só com a altura da fundação preenchida
      (D-523, 23/11/2026: sapata do TQS numa planta intermediária);
    - Viga: o centro fica na faixa de uma viga da planta (eixo a até b/2), a viga de transição, ou o perfil encosta no lado de
      uma viga de aço (D-4165);
    - Laje: o centro fica numa laje da planta (contorno fechado);
    - Pilar, sapata, bloco, tubulão ou cortina: o apoio é reconhecido sozinho (D-276): uma sapata ou um bloco da planta
      que lista o pilar; outro pilar com seção na planta logo abaixo contendo o centro ou com área em comum com a seção
      (pilar que muda de seção ou nasce sobre outro, D-1420); ou o topo de um muro ou cortina da planta (entre as faces do fuste) contendo o centro. Sem nada
      disso, C-05, também na planta de fundação."""
    from estructo.modelo.elementos import APOIOS_PILAR
    if getattr(pilar, "apoio_na_planta", False):
        return True                       # IP.1 (D-1370): o apoio elástico na planta é ele mesmo o apoio
    plantas = _plantas_por_cota(edificio)
    pav = next((p for p in plantas if p.id == pilar.nasce_pavimento_id), None)
    if pav is None:
        return True                       # nasce sem planta: a validação do pilar já acusa
    base = pav is plantas[0] or pav.tipo == "Fundação"
    solo, viga, laje, apoio_abaixo = APOIOS_PILAR
    if pilar.nasce_em == solo:
        # D-523 (decisão do Eng. Rodrigo, 23/11/2026): pilar com a fundação declarada (altura da fundação, a HFUN do
        # TQS) nasce no solo também numa planta intermediária (sapata no subsolo); a fundação é lançada depois
        return base or pilar.altura_fundacao is not None
    if pilar.nasce_em == apoio_abaixo and any(isinstance(f.pilares, list) and pilar.id in f.pilares
                                              for f in (*getattr(pav, "blocos", ()), *getattr(pav, "sapatas", ()),
                                                        *getattr(pav, "tubuloes", ()))):
        return True
    centro = _centro_da_secao(edificio, pilar, pav)
    if centro is None:
        return True                       # seção inválida: as regras de forma acusam
    if pilar.nasce_em in (viga, laje):
        return bool(_que_recebem(edificio, pilar, pav, centro))
    if pilar.nasce_em == apoio_abaixo:
        if _sobre_muro(pav, centro):
            return True
        abaixo = [list(s) for pid, s in _secoes_do_lance(edificio, pav).items() if pid != pilar.id]   # D-590
        if any(pg.ponto_no_poligono(centro, s) != pg.FORA for s in abaixo):
            return True
        # D-1420 (OBRA-7, «P702 NAS AP20» no TQS): sobre outro pilar com excentricidade, os centros fora das seções
        # e só parte da seção em comum (25 × 20 cm); área comum, não o simples toque na face (pilares justapostos)
        propria = _secoes(edificio, pav).get(pilar.id)
        return bool(propria) and any(pg.area_comum(list(propria), s) > pg.TOL ** 2 for s in abaixo)
    return True                           # apoio desconhecido: a validação do pilar acusa


def _sobre_muro(pav, centro) -> bool:
    """D-276: o centro do pilar no topo de um muro ou cortina da planta (entre as faces do fuste, `muros.faces_do_fuste`)."""
    from estructo.modelo import muros as mu
    for m in getattr(pav, "muros", ()):
        try:
            livre, aterro = mu.faces_do_fuste(m)
            faixa = list(livre) + list(aterro)[::-1]
            if len(faixa) >= 3 and pg.ponto_no_poligono(centro, faixa) != pg.FORA:
                return True
        except (TypeError, ValueError, ZeroDivisionError, IndexError, AttributeError):
            continue
    return False


def pilares_sem_apoio(edificio, pav) -> list[str]:
    """C-05 dos pilares que nascem na planta `pav`."""
    return [p.id for p in edificio.pilares if p.nasce_pavimento_id == pav.id and not apoio_do_pilar(edificio, p)]


def nos_quase_coincidentes(pav) -> list[tuple[str, str, tuple[float, float]]]:
    """C-06. Pares de vigas com um vértice de uma a mais de 1 mm e até 2 cm de um vértice da outra (o nó que
    quase coincide); devolve (viga a, viga b, ponto médio do par mais próximo)."""
    vertices = [(v.id, [tuple(map(float, q)) for q in v.pontos], _nivel(v)) for v in pav.vigas]
    saida = []
    for i in range(len(vertices)):
        for j in range(i + 1, len(vertices)):
            if vertices[i][2] != vertices[j][2]:
                continue
            pares = [(math.dist(p, q), p, q) for p in vertices[i][1] for q in vertices[j][1]]
            perto = [x for x in pares if TOL_CONTATO < x[0] <= TOL_QUASE]
            if perto and not any(x[0] <= TOL_CONTATO for x in pares):
                _d, p, q = min(perto)
                saida.append((vertices[i][0], vertices[j][0], ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)))
    return saida


def titulos_sobre_vazio(pav) -> list[tuple[str, tuple[float, float]]]:
    """C-08 (pedido do Eng. Rodrigo, 11/11/2026 01h09): o título é o ponto de inserção que faz a laje existir, então
    não pode ficar sobre um furo da própria laje nem sobre uma abertura (shaft) da planta. Na borda do vazio também
    conta como sobre ele (hipótese conservadora, DUVIDAS D-69). Devolve (ID da laje, posição do título)."""
    from estructo.modelo.contorno_lajes import posicao_do_titulo
    vazios_da_planta = [(ab.laje_id, list(map(tuple, ab.contorno))) for ab in pav.aberturas if len(ab.contorno) >= 3]
    saida = []
    for lj in pav.lajes:
        if len(lj.contorno) < 3 and lj.ponto_titulo is None:
            continue
        ponto = tuple(posicao_do_titulo(lj))
        furos = [list(map(tuple, f)) for f in lj.furos if len(f) >= 3]
        # VI.10e7: a rampa passa pelo vão aberto noutra laje
        vazios = [v for dona, v in vazios_da_planta if not lj.rampa or dona == lj.id]
        if any(pg.ponto_no_poligono(ponto, v) != pg.FORA for v in furos + vazios):
            saida.append((lj.id, ponto))
    return saida


ERRO_C, AVISO_C = "erro", "aviso"


@dataclass(frozen=True)
class Marcador:
    """Ocorrência da consistência com lugar na planta: código, severidade ("erro" impede o processamento, "aviso"
    é para verificar), mensagem, planta, ponto (m) e os elementos envolvidos (o clique seleciona-os)."""
    codigo: str
    severidade: str
    mensagem: str
    pavimento_id: str
    ponto: tuple[float, float]
    ids: tuple[str, ...]

    @property
    def chave(self) -> str:
        return ":".join((self.codigo, self.pavimento_id, *self.ids))


def _meio_da_viga(v) -> tuple[float, float]:
    from estructo.modelo.elementos import ponto_na_viga
    pts = [tuple(map(float, q)) for q in v.pontos]
    total = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
    achado = ponto_na_viga(v, total / 2) if total > 0 else None
    return achado[0] if achado else pts[0]


def _meio_comum(v1, v2) -> tuple[float, float]:
    for a, b in _trechos(v1):
        for c, d in _trechos(v2):
            if sobreposicao_colinear(a, b, c, d) > TOL_CONTATO:
                comp = math.dist(a, b)
                u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp)
                tc, td = (((q[0] - a[0]) * u[0] + (q[1] - a[1]) * u[1]) for q in (c, d))
                t = (max(0.0, min(tc, td)) + min(comp, max(tc, td))) / 2      # meio do trecho em comum
                return (a[0] + u[0] * t, a[1] + u[1] * t)
    return _meio_da_viga(v1)


_MEMO: dict | None = None


@contextmanager
def memorizado(memo: dict):
    """Dentro do bloco, `ocorrencias` guarda e reaproveita o resultado por edifício em `memo` (J.7, latência do
    G05A: os marcadores e a validação do mesmo comando pedem a mesma conta). Quem passa o `memo` garante que o
    modelo não muda enquanto ele vale."""
    global _MEMO
    from estructo.modelo import assinaturas as asg
    antes, _MEMO = _MEMO, memo
    rodada_antes = asg._RODADA
    asg._RODADA = memo.setdefault(("assinaturas",), {})    # MS.5b: a mesma garantia do modelo parado
    try:
        yield memo
    finally:
        _MEMO = antes
        asg._RODADA = rodada_antes


def memo_atual() -> dict | None:
    return _MEMO


def ocorrencias(edificio) -> list[Marcador]:
    """Regras C-01 a C-08 da planta, cada uma com o lugar do marcador. Fonte única: a validação do modelo transforma
    as de C-01 a C-06 em problemas (`elementos._consistencia_geometrica`); a C-07 (laje aberta, J.3c) já é aviso da
    própria laje e só ganha o marcador aqui."""
    if _MEMO is not None:
        par = _MEMO.get(id(edificio))
        if par is not None and par[0] is edificio:
            return list(par[1])
    saida = _ocorrencias(edificio)
    if _MEMO is not None:
        _MEMO[id(edificio)] = (edificio, saida)
    return list(saida)


APOIOS_ESPINHA = ("Viga", "Pilar", "Bloco")      # K.10f: onde a espinha de peixe pode se apoiar nas duas pontas


def escadas_mal_apoiadas(edificio, pav) -> list[tuple[str, str]]:
    """K.10f: [(código, id da escada)] das escadas da planta que ferem as regras de apoio por tipo (C-09 a C-11). Só
    contam os apoios cujo elemento existe e é do tipo declarado (o resto a validação dos apoios já acusa)."""
    from estructo.modelo.comandos import ComandoRecusado, localizar
    from estructo.modelo.elementos import tipo_de_apoio
    saida = []
    for e in pav.escadas:
        validos: dict[str, set[str]] = {}               # extremo -> tipos
        for a in getattr(e, "apoios", []) or []:
            try:
                tipo = tipo_de_apoio(localizar(edificio, a.elemento_id)[0])
            except (ComandoRecusado, AttributeError, TypeError):
                continue
            if tipo == a.tipo:
                validos.setdefault(a.extremo, set()).add(tipo)

        def tem(extremo, tipos):
            return bool(validos.get(extremo, set()) & set(tipos))
        if e.tipo == "Espinha de peixe" and not (tem("Início", APOIOS_ESPINHA) and tem("Fim", APOIOS_ESPINHA)):
            saida.append(("C-09", e.id))
        elif e.tipo == "Balanço" and not (tem("Início", ("Pilar",)) and tem("Fim", ("Pilar",))):
            saida.append(("C-10", e.id))
        elif e.tipo not in ("Espinha de peixe", "Balanço") and tem("Início", ("Laje",)) and edificio.modelo_estrutural != "VI":
            saida.append(("C-11", e.id))
    return saida


def _meio_da_escada(e) -> tuple[float, float]:
    pts = [tuple(q) for q in e.pontos] or [(0.0, 0.0)]
    return ((pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2)


# MS.3 (11/12/2026, modelador sem travar): as ocorrências de cada planta guardadas entre comandos pelo valor do que as
# regras dela leem (`_chave_da_planta`); um comando refaz só as plantas cujos valores mudaram. Lugar: pav.id; os dois
# últimos valores de cada planta (o desfazer acha a conta pronta).
def _memo_pelo_valor():
    from estructo.modelo.assinaturas import MemoPeloValor
    return MemoPeloValor()


_MEMO_PLANTAS = _memo_pelo_valor()


def _indices_por_cota(edificio) -> dict:
    return {p.id: k for k, p in enumerate(sorted(edificio.pavimentos, key=lambda p: p.cota))}


def _pilares_da_planta(edificio, pav, indices: dict) -> list:
    """Os pilares que as regras da planta podem ler: os que nascem, passam ou morrem nela, com folga de uma planta para
    cada lado (pela cota); todos, se a planta tem nível auxiliar ou elemento num nível auxiliar (K.9a3: o nível pega o
    lance de outra ocorrência) ou se o nascer/morrer do pilar não está numa planta."""
    k = indices.get(pav.id)
    if k is None or pav.niveis_auxiliares or any(_nivel(x) for x in (*pav.vigas, *pav.lajes)):
        return list(edificio.pilares)
    saida = []
    for p in edificio.pilares:
        i, j = indices.get(p.nasce_pavimento_id), indices.get(p.morre_pavimento_id)
        if i is None or j is None or i > j or i - 1 <= k <= j + 1:
            saida.append(p)
    return saida


def _chave_da_planta(edificio, pav, indices: dict) -> tuple:
    """Tudo o que as regras C-01 a C-08 e C-12 da planta leem (as C-09 a C-11 das escadas são refeitas sempre: leem
    elementos de qualquer planta): o modelo estrutural, os campos simples de todas as plantas (cotas, pés-direitos e
    repetições fazem as ocorrências e os lances), os elementos da planta e os pilares dela (`assinaturas`)."""
    from estructo.modelo.assinaturas import assinaturas, escalares_das_plantas
    return (getattr(edificio, "modelo_estrutural", "IV"), escalares_das_plantas(edificio),
            assinaturas(pav.vigas), assinaturas(pav.lajes), assinaturas(pav.aberturas),
            assinaturas(getattr(pav, "blocos", ())), assinaturas(getattr(pav, "sapatas", ())),
            assinaturas(getattr(pav, "tubuloes", ())),
            assinaturas(getattr(pav, "muros", ())), assinaturas(pav.niveis_auxiliares), assinaturas(getattr(pav, "escadas", ())),
            assinaturas(_pilares_da_planta(edificio, pav, indices)), _secoes_dos_trelicados(edificio, pav),
            tuple((b.inicio, b.fim, b.perfil) for b in rp.requadros_da_planta(edificio, pav)))


def chave_da_planta(edificio, pav) -> tuple:
    """`_chave_da_planta` uma vez por planta dentro de `memorizado` (a validação de um comando pede para a consistência,
    as cargas pontuais e as RPUs da mesma planta)."""
    if _MEMO is None:
        return _chave_da_planta(edificio, pav, _indices_por_cota(edificio))
    guardado = _MEMO.get(("chave_da_planta", id(pav)))
    if guardado is not None and guardado[0] is pav and guardado[1] is edificio:
        return guardado[2]
    chave = _chave_da_planta(edificio, pav, _indices(edificio))
    _MEMO[("chave_da_planta", id(pav))] = (pav, edificio, chave)
    return chave


def _indices(edificio) -> dict:
    if _MEMO is None:
        return _indices_por_cota(edificio)
    guardado = _MEMO.get(("indices", id(edificio)))
    if guardado is None or guardado[0] is not edificio:
        guardado = _MEMO[("indices", id(edificio))] = (edificio, _indices_por_cota(edificio))
    return guardado[1]


# MS.3: as regras que só leem as vigas, as lajes e as aberturas da planta (C-02, C-06, C-08), guardadas por esses
# valores: mover ou lançar um pilar não as refaz. Lugar: pav.id; resultado: (sobrepostas, quase, títulos).
_MEMO_SO_PLANTA = _memo_pelo_valor()


def _regras_so_da_planta(pav) -> tuple:
    from estructo.modelo.assinaturas import assinaturas
    chave = (assinaturas(pav.vigas), assinaturas(pav.lajes), assinaturas(pav.aberturas))
    achou, regras = _MEMO_SO_PLANTA.achar(pav.id, chave)
    if not achou:
        regras = (vigas_sobrepostas(pav), nos_quase_coincidentes(pav), titulos_sobre_vazio(pav))
        _MEMO_SO_PLANTA.guardar(pav.id, chave, regras)
    return regras


def _ids_sem_repeticao(edificio) -> bool:
    ids = [x.id for x in edificio.pilares]
    for pav in edificio.pavimentos:
        ids += [x.id for x in pav.vigas]
        ids += [x.id for x in pav.lajes]
    return len(ids) == len(set(ids))


def _ocorrencias(edificio) -> list[Marcador]:
    saida: list[Marcador] = []
    nomes = {x.id: x.nome for x in edificio.pilares}
    # os textos usam o nome pelo ID; com ID repetido entre plantas o nome dependeria das plantas de antes: sem memória
    memo = _MEMO_PLANTAS if _ids_sem_repeticao(edificio) else None
    for pav in edificio.pavimentos:
        nomes.update({x.id: x.nome for x in (*pav.vigas, *pav.lajes)})
        try:
            escadas_mal = escadas_mal_apoiadas(edificio, pav)
        except (TypeError, ValueError, ZeroDivisionError):
            continue                                   # geometria inválida: as regras de forma já acusam
        chave = chave_da_planta(edificio, pav) if memo is not None else None
        achou, parte = memo.achar(pav.id, chave) if memo is not None else (False, None)
        if not achou:
            parte = _ocorrencias_da_planta(edificio, pav, nomes)
            if memo is not None:
                memo.guardar(pav.id, chave, parte)
        if parte is None:
            continue
        antes, depois = parte
        saida.extend(antes)
        escadas = {x.id: x for x in pav.escadas}
        for codigo, ide in escadas_mal:
            esc = escadas[ide]
            texto = {"C-09": f"C-09: a escada {esc.nome} (espinha de peixe) não está apoiada: precisa de viga, pilar ou "
                             "bloco no início e no fim",
                     "C-10": f"C-10: a viga da escada {esc.nome} (balanço) está solta no espaço: deve ir de um pilar "
                             "(início) a outro (fim)",
                     "C-11": f"C-11: a escada {esc.nome} nasce em laje, o que só vale no modelo VI (o edifício está no "
                             f"modelo {edificio.modelo_estrutural})"}[codigo]
            saida.append(Marcador(codigo, ERRO_C, f"{texto} na planta {pav.nome} (erro grave: a escada fica lançada, "
                                  "mas o processamento não roda).", pav.id, _ponto(_meio_da_escada(esc)), (ide,)))
        saida.extend(depois)
    return saida


def _ponto(ponto) -> tuple[float, float]:
    return (float(ponto[0]), float(ponto[1]))


def _ocorrencias_da_planta(edificio, pav, nomes: dict) -> tuple[list, list] | None:
    """As ocorrências da planta antes das escadas (C-01 a C-06 e C-08) e depois delas (C-12 e C-07); None se a
    geometria é inválida (as regras de forma já acusam)."""
    vigas = {v.id: v for v in pav.vigas}
    lajes = {lj.id: lj for lj in pav.lajes}
    try:
        secoes = _secoes(edificio, pav)
        encostados = pilares_encostados(edificio, pav)
        sobrepostas, quase, titulos_vazios = _regras_so_da_planta(pav)
        soltas = vigas_soltas(edificio, pav)
        sem_apoio = lajes_sem_apoio(edificio, pav)
        pilares_soltos = pilares_sem_apoio(edificio, pav)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    antes: list[Marcador] = []
    depois: list[Marcador] = []

    def m(lista, codigo, sev, texto, ponto, *ids):
        lista.append(Marcador(codigo, sev, texto, pav.id, _ponto(ponto), ids))
    for a, b in encostados:
        ca, cb = pg.centroide(list(secoes[a])), pg.centroide(list(secoes[b]))
        m(antes, "C-01", ERRO_C, f"C-01: {nomes[a]} encosta em {nomes[b]} ou se sobrepõe a ele na planta {pav.nome}.",
          ((ca[0] + cb[0]) / 2, (ca[1] + cb[1]) / 2), a, b)
    for a, b in sobrepostas:
        m(antes, "C-02", ERRO_C, f"C-02: {nomes[a]} e {nomes[b]} estão sobre o mesmo alinhamento na planta {pav.nome}.",
          _meio_comum(vigas[a], vigas[b]), a, b)
    for lj in sem_apoio:
        m(antes, "C-03", ERRO_C, f"C-03: {nomes[lj]} sem apoio em viga ou pilar na planta {pav.nome}.",
          pg.centroide([tuple(q) for q in lajes[lj].contorno]), lj)
    for v in soltas:
        m(antes, "C-04", ERRO_C, f"C-04: {nomes[v]} solta: sem apoio em pilar nem em outra viga na planta {pav.nome} "
          "(erro grave: a viga fica lançada, mas o processamento não roda).", _meio_da_viga(vigas[v]), v)
    for p in pilares_soltos:
        pilar = next(x for x in edificio.pilares if x.id == p)
        centro = pg.centroide(list(secoes[p])) if p in secoes else (pilar.x, pilar.y)
        m(antes, "C-05", ERRO_C, f"C-05: {nomes[p]} sem apoio: nasce em \"{pilar.nasce_em.lower()}\" na planta "
          f"{pav.nome}, mas não há o apoio embaixo dele (erro grave: o processamento não roda).", centro, p)
    for a, b, ponto in quase:
        m(antes, "C-06", AVISO_C, f"C-06: {nomes[a]} e {nomes[b]} têm nós quase coincidentes (menos de "
          f"{TOL_QUASE * 100:.0f} cm) na planta {pav.nome}: junte os pontos ou afaste-os.", ponto, a, b)
    for lj, ponto in titulos_vazios:
        m(antes, "C-08", ERRO_C, f"C-08: o título da {nomes[lj]} está sobre uma abertura ou um furo na planta "
          f"{pav.nome}: o título é o ponto que faz a laje existir; leve-o para dentro da laje.", ponto, lj)
    if getattr(edificio, "modelo_estrutural", "IV") != "VI":
        # VI.4 (ADR-0016): o TQS não aceita pilar nascendo em laje no modelo IV (exige o VI, lajes no pórtico); VI.4b
        # (Eng. Rodrigo, 10/12/2026): erro grave, bloqueia o processamento, como o TQS
        for pilar in edificio.pilares:
            if pilar.nasce_pavimento_id == pav.id and pilar.nasce_em == "Laje":
                centro = pg.centroide(list(secoes[pilar.id])) if pilar.id in secoes else (pilar.x, pilar.y)
                m(depois, "C-12", ERRO_C, f"C-12: {pilar.nome} nasce em laje na planta {pav.nome} com o edifício no "
                  f"modelo {edificio.modelo_estrutural}: pilar nascendo em laje só no modelo VI (lajes no pórtico), "
                  "como o TQS. Troque o modelo estrutural para VI (erro grave: o pilar fica lançado, mas o "
                  "processamento não roda).", centro, pilar.id)
    for lj in pav.lajes:
        if lj.sem_contorno:
            m(depois, "C-07", AVISO_C, f"C-07: {lj.nome} aberta (sem contorno fechado) na planta {pav.nome}.",
              tuple(lj.ponto_titulo), lj.id)
    return antes, depois
