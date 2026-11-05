"""C.9.4: janela Dados do edifício — edifício novo com Fundação, "Definir cota" no corte, campos
novos (título, número do projeto, descrição, datas) e preservação de todos os campos no OK.

Decisões do Eng. Rodrigo de 05/11/2026 (ROADMAP C.9.3 e C.9.4; DUVIDAS D-08). Os valores de
cota esperados são somas e diferenças escritas à mão em cada teste (oráculo manual)."""
from dataclasses import fields

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QUndoStack
from PySide6.QtWidgets import QFrame, QGroupBox, QLabel

from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo_ui.janelas.edificio import (
    CAMPOS_EDITADOS, AplicarDadosEdificio, DialogoDefinirCota, JanelaEdificio, SubstituirEdificio, edificio_novo,
)
from estructo_ui.widgets.corte_esquematico import TEXTO_COTA_ABSOLUTA, CorteEsquematico, NivelCorte

AGORA = "2026-11-05T15:00:00"


def _edificio() -> Edificio:
    # Fundação 0,00 (h 0); Térreo 0,00 (h 3,00); Tipo ×10 a partir de 3,00 (h 2,88) → 31,80;
    # Cobertura 31,80 (h 3,00)
    return Edificio("Torre", "residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 0.0, "Fundação"),
        Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=10),
        Pavimento("Cobertura", 31.80, 3.0, "Cobertura"),
    ], titulo="Torre Norte", descricao="linha 1\nlinha 2", criado_em="2026-01-10T08:00:00",
        modificado_em="2026-02-20T09:30:00")


def _projeto(e: Edificio | None = None) -> Projeto:
    return Projeto(obra=Obra("X", autores=["A"]), numero="2026-031", edificios=[e or _edificio()])


def _janela(qtbot, projeto=None, **kw) -> JanelaEdificio:
    projeto = projeto or _projeto()
    j = JanelaEdificio(projeto.edificios[0], projeto=projeto, **kw)
    qtbot.addWidget(j)
    j.resize(1366, 768)
    j.show()
    return j


def _principal(qtbot, projeto):
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(projeto)
    return jp


def _cotas(j: JanelaEdificio) -> dict[str, float]:
    return {p.nome: p.cota for p in j.edificio().pavimentos}


def _id(j: JanelaEdificio, nome: str) -> str:
    return next(p.id for p in j.edificio().pavimentos if p.nome == nome)


# --- 1. edifício novo com Fundação ---------------------------------------------------------
def test_edificio_novo_comeca_com_fundacao_de_altura_zero(qtbot):
    projeto = Projeto(obra=Obra("X"))
    e = edificio_novo(projeto, AGORA)
    assert [(p.nome, p.tipo, p.cota, p.altura) for p in e.pavimentos] == [("Fundação", "Fundação", 0.0, 0.0)]
    assert e.criado_em == e.modificado_em == AGORA
    j = JanelaEdificio(e, projeto=projeto, novo=True)
    qtbot.addWidget(j)
    j.show()
    # a tabela aceita a altura 0 (a regra é do domínio) e o corte desenha a Fundação
    assert j.tabela.valido() and j.tabela.modelo.erros == {}
    assert [(n.titulo, n.altura) for n in j.corte.niveis()] == [("Fundação", 0.0)]
    assert "Sem pendências" in j.pendencias.text()
    assert j.barra.botao_aplicar.isEnabled()


def test_altura_zero_fora_da_fundacao_vira_pendencia_do_dominio(qtbot):
    j = _janela(qtbot)
    m = j.tabela.modelo
    linha = next(r for r, l in enumerate(m.linhas) if l["nome"] == "Cobertura")
    m.setData(m.index(linha, 3), "0")
    assert m.erros == {}                                   # a célula aceita 0 ...
    assert "altura zero só no tipo Fundação" in j.pendencias.text()   # ... e o domínio aponta


