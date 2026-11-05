"""Dados do edifício (ENT-02, ENT-03), itens C.3 e C.9.2.

Janela larga em duas partes, aberta para editar um edifício ou ao criar um novo:
- à esquerda, fixo em todas as abas, o corte esquemático (`estructo_ui.widgets.corte_esquematico`,
  desenho provisório até o modelo do Eng. Rodrigo), com zoom; destaca o pavimento selecionado
  quando a aba Pavimentos está ativa, e o clique nele seleciona o pavimento;
- à direita, as abas: Gerais (identificação, dados da obra só leitura, norma em uso, tipo de
  estrutura), Modelo (IV/VI só registrado; corpos e juntas), Pavimentos (tabela e instâncias),
  Materiais (editor do C.4), Cobrimentos e incêndio (editor do C.6), Cargas (editor de vento do
  C.12.2 e redução de sobrecarga do C.13.2, cada um em janela própria), Critérios (resumo por tipo de elemento e
  atalho) e Gerenciamento (leitura).

Norma, número do projeto, materiais, cobrimentos e critérios são do projeto inteiro, e a tela diz
isso. O OK grava tudo num único comando do `QUndoStack` (`AplicarDadosEdificio`). Nenhum cálculo
de engenharia aqui: cotas encadeadas, instâncias e a translação de cotas ("Definir cota", C.9.4)
vêm do domínio.

C.9.4 (decisões do Eng. Rodrigo, 05/11/2026): edifício novo começa com a Fundação de pé-direito
0,00 m (`novo_edificio`); "Definir cota" no corte aplica `Edificio.definir_cota_absoluta` na cópia
de trabalho da janela (a cota é absoluta: Z global do edifício, DUVIDAS D-08); título, descrição,
número do projeto e datas de criação/alteração; o OK que altera o edifício chama
`marcar_alteracao_edificio`.

C.9.5 (decisão do Eng. Rodrigo, 05/11/2026): na aba Gerais, o grupo "Avaliação técnica de projeto e
vida útil" edita a classe de consequência, o responsável e a dispensa da ATP e a vida útil de projeto
(NBR 6118:2023/Em1:2026 5.3, tabela 5.1 e 6.2.4). Resumos e regras vêm de
`estructo.normas.consequencia_6118`; a tela só mostra e impede o estado que o domínio recusa.
No perfil 2014 o grupo fica desabilitado, com faixa, e os valores são preservados.

C.12.2: o botão "Editor de vento…" da aba Cargas abre `JanelaVento` sobre a cópia de trabalho do
edifício; o OK dela devolve o `Vento`, guardado na janela e gravado no edifício pelo OK desta janela
(o mesmo `AplicarDadosEdificio`, um passo de desfazer). Cancelar no editor não muda nada.

C.13.2: o botão "Definir redução…" da aba Cargas abre `JanelaReducao` do mesmo modo (cópia de trabalho,
OK devolve a `ReducaoSobrecarga`, gravada com o OK desta janela no mesmo passo de desfazer). Um
pavimento removido na tabela sai também da lista de pavimentos excluídos da redução.
"""
from __future__ import annotations

import copy
from dataclasses import fields
from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QGroupBox, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QPlainTextEdit, QPushButton, QRadioButton, QScrollArea, QSpinBox, QSplitter, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from estructo import criterios as cr
from estructo import unidades as u
from estructo.modelo import (
    DESCRICOES_MODELO, ERRO, MODELOS_ESTRUTURAIS, PERFIL_NORMA_2014, PERFIS_NORMA, TIPOS_PAVIMENTO,
    CotaInvalida, Corpo, Edificio, Junta, Pavimento, Projeto, ReducaoSobrecarga, marcar_alteracao_edificio,
    novo_edificio, novo_id,
    validar,
)
from estructo.normas.consequencia_6118 import (
    CLASSES_CONSEQUENCIA, ESCOPO_ATP, RESUMO_CASOS_TIPICOS, VIDA_UTIL_PROJETO_PADRAO_ANOS, atp_pode_ser_dispensada,
)
from estructo_ui.entrada import BarraAplicarCancelar, CampoNumerico, Coluna, TabelaEditavel
from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.janelas.criterios import AVISO_2014, SubstituirCriterios
from estructo_ui.janelas.durabilidade import EditorDurabilidade, SubstituirDurabilidade
from estructo_ui.janelas.materiais import EditorMateriais, SubstituirMateriais
from estructo_ui.janelas.reducao import JanelaReducao, resumo_reducao
from estructo_ui.janelas.vento import JanelaVento, resumo_vento
from estructo_ui.ribbon import COMANDO_CRITERIOS_POR_TIPO
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone
from estructo_ui.widgets.corte_esquematico import TEXTO_COTA_ABSOLUTA, NivelCorte, PainelCorte, formatar_cota

COLUNAS_PAVIMENTOS = [
    Coluna("nome", "Pavimento", obrigatorio=True),
    Coluna("tipo", "Tipo", opcoes=TIPOS_PAVIMENTO),
    Coluna("cota", "Cota N.O", grandeza="comprimento", casas=3, obrigatorio=True),
    # altura ≥ 0 na tabela; zero só vale para o tipo Fundação, regra do domínio (C.9.3) mostrada nas pendências
    Coluna("altura", "Altura", grandeza="comprimento", casas=3, minimo=0.0, obrigatorio=True),
    Coluna("repeticoes", "Repetições", grandeza="adimensional", casas=0, minimo=1, obrigatorio=True),
]
COLUNAS_CORPOS = [Coluna("nome", "Corpo", obrigatorio=True)]
ABAS_EDIFICIO = ("Gerais", "Modelo", "Pavimentos", "Materiais", "Cobrimentos e incêndio", "Cargas", "Critérios",
                 "Gerenciamento")
TIPO_ESTRUTURA = "Concreto armado e protendido (único escopo do Estructo)."
COLUNAS_RESUMO_CRITERIOS = ("Tipo de elemento", "Critérios no catálogo", "Sobrescritas do escritório",
                            "Sobrescritas do edifício/pavimentos")
ROTULO_MODELO = {"IV": "Modelo IV — grelhas dos pavimentos + pórtico espacial",
                 "VI": "Modelo VI — lajes no modelo global"}
AVISO_MODELO = ("Análise ainda não implementada: a escolha só fica registrada no edifício. "
                "Padrão Modelo IV (hipótese, DUVIDAS D-05).")
AVISO_NORMA_PROJETO = "A norma vale para o projeto inteiro: todos os edifícios, critérios e cobrimentos."
AVISO_MATERIAIS_PROJETO = ("Os materiais valem para o projeto inteiro: a lista é a mesma em todos os edifícios "
                           "(alterar aqui muda o projeto, não só este edifício).")
AVISO_DURABILIDADE_PROJETO = ("Durabilidade e incêndio valem para o projeto inteiro: regiões e TRRF são os mesmos "
                              "em todos os edifícios.")
AVISO_NUMERO_PROJETO = "O número do projeto vale para o projeto inteiro: é o mesmo em todos os edifícios."
# campos do Edificio que a janela edita; os demais (id, datas, campos futuros) passam do original intactos
CAMPOS_EDITADOS = ("nome", "uso", "titulo", "descricao", "pavimentos", "corpos", "juntas", "modelo_estrutural",
                   "classe_consequencia", "atp_responsavel", "atp_dispensada", "atp_justificativa_dispensa",
                   "vida_util_projeto_anos", "vento", "reducao_sobrecarga")
# C.9.5: textos da tela (os resumos normativos vêm do domínio, consequencia_6118)
TITULO_GRUPO_ATP = "Avaliação técnica de projeto e vida útil"
NOTA_DUVIDA_CC3 = "Na dúvida sobre a classe, adote CC3 (NBR 6118:2023/Em1:2026, 5.3.3)."
ROTULO_DISPENSA = "ATP dispensada por acordo formalizado (só CC1 e CC2, 5.3.5)"
AVISO_DISPENSA_DESMARCADA = ("Dispensa da ATP desmarcada: na CC3 a avaliação técnica de projeto é obrigatória "
                             "(NBR 6118:2023/Em1:2026, 5.3.5). A justificativa escrita continua guardada.")
AVISO_JUSTIFICATIVA = ("Justificativa obrigatória: registre o acordo entre projetista e contratante que dispensa "
                       "a ATP (5.3.5).")
AVISO_ATP_2014 = ("Não se aplica ao perfil NBR 6118:2014 (só validação): classe de consequência, ATP e vida útil de "
                  "projeto são da NBR 6118:2023/Em1:2026. Os valores ficam guardados no edifício.")
VIDA_UTIL_MAXIMA_ANOS = 500   # limite só do campo (digitação); o domínio exige inteiro > 0


