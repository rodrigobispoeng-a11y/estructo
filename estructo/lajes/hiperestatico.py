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

import bisect
import math
from dataclasses import dataclass, field, replace

from estructo.lajes import esforcos_rpu as er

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
def momento_isostatico(ev, rpu=None) -> tuple[list[float], list[float]]:
    """(s em m, m1 em kN·m/m) nas estações da elevação: m1 = p·e com p = n·P∞/b (kN/m) e e do CG local (positiva
    acima). Variação de altura: e medida do CG de cada trecho, então o salto P·ΔCG já está em m1.
    VI.10b3e (D-1664): RPU importada do TQS sem mudança (`protensao_lajes.forca_do_tqs`): P∞(x) ponto a ponto, a força
    que o EAGLPRO gravou no RPU-DAT, como o «ENGAST» do TQS (OBRA-3: My = P∞(x)·e(x) nas barras da V901).
    D-2595: nela, e(x) vem de retas entre os pontos da tabela do cabo, também como o «ENGAST» do TQS, e não da curva suave
    da elevação. D-2999: com a excentricidade gravada pelo TQS (medida do CG da seção dele), é ela que vale; a do CG da seção do
    Estructo fica para a RPU importada antes disso."""
    p = ev.p_por_metro
    estacoes = [float(s) for s in ev.estacoes]
    from estructo.modelo import protensao_lajes as pl
    tqs = pl.forca_do_tqs(rpu) if rpu is not None else None
    if tqs is not None and len(tqs.get("x") or ()) >= 2 and len(tqs.get("pinf") or ()) == len(tqs["x"]):
        n_b = ev.n_adotado / ev.largura
        if len(tqs.get("e") or ()) == len(tqs["x"]):          # D-2999: a excentricidade do próprio TQS
            estacoes = sorted(set(estacoes) | {float(x) for x in tqs["x"] if estacoes[0] < x < estacoes[-1]})
            return estacoes, [n_b * _interpolar_dentro(tqs["x"], tqs["pinf"], s) * _interpolar_dentro(tqs["x"], tqs["e"], s)
                              for s in estacoes]
        pontos = [(float(q[0]) / 100.0, float(q[1]) / 100.0) for q in rpu.perfil]      # (s, z do cabo) em m
        xs, zs = [q[0] for q in pontos], [q[1] for q in pontos]

        def e(s):
            reta = _interpolar_dentro(xs, zs, s) - ev.cabo.z(s * 100.0) / 100.0 if len(xs) >= 2 else 0.0
            return ev.excentricidade(s) + reta
        # os pontos da tabela entram como estações: a reta quebra neles
        estacoes = sorted(set(estacoes) | {round(x, 4) for x in xs if estacoes[0] < x < estacoes[-1]})
        return estacoes, [n_b * _interpolar_dentro(tqs["x"], tqs["pinf"], s) * e(s) for s in estacoes]
    return estacoes, [p * ev.excentricidade(s) for s in estacoes]


def _interpolar_dentro(xs, ys, x: float) -> float:
    """Interpolação linear com as pontas repetidas fora do intervalo."""
    if x <= xs[0]:
        return float(ys[0])
    if x >= xs[-1]:
        return float(ys[-1])
    return _interpolar(list(xs), list(ys), x)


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


@er.campos_guardados()          # RR.19: as RPUs da mesma grelha reaproveitam os campos de momento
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
        s, m1 = momento_isostatico(ev, rpu)
        # D-1231: P·e inteiro (o ≈ 0,636 do TQS era a parte das lajes com a viga de borda na faixa: `_repartir_pela_inercia`)
        fator = float(central.get("fator_hiperestatico", 1.0))
        por_inercia = float(central.get("hiper_por_inercia", 1.0)) >= 0.5      # D-1231: como o TQS
        m1 = [v * fator for v in m1]
        p_ato = el.forca_no_ato(ev, rpu, _c)                  # kN/m em t = 0 (LP.4b)
        detalhada = dt.detalhada(rpu)
        if not detalhada:
            res.avisos.append(f"{rpu.nome}: RPU não detalhada; hiperestático com o perfil e o número de cabos do "
                              "pré-dimensionamento («Detalhar todas» antes)")
        k_ato = p_ato / ev.p_por_metro if ev.p_por_metro > 1e-12 else 0.0
        dados = {"s": [round(x, 4) for x in s], "m1": [round(x, 4) for x in m1],
                 "p": round(ev.p_por_metro, 4), "n": int(ev.n_adotado), "data": data,
                 "p_ato": round(p_ato, 4), "m1_ato": [round(x * k_ato, 4) for x in m1], "por_inercia": por_inercia}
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


def _m1_nas_pontas(rpu, a: Ponto, c: Ponto, chave: str, eixo: list[Ponto] | None = None):
    """(m1 em `a`, m1 em `c`, distância lateral do meio da barra ao eixo da faixa, |cos θ|) da RPU na barra de `a` a
    `c`, ou None (sem dados, fora das pontas da RPU ou fora de ±45° da direção do cabo). `eixo`: o `eixo_da_rpu(rpu)`,
    quando quem chama já o tem (RR.23)."""
    dados = getattr(rpu, "hiperestatico", None) or {}
    xs, ys = list(dados.get("s") or ()), list(dados.get(chave) or ())
    L = math.dist(a, c)
    if len(xs) < 2 or L < 1e-9:
        return None
    if eixo is None:
        eixo = eixo_da_rpu(rpu)
    meio = ((a[0] + c[0]) / 2.0, (a[1] + c[1]) / 2.0)
    pr = _projetar(eixo, meio)
    if pr is None:
        return None
    _s, d, t = pr
    tb = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
    cos = abs(tb[0] * t[0] + tb[1] * t[1])
    if cos < COS_MINIMO:
        return None

    def no(q: Ponto) -> float:
        p = _projetar(eixo, q)
        return _interpolar(xs, ys, p[0]) if p is not None else 0.0
    return no(a), no(c), d, cos


def momentos_nas_pontas(rpu, a: Ponto, c: Ponto, largura: float, chave: str = "m1", r=False) -> tuple[float, float]:
    """LP.4c: (M1 na ponta `a`, M1 na ponta `c`), kN·m, da barra de laje com a faixa tributária `largura` (m): m1 nos
    dois nós (P·e LINEAR ao longo da barra, como o «ENGAST» do TQS: My nas pontas e o cortante −(My_i + My_j)/L, leitura
    do FOR0003M.GRE do EST-LAJE-PROT na LP.4b) × a largura dentro da RPU × |cos θ|, as duas pelo meio da barra; (0, 0)
    fora de ±45° ou fora da faixa. Nó fora das pontas da RPU: m1 = 0 (o cabo acaba antes). `r`: o
    `_m1_nas_pontas(rpu, a, c, chave)`, quando quem chama já o tem (RR.23)."""
    if r is False:
        r = _m1_nas_pontas(rpu, a, c, chave)
    if r is None:
        return 0.0, 0.0
    m_a, m_c, d, cos = r
    meia = float(rpu.largura) / 2.0
    dentro = max(0.0, min(d + largura / 2.0, meia) - max(d - largura / 2.0, -meia))
    if dentro <= 1e-9:
        return 0.0, 0.0
    return m_a * dentro * cos, m_c * dentro * cos


