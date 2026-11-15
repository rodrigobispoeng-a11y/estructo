"""Tensão admissível pela sondagem e dimensão mínima da sapata.

Tensão admissível (soil.auto): parâmetros do solo de apoio pela sondagem do projeto
(correlacoes.parametros_apoio, zona de Df a Df + 2B) e equação geral de capacidade de carga
(bearing.capacidade) com a carga centrada, sem momentos nem forças horizontais:

    σadm = qult / FSg,   FSg = 3,00 (NBR 6122:2022, 6.2.1.1.1, Tabela 1, métodos analíticos)

qult é bruto, como a pressão comparada na análise (cargas, peso próprio e reaterro). Depende de
Df, B e L: é recalculada a cada mudança da sapata (atualizar).

Parâmetros do solo pela sondagem (soil.bearing_auto e soil.settlement_auto): o bloco bearing
(c, φ, γ, γsat e N.A. do solo de apoio, correlacoes.parametros_apoio) e o perfil de recalques
(E e ν por camada, correlacoes.camadas_recalque, e γ do solo escavado) são refeitos a cada
mudança de Df, B ou L, como a tensão admissível. Quando a sondagem não permite estimá-los, o bloco
fica vazio (verificações «Não verificado»): nada é preenchido por padrão. Desligados, os
parâmetros são os informados na página Solo e sondagem.

Dimensão mínima: busca iterativa, com B e L crescendo juntos a partir do contorno dos pilares
(balanços iguais em torno do centro da sapata), múltiplos do passo e ≥ 0,60 m (NBR 6122:2022,
7.7.1), até a pressão bruta máxima de base rígida em todas as combinações da natureza do limite
ficar ≤ limite e a área comprimida respeitar o mínimo (2/3 nas características, 1/2 nas de
cálculo; 7.6.2). Com soil.auto, o limite é recalculado em cada tentativa.
"""
from __future__ import annotations

import copy
import math

from . import bearing as bc
from . import correlacoes as co
from . import design as dz
from . import rules
from .contact import solve_contact

FSG = rules.FSG_ANALITICO
PASSO = .05
MINIMO = .60
MAXIMO = 30.


def _acima(v, passo):
    return round(math.ceil(v/passo - 1e-9)*passo, 10)


def tensao_admissivel(furo: dict, Df: float, B: float, L: float, fatores_profundidade: bool = False):
    """(resultado, avisos). resultado: dict(sigma, qult, c, phi, gamma, Nc, Nq, Ngama, q, texto)
    ou None com o motivo em avisos[0] quando os parâmetros não se estimam."""
    apoio, avisos = co.parametros_apoio(furo, Df, B, L, com_n=True)
    n_med = apoio.pop("n_medio", None)
    if apoio["c"] is None or apoio["phi"] is None or apoio["gamma"] is None:
        return None, ["Parâmetros do solo de apoio não estimados pela sondagem."] + avisos
    solo = bc.Solo(apoio["c"], apoio["phi"], apoio["gamma"], apoio["gamma_sat"], apoio["water_depth"],
                   fatores_profundidade, apoio["source"])
    try:
        cap = bc.capacidade(B, L, Df, solo, 1., 0., 0., 0., 0., rules.GAMMA_W)
    except ValueError as exc:
        return None, [str(exc)] + avisos
    sigma = cap.qult/FSG
    # comparação semiempírica (auditoria GEO-03): Teixeira (1996), σadm = 50 + 10·N kPa para
    # 5 ≤ N ≤ 20 (apud Cintra, Aoki e Albiero, 2011); acima de 1,5 vez o valor, aviso
    semi = ""
    if n_med is not None and 5 <= n_med <= 20:
        s_se = 50.+10.*n_med
        semi = f" Teixeira (1996), semiempírico: σadm ≈ 50 + 10·N = {co._f(s_se, 0)} kPa."
        if sigma > 1.5*s_se:
            avisos.append(f"σadm pela equação geral ({co._f(sigma, 0)} kPa) passa de 1,5 vez o valor semiempírico de "
                          f"Teixeira (1996), {co._f(s_se, 0)} kPa (N = {co._f(n_med, 1)}): confira a ruptura, o N.A. e "
                          "os parâmetros com ensaios antes de adotar.")
    analise = "drenada" if apoio["phi"] > 0 else "não drenada"
    f = co._f
    texto = (f"σadm = qult/FSg = {f(cap.qult, 1)}/{f(FSG)} = {f(sigma, 1)} kPa: equação geral, carga centrada, "
             f"B × L = {f(B)} × {f(L)} m, Df = {f(Df)} m, análise {analise} (c = {f(apoio['c'], 1)} kPa, "
             f"φ = {f(apoio['phi'], 1)}°, γ = {f(apoio['gamma'], 1)} kN/m³; Nc = {f(cap.Nc)}, Nq = {f(cap.Nq)}, "
             f"Nγ = {f(cap.Ngama)}); FSg da NBR 6122:2022, Tabela 1.{semi} {apoio['source']}")
    return dict(sigma=sigma, qult=cap.qult, c=apoio["c"], phi=apoio["phi"], gamma=apoio["gamma"],
                Nc=cap.Nc, Nq=cap.Nq, Ngama=cap.Ngama, q=cap.q, texto=texto[:1000]), avisos


