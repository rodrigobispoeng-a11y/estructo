"""D-2705 (24/12/2026): barras de baixo no degrau do fundo da viga.

Achado (revisão da CAL.17): sem momento positivo no apoio, a barra de baixo da viga mais alta passava 37,5 cm da face, onde o
fundo da vizinha está mais acima: fora do concreto. No TQS (oito obras, `tools/bench/positivo_no_degrau_tqs.py`) ela vai
até o cobrimento da face oposta do pilar e dobra para cima; a da mais rasa entra reta na mais alta.

Oráculos à mão (fck 25, CA-50, c = 2,5 cm, estribo ø5, φ = 12,5, 20/60 e 20/50 com o topo alinhado, pilares de 20 cm, vãos de
5 m, eixo do apoio do meio em 5,00 m):
- ponta da barra funda: 5,10 − 0,025 = 5,075 m (ou 4,925 m no espelho); trecho reto além da face: 20 − 2,5 = 17,5 cm;
- sem momento positivo no apoio: perna mínima do gancho a 90°, 8φ + 5φ/2 + φ = 11,5·1,25 = 14,4 → 15 cm (9.4.2.3);
- com momento positivo que pede toda a As: ℓb = 47,08 cm (9.4.2.4); 0,7·47,08 − 17,5 = 15,5 → 16 cm (9.4.2.5).
"""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

from test_vigas_v6_armacao import FYD, _biapoiada, _dois_vaos, _lb, _par, _viga


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


def _com_degrau(espelho, t=0.20):
    alturas = (0.5, 0.6) if espelho else (0.6, 0.5)
    face = 5.0 - t / 2 if espelho else 5.0 + t / 2
    return replace(_viga([0.0, 5.0, 10.0], t=t), secoes=((0.0, 0.2, alturas[0]), (face, 0.2, alturas[1])))


def _armar(viga, diagrama, **k):
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (diagrama,)), _par())
    return res, am.armar_viga(res, am.ParametrosArmacao(**k))


def _pontas(arm, espelho):
    """[(barra, ponta no apoio do meio, perna)] das de baixo do vão mais fundo que chegam a ele, medidas da esquerda."""
    saida = []
    for b in arm.barras:
        if b.face != am.INFERIOR:
            continue
        s0, s1, g = (10.0 - b.s1, 10.0 - b.s0, b.gancho_e) if espelho else (b.s0, b.s1, b.gancho_d)
        if (s0 + s1) / 2 < 5.0 and s1 > 4.9:
            saida.append((b, s1, g))
    return saida


@pytest.mark.parametrize("espelho", [False, True])
@pytest.mark.parametrize("modo", [am.POSITIVO_10PHI, am.POSITIVO_EMENDA, am.POSITIVO_30PHI])
def test_a_barra_da_viga_mais_alta_para_na_face_oposta_e_dobra(espelho, modo):
    _res, arm = _armar(_com_degrau(espelho), _dois_vaos(24.0, 5.0), positivo_apoio_interno=modo)
    fundas = [(s1, g) for b, s1, g in _pontas(arm, espelho) if "cortado" not in b.descricao]
    assert fundas and all((s1, g) == (pytest.approx(5.075), 15.0) for s1, g in fundas)
    assert all(s1 <= 5.075 + 1e-6 for _b, s1, _g in _pontas(arm, espelho))
    rasas = [b for b in arm.barras if b.face == am.INFERIOR and b.papel == am.PRINCIPAL
             and ((b.s0 + b.s1) / 2 < 5.0) == espelho]
    assert rasas and all((b.gancho_d if espelho else b.gancho_e) == 0.0 for b in rasas)


def test_a_emenda_sobre_o_pilar_anda_para_a_viga_mais_alta():
    """Emenda da D-2001: ℓ0t,mín = 0,3·2·47,08 = 28,2 → 30 cm. A funda iria a 5,15 e para em 5,075: a rasa começa os
    mesmos 7,5 cm antes, 4,85 − 0,075 = 4,775 m."""
    _res, arm = _armar(_com_degrau(False), _dois_vaos(24.0, 5.0), positivo_apoio_interno=am.POSITIVO_EMENDA)
    rasa = next(b for b in arm.barras if b.face == am.INFERIOR and b.s1 > 9.0 and "até os apoios" in b.descricao)
    assert rasa.s0 == pytest.approx(4.775)


