"""D-3860 a D-3862 (VI.11i2): blocos de três estacas em linha e de cinco estacas pelo MBT do TQS.

Oráculo: BLOCO.LST do TQS V26 (só leitura), fyk 5000 kgf/cm², γn 1,2, COEFRED 0,90. Contas à mão (tf, cm), As = 1,2 · 1,4 · R · c / z / 4,348:
- três em linha a 120, pilar 40 × 40 (B4 da EST-OP-FUND-C50, fck 500, h 95, estaca 5 no bloco): FEq 125,1, z 78,9, ângulo 35,6° →
  c = 78,9/tan 35,6° = 110 = 120 − 40/4; R = FEq/3 → 22,5 cm² (com 40/3 daria 21,8);
- pentágono de lado 120, pilar 40 × 40 (B5 da mesma obra, h 100): FEq 101,9, z 85,5, ângulo 42,9° → c = 92,0 = 120/(2·sen 36°) − 40/4;
  R = FEq/5 e o tirante do lado = R·c/z/(2·sen 36°) → 7,2 cm²;
- quadrado com estaca central (B5 da EST-OP-FUND-C50-R2, cantos a 169,7, pilar 40 × 40, h 100): FEq 101,2, z 85,5, ângulo 38,9° → c = 84,85 − 10;
  R = FEq/5 → 6,8 cm² em cada linha, armadura concentrada;
- quadrado de 120 com uma no centro, armado em malha distribuída com «Porc p/ As da arm princ = 1,25» (D-705), pilar 30 × 30, fck 250 (TensLimP 136,6 = 0,85·0,9·250/1,4), estaca 1 cm no bloco (EST-TESTE-BLOCOS-F1 e -F2): por direção, os dois
  cantos com R = FEq/5 e c = 60 − 30/4 = 52,5: h 80, FEq 72,8, z 68,4 → 10,8; h 80, 88,0, 67,3 → 13,3; h 60, 80,4, 47,1 → 17,3;
  e com a estaca 10 cm no bloco (EST-TESTE-BLOCOS): h 80, 87,9, 58,3 → 15,3; h 60, 86,1, 35,2 → 24,8."""
import math
from dataclasses import replace

import pytest

from estructo.fundacoes.blocos import arranjos as ar
from estructo.fundacoes.blocos import mbt_tqs as mb
from estructo.fundacoes.blocos.armacao import Faixa, Necessidades
from estructo.fundacoes.blocos.bielas import braco_tqs, recuo_no_tqs
from estructo.fundacoes.blocos.cargas import ELU, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.criterios import parametros

TF = 9.80665
FYD_TQS = (5000 / 1.15 * TF / 100) / (500 / 1.15)


def _bloco(pts, h, lado, fck, emb=0.05):
    xs, ys = [abs(p[0]) for p in pts], [abs(p[1]) for p in pts]
    a, b = max(xs) + 0.35, max(ys) + 0.35
    return Bloco("B", ((-a, -b), (a, -b), (a, b), (-a, b)), h, tuple(Estaca(f"E{k}", x, y, 0.40) for k, (x, y) in enumerate(pts, 1)),
                 (PilarNoBloco("P", 0.0, 0.0, retangulo(lado, lado)),), embutimento=emb, fck=fck * TF / 100)


def _elu(feq):
    """A FEq da listagem já tem o peso próprio e o efeito do momento: carga centrada."""
    return Combinacao("ELU", ELU, (), Carregamento("ELU", {"P": Esforcos(N=1.4 * feq * TF)}, com_peso_proprio=False), False)


def _pentagono(lado=1.20):
    r = lado / (2 * math.sin(math.pi / 5))
    return [(r * math.cos(math.radians(90 + 72 * k)), r * math.sin(math.radians(90 + 72 * k))) for k in range(5)]


def _quincuncio(lado=1.20):
    m = lado / 2
    return [(-m, -m), (m, -m), (0.0, 0.0), (-m, m), (m, m)]


def test_tres_em_linha_com_o_no_a_um_quarto():
    b = _bloco([(-1.2, 0.0), (0.0, 0.0), (1.2, 0.0)], 0.95, 0.40, 500)
    assert recuo_no_tqs(b) == (0.25, 0.25)
    fx = mb.faixas(b, [_elu(125.1)], 1.2, 0.9, 0.90, 0.85)
    assert [f.as_cm2 for f in fx] == pytest.approx([22.5 * FYD_TQS], rel=0.01)


def test_pentagono_como_o_tqs():
    b = _bloco(_pentagono(), 1.00, 0.40, 500)
    assert mb.pentagono(b) == pytest.approx(1.20)
    c = 1.20 / (2 * math.sin(math.pi / 5)) - 0.10
    assert math.degrees(math.atan2(0.855, c)) == pytest.approx(42.90, abs=0.05)
    assert braco_tqs(b, Carregamento("ELU", {"P": Esforcos(N=1.68 * 89.3 * TF)}, com_peso_proprio=False), 0.95, 0.9, 0.85, c_biela=c)[1] \
        == pytest.approx(0.855, abs=0.002)
    assert mb.tirante_poligonal(b, [_elu(101.9)], 1.2, 0.9, 0.95, 0.85) == pytest.approx(7.2 * FYD_TQS, rel=0.01)
    assert mb.tirante_poligonal(b, [_elu(101.9)], 1.2, 0.9, 0.95, 0.85, estacas=(3,)) is None


@pytest.mark.parametrize("h, emb, feq, z, a_s", [(0.80, 0.01, 72.8, 0.684, 10.8), (0.80, 0.01, 88.0, 0.673, 13.3), (0.60, 0.01, 80.4, 0.471, 17.3),
                                                 (0.80, 0.10, 87.9, 0.583, 15.3), (0.60, 0.10, 86.1, 0.352, 24.8)])
