"""PRE.10b2: o γz e os esforços de cada etapa de montagem na janela de estabilidade e no visualizador de esforços."""
import pytest
from PySide6.QtCore import QSettings

from estructo.analitico import estabilidade as es
from estructo.analitico import estabilidade_guardada as eg
from estructo.aplicacoes import etapas_no_calculo as ec
from estructo_ui.janelas import em_segundo_plano
from estructo_ui.janelas import estabilidade_global as jg
from estructo_ui.janelas import visualizador_esforcos as jv
from tests.test_etapas_no_calculo_pre10 import VIGA, _etapa, _pilar, _resolver

ETAPAS = (_etapa({"A": 3, "B": 2}, {"A": 1, "B": 0}, nome="Etapa 1", vento=0.3, desaprumo=True),
          _etapa({"A": 3, "B": 3}, {"A": 2, "B": 2}, nome="Etapa 2"),
          _etapa({"A": 5, "B": 5}, {"A": 3, "B": 3}, nome="Etapa 3", desaprumo=True))


def _vento(_p, e):
    e.vento.v0 = 30.0


@pytest.fixture(scope="module")
def modelo():
    return _resolver(*ETAPAS, antes=_vento)


@pytest.fixture(scope="module")
def relatorios(modelo):
    p, e, _r = modelo
    return es.do_edificio(p, e), eg.das_etapas(p, e)


# --- estabilidade --------------------------------------------------------------------------------------------------------------------------
def test_gama_z_de_cada_etapa_e_o_do_dimensionamento(modelo, relatorios):
    _p, _e, r = modelo
    _acabada, etapas = relatorios
    assert [x.nome for x in etapas] == ["Etapa 1", "Etapa 2", "Etapa 3"]
    for x, calculada in zip(etapas, r.etapas):
        if calculada.gama_z:
            assert x.relatorio.maior_gama_z[1] == pytest.approx(max(g for _c, g in calculada.gama_z), rel=1e-6)
        else:
            assert x.relatorio is None and "sem vento nem desaprumo" in x.motivo
    assert etapas[0].relatorio.casos and not etapas[2].relatorio.casos          # a 3 só tem desaprumo


def test_relatorios_das_etapas_ficam_guardados(modelo, monkeypatch):
    p, e, _r = modelo
    monkeypatch.setattr(eg, "_ETAPAS", {})
    primeira = eg.das_etapas(p, e)
    monkeypatch.setattr(ec, "portico_da_etapa", lambda *_a, **_k: pytest.fail("refez o pórtico"))
    assert eg.das_etapas(p, e) is primeira


def test_etapa_que_nao_monta_nao_esconde_as_outras(modelo, relatorios, monkeypatch):
    p, e, _r = modelo
    certo = ec.portico_da_etapa

    def portico(x, **k):
        if x.etapa.nome == "Etapa 1":
            raise RuntimeError("a viga gira")
        return certo(x, **k)
    monkeypatch.setattr(ec, "portico_da_etapa", portico)
    monkeypatch.setattr(eg, "_ETAPAS", {})
    um, _dois, tres = eg.das_etapas(p, e)
    assert um.relatorio is None and "a viga gira" in um.motivo and tres.relatorio is not None


def test_janela_troca_de_etapa(qtbot, relatorios):
    acabada, etapas = relatorios
    j = jg.JanelaEstabilidadeGlobal(acabada, "C", etapas=etapas)
    qtbot.addWidget(j)
    j.show()
    quadro = j.situacoes
    assert [quadro.topLevelItem(i).text(0) for i in range(quadro.topLevelItemCount())] == ["Estrutura acabada", "Etapa 1", "Etapa 2", "Etapa 3"]
    assert quadro.topLevelItem(1).text(1) == jg._num(etapas[0].relatorio.maior_gama_z[1])
    assert "sem vento nem desaprumo" in quadro.topLevelItem(2).text(5)
    assert j.relatorio is acabada
    quadro.setCurrentItem(quadro.topLevelItem(1))
    assert j.relatorio is etapas[0].relatorio
    assert j.casos.topLevelItemCount() == len(etapas[0].relatorio.casos) and j.casos.topLevelItem(0).text(6) == jg._num(etapas[0].relatorio.casos[0].gama_z)
    assert j.polar.pontos == es.pontos_polares([(c.angulo, c.gama_z, c.caso) for c in etapas[0].relatorio.casos if c.chor > 0.0])
    assert j.texto_explicacao()[0].startswith("FAVt da ")
    quadro.setCurrentItem(quadro.topLevelItem(2))                               # sem relatório: as tabelas ficam vazias e o motivo aparece
    assert j.casos.topLevelItemCount() == j.combinacoes.topLevelItemCount() == 0 and not j.texto_explicacao()
    assert "sem vento nem desaprumo" in j.resumo.text().lower()
    quadro.setCurrentItem(quadro.topLevelItem(3))                               # só o desaprumo: as tabelas são das combinações com vento
    assert etapas[2].relatorio.maior_gama_z[0] in j.resumo.text() and "fora das tabelas" in j.resumo.text()
    quadro.setCurrentItem(quadro.topLevelItem(0))
    assert j.relatorio is acabada and j.combinacoes.topLevelItemCount() == len(acabada.combinacoes)


def test_janela_sem_etapas_fica_como_era(qtbot, relatorios):
    j = jg.JanelaEstabilidadeGlobal(relatorios[0], "C")
    qtbot.addWidget(j)
    j.show()
    assert not j.quadro_situacoes.isVisible()


