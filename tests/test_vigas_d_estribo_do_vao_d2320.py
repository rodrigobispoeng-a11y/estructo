"""D-2320 (15/12/2026, RELGER e ESTRIB.LST do TQS V26 da obra-padrão): no arranjo que dá a altura útil (D-2311/D-2317)
o CAD/Vigas usa a bitola do estribo do PRÓPRIO vão (a «Bit» do cisalhamento), não uma bitola fixa. Transição, V5,
vão 2 com estribos ø8: positivo 4 ø25 «CG= 7.5»; negativo à esquerda 3 ø25 «CG= 6.7»; à direita 4 ø20 «CG= 5.8». No
vão 1 (ø5) o mesmo 3 ø25 do P7 dá «CG= 6.4». Com a «Bit» de cada vão, 287 de 287 CGs das quatro plantas batem
(`tools/bench/cg_arranjo_relger.py --estribo-do-vao`); com ø5 fixo, 284.

Oráculos à mão (cobrimento 3,0 cm, brita 19 mm, 18.3.2.2: ah,mín = máx(2; φ; 1,2·1,9 = 2,28), av,mín = máx(2; φ;
0,95); abertura do vibrador de 4,0 cm só no negativo; bw = 20):
- φt 8: largura interna 20 − 2·(3,0 + 0,8) = 12,4 cm.
  4 ø25 no positivo: 3·2,5 + 2·2,5 = 12,5 > 12,4 → 2 por camada, camadas a 3,8 + 1,25 = 5,05 e 5,05 + 2,5 + 2,5 =
  10,05 → CG = 7,55 (TQS 7,5); com φt 5 (13,0 cm) cabem 3: 3 + 1, CG = (3·4,75 + 9,75)/4 = 6,0.
  3 ø25 no negativo: 2·2,5 + 0·2,5 + 4,0 ≤ 12,4 e 3·2,5 + 1·2,5 + 4,0 = 14,0 > 12,4 → 2 + 1, CG = (2·5,05 + 10,05)/3 =
  6,72 (TQS 6,7).
  4 ø20 no negativo: 3·2,0 + 1·2,28 + 4,0 = 12,28 ≤ 12,4 → 3 + 1, camadas a 3,8 + 1,0 = 4,8 e 4,8 + 2,0 + 2,0 = 8,8,
  CG = (3·4,8 + 8,8)/4 = 5,8 (TQS 5,8)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

BITOLAS = (8.0, 10.0, 12.5, 16.0, 20.0, 25.0)


@pytest.mark.parametrize("n, phi, phi_t, vib, cg", [(4, 25.0, 8.0, 0.0, 7.55), (4, 25.0, 5.0, 0.0, 6.0),
                                                    (3, 25.0, 8.0, 4.0, (2 * 5.05 + 10.05) / 3),
                                                    (3, 25.0, 5.0, 4.0, (2 * 4.75 + 9.75) / 3),
                                                    (4, 20.0, 8.0, 4.0, 5.8)])
def test_cg_com_a_bitola_do_estribo(n, phi, phi_t, vib, cg):
    assert dm.cg_camadas(n, phi, 20.0, 3.0, phi_t, 19.0, vib, True) == pytest.approx(cg)


def _entrada():
    ap = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.9, 5.1))
    return VigaEntrada("V1", "V1", 0.20, 0.60, 5.0, ap, (VaoViga(1, 0.1, 4.9, ap[0], ap[1]),))


def _res(do_vao: bool):
    """Viga biapoiada 20 × 60, Md = 340 kN·m no meio e V = 290 kN nas pontas (estribo ø8 com s,mín de 8 cm: ø6,3 pediria
    s < 8 cm, como o vão 2 da V5 da Transição)."""
    xs = (0.0, 0.1, 2.5, 4.9, 5.0)
    ms = (0.0, 0.0, 340.0, 0.0, 0.0)
    vs = (290.0, 290.0, 0.0, -290.0, -290.0)
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, vs),))
    par = replace(dm.ParametrosViga(fck=30.0, cobrimento=0.03), bitolas_d=BITOLAS, max_barras_d=4, vibrador_d=4.0,
                  camada_uma_barra_d=True, s_minimo_estribo=0.08, estribo_do_vao_d=do_vao)
    return dm.dimensionar_viga(_entrada(), esf, par)


def test_vao_com_estribo_8_usa_o_cg_dele():
    com, sem = _res(True), _res(False)
    assert com.cortante[0].estribos.phi == 8.0
    vao_com = next(s for s in com.flexao if s.rotulo == "Vão 1").resultado
    vao_sem = next(s for s in sem.flexao if s.rotulo == "Vão 1").resultado
    # 4 ø25 nos dois casos; d = 60 − 7,55 com o ø8 do vão, 60 − 6,0 com o ø5 dos critérios
    assert vao_com.d == pytest.approx(60.0 - 7.55)
    assert vao_sem.d == pytest.approx(60.0 - 6.0)
    assert vao_com.as_adotada > vao_sem.as_adotada


def test_secao_sobre_o_apoio_fica_com_o_maior_dos_vizinhos():
    ent = _entrada()
    v = ent.vaos[0]
    assert dm._phi_estribo_da_secao(ent, 2.5, None, {1: 8.0}) == 8.0
    assert dm._phi_estribo_da_secao(ent, v.s1, None, {1: 6.3}) == 6.3
    assert dm._phi_estribo_da_secao(ent, 2.5, None, {}) is None


def _res_s(s_min_d: float):
    """D-2321: a mesma viga com o espaçamento mínimo dos critérios de 7 cm (o do detalhamento, D-1731). Com V = 290 kN,
    ø6,3 sai com s entre 7 e 8 cm (o vão 2 da V5 da Transição pede Asw = 9,3 cm²/m: 2·0,312/9,3 = 6,7 cm; aqui conta a
    mesma ordem de grandeza): o detalhamento fica com ø6,3; a altura útil, com o espaçamento mínimo de 8 cm do TQS,
    usa ø8 (o TQS recusa ø6,3 c/7,8 e aceita ø8 c/10,9 no ESTRIB.LST)."""
    xs = (0.0, 0.1, 2.5, 4.9, 5.0)
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, xs, (0.0, 0.0, 340.0, 0.0, 0.0),
                                                    (290.0, 290.0, 0.0, -290.0, -290.0)),))
    par = replace(dm.ParametrosViga(fck=30.0, cobrimento=0.03), bitolas_d=BITOLAS, max_barras_d=4, vibrador_d=4.0,
                  camada_uma_barra_d=True, s_minimo_estribo=0.07, estribo_do_vao_d=True, s_minimo_estribo_d=s_min_d)
    return dm.dimensionar_viga(_entrada(), esf, par)


def test_espacamento_do_tqs_so_na_altura_util():
    r7, r8 = _res_s(0.0), _res_s(0.08)
    est = r7.cortante[0].estribos
    assert est.phi == 6.3 and 7.0 <= est.s < 8.0                     # o desenho: ø6,3 (D-1731, 7 cm)
    assert r8.cortante[0].estribos.phi == 6.3                        # o desenho não muda com a D-2321
    d7 = next(s for s in r7.flexao if s.rotulo == "Vão 1").resultado.d
    d8 = next(s for s in r8.flexao if s.rotulo == "Vão 1").resultado.d
    # ø6,3: interna 20 − 2·3,63 = 12,74 ≥ 3·2,5 + 2·2,5 = 12,5, cabem 3 → 3 + 1, camadas a 3,63 + 1,25 = 4,88 e
    # 4,88 + 2,5 + 2,5 = 9,88: CG = (3·4,88 + 9,88)/4 = 6,13;
    # ø8: 2 + 2, CG 7,55
    assert d7 == pytest.approx(60.0 - (3 * 4.88 + 9.88) / 4)
    assert d8 == pytest.approx(60.0 - 7.55)
