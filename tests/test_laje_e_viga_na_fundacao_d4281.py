"""D-4281 e D-4282 (VI.11j9): a laje e a viga que chegam à fundação, como o TQS V25 (OBRA-15, 02-FUND2, FOR0004M.GRE e FOR0004MSE.GRE).

Edifício: Fundação 0, Baldrame 2,00 e Piso 1 a 5,00 m. P1 em x = 0 e P2 em x = 6, cada um com a sapata reta de 1,65 × 1,25 no Baldrame, viga VA
entre eles e laje de 0,20 em balanço de 0,60 ao longo dela, do contorno de uma sapata (x = 0,825) ao da outra (x = 5,175).

Oráculo à mão, pela regra da G11 (D-186) com a sapata no lugar do pilar: d = 1,5·h = 0,30 (a corda na sapata é maior), lance só de baixo.
- No Baldrame, L = 2,00: Z = E·b·d/L/4 = E·b·0,0375; giro na barra 4·E·(d·b³/12)/L/4; flexão 4·E·(b·d³/12)/L/4. Com b = 0,35 e o E do .GRE, 2,952·10⁶ tf/m²,
  dá os 38 740 tf/m, 1 582 e 1 162 tf·m das restrições 252, 210 e 61 do TQS.
- Na planta mais baixa e no bloco, L = 1,00 (o lance fictício da D-2297).
No Modelo VI a laje e a viga ligam à base do pilar (z = 1,00 com a sapata rebaixada 1,00 m); a viga de transição, ao nó da planta.
"""
import math

import pytest

from estructo.analitico import grelha, modelo_vi, portico
from estructo.analitico import pilares_nascendo as pn
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

BASE = [(-0.825, -0.625), (0.825, -0.625), (0.825, 0.625), (-0.825, 0.625)]


def _pilar(ed, nome, x, nasce, **campos):
    p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=ed.pavimentos[nasce].id, morre_pavimento_id=ed.pavimentos[1].id, **campos)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.50
    ed.pilares.append(p)
    return p


