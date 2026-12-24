"""P.12e4: molas de fundação isolada (sapata e bloco até 4 estacas). Oráculos: contas à mão no próprio teste, Gazetas
(1991, tabela 15.1), Hetényi (1946, viga semi-infinita em meio constante) e Matlock & Reese (1960, módulo crescente)."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.fundacoes import molas as mo
from estructo.fundacoes.blocos.contrato import cabeca_winkler
from estructo.fundacoes.estacas.calculadora import CamadaSolo
from estructo.fundacoes.estacas.fundacalc import parametros as pm

TF = 9.80665
SAPATA = mo.DadosMolas()
BLOCO = replace(SAPATA, tipo=mo.BLOCO)


def test_winkler_da_sapata_a_mao():
    """1,5 × 2,0 a 1,5 m, bulbo de 3 m: leituras a 2, 3 e 4 m, N = (6 + 8 + 9)/3 = 7,667; σ = 1,5333 kgf/cm²;
    kv = 1,30 + 2,70·1,0333/1,50 = 3,16 kgf/cm³ = 3160 tf/m³. Kz = 3160·3 = 9480; Krx = 3160·1,5·8/12 = 3160;
    Kry = 3160·2·3,375/12 = 1777,5 tf·m/rad."""
    w = mo.calcular(SAPATA).molas[1]
    assert (w.kz / TF, w.kr_x / TF, w.kr_y / TF) == pytest.approx((9480.0, 3160.0, 1777.5), rel=1e-6)


def test_meio_elastico_da_sapata_quadrada_como_gazetas():
    """Semiespaço: Kz = 4,54·G·b/(1 − ν) e Kr = 3,6·G·b³/(1 − ν), b = 1 m (meio lado). A camada tem H = 4·2 = 8 m sobre a
    base indeslocável: × (1 + 1,28·R/H) e × (1 + R/(6H)), R = 2/√π = 1,128 m (Kausel, 1974, apud Gazetas, 1991). Areia,
    N = 10: E = 3·0,90·10 = 27 MPa, ν = 0,35, G = 10 MPa. A própria referência fica a ±10 %."""
    d = replace(SAPATA, b=2.0, l=2.0, cota_apoio=1.0, camadas=[CamadaSolo(0.0, 30.0, "Areia")],
                spt=[(float(z), 10.0) for z in range(1, 31)])
    assert {round(c.es, 6) for c in mo.perfil_elastico(d)[0]} == {27.0}
    m = mo.calcular(d).molas[0]
    assert m.kz == pytest.approx(4.54 * 10_000.0 / 0.65 * (1 + 1.28 * 1.128 / 8), rel=0.10)
    assert m.kr_x == pytest.approx(3.6 * 10_000.0 / 0.65 * (1 + 1.128 / 48), rel=0.10)
    assert m.kr_x == pytest.approx(m.kr_y, rel=1e-6)


def test_razao_horizontal_de_gazetas():
    """Quadrada, ν = 0,30: Kz = 4,54/0,7 = 6,486 e Kh = 9/1,7 = 5,294: 0,816. Retangular 1 × 2 (r = 0,5): Kz = 2/0,7 ·
    (0,73 + 1,54·0,5946) = 4,702; menor 2/1,7·(2 + 2,5·0,5548) = 3,985; maior 3,985 − 0,2/0,45·0,5 = 3,762."""
    assert mo.razao_horizontal(2.0, 2.0, 0.30) == pytest.approx((0.816, 0.816), abs=0.001)
    assert mo.razao_horizontal(1.0, 2.0, 0.30) == pytest.approx((3.985 / 4.702, 3.762 / 4.702), abs=0.001)
    assert mo.razao_horizontal(2.0, 1.0, 0.30) == pytest.approx((3.762 / 4.702, 3.985 / 4.702), abs=0.001)


def test_cabeca_em_meio_constante_como_hetenyi():
    ei, kh = 30_000.0, 4_000.0
    kt, _ac, kr = cabeca_winkler(ei, kh)
    k = mo.rigidez_cabeca(ei, 25.0, lambda _z: kh)
    assert (k[0, 0], k[1, 1]) == pytest.approx((kt, kr), rel=0.01)


def test_cabeca_em_meio_crescente_como_matlock_e_reese():
    """k = n·z, T = (EI/n)^(1/5), estaca longa: u = 2,435·H·T³/EI + 1,623·M·T²/EI e θ = 1,623·H·T²/EI + 1,749·M·T/EI."""
    import numpy as np
    ei, n = 30_000.0, 5_000.0
    t = (ei / n) ** 0.2
    f = np.linalg.inv(mo.rigidez_cabeca(ei, 10.0 * t, lambda z: n * z, passo=0.05))
    assert f[0, 0] == pytest.approx(2.435 * t ** 3 / ei, rel=0.01)
    assert abs(f[0, 1]) == pytest.approx(1.623 * t ** 2 / ei, rel=0.01)
    assert f[1, 1] == pytest.approx(1.749 * t / ei, rel=0.01)


def test_modulo_horizontal_da_tabela():
    """Argila N = 6: m = 200 + 200·2/4 = 300 tf/m³, constante. Areia N = 20: m = 400 + 200·10/20 = 500 tf/m⁴, a 2 m
    1000 tf/m³. Areia N = 60: a média, 1500."""
    par = pm.Parametros()
    assert mo.modulo_horizontal("Argila", 6, 3.0, par) == pytest.approx(300 * TF)
    assert mo.modulo_horizontal("Areia", 20, 2.0, par) == pytest.approx(1000 * TF)
    assert mo.modulo_horizontal("Areia", 60, 1.0, par) == pytest.approx(1500 * TF)


def test_estaca_com_a_ponta_presa_a_mao():
    """Hélice C30: Ecs = (0,8 + 0,2·30/80)·5600·√30 = 26 838 MPa; A = 0,12566 m²; L = 8,5 m: E·A/L = 396 780 kN/m.
    Bloco de 4 com lado 1 m: Kz = 4·E·A/L; com a cabeça rígida, Kr ≥ Σk·x² = 4·k·0,25 menos o acoplamento."""
    k = 26_838e3 * math.pi * 0.16 / 4.0 / 8.5
    uma, quatro = (mo.calcular(replace(BLOCO, n_estacas=n)).molas[1] for n in (1, 4))
    assert uma.kz == pytest.approx(k, rel=1e-3) and quatro.kz == pytest.approx(4 * k, rel=1e-3)
    # giro com o deslocamento livre: Σk·x² + 4 × a mola de giro da cabeça livre (a da estaca isolada)
    assert quatro.kr_x == pytest.approx(quatro.kr_y) and quatro.kr_x == pytest.approx(k + 4 * uma.kr_x, rel=1e-3)
    assert uma.kh_x == pytest.approx(uma.kh_y)


def test_bloco_de_duas_soma_o_recalque_da_vizinha():
    """Duas estacas com 1 kN cada recalcam w = f0 + f1 (Mindlin): Kz = 2/w, menor que o dobro da isolada."""
    from estructo.fundacoes.estacas import calculadora as ce
    from estructo.fundacoes.estacas.fundacalc import calculo as calc
    from estructo.fundacoes.estacas.fundacalc import recalque as rec
    par = pm.Parametros()
    res = ce.calcular(ce.DadosEstacaIsolada(ponta=BLOCO.ponta, topo=BLOCO.cota_apoio, camadas=BLOCO.camadas,
                                            spt=BLOCO.spt), par)
    cam = [calc.Camada(c.topo, c.base, c.solo) for c in BLOCO.camadas]
    (ws, wp), _ = rec.recalques_do_bloco(res, cam, par, [(-0.5, 0.0, 1.0), (0.5, 0.0, 1.0)])
    um, dois = mo.calcular(replace(BLOCO, n_estacas=1)).molas[0], mo.calcular(BLOCO).molas[0]
    assert dois.kz == pytest.approx(2.0 / (ws + wp), rel=1e-6) and um.kz < dois.kz < 2 * um.kz
    assert dois.kr_y > dois.kr_x and dois.kh_x > dois.kh_y        # as estacas ao longo de x prendem o giro em torno de y


def test_sondagem_curta_avisa_e_dado_ruim_para():
    curta = replace(SAPATA, spt=SAPATA.spt[:3])
    assert any("A sondagem termina" in a for a in mo.calcular(curta).avisos)
    assert not any("A sondagem termina" in a for a in mo.calcular(SAPATA).avisos)
    assert any("A sondagem termina" in a for a in mo.calcular(replace(BLOCO, ponta=14.5)).avisos)
    assert not any("A sondagem termina" in a for a in mo.calcular(BLOCO).avisos)
    for errado, msg in ((replace(SAPATA, b=0.0), "lados"), (replace(BLOCO, n_estacas=5), "1 a 4"),
                        (replace(BLOCO, espacamento=0.3), "sobrepõem"), (replace(SAPATA, cota_apoio=20.0), "passar"),
                        (replace(SAPATA, camadas=[CamadaSolo(0.0, 15.0, "Rocha sã")]), "rocha"),
                        (replace(SAPATA, spt=[(1.0, 4.0), (2.0, 6.0), (2.0, 40.0), (5.0, 9.0)]), "sem repetir"),
                        (replace(SAPATA, spt=[(1.0, 4.0), (5.0, -1.0)]), "negativo"),
                        (replace(SAPATA, camadas=[CamadaSolo(0.0, 4.0, "Argila"), CamadaSolo(6.0, 15.0, "Areia")]), "lacuna"),
                        (replace(SAPATA, camadas=[CamadaSolo(4.0, 0.0, "Argila")]), "abaixo do topo"),
                        (replace(BLOCO, spt=[(float(z), 0.0) for z in range(1, 16)]), "zero em toda")):
        with pytest.raises(ValueError, match=msg):
            mo.calcular(errado)


def test_horizontal_na_camada_finita():
    """2 × 2 com H = 2 m: R = 1,1284, R/H = 0,5642: (1 + 0,2821)/(1 + 0,7222) = 0,7445 (Kausel, 1974)."""
    assert mo.correcao_da_camada(2.0, 2.0, 2.0) == pytest.approx(0.7445, abs=1e-4)
    m = mo.calcular(replace(SAPATA, b=2.0, l=2.0, cota_apoio=1.0, camadas=[CamadaSolo(0.0, 3.0, "Areia")],
                            spt=[(1.0, 10.0), (2.0, 10.0), (3.0, 10.0)])).molas[0]
    assert m.kh_x / m.kz == pytest.approx((9 / 1.65) / (4.54 / 0.65) * 0.7445, abs=1e-3)


def test_rocha_e_o_indeslocavel():
    """Rocha a 9 m, abaixo da influência (7,72 m): não muda nada. A 4 m: o perfil para nela, sem aviso de sondagem curta."""
    funda = replace(SAPATA, camadas=[*SAPATA.camadas[:1], CamadaSolo(4.0, 9.0, "Areia argilosa"),
                                     CamadaSolo(9.0, 15.0, "Rocha sã")])
    assert mo.calcular(funda).molas[0].kz == pytest.approx(mo.calcular(SAPATA).molas[0].kz, rel=1e-9)
    rasa = mo.calcular(replace(SAPATA, camadas=[SAPATA.camadas[0], CamadaSolo(4.0, 15.0, "Rocha sã")]))
    assert rasa.molas[0].kz > mo.calcular(SAPATA).molas[0].kz
    assert not any("A sondagem termina" in a for a in rasa.avisos)


def test_base_grande_avisa_que_o_kv_nao_cai_com_o_tamanho():
    assert any("Prefira o modelo 1" in a for a in mo.calcular(replace(SAPATA, b=6.0, l=6.0)).avisos)