def test_apoio_largo_dispensa_o_gancho():
    """Pilar-parede de 80 cm: 80 − 2,5 = 77,5 cm > 50φ = 62,5 cm; a barra fica reta, 10φ além da face (4,60 + 0,125)."""
    _res, arm = _armar(_com_degrau(False, t=0.80), _dois_vaos(24.0, 5.0))
    [(s1, g)] = [(s1, g) for s1, g in ((b.s1, b.gancho_d) for b in arm.barras if b.face == am.INFERIOR and b.s0 < 1.0
                                       and "até os apoios" in b.descricao)]
    assert (s1, g) == (pytest.approx(4.725), 0.0)


def test_sem_degrau_no_fundo_nada_muda():
    """20/60 e 20/50 com o fundo alinhado (topo da segunda 10 cm abaixo): a barra segue 10φ além da face, sem gancho."""
    viga = replace(_com_degrau(False), desniveis=((0.0, 0.0), (5.1, 0.1)))
    assert am.degraus_do_fundo(viga, 0.0, 10.0) == []
    arm = SimpleNamespace(barras=[_barra(2, -0.075, 5.025)])
    _interromper(arm.barras, viga)
    assert arm.barras == [_barra(2, -0.075, 5.025)]


def _barra(qtd, s0, s1, mrd=20.0, desc="positivo do vão 1 (até os apoios)", phi=12.5):
    return am.BarraViga(am.INFERIOR, qtd, phi, s0, s1, 0.0, 0.0, desc, mrd, am.PRINCIPAL)


def _interromper(barras, viga, md=0.0, comp=0.0):
    avisos = []
    xs = tuple(i / 100 for i in range(round(viga.comprimento * 100) + 1))
    am.interromper_no_degrau_do_fundo(barras, viga, _par(), -0.075, viga.comprimento + 0.075, SimpleNamespace(x=xs, m_max=(md,) * len(xs)),
                                      lambda f: _lb(f, True) / 100, lambda ap, n, f: comp, avisos, [])
    return avisos


def test_perna_completa_a_ancoragem_com_momento_positivo_no_apoio():
    barras = [_barra(2, -0.075, 5.025)]
    assert _interromper(barras, _com_degrau(False), md=40.0) == []             # 2 barras de 20 kN·m: razão 1
    assert barras[0].gancho_d == math.ceil(0.7 * _lb(12.5, True) - 17.5) == 16
    de_novo = list(barras)
    _interromper(de_novo, _com_degrau(False), md=40.0)
    assert de_novo == barras                                                   # repetir não muda


def test_cortado_e_reforco_so_mudam_se_passam_da_face_oposta():
    dentro, fora = _barra(2, 1.0, 5.0, desc="positivo do vão 1 (cortado)"), _barra(1, 3.0, 5.4, desc="reforço inferior")
    rasa = _barra(2, 4.6, 9.0, desc="reforço inferior em s = 6 m")
    barras = [dentro, fora, rasa]
    _interromper(barras, _com_degrau(False))
    assert barras[0] == dentro and barras[2] == rasa
    assert (barras[1].s1, barras[1].gancho_d) == (pytest.approx(5.075), 15.0)


def test_barra_comprimida_que_nao_cabe_para_no_apoio():
    """A barra que pediria 40 cm além da face para na face oposta. Quem avisa da falta de As′ é a conferência do apoio inteiro, depois
    de esticar a barra da viga mais rasa (V.8f, `test_comprimida_no_degrau_v8f`)."""
    barras = [_barra(2, -0.075, 5.30)]
    assert _interromper(barras, _com_degrau(False), comp=0.40) == []
    assert barras[0].s1 == pytest.approx(5.075)


def test_degrau_no_meio_do_vao_parte_a_barra():
    """Degrau em 3,00 m, fora dos apoios: a funda para em 3,00 − 0,025 com a perna de 0,7·47,08 = 33 cm (sem trecho reto
    além do degrau), e a rasa começa ℓb = 47,1 cm antes dele."""
    viga = replace(_viga([0.0, 10.0]), secoes=((0.0, 0.2, 0.6), (3.0, 0.2, 0.5)))
    barras = [replace(_barra(2, -0.075, 10.075), gancho_e=15.0, gancho_d=15.0)]
    assert _interromper(barras, viga, md=40.0) == []
    funda, rasa = barras
    assert (funda.s1, funda.gancho_e, funda.gancho_d) == (pytest.approx(2.975), 15.0, 33.0)
    assert (rasa.s0, rasa.s1, rasa.gancho_e) == (pytest.approx(3.0 - _lb(12.5, True) / 100, abs=1e-3), 10.075, 0.0)
    assert rasa.gancho_d == 15.0
    de_novo = list(barras)
    _interromper(de_novo, viga, md=40.0)
    assert de_novo == barras


