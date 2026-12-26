"""PV.1 (pedido do Eng. Rodrigo, 15/12/2026): o pavimento escolhido na árvore traz as armaduras das lajes, a grelha ELU
e a ELS, as pranchas da emissão e os quantitativos dele, cada um com a sua miniatura.

Oráculos no próprio teste: a miniatura da grelha é a cena do visualizador de esforços na envoltória de máximos da
finalidade, conferida estação a estação contra o maior valor das combinações isoladas; os quantitativos do pavimento são os números da
linha dele no consumo do edifício (`consumo_do_edificio`, a mesma fonte do resumo de materiais)."""
from __future__ import annotations

import pytest

from estructo.fundacoes.blocos import cargas as cb
from estructo.vigas import processamento as vp

from test_fatia_laje_continuidade import caso_duas

pytestmark = pytest.mark.usefixtures("faixas_d444", "plastificado_antes_d2239")


@pytest.fixture(scope="module")
def grelha():
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    return proj, ed, ter, vp.resolver_grelha(proj, ed, ter.id)


@pytest.mark.parametrize("finalidade", ["ELU", "ELS"])
def test_miniatura_da_grelha_e_a_cena_do_visualizador_na_envoltoria(grelha, finalidade):
    """A miniatura desenha a cena do visualizador de esforços (visual do TQS) na envoltória de máximos da finalidade.
    Oráculo: as combinações filtradas aqui pela finalidade e, estação a estação, o maior valor das cenas de cada
    combinação isolada (a definição de envoltória de máximos), sem passar pela envoltória do código."""
    from estructo.analitico import visualizador_esforcos as ve
    from estructo_ui import miniaturas_pavimento as mp
    _proj, _ed, _ter, proc = grelha
    fin = cb.ELU if finalidade == "ELU" else cb.QUASE_PERMANENTE
    combs = [c for c in proc.combinacoes if c.finalidade == fin]
    assert combs
    env = mp.envoltoria_da_finalidade(proc.combinacoes, finalidade)
    assert [c.nome for c in env.combinacoes] == [c.nome for c in combs]
    cena = mp.cena_da_grelha(proc, finalidade)
    grandeza = "My" if finalidade == "ELU" else "D"
    assert cena.grandeza == grandeza
    isoladas = [ve.cena(proc.snapshot, proc.resultados, c, grandeza, mp.DIVISOES_MINIATURA) for c in combs]
    assert cena.diagramas.keys() == isoladas[0].diagramas.keys()
    for bid, d in cena.diagramas.items():
        for i, pt in enumerate(d.pontos):
            assert pt.valor == pytest.approx(max(s.diagramas[bid].pontos[i].valor for s in isoladas), abs=1e-9)
    assert max(abs(cena.maximo), abs(cena.minimo)) > 0


def test_constantes_da_miniatura_sao_as_do_visualizador():
    from estructo_ui import miniaturas_pavimento as mp
    from estructo_ui.janelas import visualizador_esforcos as jve
    assert mp.COR_FUNDO_TQS == jve.COR_FUNDO_TQS and mp.OPACIDADE_DIAGRAMA == jve.OPACIDADE_DIAGRAMA


def test_miniaturas_da_grelha_e_da_folha(qtbot, grelha):
    from estructo.modelo.emissao import Folha
    from estructo.modelo.pranchas import CriteriosPranchas
    from estructo_ui import miniaturas_pavimento as mp
    _proj, ed, ter, proc = grelha
    for fin in ("ELU", "ELS"):
        img = mp.miniatura_da_grelha(proc, fin, 72, 54)
        assert img is not None and not img.isNull()
        assert img.width() == 144 and img.height() == 108           # 2× para telas de alta densidade
        assert mp.miniatura_da_grelha(proc, fin, 72, 54) is img      # guardada: a segunda não desenha
    folha = Folha("Fôrma do térreo", pavimento_id=ter.id)
    ed.folhas.append(folha)
    try:
        img = mp.miniatura_da_folha(ed, folha, CriteriosPranchas(), 288, 216)
        assert img is not None and not img.isNull()
    finally:
        ed.folhas.remove(folha)


