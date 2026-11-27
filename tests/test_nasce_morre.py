"""Nasce / morre pelo esquema dos pavimentos (pedido de 10/11/2026): o clique num andar escolhe a planta em que o pilar
nasce e o seguinte a planta em que morre; os lances acompanham (um por planta do trecho); um Ctrl+Z desfaz.

Convenção do TQS na tela (26/11/2026): cada andar do esquema é a faixa abaixo da planta; o clique no Nasce escolhe a
planta do pé da faixa e o no Morre, a planta da faixa (onde o pilar chega). O modelo guarda o morre na planta de baixo,
a do último lance."""
from PySide6.QtCore import QPointF

from estructo.modelo.elementos import plantas_do_pilar
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _plantas(ed):
    return sorted(ed.pavimentos, key=lambda p: p.cota)


def _clicar_no_andar(janela_nm, pavimento_id):
    esquema = janela_nm.esquema
    esquema.resize(400, 600)
    a = next(a for a in esquema.geometria().andares if a.pavimento_id == pavimento_id)
    janela_nm.clicar_andar(esquema.andar_no_ponto(QPointF(a.retangulo.center())))


def test_nasce_morre_pelo_esquema_com_desfazer(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    p2 = next(p for p in ed.pilares if p.nome == "P2")
    plantas = _plantas(ed)
    assert len(plantas) >= 3
    antes = (p1.nasce_pavimento_id, p1.morre_pavimento_id, len(p1.lances))
    janela._selecionar_do_3d(frozenset({p1.id, p2.id}))
    nasce, morre = plantas[1].id, plantas[-2].id          # do 2º piso de baixo ao penúltimo

    def escolher(j):
        assert j.esquema.edificio is ed
        _clicar_no_andar(j, plantas[2].id)                 # a faixa acima do 2º piso: nasce nele; a vez passa ao morre
        assert j.opcao_morre.isChecked()
        assert j.nasce.currentData() == nasce
        _clicar_no_andar(j, plantas[-1].id)                # a faixa do último piso: o pilar chega nele
        assert j.morre.currentData() == plantas[-1].id     # a tela mostra onde o pilar chega
        assert j.escolha() == (nasce, morre)
        n = len(j.esquema.plantas_do_trecho())
        assert n == len(plantas) - 2 and j.botoes.button(j.botoes.StandardButton.Ok).isEnabled()
        andares = sum(1 for i in ed.instancias() if i.pavimento_id in j.esquema.plantas_do_trecho())
        assert f"({andares} andares)" in j.aviso.text() and "todas as repetições" in j.aviso.text()
        j.esquema.grab()                                   # desenha o trecho sem erro
        return True
    assert janela.nascer_morrer(escolher)
    for p in (p1, p2):
        assert (p.nasce_pavimento_id, p.morre_pavimento_id) == (nasce, morre)
        assert [lc.pavimento_id for lc in p.lances] == [x.id for x in plantas_do_pilar(ed, p)]
        assert len(p.lances) == len(plantas) - 2
    janela.pilha_desfazer.undo()                           # um Ctrl+Z desfaz os dois
    assert (p1.nasce_pavimento_id, p1.morre_pavimento_id, len(p1.lances)) == antes


def test_morre_abaixo_de_nasce_nao_aceita(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    plantas = _plantas(ed)
    janela._selecionar_do_3d(frozenset({p1.id}))

    def invertido(j):
        j._colocar(j.nasce, plantas[-1].id)
        j._colocar(j.morre, plantas[0].id)
        assert not j.botoes.button(j.botoes.StandardButton.Ok).isEnabled()
        assert "acima" in j.aviso.text()
        return False                                       # cancelado
    assert not janela.nascer_morrer(invertido)
    janela._selecionar_do_3d(frozenset())
    assert not janela.nascer_morrer(lambda j: True)        # sem pilar escolhido: avisa e não abre
