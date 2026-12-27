"""Janela de inserção por elemento (MOD-17, J.2g, pedido do Eng. Rodrigo, 09/11/2026).

Ao iniciar o comando Pilar, Viga ou Laje abre esta janela com a geometria e as configurações básicas do
elemento: seção (do catálogo ou só b × h, sem cadastrar antes), ângulo e inserção do pilar; DFS, referência, carga
e captura da viga; h e carga da laje. Os campos são os da barra de opções (`estructo_ui.barra_opcoes`), com os
mesmos valores lembrados por tipo; OK passa os valores para a barra e o lançamento segue na planta. Cancelar
encerra o comando. Nenhum valor padrão aqui é critério de norma.
"""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QVBoxLayout

from estructo_ui.barra_opcoes import BarraOpcoes, OpcaoNumerica, ligar_familia
from estructo_ui.entrada import CampoEscolha, CampoNumerico


class JanelaInsercao(QDialog):
    def __init__(self, barra: BarraOpcoes, rotulo: str, perfil: str, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaInsercao")
        self.setWindowTitle(f"Inserir {rotulo.lower()}")
        self.barra = barra
        self.campos: dict[str, CampoNumerico | CampoEscolha] = {}
        coluna = QVBoxLayout(self)
        aviso = QLabel("Dados do próximo elemento. F2 e F4 seguem valendo na planta." if barra.de_aco else
                       "Dados do próximo elemento. A seção usada entra sozinha no catálogo de Seções do projeto, "
                       "sem duplicar. F2 e F4 seguem valendo na planta.")
        aviso.setWordWrap(True)
        coluna.addWidget(aviso)
        self.aviso = aviso
        form = QFormLayout()
        from estructo.unidades import unidade_de_apresentacao
        for opcao in barra.opcoes:
            origem = barra.campos[opcao.chave]
            if isinstance(opcao, OpcaoNumerica):
                campo = CampoNumerico(opcao.grandeza, origem.valor(), unidade=unidade_de_apresentacao(opcao.grandeza, perfil),
                                      minimo=opcao.minimo, minimo_inclusivo=opcao.minimo_inclusivo)
            else:
                campo = CampoEscolha([(origem.itemText(i), origem.itemData(i)) for i in range(origem.count())],
                                     origem.valor())
            campo.setObjectName(f"insercao_{opcao.chave}")
            self.campos[opcao.chave] = campo
            form.addRow(opcao.rotulo, campo)
        coluna.addLayout(form)
        if "secao" in self.campos and "b" in self.campos:
            self.campos["secao"].escolhaAlterada.connect(self._secao_escolhida)
        if "familia" in self.campos:
            ligar_familia(self.campos)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.aceitar)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)

    def invalidos(self) -> list[str]:
        """Rótulos dos campos numéricos vazios ou fora do limite (a seção do catálogo é opcional)."""
        rotulos = {o.chave: o.rotulo for o in self.barra.opcoes}
        return [rotulos[c] for c, campo in self.campos.items()
                if isinstance(campo, CampoNumerico) and (not campo.valido() or campo.valor() is None)]

    def aceitar(self) -> None:
        """OK só com os campos válidos (revisor m5): o primeiro inválido recebe o foco e o aviso fica na janela."""
        ruins = self.invalidos()
        if ruins:
            self.aviso.setText(f"Corrija antes de continuar: {', '.join(ruins)}")
            return
        self.accept()

    def _secao_escolhida(self, ident) -> None:
        dims = self.barra._dimensoes.get(ident)
        if dims is not None:
            self.campos["b"].definir_valor(dims[0])
            self.campos["h"].definir_valor(dims[1])

    def aplicar_na_barra(self) -> None:
        """Valores da janela para a barra de opções (b e h primeiro: a seção do catálogo se ajusta a eles)."""
        for chave, campo in self.campos.items():
            if chave == "secao":
                continue
            destino = self.barra.campos[chave]
            destino.blockSignals(True)
            if chave == "perfil":
                destino.trocar_opcoes(campo._opcoes, campo.valor())
            destino.definir_valor(campo.valor())
            destino.blockSignals(False)
        if "secao" in self.campos and "b" in self.barra.campos:
            self.barra._dimensao_digitada()
        self.barra.guardar()