def test_tabela_mostra_fundacao_abaixo_do_terreo_na_mesma_cota(qtbot):
    j = _janela(qtbot)
    assert [l["nome"] for l in j.tabela.modelo.linhas] == ["Cobertura", "Tipo", "Térreo", "Fundação"]
    assert [p.nome for p in j.edificio().pavimentos] == ["Fundação", "Térreo", "Tipo", "Cobertura"]


def test_novo_edificio_pelo_comando_tem_fundacao_e_datas(qtbot, monkeypatch):
    projeto = _projeto()
    jp = _principal(qtbot, projeto)

    def exec_ok(self):
        self.relogio = lambda: AGORA
        assert self.campos_gerenciamento["criado"].text() != "—"
        return 1
    monkeypatch.setattr(JanelaEdificio, "exec", exec_ok)
    jp.registro.executar("projeto.novo_edificio")
    novo = projeto.edificios[1]
    assert [(p.nome, p.altura) for p in novo.pavimentos] == [("Fundação", 0.0)]
    assert novo.modificado_em == AGORA and novo.criado_em
    assert jp.pilha_desfazer.count() == 1


# --- 2. Definir cota ----------------------------------------------------------------------
def test_painel_mostra_texto_da_cota_absoluta_e_botao(qtbot):
    j = _janela(qtbot)
    painel = j.painel_corte
    assert painel.texto_cota_absoluta.text().startswith(TEXTO_COTA_ABSOLUTA)
    assert painel.texto_cota_absoluta.isVisible()
    assert painel.botao_definir_cota.text() == "Definir cota" and not painel.botao_definir_cota.icon().isNull()
    painel.botao_definir_cota.click()
    # estado do modo por texto, não só pelo botão pressionado
    assert painel.botao_definir_cota.isChecked() and "ativo" in painel.botao_definir_cota.text()
    assert painel.instrucao_cota.isVisible() and j.corte.modo_definir_cota
    painel.botao_definir_cota.click()
    assert not j.corte.modo_definir_cota and not painel.instrucao_cota.isVisible()


def test_definir_cota_em_repeticao_pelo_modo_e_clique(qtbot, monkeypatch):
    j = _janela(qtbot)
    pedidos = []
    monkeypatch.setattr(JanelaEdificio, "pedir_cota",
                        lambda self, titulo, atual: pedidos.append((titulo, atual)) or 820.00)
    j.painel_corte.botao_definir_cota.click()
    tipo3 = next(n for n in j.corte.niveis() if n.titulo == "Tipo 3")
    assert tipo3.repeticao == 3
    # clique no meio da faixa do Tipo 3, fora da coluna das cotas
    y = (j.corte.y_da_cota(tipo3.cota) + j.corte.y_da_cota(tipo3.cota + tipo3.altura)) / 2
    qtbot.mouseClick(j.corte, Qt.MouseButton.LeftButton, pos=QPoint(200, int(y)))
    # cota atual do Tipo 3 = 3,00 + 2 × 2,88 = 8,76
    assert pedidos == [("Tipo 3", pytest.approx(8.76))]
    # delta = 820,00 − 8,76 = 811,24; base do Tipo = 820,00 − 2 × 2,88 = 814,24
    assert _cotas(j) == {"Fundação": pytest.approx(811.24), "Térreo": pytest.approx(811.24),
                         "Tipo": pytest.approx(814.24), "Cobertura": pytest.approx(843.04)}
    assert {p.nome: p.altura for p in j.edificio().pavimentos} == {
        "Fundação": 0.0, "Térreo": 3.0, "Tipo": 2.88, "Cobertura": 3.0}            # alturas mantidas
    tipo3 = next(n for n in j.corte.niveis() if n.titulo == "Tipo 3")
    assert tipo3.cota == pytest.approx(820.00)
    assert not j.corte.modo_definir_cota                    # o modo sai depois de usado
    assert "Grava com o OK" in j.painel_corte.mensagem_texto.text()
    assert j.barra.botao_aplicar.isEnabled()


