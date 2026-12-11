"""EO.5 (Eng. Rodrigo, 07/12/2026, D-1360): pilar que atravessa um nível sem viga nem laje que o trave vira um lance só,
no dimensionamento (ℓe) e no detalhe, como o TQS (OBRA-3, 03-HALL: P1 «Lances 1 - 4», SUPERIOR → COBERTURA 325).

Oráculo, à mão:
- NBR 6118:2023, 15.6: ℓe é a distância entre os eixos dos elementos que vinculam o pilar; sem viga nem laje no Hall,
  o pilar vai do Superior (3,00) à Cobertura (6,25): ℓ = 2,25 + 1,00 = 3,25 m (β = 1).
- 15.8.2: λ = ℓe / i, i = h/√12 no retângulo: seção 19 × 30, λ = 3,25·√12/0,19 = 59,25 e 3,25·√12/0,30 = 37,53. Com os
  lances separados seria 2,25·√12/0,19 = 41,02 (a esbeltez que o Estructo subestimava).
- TQS (PILAR\\0001.DAT da OBRA-3): o lance 3 dos 24 pilares que atravessam o Hall tem altura de viga 0 no topo; P21, P22 e
  P109 (viga de 35 no Hall) e P23, P24 (laje de 16, morrem no Hall) não. O teste da obra fica no material privado; aqui o
  mesmo caso montado à mão.
"""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.modelo import travamento_pilar as tp
from estructo.pilares.contrato import EsforcoPilar
from estructo.pilares.dimensionamento import unir_lances_sem_travamento


