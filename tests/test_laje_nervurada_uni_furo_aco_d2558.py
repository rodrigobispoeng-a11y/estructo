"""D-2558 (VI.11e3h): aço da nervurada unidirecional com furo e com capitel × faixas FAP/FAN do TQS V26 (modelo-padrão
`python -m tools.obra_padrao_lajes_tqs --uni-furo`, Piso 1).

Oráculo: Mk por metro de largura da seção (tf·m/m), d (cm) e As (cm²) de cada faixa do FAP, que fecha à mão no retângulo com
fck = 300 e fyk = 5000 kgf/cm² (`_as_retangulo`), mínima 0,15 %·b·h. Meta do aço necessário: 5 %.
"""
import math

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from tools.obra_padrao_lajes_tqs import projeto_lajes

# laje: {(direção, coordenada m, centro ao longo m): (Mk tf·m/m, b cm, d cm, As cm²)}
FAP = {
    "L2": {("y", 5.135, 2.5): (2.8017, 12.0, 27.185, 0.54), ("y", 5.735, 2.5): (6.3736, 12.0, 27.1, 0.9413),
           ("y", 6.335, 2.5): (11.2381, 12.0, 26.7, 1.739), ("y", 6.935, 2.5): (11.0874, 12.0, 26.7, 1.714),
           ("y", 7.535, 0.95): (3.8524, 12.0, 27.185, 0.559), ("y", 7.535, 4.05): (4.135, 12.0, 27.185, 0.601),
           ("y", 8.135, 2.5): (11.0905, 12.0, 26.7, 1.7145), ("y", 8.735, 2.5): (11.4363, 12.0, 26.7, 1.772),
           ("y", 9.335, 2.5): (6.3116, 12.0, 27.1, 0.9318), ("y", 7.0975, 2.5): (1.7684, 20.5, 27.1, 0.9225),
           ("y", 7.9375, 2.5): (1.3315, 27.5, 27.0, 1.2375), ("x", 0.2375, 7.5): (3.8255, 32.5, 26.0, 1.5748),
           ("x", 4.7625, 7.5): (3.086, 32.5, 26.0, 1.4625)},
    "L3": {("x", 0.665, 12.5): (3.3519, 12.0, 27.185, 0.54), ("x", 2.465, 12.5): (4.6282, 12.0, 27.0, 0.6793),
           ("x", 3.665, 12.5): (4.9375, 12.0, 27.0, 0.726), ("x", 4.265, 13.0): (4.2203, 12.0, 27.185, 0.6136),
           ("x", 4.865, 13.0): (3.0785, 12.0, 27.185, 0.54), ("y", 10.2375, 2.5): (2.5623, 32.5, 26.0, 1.4625),
           ("y", 14.7625, 2.5): (3.5754, 32.5, 26.0, 1.4696)},
    "L5": {("x", 5.665, 7.5): (4.9688, 12.0, 27.0, 0.7308), ("x", 6.265, 7.5): (10.9645, 12.0, 26.7, 1.6936),
           ("x", 6.565, 7.5): (4.2877, 48.0, 26.5, 2.5624), ("x", 6.865, 7.5): (11.1145, 12.0, 26.7, 1.7185),
           ("x", 7.465, 5.9): (4.1597, 12.0, 27.185, 0.6046), ("x", 7.465, 9.1): (3.929, 12.0, 27.185, 0.5704),
           ("x", 8.365, 7.5): (4.424, 48.0, 26.5, 2.646), ("x", 8.665, 7.5): (10.9522, 12.0, 26.7, 1.6916),
           ("x", 9.265, 7.5): (4.5013, 12.0, 27.0, 0.6602), ("y", 5.2375, 7.5): (4.7406, 32.5, 25.7, 1.9868),
           ("y", 6.8, 7.5): (2.2473, 40.0, 25.7, 1.8), ("y", 8.2, 7.5): (2.2961, 40.0, 25.7, 1.8),
           ("y", 9.7625, 7.5): (4.8622, 32.5, 25.875, 2.0247)},
}


def _as_retangulo(mk, b, d):
    """cm²: Mk em tf·m/m, b e d em cm; Md = 1,4·Mk·b tf·cm."""
    md = 1.4 * mk * b
    k = md / (0.85 * 0.300 / 1.4 * b * d * d)
    x = 1 - math.sqrt(1 - 2 * k)
    return max(md / (d * (1 - x / 2) * 5.0 / 1.15), 0.0015 * b * 30)


CASOS = [(nome, *chave, *v) for nome, linhas in FAP.items() for chave, v in linhas.items()]


