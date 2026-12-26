"""Fatia 5 de lajes (22/11/2026): laje treliçada unidirecional, vigotas em seção T com a capa. Oráculos à mão, sem o
código do Estructo:

1. Treliça (NBR 14862, designação TR hh s d i; o algarismo 4 é o fio de 4,2 mm): TR08644 = 8 cm, φ6, φ4,2, 2 φ4,2;
   TR25858 = 25 cm, φ8, φ5, 2 φ8.
2. Largura colaborante (NBR 6118:2023 14.6.2.2): bf = bw + 2·b1, b1 ≤ 0,5·b2 e ≤ 0,10·a; a = l, 0,75·l, 0,60·l.
3. Flexão da T com a linha neutra na capa (17.2.2, retângulo λ = 0,8, αc = 0,85, γc = 1,4, γs = 1,15) com largura bf:
   x = (d/0,8)·(1 − √(1 − 2·Md/(αc·fcd·bf·d²))), z = d − 0,4·x, As = Md/(z·fyd).
4. Cortante (19.4.1): VRd1 = 0,25·fctd·k·(1,2 + 40·ρ1)·bw·d, fctd = 0,7·0,3·fck^(2/3)/1,4, k = 1,6 − d ≥ 1.
5. Vigota biapoiada (vigas muito rígidas): Md = q·i·l²/8 por vigota, q a carga por área, i o intereixo, l o vão entre
   os eixos das vigas (Carvalho e Figueiredo Filho, 4ª ed., cap. 4, laje pré-moldada calculada como viga T biapoiada).
   Tolerância de 6 % (a mesma da maciça: a carga da faixa sobre a viga vai para a primeira linha). Cortante na face do
   apoio: V = q·i·l/2, tolerância de 10 % (a grelha recebe a carga da capa nos nós das linhas transversais, em degraus,
   e a carga do trecho sobre a viga entra na primeira barra).
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import dimensionamento as dm
from estructo.lajes import esforcos as es
from estructo.lajes import painel as pn
from estructo.lajes import trelicada as tl
from estructo.modelo import elementos as el
from estructo.modelo import pavimento_tipo as pt
from estructo.vigas import processamento as vp

from test_grelha_trelicada_s5a import _caso

pytestmark = pytest.mark.usefixtures("plastifica_face_ao_eixo")      # D-377: oráculos da regra anterior


def test_designacao_da_trelica():
    t = tl.trelica_do_nome("TR08644")
    assert (t.altura, t.phi_superior, t.phi_diagonal, t.phi_inferior) == (0.08, 6.0, 4.2, 4.2)
    t = tl.trelica_do_nome("TR 25858")
    assert (t.nome, t.altura, t.phi_superior, t.phi_diagonal, t.phi_inferior) == ("TR25858", 0.25, 8.0, 5.0, 8.0)
    assert t.as_inferior == pytest.approx(2 * math.pi * 0.8 ** 2 / 4)
    with pytest.raises(tl.ErroTrelicada):
        tl.trelica_do_nome("TG 8L")


def test_escolha_da_trelica_pela_altura_do_enchimento():
    assert tl.escolher_trelica(tl.CATALOGO_PADRAO, 0.12).nome == "TR12645"
    assert tl.escolher_trelica(tl.CATALOGO_PADRAO, 0.08).nome == "TR08644"
    assert tl.escolher_trelica(tl.CATALOGO_PADRAO, 0.10).nome == "TR08644"     # 12 não cabe em 10
    with pytest.raises(tl.ErroTrelicada):
        tl.escolher_trelica(tl.CATALOGO_PADRAO, 0.07)


def test_largura_colaborante():
    # intereixo 0,50, bw 0,10, l = 2,0 com as duas pontas contínuas: a = 1,2; b1 = mín(0,20; 0,12) = 0,12
    assert tl.largura_colaborante(0.10, 0.50, tl.distancia_a(2.0, 2)) == pytest.approx(0.34)
    # vão grande: limitada pela metade do vão livre entre nervuras, bf = intereixo
    assert tl.largura_colaborante(0.09, 0.42, tl.distancia_a(4.0, 0)) == pytest.approx(0.42)
    assert tl.distancia_a(4.0, 1) == pytest.approx(3.0)


def _sec():
    # nervura 12 embaixo e 9 em cima, enchimento 12, capa 4, intereixo 42; Ac = 0,12·0,105 + 0,42·0,04 = 0,0294 m²
    return tl.SecaoVigota(bw=0.09, bw_inferior=0.12, h=0.16, hf=0.04, bf=0.42, intereixo=0.42,
                          area_por_metro=0.0294 / 0.42)


def _as_mao(md_knm, b_cm, d_cm, fck=30.0):
    fcd, fyd, md = fck / 1.4 / 10, 50 / 1.15, md_knm * 100
    x = d_cm / 0.8 * (1 - math.sqrt(1 - 2 * md / (0.85 * fcd * b_cm * d_cm ** 2)))
    assert 0.8 * x <= 4.0                       # na capa (T falsa)
    return md / ((d_cm - 0.4 * x) * fyd)


def test_vigota_flexao_adicional_e_cortante():
    tr = tl.trelica_do_nome("TR12645")
    v = tl.dimensionar_vigota(6.0, 8.0, _sec(), tr, 30.0, 0.025)
    d = 16 - 2.5 - 0.25                         # cm
    as_ = _as_mao(6.0, 42, d)
    assert v.as_calc == pytest.approx(as_, rel=1e-3)
    assert v.as_min < as_                        # ρmín·Ac = 0,441 cm² e Md,mín menores
    # D-1394: banzo 2·φ5 CA-60 = 0,393 · 600/500 = 0,471 cm² de CA-50; falta 1,066 − 0,471 = 0,595 cm²:
    # 1 φ8 (0,503) não basta; a menor área que basta é 2 φ6,3 (0,623), abaixo de 1 φ10 (0,785)
    assert v.as_trelica == pytest.approx(2 * math.pi * 0.25 ** 2)
    assert v.as_trelica_ca50 == pytest.approx(2 * math.pi * 0.25 ** 2 * 1.2)
    assert v.adicional == (2, 6.3)
    rho1 = (v.as_trelica + 2 * math.pi * 0.63 ** 2 / 4) * 1e-4 / (0.09 * d / 100)
    fctd = 0.7 * 0.3 * 30 ** (2 / 3) / 1.4 * 1000
    vrd1 = 0.25 * fctd * (1.6 - d / 100) * (1.2 + 40 * rho1) * 0.09 * d / 100
    assert v.vrd1 == pytest.approx(vrd1, rel=1e-6)
    assert v.ok
    # cortante acima de VRd1 fica com aviso e sem ok
    v2 = tl.dimensionar_vigota(6.0, 1.2 * vrd1, _sec(), tr, 30.0, 0.025)
    assert not v2.ok and "VRd1" in v2.avisos[0]


def test_adicional_duas_barras_e_sem_adicional():
    assert tl.escolher_adicional(0.0) == (0, 0.0)
    assert tl.escolher_adicional(3.5) == (2, 16.0)         # 1 φ20 = 3,14 não basta; 2 φ16 = 4,02
    with pytest.raises(tl.ErroTrelicada):
        tl.escolher_adicional(7.0)


def test_negativo_na_nervura():
    # m = 5 kN·m/m → 2,1 kN·m por nervura; retângulo 12 × 16 (mesa tracionada), d = 16 − 2,5 − 0,25 (φ5)
    p = _caso(lx=4.0, ly=3.0)
    proj, ed, cob, laje = p
    pan = pn.painel(ed, cob, laje, lambda v: 0.03)
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025)
    c = tl.negativo(pan, "x0", "x", 5.0, _sec(), par)
    d = 16 - 2.5 - c.bitola / 20
    fcd, fyd = 30 / 1.4 / 10, 50 / 1.15
    x = d / 0.8 * (1 - math.sqrt(1 - 2 * 210 / (0.85 * fcd * 12 * d ** 2)))
    as_v = 210 / ((d - 0.4 * x) * fyd)
    assert c.as_calc == pytest.approx(as_v / 0.42, rel=1e-3)
    assert c.as_min == pytest.approx(0.67 * 0.0015 * 0.0294 / 0.42 * 1e4)
    assert c.face == dm.SUPERIOR and c.direcao == "x" and c.lado == "x0"
    assert c.ok


def _grelha(carga=5.0):
    proj, ed, cob, laje = _caso(lx=4.0, ly=3.0)
    laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
    for v in cob.vigas:
        v.h, v.sem_peso_proprio = 3.0, True
    proc = vp.resolver_grelha(proj, ed, cob.id)
    return proj, ed, cob, laje, proc


def test_vigotas_da_grelha_contra_viga_biapoiada():
    proj, ed, cob, laje, proc = _grelha()
    proc.combinacoes = [cm.CombinacaoAnalise("PERM", cb.ELU, (("Permanente", 1.0),), "teste")]
    pan = pn.painel(ed, cob, pt.ler(laje, cob.id, 1), lambda v: 0.03)
    mom = es.momentos(proc, pan, 0.35)
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025)
    res = tl.dimensionar(pan, mom, laje.nervura, par, proc)
    assert res.direcao == "x" and res.trelica.nome == "TR12645"
    # vigotas a 0,21 + k·0,42 dentro das faces das vigas (0,10 a 2,90): 7 linhas
    assert [round(v.coord, 2) for v in res.vigotas] == [0.21, 0.63, 1.05, 1.47, 1.89, 2.31, 2.73]
    meio = min(res.vigotas, key=lambda v: abs(v.coord - 1.47))
    assert meio.md == pytest.approx(5.0 * 0.42 * 4.0 ** 2 / 8, rel=0.06)
    # cortante na face do apoio: q·i·l/2
    assert meio.v == pytest.approx(5.0 * 0.42 * 4.0 / 2, rel=0.10)
    assert sum(t.quantidade for t in res.tipos) == 7
    t = res.tipos[0]
    assert t.nome == "VT1A" and (t.lap_e, t.liv, t.lap_d) == (10, 380, 10) and t.ltot == 400
    if t.adicional[0]:
        assert t.prolongamento == math.floor(t.adicional[1] + 0.5) and t.adicional_unit == math.floor(400 + 2 * t.adicional[1] + 0.5)
    assert {c.lado for c in res.negativos} == {"x0", "x1"}


def _duas(carga=3.0):
    """L1 e L2 treliçadas lado a lado (vigotas em x, 4,0 m cada), contínuas sobre a viga em x = 4,0."""
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo.formas_nervura import FormaNervura
    from test_grelha_pavimento import _pilar
    ed = Edificio("Treliçadas", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                            Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    for i, (x, y) in enumerate(((0, 0), (4, 0), (8, 0), (0, 3), (4, 3), (8, 3)), start=1):
        _pilar(ed, f"P{i}", float(x), float(y), fund, fund)
    for nome, pts in (("V1", [(0.0, 0.0), (8.0, 0.0)]), ("V2", [(0.0, 3.0), (8.0, 3.0)]),
                      ("V3", [(0.0, 0.0), (0.0, 3.0)]), ("V4", [(4.0, 0.0), (4.0, 3.0)]),
                      ("V5", [(8.0, 0.0), (8.0, 3.0)])):
        tipo.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    forma = FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    for nome, x0 in (("L1", 0.0), ("L2", 4.0)):
        laje = el.Laje(nome, tipo="Treliçada", contorno=[(x0, 0.0), (x0 + 4, 0.0), (x0 + 4, 3.0), (x0, 3.0)],
                       espessura=0.16, nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0))
        laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
        tipo.lajes.append(laje)
    return proj, ed, tipo


def test_processamento_duas_trelicadas_continuas():
    from estructo.lajes import memoria as me
    from estructo.lajes import processamento as lpr
    proj, ed, tipo = _duas()
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    l1, l2 = sorted(res.lajes.values(), key=lambda x: x.nome)
    assert l1.ok and l2.ok, (l1.erro, l2.erro)
    assert l1.trelicada.tipos[0].nome == "VT1A" and l2.trelicada.tipos[0].nome == "VT2A"
    # 14.6.2.2: uma ponta contínua, a = 0,75·l
    assert l1.trelicada.secao.bf == pytest.approx(tl.largura_colaborante(0.09, 0.42, 0.75 * 4.0))
    papeis = sorted((c.papel, c.lado) for c in l1.dimensionamento.camadas)
    assert papeis == [(dm.NEGATIVA_BORDA, "x0"), (dm.NEGATIVA_CONTINUIDADE, "x1")]
    assert [(c.papel, c.lado) for c in l2.dimensionamento.camadas] == [(dm.NEGATIVA_BORDA, "x1")]
    # o negativo de continuidade sai como barra na planta negativa (uma posição a mais na L1)
    assert all(p.face == dm.SUPERIOR for p in l1.armacao.posicoes) and len(l1.armacao.posicoes) == 2
    itens = me.memoria_laje(l1, res.lajes)
    assert any(i.titulo.startswith("Vigota VT1A") for i in itens)
    assert any("contínuo" in i.titulo.lower() or "continuidade" in i.titulo for i in itens)


def test_vigotas_entre_as_fileiras_de_enchimentos():
    # fileiras de blocos de 30 cm (transversal) a cada 42: 0,22–0,52, 0,64–0,94, 1,06–1,36; base da vigota 12 cm;
    # faces das vigas laterais em 0,10 e 1,60. À mão: entre fileiras, (0,52 + 0,64)/2 = 0,58 e (0,94 + 1,06)/2 = 1,00;
    # nas pontas, 0,22 − 0,06 = 0,16 (≥ 0,10) e 1,36 + 0,06 = 1,42 (≤ 1,60)
    from types import SimpleNamespace as N
    cub = [N(contorno=((x, a), (x + 1.0, a), (x + 1.0, b), (x, b))) for a, b in ((0.22, 0.52), (0.64, 0.94),
                                                                              (1.06, 1.36)) for x in (0.1, 1.1)]
    assert tl.vigotas_dos_enchimentos(cub, "x", (0.10, 1.60), 0.12) == [0.16, 0.58, 1.0, 1.42]
    # ponta fora da face: sem a vigota de fora
    assert tl.vigotas_dos_enchimentos(cub, "x", (0.20, 1.40), 0.12) == [0.58, 1.0]


def test_tipos_pelo_agrupamento_do_tqs():
    # agrupamento %M1/%M2 (D-444): as vigotas da zona do máximo com Mmáx e as demais com M̄ (≥ 0,9·Mmáx): no máximo
    # dois tipos por laje
    proj, ed, cob, laje, proc = _grelha()
    pan = pn.painel(ed, cob, pt.ler(laje, cob.id, 1), lambda v: 0.03)
    mom = es.momentos(proc, pan, 0.35)
    res = tl.dimensionar(pan, mom, laje.nervura, dm.ParametrosLaje(fck=30.0, cobrimento=0.025), proc)
    g = mom.agrupamentos["x"]
    mds = sorted({round(v.md, 6) for v in res.vigotas})
    assert set(mds) <= {round(g.md_zona_max * 0.42, 6), round(g.md_demais * 0.42, 6)}
    assert len(res.tipos) <= 2


def test_adicional_dobra_e_aco_pela_prancha_016_do_escritorio():
    """Oráculo: tabela de vigotas da prancha 016 do escritório (fora do repositório): VT102A Ltot 287, 2 ø6.3, DE = DD =
    6, Unit 300, aço 50A; VT101A Ltot 259, 1 ø5, DE = DD = 5, Unit 269, aço 60B; VT103A Ltot 416, 2 ø8, Unit 432;
    VT104A Ltot 313, 1 ø10, Unit 333; VT101D sem adicional."""
    casos = [((10, 267, 10), (2, 6.3), 6, 300, "50A"), ((20, 229, 10), (1, 5.0), 5, 269, "60B"),
             ((15, 381, 20), (2, 8.0), 8, 432, "50A"), ((10, 288, 15), (1, 10.0), 10, 333, "50A")]
    for (le, liv, ld), adic, de, unit, aco in casos:
        t = tl.TipoVigota("VT", [0.0], le, liv, ld, "TR12645", adic)
        assert (t.prolongamento, t.adicional_unit, t.aco_adicional) == (de, unit, aco)
    t = tl.TipoVigota("VT101D", [0.0] * 8, 20, 229, 10, "TR12645", (0, 0.0))
    assert (t.prolongamento, t.adicional_unit, t.aco_adicional) == (0, 0, "")


def test_massa_da_trelica_pelo_catalogo_do_fabricante():
    """Oráculo: «Manual Técnico de Lajes Treliçadas», Belgo (ArcelorMittal), tabela «Especificações do Produto»
    (peso linear, kg/m), enviada pelo Eng. Rodrigo em 22/11/2026. A prancha 016 do escritório (TR12645, 376,96 m →
    335 kgf) dá 0,888; pelo catálogo, 376,96 × 0,886 = 333,99 → 334 kgf (D-449). CT.1 (22/12/2026, pedido do Eng.
    Rodrigo: os mesmos catálogos do TQS): o Belgo passou a opção do critério `lajes_trelicas_peso`; os valores dele não
    mudaram, e os do padrão estão em test_catalogos_tqs_ct1."""
    catalogo = {"TR08644": 0.735, "TR08645": 0.825, "TR12645": 0.886, "TR12646": 1.016, "TR16745": 1.032,
                "TR16746": 1.168, "TR20745": 1.111, "TR20756": 1.446, "TR25856": 1.686, "TR25858": 2.024,
                "TR30856": 1.823, "TR30858": 2.168}
    assert set(catalogo) == set(tl.CATALOGO_PADRAO)
    for nome, kg in catalogo.items():
        assert tl.massa_trelica(nome, tl.PESO_BELGO) == kg
    assert tl.massa_trelica("TR 8644", tl.PESO_BELGO) == 0.735          # designação da tabela, sem o zero
    assert round(376.96 * tl.massa_trelica("TR12645", tl.PESO_BELGO)) == 334
    # pelos fios, à mão (ρ = 7850 kg/m³): superior ø6 0,2220; inferiores 2 × ø5 0,3083; diagonais ø4,2 0,10875 kg/m
    # com meio passo 0,10 m e subida √(0,12² + 0,04²) = 0,12649 m: fator √(0,10² + 0,12649²)/0,10 = 1,6125;
    # 2 × 1,6125 × 0,10875 = 0,3507; total 0,8810 kg/m, 0,6 % abaixo do catálogo (só fora dele)
    t = tl.trelica_do_nome("TR12645")
    assert tl.massa_pelos_fios(t) == pytest.approx(0.8810, abs=0.001)


def test_vigotas_justapostas_lado_a_lado():
    """Pedido de 22/11/2026: onde há alinhamento de alvenaria o modelador gera vigotas justapostas (P.14e) e os blocos
    encostam no grupo; o intervalo de 3 bases entre duas fileiras vira 3 vigotas lado a lado. Cálculo à mão, base 0,12:
    fileiras [0,10; 0,40] e [0,76; 1,06]: intervalo 0,36 = 3 bases → eixos 0,46, 0,58 e 0,70; nas pontas, uma vigota
    encostada por fora (0,04 e 1,12)."""
    from estructo.modelo.enchimentos import CubetaNaPlanta

    def bloco(a, b):
        return CubetaNaPlanta("c", "L", ((0.0, a), (1.0, a), (1.0, b), (0.0, b)))
    cs = tl.vigotas_dos_enchimentos([bloco(0.10, 0.40), bloco(0.76, 1.06)], "x", (0.0, 1.2), 0.12)
    assert cs == pytest.approx([0.04, 0.46, 0.58, 0.70, 1.12])


def test_letras_dos_blocos_como_a_prancha_015():
    """Oráculo: relação de blocos da prancha 015: A … Z, depois BA, BB, … BJ (36 medidas)."""
    from estructo.aplicacoes import trelicada_desenho as td
    assert [td.letra_do_bloco(i) for i in (0, 25, 26, 27, 35)] == ["A", "Z", "BA", "BB", "BJ"]


def test_tabela_de_aco_das_vigotas_como_a_prancha_016():
    """Oráculo: prancha 016, VT102A (X13): TR12645 POS 1, QUANT 13, UNIT 287, TOTAL 3731; 50A POS 2 ø6.3, QUANT 26,
    UNIT 300, TOTAL 7800; VT101D (X8) só a treliça. Resumo sem perdas: 50A ø6.3 78 m → 78 × 0,2447 = 19 kgf (à mão,
    ρ = 7850 kg/m³)."""
    from types import SimpleNamespace
    from estructo.aplicacoes import trelicada_desenho as td
    t1 = tl.TipoVigota("VT102A", [0.0] * 13, 10, 267, 10, "TR12645", (2, 6.3))
    t2 = tl.TipoVigota("VT101D", [0.0] * 8, 20, 229, 10, "TR12645", (0, 0.0))
    lps = [SimpleNamespace(nome="L102", trelicada=SimpleNamespace(tipos=[t1])),
           SimpleNamespace(nome="L101", trelicada=SimpleNamespace(tipos=[t2]))]
    blocos, r = td.tabela_aco_vigotas(lps)
    assert blocos[0][0] == "VT102A   (X13)" and blocos[1][0] == "VT101D   (X8)"
    a, b = blocos[0][1]
    assert (a.aco, a.pos, a.bitola, a.quantidade, a.comprimento_unit_cm, a.comprimento_total_cm) == \
        ("TR12645", 1, "", 13, 287, 3731)
    assert (b.aco, b.pos, b.bitola, b.quantidade, b.comprimento_unit_cm, b.comprimento_total_cm) == \
        ("50A", 2, "6.3", 26, 300, 7800)
    assert len(blocos[1][1]) == 1
    assert [l.aco for l in r.linhas] == ["TR12645", "50A"] and r.perdas == 0.0
    assert round(r.linhas[1].comprimento_m) == 78 and round(r.linhas[1].peso_kgf) == 19
    linha = td.linhas_vigotas(lps)[0]
    assert linha == ("L102", "VT102A", "13", "10", "267", "10", "287", "TR12645", "287", "3731", "2", "6.3", "6",
                     "6", "300", "7800")


def test_documentos_da_trelicada_na_ordem_das_pranchas():
    """As duas treliçadas com blocos. Ordem desde a EO.4 (Eng. Rodrigo, 07/12/2026: «como a entrega real», folhas 027
    e 028 da OBRA-3; antes era a das pranchas 015/016): positiva, fabricação com a tabela de vigotas embaixo; depois a
    negativa e o aço das vigotas com os blocos embaixo (a tela só com o critério ligado). Cada tipo tem uma célula de fabricação e a relação de blocos soma todos os
    blocos distribuídos."""
    from estructo.modelo import enchimentos as en, comandos as cmd
    from estructo.aplicacoes import laje_desenho as ld, trelicada_desenho as td
    proj, ed, tipo = _duas()
    hist = cmd.Historico(proj)
    item = en.item_proprio("H12/30/100", "EPS", "Treliçada", 0.12, 1.00, 1.00, 0.30, 0.30, 0.0, 0.42)
    hist.executar(en.distribuir_nas_lajes(ed, [l.id for l in tipo.lajes], item, 0.04, 0.0,
                                          en.CriteriosDistribuicao(alinhamento=en.ALINHAMENTOS[1])))
    docs, _avisos = ld.documentos(proj, ed)
    nomes = [d.nome for d in docs]
    assert nomes == ["Tipo - Armadura positiva", "Tipo - Projeto de fabricação de vigotas treliçadas",
                     "Tipo - Armadura negativa", "Tipo - Aço das vigotas treliçadas"]
    # a tabela de vigotas embaixo da fabricação e os blocos embaixo do aço das vigotas (EO.4)
    assert docs[1].aplicacao["quadros"] == ["Tipo - Tabela de vigotas treliçadas"]
    assert docs[3].aplicacao["quadros"] == ["Tipo - Relação de blocos de enchimento"]
    n_blocos = sum(len(l.nervura.vazios) for l in tipo.lajes)
    from estructo.lajes import processamento as lpr
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    trel = [lp for lp in res.lajes.values() if lp.trelicada is not None]
    rel = td.relacao_blocos(tipo, trel)
    assert sum(q for _l, q, _a, _c in rel[0][1]) == n_blocos == rel[0][2] + rel[0][3]
    assert rel[0][1][0][2:] == (30, 100)              # A = o bloco inteiro do catálogo


def test_blocos_de_eps_em_cinza_claro():
    """Pedido do Eng. Rodrigo (22/11/2026 10h44 Cuiabá): os blocos de EPS da positiva em cinza claro, como a camada
    BLOCOEPS cor 9 da prancha 015 do escritório (DXF) e #C0C0C0 no PDF."""
    from estructo.aplicacoes import trelicada_desenho as td
    from estructo.desenho.saida_folha import camadas_do_escritorio, categoria_do_nivel
    from estructo.modelo.pranchas import CriteriosPranchas, validar_criterios_pranchas

    c = CriteriosPranchas()
    nome = dict(td.NIVEIS_MONTAGEM)[td.N_ENCHIMENTO]
    assert categoria_do_nivel(nome) == "enchimentos"
    assert camadas_do_escritorio(c)["enchimentos"] == ("BLOCOEPS", 9)
    assert c.cor_enchimentos_pdf == "#C0C0C0"
    assert validar_criterios_pranchas(c) == []


