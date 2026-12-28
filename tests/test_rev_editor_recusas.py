"""REV (26/12/2026), editor de armaduras e folha: a barra que a viga recusa sai do desenho; a barra da folha e os botões da laje
seguem o que está na tela."""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from tests.test_editor_nao_fecha_25_11 import _de_cima, _editor, janela  # noqa: F401  (fixture)


def _n2(e):
    return next(o for o in _de_cima(e.vista.doc) if o.ferro.bitola == 10)


def _encurtar(e, o):
    """A ponta da barra puxada 20 cm para dentro, como pelo grip."""
    (x, y), (x1, _y1) = o.ferro.pontos[0], o.ferro.pontos[-1]
    return e.vista.executar(cd.mover_vertice(e.vista.doc, o.id, 0, (x + (0.2 if x1 > x else -0.2), y), alinhado=True))


def test_barra_que_a_armacao_nao_aceita_volta_no_desenho(janela, qtbot, monkeypatch):  # noqa: F811
    """O aviso aparecia, mas a barra ficava mudada no desenho e a viga, como antes."""
    from estructo.vigas import juncao
    _ed, v, _doc, e = _editor(janela, qtbot)
    antes, n2 = [o for o in e.vista.doc.objetos], _n2(e)

    def recusar(*_a, **_k):
        raise ValueError("ferro editado inválido")
    monkeypatch.setattr(juncao, "especificacao_editar", recusar)
    assert not _encurtar(e, n2)
    assert e.vista.doc.objetos == antes and not e.vista.historico.pode_refazer
    assert e.juntar_pedido is None and v.edicoes_armadura == [] and "inválido" in e.mensagem.text()


def test_barra_que_o_modelo_recusa_volta_no_desenho(janela, qtbot, monkeypatch):  # noqa: F811
    """Recusada pelo modelo, a barra mudada já estava gravada no detalhe e continuava nele."""
    ed, v, _doc, e = _editor(janela, qtbot)
    n2 = _n2(e)
    executar = janela._executar_dominio
    monkeypatch.setattr(janela, "_executar_dominio",
                        lambda dif, *a, **k: False if any(x.depois is not None and getattr(x.depois, "id", "") == v.id
                                                          for x in dif.alterados) else executar(dif, *a, **k))
    abertos = []
    trocar = e.trocar_documento
    monkeypatch.setattr(e, "trocar_documento", lambda d: abertos.append(trocar(d)))
    pontos = list(n2.ferro.pontos)
    assert _encurtar(e, n2)
    assert next(o for o in e.vista.doc.objetos if o.id == n2.id).ferro.pontos != pontos
    qtbot.waitUntil(lambda: bool(abertos), timeout=20000)
    qtbot.wait(50)
    assert v.edicoes_armadura == [] and e.juntar_pedido is None
    assert next(o for o in e.vista.doc.objetos if o.id == n2.id).ferro.pontos == pontos


def test_tirar_o_desenho_da_folha_avisa_a_selecao(qtbot, tmp_path):
    from tests.test_folha_navegacao_25_11 import _janela_com_folha
    j, ed = _janela_com_folha(qtbot, tmp_path)
    aba = j.abrir_folha(ed.id, ed.folhas[0].id)
    aba.documentos.setCurrentIndex(0)
    assert aba.inserir_documento() and aba.escala.isEnabled()
    aba.vista.confirmar_exclusao = lambda _t: True
    assert aba.vista.apagar_selecionada()
    assert not aba.escala.isEnabled()


def test_planta_negativa_na_mesma_janela_marca_momentos_negativos(qtbot):
    """Ao passar da planta positiva à negativa, o botão e as faixas continuavam nos momentos positivos."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.lajes import visualizar as lv
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from tests.test_fatia_laje_continuidade import caso_duas
    proj, ed, _ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    ed.documentos.extend(d for d in ld.documentos(proj, ed)[0] if (d.aplicacao or {}).get("tipo") == "laje")
    ids = [i for _r, i in lv.plantas_do_pavimento(ed, ed.documentos[0])][:2]
    positiva, negativa = (next(d for d in ed.documentos if d.id == i) for i in ids)
    j = JanelaDocumentoProjeto(positiva, projeto=proj, edificio=ed)
    qtbot.addWidget(j)

    def marcados():
        return [j.ribbon.botoes[f"editor.momentos_{n}"].isChecked() for n in ("positivos", "negativos")]
    assert marcados() == [True, False]
    j.trocar_documento(negativa)
    assert marcados() == [False, True]
    j._laje_estado["tipo"] = "M+"
    j.trocar_documento(negativa)                       # a mesma planta refeita: vale o que se escolheu
    assert j._laje_estado["tipo"] == "M+"
    j.alternar_armaduras()
    j.trocar_documento(positiva)
    ferro = next(o for o in j.vista.doc.objetos if o.ferro is not None)
    assert marcados() == [True, False] and j.vista._oculto(ferro)
