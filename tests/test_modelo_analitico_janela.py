"""K.5: janela do modelo analítico (pedido de 11/11/2026 23h36/23h38: ver a grelha do pavimento como no TQS, com
controles de visualização). Qt offscreen; o dado é testado em test_vista_analitica.py."""
from pathlib import Path

import pytest

from estructo.modelo import arquivo
from estructo_ui.vista3d.analitico import CAMADAS, JanelaModeloAnalitico, OpcoesVista, atores

EXEMPLO = Path(__file__).resolve().parent.parent / "exemplos" / "Edificio-exemplo-3D.estr"


def _janela(qtbot, pav_nome=None):
    proj = arquivo.abrir(EXEMPLO)
    ed = proj.edificios[0]
    pav = next((p.id for p in ed.pavimentos if p.nome == pav_nome), None)
    j = JanelaModeloAnalitico(proj, ed, pav)
    qtbot.addWidget(j)
    return proj, ed, j


def test_abre_na_grelha_da_planta_com_solido_desligado(qtbot):
    proj, ed, j = _janela(qtbot, "Tipo")
    assert j.modelo.currentText() == "Grelha • Tipo"
    assert j.snapshot.estrategia == "IV_grelha"
    # sólido físico desligado: todos os elementos fora do desenho
    assert j.vista.renderer.escondidos == frozenset(j.vista.cena.por_elemento)
    assert "Barras: " + str(len(j.snapshot.barras)) in j.objetos.text()
    assert {"laje", "viga", "apoios"} <= set(j.vista._atores_analiticos)
    assert j.caso.currentText() == "PP" and j.vista.cena_analitica.setas
    assert j.diagnosticos.count() == len(j.snapshot.diagnosticos)


def test_camadas_tamanho_texto_e_caso(qtbot):
    _p, _e, j = _janela(qtbot, "Tipo")
    j.camadas["laje"].setChecked(False)
    assert "laje" not in j.vista._atores_analiticos
    j.camadas["eixos"].setChecked(True)
    assert len(j.vista._atores_analiticos["eixos"]) == 3        # x, y e z
    j.escala.setValue(200)
    assert j.vista.opcoes.escala == 2.0
    j.texto.setValue(18)
    assert j.vista._rotulo.GetTextProperty().GetFontSize() == 18
    assert "não comparada com o TQS" in j.vista._rotulo.GetInput()
    j.caso.setCurrentIndex(j.caso.findData(None))
    assert not j.vista.cena_analitica.setas and "cargas" not in j.vista._atores_analiticos


def test_solido_transparente_e_normal(qtbot):
    _p, _e, j = _janela(qtbot)
    todos = frozenset(j.vista.cena.por_elemento)
    j.solido.setCurrentIndex(j.solido.findData("transparente"))
    assert j.vista.renderer.transparentes == todos and j.vista.renderer.escondidos == frozenset()
    j.transparencia.setValue(70)
    assert j.vista.cena.opacidade_solido == pytest.approx(0.30)
    j.solido.setCurrentIndex(j.solido.findData("normal"))
    assert j.vista.renderer.transparentes == frozenset()


def test_rotacao_livre_fundo_e_portico(qtbot):
    _p, _e, j = _janela(qtbot)
    assert j.modelo.currentText() == "Pórtico espacial"
    assert "pilar" in j.vista._atores_analiticos
    j.rotacao_livre.setChecked(True)
    assert j.vista.rotacao_livre is True
    j.fundo_escuro.setChecked(False)
    assert j.vista.renderer.escuro is False


def test_ocultar_elemento_pela_barra_e_mostrar_todos(qtbot):
    _p, ed, j = _janela(qtbot, "Tipo")
    viga = next(t for t in j.vista.cena_analitica.tracos if t.tipo == "viga")
    j._barra_clicada(viga.elemento_id, viga.barra_id)
    nome = next(v.nome for p in ed.pavimentos for v in p.vigas if v.id == viga.elemento_id)
    assert nome in j.rotulo_selecao.text()
    antes = j.vista._atores_analiticos["viga"][0].GetMapper().GetInput().GetNumberOfCells()
    j.ocultar_selecionado()
    depois = j.vista._atores_analiticos["viga"][0].GetMapper().GetInput().GetNumberOfCells()
    n_viga = sum(1 for t in j.vista.cena_analitica.tracos if t.tipo == "viga" and t.elemento_id == viga.elemento_id)
    assert depois == antes - n_viga
    j.mostrar_todos()
    assert j.vista._atores_analiticos["viga"][0].GetMapper().GetInput().GetNumberOfCells() == antes


def test_modelo_velho_depois_de_mudar_e_atualizar(qtbot):
    _p, _e, j = _janela(qtbot, "Tipo")
    assert j.velho.isHidden()
    j.vista.carregar(j.edificio, None, enquadrar=False)          # a janela principal remonta depois de um comando
    assert not j.velho.isHidden()
    j.atualizar_modelo()
    assert j.velho.isHidden() and j.snapshot is not None