def _com_blocos(proj, ed, tipo):
    from estructo.modelo import comandos as cmd
    from estructo.modelo import enchimentos as en
    hist = cmd.Historico(proj)
    item = en.item_proprio("H12/30/100", "EPS", "Treliçada", 0.12, 1.00, 1.00, 0.30, 0.30, 0.0, 0.42)
    hist.executar(en.distribuir_nas_lajes(ed, [l.id for l in tipo.lajes], item, 0.04, 0.0,
                                          en.CriteriosDistribuicao(alinhamento=en.ALINHAMENTOS[1])))
    return hist


def test_peso_proprio_da_trelicada_pelos_blocos():
    """S.5 (22/11/2026): a treliçada com os blocos pesa a maciça menos o volume dos blocos. L1 de 4,0 × 3,0 entre
    eixos, vigas de 20: vão útil 3,8 × 2,8. Maciça recortada nos encontros (h = 0,16): 42,56 kN = 25 · 1,7024 m³ (o
    número de antes, sem blocos). Blocos H12/30/100 (h 0,12, largura 0,30, comprimento 1,00): 7 fileiras, 6 de 0,30 e
    a última cortada a 0,28 junto da V2; em cada fileira 3 inteiros de 1,00 e um de 0,80 (3,8 m). Volume dos blocos:
    0,12 · 3,8 · (6 · 0,30 + 0,28) = 0,94848 m³. Peso próprio: 25 · (1,7024 − 0,94848) = 25 · 0,75392 = 18,848 kN."""
    from estructo.cargas import somatorios as so
    proj, ed, tipo = _duas()
    l1 = tipo.lajes[0]

    def pp():
        return [p for p in so.somar(proj, ed, tipo.id).parcelas if p.caso == "PP" and p.elemento_id == l1.id]

    antes = pp()
    assert len(antes) == 1 and antes[0].total == pytest.approx(42.56)
    _com_blocos(proj, ed, tipo)
    depois = pp()
    assert len(depois) == 1 and "28 blocos" in depois[0].descricao
    assert depois[0].medida == pytest.approx(1.7024 - 0.12 * 3.8 * (6 * 0.30 + 0.28))
    assert depois[0].total == pytest.approx(18.848)


