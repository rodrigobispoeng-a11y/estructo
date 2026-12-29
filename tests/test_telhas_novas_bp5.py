"""BP.5: telhas acrescentadas à biblioteca a partir do banco de seções do escritório (D-3761).

Oráculos, todos de catálogo publicado: Regional Telhas (kg por metro da bobina de 1.200 mm e largura útil), Brasilit (peso por peça do
Kalhetão e vão máximo) e Isoeste (peso da Isotelha EPS e da OND-17)."""
import math
from dataclasses import replace

import pytest

from estructo.aco import biblioteca_dados as bd
from estructo.aco import flexao_telha as fx
from estructo.aplicacoes import metalica_telha_detalhes as td
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo import produtos_proprios as pp
from tests.test_fechamentos_as9a import _parede, _produto, _telhado

NOVAS = ("Trapezoidal 35/1050", "Trapezoidal 40/1020", "Trapezoidal 100/952", "Ondulada 17/995", "Isotelha EPS 1000", "Fibrocimento ondulada 177/51", "Fibrocimento Kalhetão 90")


@pytest.mark.parametrize("nome, espessura, util, catalogo", [
    ("Trapezoidal 35/1050", "0,50 mm", 1.050, 4.28), ("Trapezoidal 35/1050", "0,65 mm", 1.050, 5.57), ("Trapezoidal 40/1020", "0,43 mm", 1.020, 3.79),
    ("Trapezoidal 40/1020", "0,65 mm", 1.020, 5.73), ("Trapezoidal 100/952", "0,50 mm", 0.952, 4.72), ("Trapezoidal 100/952", "0,95 mm", 0.952, 8.98)])
def test_peso_contra_a_regional(nome, espessura, util, catalogo):
    """A Regional pesa a bobina com 7.500 kg/m³ (0,50 mm × 1,20 m = 4,50 kg/m); aqui são 7.850, 4,7 % a mais, como nas outras telhas da biblioteca."""
    p = pr.PRODUTOS[nome]
    assert p.util == util and p.variante(espessura).peso == pytest.approx(catalogo * 7850 / 7500, abs=0.012)


def test_pesos_e_vaos_do_fabricante():
    kalhetao = pr.PRODUTOS["Fibrocimento Kalhetão 90"]
    por_peca = {3.0: 55, 3.7: 67, 4.6: 83, 6.0: 109, 6.7: 122, 7.4: 134, 8.2: 149, 9.2: 167}                            # m: kg
    pesos = [kg / m / 0.9 for m, kg in por_peca.items()]
    assert max(pesos) == pytest.approx(kalhetao.variantes[0].peso, abs=0.05) and min(pesos) > 0.97 * kalhetao.variantes[0].peso
    assert kalhetao.alto(kalhetao.variantes[0]) == pytest.approx(0.237) and kalhetao.variantes[0].apoio == 6.5
    assert [(v.peso, v.apoio) for v in pr.PRODUTOS["Fibrocimento ondulada 177/51"].variantes] == [(12.7, 1.69), (16.9, 1.99)]
    for v, kg in zip(pr.PRODUTOS["Fibrocimento ondulada 177/51"].variantes, (48.8, 65.0)):                                # a peça de 3,66 m, seca
        assert v.peso == pytest.approx(kg / 3.66 / 1.05, abs=0.05)
    assert [(v.nome, v.peso) for v in pr.PRODUTOS["Isotelha EPS 1000"].variantes] == [("EPS 30 mm", 9.5), ("EPS 50 mm", 10.0), ("EPS 100 mm", 11.0)]
    assert [v.peso for v in pr.PRODUTOS["Ondulada 17/995"].variantes] == [4.13, 4.81, 6.25]


def test_toda_telha_de_aco_tem_a_onda_da_conta_ou_a_carga_do_catalogo():
    """Os limites da NBR 14762:2010 com que as três ficam de fora: mesa de até 500 vezes a espessura (Tabela 4) e alma de até 200 (9.8.3). Na 100/952 de 0,50 mm: 297/0,46 = 646 e
    √(97² + 76²)/0,46 = 268; na 35/1050 de 0,43 mm, vale de 271/0,39 = 695. A 40/1020 não tem inércia de catálogo com que conferir."""
    assert {p.nome for p in pr.PRODUTOS.values() if p.linha == pr.TELHA} == set(fx.ONDAS) | set(pr.PELO_CATALOGO) and not set(fx.ONDAS) & set(pr.PELO_CATALOGO)
    for o in fx.ONDAS.values():
        assert not o.crista or o.vale / 0.00039 < 500 and o.alma / 0.00039 < 200


