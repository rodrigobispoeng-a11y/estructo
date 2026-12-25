"""O peso das vigas pré-moldadas que chega a cada pilar na montagem, sem laje nem capa (PRE.13, D-2971). Sem Qt.

Cada peça assenta nos pontos da ligação dela com os apoios (D-2837) e, quando passa inteira sobre um apoio, também no centro dele. O peso é
tomado uniforme no comprimento, e a peça de seção constante, contínua nos apoios do meio. A viga que assenta em outra viga leva a reação à peça
de baixo, como carga concentrada entre os dois apoios vizinhos, e o momento R·e de estar fora do eixo dela, que a torção leva aos mesmos apoios.
A peça em balanço «Solidarizada na montagem» passa ao pilar o peso no centro de gravidade dela, que é a força com o momento de engaste; a que
espera a capa fica escorada, e no pilar entra o peso todo no ponto de apoio (CONSERVADOR).
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from estructo.modelo import ligacoes_pre_moldadas as lig
from estructo.modelo.elementos import NA_MONTAGEM, ponto_na_viga
from estructo.vigas.entrada import PILAR, posicao_no_eixo

NIVEIS_DE_VIGAS = 10                # viga sobre viga: o limite evita a volta sem fim entre vigas que se apoiam uma na outra


@dataclass(frozen=True)
class _Peca:
    viga: object
    x0: float
    x1: float
    peso: float                     # kN
    pontos: tuple[float, ...]       # m no eixo, em que ela assenta
    apoios: tuple[tuple[str, str], ...]       # (tipo, nome) de cada um
    engastada: bool = False


def reacoes_da_barra(x0: float, x1: float, peso: float, pontos) -> list[float]:
    """As reações (kN) da barra contínua de peso uniforme de x0 a x1 nos `pontos` em ordem: momentos nos apoios pelos três momentos."""
    n, w = len(pontos), peso / (x1 - x0)
    if n == 1:
        return [peso]
    vaos = [b - a for a, b in zip(pontos, pontos[1:])]
    m = [0.0] * n
    m[0], m[-1] = -w * (pontos[0] - x0) ** 2 / 2.0, -w * (x1 - pontos[-1]) ** 2 / 2.0
    if n > 2:
        import numpy as np
        a, c = np.zeros((n - 2, n - 2)), np.zeros(n - 2)
        for i in range(1, n - 1):
            antes, depois = vaos[i - 1], vaos[i]
            a[i - 1, i - 1] = 2.0 * (antes + depois)
            c[i - 1] = -w * (antes ** 3 + depois ** 3) / 4.0
            for k, vao in ((i - 1, antes), (i + 1, depois)):
                if 0 < k < n - 1:
                    a[i - 1, k - 1] = vao
                else:
                    c[i - 1] -= vao * m[k]
        m[1:-1] = [float(v) for v in np.linalg.solve(a, c)]
    r = [0.0] * n
    r[0] += w * (pontos[0] - x0)
    r[-1] += w * (x1 - pontos[-1])
    for i, vao in enumerate(vaos):
        inclinacao = (m[i + 1] - m[i]) / vao
        r[i] += w * vao / 2.0 + inclinacao
        r[i + 1] += w * vao / 2.0 - inclinacao
    return r


def _no_plano(viga, s: float) -> tuple[float, float]:
    """O ponto do eixo a `s`, que no topo do pilar da ponta pode passar um pouco do fim dele."""
    comprimento = sum(math.dist(a, b) for a, b in zip(viga.pontos, viga.pontos[1:]))
    preso = min(max(s, 0.0), comprimento)
    (x, y), (ux, uy) = ponto_na_viga(viga, preso)
    return x + ux * (s - preso), y + uy * (s - preso)


def _pecas_da_planta(edificio, pavimento_id: str, ocorrencia: int, criterios) -> dict[str, list[_Peca]]:
    """{nome da viga: peças} da repetição, com os pontos em que cada uma assenta; a que não assenta em nada fica fora."""
    from estructo.modelo import pecas_pre_moldadas as pc
    saida: dict[str, list[_Peca]] = {}
    for v in lig.pecas_apoiadas(edificio, pavimento_id, ocorrencia, criterios, com_peca=True):
        no_plano = math.cos(v.entrada.inclinacao) if v.entrada.inclinacao else 1.0
        # na face sem consolo, que a consistência acusa, a própria face
        apoios = [(x.s if giro is None else giro, x.apoio.tipo, x.apoio.nome) for x, giro in zip((v.p, v.q), v.giros) if x.apoio is not None]
        apoios += [(x.centro, x.tipo, x.nome) for x in v.meio]
        if not apoios:
            continue
        apoios.sort()
        saida.setdefault(v.viga.nome, []).append(_Peca(
            v.viga, v.x0 * no_plano, v.x1 * no_plano, v.peca.peso, tuple(s * no_plano for s, *_x in apoios), tuple((t, nome) for _s, t, nome in apoios),
            v.viga.capa_ligacao == NA_MONTAGEM and pc._em_balanco(v.entrada, v.p, v.q)))
    return saida


def reacoes(edificio, criterios=()) -> dict[str, list[tuple[float, float, float, float]]]:
    """{nome do pilar: [(cota do nível, x, y, kN)]}, uma por peça e apoio dela, no ponto da resultante. A ponta que levantaria não alivia o pilar."""
    saida: dict[str, list] = {}
    for pav in edificio.pavimentos:
        for inst in edificio.instancias_de(pav.id):
            pecas = _pecas_da_planta(edificio, pav.id, inst.indice, criterios)
            total: dict[tuple, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])        # R, R·x e R·y por apoio de peça em pilar

            def descer(peca: _Peca, k: int, ponto: tuple[float, float], r: float, nivel: int) -> None:
                """A força `r` da `peca` no apoio `k`, com a linha de ação no `ponto` da planta."""
                tipo, nome = peca.apoios[k]
                if nivel > NIVEIS_DE_VIGAS:
                    return
                if tipo == PILAR:
                    soma = total[(nome, peca.viga.id, peca.x0, k)]
                    for i, v in enumerate((r, r * ponto[0], r * ponto[1])):
                        soma[i] += v
                    return
                de_baixo = pecas.get(nome)
                if not de_baixo:
                    return                                  # viga moldada no local: escorada na montagem
                la, _angulo = posicao_no_eixo(de_baixo[0].viga.pontos, ponto)
                eixo = _no_plano(de_baixo[0].viga, la)
                concentrada(min(de_baixo, key=lambda x: max(x.x0 - la, la - x.x1, 0.0)), la, (ponto[0] - eixo[0], ponto[1] - eixo[1]), r, nivel + 1)

            def concentrada(peca: _Peca, s: float, fora: tuple[float, float], r: float, nivel: int) -> None:
                """`fora`: do eixo da peça à força. O apoio leva a parcela dele com a mesma distância, que é a torção da peça (D-2839)."""
                def em(k: int, onde: float, parte: float) -> None:
                    x, y = _no_plano(peca.viga, onde)
                    descer(peca, k, (x + fora[0], y + fora[1]), parte, nivel)
                if len(peca.pontos) == 1:
                    em(0, s if peca.engastada else peca.pontos[0], r)
                    return
                i = min(max(sum(1 for p in peca.pontos if p <= s) - 1, 0), len(peca.pontos) - 2)
                a, b = peca.pontos[i], peca.pontos[i + 1]
                em(i, a, r * (b - s) / (b - a))
                em(i + 1, b, r * (s - a) / (b - a))
            for lista in pecas.values():
                for peca in lista:
                    if peca.engastada:
                        descer(peca, 0, _no_plano(peca.viga, (peca.x0 + peca.x1) / 2.0), peca.peso, 0)
                        continue
                    for k, r in enumerate(reacoes_da_barra(peca.x0, peca.x1, peca.peso, peca.pontos)):
                        descer(peca, k, _no_plano(peca.viga, peca.pontos[k]), r, 0)
            for (nome, *_onde), (r, rx, ry) in total.items():
                if r > 1e-9:
                    saida.setdefault(nome, []).append((inst.cota, rx / r, ry / r, r))
    return saida
