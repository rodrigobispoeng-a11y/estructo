"""AT.4 (D-1231): o hiperestático de protensão repartido pela inércia das barras da faixa, como o TQS.

Rodada no TQS em 13/12/2026 (EST-LAJE-PROT, editor de lajes protendidas: «Detalhar todas» e «Calcular
hiperestático», GREELSM.GRE lido de volta): a RPU 5 (23,85 m de largura, 67 linhas de laje 0,35 × 0,20 e a viga de
borda 30 × 70 dentro da faixa) dá às lajes 0,6456 do P·e; a RPU 4 (7,65 m, 22 linhas, sem viga) dá 1/22 a cada
linha. O «≈ 0,636» da D-1231 era esta parte das lajes vista por linha (0,6456 × 66/67).

Oráculo à mão: o P·e da RPU inteira (m1 × largura) vai às linhas na proporção de b·h³/12 de cada uma.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo.lajes import hiperestatico as hp
from estructo.modelo import protensao_lajes as pl

I_LAJE = 0.35 * 0.20 ** 3 / 12.0          # 2,333·10⁻⁴ m⁴
I_VIGA = 0.30 * 0.70 ** 3 / 12.0          # 8,575·10⁻³ m⁴


def test_fracao_das_lajes_na_rpu_5_do_est_laje_prot():
    assert 67 * I_LAJE / (67 * I_LAJE + I_VIGA) == pytest.approx(0.6456, abs=5e-4)     # TQS: 0,6456
    assert 0.6456 * 66 / 67 == pytest.approx(0.636, abs=1e-3)                          # o «0,636» da D-1231


def _secao(ident, b, h):
    return NS(id=ident, forma="Retangular", iy=b * h ** 3 / 12.0, dimensoes=(("b", b), ("h", h)))


def _grelha():
    """Três linhas de laje (y = −0,35; 0; 0,35, faixa 0,35) e a viga 30 × 70 em y = 0,5, de x = 0 a 4 (barras de 1 m);
    a viga só vai até x = 2 (daí em diante ela não conta, D-2665)."""
    nos, barras = {}, []

    def no(x, y):
        k = f"N{x:g}_{y:g}"
        nos[k] = NS(id=k, x=x, y=y, z=0.0)
        return k
    for y in (-0.35, 0.0, 0.35):
        for x in range(4):
            barras.append(NS(id=f"L{x}_{y:g}", tipo="grelha_laje", no_i=no(x, y), no_j=no(x + 1, y), offset_i=None,
                             offset_j=None, secao_id="SL", largura_tributaria=0.35,
                             origem=(NS(elemento_id="LAJE", ocorrencia=0),)))
    for x in range(2):
        barras.append(NS(id=f"V{x}", tipo="grelha_viga", no_i=no(x, 0.5), no_j=no(x + 1, 0.5), offset_i=None,
                         offset_j=None, secao_id="SV", largura_tributaria=None,
                         origem=(NS(elemento_id="VIGA", ocorrencia=0),)))
    snap = NS(barras=barras, nos=list(nos.values()), offsets=(), secoes=(_secao("SL", 0.35, 0.20),
                                                                       _secao("SV", 0.30, 0.70)))
    return snap, nos


def _rpu(por_inercia=True):
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (4.0, 0.0)], largura=1.4, hiperestatico_calculado=True)
    r.hiperestatico = {"s": [0.0, 4.0], "m1": [-10.0, -10.0], "por_inercia": por_inercia}
    return r


def test_repartido_pela_inercia_com_a_viga_na_faixa():
    """P·e da RPU = −10 × 1,4 = −14 kN·m; ΣI = 3·I_l + I_v; laje: −14·2,333·10⁻⁴/9,275·10⁻³ = −0,3522; viga: −14·8,575/9,275 = −12,943
    (as duas pontas, m1 constante). D-2665: onde a viga não tem barra (x > 2) cada linha de laje leva −14/3 = −4,667 (até 25/12/2026
    o teste guardava a leitura única da D-1231, −0,3522 na RPU inteira; as 60 RPUs da OBRA-7 em que isso acontece dão a soma inteira
    nas barras que a seção corta)."""
    snap, nos = _grelha()
    acumulado = {}
    hp._repartir_pela_inercia(snap, [_rpu()], "m1", {"LAJE"}, {"VIGA"}, nos, {}, acumulado)
    soma = 3 * I_LAJE + I_VIGA
    laje, viga = -14.0 * I_LAJE / soma, -14.0 * I_VIGA / soma
    assert laje == pytest.approx(-0.3522, abs=1e-4) and viga == pytest.approx(-12.943, abs=1e-3)
    for b in snap.barras:
        mi, mj = acumulado[b.id][:2]
        esperado = viga if b.tipo == "grelha_viga" else laje if nos[b.no_i].x < 1.5 else -14.0 / 3
        assert mi == pytest.approx(esperado, rel=1e-9) and mj == pytest.approx(esperado, rel=1e-9), b.id


def test_sem_viga_cada_linha_leva_a_sua_parte():
    """Sem a viga: as três linhas dividem o P·e por igual, −14/3 cada (a RPU 4 do EST-LAJE-PROT: 1/22 por linha)."""
    snap, nos = _grelha()
    snap.barras = [b for b in snap.barras if b.tipo == "grelha_laje"]
    acumulado = {}
    hp._repartir_pela_inercia(snap, [_rpu()], "m1", {"LAJE"}, set(), nos, {}, acumulado)
    assert all(v[0] == pytest.approx(-14.0 / 3.0, rel=1e-9) for v in acumulado.values())


def test_inercia_da_barra_sem_a_mesa():
    t = NS(id="T", forma="T", iy=1.851e-2, dimensoes=(("bw", 0.30), ("h", 0.70), ("mesa", 1.5)))
    assert hp.inercia_da_barra(t) == pytest.approx(I_VIGA, rel=1e-12)      # o TQS usa bw·h³/12 (8,575·10⁻³)
    assert hp.inercia_da_barra(NS(id="X", forma="Circular", iy=1.0e-3, dimensoes=())) == 1.0e-3
