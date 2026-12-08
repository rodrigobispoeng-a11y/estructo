"""Detalhe de pilares no modelo do escritório (DXF «DET-PILARES», Eng. Rodrigo, 15/11/2026; o DXF fica só na pasta
privada do projeto). Oráculo: as medidas tiradas à mão do modelo, em cm de papel, anotadas em cada teste
(`docs/desenho/MODELO-DETALHE-PILARES.md`), e o pedido «não pode haver sobreposições de textos e de detalhes»."""
import math

import pytest

from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.pilares import armacao as ar


def _p7():
    """Pilar como o P7 do modelo: 120 × 25, 12 φ16, estribo φ6.3 c/18, lances de 306 (lance 4 do modelo)."""
    ls = [ar.LanceArmacao("TIPO 1", 0, 2.80, 1.20, 0.25, 12, 16.0, 6.3, 0.18, arranjo=(6, 2)),
          ar.LanceArmacao("TIPO 2", 2.80, 5.86, 1.20, 0.25, 12, 16.0, 6.3, 0.18, arranjo=(6, 2)),
          ar.LanceArmacao("TIPO 3", 5.86, 8.92, 1.20, 0.25, 12, 16.0, 6.3, 0.18, arranjo=(6, 2))]
    arm = ar.armar_pilar(ls, fck=30.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.60,
                         aco_estribo="CA-50")
    return ls, arm


def _p26(B=0.30, H=0.14):
    """Pilar como o P26 do modelo: 30 × 14, 4 φ10, estribo φ5 c/12, três lances."""
    ls = [ar.LanceArmacao("TERREO", 0, 1.10, B, H, 4, 10.0, 5.0, 0.12, arranjo=(2, 2)),
          ar.LanceArmacao("SUPERIOR", 1.10, 4.65, B, H, 4, 10.0, 5.0, 0.12, arranjo=(2, 2)),
          ar.LanceArmacao("COBERTURA", 4.65, 8.0, B, H, 4, 10.0, 5.0, 0.12, arranjo=(2, 2))]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.0, embutimento_arranque=0.66)
    return ls, arm


