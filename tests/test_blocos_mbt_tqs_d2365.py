"""D-2365: tirantes principais dos blocos de 2 a 6 estacas pelo MBT do TQS (obra-padrão VI.11).

Oráculo: BLOCO.LST do TQS V26.8.42 da obra-padrão (rodada de 13/12/2026, «Método de cálculo (2 a 6 est.):
Ibracon-MBT», COEFRED 0,90, γn 1,2, fck 300 kgf/cm², aço 50A). As do TQS em cm² com fyk = 5000 kgf/cm²
(fyd = 4347,8 kgf/cm² = 426,4 MPa); o Estructo usa 500 MPa (434,8 MPa): o As dele sai 1,9 % menor pela unidade
(D-706). Os blocos (estacas ø30, 5 cm dentro do bloco):

- B1: 4 estacas a 90 cm, 150 × 150 × 60, pilar 30 × 60, FEq 182,5 tf (com o PP de 3,4 tf), x («y») 10,1, z 44,97,
  Prin.X = Prin.Y = 14,7 («Quadrado», igualadas pela maior); B2: FEq 175,8, z 45,28, 14,1; B3: FEq 190,0, z 44,62, 15,4;
- B4: 6 estacas 3 × 2 (90 em x, 170 em y), 240 × 230 × 110, pilar 20 × 200, FEq 181,2 tf (PP 15,2), z 94,5,
  Prin.X 10,3, Prin.Y 4,3.

Conta à mão do B1 em x (tf): Rd = 1,4·182,5/4 = 63,875; c = 45 − 30/4 = 37,5; z = 0,9·(60 − 5 − 10,1/2) = 44,955;
As = 1,2·63,875·37,5/44,955/4,3478 = 14,71 cm² (TQS 14,7). Em y: c = 45 − 60/4 = 30 → 11,76, igualada a 14,7.
B4 em y: Rd = 1,4·30,2 = 42,28; c = 85 − 200/4 = 35; z = 0,9·105 = 94,5; As = 1,2·42,28·35/94,5/4,3478 = 4,32 (4,3).
"""
from dataclasses import replace

import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos import bielas as bi
from estructo.fundacoes.blocos import mbt_tqs as mb
from estructo.fundacoes.blocos.calculo import com_gama_n
from estructo.fundacoes.blocos.cargas import ELU, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.criterios import parametros

TF = 9.80665
FYD_TQS_SOBRE_ESTRUCTO = (5000 / 1.15 * TF / 100) / (500 / 1.15)     # 0,9807: fyk 5000 kgf/cm² × 500 MPa


def _bloco(h, pts, meio_x, meio_y, pilar):
    est = tuple(Estaca(f"E{i}", x, y, 0.30) for i, (x, y) in enumerate(pts, 1))
    cont = ((-meio_x, -meio_y), (meio_x, -meio_y), (meio_x, meio_y), (-meio_x, meio_y))
    return Bloco("B", cont, h, est, (PilarNoBloco("P", 0.0, 0.0, retangulo(*pilar)),), embutimento=0.05, fck=30.0)


def _b1():
    return _bloco(0.60, [(-0.45, -0.45), (0.45, -0.45), (0.45, 0.45), (-0.45, 0.45)], 0.75, 0.75, (0.30, 0.60))


def _b4():
    return _bloco(1.10, [(x, y) for y in (-0.85, 0.85) for x in (-0.9, 0.0, 0.9)], 1.20, 1.15, (0.20, 2.00))


def _elu(bloco, feq_tf):
    """Combinação ELU centrada com n·Rmáx = FEq do TQS (o PP do bloco no mesmo γ 1,4)."""
    pp = bloco.peso_por_volume * bloco.altura * 2 * abs(bloco.contorno[0][0]) * 2 * abs(bloco.contorno[0][1])
    car = Carregamento("ELU", {"P": Esforcos(N=1.4 * (feq_tf * TF - pp))}, com_peso_proprio=True,
                       fator_peso_proprio=1.4)
    return Combinacao("ELU", ELU, (), car, False)


@pytest.mark.parametrize("feq, as_tqs", [(182.5, 14.7), (175.8, 14.1), (190.0, 15.4)])
def test_b1_a_b3_em_x_como_o_tqs(feq, as_tqs):
    b = _b1()
    fx = mb.faixas(b, [_elu(b, feq)], 1.2, 0.9, 0.5)
    ax = {f.posicao: f.as_cm2 for f in fx if f.direcao == "x"}
    assert set(ax) == {-0.45, 0.45}
    # 1,9 % pela unidade do aço; o resto: a listagem com 1 casa (até 0,4 %) e o x (limite do nó 0,85·αv2·fcd com
    # 30 MPa × 300 kgf/cm², até 0,5 %)
    assert ax[0.45] == pytest.approx(as_tqs * FYD_TQS_SOBRE_ESTRUCTO, rel=0.01)


