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


def test_celula_rente_ao_contorno_nao_da_linha_ao_longo_dele():
    """D-3015, centros e eixos lidos nos .GRE: OBRA-7, à direita do P7, contorno em y = 16,402 e célula em 16,456 (5,4 cm): sem linha. OBRA-4,
    contorno em y = 47,59 e célula em 47,654 (6,4 cm), e em x = 25,218 e 25,136 (8,2 cm): com linha."""
    from estructo.analitico.grelha import _celula_rente_ao_contorno as rente
    assert rente((50.0, 16.456), 1, _ret(48.285, 54.585, 16.402, 23.702))
    assert not rente((47.3, 16.456), 1, _ret(48.285, 54.585, 16.402, 23.702))        # à esquerda do P7 o contorno não passa ali
    assert not rente((30.0, 47.654), 1, _ret(20.0, 40.0, 47.59, 60.0))
    assert not rente((25.136, 50.0), 0, _ret(10.0, 25.218, 40.0, 60.0))


def test_faixa_macica_vai_ate_a_ponta_livre_da_laje():
    """D-3014, FOR0014M.GRE: ponta livre em x = 25,585, face da viga em 25,935 e primeiro vazio em 26,78: as tiras são 25,885 (b 0,60, por dentro
    da viga) e 26,48 (b 0,59). No FOR0017M.GRE, com a ponta do contorno na viga, começam na face dela."""
    from estructo.analitico import grelha as g

    def ponta(vigas):
        self = _gerador(faixas=[(None, None, None, vigas)], _laje_atual=_gerador(contorno=CONTORNO))
        return g._Gerador._ponta_livre(self, "y", 0, 25.935)

    livre = ponta([_ret(25.585, 25.935, 10.0, 15.0)])         # a viga acaba antes das pontas do contorno
    assert livre == 25.585
    assert [b for _c, b in g._barras_da_faixa_larga(26.78 - livre, 0.15)] == pytest.approx([0.60, 0.595])
    assert ponta([_ret(25.585, 25.935, 20.0, 26.0)]) is None  # a ponta está sobre a viga
    assert ponta([]) is None                                  # laje lisa: a face é a do pilar


@pytest.mark.parametrize("modelo, divide", [("VI", True), ("IV", False)])
def test_faixas_so_se_dividem_no_modelo_vi(modelo, divide):
    """D-3123: no Modelo IV (FOR0008M.GRE da planta-tipo da OBRA-8, TQS V26) as linhas das células seguem inteiras ao lado do furo."""
    from estructo.analitico import grelha as g
    self = _gerador(p=lambda chave: 1.0, ed=_gerador(modelo_estrutural=modelo))
    assert g._Gerador._faixas_divididas_nos_furos(self) is divide
