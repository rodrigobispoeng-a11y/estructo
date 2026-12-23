"""VI.11d2s10 (D-2627): a meia faixa de vento acima de um piso entra no pé dos lances que nascem nele, como o TQS.

Oráculo do TQS: FOR0001.POR do edifício de validação com Ático recuado. No nível da Cobertura a parte da faixa do Ático
aparece só nos 4 pilares do Ático e a resultante fica entre o centro da fachada do Tipo e o do Ático (braço de 11,56 m
no vento 90°, contra 12,00 m com a força inteira no centro do Tipo).

Caso reduzido à mão (modelo de `test_vento_portico` sem excentricidade): Tipo em z = 3 m com 4 pilares em x = 0 e 4 m
(fachada de −0,1 a 4,1 m = 4,2 m, centro 2,0) e Ático em z = 6 m com P1 e P4 (x = 0) e P5 e P6 (x = 2,0, nascem nas
vigas do Tipo): fachada de −0,1 a 2,1 m = 2,2 m, centro 1,0. As duas faixas têm o meio abaixo de 5 m, então o mesmo q.
Vento 90°, Ca = 1,3: F1 = q·1,3·4,2·3 e F2 = q·1,3·2,2·3. Em z = 3 m: F1/2 nos 4 pilares que chegam (F1/8 em cada, por
simetria) e F2/2 nos 4 pés dos lances de cima (F2/8 em cada). P1 e P4 somam as duas; P2 e P3 só F1/8; P5 e P6 só F2/8.
Braço = (4,2·2,0 + 2,2·1,0)/(4,2 + 2,2) = 10,6/6,4 = 1,65625 m; pela regra antiga (D-366), 2,0 m.
"""
import math

import pytest
from test_cargas_k4a import _caso, _pilares
from test_vento_portico import _q

from estructo import criterios as cr
from estructo.analitico import portico
from estructo.analitico import vento as vt
from estructo.modelo import Criterio, Pavimento
from estructo.modelo import elementos as el
from estructo.modelo.vento import CasoVento

CASO = "Vento 90°"


def _pilar(ed, nome, x, y, nasce, morre):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce, morre_pavimento_id=morre)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    return p


def _modelo(excentricidade=0.0):
    proj, ed, tipo, _laje = _caso()
    ed.pavimentos.append(Pavimento("Ático", 6.0, 3.0, "Cobertura"))
    atico = ed.pavimentos[2]
    _pilares(ed)
    fund = ed.pavimentos[0]
    # P1 e P4 (x = 0) sobem até o Ático; P5 e P6 nascem nas vigas do Tipo, em x = 2,0
    ed.pilares = [_pilar(ed, "P1", 0.0, 0.0, fund.id, tipo.id), _pilar(ed, "P2", 4.0, 0.0, fund.id, fund.id),
                  _pilar(ed, "P3", 4.0, 2.5, fund.id, fund.id), _pilar(ed, "P4", 0.0, 2.5, fund.id, tipo.id),
                  _pilar(ed, "P5", 2.0, 0.0, tipo.id, tipo.id), _pilar(ed, "P6", 2.0, 2.5, tipo.id, tipo.id)]
    for nome, pts in {"V1": [(0.0, 0.0), (2.0, 0.0)], "V2": [(0.0, 2.5), (2.0, 2.5)],
                      "V3": [(0.0, 0.0), (0.0, 2.5)], "V4": [(2.0, 0.0), (2.0, 2.5)]}.items():
        atico.vigas.append(el.Viga(nome, id=f"A{nome}", b=0.20, h=0.50, pontos=pts))
    ed.vento.v0, ed.vento.categoria, ed.vento.classe = 40.0, "II", "A"
    ed.vento.excentricidade = excentricidade
    ed.vento.casos = [CasoVento(math.pi / 2, ca=1.3)]
    return proj, ed


def _cargas(ligado, excentricidade=0.0, caso=CASO, base=False):
    proj, ed = _modelo(excentricidade)
    snap = portico.gerar(proj, ed)
    casos, _ = vt.casos_do_edificio(proj, ed)
    s, avisos = vt.com_vento(snap, ed, casos, base_no_primeiro_piso=base, faixa_de_cima_no_pe=ligado)
    assert avisos == []
    nos = {n.id: n for n in s.nos}
    return {(round(nos[c.no].x, 3), round(nos[c.no].y, 3), round(nos[c.no].z, 3)): c for c in s.cargas_nodais
            if c.caso == caso}


