"""P.6c8d1: calcular um muro lançado no modelo (Geotecnia › Contenções › Calcular muro, com o muro selecionado).

O muro já tem tudo o que o cálculo usa (seção, solo e empuxo, solo de fundação, etapas, camadas, drenagem), então a
janela calcula ao abrir: a estabilidade (`fundacoes.muros.estabilidade`) e o dimensionamento (`..dimensionamento`) por
`fundacoes.muros.central.calcular_muro`, em cada etapa construtiva. Mostra o arranjo (envoltória das etapas), a tabela
das verificações (só leitura; a memória do motor no tooltip), as hipóteses e os avisos MUR da Central. Para mudar o
cálculo, mude o muro no painel de propriedades e clique em Recalcular. A tela não calcula: chama o domínio e converte
unidades na borda.
"""
from __future__ import annotations

import math

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as un
from estructo.fundacoes.muros import central as mc
from estructo.fundacoes.muros import estabilidade as es
from estructo_ui.textos_tela import nas_unidades_da_tela

CABECALHO = ("Etapa", "Parte", "Verificação", "Valor", "Limite", "Situação")
# verificação do motor (prefixo) → (grandeza, casas, sufixo); grandeza "" = número puro; None = sem valor na tabela
FORMATOS = (("Estacas — distância", "m", 2, ""), ("Estacas — espaçamento", "m", 2, ""), ("Estacas", "forca", None, ""),
            ("FS ", "", 2, ""), ("Excentricidade", "", 3, ""), ("Tensão na base", "pressao", None, ""),
            ("Flexão", "area_secao", 2, "/m"), ("Face livre", "area_secao", 2, "/m"),
            ("Armadura de distribuição", "area_secao", 2, "/m"),
            ("Cortante", "forca_por_comprimento", None, ""), ("Fissuração", "mm", 3, ""))
ROTULOS_ARRANJO = (("fuste_aterro", "fuste, face do aterro"), ("fuste_livre", "fuste, face livre"),
                   ("base_superior", "base, face superior"), ("base_inferior", "base, face inferior"),
                   ("distribuicao", "distribuição"), ("dente", "dente"))


def _formato(verificacao: str):
    return next(((g, c, s) for p, g, c, s in FORMATOS if verificacao.startswith(p)), None)


def texto_valor(valor, verificacao: str) -> str:
    """Valor ou limite de um check do motor (kN, m, kPa; As em m²/m; wk em mm) nas unidades de apresentação."""
    fmt = _formato(verificacao)
    if valor is None or fmt is None:
        return "—"
    if math.isinf(valor):                     # o motor marca assim a resultante fora da base (e/B e σ)
        return "fora da base"
    grandeza, casas, sufixo = fmt
    if grandeza == "":
        return un.formatar_numero(valor, casas)
    if grandeza in ("mm", "m"):
        return f"{un.formatar_numero(valor, casas)} {grandeza}"
    unidade = "cm²" if grandeza == "area_secao" else un.unidade_de_apresentacao(grandeza)
    casas = un.casas_de_apresentacao(grandeza, 2) if casas is None else casas
    return f"{un.formatar_numero(un.de_interna(valor, grandeza, unidade), casas)} {unidade}{sufixo}"


def linhas_do_resultado(r: mc.ResultadoMuro) -> list[tuple[str, str, dict]]:
    """(etapa, parte, check) na ordem da tabela: a estabilidade de cada etapa, depois a estrutura de cada etapa."""
    saida = [(et.etapa, "estabilidade", c) for et in r.estabilidade.etapas for c in et.checks]
    saida += [(et.etapa, c.get("elemento", ""), c) for et in r.dimensionamento.etapas for c in et.checks]
    return saida


def texto_arranjo(arranjo) -> str:
    if arranjo is None:
        return "sem arranjo"
    partes = []
    for campo, rotulo in ROTULOS_ARRANJO:
        b = getattr(arranjo, campo)
        if b is not None:
            partes.append(f"{rotulo} Ø {un.formatar_numero(b.diametro, 1)} c/ "
                          f"{un.formatar_numero(100 * b.espacamento, 1)} cm")
    if getattr(arranjo, "feixe_estaca", None):      # P.6c10: bloco sobre estacas
        partes.append(f"U em feixe de {arranjo.feixe_estaca} barras sobre cada estaca")
    b = getattr(arranjo, "estribo_bloco", None)
    if b is not None:
        partes.append(f"estribo do bloco Ø {un.formatar_numero(b.diametro, 1)} c/ "
                      f"{un.formatar_numero(100 * b.espacamento, 1)} cm entre as estacas")
    b = getattr(arranjo, "corrida_bloco", None)
    if b is not None:
        partes.append(f"corridas do bloco Ø {un.formatar_numero(b.diametro, 1)} c/ "
                      f"{un.formatar_numero(100 * b.espacamento, 1)} cm em cada face")
    return "; ".join(partes)


