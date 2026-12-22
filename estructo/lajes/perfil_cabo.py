"""Perfil do cabo das lajes protendidas (LP.3c, frente «Lajes protendidas», 06/12/2026). Sem Qt.

Duas partes, como o editor de lajes protendidas do TQS (EAGLPRO, levantamento de 05/12/2026, parafraseado):

1. **Traçado pelos critérios de Detalhamento** (Critérios › Lajes › Lajes Protendidas › Detalhamento do TQS; capturas do
   Eng. Rodrigo de 06/12/2026 do EST-LAJE-PROT): apoios pela projeção dos pilares que estão dentro da RPU, cabo que
   nasce e morre no CG da laje, trecho reto nas ancoragens ativa e passiva (50 cm), trecho reto nos vãos (%A),
   semi-parábola nos vãos extremos (%B), semi-parábola sobre os apoios internos (%C), inflexão onde o momento se anula,
   distância mínima para curvatura do cabo (200 cm) e o percentual para considerar o momento positivo (15 %).
   As definições exatas dos percentuais não estão na documentação consultada: a leitura adotada está em D-1157.

2. **Comandos de edição do perfil** do modo Elevação (grupo «Perfil do cabo» do EAGLPRO): excentricidade num ponto,
   faixa, escalar, parábola, transição parabólica, semi-parábola, espelhar perfil, espaçamento máximo entre pontos,
   inserir e apagar ponto e copiar perfil de outra RPU. Cada comando devolve a lista nova de pontos do cabo
   (`vpro.Ponto`: x e z em cm, θ em graus); quem grava na RPU é o comando de domínio `comandos.alterar(..., perfil=...)`,
   com desfazer.

Geometria: o cabo é o `protensao.vpro.Cabo` (cúbica de Hermite entre pontos). Cada trecho aqui é reto ou parabólico e a
interpolação de Hermite é exata para polinômios de grau até 3, então os pontos com as tangentes da parábola reproduzem
a parábola (Lin & Burns, «Design of Prestressed Concrete Structures», 3.ª ed., 1981, cap. 10; Aalami,
«Post-Tensioned Buildings», 2014, cap. 4: trechos retos nas ancoragens e parábolas invertidas sobre os apoios).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.protensao import vpro

APOIOS = ("Projeção dos pilares", "Pilares no eixo", "Diagrama de momentos")
FOLGA_PONTA = 1.0          # m: pilar com o centro a menos disso de uma ponta da RPU é o apoio da ancoragem (D-1157)
JUNTAR_PILARES = 0.5       # m: pilares lado a lado na largura da RPU (centros mais perto que isso) são um apoio só
PENETRACAO_MINIMA = 0.001  # m: na «Projeção dos pilares», o apoio tem de ENTRAR na faixa ao menos isso; o que só encosta
                           # na borda não conta (D-1518: medido pelas tensões QP da OBRA-4)
RAIO_VAO = 0.5            # m: junto do apoio interno o momento é do apoio; o do vão se lê além disso (D-1611)
ESPACAMENTO_PONTOS = 50.0  # cm, «Espaçamento máximo entre pontos» do EAGLPRO (valor padrão do prompt)


@dataclass
class CriteriosDetalhamento:
    """Critérios de Detalhamento das lajes protendidas (padrões = TQS, EST-LAJE-PROT, 06/12/2026). Distâncias em m,
    percentuais como fração do vão."""
    apoios: str = APOIOS[0]
    reto_ativa: float = 0.50            # comprimento reto na ancoragem ativa
    reto_passiva: float = 0.50          # comprimento reto na ancoragem passiva
    reto_vao: float = 0.0               # %A: extensão do trecho reto nos vãos (no ponto baixo)
    semi_extremo: float = 0.50          # %B: extensão da semi-parábola nos vãos extremos
    semi_apoio: float = 0.25            # %C: extensão da semi-parábola sobre os apoios internos
    inflexao_momento_nulo: bool = True  # pontos de inflexão onde o momento se anula
    curvatura_minima: float = 2.00      # distância mínima para curvatura do cabo
    m_positivo: float = 0.15            # % do maior |M| abaixo do qual o momento positivo do vão não conta
    baixo_no_pico: bool = False         # ponto baixo do vão no pico do M+ da envoltória (VI.10d5h, D-1610)
    conferir_apoios: bool = False       # apoios da planta conferidos pelo momento negativo do diagrama (D-1610)


# --- apoios -----------------------------------------------------------------------------------------
def _eixo(rpu):
    from estructo.modelo import protensao_lajes as pl
    esq, dir_ = pl.deslocamentos_laterais(rpu)
    return pl.polilinha_deslocada(rpu.pontos, (esq + dir_) / 2.0), (esq - dir_) / 2.0


def pilares_na_rpu(edificio, pavimento, rpu, modo: str = APOIOS[0], tipo: str = "Pilar",
                   extensao_max: float | None = None) -> list[tuple[float, str]]:
    """(s, nome) dos pilares que apoiam a RPU, com s = abscissa (m) do centro da projeção do pilar no eixo da faixa.
    «Projeção dos pilares»: todo pilar cuja planta entra na faixa da RPU (largura inteira) pelo menos
    `PENETRACAO_MINIMA`; «Pilares no eixo»: só os
    que o eixo da faixa atravessa. Pilares lado a lado na largura (centros a menos de 0,5 m) viram um apoio só.
    `tipo` «Viga» faz o mesmo com as vigas (D-1518), só as que cruzam a faixa: extensão ao longo do eixo até
    `extensao_max` (a viga que corre ao longo da faixa não é apoio)."""
    from estructo import planta
    eixo, meia = _eixo(rpu)
    if modo == APOIOS[1]:
        meia = 0.0
    figs = [f for f in planta.figuras_da_planta(edificio, pavimento.id) if f.camada == "ativo" and f.tipo == tipo]
    achados: list[tuple[float, str]] = []
    s0 = 0.0
    for a, b in zip(eixo, eixo[1:]):
        L = math.dist(a, b)
        if L < 1e-12:
            continue
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        n = (-u[1], u[0])
        for f in figs:
            pts = [p for c in f.contornos for p in c]
            if not pts:
                continue
            ss = [(p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1] for p in pts]
            tt = [(p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1] for p in pts]
            # caixa do pilar no sistema do trecho (pilares retangulares ou convexos: a caixa basta)
            if min(ss) > L or max(ss) < 0.0 or min(tt) > meia + 1e-9 or max(tt) < -meia - 1e-9:
                continue
            if meia > 0.0 and min(max(tt), meia) - max(min(tt), -meia) < PENETRACAO_MINIMA - 1e-9:
                continue
            if extensao_max is not None and min(max(ss), L) - max(min(ss), 0.0) > extensao_max:
                continue
            sc = (max(min(ss), 0.0) + min(max(ss), L)) / 2.0
            achados.append((s0 + sc, f.titulo or f.nome))
        s0 += L
    achados.sort()
    juntos: list[list[tuple[float, str]]] = []
    for s, nome in achados:
        if juntos and s - juntos[-1][-1][0] < JUNTAR_PILARES:
            juntos[-1].append((s, nome))
        else:
            juntos.append([(s, nome)])
    return [(sum(s for s, _ in g) / len(g), "/".join(n for _, n in g)) for g in juntos]


def apoios_internos(pilares: list[tuple[float, str]], comprimento: float, folga: float = FOLGA_PONTA) -> list[float]:
    """Abscissas dos apoios internos: os pilares fora das pontas (o pilar na ponta é o da ancoragem)."""
    return [s for s, _ in pilares if folga < s < comprimento - folga]


# --- traçado pelos critérios --------------------------------------------------------------------------
FATOR_PONTA_CONTINUA = 2.0  # × %M(+): negativo na própria ponta que indica continuidade além dela (D-1611)


def ponta_continua(m_min: list[float], s: list[float], x: float, fracao: float) -> bool:
    """A RPU termina sobre um apoio com continuidade (balanço ou laje além da ponta): a envoltória mínima NA ponta (a
    até RAIO_VAO dela) fica abaixo de −FATOR_PONTA_CONTINUA·%M(+)·maior |M| (VI.10d5i, D-1611; OBRA-4 ROOFTOP RPU 21:
    −100 kN·m/m na ponta). Na ponta livre o momento vai a zero."""
    escala = max([abs(v) for v in m_min] + [0.0])
    perto = [v for xi, v in zip(s, m_min) if abs(xi - x) <= RAIO_VAO + 1e-9]
    return escala > 0.0 and bool(perto) and min(perto) < -FATOR_PONTA_CONTINUA * fracao * escala


def _ancoragem(z_cg, z_max, x: float, alta: bool) -> float:
    """Cota da ancoragem: o CG; no vão extremo sem M+ com a ponta contínua (`ponta_continua`: o cabo vem do alto do
    apoio vizinho e a laje segue além da ponta) a meia altura entre o CG e o alto (VI.10d5i, D-1611; OBRA-4 ROOFTOP RPU 21: o projetista ancora a 12 cm com CG a 10)."""
    zc = _cota(z_cg, x)
    return (zc + _cota(z_max, x)) / 2.0 if alta else zc


def _cota(f, s: float) -> float:
    return float(f(s)) if callable(f) else float(f)


def _retos_das_pontas(ancoragem: str, c: CriteriosDetalhamento) -> tuple[float, float]:
    """Trecho reto no início e no fim: ativa ou passiva conforme a ancoragem da RPU. «Duplamente ativa» e «Alternada»
    (cada ponta tem cabos ativos) usam o reto da ativa nas duas (hipótese D-1157)."""
    if ancoragem == "Ativa à esquerda":
        return c.reto_ativa, c.reto_passiva
    if ancoragem == "Ativa à direita":
        return c.reto_passiva, c.reto_ativa
    return c.reto_ativa, c.reto_ativa


def _momento_nulo(s: list[float], m: list[float], apoio: float, alvo: float) -> float | None:
    """Distância do apoio ao primeiro ponto, indo para `alvo`, onde o momento deixa de ser negativo (interpolado);
    None se o momento no apoio não é negativo ou não muda de sinal até o alvo."""
    import bisect
    if not s:
        return None
    passo = 1 if alvo > apoio else -1
    i = min(max(bisect.bisect_left(s, apoio), 0), len(s) - 1)
    if passo < 0 and s[i] > apoio and i > 0:
        i -= 1
    if m[i] >= 0.0:
        return None
    while 0 <= i + passo < len(s) and (s[i + passo] - alvo) * passo <= 1e-9:
        j = i + passo
        if m[j] >= 0.0:
            x = s[i] + (s[j] - s[i]) * (-m[i]) / (m[j] - m[i])
            return abs(x - apoio)
        i = j
    return None


def _pico_positivo(s: list[float], m: list[float], a: float, b: float) -> float | None:
    """Abscissa do maior momento positivo da envoltória no vão [a, b] (o meio do patamar, se o máximo se repete);
    None se o vão não tem M > 0."""
    vals = [(x, v) for x, v in zip(s, m) if a - 1e-9 <= x <= b + 1e-9]
    if not vals:
        return None
    vmax = max(v for _x, v in vals)
    if vmax <= 0.0:
        return None
    xs = [x for x, v in vals if v >= vmax - 1e-9 * max(1.0, abs(vmax))]
    return (xs[0] + xs[-1]) / 2.0


def _baixo_no_pico(pico: float, a: float, b: float, ponta_a: bool, ponta_b: bool, reto_ini: float, reto_fim: float,
                   c: CriteriosDetalhamento) -> tuple[float, float]:
    """(xl, xr) do fundo do vão com o ponto baixo no pico do M+ (VI.10d5h, D-1610): onde o momento externo é maior
    a excentricidade também é, e o Mcab = P·(k − e) cobre o diagrama com menos força (Lin & Burns, 1981, cap. 10,
    «load balancing»: o cabo segue a forma do diagrama; Aalami, 2014, cap. 4: o baixo do vão extremo fica perto de
    0,4 L da ponta, onde está o pico do M+). Trecho reto %A centrado no pico. Limites: o trecho curvo de cada lado
    tem pelo menos a distância mínima para curvatura (limitada a 1/4 do vão), mais o reto da ancoragem na ponta."""
    L = b - a
    curva = min(c.curvatura_minima, L / 4.0)
    lo = a + (min(reto_ini, L / 4.0) if ponta_a else 0.0) + curva
    hi = b - (min(reto_fim, L / 4.0) if ponta_b else 0.0) - curva
    meia = c.reto_vao * L / 2.0
    if lo > hi:
        return (a + b) / 2.0 - meia, (a + b) / 2.0 + meia
    x = min(max(pico, lo), hi)
    return max(x - meia, lo), min(x + meia, hi)


def perfil_detalhado(comprimento: float, apoios: list[float], z_cg, z_min, z_max,
                     criterios: CriteriosDetalhamento | None = None, ancoragem: str = "Ativa à esquerda",
                     s: list[float] | None = None, m: list[float] | None = None, baixos: list[float] | None = None,
                     nome: str = "RPU", m_min: list[float] | None = None) -> tuple[vpro.Cabo, list[tuple[float, str]]]:
    """Cabo da RPU pelos critérios de Detalhamento (cotas z em cm, abscissas em m; z_cg, z_min, z_max são números ou
    funções de s, como em `elevacao_rpu.perfil_parabolico`). Devolve o cabo e os pontos notáveis (s, tipo).

    Por vão [a, c] de comprimento L (apoios = pontas e apoios internos):
    - ponto baixo: no vão extremo a %B·L da ponta (a semi-parábola vai do fim do trecho reto da ancoragem até ele);
      no vão interno no meio; trecho reto no fundo de %A·L (no vão extremo, do baixo para o apoio interno; no
      interno, centrado). Com `baixos` (opção «Diagrama de momentos»), o baixo de cada vão é o dado.
    - ponta: o cabo nasce no CG e segue reto, na tangente da semi-parábola, pelo comprimento reto da ancoragem. Com
      vértice no baixo xb, reto Lr e D = xb − (a + Lr): z = zb + k·(x − xb)², k = (zcg − zb)/(D² + 2·D·Lr)
      (a reta tangente em a + Lr passa por zcg em a).
    - apoio interno: parábolas invertidas (mesma conta de `perfil_parabolico`) com a inflexão a d do apoio: onde o
      momento se anula (envoltória máxima `m` ao longo de `s`) ou, sem isso, d = %C·L.
    - distância mínima para curvatura: cada trecho curvo tem pelo menos `curvatura_minima` (limitada à metade do
      trecho disponível).
    - vão sem momento positivo relevante (máximo < %M(+)·maior |M| da RPU, `m` dado): o cabo não desce; fica no alto
      entre apoios internos e, no vão extremo, sobe da ancoragem direto ao apoio.
    - com `m_min` (envoltória mínima; VI.10d5i, D-1611): o momento do vão é lido longe dos apoios internos (a até
      RAIO_VAO deles, no máximo 1/4 do vão: o pico junto da face do apoio é do apoio) e o vão só desce se, entre os
      pontos com M+ relevante, o M+ vencer o |M−| em pelo menos metade deles (D-1612; um pico isolado de M− não
      conta). Vão curto entre dois apoios (OBRA-4 ROOFTOP RPU 20) e vão extremo dominado pelo negativo (ROOFTOP RPU
      10) ficam no alto, como o perfil do projetista; a ponta de um vão extremo sem M+ e ponta contínua ancora a meia
      altura entre o CG e o alto (`_ancoragem`)."""
    c = criterios or CriteriosDetalhamento()
    nos = [0.0] + sorted(apoios) + [comprimento]
    nvaos = len(nos) - 1
    reto_ini, reto_fim = _retos_das_pontas(ancoragem, c)
    escala = max([abs(v) for v in (m or [])] + [0.0])
    pts: list[vpro.Ponto] = []
    notaveis: list[tuple[float, str]] = [(0.0, "ponta")]

    def add(x_m: float, z: float, dzdx: float) -> None:      # dzdx em cm/m (abscissas em m, cotas em cm)
        x = round(x_m * 100.0, 6)
        if pts and abs(pts[-1].x - x) < 1e-6:
            return
        pts.append(vpro.Ponto(x, z, math.degrees(math.atan(dzdx / 100.0))))

    def com_positivo(a: float, b: float, ponta_a: bool = True, ponta_b: bool = True) -> bool:
        if not m or not s or escala <= 0.0:
            return True

        if m_min is not None:
            folga = min(RAIO_VAO, (b - a) / 4.0)
            a, b = a + (0.0 if ponta_a else folga), b - (0.0 if ponta_b else folga)
        perto = [i for i, x in enumerate(s) if a - 1e-9 <= x <= b + 1e-9]
        if not perto:
            return False
        vmax = max(m[i] for i in perto)
        if vmax < c.m_positivo * escala:
            return False
        if m_min is not None:                                 # onde o M+ é relevante, ele vence o M− (D-1612)
            relev = [i for i in perto if m[i] >= c.m_positivo * escala and i < len(m_min)]
            perde = sum(1 for i in relev if -m_min[i] > m[i])
            if relev and 2 * perde > len(relev):
                return False
        return True

    for j in range(nvaos):
        a, b = nos[j], nos[j + 1]
        L = b - a
        ponta_a, ponta_b = j == 0, j == nvaos - 1
        meio = (a + b) / 2.0
        # trecho do fundo [xl, xr]
        if baixos is not None and j < len(baixos):
            xl = xr = baixos[j]
        elif ponta_a and ponta_b:
            xl, xr = a + c.semi_extremo * L, b - c.semi_extremo * L
            if xl > xr:
                xl = xr = meio
            if c.reto_vao > 0:
                xl, xr = min(xl, meio - c.reto_vao * L / 2), max(xr, meio + c.reto_vao * L / 2)
        elif ponta_a:
            xl = a + c.semi_extremo * L
            xr = xl + c.reto_vao * L
        elif ponta_b:
            xr = b - c.semi_extremo * L
            xl = xr - c.reto_vao * L
        else:
            xl, xr = meio - c.reto_vao * L / 2, meio + c.reto_vao * L / 2
        positivo = com_positivo(a, b, ponta_a, ponta_b)
        if c.baixo_no_pico and baixos is None and positivo and m and s:
            pico = _pico_positivo(s, m, a, b)
            if pico is not None:
                xl, xr = _baixo_no_pico(pico, a, b, ponta_a, ponta_b, reto_ini, reto_fim, c)
        if not positivo:                                      # sem M(+) relevante: o cabo não desce
            if ponta_a and not ponta_b:
                xl = xr = b
            elif ponta_b and not ponta_a:
                xl = xr = a
            elif not ponta_a and not ponta_b:
                xl = xr = meio
        zb = _cota(z_max if not positivo else z_min, (xl + xr) / 2.0)
        cmin = c.curvatura_minima

        # metade esquerda: a → xl
        if ponta_a:
            lr = min(reto_ini, max(xl - a, 0.0) / 2.0)
            D = xl - (a + lr)
            if D < cmin and baixos is None and positivo:      # semi-parábola curta: o baixo vai até a curvatura mín.
                xl = min(a + lr + cmin, meio if ponta_b else b - min(cmin, L / 2.0))
                xr = max(xr, xl)
                D = xl - (a + lr)
            zc = _ancoragem(z_cg, z_max, a, m_min is not None and not positivo
                            and ponta_continua(m_min, s or [], a, c.m_positivo))
            if D > 1e-9:
                k = (zc - zb) / (D * D + 2.0 * D * lr)
                inc = -2.0 * k * D
                add(a, zc, inc)
                if lr > 1e-9:
                    add(a + lr, zb + k * D * D, inc)
            else:
                add(a, zc, 0.0)
            add(xl, zb, 0.0)
        else:
            za = _cota(z_max, a)
            Dt = xl - a
            if Dt > 1e-9 and abs(za - zb) > 1e-12:
                d = (_momento_nulo(s or [], m or [], a, xl) if c.inflexao_momento_nulo and m else None)
                d = c.semi_apoio * L if d is None else d
                lim = min(cmin, Dt / 2.0)
                d = min(max(d, lim), Dt - lim)
                zi = za - (za - zb) * d / Dt
                add(a, za, 0.0)
                add(a + d, zi, -2.0 * (za - zb) / Dt)
            else:
                add(a, za, 0.0)
            add(xl, zb, 0.0)
        if xr > xl + 1e-9:
            add(xr, zb, 0.0)
        if positivo:
            notaveis.append(((xl + xr) / 2.0, "baixo"))

        # metade direita: xr → b
        if ponta_b:
            lr = min(reto_fim, max(b - xr, 0.0) / 2.0)
            D = (b - lr) - xr
            zc = _ancoragem(z_cg, z_max, b, m_min is not None and not positivo
                            and ponta_continua(m_min, s or [], b, c.m_positivo))
            if D > 1e-9:
                k = (zc - zb) / (D * D + 2.0 * D * lr)
                inc = 2.0 * k * D
                if lr > 1e-9:
                    add(b - lr, zb + k * D * D, inc)
                add(b, zc, inc)
            else:
                add(b, zc, 0.0)
            notaveis.append((b, "ponta"))
        else:
            za = _cota(z_max, b)
            Dt = b - xr
            if Dt > 1e-9 and abs(za - zb) > 1e-12:
                d = (_momento_nulo(s or [], m or [], b, xr) if c.inflexao_momento_nulo and m else None)
                d = c.semi_apoio * L if d is None else d
                lim = min(cmin, Dt / 2.0)
                d = min(max(d, lim), Dt - lim)
                zi = za - (za - zb) * d / Dt
                add(b - d, zi, 2.0 * (za - zb) / Dt)
            add(b, za, 0.0)
            notaveis.append((b, "apoio"))
    return vpro.Cabo(nome, elevacao=pts), notaveis


# --- comandos de edição do perfil -----------------------------------------------------------------
def _cabo(ev, pts: list[vpro.Ponto]) -> vpro.Cabo:
    c = ev.cabo
    return vpro.Cabo(c.nome, c.n, c.cordoalha, c.protensao, c.placas, sorted(pts, key=lambda p: p.x))


def _z_de_e(ev, x_cm: float, e_m: float) -> float:
    """z (cm, a partir do fundo mais baixo) da excentricidade e (m) na abscissa x, dentro dos limites do cabo."""
    from estructo.lajes.elevacao_rpu import _mais_proxima
    s = x_cm / 100.0
    z = 100.0 * (ev.secao_em(s).cg - ev.referencia + e_m)
    if ev.limites_z:
        lo, hi = _mais_proxima(ev.estacoes, ev.limites_z, s)
        z = min(max(z, lo), hi)
    return z


def _e_de_z(ev, x_cm: float, z: float) -> float:
    return z / 100.0 + ev.referencia - ev.secao_em(x_cm / 100.0).cg


def _inclinacao(cabo: vpro.Cabo, x: float, dx: float = 0.01) -> float:
    """dz/dx do cabo em x (cm/cm), por diferença central."""
    return (cabo.z(x + dx) - cabo.z(x - dx)) / (2.0 * dx)


def _ponto_do_cabo(cabo: vpro.Cabo, x: float) -> vpro.Ponto:
    return vpro.Ponto(x, cabo.z(x), math.degrees(math.atan(_inclinacao(cabo, x))))


def indice_em(ev, x_cm: float, tol: float = 1e-6) -> int | None:
    return next((i for i, p in enumerate(ev.cabo.elevacao) if abs(p.x - x_cm) <= tol), None)


def inserir_ponto(ev, x_cm: float) -> list[vpro.Ponto]:
    """«Inserir ponto»: ponto novo na abscissa x, sobre o perfil atual (mesma cota e tangente: o perfil não muda)."""
    pts = list(ev.cabo.elevacao)
    if not pts[0].x < x_cm < pts[-1].x or indice_em(ev, x_cm) is not None:
        return pts
    pts.append(_ponto_do_cabo(ev.cabo, x_cm))
    return sorted(pts, key=lambda p: p.x)


def apagar_ponto(ev, i: int) -> list[vpro.Ponto]:
    """«Apagar ponto»: tira um ponto interno (as pontas ficam)."""
    pts = list(ev.cabo.elevacao)
    if 0 < i < len(pts) - 1:
        del pts[i]
    return pts


def excentricidade_num_ponto(ev, x_cm: float, e_m: float) -> list[vpro.Ponto]:
    """«Excentricidade num ponto»: põe o cabo na excentricidade e (m, + acima do CG) na abscissa x; cria o ponto se não
    existe e mantém a tangente dele; respeita os limites do cabo (cobrimento + bainha)."""
    pts = inserir_ponto(ev, x_cm)
    i = next((k for k, p in enumerate(pts) if abs(p.x - x_cm) <= 1e-6), None)
    if i is None:
        return pts
    pts[i] = vpro.Ponto(pts[i].x, _z_de_e(ev, x_cm, e_m), pts[i].theta)
    return pts


def faixa(ev, x0_cm: float, x1_cm: float, e_m: float) -> list[vpro.Ponto]:
    """«Excentricidade numa faixa»: o cabo reto e horizontal na excentricidade e entre x0 e x1 (os pontos de dentro saem;
    nas duas pontas da faixa, tangente horizontal)."""
    x0, x1 = sorted((x0_cm, x1_cm))
    pts = [p for p in ev.cabo.elevacao if not x0 - 1e-6 <= p.x <= x1 + 1e-6]
    for x in (x0, x1):
        pts.append(vpro.Ponto(x, _z_de_e(ev, x, e_m), 0.0))
    return sorted(pts, key=lambda p: p.x)


def escalar(ev, fator: float, x0_cm: float | None = None, x1_cm: float | None = None) -> list[vpro.Ponto]:
    """«Escalar»: multiplica a excentricidade (e as tangentes) dos pontos entre x0 e x1 (padrão: todos) pelo fator,
    dentro dos limites do cabo."""
    a = ev.cabo.elevacao[0].x if x0_cm is None else min(x0_cm, x1_cm)
    b = ev.cabo.elevacao[-1].x if x1_cm is None else max(x0_cm, x1_cm)
    saida = []
    for p in ev.cabo.elevacao:
        if a - 1e-6 <= p.x <= b + 1e-6:
            e = _e_de_z(ev, p.x, p.z)
            th = math.degrees(math.atan(fator * math.tan(math.radians(p.theta))))
            saida.append(vpro.Ponto(p.x, _z_de_e(ev, p.x, fator * e), th))
        else:
            saida.append(p)
    return saida


def _tg(dzdx: float) -> float:
    return math.degrees(math.atan(dzdx))


def parabola(ev, i: int) -> list[vpro.Ponto]:
    """«Parábola» com o ponto central i: vértice em i (tangente horizontal) e parábolas até os pontos vizinhos, cuja
    tangente passa a ser a da parábola: dz/dx = 2·(z_viz − z_i)/(x_viz − x_i)."""
    pts = list(ev.cabo.elevacao)
    if not 0 < i < len(pts) - 1:
        return pts
    v = pts[i]
    pts[i] = vpro.Ponto(v.x, v.z, 0.0)
    for j in (i - 1, i + 1):
        p = pts[j]
        pts[j] = vpro.Ponto(p.x, p.z, _tg(2.0 * (p.z - v.z) / (p.x - v.x)))
    return pts


def transicao_parabolica(ev, i: int) -> list[vpro.Ponto]:
    """«Transição parabólica» a partir do ponto i até o i+1: duas parábolas invertidas com tangente horizontal nas
    pontas e inflexão no meio, onde z = média e dz/dx = 2·Δz/Δx."""
    pts = list(ev.cabo.elevacao)
    if not 0 <= i < len(pts) - 1:
        return pts
    a, b = pts[i], pts[i + 1]
    pts[i], pts[i + 1] = vpro.Ponto(a.x, a.z, 0.0), vpro.Ponto(b.x, b.z, 0.0)
    pts.insert(i + 1, vpro.Ponto((a.x + b.x) / 2.0, (a.z + b.z) / 2.0, _tg(2.0 * (b.z - a.z) / (b.x - a.x))))
    return pts


def semi_parabola(ev, i: int, vertice_no_inicio: bool = True) -> list[vpro.Ponto]:
    """«Semi-parábola» do ponto i ao i+1: uma parábola com o vértice (tangente horizontal) num dos dois pontos e no
    outro a tangente 2·Δz/Δx."""
    pts = list(ev.cabo.elevacao)
    if not 0 <= i < len(pts) - 1:
        return pts
    a, b = pts[i], pts[i + 1]
    t = _tg(2.0 * (b.z - a.z) / (b.x - a.x))
    if vertice_no_inicio:
        pts[i], pts[i + 1] = vpro.Ponto(a.x, a.z, 0.0), vpro.Ponto(b.x, b.z, t)
    else:
        pts[i], pts[i + 1] = vpro.Ponto(a.x, a.z, t), vpro.Ponto(b.x, b.z, 0.0)
    return pts


def espelhar(ev, x0_cm: float | None = None, x1_cm: float | None = None) -> list[vpro.Ponto]:
    """«Espelhar perfil»: o trecho entre x0 e x1 (padrão: o cabo todo) fica espelhado em relação ao meio dele, com as
    excentricidades (não as cotas) levadas de x para x0 + x1 − x e as tangentes de sinal trocado."""
    pts = ev.cabo.elevacao
    a = pts[0].x if x0_cm is None else min(x0_cm, x1_cm)
    b = pts[-1].x if x1_cm is None else max(x0_cm, x1_cm)
    fora = [p for p in pts if not a - 1e-6 <= p.x <= b + 1e-6]
    dentro = [p for p in pts if a - 1e-6 <= p.x <= b + 1e-6]
    if x0_cm is not None and indice_em(ev, a) is None:
        dentro.append(_ponto_do_cabo(ev.cabo, a))
    if x1_cm is not None and indice_em(ev, b) is None:
        dentro.append(_ponto_do_cabo(ev.cabo, b))
    novos = []
    for p in dentro:
        x = a + b - p.x
        novos.append(vpro.Ponto(x, _z_de_e(ev, x, _e_de_z(ev, p.x, p.z)), -p.theta))
    return sorted(fora + novos, key=lambda p: p.x)


def espacamento_maximo(ev, passo_cm: float = ESPACAMENTO_PONTOS) -> list[vpro.Ponto]:
    """«Espaçamento máximo entre pontos»: põe pontos sobre o perfil atual até nenhum intervalo passar do passo (o perfil
    não muda; mais pontos para editar)."""
    pts = list(ev.cabo.elevacao)
    novos = []
    for a, b in zip(pts, pts[1:]):
        n = math.ceil((b.x - a.x) / passo_cm - 1e-9)
        for k in range(1, n):
            novos.append(_ponto_do_cabo(ev.cabo, a.x + (b.x - a.x) * k / n))
    return sorted(pts + novos, key=lambda p: p.x)


def copiar_perfil(ev_origem, ev_destino) -> list[vpro.Ponto]:
    """«Copiar perfil» de outra RPU: as abscissas na mesma proporção do comprimento e as mesmas excentricidades (cada
    uma dentro dos limites da RPU de destino)."""
    f = ev_destino.comprimento / ev_origem.comprimento
    saida = []
    for p in ev_origem.cabo.elevacao:
        x = p.x * f
        th = math.degrees(math.atan(math.tan(math.radians(p.theta)) / f))
        saida.append(vpro.Ponto(x, _z_de_e(ev_destino, x, _e_de_z(ev_origem, p.x, p.z)), th))
    return saida


def para_gravar(pts: list[vpro.Ponto]) -> list[tuple[float, float, float]]:
    """O perfil como a RPU guarda (x cm, z cm, θ graus), arredondado a 0,01 mm."""
    return [(round(p.x, 3), round(p.z, 4), round(p.theta, 5)) for p in pts]


# --- catálogo de perfis (LP.3c2) ---------------------------------------------------------------------
# «Catalogar» e «Importar» do grupo «Catálogo de perfil» do EAGLPRO (o LPERFIS do TQS grava em <edifício>\PERFIS.DAT;
# no Estructo, `Edificio.perfis_cabos`). O perfil vai para o catálogo como EXCENTRICIDADE (cm, do CG local), para
# servir a RPU de outra espessura; na importação, as abscissas vão na proporção do comprimento (como «Copiar
# perfil»), com as opções da janela do TQS: «Espelhar perfil» e «Transladar perfil» (cm, + para cima).
def para_catalogo(ev) -> list[tuple[float, float, float]]:
    """(x cm, e cm, θ graus) de cada ponto do cabo da elevação."""
    return [(round(p.x, 3), round(100.0 * _e_de_z(ev, p.x, p.z), 4), round(p.theta, 5)) for p in ev.cabo.elevacao]


def do_catalogo(ev_destino, pontos: list[tuple[float, float, float]], comprimento_origem_cm: float,
                espelhar_perfil: bool = False, transladar_cm: float = 0.0) -> list[vpro.Ponto]:
    """Pontos do cabo da RPU de destino a partir de um perfil do catálogo: x′ = x·f, f = L destino/L origem, e
    tg θ′ = tg θ/f (a mesma curva esticada na horizontal: dz/dx cai na razão f); espelhado, x′ = L − x′ e θ′ = −θ′;
    a excentricidade somada à translação e posta dentro dos limites do cabo da RPU de destino."""
    L = 100.0 * ev_destino.comprimento
    f = L / float(comprimento_origem_cm)
    saida = []
    for x, e, th in pontos:
        xn = float(x) * f
        tn = math.degrees(math.atan(math.tan(math.radians(float(th))) / f))
        if espelhar_perfil:
            xn, tn = L - xn, -tn
        en = (float(e) + float(transladar_cm)) / 100.0
        saida.append(vpro.Ponto(round(xn, 6), _z_de_e(ev_destino, xn, en), tn))
    return sorted(saida, key=lambda p: p.x)


def alturas_do_catalogo(alturas, comprimento_origem_m: float, comprimento_destino_m: float,
                        espelhar_perfil: bool = False) -> list[tuple[float, float, float]]:
    """«Copiar seção»: as faixas de altura da RPU de origem na mesma proporção do comprimento (espelhadas junto)."""
    f = comprimento_destino_m / comprimento_origem_m
    saida = []
    for a, b, h in alturas:
        a, b = float(a) * f, float(b) * f
        if espelhar_perfil:
            a, b = comprimento_destino_m - b, comprimento_destino_m - a
        saida.append((round(a, 4), round(b, 4), float(h)))
    return sorted(saida)
