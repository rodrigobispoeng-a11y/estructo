"""PRE.9b: a janela das etapas de montagem. Oráculos: contagem à mão no edifício do `test_etapas_montagem_pre9` (pisos 0 a 5)."""
import pytest

from estructo.modelo import comandos as cm
from estructo.modelo import etapas_montagem as em
from tests.test_etapas_montagem_pre9 import _etapa, predio


def _tabela(etapas, r="A"):
    return [(e.montada_ate(r), e.solidarizada_ate(r)) for e in etapas]


def test_mudar_um_piso_leva_as_outras_etapas():
    """De (2;0), (4;2), (5;4): a 2ª montada até o 1 baixa a dela e a da 1ª; a 1ª solidarizada até o 3 sobe tudo que ficou abaixo."""
    _p, e = predio()
    etapas = em.sugerir(e)[1]
    em.mudar_piso(etapas, 1, "A", 1)
    assert _tabela(etapas) == [(1, 0), (1, 1), (5, 4)]
    em.mudar_piso(etapas, 0, "A", 3, solidarizada=True)
    assert _tabela(etapas) == [(3, 3), (3, 3), (5, 4)]
    e.pre_moldado.etapas = etapas
    assert em.validar(e) == []


def test_nova_etapa_segue_da_ultima():
    _p, e = predio()
    um = em.nova_etapa(e, [])
    dois = em.nova_etapa(e, [um])
    assert _tabela([um, dois, em.nova_etapa(e, [um, dois])]) == [(2, 0), (4, 2), (5, 4)] and dois.nome == "Etapa 2" and dois.id != um.id


def test_atribuir_regiao_num_desfazer_so():
    p, e = predio(("A", "B"))
    h, vigas = cm.Historico(p), e.pavimentos[1].vigas
    dif = em.atribuir_regiao(e, [vigas[0].id, vigas[1].id, e.pilares[0].id], "B")            # a V2 já é da B
    assert len(dif.alterados) == 2 and dif.descricao == "2 elementos em B"
    h.executar(dif)
    assert vigas[0].regiao == e.pilares[0].regiao == "B"
    h.desfazer()
    assert vigas[0].regiao == e.pilares[0].regiao == "A"
    for ids, regiao, trecho in (([vigas[1].id], "B", "já estão"), ([], "B", "escolha"), ([vigas[0].id], "Z", "não existe")):
        with pytest.raises(cm.ComandoRecusado, match=trecho):
            em.atribuir_regiao(e, ids, regiao)


def test_situacao_de_cada_peca():
    """Montada até o 3 e solidarizada até o 1: a V1 verde no piso 1, âmbar no 2 e no 3, e fora no 4; o mesmo nos lances do P1."""
    p, e = predio()
    tipo, cob = e.pavimentos[1:]
    s = em.situacoes(p, e, _etapa(3, 1))
    for x in (tipo.vigas[0], e.pilares[0]):
        assert [s.get(f"{x.id}@{tipo.id}#{k}") for k in (1, 2, 3, 4)] == [em.SOLIDARIZADO, em.MONTADO, em.MONTADO, None]
    assert not any(cob.id in k for k in s)
    acabada = em.situacoes(p, e, None)
    assert set(acabada.values()) == {em.SOLIDARIZADO} and len(acabada) == 3 * 5 + 2 * 5          # 3 pilares e 2 vigas em 5 pisos


@pytest.fixture
def tela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    p, e = predio()
    e.pre_moldado.regioes = []
    for x, _t, _pav in em.elementos(e):
        x.regiao = ""
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    j.show()
    j.registro.executar("premoldado.etapas")
    return j, j.janela_etapas, e


def test_sugerir_editar_e_ver_no_3d(tela):
    from PySide6.QtWidgets import QComboBox, QSpinBox
    j, w, e = tela
    w.sugerir.click()
    assert _tabela(e.pre_moldado.etapas, e.pre_moldado.regioes[0].id) == [(2, 0), (4, 2), (5, 4)]
    assert {em.regiao_de(e, x) for x, _t, _p in em.elementos(e)} == {e.pre_moldado.regioes[0].id}
    w.tabela.findChild(QSpinBox, "fracao_1_vento").setValue(30)
    assert [x.vento for x in e.pre_moldado.etapas] == [0.0, 0.3, 0.0]
    combo = w.tabela.findChild(QComboBox, "piso_1_1")
    combo.setCurrentIndex(combo.findData(3))
    combo.activated.emit(combo.currentIndex())
    assert e.pre_moldado.etapas[1].montada_ate(e.pre_moldado.regioes[0].id) == 3
    vista = j._vistas_3d_do_mapa()[0]
    v1, tipo = e.pavimentos[1].vigas[0], e.pavimentos[1]
    assert w.passo.value() == 1 and f"{v1.id}@{tipo.id}#3" in vista.cena.mapa_cores and f"{v1.id}@{tipo.id}#4" not in vista.cena.mapa_cores
    w.passo.setValue(3)
    assert w.etapa_a_vista.text() == "Estrutura acabada" and f"{v1.id}@{tipo.id}#4" in vista.cena.mapa_cores
    w.close()
    assert vista.cena.mapa_cores is None


