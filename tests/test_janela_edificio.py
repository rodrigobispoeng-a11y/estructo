"""C.9.2: janela "Dados do edifício" com abas, corte esquemático e comando Novo edifício."""
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QFrame, QLabel

from estructo.modelo import (
    DESCRICOES_MODELO, MODELO_IV, MODELO_VI, PERFIS_NORMA, Edificio, Incendio, Obra, Pavimento, Projeto,
)
from estructo_ui.janelas.edificio import ABAS_EDIFICIO, AplicarDadosEdificio, JanelaEdificio


def _edificio() -> Edificio:
    # Térreo 0,00 (h 3,00); Tipo ×10 a partir de 3,00 (h 2,88): 3,00 + 10 × 2,88 = 31,80;
    # Cobertura 31,80 (h 3,00) → 34,80; Ático 34,80 (h 2,50)
    return Edificio("Torre", "residencial", pavimentos=[
        Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=10),
        Pavimento("Cobertura", 31.80, 3.0, "Cobertura"),
        Pavimento("Ático", 34.80, 2.5, "Outro"),
    ])


def _projeto(e: Edificio | None = None) -> Projeto:
    return Projeto(obra=Obra("X", autores=["A"]), edificios=[e or _edificio()])


def _janela(qtbot, edificio=None, projeto=None, **kw) -> JanelaEdificio:
    projeto = projeto or _projeto(edificio)
    j = JanelaEdificio(edificio or projeto.edificios[0], projeto=projeto, **kw)
    qtbot.addWidget(j)
    j.show()
    j.mostrar_aba("Pavimentos")
    return j


def _principal(qtbot, projeto):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(projeto)
    return jp


def test_abas_presentes_na_ordem_e_corte_fixo_a_esquerda(qtbot):
    j = _janela(qtbot)
    assert [j.abas.tabText(i) for i in range(j.abas.count())] == [
        "Gerais", "Modelo", "Pavimentos", "Materiais", "Cobrimentos e incêndio", "Cargas", "Critérios",
        "Gerenciamento"]
    assert list(ABAS_EDIFICIO) == [j.abas.tabText(i) for i in range(j.abas.count())]
    assert j.windowTitle() == "Dados do edifício — Torre"
    # o corte fica fora das abas, à esquerda, e continua visível em qualquer aba
    assert j.divisor.widget(0) is j.painel_corte and j.divisor.widget(1) is j.abas
    for nome in ABAS_EDIFICIO:
        j.mostrar_aba(nome)
        assert j.corte.isVisible() and len(j.corte.niveis()) == 13
    # C.9.7: o desenho-modelo é o padrão; a nota "representação provisória" saiu
    assert "provisória" not in j.painel_corte.nota.text()


def test_destaque_so_com_a_aba_pavimentos_ativa(qtbot):
    j = _janela(qtbot)
    j.tabela.selectRow(2)
    assert len(j.corte.selecionados()) == 10
    j.mostrar_aba("Gerais")
    assert j.corte.selecionados() == []
    j.mostrar_aba("Pavimentos")
    assert len(j.corte.selecionados()) == 10


def test_zoom_do_corte(qtbot):
    j = _janela(qtbot)
    painel = j.painel_corte
    assert painel.zoom == 1.0 and not painel.botoes_zoom["afastar"].isEnabled()
    painel.botoes_zoom["aproximar"].click()
    painel.botoes_zoom["aproximar"].click()
    assert painel.zoom == pytest.approx(1.5625) and j.corte.minimumHeight() > 320
    painel.botoes_zoom["afastar"].click()
    assert painel.zoom == pytest.approx(1.25)
    painel.botoes_zoom["ajustar"].click()
    assert painel.zoom == 1.0 and "100 %" in painel.rotulo_zoom.text()


def test_gerais_identificacao_obra_norma_e_tipo_de_estrutura(qtbot):
    projeto = _projeto()
    projeto.obra.cliente, projeto.obra.cidade, projeto.obra.uf = "Cliente S.A.", "Recife", "PE"
    j = _janela(qtbot, projeto=projeto)
    assert j.campos_obra["obra"].text() == "X" and j.campos_obra["obra"].isReadOnly()
    assert j.campos_obra["cliente"].text() == "Cliente S.A."
    assert j.campos_obra["local"].text() == "Recife, PE"
    # revisão de texto do D.4: o tipo de estrutura virou linha "Estrutura" do formulário (antes, faixa)
    assert "armado e protendido" in j.tipo_estrutura.text().lower()
    vazio = _janela(qtbot, projeto=Projeto(edificios=[_edificio()]))
    assert vazio.campos_obra["cliente"].text() == "—"


