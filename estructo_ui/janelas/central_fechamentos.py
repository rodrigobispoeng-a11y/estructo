"""BP.4b: a aba «Telhas e painéis» da central: as telhas, o steel deck, as placas e os painéis de fábrica e os do escritório. As regras são de
`estructo.modelo.produtos_proprios`; aqui só a tela."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from estructo.aco import biblioteca as bb
from estructo.modelo import catalogo_steel_deck as ct
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo import produtos_proprios as pp
from estructo.unidades import formatar_numero
from estructo_ui.janelas.central_materiais import PainelMateriais
from estructo_ui.janelas.central_meios import _LOCAL, TabelaEmColunas
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

_COPIE = "Os de fábrica são os dos catálogos publicados: copie um para criar o do escritório."
NOTAS = {linha: _COPIE for linha in pp.LINHAS} | {
    pr.DECK: _COPIE + " Os dados da laje de cada fôrma se veem na janela dela e em «Laje de steel deck»."}
_ESPESSURA = {pr.TELHA: "Espessura", pr.TERMICA: "Espessura de cada chapa", pr.DECK: "Espessura"}
_MM, _M = (("util", "Largura útil"), ("altura", "Altura da onda"), ("passo", "Passo da onda"), ("crista", "Crista da onda"), ("rampa", "Rampa, cada lado"),
           ("laje_minima", "Altura mínima da laje")), (("comprimento", "Comprimento"),)
_DICAS = {"crista": "O plano de cima da onda. Zero, com a rampa em zero, é a onda senoidal", "rampa": "Em planta, cada lado inclinado",
          "laje_minima": "Zero: a altura da onda mais 50 mm (NBR 8800:2024, N.5)",
          "comprimento": "O maior que se fornece ou, nas placas, o do módulo"}


def campos_da_tabela(linha: str) -> tuple[tuple[str, str, str], ...]:
    nucleo = (("nucleo", "Isolante", "mm"),) if linha in pp.COM_NUCLEO else ()
    deck = tuple((c, r, u) for c, r, u, _k in ct.CAMPOS) if linha == pr.DECK else ()
    return (*nucleo, ("e", _ESPESSURA.get(linha, "Espessura"), "mm"), ("peso", "Peso", "kg/m²"), ("apoio", "Maior distância entre apoios", "m"), *deck)


class CroquiProduto(QWidget):
    """A seção na largura útil, em escala, com as medidas."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("croquiDoProduto")
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.produto: pr.Produto | None = None

    def definir(self, p: pr.Produto | None) -> None:
        self.produto = p
        self.update()

    def paintEvent(self, _evento) -> None:  # noqa: N802
        if self.produto is None:
            return
        v = self.produto.variantes[0]
        secao, alto = self.produto.secao(v), max(self.produto.alto(v), 0.001)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        k = min((self.width() - 120) / self.produto.util, (self.height() - 50) / alto)
        x0, y0 = (self.width() - self.produto.util * k) / 2, (self.height() - 20 + alto * k) / 2

        def q(x: float, y: float) -> QPointF:
            return QPointF(x0 + x * k, y0 - y * k)
        p.setPen(QPen(QColor(CORES.texto), 1.4))
        p.setBrush(QColor(*(int(255 * c) for c in self.produto.cor)))
        p.drawPolygon(QPolygonF([q(x, b) for x, b, _c in secao] + [q(x, c) for x, _b, c in reversed(secao)]))
        p.setPen(QColor(CORES.texto_secundario))
        chao = q(0, 0).y() + 8
        p.drawLine(QPointF(x0, chao), QPointF(x0 + self.produto.util * k, chao))
        for x in (0.0, self.produto.util):
            p.drawLine(q(x, 0) + QPointF(0, 4), QPointF(q(x, 0).x(), chao + 4))
        p.drawText(int(x0), int(chao + 4), int(self.produto.util * k), 20, Qt.AlignmentFlag.AlignCenter, f"{formatar_numero(self.produto.util * 1000, 0)} mm")
        medida = self.produto.altura if self.produto.linha in (pr.TELHA, pr.FIBROCIMENTO, pr.DECK) else alto     # a onda, como no campo
        p.drawText(int(q(self.produto.util, 0).x() + 8), int(q(0, alto / 2).y() - 10), 70, 20, Qt.AlignmentFlag.AlignVCenter,
                   f"{formatar_numero(medida * 1000, 1).removesuffix(',0')} mm")
        p.end()


