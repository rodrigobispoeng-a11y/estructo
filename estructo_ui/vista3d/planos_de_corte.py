"""Planos de corte da vista 3D (pedido do Eng. Rodrigo de 22/12/2026, como no Trimble Connect e no Viewer 3D).

A ferramenta «Plano de corte pela face» cria o plano na face clicada, paralelo a X, Y ou Z quando a face está a até
10° do eixo. Concluído, o plano some e fica só a tesoura na face; o clique na tesoura acende o plano, que então se
arrasta para a frente ou para trás, inverte ou apaga. `PlanosDeCorte` é a parte da `Vista3D` que cuida disso;
`CamadaPlanos` desenha."""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import Qt

from estructo.cena3d import CaixaCorte, PlanoCorte, RegiaoCorte
from estructo.geometria.secao_corte import alinhar_ao_eixo, distancia_ao_longo, poligono_do_plano_na_caixa

COR_PLANO = (1.0, 0.86, 0.45)          # plano aceso: âmbar transparente
OPACIDADE_PLANO = 0.25
COR_BORDA_PLANO = (0.95, 0.72, 0.05)
RAIO_ICONE_PLANO_PX = 15               # raio do círculo da tesoura, em pixels da tela (vezes a escala do monitor)
GRAUS_ALINHAR = 10.0                   # face a até 10° de um eixo: o plano fica paralelo ao eixo
FOLGA_FACE = 0.002                     # m: o plano nasce encostado na face, sem cortar nada
MAX_PLANOS = 6                         # como no Viewer 3D
TITULO_PLANOS = "Planos de corte"      # a região salva com este título volta como planos, não como corte da planta
ATRASO_PREVIA_MS = 35


def direcao_do_plano(normal) -> str:
    """X, Y ou Z com a normal no eixo; Livre nas outras."""
    for k, eixo in enumerate("XYZ"):
        if abs(abs(normal[k]) - 1.0) <= 1e-9:
            return eixo
    return "Livre"


def descricao_do_plano(plano: PlanoCorte) -> str:
    direcao = direcao_do_plano(plano.normal)
    if direcao == "Livre":
        graus = math.degrees(math.acos(min(1.0, abs(plano.normal[2]))))
        return f"Plano inclinado · {graus:.0f}°"
    valor = f"{plano.ponto['XYZ'.index(direcao)]:.2f}".replace(".", ",")
    return f"Plano Z · cota {valor} m" if direcao == "Z" else f"Plano {direcao} · {direcao} = {valor} m"


def corte_dos_planos(planos):
    """O corte da cena: nenhum, um plano ou a região entre os planos (fica o que está do lado mantido de todos)."""
    if not planos:
        return None
    if len(planos) == 1:
        return planos[0]
    olhar = tuple(planos[-1].normal)
    return RegiaoCorte(tuple(planos), TITULO_PLANOS, olhar)


