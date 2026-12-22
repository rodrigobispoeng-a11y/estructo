"""VI.11h (D-2301, 14/12/2026): momentos do pilar com produto de inércia (L, U assimétrico) comparados com o TQS nos
eixos principais da seção.

O TQS dá os momentos do pilar poligonal nos eixos principais (no .POR da obra-padrão, o ponto de referência da barra
do P1, L 40×40 no canto, fica na diagonal; a CARPIL e o RSX dão um eixo com quase todo o momento e o outro pequeno).
O Estructo dava |Mx| e |My| globais; agora projeta o momento das pontas nos eixos principais da seção do lance.

Oráculo à mão (Gere e Goodno, *Mecânica dos Materiais*, 7.ª ed., 12.8 e 12.9):
- Iy = Iz = 1, Iyz = 0,5 (unidades arbitrárias), y local = x global, z local = y global:
  tan 2θ = −2·0,5/(1 − 1) → 2θ = −90°, θ = −45°;
  u1 = y·cos θ + z·sen θ = (0,7071; −0,7071), u2 = −y·sen θ + z·cos θ = (0,7071; 0,7071);
- momento (Mx, My) = (5; 5) kN·m nas duas pontas: M1 = 5·0,7071 − 5·0,7071 = 0; M2 = 5·0,7071 + 5·0,7071 = 7,071;
- m_maior = 7,071 e m_menor = 0 (antes: 5 e 5).
Sem Iyz (retângulo), os eixos globais, como antes.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.aplicacoes.pilares_do_modelo import PorticoResolvido
from estructo.tqs import comparar_pilares as cp


def _portico(iyz):
    origem = (SimpleNamespace(elemento_id="P1", motivo="lance_pilar", ocorrencia=0, intervalo=(0.0, 3.0)),)
    barra = SimpleNamespace(id="b1", tipo="portico", no_i="n0", no_j="n1", secao_id="S1", origem=origem)
    secao = SimpleNamespace(id="S1", iy=1.0, iz=1.0, iyz=iyz)
    nos = {"n0": SimpleNamespace(planta_id="FUND"), "n1": SimpleNamespace(planta_id="PISO1")}
    snap = SimpleNamespace(barras=[barra], secoes=[secao], no=lambda i: nos[i],
                           casos=[SimpleNamespace(id="PP"), SimpleNamespace(id="Permanente"),
                                  SimpleNamespace(id="Variável")])
    eixos = {"b1": ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))}
    return PorticoResolvido((snap, {"c": SimpleNamespace(eixos=eixos)}, [], []))


def _esforcos(_s, _r, _c):
    return [SimpleNamespace(pilar="P1", lance="PISO1", estacao=est, cota=z, N=100.0, Mx=5.0, My=5.0)
            for est, z in (("base", 0.0), ("topo", 3.0))]


def test_l_nos_eixos_principais(monkeypatch):
    monkeypatch.setattr(cm, "esforcos_de_pilares", _esforcos)
    (lance,) = cp.normais_verticais(_portico(0.5))["P1"]
    assert lance.m_maior == pytest.approx(5.0 * math.sqrt(2.0), abs=1e-9)
    assert lance.m_menor == pytest.approx(0.0, abs=1e-9)


def test_sem_iyz_eixos_globais(monkeypatch):
    monkeypatch.setattr(cm, "esforcos_de_pilares", _esforcos)
    (lance,) = cp.normais_verticais(_portico(0.0))["P1"]
    assert (lance.m_maior, lance.m_menor) == (5.0, 5.0)


def _portico_girado(graus):
    """Retângulo (Iyz = 0) com os eixos locais girados de `graus` em planta (pilar girado, VI.11c)."""
    p = _portico(0.0)
    snap, res = p[0], p[1]
    a = math.radians(graus)
    res["c"].eixos["b1"] = ((0.0, 0.0, 1.0), (math.cos(a), math.sin(a), 0.0), (-math.sin(a), math.cos(a), 0.0))
    return p


def test_retangulo_girado_nos_eixos_da_secao(monkeypatch):
    """VI.11c (D-2367): o pilar retangular girado (P2 a 30° do modelo de geometria especial) é comparado nos eixos da
    seção, como a CARPIL do TQS dá. Oráculo à mão: y = (cos 30°; sen 30°), z = (−sen 30°; cos 30°); (Mx, My) = (24; 0)
    → M1 = 24·cos 30° = 20,785, M2 = −24·sen 30° = −12,0 (antes: 24 e 0)."""
    def esf(_s, _r, _c):
        return [SimpleNamespace(pilar="P1", lance="PISO1", estacao=est, cota=z, N=100.0, Mx=24.0, My=0.0)
                for est, z in (("base", 0.0), ("topo", 3.0))]
    monkeypatch.setattr(cm, "esforcos_de_pilares", esf)
    (lance,) = cp.normais_verticais(_portico_girado(30.0))["P1"]
    assert lance.m_maior == pytest.approx(24.0 * math.cos(math.radians(30.0)), abs=1e-9)
    assert lance.m_menor == pytest.approx(12.0, abs=1e-9)


def test_retangulo_alinhado_continua_global(monkeypatch):
    monkeypatch.setattr(cm, "esforcos_de_pilares", _esforcos)
    (lance,) = cp.normais_verticais(_portico_girado(90.0))["P1"]
    assert (lance.m_maior, lance.m_menor) == (5.0, 5.0)
