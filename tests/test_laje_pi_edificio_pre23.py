"""PRE.23a2: a laje π no edifício. As medidas esperadas são contas à mão sobre uma laje de 10 × 8 m entre eixos, com vigas de 40 cm:
entre as faces sobram 9,60 × 7,60 m, e o painel de 2,50 m, do meio de uma viga ao da outra, tem 8,00 m com 20 cm de apoio e 7,80 m de vão."""
from types import SimpleNamespace

import pytest

from estructo.geometria.secao_pi import SecaoPi
from estructo.lajes import painel_pi as pp
from estructo.lajes import paineis_pi as lpi
from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_alveolares as pal
from estructo.modelo.elementos import LAJE_PI, Abertura, CargaAplicada, CargaLinearLaje, Laje, Viga


def secao(h=0.60, b_cima=0.18):
    return al.secao_pi_por_medidas("P", largura=2.50, altura=h, mesa=0.05, entre=1.25, b_baixo=0.12, b_cima=b_cima)


def edificio(largura=10.0, **laje):
    from tests.test_peca_pre_moldada_pre4 import portico
    projeto, e = portico(xs=(0.0, largura))
    pav = e.pavimentos[1]
    x = largura
    pav.vigas = [Viga(n, pontos=p, b=0.40, h=0.90) for n, p in
                 (("V1", [(0, 0), (x, 0)]), ("V2", [(0, 8), (x, 8)]), ("V3", [(0, 0), (0, 8)]), ("V4", [(x, 0), (x, 8)]))]
    pav.lajes = [Laje("L1", contorno=[(0, 0), (x, 0), (x, 8), (0, 8)], espessura=0.12,
                      cargas=[CargaAplicada("Permanente", 1.5), CargaAplicada("Variável", 3.0)], **laje)]
    return projeto, e, pav


def com_paineis(s=None, largura=10.0, criterios=al.CriteriosPaineis(), **laje):
    projeto, e, pav = edificio(largura, **laje)
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], s or secao(), 0.05, 90.0, criterios))
    return projeto, e, pav


def test_larguras():
    """A menor largura guarda as nervuras: 1,25 + 0,16 + 2 × 0,05 = 1,51 m."""
    def larguras(total):
        return [(round(b, 4), t) for b, t in al.larguras_do_pi(total, 2.50, 1.51)]
    assert larguras(7.50) == [(2.5, 1)] * 3
    assert larguras(9.60) == [(2.5, 1)] * 3 + [(2.1, 1)]
    assert larguras(7.80) == [(2.5, 1)] + [(1.7667, 1)] * 3                 # com um só dariam 1,40; (2 × 2,50 + 0,30) / 3
    assert larguras(2.70) == [(2.5, 1), (0.2, 0)]                           # (2,50 + 0,20) / 2 = 1,35: faixa no local
    assert al.larguras_do_pi(9.60, 2.50, 1.51, al.INICIO)[0] == pytest.approx((2.1, 1))


def test_paineis_no_contorno():
    _p, e, pav = com_paineis()
    laje = pav.lajes[0]
    assert laje.tipo == LAJE_PI and laje.espessura == pytest.approx(0.65)
    assert [(p.corte_0, p.corte_1) for p in laje.nervura.paineis] == [(0.0, 2.5)] * 3 + [(0.2, 2.3)]      # o cortado, igual dos dois lados
    m = al.medidas(laje.nervura.paineis[1], 90.0, al._uniao(al.obstaculos(e, pav.id, laje)[0]))
    assert (m.comprimento, m.largura) == pytest.approx((8.0, 2.5)) and m.apoios == pytest.approx((0.2, 0.2))


def test_recusas():
    from tests.test_tabela_alveolar_pre8b import tabela
    _p, e, pav = edificio()
    ident = [pav.lajes[0].id]
    with pytest.raises(cm.ComandoRecusado, match="biapoiado"):
        al.distribuir_nas_lajes(e, ident, secao(), 0.05, criterios=al.CriteriosPaineis(ate=al.PASSA))
    with pytest.raises(cm.ComandoRecusado, match="sem tabela"):
        al.distribuir_nas_lajes(e, ident, secao(), 0.05, tabela=tabela())
    with pytest.raises(ValueError, match="nervura"):
        al.secao_pi_por_medidas("x", largura=2.5, altura=0.5, mesa=0.05, entre=1.25, b_baixo=0.20, b_cima=0.12)
    e.tipo_estrutura = "Moldada no local"
    with pytest.raises(cm.ComandoRecusado, match="laje π só entra no edifício pré-moldado"):
        al.distribuir_nas_lajes(e, ident, secao(), 0.05)


