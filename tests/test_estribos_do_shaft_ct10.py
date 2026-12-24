"""CT.10 (D-2546): estribos da treliçada junto dos shafts onde V > VRd1, e a grelha dali como a do TQS.

Oráculos: o .GRE, o .RSX e o .FAT do EST-OP-TRE-SHAFT (TQS V26.8.42, Piso 1, 23/12/2026) e contas à mão."""
from __future__ import annotations

import math
from types import SimpleNamespace as N

import pytest

from estructo.lajes import estribos_do_shaft as eds
from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from estructo.lajes import trelicada as tl
from estructo.modelo import Criterio

CHAVE = "lajes_trelicada_estribo_shaft"
ARRANJO = "lajes_trelicada_estribo_arranjo"         # aqui, o do TQS; o padrão (D-2549) está em test_grampos_do_shaft_d2549.py


def _processar(*criterios):
    from tools import sonda_trelicada_shaft_tqs as so
    proj = so.projeto()
    ed = proj.edificios[0]
    proj.criterios += [Criterio(c, v, "edifício", ed.id) for c, v in ((ARRANJO, eds.POR_TRECHO), *criterios)]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    res = pl.processar_pavimento(proj, ed, pav.id)
    return ed, pav, res, {x.nome: x for x in res.lajes.values()}


@pytest.fixture(scope="module")
def piso():
    return _processar()


# as linhas transversais (em y) junto do shaft no .GRE: laje → [(x, b em cm)]; as da calha (T) com 9
GRE_Y = {"L2": [(6.92, 9.0), (6.982, 3.5), (8.018, 3.5), (8.08, 9.0)], "L3": [(13.66, 9.0), (13.752, 9.5)],
         "L4": [(0.76, 9.0), (0.902, 19.5), (1.34, 9.0), (1.442, 11.5), (1.688, 37.5), (1.92, 9.0)],
         "L5": [(6.92, 9.0), (7.032, 13.5), (7.15, 10.0), (7.85, 10.0), (7.968, 13.5), (8.08, 9.0)]}


@pytest.mark.parametrize("nome", sorted(GRE_Y))
def test_transversais_junto_do_shaft_como_no_gre(piso, nome):
    _ed, _pav, res, lajes = piso
    ls = eds.linhas(res.grelha, lajes[nome].laje_id, "y")
    for x, b in GRE_Y[nome]:
        assert any(abs(q.coord - x) < 0.004 and abs(q.b * 100 - b) < 0.35 for q in ls), (x, b)


# cortante de ELU da barra mais carregada no .RSX (1,4 · V), kN: (laje, direção, eixo, de, até, V)
RSX = [("L3", "y", 13.66, 1.50, 1.61, 17.45), ("L3", "y", 13.752, 1.50, 1.61, 17.02), ("L3", "x", 3.308, 13.66, 13.75, 24.13),
       ("L4", "y", 1.34, 6.61, 6.87, 18.13), ("L4", "y", 1.688, 6.87, 6.97, 23.1), ("L4", "y", 1.92, 7.96, 8.11, 17.17),
       ("L5", "x", 7.117, 7.03, 7.15, 20.26), ("L5", "x", 7.862, 7.85, 7.97, 18.90), ("L5", "x", 6.99, 7.03, 7.15, 13.80),
       ("L5", "y", 7.15, 6.99, 7.12, 11.01), ("L2", "x", 1.87, 6.84, 6.92, 15.24)]


@pytest.mark.parametrize("caso", RSX, ids=lambda c: f"{c[0]}-{c[2]}")
def test_cortante_das_barras_perto_do_tqs(piso, caso):
    """A menos de 20 % do TQS (antes, com a nervura do shaft solta nas pontas, de um décimo ao dobro)."""
    nome, d, eixo, u0, u1, v = caso
    ls = [q for q in eds.linhas(piso[2].grelha, piso[3][nome].laje_id, d) if abs(q.coord - eixo) < 0.006]
    nosso = max(vv for q in ls for u, vv in q.perfil if u0 - 0.01 <= u <= u1 + 0.01)
    assert nosso == pytest.approx(v, rel=0.20)


