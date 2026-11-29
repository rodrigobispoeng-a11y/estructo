"""Ca pelas dimensões do edifício (22/11/2026, pedido do Eng. Rodrigo; D-472).

Dimensões, à mão, no caso base do K.4a (vigas 20 × 50 no retângulo de eixos 0..4 × 0..2,5; pilares 20 × 20 nos cantos):
as faces externas das vigas e dos pilares vão de x = −0,1 a 4,1 e de y = −0,1 a 2,6.
- vento a 0° (ao longo de +x): ℓ2 = 4,2, ℓ1 = 2,7; a 90°: ℓ1 = 4,2, ℓ2 = 2,7;
- a 45°: projeções dos cantos (−0,1; −0,1) … (4,1; 2,6) em (cos 45°, sen 45°): ℓ2 = (4,1 + 2,6 + 0,1 + 0,1)/√2 =
  6,9/√2 = 4,87904; transversal (−x + y)/√2: de (−4,1 − 0,1)/√2 a (0,1 + 2,6)/√2 → ℓ1 = 6,9/√2;
- h: Fundação na cota 0 e Tipo na 3,0 → 3,0; Tipo com 3 repetições (3, 6, 9) → 9,0; início do vento em 1,0 → 8,0.

Ca: pontos das curvas lidos a olho no gráfico da norma (abaixo, junto dos testes).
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


# Oráculo independente da digitalização: pontos em que uma curva passa exatamente sobre um cruzamento das linhas de grade,
# lidos a olho no PDF da NBR 6123:2023 (ampliação de 4×, 22/11/2026). Tolerância ±0,015, aprovada pelo Eng. Rodrigo em
# 22/11/2026 (D-472): 1 pixel da figura original vale ~0,005 a 0,01 em Ca, mais a leitura.
PONTOS_FIGURA_4 = [((1.5, 3.0), 1.4), ((1.0, 1.5), 1.2), ((0.7, 1.0), 1.0)]                 # (ℓ1/ℓ2, h/ℓ1) → Ca
PONTOS_FIGURA_5 = [((0.8, 1.5), 0.9), ((0.4, 3.0), 0.8), ((2.0, 2.5), 1.1), ((0.3, 0.7), 0.7), ((0.6, 1.0), 0.8)]


@pytest.mark.parametrize("turb,pontos", [("baixa", PONTOS_FIGURA_4), ("alta", PONTOS_FIGURA_5)])
def test_curvas_digitalizadas_batem_com_a_leitura_do_grafico(turb, pontos):
    g = ar.graficos()[turb]
    for (x, y), esperado in pontos:
        ca, avisos = ar.ca_do_grafico(g, y, x)
        assert ca == pytest.approx(esperado, abs=0.015), (turb, x, y)
        assert not avisos


# Segundo oráculo, independente da digitalização: o TQS («Cálculo dos coeficientes de arrasto», turbulência baixa), tela
# enviada pelo Eng. Rodrigo em 22/11/2026; mesma tolerância ±0,015 (D-472).
PONTOS_TQS_FIGURA_4 = [((0.88, 2.77), 1.26), ((1.13, 2.44), 1.31)]                            # (ℓ1/ℓ2, h/ℓ1) → Ca


def test_ca_igual_ao_do_tqs():
    g = ar.graficos()["baixa"]
    for (x, y), esperado in PONTOS_TQS_FIGURA_4:
        assert ar.ca_do_grafico(g, y, x)[0] == pytest.approx(esperado, abs=0.015), (x, y)


def test_interpolacao_bilinear_em_log_e_fora_da_faixa():
    """Grade fictícia (só a conta): log x = (0; 1), log y = (0; 1), Ca = ((1,0; 1,2), (1,4; 2,0)) com ca[i][j] em
    (x_i, y_j). Em x = y = √10 (meio em log): (1,0 + 1,2 + 1,4 + 2,0)/4 = 1,4. Fora: a ponta, com aviso."""
    g = ar.Grafico((0.0, 1.0), (0.0, 1.0), ((1.0, 1.2), (1.4, 2.0)))
    ca, avisos = ar.ca_do_grafico(g, math.sqrt(10), math.sqrt(10))
    assert ca == pytest.approx(1.4, abs=1e-12) and not avisos
    ca, avisos = ar.ca_do_grafico(g, 0.5, 20.0)                      # y abaixo (a favor), x acima (confira)
    assert ca == pytest.approx(1.4, abs=1e-12) and len(avisos) == 2 and "confira" in avisos[0]


def test_calcular_no_caso_base_e_alta_acima_da_figura_5():
    """0°: h/ℓ1 = 3/2,7 = 1,11, ℓ1/ℓ2 = 2,7/4,2 = 0,643: entre as curvas 0,9 e 1,0 da Figura 4 (a 1,0 passa em (0,7; 1,0))."""
    ed = _edificio()
    r = ar.calcular(ed, 0.0)
    assert 0.9 <= r.ca <= 1.0 and "Figura 4" in r.motivo
    ed15 = _edificio(15)                                               # h = 45 m → h/ℓ1 = 16,7 > 6
    r = ar.calcular(ed15, 0.0, turbulencia="alta")
    assert "Figura 4" in r.motivo and any("acima da Figura 5" in a for a in r.dimensoes.avisos)


def test_turbulencia_no_arquivo_e_validacao(tmp_path):
    from estructo.modelo import ERRO, arquivo, validar
    proj, ed, _tipo, _laje = _caso()
    assert ed.vento.turbulencia == "baixa"
    ed.vento.turbulencia = "alta"
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "v.estr"))
    assert lido.edificios[0].vento.turbulencia == "alta"
    ed.vento.turbulencia = "média"
    assert any(p.caminho.endswith("vento.turbulencia") for p in validar(proj) if p.severidade == ERRO)


def test_botao_calcular_ca_preenche_a_tabela(qtbot):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janelas.edificio import JanelaEdificio
    ed = _edificio()
    j = JanelaEdificio(ed, projeto=Projeto(obra=Obra("X"), edificios=[ed]))
    qtbot.addWidget(j)
    j.calcular_ca()
    casos = {round(math.degrees(c.angulo)): c.ca for c in j.vento().casos}
    # cada caso com o Ca do domínio, com 2 casas; 0° e 180° iguais (mesmo retângulo), 90° e 270° também
    esperado = {g: ar.calcular(ed, math.radians(g)).ca for g in (0, 90, 180, 270)}
    assert casos == esperado and casos[0] == casos[180] and casos[90] == casos[270] and casos[90] > casos[0]
    ca0 = f"{esperado[0]:.2f}".replace(".", ",")
    assert "Ca pela NBR 6123:2023, 6.1.2, Figura 4:" in j.nota_ca.text()   # IU.2: sem o código da dúvida na tela
    assert f"0°: Ca = {ca0} (ℓ1 = 2,70 m; ℓ2 = 4,20 m; h = 3,00 m)" in j.nota_ca.text()
    assert "0°: NBR 6123:2023, Figura 4: h/ℓ1 = 1,11, ℓ1/ℓ2 = 0,64" in j.nota_ca.toolTip()
    j.turbulencia.setCurrentIndex(j.turbulencia.findData("alta"))
    assert j.edificio().vento.turbulencia == "alta"