def test_nenhuma_barra_de_baixo_fora_do_concreto_com_momento_positivo_no_apoio():
    """Carga da viga biapoiada de 10 m com o apoio do meio no pico: o reforço da V.6b também respeita o degrau, e a decalada
    fica coberta sem aviso."""
    for ligado in (False, True):
        for espelho in (False, True):
            _res, arm = _armar(_com_degrau(espelho), _biapoiada(8.0, 10.0), positivo_continuo_no_apoio=ligado,
                               positivo_apoio_interno=am.POSITIVO_EMENDA)
            assert all(s1 <= 5.075 + 1e-6 for _b, s1, _g in _pontas(arm, espelho))
            assert not any("insuficiente" in a for a in arm.avisos), arm.avisos


def test_barra_que_vem_do_fundo_mais_alto_conta_com_o_braco_dela():
    """20/40 com 20/40, a segunda 10 cm rebaixada. No trecho rebaixado a barra do primeiro vão fica 10 cm acima do fundo: 4 ø12,5
    = 4,909 cm², d = 40 − 2,5 − 0,5 − 0,625 = 36,375; F = 4,909·43,478 = 213,4 kN; x = 213,4/(0,68·1,7857·20) = 8,79 cm;
    MRd = 213,4·(36,375 − 10 − 0,4·8,79) = 48,8 kN·m, e não os 70,1 da barra no fundo."""
    viga = replace(_viga([0.0, 5.0, 10.0], h=0.40), desniveis=((0.0, 0.0), (5.1, 0.10)))
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_dois_vaos(10.0, 5.0),)), _par())
    b = _barra(4, -0.075, 9.0)
    b = replace(b, s1=5.6)                                                      # o meio no vão 1
    f = 4 * math.pi * 1.25 ** 2 / 4 * FYD
    x = f / (0.85 * 0.8 * 2.5 / 1.4 * 20)
    certo = f * (36.375 - 10 - 0.4 * x) / 100
    assert certo == pytest.approx(48.8, abs=0.1)
    n = am._n_equivalente([b], am.INFERIOR, 5.3, 12.5, fator=am._fator_da_altura(res))
    m = am._cap_equivalente(am.capacidade(res), am.INFERIOR, n, (0, 0.0), 5.3)
    assert 0.90 * certo <= m <= certo + 1e-6                                     # a favor da segurança, sem exagero
    assert am._n_equivalente([b], am.INFERIOR, 3.0, 12.5, fator=am._fator_da_altura(res)) == 4


def test_corte_na_viga_mais_alta_mostra_a_barra_da_mais_rasa_no_nivel_dela():
    """Corte na 20/60 a 10 cm da face do pilar: a barra da 20/50 passa ali 10 cm acima das outras: y = 10 + 2,5 + 0,5 +
    0,625 = 13,625 cm; as da 20/60, a 3,625 cm."""
    viga = replace(_com_degrau(False), cortes_extras=((4.8, "X"),))
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_dois_vaos(24.0, 5.0),)), _par())
    funda, rasa = _barra(2, -0.075, 5.075), _barra(3, 4.6, 10.075)
    arm = am.ArmacaoViga("V1", [funda, rasa], [], [], [], [], "50A", "60A")
    arm.numerar()
    corte = next(k for k in am.cortes(arm, res) if k.rotulo == "X-X")
    assert sorted(q.y for q in corte.barras) == pytest.approx([3.625] * 2 + [13.625] * 3)


def test_a_barra_dobrada_no_degrau_sai_sem_cota_de_ponta():
    from estructo.aplicacoes import viga_desenho as vd
    res, arm = _armar(_com_degrau(False), _dois_vaos(24.0, 5.0))
    funda = next(b for b in arm.barras if b.face == am.INFERIOR and b.gancho_d == 15.0)
    assert am.dobrada_no_degrau_do_fundo(funda, res.entrada)
    assert vd.documento(res, arm, "V1") is not None