def test_clique_direto_sobre_a_cota_abre_o_pedido(qtbot, monkeypatch):
    j = _janela(qtbot)
    pedidos = []
    monkeypatch.setattr(JanelaEdificio, "pedir_cota", lambda self, titulo, atual: pedidos.append(titulo) or None)
    cobertura = next(n for n in j.corte.niveis() if n.titulo == "Cobertura")
    x = int(j.corte.x_coluna_cotas())        # C.9.7: coluna das cotas do estilo (à direita no modelo)
    qtbot.mouseClick(j.corte, Qt.MouseButton.LeftButton, pos=QPoint(x, int(j.corte.y_da_cota(cobertura.cota))))
    assert pedidos == ["Cobertura"]
    assert _cotas(j)["Cobertura"] == pytest.approx(31.80)   # cancelado: nada muda
    # na cota 0,00 (Fundação e Térreo juntos) vale o Térreo
    qtbot.mouseClick(j.corte, Qt.MouseButton.LeftButton, pos=QPoint(x, int(j.corte.y_da_cota(0.0))))
    assert pedidos[-1] == "Térreo"


def test_definir_cota_um_passo_de_desfazer_pelo_ok(qtbot, monkeypatch):
    projeto = _projeto()
    alvo = projeto.edificios[0]
    jp = _principal(qtbot, projeto)

    def exec_ok(self):
        self.relogio = lambda: AGORA
        self.definir_cota(next(p.id for p in alvo.pavimentos if p.nome == "Térreo"), 1, 812.40)
        return 1
    monkeypatch.setattr(JanelaEdificio, "exec", exec_ok)
    jp.registro.executar("projeto.edificio")
    # delta = 812,40 − 0,00; Tipo 3,00 + 812,40 = 815,40; Cobertura 31,80 + 812,40 = 844,20
    assert {p.nome: p.cota for p in alvo.pavimentos} == {
        "Fundação": pytest.approx(812.40), "Térreo": pytest.approx(812.40),
        "Tipo": pytest.approx(815.40), "Cobertura": pytest.approx(844.20)}
    assert jp.pilha_desfazer.count() == 1
    jp.pilha_desfazer.undo()
    assert {p.nome: p.cota for p in alvo.pavimentos} == {"Fundação": 0.0, "Térreo": 0.0, "Tipo": 3.0,
                                                        "Cobertura": 31.80}
    jp.pilha_desfazer.redo()
    assert {p.nome: p.cota for p in alvo.pavimentos}["Cobertura"] == pytest.approx(844.20)


def test_definir_cota_com_erro_vira_mensagem_sem_alterar(qtbot):
    j = _janela(qtbot)
    antes = _cotas(j)
    # repetição fora de 1..10
    assert j.definir_cota(_id(j, "Tipo"), 11, 100.0) is None
    assert _cotas(j) == antes
    painel = j.painel_corte
    assert painel.mensagem.isVisible() and "Cota não definida" in painel.mensagem_texto.text()
    assert not painel.mensagem_icone.pixmap().isNull()                     # ícone além da cor
    # cota inválida em outra linha da tabela: o domínio recusa e nada muda
    m = j.tabela.modelo
    linha = next(r for r, l in enumerate(m.linhas) if l["nome"] == "Cobertura")
    m.linhas[linha]["cota"] = None
    antes = {l["nome"]: l["cota"] for l in m.linhas}
    assert j.definir_cota(_id(j, "Térreo"), 1, 5.0) is None
    assert {l["nome"]: l["cota"] for l in m.linhas} == antes
    assert "corrija antes" in painel.mensagem_texto.text()