# trechos do .FAT com V bem acima de VRd1 (fora os que só passam porque o VRd1 do TQS não usa a armadura adotada, D-2546)
FAT = [("L2", "x", 1.87, 6.84, 6.92), ("L2", "x", 1.87, 8.08, 8.16), ("L2", "y", 6.92, 1.50, 1.61), ("L2", "y", 6.982, 2.96, 3.46),
       ("L3", "x", 1.50, 13.66, 13.75), ("L3", "x", 1.611, 13.66, 13.75), ("L3", "x", 3.308, 13.66, 13.75),
       ("L3", "x", 3.46, 13.66, 13.75), ("L3", "y", 13.66, 1.50, 1.61), ("L3", "y", 13.66, 1.73, 1.87), ("L3", "y", 13.66, 3.11, 3.46),
       ("L3", "y", 13.752, 1.50, 1.61), ("L3", "y", 13.752, 3.11, 3.46), ("L3", "y", 13.08, 1.50, 1.61),
       ("L4", "x", 6.87, 0.76, 0.90), ("L4", "x", 6.87, 1.34, 1.44), ("L4", "x", 7.963, 0.76, 0.90), ("L4", "x", 7.963, 1.69, 1.92),
       ("L4", "x", 8.11, 0.76, 0.90), ("L4", "y", 0.76, 6.87, 7.02), ("L4", "y", 0.76, 7.96, 8.11), ("L4", "y", 1.34, 6.61, 6.87),
       ("L4", "y", 1.34, 8.11, 8.31), ("L4", "y", 1.92, 6.50, 6.61), ("L4", "y", 1.92, 6.87, 7.02), ("L4", "y", 1.92, 7.96, 8.11),
       ("L4", "y", 1.92, 8.31, 8.46), ("L4", "y", 0.902, 7.96, 8.11),
       ("L5", "x", 6.99, 7.03, 7.15), ("L5", "x", 7.117, 7.85, 7.97), ("L5", "x", 7.48, 6.92, 7.15), ("L5", "x", 7.862, 7.03, 7.15),
       ("L5", "x", 7.97, 7.85, 7.97), ("L5", "y", 7.15, 6.99, 7.12), ("L5", "y", 7.85, 7.86, 7.97),
       ("L6", "x", 6.50, 11.59, 11.84), ("L6", "x", 6.50, 13.16, 13.41), ("L6", "y", 11.34, 6.50, 6.57)]


def test_estribos_onde_o_tqs_marca(piso):
    for nome, d, eixo, u0, u1 in FAT:
        assert any(f.direcao == d and abs(f.coords[0] - eixo) <= f.faixa / 2 + 0.005 and min(f.estribo.inicio, f.estribo.fim) < u1
                   and max(f.estribo.inicio, f.estribo.fim) > u0 for f in piso[3][nome].estribos_do_shaft), (nome, d, eixo)
    # e nenhum longe do shaft: a laje sem shaft não leva, e os das outras ficam a menos de 0,90 m dele
    assert not piso[3]["L1"].estribos_do_shaft
    for lp in piso[3].values():
        for f in lp.estribos_do_shaft:
            u, c = (f.estribo.inicio + f.estribo.fim) / 2, f.coords[0]
            x, y = (u, c) if f.direcao == "x" else (c, u)
            v = lp.vazios_laje[0]
            fora = [max(min(q[k] for q in v) - w, w - max(q[k] for q in v), 0.0) for k, w in ((0, x), (1, y))]
            assert math.hypot(*fora) < 0.90


@pytest.fixture(scope="module")
def piso_norma():
    return _processar(("lajes_trelicada_estribo_espacamento", eds.PELA_NORMA))


