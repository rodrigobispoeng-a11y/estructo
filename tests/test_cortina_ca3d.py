"""CA3D (Eng. Rodrigo, 11/12/2026, cartão «Concreto completo, sem solo»): a cortina atirantada completa na Estrutura 3D
do modelo e no IFC (`geometria.cortina_3d`).

Oráculo: o caso C12 (`test_cortina_p6h8._caso_com_lajes`) à mão, pelas convenções do corte típico (P.6h8c) e do
«Ferros em 3D» (oráculo do `test_cortina_p6h8e_3d`), no referencial do edifício:
- linha (0; 0) → (6; 0), solo contido à esquerda (+Y); topo da viga 0,00; viga b = 0,80, h = 0,75; estacas ø 0,60 a
  s = 0,60 (11 estacas, eixos em X = 0,00 … 6,00); H = 8,00: sem cálculo, toco de 1 m (D-458) → pé em −9,00;
- longarinas (linhas a z = 2,00 e 5,00 m, ambas abaixo do arrasamento de 0,75): 0,60 × 0,60 (b = D, h = 0,60, padrão
  do motor), da face externa da 1ª estaca à da última (X de −0,30 a 6,30), face interna 10 cm dentro da estaca
  (Y = −(0,30 − 0,10) = −0,20) e Y de −0,80 a −0,20, Z de −2,30 a −1,70 e de −5,30 a −4,70;
- tirantes: s_t 2,50 → n = ⌈6,00/2,50⌉ = 3 por linha, a 2,00 m do meio vão (1; 3; 5) levados à junta mais perto
  ((k + ½)·0,60: 0,90; 2,70; 5,10, D-780); saem da face da longarina (Y = −0,80) na cota da linha, a 15° abaixo da
  horizontal para +Y; livre 8,00 e bulbo 6,00 (ø 0,15): o bulbo vai de s = 8 a s = 14, eixo no meio em s = 11:
  Y = −0,80 + 11·cos 15° = 9,825 307, Z = −2,00 − 11·sen 15° = −4,846 990 (linha 1); volume π·0,15²/4·6 = 0,106 029 m³;
- cabeça DYWIDAG para A_s = 804 mm²: barra 32 WR, bainha corrugada 4061 ø 49 mm no livre (D-782).
"""
from __future__ import annotations

import math

import pytest

from estructo.geometria import cortina_3d as c3
from estructo.geometria import solidos as so


def _caso(**k):
    from tests.test_cortina_p6h8 import _caso_com_lajes
    proj, ed, c = _caso_com_lajes(**k)
    pav = next(p for p in ed.pavimentos if c in p.cortinas)
    return proj, ed, c, pav


def _por_tipo(solidos, tipo):
    return [p for p in solidos if p.tipo == tipo]


def _meio(p):
    n = len(p.vertices)
    return tuple(sum(v[k] for v in p.vertices) / n for k in range(3))


@pytest.fixture(scope="module")
def sem_calculo():
    _proj, ed, c, pav = _caso()
    return so.solidos_da_cortina(ed, c, pav.id)


def test_longarinas(sem_calculo):
    lg = sorted(_por_tipo(sem_calculo, c3.TIPO_LONGARINA), key=lambda p: -p.z1)
    assert len(lg) == 2
    for p, (z0, z1) in zip(lg, ((-2.30, -1.70), (-5.30, -4.70))):
        x0, y0, _a, x1, y1, _b = p.caixa
        assert (x0, y0, x1, y1) == pytest.approx((-0.30, -0.80, 6.30, -0.20))
        assert (p.z0, p.z1) == pytest.approx((z0, z1))
        assert p.elemento_id == "CE1"


