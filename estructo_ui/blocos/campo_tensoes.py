"""Q.7: visualizador do bloco flexível pelo modelo sólido (R5): campo de tensões colorido em 3D, tensões principais,
reações nas estacas, deformada, cortes definidos pelo usuário com a seção colorida e as resultantes, e o
dimensionamento do bloco flexível (`blocos.flexivel`). Pedido do Eng. Rodrigo em 22/11/2026, com as telas do All-Block
da pasta privada REF-BLOCOS/visual-allblock como referência de conteúdo (as cores e a tipografia são as do Estructo).

Sem cálculo próprio: chama `flexivel.calcular` (que roda o `solido.calcular`) e desenha `campo.montar`. Na tela usa o
interator do VTK (órbita com o botão esquerdo, zoom na roda); sem OpenGL desenha fora da tela (testes e capturas).
"""
from __future__ import annotations

import math

import numpy as np
import vtkmodules.vtkRenderingOpenGL2  # noqa: F401
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QHeaderView, QLabel, QListWidget, QPushButton, QSlider,
    QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.fundacoes.blocos import campo as cp
from estructo.fundacoes.blocos import flexivel as fl
from estructo.fundacoes.blocos import solido as so
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento
from estructo_ui.blocos.vista3d_bloco import COR_REACAO, _tela_tem_opengl
from estructo_ui.observadores_vtk import fraco, soltar_na_destruicao
from estructo_ui.tema import CORES, rgb
from estructo_ui.textos_tela import nas_unidades_da_tela

FAIXAS = 10
# escalas: compressão do amarelo ao vermelho, tração do azul claro ao azul escuro (como as referências); componentes
# com sinal, azul (−) → branco → vermelho (+)
ESCALAS = {"compressao": ((1.00, 0.93, 0.35), (0.98, 0.62, 0.15), (0.80, 0.16, 0.10)),
           "tracao": ((0.80, 0.93, 1.00), (0.35, 0.62, 0.92), (0.10, 0.18, 0.60)),
           "sinal": ((0.16, 0.32, 0.75), (0.97, 0.97, 0.97), (0.80, 0.16, 0.10)),
           # Q.5g3b: densidade do B5, do concreto claro (ρ no limite) ao escuro (ρ = 1)
           "densidade": ((0.86, 0.84, 0.78), (0.62, 0.60, 0.56), (0.32, 0.31, 0.30))}
# títulos da legenda do VTK sem letras gregas (a fonte embutida do VTK não as tem)
TITULOS_VTK = {"σ3": "Compressão\n(MPa)", "σ1": "Tração\n(MPa)", "σx": "Normal x\n(MPa)", "σy": "Normal y\n(MPa)",
               "σz": "Normal z\n(MPa)", "τxz": "Cisalhamento\nxz (MPa)", "τyz": "Cisalhamento\nyz (MPa)",
               "von Mises": "von Mises\n(MPa)"}
PRINCIPAIS = (("não", None), ("compressão (σ3)", "σ3"), ("tração (σ1)", "σ1"))


def _escala(campo: str) -> str:
    return "compressao" if campo == "σ3" else ("tracao" if campo == "σ1" else
                                               ("compressao" if campo == "von Mises" else "sinal"))


def _arco_iris(t: float) -> tuple[float, float, float]:
    """Escala da densidade do B5: azul (0) → ciano → verde → amarelo → vermelho (1), como os pós-processadores de
    elementos finitos."""
    pontos = ((0.0, (0.10, 0.20, 0.75)), (0.25, (0.10, 0.65, 0.90)), (0.5, (0.20, 0.75, 0.30)),
              (0.75, (0.98, 0.85, 0.15)), (1.0, (0.85, 0.15, 0.10)))
    t = min(max(t, 0.0), 1.0)
    for (t0, c0), (t1, c1) in zip(pontos, pontos[1:]):
        if t <= t1:
            k = (t - t0) / (t1 - t0)
            return tuple(c0[i] + (c1[i] - c0[i]) * k for i in range(3))
    return pontos[-1][1]


def _cor(t: float, escala: str) -> tuple[float, float, float]:
    # pedido do Eng. Rodrigo (28/11): o campo de tensões na apresentação do mapa topológico (B5); tração na escala
    # azul → vermelho do B5
    # (28/11, Rodrigo) a compressão volta ao amarelo → vermelho do All-Block, até o vermelho escuro no fim
    if escala == "compressao":
        pontos = ((0.0, (1.00, 0.93, 0.35)), (0.40, (0.98, 0.65, 0.18)), (0.75, (0.85, 0.22, 0.10)),
                  (1.0, (0.48, 0.04, 0.05)))
        t = min(max(t, 0.0), 1.0)
        for (t0, c0), (t1, c1) in zip(pontos, pontos[1:]):
            if t <= t1:
                k = (t - t0) / (t1 - t0)
                return tuple(c0[i] + (c1[i] - c0[i]) * k for i in range(3))
    if escala == "tracao":
        return _arco_iris(t)
    a, b, c = ESCALAS[escala]
    t = min(max(t, 0.0), 1.0)
    if t < 0.5:
        k = t / 0.5
        return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))
    k = (t - 0.5) / 0.5
    return tuple(b[i] + (c[i] - b[i]) * k for i in range(3))


def _sem_corpo_rigido(p: np.ndarray, u: np.ndarray) -> np.ndarray:
    """Tira de u a translação e a rotação (pequenas) que melhor o aproximam por mínimos quadrados: fica só a
    deformação do bloco, presa às estacas e aos pilares no desenho."""
    c = p.mean(axis=0)
    r = p - c
    A = np.zeros((3 * len(p), 6))
    A[0::3, 0] = A[1::3, 1] = A[2::3, 2] = 1.0
    # u_rot = θ × r
    A[1::3, 3], A[2::3, 3] = -r[:, 2], r[:, 1]
    A[0::3, 4], A[2::3, 4] = r[:, 2], -r[:, 0]
    A[0::3, 5], A[1::3, 5] = -r[:, 1], r[:, 0]
    x, *_ = np.linalg.lstsq(A, u.ravel(), rcond=None)
    return u - (A @ x).reshape(-1, 3)


def _fmt(v: float, casas: int = 1) -> str:
    return un.formatar_numero(v, casas)          # item 11 da revisão de otimização: o formatador único


def _f(v: float) -> str:
    """Força interna (kN) na unidade da tela, com a unidade (item 11: tf no perfil TQS, não mais «kN» fixo)."""
    return un.formatar_grandeza(v, "forca", com_unidade=True)


def _m(v: float) -> str:
    """Momento interno (kN·m) na unidade da tela, com a unidade."""
    return un.formatar_grandeza(v, "momento", com_unidade=True)



# Barra de cores das vistas 3D do bloco: pequena e no canto inferior direito, abaixo do view cube (que ocupa o
# canto superior direito), para não ficar por cima dele (Rodrigo, 28/11).
BARRA_POSICAO = (0.90, 0.06)
BARRA_ALTURA = 0.45
BARRA_LARGURA_PX = 70


def barra_escala(lut, titulo: str, formato: str):
    from vtkmodules.vtkRenderingAnnotation import vtkScalarBarActor

    barra = vtkScalarBarActor()
    barra.SetLookupTable(lut)
    barra.SetTitle(titulo)
    barra.SetNumberOfLabels(5)
    barra.SetLabelFormat(formato)
    barra.SetMaximumWidthInPixels(BARRA_LARGURA_PX)
    barra.SetBarRatio(0.30)
    barra.SetVerticalTitleSeparation(10)         # título afastado do rótulo do topo
    barra.UnconstrainedFontSizeOn()
    barra.SetPosition(*BARRA_POSICAO)
    barra.SetWidth(0.08)
    barra.SetHeight(BARRA_ALTURA)
    for tp in (barra.GetTitleTextProperty(), barra.GetLabelTextProperty()):
        tp.SetColor(0.92, 0.92, 0.92)
        tp.SetFontSize(10)
        tp.ItalicOff()
        tp.BoldOff()
        tp.ShadowOff()
    return barra

DICA_LEITURA = ("Clique num ponto do sólido para ler os valores. Na barra de cores: um clique numa faixa a apaga, "
                "dois cliques deixam só ela e as de cima.")