def _edificio(viga_no_hall=False, laje_no_hall=False, secao_hall=None):
    fund = Pavimento("Fundação", 0.0, 0.0)
    sup = Pavimento("Superior", 3.00, 3.00)
    hall = Pavimento("Hall", 5.25, 2.25)
    cob = Pavimento("Cobertura", 6.25, 1.00)
    e = Edificio(pavimentos=[fund, sup, hall, cob])
    for pv in (sup, cob):
        pv.vigas.append(el.Viga("V1", b=0.19, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
    # a viga do Hall fica a 2 m do pilar (como a V204 da OBRA-3, que não chega no P1)
    hall.vigas.append(el.Viga("V201", b=0.14, h=0.35, pontos=[(2.0, 2.0), (4.0, 2.0)]))
    if viga_no_hall:
        hall.vigas.append(el.Viga("V202", b=0.14, h=0.35, pontos=[(0.0, 0.0), (0.0, 2.0)]))
    if laje_no_hall:      # laje com o canto encostado na face do pilar (19 × 30 centrado na origem: x até 0,095)
        hall.lajes.append(el.Laje("L201", contorno=[(0.095, 0.0), (3.0, 0.0), (3.0, 2.0), (0.095, 2.0)], espessura=0.12))
    p = el.Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
    el.sincronizar_lances(e, p)
    for lc in p.lances:
        lc.b, lc.h = 0.19, 0.30
    if secao_hall:
        p.lance(hall.id).b, p.lance(hall.id).h = secao_hall
    e.pilares.append(p)
    return e, p, (fund, sup, hall, cob)


def _niveis(grupos):
    return [[t.topo.nome for t in g] for g in grupos]


def test_hall_sem_viga_nem_laje_vira_um_lance():
    e, p, (_f, sup, hall, cob) = _edificio()
    assert not tp.travado_no_nivel(e, p, hall.id)
    assert tp.travado_no_nivel(e, p, sup.id) and tp.travado_no_nivel(e, p, cob.id)
    g = tp.grupos_de_trechos(e, p)
    assert _niveis(g) == [["Superior"], ["Hall", "Cobertura"]]
    # ℓ do lance contínuo: 2,25 + 1,00 = 3,25 m
    assert math.isclose(g[1][-1].z1 - g[1][0].z0, 3.25)
    assert tp.mapa_de_lances(e, p) == {hall.id: cob.id}
    assert _niveis(tp.grupos_de_trechos(e, p, unir=False)) == [["Superior"], ["Hall"], ["Cobertura"]]


@pytest.mark.parametrize("kw", [{"viga_no_hall": True}, {"laje_no_hall": True}, {"secao_hall": (0.19, 0.40)}])
def test_viga_laje_ou_secao_diferente_mantem_os_lances(kw):
    e, p, _pv = _edificio(**kw)
    assert _niveis(tp.grupos_de_trechos(e, p)) == [["Superior"], ["Hall"], ["Cobertura"]]
    assert tp.mapa_de_lances(e, p) == {}


def _esf(p, lance, estacao, cota, mx=0.0, n=500.0, comb="C1"):
    return EsforcoPilar(p.id, lance, estacao, cota, comb, "ELU", "Estructo", N=n, Mx=mx, My=0.0)


def test_esforcos_do_lance_continuo():
    e, p, (_f, sup, hall, cob) = _edificio()
    es = [_esf(p, sup.id, "base", 0.0), _esf(p, sup.id, "topo", 3.0, 10.0),
          _esf(p, hall.id, "base", 3.0, 12.0, 520.0), _esf(p, hall.id, "topo", 5.25, 4.0, 510.0),
          _esf(p, cob.id, "base", 5.25, 3.0, 505.0), _esf(p, cob.id, "topo", 6.25, 8.0, 500.0)]
    out = unir_lances_sem_travamento(None, e, es)
    assert sorted((x.lance, x.estacao, x.cota) for x in out if x.lance == sup.id) == [
        (sup.id, "base", 0.0), (sup.id, "topo", 3.0)]
    cont = {x.estacao: x for x in out if x.lance == cob.id}
    assert set(cont) == {"base", "topo"} and not any(x.lance == hall.id for x in out)
    # base do lance de baixo (3,00, Mx 12), topo do de cima (6,25, Mx 8); o nível solto não tem carga transversal: as
    # estações dele saem (o momento de 1ª ordem é a reta entre base e topo)
    assert (cont["base"].cota, cont["base"].Mx) == (3.0, 12.0)
    assert (cont["topo"].cota, cont["topo"].Mx) == (6.25, 8.0)
    assert len([x for x in out if x.lance == cob.id]) == 2
    # intermediária que o lance já tinha (nível auxiliar no lance do Hall) continua; com duas, a de maior momento
    es_i = es + [_esf(p, hall.id, "intermediaria", 4.0, 9.0), _esf(p, cob.id, "intermediaria", 5.8, 2.0)]
    meio = [x for x in unir_lances_sem_travamento(None, e, es_i) if x.lance == cob.id and x.estacao == "intermediaria"]
    assert [(x.cota, x.Mx) for x in meio] == [(4.0, 9.0)]
    # nada a juntar: a lista volta igual
    e2, p2, _ = _edificio(viga_no_hall=True)
    es2 = [_esf(p2, x.lance, x.estacao, x.cota, x.Mx) for x in es]
    assert unir_lances_sem_travamento(None, e2, es2) == es2


def test_esbeltez_pelo_lance_continuo():
    """O dimensionamento do lance contínuo usa ℓe = 3,25 m: λ = 3,25·√12/0,19 = 59,25 e 3,25·√12/0,30 = 37,53 (ℓ de piso a
    piso nas duas direções; o ℓe por direção da D-1841 fica no test_le_por_direcao_d1841)."""
    from dataclasses import replace

    from estructo.pilares.dimensionamento import dimensionar_lance_do_modelo
    from estructo.pilares.opcoes import OpcoesPilar
    e, p, (_f, _sup, hall, cob) = _edificio()
    es = [_esf(p, hall.id, "base", 3.0, 5.0, 300.0), _esf(p, hall.id, "topo", 5.25, 2.0, 295.0),
          _esf(p, cob.id, "base", 5.25, 2.0, 295.0), _esf(p, cob.id, "topo", 6.25, 4.0, 290.0)]
    out = [x for x in unir_lances_sem_travamento(None, e, es) if x.lance == cob.id]
    r = dimensionar_lance_do_modelo(e, p, cob.id, out, opcoes=replace(OpcoesPilar(), le_por_direcao=False))
    lam = sorted(r.esbeltez)
    assert lam[0] == pytest.approx(3.25 * math.sqrt(12) / 0.30, rel=1e-3)
    assert lam[1] == pytest.approx(3.25 * math.sqrt(12) / 0.19, rel=1e-3)


def test_partida_do_detalhe_com_um_lance_no_hall():
    from estructo.aplicacoes import pilares_do_modelo as pm
    e, p, _pv = _edificio()
    lances, *_r = pm.lances_do_pilar(e, p)
    # Fundação → Superior (3,00) e Superior → Cobertura (3,25); o nível do Hall some do detalhe
    assert [(la.nivel, la.cota_base, la.cota_topo) for la in lances] == [("Superior", 0.0, 3.0),
                                                                          ("Cobertura", 3.0, 6.25)]
    separados, *_r = pm.lances_do_pilar(e, p, unir=False)
    assert [la.nivel for la in separados] == ["Superior", "Hall", "Cobertura"]
    # título como o TQS, pela numeração do edifício (Fundação 0, Superior 1, Hall 2, Cobertura 3): o lance contínuo
    # leva o 2 e o 3 («P1 Lances 1 - 4» na OBRA-3, que tem o Térreo); o que nasce no Superior é «Lances 2 - 3»
    from estructo.aplicacoes.pilar_detalhe import texto_lances
    assert [la.numeros for la in lances] == [(1, 1), (2, 3)]
    assert texto_lances(lances, 0, 2) == "Lances 1 - 3"
    assert texto_lances(lances, 1, 2) == "Lances 2 - 3"
    assert texto_lances(separados, 2, 3) == "Lance 3"
    assert pm.unir_lances({"unir_lances": False}) is False and pm.unir_lances(None) is True


def test_armadura_do_tqs_casa_os_lances_em_ordem():
    """OBRA-3 P1: o desenho do TQS numera os níveis 0, 1, 2, 3 (3 = COBERTURA, o topo do lance de 325) e o edifício tem
    o 03-HALL como 3º pavimento: com o mesmo número de lances, casam na ordem (o estribo desenhado no lance de cima vai
    para o lance contínuo, não fica sem lance)."""
    from estructo.pilares import armacao as ar
    from estructo.tqs.armadura_pilares import armacao_importada
    lances = [ar.LanceArmacao("Superior", 0.0, 3.0, 0.19, 0.30, 4, 10.0, 5.0, 0.12, arranjo=(2, 2)),
              ar.LanceArmacao("Cobertura", 3.0, 6.25, 0.19, 0.30, 4, 10.0, 5.0, 0.12, arranjo=(2, 2))]
    arm = ar.armar_pilar(lances, fck=25.0, cobrimento=0.025, prolongamento_topo=0.3)
    estribo = [[0, 0], [25, 0], [25, 14], [0, 14]]
    dados = {"niveis": [[0, 0.0], [1, 100.0], [2, 300.0]], "faixas": [],
             "ferros": [{"n": 1, "codigo": 0, "qtd": 4, "mult": 1, "phi": 10.0, "reto": 330, "dobra_ini": 0,
                         "dobra_fim": 0, "y": 0.0, "poligono": []},
                        {"n": 2, "codigo": 0, "qtd": 4, "mult": 1, "phi": 10.0, "reto": 320, "dobra_ini": 0,
                         "dobra_fim": 0, "y": 100.0, "poligono": []},
                        {"n": 3, "codigo": 4, "qtd": 20, "mult": 1, "phi": 5.0, "reto": 0, "dobra_ini": 0,
                         "dobra_fim": 0, "y": 200.0, "poligono": estribo, "esp": 15}]}
    novos, arm2, av = armacao_importada(lances, arm, dados, ["Fundação", "Superior", "Hall", "Cobertura"])
    n3 = next(q for q in arm2.posicoes if q.numero == 3)
    assert n3.lances == ["Cobertura"]
    assert not any("sem lance correspondente" in a for a in av)


def test_numeros_e_nome_do_nivel_fora_da_cota():
    """Base do 1º lance abaixo da fundação (cota da esforço com desnível) e topo com desnível: os números continuam os
    do edifício (lance 1 nasce na fundação; Superior → Cobertura é 2 – 3 no edifício montado à mão) e o nível leva o
    nome da planta, nunca o id do lance."""
    from estructo.pilares.armacao_modelo import _nivel, numeros_do_lance
    e, p, (fund, sup, hall, cob) = _edificio()
    assert numeros_do_lance(e, -1.50, 3.00) == (1, 1)
    assert numeros_do_lance(e, 0.0, 6.25) == (1, 3)
    assert numeros_do_lance(e, 3.00, 6.25) == (2, 3)
    assert numeros_do_lance(e, 2.85, 6.10) == (2, 3)           # desnível na base e no topo
    assert _nivel(e, 6.10, cob.id) == "Cobertura"
    assert _nivel(e, 6.10, f"{cob.id}#1") == "Cobertura"
    assert _nivel(e, 6.25, "x") == "Cobertura"


def test_barra_importada_do_tqs_mantem_o_pe_desenhado():
    """OBRA-3 P1 (Eng. Rodrigo, 07/12/2026: «por que esse espaço entre o ferro e o nível da cobertura?»): no desenho do
    TQS o N5 φ10 C=295 do lance de 325 tem o pé 30 cm acima do Superior e chega à Cobertura (295 + 30 = 325). A posição
    importada guarda esses 30 cm (o pé no desenho, y = 222,5 + 15 com 2 cm por unidade: (237,5 − 222,5) × 2 = 30), e o
    detalhe a desenha subindo do nível, sem o vão sob o topo."""
    from estructo.pilares import armacao as ar
    from estructo.tqs.armadura_pilares import armacao_importada
    from estructo.aplicacoes.pilar_detalhe import _sobe_alternada
    lances = [ar.LanceArmacao("Superior", 0.0, 3.45, 0.19, 0.30, 4, 10.0, 5.0, 0.12, arranjo=(2, 2)),
              ar.LanceArmacao("Cobertura", 3.45, 6.70, 0.19, 0.30, 4, 10.0, 5.0, 0.12, arranjo=(2, 2))]
    arm = ar.armar_pilar(lances, fck=25.0, cobrimento=0.025, prolongamento_topo=0.3)
    dados = {"niveis": [[0, 50.0], [1, 222.5], [2, 385.0]], "faixas": [],      # os 2 lances do Estructo
             "ferros": [{"n": 4, "codigo": 0, "qtd": 4, "mult": 1, "phi": 10.0, "reto": 415, "dobra_ini": 0,
                         "dobra_fim": 0, "y": 50.0, "poligono": []},
                        {"n": 5, "codigo": 0, "qtd": 4, "mult": 1, "phi": 10.0, "reto": 295, "dobra_ini": 0,
                         "dobra_fim": 0, "y": 237.5, "poligono": []}]}
    _novos, arm2, _av = armacao_importada(lances, arm, dados, ["Fundação", "Superior", "Hall", "Cobertura"])
    n4 = next(q for q in arm2.posicoes if q.numero == 4)
    n5 = next(q for q in arm2.posicoes if q.numero == 5)
    assert _sobe_alternada(n4) == 0
    assert n5.lances == ["Cobertura"] and _sobe_alternada(n5) == 30
