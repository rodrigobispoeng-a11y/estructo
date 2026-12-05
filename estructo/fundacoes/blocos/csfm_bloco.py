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
    # Q.5h6c: um grupo de chaves a menos de h/4 uma da outra vira uma só, no ponto médio do grupo (as bordas, primeira e
    # última chave, ficam onde estão): uma fatia de elementos finíssimos (bloco de cantos cortados de Miguel 2000: canto
    # a 0,173 m e pilar a 0,175 m, fatia de 2 mm) deixa a rigidez mal condicionada e o Newton para cedo (B30A1, malha
    # 0,10 m: 1 086 kN sem queda). O ponto médio não favorece nenhuma das faces unidas.
    grupos = [[chaves[0]]]
    for c in chaves[1:]:
        if c - grupos[-1][-1] < h / 4:
            grupos[-1].append(c)
        else:
            grupos.append([c])
    unidas = []
    for g in grupos:
        if g[0] == chaves[0]:
            unidas.append(chaves[0])
        elif g[-1] == chaves[-1]:
            unidas.append(chaves[-1])
        else:
            unidas.append((g[0] + g[-1]) / 2)
    if len(unidas) == 1 and chaves[-1] != chaves[0]:
        unidas.append(chaves[-1])
    chaves = unidas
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
    # ρef pela Fig. 3.3 (Q.5h5, `cs.rho_ef_linhas`): uma linha a d' da face, faixa min(Øc,eff; 2·d'), na espessura
    rho = cs.rho_ef_linhas([sec.d_linha], [phi], [As], (0.0, H), a.ftk, c.fct, sec.espessura)[0]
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


