"""K.4b2: cargas nas barras da grelha e do pórtico (Modelo IV), com balanço contra o somatório (K.4a/K.4b). D-59.

Oráculos à mão sobre o caso base do K.4a (`test_cargas_k4a._caso`): laje 4,00 × 2,50 m (contorno nos eixos), h = 12 cm,
vigas 20 × 50 nos quatro lados, pilares 20 × 20 nos cantos (lance de 0 a 3,0 m), γ = 25 kN/m³. Volumes recortados do
K.4b: L1 1,0488 m³ (26,22 kN), V1 e V2 0,38 m³ (9,5 kN), V3 e V4 0,23 m³ (5,75 kN), pilares 0,12 m³ (3,0 kN) cada.
Momentos: M_x = Σ F·y e M_y = Σ F·x (eixos globais, F para baixo).
"""
from pathlib import Path

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico
from estructo.cargas import somatorios as som
from estructo.modelo import Criterio, arquivo
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares

# D-378: oráculos com a carga da laje no contorno nos eixos (critério «Contorno da laje»)
pytestmark = pytest.mark.usefixtures("pp_viga_pelo_volume_antes_d2329", "pp_portico_pelo_volume_antes_d2330", "carga_viga_no_rigido_antes_d2238", "area_de_carga_nos_eixos",
                                    "carga_laje_tributaria_antes_d2324")


def _com_cargas():
    proj, ed, tipo, laje = _caso()
    _pilares(ed)
    laje.cargas += [el.CargaAplicada("Permanente", 1.0, "revestimento"), el.CargaAplicada("Variável", 1.5, "uso")]
    tipo.vigas[0].cargas.append(el.CargaAplicada("Permanente", 5.0, "alvenaria"))
    return proj, ed, tipo, laje


def _grelha(proj, ed, tipo, k=1):
    return cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, k), tipo.id, k)


def test_grelha_resultante_e_momentos_do_caso_base():
    """Grelha (lajes e vigas, sem os pilares):
    - PP: 26,22 + 2 × 9,5 + 2 × 5,75 = 56,72 kN; tudo simétrico em torno de (2,0; 1,25): M_x = 56,72 × 1,25 = 70,9 e
      M_y = 56,72 × 2,0 = 113,44 kN·m;
    - Permanente: revestimento 1,0 × 10 m² = 10 kN em (2,0; 1,25) e alvenaria 5 × 4 = 20 kN na V1 (y = 0, x = 2,0):
      30 kN, M_x = 10 × 1,25 = 12,5, M_y = 30 × 2,0 = 60;
    - Variável: 1,5 × 10 = 15 kN em (2,0; 1,25): M_x = 18,75, M_y = 30."""
    proj, ed, tipo, _laje = _com_cargas()
    b = cg.balanco(_grelha(proj, ed, tipo))
    assert b["PP"] == pytest.approx((56.72, 70.9, 113.44), rel=1e-12)
    assert b["Permanente"] == pytest.approx((30.0, 12.5, 60.0), rel=1e-12, abs=1e-12)
    assert b["Variável"] == pytest.approx((15.0, 18.75, 30.0), rel=1e-12)


def test_grelha_furo_fora_do_centro_preserva_o_momento():
    """Furo de 1 × 1 em [2,5; 3,5] × [0,5; 1,5], só uso de 2 kN/m² (sem peso próprio no caso Variável):
    área 10 − 1 = 9 m² → 18 kN; momentos estáticos S_y = 10 × 2,0 − 1 × 3,0 = 17 e S_x = 10 × 1,25 − 1 × 1,0 = 11,5 m³:
    M_y = 2 × 17 = 34 e M_x = 2 × 11,5 = 23 kN·m (centroide em x = 1,889, fora do meio)."""
    proj, ed, tipo, laje = _caso()
    _pilares(ed)
    laje.furos.append([(2.5, 0.5), (3.5, 0.5), (3.5, 1.5), (2.5, 1.5)])
    laje.cargas.append(el.CargaAplicada("Variável", 2.0))
    g = _grelha(proj, ed, tipo)
    assert cg.balanco(g)["Variável"] == pytest.approx((18.0, 23.0, 34.0), rel=1e-12)
    assert not [d for d in g.diagnosticos if d.codigo.startswith("K4")]


