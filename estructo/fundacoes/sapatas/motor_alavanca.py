"""Q.9g4b: viga alavanca lançada (sapata de divisa + equilíbrio) calculada pelo motor do SapataCalc
(`fundacoes.sapatas.sapatacalc.alavanca.analisar`, Bastos 2019, 1.10). Sem Qt; kN, m, kPa.

Ordem do Eng. Rodrigo (15/11/2026): a fundação usa o motor de cálculo do SapataCalc, não um cálculo novo. Este módulo
só traduz, como o `motor` faz com a sapata:
- projeto: o da sapata de divisa pelo `motor.projeto` (base, cobrimento, materiais, solo, Df), com a viga alavanca em
  `lever`: geometria pela projeção no eixo da viga (`aplicacoes.do_modelo.dados_da_viga_alavanca`: f, z, B1, A1, h1,
  h0, bw, hv, pilares nas direções da viga), sapata do P2 B × L × h no mesmo eixo, bitolas da viga as da armação de
  partida (`aplicacoes.alavanca.dados_iniciais`);
- combinações: as ELU («De cálculo») e as características do pórtico, com N1 = N do P1 e N2 = N do P2 na mesma
  combinação (a viga alavanca é isostática: só as normais entram, Bastos 1.10.1);
- resultado → detalhe: o arranjo da viga (topo, fundo, pele, costura, estribos por trecho) e o da sapata de divisa
  (principal e distribuição) substituem os de partida; a sapata do P2 recebe a envoltória do motor (`motor.envoltoria`)
  da análise dela com N2 − ΔN/2 (NBR 6122, 5.7), já no eixo da viga.
"""
from __future__ import annotations

import copy
import dataclasses

from estructo.fundacoes.sapatas import motor
from estructo.fundacoes.sapatas.sapatacalc import alavanca as lv_motor
from estructo.fundacoes.sapatas.sapatacalc import project as pj


def projeto(edificio, pavimento, va, comb_s1, comb_s2, gama_c: float, gama_reaterro: float,
            phi_mm: float, phi_pilar_mm: float | None = None) -> tuple[dict, object, object]:
    """(projeto do SapataCalc com `lever`, `AlavancaDados` da geometria, `SapataDados` da sapata do P2 ou None).
    ValueError com o motivo (geometria fora do que o editor supõe, equilíbrio que não é sapata, sem combinação)."""
    from estructo.aplicacoes import alavanca as av
    from estructo.aplicacoes import do_modelo as dm
    sapatas = {s.id: s for s in getattr(pavimento, "sapatas", [])}
    s1, s2 = sapatas.get(va.sapata_divisa), sapatas.get(va.equilibrio)
    if s1 is None or s2 is None:
        raise ValueError(f"{va.nome}: o cálculo pelo SapataCalc pede a sapata de divisa e a sapata do equilíbrio")
    d0 = av.dados_iniciais()
    dados, d2 = dm.dados_da_viga_alavanca(edificio, pavimento, va, d0, av.sapata2_inicial(d0))
    # a base do projeto é a da sapata de divisa como retangular: a chanfrada dela cai para a viga, não para o pilar,
    # e a forma que o SapataCalc usa na geotecnia e na flexão vem de `lever.footing1` (h, h0)
    base_s1 = copy.copy(s1)
    base_s1.altura_borda = s1.altura
    p, _nomes = motor.projeto(edificio, pavimento.id, base_s1, comb_s1, gama_c, gama_reaterro, phi_mm,
                              phi_pilar_mm=phi_pilar_mm)  # U.15j: Ø do arranque do P1 (do processamento dos pilares)
    id1, id2 = s1.pilares[0], s2.pilares[0]
    n2 = {c.nome: c for c in comb_s2}
    casos = []
    for c in comb_s1:
        natureza = motor.NATUREZA.get(c.finalidade)
        e1, outra = c.esforcos.get(id1), n2.get(c.nome)
        e2 = None if outra is None else outra.esforcos.get(id2)
        if natureza is None or e1 is None or e2 is None:
            continue
        if e1.N <= 0 or e2.N <= 0:
            raise ValueError(f"{va.nome}: N do pilar não positivo na combinação {c.nome} (a viga alavanca do "
                             "SapataCalc só trata compressão nos dois pilares)")
        casos.append(dict(id=c.nome, nature=natureza, self_weight_factor=float(c.fator_peso_proprio),
                          N1=float(e1.N), N2=float(e2.N), source="Combinação do modelo do Estructo"))
    if not casos:
        raise ValueError(f"{va.nome}: sem combinação ELU ou característica com os dois pilares")
    pl = dados.pele.phi if dados.pele is not None else dados.phi_costura
    p["lever"] = dict(
        P1=dict(id=dados.p1.id, bx=dados.p1.bx, by=dados.p1.by), P2=dict(id=dados.p2.id, bx=dados.p2.bx, by=dados.p2.by),
        f=dados.f, z=dados.z, footing1=dict(A=dados.A1, B=dados.B1, h=dados.h1, h0=dados.h0),
        beam=dict(bw=dados.bw, h=dados.hv, phi_l=dados.phi_l, phi_t=dados.phi_t, phi_pele=pl),
        footing2=dict(B=d2.B, L=d2.L, h=d2.h), cases=casos, source="Viga alavanca do modelo do Estructo")
    pj.validate(p)
    return p, dados, d2


