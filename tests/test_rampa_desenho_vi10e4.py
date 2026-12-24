"""VI.10e4: a laje de rampa de escada (D-2910) inclinada no 3D, nos cortes, no IFC e na planta.

Caso à mão: planta na cota 3,00; rampa de 4,00 × 1,00 m, 12 cm, do pé em x = 0 (desnível 2,40: cota 0,60) ao topo em x = 4
(desnível 1,20: cota 1,80). tg α = 1,20/4,00 = 0,30; cos α = 1/√(1 + 0,09) = 0,957826; espessura vertical 0,12/cos α =
0,125284 m; volume 4,00 × 1,00 × 0,125284 = 0,501135 m³."""
import math

import pytest

from estructo import corte_rebatido as cr
from estructo import planta as pl
from estructo.analitico import rampas
from estructo.desenho import cortes_edificio as ce
from estructo.geometria import encontros, solidos
from estructo.modelo import CortePlanta
from estructo.modelo import elementos as el
from estructo.modelo.muros import volume_da_malha
from tests.test_rampa_patamares_d2910 import _caso

VERTICAL = 0.12 * math.sqrt(1.09)


def _rampa(ed, tipo, laje="R1"):
    lj = next(x for x in tipo.lajes if x.id == laje)
    return solidos.solidos_da_laje_na_vista(ed, lj, tipo.id, tipo.aberturas)


def _fechada(malha) -> bool:
    lados = [m for i, j, k in malha.triangulos for m in ((i, j), (j, k), (k, i))]
    return len(set(lados)) == len(lados) and all((j, i) in set(lados) for i, j in lados)


def test_malha_inclinada_do_pe_ao_topo():
    _proj, ed, tipo = _caso()
    (p,) = _rampa(ed, tipo)
    assert isinstance(p, solidos.RampaNaVista) and p.tipo == "Laje"
    topo = {(round(x, 3), round(y, 3)): max(z for a, b, z in p.vertices if (a, b) == (x, y)) for x, y, _z in p.vertices}
    assert topo == pytest.approx({(0.0, 0.0): 0.60, (0.0, 1.0): 0.60, (4.0, 0.0): 1.80, (4.0, 1.0): 1.80})
    assert (p.z0, p.z1) == pytest.approx((0.60 - VERTICAL, 1.80))
    assert p.volume == pytest.approx(0.501135, abs=1e-6)
    assert volume_da_malha(p.vertices, p.triangulos) == pytest.approx(p.volume) and _fechada(p)


def test_furo_na_rampa_sai_da_malha():
    _proj, ed, tipo = _caso()
    tipo.lajes[0].furos = [[(1.0, 0.25), (2.0, 0.25), (2.0, 0.75), (1.0, 0.75)]]
    (p,) = _rampa(ed, tipo)
    assert p.volume == pytest.approx(3.5 * VERTICAL)
    assert volume_da_malha(p.vertices, p.triangulos) == pytest.approx(p.volume) and _fechada(p)


def test_laje_sem_rampa_continua_prisma():
    _proj, ed, tipo = _caso(com_rampa=False)
    assert all(type(p) is solidos.Prisma for p in _rampa(ed, tipo) + _rampa(ed, tipo, "L1"))


@pytest.mark.parametrize("somente", [None, {"R1"}])
def test_encontro_com_o_pilar_corta_em_3d(somente):
    """Pilar 20 × 20 no meio da rampa (x de 1,90 a 2,10): sai 0,20 × 0,20 × a espessura vertical."""
    _proj, ed, tipo = _caso()
    pilar = el.Pilar("PM", id="PM", x=2.0, y=0.5, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=ed.pavimentos[0].id)
    el.converter_pilar_antigo(ed, pilar)
    el.sincronizar_lances(ed, pilar)
    pilar.lances[0].b = pilar.lances[0].h = 0.20
    ed.pilares.append(pilar)
    todos = [p for lista in solidos.solidos_do_edificio(ed).values() for p in lista]
    saida = encontros.recortar_encontros(todos, somente)
    (p,) = saida["R1"]
    assert p.volume == pytest.approx((4.0 - 0.04) * VERTICAL, rel=1e-4)
    assert (min(v[2] for v in p.vertices), max(v[2] for v in p.vertices)) == pytest.approx((0.60 - VERTICAL, 1.80), abs=1e-5)


def test_corte_ao_longo_da_rampa():
    """Corte em y = 0,5, de x = −1 a 6: u = x + 1. A seção é o paralelogramo da rampa, não a caixa de 1,33 m de altura."""
    _proj, ed, tipo = _caso()
    corte = CortePlanta("A", (-1.0, 0.5), (6.0, 0.5), "edificio")
    g = ce.geometria(ed, corte)
    r = next(r for r in g.cortados if r.elemento_id == "R1")
    assert sorted(r.poligono) == [pytest.approx(q) for q in sorted([(1.0, 0.60 - VERTICAL), (1.0, 0.60), (5.0, 1.80 - VERTICAL),
                                                                    (5.0, 1.80)])]
    secao = next(s for s in cr.secoes_do_pavimento(ed, tipo.id, corte.a, corte.b, "completo") if s.elemento_id == "R1")
    assert secao.inclinada and (secao.z0, secao.z1) == pytest.approx((0.60 - VERTICAL, 1.80))
    assert sorted(y for _x, y in secao.contorno) == pytest.approx(sorted(0.5 + z - 3.0 for z in (0.60 - VERTICAL, 0.60,
                                                                                                1.80 - VERTICAL, 1.80)))
    assert cr.niveis_das_lajes([secao]) == []            # a marca de nível do corte é das lajes horizontais
    assert ce.dxf_do_corte(ed, corte, g=g).modelspace()


