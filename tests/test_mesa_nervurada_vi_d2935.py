"""D-2935 (OBRA-7, FOR0010MSE.GRE e FOR0014MSE.GRE do TQS V22 em Modelo VI): a viga ao lado da nervurada bidirecional de capa 0,07 é T no
superelemento, com a aba de meio vazio entre as nervuras (D-1965), e o «INE a» do trecho (LDF) limita a largura colaborante total.

Caso: o edifício da VI.5b (8 × 8 m, vigas 20 × 50) com a V6 a 0,20 × 0,80 e só a L2 ao lado dela nervurada de capa 0,07, vazio de 0,46
(intereixo 0,62); a L1 sai. Oráculos: o I2 lido no .GRE dividido por 0,4 (a redução das vigas) e a conta à mão da seção T, com
A1 = b·h, A2 = aba·0,07, I = b·h³/12 + aba·0,07³/12 + A1·A2/(A1 + A2)·(h/2 − 0,035)²:
- 20 × 80, aba 0,23 (V803 e V604): I2 = 0,4195E-2 → 1,229 × b·h³/12 (à mão, 1,2291);
- «INE 30»: aba 0,10 → à mão I/(b·h³/12) = 1,1050; «INE 20»: retangular.
"""
import pytest

from estructo.analitico import cargas, portico
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo.elementos import FormaNervura

from test_vi5b_mesa_macica import _edificio

B, H, CAPA = 0.20, 0.80, 0.07
RETANGULAR = B * H ** 3 / 12


def _a_mao(aba):
    a1, a2 = B * H, aba * CAPA
    return RETANGULAR + aba * CAPA ** 3 / 12 + a1 * a2 / (a1 + a2) * (H / 2 - CAPA / 2) ** 2


def _v6(mesa_max=None, criterio=None, capa=CAPA, tipo="Nervurada"):
    proj, ed = _edificio("VI")
    piso = ed.pavimentos[1]
    piso.lajes = [lj for lj in piso.lajes if lj.nome == "L2"]
    l2 = piso.lajes[0]
    l2.tipo, l2.espessura = tipo, 0.15 + capa
    l2.nervura = el.NervuraLaje(FormaNervura("F62", "Teste", "bidirecional", 0.15, 0.62, 0.48, 0.44, 0.62, 0.48, 0.44), capa, 0.0, 0.0)
    v6 = next(v for v in piso.vigas if v.nome == "V6")
    v6.b, v6.h = B, H
    if mesa_max is not None:
        v6.secoes_trecho = [{"trecho": 0, "b": B, "h": H, "inercia": {"mesa": True, "mesa_max": mesa_max, "mesa_fixa": 0.0,
                             "torcao_propria": False, "divisor_torcao": 0.0, "divisor_flexao": 0.0, "cpt": False}}]
    if criterio is not None:
        proj.criterios.append(Criterio("portico_mesa_nervurada_vi", criterio, "edifício", ed.id))
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    secoes = {x.id: x for x in s.secoes}
    (iy,) = {round(secoes[b.secao_id].iy, 9) for b in s.barras if b.tipo == "portico" and b.origem[0].elemento_id == v6.id}
    return iy


def test_aba_de_meio_vazio_como_no_superelemento():
    iy = _v6()
    assert iy == pytest.approx(_a_mao(0.23), rel=1e-6)
    assert iy == pytest.approx(1.229 * RETANGULAR, rel=0.005)                    # o I2 do TQS / 0,4


@pytest.mark.parametrize("mesa_max, aba", [(30.0, 0.10), (20.0, 0.0), (45.2, 0.23)])
def test_largura_maxima_do_trecho(mesa_max, aba):
    assert _v6(mesa_max) == pytest.approx(_a_mao(aba), rel=1e-6)


@pytest.mark.parametrize("caso", [{"criterio": 0.0}, {"capa": 0.04}])
def test_retangular_sem_a_regra_ou_com_a_capa_fina(caso):
    assert _v6(**caso) == pytest.approx(RETANGULAR, rel=1e-6)


def _v6_entre_macicas(modelo, tipo_de_mesa, **inercia):
    proj, ed = _edificio(modelo)
    v6 = next(v for v in ed.pavimentos[1].vigas if v.nome == "V6")
    v6.mesa = tipo_de_mesa
    v6.secoes_trecho = [{"trecho": 0, "b": v6.b, "h": v6.h, "inercia": {"mesa": True, "mesa_max": 0.0, "mesa_fixa": 0.0, "torcao_propria": False,
                         "divisor_torcao": 0.0, "divisor_flexao": 0.0, "cpt": False} | inercia}]
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    secoes = {x.id: x for x in s.secoes}
    (iy,) = {round(secoes[b.secao_id].iy, 9) for b in s.barras if b.tipo == "portico" and b.origem[0].elemento_id == v6.id}
    return iy


@pytest.mark.parametrize("modelo", ["IV", "VI"])
@pytest.mark.parametrize("mesa", ["Padrão da norma", "Máxima"])
def test_largura_maxima_entre_duas_macicas(modelo, mesa):
    """V6 20 × 50 entre maciças de 12 cm, «INE 30»: abas 0,05 + 0,05. À mão: A1 = 0,100, A2 = 0,012, I = 2,08333E-3 + 0,1·0,12³/12 +
    0,0012/0,112·0,19² = 2,48452E-3. A «Máxima» parte da mesma mesa calculada (D-3950) e fica com a mesma largura."""
    assert _v6_entre_macicas(modelo, mesa, mesa_max=30.0) == pytest.approx(2.48452e-3, rel=1e-5)


def test_trecho_sem_mesa_colaborante():
    assert _v6_entre_macicas("VI", "Padrão da norma", mesa=False, mesa_max=30.0) == pytest.approx(0.2 * 0.5 ** 3 / 12, rel=1e-6)