@pytest.mark.parametrize("caso", ["piso", "piso_norma"])
def test_cada_estribo_resiste_ao_cortante_da_grelha(caso, request):
    """À mão, 17.4.2.2 (modelo I) com o fywd da 19.4.2: Vc = 0,6·fctd·b·d; Vsw = Asw/s·0,9·d·fywd ≥ VSd − Vc; Asw/s ≥ ρsw,mín·b com
    fywk = 500; s ≤ 0,6·d (18.3.3.2) pelo critério da norma e de 10 a 20 cm como o TQS (D-2548; menos só para caber na peça). VSd ≥ o V de cada barra da grelha que o jogo cobre. fck 30: fctd = 0,7·0,3·30^(2/3)/1,4 = 1,448
    MPa e fctm = 2,896; h 16 → fywd = 250 + 185·0,01/0,20 = 259 MPa; h 13 → 250."""
    fctd, fctm = 0.21 * 30 ** (2 / 3) / 1.4 * 1e3, 0.3 * 30 ** (2 / 3)
    _ed, _pav, res, lajes = request.getfixturevalue(caso)
    total = 0
    for lp in lajes.values():
        ls = {d: eds.linhas(res.grelha, lp.laje_id, d) for d in ("x", "y")}
        vigotas = {round(v.coord, 3) for v in lp.trelicada.vigotas}
        for f in lp.estribos_do_shaft:
            e, b, c = f.estribo, f.faixa, f.coords[0]
            h = 0.16 if f.direcao == "x" else 0.13
            d = h - 0.025 - (lp.trelicada.trelica.phi_inferior / 2000 if f.direcao == "x" and round(c, 3) in vigotas and abs(b - 0.09) < 1e-6
                             else 0.005)
            asw = e.linhas * e.ramos * math.pi * (e.phi / 1000) ** 2 / 4 / e.s                       # m²/m
            fywd = (259.25 if h == 0.16 else 250.0) * 1e3
            assert 0.6 * fctd * b * d + asw * 0.9 * d * fywd >= e.vsd - 1e-6
            assert asw >= 0.2 * fctm / 500 * b - 1e-9
            assert e.s <= (0.20 if e.como_tqs else 0.6 * d) + 1e-9
            assert e.como_tqs == (caso == "piso") or e.vsd > 18.13             # acima do maior VSd do .FET, a norma
            assert not e.como_tqs or e.s >= 0.10 - 1e-9 or e.pecas
            assert e.altura_cm == (11 if h == 0.16 else 8)
            u0, u1 = sorted((e.inicio, e.fim))
            if e.como_tqs:                  # meio espaçamento de cada lado pode passar da ponta da peça: do 1º ao último estribo
                u0, u1 = u0 + e.s / 2 - 0.02, u1 - e.s / 2 + 0.02
            dentro = [v for q in ls[f.direcao] if abs(q.coord - c) < b / 2 for u, v in q.perfil if u0 + 0.01 < u < u1 - 0.01]
            assert e.vsd >= max(dentro, default=0.0) - 1e-6
            assert e.ok and not e.avisos
            total += f.quantidade
    assert total > (100 if caso == "piso_norma" else 60)
    # nada fica por resolver: nenhum aviso de cortante nas seis lajes
    assert not [a for lp in lajes.values() for a in lp.avisos if "VRd1" in a]
    assert all(v.cortante_ok for lp in lajes.values() for v in lp.trelicada.vigotas)


def test_um_trecho_a_mao():
    """Faixa de 20 × 16 cm, d = 13 cm, fck 25, V = 30 kN de u = 1,00 a 1,40 e 10 kN depois; VRd1 = 15.
    fctd = 1,282 MPa: Vc = 0,6·1,282·0,20·0,13·1000 = 20,0 kN; Vsw = 10,0 kN; ø 5 (fywk 600 → manda o fywd da 19.4.2, 259 MPa):
    Asw/s = 10,0/(0,9·0,13·259,25·10³) = 3,29 cm²/m; ρsw,mín = 0,2·2,565/fywk. smáx = 0,6·13 = 7,8 → 7 cm. Entre ramos, até d = 13 cm (VSd ≤ 0,2·VRd2 = 22,6? não: 0,6·d = 7,8 cm):
    três barras, três grampos: 3·0,196/0,07 = 8,4 cm²/m ≥ 3,29. Do começo a s/2: teto((0,40 − 0,035)/0,07) + 1 = 7 estribos."""
    par = N(cobrimento=0.025, fck=25.0)
    e = eds.EPS
    perfil = [(1.0 + e, 30.0), (1.4 - e, 30.0), (1.4 + e, 10.0), (2.0 - e, 10.0)]
    (f,), avisos = eds.estribar("x", 5.0, 0.20, 0.16, 0.13, 15.0, (3, 8.0), perfil, (1.0, 2.0), par, eds.Opcoes(espacamento=eds.PELA_NORMA))
    assert not avisos
    assert (f.direcao, f.coords, f.faixa) == ("x", [5.0], 0.20)
    assert (f.estribo.inicio, f.estribo.fim) == (pytest.approx(1.0, abs=1e-4), pytest.approx(1.4, abs=1e-4))
    assert f.estribo.vc == pytest.approx(20.0, abs=0.05)
    assert f.estribo.asw_calc == pytest.approx(3.29, abs=0.03)
    assert (f.estribo.linhas, f.estribo.ramos, f.estribo.s, f.estribo.quantidade) == (3, 1, pytest.approx(0.07), 7)


