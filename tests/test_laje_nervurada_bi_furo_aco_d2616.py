"""D-2616 e D-2617 (VI.11e3n): aço da nervurada bidirecional com furo × faixas FAP/FAN do TQS V25 (modelo-padrão
`python -m tools.obra_padrao_lajes_tqs`, Piso 1, L5 com furo de 1,00 × 1,00 m).

Oráculo: Mk por metro de largura da seção (tf·m/m), d (cm) e As (cm²) das faixas positivas da L5 no FAP. As mínimas fecham à mão:
- tira maciça 33,4 × 30: 0,15 %·33,4·30 = 1,503 cm²;
- nervura T: Md,mín = 0,8·W0·fctk,sup com a alma de 16,05 cm (a média de 12,5 e 19,6), a mesa de 61 × 5 cm e h = 30 cm, `_as_min_t`.
Meta do aço necessário: 5 %.
"""
import math
from dataclasses import replace

import pytest

import tools.obra_padrao_lajes_tqs as op
from estructo.lajes import dimensionamento as dm
from estructo.lajes import macicos_bi as mb
from estructo.lajes import processamento as pl
from estructo.lajes import trechos_uni as tu
from estructo.modelo import Criterio

# (direção, coordenada m) → (Mk tf·m/m, b cm, As cm²)
TIRAS_FAP = {("y", 6.833): (1.6582, 33.4, 1.503), ("y", 8.167): (1.6583, 33.4, 1.503),
             ("x", 6.833): (0.45, 33.4, 1.503), ("x", 8.167): (0.6778, 33.4, 1.503)}
NERVURAS_FAP = {"x": (27.1, 0.8202), "y": (26.1, 0.852)}               # direção → (d cm, As cm²): todas pela mínima
FAN_TIRA_X = 0.7528                                                    # tf·m/m, tira x em y = 8,167, tração em cima


def _as_min_t(bw, d, bf=61.0, hf=5.0, h=30.0, fck=30.0):
    """cm²: Md,mín = 0,8·W0·1,3·0,3·fck^(2/3) (NBR 6118:2023, 17.3.5.2.1), W0 da fibra de baixo da seção T; mesa comprimida."""
    a1, a2 = bw * h, (bf - bw) * hf
    yg = (a1 * h / 2 + a2 * (h - hf / 2)) / (a1 + a2)
    i = bw * h ** 3 / 12 + a1 * (yg - h / 2) ** 2 + (bf - bw) * hf ** 3 / 12 + a2 * (h - hf / 2 - yg) ** 2
    md = 0.8 * i / yg * 1.3 * 0.3 * fck ** (2 / 3) / 10               # kN·cm
    fcd = 0.85 * fck / 1.4 / 10
    x = d * (1 - math.sqrt(1 - 2 * md / (fcd * bf * d * d)))           # altura do bloco comprimido, na mesa
    assert x < hf
    return md / ((d - x / 2) * 50 / 1.15)


def _lajes(proj):
    ed = proj.edificios[0]
    return {lp.nome: lp for lp in pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()}


@pytest.fixture(scope="module")
def lajes():
    return _lajes(op.projeto_lajes())


def _linhas(lp, d, coord):
    return [n for n in lp.nervurada.nervuras[d] if abs(n.coord - coord) < 0.002]


def test_oraculo_da_minima_a_mao():
    for d, as_ in NERVURAS_FAP.values():
        assert _as_min_t(16.05, d) == pytest.approx(as_, rel=0.01)
    assert _as_min_t(12.5, 27.1) < 0.83 * 0.8202                        # com a menor largura a mínima cairia 18 %


def test_todas_as_lajes_do_piso_calculam_sem_aviso(lajes):
    assert len(lajes) == 6
    assert all(not lp.erro and not lp.avisos for lp in lajes.values())


@pytest.mark.parametrize("d, coord", TIRAS_FAP)
def test_tiras_do_furo_como_o_fap(lajes, d, coord):
    mk, b, as_ = TIRAS_FAP[d, coord]
    (n,) = _linhas(lajes["L5"], d, coord)
    assert n.faixa * 100 == pytest.approx(b, abs=0.05)
    assert n.md == pytest.approx(1.4 * mk * b / 100 * 9.80665, rel=0.025)
    assert n.as_necessaria == pytest.approx(as_, rel=0.005) and n.arranjo.area >= as_


