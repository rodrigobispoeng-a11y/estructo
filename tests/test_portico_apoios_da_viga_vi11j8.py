"""VI.11j8 (26/12/2026): o apoio da viga no pilar e na sapata, como o TQS V25 (FOR*MSE.GRE e GREFOR.LST das obras 9 e 15).

A ligação P1 é um trecho de 0,10 m com I = 0,75·Leqv·Capo³/12·Σ(1/Lᵢ)/REDMOL/fator do módulo (D-188), aqui com REDMOL 1 e fator 1,1.
Edifício: Fundação 0, Baldrame 2,00, Piso 1 a 5,00 e Piso 2 a 8,00 m; vigas de h = 0,50, que entram 0,3·h = 0,15 m na face do apoio.

- D-4233: viga com o eixo NA face do pilar (0,60 ao longo dela, centro em x = 3): deforma a partir de 3 ± (0,30 − 0,15).
- D-4234: pilar que acaba onde nasce outro sobre ele: só o lance do próprio pilar, Σ = 1/3.
- D-4235: pilar com o topo 0,25 m abaixo do piso: o lance do Σ é de piso a piso, 1/3, e não 1/2,75.
- D-4236: viga ao lado do pilar 14 × 40: Leqv = Lapo = 0,40, sem o limite LEPMOV·bw = 0,14.
- D-4238: viga ao lado do pilar com dois cruzamentos: liga no que sai da projeção do centro.
- D-4237: viga apoiada na sapata: o apoio é o topo dela, com Σ = 1/pé-direito da planta. Pelo GREFOR.LST da OBRA-15, sapata reta de
  125 × 165 e viga de 19: Leqv 0,57 (3 × 0,19), Capo 1,65; trecho rígido 0,825 − 0,15 = 0,675. A chanfrada conta pela plataforma.
"""
import math

import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _p1(leqv, capo, soma):
    return 0.75 * leqv * capo ** 3 / 12 * soma / 1.0 / 1.1


def _edificio():
    ed = Edificio("VI.11j8", "Residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Baldrame", 2.0, 2.0, "Outro"),
        Pavimento("Piso 1", 5.0, 3.0, "Tipo"), Pavimento("Piso 2", 8.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    return ed


def _pilar(ed, nome, x, y, b, h, nasce, morre, **campos):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=ed.pavimentos[nasce].id, morre_pavimento_id=ed.pavimentos[morre - 1].id, **campos)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = b, h
    ed.pilares.append(p)
    return p


def _trechos(ed, viga, **outros):
    """[((x do começo do trecho deformável, P1 dessa ponta), (x do fim, P1))] da viga, em ordem de x do começo."""
    valores = {"portico_lepmol": 3.0, "portico_redmol": 1.0, "portico_fator_modulo": 1.1, "portico_vi_p1_modulo_tangente": 0.0,
               "portico_p1_fator_inercia": 0.75, "portico_flexibilizar_ligacoes": 1.0, **outros}
    snap = portico.gerar(Projeto(edificios=[ed], criterios=[Criterio(k, v, "edifício", ed.id) for k, v in valores.items()]), ed)
    assert not snap.erros
    nos, offs = {n.id: n for n in snap.nos}, {o.id: o.vetor for o in snap.offsets}
    trechos = [tuple((nos[no].x + (offs[off][0] if off else 0.0), mola)
                     for no, off, mola in ((b.no_i, b.offset_i, b.mola_i), (b.no_j, b.offset_j, b.mola_j)))
               for b in snap.barras if b.tipo == "portico" and any(o.elemento_id == viga.id for o in b.origem)]
    return sorted(trechos, key=lambda t: t[0][0])


def _pontas(ed, viga, **outros):
    return [ponta for trecho in _trechos(ed, viga, **outros) for ponta in trecho]


def _viga(ed, piso, pontos, b=0.19):
    v = el.Viga("VA", b=b, h=0.50, pontos=pontos)
    ed.pavimentos[piso].vigas.append(v)
    return v


@pytest.mark.parametrize("fim", [[], [(6.0, 3.0)]], ids=["reta", "que dobra adiante"])
def test_eixo_na_face_do_pilar_tem_o_trecho_rigido_inteiro_d4233(fim):
    ed = _edificio()
    for nome, x in (("P1", 0.0), ("P2", 6.0)):
        _pilar(ed, nome, x, 0.0, 0.20, 0.20, 0, 2)
    _pilar(ed, "P3", 3.0, 0.10, 0.60, 0.20, 0, 2)
    (_i, (x0, _m0)), ((x1, _m1), _j), *_dobra = _trechos(ed, _viga(ed, 2, [(0.0, 0.0), (6.0, 0.0), *fim]))
    assert (x0, x1) == pytest.approx((2.85, 3.15), abs=1e-9)