class Vista3DCampo(QWidget):
    """O sólido colorido pelo campo escolhido, com corte, deformada, faixas apagadas, traços das tensões principais,
    reações e o marcador do valor máximo.

    Q.8b11 (visual do All-Block): clique num ponto do sólido lê os valores do nó mais próximo (o campo escolhido, σ1 e
    σ3, em MPa) com marcador; na barra de cores, um clique apaga ou devolve a faixa, dois cliques deixam só ela e as
    de cima (o mesmo que «Apagar k de 10 faixas» da barra de ferramentas)."""

    faixaEscolhida = Signal(int)        # dois cliques na barra de cores: nº de faixas apagadas por baixo
    pontoLido = Signal(object)          # dict da leitura, ou None quando o clique não acerta o sólido
    ARRASTO_PX = 3

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from vtkmodules.vtkRenderingCore import vtkRenderer
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        self.na_tela = _tela_tem_opengl()
        if self.na_tela:
            import vtkmodules.qt
            vtkmodules.qt.PyQtImpl = "PySide6"
            from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
            from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera
            self.interator = QVTKRenderWindowInteractor(self)
            self.janela = self.interator.GetRenderWindow()
            self.janela.SetMultiSamples(8)
            self.interator.SetInteractorStyle(vtkInteractorStyleTrackballCamera())
            coluna.addWidget(self.interator, 1)
        else:
            from vtkmodules.vtkRenderingCore import vtkRenderWindow
            self.interator = None
            self.janela = vtkRenderWindow()
            self.janela.SetOffScreenRendering(1)
            self.janela.SetSize(900, 640)
            aviso = QLabel("Vista 3D sem OpenGL nesta tela (desenho fora da tela)")
            aviso.setAlignment(Qt.AlignmentFlag.AlignCenter)
            coluna.addWidget(aviso, 1)
        self.ren = vtkRenderer()
        self.ren.SetBackground(0.17, 0.19, 0.22)
        self.ren.SetBackground2(0.30, 0.33, 0.37)
        self.ren.GradientBackgroundOn()
        self.janela.AddRenderer(self.ren)
        # cubo de navegação: o modelo único de todas as janelas 3D (Eng. Rodrigo, 26/11/2026)
        from estructo_ui.vista3d.cubo_navegacao import CuboNavegacao
        self.cubo_navegacao = CuboNavegacao(self.janela, self.ren, self.interator, widget=self.interator or self)
        self.campo: cp.Campo | None = None
        self.bloco: Bloco | None = None
        self.reacoes: dict = {}
        self.opcoes = {"campo": "σ3", "principais": None, "corte": None, "malha": False, "deformada": 0.0,
                       "apagar_abaixo": 0, "reacoes": True, "ocultas": frozenset()}
        self._primeira = True
        self._barra = None              # barra de cores do último desenho (para achar a faixa clicada)
        self._ator_cor = None           # superfície colorida principal
        self._atores_cor: list = []     # superfícies coloridas (alvos da leitura de ponto)
        self._xyz = None                # pontos desenhados (com a deformada)
        self._no_lido: int | None = None
        self.leitura: dict | None = None
        self._texto_leitura = None
        self._aperto = None
        self.ren.AddObserver("StartEvent", fraco(self._posicionar_texto_leitura))
        # Q.8b13: hachura das faixas apagadas e marca do fcd na barra, desenhadas sobre o retângulo real da barra
        self._marcas_barra = None
        self._ret_marcas = None
        self.ren.AddObserver("EndEvent", fraco(self._atualizar_marcas_barra))
        self.rotulo_leitura = QLabel(DICA_LEITURA)
        self.rotulo_leitura.setWordWrap(True)
        self.botao_todas = QPushButton("Mostrar todas as faixas")
        self.botao_todas.setVisible(False)
        self.botao_todas.clicked.connect(self.mostrar_todas)
        rodape = QHBoxLayout()
        rodape.setContentsMargins(0, 0, 0, 0)
        rodape.addWidget(self.rotulo_leitura, 1)
        rodape.addWidget(self.botao_todas)
        coluna.addLayout(rodape)
        if self.interator is not None:
            # prioridade abaixo do cubo de navegação (10), que aborta os cliques dele
            self.interator.AddObserver("LeftButtonPressEvent", fraco(self._aperta), 5.0)
            self.interator.AddObserver("LeftButtonReleaseEvent", fraco(self._solta), 5.0)
            soltar_na_destruicao(self.interator)

    # ------------------------------------------------------------------ cliques
    def _aperta(self, obj, _evento) -> None:
        self._aperto = (tuple(obj.GetEventPosition()), obj.GetRepeatCount() > 0)

    def _solta(self, obj, _evento) -> None:
        if self._aperto is None:
            return
        (x0, y0), duplo = self._aperto
        self._aperto = None
        x, y = obj.GetEventPosition()
        if abs(x - x0) > self.ARRASTO_PX or abs(y - y0) > self.ARRASTO_PX:
            return                                          # foi órbita, não clique
        self.clicar(x, y, duplo)

    def clicar(self, x: float, y: float, duplo: bool = False) -> None:
        """Clique em pixel do VTK (origem embaixo à esquerda): na barra de cores, mexe nas faixas; no sólido, lê."""
        k = self.faixa_em(x, y)
        if k is not None:
            self.clicar_faixa(k, duplo)
        elif not duplo:
            self.ler_ponto(x, y)

    def retangulo_barra(self) -> tuple[int, int, int, int] | None:
        """(x, y, largura, altura) em pixels do VTK da coluna colorida da barra de cores."""
        if self._barra is None:
            return None
        r = [0, 0, 0, 0]
        self._barra.GetScalarBarRect(r, self.ren)
        return tuple(r) if r[2] > 0 and r[3] > 0 else None

    def faixa_em(self, x: float, y: float) -> int | None:
        r = self.retangulo_barra()
        if r is None:
            return None
        rx, ry, rw, rh = r
        folga = 4                                           # o rótulo ao lado também conta como a faixa
        if not (rx - folga <= x <= rx + rw + folga and ry <= y <= ry + rh):
            return None
        return min(FAIXAS - 1, max(0, int((y - ry) / rh * FAIXAS)))

    def clicar_faixa(self, k: int, duplo: bool = False) -> None:
        if duplo:
            # «só ela e as de cima»; dois cliques de novo na mesma faixa devolvem todas
            novo = 0 if int(self.opcoes["apagar_abaixo"]) == k else k
            self.opcoes.update(apagar_abaixo=novo, ocultas=frozenset())
            self.redesenhar()
            self.faixaEscolhida.emit(novo)
            return
        ocultas = set(self.opcoes["ocultas"])
        ocultas.symmetric_difference_update({k})
        self.opcoes["ocultas"] = frozenset(ocultas)
        self.redesenhar()

    def mostrar_todas(self) -> None:
        """Devolve todas as faixas («mostrar todas» das referências)."""
        self.opcoes.update(apagar_abaixo=0, ocultas=frozenset())
        self.redesenhar()
        self.faixaEscolhida.emit(0)

    def faixas_apagadas(self) -> list[int]:
        apagar, ocultas = int(self.opcoes["apagar_abaixo"]), self.opcoes["ocultas"]
        return [k for k in range(FAIXAS) if k < apagar or k in ocultas]

    def valor_fcd(self) -> float | None:
        """fcd = fck/γc com γc = 1,4 (NBR 6118:2023, 12.3.3 e tabela 12.1), marcado na barra da compressão como
        referência (D-699: o All-Block marca o fcm do ensaio; no projeto a referência é o fcd)."""
        if self.bloco is None or self.opcoes["campo"] not in ("σ3", "von Mises") or self.opcoes["principais"]:
            return None
        return float(self.bloco.fck) / 1.4

    def geometria_marcas(self) -> dict | None:
        """Em pixels do VTK: os traços da hachura de cada faixa apagada e o traço do fcd (None fora da escala)."""
        r = self.retangulo_barra()
        if r is None or self.campo is None:
            return None
        rx, ry, rw, rh = r
        hf = rh / FAIXAS
        hachura = []
        for k in self.faixas_apagadas():
            y0 = ry + k * hf
            passo = 5.0
            t = -hf
            while t < rw:
                # traço a 45° dentro do retângulo (rx, y0, rw, hf)
                xa, ya = rx + max(t, 0.0), y0 + max(-t, 0.0)
                comp = min(rw - max(t, 0.0), hf - max(-t, 0.0))
                if comp > 0.5:
                    hachura.append(((xa, ya), (xa + comp, ya + comp)))
                t += passo
        fcd = self.valor_fcd()
        traco = None
        if fcd is not None:
            lo, hi = self._faixa_valores()
            if lo <= fcd <= hi:
                y = ry + (fcd - lo) / (hi - lo) * rh
                traco = ((rx - 4, y), (rx + rw + 4, y))
        return {"hachura": hachura, "fcd": traco, "valor_fcd": fcd}

    def _atualizar_marcas_barra(self, *_args) -> None:
        g = self.geometria_marcas() if self._barra is not None else None
        chave = None if g is None else (self.retangulo_barra(), len(g["hachura"]), g["fcd"])
        if chave == self._ret_marcas:
            return
        self._ret_marcas = chave
        if self._marcas_barra is not None:
            for a in self._marcas_barra:
                self.ren.RemoveViewProp(a)
            self._marcas_barra = None
        if g is None:
            return
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkCoordinate, vtkPolyDataMapper2D, vtkTextActor
        atores = []
        for linhas, cor, largura in ((g["hachura"], (0.55, 0.57, 0.60), 1.0),
                                     ([g["fcd"]] if g["fcd"] else [], (1.0, 1.0, 1.0), 2.0)):
            if not linhas:
                continue
            pts, cel = vtkPoints(), vtkCellArray()
            for (x0, y0), (x1, y1) in linhas:
                cel.InsertNextCell(2, [pts.InsertNextPoint(x0, y0, 0), pts.InsertNextPoint(x1, y1, 0)])
            pd = vtkPolyData()
            pd.SetPoints(pts)
            pd.SetLines(cel)
            m = vtkPolyDataMapper2D()
            m.SetInputData(pd)
            c = vtkCoordinate()
            c.SetCoordinateSystemToDisplay()
            m.SetTransformCoordinate(c)
            a = vtkActor2D()
            a.SetMapper(m)
            a.GetProperty().SetColor(*cor)
            a.GetProperty().SetLineWidth(largura)
            atores.append(a)
        if g["fcd"]:
            (x0, y), _ = g["fcd"]
            t = vtkTextActor()
            t.SetInput(f"fcd {_fmt(g['valor_fcd'], 1)}")
            t.SetDisplayPosition(int(x0 - 4), int(y))
            tp = t.GetTextProperty()
            tp.SetFontSize(10)
            tp.SetColor(1, 1, 1)
            tp.SetJustificationToRight()
            tp.SetVerticalJustificationToCentered()
            atores.append(t)
        for a in atores:
            self.ren.AddViewProp(a)
        self._marcas_barra = atores
        self.janela.Render()

    def ler_ponto(self, x: float, y: float) -> dict | None:
        """Lê o nó mais próximo do ponto clicado na superfície colorida; fora do sólido, apaga a leitura."""
        from vtkmodules.vtkRenderingCore import vtkCellPicker
        self._no_lido = None
        if self._atores_cor and self._xyz is not None:
            picker = vtkCellPicker()
            picker.SetTolerance(0.0005)
            picker.PickFromListOn()
            for a in self._atores_cor:
                picker.AddPickList(a)
            if picker.Pick(x, y, 0, self.ren):
                p = np.array(picker.GetPickPosition())
                self._no_lido = int(np.argmin(np.linalg.norm(self._xyz - p, axis=1)))
        self.redesenhar()
        self.pontoLido.emit(self.leitura)
        return self.leitura

    def ler_no(self, i: int | None) -> dict | None:
        """Fixa a leitura num nó (testes e capturas)."""
        self._no_lido = i
        self.redesenhar()
        return self.leitura

    def _montar_leitura(self) -> dict | None:
        i = self._no_lido
        if i is None or self.campo is None:
            return None
        p = self.campo.pontos[i]
        if self.opcoes["corte"] is not None:
            eixo, pos = self.opcoes["corte"]
            if p[0 if eixo == "x" else 1] > pos + 1e-9:
                return None                                 # o nó ficou do lado cortado fora
        nome = self.opcoes["campo"]
        return {"no": i, "x": float(p[0]), "y": float(p[1]), "z": float(p[2]), "campo": nome,
                "valor": float(self.campo.valores(nome)[i]), "σ1": float(self.campo.valores("σ1")[i]),
                "σ3": float(self.campo.valores("σ3")[i])}

    @staticmethod
    def texto_leitura(lt: dict) -> str:
        """σ3 é a compressão em módulo (positiva), como na barra de cores; σ1, a tração."""
        partes = [f"{cp.NOMES.get(lt['campo'], lt['campo']).replace(' (MPa)', '')}: {_fmt(lt['valor'], 2)} MPa"]
        if lt["campo"] != "σ3":
            partes.append(f"compressão σ3 = {_fmt(lt['σ3'], 2)} MPa")
        if lt["campo"] != "σ1":
            partes.append(f"tração σ1 = {_fmt(lt['σ1'], 2)} MPa")
        partes.append(f"nó mais próximo do clique: x = {_fmt(lt['x'], 2)} m, y = {_fmt(lt['y'], 2)} m, "
                      f"z = {_fmt(lt['z'], 2)} m")
        return " · ".join(partes)

    def mostrar(self, dados: cp.Campo | None, bloco: Bloco | None, valores_reacoes: dict | None = None,
                **opcoes) -> None:
        self.campo, self.bloco, self.reacoes = dados, bloco, dict(valores_reacoes or {})
        self.opcoes.update(opcoes)
        self.redesenhar()

    def ajustar(self, **opcoes) -> None:
        self.opcoes.update(opcoes)
        self.redesenhar()

    # ------------------------------------------------------------------ atores
    def _faixa_valores(self) -> tuple[float, float]:
        v = self.campo.valores(self.opcoes["campo"])
        if _escala(self.opcoes["campo"]) == "sinal":
            a = float(np.max(np.abs(v))) or 1.0
            return -a, a
        lo = 0.0
        hi = float(np.percentile(v, 99.5)) if len(v) > 50 else float(v.max())
        return lo, max(hi, 1e-6)

    def _lut(self, lo: float, hi: float, barra: bool = False):
        """Escala de cores; na da barra (`barra`), as faixas apagadas ficam transparentes (mostram o fundo). A
        superfície fica opaca: os elementos das faixas apagadas já saíram do desenho."""
        from vtkmodules.vtkCommonCore import vtkLookupTable
        lut = vtkLookupTable()
        lut.SetNumberOfTableValues(FAIXAS)
        lut.SetTableRange(lo, hi)
        esc = _escala(self.opcoes["campo"])
        apagar = int(self.opcoes["apagar_abaixo"])
        ocultas = self.opcoes["ocultas"]
        for k in range(FAIXAS):
            r, g, b = _cor((k + 0.5) / FAIXAS, esc)
            lut.SetTableValue(k, r, g, b, 0.0 if barra and (k < apagar or k in ocultas) else 1.0)
        lut.SetAboveRangeColor(*_cor(1.0, esc), 1.0)
        lut.UseAboveRangeColorOn()
        lut.Build()
        return lut

    def redesenhar(self) -> None:
        self.ren.RemoveAllViewProps()
        self._barra = self._ator_cor = self._texto_leitura = None
        self._atores_cor = []
        self.leitura = self._montar_leitura()
        self._marcas_barra = self._ret_marcas = None
        self.botao_todas.setVisible(bool(self.faixas_apagadas()) and not self.opcoes["principais"])
        self.rotulo_leitura.setText(DICA_LEITURA if self.leitura is None else self.texto_leitura(self.leitura))
        if self.campo is not None:
            for a in self._atores():
                self.ren.AddViewProp(a)
            if self._primeira:
                self.vista_iso()
                self._primeira = False
        self.janela.Render()

    def _atores(self) -> list:
        from vtkmodules.util.numpy_support import numpy_to_vtk
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import VTK_HEXAHEDRON, vtkCellArray, vtkPlane, vtkUnstructuredGrid
        from vtkmodules.vtkFiltersGeneral import vtkTableBasedClipDataSet

        c, op = self.campo, self.opcoes
        nome = op["campo"]
        valores = c.valores(nome)
        h = float(c.pontos[:, 2].max())
        L = float(np.ptp(c.pontos[:, 0]) + np.ptp(c.pontos[:, 1])) / 2
        # deformada sem o movimento de corpo rígido (recalque e giro médios das molas): sem isso o sólido «afunda»
        # e fica deslocado das estacas, dos pilares e do contorno, que não se deformam (Rodrigo, 22/11)
        uel = _sem_corpo_rigido(c.pontos, c.deslocamentos)
        umax = float(np.abs(uel).max()) or 1.0
        fator = op["deformada"] * 0.005 * L / umax          # «×1» = maior deslocamento com 0,5 % do tamanho
        xyz = c.pontos + fator * uel
        self._xyz = xyz
        pts = vtkPoints()
        pts.SetData(numpy_to_vtk(np.ascontiguousarray(xyz), deep=True))
        celulas = vtkCellArray()
        for hx in c.hexaedros:
            celulas.InsertNextCell(8, [int(i) for i in hx])
        ug = vtkUnstructuredGrid()
        ug.SetPoints(pts)
        ug.SetCells(VTK_HEXAHEDRON, celulas)
        arr = numpy_to_vtk(np.ascontiguousarray(valores), deep=True)
        arr.SetName("campo")
        ug.GetPointData().SetScalars(arr)
        lo, hi = self._faixa_valores()
        lut = self._lut(lo, hi)
        fonte = ug
        if op["corte"] is not None:
            eixo, pos = op["corte"]
            plano = vtkPlane()
            plano.SetOrigin(pos if eixo == "x" else 0.0, pos if eixo == "y" else 0.0, 0.0)
            plano.SetNormal(1.0 if eixo == "x" else 0.0, 1.0 if eixo == "y" else 0.0, 0.0)
            clip = vtkTableBasedClipDataSet()
            clip.SetInputData(ug)
            clip.SetClipFunction(plano)
            clip.InsideOutOn()                                # fica a parte com coordenada ≤ posição
            clip.Update()
            fonte = clip.GetOutput()
        atores = []
        self._atores_cor = []
        if op["principais"]:
            # como nas referências: o concreto fica só como sombra e as tensões principais aparecem em traços
            atores.append(self._sombra(fonte, 0.10))
            atores += self._casca_principal(fonte, op["principais"], nome, lo, hi)
        else:
            atores += self._camadas(fonte, lo, hi, lut)
        self._ator_cor = self._atores_cor[0] if self._atores_cor else None
        atores += self._contorno(xyz, h)
        atores += self._pilares_estacas(h)
        if op["principais"]:
            atores += self._tracos(op["principais"], fator)
        if op["reacoes"]:
            atores += self._reacoes(h)
        atores += self._maximo(nome, xyz)
        if self.leitura is not None:
            atores += self._marcador_leitura(xyz[self.leitura["no"]], h)
        if op["principais"]:
            atores += self._barra_tracos(op["principais"])
        else:
            self._barra = barra_escala(self._lut(lo, hi, barra=True), TITULOS_VTK[nome], "%.1f")
            self._barra.UseOpacityOn()
            atores.append(self._barra)
            notas = [f"além de {_fmt(hi, 1)}: cor do fim"]
            n = len({k for k in range(FAIXAS) if k < int(op["apagar_abaixo"]) or k in op["ocultas"]})
            if n:
                notas.append(f"{n} de {FAIXAS} faixas apagadas")
            fcd = self.valor_fcd()
            if fcd is not None and fcd > hi:
                notas.append(f"fcd {_fmt(fcd, 1)}: acima da escala")
            atores.append(self._nota("\n".join(notas)))
        return atores

    # ------------------------------------------------------------------ apresentação em camadas (como o B5)
    def _sombra(self, fonte, opacidade: float):
        from vtkmodules.vtkRenderingCore import vtkActor, vtkDataSetMapper
        m = vtkDataSetMapper()
        m.SetInputData(fonte)
        m.ScalarVisibilityOff()
        a = vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(0.75, 0.77, 0.80)
        a.GetProperty().SetOpacity(opacidade)
        return a

    @staticmethod
    def _recorte(fonte, minimo: float | None, maximo: float | None):
        """Parte do sólido com minimo ≤ campo ≤ maximo (None = sem limite), cortada dentro dos elementos."""
        from vtkmodules.vtkFiltersGeneral import vtkClipDataSet
        saida = fonte
        for valor, por_baixo in ((minimo, False), (maximo, True)):
            if valor is None:
                continue
            c = vtkClipDataSet()
            c.SetInputData(saida)
            c.SetValue(float(valor))
            if por_baixo:
                c.InsideOutOn()
            c.Update()
            saida = c.GetOutput()
        return saida

    @staticmethod
    def _superficie(dados, suavizar: bool):
        """Superfície do sólido; recortada por valor, suavizada como a do B5 (filtro sinc janelado, Taubin, 1995)."""
        from vtkmodules.vtkFiltersCore import (
            vtkCleanPolyData, vtkPolyDataNormals, vtkTriangleFilter, vtkWindowedSincPolyDataFilter)
        from vtkmodules.vtkFiltersGeometry import vtkDataSetSurfaceFilter
        sup = vtkDataSetSurfaceFilter()
        sup.SetInputData(dados)
        sup.Update()
        poli = sup.GetOutput()
        if suavizar and poli.GetNumberOfCells():
            tri = vtkTriangleFilter()
            tri.SetInputData(poli)
            tri.Update()
            limpo = vtkCleanPolyData()
            limpo.SetInputData(tri.GetOutput())
            limpo.Update()
            liso = vtkWindowedSincPolyDataFilter()
            liso.SetInputData(limpo.GetOutput())
            liso.SetNumberOfIterations(25)
            liso.SetPassBand(0.05)
            liso.BoundarySmoothingOff()
            liso.FeatureEdgeSmoothingOff()
            liso.NonManifoldSmoothingOn()
            liso.NormalizeCoordinatesOn()
            liso.Update()
            poli = liso.GetOutput()
        normais = vtkPolyDataNormals()
        normais.SetInputData(poli)
        normais.SetFeatureAngle(60.0)
        normais.Update()
        return normais.GetOutput()

    def _ator_superficie(self, poli, lut, lo: float, hi: float, opacidade: float = 1.0):
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        mp = vtkPolyDataMapper()
        mp.SetInputData(poli)
        mp.SetLookupTable(lut)
        mp.SetScalarRange(lo, hi)
        mp.InterpolateScalarsBeforeMappingOn()
        mp.SetColorModeToMapScalars()
        a = vtkActor()
        a.SetMapper(mp)
        pr = a.GetProperty()
        pr.SetInterpolationToPhong()
        pr.SetAmbient(0.25)
        pr.SetDiffuse(0.80)
        pr.SetSpecular(0.15)
        pr.SetSpecularPower(20)
        pr.SetOpacity(opacidade)
        if self.opcoes["malha"]:
            pr.EdgeVisibilityOn()
            pr.SetEdgeColor(0.15, 0.15, 0.15)
            pr.SetLineWidth(0.5)
        self._atores_cor.append(a)
        return a

    @staticmethod
    def _isolinhas_faixas(poli, lo: float, hi: float):
        """Isolinhas cinza nos limites das faixas da barra de cores (como as da densidade no B5)."""
        from vtkmodules.vtkFiltersCore import vtkContourFilter
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        cf = vtkContourFilter()
        cf.SetInputData(poli)
        for k in range(1, FAIXAS):
            cf.SetValue(k - 1, lo + (hi - lo) * k / FAIXAS)
        cf.Update()
        mp = vtkPolyDataMapper()
        mp.SetInputData(cf.GetOutput())
        mp.ScalarVisibilityOff()
        a = vtkActor()
        a.SetMapper(mp)
        a.GetProperty().SetColor(0.50, 0.50, 0.50)
        a.GetProperty().SetLineWidth(1.0)
        return a

    def intervalos_visiveis(self) -> list[tuple[int, int]]:
        """Faixas à vista agrupadas em intervalos contínuos (k0, k1), de baixo para cima."""
        apagar, ocultas = int(self.opcoes["apagar_abaixo"]), self.opcoes["ocultas"]
        vis = [k for k in range(FAIXAS) if k >= apagar and k not in ocultas]
        out: list[tuple[int, int]] = []
        for k in vis:
            if out and out[-1][1] == k - 1:
                out[-1] = (out[-1][0], k)
            else:
                out.append((k, k))
        return out

    def _camadas(self, fonte, lo: float, hi: float, lut) -> list:
        """Sem faixa apagada: o sólido inteiro colorido, com as isolinhas das faixas. Com faixas apagadas: só as
        partes nas faixas à vista, recortadas dentro dos elementos e suavizadas (não mais os cubos dos elementos);
        quando só as de baixo saem, camadas aninhadas como no mapa topológico (as de fora semitransparentes)."""
        d = (hi - lo) / FAIXAS
        intervalos = self.intervalos_visiveis()
        if intervalos == [(0, FAIXAS - 1)]:
            poli = self._superficie(fonte, suavizar=False)
            return [self._ator_superficie(poli, lut, lo, hi), self._isolinhas_faixas(poli, lo, hi)]
        out = [self._sombra(fonte, 0.06)]
        aninhar = not self.opcoes["ocultas"] and len(intervalos) == 1
        for k0, k1 in intervalos:
            minimo = None if k0 == 0 else lo + k0 * d
            maximo = None if k1 == FAIXAS - 1 else lo + (k1 + 1) * d
            if aninhar:
                niveis = np.linspace(lo + k0 * d, lo + (FAIXAS - 1) * d, 4) if k0 < FAIXAS - 1 else [lo + k0 * d]
                for n, nivel in enumerate(niveis):
                    poli = self._superficie(self._recorte(fonte, float(nivel), None), suavizar=True)
                    if not poli.GetNumberOfCells():
                        continue
                    ultima = n == len(niveis) - 1
                    out.append(self._ator_superficie(poli, lut, lo, hi, 1.0 if ultima else 0.22 + 0.12 * n))
                    if n == 0:                          # isolinhas só na camada de fora (dentro viram ruído)
                        out.append(self._isolinhas_faixas(poli, lo, hi))
                continue
            poli = self._superficie(self._recorte(fonte, minimo, maximo), suavizar=True)
            if poli.GetNumberOfCells():
                out.append(self._ator_superficie(poli, lut, lo, hi))
                out.append(self._isolinhas_faixas(poli, lo, hi))
        # a camada opaca de dentro primeiro na lista de leitura de ponto
        self._atores_cor.reverse()
        return out

    def _casca_principal(self, fonte, qual: str, nome: str, lo: float, hi: float) -> list:
        """Com os traços das principais: a região onde a principal passa de 15 % do máximo, como casca clara
        semitransparente (a referência da tração mostra essa casca). Só quando o campo escolhido é a mesma
        principal (o recorte usa o campo desenhado)."""
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        if qual != nome:
            return []
        poli = self._superficie(self._recorte(fonte, 0.15 * hi, None), suavizar=True)
        if not poli.GetNumberOfCells():
            return []
        mp = vtkPolyDataMapper()
        mp.SetInputData(poli)
        mp.ScalarVisibilityOff()
        a = vtkActor()
        a.SetMapper(mp)
        a.GetProperty().SetColor(0.80, 0.86, 0.92)
        a.GetProperty().SetOpacity(0.18)
        self._atores_cor.append(a)
        return [a]

    def _nota(self, texto: str):
        """Notas abaixo da barra de cores (como «além de …: cor do fim» e as faixas apagadas das referências)."""
        from vtkmodules.vtkRenderingCore import vtkTextActor
        t = vtkTextActor()
        t.SetInput(texto)
        t.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
        t.SetPosition(BARRA_POSICAO[0] - 0.005, BARRA_POSICAO[1])
        tp = t.GetTextProperty()
        tp.SetFontSize(10)
        tp.SetColor(0.85, 0.85, 0.85)
        tp.SetJustificationToRight()
        tp.SetVerticalJustificationToBottom()
        return t

    def _marcador_leitura(self, p, h: float) -> list:
        """Esfera no nó lido e o texto em 2D por cima de tudo (o texto 3D ficaria escondido pelo próprio sólido),
        reposicionado a cada desenho pelo ponto na tela."""
        from vtkmodules.vtkFiltersSources import vtkSphereSource
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper, vtkTextActor
        lt = self.leitura
        esf = vtkSphereSource()
        esf.SetRadius(0.018 * h + 0.008)
        esf.SetCenter(*p)
        m = vtkPolyDataMapper()
        m.SetInputConnection(esf.GetOutputPort())
        a = vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(0.05, 0.05, 0.05)
        # sem letras gregas no texto do VTK (a fonte embutida não as tem): o nome por extenso, como na barra
        nome = TITULOS_VTK[lt["campo"]].replace("\n", " ").replace("(MPa)", "").strip()
        linhas = [f"{nome}: {_fmt(lt['valor'], 2)} MPa"]
        if lt["campo"] != "σ3":
            linhas.append(f"Compressão: {_fmt(lt['σ3'], 2)} MPa")
        if lt["campo"] != "σ1":
            linhas.append(f"Tração: {_fmt(lt['σ1'], 2)} MPa")
        t = vtkTextActor()
        t.SetInput("\n".join(linhas))
        tp = t.GetTextProperty()
        tp.SetFontSize(12)
        tp.SetColor(0.05, 0.05, 0.05)
        tp.SetBackgroundColor(1, 1, 0.85)
        tp.SetBackgroundOpacity(0.95)
        tp.SetFrame(True)
        tp.SetFrameColor(0.3, 0.3, 0.3)
        tp.SetVerticalJustificationToTop()
        self._texto_leitura = (t, tuple(float(c) for c in p))
        return [a, t]

    def _posicionar_texto_leitura(self, *_args) -> None:
        if self._texto_leitura is None:
            return
        from vtkmodules.vtkRenderingCore import vtkCoordinate
        t, p = self._texto_leitura
        c = vtkCoordinate()
        c.SetCoordinateSystemToWorld()
        c.SetValue(*p)
        x, y = c.GetComputedDoubleDisplayValue(self.ren)
        t.SetDisplayPosition(int(x + 12), int(y - 10))

    def _contorno(self, xyz, h) -> list:
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        cont = list(self.bloco.contorno)
        pts, lin = vtkPoints(), vtkCellArray()
        for z in (0.0, h):
            ids = [pts.InsertNextPoint(x, y, z) for x, y in cont]
            for k in range(len(ids)):
                lin.InsertNextCell(2, [ids[k], ids[(k + 1) % len(ids)]])
        for x, y in cont:
            lin.InsertNextCell(2, [pts.InsertNextPoint(x, y, 0.0), pts.InsertNextPoint(x, y, h)])
        p = vtkPolyData()
        p.SetPoints(pts)
        p.SetLines(lin)
        m = vtkPolyDataMapper()
        m.SetInputData(p)
        a = vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(0.05, 0.05, 0.05)
        a.GetProperty().SetLineWidth(1.2)
        return [a]

    def _prisma(self, contorno, z0, z1, cor, opac=1.0):
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkFiltersModeling import vtkLinearExtrusionFilter
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        pts, pol = vtkPoints(), vtkCellArray()
        pol.InsertNextCell(len(contorno))
        for x, y in contorno:
            pol.InsertCellPoint(pts.InsertNextPoint(x, y, z0))
        p = vtkPolyData()
        p.SetPoints(pts)
        p.SetPolys(pol)
        ext = vtkLinearExtrusionFilter()
        ext.SetInputData(p)
        ext.SetExtrusionTypeToNormalExtrusion()
        ext.SetVector(0, 0, 1)
        ext.SetScaleFactor(z1 - z0)
        ext.CappingOn()
        m = vtkPolyDataMapper()
        m.SetInputConnection(ext.GetOutputPort())
        a = vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(*cor)
        a.GetProperty().SetOpacity(opac)
        return a

    def _pilares_estacas(self, h) -> list:
        out = []
        for p in self.bloco.pilares:
            out.append(self._prisma(p.contorno(), h, h + 0.5 * h, rgb(CORES.bloco_3d_pilar), 0.55))
        for e in self.bloco.estacas:
            if e.secao is not None:
                cont = [(e.x + q[0], e.y + q[1]) for q in e.secao]
            else:
                r = e.diametro / 2
                cont = [(e.x + r * math.cos(2 * math.pi * k / 24), e.y + r * math.sin(2 * math.pi * k / 24))
                        for k in range(24)]
            out.append(self._prisma(cont, -0.6 * h, 0.0, rgb(CORES.bloco_3d_estaca), 0.55))
        return out

    def _escala_tracos(self, qual: str) -> tuple[np.ndarray, np.ndarray, float]:
        """(valor, direção, fim da escala) das principais nos centros dos elementos; o fim da escala é o percentil
        98 dos valores (acima dele, cor do fim), como nas referências."""
        ev, vec = self.campo.principais_centro()
        if qual == "σ3":
            val, dirs = -np.minimum(ev[:, 0], 0.0), vec[:, :, 0]
        else:
            val, dirs = np.maximum(ev[:, 2], 0.0), vec[:, :, 2]
        positivos = val[val > 0]
        fim = float(np.percentile(positivos, 98)) if len(positivos) else 1.0
        return val, dirs, max(fim, 1e-6)

    def _lut_tracos(self, qual: str, fim: float):
        from vtkmodules.vtkCommonCore import vtkLookupTable
        lut = vtkLookupTable()
        lut.SetNumberOfTableValues(64)
        lut.SetTableRange(0, fim)
        for i in range(64):
            lut.SetTableValue(i, *_cor(i / 63, _escala(qual)), 1.0)
        lut.SetAboveRangeColor(*_cor(1.0, _escala(qual)), 1.0)
        lut.UseAboveRangeColorOn()
        lut.Build()
        return lut

    def _tracos(self, qual: str, fator: float) -> list:
        """Traços das tensões principais nos centros dos elementos: direção de σ3 (compressão) ou σ1 (tração), traço
        inteiro (mesmo comprimento) e cor pelo valor; abaixo de 15 % do fim da escala ficam de fora."""
        from vtkmodules.util.numpy_support import numpy_to_vtk
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        c = self.campo
        val, dirs, fim = self._escala_tracos(qual)
        # traço curto, do tamanho de ~0,7 do elemento (lado do cubo de mesmo volume), como nas referências
        lado = float(np.prod(np.ptp(c.pontos, axis=0)) / max(len(c.centros), 1)) ** (1 / 3)
        pts, lin = vtkPoints(), vtkCellArray()
        cores = []
        mostrar = val > 0.15 * fim
        if self.opcoes["corte"] is not None:                    # só a parte que o corte deixa no sólido
            eixo, pos = self.opcoes["corte"]
            mostrar &= c.centros[:, 0 if eixo == "x" else 1] <= pos + 1e-9
        for k in np.where(mostrar)[0]:
            meio = c.centros[k]
            dv = dirs[k] * lado * 0.35
            lin.InsertNextCell(2, [pts.InsertNextPoint(*(meio - dv)), pts.InsertNextPoint(*(meio + dv))])
            cores.append(val[k])
        p = vtkPolyData()
        p.SetPoints(pts)
        p.SetLines(lin)
        p.GetCellData().SetScalars(numpy_to_vtk(np.array(cores, float), deep=True))
        m = vtkPolyDataMapper()
        m.SetInputData(p)
        m.SetLookupTable(self._lut_tracos(qual, fim))
        m.SetScalarRange(0, fim)
        a = vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetLineWidth(1.5)
        return [a]

    def _barra_tracos(self, qual: str) -> list:
        _, _, fim = self._escala_tracos(qual)
        titulo = "Compressão principal\n(MPa)" if qual == "σ3" else "Tração principal\n(MPa)"
        barra = barra_escala(self._lut_tracos(qual, fim), titulo, "%.1f")
        return [barra, self._nota("traço inteiro e cor do fim:\n98 % dos valores")]

    def _reacoes(self, h) -> list:
        from vtkmodules.vtkFiltersSources import vtkArrowSource
        from vtkmodules.vtkRenderingCore import vtkActor, vtkBillboardTextActor3D, vtkPolyDataMapper
        out = []
        rmax = max((abs(v[2]) for v in self.reacoes.values()), default=1.0) or 1.0
        for e in self.bloco.estacas:
            rz = self.reacoes.get(e.id, (0, 0, 0))[2]
            comp = 0.45 * h * (0.3 + 0.7 * abs(rz) / rmax)
            seta = vtkArrowSource()
            seta.SetTipLength(0.3)
            seta.SetShaftRadius(0.04)
            m = vtkPolyDataMapper()
            m.SetInputConnection(seta.GetOutputPort())
            a = vtkActor()
            a.SetMapper(m)
            z0 = -0.6 * h - comp
            a.SetPosition(e.x, e.y, z0 if rz >= 0 else -0.6 * h)
            a.RotateY(-90 if rz >= 0 else 90)
            a.SetScale(comp)
            a.GetProperty().SetColor(*COR_REACAO)
            out.append(a)
            t = vtkBillboardTextActor3D()
            t.SetInput(f"{e.id}  {_f(rz)}")
            t.SetPosition(e.x, e.y, -0.6 * h - comp - 0.05 * h)
            tp = t.GetTextProperty()
            tp.SetFontSize(13)
            tp.SetColor(0.95, 0.95, 0.95)
            tp.SetBackgroundColor(0.10, 0.12, 0.14)
            tp.SetBackgroundOpacity(0.7)
            tp.SetJustificationToCentered()
            out.append(t)
        return out

    def _maximo(self, nome: str, xyz) -> list:
        from vtkmodules.vtkFiltersSources import vtkSphereSource
        from vtkmodules.vtkRenderingCore import vtkActor, vtkBillboardTextActor3D, vtkPolyDataMapper
        i, v = self.campo.extremo(nome)
        if self.opcoes["corte"] is not None:
            eixo, pos = self.opcoes["corte"]
            k = 0 if eixo == "x" else 1
            dentro = np.where(self.campo.pontos[:, k] <= pos + 1e-9)[0]
            vals = self.campo.valores(nome)[dentro]
            j = int(np.argmax(np.abs(vals) if nome.startswith("τ") else vals))
            i, v = int(dentro[j]), float(vals[j])
        p = xyz[i]
        h = float(self.campo.pontos[:, 2].max())
        esf = vtkSphereSource()
        esf.SetRadius(0.025 * h + 0.01)
        esf.SetCenter(*p)
        m = vtkPolyDataMapper()
        m.SetInputConnection(esf.GetOutputPort())
        a = vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(1, 1, 1)
        rot = {"σ3": "compressão máx.", "σ1": "tração máx."}.get(nome, "máx.")
        t = vtkBillboardTextActor3D()
        t.SetInput(f"{rot} {_fmt(v, 2)} MPa")
        t.SetPosition(*p)
        t.SetDisplayOffset(12, 10)
        tp = t.GetTextProperty()
        tp.SetFontSize(13)
        tp.SetColor(0.05, 0.05, 0.05)
        tp.SetBackgroundColor(1, 1, 1)
        tp.SetBackgroundOpacity(0.95)
        tp.SetFrame(True)
        tp.SetFrameColor(0.2, 0.2, 0.2)
        return [a, t]

    # ------------------------------------------------------------------ câmera e quadro
    def vista_iso(self) -> None:
        cam = self.ren.GetActiveCamera()
        self.ren.ResetCamera()
        foco = cam.GetFocalPoint()
        d = cam.GetDistance()
        cam.SetViewUp(0, 0, 1)
        cam.SetPosition(foco[0] + 0.75 * d, foco[1] - 0.85 * d, foco[2] + 0.55 * d)
        self.ren.ResetCamera()
        cam.Zoom(1.2)

    def imagem(self, largura: int, altura: int) -> QImage:
        from vtkmodules.util.numpy_support import vtk_to_numpy
        from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
        self.janela.SetSize(largura, altura)
        self.janela.Render()
        f = vtkWindowToImageFilter()
        f.SetInput(self.janela)
        f.ReadFrontBufferOff()
        f.Update()
        img = f.GetOutput()
        w, h, _ = img.GetDimensions()
        arr = vtk_to_numpy(img.GetPointData().GetScalars()).reshape(h, w, -1)[::-1].copy()
        fmt = QImage.Format.Format_RGB888 if arr.shape[2] == 3 else QImage.Format.Format_RGBA8888
        return QImage(arr.data, w, h, arr.strides[0], fmt).copy()


