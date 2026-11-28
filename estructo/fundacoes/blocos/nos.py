"""Q.5f: verificação dos nós da treliça B3 e ancoragem das barras de aço (NBR 6118:2023, 22.3.2, 22.7.4.1.1, 9.4).
Sem Qt; kN, m, kPa (φ em mm, como na norma).

Classe de cada nó pelo número de barras de aço tracionadas que nele se ancoram (22.3.2): nenhuma → CCC (fcd1),
uma → CCT (fcd3), duas ou mais → CTT (fcd2). Critério decidido na D-240 (Eng. Rodrigo, 12/11/2026): o nó da estaca com dois tirantes (bloco
de 4 estacas, por exemplo) é CTT; parte da literatura o trata como CCT.
Tensão do nó: a maior entre a tensão de contato (força vertical externa do nó sobre a área da sub-região do pilar ou da
estaca) e as tensões das bielas na extremidade do nó (V/(A·sen²θ), repartida pela componente vertical, Blévot; ver
`bielas._tensoes_biela`). Nós de arranque e de suspensão não têm área própria: ficam sem tensão (a ancoragem cobre).

Ancoragem (9.4.2.5, com ℓb de 9.4.2.4 em `estructo.concreto.ancoragem`):
- tirante inferior na estaca: ancorado a partir da face interna da estaca (22.7.4.1.1); comprimento disponível = raio
  da estaca + distância do eixo da estaca à face do bloco na direção do tirante − cobrimento;
- arranque do pilar: da face superior do bloco até a cota do tirante, h − d' (hipótese conservadora); com o arranque
  vindo do pilar (Q.5d3), φ e aço da barra e As,calc/As,ef = força da treliça / (As da barra · fyd), limitado a 1;
- suspensão da estaca tracionada: a própria armadura da estaca, da cabeça da estaca até a face superior do bloco,
  menos o cobrimento, com gancho no topo, α = 0,7 (D-696, Eng. Rodrigo, 28/11/2026);
- tirante superior (Q.9c1, D-668): em cada ponta, do nó até a face do bloco na direção do tirante, menos o cobrimento;
  a ponta da malha superior conta como gancho, α = 0,7 (decisão do Eng. Rodrigo, 27/11/2026), quando o detalhe tem a
  ponta de 90° com reta ≥ 8φ e cobrimento ≥ 3φ (9.4.2.3, 9.4.2.5); antes do detalhe, α = 1; aderência pela posição da barra no bloco,
  h − c − φ/2 acima do fundo (9.3.1: boa só com h < 60 cm e a barra até 30 cm do fundo, ou h ≥ 60 cm e a barra a 30 cm
  ou mais abaixo do topo; senão má, η2 = 0,7).
As,calc/As,ef e α entram como parâmetros (α = 1,0 sem gancho; a barra da 22.7.4.1.1 termina em gancho, mas o α = 0,7
exige cobrimento ≥ 3φ no plano normal ao gancho, que o detalhamento do Q.9 confirma).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.concreto import ancoragem as an
from estructo.fundacoes.blocos.bielas import ACO, ResultadoBT, limites_nos
from estructo.fundacoes.blocos.contrato import Bloco
from estructo.unidades import mm_para_m

TOL = 1e-6


@dataclass(frozen=True)
class VerificacaoNo:
    id: str
    tipo: str                        # tipo do nó no modelo (pilar, estaca, arranque, suspensao)
    classe: str                      # CCC, CCT ou CTT
    sigma: float | None              # kPa
    limite: float                    # kPa
    taxa: float | None               # sigma/limite

    @property
    def atende(self) -> bool:
        return self.taxa is None or self.taxa <= 1.0 + 1e-9


@dataclass(frozen=True)
class VerificacaoAncoragem:
    barra: str                       # "tirante E1–E2"
    no: str                          # nó onde a barra é ancorada
    forca: float                     # kN
    phi_mm: float
    lb_nec: float                    # m
    lb_disp: float                   # m

    @property
    def taxa(self) -> float:
        return self.lb_nec / self.lb_disp if self.lb_disp > 0 else math.inf

    @property
    def atende(self) -> bool:
        return self.taxa <= 1.0 + 1e-9


@dataclass(frozen=True)
class ResultadoNos:
    nos: tuple[VerificacaoNo, ...]
    ancoragens: tuple[VerificacaoAncoragem, ...]
    avisos: tuple[str, ...]

    def no(self, id_: str) -> VerificacaoNo:
        return next(n for n in self.nos if n.id == id_)


def classes(res: ResultadoBT) -> dict[int, str]:
    """Índice do nó → classe (22.3.2), pelo número de barras de aço tracionadas ligadas a ele."""
    n_ties = {k: 0 for k in range(len(res.modelo.nos))}
    for r in res.barras:
        if r.barra.tipo in ACO and r.forca > TOL:
            n_ties[r.barra.i] += 1
            n_ties[r.barra.j] += 1
    return {k: "CCC" if n == 0 else "CCT" if n == 1 else "CTT" for k, n in n_ties.items()}


def distancia_ate_face(contorno, p, u) -> float:
    """Distância de p (dentro do polígono) até o contorno, andando na direção u (2D)."""
    px, py = p
    ux, uy = u
    melhor = math.inf
    n = len(contorno)
    for k in range(n):
        ax, ay = contorno[k]
        bx, by = contorno[(k + 1) % n]
        ex, ey = bx - ax, by - ay
        den = ux * ey - uy * ex
        if abs(den) < 1e-12:
            continue
        t = ((ax - px) * ey - (ay - py) * ex) / den          # ao longo de u
        s = ((ax - px) * uy - (ay - py) * ux) / den          # ao longo do lado
        if t > 1e-12 and -1e-12 <= s <= 1 + 1e-12:
            melhor = min(melhor, t)
    return melhor


def boa_aderencia(h: float, z: float) -> bool:
    """Barra horizontal a z (m) do fundo de uma peça de altura h (m) em boa aderência (NBR 6118:2023, 9.3.1 b)."""
    return z <= 0.30 + 1e-9 if h < 0.60 - 1e-9 else h - z >= 0.30 - 1e-9


def verificar(res: ResultadoBT, bloco: Bloco, phi_tirante: float = 20.0, phi_arranque: float = 20.0,
              phi_estaca: float = 16.0, as_calc_sobre_as_ef: float = 1.0, alfa: float = 1.0,
              aco: str = "CA-50", phi_superior: float | None = None,
              superior_calc_sobre_ef: float = 1.0, gancho_superior: bool = False) -> ResultadoNos:
    m = res.modelo
    lim = limites_nos(bloco.fck)
    cls = classes(res)
    sig: dict[int, float] = {}
    for r in res.barras:                                     # tensões das bielas nas extremidades
        if r.barra.tipo != "biela" or r.forca >= -TOL:
            continue
        i, j = r.barra.i, r.barra.j
        topo, base = (i, j) if m.nos[i].xyz[2] > m.nos[j].xyz[2] else (j, i)
        for k, s in ((topo, r.sigma_topo), (base, r.sigma_base)):
            if s is not None:
                sig[k] = max(sig.get(k, 0.0), s)
    saida_nos = []
    for k, no in enumerate(m.nos):
        s = sig.get(k)
        if no.area > 0 and abs(no.forca[2]) > TOL and no.tipo in ("pilar", "estaca"):
            contato = abs(no.forca[2]) / no.area             # pressão de contato sob o pilar ou sobre a estaca
            if (no.tipo == "pilar" and no.forca[2] < 0) or (no.tipo == "estaca" and no.forca[2] > 0):
                s = max(s or 0.0, contato)
        L = lim[cls[k]]
        saida_nos.append(VerificacaoNo(no.id, no.tipo, cls[k], s, L, None if s is None else s / L))
    estacas = {e.id: e for e in bloco.estacas}
    ancs, avisos = [], []
    lb = lambda phi: mm_para_m(an.lb_nec(bloco.fck, phi, as_calc_sobre_as_ef, alfa, aco))
    ma_aderencia = False
    for r in res.barras:
        if r.barra.tipo not in ACO or r.forca <= TOL:
            continue
        a, b = m.nos[r.barra.i], m.nos[r.barra.j]
        nome = f"{r.barra.tipo} {a.id}–{b.id}"
        if r.barra.tipo == "tirante" and a.tipo == "arranque" and b.tipo == "arranque":
            # Q.9c4: tirante entre as bases dos arranques (sob o pilar, na cota do tirante): levado pela armadura de
            # baixo, que segue reta do nó até a face no sentido oposto ao outro nó (como o tirante superior, Q.9c1);
            # disponível = distância até a face − cobrimento; φ do tirante, boa aderência (9.3.1 b: fundo do bloco)
            for no, outro in ((a, b), (b, a)):
                v = np.array(no.xyz[:2]) - np.array(outro.xyz[:2])
                if np.linalg.norm(v) < 1e-9:
                    continue
                d = distancia_ate_face(bloco.contorno, no.xyz[:2], v / np.linalg.norm(v))
                disp = max(0.0, d - bloco.cobrimento) if math.isfinite(d) else 0.0
                ancs.append(VerificacaoAncoragem(nome, no.id, r.forca, phi_tirante, lb(phi_tirante), disp))
        elif r.barra.tipo == "tirante":
            for no, outro in ((a, b), (b, a)):
                if no.tipo != "estaca":
                    continue
                v = np.array(no.xyz[:2]) - np.array(outro.xyz[:2])
                if np.linalg.norm(v) < 1e-9:
                    continue
                u = v / np.linalg.norm(v)
                est = estacas[no.dono]
                d = distancia_ate_face(bloco.contorno, no.xyz[:2], u)
                if not math.isfinite(d):                      # estaca fora do contorno: sem comprimento disponível
                    avisos.append(f"{nome}: a direção do tirante em {no.id} não encontra a face do bloco")
                    d = 0.0
                disp = est.alcance(-u) + d - bloco.cobrimento           # Q.5d2: da borda interna da seção (lado de −u)
                ancs.append(VerificacaoAncoragem(nome, no.id, r.forca, phi_tirante, lb(phi_tirante), disp))
        elif r.barra.tipo == "arranque":
            disp = bloco.altura - m.d_linha
            topo = a if a.tipo == "pilar" else b
            if topo.bitola > 0:                              # barra do pilar (Q.5d3): φ, aço e As,calc/As,ef dela
                aco_b = next((k for k, v in an.FYK.items() if abs(v - topo.fyk) < 1e-6), None)
                if aco_b is None:
                    raise ValueError(f"arranque {topo.id}: fyk = {topo.fyk} MPa sem η1 na tabela 8.2")
                as_ef = math.pi * mm_para_m(topo.bitola) ** 2 / 4
                razao = min(1.0, r.forca / (as_ef * topo.fyk * 1000.0 / an.GAMA_S))   # 9.4.2.5
                lbn = mm_para_m(an.lb_nec(bloco.fck, topo.bitola, razao, alfa, aco_b))
                ancs.append(VerificacaoAncoragem(nome, topo.id, r.forca, topo.bitola, lbn, disp))
            else:
                ancs.append(VerificacaoAncoragem(nome, topo.id, r.forca, phi_arranque, lb(phi_arranque), disp))
        elif r.barra.tipo == "superior":
            phi_s = phi_tirante if phi_superior is None else phi_superior
            boa = boa_aderencia(bloco.altura, bloco.altura - bloco.cobrimento - mm_para_m(phi_s) / 2)
            ma_aderencia = ma_aderencia or not boa
            # D-668 (Eng. Rodrigo, 27/11/2026): a ponta da malha superior conta como gancho, α = 0,7 (9.4.2.5), quando o
            # detalhe confirma a ponta de 90° (`gancho_superior`); sem ela, α = 1
            alfa_s = 0.7 if gancho_superior else 1.0
            lbn = mm_para_m(an.lb_nec(bloco.fck, phi_s, superior_calc_sobre_ef, alfa_s, aco, boa_aderencia=boa))
            for no, outro in ((a, b), (b, a)):
                v = np.array(no.xyz[:2]) - np.array(outro.xyz[:2])
                if np.linalg.norm(v) < 1e-9:
                    continue
                d = distancia_ate_face(bloco.contorno, no.xyz[:2], v / np.linalg.norm(v))
                disp = max(0.0, d - bloco.cobrimento) if math.isfinite(d) else 0.0
                ancs.append(VerificacaoAncoragem(nome, no.id, r.forca, phi_s, lbn, disp))
        elif r.barra.tipo == "suspensao":
            no = a if a.tipo == "estaca" else b
            disp = bloco.altura - bloco.z_cabeca - bloco.cobrimento
            # D-696 (Eng. Rodrigo, 28/11/2026: «só a espera da estaca»): a armadura da estaca sobe até o topo com
            # gancho, α = 0,7 (9.4.2.5); barra vertical, boa aderência (9.3.1 a)
            lbs = mm_para_m(an.lb_nec(bloco.fck, phi_estaca, as_calc_sobre_as_ef, 0.7, aco))
            ancs.append(VerificacaoAncoragem(nome, no.id, r.forca, phi_estaca, lbs, disp))
    for n in saida_nos:
        if not n.atende:
            avisos.append(f"nó {n.id} ({n.classe}): σ = {n.sigma:.0f} kPa > {n.limite:.0f} kPa (22.3.2)")
    for c in ancs:
        if not c.atende:
            avisos.append(f"{c.barra} em {c.no}: ℓb,nec = {c.lb_nec:.3f} m > disponível {c.lb_disp:.3f} m (9.4.2.5)")
    if ma_aderencia:
        avisos.append("tirante superior em zona de má aderência (NBR 6118, 9.3.1), η2 = 0,7; ancoragem do nó à face "
                      + ("com a ponta da malha superior como gancho, α = 0,7 (D-668)" if gancho_superior
                         else "sem gancho, α = 1, até o detalhe confirmar a ponta (D-668)"))
    if any(n.classe == "CTT" and n.tipo == "estaca" for n in saida_nos):
        avisos.append("nó de estaca com dois ou mais tirantes tratado como CTT (fcd2), critério do projeto (D-240)")
    if any(r.barra.tipo == "arranque" and m.nos[r.barra.i].bitola == m.nos[r.barra.j].bitola == 0
           for r in res.barras):
        avisos.append("arranque: φ e força provisórios até o dimensionamento do pilar (D-204, Q.5d3)")
    return ResultadoNos(tuple(saida_nos), tuple(ancs), tuple(avisos))
