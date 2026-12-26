"""22/11/2026 (decisão do Eng. Rodrigo): sem o botão Seções; a lista da barra de opções vem das b × h já usadas no
edifício. Oráculo: contagem à mão das seções distintas do modelo montado no teste."""
from estructo.modelo import Edificio, Pavimento, Secao
from estructo.modelo import elementos as el
from estructo.modelo.catalogo_secoes import lista_da_barra, secoes_do_modelo


def _ed():
    e = Edificio("T")
    pav = Pavimento("Tipo")
    e.pavimentos.append(pav)
    for b, h in ((0.20, 0.40), (0.20, 0.40), (0.30, 0.60)):
        p = el.Pilar("P")
        p.lances = [el.LancePilar(pav.id, b=b, h=h)]
        e.pilares.append(p)
    pav.vigas = [el.Viga(b=0.15, h=0.50), el.Viga(b=0.15, h=0.50 + 1e-6), el.Viga(b=0.19, h=0.60)]
    return e


def test_secoes_distintas_por_tipo():
    e = _ed()
    assert secoes_do_modelo(e, "P") == [(0.20, 0.40), (0.30, 0.60)]           # 3 lances, 2 seções
    assert secoes_do_modelo(e, "V") == [(0.15, 0.50), (0.19, 0.60)]           # 1e-6 m é a mesma seção
    assert secoes_do_modelo(None, "P") == [] and secoes_do_modelo(e, "L") == []


def test_lista_usa_o_nome_do_catalogo_quando_existe():
    cat = [Secao("P01 20x40", "retangular", {"b": 0.20, "h": 0.40}),
           Secao("P02 50x50", "retangular", {"b": 0.50, "h": 0.50})]          # não usada: fica fora
    lista = lista_da_barra(cat, _ed(), "P")
    assert [(n, b, h) for n, _i, b, h in lista] == [("P01 20x40", 0.20, 0.40), ("P 30x60", 0.30, 0.60)]
    assert lista[0][1] == cat[0].id and lista[1][1].startswith("modelo:")
