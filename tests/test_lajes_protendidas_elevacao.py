"""LP.6b: elevação dos cabos das lajes protendidas e cortes das ancoragens na prancha. Oráculos à mão: os pontos
notáveis e as distâncias de perfis montados no próprio teste, a escala vertical distorcida (1:20 sobre 1:50 = 2,5×) e
a contagem de placas das pontas (pontas × cordoalhas) e as placas a 8 cm."""
from __future__ import annotations

import pytest

from estructo.lajes import elevacao_cabos as el


def test_pontos_notaveis_pontas_retos_e_extremos():
    """Cabo de 10 m: reto a 10 cm até 0,5 m, baixo 4 a 2,5 m, alto 16 a 5 m, baixo 4 a 7,5 m, reto de 9,5 m ao fim.
    Notáveis à mão: 0 (ponta), 0,5 (fim do reto), 2,5, 5, 7,5, 9,5 (início do reto), 10 (ponta). Distâncias: 50, 200,
    250, 250, 200, 50 cm."""
    perfil = [(0.0, 10.0), (0.25, 10.0), (0.5, 10.0), (1.5, 6.0), (2.5, 4.0), (3.5, 6.0), (5.0, 16.0), (6.5, 6.0),
              (7.5, 4.0), (8.5, 6.0), (9.5, 10.0), (9.75, 10.0), (10.0, 10.0)]
    pn = el.pontos_notaveis(perfil)
    assert [(p.s, p.altura, p.tipo) for p in pn] == [
        (0.0, 10.0, "PONTA"), (0.5, 10.0, "RETO"), (2.5, 4.0, "BAIXO"), (5.0, 16.0, "ALTO"), (7.5, 4.0, "BAIXO"),
        (9.5, 10.0, "RETO"), (10.0, 10.0, "PONTA")]
    assert el.distancias(pn) == pytest.approx([50, 200, 250, 250, 200, 50])


def test_patamar_no_meio_vale_pelo_ponto_do_meio_e_cabo_sem_reto():
    """Patamar baixo de 1 a 2 m (4 cm): um ponto só, em 1,5 m. Sem trecho reto nas pontas: só as pontas e o baixo."""
    pn = el.pontos_notaveis([(0.0, 10.0), (1.0, 4.0), (2.0, 4.0), (3.0, 10.0)])
    assert [(p.s, p.altura, p.tipo) for p in pn] == [(0.0, 10.0, "PONTA"), (1.5, 4.0, "BAIXO"), (3.0, 10.0, "PONTA")]
    assert [p.tipo for p in el.pontos_notaveis([(0.0, 8.0), (4.0, 8.0)])] == ["PONTA", "PONTA"]


def _pav():
    from tests.test_lajes_protendidas_prancha import _pavimento_com_cabos
    return _pavimento_com_cabos()


def test_grupos_de_cabos_iguais_com_apoios_e_espessura():
    """Os 4 cabos da RPU 5 (13 m, mesmo perfil) num grupo «F5 (4X)»; o avulso F9 sozinho. A laje do exemplo tem
    10 cm; os pilares P6 e P7 atravessados ficam no lugar da viga em que estão."""
    _proj, ed, pav, r = _pav()
    gs = el.grupos(ed, pav)
    assert [g.rotulo for g in gs] == ["F5 (4X)", "F9 (1X)"]
    g5 = gs[0]
    assert g5.comprimento == pytest.approx(13.0)
    assert g5.espessuras == [pytest.approx((0.0, 13.0, 10.0))]
    # as mesmas estações da planta (pedido de 06/12/2026): pontas, 0,5 m delas e de metro em metro. Perfil linear do
    # exemplo, à mão: 10 em 0, 4 em 3,25, 16 em 6,5 → 0,5 m: 10 − 6·0,5/3,25 = 9,08; 1,5: 7,23; 3,5: 4 + 12·0,25/3,25 =
    # 4,92; 6,5: 16
    assert [p.s for p in g5.notaveis] == pytest.approx([0.0, 0.5, *[1.5 + i for i in range(12)], 13.0])
    alt = {round(p.s, 2): p.altura for p in g5.notaveis}
    assert (alt[0.5], alt[1.5], alt[3.5], alt[6.5]) == (9.1, 7.2, 4.9, 16.0)
    assert {a.nome for a in g5.apoios if a.tipo == "Pilar"} == {"P6", "P7"}
    # «Altura da laje na RPU» manda: 25 cm nos primeiros 5 m
    r.alturas = [(0.0, 5.0, 0.25)]
    e = el.grupos(ed, pav)[0].espessuras
    assert e[0] == pytest.approx((0.0, 5.0, 25.0)) and e[-1][2] == pytest.approx(10.0)


