"""LP.4: hiperestático de protensão das lajes protendidas na grelha do pavimento (frente «Lajes protendidas»). Sem Qt.

O «Calcular hiperestático» do editor de lajes protendidas (EAGLPRO do TQS, levantamento de 05/12/2026 em
`lajes-protendidas/ESPECIFICACAO-EAGLPRO.md`, seção 8) grava na grelha o caso «Hiperestático de protensão» e as
combinações com o hiperestático ponderado por γp, e reprocessa a grelha. O hiperestático das lajes NÃO vai ao pórtico
(no TQS V26 os casos do pórtico ficam vazios; aqui a grelha da transferência ao pórtico não leva o caso).

Método (o SP/TQS, docs.tqs.com.br 3234, parafraseado; Lin & Burns, *Design of Prestressed Concrete Structures*, 3ª ed.,
cap. 10; Leonhardt, *Construções de concreto*, v. 5, cap. 8): a ação do cabo numa seção é N = −P e o momento
isostático M1 = P·e (e positiva acima do CG local; M positivo traciona embaixo). Em cada barra da grelha o cabo vira
reto, com P·e constante (a média ao longo da barra), e a barra recebe a curvatura livre κ0 = M1/EI
(`contrato.EngastamentoBarra`, «FORCAS» nos nós + «ENGAST» nas barras do TQS). Resolvida a grelha, o momento da barra é
M = EI·(κ − κ0) = Mtotal − M1: o hiperestático, linear entre os nós. Os deslocamentos são os reais da protensão (a
flecha da laje pelo cabo).

1. `calcular`: por RPU, a elevação completa (perfil e número de cabos do «Detalhar todas», `detalhar_rpus`) dá o
   momento isostático por metro ao longo do eixo, m1(s) = (n·P∞/b)·e(s), gravado na RPU (`RPU.hiperestatico`) com
   `hiperestatico_calculado` = verdadeiro. Mudar a RPU desliga a marca (o caso sai da grelha até recalcular).
2. `com_hiperestatico`: na montagem da grelha das lajes (`vigas.processamento.resolver_grelha`), cada barra de laje
   na direção da RPU e dentro da faixa recebe M1 = m1·(largura da faixa tributária dentro da RPU)·|cos θ|.
3. `combinacoes_com_hiperestatico`: ELU com γp desfavorável (1,2) e, repetida, favorável (0,9); serviço com 1,0
   (NBR 6118:2023, 11.7.1 e tabela 11.1; critérios `lajes_prot_gama_hiper_*`).

LP.4b (06/12/2026):
4. Hiperestático no ato: o mesmo cálculo com a força em t = 0 (média da força depois do atrito e da acomodação,
   `elevacao_rpu.forca_no_ato`), caso «Hiperestático de protensão no ato»; entra só na combinação ATOPRO, peso próprio
   + γ·hiperestático do ato (NBR 6118:2023, 17.2.4.3.2: ações do ato com γf = 1,0; γ do hiperestático no ato pelos
   critérios, padrões do TQS 1,0 desfavorável e 0,9 favorável).
5. Forças de alívio de protensão: as forças nodais do caso do hiperestático (momentos c e −c nas pontas de cada
   barra, as «FORCAS» do TQS) SEM a curvatura livre na barra (sem o «ENGAST»). Os deslocamentos são os mesmos e o
   momento das barras é o TOTAL da protensão, isostático + hiperestático (Lin & Burns, cap. 10). Fica fora das
   combinações de projeto (somaria a protensão duas vezes): só a combinação «ALÍVIO», para conferência e flecha.
6. `combinacoes_especiais`: HIPER, ATOPRO (e a favorável) e ALÍVIO, para os diagramas em planta e a lista do modo
   Elevação; não entram nas combinações da grelha (as de ELU/serviço seguem as do item 3).

LP.4c (06/12/2026, confronto com o TQS no EST-LAJE-PROT, D-1231):
7. P·e LINEAR em cada barra (M1 nos dois nós, `momentos_nas_pontas`), como o «ENGAST» do TQS (My nas pontas e o
   cortante −(My_i + My_j)/L): o hiperestático com a curvatura livre linear e o alívio com as forças nodais
   equivalentes, que somadas dão as forças verticais de desvio do cabo e o momento nas ancoragens (o FORALI).
8. `de_flecha`: as flechas usam a quase permanente com o alívio no lugar do hiperestático (o FORALI só nas combinações
   de flecha do GREELSM; o HIPER no ELU e nas tensões de serviço).
9. Ato: P0 = P∞/(1 − perda estimada) (o «Pt=0» do TQS), tração até 1,2·fct,m,j e os extremos na largura.

Hipóteses (D-1159): P∞ com a perda estimada da RPU (o «Pinf» do painel do TQS); barra fora de ±45° da direção do cabo
não recebe; a barra com parte da faixa tributária fora da RPU recebe a fração de dentro. D-1230 (LP.4b): ATOPRO só
com o peso próprio (o que o TQS grava como «ATOPRO/PP»); força do ato = média ao longo do cabo; alívio fora das
combinações de projeto.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

CASO = "Hiperestático de protensão"
TIPO = "protensão"
FAVORAVEL = " (hiperestático favorável)"
COS_MINIMO = math.cos(math.radians(45.0))       # barra fora de ±45° da direção do cabo não recebe (D-1159)
AMOSTRAS = 5                                     # pontos de Simpson para a média de m1 ao longo da barra
COMBINACAO_HIPER = "HIPER"                       # a combinação só com o hiperestático (diagramas, como no EAGLPRO)
CASO_ATO = "Hiperestático de protensão no ato"   # LP.4b: com a força em t = 0
CASO_ALIVIO = "Forças de alívio de protensão"    # LP.4b: as forças nodais sem a curvatura livre (momento total)
COMBINACAO_ATO = "ATOPRO"
COMBINACAO_ALIVIO = "ALÍVIO"
FINALIDADE_HIPER = "hiperestático"
FINALIDADE_ATO = "ato da protensão"
FINALIDADE_ALIVIO = "forças de alívio"
CASO_PESO_PROPRIO = "PP"

Ponto = tuple[float, float]


# --- 1. o momento isostático ao longo da RPU ----------------------------------------------------------------
def momento_isostatico(ev) -> tuple[list[float], list[float]]:
    """(s em m, m1 em kN·m/m) nas estações da elevação: m1 = p·e com p = n·P∞/b (kN/m) e e do CG local (positiva
    acima). Variação de altura: e medida do CG de cada trecho, então o salto P·ΔCG já está em m1."""
    p = ev.p_por_metro
    return [float(s) for s in ev.estacoes], [p * ev.excentricidade(s) for s in ev.estacoes]


@dataclass
class RpuHiperestatico:
    nome: str
    p_por_metro: float              # kN/m
    m1_max: float                   # kN·m/m, maior |m1|
    detalhada: bool


@dataclass
class ResultadoHiperestatico:
    alteracoes: list[tuple[str, dict]] = field(default_factory=list)      # (id da RPU, campos) para comandos.alterar
    rpus: list[RpuHiperestatico] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


def calcular(grelha, edificio, pavimento, central: dict, data: str = "") -> ResultadoHiperestatico:
    """«Calcular hiperestático»: os dados de cada RPU do pavimento (`RPU.hiperestatico`), em P∞ e no ato (LP.4b).
    RPU não detalhada entra com o perfil e o número de cabos do pré-dimensionamento e aviso (o LAJ_HIP_NAODET do
    TQS)."""
    from estructo.lajes import detalhar_rpus as dt
    from estructo.lajes import elevacao_rpu as el
    res = ResultadoHiperestatico()
    for rpu in pavimento.rpus:
        if len(rpu.pontos) < 2:
            continue
        try:
            _env, ev, _c = dt.elevacao_completa(grelha, edificio, pavimento, rpu, central, especiais=False)
        except Exception as erro:          # noqa: BLE001 (RPU sem laje no corte etc.: aviso, as outras seguem)
            res.avisos.append(f"{rpu.nome}: hiperestático não calculado ({erro})")
            continue
        s, m1 = momento_isostatico(ev)
        # D-1231 (decisão do Eng. Rodrigo, 06/12/2026): P·e inteiro por padrão; o fator igualaria o ≈ 0,636 do TQS
        fator = float(central.get("fator_hiperestatico", 1.0))
        m1 = [v * fator for v in m1]
        p_ato = el.forca_no_ato(ev, rpu, _c)                  # kN/m em t = 0 (LP.4b)
        detalhada = dt.detalhada(rpu)
        if not detalhada:
            res.avisos.append(f"{rpu.nome}: RPU não detalhada; hiperestático com o perfil e o número de cabos do "
                              "pré-dimensionamento («Detalhar todas» antes)")
        k_ato = p_ato / ev.p_por_metro if ev.p_por_metro > 1e-12 else 0.0
        dados = {"s": [round(x, 4) for x in s], "m1": [round(x, 4) for x in m1],
                 "p": round(ev.p_por_metro, 4), "n": int(ev.n_adotado), "data": data,
                 "p_ato": round(p_ato, 4), "m1_ato": [round(x * k_ato, 4) for x in m1]}
        res.alteracoes.append((rpu.id, {"hiperestatico": dados, "hiperestatico_calculado": True}))
        res.rpus.append(RpuHiperestatico(rpu.nome, ev.p_por_metro, max((abs(v) for v in m1), default=0.0), detalhada))
    return res


# --- 2. o caso na grelha -------------------------------------------------------------------------------------
def _projetar(pontos: list[Ponto], q: Ponto) -> tuple[float, float, Ponto] | None:
    """(s ao longo da polilinha, distância lateral com sinal (+ à esquerda), tangente) do ponto mais próximo de q;
    None fora das pontas (antes do início ou depois do fim)."""
    melhor, s0 = None, 0.0
    for i, (a, b) in enumerate(zip(pontos, pontos[1:])):
        L = math.dist(a, b)
        if L < 1e-12:
            continue
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        u = (q[0] - a[0]) * t[0] + (q[1] - a[1]) * t[1]
        primeiro, ultimo = i == 0, i == len(pontos) - 2
        if (u < -1e-9 and primeiro) or (u > L + 1e-9 and ultimo):
            s0 += L
            continue
        uc = min(max(u, 0.0), L)
        px, py = a[0] + uc * t[0], a[1] + uc * t[1]
        d = math.hypot(q[0] - px, q[1] - py)
        lado = -t[1] * (q[0] - px) + t[0] * (q[1] - py)
        if melhor is None or d < melhor[0]:
            melhor = (d, s0 + uc, math.copysign(d, lado) if d > 1e-12 else 0.0, t)
        s0 += L
    return None if melhor is None else (melhor[1], melhor[2], melhor[3])


def _interpolar(xs: list[float], ys: list[float], x: float) -> float:
    if not xs or x < xs[0] - 1e-9 or x > xs[-1] + 1e-9:
        return 0.0
    for k in range(1, len(xs)):
        if x <= xs[k] + 1e-12:
            x0, x1 = xs[k - 1], xs[k]
            return ys[k] if x1 - x0 < 1e-12 else ys[k - 1] + (ys[k] - ys[k - 1]) * (x - x0) / (x1 - x0)
    return ys[-1]


def eixo_da_rpu(rpu) -> list[Ponto]:
    """O eixo da faixa (linha de referência deslocada para o meio da largura): o mesmo das estações da envoltória."""
    from estructo.modelo import protensao_lajes as pl
    esq, dir_ = pl.deslocamentos_laterais(rpu)
    return pl.polilinha_deslocada(rpu.pontos, (esq + dir_) / 2.0)


def momento_da_barra(rpu, a: Ponto, c: Ponto, largura: float, chave: str = "m1") -> float:
    """M1 (kN·m, positivo tracionando embaixo) que a RPU dá à barra de laje de `a` a `c` com a faixa tributária
    `largura` (m): a média de m1 ao longo da barra (Simpson em `AMOSTRAS` pontos) × a largura dela dentro da RPU ×
    |cos θ| (θ entre a barra e o cabo); 0 fora de ±45° ou fora da faixa. `chave` «m1_ato»: o do ato (LP.4b)."""
    dados = getattr(rpu, "hiperestatico", None) or {}
    xs, ys = list(dados.get("s") or ()), list(dados.get(chave) or ())
    L = math.dist(a, c)
    if len(xs) < 2 or L < 1e-9:
        return 0.0
    eixo = eixo_da_rpu(rpu)
    meio = ((a[0] + c[0]) / 2.0, (a[1] + c[1]) / 2.0)
    pr = _projetar(eixo, meio)
    if pr is None:
        return 0.0
    _s, d, t = pr
    tb = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
    cos = abs(tb[0] * t[0] + tb[1] * t[1])
    if cos < COS_MINIMO:
        return 0.0
    meia = float(rpu.largura) / 2.0
    dentro = max(0.0, min(d + largura / 2.0, meia) - max(d - largura / 2.0, -meia))
    if dentro <= 1e-9:
        return 0.0
    n = AMOSTRAS - 1                                   # Simpson composto (n par)
    soma = 0.0
    for k in range(AMOSTRAS):
        q = (a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n)
        p = _projetar(eixo, q)
        v = _interpolar(xs, ys, p[0]) if p is not None else 0.0
        soma += v * (1 if k in (0, n) else (4 if k % 2 else 2))
    media = soma / (3.0 * n)
    return media * dentro * cos


def momentos_nas_pontas(rpu, a: Ponto, c: Ponto, largura: float, chave: str = "m1") -> tuple[float, float]:
    """LP.4c: (M1 na ponta `a`, M1 na ponta `c`), kN·m, da barra de laje com a faixa tributária `largura` (m): m1 nos
    dois nós (P·e LINEAR ao longo da barra, como o «ENGAST» do TQS: My nas pontas e o cortante −(My_i + My_j)/L, leitura
    do FOR0003M.GRE do EST-LAJE-PROT na LP.4b) × a largura dentro da RPU × |cos θ|, as duas pelo meio da barra; (0, 0)
    fora de ±45° ou fora da faixa. Nó fora das pontas da RPU: m1 = 0 (o cabo acaba antes)."""
    dados = getattr(rpu, "hiperestatico", None) or {}
    xs, ys = list(dados.get("s") or ()), list(dados.get(chave) or ())
    L = math.dist(a, c)
    if len(xs) < 2 or L < 1e-9:
        return 0.0, 0.0
    eixo = eixo_da_rpu(rpu)
    meio = ((a[0] + c[0]) / 2.0, (a[1] + c[1]) / 2.0)
    pr = _projetar(eixo, meio)
    if pr is None:
        return 0.0, 0.0
    _s, d, t = pr
    tb = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
    cos = abs(tb[0] * t[0] + tb[1] * t[1])
    if cos < COS_MINIMO:
        return 0.0, 0.0
    meia = float(rpu.largura) / 2.0
    dentro = max(0.0, min(d + largura / 2.0, meia) - max(d - largura / 2.0, -meia))
    if dentro <= 1e-9:
        return 0.0, 0.0

    def no(q: Ponto) -> float:
        p = _projetar(eixo, q)
        return _interpolar(xs, ys, p[0]) if p is not None else 0.0
    return no(a) * dentro * cos, no(c) * dentro * cos


def engastamentos(snap, pavimento, ato: bool = False) -> list:
    """Os `EngastamentoBarra` do caso nas barras de laje da grelha `snap` do pavimento, pelas RPUs com o hiperestático
    calculado. Vetor global = M1 × y local da barra (a curvatura livre da barra é a do momento isostático: o esforço
    My = −M interno da barra engastada vale M1, `contrato.EngastamentoBarra`). `ato`: o caso do ato (m1 em t = 0)."""
    chave, caso, prefixo = ("m1_ato", CASO_ATO, "HIPA") if ato else ("m1", CASO, "HIP")
    from estructo.analitico import contrato as ct
    from estructo.analitico.solver import snapshot as ss
    rpus = [r for r in getattr(pavimento, "rpus", []) or [] if r.hiperestatico_calculado
            and (getattr(r, "hiperestatico", None) or {}).get("s") and (getattr(r, "hiperestatico", None) or {}).get(chave)]
    if not rpus:
        return []
    lajes = {str(la.id) for la in pavimento.lajes}
    offsets = {o.id: o.vetor for o in snap.offsets}
    saida = []
    for b in snap.barras:
        if b.tipo != "grelha_laje" or not b.origem or str(b.origem[0].elemento_id) not in lajes \
                or not (b.largura_tributaria or 0) > 0:
            continue
        ni, nj = snap.no(b.no_i), snap.no(b.no_j)
        oi = offsets.get(b.offset_i, (0.0, 0.0, 0.0)) if b.offset_i else (0.0, 0.0, 0.0)
        oj = offsets.get(b.offset_j, (0.0, 0.0, 0.0)) if b.offset_j else (0.0, 0.0, 0.0)
        pa = (ni.x + oi[0], ni.y + oi[1], ni.z + oi[2])
        pc = (nj.x + oj[0], nj.y + oj[1], nj.z + oj[2])
        mi = mj = 0.0
        for r in rpus:                                  # LP.4c: P·e linear na barra (os M1 dos dois nós)
            a_, c_ = momentos_nas_pontas(r, pa[:2], pc[:2], float(b.largura_tributaria), chave)
            mi += a_
            mj += c_
        if abs(mi) < 1e-9 and abs(mj) < 1e-9:
            continue
        _x, y, _z = ss._eixos_locais(b, pa, pc)
        saida.append(ct.EngastamentoBarra(f"{prefixo}:{b.id}", caso, b.id, tuple(float(mi * v) for v in y),
                                          (ct.OrigemAnalitica(b.origem[0].elemento_id, 0, "carga", None,
                                                              b.origem[0].ocorrencia, 1, "hiperestatico_protensao"),),
                                          tuple(float(mj * v) for v in y)))
    return saida


def cargas_de_alivio(snap, engastes) -> list:
    """LP.4b/LP.4c: as forças de alívio de protensão (o «FORALI» do TQS): em cada barra com o engastamento do
    hiperestático, as forças nodais equivalentes que o solver soma para a curvatura livre (`nucleo._geometria`): o
    momento +ci no nó i e −cj no nó j e, com P·e linear na barra, o cortante d/L (d = cj − ci) nos dois nós, como
    `CargaNodal` do caso «Forças de alívio de protensão». Somadas as barras, os momentos se anulam nos nós internos
    (P·e contínuo) e ficam as forças verticais de desvio do cabo nos nós e o momento P·e nas ancoragens com e ≠ 0: a
    carga equilibrante do cabo (Lin & Burns, *Design of Prestressed Concrete Structures*, 3ª ed., cap. 10). Sem a
    curvatura livre na barra, o momento dela é o total, isostático + hiperestático. As forças no plano (FX/FY do TQS)
    não entram: a grelha não tem UX nem UY (não fletem a grelha, D-1231)."""
    from estructo.analitico import contrato as ct
    from estructo.analitico.solver import snapshot as ss
    barras = {b.id: b for b in snap.barras}
    nos = {n.id: n for n in snap.nos}
    offsets = {o.id: o.vetor for o in snap.offsets}
    forcas: dict[str, list[float]] = {}
    momentos: dict[str, list[float]] = {}
    origem: dict[str, tuple] = {}
    for e in engastes:
        b = barras[e.barra_id]
        ci = tuple(e.momento)
        cj = ci if getattr(e, "momento_j", None) is None else tuple(e.momento_j)
        for no, sinal, c in ((b.no_i, 1.0, ci), (b.no_j, -1.0, cj)):
            v = momentos.setdefault(no, [0.0, 0.0, 0.0])
            for k in range(3):
                v[k] += sinal * c[k]
            origem.setdefault(no, e.origem)
        d = tuple(cj[k] - ci[k] for k in range(3))
        if not any(abs(x) > 1e-12 for x in d):
            continue
        ni, nj = nos[b.no_i], nos[b.no_j]
        oi = offsets.get(b.offset_i, (0.0, 0.0, 0.0)) if b.offset_i else (0.0, 0.0, 0.0)
        oj = offsets.get(b.offset_j, (0.0, 0.0, 0.0)) if b.offset_j else (0.0, 0.0, 0.0)
        pa = (ni.x + oi[0], ni.y + oi[1], ni.z + oi[2])
        pc = (nj.x + oj[0], nj.y + oj[1], nj.z + oj[2])
        L = math.dist(pa, pc)
        _x, y, z = ss._eixos_locais(b, pa, pc)
        dy = sum(d[k] * y[k] for k in range(3))
        dz = sum(d[k] * z[k] for k in range(3))
        fi = tuple((-dz * y[k] + dy * z[k]) / L for k in range(3))     # `nucleo._geometria`: f[1:3] na ponta i
        for no, sinal in ((b.no_i, 1.0), (b.no_j, -1.0)):
            v = forcas.setdefault(no, [0.0, 0.0, 0.0])
            for k in range(3):
                v[k] += sinal * fi[k]
    saida = []
    for no in sorted(set(forcas) | set(momentos)):
        f = tuple(float(x) for x in forcas.get(no, (0.0, 0.0, 0.0)))
        m = tuple(float(x) for x in momentos.get(no, (0.0, 0.0, 0.0)))
        if any(abs(x) > 1e-12 for x in (*f, *m)):
            saida.append(ct.CargaNodal(f"ALI:{no}", CASO_ALIVIO, no, f, m, origem[no]))
    return saida


def com_hiperestatico(snap, pavimento):
    """A grelha com os casos «Hiperestático de protensão» (P∞), «… no ato» (t = 0) e «Forças de alívio de protensão»
    (no conjunto de rigidez dos outros casos) quando alguma RPU tem o hiperestático calculado; senão a mesma grelha.
    RPU calculada antes da LP.4b (sem o «m1_ato») fica sem o caso do ato até recalcular."""
    from estructo.analitico import contrato as ct
    eng = engastamentos(snap, pavimento)
    if not eng or not snap.casos or any(c.id == CASO for c in snap.casos):
        return snap
    conj = snap.casos[0].conjunto_id
    casos = [ct.CasoAnalise(CASO, conj, "hiperestático de protensão das lajes (LP.4)", TIPO)]
    ato = engastamentos(snap, pavimento, ato=True)
    if ato:
        casos.append(ct.CasoAnalise(CASO_ATO, conj, "hiperestático de protensão das lajes no ato, t = 0 (LP.4b)", TIPO))
    alivio = cargas_de_alivio(snap, eng)
    if alivio:
        casos.append(ct.CasoAnalise(CASO_ALIVIO, conj, "forças de alívio de protensão das lajes (LP.4b)", TIPO))
    return ct.com_hash(replace(snap, casos=(*snap.casos, *casos), engastamentos=(*snap.engastamentos, *eng, *ato),
                               cargas_nodais=(*snap.cargas_nodais, *alivio)))


def avisos(pavimento) -> list[str]:
    """RPU sem o hiperestático (nunca calculado ou desatualizado depois de mudar): a grelha segue sem ele."""
    return [f"{r.nome}: hiperestático de protensão não calculado ou desatualizado (editor de lajes protendidas › "
            "Calcular hiperestático); a grelha segue sem ele" for r in getattr(pavimento, "rpus", []) or []
            if len(r.pontos) >= 2 and not r.hiperestatico_calculado]


# --- 3. combinações ---------------------------------------------------------------------------------------------
def combinacoes_com_hiperestatico(combs, gama_desfavoravel: float = 1.2, gama_favoravel: float = 0.9) -> list:
    """Cada combinação com o hiperestático (NBR 6118:2023, 11.7.1 e tabela 11.1): ELU com γp desfavorável no mesmo
    nome e repetida com γp favorável (nome + « (hiperestático favorável)», no fim das de ELU); serviço com 1,0."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    saida, favoraveis = [], []
    for c in combs:
        if c.finalidade == cb.ELU:
            saida.append(replace(c, parcelas=(*c.parcelas, (CASO, gama_desfavoravel)),
                                 regra=c.regra + "; hiperestático com γp desfavorável (11.7.1)"))
            favoraveis.append(cm.CombinacaoAnalise(c.nome + FAVORAVEL, c.finalidade,
                                                   (*c.parcelas, (CASO, gama_favoravel)),
                                                   c.regra + "; hiperestático com γp favorável (11.7.1)"))
        else:
            saida.append(replace(c, parcelas=(*c.parcelas, (CASO, 1.0))))
    k = max((i for i, c in enumerate(saida) if c.finalidade == cb.ELU), default=len(saida) - 1) + 1
    return saida[:k] + favoraveis + saida[k:]


