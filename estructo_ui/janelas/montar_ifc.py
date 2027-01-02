"""IFC.1: o edifício lido do IFC, antes de entrar no projeto: os pavimentos, o que será criado, o que não entrou e o que conferir depois.
Não toca no modelo: quem a abriu cria o edifício."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo.bim.edificio_ifc import Resultado
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.janelas.marcas_metalicas import _tabela
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

DIREITA = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
PLURAIS = {"Pilar": "Pilares", "Viga": "Vigas", "Laje": "Lajes", "Laje de painéis": "Lajes de painéis", "Escada": "Lances de escada", "Patamar": "Patamares", "Rampa": "Rampas",
           "Muro": "Muros de contenção", "Bloco sobre estacas": "Blocos sobre estacas",
           "Estaca": "Estacas", "Sapata": "Sapatas", "Cálice": "Cálices", "Consolo": "Consolos", "Capa de viga": "Capas de viga", "Barra": "Barras",
           "Peça detalhada": "Peças detalhadas"}
CLASSES = {"IfcStair": "escada", "IfcStairFlight": "lance de escada", "IfcRamp": "rampa", "IfcRampFlight": "rampa", "IfcWall": "parede",
           "IfcWallStandardCase": "parede", "IfcSlab": "laje", "IfcBeam": "viga", "IfcColumn": "pilar", "IfcFooting": "fundação", "IfcPile": "estaca",
           "IfcMember": "peça", "IfcPlate": "chapa", "IfcRailing": "guarda-corpo", "IfcRoof": "cobertura", "IfcReinforcingBar": "barra", "IfcReinforcingMesh": "tela", "IfcBuildingElementProxy": "objeto"}


class JanelaMontarIFC(QDialog):
    def __init__(self, arquivo: str, resultado: Resultado, usados=(), pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaMontarIFC")
        self.setWindowTitle("Montar edifício do IFC")
        self.resize(1040, 640)
        self.resultado, self.usados = resultado, {u.strip().lower() for u in usados}
        e = resultado.edificio
        coluna = QVBoxLayout(self)
        coluna.setSpacing(8)
        tipo = e.tipo_estrutura.lower()
        titulo = QLabel(f"{arquivo}: estrutura {'de ' if tipo.startswith('concreto') else ''}{tipo}, {len(e.pavimentos)} pavimentos.", wordWrap=True)
        titulo.setObjectName("montarTitulo")
        titulo.setStyleSheet("font-weight:600;")
        coluna.addWidget(titulo)
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Nome do edifício"))
        self.nome = QLineEdit(e.nome)
        self.nome.setObjectName("montarNome")
        self.nome.textChanged.connect(lambda _t: self._conferir())
        linha.addWidget(self.nome, 1)
        coluna.addLayout(linha)
        meio = QHBoxLayout()
        meio.setSpacing(12)
        meio.addLayout(self._quadro("O que será criado", self._criados()), 2)
        meio.addLayout(self._quadro("Pavimentos", self._pavimentos()), 3)
        coluna.addLayout(meio, 3)
        self.notas = QPlainTextEdit(self._texto(), readOnly=True)
        self.notas.setObjectName("montarNotas")
        coluna.addLayout(self._quadro("O que conferir depois de criar", self.notas), 2)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("Criar edifício")
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna.addWidget(self.barra)
        self._conferir()

    def _quadro(self, titulo: str, dentro: QWidget) -> QVBoxLayout:
        quadro = QVBoxLayout()
        quadro.setSpacing(4)
        rotulo = QLabel(titulo)
        pintar(rotulo, lambda: f"color:{CORES.texto_secundario};")
        quadro.addWidget(rotulo)
        quadro.addWidget(dentro, 1)
        return quadro

    def _criados(self):
        t = self.criados = _tabela(("Elemento", "Material", "Quant."))
        t.setObjectName("montarCriados")
        linhas = [(PLURAIS.get(tipo, tipo), sistema, n) for (tipo, sistema), n in self.resultado.relatorio.criados.items() if n]
        linhas.sort(key=lambda x: (x[1] != "concreto", list(PLURAIS.values()).index(x[0]) if x[0] in PLURAIS.values() else 99))
        return self._preencher(t, [(a, b.capitalize(), str(n)) for a, b, n in linhas], {2})

    def _pavimentos(self):
        e = self.resultado.edificio
        t = self.pavimentos = _tabela(("Pavimento", "Nível (m)", "Pilares", "Vigas", "Lajes", "Escadas", "Muros", "Fundações"))
        t.setObjectName("montarPavimentos")
        chegam = {p.id: sum(any(x.pavimento_id == p.id for x in q.lances) for q in e.pilares) for p in e.pavimentos}
        numero = lambda n: str(n) if n else ""
        return self._preencher(t, [(p.nome, f"{p.cota:.2f}".replace(".", ",").replace("-", "−"), numero(chegam[p.id]), numero(len(p.vigas)), numero(len(p.lajes)),
                                    numero(len(p.escadas)), numero(len(p.muros)), numero(len(p.blocos) + len(p.sapatas))) for p in reversed(e.pavimentos)], {1, 2, 3, 4, 5, 6, 7})

    @staticmethod
    def _preencher(t, linhas, numericas):
        t.setRowCount(len(linhas))
        for r, linha in enumerate(linhas):
            for c, texto in enumerate(linha):
                item = QTableWidgetItem(texto)
                if c in numericas:
                    item.setTextAlignment(DIREITA)
                t.setItem(r, c, item)
        return t

    def _texto(self) -> str:
        linhas = [f"Não entrou: {n} × {CLASSES.get(classe, 'objeto')}, {motivo}" + _nomes(self.resultado.relatorio.nomes_de_fora.get((classe, motivo), ()))
                  for (classe, motivo), n in self.resultado.relatorio.fora.most_common()]
        linhas += [a[:1].upper() + a[1:] for a in self.resultado.avisos]
        if any(sistema == "concreto" for (_tipo, sistema), n in self.resultado.relatorio.criados.items() if n):
            linhas.append("Os eixos das vigas e os contornos das lajes foram levados até os eixos dos apoios, e os lances empilhados viraram um pilar")
        return "\n".join(f"• {x.rstrip('.')}." for x in linhas) or "Nada a conferir: todas as peças do arquivo entraram."

    def _conferir(self) -> None:
        nome = self.nome.text().strip()
        motivo = "Dê um nome ao edifício" if not nome else "O projeto já tem um edifício com este nome" if nome.lower() in self.usados else ""
        self.barra.botao_aplicar.setEnabled(not motivo)
        self.barra.motivo.setText(motivo)


def _nomes(nomes) -> str:
    return f" ({', '.join(nomes)})" if nomes and tuple(nomes) != ("",) else ""
