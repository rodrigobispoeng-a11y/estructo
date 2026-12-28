"""Criar a ligação clicando nas peças na ordem e apertando Enter, como no Advance Steel (MET.36, pedido do Eng. Rodrigo de 26/12/2026).

A linha de instrução e o painel dizem que peça falta, o desenho numera as clicadas e o Enter cria. «Ligar peças» escolhe a ligação pelas peças; as
macros de um tipo só seguem os mesmos passos. Vale para todas.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor

from estructo.aplicacoes import ligar_pecas as lp
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar
from estructo_ui.vista_trabalho import quadro as qd
from estructo_ui.vista_trabalho.enrijecer import PEDE

LIGAR = "ligar_pecas"
TEXTO, DICA = "Ligar peças", "Clique na primeira peça, na segunda e aperte Enter. O programa escolhe a ligação pelas peças, e você troca no painel."
ENTER = (Qt.Key.Key_Return, Qt.Key.Key_Enter)
LADO_PX = 18.0
EM_DESTAQUE = "font-weight: 600; padding: 4px 8px; color: {texto}; background: {fundo}; border-left: 3px solid {borda};"       # MET.38


def pintar_ordem(quadro, p, na_tela) -> None:
    """1, 2, 3 sobre as peças clicadas, onde o clique foi."""
    fonte, negrito = p.font(), p.font()
    negrito.setBold(True)
    p.setFont(negrito)
    for n, (_ident, ponto) in enumerate(quadro.ordem, 1):
        c = na_tela(ponto)
        r = QRectF(c.x() - LADO_PX / 2, c.y() - LADO_PX / 2, LADO_PX, LADO_PX)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(CORES.selecao_vista))
        p.drawEllipse(r)
        p.setPen(QColor(CORES.fundo_painel))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, str(n))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setFont(fonte)


def onde_clicou(quadro, ident: str, q) -> tuple | None:
    """O ponto do eixo da peça mais perto do clique `q`; sem clique, o meio dela. None na peça que o quadro não mostra."""
    achados = []
    for x in quadro.conteudo.pecas:                           # o pilar vem um por lance
        if x.peca.id != ident:
            continue
        pontos = [quadro.editor.na_tela(p) for p in x.peca.linha]              # os trechos do arco, na peça curva (AS.4f)
        perto = []
        for k, (a, b) in enumerate(zip(pontos, pontos[1:])):
            d = b - a
            n2 = d.x() ** 2 + d.y() ** 2
            t = min(1.0, max(0.0, ((q.x() - a.x()) * d.x() + (q.y() - a.y()) * d.y()) / n2)) if q is not None and n2 > 1.0 else 0.5
            c = a + d * t
            perto.append((math.hypot(c.x() - q.x(), c.y() - q.y()) if q is not None else 0.0, (k + t) / (len(pontos) - 1)))
        longe, t = min(perto) if q is not None else (0.0, 0.5)
        achados.append((longe, x.peca.em(min(0.97, max(0.03, t)))))
    return min(achados)[1] if achados else None


class ModoLigar:
    """A parte da janela da vista de trabalho que conduz os cliques."""

    def _montar_ligar(self) -> None:
        self.ligando = False                                  # «Ligar peças»: o tipo sai das peças
        self.novas: list = []                                 # as ligações que as peças clicadas formam
        self.ordem: list[str] = []                            # as peças, na ordem dos cliques
        self.opcoes_de_ligar: list[str] = []
        self.preferidas: dict[frozenset, str] = {}            # os tipos que servem → o último usado entre eles
        self.ultima_ligacao = LIGAR                           # a que o Enter repete
        self.painel_ligacao.tipoEscolhido.connect(self._trocar_tipo)

    def ligar_pecas(self) -> None:
        """A ferramenta «Ligar peças», com o que já estiver escolhido."""
        self._usar_ligacao(lgm.TOPO, ligando=True)

    # --- a ordem ------------------------------------------------------------------------------------------------------
    def _por_na_ordem(self) -> None:
        """A ordem dos cliques com a seleção de agora: sai a que foi tirada, a nova entra no fim."""
        if self.copia is not None or not self.tipo_da_ligacao:
            self.ordem = []
        else:
            self.ordem = [i for i in self.ordem if i in self.selecao]
            self.ordem += sorted(self.selecao - set(self.ordem))
        antes = dict(self.quadro.ordem)
        q = self.quadro.ultimo_clique
        pontos = [(i, antes.get(i) or onde_clicou(self.quadro, i, q)) for i in self.ordem] if len(self.ordem) <= 9 else []
        self.quadro.ordem = [(i, ponto) for i, ponto in pontos if ponto is not None]

    def _escolher_o_tipo(self) -> None:
        """Em «Ligar peças», a cada clique: o tipo mais usual para as peças, ou o último que se usou em peças assim."""
        if not self.ligando:
            return
        guardados = {**self.painel_ligacao.guardados, self.tipo_da_ligacao: self._valores_proprios()}
        self.opcoes_de_ligar = opcoes = lp.servem(self.edificio, self.ordem, guardados)
        if opcoes:
            tipo = self.preferidas.get(frozenset(opcoes), opcoes[0])
            if tipo != self.tipo_da_ligacao:
                self._por_o_tipo(tipo)
        self.painel_ligacao.mostrar_tipos(opcoes, self.tipo_da_ligacao, TEXTO)

    def _por_o_tipo(self, tipo: str) -> None:
        self.painel_ligacao.guardados[self.tipo_da_ligacao] = self._valores_proprios()
        self.tipo_da_ligacao = tipo
        self.painel_ligacao.abrir(tipo)
        self._comecar_na_biblioteca()

    def _trocar_tipo(self, tipo: str) -> None:
        """Escolhido na lista do painel: fica para as próximas peças assim."""
        if not self.ligando or tipo == self.tipo_da_ligacao:
            return
        self.preferidas[frozenset(self.opcoes_de_ligar)] = tipo
        self._por_o_tipo(tipo)
        self.painel_ligacao.mostrar_tipos(self.opcoes_de_ligar, tipo, TEXTO)
        self._atualizar_ligacao()

    # --- o que falta --------------------------------------------------------------------------------------------------
    def _falta(self) -> str:
        """A próxima peça a clicar; vazio quando o Enter já cria."""
        if self.ligando and self.opcoes_de_ligar and len(self.ordem) == 1:
            return ""                                         # o pilar sozinho: placa de base
        passos, k = self._passos(), len(self.ordem)
        return passos[k] if k < len(passos) else ""

    def _passos(self) -> tuple[str, ...]:
        if self.modelo is not None:                           # MET.38
            return tuple(p.texto for p in self.modelo.passos)
        return lp.passos("" if self.ligando else self.tipo_da_ligacao)

    def _porque_nao(self) -> str:
        return lp.porque_nao(self.edificio, self.tipo_da_ligacao, self.ordem)

    def _dizer_o_passo(self, novas) -> None:
        """A linha de instrução, como a linha de comando do Advance Steel."""
        if self.copia is not None or not self.tipo_da_ligacao:
            return
        titulo = TEXTO if self.ligando else self.modelo.titulo if self.modelo is not None else self.tipo_da_ligacao
        passos, k = self._passos(), len(self.ordem)
        todas, falta = ps.pecas(self.edificio), self._falta()
        nome = lambda i: todas[i][1].nome  # noqa: E731
        if self._no_ponto and not self.ordem:                 # MET.36b
            texto = PEDE[self.tipo_da_ligacao] if self.modelo is None else f"{falta}.{PEDE[self.tipo_da_ligacao].partition('.')[2]}"
        elif falta:
            ja = f"{nome(self.ordem[0])} é a 1ª. " if len(self.ordem) == 1 else ""
            depois = f" Depois, {passos[k + 1][0].lower()}{passos[k + 1][1:]}." if k + 1 < len(passos) else ""
            texto = f"{self.recusado + ' ' if self.recusado else ja}{falta}.{depois} Esc sai."
            if len(passos) > 1:
                titulo = f"{titulo} ({k + 1} de {len(passos)})"
        elif not novas:
            texto = "Clique de novo numa peça para tirá-la, ou noutra para somar. Esc sai."
        else:
            x, que = novas[0], self.tipo_da_ligacao[:1].lower() + self.tipo_da_ligacao[1:]
            if len(novas) > 1:
                quem = f"{len(novas)} ligações do tipo {que}"
            elif x.tipo in lgm.DE_PONTA:
                quem = f"{nome(x.pecas[0])} chega em {nome(x.pecas[1])}: {que}"
            else:
                quem = f"{' e '.join(nome(i) for i in x.pecas[:2]) if len(x.pecas) <= 2 else f'{len(x.pecas)} peças'}: {que}"
            texto = f"{quem}. Enter cria" + (", ou clique noutro ponto." if self.lugar is not None else ".")
            if self.ligando and len(self.ordem) == 1:
                texto = f"{quem}. Enter cria, ou clique na peça que chega."
            elif self.modelo is not None and self.modelo.mais:
                texto = f"{quem}. {self.modelo.mais}. Enter cria."
        self.instruir(f"{titulo}: {texto}" if texto[:len(titulo)] != titulo else texto)

    def instruir(self, texto: str) -> None:
        """A linha de instrução em destaque; em âmbar, quando o último clique não serviu."""
        self.rotulo_instrucao.setText(texto)
        em_ambar = bool(self.recusado)
        pintar(self.rotulo_instrucao, lambda: EM_DESTAQUE.format(texto=CORES.texto, fundo=CORES.ambar_fundo if em_ambar else CORES.hover_botao,
                                                                 borda=CORES.ambar if em_ambar else CORES.petroleo))

    # --- Enter --------------------------------------------------------------------------------------------------------
    def keyPressEvent(self, ev) -> None:  # noqa: N802
        """O Enter que nenhum campo quis: cria a ligação, aplica o que mudou no painel ou repete a última macro."""
        if ev.key() in ENTER and not ev.isAutoRepeat() and not self.coordenada.hasFocus() and self._enter():
            ev.accept()
            return
        super().keyPressEvent(ev)

    def _enter(self) -> bool:
        if self.soldando:                                     # MET.41
            return self._enter_da_solda()
        if self.tipo_da_ligacao:
            if self.painel_ligacao.botao_aplicar.isEnabled() and not (self.copia is None and self._falta()):
                self.aplicar_ligacao()
            else:
                self.avisar(f"{self._falta()}." if self.copia is None and self._falta() else self.painel_ligacao.resumo.text() or "Escolha as peças antes.")
            return True
        if self.modelo is not None and self.modelo.da_estrutura and not self.modelo.por_pontos:                    # AS.11b3: o guarda-corpo
            if self.painel.botao_aplicar.isEnabled():
                self.aplicar_macro()
            else:
                self.avisar(self.painel.resumo.text() or f"{self.modelo.passos[0].texto}.")
            return True
        if self.quadro.ferramenta != qd.SELECIONAR:
            return False
        if self.ligacao is not None and self.painel_ligacao.botao_aplicar.isEnabled():
            self.aplicar_ligacao()
            return True
        if not self.quadro.hasFocus():
            return False
        self.usar(self.ultima_ligacao)                        # como no CAD, o Enter repete o comando
        return True