class DesenhoSecao(QWidget):
    """A seção transversal colorida pela tensão normal σn (tração vermelha, compressão azul), com as resultantes."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.secao: so.Secao | None = None
        self.setMinimumHeight(160)

    def mostrar(self, secao: so.Secao | None) -> None:
        self.secao = secao
        self.update()

    def paintEvent(self, _ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(250, 250, 248))
        s = self.secao
        if s is None or len(s.pontos) == 0:
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Escolha um corte (x = ou y =) para ver a seção")
            return
        t, z, sn = s.pontos[:, 0], s.pontos[:, 1], s.pontos[:, 2] / 1000.0
        t0, t1, z0, z1 = float(t.min()), float(t.max()), 0.0, float(z.max()) + float(z.min())
        larg = max(t1 - t0, 1e-6)
        alt = max(z1 - z0, 1e-6)
        mx, my = 46, 36
        esc = min((self.width() - 2 * mx) / larg, (self.height() - 2 * my - 30) / alt)
        ox = (self.width() - esc * larg) / 2
        oy = my + esc * alt
        a = float(np.max(np.abs(sn))) or 1.0
        # imagem da seção: cada pixel com a cor do ponto de Gauss mais próximo (sem buracos entre elementos)
        from scipy.spatial import cKDTree
        wpx, hpx = max(2, int(larg * esc)), max(2, int(alt * esc))
        arvore = cKDTree(np.column_stack([(t - t0) / larg, z / alt]))
        gx, gz = np.meshgrid((np.arange(wpx) + 0.5) / wpx, 1 - (np.arange(hpx) + 0.5) / hpx)
        _d, idx = arvore.query(np.column_stack([gx.ravel(), gz.ravel()]))
        tt = np.clip(0.5 + 0.5 * sn[idx] / a, 0, 1)
        lo_, me_, hi_ = (np.array(c_) for c_ in ESCALAS["sinal"])
        k1 = np.clip(tt / 0.5, 0, 1)[:, None]
        k2 = np.clip((tt - 0.5) / 0.5, 0, 1)[:, None]
        rgb = np.where((tt < 0.5)[:, None], lo_ + (me_ - lo_) * k1, me_ + (hi_ - me_) * k2)
        buf = np.ascontiguousarray((rgb.reshape(hpx, wpx, 3) * 255).astype(np.uint8))
        img = QImage(buf.data, wpx, hpx, 3 * wpx, QImage.Format.Format_RGB888)
        p.drawImage(QRectF(ox, oy - alt * esc, larg * esc, alt * esc), img)
        p.setPen(QPen(QColor(30, 30, 30), 1.2))
        p.drawRect(QRectF(ox, oy - alt * esc, larg * esc, alt * esc))
        if s.tracao > 0 and not math.isnan(s.z_tracao):
            y = oy - s.z_tracao * esc
            p.setPen(QPen(QColor(180, 30, 20), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ox - 8, y), QPointF(ox + larg * esc + 8, y))
        if s.compressao < 0 and not math.isnan(s.z_compressao):
            y = oy - s.z_compressao * esc
            p.setPen(QPen(QColor(30, 60, 170), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(ox - 8, y), QPointF(ox + larg * esc + 8, y))
        p.setPen(QColor(40, 40, 40))
        rot = (f"Corte {s.eixo} = {_fmt(s.posicao, 2)} m   N = {_f(s.normal)}   V = {_f(s.cortante)}   "
               f"M = {_m(s.momento)}   T = {_f(s.tracao)}   C = {_f(-s.compressao)}   "
               f"σn: {_fmt(sn.min(), 2)} a {_fmt(sn.max(), 2)} MPa")
        p.drawText(QRectF(4, self.height() - 26, self.width() - 8, 22), Qt.AlignmentFlag.AlignLeft, rot)


class PlantaCampo(QWidget):
    """Planta do bloco com o mapa colorido em faixas, as isolinhas nas divisas das faixas, as estacas com o valor
    (como «E1 · 1,65») e os pilares; eixos em cm e legenda à direita."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.mapa: cp.MapaPlanta | None = None
        self.bloco: Bloco | None = None
        self.setMinimumSize(320, 240)

    def mostrar(self, mapa: cp.MapaPlanta | None, bloco: Bloco | None) -> None:
        self.mapa, self.bloco = mapa, bloco
        self.update()

    def _escala(self):
        mp = self.mapa
        if mp.grandeza == "w":
            return "deslocamento"
        return _escala(mp.grandeza)

    def _cor_val(self, v, lo, hi):
        t = (v - lo) / (hi - lo) if hi > lo else 0.5
        k = min(FAIXAS - 1, max(0, int(t * FAIXAS)))
        esc = self._escala()
        if esc == "deslocamento":                    # azul (menor) → verde → amarelo → vermelho (maior)
            pal = ((0.13, 0.33, 0.75), (0.20, 0.65, 0.85), (0.35, 0.78, 0.62), (0.93, 0.85, 0.30),
                   (0.92, 0.50, 0.18), (0.80, 0.15, 0.15))
            x = (k + 0.5) / FAIXAS * (len(pal) - 1)
            i = min(int(x), len(pal) - 2)
            f = x - i
            return tuple(pal[i][c] + (pal[i + 1][c] - pal[i][c]) * f for c in range(3))
        return _cor((k + 0.5) / FAIXAS, esc)

    def paintEvent(self, _ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(250, 250, 248))
        mp, b = self.mapa, self.bloco
        if mp is None or b is None:
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Calcule para ver a planta")
            return
        V = mp.valores
        ok = ~np.isnan(V)
        lo, hi = float(np.nanmin(V)), float(np.nanmax(V))
        if hi - lo < 1e-12:
            hi = lo + 1e-12
        x0, x1, y0, y1 = mp.xs[0], mp.xs[-1], mp.ys[0], mp.ys[-1]
        me, md, mt, mb = 70, 120, 34, 40
        esc = min((self.width() - me - md) / (x1 - x0), (self.height() - mt - mb) / (y1 - y0))
        ox, oy = me, mt + esc * (y1 - y0)
        X = lambda x: ox + (x - x0) * esc
        Y = lambda y: oy - (y - y0) * esc
        # faixas: cada célula da grade com a cor da faixa do valor
        ny, nx = V.shape
        rgb = np.zeros((ny, nx, 4), np.uint8)
        t = np.clip((np.nan_to_num(V, nan=lo) - lo) / (hi - lo), 0, 0.99999)
        k = (t * FAIXAS).astype(int)
        tabela = np.array([[int(255 * c) for c in self._cor_val(lo + (i + 0.5) / FAIXAS * (hi - lo), lo, hi)]
                           for i in range(FAIXAS)], np.uint8)
        rgb[..., :3] = tabela[k]
        rgb[..., 3] = np.where(ok, 255, 0)
        rgb = np.ascontiguousarray(rgb[::-1])
        img = QImage(rgb.data, nx, ny, 4 * nx, QImage.Format.Format_RGBA8888)
        p.drawImage(QRectF(X(x0), Y(y1), (x1 - x0) * esc, (y1 - y0) * esc), img)
        # isolinhas nas divisas das faixas
        niveis = [lo + (hi - lo) * i / FAIXAS for i in range(1, FAIXAS)]
        p.setPen(QPen(QColor(40, 40, 40, 170), 0.8))
        for _c, segs in cp.isolinhas(mp, niveis).items():
            for a, c2 in segs:
                p.drawLine(QPointF(X(a[0]), Y(a[1])), QPointF(X(c2[0]), Y(c2[1])))
        # contorno, pilares e estacas
        p.setPen(QPen(QColor(20, 20, 20), 1.6))
        cont = list(b.contorno)
        for i in range(len(cont)):
            a, c2 = cont[i], cont[(i + 1) % len(cont)]
            p.drawLine(QPointF(X(a[0]), Y(a[1])), QPointF(X(c2[0]), Y(c2[1])))
        p.setPen(QPen(QColor(90, 90, 90), 1.4, Qt.PenStyle.DashLine))
        for pl in b.pilares:
            c = pl.contorno()
            for i in range(len(c)):
                a, c2 = c[i], c[(i + 1) % len(c)]
                p.drawLine(QPointF(X(a[0]), Y(a[1])), QPointF(X(c2[0]), Y(c2[1])))
        f = p.font()
        f.setPointSizeF(8)
        p.setFont(f)
        for e in b.estacas:
            r = e.diametro / 2 * esc
            p.setPen(QPen(QColor(30, 30, 30), 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(X(e.x), Y(e.y)), r, r)
            i = int(np.clip(np.searchsorted(mp.xs, e.x), 0, nx - 1))
            j = int(np.clip(np.searchsorted(mp.ys, e.y), 0, ny - 1))
            v = V[j, i]
            texto = f"{e.id} · {_fmt(v, 2)}" if not np.isnan(v) else e.id
            w = p.fontMetrics().horizontalAdvance(texto) + 8
            caixa = QRectF(X(e.x) - w / 2, Y(e.y) - r - 15, w, 13)
            p.fillRect(caixa, QColor(255, 255, 255, 235))
            p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)
        # eixos (cm)
        p.setPen(QColor(60, 60, 60))
        p.drawText(QRectF(X(x0) - 30, Y(y0) + 4, 60, 14), Qt.AlignmentFlag.AlignCenter, _fmt(x0 * 100, 2))
        p.drawText(QRectF(X(x1) - 30, Y(y0) + 4, 60, 14), Qt.AlignmentFlag.AlignCenter, _fmt(x1 * 100, 2))
        p.drawText(QRectF(X(x0) - 66, Y(y1) - 7, 60, 14), Qt.AlignmentFlag.AlignRight, _fmt(y1 * 100, 2))
        p.drawText(QRectF(X(x0) - 66, Y(y0) - 7, 60, 14), Qt.AlignmentFlag.AlignRight, _fmt(y0 * 100, 2))
        p.drawText(QRectF(X(x0), Y(y0) + 18, (x1 - x0) * esc, 14), Qt.AlignmentFlag.AlignCenter, "X (cm)")
        f.setPointSizeF(9)
        f.setBold(True)
        p.setFont(f)
        nivel = {0.0: "fundo"}.get(round(mp.nivel, 6), f"z = {_fmt(mp.nivel, 2)} m")
        p.drawText(QRectF(me, 6, self.width() - me, 18), Qt.AlignmentFlag.AlignLeft,
                   f"{cp.NOMES_PLANTA[mp.grandeza]} — plano {nivel}; faixas e curvas a cada {_fmt((hi - lo) / FAIXAS, 3)}")
        f.setBold(False)
        f.setPointSizeF(8)
        p.setFont(f)
        # legenda
        lx, ly, lw, lh = self.width() - md + 30, mt + 10, 16, (self.height() - mt - mb - 20)
        for i in range(FAIXAS):
            c = self._cor_val(lo + (i + 0.5) / FAIXAS * (hi - lo), lo, hi)
            p.fillRect(QRectF(lx, ly + lh * (1 - (i + 1) / FAIXAS), lw, lh / FAIXAS), QColor.fromRgbF(*c))
        p.setPen(QColor(50, 50, 50))
        for i in range(0, FAIXAS + 1, 2):
            v = lo + (hi - lo) * i / FAIXAS
            p.drawText(QRectF(lx + lw + 4, ly + lh * (1 - i / FAIXAS) - 7, 60, 14), Qt.AlignmentFlag.AlignLeft,
                       _fmt(v, 2))