def test_criterios_resumo_por_tipo_de_elemento(qtbot):
    from estructo import criterios as cr
    from estructo.modelo import Criterio
    projeto = _projeto()
    e = projeto.edificios[0]
    gerais = cr.criterios_por_tipo("Gerais")
    assert gerais, "catálogo sem critérios do tipo Gerais"
    chave = gerais[0].chave
    projeto.criterios = [Criterio(chave, gerais[0].padrao, "escritório"),
                         Criterio(chave, gerais[0].padrao, "pavimento", e.pavimentos[1].id),
                         Criterio(chave, gerais[0].padrao, "edifício", "outro-edificio")]
    j = _janela(qtbot, projeto=projeto)
    resumo = {linha[0]: linha for linha in j.resumo_de_criterios()}
    assert list(resumo) == list(cr.TIPOS_ELEMENTO_CRITERIO)
    assert resumo["Gerais"] == ("Gerais", len(gerais), 1, 1)       # o do outro edifício não conta
    assert j.resumo_criterios.rowCount() == len(cr.TIPOS_ELEMENTO_CRITERIO)


def test_gerenciamento_somente_leitura(qtbot):
    projeto = _projeto()
    projeto.revisao = 7
    j = _janela(qtbot, projeto=projeto)
    g = j.campos_gerenciamento
    assert g["revisao"].text() == "7" and g["autores"].text() == "A"
    assert g["criado"].text() == "—" and g["alterado"].text() == "—"
    assert g["id_edificio"].text() == projeto.edificios[0].id
    assert all(c.isReadOnly() for c in g.values())


def test_gerais_mostra_modelo_com_descricao_e_aviso_de_analise(qtbot):
    j = _janela(qtbot)
    assert j.botoes_modelo[MODELO_IV].isChecked() and not j.botoes_modelo[MODELO_VI].isChecked()
    assert j.findChild(QLabel, "descricaoModeloVI").text() == DESCRICOES_MODELO[MODELO_VI]
    assert j.findChild(QLabel, "descricaoModeloIV").text() == DESCRICOES_MODELO[MODELO_IV]
    # aviso por texto e ícone, não só cor
    rotulos = j.aviso_modelo.findChildren(QLabel)
    assert rotulos[0].pixmap() is not None and not rotulos[0].pixmap().isNull()
    assert "ainda não implementada" in rotulos[1].text()


def test_modelo_vi_grava_e_desfaz(qtbot):
    projeto = _projeto()
    alvo = projeto.edificios[0]
    j = _janela(qtbot, projeto=projeto)
    assert not j.barra.botao_aplicar.isEnabled()
    j.botoes_modelo[MODELO_VI].setChecked(True)
    assert j.barra.botao_aplicar.isEnabled()
    assert j.edificio().modelo_estrutural == MODELO_VI
    from PySide6.QtGui import QUndoStack
    pilha = QUndoStack()
    pilha.push(AplicarDadosEdificio(projeto, alvo, j.edificio(), j.norma_escolhida(), j.durabilidade_escolhida()))
    assert alvo.modelo_estrutural == MODELO_VI and projeto.edificios[0] is alvo
    pilha.undo()
    assert alvo.modelo_estrutural == MODELO_IV
    pilha.redo()
    assert alvo.modelo_estrutural == MODELO_VI


def test_modelo_estrutural_preservado_ao_editar_outra_coisa(qtbot):
    # correção do C.9.2: edificio() recriava o Edificio sem modelo_estrutural e o VI virava IV
    e = _edificio()
    e.modelo_estrutural = MODELO_VI
    projeto = _projeto(e)
    j = _janela(qtbot, projeto=projeto)
    j.nome.setText("Torre B")
    j.nome.textEdited.emit("Torre B")
    assert j.edificio().modelo_estrutural == MODELO_VI
    AplicarDadosEdificio(projeto, e, j.edificio()).redo()
    assert e.nome == "Torre B" and e.modelo_estrutural == MODELO_VI