def test_visualizador_de_esforcos_abre_na_envoltoria_da_finalidade(qtbot, grelha):
    """Grelha ELU/ELS abre o visualizador de esforços (o do TQS, como o do modelo espacial) na grelha do pavimento."""
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    proj, ed, ter, proc = grelha
    resolver = lambda *_a: (proc.snapshot, proc.resultados, proc.combinacoes, list(proc.avisos))  # noqa: E731
    elu = VisualizadorEsforcos(proj, ed, ter.id, "My", resolver=resolver, em_segundo_plano=False, finalidade="ELU")
    qtbot.addWidget(elu)
    assert elu.modelo.currentData() == ter.id
    assert elu.combinacao.currentText() == f"Envoltória {cb.ELU}: máximos"
    assert elu.resultado.currentData() == "My" and "Grelha ELU" in elu.windowTitle()
    els = VisualizadorEsforcos(proj, ed, ter.id, "D", resolver=resolver, em_segundo_plano=False, finalidade="ELS")
    qtbot.addWidget(els)
    assert els.combinacao.currentText() == f"Envoltória {cb.QUASE_PERMANENTE}: máximos"
    assert els.resultado.currentData() == "D"


def test_quantitativos_do_pavimento_sao_os_do_consumo(grelha):
    from estructo import relatorios_resultados as rr
    from estructo.consumo import consumo_do_edificio
    proj, ed, ter, _proc = grelha
    ctx = rr.Contexto(ed, None, None, ed.processamento, proj)
    html = rr.pagina(f"materiais/{ter.id}", ctx)
    linha = next(p for p in consumo_do_edificio(ed).pavimentos if p.nome == ter.nome)
    assert f"Quantitativos — {ter.nome}" in html
    assert rr._n(linha.concreto_total, 2) in html and rr._n(linha.forma_total, 1) in html
    assert "Fundação</td>" not in html                                 # só o pavimento escolhido
    assert [t for t, _a in rr.trilha(f"materiais/{ter.id}", ctx)] == ["Relatórios", "Resumo de plantas e materiais",
                                                                       f"Quantitativos {ter.nome}"]


def _secoes(dado, rot, **kw):
    from estructo_ui.navegador import produtos_da_pasta
    return {s.titulo: s.produtos for s in produtos_da_pasta(dado, rot, **kw)}


def test_cada_produto_fica_na_sua_subpasta():
    """Eng. Rodrigo, 15/12/2026 09h33 UTC: «cada produto fica dentro da subpasta (exemplo: pranchas de vigas fica
    dentro da pasta vigas)»."""
    from estructo_ui.navegador import DESENHO_GRELHA, RELATORIOS, VISUALIZADOR_GRELHA, alvo_do_item, produtos_das_folhas
    rot = {"E1": "Torre", "P1": "Tipo", "F1": "Vigas do tipo", "estado:F1": "A1 • Emitida • R00",
           "status:F1": "Emitida"}
    assert list(_secoes(("pavimento", "E1", "P1"), rot)) == ["Modelo estrutural"]
    folhas = produtos_das_folhas([("folha", "E1", "P1", "F1")], rot)
    vigas = _secoes(("grupo", "E1", "P1", "vigas"), rot, extras={"Pranchas": folhas})
    assert list(vigas) == ["Armação de vigas", "Pranchas", "Relatórios", "Listagens"]
    f = vigas["Pranchas"][0]
    assert (f.titulo, f.estado, f.alvo.origem) == ("Vigas do tipo", "em_dia", ("folha", "E1", "F1"))
    assert "Pranchas" in _secoes(("grupo", "E1", "P1", "lajes"), rot)
    assert "Pranchas" in _secoes(("grupo", "E1", "P1", "plantas"), rot)
    grelha = _secoes(("grupo", "E1", "P1", "grelha"), rot)
    assert [(p.titulo, p.alvo.editor, p.alvo.origem, p.estado) for p in grelha["Grelha"]] == [
        ("Desenho da grelha", DESENHO_GRELHA, ("grelha_desenho", "E1", "P1"), "em_dia"),   # GR.1: o modelo, sempre
        ("Grelha ELU", VISUALIZADOR_GRELHA, ("grelha", "E1", "P1", "ELU"), "sem_calculo"),
        ("Grelha ELS", VISUALIZADOR_GRELHA, ("grelha", "E1", "P1", "ELS"), "sem_calculo")]
    assert {p.estado for p in _secoes(("grupo", "E1", "P1", "grelha"), rot, processado=True)["Grelha"]} == {"em_dia"}
    assert alvo_do_item(("grupo", "E1", "P1", "grelha"), rot).origem == ("grelha", "E1", "P1", "ELU")
    q = _secoes(("grupo", "E1", "P1", "listagens"), rot)["Quantitativos"][0]
    assert (q.alvo.editor, q.alvo.pagina, q.estado) == (RELATORIOS, "materiais/P1", "em_dia")


