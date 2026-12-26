"""Edição dos diagramas e altura da laje na RPU (LP.3c2, frente «Lajes protendidas», 06/12/2026). Sem Qt.

Dois grupos do modo Elevação do editor de lajes protendidas do TQS (EAGLPRO, levantamento de 05/12/2026, parafraseado):

1. **Editar diagramas**: «Alterar ponto», «Escalar ponto» e «Redução de momentos negativos». Mexem nos momentos
   extraídos da grelha ao longo da RPU (`lajes.esforcos_rpu.EnvoltoriaRpu`) antes do pré-dimensionamento, das tensões,
   das armaduras e da fissuração. As edições ficam gravadas na RPU (`RegiaoProtensaoUniforme.edicoes_diagrama`, com
   desfazer) e são refeitas na ordem a cada extração, de modo que a grelha reprocessada continua editada.
   A documentação consultada não diz como o TQS espalha a alteração de um ponto: a leitura adotada está na D-1158.
   - Alterar ponto: o momento da combinação na estação mais próxima de s passa a ser o valor dado; a diferença cai
     linearmente até zero nos pontos de momento nulo de cada lado (o «lóbulo» do diagrama em que o ponto está), para
     o diagrama continuar contínuo.
   - Escalar ponto: o lóbulo inteiro em que o ponto está é multiplicado pelo fator.
   - Redução de momentos negativos: arredondamento do diagrama sobre os apoios (NBR 6118:2023, 14.6.3 e figura
     14.7): entre as faces de cada apoio (pilar ou viga que o eixo atravessa) o momento negativo não passa do da face
     de maior valor absoluto, em todas as combinações (hipótese conservadora: a face mais solicitada).
   O momento total da faixa e os picos por metro no corte recebem a mesma alteração por metro.

2. **Altura da laje na RPU** (Seção transversal › «Alterar a altura (h) da laje na RPU», por faixa): entre s0 e s1 a
   seção de cálculo passa a ser a retangular de altura h na largura da RPU, com o topo da seção do corte (a laje
   rebaixa por baixo, como o engrossamento da laje no capitel). Gravada em `RegiaoProtensaoUniforme.alturas`.

Unidades: m, kN·m/m (momento por metro), kN·m (total da faixa).
"""
from __future__ import annotations

import copy
from typing import Sequence

TIPOS = ("alterar", "escalar", "reducao")
NOMES = {"alterar": "Alterar ponto", "escalar": "Escalar ponto", "reducao": "Redução de momentos negativos"}


# --- lóbulos do diagrama --------------------------------------------------------------------------
def _mais_proxima(s: Sequence[float], x: float) -> int:
    return min(range(len(s)), key=lambda i: abs(s[i] - x))


def lobulo(s: Sequence[float], m: Sequence[float], i: int) -> tuple[float, float]:
    """(sa, sb): abscissas onde o diagrama `m` muda de sinal (interpoladas) de cada lado da estação i; nas pontas sem
    mudança de sinal, a primeira ou a última estação. Momento nulo na estação i: o lóbulo é a própria estação."""
    sinal = (m[i] > 0) - (m[i] < 0)
    if sinal == 0:
        return s[i], s[i]
    sa = s[0]
    for j in range(i, 0, -1):
        if m[j - 1] * sinal <= 0.0:
            sa = s[j - 1] + (s[j] - s[j - 1]) * (0.0 - m[j - 1]) / (m[j] - m[j - 1])
            break
    sb = s[-1]
    for j in range(i, len(s) - 1):
        if m[j + 1] * sinal <= 0.0:
            sb = s[j] + (s[j + 1] - s[j]) * (0.0 - m[j]) / (m[j + 1] - m[j])
            break
    return sa, sb


def _peso(x: float, xi: float, sa: float, sb: float) -> float:
    """Queda linear de 1 em xi a 0 em sa e em sb (fora do lóbulo, 0)."""
    if x < sa - 1e-12 or x > sb + 1e-12:
        return 0.0
    if x <= xi:
        return 1.0 if xi - sa < 1e-12 else (x - sa) / (xi - sa)
    return 1.0 if sb - xi < 1e-12 else (sb - x) / (sb - xi)


