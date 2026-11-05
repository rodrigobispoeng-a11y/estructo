"""Edifício e pavimentos (ENT-02, ENT-03), item C.3.

Edita uma cópia do edifício; Aplicar troca o conteúdo de uma vez, com um passo de desfazer.
A tabela de pavimentos mostra de cima para baixo (como na planta de cortes); ao selecionar um
pavimento com repetições, o quadro "Instâncias" diz quais ocorrências mudam junto.
"""
from __future__ import annotations

import copy

from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (
    QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSplitter,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import Qt

from estructo.modelo import ERRO, TIPOS_PAVIMENTO, Corpo, Edificio, Junta, Pavimento, Projeto, validar
from estructo.unidades import formatar_numero
from estructo_ui.entrada import BarraAplicarCancelar, Coluna, TabelaEditavel
from estructo_ui.tema import CORES

COLUNAS_PAVIMENTOS = [
    Coluna("nome", "Pavimento", obrigatorio=True),
    Coluna("tipo", "Tipo", opcoes=TIPOS_PAVIMENTO),
    Coluna("cota", "Cota", grandeza="comprimento", casas=3, obrigatorio=True),
    Coluna("altura", "Altura", grandeza="comprimento", casas=3, minimo=0.001, obrigatorio=True),
    Coluna("repeticoes", "Repetições", grandeza="adimensional", casas=0, minimo=1, obrigatorio=True),
]
COLUNAS_CORPOS = [Coluna("nome", "Corpo", obrigatorio=True)]


def colunas_juntas(nomes_corpos: tuple[str, ...]) -> list[Coluna]:
    return [Coluna("nome", "Junta"), Coluna("corpo_a", "Corpo A", opcoes=nomes_corpos),
            Coluna("corpo_b", "Corpo B", opcoes=nomes_corpos),
            Coluna("abertura", "Abertura", grandeza="dimensao_secao", casas=1, minimo=0.0001)]


class SubstituirEdificio(QUndoCommand):
    """Troca o conteúdo do edifício (mantém o objeto e o ID)."""

    def __init__(self, projeto: Projeto, edificio: Edificio, novo: Edificio) -> None:
        super().__init__(f"Alterar {edificio.nome}")
        self.projeto, self.alvo = projeto, edificio
        self.antes, self.depois = copy.deepcopy(edificio), copy.deepcopy(novo)

    def _aplicar(self, origem: Edificio) -> None:
        for nome in ("nome", "uso", "pavimentos", "corpos", "juntas"):
            setattr(self.alvo, nome, copy.deepcopy(getattr(origem, nome)))

    def redo(self) -> None:
        self._aplicar(self.depois)
        self.projeto.registrar_alteracao()

    def undo(self) -> None:
        self._aplicar(self.antes)
        self.projeto.registrar_alteracao()


class JanelaEdificio(QDialog):
    def __init__(self, edificio: Edificio, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEdificio")
        self.setWindowTitle(f"Edifício e pavimentos — {edificio.nome}")
        self.original = edificio
        self.resize(900, 620)
        coluna = QVBoxLayout(self)

        dados = QGroupBox("Edifício")
        formulario = QFormLayout(dados)
        self.nome = QLineEdit(edificio.nome)
        self.uso = QLineEdit(edificio.uso)
        self.uso.setPlaceholderText("ex.: residencial, comercial, garagem")
        formulario.addRow("Nome", self.nome)
        formulario.addRow("Uso", self.uso)
        coluna.addWidget(dados)

        # Pavimentos (de cima para baixo) + instâncias
        grupo_pav = QGroupBox("Pavimentos (de cima para baixo)")
        caixa_pav = QVBoxLayout(grupo_pav)
        linhas = [self._linha(p) for p in sorted(edificio.pavimentos, key=lambda p: -p.cota)]
        self.tabela = TabelaEditavel(COLUNAS_PAVIMENTOS, linhas)
        self.tabela.setObjectName("tabelaPavimentos")
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar acima")
        self.botao_remover = QPushButton("Remover")
        self.botao_encadear = QPushButton("Recalcular cotas a partir do mais baixo")
        for b in (self.botao_adicionar, self.botao_remover, self.botao_encadear):
            botoes.addWidget(b)
        botoes.addStretch(1)
        self.instancias = QLabel()
        self.instancias.setObjectName("quadroInstancias")
        self.instancias.setWordWrap(True)
        self.instancias.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.instancias.setStyleSheet(f"background:{CORES.fundo_painel}; border:1px solid {CORES.borda}; padding:6px;")
        divisor = QSplitter()
        divisor.addWidget(self.tabela)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setWidget(self.instancias)
        divisor.addWidget(rolagem)
        divisor.setSizes([620, 260])
        caixa_pav.addWidget(divisor, 1)
        caixa_pav.addLayout(botoes)
        coluna.addWidget(grupo_pav, 1)

        # Corpos e juntas
        grupo_cj = QGroupBox("Corpos e juntas")
        linha_cj = QHBoxLayout(grupo_cj)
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
            linha_cj.addLayout(caixa)
        self.tabela_corpos.setMaximumHeight(130)
        self.tabela_juntas.setMaximumHeight(130)
        coluna.addWidget(grupo_cj)

        self.pendencias = QLabel()
        self.pendencias.setWordWrap(True)
        self.pendencias.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.pendencias)
        self.barra = BarraAplicarCancelar([self.tabela, self.tabela_corpos, self.tabela_juntas])
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)

        self._nome_original, self._uso_original = edificio.nome, edificio.uso
        self.nome.textEdited.connect(lambda *_: self._atualizar())
        self.uso.textEdited.connect(lambda *_: self._atualizar())
        self.tabela.dadosAlterados.connect(self._atualizar)
        self.tabela_corpos.dadosAlterados.connect(self._ao_mudar_corpos)
        self.tabela_juntas.dadosAlterados.connect(self._atualizar)
        self.tabela.selectionModel().currentRowChanged.connect(lambda *_: self._mostrar_instancias())
        self.botao_adicionar.clicked.connect(self.adicionar_pavimento)
        self.botao_remover.clicked.connect(lambda: self._remover_selecionada(self.tabela))
        self.botao_encadear.clicked.connect(self.encadear_cotas)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        if linhas:
            self.tabela.selectRow(0)
        self._atualizar()

    # --- conversão tabela ↔ domínio ----------------------------------------------------
    @staticmethod
    def _linha(p: Pavimento) -> dict:
        return {"nome": p.nome, "tipo": p.tipo, "cota": p.cota, "altura": p.altura,
                "repeticoes": float(p.repeticoes), "id": p.id}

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
        e = Edificio(self.nome.text().strip(), self.uso.text().strip(), pavimentos, corpos, juntas)
        e.id = self.original.id
        return e

    # --- ações -------------------------------------------------------------------------
    def adicionar_pavimento(self) -> None:
        linhas = self.tabela.modelo.linhas
        cotas = [l["cota"] for l in linhas if isinstance(l.get("cota"), float)]
        topo = 0.0
        if linhas:
            de_cima = max((l for l in linhas if isinstance(l.get("cota"), float)), key=lambda l: l["cota"], default=None)
            if de_cima is not None and isinstance(de_cima.get("altura"), float):
                rep = de_cima.get("repeticoes") if isinstance(de_cima.get("repeticoes"), float) else 1.0
                topo = de_cima["cota"] + de_cima["altura"] * rep
            elif cotas:
                topo = max(cotas) + 3.0
        nome = f"Pavimento {len(linhas) + 1}"
        self.tabela.modelo.beginInsertRows(self.tabela.modelo.index(0, 0).parent(), 0, 0)
        linhas.insert(0, {"nome": nome, "tipo": "Tipo", "cota": topo, "altura": 3.0, "repeticoes": 1.0})
        self.tabela.modelo.erros = {(r + 1, k): e for (r, k), e in self.tabela.modelo.erros.items()}
        self.tabela.modelo.endInsertRows()
        self.tabela.modelo.dadosAlterados.emit()
        self.tabela.selectRow(0)

    def encadear_cotas(self) -> None:
        e = self.edificio()
        e.encadear_cotas()
        novas = {p.id: p.cota for p in e.pavimentos}
        modelo = self.tabela.modelo
        for r, linha in enumerate(modelo.linhas):
            if linha.get("id") in novas and isinstance(linha.get("cota"), float):
                modelo.setData(modelo.index(r, 2), formatar_numero(novas[linha["id"]], 3))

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
        return (self.nome.text() != self._nome_original or self.uso.text() != self._uso_original
                or self.tabela.alterado() or self.tabela_corpos.alterado() or self.tabela_juntas.alterado())

    def _atualizar(self) -> None:
        self.barra.atualizar()
        validas = self.tabela.valido() and self.tabela_corpos.valido() and self.tabela_juntas.valido()
        self.barra.botao_aplicar.setEnabled(validas and self.alterado() and bool(self.nome.text().strip()))
        e = self.edificio()
        erros = [p.mensagem for p in validar(Projeto(edificios=[e])) if p.severidade == ERRO
                 and not p.caminho.startswith(("obra", "edificios[0].nome"))]
        if not self.nome.text().strip():
            erros.insert(0, "Edifício sem nome.")
        self.pendencias.setText(("Pendências: " + " • ".join(erros)) if erros else "Sem pendências neste edifício.")
        self._mostrar_instancias()

    def _mostrar_instancias(self) -> None:
        linha = self.tabela.currentIndex().row()
        if linha < 0 or linha >= len(self.tabela.modelo.linhas):
            self.instancias.setText("Selecione um pavimento.")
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
            self.instancias.setText(f"<b>{alvo.nome}</b><br>Ocorre uma vez (cota {formatar_numero(alvo.cota, 3)} m).")
            return
        itens = "<br>".join(f"{i.nome}: cota {formatar_numero(i.cota, 3)} m" for i in inst)
        self.instancias.setText(f"<b>{alvo.nome}</b> se repete {len(inst)} vezes.<br>"
                                f"Alterar este pavimento muda todas estas ocorrências:<br>{itens}")