def combinacoes_especiais(casos, gama_ato_desfavoravel: float = 1.0, gama_ato_favoravel: float = 0.9) -> list:
    """LP.4b: as combinações dos diagramas em planta e da lista do modo Elevação que não são de projeto, como as do
    EAGLPRO: HIPER (hiperestático em P∞), ATOPRO (peso próprio + γ·hiperestático no ato, NBR 6118:2023, 17.2.4.3.2,
    ações do ato com γf = 1,0; com γ favorável repetida) e ALÍVIO (forças de alívio: o momento total da protensão).
    Só as dos casos que existem em `casos` (nomes dos casos resolvidos)."""
    from estructo.analitico import combinacoes as cm
    casos = set(casos)
    saida = []
    if CASO in casos:
        saida.append(combinacao_hiper())
    if CASO_PESO_PROPRIO in casos:
        if CASO_ATO in casos:
            for nome, g in ((COMBINACAO_ATO, gama_ato_desfavoravel), (COMBINACAO_ATO + FAVORAVEL, gama_ato_favoravel)):
                saida.append(cm.CombinacaoAnalise(nome, FINALIDADE_ATO, ((CASO_PESO_PROPRIO, 1.0), (CASO_ATO, g)),
                                                  "ato da protensão: peso próprio + hiperestático no ato (17.2.4.3.2)"))
        else:
            saida.append(cm.CombinacaoAnalise(COMBINACAO_ATO, FINALIDADE_ATO, ((CASO_PESO_PROPRIO, 1.0),),
                                              "ato da protensão: peso próprio (17.2.4.3.2)"))
    if CASO_ALIVIO in casos:
        saida.append(cm.CombinacaoAnalise(COMBINACAO_ALIVIO, FINALIDADE_ALIVIO, ((CASO_ALIVIO, 1.0),),
                                          "forças de alívio de protensão (momento total do cabo)"))
    return saida


