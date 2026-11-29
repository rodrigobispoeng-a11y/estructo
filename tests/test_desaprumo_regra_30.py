"""S.11e3 (D-376): vento × desaprumo pela regra de 30 % da NBR 6118:2023, 11.3.3.4.1.

O item compara a ação do vento com a do desaprumo em cada direção:
- 30 % do vento maior que o desaprumo: só o vento (o desaprumo da direção não entra);
- vento menor que 30 % do desaprumo: só o desaprumo, com θ1 ≥ θ1,mín = 1/300;
- entre os dois: vento e desaprumo combinados, sem o θ1,mín (θ1 = 1/(100·√H), até 1/200).
A «ação» é comparada pelo momento de tombamento característico na base (o M1 do vento e o Mig do desaprumo, como no
PORALF do TQS). O desaprumo é medido com θ1 sem o mínimo.

Oráculo à mão (modelo de `test_vento_portico`: pisos a 3 e 6 m, H = 6 m):
θ1 = 1/(100·√6) = 1/244,9 = 0,0040825 (> 1/300; o mínimo não age e o máximo 1/200 também não).
Mig = θ1·Σ V·(z − z0) com as cargas verticais características do pórtico (PP + Permanente + Variável), calculado
pela soma das próprias cargas do pórtico (cada carga com a cota do seu ponto; nas distribuídas o centro do trecho).
O vento varia com V0: M1 ∝ V0². Os três regimes saem escolhendo V0 a partir da razão M1/Mig medida com V0 = 40.
"""
import math

import pytest
from test_vento_portico import _modelo

from estructo.analitico import cargas, portico
from estructo.analitico import desaprumo as dp
from estructo.analitico import vento as vt
from estructo.modelo import Criterio


def test_regime_pela_regra_de_30():
    assert dp.regime_vento_desaprumo(100.0, 29.9) == "vento"
    assert dp.regime_vento_desaprumo(100.0, 30.0) == "combinados"        # 30 % igual: não é «maior»
    assert dp.regime_vento_desaprumo(100.0, 333.0) == "combinados"
    assert dp.regime_vento_desaprumo(100.0, 334.0) == "desaprumo"        # 100 < 0,3·334 = 100,2
    assert dp.regime_vento_desaprumo(0.0, 10.0) == "desaprumo"           # sem vento na direção


def test_theta1_sem_o_minimo():
    assert dp.theta1(6.0, minimo=False) == pytest.approx(1 / (100 * math.sqrt(6)))
    assert dp.theta1(400.0, minimo=False) == pytest.approx(1 / 2000)      # abaixo de 1/300: o mínimo não age
    assert dp.theta1(400.0) == pytest.approx(1 / 300)
    assert dp.theta1(1.0, minimo=False) == pytest.approx(1 / 200)          # o máximo continua


def test_momento_de_tombamento_do_desaprumo_a_mao():
    """Mig = θ·Σ(−Fz)·(z − z0), pela soma das cargas verticais do pórtico (independente do caso de desaprumo)."""
    proj, ed = _modelo()
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    s, _ = dp.com_desaprumo(snap, 0.01, direcoes=(0.0,))
    z0 = min(snap.no(v.no).z for v in snap.vinculos)
    soma = 0.0
    barras = {b.id: b for b in snap.barras}
    for x in snap.cargas:
        if x.caso in dp.CASOS_VERTICAIS:
            (pi, _a, _b), (pj, _c, _d) = dp._pontas(snap, barras[x.barra_id])
            L = math.dist(pi, pj)
            a, b = x.trecho if x.trecho else (0.0, L)
            zc = pi[2] + (pj[2] - pi[2]) * (a + b) / 2 / L
            soma += -x.q[2] * (b - a) * (zc - z0)
    for x in snap.cargas_concentradas:
        if x.caso in dp.CASOS_VERTICAIS:
            (pi, _a, _b), (pj, _c, _d) = dp._pontas(snap, barras[x.barra_id])
            L = math.dist(pi, pj)
            soma += -x.forca[2] * (pi[2] + (pj[2] - pi[2]) * x.posicao / L - z0)
    for x in snap.cargas_nodais:
        if x.caso in dp.CASOS_VERTICAIS:
            soma += -x.forca[2] * (snap.no(x.no).z - z0)
    assert soma > 0
    assert dp.momento_de_tombamento(s, "Desaprumo 0°", 0.0, z0) == pytest.approx(0.01 * soma, rel=1e-9)


