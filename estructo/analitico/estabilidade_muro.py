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

- empuxo no plano vertical pelo fim do talão até o fundo da base (Das, cap. 8; o plano do motor do MuroCalc,
  `motor.empuxo.empuxo_trecho`, com β, camadas e o NA de cálculo pela drenagem, S.7h): o S.7c carrega o fuste de y = h até a superfície e o peso do aterro sobre o talão, que dão o
  mesmo que o plano virtual de h para cima com β = 0 (com β > 0 o plano é mais alto e a diferença entra aqui,
  `complemento_acima`, S.7h); a faixa de 0 a h (a face do fim da base) não está no modelo e entra aqui,
  com o K da etapa (ativo, ou repouso com o topo travado, D-198), a água e a sobrecarga, pelos fatores de "Empuxo" e
  "Sobrecarga no aterro" na combinação: H += ΔE e M −= ΔE·ȳ (ȳ do fundo);
- subpressão linear sob a base, de γw·hw no talão a 0 na ponta (sem água à frente), hw = altura do NA de cálculo
  acima do fundo da base (`motor.empuxo.na_de_calculo`: o NA da etapa com drenagem eficaz, a superfície do aterro
  sem ela, D-279), até a superfície do aterro (também com o NA dentro da base): U = γw·hw·B/2 em x = 2B/3;
  N' = N − U e M' = M − U·2B/3;
- excentricidade e = B/2 − M'/N' e tensões de base rígida (`caso_tensoes`: trapézio ou contato parcial sem tração,
  Das; Bowles), σ total máxima (σ' + u) contra a σadm do muro; e/B contra o critério `muros_e_max`;
- deslizamento FS = (N'·tg(2/3·φ'base) + Pp/2)/H (`fs_deslizamento`, Das, cap. 8; sem coesão; o passivo do solo
  à frente só com `Muro.passivo`, como o P.6c8a, `passivo`; com dente, o empuxo desce até o fundo dele,
  `empuxo_no_dente`)
  contra `muros_fs_deslizamento`;
- tombamento: com o topo travado pela laje na ocorrência, não é mecanismo do muro (a laje segura o topo); sem
  travamento, vale o cálculo isolado em balanço do P.6c8a (`fundacoes.muros.estabilidade.verificar_muro`), que
  despreza as cargas verticais do edifício sobre o muro. Hipótese D-362 (a confirmar).

A combinação é a característica (ações sem γ, como a σadm da NBR 6122:2022 e os FS da NBR 11682), passada pelo
chamador (`combinacoes.CombinacaoAnalise`, finalidade "característica"). N, H e M são médias por metro no trecho:
nas pontas e nos cantos de um muro em L a tensão local pode passar da média (D-362).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.analitico import contrato as ct
from estructo.analitico import empuxo_muro as em
from estructo.analitico.empuxo_muro import GAMA_AGUA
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
    H: float                    # kN/m, com o empuxo da faixa de 0 a h do plano pelo talão
    M: float                    # kN·m/m, idem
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


def _z_fundo(edificio, muro: mu.Muro, ocorrencia: int) -> float:
    pav = next(p for p in edificio.pavimentos if any(m.id == muro.id for m in getattr(p, "muros", ())))
    cota = next(i.cota for i in edificio.instancias() if i.pavimento_id == pav.id and i.indice == ocorrencia)
    return mu.cota_do_topo(muro, cota) - float(muro.altura)


def _faixa(pontos, h: float) -> tuple[float, float]:
    """(E, momento em torno do fundo) da parte de 0 a h do diagrama horizontal [(y, p)] do plano (exato por trecho
    linear, `motor.esforcos.esforcos_diagrama`: V e M da parte acima de y em torno de y)."""
    from estructo.fundacoes.muros.motor import esforcos as mes
    v0, m0 = mes.esforcos_diagrama(list(pontos), 0.0)
    vh, mh = mes.esforcos_diagrama(list(pontos), h)
    return v0 - vh, m0 - (mh + vh * h)


