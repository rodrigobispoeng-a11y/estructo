"""Revisão de 26/12/2026: a parte da obra com vigas de nível intermediário que nenhum parafuso prende a um pilar (soldadas ou soltas) não derruba as
pranchas quando há outra torre na obra."""
from types import SimpleNamespace as NS

import numpy as np

from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_elevacoes as me
from estructo.modelo import pecas_detalhadas as pd


def _viga(x0, x1, y, z):
    a, b = np.array([x0, y, z], float), np.array([x1, y, z], float)
    return NS(elemento=pd.VIGA, pontas=(a, b), T=a, caixa=(a - 50, b + 50))


def _pilar(x, y):
    p = np.array([x, y, 0.0], float)
    return NS(elemento=pd.PILAR, T=p, perfil="W150", caixa=(p - 50, p + (50, 50, 6000)))


def test_torre_sem_pilar_ao_lado_de_outra(monkeypatch):
    cheio = [_viga(0, 20000, 2000 * k, 6000) for k in range(8)]
    presa, solta = _viga(0, 3000, 0, 3000), _viga(15000, 18000, 0, 3000)
    p1, p2, sem_no = _pilar(0, 0), _pilar(3000, 0), _pilar(0, 2500)
    monkeypatch.setattr(mc, "nos", lambda _c: [NS(apoio=p1, vigas=[presa]), NS(apoio=p2, vigas=[presa])])
    cena = NS(vigas=[*cheio, presa, solta], pilares=[p1, p2, sem_no], pecas=[], lajes=[])
    ts = me.torres(cena, [NS(z=3000, vigas=[presa, solta]), NS(z=6000, vigas=cheio)])
    assert [(t.vigas, t.pilares) for t in ts] == [([presa], [p1, p2, sem_no]), ([solta], [])]
