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

D.4.1 (pedido do Eng. Rodrigo, 05/11/2026; guia em `docs/interface/guia-de-textos.md`): rótulos curtos,
faixas de uma linha, explicações longas no botão de ajuda ⓘ (`estructo_ui.widgets.ajuda`); dados do
projeto inteiro (número, obra, norma) num grupo próprio na aba Gerais; espaçamentos em múltiplos do
token `ESPACOS.unidade_px`. Comportamento inalterado.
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
from estructo_ui.tema import ESPACOS
from estructo_ui.tema.qt import icone
from estructo_ui.widgets.ajuda import BotaoAjuda, com_ajuda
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
TIPO_ESTRUTURA = "Concreto armado e protendido"
# D.4.1 (revisão de textos, guia em docs/interface/guia-de-textos.md): rótulos curtos e faixas de uma
# linha na tela; explicação, norma completa e hipóteses no botão de ajuda (ⓘ).
COLUNAS_RESUMO_CRITERIOS = ("Tipo de elemento", "No catálogo", "Escritório", "Este edifício")
ROTULO_MODELO = {"IV": "Modelo IV — grelhas dos pavimentos + pórtico espacial",
                 "VI": "Modelo VI — lajes no modelo global"}
AVISO_MODELO = "Análise ainda não implementada: a escolha só fica registrada."
AJUDA_MODELO = ("A análise global ainda não existe no Estructo: o modelo escolhido fica gravado no edifício "
                "e será usado quando houver análise.\n\nPadrão: Modelo IV (hipótese adotada até decisão; "
                "dúvida D-05).")
TITULO_GRUPO_PROJETO = "Projeto (todos os edifícios)"
AJUDA_GRUPO_PROJETO = ("Estes dados são do projeto inteiro: valem para todos os edifícios.\n\n"
                       "Obra, cliente e endereço se editam em Propriedades do projeto.")
AVISO_NORMA_PROJETO = ("A norma vale para o projeto inteiro: todos os edifícios, critérios e cobrimentos.\n\n"
                       "NBR 6118:2026 é o padrão. O perfil NBR 6118:2014 existe só para validar contra o TQS "
                       "(V22/V23/V25 usam 2014).")
AVISO_NORMA_2014 = "Perfil 2014: só para validar contra o TQS."
AVISO_MATERIAIS_PROJETO = "Lista do projeto inteiro: a mesma em todos os edifícios."
AJUDA_MATERIAIS_PROJETO = ("Os materiais pertencem ao projeto, não ao edifício: alterar aqui muda a lista de "
                           "todos os edifícios. Grava com o OK desta janela.")
AVISO_DURABILIDADE_PROJETO = "Regiões e TRRF do projeto inteiro: os mesmos em todos os edifícios."
AJUDA_DURABILIDADE_PROJETO = ("Classe de agressividade por região, cobrimentos e situação de incêndio pertencem ao "
                              "projeto: alterar aqui muda todos os edifícios. Grava com o OK desta janela.")
AJUDA_TITULO = ("Título de apresentação em pranchas e relatórios. O nome continua sendo o identificador do "
                "edifício no projeto.")
# campos do Edificio que a janela edita; os demais (id, datas, campos futuros) passam do original intactos
CAMPOS_EDITADOS = ("nome", "uso", "titulo", "descricao", "pavimentos", "corpos", "juntas", "modelo_estrutural",
                   "classe_consequencia", "atp_responsavel", "atp_dispensada", "atp_justificativa_dispensa",
                   "vida_util_projeto_anos", "vento", "reducao_sobrecarga")
# C.9.5: textos da tela (os resumos normativos vêm do domínio, consequencia_6118)
TITULO_GRUPO_ATP = "ATP e vida útil"
AJUDA_ATP = ("Avaliação técnica de projeto (ATP) e vida útil de projeto, NBR 6118:2023/Em1:2026: classe de "
             "consequência (5.3, tabela 5.1), ATP (5.3.4 a 5.3.6) e vida útil (6.2.4).")
NOTA_DUVIDA_CC3 = "Na dúvida sobre a classe, adote CC3 (NBR 6118:2023/Em1:2026, 5.3.3)."
ROTULO_DISPENSA = "Dispensar ATP (acordo formal)"
AJUDA_DISPENSA = ("A dispensa só existe em CC1 e CC2 (NBR 6118:2023/Em1:2026, 5.3.5), por acordo formalizado "
                  "entre projetista e contratante. Registre o acordo na justificativa (documento, data e partes).")
