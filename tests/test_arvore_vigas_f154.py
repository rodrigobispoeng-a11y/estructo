"""IU.F154 (20/12/2026): apagar, criar ou renomear viga troca só a pasta «Vigas» do pavimento na árvore, sem remontar.
Oráculo: a árvore depois da troca parcial é, nó a nó (texto e dado), igual à árvore remontada do zero; os outros nós
são os mesmos objetos (não remontou); a seleção de outra viga da pasta sobrevive; mudar outra coisa remonta."""
from __future__ import annotations

import dataclasses

from estructo.modelo import Obra, Projeto
from estructo_ui.janela_principal import JanelaPrincipal
from tools.exemplo_3d import edificio_exemplo


def _janela(qtbot):
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[edificio_exemplo()]))
    return janela


def _arvore(item):
    return [(item.child(i).text(), item.child(i).data(), _arvore(item.child(i))) for i in range(item.rowCount())]


def _remontada(janela):
    janela._ultima_chave_arvore = None
    janela._atualizar_no_edificios()
    return _arvore(janela.nos["Edifícios"])


def _pasta_vigas(janela, pav):
    ed = janela.projeto.edificios[0]
    return janela._grupos_de_vigas(janela.nos["Edifícios"], {(ed.id, pav.id)})[(ed.id, pav.id)]


def test_apagar_criar_renomear_viga_troca_so_a_pasta(qtbot):
    janela = _janela(qtbot)
    janela._atualizar_no_edificios()
    ed = janela.projeto.edificios[0]
    pav = next(p for p in ed.pavimentos if len(p.vigas) >= 3)
    no_edificio = janela.nos["Edifícios"].child(0)
    pasta = _pasta_vigas(janela, pav)
    ficou = pav.vigas[1]
    janela.arvore.selectionModel().select(pasta.child(1).index(),
                                          janela.arvore.selectionModel().SelectionFlag.Select)
    pav.vigas.pop(0)                                                     # apagar
    janela._atualizar_no_edificios()
    assert janela.nos["Edifícios"].child(0) is no_edificio and _pasta_vigas(janela, pav) is pasta
    sel = [janela.modelo_arvore.itemFromIndex(i).data() for i in janela.arvore.selectionModel().selectedIndexes()]
    assert sel == [("viga", ed.id, pav.id, ficou.id)]
    parcial = _arvore(janela.nos["Edifícios"])
    assert parcial == _remontada(janela)
    nova = dataclasses.replace(pav.vigas[0], id="viga-nova-f154", nome="V999")   # criar
    pav.vigas.append(nova)
    pav.vigas[0] = dataclasses.replace(pav.vigas[0], nome="V998")               # renomear
    no_edificio = janela.nos["Edifícios"].child(0)
    janela._atualizar_no_edificios()
    assert janela.nos["Edifícios"].child(0) is no_edificio
    parcial = _arvore(janela.nos["Edifícios"])
    assert parcial == _remontada(janela)


def test_outra_mudanca_remonta(qtbot):
    janela = _janela(qtbot)
    janela._atualizar_no_edificios()
    ed = janela.projeto.edificios[0]
    pav = next(p for p in ed.pavimentos if p.vigas)
    no_edificio = janela.nos["Edifícios"].child(0)
    pav.vigas.pop(0)
    pav.nome = pav.nome + " novo"                                        # o pavimento também mudou: remonta
    janela._atualizar_no_edificios()
    assert janela.nos["Edifícios"].child(0) is not no_edificio
    assert _arvore(janela.nos["Edifícios"]) == _remontada(janela)
