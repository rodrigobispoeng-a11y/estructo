"""S.11e3 (D-376): vento × desaprumo pela regra de 30 % da NBR 6118:2023, 11.3.3.4.1.

O item compara a ação do vento com a do desaprumo em cada direção:
- 30 % do vento maior que o desaprumo: só o vento (o desaprumo da direção não entra);
- vento menor que 30 % do desaprumo: só o desaprumo, com θ1 ≥ θ1,mín = 1/300;
- entre os dois: vento e desaprumo combinados, sem o θ1,mín (θ1 = 1/(100·√H), até 1/200).
A «ação» é comparada pelo momento de tombamento característico na base (o M1 do vento e o Mig do desaprumo, como no
PORALF do TQS). O desaprumo é medido com θ1 sem o mínimo.

Oráculo independente (modelo de `test_vento_portico`: pisos a 3 e 6 m, H = 6 m; e o Tipo repetido 4 vezes, H = 12 m):
θ1 = 1/(100·√6) = 1/244,9 = 0,0040825 (> 1/300; o mínimo não age e o máximo 1/200 também não).
Mig = θ1·Σ V·(z − z0) com as cargas verticais características do pórtico (PP + Permanente + Variável), calculado
pela soma das próprias cargas do pórtico (cada carga com a cota do seu ponto; nas distribuídas o centro do trecho).
O vento varia com V0: M1 ∝ V0². Os três regimes saem escolhendo V0 a partir da razão M1/Mig medida com V0 = 40.
"""
import math

import pytest
from test_vento_portico import _modelo as _modelo_vento

from estructo.analitico import cargas, portico
from estructo.analitico import desaprumo as dp
from estructo.analitico import vento as vt
from estructo.modelo import Criterio

# AT.3 (D-2242): oráculos com o desaprumo no pórtico (padrão de antes da troca ao TQS)
pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240")


def _modelo(repeticoes=2):
    """O modelo de `test_vento_portico` com o Tipo repetido `repeticoes` vezes (pisos a cada 3 m)."""
    if repeticoes == 2:
        return _modelo_vento()
    import test_vento_portico as tv
    from test_cargas_k4a import _caso, _pilares
    proj, ed, _tipo, _laje = _caso(repeticoes=repeticoes)
    _pilares(ed)
    ed.vento.v0, ed.vento.categoria, ed.vento.classe = 40.0, "II", "A"
    ed.vento.casos = [tv.CasoVento(0.0, ca=1.2), tv.CasoVento(math.pi / 2, ca=1.3)]
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", ed.id))
    return proj, ed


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


def _soma_vz(snap):
    """Σ(−Fz)·(z − z0) das cargas verticais características do pórtico (PP + Permanente + Variável), carga a carga,
    na cota do ponto de aplicação (distribuída: centro do trecho). Caminho independente do caso de desaprumo."""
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
    return soma, z0


def test_momento_de_tombamento_do_desaprumo():
    """Mdesaprumo = θ·Σ(−Fz)·(z − z0), pela soma das cargas verticais do pórtico."""
    proj, ed = _modelo()
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    s, _ = dp.com_desaprumo(snap, 0.01, direcoes=(0.0,))
    soma, z0 = _soma_vz(snap)
    assert soma > 0
    assert dp.momento_de_tombamento(s, "Desaprumo 0°", 0.0, z0) == pytest.approx(0.01 * soma, rel=1e-9)


def _casos(v0, regra=True, repeticoes=2):
    proj, ed = _modelo(repeticoes)
    ed.vento.v0 = v0
    ed.vento.excentricidade = 0.0
    if not regra:
        proj.criterios.append(Criterio("desaprumo_regra_30", 0.0, "edifício", ed.id))
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    s, avisos = vt.acoes_horizontais(proj, ed, snap)
    return proj, ed, snap, s, avisos


def _razao(direcao, repeticoes=2):
    """M1 do vento / Mig (θ1 sem o mínimo) com V0 = 40, na direção."""
    proj, ed, snap, _s, _ = _casos(40.0, repeticoes=repeticoes)
    z0 = min(snap.no(v.no).z for v in snap.vinculos)
    th = dp.theta1(3.0 * repeticoes, minimo=False)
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


