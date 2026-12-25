"""MET.21g: a lista de perfis da peça com o aproveitamento. Oráculos: a conta à mão da travessa biapoiada (`test_troca_perfis_met21b`) e o
próprio `Verificador` com o perfil no modelo; a tabela das faixas finitas é refeita por amostra."""
from __future__ import annotations

import math

import pytest

from estructo.aco import barras as ba
from estructo.aco import criticos_catalogo as cc
from estructo.aco import dobrados as do
from estructo.aco import lista_de_perfis as lp
from estructo.aco.secoes import secao
from estructo.modelo import comandos as cm
from estructo.modelo import barras_de_aco as bda
from estructo.modelo import perfis_metalicos as pf
from tests.test_troca_perfis_met21b import L, PERMANENTE, VARIAVEL, _com_travessa
from tests.test_verificacao_metalica_met21 import GR50
from tests.test_vistas_de_trabalho_met20c import HP, W


def _lista(p, e, ident, k=0):
    return lp.listar(lp.verificador(p, e), lp.grupos_da_peca(e, ident)[k])


def test_lista_a_familia_inteira_com_a_conta_a_mao():
    p, e, t = _com_travessa()
    lista = _lista(p, e, t.id)
    familia = [x for x in pf.catalogo().values() if x.familia == pf.W_HP]
    assert {x.perfil for x in lista} == {x.nome for x in familia} and [x.massa for x in lista] == sorted(x.massa for x in familia)
    # o peso próprio nos esforços é o do perfil de agora: a lista não refaz o pórtico
    pp = 77.0 * secao(W).area
    qd, q = 1.25 * pp + 1.5 * (PERMANENTE + VARIAVEL), pp + PERMANENTE + VARIAVEL
    for x in lista:
        s = secao(x.perfil)
        momento, cortante = qd * L ** 2 / 8 / ba.flexao_x(s, GR50, L, 1.10).rd, qd * L / 2 / ba.cortante_y(s, GR50).rd
        flecha = 5 * q * L ** 4 / (384 * 200e6 * s.ix) / (L / 350)
        assert x.resistencia == pytest.approx(max(momento, cortante), rel=5e-3), x.perfil
        assert x.flecha == pytest.approx(flecha, rel=5e-3) and x.passa == (max(momento, cortante, flecha) <= 1.0)


def test_trocar_pela_lista_muda_so_a_peca_e_desfaz():
    p, e, t = _com_travessa()
    grupo, = lp.grupos_da_peca(e, t.id)
    novo = next(x.perfil for x in lp.listar(lp.verificador(p, e), grupo) if x.passa)
    h = cm.Historico(p)
    h.executar(bda.trocar_perfis(e, lp.trocas(grupo, novo)))
    assert t.perfil == novo != W and {v.perfil for x in e.pavimentos for v in x.vigas} == {W}
    h.desfazer()
    assert t.perfil == W


def test_pilar_com_dois_perfis_tem_uma_lista_para_cada():
    p, e, _t = _com_travessa()
    q = e.pilares[0]
    q.lances[1].perfil = W
    a, b = lp.grupos_da_peca(e, q.id)
    assert (a.atual, b.atual) == (HP, W)
    assert lp.trocas(b, HP) == [{"id": q.id, "perfil": HP, "pavimentos": [q.lances[1].pavimento_id]}]
    v = lp.verificador(p, e)
    do_modelo = {x.perfil: x for x in v.resultado().perfis if x.elemento_id == q.id and x.perfil == W}
    da_lista = next(x for x in lp.listar(v, b) if x.perfil == W)
    assert da_lista.aproveitamento == pytest.approx(max(y.aproveitamento for y in do_modelo[W].verificacoes))


def test_peca_sem_verificacao_diz_o_motivo_e_nao_passa():
    from tests.test_barras_no_portico_met20c2 import _barra
    p, e, _t = _com_travessa()
    canto = _barra(e, (6.0, 0.0, 2.0), (12.0, 0.0, 2.0), perfil='L 2.1/2" × 3/8"')       # engastada: a cantoneira não se verifica
    lista = _lista(p, e, canto.id)
    assert lista and all(x.motivo and not x.passa and x.aproveitamento is None for x in lista)


