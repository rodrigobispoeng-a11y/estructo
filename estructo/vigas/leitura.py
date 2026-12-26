"""V.1b e V.1c: leitor dos esforços do solver próprio (Fase S, S.4a) para o `EsforcoViga` da viga. Sem Qt.

A viga do edifício recebe a geometria do modelo (V.1) e os esforços do pórtico e da grelha (D-289). Este leitor junta
as barras do eixo da viga num modelo (tipo de barra "grelha_viga" ou "portico") e, para cada combinação, dá um
`DiagramaViga` nas estações das barras (`combinacoes.estacoes`: pontas, malha e os dois lados de cada carga
concentrada).

Posição: com o eixo da viga, s é a projeção do ponto físico da estação no eixo (V.1c: pórtico com a ligação no pilar,
viga fora do eixo do pilar); sem ele, a origem da barra traz o trecho (sa, sb) do eixo entre os nós e x se distribui
linearmente nele, com as pontas exatamente em sa e sb (o trecho rígido horizontal, então, é recusado). A barra no
sentido contrário ao eixo (do nó j para o nó i) tem as estações invertidas e os esforços do S.4a trocados de sinal.

Sinais (convenção da viga, `esforcos.py`: M > 0 traciona embaixo, V = dM/ds): o S.4a dá a ação da parte de x em
diante sobre a de trás, nos eixos locais. Com t a direção horizontal da barra (sentido de s crescente), z vertical para
cima e n = z × t, M = −(M_global · n), V = −(S_global · z), T = M_global · t (na grelha com eixos[2] = z: M = −My e
V = −Vz, como combinado com a frente Análise). O ELS da viga vem destes diagramas da grelha (D-287).
"""
from __future__ import annotations

import itertools
import math
import weakref
from dataclasses import replace

from estructo.analitico import apoio_da_peca as adp
from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.fundacoes.blocos import cargas as cb
from estructo.vigas.entrada import posicao_no_eixo
from estructo.vigas.esforcos import ELS_FREQ, ELS_QP, ELS_RARA, ELU, SOLVER, DiagramaViga, EsforcoViga

TIPO_DA_FINALIDADE = {cb.ELU: ELU, cb.CARACTERISTICA: ELS_RARA, cb.FREQUENTE: ELS_FREQ, cb.QUASE_PERMANENTE: ELS_QP}
GRELHA, PORTICO = "grelha_viga", "portico"
TOL_S = 1e-6                    # m


class ErroLeitura(ValueError):
    """Esforços do solver que não dão um diagrama da viga."""


def _origem(b: ct.BarraAnalitica, viga_id: str) -> ct.OrigemAnalitica:
    return next(o for o in b.origem if o.elemento_id == viga_id and o.papel == "barra")


_INDICES: dict = {}


def _indice_das_barras(snap: ct.AnalysisSnapshot) -> dict:
    """{(tipo, elemento): [(barra, 1ª origem «barra» do elemento), ...]} na ordem de `snap.barras` (PG.41: cada viga
    varria as barras do snapshot inteiro, três vezes por viga no pórtico). Guardado pela identidade do snapshot, enquanto ele vive."""
    g = _INDICES.get(id(snap))
    if g is not None and g[0]() is snap and g[1] is snap.barras:
        return g[2]
    indice: dict = {}
    for b in snap.barras:
        vistos = set()
        for o in b.origem:
            if o.papel == "barra" and o.elemento_id not in vistos:
                vistos.add(o.elemento_id)
                indice.setdefault((b.tipo, o.elemento_id), []).append((b, o))
    chave = id(snap)
    _INDICES[chave] = (weakref.ref(snap), snap.barras, indice)
    weakref.finalize(snap, _INDICES.pop, chave, None)     # o índice vai embora com o snapshot
    return indice


def barras_da_viga(snap: ct.AnalysisSnapshot, viga_id: str, tipo: str = GRELHA,
                   ocorrencia: int | None = None) -> list[ct.BarraAnalitica]:
    """Barras deformáveis da viga no modelo pedido, em ordem ao longo do eixo."""
    barras = []
    for b, o in _indice_das_barras(snap).get((tipo, viga_id), ()):
        if o.intervalo is None or (ocorrencia is not None and o.ocorrencia != ocorrencia):
            continue
        barras.append(b)
    ocorrencias = {_origem(b, viga_id).ocorrencia for b in barras}
    if len(ocorrencias) > 1:
        raise ErroLeitura(f"A viga {viga_id} aparece em {len(ocorrencias)} ocorrências: indique a ocorrência.")
    return sorted(barras, key=lambda b: _origem(b, viga_id).intervalo[0])


