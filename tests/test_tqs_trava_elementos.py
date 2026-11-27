"""T.5N3d: a armadura importada do TQS do pilar, do bloco e das lajes também fica travada no editor (pedido do Eng.
Rodrigo, 24/11/2026: «pode seguir», depois da trava da viga, T.5N2b).

`tqs.trava.armadura_do_detalhe` acha o dono da armadura pelo detalhe: o pilar pelo nome do detalhe («P1», «P1 Lance 2»,
«P1=P2»), o bloco pelo nome na planta do detalhe, a planta de lajes pela face. «Liberar armadura do TQS» apaga a
armadura do elemento (no bloco pelo comando `alterar`; nas lajes só a face do detalhe) e o detalhe volta ao cálculo.
"""
from __future__ import annotations

from test_faixa_estribos_viga import janela  # noqa: F401 (fixture)
from test_tqs_armadura_blocos import DADOS
from test_tqs_blocos_ldf import _edificio

from estructo.desenho import documento as dd
from estructo.tqs.trava import armadura_do_detalhe, lajes_sem_a_face

LAJE = {"origem": "TQS", "arquivos": ["ARP0001H.DWG"], "ferros": [], "avisos": []}


def _doc(tipo_doc, nome, pav="", **ap):
    d = dd.DocumentoDesenho(tipo=tipo_doc, nome=nome, escala=50.0, niveis=[], objetos=[])
    d.pavimento_id, d.aplicacao = pav, ap
    return d


def test_dono_da_armadura_pelo_detalhe():
    e, _ = _edificio()
    pav = e.pavimentos[0]
    b1 = next(b for b in pav.blocos if b.nome == "B1")
    b1.armadura_tqs = DADOS
    pa = next(p for p in e.pilares if p.nome == "PA")
    pa.armadura_tqs = {"origem": "TQS", "arquivo": "PA.DWG"}
    pav.armadura_lajes_tqs = {"inferior": LAJE}
    for nome in ("PA", "PA Lance 2", "PA Lances 1 - 5", "PA=PB"):
        achada = armadura_do_detalhe(e, _doc("armadura_pilar", nome))
        assert (achada.tipo, achada.elemento) == ("pilar", pa)
    achada = armadura_do_detalhe(e, _doc("armadura_fundacao", "B1", pav.id, tipo="bloco"))
    assert (achada.tipo, achada.elemento, achada.dados) == ("bloco", b1, DADOS)
    achada = armadura_do_detalhe(e, _doc("armadura_laje", "Fundação - Armadura positiva", pav.id, face="inferior"))
    assert (achada.tipo, achada.face, achada.dados) == ("laje", "inferior", LAJE)
    # sem armadura importada: nada travado
    assert armadura_do_detalhe(e, _doc("armadura_laje", "x", pav.id, face="superior")) is None
    assert armadura_do_detalhe(e, _doc("armadura_fundacao", "B2", pav.id, tipo="bloco")) is None
    assert armadura_do_detalhe(e, _doc("armadura_fundacao", "S1", pav.id, tipo="sapata")) is None


def test_liberar_a_laje_tira_so_a_face_do_detalhe():
    e, _ = _edificio()
    pav = e.pavimentos[0]
    pav.armadura_lajes_tqs = {"inferior": LAJE, "superior": LAJE}
    assert lajes_sem_a_face(pav, "inferior") == {"superior": LAJE}


def test_bloco_travado_e_liberado_no_editor(janela, qtbot):  # noqa: F811
    from estructo.modelo import Obra, Projeto
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    e, _ = _edificio()
    pav = e.pavimentos[0]
    b1 = next(b for b in pav.blocos if b.nome == "B1")
    b1.armadura_tqs = DADOS
    proj = Projeto(obra=Obra("x"), edificios=[e])
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("blocos",))
    doc = next(d for d in e.documentos if d.tipo == "armadura_fundacao" and d.nome == "B1")
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=e)
    qtbot.addWidget(ed_j)
    assert "importada do TQS (0001B001.DWG)" in ed_j.mensagem.text()
    ed_j.mensagem.setText("")
    ed_j._acionar("Pilar.ferro_reto", {})
    assert "travada" in ed_j.mensagem.text()
    ed_j._acionar("TQS.liberar_tqs", {})
    assert ed_j.liberar_tqs_pedido is True
    janela.confirmar_detalhar = lambda texto: True
    assert janela.liberar_armadura_tqs(e, doc)
    assert next(b for b in e.pavimentos[0].blocos if b.nome == "B1").armadura_tqs == {}