def _motivo_sem_sondagem(project):
    if project.get("boring") is None:
        return "importe ou digite a sondagem"
    if project["footing"].get("depth") is None:
        return "informe a cota de apoio Df"
    return ""


def parametros_sondagem(project: dict):
    """(bearing, motivo, avisos): bloco bearing do solo de apoio pela sondagem para Df, B e L
    atuais (depth_factors mantido do bloco atual) ou (None, motivo, avisos)."""
    motivo = _motivo_sem_sondagem(project)
    if motivo:
        return None, motivo[0].upper() + motivo[1:] + ".", []
    f, furo = project["footing"], project["boring"]
    try:
        apoio, avisos = co.parametros_apoio(furo, f["depth"], f["B"], f["L"])
    except ValueError as exc:
        return None, str(exc), []
    if apoio["c"] is None or apoio["phi"] is None or apoio["gamma"] is None:
        return None, "Parâmetros do solo de apoio não estimados pela sondagem.", avisos
    b = project.get("bearing")
    apoio["depth_factors"] = bool(b and b.get("depth_factors"))
    if b and b.get("adhesion_factor") is not None:     # critério do projeto mantido no modo automático
        apoio["adhesion_factor"] = b["adhesion_factor"]
    apoio["source"] = str(apoio["source"])[:1000]
    return apoio, "", avisos


def perfil_sondagem(project: dict):
    """(settlement, motivo, avisos): perfil de recalques pela sondagem, de Df até o fim do furo,
    com o γ médio do solo escavado (0 a Df); recalque e distorção admissíveis e profundidade de
    influência mantidos do bloco atual (ou os padrões). (None, motivo, avisos) se não se estima."""
    from .project import new_settlement
    motivo = _motivo_sem_sondagem(project)
    if motivo:
        return None, motivo[0].upper() + motivo[1:] + ".", []
    Df, furo = project["footing"]["depth"], project["boring"]
    try:
        camadas, avisos = co.camadas_recalque(furo, Df)
        lista, _ = co.trechos(furo, Df)
    except ValueError as exc:
        return None, str(exc), []
    camadas = [dict(c, top=max(c["top"], Df)) for c in camadas if c["bottom"] > Df + 1e-9]
    if not camadas:
        return None, "A sondagem não alcança a cota de apoio.", avisos
    if any(c["E"] is None or c["nu"] is None for c in camadas):
        return None, "E ou ν de alguma camada abaixo de Df não estimado pela sondagem.", avisos
    s = copy.deepcopy(project.get("settlement") or new_settlement())
    acima = [(min(t.base, Df) - t.topo, t.props.gamma) for t in lista if t.topo < Df - 1e-9]
    if Df <= 1e-9:
        s["relief_unit_weight"] = 0.
    elif acima and all(g is not None for _, g in acima) and sum(e for e, _ in acima) >= Df - 1e-6:
        s["relief_unit_weight"] = round(sum(e*g for e, g in acima)/Df, 2)
    s.update(layers=camadas, source=f"Sondagem {furo['name']} com correlações do NSPT (aba Sondagem SPT); "
             f"{furo['source']}"[:1000])
    return s, "", avisos


