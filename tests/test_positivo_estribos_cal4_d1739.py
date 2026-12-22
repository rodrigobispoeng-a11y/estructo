"""CAL.4 (calibração do detalhamento contra o TQS, 11/12/2026): positivo cortado e estribos por trecho do vão.

Achados na OBRA-2 (V107, 30/50, 6,58 m entre as vigas V801 e V802, pilar que nasce a 1,30 m):
- D-1739: o positivo «cortado» (2 ø25 retas) saía do mesmo tamanho das 2 ø25 com gancho que vão aos apoios: o ponto
  em que passa a ser necessário, menos aℓ e ℓb, já passava das pontas. Agora todas vão aos apoios numa posição só,
  ancoradas com a As,ef de todas (o TQS leva as 5 ø20 aos apoios, com gancho);
- D-1821: o CAD/Vigas do TQS divide cada vão em trechos (ESTRIB.LST: 15–172, 172–329, 329–486, 486–643 cm na V107) e
  arma cada um com a maior cortante dele (ø6,3 c/12 no 1º, c/18 nos outros). O Estructo dava ao vão inteiro o estribo
  da maior cortante. Agora o vão se divide em até `estribo_trechos` partes iguais de pelo menos
  `estribo_trecho_minimo` (2,5 m → 2, 3,0 m → 3, 6,3 m → 4, como os trechos do TQS na OBRA-2).

Oráculos à mão (fck 25, CA-50, c = 2,5 cm, ø5 nos estribos, ø12,5 nas barras; 20/50; 17.4.2.2, modelo I):
- d = 50 − 2,5 − 0,5 − 0,625 = 46,375 cm; fctd = 0,7·0,3·25^(2/3)/1,4 = 0,12825 kN/cm²;
  Vc0 = 0,6·fctd·bw·d = 71,37 kN; fywd = 43,478 kN/cm²; 0,9·d·fywd = 1 814,7 kN/cm por cm²/cm;
- ρw,mín = 0,2·fctm/fywk = 0,2·0,2565/50 = 0,001026 → Asw,mín/s = 0,02052 cm²/cm (bw = 20); Vsd,mín = 108,6 kN;
- biapoiada de 5 m entre centros de pilares de 20 cm, q = 70 kN/m: faces a 0,10 e 4,90 m, 4 trechos de 1,20 m;
  1º e 4º com |V| = 70·2,4 = 168 kN → Asw/s = (168 − 71,37)/1 814,7 = 0,05325 → s = 2·0,19635/0,05325 = 7,37 →
  7,0 cm; 2º e 3º com |V| = 70·1,2 = 84 kN < Vsd,mín → a mínima: s = 0,3927/0,02052 = 19,14 → 19,0 cm;
- gancho mínimo do ø12,5 (9.4.2.3, D = 5φ): 8φ + D/2 + φ = 10 + 3,125 + 1,25 = 14,4 → 15 cm.
"""
from __future__ import annotations

import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from test_vigas_v6_armacao import _biapoiada, _par, _viga

A5 = math.pi * 0.5 ** 2 / 4                                       # cm², ø5
A125 = math.pi * 1.25 ** 2 / 4                                    # cm², ø12,5
D = 50 - 2.5 - 0.5 - 0.625                                        # cm
FCTD = 0.7 * 0.3 * 25 ** (2 / 3) / 1.4 / 10                       # kN/cm²
VC0 = 0.6 * FCTD * 20 * D                                         # kN
BRACO = 0.9 * D * 50 / 1.15                                       # kN por cm²/cm
ASW_MIN = 0.2 * 0.3 * 25 ** (2 / 3) / 10 / 50 * 20                # cm²/cm
LB_BAIXO = 1.25 / 4 * (50 / 1.15) / (2.25 * FCTD)                 # cm (boa aderência)


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


def test_oraculos_a_mao():
    assert D == pytest.approx(46.375)
    assert VC0 == pytest.approx(71.37, abs=0.01)
    assert ASW_MIN == pytest.approx(0.02052, abs=1e-5)
    assert VC0 + ASW_MIN * BRACO == pytest.approx(108.6, abs=0.1)
    assert math.floor(2 * 2 * A5 / ((168 - VC0) / BRACO)) / 2 == 7.0
    assert math.floor(2 * 2 * A5 / ASW_MIN) / 2 == 19.0
    assert math.ceil(8 * 1.25 + 2.5 * 1.25 + 1.25 - 1e-9) == 15


# ------------------------------------------------------------------------------------------------- D-1821
def _biapoiada_70(**kw):
    return dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(70.0, 5.0),)), _par(**kw))


def test_sem_o_criterio_o_vao_todo_com_a_maior_cortante():
    res = _biapoiada_70()
    (tr,) = res.cortante
    assert tr.faixas == ()
    assert tr.estribos.s == 7.0
    (est,) = am.armar_viga(res).estribos
    assert (est.s, est.qtd) == (7.0, math.ceil(480 / 7.0))


