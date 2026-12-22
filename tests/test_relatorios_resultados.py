"""R.1 (28/11/2026): janela única de Relatórios, validação por grupo e relatório de pilares.

Pedido do Eng. Rodrigo (28/11/2026, 11h29 a 11h39 Cuiabá): «depois do processamento global, cada grupo de elementos
precisa ser validado»; relatório por grupo com o aproveitamento e as taxas; em pilares, lance a lance, o arranjo, o λ
e o método de dimensionamento usado; aceite do engenheiro por grupo (cartão de decisão, 11h33).

Oráculos (à mão, sem o código), no caso da fatia de pilares (`test_fatia_pilar.caso`: P1 e P2 50 × 20 cm, ℓ = 3,00 m,
C30, Nd,base = 1,4·30·5/2 + 1,4·25·0,50·0,20·3,00 = 115,5 kN):
- λ na direção da menor dimensão: ℓe·√12/h = 3,00·√12/0,20 = 51,96; na outra: 3,00·√12/0,50 = 20,78 (15.8.2,
  ℓe = ℓ do lance com β = 1);
- ν = Nd/(Ac·fcd) = 115,5/(0,10·30 000/1,4) = 0,0539; σd = Nd/Ac = 1155 kPa;
- ρ = As/Ac com o arranjo escolhido (n barras de φ): n·π·φ²/4/(0,50·0,20);
- método: pilar-padrão com curvatura aproximada (padrão dos critérios, 15.8.3.3.2).
Situação do grupo: só junta o que cada processamento já validado devolveu (oráculo: o próprio resultado montado à mão).
"""
from __future__ import annotations

import math
from types import SimpleNamespace as NS

import pytest

from estructo import execucao_global as eg
from estructo import relatorios_resultados as rr
from estructo import resultados_grupos as rgp
from estructo.modelo.registro_processamento import RegistroProcessamento, validar_registro

from test_fatia_pilar import caso

# D-2238: oráculos à mão com a carga da viga também no trecho rígido (comportamento anterior)
pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238", "pilares_materiais_classe_antes_d2431",
                                     "pilares_le_piso_a_piso_antes_d2449")


@pytest.fixture(scope="module")
def global_pilares():
    from estructo.pilares import processamento as pp
    proj, ed = caso()
    r = eg.ResultadoGlobal((eg.PORTICO, eg.PILARES))
    r.pilares = pp.processar(proj, ed)
    return proj, ed, r


def test_lambda_e_metodo_do_lance(global_pilares):
    _proj, _ed, r = global_pilares
    res = r.pilares.pilares[next(iter(r.pilares.pilares))].lances[0].resultado
    lx, ly = res.esbeltez
    assert sorted((lx, ly)) == pytest.approx(sorted((3.0 * math.sqrt(12) / 0.20, 3.0 * math.sqrt(12) / 0.50)),
                                             rel=1e-9)
    assert res.metodo == "curvatura"


def test_lances_do_pilar_com_taxas_e_croqui(global_pilares):
    _proj, _ed, r = global_pilares
    p = r.pilares.ordenados()[0]
    (la,) = rgp.lances_do_pilar(p)
    assert la.numero == 1 and la.secao == "50X20" and la.situacao == rgp.ATENDE
    nd = 1.4 * 30.0 * 5.0 / 2 + 1.4 * 25.0 * 0.50 * 0.20 * 3.0
    assert la.sigma == pytest.approx(nd / 0.10, rel=1e-6)
    assert la.nu == pytest.approx(nd / (0.10 * 30000 / 1.4), rel=1e-6)
    assert la.rho == pytest.approx(la.n_barras * math.pi * (la.bitola / 1000) ** 2 / 4 / 0.10, rel=1e-6)
    assert len(la.barras) == la.n_barras and len(la.contornos) == 1
    assert 0 < la.aproveitamento <= 1.0
    assert la.secoes and max(s[5] for s in la.secoes) == pytest.approx(la.aproveitamento)


