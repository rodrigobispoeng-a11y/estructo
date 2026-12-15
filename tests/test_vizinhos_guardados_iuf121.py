"""IU.F121 (15/12/2026, cortar os tempos do modelador): linhas dos vizinhos com a guarda da vista (só os vizinhos perto
do que mudou na cobertura passam pelo Clipper de novo) e caixa da planta guardada por figura. Oráculo: a conta inteira
(`linhas_visiveis_dos_vizinhos` sem guarda; a caixa pelos pontos de todas as figuras, como antes), depois de cada
mudança."""
from __future__ import annotations

import random

from estructo import planta as pl


def _quadro(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _planta(desloca: float = 0.0, furo: bool = False):
    """Duas lajes do ativo lado a lado, uma viga do ativo entre elas (a que o grip mexe) e vigas do vizinho de baixo
    espalhadas, perto e longe da viga do ativo."""
    figs = [pl.Figura("L1", "Laje", "L1", (_quadro(0, 0, 4, 4),), ((_quadro(1, 1, 1.5, 1.5),) if furo else ())),
            pl.Figura("L2", "Laje", "L2", (_quadro(4.2, 0, 8, 4),)),
            pl.Figura("V1", "Viga", "V1", (_quadro(4.0, -0.1, 4.2, 4.1 + desloca),)),
            pl.Figura("L9", "Laje", "L9", (_quadro(20, 0, 24, 4),))]
    for k in range(6):
        figs.append(pl.Figura(f"B{k}", "Viga", f"B{k}", (_quadro(-1 + 5 * k, 1.9, 2 + 5 * k, 2.1),), camada="abaixo"))
    figs.append(pl.Figura("BV", "Viga", "BV", (_quadro(4.05, 3.0, 4.15, 6.0),), camada="abaixo"))
    return figs


def test_guarda_da_o_mesmo_que_a_conta_inteira():
    guarda: dict = {}
    for desloca, furo in ((0.0, False), (0.0, False), (0.5, False), (0.5, True), (1.5, True), (0.0, False)):
        figs = _planta(desloca, furo)
        assert pl.linhas_visiveis_dos_vizinhos(figs, guarda=guarda) == pl.linhas_visiveis_dos_vizinhos(figs)


def test_vizinho_longe_do_que_mudou_fica_com_as_linhas_de_antes():
    guarda: dict = {}
    antes = pl.linhas_visiveis_dos_vizinhos(_planta(0.0), guarda=guarda)
    depois = pl.linhas_visiveis_dos_vizinhos(_planta(0.5), guarda=guarda)     # a ponta da V1 sobe 0,5 m
    assert depois == pl.linhas_visiveis_dos_vizinhos(_planta(0.5))
    assert depois[("B5", "abaixo")] is antes[("B5", "abaixo")]                  # x de 24 a 27: longe, guardado
    assert depois[("BV", "abaixo")] != antes[("BV", "abaixo")]                  # sob a V1: refeito


def test_guarda_em_mudancas_aleatorias():
    rnd = random.Random(121)
    guarda: dict = {}
    for _ in range(40):
        figs = _planta(rnd.choice([0.0, 0.3, 0.5, 2.0]), rnd.random() < 0.3)
        if rnd.random() < 0.3:                       # um vizinho mexido também
            k = rnd.randrange(len(figs))
            f = figs[k]
            if f.camada == "abaixo":
                (x0, y0), _b, (x1, y1), _d = f.contornos[0]
                figs[k] = pl.Figura(f.elemento_id, f.tipo, f.titulo, (_quadro(x0 + 0.3, y0, x1 + 0.3, y1),),
                                    camada="abaixo")
        assert pl.linhas_visiveis_dos_vizinhos(figs, guarda=guarda) == pl.linhas_visiveis_dos_vizinhos(figs)


def test_linhas_em_ordem_fixa():
    saida = pl.linhas_visiveis_dos_vizinhos(_planta(0.5))
    for linhas in saida.values():
        assert linhas == sorted(linhas)


def test_caixa_guardada_igual_aos_pontos():
    for desloca in (0.0, 0.5, 2.0, 0.5):
        figs = _planta(desloca)
        pts = [p for f in figs for anel in f.contornos for p in anel]
        esperado = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
        assert pl.caixa(figs) == esperado
        assert pl.caixa(figs) == esperado                # da guarda
    assert pl.caixa([]) is None