def _acima(pontos, h: float) -> tuple[float, float]:
    """(E, momento em torno do fundo) da parte acima de h do diagrama [(y, p)]."""
    from estructo.fundacoes.muros.motor import esforcos as mes
    vh, mh = mes.esforcos_diagrama(list(pontos), h)
    return vh, mh + vh * h


def _plano(trecho: dict, travado: bool, repouso: bool, prolongamento: float = 0.0):
    """Diagramas horizontais [(y, p)] no plano do motor (`motor.empuxo.empuxo_trecho`: plano vertical pelo fim do
    talão, Das cap. 8, com β, camadas, Coulomb e o NA de cálculo pela drenagem, D-279): (solo com q, solo sem q,
    água). Topo travado com o critério de repouso: o solo passa a K0·(1 + sen β) camada a camada, tomado horizontal
    como no fuste (`motor.esforcos._para_repouso` sobre a pressão σ do plano, não sobre σh = σ·cos β).
    `prolongamento` (m): o plano desce até o fundo do dente, com y < 0 abaixo da base (D-31 do MuroCalc)."""
    import copy
    from estructo.fundacoes.muros.motor import empuxo as me_
    from estructo.fundacoes.muros.motor import esforcos as mes
    sem_q = copy.deepcopy(trecho)
    sem_q["soil"]["q"] = 0.0
    r_q, r_0 = (me_.empuxo_trecho(t, prolongamento=prolongamento) for t in (trecho, sem_q))
    hs = float(trecho["soil"]["h_soil"])
    rep = travado and repouso

    def solo(r):
        if rep:
            return mes._para_repouso([(p["y"], p["sigma"]) for p in r["pontos"]], trecho["soil"], hs)
        return [(p["y"], p["sigma_h"]) for p in r["pontos"]]
    return solo(r_q), solo(r_0), [(p["y"], p["u"]) for p in r_q["agua"]["pontos"]]


def faixa_da_base(trecho: dict, h: float, travado: bool, repouso: bool):
    """S.7h: empuxo na faixa de 0 a h do plano do motor (`_plano`), por metro: ((E solo e água, momento em torno do
    fundo), (E da sobrecarga, momento))."""
    s_q, s_0, agua = _plano(trecho, travado, repouso)
    e_q, m_q = _faixa(s_q, h)
    e_0, m_0 = _faixa(s_0, h)
    e_w, m_w = _faixa(agua, h)
    return (e_0 + e_w, m_0 + m_w), (e_q - e_0, m_q - m_0)


def complemento_acima(trecho: dict, perfil_, h: float, travado: bool, repouso: bool):
    """S.7h: o que falta ao modelo de h para cima em relação ao plano pelo fim do talão. Com β = 0 (Rankine) o plano e
    a face carregada do fuste dão o mesmo (o peso sobre o talão está no modelo); com β > 0 o plano é mais alto (H') e
    a pressão é maior que a da face, e a diferença viraria atrito no topo do talão, que o modelo não tem. Devolve
    ((ΔE solo e água, ΔM em torno do fundo), (ΔE da sobrecarga, ΔM)), só quando ΔE > 0 (quando o fuste já leva mais,
    como o Coulomb na face, fica o do modelo: a favor da segurança)."""
    s_q, s_0, agua = _plano(trecho, travado, repouso)
    pe, mp = (a + b for a, b in zip(_acima(s_0, h), _acima(agua, h)))
    fe, mf = (a + b for a, b in zip(_acima(perfil_.empuxo, h), _acima(perfil_.agua, h)))
    pq, mq = (a - b for a, b in zip(_acima(s_q, h), _acima(s_0, h)))
    fq, mfq = (a - b for a, b in zip(_acima(perfil_.com_sobrecarga, h), _acima(perfil_.empuxo, h)))
    solo = (pe - fe, mp - mf) if pe - fe > 1e-9 else (0.0, 0.0)
    sob = (pq - fq, mq - mfq) if pq - fq > 1e-9 else (0.0, 0.0)
    return solo, sob