def _com_shaft():
    """L1 com um shaft de 0,80 × 0,80 (x 1,6–2,4, y 1,1–1,9) lançado antes dos blocos (S.5, 22/11/2026)."""
    proj, ed, tipo = _duas()
    l1 = tipo.lajes[0]
    tipo.aberturas.append(el.Abertura("A1", laje_id=l1.id, contorno=[(1.6, 1.1), (2.4, 1.1), (2.4, 1.9), (1.6, 1.9)]))
    _com_blocos(proj, ed, tipo)
    return proj, ed, tipo


def test_shaft_nervuras_e_trechos_das_vigotas():
    """Fileiras de blocos (larg. 0,30) em y 0,25 … 2,35 e a última cortada (0,28) em 2,76; vigotas no meio dos
    intervalos: 0,46; 0,88; 1,30; 1,72; 2,14; 2,56. O shaft (y 1,1–1,9) corta as fileiras 1,09, 1,51 e 1,93; as
    nervuras transversais (P.14f, 0,10 encostadas no shaft) vão uma fileira além: da face de baixo da 0,67 (0,52) à de
    cima da 2,35 (2,50), em x 1,5–1,6 e 2,4–2,5. Vigotas cortadas: 1,30 e 1,72 (dentro de 1,1–1,9). Cada uma vira
    duas: da face da V3 (0,1) à face da nervura (1,5), apoio 10 (V3 de 20) e 5 (metade da nervura); e de 2,5 à face
    da V4 (3,9), apoios 5 e 10. Vão livre 1,40 m."""
    from estructo.lajes import trelicada as tl
    from estructo.modelo import enchimentos as en
    proj, ed, tipo = _com_shaft()
    l1 = tipo.lajes[0]
    vigas, pilares, aberturas = en.obstaculos_da_planta(ed, tipo.id)
    nerv = en.nervuras_das_aberturas_da_laje(l1, vigas, pilares, aberturas)
    caixas = sorted((round(min(x for x, _ in r), 3), round(max(x for x, _ in r), 3),
                     round(min(y for _, y in r), 3), round(max(y for _, y in r), 3)) for r in nerv)
    assert caixas == [(1.5, 1.6, 0.52, 2.5), (2.4, 2.5, 0.52, 2.5)]
    coords = tl.vigotas_dos_enchimentos(en.cubetas_da_laje(l1), "x", (0.1, 2.9), en.base_da_vigota(l1.nervura.forma))
    assert coords == pytest.approx([0.46, 0.88, 1.30, 1.72, 2.14, 2.56])

    class _Apoio:
        b = 0.20

    class _Painel:
        apoios = {"x0": _Apoio(), "x1": _Apoio()}

        def faces(self, d):
            return (0.1, 3.9)

        def lados_da_direcao(self, d):
            return ("x0", "x1")

    trechos, avisos = tl.trechos_das_vigotas(_Painel(), "x", coords, aberturas, nerv)
    assert avisos == []
    assert trechos == {1.3: [(0.1, 1.5, 10, 5), (2.5, 3.9, 5, 10)], 1.72: [(0.1, 1.5, 10, 5), (2.5, 3.9, 5, 10)]}


