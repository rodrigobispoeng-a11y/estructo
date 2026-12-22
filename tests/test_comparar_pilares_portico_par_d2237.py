"""VI.11d (D-2237, 14/12/2026): a normal dos pilares do Estructo comparada com o pórtico do TQS de mesmo modelo.

- caso 1 do TQS (CARPIL/LISPIL, «N topo (G + Q)»): com viga de transição, a inércia dela × MULETR (D-1846) → pórtico
  enrijecido do Estructo (`portico.enrijecido`);
- casos «- VTN» do FOR*.RSX: transição com a inércia normal e área dos pilares × MULAXI → VTN do Estructo
  (`portico.vtn`);
- sem transição (nenhum dos dois), o pórtico principal (elástico), como antes.
Oráculo: qual snapshot chega a `combinacoes.esforcos_de_pilares` (identidade dos objetos).
"""
from __future__ import annotations

from types import SimpleNamespace

from estructo.analitico import combinacoes as cm
from estructo.aplicacoes.pilares_do_modelo import PorticoResolvido
from estructo.tqs import comparar_pilares as cp


def _snap(nome):
    return SimpleNamespace(nome=nome, casos=[SimpleNamespace(id="PP"), SimpleNamespace(id="Permanente"),
                                             SimpleNamespace(id="Variável")])


def _portico(enrijecido=False, vtn=False):
    p = PorticoResolvido((_snap("elástico"), {"r": "elástico"}, [], []))
    if enrijecido:
        p.enrijecido = (_snap("enrijecido"), {"r": "enrijecido"})
    if vtn:
        p.vtn = (_snap("vtn"), {"r": "vtn"})
    return p


def _usado(monkeypatch, portico, **kw):
    visto = []
    monkeypatch.setattr(cm, "esforcos_de_pilares", lambda s, r, c: visto.append((s.nome, r["r"])) or [])
    cp.normais_verticais(portico, **kw)
    return visto[0]


def test_caso1_pelo_enrijecido(monkeypatch):
    assert _usado(monkeypatch, _portico(enrijecido=True, vtn=True)) == ("enrijecido", "enrijecido")


def test_vtn_pelo_vtn(monkeypatch):
    assert _usado(monkeypatch, _portico(enrijecido=True, vtn=True), vtn=True) == ("vtn", "vtn")


def test_sem_transicao_elastico(monkeypatch):
    assert _usado(monkeypatch, _portico()) == ("elástico", "elástico")
    assert _usado(monkeypatch, _portico(), vtn=True) == ("elástico", "elástico")