def _caixas(doc, por_mm=0.05):
    """{texto: (x0, x1, y0, y1)} em m do objeto (1:50, 1 mm = 5 cm); cada letra com 0,8 da altura."""
    saida = {}
    for o in doc.objetos:
        a = o.anotacao
        if a is not None and a.tipo == "Texto":
            alt = a.altura_texto * por_mm
            (x, y), = a.pontos
            saida[a.texto] = (x, x + 0.8 * alt * len(a.texto), y, y + alt)
    return saida


def _encostam(a, b):
    return a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]


def test_valor_do_trecho_reto_desvia_da_chamada_da_barra_curta_de_dentro():
    """V17 da OBRA-3 (e a V305 apontada na revisão): o «C=125» da barra curta, em duas linhas, caía sobre o «256» da barra
    com ganchos da fila de fora."""
    from estructo.aplicacoes import viga_desenho as vd
    res = dm.dimensionar_viga(_viga([0.0, 2.5]), EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 2.5),)), _par())
    longa = replace(_barra(2, -0.075, 2.575, phi=8.0), gancho_e=10.0, gancho_d=10.0)
    curta = _barra(2, 0.625, 1.875, desc="reforço inferior", phi=8.0)
    arm = am.ArmacaoViga("V1", [longa, curta], [], [], [], [], "50A", "60A")
    arm.numerar()
    textos = _caixas(vd.documento(res, arm, "V1"))
    assert not _encostam(textos["265"], textos["C=125"]), textos


def test_chamada_da_pele_no_corte_desvia_da_camada_levantada():
    """V902 da OBRA-3: a barra da viga mais rasa fica no meio da altura do corte, onde sairia a chamada da pele. Viga 20/60 com a
    vizinha 20/30: a barra passa 30 cm acima do fundo, no meio dos 60."""
    from estructo.aplicacoes import viga_desenho as vd
    viga = replace(_com_degrau(False), secoes=((0.0, 0.2, 0.6), (5.1, 0.2, 0.3)), cortes_extras=((4.8, "X"),))
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_dois_vaos(24.0, 5.0),)), _par())
    pele = am.BarraViga(am.PELE, 4, 8.0, -0.075, 5.075, 0.0, 0.0, "pele", 0.0, am.PELE)
    cima = replace(_barra(2, -0.075, 10.075, phi=6.3), face=am.SUPERIOR)
    arm = am.ArmacaoViga("V1", [cima, _barra(2, -0.075, 5.075), _barra(3, 4.6, 10.075, phi=10.0), pele],
                         [], [], [], [], "50A", "60A")
    arm.numerar()
    v = vd._Viga(res, arm)
    v.corte(next(k for k in v.cortes if k.rotulo == "X-X"), "X", 0.0, 0.0)
    caixas = _caixas(v.d)
    assert not _encostam(caixas["2x2"], caixas["ø 10"]) and not _encostam(caixas["ø 8"], caixas["ø 10"]), caixas


# ------------------------------------------------ achados da revisão independente (24/12/2026)
def _fundo_livre(viga, s):
    return -(viga.desnivel(s) + viga.secao(s)[1]) * 100


@pytest.mark.parametrize("vao, ponta, perna", [(11.55, 11.625, 15.0), (11.70, 11.775, 0.0), (11.85, 11.925, 15.0)])
def test_barra_perto_de_12_m_nao_para_antes_do_apoio(vao, ponta, perna):
    """20/80 com 20/50, pilar de 20 cm, sem momento positivo no apoio, perna de 15 cm no início. Face oposta menos c = vão + 7,5 cm.
    - 11,55: 1170 cm retos + 2·15 = 1200: inteira, com a perna;
    - 11,70: com a perna, 1185 + 30 = 1215; recuando sobram 2,5 cm além da face, menos que 10φ = 12,5; reta, 1185 + 15 = 1200;
    - 11,85: nem reta cabe (1200 + 15, e recuando 15 sobram 2,5 cm): vai com a perna e se emenda no vão (D-519)."""
    viga = replace(_viga([0.0, vao, vao + 5.0]), secoes=((0.0, 0.2, 0.8), (vao + 0.1, 0.2, 0.5)))
    barras = [replace(_barra(2, -0.075, vao + 0.025), gancho_e=15.0)]
    _interromper(barras, viga)
    b, = barras
    assert (b.s1, b.gancho_d) == (pytest.approx(ponta), perna)
    assert (b.comprimento > 1200) == (vao == 11.85)
    _interromper(barras, viga)
    assert barras == [b]                              # repetir não muda nada


