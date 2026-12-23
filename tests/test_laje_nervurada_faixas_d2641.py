"""VI.11e3o (D-2641, D-2642): positivo das nervuras da bidirecional igualado por faixa de nervuras e mínima do negativo, como o TQS V25.

Oráculo: FOR0003.FAP e FOR0003.FAN (Piso 1) dos modelos-padrão EST-OP-LAJES e EST-OP-GEOMETRIA-2. O FAP guarda o momento de cada nervura e
o da faixa que as iguala; aqui em kN·m por nervura = Mk (tf·m/m) × 0,1605 m × 1,4 × 9,80665. À mão, com %M1 = 0,80 e o menor valor da
média lido no TQS (7,611 kN·m em x):
- L1 em x: (5 × 7,611 + 7,941) / 6 = 7,666; 0,80 × 7,941 = 6,35: vale a média, 7,666;
- laje lisa em x: 0,80 × 20,600 = 16,480, acima da média (11,8).
"""
from __future__ import annotations

import pytest

import tools.obra_padrao_lajes_tqs as op
from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fxs
from estructo.lajes import memoria as me
from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from estructo.lajes import trelicada as tl
from estructo.modelo import Criterio

L1_X = [5.872, 5.260, 5.241, 5.805, 6.805, 7.941]
LISA_X = [7.683, 7.292, 7.551, 8.665, 10.844, 13.949, 17.480, 20.600]
AS_FAP = {"x": 0.8202, "y": 0.8520}


def _lajes(proj, **criterios):
    ed = proj.edificios[0]
    proj.criterios += [Criterio(k, v, "edifício", ed.id) for k, v in criterios.items()]
    return {lp.nome: lp for lp in pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()}


@pytest.fixture(scope="module")
def lajes():
    return _lajes(op.projeto_lajes(), lajes_altura_util_camadas_tqs=True)       # o d do TQS, padrão do app (D-2463)


def _internas(lp, d):
    return [n for n in lp.nervurada.nervuras[d] if not n.faixa]


def _agrupar(valores, piso, chaves=None, passo=0.61):
    linhas = [(i, i * passo, m, (chaves or [None] * len(valores))[i]) for i, m in enumerate(valores)]
    return nv.agrupar_nervuras(linhas, "x", 0.61, 0.80, 0.30, fxs.DEMAIS_MEDIA, piso)


@pytest.mark.parametrize("valores, piso, esperado", [(L1_X, 7.611, 7.666), (LISA_X, 7.611, 16.480), ([7.973, 6.653], 7.603, 7.788)])
def test_regra_com_os_momentos_do_proprio_tqs(valores, piso, esperado):
    ((ids, g),) = _agrupar(valores, piso)
    assert ids == list(range(len(valores)))
    assert {round(nv.md_da_nervura(g, f.coord), 6) for f in g.faixas} == {round(nv.md_da_nervura(g, 0.0), 6)}
    assert nv.md_da_nervura(g, 0.0) == pytest.approx(esperado, rel=2e-4)


def test_pico_isolado_fica_com_o_maximo():
    """À mão: 5 nervuras de 10 e uma de 30: média 13,33, 0,80 × 30 = 24, limite 24 × 1,30 = 31,2 > 30: todas com 24. Com %M2 = 0,05 o limite é
    25,2: a do pico leva 30 e as outras 24, que vão a M̄."""
    ((_i, g),) = _agrupar([10, 10, 30, 10, 10, 10], 5.0)
    assert [nv.md_da_nervura(g, f.coord) for f in g.faixas] == pytest.approx([24.0] * 6)
    linhas = [(i, i * 0.61, m, None) for i, m in enumerate([10, 10, 30, 10, 10, 10])]
    ((_i, g),) = nv.agrupar_nervuras(linhas, "x", 0.61, 0.80, 0.05, fxs.DEMAIS_MEDIA, 5.0)
    assert [nv.md_da_nervura(g, f.coord) for f in g.faixas] == pytest.approx([24.0, 24.0, 30.0, 24.0, 24.0, 24.0])


def test_faixas_separadas_pelo_trecho_e_pela_distancia():
    grupos = _agrupar([5, 5, 5, 5], 1.0, chaves=["a", "b", "b", "a"])
    assert [ids for ids, _g in grupos] == [[0], [1, 2], [3]]
    assert [ids for ids, _g in _agrupar([5, 5], 1.0, passo=1.22)] == [[0], [1]]


def test_aco_das_lajes_sem_furo_como_o_fap(lajes):
    for nome in ("L1", "L2", "L3", "L4", "L6"):
        for d in "xy":
            ns = _internas(lajes[nome], d)
            assert len(ns) == 6
            for n in ns:
                assert n.as_necessaria == pytest.approx(AS_FAP[d], rel=0.01), (nome, d, n.coord)
                assert n.arranjo.area >= n.as_necessaria


