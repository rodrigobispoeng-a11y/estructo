"""AS.9c: cumeeira, rufos, cantos e contorno das aberturas (D-3584).

Oráculos à mão, no galpão de `test_fechamentos_as9a`: 12 × 15 m, 10 %, terças de 200 mm, telha 40/980 passando 0,10 m das pontas."""
import math

import pytest

from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from tests.test_aberturas_met20h import JANELA, PORTAO
from tests.test_fechamentos_as9a import L, _fechada, _parede, _telhado
from tests.test_macros_metalicas_met20d import _por
from tests.test_macros_metalicas_met20e import LATERAL, OITAO

ACO = 7850 * 0.0005          # kg/m² da chapa de 0,50 mm


def _pecas(e, c, tipo=None):
    return [a for a in fc.paginar(e, c).pecas if tipo in (None, a.tipo)]


def _pontos(peca):
    return [p for aba in peca.abas for p in aba]


def test_telhado_tem_uma_cumeeira_e_quatro_rufos():
    """Cumeeira de 15,20 m com duas abas de 0,30 m: 15,2 × 0,60 × 3,925 = 35,80 kg. Rufo: L + 0,10 m com duas abas de 0,20 m."""
    _p, e, _t, telha = _telhado()
    (cumeeira,), rufos = _pecas(e, telha, "Cumeeira"), _pecas(e, telha, "Laterais")
    assert (cumeeira.comprimento, cumeeira.desenvolvimento) == pytest.approx((15.2, 0.60)) and cumeeira.massa == pytest.approx(35.796)
    assert len(rufos) == 4 and all(r.comprimento == pytest.approx(L + 0.1) and r.massa == pytest.approx((L + 0.1) * 0.4 * ACO) for r in rufos)
    assert fc.paginar(e, telha).arremates()["Cumeeira"] == pytest.approx(15.2)


def test_abas_da_cumeeira_se_encontram_no_meio():
    """Eixo da terça do alto em 6,5 + 0,6 = 7,10 m; sobre ela, meia terça e a onda medidas na inclinação: 7,10 + d·√1,01."""
    _p, e, _t, telha = _telhado()
    p = fc.paginar(e, telha)
    (cumeeira,) = [a for a in p.pecas if a.tipo == "Cumeeira"]
    d = 0.100 + p.produto.alto(p.variante) + 0.002
    for aba in cumeeira.abas:
        assert [q[0] for q in aba[:2]] == pytest.approx([6.0, 6.0]) and [q[2] for q in aba[:2]] == pytest.approx([7.1 + d * math.sqrt(1.01)] * 2)
        assert abs(aba[2][0] - 6.0) == pytest.approx(0.30 / math.sqrt(1.01))


def test_canto_de_duas_paredes_conta_uma_vez_e_encosta_nas_duas():
    """A do oitão fica a 0,10 + onda do eixo dos pilares, para fora (y < 0): a aba de dentro da peça da lateral corre nesse plano."""
    _p, e, _f, lateral = _parede(beiral=True)
    sozinha = fc.paginar(e, lateral).arremates()["Cantos"]
    f = _por(e, cj.FECHAMENTO, **OITAO)
    oitao = _por(e, cj.REVESTIR, base=list(f.barras.values())[:1])
    assert fc.paginar(e, lateral).arremates()["Cantos"] == pytest.approx(sozinha) == pytest.approx(13.0)
    p = fc.paginar(e, oitao)
    cantos_juntos = [a for a in p.pecas if a.tipo == "Cantos"]
    d = 0.100 + p.produto.alto(p.variante) + 0.002
    do_lado = _pecas(e, lateral, "Cantos")
    primeiro = min(do_lado, key=lambda a: min(q[1] for q in _pontos(a)))
    assert all(q[1] == pytest.approx(-d) for q in primeiro.abas[1]) and all(q[0] == pytest.approx(-d) for q in primeiro.abas[0])
    # o oitão só tem as peças dos cantos em que não há lateral revestida
    longe = [a for a in cantos_juntos if all(math.dist(a.abas[0][0][:2], b.abas[0][0][:2]) > 1.0 for b in do_lado)]
    assert len(longe) == len(cantos_juntos) and p.arremates()["Cantos"] == pytest.approx(sum(a.comprimento for a in cantos_juntos))


def test_contorno_da_janela_e_do_portao():
    """Janela de 2 × 1 m: 6 m. Portão de 4 × 4 m até o piso: 12 m, sem peça no pé."""
    _p, e, _f, telha = _parede(aberturas=((JANELA, {}), (PORTAO, {"ombreiras": cj.INTEIRAS})))
    pecas = sorted(_pecas(e, telha, "Contorno das aberturas"), key=lambda a: a.comprimento)
    assert [a.comprimento for a in pecas] == pytest.approx([6.0, 12.0]) and [len(a.abas) for a in pecas] == [8, 6]
    assert min(q[2] for q in _pontos(pecas[1])) == pytest.approx(0.0)
    assert fc.paginar(e, telha).arremates()["Contorno das aberturas"] == pytest.approx(18.0)


def test_zero_nao_poe_e_os_metros_ficam():
    _p, e, _t, telha = _telhado(aba=0.0, rufo=0.0)
    p = fc.paginar(e, telha)
    assert p.pecas == [] and p.arremates()["Cumeeira"] == pytest.approx(15.2)
    _p, e, _f, parede = _parede(rufo=0.0)
    p = fc.paginar(e, parede)
    assert p.pecas == [] and p.arremates()["Cantos"] == pytest.approx(12.2)


def test_solido_lista_e_ifc(tmp_path):
    import ifcopenshell

    from estructo.bim.exportar_ifc import exportar_edificio
    from estructo.geometria.solidos_fechamento import de_fechamentos
    p, e, _t, telha = _telhado()
    solidos = [s for s in de_fechamentos(e)[telha.id] if s.arremate]
    assert len(solidos) == 5 and all(_fechada(s) == pytest.approx(s.massa / 7850) for s in solidos)
    itens, _arremates, _avisos = fc.lista(e)
    dobradas = [(i.marca, i.produto, i.quantidade, i.largura, i.comprimento) for i in itens if i.corte == fc.ARREMATE]
    assert dobradas == [("TL1-A1", "Cumeeira, chapa de aço 0,50 mm", 1, 0.60, 15.20), ("TL1-A2", "Rufo lateral, chapa de aço 0,50 mm", 4, 0.40, 6.13)]
    caminho = tmp_path / "galpao.ifc"
    exportar_edificio(e, str(caminho), projeto=p)
    ifc = ifcopenshell.open(str(caminho))
    nomes = [c.Name for c in ifc.by_type("IfcCovering")]
    assert sum(n.startswith("TL1 arremate A") for n in nomes) == 5 and len(nomes) == 37


def test_lateral_revestida_depois_tambem_encosta():
    _p, e, _f, telha = _parede(OITAO)
    f = _por(e, cj.FECHAMENTO, **LATERAL)
    lateral = _por(e, cj.REVESTIR, base=list(f.barras.values())[:1])
    # as peças dos cantos do oitão correm no plano da lateral, a 0,10 + onda do eixo dos pilares; a lateral só tem os cantos que sobram
    p = fc.paginar(e, telha)
    d = 0.100 + p.produto.alto(p.variante) + 0.002
    assert {round(abs(q[0] - 6.0), 6) for a in _pecas(e, telha, "Cantos") for q in a.abas[1]} == {round(6.0 + d, 6)}
    assert fc.paginar(e, lateral).arremates()["Cantos"] < 13.0
