"""Projeto (ENT-01): descrição para o inspector e assistente "Novo projeto" curto (C.2)."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWizard,
    QWizardPage,
)

from estructo.modelo import ERRO, PERFIS_NORMA, Obra, Projeto, novo_edificio, validar
from estructo.propriedades import ESCOLHA, NUMERO, TEXTO, DescricaoObjeto, Propriedade
from estructo.unidades import PERFIS, unidade_de_apresentacao
from estructo_ui.adaptador import Atributos, lista_para_texto, texto_para_lista
from estructo_ui.entrada import CampoNumerico
from estructo_ui.janela_principal_util import faixa_aviso, situacao_dos_dados
from estructo_ui.tema.qt import icone

TEXTO_COTAS_ABSOLUTAS = "As cotas são absolutas (nível osso, N.O) e definidas na janela Dados do edifício."

OPCOES_PERFIL = tuple((f"{nome} (força em {unidade_de_apresentacao('forca', nome)})", nome) for nome in PERFIS)

DESCRICAO_PROJETO = DescricaoObjeto("Projeto", "edificio", (
    Propriedade("obra", "Obra", "Identificação", TEXTO),
    Propriedade("cliente", "Cliente", "Identificação", TEXTO, obrigatorio=False),
    Propriedade("autores", "Autores (separar com ;)", "Identificação", TEXTO, obrigatorio=False),
    Propriedade("cidade", "Cidade", "Local", TEXTO, obrigatorio=False),
    Propriedade("uf", "UF", "Local", TEXTO, obrigatorio=False),
    Propriedade("endereco", "Endereço", "Local", TEXTO, obrigatorio=False),
    Propriedade("perfil_unidades", "Unidades de apresentação", "Unidades e norma", ESCOLHA, opcoes=OPCOES_PERFIL),
    Propriedade("norma", "Norma de concreto", "Unidades e norma", ESCOLHA,
                opcoes=tuple((n, n) for n in PERFIS_NORMA)),
    Propriedade("norte", "Norte (a partir de Y, horário)", "Referencial", NUMERO, grandeza="angulo",
                minimo=-6.2832, maximo=6.2832, casas=1),
    Propriedade("origem_x", "Origem X (na obra)", "Referencial", NUMERO, grandeza="comprimento", casas=3),
    Propriedade("origem_y", "Origem Y (na obra)", "Referencial", NUMERO, grandeza="comprimento", casas=3),
    Propriedade("referencial_altimetrico", "Referencial altimétrico", "Referencial", TEXTO, obrigatorio=False),
))

MAPA_PROJETO = {
    "obra": "obra.nome", "cliente": "obra.cliente", "autores": "obra.autores", "cidade": "obra.cidade",
    "uf": "obra.uf", "endereco": "obra.endereco", "perfil_unidades": "perfil_unidades", "norma": "norma",
    "norte": "norte", "origem_x": "origem_x", "origem_y": "origem_y",
    "referencial_altimetrico": "referencial_altimetrico",
}


def atributos_do_projeto(projeto: Projeto) -> Atributos:
    return Atributos(projeto, MAPA_PROJETO, {"autores": (lista_para_texto, texto_para_lista)})


class AssistenteNovoProjeto(QWizard):
    """Três páginas curtas. Tudo pode ficar em branco: o projeto nasce incompleto e avisa."""

    def __init__(self, pai=None, perfil_padrao: str | None = None) -> None:
        """`perfil_padrao`: perfil de unidades sugerido (preferência do usuário, D.1); o escolhido aqui
        fica gravado no projeto."""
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
        self.uf = QLineEdit()
        self.uf.setMaxLength(2)
        self.endereco = QLineEdit()
        f2.addRow("Cidade", self.cidade)
        f2.addRow("UF", self.uf)
        f2.addRow("Endereço", self.endereco)
        self.addPage(p2)

        # 3. Unidades e referencial
        p3 = QWizardPage()
        p3.setTitle("Unidades, norma e referencial")
        p3.setSubTitle("Norte e origem local ligam o modelo à implantação.")
        f3 = QFormLayout(p3)
        self.perfil = QComboBox()
        for rotulo, dado in OPCOES_PERFIL:
            self.perfil.addItem(rotulo, dado)
        if perfil_padrao is not None and self.perfil.findData(perfil_padrao) >= 0:
            self.perfil.setCurrentIndex(self.perfil.findData(perfil_padrao))
        self.norma = QComboBox()
        self.norma.addItems(PERFIS_NORMA)
        self.norte = CampoNumerico("angulo", 0.0, minimo=-6.2832, maximo=6.2832, casas=1)
        self.origem_x = CampoNumerico("comprimento", 0.0, casas=3)
        self.origem_y = CampoNumerico("comprimento", 0.0, casas=3)
        self.referencial = QLineEdit()
        self.referencial.setPlaceholderText("ex.: RN da prefeitura, levantamento topográfico")
        f3.addRow("Unidades de apresentação", self.perfil)
        f3.addRow("Norma de concreto", self.norma)
        f3.addRow("Norte (a partir de Y, horário)", self.norte)
        f3.addRow("Origem X", self.origem_x)
        f3.addRow("Origem Y", self.origem_y)
        # Sem "cota de referência" do projeto (decisão do Eng. Rodrigo, 05/11/2026, D-08, C.9.6): o Z global
        # é a cota absoluta N.O de cada pavimento, definida no editor do edifício.
        self.aviso_cotas = faixa_aviso(TEXTO_COTAS_ABSOLUTAS, "info", "info")
        self.aviso_cotas.setObjectName("aviso_cotas")
        for rotulo in self.aviso_cotas.findChildren(QLabel):
            rotulo.setWordWrap(True)
        f3.addRow(self.aviso_cotas)
        f3.addRow("Referencial altimétrico", self.referencial)
        self.addPage(p3)

        # 4. Resumo com pendências
        self.p4 = QWizardPage()
        self.p4.setTitle("Resumo")
        c4 = QVBoxLayout(self.p4)
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        # D.3 (C2): situação dos dados com ícone + texto, a mesma da barra de estado da janela principal
        linha_situacao = QHBoxLayout()
        self.simbolo_situacao = QLabel()
        self.simbolo_situacao.setObjectName("simboloSituacaoResumo")
        self.situacao = QLabel()
        self.situacao.setObjectName("situacaoResumo")
        self.situacao.setWordWrap(True)
        linha_situacao.addWidget(self.simbolo_situacao)
        linha_situacao.addWidget(self.situacao, 1)
        self.pendencias = QListWidget()
        c4.addWidget(self.resumo)
        c4.addLayout(linha_situacao)
        c4.addWidget(self.pendencias, 1)
        self.addPage(self.p4)
        self.currentIdChanged.connect(self._ao_mudar_pagina)

    def _numero(self, campo: CampoNumerico) -> float:
        valor = campo.valor()
        return valor if isinstance(valor, float) else 0.0

    def projeto(self) -> Projeto:
        projeto = Projeto(
            obra=Obra(nome=self.obra.text().strip(), cliente=self.cliente.text().strip(),
                      cidade=self.cidade.text().strip(), uf=self.uf.text().strip().upper(),
                      endereco=self.endereco.text().strip(), autores=texto_para_lista(self.autores.text())),
            perfil_unidades=self.perfil.currentData(), norma=self.norma.currentText(),
            norte=self._numero(self.norte), origem_x=self._numero(self.origem_x),
            origem_y=self._numero(self.origem_y),
            referencial_altimetrico=self.referencial.text().strip(),
        )
        if self.edificio.text().strip():
            # edifício novo começa com a Fundação, pé-direito 0,00 m (Eng. Rodrigo, 05/11/2026, C.9.3)
            projeto.edificios.append(novo_edificio(self.edificio.text().strip()))
        return projeto

    def _ao_mudar_pagina(self, _id: int) -> None:
        if self.currentPage() is not self.p4:
            return
        projeto = self.projeto()
        problemas = validar(projeto)
        erros = [p for p in problemas if p.severidade == ERRO]
        avisos = len(problemas) - len(erros)
        if erros:
            texto = "O projeto será criado <b>incompleto</b>. Você pode salvar e completar depois:"
        elif avisos:
            # D.3 (C2): antes dizia "Tudo certo" mesmo com avisos na lista abaixo
            texto = "O projeto pode ser criado; confira os avisos abaixo:"
        else:
            texto = "Tudo certo para criar o projeto."
        self.resumo.setText(f"<b>{projeto.obra.nome or '(obra sem nome)'}</b><br>{texto}")
        nome_icone, situacao = situacao_dos_dados(problemas)
        self.simbolo_situacao.setPixmap(icone(nome_icone).pixmap(16, 16))
        self.situacao.setText(situacao.replace(" em Ocorrências", ""))
        self.pendencias.clear()
        for p in problemas:
            item = QListWidgetItem(icone("erro" if p.severidade == ERRO else "aviso"), p.mensagem)
            self.pendencias.addItem(item)