def test_reto_recua_quando_ainda_passa_10phi_da_face():
    """Pilar de 40 cm, vão 11,55 (faces 11,35 e 11,75): o reto iria a 11,725; com 1200 cm para em 11,625, 27,5 cm além da face."""
    viga = replace(_viga([0.0, 11.55, 16.55], t=0.4), secoes=((0.0, 0.2, 0.8), (11.75, 0.2, 0.5)))
    barras = [replace(_barra(2, -0.075, 11.5), gancho_e=15.0)]
    _interromper(barras, viga)
    assert barras[0].comprimento <= 1200 and barras[0].s1 == pytest.approx(11.625, abs=0.011)


def test_cortada_que_mal_entra_no_apoio_nao_divide_a_forca():
    """2 ø20 (MRd 20 cada) até o apoio e 2 cortadas 3 cm além da face; Md = 40 = MRd das duas primeiras. ℓb = 75,33 cm: a
    cortada conta 3/75,33 = 0,040 e a razão é 40/(40·1,040) = 0,962; 0,7·0,962·75,33 − 17,5 = 33,2 → 34 cm."""
    barras = [_barra(2, -0.075, 5.025, phi=20.0), _barra(2, 1.0, 4.93, phi=20.0, desc="positivo do vão 1 (cortado)")]
    assert _lb(20.0, True) == pytest.approx(75.33, abs=0.05)
    _interromper(barras, _com_degrau(False), md=40.0)
    assert barras[0].gancho_d == 34.0 and barras[1].s1 == 4.93


def test_porta_estribo_no_degrau_so_conta_inteiro_se_ancorado():
    """ø16, apoio de 12 cm: 9,5 cm retos; ℓb = 60,3, 0,7ℓb = 42,2: perna 33 cm, cabe. Em viga de 30 cm a perna fica em
    30 − 5 − 1 = 24 cm: 33,5 < 42,2, não conta como ancorado e sai o aviso."""
    for h, presa in ((0.6, True), (0.3, False)):
        viga = replace(_viga([0.0, 5.0, 10.0], t=0.12), secoes=((0.0, 0.2, h), (5.06, 0.2, 0.25)))
        barras = [replace(_barra(2, -0.035, 5.0, mrd=0.0, desc="porta-estribos", phi=16.0), papel=am.PORTA)]
        avisos = _interromper(barras, viga, md=30.0)
        assert barras[0].ancorada_d is presa and bool(avisos) is not presa


def _no_corte(viga, s, barras):
    res = dm.dimensionar_viga(replace(viga, cortes_extras=((s, "X"),)),
                              EsforcoViga("V1", DIGITADO, (_dois_vaos(24.0, 5.0),)), _par())
    arm = am.ArmacaoViga("V1", barras, [], [], [], [], "50A", "60A")
    arm.numerar()
    return next(k for k in am.cortes(arm, res) if k.rotulo == "X-X")


def test_corte_junta_as_barras_do_mesmo_nivel_num_arranjo():
    """2 + 2 + 1 barras da viga mais rasa em 4,80 m: cinco posições diferentes no mesmo nível ou em camadas, nenhuma some; e uma
    barra só também aparece."""
    rasas = [_barra(2, 4.6, 10.075), _barra(2, 4.65, 9.0, desc="reforço"), _barra(1, 4.7, 8.0, desc="reforço")]
    corte = _no_corte(_com_degrau(False), 4.8, [_barra(2, -0.075, 5.075), *rasas])
    assert len(corte.barras) == 7 and len({(q.x, q.y) for q in corte.barras}) == 7
    corte = _no_corte(_com_degrau(False), 4.8, [_barra(2, -0.075, 5.075), rasas[2]])
    assert sorted(q.y for q in corte.barras) == pytest.approx([3.625, 3.625, 13.625])


def test_corte_na_face_com_o_fundo_alinhado_nao_levanta_barra():
    """20/60 com 20/50 rebaixada 10 cm: fundo em −60 dos dois lados, com a mudança e o corte em 4,90 m."""
    viga = replace(_viga([0.0, 5.0, 10.0]), secoes=((0.0, 0.2, 0.6), (4.9, 0.2, 0.5)), desniveis=((0.0, 0.0), (4.9, 0.1)))
    corte = _no_corte(viga, 4.9, [_barra(2, -0.075, 5.025), _barra(2, 4.8, 10.075)])
    assert [q.y for q in corte.barras] == pytest.approx([3.625] * 4)