def test_tabela_dos_dobrados_e_a_conta_das_faixas_finitas():
    dobrados = [x.nome for x in pf.catalogo().values() if x.familia in (pf.U_DOBRADO, pf.UE_DOBRADO)]
    secoes = [do._dobrada(secao(n)) for n in dobrados]                                       # noqa: SLF001
    assert {do._chave_do_catalogo(s) for s in secoes} == set(cc.TABELA)                      # noqa: SLF001
    for s, caso in zip(secoes[::17], (*do.CASOS, *do.CASOS, *do.CASOS)):
        pronta, conta = do._criticos(s, caso), do._calcular_criticos(s, caso)                # noqa: SLF001
        for a, b in ((pronta.local, conta.local), (pronta.distorcional, conta.distorcional)):
            assert (a is None) == (b is None)
            if a is not None:
                assert a.fator == pytest.approx(b.fator, rel=1e-6) and a.meia_onda == pytest.approx(b.meia_onda, rel=1e-4) and a.origem == b.origem


def test_do_cartao_a_troca_no_modelo(qtbot, monkeypatch):
    from types import SimpleNamespace as NS

    from estructo import resultado_do_elemento as rde
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import lista_de_perfis as jl
    p, e, t = _com_travessa()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    processados, perguntas = [], []
    monkeypatch.setattr(j, "processar_global", lambda grupos, *a, **k: processados.append(grupos))
    cartao = rde.do_elemento(NS(grupos=[], resultado=NS(metalicas=lp.verificador(p, e).resultado())), t.id)
    linha, = [x for x in cartao.linhas if x.acao == rde.PERFIS]
    assert linha.rotulo == "Aproveitamento" and linha.fracao == max(x.fracao for x in cartao.linhas if x.fracao)
    resposta = {"valor": ""}
    monkeypatch.setattr(jl.JanelaListaDePerfis, "perguntar", lambda self, texto, detalhe: perguntas.append((texto, detalhe)) or resposta["valor"])

    def clicar(janela, perfil):
        achado, = janela.tabela.findItems(perfil, jl.Qt.MatchFlag.MatchExactly)
        janela.tabela.itemClicked.emit(achado)

    def usar(janela):
        assert janela.tabela.rowCount() == sum(x.familia == pf.W_HP for x in pf.catalogo().values())
        assert janela.tabela.item(janela.tabela.currentRow(), 1).text() == W
        clicar(janela, W)
        assert not perguntas                                                     # o da própria peça: nada a perguntar
        janela.so_passam.setChecked(True)
        assert [janela.tabela.item(r, 1).text() for r in range(janela.tabela.rowCount())] == [x.perfil for x in janela.lista if x.passa or x.perfil == W]
        novo = next(x.perfil for x in janela.lista if x.passa)
        clicar(janela, novo)                                                     # cancelar: nada muda
        assert t.perfil == W and len(perguntas) == 1 and novo in perguntas[0][0] and perguntas[0][1].startswith("Passa")
        resposta["valor"] = jl.PROCESSAR
        clicar(janela, novo)
        assert t.perfil == novo
        return janela.result()
    monkeypatch.setattr(jl.JanelaListaDePerfis, "exec", usar)
    j.inspector.cartao.mostrar(cartao)
    k = cartao.linhas.index(linha)
    j.inspector.cartao._linhas[k][0].linkActivated.emit("perfis")                # noqa: SLF001
    assert t.perfil != W and "metalicas" in processados[0]
    j.desfazer_modelo()
    assert e.barras_metalicas[0].perfil == W


def test_percentual_na_celula():
    from estructo_ui.janelas.lista_de_perfis import _pct
    assert [_pct(v) for v in (None, 0.314, 1.0, 12.0, math.inf)] == ["—", "31 %", "100 %", "> 999 %", "não resiste"]
