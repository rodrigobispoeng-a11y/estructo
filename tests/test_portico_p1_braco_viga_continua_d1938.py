"""D-1938 (VI.10b3o2, 11/12/2026): viga contínua pelo pilar com a ligação P1 perpendicular, braço rígido como o TQS.

Oráculo de engenharia: o pórtico do TQS V26 da OBRA-2 em Modelo IV (ESPACIAL/FOR0001.POR e .RSX, caso VTN, pasta
privada). Na viga que ATRAVESSA o pilar, o nó da viga fica na projeção do centro do pilar no eixo dela e o braço rígido
ao longo da viga é offset de cada barra (P9 da Cobertura: nó 363, barras 395/397 com −0,085/+0,085, ligação 396 até o
centro do pilar); nas 17 ligações de viga contínua do .POR é sempre assim. Na viga que TERMINA no pilar o braço fica do
lado do pilar (D-1550). Com o braço inteiro do lado do pilar (antes), o toco da V108 entre a V802 e o P9 tinha a ponta
presa ao giro do pilar: P9 My no topo 18,0 × TQS 12,1 kN·m; com a D-1938, 11,4.

Oráculo do solver (estática e conta à mão; Timoshenko & Gere, *Mecânica dos Sólidos*): nó do pilar C engastado; viga
contínua por C em dois balanços, braço rígido e de cada lado até a face, trecho deformável Lf à esquerda e Lr à
direita, ligação P1 de comprimento a e inércia I_f (mola de rotação pura, k = 1,4·G·I_f/a, D-1935; G = E/2,4, NBR
6118:2023, 8.2.9). Carga P vertical na ponta esquerda. O nó da viga N fica no centro (braços do lado da viga):
- o momento em N é P·(Lf + e) e gira N de θ = P·(Lf + e)/k;
- ponta esquerda: δA = θ·(Lf + e) + P·Lf³/(3·E·I) (o braço gira com N);
- ponta direita (sem carga, gira de corpo rígido com N): δB = −θ·(e + Lr).
Com o braço do lado do pilar (critério 0) o nó da viga fica numa face e o momento na mola é outro (conta no teste).
"""
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from test_solver_snapshot import E_POR, _pilar_isolado

E_BRACO, LF, LR, A_P1, P = 0.25, 2.0, 1.5, 0.10, 10.0
I_VIGA = 0.20 * 0.60 ** 3 / 12
I_F = I_VIGA / 50
G_POR = E_POR / 2.4
K_P1 = 1.4 * G_POR * I_F / A_P1


def _viga_continua(braco_continua: float | None, perpendicular: float = 1.0):
    """C = nó engastado da base do pilar isolado (0; 0; 0); A = (−(e + Lf); 0; 0), B = (e + Lr; 0; 0); as duas barras
    são da mesma viga (mesma origem), com a ligação P1 na ponta i (em C) e o offset rígido ±e até a face."""
    s = _pilar_isolado()
    base = next(n for n in s.nos if abs(n.z) < 1e-9)
    topo = next(n for n in s.nos if abs(n.z - 3.0) < 1e-9)
    no_a = replace(topo, id="NA", x=-(E_BRACO + LF), z=0.0)
    no_b = replace(topo, id="NB", x=E_BRACO + LR, z=0.0)
    sec = replace(s.secoes[0], iy=I_VIGA, iz=I_VIGA, iyz=0.0)
    mola = ct.MolaLigacao("teste", 1.5, 1.0, True, comprimento=A_P1, inercia=I_F, fator_torcao=1.4)
    off_a = ct.Offset("OFF-A", base.id, (-E_BRACO, 0.0, 0.0), "eixo_pilar", (-E_BRACO, 0.0, 0.0), "teste")
    off_b = ct.Offset("OFF-B", base.id, (E_BRACO, 0.0, 0.0), "eixo_pilar", (E_BRACO, 0.0, 0.0), "teste")
    b0 = s.barras[0]
    ba = replace(b0, id="BA", no_i=base.id, no_j="NA", v_ref=(0.0, 0.0, 1.0), secao_id=sec.id, mola_i=mola,
                 offset_i="OFF-A")
    bb = replace(b0, id="BB", no_i=base.id, no_j="NB", v_ref=(0.0, 0.0, 1.0), secao_id=sec.id, mola_i=mola,
                 offset_i="OFF-B")
    par = tuple(x for x in s.parametros if x.chave not in ("portico_p1_perpendicular",
                                                           "portico_p1_braco_viga_continua"))
    par += (ct.Parametro("portico_p1_perpendicular", perpendicular, "teste"),)
    if braco_continua is not None:
        par += (ct.Parametro("portico_p1_braco_viga_continua", braco_continua, "teste"),)
    s = replace(s, nos=(base, no_a, no_b), secoes=(sec,) + tuple(s.secoes[1:]), barras=(ba, bb),
                offsets=tuple(s.offsets) + (off_a, off_b), parametros=par,
                casos=(ct.CasoAnalise("V", "ELS", "teste"),), cargas=(),
                cargas_concentradas=(ct.CargaConcentrada("C1", "V", "BA", LF, (0.0, 0.0, -P), (0.0, 0.0, 0.0), ()),))
    return ct.com_hash(s)


