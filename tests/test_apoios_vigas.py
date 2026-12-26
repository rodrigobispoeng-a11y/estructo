"""J.2c (resposta à D-30): apoios de viga definidos pelo usuário nos encontros sem pilar."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo import planta as pl
from estructo.geometria.solidos import faixa_viga
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _fig(ident, eixo, b=0.2):
    return pl.Figura(ident, "Viga", ident, tuple(faixa_viga(a, c, b) for a, c in zip(eixo, eixo[1:])),
                     eixo=tuple(eixo))


def test_encontros_e_apoios_escolhidos():
    """L: A (0,0)–(4,0) e B (0,0)–(0,3); T: C (2,0)–(2,3) chega no meio da A; X: D (3,−1)–(3,1) cruza a A.
    Sem escolha: só o T tem apoio (C apoia na A, barra a 0°, ao longo da A). Escolha "B apoia em A": a B ganha a
    barra no canto (0;0) ao longo da A (0°); "A apoia em C": no T a proposta se inverte (a C não apoia mais na A e a A
    ganha a barra em (2;0) ao longo da C, 90°)."""
    a, b = _fig("A", [(0, 0), (4, 0)]), _fig("B", [(0, 0), (0, 3)])
    c, d = _fig("C", [(2, 0), (2, 3)]), _fig("D", [(3, -1), (3, 1)])
    vigas = [a, b, c, d]
    encontros = {(e[1], e[2]): (e[0], e[3]) for e in pl.encontros_de_vigas(vigas, [])}
    assert encontros[("A", "B")] == ((0, 0), "L") and encontros[("A", "C")] == ((2, 0), "T")
    assert encontros[("A", "D")][1] == "X" and encontros[("A", "D")][0] == pytest.approx((3.0, 0.0))
    assert pl.apoios_da_viga(b, vigas, []) == () and pl.apoios_da_viga(a, vigas, []) == ()
    assert pl.apoios_da_viga(c, vigas, []) == (("viga", (2, 0), 0.0),)
    escolhidos = {"B": {"A"}, "A": {"C"}}
    assert pl.apoios_da_viga(b, vigas, [], escolhidos) == (("viga", (0, 0), 0.0),)
    assert pl.apoios_da_viga(c, vigas, [], escolhidos) == ()
    assert pl.apoios_da_viga(a, vigas, [], escolhidos) == (("viga", (2, 0), 90.0),)


def test_pontas_livres_e_encontros_indefinidos():
    """J.15b (convenção do TQS, pedidos de 11/11/2026 01h45 e 01h52), mesma geometria do teste acima. Marcas só de
    desenho (`marcas_de_apoio`, fora de `apoios`). Ponta livre (que
    não toca pilar nem outra viga) ganha "livre"; L ou X sem escolha, fora de pilar, ganha "*" ("indefinido") uma vez,
    na viga de menor id. Contagem manual: A tem a ponta (4;0) livre, "*" no L com B em (0;0) e no X com D em (3;0); o
    T com C já tem barra (na C). B: (0;3) livre. C: (2;3) livre. D: as duas pontas livres. Com a escolha "B apoia em
    A", o L deixa de ser indefinido."""
    a, b = _fig("A", [(0, 0), (4, 0)]), _fig("B", [(0, 0), (0, 3)])
    c, d = _fig("C", [(2, 0), (2, 3)]), _fig("D", [(3, -1), (3, 1)])
    vigas = [a, b, c, d]

    def de(tipo, f, escolhidos=None):
        f = replace(f, apoios=pl.apoios_da_viga(f, vigas, [], escolhidos))
        return [x[1] for x in pl.marcas_de_apoio(f, vigas, [], escolhidos) if x[0] == tipo]

    assert de("livre", a) == [(4, 0)] and de("livre", b) == [(0, 3)] and de("livre", c) == [(2, 3)]
    assert de("livre", d) == [(3, -1), (3, 1)]
    indef = de("indefinido", a)
    assert len(indef) == 2 and indef[0] == (0, 0) and indef[1] == pytest.approx((3.0, 0.0))
    assert de("indefinido", b) == de("indefinido", c) == de("indefinido", d) == []
    assert de("indefinido", a, {"B": {"A"}}) == [pytest.approx((3.0, 0.0))]