class JanelaProduto(QDialog):
    def __init__(self, x: pp.ProdutoProprio, titulo: str, conferir, em_uso: bool = False, pai: QWidget | None = None) -> None:
        """`conferir(produto)`: o motivo de não poder guardar, ou vazio."""
        super().__init__(pai)
        self.setObjectName("janelaProduto")
        self.setWindowTitle(titulo)
        self.original, self._conferir = x, conferir
        self._linhas = campos_da_tabela(x.linha)
        coluna = QVBoxLayout(self)
        topo = QHBoxLayout()
        coluna.addLayout(topo)
        form, lado = QFormLayout(), QVBoxLayout()
        form.setVerticalSpacing(7)
        topo.addLayout(form)
        topo.addLayout(lado, 1)
        self.nome, self.fonte = QLineEdit(x.nome), QLineEdit(x.fonte)
        self.nome.setObjectName("produtoNome")
        self.nome.setMaxLength(bb.NOME_MAXIMO)
        self.nome.setMinimumWidth(270)
        self.fonte.setObjectName("produtoFonte")
        self.fonte.setPlaceholderText("Catálogo e ano")
        self.fonte.setCursorPosition(0)
        form.addRow("Nome", self.nome)
        form.addRow("Fonte", self.fonte)
        self.campos: dict[str, QDoubleSpinBox] = {}
        for lista, sufixo, vezes, casas in ((_MM, " mm", 1000, 1), (_M, " m", 1, 2)):
            for chave, rotulo in lista:
                if chave in ("altura", "passo", "crista", "rampa") and x.linha not in pp.COM_ONDA or chave == "laje_minima" and x.linha != pr.DECK:
                    continue
                c = self.campos[chave] = QDoubleSpinBox()
                c.setObjectName(f"produto_{chave}")
                c.setLocale(_LOCAL)
                c.setRange(0, 30000 if vezes == 1000 else 30)
                c.setDecimals(casas)
                c.setSuffix(sufixo)
                c.setValue(getattr(x, chave) * vezes)
                c.setToolTip(_DICAS.get(chave, ""))
                c.valueChanged.connect(self._mudou)
                form.addRow(rotulo, c)
        self.croqui = CroquiProduto()
        lado.addWidget(self.croqui)
        nota = QLabel("Uma coluna por espessura. Ctrl+V cola do Excel. Distância entre apoios vazia não é conferida."
                      + (" Peso vazio sai da bobina de 1.200 mm." if x.linha == pr.TELHA else "")
                      + (" Os dados da laje são por metro de largura; o que ficar vazio sai «não verificado»." if x.linha == pr.DECK else ""))
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        lado.addWidget(nota)
        self.tabela = TabelaEmColunas(self._linhas, [self._coluna(k) for k in range(len(x.variantes))], "tabelaDoProduto")
        self.tabela.itemChanged.connect(self._mudou)
        lado.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        mais, menos = QPushButton("Acrescentar espessura"), QPushButton("Tirar espessura")
        mais.clicked.connect(lambda: self.tabela.acrescentar())
        menos.clicked.connect(lambda: self.tabela.tirar())
        botoes.addWidget(mais)
        botoes.addWidget(menos)
        botoes.addStretch(1)
        lado.addLayout(botoes)
        self.uso = QLabel("O produto está em uso no projeto aberto: as medidas novas entram com outro nome.")
        self.uso.setVisible(em_uso)
        self.motivo, self.limites = QLabel(), QLabel()
        self.motivo.setObjectName("produtoMotivo")
        self.limites.setObjectName("produtoLimites")
        pintar(self.uso, lambda: f"color:{CORES.texto_secundario};")
        pintar(self.motivo, lambda: f"color:{CORES.vermelho};")
        pintar(self.limites, lambda: f"color:{CORES.ambar};")
        for r in (self.uso, self.limites, self.motivo):
            r.setWordWrap(True)
            coluna.addWidget(r)
        rodape = QHBoxLayout()
        rodape.addStretch(1)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        self.salvar = QPushButton("Salvar")
        self.salvar.setObjectName("produtoSalvar")
        self.salvar.setDefault(True)
        self.salvar.setProperty("papel", "principal")
        self.salvar.clicked.connect(self.accept)
        rodape.addWidget(cancelar)
        rodape.addWidget(self.salvar)
        coluna.addLayout(rodape)
        self.nome.textChanged.connect(self._mudou)
        self.fonte.textChanged.connect(self._mudou)
        self.resize(1000, 690 if x.linha == pr.DECK else 440)
        self._mudou()

    def _coluna(self, k: int) -> tuple[float, ...]:
        """Os números da espessura `k` nas unidades da tabela."""
        v = self.original.variantes[k]
        deck = (self.original.deck[k] if self.original.deck else (*(0.0 for _ in ct.CAMPOS[:-1]), 1.25)) if self.original.linha == pr.DECK else ()
        nucleo = (round(v.nucleo * 1000, 6),) if self.original.linha in pp.COM_NUCLEO else ()
        return (*nucleo, round(v.e * 1000, 6), v.peso, v.apoio, *deck)

    def produto(self) -> pp.ProdutoProprio:
        """`ValueError` com a célula da tabela que não é número."""
        linha = self.original.linha
        # o que não foi mexido volta igual, sem o arredondamento da tela
        medidas = {c: getattr(self.original, c) if w.value() == round(getattr(self.original, c) * k, w.decimals()) else round(w.value() / k, 7)
                   for c, w in self.campos.items() for k in (1 if c == "comprimento" else 1000,)}
        variantes, deck = [], []
        for valores in self.tabela.medidas():
            v = dict(zip((c for c, _r, _u in self._linhas), valores))
            e, nucleo = round(v["e"] / 1000, 9), round(v.get("nucleo", 0.0) / 1000, 9)
            peso = v["peso"] or (pp.peso_da_bobina(e, medidas["util"]) if linha == pr.TELHA else 0.0)
            variantes.append(pr.Variante(pp.nome_da_variante(linha, e, nucleo, self.original.isolante), e, peso, v["apoio"], nucleo))
            if linha == pr.DECK:
                deck.append(tuple(v[c] or (1.25 if c == "gama_sl" else 0.0) for c, *_ in ct.CAMPOS))
        return pp.completo(replace(self.original, nome=self.nome.text().strip(), fonte=self.fonte.text().strip(), variantes=tuple(variantes), deck=tuple(deck), **medidas))

    def _mudou(self, *_args) -> None:
        try:
            x = self.produto()
            motivo = self._conferir(x)
        except ValueError as erro:
            x, motivo = None, str(erro)
        self.croqui.definir(x if x is not None and not pp.problemas(x) else None)
        self.motivo.setText(motivo[:1].upper() + motivo[1:])
        self.limites.setText("" if motivo else pp.avisos(x))
        self.salvar.setEnabled(not motivo)


