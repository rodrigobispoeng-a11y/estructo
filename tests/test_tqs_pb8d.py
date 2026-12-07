"""PB.8d (ponte TQS sem perda, D-1255): treliçada de contorno não retangular, numeração das fundações e nó de
amarração do bloco de vários pilares. Edifícios inventados; oráculos à mão em cada teste."""
import json

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo.elementos import Laje, NervuraLaje, VazioLaje
from estructo.modelo.formas_nervura import FormaNervura
from estructo.tqs import ida

# treliçada TR12 h 12, intereixo 42, bloco de 33 × 120 (o enchimento conferido no ENCHTRE.DAT, S.5d)
FORMA = FormaNervura("TR12 h 12 i 42", "teste", "unidirecional", 0.12, 0.42, 0.33, 0.33, comprimento=1.20)
TRAPEZIO = [(0.0, 0.0), (5.0, 0.0), (4.0, 3.0), (0.0, 3.0)]


def _edificio(vazios):
    fund, tipo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo")
    laje = Laje("L1", tipo="Treliçada", contorno=TRAPEZIO, espessura=0.16)
    laje.nervura = NervuraLaje(FORMA, 0.04, 0.0, 0.0, vazios)
    tipo.lajes.append(laje)
    return Edificio("N", pavimentos=[fund, tipo])


def test_trelicada_nao_retangular_vai_com_os_blocos_da_laje():
    """Trapézio (0;0)–(5;0)–(4;3)–(0;3) com três blocos: dois inteiros (medidas 0 = as da fôrma: 120 ao longo da
    vigota e 33 de largura) e um cortado junto da borda inclinada com 60 cm ao longo da vigota. Vão os três VNERV, pelo
    centro em cm, com as medidas: (100; 50) 120 × 33, (220; 50) 120 × 33, (340; 92) 60 × 33. Nervura LNX = 42 − 33 = 9;
    a laje não sai maciça."""
    e = _edificio([VazioLaje((1.0, 0.5)), VazioLaje((2.2, 0.5)), VazioLaje((3.4, 0.92), 0.60, 0.0)])
    pac = json.loads(json.dumps(ida.pacote(e)))
    n = pac["plantas"][1]["lajes"][0]["nervura"]
    assert n["trelicada"] and n["catalogo_tqs"] == ["EPS LEV Unidirecional", "H12/33/120"]
    assert n["x"] == pytest.approx([9.0, 33.0, 0.0])
    assert [(v["centro"], v["dx"], v["dy"]) for v in n["vazios"]] == [
        ([100.0, 50.0], 120.0, 33.0), ([220.0, 50.0], 120.0, 33.0), ([340.0, 92.0], 60.0, 33.0)]
    assert not any("maciça" in a or "não retangular" in a for a in pac["avisos"])


def test_trelicada_nao_retangular_sem_blocos_sai_macica_com_aviso():
    """Sem blocos lançados o TQS não discretiza a treliçada em grelha (S.5d): sai maciça, com o aviso de distribuir."""
    pac = ida.pacote(_edificio([]))
    assert "nervura" not in pac["plantas"][1]["lajes"][0]
    assert any("não retangular sem os blocos" in a for a in pac["avisos"])
    assert any("treliçada sai como maciça" in a for a in pac["avisos"])
