"""Pé-direito até o pavimento de BAIXO, como no TQS (pedido do Eng. Rodrigo, 26/11/2026).

A planta de fôrmas é uma vista inferior: o pé-direito do térreo é a distância da fundação ao térreo e o da fundação, que
não tem pavimento abaixo, é zero. Projetos gravados antes (campo `altura`, até o pavimento de cima) abrem convertidos.
Oráculos por cálculo manual, nas docstrings.
"""
import pytest

from estructo.modelo import (Edificio, Obra, Pavimento, Projeto, converter_altura_antiga, garantir_fundacao,
                             pes_direitos_de_alturas)
from estructo.modelo import elementos as el
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario


def _antigo():
    """Edifício no formato antigo (altura até o de cima): Fundação −1,00 (1,00), Térreo 0,00 (3,00), Tipo 3,00
    (2,88 × 8), Cobertura 26,04 (3,00)."""
    return [{"nome": "Fundação", "cota": -1.0, "altura": 1.0, "tipo": "Fundação", "repeticoes": 1},
            {"nome": "Térreo", "cota": 0.0, "altura": 3.0, "tipo": "Térreo", "repeticoes": 1},
            {"nome": "Tipo", "cota": 3.0, "altura": 2.88, "tipo": "Tipo", "repeticoes": 8},
            {"nome": "Cobertura", "cota": 26.04, "altura": 3.0, "tipo": "Cobertura", "repeticoes": 1}]


def test_conversao_do_formato_antigo():
    """Cálculo manual: Fundação, a mais baixa → 0; Térreo: 0,00 − (−1,00) = 1,00; Tipo (repete): a distância entre as
    repetições, 2,88; Cobertura: 26,04 − (3,00 + 7 × 2,88 = 23,16) = 2,88."""
    novos = converter_altura_antiga(_antigo())
    assert [p["pe_direito"] for p in novos] == pytest.approx([0.0, 1.0, 2.88, 2.88])
    assert all("altura" not in p for p in novos)
    assert converter_altura_antiga(novos) is novos                  # já convertido: fica como está
    assert pes_direitos_de_alturas([0.0, 3.0], [3.0, 2.0], [1, 1]) == [0.0, 3.0]


def test_projeto_antigo_abre_convertido():
    proj = Projeto(obra=Obra("X", autores=["A"]), edificios=[Edificio("Torre", pavimentos=[Pavimento("T", 0.0, 0.0)])])
    dados = para_dicionario(proj)
    dados["projeto"]["edificios"][0]["pavimentos"] = _antigo()
    e = de_dicionario(dados).edificios[0]
    assert [p.nome for p in e.pavimentos] == ["Fundação", "Térreo", "Tipo", "Cobertura"]
    assert [p.pe_direito for p in e.pavimentos] == pytest.approx([0.0, 1.0, 2.88, 2.88])
    inst = e.instancias()
    # cada ocorrência: o lance do pilar sobe até a de cima (pelas cotas) e o pé-direito vai até a de baixo
    assert inst[0].altura == pytest.approx(1.0) and inst[0].pe_direito == 0.0          # fundação → térreo
    assert inst[1].altura == pytest.approx(3.0) and inst[1].pe_direito == pytest.approx(1.0)
    assert inst[-2].altura == pytest.approx(2.88)                                         # último tipo → cobertura
    with pytest.raises(AttributeError, match="pe_direito"):
        e.pavimentos[0].altura                                                            # o campo antigo saiu


def test_fundacao_nova_tem_pe_direito_zero_e_o_terreo_fica_com_a_distancia():
    e = Edificio("E", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    fund = garantir_fundacao(e)
    assert (fund.cota, fund.pe_direito) == (-1.0, 0.0)
    assert e.pavimentos[1].pe_direito == 1.0                        # 0,00 − (−1,00)


def test_planta_vizinha():
    e = Edificio("E", pavimentos=[Pavimento("F", -1.0, 0.0, "Fundação", id="F"), Pavimento("T", 0.0, 1.0, id="T"),
                                  Pavimento("C", 3.0, 3.0, id="C")])
    assert el.planta_vizinha(e, "T", +1) == "C" and el.planta_vizinha(e, "T", -1) == "F"
    assert el.planta_vizinha(e, "C", +1) == "" and el.planta_vizinha(e, "F", -1) == ""


# --- D-590 (27/11/2026): o lance do pilar fica na planta de CIMA, como no TQS ------------------------------------
def _quatro():
    """Fundação −1,00; Térreo 0,00 (pé-direito 1,00); Tipo 3,00 × 3 (2,88); Cobertura 11,64 (2,88)."""
    return Edificio("Torre", pavimentos=[Pavimento("Fundação", -1.0, 0.0, "Fundação"),
                                         Pavimento("Térreo", 0.0, 1.0, "Térreo"),
                                         Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=3),
                                         Pavimento("Cobertura", 11.64, 2.88, "Cobertura")])


def _pilar(e, nasce, morre, **kw):
    ids = {p.nome: p.id for p in e.pavimentos}
    p = el.Pilar("P1", nasce_pavimento_id=ids[nasce], morre_pavimento_id=ids[morre], **kw)
    el.sincronizar_lances(e, p)
    e.pilares.append(p)
    return p


