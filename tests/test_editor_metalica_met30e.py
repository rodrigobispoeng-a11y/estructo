"""MET.30e: a largura da interrupção da peça comprida, escolhida no editor.

Oráculo à mão, da VG1 do galpão de exemplo em 1:5: a peça se interrompe uma vez, no meio. Um vão de 3 mm no papel tem 15 mm no documento; um de
20 mm, 100. O contorno da vista cresce a diferença, 85 mm, e as cotas dizem o mesmo comprimento. Com 60 mm de peça lisa de cada lado em vez de
`x` mm, cada trecho cresce (60 − x) × 5 mm."""
from __future__ import annotations

import copy

import pytest
from test_editor_metalica_met30b import (  # noqa: F401
    Sessao,
    _corte_da_viga,
    _refeito,
    _textos,
    folhas,
    galpao,
    pecas,
)
from test_editor_metalica_met30d import _lados, _refazer, editor  # noqa: F401

from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_propriedades as mp
from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import projecao_metalica as pj


def _vaos(v) -> list[float]:
    """Entre uma ponta de trecho e o começo do seguinte (m do documento)."""
    c = [x for x, _s in v["passos"]]
    return [b - a for a, b in zip(c[1::2], c[2::2])]


def test_largura_da_interrupcao(galpao, folhas):  # noqa: F811
    s = Sessao(folhas["VG1"])
    antes, numeros = {n: s.vista(n) for n in ("mesa 0", "alma", "corte A")}, sorted(_textos(s.doc.objetos))
    assert _vaos(antes["alma"]) == [pytest.approx(0.015)] and (mp.ler(s.doc, "alma").vao, mp.ler(s.doc, "corte A").vao) == (3.0, None)
    a = antes["alma"]["caixa"]
    cota = s.usar("Cota horizontal", (a[0], a[1]), (a[2], a[1]), None, (a[0], a[1] - 0.1))[0]
    s.fazer(mp.alterar(s.doc, "alma", vao=20.0, refazer=_refazer(s, galpao)))
    for n in ("mesa 0", "alma"):                             # a peça toda, não só a vista clicada
        assert _vaos(s.vista(n)) == [pytest.approx(0.100)]
        assert _lados(s.vista(n)) == pytest.approx([_lados(antes[n])[0] + 0.085, _lados(antes[n])[1]], abs=1e-5)
    assert _lados(s.vista("corte A")) == pytest.approx(_lados(antes["corte A"]), abs=1e-6)
    assert sorted(_textos(o for o in s.doc.objetos if o.id != cota.id)) == numeros
    agora = next(o for o in s.doc.objetos if o.id == cota.id)
    assert cm.texto_da_cota(s.doc, agora.anotacao) == cm.texto_da_cota(folhas["VG1"], cota.anotacao) == "5989,5"      # a folha escreve 5990
    p, e = galpao
    assert _refeito(e, p.criterios, s.gravado())[0].igual


def test_peca_lisa_de_cada_lado(galpao, folhas):  # noqa: F811
    s = Sessao(folhas["VG1"])
    s.fazer(mp.alterar(s.doc, "alma", lado=30.0, refazer=_refazer(s, galpao)))
    antes = _lados(s.vista("alma"))[0]
    s.fazer(mp.alterar(s.doc, "alma", lado=60.0, refazer=_refazer(s, galpao)))
    assert _lados(s.vista("alma"))[0] - antes == pytest.approx(2 * 30 * 5 / 1000, abs=1e-5)
    s.fazer(mp.alterar(s.doc, "alma", lado=0.0, refazer=_refazer(s, galpao)))
    assert _lados(s.vista("alma")) == pytest.approx(_lados(next(v for v in pj.projecoes(folhas["VG1"]) if v["nome"] == "alma")), abs=1e-5)


def test_com_titulo_e_escala_no_mesmo_passo(galpao, folhas):  # noqa: F811
    s = Sessao(folhas["PL3"])
    s.fazer(mp.alterar(s.doc, "alma", titulo="ELEVAÇÃO", escala=5, vao=10.0, refazer=_refazer(s, galpao)))
    q = mp.ler(s.doc, "alma")
    assert (q.titulo, q.escala, q.vao) == ("ELEVAÇÃO", 5, 10.0) and set(map(lambda x: round(x, 5), _vaos(s.vista("mesa 0")))) == {0.1}
    p, e = galpao
    r, _novo = _refeito(e, p.criterios, s.gravado())
    assert r.igual and len(s.acoes) == 1


