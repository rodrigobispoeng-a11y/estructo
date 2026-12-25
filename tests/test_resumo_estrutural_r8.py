"""R.8 (22/12/2026): resumo estrutural, relatório geral de vigas e resumo de plantas e materiais com o conteúdo dos
relatórios do TQS (RESEST, RELGER e RESDES), no layout dos relatórios do Estructo.

Oráculos à mão, sem o código:
- torre de exemplo: Fundação −1,00; Térreo 0,00; Tipo 3,00 (× 4, piso a piso 3,00; topo 12,00); Cobertura 15,00. São 7
  pisos (0 a 6). A torre tipo começa no piso abaixo do primeiro «Tipo» (o Térreo): 6 pisos, altura 15,00 m; planta
  6,00 × 5,00 m; esbeltez 15/5 = 3,0. Edifício: 16/5 = 3,2;
- viga da fatia (`test_fatia_viga_grelha.caso`, q = 20 kN/m, 20 × 50, L = 5,00 m, sem peso próprio): reação de cada
  apoio 20·5/2 = 50 kN; momento característico do meio do vão = 2·M_MEIO; vão livre 4,80 m = 480 cm; DEPEV =
  0,20/2 − 0,3·0,50 < 0, logo 0.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo import execucao_global as eg
from estructo import relatorio_geral_vigas as rgv
from estructo import relatorios_resultados as rr
from estructo import resumo_estrutural as re_
from estructo.consumo import Consumo, ConsumoPavimento
from estructo.modelo import Criterio, Edificio, LancePilar, Laje, Pavimento, Pilar, Projeto, Viga
from estructo.modelo.emissao import Folha
from estructo.vigas import processamento as pr

from test_fatia_viga_grelha import M_MEIO, caso

antes_d2429 = pytest.mark.usefixtures("vigas_materiais_classe_antes_d2429")   # os oráculos da fatia são desse padrão


def _torre():
    def pav(nome, cota, tipo, rep=1, pd=3.0):
        p = Pavimento(nome, cota, pd, tipo)
        p.repeticoes = rep
        return p
    fun, ter, tip, cob = (pav("Fundação", -1.0, "Fundação", pd=0.0), pav("Térreo", 0.0, "Térreo", pd=1.0),
                          pav("Tipo", 3.0, "Tipo", 4), pav("Cobertura", 15.0, "Cobertura"))
    cont = [(0.0, 0.0), (6.0, 0.0), (6.0, 5.0), (0.0, 5.0)]
    tip.lajes = [Laje("L1", contorno=list(cont), espessura=0.12), Laje("L2", contorno=list(cont), espessura=0.15)]
    cob.lajes = [Laje("L1", contorno=list(cont), espessura=0.12)]
    ter.lajes = [Laje("L1", contorno=list(cont), espessura=0.12)]
    tip.vigas = [Viga("V1", pontos=[(0.0, 0.1), (6.0, 0.1)], b=0.20, h=0.50),
                 Viga("V2", pontos=[(0.0, 4.9), (6.0, 4.9)], b=0.20, h=0.50)]
    pil = [Pilar(n, x=xy[0], y=xy[1], lances=[LancePilar(tip.id, b=0.20, h=0.50)])
           for n, xy in (("P1", (0.1, 0.1)), ("P2", (5.9, 0.1)))]
    pil[1].lances[0].h = 0.60
    ed = Edificio("R", "Residencial", pavimentos=[fun, ter, tip, cob])
    ed.pilares = pil
    return ed, tip


def test_esbeltez_conta_a_torre_do_piso_abaixo_do_primeiro_tipo():
    ed, _tip = _torre()
    (torre, n1, e1), (edif, n2, e2) = re_.esbeltez(ed)
    assert (torre, n1, edif, n2) == ("Torre tipo", 6, "Edifício", 7)
    assert e1 == pytest.approx(15.0 / 5.0) and e2 == pytest.approx(16.0 / 5.0)
    assert re_.altura_total(ed) == pytest.approx(16.0)
    assert [k for _i, k in re_.pisos(ed)] == [6, 5, 4, 3, 2, 1, 0]      # de cima para baixo; o 0 é o mais baixo


def test_padronizacao_conta_secoes_e_espessuras_diferentes():
    ed, tip = _torre()
    assert re_.padronizacao(ed, tip) == {"Pilares": (2, 2), "Vigas": (2, 1), "Lajes": (2, 2)}


def test_modelo_do_pavimento_pelo_tipo_das_lajes():
    ed, tip = _torre()
    ed.modelo_estrutural = "IV"
    assert re_.modelo_do_pavimento(ed, tip) == "Grelha de lajes planas"
    tip.lajes[0].tipo = "Nervurada"
    assert re_.modelo_do_pavimento(ed, tip) == "Grelha de lajes nervuradas"
    ed.modelo_estrutural = "VI"
    assert re_.modelo_do_pavimento(ed, tip) == "Pórtico de lajes nervuradas"
    tip.lajes = []
    assert re_.modelo_do_pavimento(ed, tip) == "Pórtico somente de vigas"
    tip.vigas = []
    assert re_.modelo_do_pavimento(ed, tip) == "Não processada"


def test_cobrimento_abaixo_do_minimo_nao_passa_calado():
    """Tabela 7.2, CAA II: laje 2,5 cm, viga e pilar 3,0 cm. Laje digitada com 2,0 cm não atende."""
    ed, _tip = _torre()
    ed.caa = "II"
    ed.cobrimentos_usuario = {"laje": 20.0}
    linhas = {nome: (adot, minimo, ok) for nome, adot, minimo, ok in re_.cobrimentos(ed)}
    assert linhas["Pilares"] == ((3.0,), 3.0, True)
    assert linhas["Lajes convencionais"] == ((2.0, 2.0), 2.5, False)
    pag = re_._durabilidade(NS(edificio=ed), None)
    assert "Menor que o mínimo" in pag and re_.VERIFIQUE in pag


def test_quadro_do_consumo_separa_fundacoes_contencoes_e_prumadas():
    c = Consumo([ConsumoPavimento("Tipo", 2, 100.0, {"Vigas": 4.0, "Lajes": 10.0, "Escadas": 1.0}, {}, {"Vigas": 300.0}),
                 ConsumoPavimento("Fundação", 1, 50.0, {"Fundações": 8.0, "Muros e cortinas": 3.0}, {},
                                  {"Fundações": 200.0})],
                aco_prumadas=500.0, aco_por_grupo={"Vigas": 300.0, "Fundações": 200.0, "Pilares": 500.0})
    q = dict(re_.quadro_do_consumo(c, "concreto"))
    assert q["Tipo (×2)"] == {"Pilares": 0.0, "Vigas": 4.0, "Lajes": 10.0, "Fundações": 0.0, "Outros": 1.0}
    assert sum(q["Fundação"].values()) == 0.0
    assert q["Sapatas e blocos"] == {"Fundações": 8.0} and q["Muros e cortinas"] == {"Outros": 3.0}
    a = re_.quadro_do_consumo(c, "aco")
    assert dict(a)["Pilares (prumadas)"] == {"Pilares": 500.0}
    assert sum(sum(d.values()) for _n, d in a) == pytest.approx(c.aco)      # nada se perde nem conta duas vezes


def test_estabilidade_so_aparece_calculada_e_classifica_a_estrutura():
    ed, _tip = _torre()
    casos = [NS(gama_z=1.08, alfa=NS(valor=0.55)), NS(gama_z=1.12, alfa=NS(valor=0.61))]
    rel = NS(casos=casos, combinacoes=[NS(favt=1.13)], maior_gama_z=("ELU3", 1.12), limite_nos_fixos=1.10)
    assert re_.maximos_da_estabilidade(rel) == (1.12, 1.13, 0.61)
    original = re_.estabilidade_do
    try:
        re_.estabilidade_do = lambda _ctx: rel
        pag = re_._estabilidade(NS(edificio=ed), None)
        assert "Nós móveis" in pag and "1,12" in pag and re_.VERIFIQUE in pag
        rel.maior_gama_z = ("ELU3", 1.09)
        pag = re_._estabilidade(NS(edificio=ed), None)
        assert "Nós fixos" in pag and re_.VERIFIQUE not in pag
        re_.estabilidade_do = lambda _ctx: None
        assert re_.NAO_CALCULADA in re_._estabilidade(NS(edificio=ed), None)
    finally:
        re_.estabilidade_do = original


@pytest.fixture(scope="module")
def fatia():
    proj, ed, ter, v = caso(q=20.0)
    r = eg.ResultadoGlobal((eg.VIGAS,))
    return proj, ed, ter, v, r


@antes_d2429
def test_resumo_tem_as_doze_secoes_na_ordem_e_nenhuma_cai(fatia):
    proj, ed, ter, _v, r = fatia
    r.vigas = {ter.id: pr.processar_pavimento(proj, ed, ter.id)}
    pag = rr.pagina("resumo", rr.Contexto(ed, r, projeto=proj))
    posicoes = [pag.index(f"<h2>{k}. {t}</h2>") for k, (_c, t) in enumerate(re_.SECOES, 1)]
    assert posicoes == sorted(posicoes) and len(posicoes) == 12
    assert "indisponível" not in pag and "indisponíveis" not in pag
    assert "acao:calcular_resumo/" in pag and "TQS" not in pag.replace("REF-RESUMO", "")
    assert f"estructo:geral/vigas/{ter.id}" in pag


@antes_d2429
def test_relatorio_geral_de_vigas_contra_a_conta_a_mao(fatia):
    proj, ed, ter, v, r = fatia
    proc = pr.processar_pavimento(proj, ed, ter.id)
    r.vigas = {ter.id: proc}
    vp = proc.vigas[v.id]
    (vao,) = rgv.vaos_da_viga(vp)
    assert vao.l == pytest.approx(5.0) and (vao.b, vao.h) == pytest.approx((0.20, 0.50))
    assert vao.meio.m == pytest.approx(2 * M_MEIO, rel=1e-6)                # característico: sem o γf
    assert vao.meio.as_ == pytest.approx(max(vp.dimensionamento.flexao[0].resultado.as_calc, vao.meio.as_min))
    assert vao.posicao_max == pytest.approx(250.0, abs=1.0)
    c = vao.cisalhamento[0]
    assert (c["xi"], vao.cisalhamento[-1]["xf"]) == pytest.approx((0.0, 480.0))
    from estructo.tqs.comparar_vigas import reacoes_por_apoio
    reacoes = reacoes_por_apoio(vp, 1.4)
    assert [x[0] for x in reacoes] == pytest.approx([50.0, 50.0], rel=0.05)
    pag = rr.pagina(f"geral/vigas/{ter.id}", rr.Contexto(ed, r, projeto=proj))
    for t in ("Geometria e cargas", "Flexão", "Cisalhamento", "Torção", "Reações de apoio", "Legenda"):
        assert f">{t}</h" in pag, t
    assert "indisponível" not in pag and "TQS" not in pag
    assert [t for t, _a in rr.trilha(f"geral/vigas/{ter.id}", rr.Contexto(ed, r))] == [
        "Relatórios", "Relatório geral de vigas", ter.nome]
    assert f"estructo:geral/vigas/{ter.id}" in rr.pagina("geral/vigas", rr.Contexto(ed, r))


def test_suspensao_e_faixas_do_cisalhamento():
    """Rd = 87 kN com fywd = 43,5 kN/cm² → 2,00 cm² no trecho em que a viga apoiada chega."""
    from estructo.vigas import cortante as ct
    est = NS(phi=5.0, ramos=2, por_ramo=0.01, total_min=0.017, s=20.0)
    cort = NS(asw_calc=0.03, asw_min=0.017, vrd2=300.0, modelo=ct.MODELO_I, theta=45.0, fywd=43.5, vc=60.0, fator=1.0,
              d=45.0)
    t = NS(cortante=cort, estribos=est, faixas=((0.1, 2.5, 60.0, NS(**vars(est))), (2.5, 4.9, 118.725, est)), vsd=118.725)
    a, b = rgv._cisalhamento(t, NS(s0=0.1, s1=4.9), [NS(s=3.0, rd=87.0)])
    assert (a["suspensao"], b["suspensao"]) == pytest.approx((0.0, 2.0))
    assert a["asw"] == 0.0 and a["asw_ct"] == pytest.approx(2.0)      # 2 ramos × 0,01 cm²/cm
    assert b["asw"] == pytest.approx(3.0) and b["asw_ct"] == pytest.approx(3.0)
    assert (a["xi"], a["xf"], b["xf"]) == pytest.approx((0.0, 240.0, 480.0))


def test_plantas_precos_e_custos_por_pavimento():
    """Custos: a soma por pavimento fecha com o custo estimado (concreto + aço + fôrmas) e usa o preço cadastrado."""
    ed, tip = _torre()
    ed.folhas = [Folha("Planta de fôrmas", pavimento_id=tip.id), Folha("Det. pilares")]
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio("custo_concreto", 500.0, escopo="escritório"),
                      Criterio("custo_forma", 80.0, escopo="escritório")]
    pag = rr.pagina("materiais", rr.Contexto(ed, None, projeto=proj))
    for t in ("Relação de plantas", "Resumo de fôrmas de nervuras", "Custos por pavimento (R$)", "Preços cadastrados"):
        assert f"<h2>{t}</h2>" in pag, t
    assert "Det. pilares" in pag and ">500,00<" in pag and "Não há enchimentos definidos." in pag
    from estructo.consumo import consumo_do_edificio
    c = consumo_do_edificio(ed)
    assert f"<b>{rr._n(500 * c.concreto + 80 * c.forma, 2)}</b>" in pag


def test_preco_da_forma_de_nervura_entra_no_custo_so_com_preco():
    from estructo.consumo import Precos, custo
    sem = Precos(1.0, 1.0, 1.0)
    assert "Fôrmas de nervuras" not in custo(1, 1, 1, sem, nervuras=10)
    assert custo(1, 1, 1, Precos(1.0, 1.0, 1.0, forma_nervura=7.0), nervuras=10)["Fôrmas de nervuras"] == 70.0


def test_tabela_com_colunas_agrupadas_sai_na_letra_menor_do_papel():
    from estructo import relatorio_completo as rc
    larga = rr._tabela([("P", 1, 2), ("A", 10, 1)], [["x"] * 11], cab2=["c"] * 10)
    estreita = rr._tabela([("P", 1, 2), ("A", 3, 1)], [["x"] * 4], cab2=["c"] * 3)
    assert "class='tl'" in rc._tabelas_largas(larga) and "class='t'" in rc._tabelas_largas(estreita)


def test_botao_calcula_o_que_falta_e_guarda(monkeypatch):
    from estructo.analitico import estabilidade_guardada as egd
    from estructo.analitico import flechas_guardadas as fg
    ed, tip = _torre()
    ctx = NS(projeto=NS(), edificio=ed, resultado=NS(vigas={tip.id: NS()}))
    feitas = {}
    monkeypatch.setattr(egd, "guardada", lambda _p, _e: feitas.get("estabilidade"))
    monkeypatch.setattr(egd, "calcular", lambda _p, _e: feitas.setdefault("estabilidade", 1))
    monkeypatch.setattr(fg, "guardadas", lambda _p, _e, pid, conteudo=None: feitas.get(pid))

    def flechas(_p, _e, _pid):
        raise ValueError("grelha sem solução")
    monkeypatch.setattr(fg, "calcular", flechas)
    assert re_.o_que_falta(ctx) == [("estabilidade", ""), ("flechas", tip.id)]
    assert re_.calcular_o_que_falta(ctx) == ["Flechas do Tipo: grelha sem solução"]       # a falha aparece, não some
    assert re_.o_que_falta(ctx) == [("flechas", tip.id)]


def test_pasta_vigas_do_pavimento_abre_o_relatorio_geral():
    from estructo_ui import navegador as nav
    dado = ("grupo", "e1", "p1", "vigas")
    secoes = nav._produtos_da_pasta(dado, {"e1": "Residencial", "p1": "Tipo"}, processado=True)
    (produto,) = next(s for s in secoes if s.titulo == "Relatórios").produtos
    assert produto.titulo == "Relatório geral de vigas" and produto.alvo.pagina == "geral/vigas/p1"


def test_link_do_resumo_calcula_e_redesenha_a_pagina(qtbot, monkeypatch):
    from PySide6.QtCore import QUrl
    from estructo_ui.janelas import em_segundo_plano
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    ed, _tip = _torre()
    janela = JanelaRelatorioGlobal([], contexto=rr.Contexto(ed, eg.ResultadoGlobal(()), projeto=Projeto(edificios=[ed])),
                                   inicio="resumo")
    qtbot.addWidget(janela)
    chamadas = []
    monkeypatch.setattr(em_segundo_plano, "executar", lambda funcao, *_a, **_k: funcao(None))
    monkeypatch.setattr(re_, "calcular_o_que_falta", lambda ctx, aviso: chamadas.append(ctx))
    janela._clicou(QUrl("acao:calcular_resumo/"))
    assert chamadas == [janela.contexto] and janela.endereco == "resumo"
    assert "Consumo de aço" in janela.texto_da_pagina()