def test_modelo_desconhecido_do_arquivo_nao_e_trocado_em_silencio(qtbot):
    e = _edificio()
    e.modelo_estrutural = "VII"
    j = _janela(qtbot, e)
    assert not any(b.isChecked() for b in j.botoes_modelo.values())
    assert j.edificio().modelo_estrutural == "VII"
    assert "modelo estrutural desconhecido" in j.pendencias.text()


def test_norma_grava_mostra_invalidados_e_desfaz(qtbot, monkeypatch):
    projeto = _projeto()
    jp = _principal(qtbot, projeto)
    assert projeto.norma == PERFIS_NORMA[0]

    def exec_falso(self):
        assert not self.aviso_norma.isVisibleTo(self)
        self.norma.setCurrentText(PERFIS_NORMA[1])
        self.norma.activated.emit(1)
        assert self.aviso_norma.isVisibleTo(self)                     # "só validação"
        assert self.faixa_invalidados.isVisibleTo(self)
        assert "invalida" in self.invalidados.text() and "verificação de flechas" in self.invalidados.text()
        assert self.barra.botao_aplicar.isEnabled()
        return 1
    monkeypatch.setattr(JanelaEdificio, "exec", exec_falso)
    jp.registro.executar("projeto.edificio")
    assert projeto.norma == PERFIS_NORMA[1]
    assert jp.pilha_desfazer.count() == 1                                # um passo só
    jp.pilha_desfazer.undo()
    assert projeto.norma == PERFIS_NORMA[0]


def test_corte_acompanha_a_tabela(qtbot):
    j = _janela(qtbot)
    e = j.edificio()
    # 1 + 10 + 1 + 1 instâncias = 13 níveis desenhados
    assert len(j.corte.niveis()) == len(e.instancias()) == 13
    # seleção da tabela → destaque no corte (todas as 10 ocorrências do tipo)
    j.tabela.selectRow(2)                                   # de cima para baixo: Ático, Cobertura, Tipo, Térreo
    tipo_id = j.tabela.modelo.linhas[2]["id"]
    assert len(j.corte.selecionados()) == 10
    assert all(n.chave == tipo_id for n in j.corte.selecionados())
    # edição em tempo real: repetições do tipo 10 → 8
    m = j.tabela.modelo
    m.setData(m.index(2, 4), "8")
    assert len(j.corte.niveis()) == 11
    # adicionar acima do selecionado aumenta os níveis e seleciona o novo
    j.tabela.selectRow(0)
    j.botao_adicionar.click()
    assert len(j.corte.niveis()) == 12
    assert [n.chave for n in j.corte.selecionados()] == [j.tabela.modelo.linhas[0]["id"]]
    assert j.tabela.modelo.linhas[0]["cota"] == pytest.approx(37.30)    # ático 34,80 + 2,50


def test_clique_no_corte_seleciona_linha_da_tabela(qtbot):
    j = _janela(qtbot)
    j.mostrar_aba("Gerais")                                # clique em outra aba leva a Pavimentos
    terreo = next(i for i in j.corte.niveis() if i.titulo == "Térreo")
    y = (j.corte.y_da_cota(terreo.cota) + j.corte.y_da_cota(terreo.cota + terreo.altura)) / 2
    qtbot.mouseClick(j.corte, Qt.MouseButton.LeftButton, pos=QPoint(150, int(y)))
    assert j.abas.tabText(j.abas.currentIndex()) == "Pavimentos"
    linha = j.tabela.currentIndex().row()
    assert j.tabela.modelo.linhas[linha]["nome"] == "Térreo"
    assert [n.chave for n in j.corte.selecionados()] == [terreo.chave]


def test_adicionar_abaixo_e_recalcular(qtbot):
    j = _janela(qtbot)
    j.tabela.selectRow(3)                                   # Térreo, o mais baixo
    j.botao_adicionar_abaixo.click()
    nova = j.tabela.modelo.linhas[4]
    assert nova["cota"] == pytest.approx(-3.0)              # 0,00 − 3,00 (altura padrão do Pavimento)
    assert len(j.edificio().pavimentos) == 5
    j.botao_remover.click()
    assert len(j.edificio().pavimentos) == 4


