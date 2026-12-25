"""R.15: «Abrir verificação» no botão direito: a calculadora do elemento com os dados e resultados do processamento.

Oráculos: a armadura da viga pela conta à mão da seção retangular (NBR 6118:2023, 17.2.2, bloco retangular 0,8x com
0,85·fcd) sobre o Md mostrado; a carga da sapata pela conta da fatia (`test_fatia_sapata`: 231 kN na ELU1); os dados da laje
têm de voltar iguais aos que geraram o modelo dela; no pilar, a calculadora com os dados do lance tem de escolher o mesmo
arranjo do edifício no lance de cima (dois caminhos: o do pórtico e o da combinação digitada)."""
from __future__ import annotations

import math
from types import SimpleNamespace as NS

import pytest

from estructo import unidades as un
from estructo import verificacao_do_elemento as ve

pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238")


@pytest.fixture(scope="module")
def edificio():
    """Pilares, vigas e sapatas da fatia, processados."""
    from estructo.fundacoes.sapatas import processamento as ps
    from estructo.pilares import processamento as pp
    from estructo.vigas import processamento as pv
    from test_fatia_sapata import _caso
    proj, ed = _caso()
    pav = next(p for p in ed.pavimentos if p.vigas)
    return NS(proj=proj, ed=ed, pav=pav, vigas=pv.processar_pavimento(proj, ed, pav.id), pilares=pp.processar(proj, ed),
              sapatas=ps.processar(proj, ed))


def test_secoes_da_viga_com_a_conta_a_mao(edificio):
    from estructo.vigas import calculadora as calc
    vp = next(iter(edificio.vigas.vigas.values()))
    v = ve.da_viga(vp, "Térreo")
    assert v.titulo == f"Viga {vp.nome} · Térreo" and v.ok is vp.ok
    assert [x.valores[0] for x in v.linhas] == ["Apoio P1", "Vão 1", "Apoio P2"]
    for linha in v.linhas:
        d = linha.dados
        assert linha.valores[1] == un.formatar_numero(d.md / 9.80665, 2)              # kN·m → tf·m
        r = calc.calcular(d)
        # x de Md = 0,68·b·x·fcd·(d − 0,4x) e As = Md/(fyd·(d − 0,4x)), com o d da calculadora (m, kN)
        dr, fcd, fyd, md = r.flexao.d / 100, d.fck * 1000 / 1.4, 500e3 / 1.15, abs(d.md)
        b = d.bf if d.bf is not None and d.md > 0 else d.bw
        x = (dr - math.sqrt(dr ** 2 - 4 * 0.4 * md / (0.68 * b * fcd))) / 0.8
        assert r.flexao.as_calc == pytest.approx(md / (fyd * (dr - 0.4 * x)) * 1e4, rel=1e-3)
        assert un.ler_numero(linha.valores[3]) >= un.ler_numero(linha.valores[2]) - 0.01 and linha.ok


def test_lances_do_pilar_e_a_calculadora_escolhem_o_mesmo_arranjo(edificio):
    from estructo.pilares import calculadora as calc
    from estructo.pilares.opcoes import opcoes_dos_criterios
    pilar = edificio.ed.pilares[0]
    pp = edificio.pilares.pilares[pilar.id]
    v = ve.do_pilar(pp)
    assert len(v.linhas) == 2 and v.ok is pp.ok and v.linhas[v.governa].dados in pp.lances
    for linha in v.linhas:
        la = linha.dados
        opcoes = opcoes_dos_criterios(edificio.proj.criterios, edificio.ed.norma, edificio=edificio.ed.id,
                                      pavimento=la.lance_id.partition("#")[0], elemento=pilar.id)
        d, combinacao = ve.dados_do_lance(edificio.ed, pilar, la, opcoes)
        assert d.n == pytest.approx(max(e.N for e in la.esforcos if e.combinacao == combinacao))
        escolhido = calc.calcular(d).escolha.arranjo
        if la is pp.lances[-1]:
            assert escolhido == la.resultado.escolha.arranjo
        else:              # o edifício não deixa o lance de cima com mais barras: o de baixo leva as dele (D-228)
            assert escolhido.area <= la.resultado.escolha.arranjo.area == pp.lances[-1].resultado.escolha.arranjo.area


def test_combinacoes_da_sapata(edificio):
    sp = edificio.sapatas.ordenadas()[0]
    v = ve.das_combinacoes(sp.sapata_id, "Sapata S1", sp.combinacoes, {p.id: p.nome for p in edificio.ed.pilares}, ok=sp.ok)
    elu1 = next(x for x in v.linhas if x.valores[0] == "ELU1")
    assert elu1.valores[1:3] == ("P1", "23,56") and v.ok                              # 231 kN = 23,56 tf


