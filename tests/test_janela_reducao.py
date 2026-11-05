"""C.13.2: janela "Redução de sobrecarga" aberta pela aba Cargas da janela Dados do edifício.

A tela só exibe o que `estructo.cargas.reducao_sobrecarga` calcula: o quadro é comparado com
`reducao_por_ocorrencia` do domínio. Percentual em % no domínio e na tela (sem conversão).
"""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from estructo import unidades as u
from estructo.cargas.reducao_sobrecarga import reducao_por_ocorrencia
from estructo.modelo import (
    TIPOS_EXCLUIDOS_REDUCAO_PADRAO, Edificio, LinhaReducao, Obra, Pavimento, Projeto, ReducaoSobrecarga,
)
from estructo.normas.reducao_6120 import ORIGEM_DESATIVADA, ORIGEM_MODELO_1980, tabela_modelo_1980
from estructo_ui.janelas.edificio import CAMPOS_EDITADOS, AplicarDadosEdificio, JanelaEdificio
from estructo_ui.janelas.reducao import (
    AVISO_MODELO_CARREGADO, COLUNAS_QUADRO, FAIXA_PADRAO, JanelaReducao, resumo_reducao,
)

CONFERIDO = "conferido pelo usuário (exemplo)"


def _edificio(reducao: ReducaoSobrecarga | None = None) -> Edificio:
    # Fundação 0,00 (h 0); Térreo 0,00 (h 3,00); Tipo ×10 a partir de 3,00 (h 2,88); Cobertura 31,80
    e = Edificio("Torre", "residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=10), Pavimento("Cobertura", 31.80, 3.0, "Cobertura")])
    if reducao is not None:
        e.reducao_sobrecarga = reducao
    return e


def _reducao_conferida() -> ReducaoSobrecarga:
    return ReducaoSobrecarga(True, [LinhaReducao(l.pisos, l.percentual, CONFERIDO) for l in tabela_modelo_1980()])


def _janela(qtbot, reducao=None) -> JanelaReducao:
    j = JanelaReducao(_edificio(reducao))
    qtbot.addWidget(j)
    j.show()
    return j


def _celula(tabela, chave: str, linha: int, texto: str) -> None:
    modelo = tabela.modelo
    k = next(i for i, c in enumerate(modelo.colunas) if c.chave == chave)
    modelo.setData(modelo.index(linha, k), texto)


def _textos(tabela, coluna: int) -> list[str]:
    return [tabela.item(r, coluna).text() for r in range(tabela.rowCount())]


def _item_pavimento(j: JanelaReducao, nome: str):
    lista = j.lista_pavimentos
    return next(lista.item(k) for k in range(lista.count()) if lista.item(k).text().startswith(nome + " "))


# --- abertura, padrão e gravação ------------------------------------------------------------
def test_botao_da_aba_cargas_abre_a_janela_sobre_a_copia_de_trabalho(qtbot, monkeypatch):
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[_edificio()])
    j = JanelaEdificio(projeto.edificios[0], projeto=projeto)
    qtbot.addWidget(j)
    j.mostrar_aba("Cargas")
    botao = j.botoes_cargas["reducao"]
    assert botao.isEnabled() and botao.text() == "Definir redução…"
    assert j.resumo_reducao.text().startswith("Redução desligada (0 %, padrão conservador); tabela vazia")
    assert not j.icone_reducao.pixmap().isNull()          # estado com ícone além do texto
    j.nome.setText("Torre Nova")                          # ainda não gravado: a janela já vê
    vistos = {}

    def exec_cancela(self):
        vistos["titulo"] = self.windowTitle()
        vistos["pavimentos"] = self.lista_pavimentos.count()
        return 0
    monkeypatch.setattr(JanelaReducao, "exec", exec_cancela)
    botao.click()
    assert vistos == {"titulo": "Redução de sobrecarga (NBR 6120) — Torre Nova", "pavimentos": 4}
    assert j.edificio().reducao_sobrecarga == ReducaoSobrecarga()   # Cancelar não muda nada


