"""Fatia 1 (17/11/2026): viga biapoiada lançada no modelador, esforços pela grelha do pavimento e dimensionamento.

Caso: pavimento «Térreo» na cota 3,00 sobre a «Fundação» (pé-direito 3,00 m); pilares P1 em (0; 0) e P2 em (5; 0),
20 × 20, que nascem na fundação; viga V1 20 × 50 de (0; 0) a (5; 0), sem peso próprio, com 10 kN/m permanentes
lançados (CargaAplicada). Concreto C30, granito.

Oráculo à mão (sem o código):
- módulo: Eci = 5600·√30 MPa; αi = 0,8 + 0,2·30/80 = 0,875; Ecs = αi·Eci (NBR 6118:2023, 8.2.8);
- EI = Ecs·b·h³/12, L = 5,00 m entre os centros dos pilares (os nós da grelha, seção 7 do MODELO-ANALITICO);
- mola G7 no apoio (giro em torno do eixo transversal), pela fórmula do TQS com REDMOL = 4 e LEPMOL = 1 (D-183,
  conferida em test_mola_g7_s2b2b4): kθ = 4·Ecs·(1,0·bw)·d³/12·(1/Lp)/4, d = 0,20 (largura do pilar na direção da
  viga), bw = 0,20, Lp = 3,00 (lance de baixo);
- viga com molas iguais kθ nas duas pontas sob q uniforme (equação dos três momentos, ou deflexão-rotação: giro da
  ponta θ = qL³/(24EI) − M·L/(2EI) e M = kθ·θ):
  M_apoio = (qL²/12)·α, α = kθ/(kθ + 2EI/L); M_meio = qL²/8 − M_apoio; V_apoio = qL/2 (simetria e equilíbrio);
- flecha no meio: w = 5qL⁴/(384EI) − M_apoio·L²/(8EI) + (qL/2)/kz, kz = Ecs·A_pilar/Lp (mola vertical G7).

Com as molas desligadas (kθ → 0) isso volta a M = qL²/8 e w = 5qL⁴/384EI, a biapoiada pura.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import armacao as am
from estructo.vigas import processamento as pr
from estructo.vigas.esforcos import ELU

from test_grelha_pavimento import _pilar

# D-379: oráculos e armaduras com os esforços das vigas pela grelha (critério «Grelha do pavimento»)
pytestmark = pytest.mark.usefixtures("vigas_pela_grelha")

Q, L, B, H = 10.0, 5.0, 0.20, 0.50
ECS = (0.8 + 0.2 * 30 / 80) * 5600 * math.sqrt(30) * 1000      # kN/m²
EI = ECS * B * H ** 3 / 12
LP = 3.0
K_THETA = 4 * ECS * (1.0 * 0.20) * 0.20 ** 3 / 12 * (1 / LP) / 4
K_Z = ECS * 0.20 * 0.20 / LP
ALFA = K_THETA / (K_THETA + 2 * EI / L)
M_APOIO = Q * L ** 2 / 12 * ALFA
M_MEIO = Q * L ** 2 / 8 - M_APOIO
W_MEIO = 5 * Q * L ** 4 / (384 * EI) - M_APOIO * L ** 2 / (8 * EI) + (Q * L / 2) / K_Z


def caso(q=Q, peso_proprio=False):
    ed = Edificio("Fatia viga", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    # D-1030 (29/11/2026): os oráculos das fatias de vigas e do editor são com Ø16 em todas as barras de flexão
    proj = Projeto(edificios=[ed], criterios=[Criterio("vigas_bitola_flexao_modo", "Ø16 em todas", "edifício", ed.id)])
    fund, ter = ed.pavimentos
    for i, x in enumerate((0.0, L), start=1):
        _pilar(ed, f"P{i}", x, 0.0, fund, fund)
    v = el.Viga("V1", b=B, h=H, pontos=[(0.0, 0.0), (L, 0.0)], sem_peso_proprio=not peso_proprio)
    v.cargas.append(el.CargaAplicada(valor=q, descricao="parede"))
    ter.vigas.append(v)
    return proj, ed, ter, v


def _so_permanente(proc):
    return cm.CombinacaoAnalise("G", cb.ELU, (("Permanente", 1.0),), "teste")


def test_esforcos_da_grelha_contra_a_conta_a_mao():
    proj, ed, ter, v = caso()
    proc = pr.resolver_grelha(proj, ed, ter.id)
    from estructo.vigas import leitura as lt
    esf = lt.esforco_do_solver(proc.snapshot, proc.resultados, [_so_permanente(proc)], v.id, divisoes=10)
    d = esf.diagramas[0]
    assert d.valor("m", 0.0) == pytest.approx(-M_APOIO, rel=1e-6)
    assert d.valor("m", L / 2) == pytest.approx(M_MEIO, rel=1e-6)
    assert d.valor("v", 0.0) == pytest.approx(Q * L / 2, rel=1e-9)
    assert d.valor("v", L) == pytest.approx(-Q * L / 2, rel=1e-9)
    # flecha no meio, caso Permanente (elástica linear)
    barra = next(b for b in proc.snapshot.barras if b.tipo == "grelha_viga"
                 and abs(proc.snapshot.no(b.no_i).x - 2.0) < 1e-9)
    w = cm.deslocamento_na_estacao(proc.snapshot, proc.resultados["Permanente"], cm.Estacao(barra.id, 0.5, "esq"))[2]
    assert -w == pytest.approx(W_MEIO, rel=1e-6)


def test_combinacoes_do_projeto_escalam_o_caso():
    """ELU1 = 1,4·G (NBR 8681, combinação normal, permanentes desfavoráveis em grupo), sem variável lançada."""
    proj, ed, ter, v = caso()
    proc = pr.processar_pavimento(proj, ed, ter.id, servico=False)
    vp = proc.vigas[v.id]
    assert vp.ok, vp.erro
    elu1 = next(d for d in vp.esforco.diagramas if d.nome == "ELU1")
    assert elu1.valor("m", L / 2) == pytest.approx(1.4 * M_MEIO, rel=1e-6)
    env = vp.esforco.envoltoria(ELU)
    assert max(env.v_max) == pytest.approx(1.4 * Q * L / 2, rel=1e-6)


def test_dimensiona_e_arma_pela_grelha():
    """Md no meio = 1,4·M_MEIO (envoltória); a armação real cobre a decalada (sem trecho descoberto) e tem estribos."""
    proj, ed, ter, v = caso(q=20.0)
    proc = pr.processar_pavimento(proj, ed, ter.id)
    vp = proc.vigas[v.id]
    assert vp.ok, vp.erro
    md = max(s.md for s in vp.dimensionamento.flexao)
    assert md == pytest.approx(1.4 * 2 * M_MEIO, rel=1e-6)
    inferiores = [b for b in vp.armacao.barras if b.face == am.INFERIOR]
    assert inferiores and vp.armacao.estribos
    assert am.cobertura(vp.armacao.barras, vp.dimensionamento) == []
    assert vp.flechas and vp.flechas[0].ok


def test_visualizador_da_grelha_por_pavimento():
    """Visualizador (modo Piso): diagrama de M com o máximo no meio = M_MEIO e o mínimo nos apoios = −M_APOIO; reação
    de cada apoio = qL/2 para cima; deslocamento máximo = W_MEIO; consulta da viga inteira de 0 a L."""
    from estructo.analitico import visualizador_grelha as vg
    proj, ed, ter, v = caso()
    proc = pr.resolver_grelha(proj, ed, ter.id)
    c = vg.combinacao_do_caso("Permanente")
    m = vg.cena(proc.snapshot, proc.resultados, c, "M", ter.id, {v.id: "V1"})
    assert {b.nome for b in m.barras} == {"V1"} and len(m.diagramas) == 5
    assert m.maximo == pytest.approx(M_MEIO, rel=1e-6) and m.minimo == pytest.approx(-M_APOIO, rel=1e-6)
    assert [a.fz for a in m.apoios] == pytest.approx([Q * L / 2] * 2, rel=1e-9)
    w = vg.cena(proc.snapshot, proc.resultados, c, "w", ter.id)
    assert w.maximo == pytest.approx(W_MEIO, rel=1e-6)
    linhas = vg.consulta(proc.snapshot, proc.resultados, c, vg.barras_do_elemento(proc.snapshot, v.id))
    assert linhas[0].s == pytest.approx(0.0) and linhas[-1].s == pytest.approx(L)
    assert linhas[0].v == pytest.approx(Q * L / 2, rel=1e-9)


def test_janela_principal_dimensiona_e_mostra_grelha_e_resultados(qtbot):
    """Na janela principal: Dimensionamento › Vigas › Processar resolve a grelha do pavimento atual, registra a origem
    «vigas» na Central e abre os resultados; Análise › Diagramas abre o visualizador do pavimento com o M."""
    from estructo.modelo import Obra
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import resultados_vigas as rv
    proj, ed, ter, v = caso(q=20.0, peso_proprio=True)
    proj.obra = Obra("Fatia", autores=["A"])
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    j._edificio_de_trabalho = lambda: ed
    j.pavimento_atual = ter.id
    proc = j.dimensionar_vigas(mostrar=True)
    assert proc is not None and proc.vigas[v.id].ok
    assert j.processamentos_vigas[ter.id] is proc
    linhas = rv.linhas(proc)
    assert linhas and all(ln[0] == "V1" for ln in linhas)
    assert j.janela_resultados_vigas.tabela.rowCount() == len(linhas)
    vis = j.abrir_visualizador_grelha("M")
    assert vis is not None
    j.processamentos_vigas.clear()
    j.registro.executar("dimensionamento.vigas.processar")         # pelo comando da faixa de opções
    assert ter.id in j.processamentos_vigas


def test_detalhe_editado_verificado_na_folha_e_emitido(tmp_path):
    """O fluxo inteiro, pelo modelo (o que a tela faz pelos comandos): detalhar as vigas → editar o detalhe (Editada) →
    Verificar (Verificada, cadeado) → puxar para a folha «Armação de vigas» A1 com carimbo → emitir DXF e PDF; a folha
    emitida fica com a revisão e os arquivos existem. O DXF tem as camadas do escritório dos ferros e do carimbo."""
    import ezdxf

    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import emitir as emt
    from estructo.desenho import verificacao as vf
    from estructo.modelo import comandos as cmd
    from estructo.modelo import emissao as em
    proj, ed, ter, v = caso(q=20.0, peso_proprio=True)
    hist = cmd.Historico(proj)
    res = dt.detalhar(proj, ed, ("vigas",))
    assert res.novos == ["V1"], res.resumo()
    hist.executar(res.diferenca)
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    assert doc.pavimento_id == ter.id and doc.verificacao == vf.GERADA
    hist.executar(vf.alterar_detalhe(ed, doc.id, objetos=list(doc.objetos)[:-1]))     # edição no editor
    assert doc.verificacao == vf.EDITADA
    hist.executar(vf.verificar(ed, doc.id))
    assert vf.travado(doc)
    folha = em.Folha("Det. arm. vigas", "Armação de vigas", "A1", ter.id)
    ed.folhas.append(folha)
    r = ad.puxar_com_continuacao(ed, folha.id, [doc.id], max_folhas=2)
    assert not r.nao_couberam and not r.novas
    hist.executar(r.diferenca)
    em.salvar_folha(folha)
    saida = emt.emitir(proj, ed, [folha.id], tmp_path, "17/11/2026")
    assert not [a for a in saida.avisos if "vazia" in a], saida.avisos
    assert sorted(p[-3:].lower() for p in saida.arquivos) == ["dxf", "pdf"]
    assert saida.folhas[0].status == em.EMITIDA
    dxf = next(p for p in saida.arquivos if p.lower().endswith(".dxf"))
    bloco = next(b for b in ezdxf.readfile(dxf).blocks if b.name.endswith("_V1"))     # o detalhe vai como bloco
    assert {"FERRO", "FERROLONG", "TEXTARM", "TITULOS"} <= {e.dxf.layer for e in bloco}
    # barras longitudinais no corte: círculo com hachura sólida, na camada das barras cortadas (preta no PDF), 0,09 mm no DXF
    cortadas = [e for e in bloco if e.dxf.layer == "LINHACOTA"]
    assert {e.dxftype() for e in cortadas} >= {"CIRCLE"} and all(e.dxf.lineweight == 9 for e in cortadas
                                                                  if e.dxftype() == "CIRCLE")


def test_viga_da_ultima_planta_sobre_pilar_que_chega_nao_e_solta():
    """C-04: os pilares morrem na planta de baixo (`novo_pilar`: «a de cima é a cobertura que ele sustenta») e o lance
    chega à cota do Térreo; a V1 apoia neles (a grelha também acha esses apoios). Sem o pilar, continua solta."""
    from estructo.modelo import consistencia_planta as cp
    proj, ed, ter, v = caso()
    assert cp.vigas_soltas(ed, ter) == []
    ed.pilares.clear()
    assert cp.vigas_soltas(ed, ter) == [v.id]


def test_diagramas_da_viga_por_combinacao():
    """Diagramas da viga (18/11/2026): M, V, T e w por combinação, com a combinação governante e os apoios. Oráculos
    do cabeçalho: ELU1 = 1,4·G → M máx = 1,4·M_MEIO no meio, V nas pontas = ±1,4·qL/2, T = 0 (viga reta sem
    excentricidade); w na combinação quase permanente (só G, ψ não entra) = W_MEIO no meio."""
    from estructo.vigas import diagramas as dg
    proj, ed, ter, v = caso()
    proc = pr.processar_pavimento(proj, ed, ter.id, servico=False)
    d = dg.montar(proc, v.id)
    assert [a.nome for a in d.apoios] == ["P1", "P2"] and d.comprimento == pytest.approx(L)
    assert d.apoios[0].centro == pytest.approx(0.0, abs=1e-9) and d.apoios[1].centro == pytest.approx(L)
    mx, mn = d.grandezas["M"].extremos(["ELU1"])
    assert mx.combinacao == "ELU1" and mx.valor == pytest.approx(1.4 * M_MEIO, rel=1e-6)
    assert mx.s == pytest.approx(L / 2) and mn.valor == pytest.approx(-1.4 * M_APOIO, rel=1e-6)
    vmax, vmin = d.grandezas["V"].extremos(["ELU1"])
    assert vmax.valor == pytest.approx(1.4 * Q * L / 2, rel=1e-6) and vmin.valor == pytest.approx(-1.4 * Q * L / 2,
                                                                                                  rel=1e-6)
    tmax, tmin = d.grandezas["T"].extremos()
    assert abs(tmax.valor) < 1e-6 and abs(tmin.valor) < 1e-6
    qp = next(n for n, t in d.combinacoes if t == "ELS-QP")
    w = d.grandezas["w"].curva(qp)
    assert w.valor(L / 2) == pytest.approx(W_MEIO, rel=1e-6)
    # divisão em 12 partes iguais por trecho e 24 nas auxiliares (18/11/2026): um trecho de L entre os eixos
    assert d.trechos() == [(0.0, pytest.approx(L))]
    assert d.pontos_divisao(12) == pytest.approx([L * i / 12 for i in range(1, 12)])
    assert len(d.pontos_divisao(24, internos=False)) == 25
    # reações (18/11/2026): R = V(c⁺) − V(c⁻); ELU1 biapoiada simétrica → 1,4·qL/2 em cada apoio
    for _a, rmx, rmn in d.reacoes(["ELU1"]):
        assert rmx.valor == pytest.approx(1.4 * Q * L / 2, rel=1e-6) and rmn.valor == pytest.approx(rmx.valor)
    s, vmaxs, vmins = d.grandezas["M"].envoltoria()
    todos_max, todos_min = d.grandezas["M"].extremos()
    assert len(s) == len(vmaxs) == len(vmins)
    assert max(vmaxs) == pytest.approx(todos_max.valor) and min(vmins) == pytest.approx(todos_min.valor)


def test_tela_diagramas_da_viga(qtbot):
    """Tela «Diagramas da viga» (pedido de 18/11/2026): a barra e os apoios no mesmo x dos diagramas, M/V/T/w ligáveis,
    a combinação no título, escala automática ou fixa e o valor no ponteiro do mouse. Aberta pela faixa de opções."""
    from PySide6.QtCore import QPointF, Qt
    from estructo.modelo import Obra
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import diagramas_viga as dvu
    proj, ed, ter, v = caso(q=Q, peso_proprio=False)
    proj.obra = Obra("Fatia", autores=["A"])
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    j._edificio_de_trabalho = lambda: ed
    j.pavimento_atual = ter.id
    j.registro.executar("analise.diagramas_viga")
    jd = next(w for w in j.janelas_grelha if isinstance(w, dvu.JanelaDiagramasViga))
    jd.resize(1400, 900)
    p = jd.painel
    p.resize(1100, 700)
    # alinhamento: o apoio P2 (centro em L) e o fim do diagrama no mesmo x
    assert p._x(jd.d.apoios[1].centro) == pytest.approx(p._x(L))
    # liga e desliga (torção incluída)
    assert [k for k, _r in p.paineis()] == ["M", "V", "N", "T", "w"]    # N zerado (grelha) desenhado mesmo assim
    jd.marcas["T"].setChecked(False)
    assert [k for k, _r in p.paineis()] == ["M", "V", "N", "w"]
    jd.marcas["T"].setChecked(True)
    # valor no ponteiro: ELU1 no meio do vão = 1,4·M_MEIO (tf·m na tela)
    r_m = dict(p.paineis())["M"]
    p.mouse = QPointF(p._x(L / 2), r_m.center().y())
    linhas = p.linhas_ponteiro()
    esperado = dvu._fmt(dvu.na_tela("M", 1.4 * M_MEIO))
    assert linhas[0] == f"x = {dvu._fmt(L / 2)} m" and f"ELU1: Mk = {esperado}" in linhas[1]
    # valores intermediários (1/12 de cada trecho) ligados por padrão; linhas auxiliares (1/24) como opção
    assert jd.valores_intermediarios.isChecked() and p.intermediarios
    jd.auxiliares.setChecked(True)
    assert p.linhas_auxiliares
    p.grab()                                                         # desenha sem erro com os valores ligados
    # vista móvel: o zoom na roda mantém parado o ponto do ponteiro; redimensionar não reenquadra; a opção enquadra
    p.enquadrar()
    base, zoom0 = p.base, p.zoom
    alvo_tela = QPointF(400, 300)
    antes = p.para_logico(alvo_tela)
    p.ampliar(2.0, alvo_tela)
    assert p.zoom == pytest.approx(2.0 * zoom0)
    assert p.para_logico(alvo_tela).x() == pytest.approx(antes.x()) and p.para_logico(alvo_tela).y() == pytest.approx(antes.y())
    assert base == p.tamanho_natural()                 # sem enquadramento: proporções próprias, não as da janela
    p.resize(900, 600)
    p.grab()
    assert p.base == base and p.zoom == pytest.approx(2.0 * zoom0)
    jd.enquadrar_sempre.setChecked(True)
    p.grab()
    assert p.zoom == 1.0 and p.base == (900.0, 600.0)
    jd.enquadrar_sempre.setChecked(False)
    # reação de apoio na tela (opção): «máx / mín» entre as combinações escolhidas
    jd.reacoes.setChecked(True)
    assert p.mostrar_reacoes and p.texto_reacao("P1")
    p.grab()
    # escala fixa e volta à automática
    auto = p.limite("M")
    jd.definir_escala_fixa("M", 10.0)
    assert p.limite("M") == pytest.approx(10.0)
    jd.definir_escala_fixa("M", None)
    assert p.limite("M") == pytest.approx(auto)
    # a combinação escolhida vai para o painel (e para o título do diagrama)
    for i in range(jd.lista.count()):
        it = jd.lista.item(i)
        it.setCheckState(Qt.CheckState.Checked if it.data(Qt.ItemDataRole.UserRole).split(" (")[0] in ("ELU1", "ELU2")
                         else Qt.CheckState.Unchecked)
    assert {n.split(" (")[0] for n in p.selecionadas} == {"ELU1", "ELU2"}
    assert "ELU1" in jd.copiar_valores() and "ELU2" in jd.copiar_valores()
    # aba Valores: os 13 pontos de 1/12 do vão (pontas incluídas), sem w nas combinações de ELU
    assert jd.valores.rowCount() == 13
    cab = [jd.valores.horizontalHeaderItem(j).text() for j in range(jd.valores.columnCount())]
    assert not any(c.startswith("w ") for c in cab)
    # abas: Diagramas, Valores e Resumo (a de Deslocamentos repetia as outras e saiu, 18/11/2026)
    assert [jd.abas.tabText(i) for i in range(jd.abas.count())] == ["Diagramas", "Valores", "Resumo"]


def test_diagramas_da_viga_em_dxf(tmp_path):
    """Exportação DXF dos diagramas (pedido de 18/11/2026). Oráculo: a polilinha do M da ELU1 tem o vértice do meio do vão
    na meia altura do diagrama (é o máximo, 1,4·M_MEIO, que define a escala automática) e o texto do máximo é só o valor
    em tf·m; Nk entra mesmo zerado; textos em Romans."""
    import ezdxf
    from estructo import unidades as un
    from estructo.vigas import diagramas as dg
    from estructo.vigas import diagramas_dxf as ddx
    proj, ed, ter, v = caso()
    proc = pr.processar_pavimento(proj, ed, ter.id, servico=False)
    d = dg.montar(proc, v.id)
    arq = ddx.exportar_dxf(d, str(tmp_path / "diag.dxf"), combinacoes=["ELU1"], intermediarios=True, reacoes=True, auxiliares=True)
    doc = ezdxf.readfile(arq)
    msp = doc.modelspace()
    textos = [t.dxf.text for t in msp.query("TEXT")]
    for r in ("Mk", "Vk", "Nk", "Tk", "w", "V1", "P1", "P2"):
        assert r in textos
    assert all(t.dxf.style == "Romans" for t in msp.query("TEXT"))
    mmax = un.de_interna(1.4 * M_MEIO, "momento", un.unidade_de_apresentacao("momento"))
    assert ddx._fmt(mmax) in textos and not any("máx" in t for t in textos)
    rf = un.de_interna(1.4 * Q * L / 2, "forca", un.unidade_de_apresentacao("forca"))
    assert textos.count(f"{ddx._fmt(rf)}{un.unidade_de_apresentacao('forca')}") == 2      # reação nos dois apoios
    y0_m = -0.9 - ddx.PASSO * 0.5
    polis = [pl for pl in msp.query("LWPOLYLINE") if pl.dxf.layer == "DIAG-CURVA"]
    meio = [(x, y) for pl in polis for x, y, *_ in pl.get_points() if abs(x - L / 2) < 1e-6]
    assert any(y == pytest.approx(y0_m - ddx.MEIA_ALTURA) for _x, y in meio)