def test_shaft_na_grelha_da_trelicada():
    """S.5: com os blocos, a grelha da L1 tem uma linha por vigota (as seis coordenadas acima), as das vigotas 1,30 e
    1,72 interrompidas no shaft (sem barra entre x 1,6 e 2,4), e as nervuras transversais do shaft como linhas em
    x = 1,55 e 2,45, de y 0,46 a 2,56 (CT.10, D-2546: até o eixo das vigotas que as recebem, 6 cm além dos blocos), com seção retangular 0,10 × 0,16. CT.9: e as duas tiras maciças entre o shaft e a
    vigota ao lado, no meio do que o shaft deixa das fileiras 1,09 (0,94–1,10) e 1,93 (1,90–2,08), que passam ao lado dele."""
    from collections import defaultdict
    from estructo.analitico import grelha as gr
    proj, ed, tipo = _com_shaft()
    l1 = tipo.lajes[0]
    snap = gr.gerar(proj, ed, tipo.id)
    nos = {n.id: n for n in snap.nos}
    secoes = {s.id: s for s in snap.secoes}
    linhas = defaultdict(list)
    for b in snap.barras:
        if b.origem[0].elemento_id != l1.id:
            continue
        a, c = nos[b.no_i], nos[b.no_j]
        if abs(a.y - c.y) < 1e-9:
            linhas[("x", round(a.y, 3))].append((min(a.x, c.x), max(a.x, c.x), b.secao_id))
        else:
            linhas[("y", round(a.x, 3))].append((min(a.y, c.y), max(a.y, c.y), b.secao_id))
    assert sorted(c for d, c in linhas if d == "x") == [0.46, 0.88, 1.02, 1.3, 1.72, 1.99, 2.14, 2.56]
    for c, b_tira in ((1.02, 0.16), (1.99, 0.18)):
        assert min(a for a, _, _ in linhas[("x", c)]) < 1.6 and max(b for _, b, _ in linhas[("x", c)]) > 2.4
        assert all(secoes[s].area == pytest.approx(b_tira * 0.16) for _, _, s in linhas[("x", c)])
    for c in (1.3, 1.72):
        assert not any(a < 2.4 - 1e-6 and b > 1.6 + 1e-6 for a, b, _ in linhas[("x", c)])
    for c in (0.46, 0.88, 2.14, 2.56):
        assert any(a < 2.0 < b for a, b, _ in linhas[("x", c)])
    for c in (1.55, 2.45):
        trechos = linhas[("y", c)]
        assert min(a for a, _, _ in trechos) == pytest.approx(0.46)
        assert max(b for _, b, _ in trechos) == pytest.approx(2.56)
        for _, _, s in trechos:
            assert secoes[s].area == pytest.approx(0.10 * 0.16)