def test_padrao_desligado_com_faixa_permanente(qtbot):
    j = _janela(qtbot)
    assert not j.ativar.isChecked() and j.ativar.text() == "Aplicar redução"
    assert j.faixa_padrao.isVisible() and "D-12" in FAIXA_PADRAO and "desligada (0 %)" in FAIXA_PADRAO
    assert not j.faixa_padrao.findChildren(QLabel)[0].pixmap().isNull()   # ícone na faixa, além do texto
    assert j.tabela.modelo.rowCount() == 0
    assert {t for t, c in j.caixas_tipo.items() if c.isChecked()} == set(TIPOS_EXCLUIDOS_REDUCAO_PADRAO)
    assert "Fundação" not in j.caixas_tipo                 # nunca é piso
    assert not j.alterado() and not j.barra.botao_aplicar.isEnabled()
    # quadro mostra o domínio: tudo 0 % e α 1 com a origem da redução desativada
    assert j.resultados_visiveis
    assert set(_textos(j.quadro, 4)) == {u.formatar_numero(0.0, 1)}
    assert set(_textos(j.quadro, 6)) == {ORIGEM_DESATIVADA}
    assert "desligada" in j.estado.text() and not j.estado_icone.pixmap().isNull()


def test_carregar_modelo_nao_liga_e_mostra_aviso(qtbot):
    j = _janela(qtbot)
    assert not j.aviso_modelo.isVisible()
    j.botao_modelo.click()
    assert not j.ativar.isChecked()
    assert j.aviso_modelo.isVisible() and "NÃO foi ligada" in AVISO_MODELO_CARREGADO
    r = j.reducao()
    assert r.ativada is False
    assert [(l.pisos, l.percentual, l.origem) for l in r.tabela] == [
        (l.pisos, l.percentual, l.origem) for l in tabela_modelo_1980()]
    assert all(isinstance(l.pisos, int) for l in r.tabela)
    assert set(_textos(j.quadro, 4)) == {u.formatar_numero(0.0, 1)}   # desligada: nada reduz
    # ligar com o modelo: aviso do domínio (valores não conferidos na 2019), sem bloquear
    j.ativar.setChecked(True)
    textos = [j.pendencias.item(k).text() for k in range(j.pendencias.count())]
    assert any(t.startswith("Aviso: ") and "não conferidos na NBR 6120:2019" in t for t in textos)
    assert j.barra.botao_aplicar.isEnabled() and j.resultados_visiveis
    assert any(t.endswith(ORIGEM_MODELO_1980) for t in _textos(j.quadro, 6))


def test_editar_gravar_e_desfazer_em_um_passo(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[_edificio()])
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(projeto)
    tipo_id = projeto.edificios[0].pavimentos[2].id

    def reducao_ok(self):
        self.botao_modelo.click()
        for k in range(4):
            _celula(self.tabela, "origem", k, CONFERIDO)
        self.ativar.setChecked(True)
        self.caixas_tipo["Térreo"].setChecked(False)
        _item_pavimento(self, "Tipo").setCheckState(Qt.CheckState.Checked)
        assert self.barra.botao_aplicar.isEnabled()
        return 1

    def edificio_ok(self):
        assert not self.barra.botao_aplicar.isEnabled()
        assert self.editar_reducao()
        assert self.barra.botao_aplicar.isEnabled()
        assert "alterado, grava com o OK" in self.resumo_reducao.text()
        assert self.resumo_reducao.text().startswith("Redução ligada")
        return 1
    monkeypatch.setattr(JanelaReducao, "exec", reducao_ok)
    monkeypatch.setattr(JanelaEdificio, "exec", edificio_ok)
    jp.registro.executar("projeto.edificio")
    r = projeto.edificios[0].reducao_sobrecarga
    assert r.ativada is True
    assert [(l.pisos, l.percentual, l.origem) for l in r.tabela] == [
        (1, 0.0, CONFERIDO), (4, 20.0, CONFERIDO), (5, 40.0, CONFERIDO), (6, 60.0, CONFERIDO)]
    assert r.tipos_excluidos == ["Cobertura", "Outro"] and r.pavimentos_excluidos == [tipo_id]
    assert jp.pilha_desfazer.count() == 1          # redução e edifício num único passo
    jp.pilha_desfazer.undo()
    assert projeto.edificios[0].reducao_sobrecarga == ReducaoSobrecarga()
    jp.pilha_desfazer.redo()
    assert projeto.edificios[0].reducao_sobrecarga == r