# FOR0003.FAT e .FET do EST-OP-TRE-SHAFT no TQS V26.8: (b cm, h cm, VSd kN) → (ø, s cm, ramos)
FET = [((9.0, 13, 6.40), (5.0, 18, 1)), ((9.5, 13, 7.69), (5.0, 16, 1)), ((7.5, 13, 7.43), (5.0, 20, 1)), ((10.0, 13, 10.93), (5.0, 16, 1)),
       ((9.0, 13, 11.28), (5.0, 14, 1)), ((9.0, 13, 11.45), (6.3, 20, 1)), ((9.0, 13, 12.30), (6.3, 16, 1)), ((9.0, 13, 14.12), (8.0, 18, 1)),
       ((9.0, 13, 14.80), (6.3, 10, 1)), ((9.0, 13, 17.45), (8.0, 12, 1)), ((9.0, 13, 18.13), (8.0, 10, 1)), ((3.5, 13, 9.77), (6.3, 10, 1)),
       ((13.5, 13, 12.80), (5.0, 20, 2)), ((19.5, 13, 15.16), (5.0, 16, 2)), ((9.0, 16, 13.65), (5.0, 18, 1)), ((9.0, 16, 14.28), (5.0, 14, 1)),
       ((7.5, 16, 14.55), (6.3, 16, 1)), ((12.25, 16, 15.46), (5.0, 20, 2)), ((16.5, 16, 20.26), (5.0, 20, 2)), ((20.5, 16, 24.13), (5.0, 16, 2))]


@pytest.mark.parametrize("peca,tqs", FET)
def test_bitola_espacamento_e_ramos_do_tqs(peca, tqs):
    """D-2548: a escolha do TQS em cada trecho, com o VSd dele e d = h − 2,7 cm (o d que ajusta os 112 trechos)."""
    b, h, v = peca
    p = N(direcao="x", faixa=b / 100, d=h / 100 - 0.027, vrd1=0.0, v=v, arranjo=N(n=1 if b < 10 else 2, phi=8.0), avisos=[], estribos=[], b_barras=0.0)
    nv.estribos_da_faixa(p, h / 100, [(0.0, v), (1.0, v)], (0.0, math.inf), 0.025, 30.0, como_tqs=True)
    (e,) = p.estribos
    assert (e.phi, round(e.s * 100), e.ramos) == tqs and e.ok and not e.avisos


def test_espacamento_do_tqs_a_mao():
    """b 9, h 13, d 10,3, fck 30, V = 14,12 kN. Vc = 0,6·1448·0,09·0,103 = 8,06 kN; Asw/s = 6,06/(0,9·0,103·250·10³) = 2,62 cm²/m. Bastam
    ø 6.3 C/10 (3,12) e ø 8 C/18 (2,79); ø 5 C/10 dá 1,96: fica o ø 8, a menor área. V = 40 kN: nem ø 8 C/10 (5,03) basta e avisa."""
    sec = nv.SecaoNervura("x", 0.09, 0.09, 0.13, 0.065, 0.09, 0.09, 0.13)
    e = nv.dimensionar_estribos(14.12, sec, 0.103, 30.0, 0.025, 1, como_tqs=True)
    assert e.asw_calc == pytest.approx(2.62, abs=0.01) and (e.phi, e.s) == (8.0, 0.18) and not e.avisos
    e = nv.dimensionar_estribos(40.0, sec, 0.103, 30.0, 0.025, 1, como_tqs=True)
    assert (e.phi, e.s) == (8.0, 0.10) and not e.ok and any("não bastam" in a for a in e.avisos)


def test_barras_de_baixo_quando_a_lista_do_tqs_nao_basta():
    """b 20, h 16, d 13, fck 30, 2 barras. Vc = 0,6·1448·0,20·0,13 = 22,6 kN; 2 ramos de ø 8 C/10 (10,05 cm²/m) resistem a mais
    10,05·10⁻⁴·0,9·0,13·259 250 = 30,5: até 53,1 kN ficam as 2 barras. V = 63: vale a norma, ramos a 0,6·d = 7,8 cm em 14,2 cm livres → 3."""
    par = N(cobrimento=0.025, fck=30.0)
    assert [eds.barras_dos_estribos(2, 0.20, 0.16, v, par, 8.0, True) for v in (52.0, 63.0)] == [2, 3]
    assert eds.barras_dos_estribos(2, 0.20, 0.16, 52.0, par, 8.0, False) == 3
    perfil = [(1.0, 63.0), (2.0, 63.0)]
    (f,), avisos = eds.estribar("x", 5.0, 0.20, 0.16, 0.13, 10.0, (3, 8.0), perfil, (1.0, 2.0), par, eds.Opcoes())
    assert not avisos and f.estribo.ok