def test_trocar_a_alveolar_pela_pi():
    from tests.test_laje_alveolar_pre8 import secao as alveolar
    projeto, e, pav = edificio()
    h = cm.Historico(projeto)
    h.executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], alveolar(), 0.05))
    h.executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], secao(), 0.05))
    assert pav.lajes[0].tipo == LAJE_PI and not e.validar(projeto) if hasattr(e, "validar") else pav.lajes[0].tipo == LAJE_PI
    h.desfazer()
    assert pav.lajes[0].tipo == "Alveolar"


def test_uma_viga_nova_redistribui_e_o_arquivo_guarda(tmp_path):
    from estructo.modelo import arquivo
    projeto, e, pav = com_paineis()
    cm.Historico(projeto).executar(cm.criar(e, Abertura("S1", laje_id=pav.lajes[0].id, contorno=[(6.4, 3), (6.9, 3), (6.9, 4), (6.4, 4)]), pav.id))
    assert any("recortada" in p.motivo for p in lpi.solicitacoes(e, pav.id, pav.lajes[0]))        # em cima da nervura de x = 6,675
    arquivo.salvar(projeto, tmp_path / "x.estructo")
    assert arquivo.abrir(tmp_path / "x.estructo").edificios[0].pavimentos[1].lajes[0].nervura == pav.lajes[0].nervura


def test_abertura_na_mesa_fica_sem_verificacao():
    _p, e, pav = edificio()
    pav.aberturas = [Abertura("S1", laje_id=pav.lajes[0].id, contorno=[(5.8, 3), (6.3, 3), (6.3, 4), (5.8, 4)])]     # entre 5,425 e 6,675
    cm.Historico(_p).executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], secao(), 0.05, 90.0))
    assert [bool(p.motivo) for p in lpi.solicitacoes(e, pav.id, pav.lajes[0])] == [False, True, False, False]
    assert "abertura na mesa" in dict(pal.avisos(e))["PRE-40"]


def test_parede_sobre_a_nervura():
    """Painel 2 de x = 7,30 a 4,80; a primeira nervura fica a 0,625 da borda, em x = 6,675. Parede de 5 kN/m entre as faces das vigas (7,60 m):
    38 kN, M = 19 × 3,9 − 19 × 1,9 = 38 kN·m. Uniforme na nervura: (25 × 0,29)/2 + (25 × 0,05 + 4,5) × 1,25 = 10,8125 kN/m."""
    parede = CargaLinearLaje(natureza="Permanente", valor=5.0, pontos=[(6.675, 0.0), (6.675, 8.0)])
    _p, e, pav = com_paineis(cargas_lineares=[parede])
    paineis = lpi.solicitacoes(e, pav.id, pav.lajes[0])
    assert [round(sum(f.g for f in p.caso.forcas), 3) for p in paineis] == [0.0, 38.0, 0.0, 0.0]
    assert {f.y for f in paineis[1].caso.forcas} == {0.625} and all(f.q == 0.0 for f in paineis[1].caso.forcas)
    assert (paineis[1].vao, paineis[1].apoio, paineis[1].caso.g, paineis[1].caso.q) == pytest.approx((7.8, 0.2, 1.5, 3.0))
    pecas = {p.nome: p for p in lpi.pecas(e)}
    esperado = 1.4 * (10.8125 * 7.8 ** 2 / 8 + 38.0)
    assert pecas["LP2"].posicao.quantidade == 2 and pecas["LP2"].armado.msd == pytest.approx(esperado, rel=2e-3)
    # os dois painéis iguais, um com a parede e outro sem, são a mesma peça com a mesma armadura
    assert paineis[1].motivo == "" and [p.caso.forcas == () for _l, p in pecas["LP2"].paineis] == [False, True]


def test_a_peca_atende_nas_duas_posicoes():
    p = lpi.PainelNaLaje(vao=7.6, caso=pp.Caso(1.0, 2.0, (pp.Forca(1.0, 0.3, 10.0, 5.0),)))
    direto, girado = lpi._nas_duas_posicoes(p, 7.8, 2.5)
    assert direto.forcas == (pp.Forca(1.1, 0.3, 10.0, 5.0),) and girado.forcas == (pp.Forca(6.7, 2.2, 10.0, 5.0),)


