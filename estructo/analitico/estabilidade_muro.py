"""S.7f: estabilidade do muro integrado por trecho e combinação, com as reações do solo do modelo (global ou de uma
etapa, S.7g). Sem Qt; kN, m, kPa.

A base do muro integrado está sobre o apoio de Winkler das cascas (S.7b2, `CascaAnalitica.apoio_elastico`, linear,
decisão do Eng. Rodrigo de 13/11/2026: molas lineares e a verificação por combinação). Por trecho da linha lançada e por
combinação, as reações do solo (−k·u na superfície média da base, integradas em cada casca por Gauss 2 × 2, exato
para o deslocamento bilinear) dão, por metro de muro:

- N: a força vertical do solo, para cima (total; o modelo não aplica a subpressão, então N = N' + U);
- H: a força horizontal do solo, na direção da ponta para o talão (o atrito que segura o empuxo);
- M: o momento da força vertical em torno da aresta da ponta, com o atrito levado da superfície média para a face
  inferior da base, onde ele age (M = ∫σ·x dA − H·h/2: equilíbrio do corpo do muro, o resto das cargas é o mesmo).

As verificações são as do motor do MuroCalc (`fundacoes.muros.motor.estabilidade`, P.6c8a), com as reações do modelo
no lugar das forças do muro isolado (Das, *Principles of Foundation Engineering*, 7.ª ed., cap. 8):

- subpressão linear sob a base, de γw·hw no talão a 0 na ponta (sem água à frente), hw = altura do NA da etapa acima
  do fundo da base (o NA do S.7c): U = γw·hw·B/2 em x = 2B/3; N' = N − U e M' = M − U·2B/3;
- excentricidade e = B/2 − M'/N' e tensões de base rígida (`caso_tensoes`: trapézio ou contato parcial sem tração,
  Das; Bowles), σ total máxima (σ' + u) contra a σadm do muro; e/B contra o critério `muros_e_max`;
- deslizamento FS = N'·tg(2/3·φ'base)/H (`fs_deslizamento`, Das, cap. 8; sem coesão e sem passivo, como o P.6c8a)
  contra `muros_fs_deslizamento`;
- tombamento: com o topo travado pela laje na ocorrência, não é mecanismo do muro (a laje segura o topo); sem
  travamento, vale o cálculo isolado em balanço do P.6c8a (`fundacoes.muros.estabilidade.verificar_muro`), que
  despreza as cargas verticais do edifício sobre o muro. Hipótese D-362 (a confirmar).

A combinação é a característica (ações sem γ, como a σadm da NBR 6122:2022 e os FS da NBR 11682), passada pelo
chamador (`combinacoes.combinacoes`, finalidade "característica").
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.analitico import contrato as ct
from estructo.analitico import empuxo_muro as em
from estructo.analitico.solver import casca as cs
from estructo.fundacoes.muros.motor import estabilidade as me
from estructo.modelo import muros as mu

GAUSS = (-1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0))
TOMBAMENTO_TRAVADO = ("Não se aplica: o topo do muro é travado pela laje nesta ocorrência (a laje segura o topo; "
                      "hipótese D-362)")
TOMBAMENTO_BALANCO = ("Verificado no cálculo isolado em balanço do muro (P.6c8a, `verificar_muro`), sem as cargas "
                      "verticais do edifício sobre ele (a favor da segurança; hipótese D-362)")


@dataclass(frozen=True)
class ReacaoTrecho:
    """Reação do solo sob a base num trecho, por metro de muro (ver o cabeçalho)."""
    muro_id: str
    ocorrencia: int
    trecho: int
    comprimento: float          # m, do trecho na metade da base (a divisão por metro)
    N: float                    # kN/m, para cima
    H: float                    # kN/m, da ponta para o talão
    M: float                    # kN·m/m, em torno da aresta da ponta, com o atrito na face inferior


@dataclass(frozen=True)
class EstabilidadeTrecho:
    muro_id: str
    ocorrencia: int
    trecho: int
    combinacao: str
    reacao: ReacaoTrecho
    U: float                    # kN/m, subpressão
    checks: tuple               # dicts do motor: verificacao, estado, valor, limite, detalhe, fonte
    estado: str


def _ponta_talao(muro: mu.Muro, k: int) -> tuple[np.ndarray, np.ndarray]:
    """(ponto da aresta da ponta no trecho k, direção horizontal da ponta para o talão), como `esforcos_muro`."""
    a, b = mu._trechos(muro.pontos)[k]
    L = math.dist(a, b)
    sentido = 1.0 if muro.lado_aterro == "Esquerdo" else -1.0
    t = sentido * np.array([-(b[1] - a[1]) / L, (b[0] - a[0]) / L, 0.0])
    par = mu.paralela(muro.pontos, mu.deslocamento_esquerda(muro, 0.0))
    return np.array([par[k][0], par[k][1], 0.0]), t


def _comprimento(muro: mu.Muro, k: int) -> float:
    par = mu.paralela(muro.pontos, mu.deslocamento_esquerda(muro, float(muro.largura_base) / 2.0))
    return math.dist(par[k], par[k + 1])


def reacoes_do_solo(snap: ct.AnalysisSnapshot, deslocamentos: dict, muro: mu.Muro) -> list[ReacaoTrecho]:
    """As reações do solo sob a base do muro por ocorrência e trecho (ver o cabeçalho). `deslocamentos`: o de um
    `ResultadoSnapshot` (caso) ou `ResultadoCombinado` (combinação). Base engastada (sem apoio elástico): lista vazia."""
    from estructo.analitico import esforcos_muro as esm
    nos = {n.id: (n.x, n.y, n.z) for n in snap.nos}
    acc: dict[tuple[int, int], list[float]] = {}
    for c in snap.cascas:
        o = c.origem[0]
        if o.elemento_id != muro.id or c.trabalho != "muro_base" or not any(c.apoio_elastico):
            continue
        x = np.array([nos[n] for n in c.nos], float)
        u = np.array([deslocamentos[n][:3] for n in c.nos], float)
        r = cs.eixos(x)
        kw = np.array([c.apoio_elastico[0], c.apoio_elastico[0], c.apoio_elastico[1]])
        k, _s = esm._trecho_e_abscissas(muro, sum(o.intervalo) / 2.0, [tuple(p[:2]) for p in x])
        p0, t = _ponta_talao(muro, k)
        soma = acc.setdefault((o.ocorrencia, k), [0.0, 0.0, 0.0])
        for xi in GAUSS:
            for eta in GAUSS:
                nf, d = cs._forma(xi, eta)
                jac = d @ x                                    # 2 × 3: ∂x/∂ξ, ∂x/∂η
                da = float(np.linalg.norm(np.cross(jac[0], jac[1])))
                f = r.T @ (-kw * (r @ (nf @ u)))               # força do solo na casca, kN/m², global
                p = nf @ x
                soma[0] += f[2] * da
                soma[1] += float(f @ t) * da
                soma[2] += f[2] * float((p - p0) @ t) * da
    hb = float(muro.altura_base)
    saida = []
    for (oc, k), (n, h, m) in sorted(acc.items()):
        L = _comprimento(muro, k)
        saida.append(ReacaoTrecho(muro.id, oc, k, L, n / L, h / L, (m - h * hb / 2.0) / L))
    return saida


def _altura_agua(edificio, muro: mu.Muro, ocorrencia: int, etapa) -> float:
    """hw (m): o NA da etapa acima do fundo da base, até a superfície do aterro (`empuxo_muro._alturas`)."""
    pav = next(p for p in edificio.pavimentos if any(m.id == muro.id for m in getattr(p, "muros", ())))
    cota = next(i.cota for i in edificio.instancias() if i.pavimento_id == pav.id and i.indice == ocorrencia)
    z_fundo = mu.cota_do_topo(muro, cota) - float(muro.altura)
    _h, _ys, y_w = em._alturas(muro, etapa, z_fundo)
    return 0.0 if y_w is None else float(y_w)


def verificar(projeto, edificio, snap: ct.AnalysisSnapshot, muro: mu.Muro, combinacao: str, deslocamentos: dict,
              etapa=None, travadas: set[int] | frozenset = frozenset()) -> list[EstabilidadeTrecho]:
    """Deslizamento, e/B e tensão na base de cada trecho do muro na combinação (característica), e o tombamento
    remetido (ver o cabeçalho). `etapa`: a `EtapaMuro` resolvida do modelo (None = a última, a obra pronta);
    `travadas`: as ocorrências com o topo travado pela laje nesse modelo (`etapas_muro.topos_travados`)."""
    from estructo.fundacoes.muros.estabilidade import _criterio
    if muro.tensao_admissivel is None or muro.atrito_base is None:
        raise ValueError(f"{muro.nome}: informe a tensão admissível e o φ' do solo de fundação (painel do muro)")
    etapa = etapa if etapa is not None else mu.etapas_efetivas(edificio, muro)[-1]
    B = float(muro.largura_base)
    phi = math.degrees(float(muro.atrito_base))
    sadm = float(muro.tensao_admissivel)
    fs_min = _criterio(projeto, edificio, muro, "muros_fs_deslizamento")
    e_max = _criterio(projeto, edificio, muro, "muros_e_max")
    fonte = "Das, Principles of Foundation Engineering, 7.ª ed., cap. 8; reações do solo do modelo (S.7f)"
    saida = []
    for r in reacoes_do_solo(snap, deslocamentos, muro):
        hw = _altura_agua(edificio, muro, r.ocorrencia, etapa)
        u_talao = em.GAMA_AGUA * hw
        U = u_talao * B / 2.0
        sp = {"pontos": ((0.0, 0.0), (B, u_talao))} if hw > 0.0 else None
        d = me.caso_tensoes(r.N - U, r.M, 0.0, B, sp, U * 2.0 * B / 3.0)
        fs = me.fs_deslizamento(r.N, abs(r.H), phi, B, 0.0, U)
        checks = (
            me._check("FS tombamento", me.NAO_APLICAVEL, None, None,
                      TOMBAMENTO_TRAVADO if r.ocorrencia in travadas else TOMBAMENTO_BALANCO, "D-362"),
            me._check("FS deslizamento", me.ATENDE if fs["FS"] >= fs_min - 1e-9 else me.NAO_ATENDE, fs["FS"], fs_min,
                      f"N' = {fs['N']:.2f} kN/m, H = {abs(r.H):.2f} kN/m, φ'base = {phi:.1f}° (2/3·φ')", fonte),
            me._check("Excentricidade e/B", me.ATENDE if d["e_B"] <= e_max + 1e-9 else me.NAO_ATENDE, d["e_B"], e_max,
                      f"e = {d['e']:.3f} m, regime {d['regime']}", fonte),
            me._check("Tensão na base σmáx", me.ATENDE if d["sigma_max_total"] <= sadm + 1e-9 else me.NAO_ATENDE,
                      d["sigma_max_total"], sadm, f"σ' + u, U = {U:.2f} kN/m", fonte),
        )
        estado = me.pior_estado(c["estado"] for c in checks if c["estado"] != me.NAO_APLICAVEL)
        saida.append(EstabilidadeTrecho(muro.id, r.ocorrencia, r.trecho, combinacao, r, U, checks, estado))
    return saida


__all__ = [
    "TOMBAMENTO_BALANCO",
    "TOMBAMENTO_TRAVADO",
    "EstabilidadeTrecho",
    "ReacaoTrecho",
    "reacoes_do_solo",
    "verificar",
]
