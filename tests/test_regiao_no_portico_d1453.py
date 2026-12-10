"""D-1453 (lista do revisor da TR.4b): a carga em região da laje (D-468) tem par no pórtico, como a cobertura (D-464)
e o reservatório (D-470): as partes que caem em viga ou pilar vão direto a eles; as da laje chegam pela transferência
da grelha.

Oráculo à mão, caso base do K.4a (L1 = [0; 4] × [0; 2,5], V1 no eixo y = 0, b = 20 cm): região [1; 3] × [0; 0,5],
q = 5 kN/m², malha de 0,10 m a partir de (1; 0). A fileira de células de centro y = 0,05 fica a menos de meia largura
(0,10) do eixo da V1: cai na viga. Área 2,0 × 0,1 = 0,2 m² → FZ = −1,0 kN na V1 do pórtico (caso Permanente). As
fileiras de centro y ≥ 0,15 caem na laje (fora do pórtico direto). Na grelha a região inteira continua: 2,0 × 0,5 × 5 =
5,0 kN.
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares

pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")

FAIXA = [(1.0, 0.0), (3.0, 0.0), (3.0, 0.5), (1.0, 0.5)]


def _com_regiao():
    proj, ed, tipo, laje = _caso()
    _pilares(ed)
    laje.cargas.append(el.CargaAplicada("Permanente", 5.0, "equipamento", regiao=list(FAIXA)))
    return proj, ed, tipo


def test_parte_da_regiao_sobre_a_viga_chega_ao_portico():
    proj, ed, _tipo = _com_regiao()
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    regiao = [c for c in p.cargas_concentradas if c.origem[0].motivo == "carga_regiao"]
    barras = {b.id: b for b in p.barras}
    assert regiao and {barras[c.barra_id].origem[0].elemento_id for c in regiao} == {"V1"}
    assert {c.caso for c in regiao} == {"Permanente"}
    assert sum(c.forca[2] for c in regiao) == pytest.approx(-1.0, abs=1e-9)


def test_grelha_continua_com_a_regiao_inteira():
    proj, ed, tipo = _com_regiao()
    g = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, 1), tipo.id, 1)
    assert cg.balanco(g)["Permanente"][0] == pytest.approx(5.0, rel=1e-9)
