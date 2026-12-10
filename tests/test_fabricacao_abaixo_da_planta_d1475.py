"""D-1475 (10/12/2026, Eng. Rodrigo: fabricação e tabela de vigotas preferencialmente na folha da positiva,
redistribuindo linhas e colunas): com a planta larga, a fabricação vai embaixo dela em pares de colunas equilibrados.
Oráculo à mão: altura útil 540 mm, planta 242 mm, espaço 20 mm, título 10 mm → 268 mm → 6 linhas de 40 mm; 21 tipos
→ 4 pares (≤ 600 mm de largura útil a 100 mm por par) → 6 linhas por par (21/4 arredondado para cima)."""
from types import SimpleNamespace as NS

from estructo.aplicacoes import trelicada_desenho as td


def _medidas(monkeypatch, planta, coluna):
    def larg(doc, escala):
        return {"planta": planta[0], "coluna": coluna}.get(doc, 0.0)

    def alt(doc, escala):
        return {"planta": planta[1]}.get(doc, 0.0)
    monkeypatch.setattr(td, "_largura_mm", larg)
    monkeypatch.setattr(td, "_altura_mm", alt)
    pedidos = []
    monkeypatch.setattr(td, "documento_fabricacao", lambda pav, tab, escala, linhas=None: pedidos.append(linhas) or "fab")
    return pedidos


def test_planta_larga_fabricacao_embaixo(monkeypatch):
    pedidos = _medidas(monkeypatch, (520.0, 242.0), 200.0)
    assert td._fabricacao_abaixo_da_planta(NS(), [], 50, "planta", "coluna", 21) == "fab"
    assert pedidos == [6]


def test_coluna_cabe_ao_lado_fica_como_estava(monkeypatch):
    pedidos = _medidas(monkeypatch, (300.0, 242.0), 200.0)
    assert td._fabricacao_abaixo_da_planta(NS(), [], 50, "planta", "coluna", 21) is None and pedidos == []


def test_planta_alta_sem_linha_embaixo(monkeypatch):
    _medidas(monkeypatch, (520.0, 500.0), 200.0)
    assert td._fabricacao_abaixo_da_planta(NS(), [], 50, "planta", "coluna", 21) is None
