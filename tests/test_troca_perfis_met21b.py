"""MET.21b: cores do aproveitamento nos perfis de aço e troca pelo perfil mais leve que atende (D-3076).

Oráculo da escolha: travessa biapoiada de 6 m, com momento, cortante e flecha pelas fórmulas da viga isostática (qL²/8, qL/2 e
5qL⁴/384EI) em cada perfil W do catálogo, do mais leve ao mais pesado. As resistências são as de `estructo.aco.barras`, com testes próprios.
"""
import math

import pytest

from estructo import mapa_aproveitamento as ma
from estructo import resultados_grupos as rgp
from estructo.aco import barras as ba
from estructo.aco import troca_perfis as tp
from estructo.aco.secoes import secao
from estructo.modelo import barras_de_aco as bda
from estructo.modelo import comandos as cm
from estructo.modelo import perfis_metalicos as pf
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_verificacao_metalica_met21 import GR50, _de, _verificar
from tests.test_vistas_de_trabalho_met20c import HP, W, _galpao

L, PERMANENTE, VARIAVEL = 6.0, 4.0, 10.0


def _com_travessa(**k):
    p, e = _galpao()
    t = _barra(e, (0.0, 0.0, 2.0), (L, 0.0, 2.0), articulada_inicio=True, articulada_fim=True, carga_permanente=PERMANENTE,
               carga_variavel=VARIAVEL, **k)
    return p, e, t


def _atende_a_mao(perfil: str, limite: float = 1.0) -> bool:
    s = secao(perfil)
    pp = 77.0 * s.area
    qd, q = 1.25 * pp + 1.5 * (PERMANENTE + VARIAVEL), pp + PERMANENTE + VARIAVEL
    momento = qd * L ** 2 / 8 / ba.flexao_x(s, GR50, L, 1.10).rd           # Cb = 1,136 da carga uniforme, arredondado para baixo
    cortante = qd * L / 2 / ba.cortante_y(s, GR50).rd
    flecha = 5 * q * L ** 4 / (384 * 200e6 * s.ix) / (L / 350)
    return max(momento, cortante, flecha) <= limite


def _a_mao(limite: float = 1.0, altura: float = math.inf) -> str:
    return next(x.nome for x in sorted((x for x in pf.catalogo().values() if x.familia == pf.W_HP and x.h <= altura), key=lambda x: (x.massa, x.h))
                if _atende_a_mao(x.nome, limite))


@pytest.mark.parametrize("limite, altura", [(1.0, None), (0.8, None), (1.0, 0.27)])
def test_travessa_escolhe_o_mesmo_perfil_da_conta_a_mao(limite, altura):
    p, e, t = _com_travessa()
    r = tp.otimizar(p, e, ids={t.id}, aproveitamento=limite, altura_maxima=altura)
    g, = r.grupos
    assert g.novo == _a_mao(limite, altura * 1000 if altura else math.inf) != W and not r.impedimento
    assert g.antes > 1.0 >= limite >= g.depois
    assert g.massa_depois == pytest.approx(6.0 * pf.perfil(g.novo).massa, rel=1e-3)
    assert t.perfil == W                                              # só propõe


def test_proposta_aplicada_da_a_mesma_verificacao_e_desfaz_de_uma_vez():
    p, e, t = _com_travessa()
    r = tp.otimizar(p, e)
    assert {(g.tipo, g.atual, len(g.alvos)) for g in r.grupos} == {("Pilar", HP, 6), ("Viga", W, 4), ("Barra", W, 1)}
    assert r.voltas >= 2 and all(g.muda and g.depois <= 1.0 for g in r.grupos)
    h = cm.Historico(p)
    h.executar(bda.trocar_perfis(e, r.trocas))
    novo = {g.tipo: g.novo for g in r.grupos}
    lance = e.pilares[0].lances[0]
    assert {lc.perfil for x in e.pilares for lc in x.lances} == {novo["Pilar"]} and t.perfil == novo["Barra"]
    assert (lance.b, lance.h) == pytest.approx((pf.perfil(lance.perfil).b / 1000, pf.perfil(lance.perfil).h / 1000))
    v = _verificar(p, e)
    assert not v.reprovados and not v.sem_verificacao
    for g in r.grupos:
        assert max(q.aproveitamento for q in v.perfis if q.elemento_id in g.alvos) == pytest.approx(g.depois, rel=1e-6)
    h.desfazer()
    assert e.barras_metalicas[0].perfil == W and {lc.perfil for x in e.pilares for lc in x.lances} == {HP}