def test_nervuras_da_l5_como_o_fap(lajes):
    for d, (_du, as_) in NERVURAS_FAP.items():
        dentro = [n for n in lajes["L5"].nervurada.nervuras[d] if not n.faixa]    # as duas da borda são faixas (D-2640)
        assert len(dentro) == 8                                        # quatro inteiras e duas cortadas, dois trechos cada
        for n in dentro:
            assert n.as_necessaria == pytest.approx(as_, rel=0.05), (d, n.coord)


def test_barra_de_cima_da_tira_x_como_o_fan(lajes):
    (n,) = _linhas(lajes["L5"], "x", 8.167)
    assert n.md_neg == pytest.approx(1.4 * FAN_TIRA_X * 0.334 * 9.80665, rel=0.025)
    assert n.negativo is not None and n.negativo.area >= 1.503


def test_onde_cada_barra_termina(lajes):
    """Cobrimento de 2,5 cm: a cortada para em 6,975 e recomeça em 8,025, dobrada na face do furo; a tira vai até a face de fora da
    nervura inteira (6,5858 − 0,0803 = 6,5055), menos o cobrimento."""
    lp = lajes["L5"]
    for d in "xy":
        for c in (7.195, 7.805):
            antes, depois = _linhas(lp, d, c)
            assert antes.pontas == (None, pytest.approx(6.975)) and antes.no_furo == (False, True)
            assert depois.pontas == (pytest.approx(8.025), None) and depois.no_furo == (True, False)
        for c in (6.833, 8.167):
            (n,) = _linhas(lp, d, c)
            assert n.pontas == (pytest.approx(6.5305, abs=1e-3), pytest.approx(8.4695, abs=1e-3))


def _barras_no_furo(lp, contorno, faces=(dm.INFERIOR,)):
    ruins = []
    for p in lp.armacao.posicoes:
        k = "xy".index(p.direcao)
        for f in p.faixas:
            ini, fim = sorted((f.eixo[0][k], f.eixo[-1][k]))
            for i in range(f.quantidade if p.face in faces else 0):
                c = f.inicio[1 - k] + i / max(f.quantidade - 1, 1) * (f.fim[1 - k] - f.inicio[1 - k])
                ruins += [(p.papel, p.direcao, round(c, 3), a, b) for a, b in mb.vaos(contorno, p.direcao, c)
                          if fim > a - 0.02 and ini < b + 0.02]
    return ruins


def test_nenhuma_barra_entra_no_furo(lajes):
    furo = op.FURO_NERVURADA[1]
    assert _barras_no_furo(lajes["L5"], furo, (dm.INFERIOR, dm.SUPERIOR)) == []


def test_minima_com_a_menor_largura_quando_o_criterio_esta_desligado():
    proj = op.projeto_lajes()
    proj.criterios.append(Criterio("lajes_nervurada_minima_bw_medio", False, "edifício", proj.edificios[0].id))
    n = _lajes(proj)["L5"].nervurada.nervuras["x"][1]
    assert n.as_min == pytest.approx(_as_min_t(12.5, n.d * 100), rel=0.02)