def test_durabilidade_e_cargas_na_janela(qtbot):
    projeto = _projeto()
    alvo = projeto.edificios[0]
    j = _janela(qtbot, projeto=projeto)
    # cargas: vento habilitado desde o C.12.2 e redução de sobrecarga desde o C.13.2 (mudança de
    # especificação: o botão deixou de ser "em construção (C.13)"; janela própria testada em
    # tests/test_janela_reducao.py)
    assert j.botoes_cargas["vento"].isEnabled() and j.botoes_cargas["reducao"].isEnabled()
    textos = " ".join(l.text() for l in j.findChildren(QLabel))
    assert "em construção (C.12)" not in textos and "em construção (C.13)" not in textos
    # durabilidade: mesmo editor do C.6; altera TRRF e grava no mesmo comando
    d = j.durabilidade
    d.trrf.setCurrentIndex(d.trrf.findData(60))
    d.origem_trrf.setText("NBR 14432")
    d._atualizar()
    assert j.barra.botao_aplicar.isEnabled()
    cmd = AplicarDadosEdificio(projeto, alvo, j.edificio(), j.norma_escolhida(), j.durabilidade_escolhida())
    cmd.redo()
    assert projeto.incendio == Incendio(60, "NBR 14432", d.metodo.currentText())
    cmd.undo()
    assert projeto.incendio.trrf == 0


def test_durabilidade_com_erro_bloqueia_ok(qtbot):
    j = _janela(qtbot)
    d = j.durabilidade
    d.campos_usuario["viga/pilar"].editor.setText("40")
    d.campos_usuario["viga/pilar"].editor.textEdited.emit("40")
    assert not j.barra.botao_aplicar.isEnabled()
    assert "Durabilidade" in j.barra.motivo.text()


def test_cobrimento_segue_a_norma_escolhida(qtbot, monkeypatch):
    import estructo_ui.janelas.durabilidade as dur
    chamadas = []
    original = dur.d.cobrimento_nominal
    monkeypatch.setattr(dur.d, "cobrimento_nominal", lambda caa, el, norma, **kw: chamadas.append(norma) or
                        original(caa, el, norma, **kw))
    j = _janela(qtbot)
    chamadas.clear()
    j.norma.setCurrentText(PERFIS_NORMA[1])
    j.norma.activated.emit(1)
    assert chamadas and set(chamadas) == {PERFIS_NORMA[1]}


def test_atalho_criterios_pelo_registro(qtbot, monkeypatch):
    from estructo_ui.janelas.criterios import JanelaCriterios
    projeto = _projeto()
    jp = _principal(qtbot, projeto)
    vistos = []

    def criterios_exec(self):
        vistos.append("criterios")
        self.norma.setCurrentText(PERFIS_NORMA[1])
        self._atualizar()
        return 1

    def edificio_exec(self):
        self.botao_criterios.click()
        # a norma trocada na janela de critérios aparece aqui e o OK não a desfaz
        assert self.norma.currentText() == PERFIS_NORMA[1]
        self.uso.setText("comercial")
        self.uso.textEdited.emit("comercial")
        return 1
    monkeypatch.setattr(JanelaCriterios, "exec", criterios_exec)
    monkeypatch.setattr(JanelaEdificio, "exec", edificio_exec)
    jp.registro.executar("projeto.edificio")
    assert vistos == ["criterios"]
    assert projeto.norma == PERFIS_NORMA[1] and projeto.edificios[0].uso == "comercial"


def test_novo_edificio_cancelar_nao_altera(qtbot, monkeypatch):
    projeto = _projeto()
    jp = _principal(qtbot, projeto)
    revisao = projeto.revisao
    abertas = []

    def exec_cancela(self):
        abertas.append((self.windowTitle(), self.novo))
        return 0
    monkeypatch.setattr(JanelaEdificio, "exec", exec_cancela)
    jp.registro.executar("projeto.novo_edificio")
    assert abertas == [("Novo edifício", True)]
    assert len(projeto.edificios) == 1 and projeto.revisao == revisao
    assert jp.pilha_desfazer.count() == 0