def test_um_perfil_para_cada_peca():
    p, e, t = _com_travessa()
    solta = _barra(e, (6.0, 0.0, 2.0), (12.0, 0.0, 2.0), articulada_inicio=True, articulada_fim=True)
    juntas = {g.tipo: g for g in tp.otimizar(p, e, ids={t.id, solta.id}).grupos}
    assert set(juntas["Barra"].alvos) == {t.id, solta.id} and juntas["Barra"].novo == _a_mao()
    a, b = tp.otimizar(p, e, tp.POR_PECA, ids={t.id, solta.id}).grupos
    assert a.novo == _a_mao() and pf.perfil(b.novo).massa < pf.perfil(a.novo).massa


def test_peca_sem_verificacao_e_familia_que_nao_atende_ficam_como_estao():
    p, e, t = _com_travessa()
    t.carga_variavel = 5000.0
    canto = _barra(e, (6.0, 0.0, 2.0), (12.0, 0.0, 2.0), perfil='L 2.1/2" × 3/8"')       # engastada: a cantoneira não se verifica
    r = tp.otimizar(p, e, ids={t.id, canto.id})
    motivos = {i: g.motivo for g in r.grupos for i in g.alvos}
    assert motivos[t.id] == "nenhum perfil da família atende" and "sem verificação" in motivos[canto.id] and not r.trocas


def test_peca_fora_da_escolha_que_deixa_de_atender_e_avisada():
    from types import SimpleNamespace as NS
    peca = lambda i, nome: NS(elemento_id=i, nome=nome, banzos=(), barras=(i,))
    aviso, = tp._deixam_de_atender(NS(reprovados=[peca("a", "V1")]), NS(reprovados=[peca("a", "V1"), peca("b", "V2"), peca("c", "P1")]), {"c"})      # noqa: SLF001
    assert "V2" in aviso and "V1" not in aviso and "P1" not in aviso


def test_grande_deslocabilidade_impede_a_troca(monkeypatch):
    from estructo.aco import verificacao_edificio as ve
    real = ve.combinacoes
    monkeypatch.setattr(ve, "combinacoes", lambda *a: (*real(*a)[:2], ["Grande deslocabilidade em 3 combinações"]))
    p, e, t = _com_travessa()
    assert tp.otimizar(p, e, ids={t.id}).impedimento.startswith("Grande deslocabilidade")


def test_cancelar_para_a_conta():
    p, e, _t = _com_travessa()
    with pytest.raises(tp.Cancelado):
        tp.otimizar(p, e, cancelar=lambda: True)


def test_trocar_perfis_recusa_e_troca_so_o_lance_pedido():
    p, e, t = _com_travessa()
    q = e.pilares[0]
    with pytest.raises(cm.ComandoRecusado, match="catálogo"):
        bda.trocar_perfis(e, [{"id": t.id, "perfil": "W 1"}])
    with pytest.raises(cm.ComandoRecusado, match="nada muda"):
        bda.trocar_perfis(e, [{"id": t.id, "perfil": W}])
    e.pavimentos[1].vigas[0].perfil = ""
    with pytest.raises(cm.ComandoRecusado, match="não é de perfil"):
        bda.trocar_perfis(e, [{"id": e.pavimentos[1].vigas[0].id, "perfil": W}])
    from estructo.aplicacao import catalogo as cat
    dif = cat.CATALOGO["trocar_perfis"].funcao(e, [{"id": q.id, "perfil": W, "pavimentos": [q.lances[1].pavimento_id]}])
    cm.Historico(p).executar(dif)
    assert [x.perfil for x in e.pilares[0].lances] == [HP, W]