class JanelaCalculoMuro(QWidget):
    """Cálculo do muro do modelo. `calculado(ResultadoMuro)` sai a cada cálculo (o arranjo vai para o detalhamento)."""
    calculado = Signal(object)

    def __init__(self, projeto, edificio, pavimento_id: str, muro, parent: QWidget | None = None,
                 nota: str | None = None, calculo=None) -> None:
        """`nota`: o texto de onde mudar os dados (P.12b3: a calculadora isolada diz «à esquerda»). `calculo`:
        (projeto, edifício, muro) → ResultadoMuro no lugar do `central.calcular_muro` (P.12b9: a calculadora junta a
        tração pela sondagem do FundaCalc); None = o do muro lançado."""
        super().__init__(parent)
        self._calculo = calculo or mc.calcular_muro
        self.setObjectName("janelaCalculoMuro")
        self.setWindowTitle(f"Muro {muro.nome} — cálculo")
        self.resize(1300, 820)
        self.projeto, self.edificio, self.pavimento_id, self.muro = projeto, edificio, pavimento_id, muro
        self.resultado: mc.ResultadoMuro | None = None
        col = QVBoxLayout(self)
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        col.addWidget(self.resumo)
        self.arranjo = QLabel()
        self.arranjo.setObjectName("arranjoMuro")
        self.arranjo.setWordWrap(True)
        col.addWidget(self.arranjo)
        self.tabela = QTableWidget(0, len(CABECALHO))
        self.tabela.setObjectName("tabelaCalculoMuro")
        self.tabela.setHorizontalHeaderLabels(CABECALHO)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        cab = self.tabela.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        col.addWidget(self.tabela, 3)
        baixo = QHBoxLayout()
        esq, dir_ = QVBoxLayout(), QVBoxLayout()
        esq.addWidget(QLabel("Hipóteses"))
        self.hipoteses = QListWidget()
        self.hipoteses.setWordWrap(True)
        esq.addWidget(self.hipoteses)
        dir_.addWidget(QLabel("Avisos (os mesmos da Central de avisos e erros)"))
        self.avisos = QListWidget()
        self.avisos.setObjectName("avisosCalculoMuro")
        self.avisos.setWordWrap(True)
        dir_.addWidget(self.avisos)
        baixo.addLayout(esq, 1)
        baixo.addLayout(dir_, 1)
        col.addLayout(baixo, 2)
        nota = QLabel(nota or (
            "Os dados do cálculo são os do muro (painel de propriedades: seção, solo e empuxo, solo de "
            "fundação, aterro, etapas e camadas). Mude-os lá e clique em Recalcular. O tooltip de cada linha "
            "traz a memória do motor (kN, m, kPa) e a fonte."))
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        col.addWidget(nota)
        linha = QHBoxLayout()
        linha.addStretch(1)
        self.recalcular_bt = QPushButton("Recalcular")
        self.recalcular_bt.setObjectName("recalcularMuro")
        self.recalcular_bt.clicked.connect(lambda *_: self.calcular())
        linha.addWidget(self.recalcular_bt)
        col.addLayout(linha)
        self.calcular()

    def calcular(self) -> mc.ResultadoMuro:
        r = self._calculo(self.projeto, self.edificio, self.muro)
        self.resultado = r
        self._mostrar(r)
        self.calculado.emit(r)
        return r

    def _mostrar(self, r: mc.ResultadoMuro) -> None:
        m = self.muro
        e = getattr(m, "estacas", None)
        if e is not None:
            sigma = (f"estacas {e.tipo.lower()} Ø {un.formatar_numero(100 * e.diametro, 0)} cm c/ "
                     f"{un.formatar_numero(e.espacamento, 2)} m, L = {un.formatar_numero(e.comprimento, 2)} m")
        else:
            sigma = (f"σadm = {texto_valor(m.tensao_admissivel, 'Tensão na base')}" if m.tensao_admissivel
                     else "σadm não informada")
        self.resumo.setText(
            f"{m.nome}: H = {un.formatar_numero(m.altura, 2)} m, B = {un.formatar_numero(m.largura_base, 2)} m, "
            f"t = {un.formatar_numero(100 * m.espessura_topo, 1)}/{un.formatar_numero(100 * m.espessura_base, 1)} cm, "
            f"h = {un.formatar_numero(100 * m.altura_base, 1)} cm; {sigma}; "
            f"{'drenagem eficaz' if m.drenagem_eficaz else 'sem drenagem eficaz (desmarcada no muro)'}. "
            f"Esforços e reações do solo: {r.origem}. Situação: {r.estado if r.erro is None else 'não calculado'}.")
        self.arranjo.setText(f"Cálculo não disponível: {r.erro}" if r.erro is not None else
                             "Arranjo adotado (envoltória das etapas): " + texto_arranjo(r.dimensionamento.arranjo) + ".")
        linhas = [] if r.erro is not None else linhas_do_resultado(r)
        self.tabela.setRowCount(len(linhas))
        from estructo_ui import tema
        ruim = QColor(tema.tokens()["vermelho"])
        for i, (etapa, parte, c) in enumerate(linhas):
            valores = (etapa, parte, c["verificacao"], texto_valor(c.get("valor"), c["verificacao"]),
                       texto_valor(c.get("limite"), c["verificacao"]),
                       c["estado"] + (" (informativo)" if c.get("informativo") else ""))
            dica = "\n".join(x for x in (c.get("detalhe"), c.get("fonte")) if x)
            for j, texto in enumerate(valores):
                item = QTableWidgetItem(str(texto))
                item.setToolTip(dica)
                if j == 5 and c["estado"] == es.NAO_ATENDE and not c.get("informativo"):
                    item.setForeground(ruim)
                self.tabela.setItem(i, j, item)
        self.hipoteses.clear()
        hip = (*r.estabilidade.hipoteses, *(r.dimensionamento.hipoteses if r.dimensionamento.erro is None else ()))
        for h in dict.fromkeys(hip):                   # as duas listas, sem repetir (P.6c9b: a da estabilidade integrada)
            self.hipoteses.addItem(h)
        self.avisos.clear()
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_id), None)
        nome = f"{m.nome} ({pav.nome})" if pav else m.nome
        for a in mc.avisos_de_muro(nome, m.id, self.pavimento_id, mc.ponto_do_muro(m), r):
            self.avisos.addItem(nas_unidades_da_tela(f"{a.codigo} ({a.gravidade}): {a.mensagem}"))
        if self.avisos.count() == 0:
            self.avisos.addItem(f"Sem avisos para {nome}.")

