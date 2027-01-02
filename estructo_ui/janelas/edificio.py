"""Dados do edifício (ENT-02, ENT-03; C.3 e D.2F).

Como os Dados do edifício do TQS: corte esquemático à esquerda e abas Gerais, Modelo,
Pavimentos, Materiais, Cobrimentos e Critérios. Todos os parâmetros principais do edifício são
definidos na criação (pedido do Eng. Rodrigo, 07/11/2026). Edita uma cópia; OK troca o conteúdo de
uma vez, com um passo de desfazer.
"""
from __future__ import annotations

import copy
import math
import re

from PySide6.QtGui import QUndoCommand
from dataclasses import astuple
from dataclasses import fields as _campos
from pathlib import Path

from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QFrame, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QRadioButton, QScrollArea, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout, QWidget,
)
import shiboken6
from PySide6.QtCore import QLocale, Qt, QTimer, Signal

from estructo import criterios as cr
from estructo.modelo.invalidacao import invalidar_edificio
from estructo.modelo import (
    cotas_encadeadas,
    AVISO, CLASSES_FCK, DESCRICAO_MODELO, ERRO, EXPLICACAO_MODELO, MODELOS_ESTRUTURAIS, PERFIS_NORMA, TIPOS_FUNDACAO, TIPOS_PAVIMENTO,
    USOS_EDIFICIO, Corpo, Edificio, Junta, Pavimento, Projeto, garantir_fundacao, nomes_automaticos, problemas_fundacao,
    validar,
)
from estructo.normas import durabilidade_6118 as dur
from estructo.modelo.vento import (
    CATEGORIAS_RUGOSIDADE, CLASSES_EDIFICACAO, DESCRICAO_CATEGORIA, DESCRICAO_CLASSE, FAIXA_CA, FAIXA_EXCENTRICIDADE,
    FAIXA_S, FAIXA_V0, CasoVento, Vento,
)
from estructo.modelo import pre_moldado as pm
from estructo.modelo.empuxo import METODOS_EMPUXO, PHI_MAXIMO, Empuxo
from estructo.normas.isopletas import MapaInvalido, ler_mapa
from estructo_ui.corte_esquematico import CorteEsquematico
from estructo_ui.mapa_isopletas import MapaIsopletasWidget
from estructo.unidades import de_interna, formatar_numero
from estructo_ui.entrada import BarraAplicarCancelar, CampoNumerico, Coluna, TabelaEditavel
from estructo_ui.tema import CORES
from estructo.modelo.obra import UFS, formatar_documento, juntar, problema_documento, registro_crea, separar
from estructo_ui.tema.qt import pintar
from estructo_ui.textos_tela import sem_codigos

FCK_DO_EDIFICIO = "Do edifício"
OPCOES_FCK_PLANTA = (FCK_DO_EDIFICIO, *(f"C{f:g}" for f in CLASSES_FCK))


def niveis_para_texto(niveis) -> str:
    """K.9a: níveis auxiliares da planta no texto da tabela, "n = desnível (m)" separados por ";" (desnível positivo
    para baixo, como o DFS). Ex.: "1 = 1,40"."""
    return "; ".join(f"{n.numero} = {formatar_numero(n.desnivel, 3)}" for n in niveis)


def niveis_do_texto(texto, anteriores=()) -> list:
    """Inverso de `niveis_para_texto`. Mantém nome e id do nível de mesmo número; o que não se lê vira nível com
    número 0 ou desnível NaN, que a validação acusa (nada some calado)."""
    from estructo.modelo import NivelAuxiliar
    por_numero = {n.numero: n for n in anteriores}
    saida = []
    for parte in str(texto or "").split(";"):
        if not parte.strip():
            continue
        numero_txt, _, desnivel_txt = parte.partition("=")
        try:
            numero = int(numero_txt.strip())
        except ValueError:
            numero = 0
        try:
            desnivel = float(desnivel_txt.strip().replace(",", "."))
        except ValueError:
            desnivel = float("nan")
        antigo = por_numero.get(numero)
        nivel = NivelAuxiliar(numero, desnivel, antigo.nome if antigo else "")
        if antigo:
            nivel.id = antigo.id
        saida.append(nivel)
    return saida


def _temperatura_para_linha(p) -> dict:
    """TR.4: os cinco valores do pavimento na tabela de temperatura; vazio = sem a ação."""
    t1, t2 = getattr(p, "temperatura", None) or (None, None), getattr(p, "temperatura_2", None) or (None, None)
    r = getattr(p, "retracao", None)
    return {chave: None if v is None else float(v)
            for chave, v in (("temp1_uniforme", t1[0]), ("temp1_faces", t1[1]), ("temp2_uniforme", t2[0]),
                             ("temp2_faces", t2[1]), ("retracao", None if r is None else abs(r)))}


def _temperatura_da_linha(linha: dict) -> dict:
    """Inverso de `_temperatura_para_linha`; o par todo vazio ou zero é None (sem a ação)."""
    def valor(chave):
        v = linha.get(chave)
        return float(v) if isinstance(v, (int, float)) else 0.0
    t1 = (valor("temp1_uniforme"), valor("temp1_faces"))
    t2 = (valor("temp2_uniforme"), valor("temp2_faces"))
    return {"temperatura": t1 if any(t1) else None, "temperatura_2": t2 if any(t2) else None,
            "retracao": valor("retracao") or None}


def _fck_para_texto(valor) -> str:
    return f"C{valor:g}" if isinstance(valor, (int, float)) and not isinstance(valor, bool) else FCK_DO_EDIFICIO


def _fck_do_texto(texto) -> float | None:
    if isinstance(texto, str) and texto.startswith("C"):
        try:
            return float(texto[1:])
        except ValueError:
            return None
    return None


PE_DIREITO_NOVO = 3.0   # m, pé-direito do pavimento acrescentado pelos botões


def _guardar_primeiros(linhas: list[dict]) -> None:
    """Guarda em cada linha (chave interna `_primeiro`, fora das colunas) a distância da primeira repetição dela até a
    última repetição da linha de baixo, pelas cotas atuais. O encadeamento a mantém no pavimento que se repete (o
    pé-direito dele é a distância entre as repetições). Linhas de cima para baixo, como na tabela."""
    for k in range(len(linhas) - 1):
        cima, baixo = linhas[k], linhas[k + 1]
        c, b = cima.get("cota"), baixo.get("cota")
        pe, rep = baixo.get("pe_direito"), baixo.get("repeticoes")
        if all(isinstance(v, float) for v in (c, b, pe, rep)):
            cima["_primeiro"] = round(c - (b + pe * (max(rep, 1.0) - 1)), 9)
        else:
            cima.pop("_primeiro", None)
    if linhas:
        linhas[-1].pop("_primeiro", None)

COLUNAS_PAVIMENTOS = [
    Coluna("nome", "Pavimento", obrigatorio=True),
    Coluna("tipo", "Tipo", opcoes=TIPOS_PAVIMENTO),
    Coluna("cota", "Cota", grandeza="comprimento", casas=3, obrigatorio=True),
    # pé-direito ATÉ O PAVIMENTO DE BAIXO, como no TQS (pedido do Eng. Rodrigo, 26/11/2026): o da fundação, que não tem
    # pavimento abaixo, é zero; o do térreo é a distância da fundação ao térreo
    Coluna("pe_direito", "Pé-direito", grandeza="comprimento", casas=3, minimo=0.0, obrigatorio=True),
    Coluna("repeticoes", "Repetições", grandeza="adimensional", casas=0, minimo=1, obrigatorio=True),
    # fck diferenciado por planta, escolhido na lista das classes (pedido de 09/11/2026);
    # "Do edifício" = o da aba Materiais
    Coluna("fck", "fck vigas\ne lajes", opcoes=OPCOES_FCK_PLANTA),
    Coluna("fck_pilares", "fck\npilares", opcoes=OPCOES_FCK_PLANTA),
    # pavimento com elementos protendidos (lajes protendidas): vigas e lajes recebem o fck dos protendidos (23/11/2026)
    Coluna("protendido", "Protendido", opcoes=("Não", "Sim")),
    # K.9a (D-112): níveis auxiliares (PAX do TQS), "n = desnível em m" (positivo para baixo), separados por ";"
    Coluna("niveis_auxiliares", "Níveis aux.\n(n = desnível, m)"),
    # EO.5 (07/12/2026, D-1350): a sigla do pavimento no código da folha; vazia = a do nome (TER, SUP, HALL, COB, ATC)
    Coluna("sigla", "Sigla no\ncódigo"),
]
# TR.4 (24/12/2026, D-2741): temperatura e retração de cada pavimento, em °C; as linhas são as da tabela de pavimentos
TEMPERATURA_MAXIMA = 100.0
COLUNAS_TEMPERATURA = [
    Coluna("nome", "Pavimento", editavel=False),
    Coluna("temp1_uniforme", "Temperatura 1\nuniforme (°C)", grandeza="adimensional", unidade="", casas=1,
           minimo=-TEMPERATURA_MAXIMA, maximo=TEMPERATURA_MAXIMA),
    Coluna("temp1_faces", "Temperatura 1\nentre faces (°C)", grandeza="adimensional", unidade="", casas=1,
           minimo=-TEMPERATURA_MAXIMA, maximo=TEMPERATURA_MAXIMA),
    Coluna("temp2_uniforme", "Temperatura 2\nuniforme (°C)", grandeza="adimensional", unidade="", casas=1,
           minimo=-TEMPERATURA_MAXIMA, maximo=TEMPERATURA_MAXIMA),
    Coluna("temp2_faces", "Temperatura 2\nentre faces (°C)", grandeza="adimensional", unidade="", casas=1,
           minimo=-TEMPERATURA_MAXIMA, maximo=TEMPERATURA_MAXIMA),
    Coluna("retracao", "Retração\nequivalente (°C)", grandeza="adimensional", unidade="", casas=1, minimo=0.0,
           maximo=TEMPERATURA_MAXIMA),
]
COLUNAS_CORPOS = [Coluna("nome", "Corpo", obrigatorio=True)]
# VEN-02 (pedido de 09/11/2026): casos de vento como a tabela do TQS; Ca vazio = não informado (cálculo no G05)
COLUNAS_CASOS_VENTO = [
    Coluna("angulo", "Ângulo", grandeza="angulo", casas=1, minimo=0.0, maximo=math.radians(359.9), obrigatorio=True),
    Coluna("ca", "Ca", grandeza="adimensional", casas=2, minimo=FAIXA_CA[0], maximo=FAIXA_CA[1]),
    Coluna("cota_inicial", "Cota inicial", grandeza="comprimento", casas=2),
]


def proximo_angulo_vento(usados) -> float:
    """Ângulo de um caso novo: o primeiro múltiplo de 45° ainda livre (rad)."""
    livres = {round(math.degrees(a), 6) for a in usados if isinstance(a, (int, float))}
    for graus in range(0, 360, 45):
        if graus not in livres:
            return math.radians(graus)
    return 0.0


def colunas_juntas(nomes_corpos: tuple[str, ...]) -> list[Coluna]:
    return [Coluna("nome", "Junta"), Coluna("corpo_a", "Corpo A", opcoes=nomes_corpos),
            Coluna("corpo_b", "Corpo B", opcoes=nomes_corpos),
            Coluna("abertura", "Abertura", grandeza="dimensao_secao", casas=1, minimo=0.0001)]


def _atualizar_por_id(alvo: list, origem: list) -> None:
    """Põe em `alvo` o conteúdo de `origem` mantendo a identidade da lista e dos objetos de mesmo
    id: outros comandos do desfazer (inserir pilar, alterar viga) guardam essas referências."""
    existentes = {o.id: o for o in alvo}
    novos = []
    for item in origem:
        destino = existentes.get(item.id)
        if destino is None:
            novos.append(copy.deepcopy(item))
            continue
        for f in _campos(type(item)):
            valor = getattr(item, f.name)
            if f.name in ("vigas", "pilares") and isinstance(valor, list):
                _atualizar_por_id(getattr(destino, f.name), valor)
            else:
                setattr(destino, f.name, copy.deepcopy(valor))
        novos.append(destino)
    alvo[:] = novos


CONFIG_DE_DESENHO = ("esquema_plotagem", "config_dwg", "estilos_anotacao", "estilos_plotagem", "hachuras", "planta_cargas")
# JA.0 (15/12/2026): os campos que a janela edita; todo o resto do edifício e de cada planta segue do original
EDITADOS_EDIFICIO = frozenset({
    "id", "nome", "uso", "pavimentos", "corpos", "juntas", "fundacao", "norma", "modelo_estrutural", "fck", "fck_pilares",
    "fck_fundacoes", "fck_protendidos", "fck_vigas_protendidas", "caa", "controle_rigoroso", "caa_nota_a", "caa_nota_b",
    "cobrimentos_usuario", "justificativa_cobrimento", "vento", "empuxo", "pilares", "tipo_estrutura", "pre_moldado",
    *CONFIG_DE_DESENHO})
EDITADOS_PAVIMENTO = frozenset({"id", "nome", "cota", "pe_direito", "tipo", "repeticoes", "fck", "fck_pilares",
                                "protendido", "sigla", "niveis_auxiliares", "temperatura", "temperatura_2", "retracao"})
RECALCULADOS_NA_PLANTA = ("muros", "escadas", "cortinas")     # `niveis.sincronizar_niveis` grava neles


def _campos_nao_editados(classe, editados) -> list[str]:
    return [f.name for f in _campos(classe) if f.name not in editados]


def _pilar_para_ler(pilar):
    """JA.1: cópia rasa do pilar com cópias rasas dos lances (o que `sincronizar_lances` e `pilar_inclinado.atualizar`
    gravam), para a montagem só para ler não mexer no original."""
    novo = copy.copy(pilar)
    novo.lances = [copy.copy(lc) for lc in pilar.lances]
    return novo