def test_grelha_laje_em_l_preserva_resultante_e_momento():
    """Laje em L (a do caso base sem o canto [2,5; 4,0] × [1,5; 2,5], com a V2 e a V4 encurtadas e uma viga no recorte),
    uso de 3 kN/m²: área 10 − 1,5 = 8,5 m² → 25,5 kN; S_y = 10 × 2,0 − 1,5 × 3,25 = 15,125; S_x = 10 × 1,25 − 1,5 × 2,0 =
    9,5: M_y = 3 × 15,125 = 45,375 e M_x = 3 × 9,5 = 28,5 kN·m."""
    proj, ed, tipo, laje = _caso()
    laje.contorno = [(0.0, 0.0), (4.0, 0.0), (4.0, 1.5), (2.5, 1.5), (2.5, 2.5), (0.0, 2.5)]
    vigas = {v.nome: v for v in tipo.vigas}
    vigas["V2"].pontos = [(0.0, 2.5), (2.5, 2.5)]
    vigas["V4"].pontos = [(4.0, 0.0), (4.0, 1.5)]
    tipo.vigas.append(el.Viga("V5", id="V5", b=0.20, h=0.50, pontos=[(2.5, 1.5), (4.0, 1.5)]))
    tipo.vigas.append(el.Viga("V6", id="V6", b=0.20, h=0.50, pontos=[(2.5, 1.5), (2.5, 2.5)]))
    laje.cargas.append(el.CargaAplicada("Variável", 3.0))
    assert cg.balanco(_grelha(proj, ed, tipo))["Variável"] == pytest.approx((25.5, 28.5, 45.375), rel=1e-12)


def test_grelha_viga_com_carga_uniforme_nas_barras_dela():
    """A V1 cobre o eixo inteiro, de 0 a 4 m, com barras na grelha: cada barra recebe os 5 kN/m da alvenaria."""
    proj, ed, tipo, _laje = _com_cargas()
    g = _grelha(proj, ed, tipo)
    da_v1 = [c for c in g.cargas if c.caso == "Permanente" and c.origem[0].elemento_id == "V1"]
    assert da_v1 and all(c.q == pytest.approx((0.0, 0.0, -5.0), rel=1e-12) for c in da_v1)
    assert all(c.origem[0].papel == "carga" and c.origem[0].motivo == "cargas_lancadas" for c in da_v1)


def test_grelha_carga_da_laje_meio_por_direcao_nas_barras_internas():
    """D-59: a barra de laje recebe q × largura tributária / 2 (as duas direções dividem a carga) corrigida pelo fator
    linear. No caso base a correção é pequena: as cargas por metro das barras de laje ficam entre metade e o dobro de
    1,5 × largura / 2, e todas para baixo."""
    proj, ed, tipo, _laje = _com_cargas()
    g = _grelha(proj, ed, tipo)
    barras = {b.id: b for b in g.barras}
    da_laje = [c for c in g.cargas if c.caso == "Variável"]
    assert da_laje and {barras[c.barra_id].tipo for c in da_laje} == {"grelha_laje"}
    for c in da_laje:
        nominal = 1.5 * barras[c.barra_id].largura_tributaria / 2
        assert 0.5 * nominal < -c.q[2] < 2.0 * nominal


def test_portico_pilares_e_vigas():
    """Pórtico (lajes só pela transferência da grelha, K.3d, com aviso):
    - PP: pilares 4 × 3,0 = 12 kN em (2,0; 1,25); V1 e V2 9,5 kN, V3 e V4 5,75 kN: 42,5 kN, simétrico:
      M_x = 42,5 × 1,25 = 53,125 e M_y = 42,5 × 2,0 = 85;
    - Permanente: alvenaria da V1, 20 kN em (2,0; 0): M_x = 0, M_y = 40.
    A V1 tem uma barra só; com pilar de 20 cm o trecho rígido é nulo (0,3 × 0,50 = 0,15 m passa da face, a 0,10 m do
    eixo; MODELO-ANALITICO 5), e o trecho deformável vai de eixo a eixo, 4,0 m: 20 / 4,0 = 5,0 kN/m. Cada barra de
    pilar leva γ·b·h = 25 × 0,04 = 1,0 kN/m."""
    proj, ed, _tipo, _laje = _com_cargas()
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    b = cg.balanco(p)
    assert b["PP"] == pytest.approx((42.5, 53.125, 85.0), rel=1e-12)
    assert b["Permanente"] == pytest.approx((20.0, 0.0, 40.0), rel=1e-12, abs=1e-12)
    assert b["Variável"] == (0.0, 0.0, 0.0)
    v1 = [c for c in p.cargas if c.caso == "Permanente"]
    assert len(v1) == 1 and v1[0].q[2] == pytest.approx(-5.0, rel=1e-12)
    pilares = {pl.id for pl in ed.pilares}
    pp_pilar = [c for c in p.cargas if c.caso == "PP" and c.origem[0].elemento_id in pilares]
    assert len(pp_pilar) == 4 and all(c.q[2] == pytest.approx(-1.0, rel=1e-12) for c in pp_pilar)
    assert "K4-LAJES-PORTICO" in {d.codigo for d in p.diagnosticos}
    assert {c.id for c in p.casos} == set(som.CASOS) and {c.conjunto_id for c in p.casos} == {"ELU_vertical"}


