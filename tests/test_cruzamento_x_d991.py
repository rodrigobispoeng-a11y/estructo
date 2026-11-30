"""D-991 (decisão do Eng. Rodrigo, 29/11/2026, cartão da ponte TQS): no cruzamento em X sem apoio escolhido, a viga mais
alta recebe a mais baixa; com a mesma altura, recebe a de maior b·h³; vigas iguais ficam sem apoio, com a marca «*»
de encontro indefinido. A escolha do usuário (`Viga.apoios`, J.2c) vale antes da regra.

Oráculo: a própria regra aplicada à mão em cada caso. Planta de 6 × 6 m, pilares 20 × 20 nos quatro cantos e no meio
de cada lado; V5 no eixo x = 3 (de y = 0 a 6) e V9 no eixo y = 3 (de x = 0 a 6), cruzando em (3; 3), fora de pilar.
"""
import pytest

from estructo import planta as pl
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import entrada as en


def _caso(v5=(0.20, 0.60), v9=(0.15, 0.40)):
    ed = Edificio("X", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    for k, (x, y) in enumerate(((3.0, 0.0), (3.0, 6.0), (0.0, 3.0), (6.0, 3.0)), start=1):
        p = el.Pilar(f"P{k}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    a = el.Viga("V5", id="V5", b=v5[0], h=v5[1], pontos=[(3.0, 0.0), (3.0, 6.0)])
    b = el.Viga("V9", id="V9", b=v9[0], h=v9[1], pontos=[(0.0, 3.0), (6.0, 3.0)])
    tipo.vigas += [a, b]
    return ed, tipo, a, b


def _figura(ed, tipo, ident):
    return next(f for f in pl.figuras_da_planta(ed, tipo.id) if f.tipo == "Viga" and f.elemento_id == ident)


def _apoios_em_viga(ed, tipo, ident):
    return [p for t, p, _a in _figura(ed, tipo, ident).apoios if t == "viga"]


def test_mais_alta_recebe_a_mais_baixa():
    ed, tipo, _a, _b = _caso()
    assert _apoios_em_viga(ed, tipo, "V9") == [pytest.approx((3.0, 3.0))]
    assert _apoios_em_viga(ed, tipo, "V5") == []
    assert not any(m[0] == "indefinido" for f in ("V5", "V9") for m in _figura(ed, tipo, f).marcas_apoio)
    # a V9 passa a ter dois vãos (apoio na V5); a V5 continua com um
    assert len(en.entrada_da_viga(ed, tipo.id, "V9").vaos) == 2
    assert len(en.entrada_da_viga(ed, tipo.id, "V5").vaos) == 1


def test_mesma_altura_recebe_a_de_maior_bh3():
    ed, tipo, _a, _b = _caso(v5=(0.15, 0.50), v9=(0.20, 0.50))      # V9: 0,20·0,5³ > 0,15·0,5³
    assert _apoios_em_viga(ed, tipo, "V5") == [pytest.approx((3.0, 3.0))]
    assert _apoios_em_viga(ed, tipo, "V9") == []


def test_vigas_iguais_ficam_indefinidas():
    ed, tipo, _a, _b = _caso(v5=(0.20, 0.50), v9=(0.20, 0.50))
    assert _apoios_em_viga(ed, tipo, "V5") == _apoios_em_viga(ed, tipo, "V9") == []
    marcas = [m for f in ("V5", "V9") for m in _figura(ed, tipo, f).marcas_apoio if m[0] == "indefinido"]
    assert len(marcas) == 1


def test_escolha_do_usuario_vale_antes_da_regra():
    ed, tipo, a, _b = _caso()
    a.apoios = ["V9"]                         # a V5 (mais alta) apoiada na V9, por escolha
    assert _apoios_em_viga(ed, tipo, "V5") == [pytest.approx((3.0, 3.0))]
    assert _apoios_em_viga(ed, tipo, "V9") == []


def test_regra_no_modelo_e_a_mesma():
    _ed, _tipo, a, b = _caso()
    assert pl.recebe_no_x(a, b) == "V5" and pl.recebe_no_x(b, a) == "V5"
    _ed, _tipo, a, b = _caso(v5=(0.20, 0.50), v9=(0.20, 0.50))
    assert pl.recebe_no_x(a, b) is None