def _obra(planta=1, fundacao="sapata", x0=0.825, desnivel=0.0, transicao=False, repeticoes=1, recuo=0.0, **criterios):
    ed = Edificio("D-4281", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Baldrame", 2.0, 2.0, "Outro"),
                                                       Pavimento("Piso 1", 5.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    pav = ed.pavimentos[planta]
    pav.repeticoes, ed.pavimentos[2].cota = repeticoes, 3.0 + 2.0 * repeticoes
    for nome, x in (("P1", 0.0), ("P2", 6.0)):
        p = _pilar(ed, nome, x, planta, rebaixo_base=desnivel)
        if fundacao == "sapata":
            pav.sapatas.append(el.Sapata(f"S{nome}", origem=(x, 0.0), pilares=[p.id], altura=0.40, altura_borda=0.40, folga=0.05, desnivel_topo=desnivel,
                                         contorno=list(BASE)))
        else:
            pav.blocos.append(el.BlocoEstacas(f"B{nome}", origem=(x, 0.0), pilares=[p.id], altura=0.40, contorno=list(BASE)))
    pav.vigas.append(el.Viga("VA", b=0.20, h=0.50, pontos=[(recuo, 0.0), (6.0 - recuo, 0.0)]))
    pav.lajes.append(el.Laje("L1", "Maciça", contorno=[(x0, -0.6), (6.0 - x0, -0.6), (6.0 - x0, 0.0), (x0, 0.0)], espessura=0.20))
    if transicao:
        _pilar(ed, "P3", 3.0, planta, nasce_em="Viga")
    proj = Projeto(edificios=[ed], criterios=[Criterio(k, c, "edifício", ed.id) for k, c in criterios.items()])
    return proj, ed, pav


def _apoios(**k):
    """{x do nó: coeficientes da mola} dos apoios da laje na fundação."""
    proj, ed, pav = _obra(**k)
    g = grelha.gerar(proj, ed, pav.id)
    assert not g.erros
    saida = {}
    for v in g.vinculos:
        if any(o.motivo == grelha.MOTIVO_LAJE_NA_FUNDACAO for o in v.origem):
            saida[round(g.no(v.no).x, 4)] = {(p, q): c for p, q, c in v.mola_regra.coeficientes}
    return saida


@pytest.mark.parametrize("planta, fundacao, lance", [(1, "sapata", 2.0), (0, "sapata", 1.0), (1, "bloco", 1.0), (0, "bloco", 1.0)])
def test_a_laje_apoia_no_contorno_da_fundacao(planta, fundacao, lance):
    apoios = _apoios(planta=planta, fundacao=fundacao)
    assert sorted(apoios) == [0.825, 5.175]
    b = 0.35                                               # o passo da malha
    for k in apoios.values():
        assert k["UZ", "UZ"] == pytest.approx(b * 0.30 / lance / 4, rel=1e-9)
        assert k["RX", "RX"] == pytest.approx(0.30 * b ** 3 / 12 / lance, rel=1e-9)                                    # barra em X: torção
        assert k["RY", "RY"] - k["UZ", "UZ"] * 0.15 ** 2 == pytest.approx(b * 0.30 ** 3 / 12 / lance, rel=1e-9)        # flexão, a 0,15 da face


def test_os_numeros_do_tqs():
    e, b, d, lance = 2.952e6, 0.35, 0.30, 2.0
    assert e * b * d / lance / 4 == pytest.approx(38740.0, rel=1e-3)
    assert (e * d * b ** 3 / 12 / lance, e * b * d ** 3 / 12 / lance) == pytest.approx((1582.0, 1162.0), rel=1e-3)


@pytest.mark.parametrize("outros", [{"x0": 0.90}, {"grelha_laje_apoia_na_fundacao": 0.0}])
def test_sem_tocar_a_fundacao_ou_com_o_criterio_desligado_nao_apoia(outros):
    assert not _apoios(**outros)


def _ligacoes(**k):
    """({cotas dos nós de pilar a que a laje liga}, {cotas dos nós de pilar da viga VA}) no pórtico em Modelo VI."""
    proj, ed, pav = _obra(desnivel=1.0, **k)
    s = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    assert not s.erros
    va = pav.vigas[0].id
    pilares = {n.id: round(n.z, 3) for n in s.nos if any(o.motivo == "pilar" for o in n.origem) and abs(n.x - 3.0) > 1.0}
    laje, viga = set(), set()
    for b in s.barras:
        zs = {pilares[n] for n in (b.no_i, b.no_j) if n in pilares}
        if b.origem[0].motivo == "vi_laje_pilar_p1":
            laje |= zs
        elif b.origem[0].elemento_id == va:
            viga |= zs
            # a ponta da viga segue no mesmo lugar: 0,825 − 0,3·0,50 do pilar, na cota da planta
            for no, off in ((b.no_i, b.offset_i), (b.no_j, b.offset_j)):
                if no in pilares and off and b.origem[0].motivo == "trecho_viga":
                    v = next(o.vetor for o in s.offsets if o.id == off)
                    assert abs(v[0]) == pytest.approx(0.675, abs=1e-6) and pilares[no] + v[2] == pytest.approx(2.0, abs=1e-6)
    return laje, viga


def test_no_modelo_vi_a_laje_e_a_viga_ligam_a_base_do_pilar():
    assert _ligacoes() == ({1.0}, {1.0})


def test_a_viga_de_transicao_liga_ao_no_da_planta():
    assert _ligacoes(transicao=True) == ({1.0}, {2.0})


def test_criterio_volta_a_viga_ao_no_da_planta():
    assert _ligacoes(portico_vi_viga_na_base_da_fundacao=0.0) == ({1.0}, {2.0})


def test_a_laje_presa_nas_sapatas_torce_menos_a_viga():
    """O balanço ao longo da viga torcia só ela; com as pontas da laje na sapata, a viga gira menos."""
    from estructo.analitico import cargas as cg, combinacoes as cm
    giros = []
    for ligado in (1.0, 0.0):
        proj, ed, pav = _obra(desnivel=1.0, grelha_laje_apoia_na_fundacao=ligado)
        pav.lajes[0].cargas = [el.CargaAplicada("Permanente", 2.0)]
        g = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, pav.id), pav.id)
        s = modelo_vi.transferir_vi(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed)), [g], agregado="granito", metodo="", isolar=False).portico
        r = cm.resolver_casos(s)["Permanente"]
        no = min((n for n in s.nos if abs(n.y) < 1e-6 and abs(n.z - 2.0) < 1e-6), key=lambda n: abs(n.x - 3.0))
        giros.append(math.fabs(r.deslocamentos[no.id][3]))
    assert giros[0] < 0.8 * giros[1]


