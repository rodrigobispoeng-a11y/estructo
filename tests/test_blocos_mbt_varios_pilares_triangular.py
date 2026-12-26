"""D-3786 e D-3787 (VI.11i): tirantes do MBT do TQS com dois pilares no bloco e no bloco de três estacas em triângulo.

Oráculo: BLOCO.LST do TQS V26 (só leitura), fck 300 kgf/cm², fyk 5000 kgf/cm², γn 1,2, COEFRED 0,90, estaca 5 cm no bloco. As contas à mão
usam As = 1,2 · 1,4 · (FEq/n) · c / z / 4,348 (tf, cm), com z = 0,9 · (h − 5 − x/2) da listagem:
- B6 da EST-OP-FUNDACOES: 240 × 150 × 75, 6 estacas ø30 a 90 cm, dois pilares de 60 × 30 (envolvente 180 × 30), FEq 115,0 tf, x 0, z 63,0;
  c_x = 90 − 180/3 = 30 → 3,5; c_y = 45 − 30/4 = 37,5 → 4,4 cm²;
- triângulo, por lado: c = d/√3 − 0,30·am e As dividido por √3, com o ângulo atan(z/c) da listagem:
  B4 da EST-OP-FUNDACOES, 30 × 30, d 90,0, h 50, FEq 51,1, z 39,7, 42,76°: 4,1; B2 da EST-PB4B, 30 × 30, d 80,7, h 60, FEq 96,1, z 47,2, 51,5°: 5,7;
  B11 da EST-PB8-OBRA-1L, 14 × 50 (am = (14 + 28)/2 = 21), d 91,1, h 70, FEq 45,3, z 58,5, 51,6°: 2,7."""
import math

import pytest

from estructo.fundacoes.blocos import mbt_tqs as mb
from estructo.fundacoes.blocos.armacao import Faixa, Necessidades
from estructo.fundacoes.blocos.bielas import braco_tqs
from estructo.fundacoes.blocos.cargas import ELU, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.reacoes import rigido_6gl

TF = 9.80665
FCK = 300 * TF / 100
FYD_TQS = (5000 / 1.15 * TF / 100) / (500 / 1.15)                      # fyk 5000 kgf/cm² × 500 MPa (D-2365)


def _elu(esforcos, pp):
    return Combinacao("ELU", ELU, (), Carregamento("ELU", {k: 1.4 * e for k, e in esforcos.items()}, com_peso_proprio=pp,
                                                   fator_peso_proprio=1.4), False)


def _b6():
    estacas = tuple(Estaca(f"E{k}", x, y, 0.30) for k, (x, y) in enumerate(((x, y) for y in (-0.45, 0.45) for x in (-0.9, 0.0, 0.9)), 1))
    return Bloco("B6", ((-1.2, -0.75), (1.2, -0.75), (1.2, 0.75), (-1.2, 0.75)), 0.75, estacas,
                 (PilarNoBloco("P9", -0.6, 0.0, retangulo(0.6, 0.3)), PilarNoBloco("P17", 0.6, 0.0, retangulo(0.6, 0.3))),
                 embutimento=0.05, fck=FCK)


def test_dois_pilares_pelo_retangulo_que_os_contem():
    b = _b6()
    # FEq = 115,0 tf já com o peso próprio: carga centrada, metade em cada pilar
    fx = mb.faixas(b, [_elu({"P9": Esforcos(N=57.5 * TF), "P17": Esforcos(N=57.5 * TF)}, False)], 1.2, 0.9, 0.65, 0.85, True, varios=True)
    x = [f.as_cm2 for f in fx if f.direcao == "x"]
    y = [f.as_cm2 for f in fx if f.direcao == "y"]
    assert x == pytest.approx([3.5 * FYD_TQS] * 2, rel=0.015) and y == pytest.approx([4.4 * FYD_TQS] * 3, rel=0.015)
    assert mb.faixas(b, [_elu({"P9": Esforcos(N=1.0)}, False)], 1.2, 0.9, 0.65) is None                 # sem o critério, a treliça


