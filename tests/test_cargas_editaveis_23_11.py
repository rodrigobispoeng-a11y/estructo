"""Pedido do Eng. Rodrigo (23/11/2026 10h50): «para todas as cargas inseridas, deve ser possível selecionar, arrastar,
editar, apagar». As soltas (pontual, reservatório, cobertura, impacto) já tinham ID, mas a seleção as perdia (não
estavam entre os objetos fora da árvore). As de dentro da laje e da viga (adicional, região, parede, carga na viga)
ganham um ID derivado (`cargas_internas`), como as cubetas."""
from __future__ import annotations

import pytest

from estructo.modelo import cargas_internas as ci
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from tests.test_cortes_edicao import _janela

CA, CL = el.CargaAplicada, el.CargaLinearLaje


def _l1(tipo):
    lj = next(x for x in tipo.lajes if x.nome == "L1")
    xs, ys = [q[0] for q in lj.contorno], [q[1] for q in lj.contorno]
    return lj, (min(xs), min(ys), max(xs), max(ys))


def _com_cargas(janela, ed, tipo):
    lj, (x0, y0, x1, y1) = _l1(tipo)
    reg = [(x0 + 0.5, y0 + 0.5), (x0 + 1.5, y0 + 0.5), (x0 + 1.5, y0 + 1.5), (x0 + 0.5, y0 + 1.5)]
    parede = [(x1 - 0.8, y0 + 0.5), (x1 - 0.8, y1 - 0.5)]
    assert janela._executar_dominio(cm.alterar(ed, lj.id, cargas=[CA(valor=1.0), CA(valor=2.0, regiao=reg)],
                                               cargas_lineares=[CL(pontos=parede, valor=5.0)]))
    vg = tipo.vigas[0]
    assert janela._executar_dominio(cm.alterar(ed, vg.id, cargas=[CA(valor=3.0)]))
    return lj, vg


def _fechar(janela):
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_ids_derivados_e_comandos_do_dominio():
    from tools.exemplo_3d import edificio_exemplo
    from tests.test_vista_planta import _pav
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    lj, (x0, y0, x1, y1) = _l1(tipo)
    reg = [(x0 + 0.5, y0 + 0.5), (x0 + 1.5, y0 + 0.5), (x0 + 1.5, y0 + 1.5)]
    cm.aplicar(ed, cm.alterar(ed, lj.id, cargas=[CA(valor=1.0), CA(valor=4.0), CA(valor=2.0, regiao=reg)]))
    ids = ci.ids_da_laje(lj)
    assert ids == [ci.id_da_carga(lj.id, "cargas", [0, 1]), ci.id_da_carga(lj.id, "cargas", 2)]
    assert ci.carga_do_id(ids[0]) == (lj.id, "cargas", (0, 1))
    # mover a região: anda 0,2 m em x; a adicional (a laje inteira) não tem posição própria
    dif = cm.mover(ed, ids, 0.2, 0.0)
    cm.aplicar(ed, dif)
    assert lj.cargas[2].regiao[0] == pytest.approx((x0 + 0.7, y0 + 0.5))
    with pytest.raises(cm.ComandoRecusado, match="contida inteiramente na laje"):
        cm.mover(ed, [ids[1]], 500.0, 0.0)
    # apagar sai só a carga; o dono fica; o desfazer devolve
    dif = cm.apagar(ed, [ids[0]])
    cm.aplicar(ed, dif)
    assert [c.valor for c in lj.cargas] == [2.0]
    cm.reverter(ed, dif)
    assert [c.valor for c in lj.cargas] == [1.0, 4.0, 2.0]