def test_shaft_na_planta_positiva():
    """A positiva desenha o shaft (contorno e as duas diagonais) e as vigotas cortadas ficam em tipos próprios de
    5 + 140 + 10 e 10 + 140 + 5 cm, com os inícios em x 0,1 e 2,5."""
    from estructo.aplicacoes import trelicada_desenho as td
    from estructo.lajes import processamento as lpr
    proj, ed, tipo = _com_shaft()
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    l1 = next(x for x in res.lajes.values() if x.nome == "L1")
    assert l1.ok, l1.erro
    cortados = sorted(((t.lap_e, t.liv, t.lap_d), sorted(t.coords), sorted(t.inicios))
                      for t in l1.trelicada.tipos if t.liv == 140)
    assert cortados == [((5, 140, 10), [1.3, 1.72], [2.5, 2.5]), ((10, 140, 5), [1.3, 1.72], [0.1, 0.1])]
    doc = td.documento_montagem(ed, tipo, [x for x in res.lajes.values() if x.trelicada is not None])
    linhas = {tuple(sorted(map(tuple, o.primitiva.pontos))) for o in doc.objetos
              if o.primitiva is not None and o.primitiva.tipo == "Linha"}
    assert ((1.6, 1.1), (2.4, 1.9)) in linhas and ((1.6, 1.9), (2.4, 1.1)) in linhas


