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
    # falta As − 2·φ5 = 1,066 − 0,393 = 0,673 cm²: 1 φ8 (0,503) não basta; 1 φ10 (0,785)
    assert v.as_trelica == pytest.approx(2 * math.pi * 0.25 ** 2)
    assert v.adicional == (1, 10.0)
    rho1 = (v.as_trelica + math.pi * 1.0 ** 2 / 4) * 1e-4 / (0.09 * d / 100)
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
        assert t.prolongamento == math.ceil(t.adicional[1]) and t.adicional_unit == 400 + 2 * t.prolongamento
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
