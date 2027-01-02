"""Critérios da distribuição de pranchas (D.2O.3, pedido DOC-05 de 07/11/2026).

Janela própria, como a "Pranchas e RA" do Eberick (PEDIDOS-07-11-2026, seção 8): folha e selo, margens,
espaçamentos, caderno, ordenação, relação e resumo do aço, curvatura e protensão. Só grava os critérios do
projeto; a distribuição automática que os usa vem no G11A. OK grava numa alteração só (Ctrl+Z).
"""
from __future__ import annotations

import copy
from dataclasses import fields, replace

from PySide6.QtCore import QLocale
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QGridLayout, QGroupBox, QLabel, QLineEdit, QSpinBox,
    QVBoxLayout, QWidget,
)

from estructo.modelo import Projeto
from estructo.modelo.emissao import FORMATOS_FOLHA
from estructo.modelo.pranchas import (
    APRESENTACOES_RESUMO, FAIXAS, FORMATOS_DATA, LINHAS_ESTRIBOS_GABARITO, MODELOS_CARIMBO, ORDENACOES, TIPOS_RELACAO, CriteriosPranchas, validar_criterios_pranchas,
)
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

ROTULOS = {
    "formato": "Formato da prancha", "largura_selo": "Largura do selo", "altura_selo": "Altura do selo",
    "largura_campo_pecas": "Largura do campo \"Peças detalhadas\"",
    "margem_esquerda": "Margem esquerda", "margem_demais": "Demais margens",
    "espacamento_horizontal": "Horizontal", "espacamento_vertical": "Vertical",
    "afastamento_moldura": "Afastamento mínimo da moldura",
    "caderno": "Emitir em caderno (folha menor)", "formato_caderno": "Formato do caderno",
    "permitir_reducao_escala": "Permitir redução de escala", "ordenacao": "Ordenação dos detalhes",
    "tipo_relacao": "Tipo", "numero_inicial": "Número inicial", "indicar_comprimento_total":
    "Indicar o comprimento total", "relacao_por_elemento": "Relação por elemento",
    "relacao_por_prancha": "Relação por prancha", "apresentacao_resumo": "Apresentação",
    "acrescimo_peso": "Acréscimo no peso", "so_resumo": "Só o resumo (sem a relação)",
    "comprimento_unitario": "Comprimento unitário por bitola", "representar_curvatura":
    "Representar a curvatura das armaduras", "acrescimo_peso_protensao": "Acréscimo no peso do aço de protensão",
    "altura_texto_carimbo": "Altura do texto", "altura_titulo_carimbo": "Altura do título",
    "disciplina_codigo": "Disciplina no código", "modelo_codigo": "Modelo do código da folha",
    "agente_codigo": "Agente no código (AGE)", "obra_codigo": "Obra no código (vazio = sem sigla)",
    "formato_data": "Data no carimbo",
    "reservar_notas": "Reservar a coluna de notas (acima do carimbo)", "largura_notas": "Largura das notas",
    "reservar_corte": "Reservar o corte esquemático (à esquerda do carimbo)", "largura_corte": "Largura do corte",
    "altura_corte": "Altura do corte",
    "texto_minimo_corte": "Texto impresso do corte", "escala_corte": "Escala inicial do corte (1:N)", "nomes_no_andar_corte": "Nome do pavimento dentro do andar (corte)",
    "nota_corte": "Nota dos níveis (nível osso) ao lado do corte",
    "regularizacao_contrapiso": "Regularização de contrapiso", "regularizacao_lajes": "Regularização de lajes",
    "ampliacao_chamada": "Ampliação da chamada de detalhe (1:50 → 1:25 com 2)",
    "linha_regiao_chamada": "Linha do retângulo da região no desenho de origem", "reservar_detalhes_tipicos": "Reservar a faixa de detalhes típicos (no pé)",
    "altura_detalhes_tipicos": "Altura dos detalhes típicos",
    "tabela_aco_no_canto_armaduras": "Armaduras: tabela do aço no canto de cima à direita",
    "titulos_corte_sapatas": "Sapatas: títulos dos cortes (CORTE A-A, B-B)",
    "notas_dos_detalhes": "Notas de cada detalhe na folha", "camada_ferro": "Camada das barras",
    "cor_ferro": "Cor das barras", "cor_hachura_pilar": "Cor da hachura do pilar (DXF, ACI)",
    "cor_hachura_pilar_pdf": "Cor da hachura do pilar (PDF e tela)",
    "camadas_do_escritorio": "Camadas e cores do escritório (TEXTARM, FERRO...)",
    "camada_textos": "Camada dos contornos, cotas, textos, folha e carimbo", "cor_textos": "Cor dos textos",
    "camada_arranques": "Camada dos arranques", "cor_arranques": "Cor dos arranques",
    "camada_barras_cortadas": "Camada das barras cortadas", "cor_barras_cortadas": "Cor das barras cortadas",
    "camada_indicacao": "Camada das hachuras de lastro e terreno", "cor_indicacao": "Cor das indicações",
    "camada_hachura_pilar": "Camada da hachura do pilar", "camada_titulos": "Camada dos títulos",
    "cor_titulos": "Cor dos títulos",
    "modelo_carimbo": "Modelo do carimbo", "escritorio_nome": "Escritório (nome)",
    "escritorio_endereco": "Escritório (endereço)", "escritorio_contato": "Escritório (telefone e e-mail)",
    "desenhista": "Desenhista (sigla nas revisões; vazio = 3 letras do autor)", "observacoes_armacao": "Observações da armação",
    "observacoes_pilares": "Observações também na armação de pilares",
    "observacoes_vigas": "Observações também na armação de vigas",
    "camada_faixa": "Camada da faixa «PROJETO ESTRUTURAL»", "cor_faixa": "Cor da faixa (DXF)",
    "cor_faixa_pdf": "Cor da faixa (PDF e tela)",
    "nuvem_revisao": "Nuvem de revisão nos detalhes alterados", "camada_nuvem": "Camada da nuvem de revisão",
    "cor_nuvem": "Cor da nuvem de revisão", "pasta_por_emissao": "Cada emissão numa pasta própria",
    "reservar_corte_armaduras": "Armaduras: reservar o corte esquemático",
    "altura_detalhes_tipicos_armaduras": "Armaduras: altura dos detalhes típicos",
    "altura_notas_armaduras": "Armaduras: altura das notas acima do carimbo (0 = até o topo)",
    "distribuir_em_linhas": "Detalhes em linhas alinhadas pelo topo",
    "camada_estribos_gabarito": "Camada dos estribos dentro da viga",
    "cor_estribos_gabarito": "Cor dos estribos dentro da viga (DXF, ACI)",
    "cor_estribos_gabarito_pdf": "Cor dos estribos dentro da viga (PDF e tela)",
    "linha_estribos_gabarito": "Estilo de linha dos estribos dentro da viga",
    "camada_enchimentos": "Camada dos blocos de enchimento",
    "cor_enchimentos": "Cor dos blocos de enchimento (DXF, ACI)",
    "cor_enchimentos_pdf": "Cor dos blocos de enchimento (PDF e tela)",
    "cor_enchimentos_planta_pdf": "Cor do EPS na planta de fôrmas (PDF)",
    "cor_pilar_morre_planta_pdf": "Cor do pilar que morre na planta de fôrmas (PDF)",
    "menor_formato_vigas": "Folha nova de vigas no menor formato em que os detalhes cabem",
    "formato_minimo_vigas": "Menor formato das folhas de vigas",
    "menor_formato_lajes": "Folha nova de lajes no menor formato em que as plantas cabem",
    "formato_minimo_lajes": "Menor formato das folhas de lajes",
    "cor_corte_rebatido_planta_pdf": "Cor da seção dos cortes rebatidos na planta de fôrmas (PDF)",
    "cor_protendida_planta_pdf": "Cor do fundo da viga protendida na planta de fôrmas (PDF)",
    "cor_listras_protendida_planta_pdf": "Cor das listras da viga protendida na planta de fôrmas (PDF)",
    "transparencia_protendida_planta_pdf": "Transparência da hachura da viga protendida",
    "cor_desnivel_planta_pdf": "Cor da hachura de desnível na planta de fôrmas (PDF)",
    "transparencia_desnivel_planta_pdf": "Transparência da hachura de desnível",
    "cor_arquitetura_planta_pdf": "Cor da arquitetura ao fundo na planta de fôrmas (PDF)",
    "tarja_nao_liberado": "Tarja «Projeto não liberado» até a fase «Liberado para obra»",
    "camada_nao_liberado": "Camada da tarja «Projeto não liberado»",
    # EO.3 (07/12/2026): a planta de fôrmas no nível da entrega do escritório
    "titulo_planta_formas": "Título «PLANTA DE FÔRMAS DO PAVIMENTO…» no canto da planta",
    "formato_cresce_planta": "Planta que não cabe na escala: formato maior (até o A0 estendido) antes de escala menor",
    "cotas_internas_formas": "Cotas internas automáticas na planta que ainda não foi cotada",
    "tipicos_formas": "Detalhes típicos sugeridos ao lado da planta",
    "arquitetura_formas": "Arquitetura (referência externa) ao fundo da planta de fôrmas",
    "ambientes_formas": "Nome e área dos ambientes da arquitetura ao fundo",
    "camada_corte_secao": "Camada da seção cortada", "cor_corte_secao": "Cor da seção cortada (ACI)",
    "espessura_corte_secao": "Espessura impressa da seção cortada (mm)",
    "camada_corte_vista": "Camada do que está em vista", "cor_corte_vista": "Cor do que está em vista (ACI)",
    "espessura_corte_vista": "Espessura impressa do que está em vista (mm)",
}
OPCOES = {"modelo_carimbo": MODELOS_CARIMBO, "formato": FORMATOS_FOLHA, "formato_caderno": FORMATOS_FOLHA, "formato_minimo_vigas": ("A1", "A2", "A3", "A4"),
          "formato_minimo_lajes": ("A1", "A2", "A3", "A4"), "ordenacao": ORDENACOES,
          "tipo_relacao": TIPOS_RELACAO, "apresentacao_resumo": APRESENTACOES_RESUMO,
          "linha_estribos_gabarito": LINHAS_ESTRIBOS_GABARITO, "linha_regiao_chamada": LINHAS_ESTRIBOS_GABARITO,
          "formato_data": FORMATOS_DATA}
