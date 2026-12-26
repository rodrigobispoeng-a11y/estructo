"""P.6h9c: veredito da cortina de estacas (passa ou não) e a lista das verificações, para a janela de análise, a de
cálculo e o painel. Pedido do Eng. Rodrigo (28/11/2026): «uma informação mais clara se a cortina passa ou não».

A tela não verifica nada: mostra `fundacoes.cortinas.visualizador.veredito`/`verificacoes` (as verificações do motor)
e converte na borda os valores em kN do texto do motor para a unidade da tela (tf no perfil TQS).

`ULTIMOS` guarda o último veredito de cada cortina calculada nesta sessão, com a «impressão» da cortina (os campos
dela): o painel e a planta só o mostram enquanto a cortina não mudou.
"""
from __future__ import annotations

import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHeaderView, QLabel, QTreeWidget, QTreeWidgetItem

from estructo import unidades as un
from estructo.fundacoes.cortinas import visualizador as vc
from estructo_ui.tema import CORES

# número do motor (vírgula decimal) e unidade em kN → grandeza da tela
_UNIDADES = (("kN·m", "momento"), ("kN/m", "forca_por_comprimento"), ("kPa", "pressao"), ("kN", "forca"))
_NUMERO_E_UNIDADE = re.compile(r"(?<![\w,])(-?\d+(?:,\d+)?)\s?(kN·m|kN/m|kPa|kN)(?![\w/·²])")
SIMBOLO = {"Atende": "✓", "Não atende": "✗", "Não aplicável": "—", "Não verificado": "?"}


def texto_na_unidade_da_tela(texto: str) -> str:
    """Troca «278,0 kN», «35,9 kN·m», «10,00 kPa» do texto do motor pela unidade da tela, com as mesmas casas."""
    def troca(m: re.Match) -> str:
        numero, unidade = m.group(1), m.group(2)
        fisica = dict(_UNIDADES)[unidade]
        destino = un.unidade_de_apresentacao(fisica)
        if destino == unidade:
            return m.group(0)
        casas = len(numero.split(",")[1]) if "," in numero else 0
        valor = un.de_interna(float(numero.replace(",", ".")), fisica, destino)
        return f"{un.formatar_numero(valor, max(casas, 1) if abs(valor) < 10 else casas)} {destino}"
    return _NUMERO_E_UNIDADE.sub(troca, texto)


def porcentagem(aproveitamento: float | None) -> str:
    return "" if aproveitamento is None else f"{un.formatar_numero(100.0 * aproveitamento, 0)} %"


def resumo(v: vc.Veredito) -> str:
    """Uma linha: o veredito e, quando não passa, as verificações que falham com o aproveitamento."""
    if v.rotulo == vc.SEM_ANALISE:
        return f"{v.rotulo}: {v.motivo}"
    if v.falhas:
        n = len(v.falhas)
        itens = "; ".join(f"{f.nome} ({porcentagem(f.aproveitamento)})" if f.aproveitamento else f.nome
                          for f in v.falhas)
        return f"{v.rotulo} — {n} de {v.total} verificações não atende{'m' if n > 1 else ''}: {itens}"
    if v.rotulo == vc.PASSA_COM_RESSALVAS:
        partes = [f"{len(v.avisos)} aviso{'s' if len(v.avisos) > 1 else ''}"] if v.avisos else []
        if v.nao_verificadas:
            partes.append(f"{len(v.nao_verificadas)} não verificada{'s' if len(v.nao_verificadas) > 1 else ''}")
        return f"{v.rotulo} — {v.total} verificações, {' e '.join(partes)}: " + \
            "; ".join(a.nome for a in (*v.avisos, *v.nao_verificadas))
    return f"{v.rotulo} — as {v.total} verificações atendem"


def cores(rotulo: str) -> tuple[str, str]:
    """(borda/texto, fundo) do veredito."""
    if rotulo == vc.NAO_PASSA:
        return CORES.vermelho, CORES.vermelho_fundo
    if rotulo == vc.PASSA:
        return CORES.verde_ok, CORES.fundo_painel
    return CORES.ambar, CORES.ambar_fundo