def test_carga_interna_se_escolhe_pinta_arrasta_e_apaga(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    lj, vg = _com_cargas(janela, ed, tipo)
    regiao = ci.id_da_carga(lj.id, "cargas", 1)
    assert regiao in planta.itens_desenho                  # desenhada com o ID derivado
    for sid in ci.ids_do_pavimento(tipo):
        if sid.startswith((lj.id, vg.id)):
            janela._selecionar_do_3d(frozenset({sid}))
            assert sid in planta.selecao
    janela._selecionar_do_3d(frozenset({regiao}))
    x, y = lj.cargas[1].regiao[0]
    assert janela._mover(planta, (0.0, 0.0), (0.1, 0.1))
    lj, _ = _l1(tipo)
    assert lj.cargas[1].regiao[0] == pytest.approx((x + 0.1, y + 0.1))
    janela._selecionar_do_3d(frozenset({ci.id_da_carga(lj.id, "cargas_lineares", 0)}))
    assert janela.apagar_selecao() and lj.cargas_lineares == []
    janela._selecionar_do_3d(frozenset({ci.id_da_carga(vg.id, "cargas", [0])}))
    assert janela.apagar_selecao() and vg.cargas == []
    _fechar(janela)


def test_dois_cliques_editam_a_carga_interna(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    lj, vg = _com_cargas(janela, ed, tipo)
    vistas = []

    def responder(titulo, onde="", editando=None):
        vistas.append(editando)
        return ("Variável", 9.0, "editada", None, "")
    janela.perguntar_carga_linear = responder
    janela._dois_cliques_no_elemento(ci.id_da_carga(lj.id, "cargas_lineares", 0))
    assert vistas[-1].valor == 5.0                        # a janela abre com a carga escolhida
    c = lj.cargas_lineares[0]
    assert (c.natureza, c.valor, c.descricao) == ("Variável", 9.0, "editada") and len(c.pontos) == 2
    janela.perguntar_carga_area = lambda titulo, onde="", editando=None: ("Permanente", 2.5, "piso", "")
    janela._dois_cliques_no_elemento(ci.id_da_carga(lj.id, "cargas", 1))
    assert lj.cargas[1].valor == 2.5 and lj.cargas[1].regiao is not None
    _fechar(janela)


def test_cargas_soltas_ficam_selecionadas_e_saem_no_delete(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    lj, (x0, y0, x1, y1) = _l1(tipo)
    c = el.CargaPontual("CP1", pontos=[((x0 + x1) / 2, (y0 + y1) / 2)], permanente=[0, 0, 10, 0, 0])
    assert janela._executar_dominio(cm.criar(ed, c, tipo.id))
    janela._selecionar_do_3d(frozenset({c.id}))
    assert c.id in planta.selecao
    assert janela.apagar_selecao() and not tipo.cargas_pontuais
    _fechar(janela)


def test_dois_cliques_no_texto_da_carga_da_laje_abrem_a_janela(qtbot):
    """Pedido de 23/11/2026 11h06: o texto «CD» da carga da laje inteira (que não tem forma própria) também abre a
    janela da carga."""
    from PySide6.QtCore import QRectF, Qt
    janela, planta, ed, tipo = _janela(qtbot)
    lj, vg = _com_cargas(janela, ed, tipo)
    xs, ys = [q[0] for q in lj.contorno], [q[1] for q in lj.contorno]
    planta.canvas.fitInView(QRectF(min(xs) - 0.5, min(ys) - 0.5, max(xs) - min(xs) + 1, max(ys) - min(ys) + 1),
                            Qt.AspectRatioMode.KeepAspectRatio)
    sid = ci.id_da_carga(lj.id, "cargas", [0])
    texto = planta.itens_desenho[sid][1]
    pixel = planta.canvas.mapFromScene(texto.sceneBoundingRect().center())
    vistas = []
    janela.perguntar_carga_area = lambda titulo, onde="", editando=None: vistas.append(editando) or \
        ("Permanente", 1.5, "revestimento", "")
    qtbot.mouseDClick(planta.canvas.viewport(), Qt.MouseButton.LeftButton, pos=pixel)
    assert vistas and vistas[0].valor == 1.0
    assert lj.cargas[0].valor == 1.5 and lj.cargas[0].descricao == "revestimento"
    _fechar(janela)