class FalhaDaEnvoltoria(ValueError):
    """A envoltória da sapata do equilíbrio tem falhas (`motor.envoltoria`): ELU ou solo (ID.2, D-1291)."""


def de_servico(check: dict) -> bool:
    """A verificação do SapataCalc é de serviço (recalque com interação, distorção angular: «(ELS)» no fim do nome):
    não recusa o detalhe (D-1290)."""
    return str(check.get("verificacao", "")).rstrip().endswith("(ELS)")


def falhas(res: dict) -> list[str]:
    """Verificações da viga alavanca e da sapata de divisa que não atendem (o detalhe é recusado, como na sapata)."""
    return [f"{k['verificacao']}: {k['detalhe']}" for k in res.get("checks") or [] if k.get("estado") == "Não atende"]


def falhas_elu(res: dict) -> list[str]:
    """As `falhas` que recusam o detalhe (ID.2, D-1291): todas menos as de serviço."""
    return [f"{k['verificacao']}: {k['detalhe']}" for k in res.get("checks") or []
            if k.get("estado") == "Não atende" and not de_servico(k)]


def falhas_servico(res: dict) -> list[str]:
    return [f"{k['verificacao']}: {k['detalhe']}" for k in res.get("checks") or []
            if k.get("estado") == "Não atende" and de_servico(k)]


def dados_calculados(dados, res: dict):
    """`AlavancaDados` com o arranjo do dimensionamento (`analisar`): a regra do `desenho_alavanca.armacao_viga` do
    SapataCalc (topo e fundo com o n de `superior`/`inferior`, pele por face, costura 0,4·As, estribos por trecho com os
    ramos, principal e distribuição da sapata de divisa). ValueError sem a viga dimensionada."""
    from estructo.aplicacoes import alavanca as av
    v, sp = res.get("viga"), res.get("sapata1")
    if not v or not sp or not sp.get("arranjo"):
        raise ValueError("viga alavanca não dimensionada (sem combinação de cálculo ou sem materiais)")
    sup, inf, pl = v["superior"], v["inferior"], v.get("pele")
    e1, e2 = v["estribos_sapata"], v["estribos_vao"]
    a, dist = sp["arranjo"], sp.get("distribuicao")
    return dataclasses.replace(
        dados, n_topo=int(sup.get("n") or 0), n_fundo=int(inf.get("n") or 0),
        pele=av.ArranjoBarras(float(pl["phi"]), int(pl["n"])) if pl else None,
        costura=float(v.get("costura") or 0.0),
        phi_costura=float(pl["phi"]) if pl else dados.phi_costura,
        estribos_sapata=av.EstribosTrecho(float(e1["s"]), int(e1["ramos"])),
        estribos_vao=av.EstribosTrecho(float(e2["s"]), int(e2["ramos"])),
        principal=av.ArranjoBarras(float(a["phi"]), int(a["n"]), float(a["s"])),
        distribuicao=(av.ArranjoBarras(float(dist["phi"]), int(dist["n"]), _s_dist(dados, dist)) if dist else None))


def _s_dist(dados, dist) -> float:
    """Espaçamento da distribuição com as n barras do motor entre os cobrimentos, de face a face (o motor divide
    A1 − 2c entre os eixos, e a última barra passaria Ø/2 do cobrimento): s = (A1 − 2c − Ø)/(n − 1)."""
    n = int(dist["n"])
    return (dados.A1 - 2 * dados.cobrimento - float(dist["phi"]) / 1000.0) / max(n - 1, 1)


def armadura_sapata2(res: dict, d2):
    """`SapataDados` da sapata do P2 com a envoltória do motor (malhas e estribos), no eixo da viga; ValueError com as
    falhas da envoltória."""
    s2 = res.get("sapata2")
    if not s2:
        raise ValueError("sapata do equilíbrio não calculada")
    p2 = s2["project"]
    nome = p2["columns"][0]["id"]
    env = motor.envoltoria(p2, s2["analysis"], {nome: nome})
    if env.get("falhas"):
        raise FalhaDaEnvoltoria("; ".join(env["falhas"]))
    return dataclasses.replace(d2, malhas=dict(env["malhas"]), estribos=env.get("estribos"),
                               camada_externa=env.get("camada_externa") or "x")


def calcular(edificio, pavimento, va, comb_s1, comb_s2, gama_c: float, gama_reaterro: float,
             phi_mm: float, phi_pilar_mm: float | None = None) -> dict:
    """{"projeto", "resultado" (`analisar`), "dados" (geometria), "dados_s2"}."""
    p, dados, d2 = projeto(edificio, pavimento, va, comb_s1, comb_s2, gama_c, gama_reaterro, phi_mm, phi_pilar_mm)
    return dict(projeto=p, resultado=lv_motor.analisar(p), dados=dados, dados_s2=d2)


__all__ = ["FalhaDaEnvoltoria", "armadura_sapata2", "calcular", "dados_calculados", "de_servico", "falhas", "falhas_elu",
           "falhas_servico", "projeto"]