def test_mapa_e_cartao_com_os_perfis():
    from types import SimpleNamespace as NS
    p, e, t = _com_travessa()
    v = _verificar(p, e)
    m = ma.montar(NS(grupos=[], resultado=NS(metalicas=v)))
    assert m.elementos[t.id] == ma.Nota(rgp.NAO_ATENDE, _de(v, t)[0].aproveitamento, aco=True)
    q, (_f, mezanino, cobertura) = e.pilares[0], e.pavimentos
    baixo, alto = _de(v, q)[0], _de(v, q)[-1]
    # a travessa parte o lance de baixo (0 a 4 m) a 2 m: o lance fica com o pior dos dois trechos
    de_baixo = [x for x in _de(v, q) if (mezanino.id, 1) in x.lances]
    assert len(de_baixo) == 2 and baixo.lances == ((mezanino.id, 1),) and alto.lances == ((cobertura.id, 1),)
    pecas = m.das_pecas(e)
    assert pecas[f"{q.id}@{mezanino.id}#1"].fracao == max(x.aproveitamento for x in de_baixo)
    assert pecas[f"{q.id}@{cobertura.id}#1"].fracao == alto.aproveitamento
    viga = mezanino.vigas[0]
    assert m.elementos[viga.id].fracao == max(x.aproveitamento for x in _de(v, viga))
    from estructo import relatorios_resultados as rr
    from estructo import resultado_do_elemento as rde
    ctx = NS(grupos=[], resultado=NS(metalicas=v))
    cartao = rde.do_elemento(ctx, t.id)
    assert cartao.situacao == rgp.NAO_ATENDE and cartao.linhas[0].valor == W and cartao.linhas[1].fracao > 1.0
    assert cartao.endereco == rr.endereco_do_elemento(ctx, t.id) == f"perfil/{t.id}"


def test_janela_calcula_aplica_e_processa(qtbot, monkeypatch):
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import otimizar_perfis as op
    p, e, t = _com_travessa()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    j._selecao_3d = frozenset({t.id})                                           # noqa: SLF001
    processados = []
    monkeypatch.setattr(j, "processar_global", lambda grupos, *a, **k: processados.append(grupos))

    def usar(janela):
        assert janela.pecas.currentText() == "Só a seleção (1)" and not janela.aplicar_bt.isEnabled()
        assert janela.calcular() is not None and janela.aplicar_bt.isEnabled()
        assert janela.tabela.rowCount() == 1 and janela.tabela.item(0, 4).text() == _a_mao()
        janela.maximo.setValue(80)                                              # mudou o pedido: a proposta não vale mais
        assert not janela.aplicar_bt.isEnabled() and janela.tabela.rowCount() == 0
        janela.maximo.setValue(100)
        janela.calcular()
        return janela.aplicar()
    monkeypatch.setattr(op.JanelaOtimizarPerfis, "exec", usar)
    j.registro.executar("metalica.otimizar_perfis")
    QApplication.processEvents()
    assert t.perfil == _a_mao() and "metalicas" in processados[0]
    j.desfazer_modelo()
    assert e.barras_metalicas[0].perfil == W


def test_viga_de_mesmo_nome_leva_o_pavimento_e_a_lista_longa_e_cortada():
    from estructo_ui.janelas.otimizar_perfis import _nomes
    _p, e = _galpao()
    vigas = [(x, v) for x in e.pavimentos for v in x.vigas]
    for k, (_pav, v) in enumerate(vigas):
        v.nome = f"V{k + 1}"
    assert {n for g in tp.montar_grupos(e) if g.tipo == "Viga" for n in g.nomes} == {v.nome for _pav, v in vigas}
    (um, a), (outro, b) = vigas[0], next(x for x in vigas if x[0] is not vigas[0][0])
    b.nome = a.nome
    nomes = {n for g in tp.montar_grupos(e, tp.POR_PECA) if g.tipo == "Viga" for n in g.nomes}
    assert {n for n in nomes if "(" in n} == {f"{a.nome} ({um.nome})", f"{a.nome} ({outro.nome})"}
    assert _nomes(("P1", "P2")) == "P1, P2"
    assert _nomes(tuple(f"B{k}" for k in range(1, 21))) == "B1, B2, B3, B4, B5, B6, B7, B8, B9, B10 e mais 10"


