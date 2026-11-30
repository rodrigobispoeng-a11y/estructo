"""Q.5h3: o CSFM 2D (`csfm`) aplicado ao bloco de 2 estacas, na seção vertical pelo eixo das estacas. Sem Qt; kN, m.

Modelo (hipóteses desta fatia, todas de comparação: o projeto do bloco não muda):
- plano vertical pelo eixo das duas estacas; espessura = largura do bloco na direção normal ao eixo (retângulo
  envolvente); comprimento = extensão do bloco ao longo do eixo;
- estacas e pilar entram como tocos de concreto (altura = diâmetro da estaca; altura do pilar = a maior dimensão dele
  no eixo), com placas de aço na ponta (como os apoios e as cargas do livro, seção 5.2): a placa rígida direto na face do
  bloco concentra tensão na quina e piora a dependência da malha;
- o pilar entra pela sua projeção no eixo (qualquer forma, centrado ou não); a carga é o deslocamento imposto na placa
  do pilar (controle por deslocamento, 3.6.7 do livro), e a carga última é o pico da reação;
- tirante: uma camada na cota d' (a do B3), de face a face menos o cobrimento, com o TCM (eq. 3.2 e 3.3) e ρef pela
  faixa da Fig. 3.3: altura min(Øc,eff; 2·d'), Øc,eff = Ø·√(ftk/fct) (eq. 3.4), na espessura toda;
- sem peso próprio (a base do quadro de armaduras: só as cargas dos pilares).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.fundacoes.blocos import csfm as cs
from estructo.fundacoes.blocos.contrato import Bloco

PHI_TIRANTE = 0.020                 # m, bitola de referência do tirante (só entra no ρef e no sr do TCM)
PLACA = 0.10                        # m, espessura das placas de aço nas pontas (livro, seção 5.2: 100 mm)
DESLOC_PASSO = 0.0002               # m, deslocamento imposto de referência por passo


class ForaDoDominioCSFM(ValueError):
    """Bloco fora do que esta fatia do CSFM 2D resolve (o quadro mostra o motivo)."""


@dataclass(frozen=True)
class Secao2Estacas:
    """Geometria da seção pelo eixo das estacas, em coordenadas do eixo (s ao longo do eixo, origem no meio das
    estacas)."""
    eixo: str                       # "x" ou "y"
    s_min: float                    # m, extremos do bloco ao longo do eixo
    s_max: float
    espessura: float                # m, largura do bloco na direção normal
    altura: float                   # m
    estacas: tuple[float, float]    # m, posição das estacas no eixo
    diametro: float                 # m
    pilar: tuple[float, float]      # m, projeção do pilar no eixo (s0, s1)
    d_linha: float                  # m, cota do eixo do tirante
    cobrimento: float               # m


def secao(bloco: Bloco, d_linha: float) -> Secao2Estacas:
    est = bloco.estacas
    if len(est) != 2:
        raise ForaDoDominioCSFM(f"o CSFM 2D desta fatia resolve 2 estacas (este bloco tem {len(est)})")
    if len(bloco.pilares) != 1:
        raise ForaDoDominioCSFM("o CSFM 2D desta fatia resolve um pilar só")
    if any(abs(e.inclinacao) > 1e-9 for e in est):
        raise ForaDoDominioCSFM("o CSFM 2D supõe estacas verticais")
    if abs(est[0].diametro - est[1].diametro) > 1e-6:
        raise ForaDoDominioCSFM("estacas de diâmetros diferentes")
    dx, dy = est[1].x - est[0].x, est[1].y - est[0].y
    if abs(dy) < 1e-6:
        eixo, k, n = "x", 0, 1
    elif abs(dx) < 1e-6:
        eixo, k, n = "y", 1, 0
    else:
        raise ForaDoDominioCSFM("linha das estacas fora de x e de y")
    meio = ((est[0].x + est[1].x) / 2, (est[0].y + est[1].y) / 2)
    pos = sorted((e.x, e.y)[k] - meio[k] for e in est)
    cont = bloco.contorno
    s = [p[k] - meio[k] for p in cont]
    w = [p[n] for p in cont]
    pil = [p[k] - meio[k] for p in bloco.pilares[0].contorno()]
    return Secao2Estacas(eixo, min(s), max(s), max(w) - min(w), bloco.altura, (pos[0], pos[1]), est[0].diametro,
                         (min(pil), max(pil)), d_linha, bloco.cobrimento)


def _grade(chaves, h):
    """Malha com nós nas chaves (bordas de placas, tocos e tirante) e passo ≤ h."""
    chaves = sorted(set(round(c, 9) for c in chaves))
    out = [chaves[0]]
    for a, b in zip(chaves[:-1], chaves[1:]):
        n = max(1, math.ceil((b - a) / h - 1e-9))
        out += list(a + (b - a) * np.arange(1, n + 1) / n)
    return np.array(out)


def modelo(sec: Secao2Estacas, As: float, fck: float, fyk: float, h_malha: float,
           concreto: cs.Concreto | None = None, aco: cs.Aco | None = None,
           phi: float = PHI_TIRANTE) -> tuple[cs.Modelo, dict[int, float]]:
    """(modelo CSFM, deslocamentos impostos de referência). As em m²."""
    c = concreto or cs.Concreto(fck)                    # γc 1,4 e αc 0,85 da NBR 6118:2023 (padrão de cs.Concreto)
    a = aco or cs.Aco(fyk=fyk, ftk=1.08 * fyk)          # ftk/fyk = 1,08 (CA-50, NBR 7480)
    D, H = sec.diametro, sec.altura
    hs = D                                              # toco da estaca
    hp = max(sec.pilar[1] - sec.pilar[0], 0.2)          # toco do pilar
    e0, e1 = sec.estacas
    p0, p1 = sec.pilar
    chaves_s = [sec.s_min, sec.s_max, e0 - D / 2, e0 + D / 2, e1 - D / 2, e1 + D / 2, p0, p1]
    xs = _grade([c_ for c_ in chaves_s if sec.s_min - 1e-9 <= c_ <= sec.s_max + 1e-9], h_malha)
    ys = np.r_[-hs - PLACA, _grade([-hs, 0.0, sec.d_linha, H, H + hp], h_malha), H + hp + PLACA]
    m = cs.Modelo(xs, ys, sec.espessura, c, a)
    xm, ym = (xs[:-1] + xs[1:]) / 2, (ys[:-1] + ys[1:]) / 2
    for i, x in enumerate(xm):
        for j, y in enumerate(ym):
            if y < 0:
                m.ativo[i, j] = abs(x - e0) < D / 2 or abs(x - e1) < D / 2
                m.material[i, j] = 1 if y < -hs else 0
            elif y > H:
                m.ativo[i, j] = p0 < x < p1
                m.material[i, j] = 1 if y > H + hp else 0
    # ρef pela faixa da Fig. 3.3: altura min(Øc,eff, 2·d'), Øc,eff = Ø·√(ftk/fct) (eq. 3.4)
    faixa = min(phi * math.sqrt(a.ftk / c.fct), 2 * sec.d_linha)
    rho = As / (sec.espessura * faixa)
    m.barras.append(cs.Barra((sec.s_min + sec.cobrimento, sec.d_linha), (sec.s_max - sec.cobrimento, sec.d_linha),
                             As, phi, rho))
    yb = -hs - PLACA
    for e in (e0, e1):
        for no in m.nos_na_reta(e - D / 2, yb, e + D / 2, yb):
            m.fixos[2 * no + 1] = 0.0
    m.fixos[2 * m.no_mais_proximo(e0, yb)] = 0.0
    yt = H + hp + PLACA
    desl = {2 * no + 1: -DESLOC_PASSO for no in m.nos_na_reta(p0, yt, p1, yt)}
    return m, desl


@dataclass(frozen=True)
class CargaUltima:
    Pu: float                       # kN, pico da reação do pilar
    resultado: cs.Resultado


def carga_ultima(sec: Secao2Estacas, As: float, fck: float, fyk: float, h_malha: float, **kw) -> CargaUltima:
    """Carga última do pilar (kN) com o tirante As (m²)."""
    m, desl = modelo(sec, As, fck, fyk, h_malha, **kw)
    r = cs.calcular(m, passos=80, fator_max=80.0, precisao=0.005, tol=2e-3, max_iter=80, deslocamento=desl)
    return CargaUltima(r.reacao_max, r)


TOL_AS = 0.02                       # busca em As: para com o intervalo menor que 2 % da As
GANHO_MIN = 0.02                    # dobrar a As que sobe a carga menos que 2 %: o concreto governa


@dataclass(frozen=True)
class AsNecessaria:
    As: float | None                # m² (None: o concreto rompe antes de Nd)
    Pu: float                       # kN, carga última com essa As (ou a maior achada)
    avaliacoes: int


def as_necessaria(sec: Secao2Estacas, Nd: float, fck: float, fyk: float, h_malha: float, **kw) -> AsNecessaria:
    """Menor As (m²) com carga última ≥ Nd (kN): parte da As do tirante com braço d e a biela no centro da estaca
    (Nd·a/(2·d·fyd), a = distância do centro da estaca à face do pilar), dobra até passar Nd e divide ao meio até TOL_AS.
    Se dobrar a As não sobe a carga (ganho < GANHO_MIN), o concreto governa e a As fica None."""
    fyd = fyk / 1.15 * 1000.0                           # kN/m² (NBR 6118:2023, 12.4.1)
    d = sec.altura - sec.d_linha
    a = max(abs(e - min(max(e, sec.pilar[0]), sec.pilar[1])) for e in sec.estacas)
    return buscar_as(lambda As: carga_ultima(sec, As, fck, fyk, h_malha, **kw).Pu, Nd,
                     max(Nd * a / (2 * d * fyd), 1e-5))


def buscar_as(pu, Nd: float, palpite: float, tol: float = TOL_AS) -> AsNecessaria:
    """Busca da menor As com pu(As) ≥ Nd a partir do palpite: dobra até passar, desce à metade se o palpite já passa,
    e divide o intervalo ao meio até `tol`. pu(As) é a carga última (kN) do modelo com a As (m²)."""
    n = 0

    def avalia(As):
        nonlocal n
        n += 1
        return pu(As)

    hi = palpite
    p_hi = avalia(hi)
    lo, p_lo = 0.0, 0.0
    while p_hi < Nd:
        lo, p_lo = hi, p_hi
        hi *= 2
        p_hi = avalia(hi)
        if p_hi < (1 + GANHO_MIN) * p_lo:
            return AsNecessaria(None, max(p_hi, p_lo), n)
    if lo == 0.0:                                       # o palpite já passou: desce até achar uma As que não passa
        while True:
            t = hi / 2
            p_t = avalia(t)
            if p_t < Nd:
                lo, p_lo = t, p_t
                break
            hi, p_hi = t, p_t
            if hi < 1e-6:
                return AsNecessaria(hi, p_hi, n)
    while hi - lo > tol * hi:
        mid = (lo + hi) / 2
        p_mid = avalia(mid)
        if p_mid >= Nd:
            hi, p_hi = mid, p_mid
        else:
            lo, p_lo = mid, p_mid
    return AsNecessaria(hi, p_hi, n)


# ------------------------------------------------------------------------------------------ Q.5h4: bloco em 3D
@dataclass(frozen=True)
class Tirante3D:
    """Linha de tirante do modelo 3D: reta na cota d', ao longo de x ou de y, na coordenada `pos` da outra direção
    (a linha das estacas), com a fração `fracao` da As da direção."""
    direcao: str
    pos: float
    fracao: float


def tirantes_3d(bloco: Bloco, tol: float = 1e-3) -> tuple[Tirante3D, ...]:
    """Uma linha por fila de estacas em cada direção (estacas com a mesma y formam uma fila em x, e vice-versa), com a
    As da direção repartida por igual entre as filas de 2 ou mais estacas (no bloco de 4 estacas, os dois tirantes por
    direção do Blévot, IBRACON v. 2, 14.4.5)."""
    out = []
    for direcao, k_fila in (("x", 1), ("y", 0)):
        filas: list[list] = []
        for e in bloco.estacas:
            c = (e.x, e.y)[k_fila]
            for f in filas:
                if abs(f[0] - c) <= tol:
                    f.append(c)
                    break
            else:
                filas.append([c])
        filas = [f for f in filas if len(f) >= 2]
        for f in filas:
            out.append(Tirante3D(direcao, sum(f) / len(f), 1.0 / len(filas)))
    return tuple(out)


def modelo_3d(bloco: Bloco, as_x: float, as_y: float, d_linha: float, h_malha: float,
              phi: float = PHI_TIRANTE, concreto: cs.Concreto | None = None,
              aco: cs.Aco | None = None) -> tuple[cs.Modelo3D, dict[int, float]]:
    """Bloco inteiro em H8: concreto no contorno do bloco (centro do elemento dentro do polígono), tocos das estacas
    com seção quadrada de mesma área (lado Ø·√π/2, D-251) e altura Ø, toco do pilar na forma dele (centro do elemento
    dentro do contorno) com altura igual à maior dimensão em planta, placas de aço de 0,10 m nas pontas. Tirantes
    pelas filas de estacas (`tirantes_3d`) na cota d', de face a face menos o cobrimento, com TCM e ρef na faixa da
    largura da estaca × min(Øc,eff; 2·d'). Carga por deslocamento imposto (z) na placa do pilar. As em m² por direção."""
    from estructo.fundacoes.blocos.bielas import _dentro
    if len(bloco.pilares) != 1:
        raise ForaDoDominioCSFM("o CSFM 3D desta fatia resolve um pilar só")
    if any(abs(e.inclinacao) > 1e-9 for e in bloco.estacas):
        raise ForaDoDominioCSFM("o CSFM 3D supõe estacas verticais")
    c = concreto or cs.Concreto(bloco.fck)
    a = aco or cs.Aco(fyk=bloco.fyk, ftk=1.08 * bloco.fyk)
    H = bloco.altura
    cont = bloco.contorno
    pil = bloco.pilares[0].contorno()
    D = max(e.diametro for e in bloco.estacas)
    lq = {e.id: e.diametro * math.sqrt(math.pi) / 2 for e in bloco.estacas}
    hs = D
    px, py = [p[0] for p in pil], [p[1] for p in pil]
    hp = max(max(px) - min(px), max(py) - min(py), 0.2)
    kx = [p[0] for p in cont] + px + [e.x + s * lq[e.id] / 2 for e in bloco.estacas for s in (-1, 1)]
    ky = [p[1] for p in cont] + py + [e.y + s * lq[e.id] / 2 for e in bloco.estacas for s in (-1, 1)]
    tir = tirantes_3d(bloco)
    kx += [t.pos for t in tir if t.direcao == "y"]
    ky += [t.pos for t in tir if t.direcao == "x"]
    xs, ys = _grade(kx, h_malha), _grade(ky, h_malha)
    zs = np.r_[-hs - PLACA, _grade([-hs, 0.0, d_linha, H, H + hp], h_malha), H + hp + PLACA]
    m = cs.Modelo3D(xs, ys, zs, c, a)
    xm, ym, zm = (xs[:-1] + xs[1:]) / 2, (ys[:-1] + ys[1:]) / 2, (zs[:-1] + zs[1:]) / 2
    m.ativo[:] = False
    for i, x in enumerate(xm):
        for j, y in enumerate(ym):
            no_bloco = _dentro(cont, x, y)
            na_estaca = any(abs(x - e.x) < lq[e.id] / 2 and abs(y - e.y) < lq[e.id] / 2 for e in bloco.estacas)
            no_pilar = _dentro(pil, x, y, tol=0.0)
            for k, z in enumerate(zm):
                if 0.0 < z < H:
                    m.ativo[i, j, k] = no_bloco
                elif z < 0.0:
                    m.ativo[i, j, k] = na_estaca
                    m.material[i, j, k] = 1 if z < -hs else 0
                else:
                    m.ativo[i, j, k] = no_pilar
                    m.material[i, j, k] = 1 if z > H + hp else 0
    if not m.ativo[:, :, -1].any():
        raise ForaDoDominioCSFM("o pilar não cobre nenhum elemento da malha (malha grossa demais)")
    faixa = min(phi * math.sqrt(a.ftk / c.fct), 2 * d_linha)
    sx, sy = [p[0] for p in cont], [p[1] for p in cont]
    cob = bloco.cobrimento
    for t in tir:
        As = (as_x if t.direcao == "x" else as_y) * t.fracao
        if As <= 0:
            continue
        rho = As / (D * faixa)
        # Q.5h6b: o tirante da fila se espalha em linhas na largura da estaca (menos o cobrimento), uma por passo da
        # malha: uma linha só no eixo puxa uma fileira de nós, abre deformação transversal em volta e o kc2 da maior
        # tração (D-711) derruba a biela (bloco B35P25E25e0 de Delalibera 2006: 1 042 kN com uma linha, 1 585 com
        # cinco, 1 579 no 2D)
        w = max(max(lq.values()) - 2 * cob, 0.0)
        n = 1 if w <= 1e-9 else max(2, round(w / h_malha) + 1)
        offs = [0.0] if n == 1 else list(np.linspace(-w / 2, w / 2, n))
        for o in offs:
            if t.direcao == "x":
                p0, p1 = (min(sx) + cob, t.pos + o, d_linha), (max(sx) - cob, t.pos + o, d_linha)
            else:
                p0, p1 = (t.pos + o, min(sy) + cob, d_linha), (t.pos + o, max(sy) - cob, d_linha)
            m.barras.append(cs.Barra(p0, p1, As / n, phi, rho))
    zb, zt = zs[0], zs[-1]
    base = []
    for e in bloco.estacas:
        nos = m.nos_na_caixa((e.x - lq[e.id] / 2, e.y - lq[e.id] / 2, zb), (e.x + lq[e.id] / 2, e.y + lq[e.id] / 2, zb))
        base += nos
        for n in nos:
            m.fixos[3 * n + 2] = 0.0
    # sem movimento de corpo rígido: x e y presos num nó da base, x noutro nó afastado em y (ou y, se em x)
    n0 = base[0]
    m.fixos[3 * n0] = m.fixos[3 * n0 + 1] = 0.0
    x0, y0, _ = m.coord(n0)
    n1 = max(base, key=lambda n: math.hypot(m.coord(n)[0] - x0, m.coord(n)[1] - y0))
    x1, y1, _ = m.coord(n1)
    m.fixos[3 * n1 + (0 if abs(y1 - y0) >= abs(x1 - x0) else 1)] = 0.0
    topo = [n for n in m.nos_na_caixa((min(px), min(py), zt), (max(px), max(py), zt))
            if _no_de_elemento_ativo(m, n, len(zs) - 2)]
    return m, {3 * n + 2: -DESLOC_PASSO for n in topo}


def _no_de_elemento_ativo(m: cs.Modelo3D, n: int, k: int) -> bool:
    """O nó n (no plano zs[k + 1]) pertence a algum elemento ativo da camada k."""
    x, y, _ = m.coord(n)
    i, j = int(np.argmin(abs(m.xs - x))), int(np.argmin(abs(m.ys - y)))
    return any(m.ativo[ii, jj, k] for ii in (i - 1, i) for jj in (j - 1, j)
               if 0 <= ii < m.ativo.shape[0] and 0 <= jj < m.ativo.shape[1])


def carga_ultima_3d(bloco: Bloco, as_x: float, as_y: float, d_linha: float, h_malha: float, **kw) -> CargaUltima:
    m, desl = modelo_3d(bloco, as_x, as_y, d_linha, h_malha, **kw)
    r = cs.calcular(m, passos=80, fator_max=80.0, precisao=0.005, tol=2e-3, max_iter=80, deslocamento=desl)
    return CargaUltima(r.reacao_max, r)


def as_necessaria_3d(bloco: Bloco, Nd: float, d_linha: float, h_malha: float, razao_xy: float = 1.0,
                     palpite: float | None = None, tol: float = 0.05) -> AsNecessaria:
    """Menor As em x (m²) com carga última ≥ Nd, com As em y = As em x / razao_xy (a razão vem de fora: a do B3 no
    quadro). Palpite padrão: Blévot de 4 estacas com o braço d e a biela no centro da estaca. Tolerância de 5 % (cada
    carga última no 3D leva dezenas de segundos)."""
    if palpite is None:
        fyd = bloco.fyk / 1.15 * 1000.0
        d = bloco.altura - d_linha
        n = len(bloco.estacas)
        pil = bloco.pilares[0]
        a = max(abs(e.x - pil.x) + abs(e.y - pil.y) for e in bloco.estacas) / 2
        palpite = max(Nd / n * a / d / fyd * 2, 1e-5)
    return buscar_as(lambda As: carga_ultima_3d(bloco, As, As / razao_xy, d_linha, h_malha).Pu, Nd, palpite, tol)
