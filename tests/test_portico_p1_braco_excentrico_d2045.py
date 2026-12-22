"""D-2045 (VI.5g, OBRA-9, 11/12/2026): viga contínua pelo pilar ligada FORA da projeção do centro (no cruzamento com
outra viga, D-2042): o braço ao longo da viga fica do lado do pilar, não vira offset das barras (D-1938).

Oráculo de engenharia: o pórtico do TQS V22 da OBRA-9 (ESPACIAL/FOR0001.POR e .RSX, caso 6 «- VTN», pasta privada). A
V211 passa ao lado do P12 e as barras 520/521 chegam ao nó 291 do pilar com o MESMO offset (0,080; −0,130): o braço
ao longo da viga aponta para dentro do vão numa barra e para trás na outra (não é o trecho rígido até a face, que nas
17 ligações da D-1938 aponta para dentro do vão nas duas). Com a D-1938 o nó da viga ia à projeção do centro e a
excentricidade de 13 cm da carga da V211 (≈ 170 kN) passava pela mola P1: P12 Mx no topo do lance 16,5 × TQS 23,5 kN·m;
com o braço do lado do pilar, 23,1.

Oráculo do solver (estática e conta à mão, o mesmo modelo de tests/test_portico_p1_braco_viga_continua_d1938.py):
nó do pilar C engastado; viga contínua com as duas barras ligadas a C pelo mesmo offset (−e; 0; 0), e = 0,13; ponta
esquerda A em x = −(e + Lf) com a carga P, ponta direita B em x = Lr. Mola P1 de rotação pura k = 1,4·G·I_f/a.
- critério 1 (D-2045): o nó da viga fica em −e (braço do lado do pilar); momento na mola P·Lf;
  δA = P·Lf²/k + P·Lf³/(3·E·I).
- critério 0 (D-1938): o nó da viga vai a C e cada barra ganha o braço −e; momento na mola P·(Lf + e);
  δA = P·(Lf + e)²/k + P·Lf³/(3·E·I)."""
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from test_solver_snapshot import E_POR, _pilar_isolado

E_ARM, LF, LR, A_P1, P = 0.13, 2.0, 1.5, 0.10, 10.0
I_VIGA = 0.20 * 0.60 ** 3 / 12
I_F = I_VIGA / 50
K_P1 = 1.4 * (E_POR / 2.4) * I_F / A_P1


def _viga(excentrico: float):
    s = _pilar_isolado()
    base = next(n for n in s.nos if abs(n.z) < 1e-9)
    topo = next(n for n in s.nos if abs(n.z - 3.0) < 1e-9)
    no_a = replace(topo, id="NA", x=-(E_ARM + LF), z=0.0)
    no_b = replace(topo, id="NB", x=LR, z=0.0)
    sec = replace(s.secoes[0], iy=I_VIGA, iz=I_VIGA, iyz=0.0)
    mola = ct.MolaLigacao("teste", 1.5, 1.0, True, comprimento=A_P1, inercia=I_F, fator_torcao=1.4)
    off = ct.Offset("OFF", base.id, (-E_ARM, 0.0, 0.0), "eixo_pilar", (-E_ARM, 0.0, 0.0), "teste")
    b0 = s.barras[0]
    ba = replace(b0, id="BA", no_i=base.id, no_j="NA", v_ref=(0.0, 0.0, 1.0), secao_id=sec.id, mola_i=mola,
                 offset_i="OFF")
    bb = replace(b0, id="BB", no_i=base.id, no_j="NB", v_ref=(0.0, 0.0, 1.0), secao_id=sec.id, mola_i=mola,
                 offset_i="OFF")
    fora = ("portico_p1_perpendicular", "portico_p1_braco_viga_continua", "portico_p1_braco_excentrico_no_pilar")
    par = tuple(x for x in s.parametros if x.chave not in fora)
    par += (ct.Parametro("portico_p1_perpendicular", 1.0, "teste"),
            ct.Parametro("portico_p1_braco_viga_continua", 1.0, "teste"),
            ct.Parametro("portico_p1_braco_excentrico_no_pilar", excentrico, "teste"))
    s = replace(s, nos=(base, no_a, no_b), secoes=(sec,) + tuple(s.secoes[1:]), barras=(ba, bb),
                offsets=tuple(s.offsets) + (off,), parametros=par,
                casos=(ct.CasoAnalise("V", "ELS", "teste"),), cargas=(),
                cargas_concentradas=(ct.CargaConcentrada("C1", "V", "BA", LF, (0.0, 0.0, -P), (0.0, 0.0, 0.0), ()),))
    return ct.com_hash(s)


def _flecha_a(excentrico):
    r = ss.resolver_snapshot(_viga(excentrico), "V")
    return -r.deslocamentos["NA"][2], r


def test_braco_excentrico_fica_do_lado_do_pilar():
    d_a, r = _flecha_a(1.0)
    assert d_a == pytest.approx(P * LF ** 2 / K_P1 + P * LF ** 3 / (3 * E_POR * I_VIGA), rel=1e-5)
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(P, rel=1e-9)


def test_criterio_zero_volta_a_d1938():
    d_a, _r = _flecha_a(0.0)
    assert d_a == pytest.approx(P * (LF + E_ARM) ** 2 / K_P1 + P * LF ** 3 / (3 * E_POR * I_VIGA), rel=1e-5)