def lados_3d(bloco: Bloco) -> tuple[tuple[tuple[float, float], tuple[float, float]], ...]:
    """Lados do polígono convexo dos centros das estacas, na ordem anti-horária (bloco de 3 estacas: os três lados do
    triângulo, onde o Blévot põe o tirante, IBRACON v. 2, 14.4.4)."""
    pts = sorted({(round(e.x, 9), round(e.y, 9)) for e in bloco.estacas})
    if len(pts) < 3:
        return ()

    def giro(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    baixo, cima = [], []
    for p in pts:                                       # cadeia monótona de Andrew
        while len(baixo) >= 2 and giro(baixo[-2], baixo[-1], p) <= 0:
            baixo.pop()
        baixo.append(p)
    for p in reversed(pts):
        while len(cima) >= 2 and giro(cima[-2], cima[-1], p) <= 0:
            cima.pop()
        cima.append(p)
    casco = baixo[:-1] + cima[:-1]
    return tuple((casco[k], casco[(k + 1) % len(casco)]) for k in range(len(casco)))


def _ate_a_borda(cont, p, u, cob: float) -> float:
    """Distância de p, na direção unitária u, até a face do bloco menos o cobrimento (bisseção no contorno)."""
    from estructo.fundacoes.blocos.bielas import _dentro
    lo, hi = 0.0, 1.0
    while _dentro(cont, p[0] + hi * u[0], p[1] + hi * u[1]):
        lo, hi = hi, 2 * hi
    for _ in range(50):
        mid = (lo + hi) / 2
        if _dentro(cont, p[0] + mid * u[0], p[1] + mid * u[1]):
            lo = mid
        else:
            hi = mid
    return max(lo - cob, 0.0)


def modelo_3d(bloco: Bloco, as_x: float, as_y: float, d_linha: float, h_malha: float,
              phi: float = PHI_TIRANTE, concreto: cs.Concreto | None = None,
              aco: cs.Aco | None = None, as_lado: float = 0.0,
              esforcos: dict | None = None, as_malha: float = 0.0, n_malha: int = 0, as_diag: float = 0.0,
              phi2: float | None = None, d_linha2: float | None = None
              ) -> tuple[cs.Modelo3D, dict[int, float] | np.ndarray]:
    """Bloco inteiro em H8: concreto no contorno do bloco (centro do elemento dentro do polígono), tocos das estacas
    com seção quadrada de mesma área (lado Ø·√π/2, D-251) e altura Ø, toco do pilar na forma dele (centro do elemento
    dentro do contorno) com altura igual à maior dimensão em planta, placas de aço de 0,10 m nas pontas. Tirantes
    pelas filas de estacas (`tirantes_3d`) na cota d', de face a face menos o cobrimento, com TCM e ρef na faixa da
    largura da estaca × min(Øc,eff; 2·d'). Carga por deslocamento imposto (z) na placa do pilar. As em m² por direção.

    Q.5h5: com `esforcos` (id do pilar → Esforcos, N > 0 compressão), vários pilares, cada um com o seu toco e a sua
    placa; devolve, no lugar dos deslocamentos impostos, o vetor de forças para P = 1 kN (`cargas_proporcionais`),
    para o controle pelo deslocamento generalizado (`cs.calcular(carga_generalizada=)`): as cargas dos pilares ficam
    proporcionais às da combinação e P no pico é a soma das normais na ruptura.

    Q.5h6d (blocos de 4 estacas de Blévot e Frémy 1967, série 4N): segunda camada na cota `d_linha2` (padrão d'),
    bitola `phi2` (padrão φ), com a malha central (`as_malha` m² por direção em `n_malha` barras por direção,
    `_malha_central`) e as barras nas diagonais (`as_diag` m² por diagonal, `_diagonais`)."""
    from estructo.fundacoes.blocos.bielas import _dentro
    if esforcos is None and len(bloco.pilares) != 1:
        raise ForaDoDominioCSFM("com vários pilares o CSFM 3D precisa dos esforços (cargas proporcionais)")
    if any(abs(e.inclinacao) > 1e-9 for e in bloco.estacas):
        raise ForaDoDominioCSFM("o CSFM 3D supõe estacas verticais")
    c = concreto or cs.Concreto(bloco.fck)
    a = aco or cs.Aco(fyk=bloco.fyk, ftk=1.08 * bloco.fyk)
    H = bloco.altura
    cont = bloco.contorno
    pils = [p.contorno() for p in bloco.pilares]
    pil = pils[0]
    D = max(e.diametro for e in bloco.estacas)
    lq = {e.id: e.diametro * math.sqrt(math.pi) / 2 for e in bloco.estacas}
    hs = D
    px, py = [p[0] for c_ in pils for p in c_], [p[1] for c_ in pils for p in c_]
    hp = max(max(max(p[0] for p in c_) - min(p[0] for p in c_), max(p[1] for p in c_) - min(p[1] for p in c_))
             for c_ in pils)
    hp = max(hp, 0.2)
    kx = [p[0] for p in cont] + px + [e.x + s * lq[e.id] / 2 for e in bloco.estacas for s in (-1, 1)]
    ky = [p[1] for p in cont] + py + [e.y + s * lq[e.id] / 2 for e in bloco.estacas for s in (-1, 1)]
    tir = tirantes_3d(bloco)
    kx += [t.pos for t in tir if t.direcao == "y"]
    ky += [t.pos for t in tir if t.direcao == "x"]
    xs, ys = _grade(kx, h_malha), _grade(ky, h_malha)
    d2 = d_linha if d_linha2 is None else d_linha2
    ph2 = phi if phi2 is None else phi2
    zs = np.r_[-hs - PLACA, _grade([-hs, 0.0, d_linha, d2, H, H + hp], h_malha), H + hp + PLACA]
    m = cs.Modelo3D(xs, ys, zs, c, a)
    xm, ym, zm = (xs[:-1] + xs[1:]) / 2, (ys[:-1] + ys[1:]) / 2, (zs[:-1] + zs[1:]) / 2
    m.ativo[:] = False
    for i, x in enumerate(xm):
        for j, y in enumerate(ym):
            no_bloco = _dentro(cont, x, y)
            na_estaca = any(abs(x - e.x) < lq[e.id] / 2 and abs(y - e.y) < lq[e.id] / 2 for e in bloco.estacas)
            no_pilar = any(_dentro(c_, x, y, tol=0.0) for c_ in pils)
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
    sx, sy = [p[0] for p in cont], [p[1] for p in cont]
    cob = bloco.cobrimento
    for t in tir:
        As = (as_x if t.direcao == "x" else as_y) * t.fracao
        if As <= 0:
            continue
        rho = _rho_tirante_3d(As, phi, d_linha, H, a, c, D)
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
    if as_lado > 0:
        # Q.5h6c: tirante sobre cada lado do polígono das estacas (3 estacas), de face a face do bloco menos o
        # cobrimento, com As = as_lado por lado, espalhado na largura da estaca como as filas
        rho = _rho_tirante_3d(as_lado, phi, d_linha, H, a, c, D)
        w = max(max(lq.values()) - 2 * cob, 0.0)
        n = 1 if w <= 1e-9 else max(2, round(w / h_malha) + 1)
        offs = [0.0] if n == 1 else list(np.linspace(-w / 2, w / 2, n))
        for a_, b_ in lados_3d(bloco):
            L = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
            u = ((b_[0] - a_[0]) / L, (b_[1] - a_[1]) / L)
            nn = (-u[1], u[0])
            for o in offs:
                pa = (a_[0] + o * nn[0], a_[1] + o * nn[1])
                pb = (b_[0] + o * nn[0], b_[1] + o * nn[1])
                ta = _ate_a_borda(cont, pa, (-u[0], -u[1]), cob)
                tb = _ate_a_borda(cont, pb, u, cob)
                # a malha é ortogonal: no lado inclinado a face vira escada, então a ponta recua até cair num
                # elemento ativo (passo de 1/20 da malha)
                while ta > 0 and not _ponto_ativo(m, pa[0] - ta * u[0], pa[1] - ta * u[1], d_linha):
                    ta -= h_malha / 20
                while tb > 0 and not _ponto_ativo(m, pb[0] + tb * u[0], pb[1] + tb * u[1], d_linha):
                    tb -= h_malha / 20
                p0 = (pa[0] - max(ta, 0.0) * u[0], pa[1] - max(ta, 0.0) * u[1], d_linha)
                p1 = (pb[0] + max(tb, 0.0) * u[0], pb[1] + max(tb, 0.0) * u[1], d_linha)
                m.barras.append(cs.Barra(p0, p1, as_lado / n, phi, rho))
    if as_malha > 0:
        m.barras += _malha_central(bloco, as_malha, n_malha, ph2, d2, a, c, lq)
    if as_diag > 0:
        m.barras += _diagonais(bloco, m, as_diag, ph2, d2, a, c, lq, h_malha)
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
    if esforcos is not None:
        return m, cargas_proporcionais(m, bloco, esforcos)
    topo = [n for n in m.nos_na_caixa((min(px), min(py), zt), (max(px), max(py), zt))
            if _no_de_elemento_ativo(m, n, len(zs) - 2)]
    return m, {3 * n + 2: -DESLOC_PASSO for n in topo}


def _malha_central(bloco: Bloco, as_malha: float, n: int, phi: float, d2: float, a: cs.Aco, c: cs.Concreto,
                   lq: dict) -> list:
    """Malha («quadrillage») de Blévot e Frémy (1967, série 4N): em cada direção, n barras retas de face a face do bloco
    menos o cobrimento, na cota d2, repartidas por igual na faixa entre as faces internas das estacas das duas filas
    (centros a (k + ½)·w/n da borda da faixa, w = vão livre entre as estacas), cada uma com As/n. ρef pela Fig. 3.3
    (`cs.rho_ef_linhas`) com a largura do espaçamento w/n. Hipótese D-714: a figura do relatório não dá a posição."""
    if n < 1:
        raise ForaDoDominioCSFM("malha central sem número de barras")
    cont = bloco.contorno
    sx, sy = [p[0] for p in cont], [p[1] for p in cont]
    cob = bloco.cobrimento
    l = max(lq.values())
    out = []
    for direcao, k_pos in (("x", 1), ("y", 0)):
        cs_ = sorted({round((e.x, e.y)[k_pos], 9) for e in bloco.estacas})
        lo, hi = cs_[0] + l / 2, cs_[-1] - l / 2
        if hi <= lo:
            raise ForaDoDominioCSFM("malha central sem vão livre entre as estacas")
        w = hi - lo
        rho = cs.rho_ef_linhas([d2], [phi], [as_malha / n], (0.0, bloco.altura), a.ftk, c.fct, w / n)[0]
        for k in range(n):
            pos = lo + (k + 0.5) * w / n
            if direcao == "x":
                p0, p1 = (min(sx) + cob, pos, d2), (max(sx) - cob, pos, d2)
            else:
                p0, p1 = (pos, min(sy) + cob, d2), (pos, max(sy) - cob, d2)
            out.append(cs.Barra(p0, p1, as_malha / n, phi, rho))
    return out


def _diagonais(bloco: Bloco, m: cs.Modelo3D, as_diag: float, phi: float, d2: float, a: cs.Aco, c: cs.Concreto,
               lq: dict, h_malha: float) -> list:
    """Barras nas diagonais do quadrilátero das estacas (Blévot e Frémy 1967, série 4N: «diagonales»), de estaca a
    estaca oposta e prolongadas até a face do bloco menos o cobrimento, na cota d2, com As = as_diag por diagonal,
    espalhadas na largura da estaca como os tirantes das filas e dos lados (Q.5h6b/Q.5h6c)."""
    lados = lados_3d(bloco)
    if len(lados) != 4:
        raise ForaDoDominioCSFM("barras nas diagonais só no bloco de 4 estacas")
    v = [l_[0] for l_ in lados]
    cont = bloco.contorno
    cob = bloco.cobrimento
    rho = _rho_tirante_3d(as_diag, phi, d2, bloco.altura, a, c, max(e.diametro for e in bloco.estacas))
    w = max(max(lq.values()) - 2 * cob, 0.0)
    n = 1 if w <= 1e-9 else max(2, round(w / h_malha) + 1)
    offs = [0.0] if n == 1 else list(np.linspace(-w / 2, w / 2, n))
    out = []
    for a_, b_ in ((v[0], v[2]), (v[1], v[3])):
        L = math.hypot(b_[0] - a_[0], b_[1] - a_[1])
        u = ((b_[0] - a_[0]) / L, (b_[1] - a_[1]) / L)
        nn = (-u[1], u[0])
        for o in offs:
            pa = (a_[0] + o * nn[0], a_[1] + o * nn[1])
            pb = (b_[0] + o * nn[0], b_[1] + o * nn[1])
            ta = _ate_a_borda(cont, pa, (-u[0], -u[1]), cob)
            tb = _ate_a_borda(cont, pb, u, cob)
            while ta > 0 and not _ponto_ativo(m, pa[0] - ta * u[0], pa[1] - ta * u[1], d2):
                ta -= h_malha / 20
            while tb > 0 and not _ponto_ativo(m, pb[0] + tb * u[0], pb[1] + tb * u[1], d2):
                tb -= h_malha / 20
            p0 = (pa[0] - max(ta, 0.0) * u[0], pa[1] - max(ta, 0.0) * u[1], d2)
            p1 = (pb[0] + max(tb, 0.0) * u[0], pb[1] + max(tb, 0.0) * u[1], d2)
            out.append(cs.Barra(p0, p1, as_diag / n, phi, rho))
    return out


def nos_do_topo_do_pilar(m: cs.Modelo3D, contorno) -> list[int]:
    """Nós do topo da placa do pilar: no plano zs[-1], dentro do contorno (com folga de meio milímetro, para pegar
    os nós da borda) e de algum elemento ativo da última camada."""
    from estructo.fundacoes.blocos.bielas import _dentro
    zt = m.zs[-1]
    xs_, ys_ = [p[0] for p in contorno], [p[1] for p in contorno]
    return [n for n in m.nos_na_caixa((min(xs_), min(ys_), zt), (max(xs_), max(ys_), zt))
            if _dentro(contorno, m.coord(n)[0], m.coord(n)[1], tol=5e-4)
            and _no_de_elemento_ativo(m, n, len(m.zs) - 2)]


def placas_dos_pilares(m: cs.Modelo3D, bloco: Bloco) -> list:
    """Placas rígidas de `cs.calcular`: por pilar, os gl em z dos nós do topo da placa e (1, x − xp, y − yp)."""
    out = []
    vistos: set[int] = set()
    for p in bloco.pilares:
        nos = nos_do_topo_do_pilar(m, p.contorno())
        if vistos & set(nos):
            raise ForaDoDominioCSFM(f"a placa do pilar {p.id} encosta na de outro pilar (pilares colados: junte-os "
                                    "num pilar só)")
        vistos |= set(nos)
        out.append(([3 * n + 2 for n in nos],
                    np.array([(1.0, m.coord(n)[0] - p.x, m.coord(n)[1] - p.y) for n in nos])))
    return out


def cargas_proporcionais(m: cs.Modelo3D, bloco: Bloco, esforcos: dict) -> np.ndarray:
    """Vetor de forças (kN por gl) para P = 1 kN: cada pilar k leva Nk/ΣN, repartida nos nós do topo da placa dele
    linearmente, f = a + b·(x − xc) + c·(y − yc), com Σf = N, Σf·(x − xp) = My e Σf·(y − yp) = −Mx em torno do ponto
    de referência do pilar (xp, yp) (convenção do contrato: My > 0 comprime +x, Mx > 0 comprime −y). As cortantes e a
    torção não entram (o pilar é carregado só na vertical; nota no quadro)."""
    total = 0.0
    for p in bloco.pilares:
        e = esforcos.get(p.id)
        if e is None or e.N <= 0:
            raise ForaDoDominioCSFM(f"pilar {p.id} sem compressão: o CSFM 3D carrega os pilares comprimidos")
        total += e.N
    f = np.zeros(3 * m.n_nos)
    for p in bloco.pilares:
        e = esforcos[p.id]
        nos = nos_do_topo_do_pilar(m, p.contorno())
        if len(nos) < 3:
            raise ForaDoDominioCSFM(f"o pilar {p.id} não cobre elementos da malha (malha grossa demais)")
        xy = np.array([m.coord(n)[:2] for n in nos])
        xc, yc = xy.mean(axis=0)
        A = np.column_stack([np.ones(len(nos)), xy[:, 0] - xc, xy[:, 1] - yc])
        if np.linalg.matrix_rank(A) < 3:
            raise ForaDoDominioCSFM(f"os nós do topo do pilar {p.id} ficam numa linha só (malha grossa demais para "
                                    "repartir N e momentos)")
        # Σf = N; Σf·(x − xc) = My + N·(xp − xc); Σf·(y − yc) = −Mx + N·(yp − yc)
        rhs = np.array([e.N, e.My + e.N * (p.x - xc), -e.Mx + e.N * (p.y - yc)])
        coef = np.linalg.lstsq(A.T @ A, rhs, rcond=None)[0]
        fz = A @ coef
        for n, v in zip(nos, fz):
            f[3 * n + 2] -= v / total                   # para baixo
    return f


def _rho_tirante_3d(As, phi, d_linha, H, a: cs.Aco, c: cs.Concreto, D: float) -> float:
    """ρef do tirante 3D pela Fig. 3.3 na vertical (`cs.rho_ef_linhas`: faixa min(Øc,eff; 2·d')) e, na horizontal,
    a largura da estaca (hipótese da D-711, mantida no Q.5h5)."""
    return cs.rho_ef_linhas([d_linha], [phi], [As], (0.0, H), a.ftk, c.fct, D)[0]


def _ponto_ativo(m: cs.Modelo3D, x: float, y: float, z: float) -> bool:
    """O ponto cai dentro de um elemento ativo (fora da malha: falso)."""
    i, j, k = (int(np.searchsorted(v, c)) - 1 for v, c in ((m.xs, x), (m.ys, y), (m.zs, z)))
    sh = m.ativo.shape
    return 0 <= i < sh[0] and 0 <= j < sh[1] and 0 <= k < sh[2] and bool(m.ativo[i, j, k])


def _no_de_elemento_ativo(m: cs.Modelo3D, n: int, k: int) -> bool:
    """O nó n (no plano zs[k + 1]) pertence a algum elemento ativo da camada k."""
    x, y, _ = m.coord(n)
    i, j = int(np.argmin(abs(m.xs - x))), int(np.argmin(abs(m.ys - y)))
    return any(m.ativo[ii, jj, k] for ii in (i - 1, i) for jj in (j - 1, j)
               if 0 <= ii < m.ativo.shape[0] and 0 <= jj < m.ativo.shape[1])


def carga_ultima_3d(bloco: Bloco, as_x: float, as_y: float, d_linha: float, h_malha: float, **kw) -> CargaUltima:
    """Carga última do pilar (kN); `as_lado` (em kw) põe o tirante sobre os lados do polígono das estacas. Com
    `esforcos` (Q.5h5), cargas proporcionais nos pilares e Pu = soma das normais na ruptura."""
    m, ref = modelo_3d(bloco, as_x, as_y, d_linha, h_malha, **kw)
    if isinstance(ref, dict):
        r = cs.calcular(m, passos=80, fator_max=80.0, precisao=0.005, tol=2e-3, max_iter=80, deslocamento=ref)
    else:
        r = cs.calcular(m, passos=80, fator_max=80.0, precisao=0.005, tol=2e-3, max_iter=80, carga_generalizada=ref,
                        desloc_ref=DESLOC_PASSO, placas_rigidas=placas_dos_pilares(m, bloco))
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