class Vista3DTopologia(Vista3DCampo):
    """Q.5g3b: a topologia do B5, só os elementos com ρ̃ ≥ limite, coloridos pela densidade, com o bloco em sombra, o
    contorno, os pilares e as estacas."""

    def valor_fcd(self) -> float | None:
        return None                                     # a barra do B5 é de densidade, sem fcd

    def mostrar_topologia(self, topologia, bloco: Bloco, limite: float = 0.5, trelica=None) -> None:
        """`trelica`: o `bielas.ResultadoBT` da mesma base, desenhado por cima em linhas finas (compressão e tração
        nas cores do visualizador do bloco), para comparar o caminho de carga; None não desenha."""
        self.campo, self.bloco, self.reacoes = topologia, bloco, {}
        self.opcoes["limite"] = limite
        self.trelica = trelica
        self.redesenhar()

    @staticmethod
    def _isolinhas(poli):
        """Pedido do Eng. Rodrigo (28/11): malha de isolinhas da densidade em cinza médio, de 0,05 em 0,05, sobre a
        superfície (aparecem onde a densidade varia: nas faces do bloco e nos recortes)."""
        from vtkmodules.vtkFiltersCore import vtkContourFilter
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        cf = vtkContourFilter()
        cf.SetInputData(poli)
        for k, v in enumerate(np.arange(0.05, 1.0, 0.05)):
            cf.SetValue(k, float(v))
        cf.Update()
        mp = vtkPolyDataMapper()
        mp.SetInputData(cf.GetOutput())
        mp.ScalarVisibilityOff()
        a = vtkActor()
        a.SetMapper(mp)
        a.GetProperty().SetColor(0.50, 0.50, 0.50)
        a.GetProperty().SetLineWidth(1.0)
        return a

    def _trelica(self) -> list:
        from vtkmodules.vtkFiltersSources import vtkLineSource
        from vtkmodules.vtkFiltersCore import vtkTubeFilter
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        from estructo.fundacoes.blocos import vista as vb
        tre = getattr(self, "trelica", None)
        if tre is None:
            return []
        m = tre.modelo
        out = []
        for r in tre.barras:
            if abs(r.forca) < 1e-6 or not r.barra.ativa:
                continue
            ln = vtkLineSource()
            ln.SetPoint1(*m.nos[r.barra.i].xyz)
            ln.SetPoint2(*m.nos[r.barra.j].xyz)
            tubo = vtkTubeFilter()
            tubo.SetInputConnection(ln.GetOutputPort())
            tubo.SetRadius(0.012)
            tubo.SetNumberOfSides(10)
            mp = vtkPolyDataMapper()
            mp.SetInputConnection(tubo.GetOutputPort())
            a = vtkActor()
            a.SetMapper(mp)
            a.GetProperty().SetColor(*(vb.TRACAO if r.forca > 0 else vb.COMPRESSAO))
            out.append(a)
        return out

    def _atores(self) -> list:
        from vtkmodules.util.numpy_support import numpy_to_vtk
        from vtkmodules.vtkCommonCore import vtkLookupTable, vtkPoints
        from vtkmodules.vtkCommonDataModel import VTK_HEXAHEDRON, vtkCellArray, vtkUnstructuredGrid
        from vtkmodules.vtkFiltersCore import (
            vtkCleanPolyData, vtkPolyDataNormals, vtkTriangleFilter, vtkWindowedSincPolyDataFilter)
        from vtkmodules.vtkFiltersGeneral import vtkClipDataSet
        from vtkmodules.vtkFiltersGeometry import vtkDataSetSurfaceFilter
        from vtkmodules.vtkRenderingCore import vtkActor, vtkDataSetMapper, vtkPolyDataMapper
        from estructo.fundacoes.blocos.campo import VTK_DE_NAT
        top = self.campo
        m = top.malha
        cantos = m.elementos[:, :8]
        usados = np.unique(cantos)
        novo = -np.ones(len(m.nos), dtype=int)
        novo[usados] = np.arange(len(usados))
        hexa = novo[cantos][:, list(VTK_DE_NAT)]
        xyz = m.nos[usados]
        h = float(xyz[:, 2].max())
        pts = vtkPoints()
        pts.SetData(numpy_to_vtk(np.ascontiguousarray(xyz), deep=True))
        celulas = vtkCellArray()
        for hx in hexa:
            celulas.InsertNextCell(8, [int(i) for i in hx])
        ug = vtkUnstructuredGrid()
        ug.SetPoints(pts)
        ug.SetCells(VTK_HEXAHEDRON, celulas)
        # Q.5g3b (pedido do Eng. Rodrigo, 28/11: «representação mais refinada»): em vez dos cubos dos elementos, a
        # isosuperfície ρ̃ = limite, com a densidade levada aos nós (média dos elementos que tocam o nó), recortada
        # no volume do bloco (fica fechada nas faces) e suavizada (filtro sinc janelado, Taubin, 1995)
        rho_no = np.zeros(len(xyz))
        cont = np.zeros(len(xyz))
        np.add.at(rho_no, hexa.ravel(), np.repeat(top.densidade, 8))
        np.add.at(cont, hexa.ravel(), 1.0)
        rho_no /= np.maximum(cont, 1.0)
        arr = numpy_to_vtk(np.ascontiguousarray(rho_no, dtype=float), deep=True)
        arr.SetName("rho")
        ug.GetPointData().SetScalars(arr)
        limite = float(self.opcoes.get("limite", 0.5))
        # pedido do Eng. Rodrigo (28/11): a densidade em escala de cores. Camadas aninhadas: o sólido de ρ̃ ≥ cada nível
        # (do limite até 0,95), suavizado, colorido pelo valor da densidade (azul → vermelho), as de fora
        # semitransparentes para mostrar as de dentro; nas faces do bloco o recorte mostra a densidade de cada ponto
        lut = vtkLookupTable()
        lut.SetNumberOfTableValues(256)
        lut.SetTableRange(0.0, 1.0)
        for k in range(256):
            r, g, b = _arco_iris(k / 255)
            lut.SetTableValue(k, r, g, b, 1.0)
        lut.Build()
        niveis = [v for v in np.linspace(limite, 0.95, 4) if v <= 0.95 + 1e-9]
        camadas = []
        for k, nivel in enumerate(niveis):
            clip = vtkClipDataSet()
            clip.SetInputData(ug)
            clip.SetValue(float(nivel))
            clip.Update()
            if clip.GetOutput().GetNumberOfCells() == 0:
                continue
            sup0 = vtkDataSetSurfaceFilter()
            sup0.SetInputData(clip.GetOutput())
            sup0.Update()
            tri = vtkTriangleFilter()
            tri.SetInputData(sup0.GetOutput())
            tri.Update()
            limpo = vtkCleanPolyData()
            limpo.SetInputData(tri.GetOutput())
            limpo.Update()
            liso = vtkWindowedSincPolyDataFilter()
            liso.SetInputData(limpo.GetOutput())
            liso.SetNumberOfIterations(25)
            liso.SetPassBand(0.05)
            liso.BoundarySmoothingOff()
            liso.FeatureEdgeSmoothingOff()
            liso.NonManifoldSmoothingOn()
            liso.NormalizeCoordinatesOn()
            liso.Update()
            normais = vtkPolyDataNormals()
            normais.SetInputData(liso.GetOutput())
            normais.SetFeatureAngle(60.0)
            normais.Update()
            mp = vtkPolyDataMapper()
            mp.SetInputData(normais.GetOutput())
            mp.SetLookupTable(lut)
            mp.SetScalarRange(0.0, 1.0)
            mp.InterpolateScalarsBeforeMappingOn()
            a = vtkActor()
            a.SetMapper(mp)
            a.GetProperty().SetInterpolationToPhong()
            a.GetProperty().SetAmbient(0.25)
            a.GetProperty().SetDiffuse(0.80)
            a.GetProperty().SetSpecular(0.15)
            a.GetProperty().SetSpecularPower(20)
            ultima = k == len(niveis) - 1
            com_trelica = getattr(self, "trelica", None) is not None
            a.GetProperty().SetOpacity((0.75 if com_trelica else 1.0) if ultima else 0.22 + 0.12 * k)
            if self.opcoes.get("malha"):
                a.GetProperty().EdgeVisibilityOn()
                a.GetProperty().SetEdgeColor(0.15, 0.15, 0.15)
            camadas.append(a)
            camadas.append(self._isolinhas(normais.GetOutput()))
        sombra = vtkDataSetMapper()
        sombra.SetInputData(ug)
        sombra.ScalarVisibilityOff()
        a0 = vtkActor()
        a0.SetMapper(sombra)
        a0.GetProperty().SetColor(0.75, 0.77, 0.80)
        a0.GetProperty().SetOpacity(0.06)
        barra = barra_escala(lut, "Densidade", "%.2f")
        return [a0] + camadas + self._trelica() + self._contorno(xyz, h) + self._pilares_estacas(h) + [barra]