AVISO_DISPENSA_DESMARCADA = "Dispensa desmarcada: na CC3 a ATP é obrigatória (5.3.5). A justificativa fica guardada."
AVISO_JUSTIFICATIVA = "Informe a justificativa da dispensa (5.3.5)."
AVISO_ATP_2014 = "Não se aplica ao perfil 2014; os valores ficam guardados."
AJUDA_ATP_2014 = ("Classe de consequência, ATP e vida útil de projeto são da NBR 6118:2023/Em1:2026. No perfil "
                  "NBR 6118:2014 (só validação contra o TQS) o grupo fica desabilitado e os valores continuam "
                  "gravados no edifício.")
AJUDA_VIDA = (f"Vida útil de projeto em anos. Os procedimentos da NBR 6118:2023/Em1:2026 consideram "
              f"{VIDA_UTIL_PROJETO_PADRAO_ANOS} anos (6.2.4); outro valor deve ser acordado com o contratante, "
              "conferindo durabilidade e cobrimentos.")
AJUDA_CORPOS = ("Corpos são partes do edifício separadas por junta. Corpos diferentes não se unem por "
                "coincidência de nível.\n\nJunta: liga dois corpos; abertura em cm.")
AJUDA_PAVIMENTOS = ("Lista de cima para baixo; selecione aqui ou no corte.\n\n"
                    "Cota N.O: cota absoluta do nível osso (Z global do edifício).\n"
                    "Altura: distância até o nível de cima (zero só na Fundação).\n"
                    "Repetições: quantas vezes o pavimento se repete (tipo).\n\n"
                    "Recalcular cotas: refaz as cotas de baixo para cima (cota + altura × repetições); "
                    "a do pavimento mais baixo fica como está.")
AJUDA_OCORRENCIAS = ("Um pavimento com repetições ocorre várias vezes no edifício. Alterar o pavimento muda "
                     "todas as ocorrências listadas.")
AJUDA_CRITERIOS = ("No catálogo: critérios disponíveis para o tipo.\n"
                   "Escritório: sobrescritas do escritório (valem em todos os edifícios).\n"
                   "Este edifício: sobrescritas do edifício e dos seus pavimentos.\n\n"
                   "Os critérios seguem a norma em uso (aba Gerais). O que for alterado na janela de critérios "
                   "grava com o OK daquela janela.")
AJUDA_GERENCIAMENTO = ("Somente leitura. Datas do edifício em hora local: \"Modificado em\" muda com o OK que "
                       "altera o edifício; \"—\" = desconhecida (arquivo anterior). A revisão do projeto sobe a "
                       "cada alteração gravada.")
AJUDA_COTA_DIALOGO = ("As cotas de todos os pavimentos se deslocam do mesmo valor; alturas e repetições não "
                      "mudam.\n\nGrava com o OK da janela Dados do edifício (um passo de desfazer).")
VIDA_UTIL_MAXIMA_ANOS = 500   # limite só do campo (digitação); o domínio exige inteiro > 0
_U = ESPACOS.unidade_px       # espaçamentos em múltiplos do token (D.4.1)


def aviso_vida_util(anos: int) -> str:
    return (f"{anos} anos, diferente do padrão de {VIDA_UTIL_PROJETO_PADRAO_ANOS} (6.2.4): "
            "confira durabilidade e cobrimentos.")


def _formulario(pai: QWidget | None = None) -> QFormLayout:
    """Formulário com rótulos à esquerda e espaçamentos do tema (D.4.1)."""
    formulario = QFormLayout(pai) if pai is not None else QFormLayout()
    formulario.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    formulario.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    formulario.setHorizontalSpacing(3 * _U)
    formulario.setVerticalSpacing(2 * _U)
    return formulario