def test_tirantes_nas_juntas_com_bulbo_inclinado(sem_calculo):
    bulbos = _por_tipo(sem_calculo, c3.TIPO_BULBO)
    assert len(bulbos) == 6
    linha1 = sorted((_meio(p) for p in bulbos if p.id.split(":")[-2].startswith("T1.")), key=lambda m: m[0])
    for m, x in zip(linha1, (0.90, 2.70, 5.10)):
        assert m == pytest.approx((x, -0.80 + 11 * math.cos(math.radians(15)), -2.00 - 11 * math.sin(math.radians(15))),
                                  abs=1e-6)
    assert all(p.volume == pytest.approx(math.pi * 0.15 ** 2 / 4 * 6.0) for p in bulbos)
    assert all(p.opacidade < 1.0 for p in bulbos)
    assert len(_por_tipo(sem_calculo, c3.TIPO_TIRANTE)) == 6
    # cada tirante com a cabeça inteira (cunha, placa, porca e tubo de proteção)
    assert len(_por_tipo(sem_calculo, c3.TIPO_CABECA)) == 6 * 4


def test_barra_vai_da_porca_ao_fim_do_bulbo(sem_calculo):
    """A barra 32 WR começa além da porca, em s = −0,291 251 (oráculo do P.6h8e), e acaba no fim do bulbo, s = 14:
    o eixo no meio, s = 6,854 374 6."""
    barra = next(p for p in sem_calculo if p.tipo == c3.TIPO_TIRANTE and ":T1.1:" in p.id)
    s = (-0.291251 + 14.0) / 2.0
    assert _meio(barra) == pytest.approx((0.90, -0.80 + s * math.cos(math.radians(15)),
                                          -2.00 - s * math.sin(math.radians(15))), abs=1e-5)
    assert barra.volume == pytest.approx(math.pi * 0.032 ** 2 / 4 * (14.0 + 0.291251), rel=1e-5)


def test_perfuracao_e_bainha_so_no_livre(sem_calculo):
    """CA3D.4: do fundo da longarina (s = 0,60/cos 15° = 0,621 166) ao início do bulbo (s = 8): perfuração ø 0,15 e
    bainha ø 0,049, translúcidas."""
    comp = 8.0 - 0.60 / math.cos(math.radians(15))
    perf = _por_tipo(sem_calculo, c3.TIPO_PERFURACAO)
    bain = _por_tipo(sem_calculo, c3.TIPO_BAINHA)
    assert len(perf) == len(bain) == 6
    assert perf[0].volume == pytest.approx(math.pi * 0.15 ** 2 / 4 * comp)
    assert bain[0].volume == pytest.approx(math.pi * 0.049 ** 2 / 4 * comp)
    assert all(p.opacidade < 1.0 for p in perf + bain)


def test_sem_calculo_estaca_com_toco(sem_calculo):
    assert {round(p.z0, 6) for p in _por_tipo(sem_calculo, "Estaca")} == {-9.0}


def _detalhar(ed, proj, recusar: bool):
    from estructo.aplicacoes import detalhar as dtl
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.modelo import comandos as cm
    with pytest.MonkeyPatch.context() as mp:
        if not recusar:
            mp.setattr(imp, "recusa_cortina", lambda res: None)
        cm.aplicar(ed, dtl.detalhar(proj, ed, ("cortinas",)).diferenca)


@pytest.mark.parametrize("recusar", [False, True])
def test_estaca_ate_o_pe_calculado(recusar):
    """CA3D.2: detalhada, a estaca vai ao pé do dimensionamento (`cota_pe` do trecho), também na cortina recusada
    («IMPOSSÍVEL DIMENSIONAR», ID.2): o C12 recusa pelo arrancamento da linha 2."""
    from estructo.fundacoes.cortinas import dimensionamento as dc
    proj, ed, c, pav = _caso()
    pe = dc.dimensionar_cortina(ed, c, proj).trechos[0].cota_pe
    assert pe < -9.0
    _detalhar(ed, proj, recusar)
    estacas = _por_tipo(so.solidos_da_cortina(ed, c, pav.id), "Estaca")
    assert len(estacas) == 11 and {round(p.z0, 9) for p in estacas} == {round(pe, 9)}