def test_momento_de_cada_nervura_como_o_fap(lajes):
    assert [n.md_proprio for n in _internas(lajes["L1"], "x")] == pytest.approx(L1_X, rel=0.01)
    assert {len(n.grupo.faixas) for n in _internas(lajes["L1"], "x")} == {6}


def test_faixa_junto_da_viga_com_o_momento_dela(lajes):
    """FAP: 2,1051 e 2,6023 tf·m/m em 37,2 cm = 10,75 e 13,29 kN·m; sem entrar na média das nervuras."""
    bordas = [n for n in lajes["L1"].nervurada.nervuras["x"] if n.faixa]
    assert [n.md for n in bordas] == pytest.approx([10.75, 13.29], rel=0.01)
    assert all(n.grupo is None for n in bordas)


def test_laje_com_furo_agrupa_so_as_nervuras_inteiras_vizinhas(lajes):
    ns = _internas(lajes["L5"], "y")
    assert all(len(n.grupo.faixas) == 2 for n in ns)
    for n in ns:
        assert n.as_necessaria == pytest.approx(AS_FAP["y"], rel=0.01)


def test_criterio_desligado_volta_a_media_com_todas_as_linhas():
    antes = _lajes(op.projeto_lajes(), lajes_nervurada_faixas_tqs=False)["L1"]
    ns = _internas(antes, "x")
    assert all(n.grupo is None for n in ns)
    assert max(n.as_necessaria for n in ns) > 1.25 * AS_FAP["x"]


def test_laje_lisa_as_que_cruzam_o_capitel(monkeypatch):
    """FAP do EST-OP-GEOMETRIA-2: em y uma faixa só, 28 nervuras; em x três faixas de 8, 2 e 8, as duas do meio cruzando os capitéis. O
    Estructo soma às vizinhas o momento da linha do pilar, por isso fica até 11 % acima, nunca abaixo."""
    from tools.obra_padrao_geo_tqs import projeto_geometria
    negativo = tl.negativo                     # o negativo das bordas não cabe com os critérios padrão e pararia a laje
    monkeypatch.setattr(tl, "negativo", lambda painel, lado, d, m, *r, **k: negativo(painel, lado, d, min(m, 1.0), *r, **k))
    lp = _lajes(projeto_geometria())["L1"]
    assert {len(n.grupo.faixas) for n in _internas(lp, "y")} == {28}
    em_x = _internas(lp, "x")
    assert [len(n.grupo.faixas) for n in em_x] == [8] * 8 + [2] * 2 + [8] * 8
    for n in _internas(lp, "y"):
        assert 1.0 - 0.005 <= n.md / 15.417 < 1.12
    for n, tqs in zip(em_x, [16.480] * 8 + [22.489] * 2 + [16.628] * 8):
        assert 1.0 - 0.005 <= n.md / tqs < 1.12


def test_memoria_explica_a_faixa(lajes):
    texto = "\n".join(q for it in me.memoria_laje(lajes["L1"]) for q in it.linhas)
    assert "faixa de 6 nervuras" in texto and "D-2641" in texto and "agrupamento %M1/%M2 (D-444)" not in texto


# --- D-2642: a mínima do negativo ------------------------------------------------------------------------------------------------------
# FOR0003.FAN, nas quatro bordas de viga e nas continuidades: cm² por nervura, com d = 27,18 e 26,18 cm (ø6,3)
AS_FAN = {"x": 1.4763, "y": 1.5400}


def test_md_minimo_do_negativo_a_mao():
    """Seção T 16,05 × 30 com mesa 61 × 5: A = 706,25 cm²; 11,02 cm do topo ao CG; I = 60.523 cm⁴; W de cima = 5.491 cm³; fctk,sup =
    0,39 · 30^⅔ = 3,765 MPa; Md,mín = 0,8 · 5.491 · 0,3765 = 1.654 kN·cm = 16,54 kN·m (o de baixo, 9,61)."""
    b, bf, h, hf = 0.1605, 0.61, 0.30, 0.05
    a = b * h + (bf - b) * hf
    y = (b * h * h / 2 + (bf - b) * hf * hf / 2) / a
    i = b * h**3 / 12 + b * h * (h / 2 - y) ** 2 + (bf - b) * hf**3 / 12 + (bf - b) * hf * (y - hf / 2) ** 2
    md = 0.8 * i / y * 0.39 * 30 ** (2 / 3) * 1000
    sec = nv.SecaoNervura("x", 0.1255, 0.1255, h, hf, bf, bf, 0.0, bw_minima=b)
    assert md == pytest.approx(16.54, abs=0.005)
    assert nv.md_minimo(sec, 30.0, negativo=True) == pytest.approx(md, rel=1e-3)
    assert nv.md_minimo(sec, 30.0) == pytest.approx(md * y / (h - y), rel=1e-3)