def _horizontal(v) -> float:
    return math.hypot(v[0], v[1])


def _global(v, eixos) -> tuple[float, float, float]:
    # PG.41: o mesmo sum() (compensado no Python 3.12+) das mesmas três parcelas, sem os geradores aninhados
    a, b, c = v[0], v[1], v[2]
    e0, e1, e2 = eixos[0], eixos[1], eixos[2]
    return (sum([a * e0[0], b * e1[0], c * e2[0]]), sum([a * e0[1], b * e1[1], c * e2[1]]),
            sum([a * e0[2], b * e1[2], c * e2[2]]))


def estacoes_da_viga(snap: ct.AnalysisSnapshot, eixos_das_barras: dict, barras: list[ct.BarraAnalitica], viga_id: str,
                     divisoes: int = 10, eixo=None) -> tuple[list[tuple[float, ct.BarraAnalitica, cm.Estacao]], dict]:
    """Estações de toda a viga com a posição s no eixo, em ordem de s (as emendas e os saltos ficam como vêm), e a
    geometria de cada barra: eixos locais, direção horizontal t no sentido de s crescente e o sinal (−1 na barra do
    nó j para o nó i em relação ao eixo).

    Posição (V.1c): com o eixo da viga (`eixo`, pontos em planta, m), s é a projeção do ponto físico da estação
    (`combinacoes.ponto_da_estacao`, no trecho deformável entre nó + offset das pontas) no eixo; é o caminho do
    pórtico com a ligação no pilar (trecho rígido horizontal) e da viga fora do eixo do pilar. Sem o eixo, x se
    distribui linearmente no intervalo (sa, sb) da origem, e o trecho rígido horizontal é recusado."""
    pontos: list[tuple[float, ct.BarraAnalitica, cm.Estacao]] = []
    geometria = {}
    for b in barras:
        o = _origem(b, viga_id)
        sinal = -1.0 if o.sentido < 0 else 1.0
        horizontal = any(off and _horizontal(snap.offset(off).vetor) > TOL_S for off in (b.offset_i, b.offset_j))
        if horizontal and eixo is None:
            raise ErroLeitura(f"Barra {b.id} da viga {viga_id} com trecho rígido horizontal (pórtico com ligação no "
                              "pilar): informe o eixo da viga para a posição das estações.")
        sa, sb = o.intervalo
        eixos = eixos_das_barras[b.id]
        e1 = eixos[0]
        h = _horizontal(e1)
        if h < 1e-9:
            raise ErroLeitura(f"Barra {b.id} da viga {viga_id} sem componente horizontal.")
        t = (sinal * e1[0] / h, sinal * e1[1] / h, 0.0)
        L = cm._comprimento(snap, b)
        geometria[b.id] = (eixos, t, sinal)
        da_barra = []
        for e in cm.estacoes(snap, b.id, divisoes):
            if eixo is not None:
                p = cm.ponto_da_estacao(snap, e)
                s_e = posicao_no_eixo(eixo, (p[0], p[1]))[0]
            else:
                frac = min(max(e.x / L, 0.0), 1.0)
                if sinal < 0:
                    frac = 1.0 - frac
                s_e = sa if frac <= 1e-9 else sb if frac >= 1.0 - 1e-9 else sa + (sb - sa) * frac
            da_barra.append((round(s_e, 9), b, e))
        pontos += da_barra[::-1] if sinal < 0 else da_barra
    if any(q[0] < p[0] - TOL_S for p, q in zip(pontos, pontos[1:])):
        raise ErroLeitura(f"Barras da viga {viga_id} sobrepostas ao longo do eixo.")
    if eixo is not None:
        pontos = _ate_o_eixo_do_apoio(snap, pontos, bracos_da_peca(snap, barras, viga_id, eixo))
    return pontos, geometria


def bracos_da_peca(snap: ct.AnalysisSnapshot, barras, viga_id: str, eixo) -> list[tuple]:
    """PRE.6b: [(s do eixo do apoio, s do ponto em que a peça assenta, lado, barra rígida, `PontaAssentada`)] da viga pré-moldada, em ordem de s.
    «inicio»: a peça sai do apoio; «fim»: chega a ele. No pórtico a ligação é o offset da ponta, e a barra rígida é None."""
    saida = []
    for p in adp.pontas_assentadas(snap, viga_id, barras):
        no_comeco = (p.ponta == "i") == (_origem(p.barra, viga_id).sentido >= 0)
        saida.append((posicao_no_eixo(eixo, p.apoio)[0], posicao_no_eixo(eixo, p.fora)[0], "inicio" if no_comeco else "fim", p.rigida, p))
    return sorted(saida, key=lambda x: (x[0], x[2] == "inicio"))