@pytest.mark.parametrize("s1", [5.70, 5.85])
def test_barra_curta_sobre_o_apoio_fica_no_nivel_do_fundo_mais_alto(s1):
    """Reforço de 4,40 a `s1` (meio antes ou depois da face 5,10), 20/50 com 10 cm de desnível e 20/40: fundos −60 e −40. Para
    ficar no concreto dos dois lados, a barra está no −40: Δ = 40 − (−10 + 40) = 10 cm acima do nível da `capacidade` nos dois."""
    viga = replace(_viga([0.0, 5.0, 10.0], h=0.5), secoes=((0.0, 0.2, 0.5), (5.1, 0.2, 0.4)), desniveis=((0.0, 0.1), (5.1, 0.0)))
    b = _barra(2, 4.4, s1)
    assert am._nivel_da_barra(b, viga) == pytest.approx(-40.0)
    assert am._nivel_da_barra(_barra(2, -0.075, 5.075), viga) == pytest.approx(-60.0)
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_dois_vaos(10.0, 5.0),)), _par())
    # As = 2,454; F = 2,454·43,478 = 106,7 kN; 0,8x = 106,7/(0,85·1,7857·20) = 3,515; d da barra = 30 − 2,5 − 0,5 − 0,625 = 26,375 cm
    # sob o topo do lado 20/50: MRd exato de 106,7·(0,26375 − 0,03515/2) = 26,27 kN·m.
    # Entre as faces, seção de 40 cm: d = 36,375, r = 1 − 10/(36,375 − 3,515) = 0,6957.
    # Lado 20/50, seção do ponto desde a D-4453: d = 46,375, r = 1 − 20/(46,375 − 3,515) = 0,5334
    fator, cap = am._fator_da_altura(res), am.capacidade(res)
    for x, r in ((4.8, 0.5334), (5.0, 0.6957)):
        assert fator([b], b, x) == pytest.approx(r, abs=2e-3)
        n = am._n_equivalente([b], am.INFERIOR, x, res.parametros.phi_long, fator=fator)
        assert 0.93 * 26.27 <= am._cap_equivalente(cap, am.INFERIOR, n, (0, 0.0), x) <= 26.27 + 0.01
    assert fator([b], b, 5.3) == 1.0                  # no lado 20/40 o topo está 40 cm acima da barra: inteira


# ------------------------------------------------ achados da 2ª revisão
def _vao_e_5(vao, m, q1, q2):
    """Vão `vao` com q1 e vão de 5 m com q2, momento `m` no apoio do meio."""
    xs = [i / 20 for i in range(round((vao + 5.0) * 20) + 1)]
    ms = [m * x / vao + q1 * x * (vao - x) / 2 if x <= vao else m * (1 - (x - vao) / 5) + q2 * (x - vao) * (5 - x + vao) / 2
          for x in xs]
    vs = [m / vao + q1 * (vao / 2 - x) if x <= vao else -m / 5 + q2 * (2.5 - x + vao) for x in xs]
    return DiagramaViga("E", ELU, tuple(xs), tuple(ms), tuple(vs))


@pytest.mark.parametrize("vao", [11.55, 11.60, 11.70, 11.85])
def test_viga_perto_de_12_m_nenhuma_peca_passa_da_face_oposta(vao):
    """20/80 com 20/50, pilar de 20 cm: toda peça de baixo do vão longo para no concreto (≤ face oposta − c), alguma passa ao
    menos 10φ = 16 cm da face, e nenhuma tem mais de 12 m."""
    viga = replace(_viga([0.0, vao, vao + 5.0]), secoes=((0.0, 0.2, 0.8), (vao + 0.1, 0.2, 0.5)))
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_vao_e_5(vao, -60.0, 8.0, 8.0),)), _par())
    arm = am.armar_viga(res, am.ParametrosArmacao(bitolas_flexao=(16.0,)))
    fundas = [b for b in arm.barras if b.face == am.INFERIOR and (b.s0 + b.s1) / 2 < vao]
    assert max(b.s1 for b in fundas) <= vao + 0.075 + 1e-6 and max(b.s1 for b in fundas) >= vao - 0.1 + 0.16 - 1e-6
    assert all(b.comprimento <= 1200 for b in fundas)