def _altura_do_dente(trecho: dict) -> float:
    key = trecho["section"].get("key") or {}
    return float(key["height"]) if key.get("enabled") else 0.0


def empuxo_no_dente(trecho: dict, travado: bool, repouso: bool) -> tuple[float, float]:
    """O empuxo a mais no deslizamento com o plano prolongado até o fundo do dente, por metro: (solo e água,
    sobrecarga), como no cálculo isolado (D-31 do MuroCalc). Só no deslizamento: abaixo da aresta da ponta ele daria
    momento estabilizante, que se despreza."""
    hd = _altura_do_dente(trecho)
    if hd <= 0.0:
        return 0.0, 0.0
    (a_q, a_0, a_w), (b_q, b_0, b_w) = (_plano(trecho, travado, repouso, p) for p in (hd, 0.0))
    solo = _acima(a_0, -hd)[0] - _acima(b_0, 0.0)[0]
    com_q = _acima(a_q, -hd)[0] - _acima(b_q, 0.0)[0]
    return solo + _acima(a_w, -hd)[0] - _acima(b_w, 0.0)[0], com_q - solo


def passivo(trecho: dict, muro: mu.Muro) -> float:
    """S.7h: o passivo do solo à frente no deslizamento (`muro.passivo`, `muro.solo_frente`), como o P.6c8a: Rankine,
    γ natural do aterro, o menor φ' entre aterro e fundação, sem água e sem coesão, reduzido por 2,0 (D-31 do MuroCalc).
    Sem dente, na altura do solo à frente (Das, cap. 8, Ex. 8.1). Com dente, só entre o fundo da base e o do dente, com o
    solo à frente acima do topo da base como sobrecarga (D-31 e D-38 do MuroCalc; METU CE366). kN/m."""
    if not muro.passivo or float(muro.solo_frente) <= 0.0:
        return 0.0
    so, hd = trecho["soil"], _altura_do_dente(trecho)
    gama, d, q = float(so["gamma"]), float(muro.solo_frente), 0.0
    if hd > 0.0:
        d, q = hd, gama * max(d - float(muro.altura_base), 0.0)
    phi = min(float(so["phi"]), math.degrees(float(muro.atrito_base)))
    return me.empuxo_passivo(gama, phi, d, q=q)["Pp"] / 2.0