def _indices(env, combinacao: str) -> list[int]:
    if not combinacao:
        return list(range(len(env.combinacoes)))
    return [k for k, c in enumerate(env.combinacoes) if c == combinacao]


def _somar(env, j: int, k: int, d: float) -> None:
    env.total[j][k] += d * env.largura
    env.pico_max[j][k] += d
    env.pico_min[j][k] += d


def _multiplicar(env, j: int, k: int, f: float) -> None:
    env.total[j][k] *= f
    env.pico_max[j][k] *= f
    env.pico_min[j][k] *= f


# --- edições ------------------------------------------------------------------------------------------
def alterar_ponto(env, s_ponto: float, valor: float, combinacao: str = "") -> None:
    """«Alterar ponto»: M por metro (média na largura) da combinação vale `valor` na estação mais próxima de s_ponto;
    a diferença cai linearmente a zero nos momentos nulos do lóbulo (todas as combinações com `combinacao` = "")."""
    i = _mais_proxima(env.s, s_ponto)
    for k in _indices(env, combinacao):
        m = env.por_metro(k)
        sa, sb = lobulo(env.s, m, i)
        d = valor - m[i]
        if sa == sb:                                  # momento nulo no ponto: só a estação
            _somar(env, i, k, d)
            continue
        for j, x in enumerate(env.s):
            p = _peso(x, env.s[i], sa, sb)
            if p > 0.0:
                _somar(env, j, k, d * p)


def escalar_ponto(env, s_ponto: float, fator: float, combinacao: str = "") -> None:
    """«Escalar ponto»: o lóbulo do diagrama em que está a estação mais próxima de s_ponto, multiplicado pelo fator."""
    i = _mais_proxima(env.s, s_ponto)
    for k in _indices(env, combinacao):
        sa, sb = lobulo(env.s, env.por_metro(k), i)
        for j, x in enumerate(env.s):
            if sa - 1e-12 <= x <= sb + 1e-12:
                _multiplicar(env, j, k, fator)


def _interp(s: Sequence[float], v: Sequence[float], x: float) -> float:
    if x <= s[0]:
        return v[0]
    for i in range(1, len(s)):
        if x <= s[i]:
            t = 0.0 if s[i] - s[i - 1] < 1e-12 else (x - s[i - 1]) / (s[i] - s[i - 1])
            return v[i - 1] + t * (v[i] - v[i - 1])
    return v[-1]


def reducao_negativos(env, apoios: Sequence[tuple[float, float]], combinacao: str = "") -> None:
    """«Redução de momentos negativos» (NBR 6118:2023, 14.6.3, figura 14.7): entre as faces (s0, s1) de cada apoio,
    M negativo ≥ o da face de maior valor absoluto (só onde as duas faces são negativas; total e picos)."""
    for s0, s1 in apoios:
        if s1 - s0 < 1e-9 or s1 < env.s[0] or s0 > env.s[-1]:
            continue
        for k in _indices(env, combinacao):
            series = ([v[k] for v in env.total], [v[k] for v in env.pico_max], [v[k] for v in env.pico_min])
            destinos = (env.total, env.pico_max, env.pico_min)
            for serie, destino in zip(series, destinos):
                face = min(_interp(env.s, serie, s0), _interp(env.s, serie, s1))
                if max(_interp(env.s, serie, s0), _interp(env.s, serie, s1)) >= 0.0:
                    continue
                for j, x in enumerate(env.s):
                    if s0 < x < s1 and destino[j][k] < face:
                        destino[j][k] = face


