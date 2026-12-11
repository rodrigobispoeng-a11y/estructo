"""FR.4c2: o negativo da laje junto da viga de desnível, para o estribo da viga (procedimento França 9504, D-1167).

Na viga entre duas lajes com topos diferentes, o negativo de continuidade não passa reto de uma laje à outra (FR.4c1,
D-1166: duas barras ancoradas na viga); o momento passa de um topo ao outro pela alma da viga, que trabalha como uma
laje vertical de espessura bw. A armadura dessa flexão («As(bw)» do procedimento) vai num ramo do estribo, somada à da
cortante e à da torção (`dimensionamento.estribos_com_acao_local`, a mesma soma da ação local da FR.3a).

O momento por metro sai da grelha do pavimento pela regra das lajes (`lajes.esforcos.momentos`, D-440): nas barras de
laje perpendiculares à viga, as estações a até meia largura da viga mais uma malha do eixo, m = M/b (b = largura
tributária), o maior negativo das combinações de ELU. Aqui por estação ao longo do eixo da viga, para o dimensionamento
tomar o maior de cada vão. Só a laje maciça (a treliçada e a nervurada não separam o negativo, D-1166). Unidades:
kN, m; m_d em kN·m/m. Sem Qt.
"""
from __future__ import annotations

import math
from typing import Sequence

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import esforcos as es

SENO_PERPENDICULAR = 0.70        # |sen| do ângulo barra × eixo a partir do qual a barra de laje cruza a viga (≥ 45°)


