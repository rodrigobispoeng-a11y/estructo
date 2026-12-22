"""PG.24 (10/12/2026, «Acelerar o processamento global», OBRA-4): desaprumo pela regra de 30 % sem refazer o hash do
snapshot a cada direção nem o mapa dos offsets a cada carga. Não muda nenhum valor.

Oráculo: a sequência de antes escrita no próprio teste (snapshot medido com hash; cada direção que recebe o
desaprumo gera um snapshot com hash; o momento de tombamento com `_pontas` refazendo o mapa a cada carga).
"""
import math

from test_desaprumo_regra_30 import _casos

from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp


def _momento_antes(snap, caso, direcao, z0):
    cx, cy = math.cos(math.radians(direcao)), math.sin(math.radians(direcao))
    barras = {b.id: b for b in snap.barras}
    m = 0.0
    for x in snap.cargas:
        if x.caso == caso and x.barra_id in barras:
            (pi, _a, _b), (pj, _c, _d) = dp._pontas(snap, barras[x.barra_id])
            L = math.dist(pi, pj)
            a, b = x.trecho if x.trecho else (0.0, L)
            zc = pi[2] + (pj[2] - pi[2]) * (a + b) / 2.0 / L
            m += (x.q[0] * cx + x.q[1] * cy) * (b - a) * (zc - z0)
    for x in snap.cargas_concentradas:
        if x.caso == caso and x.barra_id in barras:
            (pi, _a, _b), (pj, _c, _d) = dp._pontas(snap, barras[x.barra_id])
            L = math.dist(pi, pj)
            m += (x.forca[0] * cx + x.forca[1] * cy) * (pi[2] + (pj[2] - pi[2]) * x.posicao / L - z0)
    for x in snap.cargas_nodais:
        if x.caso == caso:
            m += (x.forca[0] * cx + x.forca[1] * cy) * (snap.no(x.no).z - z0)
    return m


def _pelo_vento_antes(snap, theta, theta_sem_minimo, momentos_vento, z0, direcoes=dp.DIRECOES):
    medido, _ = dp.com_desaprumo(snap, theta_sem_minimo, direcoes)
    avisos = []
    for d in direcoes:
        mig = _momento_antes(medido, dp.nome_do_caso(d), d, z0)
        ventos = [abs(m) for e, ms in momentos_vento.items() if round(e - d) % 360 == 0 for m in ms] or \
            [abs(m) for e, ms in momentos_vento.items() if round(e - d) % 180 == 0 for m in ms]
        m1 = max(ventos, default=0.0)
        reg = dp.regime_vento_desaprumo(m1, mig)
        avisos.append((d, reg, mig))
        if reg != "vento":
            snap, _ = dp.com_desaprumo(snap, theta if reg == "desaprumo" else theta_sem_minimo, (d,))
    return snap, avisos


def _igual(a, b):
    return ct.texto_canonico(a) == ct.texto_canonico(b) and a.hash == b.hash


def test_momento_de_tombamento_igual_ao_de_antes():
    _p, _e, snap, _s, _ = _casos(40.0)
    z0 = min(snap.no(v.no).z for v in snap.vinculos)
    s, _ = dp.com_desaprumo(snap, 0.004, direcoes=dp.DIRECOES)
    for d in dp.DIRECOES:
        assert dp.momento_de_tombamento(s, dp.nome_do_caso(d), d, z0) == _momento_antes(s, dp.nome_do_caso(d), d, z0)


def test_pelo_vento_igual_ao_de_antes_nos_tres_regimes():
    _p, _e, snap, _s, _ = _casos(40.0)
    z0 = min(snap.no(v.no).z for v in snap.vinculos)
    th, th_sem = dp.theta1(6.0), dp.theta1(6.0, minimo=False)
    mig = _momento_antes(dp.com_desaprumo(snap, th_sem, (0.0,))[0], dp.nome_do_caso(0.0), 0.0, z0)
    vistos = set()
    for razao in (5.0, 1.0, 0.2):                      # só o vento, combinados, só o desaprumo (ver test_desaprumo_regra_30)
        m1 = razao * mig
        ventos = {0.0: [m1], 90.0: [m1], 180.0: [m1], 270.0: [m1]}
        novo, avisos = dp.com_desaprumo_pelo_vento(snap, th, th_sem, ventos, z0)
        antes, regs = _pelo_vento_antes(snap, th, th_sem, ventos, z0)
        assert _igual(novo, antes)
        assert novo.hash == ct.com_hash(novo).hash
        assert len(avisos) == len(regs)
        vistos |= {r for d, r, _m in regs if d == 0.0}
    assert vistos == {"vento", "desaprumo", "combinados"}


def test_so_o_vento_devolve_o_mesmo_snapshot():
    _p, _e, snap, _s, _ = _casos(40.0)
    z0 = min(snap.no(v.no).z for v in snap.vinculos)
    ventos = {d: [1e12] for d in dp.DIRECOES}
    novo, _ = dp.com_desaprumo_pelo_vento(snap, dp.theta1(6.0), dp.theta1(6.0, minimo=False), ventos, z0)
    assert novo is snap