def test_varios_casos_valem_o_pior_de_cada_um():
    base = dict(secao=SecaoPi(2.5, 0.6, 0.05, 1.25, 0.12, 0.18), comprimento=8.0, vao=7.8, apoio=0.2, capa=0.05, fck=40.0, fck_capa=30.0,
                fck_saque=12.0, fck_levantamento=28.0, cobrimento=0.02)
    longe, perto = pp.Caso(1.5, 3.0, (pp.Forca(3.9, 1.25, 3.0, 0.0),)), pp.Caso(1.5, 3.0, (pp.Forca(0.4, 0.35, 3.0, 0.0),))
    sozinhos = [pp.dimensionar(pp.DadosPainel(**base, g=c.g, q=c.q, forcas=c.forcas)) for c in (longe, perto)]
    juntos = pp.dimensionar(pp.DadosPainel(**base, g=longe.g, q=longe.q, forcas=longe.forcas, outros=(perto,)))
    assert juntos.msd == pytest.approx(max(s.msd for s in sozinhos))
    assert pp.reacao_em_servico(juntos.dados) == pytest.approx(max(pp.reacao_em_servico(s.dados) for s in sozinhos))
    for nome in ("Mesa, uso final, em cima", "Mesa, uso final, embaixo", "Cortante, biela da nervura"):
        def pedido(a, nome=nome):
            return next(c.solicitante for c in a.conferencias if c.nome == nome)
        assert pedido(juntos) == pytest.approx(max(map(pedido, sozinhos)))


def test_faixa_concretada_no_local_vai_para_a_borda():
    """Entre as faces, 2,70 m: um painel e 20 cm no local, em 7,60 m. Permanente: (25 × 0,65 + 1,5) × 1,52 m² = 26,98 kN; variável: 4,56 kN."""
    _p, e, pav = com_paineis(largura=3.10)
    n = pav.lajes[0].nervura
    assert len(n.paineis) == 1 and len(n.faixas_moldadas) == 1
    painel, = lpi.solicitacoes(e, pav.id, pav.lajes[0])
    assert sum(f.g for f in painel.caso.forcas) == pytest.approx(26.98, rel=1e-3)
    assert sum(f.q for f in painel.caso.forcas) == pytest.approx(4.56, rel=1e-3)
    assert {f.y for f in painel.caso.forcas} == {2.5}
    assert min(f.s for f in painel.caso.forcas) > 0.0 and max(f.s for f in painel.caso.forcas) < 7.8


def test_ponta_sem_viga():
    _p, e, pav = com_paineis()
    pav.vigas = [v for v in pav.vigas if v.nome != "V1"]
    assert {p.motivo for p in lpi.solicitacoes(e, pav.id, pav.lajes[0])} == {"ponta sem viga"}
    peca = lpi.pecas(e)[0]
    assert peca.armado is None and peca.motivo == "ponta sem viga" and not peca.ok


def test_peso_e_grelha():
    from estructo.cargas import somatorios as sm
    from estructo.vigas import processamento as vp
    projeto, e, pav = com_paineis()
    peca = next(p for p in pal.posicoes_do_pi(e) if p.nome == "LP2")
    assert peca.volume == pytest.approx(8.0 * (2.5 * 0.05 + 2 * 0.15 * 0.55), rel=1e-6)
    # três painéis de 0,29 m², o de 2,10 m com 2,10 × 0,05 + 0,165, e a capa em 9,60 m; menos os cantos dos pilares, que passam da viga
    peso = sum(p.total for p in sm.somar(projeto, e, pav.id).parcelas if p.caso == "PP" and p.elemento_id == pav.lajes[0].id)
    real = 25.0 * 7.6 * (3 * 0.29 + 2.1 * 0.05 + 0.165 + 9.6 * 0.05)
    assert peso == pytest.approx(real, rel=2e-3)
    s = vp.resolver_grelha(projeto, e, pav.id).snapshot
    nos = {n.id: n for n in s.nos}
    barras = [b for b in s.barras if b.tipo == "grelha_laje"]
    assert barras and all(abs(nos[b.no_i].x - nos[b.no_j].x) < 1e-6 for b in barras)          # só ao longo dos painéis
    assert len({round(nos[b.no_i].x, 3) for b in barras}) == 4