def test_dados_da_laje_voltam_iguais_aos_do_modelo_dela():
    from estructo.lajes import calculadora as cl
    d = cl.DadosLajeIsolada("L1", 4.0, 5.0, 0.12, 1.2, 2.0, 0.15, 0.50, continuos=("x1",))
    r = cl.resolver(d)
    laje = next(x for x in r.pavimento.lajes if x.id == r.laje.laje_id)
    assert ve.dados_da_laje(r.edificio, r.pavimento, laje, r.laje) == d
    v = ve.da_laje(r.laje)
    assert len(v.linhas) == len(r.laje.dimensionamento.camadas) and v.ok
    laje.furos = [object()]                                                            # a calculadora não representa
    assert ve.dados_da_laje(r.edificio, r.pavimento, laje, r.laje) is None


# ------------------------------------------------------------------------------------------------------------- telas
@pytest.fixture
def janela(qtbot, edificio, monkeypatch):
    pytest.importorskip("PySide6")
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(edificio.proj)
    j.processamentos_vigas[edificio.pav.id] = edificio.vigas
    j.processamentos_pilares[edificio.ed.id] = edificio.pilares
    j.processamentos_sapatas[edificio.ed.id] = edificio.sapatas
    monkeypatch.setattr(j, "processar_global", lambda *a, **k: pytest.fail("não devia processar de novo"))
    yield j
    for w in list(j._verificacoes_abertas().values()):
        w.close()


def test_viga_abre_na_secao_que_governa_e_troca_pela_tabela(janela, edificio):
    viga = edificio.pav.vigas[0]
    w = janela.abrir_verificacao_do_elemento(viga.id)
    p = w.painel_verificacao
    assert p.tabela.currentRow() == p.verificacao.governa and w.resultado is not None
    assert w.windowTitle() == f"Viga {viga.nome} · {edificio.pav.nome} · verificação" and w.faixa_info.isHidden()
    p.escolher(0)
    alvo = p.verificacao.linhas[0].dados
    assert w.dados().md == pytest.approx(alvo.md) and w.dados().bw == pytest.approx(alvo.bw)
    assert w.dados().crit == alvo.crit and w.dados().phi == alvo.phi
    assert viga.b == pytest.approx(edificio.pav.vigas[0].b)
    assert p.mudou.isHidden() and w.minimumSizeHint().height() < 700                   # cabe numa tela de 1080 linhas


def test_pilar_mostra_o_resultado_do_edificio_e_depois_o_dos_campos(janela, edificio):
    pilar = edificio.ed.pilares[0]
    w = janela.abrir_verificacao_do_elemento(pilar.id)
    p = w.painel_verificacao
    for i, linha in enumerate(p.verificacao.linhas):
        p.escolher(i)
        assert w.resultado is linha.dados.resultado
    w.recalcular()
    assert w.resultado is not p.verificacao.linhas[-1].dados.resultado and w.resultado is not None


def test_sapata_com_as_combinacoes_e_calcular_repete_o_resultado(janela, edificio):
    sp = edificio.sapatas.ordenadas()[0]
    w = janela.abrir_verificacao_do_elemento(sp.sapata_id)
    assert w.resultado is sp.resultado and w.painel_verificacao.tabela.rowCount() == len(sp.combinacoes)
    assert w.calcular() and w.resultado is not sp.resultado
    assert {k: (a.n, a.phi) for k, (a, _c) in w.resultado.armadura.items()} == {
        k: (a.n, a.phi) for k, (a, _c) in sp.resultado.armadura.items()}


def test_bloco_abre_com_as_combinacoes_do_edificio(janela, monkeypatch):
    from estructo.fundacoes.blocos import processamento as pb
    from test_fatia_bloco import _caso
    proj, ed = _caso()[:2]
    proc = pb.processar(proj, ed)
    janela.definir_projeto(proj)
    janela.processamentos_blocos[ed.id] = proc
    bp = proc.ordenados()[0]
    w = janela.abrir_verificacao_do_elemento(bp.bloco_id)
    assert [c.nome for c in w.visualizador.combinacoes] == [c.nome for c in bp.combinacoes]
    w.painel_verificacao.escolher(1)
    assert w.visualizador.combinacao.currentData() == w.painel_verificacao.verificacao.linhas[1].dados
    assert w.calcular() and len(w.visualizador.combinacoes) == len(bp.combinacoes)


