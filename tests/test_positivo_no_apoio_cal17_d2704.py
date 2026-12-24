"""CAL.17 (D-2704, 24/12/2026): positivos contínuos sobre o apoio interno com momento positivo.

Achado (P.15d3a): na V5 do edifício dos extremos o pilar que nasce na viga é apoio elástico, o maior momento positivo cai
nele e as barras cortadas dos dois vãos paravam 10φ além da face, com 25 cm em comum. No TQS (`DIAG_ANCPOS` do VIGAS.REP),
onde o momento é positivo no apoio a As do vão chega inteira às duas faces.

Oráculos à mão (fck 25, CA-50, c = 2,5 cm, 20/50, estribo ø5, pilares de 20 cm; ℓb ø12,5 = 47,08 cm, 9.4.2.4):
- carga de viga biapoiada no comprimento todo, com o apoio do meio no pico: L = 10 m, q = 6 kN/m → Md = 6·10²/8 = 75 kN·m
  → 4 ø12,5 por vão (teste V.6a). As duas que vão aos apoios e as duas cortadas passam numa barra só cada;
- L = 13 m e Md = 20 kN·m → 2 ø12,5 por vão, 13,15 m não cabem em 12 m: emenda. A mínima governa: As,mín = 0,15 %·20·50 =
  1,5 cm² > As do momento (20/47,61 de 2,454 cm² = 1,03); ρ = 1,5/2,454 = 0,611; ℓ0t = 2·47,08·0,611 = 57,5 → 60 cm:
  pontas em 6,50 ± 0,30 m;
- bitolas diferentes nos dois vãos: emenda com ℓ0t = 2·ℓb·ρ;
- 4 barras de 10 kN·m à esquerda e 2 à direita, decalada 40 kN·m até o eixo (5 m) e reta a 0 em 10 m: duas correm (20 kN·m,
  que bastam a partir de 7,5 m) e as outras duas vão a 7,5 m + ℓb.
"""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from test_vigas_v6_armacao import A1, _biapoiada, _dois_vaos, _lb, _mrd, _par, _viga


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


def _armar(diagrama, centros, ligado=True, viga=None, **k):
    res = dm.dimensionar_viga(viga or _viga(centros), EsforcoViga("V1", DIGITADO, (diagrama,)), _par())
    return res, am.armar_viga(res, am.ParametrosArmacao(positivo_continuo_no_apoio=ligado, **k))


def _positivos(arm):
    return sorted((b for b in arm.barras if b.face == am.INFERIOR and b.papel == am.PRINCIPAL), key=lambda b: (b.s0, b.s1))


def test_pico_no_apoio_as_barras_dos_dois_vaos_viram_uma_so():
    _res, antes = _armar(_biapoiada(6.0, 10.0), [0.0, 5.0, 10.0], ligado=False)
    assert [(b.qtd, b.s1) for b in _positivos(antes) if b.s0 < 4.0] == [(2, pytest.approx(5.025))] * 2       # o defeito
    res, arm = _armar(_biapoiada(6.0, 10.0), [0.0, 5.0, 10.0])
    corrida, cortada = _positivos(arm)
    assert (corrida.qtd, cortada.qtd) == (2, 2)
    assert (corrida.s0, corrida.s1) == pytest.approx((-0.075, 10.075))
    # cortada: simétrica, do ponto onde 2 barras bastam (M(x + aℓ) = MRd/2, d = 46,375) até o simétrico, mais ℓb
    x = 5.0 - math.sqrt(25.0 - 2 * (_mrd(4, 46.375) / 2) / 6.0)
    a_l = res.cortante[0].a_l
    assert cortada.s0 == pytest.approx(x - a_l - _lb(12.5, True) / 100, abs=0.02)
    assert cortada.s0 + cortada.s1 == pytest.approx(10.0, abs=1e-3)
    assert am.massa_kg(arm) < am.massa_kg(antes)                       # sem os dois pedaços sobrepostos