def test_estribos_por_trecho_com_a_cortante_de_cada_um():
    res = _biapoiada_70(estribo_trechos=4, estribo_trecho_minimo=1.0)
    (tr,) = res.cortante
    assert tr.estribos.s == 7.0                       # os do vão (relatórios, memorial) seguem os da maior cortante
    # 4 trechos de 1,20 m; os dois do meio iguais se juntam
    assert [(round(a, 3), round(b, 3)) for a, b, _v, _e in tr.faixas] == [(0.1, 1.3), (1.3, 3.7), (3.7, 4.9)]
    assert [v for _a, _b, v, _e in tr.faixas] == pytest.approx([168.0, 84.0, 168.0], rel=1e-6)
    assert [e.s for *_x, e in tr.faixas] == [7.0, 19.0, 7.0]
    # a armadura de cada trecho cobre a exigência dele (nunca abaixo do necessário)
    for _a, _b, v, e in tr.faixas:
        exig = max((v - VC0) / BRACO, ASW_MIN)
        assert e.ramos * e.area_ramo / e.s >= exig - 1e-9
    arm = am.armar_viga(res)
    assert [(e.s, round(e.s0, 3), round(e.s1, 3), e.qtd) for e in arm.estribos] == [
        (7.0, 0.1, 1.3, math.ceil(120 / 7.0)), (19.0, 1.3, 3.7, math.ceil(240 / 19.0)),
        (7.0, 3.7, 4.9, math.ceil(120 / 7.0))]
    assert sum(e.qtd for e in arm.estribos) == 18 + 13 + 18 < math.ceil(480 / 7.0)


def test_numero_de_trechos_pelo_comprimento_minimo():
    # vão de 2,5 m entre faces: no máximo ⌊2,5/1,0⌋ = 2 trechos
    res = dm.dimensionar_viga(_viga([0.0, 2.7]), EsforcoViga("V1", DIGITADO, (_biapoiada(120.0, 2.7),)),
                              _par(estribo_trechos=4, estribo_trecho_minimo=1.0))
    (tr,) = res.cortante
    assert len(tr.faixas) in (0, 2)
    assert all(abs((b - a) - 1.25) < 1e-6 for a, b, _v, _e in tr.faixas)


def test_vao_so_com_a_minima_fica_inteiro():
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(20.0, 5.0),)),
                              _par(estribo_trechos=4, estribo_trecho_minimo=1.0))
    (tr,) = res.cortante
    assert tr.faixas == ()                            # 50 kN < Vsd,mín: um estribo só no vão
    assert len(am.armar_viga(res).estribos) == 1


def test_referencia_do_editor_pela_faixa():
    from estructo.aplicacoes import viga_desenho as vd
    res = _biapoiada_70(estribo_trechos=4, estribo_trecho_minimo=1.0)
    arm = am.armar_viga(res)
    refs = [vd._referencia_estribo(res, e)["por_ramo"] for e in arm.estribos]
    por = [e.por_ramo for *_x, e in res.cortante[0].faixas]
    assert refs == pytest.approx(por)
    assert refs[1] < refs[0]


def test_criterios_no_catalogo():
    from estructo import criterios as cr
    def valor(chave):
        return cr.valor_efetivo(chave, (), "NBR 6118:2023").valor
    assert valor("vigas_estribo_trechos") == 4.0
    assert valor("vigas_estribo_trecho_minimo") == 1.0
    assert valor("vigas_juntar_positivo_cortado") is True


# ------------------------------------------------------------------------------------------------- D-1739
def _curta(juntar: bool):
    """Biapoiada de 3 m, 20/50, q = 90 kN/m: 5 ø12,5 embaixo; o corte das 3 a mais (Md > a capacidade das 2) mais aℓ e
    ℓb passa das duas pontas."""
    res = dm.dimensionar_viga(_viga([0.0, 3.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(90.0, 3.0),)), _par())
    return res, am.armar_viga(res, am.ParametrosArmacao(juntar_positivo_cortado=juntar))


def test_sem_o_criterio_o_cortado_tem_o_tamanho_do_que_vai_aos_apoios():
    _res, arm = _curta(False)
    apoios, cortado = [b for b in arm.barras if b.face == am.INFERIOR]
    assert (apoios.qtd, cortado.qtd) == (2, 3)
    assert (cortado.s0, cortado.s1) == (apoios.s0, apoios.s1)
    assert (cortado.gancho_e, cortado.gancho_d) == (0.0, 0.0)


def test_cortado_que_chega_as_pontas_vai_aos_apoios_com_as_outras():
    res, arm = _curta(True)
    (pos,) = [b for b in arm.barras if b.face == am.INFERIOR]
    assert (pos.qtd, pos.phi) == (5, 12.5)
    assert (pos.s0, pos.s1) == pytest.approx((-0.075, 3.075))                # até o cobrimento das pontas
    assert (pos.gancho_e, pos.gancho_d) == (15, 15)                     # a perna mínima (à mão)
    for a in arm.ancoragens:
        assert a.as_ef == pytest.approx(5 * A125)
        # ℓb,nec = 0,7·ℓb·As,calc/As,ef (9.4.2.5), no mínimo 0,3ℓb, 10φ e 10 cm
        assert a.lb_nec == pytest.approx(max(0.7 * LB_BAIXO * a.as_calc / a.as_ef, 0.3 * LB_BAIXO, 12.5, 10.0),
                                         rel=2e-3)
    assert am.descobertos(arm.barras, res) == []
    assert arm.avisos == []
    assert any("D-1739" in c[1] for c in arm.comprimentos)


def test_cortado_mais_curto_continua_cortado():
    """Biapoiada de 10 m com q = 10 kN/m: o corte termina antes das pontas e fica como estava."""
    res = dm.dimensionar_viga(_viga([0.0, 10.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(10.0, 10.0),)), _par())
    antes = am.armar_viga(res, am.ParametrosArmacao(juntar_positivo_cortado=False))
    agora = am.armar_viga(res, am.ParametrosArmacao(juntar_positivo_cortado=True))
    assert agora.barras == antes.barras
    cortado = next(b for b in agora.barras if b.descricao.endswith("(cortado)"))
    apoios = next(b for b in agora.barras if b.descricao.endswith("(até os apoios)"))
    assert cortado.s0 > apoios.s0 and cortado.s1 < apoios.s1