def de_flecha(c):
    """LP.4c: a combinação `c` para as FLECHAS: o hiperestático trocado pelas forças de alívio, com o mesmo fator. No
    TQS (COMBPROT.DAT, grupo LAJEPRO do GREELSM, leitura da LP.4b) o FORALI só entra nas combinações de flecha (PP +
    FORALI no ato, PRMFAL, CFREQ, DIFER com 1,3 e LENTA com 2,5) e o HIPER nas de ELU e nas de tensão do ELS. Os
    deslocamentos dos dois casos são os mesmos (a mesma ação), mas o momento do alívio é o total da protensão, o que
    decide a fissuração (Branson) da grelha não linear. Na fluência, o alívio leva o (1 + αf) das permanentes (o TQS usa
    2,5 contra 2,3 do PP: hipótese D-1231). Sem o hiperestático, a mesma combinação."""
    if c is None or not any(caso == CASO for caso, _f in c.parcelas):
        return c
    return replace(c, parcelas=tuple((CASO_ALIVIO if caso == CASO else caso, f) for caso, f in c.parcelas))


def qp_de_flecha(combinacoes):
    """A quase permanente da grelha para as flechas (`de_flecha`), ou None."""
    from estructo.fundacoes.blocos import cargas as cb
    return de_flecha(next((c for c in combinacoes if c.finalidade == cb.QUASE_PERMANENTE), None))


def combinacao_hiper():
    """A combinação só com o hiperestático (γ = 1), para os diagramas em planta (a «HIPER» do EAGLPRO)."""
    from estructo.analitico import combinacoes as cm
    return cm.CombinacaoAnalise(COMBINACAO_HIPER, FINALIDADE_HIPER, ((CASO, 1.0),), "hiperestático de protensão")


def gamas(projeto, edificio, pavimento) -> tuple[float, float]:
    """(γp desfavorável, γp favorável) do hiperestático pelos critérios (escritório, edifício ou pavimento)."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()

    def v(chave):
        return float(cr.valor_efetivo(f"lajes_prot_{chave}", crit, getattr(edificio, "norma", ""),
                                      edificio=getattr(edificio, "id", None),
                                      pavimento=getattr(pavimento, "id", None)).valor)
    return v("gama_hiper_desfavoravel"), v("gama_hiper_favoravel")


def gamas_ato(central: dict) -> tuple[float, float]:
    """(γ desfavorável, γ favorável) do hiperestático no ato pelos critérios (padrões do TQS 1,0 e 0,9)."""
    return (float(central.get("gama_hiper_ato_desfavoravel", 1.0)),
            float(central.get("gama_hiper_ato_favoravel", 0.9)))
