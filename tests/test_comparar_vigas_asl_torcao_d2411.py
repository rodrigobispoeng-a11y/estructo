"""D-2411 (20/12/2026): o «As» de flexão do RELGER do TQS já traz o ΔAsl de torção da face de cima ou de baixo do vão
(RELDTFPS da obra-padrão, Piso 2, V6 vão 1: «Dimensionamento - As = 1,65 cm2» e «As,max no vão após comparação com
Asl nos extremos = 1,70 cm2»); o comparador soma o mesmo ΔAsl ao As de flexão do Estructo (como o detalhe, D-408).

Conta à mão (a seção da V6: bw = 15, h = 50 cm, C30, c1 = 4,3 cm, TSd = 72,56 kN·cm, θ = 45°):
- A = 750 cm², u = 130 cm, A/u = 5,769 cm < 2·c1 = 8,6 cm → he = 5,769 cm (17.5.1.4.1); lado de cima/baixo entre os
  eixos das barras de canto: 15 − 2·4,3 = 6,4 cm;
- fctm = 0,3·30^(2/3) = 2,8965 MPa; ρmín = 0,2·fctm/fywk = 0,2·2,8965/500 = 0,0011586;
- Asl mínima por cm do perímetro = ρmín·he = 0,0011586·5,769 = 0,006684 cm²/cm (a calculada, 0,00315, é menor);
- ΔAsl da face = 0,006684·6,4 = 0,04278 cm² → 1,608 + 0,043 = 1,651 cm² (TQS 1,70; antes 5,1 %, agora 2,9 %).
"""
from types import SimpleNamespace

import pytest

from estructo.tqs.comparar_vigas import _delta_asl_torcao
from estructo.vigas import torcao as tc
from estructo.vigas.flexao import concreto


def test_delta_asl_da_face_a_mao():
    tor = tc.dimensionar(15.0, 50.0, concreto(30.0), 72.56, 45.0, 4.3)
    assert _delta_asl_torcao(SimpleNamespace(torcao=tor)) == pytest.approx(0.04278, abs=2e-4)


def test_sem_torcao_nada_a_somar():
    assert _delta_asl_torcao(SimpleNamespace(torcao=None)) == 0.0
    assert _delta_asl_torcao(None) == 0.0