class PainelFechamentos(PainelMateriais):
    notas, sem_edicao, objetos = NOTAS, "", ("gruposDeFechamentos", "tabelaDeFechamentos")

    def _dados(self, grupo: str) -> tuple:
        nomes = pr.da_linha(grupo)
        todos, soltos = pr.produtos(), bb.so_do_projeto().produtos
        seus = {p.nome for p in bb.do_escritorio().produtos}
        dados = []
        for n in nomes:
            p = todos[n]
            pesos = [v.peso for v in p.variantes]
            dados.append((n, formatar_numero(p.util * 1000, 0), formatar_numero(p.comprimento, 2),
                          formatar_numero(p.altura * 1000, 1).removesuffix(",0") if p.altura else "—",
                          "; ".join(v.nome.removesuffix(" mm") for v in p.variantes),
                          " a ".join(dict.fromkeys(formatar_numero(x, 1) for x in (min(pesos), max(pesos)))),
                          "Projeto aberto" if n in soltos else "Escritório" if n in seus else "Catálogo", p.fonte))
        return (("Produto", "Largura útil (mm)", "Comprimento (m)", "Onda (mm)", "Espessuras (mm)", "Peso (kg/m²)", "Origem", "Fonte"), dados,
                [(grupo, n) for n in nomes])

    def _novo(self, grupo: str) -> str:
        return "Novo produto…"

    def _pode_copiar(self, tipo: str) -> bool:
        return True

    def _soltos(self) -> dict:
        return {n: p for n, p in bb.so_do_projeto().produtos.items() if p.linha == self.grupo()}

    def _do_escritorio(self) -> list:
        return bb.do_escritorio().produtos

    def _guardar(self, b: bb.Biblioteca, x, no_lugar_de: str = "") -> None:
        bb.guardar_produto(b, x, no_lugar_de)

    def _janela(self, a, titulo: str, conferir, em_uso: bool, tipos: tuple[str, ...]) -> tuple[QDialog, object]:
        j = JanelaProduto(a, titulo, conferir, em_uso, self)
        return j, j.produto

    def criar(self) -> bool:
        return self._editar(pp.novo(self.grupo(), bb.nome_livre(bb.do_escritorio(), f"{self.grupo()} novo")), f"Novo produto: {self.grupo().lower()}")

    def copiar_para_editar(self) -> bool:
        nome = self.selecionado()
        livre, proprio = bb.nome_livre(bb.do_escritorio(), nome), bb.definicoes().produtos.get(nome)
        return self._editar(replace(proprio, nome=livre) if proprio else pp.de_fabrica(nome, livre), f"Copiar {nome}")
