"""Camadas do aterro do muro (P.6c8c2): tabela com uma linha por camada, de cima para baixo.

Abre pelo botão "Camadas…" do grupo "Aterro, frente e drenagem" do painel do muro. As camadas vão da superfície do
aterro da obra pronta (a última etapa) para baixo e somam a altura desse aterro; a última desce até o fundo da base no
cálculo. γsat vazio = o critério `muros_gama_sat`. Sem camadas, o aterro é homogêneo (o empuxo efetivo do muro). A
janela só monta a lista: quem aplica é o painel, pelo comando de domínio `alterar` (uma ação só no Ctrl+Z). Nenhum
cálculo aqui.
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace

from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget, QVBoxLayout, QWidget,
)

from estructo import unidades as u
from estructo.modelo import muros as mu
from estructo_ui.entrada import BarraAplicarCancelar, CampoNumerico
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Nome", "Espessura", "γ", "γsat", "φ'", "c'")
CAMPOS = ("espessura", "gama", "gama_sat", "phi", "coesao")
NOTA = ("Uma linha por camada, de cima para baixo, a partir da superfície do aterro da obra pronta (a última etapa). "
        "A soma das espessuras é a altura desse aterro; numa etapa com menos aterro, sai o topo. No cálculo, a última "
        "camada desce até o fundo da base. γsat vazio = o critério do escritório. Sem camadas, o aterro é homogêneo, "
        "com o solo do grupo Solo e empuxo.")


class JanelaCamadasMuro(QDialog):
    """`camadas()` devolve a lista editada (nova; o muro não muda aqui)."""

    def __init__(self, muro: mu.Muro, edificio=None, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCamadasMuro")
        self.setWindowTitle(f"Camadas do aterro — {muro.nome}")
        self.resize(820, 360)
        self.muro, self.edificio = muro, edificio
        self._inicial = copy.deepcopy(list(muro.camadas))
        self.linhas: list[dict[str, QWidget]] = []
        coluna = QVBoxLayout(self)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaCamadasMuro")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setDefaultSectionSize(34)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar camada")
        self.botao_adicionar.setObjectName("adicionarCamada")
        self.botao_remover = QPushButton("Remover camada")
        self.botao_remover.setObjectName("removerCamada")
        self.botao_adicionar.clicked.connect(lambda *_: self.adicionar())
        self.botao_remover.clicked.connect(lambda *_: self.remover())
        botoes.addWidget(self.botao_adicionar)
        botoes.addWidget(self.botao_remover)
        botoes.addStretch(1)
        self.soma = QLabel()
        self.soma.setObjectName("somaCamadasMuro")
        botoes.addWidget(self.soma)
        coluna.addLayout(botoes)
        nota = QLabel(NOTA)
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.erros = QLabel()
        self.erros.setObjectName("errosCamadasMuro")
        pintar(self.erros, lambda: f"color:{CORES.vermelho};")
        self.erros.setWordWrap(True)
        coluna.addWidget(self.erros)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        for c in self._inicial:
            self._nova_linha(c)
        self._atualizar()

    # --- API ---------------------------------------------------------------------------
    def adicionar(self) -> None:
        """Camada nova com o solo efetivo do muro e espessura 1 m."""
        ef = mu.empuxo_efetivo(self.edificio, self.muro)
        self._nova_linha(mu.CamadaAterro(1.0, float(ef.gama), float(ef.phi), float(ef.coesao)))
        self._atualizar()

    def remover(self, linha: int | None = None) -> None:
        if linha is None:
            linha = self.tabela.currentRow() if self.tabela.currentRow() >= 0 else len(self.linhas) - 1
        if 0 <= linha < len(self.linhas):
            self.tabela.removeRow(linha)
            del self.linhas[linha]
            self._atualizar()

    def camadas(self) -> list[mu.CamadaAterro]:
        return [mu.CamadaAterro(**{k: c[k].valor() for k in CAMPOS}, nome=c["nome"].text().strip())
                for c in self.linhas]

    def alterado(self) -> bool:
        return self.camadas() != self._inicial

    # --- interno -----------------------------------------------------------------------
    def _nova_linha(self, c: mu.CamadaAterro) -> None:
        linha = self.tabela.rowCount()
        self.tabela.insertRow(linha)
        campos: dict[str, QWidget] = {
            "nome": QLineEdit(c.nome),
            "espessura": CampoNumerico("comprimento", c.espessura, minimo=0.0, minimo_inclusivo=False, casas=3),
            "gama": CampoNumerico("peso_especifico", c.gama, minimo=0.0, minimo_inclusivo=False),
            "gama_sat": CampoNumerico("peso_especifico", c.gama_sat, minimo=0.0, minimo_inclusivo=False,
                                      obrigatorio=False),
            "phi": CampoNumerico("angulo", c.phi, minimo=0.0, maximo=math.radians(49.9), casas=1),
            "coesao": CampoNumerico("pressao", c.coesao, minimo=0.0),
        }
        campos["gama_sat"].editor.setPlaceholderText("critério")
        campos["nome"].textChanged.connect(lambda *_: self._atualizar())
        for k in CAMPOS:
            campos[k].valorAlterado.connect(lambda *_: self._atualizar())
            campos[k].validadeAlterada.connect(lambda *_: self._atualizar())
        for col, chave in enumerate(("nome",) + CAMPOS):
            campos[chave].setObjectName(f"{chave}_{linha}")
            self.tabela.setCellWidget(linha, col, campos[chave])
        self.linhas.append(campos)

    def _atualizar(self) -> None:
        invalidos = [k for c in self.linhas for k in CAMPOS if not c[k].valido()]
        erros = []
        if not invalidos:
            camadas = self.camadas()
            erros = [p.mensagem for p in mu.validar_camadas(replace(self.muro, camadas=camadas), "muro")]
            soma = sum(c.espessura for c in camadas)
            try:
                final = mu.etapas_efetivas(self.edificio, self.muro)[-1].altura_aterro
                util = mu.altura_util_fuste(self.muro)
                final = min(max(0.0, float(final or 0.0)), util) if util is not None else final   # a conta do cálculo
            except (TypeError, ValueError, IndexError):
                final = None
            texto = f"Soma: {u.formatar_numero(soma, 3)} m"
            if final is not None and camadas:
                texto += f" (aterro da obra pronta: {u.formatar_numero(final, 3)} m)"
                if abs(soma - final) > 1e-3:
                    erros.append("A soma das espessuras deve ser a altura do aterro da obra pronta.")
            self.soma.setText(texto)
        self.erros.setText("\n".join(erros))
        alterado = self.alterado()
        ok = alterado and not erros and not invalidos
        self.barra.botao_aplicar.setEnabled(ok)
        self.barra.motivo.setText(f"Corrija {len(erros) + len(invalidos)} campo(s)" if erros or invalidos
                                  else ("" if alterado else "Nada alterado"))
        self.botao_remover.setEnabled(bool(self.linhas))
