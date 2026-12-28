"""MET.30h: o trecho horizontal do símbolo de solda vai a qualquer lugar com a ponta parada no ponto da solda, na folha da peça e na da base.

Oráculo: conta à mão. O símbolo de filete 6 com texto de 2 mm em 1:10 (1 mm de papel = 0,01 m) tem o trecho de comprimento L, lido do próprio desenho;
com o meio em x = m, as extremidades são m ± L/2, e a chamada chega na que fica do lado da ponta."""
import copy
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
from test_editor_metalica_met30 import _usar, _vazio
from test_editor_metalica_tela_met30c import pilar, _arrastar, _fazer, _peca, w  # noqa: F401

from estructo.desenho import comandos_documento as cd
from estructo.desenho import ferramentas_metalica as fm
from estructo.desenho import simbolos_metalica as sm

FILETE = sm.solda(sm.lado("Filete", tamanho="6"), contorno=True, cauda="TÍP.")


def _trecho(doc, d) -> tuple[float, float, float]:
    """(esquerda, direita, y) da linha de referência como sai no desenho."""
    joelho = tuple(d.pontos[-1])
    a, b = [x for x in sm.partes(d, doc.escala / 1000.0).linhas if len(x) == 2 and tuple(x[0]) == joelho and abs(x[1][1] - joelho[1]) < 1e-12][-1]
    return min(a[0], b[0]), max(a[0], b[0]), a[1]


def _de(doc, ident):
    return next(o for o in doc.objetos if o.id == ident).anotacao


@pytest.fixture
def solta():
    doc = _vazio()
    (o,) = _usar(doc, "Símbolo de solda", (0.0, 0.0), (0.2, 0.2), espec=copy.deepcopy(FILETE))
    return doc, o.id


@pytest.mark.parametrize("meio", [(0.5, 0.3), (0.05, 0.3), (0.0, -0.2), (-0.05, 0.3), (-0.5, -0.3), (0.3, 0.0)])
def test_o_trecho_vai_a_qualquer_lugar_com_a_ponta_parada(solta, meio):
    doc, i = solta
    e, d_, _y = _trecho(doc, _de(doc, i))
    comprimento = d_ - e
    cd.aplicar(doc, fm.mover_o_trecho(doc, i, meio))
    d = _de(doc, i)
    assert tuple(d.pontos[0]) == (0.0, 0.0)                                                         # a ponta não sai do ponto da solda
    assert _trecho(doc, d) == pytest.approx((meio[0] - comprimento / 2, meio[0] + comprimento / 2, meio[1]))
    if meio[0]:                                                                                     # a chamada chega na extremidade do lado da ponta
        assert d.pontos[-1][0] == pytest.approx(meio[0] - comprimento / 2 * (1 if meio[0] > 0 else -1))
    assert not sm.erros(d)


def test_passar_por_cima_da_ponta_nao_faz_o_trecho_pular(solta):
    """Arrasto contínuo da direita para a esquerda: a cada passo de 1 cm o trecho anda 1 cm."""
    doc, i = solta
    antes = None
    for k in range(30, -31, -1):
        cd.aplicar(doc, fm.mover_o_trecho(doc, i, (k / 100, 0.25)))
        e, d_, _y = _trecho(doc, _de(doc, i))
        assert antes is None or e == pytest.approx(antes - 0.01)
        antes = e


def test_mover_a_ponta_ou_dobrar_nao_leva_o_trecho(solta):
    doc, i = solta
    era = _trecho(doc, _de(doc, i))
    cd.aplicar(doc, fm.mover_da_chamada(doc, i, 0, (0.9, 0.0)))                                     # a ponta passa para o outro lado
    assert _trecho(doc, _de(doc, i)) == pytest.approx(era)
    cd.aplicar(doc, fm.mover_da_chamada(doc, i, 2, (0.6, 0.1)))                                     # o meio da linha vira dobra
    assert len(sm.dobras(_de(doc, i))) == 1 and _trecho(doc, _de(doc, i)) == pytest.approx(era)