def test_quantidade_do_tqs_no_trecho():
    """D-2548: teto(L/s) estribos centrados no trecho, sem passar do fim da peça. Trecho de 1,00 a 1,40 com C/18: 3, em 1,02, 1,20 e 1,38;
    de 1,92 a 2,00 (o fim) com C/18: 1, em 1,96."""
    par, op, e_ = N(cobrimento=0.025, fck=30.0), eds.Opcoes(), eds.EPS

    def jogo(de, ate):
        perfil = [(1.0 - e_, 5.0), (de - e_, 5.0), (de + e_, 12.0), (ate - e_, 12.0)] + ([(ate + e_, 5.0), (2.0, 5.0)] if ate < 2 else [])
        (f,), avisos = eds.estribar("x", 5.0, 0.09, 0.16, 0.13, 10.0, (1, 8.0), perfil, (1.0, 2.0), par, op, uma_barra=True)
        e = f.estribo
        assert not avisos and e.s == pytest.approx(0.18)
        return [round(e.inicio + (i + 0.5) * e.s, 2) for i in range(e.quantidade)]
    assert jogo(1.0, 1.4) == [1.02, 1.20, 1.38] and jogo(1.92, 2.0) == [1.96]


def test_trecho_no_fim_da_peca_recua():
    """Trecho de 8 cm no fim da peça (até 2,00): dois estribos a cada 7 cm pedem 10,5 cm do começo ao último; o jogo começa em 1,895."""
    par = N(cobrimento=0.025, fck=25.0)
    perfil = [(1.0, 5.0), (1.92 - eds.EPS, 5.0), (1.92 + eds.EPS, 20.0), (2.0, 20.0)]
    (f,), _a = eds.estribar("x", 5.0, 0.09, 0.16, 0.13, 10.0, (1, 8.0), perfil, (1.0, 2.0), par, eds.Opcoes(espacamento=eds.PELA_NORMA), uma_barra=True)
    assert (f.estribo.quantidade, f.estribo.s, f.estribo.ramos) == (2, pytest.approx(0.07), 1)
    assert f.estribo.inicio == pytest.approx(1.895, abs=1e-4)


def test_trechos_perto_viram_um():
    par = N(cobrimento=0.025, fck=25.0)
    e = eds.EPS
    def perfil(vao):                                  # noqa: E306
        return [(1.0, 20.0), (1.2 - e, 20.0), (1.2 + e, 5.0), (1.2 + vao - e, 5.0), (1.2 + vao + e, 20.0), (2.0, 20.0)]
    def quantos(vao):                                 # noqa: E306
        return len(eds.estribar("x", 5.0, 0.09, 0.16, 0.13, 10.0, (1, 8.0), perfil(vao), (1.0, 2.0), par, eds.Opcoes(), True)[0])
    assert (quantos(0.10), quantos(0.30)) == (1, 2)


def test_barras_para_os_ramos():
    """b 25,5, d 13: livre = 25,5 − 5 − 0,8 = 19,7 cm. V ≤ 0,2·VRd2: até d = 13 entre ramos → 3 barras; acima, 0,6·d = 7,8 → 4.
    VRd2 = 0,27·0,9·17,857·10³·0,255·0,13 = 143,8 kN."""
    assert eds.barras_para_os_ramos(2, 0.255, 0.13, 28.0, 25.0, 0.025, 8.0) == 3
    assert eds.barras_para_os_ramos(2, 0.255, 0.13, 30.0, 25.0, 0.025, 8.0) == 4
    assert eds.barras_para_os_ramos(2, 0.10, 0.13, 30.0, 25.0, 0.025, 8.0) == 2


def test_cortante_a_d_da_face_so_junto_de_viga():
    perfil = [(0.0, 30.0), (0.05, 28.0), (0.13, 20.0), (1.0, 5.0)]
    assert eds.recortar(perfil, 0.0, 1.0, 0.13) == [(0.0, 20.0), (0.05, 20.0), (0.13, 20.0), (1.0, 5.0)]
    assert eds.recortar(perfil, 0.0, 1.0) == perfil


def _linha(c, b, u0, u1, calha=False, h=0.13):
    return eds.Linha(c, b, h, calha, {f"{c}": (u0, u1)}, [(u0, 1.0), (u1, 1.0)])


