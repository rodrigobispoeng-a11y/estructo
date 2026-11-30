"""Q.6a: armaduras complementares do bloco rígido (NBR 6118:2023, 22.7.4.1.2, 22.7.4.1.3 e 22.7.4.1.5). Sem Qt; kN, m.

- Distribuição (22.7.4.1.2): malha positiva em duas direções ortogonais (x e y do bloco), cada uma para 20 % do total
  das forças de tração nessa direção. Total na direção x = Σ T·|ux| dos tirantes inferiores tracionados (projeção da
  força no eixo); As,dist,x = 0,20·Tx/fyd (22.3.3).
- Suspensão (22.7.4.1.3): exigida se a distribuição prevista passar de 25 % dos esforços totais ou se o espaçamento
  entre estacas vizinhas passar de 3 vezes a altura do bloco. A norma não fixa a "parcela de carga a ser equilibrada":
  aqui só se aponta a exigência (D-241).
- Pressão de contato sob o pilar (21.2.1, pedida pela 22.7.3): σ máxima da flexão composta elástica da seção ≤
  fcd·√(Ac1/Ac0) ≤ 3,3·fcd. Ac1 é o pilar ampliado em torno do próprio centroide até tocar o contorno do bloco
  (fator k, Ac1/Ac0 = k²). Hipóteses (D-241): a tensão não uniforme entra pela σ máxima (a norma pede reduzir o valor
  nesse caso), com aviso quando a seção fica parcialmente tracionada; retângulo (em qualquer orientação) com lados em
  proporção maior que 2, pilar fora do bloco e bloco não convexo ficam sem o aumento (√ = 1); a sobreposição das Ac1 de
  pilares vizinhos não é considerada.
- Lateral e superior (22.7.4.1.5): obrigatórias com duas ou mais estacas numa única linha (estacas colineares).
  A quantidade não é fixada pela norma; por decisão do Eng. Rodrigo (D-241) segue Araújo (2012), em `pele.py`, que
  vale para as faces laterais e o topo de todo bloco (fissuração térmica de hidratação). Consumo de cimento padrão de
  400 kg/m³ (limite superior da faixa do artigo, maior ΔT) e wk = 0,2 mm, hipóteses conservadoras até virem dos
  critérios do edifício.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.fundacoes.blocos.bielas import GAMA_C, GAMA_S, ResultadoBT, _sigma_linear
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, area_centroide
from estructo.fundacoes.blocos import pele as pl
from estructo.fundacoes.blocos.nos import distancia_ate_face
from estructo.geometria.poligonos import FORA, ponto_no_poligono

FRACAO_DISTRIBUICAO = 0.20          # 22.7.4.1.2
LIMITE_DISTRIBUICAO = 0.25          # 22.7.4.1.3
ESPACAMENTO_SOBRE_H = 3.0           # 22.7.4.1.3
CONSUMO_CIMENTO = 400.0             # kg/m³, hipótese conservadora (D-241)
WK_PELE = 0.2                       # mm, hipótese conservadora (D-241)
PHI_PELE = 10.0                     # mm


@dataclass(frozen=True)
class ContatoPilar:
    pilar: str
    sigma_max: float                 # kPa
    fator: float                     # √(Ac1/Ac0), limitado a 3,3
    limite: float                    # kPa, fcd·fator
    taxa: float
    avisos: tuple[str, ...] = ()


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
    pele: pl.ArmaduraPele            # armadura das faces laterais e do topo, por metro de face (Araújo, 2012)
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


def convexo(poli) -> bool:
    sinais = set()
    n = len(poli)
    for k in range(n):
        (ax, ay), (bx, by), (cx, cy) = poli[k], poli[(k + 1) % n], poli[(k + 2) % n]
        z = (bx - ax) * (cy - by) - (by - ay) * (cx - bx)
        if abs(z) > 1e-12:
            sinais.add(z > 0)
    return len(sinais) <= 1


def lados_retangulo(poli) -> tuple[float, float] | None:
    """Lados (menor, maior) se o polígono é um retângulo em qualquer orientação, senão None."""
    if len(poli) != 4:
        return None
    v = [(poli[(k + 1) % 4][0] - poli[k][0], poli[(k + 1) % 4][1] - poli[k][1]) for k in range(4)]
    n = [math.hypot(*e) for e in v]
    if min(n) < 1e-12:
        return None
    for k in range(4):
        a, b = v[k], v[(k + 1) % 4]
        if abs(a[0] * b[0] + a[1] * b[1]) > 1e-9 * n[k] * n[(k + 1) % 4]:
            return None
    return tuple(sorted((n[0], n[1])))


def contato(bloco: Bloco, carga: Carregamento) -> tuple[ContatoPilar, ...]:
    """21.2.1 para cada pilar, com γ do carregamento já aplicado (combinação ELU)."""
    fcd = bloco.fck / GAMA_C * 1000.0
    pilares = {p.id: p for p in bloco.pilares}
    bloco_convexo = convexo(bloco.contorno)
    saida = []
    for pid, e in carga.esforcos.items():
        if pid not in pilares:
            raise ValueError(f"pilar {pid} do carregamento {carga.nome} não está no bloco {bloco.id}")
        p = pilares[pid]
        poli = [(x - p.x, y - p.y) for x, y in p.contorno()]
        c0, c1, c2, *_ = _sigma_linear(poli, e.N, e.Mx, e.My)
        sig = [c0 + c1 * x + c2 * y for x, y in poli]
        smax = max(sig)
        glob = [(p.x + x, p.y + y) for x, y in poli]
        avisos = []
        cx, cy, _ = _centroide(glob)
        if any(ponto_no_poligono(q, bloco.contorno) == FORA for q in glob + [(cx, cy)]):
            k = 1.0
            avisos.append(f"pilar {pid}: seção fora do contorno do bloco, pressão de contato sem aumento (21.2.1)")
        elif not bloco_convexo:
            k = 1.0
            avisos.append(f"pilar {pid}: bloco não convexo, pressão de contato sem aumento (hipótese conservadora, "
                          "D-241)")
        else:
            k = fator_ampliacao(bloco.contorno, glob)
        lados = lados_retangulo(poli)
        if lados is not None and lados[1] > 2.0 * lados[0]:
            k = 1.0
        if min(sig) < -1e-9:
            avisos.append(f"pilar {pid}: seção parcialmente tracionada; σ máxima da seção não fissurada pode ficar "
                          "abaixo da real (D-241)")
        fator = min(max(k, 1.0), 3.3)
        saida.append(ContatoPilar(pid, smax, fator, fcd * fator, smax / (fcd * fator), tuple(avisos)))
    return tuple(saida)


def calcular(res: ResultadoBT, bloco: Bloco, fracao_distribuicao: float = FRACAO_DISTRIBUICAO,
             carga: Carregamento | None = None, consumo_cimento: float = CONSUMO_CIMENTO,
             phi_pele: float = PHI_PELE, wk_pele: float = WK_PELE) -> Complementares:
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
                      + "; ".join(([f"espaçamento entre estacas {esp:.2f} m > 3h = {3 * bloco.altura:.2f} m"]
                                   if esp > ESPACAMENTO_SOBRE_H * bloco.altura else [])
                                  + (["distribuição acima de 25 %"]
                                     if fracao_distribuicao > LIMITE_DISTRIBUICAO else []))
                      + "; a parcela de carga não é fixada pela norma (D-241)")
    if linha:
        avisos.append("estacas numa única linha: armaduras laterais e superior obrigatórias (22.7.4.1.5), com a "
                      "armadura de pele de Araújo (2012) como quantidade (D-241)")
    pel = pele_do_bloco(bloco, consumo_cimento, phi_pele, wk_pele)
    avisos.extend(pel.avisos)
    cont = contato(bloco, carga) if carga is not None else ()
    for c in cont:
        avisos.extend(c.avisos)
        if c.taxa > 1.0 + 1e-9:
            avisos.append(f"pilar {c.pilar}: pressão de contato {c.sigma_max:.0f} kPa > {c.limite:.0f} kPa (21.2.1)")
    return Complementares(tx, ty, fracao_distribuicao * tx / fyd, fracao_distribuicao * ty / fyd, esp, susp, linha,
                          cont, pel, tuple(avisos))


def pele_do_bloco(bloco: Bloco, consumo_cimento: float = CONSUMO_CIMENTO, phi_pele: float = PHI_PELE,
                  wk_pele: float = WK_PELE) -> pl.ArmaduraPele:
    """A pele das faces (Araújo, 2012) só pela geometria e pelo concreto: não depende da treliça (Q.6g usa sem ela)."""
    return pl.calcular(area_centroide(bloco.contorno)[0], bloco.altura, bloco.fck, consumo_cimento,
                       bloco.fyk / GAMA_S * 1000.0, phi_pele, bloco.cobrimento, wk_pele)