def momentos_na_viga(rpu, a: Ponto, c: Ponto, chave: str = "m1",
                     eixo: list[Ponto] | None = None) -> tuple[float, float]:
    """VI.10b3d (D-1663): (M1 na ponta `a`, M1 na ponta `c`), kN·m, da barra de VIGA de `a` a `c` com o eixo dentro da
    faixa da RPU (a RPU lançada sobre a viga, a «viga protendida» de laje do TQS): a viga leva a faixa inteira, m1 ×
    largura da RPU × |cos θ|, nos dois nós. Leitura do FOR0004M.GRE e do FOR0001.POR da OBRA-3 (02-SUPERIOR, RPU 1 de
    1,00 m sobre a V901 e RPU 2 de 0,30 m sobre a V902; 03-COBERTURA, RPU de 0,19 m sobre a V901): o «ENGAST» do caso
    5 está só nas barras da viga, com o P·e da RPU inteira (|My| máx 28,2 tf·m na V901), o mesmo na grelha e no
    pórtico; (0, 0) com o meio da barra fora da faixa, fora das pontas ou fora de ±45°.
    Barra longa (no pórtico a viga tem uma barra por vão): o par (M1 em `a`, M1 em `c`) é o ajuste linear de mínimos
    quadrados de m1(x) ao longo da barra, que dá exatamente as forças de engastamento da curvatura livre κ0 = M1/EI
    qualquer: na barra biengastada sem carga o momento é linear, a + b·x, e as condições θ(L) = 0 e w(L) = 0 dão
    ∫(a + b·x − M1)dx = 0 e ∫x·(a + b·x − M1)dx = 0 (Timoshenko e Gere, *Mechanics of Materials*, método da área de
    momentos). Com ξ = x/L, A = ∫M1·(1 − ξ)dξ e B = ∫M1·ξ dξ: M1a = 4A − 2B e M1c = 4B − 2A. Em barra curta (a grelha,
    ~0,5 m) é praticamente o valor dos nós, como o TQS. `eixo`: o `eixo_da_rpu(rpu)`, quando quem chama já o tem."""
    if eixo is None:
        eixo = eixo_da_rpu(rpu)
    r = _m1_nas_pontas(rpu, a, c, chave, eixo)
    if r is None:
        return 0.0, 0.0
    _m_a, _m_c, d, cos = r
    b = float(rpu.largura)
    if abs(d) > b / 2.0 + 1e-6:
        return 0.0, 0.0
    dados = getattr(rpu, "hiperestatico", None) or {}
    xs, ys = list(dados.get("s") or ()), list(dados.get(chave) or ())

    def no(q: Ponto) -> float:
        p = _projetar(eixo, q)
        return _interpolar(xs, ys, p[0]) if p is not None else 0.0
    m_a, m_c = _ajuste_linear(no, a, c)
    return m_a * b * cos, m_c * b * cos


def _ajuste_linear(m1, a: Ponto, c: Ponto) -> tuple[float, float]:
    """(M1 em `a`, M1 em `c`) do ajuste linear de `m1(ponto)` ao longo da barra (`momentos_na_viga`)."""
    n = max(8, 2 * math.ceil(math.dist(a, c) / 0.05 / 2))            # Simpson composto, passo ≤ 5 cm (n par)
    A = B = 0.0
    for k in range(n + 1):
        xi = k / n
        m = m1((a[0] + (c[0] - a[0]) * xi, a[1] + (c[1] - a[1]) * xi))
        w = (1 if k in (0, n) else (4 if k % 2 else 2)) / (3.0 * n)
        A += w * m * (1.0 - xi)
        B += w * m * xi
    return 4.0 * A - 2.0 * B, 4.0 * B - 2.0 * A


def _rpus_com_dados(pavimento, chave: str) -> list:
    return [r for r in getattr(pavimento, "rpus", []) or [] if r.hiperestatico_calculado
            and (getattr(r, "hiperestatico", None) or {}).get("s") and (getattr(r, "hiperestatico", None) or {}).get(chave)]


def _pontas(b, nos, offsets):
    ni, nj = nos[b.no_i], nos[b.no_j]
    oi = offsets.get(b.offset_i, (0.0, 0.0, 0.0)) if b.offset_i else (0.0, 0.0, 0.0)
    oj = offsets.get(b.offset_j, (0.0, 0.0, 0.0)) if b.offset_j else (0.0, 0.0, 0.0)
    return (ni.x + oi[0], ni.y + oi[1], ni.z + oi[2]), (nj.x + oj[0], nj.y + oj[1], nj.z + oj[2])


def _barra_de_viga(b, vigas: set, pa, pc) -> bool:
    """Barra (grelha ou pórtico) da viga do pavimento, horizontal (o lance de pilar e a ligação vertical não)."""
    return (b.tipo in ("grelha_viga", "portico") and bool(b.origem) and str(b.origem[0].elemento_id) in vigas
            and abs(pc[2] - pa[2]) <= 1e-6 and math.dist(pa[:2], pc[:2]) > 1e-9)


def _por_inercia(rpu) -> bool:
    """D-1231: a RPU reparte o P·e pela inércia das barras da faixa (como o TQS)? Guardado no «Calcular hiperestático»
    pelo critério «lajes_prot_hiper_por_inercia»; cálculo sem a marca (antes da D-1231) segue o padrão, como o TQS."""
    return bool((getattr(rpu, "hiperestatico", None) or {}).get("por_inercia", True))


def inercia_da_barra(secao) -> float:
    """D-1231: a inércia que o TQS usa para repartir o hiperestático entre as barras da faixa: b·h³/12 do retângulo
    da barra (na viga, bw·h³/12, sem a mesa colaborante: EST-LAJE-PROT, viga 30×70 com 8,575·10⁻³ m⁴ contra as
    linhas de laje 0,35×0,20 com 2,333·10⁻⁴ m⁴); na nervura, a alma média × h³/12, sem a capa (D-2931: OBRA-7, 0,15×0,22
    ao lado de maciços 0,47×0,22, FOR0014MSE.GRE); nas outras seções, a inércia à flexão da barra."""
    if secao is None:
        return 0.0
    d = dict(secao.dimensoes or ())
    b, h = d.get("b", d.get("bw")), d.get("h")
    if secao.forma in ("Retangular", "T", "T_justaposta") and b and h:
        return float(b) * float(h) ** 3 / 12.0
    if secao.forma == "T_nervura" and h and d.get("bw_inferior") and d.get("bw_superior"):       # D-2931: só a alma
        return 0.5 * (float(d["bw_inferior"]) + float(d["bw_superior"])) * float(h) ** 3 / 12.0
    return float(secao.iy)