def test_processamento_memoria_e_relatorio():
    from estructo import relatorio_pecas, resultados_grupos
    from estructo.aplicacoes import detalhar
    from estructo.lajes import memoria, memoria_memorial
    from estructo.lajes import processamento as lpr
    projeto, e, pav = com_paineis()
    res = lpr.processar_pavimento(projeto, e, pav.id)
    lp, = res.lajes.values()
    assert lp.erro is None and lp.pi.ok and len(lp.pi.paineis) == 4
    itens = memoria.memoria_laje(lp)
    assert [i.titulo for i in itens] == ["L1: 1 painel LP1", "L1: 2 painéis LP2", "L1: 1 painel LP3"] and all(i.ok for i in itens)
    m = memoria_memorial.memoria_da_laje(lp)
    assert len(m.secoes) == 3 and not m.pendencias
    html = relatorio_pecas.pagina(SimpleNamespace(edificio=e, projeto=projeto, resultado=None))
    assert "Armadura dos painéis π" in html and "LP3" in html and "Painéis alveolares" not in html
    grupo = resultados_grupos._lajes(e, SimpleNamespace(lajes={pav.id: res}, tipos_detalhados=())) if hasattr(resultados_grupos, "_lajes") else []
    assert all(a.situacao != resultados_grupos.NAO_ATENDE for a in grupo)
    assert detalhar._pecas(projeto, e)[0]


def test_painel_que_nao_atende():
    from estructo.lajes import memoria
    from estructo.lajes import processamento as lpr
    projeto, e, pav = com_paineis(secao(0.30, 0.15))
    lp, = lpr.processar_pavimento(projeto, e, pav.id).lajes.values()
    assert "não atende:" in lp.erro and not any(i.ok for i in memoria.memoria_laje(lp))
    assert "LP1" in dict(pal.avisos(e, projeto.criterios))["PRE-41"]


def test_janela_e_comando(qtbot, monkeypatch):
    from estructo.tqs import secoes_lajes
    from estructo_ui import paineis_planta as pap
    from estructo_ui.janelas import paineis_alveolares as jpa
    from tests.test_peca_pre_moldada_tela_pre4 import _janela_com
    projeto, _e, pav = edificio()
    j = _janela_com(qtbot, projeto)
    monkeypatch.setattr(secoes_lajes, "catalogo", lambda pasta, pi=False: ([], ["pasta vazia"]))
    monkeypatch.setattr(pap, "gravar_secoes", lambda secoes, pi=False: None)
    monkeypatch.setattr(pap, "secoes_do_usuario", lambda pi=False: al.secoes_pi_genericas())

    def distribuir(janela):
        assert janela.pi and janela.tabela.item(0, 4).text() == "12 a 16, a cada 125" and al.PASSA not in \
            [janela.ate.itemText(k) for k in range(janela.ate.count())]
        janela.nova_secao(secao())
        janela._sair()
        return janela.result()
    monkeypatch.setattr(jpa.JanelaPaineis, "exec", distribuir)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(pav.id))
    assert pap.abrir(j, pi=True)
    planta = j._planta_de_trabalho()
    planta.lajes_enchimento = [pav.lajes[0].id]
    planta.concluir_enchimento()
    assert pav.lajes[0].tipo == LAJE_PI and "todos atendem" in j.statusBar().currentMessage()
    j._selecionar_do_3d([pav.lajes[0].id])
    assert j.inspector.objetos[0].get("nervura_verificacao").startswith("Atende")
    j._aplicar_propriedades({"nervura_angulo": 0.0})
    assert pav.lajes[0].tipo == LAJE_PI and len(pav.lajes[0].nervura.paineis) == 4          # 7,60 m: 2,50 e três de 1,70


def test_janela_da_secao(qtbot):
    from estructo_ui.janelas.paineis_alveolares import JanelaSecaoPi
    j = JanelaSecaoPi()
    qtbot.addWidget(j)
    assert j.secao is not None and al.tipo_da_secao(j.secao) == LAJE_PI
    j.campos["entre"].definir_valor(2.45)
    j._mostrar()
    assert j.secao is None and "Medidas inválidas" in j.aviso.text()


def _textos(doc):
    return " | ".join(o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto)