def test_theta_minimo_so_quando_o_desaprumo_age_sozinho():
    """H = 12 m (Tipo repetido 4 vezes): θ1 = 1/(100·√12) = 1/346,4 < 1/300, então o mínimo age.
    «Só o desaprumo»: Mdesaprumo = (1/300)·ΣV·z; «combinados»: (1/346,4)·ΣV·z (11.3.3.4.1)."""
    proj, ed = _modelo(4)
    assert dp.parametros_do_edificio(ed)[0] == pytest.approx(12.0)
    assert dp.theta_do_projeto(proj, ed)[0] == pytest.approx(1 / 300)
    assert dp.theta_do_projeto(proj, ed, minimo=False)[0] == pytest.approx(1 / (100 * math.sqrt(12.0)))
    r0 = _razao(0.0, 4)
    for alvo, theta, texto in ((0.2, 1 / 300, "só o desaprumo"), (1.0, 1 / (100 * math.sqrt(12.0)), "combinados")):
        _p, _e, snap, s, avisos = _casos(40.0 * math.sqrt(alvo / r0), repeticoes=4)
        soma, z0 = _soma_vz(snap)
        assert dp.momento_de_tombamento(s, "Desaprumo 0°", 0.0, z0) == pytest.approx(theta * soma, rel=1e-9)
        assert any(a.startswith("DESAPRUMO-30: 0°") and texto in a for a in avisos)


def _pares(combs):
    """{(vento, desaprumo)} das combinações ELU que têm os dois."""
    out = set()
    for c in combs:
        if c.finalidade != "ELU":
            continue
        v = [n for n, _f in c.parcelas if n.startswith("Vento ")]
        d = [n for n, _f in c.parcelas if n.startswith("Desaprumo ")]
        if v and d:
            out.add((v[0], d[0]))
    return out


def test_gerador_so_junta_vento_e_desaprumo_que_se_somam():
    """D-376: com a regra de 30 %, vento × desaprumo só onde as componentes se somam, cos(Δ) > 0. Oráculo à mão:
    ventos a 0°, 90° e 180°, desaprumos a 0° e 180°. Pares que somam: (0°, 0°) e (180°, 180°); (90°, 0°) e (90°, 180°)
    têm cos = 0 e (0°, 180°), (180°, 0°) têm cos = −1. Sem o filtro (D-215), os 6 pares."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    casos = ["PP", "Permanente", "Variável", "Vento 0° +e", "Vento 90° +e", "Vento 180° +e",
             "Desaprumo 0°", "Desaprumo 180°"]
    tipos = {"Vento 0° +e": cb.VENTO, "Vento 90° +e": cb.VENTO, "Vento 180° +e": cb.VENTO}
    com, _ = cm.combinacoes(casos, cb.Coeficientes(), (0.5, 0.4, 0.3), tipos=tipos, pares_que_somam=True)
    assert _pares(com) == {("Vento 0° +e", "Desaprumo 0°"), ("Vento 180° +e", "Desaprumo 180°")}
    sem, _ = cm.combinacoes(casos, cb.Coeficientes(), (0.5, 0.4, 0.3), tipos=tipos)
    assert len(_pares(sem)) == 6
    # o desaprumo sozinho e o vento sozinho continuam
    nomes = [tuple(n for n, _f in c.parcelas) for c in com if c.finalidade == "ELU"]
    assert any("Desaprumo 180°" in n and not any(x.startswith("Vento") for x in n) for n in nomes)
    assert any("Vento 90° +e" in n and not any(x.startswith("Desaprumo") for x in n) for n in nomes)


def test_pares_pelo_criterio_do_projeto():
    from estructo.analitico import combinacoes as cm
    proj, ed = _modelo()
    assert cm.pares_do_projeto(proj, ed) is True                                      # padrão: regra ligada
    proj.criterios.append(Criterio("desaprumo_regra_30", 0.0, "edifício", ed.id))
    assert cm.pares_do_projeto(proj, ed) is False
