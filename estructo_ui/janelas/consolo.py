"""P.12e1c: janelas do consolo do modelo: «Consolo» (um clique na face do pilar ou da viga, ou dois cliques no consolo) e
«Famílias de consolos» (as medidas de cada família, com quantos consolos a usam). Na tela, cm; no modelo, m.
"""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QRectF, Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from estructo.modelo import ERRO
from estructo.modelo import comandos as cm
from estructo.modelo import consolos as cs
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.janelas.croqui_calculadora import Croqui
from estructo_ui.janelas.furo_viga import _cm
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

NOVA, AUTOMATICO = "Nova família", "automático"
FOLGA = 0.02                         # m, a do critério padrão: no croqui, só para a posição automática do pino
MEDIDAS = (("b", "Largura"), ("comprimento", "Comprimento"), ("h_ponta", "Altura na ponta"), ("h_misula", "Altura da mísula"),
           ("pino", "Diâmetro do pino"), ("pino_altura", "Pino acima do topo"), ("pino_face", "Pino à face"))
DICAS = {"pino": "O pino do aparelho de apoio, no meio da largura do consolo. Zero = sem pino.",
         "pino_altura": "Do topo do consolo ao topo do pino. Ele para a 3 cm do nível da planta, para não sair por cima da viga.",
         "pino_face": "Da face do pilar ou da viga ao eixo do pino. Zero = no meio do trecho em que a viga assenta."}


def _na_tabela(familia, campo: str) -> str:
    v = getattr(familia, campo)
    return AUTOMATICO if campo == "pino_face" and v == 0.0 else f"{v * 100:.{2 if campo == 'pino' else 1}f}".replace(".", ",")


