"""PG.54 (13/12/2026): a busca do arranjo poligonal/circular guarda as seções da 2ª ordem de cada arranjo já avaliado
(como o PG.22 do retângulo). As buscas repetidas da D-2060 (uma por bitola maior) e da troca do estribo não refazem o
método geral do mesmo arranjo, e o resultado é o mesmo da busca sem memória (a mesma função com os mesmos argumentos).
"""
from __future__ import annotations

import re

from estructo.pilares import arranjos, lance_metodo_geral
from estructo.pilares.calculadora import DadosPilar, calcular
from estructo.pilares.opcoes import OpcoesPilar


def _caso():
    d = DadosPilar(forma="circular", b=0.30, comprimento=3.0, le_x=3.0, le_y=3.0, fck=30.0, cobrimento=0.03,
                   estribo_mm=5.0, n=1500.0, mx_topo=60.0, my_topo=30.0, opcoes=OpcoesPilar(folga_bitola_maior=0.10))
    return re.sub(r" at 0x[0-9a-f]+", "", repr(calcular(d).escolha))


def _contando(monkeypatch):
    n = [0]
    orig = lance_metodo_geral.analisar_lance_metodo_geral

    def conta(*a, **k):
        n[0] += 1
        return orig(*a, **k)
    monkeypatch.setattr(lance_metodo_geral, "analisar_lance_metodo_geral", conta)
    return n


def test_mesmo_resultado_com_menos_metodo_geral(monkeypatch):
    n = _contando(monkeypatch)
    arranjos._AVALIADOS.clear()
    com_memoria = _caso()
    feitas = n[0]
    arranjos._AVALIADOS.clear()
    n[0] = 0
    monkeypatch.setattr(arranjos, "_avaliados", lambda *a: None)
    sem_memoria = _caso()
    assert com_memoria == sem_memoria
    assert 0 < feitas < n[0]
