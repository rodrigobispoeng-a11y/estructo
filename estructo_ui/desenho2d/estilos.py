"""Estilos e plotagem do núcleo 2D (P.1e2, ADR-0007): o esquema de plotagem com os três estados da vista
(modelador, verificação e fôrmas), as cores de tela pelo índice ACI e as penas impressas por nível, que a planta usa
desde a J.14b e as outras aplicações do editor passam a usar igual.

O nível é o que leva à cor e à pena (PLANEJAMENTO 13.5, arquivo único de conversão da F.5): na tela, a cor ACI do nível
(invertida no fundo claro, D-64); nas fôrmas (Ctrl+P), a cor e a espessura impressas do nível, em mm de papel na escala
da vista. O esquema e os parâmetros de visualização ficam no domínio (`estructo.desenho.esquema_plotagem` e
`parametros_visualizacao`); aqui fica o estado da vista e as canetas.

Ganchos da aplicação: `_sobreposicao_esquema()` (o esquema gravado; padrão: nenhum) e `_antes_de_plotar()` (o que
a aplicação faz ao entrar nas fôrmas, como largar o comando em curso).
"""
from __future__ import annotations

import dataclasses
import json

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QPen

from estructo import planta as pl
from estructo_ui.desenho2d.anotacoes import ESTILOS_HACHURA


