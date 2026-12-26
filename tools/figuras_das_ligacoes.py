"""As figuras da biblioteca de ligações (MET.38): cada modelo de `aplicacoes.catalogo_ligacoes`, montado pela macro dele e desenhado em 3D, com a ordem dos cliques.

xvfb-run -a python tools/figuras_das_ligacoes.py [id ...]          grava em estructo_ui/tema/ligacoes/<id>.png

Rodar de novo quando um modelo ou uma macro mudar de desenho. `exemplo` também serve aos testes: cada modelo tem de criar a ligação da figura.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from estructo.aplicacoes import catalogo_ligacoes as ct  # noqa: E402
from estructo.modelo import barras_metalicas as bm  # noqa: E402
from estructo.modelo import ligacoes_modelo as lm  # noqa: E402

PASTA = RAIZ / "estructo_ui" / "tema" / "ligacoes"
LARGURA, ALTURA, VEZES = 132, 96, 3                       # px na tela; o arquivo tem três vezes, para a tela ampliada
H, W, L = "W 200 × 46,1", "W 310 × 38,7", 'L 2.1/2" × 1/4"'
RECEBE, CHEGA, CHAPA, PARAFUSO, SOLDA, ARESTA = "#8DA2B8", "#6FB9B2", "#E9A93A", "#2F3A48", "#C62828", "#2B3543"
MARCA, NO_MARCA = "#1E7F78", "#FFFFFF"


def _barras(m: ct.Modelo) -> list[tuple]:
    """(início, fim, perfil, função) das peças do exemplo, na ordem dos cliques."""
    de_pe, viga = ((0, 0, 0), (0, 0, 2.4), H, "Pilar"), ((0, 0, 1.2), (1.6, 0, 1.2), W, "Viga")
    if m.categoria == ct.BASES:
        return [de_pe]
    if m.tipo == lm.JOELHO:
        return [((0, 0, 0), (0, 0, 2.4), W, "Pilar"), ((0, 0, 2.4), (3.0, 0, 2.7), W, "Viga de cobertura")]
    if m.tipo == lm.CUMEEIRA:
        return [((0, 0, 1.0), (3.0, 0, 1.4), W, "Viga de cobertura"), ((6.0, 0, 1.0), (3.0, 0, 1.4), W, "Viga de cobertura")]
    if m.tipo in lm.DE_EMENDA:
        return [((-1.6, 0, 1.2), (0, 0, 1.2), W, "Viga"), ((0, 0, 1.2), (1.6, 0, 1.2), W, "Viga")]
    if m.tipo == lm.NO:
        return [de_pe, ((0, 0, 1.2), (1.5, 0, 2.4), L, "Diagonal"), ((0, 0, 1.2), (1.5, 0, 0.0), L, "Diagonal")]
    if m.tipo == lm.ENRIJECEDORES:
        return [((-1.2, 0, 1.2), (1.2, 0, 1.2), W, "Viga")]
    if m.id == "sobre-pilar":
        return [((0, 0, 0), (0, 0, 1.2), H, "Pilar"), ((-1.2, 0, 1.2 + 0.155 + 0.0125), (1.2, 0, 1.2 + 0.155 + 0.0125), W, "Viga")]
    if m.id == "sobre-viga":
        return [((0, -1.2, 1.2), (0, 1.2, 1.2), W, "Viga"), ((-1.2, 0, 1.51), (1.2, 0, 1.51), W, "Viga")]
    if m.passos[0].aceita == ct.VIGA:
        return [((0, -1.2, 1.2), (0, 1.2, 1.2), "W 410 × 38,8", "Viga"), ((0, 0, 1.2), (1.6, 0, 1.2), W, "Viga")]
    return [de_pe, viga]


def exemplo(m: ct.Modelo):
    """(edifício metálico só com as peças do exemplo, os ids delas na ordem dos cliques)."""
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
    from estructo.modelo import pre_moldado as pm
    e = Edificio(nome="Exemplo", uso="Residencial", tipo_estrutura=pm.METALICA, pavimentos=[Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    adicionar_edificio(projeto, e)
    for k, (a, b, perfil, funcao) in enumerate(_barras(m), 1):
        x = bm.BarraMetalica(f"B{k}", inicio=tuple(map(float, a)), fim=tuple(map(float, b)), perfil=perfil, funcao=funcao)
        if funcao == "Pilar":
            x.angulo = bm.giro_para(x.inicio, x.fim, (1.0, 0.0, 0.0))
        e.barras_metalicas.append(x)
    return projeto, e, [x.id for x in e.barras_metalicas]


def ligar(m: ct.Modelo):
    """O exemplo com a ligação criada."""
    from estructo.aplicacoes import ligar_pecas as lp
    from estructo.modelo import comandos as cm
    projeto, e, ids = exemplo(m)
    novas = lp.candidatas(e, m.tipo, ids, m.parametros())
    cm.Historico(projeto).executar(lm.lancar(e, novas))
    return e, ids


DE_UM_LADO = ("simples-pilar", "simples-pilar-colunas", "simples-viga", "cantoneira-uma", "enrijecedor-um")         # a chapa está do lado +y da alma


def _olhar(m: ct.Modelo) -> tuple[tuple, float]:
    """(direção de quem olha, meia altura do quadro em metros)."""
    if m.id == "base-graute":
        return (0.35, -1.0, 2.2), 0.26
    if m.categoria == ct.BASES:
        return (0.75, -1.0, 0.45), 0.50
    if m.id in DE_UM_LADO:
        return ((0.55, 1.0, 0.50), 0.36) if m.tipo == lm.ENRIJECEDORES else ((0.85, 1.0, 0.42), 0.34)
    if m.tipo == lm.NO:
        return (0.25, -1.0, 0.18), 0.36
    if m.tipo in lm.DE_PORTICO:
        return (0.55, -1.0, 0.28), 0.50 if "misula" in m.id else 0.40
    if m.tipo in (*lm.DE_EMENDA, lm.ENRIJECEDORES):
        return (0.55, -1.0, 0.50), 0.36 if m.id != "enrijecedores-tres" else 0.44
    return (0.85, -1.0, 0.42), 0.34


def desenhar(m: ct.Modelo):
    """A figura do modelo, em `QImage` de fundo transparente."""
    import numpy as np
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper, vtkRenderer, vtkRenderWindow, vtkWindowToImageFilter
    import vtkmodules.vtkRenderingOpenGL2  # noqa: F401

    from estructo.aplicacoes import soldas_no_desenho as sd
    from estructo.geometria.malha3d import malha_de_prismas
    from estructo.geometria.pecas_de_aco import solido_da_solda, solidos_dos_parafusos
    from estructo.geometria.solidos import solidos_do_elemento
    e, ids = ligar(m)
    ligacao = e.ligacoes_metalicas[0]
    grupos = [(solidos_do_elemento(e, i), RECEBE if k == 0 and len(ids) > 1 else CHEGA) for k, i in enumerate(ids)]
    grupos += [(solidos_do_elemento(e, c.id), CHAPA) for c in e.chapas_metalicas]
    grupos += [(solidos_dos_parafusos(e, g), PARAFUSO) for g in e.parafusos_metalicos]
    grupos += [([q], SOLDA) for s in sd.da_ligacao(e, ligacao) if (q := solido_da_solda(e, s.id, s.linhas, max(s.perna, 6.0))) is not None]
    ren = vtkRenderer()
    ren.SetBackgroundAlpha(0.0)
    janela = vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetAlphaBitPlanes(1)
    janela.SetMultiSamples(8)
    janela.SetSize(LARGURA * VEZES, ALTURA * VEZES)
    janela.AddRenderer(ren)

    def celulas(n: int, indices) -> vtkCellArray:
        c = vtkCellArray()
        c.SetData(n, numpy_to_vtkIdTypeArray(np.ascontiguousarray(indices, dtype=np.int64).ravel(), deep=True))
        return c
    for solidos, cor in grupos:
        malha = malha_de_prismas(solidos)
        pontos = vtkPoints()
        pontos.SetData(numpy_to_vtk(np.ascontiguousarray(malha.pontos), deep=True))
        for faces in (True, False):
            if not faces and cor in (SOLDA,):
                continue
            dado, mapa, ator = vtkPolyData(), vtkPolyDataMapper(), vtkActor()
            dado.SetPoints(pontos)
            (dado.SetPolys(celulas(3, malha.triangulos)) if faces else dado.SetLines(celulas(2, malha.arestas)))
            mapa.SetInputData(dado)
            if faces:
                mapa.SetResolveCoincidentTopologyToPolygonOffset()
                mapa.SetRelativeCoincidentTopologyPolygonOffsetParameters(1.0, 1.0)
            ator.SetMapper(mapa)
            p = ator.GetProperty()
            c = QColor(cor if faces else ARESTA)
            p.SetColor(c.redF(), c.greenF(), c.blueF())
            if faces:
                p.SetInterpolationToFlat()
                p.SetAmbient(0.42)
                p.SetDiffuse(0.62)
            else:
                p.SetLighting(False)
                p.SetLineWidth(1.6)
            ren.AddActor(ator)
    cantos = [c.ponto(*q) for c in e.chapas_metalicas for q in c.contorno]
    meio = (np.min(cantos, axis=0) + np.max(cantos, axis=0)) / 2 if cantos else np.array([0.1, 0.0, 1.2])
    de, meia = _olhar(m)
    if m.categoria == ct.BASES:
        meio = np.array([0.0, 0.0, 0.0 if m.id == "base-graute" else -0.09])
    cam = ren.GetActiveCamera()
    cam.ParallelProjectionOn()
    cam.SetFocalPoint(*meio)
    cam.SetPosition(*(meio + 10.0 * np.array(de) / np.linalg.norm(de)))
    cam.SetViewUp(0.0, 0.0, 1.0)
    cam.SetParallelScale(meia)
    ren.ResetCameraClippingRange()
    janela.Render()
    filtro = vtkWindowToImageFilter()
    filtro.SetInput(janela)
    filtro.SetInputBufferTypeToRGBA()
    filtro.ReadFrontBufferOff()
    filtro.Update()
    w, h, _ = filtro.GetOutput().GetDimensions()
    rgba = np.ascontiguousarray(vtk_to_numpy(filtro.GetOutput().GetPointData().GetScalars()).reshape(h, w, 4)[::-1])
    imagem = QImage(rgba.tobytes(), w, h, 4 * w, QImage.Format.Format_RGBA8888_Premultiplied).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)

    # os números dos cliques, no trecho visível de cada peça
    frente = -np.array(de) / np.linalg.norm(de)
    direita = np.cross(frente, (0.0, 0.0, 1.0))
    direita /= np.linalg.norm(direita)
    cima = np.cross(direita, frente)
    escala = h / (2 * meia)

    def na_tela(q) -> QPointF:
        d = np.asarray(q, float) - meio
        return QPointF(w / 2 + escala * float(d @ direita), h / 2 - escala * float(d @ cima))
    raio = 9.0 * VEZES
    area = QRectF(raio * 1.15, raio * 1.15, w - 2.3 * raio, h - 2.3 * raio)
    pintor = QPainter(imagem)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    fonte = QFont("Inter")
    fonte.setBold(True)
    fonte.setPixelSize(int(raio * 1.35))
    pintor.setFont(fonte)
    postos: list[QPointF] = []
    ambar = np.argwhere(rgba[:, :, 0].astype(int) - rgba[:, :, 2] > 60)[::7]             # o que é chapa na figura
    r_, g_, b_ = (rgba[:, :, k].astype(int) for k in range(3))
    da_que_chega = g_ - r_ > 45                                                           # a cor de quem chega; a que recebe é cinza-azulada
    da_que_recebe = (b_ - r_ > 12) & (g_ - r_ < 35) & (b_ > g_) & (rgba[:, :, 3] > 200)
    iy, ix = np.mgrid[-int(raio):int(raio) + 1:4, -int(raio):int(raio) + 1:4]
    quantas = max(len(m.passos), 1 + bool(m.mais))
    for k, b in enumerate(e.barras_metalicas[:quantas], 1):
        sua = da_que_recebe if k == 1 and quantas > 1 else da_que_chega
        a, z = np.array(b.inicio), np.array(b.fim)
        visiveis = [q for q in (na_tela(a + (z - a) * t) for t in np.linspace(0.0, 1.0, 161)) if area.contains(q)]

        def nota(q, sua=sua) -> tuple[float, float, float]:
            """Em cima da peça e longe das chapas e dos outros números até sobrar folga; daí, o mais perto da ligação."""
            livre = min([*np.hypot(ambar[:, 1] - q.x(), ambar[:, 0] - q.y()), *(math.hypot(q.x() - o.x(), q.y() - o.y()) - raio for o in postos), 1.5 * raio])
            em_cima = sua[iy + int(q.y()), ix + int(q.x())].mean()
            return round(4 * em_cima), round(livre), -math.hypot(q.x() - w / 2, q.y() - h / 2)
        longe = max(visiveis, key=nota)
        postos.append(longe)
        r = QRectF(longe.x() - raio, longe.y() - raio, 2 * raio, 2 * raio)
        pintor.setPen(QColor(NO_MARCA))
        pintor.setBrush(QColor(MARCA))
        pintor.drawEllipse(r)
        pintor.drawText(r, Qt.AlignmentFlag.AlignCenter, str(k))
    pintor.end()
    return imagem


def da_calculadora(modelos) -> None:
    """As das ligações que ainda não têm macro no 3D, tiradas da vista da calculadora."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    janela = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    janela.resize(1500, 900)
    janela.show()
    vista = janela.vista
    for m in modelos:
        janela.tipo.setCurrentIndex(janela.tipo.findData(m.calculadora))
        QTest.qWait(500)
        vista.mostrar_cargas([])
        vista.enquadrar()
        for r in vista.janela.GetRenderers():                 # o cubo de navegação
            for ator in r.GetActors2D():
                ator.VisibilityOff()
        vista.ren.GradientBackgroundOff()
        vista.ren.SetBackground(1.0, 1.0, 1.0)
        imagem = vista.imagem_do_memorial(LARGURA * VEZES, ALTURA * VEZES)
        w = imagem.width()
        h = round(w * ALTURA / LARGURA)
        imagem = imagem.copy(0, (imagem.height() - h) // 2, w, h)
        imagem.scaled(LARGURA * VEZES, ALTURA * VEZES, mode=Qt.TransformationMode.SmoothTransformation).save(str(PASTA / f"{m.id}.png"))
    janela.close()


def main(quais) -> None:
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    PASTA.mkdir(parents=True, exist_ok=True)
    for m in ct.MODELOS:
        if m.tipo and (not quais or m.id in quais):
            desenhar(m).convertToFormat(QImage.Format.Format_ARGB32).save(str(PASTA / f"{m.id}.png"))
    if so_calculadora := [m for m in ct.MODELOS if not m.tipo and (not quais or m.id in quais)]:
        da_calculadora(so_calculadora)


if __name__ == "__main__":
    main(sys.argv[1:])