@pytest.mark.parametrize("ordem", [(1, 2), (2, 1)])
def test_pilar_que_nasce_no_topo_nao_conta_na_ligacao_d4234(ordem):
    ed = _edificio()
    baixo = _pilar(ed, "P1", 0.0, 0.0, 0.20, 0.40, 1, 2)
    cima = _pilar(ed, "P2", 0.0, 0.0, 0.20, 0.30, 2, 3, nasce_em=el.APOIOS_PILAR[3])
    baixo.id, cima.id = (f"{n}{'0' * 7}-0000-4000-8000-000000000000" for n in ordem)
    _pilar(ed, "P3", 6.0, 0.0, 0.20, 0.20, 1, 2)
    (x, mola), *_resto = _pontas(ed, _viga(ed, 2, [(0.0, 0.0), (6.0, 0.0)]))
    assert mola.inercia == pytest.approx(_p1(0.40, 0.20, 1 / 3.0), rel=1e-9)


def test_o_topo_rebaixado_nao_encurta_o_lance_da_ligacao_d4235():
    ed = _edificio()
    p = _pilar(ed, "P1", 0.0, 0.0, 0.20, 0.40, 1, 2)
    _pilar(ed, "P2", 6.0, 0.0, 0.20, 0.20, 1, 2)
    p.desnivel_topo = 0.25
    assert _pontas(ed, _viga(ed, 2, [(0.0, 0.0), (6.0, 0.0)]))[0][1].inercia == pytest.approx(_p1(0.40, 0.20, 1 / 3.0), rel=1e-9)


def test_viga_ao_lado_do_pilar_leva_o_lapo_inteiro_d4236():
    ed = _edificio()
    for nome, x in (("P1", 0.0), ("P2", 6.0)):
        _pilar(ed, nome, x, 0.0, 0.20, 0.20, 1, 2)
    p3 = _pilar(ed, "P3", 3.0, 0.13, 0.14, 0.40, 1, 2)
    p3.angulo = math.pi / 2
    pontas = _pontas(ed, _viga(ed, 2, [(0.0, 0.0), (6.0, 0.0)], b=0.14), portico_lepmol=1.0)
    assert [m.inercia for _x, m in pontas[1:3]] == pytest.approx([_p1(0.40, 0.14, 1 / 3.0)] * 2, rel=1e-9)


def _na_sapata(piso, borda=0.40, desnivel=0.0, y=0.0, modelo="VI", **outros):
    ed = _edificio()
    ed.modelo_estrutural = modelo
    p1 = _pilar(ed, "P1", 0.0, 0.0, 0.50, 0.19, piso, 2)
    _pilar(ed, "P2", 6.0, 0.0, 0.20, 0.20, piso, 2)
    ed.pavimentos[piso].sapatas.append(el.Sapata("S1", origem=(0.0, 0.0), pilares=[p1.id], altura=0.40, altura_borda=borda, folga=0.05, desnivel_topo=desnivel,
                                                 contorno=[(-0.825, -0.625), (0.825, -0.625), (0.825, 0.625), (-0.825, 0.625)]))
    return _pontas(ed, _viga(ed, piso, [(0.0, y), (6.0, y)]), **outros)


def test_viga_na_sapata_usa_as_medidas_da_sapata_d4237():
    (x0, mola0), (_x1, mola1) = _na_sapata(1)
    assert x0 == pytest.approx(0.675, abs=1e-9)
    assert mola0.inercia == pytest.approx(_p1(0.57, 1.65, 1 / 2.0), rel=1e-9)
    assert mola1.inercia == pytest.approx(_p1(0.20, 0.20, 1 / 3.0), rel=1e-9)            # sem sapata: a seção do pilar


def test_sapata_chanfrada_conta_pela_plataforma_d4237():
    """S44 da OBRA-15 (GREFOR.LST: pilar fictício de 29 × 60, o pilar de 19 × 50 mais 5 cm de cada lado)."""
    x0, mola0 = _na_sapata(1, borda=0.20)[0]
    assert x0 == pytest.approx(0.15, abs=1e-9)
    assert mola0.inercia == pytest.approx(_p1(0.29, 0.60, 1 / 2.0), rel=1e-9)


def test_na_planta_mais_baixa_a_viga_liga_sem_p1_d4237():
    x0, mola0 = _na_sapata(0)[0]
    assert x0 == pytest.approx(0.675, abs=1e-9) and mola0 is None


def test_sapata_rebaixada_d4237():
    """S8 e S46 da OBRA-15, 1,50 m abaixo da planta: a viga usa a sapata na planta intermediária; na mais baixa, sem medida, o pilar."""
    assert _na_sapata(1, desnivel=1.20)[0][0] == pytest.approx(0.675, abs=1e-9)
    x0, mola0 = _na_sapata(0, desnivel=1.20)[0]
    assert x0 == pytest.approx(0.10, abs=1e-9) and mola0 is not None