def test_portico_carga_da_viga_no_trecho_deformavel_entre_os_offsets():
    """Pilares de 40 × 40: a face fica a 0,20 m do eixo e o trecho rígido vai até 0,20 − 0,15 = 0,05 m (método 2,
    MODELO-ANALITICO 5). O trecho deformável da V1 vai de 0,05 a 3,95 m, 3,90 m: os 20 kN da alvenaria (5 kN/m × 4,0 m
    do eixo, D-59: o que cai no trecho rígido vai junto) dão 20 / 3,9 = 5,128 kN/m, com a resultante em x = 2,0."""
    proj, ed, tipo, laje = _caso()
    _pilares(ed, b=0.40, h=0.40)
    tipo.vigas[0].cargas.append(el.CargaAplicada("Permanente", 5.0))
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    v1 = [c for c in p.cargas if c.caso == "Permanente"]
    assert len(v1) == 1 and v1[0].q[2] == pytest.approx(-20.0 / 3.9, rel=1e-12)
    assert cg.balanco(p)["Permanente"] == pytest.approx((20.0, 0.0, 40.0), rel=1e-12, abs=1e-12)


def test_portico_lance_com_altura_de_fundacao_reparte_pela_altura():
    """Altura da fundação de 1,0 m: o lance do pilar vai de −1,0 a 3,0 m (0,16 m³, 4,0 kN) e vira duas barras (−1 a 0
    e 0 a 3). Cada uma leva 1,0 kN/m (1,0 e 3,0 kN); PP total 42,5 + 4 × 1,0 = 46,5 kN."""
    proj, ed, _tipo, _laje = _com_cargas()
    for pl in ed.pilares:
        pl.altura_fundacao = 1.0
    # D-1552: a regra da base que desce a altura da fundação ficou no critério (o padrão é a do TQS, sem descer)
    proj.criterios.append(Criterio("portico_base_na_altura_fundacao", 1.0, "edifício", ed.id))
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert cg.balanco(p)["PP"][0] == pytest.approx(46.5, rel=1e-12)
    pilares = {pl.id for pl in ed.pilares}
    pp_pilar = [c for c in p.cargas if c.caso == "PP" and c.origem[0].elemento_id in pilares]
    assert len(pp_pilar) == 8 and all(c.q[2] == pytest.approx(-1.0, rel=1e-12) for c in pp_pilar)


def test_ocorrencias_do_tipo_carregam_cada_uma_as_suas_vigas():
    """Tipo com 3 repetições (cotas 3, 6 e 9 m) e pilares da Fundação ao Tipo: o pórtico leva as vigas das três
    ocorrências (3 × 30,5 = 91,5 kN de PP) e os três lances de cada pilar (0–3, 3–6 e 6–9 m; D-590: não há lance acima
    da planta mais alta): 3 lances × 4 pilares × 0,12 m³ × 25 = 36 kN. Total 127,5 kN, igual à soma do somatório das
    ocorrências sem as lajes."""
    proj, ed, tipo, _laje = _caso(repeticoes=3)
    _pilares(ed)
    for pl in ed.pilares:
        pl.morre_pavimento_id = tipo.id
        el.sincronizar_lances(ed, pl)
        for lc in pl.lances:
            lc.b, lc.h = 0.20, 0.20
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    esperado = sum(som.somar(proj, ed, i.pavimento_id, i.indice).total("PP") - 26.22 * (i.pavimento_id == tipo.id)
                   for i in ed.instancias())
    assert cg.balanco(p)["PP"][0] == pytest.approx(esperado, rel=1e-12)
    assert esperado == pytest.approx(127.5, rel=1e-12)


def test_carga_deterministica_e_rastreavel():
    proj, ed, tipo, _laje = _com_cargas()
    a, b = _grelha(proj, ed, tipo), _grelha(proj, ed, tipo)
    assert a.hash == b.hash and a.cargas == b.cargas
    barras = {x.id for x in a.barras}
    assert all(c.barra_id in barras and c.origem and c.origem[0].papel == "carga" for c in a.cargas)
    assert len({c.id for c in a.cargas}) == len(a.cargas)


