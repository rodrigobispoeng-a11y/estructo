"""C.9.5 (tela): grupo "Avaliação técnica de projeto e vida útil" na aba Gerais da janela Dados do
edifício — classe de consequência, responsável e dispensa da ATP, vida útil de projeto.

Decisão do Eng. Rodrigo de 05/11/2026 (ROADMAP C.9.5; NBR 6118:2023/Em1:2026 5.3, tabela 5.1 e 6.2.4).
As regras (dispensa só em CC1/CC2, padrões CC3 e 50 anos) vêm do domínio
(`estructo.normas.consequencia_6118`); aqui se confere que a tela as mostra e grava num passo."""
from dataclasses import fields

from PySide6.QtGui import QUndoStack

from estructo.modelo import PERFIL_NORMA_2014, PERFIS_NORMA, Edificio, Obra, Pavimento, Projeto
from estructo.normas.consequencia_6118 import CC1, CC2, CC3, ESCOPO_ATP, RESUMO_CASOS_TIPICOS
from estructo_ui.janelas.edificio import (
    AVISO_ATP_2014, AVISO_DISPENSA_DESMARCADA, CAMPOS_EDITADOS, AplicarDadosEdificio, JanelaEdificio,
)

AGORA = "2026-11-05T16:00:00"
ANTES = "2026-02-20T09:30:00"


def _edificio(**kw) -> Edificio:
    return Edificio("Torre", "residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")],
                    criado_em="2026-01-10T08:00:00", modificado_em=ANTES, **kw)


def _janela(qtbot, edificio=None, norma=PERFIS_NORMA[0]) -> JanelaEdificio:
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[edificio or _edificio()], norma=norma)
    j = JanelaEdificio(projeto.edificios[0], projeto=projeto)
    qtbot.addWidget(j)
    j.resize(1366, 768)
    j.show()
    j.mostrar_aba("Gerais")
    return j


def _classe(j: JanelaEdificio, classe: str) -> None:
    """Escolha do usuário na lista (o sinal `activated` só vem de interação)."""
    j.classe.setCurrentIndex(j.classe.findData(classe))
    j.classe.activated.emit(j.classe.currentIndex())


def _texto(j: JanelaEdificio, campo, texto: str) -> None:
    campo.setText(texto)
    campo.textEdited.emit(texto)


def _norma(j: JanelaEdificio, norma: str) -> None:
    j.norma.setCurrentText(norma)
    j.norma.activated.emit(j.norma.currentIndex())


def _gravar(j: JanelaEdificio, pilha: QUndoStack) -> None:
    projeto = j.projeto
    pilha.push(AplicarDadosEdificio(projeto, j.original, j.edificio_para_gravar(AGORA), j.norma_escolhida()))


# --- 1. padrões e textos do domínio ------------------------------------------------------------
def test_padroes_do_edificio_novo(qtbot):
    j = _janela(qtbot)
    assert j.classe_escolhida() == CC3 and j.classe.currentText().startswith("CC3")
    # revisão de texto do D.4: o resumo da classe e a nota "adote CC3" saíram da tela para o ⓘ da classe
    assert j.ajuda_classe.texto().startswith(RESUMO_CASOS_TIPICOS[CC3])
    assert ESCOPO_ATP[CC3] in j.escopo_atp.text()
    assert "adote CC3" in j.ajuda_classe.texto() and "5.3.3" in j.ajuda_classe.texto()
    assert j.atp_responsavel.text() == "" and not j.atp_dispensada.isChecked()
    # CC3: a dispensa não existe (5.3.5); justificativa só com a dispensa marcada
    assert not j.atp_dispensada.isEnabled() and not j.atp_justificativa.isEnabled()
    assert j.vida_util.value() == 50 and j.vida_util.suffix().strip() == "anos"
    assert not j.aviso_vida.isVisible() and not j.aviso_justificativa.isVisible()
    assert not j.aviso_dispensa.isVisible() and not j.faixa_atp_2014.isVisible()
    assert j.campos_atp.isEnabled()
    assert not j.alterado()


def test_resumo_e_escopo_acompanham_a_classe(qtbot):
    j = _janela(qtbot)
    for classe in (CC1, CC2, CC3):
        _classe(j, classe)
        assert j.ajuda_classe.texto().startswith(RESUMO_CASOS_TIPICOS[classe])   # revisão de texto do D.4: ⓘ
        assert ESCOPO_ATP[classe] in j.escopo_atp.text()
        assert j.atp_dispensada.isEnabled() == (classe != CC3)