def test_paginas_de_pilares(global_pilares):
    _proj, ed, r = global_pilares
    ctx = rr.Contexto(ed, r)
    inicio = rr.pagina("inicio", ctx)
    assert "estructo:grupo/pilares" in inicio and "Não conferido" in inicio
    grupo = rr.pagina("grupo/pilares", ctx)
    p1 = r.pilares.ordenados()[0]
    assert f"estructo:pilar/{p1.pilar_id}" in grupo and "λ máx" in grupo and "52" in grupo
    pilar = rr.pagina(f"pilar/{p1.pilar_id}", ctx)
    assert "Pilar-padrão com curvatura aproximada" in pilar
    # «os arranjos adotados por lance devem aparecer ao clicar no número do lance» (Rodrigo, 28/11/2026 11h59)
    assert "croqui:" not in pilar and f'href="estructo:pilar/{p1.pilar_id}/1"' in pilar
    assert "52 / 21" in pilar or "21 / 52" in pilar
    lance = rr.pagina(f"pilar/{p1.pilar_id}/1", ctx)
    assert "ELU1" in lance and "Análise local" in lance
    assert f"croqui:{p1.pilar_id}/1/" in lance and "Arranjo adotado" in lance and "Pilar-padrão com curvatura" in lance
    # «inclusive com o passo a passo das verificações» (Rodrigo, 28/11/2026 11h59)
    assert "Verificações passo a passo" in lance and "Desenvolvimento" in lance and "17.3.5.3.1" in lance
    assert "envoltoria_minima" not in lance and "intermediaria" not in lance  # estações com nome legível
    assert [t for t, _a in rr.trilha(f"pilar/{p1.pilar_id}/1", ctx)] == ["Relatórios", "Pilares", "Pilar P1",
                                                                          "Lance 1"]