def aviso_vida_util(anos: int) -> str:
    return (f"Vida útil de projeto de {anos} anos, diferente de {VIDA_UTIL_PROJETO_PADRAO_ANOS}: os procedimentos "
            f"da norma consideram {VIDA_UTIL_PROJETO_PADRAO_ANOS} anos (NBR 6118:2023/Em1:2026, 6.2.4). "
            "Confira durabilidade e cobrimentos com o contratante.")


def rotulo_classe(classe: str) -> str:
    """"CC2 — consequência média": código e a primeira frase do resumo do domínio."""
    resumo = RESUMO_CASOS_TIPICOS.get(classe)
    return f"{classe} — {resumo.split('.')[0].lower()}" if resumo else f"{classe} (desconhecida)"


def formatar_data_hora(iso: str) -> str:
    """ISO 8601 do domínio → dd/mm/aaaa hh:mm:ss para leitura; vazio → "—"; fora do formato, como está."""
    if not iso:
        return "—"
    try:
        return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M:%S")
    except ValueError:
        return iso


def colunas_juntas(nomes_corpos: tuple[str, ...]) -> list[Coluna]:
    return [Coluna("nome", "Junta"), Coluna("corpo_a", "Corpo A", opcoes=nomes_corpos),
            Coluna("corpo_b", "Corpo B", opcoes=nomes_corpos),
            Coluna("abertura", "Abertura", grandeza="dimensao_secao", casas=1, minimo=0.0001)]


_comprimento = formatar_cota   # cota/altura na unidade de apresentação (conversão de borda, ADR-0001)


def _ordem_vertical(p: Pavimento) -> tuple:
    """Ordem de exibição de baixo para cima, a mesma do domínio (`Edificio.instancias`): na mesma
    cota, a Fundação de altura zero vem antes do pavimento de cima (C.9.3). Cota inválida vai ao fim."""
    cota = p.cota if isinstance(p.cota, float) and p.cota == p.cota else float("inf")
    return (cota, 0 if p.altura == 0 else 1)


# --- comandos (QUndoStack) -------------------------------------------------------------
class SubstituirEdificio(QUndoCommand):
    """Troca o conteúdo do edifício (mantém o objeto e o ID). Todos os campos do dataclass, menos o
    ID, entram (título, descrição, datas e qualquer campo futuro, sem lista para esquecer)."""

    CAMPOS = tuple(f.name for f in fields(Edificio) if f.name != "id")

    def __init__(self, projeto: Projeto, edificio: Edificio, novo: Edificio) -> None:
        super().__init__(f"Alterar {edificio.nome}")
        self.projeto, self.alvo = projeto, edificio
        self.antes, self.depois = copy.deepcopy(edificio), copy.deepcopy(novo)

    def _aplicar(self, origem: Edificio) -> None:
        for nome in self.CAMPOS:
            setattr(self.alvo, nome, copy.deepcopy(getattr(origem, nome)))

    def redo(self) -> None:
        self._aplicar(self.depois)
        self.projeto.registrar_alteracao()

    def undo(self) -> None:
        self._aplicar(self.antes)
        self.projeto.registrar_alteracao()


class AdicionarEdificio(QUndoCommand):
    """Acrescenta um edifício ao projeto (o mesmo objeto em todo redo, para o ID não mudar)."""

    def __init__(self, projeto: Projeto, edificio: Edificio) -> None:
        super().__init__(f"Novo edifício {edificio.nome}")
        self.projeto, self.edificio = projeto, edificio

    def redo(self) -> None:
        self.projeto.edificios.append(self.edificio)
        self.projeto.registrar_alteracao()

    def undo(self) -> None:
        self.projeto.edificios = [e for e in self.projeto.edificios if e is not self.edificio]
        self.projeto.registrar_alteracao()


class SubstituirNumeroProjeto(QUndoCommand):
    """Número do projeto (`Projeto.numero`), dado do projeto inteiro editado na aba Gerais."""

    def __init__(self, projeto: Projeto, numero: str) -> None:
        super().__init__("Número do projeto")
        self.projeto, self.antes, self.depois = projeto, projeto.numero, numero

    def redo(self) -> None:
        self.projeto.numero = self.depois
        self.projeto.registrar_alteracao()

    def undo(self) -> None:
        self.projeto.numero = self.antes
        self.projeto.registrar_alteracao()


class AplicarDadosEdificio(QUndoCommand):
    """Um passo de desfazer para tudo o que a janela Dados do edifício grava: o edifício (novo ou
    alterado), a norma do projeto (mesmo comando da janela de critérios, C.7), os materiais (mesmo
    comando do C.4) e a durabilidade e incêndio (mesmo comando do C.6). Só entram as partes que mudaram."""

    def __init__(self, projeto: Projeto, alvo: Edificio | None, novo: Edificio, norma: str | None = None,
                 durabilidade: tuple | None = None, materiais: list | None = None,
                 numero: str | None = None) -> None:
        super().__init__()
        self.partes: list[QUndoCommand] = []
        if alvo is None:
            self.partes.append(AdicionarEdificio(projeto, novo))
            texto = f"Novo edifício {novo.nome}"
        else:
            self.partes.append(SubstituirEdificio(projeto, alvo, novo))
            texto = f"Alterar {alvo.nome}"
        if numero is not None and numero != projeto.numero:
            self.partes.append(SubstituirNumeroProjeto(projeto, numero))
            texto += ", número do projeto"
        if norma is not None and norma != projeto.norma:
            self.partes.append(SubstituirCriterios(projeto, projeto.criterios, norma))
            texto += ", norma do projeto"
        if materiais is not None and materiais != projeto.materiais:
            self.partes.append(SubstituirMateriais(projeto, materiais))
            texto += ", materiais"
        if durabilidade is not None and (durabilidade[0] != projeto.regioes or durabilidade[1] != projeto.incendio):
            self.partes.append(SubstituirDurabilidade(projeto, *durabilidade))
            texto += ", durabilidade e incêndio"
        self.setText(texto)

    def redo(self) -> None:
        for parte in self.partes:
            parte.redo()

    def undo(self) -> None:
        for parte in reversed(self.partes):
            parte.undo()


def edificio_novo(projeto: Projeto, agora: datetime | str | None = None) -> Edificio:
    """Edifício sugerido pelo comando "Novo edifício": nome livre no projeto e o conteúdo inicial do
    domínio (`novo_edificio`: pavimento Fundação, pé-direito 0,00 m, decisão do Eng. Rodrigo de
    05/11/2026, C.9.3) com as datas de criação e alteração."""
    nomes = {e.nome for e in projeto.edificios}
    k = len(projeto.edificios) + 1
    while f"Edifício {k}" in nomes:
        k += 1
    return novo_edificio(f"Edifício {k}", agora)