def _flechas(braco_continua, perpendicular=1.0):
    r = ss.resolver_snapshot(_viga_continua(braco_continua, perpendicular), "V")
    return -r.deslocamentos["NA"][2], -r.deslocamentos["NB"][2], r


def test_viga_continua_tem_o_no_no_centro_e_o_braco_do_lado_da_viga():
    d_a, d_b, r = _flechas(1.0)
    theta = P * (LF + E_BRACO) / K_P1
    # o trecho P1 é rígido na flexão (100 × I da viga em 0,10 m): a parcela dele fica abaixo de 10⁻⁶ do total
    assert d_a == pytest.approx(theta * (LF + E_BRACO) + P * LF ** 3 / (3 * E_POR * I_VIGA), rel=1e-5)
    assert d_b == pytest.approx(-theta * (E_BRACO + LR), rel=1e-5)
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(P, rel=1e-9)


def test_criterio_zero_deixa_o_braco_do_lado_do_pilar():
    """Braço inteiro do lado do pilar (D-1550): o nó da viga fica na face de uma das barras. Na face esquerda, a mola
    recebe só P·Lf (o cortante entra no pilar pelo braço rígido) e δA = P·Lf²/k + P·Lf³/(3EI); na direita, P·(Lf + 2e)
    e δA = P·(Lf + 2e)²/k + P·Lf³/(3EI). Nenhum dos dois é o do TQS. Sem o parâmetro no snapshot (gravado antes da
    D-1938), o mesmo de antes."""
    flexao = P * LF ** 3 / (3 * E_POR * I_VIGA)
    possiveis = (P * LF ** 2 / K_P1 + flexao, P * (LF + 2 * E_BRACO) ** 2 / K_P1 + flexao)
    for criterio in (0.0, None):
        d_a = _flechas(criterio)[0]
        assert min(abs(d_a - x) / x for x in possiveis) < 1e-5
        assert d_a != pytest.approx(_flechas(1.0)[0], rel=1e-3)


def test_so_vale_com_a_p1_perpendicular():
    """Com a ligação ao longo da viga (D-997, critério portico_p1_perpendicular 0) o critério não muda nada."""
    assert _flechas(1.0, 0.0)[0] == pytest.approx(_flechas(0.0, 0.0)[0], rel=1e-12)


def test_gerador_grava_o_criterio_ligado_por_padrao():
    from test_portico_p1_perpendicular_d1935 import _portico
    par = {p.chave: p.valor for p in _portico().parametros}
    assert par["portico_p1_braco_viga_continua"] == pytest.approx(1.0)
    par = {p.chave: p.valor for p in _portico(crit=(("portico_p1_braco_viga_continua", 0.0),)).parametros}
    assert par["portico_p1_braco_viga_continua"] == pytest.approx(0.0)