def test_dialogo_converte_na_borda(qtbot):
    d = DialogoDefinirCota("Tipo 3", 8.76)
    qtbot.addWidget(d)
    assert d.campo.unidade == "m" and d.campo.editor.text() == "8,760"
    textos = " ".join(l.text() for l in d.findChildren(QLabel))
    assert TEXTO_COTA_ABSOLUTA in textos
    d.campo.editor.setText("812,4")
    d.campo.editor.textEdited.emit("812,4")
    assert d.valor() == pytest.approx(812.4)
    d.campo.definir_unidade("cm")                           # outra unidade de apresentação
    d.campo.editor.setText("81240")
    d.campo.editor.textEdited.emit("81240")
    assert d.valor() == pytest.approx(812.4)                # guarda em m (ADR-0001)
    d.campo.editor.setText("abc")
    d.campo.editor.textEdited.emit("abc")
    assert d.valor() is None
    from PySide6.QtWidgets import QDialogButtonBox
    assert not d.botoes.button(QDialogButtonBox.StandardButton.Ok).isEnabled()


# --- 3. campos novos, preservação e datas ---------------------------------------------------
def test_gerais_tem_titulo_numero_e_descricao(qtbot):
    j = _janela(qtbot)
    j.mostrar_aba("Gerais")
    assert j.titulo.text() == "Torre Norte" and j.numero.text() == "2026-031"
    assert j.descricao.toPlainText() == "linha 1\nlinha 2"
    # revisão de texto do D.4: a faixa "vale para o projeto inteiro" sob o número virou o título do grupo
    # do projeto (com ⓘ); continua dito na tela que o número é do projeto inteiro
    grupo = j.findChild(QGroupBox, "grupoProjeto")
    assert j.numero.parent() is grupo and "todos os edifícios" in grupo.title()
    assert "projeto inteiro" in grupo.botao_ajuda.texto()
    assert not j.barra.botao_aplicar.isEnabled()
    j.descricao.setPlainText("nova descrição\ncom duas linhas")
    assert j.barra.botao_aplicar.isEnabled()
    assert j.edificio().descricao == "nova descrição\ncom duas linhas"


def test_campos_novos_gravam_num_passo_e_desfazem(qtbot, monkeypatch):
    projeto = _projeto()
    alvo = projeto.edificios[0]
    jp = _principal(qtbot, projeto)

    def exec_ok(self):
        self.relogio = lambda: AGORA
        self.titulo.setText("Torre Sul")
        self.titulo.textEdited.emit("Torre Sul")
        self.numero.setText("2026-099")
        self.numero.textEdited.emit("2026-099")
        self.descricao.setPlainText("texto livre")
        return 1
    monkeypatch.setattr(JanelaEdificio, "exec", exec_ok)
    jp.registro.executar("projeto.edificio")
    assert (alvo.titulo, alvo.descricao, projeto.numero) == ("Torre Sul", "texto livre", "2026-099")
    assert alvo.modificado_em == AGORA and alvo.criado_em == "2026-01-10T08:00:00"
    assert jp.pilha_desfazer.count() == 1
    jp.pilha_desfazer.undo()
    assert (alvo.titulo, alvo.descricao, projeto.numero) == ("Torre Norte", "linha 1\nlinha 2", "2026-031")
    assert alvo.modificado_em == "2026-02-20T09:30:00"


def test_edificio_preserva_todos_os_campos_nao_editados(qtbot):
    # correção do C.9.4: edificio() recriava o Edificio e perdia título, descrição e datas
    e = _edificio()
    j = _janela(qtbot, _projeto(e))
    j.uso.setText("comercial")
    j.uso.textEdited.emit("comercial")
    montado = j.edificio()
    assert (montado.titulo, montado.descricao, montado.criado_em, montado.modificado_em, montado.id) == (
        "Torre Norte", "linha 1\nlinha 2", "2026-01-10T08:00:00", "2026-02-20T09:30:00", e.id)
    # todo campo que a janela não edita passa intacto (inclui campos futuros do dataclass)
    for f in fields(Edificio):
        if f.name not in CAMPOS_EDITADOS:
            assert getattr(montado, f.name) == getattr(e, f.name), f.name
    # e o comando substitui todos os campos, menos o ID
    assert set(SubstituirEdificio.CAMPOS) == {f.name for f in fields(Edificio)} - {"id"}
    pilha = QUndoStack()
    pilha.push(AplicarDadosEdificio(_projeto(e), e, montado))
    assert e.uso == "comercial" and e.titulo == "Torre Norte" and e.criado_em == "2026-01-10T08:00:00"