class DialogoDefinirCota(QDialog):
    """Pede a cota absoluta de um nível (ocorrência de pavimento). Campo na unidade de apresentação;
    `valor()` devolve m (unidade interna, ADR-0001). Não calcula nada: quem chama usa o domínio."""

    def __init__(self, titulo_nivel: str, cota_atual: float, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("dialogoDefinirCota")
        self.setWindowTitle(f"Definir cota — {titulo_nivel}")
        coluna = QVBoxLayout(self)
        coluna.addWidget(QLabel(f"<b>{titulo_nivel}</b>: cota atual {formatar_cota(cota_atual)}"))
        formulario = QFormLayout()
        un = u.unidade_de_apresentacao("comprimento")
        self.campo = CampoNumerico("comprimento", cota_atual, casas=3 if un == "m" else 1)
        self.campo.setObjectName("campoCotaAbsoluta")
        formulario.addRow("Cota absoluta (N.O)", self.campo)
        coluna.addLayout(formulario)
        coluna.addWidget(faixa_aviso(TEXTO_COTA_ABSOLUTA + ".", "info", "info"))
        # duas linhas explícitas: rótulo com quebra automática em diálogo corta a última linha
        nota = QLabel("As cotas de todos os pavimentos se deslocam do mesmo valor; alturas e repetições não mudam.\n"
                      "Grava com o OK da janela Dados do edifício (um passo de desfazer).")
        nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botoes.accepted.connect(self.accept)
        self.botoes.rejected.connect(self.reject)
        coluna.addWidget(self.botoes)
        self.campo.validadeAlterada.connect(self.botoes.button(QDialogButtonBox.StandardButton.Ok).setEnabled)

    def valor(self) -> float | None:
        v = self.campo.valor()
        return v if isinstance(v, float) and self.campo.valido() else None


# --- janela ----------------------------------------------------------------------------
class JanelaEdificio(QDialog):
    """Dados do edifício. `projeto` dá a obra, a norma, os materiais, a durabilidade, os critérios
    e a revisão; sem projeto (uso isolado, testes do C.3) usa um projeto vazio."""

    comandoPedido = Signal(str)   # id do registro de comandos (atalho para Critérios)

    def __init__(self, edificio: Edificio, pai: QWidget | None = None, *, projeto: Projeto | None = None,
                 novo: bool = False) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEdificio")
        self.novo = novo
        self.setWindowTitle("Novo edifício" if novo else f"Dados do edifício — {edificio.nome}")
        self.original = edificio
        self._vento = copy.deepcopy(edificio.vento)   # C.12.2: editado na janela de vento, gravado no OK desta
        self._reducao = copy.deepcopy(edificio.reducao_sobrecarga)   # C.13.2: idem, janela de redução
        self.projeto = projeto if projeto is not None else Projeto(edificios=[edificio])
        self.resize(1340, 740)
        coluna = QVBoxLayout(self)

        # esquerda: corte fixo, visível em todas as abas; direita: abas
        self.divisor = QSplitter()
        self.painel_corte = PainelCorte()
        self.corte = self.painel_corte.corte
        self.divisor.addWidget(self.painel_corte)
        self.abas = QTabWidget()
        self.abas.setObjectName("abasEdificio")
        self.divisor.addWidget(self.abas)
        self.divisor.setStretchFactor(0, 0)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([380, 940])
        coluna.addWidget(self.divisor, 1)

        self.materiais = EditorMateriais(self.projeto)
        self.materiais.divisor.setSizes([620, 320])   # aba mais estreita que a janela própria do C.4
        self.durabilidade = EditorDurabilidade(self.projeto)
        rolagem_d = QScrollArea()
        rolagem_d.setWidgetResizable(True)
        rolagem_d.setFrameShape(QFrame.Shape.NoFrame)
        rolagem_d.setWidget(self.durabilidade)
        paginas = {
            "Gerais": (self._aba_gerais(edificio), "edificio"),
            "Modelo": (self._aba_modelo(edificio), "eixos"),
            "Pavimentos": (self._aba_pavimentos(edificio), "pavimentos"),
            "Materiais": (self._aba_do_projeto(self.materiais, AVISO_MATERIAIS_PROJETO, "avisoMateriaisProjeto"),
                          "materiais"),
            "Cobrimentos e incêndio": (self._aba_do_projeto(rolagem_d, AVISO_DURABILIDADE_PROJETO,
                                                            "avisoDurabilidadeProjeto"), "info"),
            "Cargas": (self._aba_cargas(), "cargas"),
            "Critérios": (self._aba_criterios(), "criterios"),
            "Gerenciamento": (self._aba_gerenciamento(edificio), "menu"),
        }
        for nome in ABAS_EDIFICIO:
            pagina, nome_icone = paginas[nome]
            self.abas.addTab(pagina, icone(nome_icone), nome)

        # rodapé: linha de mensagem (pendências) e OK/Cancelar
        self.pendencias = QLabel()
        self.pendencias.setObjectName("pendenciasEdificio")
        self.pendencias.setWordWrap(True)
        self.pendencias.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.pendencias)
        self.barra = BarraAplicarCancelar([self.tabela, self.tabela_corpos, self.tabela_juntas])
        self.barra.botao_aplicar.setText("Criar edifício" if novo else "OK")
        coluna.addWidget(self.barra)

        self._nome_original, self._uso_original = edificio.nome, edificio.uso
        self._titulo_original, self._descricao_original = edificio.titulo, edificio.descricao
        self.relogio = lambda: None          # None = relógio local (carimbo do domínio); testes trocam
        self._norma_original = self.projeto.norma
        self._modelo_original = edificio.modelo_estrutural
        self.nome.textEdited.connect(lambda *_: self._atualizar())
        self.uso.textEdited.connect(lambda *_: self._atualizar())
        self.titulo.textEdited.connect(lambda *_: self._atualizar())
        self.numero.textEdited.connect(lambda *_: self._atualizar())
        self.descricao.textChanged.connect(self._atualizar)
        self.norma.activated.connect(lambda *_: self._ao_mudar_norma())
        self.grupo_modelo.idToggled.connect(lambda *_: self._atualizar())
        self.classe.activated.connect(lambda *_: self._ao_mudar_classe())
        self.atp_responsavel.textEdited.connect(lambda *_: self._atualizar())
        self.atp_dispensada.toggled.connect(lambda *_: self._ao_mudar_dispensa())
        self.atp_justificativa.textEdited.connect(lambda *_: self._atualizar())
        self.vida_util.valueChanged.connect(lambda *_: self._ao_mudar_vida())
        self.botao_criterios.clicked.connect(self._abrir_criterios_selecionados)
        self.botoes_cargas["vento"].clicked.connect(self.editar_vento)
        self.botoes_cargas["reducao"].clicked.connect(self.editar_reducao)
        # activated: duplo clique ou Enter (no Windows); o duplo clique não abre duas vezes
        self.resumo_criterios.cellActivated.connect(
            lambda r, _k: self.abrir_criterios_do_tipo(cr.TIPOS_ELEMENTO_CRITERIO[r]))
        self.tabela.dadosAlterados.connect(self._atualizar)
        self.tabela_corpos.dadosAlterados.connect(self._ao_mudar_corpos)
        self.tabela_juntas.dadosAlterados.connect(self._atualizar)
        self.durabilidade.estadoAlterado.connect(self._atualizar)
        self.materiais.estadoAlterado.connect(self._atualizar)
        self.tabela.selectionModel().currentRowChanged.connect(lambda *_: self._ao_mudar_selecao())
        self.abas.currentChanged.connect(lambda *_: self._ao_mudar_selecao())
        self.corte.nivelClicado.connect(self._ao_clicar_no_corte)
        self.corte.cotaClicada.connect(self.definir_cota)
        self.botao_adicionar.clicked.connect(self.adicionar_pavimento)
        self.botao_adicionar_abaixo.clicked.connect(lambda: self.adicionar_pavimento(abaixo=True))
        self.botao_remover.clicked.connect(lambda: self._remover_selecionada(self.tabela))
        self.botao_encadear.clicked.connect(self.encadear_cotas)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        if self.tabela.modelo.linhas:
            self.tabela.selectRow(0)
        self._ao_mudar_norma()

    def mostrar_aba(self, nome: str) -> None:
        self.abas.setCurrentIndex(ABAS_EDIFICIO.index(nome))

    # --- montagem das abas -----------------------------------------------------------------
    def _aba_gerais(self, edificio: Edificio) -> QWidget:
        """Duas colunas: identificação e tipo à esquerda; norma e ATP/vida útil (C.9.5) à direita,
        porque o grupo da ATP depende do perfil normativo. Rolagem se a janela for baixa."""
        conteudo = QWidget()
        colunas = QHBoxLayout(conteudo)
        coluna = QVBoxLayout()
        coluna_dir = QVBoxLayout()
        colunas.addLayout(coluna, 1)
        colunas.addLayout(coluna_dir, 1)
        dados = QGroupBox("Identificação")
        formulario = QFormLayout(dados)
        self.nome = QLineEdit(edificio.nome)
        self.nome.setObjectName("nomeEdificio")
        self.uso = QLineEdit(edificio.uso)
        self.uso.setPlaceholderText("ex.: residencial, comercial, garagem")
        self.titulo = QLineEdit(edificio.titulo)
        self.titulo.setObjectName("tituloEdificio")
        self.titulo.setPlaceholderText("título de apresentação (pranchas, relatórios); o nome continua o identificador")
        self.descricao = QPlainTextEdit(edificio.descricao)
        self.descricao.setObjectName("descricaoEdificio")
        self.descricao.setPlaceholderText("texto livre")
        self.descricao.setFixedHeight(64)
        formulario.addRow("Nome do edifício", self.nome)
        formulario.addRow("Título do edifício", self.titulo)
        formulario.addRow("Uso", self.uso)
        formulario.addRow("Descrição", self.descricao)
        # número do projeto: do projeto inteiro (editável aqui, com faixa que diz isso)
        self.numero = QLineEdit(self.projeto.numero)
        self.numero.setObjectName("numeroProjeto")
        self.numero.setPlaceholderText("ex.: 2026-031")
        caixa_numero = QVBoxLayout()
        caixa_numero.setContentsMargins(0, 0, 0, 0)
        caixa_numero.addWidget(self.numero)
        self.aviso_numero = self._faixa(AVISO_NUMERO_PROJETO, "info", "info", "avisoNumeroProjeto")
        caixa_numero.addWidget(self.aviso_numero)
        formulario.addRow("Número do projeto", caixa_numero)
        # dados da obra: pertencem ao projeto (editados no inspector do projeto); aqui só leitura
        obra = self.projeto.obra
        local = ", ".join(x for x in (obra.endereco, obra.cidade, obra.uf) if x)
        self.campos_obra: dict[str, QLineEdit] = {}
        for chave, rotulo, valor in (("obra", "Obra", obra.nome), ("cliente", "Cliente", obra.cliente),
                                     ("local", "Endereço", local)):
            campo = QLineEdit(valor or "—")
            campo.setObjectName(f"obra_{chave}")
            campo.setReadOnly(True)
            campo.setToolTip("Dado da obra (projeto inteiro): edite em Propriedades do projeto.")
            self.campos_obra[chave] = campo
            formulario.addRow(rotulo, campo)
        coluna.addWidget(dados)

        grupo_norma = QGroupBox("Norma em uso")
        caixa_n = QVBoxLayout(grupo_norma)
        linha_n = QFormLayout()
        self.norma = QComboBox()
        self.norma.setObjectName("normaProjeto")
        self.norma.addItems(PERFIS_NORMA)
        self.norma.setCurrentText(self.projeto.norma)
        linha_n.addRow("Perfil normativo do projeto", self.norma)
        caixa_n.addLayout(linha_n)
        caixa_n.addWidget(self._faixa(AVISO_NORMA_PROJETO, "info", "info", "avisoNormaProjeto"))
        self.aviso_norma = self._faixa(AVISO_2014, "ambar", "aviso", "avisoNorma2014")
        caixa_n.addWidget(self.aviso_norma)
        self.faixa_invalidados = faixa_aviso("", "ambar", "aviso")
        self.faixa_invalidados.setObjectName("invalidados")
        self.invalidados = self.faixa_invalidados.findChildren(QLabel)[1]
        self.invalidados.setWordWrap(True)
        caixa_n.addWidget(self.faixa_invalidados)
        coluna_dir.addWidget(grupo_norma)
        coluna_dir.addWidget(self._grupo_atp(edificio))
        coluna_dir.addStretch(1)

        grupo_tipo = QGroupBox("Tipo de estrutura")
        caixa_t = QVBoxLayout(grupo_tipo)
        self.tipo_estrutura = faixa_aviso(TIPO_ESTRUTURA, "info", "info")
        self.tipo_estrutura.setObjectName("tipoEstrutura")
        caixa_t.addWidget(self.tipo_estrutura)
        coluna.addWidget(grupo_tipo)
        coluna.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setWidget(conteudo)
        return rolagem

    @staticmethod
    def _faixa(texto: str, tipo: str, nome_icone: str, nome: str) -> QFrame:
        """Faixa (ícone + texto) com quebra de linha e o rótulo de texto acessível em `.texto`."""
        faixa = faixa_aviso(texto, tipo, nome_icone)
        faixa.setObjectName(nome)
        faixa.texto = faixa.findChildren(QLabel)[1]
        faixa.texto.setWordWrap(True)
        return faixa

    def _grupo_atp(self, edificio: Edificio) -> QWidget:
        """C.9.5: classe de consequência (tabela 5.1), ATP (5.3.4 a 5.3.6) e vida útil (6.2.4).
        Classe desconhecida no arquivo continua como item próprio até o usuário escolher."""
        grupo = QGroupBox(TITULO_GRUPO_ATP)
        grupo.setObjectName("grupoATP")
        caixa = QVBoxLayout(grupo)
        self.faixa_atp_2014 = self._faixa(AVISO_ATP_2014, "ambar", "aviso", "avisoATP2014")
        caixa.addWidget(self.faixa_atp_2014)
        self.campos_atp = QWidget()   # desabilitado inteiro no perfil 2014 (a faixa acima continua legível)
        caixa_c = QVBoxLayout(self.campos_atp)
        caixa_c.setContentsMargins(0, 0, 0, 0)
        formulario = QFormLayout()
        self.classe = QComboBox()
        self.classe.setObjectName("classeConsequencia")
        for c in CLASSES_CONSEQUENCIA:
            self.classe.addItem(rotulo_classe(c), c)
        if edificio.classe_consequencia not in CLASSES_CONSEQUENCIA:
            self.classe.addItem(rotulo_classe(str(edificio.classe_consequencia)), edificio.classe_consequencia)
        self.classe.setCurrentIndex(self.classe.findData(edificio.classe_consequencia))
        formulario.addRow("Classe de consequência", self.classe)
        caixa_c.addLayout(formulario)
        self.resumo_classe = QLabel()
        self.resumo_classe.setObjectName("resumoClasse")
        self.resumo_classe.setWordWrap(True)
        self.resumo_classe.setStyleSheet(f"color:{CORES.texto_secundario};")
        caixa_c.addWidget(self.resumo_classe)
        self.escopo_atp = QLabel()
        self.escopo_atp.setObjectName("escopoATP")
        self.escopo_atp.setWordWrap(True)
        caixa_c.addWidget(self.escopo_atp)
        self.nota_cc3 = self._faixa(NOTA_DUVIDA_CC3, "info", "info", "notaDuvidaCC3")
        caixa_c.addWidget(self.nota_cc3)

        formulario_atp = QFormLayout()
        self.atp_responsavel = QLineEdit(edificio.atp_responsavel if isinstance(edificio.atp_responsavel, str) else "")
        self.atp_responsavel.setObjectName("atpResponsavel")
        self.atp_responsavel.setPlaceholderText("avaliador independente (nome e registro profissional)")
        formulario_atp.addRow("Responsável pela ATP", self.atp_responsavel)
        self.atp_dispensada = QCheckBox(ROTULO_DISPENSA)
        self.atp_dispensada.setObjectName("atpDispensada")
        self.atp_dispensada.setChecked(edificio.atp_dispensada is True)
        formulario_atp.addRow("", self.atp_dispensada)
        self.atp_justificativa = QLineEdit(edificio.atp_justificativa_dispensa
                                           if isinstance(edificio.atp_justificativa_dispensa, str) else "")
        self.atp_justificativa.setObjectName("atpJustificativa")
        self.atp_justificativa.setPlaceholderText("registro do acordo (documento, data, partes)")
        formulario_atp.addRow("Justificativa da dispensa", self.atp_justificativa)
        caixa_c.addLayout(formulario_atp)
        self.aviso_justificativa = self._faixa(AVISO_JUSTIFICATIVA, "erro", "erro", "avisoJustificativaATP")
        caixa_c.addWidget(self.aviso_justificativa)
        self.aviso_dispensa = self._faixa(AVISO_DISPENSA_DESMARCADA, "ambar", "aviso", "avisoDispensaDesmarcada")
        self.aviso_dispensa.hide()
        caixa_c.addWidget(self.aviso_dispensa)

        formulario_vida = QFormLayout()
        self.vida_util = QSpinBox()
        self.vida_util.setObjectName("vidaUtilProjeto")
        self.vida_util.setRange(1, VIDA_UTIL_MAXIMA_ANOS)
        self.vida_util.setSuffix(" anos")
        vida = edificio.vida_util_projeto_anos
        self._vida_original_valida = (isinstance(vida, int) and not isinstance(vida, bool)
                                      and 1 <= vida <= VIDA_UTIL_MAXIMA_ANOS)
        self.vida_util.setValue(vida if self._vida_original_valida else VIDA_UTIL_PROJETO_PADRAO_ANOS)
        self._vida_tocada = False
        formulario_vida.addRow("Vida útil de projeto", self.vida_util)
        caixa_c.addLayout(formulario_vida)
        self.aviso_vida = self._faixa("", "ambar", "aviso", "avisoVidaUtil")
        caixa_c.addWidget(self.aviso_vida)
        caixa.addWidget(self.campos_atp)
        return grupo

    def _aba_modelo(self, edificio: Edificio) -> QWidget:
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        grupo_modelo = QGroupBox("Modelo estrutural (análise global)")
        caixa_m = QVBoxLayout(grupo_modelo)
        self.grupo_modelo = QButtonGroup(self)
        self.botoes_modelo: dict[str, QRadioButton] = {}
        for k, modelo in enumerate(MODELOS_ESTRUTURAIS):
            botao = QRadioButton(ROTULO_MODELO.get(modelo, f"Modelo {modelo}"))
            botao.setObjectName(f"modelo{modelo}")
            botao.setChecked(edificio.modelo_estrutural == modelo)
            self.grupo_modelo.addButton(botao, k)
            self.botoes_modelo[modelo] = botao
            descricao = QLabel(DESCRICOES_MODELO[modelo])
            descricao.setObjectName(f"descricaoModelo{modelo}")
            descricao.setWordWrap(True)
            descricao.setStyleSheet(f"color:{CORES.texto_secundario}; margin-left:22px;")
            caixa_m.addWidget(botao)
            caixa_m.addWidget(descricao)
        if edificio.modelo_estrutural not in MODELOS_ESTRUTURAIS:
            caixa_m.addWidget(faixa_aviso(f"Modelo gravado no arquivo é desconhecido ({edificio.modelo_estrutural}): "
                                          "escolha um dos modelos acima.", "erro", "erro"))
        self.aviso_modelo = faixa_aviso(AVISO_MODELO)
        self.aviso_modelo.setObjectName("avisoModelo")
        caixa_m.addWidget(self.aviso_modelo)
        coluna.addWidget(grupo_modelo)
        coluna.addWidget(self._grupo_corpos(edificio), 1)
        return pagina

    def _aba_pavimentos(self, edificio: Edificio) -> QWidget:
        pagina = QWidget()
        caixa = QVBoxLayout(pagina)
        caixa.addWidget(QLabel("<b>Pavimentos (de cima para baixo)</b> — selecione aqui ou no corte à esquerda"))
        linhas = [self._linha(p) for p in sorted(edificio.pavimentos, key=_ordem_vertical, reverse=True)]
        self.tabela = TabelaEditavel(COLUNAS_PAVIMENTOS, linhas)
        self.tabela.setObjectName("tabelaPavimentos")
        caixa.addWidget(self.tabela, 3)
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar acima")
        self.botao_adicionar_abaixo = QPushButton("Adicionar abaixo")
        self.botao_remover = QPushButton("Remover")
        self.botao_encadear = QPushButton("Recalcular cotas")
        self.botao_encadear.setToolTip("Recalcula as cotas de baixo para cima (cota + altura × repetições); "
                                       "a cota do pavimento mais baixo fica como está.")
        for b in (self.botao_adicionar, self.botao_adicionar_abaixo, self.botao_remover, self.botao_encadear):
            botoes.addWidget(b)
        botoes.addStretch(1)
        caixa.addLayout(botoes)
        self.instancias = QLabel()
        self.instancias.setObjectName("quadroInstancias")
        self.instancias.setWordWrap(True)
        self.instancias.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.instancias.setStyleSheet(f"background:{CORES.fundo_painel}; border:1px solid {CORES.borda}; padding:6px;")
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(self.instancias)
        caixa.addWidget(QLabel("<b>Instâncias do pavimento selecionado</b>"))
        caixa.addWidget(rolagem, 2)
        return pagina

    @staticmethod
    def _aba_do_projeto(conteudo: QWidget, aviso: str, nome: str) -> QWidget:
        """Aba com dado do projeto (não do edifício): faixa informativa com ícone e texto no topo."""
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        faixa = faixa_aviso(aviso, "info", "info")
        faixa.setObjectName(nome)
        coluna.addWidget(faixa)
        coluna.addWidget(conteudo, 1)
        return pagina

    def _grupo_corpos(self, edificio: Edificio) -> QWidget:
        grupo_cj = QGroupBox("Corpos e juntas")
        coluna = QVBoxLayout(grupo_cj)
        nota = QLabel("Corpos são partes do edifício separadas por junta: não se unem por coincidência de nível.")
        nota.setWordWrap(True)
        nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        linha_cj = QHBoxLayout()
        self.tabela_corpos = TabelaEditavel(COLUNAS_CORPOS, [{"nome": c.nome, "id": c.id} for c in edificio.corpos])
        nomes = {c.id: c.nome for c in edificio.corpos}
        self.tabela_juntas = TabelaEditavel(
            colunas_juntas(tuple(nomes.values())),
            [{"nome": j.nome, "corpo_a": nomes.get(j.corpo_a, ""), "corpo_b": nomes.get(j.corpo_b, ""),
              "abertura": j.abertura, "id": j.id} for j in edificio.juntas])
        for tabela, rotulo in ((self.tabela_corpos, "corpo"), (self.tabela_juntas, "junta")):
            caixa = QVBoxLayout()
            caixa.addWidget(tabela)
            mais = QPushButton(f"Adicionar {rotulo}")
            menos = QPushButton(f"Remover {rotulo}")
            mais.clicked.connect(lambda _=False, t=tabela, r=rotulo: self._adicionar_simples(t, r))
            menos.clicked.connect(lambda _=False, t=tabela: self._remover_selecionada(t))
            linha_b = QHBoxLayout()
            linha_b.addWidget(mais)
            linha_b.addWidget(menos)
            linha_b.addStretch(1)
            caixa.addLayout(linha_b)
            linha_cj.addLayout(caixa, 1 if rotulo == "corpo" else 2)
        coluna.addLayout(linha_cj, 1)
        return grupo_cj

    def _aba_criterios(self) -> QWidget:
        """Resumo: quantos critérios há no catálogo e quantas sobrescritas valem para este edifício,
        por tipo de elemento (C.10). A edição é na janela de critérios."""
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        self.resumo_criterios = QTableWidget(len(cr.TIPOS_ELEMENTO_CRITERIO), len(COLUNAS_RESUMO_CRITERIOS))
        self.resumo_criterios.setObjectName("resumoCriterios")
        self.resumo_criterios.setHorizontalHeaderLabels(COLUNAS_RESUMO_CRITERIOS)
        self.resumo_criterios.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.resumo_criterios.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.resumo_criterios.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.resumo_criterios.verticalHeader().hide()
        cabecalho = self.resumo_criterios.horizontalHeader()
        cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cabecalho.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.resumo_criterios, 1)
        nota = QLabel("Sobrescritas do escritório valem para todos os edifícios; as do edifício e dos seus "
                      "pavimentos, só para este. Critérios valem com a norma em uso (aba Gerais).")
        nota.setWordWrap(True)
        nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        linha = QHBoxLayout()
        self.botao_criterios = QPushButton(icone("criterios"), "Abrir critérios…")
        self.botao_criterios.setObjectName("atalhoCriterios")
        linha.addWidget(self.botao_criterios)
        aviso = QLabel("Clique duas vezes num tipo para abrir os critérios dele. O que for alterado na "
                       "janela de critérios grava com o OK daquela janela.")
        aviso.setWordWrap(True)
        aviso.setStyleSheet(f"color:{CORES.texto_secundario};")
        linha.addWidget(aviso, 1)
        coluna.addLayout(linha)
        self._preencher_resumo_criterios()
        return pagina

    def abrir_criterios_do_tipo(self, tipo: str) -> None:
        """Pede ao registro de comandos a janela de critérios já na seção de `tipo` (C.10.2)."""
        self.comandoPedido.emit(COMANDO_CRITERIOS_POR_TIPO[tipo])

    def _abrir_criterios_selecionados(self) -> None:
        linhas = self.resumo_criterios.selectionModel().selectedRows()
        if linhas:
            self.abrir_criterios_do_tipo(cr.TIPOS_ELEMENTO_CRITERIO[linhas[0].row()])
        else:
            self.comandoPedido.emit("projeto.criterios")

    def resumo_de_criterios(self) -> list[tuple[str, int, int, int]]:
        """(tipo, critérios no catálogo, sobrescritas do escritório, sobrescritas do edifício e pavimentos)."""
        ids_pav = {p.id for p in self.original.pavimentos}
        resultado = []
        for tipo in cr.TIPOS_ELEMENTO_CRITERIO:
            chaves = {d.chave for d in cr.criterios_por_tipo(tipo)}
            doc = [c for c in self.projeto.criterios if c.chave in chaves]
            escritorio = sum(1 for c in doc if c.escopo == "escritório")
            locais = sum(1 for c in doc if (c.escopo == "edifício" and c.alvo == self.original.id)
                         or (c.escopo == "pavimento" and c.alvo in ids_pav))
            resultado.append((tipo, len(chaves), escritorio, locais))
        return resultado

    def _preencher_resumo_criterios(self) -> None:
        for r, linha in enumerate(self.resumo_de_criterios()):
            for k, valor in enumerate(linha):
                texto = str(valor) if k == 0 or valor else ("—" if k else str(valor))
                item = QTableWidgetItem(texto)
                if k:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.resumo_criterios.setItem(r, k, item)

    def _aba_gerenciamento(self, edificio: Edificio) -> QWidget:
        """Somente leitura: o que o domínio já guarda; o que não existe aparece como "—"."""
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        grupo = QGroupBox("Controle do projeto (somente leitura)")
        formulario = QFormLayout(grupo)
        autores = ", ".join(self.projeto.obra.autores)
        self.campos_gerenciamento: dict[str, QLineEdit] = {}
        for chave, rotulo, valor in (
                ("revisao", "Revisão do projeto", str(self.projeto.revisao)),
                ("autores", "Autores", autores),
                ("criado", "Criado em", formatar_data_hora(edificio.criado_em)),
                ("alterado", "Modificado em", formatar_data_hora(edificio.modificado_em)),
                ("id_edificio", "Identificador do edifício", edificio.id),
                ("id_projeto", "Identificador do projeto", self.projeto.id)):
            campo = QLineEdit(valor or "—")
            campo.setObjectName(f"gerenciamento_{chave}")
            campo.setReadOnly(True)
            self.campos_gerenciamento[chave] = campo
            formulario.addRow(rotulo, campo)
        coluna.addWidget(grupo)
        nota = QLabel("Datas do edifício (hora local): \"Modificado em\" é atualizada pelo OK que altera o "
                      "edifício; \"—\" = desconhecida (arquivo anterior). A revisão do projeto sobe a cada "
                      "alteração gravada.")
        nota.setWordWrap(True)
        nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        coluna.addStretch(1)
        return pagina

    def _aba_cargas(self) -> QWidget:
        """Acessos às janelas de cargas: vento (C.12.2) e redução de sobrecarga (C.13.2), cada uma em
        janela própria. Nenhum dado é criado aqui; o que for editado nelas grava com o OK desta janela."""
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        self.botoes_cargas: dict[str, QPushButton] = {}
        for chave, titulo, texto, item, descricao in (
                ("vento", "Vento (NBR 6123)", "Editor de vento…", "vento",
                 "Velocidade básica, categoria de rugosidade, fatores e coeficientes de arrasto do edifício."),
                ("reducao", "Redução de sobrecarga (NBR 6120)", "Definir redução…", "redução de sobrecarga",
                 "Redução das cargas variáveis acumuladas nos pilares e fundações conforme o número de pavimentos.")):
            grupo = QGroupBox(titulo)
            caixa = QVBoxLayout(grupo)
            rotulo = QLabel(descricao)
            rotulo.setWordWrap(True)
            rotulo.setStyleSheet(f"color:{CORES.texto_secundario};")
            caixa.addWidget(rotulo)
            linha = QHBoxLayout()
            botao = QPushButton(icone("cargas"), texto)
            botao.setObjectName(f"botao_{chave}")
            self.botoes_cargas[chave] = botao
            linha.addWidget(botao)
            if chave == "vento":
                self.resumo_vento = QLabel()
                self.resumo_vento.setObjectName("resumoVento")
                self.resumo_vento.setWordWrap(True)
                linha.addWidget(self.resumo_vento, 1)
            else:
                # estado com ícone e texto (PLANEJAMENTO 3.1): info desligada, aviso ligada
                self.icone_reducao = QLabel()
                self.icone_reducao.setObjectName("iconeResumoReducao")
                linha.addWidget(self.icone_reducao, 0, Qt.AlignmentFlag.AlignVCenter)
                self.resumo_reducao = QLabel()
                self.resumo_reducao.setObjectName("resumoReducao")
                self.resumo_reducao.setWordWrap(True)
                linha.addWidget(self.resumo_reducao, 1)
            caixa.addLayout(linha)
            nota = QLabel(f"O que for editado ({item}) grava com o OK desta janela, junto com os demais dados do "
                          "edifício (um passo de desfazer).")
            nota.setWordWrap(True)
            nota.setStyleSheet(f"color:{CORES.texto_secundario};")
            caixa.addWidget(nota)
            coluna.addWidget(grupo)
        coluna.addStretch(1)
        self._mostrar_resumo_vento()
        self._mostrar_resumo_reducao()
        return pagina

    def _mostrar_resumo_vento(self) -> None:
        alterado = self._vento != self.original.vento
        self.resumo_vento.setText(resumo_vento(self._vento) + (" (alterado, grava com o OK)" if alterado else ""))

    def _mostrar_resumo_reducao(self, e: Edificio | None = None) -> None:
        """Resumo do que o OK grava: a redução editada já sem os pavimentos removidos na tabela
        (correção da revisão do C.13.2: antes mostrava `_reducao` e não acompanhava a tabela)."""
        if not hasattr(self, "barra"):
            r = self._reducao   # montagem: as abas ainda não existem todas
        else:
            r = (e or self.edificio()).reducao_sobrecarga
        alterado = r != self.original.reducao_sobrecarga
        ligada = isinstance(r, ReducaoSobrecarga) and r.ativada is True
        self.icone_reducao.setPixmap(icone("aviso" if ligada else "info").pixmap(16, 16))
        self.resumo_reducao.setText(resumo_reducao(r) + (" (alterado, grava com o OK)" if alterado else ""))

    def janela_reducao(self) -> JanelaReducao:
        """Redução de sobrecarga sobre a cópia de trabalho (pavimentos como estão na tela)."""
        return JanelaReducao(self.edificio(), self)

    def editar_reducao(self) -> bool:
        """Abre a janela de redução; OK guarda a configuração na janela (grava com o OK desta)."""
        janela = self.janela_reducao()
        if not janela.exec():
            return False
        self._reducao = janela.reducao()
        self._mostrar_resumo_reducao()
        self._atualizar()
        return True

    def _reducao_editada(self, pavimentos: list[Pavimento]):
        """A redução da janela sem os pavimentos que não existem mais na tabela. Fica o id que está nos
        pavimentos atuais ou que já era desconhecido no original (a validação aponta este); sai o id de
        pavimento removido nesta janela, inclusive o criado e excluído aqui (correção da revisão do C.13.2)."""
        r = copy.deepcopy(self._reducao)
        if isinstance(r, ReducaoSobrecarga) and isinstance(r.pavimentos_excluidos, list):
            orig = self.original.reducao_sobrecarga
            orig_excl = orig.pavimentos_excluidos if isinstance(orig, ReducaoSobrecarga) and \
                isinstance(orig.pavimentos_excluidos, list) else []
            desconhecidos = set(orig_excl) - {p.id for p in self.original.pavimentos}
            atuais = {p.id for p in pavimentos}
            manter = [pid for pid in r.pavimentos_excluidos if pid in atuais or pid in desconhecidos]
            if manter != r.pavimentos_excluidos:
                r.pavimentos_excluidos = manter
        return r

    def janela_vento(self) -> JanelaVento:
        """Editor de vento sobre a cópia de trabalho (pavimentos como estão na tela)."""
        return JanelaVento(self.edificio(), self)

    def editar_vento(self) -> bool:
        """Abre o editor de vento; OK guarda o `Vento` na janela (grava no edifício com o OK desta)."""
        janela = self.janela_vento()
        if not janela.exec():
            return False
        self._vento = janela.vento()
        self._mostrar_resumo_vento()
        self._atualizar()
        return True

    # --- conversão tabela ↔ domínio ----------------------------------------------------
    @staticmethod
    def _linha(p: Pavimento) -> dict:
        return {"nome": p.nome, "tipo": p.tipo, "cota": p.cota, "altura": p.altura,
                "repeticoes": float(p.repeticoes), "id": p.id}

    def modelo_estrutural(self) -> str:
        for modelo, botao in self.botoes_modelo.items():
            if botao.isChecked():
                return modelo
        return self._modelo_original   # valor desconhecido do arquivo continua até o usuário escolher

    def norma_escolhida(self) -> str:
        return self.norma.currentText()

    def durabilidade_escolhida(self) -> tuple:
        return self.durabilidade.regioes(), self.durabilidade.incendio()

    def materiais_escolhidos(self) -> list:
        return self.materiais.materiais()

    def edificio(self) -> Edificio:
        """Edifício montado com o conteúdo atual da janela (mesmos IDs do original)."""
        pavimentos = []
        for linha in self.tabela.modelo.linhas:
            rep = linha.get("repeticoes")
            pav = Pavimento(
                nome=str(linha.get("nome") or ""), cota=linha.get("cota") if isinstance(linha.get("cota"), float) else float("nan"),
                altura=linha.get("altura") if isinstance(linha.get("altura"), float) else float("nan"),
                tipo=str(linha.get("tipo") or "Tipo"),
                repeticoes=int(round(rep)) if isinstance(rep, float) else 0)
            if linha.get("id"):
                pav.id = linha["id"]
            pavimentos.append(pav)
        pavimentos.sort(key=_ordem_vertical)
        corpos = []
        for linha in self.tabela_corpos.modelo.linhas:
            corpo = Corpo(str(linha.get("nome") or ""))
            if linha.get("id"):
                corpo.id = linha["id"]
            corpos.append(corpo)
        por_nome = {c.nome: c.id for c in corpos}
        juntas = []
        for linha in self.tabela_juntas.modelo.linhas:
            abertura = linha.get("abertura")
            junta = Junta(str(linha.get("nome") or ""), por_nome.get(linha.get("corpo_a"), ""),
                          por_nome.get(linha.get("corpo_b"), ""),
                          abertura if isinstance(abertura, float) else 0.0)
            if linha.get("id"):
                junta.id = linha["id"]
            juntas.append(junta)
        # Parte de uma cópia do original: ID, datas e qualquer campo que a janela não edita passam
        # intactos (correção do C.9.4: título, descrição e datas se perdiam no OK).
        e = copy.deepcopy(self.original)
        editados = {"nome": self.nome.text().strip(), "uso": self.uso.text().strip(),
                    "titulo": self.titulo.text().strip(), "descricao": self.descricao.toPlainText(),
                    "pavimentos": pavimentos, "corpos": corpos, "juntas": juntas,
                    "modelo_estrutural": self.modelo_estrutural(), **self.dados_atp(),
                    "vento": copy.deepcopy(self._vento), "reducao_sobrecarga": self._reducao_editada(pavimentos)}
        assert set(editados) == set(CAMPOS_EDITADOS)
        for nome, valor in editados.items():
            setattr(e, nome, valor)
        return e

    def classe_escolhida(self) -> str:
        return self.classe.currentData()

    def vida_util_escolhida(self):
        """Inteiro do campo; valor gravado fora do alcance do campo continua até o usuário mexer."""
        if self._vida_tocada or self._vida_original_valida:
            return self.vida_util.value()
        return self.original.vida_util_projeto_anos

    def dados_atp(self) -> dict:
        """Campos do C.9.5 como estão na tela (texto e sim/não sem conversão; vida útil em anos)."""
        return {"classe_consequencia": self.classe_escolhida(),
                "atp_responsavel": self.atp_responsavel.text().strip(),
                "atp_dispensada": self.atp_dispensada.isChecked(),
                "atp_justificativa_dispensa": self.atp_justificativa.text().strip(),
                "vida_util_projeto_anos": self.vida_util_escolhida()}

    def numero_escolhido(self) -> str:
        return self.numero.text().strip()

    def edificio_alterado(self) -> bool:
        """O edifício (não as partes do projeto) mudou nesta janela?"""
        return (self.novo or self.nome.text() != self._nome_original or self.uso.text() != self._uso_original
                or self.titulo.text() != self._titulo_original
                or self.descricao.toPlainText() != self._descricao_original
                or self.modelo_estrutural() != self._modelo_original
                or any(valor != getattr(self.original, nome) for nome, valor in self.dados_atp().items())
                or self.tabela.alterado() or self.tabela_corpos.alterado() or self.tabela_juntas.alterado()
                or self._vento != self.original.vento
                or self._reducao != self.original.reducao_sobrecarga)

    def edificio_para_gravar(self, agora: datetime | str | None = None) -> Edificio:
        """O edifício que o OK grava: o conteúdo da janela e, se o edifício mudou (ou é novo),
        `modificado_em` atualizado pelo domínio (`marcar_alteracao_edificio`). Se só mudaram dados
        do projeto (norma, materiais, número...), a data do edifício fica como estava."""
        e = self.edificio()
        if self.edificio_alterado():
            marcar_alteracao_edificio(e, agora if agora is not None else self.relogio())
        return e

    # --- ações -------------------------------------------------------------------------
    def _nome_livre(self) -> str:
        nomes = {l.get("nome") for l in self.tabela.modelo.linhas}
        k = len(nomes) + 1
        while f"Pavimento {k}" in nomes:
            k += 1
        return f"Pavimento {k}"

    def adicionar_pavimento(self, abaixo: bool = False) -> None:
        """Insere um pavimento acima (ou abaixo) do selecionado. A cota sugerida encosta no
        selecionado; se invadir o vizinho, a pendência aparece e "Recalcular cotas" acerta."""
        modelo = self.tabela.modelo
        linhas = modelo.linhas
        r = self.tabela.currentIndex().row()
        altura = Pavimento().altura
        if not 0 <= r < len(linhas):
            # sem seleção: acima do mais alto ou abaixo do mais baixo
            validas = [i for i, l in enumerate(linhas) if isinstance(l.get("cota"), float)]
            r = (min if abaixo else max)(validas, key=lambda i: linhas[i]["cota"]) if validas else -1
        ref = linhas[r] if 0 <= r < len(linhas) else {}
        cota_ref = ref.get("cota") if isinstance(ref.get("cota"), float) else 0.0
        if abaixo:
            cota = cota_ref - altura if ref else 0.0
            posicao = r + 1 if ref else len(linhas)
        else:
            alt_ref = ref.get("altura") if isinstance(ref.get("altura"), float) else 0.0
            rep = ref.get("repeticoes") if isinstance(ref.get("repeticoes"), float) else 1.0
            cota = cota_ref + alt_ref * max(rep, 1.0) if ref else 0.0
            posicao = max(r, 0)
        nova = {"nome": self._nome_livre(), "tipo": "Tipo", "cota": round(cota, 9), "altura": altura,
                "repeticoes": 1.0, "id": novo_id()}
        modelo.beginInsertRows(modelo.index(0, 0).parent(), posicao, posicao)
        linhas.insert(posicao, nova)
        modelo.erros = {(rr + (rr >= posicao), k): e for (rr, k), e in modelo.erros.items()}
        modelo.endInsertRows()
        modelo.dadosAlterados.emit()
        self.tabela.selectRow(posicao)

    def encadear_cotas(self) -> None:
        e = self.edificio()
        e.encadear_cotas()
        self._gravar_cotas({p.id: p.cota for p in e.pavimentos})

    def pedir_cota(self, titulo_nivel: str, cota_atual: float) -> float | None:
        """Abre o diálogo de cota absoluta; devolve m ou None (cancelado). Separado para teste."""
        dialogo = DialogoDefinirCota(titulo_nivel, cota_atual, self)
        return dialogo.valor() if dialogo.exec() else None

    def definir_cota(self, pavimento_id: str, repeticao: int = 1, cota: float | None = None) -> float | None:
        """"Definir cota" (C.9.4): a ocorrência `repeticao` do pavimento passa a ter a cota absoluta
        pedida e todas as cotas se deslocam pelo domínio (`Edificio.definir_cota_absoluta`), na cópia
        de trabalho da janela; grava com o OK, num passo de desfazer. Erro (`CotaInvalida`) vira
        mensagem e nada muda. Devolve o deslocamento (m) ou None."""
        self.painel_corte.sair_do_modo_cota()
        e = self.edificio()
        inst = next((i for i in e.instancias() if i.pavimento_id == pavimento_id and i.indice == repeticao), None)
        titulo = inst.nome if inst is not None else "Pavimento"
        if cota is None:
            if inst is None:
                self.painel_corte.mostrar_mensagem("Nível não encontrado no edifício.", "erro")
                return None
            cota = self.pedir_cota(titulo, inst.cota)
            if cota is None:
                return None
        try:
            delta = e.definir_cota_absoluta(pavimento_id, cota, repeticao)
        except CotaInvalida as erro:
            self.painel_corte.mostrar_mensagem(f"Cota não definida: {erro}", "erro")
            return None
        self._gravar_cotas({p.id: p.cota for p in e.pavimentos})
        sinal = "+" if delta >= 0 else "−"
        self.painel_corte.mostrar_mensagem(
            f"{titulo} na cota {formatar_cota(cota)}; todas as cotas deslocadas de {sinal}{formatar_cota(abs(delta))}. "
            "Grava com o OK.", "ok")
        return delta

    def _gravar_cotas(self, novas: dict[str, float]) -> None:
        """Escreve cotas (m) na tabela pela mesma conversão de borda da edição manual."""
        modelo = self.tabela.modelo
        coluna = next(k for k, c in enumerate(modelo.colunas) if c.chave == "cota")
        un = modelo.colunas[coluna].unidade_efetiva()
        for r, linha in enumerate(modelo.linhas):
            if linha.get("id") in novas and isinstance(linha.get("cota"), float):
                modelo.setData(modelo.index(r, coluna),
                               u.formatar_numero(u.de_interna(novas[linha["id"]], "comprimento", un), 6))

    def selecionar_pavimento(self, pavimento_id: str) -> None:
        for r, linha in enumerate(self.tabela.modelo.linhas):
            if linha.get("id") == pavimento_id:
                self.tabela.selectRow(r)
                return

    def pavimento_selecionado(self) -> str | None:
        r = self.tabela.currentIndex().row()
        linhas = self.tabela.modelo.linhas
        return linhas[r].get("id") if 0 <= r < len(linhas) else None

    def sincronizar_com_projeto(self) -> None:
        """Depois do atalho para Critérios: se o usuário não mexeu na norma aqui, acompanha a do
        projeto (senão o OK desfaria a troca feita na outra janela)."""
        if self.norma.currentText() == self._norma_original:
            self.norma.setCurrentText(self.projeto.norma)
        self._norma_original = self.projeto.norma
        self._preencher_resumo_criterios()
        self._ao_mudar_norma()

    def _adicionar_simples(self, tabela: TabelaEditavel, rotulo: str) -> None:
        n = tabela.modelo.rowCount() + 1
        if rotulo == "corpo":
            tabela.modelo.adicionar_linha({"nome": f"Corpo {n}"})
        else:
            tabela.modelo.adicionar_linha({"nome": f"J{n}", "abertura": 0.02})

    def _remover_selecionada(self, tabela: TabelaEditavel) -> None:
        linha = tabela.currentIndex().row()
        if linha >= 0:
            tabela.modelo.remover_linha(linha)

    def _ao_mudar_corpos(self) -> None:
        nomes = tuple(str(l.get("nome") or "") for l in self.tabela_corpos.modelo.linhas)
        modelo = self.tabela_juntas.modelo
        modelo.colunas = colunas_juntas(nomes)
        for k in (1, 2):
            self.tabela_juntas.setItemDelegateForColumn(k, None)
        from estructo_ui.entrada import _DelegadoEscolha
        for k in (1, 2):
            d = _DelegadoEscolha(nomes, self.tabela_juntas)
            self.tabela_juntas._delegados.append(d)
            self.tabela_juntas.setItemDelegateForColumn(k, d)
        self._atualizar()

    # --- estado ------------------------------------------------------------------------
    def alterado(self) -> bool:
        return (self.edificio_alterado() or self.norma.currentText() != self._norma_original
                or self.numero.text().strip() != self.projeto.numero
                or self.durabilidade.alterado() or self.materiais.alterado())

    def _ao_mudar_norma(self) -> None:
        norma = self.norma.currentText()
        self.aviso_norma.setVisible(norma.startswith("NBR 6118:2014"))
        if norma != self._norma_original:
            # mesma regra da janela de critérios (C.7): a origem de todos os padrões muda com a norma
            afetados = cr.afetados({d.chave for d in cr.CATALOGO})
            self.invalidados.setText("Ao aplicar, a troca de norma invalida: " + "; ".join(afetados) + ".")
            self.faixa_invalidados.show()
        else:
            self.invalidados.setText("Nenhum resultado será invalidado.")
            self.faixa_invalidados.hide()
        self.durabilidade.definir_norma(norma)
        self.materiais.definir_norma(norma)
        self._atualizar()

    # --- C.9.5: classe de consequência, ATP e vida útil ---------------------------------------
    def atp_aplicavel(self) -> bool:
        """O grupo vale no perfil escolhido? Só no 2014 não (perfil desconhecido: vale, conservador)."""
        return self.norma.currentText() != PERFIL_NORMA_2014

    def justificativa_pendente(self) -> bool:
        return (self.atp_aplicavel() and self.atp_dispensada.isChecked()
                and not self.atp_justificativa.text().strip())

    def _ao_mudar_classe(self) -> None:
        """Troca para classe sem dispensa (CC3) com a dispensa marcada: desmarca e avisa (5.3.5)."""
        if self.atp_dispensada.isChecked() and not atp_pode_ser_dispensada(self.classe_escolhida()):
            self.atp_dispensada.setChecked(False)
            self.aviso_dispensa.show()
        self._atualizar()

    def _ao_mudar_dispensa(self) -> None:
        if self.atp_dispensada.isChecked():
            self.aviso_dispensa.hide()
        self._atualizar()

    def _ao_mudar_vida(self) -> None:
        self._vida_tocada = True
        self._atualizar()

    def _atualizar_atp(self) -> None:
        """Textos e habilitação do grupo; não altera nenhum valor (só `_ao_mudar_classe` desmarca)."""
        aplicavel = self.atp_aplicavel()
        self.faixa_atp_2014.setVisible(not aplicavel)
        self.campos_atp.setEnabled(aplicavel)
        classe = self.classe_escolhida()
        self.resumo_classe.setText(RESUMO_CASOS_TIPICOS.get(
            classe, f"Classe gravada no arquivo é desconhecida ({classe}): escolha CC1, CC2 ou CC3."))
        escopo = ESCOPO_ATP.get(classe)
        self.escopo_atp.setText(f"<b>Escopo da ATP:</b> {escopo}" if escopo else "")
        self.escopo_atp.setVisible(bool(escopo))
        dispensavel = atp_pode_ser_dispensada(classe)
        marcada = self.atp_dispensada.isChecked()
        # marcada numa classe sem dispensa (arquivo assim): continua habilitada para poder desmarcar
        self.atp_dispensada.setEnabled(dispensavel or marcada)
        self.atp_dispensada.setToolTip("" if dispensavel else
                                       f"Na {classe} a ATP é obrigatória: a dispensa só existe em CC1 e CC2 (5.3.5).")
        self.atp_justificativa.setEnabled(marcada)
        pendente = self.justificativa_pendente()
        self.atp_justificativa.setProperty("estado", "invalido" if pendente else "")
        self.atp_justificativa.style().unpolish(self.atp_justificativa)
        self.atp_justificativa.style().polish(self.atp_justificativa)
        self.aviso_justificativa.setVisible(pendente)
        vida = self.vida_util_escolhida()
        diferente = aplicavel and vida != VIDA_UTIL_PROJETO_PADRAO_ANOS
        self.aviso_vida.texto.setText(aviso_vida_util(vida) if diferente else "")
        self.aviso_vida.setVisible(diferente)

    def _atualizar(self) -> None:
        if not hasattr(self, "barra"):
            return   # sinais emitidos durante a montagem
        self._atualizar_atp()
        self.barra.atualizar()
        validas = self.tabela.valido() and self.tabela_corpos.valido() and self.tabela_juntas.valido()
        erros_dur = self.durabilidade.erros()
        erros_mat = self.materiais.erros()
        pode = (validas and self.alterado() and bool(self.nome.text().strip())
                and self.durabilidade.tabela.valido() and not erros_dur
                and self.materiais.tabela.valido() and not erros_mat
                and not self.justificativa_pendente())
        self.barra.botao_aplicar.setEnabled(pode)
        if validas and self.justificativa_pendente():
            self.barra.motivo.setText("Falta a justificativa da dispensa da ATP (aba Gerais)")
        elif validas and not self.materiais.tabela.valido():
            self.barra.motivo.setText("Há campo inválido em Materiais")
        elif validas and erros_mat:
            self.barra.motivo.setText("Há pendências em Materiais")
        elif validas and erros_dur:
            self.barra.motivo.setText("Há pendências em Durabilidade e incêndio")
        elif validas and not self.alterado():
            self.barra.motivo.setText("Nada alterado")
        elif validas:
            self.barra.motivo.setText("")
        e = self.edificio()
        # norma escolhida na janela: as regras do C.9.5 não se aplicam ao perfil 2014 (domínio)
        erros = [p.mensagem for p in validar(Projeto(edificios=[e], norma=self.norma.currentText()))
                 if p.severidade == ERRO
                 and not p.caminho.startswith(("obra", "edificios[0].nome"))]
        if not self.nome.text().strip():
            erros.insert(0, "Edifício sem nome.")
        todos = erros + erros_mat + erros_dur
        self.pendencias.setText(("Pendências: " + " • ".join(todos)) if todos
                                else "Sem pendências neste edifício.")
        self._redesenhar_corte(e)
        self._mostrar_resumo_reducao(e)
        self._mostrar_instancias()

    def _redesenhar_corte(self, e: Edificio | None = None) -> None:
        """Níveis = instâncias do domínio (repetições expandidas). O destaque do pavimento
        selecionado aparece com a aba Pavimentos ativa."""
        e = e or self.edificio()
        sel = self.pavimento_selecionado() if self.abas.currentIndex() == ABAS_EDIFICIO.index("Pavimentos") else None
        self.corte.definir_niveis([NivelCorte(i.pavimento_id, i.nome, i.cota, i.altura, i.pavimento_id == sel,
                                              i.indice) for i in e.instancias()])

    def _ao_mudar_selecao(self) -> None:
        if not hasattr(self, "barra"):
            return
        self._redesenhar_corte()
        self._mostrar_instancias()

    def _ao_clicar_no_corte(self, pavimento_id: str) -> None:
        """Clique no corte: vai para a aba Pavimentos e seleciona a linha."""
        self.mostrar_aba("Pavimentos")
        self.selecionar_pavimento(pavimento_id)

    def _mostrar_instancias(self) -> None:
        linha = self.tabela.currentIndex().row()
        if linha < 0 or linha >= len(self.tabela.modelo.linhas):
            self.instancias.setText("Selecione um pavimento na tabela ou no corte.")
            return
        dados = self.tabela.modelo.linhas[linha]
        e = self.edificio()
        alvo = next((p for p in e.pavimentos if (dados.get("id") and p.id == dados["id"])
                     or (not dados.get("id") and p.nome == dados.get("nome"))), None)
        if alvo is None:
            self.instancias.setText("")
            return
        inst = e.instancias_de(alvo.id)
        if len(inst) <= 1:
            self.instancias.setText(f"<b>{alvo.nome}</b><br>Ocorre uma vez (cota {_comprimento(alvo.cota)}).")
            return
        itens = "<br>".join(f"{i.nome}: cota {_comprimento(i.cota)}" for i in inst)
        self.instancias.setText(f"<b>{alvo.nome}</b> se repete {len(inst)} vezes.<br>"
                                f"Alterar este pavimento muda todas estas ocorrências:<br>{itens}")
