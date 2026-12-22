"""CAL.10 (calibração do detalhamento contra o TQS, 11/12/2026): ponta das barras de baixo nos apoios internos onde
nenhuma barra atravessa o apoio.

Achado nas OBRA-2 e OBRA-3: o TQS leva toda barra de baixo ~30φ além da face nos apoios internos (V118 da OBRA-3 R02 no
P21: as 4 ø10 do balanço e as 2 ø10 do vão se sobrepõem 34,5 cm). O Estructo levava 10φ (18.3.2.4 c). A NBR 6118
(18.3.2.4.1, último parágrafo, com a Emenda 1:2026) só aceita os 10φ sem qualquer possibilidade de momento positivo no
apoio (vento, recalques); senão, barras contínuas ou emendadas sobre o apoio. D-2001, critério
`vigas_positivo_apoio_interno`: 10φ, emenda pela norma (sobre pilar ou com Md > 0 da decalada) ou 30φ (TQS).

Oráculos à mão: os da CAL.8 (test_emenda_positivos_cal8_d1829), mesma viga (fck 25, CA-50, c = 2,5 cm, 20/50, pilares
de 20 cm nos centros 0; 6,5; 13 m, q = 12 kN/m → 2 ø12,5 por vão), agora sem juntar os positivos (D-1828 desligado):
- 10φ: ponta do vão 1 em 6,40 + 0,125 = 6,525 m e do vão 2 em 6,60 − 0,125 = 6,475 m;
- emenda, só gravidade: ℓ0t = ℓ0t,mín = máx(0,3·2·47,08; 15φ; 20) = 28,25 → 30 cm, centrado no eixo 6,50: 6,65 e 6,35;
- emenda com M = +22 kN·m (vento): ℓb,nec = 47,08·22/47,61 = 21,76 cm; ℓ0t = 43,5 → 45 cm: 6,725 e 6,275;
- 30φ: 6,40 + 0,375 = 6,775 e 6,60 − 0,375 = 6,225 m (sobreposição 55 cm = 60φ − 20 cm).
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import VIGA as TIPO_VIGA
from estructo.vigas.entrada import ApoioViga, VaoViga
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

from test_vigas_v6_armacao import PASSO, _dois_vaos, _par, _viga

L = 6.5


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


def _constante(m: float) -> DiagramaViga:
    xs = tuple(i * PASSO for i in range(int(round(2 * L / PASSO)) + 1))
    return DiagramaViga("ELU2", ELU, xs, tuple(m for _ in xs), tuple(0.0 for _ in xs))


def _sobre_viga(viga):
    """A mesma viga com o apoio do meio numa viga."""
    a1, a2, a3 = viga.apoios
    a2 = ApoioViga(a2.nome, TIPO_VIGA, a2.s0, a2.s1)
    vaos = (VaoViga(1, a1.s1, a2.s0, a1, a2), VaoViga(2, a2.s1, a3.s0, a2, a3))
    return replace(viga, apoios=(a1, a2, a3), vaos=vaos)


def _armar(modo: str, diagramas=(), viga=None):
    viga = viga or _viga([0.0, L, 2 * L])
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_dois_vaos(12.0, L),) + tuple(diagramas)), _par())
    return res, am.armar_viga(res, am.ParametrosArmacao(positivo_apoio_interno=modo))


def _pontas(arm):
    p1, p2 = sorted((b for b in arm.barras if b.face == am.INFERIOR and b.papel == am.PRINCIPAL), key=lambda b: b.s0)
    assert (p1.qtd, p1.phi, p2.qtd, p2.phi) == (2, 12.5, 2, 12.5)
    assert p1.s0 == pytest.approx(-0.075) and p2.s1 == pytest.approx(13.075)     # as pontas extremas não mudam
    return p1.s1, p2.s0


def test_padrao_dos_calculos_avulsos_e_10phi():
    assert am.ParametrosArmacao().positivo_apoio_interno == am.POSITIVO_10PHI
    _res, arm = _armar(am.POSITIVO_10PHI)
    assert _pontas(arm) == pytest.approx((6.525, 6.475))
    assert not any("D-2001" in c[2] for c in arm.comprimentos)


def test_emenda_sobre_pilar_so_gravidade_com_o_minimo():
    res, arm = _armar(am.POSITIVO_EMENDA)
    assert _pontas(arm) == pytest.approx((6.65, 6.35))
    assert sum("D-2001" in c[2] and "ℓ0t = 30 cm" in c[2] for c in arm.comprimentos) == 2
    assert [x for x in am.descobertos(arm.barras, res) if x[0] == am.INFERIOR] == []


def test_emenda_com_positivo_no_apoio_pelo_lb_nec():
    res, arm = _armar(am.POSITIVO_EMENDA, (_constante(22.0),))
    assert _pontas(arm) == pytest.approx((6.725, 6.275))
    assert any("D-2001" in c[2] and "ℓ0t = 45 cm" in c[2] for c in arm.comprimentos)
    assert [x for x in am.descobertos(arm.barras, res) if x[0] == am.INFERIOR] == []


def test_trinta_phi_como_o_tqs():
    _res, arm = _armar(am.POSITIVO_30PHI)
    assert _pontas(arm) == pytest.approx((6.775, 6.225))


def test_sobre_viga_sem_positivo_fica_10phi_e_com_positivo_emenda():
    viga = _sobre_viga(_viga([0.0, L, 2 * L]))
    _res, arm = _armar(am.POSITIVO_EMENDA, viga=viga)
    assert _pontas(arm) == pytest.approx((6.525, 6.475))
    _res, arm = _armar(am.POSITIVO_EMENDA, (_constante(22.0),), viga=viga)
    assert _pontas(arm) == pytest.approx((6.725, 6.275))


def _b(qtd, s0, s1, papel=am.PRINCIPAL, desc="positivo do vão 1 (até os apoios)", phi=12.5):
    return am.BarraViga(am.INFERIOR, qtd, phi, s0, s1, 0.0, 0.0, desc, 9.0, papel)


def _helper(barras, modo=am.POSITIVO_EMENDA, l0=0.30):
    viga = _viga([0.0, L, 2 * L])
    barras, comp, av = list(barras), [], []
    am._pontas_positivos_apoios(barras, viga.apoios, -0.075, 13.075, modo, lambda phi, mrd, qtd, ap: (l0, 0.0),
                                lambda ap: 0.0, comp, av)
    return barras, comp, av


def test_barra_corrida_pelo_apoio_dispensa_a_emenda():
    """CAL.7/CAL.9: com 2 ø12,5 corridas de ponta a ponta, as 2 que sobram no vão 1 ficam a 10φ."""
    corrida = _b(2, -0.075, 13.075)
    sobra = _b(2, -0.075, 6.525)
    barras, comp, _ = _helper([corrida, sobra])
    assert barras == [corrida, sobra] and comp == []


def test_so_porta_estribos_nao_emendam_e_cortado_nao_estica():
    p1 = _b(2, -0.075, 6.48, am.PORTA, "porta-estribos (sem positivo)", 8.0)
    p2 = _b(2, 6.52, 13.075, am.PORTA, "porta-estribos (sem positivo)", 8.0)
    barras, comp, _ = _helper([p1, p2])
    assert barras == [p1, p2] and comp == []
    # positivo de um lado, porta-estribo do outro: os dois emendam (eixo 6,50 ± 0,15)
    pos = _b(2, -0.075, 6.525)
    cortado = _b(2, 3.0, 6.525, desc="positivo do vão 1 (cortado)")
    barras, _, _ = _helper([pos, cortado, p2])
    assert [(b.s0, b.s1) for b in barras] == [(-0.075, 6.65), (3.0, 6.525), (6.35, 13.075)]


def test_nunca_passa_de_12_m():
    longa = am.BarraViga(am.INFERIOR, 2, 12.5, 0.6, 6.525, 0.0, 0.0, "positivo do vão 1 (até os apoios)", 9.0,
                         am.PRINCIPAL)
    viga = _viga([0.0, L, 2 * L])
    dir_ = _b(2, 6.475, 13.075)
    barras, comp, av = [longa, dir_], [], []
    # um ℓ0t fictício de 12 m faria a barra da direita passar de 12 m: ela fica, com aviso
    am._pontas_positivos_apoios(barras, viga.apoios, -0.075, 13.075, am.POSITIVO_EMENDA,
                                lambda phi, mrd, qtd, ap: (12.0, 0.0), lambda ap: 0.0, comp, av)
    assert barras[1] == dir_ and any("D-2001" in a for a in av)


def test_criterio_no_catalogo_e_no_processamento():
    from estructo import criterios as cr
    valor = cr.valor_efetivo("vigas_positivo_apoio_interno", (), "NBR 6118:2023").valor
    assert valor in (am.POSITIVO_10PHI, am.POSITIVO_EMENDA, am.POSITIVO_30PHI)
    import inspect
    from estructo.vigas import processamento as vpr
    assert "positivo_apoio_interno=str(v(\"vigas_positivo_apoio_interno\"))" in inspect.getsource(vpr)