GRUPOS = (
    ("Folha e selo", ("formato", "largura_selo", "altura_selo", "largura_campo_pecas", "margem_esquerda", "margem_demais")),
    ("Espaçamento entre detalhes", ("espacamento_horizontal", "espacamento_vertical", "afastamento_moldura", "ordenacao",
                                    "distribuir_em_linhas")),
    ("Caderno", ("caderno", "formato_caderno", "permitir_reducao_escala")),
    ("Relação do aço", ("tipo_relacao", "numero_inicial", "indicar_comprimento_total", "relacao_por_elemento",
                        "relacao_por_prancha")),
    ("Resumo do aço", ("apresentacao_resumo", "acrescimo_peso", "so_resumo", "comprimento_unitario")),
    ("Representação e protensão", ("representar_curvatura", "acrescimo_peso_protensao")),
    ("Carimbo", ("modelo_carimbo", "formato_data", "escritorio_nome", "escritorio_endereco", "escritorio_contato", "desenhista",
                 "observacoes_armacao", "observacoes_pilares", "observacoes_vigas", "camada_faixa", "cor_faixa", "cor_faixa_pdf")),
    ("Planta de fôrmas", ("titulo_planta_formas", "cotas_internas_formas", "tipicos_formas", "arquitetura_formas",
                          "ambientes_formas",
                          "formato_cresce_planta")),
    ("Emissão", ("nuvem_revisao", "camada_nuvem", "cor_nuvem", "pasta_por_emissao", "tarja_nao_liberado",
                 "camada_nao_liberado")),
    ("Carimbo (provisório)", ("altura_texto_carimbo", "altura_titulo_carimbo", "disciplina_codigo", "modelo_codigo",
                                "agente_codigo", "obra_codigo")),
    ("Áreas reservadas da folha", ("reservar_notas", "largura_notas", "reservar_corte", "largura_corte",
                                   "altura_corte", "texto_minimo_corte", "escala_corte", "nomes_no_andar_corte", "nota_corte", "regularizacao_contrapiso",
                                   "regularizacao_lajes", "reservar_detalhes_tipicos", "altura_detalhes_tipicos",
                                   "tabela_aco_no_canto_armaduras", "titulos_corte_sapatas", "reservar_corte_armaduras",
                                   "altura_detalhes_tipicos_armaduras", "altura_notas_armaduras")),
    ("Chamada de detalhe", ("ampliacao_chamada", "linha_regiao_chamada")),
    ("Saída da folha (DXF e PDF)", ("notas_dos_detalhes", "camada_ferro", "cor_ferro", "cor_hachura_pilar",
                                      "cor_hachura_pilar_pdf")),
    ("Camadas do DXF (padrão do escritório)", ("camadas_do_escritorio", "camada_textos", "cor_textos",
                                               "camada_arranques", "cor_arranques", "camada_barras_cortadas",
                                               "cor_barras_cortadas", "camada_indicacao", "cor_indicacao",
                                               "camada_hachura_pilar", "camada_titulos", "cor_titulos")),
    ("Vigas e lajes: formato da folha", ("menor_formato_vigas", "formato_minimo_vigas", "menor_formato_lajes",
                                         "formato_minimo_lajes")),
    ("Vigas: estribos dentro da viga", ("camada_estribos_gabarito", "cor_estribos_gabarito",
                                        "cor_estribos_gabarito_pdf", "linha_estribos_gabarito")),
    ("Lajes treliçadas: blocos de enchimento", ("camada_enchimentos", "cor_enchimentos", "cor_enchimentos_pdf",
                                                  "cor_enchimentos_planta_pdf", "cor_arquitetura_planta_pdf",
                                                  "cor_pilar_morre_planta_pdf", "cor_corte_rebatido_planta_pdf")),
    ("Vigas protendidas: hachura na planta de fôrmas", ("cor_protendida_planta_pdf", "cor_listras_protendida_planta_pdf",
                                                         "transparencia_protendida_planta_pdf")),
    ("Desnível: hachura na planta de fôrmas", ("cor_desnivel_planta_pdf", "transparencia_desnivel_planta_pdf")),
    ("Cortes do edifício", ("camada_corte_secao", "cor_corte_secao", "espessura_corte_secao", "camada_corte_vista",
                            "cor_corte_vista", "espessura_corte_vista")),
)