def test_laje_do_ultimo_processamento_e_a_que_a_calculadora_nao_representa(janela, monkeypatch):
    from estructo.lajes import calculadora as cl
    r = cl.resolver(cl.DadosLajeIsolada("L1", 4.0, 5.0, 0.12, 1.2, 2.0, 0.15, 0.50))
    janela.definir_projeto(r.projeto)
    janela.resultado_global = (r.edificio.id, NS(lajes={r.pavimento.id: NS(lajes={r.laje.laje_id: r.laje})}, vigas={}), "", 1.0)
    monkeypatch.setattr(janela, "modelo_mudou_depois_do_resultado", lambda: True)
    w = janela.abrir_verificacao_do_elemento(r.laje.laje_id)
    assert w.resultado is r.laje and w.dados().vao_x == pytest.approx(4.0) and w.dados().permanente == pytest.approx(1.2, abs=0.01)
    assert len(w.documentos) == 2 and not w.painel_verificacao.mudou.isHidden()
    assert "TQS" not in " ".join(w.tabela.item(i, 5).text() for i in range(w.tabela.rowCount()))
    r.pavimento.lajes[0].furos = [NS(contorno=[])]
    monkeypatch.setattr(ve.LajeDoEdificio, "plantas", lambda self: [])
    w = janela.abrir_verificacao_do_elemento(r.laje.laje_id)
    assert w._entrada.isHidden() and w.calcular_bt.isHidden()


def test_sem_resultado_diz_o_motivo_e_nao_abre_exemplo(janela, edificio, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    ditos = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: ditos.append(a[2]))
    viga = edificio.pav.vigas[0]
    janela.processamentos_vigas[edificio.pav.id] = NS(vigas={viga.id: NS(
        viga_id=viga.id, nome=viga.nome, calculada=False, erro="sem apoio (D-123)", erro_calculo=None)})
    assert janela.abrir_verificacao_do_elemento(viga.id) is None
    assert "sem apoio" in ditos[0] and "D-123" not in ditos[0]


def test_processa_quando_falta_e_cancelar_nao_abre(janela, edificio, monkeypatch):
    pedidos = []
    janela.processamentos_pilares.clear()
    monkeypatch.setattr(janela, "processar_global", lambda grupos, *a: pedidos.append(grupos))
    assert janela.abrir_verificacao_do_elemento(edificio.ed.pilares[0].id) is None
    assert pedidos == [("formas", "grelhas", "portico", "pilares")]


def test_opcao_no_menu_da_planta_e_do_3d(janela, edificio, monkeypatch):
    abertos = []
    monkeypatch.setattr(janela, "abrir_verificacao_do_elemento", abertos.append)
    viga, pilar = edificio.pav.vigas[0], edificio.ed.pilares[0]
    acao = lambda m: next((a for a in m.actions() if a.objectName() == "abrirVerificacao"), None)      # noqa: E731
    janela._selecionar_do_3d_agora({viga.id})
    a = acao(janela.menu_da_planta(None, viga.id))
    assert a.text() == "Abrir verificação" and a.isEnabled()
    a.trigger()
    assert abertos == [viga.id]
    janela._selecionar_do_3d_agora({viga.id, pilar.id})
    assert not acao(janela.menu_da_planta(None, viga.id)).isEnabled()
    assert not janela.tem_verificacao("não existe")


def test_botao_direito_no_3d_escolhe_o_elemento_e_pede_o_menu(janela, edificio, qtbot):
    from estructo_ui.vista3d.widget import Vista3D
    vista = Vista3D(janela, False)
    qtbot.addWidget(vista)
    vista.carregar(edificio.ed)
    viga = edificio.pav.vigas[0]
    vista.escolher_no_pixel = lambda x, y: viga.id if x < 100 else None
    cliques, menus = [], []
    vista.elementoClicado.connect(lambda i, ctrl: cliques.append((i, ctrl)))
    vista.menuPedido3d.connect(lambda v, pos, i: menus.append((v, i)))
    assert vista.pedir_menu(10, 10) == viga.id
    assert cliques == [(viga.id, False)] and menus == [(vista, viga.id)]
    vista.selecionar({viga.id})
    vista.pedir_menu(10, 10)
    assert len(cliques) == 1 and len(menus) == 2                                      # já escolhido: a seleção fica
    assert vista.pedir_menu(500, 10) == "" and len(menus) == 2                        # no vazio, nada
    vista.modo_medicao = "Distância"
    assert vista.pedir_menu(10, 10) == "" and len(menus) == 2
    janela._selecionar_do_3d_agora({viga.id})
    textos = [a.text() for a in janela.menu_do_3d(vista, viga.id).actions() if a.text()]
    assert textos == ["Abrir verificação", "Abrir editor de armaduras", "Propriedades", "Ocultar", "Isolar", "Mostrar tudo"]