def test_aplicar_dados_edificio_leva_a_reducao(qtbot):
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[_edificio()])
    alvo = projeto.edificios[0]
    j = JanelaEdificio(alvo, projeto=projeto)
    qtbot.addWidget(j)
    assert "reducao_sobrecarga" in CAMPOS_EDITADOS
    r = _reducao_conferida()
    j._reducao = r
    assert j.edificio_alterado() and j.edificio().reducao_sobrecarga == r
    cmd = AplicarDadosEdificio(projeto, alvo, j.edificio())
    cmd.redo()
    assert alvo.reducao_sobrecarga == r
    cmd.undo()
    assert alvo.reducao_sobrecarga == ReducaoSobrecarga()


# --- quadro ---------------------------------------------------------------------------------
def test_quadro_igual_ao_dominio(qtbot):
    r = _reducao_conferida()
    j = _janela(qtbot, r)
    dominio = list(reversed(reducao_por_ocorrencia(_edificio(r))))   # tela: de cima para baixo
    t = j.quadro
    assert [t.horizontalHeaderItem(k).text() for k in range(len(COLUNAS_QUADRO))] == list(COLUNAS_QUADRO)
    assert t.rowCount() == len(dominio) == 13
    assert _textos(t, 0) == [o.nome for o in dominio]
    assert _textos(t, 3) == [str(o.n_pisos) for o in dominio]
    assert _textos(t, 4) == [u.formatar_numero(o.percentual, 1) for o in dominio]
    assert _textos(t, 5) == [u.formatar_numero(o.multiplicador, 3) for o in dominio]
    assert _textos(t, 6) == [o.origem for o in dominio]
    assert [t.item(k, 2).toolTip() for k in range(t.rowCount())] == [", ".join(o.contribuintes) for o in dominio]
    assert [t.item(k, 0).toolTip() for k in range(t.rowCount())] == [
        "Pisos que atuam: " + (", ".join(o.pisos_atuantes) or "nenhum") for o in dominio]
    # conferência à mão do exemplo: sob o Tipo 1 atuam os 10 Tipo (Cobertura excluída) → 60 %, α 0,4
    tipo1 = dominio[[o.nome for o in dominio].index("Tipo 1")]
    assert (tipo1.n_pisos, tipo1.percentual) == (10, 60.0)
    linha = _textos(t, 0).index("Tipo 1")
    assert (t.item(linha, 4).text(), t.item(linha, 5).text()) == ("60,0", "0,400")
    assert t.item(linha, 2).text() == "Tipo 1 … Tipo 10 (10)"


def test_exclusoes_mudam_o_quadro_pelo_dominio(qtbot):
    j = _janela(qtbot, _reducao_conferida())
    _item_pavimento(j, "Tipo").setCheckState(Qt.CheckState.Checked)
    assert "(tipo já excluído)" not in _item_pavimento(j, "Tipo").text()
    assert set(_textos(j.quadro, 3)) == {"0"}            # nenhum piso conta
    _item_pavimento(j, "Tipo").setCheckState(Qt.CheckState.Unchecked)
    j.caixas_tipo["Tipo"].setChecked(True)
    assert "(tipo já excluído)" in _item_pavimento(j, "Tipo").text()
    assert j.reducao().tipos_excluidos == ["Térreo", "Tipo", "Cobertura", "Outro"]   # ordem de TIPOS_PAVIMENTO
    assert _textos(j.quadro, 3) == [str(o.n_pisos) for o in
                                    reversed(reducao_por_ocorrencia(j.edificio_com_reducao()))]
    assert "(não é piso)" in _item_pavimento(j, "Fundação").text()