def _retangulo_da_faixa(eixo: list[Ponto], largura: float) -> tuple[float, float, float, float]:
    """RR.23: (x mín., x máx., y mín., y máx.) do retângulo que envolve o eixo da faixa com folga de meia largura mais
    5 cm: um ponto fora dele dista do eixo mais que meia faixa (todo ponto do eixo está dentro do retângulo sem folga)."""
    folga = largura / 2.0 + 0.05
    return (min(p[0] for p in eixo) - folga, max(p[0] for p in eixo) + folga,
            min(p[1] for p in eixo) - folga, max(p[1] for p in eixo) + folga)


def _sem_pe_como_tqs(rpu, a: Ponto, c: Ponto) -> bool:
    """D-2596: a RPU importada do TQS sem mudança não dá P·e à barra de até 1 cm paralela a X (a mola da face do pilar,
    G11). No «ENGAST» do FOR000nM.GRE (PROTENDIDAS-19V e 5VI) essa barra está zerada ou não conforme x_f − x_i em dupla
    precisão, a partir das coordenadas em m: 7,75 − 7,74 = 0,0099999… → zero; 16,26 − 16,25 = 0,0100000…2 → P·e. A
    comparação é exata de propósito. As paralelas a Y sempre levam o P·e. A mola tem 0,025·I, ou seja, 1 cm dela gira
    como 40 cm de laje: o P·e nela muda a reação do pilar."""
    from estructo.modelo import protensao_lajes as pl
    if abs(a[1] - c[1]) > 1e-6 or abs(a[0] - c[0]) > 0.0101 or pl.forca_do_tqs(rpu) is None:
        return False
    return abs(round(c[0], 4) - round(a[0], 4)) <= 0.01


def _rtes_da_rpu(pavimento, rpu) -> list:
    """D-2931: os contornos das RTEs que dão esforços à RPU (`divisao` > 0)."""
    return [t.contorno for t in getattr(pavimento, "rtes", None) or ()
            if float((getattr(t, "divisao", None) or {}).get(rpu.id, 0.0) or 0.0) > 0.0 and len(t.contorno or ()) >= 3]


class _FaixaDaRTE:
    """D-2931: a faixa que recebe o P·e da RPU com RTE é a RTE inteira, não a largura da RPU, e a seção é perpendicular às
    barras, não ao cabo inclinado. Lido do «ENGAST» do FOR0014MSE.GRE da OBRA-7: RPU de 0,77 m com o cabo em polilinha e RTE
    de 3,5 a 5,3 m; em cada x todas as barras da RTE têm o mesmo M/(b·h³/12), a viga paralela também (levou 85 %), e a
    linha a 1 cm fora da RTE é da RTE vizinha."""

    def __init__(self, contornos, eixo: list[Ponto]):
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        from shapely.prepared import prep
        regiao = unary_union([Polygon(c).buffer(0) for c in contornos]).buffer(1e-3, join_style="mitre")
        self.caixa, self._regiao, self.eixo = regiao.bounds, prep(regiao), eixo

    def dentro(self, q: Ponto) -> bool:
        from shapely.geometry import Point
        x0, y0, x1, y1 = self.caixa
        return x0 <= q[0] <= x1 and y0 <= q[1] <= y1 and self._regiao.contains(Point(q))

    def secao(self, q: Ponto, t: Ponto) -> tuple[float, float] | None:
        """(s do cabo na seção por `q` perpendicular a `t`, |cos| entre o cabo e `t`); None fora das pontas do cabo."""
        x, s0 = q[0] * t[0] + q[1] * t[1], 0.0
        for a, b in zip(self.eixo, self.eixo[1:]):
            L, xa, xb = math.dist(a, b), a[0] * t[0] + a[1] * t[1], b[0] * t[0] + b[1] * t[1]
            if abs(xb - xa) >= COS_MINIMO * L > 0.0 and min(xa, xb) - 1e-9 <= x <= max(xa, xb) + 1e-9:
                return s0 + L * (x - xa) / (xb - xa), abs(xb - xa) / L
            s0 += L
        return None


def _na_rte(rte: _FaixaDaRTE, rpu, a: Ponto, c: Ponto, chave: str, viga: bool):
    """(P·e inteiro em `a`, em `c`, s em `a`, no meio e em `c`) da barra na RTE; None fora dela ou das pontas do cabo."""
    meio, L = ((a[0] + c[0]) / 2.0, (a[1] + c[1]) / 2.0), math.dist(a, c)
    if L < 1e-9 or not rte.dentro(meio):
        return None
    t = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
    p, pa, pc = (rte.secao(q, t) for q in (meio, a, c))
    if p is None:
        return None
    dados = getattr(rpu, "hiperestatico", None) or {}
    xs, ys = list(dados.get("s") or ()), list(dados.get(chave) or ())

    def no(q: Ponto) -> float:
        k = rte.secao(q, t)
        return _interpolar(xs, ys, k[0]) if k is not None else 0.0
    m_a, m_c = _ajuste_linear(no, a, c) if viga else (no(a), no(c))
    B = float(rpu.largura) * p[1]
    return m_a * B, m_c * B, pa[0] if pa else None, p[0], pc[0] if pc else None