def _ret(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


CASOS = {"interrompe a faixa junto da viga": _ret(5.1, 7, 5.9, 8), "entre a faixa e a nervura": _ret(5.45, 7, 6.0, 7.6),
         "encosta na viga": _ret(5.0, 7, 5.8, 8),
         "estreita a faixa junto da viga": _ret(5.3, 7, 6.0, 8), "triangular": [(7, 7), (8, 7), (7, 8)],
         "em L": [(7, 7), (8, 7), (8, 7.4), (7.4, 7.4), (7.4, 8), (7, 8)]}


def _malha_e_barras(monkeypatch, furo, particao=2.0):
    """(laje, trechos maciços da malha com esforço de projeto, com a faixa junto da viga). `particao` 0: a malha de antes da D-2934."""
    monkeypatch.setattr(op, "FURO_NERVURADA", (op.FURO_NERVURADA[0], furo))
    lidos: dict = {}
    original = tu.ler

    def ler(proc, painel, *a):
        lidos[painel.nome] = original(proc, painel, *a)
        return [replace(t) for t in lidos[painel.nome]]
    monkeypatch.setattr(tu, "ler", ler)
    proj = op.projeto_lajes()
    proj.criterios.append(Criterio("grelha_nervurada_bi_particao_furos", particao, "edifício", proj.edificios[0].id))
    lp = _lajes(proj)["L5"]
    return lp, [t for t in lidos["L5"] if not t.nervura
                and t.u1 > 5.075 + 0.10 and t.u0 < 9.925 - 0.10]       # sem a aba de menos de 10 cm entre a viga e o furo


def _conferir_que_nada_se_perde(lp, trechos):
    """Todo trecho maciço com Md, Md⁻ ou V tem ao lado dele, na mesma direção e no meio dele, linhas que levam ao menos isso."""
    for t in trechos:
        meio = (t.u0 + t.u1) / 2
        perto = [n for n in lp.nervurada.nervuras[t.direcao] if abs(n.coord - t.coord) < 0.31
                 and (n.pontas[0] or 0) - 0.05 < meio < (n.pontas[1] or 99) + 0.05]
        assert max((n.md for n in perto), default=0) >= t.md - 1e-6, t
        assert max((n.v for n in perto), default=0) >= t.v - 1e-6, t
        if t.md_neg > 0.1 and 5.1 < t.u0 and t.u1 < 9.9:               # junto da viga é o negativo do apoio
            assert any(n.negativo is not None and n.md_neg >= t.md_neg - 1e-6 for n in perto), t


@pytest.mark.parametrize("caso", CASOS)
def test_furo_fora_do_caso_lido_calcula_com_aviso_e_sem_barra_nele(monkeypatch, caso):
    """Na malha das células; na da partição pelos furos (D-2934), `test_lajes_particao_bi_d2934`."""
    furo = [tuple(map(float, q)) for q in CASOS[caso]]
    lp, trechos = _malha_e_barras(monkeypatch, furo, 0.0)
    assert not lp.erro
    _conferir_que_nada_se_perde(lp, trechos)
    assert any("sem caso conferido (D-2616)" in a for a in lp.avisos)
    assert _barras_no_furo(lp, furo) == []
    for d in "xy":
        for n in lp.nervurada.nervuras[d]:
            assert n.arranjo.area >= n.as_necessaria - 1e-9
            if n.faixa:                                                # a mínima da tira que sobra, 0,15 %·b·h
                assert n.as_min == pytest.approx(0.0015 * n.faixa * 30 * 100, rel=1e-3)
    if caso == "estreita a faixa junto da viga":                       # da face da viga (5,075) ao furo (5,30): 22,5 cm
        n = lp.nervurada.nervuras["y"][0]
        assert n.faixa == pytest.approx(0.225, abs=1e-3) and n.pontas == (None, None)


def test_furo_a_poucos_centimetros_da_nervura(monkeypatch):
    """Furo de 6,70 a 8,00: a fôrma tira mais uma coluna de cubetas à esquerda. A malha não repete barra na moldura, e a tira de
    6,70 − 6,666 = 3,4 cm, em que não cabe barra, passa Md e V para a nervura inteira ao lado."""
    furo = _ret(6.7, 7.0, 8.0, 8.0)
    lp, trechos = _malha_e_barras(monkeypatch, furo)
    assert not lp.erro and _barras_no_furo(lp, furo) == []
    _conferir_que_nada_se_perde(lp, trechos)
    em_volta = sorted({round(t.coord, 3) for t in trechos if t.direcao == "x" and t.u0 < 7.5 < t.u1 and 5.6 < t.coord < 9.4})
    assert em_volta == [6.833, 8.167]                                  # nada em 6,891 nem em 8,110 dentro da moldura
    assert any(abs(t.b - 0.034) < 1e-3 and t.v > 1 for t in trechos)   # a tira fina existe e tem cortante
    assert all(n.faixa == 0 or n.faixa >= 0.06 for ns in lp.nervurada.nervuras.values() for n in ns)
    (antes, _depois) = _linhas(lp, "x", 7.195)
    assert antes.no_furo == (False, True) and antes.pontas[1] <= 6.7 - 0.025 + 1e-9


def test_fora_dos_furos_a_mao():
    furo = _ret(7, 7, 8, 8)
    assert mb.fora_dos_furos([furo], "x", 7.2, 0.05, 5.0, 7.5, 0.025) == (5.0, 6.975, False, True)
    assert mb.fora_dos_furos([furo], "x", 7.2, 0.05, 7.9, 10.0, 0.025) == (8.025, 10.0, True, False)
    assert mb.fora_dos_furos([furo], "x", 6.9, 0.05, 5.0, 10.0, 0.025) == (5.0, 10.0, False, False)
    assert mb.fora_dos_furos([furo], "x", 6.98, 0.05, 5.0, 10.0, 0.025) is None      # a largura das barras entra no furo
