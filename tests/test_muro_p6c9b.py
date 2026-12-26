"""P.6c9b: dimensionamento do muro integrado pelos esforços do modelo global (pórtico e etapas, combinações do gerador).

Oráculo [C] à mão, no muro do `test_muro_p6c9a` (H = 3,0; h = 0,4; B = 2,0; a = 0,3; t = 0,2; Rankine, γ = 18 kN/m³,
φ' = 30°, Ka = 1/3; q = 10 kPa; base sobre molas; L = 8 m): o topo é livre, o fuste é um balanço isostático, e a
combinação de ELU que mais flete o fuste é a com γf = 1,4 (critério `gama_f`) no empuxo e na sobrecarga (o peso
próprio e o peso do aterro não fletem o fuste reto):
    M_engaste = 1,4·6·2,6³/6 + 1,4·(10/3)·2,6²/2 = 40,3797 kN·m/m,
dentro da faixa da envoltória das faixas do muro (efeito de placa, ~1 %; teste do P.6c9a). A armadura do fuste na
face do aterro tem de cobrir As pela flexão simples com esse M (o mesmo cálculo do motor, NBR 6118, 17.2.2), com 3 %
de folga para a malha.
"""
from __future__ import annotations

import pytest

from estructo.fundacoes.muros import dimensionamento as dm
from estructo.fundacoes.muros import integrado as ig
from estructo.fundacoes.muros.motor import dimensionamento as md
from estructo.fundacoes.muros.motor.armadura import area_por_metro

from tests.test_muro_p6c9a import M_ENGASTE, _modelo, _segmento


@pytest.fixture(scope="module")
def caso():
    proj, ed, m, _snap, _res = _modelo(tamanho=0.25)
    return proj, ed, m, ig.esforcos_globais_do_muro(proj, ed, m)


def test_esforcos_globais_pelas_combinacoes_do_gerador(caso):
    proj, ed, m, por = caso
    assert {"ELU", "FREQUENTE", "QUASE_PERMANENTE", "RARA"} <= set(por)
    e = ig.esforcos_do_trecho(_segmento(proj, ed, m), por)
    a0 = e["fuste"]["combinacoes"]["ELU"]["amostras"][0]
    assert a0["y"] == pytest.approx(0.4)
    assert 0.995 * M_ENGASTE <= a0["M"] <= 1.03 * M_ENGASTE


def test_dimensiona_o_integrado_com_o_global(caso):
    proj, ed, m, por = caso
    r = dm.dimensionar_muro(ed, m, proj, esforcos_globais=por)
    assert r.erro is None, r.erro
    (et,) = r.etapas
    assert et.etapa == dm.ETAPA_GLOBAL
    assert ig.HIPOTESE in r.hipoteses and not any(h.startswith("muro isolado") for h in r.hipoteses)
    s = et.trecho
    g0 = md._ES.fuste(s)["geometria"][0]
    mt = s["materials"]
    fl = md.flexao_simples(md.gamma_n_balanco(g0["t"]) * M_ENGASTE, 1.0, g0["d"], mt["fck"], mt["fyk"], mt["gamma_c"],
                           mt["gamma_s"])
    as_mao = max(fl["As"], md.rho_min(mt["fck"], mt["fyk"], mt["gamma_c"], mt["gamma_s"]) * g0["t"])
    b = r.arranjo.fuste_aterro
    assert area_por_metro(b.diametro, b.espacamento) / 1e4 >= 0.97 * as_mao
    flex = next(c for c in et.checks if c["verificacao"] == "Flexão — face do aterro")
    assert flex["As_nec"] == pytest.approx(as_mao, rel=0.03)


def test_o_cache_da_armadura_automatica_nao_mistura_os_esforcos(caso):
    """O mesmo trecho com os esforços do global multiplicados por 3 pede mais aço no fuste: o cache da armadura
    automática (por trecho em JSON) separa os contextos de esforços de fora."""
    proj, ed, m, por = caso

    def vezes(k):
        return {nome: [[type(x)(x.casca_id, x.ocorrencia, x.parte, x.trecho, x.s, x.intervalo, k * x.n, k * x.m,
                                k * x.v) for x in lista] for lista in listas] for nome, listas in por.items()}
    a1 = dm.dimensionar_muro(ed, m, proj, esforcos_globais=por).arranjo.fuste_aterro
    a3 = dm.dimensionar_muro(ed, m, proj, esforcos_globais=vezes(3.0)).arranjo.fuste_aterro
    assert area_por_metro(a3.diametro, a3.espacamento) > area_por_metro(a1.diametro, a1.espacamento)
    a1b = dm.dimensionar_muro(ed, m, proj, esforcos_globais=por).arranjo.fuste_aterro
    assert a1b == a1
    assert md.ficha_esforcos() == 0                         # fora do contexto
    # a memória das candidatas (`_atende`, entre chamadas) guarda a ficha do contexto: candidata julgada com outros
    # esforços (o isolado, ou outro modelo global) não vale aqui
    from estructo.fundacoes.muros.motor import armadura_auto_muro as aam
    with md.esforcos_externos(lambda seg: ig.esforcos_do_trecho(seg, por)):
        f = md.ficha_esforcos()
        assert f > 0
        s = _segmento(proj, ed, m)
        aam._atende(s, "stem_soil", (10.0, 0.15, 0.0))
    assert any(k[-1] == f for k in aam._MEMO)


