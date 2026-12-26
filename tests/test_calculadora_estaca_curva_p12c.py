"""P.12c-estaca3: curva carga admissível × profundidade da ponta na calculadora de estaca.

A curva é a `curva_profundidade` do FundaCalc (o mesmo motor do ponto isolado), estendida até o fim da sondagem; a
calculadora só escolhe o trecho e acha a ponta mínima para a carga de projeto.

Oráculo [C] calculado à mão, exemplo padrão da calculadora (hélice Ø 40 cm, argila arenosa de 0 a 3 m sobre areia
argilosa, SPT 4, 6, 8, 12, 15, 20, 25, 30 de 1 a 8 m; parâmetros padrão do app; Aoki e Velloso (1975), Décourt e
Quaresma (1978), NBR 6122:2022 8.2.1.2: hélice com Rp ≤ Rl). Área da ponta A = π·0,4²/4 = 0,125664 m², perímetro
U = π·0,4 = 1,256637 m.

Ponta a 4 m:
- Aoki-Velloso (F1 = 2, F2 = 4; K·α/F2: argila arenosa 350·0,024/4 = 2,1 N, areia argilosa 600·0,03/4 = 4,5 N):
  Σ rl·Δl = 2,1·(4 + 6 + 8) + 4,5·12 = 91,8 kPa·m → Rl = 1,256637·91,8 = 115,36 kN;
  rp = 600·12/2 = 3600 kPa → Rp = 452,39 kN, limitada a Rl = 115,36 kN; Padm = (115,36 + 115,36)/2 = 115,36 kN.
- Décourt-Quaresma (hélice α = 0,30, β = 1; C = 400 kPa na areia argilosa):
  Np = (8 + 12 + 15)/3 = 11,667 → Rp = 0,30·400·11,667·0,125664 = 175,93 kN;
  Nl = (4 + 6)/2 = 5 → rl = 10·(5/3 + 1) = 26,667 kPa → Rl = 26,667·1,256637·4 = 134,04 kN;
  Rp limitada a 134,04 kN; Padm = mín(268,08/2; 134,04/4 + 134,04/1,3) = mín(134,04; 136,62) = 134,04 kN.
- Adotada (o menor dos métodos): 115,36 kN (Aoki-Velloso).

Ponta a 6 m (Décourt-Quaresma governa):
- Aoki-Velloso: Σ = 2,1·18 + 4,5·(12 + 15 + 20) = 249,3 → Rl = 313,28 kN; Rp = 600·20/2·A = 753,98 → 313,28 kN;
  Padm = 313,28 kN.
- Décourt-Quaresma: Np = (15 + 20 + 25)/3 = 20 → Rp = 0,30·400·20·A = 301,59 kN; Nl = (4 + 6 + 8 + 12)/4 = 7,5 →
  rl = 10·(7,5/3 + 1) = 35 kPa → Rl = 35·U·6 = 263,89 kN; Rp → 263,89 kN; Padm = mín(263,89; 66,0 + 203,0) = 263,89 kN.

Carga de projeto 250 kN: a 5 m a adotada é 188,50 kN (oráculo do P.12c-estaca) < 250; a 6 m, 263,89 ≥ 250 com
L = 6 m ≥ 4 m (comprimento mínimo da hélice) → a ponta mínima é 6 m.
"""
import math

import pytest

from estructo.fundacoes.estacas import calculadora as ce

A = math.pi * 0.4 ** 2 / 4
U = math.pi * 0.4


def test_oraculo_a_mao():
    assert U * (2.1 * 18 + 4.5 * 12) == pytest.approx(115.36, abs=0.01)
    assert 0.30 * 400 * (35 / 3) * A == pytest.approx(175.93, abs=0.01)
    assert 10 * (5 / 3 + 1) * U * 4 == pytest.approx(134.04, abs=0.01)
    assert U * (2.1 * 18 + 4.5 * 47) == pytest.approx(313.28, abs=0.01)
    assert 35 * U * 6 == pytest.approx(263.89, abs=0.01)
    assert 0.30 * 400 * 20 * A == pytest.approx(301.59, abs=0.01)


def _ponto(curva, z):
    return next(p for p in curva.pontos if abs(p.ponta - z) < 1e-9)


def test_curva_ate_o_fim_da_sondagem():
    c = ce.curva(ce.DadosEstacaIsolada())
    assert [p.ponta for p in c.pontos] == [1, 2, 3, 4, 5, 6, 7, 8]     # a partir de 1 m de fuste
    assert c.ponta_adotada == 5.0 and c.fim_sondagem == 8.0
    p4 = _ponto(c, 4)
    assert p4.aoki == pytest.approx(115.36, abs=0.01)
    assert p4.decourt == pytest.approx(134.04, abs=0.01)
    assert p4.admissivel == pytest.approx(115.36, abs=0.01)
    p6 = _ponto(c, 6)
    assert p6.aoki == pytest.approx(313.28, abs=0.01)
    assert p6.decourt == pytest.approx(263.89, abs=0.01)
    assert p6.admissivel == pytest.approx(263.89, abs=0.01)
    # o ponto da ponta adotada é o do cálculo isolado
    assert _ponto(c, 5).admissivel == pytest.approx(ce.calcular(ce.DadosEstacaIsolada()).padm_final)


def test_ponta_minima_para_a_carga_de_projeto():
    c = ce.curva(ce.DadosEstacaIsolada(carga_projeto=250.0))
    assert c.ponta_minima == 6.0
    assert ce.curva(ce.DadosEstacaIsolada(carga_projeto=600.0)).ponta_minima is None   # nem a 8 m atende
    assert ce.curva(ce.DadosEstacaIsolada()).ponta_minima is None                      # sem carga


def test_comprimento_minimo_do_tipo():
    """Pontos com L abaixo do mínimo do tipo (hélice: 4 m) ficam na curva, marcados, e não servem de ponta mínima."""
    c = ce.curva(ce.DadosEstacaIsolada(carga_projeto=10.0))
    assert c.comprimento_minimo == pytest.approx(4.0)
    assert [p.ponta for p in c.pontos if c.curto(p)] == [1, 2, 3]
    assert c.ponta_minima == 4.0


def test_topo_rebaixado():
    c = ce.curva(ce.DadosEstacaIsolada(topo=1.5, ponta=5.5))
    assert [p.ponta for p in c.pontos] == [3, 4, 5, 5.5, 6, 7, 8]
    assert [p.ponta for p in c.pontos if c.curto(p)] == [3, 4, 5]       # L = 1,5; 2,5; 3,5 m


# ------------------------------------------------------------------------------------------------- tela


def test_tela_curva(qtbot):
    from estructo_ui.janelas.calculadora_estaca import CalculadoraEstaca
    c = CalculadoraEstaca()
    qtbot.addWidget(c)
    assert c.curva is not None and len(c.curva.pontos) == 8
    assert c.tabela_curva.rowCount() == 8
    assert "ponta mínima" not in c.texto_curva.text()                  # sem carga de projeto
    c.com_carga.setChecked(True)
    c.carga.setValue(c.carga.value())          # a carga padrão (150 kN) atende a 5 m
    assert c.calcular()
    assert c.curva.ponta_minima == 5.0 and "5,00 m" in c.texto_curva.text()