# --- validação ------------------------------------------------------------------------------
def test_linha_sem_origem_bloqueia(qtbot):
    j = _janela(qtbot, _reducao_conferida())
    _celula(j.tabela, "origem", 1, "")
    assert not j.barra.botao_aplicar.isEnabled()
    assert "Corrija" in j.barra.motivo.text()
    textos = [j.pendencias.item(k).text() for k in range(j.pendencias.count())]
    assert any(t.startswith("Erro: ") and "linha 2: informe a origem" in t for t in textos)
    assert not j.resultados_visiveis and j.sem_resultados.isVisible() and not j.quadro.isVisible()
    _celula(j.tabela, "origem", 1, "decisão do projetista (exemplo)")
    assert j.barra.botao_aplicar.isEnabled() and j.resultados_visiveis


def test_linha_nova_sem_origem_e_modelo_alterado_bloqueiam(qtbot):
    j = _janela(qtbot)
    j.botao_adicionar.click()
    assert j.reducao().tabela == [LinhaReducao(1, 0.0, "")]
    assert not j.barra.botao_aplicar.isEnabled()
    j.botao_modelo.click()
    _celula(j.tabela, "percentual", 1, "25")             # mantém a origem do modelo: erro do domínio
    textos = [j.pendencias.item(k).text() for k in range(j.pendencias.count())]
    assert any("mantém a origem do modelo" in t for t in textos)
    assert not j.barra.botao_aplicar.isEnabled()


def test_celula_invalida_bloqueia(qtbot):
    j = _janela(qtbot, _reducao_conferida())
    _celula(j.tabela, "percentual", 0, "120")
    assert not j.tabela.valido() and not j.barra.botao_aplicar.isEnabled()
    assert not j.resultados_visiveis


def test_remover_linha(qtbot):
    j = _janela(qtbot, _reducao_conferida())
    j.tabela.selectRow(3)
    j.botao_remover.click()
    assert [l.pisos for l in j.reducao().tabela] == [1, 4, 5]
    j.botao_adicionar.click()
    assert j.reducao().tabela[-1] == LinhaReducao(6, 0.0, "")


# --- preservação ----------------------------------------------------------------------------
def test_sem_alteracao_devolve_a_mesma_reducao(qtbot):
    r = _reducao_conferida()
    r.tipos_excluidos = ["Outro", "Fundação", "Cobertura"]   # ordem e tipo sem checkbox preservados
    j = _janela(qtbot, r)
    assert j.reducao() == r and not j.alterado() and not j.barra.botao_aplicar.isEnabled()
    j.caixas_tipo["Tipo"].setChecked(True)
    assert j.reducao().tipos_excluidos == ["Fundação", "Tipo", "Cobertura", "Outro"]
    j.caixas_tipo["Tipo"].setChecked(False)
    assert j.reducao() == r


def test_reducao_preservada_ao_editar_outra_coisa_no_edificio(qtbot):
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[_edificio(_reducao_conferida())])
    alvo = projeto.edificios[0]
    j = JanelaEdificio(alvo, projeto=projeto)
    qtbot.addWidget(j)
    j.uso.setText("comercial")
    j.uso.textEdited.emit("comercial")
    novo = j.edificio()
    assert novo.reducao_sobrecarga == alvo.reducao_sobrecarga
    assert novo.reducao_sobrecarga is not alvo.reducao_sobrecarga
    assert "alterado" not in j.resumo_reducao.text()


def test_pavimento_removido_sai_das_exclusoes(qtbot):
    e = _edificio()
    tipo_id = e.pavimentos[2].id
    e.reducao_sobrecarga.pavimentos_excluidos = [tipo_id, "id-antigo"]   # "id-antigo" já era desconhecido
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[e])
    j = JanelaEdificio(e, projeto=projeto)
    qtbot.addWidget(j)
    assert j.edificio().reducao_sobrecarga.pavimentos_excluidos == [tipo_id, "id-antigo"]
    assert "2 pavimentos excluídos" in j.resumo_reducao.text()
    linha = next(k for k, l in enumerate(j.tabela.modelo.linhas) if l.get("id") == tipo_id)
    j.tabela.modelo.remover_linha(linha)
    assert j.edificio().reducao_sobrecarga.pavimentos_excluidos == ["id-antigo"]
    # correção da revisão do C.13.2: o resumo da aba Cargas acompanha a tabela de pavimentos
    assert "1 pavimento excluído" in j.resumo_reducao.text()
    assert "alterado, grava com o OK" in j.resumo_reducao.text()


