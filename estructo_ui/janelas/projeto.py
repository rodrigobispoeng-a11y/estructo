"""Projeto (ENT-01): descrição para o inspector e assistente "Novo projeto" curto (C.2)."""
from __future__ import annotations

from datetime import date

from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWizard,
    QWizardPage,
)

from estructo.modelo.obra import UFS
from estructo.modelo import ERRO, PERFIS_NORMA, Edificio, Obra, Projeto, adicionar_edificio, edificio_padrao, validar
from estructo.propriedades import ESCOLHA, NUMERO, TEXTO, DescricaoObjeto, Propriedade
from estructo.unidades import PERFIS, unidade_de_apresentacao
from estructo_ui.adaptador import Atributos, lista_para_texto, texto_para_lista
from estructo_ui.entrada import CampoNumerico
from estructo_ui.tema.qt import icone
from estructo_ui.textos_tela import sem_codigos

# o perfil interno "TQS" (tf) aparece como «Técnico» (pedido de 21/11/2026: nenhuma referência ao TQS na tela)
NOME_PERFIL = {"TQS": "Técnico"}
OPCOES_PERFIL = tuple((f"{NOME_PERFIL.get(nome, nome)} (força em {unidade_de_apresentacao('forca', nome)})", nome)
                      for nome in PERFIS)

DESCRICAO_PROJETO = DescricaoObjeto("Projeto", "edificio", (
    Propriedade("obra", "Obra", "Identificação", TEXTO),
    Propriedade("cliente", "Clientes (separar com ;)", "Identificação", TEXTO, obrigatorio=False),
    Propriedade("autores", "Autores (separar com ;)", "Identificação", TEXTO, obrigatorio=False),
    Propriedade("cidade", "Cidade", "Local", TEXTO, obrigatorio=False),
    Propriedade("uf", "Estado", "Local", ESCOLHA, opcoes=(("—", ""),) + tuple((f"{s} — {n}", s) for s, n in UFS)),
    Propriedade("endereco", "Endereço", "Local", TEXTO, obrigatorio=False),
    Propriedade("perfil_unidades", "Unidades de apresentação", "Unidades e norma", ESCOLHA, opcoes=OPCOES_PERFIL),
    Propriedade("norma", "Norma de concreto", "Unidades e norma", ESCOLHA,
                opcoes=tuple((n, n) for n in PERFIS_NORMA)),
    Propriedade("norte", "Norte (a partir de Y, horário)", "Referencial", NUMERO, grandeza="angulo",
                minimo=-6.2832, maximo=6.2832, casas=1),
    Propriedade("origem_x", "Origem compartilhada X", "Referencial", NUMERO, grandeza="comprimento", casas=3),
    Propriedade("origem_y", "Origem compartilhada Y", "Referencial", NUMERO, grandeza="comprimento", casas=3),
    Propriedade("rotacao_origem", "Rotação do X interno (anti-horário)", "Referencial", NUMERO, grandeza="angulo",
                minimo=-6.2832, maximo=6.2832, casas=3),
    Propriedade("cota_referencia", "Cota do nível 0,00", "Referencial", NUMERO, grandeza="comprimento", casas=3),
    Propriedade("referencial_altimetrico", "Referencial altimétrico", "Referencial", TEXTO, obrigatorio=False),
))

MAPA_PROJETO = {
    "obra": "obra.nome", "cliente": "obra.clientes", "autores": "obra.autores", "cidade": "obra.cidade",
    "uf": "obra.uf", "endereco": "obra.endereco", "perfil_unidades": "perfil_unidades", "norma": "norma",
    "norte": "norte", "origem_x": "origem_x", "origem_y": "origem_y", "rotacao_origem": "rotacao_origem", "cota_referencia": "cota_referencia",
    "referencial_altimetrico": "referencial_altimetrico",
}


def atributos_do_projeto(projeto: Projeto) -> Atributos:
    return Atributos(projeto, MAPA_PROJETO, {"autores": (lista_para_texto, texto_para_lista), "cliente": (lista_para_texto, texto_para_lista)})