class JanelaBlocoFlexivel(QWidget):
    """Bloco flexível: campo de tensões 3D, cortes, reações e dimensionamento de uma combinação."""

    def __init__(self, bloco: Bloco, carga: Carregamento, parent: QWidget | None = None,
                 passo: float | None = None, envoltoria: fl.Envoltoria | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Bloco {bloco.id} — bloco flexível (sólido 3D)")
        self.bloco, self.carga, self.passo = bloco, carga, passo
        # Q.7 (D-650): aberta pelo processamento, com as combinações ELU do bloco e os resultados já dimensionados
        self.envoltoria = envoltoria
        self.combinacao = QComboBox()
        self.combinacao.setObjectName("combinacaoSolido")
        self.combinacao.setToolTip("Combinação ELU do processamento (a crítica é a de maior armadura inferior)")
        for c in (envoltoria.cargas if envoltoria is not None else (carga,)):
            self.combinacao.addItem(c.nome, c.nome)
        self.combinacao.setCurrentIndex(max(0, self.combinacao.findData(carga.nome)))
        self.combinacao.setVisible(envoltoria is not None)
        self.resultado: fl.ResultadoFlexivel | None = None
        self.campo_dados: cp.Campo | None = None

        self.campo = QComboBox()
        for k in cp.CAMPOS:
            self.campo.addItem(cp.NOMES[k], k)
        self.principais = QComboBox()
        for rot, k in PRINCIPAIS:
            self.principais.addItem(f"Tensões principais: {rot}", k)
        self.corte = QComboBox()
        for rot, k in (("Corte: não", None), ("Corte: x =", "x"), ("Corte: y =", "y")):
            self.corte.addItem(rot, k)
        self.posicao = QDoubleSpinBox()
        self.posicao.setDecimals(2)
        self.posicao.setSingleStep(0.05)
        self.posicao.setSuffix(" m")
        self.malha = QCheckBox("Malha")
        self.reacoes = QCheckBox("Reações")
        self.reacoes.setChecked(True)
        self.deformada = QSlider(Qt.Orientation.Horizontal)
        self.deformada.setRange(0, 20)
        self.deformada.setFixedWidth(110)
        self.rot_deformada = QLabel("deformada ×0")
        self.apagar = QComboBox()
        for k in range(FAIXAS):
            self.apagar.addItem("Todas as faixas" if k == 0 else f"Apagar {k} de {FAIXAS} faixas", k)
        self.botao = QPushButton("Calcular")
        barra = QHBoxLayout()
        for w in (self.combinacao, self.campo, self.principais, self.corte, self.posicao, self.malha, self.reacoes,
                  self.apagar, self.rot_deformada, self.deformada):
            barra.addWidget(w)
        barra.addStretch(1)
        barra.addWidget(self.botao)

        self.vista = Vista3DCampo()
        self.planta = PlantaCampo()
        self.grandeza_planta = QComboBox()
        for k in cp.GRANDEZAS_PLANTA:
            self.grandeza_planta.addItem(cp.NOMES_PLANTA[k], k)
        self.nivel_planta = QComboBox()
        for rot, k in (("Plano do fundo", "fundo"), ("Plano do meio", "meio"), ("Plano do topo", "topo")):
            self.nivel_planta.addItem(rot, k)
        aba_planta = QWidget()
        lp = QVBoxLayout(aba_planta)
        lp.setContentsMargins(0, 0, 0, 0)
        bp = QHBoxLayout()
        bp.addWidget(self.grandeza_planta)
        bp.addWidget(self.nivel_planta)
        bp.addStretch(1)
        lp.addLayout(bp)
        lp.addWidget(self.planta, 1)
        self.vistas = QTabWidget()
        self.vistas.addTab(self.vista, "3D")
        self.vistas.addTab(aba_planta, "Planta")
        # Q.5g3b: B5 otimização topológica (SIMP), só para comparar com a treliça B3
        self.topologia = None
        self.vista_topologia = Vista3DTopologia()
        self.fracao_b5 = QDoubleSpinBox()
        self.fracao_b5.setObjectName("fracaoB5")
        self.fracao_b5.setRange(0.10, 0.60)
        self.fracao_b5.setSingleStep(0.05)
        self.fracao_b5.setValue(0.30)
        self.fracao_b5.setToolTip("Fração do volume do bloco que a otimização pode usar")
        self.limite_b5 = QDoubleSpinBox()
        self.limite_b5.setObjectName("limiteB5")
        self.limite_b5.setRange(0.10, 0.90)
        self.limite_b5.setSingleStep(0.05)
        self.limite_b5.setValue(0.30)
        self.limite_b5.setToolTip("Densidade da camada de fora; as de dentro vão até 0,95, em escala de cores")
        self.trelica_b5 = None
        self.trelica_b5_visivel = QCheckBox("Treliça B3")
        self.trelica_b5_visivel.setObjectName("trelicaB5")
        self.trelica_b5_visivel.setChecked(True)
        self.trelica_b5_visivel.setToolTip("Desenha as barras da treliça (B3) por cima da topologia: vermelho "
                                           "compressão, azul tração")
        self.botao_b5 = QPushButton("Otimizar (B5)")
        self.botao_b5.setObjectName("otimizarB5")
        self.botao_b5.setToolTip("Otimização topológica (SIMP) da combinação mostrada, só com as cargas dos pilares. "
                                 "Só compara: não dimensiona nem vai à memória")
        self.resumo_b5 = QLabel("Otimização topológica só para comparar com a treliça (B3). Escolha a fração de "
                                "volume e clique em Otimizar.")
        self.resumo_b5.setObjectName("textoSecundario")
        self.resumo_b5.setWordWrap(True)
        aba_b5 = QWidget()
        lt = QVBoxLayout(aba_b5)
        lt.setContentsMargins(0, 0, 0, 0)
        bt_ = QHBoxLayout()
        for rot, w in (("Volume:", self.fracao_b5), ("Mostrar ρ ≥", self.limite_b5)):
            bt_.addWidget(QLabel(rot))
            bt_.addWidget(w)
        bt_.addWidget(self.trelica_b5_visivel)
        bt_.addWidget(self.botao_b5)
        bt_.addWidget(self.resumo_b5, 1)
        lt.addLayout(bt_)
        lt.addWidget(self.vista_topologia, 1)
        self.vistas.addTab(aba_b5, "Topologia (B5)")
        self.aba_b5 = aba_b5
        self.tab_dist = QTableWidget(0, 5)
        self.tab_dist.setHorizontalHeaderLabels(["Pilares", "L (m)", "Δw (mm)", "β = Δw/L", "Situação"])
        self.tab_dist.setToolTip("Distorção angular entre pilares do bloco; limite usual 1/500 (Skempton e "
                                 "MacDonald, 1956; Bjerrum, 1963)")
        self.secao = DesenhoSecao()
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        self.resumo.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.tab_reacoes = QTableWidget(0, 4)
        uf = un.unidade_de_apresentacao("forca")
        self.tab_reacoes.setHorizontalHeaderLabels(["Estaca", f"Rx ({uf})", f"Ry ({uf})", f"Rz ({uf})"])
        self.tab_dim = QTableWidget(0, 5)
        self.tab_dim.setHorizontalHeaderLabels(["Verificação", "Onde", "Solicitação", "Limite", "Situação"])
        for t in (self.tab_reacoes, self.tab_dim, self.tab_dist):
            t.verticalHeader().setVisible(False)
            t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            t.setAlternatingRowColors(True)
            t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            t.horizontalHeader().setStretchLastSection(True)
        self.avisos = QListWidget()
        lado = QWidget()
        cl = QVBoxLayout(lado)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.addWidget(self.resumo)
        cl.addWidget(QLabel(f"<b>Reações ({un.unidade_de_apresentacao('forca')})</b>"))
        cl.addWidget(self.tab_reacoes, 1)
        cl.addWidget(QLabel("<b>Distorção entre pilares</b> (limite 1/500)"))
        cl.addWidget(self.tab_dist, 1)
        # Q.7c: as reações da grelha (R3) e da placa (R4) sobre molas contra as do sólido, sob pedido (três malhas)
        self.tab_modelos = QTableWidget(0, 6)
        self.tab_modelos.setObjectName("tabelaModelos")
        self.tab_modelos.setHorizontalHeaderLabels(["Estaca", f"Sólido R5 ({uf})", f"Grelha R3 ({uf})", "Δ R3",
                                                    f"Placa R4 ({uf})", "Δ R4"])
        self.tab_modelos.setToolTip("Δ = (R − R5) / maior R5. R3 e R4 na malha mais fina da convergência (h/2, h/4, "
                                    "h/8). Só compara: o projeto do bloco flexível é pelo sólido.")
        for t in (self.tab_modelos,):
            t.verticalHeader().setVisible(False)
            t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            t.setAlternatingRowColors(True)
            t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            t.horizontalHeader().setStretchLastSection(True)
        self.botao_modelos = QPushButton("Comparar com grelha e placa")
        self.botao_modelos.setObjectName("compararModelos")
        self.nota_modelos = QLabel()
        self.nota_modelos.setWordWrap(True)
        aba_modelos = QWidget()
        lm = QVBoxLayout(aba_modelos)
        bm = QHBoxLayout()
        bm.addWidget(self.botao_modelos)
        bm.addWidget(self.nota_modelos, 1)
        lm.addLayout(bm)
        lm.addWidget(self.tab_modelos, 1)
        # Q.5g2: armadura inferior pelo sólido (B4, integração das tensões, D-651) ao lado do B3 e do B2
        self.tab_armaduras = QTableWidget(0, 4)
        self.tab_armaduras.setObjectName("tabelaArmaduras")
        self.tab_armaduras.setHorizontalHeaderLabels(["Método", "As x (cm²)", "As y (cm²)", "Observações"])
        self.tab_armaduras.setToolTip("B3 e B2 só com as cargas dos pilares (base da treliça); B4 do sólido da "
                                      "combinação. Só compara: o projeto do bloco flexível é pelas seções.")
        t = self.tab_armaduras
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        t.setAlternatingRowColors(True)
        t.setWordWrap(True)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        t.horizontalHeader().setStretchLastSection(True)
        self.botao_armaduras = QPushButton("Comparar armaduras (B3, B2 e sólido)")
        self.botao_armaduras.setObjectName("compararArmaduras")
        aba_armaduras = QWidget()
        la = QVBoxLayout(aba_armaduras)
        ba = QHBoxLayout()
        ba.addWidget(self.botao_armaduras)
        ba.addStretch(1)
        la.addLayout(ba)
        la.addWidget(self.tab_armaduras, 1)
        abas = QTabWidget()
        abas.addTab(self.secao, "Seção do corte")
        abas.addTab(self.tab_dim, "Dimensionamento")
        abas.addTab(aba_modelos, "Grelha e placa")
        abas.addTab(aba_armaduras, "Armaduras B3, B2 e sólido")
        self.tab_b5 = QTableWidget(0, 4)
        self.tab_b5.setObjectName("tabelaTrelicaTopologia")
        self.tab_b5.setHorizontalHeaderLabels(["Barra da treliça (B3)", "Tipo",
                                               f"Força ({un.unidade_de_apresentacao('forca')})", "Densidade B5"])
        self.tab_b5.setToolTip("Densidade média da topologia ao longo de cada barra com força da treliça: perto de 1, "
                               "a barra passa por onde a otimização pôs concreto; perto de 0, por onde ela esvaziou")
        t = self.tab_b5
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        t.setAlternatingRowColors(True)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        t.horizontalHeader().setStretchLastSection(True)
        abas.addTab(self.tab_b5, "Treliça na topologia (B5)")
        abas.addTab(self._aba_tirante(), "Tirante no corte × Blévot")
        abas.addTab(self.avisos, "Avisos")
        self.abas = abas
        topo = QSplitter(Qt.Orientation.Horizontal)
        topo.addWidget(self.vistas)
        topo.addWidget(lado)
        topo.setSizes([900, 300])
        centro = QSplitter(Qt.Orientation.Vertical)
        centro.addWidget(topo)
        centro.addWidget(abas)
        centro.setSizes([560, 240])
        coluna = QVBoxLayout(self)
        coluna.addLayout(barra)
        coluna.addWidget(centro, 1)

        self.botao.clicked.connect(self.calcular)
        self.botao_modelos.clicked.connect(self.comparar_modelos)
        self.botao_armaduras.clicked.connect(self.comparar_armaduras)
        self.botao_b5.clicked.connect(self.otimizar_topologia)
        self.limite_b5.valueChanged.connect(self._mostrar_topologia)
        self.trelica_b5_visivel.toggled.connect(self._mostrar_topologia)
        self.combinacao.currentIndexChanged.connect(self._trocar_combinacao)
        self.grandeza_planta.currentIndexChanged.connect(self._planta)
        self.nivel_planta.currentIndexChanged.connect(self._planta)
        for w in (self.campo, self.principais, self.corte, self.apagar):
            w.currentIndexChanged.connect(self._opcoes)
        self.posicao.valueChanged.connect(self._opcoes)
        self.malha.toggled.connect(self._opcoes)
        self.reacoes.toggled.connect(self._opcoes)
        self.deformada.valueChanged.connect(self._opcoes)
        self.vista.faixaEscolhida.connect(self._faixas_da_vista)

    # ------------------------------------------------------------------ cálculo e tela
    def _trocar_combinacao(self) -> None:
        if self.envoltoria is None:
            return
        nome = self.combinacao.currentData()
        self.carga = next(c for c in self.envoltoria.cargas if c.nome == nome)
        self.setWindowTitle(f"Bloco {self.bloco.id} — sólido 3D — {nome}")
        self._largar_comparacoes()
        self.calcular()

    def _largar_comparacoes(self) -> None:
        """As comparações feitas sob pedido (grelha e placa, armaduras e topologia) são da combinação anterior: saem da tela
        até serem pedidas de novo."""
        self.tab_modelos.setRowCount(0)
        self.nota_modelos.setText("")
        self.tab_armaduras.setRowCount(0)
        if self.topologia is None:
            return
        self.topologia = self.trelica_b5 = None
        self.barras_b5 = []
        self.tab_b5.setRowCount(0)
        self.resumo_b5.setText("A combinação mudou: clique em Otimizar para refazer a topologia.")
        self.vista_topologia.mostrar(None, self.bloco)

    def calcular(self) -> None:
        if self.envoltoria is not None:
            self.resultado = self.envoltoria.resultado(self.carga.nome)
        else:
            self.resultado = fl.calcular(self.bloco, self.carga, passo=self.passo)
        r = self.resultado.solido
        self.campo_dados = cp.montar(r)
        m = r.malha
        self.resumo.setText(
            f"<b>Análise linear (sólido 3D)</b><br>{len(m.elementos)} elementos de 20 nós, {len(m.nos)} nós; "
            f"deslocamento máximo {_fmt(float(np.abs(r.u).max()) * 1000, 3)} mm; equilíbrio (cargas + reações): "
            f"resíduo {r.residuo:.1e}; estacas: {r.apoio}.")
        self.tab_reacoes.setRowCount(0)
        soma = np.zeros(3)
        for k, v in r.reacoes.items():
            self._linha(self.tab_reacoes, [k] + [un.formatar_grandeza(x, "forca") for x in v[:3]])
            soma += v
        self._linha(self.tab_reacoes, ["Soma"] + [un.formatar_grandeza(x, "forca") for x in soma[:3]])
        self._preencher_dim()
        self.tab_dist.setRowCount(0)
        for d in cp.distorcoes(r):
            self._linha(self.tab_dist, [f"{d.pilar_a}–{d.pilar_b}", _fmt(d.distancia, 2), _fmt(d.dw, 3), d.razao,
                                        "ok" if d.atende else "acima de 1/500"])
        self._planta()
        self.avisos.clear()
        self.avisos.addItems([nas_unidades_da_tela(a) for a in self.resultado.avisos])
        self._limites_corte()
        self._opcoes()
        if self.tirante is None:
            self._posicao_padrao_tirante()
        self.tirante_no_corte()

    def comparar_modelos(self) -> None:
        """Q.7c: R3 e R4 da combinação mostrada contra o sólido dela (`comparacao.quadro_flexivel`)."""
        from estructo.fundacoes.blocos import comparacao as cmp
        if self.resultado is None:
            self.calcular()
        q = cmp.quadro_flexivel(self.bloco, self.carga, solido=self.resultado.solido)
        self.quadro_modelos = q
        t = self.tab_modelos
        t.setRowCount(0)
        escala = max(abs(v) for v in q.colunas["R5"]) or 1.0
        for k, est in enumerate(q.estacas):
            linha = [est, un.formatar_grandeza(q.colunas["R5"][k], "forca")]
            for nome in ("R3", "R4"):
                col = q.colunas.get(nome)
                linha += (["—", "—"] if col is None else
                          [un.formatar_grandeza(col[k], "forca"), f"{_fmt(100 * (col[k] - q.colunas['R5'][k]) / escala)} %"])
            self._linha(t, linha)
        partes = [f"{nome}: máx. {_fmt(100 * d)} % na {e}" for nome, (d, e) in q.diferencas.items()]
        partes += [f"{nome}: {m}" for nome, m in q.motivos.items()]
        partes += [f"{nome}: malha não convergiu (vale h/8)" for nome, c in q.convergencia.items() if not c.convergiu]
        self.nota_modelos.setText("; ".join(partes) + ".")

    def comparar_armaduras(self) -> None:
        """Q.5g2: B3 e B2 (base da treliça) e B4 (sólido da combinação mostrada), `comparacao.quadro_armaduras`."""
        from estructo.fundacoes.blocos import comparacao as cmp
        if self.resultado is None:
            self.calcular()
        self.quadro_armaduras = cmp.quadro_armaduras(self.bloco, self.carga, self.resultado.solido)
        t = self.tab_armaduras
        t.setRowCount(0)
        for m in self.quadro_armaduras:
            obs = "; ".join(([m.motivo] if m.motivo else []) + list(m.notas))
            self._linha(t, [m.metodo] + ["—" if v is None else _fmt(float(v), 2) for v in (m.as_x, m.as_y)] + [obs])
        t.resizeRowsToContents()

    def otimizar_topologia(self) -> None:
        """Q.5g3b: B5 da combinação mostrada (`topologia.otimizar`, fora da linha da interface) e a densidade ao longo
        das barras da treliça B3 na mesma base (só as cargas dos pilares, reações do R2, como o quadro de armaduras)."""
        from dataclasses import replace

        from estructo.fundacoes.blocos import bielas as bt
        from estructo.fundacoes.blocos import reacoes as rc
        from estructo.fundacoes.blocos import topologia as tp
        from estructo_ui.janelas.em_segundo_plano import executar
        bloco, carga, fracao, passo = self.bloco, self.carga, float(self.fracao_b5.value()), self.passo
        try:
            self.topologia = executar(lambda: tp.otimizar(bloco, carga, fracao=fracao, passo=passo),
                                      "Otimização topológica (B5)…", self)
        except (ValueError, rc.ForaDoDominio) as erro:
            self.resumo_b5.setText(f"⚠ B5 não calculado: {erro}")
            return
        so_pilares = replace(carga, com_peso_proprio=False)
        try:
            tre = bt.resolver(bt.montar(bloco, so_pilares, rc.rigido_6gl(bloco, so_pilares)), bloco)
            self.barras_b5 = tp.densidade_nas_barras(self.topologia, tre)
            self.trelica_b5 = tre
        except (rc.ForaDoDominio, ValueError, RuntimeError) as erro:
            self.barras_b5 = []
            self.trelica_b5 = None
            self.topologia.avisos.append(f"treliça B3 não fecha para comparar: {erro}")
        r = self.topologia
        ganho = 100 * (1 - r.historico[-1] / r.historico[0]) if r.historico and r.historico[0] else 0.0
        estado = "convergiu" if r.convergiu else "sem convergir"
        self.resumo_b5.setText(f"{len(r.densidade)} elementos; {r.iteracoes} iterações ({estado}); volume "
                               f"{_fmt(100 * r.fracao, 0)} % do bloco; flexibilidade {_fmt(ganho, 0)} % menor que a "
                               "do bloco de densidade uniforme. Só compara.")
        t = self.tab_b5
        t.setRowCount(0)
        from estructo.fundacoes.blocos import vista as vb
        for x in sorted(self.barras_b5, key=lambda x: x.densidade):
            self._linha(t, [x.nome, vb.ROTULO_TIPO.get(x.tipo, x.tipo), un.formatar_grandeza(x.forca, "forca"),
                              _fmt(x.densidade, 2)])
        self.avisos.addItems([nas_unidades_da_tela(f"B5: {a}") for a in r.avisos])
        self._mostrar_topologia()

    def _mostrar_topologia(self) -> None:
        if self.topologia is not None:
            self.vista_topologia.mostrar_topologia(
                self.topologia, self.bloco, float(self.limite_b5.value()),
                self.trelica_b5 if self.trelica_b5_visivel.isChecked() else None)

    def _planta(self) -> None:
        if self.resultado is None:
            return
        self.planta.mostrar(cp.mapa_planta(self.resultado.solido, self.grandeza_planta.currentData(),
                                           self.nivel_planta.currentData()), self.bloco)

    def _limites_corte(self) -> None:
        eixo = self.corte.currentData() or "x"
        v = [q[0 if eixo == "x" else 1] for q in self.bloco.contorno]
        self.posicao.blockSignals(True)
        self.posicao.setRange(min(v), max(v))
        self.posicao.blockSignals(False)

    def _opcoes(self) -> None:
        self.rot_deformada.setText(f"deformada ×{self.deformada.value()}")
        if self.campo_dados is None:
            return
        self._limites_corte()
        eixo = self.corte.currentData()
        corte = None if eixo is None else (eixo, float(self.posicao.value()))
        self.vista.mostrar(self.campo_dados, self.bloco, self.resultado.solido.reacoes,
                           campo=self.campo.currentData(), principais=self.principais.currentData(), corte=corte,
                           malha=self.malha.isChecked(), deformada=float(self.deformada.value()),
                           apagar_abaixo=int(self.apagar.currentData()), reacoes=self.reacoes.isChecked())
        self.secao.mostrar(None if corte is None else so.secao(self.resultado.solido, *corte))

    # ------------------------------------------------------------------ Q.8b14 tirante no corte × Blévot
    def _aba_tirante(self) -> QWidget:
        """«Tirante no corte × Blévot» das referências do All-Block: a tração do sólido num corte vertical (× γf)
        contra o tirante de Blévot (`blocos.tirante_corte`)."""
        uf = un.unidade_de_apresentacao("forca")
        aba = QWidget()
        lt = QVBoxLayout(aba)
        l1 = QHBoxLayout()
        self.tir_eixo = QComboBox()
        self.tir_eixo.addItem("x =", "x")
        self.tir_eixo.addItem("y =", "y")
        self.tir_pos = QDoubleSpinBox()
        self.tir_pos.setDecimals(2)
        self.tir_pos.setRange(-50.0, 50.0)
        self.tir_pos.setSingleStep(0.05)
        self.tir_pos.setSuffix(" m")
        self.tir_gama = QDoubleSpinBox()
        self.tir_gama.setDecimals(2)
        self.tir_gama.setRange(1.0, 2.0)
        self.tir_gama.setSingleStep(0.05)
        self.tir_gama.setValue(1.4)
        self.tir_mao = QCheckBox("Blévot à mão")
        self.tir_mao.setToolTip("Fora do automático (um pilar no centro de 2 ou 4 estacas em quadrado), dê P, e, ap "
                                "e d; vale a fórmula de 2 estacas, T = γf·P·(2e − ap)/(8d)")
        self.tir_P, self.tir_e, self.tir_ap, self.tir_d = (QDoubleSpinBox() for _ in range(4))
        for w, suf, mx in ((self.tir_P, f" {uf}", 1e5), (self.tir_e, " m", 50.0), (self.tir_ap, " m", 10.0),
                           (self.tir_d, " m", 10.0)):
            w.setDecimals(2 if w is self.tir_P else 3)
            w.setRange(0.0, mx)
            w.setSuffix(suf)
            w.setEnabled(False)
        self.tir_mao.toggled.connect(self._tirante_mao)
        self.tir_botao = QPushButton("Refazer o corte")
        self.tir_botao.clicked.connect(self.tirante_no_corte)
        for rot, w in (("Corte", self.tir_eixo), ("posição", self.tir_pos), ("γf", self.tir_gama), (None, self.tir_mao),
                       ("P", self.tir_P), ("e", self.tir_e), ("ap", self.tir_ap), ("d", self.tir_d)):
            if rot:
                l1.addWidget(QLabel(rot))
            l1.addWidget(w)
        l1.addWidget(self.tir_botao)
        l1.addStretch(1)
        lt.addLayout(l1)
        self.tab_tirante = QTableWidget(0, 2)
        self.tab_tirante.setObjectName("tabelaTiranteCorte")
        self.tab_tirante.setHorizontalHeaderLabels(["Grandeza", "Valor"])
        t = self.tab_tirante
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        t.horizontalHeader().setStretchLastSection(True)
        lt.addWidget(t, 1)
        self.nota_tirante = QLabel("Sem fissuração, o concreto do sólido leva a tração: a comparação é de ordem de "
                                   "grandeza do caminho de carga, não verificação do bloco.")
        self.nota_tirante.setWordWrap(True)
        lt.addWidget(self.nota_tirante)
        self.tirante = None
        return aba

    def _tirante_mao(self, ligado: bool) -> None:
        for w in (self.tir_P, self.tir_e, self.tir_ap, self.tir_d):
            w.setEnabled(ligado)

    def _preencher_dados_tirante(self, dados) -> None:
        uf = un.unidade_de_apresentacao("forca")
        for w, v in ((self.tir_P, un.de_interna(dados.P, "forca", uf)), (self.tir_e, dados.e),
                     (self.tir_ap, dados.ap), (self.tir_d, dados.d)):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)

    def tirante_no_corte(self) -> None:
        from estructo.fundacoes.blocos import tirante_corte as tc
        from estructo.fundacoes.blocos.criterios import parametros
        if self.resultado is None:
            self.calcular()
        dados = None
        if self.tir_mao.isChecked():
            uf = un.unidade_de_apresentacao("forca")
            dados = tc.DadosBlevot(2, un.para_interna(self.tir_P.value(), "forca", uf), self.tir_e.value(),
                                   self.tir_ap.value(), self.tir_d.value())
        try:
            d_linha = parametros().d_linha(self.bloco)
        except Exception:                                    # noqa: BLE001  critérios sem projeto aberto
            d_linha = None
        self.tirante = r = tc.calcular(self.bloco, self.carga, self.resultado.solido, self.tir_eixo.currentData(),
                                       float(self.tir_pos.value()), float(self.tir_gama.value()), dados, d_linha)
        if r.dados is not None and not self.tir_mao.isChecked():
            self._preencher_dados_tirante(r.dados)
        linhas = [(f"Tirante no corte {r.eixo} = {_fmt(r.posicao, 2)} m (sólido × γf)", _f(r.solido)),
                  ("Centro da tração (altura)", f"{_fmt(r.z_tirante, 2)} m"),
                  (f"Blévot, Nd = γf·P ({'à mão, 2 estacas' if self.tir_mao.isChecked() else 'automático'})",
                   "—" if r.blevot is None else _f(r.blevot)),
                  ("Sólido / Blévot", "—" if r.razao is None else _fmt(r.razao, 2))]
        if r.motivo:
            linhas.append(("Sem Blévot automático", r.motivo + "; preencha à mão, se quiser o oráculo"))
        t = self.tab_tirante
        t.setRowCount(0)
        for linha in linhas:
            self._linha(t, linha)
        t.resizeRowsToContents()

    def _posicao_padrao_tirante(self) -> None:
        """Corte padrão: plano x pelo pilar (no bloco de um pilar), onde o tirante do Blévot é máximo."""
        xs = [p.x for p in self.bloco.pilares] or [0.0]
        self.tir_pos.setValue(sum(xs) / len(xs))

    def _faixas_da_vista(self, k: int) -> None:
        """Dois cliques na barra de cores da vista: o seletor «Apagar k de 10 faixas» acompanha."""
        self.apagar.blockSignals(True)
        self.apagar.setCurrentIndex(self.apagar.findData(k))
        self.apagar.blockSignals(False)

    def escolher(self, campo: str = "σ3", principais: str | None = None, corte=None, malha=False, deformada=0,
                 apagar=0) -> None:
        """Ajusta os seletores (testes e capturas)."""
        for w in (self.campo, self.principais, self.corte, self.apagar):
            w.blockSignals(True)
        self.campo.setCurrentIndex(self.campo.findData(campo))
        self.principais.setCurrentIndex(self.principais.findData(principais))
        self.corte.setCurrentIndex(self.corte.findData(None if corte is None else corte[0]))
        self.apagar.setCurrentIndex(apagar)
        for w in (self.campo, self.principais, self.corte, self.apagar):
            w.blockSignals(False)
        self._limites_corte()
        self.posicao.blockSignals(True)
        if corte is not None:
            self.posicao.setValue(corte[1])
        self.posicao.blockSignals(False)
        self.malha.blockSignals(True)
        self.malha.setChecked(malha)
        self.malha.blockSignals(False)
        self.deformada.blockSignals(True)
        self.deformada.setValue(deformada)
        self.deformada.blockSignals(False)
        self._opcoes()

    def _preencher_dim(self) -> None:
        t = self.tab_dim
        t.setRowCount(0)
        r = self.resultado
        for eixo, d in r.direcoes.items():
            self._linha(t, [f"As inferior ({eixo})", f"{d.inferior.origem}, {eixo} = {_fmt(d.inferior.posicao, 2)}",
                            f"M = {_m(d.inferior.M)}", f"{_fmt(d.as_inf * 1e4, 2)} cm²",
                            "ok" if d.inferior.armadura.ok else "x/d acima do limite"])
            if d.superior is not None:
                self._linha(t, [f"As superior ({eixo})", f"{eixo} = {_fmt(d.superior.posicao, 2)}",
                                f"M = {_m(d.superior.M)}", f"{_fmt(d.as_sup * 1e4, 2)} cm²",
                                "ok" if d.superior.armadura.ok else "x/d acima do limite"])
        for c in r.cortantes:
            self._linha(t, [f"Cortante {c.pilar} {c.lado}", f"{c.motivo}, b2 = {_fmt(c.b2, 2)} m",
                            f"V = {_f(c.V)}", f"Tm {_f(c.Tm)} / VRd1 {_f(c.VRd1)}",
                            "atende" if c.atende else "NÃO ATENDE"])
        for p in r.puncao:
            self._linha(t, [f"Punção {p.elemento}", f"{p.contorno}, u = {_fmt(p.u, 2)} m" + (f" ({p.nota})" if p.nota else ""),
                            f"τ = {_fmt(p.tau / 1000, 3)} MPa", f"{_fmt(p.limite / 1000, 3)} MPa",
                            "atende" if p.atende else "NÃO ATENDE"])
        for c in r.local:
            self._linha(t, [f"Cortante local {c.estaca}", "CEB-70 6.4", f"R = {_f(c.reacao)}",
                            f"Rm = {_f(c.limite)}", "atende" if c.atende else "NÃO ATENDE"])

    @staticmethod
    def _linha(t: QTableWidget, valores) -> None:
        i = t.rowCount()
        t.insertRow(i)
        for j, v in enumerate(valores):
            t.setItem(i, j, QTableWidgetItem(str(v)))
