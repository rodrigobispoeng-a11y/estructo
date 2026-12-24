"""Auditoria de 24/12/2026: a carga pontual (e a de região e a de cobertura) da laje perto de uma viga chega INTEIRA ao pórtico.

A grelha reparte a força pontual da laje nas três pontas de barra em volta dela (D-461). Quando uma dessas pontas é a de uma
barra de viga, a parcela não passa por barra de laje e a transferência, que leva ao pórtico as forças das barras de laje, a
deixava para trás: 100 kN em (0,30; 1,20) da laje do caso base chegavam como 42,9 kN.

Oráculo (estática, à mão): FZ = 100 kN em (x, y) acrescenta ao pórtico F = 100, Σ F·y = 100·y e Σ F·x = 100·x, onde quer que
caia na laje; a região de 0,40 × 0,40 m com 50 kN/m² acrescenta 8 kN no centro dela.
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import portico
from estructo.analitico import transferencia as tr
from estructo.modelo import elementos as el
from test_cargas_k4a import _caso, _pilares

pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")


def _portico(modelo: str, mudar=lambda tipo, laje: None):
    proj, ed, tipo, laje = _caso()
    _pilares(ed)
    ed.modelo_estrutural = modelo
    mudar(tipo, laje)
    t = tr.transferir_edificio(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed)))
    assert not t.fora
    return cg.balanco(t.portico)["Permanente"]


def _acrescimo(modelo, mudar):
    return [b - a for a, b in zip(_portico(modelo), _portico(modelo, mudar), strict=True)]


@pytest.mark.parametrize("modelo", ["IV", "VI"])
@pytest.mark.parametrize("x, y", [(0.3, 1.2), (3.7, 2.3), (2.0, 1.25)])
def test_pontual_na_laje_chega_inteira(modelo, x, y):
    def mudar(tipo, _laje):
        tipo.cargas_pontuais.append(el.CargaPontual(pontos=[(x, y)], permanente=[0.0, 0.0, 100.0, 0.0, 0.0],
                                                    variavel=[0.0] * 5))
    assert _acrescimo(modelo, mudar) == pytest.approx([100.0, 100.0 * y, 100.0 * x], abs=1e-4)


def test_pontual_sobre_a_viga_continua_uma_vez_so():
    def mudar(tipo, _laje):
        tipo.cargas_pontuais.append(el.CargaPontual(pontos=[(2.0, 0.05)], permanente=[0.0, 0.0, 100.0, 0.0, 0.0],
                                                    variavel=[0.0] * 5))
    assert _acrescimo("IV", mudar) == pytest.approx([100.0, 5.0, 200.0], abs=1e-4)


def test_regiao_da_laje_encostada_na_viga_chega_inteira():
    def mudar(_tipo, laje):
        laje.cargas.append(el.CargaAplicada("Permanente", 50.0, regiao=[(3.5, 2.0), (3.9, 2.0), (3.9, 2.4), (3.5, 2.4)]))
    assert _acrescimo("IV", mudar) == pytest.approx([8.0, 8.0 * 2.2, 8.0 * 3.7], abs=1e-4)
