"""Q.5j2: métodos Fusco A e Fusco B para blocos de duas estacas (paridade com o TQS, docs.tqs.com.br id 3870, que os
cita como «Fusco, 1994, pp. 344–346»). Sem Qt; kN, m, MPa.

Fonte: FUSCO, P. B. *Técnica de armar as estruturas de concreto*. 2ª ed. revisada e ampliada. São Paulo: Pini,
2013, cap. 11 (pp. 345–356; o PDF escaneado tem página = livro + 10). As páginas 344–346 da 1ª edição (1994) caem
neste capítulo.

Modelo comum (Fig. 11.1-d, p. 347; Fig. 11.3-a, p. 353; Fig. 11.3-c, p. 354):
- tirante sobre a estaca: Rs = R·c/z, com c a distância em planta do centro da estaca ao ponto convencional do pilar,
  a 0,25·ap da face para dentro (Fig. 11.1-b, p. 346);
- braço z = h − x − d' (Fig. 11.3-a e «regras práticas» da Fig. 11.3-c), com d' = 0,15·a_est (Fig. 11.3-c e 11.3-d);
- As = Rs/fyd.

A diferença entre A e B está na profundidade x (o TQS diz isso no texto da página id 3870):
- **A**: x pela tabela «Valores de x/b» da Fig. 11.2-c (p. 350), em função da taxa ρ da armadura do pilar (1 %, 2 %,
  3 %) e da forma da seção (quadrado ou «muito alongado», a = 10·b, p. 349);
- **B**: x onde a tensão na área ampliada pelo leque de abertura arctg 2 (b + 4x, Fig. 11.2-a, p. 348) cai a
  0,20·fcd (p. 349–351): (a + 4x)·(b + 4x)·0,20·fcd = Nd.

Verificações (as do livro):
- afastamento da estaca c ≤ 1,5·h (Fig. 11.1-b, p. 346: biela não mais abatida que arctg 2/3);
- pilar: Nd ≤ 2·(Ac·0,85·fcd) (p. 349);
- tensão no plano x (só o A, onde x não sai da condição): Nd/((a + 4x)(b + 4x)) ≤ 0,20·fcd;
- estaca: Rd/A_est ≤ 0,20·fcd·1,4² (p. 352). O livro escreve «= 0,5 fcd», mas 0,20·1,4² = 0,392; o Estructo adota o
  menor (hipótese conservadora, D-703) e mostra a razão.

Leitura do TQS (padrão desde 29/11/2026, rodada do CT-B3 no TQS V26 e fórmulas da página id 3870 transcritas;
D-703): o TQS lê o mesmo capítulo com espraiamento a 45° e braço z = d − x/2:
- A: x/b = (1 + α)/(4·tg θ1)·[−1 + √(1 − 4α·γn·(1/γn − ρ·fyd/(0,20·fcd) − 0,85/0,20)/(1 + α)²)], α = a/b ≥ 1, com
  θ1 = 45° e o limite tg θ1 = 2 (vale o menor x) e x ≤ 0,5·h;
- B: (a + 2x)(b + 2x)·0,20·fcd = γn·Nd, x ≤ 0,5·h;
- γn = 1,2 (coeficiente adicional do TQS para blocos) entra no x e na tensão do plano x; a As da coluna sai SEM o γn,
  como as dos outros métodos do quadro (o TQS a multiplica por 1,2: D-704);
- tensão no plano x (A e B): γn·Nd/(min(a + 2x; 0,85·L)·min(b + 2x; 0,85·L)) ≤ 0,20·fcd, L = lado do bloco;
- estaca: Rd/A_est ≤ 0,9·min(fck; 18 MPa)/1,4 (critério «FCK para estacas» do TQS);
- ângulo θ = arctg(z/c) entre arctg 2/3 (33,7°) e arctg 2 (63,4°).
A leitura «livro» abaixo continua disponível (`leitura="livro"`).

Hipóteses da leitura «livro» (D-703): interpolação linear da tabela em ρ (limitada a 1 %–3 %) e na
razão a/b entre 1 (quadrado) e 10 (muito alongado); seção do pilar (quadrado equivalente, retangular, nenhuma) só no
ap do ponto convencional, e x sempre com as dimensões reais do pilar; com momento, vale o maior Rs das duas estacas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

GAMA_C, GAMA_S = 1.4, 1.15                    # NBR 6118:2023, 12.4.1
RHO_TABELA = (0.01, 0.02, 0.03)               # Fusco 2013, Fig. 11.2-c (p. 350)
X_B_QUADRADO = (0.35, 0.42, 1.0)
X_B_ALONGADO = (0.8, 1.0, 1.2)
ALFA_ALONGADO = 10.0                          # «seções muito alongadas, com até a = 10b» (p. 349)
SIGMA_REDUZIDA = 0.20                         # × fcd no plano x (p. 349–351)
D_LINHA_ESTACA = 0.15                         # × a_est (Fig. 11.3-c, p. 354)
C_MAX_H = 1.5                                 # c ≤ 1,5·h (Fig. 11.1-b, p. 346)
LIMITE_ESTACA = SIGMA_REDUZIDA * 1.4 ** 2     # × fcd (p. 352; D-703: 0,392 em vez de 0,5)
GAMA_N_TQS = 1.2                              # coeficiente adicional dos blocos no TQS (D-704)
FCK_ESTACA_MAX_TQS = 18.0                     # MPa, critério «FCK para estacas ≤ 180 kgf/cm²» do TQS
TG_TETA1_TQS = (1.0, 2.0)                     # θ1 = 45° e o limite arctg 2 (63,4°): vale o menor x
X_MAX_H_TQS = 0.5                             # x ≤ 0,5·h
FATOR_L_TQS = 0.85                            # área ampliada limitada a 0,85 do lado do bloco
TG_FAIXA_TQS = (2.0 / 3.0, 2.0)               # θ = arctg(z/c) entre 33,7° e 63,4°
LEITURAS = ("TQS", "livro")


def x_tqs_a(a: float, b: float, rho: float, fck: float, fyk: float, tg: float, gama_n: float = GAMA_N_TQS) -> float:
    """Fusco A na leitura do TQS (página id 3870): x/b = (1 + α)/(4·tg θ1)·[−1 + √(1 − 4α·γn·(1/γn − ρ·fyd/(0,20·fcd)
    − 0,85/0,20)/(1 + α)²)], α = a/b com a ≥ b."""
    a, b = max(a, b), min(a, b)
    if b <= 0:
        return 0.0
    al = a / b
    fyd, fcd = fyk / GAMA_S, fck / GAMA_C
    dentro = 1.0 / gama_n - rho * fyd / (SIGMA_REDUZIDA * fcd) - 0.85 / SIGMA_REDUZIDA
    return b * (1 + al) / (4 * tg) * (-1 + math.sqrt(1 - 4 * al * gama_n * dentro / (1 + al) ** 2))


def x_tqs_b(a: float, b: float, nd: float, fck: float, gama_n: float = GAMA_N_TQS) -> float:
    """Fusco B na leitura do TQS: (a + 2x)(b + 2x)·0,20·fcd = γn·Nd, raiz positiva de 4x² + 2(a + b)x + ab − A = 0."""
    fcd = fck / GAMA_C * 1000.0
    alvo = gama_n * nd / (SIGMA_REDUZIDA * fcd)
    disc = (2 * (a + b)) ** 2 - 16 * (a * b - alvo)
    return max(0.0, (-2 * (a + b) + math.sqrt(max(disc, 0.0))) / 8.0)


def x_tabela(a: float, b: float, rho: float) -> float:
    """Fusco A: x = (x/b)·b pela Fig. 11.2-c, com a ≥ b as dimensões do pilar (m) e ρ = As/Ac do pilar."""
    a, b = max(a, b), min(a, b)
    if b <= 0:
        return 0.0
    r = min(max(rho, RHO_TABELA[0]), RHO_TABELA[-1])
    k = 0 if r <= RHO_TABELA[1] else 1
    t = (r - RHO_TABELA[k]) / (RHO_TABELA[k + 1] - RHO_TABELA[k])
    q = X_B_QUADRADO[k] + t * (X_B_QUADRADO[k + 1] - X_B_QUADRADO[k])
    al = X_B_ALONGADO[k] + t * (X_B_ALONGADO[k + 1] - X_B_ALONGADO[k])
    u = min(max((a / b - 1.0) / (ALFA_ALONGADO - 1.0), 0.0), 1.0)
    return (q + u * (al - q)) * b


def x_tensao(a: float, b: float, nd: float, fck: float) -> float:
    """Fusco B: (a + 4x)(b + 4x)·0,20·fcd = Nd (Fig. 11.2-a), raiz positiva de 16x² + 4(a + b)x + ab − A = 0."""
    fcd = fck / GAMA_C * 1000.0                                     # kPa
    alvo = nd / (SIGMA_REDUZIDA * fcd)
    disc = (4 * (a + b)) ** 2 - 4 * 16 * (a * b - alvo)
    return max(0.0, (-4 * (a + b) + math.sqrt(max(disc, 0.0))) / 32.0)


@dataclass(frozen=True)
class ResultadoFusco:
    variante: str                 # "A" ou "B"
    x: float                      # m
    d_linha: float                # m
    z: float                      # m
    c: tuple[float, ...]          # m, por estaca
    tirante: float                # kN, o maior Rs
    area: float                   # cm²
    sigma_x: float                # kPa no plano x (Nd na área ampliada)
    limite_x: float               # kPa
    sigma_estaca: float           # kPa, a maior
    limite_estaca: float          # kPa
    sigma_pilar: float            # kPa, Nd/Ac
    limite_pilar: float           # kPa, 2·0,85·fcd
    c_max: float                  # m, 1,5·h (livro)
    leitura: str = "livro"
    teta: float = 0.0             # graus, arctg(z/c) (TQS)


def calcular(variante: str, reacoes: tuple[float, float], e: float, ap: float, a: float, b: float, h: float,
             a_est: float, area_estaca: float, area_pilar: float, fck: float, fyk: float,
             rho: float = 0.03, leitura: str = "TQS", d: float | None = None,
             lados: tuple[float, float, float, float] | None = None) -> ResultadoFusco:
    """Bloco de duas estacas à distância `e` entre centros, pilar no meio. `reacoes`: as duas reações de cálculo
    (kN); `ap`: dimensão do pilar na direção das estacas para o ponto convencional; `a`, `b`: dimensões reais do pilar
    (para x); `a_est`: dimensão da estaca (diâmetro); `rho`: taxa da armadura do pilar (só o A).
    Leitura «TQS»: `d` (altura útil, m) e `lados` = (pilar na direção do tirante, pilar na outra, bloco na direção do
    tirante, bloco na outra), em m, para a área ampliada."""
    if variante not in ("A", "B"):
        raise ValueError(f"Fusco: variante {variante!r} (A ou B)")
    if leitura not in LEITURAS:
        raise ValueError(f"Fusco: leitura {leitura!r} ({', '.join(LEITURAS)})")
    nd = sum(reacoes)
    fcd = fck / GAMA_C * 1000.0
    fyd = fyk / GAMA_S / 10.0                                       # kN/cm²
    c = max(e / 2.0 - 0.25 * ap, 0.0)
    if leitura == "TQS":
        if d is None or lados is None:
            raise ValueError("Fusco (leitura do TQS): falta a altura útil d ou os lados do pilar e do bloco")
        if variante == "A":
            x = min(min(x_tqs_a(a, b, rho, fck, fyk, tg) for tg in TG_TETA1_TQS), X_MAX_H_TQS * h)
        else:
            x = min(x_tqs_b(a, b, nd, fck), X_MAX_H_TQS * h)
        z = d - x / 2.0
        if z <= 0:
            raise ValueError(f"Fusco {variante}: z = d − x/2 = {z:.3f} m ≤ 0")
        rs = max(reacoes) * c / z
        pp, pt, bp, bt = lados
        amp = min(pp + 2 * x, FATOR_L_TQS * bp) * min(pt + 2 * x, FATOR_L_TQS * bt)
        lim_est = 0.9 * min(fck, FCK_ESTACA_MAX_TQS) / GAMA_C * 1000.0
        teta = math.degrees(math.atan2(z, c)) if c > 0 else 90.0
        return ResultadoFusco(variante, x, h - d, z, (c, c), rs, rs / fyd,
                              GAMA_N_TQS * nd / amp if amp > 0 else math.inf, SIGMA_REDUZIDA * fcd,
                              max(reacoes) / area_estaca, lim_est,
                              nd / area_pilar if area_pilar > 0 else math.inf, 2 * 0.85 * fcd, C_MAX_H * h,
                              "TQS", teta)
    x = x_tabela(a, b, rho) if variante == "A" else x_tensao(a, b, nd, fck)
    dl = D_LINHA_ESTACA * a_est
    z = h - x - dl
    if z <= 0:
        raise ValueError(f"Fusco {variante}: z = h − x − d' = {z:.3f} m ≤ 0 (bloco baixo para o x do método)")
    rs = max(reacoes) * c / z
    return ResultadoFusco(variante, x, dl, z, (c, c), rs, rs / fyd,
                          nd / ((a + 4 * x) * (b + 4 * x)) if (a + 4 * x) * (b + 4 * x) > 0 else math.inf,
                          SIGMA_REDUZIDA * fcd, max(reacoes) / area_estaca, LIMITE_ESTACA * fcd,
                          nd / area_pilar if area_pilar > 0 else math.inf, 2 * 0.85 * fcd, C_MAX_H * h)
