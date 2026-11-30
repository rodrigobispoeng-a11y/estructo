"""Etapas construtivas do muro (P.6c7b, D-193 item 5): tabela com uma linha por etapa.

Abre pelo botão "Etapas…" do grupo Etapas construtivas do painel do muro. Célula vazia = herda da etapa anterior (a
primeira, do muro: altura útil do fuste, sobrecarga e NA do empuxo efetivo, situação Permanente); o valor herdado
aparece em cinza na célula vazia. "Travado pela laje" Não = a laje ainda não trava o topo nesta etapa e a Análise
calcula o muro em balanço. A janela só monta a lista: quem aplica é o painel, pelo comando de domínio `alterar` (uma
ação só no Ctrl+Z). Nenhum cálculo aqui.
"""
from __future__ import annotations

import copy
from dataclasses import replace

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget, QVBoxLayout, QWidget,
)

from estructo import unidades as u
from estructo.modelo import muros as mu
from estructo_ui.entrada import BarraAplicarCancelar, CampoEscolha, CampoNumerico
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Nome", "Travado pela laje", "Altura do aterro", "Sobrecarga q", "Nível d'água (cota)", "Situação")
DA_ANTERIOR = ""        # a opção "(da anterior)" da situação: None no domínio
OPCOES_SITUACAO = (("(da anterior)", DA_ANTERIOR),) + tuple((s, s) for s in mu.SITUACOES_ETAPA)
NOTA = ("Uma linha por etapa, na ordem da obra. Célula vazia herda da etapa anterior; a primeira herda do muro (aterro "
        "até o topo do fuste, sobrecarga e nível d'água do empuxo, situação Permanente). Em cinza, o valor herdado. "
        "Situação entre parênteses: herdada. Desmarque <b>Travado pela laje</b> na etapa em que a laje ainda não trava o topo (cortina em balanço antes "
        "da laje): a Análise calcula essa etapa com o muro em balanço e usa a envoltória. Sem etapas, vale uma etapa "
        "única, travada.")