class FaixaVeredito(QLabel):
    """A faixa do veredito; o clique pede a lista das verificações (`clicada`)."""
    clicada = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("faixaVereditoCortina")
        self.setWordWrap(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Clique para ver todas as verificações")
        self.veredito: vc.Veredito | None = None
        self.hide()

    def mostrar(self, v: vc.Veredito) -> None:
        self.veredito = v
        borda, fundo = cores(v.rotulo)
        self.setStyleSheet(f"QLabel#faixaVereditoCortina {{ background: {fundo}; color: {borda}; "
                           f"border: 2px solid {borda}; border-radius: 3px; padding: 6px 10px; font-size: 13px; }}")
        texto = resumo(v)
        rotulo, _, resto = texto.partition(" — ")
        self.setText(f"<b style='font-size:15px'>{rotulo}</b>" + (f" — {resto}" if resto else ""))
        self.show()

    def mousePressEvent(self, evento) -> None:
        self.clicada.emit()
        super().mousePressEvent(evento)


class ArvoreVerificacoes(QTreeWidget):
    """Todas as verificações por grupo (as que falham primeiro, grupo aberto e em vermelho); `fase_escolhida` sai ao
    clicar numa verificação de fase."""
    fase_escolhida = Signal(str)
    COLUNAS = ("Verificação", "", "Aprov.", "Detalhe")

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("arvoreVerificacoesCortina")
        self.setColumnCount(len(self.COLUNAS))
        self.setHeaderLabels(list(self.COLUNAS))
        self.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.header().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.setColumnWidth(0, 280)
        self.itemClicked.connect(self._clicado)

    def mostrar(self, verificacoes: list[vc.Verificacao], varios_trechos: bool = False) -> None:
        from PySide6.QtGui import QBrush, QColor
        self.clear()
        ruim, aviso, bom = QBrush(QColor(CORES.vermelho)), QBrush(QColor(CORES.ambar)), QBrush(QColor(CORES.verde_ok))
        ordem = {"Não atende": 0, "Não verificado": 1, "Atende": 2, "Não aplicável": 3}
        for g in vc.GRUPOS_VERIFICACAO:
            do_grupo = [x for x in verificacoes if x.grupo == g]
            if not do_grupo:
                continue
            falhas = sum(x.estado == "Não atende" for x in do_grupo)
            titulo = f"{g} — " + (f"{falhas} não atende" + ("m" if falhas > 1 else "") if falhas
                                   else f"{len(do_grupo)} verificaç{'ões' if len(do_grupo) > 1 else 'ão'}")
            raiz = QTreeWidgetItem([titulo, "✗" if falhas else "✓"])
            if not falhas:
                raiz.setForeground(1, bom)
            f = raiz.font(0)
            f.setBold(True)
            raiz.setFont(0, f)
            if falhas:
                for j in (0, 1):
                    raiz.setForeground(j, ruim)
            self.addTopLevelItem(raiz)
            for x in sorted(do_grupo, key=lambda x: (ordem.get(x.estado, 9), not x.aviso)):
                nome = f"{x.trecho}: {x.nome}" if varios_trechos else x.nome
                simbolo = "!" if x.aviso and x.estado == "Atende" else SIMBOLO.get(x.estado, "?")
                det = texto_na_unidade_da_tela(x.detalhe)
                it = QTreeWidgetItem([nome, simbolo, porcentagem(x.aproveitamento), det])
                it.setToolTip(0, nome)
                it.setToolTip(3, f"{det}\n{x.fonte}".strip())
                it.setData(0, Qt.ItemDataRole.UserRole, x.fase)
                cor = ruim if x.estado == "Não atende" else aviso if simbolo in ("!", "?") else None
                if cor is not None:
                    for j in range(4):
                        it.setForeground(j, cor)
                elif simbolo == "✓":
                    it.setForeground(1, bom)
                raiz.addChild(it)
            raiz.setExpanded(bool(falhas) or any(x.aviso for x in do_grupo))

    def _clicado(self, item, _coluna) -> None:
        fase = item.data(0, Qt.ItemDataRole.UserRole)
        if fase:
            self.fase_escolhida.emit(fase)


# --- último veredito de cada cortina (painel e planta) -------------------------------------------------------------
ULTIMOS: dict[str, tuple[str, vc.Veredito]] = {}


def impressao(cortina) -> str:
    return repr(cortina)


def guardar(cortina, resultado) -> vc.Veredito:
    v = vc.veredito(resultado)
    ULTIMOS[cortina.id] = (impressao(cortina), v)
    return v


def ultimo(cortina) -> vc.Veredito | None:
    """O último veredito da cortina se ela não mudou desde o cálculo; senão None."""
    guardado = ULTIMOS.get(getattr(cortina, "id", None))
    if guardado is None or guardado[0] != impressao(cortina):
        return None
    return guardado[1]
