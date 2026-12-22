"""D-2444 (22/12/2026, EST-OP-TRANS-16): armadura principal dos blocos de 7 a 24 estacas pelo «Método CEB-FIP» do TQS
(BLOCO.LST; critério «Método de cálculo p/ blocos de 7 a 24 estacas: CEB/FIP»). Sem Qt; kN, m, cm².

Leitura do BLOCO.LST (V26.8.42) dos B2, B5, B6 e B7 (9 estacas ø40 a 120 cm, 310 × 310 × 140, pilar centrado):

- seção S1 a 0,15·a da face do pilar, para dentro (a = lado do pilar na direção; CEB-FIP, Bulletin 73, Ap. 4, 3.1), na
  largura TODA do bloco: XS1 = 0,35·a do eixo do pilar;
- Md = γn · Σ Rd,i·(x_i − S1) das estacas além da seção, com a reação real de cada uma (bloco rígido) COM o peso
  próprio e sem descontar o peso da parte em balanço;
- d = mín(h − estaca no bloco − cobrimento − φ/2; 1,5·lc), lc = da face do pilar ao eixo da estaca mais afastada;
- As = mult · máx(flexão simples na largura b (NBR 6118:2023, 17.2.2); 0,15 %·b·h (17.3.5.2.1)), mult = 1,25;
- bloco «Quadrado» (lados que diferem até 9 cm): x e y iguais, pela maior;
- o valor listado é o TOTAL da direção («24 {25.0 C/ 5.7(c)» = 8 barras em 40 cm sobre cada uma das 3 linhas de
  estacas), repartido por igual entre as linhas.

Conferência (tf, B2 em y): (785,92 + 33,6)/9 = 91,06 por estaca; Σ = 3·91,06 + 31,29/(6·1,2)·3 = 286,2; braço 1,20 −
0,14 = 1,06; Md = 1,2·1,4·286,2·1,06 = 509,7 (TQS 509,7). Em x, d = 1,5·62,5 = 93,75: As = 1,25·93,45 = 116,8 (116,8).

Mesmo domínio do MBT (`mbt_tqs`): um pilar centrado nas estacas, verticais e em grade completa; fora dele, a treliça.
"""
from __future__ import annotations

from dataclasses import replace

from estructo.fundacoes.blocos import mbt_tqs as mb
from estructo.fundacoes.blocos.ceb70 import FRACAO_S1, LIMITE_D
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento

ESTACAS_CEB = (7, 24)
RHO_MIN = 0.0015              # NBR 6118:2023, 17.3.5.2.1 (o «0.15» do INB do TQS), sobre b·h
LADOS = (("x", 1.0), ("x", -1.0), ("y", 1.0), ("y", -1.0))


def aplica(bloco: Bloco) -> bool:
    return mb.grade_com_pilar_centrado(bloco, ESTACAS_CEB)


def altura_util(bloco: Bloco, phi: float) -> float:
    """d (m) sem o limite de 1,5·lc: a barra fica acima da cabeça da estaca mais o cobrimento (TQS: 140 − 5 − 3 −
    1,25 = 130,75 cm)."""
    return bloco.altura - bloco.embutimento - bloco.cobrimento - phi / 2


def as_total(bloco: Bloco, carga: Carregamento, gama_n: float, phi: float) -> dict[str, float]:
    """{"x": cm², "y": cm²} de flexão na largura toda de uma combinação ELU, sem a mínima e sem o multiplicador."""
    from estructo.fundacoes.blocos.reacoes import rigido_6gl
    from estructo.vigas import flexao as fx
    r = {k.id: k.normal for k in rigido_6gl(bloco, carga).estacas}
    contorno = bloco.pilares[0].contorno()
    d0 = altura_util(bloco, phi)
    saida = {"x": 0.0, "y": 0.0}
    for direcao, sinal in LADOS:
        i = 0 if direcao == "x" else 1
        proj = [sinal * q[i] for q in contorno]
        face, lado = max(proj), max(proj) - min(proj)
        s1 = face - FRACAO_S1 * lado
        s = [(sinal * (e.x, e.y)[i], r[e.id]) for e in bloco.estacas]
        md = gama_n * sum(rd * (x - s1) for x, rd in s if x > s1 + 1e-9)
        lc = max(x for x, _r in s) - face
        d = min(d0, LIMITE_D * lc) if lc > 0 else d0
        if md <= 1e-9 or d <= 0:
            continue
        f = fx.dimensionar_md(_largura(bloco, direcao), bloco.altura, bloco.altura - d, bloco.fck, md, bloco.fyk)
        saida[direcao] = max(saida[direcao], f.as_calc + f.as_comp)
    return saida


def _largura(bloco: Bloco, direcao: str) -> float:
    """b (m) da seção que as barras da direção atravessam: o lado perpendicular do retângulo envolvente."""
    v = [q[1 if direcao == "x" else 0] for q in bloco.contorno]
    return max(v) - min(v)


def aplicar(bloco: Bloco, nec, combinacoes, gama_n: float, phi: float, mult: float, tolerancia: float):
    """`Necessidades` com as faixas da direção pelo CEB-FIP do TQS (envoltória das ELU), ou None se não se aplica."""
    from estructo.fundacoes.blocos.armacao import Faixa
    from estructo.fundacoes.blocos.cargas import ELU
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    elus = [c.carregamento for c in combinacoes if c.finalidade == ELU]
    if not elus or not aplica(bloco) or altura_util(bloco, phi) <= 0:
        return None
    total = {"x": 0.0, "y": 0.0}
    try:
        for c in elus:
            for k, a in as_total(bloco, c, gama_n, phi).items():
                total[k] = max(total[k], a)
    except ForaDoDominio:
        return None
    for k in total:
        total[k] = mult * max(total[k], 1e4 * RHO_MIN * _largura(bloco, k) * bloco.altura)
    quadrado = tolerancia >= 0 and mb.quadrado(bloco, tolerancia)
    if quadrado:
        total = dict.fromkeys(total, max(total.values()))
    linhas = {"x": sorted({round(e.y, 6) for e in bloco.estacas}), "y": sorted({round(e.x, 6) for e in bloco.estacas})}
    fx = tuple(Faixa(k, p, total[k] / len(linhas[k])) for k in ("x", "y") for p in linhas[k])
    dist = (max(nec.as_dist_x, nec.as_dist_y),) * 2 if quadrado else (nec.as_dist_x, nec.as_dist_y)
    return replace(nec, faixas=fx, as_dist_x=dist[0], as_dist_y=dist[1], avisos=tuple(nec.avisos) + (
        "armadura principal pelo CEB-FIP como o TQS (7 a 24 estacas): flexão na seção S1 na largura toda, As mínima de "
        f"0,15 % e multiplicador {mult:g}, repartida por igual nas linhas de estacas (D-2444)".replace(".", ","),))