def _repartir_pela_inercia(snap, rpus, chave, lajes, vigas, nos, offsets, acumulado, rtes=None) -> None:
    """D-1231 (rodada no TQS em 13/12/2026, EST-LAJE-PROT, «Detalhar todas» + «Calcular hiperestático»): o EAGLPRO
    reparte o P·e da RPU inteira (m1 × largura da RPU) entre as LINHAS de barras paralelas ao cabo dentro da faixa
    (lajes e vigas), na proporção da inércia de cada linha (`inercia_da_barra`); as frações são constantes ao longo
    da RPU (a viga conta mesmo onde a linha dela não tem barra). Leitura do GREELSM.GRE: RPU 5 (23,85 m, 67 linhas
    de laje e a viga de borda 30×70) com 0,6456 do P·e nas lajes (67·I_l/(67·I_l + I_v) = 0,6458); RPU 4 (7,65 m, 22
    linhas, sem viga) com 1/22 em cada linha. Linha = barras com o mesmo afastamento do eixo da faixa (1 cm); a
    inércia da linha é a maior das barras dela. D-2538: conta a linha com o eixo dentro da faixa, borda inclusive, com a
    parte inteira, mesmo que a faixa tributária dela passe da borda da RPU. D-2592: na grelha, na ponta de barra em que
    um elo rígido do pilar atravessa a faixa, a inércia dele entra na soma (`_elos_na_faixa`). D-2931: a soma é a das
    barras que a seção corta, em cada ponta de barra e em cada piso: na nervurada as linhas do maciço param junto do
    apoio e, no vão, o P·e inteiro é das nervuras. `rtes`: {RPU: contornos das RTEs dela}, a faixa no lugar da largura."""
    secoes = {s.id: s for s in snap.secoes}
    elos = [(*(q[:2] for q in _pontas(b, nos, offsets)), inercia_da_barra(secoes.get(b.secao_id)))
            for b in snap.barras if b.tipo == "elo_rigido"] if any(b.tipo == "grelha_laje" for b in snap.barras) else []
    nervuradas = {str(b.origem[0].elemento_id) for b in snap.barras if b.tipo == "grelha_laje" and b.origem
                  and getattr(secoes.get(b.secao_id), "forma", None) == "T_nervura"}
    for r in rpus:
        B = float(r.largura)
        itens = []
        # RR.23 (15/12/2026): o eixo da faixa uma vez por RPU e, antes das contas, a barra com o meio fora do retângulo
        # que envolve o eixo com folga maior que meia faixa fica de fora: a distância dela ao eixo passa da meia faixa,
        # e as contas abaixo a descartariam do mesmo jeito (laje com |d| > B/2 + 1 mm; viga com |d| > B/2, M1 = 0)
        eixo = eixo_da_rpu(r)
        x0, x1, y0, y1 = _retangulo_da_faixa(eixo, B)
        rte = _FaixaDaRTE(rtes[r.id], eixo) if (rtes or {}).get(r.id) else None
        if rte is not None:
            x0, y0, x1, y1 = rte.caixa
        for b in snap.barras:
            if b.tipo in ("grelha_viga", "portico"):
                pa, pc = _pontas(b, nos, offsets)
                if not _barra_de_viga(b, vigas, pa, pc):
                    continue
                if not (x0 <= (pa[0] + pc[0]) / 2.0 <= x1 and y0 <= (pa[1] + pc[1]) / 2.0 <= y1):
                    continue
                na_rte = _na_rte(rte, r, pa[:2], pc[:2], chave, True) if rte is not None else None
                a_, c_ = (na_rte or (0.0, 0.0))[:2] if rte is not None else momentos_na_viga(r, pa[:2], pc[:2], chave, eixo)
            elif b.tipo == "grelha_laje" and b.origem and str(b.origem[0].elemento_id) in lajes \
                    and (b.largura_tributaria or 0) > 0:
                pa, pc = _pontas(b, nos, offsets)
                if not (x0 <= (pa[0] + pc[0]) / 2.0 <= x1 and y0 <= (pa[1] + pc[1]) / 2.0 <= y1):
                    continue
                na_rte = _na_rte(rte, r, pa[:2], pc[:2], chave, False) if rte is not None else None
                pr = _m1_nas_pontas(r, pa[:2], pc[:2], chave, eixo) if rte is None else None
                # D-2538: a linha com o eixo dentro da faixa, borda inclusive, leva a parte inteira (o TQS não desconta
                # a faixa tributária que passa da borda); fora da faixa não conta
                if na_rte is None and (pr is None or abs(pr[2]) > B / 2.0 + 1e-3):
                    continue
                # o P·e inteiro (a fração vem da inércia)
                a_, c_ = na_rte[:2] if na_rte is not None else (pr[0] * B * pr[3], pr[1] * B * pr[3])
            else:
                continue
            if abs(a_) < 1e-9 and abs(c_) < 1e-9:
                continue
            if na_rte is not None:                      # a linha pela posição perpendicular à barra
                L = math.dist(pa[:2], pc[:2])
                linha = round(abs((pa[0] * (pc[1] - pa[1]) - pa[1] * (pc[0] - pa[0])) / L), 2)
                trecho = na_rte[2:]
            else:
                if b.tipo != "grelha_laje":             # na laje, o `pr` de cima (as mesmas contas)
                    pr = _m1_nas_pontas(r, pa[:2], pc[:2], chave, eixo)
                linha = round(pr[2], 2) if pr is not None else 0.0
                trecho = tuple(p[0] if p is not None else None for p in (
                    _projetar(eixo, q) for q in (pa[:2], ((pa[0] + pc[0]) / 2.0, (pa[1] + pc[1]) / 2.0), pc[:2])))
            inercia = inercia_da_barra(secoes.get(b.secao_id))
            if inercia > 1e-18:
                itens.append((b, pa, pc, a_, c_, linha, inercia, trecho))
        if not itens:
            continue
        na_faixa = _elos_na_faixa(eixo, B, elos) if rte is None else _elos_na_rte(rte, itens[0], elos)
        soma = _SomaNaSecao(itens, viga_sempre=rte is None, so_entre_barras=any(
            b.tipo == "grelha_laje" and str(b.origem[0].elemento_id) in nervuradas for b, *_ in itens))
        for b, pa, pc, a_, c_, linha, inercia, (si, meio, sj) in itens:
            if b.tipo == "grelha_laje" and _sem_pe_como_tqs(r, pa, pc):       # D-2596
                continue
            piso = b.origem[0].ocorrencia
            # a ponta além da RPU tem M1 = 0: a fração dela não importa, e o `max` evita a divisão por zero
            fi = inercia / max(inercia, soma(piso, meio if si is None else si, meio if sj is None else sj))
            fj = inercia / max(inercia, soma(piso, meio if sj is None else sj, meio if si is None else si))
            if na_faixa and si is not None and sj is not None:
                fi = inercia / (inercia / fi + _inercia_dos_elos(na_faixa, B, si, sj))
                fj = inercia / (inercia / fj + _inercia_dos_elos(na_faixa, B, sj, si))
            v = acumulado.setdefault(b.id, [0.0, 0.0, pa, pc, b])
            v[0] += a_ * fi
            v[1] += c_ * fj


