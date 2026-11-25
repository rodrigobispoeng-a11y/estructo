"""Pedido do Eng. Rodrigo (23/11/2026 12h35–12h36): «o botão adicionar faixa pode adicionar uma faixa vazia (igual uma
cota). Ao clicar com o direito em um ferro ou estribo, pode-se escolher: adicionar à faixa; selecionar a faixa vazia
(ou existente) faz com que o ferro seja atribuído àquela faixa»; «para isso o ferro deve possuir espaçamento definido».

Oráculo à mão, escala 1:50 (1 mm de papel = 0,05 m): faixa vazia de (0; 2) a (3; 2); meio tique 1,5 mm = 0,075 m a 45°:
d = (0,075 × cos 45°, 0,075 × sen 45°) = (0,0530; 0,0530). Ferro N1 com «C/20» na chamada (0,20 m): na faixa vazia,
fica com faixa [(0; 2), (3; 2), 0,20] e a faixa vazia sai do desenho. N2 com faixa própria de (0; 5) a (3; 5) C/15
e N3 com C/10 posto na faixa de N2: faixa [(0; 5), (3; 5), 0,10], sem redesenhar a linha. N4 sem espaçamento: recusa."""
from __future__ import annotations

import math

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fd
from estructo.desenho.ferro_desenho import Ferro


def _doc():
    doc = dd.DocumentoDesenho(objetos=[
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], marca=1, espacamento_chamada=0.20), id="N1"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 4.0), (2.0, 4.0)], marca=2,
                                        faixa=[(0.0, 5.0), (3.0, 5.0), 0.15]), id="N2"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 6.0), (2.0, 6.0)], marca=3, espacamento_chamada=0.10), id="N3"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 7.0), (2.0, 7.0)], marca=4), id="N4")])
    doc.escala = 50
    return doc


def test_faixa_vazia_pelo_botao_e_ferro_atribuido():
    doc = _doc()
    t = fd.FERRAMENTAS["Faixa"]()
    assert t.clicar(doc, [], (0.0, 2.0)) is None
    cd.aplicar(doc, t.clicar(doc, [], (3.0, 2.0)))              # sem ferro selecionado: faixa vazia
    vazia = next(o for o in doc.objetos if cd.pontas_da_faixa_vazia(o) is not None)
    d = 0.075 * math.cos(math.pi / 4)
    assert [v for q in vazia.primitiva.pontos for v in q] == pytest.approx(
        [-d, 2 - d, d, 2 + d, 0, 2, 3, 2, 3 + d, 2 + d, 3 - d, 2 - d])
    a = fd.FERRAMENTAS["Adicionar à faixa"]()
    cd.aplicar(doc, a.clicar(doc, ["N1"], (1.5, 2.03)))          # clique a 0,03 m (0,6 mm) da faixa
    n1 = next(o for o in doc.objetos if o.id == "N1").ferro
    assert [*n1.faixa[0], *n1.faixa[1], n1.faixa[2]] == pytest.approx([0, 2, 3, 2, 0.20])
    assert not any(cd.pontas_da_faixa_vazia(o) is not None for o in doc.objetos)


def test_ferro_na_faixa_de_outro_e_sem_espacamento_recusa():
    doc = _doc()
    cd.aplicar(doc, cd.atribuir_faixa(doc, "N3", cd.faixa_perto(doc, (2.0, 5.02), 0.1, fora=["N3"])))
    n3 = next(o for o in doc.objetos if o.id == "N3").ferro
    assert [*n3.faixa[0], *n3.faixa[1], n3.faixa[2]] == pytest.approx([0, 5, 3, 5, 0.10])
    assert n3.faixa_desenhada is False
    with pytest.raises(cd.ComandoRecusado, match="espaçamento"):
        cd.atribuir_faixa(doc, "N4", "N2")


def test_menu_do_botao_direito_no_ferro(qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = _doc()
    vista = VistaDocumento(doc)
    qtbot.addWidget(vista)
    acoes = vista.acoes_de_contexto("N3")
    # «Duplicar» entrou no mesmo menu a pedido do Eng. Rodrigo (23/11/2026); «Apagar» em 24/11/2026 22h41
    assert [t for t, _a in acoes] == ["Duplicar", "Apagar", "Adicionar à faixa"]
    dict(acoes)["Adicionar à faixa"]()
    assert vista.selecionados == ["N3"] and vista.ferramenta is not None
    vista.clicar_ponto((1.0, 5.0))                                  # na faixa de N2
    n3 = next(o for o in vista.doc.objetos if o.id == "N3").ferro
    assert n3.faixa is not None and n3.faixa[2] == pytest.approx(0.10)
    assert vista.acoes_de_contexto("") == []


def test_faixa_vazia_da_laje_com_seta_aberta_verde():
    """Pedido do Eng. Rodrigo (23/11/2026 19h33): na laje, a faixa vazia tem o formato da faixa dos ferros, linha verde
    com seta aberta (ramos de 1,5 mm a ±20°, `ferro_desenho.seta_aberta`), e continua recebendo ferros."""
    import math as _m

    from estructo.desenho import comandos_documento as _cd
    from estructo.desenho import documento as _dd
    p = _cd.primitiva_faixa_vazia((0.0, 0.0), (0.0, 4.0), 50, seta=True)
    assert len(p.pontos) == 8
    assert p.pontos[1] == p.pontos[3] == (0.0, 0.0) and p.pontos[4] == p.pontos[6] == (0.0, 4.0)
    ramo = p.pontos[5]                                   # ramo da ponta de cima: 1,5 mm × 0,05 = 0,075 m, para dentro
    assert _m.dist(ramo, (0.0, 4.0)) == pytest.approx(0.075)
    assert 4.0 - ramo[1] == pytest.approx(0.075 * _m.cos(_m.radians(20.0)))
    o = _dd.ObjetoDesenho(220, primitiva=p)
    assert _cd.pontas_da_faixa_vazia(o) == ((0.0, 0.0), (0.0, 4.0))
