"""Macros de ligação metálica na vista de trabalho (MET.28, pedido do Eng. Rodrigo de 25/12/2026): escolher as peças, ver a chapa no painel e criar.

Como no Advance Steel, a ligação segue as peças que une e se muda pelo painel depois. Campo vazio é automático e mostra o valor adotado.
"""
from __future__ import annotations

import copy
from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QAction, QColor, QPainter, QPolygonF
from PySide6.QtWidgets import QLabel, QLineEdit, QPushButton, QSizePolicy, QSpinBox, QToolBar, QWidget

from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.unidades import formatar_numero
from estructo_ui.entrada import CampoNumerico
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone
from estructo_ui.vista_trabalho import macros as mc
from estructo_ui.vista_trabalho import quadro as qd

DESENHOS = {lgm.BASE: "ligacao_base", lgm.TOPO: "ligacao_topo", lgm.SIMPLES: "ligacao_simples", lgm.TALAS: "ligacao_talas",
            lgm.EMENDA_TOPO: "ligacao_emenda_topo", lgm.VIGA_SOLDADA: "ligacao_soldada",
            lgm.NO: "ligacao_no", lgm.ENRIJECEDORES: "ligacao_enrijecedores", lgm.SUPORTE: "ligacao_suporte_terca",
            lgm.SUPORTE_DA_LONGARINA: "ligacao_suporte_longarina"}
_JUNTAS = "Escolha a viga e o pilar ou a viga que a apoia. Uma janela no 3D pega várias de uma vez."
_EMENDA = "Escolha uma peça, para emendar no meio dela, ou duas alinhadas."
COMO = {lgm.BASE: "Escolha um ou mais pilares.", lgm.TOPO: _JUNTAS, lgm.SIMPLES: _JUNTAS, lgm.TALAS: _EMENDA, lgm.EMENDA_TOPO: _EMENDA, lgm.VIGA_SOLDADA: _JUNTAS,
        lgm.NO: "Escolha o pilar, a viga ou o banzo e as barras que chegam nele.",
        lgm.ENRIJECEDORES: "Escolha uma ou mais peças.",
        lgm.SUPORTE: "Escolha as terças. A macro acha as vigas e os banzos, ou usa só os que você também escolher.",
        lgm.SUPORTE_DA_LONGARINA: "Escolha as longarinas. A macro acha os pilares e montantes, ou usa só os que você também escolher."}
SEM_CHANFRO = {"chanfro_x": 0.0, "chanfro_y": None, "canto": 0.0}
NA_PREVIA = 20                    # ligações desenhadas antes de criar; as outras só entram na conta
INSTRUCAO = "Clique nas peças para pôr e tirar da ligação, e em Criar. Esc sai."


