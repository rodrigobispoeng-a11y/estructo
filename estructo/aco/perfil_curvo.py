"""Verificação do perfil de aço curvo, em arco de circunferência (AS.4c, D-3505). Sem Qt.

A NBR 8800:2024 não trata a barra curva. As resistências são as dela, com os efeitos da curvatura tirados da teoria da elasticidade:

- no plano da curva, a flambagem usa o desenvolvimento com K = 1; o arco de duas rótulas de apoios fixos resiste mais (Timoshenko e Gere, *Theory of
  Elastic Stability*, 7.3 e 7.5);
- fora do plano, a flexão se acopla à torção. A força e o momento críticos do trecho curvo entre contenções (idem, 7.7 a 7.9) viram o comprimento reto
  de igual força ou momento, que entra nas curvas da norma;
- as mesas, ou a alma, perpendiculares ao raio se fletem com a força radial σ·t/R, e o que sobra para a tensão longitudinal sai de von Mises;
- a tensão na face de dentro cresce com h/R (Winkler e Bach): o momento resistente se reduz por 1 − h/(2R), e abaixo de R/h = 5 não se verifica;
- a curva no plano das mesas dá torção. No I ela é levada pela flexão lateral das mesas; no tubo, pelo item 5.5.2 da norma.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import barras as ba
from estructo.aco.materiais import GAMA_A1, NI, Aco, E, G, sem_alivio
from estructo.aco.secoes import SecaoAco

RAIO_MINIMO = 5.0                # R/h: abaixo disto a teoria da barra esbelta não vale
DEFORMACAO_A_FRIO = 0.02         # h/(2R): acima disto a curva a frio pede escolha do aço pela tenacidade (EN 1993-1-10, 2.3.1)
CURVA_FORTE = 0.98 * math.pi     # rad entre contenções: perto da semicircunferência o trecho gira em volta da corda
_TOL = 1e-3                      # kN e kN·m
AXIAL, MX, MY = "Axial com flexão", "Flexão no plano da alma (Mx)", "Flexão no plano das mesas (My)"


# --- a flambagem fora do plano ------------------------------------------------------------------------------------------
def rigidezes(s: SecaoAco, no_alma: bool, comprimento: float) -> tuple[float, float]:
    """(flexão fora do plano da curva, torção com o empenamento da meia onda), MN·m²."""
    return E * (s.iy if no_alma else s.ix), G * s.j + (math.pi / comprimento) ** 2 * E * s.cw


def forca_critica(b: float, c: float, r0: float, comprimento: float, raio: float) -> float:
    """MN: a menor força que flamba para fora do plano o trecho curvo de pontas seguras à translação e à torção, com o deslocamento lateral u e o
    giro φ em meia onda de seno. Curvaturas κ = u″ + φ/R e τ = φ′ − u′/R; trabalho de N em u′² + r0²·φ′². Sem r0 é a fórmula de Timoshenko e Gere,
    N = B·k²·(1 − θ²/π²)²/(1 + θ²·B/(π²·C)); com R infinito, a menor entre a flexão e a torção da barra reta."""
    k, q = math.pi / comprimento, 1.0 / raio
    rigidez = b * np.array([[k ** 4, -k * k * q], [-k * k * q, q * q]]) + c * k * k * np.array([[q * q, -q], [-q, 1.0]])
    escala = np.diag([1.0 / k, 1.0 / (k * r0)])
    return float(np.linalg.eigvalsh(escala @ rigidez @ escala)[0])


def momento_critico(b: float, c: float, comprimento: float, raio: float) -> float:
    """MN·m: do momento constante no plano da curva, no sentido que flamba primeiro (Timoshenko e Gere, 7.8): a menor raiz de
    (M + B/R)·(M + C/R) = B·C·k²."""
    k, q = math.pi / comprimento, 1.0 / raio
    return math.sqrt(((b - c) * q / 2) ** 2 + b * c * k * k) - (b + c) * q / 2


def comprimento_de_flambagem(s: SecaoAco, no_alma: bool, comprimento: float, raio: float) -> float:
    """m: o da barra reta com a mesma força crítica fora do plano da curva."""
    b, c = rigidezes(s, no_alma, comprimento)
    return math.pi * math.sqrt(b / forca_critica(b, c, s.r0, comprimento, raio))


def comprimento_destravado(s: SecaoAco, comprimento: float, raio: float) -> float:
    """m: o Lb da barra reta com o mesmo momento crítico, com a curva no plano da alma."""
    b, c = rigidezes(s, True, comprimento)
    return _da_reta(s, momento_critico(b, c, comprimento, raio))


def _da_reta(s: SecaoAco, m: float) -> float:
    """m: o Lb em que a barra reta flamba com o momento constante `m` (MN·m)."""
    b = E * s.iy
    gj, w = b * G * s.j, b * E * s.cw                                             # w·k⁴ + gj·k² = M²
    k2 = m * m / gj if w <= 0.0 else (-gj + math.sqrt(gj * gj + 4 * w * m * m)) / (2 * w)
    return math.pi / math.sqrt(k2)


def momento_critico_do_balanco(s: SecaoAco, raio: float, comprimento: float, x: np.ndarray, n: np.ndarray, m: np.ndarray) -> float:
    """MN·m: o maior momento do diagrama `m` na carga que flamba para fora do plano o balanço curvo no plano da alma. `x` (m) vai do engaste à ponta
    livre; `m` (MN·m) é positivo com tração na face de dentro da curva; `n` (MN), só a tração: a compressão entra na conta dela, e somar as duas
    razões é seguro, porque o domínio estável é convexo nas cargas (Papkovich). Infinito quando nenhum múltiplo do diagrama flamba.

    Barra inextensível de eixo t(s), com o raio para fora r e b = t × r. A rotação w = (w·t) t + (w·r) r, nula no engaste, tem a energia
    ½∫[B(w′·r)² + GJ(w′·t)² + ECw((w′·t)′)²] − ½∫M b·(w × w′) − ½∫(N t + V r)·(w × (w × t)), com M′ = −V e as cargas mortas no eixo. Ritz com s vezes
    os polinômios de Legendre. Reta, dá as soluções do balanço de Timoshenko e Gere, 6.3."""
    maior = _maior_multiplo(s, raio, comprimento, x, n, m, 0.0)
    return float(np.abs(m).max()) / maior if maior > 1e-9 else math.inf


def forca_critica_do_balanco(s: SecaoAco, raio: float, comprimento: float) -> float:
    """MN: a compressão, constante ao longo do balanço, que o flamba para fora do plano, com a parcela N·r0² do giro. A que cai para a ponta fica do
    lado seguro. Reta, a menor entre π²·EIy/(4·L²) e a da torção."""
    x = np.array([0.0, comprimento])
    return 1.0 / _maior_multiplo(s, raio, comprimento, x, -np.ones(2), np.zeros(2), s.r0)


def _maior_multiplo(s: SecaoAco, raio: float, comprimento: float, x: np.ndarray, n: np.ndarray, m: np.ndarray, r0: float) -> float:
    """O inverso do fator de carga crítico, pela energia de `momento_critico_do_balanco`."""
    g, pesos = np.polynomial.legendre.leggauss(32)
    v, pesos = (g + 1) / 2, pesos / 2 * comprimento
    a, p, q = v * comprimento / raio, v * comprimento, 1.0 / raio
    meios, passos = (x[1:] + x[:-1]) / 2, np.diff(x)
    bons = passos > 1e-6
    corta = -np.interp(p, meios[bons], (np.diff(m)[bons] / passos[bons]))
    momento, normal = np.interp(p, x, m), np.interp(p, x, n)
    formas = [np.polynomial.Polynomial((0, 1)) * np.polynomial.Legendre.basis(k, (0, 1)).convert(kind=np.polynomial.Polynomial) for k in range(10)]
    f, d1, d2 = (np.stack([(forma.deriv(k) if k else forma)(v) for forma in formas]) / comprimento ** k for k in range(3))
    # cada forma multiplica um eixo fixo: o de t e o de r no engaste; t = (cos a, −sen a), r = (sen a, cos a)
    c, z = np.cos(a), np.sin(a)
    em_t, em_r = (lambda h: np.concatenate([h * c, -h * z])), (lambda h: np.concatenate([h * z, h * c]))
    torce = em_t(d2) - q * em_r(d1)                                               # (w′·t)′, com t′ = −r/R
    rigidez = (em_r(d1) * E * s.iy * pesos) @ em_r(d1).T + (em_t(d1) * G * s.j * pesos) @ em_t(d1).T + (torce * E * s.cw * pesos) @ torce.T
    gira = (em_t(f) * momento * pesos) @ em_r(d1).T - (em_r(f) * momento * pesos) @ em_t(d1).T           # b·(w × w′)
    puxa = (em_r(f) * corta * pesos) @ em_t(f).T - (em_r(f) * normal * pesos) @ em_r(f).T                # n·(w × (w × t)) = V wr wt − N wr²
    carga = gira + puxa - (em_t(d1) * normal * r0 ** 2 * pesos) @ em_t(d1).T
    raiz = np.linalg.inv(np.linalg.cholesky(rigidez))
    return float(np.linalg.eigvalsh(raiz @ (carga + carga.T) / 2 @ raiz.T)[-1])


# --- a seção ------------------------------------------------------------------------------------------------------------
def tensao_transversal(s: SecaoAco, no_alma: bool, raio: float, sn: np.ndarray, sx: np.ndarray, sy: np.ndarray) -> np.ndarray:
    """MPa: a flexão da parede perpendicular ao raio com a força radial σ·t/R, na superfície dela. `sn`, `sx` e `sy`: as tensões do axial e dos
    momentos nas duas direções.

    Mesa do I em balanço: 6·(σ·t/R)·c²/2/t² = 3·σ·c²/(R·t); a parte do momento na outra direção cresce da alma à ponta e dá 2·σ·c²/(R·t). Placa apoiada nos dois lados, de largura w: momento w²/8 da parte constante e w²/62,4 da
    que varia de +σ a −σ. Tubo circular: anel com a força p·sen φ, momento p·r²/4 (Brazier); a parte do axial se equilibra na membrana."""
    if s.forma == "TC":
        r = (s.h - s.tw) / 2
        return 1.5 * (sx if no_alma else sy) * r * r / (raio * s.tw)
    if s.forma == "I" and no_alma:
        c = (s.b - s.tw) / 2
        return (3.0 * (sn + sx) + 2.0 * sy) * c * c / (raio * s.tf)
    w, t = (s.h - 2 * s.tf, s.tw) if s.forma == "I" else (s.b - s.tw, s.tf) if no_alma else (s.h - s.tf, s.tw)
    constante, varia = (sn, sx) if s.forma == "I" else (sn + sx, sy) if no_alma else (sn + sy, sx)
    return 6.0 * w * w / (raio * t) * (constante / 8 + varia / (36 * math.sqrt(3)))


def reducao_das_paredes(s: SecaoAco, aco: Aco, no_alma: bool, raio: float, sn: np.ndarray, sx: np.ndarray, sy: np.ndarray) -> np.ndarray:
    """O que sobra da tensão longitudinal, de σ² + σ·σt + σt² = fyd² (von Mises, as duas de sinais contrários): √(1 − 3/4·(σt/fyd)²) − σt/(2·fyd)."""
    fyd = aco.fy / GAMA_A1
    sobe = np.minimum(1.0, fyd / np.maximum(sn + sx + sy, 1e-9))                 # σ não passa do escoamento
    t = tensao_transversal(s, no_alma, raio, sn * sobe, sx * sobe, sy * sobe) / fyd
    return np.maximum(np.sqrt(np.maximum(1.0 - 0.75 * t * t, 0.0)) - t / 2, 1e-3)


def altura_na_curva(s: SecaoAco, no_alma: bool) -> float:
    return s.h if no_alma else s.b


def reducao_da_curvatura(s: SecaoAco, no_alma: bool, raio: float) -> float:
    return 1.0 - altura_na_curva(s, no_alma) / (2.0 * raio)


def forca_radial(s: SecaoAco, aco: Aco, no_alma: bool) -> ba.Resistencia:
    """kN por metro: das almas à força das mesas dividida pelo raio. Placa comprimida e apoiada nas mesas, com a curva de compressão da norma
    (5.3.3) e σe = π²·E/(12·(1 − ν²))·(t/h)²."""
    h, t, quantas = (s.h - 2 * s.tf, s.tw, 1) if s.forma == "I" else (s.h - 2 * s.tf, s.tw, 2) if no_alma else (s.b - 2 * s.tw, s.tf, 2)
    se = math.pi ** 2 * E / (12 * (1 - NI ** 2)) * (t / h) ** 2
    lam2 = aco.fy / se
    chi = 0.658 ** lam2 if lam2 <= 2.25 else 0.877 / lam2
    rd = chi * aco.fy * t * quantas / GAMA_A1 * ba.KN
    return ba.Resistencia(rd, "Compressão da alma na direção do raio", (("Compressão da alma na direção do raio", rd),),
                          (ba.Passo("h/tw", h / t), ba.Passo("χ", chi, "", "5.3.3")))


def torcao_do_tubo(s: SecaoAco, aco: Aco, comprimento: float) -> ba.Resistencia:
    """kN·m, 5.5.2.1."""
    fy, raiz = aco.fy, math.sqrt(E / aco.fy)
    if s.forma == "TC":
        wt, d = math.pi * (s.h - s.tw) ** 2 * s.tw / 2, s.h / s.tw
        tau, item = max(1.23 * E / (d ** 1.25 * math.sqrt(comprimento / s.h)), 0.60 * E / d ** 1.5), "5.5.2.1.2"
    else:
        wt = 2 * (s.b - s.tw) * (s.h - s.tw) * s.tw - 4.5 * (4 - math.pi) * s.tw ** 3
        d, item = (max(s.h, s.b) - 2 * s.raio) / s.tw, "5.5.2.1.3"
        if d > 260:
            raise ba.NaoPrevisto("tubo com h/t acima de 260 à torção (5.5.2.1.3)")
        tau = 0.60 * fy if d <= 2.45 * raiz else 0.60 * fy * 2.45 * raiz / d if d <= 3.07 * raiz else 0.46 * math.pi ** 2 * E / d ** 2
    escoa = tau >= 0.60 * fy
    rd = wt * min(tau, 0.60 * fy) / GAMA_A1 * ba.KN
    modo = "Escoamento por torção" if escoa else "Instabilidade por torção"
    return ba.Resistencia(rd, modo, ((modo, rd),), (ba.Passo("WT", wt * 1e6, "cm³", item),))


# --- a barra ------------------------------------------------------------------------------------------------------------
def exigir_previsto(s: SecaoAco, no_alma: bool, raio: float) -> None:
    if s.forma not in ("I", "TR", "TC") or s.mesas:
        raise ba.NaoPrevisto("perfil curvo sem dois eixos de simetria: a curva dá torção fora do que está implementado (D-3505)")
    if raio < RAIO_MINIMO * altura_na_curva(s, no_alma):
        raise ba.NaoPrevisto(f"raio da curva menor que {RAIO_MINIMO:.0f} vezes a medida do perfil (D-3505)")


def verificar(pior, s: SecaoAco, aco: Aco, nomes, x: np.ndarray, esf: np.ndarray, *, raio: float, no_alma: bool, desenvolvimento: float, lx: float,
              ly: float, trechos, viga: bool, axial_de_viga: float, giro: float = 0.0,
              balanco: float = 1.0, tracao_dentro: float = 1.0, livre_no_comeco: bool = False,
              no_plano: float | None = None) -> list[str]:
    """Como `verificacao_edificio._verificar_peca`, com a curva. `raio`: do eixo do perfil; `no_alma`: a curva no plano da alma; `lx`, `ly` e
    `trechos` medidos ao longo do arco; `giro` (rad): o ângulo dos arcos em que a barra segue, sem nada que a segure na emenda;
    `balanco`: o K da linha com a ponta livre, que já está em `lx` e `ly`; `tracao_dentro`:
    o sinal do momento Mx que traciona a face de dentro da curva; `livre_no_comeco`: a ponta livre está em x = 0; `no_plano`: no banzo de treliça, o
    comprimento de flambagem no plano da curva, entre os nós (D-3736). Devolve os avisos."""
    exigir_previsto(s, no_alma, raio)
    n, vx, vy, mx, my, t = -esf[..., 0], esf[..., 1], esf[..., 2], esf[..., 4], esf[..., 5], np.abs(esf[..., 3])
    dentro, fora = (lx, ly) if no_alma else (max(lx, ly), lx)

    if no_plano is not None:
        dentro = no_plano

    def curva(comprimento: float) -> float:
        """O raio do trecho; no que segue além do arco, reto ou noutros arcos, a curvatura se distribui no comprimento."""
        fisico = comprimento / balanco                                            # no balanço, K vezes o arco: a metade do arco espelhado no engaste
        angulo = balanco * (min(fisico, desenvolvimento) / raio + (giro if fisico > desenvolvimento * (1 + 1e-6) else 0.0))
        if angulo > CURVA_FORTE:
            raise ba.NaoPrevisto("trecho em semicírculo sem contenção lateral no meio: ele gira em volta da corda (D-3505)" if balanco == 1.0 else
                                 "balanço curvo de quase um quarto de volta ou mais sem contenção lateral (D-3505)")
        return comprimento / angulo
    lado = ly if ly > balanco * desenvolvimento + 1e-3 else 0.0                              # a emenda não segura de lado: vale a linha inteira
    equivalente = comprimento_de_flambagem(s, no_alma, fora, curva(fora))
    sozinho = balanco > 1.0 and no_alma and not lado and len(trechos) == 1                   # a barra é o balanço inteiro
    if sozinho:
        equivalente = max(fora, math.pi * math.sqrt(E * s.iy / forca_critica_do_balanco(s, raio, desenvolvimento)))
    lex, ley = (dentro, equivalente) if no_alma else (equivalente, dentro)
    avisos = []
    if (e := altura_na_curva(s, no_alma) / (2 * raio)) > DEFORMACAO_A_FRIO:
        avisos.append(f"Curvado a frio, o perfil se deforma {100 * e:.1f} % na face de fora: confira o aço com quem curva ou peça a quente.".replace(".", ",", 1))
    curvo = (ba.Passo("R", raio, "m"), ba.Passo("Leq fora do plano", equivalente, "m", "D-3505"))
    for nome, v, r in (("Cortante na alma", vy, ba.cortante_y), ("Cortante nas mesas", vx, ba.cortante_x)):
        if np.abs(v).max() > _TOL:
            rd = r(s, aco)
            c, k = np.unravel_index(np.abs(v).argmax(), v.shape)
            pior.por(nome, abs(v[c, k]), rd.rd, "kN", nomes[c], rd.modo, float(x[k]), "5.4.3", rd.passos)
    ne = [math.pi ** 2 * E * i / comp ** 2 * ba.KN for i, comp in ((s.ix, lex), (s.iy, ley))]
    nc = np.maximum(n, 0.0).max(axis=1)
    if (nc >= min(ne)).any():
        c = int(nc.argmax())
        pior.por(AXIAL, nc[c], min(ne), "kN", nomes[c], "Flambagem elástica da barra", None, "C.2.2", curvo, razao=math.inf)
        return avisos
    b1x, b1y = (1.0 / (1.0 - nc / v) for v in ne)                                 # C.2.2, com a carga no vão (Cm = 1)
    mxa, mya = np.abs(mx) * b1x[:, None], np.abs(my) * b1y[:, None]
    lateral = _momento_das_mesas(s, no_alma, raio, x, mxa, t, trechos, lado, balanco) if s.forma == "I" else np.zeros_like(t)
    sn, sx, sy = np.abs(n) / s.area / ba.KN, mxa / s.wx / ba.KN, (mya + 2 * np.minimum(lateral, 1e6)) / s.wy / ba.KN
    paredes = reducao_das_paredes(s, aco, no_alma, raio, sn, sx, sy)
    axial = np.zeros_like(n)
    for parte, nome, item, r in ((n, "Compressão", "5.3", lambda: ba.compressao(s, sem_alivio(aco), lex, ley)), (-n, "Tração", "5.2", lambda: ba.tracao(s, aco))):
        if parte.max() > _TOL:
            rd, razao = r(), np.zeros_like(n)
            razao = np.maximum(parte, 0.0) / (rd.rd * paredes)
            axial = np.maximum(axial, razao)
            c, k = np.unravel_index(razao.argmax(), razao.shape)
            modo = "Flambagem para fora do plano da curva" if rd.modo == f"Flexão em {'y' if no_alma else 'x'}" else rd.modo
            pior.por(nome, parte[c, k], rd.rd * paredes[c, k], "kN", nomes[c], modo, float(x[k]), item,
                     (*rd.passos, *curvo, ba.Passo("Redução pelas paredes", float(paredes[c, k]), "", "D-3505")))
    if not (viga and axial.max() < axial_de_viga):
        if n.max() > _TOL:
            pior.por("Esbeltez", max(dentro / (s.rx if no_alma else s.ry), fora / (s.ry if no_alma else s.rx)), 200.0, "", "—", "", None, "5.3.7")
        elif n.min() < -_TOL:
            pior.por("Esbeltez", desenvolvimento / s.rmin, 300.0, "", "—", "", None, "5.2.8")
    face = reducao_da_curvatura(s, no_alma, raio)
    razao_x, razao_y, razao_t = np.zeros_like(n), np.zeros_like(n), np.zeros_like(n)
    if mxa.max() > _TOL:
        for a, b in trechos:
            aqui = (x >= a - 1e-9) & (x <= b + 1e-9)
            if not aqui.any() or mxa[:, aqui].max() <= _TOL:
                continue
            livre = lado or balanco * (b - a)
            lb = comprimento_destravado(s, livre, curva(livre)) if no_alma else livre
            rds = [(ba.flexao_x(s, aco, lb), lb)] * len(mx)                      # Cb = 1: o do trecho reto não vale na curva
            if sozinho:
                rds = _no_balanco(s, aco, raio, x, np.maximum(-n, 0.0), tracao_dentro * mx, livre_no_comeco)
            resiste = np.array([r.rd for r, _lb in rds])[:, None] * paredes * (face if no_alma else 1.0)
            razao = np.where(aqui, mxa / resiste, 0.0)
            razao_x = np.maximum(razao_x, razao)
            c, k = np.unravel_index(razao.argmax(), razao.shape)
            rd, lb = rds[c]
            pior.por(MX, mxa[c, k], resiste[c, k], "kN·m", nomes[c], rd.modo, float(x[k]), "5.4.2 e Anexo D",
                     (*rd.passos, ba.Passo("Lb equivalente", lb, "m", "D-3505"), ba.Passo("Redução pelas paredes", float(paredes[c, k]), "", "D-3505"),
                      ba.Passo("Redução por h/R", face if no_alma else 1.0, "", "D-3505")))
    r_my = ba.flexao_y(s, aco)
    if mya.max() > _TOL:
        resiste = r_my.rd * paredes * (1.0 if no_alma else face)
        razao_y = mya / resiste
        c, k = np.unravel_index(razao_y.argmax(), razao_y.shape)
        pior.por(MY, mya[c, k], resiste[c, k], "kN·m", nomes[c], r_my.modo, float(x[k]), "5.4.2 e Anexo D", r_my.passos)
    if s.forma == "I":
        if lateral.max() > _TOL:
            razao_t = lateral / (r_my.rd / 2 * paredes)
            c, k = np.unravel_index(razao_t.argmax(), razao_t.shape)
            pior.por("Flexão lateral das mesas com a torção", lateral[c, k], r_my.rd / 2 * paredes[c, k], "kN·m", nomes[c], r_my.modo, float(x[k]), "D-3505",
                     (ba.Passo("R", raio, "m"), ba.Passo("Tsd", float(t[c, k]), "kN·m")))
    elif t.max() > _TOL:
        _torcao_no_tubo(pior, s, aco, nomes, x, desenvolvimento, t, np.abs(vx), np.abs(vy), axial + razao_x + razao_y)
    if s.forma != "TC" and (s.forma == "TR" or no_alma):
        b, tf, sm = (s.b, s.tf, sx) if no_alma else (s.h, s.tw, sy)
        q, rd = (sn + sm) * b * tf / raio * ba.KN, forca_radial(s, aco, no_alma)
        c, k = np.unravel_index(q.argmax(), q.shape)
        if q[c, k] > _TOL:
            pior.por("Força radial das mesas na alma", q[c, k], rd.rd, "kN/m", nomes[c], rd.modo, float(x[k]), "D-3505", rd.passos)
    momentos = razao_x + razao_y + razao_t
    if axial.max() > 1e-6 or sum(r.max() > 0.0 for r in (razao_x, razao_y, razao_t)) > 1:
        total = np.where(axial >= 0.2, axial + 8 / 9 * momentos, axial / 2 + momentos)                  # 5.5.1.2
        c, k = np.unravel_index(total.argmax(), total.shape)
        pior.por(AXIAL if axial.max() > 1e-6 else "Flexão nos dois planos", total[c, k], 1.0, "", nomes[c], "", float(x[k]), "5.5.1.2",
                 (ba.Passo("Nsd/Nrd", float(axial[c, k])), ba.Passo("Mx,sd/Mx,rd", float(razao_x[c, k])), ba.Passo("My,sd/My,rd", float(razao_y[c, k])),
                  ba.Passo("Mesas com a torção", float(razao_t[c, k])), ba.Passo("B1x", float(b1x[c]), "", "C.2.2"),
                  ba.Passo("B1y", float(b1y[c]), "", "C.2.2")))
    return avisos


def _no_balanco(s: SecaoAco, aco: Aco, raio: float, x: np.ndarray, n: np.ndarray, m: np.ndarray, livre_no_comeco: bool) -> list:
    """[(a resistência à flexão, Lb)] do balanço curvo em cada combinação, pelo Lb da barra reta com o momento crítico do diagrama dela, nunca menor que o
    balanço: a norma não dá Cb maior que 1 à ponta livre (5.4.2.3)."""
    s_, lado = (x[-1] - x)[::-1] if livre_no_comeco else x - x[0], slice(None, None, -1 if livre_no_comeco else 1)
    prontas: dict[float, object] = {}
    saida = []
    for nc, mc in zip(n[:, lado] / ba.KN, m[:, lado] / ba.KN):
        critico = momento_critico_do_balanco(s, raio, s_[-1], s_, nc, mc) if np.abs(mc).max() * ba.KN > _TOL else math.inf
        lb = max(s_[-1], _da_reta(s, critico) if math.isfinite(critico) else 0.0)
        lb = math.ceil(lb * 100 - 1e-6) / 100                                     # a favor da segurança, para reaproveitar a conta
        if lb not in prontas:
            prontas[lb] = ba.flexao_x(s, aco, lb)
        saida.append((prontas[lb], lb))
    return saida


def _momento_das_mesas(s: SecaoAco, no_alma: bool, raio: float, x: np.ndarray, mxa: np.ndarray, t: np.ndarray, trechos, lado: float,
                       balanco: float) -> np.ndarray:
    """kN·m em cada mesa do I, entre contenções a Lb: a torção inteira vira um par de cortantes T/h0 nas mesas, com momento até T·Lb/(2·h0). Na
    curva em planta, também a força M/h0 da mesa que se desvia, M/(h0·R) por metro, numa viga biapoiada: M·Lb²/(8·R·h0), com o acréscimo
    1/(1 − M/Mcr) da mesa comprimida que se afasta."""
    h0, saida = s.h - s.tf, np.zeros_like(t)
    for a, b in trechos:
        aqui, lb = (x >= a - 1e-9) & (x <= b + 1e-9), lado or balanco * (b - a)
        if not aqui.any():
            continue
        lateral = t[:, aqui].max(axis=1) * lb / (2 * h0)
        if not no_alma:
            m = mxa[:, aqui].max(axis=1)
            sobra = 1.0 - m / (ba.momento_critico(s, lb, 1.0) * ba.KN)
            lateral = np.maximum(lateral, np.where(sobra > 1e-6, m * lb * lb / (8 * raio * h0) / np.maximum(sobra, 1e-6), np.inf))
        saida[:, aqui] = np.maximum(saida[:, aqui], lateral[:, None])
    return saida


def _torcao_no_tubo(pior, s, aco, nomes, x, comprimento, t, vx, vy, normais) -> None:
    rd = torcao_do_tubo(s, aco, comprimento)
    c, k = np.unravel_index(t.argmax(), t.shape)
    pior.por("Torção", t[c, k], rd.rd, "kN·m", nomes[c], rd.modo, float(x[k]), rd.passos[0].item, rd.passos)
    corte = np.maximum(vy / ba.cortante_y(s, aco).rd, vx / ba.cortante_x(s, aco).rd)
    total = np.where(t > 0.2 * rd.rd, normais + (corte + t / rd.rd) ** 2, 0.0)
    c, k = np.unravel_index(total.argmax(), total.shape)
    if total[c, k] > 0.0:
        pior.por("Torção com os demais esforços", total[c, k], 1.0, "", nomes[c], "", float(x[k]), "5.5.2.2")