def _ate_o_eixo_do_apoio(snap, pontos: list, bracos) -> list:
    """PRE.6b (D-2838): a peça pré-moldada para no ponto em que assenta. Entre ele e o eixo do apoio o diagrama fica com o valor
    do ponto de apoio, do lado do vão: interpolar de uma peça à outra, ou ler a ponta que passa do apoio, daria um cortante
    menor do que o da peça junto ao apoio. A viga que depois da solidarização vai até o pilar (PRE.6j, D-2975) guarda assim só o peso
    próprio; os outros casos se leem na barra dela até o eixo."""
    for s_apoio, s, lado, _b, ponta in bracos:
        if ponta.trecho:
            pontos = _com_o_peso_do_ponto_de_apoio(snap, pontos, ponta, lado) if ponta.so_no_peso else pontos
        elif lado == "inicio" and s > s_apoio + TOL_S:
            k = max((i for i, p in enumerate(pontos) if p[0] <= s + TOL_S and p[0] > s_apoio + TOL_S), default=None)
            de = next((i for i, p in enumerate(pontos) if p[0] > s_apoio + TOL_S), None)
            if k is None or de is None:
                continue
            while k > de and _mesmo_ponto(pontos, k):           # a primeira estação da barra que sai do ponto de apoio
                k -= 1
            pontos = [*pontos[:de], (round(s_apoio, 9), *pontos[k][1:]), *pontos[k:]]
        elif lado == "fim" and s < s_apoio - TOL_S:
            k = min((i for i, p in enumerate(pontos) if p[0] >= s - TOL_S and p[0] < s_apoio - TOL_S), default=None)
            ate = max((i for i, p in enumerate(pontos) if p[0] < s_apoio - TOL_S), default=None)
            if k is None or ate is None:
                continue
            while k < ate and _mesmo_ponto(pontos, k + 1):
                k += 1
            pontos = [*pontos[:k + 1], (round(s_apoio, 9), *pontos[k][1:]), *pontos[ate + 1:]]
    return pontos


def _com_o_peso_do_ponto_de_apoio(snap, pontos: list, ponta, lado: str) -> list:
    """As estações entre o ponto de apoio e o pilar leem o peso próprio na barra rígida, no ponto de apoio: a reação inteira da peça, também
    com a laje que ela recebe em balanço além dele."""
    no_apoio = cm.Estacao(ponta.rigida.id, cm._comprimento(snap, ponta.rigida) if lado == "inicio" else 0.0, "esq")
    return [(s, b, replace(e, no_peso=no_apoio)) if b.id in ponta.trecho else (s, b, e) for s, b, e in pontos]


def _mesmo_ponto(pontos, k: int) -> bool:
    """As estações k − 1 e k são da mesma barra e do mesmo ponto (os dois lados de uma carga concentrada)."""
    return k > 0 and abs(pontos[k][0] - pontos[k - 1][0]) <= TOL_S and pontos[k][1] is pontos[k - 1][1]


def saltos_de_carga(pontos: list) -> tuple[int, ...]:
    """D-3125: os índices i em que as estações i e i + 1 são os dois lados de uma carga concentrada da barra (a emenda de duas barras,
    onde fica o apoio, não conta)."""
    return tuple(i for i, (p, q) in enumerate(zip(pontos, pontos[1:]))
                 if p[1] is q[1] and p[2].x == q[2].x and p[2].lado != q[2].lado)