def test_regioes_pela_selecao_e_nomes(tela, qtbot):
    j, w, e = tela
    w.sugerir.click()
    w.nova_regiao.click()
    a, b = e.pre_moldado.regioes
    assert (a.nome, b.nome) == ("Região 1", "Região 2") and _tabela(e.pre_moldado.etapas, b.id) == [(2, 0), (4, 2), (5, 4)]
    v = e.pavimentos[1].vigas[1]
    j._selecionar_do_3d([v.id])
    w.atribuir.click()
    assert v.regiao == b.id and w.regioes.item(1, 2).text() == "1" and w.cores_da_planta()[v.id] != w.cores_da_planta()[e.pilares[0].id]
    j.desfazer_modelo()
    assert v.regiao == a.id
    qtbot.waitUntil(lambda: w.regioes.item(1, 2).text() == "0")
    w.regioes.item(1, 1).setText("Região 1")
    assert e.pre_moldado.regioes[1].nome == "Região 2" and "nome" in w.recado.text()
    w.regioes.item(1, 1).setText("Bloco B")
    assert e.pre_moldado.regioes[1].nome == "Bloco B"
    w.regioes.selectRow(1)
    w.remover_regiao.click()
    assert [r.nome for r in e.pre_moldado.regioes] == ["Região 1"] and all(b.id not in x.montada for x in e.pre_moldado.etapas)


def test_so_no_edificio_pre_moldado_e_fecha_com_o_projeto(tela):
    from estructo.modelo import pre_moldado as pm
    from tests.test_peca_pre_moldada_pre4 import portico
    j, w, _e = tela
    j.definir_projeto(portico(tipo=pm.MOLDADA_NO_LOCAL)[0])
    j.atualizar_mapa()
    assert not w.isVisible() and j.abrir_etapas_montagem() is None


def test_trocar_o_tipo_de_estrutura_fecha_a_janela(tela):
    from estructo.modelo import pre_moldado as pm
    j, w, e = tela
    w.sugerir.click()
    e.tipo_estrutura = pm.MOLDADA_NO_LOCAL
    j.atualizar_mapa()
    assert not w.isVisible() and j._vistas_3d_do_mapa()[0].cena.mapa_cores is None


def test_o_mapa_do_aproveitamento_volta_ao_fechar(tela, monkeypatch):
    from estructo.mapa_aproveitamento import Mapa, Nota
    j, w, e = tela
    w.close()
    v = e.pavimentos[1].vigas[0]
    j.resultado_global = (e.id, None)
    mapa = Mapa(elementos={v.id: Nota("atende", 0.6)})
    j._mapa_lido = (None, mapa)
    monkeypatch.setattr(j, "_mapa_do_resultado", lambda: mapa)
    assert j.alternar_mapa(True)
    w = j.abrir_etapas_montagem()
    vista = j._vistas_3d_do_mapa()[0]
    assert not vista.botao_mapa.isChecked() and not j.alternar_mapa(True) and "Etapas de montagem" in j.statusBar().currentMessage()
    w.close()
    assert j.mapa_ligado and vista.botao_mapa.isChecked() and set(vista.cena.mapa_cores) == {v.id}


def test_enchimento_da_trelicada_vai_com_a_laje(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_laje_trelicada_pre_moldada_pre8e import montar
    p, _e = montar()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    j.show()
    w = j.abrir_etapas_montagem()
    w.sugerir.click()
    w.passo.setValue(w.passo.maximum())
    cena = j._vistas_3d_do_mapa()[0].cena
    assert any(q.tipo == "Enchimento" for q in cena.prismas()) and not cena.apagados()


def test_nome_de_etapa_vazio_ou_repetido_volta(tela):
    _j, w, e = tela
    w.sugerir.click()
    for nome in ("  ", "etapa 2"):
        w.tabela.item(0, 0).setText(nome)
        assert w.tabela.item(0, 0).text() == e.pre_moldado.etapas[0].nome == "Etapa 1"


def test_a_escada_tem_a_cor_da_viga_em_que_se_apoia():
    from estructo.modelo import elementos as el
    p, e = predio()
    tipo = e.pavimentos[1]
    escada = el.Escada("E1", "esc", [(4.0, -5.6), (4.0, -0.1)], espelho=0.20, desnivel_inicio=4.0, largura=1.2)
    escada.apoios = [el.ApoioEscada(tipo.vigas[0].id, "Viga", "Fim")]
    tipo.escadas = [escada]
    s = em.situacoes(p, e, _etapa(3, 1))
    assert [s.get(f"{escada.id}@{tipo.id}#{k}") for k in (1, 2, 3, 4)] == [em.SOLIDARIZADO, em.MONTADO, em.MONTADO, None]