def test_b4_seis_estacas_como_o_tqs():
    b = _b4()
    fx = mb.faixas(b, [_elu(b, 181.2)], 1.2, 0.9, 1.0)
    ay = {f.posicao: f.as_cm2 for f in fx if f.direcao == "y"}
    ax = {f.posicao: f.as_cm2 for f in fx if f.direcao == "x"}
    assert set(ay) == {-0.9, 0.0, 0.9} and set(ax) == {-0.85, 0.85}
    assert ay[0.0] == pytest.approx(4.3 * FYD_TQS_SOBRE_ESTRUCTO, rel=0.02)
    # em x a conta à mão dá 10,50 nas unidades do TQS (10,3 na listagem): fica a 2 %, dentro dos 5 % do aço
    assert ax[0.85] == pytest.approx(10.3 * FYD_TQS_SOBRE_ESTRUCTO, rel=0.025)


def test_braco_com_coefred():
    """z = 0,9·(h − embutimento − x/2) e x no limite do nó (22.3.2): σ(x) ≤ 0,85·αv2·fcd < σ(x − passo)."""
    b = _b1()
    nd = 1.2 * 1.4 * (182.5 * TF - b.peso_por_volume * 0.60 * 1.5 * 1.5)
    carga = Carregamento("x", {"P": Esforcos(N=nd)}, com_peso_proprio=False)
    x, z = bi.braco_tqs(b, carga, 0.5, 0.9)
    assert z == pytest.approx(0.9 * (0.60 - 0.05 - x / 2), abs=1e-12)
    assert x == pytest.approx(0.101, abs=0.005)                       # TQS «y = 10.1»
    lim = 0.85 * (1 - 30 / 250) * 30 / 1.4 * 1000
    c = (0.375 ** 2 + 0.30 ** 2) ** 0.5

    def sigma(xx):
        zz = 0.9 * (0.55 - xx / 2)
        return nd / ((0.30 + 2 * xx) * (0.60 + 2 * xx) * zz ** 2 / (zz ** 2 + c ** 2))
    assert sigma(x) <= lim < sigma(x - bi.PASSO_X_TQS)
    # sem o coeficiente fica o braço da D-706 (z = d − x/2)
    x0, z0 = bi.braco_tqs(b, carga, 0.50)
    assert z0 == pytest.approx(0.50 - x0 / 2, abs=1e-12)


def test_bloco_quadrado_iguala_x_e_y_pela_maior():
    b = _b1()
    nec = ar.Necessidades(faixas=mb.faixas(b, [_elu(b, 182.5)], 1.2, 0.9, 0.5), as_dist_x=3.0, as_dist_y=2.0)
    ig = mb.igualar_quadrado(b, nec, 0.09)
    assert {round(f.as_cm2, 9) for f in ig.faixas} == {round(max(f.as_cm2 for f in nec.faixas), 9)}
    assert ig.as_dist_x == ig.as_dist_y == 3.0
    # B4: 240 × 230, diferença de 10 cm > 9 cm: não é quadrado (o TQS dá X 10,3 e Y 4,3)
    assert not mb.quadrado(_b4(), 0.09)
    assert mb.quadrado(_b4(), 0.10)


def test_fora_do_mbt_fica_a_trelica():
    b = _b1()
    excentrico = replace(b, pilares=(PilarNoBloco("P", 0.10, 0.0, retangulo(0.30, 0.60)),))
    dois = replace(b, pilares=b.pilares + (PilarNoBloco("Q", 0.0, 0.3, retangulo(0.2, 0.2)),))
    assert mb.aplica(b) and not mb.aplica(excentrico) and not mb.aplica(dois)
    assert mb.faixas(excentrico, [_elu(b, 182.5)], 1.2, 0.9, 0.5) is None


def test_criterio_escolhe_o_tqs_ou_a_trelica():
    b = _b1()
    nec = ar.Necessidades(faixas=(ar.Faixa("x", 0.45, 1.0),))
    tqs = parametros()
    assert tqs.tirante_principal == "MBT do TQS" and tqs.coef_altura_util == 0.9
    assert tqs.quadrado_tolerancia == pytest.approx(0.09)
    com = tqs.mbt_tqs(b, nec, [_elu(b, 182.5)])
    assert len(com.faixas) == 4 and min(f.as_cm2 for f in com.faixas) > 14.0
    trelica = replace(tqs, tirante_principal="treliça do Estructo")
    assert trelica.mbt_tqs(b, nec, [_elu(b, 182.5)]) is nec


def test_gama_n_entra_no_tirante():
    b = _b1()
    um = mb.faixas(b, [_elu(b, 182.5)], 1.0, 0.9, 0.5)
    gn = mb.faixas(b, [_elu(b, 182.5)], 1.2, 0.9, 0.5)
    # o x cresce com γn (o braço diminui): a razão passa um pouco de 1,2
    assert 1.2 < gn[0].as_cm2 / um[0].as_cm2 < 1.26
    assert com_gama_n(_elu(b, 1.0).carregamento, 1.2).fator_peso_proprio == pytest.approx(1.68)
