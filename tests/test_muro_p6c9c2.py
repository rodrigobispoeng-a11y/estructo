"""P.6c9c2: carga no topo do fuste na estabilidade do motor (`motor.estabilidade.forcas_do_topo`).

Muro do `test_muro_estabilidade_s7f` (H = 3,0; h = 0,4; B = 2,0; a = 0,3; t = 0,2; talão 1,5 m; Rankine γ = 18,
φ' = 30°, Ka = 1/3; sem sobrecarga e sem água; φ' da base 30°, δ = 2/3·30° = 20°). Oráculo à mão por metro (Das,
*Principles of Foundation Engineering*, 7.ª ed., cap. 8; pesos e empuxo do S.7f: N = 103,2 kN, ΣW·x = 112,95 kN·m em
torno da aresta da ponta, E = 27,0 kN a 1,0 m):
- carga permanente no topo N = 10 kN/m na superfície média do topo, x_c = 0,3 + 0,2/2 = 0,4 m, sem momento:
  ΣV = 113,2; ΣM_estab = 112,95 + 10·0,4 = 116,95; FS tombamento = 116,95/27,0 = 4,331481;
  FS deslizamento = 113,2·tg 20°/27,0 = 41,20140/27,0 = 1,525978;
- a mesma com M = 2 kN·m/m tracionando o aterro (carga deslocada 0,2 m para a frente): ΣM_estab = 116,95 − 2 =
  114,95; FS tombamento = 4,257407; deslizamento igual (1,525978);
- carga variável no topo 5 kN/m, M = 0: fora do tombamento e do deslizamento (FS = 112,95/27 = 4,183333 e
  103,2·tg 20°/27 = 1,391175); entra na σmáx do pior caso: N = 108,2; M = 112,95 + 5·0,4 − 27,0 = 87,95;
  x = 87,95/108,2 = 0,812847; e = 1,0 − 0,812847 = 0,187153 < B/6; σmáx = 108,2/2·(1 + 6·0,187153/2) =
  54,1·1,561460 = 84,4750 kPa (sem a carga, 77,475 kPa, oráculo do S.7f).
"""
from __future__ import annotations

import math

import pytest

from estructo.fundacoes.muros import estabilidade as es
from estructo.fundacoes.muros.motor import estabilidade as me
from estructo.modelo import muros as mu

from tests.test_muro_estabilidade_s7f import _projeto

TG20 = math.tan(math.radians(20.0))


def _seg(*cargas):
    proj, ed, m, _snap = _projeto()
    s = es.trecho_do_muro(ed, m, mu.etapas_efetivas(ed, m)[-1], proj)
    s["cargas_topo"] = list(cargas)
    return s


def _td(s):
    r = me.verificar_tombamento_deslizamento(s)
    return r["tombamento"]["FS"], r["deslizamento"]["FS"]


def test_sem_carga_e_o_s7f():
    t, d = _td(_seg())
    assert t == pytest.approx(112.95 / 27.0, rel=1e-6) and d == pytest.approx(103.2 * TG20 / 27.0, rel=1e-6)


def test_permanente_no_topo():
    t, d = _td(_seg(dict(nome="PP das peças", N=10.0, M=0.0, permanente=True)))
    assert t == pytest.approx(116.95 / 27.0, rel=1e-6)
    assert d == pytest.approx(113.2 * TG20 / 27.0, rel=1e-6)


def test_permanente_excentrica_tira_braco():
    t, d = _td(_seg(dict(nome="PP", N=10.0, M=2.0, permanente=True)))
    assert t == pytest.approx(114.95 / 27.0, rel=1e-6)
    assert d == pytest.approx(113.2 * TG20 / 27.0, rel=1e-6)