def test_ancoragens_para_corte_por_feixe():
    """RPU 5 (2 m de largura, 4 cabos de 2 cordoalhas, ativa no início e passiva no fim, cabo a 10 cm na ponta): um caso
    de feixe de 2 por tipo, 4 pontas, 8 placas, faixa 200/4 = 50 cm. O F9 avulso (6 cordoalhas, cabo a 8 cm): 1 ponta,
    6 placas, faixa de 1 m. Ativa antes da passiva; dentro do tipo, pela espessura e pela altura."""
    _proj, ed, pav, _r = _pav()
    cs = el.ancoragens_para_corte(ed, pav)
    assert [(c.tipo, c.espessura, c.altura, c.cordoalhas, c.quantidade, c.placas, c.faixa) for c in cs] == [
        ("Ativa", 10.0, 8.0, 6, 1, 6, 100.0), ("Ativa", 10.0, 10.0, 2, 4, 8, 50.0),
        ("Passiva", 10.0, 8.0, 6, 1, 6, 100.0), ("Passiva", 10.0, 10.0, 2, 4, 8, 50.0)]


def test_placas_em_pe_numa_linha_a_8_cm():
    """Regra do Eng. Rodrigo (06/12/2026): em laje as placas ficam em pé, lado a lado numa linha. Feixe de 4 numa faixa
    de 50 cm: largura mínima 3 × 8 + 2 × 20 = 64 > 50 → faixa de 64, placas em 20, 28, 36, 44. Feixe de 2 na faixa de
    50: 21 e 29."""
    from estructo.aplicacoes import elevacao_cabos_desenho as ecd
    an4 = el.AncoragemNoCorte("Ativa", 20.0, 10.0, 4, 2, 50.0)
    assert ecd.zs_das_placas(an4) == ([20.0, 28.0, 36.0, 44.0], 64.0)
    assert ecd.zs_das_placas(el.AncoragemNoCorte("Ativa", 20.0, 10.0, 2, 1, 50.0)) == ([21.0, 29.0], 50.0)
    m = ecd.modelo_da_ponta(an4)
    assert {a["deitada"] for a in m["ancoragens"]} == {False}
    assert {a["y"] for a in m["ancoragens"]} == {10.0}