def test_acima_de_12_m_emenda_pela_armadura_minima():
    _res, arm = _armar(_biapoiada(8 * 20.0 / 13.0 ** 2, 13.0), [0.0, 6.5, 13.0])
    e, d = _positivos(arm)
    assert (e.qtd, e.phi, d.qtd, d.phi) == (2, 12.5, 2, 12.5)
    rho = 1.5 / (2 * A1)
    assert 2 * _lb(12.5, True) * rho == pytest.approx(57.5, abs=0.1)
    assert (e.s1, d.s0) == pytest.approx((6.80, 6.20))


def test_bitolas_diferentes_emendam_sobre_o_eixo():
    impostas = (("Vão 1", 12.5), ("Vão 2", 10.0))
    _res, arm = _armar(_biapoiada(6.0, 10.0), [0.0, 5.0, 10.0], bitolas_impostas=impostas)
    esq = [b for b in _positivos(arm) if b.phi == 12.5]
    dir_ = [b for b in _positivos(arm) if b.phi == 10.0]
    assert sum(b.qtd for b in esq) == 4
    # à esquerda ρ = 75/MRd(4 ø12,5) no mínimo; ℓ0t = 2·ℓb·ρ de 5 em 5 cm para cima, no máximo 2·ℓb
    piso = 2 * _lb(12.5, True) * 75.0 / _mrd(4, 46.375)
    teto = 5 * math.ceil(2 * _lb(12.5, True) / 5)
    for b in esq:
        assert piso <= 200 * (b.s1 - 5.0) <= teto + 1e-6
    for b in dir_:
        assert piso <= 200 * (5.0 - b.s0) <= teto + 1e-6


def test_sobra_de_um_lado_vai_ate_onde_as_outras_bastam():
    viga = _viga([0.0, 5.0, 10.0])
    xs = tuple(i / 100 for i in range(1001))
    ms = tuple(40.0 if x <= 5.0 else 8.0 * (10.0 - x) for x in xs)
    serie = SimpleNamespace(x=xs, m_max=ms)
    res = SimpleNamespace(envoltoria=serie, decalada=serie)

    def barra(qtd, s0, s1):
        return am.BarraViga(am.INFERIOR, qtd, 12.5, s0, s1, 0.0, 0.0, "positivo", 10.0, am.PRINCIPAL)
    barras, comp, av = [barra(4, -0.075, 5.025), barra(2, 4.975, 10.075)], [], []
    am._positivos_sobre_o_apoio(barras, res, viga, -0.075, 10.075, lambda f: 0.47, lambda ap: (1.5, 0.0), comp, av)
    assert [(b.qtd, b.s0) for b in barras] == [(2, -0.075), (2, -0.075)] and av == []
    assert barras[0].s1 == pytest.approx(10.075)
    assert barras[1].s1 == pytest.approx(7.5 + 0.47, abs=0.011)


def _serie(L, m):
    xs = tuple(i / 100 for i in range(int(round(L * 100)) + 1))
    serie = SimpleNamespace(x=xs, m_max=tuple(m(x) for x in xs))
    return SimpleNamespace(envoltoria=serie, decalada=serie)


def _barra(qtd, phi, s0, s1, mrd):
    return am.BarraViga(am.INFERIOR, qtd, phi, s0, s1, 0.0, 0.0, "positivo", mrd, am.PRINCIPAL)


@pytest.mark.parametrize("espelho", [False, True])
def test_barra_no_limite_de_12_m_a_emenda_anda_para_o_lado_dela(espelho):
    """Apoio em 11,50 m; a barra longa tem 11,60 m e só pode crescer 0,40 m. ℓb = 1,00 m, ρ = 1 → ℓ0t = 2,00 m: a longa
    iria a 12,50 m, mas para em 11,925 (12 m); a curta passa a começar em 11,925 − 2,00 = 9,925 m."""
    viga = _viga([0.0, 11.5, 23.0])
    longa, curta = _barra(2, 12.5, -0.075, 11.525, 20.0), _barra(2, 10.0, 11.475, 15.0, 20.0)
    if espelho:
        longa, curta = _barra(2, 12.5, 11.475, 23.075, 20.0), _barra(2, 10.0, 8.0, 11.525, 20.0)
    barras, comp, av = [longa, curta], [], []
    am._positivos_sobre_o_apoio(barras, _serie(23.0, lambda x: 40.0 if 11.0 < x < 12.0 else 5.0), viga, -0.075, 23.075,
                                lambda f: 1.0, lambda ap: (1.5, 0.0), comp, av)
    assert av == [] and barras[0].comprimento <= 1200
    pontas = (barras[1].s0, barras[0].s1) if not espelho else (barras[0].s0, barras[1].s1)
    assert pontas == pytest.approx((9.925, 11.925) if not espelho else (11.075, 13.075))


