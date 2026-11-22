"""Ca pelas dimensões do edifício (22/11/2026, pedido do Eng. Rodrigo; D-472).

Dimensões, à mão, no caso base do K.4a (vigas 20 × 50 no retângulo de eixos 0..4 × 0..2,5; pilares 20 × 20 nos cantos):
as faces externas das vigas e dos pilares vão de x = −0,1 a 4,1 e de y = −0,1 a 2,6.
- vento a 0° (ao longo de +x): ℓ2 = 4,2, ℓ1 = 2,7; a 90°: ℓ1 = 4,2, ℓ2 = 2,7;
- a 45°: projeções dos cantos (−0,1; −0,1) … (4,1; 2,6) em (cos 45°, sen 45°): ℓ2 = (4,1 + 2,6 + 0,1 + 0,1)/√2 =
  6,9/√2 = 4,87904; transversal (−x + y)/√2: de (−4,1 − 0,1)/√2 a (0,1 + 2,6)/√2 → ℓ1 = 6,9/√2;
- h: Fundação na cota 0 e Tipo na 3,0 → 3,0; Tipo com 3 repetições (3, 6, 9) → 9,0; início do vento em 1,0 → 8,0.

Interpolação (curvas fictícias só para conferir a conta, não são da norma): curvas h/ℓ1 = 1 → (ℓ1/ℓ2, Ca) =
(0,5; 1,0), (1,0; 1,2); h/ℓ1 = 2 → (0,5; 1,1), (1,0; 1,5). Em h/ℓ1 = 1,5 e ℓ1/ℓ2 = 0,75: na curva 1, 1,1; na curva
2, 1,3; entre elas, 1,2. Fora da faixa: ℓ1/ℓ2 = 3 → ponta (1,2 e 1,5); h/ℓ1 = 5 → curva 2.
"""
import math

import pytest

from estructo.cargas import arrasto as ar

from test_cargas_k4a import _caso, _pilares


def _edificio(repeticoes=1):
    _proj, ed, _tipo, _laje = _caso(repeticoes)
    _pilares(ed)
    return ed


def test_dimensoes_por_angulo():
    ed = _edificio()
    d0 = ar.dimensoes(ed, 0.0)
    assert (d0.l1, d0.l2, d0.h) == pytest.approx((2.7, 4.2, 3.0), abs=1e-9) and not d0.avisos
    d90 = ar.dimensoes(ed, math.pi / 2)
    assert (d90.l1, d90.l2) == pytest.approx((4.2, 2.7), abs=1e-9) and not d90.avisos
    d45 = ar.dimensoes(ed, math.pi / 4)
    assert (d45.l1, d45.l2) == pytest.approx((6.9 / math.sqrt(2), 6.9 / math.sqrt(2)), abs=1e-9)
    assert d45.avisos and "45.0°" in d45.avisos[0]


def test_altura_com_repeticoes_e_cota_inicial():
    ed = _edificio(3)
    assert ar.dimensoes(ed, 0.0).h == pytest.approx(9.0)
    assert ar.dimensoes(ed, 0.0, 1.0).h == pytest.approx(8.0)
    with pytest.raises(ValueError):
        ar.dimensoes(ed, 0.0, 9.0)


def test_interpolacao_das_curvas():
    curvas = ((1.0, ((0.5, 1.0), (1.0, 1.2))), (2.0, ((0.5, 1.1), (1.0, 1.5))))
    assert ar.ca_do_grafico(curvas, 1.5, 0.75) == pytest.approx(1.2, abs=1e-12)
    assert ar.ca_do_grafico(curvas, 1.0, 3.0) == pytest.approx(1.2, abs=1e-12)
    assert ar.ca_do_grafico(curvas, 5.0, 0.75) == pytest.approx(1.3, abs=1e-12)
    assert ar.ca_do_grafico(curvas, 0.2, 0.2) == pytest.approx(1.0, abs=1e-12)


def test_sem_curvas_recusa_com_motivo(monkeypatch):
    ed = _edificio()
    monkeypatch.setitem(ar.CURVAS, "baixa", ())
    r = ar.calcular(ed, 0.0)
    assert r.ca is None and "Figura 4" in r.motivo and r.dimensoes.l1 == pytest.approx(2.7)
    monkeypatch.setitem(ar.CURVAS, "alta", ((1.0, ((0.5, 1.0), (1.0, 1.2))),))
    r = ar.calcular(ed, 0.0, turbulencia="alta")       # h/ℓ1 = 3/2,7; ℓ1/ℓ2 = 2,7/4,2 = 0,642857 → 1,0571429
    assert r.ca == pytest.approx(1.0 + 0.2 * (2.7 / 4.2 - 0.5) / 0.5, rel=1e-12) and "Figura 5" in r.motivo


def test_turbulencia_no_arquivo_e_validacao(tmp_path):
    from estructo.modelo import ERRO, arquivo, validar
    proj, ed, _tipo, _laje = _caso()
    assert ed.vento.turbulencia == "baixa"
    ed.vento.turbulencia = "alta"
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "v.estr"))
    assert lido.edificios[0].vento.turbulencia == "alta"
    ed.vento.turbulencia = "média"
    assert any(p.caminho.endswith("vento.turbulencia") for p in validar(proj) if p.severidade == ERRO)


def test_botao_calcular_ca_preenche_a_tabela(qtbot, monkeypatch):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janelas.edificio import JanelaEdificio
    ed = _edificio()
    monkeypatch.setitem(ar.CURVAS, "baixa", ((1.0, ((0.5, 1.0), (1.0, 1.2))),))   # fictícia, só a conta
    j = JanelaEdificio(ed, projeto=Projeto(obra=Obra("X"), edificios=[ed]))
    qtbot.addWidget(j)
    j.calcular_ca()
    casos = {round(math.degrees(c.angulo)): c.ca for c in j.vento().casos}
    # 0° e 180°: ℓ1/ℓ2 = 2,7/4,2 → 1,0 + 0,4·0,142857 = 1,057 → 1,06; 90° e 270°: ℓ1/ℓ2 = 4,2/2,7 > 1 → 1,2
    assert casos == {0: 1.06, 180: 1.06, 90: 1.2, 270: 1.2}
    assert "0°: Ca = 1,06; ℓ1 = 2,70 m, ℓ2 = 4,20 m, h = 3,00 m (NBR 6123:2023, Figura 4: h/ℓ1 = 1,11, ℓ1/ℓ2 = 0,64)" \
        in j.nota_ca.text()
    j.turbulencia.setCurrentIndex(j.turbulencia.findData("alta"))
    assert j.edificio().vento.turbulencia == "alta"