def test_faixa_da_nervura_do_shaft():
    """Nervura de 1,50 a 1,60 com o shaft de 1,00 a 1,50: entra o maciço da mesma faixa (b 37,5); o do lado do shaft e a nervura da
    calha com o eixo fora ficam; o maciço curto encostado soma o esforço, sem a largura nem a altura (a nervura
    segue com os 16 cm dela)."""
    r = [(1.5, 0.0), (1.6, 0.0), (1.6, 2.0), (1.5, 2.0)]
    shaft = [(1.0, 0.5), (1.5, 0.5), (1.5, 1.5), (1.0, 1.5)]
    faixa, do_shaft = _linha(1.6875, 0.375, 0.0, 2.0), _linha(1.4425, 0.115, 0.0, 0.5)
    ls, t0, t1, b, h = eds.faixa_da_nervura([faixa, do_shaft, _linha(1.92, 0.09, 0.0, 2.0, True)], r, 1, [shaft])
    assert (ls, t0, t1, b, h) == ([faixa], pytest.approx(1.5), pytest.approx(1.875), pytest.approx(0.375), 0.13)
    fina, curta = _linha(1.55, 0.10, 0.0, 2.0, h=0.16), _linha(1.65, 0.10, 0.0, 0.5)
    ls, t0, t1, b, h = eds.faixa_da_nervura([fina, curta], r, 1, [shaft])
    assert (ls, t0, t1, b, h) == ([fina, curta], pytest.approx(1.5), pytest.approx(1.6), pytest.approx(0.10), 0.16)


def test_largura_da_nervura_sem_a_da_calha():
    """Retângulo de 1,50 a 1,60 e a nervura da calha com o eixo em 1,49 (até 1,535): da nervura do shaft são só os 6,5 cm que
    sobram, e não os 10 do retângulo (revisão da CT.10: 10 cm davam VRd1 = 9,9 em vez de 6,5 kN)."""
    r = [(1.5, 0.0), (1.6, 0.0), (1.6, 2.0), (1.5, 2.0)]
    calha, resto = _linha(1.49, 0.09, 0.0, 2.0, True), _linha(1.5675, 0.065, 0.0, 2.0)
    ls, t0, t1, b, _h = eds.faixa_da_nervura([calha, resto], r, 1)
    assert (ls, t0, t1, b) == ([resto], pytest.approx(1.535), pytest.approx(1.60), pytest.approx(0.065))


def test_macico_na_frente_do_shaft_tem_dono():
    """Shaft de 1,00 a 1,50 entre as nervuras de 0,90 a 1,00 e de 1,50 a 1,60; na frente dele, um maciço de 11,5 cm encostado na
    segunda. À mão (19.4.1, ρ1 = 0, C25, d = 13 − 2,5 − 0,5 = 10): τRd = 0,25·0,7·0,3·25^(2/3)/1,4 = 0,3206 MPa;
    VRd1 = 320,6·(1,6 − 0,10)·1,2·0,115·0,10 = 6,64 kN. Com 7 kN o esforço vai para a nervura ao lado; com 6, resiste sozinho."""
    rs = [[(a, 0.0), (z, 0.0), (z, 2.0), (a, 2.0)] for a, z in ((0.9, 1.0), (1.5, 1.6))]
    shaft = [(1.0, 0.5), (1.5, 0.5), (1.5, 1.5), (1.0, 1.5)]
    par = N(cobrimento=0.025, fck=25.0)
    um, dois = _linha(0.95, 0.10, 0.0, 2.0), _linha(1.55, 0.10, 0.0, 2.0)
    for v, segunda in ((7.0, 2), (6.0, 1)):
        solto = eds.Linha(1.4425, 0.115, 0.13, False, {"s": (0.0, 0.5)}, [(0.0, v), (0.5, v)])
        a, b = eds.faixas_das_nervuras([um, dois, solto], rs, 1, [shaft], par)
        assert a[0] == [um] and len(b[0]) == segunda and b[3] == pytest.approx(0.10)


def test_macico_sem_nervura_ao_lado_avisa(monkeypatch):
    """Sem nervura que o arme, o mesmo maciço sai com aviso quando passa de 6,64 kN, e só então."""
    shaft = [(1.0, 0.5), (1.5, 0.5), (1.5, 1.5), (1.0, 1.5)]
    par = N(cobrimento=0.025, fck=25.0)
    lp = N(trelicada=N(direcao="x", secao=N(bw=0.09)), laje_id="L", nervuras_aberturas=[], vazios_laje=[shaft])
    for v, avisos in ((7.0, 1), (6.0, 0)):
        solto = eds.Linha(1.4425, 0.115, 0.13, False, {"s": (0.0, 0.5)}, [(0.0, v), (0.5, v)])
        monkeypatch.setattr(eds, "linhas", lambda *_a, s=solto: [s])
        saida = eds.macicos_sem_peca(lp, None, par, [shaft], 0.7)
        assert len(saida) == avisos and all("VRd1 = 6.64 kN" in x for x in saida)