def verificar(projeto, edificio, snap: ct.AnalysisSnapshot, muro: mu.Muro, combinacao, deslocamentos: dict,
              etapa=None, travadas: set[int] | frozenset = frozenset()) -> list[EstabilidadeTrecho]:
    """Deslizamento, e/B e tensão na base de cada trecho do muro na `combinacao` (`CombinacaoAnalise`
    característica, com os mesmos casos dos `deslocamentos`), e o tombamento remetido (ver o cabeçalho). `etapa`: a
    `EtapaMuro` resolvida do modelo (None = a última, a obra pronta); `travadas`: as ocorrências com o topo travado
    pela laje nesse modelo (`etapas_muro.topos_travados`)."""
    from estructo import criterios as cr
    from estructo.fundacoes.muros.estabilidade import _criterio
    if muro.tensao_admissivel is None or muro.atrito_base is None:
        raise ValueError(f"{muro.nome}: informe a tensão admissível e o φ' do solo de fundação (painel do muro)")
    etapa = etapa if etapa is not None else mu.etapas_efetivas(edificio, muro)[-1]
    repouso = cr.valor_efetivo("muros_empuxo_repouso_travado", projeto.criterios, edificio.norma,
                               edificio=edificio.id, elemento=muro.id).valor >= 0.5
    f_emp = sum(f for c, f in combinacao.parcelas if c == em.EMPUXO)
    f_sob = sum(f for c, f in combinacao.parcelas if c == em.SOBRECARGA)
    B = float(muro.largura_base)
    phi = math.degrees(float(muro.atrito_base))
    sadm = float(muro.tensao_admissivel)
    fs_min = _criterio(projeto, edificio, muro, "muros_fs_deslizamento")
    e_max = _criterio(projeto, edificio, muro, "muros_e_max")
    fonte = "Das, Principles of Foundation Engineering, 7.ª ed., cap. 8; reações do solo do modelo (S.7f)"
    saida = []
    for r in reacoes_do_solo(snap, deslocamentos, muro):
        travado = r.ocorrencia in travadas and etapa.travado_pela_laje
        pf = em.perfil(projeto, edificio, muro, etapa, _z_fundo(edificio, muro, r.ocorrencia), travado, repouso)
        trecho = pf.trecho
        h = float(muro.altura_base)
        (e_s, m_s), (e_q, m_q) = faixa_da_base(trecho, h, travado, repouso)
        (c_s, cm_s), (c_q, cm_q) = complemento_acima(trecho, pf, h, travado, repouso)
        H = r.H + f_emp * (e_s + c_s) + f_sob * (e_q + c_q)
        M = r.M - f_emp * (m_s + cm_s) - f_sob * (m_q + cm_q)
        from estructo.fundacoes.muros.motor import empuxo as me_
        na, _motivo = me_.na_de_calculo(trecho)
        hw = 0.0 if na is None else min(max(float(na), 0.0), float(trecho["soil"]["h_soil"]))
        u_talao = GAMA_AGUA * hw
        U = u_talao * B / 2.0
        sp = {"pontos": ((0.0, 0.0), (B, u_talao))} if U > 0.0 else None
        pp = passivo(trecho, muro)
        d = me.caso_tensoes(r.N - U, M, 0.0, B, sp, U * 2.0 * B / 3.0)
        d_s, d_q = empuxo_no_dente(trecho, travado, repouso)
        Hd = H + f_emp * d_s + f_sob * d_q                      # até o fundo do dente (sem dente, o próprio H)
        fs = me.fs_deslizamento(r.N, abs(Hd), phi, B, 0.0, U, Pp=pp)
        checks = (
            me._check("FS tombamento", me.NAO_APLICAVEL, None, None,
                      TOMBAMENTO_TRAVADO if r.ocorrencia in travadas else TOMBAMENTO_BALANCO, "D-362"),
            me._check("FS deslizamento", me.ATENDE if fs["FS"] >= fs_min - 1e-9 else me.NAO_ATENDE, fs["FS"], fs_min,
                      f"N' = {fs['N']:.2f} kN/m, H = {Hd:.2f} kN/m (ponta → talão), φ'base = {phi:.1f}° (2/3·φ'), "
                      f"passivo {pp:.2f} kN/m",
                      fonte),
            me._check("Excentricidade e/B", me.ATENDE if d["e_B"] <= e_max + 1e-9 else me.NAO_ATENDE, d["e_B"], e_max,
                      f"e = {d['e']:.3f} m, regime {d['regime']}", fonte),
            me._check("Tensão na base σmáx", me.ATENDE if d["sigma_max_total"] <= sadm + 1e-9 else me.NAO_ATENDE,
                      d["sigma_max_total"], sadm, f"σ' + u, U = {U:.2f} kN/m", fonte),
        )
        estado = me.pior_estado(c["estado"] for c in checks if c["estado"] != me.NAO_APLICAVEL)
        saida.append(EstabilidadeTrecho(muro.id, r.ocorrencia, r.trecho, combinacao.nome, r, H, M, U, checks, estado))
    return saida


__all__ = [
    "TOMBAMENTO_BALANCO",
    "TOMBAMENTO_TRAVADO",
    "EstabilidadeTrecho",
    "ReacaoTrecho",
    "reacoes_do_solo",
    "verificar",
]
