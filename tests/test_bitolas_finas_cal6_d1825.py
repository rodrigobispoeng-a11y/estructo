"""CAL.6 (calibração do detalhamento contra o TQS, 11/12/2026): bitolas finas nas barras longitudinais das vigas.

Achados na OBRA-2 (121 vigas com a armadura do TQS) e na OBRA-3 R02:
- D-1825: o RELGER.LST do TQS escolhe 2 ø8 nas seções de As mínima (V1 do Térreo da OBRA-2, 19/30: «As = 0.85 [2 B
  8.0mm]»; 59 seções com 2 ø8 nos três pavimentos, nenhuma com 3 ou 4 ø8); o Estructo começava a lista em ø10 (D-1030)
  e punha 2 ø10. A lista padrão `vigas_bitolas_flexao` passa a começar em ø8, e as bitolas finas só entram em grupos
  de até `vigas_bitolas_finas_max_barras` (2) barras;
- D-1826: o porta-estribo era ø10 fixo no código (VigaCalc), sem critério. Agora `vigas_bitola_porta_estribos`, padrão
  ø8 (o TQS usa ø5 a ø10 nas vigas da OBRA-2), nunca mais fino que o estribo mais grosso da viga;
- D-1827: a escolha por seção pode pôr ø8 num apoio e ø10 no outro, e as barras de cima deixam de se juntar numa só
  (V14 e V117 da OBRA-3 ficavam mais pesadas com ø8). A viga é armada com e sem as bitolas abaixo de ø10 e fica a de
  menor peso.

Oráculos à mão (fck 25, CA-50, c = 2,5 cm, ø5 nos estribos; seção 20/30):
- As,mín = 0,15 %·bw·h (Tabela 17.3, fck 25) = 0,0015·20·30 = 0,90 cm²; Md,mín = 0,8·W0·fctk,sup (17.3.5.2.1), com
  W0 = 20·30²/6 = 3 000 cm³ e fctk,sup = 1,3·0,3·25^(2/3) = 3,334 MPa: 800 kN·cm, que pede menos que 0,90 cm²;
- 2 ø8 = 2·π·0,8²/4 = 1,005 cm² ≥ 0,90 (a de menor área entre as que resistem); 2 ø6,3 = 0,623 < 0,90; 2 ø10 =
  1,571 cm²;
- biapoiada de 3 m (centros de pilares de 20 cm), q = 5 kN/m: Md = 5·3²/8 = 5,63 kN·m < Md,mín, a mínima governa.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.desenho import ferros
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from test_vigas_v6_armacao import _biapoiada, _dois_vaos, _par, _viga

F8 = (8.0, 10.0, 12.5, 16.0, 20.0, 25.0)
F10 = F8[1:]
A8, A63, A10 = (2 * math.pi * (phi / 10) ** 2 / 4 for phi in (8.0, 6.3, 10.0))
AS_MIN = 0.0015 * 20 * 30
# o que a main liga no processamento (CAL.1 a CAL.4)
CAL = am.ParametrosArmacao(porta_na_capacidade=True, negativo_escalonado=True, porta_como_reforco=True,
                           juntar_porta_estribos=True, juntar_positivo_cortado=True)


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


def test_oraculos_a_mao():
    assert AS_MIN == pytest.approx(0.90)
    w0, fctk_sup = 20 * 30 ** 2 / 6, 1.3 * 0.3 * 25 ** (2 / 3) / 10
    assert 0.8 * w0 * fctk_sup == pytest.approx(800.2, abs=0.5)
    assert A8 == pytest.approx(1.005, abs=1e-3) and A8 >= AS_MIN
    assert A63 == pytest.approx(0.623, abs=1e-3) and A63 < AS_MIN
    assert A10 == pytest.approx(1.571, abs=1e-3)
    assert 5 * 3 ** 2 / 8 * 100 < 800.2


def _pequena():
    return dm.dimensionar_viga(_viga([0.0, 3.0], h=0.30), EsforcoViga("V1", DIGITADO, (_biapoiada(5.0, 3.0),)),
                               _par())


# ------------------------------------------------------------------------------------------------- D-1825
def test_secao_de_as_minima_com_2_phi8():
    res = _pequena()
    (vao,) = [f for f in res.flexao if f.rotulo.startswith("Vão")]
    assert vao.resultado.as_adotada == pytest.approx(AS_MIN, abs=1e-6)
    com = am.armar_viga(res, replace(CAL, bitolas_flexao=F8))
    sem = am.armar_viga(res, replace(CAL, bitolas_flexao=F10))
    (pos,) = [b for b in com.barras if b.face == am.INFERIOR]
    assert (pos.qtd, pos.phi) == (2, 8.0)
    assert [(b.qtd, b.phi) for b in sem.barras if b.face == am.INFERIOR] == [(2, 10.0)]
    assert am.massa_kg(com) < am.massa_kg(sem)


def test_finas_so_em_duas_barras():
    """q = 16 kN/m na biapoiada de 3 m: Md = 16·3²/8 = 18 kN·m e As ≈ 1,64 cm² (V.5). Candidatas de menor área:
    4 ø8 = 2,01 cm² (duas no vão e duas cortadas) e 2 ø12,5 = 2,45 cm²; 2 ø10 = 1,57 < 1,64 não serve. Com o limite de
    2 barras finas (D-1825), ficam as 2 ø12,5, como o TQS (nunca 3 ou 4 ø8 no RELGER das OBRA-2 e OBRA-3)."""
    res = dm.dimensionar_viga(_viga([0.0, 3.0], h=0.30), EsforcoViga("V1", DIGITADO, (_biapoiada(16.0, 3.0),)),
                              _par())
    (vao,) = [f for f in res.flexao if f.rotulo.startswith("Vão")]
    assert vao.md == pytest.approx(16 * 3 ** 2 / 8, rel=0.01)
    assert A10 < vao.resultado.as_adotada < 2 * A8 < 2 * math.pi * 1.25 ** 2 / 4
    sem_limite = am.armar_viga(res, am.ParametrosArmacao(bitolas_flexao=F8))
    assert sum(b.qtd for b in sem_limite.barras if b.face == am.INFERIOR and b.phi == 8.0) == 4
    com = am.armar_viga(res, am.ParametrosArmacao(bitolas_flexao=F8, max_barras_finas=2))
    assert [(b.qtd, b.phi) for b in com.barras if b.face == am.INFERIOR] == [(2, 12.5)]
    assert am.ParametrosArmacao(max_barras_finas=2).fina_demais(8.0, 3)
    assert not am.ParametrosArmacao(max_barras_finas=2).fina_demais(10.0, 3)
    assert not am.ParametrosArmacao().fina_demais(8.0, 4)


def test_criterios_no_catalogo():
    from estructo import criterios as cr

    def valor(chave):
        return cr.valor_efetivo(chave, (), "NBR 6118:2023").valor
    assert tuple(valor("vigas_bitolas_flexao")) == F8
    assert valor("vigas_bitola_porta_estribos") == 8.0
    assert valor("vigas_bitolas_finas_so_se_economizam") is True
    assert valor("vigas_bitolas_finas_max_barras") == 2.0


# ------------------------------------------------------------------------------------------------- D-1826
def test_porta_estribo_pelo_criterio():
    res = _pequena()
    (porta,) = [b for b in am.armar_viga(res, replace(CAL, bitolas_flexao=F8, phi_porta=8.0)).barras
                if b.face == am.SUPERIOR]
    assert "porta-estribos" in porta.descricao and (porta.qtd, porta.phi) == (2, 8.0)
    (porta,) = [b for b in am.armar_viga(res, CAL).barras if b.face == am.SUPERIOR]
    assert porta.phi == 10.0                          # sem o critério: o ø10 do VigaCalc


def test_porta_estribo_nunca_mais_fino_que_o_estribo():
    par_v = dm.ParametrosViga(fck=25.0, cobrimento=0.025, phi_estribo=10.0, phi_long=12.5)
    res = dm.dimensionar_viga(_viga([0.0, 3.0], h=0.30), EsforcoViga("V1", DIGITADO, (_biapoiada(5.0, 3.0),)), par_v)
    assert max(t.estribos.phi for t in res.cortante) == 10.0
    par = replace(CAL, bitolas_flexao=F8, phi_porta=8.0)
    sup = [b for b in am.armar_viga(res, par).barras if b.face == am.SUPERIOR]
    assert {b.phi for b in sup} == {8.0}              # sem a regra
    sup = [b for b in am.armar_viga(res, replace(par, porta_ao_menos_estribo=True)).barras if b.face == am.SUPERIOR]
    assert {b.phi for b in sup} == {10.0}             # o estribo ø10 abraça uma barra de ø10


def test_bitola_comercial_do_criterio():
    from estructo.vigas.processamento import _bitola_comercial
    assert [_bitola_comercial(x) for x in (5.0, 6.0, 7.0, 8.0, 9.0, 12.0)] == [5.0, 6.3, 6.3, 8.0, 8.0, 12.5]


# ------------------------------------------------------------------------------------------------- D-1827
@pytest.mark.parametrize("q, L, dois", [(5, 3.0, False), (20, 3.0, True), (30, 3.0, True), (15, 4.0, True),
                                        (35, 4.0, True), (40, 5.0, False)])
def test_fica_a_armacao_mais_leve(q, L, dois):
    v = _viga([0.0, L, 2 * L] if dois else [0.0, L], h=0.30)
    res = dm.dimensionar_viga(v, EsforcoViga("V1", DIGITADO, ((_dois_vaos if dois else _biapoiada)(q, L),)), _par())
    finas = replace(CAL, bitolas_flexao=F8, phi_porta=8.0)
    com = am.armar_viga(res, finas)
    sem = am.armar_viga(res, replace(CAL, bitolas_flexao=F10, phi_porta=10.0))
    esc = am.armar_viga(res, replace(finas, comparar_sem_finas=True))
    assert am.massa_kg(esc) == pytest.approx(min(am.massa_kg(com), am.massa_kg(sem)), abs=0.06)


def test_sem_as_finas_quando_pesam_mais(monkeypatch):
    # ø8 artificialmente pesado (10 kg/m): a armação sem as finas fica mais leve e é a escolhida
    real = ferros.massa_linear
    monkeypatch.setattr(ferros, "massa_linear", lambda phi: 10.0 if phi == 8.0 else real(phi))
    res = _pequena()
    finas = replace(CAL, bitolas_flexao=F8, phi_porta=8.0)
    assert {b.phi for b in am.armar_viga(res, finas).barras} == {8.0}
    esc = am.armar_viga(res, replace(finas, comparar_sem_finas=True))
    assert {b.phi for b in esc.barras} == {10.0}
    assert any("D-1827" in linha[2] for linha in esc.comprimentos)
    # e com o ø8 no peso real, ficam as finas
    monkeypatch.setattr(ferros, "massa_linear", real)
    assert {b.phi for b in am.armar_viga(res, replace(finas, comparar_sem_finas=True)).barras} == {8.0}
