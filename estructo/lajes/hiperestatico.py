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

Hipóteses (D-1159): P∞ com a perda estimada da RPU (o «Pinf» do painel do TQS); barra fora de ±45° da direção do cabo
não recebe; a barra com parte da faixa tributária fora da RPU recebe a fração de dentro; só o hiperestático em
P∞ (o do ato, P0, fica para quando entrarem as combinações ATOPRO); o caso «Forças de alívio de protensão» do TQS não
foi reproduzido (os deslocamentos do caso já são os da protensão inteira).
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
    """«Calcular hiperestático»: os dados de cada RPU do pavimento (`RPU.hiperestatico`). RPU não detalhada entra com
    o perfil e o número de cabos do pré-dimensionamento e aviso (o LAJ_HIP_NAODET do TQS)."""
    from estructo.lajes import detalhar_rpus as dt
    res = ResultadoHiperestatico()
    for rpu in pavimento.rpus:
        if len(rpu.pontos) < 2:
            continue
        try:
            _env, ev, _c = dt.elevacao_completa(grelha, edificio, pavimento, rpu, central)
        except Exception as erro:          # noqa: BLE001 (RPU sem laje no corte etc.: aviso, as outras seguem)
            res.avisos.append(f"{rpu.nome}: hiperestático não calculado ({erro})")
            continue
        s, m1 = momento_isostatico(ev)
        detalhada = dt.detalhada(rpu)
        if not detalhada:
            res.avisos.append(f"{rpu.nome}: RPU não detalhada; hiperestático com o perfil e o número de cabos do "
                              "pré-dimensionamento («Detalhar todas» antes)")
        dados = {"s": [round(x, 4) for x in s], "m1": [round(x, 4) for x in m1],
                 "p": round(ev.p_por_metro, 4), "n": int(ev.n_adotado), "data": data}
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


def momento_da_barra(rpu, a: Ponto, c: Ponto, largura: float) -> float:
    """M1 (kN·m, positivo tracionando embaixo) que a RPU dá à barra de laje de `a` a `c` com a faixa tributária
    `largura` (m): a média de m1 ao longo da barra (Simpson em `AMOSTRAS` pontos) × a largura dela dentro da RPU ×
    |cos θ| (θ entre a barra e o cabo); 0 fora de ±45° ou fora da faixa."""
    dados = getattr(rpu, "hiperestatico", None) or {}
    xs, ys = list(dados.get("s") or ()), list(dados.get("m1") or ())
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


def engastamentos(snap, pavimento) -> list:
    """Os `EngastamentoBarra` do caso nas barras de laje da grelha `snap` do pavimento, pelas RPUs com o hiperestático
    calculado. Vetor global = M1 × y local da barra (a curvatura livre da barra é a do momento isostático: o esforço
    My = −M interno da barra engastada vale M1, `contrato.EngastamentoBarra`)."""
    from estructo.analitico import contrato as ct
    from estructo.analitico.solver import snapshot as ss
    rpus = [r for r in getattr(pavimento, "rpus", []) or [] if r.hiperestatico_calculado
            and (getattr(r, "hiperestatico", None) or {}).get("s")]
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
        m = sum(momento_da_barra(r, pa[:2], pc[:2], float(b.largura_tributaria)) for r in rpus)
        if abs(m) < 1e-9:
            continue
        _x, y, _z = ss._eixos_locais(b, pa, pc)
        saida.append(ct.EngastamentoBarra(f"HIP:{b.id}", CASO, b.id, tuple(float(m * v) for v in y),
                                          (ct.OrigemAnalitica(b.origem[0].elemento_id, 0, "carga", None,
                                                              b.origem[0].ocorrencia, 1, "hiperestatico_protensao"),)))
    return saida


def com_hiperestatico(snap, pavimento):
    """A grelha com o caso «Hiperestático de protensão» (no conjunto de rigidez dos outros casos) quando alguma RPU
    tem o hiperestático calculado; senão a mesma grelha."""
    from estructo.analitico import contrato as ct
    eng = engastamentos(snap, pavimento)
    if not eng or not snap.casos or any(c.id == CASO for c in snap.casos):
        return snap
    caso = ct.CasoAnalise(CASO, snap.casos[0].conjunto_id, "hiperestático de protensão das lajes (LP.4)", TIPO)
    return ct.com_hash(replace(snap, casos=(*snap.casos, caso), engastamentos=(*snap.engastamentos, *eng)))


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


def combinacao_hiper():
    """A combinação só com o hiperestático (γ = 1), para os diagramas em planta (a «HIPER» do EAGLPRO)."""
    from estructo.analitico import combinacoes as cm
    return cm.CombinacaoAnalise(COMBINACAO_HIPER, "hiperestático", ((CASO, 1.0),), "hiperestático de protensão")


def gamas(projeto, edificio, pavimento) -> tuple[float, float]:
    """(γp desfavorável, γp favorável) do hiperestático pelos critérios (escritório, edifício ou pavimento)."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()

    def v(chave):
        return float(cr.valor_efetivo(f"lajes_prot_{chave}", crit, getattr(edificio, "norma", ""),
                                      edificio=getattr(edificio, "id", None),
                                      pavimento=getattr(pavimento, "id", None)).valor)
    return v("gama_hiper_desfavoravel"), v("gama_hiper_favoravel")