class EstilosNucleo:
    """Mistura da vista base: precisa de `self.fundo_pintado()`, `self.escala_vista`, `self._escala`,
    `self.redesenhar()` e `self.canvas`."""

    def _sobreposicao_esquema(self) -> dict:
        """O esquema de plotagem gravado (sobreposição ao padrão do programa); sem nada, o padrão."""
        return {}

    def _antes_de_plotar(self) -> None:
        """Gancho: o que a aplicação faz ao entrar no estado de fôrmas (sem edição)."""

    def fundo_e_escuro(self) -> bool:
        return self.fundo_pintado().lightnessF() < 0.5

    # --- esquema de plotagem (J.14b, pedidos de 11/11/2026 00h57 e 01h06) --------------------------------------
    # três estados: modelador (edição), verificação (Ctrl+Shift+V: nós, eixos e apoios) e fôrmas (Ctrl+P: a planta
    # como sai impressa, fundo branco, sem grade, cada parte na pena impressa do seu nível, sem edição). Cores,
    # visibilidade, estilo e espessura de cada parte vêm do esquema do edifício (estructo.desenho.esquema_plotagem)
    estado_plotagem = "modelador"
    # pedidos de 11/11/2026 10h02 e 10h16: item → ligado (estructo.desenho.parametros_visualizacao); None = os itens
    # do estado. Trocar o estado volta a None
    parametros_visualizacao: dict | None = None
    # 21/11/2026 23h40: estilo de plotagem escolhido para esta planta; None = o da categoria do pavimento
    estilo_plotagem_escolhido: str | None = None
    _cache_esquema: tuple = (None, None)
    _esquema_conferido = False

    @property
    def modo_plotagem(self) -> bool:
        return self.estado_plotagem == "formas"

    def esquema(self):
        from estructo.desenho import esquema_plotagem as ep
        if self._esquema_conferido and self._cache_esquema[1] is not None:
            return self._cache_esquema[1]                # revisor J.14b: confere a sobreposição uma vez por desenho
        sobre = self._sobreposicao_esquema()
        chave = json.dumps(sobre, sort_keys=True, ensure_ascii=False)
        self._esquema_conferido = True
        if self._cache_esquema[0] != chave:
            try:
                esquema = ep.do_edificio(sobre)
            except ep.EsquemaInvalido:
                esquema = ep.padrao()                   # a validação do projeto acusa o erro
            self._cache_esquema = (chave, esquema)
        return self._cache_esquema[1]

    # IU.F90 (14/12/2026): as partes lidas pela figura que está sendo desenhada, com o resultado (parte → Propriedades);
    # None fora do desenho de uma figura. O redesenho por partes (MS.2) guarda e mantém a figura se elas não mudaram
    _partes_lidas: dict | None = None

    def parte(self, objeto: str, parte: str):
        """Propriedades da parte no estado atual da vista. Com parâmetros de visualização, o item da parte decide se
        ela aparece; ligada e oculta no estado, aparece com a aparência da verificação ou do modelador."""
        p = self._parte_da_vista(objeto, parte)
        lidas = self._partes_lidas
        if lidas is not None:
            lidas[(objeto, parte)] = p
        return p

    def _parte_da_vista(self, objeto: str, parte: str):
        esquema = self.esquema()
        p = esquema.propriedades(objeto, parte, self.estado_plotagem)
        if self.estado_plotagem == "formas":           # 21/11/2026 23h40: o estilo de plotagem da planta
            p = self._estilo_aplicado(p, objeto, parte)
        parametros = self.parametros_visualizacao
        if parametros is None:
            return p
        from estructo.desenho.parametros_visualizacao import ITEM_DA_PARTE
        item = ITEM_DA_PARTE.get((objeto, parte))
        if item is None or item not in parametros:
            return p
        if not parametros[item]:
            return dataclasses.replace(p, visivel=False) if p.visivel else p
        if p.visivel:
            return p
        for estado in ("verificacao", "modelador"):
            outra = esquema.propriedades(objeto, parte, estado)
            if outra.visivel:
                return outra
        return dataclasses.replace(p, visivel=True)

    def estilo_plotagem(self) -> str:
        """Nome do estilo de plotagem da planta: o escolhido, ou o da categoria do pavimento (dados do edifício)."""
        from estructo.desenho import estilos_plotagem as es
        dados = getattr(getattr(self, "edificio", None), "estilos_plotagem", None) or {}
        if self.estilo_plotagem_escolhido and es.existe(dados, self.estilo_plotagem_escolhido):
            return self.estilo_plotagem_escolhido
        ed = getattr(self, "edificio", None)
        pav = next((q for q in getattr(ed, "pavimentos", []) if q.id == getattr(self, "pavimento_ativo", None)), None)
        return es.da_categoria(dados, pav.tipo) if pav is not None else es.FORMAS

    def _estilo_aplicado(self, p, objeto: str, parte: str):
        from estructo.desenho import estilos_plotagem as es
        dados = getattr(getattr(self, "edificio", None), "estilos_plotagem", None) or {}
        estilo = es.estilo(dados, self.estilo_plotagem())        # sem copiar (E3, 11/12/2026)
        return es.aplicar(p, estilo, objeto, parte) if estilo else p

    def definir_estilo_plotagem(self, nome: str | None) -> None:
        """Troca o estilo desta planta (None: volta ao da categoria do pavimento) e redesenha."""
        self.estilo_plotagem_escolhido = nome
        self.redesenhar()

    def definir_parametros_visualizacao(self, parametros: dict | None) -> None:
        self.parametros_visualizacao = dict(parametros) if parametros is not None else None
        self._esquema_conferido = False
        self.redesenhar()

    def parametros_efetivos(self) -> dict:
        """Os itens como a vista está mostrando agora (os do estado, se não houver parâmetros)."""
        from estructo.desenho import parametros_visualizacao as pv
        base = pv.do_estado(self.esquema(), self.estado_plotagem)
        return pv.ler(self.parametros_visualizacao, base)

    def parte_visivel(self, objeto: str, parte: str) -> bool:
        return self.parte(objeto, parte).visivel

    def _cor_do_nivel(self, nivel: int, transparencia: int = 0) -> str:
        from estructo.desenho import esquema_plotagem as ep
        if self.modo_plotagem:
            cor = self.esquema().pena_impressa(nivel).cor
        else:
            cor = ep.cor_aci(nivel, self.fundo_e_escuro())
        if transparencia:
            alfa = round(255 * (100 - transparencia) / 100)
            return f"#{alfa:02X}{cor[1:]}"
        return cor

    def cor_parte(self, objeto: str, parte: str) -> str:
        return self._cor_do_nivel(self.parte(objeto, parte).nivel)

    def fundo_parte(self, objeto: str, parte: str) -> str:
        """Hachura (preenchimento) da parte: "#AARRGGBB" com a transparência; sem hachura ou oculta, transparente."""
        p = self.parte(objeto, parte)
        if not p.visivel or not p.hachura_nivel or p.hachura_transparencia >= 100:
            return "#00000000"
        return self._cor_do_nivel(p.hachura_nivel, p.hachura_transparencia)

    def pincel_do_desnivel(self, f) -> QBrush:
        """Hachura de desnível da laje ou da viga pelo esquema (pedidos de 11/11/2026 09h10 e 09h12): cor, opacidade e
        padrão da parte "desnivel_negativo" (rebaixo) ou "desnivel_positivo" no estado da vista."""
        p = self.parte(f.tipo, f.parte_do_desnivel)
        cor = QColor(self.fundo_parte(f.tipo, f.parte_do_desnivel))
        return QBrush(cor, ESTILOS_HACHURA.get(p.hachura_padrao, Qt.BrushStyle.SolidPattern))

    def caneta_parte(self, objeto: str, parte: str, cor: QColor | None = None, minimo_px: float = 0.0) -> QPen:
        """Caneta da parte: cor do nível, estilo de linha com o traço em mm de papel e espessura. Na tela, espessura
        em pixels (cosmética); nas fôrmas, a espessura impressa do nível, em mm de papel na escala da vista."""
        from estructo.desenho import esquema_plotagem as ep
        p = self.parte(objeto, parte)
        caneta = QPen(cor if cor is not None else QColor(self._cor_do_nivel(p.nivel)))
        if self.modo_plotagem:
            largura = pl.altura_no_modelo(self.esquema().pena_impressa(p.nivel).espessura_mm, self.escala_vista)
            caneta.setWidthF(largura)
            unidade = largura                           # o padrão do Qt é em larguras da caneta
            mm = lambda v: pl.altura_no_modelo(v, self.escala_vista)       # noqa: E731
        else:
            largura = max(float(p.espessura_px), minimo_px)
            caneta.setWidthF(largura)
            caneta.setCosmetic(True)
            unidade = largura
            mm = lambda v: pl.altura_no_modelo(v, self.escala_vista) * self._escala   # noqa: E731  pixels na tela
        padrao = ep.PADROES_TRACO_MM.get(p.estilo_linha, ())
        if padrao:
            caneta.setDashPattern([max(mm(v) / unidade, 0.1) for v in padrao])
        return caneta

    def definir_estado_plotagem(self, estado: str) -> None:
        from estructo.desenho.esquema_plotagem import ESTADOS
        if estado not in ESTADOS:
            raise ValueError(estado)
        if estado == "formas":
            self._antes_de_plotar()                     # fôrmas sem edição (resposta 6 de 01h06)
        self._esquema_conferido = False
        self.estado_plotagem = estado
        self.parametros_visualizacao = None             # o novo estado traz os itens dele (D-72)
        self.redesenhar()
        self.canvas.viewport().update()

    def caneta_do_nivel(self, nivel: int, cor: QColor | None = None, largura_px: float = 1.0) -> QPen:
        """Caneta de um objeto pelo nível (P.1e2, documento de desenho): cor do nível; na tela, `largura_px`
        cosmética; nas fôrmas, a espessura impressa do nível em mm de papel na escala da vista."""
        caneta = QPen(cor if cor is not None else QColor(self._cor_do_nivel(nivel)))
        if self.modo_plotagem:
            caneta.setWidthF(pl.altura_no_modelo(self.esquema().pena_impressa(nivel).espessura_mm, self.escala_vista))
        else:
            caneta.setWidthF(largura_px)
            caneta.setCosmetic(True)
        return caneta