def _de_cima(lajes, papel):
    return [c for lp in lajes.values() for c in lp.dimensionamento.camadas if c.papel == papel]


@pytest.mark.usefixtures("negativo_do_lado_antes_d2643")
def test_minima_do_negativo_como_o_fan():
    lajes = _lajes(op.projeto_lajes(), lajes_altura_util_camadas_tqs=True)
    bordas = _de_cima(lajes, dm.NEGATIVA_BORDA)
    assert len(bordas) == 10
    for c in bordas:
        assert c.bitola == 6.3 and c.as_necessaria * 0.61 == pytest.approx(AS_FAN[c.direcao], rel=0.003), (c.lado, c.direcao)
        assert c.as_efetiva >= c.as_necessaria
    continuidade = _de_cima(lajes, dm.NEGATIVA_CONTINUIDADE)
    assert len(continuidade) == 7
    for c in continuidade:                  # ø8: d 0,85 mm menor
        assert c.as_min * 0.61 == pytest.approx(AS_FAN[c.direcao], rel=0.005)


def _negativo(sec, par, minimas=()):
    return tl.negativo(None, "x1", "x", 0.0, sec, par, borda=False, papel=dm.NEGATIVA_CONTINUIDADE, minimas=minimas)


def test_minima_entre_nervuras_de_secoes_diferentes():
    """Cada nervura com a seção e o intereixo dela, e a maior por metro; a de 60 cm de altura não é posta na de 30."""
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025, camadas_tqs=True)

    def vigota(h, intereixo, bw=0.1255):
        s = nv.SecaoNervura("x", bw, bw, h, 0.05, intereixo, intereixo, 0.05 + bw * (h - 0.05) / intereixo)
        return nv.replace(s, md_min_negativo=nv.md_minimo(s, 30.0, negativo=True)).como_vigota()
    baixa, alta, larga = vigota(0.30, 0.61), vigota(0.60, 0.61), vigota(0.25, 0.90)
    sozinha = [_negativo(s, par).as_min for s in (baixa, alta, larga)]
    assert _negativo(baixa, par, [baixa, alta]).as_min == pytest.approx(max(sozinha[:2]), rel=0.01)
    assert _negativo(larga, par, [baixa, larga]).as_min >= max(sozinha[0], sozinha[2]) * 0.99


def test_capa_grossa_fica_com_a_tabela_19_1():
    """Nervura 8 × 20 a cada 80 cm com capa de 10: Ac = 0,10 + 0,08 · 0,10 / 0,80 = 0,11 m²/m; 0,15 % = 1,65 cm²/m, acima do Md,mín (1,37)."""
    s = nv.SecaoNervura("x", 0.08, 0.08, 0.20, 0.10, 0.80, 0.80, 0.11)
    s = nv.replace(s, md_min_negativo=nv.md_minimo(s, 30.0, negativo=True)).como_vigota()
    c = _negativo(s, dm.ParametrosLaje(fck=30.0, cobrimento=0.025))
    assert c.as_min == pytest.approx(1.65) and "Tabela 19.1" in c.regra_min


def test_vizinha_mais_alta_nao_recusa_a_laje():
    """Revisão: L2 com 60 cm de fôrma. Antes, o Md,mín dela ia para a nervura de 30 da L1 e recusava as duas."""
    import dataclasses
    proj = op.projeto_lajes()
    laje = next(x for x in proj.edificios[0].pavimentos[1].lajes if x.nome == "L2")
    laje.nervura = dataclasses.replace(laje.nervura, forma=dataclasses.replace(laje.nervura.forma, altura=0.60))
    lps = _lajes(proj)
    assert not lps["L1"].erro and not lps["L2"].erro


def test_borda_livre_fica_fora_da_media():
    """Laje lisa sem viga, em x: a linha da borda cai a 2 cm do eixo da nervura de fora e não entra na média das de dentro."""
    from tests.test_laje_lisa_sem_viga import sem_viga
    proj, ed, cob = sem_viga(faixa=0.0, cap=0.8)
    lp = pl.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    assert lp.erro is None
    for d in "xy":
        ns = lp.nervurada.nervuras[d]
        eixos = nv.eixos_das_nervuras(cob.lajes[0].nervura, d, lp.nervurada.secoes[d].intereixo)
        for n in ns:
            if n.coord < eixos[0] + 0.1 or n.coord > eixos[-1] - 0.1:
                assert n.grupo is None and n.md == n.md_proprio


def test_minima_do_negativo_desligada_volta_a_tabela_19_1():
    (c, *_r) = _de_cima({"L1": _lajes(op.projeto_lajes(), lajes_nervurada_md_min_negativo=False)["L1"]}, dm.NEGATIVA_BORDA)
    assert c.as_min == pytest.approx(1.16, rel=0.01) and "Tabela 19.1" in c.regra_min
