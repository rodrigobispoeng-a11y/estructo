"""D-1700 (OBRA-9 R02, VPROT203): viga protendida com balanço curto e uma viga pendurada na ponta.

Achado: a VPROT203 do TQS (12,9 m entre a V216, junto do P14, e o P15) tem um balanço de 0,68 m no modelo com a V215
apoiada na ponta. No Estructo o VigaCalc não achava cordoalhas (60, VSd = 2244 kN): (1) a carga da V215 na ponta
sumia (o diagrama da grelha já começa com o cortante dela e o salto de 0 a V ficava fora das estações); (2) o cabo
subia da ancoragem ao alto do apoio em 0,38 m (raio ≈ 0,34 m), e a componente vertical da protensão explodia; (3) a
estimativa pela carga balanceada (M0 do tramo biapoiado) passava da faixa de cordoalhas que atende o serviço. O TQS
leva o cabo C3 numa parábola só, da ponta do balanço ao vão (25 → 4 → 25 cm, `PRO0004E.DWG`).

Oráculos à mão (sem o código):
- elemento da ponta livre: com o cortante V e o momento M na primeira estação s0 e nada entre a ponta e s0, a carga
  concentrada é P = −V (para baixo) no ponto em que M se anula, s = s0 − M/V (M(s) = V·(s − s_P), estática); na ponta
  final, P = +V;
- parábola y = Δ·(s/a)²: curvatura y″ = 2Δ/a², raio R = a²/(2Δ) no vértice (geometria analítica); o raio de uma curva
  y(x) é (1 + y′²)^1,5 / |y″|;
- balanço de D-534 (ℓ = 10 m + 1,5 m, g = 15, q = 5 kN/m): antes chegava a 60 cordoalhas sem passar.
"""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from estructo.protensao import processamento as pp
from estructo.protensao.vigacalc import esforcos as ef
from estructo.protensao.vigacalc import protensao_calculo as pc
from estructo.vigas import processamento as pr
from estructo.vigas.esforcos import DiagramaViga, EsforcoViga

from test_protensao_w1_processamento import _caso


def test_carga_da_viga_pendurada_na_ponta_inicial():
    """Ponta livre em s = −0,10 m; a 1ª estação (s = 0) tem V = −20 kN e M = −1,0 kN·m: P = 20 kN = 2 tf em
    s = 0 − (−1,0)/(−20) = −0,05 m, ou x = 0,05 m do início do modelo (a = −0,10)."""
    x, v, m = (0.0, 0.5, 1.0), (-20.0, -20.0, -20.0), (-1.0, -11.0, -21.0)
    (p,) = pp.cargas_na_ponta(x, v, m, -0.10, 1.0, ef.G, True, False)
    assert (p.x, p.p, p.tipo) == (pytest.approx(0.05), pytest.approx(2.0), ef.G)


def test_carga_na_ponta_final_e_ponta_sem_carga():
    """Ponta final em s = 3,10; a última estação (s = 3,0) tem V = +15 kN e M = −0,75 kN·m: P = +15 kN = 1,5 tf em
    s = 3,0 − (−0,75)/15 = 3,05 (x = 3,05 − a, a = 0). Ponta com V = 0 não ganha carga; ponta apoiada também não."""
    x, v, m = (0.0, 3.0), (0.0, 15.0), (-45.75, -0.75)
    (p,) = pp.cargas_na_ponta(x, v, m, 0.0, 3.10, ef.Q, False, True)
    assert (p.x, p.p) == (pytest.approx(3.05), pytest.approx(1.5))
    assert pp.cargas_na_ponta((0.0, 1.0), (0.0, 0.0), (0.0, 0.0), 0.0, 1.0, ef.G, True, True) == []
    assert pp.cargas_na_ponta(x, v, m, 0.0, 3.10, ef.Q, False, False) == []


def test_modelo_da_viga_leva_a_carga_da_ponta():
    """Balanço de 0,7 m (s = −0,1 a 0,6) e vão de 10 m (apoios em 0,6 e 10,6), V da grelha começando em −200 kN na
    ponta: o modelo do VigaCalc tem a carga de 20 tf no balanço (antes ficava de fora)."""
    apoios = [SimpleNamespace(s0=0.5, s1=0.7, centro=0.6, largura=0.2),
              SimpleNamespace(s0=10.5, s1=10.7, centro=10.6, largura=0.2)]
    vaos = [SimpleNamespace(balanco=True, apoio_esq=None, apoio_dir=apoios[0]),
            SimpleNamespace(balanco=False, apoio_esq=apoios[0], apoio_dir=apoios[1])]
    entrada = SimpleNamespace(nome="VT", apoios=apoios, vaos=vaos, s_inicio=-0.1, s_fim=10.7)
    x = (0.0, 0.6, 0.6, 10.6, 10.6)
    v = (-200.0, -200.0, 300.0, 300.0, 0.0)          # só a carga da ponta e as reações (saltos nos apoios)
    m = (-12.0, -132.0, -132.0, 0.0, 0.0)
    esf = EsforcoViga("VT", "teste", (DiagramaViga("G", "natureza", x, m, v),), "", ())
    mod, a = pp.modelo_da_viga(entrada, esf)
    assert a == pytest.approx(-0.1) and mod.ext == (ef.LIVRE, ef.SIMPLES)
    grandes = [c for c in mod.pontuais if abs(c.p) > 1.0]
    assert [(c.x, c.p) for c in grandes] == [(pytest.approx(0.1 - 0.06), pytest.approx(20.0))]   # s = −0,06