class AssistenteNovoProjeto(QWizard):
    """Três páginas curtas. Tudo pode ficar em branco: o projeto nasce incompleto e avisa."""

    def __init__(self, pai=None, perfil_padrao: str = "TQS") -> None:
        super().__init__(pai)
        self.setWindowTitle("Novo projeto")
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setOption(QWizard.WizardOption.NoBackButtonOnStartPage, True)
        self.setButtonText(QWizard.WizardButton.FinishButton, "Criar projeto")
        self.setButtonText(QWizard.WizardButton.NextButton, "Avançar >")
        self.setButtonText(QWizard.WizardButton.BackButton, "< Voltar")
        self.setButtonText(QWizard.WizardButton.CancelButton, "Cancelar")
        self.resize(560, 440)

        # 1. Identificação
        p1 = QWizardPage()
        p1.setTitle("Identificação")
        p1.setSubTitle("Nome da obra, cliente e autores. Pode completar depois.")
        f1 = QFormLayout(p1)
        self.obra = QLineEdit()
        self.obra.setObjectName("obra")
        self.cliente = QLineEdit()
        self.autores = QLineEdit()
        self.autores.setPlaceholderText("Separe com ; (ex.: Eng. Rodrigo; Eng. Fulano)")
        self.edificio = QLineEdit("Edifício")
        f1.addRow("Obra", self.obra)
        f1.addRow("Cliente", self.cliente)
        f1.addRow("Autores", self.autores)
        f1.addRow("Primeiro edifício", self.edificio)
        self.addPage(p1)

        # 2. Local
        p2 = QWizardPage()
        p2.setTitle("Local")
        f2 = QFormLayout(p2)
        self.cidade = QLineEdit()
        self.uf = QComboBox()                       # pedido de 21/11/2026: o estado numa lista suspensa
        self.uf.addItem("—", "")
        for sigla, nome_uf in UFS:
            self.uf.addItem(f"{sigla} — {nome_uf}", sigla)
        self.endereco = QLineEdit()
        f2.addRow("Cidade", self.cidade)
        f2.addRow("Estado", self.uf)
        f2.addRow("Endereço", self.endereco)
        self.addPage(p2)

        # 3. Unidades e referencial
        p3 = QWizardPage()
        p3.setTitle("Unidades, norma e referencial")
        p3.setSubTitle("Norte, origem local e cota de referência ligam o modelo à implantação.")
        f3 = QFormLayout(p3)
        self.perfil = QComboBox()
        for rotulo, dado in OPCOES_PERFIL:
            self.perfil.addItem(rotulo, dado)
        self.perfil.setCurrentIndex(max(self.perfil.findData(perfil_padrao), 0))
        self.norma = QComboBox()
        self.norma.addItems(PERFIS_NORMA)
        self.norte = CampoNumerico("angulo", 0.0, minimo=-6.2832, maximo=6.2832, casas=1)
        self.origem_x = CampoNumerico("comprimento", 0.0, casas=3)
        self.origem_y = CampoNumerico("comprimento", 0.0, casas=3)
        self.cota = CampoNumerico("comprimento", 0.0, casas=3)
        self.referencial = QLineEdit()
        self.referencial.setPlaceholderText("ex.: RN da prefeitura, levantamento topográfico")
        f3.addRow("Unidades de apresentação", self.perfil)
        f3.addRow("Norma de concreto", self.norma)
        f3.addRow("Norte (a partir de Y, horário)", self.norte)
        f3.addRow("Origem X", self.origem_x)
        f3.addRow("Origem Y", self.origem_y)
        f3.addRow("Cota do nível 0,00", self.cota)
        f3.addRow("Referencial altimétrico", self.referencial)
        self.addPage(p3)

        # 4. Resumo com pendências
        self.p4 = QWizardPage()
        self.p4.setTitle("Resumo")
        c4 = QVBoxLayout(self.p4)
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        self.pendencias = QListWidget()
        c4.addWidget(self.resumo)
        c4.addWidget(self.pendencias, 1)
        self.addPage(self.p4)
        self.currentIdChanged.connect(self._ao_mudar_pagina)

    def _numero(self, campo: CampoNumerico) -> float:
        valor = campo.valor()
        return valor if isinstance(valor, float) else 0.0

    def projeto(self) -> Projeto:
        projeto = Projeto(
            obra=Obra(nome=self.obra.text().strip(), cliente=self.cliente.text().strip(),
                      cidade=self.cidade.text().strip(), uf=self.uf.currentData() or "",
                      endereco=self.endereco.text().strip(), autores=texto_para_lista(self.autores.text())),
            perfil_unidades=self.perfil.currentData(), norma=self.norma.currentText(),
            norte=self._numero(self.norte), origem_x=self._numero(self.origem_x),
            origem_y=self._numero(self.origem_y), cota_referencia=self._numero(self.cota),
            referencial_altimetrico=self.referencial.text().strip(),
        )
        if self.edificio.text().strip():
            adicionar_edificio(projeto, edificio_padrao(projeto, self.edificio.text().strip()), date.today().strftime("%d/%m/%Y"))
        return projeto

    def _ao_mudar_pagina(self, _id: int) -> None:
        if self.currentPage() is not self.p4:
            return
        projeto = self.projeto()
        problemas = validar(projeto)
        erros = [p for p in problemas if p.severidade == ERRO]
        self.resumo.setText(
            f"<b>{projeto.obra.nome or '(obra sem nome)'}</b><br>"
            + ("O projeto será criado <b>incompleto</b>. Você pode salvar e completar depois:" if erros
               else "Tudo certo para criar o projeto."))
        self.pendencias.clear()
        for p in problemas:
            item = QListWidgetItem(icone("erro" if p.severidade == ERRO else "aviso"), sem_codigos(p.mensagem))
            self.pendencias.addItem(item)