def _desenhos(projeto, e):
    from estructo.aplicacoes import detalhar as dt
    docs, _avisos = dt.gerar(projeto, e, ("pecas",))
    return {d.nome: d for d in docs}


def test_desenho_da_peca():
    """LP2, dois painéis de 8,00 × 2,50 m: barras de ponta a ponta com 2 cm de cobrimento (796 cm), as mesmas nas duas nervuras e nos dois."""
    from estructo.desenho import relacao_ferros as rf
    from estructo.desenho import relacao_prancha as rp
    projeto, e, _pav = com_paineis()
    peca = {p.nome: p for p in lpi.pecas(e)}["LP2"]
    doc = _desenhos(projeto, e)["LP2"]
    a = peca.armado
    assert (doc.tipo, doc.pasta, doc.multiplicador, rp._marca(doc)) == ("armadura_laje", "pre_moldados", 2, "LP2")
    ferros = [f for _o, f in rf._ferros(doc)]
    retas = {f.bitola: f for f in ferros if f.tipo == "reto"}
    assert retas[a.baixo.phi].quantidade == 2 * a.baixo.n and retas[a.cima.phi].quantidade == 2 * a.cima.n
    assert all(f.pontos[-1][0] - f.pontos[0][0] == pytest.approx(7.96) for f in retas.values())
    da_ponta = sum(x.estribos.quantidade for x in a.pontas)
    assert sum(f.quantidade for f in ferros if f.uso == "estribo") == 2 * (sum(f.quantidade for f in a.faixas) + da_ponta)
    # o estribo na nervura: 12 − 2 × 2 = 8 cm de largura e, sem entrar na capa, 60 − 4 = 56 cm de altura
    textos = _textos(doc)
    assert "Quatro alças, a 160 cm das pontas" in textos and f"Tela da mesa: {a.mesa.tela}" in textos and "FÔRMA DO PAINEL P" in textos
    assert not a.estribo_na_capa and any(t == "56" for t in textos.split(" | ")) and any(t == "8" for t in textos.split(" | "))
    # as barras de cima ficam dentro do estribo
    assert all(b.x - a.cima.phi / 20 >= 2.0 + a.estribo_mm / 10 - 1e-6 and b.x + a.cima.phi / 20 <= 10.0 - a.estribo_mm / 10 + 1e-6
               for b in a.cima.barras)


def test_planta_de_montagem():
    projeto, e, pav = com_paineis()
    doc = next(d for n, d in _desenhos(projeto, e).items() if "Montagem" in n)
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]
    assert doc.tipo == "forma_pre_moldado" and doc.pavimento_id == pav.id and doc.aplicacao["paineis"] == ["LP1", "LP2", "LP3"]
    assert [textos.count(n) for n in ("LP1", "LP2", "LP3")] == [2, 3, 2]                  # na planta e no quadro
    assert any("sem escoras" in t for t in textos) and not any("ATENÇÃO" in t for t in textos)


def test_sem_verificacao_sai_so_a_forma_e_o_desenho_velho_e_trocado():
    from estructo.desenho import etapas_detalhamento as et
    projeto, e, pav = com_paineis()
    h = cm.Historico(projeto)
    h.executar(et.pecas_pre_moldadas(projeto, e).diferenca)
    assert {(d.nome, d.tipo) for d in e.documentos if d.nome.startswith("LP")} == {(f"LP{k}", "armadura_laje") for k in (1, 2, 3)}
    pav.aberturas = [Abertura("S1", laje_id=pav.lajes[0].id, contorno=[(5.8, 3), (6.3, 3), (6.3, 4), (5.8, 4)])]
    h.executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], secao(), 0.05, 90.0))
    h.executar(et.pecas_pre_moldadas(projeto, e).diferenca)
    com_furo = next(p for p in lpi.pecas(e) if p.armado is None)
    do_pi = [d for d in e.documentos if d.nome.startswith("LP")]
    assert len(do_pi) == len({d.nome for d in do_pi}) == len(lpi.pecas(e))
    doc = next(d for d in do_pi if d.nome == com_furo.nome)
    assert doc.tipo == "forma_pre_moldado" and "PAINEL NÃO VERIFICADO: abertura na mesa" in _textos(doc)
    montagem = next(d for d in e.documentos if "Montagem" in d.nome)
    assert f"ATENÇÃO, {com_furo.nome}: NÃO VERIFICADO" in _textos(montagem)


