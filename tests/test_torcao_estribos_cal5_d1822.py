"""CAL.5 (calibração do detalhamento contra o TQS, 11/12/2026): estribos de torção das vigas.
Achado na OBRA-2 (V208 do Ático, 19/50, C30, Tsd de 3,6 a 6,1 kN·m): o Estructo dava ø5 c/8 e o TQS ø5 c/14,7 e
c/17,9 (ESTRIB.LST). O RELGER do TQS mostra os dois motivos:
- D-1822: o TQS soma as armaduras CALCULADAS («Asw[C+T]» = Asw[C] + 2·Asw-1R) e compara a soma com UMA mínima
  («Aswmin» 2,2 cm²/m); o Estructo (motor do VigaCalc) punha a cortante já com a mínima e somava a torção por cima;
- D-1823: o TQS divide a torção do vão nos mesmos trechos dos estribos (vão 3: Tsd 0,61 tf·m de 0 a 102 cm e 0,37
  de 102 a 306); o Estructo usava a maior do vão no vão inteiro.
Oráculos à mão (17.4.2.2, 17.5.1, 17.7.2.3; fck 30, CA-50, c = 2,0 cm, ø5 nos estribos, ø10 nas barras, 19/50):
- c1 = 2,0 + 0,5 + 0,5 = 3,0 cm; A/u = 950/138 = 6,884 cm ≥ 2·c1 → he = 6,884; Ae = (19 − he)·(50 − he) = 522,39 cm²
  (TQS: b-nuc 12,1, h-nuc 43,1); fcd = 2,1429 kN/cm², αv2 = 0,88; TRd2 = 0,5·αv2·fcd·Ae·he = 33,91 kN·m (TQS 3,39 tf·m);
- fctm = 0,3·30^(2/3) = 2,8965 MPa; Asw,mín/s = 0,2·fctm/fywk·bw = 0,022013 cm²/cm (TQS 2,2 cm²/m);
- d = 50 − 2 − 0,5 − 0,5 = 47 cm; fctd = 0,14482 kN/cm²; Vc0 = 0,6·fctd·bw·d = 77,6 kN > Vsd (17 kN): Asw,calc = 0;
- A90/s = TSd·cotg 45°/(2·Ae·fywd), fywd = 43,478 kN/cm²: TSd 6 kN·m → 0,013208 cm²/cm; 3 kN·m → 0,006604;
- mínima única: TSd 6 → s = 0,19635/0,013208 = 14,87 → 14,5 cm (a mínima pede s ≤ 2·0,19635/0,022013 = 17,84);
  TSd 3 → 29,7 > 17,84 → 17,5 cm;
- a do VigaCalc (mínima + torção): TSd 6 → 0,19635/(0,011007 + 0,013208) = 8,11 → 8,0 cm (o «ø5 c/8» da OBRA-2);
  TSd 3 → 0,19635/(0,011007 + 0,006604) = 11,15 → 11,0 cm.
D-1824: trechos vizinhos de mesma bitola que economizam menos de n estribos viram um (o detalhe da V208 ficava com
c/15,5 e c/17,5 lado a lado, 7 + 12 estribos).
"""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import cortante as ct
from estructo.vigas import dimensionamento as dm
from estructo.vigas import flexao as fx
from estructo.vigas import torcao as tc
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

A5 = math.pi * 0.5 ** 2 / 4                                       # cm², ø5
FCTM = 0.3 * 30 ** (2 / 3) / 10                                   # kN/cm²
ASW_MIN = 0.2 * FCTM / 50 * 19                                    # cm²/cm
HE = 950 / 138
AE = (19 - HE) * (50 - HE)
FYWD = 50 / 1.15


def a90(t_knm: float) -> float:
    return t_knm * 100 / (2 * AE * FYWD)


def test_oraculos_a_mao():
    assert HE == pytest.approx(6.884, abs=1e-3)
    assert AE == pytest.approx(522.39, abs=0.01)
    assert 0.5 * 0.88 * 3.0 / 1.4 * AE * HE / 100 == pytest.approx(33.91, abs=0.01)
    assert ASW_MIN == pytest.approx(0.022013, abs=1e-6)
    assert 0.6 * 0.7 * FCTM / 1.4 * 19 * 47 == pytest.approx(77.6, abs=0.1)
    assert a90(6.0) == pytest.approx(0.013208, abs=1e-6)
    assert math.floor(2 * A5 / a90(6.0)) / 2 == 14.5
    assert 2 * A5 / ASW_MIN == pytest.approx(17.84, abs=0.01)
    assert math.floor(2 * 2 * A5 / ASW_MIN) / 2 == 17.5
    assert math.floor(2 * A5 / (ASW_MIN / 2 + a90(6.0))) / 2 == 8.0
    assert math.floor(2 * A5 / (ASW_MIN / 2 + a90(3.0))) / 2 == 11.0


