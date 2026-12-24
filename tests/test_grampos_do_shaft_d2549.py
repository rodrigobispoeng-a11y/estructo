"""CT.10 (D-2549): o arranjo simplificado dos estribos junto dos shafts: um grampo só e nenhum cruzando outro. Oráculos à mão."""
from __future__ import annotations

import math
from types import SimpleNamespace as N

import pytest

from estructo.lajes import estribos_do_shaft as eds
from estructo.lajes import grampos_do_shaft as gs
from estructo.lajes import processamento as pl
from estructo.modelo import Criterio

E = eds.EPS
PAR = N(cobrimento=0.025, fck=30.0)
OP = eds.Opcoes(arranjo=eds.UM_GRAMPO)


def _processar(*criterios):
    from tools import sonda_trelicada_shaft_tqs as so
    proj = so.projeto()
    ed = proj.edificios[0]
    proj.criterios += [Criterio(c, v, "edifício", ed.id) for c, v in criterios]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    res = pl.processar_pavimento(proj, ed, pav.id)
    return ed, pav, res, {x.nome: x for x in res.lajes.values()}


@pytest.fixture(scope="module")
def piso():
    return _processar()


@pytest.fixture(scope="module")
def piso_norma():
    return _processar(("lajes_trelicada_estribo_espacamento", eds.PELA_NORMA))


def _grampos(f):
    """Os segmentos (x0, y0, x1, y1) da planta, refeitos aqui a partir do início, do espaçamento e da quantidade."""
    e, c, meia = f.estribo, f.coords[0], f.faixa / 2 - 0.025
    us = [min(e.inicio, e.fim) + (i + 0.5) * e.s for i in range(e.quantidade)]
    return [(u, c - meia, u, c + meia) if f.direcao == "x" else (c - meia, u, c + meia, u) for u in us]


@pytest.mark.parametrize("caso", ["piso", "piso_norma"])
def test_nenhum_grampo_cruza_outro(caso, request):
    lajes = request.getfixturevalue(caso)[3]
    for lp in lajes.values():
        for f in lp.estribos_do_shaft:
            for g in lp.estribos_do_shaft:
                if (f.direcao, g.direcao) != ("x", "y"):
                    continue
                for x0, y0, _x, y1 in _grampos(f):
                    for a0, b0, a1, _b in _grampos(g):
                        assert not (a0 - 0.01 < x0 < a1 + 0.01 and y0 - 0.01 < b0 < y1 + 0.01), (lp.nome, f.coords, g.coords)
        assert not [a for a in lp.avisos if "se cruzam" in a or "VRd1" in a or "grampos não bastam" in a]


def test_um_grampo_so(piso):
    fs = [f for lp in piso[3].values() for f in lp.estribos_do_shaft]
    assert {(f.estribo.phi, f.estribo.ramos, round(f.estribo.s, 3), f.estribo.base_cm) for f in fs} == {(8.0, 1, 0.10, 4)}
    assert {(f.direcao, f.estribo.altura_cm) for f in fs} == {("x", 11), ("y", 8)}          # só a perna muda, com a altura da peça
    # uma linha por barra: nunca mais linhas do que cabem a 4 cm uma da outra
    assert all(f.estribo.linhas <= 1 + math.floor((f.faixa - 0.05) / 0.04 + 1e-6) for f in fs)