def test_muro_nao_integrado_recusa(caso):
    proj, ed, m, _por = caso
    m.integrado = False
    try:
        with pytest.raises(ig.ErroIntegrado, match="não está integrado"):
            ig.esforcos_globais_do_muro(proj, ed, m)
    finally:
        m.integrado = True


# --- D-34 do MuroCalc: γ por caso permanente; D-380: a base também com o console isolado -----------------------------
def test_combinacoes_por_grupo_a_mao():
    """3 permanentes (2³ = 8 escolhas de γ) × variáveis: nenhuma, ou uma principal com γq e a outra com γq·ψ0 ou fora
    (2 principais × 2) = 1 + 4 = 5 → 40 combinações; o caso sem tipo (vento) fica de fora."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    coef = cb.Coeficientes(1.4, 1.0, 1.4)
    combs = ig.combinacoes_por_grupo(["PP", "Empuxo", "Peso do aterro", "Sobrecarga no aterro", "Variável",
                                      "Vento 0°"], coef, (0.7, 0.6, 0.4))
    assert len(combs) == 40 and all(c.finalidade == cb.ELU for c in combs)
    alvo = {"PP": 1.4, "Empuxo": 1.4, "Peso do aterro": 1.0, "Sobrecarga no aterro": 1.4, "Variável": 1.4 * 0.7}
    assert any(dict(c.parcelas).keys() == alvo.keys()
               and all(dict(c.parcelas)[k] == pytest.approx(v) for k, v in alvo.items()) for c in combs)
    assert any(dict(c.parcelas) == {"PP": 1.0, "Empuxo": 1.0, "Peso do aterro": 1.0} for c in combs)
    assert not any("Vento 0°" in dict(c.parcelas) for c in combs)
    assert cm.TIPO_DO_CASO["Empuxo"] == cb.PERMANENTE


def test_combinacoes_por_grupo_com_os_casos_do_usuario():
    """D-469: 2 permanentes (PP e a do usuário, 2² = 4 escolhas de γ) × variáveis: nenhuma, a do projeto principal com a
    do usuário a 1,4·0,8 = 1,12 (ψ0 da garagem) ou fora, a do usuário principal com a do projeto a 1,4·0,5 = 0,70 ou
    fora = 5 → 20 combinações."""
    from estructo.analitico.contrato import CasoAnalise
    from estructo.fundacoes.blocos import cargas as cb
    casos = [CasoAnalise("PP", "ELU_vertical"), CasoAnalise("Variável", "ELU_vertical"),
             CasoAnalise("Jardim", "ELU_vertical", tipo=cb.PERMANENTE),
             CasoAnalise("Garagem", "ELU_vertical", tipo=cb.VARIAVEL, psi=(0.8, 0.7, 0.6))]
    combs = [dict(c.parcelas) for c in ig.combinacoes_por_grupo(casos, cb.Coeficientes(1.4, 1.0, 1.4), (0.5, 0.4, 0.3))]
    assert len(combs) == 20
    assert pytest.approx({"PP": 1.0, "Jardim": 1.4, "Variável": 1.4, "Garagem": 1.12}) in combs
    assert pytest.approx({"PP": 1.4, "Jardim": 1.0, "Variável": 0.70, "Garagem": 1.4}) in combs


def test_hipotese_da_coesao_diz_o_que_o_calculo_faz(caso):
    """c' = 15 kPa reduz o empuxo do muro isolado (D-206 do MuroCalc), e o texto diz isso; no integrado, é desprezada."""
    from estructo.fundacoes.muros import estabilidade as es
    from estructo.modelo import muros as mu
    proj, ed, m, _por = caso
    tr = es.trecho_do_muro(ed, m, mu.etapas_efetivas(ed, m)[-1], proj)
    tr["soil"].update(c=15.0, beta=0.0, layers=[])
    com, sem = (es.me._E.empuxo_trecho(tr, coesao=c)["total"]["Eh"] for c in (None, False))
    assert com < sem
    assert es.COESAO in es.hipoteses(m) and es.COESAO not in es.hipoteses_do_integrado(m)
    assert es.COESAO_INTEGRADO in es.hipoteses_do_integrado(m) and es.ISOLADO not in es.hipoteses_do_integrado(m)