def test_reforco_com_desnivel_no_topo_nao_se_repete():
    """20/30 com o topo do 1º vão 10 cm abaixo, M = +20 no apoio: o reforço que não basta sai uma vez, com o aviso."""
    viga = replace(_viga([0.0, 5.0, 10.0], h=0.3), desniveis=((0.0, 0.1), (5.1, 0.0)))
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_vao_e_5(5.0, 20.0, 20.0, 3.0),)), _par())
    arm = am.armar_viga(res, am.ParametrosArmacao(bitolas_flexao=(20.0,), porta_na_capacidade=True,
                                                  positivo_continuo_no_apoio=False))
    reforcos = [(b.qtd, b.phi, b.s0, b.s1) for b in arm.barras if b.face == am.INFERIOR and "reforço" in b.descricao]
    assert len(reforcos) == len(set(reforcos))
    assert not any("resistem 0,00" in a for a in arm.avisos)


def test_3d_da_barra_levantada_acima_do_meio_da_altura():
    """20/80 com 20/30: a barra da mais rasa fica 50 cm acima do fundo, na metade de cima do corte."""
    from estructo.colisao import viga_3d
    viga = replace(_com_degrau(False), secoes=((0.0, 0.2, 0.8), (5.1, 0.2, 0.3)))
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_dois_vaos(24.0, 5.0),)), _par())
    cima = replace(_barra(2, -0.075, 10.075), face=am.SUPERIOR)
    arm = am.ArmacaoViga("V1", [cima, _barra(2, 4.0, 5.6, desc="reforço")], [], [], [], [], "50A", "60A")
    arm.numerar()
    baixo = [p for p in viga_3d.modelo(res, arm)["pecas"] if ":inferior:" in p["id"]]
    # z = 50 + 2,5 + 0,5 + 0,625 = 53,625 cm do fundo da seção mais alta
    assert len(baixo) == 2 and all(z == pytest.approx(53.625) for p in baixo for _x, _y, z in p["pontos"])


@pytest.mark.parametrize("fim, avisa", [(6.0, False), (3.40, True)])
def test_degrau_no_vao_com_a_perna_curta_so_avisa_sem_a_outra_ancorada(fim, avisa):
    """20/51 com 20/45 e o degrau em 3,00 m, ø20 com toda a força: 0,7·75,33 = 52,7 cm e a perna cabe em 51 − 5 − 1 = 45. Com a
    outra barra ℓb antes do degrau, a soma das frações no traspasse, à mão: t = 0: 45/52,7 + 75,3/75,3 = 1,85; t = 40: 1 + 35,3/75,3 =
    1,47; t = 75,3: 1 + 0. Quando a barra acaba reta 40 cm depois do degrau (< ℓb), a outra não
    desenvolve a força toda ali, e a falta é avisada."""
    viga = replace(_viga([0.0, 10.0]), secoes=((0.0, 0.2, 0.51), (3.0, 0.2, 0.45)))
    barras = [_barra(2, 0.5, fim, phi=20.0)]
    avisos = _interromper(barras, viga, md=40.0)
    assert barras[0].gancho_d == 45.0 and len(barras) == 2 and barras[1].s1 == fim
    assert bool(avisos) is avisa, avisos


# ------------------------------------------------ achados da 3ª revisão
def _sem_vazio(arm, viga):
    """De ponta a ponta há barra de baixo; dentro dos apoios ela pode faltar."""
    fim = viga.s_inicio + 0.10
    for b in sorted((b for b in arm.barras if b.face == am.INFERIOR), key=lambda b: b.s0):
        assert b.s0 <= fim + 0.02 or any(ap.s0 - 0.03 <= fim and b.s0 <= ap.s1 + 0.03 for ap in viga.apoios), (fim, b.s0)
        fim = max(fim, b.s1)
    assert fim >= viga.s_fim - 0.10


def test_balanco_mais_raso_nao_perde_a_barra_de_baixo():
    """Balanço de 2 m 20/40 e vão de 4 m 20/50: o porta-estribo do balanço, junto do positivo do vão, não some no degrau."""
    viga = replace(_viga([2.0, 6.0], balanco_esq=2.0, h=0.4), secoes=((0.0, 0.2, 0.4), (2.1, 0.2, 0.5)))
    xs = [i / 20 for i in range(121)]                  # q = 10 kN/m: −20 no apoio; no vão, −20·(1 − u/4) + 10·u·(4 − u)/2
    ms = [-5 * x * x if x <= 2 else -20 * (1 - (x - 2) / 4) + 5 * (x - 2) * (6 - x) for x in xs]
    vs = [-10 * x if x <= 2 else 5 + 10 * (4 - x) for x in xs]
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (DiagramaViga("E", ELU, tuple(xs), tuple(ms), tuple(vs)),)),
                              _par())
    _sem_vazio(am.armar_viga(res, am.ParametrosArmacao(juntar_porta_estribos=True, bitolas_flexao=(10.0, 12.5, 16.0, 20.0))),
               viga)