def test_nervura_do_shaft_na_malha_a_mao():
    """Vigotas em 6,50 e 8,46 e a nervura de 6,545 a 8,415 (faces dos blocos): vai até os eixos. A da calha em 6,92 (6,875 a 6,965)
    deixa 3,5 cm da nervura de 6,90 a 7,00."""
    r = [(6.90, 6.545), (7.00, 6.545), (7.00, 8.415), (6.90, 8.415)]
    ((a, _b, c, _d),) = tl.nervuras_do_shaft_na_malha([r], [(6.92, 0.09, (0.0, 10.0))], "x", (6.5, 7.48, 8.46))
    assert a == (pytest.approx(6.965), 6.5) and c == (pytest.approx(7.0), 8.46)


def test_macico_encostado_vira_uma_barra_com_a_nervura():
    """L4: maciço de 1,385 a 1,875 e nervura de 1,50 a 1,60 com o shaft até 1,50: 37,5 cm com a nervura e 11,5 do lado do shaft."""
    r = [(1.5, 6.5), (1.6, 6.5), (1.6, 8.46), (1.5, 8.46)]
    ((a, b, *_),), faixas = tl.faixas_na_nervura_do_shaft([r], [(1.63, 0.49, (6.5, 8.46))], [[(1, 7), (1.5, 7), (1.5, 8), (1, 8)]], "x")
    assert (a[0], b[0]) == (pytest.approx(1.5), pytest.approx(1.875))
    ((eixo, largura, lim),) = faixas
    assert (eixo, largura, lim) == (pytest.approx(1.4425), pytest.approx(0.115), (6.5, 8.46))


def test_criterio_escolhe_onde_armar():
    *_r, lajes = _processar((CHAVE, eds.SEM_TRANSVERSAIS))
    fs = [f for lp in lajes.values() for f in lp.estribos_do_shaft]
    assert fs and all(f.direcao == "x" for f in fs)
    assert any("nervura 10×13" in a for a in lajes["L5"].avisos)
    *_r, lajes = _processar((CHAVE, eds.SO_AVISO))
    assert not any(lp.estribos_do_shaft for lp in lajes.values())
    assert any("pede estribo" in a for a in lajes["L5"].avisos) and any("cortante V = " in a for a in lajes["L5"].avisos)