class _SomaNaSecao:
    """D-2931: a soma das inércias das barras da faixa cortadas pela seção, por piso: a repetição do pavimento, não a cota
    do nó (o pilar de topo rebaixado leva o nó da viga). A linha de viga conta também onde ela não tem barra (D-1231: o
    trecho dentro do pilar), com a inércia maior dela; na RTE (`viga_sempre` falso) não: na OBRA-7 a soma no vão sem a viga é
    o P·e inteiro só nas nervuras. D-3120: na laje nervurada (`so_entre_barras`) a linha de viga conta sem barra só entre as barras
    dela (dentro do pilar), e não antes da primeira nem depois da última; na maciça segue a D-1231, medida no TQS."""

    def __init__(self, itens, viga_sempre: bool = True, so_entre_barras: bool = False):
        self.so_entre_barras = so_entre_barras
        self.pisos: dict[int, tuple] = {}
        pisos: dict[int, list] = {}
        for b, _pa, _pc, _a, _c, linha, inercia, (si, meio, sj) in itens:
            s = [si, sj]
            # a ponta fora da RPU fica do lado de lá do fim dela
            s = [x if x is not None else (meio + math.copysign(1e6, meio - (o if o is not None else meio)))
                 for x, o in ((s[0], s[1]), (s[1], s[0]))]
            pisos.setdefault(b.origem[0].ocorrencia, []).append(
                (min(s), max(s), inercia, linha, viga_sempre and b.tipo != "grelha_laje"))
        for piso, barras in pisos.items():
            vigas: dict = {}
            for lo, hi, inercia, linha, viga in barras:
                if viga:
                    m, trechos = vigas.setdefault(linha, (0.0, []))
                    vigas[linha] = (max(m, inercia), [*trechos, (lo, hi, inercia)])
            self.pisos[piso] = (*(self._acumulada(barras, k) for k in (0, 1)), list(vigas.values()))

    @staticmethod
    def _acumulada(barras, k):
        ordem = sorted((q[k], q[2]) for q in barras)
        soma = [0.0]
        for _s, inercia in ordem:
            soma.append(soma[-1] + inercia)
        return [s for s, _i in ordem], soma

    def __call__(self, piso: int, s: float, s_outra: float) -> float:
        x = s + math.copysign(1e-4, s_outra - s)         # logo dentro da barra
        (inicios, ate_i), (fins, ate_f), vigas = self.pisos[piso]
        total = ate_i[bisect.bisect_left(inicios, x)] - ate_f[bisect.bisect_left(fins, x)]
        return total + sum(maior for maior, trechos in vigas if not any(lo < x < hi for lo, hi, _i in trechos)
                           and (not self.so_entre_barras or min(q[0] for q in trechos) < x < max(q[1] for q in trechos)))


def _elos_na_faixa(eixo, B: float, elos) -> list[tuple[float, float, float, float, float]]:
    """D-2592: os elos rígidos (face do pilar → centro) que passam pela faixa da RPU: (s0, d0, s1, d1, inércia), com s ao
    longo do eixo e d o afastamento dele. Fora da faixa inteiros, ou perpendiculares ao cabo (s0 = s1), não entram."""
    saida = []
    for a, c, inercia in elos:
        p, q = _projetar(eixo, a), _projetar(eixo, c)
        if p is None or q is None or abs(p[0] - q[0]) < 1e-6:
            continue
        if min(abs(p[1]), abs(q[1])) > B / 2.0 + 1e-3 and p[1] * q[1] > 0.0:
            continue
        saida.append((p[0], p[1], q[0], q[1], inercia))
    return saida


def _elos_na_rte(rte: _FaixaDaRTE, item, elos) -> list[tuple[float, float, float, float, float]]:
    """D-2931: como `_elos_na_faixa`, com a seção perpendicular às barras (`item`: uma delas) e o meio do elo na RTE."""
    pa, pc = item[1], item[2]
    L = math.dist(pa[:2], pc[:2])
    t = ((pc[0] - pa[0]) / L, (pc[1] - pa[1]) / L)
    saida = []
    for a, c, inercia in elos:
        if not rte.dentro(((a[0] + c[0]) / 2.0, (a[1] + c[1]) / 2.0)):
            continue
        p, q = rte.secao(a, t), rte.secao(c, t)
        if p is not None and q is not None and abs(p[0] - q[0]) >= 1e-6:
            saida.append((p[0], 0.0, q[0], 0.0, inercia))
    return saida


def _inercia_dos_elos(elos, B: float, s: float, s_outra: float) -> float:
    """D-2592: a soma das inércias dos elos cortados pela seção da faixa logo dentro da barra, na ponta em `s` (a outra
    ponta em `s_outra`). O TQS («ENGAST» do FOR0003M.GRE da PROTENDIDAS-19V) reparte o P·e da seção entre todas as barras
    que ela corta, RIGID inclusive: 1/19 nas 19 linhas da faixa, e 0,05/19 onde um RIGID do pilar vizinho entra nela."""
    x = s + math.copysign(1e-4, s_outra - s)
    soma = 0.0
    for s0, d0, s1, d1, inercia in elos:
        if min(s0, s1) < x < max(s0, s1) and abs(d0 + (d1 - d0) * (x - s0) / (s1 - s0)) <= B / 2.0 + 1e-3:
            soma += inercia
    return soma