def _resultado_falso():
    """Vigas e sapatas montadas à mão: V1 atende, V2 sem dimensionamento, S1 não atende no solo."""
    from estructo.modelo import Edificio, Pavimento
    ed = Edificio("R", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Tipo")])
    ter = ed.pavimentos[0]
    dim = NS(flexao=(), cortante=(), furos=())
    r = eg.ResultadoGlobal((eg.VIGAS, eg.SAPATAS))
    r.vigas = {ter.id: NS(vigas={"v1": NS(ok=True, viga_id="v1", nome="V1", erro=None, dimensionamento=dim,
                                          flechas=(), avisos=[]),
                                 "v2": NS(ok=False, viga_id="v2", nome="V2", erro="sem apoio", dimensionamento=None,
                                          flechas=(), avisos=[])})}
    r.sapatas = NS(sapatas={"s1": NS(sapata_id="s1", nome="S1", pavimento_id=ter.id, erro=None, ok=False,
                                     resultado=NS(erro=None, solo_atende=False, flexao_atende=True,
                                                  cortante_atende=True, puncao_atende=None))},
                   alavancas={}, corridas={})
    return ed, r


def test_situacao_por_grupo_e_aceite():
    ed, r = _resultado_falso()
    gs = {g.chave: g for g in rgp.grupos(ed, r)}
    assert list(gs) == [rgp.VIGAS, rgp.SAPATAS]
    v = {e.nome: e for e in gs[rgp.VIGAS].elementos}
    assert v["V1"].situacao == rgp.ATENDE and v["V2"].situacao == rgp.SEM_DIMENSIONAMENTO
    s1 = gs[rgp.SAPATAS].elementos[0]
    assert s1.situacao == rgp.NAO_ATENDE and "tensão no solo" in s1.motivos[0]
    reg = RegistroProcessamento()
    g = gs[rgp.VIGAS]
    assert rgp.estado_conferencia(reg, g)[0] == rgp.NAO_CONFERIDO
    rgp.registrar_grupos(reg, list(gs.values()))
    assert set(rgp.nao_conferidos(reg)) == {"Vigas", "Sapatas"}
    rgp.marcar_conferido(reg, g, "28/11/2026 12:00", "rodrigo")
    assert rgp.estado_conferencia(reg, g)[0] == rgp.CONFERIDO
    assert rgp.nao_conferidos(reg) == ["Sapatas"]
    assert validar_registro(reg) == []
    # o resultado muda (V2 passa a atender): o aceite deixa de valer sozinho
    r.vigas[ed.pavimentos[0].id].vigas["v2"] = NS(ok=True, viga_id="v2", nome="V2", erro=None,
                                                  dimensionamento=NS(flexao=(), cortante=(), furos=()), flechas=(),
                                                  avisos=[])
    g2 = next(x for x in rgp.grupos(ed, r) if x.chave == rgp.VIGAS)
    assert g2.assinatura != g.assinatura
    assert rgp.estado_conferencia(reg, g2)[0] == rgp.RESULTADO_MUDOU
    rgp.desmarcar(reg, rgp.VIGAS)
    assert rgp.estado_conferencia(reg, g2)[0] == rgp.NAO_CONFERIDO


def test_passos_do_lance_contra_a_conta_a_mao(global_pilares):
    """R.1c: o passo a passo do lance sai da memória do pilar (a mesma do memorial em PDF). Caso: As,mín =
    máx(0,15·Nd/fyd; 0,4 %·Ac) = máx(0,15·115,5/43,48; 4,00) = 4,00 cm² (17.3.5.3.1; o Nd da verificação é o maior das
    seções, sem γn); As,máx na emenda: 8 %·Ac = 80,00 cm² (17.3.5.3.2); bitola máxima bmín/8 = 200/8 = 25 mm
    (18.4.2.1)."""
    proj, ed, r = global_pilares
    p1 = r.pilares.ordenados()[0]
    ctx = rr.Contexto(ed, r, projeto=proj)
    mem = ctx.memoria_do_lance(p1.pilar_id, 1)
    vs = {v.nome: v for _k, _s, v in rr._verificacoes(mem)}
    assert vs["Armadura longitudinal mínima"].solicitante == pytest.approx(4.00, abs=5e-3)
    assert vs["Armadura longitudinal máxima"].resistente == pytest.approx(80.00, abs=5e-3)
    assert vs["Bitola máxima das barras"].resistente == pytest.approx(25.0, abs=1e-6)
    (la,) = rgp.lances_do_pilar(p1)
    flex = max((v for n, v in vs.items() if n.startswith("Flexão composta")), key=lambda v: v.razao)
    assert flex.razao == pytest.approx(la.aproveitamento, rel=1e-9)
    assert mem.falhas() == [] and la.recusados        # o adotado passa; os mais leves foram recusados
    assert "17,3,5" not in " ".join(m for _a, m in la.recusados)   # vírgula só nos números, não nos itens
    # fonte única: a página do lance mostra as mesmas contas do memorial
    pag = rr.pagina(f"pilar/{p1.pilar_id}/1", ctx)
    assert vs["Armadura longitudinal mínima"].calculo in pag and "As,mín = 4,00 cm²" in pag
    assert pag.count("Arranjos testados antes do adotado") == 1 and "Passo que reprovou" not in pag


def test_passo_que_nao_atende_fica_marcado():
    """«E com a indicação exatamente do passo que não atende» (Rodrigo, 28/11/2026 11h59): a faixa aponta
    `Memoria.falhas()[0]`, com a âncora do passo."""
    from estructo import memoria as me
    ok = me.Verificacao("Menor dimensão da seção", 14.0, 20.0, "cm", "NBR 6118:2023, 13.2.3", me.ATENDE,
                        calculo="b = 20,0 cm ≥ 14 cm", construtiva=True)
    falha = me.Verificacao("Bitola mínima das barras", 10.0, 8.0, "mm", "NBR 6118:2023, 18.4.2.1", me.NAO_ATENDE,
                           expressao="φℓ ≥ 10 mm", calculo="φℓ,mín = 8,0 mm < 10 mm", construtiva=True)
    mem = me.Memoria("p1", "Pilar P1", "Pilares", "", [
        me.Secao("Térreo: dimensões mínimas e γn (13.2.3)", [ok]),
        me.Secao("Térreo: armadura longitudinal (17.3.5.3 e 18.4.2)", [falha])])
    faixa = rr._falha_do_lance(mem)
    assert "Não atende no passo 2: Bitola mínima das barras (18.4.2.1)" in faixa and "#passo-2" in faixa
    passos = rr._passos(mem)
    assert "é este o passo que reprova o lance" in passos and "name='passo-2'" in passos
    assert "Armadura longitudinal (17.3.5.3 e 18.4.2)" in passos and "Térreo:" not in passos


def test_lance_sem_dimensionamento_aponta_o_motivo():
    """Lance com erro do motor: a memória o dá como NÃO VERIFICADO e a faixa aponta esse passo (âmbar)."""
    from estructo import memoria as me
    nv = me.Verificacao("Dimensionamento do lance", None, None, "", "NBR 6118:2023", me.NAO_VERIFICADO,
                        calculo="sem esforços")
    mem = me.Memoria("p1", "Pilar P1", "Pilares", "", [me.Secao("Térreo: dimensionamento", [nv])])
    assert "no passo 1: Dimensionamento do lance" in rr._falha_do_lance(mem)


def test_zero_negativo_sem_sinal():
    assert rr._n(-0.001) == rr._n(0.0) and rr._n(-0.5).startswith("-")


def test_registro_recusa_conferencia_malformada():
    assert validar_registro(RegistroProcessamento(conferencias={"vigas": {"data": "x"}}))


def test_janela_navega_e_confere(qtbot, global_pilares):
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal, desenhar_croqui
    _proj, ed, r = global_pilares
    ed.processamento = RegistroProcessamento()
    ctx = rr.Contexto(ed, r, registro=ed.processamento)
    chamadas = []

    def conferir(grupo, sim):
        chamadas.append((grupo, sim))
        (rgp.marcar_conferido if sim else lambda reg, g, *a: rgp.desmarcar(reg, g.chave))(
            ed.processamento, ctx.grupo(grupo), "28/11/2026 12:00")

    j = JanelaRelatorioGlobal([], contexto=ctx, ao_conferir=conferir)
    qtbot.addWidget(j)
    assert "Validação por grupo" in j.texto_da_pagina() and not j.botao_voltar.isEnabled()
    j.ir("grupo/pilares")
    assert "Marcar o grupo como conferido" in j.texto_da_pagina()
    from PySide6.QtCore import QUrl
    j._clicou(QUrl("acao:conferir/pilares"))
    assert chamadas == [("pilares", True)] and "Conferido" in j.texto_da_pagina()
    p1 = r.pilares.ordenados()[0]
    j.ir(f"pilar/{p1.pilar_id}")
    assert "Armadura longitudinal" in j.texto_da_pagina()
    j.ir(f"pilar/{p1.pilar_id}/1")
    assert "Arranjo adotado" in j.texto_da_pagina()
    j.voltar()
    j.voltar()
    assert j.endereco == "grupo/pilares"
    la = ctx.lances(p1.pilar_id)[0]
    img = desenhar_croqui(la.contornos, la.barras, la.phi_t)
    assert img.width() == img.height() > 0


def test_pasta_do_grupo_traz_o_relatorio_e_abre_a_janela(qtbot, monkeypatch):
    """«Dentro de cada pasta de grupo de elementos, mantenha os relatórios daquele grupo» (28/11/2026)."""
    from estructo_ui import navegador as nv
    secoes = nv.produtos_da_pasta(("pasta_edificio", "e1", "fundacoes"), {"e1": "Torre"})
    rel = next(s for s in secoes if s.titulo == "Relatórios")
    assert all(p.alvo.ref == "" for p in rel.produtos)        # relatório não é detalhe (filtro por `ref` na pasta)
    assert [(p.titulo, p.alvo.editor, p.alvo.pagina) for p in rel.produtos] == [
        ("Relatório de sapatas", nv.RELATORIOS, "grupo/sapatas"), ("Relatório de blocos", nv.RELATORIOS, "grupo/blocos")]
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    ed = Edificio("R", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Tipo")])
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(Projeto(edificios=[ed]))
    j.abrir_editor(rel.produtos[1].alvo)
    janela = j.janela_relatorio_global
    assert janela.isVisible() and "Processamento global" in janela.texto_da_pagina()


def test_conferencia_sobrevive_ao_salvar(tmp_path):
    from estructo.modelo import Edificio, Pavimento, Projeto, arquivo
    ed = Edificio("R", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Tipo")])
    ed.processamento.grupos_processados = {"pilares": "abc"}
    ed.processamento.conferencias = {"pilares": {"assinatura": "abc", "data": "28/11/2026 12:00", "responsavel": "r",
                                                 "situacao": rgp.ATENDE}}
    caminho = arquivo.salvar(Projeto(edificios=[ed]), tmp_path / "t.estr")
    reg = arquivo.abrir(caminho).edificios[0].processamento
    assert reg.conferencias == ed.processamento.conferencias and rgp.nao_conferidos(reg) == []


def test_texto_do_passo_na_unidade_da_tela_sem_referencias_internas():
    """«tf na tela, kN interno»: os textos dos motores (kN) passam para a unidade da tela; D-xxx sai (como no
    memorial, `memoria.limpar`)."""
    t = rr._texto_de_tela("VRd2 = 325,9 kN; M0 = 6,99 kN·m (Nd/1,5 (hipótese D-238))")
    assert f"{rr._g(325.9, 'forca', 2)} {rr._u('forca')}" in t
    assert f"{rr._g(6.99, 'momento', 2)} {rr._u('momento')}" in t and "D-238" not in t


def test_barras_de_largura_fixa(qtbot):
    """Barra como imagem de tamanho fixo: as de uma coluna começam e terminam no mesmo ponto (Rodrigo, 28/11/2026)."""
    from estructo_ui.janelas.relatorio_global import ALTURA_BARRA, LARGURA_BARRA, desenhar_barra
    assert 'src="barra:0.4100/' in rr.barra(0.41, "41 %") and 'width="62"' in rr.barra(0.41, "41 %")
    a, b = desenhar_barra("0.05/2E7D32"), desenhar_barra("1.3/C62828")
    assert (a.width(), a.height()) == (b.width(), b.height()) == (LARGURA_BARRA, ALTURA_BARRA)
    assert b.pixelColor(LARGURA_BARRA - 1, 0).name() == "#c62828"        # acima de 100 %: cheia, vermelha


def test_paginas_de_sapatas_e_blocos():
    """R.3: tabela por elemento com a barra do esforço sobre o admissível. Oráculo: σ/σadm = 235/300 = 0,783 e
    R/adm = 540/600 = 0,90 (as próprias razões, lidas dos textos «valor / limite» da tabela do processamento)."""
    ed, r = _resultado_falso()
    ctx = rr.Contexto(ed, r)
    g = ctx.grupo(rgp.SAPATAS)
    object.__setattr__(g.elementos[0], "valores", ("S1", "P1", "150 × 150 × 50", 500.0, "235 / 300", "8 ø10", "8 ø10", "Não atende", "OK",
                              "OK", "Não verificado", "Não atende"))   # o que `sapatas.processamento.linha` devolve
    pag = rr.pagina("grupo/sapatas", ctx)
    assert "barra:0.7833/" in pag and "σ máx / σadm" in pag and "✗" in pag
    assert rr._razao_de_texto("540 / 600") == (540.0, 600.0) and rr._razao_de_texto("540 / —") is None


def test_atalhos_3d_curvas_e_diagramas_nas_paginas(global_pilares):
    """Pedido do Eng. Rodrigo (28/11/2026): «ao clicar em um pilar ver ele em 3D com as vigas chegando nele com
    transparência; poder entrar nas curvas resistentes, visualizar os diagramas de normal, momento»; «faça o mesmo
    para os outros elementos»."""
    _proj, ed, r = global_pilares
    ctx = rr.Contexto(ed, r)
    p1 = r.pilares.ordenados()[0]
    pag = rr.pagina(f"pilar/{p1.pilar_id}", ctx)
    assert f"acao:3d/{p1.pilar_id}" in pag and f"acao:esforcos/{p1.pilar_id}" in pag
    lance = rr.pagina(f"pilar/{p1.pilar_id}/1", ctx)
    assert f"acao:interacao/{p1.pilar_id}/1" in lance and f"acao:3d/{p1.pilar_id}/1" in lance
    # o lance do processamento na numeração do relatório (1 = o mais baixo) traz a seção e as solicitações
    la = ctx.lance_processado(p1.pilar_id, 1)
    assert la is min(p1.lances, key=lambda x: x.cota_base) and la.resultado.solicitacoes
    assert ctx.lance_processado(p1.pilar_id, 99) is None


def test_atalho_3d_nas_fundacoes():
    ed, r = _resultado_falso()
    ctx = rr.Contexto(ed, r)
    g = ctx.grupo(rgp.SAPATAS)
    pag = rr.pagina("grupo/sapatas", ctx)
    assert f"acao:3d/{g.elementos[0].elemento_id}" in pag and ">Ver<" in pag


def test_janela_entrega_as_acoes_sem_trocar_de_pagina(qtbot, global_pilares):
    from PySide6.QtCore import QUrl

    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    _proj, ed, r = global_pilares
    ctx = rr.Contexto(ed, r)
    acoes = []
    j = JanelaRelatorioGlobal([], contexto=ctx, ao_acao=lambda a, alvo: acoes.append((a, alvo)))
    qtbot.addWidget(j)
    p1 = r.pilares.ordenados()[0]
    j.ir(f"pilar/{p1.pilar_id}/1")
    j._clicou(QUrl(f"acao:interacao/{p1.pilar_id}/1"))
    j._clicou(QUrl(f"acao:3d/{p1.pilar_id}/1"))
    assert acoes == [("interacao", f"{p1.pilar_id}/1"), ("3d", f"{p1.pilar_id}/1")]
    assert j.endereco == f"pilar/{p1.pilar_id}/1"


def test_principal_abre_o_pilar_em_3d_e_as_curvas(qtbot, global_pilares):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.pilares.visualizador import VisualizadorInteracao
    proj, ed, r = global_pilares
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    j.mostrar_relatorio_global(ed, r)
    p1 = r.pilares.ordenados()[0]
    janela = j.acao_do_relatorio("3d", p1.pilar_id)
    cena = janela.vista.cena
    viz = cena.vizinhos(p1.pilar_id, excluir_tipos=("Laje",))
    assert cena.selecao == {p1.pilar_id} and cena.isolados == frozenset([p1.pilar_id, *viz])
    assert cena.transparentes == frozenset(viz)
    # caixa de escopo em volta do pilar (28/11/2026, «mais próximo dos nós»)
    assert cena.corte is not None and cena.corte.minimo == cena.caixa_de_escopo(p1.pilar_id)[0]
    # do lance: a caixa vai só da base ao topo do lance 1, com 1 m de margem
    la = min(p1.lances, key=lambda x: x.cota_base)
    j3 = j.acao_do_relatorio("3d", f"{p1.pilar_id}/1")
    c3 = j3.vista.cena.corte
    assert (c3.minimo[2], c3.maximo[2]) == pytest.approx((la.cota_base - 1.0, la.cota_topo + 1.0))
    j3.close()
    v = j.acao_do_relatorio("interacao", f"{p1.pilar_id}/1")
    assert isinstance(v, VisualizadorInteracao) and "lance 1" in v.windowTitle() + getattr(v, "titulo", "")
    for w in (janela, v):
        w.close()


def test_resumo_estrutural_com_as_secoes_gerais(global_pilares):
    proj, ed, r = global_pilares
    pag = rr.pagina("resumo", rr.Contexto(ed, r, projeto=proj))
    assert "Resumo estrutural" in pag and "Pavimentos" in pag and "Situação dos grupos" in pag
    assert "Seções gerais indisponíveis" not in pag and "Materiais" in pag
    sem = rr.pagina("resumo", rr.Contexto(ed, r))
    assert "aparecem com o projeto aberto" in sem


def test_emissao_avisa_grupo_nao_conferido_sem_bloquear(qtbot):
    """R.1b (cartão de 28/11/2026: a emissão AVISA quando um grupo não foi conferido, sem bloquear). Oráculo: dois
    grupos processados, um com aceite válido e outro sem; o aviso cita só o sem aceite; com os dois aceitos, sem aviso."""
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo_ui.janelas.emitir import JanelaEmitir
    reg = RegistroProcessamento()
    reg.grupos_processados = {"pilares": "a1", "vigas": "b1"}
    reg.conferencias = {"pilares": {"assinatura": "a1"}, "vigas": {"assinatura": "velha"}}
    assert rgp.aviso_de_emissao(reg).startswith("Grupo ainda não conferido no último processamento: Vigas.")
    ed = Edificio("R", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Tipo")])
    ed.processamento = reg
    j = JanelaEmitir(Projeto(edificios=[ed]), ed)
    qtbot.addWidget(j)
    assert not j.aviso_conferencia.isHidden() and "Vigas" in j.aviso_conferencia.text()
    reg.conferencias["vigas"] = {"assinatura": "b1"}
    assert rgp.aviso_de_emissao(reg) == ""
    j2 = JanelaEmitir(Projeto(edificios=[ed]), ed)
    qtbot.addWidget(j2)
    assert j2.aviso_conferencia.isHidden()


def test_endereco_do_elemento_com_erro(qtbot, global_pilares):
    """Pedido de 28/11/2026: da marcação de erro na folha de emissão ao relatório de verificação do elemento."""
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    _proj, ed, r = global_pilares
    ctx = rr.Contexto(ed, r)
    p1 = r.pilares.ordenados()[0]
    assert rr.endereco_do_elemento(ctx, p1.pilar_id) == f"pilar/{p1.pilar_id}"
    assert rr.endereco_do_elemento(ctx, "nao-existe") == "inicio"
    j = JanelaRelatorioGlobal([], contexto=ctx)
    qtbot.addWidget(j)
    j.ir(f"elemento/{p1.pilar_id}")
    assert j.endereco == f"pilar/{p1.pilar_id}" and "Armadura longitudinal" in j.texto_da_pagina()