def _vi(**k):
    proj, ed, pav = _obra(**k)
    s = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    assert not s.erros
    return proj, ed, pav, s


def test_na_segunda_ocorrencia_a_viga_e_a_laje_ficam_na_planta_dela():
    """O Baldrame repetido (2,00 e 4,00 m): a sapata e a base do pilar são da primeira ocorrência."""
    proj, ed, pav = _obra(desnivel=1.0, repeticoes=2)
    s = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    zs = {n.id: round(n.z, 3) for n in s.nos if any(o.motivo == "pilar" for o in n.origem)}
    ligados = {oc: {zs[n] for b in s.barras if b.origem[0].elemento_id == pav.vigas[0].id and b.origem[0].ocorrencia == oc
                    for n in (b.no_i, b.no_j) if n in zs} for oc in (1, 2)}
    assert ligados == {1: {1.0}, 2: {4.0}}
    g2 = grelha.gerar(proj, ed, pav.id, 2)
    assert not any(o.motivo == grelha.MOTIVO_LAJE_NA_FUNDACAO for v in g2.vinculos for o in v.origem)


def test_sem_rebaixo_a_regra_da_viga_nao_muda_nada():
    """A base é o próprio nó da planta, mesmo com o nó central da viga de transição no mesmo ponto."""
    def pavimentos(**k):
        proj, ed, pav = _obra(transicao=True, **k)
        pav.lajes.clear()
        pav.vigas.append(el.Viga("VB", b=0.20, h=0.50, pontos=[(0.0, -3.0), (0.0, 0.0), (0.0, 3.0)]))
        ids = {v.id: v.nome for v in pav.vigas}
        s = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
        por_id = {n.id: n for n in s.nos}
        return sorted((ids[b.origem[0].elemento_id], por_id[n].x, por_id[n].y, n in {q for x in s.barras if x.origem[0].motivo == "lance_pilar"
                                                                                       for q in (x.no_i, x.no_j)})
                      for b in s.barras if b.origem[0].elemento_id in ids for n in (b.no_i, b.no_j))
    assert pavimentos() == pavimentos(portico_vi_viga_na_base_da_fundacao=0.0)


def test_o_visualizador_ve_a_ponta_da_viga_ligada_a_base_como_viga():
    from estructo.analitico import visualizador_esforcos as ve
    _proj, _ed, pav, s = _vi(desnivel=1.5)
    nos, offsets = {n.id: n for n in s.nos}, {o.id: o for o in s.offsets}
    viga = [b for b in s.barras if b.origem[0].elemento_id == pav.vigas[0].id]
    pilar = [b for b in s.barras if b.origem[0].motivo == "lance_pilar"]
    assert {ve.tipo_da_barra(b, nos, offsets) for b in viga} == {"viga"}
    assert {ve.tipo_da_barra(b, nos, offsets) for b in pilar} == {"pilar"}