def test_edificio_de_exemplo_balanco_em_todas_as_ocorrencias():
    """Edifício de exemplo: a grelha de cada ocorrência devolve, caso a caso, as parcelas das lajes e das vigas do
    somatório, e o pórtico as das vigas de todas as ocorrências mais os lances de pilar (soma de centenas de
    parcelas: rel = 1e-9)."""
    proj = arquivo.abrir(Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-3D.estr")
    ed = proj.edificios[0]
    vigas = {v.id for pav in ed.pavimentos for v in pav.vigas}
    lajes = {x.id for pav in ed.pavimentos for x in pav.lajes}
    portico_esperado = dict.fromkeys(som.CASOS, 0.0)
    for i in ed.instancias():
        s = som.somar(proj, ed, i.pavimento_id, i.indice)
        pav = next(p for p in ed.pavimentos if p.id == i.pavimento_id)
        g = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, pav.id, i.indice), pav.id, i.indice)
        b = cg.balanco(g)
        for caso in som.CASOS:
            parcelas = [x.total for x in s.parcelas if x.caso == caso]
            da_grelha = sum(x.total for x in s.parcelas if x.caso == caso and x.elemento_id in vigas | lajes)
            assert b[caso][0] == pytest.approx(da_grelha, rel=1e-9, abs=1e-9)
            portico_esperado[caso] += sum(parcelas) - sum(x.total for x in s.parcelas
                                                          if x.caso == caso and x.elemento_id in lajes)
        assert not [d for d in g.diagnosticos if d.codigo in ("K4-SEM-BARRA", "K4-CORRECAO")]
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    for caso in som.CASOS:
        assert cg.balanco(p)[caso][0] == pytest.approx(portico_esperado[caso], rel=1e-9, abs=1e-9)
    assert "K4-SEM-BARRA" not in {d.codigo for d in p.diagnosticos}


@pytest.mark.usefixtures("vigas_sem_trecho_rigido")      # D-1078: a grelha com a barra da viga até o nó do pilar
def test_portico_viga_entre_pilares_diferentes_momento_aproximado_declarado():
    """D-59: no pórtico a carga da viga fica no trecho deformável. P2 de 100 × 100 em (4, 0): face a 0,50 m do eixo,
    trecho rígido até 0,50 − 0,15 = 0,35 m; P1 de 20 × 20, trecho rígido nulo. O trecho deformável da V1 vai de x = 0
    a 3,65 m: os 20 kN da alvenaria ficam com o centro em x = 1,825, M_y = 36,5 kN·m (o físico seria 40, no meio do
    eixo de 4,0 m; a grelha dá o físico). Fixa a aproximação declarada até o CT-C1."""
    proj, ed, tipo, _laje = _caso()
    _pilares(ed)
    p2 = next(p for p in ed.pilares if p.nome == "P2")
    for lc in p2.lances:
        lc.b, lc.h = 1.0, 1.0
    tipo.vigas[0].cargas.append(el.CargaAplicada("Permanente", 5.0))
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert cg.balanco(p)["Permanente"] == pytest.approx((20.0, 0.0, 36.5), rel=1e-12, abs=1e-12)
    g = _grelha(proj, ed, tipo)
    assert cg.balanco(g)["Permanente"] == pytest.approx((20.0, 0.0, 40.0), rel=1e-12, abs=1e-12)


def test_grelha_fator_negativo_cai_para_so_a_resultante():
    """Laje estreita de 3 × 1 m com um pilar de 1,8 × 1,0 fora do centro (x = 1,0) ocupando a largura toda: preservar
    o momento pediria fator negativo (barra carregada para cima). A carga fica só com a resultante, 2 × 3 = 6 kN, todas
    as barras para baixo, e o aviso K4-FATOR-NEGATIVO (D-59)."""
    proj, ed, tipo, laje = _caso()
    laje.contorno = [(0.0, 0.0), (3.0, 0.0), (3.0, 1.0), (0.0, 1.0)]
    eixos = {"V1": [(0.0, 0.0), (3.0, 0.0)], "V2": [(0.0, 1.0), (3.0, 1.0)], "V3": [(0.0, 0.0), (0.0, 1.0)],
             "V4": [(3.0, 0.0), (3.0, 1.0)]}
    for v in tipo.vigas:
        v.pontos = eixos[v.nome]
    fund = ed.pavimentos[0]
    pilar = el.Pilar("P9", x=1.0, y=0.5, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
    el.converter_pilar_antigo(ed, pilar)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, pilar)
    for lc in pilar.lances:
        lc.b, lc.h = 1.8, 1.0
    ed.pilares.append(pilar)
    laje.cargas.append(el.CargaAplicada("Variável", 2.0))
    g = _grelha(proj, ed, tipo)
    assert cg.balanco(g)["Variável"][0] == pytest.approx(6.0, rel=1e-12)
    assert all(c.q[2] < 0.0 for c in g.cargas)
    assert "K4-FATOR-NEGATIVO" in {d.codigo for d in g.diagnosticos}
