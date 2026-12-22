"""A.3 do 3º ranking de desempenho (13/12/2026): as arestas livres das lajes guardadas pelo valor dos anéis da laje e
dos apoios perto dela. Oráculo independente: `arestas_livres_da_laje` (a conta de sempre, sem memória) de cada laje,
depois de cada mudança do modelo."""
import random

import pytest

import estructo.planta as pl
from estructo.modelo import comandos as cm
from tools.exemplo_3d import edificio_exemplo


def _confere(ed):
    n = 0
    for pav in ed.pavimentos:
        figuras = [f for f in pl.figuras_da_planta(ed, pav.id) if f.camada == "ativo"]
        apoios = [f for f in figuras if f.tipo in ("Viga", "Pilar")]
        lajes = [f for f in figuras if f.tipo == "Laje"]
        guardadas = pl.arestas_livres_das_lajes(lajes, apoios)
        assert guardadas == {f.elemento_id: pl.arestas_livres_da_laje(f, apoios) for f in lajes}
        n += len(lajes)
    return n


@pytest.mark.parametrize("semente", [1, 2])
def test_arestas_livres_guardadas_iguais_a_conta_de_sempre(semente):
    ed = edificio_exemplo()
    rnd = random.Random(semente)
    assert _confere(ed) > 5
    for _ in range(12):
        alvo = rnd.choice([*ed.pilares, *[v for p in ed.pavimentos for v in p.vigas]])
        try:
            cm.aplicar(ed, cm.mover(ed, [alvo.id], rnd.choice((0.05, -0.3, 1.0)), rnd.choice((0.0, 0.2))))
        except cm.ComandoRecusado:
            continue
        _confere(ed)


def test_lista_devolvida_e_nova():
    ed = edificio_exemplo()
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")
    figuras = [f for f in pl.figuras_da_planta(ed, pav.id) if f.camada == "ativo"]
    apoios = [f for f in figuras if f.tipo in ("Viga", "Pilar")]
    lajes = [f for f in figuras if f.tipo == "Laje"]
    a = pl.arestas_livres_das_lajes(lajes, apoios)
    for v in a.values():
        v.clear()
    assert pl.arestas_livres_das_lajes(lajes, apoios) == {f.elemento_id: pl.arestas_livres_da_laje(f, apoios)
                                                          for f in lajes}