def test_datas_atualizadas_no_ok_e_nao_no_cancelar(qtbot, monkeypatch):
    projeto = _projeto()
    alvo = projeto.edificios[0]
    jp = _principal(qtbot, projeto)

    def exec_cancela(self):
        self.relogio = lambda: AGORA
        self.uso.setText("comercial")
        self.uso.textEdited.emit("comercial")
        return 0
    monkeypatch.setattr(JanelaEdificio, "exec", exec_cancela)
    jp.registro.executar("projeto.edificio")
    assert alvo.modificado_em == "2026-02-20T09:30:00" and alvo.uso == "residencial"
    assert jp.pilha_desfazer.count() == 0

    def exec_so_projeto(self):
        self.relogio = lambda: AGORA
        self.numero.setText("2026-100")
        self.numero.textEdited.emit("2026-100")
        return 1
    monkeypatch.setattr(JanelaEdificio, "exec", exec_so_projeto)
    jp.registro.executar("projeto.edificio")
    # só o número do projeto mudou: o edifício não foi alterado, a data dele fica
    assert projeto.numero == "2026-100" and alvo.modificado_em == "2026-02-20T09:30:00"

    def exec_ok(self):
        self.relogio = lambda: AGORA
        self.uso.setText("comercial")
        self.uso.textEdited.emit("comercial")
        return 1
    monkeypatch.setattr(JanelaEdificio, "exec", exec_ok)
    jp.registro.executar("projeto.edificio")
    assert alvo.uso == "comercial" and alvo.modificado_em == AGORA
    assert alvo.criado_em == "2026-01-10T08:00:00"
    jp.pilha_desfazer.undo()
    assert alvo.modificado_em == "2026-02-20T09:30:00"


def test_gerenciamento_mostra_datas_somente_leitura(qtbot):
    j = _janela(qtbot)
    j.mostrar_aba("Gerenciamento")
    g = j.campos_gerenciamento
    assert g["criado"].text() == "10/01/2026 08:00:00" and g["alterado"].text() == "20/02/2026 09:30:00"
    assert g["criado"].isReadOnly() and g["alterado"].isReadOnly()


# --- componente do corte ------------------------------------------------------------------
def test_corte_desenha_nivel_de_altura_zero_e_agrupa_titulo(qtbot):
    corte = CorteEsquematico()
    qtbot.addWidget(corte)
    corte.resize(320, 400)
    corte.definir_niveis([NivelCorte("t", "Térreo", 0.0, 3.0), NivelCorte("f", "Fundação", 0.0, 0.0),
                          NivelCorte("c", "Cobertura", 3.0, 3.0)])
    assert [n.chave for n in corte.niveis()] == ["f", "t", "c"] and corte.ignorados() == 0
    assert corte.nivel_da_cota_em(corte.y_da_cota(0.0)).chave == "t"     # mesma cota: o de altura não nula
    assert corte.chave_em(corte.y_da_cota(1.5)) == "t"
    recebidos = []
    corte.cotaClicada.connect(lambda chave, rep: recebidos.append((chave, rep)))
    qtbot.mouseClick(corte, Qt.MouseButton.LeftButton, pos=QPoint(int(corte.x_coluna_cotas()), int(corte.y_da_cota(3.0))))
    assert recebidos == [("c", 1)]
    corte.grab()                                                          # desenha sem erro