class SubstituirEdificio(QUndoCommand):
    """Troca o conteúdo do edifício (mantém o objeto e o ID)."""

    def __init__(self, projeto: Projeto, edificio: Edificio, novo: Edificio) -> None:
        super().__init__(f"Alterar {edificio.nome}")
        self.projeto, self.alvo = projeto, edificio
        self.antes, self.depois = copy.deepcopy(edificio), copy.deepcopy(novo)
        pm.preparar_misto(self.depois, self.antes.tipo_estrutura)                       # D-4611
        self.ligou_pre_moldados = False

    def _aplicar(self, origem: Edificio) -> None:
        # anotações, folhas e o registro do processamento não se editam nesta janela: ficam como estão
        # no modelo (o desfazer não pode devolver uma folha de "Atualizar" para "Emitida", D-21)
        for nome in (f.name for f in _campos(Edificio) if f.name not in ("id", "anotacoes", "folhas", "processamento")):
            if nome in ("pavimentos", "pilares"):
                _atualizar_por_id(getattr(self.alvo, nome), getattr(origem, nome))
            else:
                setattr(self.alvo, nome, copy.deepcopy(getattr(origem, nome)))
        # P.6c7d e K.10a: muros e escadas com nível vinculado acompanham as cotas e os pés-direitos novos (no desfazer,
        # o estado de antes já é coerente e nada muda)
        from estructo.modelo.niveis import sincronizar_niveis
        sincronizar_niveis(self.alvo)

    def redo(self) -> None:
        self._aplicar(self.depois)
        self.ligou_pre_moldados = pm.ligar_funcionalidade(self.projeto, self.alvo)       # PRE.3
        self.projeto.registrar_alteracao()
        invalidar_edificio(self.projeto, self.alvo, self.antes)     # H.4b, PRC-04

    def undo(self) -> None:
        self._aplicar(self.antes)
        if self.ligou_pre_moldados:
            self.projeto.funcionalidades = [f for f in self.projeto.funcionalidades if f != pm.FUNCIONALIDADE]
        self.projeto.registrar_alteracao()
        invalidar_edificio(self.projeto, self.alvo, self.depois)    # desfazer também marca (D-21)


class OperacaoEdificios(QUndoCommand):
    """Duplicar ou apagar edifício (botão direito no edifício da árvore, pedido de 21/11/2026): a ação mexe só nas
    listas de edifícios e de critérios do projeto; o desfazer volta as listas de antes (os objetos são os mesmos)."""

    def __init__(self, projeto: Projeto, texto: str, acao) -> None:
        super().__init__(texto)
        self.projeto, self.acao = projeto, acao
        self.antes = self._foto()
        self.depois = None

    def _foto(self):
        """As listas do projeto e, de cada edifício, o que as variantes trocam (ligação e lista de emissão)."""
        p = self.projeto
        return (list(p.edificios), list(p.criterios),
                [(e, e.variante_de, dict(e.variante), list(e.folhas), list(e.documentos), list(e.vistas_folha))
                 for e in p.edificios])

    def _voltar(self, foto) -> None:
        edificios, criterios, campos = foto
        self.projeto.edificios, self.projeto.criterios = list(edificios), list(criterios)
        for e, variante_de, variante, folhas, documentos, vistas in campos:
            e.variante_de, e.variante = variante_de, dict(variante)
            e.folhas, e.documentos, e.vistas_folha = list(folhas), list(documentos), list(vistas)

    def redo(self) -> None:
        if self.depois is None:
            self.acao(self.projeto)
            self.depois = self._foto()
        else:
            self._voltar(self.depois)
        self.projeto.registrar_alteracao()

    def undo(self) -> None:
        self._voltar(self.antes)
        self.projeto.registrar_alteracao()


def duplicar(projeto: Projeto, edificio: Edificio) -> OperacaoEdificios:
    """Cópia com ids novos e critérios próprios (`duplicar_edificio`); nome «<nome> (cópia)», sem repetir."""
    from estructo.modelo import duplicar_edificio
    nomes = {e.nome for e in projeto.edificios}
    nome, n = f"{edificio.nome} (cópia)", 2
    while nome in nomes:
        nome, n = f"{edificio.nome} (cópia {n})", n + 1
    return OperacaoEdificios(projeto, f"Duplicar {edificio.nome}", lambda p: duplicar_edificio(p, edificio, nome))


def criar_variante(projeto: Projeto, edificio: Edificio, descricao: str, data: str, autor: str) -> OperacaoEdificios:
    """Pedido de 21/11/2026: cópia para teste ou alteração pontual, ligada ao principal (nome -V1, -V2…)."""
    from estructo.modelo import variantes as va
    return OperacaoEdificios(projeto, f"Criar variante de {edificio.nome}",
                             lambda p: va.criar_variante(p, edificio, descricao, data, autor))


def tornar_principal(projeto: Projeto, variante: Edificio) -> OperacaoEdificios:
    from estructo.modelo import variantes as va
    return OperacaoEdificios(projeto, f"Tornar {variante.nome} principal", lambda p: va.tornar_principal(p, variante))


def apagar(projeto: Projeto, edificio: Edificio) -> OperacaoEdificios:
    """Tira o edifício (com plantas, folhas e anotações) e os critérios dele e dos pavimentos dele. O principal com
    variantes passa o lugar à primeira delas antes de sair (as variantes não ficam sem principal)."""
    def acao(p: Projeto) -> None:
        from estructo.modelo import variantes as va
        if not edificio.variante_de and (filhas := va.variantes_de(p, edificio)):
            va.tornar_principal(p, filhas[0])
        ids = {edificio.id, *(pav.id for pav in edificio.pavimentos)}
        p.edificios = [e for e in p.edificios if e.id != edificio.id]
        p.criterios = [c for c in p.criterios if not (c.escopo in ("edifício", "pavimento") and c.alvo in ids)]
    return OperacaoEdificios(projeto, f"Apagar {edificio.nome}", acao)


