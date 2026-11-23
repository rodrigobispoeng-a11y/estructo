"""Ferro realista no 3D (pedido do Eng. Rodrigo, 23/11/2026, frente «Detalhe de armadura em 3D»). Sem Qt.

- Estribo fechado com os dois ganchos a 135° no mesmo canto (NBR 6118:2023 9.4.6.1: ponta reta ≥ 5øt e ≥ 5 cm; uso
  preferencial do 135° e ganchos em cima nas vigas, sem alternar: Manual de boas práticas, Nakajima et al., cap. 6
  e 7). O dobramento de 135° tem o mesmo pino D do canto (Tabela 9.2): o centro da dobra é o centro do canto de 90°,
  e as duas pontas são tangentes a esse círculo, uma de cada lado da barra do canto.
- Defasagem: o trecho que fecha o estribo (o último lado e o 2º gancho) vai deslocado, para fora do plano, de um
  diâmetro envolvente do estribo, para que as pontas não atravessem os lados vizinhos (no aço real o estribo fecha
  assim, uma perna encostada na outra). O deslocamento é feito no lado oposto ao canto do gancho (D-550, hipótese).
- Engarrafamento das barras no mesmo alinhamento: a menor bitola (empate: a que começa depois) desvia 1:6 e corre
  encostada na de bitola maior pelo trecho comum (pedido de 23/11/2026; inclinação 1:6 como o `propostas._engarrafar`
  dos pilares, NBR 6118:2023 9.4.2.1 não fixa a inclinação: D-550).

Geometria: m. As dobras seguem a `barra3d.curva` (raio no eixo = D/2 + ø/2, pino mínimo da Tabela 9.2).
"""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.colisao import barra3d as b3

INCLINACAO_ENGARRAFAMENTO = 6.0          # 1:6 (D-550, como os pilares, D-389)
FOLGA_DEFASAGEM = 0.0                    # m além do envolvente


def _v(a, b):
    return (b[0] - a[0], b[1] - a[1], b[2] - a[2])


def _u(v):
    n = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)
    return (v[0] / n, v[1] / n, v[2] / n)


def _m(p, v, t):
    return (p[0] + v[0] * t, p[1] + v[1] * t, p[2] + v[2] * t)


