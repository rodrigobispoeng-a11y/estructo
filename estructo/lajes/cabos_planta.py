"""Cabos em planta das lajes protendidas (LP.5, aba «Cabos» do editor, como o EAGLPRO do TQS). Sem Qt.

«Gerar todos» do EAGLPRO (levantamento de 05/12/2026): um cabo por feixe ao longo de cada RPU, no espaçamento da
largura, com o número de cabos, a força e o perfil do detalhamento da RPU (modo Elevação), a ancoragem da RPU em cada
ponta e o alongamento medido na ponta ativa. Os cabos recebem a numeração da RPU (Eng. Rodrigo, 05/12/2026 19h42).
O dado do cabo e a geometria em planta estão em `estructo.modelo.protensao_lajes` (`CaboLaje`, `cabos_da_rpu`).

Alongamento (NBR 6118:2023, 9.6.3.3.2.2, atrito P(x) = Pi·e^−(μ·Σα + k·x)): Δℓ = ∫P(x)dx / (Ep·Ap) ao longo do trecho
puxado por aquela ponta, com Σα pela inclinação do perfil, como o `perdas_da_rpu` do modo Perdas. Puxado dos dois
lados, cada ponta puxa até onde os dois diagramas de atrito se cruzam (hipótese D-1232).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from estructo.modelo import protensao_lajes as pl
from estructo.lajes import esforcos_rpu as er

PONTOS_INTEGRACAO = 2001        # malha fina para o trecho de cada ponta (o cruzamento cai entre estações)


def alongamentos(s: list[float], z_cm: list[float], p0: float, eap: float, mu: float, k: float) -> dict:
    """Alongamentos (mm) de um cabo de perfil (s m, z cm) com força Pi = `p0` (kN) na saída do macaco e rigidez axial
    `eap` = Ep·Ap (kN): {"inicio": puxado só do início, "fim": puxado só do fim, "dupla": (início, fim) puxado dos dois
    lados}."""
    from estructo.protensao.vigacalc import protensao_calculo as pc
    s_ = np.asarray(s, dtype=float)
    x = s_ - s_[0]
    L = float(x[-1])
    alfa = pc._alfa_acumulado(s_, np.asarray(z_cm, dtype=float))
    xf = np.linspace(0.0, L, PONTOS_INTEGRACAO)
    af = np.interp(xf, x, alfa)
    p_esq = p0 * np.exp(-(mu * af + k * xf))
    p_dir = p0 * np.exp(-(mu * (af[-1] - af) + k * (L - xf)))

    def mm(p, a, b) -> float:
        m = (xf >= a - 1e-12) & (xf <= b + 1e-12)
        return float(np.trapezoid(p[m], xf[m])) / eap * 1000.0

    # cruzamento dos dois diagramas: o primeiro ponto em que o puxado do fim passa o puxado do início
    d = p_dir - p_esq
    j = int(np.argmax(d >= 0.0)) if np.any(d >= 0.0) else len(xf) - 1
    if 0 < j < len(xf) and d[j - 1] < 0.0 <= d[j]:
        xc = xf[j - 1] + (xf[j] - xf[j - 1]) * (-d[j - 1]) / (d[j] - d[j - 1])
    else:
        xc = xf[j]
    pc_ = float(np.interp(xc, xf, p_esq))
    xi = np.append(xf[xf < xc], xc)
    pi_ = np.append(p_esq[xf < xc], pc_)
    xd = np.insert(xf[xf > xc], 0, xc)
    pd_ = np.insert(p_dir[xf > xc], 0, float(np.interp(xc, xf, p_dir)))
    dupla = (float(np.trapezoid(pi_, xi)) / eap * 1000.0, float(np.trapezoid(pd_, xd)) / eap * 1000.0)
    return {"inicio": mm(p_esq, 0.0, L), "fim": mm(p_dir, 0.0, L), "dupla": dupla}


def alongamentos_da_rpu(ev, rpu, mu: float, k: float, ep: float) -> dict:
    """Os alongamentos de um cabo da RPU, pelo perfil e pela força da elevação `ev` (`lajes.elevacao_rpu`); Ep em MPa."""
    from estructo.lajes import elevacao_rpu as el
    ap = el.area_por_cabo(rpu)                                                                       # m² por cabo
    z = [ev.cabo.z(x * 100.0) for x in ev.estacoes]
    return alongamentos(ev.estacoes, z, ev.p0, ep * 1000.0 * ap, mu, k)


@dataclass
class Geracao:
    """Resultado do «Gerar todos»: os cabos novos (todas as RPUs do pavimento) e os avisos."""
    cabos: list = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    por_rpu: dict[str, int] = field(default_factory=dict)


@er.campos_guardados()          # RR.19: as RPUs da mesma grelha reaproveitam os campos de momento
def gerar_todos(grelha, edificio, pavimento, central: dict) -> Geracao:
    """Os cabos de todas as RPUs do pavimento, nas duas direções (o «Gerar todos» do EAGLPRO regera todos): número de
    cabos, força e perfil pela elevação da RPU (`detalhar_rpus.elevacao_completa`, a mesma do modo Elevação). Sem a
    grelha resolvida, a RPU com número de cabos dado usa esse número, sem força nem alongamento (com aviso); sem ele,
    fica sem cabos."""
    from estructo.lajes import detalhar_rpus as dt
    from estructo.lajes import pavplus
    g = Geracao()
    for rpu in pavimento.rpus:
        if len(rpu.pontos) < 2 or rpu.largura <= 0:
            g.avisos.append(f"{rpu.nome}: linha ou largura inválida, sem cabos")
            continue
        ev = None
        if grelha is not None:
            try:
                _env, ev, c = dt.elevacao_completa(grelha, edificio, pavimento, rpu, central, especiais=False)
            except Exception as erro:       # noqa: BLE001 — RPU sem esforços (fora das lajes): segue com as outras
                g.avisos.append(f"{rpu.nome}: sem elevação ({str(erro)[:80]})")
        if ev is not None:
            from estructo.lajes import edicao_cabos as ec
            al = alongamentos_da_rpu(ev, rpu, float(c["mu"]), float(c["k"]), float(c["ep"]))
            pos = pavplus.posicoes_dos_cabos(pavimento, rpu, ev.n_adotado, central)      # LP.10: nas nervuras
            g.avisos.extend(pos.avisos)
            cabos = pl.cabos_da_rpu(rpu, ev.n_adotado, ev.p0, al, pos.posicoes)
            alturas = ec.alturas_da_elevacao(ev)          # LP.5b: altura do eixo do fundo, para os cruzamentos
            for cabo in cabos:
                cabo.alturas = list(alturas)
        elif rpu.numero_cabos > 0:
            g.avisos.append(f"{rpu.nome}: {rpu.numero_cabos} cabo(s) dos dados da RPU, sem a elevação (força e "
                            "alongamentos zerados)")
            pos = pavplus.posicoes_dos_cabos(pavimento, rpu, rpu.numero_cabos, central)
            g.avisos.extend(pos.avisos)
            cabos = pl.cabos_da_rpu(rpu, rpu.numero_cabos, posicoes=pos.posicoes)
        else:
            g.avisos.append(f"{rpu.nome}: sem elevação nem número de cabos, sem cabos")
            continue
        if pl.numero_da_rpu(rpu) == 0:
            g.avisos.append(f"{rpu.nome}: o nome não tem número; os cabos ficam com o número 0 (use «Renumerar»)")
        g.cabos.extend(cabos)
        g.por_rpu[rpu.id] = len(cabos)
    for cabo in g.cabos:
        aplicar_desenho_das_ancoragens(cabo, central)
    if g.cabos and str(central.get("desviar_ao_gerar", "Não")) == "Sim":
        g.avisos.extend(aplicar_desvio(g.cabos, edificio, pavimento, central))
    return g


def aplicar_desenho_das_ancoragens(cabo, central: dict) -> None:
    """Grava no cabo os critérios do desenho das cordoalhas junto das ancoragens (LP.10b, cm → m): separação das
    placas, trecho reto na ativa e na passiva e a razão do desvio (12D). Critério ausente: o padrão do cabo."""
    for campo, chave, escala in (("separacao_ancoragens", "separacao_ancoragens", 0.01),
                                 ("reto_ativa", "reto_ativa", 0.01), ("reto_passiva", "reto_passiva", 0.01),
                                 ("desvio_cordoalhas", "desvio_cordoalhas", 1.0)):
        if central.get(chave) is not None:
            setattr(cabo, campo, float(central[chave]) * escala)


def aplicar_desvio(cabos: list, edificio, pavimento, central: dict) -> list[str]:
    """LP.5b: desvia em planta (no lugar) os cabos que passam por furos e pilares, pelos critérios «lajes_prot_*»
    (`edicao_cabos.desviar`); devolve os avisos, com uma linha por cabo desviado."""
    d = desvio_dos_cabos(cabos, edificio, pavimento, central)
    por_id = {c.id: c for c in cabos}
    for ident, campos in d.campos.items():
        for k, v in campos.items():
            setattr(por_id[ident], k, v)
    return d.avisos + ([f"{len(d.campos)} cabo(s) desviado(s) em furos e pilares (NBR 6118, 20.3.2.5)"]
                       if d.campos else [])


def desvio_dos_cabos(cabos: list, edificio, pavimento, central: dict):
    from estructo.lajes import edicao_cabos as ec
    return ec.desviar(cabos, ec.obstaculos_do_pavimento(edificio, pavimento),
                      folga_furo=float(central.get("folga_furo", 7.5)) / 100.0,
                      folga_pilar=float(central.get("folga_pilar", 7.5)) / 100.0,
                      inclinacao=1.0 / float(central.get("inclinacao_desvio", 10.0)),
                      cabos_no_pilar=int(round(float(central.get("cabos_no_pilar", 2)))))


# --- desenho do cabo em planta ---------------------------------------------------------------------------------------
# Desenho do EAGLPRO (capturas 30 e 34, EST-LAJE-PROT, LP.5a, D-1232) com as regras do Eng. Rodrigo de 07/12/2026
# (LP.10b, D-1274): perto de cada ancoragem o feixe se abre nas cordoalhas, paralelas a `separacao_ancoragens` (8 cm,
# critério) umas das outras, a distância real entre as placas; ficam RETAS por `reto_ativa`/`reto_passiva` (50 cm,
# critérios do Detalhamento) da ponta para dentro e só então desviam em planta até o eixo do feixe, cada uma num
# comprimento de `desvio_cordoalhas` × D (12D), D = o seu afastamento do eixo (o cateto oposto do desvio visto como a
# hipotenusa de um triângulo retângulo). Na ativa, as cordoalhas passam da ponta do cabo até a placa, 36 cm para fora (o
# trecho para o macaco), e cada uma tem a cunha: triângulo com o vértice 23 cm além da placa e a base de ±4 cm na
# placa; o eixo começa na ponta. Na passiva, a placa fica na ponta e o eixo começa no fim do trecho reto. As
# cordoalhas abertas são tracejadas.
SEPARACAO_CORDOALHAS = 0.08     # m, padrão (o cabo guarda a do critério)
TRECHO_RETO = 0.50              # m, padrão do trecho reto da ponta para dentro (o cabo guarda o do critério)
DESVIO_CORDOALHAS = 12.0        # padrão do comprimento do desvio ÷ afastamento lateral (12D)
FRACAO_MAXIMA_PONTA = 0.4       # cabo curto: reto + desvio de cada ponta encolhem até caber em 40 % do cabo
PONTA_ATIVA = 0.36              # m, da ponta do cabo à placa da ativa
CONE = 0.23                     # m, da placa ao vértice da cunha
MEIA_BASE_CONE = 0.04           # m
FOLGA_PLACA = 0.03              # m, a placa passa da cordoalha de fora
TRACO, VAZIO = 0.20, 0.05       # m, tracejado das cordoalhas abertas (captura 30)
# Regra do Eng. Rodrigo (06/12/2026): até 4 cordoalhas por cabo, uma flecha (cunha) por cordoalha; acima de 4, uma flecha
# só, com a indicação «nC» (5C, 6C…), e o feixe não se abre.
MAX_CORDOALHAS_ABERTAS = 4
FOLGA_ROTULO = 0.12             # m, do vértice da cunha ao texto «nC», para fora


def separacao_do_cabo(cabo) -> float:
    """Distância (m) entre eixos das cordoalhas abertas e das placas do cabo (critério gravado; senão 8 cm)."""
    return float(getattr(cabo, "separacao_ancoragens", SEPARACAO_CORDOALHAS) or SEPARACAO_CORDOALHAS)


def afastamentos_das_cordoalhas(cabo) -> list[float]:
    """Afastamento lateral (m, + à esquerda de quem anda no sentido do cabo) de cada cordoalha aberta; [0] com uma
    cordoalha ou mais de 4 (o feixe não se abre)."""
    nc = max(1, int(cabo.cordoalhas))
    if nc > MAX_CORDOALHAS_ABERTAS:
        nc = 1
    sep = separacao_do_cabo(cabo)
    return [(i - (nc - 1) / 2.0) * sep for i in range(nc)]


def trecho_reto(cabo, ponta: str) -> float:
    """Trecho reto (m) das cordoalhas da ponta para dentro, pelo tipo de ancoragem da ponta."""
    tipo = cabo.ancoragem_inicio if ponta == "inicio" else cabo.ancoragem_fim
    campo = "reto_ativa" if tipo == "Ativa" else "reto_passiva"
    return max(float(getattr(cabo, campo, TRECHO_RETO)), 0.0)


def abertura_da_ponta(cabo, ponta: str, total: float, desvio_maximo: float) -> tuple[float, float]:
    """(trecho reto, fator de encolhimento k) da ponta: k = 1, salvo no cabo curto, em que o reto e o maior desvio
    (`desvio_maximo`, m) encolhem juntos para caber em 40 % do cabo."""
    reto = trecho_reto(cabo, ponta)
    soma = reto + desvio_maximo
    k = min(1.0, FRACAO_MAXIMA_PONTA * total / soma) if soma > 0 else 1.0
    return reto * k, k


def razao_do_desvio(cabo) -> float:
    return max(float(getattr(cabo, "desvio_cordoalhas", DESVIO_CORDOALHAS) or 0.0), 0.0)


def linhas_do_cabo(cabo) -> list[list[tuple[float, float]]]:
    """As polilinhas (m) do cabo em planta como o EAGLPRO: eixo, cordoalhas abertas nas pontas (retas e depois o
    desvio de 12D da de fora, todas fechando no mesmo ponto), placas e cunhas da ativa."""
    import math
    pts = [tuple(p) for p in cabo.pontos]
    if len(pts) < 2:
        return []
    total = pl.comprimento_do_cabo(cabo)
    desv = afastamentos_das_cordoalhas(cabo)
    razao = razao_do_desvio(cabo)
    desvio_max = razao * max(abs(t) for t in desv)

    def no(ponta: str, s: float, t: float):
        """Ponto a `s` (m) da ponta para dentro (negativo = para fora) e `t` para a esquerda de quem olha para dentro."""
        a, b = (pts[0], pts[1]) if ponta == "inicio" else (pts[-1], pts[-2])
        n = max(math.dist(a, b), 1e-9)
        ux, uy = (b[0] - a[0]) / n, (b[1] - a[1]) / n
        return (a[0] + s * ux - t * uy, a[1] + s * uy + t * ux)

    linhas = []
    ativa = {"inicio": cabo.ancoragem_inicio == "Ativa", "fim": cabo.ancoragem_fim == "Ativa"}
    aberta = len(desv) > 1
    abertura = {p: abertura_da_ponta(cabo, p, total, desvio_max) for p in ("inicio", "fim")}
    # eixo: da ponta ativa (ou do fim do trecho reto, na passiva) até o outro lado
    s0 = 0.0 if ativa["inicio"] or not aberta else abertura["inicio"][0]
    s1 = 0.0 if ativa["fim"] or not aberta else abertura["fim"][0]
    eixo = pl.polilinha_deslocada(pts, 0.0)
    if s0 > 0 or s1 > 0:
        eixo = _aparar(eixo, s0, s1)
    linhas.append(eixo)
    for ponta in ("inicio", "fim"):
        reto, k = abertura[ponta]
        inicio_cord = -PONTA_ATIVA - CONE if ativa[ponta] else 0.0
        for t in desv:
            if aberta:                       # trecho reto tracejado, como o EAGLPRO, e o desvio de 12D até o eixo
                # traços de até TRACO, com traço nas duas pontas (na placa e onde o desvio começa)
                comp = reto - inicio_cord
                m = max(1, math.ceil((comp + VAZIO) / (TRACO + VAZIO) - 1e-9))
                traco = (comp - (m - 1) * VAZIO) / m
                for j in range(m):
                    s = inicio_cord + j * (traco + VAZIO)
                    linhas.append([no(ponta, s, t), no(ponta, s + traco, t)])
                if abs(t) > 1e-12:           # todas fecham no mesmo ponto: 12D da cordoalha de fora
                    linhas.append([no(ponta, reto, t), no(ponta, reto + desvio_max * k, 0.0)])
            elif ativa[ponta]:
                linhas.append([no(ponta, inicio_cord, 0.0), no(ponta, 0.0, 0.0)])
        meia = max(desv) + (MEIA_BASE_CONE if ativa[ponta] else FOLGA_PLACA)
        s_placa = -PONTA_ATIVA if ativa[ponta] else 0.0
        linhas.append([no(ponta, s_placa, -meia), no(ponta, s_placa, meia)])
        if ativa[ponta]:
            for t in desv:
                linhas.append([no(ponta, s_placa, t - MEIA_BASE_CONE), no(ponta, s_placa - CONE, t),
                               no(ponta, s_placa, t + MEIA_BASE_CONE)])
    return linhas


def rotulos_do_cabo(cabo) -> list[tuple[str, tuple[float, float]]]:
    """Os textos «nC» do cabo com mais de 4 cordoalhas (regra do Eng. Rodrigo, 06/12/2026): um em cada ponta ativa,
    além do vértice da cunha, no eixo; [] até 4 cordoalhas."""
    import math
    nc = int(cabo.cordoalhas)
    pts = [tuple(p) for p in cabo.pontos]
    if nc <= MAX_CORDOALHAS_ABERTAS or len(pts) < 2:
        return []
    saida = []
    for ponta, a, b in (("inicio", pts[0], pts[1]), ("fim", pts[-1], pts[-2])):
        if getattr(cabo, f"ancoragem_{ponta}") != "Ativa":
            continue
        n = max(math.dist(a, b), 1e-9)
        s = -(PONTA_ATIVA + CONE + FOLGA_ROTULO)
        saida.append((f"{nc}C", (a[0] + s * (b[0] - a[0]) / n, a[1] + s * (b[1] - a[1]) / n)))
    return saida


def _aparar(linha, s0: float, s1: float):
    """A polilinha sem os primeiros `s0` m e os últimos `s1` m."""
    import math

    def cortar(p, s):
        saida, falta = [], s
        for a, b in zip(p, p[1:]):
            d = math.dist(a, b)
            if saida:
                saida.append(b)
            elif d > falta:
                f = falta / d
                saida = [(a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])), b]
            else:
                falta -= d
        return saida or [p[-1]]
    linha = cortar(list(linha), s0) if s0 > 0 else list(linha)
    return list(reversed(cortar(list(reversed(linha)), s1))) if s1 > 0 else linha


# LP.5b: ancoragem intermediária em planta, como o ícone do EAGLPRO («Inserir intermediária»: o cabo passa por dentro de
# um retângulo): a caixa da emenda com 15 cm ao longo do cabo e a placa no meio, 2 cm além das cordoalhas de fora
# (HIPÓTESE D-1233; Eng. Rodrigo, 06/12/2026: «diminua o tamanho do símbolo», era 30 cm e 4 cm)
COMPRIMENTO_INTERMEDIARIA = 0.15    # m
FOLGA_INTERMEDIARIA = 0.02          # m, da cordoalha de fora à caixa


def linhas_das_intermediarias(cabo) -> list[list[tuple[float, float]]]:
    """Polilinhas (m) das ancoragens intermediárias do cabo: a caixa e a placa em cada abscissa de `intermediarias`."""
    import math
    from estructo.lajes import edicao_cabos as ec
    pts = [tuple(p) for p in cabo.pontos]
    if len(pts) < 2 or not cabo.intermediarias:
        return []
    nc = max(1, int(cabo.cordoalhas))
    if nc > MAX_CORDOALHAS_ABERTAS:
        nc = 1
    meia = (nc - 1) / 2.0 * separacao_do_cabo(cabo) + FOLGA_INTERMEDIARIA
    saida = []
    for s in cabo.intermediarias:
        a = ec.ponto_em(pts, s - COMPRIMENTO_INTERMEDIARIA / 2.0)
        b = ec.ponto_em(pts, s + COMPRIMENTO_INTERMEDIARIA / 2.0)
        n = max(math.dist(a, b), 1e-9)
        ux, uy = (b[0] - a[0]) / n, (b[1] - a[1]) / n
        vx, vy = -uy, ux
        m = ec.ponto_em(pts, s)
        saida.append([(a[0] + meia * vx, a[1] + meia * vy), (b[0] + meia * vx, b[1] + meia * vy),
                      (b[0] - meia * vx, b[1] - meia * vy), (a[0] - meia * vx, a[1] - meia * vy),
                      (a[0] + meia * vx, a[1] + meia * vy)])
        p = meia + FOLGA_INTERMEDIARIA
        saida.append([(m[0] + p * vx, m[1] + p * vy), (m[0] - p * vx, m[1] - p * vy)])
    return saida


def nome_do_feixe(numero: int) -> str:
    """Rótulo do feixe na planta e na tabela de cabos: «F» + o número da RPU (Eng. Rodrigo, 06/12/2026: «F1, F2…»)."""
    return f"F{int(numero)}"