def test_comando_apoios_na_planta(janela_planta):  # noqa: F811
    """Comando Apoios: o clique perto do canto de um L sem pilar abre a escolha; "V… apoia em V…" grava nos apoios,
    a planta mostra a barra e o desenho do canto segue a escolha; Ctrl+Z desfaz."""
    janela, planta, ed, tipo = janela_planta
    from tests.apoios_de_teste import pilares_em
    pilares_em(ed, (34.0, 40.0), (30.0, 44.0))          # C-04 (10/11/2026): as pontas de fora apoiam em pilar
    janela.iniciar_comando("modelagem.viga")
    for pontos in (((30.0, 40.0), (34.0, 40.0)), ((30.0, 40.0), (30.0, 44.0))):
        for q in pontos:
            planta.ponto_escolhido(q)
        planta.concluir_viga()
    janela.barra_opcoes.cancelar()
    h, v = tipo.vigas[-2], tipo.vigas[-1]
    assert janela.iniciar_apoios() and planta.comando == "apoio" and planta.previa.isVisible()
    pedidos = []
    planta.encontroClicado.connect(lambda p, a, b: pedidos.append((p, a, b)))
    planta.ponto_escolhido((30.01, 40.01))
    assert pedidos and {pedidos[0][1], pedidos[0][2]} == {h.id, v.id}
    menu = janela._menu_de_apoio(planta, *pedidos[0])
    assert {x.text() for x in menu.actions()} == {f"{v.nome} apoia em {h.nome}", f"{h.nome} apoia em {v.nome}"}
    assert janela.definir_apoio(planta, v.id, h.id)
    assert h.id in v.apoios
    fig_v = next(f for f in planta.figuras if f.elemento_id == v.id)
    assert ("viga", (30.0, 40.0), 0.0) in fig_v.apoios
    fig_h = next(f for f in planta.figuras if f.elemento_id == h.id)
    xs = [x for c in fig_h.contornos for x, _ in c]
    assert min(xs) < 30.0 - 1e-6                  # a que recebe fica com o canto (vai até a face de fora)
    assert janela.definir_apoio(planta, h.id, v.id)          # inverte: sai de um, entra no outro
    assert v.id in h.apoios and h.id not in v.apoios
    janela.pilha_desfazer.undo()
    assert h.id in v.apoios and v.id not in h.apoios


def test_encontros_guardados_ate_redesenhar(janela_planta, monkeypatch):  # noqa: F811
    """Revisão J.2c: a prévia do comando Apoios não recalcula os encontros a cada movimento do cursor."""
    janela, planta, ed, tipo = janela_planta
    janela.iniciar_comando("modelagem.viga")
    for pontos in (((30.0, 40.0), (34.0, 40.0)), ((30.0, 40.0), (30.0, 44.0))):
        for q in pontos:
            planta.ponto_escolhido(q)
        planta.concluir_viga()
    janela.barra_opcoes.cancelar()
    chamadas = []
    original = pl.encontros_de_vigas
    monkeypatch.setattr(pl, "encontros_de_vigas", lambda *a: chamadas.append(1) or original(*a))
    planta.redesenhar()
    assert janela.iniciar_apoios()
    for x in (30.5, 31.0, 31.5, 32.0):
        planta.ponto_cursor = (x, 41.0)
        planta._atualizar_marcador()
    planta.encontro_em((30.0, 40.0))
    assert len(chamadas) == 1
    planta.redesenhar()
    planta.encontro_em((30.0, 40.0))
    assert len(chamadas) == 2


def test_apoio_mutuo_entre_vigas_gera_aviso(janela_planta):  # noqa: F811
    """Revisão J.2c: A nos apoios de B e B nos de A (arquivo ou inspetor) gera aviso na validação."""
    from estructo.modelo import AVISO
    from estructo.modelo.elementos import validar_relacoes
    janela, planta, ed, tipo = janela_planta
    janela.iniciar_comando("modelagem.viga")
    for pontos in (((30.0, 40.0), (34.0, 40.0)), ((30.0, 40.0), (30.0, 44.0))):
        for q in pontos:
            planta.ponto_escolhido(q)
        planta.concluir_viga()
    janela.barra_opcoes.cancelar()
    h, v = tipo.vigas[-2], tipo.vigas[-1]
    h.apoios, v.apoios = [v.id], [h.id]
    avisos = [x for x in validar_relacoes(ed, "edificio") if x.severidade == AVISO and "apoio mútuo" in x.mensagem]
    assert len(avisos) == 2