def test_meia_faixa_de_cima_no_pe_dos_lances_do_atico():
    f1, f2 = _q() * 1.3 * 4.2 * 3.0, _q() * 1.3 * 2.2 * 3.0
    cargas = _cargas(True)
    piso = {(x, y): c.forca[1] for (x, y, z), c in cargas.items() if z == 3.0}
    esperado = {(0.0, 0.0): (f1 + f2) / 8, (0.0, 2.5): (f1 + f2) / 8, (4.0, 0.0): f1 / 8, (4.0, 2.5): f1 / 8,
                (2.0, 0.0): f2 / 8, (2.0, 2.5): f2 / 8}
    assert piso == pytest.approx(esperado, rel=1e-6)
    braco = sum(x * f for (x, _y), f in piso.items()) / sum(piso.values())
    assert braco == pytest.approx(1.65625, rel=1e-6)
    # o topo não muda: F2/2 nos 4 pilares do Ático
    topo = {(x, y): c.forca[1] for (x, y, z), c in cargas.items() if z == 6.0}
    assert len(topo) == 4 and all(f == pytest.approx(f2 / 8, rel=1e-6) for f in topo.values())


def test_excentricidade_pela_largura_de_cada_planta_e_base_no_primeiro_piso():
    """À mão, e = 7,5 % de cada fachada: centros 2,0 + 0,315 = 2,315 m e 1,0 + 0,165 = 1,165 m. Com a base no 1º piso, a
    planta de baixo recebe a faixa inteira F1 (as duas metades) e a de cima, F2/2."""
    f1, f2 = _q() * 1.3 * 4.2 * 3.0, _q() * 1.3 * 2.2 * 3.0
    for base, parte in ((False, f1 / 2), (True, f1)):
        for sinal, nome in ((-1, "Vento 90° +e"), (1, "Vento 90° -e")):
            piso = [(k[0], c.forca[1]) for k, c in _cargas(True, 7.5, nome, base).items() if k[2] == 3.0]
            total = sum(f for _x, f in piso)
            assert total == pytest.approx(parte + f2 / 2, rel=1e-6)
            # vento a 90°: a transversal aponta para −x, então +e desloca a resultante para −x
            esperado = (parte * (2.0 + sinal * 0.315) + f2 / 2 * (1.0 + sinal * 0.165)) / total
            assert sum(x * f for x, f in piso) / total == pytest.approx(esperado, rel=1e-5)


def test_criterio_desligado_volta_a_forca_inteira_no_centro_do_piso():
    f1, f2 = _q() * 1.3 * 4.2 * 3.0, _q() * 1.3 * 2.2 * 3.0
    piso = {(x, y): c.forca[1] for (x, y, z), c in _cargas(False).items() if z == 3.0}
    assert set(piso) == {(0.0, 0.0), (0.0, 2.5), (4.0, 0.0), (4.0, 2.5)}
    assert sum(piso.values()) == pytest.approx((f1 + f2) / 2, rel=1e-6)
    assert sum(x * f for (x, _y), f in piso.items()) / sum(piso.values()) == pytest.approx(2.0, rel=1e-6)


def test_plantas_iguais_nao_mudam_com_o_criterio():
    from test_vento_portico import _modelo as iguais
    proj, ed = iguais()
    snap = portico.gerar(proj, ed)
    casos, _ = vt.casos_do_edificio(proj, ed)
    assert vt.com_vento(snap, ed, casos)[0] == vt.com_vento(snap, ed, casos, faixa_de_cima_no_pe=True)[0]


def test_criterio_padrao_como_o_tqs():
    d = cr.POR_CHAVE["vento_faixa_de_cima_no_pe"]
    assert d.tipo == "sim/não" and d.padrao is True
    proj, ed = _modelo()
    assert vt.faixa_de_cima_no_pe(proj, ed) is True
    proj.criterios.append(Criterio("vento_faixa_de_cima_no_pe", False, "edifício", ed.id))
    assert vt.faixa_de_cima_no_pe(proj, ed) is False
