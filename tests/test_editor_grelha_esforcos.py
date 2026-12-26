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

# D-1396: oráculos escritos com o %M1/%M2 antigo (0,90/0,05)
pytestmark = pytest.mark.usefixtures("faixas_d444", "plastificado_antes_d2239")   # D-2239: ponta antiga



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


def test_memoria_no_visualizador(qtbot, grelha):
    from estructo_ui.janelas.visualizador_grelha import VisualizadorGrelha
    proj, ed, ter, _proc = grelha
    v = VisualizadorGrelha(proj, ed, ter.id)
    qtbot.addWidget(v)
    v.escolher(ter.lajes[0].id)
    assert v.memoria.toPlainText() == ""                            # nada processado sem pedir
    v.abas.setCurrentWidget(v.memoria)
    assert "Md = " in v.memoria.toPlainText() and "D-444" in v.memoria.toPlainText()
    v.close()


def test_faixas_sobre_a_planta_e_propriedades(qtbot, grelha):
    """Pedido de 22/11: faixas sobre a planta do pavimento, M+/M− e →/↑ como o TQS, propriedades no botão direito."""
    from estructo.lajes import planta_faixas as pf
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    proj, ed, ter, proc = grelha
    doc = dc.DocumentoDesenho(tipo="armadura_laje", nome="Térreo - Armadura positiva")
    doc.aplicacao = {"tipo": "laje", "lajes": [ter.lajes[0].id]}
    j = JanelaDocumentoProjeto(doc, projeto=proj, edificio=ed)
    qtbot.addWidget(j)
    assert not j.botao_faixas.isHidden()
    f = j.abrir_faixas()
    assert f is not None and f.parent() is j and f.pavimento.currentData() == ter.id
    c = f.area.cena
    assert len(c.vigas) >= 5 and c.pilares and {n for n, _c, _i in c.lajes} == {"L1", "L2"}
    assert c.faixas and all(not r.negativo and r.direcao == "x" for r in c.faixas)
    assert {r.lajes[0] for r in c.faixas} == {"L1", "L2"}           # as duas lajes na mesma planta
    f.escolher(pf.NEGATIVOS, "x")
    negs = f.area.cena.faixas
    cont = [r for r in negs if len(r.lajes) == 2]
    assert len(cont) == 1 and cont[0].lajes == ("L1", "L2") and len(cont[0].cotas) == 2   # uma vez, nas duas lajes
    d = f.propriedades(cont[0])
    assert d.tabela.rowCount() == len(d.resistentes) > 0
    f.close()
    sap = dc.DocumentoDesenho(tipo="armadura_fundacao", nome="S1")
    sap.aplicacao = {"tipo": "sapata"}
    j2 = JanelaDocumentoProjeto(sap, projeto=proj, edificio=ed)
    qtbot.addWidget(j2)
    assert j2.botao_faixas.isHidden()


def test_ferramentas_de_edicao_na_janela_e_arquivo(qtbot, tmp_path):
    """Explodir, juntar, cortar e grip pela janela (histórico próprio sem a janela principal; Ctrl+Z desfaz) e as
    faixas editadas gravadas no arquivo do projeto."""
    from estructo.lajes import planta_faixas as pf
    from estructo.modelo import arquivo
    from estructo_ui.janelas.faixas_lajes import JanelaFaixas
    from test_fatia_laje_continuidade import caso_duas
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    f = JanelaFaixas(proj, ed, ter.id)
    qtbot.addWidget(f)
    laje = ter.lajes[0]
    r = next(x for x in f.area.cena.faixas if x.laje_id == laje.id)
    f.area.selecionadas = [r]
    f._botoes()
    assert f.botoes_edicao["explodirFaixa"].isEnabled() and not f.botoes_edicao["juntarFaixas"].isEnabled()
    assert f.explodir()
    partes = [x for x in f.area.cena.faixas if x.laje_id == laje.id]
    assert len(partes) == len(r.alinhamentos) and laje.faixas_editadas
    f.area.selecionadas = partes[:3]
    assert f.juntar()
    assert len([x for x in f.area.cena.faixas if x.laje_id == laje.id]) == len(partes) - 2
    um = next(x for x in f.area.cena.faixas if x.laje_id == laje.id)
    (a0, a1), _t = um.intervalos
    assert f.esticar(um, "a0", a0 + 0.30)
    assert any(x.intervalos[0][0] == pytest.approx(a0 + 0.30) for x in f.area.cena.faixas if x.laje_id == laje.id)
    caminho = arquivo.salvar(proj, tmp_path / "faixas.estructo")
    lido = arquivo.abrir(caminho)
    laje_lida = next(la for p in lido.edificios[0].pavimentos for la in p.lajes if la.id == laje.id)
    assert laje_lida.faixas_editadas == laje.faixas_editadas
    f.desfazer()
    f.desfazer()
    f.desfazer()
    assert laje.faixas_editadas == []
    f.escolher(pf.NEGATIVOS, "x")
    neg = next(x for x in f.area.cena.faixas if len(x.lajes) == 2)
    (n0, n1), _t = neg.intervalos
    assert f.esticar(neg, "a1", n1 + 0.40)                            # grip: negativo mais comprido
    neg2 = next(x for x in f.area.cena.faixas if len(x.lajes) == 2)
    assert neg2.intervalos[0] == pytest.approx((n0, n1 + 0.40)) and neg2.cotas[-1][1] > neg.cotas[-1][1]
    f.close()