def test_planta_com_o_simbolo_de_cada_trecho_e_os_detalhes(piso):
    """D-2547: como a planta de cisalhamento do TQS: 1:50, um hexágono com «x3» por trecho e os detalhes embaixo em 1:20."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import documento as dd
    ed, pav, _res, lajes = piso
    lps = [lajes[n] for n in sorted(lajes)]
    planta = ld.documento(ed, pav, lps, ld.CISALHAMENTO)
    assert not dd.validar(planta) and any(f.estribo.quantidade == 1 for lp in lps for f in lp.estribos_do_shaft)      # um só também sai
    faixas = [f for lp in lps for f in lp.estribos_do_shaft]
    assert planta.escala == 50 and ld.ESCALA_DETALHE_ESTRIBO == 20
    riscos = [o.primitiva.pontos for o in planta.objetos if o.nivel == ld.N_FERRO and o.primitiva is not None
              and o.primitiva.tipo == "Linha"]
    assert len(riscos) == sum(f.estribo.quantidade for f in faixas)
    ferros = [o.ferro for o in planta.objetos if o.ferro is not None]
    assert sum(f.faixa[3] * f.grupos for f in ferros) == sum(f.quantidade for f in faixas)
    textos = [o.anotacao for o in planta.objetos if o.anotacao is not None]
    detalhes = [t.texto for t in textos if " C/" in t.texto and " C=" in t.texto]
    assert len(detalhes) == len({(ld._chave_estribo(f.estribo), round(f.estribo.s, 3)) for f in faixas})
    assert sum(int(t.split()[0]) for t in detalhes) == sum(f.quantidade for f in faixas)
    hexagonos = [o.primitiva.pontos for o in planta.objetos if o.nivel == ld.N_NUMERO and o.primitiva is not None and o.primitiva.fechada]
    assert len(hexagonos) == len(faixas) + len(detalhes)
    # nenhum «x3» nem hexágono em cima de outro, de estribo ou de shaft
    mm = planta.escala / 1000
    vezes = [t for t in textos if t.texto.lstrip("0123456789").startswith("x")]
    assert len(vezes) == len(faixas)
    caixas = [ld._caixa_da_anotacao(t, mm) for t in vezes] + [
        (min(q[0] for q in h), min(q[1] for q in h), max(q[0] for q in h), max(q[1] for q in h)) for h in hexagonos]
    assert not any(ld._caixas_se_tocam(a, b) for i, a in enumerate(caixas) for b in caixas[i + 1:])
    assert not any(ld._segmento_corta_caixa(p, q, c) for p, q in riscos for c in caixas)
    vazios = [v for lp in lps for v in lp.vazios_laje]
    furos = [(min(q[0] for q in v), min(q[1] for q in v), max(q[0] for q in v), max(q[1] for q in v)) for v in vazios]
    assert len(furos) == 5 and not any(ld._caixas_se_tocam(a, b) for a in furos for b in caixas)
    assert not any("TQS" in t.texto for t in textos)
    # e nos detalhes nenhum texto em cima de outro (as abas de base larga ficavam)
    todas = [ld._caixa_da_anotacao(t, mm) for t in textos]
    baixo = [c for c in todas if c[3] < 0]
    assert len(baixo) > 100 and not any(ld._caixas_se_tocam(a, b) for i, a in enumerate(baixo) for b in baixo[i + 1:])


def test_forma_aberta_como_nos_desenhos_do_tqs():
    """D-2547: medidas dos desenhos do TQS para 8 × 16 (perna 16, base 5): 1 ramo 5 + 5 + 16 + 15 = 41; 2 ramos 15 + 16 + 5 + 16 + 15 = 67."""
    e = nv.EstriboNervura("a", 0.0, 1.0, 0, 0, 0, 0, 0, 0, 0, phi=5.0, altura_cm=16)
    assert e.pontos_cm == [(5, 5), (5, 0), (0, 0), (0, 16), (15, 16)] and e.comprimento_cm == 41
    e.ramos, e.largura_cm = 2, 5
    assert e.pontos_cm == [(-10, 16), (5, 16), (5, 0), (0, 0), (0, 16), (15, 16)] and e.comprimento_cm == 67


def test_criterio_da_forma_volta_aos_ganchos():
    _ed, _pav, res, _lajes = _processar(("lajes_nervurada_estribo_forma", nv.FORMA_GANCHOS))
    es = [f.estribo for lp in res.lajes.values() for f in lp.estribos_do_shaft]
    assert es and all(e.forma == nv.FORMA_GANCHOS for e in es)
    assert {e.comprimento_cm for e in es if e.ramos == 1 and e.phi == 5.0} == {math.ceil(h + 12.5) for h in {
        e.altura_cm for e in es if e.ramos == 1 and e.phi == 5.0}}


def test_estribo_igual_ao_das_nervuras_tem_a_mesma_posicao(piso):
    """Nervurada e treliçada no mesmo pavimento: a mesma forma é uma posição só na tabela de aço."""
    from estructo.aplicacoes import estribos_shaft_desenho as esd
    from estructo.aplicacoes import laje_desenho as ld
    laje = piso[3]["L5"]
    igual = laje.estribos_do_shaft[0].estribo
    marcas = {ld._chave_estribo(igual): 4}
    objetos, ultima, _caixas = esd.na_planta([laje], 50, 4, {}, marcas)
    por_forma = {}
    for o in objetos:
        if o.ferro is not None:
            por_forma.setdefault((o.ferro.bitola, o.ferro.comprimento_cm), set()).add(o.ferro.marca)
    assert 4 in por_forma[(igual.phi, igual.comprimento_cm)]
    assert ultima == 3 + len(marcas) and sorted(marcas.values()) == list(range(4, ultima + 1))


def test_memoria_traz_os_estribos(piso):
    from estructo.lajes import memoria as ml
    itens = ml.memoria_trelicada(piso[3]["L5"])
    assert "acima de smáx" in ml.texto(itens) and "rever pela norma" in ml.texto(itens)
    (it,) = [i for i in itens if "estribos junto do shaft" in i.titulo]
    assert it.ok and len([x for x in it.linhas if x.startswith("peça em")]) == len(piso[3]["L5"].estribos_do_shaft)
    assert not [i for i in ml.memoria_trelicada(piso[3]["L1"]) if "estribos" in i.titulo]
    assert nv.fywd_laje(0.16) == pytest.approx(259.25)