def test_validacao_dos_relatorios_conta_cada_peca_de_aco_uma_vez():
    from estructo import execucao_global as eg
    from estructo import relatorios_resultados as rr
    p, e, _t = _com_travessa()
    r = _verificar(p, e)
    ctx = rr.Contexto(e, eg.ResultadoGlobal(passos=(), metalicas=r), None, None, p)
    html = rr._validacao(ctx)
    linha = html[html.index("Perfis de aço"):]
    assert f">{len({x.elemento_id for x in r.perfis})}<" in linha and "grupo/vigas" not in html


def test_depois_da_trava_o_perfil_ainda_desce_ate_o_mais_leve(monkeypatch):
    p, e, t = _com_travessa()
    t.perfil = "W 410 × 60,0"
    monkeypatch.setattr(tp, "VOLTAS_LIVRES", 0)                       # a trava vale desde a 1ª volta: o perfil só poderia subir
    g, = tp.otimizar(p, e, ids={t.id}).grupos
    assert g.novo == _a_mao() and pf.perfil(g.novo).massa < 60.0 and g.depois <= 1.0


def test_sem_acerto_nas_voltas_a_proposta_nao_se_aplica(monkeypatch):
    p, e, t = _com_travessa()
    monkeypatch.setattr(tp, "VOLTAS", 1)
    assert "não se estabilizaram" in tp.otimizar(p, e, ids={t.id}).impedimento


@pytest.mark.parametrize("outro", ["W 200 × 26,6", "W 410 × 60,0"])
def test_flecha_com_outro_perfil_acompanha_a_inercia(outro):
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
    p, e, t = _com_travessa()
    v = ve.Verificador(p, e, portico_resolvido(p, e, "teste"))
    k = next(i for i, q in enumerate(v.pecas) if q.elemento is t)
    flecha = next(q for q in v.peca(k, outro).verificacoes if "lecha" in q.nome)
    q = 77.0 * secao(W).area + PERMANENTE + VARIAVEL                  # o peso ainda é o do perfil do pórtico
    assert flecha.aproveitamento == pytest.approx(5 * q * L ** 4 / (384 * 200e6 * secao(outro).ix) / (L / 350), rel=0.02)


def test_descarte_rapido_so_tira_o_que_nao_passa():
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
    p, e, t = _com_travessa()
    t.carga_permanente, t.carga_variavel, t.perfil = 0.5, 1.0, "Ue 200 × 75 × 20 × 2,00"
    v = ve.Verificador(p, e, portico_resolvido(p, e, "teste"))
    k = next(i for i, q in enumerate(v.pecas) if q.elemento is t)
    nomes = [x.nome for x in tp._candidatos(t.perfil, None)][::12]
    fora = [n for n in nomes if v.nao_passa(k, n, 1.0)]
    assert fora and len(fora) < len(nomes) and not any(tp._passa(v.peca(k, n), 1.0) for n in fora)


def test_motivo_diz_o_limite_que_barrou():
    p, e, t = _com_travessa()
    g, = tp.otimizar(p, e, ids={t.id}, altura_maxima=0.11).grupos
    assert g.motivo == "nenhum perfil da família até 11,0 cm atende" and g.novo == W


def test_cartao_do_pilar_de_concreto_e_aco_mostra_o_pior():
    from types import SimpleNamespace as NS

    from estructo import resultado_do_elemento as rde
    p, e, _t = _com_travessa()
    e.pilares[0].lances[1].perfil = "W 150 × 13,0"
    e.pavimentos[1].vigas[0].cargas = []
    v = _verificar(p, e)
    ident = e.pilares[0].id
    pior = rgp.pior(*(x.situacao for x in v.perfis if x.elemento_id == ident))
    concreto = NS(elemento_id=ident, nome="P1", situacao=rgp.ATENDE, motivos=[], valores=[])
    ctx = NS(grupos=[NS(chave="outro", elementos=[concreto])], resultado=NS(metalicas=v))
    cartao = rde.do_elemento(ctx, ident)
    assert cartao.situacao == pior and any(x.rotulo == "Perfil" for x in cartao.linhas)


def test_avisa_o_pilar_trelicado_mesmo_sem_outra_peca_reprovada():
    from types import SimpleNamespace as NS
    mastro = NS(elemento_id="q", nome="PT1", banzos=("a", "b"), barras=())
    aviso, = tp._deixam_de_atender(NS(reprovados=[]), NS(reprovados=[mastro]), {"x"})
    assert "PT1" in aviso