def _casos(v0, regra=True):
    proj, ed = _modelo()
    ed.vento.v0 = v0
    ed.vento.excentricidade = 0.0
    if not regra:
        proj.criterios.append(Criterio("desaprumo_regra_30", 0.0, "edifício", ed.id))
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    s, avisos = vt.acoes_horizontais(proj, ed, snap)
    return proj, ed, snap, s, avisos


def _razao(direcao):
    """M1 do vento / Mig (θ1 sem o mínimo) com V0 = 40, na direção."""
    proj, ed, snap, _s, _ = _casos(40.0)
    z0 = min(snap.no(v.no).z for v in snap.vinculos)
    th = dp.theta1(6.0, minimo=False)
    s1, _ = dp.com_desaprumo(snap, th, direcoes=(direcao,))
    mig = dp.momento_de_tombamento(s1, dp.nome_do_caso(direcao), direcao, z0)
    casos, _ = vt.casos_do_edificio(proj, ed)
    m1 = max(abs(c.forcas.momento_na_base(z0)) for c in casos if round(math.degrees(c.angulo)) % 180 == direcao % 180)
    return m1 / mig


def test_os_tres_regimes():
    r0 = _razao(0.0)                                   # M1/Mig em x com V0 = 40
    # só o vento: 0,3·M1 > Mig ⇔ M1/Mig > 1/0,3; V0 com M1/Mig = 5 (M1 ∝ V0²)
    v_vento = 40.0 * math.sqrt(5.0 / r0)
    _p, _e, _snap, s, avisos = _casos(v_vento)
    ids = {k.id for k in s.casos}
    assert "Desaprumo 0°" not in ids and "Desaprumo 180°" not in ids
    assert any(a.startswith("DESAPRUMO-30: 0°") and "só o vento" in a for a in avisos)
    # combinados: M1/Mig = 1 (entre 0,3 e 1/0,3), θ = θ1 sem o mínimo
    v_comb = 40.0 * math.sqrt(1.0 / r0)
    _p, _e, snap, s, avisos = _casos(v_comb)
    z0 = min(snap.no(v.no).z for v in snap.vinculos)
    th = dp.theta1(6.0, minimo=False)
    s_ref, _ = dp.com_desaprumo(snap, th, direcoes=(0.0,))
    assert dp.momento_de_tombamento(s, "Desaprumo 0°", 0.0, z0) == pytest.approx(
        dp.momento_de_tombamento(s_ref, "Desaprumo 0°", 0.0, z0), rel=1e-12)
    assert any(a.startswith("DESAPRUMO-30: 0°") and "combinados" in a for a in avisos)
    # só o desaprumo: M1/Mig = 0,2 (< 0,3), θ = max(θ1, 1/300) = θ1 aqui (1/244,9 > 1/300)
    v_desap = 40.0 * math.sqrt(0.2 / r0)
    _p, _e, _snap, s, avisos = _casos(v_desap)
    assert "Desaprumo 0°" in {k.id for k in s.casos}
    assert any(a.startswith("DESAPRUMO-30: 0°") and "só o desaprumo" in a for a in avisos)


def test_criterio_desligado_mantem_d215():
    """Com `desaprumo_regra_30` = 0, todas as direções com θ1 limitado ao mínimo, como antes (D-215)."""
    _p, _e, _snap, s, avisos = _casos(1000.0, regra=False)
    assert {"Desaprumo 0°", "Desaprumo 90°", "Desaprumo 180°", "Desaprumo 270°"} <= {k.id for k in s.casos}
    assert not any(a.startswith("DESAPRUMO-30") for a in avisos)


def test_altura_conta_o_pavimento_repetido_no_topo():
    """Tipo a 3 m repetido 2 vezes: pisos 0, 3 e 6 m, H = 6 m (antes saía 3 m, só a cota do pavimento)."""
    _proj, ed = _modelo()
    assert dp.parametros_do_edificio(ed)[0] == pytest.approx(6.0)