class DesenhoDaChapa(QWidget):
    """A chapa principal de frente, em escala, com os furos e o perfil atrás."""

    def __init__(self) -> None:
        super().__init__()
        self.vista = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(190)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(300, 190)

    def definir(self, vista) -> None:
        self.vista = vista
        self.setVisible(vista is not None)
        self.update()

    def paintEvent(self, _ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        if self.vista is not None:
            self._desenhar(p)
        p.end()

    def _desenhar(self, p) -> None:
        v, fm = self.vista, self.fontMetrics()
        xs, ys = zip(*v.contorno)
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        embaixo, ao_lado = fm.height() + 14, fm.horizontalAdvance("0000") + 14
        area = QRectF(8, fm.height() + 8, self.width() - ao_lado - 12, self.height() - embaixo - fm.height() - 12)
        k = min(area.width() / max(x1 - x0, 1.0), area.height() / max(y1 - y0, 1.0), 2.0)
        cx, cy, mx, my = area.center().x(), area.center().y(), (x0 + x1) / 2, (y0 + y1) / 2

        def t(x, y) -> QPointF:
            return QPointF(cx + (x - mx) * k, cy - (y - my) * k)
        p.setPen(QColor(CORES.texto_secundario))
        p.drawText(QPointF(8, fm.ascent() + 3), v.titulo)
        p.save()
        p.setClipRect(QRectF(0, fm.height() + 4, self.width(), self.height()))
        cor = QColor(CORES.ambar)
        p.setPen(qd._caneta(cor, 1.6))  # noqa: SLF001
        cor.setAlpha(36)
        p.setBrush(cor)
        p.drawPolygon(QPolygonF([t(*q) for q in v.contorno]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(qd._caneta(CORES.petroleo, 1.0, Qt.PenStyle.DashLine))  # noqa: SLF001
        for c in v.perfis:
            p.drawPolygon(QPolygonF([t(*q) for q in c]))
        p.setPen(qd._caneta(CORES.texto, 1.2))  # noqa: SLF001
        for x, y, d in v.furos:
            p.drawEllipse(t(x, y), max(d * k / 2, 1.5), max(d * k / 2, 1.5))
        p.restore()
        # as duas medidas da chapa, com o fundo limpo
        a, b, folga = t(x0, y0), t(x1, y1), 2
        for texto, x, y in ((formatar_numero(x1 - x0, 0), (a.x() + b.x()) / 2, a.y() + 5 + fm.height() / 2), (formatar_numero(y1 - y0, 0), None, (a.y() + b.y()) / 2)):
            largura = fm.horizontalAdvance(texto) + 2 * folga
            caixa = QRectF((x - largura / 2) if x is not None else b.x() + 5, y - fm.height() / 2, largura, fm.height())
            p.fillRect(caixa, QColor(CORES.fundo_vista))
            p.setPen(QColor(CORES.texto))
            p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)


class PainelLigacao(mc.PainelMacro):
    fonte, COMO = lgm, COMO
    AO_MUDAR = "Mude os valores e aplique. A ligação se refaz sozinha quando uma das peças muda."

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.desenho = DesenhoDaChapa()
        self.desenho.hide()
        self.avisos = QLabel(wordWrap=True)
        self.avisos.setStyleSheet("font-weight: 600")
        self.coluna.insertWidget(2, self.desenho)
        self.coluna.insertWidget(self.coluna.count() - 1, self.avisos)
        self.botao_chanfros = QPushButton("Levar os chanfros aos outros suportes", toolTip="Aplica este suporte e põe os mesmos chanfros nas nervuras dos outros")
        self.botao_chanfros.hide()
        self.coluna.insertWidget(self.coluna.count() - 1, self.botao_chanfros)
        self.botao_apagar.setToolTip("Apaga as chapas, os parafusos e as soldas da ligação. O perfil volta a ficar inteiro.")

    def abrir(self, tipo: str, conjunto=None) -> None:
        super().abrir(tipo, conjunto)
        self.botao_soltar.hide()                        # solta, a chapa ficaria com o perfil inteiro por cima
        self.mostrar_feito(None)

    def _campo(self, p) -> QWidget:
        campo = super()._campo(p)
        if isinstance(campo, (QSpinBox, QLineEdit)):
            campo.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if p.automatico and isinstance(campo, QSpinBox):
            campo.setSpecialValueText("auto")
        return campo

    def mostrar_feito(self, feito) -> None:
        """O desenho, os avisos e, nos campos vazios, o valor que a macro adotou."""
        auto = feito.auto if feito is not None else {}
        for p in lgm.PARAMETROS[self.tipo]:
            if not p.automatico:
                continue
            campo, valor = self.campos[p.chave], auto.get(p.chave)
            if isinstance(campo, QSpinBox):
                campo.setSpecialValueText(f"auto: {valor}" if valor else "auto")
            elif isinstance(campo, QLineEdit):
                campo.setPlaceholderText(f"auto: {valor}" if valor else "auto")
            elif isinstance(campo, CampoNumerico):
                campo.editor.setPlaceholderText(f"auto: {formatar_numero(valor, 0 if abs(valor - round(valor)) < 0.05 else 1)}" if valor is not None else "auto")
        self.botao_chanfros.setVisible(feito is not None and self.tipo in lgm.SUPORTES and not self.botao_apagar.isHidden()
                                       and self.valores()["nervura"] == lgm.COM_NERVURA)
        self.desenho.definir(feito.vista if feito is not None else None)
        self.avisos.setText("\n".join(feito.avisos) if feito is not None else "")
        self.avisos.setVisible(bool(self.avisos.text()))


class ModoLigacoes:
    """A parte da janela da vista de trabalho que cria e muda as ligações, no plano e no 3D."""

    def _barra_das_ligacoes(self, grupo) -> QToolBar:
        barra = QToolBar("Ligações")
        barra.setMovable(False)
        barra.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        for tipo in lgm.TIPOS:
            acao = grupo.addAction(QAction(icone(DESENHOS[tipo]), tipo, self, checkable=True, toolTip=f"{tipo}. {COMO[tipo]}"))
            acao.triggered.connect(lambda _=False, t=tipo: self.usar(t))
            barra.addAction(acao)
            self.acoes[tipo] = acao
        barra.addSeparator()
        for nome, texto, desenho, dica, funcao in (            # MET.29
                ("ligacoes_projeto", "Ligações do projeto", "ligacoes_projeto", "Os nós, os grupos sugeridos pelos esforços e o dimensionamento.",
                 lambda: self.ligacoes_do_projeto.abrir_lista()),
                ("importar_ligacoes", "Importar ligações", "importar_ligacoes", "Traz para o 3D as ligações e os suportes das terças que atendem.",
                 self.importar_ligacoes)):
            acao = QAction(icone(desenho), texto, self, toolTip=dica)
            acao.triggered.connect(lambda _=False, f=funcao: f())
            barra.addAction(acao)
            self.acoes[nome] = acao
        return barra

    def importar_ligacoes(self) -> bool:
        feito = self.ligacoes_do_projeto.importar()
        self.avisar(self.recusa())                          # a janela principal diz o que entrou e o que ficou de fora
        return feito

    def _montar_painel_da_ligacao(self) -> None:
        self.painel_ligacao = PainelLigacao()
        self.painel_ligacao.mudou.connect(self._atualizar_ligacao)
        self.painel_ligacao.aplicar.connect(self.aplicar_ligacao)
        self.painel_ligacao.apagar.connect(self.apagar_ligacao)
        self.painel_ligacao.botao_chanfros.clicked.connect(self.levar_chanfros)
        self.painel_ligacao.fechar.connect(lambda: (self.usar(qd.SELECIONAR), self._peca_clicada("", False)))
        self.painel_ligacao.hide()

    # --- a ferramenta -------------------------------------------------------------------------------------------------
    def _usar_ligacao(self, tipo: str) -> None:
        self.macro, self.tipo_da_macro = None, ""
        self.painel.hide()
        self.painel_pecas.hide()
        self.quadro.definir_ferramenta(qd.LIGACAO)
        self.quadro.marcados = []
        self.tipo_da_ligacao = tipo
        self.quadro_3d.nos_escolhidos = []
        self.acoes[tipo].setChecked(True)
        self.rotulo_instrucao.setText(INSTRUCAO)
        self.painel_ligacao.abrir(tipo)
        self.painel_ligacao.show()
        self.definir_selecao(self._que_ligam(self.selecao))
        self._mostrar_ou_nao_propriedades()
        self._atualizar_ligacao()

    def _largar_ligacao(self) -> None:
        if self.tipo_da_ligacao:
            self.painel_ligacao.guardados[self.tipo_da_ligacao] = self.painel_ligacao.valores()
        if self.tipo_da_ligacao or self.ligacao is not None:
            self.quadro_plano.previa = self.quadro_3d.previa = self.posicao.previa = []
            self.quadro.update()
        self.ligacao, self.tipo_da_ligacao = None, ""
        self.painel_ligacao.hide()

    def _que_ligam(self, ids) -> set[str]:
        todas = ps.pecas(self.edificio)
        return {i for i in ids if i in todas and todas[i][0] != ps.CHAPA}

    def _pecas_da_ligacao(self, ids, somando: bool) -> None:
        """O clique põe e tira; a janela do 3D só põe quando traz alguma nova."""
        novas = self._que_ligam(ids)
        if ids and not novas:
            self.avisar("Escolha perfis: pilares, vigas ou barras.")
            return
        if ids:
            self.definir_selecao(self.selecao - novas if novas <= self.selecao else self.selecao | novas)
        self._atualizar_ligacao()

    def _novas(self) -> list:
        from estructo.geometria.ligacoes_metalicas import candidatas
        return candidatas(self.edificio, self.tipo_da_ligacao, sorted(self.selecao), self.painel_ligacao.valores())

    def _diferenca_da_ligacao(self, no_maximo: int | None = None):
        """(diferença, avisos das que não couberam, quantas ao todo); `ComandoRecusado` com o motivo."""
        if not self.painel_ligacao.valido():
            raise cm.ComandoRecusado("corrija os valores marcados")
        if self.ligacao is not None:
            return lgm.lancar(self.edificio, replace(self.ligacao, parametros=self.painel_ligacao.valores())), [], 1
        novas = self._novas()
        if not novas:
            raise cm.ComandoRecusado("estas peças não formam esta ligação, ou já a têm" if self.selecao else "")
        fora: list[str] = []
        return lgm.lancar(self.edificio, novas[:no_maximo], puladas=fora), fora, len(novas)

    def _atualizar_ligacao(self) -> None:
        """O desenho, a prévia no edifício e a conta do que o painel vai criar."""
        if not self.tipo_da_ligacao and self.ligacao is None:
            return
        from estructo.geometria.ligacoes_metalicas import gerar
        painel, previa, feito, pode, texto = self.painel_ligacao, [], None, False, ""
        try:
            dif, fora, todas = self._diferenca_da_ligacao(NA_PREVIA)
            prontas = [e.objeto if e.objeto is not None else e.depois for e in (*dif.criados, *dif.alterados)]
            ligacoes = [o for o in prontas if isinstance(o, lgm.LigacaoMetalica)] or [self.ligacao]
            feito = gerar(self.edificio, copy.deepcopy(ligacoes[0]))
            pode = bool(dif.criados or dif.alterados or dif.apagados) and not dif.sem_mudanca
            if pode:
                previa = [(c.ponto(*a), c.ponto(*b)) for c in prontas if isinstance(c, ps.ChapaMetalica) for a, b in zip(c.contorno, [*c.contorno[1:], c.contorno[0]])]
            texto = _resumo(feito) if todas == 1 else f"{todas} ligações. A primeira tem {_resumo(feito)}"
            if fora:
                texto += f" {len(fora)} não couberam: {fora[0]}."
        except cm.ComandoRecusado as recusa:
            texto = str(recusa)[:1].upper() + str(recusa)[1:] + "." if str(recusa) else ""
        except lgm.LigacaoInvalida as erro:
            texto = f"{erro}."
        if self.ligacao is not None and self.ligacao.problema and feito is None:
            texto = f"Sem chapas agora: {self.ligacao.problema}."
        painel.mostrar_feito(feito)
        painel.resumo.setText(texto)
        painel.botao_aplicar.setEnabled(pode)
        self.quadro.previa = self.posicao.previa = previa
        self.quadro.update()
        self.posicao.update()

    # --- criar, mudar e apagar ----------------------------------------------------------------------------------------
    def aplicar_ligacao(self) -> bool:
        try:
            dif, fora, _todas = self._diferenca_da_ligacao()
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não feito: {recusa}." if str(recusa) else "Escolha as peças antes.")
            return False
        if not self.executor(dif):
            self.avisar(self.recusa() or "Não feito: o modelo recusou.")
            return False
        criando = self.ligacao is None
        ids = [e.id for e in dif.criados if e.tipo == "LigacaoMetalica"] if criando else [self.ligacao.id]
        if criando:
            self.painel_ligacao.guardados[self.tipo_da_ligacao] = self.painel_ligacao.valores()
            self.usar(qd.SELECIONAR)                        # criada, fica escolhida para ajustar
        self.recarregar()
        feitas = [x for x in self.edificio.ligacoes_metalicas if x.id in ids]
        if criando and len(feitas) > 1:
            self.avisar(f"{len(feitas)} ligações criadas." + (f" {len(fora)} não couberam: {fora[0]}." if fora else ""))
        elif feitas:
            self._mostrar_ligacao(feitas[0], escolher=criando)
            self.avisar(f"{feitas[0].nome} {'criada' if criando else 'refeita'}.")
        return True

    def _mostrar_ligacao(self, ligacao, escolher: bool = False) -> None:
        if ligacao is None and self.ligacao is None:
            return
        self.ligacao = ligacao
        self.painel_ligacao.setVisible(ligacao is not None)
        if ligacao is not None:
            self._parametros_vistos = dict(ligacao.parametros)
            self.painel_ligacao.abrir(ligacao.tipo, ligacao)
            if escolher:
                chapas = {c.id for c in self.edificio.chapas_metalicas}
                self.definir_selecao([i for i in ligacao.criadas.values() if i in chapas][:1])
                self.elementoClicado.emit("", True)
            self._atualizar_ligacao()
        else:
            self.quadro.previa = self.posicao.previa = []
            self.quadro.update()
        self._mostrar_ou_nao_propriedades()

    def _reler_ligacao(self) -> None:
        """Desfeita, refeita ou mudada noutra tela."""
        if self.tipo_da_ligacao:
            self._atualizar_ligacao()
        elif self.ligacao is not None:
            atual = next((x for x in self.edificio.ligacoes_metalicas if x.id == self.ligacao.id), None)
            if atual is None or atual.parametros != self._parametros_vistos:
                self._mostrar_ligacao(atual)
            else:
                self.ligacao = atual
                self._atualizar_ligacao()

    def levar_chanfros(self) -> bool:
        """Os chanfros do painel nas nervuras de todos os suportes de terça, num passo só."""
        v = self.painel_ligacao.valores()
        novos = {k: v[k] for k in ("chanfro_x", "chanfro_y", "canto")}
        fora: list[str] = []
        try:
            if not self.painel_ligacao.valido():
                raise cm.ComandoRecusado("corrija os valores marcados")
            outros = [replace(x, parametros={**x.parametros, **novos}) for x in self.edificio.ligacoes_metalicas
                      if x.id != self.ligacao.id and x.tipo == self.ligacao.tipo and x.parametros.get("nervura") == lgm.COM_NERVURA
                      and {k: x.parametros.get(k, p) for k, p in SEM_CHANFRO.items()} != novos]
            dif = lgm.lancar(self.edificio, [replace(self.ligacao, parametros=v), *outros], "Chanfrar as nervuras dos suportes", puladas=fora)
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não feito: {recusa}.")
            return False
        if not self.executor(dif):
            self.avisar(self.recusa() or "Não feito: o modelo recusou.")
            return False
        self.recarregar()
        self._mostrar_ligacao(next(x for x in self.edificio.ligacoes_metalicas if x.id == self.ligacao.id))
        n = len(outros) - len(fora)
        self.avisar(("Os outros suportes já tinham estes chanfros." if not outros else "Suporte refeito." if not n else f"Chanfros levados a {n} suporte{'s' if n != 1 else ''}.")
                    + (f" {len(fora)} não couberam: {fora[0]}." if fora else ""))
        return True

    def apagar_ligacao(self) -> None:
        if self.ligacao is not None and self.executor(cm.apagar(self.edificio, [self.ligacao.id])):
            self.avisar(f"{self.ligacao.nome} apagada.")
            self._mostrar_ligacao(None)
            self.recarregar()


def _resumo(feito) -> str:
    n = sum(len(g.lugares) for g in feito.parafusos.values())
    chumbador = any(g.chumbador for g in feito.parafusos.values())
    partes = [_conta(len(feito.chapas), "chapa", "chapas")]
    if n:
        partes.append(_conta(n, "chumbador", "chumbadores") if chumbador else _conta(n, "parafuso", "parafusos"))
    if feito.soldas:
        partes.append(_conta(len(feito.soldas), "solda", "soldas"))
    texto = ", ".join(partes[:-1]) + f" e {partes[-1]}" if len(partes) > 1 else partes[0]
    return texto + ("." if feito.soldas else ", sem solda.")


def _conta(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"