def _nota(texto: str) -> QLabel:
    """Texto secundário curto (cor pelo tema, papel "secundario")."""
    rotulo = QLabel(texto)
    rotulo.setWordWrap(True)
    rotulo.setProperty("papel", "secundario")
    return rotulo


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
        coluna.setSpacing(2 * _U)
        formulario = _formulario()
        formulario.addRow("Cota atual", QLabel(formatar_cota(cota_atual)))
        un = u.unidade_de_apresentacao("comprimento")
        self.campo = CampoNumerico("comprimento", cota_atual, casas=3 if un == "m" else 1)
        self.campo.setObjectName("campoCotaAbsoluta")
        # D.4.1: a nota de duas linhas (deslocamento e gravação) passou para o ⓘ do campo
        self.rotulo_campo = com_ajuda("Cota absoluta (N.O)", "Definir cota", AJUDA_COTA_DIALOGO)
        formulario.addRow(self.rotulo_campo, self.campo)
        coluna.addLayout(formulario)
        coluna.addWidget(faixa_aviso(TEXTO_COTA_ABSOLUTA + ".", "info", "info"))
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
        self.divisor.setSizes([460, 860])          # C.9.7: corte mais largo (desenho-modelo)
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
            "Materiais": (self._aba_do_projeto(self.materiais, AVISO_MATERIAIS_PROJETO, AJUDA_MATERIAIS_PROJETO,
                                               "avisoMateriaisProjeto"), "materiais"),
            "Cobrimentos e incêndio": (self._aba_do_projeto(rolagem_d, AVISO_DURABILIDADE_PROJETO,
                                                            AJUDA_DURABILIDADE_PROJETO, "avisoDurabilidadeProjeto"),
                                       "info"),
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
        self.pendencias.setProperty("papel", "secundario")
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
        """Duas colunas: edifício e projeto (número, obra, norma) à esquerda; ATP e vida útil (C.9.5)
        à direita, porque o grupo da ATP depende do perfil normativo. Rolagem se a janela for baixa.
        D.4.1: o que é do projeto inteiro fica num grupo com esse título (antes, uma faixa por campo)."""
        conteudo = QWidget()
        conteudo.setMaximumWidth(1180)   # D.4.1 (V14): não esticar os campos em tela larga
        colunas = QHBoxLayout(conteudo)
        colunas.setSpacing(3 * _U)
        coluna = QVBoxLayout()
        coluna_dir = QVBoxLayout()
        for c in (coluna, coluna_dir):
            c.setSpacing(3 * _U)
        colunas.addLayout(coluna, 1)
        colunas.addLayout(coluna_dir, 1)

        dados = QGroupBox("Edifício")
        dados.setObjectName("grupoEdificio")
        formulario = _formulario(dados)
        self.nome = QLineEdit(edificio.nome)
        self.nome.setObjectName("nomeEdificio")
        self.uso = QLineEdit(edificio.uso)
        self.uso.setPlaceholderText("residencial, comercial, garagem…")
        self.titulo = QLineEdit(edificio.titulo)
        self.titulo.setObjectName("tituloEdificio")
        self.titulo.setPlaceholderText("ex.: Torre Norte")
        self.descricao = QPlainTextEdit(edificio.descricao)
        self.descricao.setObjectName("descricaoEdificio")
        self.descricao.setPlaceholderText("opcional")
        self.descricao.setFixedHeight(16 * _U)
        self.tipo_estrutura = QLabel(TIPO_ESTRUTURA)
        self.tipo_estrutura.setObjectName("tipoEstrutura")
        formulario.addRow("Nome", self.nome)
        formulario.addRow(com_ajuda("Título", "Título", AJUDA_TITULO), self.titulo)
        formulario.addRow("Uso", self.uso)
        formulario.addRow("Descrição", self.descricao)
        formulario.addRow("Estrutura", self.tipo_estrutura)
        coluna.addWidget(dados)

        # dados do projeto inteiro: número (editável), obra (só leitura; edita-se em Propriedades do
        # projeto) e norma em uso
        projeto = com_ajuda(QGroupBox(TITULO_GRUPO_PROJETO), TITULO_GRUPO_PROJETO, AJUDA_GRUPO_PROJETO)
        projeto.setObjectName("grupoProjeto")
        formulario_p = _formulario(projeto)
        self.numero = QLineEdit(self.projeto.numero)
        self.numero.setObjectName("numeroProjeto")
        self.numero.setPlaceholderText("ex.: 2026-031")
        formulario_p.addRow("Nº do projeto", self.numero)
        obra = self.projeto.obra
        local = ", ".join(x for x in (obra.endereco, obra.cidade, obra.uf) if x)
        self.campos_obra: dict[str, QLineEdit] = {}
        for chave, rotulo, valor in (("obra", "Obra", obra.nome), ("cliente", "Cliente", obra.cliente),
                                     ("local", "Endereço", local)):
            campo = QLineEdit(valor or "—")
            campo.setObjectName(f"obra_{chave}")
            campo.setReadOnly(True)
            self.campos_obra[chave] = campo
            formulario_p.addRow(rotulo, campo)
        self.norma = QComboBox()
        self.norma.setObjectName("normaProjeto")
        self.norma.addItems(PERFIS_NORMA)
        self.norma.setCurrentText(self.projeto.norma)
        self.rotulo_norma = com_ajuda("Norma", "Norma", AVISO_NORMA_PROJETO)
        formulario_p.addRow(self.rotulo_norma, self.norma)
        self.aviso_norma = self._faixa(AVISO_NORMA_2014, "ambar", "aviso", "avisoNorma2014",
                                       ("Perfil NBR 6118:2014", AVISO_2014))
        formulario_p.addRow(self.aviso_norma)
        self.faixa_invalidados = faixa_aviso("", "ambar", "aviso")
        self.faixa_invalidados.setObjectName("invalidados")
        self.invalidados = self.faixa_invalidados.findChildren(QLabel)[1]
        self.invalidados.setWordWrap(True)
        formulario_p.addRow(self.faixa_invalidados)
        coluna.addWidget(projeto)
        coluna.addStretch(1)

        coluna_dir.addWidget(self._grupo_atp(edificio))
        coluna_dir.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        rolagem.setWidget(conteudo)
        return rolagem

    @staticmethod
    def _faixa(texto: str, tipo: str, nome_icone: str, nome: str, ajuda: tuple[str, str] | None = None) -> QFrame:
        """Faixa (ícone + texto) com quebra de linha e o rótulo de texto acessível em `.texto`;
        `ajuda` = (título, texto) põe um ⓘ no fim da faixa com o detalhe (D.4.1)."""
        faixa = faixa_aviso(texto, tipo, nome_icone)
        faixa.setObjectName(nome)
        faixa.texto = faixa.findChildren(QLabel)[1]
        faixa.texto.setWordWrap(True)
        if ajuda is not None:
            faixa.botao_ajuda = BotaoAjuda(*ajuda)
            faixa.layout().addWidget(faixa.botao_ajuda, 0, Qt.AlignmentFlag.AlignVCenter)
        return faixa

    def _grupo_atp(self, edificio: Edificio) -> QWidget:
        """C.9.5: classe de consequência (tabela 5.1), ATP (5.3.4 a 5.3.6) e vida útil (6.2.4).
        Classe desconhecida no arquivo continua como item próprio até o usuário escolher.
        D.4.1: um formulário só (rótulos alinhados); o resumo da classe e a nota da CC3 vão para o ⓘ
        da classe; o detalhe da dispensa e da vida útil, para os ⓘ deles."""
        grupo = com_ajuda(QGroupBox(TITULO_GRUPO_ATP), TITULO_GRUPO_ATP, AJUDA_ATP)
        grupo.setObjectName("grupoATP")
        caixa = QVBoxLayout(grupo)
        caixa.setSpacing(2 * _U)
        self.faixa_atp_2014 = self._faixa(AVISO_ATP_2014, "ambar", "aviso", "avisoATP2014",
                                          ("Perfil NBR 6118:2014", AJUDA_ATP_2014))
        caixa.addWidget(self.faixa_atp_2014)
        self.campos_atp = QWidget()   # desabilitado inteiro no perfil 2014 (a faixa acima continua legível)
        formulario = _formulario(self.campos_atp)
        formulario.setContentsMargins(0, 0, 0, 0)
        self.classe = QComboBox()
        self.classe.setObjectName("classeConsequencia")
        for c in CLASSES_CONSEQUENCIA:
            self.classe.addItem(rotulo_classe(c), c)
        if edificio.classe_consequencia not in CLASSES_CONSEQUENCIA:
            self.classe.addItem(rotulo_classe(str(edificio.classe_consequencia)), edificio.classe_consequencia)
        self.classe.setCurrentIndex(self.classe.findData(edificio.classe_consequencia))
        rotulo_classe_ = com_ajuda("Classe de consequência", "Classe de consequência", "")
        self.ajuda_classe = rotulo_classe_.botao_ajuda   # texto do domínio, trocado com a classe
        formulario.addRow(rotulo_classe_, self.classe)
        self.escopo_atp = _nota("")
        self.escopo_atp.setObjectName("escopoATP")
        formulario.addRow("", self.escopo_atp)

        self.atp_responsavel = QLineEdit(edificio.atp_responsavel if isinstance(edificio.atp_responsavel, str) else "")
        self.atp_responsavel.setObjectName("atpResponsavel")
        self.atp_responsavel.setPlaceholderText("nome e registro profissional")
        formulario.addRow("Responsável ATP", self.atp_responsavel)
        self.atp_dispensada = QCheckBox(ROTULO_DISPENSA)
        self.atp_dispensada.setObjectName("atpDispensada")
        self.atp_dispensada.setChecked(edificio.atp_dispensada is True)
        self.linha_dispensa = com_ajuda(self.atp_dispensada, "Dispensa da ATP", AJUDA_DISPENSA)
        formulario.addRow("", self.linha_dispensa)
        self.atp_justificativa = QLineEdit(edificio.atp_justificativa_dispensa
                                           if isinstance(edificio.atp_justificativa_dispensa, str) else "")
        self.atp_justificativa.setObjectName("atpJustificativa")
        self.atp_justificativa.setPlaceholderText("documento, data e partes do acordo")
        formulario.addRow("Justificativa", self.atp_justificativa)
        self.aviso_justificativa = self._faixa(AVISO_JUSTIFICATIVA, "erro", "erro", "avisoJustificativaATP")
        formulario.addRow(self.aviso_justificativa)
        self.aviso_dispensa = self._faixa(AVISO_DISPENSA_DESMARCADA, "ambar", "aviso", "avisoDispensaDesmarcada")
        self.aviso_dispensa.hide()
        formulario.addRow(self.aviso_dispensa)

        self.vida_util = QSpinBox()
        self.vida_util.setObjectName("vidaUtilProjeto")
        self.vida_util.setRange(1, VIDA_UTIL_MAXIMA_ANOS)
        self.vida_util.setSuffix(" anos")
        vida = edificio.vida_util_projeto_anos
        self._vida_original_valida = (isinstance(vida, int) and not isinstance(vida, bool)
                                      and 1 <= vida <= VIDA_UTIL_MAXIMA_ANOS)
        self.vida_util.setValue(vida if self._vida_original_valida else VIDA_UTIL_PROJETO_PADRAO_ANOS)
        self._vida_tocada = False
        self.vida_util.setMaximumWidth(30 * _U)
        formulario.addRow(com_ajuda("Vida útil", "Vida útil de projeto", AJUDA_VIDA), self.vida_util)
        self.aviso_vida = self._faixa("", "ambar", "aviso", "avisoVidaUtil")
        formulario.addRow(self.aviso_vida)
        caixa.addWidget(self.campos_atp)
        return grupo

    def _aba_modelo(self, edificio: Edificio) -> QWidget:
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        coluna.setSpacing(3 * _U)
        grupo_modelo = QGroupBox("Modelo estrutural")
        caixa_m = QVBoxLayout(grupo_modelo)
        caixa_m.setSpacing(_U)
        self.grupo_modelo = QButtonGroup(self)
        self.botoes_modelo: dict[str, QRadioButton] = {}
        for k, modelo in enumerate(MODELOS_ESTRUTURAIS):
            botao = QRadioButton(ROTULO_MODELO.get(modelo, f"Modelo {modelo}"))
            botao.setObjectName(f"modelo{modelo}")
            botao.setChecked(edificio.modelo_estrutural == modelo)
            self.grupo_modelo.addButton(botao, k)
            self.botoes_modelo[modelo] = botao
            descricao = _nota(DESCRICOES_MODELO[modelo])
            descricao.setObjectName(f"descricaoModelo{modelo}")
            descricao.setContentsMargins(6 * _U, 0, 0, _U)   # alinhada ao texto do botão de rádio
            caixa_m.addWidget(botao)
            caixa_m.addWidget(descricao)
        if edificio.modelo_estrutural not in MODELOS_ESTRUTURAIS:
            caixa_m.addWidget(faixa_aviso(f"Modelo gravado no arquivo é desconhecido ({edificio.modelo_estrutural}): "
                                          "escolha um dos modelos acima.", "erro", "erro"))
        self.aviso_modelo = self._faixa(AVISO_MODELO, "ambar", "aviso", "avisoModelo",
                                        ("Modelo estrutural", AJUDA_MODELO))
        caixa_m.addWidget(self.aviso_modelo)
        coluna.addWidget(grupo_modelo)
        coluna.addWidget(self._grupo_corpos(edificio), 1)
        return pagina

    def _aba_pavimentos(self, edificio: Edificio) -> QWidget:
        pagina = QWidget()
        caixa = QVBoxLayout(pagina)
        caixa.setSpacing(3 * _U)
        grupo = com_ajuda(QGroupBox("Pavimentos"), "Pavimentos", AJUDA_PAVIMENTOS)
        grupo.setObjectName("grupoPavimentos")
        caixa_t = QVBoxLayout(grupo)
        linhas = [self._linha(p) for p in sorted(edificio.pavimentos, key=_ordem_vertical, reverse=True)]
        self.tabela = TabelaEditavel(COLUNAS_PAVIMENTOS, linhas)
        self.tabela.setObjectName("tabelaPavimentos")
        caixa_t.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        botoes.setSpacing(2 * _U)
        self.botao_adicionar = QPushButton("Adicionar acima")
        self.botao_adicionar_abaixo = QPushButton("Adicionar abaixo")
        self.botao_remover = QPushButton("Remover")
        self.botao_encadear = QPushButton("Recalcular cotas")
        self.botao_encadear.setToolTip("Cotas de baixo para cima: cota + altura × repetições.")
        for b in (self.botao_adicionar, self.botao_adicionar_abaixo, self.botao_remover, self.botao_encadear):
            botoes.addWidget(b)
        botoes.addStretch(1)
        caixa_t.addLayout(botoes)
        caixa.addWidget(grupo, 3)
        self.instancias = QLabel()
        self.instancias.setObjectName("quadroInstancias")
        self.instancias.setWordWrap(True)
        self.instancias.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.instancias.setContentsMargins(2 * _U, 2 * _U, 2 * _U, 2 * _U)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setWidget(self.instancias)
        grupo_i = com_ajuda(QGroupBox("Ocorrências"), "Ocorrências", AJUDA_OCORRENCIAS)
        grupo_i.setObjectName("grupoOcorrencias")
        QVBoxLayout(grupo_i).addWidget(rolagem)
        caixa.addWidget(grupo_i, 2)
        return pagina

    @staticmethod
    def _aba_do_projeto(conteudo: QWidget, aviso: str, ajuda: str, nome: str) -> QWidget:
        """Aba com dado do projeto (não do edifício): faixa de uma linha com ícone, texto e ⓘ no topo."""
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        coluna.setSpacing(2 * _U)
        coluna.addWidget(JanelaEdificio._faixa(aviso, "info", "info", nome, ("Dado do projeto", ajuda)))
        coluna.addWidget(conteudo, 1)
        return pagina

    def _grupo_corpos(self, edificio: Edificio) -> QWidget:
        grupo_cj = com_ajuda(QGroupBox("Corpos e juntas"), "Corpos e juntas", AJUDA_CORPOS)
        grupo_cj.setObjectName("grupoCorposJuntas")
        coluna = QVBoxLayout(grupo_cj)
        linha_cj = QHBoxLayout()
        linha_cj.setSpacing(3 * _U)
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
            linha_b.setSpacing(2 * _U)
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
        grupo = com_ajuda(QGroupBox("Critérios por tipo de elemento"), "Critérios", AJUDA_CRITERIOS)
        grupo.setObjectName("grupoResumoCriterios")
        caixa = QVBoxLayout(grupo)
        caixa.setSpacing(2 * _U)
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
        caixa.addWidget(self.resumo_criterios, 1)
        linha = QHBoxLayout()
        linha.setSpacing(2 * _U)
        self.botao_criterios = QPushButton(icone("criterios"), "Abrir critérios…")
        self.botao_criterios.setObjectName("atalhoCriterios")
        linha.addWidget(self.botao_criterios)
        linha.addWidget(_nota("Duplo clique num tipo abre os critérios dele."), 1)
        caixa.addLayout(linha)
        coluna.addWidget(grupo, 1)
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
        grupo = com_ajuda(QGroupBox("Controle do projeto"), "Controle do projeto", AJUDA_GERENCIAMENTO)
        grupo.setObjectName("grupoGerenciamento")
        grupo.setMaximumWidth(150 * _U)
        formulario = _formulario(grupo)
        autores = ", ".join(self.projeto.obra.autores)
        self.campos_gerenciamento: dict[str, QLineEdit] = {}
        for chave, rotulo, valor in (
                ("revisao", "Revisão do projeto", str(self.projeto.revisao)),
                ("autores", "Autores", autores),
                ("criado", "Criado em", formatar_data_hora(edificio.criado_em)),
                ("alterado", "Modificado em", formatar_data_hora(edificio.modificado_em)),
                ("id_edificio", "ID do edifício", edificio.id),
                ("id_projeto", "ID do projeto", self.projeto.id)):
            campo = QLineEdit(valor or "—")
            campo.setObjectName(f"gerenciamento_{chave}")
            campo.setReadOnly(True)
            self.campos_gerenciamento[chave] = campo
            formulario.addRow(rotulo, campo)
        coluna.addWidget(grupo)
        coluna.addStretch(1)
        return pagina

    def _aba_cargas(self) -> QWidget:
        """Acessos às janelas de cargas: vento (C.12.2) e redução de sobrecarga (C.13.2), cada uma em
        janela própria. Nenhum dado é criado aqui; o que for editado nelas grava com o OK desta janela.
        D.4.1: descrição e "grava com o OK" saíram da tela para o ⓘ de cada grupo (o resumo já diz
        "alterado, grava com o OK" quando há mudança)."""
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        coluna.setSpacing(3 * _U)
        self.botoes_cargas: dict[str, QPushButton] = {}
        for chave, titulo, texto, ajuda in (
                ("vento", "Vento (NBR 6123)", "Editor de vento…",
                 "Velocidade básica, categoria de rugosidade, fatores e coeficientes de arrasto do edifício.\n\n"
                 "O que for editado grava com o OK desta janela, junto com os demais dados do edifício "
                 "(um passo de desfazer)."),
                ("reducao", "Redução de sobrecarga (NBR 6120)", "Definir redução…",
                 "Redução das cargas variáveis acumuladas nos pilares e fundações conforme o número de "
                 "pavimentos.\n\nO que for editado grava com o OK desta janela, junto com os demais dados do "
                 "edifício (um passo de desfazer).")):
            grupo = com_ajuda(QGroupBox(titulo), titulo, ajuda)
            grupo.setObjectName(f"grupo_{chave}")
            linha = QHBoxLayout(grupo)
            linha.setSpacing(2 * _U)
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
            f"{titulo} em {formatar_cota(cota)} (todas as cotas {sinal}{formatar_cota(abs(delta))}). "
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
            self.invalidados.setText("Trocar a norma invalida: " + "; ".join(afetados) + ".")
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
        # D.4.1: o resumo da classe (domínio) e a nota da CC3 ficam no ⓘ da classe
        resumo = RESUMO_CASOS_TIPICOS.get(
            classe, f"Classe gravada no arquivo é desconhecida ({classe}): escolha CC1, CC2 ou CC3.")
        self.ajuda_classe.definir_texto("Classe de consequência", f"{resumo}\n\n{NOTA_DUVIDA_CC3}")
        escopo = ESCOPO_ATP.get(classe)
        self.escopo_atp.setText(f"Escopo da ATP: {escopo}" if escopo else "")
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
        tipos = {p.id: p.tipo for p in e.pavimentos}           # C.9.7: regras do desenho-modelo
        self.corte.definir_terreno(e.vento.cota_terreno if e.vento is not None else None)
        self.corte.definir_niveis([NivelCorte(i.pavimento_id, i.nome, i.cota, i.altura, i.pavimento_id == sel,
                                              i.indice, tipos.get(i.pavimento_id, "")) for i in e.instancias()])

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
            self.instancias.setText(f"<b>{alvo.nome}</b>: ocorre uma vez (cota {_comprimento(alvo.cota)}).")
            return
        itens = "<br>".join(f"{i.nome}: cota {_comprimento(i.cota)}" for i in inst)
        self.instancias.setText(f"<b>{alvo.nome}</b> se repete {len(inst)} vezes; alterar muda todas:<br>{itens}")
