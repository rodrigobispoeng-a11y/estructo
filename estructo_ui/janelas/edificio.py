"""Dados do edifício (ENT-02, ENT-03), itens C.3 e C.9.2.

Janela larga em duas partes, aberta para editar um edifício ou ao criar um novo:
- à esquerda, fixo em todas as abas, o corte esquemático (`estructo_ui.widgets.corte_esquematico`,
  desenho provisório até o modelo do Eng. Rodrigo), com zoom; destaca o pavimento selecionado
  quando a aba Pavimentos está ativa, e o clique nele seleciona o pavimento;
- à direita, as abas: Gerais (identificação, dados da obra só leitura, norma em uso, tipo de
  estrutura), Modelo (IV/VI só registrado; corpos e juntas), Pavimentos (tabela e instâncias),
  Materiais (editor do C.4), Cobrimentos e incêndio (editor do C.6), Cargas (vento C.12 e redução
  C.13 em construção), Critérios (resumo por tipo de elemento e atalho) e Gerenciamento (leitura).

Norma, número do projeto, materiais, cobrimentos e critérios são do projeto inteiro, e a tela diz
isso. O OK grava tudo num único comando do `QUndoStack` (`AplicarDadosEdificio`). Nenhum cálculo
de engenharia aqui: cotas encadeadas, instâncias e a translação de cotas ("Definir cota", C.9.4)
vêm do domínio.

C.9.4 (decisões do Eng. Rodrigo, 05/11/2026): edifício novo começa com a Fundação de pé-direito
0,00 m (`novo_edificio`); "Definir cota" no corte aplica `Edificio.definir_cota_absoluta` na cópia
de trabalho da janela (a cota é absoluta: Z global do edifício, DUVIDAS D-08); título, descrição,
número do projeto e datas de criação/alteração; o OK que altera o edifício chama
`marcar_alteracao_edificio`.
"""
from __future__ import annotations

import copy
from dataclasses import fields
from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QGroupBox, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QPlainTextEdit, QPushButton, QRadioButton, QScrollArea, QSplitter, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from estructo import criterios as cr
from estructo import unidades as u
from estructo.modelo import (
    DESCRICOES_MODELO, ERRO, MODELOS_ESTRUTURAIS, PERFIS_NORMA, TIPOS_PAVIMENTO,
    CotaInvalida, Corpo, Edificio, Junta, Pavimento, Projeto, marcar_alteracao_edificio, novo_edificio, novo_id,
    validar,
)
from estructo_ui.entrada import BarraAplicarCancelar, CampoNumerico, Coluna, TabelaEditavel
from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.janelas.criterios import AVISO_2014, SubstituirCriterios
from estructo_ui.janelas.durabilidade import EditorDurabilidade, SubstituirDurabilidade
from estructo_ui.janelas.materiais import EditorMateriais, SubstituirMateriais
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
CAMPOS_EDITADOS = ("nome", "uso", "titulo", "descricao", "pavimentos", "corpos", "juntas", "modelo_estrutural")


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
        self.botao_criterios.clicked.connect(lambda: self.comandoPedido.emit("projeto.criterios"))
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
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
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
        self.aviso_numero = faixa_aviso(AVISO_NUMERO_PROJETO, "info", "info")
        self.aviso_numero.setObjectName("avisoNumeroProjeto")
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
        caixa_n.addWidget(faixa_aviso(AVISO_NORMA_PROJETO, "info", "info"))
        self.aviso_norma = faixa_aviso(AVISO_2014)
        caixa_n.addWidget(self.aviso_norma)
        self.faixa_invalidados = faixa_aviso("", "ambar", "aviso")
        self.faixa_invalidados.setObjectName("invalidados")
        self.invalidados = self.faixa_invalidados.findChildren(QLabel)[1]
        self.invalidados.setWordWrap(True)
        caixa_n.addWidget(self.faixa_invalidados)
        coluna.addWidget(grupo_norma)

        grupo_tipo = QGroupBox("Tipo de estrutura")
        caixa_t = QVBoxLayout(grupo_tipo)
        self.tipo_estrutura = faixa_aviso(TIPO_ESTRUTURA, "info", "info")
        self.tipo_estrutura.setObjectName("tipoEstrutura")
        caixa_t.addWidget(self.tipo_estrutura)
        coluna.addWidget(grupo_tipo)
        coluna.addStretch(1)
        return pagina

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
        aviso = QLabel("O que for alterado na janela de critérios grava com o OK daquela janela.")
        aviso.setStyleSheet(f"color:{CORES.texto_secundario};")
        linha.addWidget(aviso, 1)
        coluna.addLayout(linha)
        self._preencher_resumo_criterios()
        return pagina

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
        """Só os acessos: as janelas de vento (C.12) e redução de sobrecarga (C.13) ainda não existem,
        e nenhum dado de domínio é criado aqui."""
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        self.botoes_cargas: dict[str, QPushButton] = {}
        for chave, titulo, texto, item, descricao in (
                ("vento", "Vento (NBR 6123)", "Editor de vento…", "C.12",
                 "Velocidade básica, categoria de rugosidade, fatores e coeficientes de arrasto do edifício."),
                ("reducao", "Redução de sobrecarga (NBR 6120)", "Definir redução…", "C.13",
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
            botao.setEnabled(False)
            botao.setToolTip(f"Em construção ({item})")
            self.botoes_cargas[chave] = botao
            linha.addWidget(botao)
            linha.addWidget(faixa_aviso(f"em construção ({item}): janela própria ainda não implementada"), 1)
            caixa.addLayout(linha)
            coluna.addWidget(grupo)
        coluna.addStretch(1)
        return pagina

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
                    "modelo_estrutural": self.modelo_estrutural()}
        assert set(editados) == set(CAMPOS_EDITADOS)
        for nome, valor in editados.items():
            setattr(e, nome, valor)
        return e

    def numero_escolhido(self) -> str:
        return self.numero.text().strip()

    def edificio_alterado(self) -> bool:
        """O edifício (não as partes do projeto) mudou nesta janela?"""
        return (self.novo or self.nome.text() != self._nome_original or self.uso.text() != self._uso_original
                or self.titulo.text() != self._titulo_original
                or self.descricao.toPlainText() != self._descricao_original
                or self.modelo_estrutural() != self._modelo_original
                or self.tabela.alterado() or self.tabela_corpos.alterado() or self.tabela_juntas.alterado())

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

    def _atualizar(self) -> None:
        if not hasattr(self, "barra"):
            return   # sinais emitidos durante a montagem
        self.barra.atualizar()
        validas = self.tabela.valido() and self.tabela_corpos.valido() and self.tabela_juntas.valido()
        erros_dur = self.durabilidade.erros()
        erros_mat = self.materiais.erros()
        pode = (validas and self.alterado() and bool(self.nome.text().strip())
                and self.durabilidade.tabela.valido() and not erros_dur
                and self.materiais.tabela.valido() and not erros_mat)
        self.barra.botao_aplicar.setEnabled(pode)
        if validas and not self.materiais.tabela.valido():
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
        erros = [p.mensagem for p in validar(Projeto(edificios=[e])) if p.severidade == ERRO
                 and not p.caminho.startswith(("obra", "edificios[0].nome"))]
        if not self.nome.text().strip():
            erros.insert(0, "Edifício sem nome.")
        todos = erros + erros_mat + erros_dur
        self.pendencias.setText(("Pendências: " + " • ".join(todos)) if todos
                                else "Sem pendências neste edifício.")
        self._redesenhar_corte(e)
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
