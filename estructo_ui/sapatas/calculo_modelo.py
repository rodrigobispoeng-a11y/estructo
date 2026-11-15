"""P.6i3d5b: calcular uma sapata lançada no modelo (Fundações › Calcular sapata, com a sapata selecionada na planta).

Como o Q.8b1 dos blocos (`estructo_ui.blocos.calculo_modelo`): os esforços característicos no pé de cada pilar são
informados por caso (G, Q, vento 0°, vento 90°), nas unidades de apresentação do projeto, enquanto o processamento do
edifício não os entrega. "Calcular" gera as combinações (`blocos.cargas.gerar`, ELU e característica, com o peso
próprio), leva-as à sapata (`sapatas.cargas.combinacoes_dos_casos`) e chama `sapatas.calculo.calcular_sapata` com o
γ do concreto e do reaterro dos critérios. O resultado aparece em tabela só de leitura (`calculo.linhas_do_resultado`)
e os avisos SAP da Central (`sapatas.central`). A tela não calcula: monta a entrada e converte unidades na borda.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout, QHeaderView, QLabel, QListWidget, QPushButton, QScrollArea, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.fundacoes.blocos import cargas as cg
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.fundacoes.sapatas import calculo as sk
from estructo.fundacoes.sapatas import cargas as sc
from estructo.fundacoes.sapatas import central as cs
from estructo_ui.blocos.calculo_modelo import CASOS, COLUNAS

CABECALHO = ("Grupo", "Combinação", "Verificação", "Valor", "Limite", "Situação")


def _texto(valor, grandeza: str, casas: int | None = None) -> str:
    if valor is None:
        return "—"
    if grandeza == "adimensional":
        return f"{100 * valor:.1f} %".replace(".", ",")
    if not grandeza:
        return un.formatar_numero(valor, 2)
    unidade = un.unidade_de_apresentacao(grandeza)
    casas = un.casas_de_apresentacao(grandeza, 2) if casas is None else casas
    return f"{un.formatar_numero(un.de_interna(valor, grandeza, unidade), casas)} {unidade}"


def _situacao(atende) -> str:
    return "não verificado" if atende is None else ("atende" if atende else "NÃO ATENDE")


class JanelaSapataDoModelo(QWidget):
    """Sapata do modelo + esforços por pilar e caso → cálculo e resumo. `esforcos`: {(id do pilar, caso): Esforcos em
    kN} para preencher a tabela (testes, e o processamento quando entregar). `gama_c` e `gama_reaterro` em kN/m³.
    `calculado(ResultadoSapata)` sai a cada cálculo (P.6i3d5c: a malha inferior vai para o editor da sapata)."""
    calculado = Signal(object)

    def __init__(self, edificio, pavimento_id: str, sapata, gama_c: float = 25.0, gama_reaterro: float = 18.0,
                 esforcos: dict | None = None, parent: QWidget | None = None, coeficientes=None,
                 onde_editar: str = "no painel de propriedades da sapata") -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Sapata {sapata.nome} — cálculo")
        self.resize(1400, 860)
        self.edificio, self.pavimento_id, self.sapata = edificio, pavimento_id, sapata
        self.gama_c, self.gama_reaterro = gama_c, gama_reaterro
        self.coef, self.psi_variavel = coeficientes if coeficientes is not None else (cg.Coeficientes(), None)
        self.resultado: sk.ResultadoSapata | None = None
        nomes = {p.id: p.nome for p in edificio.pilares}
        self.linhas = [(pid, nomes.get(pid, pid), caso) for pid in sapata.pilares for caso in CASOS]
        self.unidades = {g: un.unidade_de_apresentacao(g) for g in ("forca", "momento")}

        entrada = QWidget()
        col = QVBoxLayout(entrada)
        sigma = (f"σadm = {_texto(sapata.tensao_admissivel, 'pressao')}" if sapata.tensao_admissivel
                 else "σadm não informada")
        df = f"Df = {_texto(sapata.profundidade, 'comprimento')}" if sapata.profundidade else "Df não informado"
        resumo = QLabel(f"{sapata.nome} ({sapata.tipo}): h1 = {_texto(sapata.altura, 'dimensao_secao', 1)}, "
                        f"h0 = {_texto(sapata.altura_borda, 'dimensao_secao', 1)}; {sigma}; {df}. σadm e Df ficam "
                        f"{onde_editar}.")
        resumo.setWordWrap(True)
        col.addWidget(resumo)
        col.addWidget(QLabel(f"Esforços característicos no pé dos pilares ({self.unidades['forca']}, "
                             f"{self.unidades['momento']}; eixos globais)"))
        self.tabela = QTableWidget(len(self.linhas), len(COLUNAS))
        self.tabela.setVerticalHeaderLabels([f"{nome} · {caso[0]}" for _, nome, caso in self.linhas])
        self.tabela.setHorizontalHeaderLabels([c for c, _ in COLUNAS])
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for i, (pid, _, caso) in enumerate(self.linhas):
            e = (esforcos or {}).get((pid, caso[0]))
            for j, (campo, grandeza) in enumerate(COLUNAS):
                valor = un.de_interna(getattr(e, campo), grandeza, self.unidades[grandeza]) if e else 0.0
                texto = (f"{valor:.3f}".rstrip("0").rstrip(".") if valor else "0").replace(".", ",")
                item = QTableWidgetItem(texto)
                item.setData(Qt.ItemDataRole.UserRole, (texto, getattr(e, campo) if e else 0.0))   # valor exato (kN)
                self.tabela.setItem(i, j, item)
        nota = QLabel("Convenção: N > 0 compressão; My > 0 comprime +x; Mx > 0 comprime −y. O peso próprio da "
                      f"sapata (γc = {un.formatar_numero(gama_c, 1)} kN/m³) e o reaterro (γ = "
                      f"{un.formatar_numero(gama_reaterro, 1)} kN/m³) entram no cálculo; os esforços do "
                      "processamento do edifício entram aqui quando ele os entregar.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        col.addWidget(self.tabela, 1)
        col.addWidget(nota)
        self.calcular_bt = QPushButton("Calcular")
        self.calcular_bt.setDefault(True)
        self.calcular_bt.clicked.connect(self.calcular)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        col.addWidget(self.calcular_bt)
        col.addWidget(self.erro)
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFixedWidth(440)

        saida = QWidget()
        dir_ = QVBoxLayout(saida)
        self.armadura = QLabel("Informe os esforços e clique em Calcular.")
        self.armadura.setWordWrap(True)
        dir_.addWidget(self.armadura)
        self.resumo = QTableWidget(0, len(CABECALHO))
        self.resumo.setHorizontalHeaderLabels(CABECALHO)
        self.resumo.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.resumo.verticalHeader().setVisible(False)
        cab = self.resumo.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        dir_.addWidget(self.resumo, 3)
        dir_.addWidget(QLabel("Avisos (os mesmos da Central de avisos e erros)"))
        self.avisos = QListWidget()
        dir_.addWidget(self.avisos, 1)
        lay = QHBoxLayout(self)
        lay.addWidget(rolagem)
        lay.addWidget(saida, 1)
        if esforcos:
            self.calcular()

    def casos(self) -> list[cg.CasoCarga]:
        """Casos com os esforços da tabela em kN e kN·m (casos todos nulos ficam de fora); chave = id do pilar."""
        por_caso: dict[str, dict[str, Esforcos]] = {}
        for i, (pid, nome, caso) in enumerate(self.linhas):
            vals = {}
            for j, (campo, grandeza) in enumerate(COLUNAS):
                item = self.tabela.item(i, j)
                guardado = item.data(Qt.ItemDataRole.UserRole) if item else None
                if guardado and guardado[0] == item.text():
                    vals[campo] = float(guardado[1])
                    continue
                try:
                    v = un.ler_numero((item.text() if item else "") or "0")
                except ValueError as erro:
                    raise ValueError(f"{nome} · {caso[0]}, {campo}: número inválido") from erro
                vals[campo] = un.para_interna(v, grandeza, self.unidades[grandeza])
            if any(vals.values()):
                por_caso.setdefault(caso[0], {})[pid] = Esforcos(**vals)
        return [cg.CasoCarga(nome, tipo, por_caso[nome], direcao=direcao,
                             psi=self.psi_variavel if tipo == cg.VARIAVEL else None)
                for nome, tipo, direcao in CASOS if nome in por_caso]

    def calcular(self) -> bool:
        try:
            casos = self.casos()
            if not casos:
                raise ValueError("informe os esforços de ao menos um caso de carga")
            combs, avisos = cg.gerar(casos, self.coef, finalidades=(cg.ELU, cg.CARACTERISTICA))
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            return False
        self.erro.setText("\n".join(f"⚠ {a}" for a in avisos))
        r = sk.calcular_sapata(self.edificio, self.pavimento_id, self.sapata, sc.combinacoes_dos_casos(combs, casos),
                               self.gama_c, self.gama_reaterro)
        self.resultado = r
        self._mostrar(r)
        self.calculado.emit(r)
        return True

    def _mostrar(self, r: sk.ResultadoSapata) -> None:
        if r.erro:
            self.armadura.setText(f"Cálculo não disponível: {r.erro}")
        else:
            partes = []
            for eixo, rotulo in (("x", "barras em x"), ("y", "barras em y")):
                arr, comb = r.armadura.get(eixo, (None, ""))
                partes.append(f"{rotulo}: {arr.n} Ø {un.formatar_numero(arr.phi, 1)} c/ "
                              f"{un.formatar_numero(100 * arr.s, 1)} cm ({comb})" if arr is not None
                              else f"{rotulo}: sem arranjo")
            self.armadura.setText("Armadura inferior adotada (envoltória): " + "; ".join(partes) + ".")
        linhas = sk.linhas_do_resultado(r)
        self.resumo.setRowCount(len(linhas))
        from estructo_ui import tema
        ruim = QColor(tema.tokens()["vermelho"])
        for i, ln in enumerate(linhas):
            valores = (ln.grupo, ln.combinacao, ln.item, _texto(ln.valor, ln.grandeza), _texto(ln.limite, ln.grandeza),
                       _situacao(ln.atende))
            for j, texto in enumerate(valores):
                item = QTableWidgetItem(texto)
                if ln.fonte:
                    item.setToolTip(ln.fonte)
                if j == 5 and ln.atende is False:
                    item.setForeground(ruim)
                self.resumo.setItem(i, j, item)
        self.avisos.clear()
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_id), None)
        for a in cs.avisos_de_sapata(self.sapata.nome, self.sapata.id, self.pavimento_id, (0.0, 0.0), r):
            self.avisos.addItem(f"{a.codigo} ({a.gravidade}): {a.mensagem}")
        if self.avisos.count() == 0:
            self.avisos.addItem(f"Sem avisos para {self.sapata.nome}{f' ({pav.nome})' if pav else ''}.")