def test_detalhe_de_outra_geometria_volta_ao_toco():
    proj, ed, c, pav = _caso()
    _detalhar(ed, proj, False)
    c.altura_escavacao = 7.0                    # mudou depois do detalhe: o pé gravado não vale mais
    estacas = _por_tipo(so.solidos_da_cortina(ed, c, pav.id), "Estaca")
    assert {round(p.z0, 6) for p in estacas} == {-8.0}


def test_lado_contido_direito_espelha():
    _proj, ed, c, pav = _caso(lado_contido="Direito")
    s = so.solidos_da_cortina(ed, c, pav.id)
    lg = _por_tipo(s, c3.TIPO_LONGARINA)[0]
    assert (lg.caixa[1], lg.caixa[4]) == pytest.approx((0.20, 0.80))
    m = _meio(next(p for p in s if p.tipo == c3.TIPO_BULBO and ":T1.1:" in p.id))
    assert m[1] == pytest.approx(0.80 - 11 * math.cos(math.radians(15)), abs=1e-6)


def test_sem_tirantes_so_viga_e_estacas():
    _proj, ed, c, pav = _caso()
    c.linhas_tirante = []
    assert {p.tipo for p in so.solidos_da_cortina(ed, c, pav.id)} == {"Cortina", "Estaca"}


def test_ifc_da_cortina_atirantada(tmp_path):
    import ifcopenshell
    import ifcopenshell.geom

    from estructo.bim import exportar_ifc as ei
    proj, ed, _c, _pav = _caso()
    ei.exportar_edificio(ed, tmp_path / "c.ifc", proj)
    f = ifcopenshell.open(str(tmp_path / "c.ifc"))
    assert len(f.by_type("IfcTendon")) == 6 and len(f.by_type("IfcTendonAnchor")) == 24
    assert all(t.PredefinedType == "BAR" for t in f.by_type("IfcTendon"))
    assert sorted(b.Name for b in f.by_type("IfcBeam")) == ["CE1 L1", "CE1 L2"]
    # o tirante vai como é (malha), não a caixa da silhueta extrudada
    t = next(x for x in f.by_type("IfcTendon") if x.Name == "CE1 T1.1 barra")
    item = t.Representation.Representations[0].Items[0]
    assert item.is_a("IfcTriangulatedFaceSet")
    forma = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), t)
    assert len(forma.geometry.verts) > 0
    mats = {r.RelatingMaterial.Name for r in f.by_type("IfcRelAssociatesMaterial")
            if any(o.is_a("IfcTendon") for o in r.RelatedObjects)}
    assert mats == {"Aço do tirante"}


def test_corte_do_edificio_sem_tirantes():
    from types import SimpleNamespace

    from estructo.desenho import cortes_edificio as ce
    _proj, ed, _c, _pav = _caso()
    g = ce.geometria(ed, SimpleNamespace(a=(3.0, -2.0), b=(3.0, 15.0), profundidade=0.0), interromper=False)
    tipos = {r.tipo for r in g.cortados + g.vistos}
    assert "Longarina" in tipos and not tipos & set(c3.TIPOS_TIRANTE)


def test_cobrimento_junto_da_espiral_a_mao():
    """D-782 (hipótese, aguarda o Eng. Rodrigo): estaca c_e = 4,5 cm, espiral ø8; estribo até ø10; envolventes
    1,15·ø (D-150): c ≥ 0,10 − 0,045 − 0,004 − 0,005 + (9,2 + 11,5)/2000 = 0,056 35 → 6 cm."""
    from estructo.fundacoes.cortinas import longarina as lg
    assert lg.cobrimento_junto_da_espiral({"cobrimento": 0.045, "espiral": {"diameter": 8.0}}) == pytest.approx(0.06)
    assert lg.cobrimento_junto_da_espiral(None) == 0.0