def test_balanco_passante_pelo_raio_minimo():
    """VPROT203: balanço 0,68 m, reto 0,30 m, subida 21 cm (do centroide, 25, ao alto, 46): a = 0,38 m,
    R = 0,38²/(2·0,21) = 0,344 m < 2,5 m → passa direto. Balanço de 2,5 m com a mesma subida: a = 2,2 m,
    R = 2,2²/0,42 = 11,5 m → sobe ao alto como antes. Sem subida, nunca."""
    assert pc.balanco_passante(0.68, 0.30, 21.0, 2.5)
    assert not pc.balanco_passante(2.5, 0.30, 21.0, 2.5)
    assert not pc.balanco_passante(0.68, 0.30, 0.0, 2.5)
    assert pc.balanco_passante(0.30, 0.30, 21.0, 2.5)           # o reto ocupa o balanço inteiro


def _raio_minimo(tr, x0, x1):
    xs = np.linspace(x0, x1, 4001)
    y = np.array([tr.y(x) for x in xs]) / 100.0
    d1 = np.gradient(y, xs)
    d2 = np.gradient(d1, xs)
    with np.errstate(divide="ignore"):
        r = (1 + d1 ** 2) ** 1.5 / np.abs(d2)
    return float(np.min(r[5:-5]))


def test_cabo_numa_parabola_da_ponta_ao_vao():
    """Balanço de 0,68 m + vão de 12,34 m, seção 40 × 50 (a da VPROT203), g = 30 kN/m: o cabo sai do centroide na
    ponta, não sobe sobre o apoio (fica abaixo da ancoragem), chega ao fundo (a_inf = 4 cm) e volta à ancoragem; o
    raio fica acima do mínimo, que o traçado antigo (alto no apoio) violava."""
    mod = ef.Modelo([ef.Tramo(0.68, 3.0, 0.0), ef.Tramo(12.34, 3.0, 0.0)], (ef.LIVRE, ef.SIMPLES), [], [])
    sec = pc.fx.Secao(40.0, 50.0, 40.0, 0.0)
    par = pc.Parametros(reto_ancoragem=(0.30, 0.33))
    sp = pc.SecaoProt(sec)
    cg = pc.cargas(mod, 0.5, par.frac_g_ato)
    tr = pc.tracado_inicial(cg, sp, par)
    assert tr.passante == (True, False) and tr.tipo_nos[1] == "passa"
    assert tr.y(0.0) == pytest.approx(25.0) and tr.y(13.02) == pytest.approx(25.0)
    assert tr.y(0.68) < 25.0                                    # sobre o apoio, abaixo da ancoragem
    assert min(tr.y(x) for x in np.linspace(0, 13.02, 2001)) == pytest.approx(4.0, abs=1e-6)
    assert _raio_minimo(tr, 0.0, 13.02) >= 2.5
    antigo = pc.tracado_inicial(cg, sp, pc.Parametros(reto_ancoragem=(0.30, 0.33), raio_minimo=0.0))
    assert antigo.passante == (False, False) and antigo.y(0.68) == pytest.approx(46.0)
    assert _raio_minimo(antigo, 0.0, 1.5) < 2.5


def test_balanco_curto_de_d534_agora_dimensiona():
    """O caso da D-534 (ℓ = 10 m + balanço de 1,5 m, g = 15, q = 5 kN/m, 35 × 70): antes 60 cordoalhas e nenhuma
    passava; com o cabo passante no balanço, o serviço passa com menos que o máximo."""
    proj, ed, ter, v = _caso(L=10.0, g=15.0, q=5.0)
    v.b = 0.35
    v.pontos = [(0.0, 0.0), (11.5, 0.0)]
    proc = pr.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    vp = proc.vigas[v.id]
    assert vp.erro is None
    d = vp.protensao.dimensionamento
    assert d.tracado.passante == (False, True)
    assert d.ok_servico and d.n < d.par.n_max
    assert not any("Nenhum número de cordoalhas" in a for a in vp.avisos)
