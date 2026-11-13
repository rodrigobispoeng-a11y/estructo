"""V.1b: leitor dos esforços do solver próprio (Fase S, S.4a) para o `EsforcoViga` da viga. Sem Qt.

A viga do edifício recebe a geometria do modelo (V.1) e os esforços do pórtico e da grelha (D-289). Este leitor junta
as barras do eixo da viga num modelo (tipo de barra "grelha_viga" ou "portico") e, para cada combinação, dá um
`DiagramaViga` nas estações das barras (`combinacoes.estacoes`: pontas, malha e os dois lados de cada carga
concentrada).

Posição: a origem da barra traz o trecho (sa, sb) do eixo da viga entre os nós (sentido do nó i ao j), e x da estação
se distribui linearmente nele; as pontas caem exatamente em sa e sb, para as emendas entre barras coincidirem. Barra
com trecho rígido horizontal (ligação no pilar do pórtico, viga excêntrica) e barra no sentido contrário ao eixo são
recusadas até o V.1c; o trecho rígido vertical (altura da viga) não muda a posição.

Sinais (convenção da viga, `esforcos.py`: M > 0 traciona embaixo, V = dM/ds): o S.4a dá a ação da parte de x em
diante sobre a de trás, nos eixos locais. Com t a direção horizontal da barra (sentido de s crescente), z vertical para
cima e n = z × t, M = −(M_global · n), V = −(S_global · z), T = M_global · t (na grelha com eixos[2] = z: M = −My e
V = −Vz, como combinado com a frente Análise). O ELS da viga vem destes diagramas da grelha (D-287).
"""
from __future__ import annotations

import math

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.fundacoes.blocos import cargas as cb
from estructo.vigas.esforcos import ELS_FREQ, ELS_QP, ELS_RARA, ELU, SOLVER, DiagramaViga, EsforcoViga

TIPO_DA_FINALIDADE = {cb.ELU: ELU, cb.CARACTERISTICA: ELS_RARA, cb.FREQUENTE: ELS_FREQ, cb.QUASE_PERMANENTE: ELS_QP}
GRELHA, PORTICO = "grelha_viga", "portico"
TOL_S = 1e-6                    # m


class ErroLeitura(ValueError):
    """Esforços do solver que não dão um diagrama da viga."""


def _origem(b: ct.BarraAnalitica, viga_id: str) -> ct.OrigemAnalitica:
    return next(o for o in b.origem if o.elemento_id == viga_id and o.papel == "barra")


def barras_da_viga(snap: ct.AnalysisSnapshot, viga_id: str, tipo: str = GRELHA,
                   ocorrencia: int | None = None) -> list[ct.BarraAnalitica]:
    """Barras deformáveis da viga no modelo pedido, em ordem ao longo do eixo."""
    barras = []
    for b in snap.barras:
        if b.tipo != tipo:
            continue
        o = next((o for o in b.origem if o.elemento_id == viga_id and o.papel == "barra"), None)
        if o is None or o.intervalo is None or (ocorrencia is not None and o.ocorrencia != ocorrencia):
            continue
        barras.append(b)
    ocorrencias = {_origem(b, viga_id).ocorrencia for b in barras}
    if len(ocorrencias) > 1:
        raise ErroLeitura(f"A viga {viga_id} aparece em {len(ocorrencias)} ocorrências: indique a ocorrência.")
    return sorted(barras, key=lambda b: _origem(b, viga_id).intervalo[0])


def _horizontal(v) -> float:
    return math.hypot(v[0], v[1])


def _global(v, eixos) -> tuple[float, float, float]:
    return tuple(sum(v[k] * eixos[k][g] for k in range(3)) for g in range(3))


def estacoes_da_viga(snap: ct.AnalysisSnapshot, eixos_das_barras: dict, barras: list[ct.BarraAnalitica], viga_id: str,
                     divisoes: int = 10) -> tuple[list[tuple[float, ct.BarraAnalitica, cm.Estacao]], dict]:
    """Estações de toda a viga com a posição s no eixo, barra a barra em ordem de s (sem reordenar: as emendas e os
    saltos ficam como vêm), e a geometria de cada barra (eixos locais, direção horizontal t)."""
    pontos: list[tuple[float, ct.BarraAnalitica, cm.Estacao]] = []
    geometria = {}
    for b in barras:
        o = _origem(b, viga_id)
        if o.sentido < 0:
            raise ErroLeitura(f"Barra {b.id} da viga {viga_id} no sentido contrário ao eixo: não tratada (V.1c).")
        for off in (b.offset_i, b.offset_j):
            if off and _horizontal(snap.offset(off).vetor) > TOL_S:
                raise ErroLeitura(f"Barra {b.id} da viga {viga_id} com trecho rígido horizontal (pórtico com "
                                  "ligação no pilar): posição ao longo do eixo ainda não tratada (V.1c).")
        sa, sb = o.intervalo
        eixos = eixos_das_barras[b.id]
        e1 = eixos[0]
        h = _horizontal(e1)
        if h < 1e-9:
            raise ErroLeitura(f"Barra {b.id} da viga {viga_id} sem componente horizontal.")
        t = (e1[0] / h, e1[1] / h, 0.0)
        L = cm._comprimento(snap, b)
        geometria[b.id] = (eixos, t)
        for e in cm.estacoes(snap, b.id, divisoes):
            frac = min(max(e.x / L, 0.0), 1.0)
            s_e = sa if frac <= 1e-9 else sb if frac >= 1.0 - 1e-9 else sa + (sb - sa) * frac
            pontos.append((round(s_e, 9), b, e))
    if any(q[0] < p[0] - TOL_S for p, q in zip(pontos, pontos[1:])):
        raise ErroLeitura(f"Barras da viga {viga_id} sobrepostas ao longo do eixo.")
    return pontos, geometria


def esforco_do_solver(snap: ct.AnalysisSnapshot, resultados: dict[str, ss.ResultadoSnapshot],
                      combinacoes: list[cm.CombinacaoAnalise], viga_id: str, tipo: str = GRELHA,
                      ocorrencia: int | None = None, divisoes: int = 10) -> EsforcoViga:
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
        rc = cm.combinar(resultados, c)
        conjuntos.add(rc.conjunto)
        avisos += [f"{c.nome}: {a}" for a in rc.avisos]
    exemplo = resultados[combinacoes[0].parcelas[0][0]]
    pontos, geometria = estacoes_da_viga(snap, exemplo.eixos, barras, viga_id, divisoes)

    diagramas = []
    for c in combinacoes:
        xs, ms, vs, ts = [], [], [], []
        for s, b, e in pontos:
            eixos, t = geometria[b.id]
            n_, vy, vz, tx, my, mz = cm.esforcos_combinados(snap, resultados, c, e)
            sg = _global((n_, vy, vz), eixos)
            mg = _global((tx, my, mz), eixos)
            nrm = (-t[1], t[0], 0.0)                         # n = z × t
            xs.append(float(s))
            ms.append(float(-(mg[0] * nrm[0] + mg[1] * nrm[1])))
            vs.append(float(-sg[2]))
            ts.append(float(mg[0] * t[0] + mg[1] * t[1]))
        diagramas.append(DiagramaViga(c.nome, TIPO_DA_FINALIDADE[c.finalidade], tuple(xs), tuple(ms), tuple(vs),
                                      tuple(ts)))
    ident = f"solver: snapshot {snap.hash[:12]}, conjunto {', '.join(sorted(conjuntos))}, barras «{tipo}»"
    return EsforcoViga(viga_id, SOLVER, tuple(diagramas), ident, tuple(avisos))