# ------------------------------------------------------------------------------------------------- D-1822


def _secao(tsd_knm: float):
    conc = fx.concreto(30.0)
    cort = ct.dimensionar(19.0, 47.0, conc, 17.0, "I", 45.0, 90.0, 500.0)
    tor = tc.dimensionar(19.0, 50.0, conc, tsd_knm * 100, 45.0, 3.0, cortante=cort)
    return cort, tor


def test_motor_com_a_minima_duas_vezes_como_o_vigacalc():
    cort, tor = _secao(6.0)
    assert cort.asw_calc == 0.0
    assert tor.trd2 / 100 == pytest.approx(33.91, abs=0.01)
    est = tc.estribos(cort, tor, 5.0, 2, 2.0)
    assert est.por_ramo == pytest.approx(ASW_MIN / 2 + a90(6.0), rel=1e-4)
    assert est.s == 8.0


def test_minima_unica_para_a_soma_calculada():
    cort, tor = _secao(6.0)
    est = tc.estribos(cort, tor, 5.0, 2, 2.0, minima_unica=True)
    assert est.por_ramo == pytest.approx(a90(6.0), rel=1e-4)
    assert est.s == 14.5
    assert est.total >= ASW_MIN - 1e-12                   # a soma nunca fica abaixo da mínima
    cort3, tor3 = _secao(3.0)
    est3 = tc.estribos(cort3, tor3, 5.0, 2, 2.0, minima_unica=True)
    assert est3.s == 17.5                                 # a mínima manda
    assert est3.total >= ASW_MIN - 1e-12


def test_minima_unica_sem_torcao_nao_muda_nada():
    cort, _tor = _secao(6.0)
    assert tc.estribos(cort, None, 5.0, 2, 2.0, minima_unica=True) == tc.estribos(cort, None, 5.0, 2, 2.0)


# ------------------------------------------------------------------------------------------------- D-1823

PASSO = 0.05


def _viga() -> VigaEntrada:
    """Biapoiada de 3,4 m entre centros de pilares de 20 cm: faces a 0,10 e 3,30 m (vão de 3,2 m, 3 trechos)."""
    apoios = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 3.3, 3.5))
    return VigaEntrada("V1", "V1", 0.19, 0.50, 3.4, apoios, (VaoViga(1, 0.1, 3.3, apoios[0], apoios[1]),))


def _t(x: float, t_resto: float) -> float:
    """6 kN·m até 1,0 m, cai linearmente a `t_resto` até 1,1 m e fica nele."""
    if x <= 1.0:
        return 6.0
    if x >= 1.1:
        return t_resto
    return 6.0 + (t_resto - 6.0) * (x - 1.0) / 0.1


def _res(t_resto: float = 3.0, **kw):
    L, q = 3.4, 10.0
    xs = [round(i * PASSO, 6) for i in range(int(round(L / PASSO)) + 1)]
    dg = DiagramaViga("ELU1", ELU, tuple(xs), tuple(q * x * (L - x) / 2 for x in xs), tuple(q * (L / 2 - x) for x in xs),
                      tuple(_t(x, t_resto) for x in xs))
    par = dm.ParametrosViga(fck=30.0, cobrimento=0.02, phi_estribo=5.0, phi_long=10.0, torcao_faixa_media=0.0,
                            estribo_trechos=4, estribo_trecho_minimo=1.0, **kw)
    return dm.dimensionar_viga(_viga(), EsforcoViga("V1", DIGITADO, (dg,)), par)


def test_leituras_e_tsd_do_trecho():
    lidas = dm.leituras_torcao(tuple(x * PASSO for x in range(69)), tuple(_t(x * PASSO, 3.0) for x in range(69)),
                               0.1, 3.3, 13)
    assert len(lidas) == 13
    assert max(v for _x, v in lidas) == pytest.approx(6.0)
    corte = 0.1 + 3.2 / 3
    assert dm.tsd_do_trecho(lidas, 0.1, corte) == pytest.approx(6.0)
    assert dm.tsd_do_trecho(lidas, corte, 3.3) == pytest.approx(3.0)       # a seção 1,167 já está no 3,0


def test_sem_os_criterios_o_vao_todo_com_a_torcao_e_a_minima_do_vao():
    (tr,) = _res().cortante
    assert tr.tsd == pytest.approx(6.0)
    assert tr.estribos.s == 8.0
    assert tr.faixas == ()                                # todos os trechos com a torção do vão: um só


def test_so_a_minima_unica():
    (tr,) = _res(torcao_minima_unica=True).cortante
    assert tr.estribos.s == 14.5
    assert tr.faixas == ()


