"""Q.6a: armaduras complementares do bloco rígido (NBR 6118:2023, 22.7.4.1.2, 22.7.4.1.3 e 22.7.4.1.5). Sem Qt; kN, m.

- Distribuição (22.7.4.1.2): malha positiva em duas direções ortogonais (x e y do bloco), cada uma para 20 % do total
  das forças de tração nessa direção. Total na direção x = Σ T·|ux| dos tirantes inferiores tracionados (projeção da
  força no eixo); As,dist,x = 0,20·Tx/fyd (22.3.3).
- Suspensão (22.7.4.1.3): exigida se a distribuição prevista passar de 25 % dos esforços totais ou se o espaçamento
  entre estacas vizinhas passar de 3 vezes a altura do bloco. A norma não fixa a "parcela de carga a ser equilibrada":
  aqui só se aponta a exigência (D-241).
- Pressão de contato sob o pilar (21.2.1, pedida pela 22.7.3): σ máxima da flexão composta elástica da seção ≤
  fcd·√(Ac1/Ac0) ≤ 3,3·fcd. Ac1 é o pilar ampliado em torno do próprio centroide até tocar o contorno do bloco
  (fator k, Ac1/Ac0 = k²). Hipóteses conservadoras (D-241): a tensão não uniforme entra pela σ máxima (a norma pede
  reduzir o valor nesse caso); seção retangular com lados em proporção maior que 2 fica sem o aumento (√ = 1).
- Lateral e superior (22.7.4.1.5): obrigatórias com duas ou mais estacas numa única linha (estacas colineares).
  A quantidade não é fixada pela norma (D-241).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.fundacoes.blocos.bielas import GAMA_C, GAMA_S, ResultadoBT, _sigma_linear
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, area_centroide
from estructo.fundacoes.blocos.nos import distancia_ate_face

FRACAO_DISTRIBUICAO = 0.20          # 22.7.4.1.2
LIMITE_DISTRIBUICAO = 0.25          # 22.7.4.1.3
ESPACAMENTO_SOBRE_H = 3.0           # 22.7.4.1.3


@dataclass(frozen=True)
class ContatoPilar:
    pilar: str
    sigma_max: float                 # kPa
    fator: float                     # √(Ac1/Ac0), limitado a 3,3
    limite: float                    # kPa, fcd·fator
    taxa: float


@dataclass(frozen=True)
class Complementares:
    tracao_x: float                  # kN, total das trações dos tirantes inferiores projetadas em x
    tracao_y: float
    as_dist_x: float                 # m², malha de distribuição para a força na direção x
    as_dist_y: float
    espacamento_max: float           # m, maior distância entre estacas vizinhas
    suspensao_exigida: bool
    lateral_superior_exigida: bool
    contato: tuple[ContatoPilar, ...]
    avisos: tuple[str, ...]


def estacas_em_linha(bloco: Bloco, tol: float = 1e-6) -> bool:
    pts = np.array([(e.x, e.y) for e in bloco.estacas])
    if len(pts) < 2:
        return False
    if len(pts) == 2:
        return True
    c = pts - pts.mean(0)
    return np.linalg.svd(c, compute_uv=False)[-1] <= tol * (1.0 + np.abs(c).max())


def espacamento_maximo(bloco: Bloco) -> float:
    """Maior distância de uma estaca à vizinha mais próxima (espaçamento entre estacas vizinhas)."""
    pts = [(e.x, e.y) for e in bloco.estacas]
    if len(pts) < 2:
        return 0.0
    return max(min(math.dist(p, q) for q in pts if q is not p) for p in pts)


def fator_ampliacao(contorno_bloco, pilar_global) -> float:
    """Maior k tal que o pilar ampliado k vezes em torno do seu centroide fica dentro do bloco (bloco convexo)."""
    cx, cy, _ = _centroide(pilar_global)
    k = math.inf
    for x, y in pilar_global:
        v = (x - cx, y - cy)
        n = math.hypot(*v)
        if n < 1e-12:
            continue
        d = distancia_ate_face(contorno_bloco, (cx, cy), (v[0] / n, v[1] / n))
        k = min(k, d / n)
    return k


def _centroide(poli):
    a, sx, sy = area_centroide(poli)
    return sx, sy, a


def contato(bloco: Bloco, carga: Carregamento) -> tuple[ContatoPilar, ...]:
    """21.2.1 para cada pilar, com γ do carregamento já aplicado (combinação ELU)."""
    fcd = bloco.fck / GAMA_C * 1000.0
    pilares = {p.id: p for p in bloco.pilares}
    saida = []
    for pid, e in carga.esforcos.items():
        p = pilares[pid]
        poli = [(x - p.x, y - p.y) for x, y in p.contorno()]
        c0, c1, c2, *_ = _sigma_linear(poli, e.N, e.Mx, e.My)
        smax = max(c0 + c1 * x + c2 * y for x, y in poli)
        glob = [(p.x + x, p.y + y) for x, y in poli]
        k = fator_ampliacao(bloco.contorno, glob)
        xs, ys = [x for x, _ in poli], [y for _, y in poli]
        lados = sorted((max(xs) - min(xs), max(ys) - min(ys)))
        retangulo = len(poli) == 4 and abs(lados[0] * lados[1] - abs(area_centroide(poli)[0])) < 1e-9
        if retangulo and lados[1] > 2.0 * lados[0]:
            k = 1.0
        fator = min(max(k, 1.0), 3.3)
        saida.append(ContatoPilar(pid, smax, fator, fcd * fator, smax / (fcd * fator)))
    return tuple(saida)


def calcular(res: ResultadoBT, bloco: Bloco, fracao_distribuicao: float = FRACAO_DISTRIBUICAO,
             carga: Carregamento | None = None) -> Complementares:
    if fracao_distribuicao < FRACAO_DISTRIBUICAO:
        raise ValueError("a armadura de distribuição é de no mínimo 20 % das trações (22.7.4.1.2)")
    m = res.modelo
    tx = ty = 0.0
    for r in res.barras:
        if r.barra.tipo != "tirante" or r.forca <= 1e-9:
            continue
        a, b = np.array(m.nos[r.barra.i].xyz), np.array(m.nos[r.barra.j].xyz)
        u = (b - a) / np.linalg.norm(b - a)
        tx += r.forca * abs(u[0])
        ty += r.forca * abs(u[1])
    fyd = bloco.fyk / GAMA_S * 1000.0
    esp = espacamento_maximo(bloco)
    susp = fracao_distribuicao > LIMITE_DISTRIBUICAO or esp > ESPACAMENTO_SOBRE_H * bloco.altura
    linha = estacas_em_linha(bloco)
    avisos = []
    if susp:
        avisos.append("armadura de suspensão exigida (22.7.4.1.3): "
                      + (f"espaçamento entre estacas {esp:.2f} m > 3h = {3 * bloco.altura:.2f} m"
                         if esp > ESPACAMENTO_SOBRE_H * bloco.altura else "distribuição acima de 25 %")
                      + "; a parcela de carga não é fixada pela norma (D-241)")
    if linha:
        avisos.append("estacas numa única linha: armaduras laterais e superior obrigatórias (22.7.4.1.5); quantidade "
                      "a definir (D-241)")
    cont = contato(bloco, carga) if carga is not None else ()
    for c in cont:
        if c.taxa > 1.0 + 1e-9:
            avisos.append(f"pilar {c.pilar}: pressão de contato {c.sigma_max:.0f} kPa > {c.limite:.0f} kPa (21.2.1)")
    return Complementares(tx, ty, fracao_distribuicao * tx / fyd, fracao_distribuicao * ty / fyd, esp, susp, linha,
                          cont, tuple(avisos))
