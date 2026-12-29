"""MET.43c: a base na lista de ligações, no botão «Levar a rigidez ao pórtico» e no painel do pilar."""
from __future__ import annotations

from test_ligacoes_do_projeto_tela_met29 import (  # noqa: F401 (fixture)
    edificio,
    item_da,
    j,
)
from test_rigidez_no_portico_tela_met43 import com_rigidez

from estructo.modelo import ligacoes_projeto as lgp
from estructo_ui.janelas.elementos import MOLA, AtributosPilar, descricao_pilar


def test_lista_avisa_a_base_e_leva(j, qtbot):  # noqa: F811
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    x = next(x for x in edificio(j).ligacoes_projeto if x.no == lgp.BASE)
    com_rigidez(j, x, 7000.0)
    qtbot.waitUntil(lista.botoes["rigidez"].isEnabled)
    assert "no pé do pilar" in lista.nota.text()
    assert "Semirrígida no cálculo, engastada no modelo" in item_da(lista, x.nome).child(0).text(5)
    lista.botoes["rigidez"].click()
    com_mola = [p for p in edificio(j).pilares if p.semirrigidas]
    assert len(com_mola) == len(x.lugares) and {p.semirrigidas["base"]["sj"] for p in com_mola} == {7000.0}
    assert f"em {len(com_mola)} base" in lista.aviso.text() and "ponta de viga" not in lista.aviso.text()
    j.desfazer_modelo()
    assert not any(p.semirrigidas for p in edificio(j).pilares)


def test_painel_do_pilar_mostra_a_mola_e_a_escolha_a_tira(j):  # noqa: F811
    e = edificio(j)
    p = e.pilares[0]
    p.semirrigidas = {"base": {"sj": 7000.0, "lateral_livre": False}}
    a = AtributosPilar(e, p, None)
    campo = next(q for q in descricao_pilar(e, [a]).propriedades if q.chave == "base_articulada_portico")
    assert a.get(campo.chave) == MOLA and campo.opcoes[-1][1] == MOLA and campo.opcoes[-1][0].startswith("Semirrígida (")
    a[campo.chave] = MOLA
    assert p.semirrigidas and not p.base_articulada_portico
    a[campo.chave] = False
    assert p.semirrigidas == {} and a.get(campo.chave) is False
    assert len(next(q for q in descricao_pilar(e, [a]).propriedades if q.chave == campo.chave).opcoes) == 2


def test_repetir_vale_so_com_a_base_escolhida(j, qtbot):  # noqa: F811
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    qtbot.waitUntil(lista.botoes["repetir"].isEnabled)
    base = next(x for x in edificio(j).ligacoes_projeto if x.no == lgp.BASE)
    lista.arvore.setCurrentItem(item_da(lista, base.nome))
    assert lista.escolhidas_ids() == [base.id] and lista.botoes["repetir"].isEnabled()