def test_abrir_calcula_as_etapas(qtbot, modelo, monkeypatch):
    p, e, _r = modelo
    monkeypatch.setattr(em_segundo_plano, "executar", lambda funcao, _texto, _pai=None: funcao())
    j = jg.abrir(p, e)
    qtbot.addWidget(j)
    assert j.situacoes.topLevelItemCount() == 4


# --- visualizador ----------------------------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot, modelo, tmp_path):
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))
    p, e, _r = modelo
    j = jv.VisualizadorEsforcos(p, e, "", "Fx", em_segundo_plano=False)
    qtbot.addWidget(j)
    return j


def _escolher(j, nome):
    i = next(i for i in range(j.modelo.count()) if nome in j.modelo.itemText(i))
    j.modelo.setCurrentIndex(i)


def test_visualizador_mostra_o_portico_da_etapa(janela, modelo):
    """Etapa 1: P3 só com 8 m e meio vão da V2 em dois pisos. N na base = 4·8 + 2·VIGA/2, com os ids do modelo e só com as peças de pé."""
    _p, e, _r = modelo
    j = janela
    _escolher(j, "Etapa 1")
    snap, resultados, combs, _av = j.dados
    p3 = _pilar(e, "P3")
    barras = [b for b in snap.barras if b.origem[0].elemento_id == p3.id]
    assert barras and max(snap.no(b.no_j).z for b in barras) == pytest.approx(8.0)
    base = next(v for v in snap.vinculos if v.origem and v.origem[0].elemento_id == p3.id)
    assert resultados["PP"].reacoes[base.no][2] == pytest.approx(4.0 * 8 + 2 * VIGA / 2, rel=2e-3)
    assert combs and {b.origem[0].elemento_id for b in snap.barras} <= {x.id for x in (*e.pilares, *(v for pav in e.pavimentos for v in pav.vigas))}
    assert not j.acao_recalques.isEnabled() and not j.acao_tensoes_solo.isEnabled()
    j.acao_solido.setChecked(True)
    j.vista._concluir_recorte()
    r = j.vista.renderer
    r.atualizar()

    def topos(elemento):
        return sorted({round(p.z1, 2) for p in r.lote_transparente.prismas.values() if p.elemento_id == elemento})
    assert topos(p3.id)[-1] <= 8.0 + 1e-6 and topos(_pilar(e, "P1").id)[-1] == pytest.approx(12.0)
    _escolher(j, "Pórtico espacial")
    r.atualizar()
    assert topos(p3.id)[-1] == pytest.approx(20.0)
    assert j.vista.renderer.filtro_transparente is None and max(n.z for n in j.dados[0].nos) == pytest.approx(20.0)


def test_pisos_do_visualizador_contam_as_repeticoes(janela):
    """O Tipo de 4,00 a 16,00 m aparece uma vez por repetição: sem isso, o último piso repetido mostrava só o primeiro andar."""
    j = janela
    assert [(j.piso_final.itemText(i), j.piso_final.itemData(i)) for i in range(j.piso_final.count())] == [
        ("Fundação", 0.0), ("Tipo 1", 4.0), ("Tipo 2", 8.0), ("Tipo 3", 12.0), ("Tipo 4", 16.0), ("Cobertura", 20.0)]
    j.piso_final.setCurrentIndex(4)
    snap = j.dados[0]
    assert max(snap.no(b.no_j).z for b in snap.barras if b.id in j._barras_visiveis()) == pytest.approx(16.0)


def _topo(j):
    return max(n.z for n in j.dados[0].nos)


def test_etapa_editada_ou_apagada_com_o_visualizador_aberto(qtbot):
    """A etapa escolhida de novo depois de mudar é calculada outra vez; a apagada devolve a lista ao modelo que está na tela."""
    p, e, _r = _resolver(_etapa({"A": 3, "B": 3}, {"A": 1, "B": 1}), antes=_vento)
    j = jv.VisualizadorEsforcos(p, e, "", "Fx", em_segundo_plano=False)
    qtbot.addWidget(j)
    _escolher(j, "Etapa 1")
    assert _topo(j) == pytest.approx(12.0)
    antes = j.dados
    _escolher(j, "Pórtico espacial")
    _escolher(j, "Etapa 1")
    assert j.dados is antes                                                     # nada mudou: não calcula de novo
    _escolher(j, "Pórtico espacial")
    e.pre_moldado.etapas[0].montada = {"A": 1, "B": 1}
    _escolher(j, "Etapa 1")
    assert _topo(j) == pytest.approx(4.0)
    _escolher(j, "Pórtico espacial")
    e.pre_moldado.etapas.clear()
    _escolher(j, "Etapa 1")
    assert j.modelo.currentText() == "Pórtico espacial" and _topo(j) == pytest.approx(20.0) and "não existe mais" in j.titulo_dados.text()


def test_piso_final_na_primeira_repeticao_com_barra_metalica(janela, monkeypatch):
    j = janela
    monkeypatch.setattr(j.edificio, "pavimentos", j.edificio.pavimentos[:2])    # o Tipo, repetido, no topo
    monkeypatch.setattr(j.edificio, "barras_metalicas", [object()])
    j.piso_final.blockSignals(True)
    j.piso_final.setCurrentIndex(1)
    snap = j.dados[0]
    assert max(snap.no(b.no_j).z for b in snap.barras if b.id in j._barras_visiveis()) == pytest.approx(4.0)


def test_visualizador_etapa_que_nao_monta_volta_ao_modelo_anterior(janela, monkeypatch):
    def falha(*_a, **_k):
        raise RuntimeError("a viga gira")
    monkeypatch.setattr(ec, "portico_da_etapa", falha)
    antes = janela.modelo.currentIndex()
    _escolher(janela, "Etapa 1")
    assert janela.modelo.currentIndex() == antes and "a viga gira" in janela.titulo_dados.text()
