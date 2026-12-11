"""D-1675 (11/12/2026, thread «Igualar as reações da Park View ao TQS»): carga pontual sobre pilar entra uma vez só no
pórtico.

A OBRA-4 (06-TIPO, 13 repetições) tem 19 cargas pontuais permanentes do LDF sobre pilares de laje nervurada sem viga.
O pórtico põe cada uma no lance que chega à planta (D-461); a grelha a põe na ponta de barra dentro do pilar, que ali é
barra de LAJE, e a transferência leva ao pórtico as forças das pontas das barras de laje: a carga subia de novo.
Medido: 7,33 tf a mais por andar (permanente do pórtico 210,3 tf × 203,0 tf da soma de cargas do andar).

Oráculo (estática, à mão): laje L1 4,00 × 2,50 sem vigas sobre os pilares 20 × 20 dos cantos (caso base do S.3b); uma
carga pontual FZ = 5 kN permanente no P3 (4,00; 2,50). A soma das reações verticais do pórtico, depois da
transferência, cresce exatamente 5 kN em relação ao mesmo edifício sem a carga (antes da correção crescia 10 kN). A
grelha continua com a carga (balanço do caso Permanente com os 5 kN a mais), como no D-461.
"""
import pytest

from estructo.analitico import cargas, portico, transferencia as tr
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from test_grelha_pavimento import _caso, _gerar

pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")


def _transferido(carga):
    proj, ed, cob, laje = _caso(plastifica=False, vigas=())
    laje.cargas.append(el.CargaAplicada("Permanente", 2.0))
    for chave in ("grelha_apoio_elastico_independente", "grelha_apoio_laje_pilar_independente", "portico_secao_t",
                  "portico_flexibilizar_ligacoes"):
        proj.criterios.append(Criterio(chave, 0.0, "edifício", ed.id))
    if carga:
        cob.cargas_pontuais.append(el.CargaPontual(pontos=[(4.0, 2.5)], permanente=[0.0, 0.0, 5.0, 0.0, 0.0],
                                                   variavel=[0.0] * 5, nome="P3-C1"))
    g = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = tr.transferir(p, [g])
    r = ss.resolver_snapshot(t.portico, "Permanente")
    return g, sum(v[2] for v in r.reacoes.values())


def test_carga_no_pilar_sobe_uma_vez_so():
    g0, sem = _transferido(False)
    g1, com = _transferido(True)
    assert com - sem == pytest.approx(5.0, abs=1e-6)
    tipos = {b.id: b.tipo for b in g1.barras}
    pontuais = [c for c in g1.cargas_concentradas if c.origem[0].motivo == "carga_pontual"]
    assert [tipos[c.barra_id] for c in pontuais] == ["grelha_laje"]           # o caso que duplicava
    assert pontuais[0].origem[0].papel == cargas.PAPEL_NO_PILAR
    b0, b1 = cargas.balanco(g0)["Permanente"], cargas.balanco(g1)["Permanente"]
    assert b1[0] - b0[0] == pytest.approx(5.0, abs=1e-9)                     # a grelha continua com a carga
