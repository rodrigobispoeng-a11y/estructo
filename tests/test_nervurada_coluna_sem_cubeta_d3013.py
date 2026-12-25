"""D-3013 (VI.11b2c11, 25/12/2026): a coluna sem cubeta com furos se divide em tiras nas bordas deles, uma vez só.

Oráculo: FOR0014M.GRE do TQS V26 (OBRA-7, pavimento-tipo), coluna entre as nervuras x = 47,16 e 47,78, sem cubeta de y = 7,47 a 17,39, com dois furos
de 10 × 10 cm em x = 47,293 a 47,393 (y = 11,364 e 13,339). Linhas do .GRE: x = 47,264 (b 0,0582), 47,343 (b 0,1000, de 7,47 a 11,31, de 11,60 a
13,23 e de 13,51 a 17,39) e 47,549 (b 0,3118), nenhuma no centro da célula (47,47). Conta à mão da soma: 0,62 − 0,15 = 0,47 = 0,058 + 0,100 + 0,312.
"""
from collections import Counter

import pytest

from estructo.lajes import macicos_bi as mb
from estructo.modelo.elementos import Abertura
from test_grelha_pavimento import _de_tipo, _direcao, _gerar, _pontos
from test_protendidas_obra7_vi11b2c11 import _nervurada_longa

BW = 0.15


