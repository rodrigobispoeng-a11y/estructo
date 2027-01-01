"""Mudar a ligação no próprio desenho (MET.36, pedido do Eng. Rodrigo de 26/12/2026): puxar a chapa pelas alças, clicar na cota e digitar, e somar ou
tirar linhas de parafusos com − e +. MET.36b: clicar na solda e mudar a perna, e ver em vermelho em que a ligação bate. Serve à vista plana e ao 3D.

`Editor` pinta sobre um dos quadros e capta o mouse dele; `ModoAlcas` é a parte da janela. As contas são de `aplicacoes.puxar_ligacao`, e o modelo só muda
ao soltar, pelo mesmo caminho do botão «Aplicar» do painel: um Ctrl+Z por gesto.
"""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPolygonF
from PySide6.QtWidgets import QLineEdit

from estructo.aplicacoes import caixa_da_ligacao as cx
from estructo.aplicacoes import choques_da_ligacao as ch
from estructo.aplicacoes import enrijecer_no_ponto as en
from estructo.aplicacoes import puxar_ligacao as px
from estructo.aplicacoes import soldas_no_desenho as sd
from estructo.geometria.no_do_banzo_u import com_elas, de_costas
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo.ligacoes_modelo import DE_PORTICO, LigacaoInvalida
from estructo.unidades import NumeroAmbiguo, formatar_numero, ler_numero
from estructo_ui.tema import CORES
from estructo_ui.vista_trabalho import quadro as qd

ALCA_PX, PEGA_PX = 6.0, 11.0
MINIMO_PX = 36.0                  # tamanho da chapa na tela a partir do qual as alças e as cotas aparecem
DE_LADO = 0.18                    # a medida que se vê menor do que isto do tamanho real não se puxa nem se lê
AFASTA_PX = 24.0                  # da borda à linha de cota
CAIXA_PX = 4.0                    # até onde o clique pega a aresta da caixa da ligação
BORDA_PX = (40, 16, -40, -16)      # onde o valor da cota já não cabe inteiro
SOLDA_PX, TRACO_PX = 5.0, 10.0    # até onde o clique pega a solda; entre os tracinhos dela
PERNA = "perna da solda"          # no lugar do parâmetro: qual deles manda, a janela descobre
SO_ESTA = "só esta solda"         # MET.36d: a perna muda só na solda escolhida, ou nas que dividem o parâmetro
PRENDE_PX = 9.0                   # da alça da posição à marca em que ela prende, como o cursor de «Enrijecedores»
DA_SOLDA = "Mude a perna da solda com − e +, ou clique no valor e digite. Vazio volta à automática. Esc larga a solda."
SEM_PERNA = "Solda de penetração: não tem perna para mudar. Esc larga a solda."
INSTRUCAO = "Puxe a chapa pelas alças ou clique numa cota para digitar. Clique num parafuso para mudar as distâncias, ou na solda para mudar a perna. Enter repete a ligação."


class _CampoDaCota(QLineEdit):
    """O valor digitado no lugar da cota: Enter aplica, Esc ou clique fora largam."""

    def __init__(self, pai, ao_dar) -> None:
        super().__init__(pai)
        self._ao_dar = ao_dar
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def keyPressEvent(self, ev) -> None:  # noqa: N802
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._ao_dar(self.text())                        # aceito aqui: o Enter não chega à janela
            return
        if ev.key() == Qt.Key.Key_Escape:
            self.hide()
            return
        super().keyPressEvent(ev)

    def focusOutEvent(self, ev) -> None:  # noqa: N802
        super().focusOutEvent(ev)
        self.hide()