# --- 2. dispensa, justificativa e troca para CC3 ----------------------------------------------
def test_justificativa_obrigatoria_com_dispensa(qtbot):
    j = _janela(qtbot)
    _classe(j, CC2)
    j.atp_dispensada.setChecked(True)
    assert j.atp_justificativa.isEnabled()
    assert j.justificativa_pendente()
    assert j.aviso_justificativa.isVisible()
    assert j.atp_justificativa.property("estado") == "invalido"
    assert not j.barra.botao_aplicar.isEnabled()
    assert "justificativa" in j.barra.motivo.text().lower()
    assert "5.3.5" in j.pendencias.text()          # pendência do domínio na linha de pendências
    _texto(j, j.atp_justificativa, "Acordo assinado em 05/11/2026")
    assert not j.justificativa_pendente() and not j.aviso_justificativa.isVisible()
    assert j.atp_justificativa.property("estado") == ""
    assert j.barra.botao_aplicar.isEnabled()
    assert j.pendencias.text() == "Sem pendências neste edifício."


def test_troca_para_cc3_com_dispensa_desmarca_e_avisa(qtbot):
    j = _janela(qtbot)
    _classe(j, CC2)
    j.atp_dispensada.setChecked(True)
    _texto(j, j.atp_justificativa, "Acordo X")
    _classe(j, CC3)
    assert not j.atp_dispensada.isChecked() and not j.atp_dispensada.isEnabled()
    assert j.aviso_dispensa.isVisible()
    assert j.aviso_dispensa.texto.text() == AVISO_DISPENSA_DESMARCADA
    assert j.aviso_dispensa.property("aviso") == "ambar"          # cor + ícone + texto
    assert len(j.aviso_dispensa.findChildren(type(j.aviso_dispensa.texto))) == 2   # ícone e texto
    e = j.edificio()
    assert e.classe_consequencia == CC3 and e.atp_dispensada is False
    assert e.atp_justificativa_dispensa == "Acordo X"              # texto não se perde
    # voltar a marcar (em CC2) esconde o aviso
    _classe(j, CC2)
    j.atp_dispensada.setChecked(True)
    assert not j.aviso_dispensa.isVisible()


def test_arquivo_com_dispensa_em_cc3_nao_muda_sozinho(qtbot):
    """Arquivo inválido (CC3 + dispensa): a tela não altera o valor ao abrir; mostra a pendência e
    deixa a caixa habilitada para o usuário desmarcar."""
    j = _janela(qtbot, _edificio(classe_consequencia=CC3, atp_dispensada=True, atp_justificativa_dispensa="x"))
    assert j.atp_dispensada.isChecked() and j.atp_dispensada.isEnabled()
    assert "CC3" in j.pendencias.text() and "5.3.5" in j.pendencias.text()
    assert not j.alterado()
    j.atp_dispensada.setChecked(False)
    assert not j.atp_dispensada.isEnabled()


# --- 3. vida útil ---------------------------------------------------------------------------
def test_vida_util_diferente_de_50_avisa(qtbot):
    j = _janela(qtbot)
    j.vida_util.setValue(60)
    assert j.aviso_vida.isVisible()
    assert j.aviso_vida.property("aviso") == "ambar"
    assert "60 anos" in j.aviso_vida.texto.text() and "6.2.4" in j.aviso_vida.texto.text()
    assert j.edificio().vida_util_projeto_anos == 60
    assert isinstance(j.edificio().vida_util_projeto_anos, int)
    assert j.barra.botao_aplicar.isEnabled()          # aviso não impede gravar
    j.vida_util.setValue(50)
    assert not j.aviso_vida.isVisible()


def test_vida_util_invalida_do_arquivo_preservada_ate_editar(qtbot):
    j = _janela(qtbot, _edificio(vida_util_projeto_anos=0))
    assert j.edificio().vida_util_projeto_anos == 0
    assert "vida útil" in j.pendencias.text().lower()
    j.vida_util.setValue(75)
    assert j.edificio().vida_util_projeto_anos == 75