def test_negativa_da_trelicada_mostra_os_blocos():
    """Pedido de 22/11/2026 12h47 Cuiabá: a negativa da treliçada mostra os blocos de EPS no nível «Enchimentos» (cinza
    claro na saída). L1 e L2 com 28 blocos cada (7 fileiras × 4 peças): 56 contornos."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho.saida_folha import categoria_do_nivel
    from estructo.lajes import processamento as lpr
    proj, ed, tipo = _duas()
    _com_blocos(proj, ed, tipo)
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    doc = ld.documento(ed, tipo, [x for x in res.lajes.values() if x.armacao is not None], dm.SUPERIOR)
    blocos = [o for o in doc.objetos if o.nivel == ld.N_ENCHIMENTO]
    assert len(blocos) == 56
    assert categoria_do_nivel(next(n.nome for n in doc.niveis if n.numero == ld.N_ENCHIMENTO)) == "enchimentos"



def test_blocos_de_eps_por_baixo_dos_demais_elementos():
    """Pedido do Eng. Rodrigo (22/11/2026 13h01 Cuiabá): as linhas dos blocos ficam inteiras (fechadas) e por baixo
    de todos os demais elementos: primeiras no documento e, no DXF da folha, logo depois das hachuras."""
    from estructo.aplicacoes import laje_desenho as ld, trelicada_desenho as td
    from estructo.desenho import saida_folha as sf
    from estructo.lajes import processamento as lpr
    from estructo.modelo.pranchas import CriteriosPranchas
    proj, ed, tipo = _duas()
    _com_blocos(proj, ed, tipo)
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    lajes = [x for x in res.lajes.values() if x.armacao is not None]
    neg = ld.documento(ed, tipo, lajes, dm.SUPERIOR)
    pos = td.documento_montagem(ed, tipo, [x for x in lajes if x.trelicada is not None])
    for doc in (neg, pos):
        niveis = [o.nivel == ld.N_ENCHIMENTO for o in doc.objetos]
        assert niveis == sorted(niveis, reverse=True) and sum(niveis) == 56
        assert all(o.primitiva.fechada for o in doc.objetos if o.nivel == ld.N_ENCHIMENTO)
        c = CriteriosPranchas()
        dxf = sf.dxf_da_vista(doc, c)
        ordem = [0 if e.dxftype() in ("HATCH", "SOLID") else 1 if e.dxf.layer == c.camada_enchimentos else 2
                 for e in dxf.modelspace()]
        assert 1 in ordem and ordem == sorted(ordem)


def test_armadura_da_nervura_do_shaft_calculo_manual():
    """S.5 (pedido de 22/11/2026): nervura transversal 10 × 16, fck 30, c = 2,5 cm, comprimento 1,98 m, apoio de 9,5 cm
    em cada vigota (base 12 − c). Oráculo manual (NBR 6118 17.2.2, retângulo com λ = 0,8 e αc = 0,85):
    d' = 2,5 + 0,5 = 3,0 cm, d = 13,0 cm; fcd = 30/1,4 = 21,43 MPa; Md = 2,284 kN·m:
    K = Md/(0,85·fcd·b·d²) = 2,284/(0,85·21 428,6·0,10·0,13²) = 0,07419; x = 1,25·d·(1 − √(1 − 2K)); As = Md/(fyd·(d −
    0,4x)) = 0,4203 cm² → 2 φ8 (1,005 cm²). Sem estribos (Eng. Rodrigo, 22/11/2026 13h12 Cuiabá); cortante 19.4.1:
    fctd = 0,7·0,3·30^(2/3)/1,4 = 1,448 MPa, τRd = 0,362 MPa, k = 1,6 − 0,13 = 1,47, ρ1 = 1,005/(10·13) = 0,00773,
    VRd1 = 362·1,47·(1,2 + 0,309)·0,10·0,13 = 10,44 kN ≥ VSd = 5,53. Barras: 198 + 2·9,5 = 217 → 220 cm."""
    from estructo.lajes import aberturas as ab
    a = ab.armar_nervura(0.10, 0.16, 1.98, 2.284, 0.0, 5.53, 30.0, 0.025, apoio=0.095)
    d = 0.13
    K = 2.284 / (0.85 * 30e3 / 1.4 * 0.10 * d ** 2)
    x = 1.25 * d * (1 - math.sqrt(1 - 2 * K))
    as_manual = 2.284 / (500e3 / 1.15 * (d - 0.4 * x)) * 1e4
    assert as_manual == pytest.approx(0.4203, abs=5e-4)
    assert a.as_inf == pytest.approx(as_manual, rel=0.01)
    assert (a.n_inf, a.phi_inf, a.n_sup, a.phi_sup, a.c_barra_cm) == (2, 8.0, 2, 6.3, 220)
    fctd = 0.7 * 0.3 * 30 ** (2 / 3) / 1.4
    vrd1 = 0.25 * fctd * 1000 * (1.6 - d) * (1.2 + 40 * (2 * math.pi * 0.8 ** 2 / 4) / (10 * 13)) * 0.10 * d
    assert vrd1 == pytest.approx(10.44, abs=0.02)
    assert a.vrd1 == pytest.approx(vrd1, rel=1e-6)
    assert not a.avisos
    assert ab.armar_nervura(0.10, 0.16, 1.98, 2.284, 0.0, 12.0, 30.0, 0.025).avisos      # VSd > VRd1: aviso


def test_reforco_da_abertura_calculo_manual():
    """Shaft 0,80 × 0,80 com tela Q61 (φ3,4 c/15): as = (π·0,34²/4)/0,15 = 0,6053 cm²/m; por face
    0,6053·0,80/2 = 0,2421 cm² → 2 φ6,3 (mínimo). ℓb (9.4.2.4, boa aderência, fck 30): fctd = 0,7·0,3·30^(2/3)/1,4 =
    1,448 MPa, fbd = 2,25·1,448 = 3,258 MPa, ℓb = 6,3/4·434,8/3,258 = 210 mm (> 25φ). Pedido do Eng. Rodrigo
    (22/11/2026 13h13 Cuiabá): no negativo, no mínimo 50 cm a partir da face da abertura: além de cada canto
    máx(21; 50) = 50 cm, C = 80 + 2·50 = 180 cm. Bitola mínima do reforço (critério, 13h13): φ12,5 → 2 φ12,5. Com os
    critérios 6,3 e 0: 2 φ6,3, C = 80 + 2·21,0 = 122 → 125 cm."""
    from estructo.lajes import aberturas as ab

    class P:
        x0, x1, y0, y1 = 0.0, 4.0, 0.0, 3.0
    as_t = ab.area_tela(3.4, 15)
    assert as_t == pytest.approx(math.pi * 0.34 ** 2 / 4 / 0.15, rel=1e-9)
    rs = ab.reforcar_abertura([(1.6, 1.1), (2.4, 1.1), (2.4, 1.9), (1.6, 1.9)], P, as_t, 30.0, 0.025)
    assert [r.face for r in rs] == ["y0", "y1", "x0", "x1"]
    for r in rs:
        assert r.as_nec == pytest.approx(0.6053 * 0.8 / 2, abs=1e-3)
        assert (r.n, r.phi, r.c_cm) == (2, 12.5, 180)
    assert [c for p in rs[0].eixo for c in p] == pytest.approx([1.1, 1.06, 2.9, 1.06])
    rs = ab.reforcar_abertura([(1.6, 1.1), (2.4, 1.1), (2.4, 1.9), (1.6, 1.9)], P, as_t, 30.0, 0.025,
                              bitola_min=6.3, alem_da_face=0.0)
    assert {(r.n, r.phi, r.c_cm) for r in rs} == {(2, 6.3, 125)}


def test_shaft_nervuras_armadas_e_reforcos_no_desenho():
    """No shaft da L1: as duas nervuras (x 1,5–1,6 e 2,4–2,5) armadas pela grelha; o reforço das faces x0/x1 vai para
    as barras de cima das nervuras encostadas (as_sup = mínima + 0,2421), e ficam só as barras das faces y0/y1. Na
    positiva, só as barras de baixo (sem estribos) e as das duas tiras maciças ao lado do shaft (CT.9: do bloco em
    x = 1,1 ao de 2,6, menos 2 · 2,5 cm, 145 cm, e duas dobras de 11); CT.10: com a nervura ligada às vigotas,
    a tira alivia (4,63 e 5,06 kN·m, As 0,86 e 0,94 cm²) e 2 ø 8 bastam nas quatro; na negativa, as de cima e os reforços."""
    from estructo.aplicacoes import laje_desenho as ld, trelicada_desenho as td
    from estructo.lajes import processamento as lpr
    from estructo.modelo import Criterio
    proj, ed, tipo = _com_shaft()
    # os momentos acima são os da mesa das vigotas pela largura tributária, a regra anterior à D-2947
    proj.criterios.append(Criterio("grelha_trelicada_borda_estreita_tqs", 0.0, "edifício", ed.id))
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    l1 = next(x for x in res.lajes.values() if x.nome == "L1")
    assert len(l1.nervuras_armadas) == 2
    assert [r.face for r in l1.reforcos_aberturas] == ["y0", "y1"]
    for a in l1.nervuras_armadas:
        assert a.md_pos > 0 and a.vd > 0 and a.c_barra_cm == 220
        assert a.as_sup >= 0.2421
    lajes = [x for x in res.lajes.values() if x.armacao is not None]
    pos = td.documento_montagem(ed, tipo, [x for x in lajes if x.trelicada is not None])
    ferros = [o.ferro for o in pos.objetos if o.ferro is not None]
    assert sorted((f.bitola, f.comprimento_cm, f.quantidade, f.faixa is None) for f in ferros) == \
        [(8.0, 167, 2, True)] * 2 + [(8.0, 220, 2, True)] * 2
    assert pos.aplicacao["formato_ferros"] == ld.FORMATO_LAJE
    neg = ld.documento(ed, tipo, lajes, dm.SUPERIOR)
    novos = [o.ferro for o in neg.objetos if o.ferro is not None and o.ferro.chamada_so_marca]
    assert sorted((f.bitola, f.comprimento_cm, f.quantidade) for f in novos) == [(12.5, 180, 2)] * 2 + [(12.5, 220, 2)] * 2
    # pedido de 22/11/2026 13h29 Cuiabá: na planta só a barra e a posição; o detalhe ampliado do shaft (1:25) abaixo da
    # planta, com as informações completas de cada ferro e o nome do shaft
    from estructo.desenho import ferro_desenho as fd
    assert all(f.chamada_so_marca and fd.texto_chamada(f, formato=fd.FORMATO_LAJE) == f"N{f.marca}" for f in novos)
    textos = [o.anotacao.texto for o in neg.objetos if o.anotacao is not None]
    assert "REFORÇO DO SHAFT A1" in textos and "(ESCALA 1:25)" in textos and "A1" in textos
    n3, n4 = (min(f.marca for f in novos if f.comprimento_cm == c) for c in (220, 180))
    for f in novos:                    # 13h39: o N3 paralelo à barra vertical (texto girado), só a posição
        (t,) = fd.representacao(f, 50, formato=fd.FORMATO_LAJE).textos
        assert t.texto == f"N{f.marca}"
        if f.comprimento_cm == 220:
            assert t.angulo == pytest.approx(math.pi / 2)
    assert textos.count(f"2 N{n4} ø 12.5 C=180") == 2 and textos.count(f"2 N{n3} ø 12.5 C=220") == 2


def test_bloco_padrao_do_escritorio_40_x_100():
    """Eng. Rodrigo (22/11/2026 15h01 e 15h21 Cuiabá): bloco padrão 40 × 100 cm, sapata 13 × 3 cm, nervura 9 cm. À mão:
    40 é a largura total (em cima); embaixo 40 − (13 − 9) = 36; intereixo 40 + 9 = 49; base = 49 − 36 = 13."""
    from estructo.modelo import enchimentos as en
    itens = en.itens_do_escritorio(0.40, 1.00, 0.13, 0.09)
    assert [i.forma.altura for i in itens] == pytest.approx([0.07, 0.08, 0.10, 0.12, 0.16, 0.20, 0.24, 0.29])
    h12 = next(i for i in itens if i.nome == "H12/40/100")
    f = h12.forma
    assert (f.vazio_superior_x, f.vazio_inferior_x, f.intereixo_x, f.comprimento) == pytest.approx((0.40, 0.36, 0.49,
                                                                                                    1.00))
    assert en.base_da_vigota(f) == pytest.approx(0.13) and h12.origem == "escritório" and h12.medidas[1] == 0.40
    assert en.validar_item(h12) == []
    with pytest.raises(ValueError):
        en.itens_do_escritorio(0.40, 1.00, 0.09, 0.13)


def test_vigota_na_planta_com_a_nervura_de_9_cm_e_sapata_de_13():
    """Eng. Rodrigo (22/11/2026 15h01 Cuiabá): a vigota tem sapata de 13 cm (3 cm de altura) e nervura de 9 cm; bloco
    padrão 40 × 100 (36 embaixo), intereixo 49. À mão: na planta, vista de cima, a vigota é a nervura, 49 − 40 = 9 cm,
    entre dois blocos vizinhos sobra 9 cm e as fileiras inteiras ficam a cada 40 + 9 = 49 cm; a relação de blocos dá a
    largura total, 40."""
    from estructo.aplicacoes import trelicada_desenho as td
    from estructo.lajes import processamento as lpr
    from estructo.modelo import comandos as cmd
    from estructo.modelo import enchimentos as en
    proj, ed, tipo = _duas()
    hist = cmd.Historico(proj)
    item = next(i for i in en.itens_do_escritorio(0.40, 1.00, 0.13, 0.09) if i.nome == "H12/40/100")
    hist.executar(en.distribuir_nas_lajes(ed, [l.id for l in tipo.lajes], item, 0.04, 0.0,
                                          en.CriteriosDistribuicao(alinhamento=en.ALINHAMENTOS[1])))
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    trel = [x for x in res.lajes.values() if x.trelicada is not None]
    l1 = next(x for x in trel if x.nome == "L1")
    doc = td.documento_montagem(ed, tipo, [l1])
    vigotas = [o.primitiva.pontos for o in doc.objetos if o.nivel == td.N_VIGOTA and o.primitiva is not None
               and o.primitiva.tipo == "Polilinha" and len(o.primitiva.pontos) == 4]
    larguras = {round(max(p[1] for p in v) - min(p[1] for p in v), 4) for v in vigotas}
    assert larguras == {0.09}
    blocos = [o.primitiva.pontos for o in doc.objetos if o.nivel == td.N_ENCHIMENTO]
    faixas = sorted({(round(min(p[1] for p in b), 4), round(max(p[1] for p in b), 4)) for b in blocos})
    internas = [f for f in faixas if f[0] > 0.10 + 1e-6 and f[1] < 2.90 - 1e-6]
    assert internas and all(round(b - a, 4) == 0.40 for a, b in internas)
    for (a0, b0), (a1, b1) in zip(faixas, faixas[1:]):
        assert round(a1 - b0, 4) == 0.09                  # a nervura entre os blocos
    rel = td.relacao_blocos(tipo, [l1])
    assert rel[0][1][0][2:] == (40, 100) and rel[0][2] == rel[0][1][0][1]
    for v in vigotas:                                     # cada vigota no vão entre dois blocos (ou bloco e viga)
        y0, y1 = min(p[1] for p in v), max(p[1] for p in v)
        assert not any(a < y1 - 1e-6 and y0 + 1e-6 < b for a, b in faixas)


def test_positiva_importada_do_tqs_na_planta_de_montagem():
    """T.10f (OBRA-3, 02-SUPERIOR, ARP0004: 5 posições, 106 kgf, todas as lajes treliçadas): a positiva do TQS entra
    na planta de montagem (antes ficava sem nenhum ferro e a relação dava 0 kg), no lugar das barras das nervuras do
    Estructo; com o nome «… das lajes treliçadas» (maciças em outra planta) ela não entra."""
    from estructo.aplicacoes import trelicada_desenho as td
    from estructo.lajes import processamento as lpr
    proj, ed, tipo = _com_shaft()
    tipo.armadura_lajes_tqs = {"inferior": {"ferros": [
        {"n": 2, "qtd": 55, "mult": 1, "phi": 8.0, "reto": 141.4, "dobra_ini": 12.0, "dobra_fim": 12.0, "x": 10.0,
         "y": 10.0, "angulo": 0.0, "esp": 12.5, "faixas": [[50.0, 10.0, 50.0, 685.0]]}]}}
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    lajes = [x for x in res.lajes.values() if x.trelicada is not None]
    doc = td.documento_montagem(ed, tipo, lajes)
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
    assert [(f.marca, f.quantidade, f.comprimento_cm) for f in ferros] == [(2, 55, 165)]
    doc = td.documento_montagem(ed, tipo, lajes, nome=f"{tipo.nome} - Armadura positiva das lajes treliçadas")
    assert all(o.ferro is None or o.ferro.marca != 2 or o.ferro.quantidade != 55 for o in doc.objetos)


def test_adicional_pela_menor_area_como_o_tqs():
    # D-1394: a menor área entre 1 e 2 barras (áreas π·φ²/4: φ5 0,196; φ6,3 0,312; φ8 0,503; φ10 0,785;
    # φ12,5 1,227; φ16 2,011)
    assert tl.escolher_adicional(1.29) == (2, 10.0)        # 2 φ10 = 1,571 < 1 φ16 = 2,011 (1 φ12,5 = 1,227 não basta)
    assert tl.escolher_adicional(0.95) == (2, 8.0)         # 2 φ8 = 1,005 < 1 φ12,5 = 1,227 (VT309 do TQS)
    assert tl.escolher_adicional(0.35) == (2, 5.0)         # 2 φ5 = 0,393 < 1 φ8 = 0,503 (VT305 do TQS)
    assert tl.escolher_adicional(0.70) == (1, 10.0)        # 1 φ10 = 0,785 < 2 φ8 = 1,005
    assert tl.escolher_adicional(0.19) == (1, 5.0)
