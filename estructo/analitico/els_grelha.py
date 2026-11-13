"""S.4c: ELS da grelha com a rigidez fissurada (não linearidade física aproximada, como a grelha não linear do TQS;
decisão do Eng. Rodrigo de 13/11/2026: o ELS das vigas é verificado na grelha do pavimento). Sem Qt; kN, m.

- A combinação de serviço (S.4a) vira um caso único do snapshot, porque com a rigidez dependendo do momento não se
  superpõem casos (PLANEJAMENTO 6.4).
- Rigidez de cada barra de viga e de laje pela fórmula de Branson (NBR 6118:2023, 17.3.2.1.1), com o motor das vigas
  (`vigas.els`, V.4):
  (EI)eq = Ecs·{(Mr/Ma)³·Ic + [1 − (Mr/Ma)³]·III} ≤ Ecs·Ic,
  Mr = α·fct,m·Ic/yt (17.3.1; fct,m de 8.2.5, α de 17.3.1), III no estádio II com αe = Es/Ecs (Es de 8.3.5).
  Ma é o maior |My| da barra nas pontas e no meio, na combinação; a face tracionada sai do sinal desse momento (z local
  para cima: My < 0 traciona embaixo). A fórmula é aplicada por barra, como a grelha não linear faz por elemento
  (hipótese, D-189).
- Iteração secante: resolve, recalcula o fator de Iy de cada barra (EIeq/EIc), repete até a maior mudança de fator
  ficar abaixo de `TOL_FATOR`.
- Armadura: a informada por barra; sem ela, a taxa mínima do critério `grelha_nl_taxa_minima` nas duas faces, com o
  CG a `grelha_nl_distancia_armadura` da face (hipótese conservadora: menos aço, menos rigidez, mais flecha; D-189).
- Fluência (flecha diferida, 17.3.2.1.2) fica com quem verifica a flecha (vigas e lajes), sobre a flecha imediata daqui.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from estructo import criterios as cr
from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.normas import materiais_6118 as m6118
from estructo.vigas import els
from estructo.vigas import flexao as fx

TOL_FATOR = 1e-4            # tolerância numérica da iteração (mudança do fator de Iy)
MAX_ITERACOES = 60
TIPOS = ("grelha_viga", "grelha_laje")


@dataclass(frozen=True)
class ArmaduraBarra:
    """Armadura longitudinal da barra: áreas (m²) embaixo e em cima e distâncias (m) do CG de cada uma à sua face."""
    as_inf: float
    as_sup: float
    c_inf: float
    c_sup: float


@dataclass(frozen=True)
class ResultadoNaoLinear:
    combinacao: cm.CombinacaoAnalise
    snapshot: ct.AnalysisSnapshot            # o caso da combinação, com os fatores de Iy finais
    resultado: ss.ResultadoSnapshot
    fatores: dict[str, float]                # barra → EIeq/EIc
    iteracoes: int
    avisos: tuple[str, ...]


def _secao_fx(s: ct.SecaoAnalitica) -> tuple[fx.Secao, float] | None:
    """Seção do motor das vigas (cm) e o fator de escala (largura tributária / intereixo, na nervura)."""
    d = dict(s.dimensoes)
    if s.forma == "Retangular":
        return fx.Secao(d["b"] * 100, d["h"] * 100, d["b"] * 100, 0.0), 1.0
    if s.forma == "T":
        abas = d["b_esq"] + d["b_dir"]
        hf = (d["b_esq"] * d["hf_esq"] + d["b_dir"] * d["hf_dir"]) / abas if abas > 0 else 0.0   # média ponderada
        return fx.Secao(d["bw"] * 100, d["h"] * 100, (d["bw"] + abas) * 100, hf * 100), 1.0
    if s.forma == "T_nervura":
        bw = (d["bw_inferior"] + d["bw_superior"]) / 2
        return fx.Secao(bw * 100, d["h"] * 100, d["intereixo"] * 100, d["capa"] * 100), d["largura"] / d["intereixo"]
    return None


def _caso_da_combinacao(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise) -> ct.AnalysisSnapshot:
    fatores = dict(c.parcelas)
    conjuntos = {k.conjunto_id for k in snap.casos if k.id in fatores}
    if len(conjuntos) != 1:
        raise ValueError(f"{c.nome}: casos sem conjunto único de rigidez")
    cargas = tuple(replace(x, id=f"{x.id}@{c.nome}", caso=c.nome, q=tuple(fatores[x.caso] * v for v in x.q))
                   for x in snap.cargas if x.caso in fatores)
    conc = tuple(replace(x, id=f"{x.id}@{c.nome}", caso=c.nome, forca=tuple(fatores[x.caso] * v for v in x.forca),
                         momento=tuple(fatores[x.caso] * v for v in x.momento))
                 for x in snap.cargas_concentradas if x.caso in fatores)
    caso = ct.CasoAnalise(c.nome, conjuntos.pop(), f"S.4c: {cm.explicar(c)}")
    return ct.com_hash(replace(snap, casos=(caso,), cargas=cargas, cargas_concentradas=conc))


def _com_fatores(snap, base: dict, conjunto: str, fatores: dict[str, float]) -> ct.AnalysisSnapshot:
    barras = []
    for b in snap.barras:
        if b.id in fatores:
            mods = tuple((k, (v[0], base[b.id] * fatores[b.id], v[2], v[3]) if k == conjunto else v)
                         for k, v in b.modificadores)
            b = replace(b, modificadores=mods)
        barras.append(b)
    return ct.com_hash(replace(snap, barras=tuple(barras)))


def resolver(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise, projeto, edificio,
             armaduras: dict[str, ArmaduraBarra] | None = None) -> ResultadoNaoLinear:
    """Grelha da combinação de serviço `c` com a rigidez de Branson por barra (ver o cabeçalho)."""
    armaduras = armaduras or {}

    def crit(chave):
        return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
    taxa, dist = crit("grelha_nl_taxa_minima"), crit("grelha_nl_distancia_armadura")
    s0 = _caso_da_combinacao(snap, c)
    conjunto = s0.casos[0].conjunto_id
    secoes = {s.id: s for s in s0.secoes}
    materiais = {m.id: m for m in s0.materiais}
    avisos: list[str] = []
    alvo, base = {}, {}
    for b in s0.barras:
        if b.tipo not in TIPOS:
            continue
        geo = _secao_fx(secoes[b.secao_id])
        if geo is None:
            avisos.append(f"S4C-SECAO: barra {b.id} de seção {secoes[b.secao_id].forma} fica com a rigidez integral")
            continue
        alvo[b.id] = geo
        base[b.id] = dict(b.modificadores)[conjunto][1]
    sem_armadura = [bid for bid in alvo if bid not in armaduras]
    if sem_armadura:
        avisos.append(f"S4C-ARMADURA-MINIMA: {len(sem_armadura)} barra(s) sem armadura informada, com a taxa mínima "
                      f"{taxa:g} nas duas faces (hipótese conservadora, D-189)")
    fatores = {bid: 1.0 for bid in alvo}
    for it in range(1, MAX_ITERACOES + 1):
        sk = _com_fatores(s0, base, conjunto, fatores)
        res = ss.resolver_snapshot(sk, c.nome)
        novos = {}
        for b in sk.barras:
            if b.id not in alvo:
                continue
            sec_cm, escala = alvo[b.id]
            L = cm._comprimento(sk, b)
            mys = [cm.esforcos_na_estacao(sk, res, cm.Estacao(b.id, x, lado))[4]
                   for x, lado in ((0.0, "esq"), (L / 2, "esq"), (L, "dir"))]
            my = max(mys, key=abs)
            ma = abs(my) / escala * 100.0                                   # kN·cm, por intereixo na nervura
            positivo = (my < 0.0) == (res.eixos[b.id][2][2] > 0.0)          # traciona embaixo
            mat = materiais[b.material_id]
            fct = m6118.resistencia_tracao_media(mat.fck, edificio.norma)
            mr = els.momento_fissuracao(sec_cm, positivo, fct)
            if ma <= mr:
                novos[b.id] = 1.0
                continue
            ecs = res.modulos[b.material_id][0] / 1.0e4                     # kN/m² → kN/cm²
            ae = m6118.ES_ACO_PASSIVO / 10.0 / ecs                          # MPa → kN/cm²
            a = armaduras.get(b.id)
            if a is None:
                area = taxa * sec_cm.area                                   # cm², sobre a seção (por intereixo)
                a_inf = a_sup = area
                c_inf = c_sup = dist * 100.0
            else:
                a_inf, a_sup = a.as_inf / escala * 1.0e4, a.as_sup / escala * 1.0e4
                c_inf, c_sup = a.c_inf * 100.0, a.c_sup * 100.0
            if positivo:
                e2 = els.estadio2(sec_cm, True, ae, a_inf, sec_cm.h - c_inf, a_sup, c_sup)
            else:
                e2 = els.estadio2(sec_cm, False, ae, a_sup, sec_cm.h - c_sup, a_inf, c_inf)
            eq = els.rigidez_equivalente(ecs, sec_cm.inercia, e2.i, mr, ma)
            novos[b.id] = eq / (ecs * sec_cm.inercia)
        mudanca = max((abs(novos[k] - fatores[k]) for k in novos), default=0.0)
        fatores = novos
        if mudanca < TOL_FATOR:
            sk = _com_fatores(s0, base, conjunto, fatores)
            return ResultadoNaoLinear(c, sk, ss.resolver_snapshot(sk, c.nome), fatores, it, tuple(avisos))
    raise RuntimeError(f"S4C-CONVERGENCIA: {c.nome} sem convergência em {MAX_ITERACOES} iterações")


__all__ = ["ArmaduraBarra", "ResultadoNaoLinear", "resolver", "TOL_FATOR", "MAX_ITERACOES"]