@pytest.mark.parametrize("caso", ["piso", "piso_norma"])
def test_todo_cortante_acima_de_vrd1_tem_grampo_que_basta(caso, request):
    """Cada estação da grelha, nas tiras, vigotas e transversais armadas, com V > VRd1 da peça tem um jogo (da própria peça, ou o da
    transversal que a cruza) a menos de meio espaçamento, e ele resiste. À mão, 17.4.2.2: Vc = 0,6·fctd·b·d, Vsw = Asw/s·0,9·d·fywd,
    fctd = 0,21·30^(2/3)/1,4 = 1,448 MPa, fywd = 250 (h 13) ou 259,25 MPa (h 16). No cruzamento, a raiz da soma dos quadrados de V/(b·d)."""
    fctd = 0.21 * 30 ** (2 / 3) / 1.4 * 1e3
    _ed, _pav, res, lajes = request.getfixturevalue(caso)
    vistos = 0
    for lp in lajes.values():
        fs = lp.estribos_do_shaft

        def tensao(f):                                # kN/m² que o jogo resiste
            e, d = f.estribo, (0.13 if f.direcao == "x" else 0.10)
            asw = e.linhas * e.ramos * math.pi * (e.phi / 1000) ** 2 / 4 / e.s
            return 0.6 * fctd + asw * 0.9 * (259250.0 if f.direcao == "x" else 250000.0) / f.faixa

        def alcanca(f, x, y):
            u, t = (x, y) if f.direcao == "x" else (y, x)
            u0, u1 = sorted((f.estribo.inicio, f.estribo.fim))
            return u0 - 0.055 <= u <= u1 + 0.055 and abs(t - f.coords[0]) <= f.faixa / 2 + 0.055
        pecas = [(v.linha_grelha, 0.09, v.vrd1, v.trecho) for v in lp.trelicada.vigotas if v.estribada]
        for q in eds.linhas(res.grelha, lp.laje_id, "x"):
            for c, b, r1, trecho in pecas:
                if abs(q.coord - c) > 2e-3 or trecho is None or abs(q.b - b) > 1e-3:
                    continue
                for u, v in q.perfil:
                    if trecho[0] + 0.14 < u < trecho[1] - 0.001 and v > r1 + 0.01:
                        perto = [f for f in fs if alcanca(f, u, q.coord)]
                        assert perto, (lp.nome, q.coord, u, v)
                        assert max(map(tensao, perto)) >= v / (b * 0.13) - 1.0
                        vistos += 1
        for f in fs:
            e, d = f.estribo, (0.13 if f.direcao == "x" else 0.10)
            assert e.ok and e.vsd <= tensao(f) * f.faixa * d * 1.03          # d da vigota, 13,1 a 13,2 cm
    assert vistos >= 6


def test_cruzamento_a_mao():
    """Vigota de 9 × 16 (d 13) em y = 2,00 com V = 20 kN de x = 0,90 a 1,30 (VRd1 = 10) e transversal de 0,95 a 1,05 (b 10, h 13, d 10) de
    y = 1 a 3, com V = 12 kN de 1,90 a 2,10 (VRd1 = 8). Sobra para a vigota só de 1,05 a 1,30: 25 cm, 3 grampos c/10, o primeiro a 5 cm
    da face dela (1,10, 1,20 e 1,30); os 5 cm antes da transversal ficam para ela. A transversal: v = 20/(0,09·0,13) = 1709 kN/m²; V = raiz(12² +
    (1709·0,10·0,10)²) = raiz(144 + 292,2) = 20,88 kN em 9 cm (1,955 a 2,045), dentro do trecho de 20 cm dela: 2 grampos. Vc =
    0,6·1448·0,10·0,10 = 8,69; Asw/s = 12,19/(0,9·0,10·250·10³) = 5,42 cm²/m > ø 8 c/10 (5,03): 2 linhas."""
    t = gs.Transversal(0.95, 1.05, 1.0, 3.0)
    cruz: list = []
    perfil = [(0.5, 5.0), (0.9 - E, 5.0), (0.9 + E, 20.0), (1.3 - E, 20.0), (1.3 + E, 5.0), (2.0, 5.0)]
    (f,), avisos = eds.estribar("x", 2.0, 0.09, 0.16, 0.13, 10.0, (1, 8.0), perfil, (0.5, 2.0), PAR, OP, True, [t], cruz)
    e = f.estribo
    assert not avisos and [round(e.inicio + (i + 0.5) * e.s, 3) for i in range(e.quantidade)] == [1.1, 1.2, 1.3]
    assert len(cruz) == 1 and cruz[0].tensao == pytest.approx(1709.4, abs=0.1) and (cruz[0].u0, cruz[0].u1) == (1.955, 2.045)
    outro = [(1.0, 5.0), (1.9 - E, 5.0), (1.9 + E, 12.0), (2.1 - E, 12.0), (2.1 + E, 5.0), (3.0, 5.0)]
    (g,), avisos = eds.estribar("y", 1.0, 0.10, 0.13, 0.10, 8.0, (2, 8.0), outro, (1.0, 3.0), PAR, OP, cruzamentos=cruz, faixa=(0.95, 1.05))
    e = g.estribo
    assert not avisos and e.vsd == pytest.approx(20.88, abs=0.01) and e.asw_calc == pytest.approx(5.42, abs=0.02)
    assert (e.linhas, e.quantidade, e.inicio) == (2, 2, pytest.approx(1.9, abs=1e-4))
    assert not gs.cruzados([f, g], 0.025)