def test_as_duas_barras_no_limite_de_12_m_ficam_com_aviso():
    viga = _viga([0.0, 11.9, 23.8])
    barras = [_barra(2, 12.5, -0.075, 11.925, 20.0), _barra(2, 10.0, 11.875, 23.875, 20.0)]
    antes, av = list(barras), []
    am._positivos_sobre_o_apoio(barras, _serie(23.8, lambda x: 40.0), viga, -0.075, 23.875, lambda f: 1.0,
                                lambda ap: (1.5, 0.0), [], av)
    assert barras == antes and av and all("D-2704" in a for a in av)


def test_falta_junto_da_face_a_barra_do_vizinho_cobre():
    """O vão 1 resiste 20 kN·m e a decalada pede 24 de 4,60 m até o apoio: a barra do vão 2 tem de estar ancorada em
    4,60 m → começa em 4,60 − 0,47 = 4,13 m (só a emenda daria 5,00 − 0,475 = 4,525)."""
    viga = _viga([0.0, 5.0, 10.0])
    barras = [_barra(2, 12.5, -0.075, 5.025, 10.0), _barra(3, 10.0, 4.975, 10.075, 10.0)]
    am._positivos_sobre_o_apoio(barras, _serie(10.0, lambda x: 24.0 if 4.595 < x < 5.0 else 19.0), viga, -0.075, 10.075,
                                lambda f: 0.47, lambda ap: (1.5, 0.0), [], [])
    assert barras[1].s0 == pytest.approx(4.13, abs=1e-6)


def test_sem_momento_positivo_no_apoio_nada_muda():
    diagrama = _dois_vaos(24.0, 5.0)
    _r, antes = _armar(diagrama, [0.0, 5.0, 10.0], ligado=False)
    _r, depois = _armar(diagrama, [0.0, 5.0, 10.0])
    assert antes.barras == depois.barras


def test_raiz_de_balanco_fica_com_o_reforco_do_balanco():
    viga = _viga([0.0, 5.0], balanco_dir=2.0)
    xs = tuple(i / 100 for i in range(701))
    serie = SimpleNamespace(x=xs, m_max=tuple(20.0 for _ in xs))
    b = am.BarraViga(am.INFERIOR, 2, 12.5, -0.075, 5.025, 0.0, 0.0, "positivo", 10.0, am.PRINCIPAL)
    barras = [b]
    am._positivos_sobre_o_apoio(barras, SimpleNamespace(envoltoria=serie, decalada=serie), viga, -0.075, 6.975,
                                lambda f: 0.47, lambda ap: (1.5, 0.0), [], [])
    assert barras == [b]


def test_largura_diferente_nao_vira_barra_so():
    viga = _viga([0.0, 5.0, 10.0])
    viga = replace(viga, secoes=((0.0, 0.20, 0.50), (5.0, 0.30, 0.50)))
    xs = tuple(i / 100 for i in range(1001))
    serie = SimpleNamespace(x=xs, m_max=tuple(20.0 for _ in xs))
    e = am.BarraViga(am.INFERIOR, 2, 12.5, -0.075, 5.025, 0.0, 0.0, "positivo", 10.0, am.PRINCIPAL)
    d = replace(e, s0=4.975, s1=10.075)
    barras = [e, d]
    am._positivos_sobre_o_apoio(barras, SimpleNamespace(envoltoria=serie, decalada=serie), viga, -0.075, 10.075,
                                lambda f: 0.47, lambda ap: (1.5, 0.0), [], [])
    # ρ = 1: ℓ0t = 2·47 = 94 → 95 cm centrados em 5,00
    assert (barras[0].s1, barras[1].s0) == pytest.approx((5.475, 4.525))