class CroquiConsolo(Croqui):
    """Vista lateral do consolo no pilar ou na viga, com o nível da planta."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiConsolo")
        self.margem, self.margem_direita = 52.0, 62.0
        self.familia, self.rebaixo, self.dono = None, 0.0, ""

    def definir(self, familia, rebaixo: float, dono: str) -> None:
        self.familia, self.rebaixo, self.dono = familia, rebaixo, dono
        self.update()

    def _medidas(self):
        f = self.familia
        c, hp, h = f.comprimento * 100, f.h_ponta * 100, f.altura * 100
        d = max(-60.0, min(self.rebaixo * 100, 80.0))            # o nível longe é encurtado; a cota traz o valor
        return c, hp, h, d, max(c, 30.0)

    def caixa(self) -> QRectF | None:
        if self.familia is None or cs.validar_familia(self.familia, ""):
            return None
        c, _hp, h, d, w = self._medidas()
        pino = self.familia.do_pino(FOLGA, self.rebaixo)
        topo, fundo = max(d, pino[2] * 100 if pino else 0.0, 0.0) + 14, -h - 14 + min(d, 0.0)
        return QRectF(-w, fundo, w + c + 8, topo - fundo)

    def desenhar(self, p) -> None:
        c, hp, h, d, w = self._medidas()
        r = self.caixa()
        self.concreto(p, [(-w, r.top()), (0, r.top()), (0, r.bottom()), (-w, r.bottom())])
        self.concreto(p, [(0, 0), (c, 0), (c, -hp), (0, -h)])
        n = lambda v: f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",")         # noqa: E731
        pino = self.familia.do_pino(FOLGA, self.rebaixo)
        acima = pino[2] * 100 if pino else 0.0                   # a cota do comprimento passa por cima do pino
        self.cota(p, (0, acima), (c, acima), n(c), 12 if pino else 22)
        self.cota(p, (c, 0), (c, -hp), n(hp), 20)
        if h - hp > 0.05:
            self.cota(p, (0, -h), (0, 0), n(h), 16)
        if pino is not None:
            r_, a, alto = pino[0] * 50, pino[1] * 100, pino[2] * 100
            p.setPen(self.cor("texto_secundario"))
            for q0, q1 in (((a - r_, 0), (a - r_, alto)), ((a - r_, alto), (a + r_, alto)), ((a + r_, alto), (a + r_, 0))):
                p.drawLine(self.tela(*q0), self.tela(*q1))
        if abs(d) > 0.05:
            p.setPen(self.cor("ambar"))
            p.drawLine(self.tela(-w - 4, d), self.tela(c + 8, d))
            de, ate = ((-w, 0), (-w, d)) if d > 0 else ((-w, d), (-w, 0))
            self.cota(p, de, ate, n(self.rebaixo * 100), -18)

    def rodape(self) -> list[tuple[str, str]]:
        return [(f"{self.dono} · linha amarela: nível da planta", "texto_secundario")] if self.dono else []


class JanelaConsolo(QDialog):
    def __init__(self, consolo: cs.Consolo, edificio, pavimento, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaConsolo")
        self.setWindowTitle("Consolo")
        self._consolo, self._edificio, self._pavimento = consolo, edificio, pavimento
        self._em_uso = cs.familias_em_uso(edificio)
        self._no_pilar = any(q.id == consolo.hospedeiro_id for q in edificio.pilares)
        dono = next((x for x in (*edificio.pilares, *pavimento.vigas) if x.id == consolo.hospedeiro_id), None)
        self._dono = dono.nome if dono is not None else ""
        self._nova = cs.FamiliaConsolo(cs.nome_livre({f.nome for f in edificio.familias_consolo}, "CS"))
        coluna = QVBoxLayout(self)
        corpo = QHBoxLayout()
        form = QFormLayout()
        self.nome = QLineEdit(consolo.nome)
        self.familia_ = QComboBox()
        for f in edificio.familias_consolo:
            self.familia_.addItem(f"{f.nome} ({f.titulo()})", f.id)
        self.familia_.addItem(NOVA, "")
        k = self.familia_.findData(consolo.familia_id)
        self.familia_.setCurrentIndex(k if k >= 0 else self.familia_.count() - 1 if not edificio.familias_consolo else 0)
        self.nome_familia = QLineEdit()
        self.campos = {campo: _cm(0.0, 1000.0, 0.0) for campo, _r in MEDIDAS}
        self.campos["pino"].setDecimals(2)                       # ø12,5 = 1,25 cm
        self.campos["pino_face"].setSpecialValueText(AUTOMATICO)
        self.rebaixo = _cm(-10000.0, 10000.0, consolo.rebaixo)
        self.rebaixo.setToolTip("Do nível da planta ao topo do concreto do consolo, positivo para baixo. O aparelho de apoio "
                                "fica acima dele.")
        self.posicao = _cm(-10000.0, 100000.0, consolo.afastamento if self._no_pilar else consolo.posicao)
        form.addRow("Identificação", self.nome)
        form.addRow("Família", self.familia_)
        form.addRow("Nome da família", self.nome_familia)
        for campo, rotulo in MEDIDAS:
            self.campos[campo].setToolTip(DICAS.get(campo, ""))
            form.addRow(rotulo, self.campos[campo])
        form.addRow("Topo abaixo do nível", self.rebaixo)
        form.addRow("Afastamento do centro do pilar" if self._no_pilar else "Posição ao longo da viga", self.posicao)
        corpo.addLayout(form)
        self.croqui = CroquiConsolo()
        corpo.addWidget(self.croqui, 1)
        coluna.addLayout(corpo)
        self.previa = QLabel()
        self.previa.setWordWrap(True)
        pintar(self.previa, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.previa)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self.familia_.currentIndexChanged.connect(lambda *_: self._trocar_familia())
        for campo in (*self.campos.values(), self.rebaixo, self.posicao):
            campo.valueChanged.connect(lambda *_: self._atualizar())
        for campo in (self.nome, self.nome_familia):
            campo.textChanged.connect(lambda *_: self._atualizar())
        self._trocar_familia()
        self.resize(640, 420)

    def _original(self) -> cs.FamiliaConsolo:
        return next((f for f in self._edificio.familias_consolo if f.id == self.familia_.currentData()), self._nova)

    def _trocar_familia(self) -> None:
        f = self._original()
        for w in (self.nome_familia, *self.campos.values()):
            w.blockSignals(True)
        self.nome_familia.setText(f.nome)
        for campo, w in self.campos.items():
            w.setValue(getattr(f, campo) * 100)
        for w in (self.nome_familia, *self.campos.values()):
            w.blockSignals(False)
        self._atualizar()

    def familia(self) -> cs.FamiliaConsolo:
        return replace(self._original(), nome=self.nome_familia.text().strip(),
                       **{campo: round(w.value() / 100, 4) for campo, w in self.campos.items()})

    def consolo(self) -> cs.Consolo:
        lugar = {"afastamento" if self._no_pilar else "posicao": round(self.posicao.value() / 100, 4)}
        return replace(self._consolo, nome=self.nome.text().strip(), familia_id=self._original().id,
                       rebaixo=round(self.rebaixo.value() / 100, 4), **lugar)

    def _atualizar(self) -> None:
        import copy
        f, c = self.familia(), self.consolo()
        e = copy.copy(self._edificio)
        e.familias_consolo = [x for x in e.familias_consolo if x.id != f.id] + [f]
        problemas = [*cs.validar_familias(e, ""), *cs.validar_consolo(e, self._pavimento, c, "")]
        if any(x.nome == c.nome and x.id != c.id for x in self._pavimento.consolos):
            problemas.insert(0, _Erro(f"Já existe o consolo {c.nome} nesta planta."))
        erros = [p for p in problemas if p.severidade == ERRO]
        outros = self._em_uso.get(f.id, 0) - (self._consolo.familia_id == f.id and any(
            x.id == self._consolo.id for x in self._pavimento.consolos))
        texto = f"Na planta: {c.nome} {f.titulo()}"
        if outros and f != self._original():
            texto += f". A mudança da família vale também para {outros} consolo(s) já lançado(s)."
        avisos = [p.mensagem for p in problemas if p.severidade != ERRO]
        self.previa.setText(". ".join([texto, *avisos]) if avisos else texto)
        self.croqui.definir(f, c.rebaixo, self._dono)
        self.barra.botao_aplicar.setEnabled(not erros)
        self.barra.motivo.setText(erros[0].mensagem if erros else "")


class _Erro:
    severidade = ERRO

    def __init__(self, mensagem: str) -> None:
        self.mensagem = mensagem


class JanelaFamilias(QDialog):
    """As famílias do edifício numa tabela; a em uso não se apaga."""

    def __init__(self, edificio, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaFamiliasConsolo")
        self.setWindowTitle("Famílias de consolos")
        self._edificio = edificio
        self._em_uso = cs.familias_em_uso(edificio)
        self._linhas = [replace(f) for f in edificio.familias_consolo]
        coluna = QVBoxLayout(self)
        rotulo = QLabel("Medidas em cm. Mudar uma família muda todos os consolos dela.")
        pintar(rotulo, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(rotulo)
        self.tabela = QTableWidget(0, len(MEDIDAS) + 2)
        self.tabela.setHorizontalHeaderLabels(["Família", *(r for _c, r in MEDIDAS), "Consolos"])
        for k, (campo, _r) in enumerate(MEDIDAS, 1):
            self.tabela.horizontalHeaderItem(k).setToolTip(DICAS.get(campo, ""))
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabela.verticalHeader().hide()
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        coluna.addWidget(self.tabela)
        linha = QHBoxLayout()
        self.botao_nova, self.botao_apagar = QPushButton("Nova"), QPushButton("Apagar")
        self.botao_nova.clicked.connect(self.nova)
        self.botao_apagar.clicked.connect(self.apagar)
        linha.addWidget(self.botao_nova)
        linha.addWidget(self.botao_apagar)
        linha.addStretch(1)
        coluna.addLayout(linha)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self.tabela.itemChanged.connect(lambda *_: self._ler())
        self.tabela.itemSelectionChanged.connect(self._estado_do_apagar)
        self._mostrar()
        self.resize(1080, 320)

    def _mostrar(self) -> None:
        self.tabela.blockSignals(True)
        self.tabela.setRowCount(len(self._linhas))
        for i, f in enumerate(self._linhas):
            textos = [f.nome, *(_na_tabela(f, c) for c, _r in MEDIDAS), str(self._em_uso.get(f.id, 0))]
            for k, texto in enumerate(textos):
                item = QTableWidgetItem(texto)
                if k:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if k == len(textos) - 1:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.tabela.setItem(i, k, item)
        self.tabela.blockSignals(False)
        self._ler()
        self._estado_do_apagar()

    def _ler(self) -> None:
        for i, f in enumerate(self._linhas):
            f.nome = self.tabela.item(i, 0).text().strip()
            for k, (campo, _r) in enumerate(MEDIDAS, 1):
                texto = self.tabela.item(i, k).text().strip()
                try:
                    valor = 0.0 if campo == "pino_face" and texto.lower() in ("", AUTOMATICO) else round(float(texto.replace(",", ".")) / 100, 4)
                except ValueError:
                    valor = float("nan")
                setattr(f, campo, valor)
        import copy
        e = copy.copy(self._edificio)
        e.familias_consolo = self._linhas
        erros = cs.validar_familias(e, "")
        self.barra.botao_aplicar.setEnabled(not erros)
        self.barra.motivo.setText(erros[0].mensagem if erros else "")

    def _estado_do_apagar(self) -> None:
        i = self.tabela.currentRow()
        usada = 0 <= i < len(self._linhas) and self._em_uso.get(self._linhas[i].id, 0)
        self.botao_apagar.setEnabled(0 <= i < len(self._linhas) and not usada)
        self.botao_apagar.setToolTip("A família tem consolos lançados: apague ou troque os consolos antes." if usada else "")

    def nova(self) -> None:
        self._linhas.append(cs.FamiliaConsolo(cs.nome_livre({f.nome for f in self._linhas}, "CS")))
        self._mostrar()
        self.tabela.selectRow(len(self._linhas) - 1)

    def apagar(self) -> None:
        i = self.tabela.currentRow()
        if 0 <= i < len(self._linhas) and not self._em_uso.get(self._linhas[i].id, 0):
            del self._linhas[i]
            self._mostrar()

    def diferenca(self) -> cm.Diferenca:
        antes = {f.id: f for f in self._edificio.familias_consolo}
        ficam = {f.id for f in self._linhas}
        criados, alterados, apagados = [], [], []
        for f in self._linhas:
            if f.id not in antes:
                criados.append(cm.Entrada(f.id, "FamiliaConsolo", "", len(antes) + len(criados), f))
            elif f != antes[f.id]:
                campos = {c: getattr(f, c) for c in ("nome", *(m for m, _r in MEDIDAS))}
                alterados += cm.alterar(self._edificio, f.id, **campos).alterados
        fora = [i for i in antes if i not in ficam]
        if fora:
            apagados = list(cm.apagar(self._edificio, fora).apagados)
        return cm.Diferenca("Famílias de consolos", self._edificio.id, criados=tuple(criados), alterados=tuple(alterados),
                            apagados=tuple(apagados))


def gravar(edificio, pavimento, consolo: cs.Consolo, familia: cs.FamiliaConsolo) -> cm.Diferenca:
    """A `Diferenca` do OK da janela: o consolo novo ou mudado, com a família nova ou mudada junto."""
    criados, alterados = [], []
    antes = next((f for f in edificio.familias_consolo if f.id == familia.id), None)
    if antes is None:
        criados.append(cm.Entrada(familia.id, "FamiliaConsolo", "", len(edificio.familias_consolo), familia))
    elif antes != familia:
        campos = {c: getattr(familia, c) for c in ("nome", *(m for m, _r in MEDIDAS))}
        alterados += [e for e in cm.alterar(edificio, familia.id, **campos).alterados if e.id != consolo.id]
    velho = next((c for c in pavimento.consolos if c.id == consolo.id), None)
    if velho is None:
        criados.append(cm.Entrada(consolo.id, "Consolo", pavimento.id, len(pavimento.consolos), consolo))
        nome = f"Criar {consolo.nome}"
    else:
        campos = ("nome", "familia_id", "rebaixo", "afastamento", "posicao")
        alterados += cm.alterar(edificio, consolo.id, **{c: getattr(consolo, c) for c in campos}).alterados
        nome = f"Alterar {consolo.nome}"
    return cm.Diferenca(nome, edificio.id, criados=tuple(criados), alterados=tuple(alterados))