def test_pranchas_da_subpasta_pelo_conteudo_da_folha(qtbot):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo.emissao import Folha
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    ed = Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo")])
    tipo = ed.pavimentos[1]
    ed.folhas += [Folha("Vigas do tipo", "Armação de vigas", pavimento_id=tipo.id),
                  Folha("Protendidas do tipo", "Armação de vigas protendidas", pavimento_id=tipo.id),
                  Folha("Lajes do tipo", "Armação de lajes", pavimento_id=tipo.id),
                  Folha("Fôrma do tipo", "Formas", pavimento_id=tipo.id),
                  Folha("Vigas do térreo", "Armação de vigas", pavimento_id=ed.pavimentos[0].id)]
    j.definir_projeto(Projeto(obra=Obra("Obra A"), edificios=[ed]))
    titulos = {k: [p.titulo for p in j._extras_da_pasta(("grupo", ed.id, tipo.id, k)).get("Pranchas", [])]
               for k in ("vigas", "lajes", "plantas", "listagens")}
    assert titulos == {"vigas": ["Vigas do tipo", "Protendidas do tipo"], "lajes": ["Lajes do tipo"],
                       "plantas": ["Fôrma do tipo"], "listagens": []}


def test_duplo_clique_abre_a_grelha_e_os_quantitativos(qtbot, monkeypatch):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    ed = Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo")])
    j.definir_projeto(Projeto(obra=Obra("Obra A"), edificios=[ed]))
    pedidos = []
    monkeypatch.setattr(j, "abrir_visualizador_esforcos", lambda *a, **k: pedidos.append((a, k)))
    monkeypatch.setattr(j, "mostrar_relatorios", lambda pagina="inicio": pedidos.append(pagina))
    tipo = ed.pavimentos[1]
    j.abrir_editor(_secoes(("grupo", ed.id, tipo.id, "grelha"), j._rotulos)["Grelha"][2].alvo)
    j.abrir_editor(_secoes(("grupo", ed.id, tipo.id, "listagens"), j._rotulos)["Quantitativos"][0].alvo)
    assert pedidos == [((tipo.id, "D", "ELS"), {}), f"materiais/{tipo.id}"]
    assert j.barra_topo.pavimento.currentData() == tipo.id


def test_produto_que_nao_e_a_planta_esconde_a_planta_viva(qtbot):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    ed = Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo")])
    j.definir_projeto(Projeto(obra=Obra("Obra A"), edificios=[ed]))
    tipo = ed.pavimentos[1]
    assert j.selecionar_na_arvore(("pavimento", ed.id, tipo.id))
    vista = j.vista_principal
    assert vista.planta is not None and not vista.planta.isHidden()
    vista.mostrar(_secoes(("grupo", ed.id, tipo.id, "grelha"), j._rotulos)["Grelha"][1].alvo)
    assert vista.planta.isHidden() and not vista.corpo.isHidden()
    vista.mostrar(_secoes(("pavimento", ed.id, tipo.id), j._rotulos)["Modelo estrutural"][0].alvo)
    assert not vista.planta.isHidden() and vista.corpo.isHidden()          # volta sem recarregar


def test_previa_dos_quantitativos_sem_aviso_de_vista_3d(qtbot):
    from estructo_ui.navegador import RELATORIOS, Alvo, VistaPrincipal
    vista = VistaPrincipal()
    qtbot.addWidget(vista)
    vista.mostrar(Alvo("Quantitativos do pavimento", "Edifício › P1", RELATORIOS, 7, "quantitativos",
                       pagina="materiais/p1"))
    assert vista.aviso.isHidden()