def test_o_joelho_manda_no_sentido_e_o_desfazer_volta(solta):
    doc, i = solta
    original = copy.deepcopy(_de(doc, i))
    dif = fm.mover_o_trecho(doc, i, (0.02, 0.3))
    cd.aplicar(doc, dif)
    assert _de(doc, i).conteudo["sentido"] == "direita"                                             # joelho à esquerda da ponta, trecho para a direita
    cd.aplicar(doc, dif.inversa())
    assert _de(doc, i) == original
    cd.aplicar(doc, dif)
    cd.aplicar(doc, fm.mover_da_chamada(doc, i, 1, (-0.3, 0.3)))
    assert "sentido" not in _de(doc, i).conteudo and _trecho(doc, _de(doc, i))[1] == pytest.approx(-0.3)


def test_sentido_desconhecido_e_recusado():
    assert sm.erros_da_solda({**FILETE, "sentido": "cima"}) and not sm.erros_da_solda({**FILETE, "sentido": "esquerda"})


def test_na_tela_o_trecho_segue_o_cursor_e_as_propriedades_mantem_o_lugar(w):  # noqa: F811
    v = w.vista
    c = _peca(v.doc)
    (o,) = _fazer(w, "solda_contorno", (c[2], c[1]), (c[2] + 0.1, c[1] - 0.15))
    e, d_, y = _trecho(v.doc, o.anotacao)
    pega = ((e + d_) / 2, y)
    for x in (c[2] - 0.35, c[2] + 0.01, c[2] + 0.3):
        _arrastar(v, pega, (x, y - 0.05))
        d = _de(v.doc, o.id)
        e, d_, y1 = _trecho(v.doc, d)
        assert tuple(d.pontos[0]) == pytest.approx((c[2], c[1])) and (e + d_) / 2 == pytest.approx(x, abs=0.02) and y1 == pytest.approx(y - 0.05, abs=0.02)
        pega, y = ((e + d_) / 2, y1), y1
    _arrastar(v, pega, (c[2] + 0.01, y))
    antes = _de(v.doc, o.id)
    w.perguntar_solda = lambda espec, altura, inserir: ({**sm.solda(sm.lado("Filete", tamanho="8")), "contorno": True}, altura)
    assert w.abrir_propriedades(o.id)
    assert _de(v.doc, o.id).pontos == antes.pontos and _de(v.doc, o.id).conteudo.get("sentido") == antes.conteudo.get("sentido")


def test_a_solda_da_base_sai_como_um_simbolo_so():
    """Antes saíam em linhas e textos soltos, que o editor não arrastava."""
    from estructo.aplicacoes import metalica_desenho as md
    from tools.bench.capturar_met25 import montar
    p, e, *_ = montar()
    doc = next(d for d in md.documentos(e, p.criterios)[0] if d.nome == "Base 01")
    [o] = [o for o in doc.objetos if o.nivel == fm.N_SOLDA]
    assert o.anotacao.tipo == "Solda" and "TÍP." in o.anotacao.conteudo["cauda"] and not sm.erros(o.anotacao)
    ponta = tuple(o.anotacao.pontos[0])
    cd.aplicar(doc, fm.mover_o_trecho(doc, o.id, (ponta[0] - 0.5, ponta[1] - 0.2)))
    assert tuple(_de(doc, o.id).pontos[0]) == ponta


def test_a_solda_do_pino_e_o_circulo_com_o_x():
    """AWS A2.4: o X inscrito no círculo de diâmetro 1; as pontas a 0,5·cos 45° = 0,353553 do centro."""
    assert sm._traco("Pino") == ([[pytest.approx((-0.35355339, 0.14644661)), pytest.approx((0.35355339, 0.85355339))],
                                  [pytest.approx((-0.35355339, 0.85355339)), pytest.approx((0.35355339, 0.14644661))]], [((0, 0.5), 0.5)])