def test_documento_da_elevacao_e_dos_cortes():
    from estructo.aplicacoes import elevacao_cabos_desenho as ecd
    from estructo.desenho import saida_folha as sf
    _proj, ed, pav, _r = _pav()
    doc = ecd.documento(ed, pav, 50, 20)
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]
    titulos = [t for t in textos if t.altura_texto == 4.0]
    assert titulos[0].texto.endswith("Elevação dos cabos (cm)")               # títulos com 4 mm (27/11)
    # um feixe de 2 e um de 6: a vista frontal de cada um e, ao lado, o «Det. Fretagem» da ativa e da passiva
    assert [t.texto for t in titulos[1:]] == ["Vista frontal", "2 cordoalhas", "Det. Fretagem", "ativa",
                                              "Det. Fretagem", "passiva", "Vista frontal", "6 cordoalhas",
                                              "Det. Fretagem", "ativa", "Det. Fretagem", "passiva"]
    assert "(ancoragem ativa e passiva)" in {t.texto for t in textos}
    assert "(ESCALA H 1:50, V 1:20)" in {t.texto for t in textos}
    # a escala vai à folha (o nível 251 é o da tarja «Desenho fora do projeto», que a folha tira)
    from estructo.desenho import folha as fl
    assert "(ESCALA H 1:50, V 1:20)" in {o.anotacao.texto for o in fl.na_folha(doc).objetos if o.anotacao is not None}
    assert {"F5 (4X)", "F9 (1X)"} <= {t.texto for t in textos}
    # escala vertical distorcida: 1 cm de altura real = 1/20 cm de papel; no documento a 1:50, 0,01 m × 50/20 = 0,025 m.
    # A estação de 6,5 m (16 cm) fica 0,40 m acima do fundo; a de 3,5 m (4,92 cm), 0,123 m: diferença 0,277 m
    def y_em(x):
        return next(o.primitiva.pontos[0][1] for o in doc.objetos if o.nivel == ecd.N_COTAS and o.primitiva is not None
                    and o.primitiva.tipo == "Círculo" and abs(o.primitiva.pontos[0][0] - x) < 1e-6)
    assert y_em(6.5) - y_em(3.5) == pytest.approx((16.0 - 4.0 - 12.0 * 0.25 / 3.25) * 0.025, abs=1e-3)
    # cadeia das distâncias nas estações da planta: 50, 12 × 100, 50 no F5; 50, 3 × 100, 50 no F9
    dist = [t.texto for t in textos if any(o.anotacao is t and o.nivel == ecd.N_COTAS for o in doc.objetos)]
    assert dist.count("100") == 12 + 3 and dist.count("50") == 4
    # a ponta de 90 cm da ativa (início da RPU 5; no F9 a ativa também), com a cota na cadeia
    assert dist.count("90") == 2
    assert ecd.colisoes(doc) == []
    assert sf.categoria_do_nivel(dict(ecd.NIVEIS_ELEVACAO)[ecd.N_CABO]) == "ferro"
    assert sf.categoria_do_nivel(dict(ecd.NIVEIS_ELEVACAO)[ecd.N_PILAR]) == "pilar"
    assert doc.aplicacao["tipo"] == "elevacao_cabos_laje" and len(doc.aplicacao["cortes"]) == 4
    # quantidades da fretagem: feixe de 2 → 3 U e 4 transversais por ponta, × 4 pontas
    c2 = next(c for c in doc.aplicacao["cortes"] if c["cordoalhas"] == 2 and c["tipo"] == "Ativa")
    assert (c2["grampos"], c2["transversais"]) == (12, 16)
    # a placa em pé (13 cm) não cabe na laje de 10 cm do exemplo: aviso
    assert all(f["avisos"] for f in doc.aplicacao["frontais"])
    # vista frontal só com o feixe e 20 cm de cada lado (pedido de 06/12/2026): 2 → 8 + 40 = 48; 6 → 40 + 40 = 80
    assert [(f["cordoalhas"], f["faixa"]) for f in doc.aplicacao["frontais"]] == [(2, 48.0), (6, 80.0)]


def test_detalhar_gera_planta_e_elevacao_dos_cabos():
    from estructo.aplicacoes import detalhar as dt
    proj, ed, pav, _r = _pav()
    docs, _avisos = dt.gerar(proj, ed, ("cabos_lajes",), grelhas={})
    assert [d.aplicacao["tipo"] for d in docs] == ["cabos_laje", "elevacao_cabos_laje"]
    assert all(d.pavimento_id == pav.id for d in docs)
    assert ("armadura_laje", "elevacao_cabos_laje") in dt.DETALHES_DO_TIPO["cabos_lajes"]


def test_sem_perfil_nao_ha_elevacao():
    from estructo.aplicacoes import elevacao_cabos_desenho as ecd
    _proj, ed, pav, _r = _pav()
    for c in pav.cabos_laje:
        c.alturas = []
    assert ecd.documento(ed, pav) is None