@pytest.mark.parametrize("modelo", ["IV", "VI"])
def test_eixo_fora_do_pilar_mas_sobre_a_sapata_d4237(modelo):
    _x0, mola0 = _na_sapata(1, y=0.15, modelo=modelo)[0]
    assert mola0.inercia == pytest.approx(_p1(0.57, 1.65, 1 / 2.0), rel=1e-9)


def test_criterio_volta_a_secao_do_pilar_d4237():
    x0, mola0 = _na_sapata(1, portico_trecho_rigido_no_bloco=0.0)[0]
    assert x0 == pytest.approx(0.10, abs=1e-9)
    assert mola0.inercia == pytest.approx(_p1(0.19, 0.50, 1 / 3.0), rel=1e-9)


@pytest.mark.parametrize("vao, x", [(1.15, 0.675), (0.825, 0.675), (0.824, 0.674), (0.70, 0.35)])
def test_viga_vizinha_nao_divide_o_vao_com_a_sapata_d4237(vao, x):
    """Outra viga a 1,15 m, ou no contorno da sapata (0,825): o trecho rígido vai inteiro. A 1 mm para
    dentro, a viga acaba ali (0,824 − 0,15), sem salto. Com ela sobre a sapata, na metade."""
    ed = _edificio()
    p1 = _pilar(ed, "P1", 0.0, 0.0, 0.50, 0.19, 1, 2)
    ed.pavimentos[1].sapatas.append(el.Sapata("S1", origem=(0.0, 0.0), pilares=[p1.id], altura=0.40, altura_borda=0.40,
                                              contorno=[(-0.825, -0.625), (0.825, -0.625), (0.825, 0.625), (-0.825, 0.625)]))
    for nome, y in (("P2", -2.0), ("P3", 2.0)):
        _pilar(ed, nome, vao, y, 0.20, 0.20, 1, 2)
    va = _viga(ed, 1, [(0.0, 0.0), (vao, 0.0)])
    ed.pavimentos[1].vigas.append(el.Viga("VB", b=0.19, h=0.60, pontos=[(vao, -2.0), (vao, 2.0)]))
    assert _pontas(ed, va)[0][0] == pytest.approx(x, abs=1e-9)


@pytest.mark.parametrize("ordem", [(1, 2, 3), (3, 2, 1), (2, 3, 1)])
def test_com_dois_cruzamentos_vale_o_que_sai_da_projecao_do_centro_d4238(ordem):
    """V907 no P23 e V906 no P22 da Cobertura da OBRA-15: uma viga cruza na projeção do centro do pilar (x = 3) e outra, a 15 cm dela."""
    ed = _edificio()
    for nome, x, y in (("P1", 0.0, 0.0), ("P2", 6.0, 0.0), ("P4", 3.0, 4.0)):
        _pilar(ed, nome, x, y, 0.40, 0.20, 1, 2)
    _pilar(ed, "P3", 3.0, 0.13, 0.40, 0.14, 1, 2)
    va = _viga(ed, 2, [(0.0, 0.0), (6.0, 0.0)])
    vigas = [va, el.Viga("VB", b=0.14, h=0.50, pontos=[(3.0, 0.0), (3.0, 4.0)]), el.Viga("VC", b=0.14, h=0.50, pontos=[(3.15, 0.0), (3.15, 4.0)])]
    ed.pavimentos[2].vigas = vigas
    for n, v in zip(ordem, vigas):
        v.id = f"{n}{'0' * 7}-0000-4000-8000-000000000000"
    assert [x for x, _m in _pontas(ed, va)[1:3]] == pytest.approx([3.15, 3.15], abs=1e-9)


@pytest.mark.parametrize("ordem", [(1, 2, 3), (1, 3, 2)])
@pytest.mark.parametrize("x3", [3.0, 10.0, 33.3])
def test_cruzamentos_a_mesma_distancia_valem_o_primeiro_da_viga_d4238(ordem, x3):
    ed = _edificio()
    for nome, x, y in (("P1", x3 - 3.0, 0.0), ("P2", x3 + 3.0, 0.0), ("P4", x3, 4.0)):
        _pilar(ed, nome, x, y, 0.40, 0.20, 1, 2)
    _pilar(ed, "P3", x3, 0.13, 0.40, 0.14, 1, 2)
    va = _viga(ed, 2, [(x3 - 3.0, 0.0), (x3 + 3.0, 0.0)])
    vigas = [va, *(el.Viga(f"V{x}", b=0.14, h=0.50, pontos=[(x, 0.0), (x, 4.0)]) for x in (x3 - 0.15, x3 + 0.15))]
    ed.pavimentos[2].vigas = vigas
    for n, v in zip(ordem, vigas):
        v.id = f"{n}{'0' * 7}-0000-4000-8000-000000000000"
    assert [x for x, _m in _pontas(ed, va)[1:3]] == pytest.approx([x3 - 0.15] * 2, abs=1e-9)