def test_vista_criada_sai_com_a_interrupcao_da_peca(galpao, folhas, pecas):  # noqa: F811
    s = Sessao(folhas["VG1"])
    s.usar("Criar vista", (3.0, -2.0), peca=copy.deepcopy(pecas["VG1"]), olhar="De trás", escala=5)
    nome = pj.CRIADA + s.doc.aplicacao["criadas"][-1]["id"]
    s.fazer(mp.alterar(s.doc, nome, vao=12.0, refazer=_refazer(s, galpao)))
    assert _vaos(s.vista(nome)) == [pytest.approx(0.060)] == _vaos(s.vista("alma"))


def test_a_folha_gerada_de_novo_mantem_a_interrupcao(galpao, folhas):  # noqa: F811
    p, e = galpao
    s, e = Sessao(folhas["VG1"]), copy.copy(e)
    s.fazer(mp.alterar(s.doc, "alma", vao=20.0, refazer=_refazer(s, galpao)))
    e.documentos = [s.doc]
    d = next(x for x in md.documentos(e, p.criterios, md.Escolha(desenhos=frozenset({"VG1"})))[0] if x.nome == "VG1")
    assert d.aplicacao["interrupcao"] == [20.0, 0.0] and _vaos(next(v for v in pj.projecoes(d) if v["nome"] == "alma")) == [pytest.approx(0.100)]
    assert all("interrupcao" not in x.aplicacao for x in folhas.values())


def test_recusas(galpao, folhas):  # noqa: F811
    s = Sessao(folhas["VG1"])
    with pytest.raises(cd.ComandoRecusado, match="não tem trecho interrompido"):
        mp.alterar(s.doc, "corte A", vao=10.0, refazer=_refazer(s, galpao))
    with pytest.raises(cd.ComandoRecusado, match="de 1 a 100 mm"):
        mp.alterar(s.doc, "alma", vao=0.0, refazer=_refazer(s, galpao))
    with pytest.raises(cd.ComandoRecusado, match="pelo projeto"):
        mp.alterar(s.doc, "alma", vao=10.0)


def test_pela_janela(qtbot, editor):  # noqa: F811
    from estructo_ui.janelas.desenho_metalica import JanelaPropriedadesDaVista
    v = editor.vista
    p = mp.ler(v.doc, "alma")
    j = JanelaPropriedadesDaVista(p, "vista", 5)
    qtbot.addWidget(j)
    assert (j.valores()["vao"], j.valores()["lado"]) == (3.0, 0.0) and not mp.pede_modelo(p, j.valores())
    j.vao.setValue(15.0)
    editor.perguntar_propriedades_da_vista = lambda _p, _n: j.valores()
    assert editor.propriedades_da_vista("alma")
    assert _vaos(next(x for x in pj.projecoes(v.doc) if x["nome"] == "mesa 0")) == [pytest.approx(0.075)]
    assert editor.peca_do_modelo().desenho.interrupcao == (15.0, 0.0)
    v.desfazer()
    assert not editor.alterado() and editor.peca_do_modelo().desenho.interrupcao is None
    j = JanelaPropriedadesDaVista(mp.ler(v.doc, "corte A"), "corte", 5)
    qtbot.addWidget(j)
    assert j.vao is None and "vao" not in j.valores()


def test_vao_largo_nao_encurta_a_peca(galpao, folhas):  # noqa: F811
    s = Sessao(folhas["VG1"])
    antes = _lados(s.vista("alma"))[0]
    s.fazer(mp.alterar(s.doc, "alma", vao=60.0, refazer=_refazer(s, galpao)))
    assert _lados(s.vista("alma"))[0] - antes == pytest.approx(57 * 5 / 1000, abs=1e-5)


def test_titulo_comprido_fica_no_lugar_ao_refazer(galpao, folhas):  # noqa: F811
    s = Sessao(folhas["VG1"])
    s.fazer(mp.alterar(s.doc, "corte A", titulo="CORTE A-A: CHAPA DE TOPO DA VIGA", escala=2))
    p, e = galpao
    assert _refeito(e, p.criterios, s.gravado())[0].igual
    x = {t.anotacao.pontos[0][0] for t in s.doc.objetos if t.anotacao is not None and t.anotacao.texto in ("CORTE A-A: CHAPA DE TOPO DA VIGA", "ESCALA 1:2")}
    assert max(x) - min(x) < 1e-6