def test_variavel_so_onde_desfavorece():
    s = _seg(dict(nome="Variável", N=5.0, M=0.0, permanente=False))
    t, d = _td(s)
    assert t == pytest.approx(112.95 / 27.0, rel=1e-6) and d == pytest.approx(103.2 * TG20 / 27.0, rel=1e-6)
    r = me.tensoes_base(s)
    sig = next(c for c in r["checks"] if str(c["verificacao"]).startswith("Tensão"))
    assert sig["valor"] == pytest.approx(84.4750, rel=1e-5)
    assert me.tensoes_base(_seg())["checks"]
    sig0 = next(c for c in me.tensoes_base(_seg())["checks"] if str(c["verificacao"]).startswith("Tensão"))
    assert sig0["valor"] == pytest.approx(77.475, rel=1e-5)


def test_forcas_do_topo_no_ponto_certo():
    """x_c = 0,4; y = H = 3,0; M em torno da ponta = 10·0,4 − 1 = 3,0."""
    (f,) = me.forcas_do_topo(_seg(dict(nome="PP", N=10.0, M=1.0, permanente=True)))
    assert f["x"] == pytest.approx(0.4) and f["y"] == pytest.approx(3.0) and f["V"] == pytest.approx(10.0)
    assert f["M"] == pytest.approx(3.0) and f["uso"] == me.USO_SEMPRE and f["M_topo"] == pytest.approx(1.0)


def test_variavel_que_tomba_entra_no_tombamento():
    """Variável N = 5 e M = 10 (binário tombador): a parte vertical ajuda (fora); o binário entra sempre, no
    tombador (Das, ΣMR/ΣMO; a forma conservadora, como a subpressão na D-31): FS = 112,95/(27,0 + 10,0) = 3,052703;
    deslizamento sem a vertical, 1,391175."""
    t, d = _td(_seg(dict(nome="Variável", N=5.0, M=10.0, permanente=False)))
    assert t == pytest.approx(112.95 / 37.0, rel=1e-6)
    assert d == pytest.approx(103.2 * TG20 / 27.0, rel=1e-6)


def test_variavel_de_tracao_entra_no_deslizamento():
    """Variável N = −20 (tração no topo): entra sempre. ΣV = 83,2; FS deslizamento = 83,2·tg 20°/27,0 = 1,121607;
    o momento dela em torno da ponta, −20·0,4 = −8, é tombador: FS tombamento = 112,95/(27,0 + 8,0) = 3,227143."""
    t, d = _td(_seg(dict(nome="Variável", N=-20.0, M=0.0, permanente=False)))
    assert d == pytest.approx(83.2 * TG20 / 27.0, rel=1e-6)
    assert t == pytest.approx(112.95 / 35.0, rel=1e-6)


def test_permanente_tombadora_vai_ao_denominador():
    """Permanente N = 10 com M = 6 (muito excêntrica para a frente): em torno da ponta 10·0,4 − 6 = −2, tombador:
    FS = 112,95/(27,0 + 2,0) = 3,894828; deslizamento 113,2·tg 20°/27 = 1,525978."""
    t, d = _td(_seg(dict(nome="PP", N=10.0, M=6.0, permanente=True)))
    assert t == pytest.approx(112.95 / 29.0, rel=1e-6) and d == pytest.approx(113.2 * TG20 / 27.0, rel=1e-6)


def test_variaveis_de_casos_diferentes_sao_familias_separadas():
    """Q1 (N = 20, M = 0) e Q2 (N = 0, M = −15, binário estabilizante): a σmáx é a de Q1 sozinha, sem o alívio de Q2.
    N = 123,2; M = 112,95 + 20·0,4 − 27,0 = 93,95; x = 0,762581; e = 0,237419; σmáx = 61,6·(1 + 6·0,237419/2) =
    61,6·1,712257 = 105,4750 kPa."""
    s = _seg(dict(nome="Q1", N=20.0, M=0.0, permanente=False), dict(nome="Q2", N=0.0, M=-15.0, permanente=False))
    sig = next(c for c in me.tensoes_base(s)["checks"] if str(c["verificacao"]).startswith("Tensão"))
    assert sig["valor"] == pytest.approx(105.4750, rel=1e-5)