class DialogoDuplicarEdificio(QDialog):
    """Duplicar pergunta o motivo (pedido de 21/11/2026): edifício novo ou variante para teste ou alteração pontual
    (com descrição curta). A variante fica dentro do principal na árvore e não emite pranchas."""

    def __init__(self, edificio: Edificio, pai=None) -> None:
        super().__init__(pai)
        self.setWindowTitle(f"Duplicar {edificio.nome}")
        caixa = QVBoxLayout(self)
        self.opcao_variante = QRadioButton("Variante para teste ou alteração pontual")
        self.opcao_variante.setObjectName("opcaoVariante")
        self.opcao_novo = QRadioButton("Edifício novo (independente)")
        self.opcao_variante.setChecked(True)
        grupo = QButtonGroup(self)
        grupo.addButton(self.opcao_variante)
        grupo.addButton(self.opcao_novo)
        caixa.addWidget(self.opcao_variante)
        self.descricao = QLineEdit()
        self.descricao.setObjectName("descricaoVariante")
        self.descricao.setPlaceholderText("Descrição curta (ex.: teste sem o pilar P12)")
        caixa.addWidget(self.descricao)
        nota = QLabel("A variante fica dentro do edifício na árvore, com nome -V1, -V2…, e não emite pranchas. "
                      "«Tornar principal» troca os papéis quando o teste vencer.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        caixa.addWidget(nota)
        caixa.addWidget(self.opcao_novo)
        self.opcao_variante.toggled.connect(self.descricao.setEnabled)
        botoes = QHBoxLayout()
        botoes.addStretch(1)
        ok, cancelar = QPushButton("OK"), QPushButton("Cancelar")
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        cancelar.clicked.connect(self.reject)
        botoes.addWidget(ok)
        botoes.addWidget(cancelar)
        caixa.addLayout(botoes)
        self.setMinimumWidth(460)
        self.adjustSize()

    def escolha(self) -> tuple[str, str]:
        """("variante", descrição) ou ("novo", "")."""
        if self.opcao_variante.isChecked():
            return "variante", self.descricao.text().strip()
        return "novo", ""


class DialogoCompararVariante(QDialog):
    """«Comparar com o principal»: o que a variante tem de diferente (estructo.modelo.variantes.comparar)."""

    def __init__(self, projeto: Projeto, variante: Edificio, pai=None) -> None:
        super().__init__(pai)
        from PySide6.QtWidgets import QListWidget
        from estructo.modelo import variantes as va
        principal = va.principal_de(projeto, variante)
        self.diferencas = va.comparar(projeto, principal, variante)
        self.setWindowTitle(f"Comparar {variante.nome} com {principal.nome}")
        caixa = QVBoxLayout(self)
        info = variante.variante
        cabecalho = QLabel(f"<b>{variante.nome}</b> × principal <b>{principal.nome}</b><br>"
                           + " • ".join(x for x in (info.get("descricao", ""), info.get("data", ""),
                                                     info.get("autor", "")) if x))
        cabecalho.setWordWrap(True)
        caixa.addWidget(cabecalho)
        self.lista = QListWidget()
        self.lista.setObjectName("listaDiferencas")
        self.lista.addItems(self.diferencas or ["Nenhuma diferença: a variante é igual ao principal."])
        caixa.addWidget(self.lista)
        nota = QLabel("Os elementos são casados pelo nome. A diferença de resultados aparece quando houver cálculo "
                      "processado nos dois.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        caixa.addWidget(nota)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.accept)
        caixa.addWidget(fechar, 0, Qt.AlignmentFlag.AlignRight)
        self.resize(620, 420)


class RenomearEdificio(QUndoCommand):
    """Renomear edifício (botão direito na árvore, pedido de 21/11/2026)."""

    def __init__(self, projeto: Projeto, edificio: Edificio, nome: str) -> None:
        super().__init__(f"Renomear {edificio.nome}")
        self.projeto, self.edificio, self.antes, self.depois = projeto, edificio, edificio.nome, nome

    def redo(self) -> None:
        self.edificio.nome = self.depois
        self.projeto.registrar_alteracao()

    def undo(self) -> None:
        self.edificio.nome = self.antes
        self.projeto.registrar_alteracao()


class DialogoRenomearEdificio(QDialog):
    """Nome do edifício com «Sugerir nome padrão» no modelo do escritório (E2026XXX-RES-FULANO-R0): ano e sequência
    do projeto, uso do edifício, cliente da obra (ou o nome da obra) e revisão."""

    def __init__(self, projeto: Projeto, edificio: Edificio, pai: QWidget | None = None) -> None:
        from datetime import date
        from PySide6.QtWidgets import QDialogButtonBox, QSpinBox
        super().__init__(pai)
        self.setWindowTitle(f"Renomear edifício — {edificio.nome}")
        self.projeto, self.edificio = projeto, edificio
        caixa = QVBoxLayout(self)
        formulario = QFormLayout()
        self.nome = QLineEdit(edificio.nome)
        self.nome.setObjectName("nomeEdificio")
        self.nome.selectAll()
        formulario.addRow("Nome", self.nome)
        self.ano = QSpinBox()
        self.ano.setRange(2000, 2100)
        self.ano.setValue(date.today().year)
        self.sequencia = QSpinBox()
        self.sequencia.setRange(1, 999)
        self.sequencia.setToolTip("Número do projeto no ano (XXX)")
        self.revisao = QSpinBox()
        self.revisao.setRange(0, 99)
        self.cliente = QLineEdit(projeto.obra.cliente or projeto.obra.nome)
        self.cliente.setToolTip("Cliente, construtora ou empreendimento (vem dos dados da obra)")
        linha = QHBoxLayout()
        for rotulo, campo in (("Ano", self.ano), ("Nº", self.sequencia), ("Revisão", self.revisao)):
            linha.addWidget(QLabel(rotulo))
            linha.addWidget(campo)
        linha.addStretch(1)
        formulario.addRow("Código", linha)
        formulario.addRow("Cliente", self.cliente)
        self.botao_sugerir = QPushButton("Sugerir nome padrão")
        self.botao_sugerir.setObjectName("sugerirNome")
        self.botao_sugerir.clicked.connect(self.sugerir)
        formulario.addRow("", self.botao_sugerir)
        caixa.addLayout(formulario)
        nota = QLabel("Nome padrão: E + ano + nº do projeto, uso do edifício, cliente e revisão "
                      "(ex.: E2026012-RES-ALFA-R0).")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        caixa.addWidget(nota)
        self.botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        self.botoes.accepted.connect(self._aceitar)
        self.botoes.rejected.connect(self.reject)
        caixa.addWidget(self.botoes)
        self.resize(520, 220)

    def sugerir(self) -> str:
        from estructo.modelo.titulos import sugerir_nome_edificio
        outros = [e.nome for e in self.projeto.edificios if e is not self.edificio]
        nome = sugerir_nome_edificio(self.edificio.uso, self.cliente.text(), self.ano.value(),
                                     self.sequencia.value(), self.revisao.value(), outros)
        self.nome.setText(nome)
        return nome

    def nome_escolhido(self) -> str:
        return self.nome.text().strip()

    def _aceitar(self) -> None:
        nome = self.nome_escolhido()
        if not nome or nome in {e.nome for e in self.projeto.edificios if e is not self.edificio}:
            self.nome.setFocus()
            self.nome.setToolTip("Nome vazio ou já usado por outro edifício")
            return
        self.accept()


class AlterarObra(QUndoCommand):
    """Obra, cliente, autores e local do projeto alterados nos Dados do edifício (pedido de 21/11/2026)."""

    def __init__(self, projeto: Projeto, nova) -> None:
        super().__init__("Alterar dados da obra")
        self.projeto, self.antes, self.depois = projeto, copy.deepcopy(projeto.obra), copy.deepcopy(nova)

    def redo(self) -> None:
        self.projeto.obra = copy.deepcopy(self.depois)
        self.projeto.registrar_alteracao()

    def undo(self) -> None:
        self.projeto.obra = copy.deepcopy(self.antes)
        self.projeto.registrar_alteracao()


class AdicionarEdificio(QUndoCommand):
    """Novo edifício com o seu conjunto de critérios (cópia do padrão, ou do template)."""

    def __init__(self, projeto: Projeto, edificio: Edificio, criterios_template: dict[str, float] | None = None,
                 data: str = "") -> None:
        super().__init__(f"Criar {edificio.nome}")
        self.projeto, self.edificio = projeto, copy.deepcopy(edificio)
        self.criterios_template, self.data = dict(criterios_template or {}), data
        self.funcionalidades = list(projeto.funcionalidades)       # PRE.3: o pré-moldado liga a dele ao criar

    def redo(self) -> None:
        from estructo.modelo import adicionar_edificio
        from estructo.modelo.template_edificio import aplicar_criterios
        adicionar_edificio(self.projeto, copy.deepcopy(self.edificio), self.data)
        novo = self.projeto.edificios[-1]
        aplicar_criterios(self.projeto, novo, self.criterios_template)
        self.projeto.registrar_alteracao()

    def undo(self) -> None:
        ids = {self.edificio.id, *(p.id for p in self.edificio.pavimentos)}
        self.projeto.funcionalidades = list(self.funcionalidades)
        self.projeto.edificios = [e for e in self.projeto.edificios if e.id != self.edificio.id]
        self.projeto.criterios = [c for c in self.projeto.criterios
                                  if not (c.escopo in ("edifício", "pavimento") and c.alvo in ids)]
        self.projeto.registrar_alteracao()



class ListaPessoas(QWidget):
    """Tabela Nome × registro com «Adicionar …» e «Remover» (clientes com CPF/CNPJ, autores com o CREA). Grava cada linha
    como «Nome | registro» (`estructo.modelo.obra`); linha sem nome é ignorada."""

    alterada = Signal()     # qualquer edição, inclusão ou remoção (a janela reavalia o OK)

    def __init__(self, rotulo: str, coluna: str, itens: list[str], documento: bool = False, pai=None) -> None:
        super().__init__(pai)
        self.rotulo, self.documento = rotulo, documento
        caixa = QVBoxLayout(self)
        caixa.setContentsMargins(0, 0, 0, 0)
        self.tabela = QTableWidget(0, 2)
        self.tabela.setObjectName(f"tabela_{rotulo}s")
        self.tabela.setHorizontalHeaderLabels(["Nome", coluna])
        self.tabela.horizontalHeader().setStretchLastSection(True)
        self.tabela.setColumnWidth(0, 260)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setMaximumHeight(110)
        caixa.addWidget(self.tabela)
        linha = QHBoxLayout()
        self.botao_adicionar = QPushButton(f"Adicionar {rotulo}")
        self.botao_adicionar.setObjectName(f"adicionar_{rotulo}")
        self.botao_remover = QPushButton("Remover")
        self.botao_adicionar.clicked.connect(lambda: self.adicionar())
        self.botao_remover.clicked.connect(self.remover)
        linha.addWidget(self.botao_adicionar)
        linha.addWidget(self.botao_remover)
        self.aviso = QLabel("")
        pintar(self.aviso, lambda: f"color:{CORES.vermelho};")
        linha.addWidget(self.aviso, 1)
        caixa.addLayout(linha)
        for item in itens:
            self.adicionar(*separar(item))
        self.tabela.itemChanged.connect(lambda _i: (self._conferir(), self.alterada.emit()))
        self._conferir()

    def adicionar(self, nome: str = "", registro: str = "") -> None:
        k = self.tabela.rowCount()
        self.tabela.insertRow(k)
        self.tabela.setItem(k, 0, QTableWidgetItem(nome))
        self.tabela.setItem(k, 1, QTableWidgetItem(registro))
        if not nome:
            self.tabela.setCurrentCell(k, 0)
        self.alterada.emit()

    def remover(self) -> None:
        k = self.tabela.currentRow()
        if k >= 0:
            self.tabela.removeRow(k)
            self._conferir()
            self.alterada.emit()

    def _texto(self, k: int, c: int) -> str:
        item = self.tabela.item(k, c)
        return item.text().strip() if item is not None else ""

    def _conferir(self) -> None:
        if not self.documento:
            return
        erros = [f"{self._texto(k, 0) or k + 1}: {m}" for k in range(self.tabela.rowCount())
                 if (m := problema_documento(self._texto(k, 1)))]
        self.aviso.setText(sem_codigos("; ".join(erros)))

    def valores(self) -> list[str]:
        saida = []
        for k in range(self.tabela.rowCount()):
            nome, reg = self._texto(k, 0), self._texto(k, 1)
            if nome:
                reg = formatar_documento(reg) if self.documento else registro_crea(reg)
                saida.append(juntar(nome, reg))
        return saida

class JanelaEdificio(QDialog):
    def __init__(self, edificio: Edificio, pai: QWidget | None = None, projeto: Projeto | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEdificio")
        self.setWindowTitle(f"Dados do edifício — {edificio.nome}")
        self.original, self.projeto = edificio, projeto
        self.resize(1120, 720)
        geral = QHBoxLayout(self)

        # corte esquemático à esquerda, em toda a altura (como no TQS)
        self.corte = CorteEsquematico()
        self.corte.setMinimumWidth(330)
        geral.addWidget(self.corte, 2)
        coluna = QVBoxLayout()
        geral.addLayout(coluna, 5)
        self.abas = QTabWidget()
        self.abas.setObjectName("abasEdificio")
        coluna.addWidget(self.abas, 1)

        # JA.15 (20/12/2026): a janela é montada de fora para dentro (cada aba entra no QTabWidget e cada grupo no seu
        # layout antes de encher, como as calculadoras no JA.14). Pendurar uma aba já cheia fazia o Qt refazer fonte,
        # paleta e estilo de todos os filhos dela de uma vez, sob a folha de estilos da janela principal

        # --- Gerais ---
        gerais = QWidget()
        self.abas.addTab(gerais, "Gerais")
        formulario = QFormLayout(gerais)
        self.nome = QLineEdit(edificio.nome)
        self.uso = QComboBox()       # uso: só da lista (alimenta a auditoria do projeto)
        self.uso.setObjectName("usoEdificio")
        self.uso.addItems(USOS_EDIFICIO)
        self.uso.setPlaceholderText("escolha o uso do edifício")
        self.uso.setCurrentIndex(USOS_EDIFICIO.index(edificio.uso) if edificio.uso in USOS_EDIFICIO else -1)
        self.uso.setToolTip("O uso define as verificações da auditoria do projeto (ex.: cargas de garagem "
                            "num edifício residencial geram aviso).")
        self.norma = QComboBox()
        self.norma.setObjectName("normaEdificio")
        self.norma.addItems(PERFIS_NORMA)
        self.norma.setCurrentText(edificio.norma if edificio.norma in PERFIS_NORMA else PERFIS_NORMA[0])
        self.fundacao = QComboBox()
        self.fundacao.setObjectName("fundacaoEdificio")
        self.fundacao.addItems(TIPOS_FUNDACAO)
        self.fundacao.setCurrentText(edificio.fundacao if edificio.fundacao in TIPOS_FUNDACAO else TIPOS_FUNDACAO[0])
        self.tipo_estrutura = QComboBox()               # PRE.3
        self.tipo_estrutura.setObjectName("tipoEstrutura")
        self.tipo_estrutura.addItems(pm.TIPOS_ESTRUTURA)
        self.tipo_estrutura.setCurrentText(edificio.tipo_estrutura)
        self.tipo_estrutura.setToolTip("O concreto pré-moldado abre a aba Pré-moldados e liga a funcionalidade "
                                       "Pré-moldados no projeto. Na estrutura metálica ficam só as ferramentas de "
                                       "aço, lajes, cargas e fundações. A mista junta os três e deixa todas as ferramentas à vista: "
                                       "as vigas e os pilares que já existem continuam como são.")
        formulario.addRow("Nome", self.nome)
        formulario.addRow("Uso", self.uso)
        formulario.addRow("Tipo de estrutura", self.tipo_estrutura)
        formulario.addRow("Norma (NBR 6118)", self.norma)
        formulario.addRow("Fundação", self.fundacao)
        nota = QLabel("O uso alimenta a auditoria do projeto (ex.: cargas de garagem num edifício residencial, "
                      "vários pavimentos sem vento). A norma vale para este edifício; o perfil 2014 serve para "
                      "validar contra programas de referência que usam a edição 2014.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        formulario.addRow(nota)
        # pedido do Eng. Rodrigo (21/11/2026): os dados do «Novo projeto» (obra, cliente, autores e local) também aqui,
        # para alterar em qualquer fase; são do projeto (todos os edifícios) e voltam pelo `obra()` no OK
        self.campos_obra: dict[str, QLineEdit] = {}
        self.uf_obra: QComboBox | None = None
        self.clientes_obra = self.autores_obra = None
        if projeto is not None:
            grupo_obra = QGroupBox("Dados da obra (iguais em todos os edifícios do projeto)")
            grupo_obra.setObjectName("grupoObra")
            formulario.addRow(grupo_obra)
            form_obra = QFormLayout(grupo_obra)
            obra = projeto.obra
            for chave, rotulo, valor in (("nome", "Obra", obra.nome), ("cidade", "Cidade", obra.cidade),
                                         ("endereco", "Endereço", obra.endereco)):
                campo = QLineEdit(valor)
                campo.setObjectName(f"obra_{chave}")
                self.campos_obra[chave] = campo
                form_obra.addRow(rotulo, campo)
                if chave == "cidade":
                    # pedido de 21/11/2026: o estado numa lista suspensa (as 27 UFs)
                    self.uf_obra = QComboBox()
                    self.uf_obra.setObjectName("obra_uf")
                    self.uf_obra.addItem("—", "")
                    for sigla, nome_uf in UFS:
                        self.uf_obra.addItem(f"{sigla} — {nome_uf}", sigla)
                    k = self.uf_obra.findData(obra.uf.strip().upper())
                    if k < 0 and obra.uf.strip():                     # documento antigo com UF fora da lista
                        self.uf_obra.addItem(obra.uf.strip(), obra.uf.strip())
                        k = self.uf_obra.count() - 1
                    self.uf_obra.setCurrentIndex(max(k, 0))
                    form_obra.addRow("Estado", self.uf_obra)
            # pedido de 21/11/2026: mais de um cliente (com CPF/CNPJ) e mais de um autor (com o CREA), que vão ao carimbo
            self.clientes_obra = ListaPessoas("cliente", "CPF/CNPJ", obra.clientes, documento=True)
            self.autores_obra = ListaPessoas("autor", "CREA", obra.autores)
            form_obra.addRow("Clientes", self.clientes_obra)
            form_obra.addRow("Autores", self.autores_obra)

        # --- Modelo ---
        aba_modelo = QWidget()
        self.abas.addTab(aba_modelo, "Modelo")
        caixa = QVBoxLayout(aba_modelo)
        grupo_modelo = QGroupBox("Modelo estrutural de análise")
        caixa.addWidget(grupo_modelo)
        caixa_modelo = QVBoxLayout(grupo_modelo)
        self.modelo = QButtonGroup(self)
        self.botoes_modelo: dict[str, QRadioButton] = {}
        for chave in MODELOS_ESTRUTURAIS:
            botao = QRadioButton(DESCRICAO_MODELO[chave])
            botao.setObjectName(f"modelo{chave}")
            self.modelo.addButton(botao)
            self.botoes_modelo[chave] = botao
            caixa_modelo.addWidget(botao)
        self.botoes_modelo.get(edificio.modelo_estrutural, self.botoes_modelo["IV"]).setChecked(True)
        for chave in MODELOS_ESTRUTURAIS:        # o que cada modelo significa (pedido de 09/11/2026)
            explicacao = QLabel(f"<b>Modelo {chave}</b>: {EXPLICACAO_MODELO[chave]}")
            explicacao.setObjectName(f"explicacaoModelo{chave}")
            explicacao.setWordWrap(True)
            caixa_modelo.addWidget(explicacao)
        nota = QLabel("A escolha fica gravada no edifício e vale no próximo Processar.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        caixa_modelo.addWidget(nota)
        grupo_cj = QGroupBox("Corpos e juntas (modelos independentes)")
        caixa.addWidget(grupo_cj)
        linha_cj = QHBoxLayout(grupo_cj)
        self.tabela_corpos = TabelaEditavel(COLUNAS_CORPOS, [{"nome": c.nome, "id": c.id} for c in edificio.corpos])
        nomes = {c.id: c.nome for c in edificio.corpos}
        self.tabela_juntas = TabelaEditavel(
            colunas_juntas(tuple(nomes.values())),
            [{"nome": j.nome, "corpo_a": nomes.get(j.corpo_a, ""), "corpo_b": nomes.get(j.corpo_b, ""),
              "abertura": j.abertura, "id": j.id} for j in edificio.juntas])
        for tabela, rotulo in ((self.tabela_corpos, "corpo"), (self.tabela_juntas, "junta")):
            c = QVBoxLayout()
            linha_cj.addLayout(c)
            c.addWidget(tabela)
            mais = QPushButton(f"Adicionar {rotulo}")
            menos = QPushButton(f"Remover {rotulo}")
            mais.clicked.connect(lambda _=False, t=tabela, r=rotulo: self._adicionar_simples(t, r))
            menos.clicked.connect(lambda _=False, t=tabela: self._remover_selecionada(t))
            linha_b = QHBoxLayout()
            c.addLayout(linha_b)
            linha_b.addWidget(mais)
            linha_b.addWidget(menos)
            linha_b.addStretch(1)
        for tabela in (self.tabela_corpos, self.tabela_juntas):
            tabela.setMaximumHeight(130)             # caixas menores (pedido de 09/11/2026)
        # D-82 (Eng. Rodrigo, 11/11/2026 22h12): cada corpo separado por junta é um edifício do projeto; a tabela de
        # corpos e juntas só aparece nos arquivos que já a usavam
        grupo_cj.setVisible(bool(edificio.corpos or edificio.juntas))
        self.grupo_corpos_juntas = grupo_cj
        nota_cj = QLabel("Juntas de dilatação: lance cada corpo como um edifício do projeto; cada um gera o seu "
                         "pórtico e as suas grelhas.")
        nota_cj.setObjectName("notaCorposJuntas")
        nota_cj.setWordWrap(True)
        pintar(nota_cj, lambda: f"color:{CORES.texto_secundario};")
        caixa.addWidget(nota_cj)
        caixa.addStretch(1)

        # --- Pavimentos ---
        aba_pav = QWidget()
        self.abas.addTab(aba_pav, "Pavimentos")
        caixa_pav = QVBoxLayout(aba_pav)
        # todo edifício tem o pavimento Fundação (08/11/2026): o que vier sem ele ganha um, na janela
        # IU.F3 (04/12/2026): só os pavimentos (cópia rasa de cada um; `garantir_fundacao` só mexe na lista e no
        # pé-direito): a cópia do edifício inteiro levava 3,6 s para abrir esta janela no edifício do Eng. Rodrigo
        from types import SimpleNamespace
        com_fundacao = SimpleNamespace(pavimentos=[copy.copy(p) for p in edificio.pavimentos])
        self.fundacao_acrescentada = garantir_fundacao(com_fundacao) is not None   # conta como alteração
        linhas = [self._linha(p) for p in sorted(com_fundacao.pavimentos, key=lambda p: -p.cota)]
        self.tabela = TabelaEditavel(COLUNAS_PAVIMENTOS, linhas)
        _guardar_primeiros(self.tabela.modelo.linhas)
        self.tabela.setObjectName("tabelaPavimentos")
        self.tabela.resizeColumnsToContents()
        self.tabela.setToolTip("fck vigas/lajes e fck pilares: escolha a classe; \"Do edifício\" usa o da aba Materiais")
        caixa_pav.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        caixa_pav.addLayout(botoes)
        self.botao_adicionar = QPushButton("Adicionar acima")
        self.botao_adicionar_abaixo = QPushButton("Adicionar abaixo")      # pedido de 21/11/2026
        self.botao_remover = QPushButton("Remover")
        for b in (self.botao_adicionar, self.botao_adicionar_abaixo, self.botao_remover):
            botoes.addWidget(b)
        botoes.addStretch(1)
        self.instancias = QLabel()
        self.instancias.setObjectName("quadroInstancias")
        self.instancias.setWordWrap(True)
        pintar(self.instancias, lambda: f"color:{CORES.texto_secundario};")
        caixa_pav.addWidget(self.instancias)

        # --- Materiais ---
        aba_mat = QWidget()
        self.abas.addTab(aba_mat, "Materiais")
        form_mat = QFormLayout(aba_mat)
        self.fcks: dict[str, QComboBox] = {}
        for campo, rotulo in (("fck", "Concreto de vigas e lajes"), ("fck_pilares", "Concreto de pilares"),
                              ("fck_fundacoes", "Concreto de fundações"),
                              # só os elementos marcados como protendidos (Eng. Rodrigo, 23/11/2026)
                              ("fck_protendidos", "Concreto de elementos protendidos"),
                              # classe própria das vigas protendidas (Eng. Rodrigo, 09/12/2026)
                              ("fck_vigas_protendidas", "Concreto de vigas protendidas")):
            caixa_fck = QComboBox()
            caixa_fck.setObjectName(f"{campo}Edificio")
            for f in CLASSES_FCK:
                caixa_fck.addItem(f"C{f:g}  (fck = {f:g} MPa)", f)
            valor = getattr(edificio, campo)
            if caixa_fck.findData(valor) < 0:
                caixa_fck.addItem(f"fck = {valor:g} MPa (do projeto)", valor)
            caixa_fck.setCurrentIndex(caixa_fck.findData(valor))
            self.fcks[campo] = caixa_fck
            form_mat.addRow(rotulo, caixa_fck)
        self.nota_fck = QLabel()
        self.nota_fck.setWordWrap(True)
        pintar(self.nota_fck, lambda: f"color:{CORES.texto_secundario};")
        form_mat.addRow(self.nota_fck)

        # --- Cobrimentos ---
        aba_cob = QWidget()
        self.abas.addTab(aba_cob, "Cobrimentos")
        caixa_cob = QVBoxLayout(aba_cob)
        form_caa = QFormLayout()
        caixa_cob.addLayout(form_caa)
        self.caa = QComboBox()
        self.caa.setObjectName("caaEdificio")
        for classe in dur.CLASSES_AGRESSIVIDADE:
            self.caa.addItem(f"{classe} — {dur.DESCRICAO_CAA[classe]}", classe)
        self.caa.setCurrentIndex(max(self.caa.findData(edificio.caa), 0))
        self.controle = QCheckBox("Controle de qualidade rigoroso (Δc = 5 mm, NBR 6118 7.4.7.4)")
        self.controle.setChecked(edificio.controle_rigoroso)
        form_caa.addRow("Classe de agressividade ambiental", self.caa)
        form_caa.addRow("", self.controle)
        # 21/11/2026: a caixa cinza no perfil 2023 não dizia por quê (o motivo só estava na dica)
        self.motivo_controle = QLabel(dur.AVISO_CONTROLE_2023)
        self.motivo_controle.setObjectName("motivoControle")
        self.motivo_controle.setWordWrap(True)
        pintar(self.motivo_controle, lambda: f"color:{CORES.texto_secundario};")
        form_caa.addRow("", self.motivo_controle)
        # pedido de 21/11/2026 (D-432): notas a e b da tabela 6.1, uma classe mais branda no projeto
        self.nota_a = QCheckBox("Ambiente interno seco ou concreto revestido com argamassa e pintura "
                                "(Tabela 6.1, nota a)")
        self.nota_a.setObjectName("caaNotaA")
        self.nota_a.setChecked(edificio.caa_nota_a)
        self.nota_b = QCheckBox("Clima seco (UR média ≤ 65 %) ou parte protegida de chuva em ambiente seco "
                                "(Tabela 6.1, nota b)")
        self.nota_b.setObjectName("caaNotaB")
        self.nota_b.setChecked(edificio.caa_nota_b)
        self.caa_projeto = QLabel()
        self.caa_projeto.setObjectName("caaProjeto")
        self.caa_projeto.setWordWrap(True)
        form_caa.addRow("", self.nota_a)
        form_caa.addRow("", self.nota_b)
        form_caa.addRow("CAA de projeto", self.caa_projeto)
        # pedido de 21/11/2026: tabela Elemento × Mínimo × Adotado, sem a coluna Origem (a origem fica na dica do
        # mínimo); «Adotado» em branco = adota o mínimo
        elementos = dur.ELEMENTOS_EDIFICIO
        self.tabela_cobrimentos = QTableWidget(len(elementos), 3)
        self.tabela_cobrimentos.setObjectName("tabelaCobrimentos")
        caixa_cob.addWidget(self.tabela_cobrimentos)
        self.tabela_cobrimentos.setHorizontalHeaderLabels(["Elemento", "Mínimo (mm)", "Adotado (mm)"])
        self.tabela_cobrimentos.verticalHeader().setVisible(False)
        self.tabela_cobrimentos.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela_cobrimentos.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.tabela_cobrimentos.horizontalHeader().setStretchLastSection(False)
        self.tabela_cobrimentos.setColumnWidth(0, 260)
        self.tabela_cobrimentos.setColumnWidth(1, 110)
        self.tabela_cobrimentos.setColumnWidth(2, 130)
        self.rotulos_norma: dict[str, QLabel] = {}
        self.campos_cobrimento: dict[str, CampoNumerico] = {}
        for r, elemento in enumerate(elementos):
            self.tabela_cobrimentos.setItem(r, 0, QTableWidgetItem(elemento.capitalize()))
            minimo = QLabel("—")
            minimo.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.rotulos_norma[elemento] = minimo
            self.tabela_cobrimentos.setCellWidget(r, 1, minimo)
            campo = CampoNumerico("comprimento_armadura", edificio.cobrimentos_usuario.get(elemento), minimo=0.0,
                                  minimo_inclusivo=False, casas=0, obrigatorio=False)
            campo.setObjectName(f"cobrimento_{elemento}")
            campo.rotulo_unidade.hide()                                   # o mm está no título da coluna
            self.campos_cobrimento[elemento] = campo
            self.tabela_cobrimentos.setCellWidget(r, 2, campo)
            campo.editor.textEdited.connect(lambda *_: self._atualizar())
        self.tabela_cobrimentos.resizeRowsToContents()
        altura = (self.tabela_cobrimentos.horizontalHeader().height() + 4
                  + sum(self.tabela_cobrimentos.rowHeight(r) for r in range(len(elementos))))
        self.tabela_cobrimentos.setFixedHeight(altura)
        self.tabela_cobrimentos.setFixedWidth(260 + 110 + 130 + 4)
        form_just = QFormLayout()
        caixa_cob.addLayout(form_just)
        self.justificativa = QLineEdit(edificio.justificativa_cobrimento)
        self.justificativa.setPlaceholderText("obrigatória se algum adotado for diferente do mínimo")
        form_just.addRow("Justificativa", self.justificativa)
        caixa_cob.addStretch(1)
        self.aba_pre_moldados = None      # PRE.3: montada só no edifício pré-moldado
        self._pre_moldado = edificio.pre_moldado
        self._montar_aba_vento(edificio.vento)
        self._montar_aba_empuxo(getattr(edificio, "empuxo", None) or Empuxo())
        self._montar_aba_temperatura()

        # --- Critérios ---
        aba_cri = QWidget()
        self.abas.addTab(aba_cri, "Critérios")
        caixa_cri = QVBoxLayout(aba_cri)
        self._tabela_criterios = QTableWidget(0, 3)
        self._tabela_criterios.setObjectName("criteriosEdificio")
        self._tabela_criterios.setHorizontalHeaderLabels(["Critério", "Valor", "Origem"])
        self._tabela_criterios.verticalHeader().setVisible(False)
        self._tabela_criterios.horizontalHeader().setStretchLastSection(True)
        self._tabela_criterios.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        caixa_cri.addWidget(self._tabela_criterios, 1)
        nota = QLabel("Cada edifício tem o seu conjunto de critérios, copiado do padrão quando o edifício é "
                      "criado. Mudar o padrão depois não muda este edifício. Para alterar, use Critérios "
                      "(escopo edifício).")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        caixa_cri.addWidget(nota)
        # JA.8d (19/12/2026): a tabela dos critérios do edifício (~160 linhas, ~45 ms na OBRA-7) é preenchida quando a
        # aba aparece ou quando alguém a lê (`tabela_criterios`)
        self._criterios_preenchidos = False
        self.abas.currentChanged.connect(lambda _i: self.abas.currentWidget() is aba_cri and self.tabela_criterios)

        self.pendencias = QLabel()
        self.pendencias.setWordWrap(True)
        pintar(self.pendencias, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.pendencias)
        linha_tpl = QHBoxLayout()
        coluna.addLayout(linha_tpl)
        self.botao_carregar_template = QPushButton("Criar com base em template…")
        self.botao_salvar_template = QPushButton("Salvar como template…")
        self.botao_carregar_template.clicked.connect(lambda: self.carregar_template())
        self.botao_salvar_template.clicked.connect(lambda: self.salvar_template())
        linha_tpl.addWidget(self.botao_carregar_template)
        linha_tpl.addWidget(self.botao_salvar_template)
        linha_tpl.addStretch(1)
        self.criterios_template: dict[str, float] = {}
        self.barra = BarraAplicarCancelar([self.tabela, self.tabela_corpos, self.tabela_juntas,
                                           *self.campos_cobrimento.values()])
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self._mostrar_aba_pre_moldados()

        self._originais = self._resumo(edificio)
        # pendências que o edifício já tinha ao abrir a janela (pedido do Eng. Rodrigo em 19/12/2026: no edifício
        # importado do TQS, uma pendência do modelo travava o OK até para mudar só o cliente ou o endereço da obra); só
        # uma pendência NOVA, criada pelo que se mudou aqui, trava o OK. Guardadas na 1ª atualização (tela intacta).
        self._erros_originais: set[str] | None = None
        self.nome.textEdited.connect(lambda *_: self._atualizar())
        self.justificativa.textEdited.connect(lambda *_: self._atualizar())
        self.tipo_estrutura.currentIndexChanged.connect(lambda *_: self._ao_mudar_tipo_estrutura())
        for caixa_ in (self.uso, self.norma, self.fundacao, self.caa, *self.fcks.values()):
            caixa_.currentIndexChanged.connect(lambda *_: self._atualizar())
        self.controle.toggled.connect(lambda *_: self._atualizar())
        self.nota_a.toggled.connect(lambda *_: self._atualizar())
        self.nota_b.toggled.connect(lambda *_: self._atualizar())
        self.modelo.buttonToggled.connect(lambda *_: self._atualizar())
        self.tabela.dadosAlterados.connect(self._atualizar)
        self.tabela_corpos.dadosAlterados.connect(self._ao_mudar_corpos)
        self.tabela_juntas.dadosAlterados.connect(self._atualizar)
        # pedido de 26/11/2026: editar só a obra (clientes, autores, local) também habilita o OK
        for campo in self.campos_obra.values():
            campo.textEdited.connect(lambda *_: self._atualizar())
        if self.uf_obra is not None:
            self.uf_obra.currentIndexChanged.connect(lambda *_: self._atualizar())
        for lista in (self.clientes_obra, self.autores_obra):
            if lista is not None:
                lista.alterada.connect(self._atualizar)
        self.tabela.selectionModel().currentRowChanged.connect(lambda *_: self._mostrar_instancias())
        self.tabela.selectionModel().currentRowChanged.connect(lambda *_: self._atualizar_remover())
        self.botao_adicionar.clicked.connect(lambda: self.adicionar_pavimento())
        self.botao_adicionar_abaixo.clicked.connect(self.adicionar_pavimento_abaixo)
        self.botao_remover.clicked.connect(lambda: self._remover_selecionada(self.tabela))
        # cotas pelo pé-direito (08/11/2026): pé-direito e repetições encadeiam a partir do mais baixo;
        # editar uma cota desloca o edifício inteiro, sem mudar pé-direito
        self._encadeando = False
        self.tabela.modelo.dataChanged.connect(self._ao_editar_pavimento)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        if linhas:
            self.tabela.selectRow(0)
        # JA.8d (19/12/2026): ao abrir, a conferência das pendências (a validação do edifício, ~60–90 ms na OBRA-7)
        # roda logo depois de a janela aparecer; qualquer atualização, o OK ou quem lê as pendências antes disso a faz
        # na hora, com o edifício como estava ao abrir (as pendências originais)
        self._pendencias_ao_abrir: Edificio | None = None
        self._atualizar(ao_abrir=True)

    # --- pré-moldados (PRE.3) --------------------------------------------------------------
    def _mostrar_aba_pre_moldados(self) -> None:
        """A aba existe só no edifício pré-moldado; montada na primeira vez que o tipo é escolhido."""
        ligada = self.tipo_estrutura.currentText() in pm.COM_PRE_MOLDADO
        if ligada and self.aba_pre_moldados is None:
            from estructo_ui.janelas.edificio_pre_moldado import TITULO, AbaPreMoldados
            self.aba_pre_moldados = AbaPreMoldados(self._pre_moldado)
            posicao = next(k for k in range(self.abas.count()) if self.abas.tabText(k) == "Cobrimentos") + 1
            self.abas.insertTab(posicao, self.aba_pre_moldados, TITULO)
            self.aba_pre_moldados.alterada.connect(self._atualizar)
            for campo in self.aba_pre_moldados.campos():
                self.barra.acompanhar(campo)
        if self.aba_pre_moldados is not None:
            self.abas.setTabVisible(self.abas.indexOf(self.aba_pre_moldados), ligada)

    def _ao_mudar_tipo_estrutura(self) -> None:
        self._mostrar_aba_pre_moldados()
        self.vento_cobertura.setVisible(self.tipo_estrutura.currentText() in pm.COM_ACO)
        self._atualizar()

    def dados_pre_moldado(self) -> pm.PreMoldado:
        return self.aba_pre_moldados.dados() if self.aba_pre_moldados is not None else copy.deepcopy(self._pre_moldado)

    # --- templates (07/11/2026) ------------------------------------------------------------
    def _pasta_templates(self) -> str:
        pai = self.parent()
        prefs = getattr(pai, "preferencias", None)
        return getattr(prefs, "pasta_bibliotecas", "") or ""

    def salvar_template(self, caminho: str | None = None) -> bool:
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        from estructo.modelo import template_edificio as tpl
        if caminho is None:
            caminho, _ = QFileDialog.getSaveFileName(self, "Salvar como template", self._pasta_templates(),
                                                     f"Template de edifício (*{tpl.EXTENSAO})")
            if not caminho:
                return False
            if not caminho.endswith(tpl.EXTENSAO):
                caminho += tpl.EXTENSAO
        template = tpl.do_projeto(self.projeto, self.edificio())
        template.criterios.update(self.criterios_template)
        try:
            tpl.salvar(template, caminho)
        except OSError as erro:
            QMessageBox.critical(self, "Não foi possível salvar", f"{caminho}\n\n{erro}")
            return False
        self.pendencias.setText(f"Template salvo: {caminho}")
        return True

    def carregar_template(self, caminho: str | None = None) -> bool:
        """Preenche a janela com o template (mantém o nome digitado). Os critérios do template
        entram quando o edifício é criado."""
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        from estructo.modelo import template_edificio as tpl
        if caminho is None:
            caminho, _ = QFileDialog.getOpenFileName(self, "Criar com base em template", self._pasta_templates(),
                                                     f"Template de edifício (*{tpl.EXTENSAO})")
            if not caminho:
                return False
        try:
            template = tpl.ler(caminho)
        except (OSError, tpl.TemplateInvalido) as erro:
            QMessageBox.critical(self, "Template inválido", f"{caminho}\n\n{erro}")
            return False
        e = tpl.novo_edificio(template)
        garantir_fundacao(e)
        # desenho do template (esquema de plotagem, DWG e estilos de anotação, pedido de 11/11/2026 09h20)
        self._desenho_do_template = {c: copy.deepcopy(getattr(e, c)) for c in CONFIG_DE_DESENHO}
        self._buscas_do_template = e.organizacao_metalica           # AS.8b
        self.uso.setCurrentIndex(USOS_EDIFICIO.index(e.uso) if e.uso in USOS_EDIFICIO else -1)
        self.norma.setCurrentText(e.norma)
        self.fundacao.setCurrentText(e.fundacao)
        self._pre_moldado = e.pre_moldado                       # PRE.3
        if self.aba_pre_moldados is not None:
            self.aba_pre_moldados.carregar(e.pre_moldado)
        self.tipo_estrutura.setCurrentText(e.tipo_estrutura)
        self.botoes_modelo.get(e.modelo_estrutural, self.botoes_modelo["IV"]).setChecked(True)
        for campo, caixa in self.fcks.items():
            indice = caixa.findData(getattr(e, campo))
            if indice >= 0:
                caixa.setCurrentIndex(indice)
        self.caa.setCurrentIndex(max(self.caa.findData(e.caa), 0))
        self.controle.setChecked(e.controle_rigoroso)
        self.nota_a.setChecked(e.caa_nota_a)
        self.nota_b.setChecked(e.caa_nota_b)
        for elemento, campo in self.campos_cobrimento.items():
            campo.definir_valor(e.cobrimentos_usuario.get(elemento))
        self.justificativa.setText(e.justificativa_cobrimento)
        self._carregar_vento(e.vento)
        for tabela, linhas in ((self.tabela, [self._linha(p) for p in sorted(e.pavimentos, key=lambda p: -p.cota)]),
                               (self.tabela_corpos, [{"nome": c.nome, "id": c.id} for c in e.corpos])):
            while tabela.modelo.rowCount():
                tabela.modelo.remover_linha(tabela.modelo.rowCount() - 1)
            for linha in linhas:
                tabela.modelo.adicionar_linha(linha)
        _guardar_primeiros(self.tabela.modelo.linhas)
        nomes = {c.id: c.nome for c in e.corpos}
        while self.tabela_juntas.modelo.rowCount():
            self.tabela_juntas.modelo.remover_linha(self.tabela_juntas.modelo.rowCount() - 1)
        for j in e.juntas:
            self.tabela_juntas.modelo.adicionar_linha({"nome": j.nome, "corpo_a": nomes.get(j.corpo_a, ""),
                                                       "corpo_b": nomes.get(j.corpo_b, ""), "abertura": j.abertura,
                                                       "id": j.id})
        self.criterios_template = dict(template.criterios)
        if self.tabela.modelo.rowCount():
            self.tabela.selectRow(0)
        self._atualizar()
        self.pendencias.setText(self.pendencias.text() + f"  Template carregado: {Path(caminho).name}")
        return True

    def _carregar_vento(self, vento: Vento) -> None:
        """O vento do template: tudo menos o V0, que é do local da obra (D.2Q) e fica o da janela."""
        self.s1.setValue(vento.s1)
        self.s3.setValue(vento.s3)
        for caixa, valor in ((self.categoria, vento.categoria), (self.classe, vento.classe),
                             (self.turbulencia, vento.turbulencia)):
            caixa.setCurrentIndex(max(caixa.findData(valor), 0))
        self.observacao_vento.setText(vento.observacao)
        self.excentricidade_vento.setValue(vento.excentricidade)
        self.casos_nas_plantas.setChecked(vento.casos_nas_plantas)
        self.vento_cobertura.carregar(vento)
        modelo = self.tabela_vento.modelo
        while modelo.rowCount():
            modelo.remover_linha(modelo.rowCount() - 1)
        for c in vento.casos:
            modelo.adicionar_linha({"angulo": c.angulo, "ca": c.ca, "cota_inicial": c.cota_inicial})

    @staticmethod
    def _resumo(e: Edificio) -> tuple:
        return (e.nome, e.uso, e.norma, e.fundacao, e.modelo_estrutural, e.fck, e.fck_pilares, e.fck_fundacoes,
                e.fck_protendidos, e.fck_vigas_protendidas,
                e.caa, e.controle_rigoroso, e.caa_nota_a, e.caa_nota_b, tuple(sorted(e.cobrimentos_usuario.items())), e.justificativa_cobrimento,
                astuple(e.vento), astuple(e.empuxo), e.tipo_estrutura, repr(e.pre_moldado),
                tuple(sorted((p.id, p.temperatura or (), p.temperatura_2 or (), p.retracao or 0.0) for p in e.pavimentos
                             if p.temperatura or p.temperatura_2 or p.retracao)))

    # --- Vento (D.2Q) --------------------------------------------------------------------
    def _montar_aba_vento(self, vento: Vento) -> None:
        aba = QWidget()
        self.abas.addTab(aba, "Vento")             # JA.15: de fora para dentro
        linha = QHBoxLayout(aba)
        try:
            self.mapa_isopletas = ler_mapa()
        except (OSError, MapaInvalido) as erro:
            self.mapa_isopletas = None
            aviso = QLabel(f"Mapa de isopletas indisponível: {erro}")
            aviso.setWordWrap(True)
            linha.addWidget(aviso, 3)
        else:
            self.mapa_vento = MapaIsopletasWidget(self.mapa_isopletas)
            self.mapa_vento.pontoEscolhido.connect(self._ao_clicar_mapa)
            linha.addWidget(self.mapa_vento, 3)
        # coluna em rolagem: com a nota do «Calcular Ca» (D-472) a aba não cabe em janelas baixas
        rolagem = QScrollArea()
        rolagem.setObjectName("rolagemVento")
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        linha.addWidget(rolagem, 2)
        coluna_lado = QWidget()
        rolagem.setWidget(coluna_lado)
        lado = QVBoxLayout(coluna_lado)
        form = QFormLayout()
        lado.addLayout(form)
        self.v0 = QDoubleSpinBox()
        self.v0.setObjectName("v0Edificio")
        self.v0.setRange(0.0, FAIXA_V0[1])
        self.v0.setDecimals(1)
        self.v0.setSuffix(" m/s")
        self.v0.setSpecialValueText("não informado")
        self.v0.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
        self.v0.setValue(vento.v0)
        self.origem_v0 = QLabel(vento.origem_v0 or "")
        self.origem_v0.setWordWrap(True)
        pintar(self.origem_v0, lambda: f"color:{CORES.texto_secundario};")
        self.sugestao_v0 = QLabel("Clique no mapa no local da obra.")
        self.sugestao_v0.setObjectName("sugestaoV0")
        self.sugestao_v0.setWordWrap(True)
        self.botao_usar_v0 = QPushButton("Usar a sugestão")
        self.botao_usar_v0.setObjectName("usarSugestaoV0")
        self.botao_usar_v0.setEnabled(False)
        self._sugestao = None
        self.s1 = self._spin_fator(vento.s1, "s1Edificio")
        self.categoria = QComboBox()
        self.categoria.setObjectName("categoriaVento")
        for c in CATEGORIAS_RUGOSIDADE:
            self.categoria.addItem(f"{c} — {DESCRICAO_CATEGORIA[c]}", c)
        self.categoria.setCurrentIndex(max(self.categoria.findData(vento.categoria), 0))
        self.classe = QComboBox()
        self.classe.setObjectName("classeVento")
        for c in CLASSES_EDIFICACAO:
            self.classe.addItem(f"{c} — {DESCRICAO_CLASSE[c]}", c)
        self.classe.setCurrentIndex(max(self.classe.findData(vento.classe), 0))
        for caixa in (self.categoria, self.classe):    # descrição longa não alarga o painel; o mapa fica maior
            caixa.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            caixa.setMinimumContentsLength(24)
            caixa.setToolTip(caixa.currentText())
            caixa.currentIndexChanged.connect(lambda _k, c=caixa: c.setToolTip(c.currentText()))
        self.s3 = self._spin_fator(vento.s3, "s3Edificio")
        self.observacao_vento = QLineEdit(vento.observacao)
        self.observacao_vento.setPlaceholderText("ex.: S1 = 1,0 (terreno plano); S3 = 1,0 (edificação residencial)")
        form.addRow("V0 (velocidade básica)", self.v0)
        form.addRow("", self.origem_v0)
        form.addRow("Sugestão do mapa", self.sugestao_v0)
        form.addRow("", self.botao_usar_v0)
        form.addRow("S1 (fator topográfico)", self.s1)
        form.addRow("S2: categoria de rugosidade", self.categoria)
        form.addRow("S2: classe da edificação", self.classe)
        form.addRow("S3 (fator estatístico)", self.s3)
        form.addRow("Observação", self.observacao_vento)
        nota = QLabel("Fatores da NBR 6123:2023, informados. "
                      "A sugestão do mapa é a maior das duas isopletas vizinhas (hipótese conservadora) e só vale "
                      "depois de “Usar a sugestão”.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        lado.addWidget(nota)
        self._montar_casos_vento(vento, lado)
        from estructo_ui.janelas.vento_cobertura import GrupoVentoCobertura
        self.vento_cobertura = GrupoVentoCobertura(vento)          # MET.21c2: só no edifício metálico
        self.vento_cobertura.alterado.connect(self._atualizar)
        lado.addWidget(self.vento_cobertura)
        self.vento_cobertura.setVisible(self.tipo_estrutura.currentText() in pm.COM_ACO)
        lado.addStretch(1)
        rolagem.setMinimumWidth(coluna_lado.sizeHint().width() + rolagem.verticalScrollBar().sizeHint().width())
        self.botao_usar_v0.clicked.connect(self.usar_sugestao_v0)
        self.v0.valueChanged.connect(self._v0_digitado)
        for campo in (self.s1, self.s3):
            campo.valueChanged.connect(lambda *_: self._atualizar())
        for caixa in (self.categoria, self.classe):
            caixa.currentIndexChanged.connect(lambda *_: self._atualizar())
        self.observacao_vento.textEdited.connect(lambda *_: self._atualizar())
        self._origem_v0_texto = vento.origem_v0
        self._definindo_v0 = False

    # --- Empuxo (P.6c7; D-270 e D-193) ----------------------------------------------------
    def _montar_aba_empuxo(self, empuxo: Empuxo) -> None:
        """Solo do aterro e sobrecarga dos muros de arrimo do edifício, como a aba Vento: o empuxo é um caso permanente
        próprio e a sobrecarga um caso variável próprio, montados pela Análise (S.7c). Cada muro pode sobrepor estes
        valores no painel Propriedades (grupo Solo e empuxo)."""
        aba = QWidget()
        aba.setObjectName("abaEmpuxo")
        self.abas.addTab(aba, "Empuxo")             # JA.15: de fora para dentro
        caixa = QVBoxLayout(aba)
        self.metodo_empuxo = QComboBox()
        self.metodo_empuxo.setObjectName("metodoEmpuxo")
        for m in METODOS_EMPUXO:
            self.metodo_empuxo.addItem(m, m)
        self.metodo_empuxo.setCurrentIndex(max(self.metodo_empuxo.findData(empuxo.metodo), 0))
        self.metodo_empuxo.currentIndexChanged.connect(lambda *_: self._atualizar())
        # (campo, rótulo, grandeza, mínimo, mínimo inclusivo, máximo, casas, obrigatório)
        definicoes = (
            ("gama", "γ (peso específico natural)", "peso_especifico", 0.0, False, None, 2, True),
            ("gama_sat", "γsat (peso específico saturado)", "peso_especifico", 0.0, False, None, 2, False),
            ("phi", "φ' (ângulo de atrito efetivo)", "angulo", 0.0, True, PHI_MAXIMO - 1e-9, 1, True),
            ("coesao", "c' (coesão efetiva)", "pressao", 0.0, True, None, 2, True),
            ("delta", "δ (atrito muro-solo, só no Coulomb)", "angulo", 0.0, True, PHI_MAXIMO - 1e-9, 1, True),
            ("sobrecarga", "q (sobrecarga no aterro)", "pressao", 0.0, True, None, 2, True),
            ("nivel_agua", "Nível d'água (cota)", "comprimento", None, True, None, 3, False),
        )
        self.campos_empuxo: dict[str, CampoNumerico] = {}
        aterro = QGroupBox("Aterro (solo arrimado)")
        caixa.addWidget(aterro)
        form_aterro = QFormLayout(aterro)
        form_aterro.addRow("Método do empuxo", self.metodo_empuxo)
        cargas = QGroupBox("Sobrecarga e água")
        caixa.addWidget(cargas)
        form_cargas = QFormLayout(cargas)
        for chave, rotulo, grandeza, minimo, inclusivo, maximo, casas, obrigatorio in definicoes:
            campo = CampoNumerico(grandeza, getattr(empuxo, chave), minimo=minimo, minimo_inclusivo=inclusivo,
                                  maximo=maximo, casas=casas, obrigatorio=obrigatorio)
            campo.setObjectName(f"empuxo_{chave}")
            campo.editor.textEdited.connect(lambda *_: self._atualizar())
            self.campos_empuxo[chave] = campo
            (form_cargas if chave in ("sobrecarga", "nivel_agua") else form_aterro).addRow(rotulo, campo)
        self.campos_empuxo["nivel_agua"].editor.setPlaceholderText("sem água")
        # P.6c7c (D-271): γsat vazio = o critério `muros_gama_sat` (Central de critérios › Muros), mostrado na dica
        campo_sat = self.campos_empuxo["gama_sat"]
        gsat = self.gama_sat_do_criterio()
        texto_sat = f"{formatar_numero(de_interna(gsat, 'peso_especifico', campo_sat.unidade), 2)} {campo_sat.unidade}"
        campo_sat.editor.setPlaceholderText(f"do critério ({texto_sat})")
        campo_sat.editor.setToolTip(f"Vazio = o critério \"Muros: γsat padrão do aterro\" ({texto_sat} neste "
                                    "edifício), configurável na Central de critérios.")
        nota = QLabel("Dados do solo para os muros de arrimo do edifício. O empuxo de terra é um caso de carga permanente "
                      "próprio e a sobrecarga q no aterro um caso variável próprio; a Análise monta os casos. "
                      "Cada muro pode sobrepor estes valores no painel Propriedades (vazio = o do edifício). "
                      "Nível d'água em cota absoluta, como as cotas dos pavimentos; vazio = sem água (γsat só entra "
                      "com água). Padrões do MuroCalc; γsat vazio = o critério Muros: γsat padrão do aterro. Faixas: γ > 0, γsat ≥ γ, "
                      "0 ≤ φ' < 50°, c' ≥ 0, 0 ≤ δ ≤ φ', q ≥ 0.")
        nota.setObjectName("notaEmpuxo")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        caixa.addWidget(nota)
        caixa.addStretch(1)

    def _montar_aba_temperatura(self) -> None:
        """TR.4 (D-2741): variação de temperatura e retração de cada pavimento. A tabela usa as MESMAS linhas da aba
        Pavimentos (`modelo.linhas`), para acompanhar pavimentos acrescentados, removidos e renomeados."""
        aba = QWidget()
        aba.setObjectName("abaTemperatura")
        self.abas.addTab(aba, "Temperatura")
        caixa = QVBoxLayout(aba)
        self.tabela_temperatura = TabelaEditavel(COLUNAS_TEMPERATURA)
        self.tabela_temperatura.setObjectName("tabelaTemperatura")
        caixa.addWidget(self.tabela_temperatura, 1)
        nota = QLabel("Vazio = sem a ação. Os valores valem para todas as vigas e lajes do pavimento.\n"
                      "• Uniforme: aquecimento positivo, resfriamento negativo.\n"
                      "• Entre faces: temperatura da face de cima menos a da face de baixo.\n"
                      "• Temperatura 2: caso alternativo ao primeiro (o resfriamento, por exemplo); os dois nunca agem juntos.\n"
                      "• Retração: temperatura equivalente, sempre encurtamento (15 °C = 0,15 mm/m com α = 10⁻⁵/°C).\n"
                      "Os coeficientes γ e ψ e o α estão em Critérios › Gerais.")
        nota.setObjectName("notaTemperatura")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        caixa.addWidget(nota)
        self._ligar_linhas_temperatura()
        self.abas.currentChanged.connect(lambda _i: self.abas.currentWidget() is aba and self._ligar_linhas_temperatura())
        self.tabela_temperatura.dadosAlterados.connect(self._atualizar)

    def _ligar_linhas_temperatura(self) -> None:
        """Mostra as linhas atuais da tabela de pavimentos e refaz os erros pela posição delas."""
        modelo = self.tabela_temperatura.modelo
        modelo.beginResetModel()
        modelo.linhas = self.tabela.modelo.linhas
        modelo.endResetModel()
        self._conferir_temperatura()

    def _conferir_temperatura(self) -> None:
        """Erros da tabela de temperatura pelos valores guardados: uma linha removida ou inserida muda as posições."""
        modelo = self.tabela_temperatura.modelo
        modelo.linhas, modelo.erros = self.tabela.modelo.linhas, {}
        for r, linha in enumerate(modelo.linhas):
            for k, c in enumerate(modelo.colunas[1:], 1):
                v = linha.get(c.chave)
                if isinstance(v, str):
                    modelo.erros[(r, k)] = "Valor inválido: digite um número (vírgula decimal)."
                elif v is not None and not c.minimo <= v <= c.maximo:
                    modelo.erros[(r, k)] = (f"Valor inválido: de {formatar_numero(c.minimo, 0)} a "
                                            f"{formatar_numero(c.maximo, 0)} °C.")

    def gama_sat_do_criterio(self) -> float:
        """γsat (kN/m³) do critério `muros_gama_sat` neste edifício (o padrão do catálogo sem projeto)."""
        from estructo.modelo.empuxo import gama_sat_do_criterio
        return gama_sat_do_criterio(self.projeto, self.original)

    def empuxo(self) -> Empuxo:
        """Empuxo da aba; campo com erro fica com o último valor válido (a barra já bloqueia o OK)."""
        valores = {c: campo.valor() for c, campo in self.campos_empuxo.items()}
        return Empuxo(self.metodo_empuxo.currentData(), **valores)

    def _montar_casos_vento(self, vento: Vento, onde: QVBoxLayout) -> QGroupBox:
        """VEN-02: casos de vento e coeficiente de arrasto, como a tabela do TQS (entra em `onde` antes de encher)."""
        grupo = QGroupBox("Casos de vento e coeficiente de arrasto")
        onde.addWidget(grupo)
        caixa = QVBoxLayout(grupo)
        self.tabela_vento = TabelaEditavel(COLUNAS_CASOS_VENTO, [
            {"angulo": c.angulo, "ca": c.ca, "cota_inicial": c.cota_inicial} for c in vento.casos])
        self.tabela_vento.setObjectName("casosVento")
        self.tabela_vento.setMinimumHeight(118)      # quatro casos à vista (0°, 90°, 180°, 270°)
        self.tabela_vento.setMaximumHeight(150)
        caixa.addWidget(self.tabela_vento)
        botoes = QHBoxLayout()
        caixa.addLayout(botoes)
        inserir = QPushButton("Inserir")
        inserir.setObjectName("inserirCasoVento")
        apagar = QPushButton("Apagar")
        apagar.setObjectName("apagarCasoVento")
        self.botao_calcular_ca = QPushButton("Calcular Ca")
        self.botao_calcular_ca.setObjectName("calcularCa")
        self.botao_calcular_ca.setToolTip("Ca de cada caso pelas dimensões do edifício (NBR 6123:2023, 6.1.2).")
        for b in (inserir, apagar, self.botao_calcular_ca):
            botoes.addWidget(b)
        botoes.addStretch(1)
        form = QFormLayout()
        caixa.addLayout(form)
        self.excentricidade_vento = QDoubleSpinBox()
        self.excentricidade_vento.setObjectName("excentricidadeVento")
        self.excentricidade_vento.setRange(*FAIXA_EXCENTRICIDADE)
        self.excentricidade_vento.setDecimals(1)
        self.excentricidade_vento.setSuffix(" %")
        self.excentricidade_vento.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
        self.excentricidade_vento.setValue(vento.excentricidade)
        form.addRow("Excentricidade em todos os casos", self.excentricidade_vento)
        self.turbulencia = QComboBox()
        self.turbulencia.setObjectName("turbulenciaVento")
        self.turbulencia.addItem("Baixa (Figura 4)", "baixa")
        self.turbulencia.addItem("Alta (Figura 5, requisitos do item 6.1.3.1)", "alta")
        self.turbulencia.setCurrentIndex(max(self.turbulencia.findData(vento.turbulencia), 0))
        self.turbulencia.setToolTip("Alta turbulência só para edificação de até 80 m em cidade grande, com "
                                    "profundidade/largura > 1/3 e vizinhança alta a barlavento (NBR 6123, 6.1.3.1).")
        form.addRow("Turbulência do vento (Ca)", self.turbulencia)
        self.casos_nas_plantas = QCheckBox("Casos de vento nas plantas de formas")
        self.casos_nas_plantas.setObjectName("casosNasPlantas")
        self.casos_nas_plantas.setChecked(vento.casos_nas_plantas)
        caixa.addWidget(self.casos_nas_plantas)
        self.nota_ca = QLabel("Ângulo a partir do eixo X do edifício, anti-horário. Ca digitado ou por «Calcular Ca» "
                              "(dimensões do edifício); vazio = não informado. Cota inicial vazia = o vento começa "
                              "no Térreo, como no TQS (sem Térreo, no pavimento mais baixo).")
        self.nota_ca.setObjectName("notaCa")
        self.nota_ca.setWordWrap(True)
        pintar(self.nota_ca, lambda: f"color:{CORES.texto_secundario};")
        caixa.addWidget(self.nota_ca)
        inserir.clicked.connect(self.inserir_caso_vento)
        apagar.clicked.connect(lambda: self._remover_selecionada(self.tabela_vento))
        self.botao_calcular_ca.clicked.connect(self.calcular_ca)
        self.tabela_vento.dadosAlterados.connect(self._atualizar)
        self.excentricidade_vento.valueChanged.connect(lambda *_: self._atualizar())
        self.casos_nas_plantas.toggled.connect(lambda *_: self._atualizar())
        self.turbulencia.currentIndexChanged.connect(lambda *_: self._atualizar())
        return grupo

    def inserir_caso_vento(self) -> None:
        usados = [l.get("angulo") for l in self.tabela_vento.modelo.linhas]
        if len({round(math.degrees(a), 6) for a in usados if isinstance(a, (int, float))} & set(range(0, 360, 45))) == 8:
            self.nota_ca.setText("Os oito ângulos múltiplos de 45° já estão na tabela: digite o ângulo do caso novo "
                                 "numa linha existente ou apague um caso.")
            return
        self.tabela_vento.modelo.adicionar_linha({"angulo": proximo_angulo_vento(usados), "ca": None,
                                                 "cota_inicial": None})

    def calcular_ca(self) -> None:
        """D-472: Ca de cada caso pelas dimensões do edifício; o caso que não fecha fica como estava, com o motivo."""
        from estructo.analitico import vento as vt
        from estructo.cargas import arrasto as ar
        modelo = self.tabela_vento.modelo
        k_ca = next(k for k, c in enumerate(modelo.colunas) if c.chave == "ca")
        turbulencia = self.turbulencia.currentData()
        linhas, detalhes, figura = [], [], ar.FIGURA.get(turbulencia, "")
        for r, l in enumerate(modelo.linhas):
            angulo, cota = l.get("angulo"), l.get("cota_inicial")
            if not isinstance(angulo, (int, float)):
                continue
            cota = cota if isinstance(cota, (int, float)) else None
            if self.projeto is not None:             # D-3091: cota vazia = Térreo, como nas forças
                cota = vt.cota_inicial_do_caso(self.projeto, self.original, cota)
            res = ar.calcular(self.original, angulo, cota, turbulencia)
            graus = f"{math.degrees(angulo):.0f}°"
            if res.ca is None:
                linhas.append(f"{graus}: {res.motivo}")
                continue
            modelo.setData(modelo.index(r, k_ca), f"{res.ca:.2f}".replace(".", ","))
            d = res.dimensoes
            linhas.append(f"{graus}: Ca = {res.ca:.2f} (ℓ1 = {d.l1:.2f} m; ℓ2 = {d.l2:.2f} m; h = {d.h:.2f} m)"
                          .replace(".", ","))
            linhas += [f"   aviso: {a}" for a in d.avisos]
            detalhes.append(f"{graus}: {res.motivo}")
        if linhas:          # cabeçalho uma vez; h/ℓ1 e ℓ1/ℓ2 de cada caso na dica, para a nota caber na aba
            linhas.insert(0, f"Ca pela NBR 6123:2023, 6.1.2, {figura}:")
        self.nota_ca.setText("\n".join(linhas) or "Nenhum caso de vento na tabela.")
        self.nota_ca.setToolTip("\n".join(detalhes))

    def _casos_vento(self) -> list[CasoVento]:
        casos = []
        for l in self.tabela_vento.modelo.linhas:
            angulo = l.get("angulo")
            if not isinstance(angulo, (int, float)):
                continue                       # célula com erro: a barra já bloqueia o OK
            numero = lambda v: v if isinstance(v, (int, float)) else None  # noqa: E731
            casos.append(CasoVento(angulo, numero(l.get("ca")), numero(l.get("cota_inicial"))))
        return casos

    def _spin_fator(self, valor: float, nome: str) -> QDoubleSpinBox:
        campo = QDoubleSpinBox()
        campo.setObjectName(nome)
        campo.setRange(*FAIXA_S)
        campo.setDecimals(2)
        campo.setSingleStep(0.01)
        campo.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
        campo.setValue(valor)
        return campo

    def _ao_clicar_mapa(self, x: float, y: float) -> None:
        s = self.mapa_isopletas.sugerir((x, y)) if self.mapa_isopletas else None
        self._sugestao = s
        self.botao_usar_v0.setEnabled(s is not None)
        if s is None:
            self.sugestao_v0.setText("Ponto fora do mapa: escolha um local dentro do Brasil.")
        elif s.menor == s.maior:
            self.sugestao_v0.setText(f"Entre duas isopletas de {s.v0:.0f} m/s; sugerida {s.v0:.0f} m/s.")
        else:
            self.sugestao_v0.setText(f"Isopletas vizinhas: {s.menor:.0f} e {s.maior:.0f} m/s; "
                                     f"sugerida a maior, {s.v0:.0f} m/s.")

    def usar_sugestao_v0(self) -> None:
        s = self._sugestao
        if s is None:
            return
        self._definindo_v0 = True
        self.v0.setValue(s.v0)
        self._definindo_v0 = False
        self._origem_v0_texto = (f"mapa de isopletas da NBR 6123: vizinhas {s.menor:.0f} e {s.maior:.0f} m/s, "
                                 "adotada a maior")
        self.origem_v0.setText(self._origem_v0_texto)
        self._atualizar()

    def _v0_digitado(self, valor: float) -> None:
        if not self._definindo_v0:
            self._origem_v0_texto = "informado pelo usuário" if valor > 0 else ""
            self.origem_v0.setText(self._origem_v0_texto)
        self._atualizar()

    def vento(self) -> Vento:
        return Vento(round(self.v0.value(), 1), self._origem_v0_texto if self.v0.value() > 0 else "",
                     round(self.s1.value(), 2), self.categoria.currentData(), self.classe.currentData(),
                     round(self.s3.value(), 2), self.observacao_vento.text().strip(), self._casos_vento(),
                     round(self.excentricidade_vento.value(), 1), self.casos_nas_plantas.isChecked(),
                     self.turbulencia.currentData(), *self.vento_cobertura.valores())

    @property
    def tabela_criterios(self) -> QTableWidget:
        """A tabela dos critérios do edifício, preenchida no primeiro uso (JA.8d)."""
        if not self._criterios_preenchidos:
            self._criterios_preenchidos = True
            self._preencher_criterios()
        return self._tabela_criterios

    def _preencher_criterios(self) -> None:
        if self.projeto is None:
            return
        proprios = [c for c in self.projeto.criterios if c.escopo == "edifício" and c.alvo == self.original.id]
        definicoes = [d for d in cr.CATALOGO if "edifício" in d.escopos]
        self._tabela_criterios.setRowCount(len(definicoes))
        nomes = {self.original.id: self.original.nome}
        for r, d in enumerate(definicoes):
            v = cr.valor_efetivo(d.chave, proprios + [c for c in self.projeto.criterios if c.escopo == "escritório"],
                                 self.original.norma, edificio=self.original.id, nomes=nomes)
            valor = (formatar_numero(v.valor, 3).rstrip("0").rstrip(",") if d.tipo == "número"
                     else cr.formatar_valor(d, v.valor))   # P.8a: critério com tipo
            for k, texto in enumerate((d.rotulo, valor, v.origem)):
                self._tabela_criterios.setItem(r, k, QTableWidgetItem(texto))
        self._tabela_criterios.resizeColumnsToContents()

    # --- conversão tabela ↔ domínio ----------------------------------------------------
    @staticmethod
    def _linha(p: Pavimento) -> dict:
        def real(v):    # a tabela só aceita float (um int vindo do código vira "inválido")
            return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v
        return {"nome": p.nome, "tipo": p.tipo, "cota": real(p.cota), "pe_direito": real(p.pe_direito),
                "repeticoes": float(p.repeticoes), "fck": _fck_para_texto(p.fck),
                "fck_pilares": _fck_para_texto(p.fck_pilares), "protendido": "Sim" if p.protendido else "Não",
                "niveis_auxiliares": niveis_para_texto(p.niveis_auxiliares),
                "sigla": str(getattr(p, "sigla", "") or ""), "id": p.id, **_temperatura_para_linha(p)}

    def obra(self):
        """A obra do projeto com o que está nos campos, ou None se nada mudou (ou janela sem projeto)."""
        if not self.campos_obra or self.projeto is None:
            return None
        from estructo.modelo import Obra
        texto = {k: c.text().strip() for k, c in self.campos_obra.items()}
        clientes = self.clientes_obra.valores()
        nova = Obra(nome=texto["nome"], cliente=separar(clientes[0])[0] if clientes else "", clientes=clientes,
                    cidade=texto["cidade"], uf=self.uf_obra.currentData() or "", endereco=texto["endereco"],
                    autores=self.autores_obra.valores())
        return None if nova == self.projeto.obra else nova

    def edificio(self) -> Edificio:
        """Edifício montado com o conteúdo atual da janela (mesmos IDs do original), independente do original: é o que
        o OK grava no projeto."""
        return self._montar_edificio(leve=False)

    def _edificio_da_tela(self) -> Edificio:
        """JA.1 (15/12/2026): o mesmo edifício de `edificio()`, para a janela só LER (pendências, «alterado», corte,
        ocorrências): os elementos são os mesmos objetos do original, sem cópia funda; só o que a montagem recalcula
        (lances dos pilares, níveis de muros, escadas e cortinas) é copiado. Antes, cada atualização da janela fazia
        4 cópias fundas do edifício inteiro (OBRA-7: abrir 3,1 s; cada tecla ~1,7 s)."""
        return self._montar_edificio(leve=True)

    def _montar_edificio(self, leve: bool) -> Edificio:
        copiar = (lambda x: x) if leve else copy.deepcopy
        pavimentos = []
        for linha in self.tabela.modelo.linhas:
            rep = linha.get("repeticoes")
            pav = Pavimento(
                nome=str(linha.get("nome") or ""), cota=linha.get("cota") if isinstance(linha.get("cota"), float) else float("nan"),
                pe_direito=linha.get("pe_direito") if isinstance(linha.get("pe_direito"), float) else float("nan"),
                tipo=str(linha.get("tipo") or "Tipo"),
                repeticoes=int(round(rep)) if isinstance(rep, float) else 0,
                fck=_fck_do_texto(linha.get("fck")), fck_pilares=_fck_do_texto(linha.get("fck_pilares")),
                protendido=linha.get("protendido") == "Sim",
                sigla=re.sub(r"[^A-Z0-9]", "", str(linha.get("sigla") or "").upper())[:6], **_temperatura_da_linha(linha))
            if linha.get("id"):
                pav.id = linha["id"]
            pavimentos.append(pav)
        pavimentos.sort(key=lambda p: p.cota)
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
        e = Edificio(self.nome.text().strip(), self.uso.currentText() if self.uso.currentIndex() >= 0 else "",
                     pavimentos, corpos, juntas)
        e.fundacao = self.fundacao.currentText()
        e.norma = self.norma.currentText()
        e.modelo_estrutural = next((k for k, b in self.botoes_modelo.items() if b.isChecked()), "IV")
        for campo, caixa in self.fcks.items():
            setattr(e, campo, float(caixa.currentData()))
        e.caa = self.caa.currentData()
        e.controle_rigoroso = self.controle.isChecked()
        e.caa_nota_a, e.caa_nota_b = self.nota_a.isChecked(), self.nota_b.isChecked()
        e.cobrimentos_usuario = {el: c.valor() for el, c in self.campos_cobrimento.items()
                                 if c.editor.text().strip() and isinstance(c.valor(), float)}
        e.justificativa_cobrimento = self.justificativa.text().strip()
        e.vento = self.vento()
        e.empuxo = self.empuxo()
        e.tipo_estrutura, e.pre_moldado = self.tipo_estrutura.currentText(), self.dados_pre_moldado()      # PRE.3
        e.id = self.original.id
        # tudo o que esta janela não edita segue do original (anotações, folhas, documentos, vistas das folhas, cortes,
        # eixos, casos de carga, processamento…; D.2O, D.2P, J.1c, G.17c, G.18, LP.3c2). JA.0 (15/12/2026): antes a
        # lista era escrita à mão e o OK apagava o que ficava de fora dela (documentos, vistas das folhas, RPUs…)
        for campo in _campos_nao_editados(Edificio, EDITADOS_EDIFICIO):
            setattr(e, campo, copiar(getattr(self.original, campo)))
        # configuração de desenho do edifício: segue do original (ou do template carregado); antes de 11/11/2026 o
        # esquema de plotagem se perdia ao aplicar os Dados do edifício
        origem_desenho = getattr(self, "_desenho_do_template", None)
        for campo in CONFIG_DE_DESENHO:
            setattr(e, campo, copiar(origem_desenho[campo] if origem_desenho is not None
                                     else getattr(self.original, campo)))
        from estructo.modelo.lotes_aco import com_as_buscas
        e.organizacao_metalica = com_as_buscas(e.organizacao_metalica, getattr(self, "_buscas_do_template", ()))      # AS.8b
        # elementos não se editam aqui: seguem do original, pelos ids das plantas (D.2K, H.1); o pavimento novo nasce
        # vazio. Todo campo da planta fora da tabela segue (JA.0: cortinas, paredes, piscinas, RPUs, cabos… se perdiam)
        originais = {p.id: p for p in self.original.pavimentos}
        texto_niveis = {linha.get("id"): linha.get("niveis_auxiliares") for linha in self.tabela.modelo.linhas}
        for pav in e.pavimentos:
            origem = originais.get(pav.id)
            if origem is not None:
                for campo in _campos_nao_editados(Pavimento, EDITADOS_PAVIMENTO):
                    valor = getattr(origem, campo)
                    # na montagem só para ler, o que `sincronizar_niveis` recalcula é copiado (o original não muda)
                    if leve and campo == "lajes":      # VI.10e7: das lajes, só a rampa vinculada é recalculada
                        valor = [copy.copy(x) if x.rampa else x for x in valor]
                    setattr(pav, campo, copy.deepcopy(valor) if leve and campo in RECALCULADOS_NA_PLANTA
                            else copiar(valor))
            pav.niveis_auxiliares = niveis_do_texto(texto_niveis.get(pav.id) or "",
                                                    origem.niveis_auxiliares if origem else ())
            if origem is None:                  # G.18: o pavimento novo recebe os títulos replicados do edifício
                from estructo.modelo.titulos_planta import instancias_faltantes
                pav.desenhos.extend(instancias_faltantes(e, pav))
        if leve:                       # sincronizar_lances troca a lista de lances e grava deslocamentos em cada lance
            e.pilares = [_pilar_para_ler(p) for p in self.original.pilares]
        else:
            e.pilares = copy.deepcopy(self.original.pilares)
        from estructo.modelo.elementos import sincronizar_lances
        for pilar in e.pilares:
            sincronizar_lances(e, pilar)
        # K.10i: muros e escadas com nível vinculado acompanham as cotas da janela já aqui, para a validação de antes do
        # OK ver o H e os desníveis novos (com uma cota ainda inválida na tabela, sincronizar_elemento os deixa como
        # estão e a pendência acusa)
        from estructo.modelo.niveis import sincronizar_niveis
        sincronizar_niveis(e)
        return e

    # --- ações -------------------------------------------------------------------------
    def adicionar_pavimento(self, abaixo: bool = False) -> None:
        """«Adicionar acima» e «Adicionar abaixo» (pedido do Eng. Rodrigo, 21/11/2026): o pavimento novo (pé-direito
        3,00 m) entra logo acima ou logo abaixo da linha escolhida, que fica na cota dela; os pavimentos do outro lado
        se deslocam (acima sobem, abaixo descem). Sem linha escolhida: acima vai ao topo e abaixo, ao pé do edifício.
        Pé-direito até o pavimento de baixo (26/11/2026): o novo abaixo fica 3,00 m abaixo da linha escolhida (que
        passa a ter esse pé-direito) e herda a distância que ela tinha até o de baixo (zero, se ela era a mais baixa);
        o novo acima herda a distância da linha escolhida até a de cima, que passa a ficar 3,00 m acima dele (no topo,
        o novo fica 3,00 m acima). Linha que se repete guarda o pé-direito dela (a distância entre as repetições) e
        muda só a distância da primeira repetição."""
        linhas = self.tabela.modelo.linhas
        escolhidas = sorted({i.row() for i in self.tabela.selectionModel().selectedRows()}) \
            if self.tabela.selectionModel() is not None else []
        if escolhidas and 0 <= escolhidas[0] < len(linhas):
            ref = escolhidas[-1] if abaixo else escolhidas[0]
        else:
            ref = len(linhas) - 1 if abaixo else 0
        def distancia_abaixo(k: int) -> float | None:
            """Da primeira repetição da linha k até a última da linha de baixo (None sem linha de baixo)."""
            if k + 1 >= len(linhas):
                return None
            c, b = linhas[k].get("cota"), linhas[k + 1].get("cota")
            pe_b, rep_b = linhas[k + 1].get("pe_direito"), linhas[k + 1].get("repeticoes")
            if not all(isinstance(v, float) for v in (c, b, pe_b, rep_b)):
                return None
            return max(c - (b + pe_b * (max(rep_b, 1.0) - 1)), 0.0)

        def afastar(k: int) -> None:
            """A linha k passa a ficar 3,00 m acima da de baixo (o pé-direito; na que se repete, a primeira repetição)."""
            rep_k = linhas[k].get("repeticoes") if isinstance(linhas[k].get("repeticoes"), float) else 1.0
            if rep_k <= 1:
                linhas[k]["pe_direito"] = PE_DIREITO_NOVO
            linhas[k]["_primeiro"] = PE_DIREITO_NOVO

        cota, pe_novo = 0.0, PE_DIREITO_NOVO
        if linhas and 0 <= ref < len(linhas) and isinstance(linhas[ref].get("cota"), float):
            atual = linhas[ref]
            pe = atual.get("pe_direito") if isinstance(atual.get("pe_direito"), float) else 0.0
            rep = atual.get("repeticoes") if isinstance(atual.get("repeticoes"), float) else 1.0
            if abaixo:
                d = distancia_abaixo(ref)
                pe_novo = 0.0 if d is None else d              # abaixo do mais baixo: o novo é o mais baixo
                afastar(ref)
                cota = atual["cota"] - PE_DIREITO_NOVO
            else:
                d = distancia_abaixo(ref - 1) if ref > 0 else None
                if d is not None and d > 0:
                    pe_novo = d
                    afastar(ref - 1)
                cota = atual["cota"] + pe * (rep - 1) + pe_novo
        posicao = (ref + 1 if abaixo else ref) if linhas else 0
        # abaixo do térreo ou de um subsolo, o novo é subsolo (o nome segue a sequência 1SS, 2SS…)
        tipo = "Subsolo" if abaixo and linhas and linhas[ref].get("tipo") in ("Térreo", "Subsolo") else "Tipo"
        modelo = self.tabela.modelo
        nome = ""                                   # automático: recebe o número na sequência
        modelo.beginInsertRows(modelo.index(0, 0).parent(), posicao, posicao)
        linhas.insert(posicao, {"nome": nome, "tipo": tipo, "cota": cota, "pe_direito": pe_novo if linhas else 0.0,
                                "repeticoes": 1.0, "fck": FCK_DO_EDIFICIO, "fck_pilares": FCK_DO_EDIFICIO,
                                "protendido": "Não"})
        modelo.erros = {(r + 1 if r >= posicao else r, k): e for (r, k), e in modelo.erros.items()}
        modelo.endInsertRows()
        modelo.dadosAlterados.emit()
        ancora = (ref if abaixo else ref + 1) if len(linhas) > 1 else None
        self.encadear_cotas(ancora)
        self.tabela.selectRow(posicao)

    def adicionar_pavimento_abaixo(self) -> None:
        self.adicionar_pavimento(abaixo=True)

    def encadear_cotas(self, linha_ancora: int | None = None) -> None:
        """Recalcula a coluna Cota na ordem da tabela (de cima para baixo na tela).

        Sem âncora, o pavimento mais baixo fica na cota dele; com âncora, a linha `linha_ancora` fica
        na cota que tem agora e o resto se desloca junto. Linha com pé-direito, repetições ou cota
        inválidos suspende o recálculo até ser corrigida."""
        modelo = self.tabela.modelo
        linhas = modelo.linhas
        if not linhas:
            return
        de_baixo = list(reversed(range(len(linhas))))           # índices das linhas, de baixo para cima
        pes, reps = [], []
        for n, r in enumerate(de_baixo):
            h, rep = linhas[r].get("pe_direito"), linhas[r].get("repeticoes")
            # pé-direito até o de baixo (26/11/2026): só o mais baixo pode ter zero (a fundação não tem pavimento abaixo)
            if not isinstance(h, float) or not isinstance(rep, float) or h < 0 or (h <= 0 and (n > 0 or rep > 1)):
                return
            pes.append(h)
            reps.append(max(int(round(rep)), 1))
        ancora = len(linhas) - 1 if linha_ancora is None else linha_ancora
        cota_ancora = linhas[ancora].get("cota")
        if not isinstance(cota_ancora, float):
            return
        # o que se repete guarda a distância da primeira repetição até o de baixo (o tipo com pé-direito 2,88 m a
        # 3,00 m do térreo), a do último encadeamento (`_guardar_primeiros`; a cota recém-digitada não a muda)
        primeiros = [linhas[r].get("_primeiro") if isinstance(linhas[r].get("_primeiro"), float) else None
                     for r in de_baixo]
        cotas = cotas_encadeadas(pes, reps, de_baixo.index(ancora), cota_ancora, primeiros)
        k = next(i for i, c in enumerate(modelo.colunas) if c.chave == "cota")
        self._encadeando = True
        try:
            for r, z in zip(de_baixo, cotas):
                linhas[r]["cota"] = z
                modelo.erros.pop((r, k), None)
            modelo.dataChanged.emit(modelo.index(0, k), modelo.index(len(linhas) - 1, k))
            _guardar_primeiros(linhas)
            # o mais baixo (a fundação) não tem pavimento abaixo: pé-direito zero (26/11/2026); o que se repete guarda o
            # dele, que é a distância entre as repetições
            kp = next(i for i, c in enumerate(modelo.colunas) if c.chave == "pe_direito")
            if reps[0] == 1 and pes[0] != 0.0:
                linhas[de_baixo[0]]["pe_direito"] = 0.0
                modelo.dataChanged.emit(modelo.index(de_baixo[0], kp), modelo.index(de_baixo[0], kp))
            self._renomear_automaticos()
            modelo.dadosAlterados.emit()
        finally:
            self._encadeando = False

    def _renomear_automaticos(self) -> None:
        """O nome acompanha o tipo e a posição (pedido de 09/11/2026): "Ático", "Térreo", "Pavimento 3"
        na sequência 0, 1, 2... de baixo para cima. Nome digitado pelo usuário não muda."""
        modelo = self.tabela.modelo
        linhas = modelo.linhas
        dados = []
        for l in linhas:
            rep = l.get("repeticoes")
            if not isinstance(l.get("cota"), float):
                return
            dados.append((str(l.get("nome") or ""), str(l.get("tipo") or "Tipo"), l["cota"],
                          max(int(round(rep)), 1) if isinstance(rep, float) else 1))
        k = next(i for i, c in enumerate(modelo.colunas) if c.chave == "nome")
        for r, nome in enumerate(nomes_automaticos(dados)):
            if linhas[r].get("nome") != nome:
                linhas[r]["nome"] = nome
                modelo.erros.pop((r, k), None)
        modelo.dataChanged.emit(modelo.index(0, k), modelo.index(len(linhas) - 1, k))

    def _ao_editar_pavimento(self, inicio, fim, *_):
        if self._encadeando:
            return
        chave = self.tabela.modelo.colunas[inicio.column()].chave
        if chave == "cota":
            self.encadear_cotas(inicio.row())
        elif chave in ("pe_direito", "repeticoes"):
            self.encadear_cotas()
        elif chave == "tipo":
            self._encadeando = True
            try:
                self._renomear_automaticos()
                self.tabela.modelo.dadosAlterados.emit()
            finally:
                self._encadeando = False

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
            if tabela is self.tabela:
                self.encadear_cotas()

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
    def alterado(self, e: Edificio | None = None) -> bool:
        """Mudou o edifício ou a obra do projeto (só a obra também conta para o OK)."""
        return self.edificio_alterado(e) or self.obra() is not None

    def edificio_alterado(self, e: Edificio | None = None) -> bool:
        e = e or self._edificio_da_tela()
        return (self._resumo(e) != self._originais or self.fundacao_acrescentada
                or self.tabela.alterado() or self.tabela_corpos.alterado() or self.tabela_juntas.alterado()
                or self.tabela_vento.alterado())

    def conferir_pendencias(self) -> None:
        """Faz agora a conferência das pendências que ficou para depois de abrir (JA.8d), se ainda não rodou."""
        e0, self._pendencias_ao_abrir = self._pendencias_ao_abrir, None
        if e0 is not None and shiboken6.isValid(self):
            self._mostrar_pendencias(e0)

    def _atualizar(self, ao_abrir: bool = False) -> None:
        self.conferir_pendencias()
        self._conferir_temperatura()
        self.barra.atualizar()
        # 7.4.7.4 da NBR 6118:2023: Δc = 5 mm só para estruturas da NBR 9062 (DUVIDAS D-02)
        aplicavel = dur.reducao_controle_aplicavel(self.norma.currentText())
        self.controle.setEnabled(aplicavel)   # no perfil 2023 a caixa fica cinza, com o motivo na dica
        self.controle.setToolTip("" if aplicavel else dur.AVISO_CONTROLE_2023)
        self.motivo_controle.setVisible(not aplicavel)
        classe = self.caa.currentData() or "II"
        self.nota_b.setEnabled(classe in ("II", "III"))        # na tabela 6.1 a nota b só vale para II e III
        de_projeto = dur.caa_de_projeto(classe, self.nota_a.isChecked(), self.nota_b.isChecked() and
                                        self.nota_b.isEnabled())
        self.caa_projeto.setText(classe if de_projeto == classe else
                                 f"{de_projeto} (uma classe mais branda que a {classe}; as notas não somam)")
        validas = (self.tabela.valido() and self.tabela_corpos.valido() and self.tabela_juntas.valido()
                   and self.tabela_vento.valido() and self.tabela_temperatura.valido()
                   and all(c.valido() for c in self.campos_cobrimento.values())
                   and all(c.valido() for c in self.campos_empuxo.values())
                   and (self.tipo_estrutura.currentText() not in pm.COM_PRE_MOLDADO or self.aba_pre_moldados is None
                        or self.aba_pre_moldados.valido()))
        e = self._edificio_da_tela()          # JA.1: uma montagem por atualização, sem cópia funda
        if e.tipo_estrutura in pm.COM_ACO:
            self.vento_cobertura.mostrar(self.original, e.vento)
            validas = validas and e.vento.cpi_min <= e.vento.cpi_max
        alterado = self.alterado(e)
        self.barra.botao_aplicar.setEnabled(validas and alterado and bool(self.nome.text().strip()))
        if validas:   # a barra só vê as tabelas e os cobrimentos; combos, vento e critérios contam aqui
            self.barra.motivo.setText("Edifício sem nome." if not self.nome.text().strip()
                                      else "" if alterado else "Nada alterado")
        elif not self.tabela_temperatura.valido():
            self.barra.motivo.setText("Corrija os valores da aba Temperatura.")
        if ao_abrir:
            self._pendencias_ao_abrir = e
            QTimer.singleShot(0, self.conferir_pendencias)
        else:
            self._mostrar_pendencias(e)
        self._atualizar_cobrimentos(e)
        if self.aba_pre_moldados is not None:
            self.aba_pre_moldados.mostrar_automaticos(e, self._criterios_da_tela())
        minimo = dur.classe_minima(e.caa_projeto) if e.caa in dur.CLASSES_AGRESSIVIDADE else None
        self.nota_fck.setText(
            (f"Classe mínima para a CAA {e.caa_projeto}: C{minimo:g} (NBR 6118 tabela 7.1). " if minimo else "")
            + "Para usar outro fck numa planta, preencha as colunas de fck na aba Pavimentos. O fck de elementos "
            "protendidos vale na planta marcada «Protendido» (aba Pavimentos): vigas e lajes da planta inteira recebem "
            "esse fck. As vigas marcadas como protendidas no modelador usam o fck das vigas protendidas.")
        self._mostrar_instancias(e)
        self._atualizar_remover()

    def _criterios_da_tela(self) -> list:
        """Os critérios do projeto; no edifício novo com template, os do template (que entram ao criar; no que já existe
        o OK não os aplica)."""
        from estructo.modelo import Criterio
        criterios = list(self.projeto.criterios) if self.projeto is not None else []
        novo = self.projeto is None or all(e.id != self.original.id for e in self.projeto.edificios)
        if self.criterios_template and novo:
            chaves = set(self.criterios_template)
            criterios = [c for c in criterios if not (c.alvo == self.original.id and c.chave in chaves)]
            criterios += [Criterio(k, v, "edifício", self.original.id) for k, v in self.criterios_template.items()]
        return criterios

    def _mostrar_pendencias(self, e: Edificio) -> None:
        """As pendências do edifício da tela; uma pendência nova (que o edifício não tinha ao abrir) trava o OK."""
        # P.6c7c: os critérios do projeto entram para o γsat vazio valer o critério do edifício (D-271)
        criterios = self._criterios_da_tela()
        problemas = [p for p in validar(Projeto(edificios=[e], regioes=[], criterios=criterios))
                     if p.caminho.startswith("edificios[0]")
                     and p.caminho != "edificios[0].nome"]
        # IU.8: a tela de entrada mostra o texto sem o código da dúvida (o código fica na memória de cálculo)
        erros = [sem_codigos(p.mensagem) for p in problemas if p.severidade == ERRO]
        avisos = [sem_codigos(p.mensagem) for p in problemas if p.severidade == AVISO]
        erros[0:0] = [sem_codigos(m) for m in problemas_fundacao(e)]
        if self._erros_originais is None:
            self._erros_originais = set(erros)
        if not self.nome.text().strip():
            erros.insert(0, "Edifício sem nome.")
        novos = [m for m in erros if m not in self._erros_originais]
        if novos:
            self.barra.botao_aplicar.setEnabled(False)
        antigos = [m for m in erros if m in self._erros_originais]
        texto = (("Pendências: " + " • ".join(novos)) if novos else "") + (
            ("  " if novos else "") + "Pendências que o edifício já tinha (não impedem o OK; corrija no modelo): "
            + " • ".join(antigos) if antigos else "")
        texto = texto or "Sem pendências neste edifício."
        if avisos:
            texto += "  Avisos: " + " • ".join(avisos)
        self.pendencias.setText(texto)

    def _atualizar_remover(self) -> None:
        """A Fundação é obrigatória: a linha da única Fundação não se remove."""
        linhas = self.tabela.modelo.linhas
        r = self.tabela.currentIndex().row()
        fundacoes = sum(l.get("tipo") == "Fundação" for l in linhas)
        unica = 0 <= r < len(linhas) and linhas[r].get("tipo") == "Fundação" and fundacoes == 1
        self.botao_remover.setEnabled(0 <= r < len(linhas) and not unica)
        self.botao_remover.setToolTip("O edifício precisa do pavimento Fundação." if unica else "")

    def _atualizar_cobrimentos(self, e: Edificio) -> None:
        for elemento in dur.ELEMENTOS_EDIFICIO:
            try:
                c = dur.cobrimento_nominal(e.caa_projeto, elemento, e.norma, controle_rigoroso=e.controle_rigoroso)
            except ValueError:
                self.rotulos_norma[elemento].setText("—")
                continue
            self.rotulos_norma[elemento].setText(f"{c.valor:g}")
            self.rotulos_norma[elemento].setToolTip(c.origem)              # a origem fica na dica (21/11/2026)
            self.campos_cobrimento[elemento].editor.setPlaceholderText(f"{c.valor:g}")   # em branco: o mínimo

    def _mostrar_instancias(self, e: Edificio | None = None) -> None:
        e = e or self._edificio_da_tela()
        self._texto_instancias(e)
        self.corte.mostrar(e, self.pavimento_em_edicao(e))

    def pavimento_em_edicao(self, e: Edificio | None = None) -> str | None:
        """Id do pavimento da linha atual (pavimento novo ainda sem id: pelo nome)."""
        linha = self.tabela.currentIndex().row()
        if linha < 0 or linha >= len(self.tabela.modelo.linhas):
            return None
        dados = self.tabela.modelo.linhas[linha]
        e = e or self._edificio_da_tela()
        alvo = next((p for p in e.pavimentos if (dados.get("id") and p.id == dados["id"])
                     or (not dados.get("id") and p.nome == dados.get("nome"))), None)
        return alvo.id if alvo else None

    def _texto_instancias(self, e: Edificio | None = None) -> None:
        linha = self.tabela.currentIndex().row()
        if linha < 0 or linha >= len(self.tabela.modelo.linhas):
            self.instancias.setText("Selecione um pavimento.")
            return
        dados = self.tabela.modelo.linhas[linha]
        e = e or self._edificio_da_tela()
        alvo = next((p for p in e.pavimentos if (dados.get("id") and p.id == dados["id"])
                     or (not dados.get("id") and p.nome == dados.get("nome"))), None)
        if alvo is None:
            self.instancias.setText("")
            return
        inst = e.instancias_de(alvo.id)
        if len(inst) <= 1:
            self.instancias.setText(f"<b>{alvo.nome}</b>: ocorre uma vez (cota {formatar_numero(alvo.cota, 3)} m).")
            return
        itens = "; ".join(f"{i.nome}: cota {formatar_numero(i.cota, 3)} m" for i in inst)
        self.instancias.setText(f"<b>{alvo.nome}</b> se repete {len(inst)} vezes; alterar este pavimento muda "
                                f"todas estas ocorrências: {itens}.")
