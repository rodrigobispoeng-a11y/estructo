"""MET.30e: a largura da interrupção da peça comprida, escolhida no editor.

Oráculo à mão, da VM.1 do galpão de exemplo em 1:5: a peça se interrompe uma vez, no meio. Um vão de 3 mm no papel tem 15 mm no documento; um de
20 mm, 100. O contorno da vista cresce a diferença, 85 mm, e as cotas dizem o mesmo comprimento. Com 900 mm da peça à vista, o contorno tem 915."""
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

from estructo.aplicacoes import metalica_conjuntos as mj
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_propriedades as mp
from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import projecao_metalica as pj


def _vaos(v) -> list[float]:
    """Entre uma ponta de trecho e o começo do seguinte (m do documento)."""
    c = [x for x, _s in pj.passos_da_peca(v)]
    return [b - a for a, b in zip(c[1::2], c[2::2])]


def _tirados(v) -> list[float]:
    """Quanto da peça sai em cada interrupção (mm dela)."""
    c = sorted(x for _c, x in pj.passos_da_peca(v))
    return [b - a for a, b in zip(c[1::2], c[2::2])]


def test_largura_da_interrupcao(galpao, folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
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
    assert cm.texto_da_cota(s.doc, agora.anotacao) == cm.texto_da_cota(folhas["VM.1"], cota.anotacao) == "5989,5"      # a folha escreve 5990
    p, e = galpao
    assert _refeito(e, p.criterios, s.gravado())[0].igual


def test_quanto_da_peca_e_mostrado(galpao, folhas):  # noqa: F811
    s, (p, e) = Sessao(folhas["VM.1"]), galpao
    assert mp.ler(s.doc, "alma").comprimento == pytest.approx(5989.5, abs=0.1)
    for quanto in (900.0, 1100.0):                           # 1:5, vão de 3 mm: o contorno tem os mm escolhidos e mais 15
        s.fazer(mp.alterar(s.doc, "alma", mostrada=quanto, refazer=_refazer(s, galpao)))
        q = mp.ler(s.doc, "alma")
        assert (q.mostrada, q.aparece) == (quanto, pytest.approx(quanto, abs=0.1)) and s.doc.escala == 5
        for n in ("alma", "mesa 0"):
            assert max(_lados(s.vista(n))) == pytest.approx((quanto + 15) / 1000, abs=2e-4) and _vaos(s.vista(n)) == [pytest.approx(0.015)]
        assert _refeito(e, p.criterios, s.gravado())[0].igual
    s.fazer(mp.alterar(s.doc, "alma", mostrada=0.0, refazer=_refazer(s, galpao)))
    assert "interrupcao" not in s.doc.aplicacao
    assert _lados(s.vista("alma")) == pytest.approx(_lados(next(v for v in pj.projecoes(folhas["VM.1"]) if v["nome"] == "alma")), abs=1e-5)


def test_peca_inteira_e_a_volta(galpao, folhas):  # noqa: F811
    for quanto in (mj.INTEIRA, 9000.0):                      # mais que a peça é a peça toda
        s = Sessao(folhas["VM.1"])
        s.fazer(mp.alterar(s.doc, "alma", mostrada=quanto, refazer=_refazer(s, galpao)))
        q = mp.ler(s.doc, "alma")
        assert q.mostrada == mj.INTEIRA and q.aparece == q.comprimento and not _vaos(s.vista("alma"))
        assert max(_lados(s.vista("alma"))) == pytest.approx(5.9895, abs=2e-4)
        s.fazer(mp.alterar(s.doc, "alma", mostrada=900.0, refazer=_refazer(s, galpao)))
        assert mp.ler(s.doc, "alma").aparece == pytest.approx(900, abs=0.1) and s.doc.escala == 5


def test_varias_interrupcoes_repartem_o_que_se_mostra(galpao, folhas):  # noqa: F811
    """A PM.3 tem quatro: a peça lisa junto de cada uma é a mesma, e a soma dos trechos é o comprimento escolhido."""
    s = Sessao(folhas["PM.3"])
    antes = mp.ler(s.doc, "alma").aparece
    tirado = _tirados(s.vista("alma"))
    s.fazer(mp.alterar(s.doc, "alma", mostrada=antes + 400, refazer=_refazer(s, galpao)))
    assert mp.ler(s.doc, "alma").aparece == pytest.approx(antes + 400, abs=0.5)
    if s.doc.escala == folhas["PM.3"].escala:
        assert [a - b for a, b in zip(tirado, _tirados(s.vista("alma")))] == pytest.approx([400 / len(tirado)] * len(tirado), abs=0.5)


def test_menos_que_as_chapas_mostra_o_minimo_e_avisa(galpao, folhas):  # noqa: F811
    from estructo.aplicacoes import metalica_refazer as mr
    p, e = galpao
    r = mr.refazer(e, p.criterios, folhas["PM.3"], interrupcao=(3.0, 1.0))
    assert "e não os 1 pedidos" in r.avisos[0]


def test_com_titulo_e_escala_no_mesmo_passo(galpao, folhas):  # noqa: F811
    s = Sessao(folhas["PM.3"])
    s.fazer(mp.alterar(s.doc, "alma", titulo="ELEVAÇÃO", escala=5, vao=10.0, refazer=_refazer(s, galpao)))
    q = mp.ler(s.doc, "alma")
    assert (q.titulo, q.escala, q.vao) == ("ELEVAÇÃO", 5, 10.0) and {round(x, 5) for n in ("alma", "mesa 0") for x in _vaos(s.vista(n))} == {0.2}       # MET.30f: as duas em 1:5
    p, e = galpao
    r, _novo = _refeito(e, p.criterios, s.gravado())
    assert r.igual and len(s.acoes) == 1


def test_vista_criada_sai_com_a_interrupcao_da_peca(galpao, folhas, pecas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    s.usar("Criar vista", (3.0, -2.0), peca=copy.deepcopy(pecas["VM.1"]), olhar="De trás", escala=5)
    nome = pj.CRIADA + s.doc.aplicacao["criadas"][-1]["id"]
    s.fazer(mp.alterar(s.doc, nome, vao=12.0, refazer=_refazer(s, galpao)))
    assert _vaos(s.vista(nome)) == [pytest.approx(0.060)] == _vaos(s.vista("alma"))


def test_a_folha_gerada_de_novo_mantem_a_interrupcao(galpao, folhas):  # noqa: F811
    p, e = galpao
    s, e = Sessao(folhas["VM.1"]), copy.copy(e)
    s.fazer(mp.alterar(s.doc, "alma", vao=20.0, refazer=_refazer(s, galpao)))
    e.documentos = [s.doc]
    d = next(x for x in md.documentos(e, p.criterios, md.Escolha(desenhos=frozenset({"VM.1"})))[0] if x.nome == "VM.1")
    assert d.aplicacao["interrupcao"] == [20.0, 0.0] and _vaos(next(v for v in pj.projecoes(d) if v["nome"] == "alma")) == [pytest.approx(0.100)]
    assert all("interrupcao" not in x.aplicacao for x in folhas.values())


def test_recusas(galpao, folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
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
    assert (j.valores()["vao"], j.valores()["mostrada"]) == (3.0, 0.0) and not mp.pede_modelo(p, j.valores())
    assert not j.mostrada.isEnabled() and j.mostrada.value() == round(p.aparece)
    j.quanto.setCurrentIndex(2)
    assert j.valores()["mostrada"] == mj.INTEIRA and not j.vao.isEnabled()
    j.quanto.setCurrentIndex(1)
    j.mostrada.setValue(1000.0)
    assert j.valores()["mostrada"] == 1000.0 and mp.pede_modelo(p, j.valores())
    j.quanto.setCurrentIndex(0)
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
    s = Sessao(folhas["VM.1"])
    antes = _lados(s.vista("alma"))[0]
    s.fazer(mp.alterar(s.doc, "alma", vao=60.0, refazer=_refazer(s, galpao)))
    assert _lados(s.vista("alma"))[0] - antes == pytest.approx(57 * 5 / 1000, abs=1e-5)


def test_titulo_comprido_fica_no_lugar_ao_refazer(galpao, folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    s.fazer(mp.alterar(s.doc, "corte A", titulo="CORTE A-A: CHAPA DE TOPO DA VIGA", escala=2))
    p, e = galpao
    assert _refeito(e, p.criterios, s.gravado())[0].igual
    x = {t.anotacao.pontos[0][0] for t in s.doc.objetos if t.anotacao is not None and t.anotacao.texto in ("CORTE A-A: CHAPA DE TOPO DA VIGA", "ESCALA 1:2")}
    assert max(x) - min(x) < 1e-6


# --- achados da revisão independente ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome", ["alma", "mesa 0"])
def test_vista_ampliada_nao_fica_sobre_outra_com_o_vao_largo(galpao, folhas, nome):  # noqa: F811
    um, dois = Sessao(folhas["VM.1"]), Sessao(folhas["VM.1"])
    um.fazer(mp.alterar(um.doc, nome, escala=2, vao=50.0, refazer=_refazer(um, galpao)))
    dois.fazer(mp.alterar(dois.doc, nome, escala=2))
    dois.fazer(mp.alterar(dois.doc, nome, vao=100.0, refazer=_refazer(dois, galpao)))
    p, e = galpao
    for s in (um, dois):
        caixas = mp.molduras(s.doc)
        assert not any(mp._cruzam(caixas[nome], c) for n, c in caixas.items() if n != nome)
        assert _refeito(e, p.criterios, s.gravado())[0].igual


def test_cabecalho_editado_fica_com_o_vao_largo(galpao, folhas):  # noqa: F811
    for medidas in ({"vao": 80.0}, {"mostrada": 6000.0}):          # o segundo leva a folha a 1:15
        s = Sessao(folhas["PM.3"])
        aco = next(o for o in s.doc.objetos if o.anotacao is not None and "Aço A" in o.anotacao.texto)
        s.fazer(cd.editar_anotacao(s.doc, aco.id, texto="GALVANIZADO"))
        s.fazer(mp.alterar(s.doc, "alma", refazer=_refazer(s, galpao), **medidas))
        assert "GALVANIZADO" in _textos(s.doc.objetos) and not any("Aço A" in t for t in _textos(s.doc.objetos))


def test_avisa_a_escala_e_o_que_nao_deu_e_volta_ao_padrao(galpao, folhas):  # noqa: F811
    from estructo.aplicacoes import metalica_refazer as mr
    p, e = galpao
    r = mr.refazer(e, p.criterios, folhas["VM.1"], interrupcao=(3.0, 5980.0))
    assert "e não os 5980 pedidos" in r.avisos[0] and "(era 1:5)" in r.avisos[1]
    s = Sessao(folhas["VM.1"])
    s.fazer(mp.alterar(s.doc, "alma", vao=20.0, titulo=" ", refazer=_refazer(s, galpao)))
    s.fazer(mp.alterar(s.doc, "alma", vao=3.0, refazer=_refazer(s, galpao)))
    assert "interrupcao" not in s.doc.aplicacao


def test_corte_parcial_interrompe_onde_a_peca(galpao, folhas, pecas):  # noqa: F811
    """O pedaço de 30 a 5 800 mm da VM.1 perde o mesmo trecho que a peça inteira; o que acaba dentro da interrupção guarda a ponta."""
    d = copy.copy(pecas["VM.1"].desenho)
    d.interrupcao = (3.0, 900.0)
    toda = mj.trechos(d, 5)
    pedaco = copy.copy(d)
    pedaco.acabado = (d.acabado[0] + 30.0, d.acabado[1] - 170.0)
    assert mj.trechos(pedaco, 5, inteira=d).cortes == toda.cortes
    pedaco.acabado = (d.acabado[0], d.acabado[0] + 3000.0)
    assert mj.trechos(pedaco, 5, inteira=d).cortes == [(toda.cortes[0][0], d.acabado[0] + 3000.0 - 50.0)]


def test_escolha_maior_que_a_peca_de_agora_nao_trava_o_titulo(folhas):  # noqa: F811
    s = Sessao(folhas["VM.1"])
    s.doc.aplicacao["interrupcao"] = [3.0, 7000.0]           # a peça encurtou no modelo depois da escolha
    s.fazer(mp.alterar(s.doc, "alma", titulo="NOVO"))
    assert mp.ler(s.doc, "alma").titulo == "NOVO" and s.doc.aplicacao["interrupcao"] == [3.0, 7000.0]


def test_o_minimo_nao_poe_uma_vista_sobre_a_outra_e_o_maximo_do_campo_e_a_peca_inteira(galpao, folhas):  # noqa: F811
    um, dois = Sessao(folhas["VM.1"]), Sessao(folhas["VM.1"])
    um.fazer(mp.alterar(um.doc, "alma", mostrada=1.0, refazer=_refazer(um, galpao)))
    caixas = list(mp.molduras(um.doc).values())
    assert not any(mp._cruzam(a, b) for i, a in enumerate(caixas) for b in caixas[i + 1:])
    dois.fazer(mp.alterar(dois.doc, "alma", mostrada=5989.0, refazer=_refazer(dois, galpao)))
    assert mp.ler(dois.doc, "alma").mostrada == mj.INTEIRA
