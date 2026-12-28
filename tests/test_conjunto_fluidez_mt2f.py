"""MT.2f: escolher o conjunto, escolher tudo e abrir «Peças e conjuntos» sem reler o galpão, com o mesmo resultado."""
from __future__ import annotations

import numpy as np
from test_lancamento import janela_planta  # noqa: F401  (fixture)
from test_pecas_soldadas_met25 import obra  # noqa: F401  (fixture)
from test_selecionar_conjunto_met26 import pilar_com_chapas  # noqa: F401  (fixture)

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import comandos as cm
from estructo.modelo import conjunto_de_pecas as cp
from estructo.modelo import pecas_soldadas as ps


def _janela(qtbot, projeto):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(projeto)
    return j


def test_o_conjunto_segue_o_parafuso_apagado_e_devolvido(qtbot, pilar_com_chapas):  # noqa: F811
    (p, e, _h, _v), a, *_r = pilar_com_chapas
    j = _janela(qtbot, p)
    vista = j.abrir_vista_de_trabalho()
    parafusos = e.parafusos_metalicos[0].id

    def escolhidas():
        vista.definir_selecao({a.id})
        assert vista.selecionar_conjunto()
        return vista.selecao
    com = escolhidas()
    assert parafusos in com and com == cp.anexadas(e, [a.id]).ids
    assert j._executar_dominio(cm.apagar(e, [parafusos]))
    assert escolhidas() == com - {parafusos} == cp.anexadas(e, [a.id]).ids
    assert j.desfazer_modelo()
    assert escolhidas() == com


def test_escolher_tudo_leva_metalicas_e_pilares(qtbot, monkeypatch, pilar_com_chapas):  # noqa: F811
    (p, e, _h, _v), *_r = pilar_com_chapas
    j = _janela(qtbot, p)
    monkeypatch.setattr(type(j), "SELECAO_DEPOIS_DO_QUADRO", True)
    todas = {*ps.pecas(e), *(g.id for g in e.parafusos_metalicos)}
    assert len(todas) > 8                                                # a partir daqui a janela lê as metálicas de uma vez
    vista = j.abrir_vista_de_trabalho()
    vista.show()
    vista.quadro.clicando(j._selecionar_do_3d, todas)
    assert j._selecao_3d == todas and j._selecao_pendente is not None       # o resto vem depois do quadro
    qtbot.waitUntil(lambda: j._selecao_pendente is None)
    assert j._selecao_3d == todas


def test_a_chave_do_conjunto_e_a_mesma_ponto_a_ponto(pilar_com_chapas):  # noqa: F811
    """A conta em bloco dos vértices dá os mesmos inteiros da conta de cada um."""
    (_p, e, _h, _v), *_r = pilar_com_chapas
    m = fb._Montador(e)  # noqa: SLF001
    m.montar()
    assert m.soldadas.soldados
    for s in m.soldadas.soldados:
        for giro in ((1, 1, 1), (-1, -1, 1)):
            (_el, _f, primeira, outras, _s), o, R = s._em(giro)  # noqa: SLF001
            esperados = [tuple(sorted({tuple(np.round((v - o) @ R + cs.MEIO_DO_ARREDONDAMENTO).astype(int).tolist()) for f in x.faces for v in f}))
                         for x in s.partes]
            assert primeira[3] == esperados[0] and sorted(x[3] for x in outras) == sorted(esperados[1:])


def test_prisma_guardado_tem_as_arestas_do_prisma_novo():
    contorno = [(0.0, 0.0), (200.0, 0.0), (200.0, 10.0), (0.0, 10.0)]
    um, outro = vs.prisma(contorno, 0.0, 500.0), vs.prisma(contorno, 0.0, 500.0)
    direto = vs.corpo(um.faces)
    assert np.array_equal(um.arestas, direto.arestas) and np.array_equal(outro.arestas, direto.arestas) and len(direto.arestas) == 12