def esforco_do_solver(snap: ct.AnalysisSnapshot, resultados: dict[str, ss.ResultadoSnapshot],
                      combinacoes: list[cm.CombinacaoAnalise], viga_id: str, tipo: str = GRELHA,
                      ocorrencia: int | None = None, divisoes: int = 10, eixo=None) -> EsforcoViga:
    """`EsforcoViga` de origem SOLVER com um diagrama por combinação (tipo pela finalidade). Os casos de cada
    combinação têm de vir do mesmo snapshot e conjunto (as recusas são as de `combinacoes.combinar`)."""
    barras = barras_da_viga(snap, viga_id, tipo, ocorrencia)
    if not barras:
        raise ErroLeitura(f"Nenhuma barra «{tipo}» da viga {viga_id} no snapshot.")
    if not combinacoes:
        raise ErroLeitura("Sem combinações.")
    avisos: list[str] = []
    conjuntos = set()
    for c in combinacoes:
        conjunto, avisos_c = cm.conferir(resultados, c)          # PG.2: as recusas, sem somar a grelha inteira
        conjuntos.add(conjunto)
        avisos += [f"{c.nome}: {a}" for a in avisos_c]
    exemplo = resultados[combinacoes[0].parcelas[0][0]]
    pontos, geometria = estacoes_da_viga(snap, exemplo.eixos, barras, viga_id, divisoes, eixo)

    cargas = saltos_de_carga(pontos)

    diagramas = []
    memo: dict = {}                    # IU.F17: o esforço de cada caso na estação, uma vez para todas as combinações
    for c in combinacoes:
        xs, ms, vs, ts = [], [], [], []
        for s, b, e in pontos:
            eixos, t, sinal = geometria[b.id]
            n_, vy, vz, tx, my, mz = cm.esforcos_combinados(snap, resultados, c, e, memo, conferida=True)
            # S.4a: ação da parte de x em diante (no sentido da barra) sobre a de trás; na barra invertida é a ação da
            # parte de trás (no sentido de s) sobre a da frente, oposta (ação e reação)
            sg = tuple(sinal * c_ for c_ in _global((n_, vy, vz), eixos))
            mg = tuple(sinal * c_ for c_ in _global((tx, my, mz), eixos))
            nrm = (-t[1], t[0], 0.0)                         # n = z × t
            xs.append(float(s))
            ms.append(float(-(mg[0] * nrm[0] + mg[1] * nrm[1])))
            vs.append(float(-sg[2]))
            ts.append(float(mg[0] * t[0] + mg[1] * t[1]))
        diagramas.append(DiagramaViga(c.nome, TIPO_DA_FINALIDADE[c.finalidade], tuple(xs), tuple(ms), tuple(vs),
                                      tuple(ts), cargas))
    ident = f"solver: snapshot {snap.hash[:12]}, conjunto {', '.join(sorted(conjuntos))}, barras «{tipo}»"
    return EsforcoViga(viga_id, SOLVER, tuple(diagramas), ident, tuple(avisos))


def das_posicoes(snap: ct.AnalysisSnapshot, resultados: dict[str, ss.ResultadoSnapshot], casos: list[str], carregadas: dict[str, set], viga_id: str,
                 tipo: str = PORTICO, ocorrencia: int | None = None, divisoes: int = 10, eixo=None) -> tuple:
    """(x, m, v, t, saltos de carga) da viga em muitos `casos` lineares de uma vez, m, v e t em matrizes casos × estações: o mesmo que o
    `esforco_do_solver` com uma combinação de fator 1 por caso. `carregadas`: {caso: as barras com carga nele}. Nas outras, o esforço
    vai da ponta à estação só pelo braço; o caso com carga na viga passa pelo `combinacoes.esforcos_em_bloco`."""
    import numpy as np
    barras = barras_da_viga(snap, viga_id, tipo, ocorrencia)
    if not barras:
        raise ErroLeitura(f"Nenhuma barra «{tipo}» da viga {viga_id} no snapshot.")
    pontos, geometria = estacoes_da_viga(snap, resultados[casos[0]].eixos, barras, viga_id, divisoes, eixo)
    qual = {b.id: i for i, b in enumerate(barras)}
    da_estacao = np.array([qual[b.id] for _s, b, _e in pontos], dtype=np.intp)
    x = np.array([e.x for _s, _b, e in pontos], dtype=float)
    f = np.array([[resultados[c].esforcos[b.id][:6] for b in barras] for c in casos], dtype=float)[:, da_estacao]
    S = np.empty_like(f)
    S[..., :4] = -f[..., :4]
    S[..., 4] = -(f[..., 4] + x * f[..., 2])
    S[..., 5] = -(f[..., 5] - x * f[..., 1])
    grupos = [(b, [e for _s, _b, e in dela]) for b, dela in itertools.groupby(pontos, key=lambda p: p[1].id)]
    preparo: dict = {}
    for i, c in enumerate(casos):
        if resultados[c].normais or not carregadas.get(c, qual.keys()).isdisjoint(qual):
            S[i] = cm.esforcos_em_bloco(snap, resultados[c], grupos, preparo)
    eixos = np.array([geometria[b.id][0] for b in barras], dtype=float)[da_estacao]
    t = np.array([geometria[b.id][1] for b in barras], dtype=float)[da_estacao]
    sinal = np.array([geometria[b.id][2] for b in barras], dtype=float)[da_estacao]
    forca = np.einsum("cei,ei->ce", S[..., :3], eixos[:, :, 2]) * sinal                       # a vertical
    mx, my = (np.einsum("cei,ei->ce", S[..., 3:], eixos[:, :, k]) * sinal for k in (0, 1))
    return (tuple(float(s) for s, _b, _e in pontos), mx * t[:, 1] - my * t[:, 0], -forca, mx * t[:, 0] + my * t[:, 1], saltos_de_carga(pontos))