class Editor(QObject):
    """`na_tela`: ponto do edifício → QPointF no quadro."""
    puxada = Signal(object, float)            # a alça e quantos mm andou desde que foi pega
    solta = Signal()
    digitada = Signal(object, str)            # a cota e o texto
    contagem = Signal(str, object)            # o parâmetro e o valor novo
    soldaClicada = Signal(object)
    caixaClicada = Signal(object, bool)       # MET.40: a caixa da ligação e se soma

    def __init__(self, quadro, na_tela) -> None:
        super().__init__(quadro)
        self.quadro, self.na_tela = quadro, na_tela
        self.edicao: px.Edicao | None = None
        self.peca: px.Alca | None = None                      # a alça na mão
        self.recusa = ""                                      # por que não anda mais
        self.esconde: frozenset[str] = frozenset()            # as peças do modelo que o arraste redesenha
        self.sob = None                                       # o que está debaixo do cursor
        self.campo = _CampoDaCota(quadro, self._digitou)
        self.campo.hide()
        self.soldas: list[sd.SoldaVista] = []                 # as da ligação aberta
        self.solda: sd.SoldaVista | None = None               # a escolhida
        self.da_solda = ""                                    # o que se diz dela
        self.caixas: list[cx.Caixa] = []                      # MET.40: das ligações escolhidas
        self.apontada: cx.Caixa | None = None                 # a da ligação sob o cursor
        self.achar_caixa = None                               # (projetar, q) → a caixa sob o cursor; a janela preenche
        self.so_esta: bool | None = None                      # a caixa «Só esta»; None quando não há outra que mude junto
        self.prende: en.Prende | None = None                  # as marcas em que a alça na mão prende
        self.presa: en.Marca | None = None                    # em qual delas está
        self.choques: list[ch.Choque] = []
        self.batem: list = []                                 # as chapas da ligação que estão neles
        self.fantasma = None                                  # o que o clique vai pôr: (linhas, ponto, texto)
        self._cota = None
        self._de = self._onde = QPointF()
        self._alcas: list[tuple[QPointF, px.Alca]] = []
        self._cotas: list[tuple[QRectF, px.Medida]] = []
        self._botoes: list[tuple[QRectF, str, int]] = []

    def definir(self, edicao: px.Edicao | None, soldas=(), solda: sd.SoldaVista | None = None, da_solda: str = "", so_esta: bool | None = None) -> None:
        self.so_esta = so_esta
        self.edicao, self.soldas, self.solda, self.da_solda = edicao, list(soldas), solda, da_solda
        if edicao is None:
            self.largar()
        self.sob = None
        self._alcas, self._cotas, self._botoes = [], [], []
        self.quadro.update()

    def largar(self) -> bool:
        """Esc: larga o campo aberto ou a alça na mão. False quando não havia nenhum."""
        havia = self.campo.isVisible() or self.peca is not None
        self.campo.hide()
        self.peca, self.recusa, self.esconde = None, "", frozenset()
        self.prende = self.presa = None
        return havia

    # --- mouse --------------------------------------------------------------------------------------------------------
    def _debaixo(self, q: QPointF):
        for r, chave, n in self._botoes:
            if r.contains(q):
                return "botao", chave, n
        perto = min(((math.dist(q.toTuple(), c.toTuple()), k) for k, (c, _a) in enumerate(self._alcas)), default=None)
        if perto is not None and perto[0] <= PEGA_PX:
            return "alca", self._alcas[perto[1]][1]
        for r, m in self._cotas:
            if m.chave and r.adjusted(-3, -3, 3, 3).contains(q):
                return "cota", m, r
        s = sd.perto(self.soldas, lambda c: self.na_tela(c).toTuple(), q.toTuple(), SOLDA_PX) if self._cabe_solda() else None
        if s is not None:
            return "solda", s
        c = cx.no_ponto(self._caixas_a_vista(), lambda c: self.na_tela(c).toTuple(), q.toTuple(), CAIXA_PX) if self._cabe_caixa() else None
        return ("caixa", c) if c is not None else None

    def _caixas_a_vista(self) -> list[cx.Caixa]:
        a = self.apontada
        return self.caixas if a is None or a in self.caixas or not self._cabe_caixa() else [*self.caixas, a]

    def apontar_caixa(self, q: QPointF | None) -> None:
        """MET.40: o mouse sobre a ligação mostra a caixa dela."""
        achada = self.achar_caixa(self._projetar, q.toTuple()) if q is not None and self.achar_caixa is not None and self._cabe_caixa() else None
        if achada != self.apontada:
            self.apontada = achada
            self.quadro.update()

    def _projetar(self, pontos):
        """Muitos pontos de uma vez: nas vistas de trabalho a projeção é afim."""
        o, *eixos = np.array([self.na_tela(p).toTuple() for p in ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))])
        return o + pontos @ (np.array(eixos) - o)

    def _cabe_caixa(self) -> bool:
        """Com a ponta de um perfil na mão, o clique é o destino dela."""
        return self.quadro.ferramenta == qd.SELECIONAR and self.peca is None and self.quadro.alca is None

    def _cabe_solda(self) -> bool:
        """De longe a ligação é um borrão, e o clique ali é do perfil."""
        return bool(self.soldas) and self.peca is None and self.aparece(self.soldas)

    def aparece(self, soldas) -> bool:
        return max(self._na_tela([q for s in soldas for r in s.linhas for q in r]).boundingRect().size().toTuple()) >= MINIMO_PX

    def apertar(self, ev) -> bool:
        """O clique que é da edição não escolhe peça."""
        if ev.button() != Qt.MouseButton.LeftButton:
            return False
        achado = self._debaixo(ev.position())
        if achado is None:
            self.campo.hide()
            return False
        if achado[0] == "botao":
            self.contagem.emit(achado[1], achado[2])
        elif achado[0] == "alca":
            self.peca, self._de = achado[1], ev.position()
        elif achado[0] == "solda":
            self.soldaClicada.emit(achado[1])
        elif achado[0] == "caixa":
            self.caixaClicada.emit(achado[1], bool(ev.modifiers() & Qt.KeyboardModifier.ControlModifier))
        else:
            self.abrir_campo(achado[1], achado[2])
        return True

    def mover(self, ev) -> bool:
        if self.peca is not None:
            self.puxada.emit(self.peca, self._andou(ev.position()))
            return True
        self.apontar_caixa(ev.position())
        self._onde, sob = ev.position(), self._debaixo(ev.position())
        if (sob is None) != (self.sob is None) or sob is not None and sob[:2] != self.sob[:2]:
            self.sob = sob
            forma = {"alca": Qt.CursorShape.SizeAllCursor, "cota": Qt.CursorShape.IBeamCursor, "botao": Qt.CursorShape.PointingHandCursor,
                     "solda": Qt.CursorShape.PointingHandCursor, "caixa": Qt.CursorShape.PointingHandCursor}
            self.quadro.setCursor(forma[sob[0]] if sob else Qt.CursorShape.ArrowCursor)
            self.quadro.update()
        return False

    def soltar(self, ev) -> bool:
        if self.peca is None or ev.button() != Qt.MouseButton.LeftButton:
            return False
        self.solta.emit()
        self.largar()
        return True

    def _andou(self, q: QPointF) -> float:
        """mm ao longo da direção da alça."""
        a = self.na_tela(self.peca.ponto)
        d = self.na_tela(tuple(p + c for p, c in zip(self.peca.ponto, self.peca.direcao))) - a
        n2 = d.x() ** 2 + d.y() ** 2
        m = q - self._de
        return 1000.0 * (m.x() * d.x() + m.y() * d.y()) / n2 if n2 > 1e-9 else 0.0

    def abrir_campo(self, medida: px.Medida, r: QRectF) -> None:
        self._cota = medida
        self.campo.setText(_mm(medida.valor).replace(".", ""))     # sem o ponto de milhar, que se leria como vírgula
        self.campo.setPlaceholderText("auto" if medida.chave == PERNA else "")
        c = r.center()
        self.campo.setGeometry(round(c.x() - 34), round(c.y() - 13), 68, 26)
        self.campo.setToolTip(f"{medida.rotulo} (mm)")
        self.campo.show()
        self.campo.raise_()
        self.campo.setFocus()
        self.campo.selectAll()

    def _digitou(self, texto: str) -> None:
        medida = self._cota
        self.campo.hide()
        self.quadro.setFocus()
        self.digitada.emit(medida, texto)

    # --- desenho ------------------------------------------------------------------------------------------------------
    def _na_tela(self, pontos) -> QPolygonF:
        return QPolygonF([self.na_tela(q) for q in pontos])

    def pintar(self, p) -> None:
        self._alcas, self._cotas, self._botoes, self._ocupados = [], [], [], []
        p.setPen(qd._caneta(CORES.caixa_ligacao, 1.4))  # noqa: SLF001
        for a, b in (r for c in self._caixas_a_vista() if self.peca is None for r in c.arestas):       # na alça, a ligação está mudando de tamanho
            p.drawLine(self.na_tela(a), self.na_tela(b))
        if self._cabe_solda():
            self._soldas(p)
        if self.edicao is not None:
            self._edicao(p, self.edicao)
        self._choques(p)
        if self.solda is not None:
            self._perna(p, self.solda)
        if self.fantasma is not None:
            linhas, ponto, texto = self.fantasma
            p.setPen(qd._caneta(CORES.ambar, 1.8))  # noqa: SLF001
            for a, b in linhas:
                p.drawLine(self.na_tela(a), self.na_tela(b))
            self._rotulo(p, self.na_tela(ponto), texto)

    def _rotulo(self, p, q: QPointF, texto: str) -> None:
        """Ao lado de `q`, sem sair do quadro."""
        largura = p.fontMetrics().horizontalAdvance(texto) + 12
        onde = QPointF(min(q.x() + 18, self.quadro.width() - largura - 6), q.y() + 16 if q.y() + 44 < self.quadro.height() else q.y() - 40)
        qd.QuadroVista._etiqueta(self.quadro, p, onde, texto)  # noqa: SLF001

    def _soldas(self, p) -> None:
        """O cordão com os tracinhos da solda; a escolhida e a que está debaixo do cursor, na cor da seleção."""
        sob = self.sob[1] if self.sob is not None and self.sob[0] == "solda" else None
        for s in sorted(self.soldas, key=lambda s: s in (sob, self.solda)):
            viva = s in (sob, self.solda)
            p.setPen(qd._caneta(CORES.selecao_vista if viva else CORES.petroleo, 2.6 if viva else 1.4))  # noqa: SLF001
            for r in s.linhas:
                a, b = map(self.na_tela, r)
                p.drawLine(a, b)
                d = b - a
                n = math.hypot(d.x(), d.y())
                if n < TRACO_PX:
                    continue
                d /= n
                t = (d + QPointF(-d.y(), d.x())) * 3.0
                for k in range(1, int(n / TRACO_PX) + 1):
                    c = a + d * (k * TRACO_PX - TRACO_PX / 2)
                    p.drawLine(c - t, c + t)
        if sob is not None and sob != self.solda:
            que = f"filete de {_mm(sob.perna)} mm" if sob.filete else sob.tipo.lower()
            self._rotulo(p, self._onde, f"{sob.nome}: {que}")

    def _perna(self, p, s: sd.SoldaVista) -> None:
        """«Perna − 6 +» embaixo da solda, com o que o valor é."""
        caixa = self._na_tela([q for r in s.linhas for q in r]).boundingRect()
        if s.filete:
            opcoes = tuple(sorted({*(float(k) for k in range(int(sd.MENOR), int(sd.MAIOR) + 1)), s.perna}))
            r = self._contagens(p, [px.Contagem(PERNA, "Perna", s.perna, opcoes)], caixa)
            if self.so_esta is not None:
                r = r.united(self._caixa_so_esta(p, r))
        else:
            r = QRectF(caixa.center().x(), caixa.bottom() + 6, 0, 0)
        if self.da_solda:
            qd.QuadroVista._etiqueta(self.quadro, p, QPointF(max(6.0, min(r.left(), self.quadro.width() - p.fontMetrics().horizontalAdvance(self.da_solda) - 18)), r.bottom() + 5), self.da_solda)  # noqa: SLF001

    def _caixa_so_esta(self, p, r: QRectF) -> QRectF:
        """«☐ Só esta», ao lado da perna."""
        largura = p.fontMetrics().horizontalAdvance("Só esta") + 38
        x = r.right() + 4 if r.right() + 4 + largura <= self.quadro.width() - 6 else r.left() - 4 - largura
        fora = QRectF(x, r.top(), largura, r.height())
        viva = self.sob is not None and self.sob[:2] == ("botao", SO_ESTA)
        p.setPen(qd._caneta(CORES.selecao_vista if viva else CORES.borda_forte, 1.0))  # noqa: SLF001
        p.setBrush(QColor(CORES.fundo_painel))
        p.drawRoundedRect(fora, 4, 4)
        marca = QRectF(x + 9, r.center().y() - 6.5, 13, 13)
        p.setPen(qd._caneta(CORES.petroleo if self.so_esta else CORES.borda_forte, 1.4))  # noqa: SLF001
        p.setBrush(QColor(CORES.petroleo) if self.so_esta else Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(marca, 2, 2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if self.so_esta:
            p.setPen(qd._caneta(CORES.fundo_painel, 1.8))  # noqa: SLF001
            p.drawPolyline(QPolygonF([marca.topLeft() + QPointF(a, b) for a, b in ((3, 7), (5.5, 9.5), (10, 4))]))
        p.setPen(QColor(CORES.texto))
        p.drawText(fora.adjusted(27, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "Só esta")
        self._botoes.append((fora, SO_ESTA, not self.so_esta))
        return fora

    def _choques(self, p) -> None:
        """Em vermelho, a parte em comum e as chapas da ligação que batem."""
        if not self.choques:
            return
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(qd._caneta(CORES.vermelho, 1.4))  # noqa: SLF001
        for c in self.batem:
            for z in c.faixa:
                p.drawPolygon(self._na_tela(c.ponto(*q, z) for q in c.contorno))
        p.setPen(qd._caneta(CORES.vermelho, 2.4))  # noqa: SLF001
        for c in self.choques:
            for a, b in c.linhas:
                p.drawLine(self.na_tela(a), self.na_tela(b))
        if self.peca is None and self.solda is None:          # na alça, quem diz é o rótulo dela
            self._rotulo(p, self.na_tela(self.choques[0].ponto), f"Choca com {ch.nomes(self.choques)}")

    def _edicao(self, p, ed: px.Edicao) -> None:
        chapa = ed.feito.chapas.get(ed.peca)
        chapa = px.face(chapa) if chapa is not None else px.chapa_dos_parafusos(ed)
        if chapa is None:
            return
        if self.peca is not None:
            self._novas(p, ed)
        contorno = self._na_tela(chapa.ponto(*q) for q in chapa.contorno)
        caixa = contorno.boundingRect()
        if max(caixa.width(), caixa.height()) < MINIMO_PX:
            return
        cor = QColor(CORES.selecao_vista)
        if ed.peca in ed.feito.chapas:
            fundo = QColor(cor)
            fundo.setAlpha(46)
            p.setPen(qd._caneta(cor, 1.8))  # noqa: SLF001
            p.setBrush(fundo)
            p.drawPolygon(contorno)
            p.setBrush(Qt.BrushStyle.NoBrush)
        for m in ed.medidas:
            self._cota_na_tela(p, m, caixa)
        if self.prende is not None:
            self._marcas(p)
        for a in ed.alcas:
            self._alca_na_tela(p, a)
        if ed.contagens:
            self._contagens(p, ed.contagens, caixa)

    def _novas(self, p, ed) -> None:
        """Durante o arraste, as chapas e os parafusos como vão ficar."""
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(qd._caneta(CORES.ambar, 1.2))  # noqa: SLF001
        for c in (q for x in ed.feito.chapas.values() for q in (px.abas(x) or [x])):
            for z in c.faixa:
                p.drawPolygon(self._na_tela(c.ponto(*q, z) for q in c.contorno))
        p.setPen(qd._caneta(CORES.texto, 1.4))  # noqa: SLF001
        for g in ed.feito.parafusos.values():
            for roda in px.rodas(g):
                p.drawPolygon(self._na_tela(roda))

    def _marcas(self, p) -> None:
        """Com a alça da posição na mão, um losango em cada lugar em que ela prende; cheio, aquele em que está."""
        for ponto, marca in self.prende.marcas():
            q, r = self.na_tela(ponto), 6.0 if marca == self.presa else 4.5
            p.setPen(qd._caneta(CORES.ambar, 1.6))  # noqa: SLF001
            p.setBrush(QColor(CORES.ambar) if marca == self.presa else QColor(CORES.fundo_painel))
            p.drawPolygon(QPolygonF([q + QPointF(0, -r), q + QPointF(r, 0), q + QPointF(0, r), q + QPointF(-r, 0)]))
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _alca_na_tela(self, p, a: px.Alca) -> None:
        q = self.na_tela(a.ponto)
        d = self.na_tela(tuple(c + 0.1 * e for c, e in zip(a.ponto, a.direcao))) - q
        n = math.hypot(d.x(), d.y())
        if n < DE_LADO * 0.1 * self._por_metro():
            return
        d /= n
        na_mao = self.peca is not None and a.chave == self.peca.chave and sum(p * q for p, q in zip(a.direcao, self.peca.direcao)) > 0.999
        viva = na_mao or self.sob is not None and self.sob[0] == "alca" and self.sob[1] == a
        cor = QColor(CORES.selecao_vista if viva else CORES.texto)
        p.setPen(qd._caneta(cor, 1.4))  # noqa: SLF001
        p.setBrush(cor)
        for s in (1, -1):                                     # as duas setinhas, para onde se puxa
            ponta, base = q + d * (s * (ALCA_PX + 8)), q + d * (s * (ALCA_PX + 3))
            lado = QPointF(-d.y(), d.x()) * 4
            p.drawPolygon(QPolygonF([ponta, base + lado, base - lado]))
        p.setBrush(QColor(CORES.selecao_vista if viva else CORES.fundo_painel))
        p.drawEllipse(q, ALCA_PX, ALCA_PX)
        p.setBrush(Qt.BrushStyle.NoBrush)
        self._alcas.append((q, a))
        if viva:
            valor = str(int(a.valor)) if a.inteiro else f"{_mm(a.valor)} mm"
            texto = f"{a.rotulo}: {valor}" + (f", {self.presa.nome}" if na_mao and self.presa else "") + (f". Não passa: {self.recusa}" if na_mao and self.recusa else "")
            if na_mao and self.choques:
                texto += f". Choca com {ch.nomes(self.choques)}"
            self._rotulo(p, q, texto)

    def _por_metro(self) -> float:
        """Pixels por metro de uma medida vista de frente."""
        camera = getattr(self.quadro, "camera", None)
        return camera.escala if camera is not None else self.quadro._escala  # noqa: SLF001

    def _cota_na_tela(self, p, m: px.Medida, caixa: QRectF) -> None:
        a, b = self.na_tela(m.a), self.na_tela(m.b)
        real = math.dist(m.a, m.b) * self._por_metro()
        d = b - a
        n = math.hypot(d.x(), d.y())
        for fora in (m.fora, m.outra or m.fora):
            f = self.na_tela(tuple(c + 0.1 * e for c, e in zip(m.a, fora))) - a
            nf = math.hypot(f.x(), f.y())
            if nf >= DE_LADO * 0.1 * self._por_metro():
                break
        if real < 1e-6 or n < DE_LADO * real or nf < DE_LADO * 0.1 * self._por_metro():
            return                                            # a chapa está de lado: vire a vista
        f /= nf
        a2, b2 = a + f * AFASTA_PX, b + f * AFASTA_PX
        cor = QColor(CORES.petroleo if m.chave else CORES.texto_secundario)
        p.setPen(qd._caneta(cor, 1.0))  # noqa: SLF001
        for u, v in ((a, a2), (b, b2)):
            p.drawLine(u + f * 3, v + f * 4)
        p.drawLine(a2, b2)
        t = d / n * 4 + f * 4
        for u in (a2, b2):                                    # o traço a 45° das cotas de estrutura
            p.drawLine(u - t, u + t)
        tela = QRectF(self.quadro.rect())
        visto = _no_quadro(a2, b2, tela.adjusted(*BORDA_PX)) or _no_quadro(a2, b2, tela)
        if visto is None:
            return
        fm, texto = p.fontMetrics(), _mm(m.valor)
        largura, altura = fm.horizontalAdvance(texto) + 12, fm.height() + 4
        meio, r = (visto[0] + visto[1]) / 2, QRectF()
        for k in range(12):                                   # as cotas curtas se empilham para fora em vez de se cobrirem
            c = meio + f * (18.0 * k)
            r = QRectF(c.x() - largura / 2, c.y() - altura / 2, largura, altura)
            if not any(r.intersects(o) for o in self._ocupados):
                break
        if k:
            p.drawLine(meio, r.center())
        self._ocupados.append(r)
        viva = self.sob is not None and self.sob[0] == "cota" and self.sob[1] == m
        if m.chave:
            p.setPen(qd._caneta(CORES.selecao_vista if viva else CORES.petroleo, 1.6 if viva else 1.0))  # noqa: SLF001
            p.setBrush(QColor(CORES.fundo_painel))
            p.drawRoundedRect(r, 3, 3)
            p.setBrush(Qt.BrushStyle.NoBrush)
            self._cotas.append((r, m))
        else:
            fundo = QColor(CORES.fundo_vista)
            fundo.setAlpha(220)
            p.fillRect(r, fundo)
        p.setPen(QColor(CORES.texto if m.chave else CORES.texto_secundario))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, texto)
        if viva and self.peca is None:
            qd.QuadroVista._etiqueta(self.quadro, p, QPointF(r.left(), r.bottom() + 6), m.rotulo)  # noqa: SLF001

    def _contagens(self, p, contagens, caixa: QRectF) -> QRectF:
        """«Linhas − 3 +   Colunas − 1 +» embaixo da chapa, e «Perna − 6 +» embaixo da solda. Devolve o retângulo."""
        fm = p.fontMetrics()
        larguras = [fm.horizontalAdvance(c.rotulo) + 3 * 24 + 18 for c in contagens]
        total, altura = sum(larguras) + 8, 28.0
        baixo = max([caixa.bottom(), *(r.bottom() for r in self._ocupados)])
        x = min(max(6.0, caixa.center().x() - total / 2), max(6.0, self.quadro.width() - total - 6))
        y = baixo + 26
        if y + altura > self.quadro.height() - 6:             # sem lugar embaixo, em cima
            y = max(6.0, min([caixa.top(), *(r.top() for r in self._ocupados)]) - 26 - altura)
        p.setPen(qd._caneta(CORES.borda_forte, 1.0))  # noqa: SLF001
        p.setBrush(QColor(CORES.fundo_painel))
        p.drawRoundedRect(QRectF(x, y, total, altura), 4, 4)
        tudo = QRectF(x, y, total, altura)
        x += 10
        for c, largura in zip(contagens, larguras):
            p.setPen(QColor(CORES.texto))
            nome = fm.horizontalAdvance(c.rotulo)
            p.drawText(QRectF(x, y, nome, altura), Qt.AlignmentFlag.AlignCenter, c.rotulo)
            onde = x + nome + 6
            k = c.opcoes.index(c.valor) if c.valor in c.opcoes else -1
            for sinal, passo in (("−", -1), (_mm(c.valor), 0), ("+", 1)):
                r = QRectF(onde, y + 3, 22, altura - 6)
                pode = passo and k >= 0 and 0 <= k + passo < len(c.opcoes)
                if passo:
                    viva = pode and self.sob is not None and self.sob[0] == "botao" and self.sob[1:] == (c.chave, c.opcoes[k + passo])
                    p.setPen(qd._caneta(CORES.selecao_vista if viva else CORES.borda_forte if pode else CORES.borda, 1.2))  # noqa: SLF001
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawRoundedRect(r, 3, 3)
                    if pode:
                        self._botoes.append((r, c.chave, c.opcoes[k + passo]))
                p.setPen(QColor(CORES.texto if pode or not passo else CORES.texto_secundario))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, sinal)
                if not passo and c.chave == PERNA:            # o valor se digita
                    p.setPen(qd._caneta(CORES.petroleo, 1.0))  # noqa: SLF001
                    p.drawLine(r.bottomLeft() + QPointF(2, -2), r.bottomRight() + QPointF(-2, -2))
                    self._cotas.append((r, px.Medida((), (), (), c.valor, "Perna do filete; vazio volta à automática", PERNA)))
                onde += 24
            x += largura
        return tudo


def _no_quadro(a: QPointF, b: QPointF, tela: QRectF) -> tuple[QPointF, QPointF] | None:
    """O trecho do segmento que se vê: a cota até o começo de uma peça comprida leva o valor no meio dele."""
    t0, t1, d = 0.0, 1.0, b - a
    for o, v, ini, fim in ((a.x(), d.x(), tela.left(), tela.right()), (a.y(), d.y(), tela.top(), tela.bottom())):
        if abs(v) < 1e-9:
            if not ini <= o <= fim:
                return None
            continue
        x, y = sorted(((ini - o) / v, (fim - o) / v))
        t0, t1 = max(t0, x), min(t1, y)
    return (a + d * t0, a + d * t1) if t0 < t1 else None


def _mm(v: float) -> str:
    return formatar_numero(v, 0 if abs(v - round(v)) < 0.05 else 1)


def chave_da_peca(ligacao, ident: str) -> str:
    return next((k for k, i in ligacao.criadas.items() if i == ident), "") if ligacao is not None else ""


class ModoAlcas:
    """A parte da janela da vista de trabalho que leva ao modelo o que se puxa e se digita no desenho."""

    def _montar_alcas(self) -> None:
        self.chave_editada = ""                               # a peça da ligação clicada: a chapa ou os parafusos
        self._ao_pegar = None                                 # a edição de quando a alça foi pega
        self._pedido = None                                   # a última posição da alça, à espera de vez
        self._vez = QTimer(self)
        self._vez.setSingleShot(True)
        self._vez.timeout.connect(self._refazer_o_arraste)
        self.so_esta_solda = False                            # MET.36d: a próxima perna vale só para a solda escolhida
        self.solda_escolhida = None                           # MET.36b: o par de peças, na ligação aberta; o id, na solda feita à mão
        self._soldas_da_ligacao = None
        self._todas_as_caixas = cx.SobOCursor()               # MET.40
        self._a_conferir = None                               # (ligação, o que ela gerou), à espera de vez para ver os choques
        self._vez_dos_choques = QTimer(self)
        self._vez_dos_choques.setSingleShot(True)
        self._vez_dos_choques.timeout.connect(self._ver_choques)
        for quadro in (self.quadro_plano, self.quadro_3d):
            quadro.editor.puxada.connect(self._alca_puxada)
            quadro.editor.solta.connect(self._alca_solta)
            quadro.editor.digitada.connect(self._cota_digitada)
            quadro.editor.contagem.connect(lambda chave, n: self._mudar_perna(n) if chave == PERNA else self._so_esta(n) if chave == SO_ESTA
                                            else self._mudar_no_desenho(chave, n))
            quadro.editor.soldaClicada.connect(self._escolher_solda)
            quadro.editor.caixaClicada.connect(self._escolher_pela_caixa)
            quadro.editor.achar_caixa = self._caixa_sob_o_cursor

    def _mostrar_alcas(self) -> None:
        """As alças e as cotas da peça clicada, com os valores do painel, e as soldas da ligação."""
        x, edicao, soldas, solda, texto, so_esta = self.ligacao, None, [], None, "", None
        self._mostrar_caixas()
        if x is not None and not self.painel_ligacao.so_do_lugar and self.painel_ligacao.valido():
            if self._soldas_da_ligacao is None:
                self._soldas_da_ligacao = sd.da_ligacao(self.edificio, x)
            soldas = self._soldas_da_ligacao
            solda = next((s for s in soldas if s.par == self.solda_escolhida), None)
            if solda is None:                                 # a que o Ctrl+Z levou
                self.solda_escolhida = None
            if solda is not None:
                texto, so_esta = self._sobre_a_solda(solda)
            elif self.chave_editada:
                edicao = px.abrir(self.edificio, x, self.painel_ligacao.valores(), self.chave_editada)
        elif x is None and self.solda_escolhida is not None:
            solda = next((s for s in sd.da_peca(self.edificio, self.solda_escolhida[0]) if s.id == self.solda_escolhida[1]), None)
            if solda is None:
                self.solda_escolhida = None
            soldas, texto = [solda] if solda is not None else [], self._sobre_a_solda(solda)[0] if solda is not None else ""
        if self.quadro.unifilar:                              # IU.EX3: a ligação não aparece; o painel dela continua
            edicao, soldas, solda, texto, so_esta = None, [], None, "", None
        self.quadro.editor.definir(edicao, soldas, solda, texto, so_esta)
        if self.quadro.ferramenta == qd.SELECIONAR and (x is not None or solda is not None):
            self.rotulo_instrucao.setText((DA_SOLDA if solda.filete else SEM_PERNA) if solda is not None else INSTRUCAO if edicao is not None else self._instrucao_de_escolher())

    # --- a caixa (MET.40) ---------------------------------------------------------------------------------------------
    def _mostrar_caixas(self) -> None:
        """A caixa cinza das ligações que têm alguma peça escolhida e da que está aberta no painel."""
        caixas = cx.das_pecas(self.edificio, self.selecao | ({self.ligacao.id} if self.ligacao is not None else set()))
        if self.layers is not None:                           # a ligação aberta no painel pode estar com as peças ocultas
            caixas = [c for c in caixas if not c.pecas or any(map(self.layers.visivel, c.pecas))]
        for quadro in (self.quadro_plano, self.quadro_3d):
            quadro.editor.caixas = [] if quadro.unifilar else caixas
        self.quadro.update()

    def _esquecer_caixas(self) -> None:
        self._todas_as_caixas.esquecer()
        for quadro in (self.quadro_plano, self.quadro_3d):
            quadro.editor.apontada = None

    def _caixa_sob_o_cursor(self, projetar, q) -> cx.Caixa | None:
        achadas = self._todas_as_caixas.achar(self.edificio, projetar, q, CAIXA_PX) if not self.quadro.unifilar else []
        if not achadas:
            return None
        c = self.quadro.conteudo
        a_vista = {p.peca.id for p in (c.detalhes if self.em_3d else c.pecas) if self.em_3d or p.situacao != "fora"}
        # a que só tem solda não tem peça que diga o pavimento: no plano, só aparece com ela aberta
        return next((x for x in achadas if not a_vista.isdisjoint(x.pecas) or self.em_3d and not x.pecas), None)

    def _escolher_pela_caixa(self, caixa, somando: bool) -> None:
        """O clique na caixa escolhe a ligação inteira."""
        self.solda_escolhida, self.chave_editada = None, ""
        self.definir_selecao(self.selecao | set(caixa.pecas) if somando else caixa.pecas)
        x = next((q for q in self.edificio.ligacoes_metalicas if q.id == caixa.ligacao), None)
        so_ela = self.selecao <= set(caixa.pecas)
        self._mostrar_ligacao(x if so_ela else None)
        if so_ela:
            self._mostrar_alcas()
        self.elementoClicado.emit("", False)

    # --- a solda ------------------------------------------------------------------------------------------------------
    def _escolher_solda(self, solda) -> None:
        self.solda_escolhida, self.so_esta_solda = solda.par if self.ligacao is not None else (solda.par[0], solda.id), False
        self._mostrar_alcas()

    def _largar_solda(self) -> bool:
        if self.solda_escolhida is None:
            return False
        self.solda_escolhida = None
        self._mostrar_alcas()
        return True

    def _solda_do_clique(self, idents):
        """A solda das peças clicadas no 3D em que o clique caiu, com a ligação dela (None na feita à mão). No plano, as soldas de todas as alturas caem
        sobre o pilar, e o clique é dele."""
        q, self.quadro.ultimo_clique = self.quadro.ultimo_clique, None
        if q is None or not idents or not self.em_3d or not self.quadro._com_corpo:  # noqa: SLF001
            return None, None
        onde = (lambda c: self.quadro.editor.na_tela(c).toTuple()), q.toTuple(), SOLDA_PX
        soldas = {s.par: s for i in idents for s in sd.da_peca(self.edificio, i, onde)}.values()
        s = sd.perto([s for s in soldas if self.quadro.editor.aparece([s])], *onde)
        return s, next((x for x in self.edificio.ligacoes_metalicas if s is not None and s.id in x.criadas.values()), None)

    def _sobre_a_solda(self, s: sd.SoldaVista) -> tuple[str, bool | None]:
        """O que se diz dela e a caixa «Só esta»: None quando a perna já é de uma solda só."""
        if not s.filete:
            return f"{s.nome}: {s.tipo.lower()}, sem perna para mudar", None
        partes, x, so_esta = [], self.ligacao, None
        if x is not None:
            if sd.tem_propria(self.edificio, x, x.parametros, s):
                so_esta = True
                partes.append("perna própria, que não segue a das outras soldas")
            else:
                chave, outras = sd.quem_manda(self.edificio, x, s)
                if not chave:
                    return f"{s.nome}: a macro escolhe a perna", None
                so_esta = self.so_esta_solda if outras else None
                partes.append("automática" if x.parametros.get(chave) is None else "")
                partes.append("" if not outras else "a perna nova fica só nesta solda" if so_esta else
                              f"vale para mais {outras} {'solda' if outras == 1 else 'soldas'} da ligação")
            grupo = lgi.grupo_de(self.edificio, x.id)
            if grupo is not None and grupo.mestre.id == x.id:
                partes.append(f"muda também em {', '.join(q.nome for q in grupo.escravas)}" if len(grupo.escravas) <= 3 else f"muda também em {len(grupo.escravas)} escravas")
        if s.curta:
            partes.append(f"abaixo da mínima de {_mm(s.minima)} mm (NBR 8800, 6.2.6.2.1)")
        return f"{s.nome}: " + (", ".join(q for q in partes if q) or f"mínima de {_mm(s.minima)} mm"), so_esta

    def _so_esta(self, ligada: bool) -> None:
        """A caixa «Só esta». Desligada na solda que já tem perna própria, ela volta a seguir as outras."""
        s, valores = self.quadro.editor.solda, self.painel_ligacao.valores()
        try:
            novos = sd.sem_a_propria(self.edificio, self.ligacao, valores, s) if not ligada and sd.tem_propria(self.edificio, self.ligacao, valores, s) else None
        except LigacaoInvalida as erro:                       # o campo do painel pela metade
            self.avisar(f"Não feito: {erro}.")
            return
        self.so_esta_solda = ligada
        if novos is not None:
            self._levar_ao_modelo(novos)
        else:
            self._mostrar_alcas()

    def _mudar_perna(self, valor: float | None) -> bool:
        s = self.quadro.editor.solda
        try:
            if self.ligacao is not None:
                return self._levar_ao_modelo(sd.com_perna(self.edificio, self.ligacao, self.painel_ligacao.valores(), s, valor, self.so_esta_solda))
            dif = sd.alterar_solta(self.edificio, s, valor)
        except (LigacaoInvalida, cm.ComandoRecusado) as erro:
            self.avisar(f"Não feito: {erro}.")
            return False
        if not self.executor(dif):
            self.avisar(self.recusa() or "Não feito: o modelo recusou.")
            return False
        self.recarregar()
        self._mostrar_alcas()
        self.avisar(f"{s.nome} com perna {'automática' if valor is None else f'de {_mm(valor)} mm'}.")
        return True

    # --- os choques ---------------------------------------------------------------------------------------------------
    def _pedir_choques(self, ligacao, feito) -> None:
        """Depois do desenho: a conta leva mais que a da chapa, e a alça não espera por ela."""
        self._a_conferir = (ligacao, feito) if ligacao is not None and feito is not None else None
        if self._a_conferir is None:
            self._vez_dos_choques.stop()
            self.quadro.editor.choques = []
        elif not self._vez_dos_choques.isActive():
            self._vez_dos_choques.start(0)

    def _ver_choques(self) -> None:
        if self._a_conferir is None:
            return
        (x, feito), self._a_conferir, editor = self._a_conferir, None, self.quadro.editor
        editor.choques = ch.da_ligacao(com_elas(self.edificio, de_costas(self.edificio, [x])), x, feito)
        editor.batem = [feito.chapas[k] for k in {k for c in editor.choques for k in c.chaves} if k in feito.chapas]
        self.quadro.update()

    # --- puxar --------------------------------------------------------------------------------------------------------
    def _alca_puxada(self, alca, mm: float) -> None:
        """Só a última posição conta: a ligação de pórtico leva mais para se refazer do que o mouse para andar."""
        if self._pedido is None:
            self._ao_pegar = self.quadro.editor.edicao
            self._valor_puxado = alca.valor
            self.quadro.editor.prende = en.prende_a_alca(self.edificio, self.ligacao, alca.ponto, alca.valor) if alca.chave == "posicao" else None
        self._pedido = alca, mm
        if not self._vez.isActive():
            self._vez.start(0)

    def _refazer_o_arraste(self) -> None:
        editor = self.quadro.editor
        if self._pedido is None or editor.peca is None:
            return
        alca, mm = self._pedido
        valor, presa = alca.puxada(mm), None
        if editor.prende is not None:                         # MET.36d: nos mesmos lugares em que o clique prende
            achado = editor.prende.em(alca.valor + mm * alca.ganho, 1000 * PRENDE_PX / editor._por_metro())  # noqa: SLF001
            valor, presa = achado if achado is not None else (valor, None)
        if presa != editor.presa:
            editor.presa = presa
            editor.quadro.update()
        if valor == self._valor_puxado:
            return
        self._valor_puxado = valor
        try:
            nova = px.mudar(self.edificio, self.ligacao, self._ao_pegar, alca.chave, valor)
        except LigacaoInvalida as erro:
            editor.recusa = str(erro)                         # fica no último que coube
            editor.quadro.update()
            return
        editor.recusa = ""
        if self.ligacao.tipo not in DE_PORTICO:
            px.completar(self.edificio, self.ligacao, nova)
        else:                                                 # 0,2 s: as cotas do joelho e da cumeeira voltam ao soltar
            nova.alcas = [px.andada(alca, float(nova.parametros[alca.chave]))]
        editor.esconde = frozenset(self.ligacao.criadas.values())
        editor.edicao = nova
        self._mostrar_ao_vivo(nova.feito)
        self.quadro.previa = self.posicao.previa = []
        self._pedir_choques(self.ligacao, nova.feito)
        editor.quadro.update()

    def _alca_solta(self) -> None:
        self._vez.stop()
        if self._pedido is None:                              # apertada e solta sem andar
            return
        self._refazer_o_arraste()
        nova, self._pedido = self.quadro.editor.edicao, None
        if nova is self._ao_pegar:
            return
        self._levar_ao_modelo(nova.parametros)

    def _largar_alca(self) -> bool:
        """Esc no meio do arraste ou com a cota aberta: nada muda."""
        na_mao = self.quadro.editor.peca is not None
        if not self.quadro.editor.largar():
            return False
        self._vez.stop()
        self._pedido = None
        if na_mao:
            self._atualizar_ligacao()                         # o painel, as alças e os choques de antes do arraste
        self.quadro.setFocus()
        self.quadro.update()
        return True

    # --- digitar ------------------------------------------------------------------------------------------------------
    def _cota_digitada(self, medida, texto: str) -> None:
        if medida.chave == PERNA and texto.strip().lower() in ("", "auto"):
            self._mudar_perna(None)
            return
        try:
            valor = ler_numero(texto.replace("mm", ""))
            if valor <= 0 and medida.chave not in ("sobra_cima", "sobra_baixo", "sobra_lado"):
                raise ValueError
        except NumeroAmbiguo as erro:
            self.avisar(str(erro))
            return
        except ValueError:
            self.avisar("Digite a medida em milímetros.")
            return
        if medida.chave == PERNA:                             # a automática digitada passa a ser dada
            self._mudar_perna(valor)
        elif abs(valor - medida.valor) > 0.01:
            self._mudar_no_desenho(medida.chave, valor, medida)

    def _mudar_no_desenho(self, chave: str, valor, medida=None) -> bool:
        try:
            nova = px.mudar(self.edificio, self.ligacao, self.quadro.editor.edicao, chave, valor, medida)
        except LigacaoInvalida as erro:
            self.avisar(f"Não feito: {erro}.")
            return False
        return self._levar_ao_modelo(nova.parametros)

    def _levar_ao_modelo(self, parametros: dict) -> bool:
        """Pelo painel, que fica com os mesmos valores."""
        self.painel_ligacao.levar(parametros)
        self._painel_mudou()
        if not self.painel_ligacao.botao_aplicar.isEnabled():
            return False
        feito = self.aplicar_ligacao()
        if not feito:                                         # o modelo recusou: o desenho volta ao que ele tem
            recado = self.statusBar().currentMessage()
            self._mostrar_ligacao(self.ligacao)
            self.avisar(recado)
        return feito