def test_criterio_ligado_no_processamento_e_desligado_nos_avulsos():
    from estructo import criterios as cr
    assert cr.valor_efetivo("vigas_positivo_continuo_no_apoio", (), "NBR 6118:2023").valor is True
    assert am.ParametrosArmacao().positivo_continuo_no_apoio is False


def _momento(b_, h_, d_, as_cm2, fcd, fyd=500e3 / 1.15):
    """MRd à mão de seção retangular com armadura simples (17.2.2; bloco 0,85·fcd·0,8x), em kN·m."""
    f_ = as_cm2 * 1e-4 * fyd
    return f_ * (d_ - f_ / (0.85 * fcd * b_) / 2)


def _ancorada(b, x, lb_m):
    """Área (cm²) da barra em x pela distância à ponta reta mais perto / ℓb (9.4.2.5); gancho = ancorada."""
    pontas = ([] if b.gancho_e else [x - b.s0]) + ([] if b.gancho_d else [b.s1 - x])
    return b.qtd * math.pi * (b.phi / 10) ** 2 / 4 * max(0.0, min([1.0] + [p / lb_m for p in pontas]))


def _elastica(vaos, k, alvo):
    """Momentos (n, 10 cm) da viga 30x50 (fck 30) de carga uniforme com apoios internos de mola k (kN/m), na escala que dá
    `alvo` kN·m no máximo: superposição da biapoiada, δ_ij = Pb·x(L²−b²−x²)/6EIL, sem passar pelo código do projeto."""
    import numpy as np
    total, eixos = sum(vaos), np.cumsum(vaos)[:-1]
    ei = 0.85 * 5600 * math.sqrt(30) * 1e3 * 0.3 * 0.5 ** 3 / 12

    def delta(x, a):
        x, a = (x, a) if x <= a else (total - x, total - a)
        b = total - a
        return b * x * (total ** 2 - b ** 2 - x ** 2) / (6 * ei * total)
    m = np.array([[delta(x, a) for a in eixos] for x in eixos]) + np.eye(len(eixos)) / k
    r = np.linalg.solve(m, [x * (total ** 3 - 2 * total * x ** 2 + x ** 3) / (24 * ei) for x in eixos])
    xs = [i * 0.05 for i in range(round(total / 0.05) + 1)]
    ms = [x * (total - x) / 2 - sum(rj * (x * (total - a) if x <= a else a * (total - x)) / total for rj, a in zip(r, eixos))
          for x in xs]
    q = alvo / max(ms)
    return xs, [float(q * m_) for m_ in ms]


@pytest.mark.parametrize("vaos", [(11.4, 11.4, 8.0), (11.2, 11.2, 3.0), (11.4, 11.4)])
def test_vaos_perto_de_12_m_a_armadura_ancorada_cobre_a_decalada(vaos):
    """Revisão de 24/12/2026: a barra de um vão usava a folga dos 12 m no apoio seguinte e deixava o anterior com 0,40 do
    Md. O MRd à mão, com cada barra pela fração ancorada, cobre a decalada a 1 m de cada apoio interno."""
    xs, ms = _elastica(vaos, 60.0, 200.0)
    centros = [0.0]
    for v_ in vaos:
        centros.append(round(centros[-1] + v_, 6))
    viga = replace(_viga(centros, h=0.5, t=0.3), b=0.3)
    vs = [(ms[min(i + 1, len(ms) - 1)] - ms[max(i - 1, 0)]) / (xs[min(i + 1, len(ms) - 1)] - xs[max(i - 1, 0)])
          for i in range(len(xs))]
    from estructo.vigas.esforcos import DiagramaViga
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", "ELU", tuple(xs), tuple(ms), tuple(vs)),)),
                              dm.ParametrosViga(fck=30.0, cobrimento=0.03, phi_estribo=5.0, phi_long=20.0))
    arm = am.armar_viga(res, am.ParametrosArmacao(positivo_continuo_no_apoio=True))
    assert all(b.comprimento <= 1200 for b in arm.barras if b.face == am.INFERIOR)
    fbd = 2.25 * 0.7 * 0.3 * 30 ** (2 / 3) / 1.4
    for ap in viga.apoios[1:-1]:
        for x, md in zip(res.decalada.x, res.decalada.m_max):
            if ap.s0 - 1.0 <= x <= ap.s1 + 1.0:
                area = sum(_ancorada(b, x, b.phi / 4 * 500 / 1.15 / fbd / 1000) for b in _positivos(arm)
                           if b.s0 <= x <= b.s1)
                assert _momento(0.3, 0.5, 0.45, area, 30e3 / 1.4) >= 0.99 * md, (ap.nome, x, md, area)