def _x(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def ponta_135(phi_mm: float) -> float:
    """m: ponta reta do gancho de 135° do estribo, máx(5øt; 5 cm) (NBR 6118:2023 9.4.6.1)."""
    return max(5.0 * phi_mm, 50.0) / 1000.0


def normal_do_plano(pts) -> tuple:
    """Normal unitária do polígono plano (Newell), com o sentido de componente dominante positiva."""
    n = [0.0, 0.0, 0.0]
    k = len(pts)
    for i in range(k):
        p, q = pts[i], pts[(i + 1) % k]
        n[0] += (p[1] - q[1]) * (p[2] + q[2])
        n[1] += (p[2] - q[2]) * (p[0] + q[0])
        n[2] += (p[0] - q[0]) * (p[1] + q[1])
    n = _u(n)
    i = max(range(3), key=lambda j: abs(n[j]))
    return n if n[i] > 0 else (-n[0], -n[1], -n[2])


def canto_de_cima(pts) -> int:
    """Índice do canto dos ganchos: o mais alto (z); empate (estribo deitado ou os dois cantos de cima): o de maior x,
    depois o de maior y. Vigas: ganchos em cima, sem alternar (Manual de boas práticas, cap. 7)."""
    return max(range(len(pts)), key=lambda i: (round(pts[i][2], 6), round(pts[i][0], 6), round(pts[i][1], 6)))


def estribo_com_ganchos(b: b3.Barra3D, canto: int | None = None, defasagem: float | None = None,
                        voltas_extra: int = 0, sentido: float = 1.0) -> b3.Barra3D:
    """O estribo fechado `b` (polígono convexo de cantos retos, `fechada=True`) aberto no `canto` com dois ganchos de
    135°. `voltas_extra`: lados repetidos depois do canto (estribo fechado de torção com o lado de cima sobreposto,
    exemplo do escritório «C = normal + b»). `sentido` (±1) escolhe o lado da defasagem em relação à normal do plano
    (para dentro da peça no estribo da ponta). Devolve uma barra aberta com o mesmo id."""
    pts = [tuple(float(c) for c in p) for p in b.pontos]
    n = len(pts)
    if not b.fechada or n < 3:
        return b
    k = canto_de_cima(pts) if canto is None else canto % n
    pts = pts[k:] + pts[:k]                          # o canto dos ganchos é o 0
    nrm = normal_do_plano(pts)
    r = b3.raio_dobra(b)
    s_out = _u(_v(pts[0], pts[1]))                   # lado que sai do canto
    s_in = _u(_v(pts[-1], pts[0]))                   # lado que chega ao canto
    bis = _u(_v(s_in, s_out))                        # bissetriz para dentro
    # ganchos: o vértice do 135° fica na reta do lado, a √2·r do canto (centro da dobra = centro do canto de 90°)
    v1 = _m(pts[0], s_out, -math.sqrt(2.0) * r)
    v2 = _m(pts[0], s_in, math.sqrt(2.0) * r)
    perna = r * math.tan(math.radians(67.5)) + ponta_135(b.bitola)
    t1, t2 = _m(v1, bis, perna), _m(v2, bis, perna)
    extra = [pts[(1 + j) % n] for j in range(voltas_extra)]
    if voltas_extra:                                  # o lado sobreposto termina no canto seguinte, onde fecha
        v2 = _m(pts[voltas_extra % n], _u(_v(pts[(voltas_extra - 1) % n], pts[voltas_extra % n])), math.sqrt(2.0) * r)
        s_fim = _u(_v(pts[(voltas_extra - 1) % n], pts[voltas_extra % n]))
        s_prox = _u(_v(pts[voltas_extra % n], pts[(voltas_extra + 1) % n]))
        t2 = _m(v2, _u(_v(s_fim, s_prox)), perna)
        extra = extra[:-1]
    d = ((b.diametro(True) / 1000.0 + FOLGA_DEFASAGEM) if defasagem is None else defasagem) * sentido
    # a defasagem entra no lado oposto ao canto (do canto 1 ao 2 de 4): o trecho do fecho fica todo a d do início
    meio = max(2, n // 2)
    cadeia = [t1, v1] + pts[1:meio]
    fecho = pts[meio:] + ([pts[0]] + extra if voltas_extra else []) + [v2, t2]
    cadeia += [_m(p, nrm, d) for p in fecho]
    return replace(b, pontos=tuple(cadeia), fechada=False)


def realista(barras) -> list:
    """Os estribos fechados (papel «estribo», uso «estribo», 4 cantos) com ganchos de 135° e defasagem; o resto igual.
    A defasagem vai para o lado do meio da distribuição (o centro dos estribos paralelos do mesmo elemento): o primeiro
    e o último estribo não avançam para as dobras das barras na ponta da peça (D-550)."""
    alvo = [b for b in barras if b.fechada and b.papel == "estribo" and b.uso == "estribo" and len(b.pontos) == 4]
    grupos: dict = {}
    for b in alvo:
        nrm = normal_do_plano(b.pontos)
        chave = (b.elemento, tuple(round(x, 3) for x in nrm))
        grupos.setdefault(chave, []).append(sum(_esc(p, nrm) for p in b.pontos) / 4.0)
    saida = []
    for b in barras:
        if any(b is a for a in alvo):
            nrm = normal_do_plano(b.pontos)
            pos = grupos[(b.elemento, tuple(round(x, 3) for x in nrm))]
            proprio = sum(_esc(p, nrm) for p in b.pontos) / 4.0
            meio = 0.5 * (min(pos) + max(pos))
            sentido = -1.0 if meio < proprio - 1e-9 else 1.0
            try:
                b = estribo_com_ganchos(b, sentido=sentido)
            except (ValueError, ZeroDivisionError):
                pass                                   # trecho curto demais para a dobra: fica o anel
        saida.append(b)
    return saida


def _esc(p, n) -> float:
    return p[0] * n[0] + p[1] * n[1] + p[2] * n[2]


# --- engarrafamento -------------------------------------------------------------------------------------------------
def _reta(b: b3.Barra3D):
    """(início, fim, direção) do trecho reto de uma barra de 2 pontos; None para barra dobrada."""
    if len(b.pontos) != 2:
        return None
    a, z = b.pontos
    return a, z, _u(_v(a, z))


def engarrafar(barras, lateral, inclinacao: float = INCLINACAO_ENGARRAFAMENTO) -> tuple[list, set]:
    """Engarrafa as barras retas paralelas cujos eixos se interpenetram (mesmo alinhamento, ou quase) num trecho comum:
    a de bitola menor (empate: a que começa depois ao longo do eixo) corre encostada na outra, do lado `lateral`
    (vetor unitário perpendicular ao eixo, ou função barra → vetor), pelo trecho comum, e desvia a 1:`inclinacao`
    entre o seu eixo e essa posição. Uma barra pode engarrafar em mais de uma (nas duas pontas). Devolve as barras e os
    pares em contato esperado (emenda por contato)."""
    barras = list(barras)
    contatos: set = set()
    retas = {k: _reta(b) for k, b in enumerate(barras)}
    trechos: dict = {}                                       # índice da menor → [(lo, hi, deslocamento)]
    for i in range(len(barras)):
        for j in range(i + 1, len(barras)):
            a, b = barras[i], barras[j]
            ra, rb = retas[i], retas[j]
            if ra is None or rb is None or a.papel != "longitudinal" or b.papel != "longitudinal":
                continue
            dir_ = ra[2]
            if abs(abs(sum(dir_[k] * rb[2][k] for k in range(3))) - 1.0) > 1e-9:
                continue
            soma = (a.diametro(True) + b.diametro(True)) / 2000.0
            w = _v(ra[0], rb[0])
            al = sum(w[k] * dir_[k] for k in range(3))
            perp_b = tuple(w[k] - al * dir_[k] for k in range(3))      # eixo de b em relação ao de a
            if math.sqrt(sum(c * c for c in perp_b)) >= soma - 1e-9:
                continue
            ta = sorted(sum(_v(ra[0], p)[k] * dir_[k] for k in range(3)) for p in (ra[0], ra[1]))
            tb = sorted(sum(_v(ra[0], p)[k] * dir_[k] for k in range(3)) for p in (rb[0], rb[1]))
            lo, hi = max(ta[0], tb[0]), min(ta[1], tb[1])
            if hi - lo <= 1e-9:
                continue
            menor_b = (b.bitola < a.bitola - 1e-9) or (abs(b.bitola - a.bitola) < 1e-9 and tb[0] >= ta[0])
            k_menor = j if menor_b else i
            menor = barras[k_menor]
            lat = _u(lateral(menor) if callable(lateral) else lateral)
            # posição no trecho comum: o eixo da maior + lat·soma; o deslocamento é medido do eixo da própria menor
            alvo_rel = tuple(lat[k] * soma - (perp_b[k] if menor_b else -perp_b[k]) for k in range(3))
            rm = retas[k_menor]                                # trecho comum no referencial da própria menor
            tm = sorted(sum((ra[0][q] + dir_[q] * t - rm[0][q]) * rm[2][q] for q in range(3)) for t in (lo, hi))
            trechos.setdefault(k_menor, []).append((tm[0], tm[1], alvo_rel))
            contatos.add(frozenset((a.id, b.id)))
    for k, lista in trechos.items():
        b = barras[k]
        r = retas[k]
        o, dir_ = r[0], r[2]
        t0, t1 = 0.0, math.dist(r[0], r[1])
        ponto = lambda t, d: tuple(o[c] + dir_[c] * t + d[c] for c in range(3))   # noqa: E731
        zero = (0.0, 0.0, 0.0)
        pts = []
        cursor, estado = t0, zero
        for lo, hi, d in sorted(lista, key=lambda x: x[0]):
            rampa = math.sqrt(sum(c * c for c in d)) * inclinacao
            if lo <= t0 + 1e-9:
                pts.append(ponto(t0, d))
            else:
                ini = max(cursor, lo - rampa)
                pts.append(ponto(cursor, estado))
                if ini > cursor + 1e-9:
                    pts.append(ponto(ini, zero))
                pts.append(ponto(lo, d))
            pts.append(ponto(hi, d))
            cursor, estado = min(t1, hi + rampa), zero
            if hi >= t1 - 1e-9:
                cursor, estado = t1, d
                break
            pts.append(ponto(cursor, zero))
        if cursor < t1 - 1e-9:
            pts.append(ponto(t1, zero))
        barras[k] = replace(b, pontos=tuple(_sem_colineares(pts)), pino=b.pino or _pino_folgado(b))
    return barras, contatos


def _pino_folgado(b: b3.Barra3D) -> float:
    """mm: o desvio 1:6 é dobra suave; o pino mínimo de gancho basta (Tabela 9.2), sem trecho curto demais."""
    from estructo.desenho.barra import pino_minimo
    return pino_minimo(b.bitola, b.aco if b.aco in ("50A", "60A") else "50A", "longitudinal") or 5.0 * b.bitola


def _sem_colineares(pts: list) -> list:
    saida = [pts[0]]
    for k in range(1, len(pts) - 1):
        a, p, q = saida[-1], pts[k], pts[k + 1]
        if math.dist(a, p) < 1e-9:
            continue
        u, w = _u(_v(a, p)), _u(_v(p, q)) if math.dist(p, q) > 1e-9 else _u(_v(a, p))
        if abs(sum(u[i] * w[i] for i in range(3)) - 1.0) < 1e-12:
            continue
        saida.append(p)
    if math.dist(saida[-1], pts[-1]) > 1e-9:
        saida.append(pts[-1])
    return saida