def test_atores_por_camada_sem_janela():
    """Sem Qt: cada camada ligada vira atores; desligada, não aparece."""
    from estructo.analitico import vista as va
    proj = arquivo.abrir(EXEMPLO)
    ed = proj.edificios[0]
    s = va.gerar_modelo(proj, ed, "")
    cena = va.montar([s], caso="PP")
    tudo = atores(cena, OpcoesVista(camadas=set(CAMADAS)))
    assert {"pilar", "viga", "rigido", "nos", "apoios", "eixos", "cargas"} <= set(tudo)
    assert atores(cena, OpcoesVista(camadas={"viga"})).keys() == {"viga"}


def test_comando_da_janela_principal_abre_a_vista(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    proj = arquivo.abrir(EXEMPLO)
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(proj)
    jp.registro.executar("analise.modelo_analitico")
    janela = next(j for j in jp.janelas_3d if isinstance(j, JanelaModeloAnalitico))
    qtbot.addWidget(janela)
    assert janela.snapshot is not None
    janela.close()
    assert janela not in jp.janelas_3d


def test_ocultar_elemento_tira_tambem_eixos_e_setas(qtbot):
    _p, _e, j = _janela(qtbot)            # pórtico, caso PP
    j.camadas["eixos"].setChecked(True)
    pilar = next(t for t in j.vista.cena_analitica.tracos if t.tipo == "pilar")
    barras = {t.barra_id for t in j.vista.cena_analitica.tracos if t.elemento_id == pilar.elemento_id}

    def n(camada, i=0):
        return j.vista._atores_analiticos[camada][i].GetMapper().GetInput().GetNumberOfCells()
    eixos, setas = n("eixos"), n("cargas")
    j._barra_clicada(pilar.elemento_id, pilar.barra_id)
    j.ocultar_selecionado()
    tri = sum(1 for t in j.vista.cena_analitica.triedros if t.barra_id in barras)
    se = sum(1 for s in j.vista.cena_analitica.setas if s.barra_id in barras)
    assert tri and se
    assert n("eixos") == eixos - tri and n("cargas") == setas - se


def test_portico_abre_com_volumetria_cinza_transparente(qtbot):
    """K.5c (pedido de 12/11/2026 00h07): no pórtico o sólido vem transparente por padrão, 85 % (opacidade 0,15), numa
    cor só, cinza escuro; na grelha continua desligado."""
    from estructo_ui.vista3d.analitico import COR_VOLUMETRIA
    _p, _e, j = _janela(qtbot)
    assert j.solido.currentData() == "transparente" and j.transparencia.value() == 85
    assert j.vista.cena.opacidade_solido == pytest.approx(0.15)
    todos = frozenset(j.vista.cena.por_elemento)
    assert j.vista.renderer.transparentes == todos
    assert j.vista.renderer.cor_transparente == COR_VOLUMETRIA and max(COR_VOLUMETRIA) < 0.35
    j.modelo.setCurrentIndex(j.modelo.findText("Grelha • Tipo"))
    assert j.solido.currentData() == "desligado" and j.vista.renderer.escondidos == todos


def test_nomes_dos_elementos_nas_barras(qtbot):
    """K.5c (pedido de 12/11/2026 00h08): pilares e vigas com nome por padrão (no pórtico, um por lance); lajes ligam no controle; o tamanho segue
    o do texto; elemento oculto perde o nome."""
    _p, ed, j = _janela(qtbot, "Tipo")
    a = j.vista._atores_analiticos
    assert "nomes_viga" in a and "nomes_laje" not in a      # na grelha o pilar não é barra: sem nome de pilar
    assert "nomes_pilar" not in a
    n_vigas = sum(1 for p in ed.pavimentos if p.nome == "Tipo" for v in p.vigas)
    assert a["nomes_viga"][0].n_rotulos == n_vigas
    j.nomes["laje"].setChecked(True)
    assert "nomes_laje" in j.vista._atores_analiticos
    j.texto.setValue(20)
    hier = j.vista._atores_analiticos["nomes_viga"][0].GetMapper().GetInputAlgorithm()
    assert hier.GetTextProperty().GetFontSize() == 20
    viga = next(t for t in j.vista.cena_analitica.tracos if t.tipo == "viga")
    j._barra_clicada(viga.elemento_id, viga.barra_id)
    j.ocultar_selecionado()
    assert j.vista._atores_analiticos["nomes_viga"][0].n_rotulos == n_vigas - 1
    j.nomes["viga"].setChecked(False)
    assert "nomes_viga" not in j.vista._atores_analiticos


def test_nomes_dos_pilares_no_portico(qtbot):
    """No pórtico, o pilar ganha um nome por lance: tantos rótulos quanto lances desenhados (barras verticais agrupadas
    pela cota de baixo, oráculo pela contagem de grupos distintos dos traços)."""
    _p, _e, j = _janela(qtbot)
    grupos = {(t.elemento_id, round(min(t.a[2], t.b[2]), 3)) for t in j.vista.cena_analitica.tracos if t.tipo == "pilar"}
    assert j.vista._atores_analiticos["nomes_pilar"][0].n_rotulos == len(grupos) > 0