def engastamentos(snap, pavimento, ato: bool = False) -> list:
    """Os `EngastamentoBarra` do caso nas barras da grelha (ou do pórtico, VI.10b3d) `snap` do pavimento, pelas RPUs
    com o hiperestático calculado. Vetor global = M1 × y local da barra (a curvatura livre da barra é a do momento
    isostático: o esforço My = −M interno da barra engastada vale M1, `contrato.EngastamentoBarra`). `ato`: o caso do
    ato (m1 em t = 0). D-1663: a RPU que tem barra de viga dentro da faixa (RPU sobre a viga) dá o P·e inteiro às
    barras dessa viga (`momentos_na_viga`) e nada às lajes; as outras, às barras de laje pela faixa tributária (LP.4)."""
    chave, caso, prefixo = ("m1_ato", CASO_ATO, "HIPA") if ato else ("m1", CASO, "HIP")
    from estructo.analitico import contrato as ct
    from estructo.analitico.solver import snapshot as ss
    rpus = _rpus_com_dados(pavimento, chave)
    if not rpus:
        return []
    lajes = {str(la.id) for la in pavimento.lajes}
    vigas = {str(v.id) for v in getattr(pavimento, "vigas", []) or []}
    offsets = {o.id: o.vetor for o in snap.offsets}
    nos = {n.id: n for n in snap.nos}
    acumulado: dict[str, list] = {}                     # barra → [mi, mj, pa, pc]
    sobre_viga: set[str] = set()
    for b in snap.barras:                                # D-1663: as vigas sob a RPU primeiro
        if b.tipo not in ("grelha_viga", "portico"):
            continue
        pa, pc = _pontas(b, nos, offsets)
        if not _barra_de_viga(b, vigas, pa, pc):
            continue
        for r in rpus:
            if _por_inercia(r):
                continue
            a_, c_ = momentos_na_viga(r, pa[:2], pc[:2], chave)
            if abs(a_) < 1e-9 and abs(c_) < 1e-9:
                continue
            sobre_viga.add(r.id)
            v = acumulado.setdefault(b.id, [0.0, 0.0, pa, pc, b])
            v[0] += a_
            v[1] += c_
    pela_inercia = [r for r in rpus if _por_inercia(r)]
    if pela_inercia:                                    # D-1231: como o TQS, P·e repartido pela inércia
        com_lajes = any(b.tipo == "grelha_laje" for b in snap.barras)       # sem elas (Modelo IV), a RTE daria tudo à viga
        rtes = {r.id: _rtes_da_rpu(pavimento, r) for r in pela_inercia} if com_lajes else {}
        _repartir_pela_inercia(snap, pela_inercia, chave, lajes, vigas, nos, offsets, acumulado, rtes)
    das_lajes = [r for r in rpus if r.id not in sobre_viga and not _por_inercia(r)]
    for b in snap.barras if das_lajes else ():
        if b.tipo != "grelha_laje" or not b.origem or str(b.origem[0].elemento_id) not in lajes \
                or not (b.largura_tributaria or 0) > 0:
            continue
        pa, pc = _pontas(b, nos, offsets)
        for r in das_lajes:                             # LP.4c: P·e linear na barra (os M1 dos dois nós)
            a_, c_ = momentos_nas_pontas(r, pa[:2], pc[:2], float(b.largura_tributaria), chave)
            if abs(a_) < 1e-9 and abs(c_) < 1e-9:
                continue
            v = acumulado.setdefault(b.id, [0.0, 0.0, pa, pc, b])
            v[0] += a_
            v[1] += c_
    saida = []
    for b in snap.barras:                               # na ordem das barras (determinístico)
        v = acumulado.get(b.id)
        if v is None:
            continue
        mi, mj, pa, pc, _b = v
        if abs(mi) < 1e-9 and abs(mj) < 1e-9:
            continue
        _x, y, _z = ss._eixos_locais(b, pa, pc)
        o = b.origem[0]
        saida.append(ct.EngastamentoBarra(f"{prefixo}:{b.id}", caso, b.id, tuple(float(mi * c) for c in y),
                                          (ct.OrigemAnalitica(o.elemento_id, 0, "carga", None, o.ocorrencia, 1,
                                                              "hiperestatico_protensao"),),
                                          tuple(float(mj * c) for c in y)))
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


def com_hiperestatico(snap, pavimento, so_hiper: bool = False):
    """A grelha com os casos «Hiperestático de protensão» (P∞), «… no ato» (t = 0) e «Forças de alívio de protensão»
    (no conjunto de rigidez dos outros casos) quando alguma RPU tem o hiperestático calculado; senão a mesma grelha.
    RPU calculada antes da LP.4b (sem o «m1_ato») fica sem o caso do ato até recalcular. `so_hiper` (VI.10b3d): só o
    caso em P∞, o que a grelha da transferência leva ao pórtico (o TQS transfere o caso 5; ato e alívio ficam nela)."""
    from estructo.analitico import contrato as ct
    eng = engastamentos(snap, pavimento)
    if not eng or not snap.casos or any(c.id == CASO for c in snap.casos):
        return snap
    conj = snap.casos[0].conjunto_id
    casos = [ct.CasoAnalise(CASO, conj, "hiperestático de protensão das lajes (LP.4)", TIPO)]
    if so_hiper:
        return ct.com_hash(replace(snap, casos=(*snap.casos, *casos), engastamentos=(*snap.engastamentos, *eng)))
    ato = engastamentos(snap, pavimento, ato=True)
    if ato:
        casos.append(ct.CasoAnalise(CASO_ATO, conj, "hiperestático de protensão das lajes no ato, t = 0 (LP.4b)", TIPO))
    alivio = cargas_de_alivio(snap, eng)
    if alivio:
        casos.append(ct.CasoAnalise(CASO_ALIVIO, conj, "forças de alívio de protensão das lajes (LP.4b)", TIPO))
    return ct.com_hash(replace(snap, casos=(*snap.casos, *casos), engastamentos=(*snap.engastamentos, *eng, *ato),
                               cargas_nodais=(*snap.cargas_nodais, *alivio)))


def avisos(pavimento) -> list[str]:
    """RPU sem o hiperestático (nunca calculado ou desatualizado depois de mudar): a grelha segue sem ele. VI.10b3d: a
    calculada pelo processamento (`pavimento_efetivo`) é avisada como tal."""
    saida = []
    for r in getattr(pavimento, "rpus", []) or []:
        if len(r.pontos) < 2:
            continue
        if not r.hiperestatico_calculado:
            saida.append(f"{r.nome}: hiperestático de protensão não calculado ou desatualizado (editor de lajes "
                         "protendidas › Calcular hiperestático); a grelha segue sem ele")
        elif (getattr(r, "hiperestatico", None) or {}).get("automatico"):
            saida.append(f"{r.nome}: hiperestático de protensão calculado pelo processamento, com o perfil e o número "
                         "de cabos da RPU (D-1663; «Calcular hiperestático» no editor grava o cálculo)")
    return saida


# --- 2b. VI.10b3d: o hiperestático no processamento e no pórtico ----------------------------------------------------
# O TQS (OBRA-3, E26026, FOR0001.POR do ESPACIAL) põe o caso 5 «Hiperestático de protensão» no pórtico: o «ENGAST»
# (P·e) nas barras das vigas sob a RPU, igual ao da grelha do pavimento, e a ação das lajes pela grelha como as outras
# cargas («FORCAS» e «CARREG»); as combinações do pórtico somam 0,86 e 0,64 × HIPER (γp 1,2 e 0,9 sobre o γf 1,4 do
# TQS). O processamento global recalcula o hiperestático sozinho (levantamento do EAGLPRO, 05/12/2026); aqui o cálculo
# do processamento vai só ao pórtico (a grelha das lajes e o editor seguem com o «Calcular hiperestático», LP.4).
CRITERIO_PORTICO = "lajes_prot_hiperestatico_portico"
# D-2103 (12/12/2026, OBRA-9 R02, decisão do Eng. Rodrigo «Sim, como o TQS»): a grelha das lajes também. No .GRE do
# TQS (FOR0004M, Superior) o caso 6 «Hiperestático de protensão» tem o ENGAST das 7 RPUs sobre as vigas protendidas sem
# o «Calcular hiperestático» do editor, e a envoltória das lajes (ENVOLT) o soma: na L207, entre as vigas x = 12,229 e
# 15,629 (RPU 4 e 5, patamar 129,7 kN·m), a torção das vigas dá −1,72 kN·m nas vigotas.
CRITERIO_GRELHA = "lajes_prot_hiperestatico_grelha"