def test_rampa_vista_alem_do_corte():
    """Corte em y = −1 olhando para +y: a rampa aparece inteira como o mesmo paralelogramo, em cima e embaixo inclinada."""
    _proj, ed, tipo = _caso()
    corte = CortePlanta("A", (-1.0, -1.0), (6.0, -1.0), "edificio")
    g = ce.geometria(ed, corte)
    assert len(next(r for r in g.vistos if r.elemento_id == "R1").poligono) == 4
    inclinadas = [s for s in ce.linhas_visiveis(g) if abs(s[0] - s[2]) > 1e-3 and abs(s[1] - s[3]) > 1e-3]
    assert [abs((s[3] - s[1]) / (s[2] - s[0])) for s in inclinadas] == pytest.approx([0.30, 0.30], abs=1e-3)
    visto = next(v for v in cr.vista_alem_do_plano(ed, tipo.id, corte.a, corte.b, 3.0) if v.elemento_id == "R1")
    assert len(visto.poligono) == 4 and (visto.z0, visto.z1) == pytest.approx((0.60 - VERTICAL, 1.80))


def test_linha_escondida_atras_da_rampa():
    """O trecho de uma reta dentro do paralelogramo (1; 0) (5; 1,2) (5; 1,4) (1; 0,2): na cota 0,6 ele vai de z = 0,2 +
    0,3·(u − 1) a z = 0,3·(u − 1), ou seja, de u = 2,333 a u = 3,000."""
    poligono = ((1.0, 0.0), (5.0, 1.2), (5.0, 1.4), (1.0, 0.2))
    assert ce._trecho_dentro((0.0, 0.6), (6.0, 0.6), poligono) == pytest.approx((1 + 0.4 / 0.3, 3.0))
    assert ce._trecho_dentro((0.0, 0.6), (6.0, 0.6), poligono[::-1]) == pytest.approx((1 + 0.4 / 0.3, 3.0))
    assert ce._trecho_dentro((1.0, 0.0), (5.0, 1.2), poligono) is None        # sobre a borda
    assert ce._trecho_dentro((0.0, 2.0), (6.0, 2.0), poligono) is None


def test_planta_com_seta_de_descida_e_niveis_das_pontas():
    """Eng. Rodrigo, 24/12/2026: seta centrada, de borda a borda, no sentido que desce (do topo, x = 4, ao pé, x = 0)."""
    _proj, ed, tipo = _caso()
    f = next(f for f in pl._figuras_lajes(tipo, "ativo") if f.elemento_id == "R1")
    assert f.pontas_rampa == (((0.0, 0.5), pytest.approx(0.60)), ((4.0, 0.5), pytest.approx(1.80)))
    (a, b), *pernas = f.descida
    assert (a, b) == (pytest.approx((4.0, 0.5)), pytest.approx((0.0, 0.5))) and len(pernas) == 2
    assert all(p == b and q[0] > b[0] for p, q in pernas)
    assert f.nivel_em((0.3, 0.5)) == pytest.approx(0.60) and f.nivel_em((3.8, 0.5)) == pytest.approx(1.80)
    assert f.nivel_em((2.0, 0.1)) == pytest.approx(1.20)
    assert f.posicao_rotulo == pytest.approx((2.0, 0.24)) and f.angulo_rotulo == 0.0          # o título embaixo da seta
    pe, topo = f.marcas_da_rampa(1.0)        # 1 m = 20 mm em 1:50; 4,0 − 2 × 1,25 < 1,9: curta, as marcas em cima da seta
    assert (pe, topo) == (pytest.approx((0.25, 0.70)), pytest.approx((2.75, 0.70)))
    assert [f.nivel_em(m, 1.0) for m in (pe, topo)] == pytest.approx([0.60, 1.80])
    assert f.marcas_da_rampa(0.5) == (pytest.approx((0.25, 0.20)), pytest.approx((3.25, 0.20)))   # comprida: aos lados dele
    assert f.marcas_da_rampa(2.0)[0][1] > 1.0                                                # não cabe: fora da rampa
    outra = next(f for f in pl._figuras_lajes(tipo, "ativo") if f.elemento_id == "L1")
    assert not outra.descida and outra.nivel_em((9.0, 9.0)) == outra.nivel == pytest.approx(1.80)