def test_novo_edificio_ok_cria_e_desfaz(qtbot, monkeypatch):
    projeto = _projeto()
    jp = _principal(qtbot, projeto)

    def exec_ok(self):
        assert self.barra.botao_aplicar.isEnabled()      # criar já é a alteração
        self.botoes_modelo[MODELO_VI].setChecked(True)
        return 1
    monkeypatch.setattr(JanelaEdificio, "exec", exec_ok)
    assert "projeto.novo_edificio" in jp.ribbon.botoes
    jp.ribbon.botoes["projeto.novo_edificio"].click()
    assert [e.nome for e in projeto.edificios] == ["Torre", "Edifício 2"]
    novo = projeto.edificios[1]
    # Mudança de especificação (não de oráculo de cálculo): até o C.9.2 o edifício novo começava com
    # um Térreo; o Eng. Rodrigo decidiu em 05/11/2026 (ROADMAP C.9.3 (a)) que começa sempre com o
    # pavimento "Fundação", tipo Fundação, pé-direito 0,00 m.
    assert novo.modelo_estrutural == MODELO_VI and [p.nome for p in novo.pavimentos] == ["Fundação"]
    assert novo.pavimentos[0].tipo == "Fundação" and novo.pavimentos[0].altura == 0.0
    assert jp.nos["Pavimentos"].rowCount() == 2
    assert jp.pilha_desfazer.count() == 1
    jp.pilha_desfazer.undo()
    assert [e.nome for e in projeto.edificios] == ["Torre"]
    jp.pilha_desfazer.redo()
    assert projeto.edificios[1] is novo                    # mesmo objeto e ID no refazer


def test_projeto_sem_edificio_abre_novo_edificio(qtbot, monkeypatch):
    projeto = Projeto(obra=Obra("X"))
    jp = _principal(qtbot, projeto)
    monkeypatch.setattr(JanelaEdificio, "exec", lambda self: 0)
    jp.registro.executar("projeto.edificio")
    assert projeto.edificios == []                         # cancelar não deixa edifício para trás


def test_duplo_clique_na_arvore_abre_a_janela_nova(qtbot, monkeypatch):
    projeto = _projeto()
    jp = _principal(qtbot, projeto)
    abertas = []
    monkeypatch.setattr(JanelaEdificio, "exec", lambda self: abertas.append(self.abas.count()) or 0)
    no = jp.nos["Pavimentos"].child(0)
    jp._ao_clicar_duas_vezes(no.index())
    assert abertas == [len(ABAS_EDIFICIO)]


def test_materiais_na_janela_do_edificio_valem_para_o_projeto(qtbot):
    projeto = _projeto()
    alvo = projeto.edificios[0]
    j = _janela(qtbot, projeto=projeto)
    faixa = j.findChild(QFrame, "avisoMateriaisProjeto")
    assert "projeto inteiro" in faixa.findChildren(QLabel)[1].text()
    assert not j.barra.botao_aplicar.isEnabled()
    j.materiais.incluir_biblioteca_padrao()
    assert j.barra.botao_aplicar.isEnabled()
    cmd = AplicarDadosEdificio(projeto, alvo, j.edificio(), j.norma_escolhida(), j.durabilidade_escolhida(),
                               j.materiais_escolhidos())
    cmd.redo()
    assert [m.nome for m in projeto.materiais] == ["C25", "C30", "C35", "C40", "CA-50", "CA-60"]
    cmd.undo()
    assert projeto.materiais == []


def test_material_invalido_bloqueia_ok(qtbot):
    j = _janela(qtbot)
    j.materiais.incluir_biblioteca_padrao()
    m = j.materiais.tabela.modelo
    m.setData(m.index(0, 2), "95")                          # fck fora de C20 a C90
    assert not j.barra.botao_aplicar.isEnabled()
    assert "Materiais" in j.barra.motivo.text()


def test_principal_grava_materiais_e_edificio_num_passo(qtbot, monkeypatch):
    projeto = _projeto()
    jp = _principal(qtbot, projeto)

    def exec_ok(self):
        self.materiais.incluir_biblioteca_padrao()
        self.uso.setText("comercial")
        self.uso.textEdited.emit("comercial")
        return 1
    monkeypatch.setattr(JanelaEdificio, "exec", exec_ok)
    jp.registro.executar("projeto.edificio")
    assert len(projeto.materiais) == 6 and projeto.edificios[0].uso == "comercial"
    assert jp.pilha_desfazer.count() == 1
    jp.pilha_desfazer.undo()
    assert projeto.materiais == [] and projeto.edificios[0].uso == "residencial"