def no_portico(projeto, edificio) -> bool:
    """Critério «hiperestático de protensão calculado no processamento e levado ao pórtico» (padrão Sim, D-1663)."""
    from estructo import criterios as cr
    v = cr.valor_efetivo(CRITERIO_PORTICO, getattr(projeto, "criterios", ()) or (), getattr(edificio, "norma", ""),
                         edificio=getattr(edificio, "id", None)).valor
    return str(v) == "Sim"


def central(projeto, edificio, pavimento) -> dict:
    """Os critérios «lajes_prot_*» efetivos do pavimento (sem o prefixo), como os da janela do editor."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()
    return {k[len("lajes_prot_"):]: cr.valor_efetivo(k, crit, getattr(edificio, "norma", ""),
                                                     edificio=getattr(edificio, "id", None),
                                                     pavimento=getattr(pavimento, "id", None)).valor
            for k in cr.POR_CHAVE if k.startswith("lajes_prot_")}


def _sem_calculo(pavimento) -> list:
    return [r for r in getattr(pavimento, "rpus", []) or [] if len(r.pontos) >= 2 and not (
        r.hiperestatico_calculado and (getattr(r, "hiperestatico", None) or {}).get("s"))]


def na_grelha(projeto, edificio, pavimento) -> bool:
    """D-2103: critério «hiperestático calculado no processamento também na grelha das lajes» (padrão Sim)."""
    from estructo import criterios as cr
    v = cr.valor_efetivo(CRITERIO_GRELHA, getattr(projeto, "criterios", ()) or (), getattr(edificio, "norma", ""),
                         edificio=getattr(edificio, "id", None), pavimento=getattr(pavimento, "id", None)).valor
    return str(v) == "Sim"


def pavimento_efetivo(projeto, edificio, pavimento, base=None, ligado=None):
    """O pavimento com o hiperestático das RPUs que não o têm calculado (cópias; o modelo não muda), como o
    processamento global do TQS faz: a grelha sem o caso (`base()`, um `ProcessamentoGrelha`, ou
    `vigas.processamento.resolver_grelha(..., hiperestatico=False)`) dá a elevação de cada RPU e o m1 = P∞·e
    (`calcular`). Com o critério desligado, ou nada a calcular, o próprio pavimento. Guardado no contexto do
    processamento global (`grelha._MESAS`). `ligado` (D-2103): o critério de quem pede (padrão, o do pórtico)."""
    faltam = _sem_calculo(pavimento)
    if not faltam or not (no_portico(projeto, edificio) if ligado is None else ligado):
        return pavimento
    from estructo.analitico import grelha as gr
    guardados = getattr(gr._MESAS, "guardados", None)
    chave = ("hiperestatico", id(edificio), gr._chave_criterios(projeto), pavimento.id)
    if guardados is not None and chave in guardados and guardados[chave][0] is edificio:
        return guardados[chave][1]
    if base is None:
        from estructo.vigas import processamento as vp
        g = vp.resolver_grelha(projeto, edificio, pavimento.id, hiperestatico=False)
    else:
        g = base()
    # (a grelha das lajes, `resolver_grelha`, também o usa com `lajes_prot_hiperestatico_grelha`, D-2103)
    so = replace(pavimento, rpus=list(faltam))
    res = calcular(g, edificio, so, central(projeto, edificio, pavimento))
    novos = {rid: {**campos, "hiperestatico": {**campos["hiperestatico"], "automatico": True}}
             for rid, campos in res.alteracoes}
    efetivo = _com_novos(pavimento, novos)
    if guardados is not None:
        guardados[chave] = (edificio, efetivo)
    return efetivo


def _com_novos(pavimento, novos: dict):
    return replace(pavimento, rpus=[replace(r, **novos[r.id]) if r.id in novos else r for r in pavimento.rpus])


# RR.26 (15/12/2026): no global com processos, o hiperestático do pórtico (`portico_com_hiperestatico`, OBRA-7 ~32 s
# no processo do pórtico, que é o caminho crítico) sai dos processos de trabalho, parados enquanto o pórtico se monta:
# cada processo faz o `pavimento_efetivo` de uma planta (a mesma chamada, com as mesmas grelhas da transferência) e
# devolve as alterações das RPUs (`novos_do_processamento`); o processo do pórtico as põe no contexto
# (`guardar_novos`) e o `pavimento_efetivo` dele as acha guardadas. Mesmo resultado.
def novos_do_processamento(projeto, edificio, pavimento) -> dict | None:
    """As alterações das RPUs ({rpu: campos}) que o `pavimento_efetivo` do pórtico (critério do pórtico) faz no
    pavimento, ou None quando ele devolve o próprio pavimento (nada a calcular ou critério desligado)."""
    ef = pavimento_efetivo(projeto, edificio, pavimento)
    if ef is pavimento:
        return None
    antes = {r.id: r for r in pavimento.rpus}
    # os campos que `calcular` altera (`ResultadoHiperestatico.alteracoes`), só das RPUs que mudaram
    return {r.id: {"hiperestatico": r.hiperestatico, "hiperestatico_calculado": r.hiperestatico_calculado}
            for r in ef.rpus if r is not antes.get(r.id)}


def guardar_novos(projeto, edificio, pavimento, novos: dict) -> None:
    """Põe no contexto do global (`grelha._MESAS`) o `pavimento_efetivo` do pórtico com as alterações `novos` vindas
    de outro processo (`novos_do_processamento`): a mesma chave e o mesmo pavimento que ele guardaria."""
    from estructo.analitico import grelha as gr
    guardados = getattr(gr._MESAS, "guardados", None)
    if guardados is None or not novos:
        return
    chave = ("hiperestatico", id(edificio), gr._chave_criterios(projeto), pavimento.id)
    guardados[chave] = (edificio, _com_novos(pavimento, novos))


TOL_LARGURA_DA_VIGA = 0.01                   # m: folga da largura da RPU para a da viga (importação em cm)


def rpu_de_viga(pavimento, rpu) -> bool:
    """D-2992: a RPU é da viga (cabos da própria viga) quando não é mais larga que ela e corre dentro dela. No FOR0001.POR do TQS
    V26 só essas levam o «ENGAST» às barras da viga do pórtico: na OBRA-8, 35 barras da V851 e da V852 (RPUs de 0,25 m em
    vigas de 0,25) e nenhuma das 74 RPUs de laje, mais largas, que passam sobre outras vigas; na OBRA-3, as três RPUs são de
    viga. Das RPUs de laje chega ao pórtico só a ação da laje, pela transferência da grelha."""
    from estructo.analitico.portico import _eixo_analitico
    from estructo.geometria import poligonos as pg
    faixa = eixo_da_rpu(rpu)
    meios = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(faixa, faixa[1:])]
    for v in getattr(pavimento, "vigas", []) or []:
        if float(rpu.largura) > float(v.b) + TOL_LARGURA_DA_VIGA or len(v.pontos) < 2:
            continue
        eixo = _eixo_analitico([tuple(map(float, q[:2])) for q in v.pontos], v.b, v.alinhamento, v.excentricidade)
        if meios and all(min(pg.distancia_ponto_segmento(m, a, b) for a, b in zip(eixo, eixo[1:]))
                         <= float(v.b) / 2 + 1e-6 for m in meios):
            return True
    return False


def portico_com_hiperestatico(projeto, edificio, snap):
    """O pórtico com o caso «Hiperestático de protensão»: o «ENGAST» (P·e) nas barras das vigas sob as RPUs de cada
    pavimento (`engastamentos`, D-1663; no Modelo IV só as RPUs de viga, D-2992) e o caso, para a transferência das grelhas trazer a ação das lajes
    (`grelha_da_transferencia`). Só com o critério ligado e alguma RPU com o hiperestático (calculado ou do
    processamento); senão o mesmo pórtico."""
    from estructo.analitico import contrato as ct
    if not snap.casos or any(c.id == CASO for c in snap.casos) or not no_portico(projeto, edificio):
        return snap
    eng, tem = [], False
    for pav in edificio.pavimentos:
        if not getattr(pav, "rpus", None):
            continue
        ef = pavimento_efetivo(projeto, edificio, pav)
        if _rpus_com_dados(ef, "m1"):
            tem = True
            if getattr(edificio, "modelo_estrutural", "IV") != "VI":
                ef = replace(ef, rpus=[r for r in ef.rpus if rpu_de_viga(ef, r)])
            eng += engastamentos(snap, ef)
    if not tem:
        return snap
    conj = snap.casos[0].conjunto_id
    caso = ct.CasoAnalise(CASO, conj, "hiperestático de protensão das lajes (VI.10b3d)", TIPO)
    return ct.com_hash(replace(snap, casos=(*snap.casos, caso), engastamentos=(*snap.engastamentos, *eng)))


def grelha_da_transferencia(projeto, edificio, g, pavimento):
    """A grelha `g` da transferência ao pórtico com o caso «Hiperestático de protensão» (VI.10b3d; antes, D-1159, ela
    ficava sem ele, como o TQS V26 sem o «Calcular hiperestático»), com os resultados dos outros casos herdados."""
    if not getattr(pavimento, "rpus", None) or not no_portico(projeto, edificio):
        return g
    g2 = com_hiperestatico(g, pavimento_efetivo(projeto, edificio, pavimento), so_hiper=True)
    if g2 is not g:
        from estructo.analitico import grelha as gr
        gr.herdar_resolvidos(g, g2)
    return g2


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


def sem_hiperestatico(combs) -> list:
    """D-2103: as combinações sem o caso «Hiperestático de protensão» (e sem as repetidas com γp favorável), as de
    antes de `combinacoes_com_hiperestatico`: as da viga protendida sob a RPU, que o VigaCalc já protende com o
    hiperestático do próprio cabo."""
    return [replace(c, parcelas=tuple((k, f) for k, f in c.parcelas if k != CASO)) for c in combs
            if not c.nome.endswith(FAVORAVEL)]


def vigas_sob_rpu(snap) -> set[str]:
    """Os ids das vigas com o P·e de alguma RPU nas barras (`engastamentos` do caso em P∞ na grelha `snap`)."""
    barras = {b.id: b for b in snap.barras}
    saida = set()
    for e in snap.engastamentos:
        b = barras.get(e.barra_id)
        if e.caso == CASO and b is not None and b.tipo == "grelha_viga" and b.origem:
            saida.add(str(b.origem[0].elemento_id))
    return saida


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


def qp_de_flecha(combinacoes, projeto=None, edificio=None):
    """A quase permanente da grelha para as flechas (`de_flecha`), ou None. D-2603: com o critério
    `servico_modulo_tf_tqs`, as cargas × `fator_modulo_servico`, que é o mesmo que E, fct e Es divididos por ele (a
    rigidez de Branson só depende de Mr/Ma e de Es/Ecs); serve só para deslocamentos, não para esforços.
    Sem o projeto, o módulo da norma."""
    from estructo.fundacoes.blocos import cargas as cb
    c = de_flecha(next((c for c in combinacoes if c.finalidade == cb.QUASE_PERMANENTE), None))
    k = 1.0 if projeto is None else fator_modulo_servico(projeto, edificio)
    return c if c is None or k == 1.0 else replace(c, parcelas=tuple((caso, k * f) for caso, f in c.parcelas))


def variantes_de_flecha(combinacoes) -> list:
    """TR.2 (D-2742): com dois casos de temperatura há uma quase permanente para cada um, e a flecha é a envoltória delas.
    Devolve uma lista de combinações por quase permanente (as outras finalidades em todas), para o cálculo de uma só
    se repetir; com uma quase permanente ou nenhuma, a própria lista."""
    from estructo.fundacoes.blocos import cargas as cb
    qps = [c for c in combinacoes if c.finalidade == cb.QUASE_PERMANENTE]
    if len(qps) < 2:
        return [combinacoes]
    return [[c for c in combinacoes if c.finalidade != cb.QUASE_PERMANENTE or c is qp] for qp in qps]


def pior_flecha(vaos_por_variante: list) -> tuple:
    """A pior flecha de cada vão (`servico.FlechaVao`, a maior relação com o limite) entre as variantes."""
    return tuple(max(vaos, key=lambda f: f.a_verif / f.lim if f.lim else f.a_verif) for vaos in zip(*vaos_por_variante))


def fator_modulo_servico(projeto, edificio) -> float:
    """D-2603: o que multiplica os deslocamentos de serviço e as flechas com o módulo do concreto como o TQS (tf/m² com
    1 tf = 10 kN e cargas em tf de 9,80665 kN): 10/9,80665 = 1,0197 com o critério `servico_modulo_tf_tqs`; senão 1."""
    from estructo import criterios as cr
    from estructo.normas.materiais_6118 import FATOR_KGF_TQS
    v = cr.valor_efetivo("servico_modulo_tf_tqs", getattr(projeto, "criterios", ()) or (),
                         getattr(edificio, "norma", ""), edificio=getattr(edificio, "id", None)).valor
    return 1.0 / FATOR_KGF_TQS if float(v) >= 0.5 else 1.0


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
