"""Pedido do Eng. Rodrigo (22/11/2026): no editor de armaduras, ver a grelha do pavimento e os esforços em planta, por
barra da grelha ou por metro de seção, com as envoltórias de máximos e mínimos.

Oráculos: por metro = valor da barra / largura tributária dela (a mesma conta de `lajes.esforcos`, feita aqui à mão);
envoltória de máximos ≥ cada combinação da finalidade e igual à maior delas, estação a estação."""
from __future__ import annotations

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import visualizador_grelha as vg
from estructo.desenho import documento as dc
from estructo.vigas import processamento as vp

from test_fatia_laje_continuidade import caso_duas


@pytest.fixture(scope="module")
def grelha():
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    return proj, ed, ter, vp.resolver_grelha(proj, ed, ter.id)


def test_por_metro_divide_pela_largura_tributaria(grelha):
    _proj, _ed, ter, proc = grelha
    snap, c = proc.snapshot, proc.combinacoes[0]
    por_barra = vg.cena(snap, proc.resultados, c, "M")
    por_metro = vg.cena(snap, proc.resultados, c, "M", por_metro=True)
    laje = next(b for b in snap.barras if b.tipo == "grelha_laje" and b.largura_tributaria)
    viga = next(b for b in snap.barras if b.tipo == "grelha_viga")
    for pb, pm in zip(por_barra.diagramas[laje.id].pontos, por_metro.diagramas[laje.id].pontos):
        assert pm.valor == pytest.approx(pb.valor / laje.largura_tributaria)
    assert [p.valor for p in por_barra.diagramas[viga.id].pontos] == \
        [p.valor for p in por_metro.diagramas[viga.id].pontos]          # viga não muda
    # w não se divide
    w1 = vg.cena(snap, proc.resultados, c, "w").diagramas[laje.id].pontos
    w2 = vg.cena(snap, proc.resultados, c, "w", por_metro=True).diagramas[laje.id].pontos
    assert [p.valor for p in w1] == [p.valor for p in w2]


def test_envoltoria_de_maximos_e_minimos(grelha):
    _proj, _ed, _ter, proc = grelha
    envs = vg.envoltorias(proc.combinacoes)
    elu = [c for c in proc.combinacoes if c.finalidade == "ELU"]
    emax = next(e for e in envs if e.nome == "Envoltória ELU: máximos")
    emin = next(e for e in envs if e.nome == "Envoltória ELU: mínimos")
    assert len(emax.combinacoes) == len(elu) >= 1
    snap = proc.snapshot
    b = next(x for x in snap.barras if x.tipo == "grelha_viga")
    for est in cm.estacoes(snap, b.id, 4):
        vals = [-cm.esforcos_combinados(snap, proc.resultados, c, est)[4] for c in elu]   # caminho independente
        assert vg._valores(snap, proc.resultados, emax, est, "M") == pytest.approx(max(vals))
        assert vg._valores(snap, proc.resultados, emin, est, "M") == pytest.approx(min(vals))
    sc = vg.cena(snap, proc.resultados, emax, "M")
    assert sc.combinacao == emax.nome and sc.maximo >= sc.minimo


def test_botao_grelha_no_editor_de_armaduras(qtbot, grelha):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto, elementos_da_grelha
    proj, ed, ter, _proc = grelha
    laje = ter.lajes[0]
    doc = dc.DocumentoDesenho(tipo="armadura_laje", nome="Térreo - Armadura positiva")
    doc.aplicacao = {"tipo": "laje", "lajes": [laje.id]}
    assert elementos_da_grelha(doc) == [laje.id]
    j = JanelaDocumentoProjeto(doc, projeto=proj, edificio=ed)
    qtbot.addWidget(j)
    assert j.botao_grelha.text() == "Grelha e esforços" and not j.botao_grelha.isHidden()
    v = j.abrir_grelha()
    assert v is not None and v.pavimento.currentData() == ter.id and v.area.selecionado == laje.id
    assert v.parent() is j                                  # janela filha: usável com o editor (modal) aberto
    v.unidade_laje.setCurrentIndex(1)
    assert v.por_metro and v.area.por_metro
    i = v.combinacao.findText("Envoltória ELU: máximos")
    assert i >= 0
    v.combinacao.setCurrentIndex(i)
    assert v.area.cena.combinacao == "Envoltória ELU: máximos"
    v.close()
    # detalhe de fundação: sem o botão
    sap = dc.DocumentoDesenho(tipo="armadura_fundacao", nome="S1")
    sap.aplicacao = {"tipo": "sapata"}
    j2 = JanelaDocumentoProjeto(sap, projeto=proj, edificio=ed)
    qtbot.addWidget(j2)
    assert j2.botao_grelha.isHidden()


def test_faixas_e_memoria_no_visualizador(qtbot, grelha):
    from estructo_ui.janelas.visualizador_grelha import VisualizadorGrelha
    proj, ed, ter, _proc = grelha
    v = VisualizadorGrelha(proj, ed, ter.id)
    qtbot.addWidget(v)
    laje = ter.lajes[0]
    v.escolher(laje.id)
    assert v.area.faixas == [] and v.memoria.toPlainText() == ""     # nada processado sem pedir
    v.faixas.setCurrentIndex(v.faixas.findData("x"))
    assert {r.zona for r in v.area.faixas} == {"máximo", "demais"} and {r.chave for r in v.area.faixas} == {"x"}
    v.faixas.setCurrentIndex(v.faixas.findData("neg"))
    assert {r.zona for r in v.area.faixas} == {"negativo"}
    assert "Md = " in v.memoria.toPlainText() and "D-444" in v.memoria.toPlainText()
    v.escolher(next(x for x in ter.vigas).id)                       # viga: sem faixas
    assert v.area.faixas == []
    v.close()