def test_transversal_que_nao_alcanca_a_faixa_toda_nao_leva():
    """Tira de 30 cm (1,85 a 2,15): a transversal que acaba no eixo dela deixaria 15 cm sem grampo, e a tira fica com os dela."""
    zonas = [(0.9, 1.1, 20.0)]
    fora, cruz = gs.separar(2.0, 0.30, 0.13, zonas, (0.5, 2.0), [gs.Transversal(0.95, 1.05, 2.0, 3.0)], 0.10)
    assert not cruz and [z[:3] for z in fora] == zonas
    fora, cruz = gs.separar(2.0, 0.30, 0.13, zonas, (0.5, 2.0), [gs.Transversal(0.95, 1.05, 1.0, 3.0)], 0.10)
    assert len(cruz) == 1 and not fora                 # sobram 5 cm de cada lado, a meio espaçamento


def test_cruzados_ve_o_cruzamento():
    """O do shaft A2 no arranjo do TQS: tira em y = 3,1075 (b 18,5) com o grampo em x = 6,879, e transversal em x = 6,90 (b 19,9) com um
    em y = 3,139."""
    f = N(direcao="x", coords=[3.1075], faixa=0.185, estribo=N(inicio=6.789, fim=6.969, s=0.18))
    g = N(direcao="y", coords=[6.90], faixa=0.199, estribo=N(inicio=2.899, fim=3.379, s=0.16))
    assert gs.cruzados([f, g], 0.025) == [(f, g)]
    g.estribo = N(inicio=3.30, fim=3.62, s=0.16)
    assert not gs.cruzados([f, g], 0.025)


def test_planta_com_dois_detalhes(piso):
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import documento as dd
    ed, pav, _res, lajes = piso
    lps = [lajes[n] for n in sorted(lajes)]
    planta = ld.documento(ed, pav, lps, ld.CISALHAMENTO)
    assert not dd.validar(planta)
    textos = [o.anotacao.texto for o in planta.objetos if o.anotacao is not None]
    detalhes = [t for t in textos if " C/" in t and " C=" in t]
    faixas = [f for lp in lps for f in lp.estribos_do_shaft]
    assert len(detalhes) == 2 and sum(int(t.split()[0]) for t in detalhes) == sum(f.quantidade for f in faixas)
    # os símbolos «2x3» somam os mesmos grampos, também quando dois jogos vizinhos levam um só
    vezes = [t.split("x") for t in textos if t.replace("x", "").isdigit() and "x" in t]
    assert sum(int(a or 1) * int(b) for a, b in vezes) == sum(f.quantidade for f in faixas) and len(vezes) < len(faixas)


def test_memoria_diz_o_arranjo(piso):
    from estructo.lajes import memoria as ml
    texto = ml.texto(ml.memoria_trelicada(piso[3]["L5"]))
    assert "um grampo só (D-2549)" in texto and "resultante" in texto and "rever pela norma" in texto