def test_pavimento_criado_excluido_e_removido_nao_fica_pendurado(qtbot, monkeypatch):
    # correção da revisão do C.13.2: um pavimento criado nesta janela, excluído na redução e depois
    # removido sai da lista (só fica id atual ou que já era desconhecido no original)
    e = _edificio()
    e.reducao_sobrecarga.pavimentos_excluidos = ["id-antigo"]
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[e])
    j = JanelaEdificio(e, projeto=projeto)
    qtbot.addWidget(j)
    j.tabela.selectRow(0)
    j.botao_adicionar.click()                                   # "Adicionar acima"
    novo_id = next(l["id"] for l in j.tabela.modelo.linhas if l.get("id") not in {p.id for p in e.pavimentos})
    nome = next(l["nome"] for l in j.tabela.modelo.linhas if l.get("id") == novo_id)

    def exclui_o_novo(self):                                     # a janela de redução já vê o pavimento novo
        _item_pavimento(self, nome).setCheckState(Qt.CheckState.Checked)
        return 1
    monkeypatch.setattr(JanelaReducao, "exec", exclui_o_novo)
    assert j.editar_reducao()
    assert sorted(j.edificio().reducao_sobrecarga.pavimentos_excluidos) == sorted(["id-antigo", novo_id])
    assert "2 pavimentos excluídos" in j.resumo_reducao.text()
    linha = next(k for k, l in enumerate(j.tabela.modelo.linhas) if l.get("id") == novo_id)
    j.tabela.modelo.remover_linha(linha)
    assert j.edificio().reducao_sobrecarga.pavimentos_excluidos == ["id-antigo"]
    assert "1 pavimento excluído" in j.resumo_reducao.text()


def test_id_desconhecido_aparece_para_desmarcar(qtbot):
    r = ReducaoSobrecarga(pavimentos_excluidos=["id-antigo"])
    j = _janela(qtbot, r)
    item = j.lista_pavimentos.item(j.lista_pavimentos.count() - 1)
    assert item.text().startswith("Pavimento não encontrado") and item.checkState() == Qt.CheckState.Checked
    assert not j.barra.botao_aplicar.isEnabled() and not j.resultados_visiveis
    item.setCheckState(Qt.CheckState.Unchecked)
    assert j.reducao().pavimentos_excluidos == [] and j.barra.botao_aplicar.isEnabled()


def test_cancelar_nao_muda_a_reducao(qtbot, monkeypatch):
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[_edificio(_reducao_conferida())])
    j = JanelaEdificio(projeto.edificios[0], projeto=projeto)
    qtbot.addWidget(j)

    def exec_cancela(self):
        self.ativar.setChecked(False)
        return 0
    monkeypatch.setattr(JanelaReducao, "exec", exec_cancela)
    assert not j.editar_reducao()
    assert j.edificio().reducao_sobrecarga.ativada is True and not j.edificio_alterado()


def test_resumo_reducao():
    assert resumo_reducao(ReducaoSobrecarga()) == ("Redução desligada (0 %, padrão conservador); tabela vazia; "
                                                    "tipos excluídos: Térreo, Cobertura, Outro.")
    r = ReducaoSobrecarga(True, pavimentos_excluidos=["a"])
    r.carregar_modelo_1980()
    assert resumo_reducao(r) == ("Redução ligada; tabela com 4 linhas (4 do modelo da 1980, a conferir); "
                                 "tipos excluídos: Térreo, Cobertura, Outro; 1 pavimento excluído.")