def test_lances_ficam_na_planta_de_cima():
    """Pilar da fundação à cobertura. Ocorrências: Fundação −1,00, Térreo 0,00, Tipo 3,00, 5,88, 8,76, Cobertura 11,64
    → 5 lances físicos: −1,00→0,00 (do Térreo), 0,00→3,00, 3,00→5,88, 5,88→8,76 (os três do Tipo) e 8,76→11,64 (da
    Cobertura). A Fundação não tem lance: o pilar nasce no nível dela. Extensão: de −1,00 a 11,64."""
    e = _quatro()
    p = _pilar(e, "Fundação", "Cobertura")
    nomes = {x.id: x.nome for x in e.pavimentos}
    assert [nomes[lc.pavimento_id] for lc in p.lances] == ["Térreo", "Tipo", "Cobertura"]
    trechos = el.trechos_do_pilar(e, p)
    assert [(nomes[t.topo.pavimento_id], t.topo.indice) for t in trechos] == [
        ("Térreo", 1), ("Tipo", 1), ("Tipo", 2), ("Tipo", 3), ("Cobertura", 1)]
    assert [v for t in trechos for v in (t.z0, t.z1)] == pytest.approx(
        [-1.0, 0.0, 0.0, 3.0, 3.0, 5.88, 5.88, 8.76, 8.76, 11.64])
    assert el.extensao_vertical(e, p) == pytest.approx((-1.0, 11.64))
    assert [x.mensagem for x in el.validar_pilar(e, p, "p") if x.severidade == "erro"] == []
    # morre no nível em que nasce: nenhum lance
    assert el.plantas_do_pilar(e, el.Pilar(nasce_pavimento_id=p.nasce_pavimento_id,
                                           morre_pavimento_id=p.nasce_pavimento_id)) == []


def test_planta_mostra_o_lance_que_chega():
    """Na planta do Térreo o pilar passa e mostra a seção do lance que chega (Fundação→Térreo, 20/50); a de cima
    (Térreo→Tipo, 20/40) vem como «(sup)». Na Fundação ele nasce, com a seção do primeiro lance; na Cobertura, morre."""
    from estructo import planta as pl
    e = _quatro()
    p = _pilar(e, "Fundação", "Cobertura")
    ids = {x.nome: x.id for x in e.pavimentos}
    p.lance(ids["Térreo"]).h = 0.50
    p.lance(ids["Tipo"]).h = 0.40
    sit = pl.situacao_do_pilar(e, p, ids["Térreo"])
    assert (sit[0], sit[1].nome, sit[2]) == ("passa", "Térreo", 1)
    assert pl.situacao_do_pilar(e, p, ids["Fundação"])[0:2] == ("nasce", e.pavimentos[1])
    assert pl.situacao_do_pilar(e, p, ids["Cobertura"])[0] == "morre"
    fig = next(f for f in pl.figuras_da_planta(e, ids["Térreo"]) if f.tipo == "Pilar")
    assert fig.dimensao == "20/50" and fig.dimensao_superior == "20/40 (sup)"


def test_arquivo_antigo_converte_os_lances():
    """Formato anterior: lance na planta de BAIXO (Fundação, Térreo, Tipo) e morre = Tipo (a do último lance). Novo:
    morre = Cobertura; o Térreo recebe a seção do lance que chegava a ele (o da Fundação, 20/30), o Tipo a do Térreo
    (20/40) e a Cobertura a do Tipo (20/50). Exceção do Tipo#2 (o lance 5,88→8,76) passa para Tipo#3; a do Tipo#3
    (8,76→11,64) para Cobertura#1; o grampo do editor no lance «Térreo» (0,00→3,00) vai para «Tipo#1»."""
    e = _quatro()
    ids = {x.nome: x.id for x in e.pavimentos}
    proj = Projeto(obra=Obra("X", autores=["A"]), edificios=[e])
    dados = para_dicionario(proj)
    ed = dados["projeto"]["edificios"][0]
    del ed["lances_no_topo"]
    lance = lambda pid, h: {"pavimento_id": pid, "b": 0.20, "h": h, "poligono": None, "abas": None}   # noqa: E731
    base = para_dicionario(Projeto(edificios=[_com_pilar()]))["projeto"]["edificios"][0]["pilares"][0]
    ed["pilares"] = [{**base, "nasce_pavimento_id": ids["Fundação"], "morre_pavimento_id": ids["Tipo"],
                      "lances": [lance(ids["Fundação"], 0.30), lance(ids["Térreo"], 0.40), lance(ids["Tipo"], 0.50)],
                      "excecoes": {f"{ids['Tipo']}#2": {"b": 0.25}, f"{ids['Tipo']}#3": {"b": 0.30}},
                      "grampos_editor": {ids["Térreo"]: {"todas": True}}}]
    p = de_dicionario(dados).edificios[0].pilares[0]
    assert p.morre_pavimento_id == ids["Cobertura"]
    assert [(lc.pavimento_id, lc.h) for lc in p.lances] == [(ids["Térreo"], 0.30), (ids["Tipo"], 0.40),
                                                             (ids["Cobertura"], 0.50)]
    assert p.excecoes == {f"{ids['Tipo']}#3": {"b": 0.25}, f"{ids['Cobertura']}#1": {"b": 0.30}}
    assert p.grampos_editor == {f"{ids['Tipo']}#1": {"todas": True}}
    # gravado de novo, abre igual (já está no formato novo)
    de_novo = de_dicionario(para_dicionario(de_dicionario(dados))).edificios[0].pilares[0]
    assert [(lc.pavimento_id, lc.h) for lc in de_novo.lances] == [(lc.pavimento_id, lc.h) for lc in p.lances]


def _com_pilar():
    e = _quatro()
    _pilar(e, "Fundação", "Cobertura")
    return e