# --- 4. perfil 2014 -------------------------------------------------------------------------
def test_perfil_2014_desabilita_e_preserva(qtbot):
    j = _janela(qtbot)
    _classe(j, CC2)
    _texto(j, j.atp_responsavel, "Eng. Avaliador")
    j.vida_util.setValue(60)
    _norma(j, PERFIL_NORMA_2014)
    assert j.faixa_atp_2014.isVisible() and j.faixa_atp_2014.texto.text() == AVISO_ATP_2014
    assert "não se aplica" in AVISO_ATP_2014.lower()
    assert not j.campos_atp.isEnabled()
    assert not j.aviso_vida.isVisible()               # regra do 6.2.4 não vale em 2014
    e = j.edificio()
    assert (e.classe_consequencia, e.atp_responsavel, e.vida_util_projeto_anos) == (CC2, "Eng. Avaliador", 60)
    # volta ao 2026: tudo como estava
    _norma(j, PERFIS_NORMA[0])
    assert j.campos_atp.isEnabled() and not j.faixa_atp_2014.isVisible() and j.aviso_vida.isVisible()


def test_perfil_2014_nao_exige_justificativa(qtbot):
    j = _janela(qtbot, _edificio(classe_consequencia=CC2, atp_dispensada=True), norma=PERFIL_NORMA_2014)
    assert j.faixa_atp_2014.isVisible()
    assert not j.justificativa_pendente() and not j.aviso_justificativa.isVisible()
    assert "5.3.5" not in j.pendencias.text()
    _texto(j, j.nome, "Torre B")
    assert j.barra.botao_aplicar.isEnabled()
    assert j.edificio().atp_dispensada is True


# --- 5. gravar e desfazer em um passo; preservação ------------------------------------------
def test_campos_c95_em_campos_editados():
    for nome in ("classe_consequencia", "atp_responsavel", "atp_dispensada", "atp_justificativa_dispensa",
                 "vida_util_projeto_anos"):
        assert nome in CAMPOS_EDITADOS


def test_gravar_e_desfazer_em_um_passo(qtbot):
    j = _janela(qtbot)
    alvo = j.original
    antes = {f.name: getattr(alvo, f.name) for f in fields(Edificio)}
    _classe(j, CC1)
    _texto(j, j.atp_responsavel, "Eng. Avaliador, CREA 000000")
    j.atp_dispensada.setChecked(True)
    _texto(j, j.atp_justificativa, "Acordo assinado")
    j.vida_util.setValue(70)
    _norma(j, PERFIL_NORMA_2014)
    assert j.barra.botao_aplicar.isEnabled()
    pilha = QUndoStack()
    _gravar(j, pilha)
    assert pilha.count() == 1
    assert (alvo.classe_consequencia, alvo.atp_responsavel, alvo.atp_dispensada, alvo.atp_justificativa_dispensa,
            alvo.vida_util_projeto_anos) == (CC1, "Eng. Avaliador, CREA 000000", True, "Acordo assinado", 70)
    assert alvo.modificado_em == AGORA
    assert j.projeto.norma == PERFIL_NORMA_2014
    pilha.undo()
    assert {f.name: getattr(alvo, f.name) for f in fields(Edificio)} == antes
    assert j.projeto.norma == PERFIS_NORMA[0]
    pilha.redo()
    assert alvo.vida_util_projeto_anos == 70 and alvo.classe_consequencia == CC1


def test_so_campo_c95_alterado_atualiza_modificado_em(qtbot):
    j = _janela(qtbot)
    _texto(j, j.atp_responsavel, "Eng. Avaliador")
    assert j.edificio_alterado() and j.alterado()
    assert j.edificio_para_gravar(AGORA).modificado_em == AGORA


def test_sem_alteracao_preserva_valores_e_data(qtbot):
    e = _edificio(classe_consequencia=CC2, atp_responsavel="Fulano", atp_dispensada=True,
                  atp_justificativa_dispensa="Acordo", vida_util_projeto_anos=60)
    j = _janela(qtbot, e)
    assert not j.edificio_alterado()
    g = j.edificio_para_gravar(AGORA)
    assert g.modificado_em == ANTES
    assert (g.classe_consequencia, g.atp_responsavel, g.atp_dispensada, g.atp_justificativa_dispensa,
            g.vida_util_projeto_anos) == (CC2, "Fulano", True, "Acordo", 60)


def test_classe_desconhecida_preservada_ate_escolher(qtbot):
    j = _janela(qtbot, _edificio(classe_consequencia="CC9"))
    assert j.classe_escolhida() == "CC9"
    assert "desconhecida" in j.ajuda_classe.texto()                  # revisão de texto do D.4: ⓘ da classe
    assert "CC9" in j.pendencias.text()
    assert not j.edificio_alterado()
    _classe(j, CC3)
    assert j.edificio().classe_consequencia == CC3