def test_quadrado_com_uma_no_centro_como_o_tqs(h, emb, feq, z, a_s):
    b = _bloco(_quincuncio(), h, 0.30, 250, emb)
    pp = 1.9 * 1.9 * h * 2.5
    x_z = braco_tqs(b, Carregamento("ELU", {"P": Esforcos(N=1.68 * (feq - pp) * TF)}, com_peso_proprio=False), h - emb, 0.9, 0.85)
    assert x_z[1] == pytest.approx(z, rel=0.01)                                      # o braço da listagem (sem o peso próprio)
    carga = Carregamento("ELU", {"P": Esforcos(N=1.4 * (feq - pp) * TF)}, com_peso_proprio=True, fator_peso_proprio=1.4)
    b = replace(b, gama=2.5 * TF)
    fx = mb.faixas(b, [Combinacao("ELU", ELU, (), carga, False)], 1.2, 0.9, h - emb, 0.85, cinco=True)
    for d in "xy":
        assert sum(f.as_cm2 for f in fx if f.direcao == d) == pytest.approx(a_s / 1.25 * FYD_TQS, rel=0.012)
    nec = replace(parametros(), gama_n=1.2).mbt_tqs(b, Necessidades(1.0, 1.0, (), 0.5, 4.0, 5.0), [Combinacao("ELU", ELU, (), carga, False)])
    if emb == 0.01:                               # a malha inteira, com o 1,25 (o d' do critério é o da estaca 1 cm no bloco)
        assert nec.as_uniforme_x == pytest.approx(a_s * FYD_TQS, rel=0.03)
    assert mb.faixas(b, [_elu(feq)], 1.2, 0.9, h - emb, 0.85) is None                     # sem o critério, a treliça


def test_quadrado_com_uma_no_centro_em_faixas():
    b = _bloco(_quincuncio(1.697), 1.00, 0.40, 500)
    c = 1.697 / 2 - 0.10
    assert math.degrees(math.atan2(0.855, c)) == pytest.approx(48.8, abs=0.1)           # por direção; a listagem dá o da diagonal, 38,9°
    assert math.degrees(math.atan2(0.855, c * math.sqrt(2))) == pytest.approx(38.9, abs=0.1)
    fx = mb.faixas(b, [_elu(101.2)], 1.2, 0.9, 0.95, 0.85, cinco=True)
    assert len(fx) == 4 and all(f.as_cm2 == pytest.approx(6.8 * FYD_TQS, rel=0.015) for f in fx)


def test_cinco_em_linha_nao_muda():
    p = parametros()
    b = _bloco([(1.2 * k, 0.0) for k in range(-2, 3)], 1.40, 0.40, 500)
    alto = Necessidades(1.0, 1.0, (Faixa("x", 0.0, 99.0),), 0.5, 4.0, 5.0)
    assert max(f.as_cm2 for f in p.mbt_tqs(b, alto, [_elu(100.0)]).faixas) < 99.0          # em linha é grade: o piso é só do quadrado com centro


def test_criterio_liga_e_a_trelica_fica_como_piso():
    p = parametros()
    nec = Necessidades(1.0, 1.0, (Faixa("x", -0.6, 9.0),), 0.5, 4.0, 5.0)
    b = _bloco(_quincuncio(), 0.80, 0.30, 300)
    n2 = p.mbt_tqs(b, nec, [_elu(88.0)])
    assert max(f.as_cm2 for f in n2.faixas if f.direcao == "x") == 9.0
    assert n2.as_uniforme_x > 13.0
    assert replace(p, mbt_cinco=0.0).mbt_tqs(b, nec, [_elu(88.0)]) is nec
    pent = p.mbt_tqs(_bloco(_pentagono(), 1.00, 0.40, 500), Necessidades(1.0, 1.0, (), 0.5, 4.0, 5.0), [_elu(101.9)])
    assert len(pent.lados) == 5 and all(v.as_cm2 == pytest.approx(7.2 * FYD_TQS, rel=0.01) for v in pent.lados)


def test_fora_do_metodo():
    b = _bloco(_pentagono(), 1.00, 0.40, 500)
    assert mb.pentagono(replace(b, pilares=(replace(b.pilares[0], x=0.05),))) is None
    assert mb.pentagono(replace(b, estacas=(replace(b.estacas[0], y=1.20), *b.estacas[1:]))) is None
    q = _bloco(_quincuncio(), 0.80, 0.30, 300)
    assert mb.quadrado_com_centro(q.estacas) and mb.pentagono(q) is None and not mb.quadrado_com_centro(b.estacas)
    ret = _bloco([(-0.6, -0.9), (0.6, -0.9), (0.0, 0.0), (-0.6, 0.9), (0.6, 0.9)], 0.80, 0.30, 300)
    assert not mb.quadrado_com_centro(ret.estacas)


def test_quincuncio_vai_no_formato_0_da_ida():
    from estructo.tqs import ida
    from tools.obra_padrao_fundacoes_c50_tqs import projeto_fundacoes_c50
    proj = projeto_fundacoes_c50()
    e = proj.edificios[0]
    b5 = next(b for b in e.pavimentos[0].blocos if b.arranjo == "Quadrado com estaca central")
    d = next(f for f in ida.pacote(e, proj)["plantas"][0]["fundacoes"] if f["id"] == b5.id)
    lado = ar.CATALOGO[5][0].coordenadas(0.40, b5.espacamento_d)
    vao = 100 * (max(x for x, _ in lado) - min(x for x, _ in lado))
    assert d["formato"] == 0 and d["espacamento"] == pytest.approx([vao, vao], abs=0.01)