def _ret(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def test_tiras_da_coluna_como_no_gre():
    nx = [47.16 + 0.62 * i for i in range(-3, 5)]
    ny = [7.47 + 0.62 * j for j in range(-2, 19)]
    cubetas = [(a + BW / 2, b - BW / 2, c + BW / 2, d - BW / 2) for a, b in zip(nx, nx[1:]) for c, d in zip(ny, ny[1:])
               if not (abs(a - 47.16) < 1e-6 and 7.46 < c < 17.38)]
    furos = [_ret(47.293, 47.393, y, y + 0.1) for y in (11.364, 13.339)]
    boas, fora = mb.molduras(furos, {"y": nx, "x": ny}, {"y": BW, "x": BW}, cubetas)
    assert len(boas) == 2 and fora == []
    achadas = {}
    for m in boas:
        for d, c, de, ate, b in m.tiras:
            if d == "y":
                achadas.setdefault((round(c, 3), round(b, 3)), []).append((round(de, 2), round(ate, 2)))
    linhas = sorted(achadas)
    assert [c for c, _b in linhas] == pytest.approx([47.264, 47.343, 47.549], abs=1.5e-3)
    assert [b for _c, b in linhas] == pytest.approx([0.0582, 0.1, 0.3118], abs=1.5e-3)
    esperado = [[(7.47, 17.39)], [(7.47, 11.31), (11.6, 13.23), (13.51, 17.39)], [(7.47, 17.39)]]
    for chave, trechos in zip(linhas, esperado):
        assert len(achadas[chave]) == len(trechos)
        for t, q in zip(sorted(achadas[chave]), trechos):
            assert t == pytest.approx(q, abs=0.011)


def test_grelha_sem_barra_repetida_nem_linha_do_centro():
    """Fileira do meio sem as cubetas 3 a 8 e com dois furos de 0,10 m: a célula vai de y = 0,985 a 1,445 (0,61 − 0,15 na largura média) e o centro
    é 1,215. Antes, as tiras dos dois furos saíam repetidas entre os mesmos nós (o dobro da rigidez)."""
    proj, ed, cob, xs = _nervurada_longa(0.61, 12)
    laje = cob.lajes[0]
    laje.nervura.vazios = [v for v in laje.nervura.vazios if not (xs[2] < v.centro[0] < xs[9] and abs(v.centro[1] - 1.215) < 0.01)]
    for k, i in enumerate((4, 7)):
        cob.aberturas.append(Abertura(id=f"F{k}", nome=f"F{k}", tipo="Furo em laje", laje_id=laje.id,
                                      contorno=_ret(xs[i] - 0.05, xs[i] + 0.05, 1.05, 1.15)))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    barras = _de_tipo(s, "grelha_laje")
    assert max(Counter(tuple(sorted((b.no_i, b.no_j))) for b in barras).values()) == 1
    secoes, na_celula = {x.id: x for x in s.secoes}, {}
    for b in barras:
        (x0, y), (x1, _y) = (q[:2] for q in _pontos(s, b))
        if _direcao(s, b) == "x" and 0.99 < y < 1.44 and xs[5] - 0.31 < (x0 + x1) / 2 < xs[5] + 0.31:
            na_celula[round(y, 3)] = dict(secoes[b.secao_id].dimensoes)["b"]
    assert 1.215 not in na_celula
    assert sum(na_celula.values()) == pytest.approx(0.46, abs=0.01)      # a largura da célula, uma vez só
    assert len(na_celula) == 3


def _gerador(**k):
    """Só o que os métodos usam: a regra é geométrica."""
    from types import SimpleNamespace
    return SimpleNamespace(**k)


CONTORNO = [(25.585, 20.9), (48.285, 20.9), (48.285, 25.302), (25.585, 25.302)]
F6 = _ret(42.007, 42.457, 23.802, 24.652)


def _celulas(fixas, furos, capiteis=()):
    from estructo.analitico import grelha as g
    nervura = _gerador(bw_medio=BW)
    self = _gerador(_nerv={"intereixo": {"x": 0.62, "y": 0.62}, "secoes": {"x": nervura, "y": nervura}})
    return g._Gerador._celulas_nas_bordas_dos_furos(self, fixas, CONTORNO, furos, capiteis)


def test_linha_da_celula_se_divide_na_borda_do_furo():
    """FOR0014M.GRE: a fileira sem cubeta junto do P1 (células de y = 23,662 a 24,132) e a borda do F6 em 23,802: y = 23,732 (b 0,1409) e
    23,967 (b 0,3291), a fileira toda; nenhuma linha no centro (23,897)."""
    fixas = {("x", 23.8965): [(25.7, 36.6), (41.0, 48.3)]}
    larguras = _celulas(fixas, [F6])
    assert sorted(c for _d, c in fixas) == pytest.approx([23.732, 23.967], abs=1.5e-3)
    assert [larguras[k][0][2] for k in sorted(larguras)] == pytest.approx([0.1409, 0.3291], abs=1.5e-3)
    assert all(v == [(25.7, 36.6), (41.0, 48.3)] for v in fixas.values())


def test_corrida_so_do_furo_e_a_do_capitel_seguem_inteiras():
    curta = {("x", 23.8965): [(41.6, 42.9)]}                 # até uma célula além do F6: D-2616
    assert _celulas(curta, [F6]) == {} and curta == {("x", 23.8965): [(41.6, 42.9)]}
    longa = {("x", 23.8965): [(25.7, 36.6)]}                 # passa por um capitel: D-2416
    assert _celulas(longa, [F6], [{"caixa": {"x": (23.0, 25.0), "y": (30.0, 32.0)}}]) == {}
    assert list(longa) == [("x", 23.8965)]


def test_faixa_junto_do_pilar_guarda_os_nos_das_pontas():
    """FOR0014M.GRE: a x = 42,045 (b 0,075), a 3,7 cm da face do P9, tem nó em y = 22,822 e 23,732 e passa sem nó pelas cinco do meio."""
    from estructo.analitico import grelha as g
    ys = [22.822, 23.047, 23.302, 23.452, 23.552, 23.631, 23.732]
    linhas = {"y": [42.045, 42.648], "x": ys}
    trechos = {"y": {42.045: [(22.752, 23.802)], 42.648: [(20.5, 25.3)]}, "x": {y: [(25.7, 48.3)] for y in ys}}
    sem_no = {("y", 42.045, y) for y in ys} | {("x", y, 42.045) for y in ys}
    guardados = g._Gerador._pontas_da_faixa_junto_do_pilar(linhas, trechos, sem_no)
    assert guardados == {("y", 42.045, 22.822), ("y", 42.045, 23.732), ("x", 22.822, 42.045), ("x", 23.732, 42.045)}
    # com um nó no meio a faixa já está ligada: nada muda (D-2413)
    assert g._Gerador._pontas_da_faixa_junto_do_pilar(linhas, trechos, sem_no - {("y", 42.045, 23.302)}) == set()


def test_viga_de_borda_corta_a_tira_e_a_do_meio_da_laje_nao():
    """D-3015, FOR0014M.GRE: por dentro da V601 (laje dos dois lados) corre a y = 23,732; na viga y = 16,402 à direita do P7 (vazio embaixo) a
    y = 16,467 para no pilar."""
    from estructo.analitico import grelha as g
    laje = lambda p: p[1] > 16.402                           # noqa: E731
    self = _gerador(_laje_no_ponto=laje, _regioes_de_laje=lambda: ([], []))
    assert g._Gerador._viga_dentro_da_laje(self, (25.8, 23.702), (32.1, 23.702), 0.20)
    assert not g._Gerador._viga_dentro_da_laje(self, (48.4, 16.402), (52.1, 16.402), 0.20)
    vazio = _gerador(_laje_no_ponto=laje, _regioes_de_laje=lambda: ([], [_ret(25.0, 33.0, 23.8, 25.0)]))
    assert not g._Gerador._viga_dentro_da_laje(vazio, (25.8, 23.702), (32.1, 23.702), 0.20)


def test_faixa_macica_vai_ate_a_ponta_livre_da_laje():
    """D-3014, FOR0014M.GRE: ponta livre em x = 25,585, face da viga em 25,935 e primeiro vazio em 26,78: as tiras somam 1,195 m a partir da
    ponta. No FOR0017M.GRE, com a ponta do contorno na viga, começam na face dela."""
    from estructo.analitico import grelha as g

    def tiras(viga):
        self = _gerador(_nerv={"intereixo": {"x": 0.62, "y": 0.62}}, faixas=[(None, None, None, [viga])],
                        _laje_atual=_gerador(contorno=CONTORNO))
        faixas, linhas = {}, {"y": [25.7, 26.4]}
        g._Gerador._tiras_da_ponta_livre(self, "y", 0, 25.935, linhas, faixas)
        return faixas, linhas["y"]

    faixas, linhas = tiras(_ret(25.585, 25.935, 10.0, 15.0))  # a viga acaba antes das pontas do contorno
    assert list(faixas) == pytest.approx([25.76]) and list(faixas.values()) == pytest.approx([0.35]) and linhas == [26.4]
    assert sum(faixas.values()) + (26.78 - 25.935) == pytest.approx(1.195)
    assert tiras(_ret(25.585, 25.935, 20.0, 26.0)) == ({}, [25.7, 26.4])
