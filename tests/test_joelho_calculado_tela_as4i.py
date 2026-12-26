"""AS.4i: a calculadora aberta pelo joelho e pela cumeeira do projeto usa os ângulos, as alturas e o lugar dos esforços do nó."""
from __future__ import annotations

import copy

import pytest
from test_joelho_e_cumeeira_as4h import COLUNA, VIGA, portico

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.modelo import ligacoes_projeto as lgp


@pytest.fixture
def j(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    g = portico(COLUNA, VIGA, por_fora=True)
    for v in (g.V1, g.V2):
        v.carga_permanente = 10.0
    janela.definir_projeto(g.projeto)
    janela.g = g
    yield janela
    janela.ligacoes.fechar()


def _ligacao(j, no):
    e = j.projeto.edificios[0]
    if not e.ligacoes_projeto:
        j.ligacoes.abrir_lista().sugerir_bt.click()
    return next(x for x in e.ligacoes_projeto if x.no == no)


def aberta(j, no):
    x = _ligacao(j, no)
    j.ligacoes.abrir(x.id)
    return x, j.ligacoes.calculadoras[x.id]


def test_a_calculadora_do_no_guarda_o_que_o_modelo_tem(j, qtbot):
    x, v = aberta(j, lgp.JOELHO)
    c = v.calc
    assert c.tipo.count() == 1 and c.tipo.currentData() == lt.JOELHO
    assert not any(w.isEnabled() for w in (c.viga, c.pilar, c.inclinacao, c.ponta_viga, c.comprimento_viga, c.comprimento_pilar))
    # abrir e guardar não muda o ângulo nem a altura, que os campos arredondam
    p, q = gd.ler(x.entrada), c.dados()
    assert (q.portico.angulo, q.viga.secao.h, q.viga.comprimento) == (p.portico.angulo, p.viga.secao.h, p.viga.comprimento)
    assert q.viga.secao.h == pytest.approx(0.7706, abs=1e-3) and q.casos.keys() == p.casos.keys()
    assert not v.mudada and "Não vai ao 3D" not in c.faixa.texto.text()
    # com a chapa na diagonal, a altura do perfil variável na ligação e o lugar dos esforços são outros
    c.posicao_chapa.setCurrentIndex(c.posicao_chapa.findData(po.DIAGONAL))
    q = c.dados()
    assert q.portico.chapa == po.DIAGONAL and q.distancia == pytest.approx(400, abs=15) and q.viga.secao.h > 0.78
    assert v.guardar()
    guardada = j.ligacoes.ligacao(x.id)
    assert guardada.entrada["distancia"] == q.distancia and gd.ler(guardada.entrada).viga.secao.h == pytest.approx(q.viga.secao.h, abs=1e-5)
    assert guardada.origem == lgp.DO_PORTICO                # só o detalhe mudou


def test_do_calculo_aceito_ao_3d(j, qtbot):
    x, v = aberta(j, lgp.CUMEEIRA)
    v.calc.t_chapa.setValue(22.4)
    assert v.guardar()
    y = copy.deepcopy(j.ligacoes.ligacao(x.id))
    y.resultado = {"ok": True, "aproveitamento": 0.5, "governa": "Chapas", "caso": "ELU 1", "assinatura": lgp.assinatura(y.entrada)}
    assert j.ligacoes.guardar(y)
    qtbot.waitUntil(v.importar_bt.isEnabled)
    v.importar_bt.click()
    e = j.projeto.edificios[0]
    [m] = e.ligacoes_metalicas
    assert m.parametros["espessura"] == 22.4 and il.situacao(e, j.ligacoes.ligacao(x.id), j.ligacoes.chave()).nome == il.NO_3D
    qtbot.waitUntil(lambda: "No 3D com este detalhe" in v.calc.faixa.texto.text())