def test_talao_com_gama_por_caso_e_o_pior_das_escolhas(caso):
    """Oráculo por força bruta (superposição linear dos casos do mesmo modelo): o M mínimo do talão na envoltória é o
    menor de todas as escolhas de γ de cada permanente (1,4 ou 1,0) e da sobrecarga (1,4 ou fora), e não fica acima do
    das combinações do gerador sozinhas."""
    import itertools
    from estructo.analitico import cargas, combinacoes as cm, portico
    from estructo.fundacoes.blocos import cargas as cb
    proj, ed, m, por = caso
    s = _segmento(proj, ed, m)
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    res = cm.resolver_casos(snap)
    perm = [c for c in ("PP", "Empuxo", "Peso do aterro", "Permanente") if c in res]
    mins = []
    for gs in itertools.product((1.4, 1.0), repeat=len(perm)):
        for q in (0.0, 1.4):
            parc = tuple(zip(perm, gs)) + ((("Sobrecarga no aterro", q),) if q else ())
            c = [cm.CombinacaoAnalise("X", cb.ELU, parc), cm.CombinacaoAnalise("F", cb.FREQUENTE, (("PP", 1.0),))]
            e = ig.esforcos_do_trecho(s, ig.esforcos_combinados(snap, res, c, m), com_isolado=False)
            mins.append(e["base"]["combinacoes"]["ELU"]["talao"]["M_min"])
    env = ig.esforcos_do_trecho(s, por, com_isolado=False)["base"]["combinacoes"]["ELU"]["talao"]["M_min"]
    assert env == pytest.approx(min(mins), rel=1e-9)
    coef, psi = cm.coeficientes_do_projeto(proj, ed)
    gerador, _ = cm.combinacoes([c.id for c in snap.casos], coef, psi)
    so_gerador = ig.esforcos_do_trecho(s, ig.esforcos_combinados(snap, res, gerador, m), com_isolado=False)
    assert env <= so_gerador["base"]["combinacoes"]["ELU"]["talao"]["M_min"] + 1e-9


def test_base_envolve_o_console_isolado(caso):
    """D-380: a ponta e o talão são a envoltória do modelo global e do console isolado do motor (que separa o empuxo da
    sobrecarga do peso dela, D-34); o fuste fica só com o global."""
    from estructo.fundacoes.muros.motor import esforcos as mes
    proj, ed, m, por = caso
    s = _segmento(proj, ed, m)
    so_global = ig.esforcos_do_trecho(s, por, com_isolado=False)
    isolado = mes.esforcos_trecho(s)
    env = ig.esforcos_do_trecho(s, por)
    for lado in ("ponta", "talao"):
        g, i, e = (x["base"]["combinacoes"]["ELU"][lado] for x in (so_global, isolado, env))
        assert e["M_max"] == max(g["M_max"], i["M_max"]) and e["M_min"] == min(g["M_min"], i["M_min"])
        assert abs(e["V"]) == max(abs(g["V"]), abs(i["V"]))
    assert env["fuste"]["combinacoes"]["ELU"]["amostras"] == so_global["fuste"]["combinacoes"]["ELU"]["amostras"]
    assert any("D-380" in h for h in env["hipoteses"])


def test_superpor_as_listas_do_muro_e_o_mesmo_que_combinar_o_modelo(caso):
    """A passagem das cascas para a direção do dimensionamento é linear: superpor as listas do muro por caso dá o
    mesmo que combinar o modelo inteiro (`combinacoes.combinar`) e tirar os esforços do muro depois."""
    from estructo.analitico import cargas, combinacoes as cm, esforcos_muro as esm, portico
    from estructo.fundacoes.blocos import cargas as cb
    proj, ed, m, _por = caso
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    res = cm.resolver_casos(snap)
    c = cm.CombinacaoAnalise("X", cb.ELU, (("PP", 1.4), ("Empuxo", 1.0), ("Peso do aterro", 1.4),
                                           ("Sobrecarga no aterro", 0.98)))
    (rapido,) = ig.esforcos_combinados(snap, res, [c], m)["ELU"]
    lento = esm.esforcos_do_muro(snap, cm.combinar(res, c).cascas, m)
    assert len(rapido) == len(lento) > 50
    for a, b in zip(rapido, lento):
        assert a.casca_id == b.casca_id
        assert (a.n, a.m, a.v) == pytest.approx((b.n, b.m, b.v), rel=1e-9, abs=1e-9)
