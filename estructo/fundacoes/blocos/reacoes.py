"""Q.3a e Q.3b: reações nas estacas de bloco rígido (proposta, seção 2; ADR-0010). Sem Qt; kN, m.

Ponto de redução O: centroide das cabeças das estacas, no plano das cabeças (z = embutimento). Os esforços de cada
pilar (contrato, convenção no cabeçalho de `contrato.py`) e o peso próprio são levados a O como força F e momento M:

    M_O = Σ [ M_pilar + (P − O) × F_pilar ],  F_pilar = (Vx, Vy, −N),  P = (x_p, y_p, h)

(estática dos corpos rígidos; o braço vertical h − z_cabeca é a "transferência de Fx e Fy às cabeças" do
Nokkentved do FundaCalc).

R1 — Nokkentved (bloco rígido, estacas verticais iguais e articuladas, só força axial):
    R_i = N/n + b·u_i + c·v_i,  [Σu² Σuv; Σuv Σv²]·[b; c] = [Mu; Mv],  Mu = M_Oy,  Mv = −M_Ox
(Nokkentved; forma geral para eixos não principais como em FundaCalc `blocos/nokkentved.py` 2.0.0; Velloso & Lopes,
*Fundações*, v. 2, estaqueamentos). Mu > 0 comprime o lado +x. Blocos de 1 e 2 estacas e estacas alinhadas: só o
momento que o estaqueamento absorve; o resto sai como "não absorvido" (travamento, D-210).

R2 — bloco rígido de 6 GL (método de Schiel generalizado; Schiel, F., *Estática dos estaqueamentos*, EESC-USP,
1957; Velloso & Lopes, v. 2): deslocamento do bloco U = (u, θ) em O; cabeça da estaca i em p_i (relativo a O) anda
δ_i = u + θ × p_i. Com o eixo d_i da estaca (cabeça → solo), a compressão é C_i = k_i·(δ_i·d_i) = k_i·a_iᵀU com
a_i = [d_i; p_i × d_i]; molas transversais na cabeça, se houver, entram do mesmo jeito com os vetores t_1, t_2
normais a d_i. Equilíbrio do bloco: (Σ k_i a_i a_iᵀ)·U = [F; M_O]. Direções sem rigidez (estacas verticais sem mola
transversal não resistem a força horizontal nem a torção; 1 e 2 estacas não resistem a certos momentos) não são
inventadas: a solução usa a pseudoinversa e a parcela da carga sem rigidez sai como "não absorvida", com aviso.

R2 sem tração (Q.3b2a): estacas que não resistem à tração saem do sistema (rigidez axial nula), uma por passo (a
mais tracionada), e voltam, uma por passo, se o deslocamento do bloco as comprimir; repete-se até o conjunto ativo não
mudar (método do conjunto ativo). A estaca desligada fica com reação axial nula; a mola transversal, se houver,
continua (a estaca segue embutida no bloco e no solo, D-243, decidida em 13/11/2026). Se ao desligar estacas o sistema perde rigidez
que tinha com todas (mecanismo), a resultante saiu do contorno das estacas comprimidas: tombamento, recusado com
`ForaDoDominio` e a explicação, em vez de jogar a carga na parcela não absorvida.

R2 com cabeça engastada (Q.3b2): em cada direção t normal ao eixo, a cabeça tem a rigidez 2×2 do contrato
[H; M] = [kt, k_acop; k_acop, k_rot]·[δt; φs], com δt = a_tᵀU, φs = r_sᵀU, a_t = [t; p × t], r_s = [0; s] e
s = t × d (giro que desloca para −t o eixo abaixo da cabeça). No equilíbrio do bloco entram kt·a_t·a_tᵀ
+ k_acop·(a_t·r_sᵀ + r_s·a_tᵀ) + k_rot·r_s·r_sᵀ (mesma montagem das molas, agora com o grau de liberdade de rotação da cabeça). A estaca recebe a
força H·t e o momento M·s; a matriz 2×2 tem de ser positiva (kt·k_rot ≥ k_acop²). Estaca desligada por tração
mantém a rigidez transversal e à rotação (D-243).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, fator_do_peso, peso_proprio

TOL = 1e-9


class ForaDoDominio(ValueError):
    """O método não vale para esta geometria; a mensagem diz por quê."""


@dataclass(frozen=True)
class ReacaoEstaca:
    id: str
    normal: float                                # kN, compressão > 0 (força que o bloco aplica na estaca, axial)
    transversal: tuple[float, float, float] = (0.0, 0.0, 0.0)   # kN, força do bloco na estaca, normal ao eixo
    momento: tuple[float, float, float] = (0.0, 0.0, 0.0)       # kN·m, momento do bloco na cabeça engastada (Q.3b2)
    parcelas: dict = field(default_factory=dict)  # R1: {"N/n", "Mu", "Mv"} em kN, para o "Por quê?"


@dataclass(frozen=True)
class ResultadoReacoes:
    metodo: str
    carregamento: str
    origem: tuple[float, float, float]           # O
    forca: tuple[float, float, float]            # F em O (kN), ações no bloco
    momento: tuple[float, float, float]          # M_O (kN·m)
    estacas: tuple[ReacaoEstaca, ...]
    nao_absorvido_forca: tuple[float, float, float] = (0.0, 0.0, 0.0)
    nao_absorvido_momento: tuple[float, float, float] = (0.0, 0.0, 0.0)
    avisos: tuple[str, ...] = ()
    deslocamento: tuple[float, ...] | None = None   # R2: (ux, uy, uz, θx, θy, θz) em O, com as molas em kN/m

    def reacao(self, id_estaca: str) -> ReacaoEstaca:
        return next(r for r in self.estacas if r.id == id_estaca)


# ------------------------------------------------------------------------------------------------- redução a O
def origem(bloco: Bloco) -> tuple[float, float, float]:
    n = len(bloco.estacas)
    return (sum(e.x for e in bloco.estacas) / n, sum(e.y for e in bloco.estacas) / n, bloco.z_cabeca)


def resultantes(bloco: Bloco, carga: Carregamento) -> tuple[np.ndarray, np.ndarray, tuple[float, float, float]]:
    """(F, M_O, O) das ações no bloco (pilares e peso próprio), pela estática dos corpos rígidos."""
    O = np.array(origem(bloco))
    F = np.zeros(3)
    M = np.zeros(3)
    pilares = {p.id: p for p in bloco.pilares}
    for pid, e in carga.esforcos.items():
        if pid not in pilares:
            raise ValueError(f"{bloco.id}: esforços para o pilar {pid}, que não está no bloco")
        p = pilares[pid]
        f = np.array([e.Vx, e.Vy, -e.N])
        r = np.array([p.x, p.y, bloco.altura]) - O
        F += f
        M += np.array([e.Mx, e.My, e.T]) + np.cross(r, f)
    if carga.com_peso_proprio:
        w, cx, cy = peso_proprio(bloco)
        f = np.array([0.0, 0.0, -w * fator_do_peso(bloco, carga)])
        r = np.array([cx, cy, bloco.altura / 2]) - O
        F += f
        M += np.cross(r, f)
    return F, M, tuple(O)


def _limpo(v) -> tuple[float, ...]:
    escala = max(1.0, float(np.max(np.abs(v)))) if len(v) else 1.0
    return tuple(0.0 if abs(x) < 1e-9 * escala else float(x) for x in v)


# ------------------------------------------------------------------------------------------------- R1 Nokkentved
def nokkentved(bloco: Bloco, carga: Carregamento) -> ResultadoReacoes:
    """R1. Recusa estaca inclinada e estacas de diâmetro ou rigidez diferentes (fora das hipóteses do método)."""
    est = bloco.estacas
    if any(e.rigidez_rotacao > 0 for e in est):
        raise ForaDoDominio("Nokkentved supõe estacas articuladas; há cabeça engastada (use o bloco rígido de 6 GL)")
    if any(abs(e.inclinacao) > 1e-9 for e in est):
        raise ForaDoDominio("Nokkentved supõe estacas verticais; há estaca inclinada (use o bloco rígido de 6 GL)")
    if len({(round(e.diametro, 6), e.secao) for e in est}) > 1 or len({e.k_axial() for e in est}) > 1:
        raise ForaDoDominio("Nokkentved supõe estacas iguais; há diâmetros ou rigidezes diferentes "
                            "(use o bloco rígido de 6 GL)")
    F, M, O = resultantes(bloco, carga)
    n = len(est)
    u = [e.x - O[0] for e in est]
    v = [e.y - O[1] for e in est]
    suu, svv, suv = sum(a * a for a in u), sum(b * b for b in v), sum(a * b for a, b in zip(u, v))
    N = -F[2]
    Mu, Mv = M[1], -M[0]
    avisos = []
    escala = max(suu + svv, TOL)
    if suu + svv < TOL:                                         # uma estaca (ou todas no mesmo ponto)
        b = c = 0.0
        Mu_abs = Mv_abs = 0.0
    elif suu * svv - suv ** 2 < TOL * escala ** 2:              # estacas alinhadas
        ang = 0.5 * math.atan2(2 * suv, suu - svv)
        dx, dy = math.cos(ang), math.sin(ang)
        md = Mu * dx + Mv * dy
        b, c = md * dx / (suu + svv), md * dy / (suu + svv)
        Mu_abs, Mv_abs = md * dx, md * dy
    else:
        det = suu * svv - suv ** 2
        b, c = (Mu * svv - Mv * suv) / det, (Mv * suu - Mu * suv) / det
        Mu_abs, Mv_abs = Mu, Mv
    reacoes = []
    for e, ui, vi in zip(est, u, v):
        reacoes.append(ReacaoEstaca(e.id, N / n + b * ui + c * vi,
                                    parcelas={"N/n": N / n, "Mu": b * ui, "Mv": c * vi} if abs(suv) < TOL * escala else
                                    {"N/n": N / n, "M": b * ui + c * vi}))
    # o que o estaqueamento não absorve: momento fora do plano das estacas, forças horizontais e torção
    m_res = np.array([-(Mv - Mv_abs), Mu - Mu_abs, M[2]])
    f_res = np.array([F[0], F[1], 0.0])
    if np.linalg.norm(m_res[:2]) > 1e-9:
        avisos.append("momento não absorvido pelas estacas (bloco de 1 ou 2 estacas, ou estacas alinhadas): "
                      "prever travamento (vigas de travamento ou de equilíbrio, D-210)")
    if np.linalg.norm(f_res) > 1e-9 or abs(M[2]) > 1e-9:
        avisos.append("forças horizontais e torção não entram no Nokkentved (só a transferência ao plano das "
                      "cabeças); ver o bloco rígido de 6 GL com rigidez transversal")
    return ResultadoReacoes("R1 Nokkentved", carga.nome, O, _limpo(F), _limpo(M), tuple(reacoes),
                            _limpo(f_res), _limpo(m_res), tuple(avisos))


# ------------------------------------------------------------------------------------------------- R2 Schiel 6 GL
def _normais(d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Dois vetores unitários normais ao eixo d (base ortonormal à direita)."""
    ref = np.array([0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    t1 = np.cross(ref, d)
    t1 /= np.linalg.norm(t1)
    return t1, np.cross(d, t1)


def rigidezes(bloco: Bloco) -> tuple[list[float], list[str]]:
    """Rigidez axial de cada estaca (D-207). Todas informadas (ou E·A/L): usa as informadas. Nenhuma: proporcional à
    área (mesmo E e mesmo comprimento), com aviso. Parte informada e parte não: erro (não se inventa rigidez)."""
    ks = [e.k_axial() for e in bloco.estacas]
    if all(k is not None for k in ks):
        if any(k <= 0 for k in ks):
            raise ValueError(f"{bloco.id}: rigidez axial deve ser positiva")
        return ks, []
    if all(k is None for k in ks):
        com_mola = [e.id for e in bloco.estacas if e.rigidez_transversal > 0 or e.rigidez_rotacao > 0]
        if com_mola:      # a área (m²) não se compara com uma mola em kN/m: não se inventa a proporção
            raise ValueError(f"{bloco.id}: mola transversal nas estacas {', '.join(com_mola)} exige rigidez axial "
                             "informada (kN/m ou E e comprimento) em todas as estacas")
        avisos = []
        if len({round(e.area, 9) for e in bloco.estacas}) > 1:
            avisos.append("rigidez axial relativa pela área da estaca (mesmo módulo e mesmo comprimento; D-207)")
        return [e.area for e in bloco.estacas], avisos
    faltam = [e.id for e, k in zip(bloco.estacas, ks) if k is None]
    raise ValueError(f"{bloco.id}: rigidez axial informada só em parte das estacas (faltam {', '.join(faltam)})")


def rigido_6gl(bloco: Bloco, carga: Carregamento, sem_tracao: frozenset[str] | set[str] = frozenset()
               ) -> ResultadoReacoes:
    """R2. Estacas verticais ou inclinadas, rigidez axial própria e mola transversal opcional na cabeça.
    `sem_tracao`: ids das estacas que não resistem à tração (iteração do conjunto ativo, ver o cabeçalho)."""
    desligadas: set[str] = set()
    vistos: set[frozenset] = set()
    posto_total = None
    for _ in range(8 * len(bloco.estacas) + 8):
        res, encurtamento, posto = _rigido_6gl(bloco, carga, desligadas)
        if posto_total is None:
            posto_total = posto
        elif posto < posto_total:
            raise ForaDoDominio(f"{bloco.id}, {carga.nome}: tombamento — sem as estacas tracionadas "
                                f"({', '.join(sorted(desligadas))}) as comprimidas não equilibram a carga (resultante "
                                "fora do contorno das estacas comprimidas); rever o arranjo ou admitir tração")
        escala = max((abs(r.normal) for r in res.estacas), default=0.0)
        trac = [(r.normal, r.id) for r in res.estacas
                if r.id in sem_tracao and r.id not in desligadas and r.normal < -TOL * max(escala, 1.0)]
        esc_u = max((abs(v) for v in encurtamento.values()), default=0.0)
        volta = [(encurtamento[i], i) for i in desligadas if encurtamento[i] > TOL * max(esc_u, TOL)]
        if trac:                                     # uma por passo: a mais tracionada sai
            desligadas = desligadas | {min(trac)[1]}
        elif volta:                                  # a mais comprimida volta
            desligadas = desligadas - {max(volta)[1]}
        else:
            if desligadas:
                res = ResultadoReacoes(res.metodo + ", sem tração", res.carregamento, res.origem, res.forca,
                                       res.momento, res.estacas, res.nao_absorvido_forca, res.nao_absorvido_momento,
                                       res.avisos + (f"estacas sem tração desligadas: {', '.join(sorted(desligadas))}"
                                                     " (a mola transversal, se houver, continua; D-243)",),
                                       res.deslocamento)
            return res
        chave = frozenset(desligadas)
        if chave in vistos:
            raise RuntimeError(f"{bloco.id}, {carga.nome}: iteração sem tração em ciclo")
        vistos.add(chave)
    raise RuntimeError(f"{bloco.id}, {carga.nome}: iteração sem tração não convergiu")


def _rigido_6gl(bloco: Bloco, carga: Carregamento, desligadas: set[str]) -> tuple[ResultadoReacoes, dict, int]:
    F, M, O = resultantes(bloco, carga)
    O_ = np.array(O)
    ks, avisos = rigidezes(bloco)
    K = np.zeros((6, 6))
    vetores = []
    for e, k in zip(bloco.estacas, ks):
        if e.id in desligadas:
            k = 0.0
        d = np.array(e.eixo())
        p = np.array([e.x, e.y, bloco.z_cabeca]) - O_
        a = np.concatenate([d, np.cross(p, d)])
        K += k * np.outer(a, a)
        trans = []
        kt, ka, kr = e.rigidez_transversal, e.rigidez_acoplada, e.rigidez_rotacao
        if kt < 0 or kr < 0:
            raise ValueError(f"{bloco.id}, {e.id}: rigidez transversal e à rotação devem ser ≥ 0")
        if kt > 0 or kr > 0:
            if kt * kr < ka * ka - TOL * max(kt * kr, ka * ka, TOL):
                raise ValueError(f"{bloco.id}, {e.id}: rigidez da cabeça [kt, k_acop; k_acop, k_rot] não é positiva")
            for t in _normais(d):
                at = np.concatenate([t, np.cross(p, t)])
                rs = np.concatenate([np.zeros(3), np.cross(t, d)])
                K += kt * np.outer(at, at) + ka * (np.outer(at, rs) + np.outer(rs, at)) + kr * np.outer(rs, rs)
                trans.append((t, at, rs))
        elif ka:
            raise ValueError(f"{bloco.id}, {e.id}: rigidez acoplada sem rigidez transversal nem à rotação")
        vetores.append((k, a, (kt, ka, kr), trans))
    carga6 = np.concatenate([F, M])
    # pseudoinversa com corte relativo: direções sem rigidez não recebem carga (ver o cabeçalho)
    w, V = np.linalg.eigh(K)
    corte = TOL * max(w.max(), TOL)
    inv = np.array([1.0 / x if x > corte else 0.0 for x in w])
    posto = int((w > corte).sum())
    U = V @ (inv * (V.T @ carga6))
    nao = carga6 - K @ U
    reacoes = []
    encurtamento = {}
    for e, (k, a, (kt, ka, kr), trans) in zip(bloco.estacas, vetores):
        encurtamento[e.id] = float(a @ U)                 # encurtamento axial da cabeça (> 0 comprime)
        C = k * float(a @ U)
        H, Mc = np.zeros(3), np.zeros(3)
        for t, at, rs in trans:
            dt, fs = float(at @ U), float(rs @ U)
            H += (kt * dt + ka * fs) * t
            Mc += (ka * dt + kr * fs) * rs[3:]
        reacoes.append(ReacaoEstaca(e.id, C, _limpo(H), momento=_limpo(Mc)))
    f_nao, m_nao = _limpo(nao[:3]), _limpo(nao[3:])
    if any(f_nao):
        avisos.append("força horizontal não absorvida pelo estaqueamento (estacas verticais sem rigidez "
                      "transversal): prever estacas inclinadas, rigidez transversal ou travamento")
    if any(m_nao):
        avisos.append("momento não absorvido pelo estaqueamento (1 ou 2 estacas, estacas alinhadas ou torção sem "
                      "rigidez): prever travamento (D-210)")
    return ResultadoReacoes("R2 bloco rígido 6 GL (Schiel)", carga.nome, O, _limpo(F), _limpo(M), tuple(reacoes),
                            f_nao, m_nao, tuple(avisos), tuple(float(x) for x in U)), encurtamento, posto
