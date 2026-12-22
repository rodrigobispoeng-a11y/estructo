"""D-1030 (comparação de aço com o TQS, 29/11/2026): bitola das barras de flexão escolhida em cada seção da viga e
o ø5 das lajes só a partir de c/15.

Vigas. No edifício de teste da ponte o Estructo punha Ø16 em todas as barras de flexão (2 no mínimo): no Tipo, As,nec
somada de 150 cm² e adotada de 243 cm² (+62 %), aço das vigas +30 % sobre o TQS. O TQS escolhe a bitola pela As de
cada trecho (docs.tqs.com.br id 3761, «Flexão»; RELGER.LST: ø10 a ø16, mínimo de 2 barras).

Caso: a V1 20 × 50 biapoiada de 5 m da fatia 1 (q = 20 kN/m), positivo do Vão 1 com As = 4,522 cm² (o mesmo de
`test_impor_bitola_viga`). Áreas à mão, A = π·φ²/4, n = max(2, ⌈As/A⌉):
- φ 10: 0,7854 cm² → 6 barras = 4,712 cm²;
- φ 12,5: 1,2272 cm² → 4 barras = 4,909 cm²;
- φ 16: 2,0106 cm² → 3 barras = 6,032 cm²;
- φ 20: 3,1416 cm² → 2 barras = 6,283 cm²;  φ 25: 4,9087 → 2 barras = 9,817 cm².
Com o limite de 4 barras por face (padrão): 4 φ 12,5 (a menor área entre as que cabem no limite; a seguinte, 3 φ 16,
fica 6,032/4,909 − 1 = 23 % acima, além da folga de 10 %). Sem limite: a menor é 6 φ 10 (4,712); 4 φ 12,5 fica
4,909/4,712 − 1 = 4,2 % acima, dentro da folga de 10 %, e tem menos barras: 4 φ 12,5. Sem limite e sem folga: 6 φ 10.

Lajes (arranjos do TQS do edifício de teste, PRJ-0001.INL: ø5 só c/15 e c/20). Série do escritório 10/12/15/20:
- As = 1,91 cm²/m: ø5 → s = ⌊19,635/1,91⌋ = 10 cm < 15 → ø6,3: s = ⌊31,17/1,91⌋ = 16 → 15 da série → ø6,3 c/15;
  sem a regra, ø5 c/10 (como antes);
- As = 1,20 cm²/m: ø5 → s = ⌊19,635/1,20⌋ = 16 → 15 da série → ø5 c/15 (a regra não muda nada).
"""
from __future__ import annotations

import dataclasses
import math

import pytest

from estructo.lajes import dimensionamento as dl
from estructo.vigas import armacao as am
from estructo.vigas import processamento as pr

from test_juntar_ferros import caso

pytestmark = pytest.mark.usefixtures("vigas_materiais_classe_antes_d2429", "vigas_positivo_cg_antes_d2495")   # D-2429, D-2495


def _inferiores(**par):
    proj, ed, ter, v = caso(q=20.0)
    proj.criterios = []                                # o padrão da Central (o caso fixa «Ø16 em todas»)
    orig = pr.parametros_armacao
    try:
        if par:
            pr.parametros_armacao = lambda *a: dataclasses.replace(orig(*a), **par)
        vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    finally:
        pr.parametros_armacao = orig
    assert vp.ok, vp.erro
    sf = next(s for s in vp.dimensionamento.flexao if s.rotulo == "Vão 1")
    return [b for b in vp.armacao.barras if b.face == am.INFERIOR], sf, vp


def _area(phi):
    return math.pi * (phi / 10.0) ** 2 / 4.0


def test_padrao_menor_area_com_ate_4_barras():
    barras, sf, vp = _inferiores()
    assert sf.resultado.as_adotada == pytest.approx(4.522, abs=1e-3)
    assert {b.phi for b in barras} == {12.5}
    assert sum(b.qtd for b in barras) == 4
    assert 4 * _area(12.5) == pytest.approx(4.909, abs=1e-3)
    assert sum(b.mrd_barra * b.qtd for b in barras if b.s0 < 2.5 < b.s1) >= sf.md      # o arranjo real resiste a Md
    assert am.cobertura(vp.armacao.barras, vp.dimensionamento) == []


def test_sem_limite_a_folga_prefere_menos_barras():
    barras, _sf, _vp = _inferiores(max_barras_flexao=0)
    assert {b.phi for b in barras} == {12.5} and sum(b.qtd for b in barras) == 4
    assert 4 * _area(12.5) / (6 * _area(10.0)) - 1 == pytest.approx(0.042, abs=1e-3)


def test_sem_limite_e_sem_folga_fica_a_menor_area():
    barras, sf, vp = _inferiores(max_barras_flexao=0, folga_bitola_flexao=0.0)
    assert {b.phi for b in barras} == {10.0}
    assert sum(b.qtd for b in barras) == 6
    assert 6 * _area(10.0) == pytest.approx(4.712, abs=1e-3)
    assert am.cobertura(vp.armacao.barras, vp.dimensionamento) == []


def test_modo_phi16_em_todas_volta_ao_comportamento_anterior():
    barras, _sf, _vp = _inferiores(bitolas_flexao=())
    assert [(b.qtd, b.phi) for b in barras] == [(2, 16.0), (1, 16.0)]


def test_bitola_imposta_vence_a_escolha():
    proj, ed, ter, v = caso(q=20.0)
    proj.criterios = []
    v.bitolas_impostas = {"Vão 1": 20.0}
    vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    assert {b.phi for b in vp.armacao.barras if b.face == am.INFERIOR} == {20.0}


def test_criterios_da_central_ligam_a_escolha():
    from estructo import criterios as cr
    proj, ed, _ter, v = caso(q=20.0)
    proj.criterios = []
    par = pr.parametros_armacao(proj, ed, v)
    assert par.bitolas_flexao == (8.0, 10.0, 12.5, 16.0, 20.0, 25.0)          # ø8 desde a CAL.6 (D-1825)
    assert par.max_barras_flexao == 4 and par.folga_bitola_flexao == pytest.approx(0.10)
    assert cr.POR_CHAVE["vigas_bitola_flexao_modo"].opcoes == ("Menor área por seção (TQS)", "Ø16 em todas")


@pytest.mark.parametrize("as_nec, phi5, esperado", [(1.91, 0.15, (6.3, 0.15)), (1.91, 0.0, (5.0, 0.10)),
                                                     (1.20, 0.15, (5.0, 0.15))])
def test_laje_phi5_so_a_partir_de_c15(as_nec, phi5, esperado):
    par = dl.ParametrosLaje(fck=25.0, cobrimento=0.025, espacamentos=dl.SERIE_ESCRITORIO,
                            espacamento_minimo_phi5=phi5)
    b, s, avisos = dl.escolher(as_nec, 0.20, 15.0, par, dl.INFERIOR)
    assert (b, round(s, 2)) == esperado and avisos == []