def test_envolvente_guarda_as_reacoes():
    b = _b6()
    carga = Carregamento("c", {"P9": Esforcos(N=400.0, Vx=30.0, Vy=-12.0, Mx=9.0, My=-20.0, T=3.0),
                               "P17": Esforcos(N=250.0, Vx=-5.0, Vy=20.0, Mx=-4.0, My=11.0)}, com_peso_proprio=True)
    b2, c2 = mb.envolvente(b, carga)
    assert len(b2.pilares) == 1 and mb._lados_do_pilar(b2.pilares[0]) == pytest.approx((1.8, 0.3))
    for r, s in zip(rigido_6gl(b, carga).estacas, rigido_6gl(b2, c2).estacas):
        assert s.normal == pytest.approx(r.normal, rel=1e-9)


def _triangulo(d, h, a, b):
    r = d / math.sqrt(3)
    es = tuple(Estaca(f"E{k}", r * math.cos(math.radians(g)), r * math.sin(math.radians(g)), 0.30) for k, g in enumerate((90, 210, 330), 1))
    return Bloco("B", ((-0.9, -0.7), (0.9, -0.7), (0.9, 0.9), (-0.9, 0.9)), h, es, (PilarNoBloco("P", 0.0, 0.0, retangulo(a, b)),),
                 embutimento=0.05, fck=FCK)


@pytest.mark.parametrize("d, h, a, b, feq, z, angulo, a_s", [(0.900, 0.50, 0.30, 0.30, 51.1, 0.397, 42.76, 4.1),
                                                             (0.807, 0.60, 0.30, 0.30, 96.1, 0.472, 51.5, 5.7),
                                                             (0.911, 0.70, 0.14, 0.50, 45.3, 0.585, 51.6, 2.7)])
def test_triangulo_como_o_tqs(d, h, a, b, feq, z, angulo, a_s):
    bl, carga = _triangulo(d, h, a, b), _elu({"P": Esforcos(N=feq * TF)}, False)
    am = 0.5 * (min(a, b) + min(max(a, b), 2 * min(a, b)))
    c = d / math.sqrt(3) - 0.30 * am
    assert math.degrees(math.atan2(z, c)) == pytest.approx(angulo, abs=0.1)                                 # a geometria da listagem
    x_z = braco_tqs(bl, _elu({"P": Esforcos(N=1.2 * feq * TF)}, False).carregamento, h, 0.9, 0.0, c_biela=c)
    assert x_z[1] == pytest.approx(z, rel=0.01)
    assert mb.tirante_triangular(bl, [carga], 1.2, 0.9, h) == pytest.approx(a_s * FYD_TQS, rel=0.02)


def test_os_tres_lados_recebem_o_tirante_e_a_trelica_fica_como_piso():
    bl = _triangulo(0.90, 0.50, 0.30, 0.30)
    y0 = -0.90 / math.sqrt(3) / 2
    nec = mb.nos_tres_lados(bl, Necessidades(1.0, 1.0, (Faixa("x", y0, 3.0),), 0.5, 4.0, 5.0), 4.1)
    assert [f.as_cm2 for f in nec.faixas] == [4.1] and [v.as_cm2 for v in nec.lados] == [4.1] * 3
    assert (nec.as_uniforme_x, nec.as_uniforme_y) == pytest.approx((4.0 * 4.1 / 3.0, 5.0 * 4.1 / 3.0))
    maior = mb.nos_tres_lados(bl, Necessidades(1.0, 1.0, (Faixa("x", y0, 6.0),), 0.5, 4.0, 5.0), 4.1)
    assert [f.as_cm2 for f in maior.faixas] == [6.0]


def test_triangulo_fora_do_metodo():
    b = _triangulo(0.90, 0.50, 0.30, 0.30)
    from dataclasses import replace
    assert mb.triangular(b) == pytest.approx(0.90)
    assert mb.triangular(replace(b, pilares=(replace(b.pilares[0], x=0.05),))) is None
    assert mb.triangular(replace(b, estacas=(replace(b.estacas[0], y=0.70), *b.estacas[1:]))) is None
