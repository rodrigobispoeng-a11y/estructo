"""IU.F124 (16/12/2026, cortar os tempos do modelador): índice das figuras do ativo por tipo.

Oráculo: o filtro por extenso de sempre (`f.camada == "ativo" and f.tipo in tipos`, na ordem das figuras) e, para as
âncoras das cotas, a conta dos pilares como era antes (vértices e centro de cada seção do ativo, na ordem das figuras).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from estructo import planta as pl
from estructo.desenho import cotas as ct
from estructo.geometria.poligonos import centroide

EXEMPLO = Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


@pytest.fixture(scope="module")
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO))


def _por_extenso(figuras, tipos):
    return tuple(f for f in figuras if f.camada == "ativo" and f.tipo in tipos)


def test_figuras_ativas_iguais_ao_filtro(obra):
    combinacoes = [("Viga",), ("Pilar",), ("Laje",), ("Viga", "Pilar"), ("Pilar", "Viga"), ("Viga", "Bordo"),
                   ("Cubeta",), ("Inexistente",), (), ("Laje", "Viga", "Pilar", "Laje")]
    for ed in obra.edificios:
        for pav in ed.pavimentos:
            figuras = pl.figuras_da_planta(ed, pav.id)
            for tipos in combinacoes:
                assert pl.figuras_ativas(figuras, tipos) == _por_extenso(figuras, tipos)
            for tipo in pl.tipos_ativos(figuras):
                assert pl.elementos_ativos(figuras, tipo) == {f.elemento_id for f in _por_extenso(figuras, (tipo,))}
            assert set(pl.tipos_ativos(figuras)) == {f.tipo for f in figuras if f.camada == "ativo"}


def test_lista_nova_ou_aumentada_refaz_o_indice(obra):
    ed = obra.edificios[0]
    pav = max(ed.pavimentos, key=lambda p: len(p.vigas))
    figuras = pl.figuras_da_planta(ed, pav.id)
    vigas = pl.figuras_ativas(figuras, ("Viga",))
    figuras += figuras[:3]                       # a mesma lista, aumentada no lugar
    assert pl.figuras_ativas(figuras, ("Viga",)) == _por_extenso(figuras, ("Viga",))
    copia = list(reversed(figuras))              # outra lista
    assert pl.figuras_ativas(copia, ("Viga",)) == _por_extenso(copia, ("Viga",))
    assert pl.figuras_ativas([], ("Viga",)) == ()
    assert vigas == _por_extenso(figuras[:-3], ("Viga",))


def _ancoras_dos_pilares_por_extenso(figuras) -> dict:
    mapa = {}
    for f in figuras:
        if f.tipo == "Pilar" and f.camada == "ativo" and f.contornos:
            n = len(f.contornos[0])
            for k, q in enumerate(f.contornos[0]):
                mapa[f"{f.elemento_id}|n{n}v{k}"] = (float(q[0]), float(q[1]))
            try:
                c = centroide(f.contornos[0])
            except ValueError:
                continue
            mapa[f"{f.elemento_id}|n{n}c"] = (float(c[0]), float(c[1]))
    return mapa


def test_ancoras_dos_pilares_iguais(obra):
    for ed in obra.edificios:
        for pav in ed.pavimentos:
            figuras = pl.figuras_da_planta(ed, pav.id)
            mapa = ct.mapa_de_ancoras(ed, pav, figuras)
            esperado = _ancoras_dos_pilares_por_extenso(figuras)
            pilares = [(k, v) for k, v in mapa.items() if k in esperado]
            assert pilares == list(esperado.items())          # mesmos pontos, na mesma ordem
            assert ct.mapa_de_ancoras(ed, pav, figuras) == mapa  # guardados pelo objeto: o mesmo de novo
