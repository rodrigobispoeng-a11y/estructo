"""MET.37g: o que a chapa de nó da treliça de banzos em U pede além de `chapa_de_no`: a alma do banzo em que ela se solda no meio do U, a solda de topo das
chapas no alinhamento das abas e a do canto em meia-esquadria do montante do apoio com o banzo. Sem Qt.

Medidas em mm, tensões em MPa, forças em kN e momentos em kN·m."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import chapa_de_no as cn
from estructo.aco import ligacoes as lg
from estructo.aco.alma_fora_do_plano import PLASTIFICACAO
from estructo.aco.barras import Passo
from estructo.aco.materiais import GAMA_A1, GAMA_A2, Aco
from estructo.aco.parede_do_tubo import fator_da_compressao

ALMA, ALMA_NA_SOLDA = "Alma do banzo, à flexão entre as abas", "Alma do banzo junto da solda da chapa"
DE_TOPO = "Chapa e aba do banzo junto da solda de topo"
CANTO_NORMAL, CANTO_CORTE = "Solda do canto, à tração ou à compressão", "Solda do canto, ao corte"
LEQUE = 2 + math.pi                      # de cada ponta da chapa, em mp: metade de (4 + 2·π)·mp, a da placa apoiada nos dois lados com a força num ponto (Johansen)
MAIS_LONGA = 2.5                         # vãos: até aqui a relação do momento com a força foi conferida
FINA = 4.75                              # mm, NBR 14762, 10.2: até aqui o metal-base da solda segue a norma dos dobrados a frio


def flexao_da_alma(comprimento: float, vao: float, tw: float, fy: float, pontas: int = 2, uso: float = 0.0) -> float:
    """kN perpendiculares à alma de largura `vao`, apoiada nas abas, na linha de `comprimento` da chapa soldada no meio dela (D-4604). Com mp = fy·tw²/4: 4·L/vao dos lados e um leque em
    cada ponta em que a alma continua (`pontas`). `uso`: a compressão que já corre na alma, sobre fy/γa1, com o desconto da NBR 16239, 6.1.3.3."""
    return fator_da_compressao(False, uso) * fy * tw ** 2 / 4 * (4 * comprimento / vao + pontas * LEQUE) / GAMA_A1 / 1e3


def momento_da_alma(comprimento: float, vao: float, tw: float, fy: float, pontas: int = 2, uso: float = 0.0) -> float:
    """kN·m no plano da chapa: 0,5·L·N, a relação da NBR 16239 (Tabela 22) para a chapa longitudinal, conferida por análise limite da placa apoiada até L = 2,5 vãos; daí em diante L não
    cresce (D-4604). Sem alma além de uma das pontas, nenhum dos leques conta."""
    c = min(comprimento, MAIS_LONGA * vao)
    return 0.5 * c * flexao_da_alma(c, vao, tw, fy, pontas if pontas == 2 else 0, uso) / 1e3


def na_alma(n: float, m: float, comprimento: float, vao: float, tw: float, aco: Aco, pontas: int = 2, uso: float = 0.0) -> lg.Conferencia:
    """A força `n` perpendicular à alma e o momento `m` no plano da chapa, somados em linha reta. A força escrita é a que sozinha aproveitaria o mesmo."""
    rd, mrd = flexao_da_alma(comprimento, vao, tw, aco.fy, pontas, uso), momento_da_alma(comprimento, vao, tw, aco.fy, pontas, uso)
    return lg.Conferencia(ALMA, PLASTIFICACAO, abs(n) + abs(m) * rd / mrd, rd, passos=(
        Passo("Força perpendicular à alma", abs(n), "kN"), Passo("Momento no plano da chapa", abs(m), "kN·m"), Passo("MRd", mrd, "kN·m"),
        Passo("Comprimento da solda", comprimento, "mm"), Passo("Vão da alma entre as abas", vao, "mm"), Passo("tw", tw, "mm"),
        Passo("Redução pela compressão do banzo", fator_da_compressao(False, uso)), Passo("fy", aco.fy, "MPa")))


def alma_na_solda(corre: float, puxa: float, tw: float, aco: Aco) -> lg.Conferencia:
    """kN/mm: o corte da alma ao longo dos dois filetes da chapa, em duas seções de espessura `tw`. `corre` e `puxa`: o fluxo ao longo da solda e o perpendicular à alma. Na alma fina,
    também o metal-base dos dobrados a frio, com o filete longo (L/t ≥ 25), o menos resistente, para a resultante inteira, a favor da segurança."""
    da_8800, da_14762 = 0.6 * min(aco.fy / GAMA_A1, aco.fu / GAMA_A2), 0.75 * aco.fu / 2.0 if tw <= FINA + 0.01 else math.inf
    return lg.Conferencia(ALMA_NA_SOLDA, "6.5.5" if da_8800 <= da_14762 else "NBR 14762, 10.2.3", math.hypot(corre, puxa), 2 * tw * min(da_8800, da_14762) / 1e3, "kN/mm", passos=(
        Passo("Ao longo da solda", abs(corre), "kN/mm"), Passo("Perpendicular à alma", abs(puxa), "kN/mm"), Passo("tw", tw, "mm"), Passo("fy", aco.fy, "MPa"), Passo("fu", aco.fu, "MPa")))


def de_topo(c: cn.Chapa, aba: float, aco_da_aba: Aco, forcas, pontos) -> tuple[lg.Conferencia, int]:
    """A chapa soldada de topo na ponta da aba, com penetração total: vale o metal-base da peça mais fraca (Tabela 9)."""
    fraco = min(((c.t, c.aco), (aba, aco_da_aba)), key=lambda x: x[0] * min(x[1].fy / GAMA_A1, x[1].fu / GAMA_A2))
    x, k = cn.nos_apoios(replace(c, t=fraco[0], aco=fraco[1]), forcas, pontos)[1]
    return replace(x, titulo=DE_TOPO), k


def por_apoio(c: cn.Chapa, forcas, pontos) -> list[tuple[np.ndarray, np.ndarray, np.ndarray, float]]:
    """De cada trecho soldado: (força perpendicular a ele em kN, momento em kN·m, fluxo nas pontas (combinação × ponta × (ao longo, perpendicular)) em kN/mm, comprimento), com o
    método elástico de `chapa_de_no.nos_apoios`."""
    a, b = (np.array([s[k] for s in c.apoios], float) for k in (0, 1))
    comp, meio = np.linalg.norm(b - a, axis=1), (a + b) / 2
    total = comp.sum()
    g = (comp[:, None] * meio).sum(0) / total
    j = float((comp ** 3 / 12 + comp * ((meio - g) ** 2).sum(1)).sum())
    f, r = np.asarray(forcas, float), np.asarray(pontos, float) - g
    soma, m = f.sum(1), (r[None, :, 0] * f[..., 1] - r[None, :, 1] * f[..., 0]).sum(1)
    saida = []
    for p, q, o, compr in zip(a, b, meio, comp):
        d = (q - p) / compr
        n = np.array([-d[1], d[0]])

        def fluxo(z) -> np.ndarray:
            return soma / total + (m / j)[:, None] * np.array([-(z - g)[1], (z - g)[0]])
        pontas = np.stack([np.stack([fluxo(z) @ d, fluxo(z) @ n], 1) for z in (p, q)], 1)
        saida.append((fluxo(o) @ n * compr, m / j * compr ** 3 / 12 / 1e3, pontas, float(compr)))
    return saida


# --- o canto em meia-esquadria --------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Canto:
    """O U cortado num plano inclinado e soldado de topo em todo o contorno."""
    h: float                             # de fora a fora
    b: float                             # a aba
    t: float                             # a garganta da penetração total: a parede mais fina
    xg: float                            # das costas ao centro geométrico do U
    cosseno: float                       # entre o eixo do perfil e a normal do plano do corte
    aco: Aco

    def linhas(self) -> list[tuple]:
        """[((u, w), (u, w))] do meio das paredes no plano do corte, com a origem no eixo do perfil: `u` no plano da treliça, esticado pela inclinação; `w` de aba a aba."""
        k, w = 1 / self.cosseno, (self.h - self.t) / 2
        costas, ponta = (self.t / 2 - self.xg) * k, (self.b - self.xg) * k
        return [((costas, -w), (costas, w)), ((costas, -w), (ponta, -w)), ((costas, w), (ponta, w))]


def no_canto(c: Canto, forcas, momentos) -> list[tuple[lg.Conferencia, int]]:
    """Cada conferência com a combinação que governa. `forcas` (kN) e `momentos` (kN·m): combinação × (u, w, n), no eixo do perfil, com `n` a normal do corte. Tensões elásticas no
    grupo de linhas, com os limites do metal-base da solda de penetração total (Tabela 9), a mais fraca."""
    ls = [(np.array(a, float), np.array(b, float)) for a, b in c.linhas()]
    comp = np.array([np.linalg.norm(b - a) for a, b in ls])
    meio = np.array([(a + b) / 2 for a, b in ls])
    total = comp.sum()
    g = (comp[:, None] * meio).sum(0) / total
    iu, iw = (float(sum(l * (b - a)[z] ** 2 / 12 + l * (m - g)[z] ** 2 for (a, b), l, m in zip(ls, comp, meio))) for z in (0, 1))       # de u² e de w²
    f, m = np.asarray(forcas, float) * 1e3, np.asarray(momentos, float) * 1e6
    # do eixo do perfil ao centro das linhas: o momento que fica
    mu, mw, mn = m[:, 0] + g[1] * -f[:, 2], m[:, 1] + g[0] * f[:, 2], m[:, 2] - (g[0] * f[:, 1] - g[1] * f[:, 0])
    pontos = np.array([p for par in ls for p in par]) - g
    sigma = np.abs(f[:, 2, None] / total + mu[:, None] / iw * pontos[None, :, 1] - mw[:, None] / iu * pontos[None, :, 0]) / c.t
    tau = np.hypot(f[:, 0, None] / total - mn[:, None] / (iu + iw) * pontos[None, :, 1], f[:, 1, None] / total + mn[:, None] / (iu + iw) * pontos[None, :, 0]) / c.t
    rd = min(c.aco.fy / GAMA_A1, c.aco.fu / GAMA_A2)
    saida = []
    for nome, tensao, limite in ((CANTO_NORMAL, sigma, rd), (CANTO_CORTE, tau, 0.6 * rd)):
        k = int(tensao.max(1).argmax())
        saida.append((lg.Conferencia(nome, "Tabela 9", float(tensao[k].max()), limite, "MPa", passos=(
            Passo("Normal no corte", abs(float(f[k, 2])) / 1e3, "kN"), Passo("Cortante no corte", float(np.hypot(f[k, 0], f[k, 1])) / 1e3, "kN"),
            Passo("Momento no plano da treliça", abs(float(mw[k])) / 1e6, "kN·m"), Passo("Momento fora do plano", abs(float(mu[k])) / 1e6, "kN·m"),
            Passo("Torção no corte", abs(float(mn[k])) / 1e6, "kN·m"), Passo("Comprimento soldado", float(total), "mm"), Passo("Garganta", c.t, "mm"), Passo("fy", c.aco.fy, "MPa"))), k))
    return saida