def test_botao_usar_nas_propriedades_da_faixa(qtbot):
    """«Usar» na tabela de esforços resistentes troca a armadura da faixa (comando de domínio, Ctrl+Z desfaz); linha
    que não atende mostra o motivo e não muda nada."""
    from estructo_ui.janelas.faixas_lajes import JanelaFaixas
    from test_fatia_laje_continuidade import caso_duas
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    f = JanelaFaixas(proj, ed, ter.id)
    qtbot.addWidget(f)
    laje = ter.lajes[0]
    r = next(x for x in f.area.cena.faixas if x.laje_id == laje.id)
    d = f.propriedades(r)
    assert d.findChild(type(d.botao_usar), "usarArmadura") is d.botao_usar
    ruim = next(i for i, (b, s, a, _m) in enumerate(d.resistentes) if a < r.as_ - 1e-6)
    d.tabela.selectRow(ruim)
    d.botao_usar.click()
    assert "não cobre" in d.aviso.text() or "máximo" in d.aviso.text()
    assert laje.faixas_editadas == []
    boa = next(i for i, (b, s, a, _m) in enumerate(d.resistentes)
               if a >= r.as_ and s <= r.s_max and b <= r.h * 1000 / 8 and (b, s) != (r.bitola, r.espacamento))
    b, s, _a, _m = d.resistentes[boa]
    d.tabela.selectRow(boa)
    d.botao_usar.click()
    nova = next(x for x in f.area.cena.faixas if x.laje_id == laje.id)
    assert nova.armadura_fixa and nova.bitola == b and nova.espacamento == pytest.approx(s)
    assert f.dialogo is not d and f.dialogo.faixa is nova                 # reabre com a faixa nova
    f.desfazer()
    assert laje.faixas_editadas == []
    f.dialogo.close()
    f.close()


def test_cor_das_faixas_editada_azul_e_processamento_verde(qtbot):
    """Pedido de 22/11/2026: faixas geradas no processamento em verde; editadas em azul desde 06/12/2026 (padronizado
    com a RPU editada das lajes protendidas; antes magenta)."""
    from estructo_ui.janelas.faixas_lajes import AZUL, VERDE, JanelaFaixas, cor_da_faixa
    from test_fatia_laje_continuidade import caso_duas
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    f = JanelaFaixas(proj, ed, ter.id)
    qtbot.addWidget(f)
    assert f.area.cena.faixas and all(cor_da_faixa(r) == VERDE for r in f.area.cena.faixas)
    laje = ter.lajes[0]
    r = next(x for x in f.area.cena.faixas if x.laje_id == laje.id)
    f.area.selecionadas = [r]
    assert f.explodir()
    editadas = [x for x in f.area.cena.faixas if x.editada]
    assert editadas and all(cor_da_faixa(x) == AZUL for x in editadas)
    assert all(cor_da_faixa(x) == VERDE for x in f.area.cena.faixas if not x.editada)
    f.close()