def _textos(doc):
    m = doc.escala / 100.0
    return [(o.nivel, o.anotacao.texto, o.anotacao.altura_texto, math.degrees(o.anotacao.angulo),
             (o.anotacao.pontos[0][0] / m, o.anotacao.pontos[0][1] / m))
            for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def test_lance_isolado_um_documento_por_lance_com_o_titulo_do_modelo():
    ls, arm = _p7()
    docs = pdt.documentos("P7", ls, arm, nivel_base="FUND", cobrimento=0.025, modelo=pdt.MODELO_LANCE,
                          escala_elevacao=50, aco_estribo="CA-50")
    assert [d.nome for d in docs] == ["P7 Lance 1", "P7 Lance 2", "P7 Lance 3"]
    for d in docs:
        assert d.aplicacao["formato"] == "tqs" and d.escala == 50 and d.aplicacao["escala_secao"] == 25
        titulos = [t for t in _textos(d) if t[0] == pdt.N_TITULO]
        assert [t[1] for t in titulos] == [d.nome]
        assert titulos[0][2] == pytest.approx(4.0)          # título de 0,4 cm de papel no modelo


def test_prumada_um_documento_com_alturas_de_texto_do_modelo():
    ls, arm = _p26()
    docs = pdt.documentos("P26", ls, arm, nivel_base="TOPO_FUN", cobrimento=0.025)
    assert len(docs) == 1 and docs[0].nome == "P26"
    t = _textos(docs[0])
    assert [x[1] for x in t if x[0] == pdt.N_TITULO] == ["P26 Lances 1 - 3"]
    nomes = {x[1]: x[2] for x in t if x[0] == pdt.N_INDICACAO}
    # no P26 do modelo: nomes dos níveis com 0,3; pé-direito 0,25; chamadas 0,2
    assert nomes["TOPO_FUN"] == nomes["COBERTURA"] == pytest.approx(3.0)
    assert [x[2] for x in t if x[1] == "355"] == pytest.approx([2.5])
    assert set(round(x[2], 6) for x in t if x[1] == "C/12") == {2.0}


def test_secao_retangular_com_a_maior_dimensao_na_horizontal():
    # 14 × 30 lançado em pé: a cota de 30 sai deitada (0°) e a de 14 em pé (90°), como no P26
    ls, arm = _p26(B=0.14, H=0.30)
    doc = pdt.documentos("P26", ls, arm, nivel_base="TOPO_FUN", cobrimento=0.025)[0]
    angs = {x[1]: x[3] for x in _textos(doc) if x[1] in ("30", "14")}
    assert angs["30"] % 360 == pytest.approx(0.0) and angs["14"] % 360 == pytest.approx(90.0)


def test_croqui_do_estribo_120_graus_e_o_angulo_do_p13():
    # P7: lado curto 20 cm a 1:25 = 0,8; φ6.3 → r = 2,5 φ = 1,575 cm = 0,063; projeção do trecho reto
    # (0,8 − 0,063) × cos 60° = 0,369 < 0,4 → 120°
    pts, arcos, (_o, th) = pdt.croqui_estribo(4.6, 0.8, 0.063, 7.0 / 25, em_pe=False)
    assert th == pytest.approx(120.0)
    assert [a[0] for a in arcos] == [1, 5]               # arcos só no V e no canto de cima à esquerda
    # P13: lado de 30 cm = 1,2; φ8 → r = 0,08; (1,2 − 0,08) × 0,5 = 0,56 > 0,4 → acos(−0,4/1,12) = 110,925°
    _p, _a, (_o, th) = pdt.croqui_estribo(4.6, 1.2, 0.08, 8.0 / 25)
    assert th == pytest.approx(110.925, abs=1e-3)
    assert pdt.gancho_cm(5.0) == 7.0 and pdt.gancho_cm(8.0) == 8.0


def test_texto_da_faixa_em_duas_linhas_como_no_p7():
    # P7 lance 4 do modelo: «N2 4XN3» a −0,06 da linha da faixa e «17 ø 6.3 C/18» a +0,24 (0,3 entre as bases).
    # Mudado a pedido do Eng. Rodrigo (22/11/2026, 20h57: «verifique os espaçamentos dos textos em relação às linhas de
    # ferro e linhas de cota da faixa para não ficarem tão próximas»): 1,2 mm livres de cada lado, letras de 0,2 →
    # bases a −0,12 e +0,32, 0,44 entre elas
    ls, arm = _p7()
    doc = pdt.documentos("P7", ls, arm, nivel_base="FUND", cobrimento=0.025, modelo=pdt.MODELO_LANCE,
                         escala_elevacao=50, aco_estribo="CA-50")[1]
    t = [x for x in _textos(doc) if x[3] == pytest.approx(90.0)]
    xa = {x[4][0] for x in t if x[1] in ("N2", "4XN3")}
    xb = max(x[4][0] for x in t if x[1] == "C/18")          # o da faixa é o mais à direita (o outro é do croqui)
    assert len(xa) == 1
    assert xb - xa.pop() == pytest.approx(pdt.FAIXA_B - pdt.FAIXA_A) == pytest.approx(0.44)


def test_camadas_cores_hachura_solida_e_simbolo_de_diametro_no_dxf():
    from estructo.desenho import saida_folha as sf
    ls, arm = _p7()
    doc = pdt.documentos("P7", ls, arm, nivel_base="FUND", cobrimento=0.025, modelo=pdt.MODELO_LANCE,
                         escala_elevacao=50, aco_estribo="CA-50")[0]
    dxf = sf.dxf_da_vista(doc)
    cores = {ly.dxf.name: ly.dxf.color for ly in dxf.layers}
    for nome, cor in (("FERRO", 160), ("FERROLONG", 4), ("LINHACOTA", 3), ("TEXTARM", 50), ("INDICACAO", 1),
                      ("HACHURA", 9), ("TITULOS", 124)):
        assert cores.get(nome) == cor, nome
    msp = dxf.modelspace()
    assert not list(msp.query("HATCH"))
    assert list(msp.query('SOLID[layer=="HACHURA"]'))
    textos = [e.dxf.text for e in msp.query("TEXT")]
    assert "%%c 16" in textos and not any("ø" in x for x in textos)


def test_criterios_do_detalhamento_com_os_padroes_do_modelo():
    from estructo import criterios as cr
    padroes = {c.chave: c.padrao for c in cr.CATALOGO if c.chave.startswith("pilares_")}
    assert padroes["pilares_modelo_detalhamento"] == pdt.MODELO_PRUMADA
    assert padroes["pilares_posicao_estribo"] == pdt.ESTRIBO_ABAIXO
    assert padroes["pilares_escala_secao"] == "1:25" and padroes["pilares_escala_elevacao"] == "1:50"   # EO.5 (D-1352)


def test_multiplicador_dos_pilares_iguais_ao_lado_do_titulo_sem_cruzar():
    ls, arm = _p26()
    doc = pdt.documentos("P26=P27", ls, arm, nivel_base="TOPO_FUN", cobrimento=0.025, vezes=2)[0]
    t = _textos(doc)
    tit = next(x for x in t if x[0] == pdt.N_TITULO)
    nx = next(x for x in t if x[1] == "2X")
    assert nx[4][1] == pytest.approx(tit[4][1])
    assert nx[4][0] == pytest.approx(tit[4][0] + pdt.avanco(tit[1], pdt.T_TITULO))
    assert pdt.sobreposicoes(doc) == []


@pytest.mark.parametrize("modelo", pdt.MODELOS)
@pytest.mark.parametrize("posicao", pdt.POSICOES_ESTRIBO)
def test_nenhuma_sobreposicao_nos_pilares_do_edificio_modelo(modelo, posicao):
    from estructo.aplicacoes import pilares_do_modelo as pm
    from tools.exemplo_3d import projeto_exemplo
    e = projeto_exemplo().edificios[0]
    docs, _av = pm.documentos(e, detalhe={"modelo": modelo, "posicao_estribo": posicao, "escala_secao": 25,
                                          "escala_elevacao": 35})
    tqs = [d for d in docs if (d.aplicacao or {}).get("formato") == "tqs"]
    assert tqs
    erros = [f"{d.nome}: {x}" for d in tqs for x in pdt.sobreposicoes(d)]
    assert erros == []


def test_o_conferidor_acha_uma_sobreposicao_de_proposito():
    ls, arm = _p26()
    doc = pdt.documentos("P26", ls, arm, nivel_base="TOPO_FUN", cobrimento=0.025)[0]
    a = next(o for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "COBERTURA")
    b = next(o for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "SUPERIOR")
    b.anotacao.pontos = list(a.anotacao.pontos)
    assert any("COBERTURA" in x and "SUPERIOR" in x for x in pdt.sobreposicoes(doc))


def test_prumada_maior_que_a_folha_se_divide_em_trechos_de_lances():
    ls, arm = _p26()
    inteira = pdt.documentos("P26", ls, arm, nivel_base="TOPO_FUN", cobrimento=0.025)[0]
    m = inteira.escala / 100.0
    cx = pdt.caixa_de(inteira.objetos, m)
    h = (cx[3] - cx[1]) / m
    docs = pdt.documentos("P26", ls, arm, nivel_base="TOPO_FUN", cobrimento=0.025, altura_max_cm=h - 1.0)
    assert len(docs) == 2 and [d.nome for d in docs] == ["P26 Lances 1 - 2", "P26 Lances 3 - 3"]
    for d in docs:
        c = pdt.caixa_de(d.objetos, m)
        assert (c[3] - c[1]) / m <= h - 1.0
        assert pdt.sobreposicoes(d) == []
    # o segundo trecho começa no nível do topo do primeiro
    assert any(t[1] == "SUPERIOR" for t in _textos(docs[1]))


def test_textos_do_estribo_e_dos_grampos_no_nivel_de_armacao():
    """16/11/2026 (paleta de tela das referências: textos dos ferros amarelos): as medidas e as chamadas do croqui do
    estribo e dos grampos ficam em «Textos de armação», fora de «Cotas e textos»; no DXF do escritório continuam na
    camada TEXTARM, como antes."""
    from estructo.desenho import saida_folha as sf
    ls, arm = _p7()
    doc = pdt.documentos("P7", ls, arm, nivel_base="FUND", cobrimento=0.025, modelo=pdt.MODELO_LANCE,
                         escala_elevacao=50, aco_estribo="CA-50")[0]
    assert (pdt.N_TEXTOS_ARMACAO, "Textos de armação") in [(n.numero, n.nome) for n in doc.niveis]
    armacao = [t[1] for t in _textos(doc) if t[0] == pdt.N_TEXTOS_ARMACAO]
    assert any(t.startswith("C=") for t in armacao)                    # a chamada do estribo («C/18 C=...»)
    cotas = [t[1] for t in _textos(doc) if t[0] == pdt.N_TEXTOS]
    assert "1:50" in cotas                                             # a escala e as cotas ficam onde estavam
    msp = sf.dxf_da_vista(doc).modelspace()
    for e in msp.query("TEXT"):
        if e.dxf.text in armacao:
            assert e.dxf.layer == "TEXTARM"


def _marcas(doc):
    return sorted({o.ferro.marca for o in doc.objetos if o.ferro is not None})


def test_lance_isolado_numera_cada_lance_e_a_prumada_numera_o_pilar():
    """D-418 (Eng. Rodrigo, 19/11/2026): detalhado por lance, cada lance tem a sua numeração, como no modelo (P7 Lance 4:
    N1 as 12 φ16, N2 o estribo, N3 o grampo); em prumada única, os ferros são numerados por pilar (P26: N1 o arranque)."""
    ls, arm = _p7()
    docs = pdt.documentos("P7", ls, arm, nivel_base="FUND", cobrimento=0.025, modelo=pdt.MODELO_LANCE,
                          escala_elevacao=50, aco_estribo="CA-50")
    for d in docs:
        ferros = {o.ferro.marca: o.ferro for o in d.objetos if o.ferro is not None}
        assert _marcas(d)[0] == 1
        assert ferros[1].uso != "estribo"                    # N1 é a longitudinal (ou o arranque, no lance 1)
        estribo = min(m for m, f in ferros.items() if f.tipo == "estribo")
        assert all(f.uso != "estribo" for m, f in ferros.items() if m < estribo)
    assert _marcas(docs[1]) == _marcas(docs[2])                   # lances iguais, numeração igual em cada folha
    ls, arm = _p26()
    (doc,) = pdt.documentos("P26", ls, arm, nivel_base="TOPO_FUN", cobrimento=0.025, aco_estribo="CA-60")
    assert _marcas(doc) == sorted(p.numero for p in arm.posicoes)          # a numeração do pilar inteiro
    assert arm.posicoes[0].tipo == "arranque" and arm.posicoes[0].numero == 1


@pytest.mark.parametrize("modelo", pdt.MODELOS)
def test_titulo_alinhado_a_esquerda_e_afastado_da_moldura(modelo):
    """Pedido do Eng. Rodrigo (23/11/2026): título alinhado à esquerda e afastado da linha de cima da moldura.
    Oráculo à mão: base do título 0,3 à direita da esquerda da moldura; letras de 0,4 com 0,4 livres até a linha de
    cima, então a linha fica 0,4 + 0,4 = 0,8 acima da base do título."""
    ls, arm = _p7()
    d = pdt.documentos("P7", ls, arm, nivel_base="FUND", cobrimento=0.025, modelo=modelo, escala_elevacao=50,
                       aco_estribo="CA-50")[0]
    m = d.escala / 100.0
    tit = next(t for t in _textos(d) if t[0] == pdt.N_TITULO)
    molduras = [o for o in d.objetos if o.primitiva is not None and o.nivel == pdt.N_INDICACAO
                and len(o.primitiva.pontos) == 5]
    mold = max(molduras, key=lambda o: abs(o.primitiva.pontos[2][0] - o.primitiva.pontos[0][0]))
    xs = [p[0] / m for p in mold.primitiva.pontos]
    ys = [p[1] / m for p in mold.primitiva.pontos]
    assert tit[4][0] - min(xs) == pytest.approx(0.3)
    assert max(ys) - tit[4][1] == pytest.approx(0.8)