def test_abrir_o_desenho_pela_laje():
    from estructo import detalhe_do_elemento as de
    from estructo.desenho import etapas_detalhamento as et
    projeto, e, pav = com_paineis()
    cm.Historico(projeto).executar(et.pecas_pre_moldadas(projeto, e).diferenca)
    assert de.tipos_de_detalhe("Laje", pav.lajes[0]) == ("pecas",)
    assert [d.nome for d in e.documentos if pav.lajes[0].id in de._ids(d.aplicacao) and d.tipo == "armadura_laje"] == ["LP1", "LP2", "LP3"]


@pytest.mark.parametrize("completar", [False, True])
def test_a_viga_precisa_passar_por_baixo_das_duas_nervuras(completar):
    """Painel da borda de x = 7,30 a 9,80, nervuras em 7,925 e 9,175. V1 só até 9,00 deixa a segunda no ar, também com uma viga 90 cm mais
    baixa no resto; até 9,30 ela apoia as duas."""
    projeto, e, pav = com_paineis()
    h = cm.Historico(projeto)
    h.executar(cm.alterar(e, pav.vigas[0].id, pontos=[(0, 0), (9.0, 0)]))
    if completar:
        h.executar(cm.criar(e, Viga("V5", pontos=[(9.0, 0), (10, 0)], b=0.40, h=0.6, dfs=0.9), pav.id))
    assert [p.motivo for p in lpi.solicitacoes(e, pav.id, pav.lajes[0])][0] == "ponta sem viga"
    assert "PRE-40" in dict(pal.avisos(e)) and (completar or "LP1 na L1" in dict(pal.avisos(e))["PRE-33"])
    if not completar:
        h.executar(cm.alterar(e, pav.vigas[0].id, pontos=[(0, 0), (9.3, 0)]))
        assert not any(p.motivo for p in lpi.solicitacoes(e, pav.id, pav.lajes[0]))


def test_a_prancha_nao_escreve_letra_que_a_fonte_nao_tem():
    projeto, e, _pav = com_paineis(al.secoes_pi_genericas()[2])
    docs = _desenhos(projeto, e)
    assert "FÔRMA DO PAINEL DUPLO T 250 × 60" in _textos(docs["LP1"]) and not any("π" in _textos(d) for d in docs.values())


def test_prancha_sem_textos_sobrepostos():
    from shapely.geometry import box

    from estructo.aplicacoes import trelicada_desenho as td
    projeto, e, _pav = com_paineis()
    for nome, doc in _desenhos(projeto, e).items():
        if not (nome.startswith("LP") or "Montagem" in nome):
            continue
        textos = [(o.anotacao.texto, box(*td._caixa(o.anotacao, doc.escala / 1000.0))) for o in doc.objetos
                  if o.anotacao is not None and o.anotacao.tipo == "Texto"]
        area = (doc.escala / 1000.0) ** 2                               # 1 mm² de papel
        assert not [(a, b) for i, (a, x) in enumerate(textos) for b, y in textos[i + 1:] if x.intersection(y).area > area], nome


def test_folha_fica_desatualizada_quando_a_laje_muda():
    from estructo.modelo import invalidacao as inv
    projeto, e, pav = com_paineis()
    docs = _desenhos(projeto, e)
    muda = SimpleNamespace(id=pav.lajes[0].id, tipo="Laje", pavimento_id=pav.id)
    assert inv._detalha(docs["LP1"], muda, "L1") and inv._detalha(next(d for n, d in docs.items() if "Montagem" in n), muda, "L1")
    assert not inv._detalha(docs["LP1"], SimpleNamespace(id="outra", tipo="Laje", pavimento_id=pav.id), "L9")


def test_montagem_do_pavimento_repetido():
    from estructo.aplicacoes import trelicada_desenho as td
    projeto, e, pav = com_paineis()
    pav.repeticoes = 3
    doc = next(d for n, d in _desenhos(projeto, e).items() if "Montagem" in n)
    assert "a planta se repete em 3" in _textos(doc) and "leva outros" not in _textos(doc)
    do_quadro = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.nivel == td.N_TABELA_TEXTO]
    assert do_quadro[do_quadro.index("Peças"):][:4] == ["Peças", "1", "2", "1"]           # LP1, LP2 e LP3 de um pavimento