@pytest.mark.parametrize("espelho", [False, True])
def test_degrau_do_fundo_a_barra_da_viga_mais_alta_para_no_apoio(espelho):
    """20/60 e 20/50 com o topo alinhado: do lado da de 50 a barra da de 60 ficaria 10 cm abaixo do fundo. Ela para no
    cobrimento da face oposta (5,10 − 0,025 = 5,075 m) e a da viga mais rasa entra na mais alta a emenda toda."""
    alturas = (0.5, 0.6) if espelho else (0.6, 0.5)
    viga = replace(_viga([0.0, 5.0, 10.0]), secoes=((0.0, 0.2, alturas[0]), (5.1, 0.2, alturas[1])))
    _res, arm = _armar(_biapoiada(8.0, 10.0), None, viga=viga, positivo_apoio_interno=am.POSITIVO_EMENDA)
    pos = [b for b in _positivos(arm) if "reforço" not in b.descricao]
    if espelho:
        alta, rasa = max(5.0 - b.s0 for b in pos if b.s1 > 9.0), min(5.0 - b.s1 for b in pos if b.s0 < 1.0)
    else:
        alta, rasa = max(b.s1 - 5.0 for b in pos if b.s0 < 1.0), min(b.s0 - 5.0 for b in pos if b.s1 > 9.0)
    assert alta == pytest.approx(0.075, abs=1e-3)
    assert alta - rasa >= 2 * 0.3 * _lb(12.5, True) / 100             # ao menos ℓ0t,mín de sobreposição


def test_residuo_de_momento_no_apoio_nao_conta():
    """Dois vãos biapoiados de 5 m com 0,05 kN·m de resíduo no apoio do meio (abaixo de 0,1 kN·m): o detalhe não muda."""
    base = _dois_vaos(20.0, 5.0)
    d = replace(base, m=tuple(max(0.0, m) + 0.05 for m in base.m))
    barras = [[(b.qtd, b.phi, b.s0, b.s1) for b in _armar(d, [0.0, 5.0, 10.0], ligado=k)[1].barras] for k in (False, True)]
    assert barras[0] == barras[1]


def test_avisos_da_emenda_sem_repeticao_e_sem_o_antigo():
    """Duas vezes 11,4 m: as duas barras param nos 12 m com o mesmo texto, que sai uma vez só; o aviso da D-1829 («ficaram as
    pontas de antes») some, porque as pontas mudaram."""
    xs, ms = _elastica((11.4, 11.4), 60.0, 200.0)
    d = replace(_biapoiada(1.0, 1.0), x=tuple(xs), m=tuple(ms), v=tuple(0.0 for _ in xs))
    viga = replace(_viga([0.0, 11.4, 22.8], h=0.5, t=0.3), b=0.3)
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (d,)),
                              dm.ParametrosViga(fck=30.0, cobrimento=0.03, phi_estribo=5.0, phi_long=20.0))
    def armar(k):
        return am.armar_viga(res, am.ParametrosArmacao(positivo_continuo_no_apoio=k, juntar_positivos_apoios=True,
                                                         emendar_positivos_apoio=True)).avisos
    assert any("pontas de antes" in a for a in armar(False))
    avisos = armar(True)
    assert len([a for a in avisos if "D-2704" in a]) >= 1
    assert len(avisos) == len(set(avisos))
    assert not any("pontas de antes" in a for a in avisos)