def _projecao(eixo: Sequence[tuple[float, float]], p) -> tuple[float, float, float]:
    """(s no eixo, distância com sinal: + à esquerda do sentido do eixo, ângulo do trecho) do ponto do eixo mais perto
    de p."""
    melhor, resp = math.inf, (0.0, 0.0, 0.0)
    acumulado = 0.0
    for a, b in zip(eixo, eixo[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        comp = math.hypot(dx, dy)
        if comp <= 1e-9:
            continue
        t = max(0.0, min(comp, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / comp))
        q = (a[0] + dx * t / comp, a[1] + dy * t / comp)
        d = math.dist(q, (p[0], p[1]))
        if d < melhor - 1e-12:
            lado = (dx * (p[1] - a[1]) - dy * (p[0] - a[0])) / comp
            melhor, resp = d, (acumulado + t, lado, math.atan2(dy, dx))
        acumulado += comp
    return resp


def _alem_das_pontas(eixo: Sequence[tuple[float, float]], p, tol: float = 1e-3) -> bool:
    """True se o ponto p fica além de uma ponta do eixo (antes do primeiro ponto ou depois do último, ao longo do
    trecho da ponta). `_projecao` prende a projeção na ponta, e uma laje que continua depois do fim da viga (a laje do
    vão vizinho, na mesma linha) parecia junto dela, dos dois lados, só em s = 0 ou s = comprimento (CAL.1, D-1734)."""
    (ax, ay), (bx, by) = eixo[0], eixo[1]
    if (p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay) < -tol * math.hypot(bx - ax, by - ay):
        return True
    (ax, ay), (bx, by) = eixo[-2], eixo[-1]
    return (p[0] - bx) * (bx - ax) + (p[1] - by) * (by - ay) > tol * math.hypot(bx - ax, by - ay)


def momentos_no_desnivel(proc, eixo: Sequence[tuple[float, float]], b: float, topos: dict[str, float],
                         minimo: float, malha: float) -> tuple[tuple[float, float], ...]:
    """((s, m_d), ...) em m e kN·m/m, ao longo do eixo (em planta) da viga de largura `b`: as estações das barras de
    laje junto da viga onde do OUTRO lado há laje com topo diferente de pelo menos `minimo` (m; > 1 mm). `topos`: id da
    laje maciça → topo (m, positivo para baixo: nível auxiliar + rebaixo); laje fora dele não conta. `proc`: a grelha
    resolvida (`vigas.processamento.ProcessamentoGrelha`); `malha`: espaçamento da malha da laje maciça, m."""
    if len(eixo) < 2 or not topos:
        return ()
    snap = proc.snapshot
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    if not elu:
        return ()
    for c in elu:
        cm.conferir(proc.resultados, c)
    casos = sorted({caso for c in elu for caso, _f in c.parcelas})
    alcance = b / 2.0 + malha + 1e-6
    comp = sum(math.dist(p, q) for p, q in zip(eixo, eixo[1:]))
    pontos = []                            # (s, lado ±1, laje, m_d ≥ 0)
    faixa: dict[tuple[str, int], list[float]] = {}   # (laje, lado) → [s mín, s máx] das estações junto da viga
    for barra in snap.barras:
        if (barra.tipo != "grelha_laje" or not barra.origem or (barra.largura_tributaria or 0) <= 0
                or es._direcao(barra) is None):
            continue                       # só as barras da malha, como `lajes.esforcos` (a diagonal do canto, não)
        laje = barra.origem[0].elemento_id
        if laje not in topos:
            continue
        ni, nj = snap.no(barra.no_i), snap.no(barra.no_j)
        meio = ((ni.x + nj.x) / 2.0, (ni.y + nj.y) / 2.0)
        s_m, lado_m, ang = _projecao(eixo, meio)
        if abs(lado_m) > alcance + math.hypot(nj.x - ni.x, nj.y - ni.y):
            continue                       # barra longe da viga: nem calcula as estações
        if abs(math.sin(math.atan2(nj.y - ni.y, nj.x - ni.x) - ang)) < SENO_PERPENDICULAR:
            continue                       # barra paralela à viga: não leva o negativo dela
        lado = 1 if lado_m > 0 else -1
        largura = float(barra.largura_tributaria)
        ests = cm.estacoes(snap, barra.id)
        por_caso = {caso: cm.esforcos_nas_estacoes(snap, proc.resultados[caso], barra.id, ests) for caso in casos}
        for k, e in enumerate(ests):
            p = cm.ponto_da_estacao(snap, e)
            s, dist, _a = _projecao(eixo, p)
            if abs(dist) > alcance or s < -1e-6 or s > comp + 1e-6 or _alem_das_pontas(eixo, p):
                continue                   # D-1734: a estação além da ponta da viga não está junto dela
            my = {caso: float(por_caso[caso][k][4]) for caso in casos}
            # m > 0 traciona embaixo (M = −My, `lajes.esforcos`): o negativo é −m = Σ f·My / b
            md = max(sum(f * my[caso] for caso, f in c.parcelas) / largura for c in elu)
            f = faixa.setdefault((laje, lado), [s, s])
            f[0], f[1] = min(f[0], s), max(f[1], s)
            if md > 0.0:
                pontos.append((s, lado, laje, md))
    saida: dict[float, float] = {}         # s → o maior m_d ali (as duas lajes e as estações repetidas)
    for s, lado, laje, md in pontos:
        for (outra, lado_o), (s0, s1) in faixa.items():
            desnivel = abs(topos[laje] - topos[outra])
            if (lado_o == -lado and desnivel > 1e-3 and desnivel >= minimo - 1e-9
                    and s0 - malha - 1e-6 <= s <= s1 + malha + 1e-6):
                k = round(s, 4)
                saida[k] = max(saida.get(k, 0.0), md)
                break
    return tuple(sorted(saida.items()))


def minima(projeto, edificio, viga) -> bool:
    """Critério `vigas_desnivel_laje_minima` (D-1167)."""
    from estructo import criterios as cr
    return bool(cr.valor_efetivo("vigas_desnivel_laje_minima", getattr(projeto, "criterios", ()) or (), edificio.norma,
                                 edificio=edificio.id, elemento=viga.id).valor)


def do_pavimento(proc, projeto, edificio, pavimento, viga, eixo, inclinacao: float = 0.0
                 ) -> tuple[tuple[float, float], ...]:
    """As estações (s, m_d) da viga pelos critérios (`vigas_desnivel_laje_*`, `grelha_espacamento_macica`); vazio com
    o critério desligado. `eixo` em planta; com a viga em rampa, s em verdadeira grandeza (como o `VigaEntrada`)."""
    from estructo import criterios as cr
    from estructo.modelo import desnivel_do_nivel
    crit = getattr(projeto, "criterios", ()) or ()

    def v(chave):
        return cr.valor_efetivo(chave, crit, edificio.norma, edificio=edificio.id, elemento=viga.id).valor
    if not bool(v("vigas_desnivel_laje_estribo")):
        return ()
    topos = {la.id: desnivel_do_nivel(pavimento, getattr(la, "nivel_auxiliar", 0)) + float(la.rebaixo or 0.0)
             for la in pavimento.lajes if la.tipo == "Maciça" and getattr(la, "nervura", None) is None}
    if len(set(round(t, 4) for t in topos.values())) < 2:
        return ()                          # todas as lajes no mesmo topo: nenhuma viga de desnível
    malha = float(cr.valor_efetivo("grelha_espacamento_macica", crit, edificio.norma, edificio=edificio.id,
                                   pavimento=pavimento.id).valor)
    est = momentos_no_desnivel(proc, eixo, float(viga.b), topos, float(v("vigas_desnivel_laje_minimo")), malha)
    if inclinacao:
        k = 1.0 / math.cos(inclinacao)
        est = tuple((s * k, md) for s, md in est)
    return est