@pytest.mark.parametrize("nome", pr.PELO_CATALOGO)
def test_vao_pela_carga_do_catalogo(nome):
    """Terças a 1,507 m e sobrecarga de 0,25 kN/m²: 2,0 kN/m² do catálogo bastam; 0,10 não."""
    for carga, passa in ((0.0, None), (2.0, True), (0.10, False)):
        _p, e, _t, telha = _telhado(**_produto(nome, "0,65 mm"), telha_carga=carga)
        assert "telha_carga" in cj.valendo(telha.tipo, telha.parametros)
        r = fx._da_macro(e, telha, {}, fx.Fatores())                                                                   # noqa: SLF001
        if passa is None:
            assert not r.itens and "falta a carga que a telha aguenta neste vão, do catálogo do fabricante" in r.sem_verificar
        else:
            assert [x.nome for x in r.itens] == [fx.CATALOGO] and (r.itens[0].aproveitamento <= 1) == passa
    _p, e, _t, telha = _telhado(**_produto("Trapezoidal 40/980", "0,65 mm"))
    assert "telha_carga" not in cj.valendo(telha.tipo, telha.parametros)


def test_inclinacao_minima_e_peso_seco(monkeypatch):
    """O galpão tem 10 %."""
    for nome, minima in (("Trapezoidal 35/1050", 0.07), ("Fibrocimento ondulada 177/51", 0.087), ("Fibrocimento Kalhetão 90", 0.09), ("Trapezoidal 40/980", 0.05)):
        p = pr.PRODUTOS[nome]
        assert p.inclinacao == minima
        _p, e, _t, telha = _telhado(**_produto(nome, p.variantes[0].nome), carga=cj.TROCAR)
        avisos = fc.paginar(e, telha).avisos
        assert not any("Inclinação" in a for a in avisos) and any("telha seca" in a for a in avisos) == (p.linha == pr.FIBROCIMENTO)
        monkeypatch.setitem(pr.PRODUTOS, nome, replace(p, inclinacao=0.125))
        assert any("Inclinação de 10,0 %; o catálogo de telhas pede 12,5 % ou mais" in a for a in fc.paginar(e, telha).avisos)


@pytest.mark.parametrize("nome", NOVAS)
def test_cobre_o_telhado_e_a_parede(nome):
    """Água de 15,20 m: 15,20 ÷ largura útil, para cima."""
    p = pr.PRODUTOS[nome]
    v = p.variantes[-1]
    _p, e, _t, telha = _telhado(**_produto(nome, v.nome))
    g = fc.paginar(e, telha)
    fiadas = {c.fiada for c in g.chapas}
    assert len(g.chapas) == 2 * len(fiadas) * math.ceil(15.2 / p.util) and len(fiadas) == (1 if p.comprimento > 6.13 else 2)
    assert g.massa == pytest.approx(sum(c.largura * c.comprimento for c in g.chapas) * v.peso)
    _p, e, _f, telha = _parede(produto=_produto(nome, v.nome))
    assert fc.paginar(e, telha).chapas


@pytest.mark.parametrize("apoio, avisa", [(1.99, False), (1.20, True)])
def test_fibrocimento_pelo_vao_do_fabricante(monkeypatch, apoio, avisa):
    """As terças estão a 1,507 m na água: cabem nos 1,99 m da de 8 mm; com 1,20 m, avisa."""
    p = pr.PRODUTOS["Fibrocimento ondulada 177/51"]
    monkeypatch.setitem(pr.PRODUTOS, p.nome, replace(p, variantes=tuple(replace(v, apoio=apoio) for v in p.variantes)))
    _p, e, _t, telha = _telhado(**_produto(p.nome, "8 mm"))
    g = fc.paginar(e, telha)
    assert any("o fabricante limita" in a for a in g.avisos) == avisa
    assert td.na_terca(g.produto, g.variante) is None
    r = fx._da_macro(e, telha, {}, fx.Fatores())                                                                       # noqa: SLF001
    assert not r.itens and "catálogo do fabricante" in r.sem_verificar[0]


def test_parafuso_da_ondulada_pela_onda():
    for nome in ("Ondulada 17/980", "Ondulada 17/995"):
        p = pr.PRODUTOS[nome]
        assert pr.diametro_do_parafuso(p) == 0.0048 and td.na_terca(p, p.variantes[0])[0].startswith("PFS 10-16")
    p = pr.PRODUTOS["Trapezoidal 100/952"]
    assert pr.diametro_do_parafuso(p) == 0.0055 and td.na_terca(p, p.variantes[0])[0].startswith("PFS 12-14")


@pytest.mark.parametrize("nome", NOVAS)
def test_copia_para_o_escritorio_e_volta_do_json(nome):
    x = pp.de_fabrica(nome, "Cópia")
    assert not pp.problemas(x)
    volta = bd.de_json(bd.PRODUTOS, bd.para_json(x))
    assert volta.variantes == x.variantes and volta.isolante == x.isolante and volta.inclinacao == x.inclinacao and volta.altura == pytest.approx(x.altura)


def test_isolante_e_inclinacao_invalidos():
    x = pp.de_fabrica("Isotelha EPS 1000", "Cópia")
    assert "isolante" in pp.problemas(replace(x, isolante=" ")) and "isolante" in pp.problemas(replace(x, isolante="x" * 21)) and "inclinação" in pp.problemas(replace(x, inclinacao=7.0))
    with pytest.raises(ValueError, match="só a telha termoacústica"):
        bd.de_json(bd.PRODUTOS, bd.para_json(pp.de_fabrica("Trapezoidal 40/980", "Cópia")) | {"isolante": "EPS"})
