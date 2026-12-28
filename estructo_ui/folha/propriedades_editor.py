"""Propriedades do objeto selecionado na barra lateral do editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026:
«selecionar um objeto mostra suas propriedades na barra lateral, podendo ser modificados de forma rápida»).

Um objeto selecionado: o tipo, o nível (o objeto do detalhe gerado fica no nível padrão, a troca só vale para o
desenhado à mão) e os campos do tipo:
- ferro: marca, bitola, quantidade (sem faixa) ou espaçamento (com faixa), pelo `editar_ferro`;
- texto, nota, chamada, tag: o texto e a altura; ângulo no texto;
- hachura: padrão, escala, ângulo, cor, transparência e fundo (os campos da hachura do modelador).
Cada campo aplica ao terminar a edição, por comando de documento (desfazer). Vários selecionados: a contagem e o
nível; com dois ou mais ferros, a bitola e a medida das dobras para todos (`editar_ferros`, 23/11/2026).
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QSpinBox,
    QWidget,
)

from estructo.desenho import comandos_documento as cd


def _nome_do_objeto(o) -> str:
    if o.ferro is not None:
        return f"Ferro N{o.ferro.marca}" if o.ferro.marca else "Ferro"
    if o.tabela is not None:
        return "Tabela de ferros"
    if o.anotacao is not None:
        return o.anotacao.tipo
    return o.primitiva.tipo if o.primitiva is not None else "Objeto"


def _ao_mudar(campo, aplicar) -> None:
    """`aplicar()` ao terminar de editar, só com valor novo: sair do campo sem mexer gravava o valor arredondado dele."""
    antes = [campo.value()]

    def terminou():
        if campo.value() != antes[0]:
            antes[0] = campo.value()
            aplicar()
    campo.editingFinished.connect(terminou)


class PainelPropriedades(QGroupBox):
    def __init__(self, vista, parent: QWidget | None = None) -> None:
        super().__init__("Propriedades", parent)
        self.setObjectName("propriedadesSelecionado")
        self.vista = vista
        self.form = QFormLayout(self)
        self.campos: dict = {}
        self._montando = False
        vista.selecaoMudou.connect(lambda _ids: self.atualizar())
        vista.documentoMudou.connect(self.atualizar)
        self.atualizar()

    # --- montagem
    def _limpar(self) -> None:
        """Tira os campos do formulário sem apagá-los na hora (13/12/2026, queda do programa no editor de documento):
        o painel se remonta dentro do sinal do próprio campo editado (editingFinished do texto da chamada,
        currentIndexChanged do nível); `removeRow` apagava esse campo enquanto o Qt ainda estava no sinal dele, e o
        programa fechava com violação de acesso no Qt6Core. Agora a linha sai do formulário e cada widget é escondido
        e apagado depois (deleteLater), quando o laço de eventos volta."""
        while self.form.rowCount():
            linha = self.form.takeRow(0)
            for item in (linha.labelItem, linha.fieldItem):
                widget = item.widget() if item is not None else None
                if widget is not None:
                    widget.hide()
                    widget.deleteLater()
        self.campos = {}

    def _selecionados(self) -> list:
        ids = set(self.vista.selecionados)
        return [o for o in self.vista.doc.objetos if o.id in ids]

    def atualizar(self) -> None:
        self._montando = True
        try:
            self._limpar()
            sel = self._selecionados()
            if not sel:
                self.form.addRow(QLabel("Nada selecionado"))
                return
            self.form.addRow("Objeto", QLabel(_nome_do_objeto(sel[0]) if len(sel) == 1 else f"{len(sel)} objetos"))
            self._nivel(sel)
            ferros = [o for o in sel if o.ferro is not None]
            if len(sel) > 1 and len(ferros) > 1:
                self._varios_ferros(ferros)
            if len(sel) == 1:
                o = sel[0]
                if o.ferro is not None:
                    self._ferro(o)
                elif o.anotacao is not None and o.anotacao.tipo == "Hachura":
                    self._hachura(o)
                elif o.anotacao is not None and o.anotacao.tipo in ("Texto", "Nota", "Chamada", "Tag", "Título"):
                    self._texto(o)
                else:
                    self._outro(o)
        finally:
            self._montando = False

    def _outro(self, o) -> None:
        """Os campos dos demais tipos (o editor das peças metálicas, MET.30)."""

    def _nivel(self, sel) -> None:
        doc = self.vista.doc
        combo = QComboBox()
        combo.setObjectName("propNivel")
        for n in doc.niveis:
            combo.addItem(f"{n.numero} — {n.nome}", n.numero)
        niveis = {o.nivel for o in sel}
        combo.setCurrentIndex(combo.findData(niveis.pop()) if len(niveis) == 1 else -1)    # níveis diferentes: em branco
        gerados = set((doc.aplicacao or {}).get("objetos") or ()) if isinstance(doc.aplicacao, dict) else set()
        if any(o.id in gerados for o in sel):              # nível padrão do detalhe gerado: fixo
            combo.setEnabled(False)
            combo.setToolTip("O objeto do detalhe gerado fica no nível padrão")
        combo.currentIndexChanged.connect(lambda _k: self._aplicar_nivel(combo.currentData()))
        self.form.addRow("Nível", combo)
        self.campos["nivel"] = combo

    def _ferro(self, o) -> None:
        from estructo.desenho.ferros import BITOLAS
        f = o.ferro
        if getattr(f, "origem", "") == "tqs":            # T.7: posição do TQS levada ao editor
            origem = QLabel("importado do TQS")
            origem.setObjectName("propOrigem")
            self.form.addRow("Origem", origem)
        marca = QSpinBox()
        marca.setObjectName("propMarca")
        marca.setRange(0, 999)
        marca.setValue(int(f.marca or 0))
        marca.editingFinished.connect(lambda: self._ferro_campo(o.id, marca=marca.value()))
        self.form.addRow("Posição N", marca)
        bitola = QComboBox()
        bitola.setObjectName("propBitola")
        for b in BITOLAS.get(f.aco, ()):
            bitola.addItem(f"ø {b:g}", float(b))
        bitola.setCurrentIndex(max(bitola.findData(float(f.bitola)), 0))
        bitola.currentIndexChanged.connect(lambda _k: self._forma_campo(o.id, bitola=bitola.currentData()))
        self.form.addRow("Bitola", bitola)
        self.campos.update(marca=marca, bitola=bitola)
        if f.faixa is None:
            qtd = QSpinBox()
            qtd.setObjectName("propQuantidade")
            qtd.setRange(1, 9999)
            qtd.setValue(int(f.quantidade))
            qtd.editingFinished.connect(lambda: self._ferro_campo(o.id, quantidade=qtd.value()))
            self.form.addRow("Quantidade", qtd)
            self.campos["quantidade"] = qtd
            # o «C/» do ferro sem faixa: é ele que vale ao pôr o ferro numa faixa (pedido de 23/11/2026 12h36)
            esp = QDoubleSpinBox()
            esp.setObjectName("propEspacamentoChamada")
            esp.setRange(0.0, 500.0)
            esp.setDecimals(1)
            esp.setSuffix(" cm")
            esp.setSpecialValueText("sem C/")
            esp.setValue(float(f.espacamento_chamada or 0.0) * 100.0)
            _ao_mudar(esp, lambda: self._ferro_campo(o.id, espacamento_chamada=(esp.value() / 100.0) or None))
            self.form.addRow("Espaçamento C/", esp)
            self.campos["espacamento_chamada"] = esp
        else:
            s = QDoubleSpinBox()
            s.setObjectName("propEspacamento")
            s.setRange(1.0, 500.0)
            s.setDecimals(1)
            s.setSuffix(" cm")
            s.setValue(float(f.faixa[2]) * 100.0)
            # um recalcula o outro (pedido do Eng. Rodrigo, 23/11/2026 19h38)
            s.editingFinished.connect(lambda: abs(s.value() / 100.0 - float(f.faixa[2])) > 1e-9 and self._comando(
                cd.espacamento_da_faixa, o.id, s.value() / 100.0))
            self.form.addRow("Espaçamento", s)
            self.campos["espacamento"] = s
            from estructo.desenho.ferro_desenho import faixa_de
            n = QSpinBox()
            n.setObjectName("propQuantidadeFaixa")
            n.setRange(1, 9999)
            n.setValue(int(faixa_de(f).quantidade))
            n.editingFinished.connect(lambda: n.value() != int(faixa_de(f).quantidade) and self._comando(
                cd.quantidade_da_faixa, o.id, n.value()))
            self.form.addRow("Quantidade", n)
            self.campos["quantidade_faixa"] = n
        if f.comprimento_cm:
            self.form.addRow("Comprimento", QLabel(f"C = {int(f.comprimento_cm)}"))

    def _varios_ferros(self, ferros) -> None:
        """Vários ferros (pedido do Eng. Rodrigo, 23/11/2026): a bitola e a medida das dobras das pontas valem para
        todos (`editar_ferros`); campo em branco = cada um fica com a sua."""
        from estructo.desenho.ferros import BITOLAS
        ids = [o.id for o in ferros]
        self.form.addRow("Ferros", QLabel(f"{len(ferros)} ferros"))
        bitola = QComboBox()
        bitola.setObjectName("propBitolaVarios")
        bitola.addItem("—", None)
        acos = {o.ferro.aco for o in ferros}
        for b in sorted({float(b) for a in acos for b in BITOLAS.get(a, ())}):
            bitola.addItem(f"ø {b:g}", b)
        iguais = {float(o.ferro.bitola) for o in ferros}
        if len(iguais) == 1:
            bitola.setCurrentIndex(max(bitola.findData(iguais.pop()), 0))
        bitola.currentIndexChanged.connect(
            lambda _k: bitola.currentData() is not None and self._varios(ids, bitola=bitola.currentData()))
        self.form.addRow("Bitola", bitola)
        dobra = QDoubleSpinBox()
        dobra.setObjectName("propDobrasVarios")
        dobra.setRange(0.0, 500.0)
        dobra.setDecimals(0)
        dobra.setSuffix(" cm")
        dobra.setSpecialValueText("—")
        medidas = set()
        from estructo.desenho import forma_ferro as ff
        for o in ferros:
            ts = {t.indice: t for t in ff.trechos(o.ferro)}
            medidas |= {round(ts[i].medida_cm) for i in cd.dobras_do_ferro(o.ferro)}
        dobra.setValue(float(medidas.pop()) if len(medidas) == 1 else 0.0)
        _ao_mudar(dobra, lambda: dobra.value() > 0 and self._varios(ids, dobra_cm=dobra.value()))
        self.form.addRow("Dobras", dobra)
        self.campos.update(bitola_varios=bitola, dobras_varios=dobra)

    def _varios(self, ids, **campos) -> None:
        if not self._montando:
            self.vista.comando_documento(cd.editar_ferros, ids, **campos)

    def _texto(self, o) -> None:
        a = o.anotacao
        texto = QLineEdit(a.texto)
        texto.setObjectName("propTexto")
        texto.editingFinished.connect(lambda: texto.text().strip() and self._anotacao(o.id, texto=texto.text()))
        self.form.addRow("Texto", texto)
        altura = QDoubleSpinBox()
        altura.setObjectName("propAltura")
        altura.setRange(0.5, 50.0)
        altura.setDecimals(2)
        altura.setSuffix(" mm")
        altura.setValue(float(a.altura_texto))
        _ao_mudar(altura, lambda: self._anotacao(o.id, altura_texto=altura.value()))
        self.form.addRow("Altura", altura)
        self.campos.update(texto=texto, altura=altura)

    def _hachura(self, o) -> None:
        from estructo.modelo.elementos import PADROES_HACHURA
        a = o.anotacao
        padrao = QComboBox()
        padrao.setObjectName("propPadrao")
        padrao.addItems(PADROES_HACHURA)
        padrao.setCurrentText(a.padrao_hachura)
        padrao.currentTextChanged.connect(lambda t: self._anotacao(o.id, padrao_hachura=t))
        self.form.addRow("Padrão", padrao)
        escala = QDoubleSpinBox()
        escala.setObjectName("propEscalaHachura")
        escala.setRange(0.05, 100.0)
        escala.setDecimals(2)
        escala.setValue(float(a.escala_hachura))
        _ao_mudar(escala, lambda: self._anotacao(o.id, escala_hachura=escala.value()))
        self.form.addRow("Escala", escala)
        angulo = QDoubleSpinBox()
        angulo.setObjectName("propAnguloHachura")
        angulo.setRange(-360.0, 360.0)
        angulo.setSuffix("°")
        angulo.setValue(float(a.angulo_hachura))
        _ao_mudar(angulo, lambda: self._anotacao(o.id, angulo_hachura=angulo.value()))
        self.form.addRow("Ângulo", angulo)
        cor = QLineEdit(a.cor)
        cor.setObjectName("propCor")
        cor.setPlaceholderText("cor do nível")
        cor.editingFinished.connect(lambda: self._anotacao(o.id, cor=cor.text().strip()))
        self.form.addRow("Cor", cor)
        transp = QSpinBox()
        transp.setObjectName("propTransparencia")
        transp.setRange(0, 100)
        transp.setSuffix(" %")
        transp.setValue(round((1.0 - float(a.opacidade)) * 100))
        _ao_mudar(transp, lambda: self._anotacao(o.id, opacidade=1.0 - transp.value() / 100.0))
        self.form.addRow("Transparência", transp)
        fundo = QLineEdit(a.fundo_hachura)
        fundo.setObjectName("propFundo")
        fundo.setPlaceholderText("sem fundo (#RRGGBB)")
        fundo.editingFinished.connect(lambda: self._anotacao(o.id, fundo_hachura=fundo.text().strip()))
        self.form.addRow("Fundo", fundo)
        self.campos.update(padrao=padrao, escala=escala, angulo=angulo, cor=cor, transparencia=transp, fundo=fundo)

    # --- aplicar
    def _aplicar_nivel(self, numero) -> None:
        if self._montando or numero is None:
            return
        if any(o.nivel != numero for o in self._selecionados()):
            self.vista.comando(cd.trocar_nivel, numero)

    def _ferro_campo(self, ident: str, **campos) -> None:
        if not self._montando:
            self.vista.comando_documento(cd.editar_ferro, ident, **campos)

    def _comando(self, comando, *args) -> None:
        if not self._montando:
            self.vista.comando_documento(comando, *args)

    def _forma_campo(self, ident: str, **campos) -> None:
        if not self._montando:
            self.vista.comando_documento(cd.editar_forma_ferro, ident, **campos)

    def _anotacao(self, ident: str, **campos) -> None:
        if not self._montando:
            self.vista.comando_documento(cd.editar_anotacao, ident, **campos)
