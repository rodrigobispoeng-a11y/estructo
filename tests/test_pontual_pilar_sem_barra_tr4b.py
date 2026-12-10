"""TR.4b (10/12/2026, thread «Igualar a grelha das treliçadas ao TQS»), D-1437.

Carga pontual que cai num pilar sem viga nem laje na planta. O .GRE do TQS (OBRA-2, Cobertura, V22) põe um nó isolado
com o apoio do pilar (P20 e P21: nós 3400 e 3397, FORCAS de 3 tf, RESTRICOES «E E R» e nenhuma barra): a reação é a
própria carga e o resto da grelha não muda. O Estructo levava a carga à ponta de barra mais próxima com o momento do
transporte r × F: o P20 da OBRA-2 está a 2,905 m da ponta do beiral L122, e a ponta ganhava 29,42 × 2,905 = 85,46 kN·m.
O beiral girava, a V142 descia 43 mm (TQS 19 mm) e o negativo das treliçadas L107/L114/L115 saía 2 a 3 vezes o do TQS.

Oráculo (estática, à mão): no caso base do K.4a (laje 4,00 × 2,50 com as vigas nos eixos e pilares 20 × 20 nos
cantos) um pilar P5 isolado em (6,0; 1,25), 20 × 20, sem barra chegando, recebe FZ = 30 kN permanente.
- Grelha: nenhuma força concentrada dela; o balanço do caso Permanente fica (0; 0; 0) e os deslocamentos são os da
  grelha sem a carga (a carga não toca a laje nem as vigas).
- Pórtico: a carga vai inteira ao lance do P5 (FZ = −30 kN), como toda carga pontual em pilar (D-461).
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares

pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")


def _com_pilar_isolado(carga=True):
    proj, ed, tipo, _laje = _caso()
    _pilares(ed)
    fund = ed.pavimentos[0]
    p5 = el.Pilar("P5", x=6.0, y=1.25, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
    el.converter_pilar_antigo(ed, p5)
    el.sincronizar_lances(ed, p5)
    for lc in p5.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p5)
    if carga:
        tipo.cargas_pontuais.append(el.CargaPontual(pontos=[(6.0, 1.25)], permanente=[0.0, 0.0, 30.0, 0.0, 0.0],
                                                    variavel=[0.0] * 5, nome="P5-C1"))
    return proj, ed, tipo


def _grelha(proj, ed, tipo):
    return cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, 1), tipo.id, 1)


def test_carga_no_pilar_sem_barra_fica_fora_da_grelha():
    proj, ed, tipo = _com_pilar_isolado()
    g = _grelha(proj, ed, tipo)
    assert not [c for c in g.cargas_concentradas if c.origem[0].motivo == "carga_pontual"]
    assert cg.balanco(g)["Permanente"] == pytest.approx((0.0, 0.0, 0.0), abs=1e-12)
    codigos = {d.codigo for d in g.diagnosticos}
    assert "K4-PONTUAL-PILAR-SEM-BARRA" in codigos and "K3-PILAR-SEM-BARRA" in codigos
    assert "K4-PONTUAL-FORA" not in codigos


def test_grelha_igual_a_sem_a_carga():
    def uz_por_ponto(carga):
        proj, ed, tipo = _com_pilar_isolado(carga)
        g = _grelha(proj, ed, tipo)
        r = ss.resolver_snapshot(g, "Permanente" if carga else "PP")
        return {(round(n.x, 6), round(n.y, 6)): r.deslocamentos[n.id][2] for n in g.nos if n.id in r.deslocamentos}
    com = uz_por_ponto(True)
    assert com and max(abs(v) for v in com.values()) == pytest.approx(0.0, abs=1e-15)   # o caso só tem a carga do P5
    assert com.keys() == uz_por_ponto(False).keys()


def test_portico_recebe_a_carga_inteira_no_pilar():
    proj, ed, _tipo = _com_pilar_isolado()
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    p5 = next(x.id for x in ed.pilares if x.nome == "P5")
    pontuais = [c for c in p.cargas_concentradas if c.origem[0].motivo == "carga_pontual"]
    barras = {b.id: b for b in p.barras}
    assert len(pontuais) == 1 and pontuais[0].forca[2] == pytest.approx(-30.0)
    assert barras[pontuais[0].barra_id].origem[0].elemento_id == p5