def test_textos_giram_com_a_rampa_em_pe_na_planta():
    """A mesma rampa girada 90°: o texto se lê de baixo para cima, nos dois sentidos da descida."""
    assert pl._sentido_de_leitura(0.0, -1.0) == pl._sentido_de_leitura(0.0, 1.0) == (0.0, 1.0)
    assert pl._sentido_de_leitura(-1.0, 0.0) == (1.0, 0.0)
    _proj, ed, tipo = _caso()
    for laje in tipo.lajes:
        laje.contorno = [(-y, x) for x, y in laje.contorno]
    f = next(f for f in pl._figuras_lajes(tipo, "ativo") if f.elemento_id == "R1")
    assert f.angulo_rotulo == pytest.approx(90.0) and f.posicao_rotulo == pytest.approx((-0.24, 2.0))
    assert f.marcas_da_rampa(1.0) == (pytest.approx((-0.70, 0.25)), pytest.approx((-0.70, 2.75)))
    assert [f.nivel_em(m, 1.0) for m in f.marcas_da_rampa(1.0)] == pytest.approx([0.60, 1.80])


def test_marca_do_patamar_sai_de_cima_do_titulo_da_viga():
    """1:50 (1 mm = 0,05 m): a marca em (1; 0,55) cai sobre o título da viga em y = 0,5; vai a 8,5 mm acima do título."""
    laje = pl.Figura("L", "Laje", "L", (((0.0, 0.0), (3.0, 0.0), (3.0, 2.0), (0.0, 2.0)),), titulo="L",
                     posicao_rotulo=(1.5, 1.0))
    viga = pl.Figura("V", "Viga", "V", (), titulo="V101", dimensao="20/30", posicao_rotulo=(0.5, 0.5), ancora_rotulo="inicio")
    rampa = pl.Figura("R", "Laje", "R", (), pontas_rampa=(((1.0, 6.0), 0.0), ((1.0, 2.0), 1.0)))
    assert pl.marca_acima_no_patamar(laje, (1.0, 0.55), [laje, viga, rampa], 50) == pytest.approx((0.15, 1.425))
    assert pl.marca_acima_no_patamar(laje, (1.0, 0.55), [laje, viga], 50) == (1.0, 0.55)          # sem rampa, como sempre
    assert pl.marca_acima_no_patamar(laje, (1.0, 1.5), [laje, viga, rampa], 50) == (1.0, 1.5)     # não encosta no título


def test_ifc_leva_a_malha_inclinada(tmp_path):
    ifcopenshell = pytest.importorskip("ifcopenshell")
    from estructo.bim import exportar_ifc
    _proj, ed, _tipo = _caso()
    todos = [p for lista in encontros.recortar_encontros(
        [p for lista in solidos.solidos_do_edificio(ed).values() for p in lista]).values() for p in lista]
    caminho = tmp_path / "rampa.ifc"
    exportar_ifc.exportar_ifc(todos, caminho)
    f = ifcopenshell.open(str(caminho))
    laje = next(x for x in f.by_type("IfcSlab") if x.Tag == "R1")
    assert laje.Representation.Representations[0].RepresentationType == "Tessellation"


def test_ponta_vai_ao_topo_do_patamar_rebaixado():
    """D-2913: patamar no nível 1 (1,20) com mais 0,44 de rebaixo, topo em 3,00 − 1,64 = 1,36: a rampa vai de 0,60 a 1,36 no
    3D e na planta (tg α = 0,19). Na análise ela segue nos vértices (1,20), como o TQS."""
    _proj, ed, tipo = _caso()
    next(x for x in tipo.lajes if x.id == "L1").rebaixo = 0.44
    (p,) = _rampa(ed, tipo)
    (patamar,) = _rampa(ed, tipo, "L1")
    assert p.cotas_em(4.0, 0.5)[1] == pytest.approx(1.36) == patamar.z1 and p.cotas_em(0.0, 0.5)[1] == pytest.approx(0.60)
    f = next(f for f in pl._figuras_lajes(tipo, "ativo") if f.elemento_id == "R1")
    assert [z for _q, z in f.pontas_rampa] == pytest.approx([0.60, 1.36])
    assert [d for _q, d in rampas.extremos(tipo.lajes[0])] == [2.40, 1.20]


def test_rampa_acompanha_o_patamar_na_edicao():
    """Rebaixar o patamar com o 3D aberto refaz a rampa, e o corte guardado também."""
    from estructo.cena3d import Cena3D, RendererNulo
    from estructo.modelo import comandos as cm
    _proj, ed, tipo = _caso()
    cena = Cena3D(RendererNulo())
    cena.carregar(ed)
    corte = ((-1.0, 0.5), (6.0, 0.5))

    def topo_no_corte():
        return next(s for s in cr.secoes_do_pavimento(ed, tipo.id, *corte, "completo") if s.elemento_id == "R1").z1
    assert topo_no_corte() == pytest.approx(1.80)
    dif = cm.alterar(ed, "L1", rebaixo=0.44)
    cm.aplicar(ed, dif)
    cena.aplicar(dif)
    assert max(p.z1 for p in cena.por_elemento["R1"]) == pytest.approx(1.36) == topo_no_corte()