def test_so_a_torcao_por_trecho():
    (tr,) = _res(torcao_por_trecho=True).cortante
    assert [(round(a, 4), round(b, 4), e.s) for a, b, _v, e in tr.faixas] == [
        (0.1, round(0.1 + 3.2 / 3, 4), 8.0), (round(0.1 + 3.2 / 3, 4), 3.3, 11.0)]


def test_torcao_por_trecho_e_minima_unica_como_o_tqs():
    res = _res(torcao_minima_unica=True, torcao_por_trecho=True)
    (tr,) = res.cortante
    assert tr.estribos.s == 14.5                          # o do vão (memorial, relatórios): a maior torção
    assert [(round(a, 4), round(b, 4), e.s) for a, b, _v, e in tr.faixas] == [
        (0.1, round(0.1 + 3.2 / 3, 4), 14.5), (round(0.1 + 3.2 / 3, 4), 3.3, 17.5)]
    for a, b, _v, e in tr.faixas:                         # cada trecho cobre a torção lida nele e a mínima
        t = 6.0 if a < 0.5 else 3.0
        assert e.area_ramo / e.s >= a90(t) - 1e-9
        assert e.total >= ASW_MIN - 1e-9
    # a armadura longitudinal de torção continua a do vão
    assert tr.torcao.tsd == pytest.approx(600.0)
    arm = am.armar_viga(res)
    assert [(e.s, round(e.s0, 4), round(e.s1, 4)) for e in arm.estribos] == [
        (14.5, 0.1, round(0.1 + 3.2 / 3, 4)), (17.5, round(0.1 + 3.2 / 3, 4), 3.3)]


def test_trecho_abaixo_do_limite_de_trd2_despreza_a_torcao():
    """1 kN·m < 5 % de TRd2 = 1,70 kN·m (D-1229, por trecho): o 2º trecho fica só com a cortante (a mínima)."""
    (tr,) = _res(t_resto=1.0, torcao_minima_unica=True, torcao_por_trecho=True).cortante
    (_a, _b, _v, e1), (_c, _d, _w, e2) = tr.faixas
    assert e1.s == 14.5
    assert e2.por_ramo == pytest.approx(ASW_MIN / 2)      # só a cortante (com a mínima), sem a torção de 1 kN·m
    assert e2.s == 17.5


def test_criterios_no_catalogo():
    from estructo import criterios as cr

    def valor(chave):
        return cr.valor_efetivo(chave, (), "NBR 6118:2023").valor

    assert valor("vigas_torcao_minima_unica") is True
    assert valor("vigas_torcao_por_trecho") is True
    assert valor("vigas_torcao_limite_trd2") == 0.05
    assert valor("vigas_estribo_trecho_economia") == 3.0


# ------------------------------------------------------------------------------------------------- D-1824


def test_trechos_que_economizam_pouco_viram_um():
    """Os dois trechos do caso acima: ⌈106,67/14,5⌉ + ⌈213,33/17,5⌉ = 8 + 13 = 21 estribos; juntos com c/14,5,
    ⌈320/14,5⌉ = 23. Separar economiza 2: com o mínimo de 3 viram um trecho; com 2, ficam separados."""
    assert math.ceil(320 / 3 / 14.5) + math.ceil(640 / 3 / 17.5) == 21
    assert math.ceil(320 / 14.5) == 23
    (tr,) = _res(torcao_minima_unica=True, torcao_por_trecho=True, estribo_trecho_economia=3).cortante
    assert tr.faixas == ()
    assert tr.estribos.s == 14.5
    (tr2,) = _res(torcao_minima_unica=True, torcao_por_trecho=True, estribo_trecho_economia=2).cortante
    assert [e.s for *_x, e in tr2.faixas] == [14.5, 17.5]


def test_juntar_so_com_a_mesma_bitola():
    e5 = tc.Estribos(5.0, 2, A5, 0.0, 0.0, 10.0, 20.0, 10.0, 10.0, 40.0, 19.0)
    e63 = tc.Estribos(6.3, 2, 0.3117, 0.0, 0.0, 10.5, 20.0, 10.5, 10.0, 40.0, 19.0)
    assert dm._juntar_faixas_parecidas([(0.0, 1.0, 1.0, e5), (1.0, 2.0, 1.0, e63)], 99) == [
        (0.0, 1.0, 1.0, e5), (1.0, 2.0, 1.0, e63)]
    assert dm._juntar_faixas_parecidas([(0.0, 1.0, 1.0, e5), (1.0, 2.0, 2.0, replace(e5, s=11.0))], 99) == [
        (0.0, 2.0, 2.0, e5)]