@pytest.mark.parametrize("degrau", [4.3, 4.5])
def test_degrau_no_vao_perto_do_apoio_nao_deixa_trecho_vazio(degrau):
    viga = replace(_viga([0.0, 5.0, 10.0]), secoes=((0.0, 0.2, 0.6), (degrau, 0.2, 0.5)))
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_vao_e_5(5.0, -60.0, 24.0, 24.0),)), _par())
    _sem_vazio(am.armar_viga(res, am.ParametrosArmacao(bitolas_flexao=(16.0,))), viga)


def test_degrau_perto_do_apoio_extremo_leva_barra_ao_apoio_sem_repetir_reforco():
    """20/40 até 0,50 m e 20/60 depois: as 2 ø16 «até os apoios» chegam a −0,075 com gancho, e nenhum reforço se repete."""
    viga = replace(_viga([0.0, 5.0], h=0.4), secoes=((0.0, 0.2, 0.4), (0.5, 0.2, 0.6)))
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),)), _par())
    arm = am.armar_viga(res, am.ParametrosArmacao(bitolas_flexao=(16.0,)))
    _sem_vazio(arm, viga)
    baixo = [b for b in arm.barras if b.face == am.INFERIOR]
    assert any(b.s0 == pytest.approx(-0.075) and b.gancho_e > 0 and b.qtd >= 2 for b in baixo)
    assert len({(b.qtd, b.phi, b.s0, b.s1) for b in baixo}) == len(baixo)


def test_dois_degraus_proximos_nao_repetem_a_barra():
    """20/40 até 4,90, 20/60 até 5,55 e 20/30 depois: a barra curta do trecho fundo sai uma vez (achado da 4ª revisão)."""
    viga = replace(_viga([0.0, 5.0, 10.0], h=0.4), secoes=((0.0, 0.2, 0.4), (4.9, 0.2, 0.6), (5.55, 0.2, 0.3)))
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_vao_e_5(5.0, 25.0, 12.0, 25.0),)), _par())
    arm = am.armar_viga(res, am.ParametrosArmacao(bitolas_flexao=(16.0,)))
    baixo = [(b.qtd, b.phi, b.s0, b.s1, b.descricao) for b in arm.barras if b.face == am.INFERIOR]
    assert len(baixo) == len(set(baixo)), baixo
    _sem_vazio(arm, viga)


def test_emenda_de_12_m_nao_passa_da_ponta_da_barra():
    """Barra de −0,075 a 11,575 com ganchos de 19 cm: 1165 + 38 = 1203 > 1200. A 1ª peça ia a 11,725, fora da viga."""
    b = replace(_barra(2, -0.075, 11.575, phi=16.0), gancho_e=19.0, gancho_d=19.0)
    p1, p2 = am.emendar(b, 1.25, [])
    assert p1.s1 <= 11.575 + 1e-6 and p2.s1 == 11.575 and p1.s1 - p2.s0 == pytest.approx(1.25)


def test_barra_levantada_em_concreto_do_grupo_ii():
    """VI.11g7: a mesma 20/40 em C70. αc = 0,85·(1 − 20/200) = 0,765 (17.2.2), ηc = (40/70)^(1/3) = 0,8298 (8.2.10.1), fcd = 50 MPa:
    σ = 31,74 MPa. λ·x = 4,909·434,78/(31,74·20) = 3,362 cm; r = 1 − 10/(36,375 − 3,362) = 0,6971 (com 0,85·fcd sairia 0,7047)."""
    viga = replace(_viga([0.0, 5.0, 10.0], h=0.40), desniveis=((0.0, 0.0), (5.1, 0.10)))
    b = replace(_barra(4, -0.075, 9.0), s1=5.6)
    res = dm.dimensionar_viga(viga, EsforcoViga("V1", DIGITADO, (_dois_vaos(10.0, 5.0),)), replace(_par(), fck=70.0))
    assert am._fator_da_altura(res)([b], b, 5.3) == pytest.approx(0.6971, abs=2e-4)
