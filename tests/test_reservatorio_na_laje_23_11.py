"""Pedido do Eng. Rodrigo (23/11/2026 10h33): a carga de reservatório tem de estar contida inteiramente na laje.
Oráculo à mão: laje quadrada de 0 a 4 m; reservatório de 1,0 m de diâmetro (raio 0,5)."""
from __future__ import annotations

from types import SimpleNamespace

from estructo.cargas.posicao import MENSAGEM_RESERVATORIO_FORA, reservatorio_na_laje


def _pav(furos=(), aberturas=()):
    laje = SimpleNamespace(id="L1", contorno=[(0, 0), (4, 0), (4, 4), (0, 4)], furos=list(furos))
    return SimpleNamespace(lajes=[laje], aberturas=list(aberturas))


def test_circulo_dentro_na_borda_e_fora():
    assert reservatorio_na_laje(_pav(), (2.0, 2.0), 1.0) == ("L1", "")
    assert reservatorio_na_laje(_pav(), (0.5, 0.5), 1.0) == ("L1", "")      # tangente às bordas: ainda contido
    assert reservatorio_na_laje(_pav(), (0.4, 2.0), 1.0) == ("", MENSAGEM_RESERVATORIO_FORA)   # 0,1 m para fora
    assert reservatorio_na_laje(_pav(), (10.0, 10.0), 1.0)[0] == ""           # no vazio


def test_circulo_sobre_furo_ou_abertura_nao_vale():
    furo = [(1.8, 1.8), (2.2, 1.8), (2.2, 2.2), (1.8, 2.2)]
    assert reservatorio_na_laje(_pav(furos=[furo]), (2.0, 2.0), 1.0)[0] == ""
    abertura = SimpleNamespace(contorno=[(2.3, 1.8), (2.7, 1.8), (2.7, 2.2), (2.3, 2.2)])
    assert reservatorio_na_laje(_pav(aberturas=[abertura]), (2.0, 2.0), 1.0)[0] == ""
    assert reservatorio_na_laje(_pav(aberturas=[abertura]), (1.0, 1.0), 1.0) == ("L1", "")