def _imagem_tesoura(raio: int, traco: str):
    """Tesoura num círculo branco, o símbolo de corte do Trimble (o mesmo desenho do Viewer 3D)."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QImage, QPainter, QPen
    lado = 2 * raio + 4
    img = QImage(lado, lado, QImage.Format.Format_RGBA8888)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(lado / 2, lado / 2)
    p.setPen(QPen(QColor(18, 30, 46, 90), max(1.0, raio / 15)))
    p.setBrush(QColor("#FFFFFF"))
    p.drawEllipse(QPointF(0, 0), raio, raio)
    p.scale(raio / 17, raio / 17)
    p.setPen(QPen(QColor(traco), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawLine(QPointF(8.5, -6.5), QPointF(-3.4, 2.8))
    p.drawLine(QPointF(8.5, 6.5), QPointF(-3.4, -2.8))
    for y in (-4.8, 4.8):
        p.drawEllipse(QPointF(-5.8, y), 2.6, 2.6)
    p.end()
    return img


class CamadaPlanos:
    """O que se vê dos planos: a tesoura de cada um e, no aceso (ou na prévia), a face âmbar, a borda e as setas."""

    def __init__(self, renderer) -> None:
        self.renderer = renderer
        self.pontos: list[tuple] = []          # (ponto, aceso) de cada tesoura
        self.setas: tuple | None = None        # (ponto, normal) do plano aceso
        self.escala = 1.0
        self._cena: list = []                  # atores 3D: face e borda
        self._tela: list = []                  # atores 2D: tesouras e setas
        self._texturas: dict = {}
        self._observador = renderer.ren.AddObserver("StartEvent", lambda *_: self.atualizar())

    def definir(self, pontos, contorno=(), setas=None, preenchido: bool = True, escala: float = 1.0) -> None:
        self.pontos, self.setas, self.escala = list(pontos), setas, max(1.0, float(escala))
        for ator in self._cena:
            self.renderer.ren.RemoveActor(ator)
        self._cena = []
        if len(contorno) >= 3:
            self._montar_plano(contorno, preenchido)
        self.atualizar()

    def _montar_plano(self, contorno, preenchido: bool) -> None:
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        n = len(contorno)
        pts = vtkPoints()
        for q in contorno:
            pts.InsertNextPoint(*q)
        for face in ((True, False) if preenchido else (False,)):
            celulas = vtkCellArray()
            ids = range(n) if face else (*range(n), 0)
            celulas.InsertNextCell(n if face else n + 1)
            for i in ids:
                celulas.InsertCellPoint(i)
            poly = vtkPolyData()
            poly.SetPoints(pts)
            (poly.SetPolys if face else poly.SetLines)(celulas)
            mapper = vtkPolyDataMapper()
            mapper.SetInputData(poly)
            ator = vtkActor()
            ator.SetMapper(mapper)
            ator.PickableOff()
            pr = ator.GetProperty()
            pr.LightingOff()
            pr.SetColor(*(COR_PLANO if face else COR_BORDA_PLANO))
            if face:
                pr.SetOpacity(OPACIDADE_PLANO)
            else:
                pr.SetLineWidth(2.0 * self.escala if preenchido else 1.5 * self.escala)
            self.renderer.ren.AddActor(ator)
            self._cena.append(ator)

    def _textura(self, raio: int, aceso: bool):
        chave = (raio, aceso)
        if chave not in self._texturas:
            from vtkmodules.util.numpy_support import numpy_to_vtk
            from vtkmodules.vtkCommonDataModel import vtkImageData
            from vtkmodules.vtkRenderingCore import vtkTexture
            img = _imagem_tesoura(raio, "#C98A00" if aceso else "#4A5462")
            a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.width(), 4)[::-1].copy()
            dados = vtkImageData()
            dados.SetDimensions(img.width(), img.height(), 1)
            dados.GetPointData().SetScalars(numpy_to_vtk(a.reshape(-1, 4), deep=True))
            t = vtkTexture()
            t.SetInputData(dados)
            t.InterpolateOn()
            self._texturas[chave] = (t, img.width())
        return self._texturas[chave]

    def na_frente(self, p) -> bool:
        cam = self.renderer.ren.GetActiveCamera()
        if cam.GetParallelProjection():
            return True
        o, d = cam.GetPosition(), cam.GetDirectionOfProjection()
        return sum((p[i] - o[i]) * d[i] for i in range(3)) > 1e-6

    def atualizar(self) -> None:
        """Tesouras e setas nos pixels da câmera atual (chamado antes de cada quadro)."""
        ren = self.renderer.ren
        for ator in self._tela:
            ren.RemoveViewProp(ator)
        self._tela = []
        raio = round(RAIO_ICONE_PLANO_PX * self.escala)
        if self.setas is not None and self.na_frente(self.setas[0]):
            self._montar_setas(*self.setas, raio)
        for ponto, aceso in self.pontos:
            if self.na_frente(ponto):
                self._montar_tesoura(self.renderer.ponto_na_tela(ponto), raio, aceso)

    def _poligono_na_tela(self, pontos, tcoords=None):
        from vtkmodules.vtkCommonCore import vtkFloatArray, vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkPolyDataMapper2D
        pts, celulas = vtkPoints(), vtkCellArray()
        celulas.InsertNextCell(len(pontos))
        for i, (x, y) in enumerate(pontos):
            pts.InsertNextPoint(x, y, 0.0)
            celulas.InsertCellPoint(i)
        poly = vtkPolyData()
        poly.SetPoints(pts)
        poly.SetPolys(celulas)
        if tcoords is not None:
            tc = vtkFloatArray()
            tc.SetNumberOfComponents(2)
            for t in tcoords:
                tc.InsertNextTuple2(*t)
            poly.GetPointData().SetTCoords(tc)
        mapper = vtkPolyDataMapper2D()
        mapper.SetInputData(poly)
        return mapper

    def _adicionar_2d(self, ator) -> None:
        ator.PickableOff()
        self.renderer.ren.AddViewProp(ator)
        self._tela.append(ator)

    def _montar_tesoura(self, centro, raio: int, aceso: bool) -> None:
        from vtkmodules.vtkRenderingCore import vtkTexturedActor2D
        textura, lado = self._textura(raio, aceso)
        x, y = (round(c) - lado // 2 for c in centro)
        ator = vtkTexturedActor2D()
        ator.SetMapper(self._poligono_na_tela([(x, y), (x + lado, y), (x + lado, y + lado), (x, y + lado)],
                                              [(0, 0), (1, 0), (1, 1), (0, 1)]))
        ator.SetTexture(textura)
        self._adicionar_2d(ator)

    def _montar_setas(self, ponto, normal, raio: int) -> None:
        from vtkmodules.vtkRenderingCore import vtkActor2D
        ax, ay = self.renderer.ponto_na_tela(ponto)
        passo = 60 * self.renderer_metros_por_pixel(ponto)
        bx, by = self.renderer.ponto_na_tela(tuple(ponto[i] + normal[i] * passo for i in range(3)))
        dx, dy = bx - ax, by - ay
        comp = math.hypot(dx, dy)
        if comp < 12:                              # de frente para o plano: a seta não tem direção na tela
            return
        ux, uy, e = dx / comp, dy / comp, self.escala
        for s in (1, -1):
            x, y = ax + s * ux * (raio + 21 * e), ay + s * uy * (raio + 21 * e)
            cx, cy = x - s * ux * 16 * e, y - s * uy * 16 * e
            ator = vtkActor2D()
            ator.SetMapper(self._poligono_na_tela([(x, y), (cx - uy * 6 * e, cy + ux * 6 * e),
                                                   (cx + uy * 6 * e, cy - ux * 6 * e)]))
            ator.GetProperty().SetColor(*COR_BORDA_PLANO)
            self._adicionar_2d(ator)

    def renderer_metros_por_pixel(self, ponto) -> float:
        cam = self.renderer.ren.GetActiveCamera()
        altura = max(1, self.renderer.ren.GetSize()[1])
        if cam.GetParallelProjection():
            return 2.0 * cam.GetParallelScale() / altura
        o, d = cam.GetPosition(), cam.GetDirectionOfProjection()
        fundo = max(1e-3, sum((ponto[i] - o[i]) * d[i] for i in range(3)))
        return 2.0 * fundo * math.tan(math.radians(cam.GetViewAngle()) / 2.0) / altura


class PlanosDeCorte:
    """Parte da `Vista3D`: a lista de planos, qual está aceso, a ferramenta de criar pela face e o arrasto."""

    def _iniciar_planos_de_corte(self) -> None:
        from PySide6.QtCore import QTimer
        self.planos_da_vista: list[PlanoCorte] = []
        self.plano_aceso: int | None = None
        self.corte_pela_face = False
        self._previa_plano: PlanoCorte | None = None
        self._puxando: dict | None = None
        self._camada_planos: CamadaPlanos | None = None
        self.barra_plano = None
        self._relogio_previa_plano = QTimer(self)
        self._relogio_previa_plano.setSingleShot(True)
        self._relogio_previa_plano.timeout.connect(self._atualizar_previa_plano)
        self._pixel_previa_plano = None

    # --- estado --------------------------------------------------------------------------------
    @property
    def plano_concluido(self) -> bool:
        return bool(self.planos_da_vista) and self.plano_aceso is None

    @property
    def icone_plano_escolhido(self) -> bool:
        """Há um plano aceso: o Delete da janela principal apaga o plano, não os elementos."""
        return self.plano_aceso is not None

    def plano_ligado(self) -> str | None:
        """Direção do plano aceso (ou do último): X, Y, Z ou Livre; None sem plano."""
        marcado = next((d for d, a in self.planos.items() if a.isChecked()), None)
        if marcado is not None or not self.planos_da_vista:
            return marcado
        return direcao_do_plano(self.planos_da_vista[-1 if self.plano_aceso is None else self.plano_aceso].normal)

    def limpar_planos(self) -> None:
        """Tira todos os planos (o corte da cena é de quem chama)."""
        self.planos_da_vista = []
        self.plano_aceso = None
        self._puxando = None

    def definir_planos(self, planos, aceso: int | None = None) -> None:
        self.planos_da_vista = list(planos)
        self.cena.cortar(corte_dos_planos(self.planos_da_vista))
        self.acender_plano(aceso)

    # --- criar pela face -----------------------------------------------------------------------
    def definir_corte_pela_face(self, ligado: bool) -> None:
        """Liga a ferramenta: o ponteiro mostra a tesoura na face e o clique cria o plano nela."""
        if ligado:
            self.definir_modo_medicao(None)
            self.encerrar_volumetria()
            self.cancelar_caixa_livre()
            self.acender_plano(None)
        self.corte_pela_face = bool(ligado)
        self.acao_corte_face.blockSignals(True)
        self.acao_corte_face.setChecked(self.corte_pela_face)
        self.acao_corte_face.blockSignals(False)
        self._previa_plano = None
        self._pixel_previa_plano = None
        self._relogio_previa_plano.stop()
        self.setCursor(Qt.CursorShape.CrossCursor) if ligado else self.unsetCursor()
        self._desenhar_planos()
        self.desenhar()

    def _face_no_pixel(self, x: int, y: int):
        """(ponto, normal) da face mais perto da câmera sob o pixel: estrutura ou modelo de IFC."""
        achado = self.renderer.ponto_na_superficie(x, y)
        ponto, normal = (achado[0], achado[1]) if achado is not None else (None, None)
        if self.face_ifc is not None:
            ifc = self.face_ifc(x, y)
            cam = self.renderer.ren.GetActiveCamera().GetPosition()
            if ifc is not None and (ponto is None or math.dist(cam, ifc[0]) < math.dist(cam, ponto) - 1e-6):
                ponto, normal = ifc
        return None if ponto is None or not any(normal) else (ponto, normal)

    def plano_da_face(self, x: int, y: int) -> PlanoCorte | None:
        """Plano encostado na face sob o pixel, que tira o lado do observador quando empurrado para dentro."""
        achado = self._face_no_pixel(x, y)
        raio = self.renderer.raio_no_pixel(x, y)
        if achado is None or raio is None:
            return None
        ponto, normal = achado
        if sum(normal[i] * raio[1][i] for i in range(3)) > 0:      # a normal da face aponta para quem olha
            normal = tuple(-c for c in normal)
        fora = alinhar_ao_eixo(normal, GRAUS_ALINHAR)
        return PlanoCorte(tuple(float(ponto[i]) + fora[i] * FOLGA_FACE for i in range(3)),
                          tuple(-c if c else 0.0 for c in fora))

    def criar_plano_na_face(self, x: int, y: int) -> bool:
        plano = self.plano_da_face(x, y)
        if plano is None:
            return False
        if len(self.planos_da_vista) >= MAX_PLANOS:
            self.definir_corte_pela_face(False)
            self._mostrar_barra_plano(f"Até {MAX_PLANOS} planos de corte. Apague um para criar outro.")
            return False
        planos = list(self.planos_da_vista)
        self._tirar_manipulador()
        self._desmarcar_planos()                   # os planos continuam; os itens X, Y, Z e Livre são dos prontos
        self.caixa_corte.blockSignals(True)
        self.caixa_corte.setChecked(False)
        self.caixa_corte.blockSignals(False)
        self._desmarcar_corte_planta()
        self.definir_corte_pela_face(False)
        self.definir_planos([*planos, plano], len(planos))
        return True

    def _pedir_previa_plano(self, x: int, y: int) -> None:
        self._pixel_previa_plano = (x, y)
        if not self._relogio_previa_plano.isActive():
            self._relogio_previa_plano.start(ATRASO_PREVIA_MS)

    def _atualizar_previa_plano(self) -> None:
        if not self.corte_pela_face or self._pixel_previa_plano is None or self.fechada:
            return
        previa = self.plano_da_face(*self._pixel_previa_plano)
        if previa != self._previa_plano:
            self._previa_plano = previa
            self._desenhar_planos()
            self.desenhar()

    # --- acender, concluir, inverter, apagar ---------------------------------------------------
    def acender_plano(self, indice: int | None) -> None:
        """Plano `indice` em edição (âmbar, com setas e barra) ou, com None, nenhum: ficam só as tesouras."""
        if indice is not None and not 0 <= indice < len(self.planos_da_vista):
            indice = None
        if self._manipulador is not None and self.planos_da_vista:
            self._manipulador.Off()
            self._manipulador = None
        self.plano_aceso = indice
        if indice is not None:
            self.selecionar_marcacao(None)
            if self._plano_gira() and self.interator is not None:
                self._manipular_plano(self._caixa_mostrada() or self.cena.caixa())
        self.concluir_plano_acao.setEnabled(indice is not None)
        self.inverter_plano_acao.setEnabled(indice is not None)
        self.excluir_plano_acao.setEnabled(bool(self.planos_da_vista))
        self._desenhar_planos()
        self.desenhar()

    def _plano_gira(self) -> bool:
        """Só o «Plano de corte livre» gira; os outros andam para a frente e para trás."""
        return self.planos["Livre"].isChecked() and len(self.planos_da_vista) == 1

    def concluir_plano(self) -> bool:
        """Fim da edição: o plano some e fica a tesoura na face. O corte continua."""
        if isinstance(self.cena.corte, CaixaCorte) and self._manipulador is not None:
            # caixa concluída, como no Trimble: some o manipulador amarelo; ficam as arestas finas da caixa
            self._manipulador.Off()
            self._manipulador = None
            self.concluir_plano_acao.setEnabled(False)
            self.desenhar()
            return True
        if self.plano_aceso is None:
            return False
        self.acender_plano(None)
        return True

    def inverter_plano(self) -> bool:
        """O plano aceso passa a tirar o outro lado."""
        k = self.plano_aceso
        if k is None:
            return False
        p = self.planos_da_vista[k]
        self.planos_da_vista[k] = PlanoCorte(p.ponto, tuple(-c if c else 0.0 for c in p.normal))
        self.definir_planos(self.planos_da_vista, k)
        return True

    def excluir_plano(self) -> bool:
        """Apaga o plano aceso (ou o último); sem nenhum, o modelo volta inteiro."""
        if not self.planos_da_vista:
            return False
        k = len(self.planos_da_vista) - 1 if self.plano_aceso is None else self.plano_aceso
        resto = [p for i, p in enumerate(self.planos_da_vista) if i != k]
        self._tirar_manipulador()
        self._desmarcar_planos()
        self.definir_planos(resto)
        return True

    def escolher_icone_plano(self, escolhido: bool = True) -> None:
        if not escolhido:
            if self.plano_aceso is not None:
                self.acender_plano(None)
        elif self.plano_aceso is None and self.planos_da_vista:
            self.acender_plano(len(self.planos_da_vista) - 1)

    # --- tesoura e arrasto ---------------------------------------------------------------------
    def centro_do_icone_plano(self) -> tuple[float, float, float] | None:
        return tuple(self.planos_da_vista[-1].ponto) if self.planos_da_vista else None

    def _escala_da_tela(self) -> float:
        return float(self.devicePixelRatioF() or 1.0)

    def tesoura_no_pixel(self, x: int, y: int) -> int | None:
        """O plano cuja tesoura está sob o pixel (a mais perto), ou None."""
        raio = (RAIO_ICONE_PLANO_PX + 3) * self._escala_da_tela()
        perto = [(math.dist(self.pixel_do_ponto(p.ponto), (x, y)), k) for k, p in enumerate(self.planos_da_vista)
                 if self._camada_planos is None or self._camada_planos.na_frente(p.ponto)]
        perto = [q for q in perto if q[0] <= raio]
        return min(perto)[1] if perto else None

    def _sobre_o_plano(self, k: int, x: int, y: int) -> bool:
        pts = [self.pixel_do_ponto(q) for q in self.contorno_do_plano(self.planos_da_vista[k])]
        dentro = False
        for i, (xi, yi) in enumerate(pts):
            xj, yj = pts[i - 1]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                dentro = not dentro
        return dentro

    def pegar_plano(self, x: int, y: int) -> bool:
        """Botão apertado na tesoura (de qualquer plano) ou em cima do plano aceso: começa o arrasto."""
        if (not self.planos_da_vista or self.corte_pela_face or self.modo_marcacao is not None
                or self._outro_modo_ligado()):
            return False
        k = self.tesoura_no_pixel(x, y)
        tesoura = k is not None
        if k is None and self.plano_aceso is not None and not self._plano_gira() \
                and self._sobre_o_plano(self.plano_aceso, x, y):
            k = self.plano_aceso
        raio = self.renderer.raio_no_pixel(x, y) if k is not None else None
        caixa = self._caixa_mostrada() if raio is not None else None
        if caixa is None:
            return False
        p = self.planos_da_vista[k]
        cantos = [(caixa[i], caixa[j], caixa[m]) for i in (0, 3) for j in (1, 4) for m in (2, 5)]
        dist = [sum((c[i] - p.ponto[i]) * p.normal[i] for i in range(3)) for c in cantos]
        self._puxando = {"k": k, "p": p, "pixel": (x, y), "tesoura": tesoura, "era": self.plano_aceso, "andou": False,
                         "s0": distancia_ao_longo(p.ponto, p.normal, *raio), "frente": raio[1],
                         "lo": min(0.0, min(dist) + 0.01), "hi": max(0.0, max(dist) - 0.01)}
        return True

    def puxar_plano(self, x: int, y: int, folga: float = 3.0) -> bool:
        g = self._puxando
        if g is None:
            return False
        if not g["andou"] and math.dist(g["pixel"], (x, y)) <= folga:
            return True
        g["andou"] = True
        if self.plano_aceso != g["k"]:
            self.acender_plano(g["k"])
        if self._plano_gira() and self._manipulador is not None:
            return True                            # o plano livre anda e gira pelo manipulador
        p, raio = g["p"], self.renderer.raio_no_pixel(x, y)
        s = distancia_ao_longo(p.ponto, p.normal, *raio) if raio is not None and g["s0"] is not None else None
        if s is None:                              # de frente para o plano: para cima afasta, para baixo aproxima
            sentido = 1.0 if sum(p.normal[i] * g["frente"][i] for i in range(3)) > 0 else -1.0
            s = (y - g["pixel"][1]) * self._camada().renderer_metros_por_pixel(p.ponto) * sentido
        else:
            s -= g["s0"]
        s = max(g["lo"], min(g["hi"], s))
        self.planos_da_vista[g["k"]] = PlanoCorte(tuple(p.ponto[i] + p.normal[i] * s for i in range(3)), p.normal)
        self.cena.cortar(corte_dos_planos(self.planos_da_vista))
        self._desenhar_planos()
        self.desenhar()
        return True

    def soltar_plano(self) -> None:
        """Sem arrastar: na tesoura, acende (ou apaga a luz do já aceso); em cima do plano aceso, conclui."""
        g, self._puxando = self._puxando, None
        if g is not None and not g["andou"]:
            self.acender_plano(g["k"] if g["tesoura"] and g["era"] != g["k"] else None)

    # --- desenho -------------------------------------------------------------------------------
    def _camada(self) -> CamadaPlanos:
        if self._camada_planos is None:
            self._camada_planos = CamadaPlanos(self.renderer)
        return self._camada_planos

    def contorno_do_plano(self, plano: PlanoCorte) -> list:
        caixa = self._caixa_mostrada()
        if caixa is None:
            return []
        folga = 0.05 * max(caixa[3] - caixa[0], caixa[4] - caixa[1], caixa[5] - caixa[2], 1.0)
        caixa = (*(c - folga for c in caixa[:3]), *(c + folga for c in caixa[3:]))
        return poligono_do_plano_na_caixa(plano.ponto, plano.normal, caixa)

    def _desenhar_planos(self) -> None:
        if self.fechada or (self._camada_planos is None and not self.planos_da_vista and self._previa_plano is None):
            self._mostrar_barra_plano(None)
            return
        k, previa = self.plano_aceso, self._previa_plano
        gira = k is not None and self._manipulador is not None      # o manipulador do livre já desenha o plano
        pontos = [(p.ponto, i == k) for i, p in enumerate(self.planos_da_vista) if not (gira and i == k)]
        contorno, setas = [], None
        if k is not None and not gira:
            aceso = self.planos_da_vista[k]
            contorno, setas = self.contorno_do_plano(aceso), (aceso.ponto, aceso.normal)
        elif previa is not None:
            contorno = self.contorno_do_plano(previa)
            pontos.append((previa.ponto, True))
        self._camada().definir(pontos, contorno, setas, preenchido=k is not None, escala=self._escala_da_tela())
        self._mostrar_barra_plano(descricao_do_plano(self.planos_da_vista[k]) if k is not None else None)

    def _mostrar_barra_plano(self, texto: str | None) -> None:
        """Barra do plano aceso, no alto da vista: o que ele é e Inverter, Apagar e Concluir (como a do Trimble)."""
        if texto is None:
            if self.barra_plano is not None:
                self.barra_plano.hide()
            return
        self.rotulo_plano.setText(texto)
        for b in self.botoes_plano.values():
            b.setVisible(self.plano_aceso is not None)
        self.barra_plano.show()
        self._posicionar_barra_plano()

    def _montar_barra_plano(self) -> None:
        from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton
        barra = QFrame(self)
        barra.setObjectName("barraFlutuante3d")
        barra.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)      # por cima da área do VTK, que é nativa
        barra.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        linha = QHBoxLayout(barra)
        linha.setContentsMargins(12, 4, 6, 4)
        linha.setSpacing(4)
        self.rotulo_plano = QLabel(barra)
        self.rotulo_plano.setObjectName("rotulo_plano_corte")
        linha.addWidget(self.rotulo_plano)
        self.botoes_plano: dict[str, QToolButton] = {}
        for chave, texto, dica, acao in (
                ("inverter", "Inverter", "Tira o outro lado do plano", self.inverter_plano),
                ("apagar", "Apagar", "Apaga este plano de corte (Delete)", self.excluir_plano),
                ("concluir", "Concluir", "Esconde o plano; a tesoura na face acende de novo (Enter ou Esc)",
                 self.concluir_plano)):
            b = QToolButton(barra)
            b.setObjectName(f"plano_{chave}")
            b.setText(texto)
            b.setToolTip(dica)
            b.setAutoRaise(True)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)                # o Delete e o Esc continuam da vista
            b.clicked.connect(lambda _c=False, f=acao: f())
            linha.addWidget(b)
            self.botoes_plano[chave] = b
        barra.hide()
        self.barra_plano = barra

    def _posicionar_barra_plano(self) -> None:
        barra = self.barra_plano
        if barra is None or barra.isHidden():
            return
        barra.adjustSize()
        topo = self.barra.geometry().bottom() + 1 if self.barra.isVisible() else 0
        barra.move(max(0, (self.width() - barra.width()) // 2), topo + 14)
        barra.raise_()

    def _sincronizar_atalhos_plano(self) -> None:
        """Esc e Delete do plano só ligados com o que fazer. Na janela principal o Delete já é dela
        (`apagar_selecao` apaga o plano aceso): dois atalhos da mesma tecla se anulam."""
        livre = not self._outro_modo_ligado() and self.modo_marcacao is None
        aceso = self.plano_aceso is not None
        self.atalho_esc_plano.setEnabled(livre and (aceso or self.corte_pela_face))
        self.atalho_apagar_plano.setEnabled(livre and aceso and not hasattr(self.window(), "apagar_selecao"))

    def _esc_do_plano(self) -> None:
        if self.corte_pela_face:
            self.definir_corte_pela_face(False)
        else:
            self.concluir_plano()
