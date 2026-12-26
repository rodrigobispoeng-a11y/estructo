"""Pedido do Eng. Rodrigo de 16/11/2026 (captura da S3): a tabela de ferros, o resumo e as notas ao lado do detalhe
da sapata não aparecem na tela do editor nem na prévia; saem só na emissão da prancha. Continuam no documento."""
import pytest

pytest.importorskip("PySide6")

from estructo.desenho.cores_tela import so_na_prancha
from tests.test_aplicacao_sapata_desenho import _doc


def test_regra_em_todos_os_detalhes():
    assert so_na_prancha("sapata", "Tabela de ferros", True)
    assert so_na_prancha("sapata", "Notas", False)
    assert not so_na_prancha("sapata", "Ferros", False)
    assert so_na_prancha("bloco", "Tabela de ferros", True)            # estendido a todos os detalhes
    assert so_na_prancha("muro", "Notas", False)
    assert not so_na_prancha("", "Tabela de ferros", True)              # desenho livre: a tabela inserida fica


def test_editor_da_sapata_sem_tabelas_e_notas(qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = _doc()
    assert doc.aplicacao["tipo"] == "sapata"
    tabelas = [o.id for o in doc.objetos if o.tabela is not None]
    notas_n = next(n.numero for n in doc.niveis if n.nome == "Notas")
    notas = [o.id for o in doc.objetos if o.nivel == notas_n]
    assert len(tabelas) == 2 and notas                       # o documento continua com elas (prancha)
    vista = VistaDocumento(doc)
    qtbot.addWidget(vista)
    for ident in tabelas + notas:
        assert ident not in vista.itens
    assert any(o.ferro is not None and o.id in vista.itens for o in doc.objetos)
    vista.alternar_plotagem()                                # a plotagem mostra a folha como sai
    assert vista.modo_plotagem
    assert all(ident in vista.itens for ident in tabelas)