def atualizar(project: dict) -> dict:
    """Com soil.bearing_auto e soil.settlement_auto, refaz os blocos bearing e settlement pela
    sondagem (None quando não se estimam). Com soil.auto, recalcula soil.limit e soil.source pela sondagem para Df, B e L atuais (o
    limite passa a ser admissível, natureza característica). Sem sondagem ou Df, ou sem parâmetros,
    o limite fica 0 (não informado) e a fonte diz o motivo. Altera e devolve o próprio projeto."""
    soil = project.get("soil") or {}
    if soil.get("bearing_auto"):
        project["bearing"] = parametros_sondagem(project)[0]
    if soil.get("settlement_auto"):
        project["settlement"] = perfil_sondagem(project)[0]
    if not soil.get("auto"):
        return project
    soil.update(mode="Admissível", nature="Característica")
    f, furo = project["footing"], project.get("boring")
    if furo is None:
        soil.update(limit=0., source="Tensão admissível pela sondagem: importe ou digite a sondagem.")
        return project
    if f.get("depth") is None:
        soil.update(limit=0., source="Tensão admissível pela sondagem: informe a cota de apoio Df.")
        return project
    b = project.get("bearing")
    try:
        res, avisos = tensao_admissivel(furo, f["depth"], f["B"], f["L"], bool(b and b.get("depth_factors")))
    except ValueError as exc:
        res, avisos = None, [str(exc)]
    if res is None:
        soil.update(limit=0., source=f"Tensão admissível pela sondagem não calculada: {avisos[0]}"[:1000])
    else:
        soil.update(limit=round(res["sigma"], 1), source=res["texto"])
    return project


def _contorno_pilares(project):
    """Largura e comprimento mínimos que contêm os pilares, simétricos em torno do centro."""
    bx = by = 0.
    for c in project["columns"]:
        p = dz.pilar_de(c)
        bx = max(bx, 2*(abs(p.x) + p.bx/2))
        by = max(by, 2*(abs(p.y) + p.by/2))
    return bx, by


def dimensao_minima(project: dict, passo: float = PASSO, minimo: float = MINIMO, maximo: float = MAXIMO):
    """(proposta, tentativas, motivo). proposta: dict(B, L, limite, q_max, combinacao, area) ou
    None; tentativas: lista de dict(B, L, limite, q_max, combinacao, area, ok) na ordem da busca."""
    from . import analysis as an
    from .project import validate
    soil = project["soil"]
    if not soil.get("auto") and not (soil["limit"] > 0 and str(soil["source"]).strip()):
        return None, [], "Informe a tensão admissível (limite e fonte) na página Solo e sondagem."
    natureza = soil["nature"]
    casos = [c for c in project["cases"] if c["nature"] == natureza]
    if not casos:
        return None, [], f"Nenhuma combinação de natureza {natureza.lower()}, a do limite do solo."
    area_min = 2/3 if natureza == "Característica" else .5
    bx, by = _contorno_pilares(project)
    tentativas, vistos, motivo = [], set(), ""
    t = passo/2
    while True:
        B, L = _acima(max(minimo, bx + 2*t), passo), _acima(max(minimo, by + 2*t), passo)
        t = round(t + passo/2, 10)
        if max(B, L) > maximo + 1e-9:
            return None, tentativas, f"Sem solução até {maximo:.0f} m. {motivo}".strip()
        if (B, L) in vistos:
            continue
        vistos.add((B, L))
        p = copy.deepcopy(project)
        p["footing"].update(B=B, L=L)
        atualizar(p)
        try:
            validate(p)
        except ValueError as exc:
            motivo = f"{B:.2f} × {L:.2f} m: {exc}"
            continue
        lim = p["soil"]["limit"]
        if not lim > 0:
            return None, tentativas, p["soil"]["source"]
        pior, ok = None, True
        for case in casos:
            force, _ = an.resultant(p, case["id"])
            W, falta = an._peso_reaterro(p, case)
            if W is None:
                return None, tentativas, f"Pressão bruta sem o peso do reaterro: {falta}"
            try:
                c0 = solve_contact(B, L, force["N"], force["Mx"], force["My"])
                cw = solve_contact(B, L, force["N"] + W, force["Mx"], force["My"])
            except ValueError as exc:
                ok, pior = False, (math.inf, case["id"], 0.)
                motivo = f"{B:.2f} × {L:.2f} m: {case['id']}: {exc}"
                break
            if pior is None or cw.qmax > pior[0]:
                pior = (cw.qmax, case["id"], c0.ratio)
            if cw.qmax > lim + 1e-9 or c0.ratio < area_min - 1e-12:
                ok = False
        tentativas.append(dict(B=B, L=L, limite=lim, q_max=pior[0], combinacao=pior[1], area=pior[2], ok=ok))
        if ok:
            return dict(B=B, L=L, limite=lim, q_max=pior[0], combinacao=pior[1], area=pior[2]), tentativas, ""