class SubstituirCriteriosPranchas(QUndoCommand):
    def __init__(self, projeto: Projeto, criterios: CriteriosPranchas) -> None:
        super().__init__("Alterar critérios de pranchas")
        self.projeto = projeto
        self.antes, self.depois = copy.deepcopy(projeto.criterios_pranchas), copy.deepcopy(criterios)

    def _aplicar(self, criterios) -> None:
        self.projeto.criterios_pranchas = copy.deepcopy(criterios)
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class JanelaCriteriosPranchas(QDialog):
    def __init__(self, projeto: Projeto, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCriteriosPranchas")
        self.setWindowTitle("Critérios de distribuição de pranchas")
        self._original = copy.deepcopy(projeto.criterios_pranchas)
        self.campos: dict[str, QWidget] = {}
        coluna = QVBoxLayout(self)
        aviso = QLabel("Selo 180 × 120 mm pelo padrão provisório do escritório; margens e espaçamentos ainda são valores iniciais do Estructo.")
        aviso.setWordWrap(True)
        pintar(aviso, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(aviso)
        grade = QGridLayout()
        tipos = {f.name: f.type for f in fields(CriteriosPranchas)}
        for k, (titulo, chaves) in enumerate(GRUPOS):
            caixa = QGroupBox(titulo)
            form = QFormLayout(caixa)
            for chave in chaves:
                campo = self._criar_campo(chave, tipos[chave], getattr(self._original, chave))
                self.campos[chave] = campo
                if isinstance(campo, QCheckBox):
                    form.addRow(campo)
                else:
                    form.addRow(ROTULOS[chave], campo)
            grade.addWidget(caixa, k // 2, k % 2)
        coluna.addLayout(grade)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self.campos["caderno"].toggled.connect(lambda *_: self._atualizar())
        for chave in ("reservar_notas", "reservar_corte", "reservar_detalhes_tipicos"):
            self.campos[chave].toggled.connect(lambda *_: self._atualizar())
        self._atualizar()

    def _criar_campo(self, chave: str, tipo: str, valor) -> QWidget:
        if chave in OPCOES:
            campo = QComboBox()
            campo.addItems(OPCOES[chave])
            campo.setCurrentText(valor)
            campo.currentIndexChanged.connect(lambda *_: self._atualizar())
        elif tipo == "bool":
            campo = QCheckBox(ROTULOS[chave])
            campo.setChecked(valor)
            campo.toggled.connect(lambda *_: self._atualizar())
        elif tipo == "str":
            campo = QLineEdit(valor)
            if chave == "modelo_codigo":
                campo.setToolTip("Campos: {disciplina}, {fase} (EP, PB, PE, LO), {pavimento} (sigla), {numero}, {total} e "
                                 "{formato}; "
                                 "{numero:02d} escreve o número com dois dígitos.")
            campo.textChanged.connect(lambda *_: self._atualizar())
        elif tipo == "int":
            campo = QSpinBox()
            if chave.startswith("cor_"):                 # cor do CAD (ACI 1 a 255)
                campo.setRange(1, 255)
                campo.setPrefix("ACI ")
            elif chave == "escala_corte":                # 04/12/2026: escala 1:N
                campo.setRange(10, 5000)
                campo.setPrefix("1:")
            elif chave.startswith("transparencia_"):
                campo.setRange(0, 100)
                campo.setSuffix(" %")
            else:
                campo.setRange(1, 999)
                campo.setPrefix("N")
            campo.setValue(valor)
            campo.valueChanged.connect(lambda *_: self._atualizar())
        else:
            campo = QDoubleSpinBox()
            minimo, maximo = FAIXAS[chave]
            campo.setRange(minimo, maximo)
            campo.setDecimals(3 if chave.startswith("espessura") else 1)   # penas: 0,381 e 0,212 mm (EO.2)
            campo.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))   # vírgula decimal
            campo.setSuffix(" %" if chave.startswith("acrescimo") else " cm" if chave.startswith("regularizacao_") else
                            " ×" if chave == "ampliacao_chamada" else " mm")
            campo.setSingleStep(0.5 if "carimbo" in chave else 0.01 if chave.startswith("espessura") else 1.0)
            campo.setValue(valor)
            campo.valueChanged.connect(lambda *_: self._atualizar())
        campo.setObjectName(f"campo_{chave}")
        return campo

    def criterios(self) -> CriteriosPranchas:
        valores = {}
        for chave, campo in self.campos.items():
            if isinstance(campo, QComboBox):
                valores[chave] = campo.currentText()
            elif isinstance(campo, QCheckBox):
                valores[chave] = campo.isChecked()
            elif isinstance(campo, QSpinBox):
                valores[chave] = campo.value()
            elif isinstance(campo, QLineEdit):
                valores[chave] = campo.text()
            else:
                valores[chave] = round(campo.value(), campo.decimals())
        return replace(self._original, **valores)     # os campos de outras janelas (nomenclatura) ficam

    def alterado(self) -> bool:
        return self.criterios() != self._original

    def _atualizar(self) -> None:
        caderno = self.campos["caderno"].isChecked()
        for chave in ("formato_caderno", "permitir_reducao_escala"):
            self.campos[chave].setEnabled(caderno)
        for chave, medidas in (("reservar_notas", ("largura_notas",)), ("reservar_corte", ("largura_corte", "altura_corte")),
                               ("reservar_detalhes_tipicos", ("altura_detalhes_tipicos",))):
            for medida in medidas:
                self.campos[medida].setEnabled(self.campos[chave].isChecked())
        erros = validar_criterios_pranchas(self.criterios())
        alterado = self.alterado()
        self.barra.botao_aplicar.setEnabled(alterado and not erros)
        self.barra.motivo.setText(erros[0][1].capitalize() if erros else "" if alterado else "Nada alterado")