@pytest.fixture(scope="module")
def lajes():
    proj = projeto_lajes(uni_furo=True)
    ed = proj.edificios[0]
    proc = pl.processar_pavimento(proj, ed, ed.pavimentos[1].id)
    out = {lp.nome: lp for lp in proc.lajes.values()}
    assert len(out) == 6 and all(lp.erro in (None, "") for lp in out.values())
    return out


def _linha(lp, d, coord, centro):
    """A linha dimensionada em `coord` cujo trecho contém `centro`."""
    a, b = lp.painel.faces(d)
    achadas = [n for n in lp.nervurada.nervuras[d] if abs(n.coord - coord) < 0.002
               and (a if n.pontas[0] is None else n.pontas[0]) < centro < (b if n.pontas[1] is None else n.pontas[1])]
    assert len(achadas) == 1
    return achadas[0]


@pytest.mark.parametrize("nome, d, coord, centro, mk, b, du, as_", CASOS)
def test_as_necessaria_como_o_fap(lajes, nome, d, coord, centro, mk, b, du, as_):
    assert _as_retangulo(mk, b, du) == pytest.approx(as_, rel=1e-3)            # o oráculo por si
    assert _linha(lajes[nome], d, coord, centro).as_necessaria == pytest.approx(as_, rel=0.05)


def test_nervura_cortada_vai_do_apoio_ao_furo(lajes):
    """L2 (furo 0,60 × 0,60 em x 7,20–7,80, y 2,20–2,80): a nervura x = 7,535 para no furo menos o cobrimento de 2,5 cm."""
    antes, depois = (_linha(lajes["L2"], "y", 7.535, c) for c in (0.95, 4.05))
    assert antes.pontas[0] is None and antes.pontas[1] == pytest.approx(2.20 - 0.025)
    assert depois.pontas[1] is None and depois.pontas[0] == pytest.approx(2.80 + 0.025)


def test_nenhuma_barra_entra_no_furo(lajes):
    """Nas duas faces, nenhuma barra das lajes com furo corre sobre ele (a distribuição é reta, em passos iguais)."""
    furos = {"L2": (7.20, 7.80, 2.20, 2.80), "L5": (7.00, 8.00, 7.00, 8.00)}
    junto = 0
    for nome, (x0, x1, y0, y1) in furos.items():
        for p in lajes[nome].armacao.posicoes:
            k = "xy".index(p.direcao)
            (u0, u1), (v0, v1) = ((x0, x1), (y0, y1)) if k == 0 else ((y0, y1), (x0, x1))
            for f in p.faixas:
                ini, fim = sorted((f.eixo[0][k], f.eixo[-1][k]))
                for i in range(f.quantidade):
                    c = f.inicio[1 - k] + i / max(f.quantidade - 1, 1) * (f.fim[1 - k] - f.inicio[1 - k])
                    if v0 < c < v1:
                        junto += 1
                        assert fim <= u0 - 0.02 or ini >= u1 + 0.02, (nome, p.direcao, p.face, c)
    assert junto > 20              # as cortadas da L2 e da L5 e as barras de cima e de baixo junto do furo da L5


def test_barras_de_cima_junto_do_furo_da_l5(lajes):
    """FAN: 2 faixas de Mk = 3,5739 tf·m/m em 1,00 m junto do furo (y = 6,61 e 8,33), ~0: as barras de cima da L5 seguem a mínima da
    seção cheia, 0,15 %·100·30 = 4,5 cm²/m."""
    for n in lajes["L5"].nervurada.nervuras["y"]:
        if abs(n.coord - 7.5) < 0.002:
            assert n.negativo is not None
            assert n.negativo.n * math.pi * (n.negativo.phi / 10) ** 2 / 4 / n.faixa >= 4.5 - 1e-9


def test_capitel_minima_da_secao_cheia(lajes):
    """L3 e L6: positivo do capitel de canto pela mínima da seção cheia (FAP 4,5 cm²/m nas duas direções), nas barras que
    ficam: a área total cobre 4,5 cm²/m na largura em que se distribuem mais meio passo de cada lado."""
    for nome in ("L3", "L6"):
        macicas = [p for p in lajes[nome].armacao.posicoes if p.papel == nv.PAPEL_MACICO and p.face == dm.INFERIOR]
        assert {p.direcao for p in macicas} == {"x", "y"}
        for p in macicas:
            for f in p.faixas:
                largura = math.dist(f.inicio, f.fim)
                assert f.quantidade * math.pi * (p.bitola / 10) ** 2 / 4 / largura >= 4.5 - 1e-9
