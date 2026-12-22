"""IU.F125 (16/12/2026, cortar os tempos do modelador): mover viga no LAZER da OBRA-7. A conta das vigas refeitas (M3)
calculava as faces vistas, os degraus e as faixas de toda a roda (os alvos e a volta de vizinhas); agora só as dos
alvos e, das vizinhas, só os lados perto das ocultas de um alvo. As faixas ficam guardadas pelo valor, o acabamento dos
encontros filtra as vizinhas e os pilares uma vez por viga, e a caixa da planta sai sem laço quando todas as figuras
já foram vistas.

Oráculos: a conta inteira (`_figuras_vigas` sem alvos, `arestas_visiveis` sem `so`/`perto`, `faixas_da_polilinha`,
o laço da caixa) com o mesmo edifício."""
from __future__ import annotations

import random

from estructo import planta as pl
from test_planta_por_partes_m3 import _copias_lado_a_lado, obra  # noqa: F401  (fixture)
from test_planta_por_partes_ms2 import _pavimento_cheio


def _pilares(ed, pav):
    figuras = pl._figuras_pilares(ed, pav)
    return [c for f in figuras if f.contornos and f.situacao in ("passa", "morre")
            for c in (f.contornos[0], f.contorno_abaixo) if c]


def test_figuras_dos_alvos_iguais_a_conta_inteira(obra):  # noqa: F811
    from estructo.modelo import comandos as cm
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    _copias_lado_a_lado(cm.Historico(obra), ed, pav)
    pilares = _pilares(ed, pav)
    inteiras = {f.elemento_id: f for f in pl._figuras_vigas(pav, "ativo", pilares)}
    sorteio = random.Random(125)
    ids = [v.id for v in pav.vigas]
    for k in (1, 3, 7, len(ids) // 2):
        alvos = set(sorteio.sample(ids, k))
        saida = pl._figuras_vigas(pav, "ativo", pilares, alvos)
        for f in saida:
            if f.elemento_id in alvos:
                assert f == inteiras[f.elemento_id], f.nome


def test_faces_vistas_so_dos_pedidos_e_perto_de_uma_caixa(obra):  # noqa: F811
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    figuras = pl._figuras_vigas(pav, "ativo", _pilares(ed, pav))
    contornos = {f.elemento_id: f.contornos for f in figuras}
    fundos = {f.elemento_id: -1.0 for f in figuras}
    inteiras = pl.arestas_visiveis(contornos, fundos)
    alguns = {f.elemento_id for f in figuras[::3]}
    so = pl.arestas_visiveis(contornos, fundos, so=alguns, preparo={})
    assert set(so) == alguns and all(so[i] == inteiras[i] for i in alguns)
    # `perto`: os pedaços vistos que chegam à caixa são os mesmos da conta inteira (cada lado é uma conta à parte)
    alvo = figuras[len(figuras) // 2]
    caixa = pl._caixa_dos_pontos(alvo.contornos)
    for ident in contornos:
        perto = pl.arestas_visiveis(contornos, fundos, so={ident}, perto=caixa)[ident]
        chegam = [s for s in inteiras[ident] if pl._caixas_cruzam(caixa, pl._caixa_do_lado(s), 1e-2)]
        assert [s for s in perto if pl._caixas_cruzam(caixa, pl._caixa_do_lado(s), 1e-2)] == chegam, ident


def test_faixas_guardadas_e_lado_comum_iguais_a_conta():
    from estructo.geometria.solidos import faixas_da_polilinha
    pts = ((0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (7.5, 5.0))
    for b, alinh, exc in ((0.2, "Eixo", 0.0), (0.14, "Face superior", 0.03), (0.25, "Face inferior", -0.05)):
        guardada = pl._faixas_guardadas(pts, b, alinh, exc)
        assert guardada == faixas_da_polilinha(pts, b, alinh, exc)
        assert pl._faixas_guardadas(pts, b, alinh, exc) is guardada          # a 2ª vez sai da guarda
        for f1, f2 in zip(guardada, guardada[1:]):
            assert pl._lado_comum(f1, f2) == pl._lado_comum_conta(f1, f2)
            # faixa em lista (sem hash): a conta direta, a mesma resposta
            assert pl._lado_comum([*f1], [*f2]) == pl._lado_comum_conta(f1, f2)


def test_caixa_da_planta_sem_laco_igual_ao_laco(obra):  # noqa: F811
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    figuras = pl.figuras_da_planta(ed, pav.id)
    pl._CAIXAS_DAS_FIGURAS.clear()
    primeira = pl.caixa(figuras)                         # o laço (nenhuma guardada)
    xs = [p[0] for f in figuras for a in f.contornos for p in a]
    ys = [p[1] for f in figuras for a in f.contornos for p in a]
    assert primeira == (min(xs), min(ys), max(xs), max(ys))
    assert pl.caixa(figuras) == primeira                 # todas guardadas: sem laço
    from dataclasses import replace
    outra = replace(figuras[0], contornos=(((-50.0, -50.0), (-49.0, -50.0), (-49.0, -49.0)),))
    assert pl.caixa([outra, *figuras[1:]])[:2] == (-50.0, -50.0)       # uma nova: o laço, com ela