class JanelaEtapasMuro(QDialog):
    """`etapas()` devolve a lista editada (nova; o muro não muda aqui)."""

    def __init__(self, muro: mu.Muro, edificio=None, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEtapasMuro")
        self.setWindowTitle(f"Etapas construtivas — {muro.nome}")
        self.resize(900, 380)
        self.muro, self.edificio = muro, edificio
        self._inicial = copy.deepcopy(list(muro.etapas))
        self.linhas: list[dict[str, QWidget]] = []
        coluna = QVBoxLayout(self)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaEtapasMuro")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setDefaultSectionSize(34)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar etapa")
        self.botao_adicionar.setObjectName("adicionarEtapa")
        self.botao_remover = QPushButton("Remover etapa")
        self.botao_remover.setObjectName("removerEtapa")
        self.botao_adicionar.clicked.connect(lambda *_: self.adicionar())
        self.botao_remover.clicked.connect(lambda *_: self.remover())
        botoes.addWidget(self.botao_adicionar)
        botoes.addWidget(self.botao_remover)
        botoes.addStretch(1)
        coluna.addLayout(botoes)
        nota = QLabel(NOTA)
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.erros = QLabel()
        self.erros.setObjectName("errosEtapasMuro")
        pintar(self.erros, lambda: f"color:{CORES.vermelho};")
        self.erros.setWordWrap(True)
        coluna.addWidget(self.erros)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        for e in self._inicial:
            self._nova_linha(e)
        self._atualizar()

    # --- API ---------------------------------------------------------------------------
    def adicionar(self) -> None:
        nomes = {c["nome"].text().strip() for c in self.linhas}
        n = len(self.linhas) + 1
        while f"Etapa {n}" in nomes:
            n += 1
        self._nova_linha(mu.EtapaMuro(f"Etapa {n}"))
        self._atualizar()

    def remover(self, linha: int | None = None) -> None:
        if linha is None:
            linha = self.tabela.currentRow() if self.tabela.currentRow() >= 0 else len(self.linhas) - 1
        if 0 <= linha < len(self.linhas):
            self.tabela.removeRow(linha)
            del self.linhas[linha]
            self._atualizar()

    def etapas(self) -> list[mu.EtapaMuro]:
        saida = []
        for c in self.linhas:
            situacao = c["situacao"].valor()
            saida.append(mu.EtapaMuro(
                c["nome"].text().strip(), c["travado_pela_laje"].isChecked(),
                **{k: c[k].valor() for k in ("altura_aterro", "sobrecarga", "nivel_agua")},
                situacao=situacao if situacao in mu.SITUACOES_ETAPA else None))
        return saida

    def alterado(self) -> bool:
        return self.etapas() != self._inicial

    # --- interno -----------------------------------------------------------------------
    def _nova_linha(self, e: mu.EtapaMuro) -> None:
        util = mu.altura_util_fuste(self.muro)
        linha = self.tabela.rowCount()
        self.tabela.insertRow(linha)
        campos: dict[str, QWidget] = {
            "nome": QLineEdit(e.nome),
            "travado_pela_laje": QCheckBox("Sim"),
            "altura_aterro": CampoNumerico("comprimento", e.altura_aterro, minimo=0.0, maximo=util, casas=3,
                                           obrigatorio=False),
            "sobrecarga": CampoNumerico("pressao", e.sobrecarga, minimo=0.0, obrigatorio=False),
            "nivel_agua": CampoNumerico("comprimento", e.nivel_agua, casas=3, obrigatorio=False),
            "situacao": CampoEscolha(OPCOES_SITUACAO, e.situacao if e.situacao is not None else DA_ANTERIOR),
        }
        caixa = campos["travado_pela_laje"]
        caixa.toggled.connect(lambda marcado, c=caixa: c.setText("Sim" if marcado else "Não (balanço)"))
        caixa.setChecked(bool(e.travado_pela_laje))
        caixa.setText("Sim" if caixa.isChecked() else "Não (balanço)")
        campos["travado_pela_laje"].setToolTip("Desmarcado: a laje ainda não trava o topo; muro em balanço nesta etapa")
        campos["nome"].textChanged.connect(lambda *_: self._atualizar())
        campos["travado_pela_laje"].toggled.connect(lambda *_: self._atualizar())
        for k in ("altura_aterro", "sobrecarga", "nivel_agua"):
            campos[k].valorAlterado.connect(lambda *_: self._atualizar())
            campos[k].validadeAlterada.connect(lambda *_: self._atualizar())
        campos["situacao"].escolhaAlterada.connect(lambda *_: self._atualizar())
        for col, chave in enumerate(("nome", "travado_pela_laje", "altura_aterro", "sobrecarga", "nivel_agua",
                                     "situacao")):
            campos[chave].setObjectName(f"{chave}_{linha}")
            self.tabela.setCellWidget(linha, col, campos[chave])
        self.linhas.append(campos)

    def _herdados(self) -> None:
        """O valor herdado em cinza na célula vazia (placeholder), da `etapas_efetivas` das etapas como estão."""
        etapas = self.etapas()
        if not etapas:
            return
        try:
            efetivas = mu.etapas_efetivas(self.edificio, replace(self.muro, etapas=etapas))
        except (TypeError, ValueError):
            return
        for c, ef in zip(self.linhas, efetivas):
            for k in ("altura_aterro", "sobrecarga", "nivel_agua"):
                campo = c[k]
                v = getattr(ef, k)
                texto = ("sem água" if k == "nivel_agua" else "") if v is None else u.formatar_numero(
                    u.de_interna(v, campo.grandeza, campo.unidade), u.casas_de_apresentacao(campo.grandeza, campo.casas))
                campo.editor.setPlaceholderText(texto)
            c["situacao"].setItemText(0, f"({ef.situacao})")     # entre parênteses: herdada

    def _atualizar(self) -> None:
        invalidos = [k for c in self.linhas for k in ("altura_aterro", "sobrecarga", "nivel_agua") if not c[k].valido()]
        erros = []
        if not invalidos:
            erros = [p.mensagem for p in mu.validar_etapas(replace(self.muro, etapas=self.etapas()), "muro")]
            self._herdados()
        self.erros.setText("\n".join(erros))
        alterado = self.alterado()
        ok = alterado and not erros and not invalidos
        self.barra.botao_aplicar.setEnabled(ok)
        self.barra.motivo.setText(f"Corrija {len(erros) + len(invalidos)} campo(s)" if erros or invalidos
                                  else ("" if alterado else "Nada alterado"))
        self.botao_remover.setEnabled(bool(self.linhas))
