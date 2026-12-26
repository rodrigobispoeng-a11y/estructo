"""Linhas temporárias do núcleo 2D (P.1d2, ADR-0007): as linhas de construção do comando Linha e as formas
temporárias da aba Desenho (pedidos de 09/11/2026 22h35/22h36/22h39, J.3g, J.19).

Não vão para o documento: aparecem até o zoom ou até outro comando terminar, e dão snap enquanto aparecem (pontas e
meios das linhas, os pontos notáveis das formas; a curva desenhada em segmentos não dá ponta nos segmentos). A
aplicação diz as referências de snap do próprio desenho (`_referencias_com_linhas`) e soma as temporárias com
`referencias_temporarias`.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsPathItem

from estructo.geometria import formas as fm
from estructo.geometria import snaps as sn

DADO_TEMPORARIA = "linha_temporaria"


class TemporariasNucleo:
    """Mistura da vista base: precisa de `self.cena`, `self.cores["marcador"]` e `self.referencias`."""

    z_temporarias = 0.0

    def _iniciar_temporarias(self) -> None:
        self.linhas_temporarias: list[tuple[tuple[float, float], tuple[float, float]]] = []
        self.curvas_temporarias: list[tuple[tuple[float, float], tuple[float, float]]] = []   # J.3g: sem snap nas pontas
        self.pontos_temporarios: list[tuple[float, float]] = []
        self.formas_temporarias = sn.Referencias()          # J.19: círculos, centros, quadrantes e polígonos das formas
        self._itens_temporarios: list = []                  # P.1e3: os itens na cena, sem varrer a cena inteira

    @property
    def tem_temporarias(self) -> bool:
        return bool(self.linhas_temporarias or self.pontos_temporarios or self.curvas_temporarias)

    def _referencias_com_linhas(self):
        """Referências de snap da aplicação somadas às temporárias. A aplicação troca por as dela."""
        return self.referencias_temporarias(sn.Referencias())

    def referencias_temporarias(self, base):
        """`base` mais as pontas e os meios das linhas, os pontos soltos e os notáveis das formas temporárias."""
        if not self.tem_temporarias:
            return base
        pontos = [p for seg in self.linhas_temporarias for p in seg] + list(self.pontos_temporarios)
        return sn.somar(sn.somar(base, sn.referencias(pontos, list(self.linhas_temporarias),
                                                      curvas=list(self.curvas_temporarias))),
                        self.formas_temporarias)

    def _desenhar_linhas_temporarias(self) -> None:
        if not self.linhas_temporarias and not self.curvas_temporarias:
            return
        caminho = QPainterPath()
        for a, b in self.linhas_temporarias + self.curvas_temporarias:
            caminho.moveTo(*a)
            caminho.lineTo(*b)
        item = QGraphicsPathItem(caminho)
        caneta = QPen(QColor(self.cores["marcador"]), 1.0)
        caneta.setCosmetic(True)
        item.setPen(caneta)
        item.setZValue(self.z_temporarias)
        item.setData(1, DADO_TEMPORARIA)
        self.cena.addItem(item)
        self._itens_temporarios.append(item)

    def _remover_itens_temporarios(self) -> None:
        # P.1e3: pela lista dos itens criados (varrer a cena custava ~15 ms com 16 mil traços); o que já saiu da cena
        # (a planta limpa a cena ao redesenhar) ou foi destruído pelo Qt só sai da lista
        for item in self._itens_temporarios:
            try:
                if item.scene() is self.cena:
                    self.cena.removeItem(item)
            except RuntimeError:
                pass
        self._itens_temporarios = []

    def redesenhar_linhas(self) -> None:
        self._remover_itens_temporarios()
        self._desenhar_linhas_temporarias()

    def adicionar_forma_temporaria(self, forma: fm.Forma) -> None:
        """J.3g: a forma vira linhas de construção (somem como a Linha) e os pontos notáveis entram nos snaps."""
        # J.19: o círculo e o arco dão Centro, Quadrante, Tangente e Mais próximo; a elipse, o centro e os vértices
        # (como quadrantes); retângulo e polígono, o centro geométrico
        if forma.tipo in ("Círculo", "Arco", "Elipse"):  # revisor m3: só os pontos notáveis (e as pontas do arco)
            self.curvas_temporarias.extend(forma.segmentos())
            if not forma.fechada:
                self.pontos_temporarios.extend((forma.pontos[0], forma.pontos[-1]))
            if forma.circulo is not None:          # o arco também dá o ponto médio (o meio dele)
                extra = sn.referencias(circulos=[forma.circulo],
                                       medios_extra=forma.notaveis[1:2] if forma.tipo == "Arco" else ())
            else:
                extra = sn.referencias(centros=forma.notaveis[:1], quadrantes=forma.notaveis[1:])
        else:
            self.linhas_temporarias.extend(forma.segmentos())
            extra = sn.referencias(desenhados=[forma.pontos] if forma.fechada else [])
        self.formas_temporarias = sn.somar(self.formas_temporarias, extra)
        self.referencias = self._referencias_com_linhas()
        self.redesenhar_linhas()

    def _ao_limpar_temporarias(self) -> None:
        """Gancho da aplicação: o que mais some junto com as temporárias (antes das referências serem refeitas)."""

    def limpar_linhas_temporarias(self) -> None:
        if self.tem_temporarias:
            self.linhas_temporarias, self.pontos_temporarios, self.curvas_temporarias = [], [], []
            self.formas_temporarias = sn.Referencias()
            self._ao_limpar_temporarias()
            self._remover_itens_temporarios()
            self._limpar_temporarias_depois()
            self.referencias = self._referencias_com_linhas()

    def _limpar_temporarias_depois(self) -> None:
        """Gancho da aplicação, depois de remover os itens (a planta redesenha os grips de vértice)."""
