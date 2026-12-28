"""AS.4e: o I soldado de altura variável no CNC, nas três chapas de que se faz. Oráculos à mão: o trapézio da alma, o comprimento das mesas e o peso das três."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import cnc_pecas as cp
from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb

IV = "IV 300/800 × 200 × 8 × 12,5"
L = 6000.0


def _conjunto(**k) -> fb.Conjunto:
    """De s = 0 a 6000, com a mesa de cima (v = +400) reta: o meio da seção vai de v = 250 a v = 0."""
    return fb.Conjunto("Barra", "b", "B1", IV, "ASTM A572 Gr. 50", 0.0, L, alturas=((300.0, 250.0), (800.0, 0.0)), **k)


def _chapas(c, furos=(), gira=None):
    faces, vazios = cs.corpo_do_perfil(c)
    R = np.eye(3) if gira is None else gira
    f = [(R @ np.array(p, float), R @ np.array(d, float), n) for p, d, n in furos]
    r = cp.do_variavel("B1", IV, c.aco, [np.asarray(x) @ R.T for x in faces], f, [(k, np.asarray(a) @ R.T) for k, a in vazios])
    return {s: (p, a) for s, p, a in r}


def _contorno(p):
    c, = (c for c in p.contornos if c.bloco == "AK")
    return np.array([(q.x, q.y) for q in c.pontos[:-1]])


def _area(p) -> float:
    c = _contorno(p)
    q = np.roll(c, -1, 0)
    return abs(float((c[:, 0] * q[:, 1] - q[:, 0] * c[:, 1]).sum())) / 2


@pytest.mark.parametrize("giro", [0.0, 0.7, 2.6])
def test_tres_chapas_com_as_medidas_a_mao(giro):
    """Alma: trapézio de 6000 mm entre 300 − 25 = 275 e 800 − 25 = 775 mm, 8 mm de espessura. Mesa reta: 200 × 6000 × 12,5. Mesa inclinada: 200 × √(6000² + 500²) = 6020,80. O
    canto da mesa inclinada fica no esquadro do eixo, a 4,76° do dela, e a face de dentro recua 12,5·sen 4,76° = 1,04 mm, que se soma ao comprimento total."""
    a, b = math.cos(giro), math.sin(giro)
    r = _chapas(_conjunto(), gira=np.array([[a, 0, b], [0, 1, 0], [-b, 0, a]]) @ np.array([[a, -b, 0], [b, a, 0], [0, 0, 1]]))
    assert sorted(r) == ["ALMA", "MESA1", "MESA2"] and all(not avisos for _p, avisos in r.values())
    alma = r["ALMA"][0]
    assert alma.codigo == "B" and alma.comprimento == pytest.approx(L, abs=0.05) and alma.medidas[1] == pytest.approx(8.0)
    assert _area(alma) == pytest.approx(L * (275 + 775) / 2, rel=2e-4)
    assert len(_contorno(alma)) == 4
    reta, inclinada = sorted((r[k][0] for k in ("MESA1", "MESA2")), key=lambda p: p.comprimento)
    assert (reta.comprimento, reta.medidas[0], reta.medidas[1]) == pytest.approx((L, 200.0, 12.5), abs=0.05)
    comprido = math.hypot(L, 500.0)
    assert comprido - 0.1 < inclinada.comprimento < comprido + 1.2 and inclinada.medidas[0] == pytest.approx(200.0, abs=0.05)
    peso = 7.85e-6 * (L * 525 * 8 + (L + comprido) * 200 * 12.5)
    assert sum(7.85e-6 * _area(p) * p.medidas[1] for p, _a in r.values()) == pytest.approx(peso, rel=1e-3)


def test_furos_vao_para_a_chapa_deles():
    """Na alma, a 1000 mm da ponta baixa e a v = 300; na mesa reta, a 5900 e u = 60. A mesa de baixo fica sem furo."""
    r = _chapas(_conjunto(), [((1000.0, 0.0, 300.0), (0.0, 1.0, 0.0), 22.0), ((5900.0, 60.0, 393.75), (0.0, 0.0, 1.0), 26.0)])
    (na_alma,), mesas = r["ALMA"][0].furos, {k: r[k][0].furos for k in ("MESA1", "MESA2")}
    assert na_alma.d == 22.0 and min(na_alma.x, L - na_alma.x) == pytest.approx(1000.0, abs=0.05)
    (na_mesa,), = [v for v in mesas.values() if v]
    assert na_mesa.d == 26.0 and min(na_mesa.x, L - na_mesa.x) == pytest.approx(100.0, abs=0.05) and min(na_mesa.y, 200 - na_mesa.y) == pytest.approx(40.0, abs=0.05)
    # do meio da mesa reta (v = 393,75) ao furo da alma: a borda da alma está em v = 387,5
    borda = _contorno(r["ALMA"][0])
    lado = borda[:, 1].max() if np.ptp(borda[np.isclose(borda[:, 1], borda[:, 1].max()), 0]) > 100 else borda[:, 1].min()
    assert abs(na_alma.y - lado) == pytest.approx(87.5, abs=0.05)


def test_furo_torto_avisa():
    r = _chapas(_conjunto(), [((1000.0, 0.0, 300.0), (0.0, math.sqrt(0.5), math.sqrt(0.5)), 22.0)])
    assert any("não vai no arquivo" in a for a in r["ALMA"][1])


def test_ponta_inclinada_sai_no_contorno_da_alma():
    """A ponta alta cortada a 10° da perpendicular do eixo: a alma ganha um lado inclinado de 10°, e as mesas, chanfro na ponta."""
    n = (math.cos(math.radians(10.0)), 0.0, math.sin(math.radians(10.0)))
    r = _chapas(_conjunto(pontas=((), n)))
    c = _contorno(r["ALMA"][0])
    lados = np.roll(c, -1, 0) - c
    curtos = lados[np.linalg.norm(lados, axis=1) < 2000]
    ang = sorted(abs(math.degrees(math.atan2(min(abs(v[0]), abs(v[1])), max(abs(v[0]), abs(v[1]))))) for v in curtos)
    assert ang == pytest.approx([0.0, 10.0], abs=0.1)
    assert any(abs(v) > 5 for k in ("MESA1", "MESA2") for c in r[k][0].contornos for q in c.pontos for v in q.chanfro)


def test_arquivo_nc_volta_igual():
    from estructo.aco import cnc_dstv as nc
    for p, _a in _chapas(_conjunto()).values():
        q = nc.ler(nc.escrever(p))
        assert q.codigo == "B" and q.comprimento == pytest.approx(p.comprimento, abs=0.01) and len(q.contornos) == len(p.contornos)
