"""AS.2z2: na perspectiva, a linha em que as peças se encontram e o raio de fora dos perfis dobrados (pedidos do Eng. Rodrigo, 01/01/2027). Contas à mão."""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_cena as mc
from estructo.geometria import encontro_de_solidos as enc
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import pecas_detalhadas as pd


def _caixa(x0, y0, z0, x1, y1, z1, tipo=pd.CHAPA) -> vs.Corpo:
    return vs.prisma([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, tipo=tipo)


def _comprimentos(segs, eixo) -> list[float]:
    d = np.abs(segs[:, 1] - segs[:, 0])
    return sorted(float(v) for v in d[d[:, eixo] > 0.5][:, eixo])


def test_duas_chapas_em_cruz():
    """A de 10 mm em pé (x de −5 a 5, z de −50 a 50) atravessa a deitada de 8 mm (z de −4 a 4), de 200 de largura: o encontro é a volta de 10 × 200 em cada
    face da deitada, e nas bordas dela, onde as duas têm a mesma largura, a linha é a aresta que já existe."""
    em_pe, deitada = _caixa(-5, -150, -50, 5, 150, 50), _caixa(-60, -100, -4, 60, 100, 4)
    (_dono, segs), = enc.interseccoes([em_pe, deitada])
    assert _comprimentos(segs, 1) == pytest.approx([200.0] * 4)                 # x = ±5, em cima e embaixo
    assert _comprimentos(segs, 2) == pytest.approx([8.0] * 4)                   # nas duas bordas da deitada, x = ±5
    assert set(np.round(np.abs(segs[..., 0]), 6).ravel()) == {5.0}


def test_a_chapa_no_tubo_redondo():
    """Tubo de raio 50 e 3 de parede ao longo de z; a chapa de 10 mm passa pelo eixo: as linhas correm em y = ±√(50² − 5²) por fora, com a folga das cordas."""
    def roda(r):
        return [(r * math.cos(a), r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 48, endpoint=False)]
    tubo = vs.prisma(roda(50.0), 0.0, 300.0, tipo=pd.PERFIL)
    chapa = _caixa(-5, -80, 200, 5, 80, 400)
    (_dono, segs), = enc.interseccoes([tubo, chapa])
    ao_longo = segs[np.abs(segs[:, 1, 2] - segs[:, 0, 2]) > 50]
    assert len(ao_longo) == 4 and np.abs(ao_longo[:, 1, 2] - ao_longo[:, 0, 2]) == pytest.approx([100.0] * 4)
    assert np.abs(ao_longo[:, 0, 1]) == pytest.approx([math.sqrt(50**2 - 5**2)] * 4, abs=50 * (1 - math.cos(math.pi / 48)) + 1e-6)


def test_o_furo_da_face_interrompe_a_linha_e_a_peca_longe_nao_tem_nenhuma():
    em_pe, deitada = _caixa(-5, -150, -50, 5, 150, 50), _caixa(-60, -100, -4, 60, 100, 4)
    k = next(k for k, f in enumerate(deitada.faces) if np.ptp(f[:, 2]) < 1e-9 and f[0, 2] > 0)
    deitada.vazios = {k: [np.array([(-20.0, -30.0, 4.0), (20.0, -30.0, 4.0), (20.0, 30.0, 4.0), (-20.0, 30.0, 4.0)])]}
    (_dono, segs), = enc.interseccoes([em_pe, deitada])
    assert _comprimentos(segs, 1) == pytest.approx([70.0] * 4 + [200.0] * 2)        # em cima, 200 − 60 do furo em dois trechos
    assert enc.interseccoes([em_pe, _caixa(100, -10, -4, 200, 10, 4)]) == []


def _perfil(nome: str) -> vs.Corpo:
    return mc.corpo_do_perfil(fb.Conjunto(fb.VIGA, "x", "V1", nome, "ASTM A36", 0.0, 1000.0))


def test_o_u_dobrado_tem_o_raio_de_fora():
    """U 200 × 75 × 4,75: raio de dentro 4,75 e de fora 9,5. O canto vivo, em (−37,5; ±100), sai; ficam as linhas onde a curva encontra a alma e a mesa."""
    c = _perfil("U 200 × 75 × 4,75")
    r = enc.com_os_raios(c)

    def compridas(a) -> set:
        return {tuple(np.round(s[0][1:], 2).tolist()) for s in a if abs(s[1][0] - s[0][0]) > 900}
    assert (-37.5, 100.0) in compridas(c.arestas) and (-37.5, 100.0) not in compridas(r.arestas)
    assert {(-37.5, 90.5), (-28.0, 100.0), (-37.5, -90.5), (-28.0, -100.0)} <= compridas(r.concordancias)
    assert {(37.5, 100.0), (37.5, 95.25)} <= compridas(r.arestas)                  # a ponta da mesa continua viva


def test_o_perfil_soldado_e_o_tubo_redondo_ficam_como_estao():
    for nome in ("CS 150 × 25", "TC 88,90 × 3,00"):
        c = _perfil(nome)
        assert enc.com_os_raios(c) is c


def test_as_linhas_entram_na_perspectiva_do_detalhe_e_nao_na_geral(monkeypatch):
    from estructo.aplicacoes import metalica_plantas as mp
    vistos = []
    monkeypatch.setattr(mp.vs, "perspectiva", lambda corpos, x, y, curto, furos: vistos.append(list(furos)) or [])
    corpos = [_caixa(-5, -150, -50, 5, 150, 50), _caixa(-60, -100, -4, 60, 100, 4)]
    for escala in (10, 100):
        mp.linhas_da_perspectiva(SimpleNamespace(escala=escala), corpos, *mp.olhar())
    assert [len(v) for v in vistos] == [1, 0]