def aplicar_edicoes(env, edicoes: Sequence[dict], apoios: Sequence[tuple[float, float]] = (), s0: float = 0.0):
    """Cópia da envoltória com as edições gravadas na RPU, na ordem (abscissas `s` das edições a partir do início da
    RPU; `s0` = abscissa do início na envoltória). `apoios` = (s0, s1) das faces de cada apoio, na abscissa da
    envoltória, para a redução de negativos."""
    if not edicoes:
        return env
    novo = copy.deepcopy(env)
    for e in edicoes:
        tipo, comb = e.get("tipo"), str(e.get("combinacao", "") or "")
        if tipo == "alterar":
            alterar_ponto(novo, s0 + float(e["s"]), float(e["valor"]), comb)
        elif tipo == "escalar":
            escalar_ponto(novo, s0 + float(e["s"]), float(e["valor"]), comb)
        elif tipo == "reducao":
            reducao_negativos(novo, apoios, comb)
    return novo


def descricao(e: dict) -> str:
    """Texto curto de uma edição para a lista de avisos."""
    comb = e.get("combinacao") or "todas as combinações"
    if e.get("tipo") == "alterar":
        return f"{NOMES['alterar']} em s = {float(e['s']):.2f} m: {float(e['valor']):.2f} kN·m/m ({comb})".replace(".", ",")
    if e.get("tipo") == "escalar":
        return f"{NOMES['escalar']} em s = {float(e['s']):.2f} m: × {float(e['valor']):.3f} ({comb})".replace(".", ",")
    return f"{NOMES['reducao']} nos apoios ({comb})"


# --- altura da laje na RPU ---------------------------------------------------------------------------
def aplicar_alturas(secoes: list, s: Sequence[float], alturas: Sequence[tuple[float, float, float]], largura: float,
                    s0: float = 0.0) -> list:
    """As seções com a «Altura da laje na RPU»: nas estações com s0 + a ≤ s ≤ s0 + b de cada faixa (a, b, h), a
    retangular de altura h na largura da RPU, com o topo da seção do corte (a última faixa dada vale onde se
    sobrepõem)."""
    if not alturas:
        return secoes
    saida = list(secoes)
    for a, b, h in alturas:
        a, b = sorted((float(a), float(b)))
        for i, x in enumerate(s):
            if s0 + a - 1e-9 <= x <= s0 + b + 1e-9:
                saida[i] = secao_com_altura(saida[i], float(h), float(largura))
    return saida


def secao_com_altura(secao, h: float, largura: float):
    """A seção do corte com a altura h. Corte maciço (sem capa sobre vazio): a retangular de altura h na largura da
    RPU, com o topo do corte. Corte de laje nervurada: as nervuras ficam e a diferença vai para a MESA (todos os
    retângulos descem do mesmo topo h − altura do corte), como o TQS grava no RPU-DAT da OBRA-4: altura 22 com mesa 12
    e as mesmas nervuras da laje de 20/10 (VI.10d5d, D-1515)."""
    from estructo.lajes.elevacao_rpu import Secao, secao_retangular
    if not getattr(secao, "capas", ()):
        return secao_retangular(h, largura, secao.topo)
    dh = h - secao.altura
    ret = [(bb, t, max(hh + dh, 1e-4)) for bb, t, hh in secao.retangulos]
    return Secao(ret, tuple(secao.capas))


def incluir_altura(alturas: Sequence[tuple[float, float, float]], a: float, b: float,
                   h: float) -> list[tuple[float, float, float]]:
    """Lista nova de faixas com (a, b, h): as faixas antigas perdem o trecho coberto pela nova (cortadas ou
    divididas), para a lista não acumular sobreposições."""
    a, b = sorted((a, b))
    saida: list[tuple[float, float, float]] = []
    for x0, x1, hh in alturas:
        if x1 <= a + 1e-9 or x0 >= b - 1e-9:
            saida.append((x0, x1, hh))
            continue
        if x0 < a - 1e-9:
            saida.append((x0, a, hh))
        if x1 > b + 1e-9:
            saida.append((b, x1, hh))
    saida.append((round(a, 4), round(b, 4), round(h, 4)))
    return sorted(saida)
