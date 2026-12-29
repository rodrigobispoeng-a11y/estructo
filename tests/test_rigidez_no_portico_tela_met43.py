"""MET.43: o aviso de que a rigidez calculada não é a do pórtico e o botão «Levar a rigidez ao pórtico», na lista, na calculadora e no painel."""
from __future__ import annotations

from test_ligacoes_do_projeto_tela_met29 import (  # noqa: F401 (fixture)
    edificio,
    item_da,
    j,
)

from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_projeto as lgp
from estructo_ui.janelas.elementos import (
    AtributosBarraMetalica,
    descricao_barra_metalica,
)

LEVAR = "Levar a rigidez ao pórtico"


def com_rigidez(j, x, sj: float) -> None:  # noqa: F811
    y = lj.copy.deepcopy(x)
    y.origem = lgp.DIGITADOS
    y.resultado = {"ok": True, "aproveitamento": 0.5, "governa": "Chapas", "caso": "ELU 1", "assinatura": lgp.assinatura(y.entrada),
                   "rigidez": {"viga": {"sj": sj, "sj_ini": sj, "ei": 17000.0, "momento": 40.0, "caso": "ELU 1", "medida": True}}}
    assert j.ligacoes.guardar(y)


def molas(j) -> set[float]:  # noqa: F811
    e = edificio(j)
    return {a["sj"] for p in e.pavimentos for v in p.vigas for a in v.articulacoes if "sj" in a} | {m["sj"] for b in e.barras_metalicas for m in b.semirrigidas.values()}


def de_mesa(j):  # noqa: F811
    return next(x for x in edificio(j).ligacoes_projeto if x.no == lgp.MESA)


def test_lista_avisa_e_leva(j, qtbot):  # noqa: F811
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    x = de_mesa(j)
    assert lista.botoes["rigidez"].text() == LEVAR and not lista.botoes["rigidez"].isEnabled()
    com_rigidez(j, x, 7000.0)
    qtbot.waitUntil(lista.botoes["rigidez"].isEnabled)
    assert x.nome in lista.nota.text() and "rigidez" in lista.nota.text() and not lista.nota.isHidden()
    no = item_da(lista, x.nome).child(0)
    assert "Semirrígida no cálculo, engastada no modelo" in no.text(5)
    lista.botoes["rigidez"].click()
    assert molas(j) == {7000.0} and "Ficaram fora" not in lista.aviso.text()
    assert "levada ao pórtico" in lista.aviso.text() and "calcule" in lista.aviso.text()
    qtbot.waitUntil(lambda: not lista.botoes["rigidez"].isEnabled())
    assert "rigidez" not in lista.nota.text() and "no cálculo" not in item_da(lista, x.nome).child(0).text(5)
    j.desfazer_modelo()
    assert not molas(j)
    qtbot.waitUntil(lista.botoes["rigidez"].isEnabled)


def test_calculadora_avisa_e_leva(j, qtbot):  # noqa: F811
    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    com_rigidez(j, de_mesa(j), 7000.0)
    v = j.ligacoes.abrir(de_mesa(j).id)
    assert not v.rigidez_bt.isHidden() and v.rigidez_bt.text() == LEVAR
    assert "semirrígida" in v.calc.faixa.texto.text() and "engastada" in v.calc.faixa.texto.text()
    v.rigidez_bt.click()
    assert v.rigidez_bt.isHidden() and "levada ao pórtico" in v.calc.faixa.texto.text()
    assert molas(j) == {7000.0}


def test_painel_mostra_a_mola_e_o_engaste_a_tira(j):  # noqa: F811
    e = edificio(j)
    b = e.barras_metalicas[0]
    b.articulada_inicio, b.semirrigidas = False, {"inicio": {"sj": 7000.0, "lateral_livre": False}}
    a = AtributosBarraMetalica(b, e)
    p = next(p for p in descricao_barra_metalica(e, [a]).propriedades if p.chave == "articulada_inicio")
    assert a.get("articulada_inicio") in [v for _t, v in p.opcoes] and "Semirrígido" in p.opcoes[-1][0]
    fim = next(p for p in descricao_barra_metalica(e, [a]).propriedades if p.chave == "articulada_fim")
    assert len(fim.opcoes) == 2
    assert AtributosBarraMetalica.comando(e, [a], {"articulada_inicio": a.get("articulada_inicio")}) is None
    dif = AtributosBarraMetalica.comando(e, [a], {"articulada_inicio": False})
    assert dif.alterados[0].depois.semirrigidas == {} and not dif.alterados[0].depois.articulada_inicio
    dif = AtributosBarraMetalica.comando(e, [a], {"articulada_inicio": True})
    assert dif.alterados[0].depois.semirrigidas == {} and dif.alterados[0].depois.articulada_inicio
    assert isinstance(b, bm.BarraMetalica)