def test_a_carga_da_viga_na_base_usa_o_redutor_da_planta_dela():
    """Baldrame sem redutor e Piso 1 com 0,5: a sobrecarga de 10 kN/m da viga do Baldrame segue inteira, e a parte sobre a sapata também."""
    from estructo.analitico import cargas as cg, sobrecarga_reduzida as sr
    proj, ed, pav = _obra(desnivel=1.0, cargas_reducao_sobrecarga=True)
    pav.lajes.clear()
    pav.vigas[0].cargas = [el.CargaAplicada("Variável", 10.0)]
    ed.pavimentos[2].redutor_sobrecarga = 0.5
    s = sr.com_variavel_reduzida(proj, ed, modelo_vi.incorporar_lajes(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed))))
    for cargas, valor in ((s.cargas, lambda c: c.q), (s.cargas_nodais, lambda c: c.forca)):
        inteira, reduzida = (sorted(valor(c) for c in cargas if c.caso == caso) for caso in (sr.ORIGINAL, sr.CASO))
        assert inteira and reduzida == inteira


@pytest.mark.parametrize("recuo", [0.0, 0.02, 0.05, 0.08, 0.10, 0.15])
def test_a_viga_de_transicao_recebe_o_fator_ate_a_sapata(recuo):
    """O FOR0001.POR da OBRA-15 traz a V1 inteira com a mesma seção até a sapata, e o MULETR vale no vão todo. A viga começa a `recuo` do
    centro do pilar, dentro da sapata: a barra da ponta vai do começo dela ao contorno da sapata, e o meio dela era o próprio limite do vão."""
    proj, ed, pav = _obra(transicao=True, recuo=recuo)
    s = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed), grelhas=[(pav.id, 1, pav.cota, grelha.gerar(proj, ed, pav.id))], mapas={})
    assert s.erros == []
    viga = pav.vigas[0].id
    assert pn.trechos_de_transicao(ed) == {(viga, 1): ((0.0, pytest.approx(6.0 - 2 * recuo)),)}
    r = pn.portico_enrijecido(s, pn.trechos_de_transicao(ed), 10.0)
    antes = {b.id: b for b in s.barras}
    vertical = lambda b: dict(b.modificadores)["ELU_vertical"][2]                                                      # noqa: E731
    fatores = [round(vertical(b) / vertical(antes[b.id]), 6) for b in r.barras
               if b.tipo == "portico" and b.origem[0].elemento_id == viga and b.origem[0].motivo == "trecho_viga"]
    assert len(fatores) > 10 and set(fatores) == {10.0}


@pytest.mark.parametrize("pontas, excentricidade, pilar_nasce, vao", [
    ((-0.25, 6.0), {"P1": 0.575}, 3.0, (0.0, 6.0)),                      # sapata de divisa, e a viga a partir da borda dela
    ((-0.30, 6.0), {"P1": 0.575}, 3.0, (0.0, 6.0)),                      # e a viga 5 cm além dela
    ((0.0, 12.0), {"P2": -0.45}, 3.0, (0.0, 6.0)),                       # apoio interno: o vão vai até o pilar, e não ao meio da sapata
    ((0.0, 12.0), {"P2": 0.45}, 9.0, (6.0, 12.0)),
    ((0.0, 12.0), {}, 3.0, (0.0, 6.0))])
def test_com_a_sapata_excentrica_o_vao_vai_ate_o_pilar(pontas, excentricidade, pilar_nasce, vao):
    """Os pilares estão em x = 0, 6 e 12; `vao` vem em x."""
    _proj, ed, pav = _obra()
    if pontas[1] > 6.0:
        p = _pilar(ed, "P9", 12.0, 1)
        pav.sapatas.append(el.Sapata("SP9", origem=(12.0, 0.0), pilares=[p.id], altura=0.40, altura_borda=0.40, folga=0.05, contorno=list(BASE)))
    for nome, d in excentricidade.items():
        next(s for s in pav.sapatas if s.nome == f"S{nome}").contorno = [(a + d, b) for a, b in BASE]
    pav.vigas[0].pontos = [(pontas[0], 0.0), (pontas[1], 0.0)]
    _pilar(ed, "P3", pilar_nasce, 1, nasce_em="Viga")
    (achado,), = pn.trechos_de_transicao(ed).values()
    esperado = [x - pontas[0] for x in vao]
    assert achado == pytest.approx(esperado)
