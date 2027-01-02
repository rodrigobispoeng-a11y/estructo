"""Visualizador de esforços e deslocamentos do pórtico espacial e das grelhas, em 3D, no layout do TQS.

Pedido do Eng. Rodrigo (27/11/2026, thread «TQS vs ESTRUCTO»): «quero que o nosso visualizador do pórtico espacial e
grelha tenha uma aparência e fluidez similar ao do TQS» (layout, forma de exibição). Referência: docs.tqs.com.br,
«Visualizador de Esforços e Deslocamentos» (id 396712721, reformulado na V24), parafraseado. A janela tem as regiões
do TQS:
1. área gráfica 3D (a `VistaAnalitica3D`, com o cubo de vistas): roda = zoom no cursor, roda apertada = pan, Shift com
   a roda apertada = órbita (como no TQS, já é a navegação da vista 3D do Estructo);
2. barra de seleção no alto: menu superior com os grupos «Selecionar» (o que e como mostrar: resultado, elementos,
   gradiente de cores, valores, zoom dos diagramas, discretização) e «Visualizar» (o que mais aparece: nós, vínculos,
   cargas, nomes, modelo 3D por cima com transparência, fundo), e a área de acesso rápido, sempre visível: modelo,
   caso ou combinação, pavimento inicial e final e o resultado;
3. árvore do edifício e dos elementos do modelo, à esquerda;
4. dados do elemento escolhido (na área gráfica ou na árvore), embaixo da árvore: a tabela das estações.

Os diagramas são desenhados sobre as barras em 3D, cheios, com o gradiente de cores e a legenda (azul no mínimo,
vermelho no máximo) ou em duas cores (positivo vermelho, negativo azul); os valores aparecem nos máximos e mínimos de
cada barra (padrão) ou em todas as estações («Mostrar todos»), sem sobreposição. Tudo de uma vez num só objeto do VTK
por camada, para a rotação continuar fluida em modelos grandes.

O dado vem de `estructo.analitico.visualizador_esforcos` (sem Qt); esta tela só pinta. Valores na unidade de
apresentação do projeto (tf, tf·m; deslocamentos em cm). Faixa de aviso: resultados ainda não comparados com o TQS.
"""
from __future__ import annotations

import copy
import math
import time
from contextlib import contextmanager

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QBrush, QColor
from PySide6.QtWidgets import (
    QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QMenu, QPushButton, QScrollArea, QSizePolicy, QSlider, QSplitter,
    QTableWidget, QTableWidgetItem, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget, QWidgetAction)

from estructo import unidades as un
from estructo.estilo3d import OPACIDADE_MINIMA
from estructo.analitico import visualizador_esforcos as ve
from estructo.analitico import visualizador_grelha as vg
from estructo.analitico import vista as va
from estructo.analitico.solver.nucleo import Mecanismo
from estructo.analitico.solver.snapshot import Bloqueado
from estructo.aplicacoes.etapas_no_calculo import tem_etapas
from estructo.fundacoes.interacao import fundacoes_rasas, modelo_conjunto
from estructo_ui.janelas import bacia_visualizador as bv
from estructo_ui.janelas import esforcos_fundacao as ef
from estructo_ui.observadores_vtk import fraco
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar
from estructo_ui.vista3d.analitico import VistaAnalitica3D

NAO_EXISTE = " (não existe mais)"          # PRE.10d: o modelo da tela que saiu do edifício
SEM_ELEMENTO = "Dados do elemento: clique numa barra ou na árvore"
CONTEUDO_LEVE_S = 0.05                         # PRE.10e: acima disto, o conteúdo só é conferido com a janela em uso
ETAPA = "@etapa:"                          # PRE.10b2: a chave do pórtico de uma etapa de montagem, `ETAPA` + id dela
RESULTADOS = tuple((rot, chave) for chave, (rot, *_r) in ve.GRANDEZAS.items())
COR_POSITIVO, COR_NEGATIVO = (0.91, 0.36, 0.31), (0.31, 0.63, 0.91)
COR_SELECAO = (1.0, 1.0, 1.0)
# cores do visualizador do TQS V26, medidas nas capturas do Mod-Padrão (28/11/2026): valores em rosa, textos da
# legenda em cinza-claro, fundo grafite; títulos por tipo (vigas creme, pilares vermelho, lajes azul)
COR_VALORES = (233 / 255, 129 / 255, 172 / 255)
COR_TEXTO_LEGENDA = (0.85, 0.85, 0.85)
COR_FUNDO_TQS = (32 / 255, 33 / 255, 35 / 255)
CORES_TITULOS = {"viga": (250 / 255, 226 / 255, 160 / 255), "pilar": (245 / 255, 96 / 255, 92 / 255),
                 "laje": (110 / 255, 160 / 255, 240 / 255)}
VALORES = (("Máx/mín", "extremos", "Valores só nos máximos e mínimos de cada barra."),
           ("Todos", "todos", "Valores em todas as estações (sem sobrepor textos)."),
           ("Sem valores", "nenhum", "Diagramas sem valores escritos."))
BOTOES_RESULTADO = {"N": ("N", "Positivo = tração."), "Vy": ("Vy", "No plano local xy."), "Vz": ("Vz", "No plano local xz."),
                    "T": ("T", "Torção em torno do eixo da barra."), "My": ("My", "Flexão no plano local xz."),
                    "Mz": ("Mz", "Flexão no plano local xy."), "D": ("Desloc.", "Deformada e translação em cm.")}
ICONES_DIRECAO = {"X": ("X", "direcao_x"), "Y": ("Y", "direcao_y"), "Z": ("Verticais", "pilar"),
                  "outras": ("Inclinadas", "eixo_inclinado")}
# tipos de vínculo do modelo analítico (`vista.Apoio.tipo`), cada um num botão
TIPOS_VINCULO = {
    "engaste": ("Engaste", "fixar", "Mostra ou oculta os vínculos engastados."),
    "articulado": ("Articulado", "articular", "Mostra ou oculta os vínculos articulados."),
    "mola": ("Molas", "vinculos_molas", "Mostra ou oculta os apoios elásticos (molas)."),
    "apoio_z": ("Apoio em Z", "apoios_viga", "Mostra ou oculta os apoios que só travam a vertical."),
    "outro": ("Outros", "vinculacoes", "Mostra ou oculta os demais vínculos (inclusive o apoio no muro)."),
}
CAMADAS_MODELO = {
    "apoios": ("Exibir", "visibilidade", "Liga ou desliga todos os vínculos de uma vez."),
    "nos": ("Nós", "snap_no", "Mostra os nós do modelo."),
    "rigido": ("Trechos rígidos", "ligacao_pilar", "Mostra os trechos rígidos das barras."),
    "eixos": ("Eixos locais", "eixos", "Mostra o triedro dos eixos locais (x, y, z) de cada barra."),
    "cargas": ("Cargas", "cargas", "Mostra as cargas do caso."),
    "diafragma": ("Diafragma", "plano_cobertura", "Mostra as ligações do diafragma rígido."),
}
MODOS_MEDIR = {
    "Ponto único": ("Ponto", "snap_ponto", "Um clique: coordenadas X, Y, Z do ponto, em cm."),
    "Distância": ("Distância", "distancia", "Dois cliques. Vértice a vértice: ao longo da aresta; vértice a face: "
                  "a perpendicular à face; face a face: ao longo do eixo global da normal."),
    "Ângulo": ("Ângulo", "cota_angular", "Três cliques: o vértice e um ponto em cada lado."),
    "Inclinação": ("Inclinação", "inclinacao", "Dois cliques: Δz sobre a distância horizontal, em % e graus."),
}


class MenuFixo(QMenu):
    """Menu de chaves que NÃO fecha ao marcar ou desmarcar um item (pedido do Eng. Rodrigo, 20/12/2026: desmarcar
    vários itens de uma vez); item que não é chave (Marcar todos, Limpar…) fecha como num menu comum."""

    def mouseReleaseEvent(self, evento) -> None:      # noqa: N802 (nome do Qt)
        a = self.activeAction()
        if a is not None and a.isEnabled() and a.isCheckable():
            a.trigger()
            return
        super().mouseReleaseEvent(evento)


def estilo_barra() -> str:
    """Folha da barra de seleção no tema atual (IU.9: refeita na troca de tema)."""
    return f"""
QFrame#barraSelecaoEsforcos {{ background: {CORES.ribbon_corpo}; border-bottom: 1px solid {CORES.borda}; }}
QToolButton {{ border: 1px solid transparent; border-radius: 4px; padding: 1px 4px 1px 3px; color: {CORES.texto};
              text-align: left; }}
QToolButton#botaoSegmento {{ padding: 1px 6px; border-color: {CORES.borda}; }}
QToolButton:hover {{ background: {CORES.hover_botao}; border-color: {CORES.borda_forte}; }}
QToolButton:checked {{ background: {CORES.selecao_lista}; border-color: {CORES.petroleo};
                      color: {CORES.selecao_lista_texto}; }}
QToolButton:checked:hover {{ border-color: {CORES.petroleo_escuro}; }}
QLabel#tituloGrupo {{ color: {CORES.texto_secundario}; font-size: 10px; }}
QLabel#rotuloDeslizante, QLabel#rotuloRapido {{ color: {CORES.texto_secundario}; }}
QFrame#separadorGrupo {{ color: {CORES.borda}; }}
QScrollArea#faixaBotoesEsforcos, QScrollArea#faixaBotoesEsforcos > QWidget > QWidget {{ background: transparent; }}
"""


CAMADAS_PADRAO = {"laje", "viga", "pilar", "apoios", "estaca", "bloco"}
OPACIDADE_DIAGRAMA = 0.85
COR_VOLUMETRIA_ESFORCOS = (0.13, 0.14, 0.15)          # faces do «Modelo 3D»: grafite, pouco acima do fundo
COR_ARESTA_VOLUMETRIA_ESFORCOS = (0.32, 0.33, 0.36)   # arestas discretas (antes cinza claro, competiam com o diagrama)
OPACIDADE_ARESTA_VOLUMETRIA_ESFORCOS = 0.45
TRANSPARENCIA_MODELO_MAXIMA = round(100 * (1 - OPACIDADE_MINIMA))   # 95 %: a menor opacidade que a cena aceita
TRANSPARENCIA_MODELO_PADRAO = 92                      # % do deslizante «Transparência» do Modelo 3D
TOLERANCIA_COTA_GRELHA = 0.30  # m: topo do sólido até a cota da grelha (laje rebaixada, viga invertida rasa)
HACHURAS_POR_BARRA = 16       # linhas de discretização por barra (TQS V26, capturas 01 e 45: ~15 a 20 por vão)
ESCURECER_HACHURA = 0.72      # a hachura do TQS é a cor da faixa mais escura (laranja sobre o amarelo)
LARGURA_EIXO_LAJE = 1.5      # malha da grelha: fina como no TQS (comparação lado a lado de 28/11 11h00)
LARGURA_EIXO = 3.0           # o eixo da barra no gradiente: a largura das barras de viga e pilar da vista analítica


def apresentar(valor: float, grandeza: str) -> tuple[float, str]:
    """Valor interno → (valor, unidade) da tela: tf e tf·m no perfil TQS; deslocamento em cm, como o TQS."""
    fisica = ve.GRANDEZAS[grandeza][3]
    if fisica == "comprimento":
        return valor * 100.0, "cm"
    u = un.unidade_de_apresentacao(fisica)
    return un.de_interna(valor, fisica, u), u


def _apresentar_vetor(valores, grandeza: str):
    """VE.3: `apresentar` de muitos valores (numpy), com a mesma conta de cada um (× 100 ou ÷ fator)."""
    import numpy as np
    v = np.asarray(valores, dtype=np.float64)
    fisica = ve.GRANDEZAS[grandeza][3]
    if fisica == "comprimento":
        return v * 100.0
    return v / un.grandeza(fisica).fator(un.unidade_de_apresentacao(fisica))


def apresentar_fisica(valor: float, fisica: str) -> tuple[float, str]:
    """Como `apresentar`, pela grandeza física («forca», «momento»): tf e tf·m no perfil TQS."""
    u = un.unidade_de_apresentacao(fisica)
    return un.de_interna(valor, fisica, u), u


SOMATORIO_COMPONENTES = (("Fx", 0.0, "forca"), ("Fy", 0.0, "forca"), ("Fz", 0.0, "forca"),
                         ("Mx", 0.0, "momento"), ("My", 0.0, "momento"), ("Mz", 0.0, "momento"))


def linhas_somatorio(s) -> list[str]:
    """O texto do painel «Somatório de reações» do TQS: unidade, as seis componentes e a origem dos momentos."""
    if s is None:
        return ["Somatório de reações", "Escolha uma combinação", "ou um caso (não a envoltória)"]
    uf, um = apresentar_fisica(0.0, "forca")[1], apresentar_fisica(0.0, "momento")[1]
    linhas = [f"Somatório de reações ({uf}, {um})"]
    for nome, v, f in s.componentes():
        linhas.append(f"{nome} = {_fmt(apresentar_fisica(v, f)[0]):>10}")
    o = s.origem
    linhas.append(f"Momentos em ({_fmt(o[0])}; {_fmt(o[1])}; {_fmt(o[2])}) m")
    return linhas


def atores_isocurvas(cena: ve.Cena3D, valores=None, escala_cor: str = ve.ESCALA_PADRAO, conversor=None):
    """As isocurvas do resultado nas lajes da grelha (TQS V26, captura 04, «Mostrar isocurvas»): o campo de
    `ve.campo_das_lajes` (D-728) cortado nos `valores` (na unidade da tela; padrão: as divisas das faixas da legenda),
    cada curva na cor da sua faixa. None sem lajes na cena."""
    from vtkmodules.vtkCommonCore import vtkDoubleArray, vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkFiltersCore import vtkContourFilter
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    apresentar_ = conversor or apresentar
    nos, tri = ve.campo_das_lajes(cena)
    if not tri:
        return None
    lo, hi = (apresentar_(cena.minimo, cena.grandeza)[0], apresentar_(cena.maximo, cena.grandeza)[0])
    legenda = ve.legenda_escala(escala_cor, lo, hi)
    if valores is None:
        # as divisas da legenda que caem no intervalo das lajes; se a legenda é dominada pelas vigas e sobram menos de
        # 3, o intervalo das lajes em N_FAIXAS faixas (D-728, item 3), cada curva ainda na cor da legenda geral
        vl = [apresentar_(n[3], cena.grandeza)[0] for n in nos]
        a0, a1 = min(vl), max(vl)
        valores = [v for v in legenda.rotulos[1:-1] if a0 < v < a1]
        if len(valores) < 3 and a1 > a0:
            valores = [a0 + (a1 - a0) * k / ve.N_FAIXAS for k in range(1, ve.N_FAIXAS)]
    pts, cel, val = vtkPoints(), vtkCellArray(), vtkDoubleArray()
    val.SetName("valor")
    for x, y, z, v in nos:
        pts.InsertNextPoint(x, y, z + 0.005)          # um fio acima da malha, para não brigar com as barras
        val.InsertNextValue(apresentar_(v, cena.grandeza)[0])
    for t in tri:
        cel.InsertNextCell(3, t)
    poly = vtkPolyData()
    poly.SetPoints(pts)
    poly.SetPolys(cel)
    poly.GetPointData().SetScalars(val)
    iso = vtkContourFilter()
    iso.SetInputData(poly)
    for k, v in enumerate(valores):
        iso.SetValue(k, float(v))
    iso.Update()
    m = vtkPolyDataMapper()
    m.SetInputData(iso.GetOutput())
    m.SetLookupTable(tabela_de_cores(legenda, lo, hi))
    m.SetScalarRange(lo, hi if hi > lo else lo + 1e-9)
    m.ScalarVisibilityOn()
    a = vtkActor()
    a.SetMapper(m)
    a.GetProperty().SetLineWidth(2.0)
    a.GetProperty().LightingOff()
    a.n_linhas = iso.GetOutput().GetNumberOfCells()
    return a


COR_INDEFORMADA = (0.72, 0.72, 0.72)     # cinza claro fino, como a indeformada do TQS V26 (captura 48)
OPACIDADE_INDEFORMADA = 0.75


def ator_indeformada(cena: ve.Cena3D):
    """A estrutura indeformada: o eixo de cada barra pelas estações do diagrama (as bases), em linhas cinza finas."""
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    vet = getattr(cena, "vetores", None)
    if vet is not None and vet["diagramas"] is cena.diagramas:
        # VE.30 (22/12/2026): os mesmos pontos e células, dos vetores da cena, sem fazer nenhum `PontoDiagrama`
        import numpy as np
        from vtkmodules.util.numpy_support import numpy_to_vtk
        pts = vtkPoints()
        if len(vet["base"]):
            pts.SetData(numpy_to_vtk(vet["base"].astype(np.float32), deep=True))
        lin = _vtk_celulas(vet["m"], np.arange(len(vet["base"])))
    else:
        pts, lin = vtkPoints(), vtkCellArray()
        for d in cena.diagramas.values():
            ids = [pts.InsertNextPoint(*p.base) for p in d.pontos]
            lin.InsertNextCell(len(ids))
            for i in ids:
                lin.InsertCellPoint(i)
    poly = vtkPolyData()
    poly.SetPoints(pts)
    poly.SetLines(lin)
    m = vtkPolyDataMapper()
    m.SetInputData(poly)
    a = vtkActor()
    a.SetMapper(m)
    pr = a.GetProperty()
    pr.SetColor(*COR_INDEFORMADA)
    pr.SetOpacity(OPACIDADE_INDEFORMADA)
    pr.SetLineWidth(1.0)
    pr.LightingOff()
    return a


def ator_somatorio(linhas: list[str], texto: int = 11):
    """O painel no canto inferior direito da vista, em Courier: no superior ficava sobre o cubo de vistas (02/01/2027)."""
    from vtkmodules.vtkRenderingCore import vtkTextActor
    a = vtkTextActor()
    a.SetInput("\n".join(linhas))
    a.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
    a.GetPositionCoordinate().SetValue(0.985, 0.03)
    tp = a.GetTextProperty()
    tp.SetColor(*COR_TEXTO_LEGENDA)
    tp.SetFontFamilyToCourier()
    tp.SetFontSize(int(texto) + 4)
    tp.SetJustificationToRight()
    tp.SetVerticalJustificationToBottom()
    tp.SetBackgroundColor(0.0, 0.0, 0.0)
    tp.SetBackgroundOpacity(0.55)
    return a


def _fmt(v: float, casas: int = 2) -> str:
    v = round(v, casas)
    return un.formatar_numero(v + 0.0 if v != 0 else 0.0, casas)


_TROCA_SEPARADORES = str.maketrans({",": ".", ".": ","})


def _fmt_lista(vs: list[float], casas: int = 2) -> list[str]:
    """VE.18 (21/12/2026): `_fmt` de muitos valores, com as mesmas contas (round do Python, o zero sem sinal) e o
    formato de `un.formatar_numero` (vírgula decimal, ponto de milhar). VE.26 (22/12/2026): abaixo de 999 (sem ponto de
    milhar), todos num `%` só, que arredonda como o `round` do Python (o decimal exato); os demais, um a um."""
    if not vs:
        return []
    zero = f"{0.0:.{casas}f}"
    juntos = ((f"%.{casas}f\n" * len(vs)) % tuple(vs)).replace(f"-{zero}\n", f"{zero}\n").replace(".", ",")
    saida = juntos.split("\n")
    saida.pop()
    for i, v in enumerate(vs):
        if not -999.0 < v < 999.0:                 # (NaN e infinitos também)
            saida[i] = _fmt_separado(v, casas)
    return saida


def _fmt_separado(v: float, casas: int) -> str:
    v = round(v, casas)
    return f"{(v + 0.0 if v != 0 else 0.0):,.{casas}f}".translate(_TROCA_SEPARADORES)


def tabela_de_cores(legenda: ve.LegendaTQS, lo: float, hi: float):
    """Tabela do VTK com as 14 faixas da legenda do TQS (`ve.legenda_tqs`), do mínimo ao máximo, no intervalo da
    tela: a barra de cores desenha uma faixa por entrada, com as divisas nos rótulos."""
    from vtkmodules.vtkCommonCore import vtkLookupTable
    lut = vtkLookupTable()
    lut.SetNumberOfTableValues(ve.N_FAIXAS)
    for i, c in enumerate(reversed(legenda.cores)):
        lut.SetTableValue(i, *c, 1.0)
    lut.SetTableRange(lo, hi if hi > lo else lo + 1e-9)
    lut.Build()
    return lut


TEXTO_LEGENDA = 15   # pt da legenda de cores antes do 1º quadro; não segue o «Texto» (VE.17)
# VE.32: medidas da legenda em fração da altura da área gráfica
LETRA_LEGENDA, LARGURA_LEGENDA, COLUNA_LEGENDA = 0.025, 0.24, 0.045


def ajustar_legendas(ren) -> None:
    """VE.32 (Eng. Rodrigo, 24/12/2026: «muito pequena em relação à tela»): a barra de cores com dois terços da altura da área gráfica, e a largura e
    a letra na mesma proporção, em qualquer janela e resolução. Antes parava em 560 pixels, um terço da altura numa tela de alta resolução.
    Chamada no começo de cada quadro."""
    altura, janela = ren.GetSize()[1], ren.GetRenderWindow()
    if altura <= 1 or janela is None:
        return
    largura, letra = round(LARGURA_LEGENDA * altura), max(8, round(LETRA_LEGENDA * altura * 72.0 / janela.GetDPI()))
    atores = ren.GetActors2D()
    atores.InitTraversal()
    for _ in range(atores.GetNumberOfItems()):
        a = atores.GetNextActor2D()
        if a is None or not a.IsA("vtkScalarBarActor"):
            continue
        if (a.GetMaximumWidthInPixels(), a.GetLabelTextProperty().GetFontSize()) != (largura, letra):
            a.SetWidth(1.0)                     # quem manda é o máximo em pixels
            a.SetMaximumWidthInPixels(largura)
            a.SetMaximumHeightInPixels(altura)
            a.SetBarRatio(COLUNA_LEGENDA / LARGURA_LEGENDA)
            a.SetVerticalTitleSeparation(round(0.013 * altura))
            for tp in (a.GetTitleTextProperty(), a.GetLabelTextProperty()):
                tp.SetFontSize(letra)


def barra_de_legenda(lut, unidade: str, texto: int = 11, titulo: str | None = None, subtitulo: str = ""):
    """A legenda do TQS: no canto superior esquerdo, «Unidade: …» em cima, 14 faixas e 15 rótulos nas divisas. Com
    `titulo` (outras cenas, a análise da cortina, P.6h9): «título (unidade)». `subtitulo`: segunda linha do título.
    VE.17 (Eng. Rodrigo, 20/12/2026): o deslizante «Texto» muda só os valores dos diagramas; a legenda (faixas e
    rótulos) não o segue: o tamanho sai da altura da janela (`ajustar_legendas`, VE.32). `texto` fica na
    assinatura para as chamadas antigas e não é usado."""
    from vtkmodules.vtkRenderingAnnotation import vtkScalarBarActor
    barra = vtkScalarBarActor()
    barra.SetLookupTable(lut)
    barra.SetMaximumNumberOfColors(ve.N_FAIXAS)
    barra.SetTitle((f"Unidade: {unidade}" if titulo is None else f"{titulo} ({unidade})")
                   + (f"\n{subtitulo}" if subtitulo else ""))
    barra.UnconstrainedFontSizeOn()
    barra.SetVerticalTitleSeparation(10)
    barra.SetNumberOfLabels(ve.N_FAIXAS + 1)
    barra.SetLabelFormat("%-#6.2f")
    barra.SetTextPositionToSucceedScalarBar()
    barra.SetBarRatio(0.22)
    barra.SetMaximumWidthInPixels(110)
    barra.SetMaximumHeightInPixels(560)
    barra.DrawTickLabelsOn()
    barra.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
    barra.GetPositionCoordinate().SetValue(0.012, 0.30)
    barra.SetWidth(0.10)
    barra.SetHeight(0.66)
    for tp in (barra.GetTitleTextProperty(), barra.GetLabelTextProperty()):
        tp.SetColor(*COR_TEXTO_LEGENDA)
        tp.SetFontFamilyToCourier()
        tp.SetFontSize(TEXTO_LEGENDA)           # o TQS escreve a legenda maior que os valores; não segue o «Texto»
        tp.SetItalic(False)
        tp.SetBold(False)
        tp.SetShadow(False)
    barra.GetTitleTextProperty().SetJustificationToLeft()
    return barra


def _primeiro_no_conjunto(a, b):
    """VE.22 (22/12/2026): para pares de inteiros a ≠ b (0 ≤ a, b), se a vem antes de b ao percorrer o conjunto {a, b}
    do Python montado nessa ordem (`{i for i in (a, b)}`), que é a ordem em que os rótulos dos extremos de cada barra
    iam ao VTK. O conjunto pequeno do CPython (tabela de 8 posições, `set_add_entry`): a vai para a posição a & 7; b
    para b & 7, e se ela já é de a, sonda (perturb = b; perturb >>= 5; i = (5·i + 1 + perturb) & 7) até achar uma
    livre; a iteração segue as posições. Conferido contra o próprio conjunto do Python em todos os pares até 1024
    (tests/test_rotulos_ve22.py), o que acusa qualquer mudança dessa regra numa versão nova do Python."""
    import numpy as np
    a = np.asarray(a, dtype=np.int64)
    b = np.asarray(b, dtype=np.int64)
    pa = a & 7
    pb = b & 7
    perturb = b.copy()
    bate = pb == pa
    while bate.any():
        perturb[bate] >>= 5
        pb[bate] = (pb[bate] * 5 + 1 + perturb[bate]) & 7
        bate = pb == pa
    return pa < pb


def _vtk_celulas(tamanhos, conectividade):
    """vtkCellArray com as células em fila: `tamanhos` (pontos de cada uma) e os índices de todas, em ordem."""
    import numpy as np
    from vtkmodules.util.numpy_support import numpy_to_vtkIdTypeArray
    from vtkmodules.vtkCommonDataModel import vtkCellArray
    cel = vtkCellArray()
    if len(tamanhos):
        desl_ = np.zeros(len(tamanhos) + 1, dtype=np.int64)
        np.cumsum(tamanhos, out=desl_[1:])
        cel.SetData(numpy_to_vtkIdTypeArray(desl_, deep=True),
                    numpy_to_vtkIdTypeArray(np.ascontiguousarray(conectividade, dtype=np.int64), deep=True))
    return cel


def _vtk_triangulos(quads):
    """VE.28: as faixas (4 índices cada) em dois triângulos cada uma, na ordem em que o VTK as abre, com índices de 32
    bits: o VTK manda a lista à placa como está. Das faixas de 4 pontos ele tira os triângulos com dois pontos iguais
    (valor zero na estação) pelos pontos da hora em que monta os índices; guardados para outra combinação, faltariam. Sem
    área, um triângulo não pinta nenhum pixel."""
    import numpy as np
    from vtkmodules.util.numpy_support import numpy_to_vtk
    from vtkmodules.vtkCommonCore import vtkTypeInt32Array
    from vtkmodules.vtkCommonDataModel import vtkCellArray
    q = quads.reshape(-1, 4)
    t = np.ascontiguousarray(q[:, [0, 1, 2, 0, 2, 3]].reshape(-1), dtype=np.int32)
    tipo = vtkTypeInt32Array().GetDataType()
    cel = vtkCellArray()
    cel.SetData(numpy_to_vtk(np.arange(0, len(t) + 1, 3, dtype=np.int32), deep=True, array_type=tipo),
                numpy_to_vtk(t, deep=True, array_type=tipo))
    return cel


def _perto_da_origem(pontos) -> bool:
    """VE.25 (22/12/2026): se as coordenadas são pequenas perante o tamanho do desenho (até 100 ×). Aí os float32 vão à
    placa como estão; longe da origem (coordenadas UTM, por exemplo), a conta da placa perderia casas e o VTK continua
    a deslocar e escalar os pontos antes de enviar."""
    if not len(pontos):
        return False
    menor, maior = pontos.min(axis=0), pontos.max(axis=0)
    return bool(max(abs(menor).max(), abs(maior).max()) <= 100.0 * (maior - menor).max())       # NaN: False


_ESTRUTURAS_DIAGRAMAS: dict = {}           # VE.9: id(m) → (ref fraca a m, deformada, lajes, estrutura)


def _estrutura_dos_diagramas(m_b, o_b, laje_b, base, deformada: bool, guardar: bool) -> dict:
    """O que os atores dos diagramas tiram só das barras: índices dos pontos (linha do diagrama e eixo), células
    (linha, eixos, faixas cheias e hachuras), a posição das hachuras na barra e a base delas. Com `guardar` (os vetores
    da cena, `m_b` é o mesmo objeto enquanto as barras forem as mesmas), fica guardado pelo `m_b`: a troca de
    combinação só refaz valores e cores. Mesmas contas de antes (VE.1/VE.3)."""
    import weakref

    import numpy as np
    chave = (id(m_b), bool(deformada))
    if guardar:
        g = _ESTRUTURAS_DIAGRAMAS.get(chave)
        if g is not None and g[0]() is m_b and np.array_equal(g[1], laje_b):
            return g[2]
    n_est = int(m_b.sum())
    n_d = len(m_b)
    geo: dict = {"perto_da_origem": _perto_da_origem(base)}
    if deformada:
        topo_idx = np.arange(n_est)
        geo.update(topo_idx=topo_idx, p_laje=np.zeros(n_est, dtype=bool))
    else:
        topo_idx = np.arange(n_est) + np.repeat(o_b, m_b)      # 2·o + j
        base_idx = topo_idx + np.repeat(m_b, m_b)               # 2·o + m + j
        p_laje = np.zeros(2 * n_est, dtype=bool)
        p_laje[base_idx] = np.repeat(laje_b, m_b)
        laje_est = np.repeat(laje_b, m_b)
        j_est = np.arange(n_est) - np.repeat(o_b, m_b)          # posição da estação na barra
        q = j_est < np.repeat(m_b, m_b) - 1                     # estações com a seguinte na mesma barra
        quads = np.stack([base_idx[q], base_idx[q] + 1, topo_idx[q] + 1, topo_idx[q]], axis=1).reshape(-1)
        n_b = np.maximum(HACHURAS_POR_BARRA, m_b - 1)
        cont = n_b + 1
        h_barra = np.repeat(np.arange(n_d), cont)
        inicio = np.zeros(n_d, dtype=np.int64)
        if n_d:
            np.cumsum(cont[:-1], out=inicio[1:])
        j = np.arange(int(cont.sum())) - np.repeat(inicio, cont)
        m_h, n_h = m_b[h_barra], n_b[h_barra]
        x = (j * (m_h - 1)) / n_h                                # j·(m − 1)/n, como no laço de antes
        k = np.minimum(np.trunc(x).astype(np.int64), m_h - 2)
        f = x - k
        o_h = o_b[h_barra]
        k0 = o_h + np.mod(k, m_h)                               # (índices negativos do Python: barra de 1 ponto)
        k1 = o_h + np.mod(k + 1, m_h)
        fb = f[:, None]
        # VE.18 (21/12/2026): moldes em float32 (o tipo dos vtkPoints) com a parte que não muda entre combinações (a
        # base dos pontos do eixo e das hachuras); a cada combinação, uma cópia do molde recebe só a linha do diagrama.
        # `p_src`/`p_cor`: a estação de cada ponto (valor) e a linha da tabela de cores dele (as estações, depois as de
        # laje com a escala da laje: a base de uma estação de laje), para tirar valores e cores por um `take`
        p_molde = np.zeros((2 * n_est, 3), dtype=np.float32)
        p_molde[base_idx] = base
        p_src = np.empty(2 * n_est, dtype=np.int64)
        p_src[topo_idx] = np.arange(n_est)
        p_src[base_idx] = np.arange(n_est)
        p_cor = p_src.copy()
        p_cor[base_idx[laje_est]] = n_est + np.arange(int(laje_est.sum()))
        h_base = base[k0] + fb * (base[k1] - base[k0])
        h_molde = np.zeros((2 * len(k0), 3), dtype=np.float32)
        h_molde[0::2] = h_base
        geo.update(p_molde=p_molde, p_valor=np.empty(2 * n_est, dtype=np.float64), p_src=p_src, p_cor=p_cor, laje_est=laje_est, h_molde=h_molde)
        geo.update(topo_idx=topo_idx, base_idx=base_idx, p_laje=p_laje,
                   eixos=_vtk_celulas(m_b[~laje_b], base_idx[~laje_est]),
                   eixos_laje=_vtk_celulas(m_b[laje_b], base_idx[laje_est]),
                   polis=_vtk_celulas(np.full(int(q.sum()), 4, dtype=np.int64), quads),
                   quads=quads, k0=k0, k1=k1, f=f, fb=fb, h_base=h_base,
                   hach_lin=_vtk_celulas(np.full(len(k0), 2, dtype=np.int64), np.arange(2 * len(k0))),
                   h_laje=laje_b[h_barra])
    geo["linhas"] = _vtk_celulas(m_b, topo_idx)
    if guardar:
        for c in [c for c, g in _ESTRUTURAS_DIAGRAMAS.items() if g[0]() is None]:
            del _ESTRUTURAS_DIAGRAMAS[c]
        _ESTRUTURAS_DIAGRAMAS[chave] = (weakref.ref(m_b), laje_b.copy(), geo)
    return geo


class _DiagsSobDemanda:
    """VE.16: os diagramas de uma cena com vetores, na ordem dela, para `atores_diagramas`: o tamanho sem fazer
    nenhum; a lista dos objetos só quando o caminho barra a barra (valores com NaN) a percorre."""
    __slots__ = ("_mapa", "_lista")

    def __init__(self, mapa) -> None:
        self._mapa, self._lista = mapa, None

    def __len__(self) -> int:
        return len(self._mapa)

    def __iter__(self):
        if self._lista is None:
            self._lista = list(self._mapa.values())
        return iter(self._lista)


_NUCLEO_HACHURAS: list = []
_NUCLEO_VE26: list = []
_NUCLEO_DEFORMADA: list = []


def _nucleo_hachuras():
    """VE.20: `estructo_nucleo.hachuras`, ou None (sem o núcleo, núcleo antigo sem ela, ou `ESTRUCTO_NUCLEO=python`)."""
    if not _NUCLEO_HACHURAS:
        from estructo.geometria import nucleo
        _NUCLEO_HACHURAS.append(getattr(nucleo.modulo(), "hachuras", None))
    return _NUCLEO_HACHURAS[0]


def _nucleo_deformada():
    """VE.31: `estructo_nucleo.pontos_deformada`, ou None (sem o núcleo ou núcleo antigo)."""
    if not _NUCLEO_DEFORMADA:
        from estructo.geometria import nucleo
        _NUCLEO_DEFORMADA.append(getattr(nucleo.modulo(), "pontos_deformada", None))
    return _NUCLEO_DEFORMADA[0]


def _nucleo_ve26() -> tuple:
    """VE.26: (`pontos_diagrama`, `extremos_barras`) do núcleo compilado; None no lugar da que faltar."""
    if not _NUCLEO_VE26:
        from estructo.geometria import nucleo
        m = nucleo.modulo()
        _NUCLEO_VE26.append((getattr(m, "pontos_diagrama", None), getattr(m, "extremos_barras", None)))
    return _NUCLEO_VE26[0]


class DadosNaPlaca:
    """VE.28 (22/12/2026): as camadas dos diagramas (cheio, linha, eixos e hachuras) guardadas entre combinações da mesma
    grelha ou pórtico. A cada combinação nova só mudam os pontos e as cores: eles são regravados nos mesmos vetores e
    mandados aos buffers que já estão na placa (`enviar`). Trocar os atores, ou avisar o VTK da mudança (`Modified`),
    fazia o 1º quadro remontar também os índices de todas as linhas, que não mudam: o VTK 9.5 junta a hora da malha à
    chave dos índices (`vtkOpenGLPolyDataMapper::BuildIBO`). OBRA-7 no notebook, 1º quadro: 06-LAZER 65 → 35 ms,
    04-TÉRREO 53 → 33 ms.

    Como o VTK não fica sabendo dos pontos novos, os limites que ele guardou dessas camadas ficam velhos: elas saem da
    conta da cena (`SetUseBounds`) e entra o ator «limites», um triângulo sem área (não pinta nenhum pixel) entre os
    cantos da caixa. Uma janela tem um destes; `esquecer` ao sair dos diagramas."""
    CAMADAS = ("cheio", "linha", "eixo", "eixo_laje", "hachura")

    def __init__(self) -> None:
        self.esquecer()

    def esquecer(self) -> None:
        self.geo = None                      # a estrutura das barras (`_estrutura_dos_diagramas`) dos vetores guardados
        self.vetores: dict = {}              # nome → vetor do numpy que os do VTK usam (a mesma memória)
        self.atores: dict[str, list] = {}

    def serve(self, geo) -> bool:
        return self.geo is not None and self.geo is geo

    def vetor(self, nome: str, forma, tipo):
        """O vetor guardado, ou um novo (com o mesmo nome e forma enquanto a estrutura for a mesma)."""
        import numpy as np
        v = self.vetores.get(nome)
        if v is None:
            v = self.vetores[nome] = np.empty(forma, dtype=tipo)
        return v

    def guardar(self, geo, atores: dict) -> None:
        """Os atores novos, feitos sobre os vetores desta estrutura, com o dos limites."""
        self.geo = geo
        self.atores = {c: atores[c] for c in self.CAMADAS if c in atores}
        for lista in self.atores.values():
            for a in lista:
                a.SetUseBounds(False)
        self.atores["limites"] = [_ator_dos_limites()]
        self._medir_limites()

    def _medir_limites(self) -> None:
        menor, maior = _limites_dos_pontos(self.vetores["pontos"])
        pts = self.atores["limites"][0].GetMapper().GetInput().GetPoints()
        pts.SetPoint(0, *menor)
        pts.SetPoint(1, *maior)
        pts.SetPoint(2, *maior)
        pts.Modified()

    def enviar(self, janela) -> None:
        """Os vetores regravados aos buffers da placa. Sem quadro ainda (nada na placa), o VTK manda tudo no 1º."""
        self._medir_limites()
        if janela is None or janela.GetNeverRendered():
            return
        from vtkmodules.vtkCommonCore import VTK_FLOAT, VTK_UNSIGNED_CHAR
        janela.MakeCurrent()
        memoria = janela.GetVBOCache()
        vistos = set()
        for chave, lista in self.atores.items():
            if chave == "limites":
                continue
            for a in lista:
                malha = a.GetMapper().GetInput()
                for v, tipo in ((malha.GetPoints().GetData(), VTK_FLOAT),
                                (malha.GetPointData().GetScalars(), VTK_UNSIGNED_CHAR)):
                    if v in vistos:
                        continue
                    vistos.add(v)
                    b = memoria.GetVBO(v, tipo)
                    b.UploadDataArray(v)
                    b.UnRegister(memoria)              # o `GetVBO` conta mais um dono


def _limites_dos_pontos(p):
    """O menor e o maior x, y e z de `p` (n × 3, float32): no núcleo, ou coluna a coluna (`min(axis=0)` é 4× mais lento)."""
    from estructo.geometria import nucleo
    rs = getattr(nucleo.modulo(), "limites_pontos", None)
    if rs is not None:
        return rs(p)
    return [float(p[:, k].min()) for k in range(3)], [float(p[:, k].max()) for k in range(3)]


def _ator_dos_limites():
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    pts, cel = vtkPoints(), vtkCellArray()
    pts.SetNumberOfPoints(3)
    cel.InsertNextCell(3, (0, 1, 2))
    malha = vtkPolyData()
    malha.SetPoints(pts)
    malha.SetPolys(cel)
    m = vtkPolyDataMapper()
    m.SetInputData(malha)
    m.ScalarVisibilityOff()
    a = vtkActor()
    a.SetMapper(m)
    a.GetProperty().LightingOff()
    return a


def atores_diagramas(cena: ve.Cena3D, escala: float, colorido: bool = True, valores: str = "extremos",
                     texto: int = 11, selecionadas: frozenset[str] = frozenset(), titulo: str | None = None,
                     conversor=None, opacidade: float = OPACIDADE_DIAGRAMA,
                     escala_cor: str = ve.ESCALA_PADRAO, na_placa: DadosNaPlaca | None = None,
                     dpi: int | None = None) -> dict[str, list]:
    """Atores VTK dos diagramas (sem Qt): «cheio» (faixas entre o eixo e a linha do diagrama, ou a deformada), «linha»
    (contorno), «valores» (rótulos com controle de sobreposição), «selecao» (as barras do elemento escolhido) e
    «legenda» (barra de cores). Uma única malha por camada: é o que mantém a rotação fluida. `titulo` e `conversor`
    (valor interno → (valor, unidade) da tela) servem a outras cenas no mesmo formato (a análise da cortina, P.6h9);
    sem eles, os do pórtico (`ve.GRANDEZAS`, `apresentar`). VE.28: com `na_placa`, as camadas são as guardadas nele quando
    as barras são as mesmas, com os pontos e as cores regravados (quem chama manda à placa com `DadosNaPlaca.enviar`).
    VE.29: com `dpi` (a resolução da janela), os valores num desenho só (`ator.em_bloco`, em `rotulos_em_bloco`), que quem
    chama atualiza no começo de cada quadro; None: o posicionador de rótulos do VTK."""
    apresentar_ = conversor or apresentar
    from vtkmodules.vtkCommonCore import vtkIntArray, vtkPoints, vtkStringArray
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkRenderingCore import vtkActor, vtkActor2D, vtkPolyDataMapper
    from vtkmodules.vtkRenderingLabel import vtkLabelPlacementMapper, vtkPointSetToLabelHierarchy

    deformada = cena.grandeza == "D"
    lo, hi = (apresentar_(cena.minimo, cena.grandeza)[0], apresentar_(cena.maximo, cena.grandeza)[0])
    unidade = apresentar_(0.0, cena.grandeza)[1]
    # escala de cores (pedido de 28/11/2026: as escalas das flechas também nos diagramas); a TQS é a padrão
    legenda = ve.legenda_escala(escala_cor, lo, hi)
    lut = tabela_de_cores(legenda, lo, hi)

    def cores_de(vs, lajes, fator=None, repetir=1):
        """VE.1: as cores de muitos valores de uma vez (idênticas às de `ve.cor_tqs`/`ve.cor_escala` valor a valor).
        VE.19: `fator` e `repetir` (a hachura: cor × ESCURECER_HACHURA, uma linha por ponta) numa passada na TQS.
        VE.21: na TQS, já nos bytes que o VTK daria às cores ao desenhar (`ve.bytes_do_vtk`): a placa recebe as mesmas."""
        if escala_cor == "tqs":
            return ve.cores_tqs(vs, lo, hi, legenda, laje=lajes, fator=fator, repetir=repetir, em_bytes=True)
        cores = ve.cores_escala(escala_cor, vs, lo, hi, legenda)
        if fator is not None:
            cores *= fator
        return np.repeat(cores, repetir, axis=0) if repetir != 1 else cores

    import numpy as np
    from vtkmodules.util.numpy_support import numpy_to_vtk

    # VE.1/VE.3 (16/12/2026): pontos, valores, células e hachuras montados em bloco (numpy) e entregues ao VTK de uma
    # vez; a cor de todos os pontos sai de uma conta só. Mesmos pontos, na mesma ordem, com as mesmas contas (o
    # desenho é o mesmo de antes, conferido atores a atores: `tools/bench/igual_diagramas.py`). Ordem dos pontos, por
    # barra: a linha do diagrama (topo) e, fora da deformada, o eixo (base).
    rot_pts, rot_txt, rot_pri = vtkPoints(), vtkStringArray(), vtkIntArray()
    rot_txt.SetName("rotulos")
    rot_pri.SetName("prioridade")
    vmax = max(abs(cena.maximo), abs(cena.minimo)) or 1.0

    vet = getattr(cena, "vetores", None)
    if vet is not None and vet["diagramas"] is cena.diagramas and "laje" in vet:
        # VE.9 (16/12/2026): a cena já traz os pontos em vetores (os mesmos números dos `PontoDiagrama`): nenhum objeto
        # por ponto entre o domínio e o VTK. VE.16: nem por diagrama (`diags` só no caminho barra a barra, com NaN)
        diags = _DiagsSobDemanda(cena.diagramas)
        m_b = vet["m"]
        n_est = int(m_b.sum())
        base = vet["base"]
        # VE.18: os valores ficam no vetor (a lista do Python só nos caminhos que a leem: conversor e valores «todos»)
        bruto_np = vet["valor"]
        bruto = None
        com_desl = np.full(n_est, vet["deslocado"] is not None)
        dire_todas, desl_todas = vet["direcao"], vet["deslocado"]
    else:
        diags = list(cena.diagramas.values())
        m_b = np.fromiter((len(d.pontos) for d in diags), dtype=np.int64, count=len(diags))
        todos = [p for d in diags for p in d.pontos]
        n_est = len(todos)
        base = np.array([p.base for p in todos], dtype=np.float64).reshape(-1, 3)
        bruto = [p.valor for p in todos]
        bruto_np = np.asarray(bruto, dtype=np.float64)
        com_desl = np.fromiter((p.deslocado is not None for p in todos), dtype=bool, count=n_est)
        dire_todas = desl_todas = None
    vet_ok = isinstance(diags, _DiagsSobDemanda)
    o_b = np.zeros(len(diags), dtype=np.int64)              # 1ª estação de cada barra na fila
    if len(diags):
        np.cumsum(m_b[:-1], out=o_b[1:])
    if conversor is None and cena.grandeza in ve.GRANDEZAS:
        vals_np = _apresentar_vetor(bruto_np, cena.grandeza)
    else:
        vals_np = np.asarray([apresentar_(v, cena.grandeza)[0] for v in bruto_np.tolist()], dtype=np.float64)
    # a linha do diagrama (`Diagrama3D.desenho`): base + valor·escala·direção, ou base + escala·deslocado
    desenho_np = np.empty((n_est, 3), dtype=np.float64)
    p_pronto = None
    # VE.28: só na escala TQS com cores, nos esforços e perto da origem (longe dela o VTK desloca e escala os pontos)
    if na_placa is not None:
        geo_p = None
        if (vet_ok and colorido and escala_cor == "tqs" and not deformada and n_est and np.isfinite(vals_np).all()):
            geo_p = _estrutura_dos_diagramas(m_b, o_b, vet["laje"], base, deformada, True)
        if geo_p is None or not geo_p["perto_da_origem"] or not len(geo_p["f"]):
            na_placa.esquecer()
            na_placa = None
        elif not na_placa.serve(geo_p):
            na_placa.esquecer()

    def saida_nova(nome, molde):
        return np.empty_like(molde) if na_placa is None else na_placa.vetor(nome, molde.shape, molde.dtype)
    rs_pontos, rs_extremos = _nucleo_ve26()
    rs_deformada = _nucleo_deformada() if deformada and dire_todas is not None and n_est else None
    if rs_deformada is not None:
        # VE.31: a linha da deformada numa passada: base + escala·deslocado (envoltória: a forma da combinação que governa)
        # ou base + (valor·escala)·direção, as contas dos ramos abaixo (tests/test_ve31_deslocamentos_nucleo.py)
        p_pronto = np.empty((n_est, 3), dtype=np.float32)
        rs_deformada(np.ascontiguousarray(base, dtype=np.float64),
                     np.ascontiguousarray(dire_todas if desl_todas is None else desl_todas, dtype=np.float64), float(escala),
                     np.ascontiguousarray(vet["valor"], dtype=np.float64) if desl_todas is None else None,
                     desenho_np, p_pronto)
    elif rs_pontos is not None and not deformada and dire_todas is not None and not com_desl.any():
        # VE.26: as mesmas contas do ramo abaixo e a linha do diagrama já no molde das faixas, numa passada
        # (tests/test_ve26_troca_paralela.py)
        geo = _estrutura_dos_diagramas(m_b, o_b, vet["laje"], base, deformada, True)
        p_pronto = saida_nova("pontos", geo["p_molde"])
        rs_pontos(*(np.ascontiguousarray(q, dtype=np.float64) for q in (base, vet["valor"])), float(escala),
                  np.ascontiguousarray(dire_todas, dtype=np.float64), geo["topo_idx"], geo["p_molde"], desenho_np,
                  p_pronto)
    elif not com_desl.any() and dire_todas is not None:
        # VE.12: nenhum ponto com deslocado (esforços): a mesma conta em todos, sem as cópias pela máscara
        desenho_np = base + (vet["valor"] * escala)[:, None] * dire_todas
    elif (~com_desl).any():
        sem = ~com_desl
        if dire_todas is not None:
            dire, valor_bruto = dire_todas[sem], vet["valor"][sem]
        else:
            dire = np.array([p.direcao for p, s_ in zip(todos, sem) if s_], dtype=np.float64).reshape(-1, 3)
            valor_bruto = bruto_np[sem]
        desenho_np[sem] = base[sem] + (valor_bruto * escala)[:, None] * dire
    if rs_deformada is None and com_desl.any():
        if desl_todas is not None:
            desl = desl_todas[com_desl]
        else:
            desl = np.array([p.deslocado for p, s_ in zip(todos, com_desl) if s_], dtype=np.float64).reshape(-1, 3)
        desenho_np[com_desl] = base[com_desl] + escala * desl
    laje_b = vet["laje"] if vet_ok else np.fromiter((d.tipo == "laje" for d in diags), dtype=bool, count=len(diags))

    # VE.12 (16/12/2026): os vetores feitos aqui (novos a cada chamada) vão ao VTK sem cópia (`deep=False`: o arranjo
    # do VTK guarda a referência ao do numpy); os que podem ser de outro dono (guardados) continuam copiados
    def vtk_pontos(xyz):
        pts_ = vtkPoints()                        # float, como os InsertNextPoint de antes
        if len(xyz):
            if getattr(xyz, "dtype", None) == np.float32:   # VE.18: os moldes já vêm em float32 (novos a cada vez)
                pts_.SetData(numpy_to_vtk(np.ascontiguousarray(xyz).reshape(-1, 3), deep=False))
            else:
                pts_.SetData(numpy_to_vtk(np.asarray(xyz, dtype=np.float64).reshape(-1, 3).astype(np.float32),
                                          deep=False))
        return pts_

    def vtk_trios(m, nome, novo=False):
        # VE.21: cores em bytes (uint8) vão como estão (vtkUnsignedCharArray); o resto em float64, como antes
        m = np.ascontiguousarray(m, dtype=np.uint8 if getattr(m, "dtype", None) == np.uint8 else np.float64).reshape(-1, 3)
        arr = numpy_to_vtk(m, deep=not novo)
        arr.SetName(nome)
        return arr

    def vtk_rgba(m, nome):
        arr = numpy_to_vtk(m, deep=False)
        arr.SetName(nome)
        return arr

    # VE.9: o que só depende das barras (índices, células, posição das hachuras e a base delas) é guardado com os
    # vetores da cena (`_estrutura_dos_diagramas`); a cada combinação só os valores e as cores
    geo = _estrutura_dos_diagramas(m_b, o_b, laje_b, base, deformada, vet is not None)
    topo_idx = geo["topo_idx"]
    if deformada:
        p_xyz = desenho_np if p_pronto is None else p_pronto
        p_val = vals_np
        p_laje = geo["p_laje"]
    else:
        # VE.18: o molde float32 com o eixo já posto recebe a linha do diagrama (a mesma conversão do `astype`)
        p_xyz = p_pronto
        if p_xyz is None:
            p_xyz = saida_nova("pontos", geo["p_molde"])
            p_xyz[:] = geo["p_molde"]
            p_xyz[topo_idx] = desenho_np
        p_val = vals_np.take(geo["p_src"], out=saida_nova("valor", geo["p_valor"]), mode="clip")
        p_laje = geo["p_laje"]

    pts = vtk_pontos(p_xyz)
    esc = numpy_to_vtk(p_val if p_val is not vals_np else p_val.copy(), deep=False)
    esc.SetName("valor")
    if (colorido or deformada) and p_val.size and not deformada:
        # VE.18: a cor de cada estação uma vez (topo e eixo têm o mesmo valor; o eixo da laje, na escala da laje)
        laje_est = geo["laje_est"]
        v_est = np.concatenate([vals_np, vals_np[laje_est]])
        l_est = np.concatenate([np.zeros(n_est, dtype=bool), np.ones(int(laje_est.sum()), dtype=bool)])
        if na_placa is not None:                # VE.28: quatro bytes por cor, copiados de uma vez
            c_est = na_placa.vetor("cor_est", (len(v_est), 4), np.uint8)
            ve.cores_tqs(v_est, lo, hi, legenda, laje=l_est, saida_rgba=c_est)
            c_faixa = na_placa.vetor("cor", (len(p_val), 4), np.uint8)
            c_est.view(np.uint32)[:, 0].take(geo["p_cor"], out=c_faixa.view(np.uint32)[:, 0], mode="clip")
            cores_faixa = vtk_rgba(c_faixa, "faixa")
        else:
            c_est = cores_de(v_est, l_est)
            cores_faixa = vtk_trios(np.take(c_est, geo["p_cor"], axis=0), "faixa", novo=True)
    elif colorido or deformada:
        cores_faixa = vtk_trios(cores_de(p_val, p_laje) if p_val.size else np.zeros((0, 3)), "faixa", novo=True)
    else:                                       # VE.12: a cor pelo sinal só no modo sem cores (antes, sempre as duas)
        cores_faixa = vtk_trios(np.where((p_val >= 0)[:, None], np.array([COR_POSITIVO], dtype=np.float64),
                                         np.array([COR_NEGATIVO], dtype=np.float64)), "sinal", novo=True)
    linhas = geo["linhas"]
    if deformada:
        polis, eixos, eixos_laje = vtkCellArray(), vtkCellArray(), vtkCellArray()
        hach_pts, hach_lin, hach_cor = vtkPoints(), vtkCellArray(), vtk_trios(np.zeros((0, 3)), "hachura")
    else:
        eixos, eixos_laje, polis = geo["eixos"], geo["eixos_laje"], geo["polis"]
        if na_placa is not None:
            if "triangulos" not in geo:
                geo["triangulos"] = _vtk_triangulos(geo["quads"])
            polis = geo["triangulos"]
        # linhas de discretização como no TQS V26 (pedido de 28/11/2026 10h17): ordenadas densas e regulares,
        # HACHURAS_POR_BARRA por barra além das estações, na cor da faixa escurecida
        k0, k1, f, fb = geo["k0"], geo["k1"], geo["f"], geo["fb"]
        # VE.12: `take` pelas linhas (a mesma leitura, mais rápida). VE.18: d0 + fb·(d1 − d0) no lugar (as mesmas
        # contas: a soma e o produto comutam bit a bit) e o topo no molde float32 com as bases já postas
        rs = _nucleo_hachuras()
        if rs is not None:
            # VE.20 (21/12/2026): as mesmas contas abaixo, numa passada pelo núcleo compilado (igual bit a bit,
            # tests/test_hachuras_nucleo_ve20.py); OBRA-7, 06-LAZER: 280 mil hachuras
            h_xyz = saida_nova("hachuras", geo["h_molde"])
            h_val = np.empty(len(f), dtype=np.float64)
            rs(np.ascontiguousarray(desenho_np, dtype=np.float64), np.ascontiguousarray(vals_np, dtype=np.float64),
               k0, k1, f, geo["h_molde"], h_xyz, h_val)
        else:
            d0 = np.take(desenho_np, k0, axis=0)
            h_topo = np.take(desenho_np, k1, axis=0)
            h_topo -= d0
            h_topo *= fb
            h_topo += d0
            v0 = vals_np.take(k0)
            h_val = vals_np.take(k1)
            h_val -= v0
            h_val *= f
            h_val += v0
            h_xyz = saida_nova("hachuras", geo["h_molde"])
            h_xyz[:] = geo["h_molde"]
            h_xyz[1::2] = h_topo
        hach_pts = vtk_pontos(h_xyz)
        hach_lin = geo["hach_lin"]
        if len(h_val):
            if na_placa is not None:
                h_c = na_placa.vetor("cor_hachura", (2 * len(h_val), 4), np.uint8)
                ve.cores_tqs(h_val, lo, hi, legenda, laje=geo["h_laje"], fator=ESCURECER_HACHURA, repetir=2, saida_rgba=h_c)
                hach_cor = vtk_rgba(h_c, "hachura")
            elif colorido:                              # VE.19: cor, × ESCURECER e as duas pontas numa passada
                hach_cor = vtk_trios(cores_de(h_val, geo["h_laje"], ESCURECER_HACHURA, 2), "hachura", novo=True)
            else:
                hc = np.where((h_val >= 0)[:, None], np.array([COR_POSITIVO], dtype=np.float64),
                              np.array([COR_NEGATIVO], dtype=np.float64))
                hc *= ESCURECER_HACHURA                 # VE.18: no lugar (`hc` é novo)
                hach_cor = vtk_trios(np.repeat(hc, 2, axis=0), "hachura", novo=True)
        else:
            hach_cor = vtk_trios(np.zeros((0, 3)), "hachura")
    # rótulos: máximo e mínimo de cada barra (o primeiro no empate, como `max`/`min` do Python), se não forem ~0 (os do
    # TQS); nas barras de laje da grelha (muitas), só os picos que passam de 30 % do maior valor, para não cobrir a
    # planta. VE.3: as marcas de todas as barras em bloco (sem NaN; com NaN, barra a barra como antes).
    marcas_de: list = []
    rot_k_np = None
    if valores == "todos":
        marcas_de = [range(int(m)) for m in m_b]
    elif valores != "nenhum" and len(diags) and not np.isnan(vals_np).any():
        if rs_extremos is not None:                       # VE.26: o primeiro maior e o primeiro menor numa passada
            i_max, i_min = np.empty(len(o_b), dtype=np.int64), np.empty(len(o_b), dtype=np.int64)
            rs_extremos(np.ascontiguousarray(vals_np), o_b, i_max, i_min)
        else:
            idx = np.arange(n_est)
            grande = np.int64(n_est + 1)
            i_max = np.minimum.reduceat(np.where(vals_np == np.repeat(np.maximum.reduceat(vals_np, o_b), m_b), idx, grande),
                                        o_b) - o_b
            i_min = np.minimum.reduceat(np.where(vals_np == np.repeat(np.minimum.reduceat(vals_np, o_b), m_b), idx, grande),
                                        o_b) - o_b
        minimo_b = np.where(laje_b, 0.30, 0.02) * vmax
        ok_max = np.abs(bruto_np[o_b + i_max]) >= minimo_b
        ok_min = np.abs(bruto_np[o_b + i_min]) >= minimo_b
        # VE.9: só as barras com alguma marca passam pelo Python (o conjunto, com a ordem dele, só onde há duas)
        # VE.22 (22/12/2026): as estações marcadas direto em vetor, na ordem de antes (a da iteração do conjunto
        # {máx., mín.} de cada barra, `_primeiro_no_conjunto`), sem o dicionário de conjuntos nem a lista do Python
        alguma = np.flatnonzero(ok_max | ok_min)
        a_, b_ = i_max[alguma], i_min[alguma]
        oa, ob = ok_max[alguma], ok_min[alguma]
        dois = oa & ob & (a_ != b_)
        a_antes = _primeiro_no_conjunto(a_, b_)
        par = np.empty((len(alguma), 2), dtype=np.int64)
        par[:, 0] = np.where(dois, np.where(a_antes, a_, b_), np.where(oa, a_, b_))
        par[:, 1] = np.where(a_antes, b_, a_)
        usar = np.empty((len(alguma), 2), dtype=bool)
        usar[:, 0] = True
        usar[:, 1] = dois
        par += o_b[alguma][:, None]
        rot_k_np = par[usar]
    elif valores != "nenhum":
        vals = vals_np.tolist()
        for ib, d in enumerate(diags):
            o, m = int(o_b[ib]), int(m_b[ib])
            vs = vals[o:o + m]
            i_max = max(range(m), key=lambda i: vs[i])
            i_min = min(range(m), key=lambda i: vs[i])
            minimo = (0.30 if d.tipo == "laje" else 0.02) * vmax
            marcas_de.append({i for i in (i_max, i_min) if abs(d.pontos[i].valor) >= minimo})
    # VE.18 (21/12/2026): as estações marcadas numa lista (na ordem de antes) e os pontos e prioridades entregues ao
    # VTK de uma vez (os mesmos float dos InsertNextPoint e o mesmo int(1000·|v|/vmax)); o texto, valor a valor
    if rot_k_np is None:
        o_l = o_b.tolist()
        rot_k_np = np.asarray([o_l[ib] + i for ib, marcas in enumerate(marcas_de) for i in marcas], dtype=np.int64)
    rot_k = rot_k_np
    em_bloco = None
    if len(rot_k):
        k_np = rot_k_np
        r_xyz = np.take(desenho_np, k_np, axis=0).astype(np.float32)
        r_txt = _fmt_lista(vals_np.take(k_np).tolist())
        r_pri = ((1000 * np.abs(bruto_np.take(k_np))) / vmax).astype(np.int32)
        if dpi is not None:
            from estructo_ui.vista3d import rotulos_em_bloco
            em_bloco = rotulos_em_bloco.criar(r_xyz, r_pri, r_txt, int(texto), COR_VALORES, dpi)
        if em_bloco is None:
            rot_pts.SetData(numpy_to_vtk(r_xyz, deep=True))
            rot_txt.SetNumberOfValues(len(rot_k))
            for n_r, t in enumerate(r_txt):
                rot_txt.SetValue(n_r, t)
            rot_pri.DeepCopy(numpy_to_vtk(r_pri, deep=True, array_type=rot_pri.GetDataType()))
            rot_pri.SetName("prioridade")

    saida: dict[str, list] = {}
    guardadas = na_placa is not None and na_placa.serve(geo)          # VE.28: os vetores delas já foram regravados
    camadas = [("cheio", polis, "poli"), ("linha", linhas, "linha")] if not guardadas else []
    if colorido and not guardadas:
        camadas.append(("eixo", eixos, "eixo"))
        camadas.append(("eixo_laje", eixos_laje, "eixo_laje"))
    for chave, celulas, tipo in camadas:
        if celulas.GetNumberOfCells() == 0:
            continue
        poly = vtkPolyData()
        poly.SetPoints(pts)
        poly.SetPolys(celulas) if tipo == "poli" else poly.SetLines(celulas)
        mapper = vtkPolyDataMapper()
        mapper.SetInputData(poly)
        poly.GetPointData().AddArray(esc)
        poly.GetPointData().SetScalars(cores_faixa)
        mapper.SetColorModeToDirectScalars()
        mapper.ScalarVisibilityOn()
        a = vtkActor()
        a.SetMapper(mapper)
        pr = a.GetProperty()
        pr.LightingOff()
        if tipo == "poli":
            pr.SetOpacity(opacidade)
        elif tipo in ("eixo", "eixo_laje"):         # por cima da barra analítica (mesma profundidade)
            pr.SetLineWidth(LARGURA_EIXO if tipo == "eixo" else LARGURA_EIXO_LAJE)
            mapper.SetResolveCoincidentTopologyToPolygonOffset()
            mapper.SetRelativeCoincidentTopologyLineOffsetParameters(0.0, -8.0)
        else:
            pr.SetLineWidth(3.0 if deformada else 1.2)
        saida[chave] = [a]
    if hach_lin.GetNumberOfCells() and not guardadas:
        poly = vtkPolyData()
        poly.SetPoints(hach_pts)
        poly.SetLines(hach_lin)
        poly.GetPointData().SetScalars(hach_cor)
        mapper = vtkPolyDataMapper()
        mapper.SetInputData(poly)
        mapper.SetColorModeToDirectScalars()
        mapper.ScalarVisibilityOn()
        a = vtkActor()
        a.SetMapper(mapper)
        a.GetProperty().LightingOff()
        a.GetProperty().SetLineWidth(1.0)
        saida["hachura"] = [a]
    if geo["perto_da_origem"] and not guardadas:
        # VE.25: o VTK varria a faixa dos pontos e reescrevia cada um deles antes de mandar à placa, a cada combinação
        for lista in saida.values():
            for a in lista:
                a.GetMapper().SetVBOShiftScaleMethod(vtkPolyDataMapper.DISABLE_SHIFT_SCALE)
    if "eixo" in saida or "eixo_laje" in saida:
        # VE.24 (22/12/2026): os limites da cena (planos de corte da câmera, a cada quadro) pela linha do diagrama e
        # pelos eixos, que têm todos os pontos do cheio; as hachuras ficam entre eles. O VTK percorria as células de
        # todas as camadas de novo a cada combinação (OBRA-7, 06-LAZER: 370 mil células; ~10 % da troca no notebook)
        for chave in ("cheio", "hachura"):
            for a in saida.get(chave, ()):
                a.SetUseBounds(False)
    if na_placa is not None:
        if not guardadas:
            na_placa.guardar(geo, saida)
        for a in na_placa.atores.get("cheio", ()):
            a.GetProperty().SetOpacity(opacidade)
        saida = dict(na_placa.atores)
    selecao = ator_selecao(cena, selecionadas)
    if selecao is not None:
        saida["selecao"] = [selecao]
    if em_bloco is not None:
        saida["valores"] = [em_bloco]
    elif rot_pts.GetNumberOfPoints():
        poly = vtkPolyData()
        poly.SetPoints(rot_pts)
        poly.GetPointData().AddArray(rot_txt)
        poly.GetPointData().AddArray(rot_pri)
        hier = vtkPointSetToLabelHierarchy()
        hier.SetInputData(poly)
        hier.SetLabelArrayName("rotulos")
        hier.SetPriorityArrayName("prioridade")
        tp = hier.GetTextProperty()
        tp.SetFontSize(int(texto))
        tp.SetColor(*COR_VALORES)
        tp.SetBold(False)
        tp.SetShadow(False)
        mapper = vtkLabelPlacementMapper()               # recusa rótulo que se sobrepõe (o de menor valor sai)
        mapper.SetInputConnection(hier.GetOutputPort())
        a = vtkActor2D()
        a.SetMapper(mapper)
        a.n_rotulos = rot_pts.GetNumberOfPoints()
        saida["valores"] = [a]
    if colorido or deformada:
        # a legenda do TQS: no canto superior esquerdo, «Unidade: …» em cima, 14 faixas e 15 rótulos nas divisas
        # envoltória de deslocamentos (05/12/2026): valores e cores da envoltória, a forma de uma combinação só
        forma = f"Forma: {cena.deformada_de}" if deformada and cena.deformada_de else ""
        saida["legenda"] = [barra_de_legenda(lut, unidade, texto, titulo, forma)]
    return saida


def ator_selecao(cena: ve.Cena3D, selecionadas: frozenset[str]):
    """O traço das barras escolhidas (do primeiro ao último ponto de cada uma), por cima do eixo; None sem nenhuma.
    VE.2 (16/12/2026): à parte dos diagramas, para o clique trocar só este ator."""
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    if not selecionadas:
        return None
    sel_pts, sel_lin = vtkPoints(), vtkCellArray()
    diagramas = cena.diagramas
    # VE.16: só os escolhidos são lidos (os outros nem são feitos); VE.18: achados pelo índice da cena, na ordem dela
    na_ordem = getattr(diagramas, "na_ordem", None)
    for bid in (na_ordem(selecionadas) if na_ordem else [b for b in diagramas if b in selecionadas]):
        d = diagramas[bid]
        a = sel_pts.InsertNextPoint(*d.pontos[0].base)
        b = sel_pts.InsertNextPoint(*d.pontos[-1].base)
        sel_lin.InsertNextCell(2)
        sel_lin.InsertCellPoint(a)
        sel_lin.InsertCellPoint(b)
    if not sel_lin.GetNumberOfCells():
        return None
    poly = vtkPolyData()
    poly.SetPoints(sel_pts)
    poly.SetLines(sel_lin)
    m = vtkPolyDataMapper()
    m.SetInputData(poly)
    a = vtkActor()
    a.SetMapper(m)
    a.GetProperty().SetColor(*COR_SELECAO)
    a.GetProperty().SetLineWidth(5.0)
    a.GetProperty().LightingOff()
    return a


# ordem dos atores dos diagramas na cena (a de `atores_diagramas` e os de `_desenhar_diagramas` depois): VE.2 troca a
# seleção sem refazer os outros e os põe de volta nesta ordem (a ordem de desenho, igual à de antes)
ORDEM_ATORES = ("cheio", "linha", "eixo", "eixo_laje", "hachura", "limites", "selecao", "valores", "legenda", "isocurvas",
                "indeformada", "somatorio")


COR_ALVENARIA_OK = (0.25, 0.60, 1.00)          # azul: fora da paleta da flecha (verde → vermelho)
COR_ALVENARIA_FALHA = (1.00, 0.20, 0.90)       # magenta


def atores_flechas(fl, ampliacao: float = 0.0, opacidade_laje: float = 1.0, isolinhas: bool = True,
                   texto: int = 11, selecionado: str = "", linha: dict | None = None,
                   alvenarias=None, escala: str = "tqs") -> dict[str, list]:
    """Atores VTK das flechas da grelha (`analitico.flechas_grelha`, sem Qt; pedido do Eng. Rodrigo de 28/11/2026):
    «lajes» (superfície de cada laje na cor contínua da paleta do TQS, opacidade ajustável), «isolinhas» (nas divisas
    das 14 faixas da legenda), «vigas» (eixo grosso pintado pela flecha), «selecao» e «legenda» (em cm, como o TQS).
    `ampliacao` > 0: deformada, z − ampliação·w (perspectiva); 0: plana na cota da grelha. `alvenarias`: os trechos
    de parede verificados (`flechas_grelha.verificar_alinhamentos`), «alvenarias» em verde (atende) ou vermelho, com
    a flecha relativa e o limite no meio de cada trecho. `escala`: a escala de cores (`ve.ESCALAS`; «tqs» padrão)."""
    from vtkmodules.vtkCommonCore import vtkDoubleArray, vtkPoints, vtkUnsignedCharArray
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkFiltersCore import vtkContourFilter
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    lo, hi = fl.minimo * 100.0, fl.maximo * 100.0           # cm
    legenda = ve.legenda_escala(escala, lo, hi)
    lut = tabela_de_cores(legenda, lo, hi)
    z0 = {}
    for _t, e, i, j in fl.barras:
        z0.setdefault(e, fl.nos[i][2])

    def rgb(v):
        return [int(round(255 * c)) for c in ve.cor_escala(escala, v, lo, hi, legenda)]

    def poly_de(pontos, celulas, valores, linhas=False):
        pts, cel, val, cor = vtkPoints(), vtkCellArray(), vtkDoubleArray(), vtkUnsignedCharArray()
        val.SetName("flecha")
        cor.SetName("cores")
        cor.SetNumberOfComponents(3)
        for p, v in zip(pontos, valores):
            pts.InsertNextPoint(*p)
            val.InsertNextValue(v)
            cor.InsertNextTypedTuple(rgb(v))
        for c in celulas:
            cel.InsertNextCell(len(c), c)
        poly = vtkPolyData()
        poly.SetPoints(pts)
        (poly.SetLines if linhas else poly.SetPolys)(cel)
        poly.GetPointData().SetScalars(cor)
        poly.GetPointData().AddArray(val)
        return poly

    def ator(poly, opacidade=1.0, largura=None):
        m = vtkPolyDataMapper()
        m.SetInputData(poly)
        m.SetScalarModeToUsePointFieldData()
        m.SelectColorArray("cores")
        m.SetColorModeToDirectScalars()
        m.ScalarVisibilityOn()
        a = vtkActor()
        a.SetMapper(m)
        a.GetProperty().LightingOff()
        a.GetProperty().SetOpacity(opacidade)
        if largura:
            a.GetProperty().SetLineWidth(largura)
        return a
    saida: dict[str, list] = {}
    pontos, celulas, valores = [], [], []
    for laje_id, (pts, tri) in fl.campos.items():
        base, z = len(pontos), z0.get(laje_id, 0.0)
        pontos += [(x, y, z - ampliacao * w) for x, y, w in pts]
        valores += [w * 100.0 for _x, _y, w in pts]
        celulas += [tuple(base + k for k in t) for t in tri]
    if celulas:
        poly = poly_de(pontos, celulas, valores)
        saida["lajes"] = [ator(poly, opacidade_laje)]
        if isolinhas and hi > lo:
            poly.GetPointData().SetActiveScalars("flecha")
            iso = vtkContourFilter()
            iso.SetInputData(poly)
            for k, v in enumerate(legenda.rotulos[1:-1]):
                iso.SetValue(k, v)
            iso.Update()
            m = vtkPolyDataMapper()
            m.SetInputConnection(iso.GetOutputPort())
            m.ScalarVisibilityOff()
            a = vtkActor()
            a.SetMapper(m)
            a.GetProperty().SetColor(*ve.COR_ISOLINHA.get(escala, ve.COR_ISOLINHA_PADRAO))
            a.GetProperty().SetLineWidth(1.0)
            a.GetProperty().LightingOff()
            a.n_linhas = iso.GetOutput().GetNumberOfCells()
            saida["isolinhas"] = [a]
    pv, cv, vv, ps, cs = [], [], [], [], []
    for t, e, i, j in fl.barras:
        if t != "viga":
            continue
        for lista_p, lista_c, lista_v in ((pv, cv, vv),) + (((ps, cs, []),) if e == selecionado else ()):
            base = len(lista_p)
            for n in (i, j):
                x, y, z = fl.nos[n]
                lista_p.append((x, y, z - ampliacao * fl.w.get(n, 0.0) + 0.01))
                lista_v.append(fl.w.get(n, 0.0) * 100.0)
            lista_c.append((base, base + 1))
    if cv:
        saida["vigas"] = [ator(poly_de(pv, cv, vv, linhas=True), 1.0, 5.0)]
    if cs:
        a = ator(poly_de(ps, cs, [0.0] * len(ps), linhas=True), 1.0, 8.0)
        a.GetMapper().ScalarVisibilityOff()
        a.GetProperty().SetColor(*COR_SELECAO)
        saida["selecao"] = [a]
    # o ponto de flecha máxima (pedido de 28/11 17h07): esfera branca e o valor; o máximo de cada laje com o valor
    from vtkmodules.vtkFiltersSources import vtkSphereSource
    from vtkmodules.vtkRenderingCore import vtkBillboardTextActor3D
    xs = [p[:2] for p in fl.nos.values()] or [(0.0, 0.0)]
    diag = math.dist(tuple(min(p[k] for p in xs) for k in range(2)), tuple(max(p[k] for p in xs) for k in range(2)))

    def rotulo(texto_, ponto, cor, tamanho):
        t = vtkBillboardTextActor3D()
        t.SetInput(texto_)
        t.SetPosition(*ponto)
        tp = t.GetTextProperty()
        tp.SetFontSize(tamanho)
        tp.SetColor(*cor)
        tp.SetBold(True)
        tp.SetJustificationToCentered()
        tp.SetVerticalJustificationToBottom()
        tp.SetBackgroundColor(*COR_FUNDO_TQS)          # legível sobre qualquer faixa de cor
        tp.SetBackgroundOpacity(0.65)
        return t
    rotulos = []
    for f in fl.lajes:
        z = z0.get(f.laje_id, 0.0) - ampliacao * f.ai + 0.02 * diag
        rotulos.append(rotulo(f"{f.nome} {_fmt(f.at * 100)}", (f.ponto[0], f.ponto[1], z), (0.95, 0.95, 0.95),
                              int(texto)))
    maximo = fl.ponto_maximo()
    if maximo is not None:
        n, wmax = maximo
        x, y, z = fl.nos[n]
        z -= ampliacao * wmax
        esfera = vtkSphereSource()
        esfera.SetCenter(x, y, z)
        esfera.SetRadius(0.012 * max(diag, 1.0))
        esfera.SetThetaResolution(20)
        esfera.SetPhiResolution(12)
        m = vtkPolyDataMapper()
        m.SetInputConnection(esfera.GetOutputPort())
        a = vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(1.0, 1.0, 1.0)
        a.GetProperty().LightingOff()
        saida["maximo"] = [a, rotulo(f"máx {_fmt(wmax * 100)} cm", (x, y, z + 0.035 * max(diag, 1.0)),
                                     (1.0, 1.0, 1.0), int(texto) + 3)]
    if rotulos:
        saida["valores"] = rotulos
    if linha is not None:                       # reta entre dois pontos: distorção e flecha relativa
        pts, cel = vtkPoints(), vtkCellArray()
        zc = sum(z0.values()) / len(z0) if z0 else 0.0
        (ax, ay), (bx, by) = linha["a"], linha["b"]
        ids = []
        for s_, w_ in zip(linha["s"], linha["w"]):
            t = s_ / linha["L"] if linha["L"] else 0.0
            ids.append(pts.InsertNextPoint(ax + t * (bx - ax), ay + t * (by - ay), zc - ampliacao * w_ + 0.02))
        cel.InsertNextCell(len(ids), ids)
        corda = [pts.InsertNextPoint(ax, ay, zc - ampliacao * linha["wa"] + 0.02),
                 pts.InsertNextPoint(bx, by, zc - ampliacao * linha["wb"] + 0.02)]
        cel.InsertNextCell(2, corda)
        poly = vtkPolyData()
        poly.SetPoints(pts)
        poly.SetLines(cel)
        m = vtkPolyDataMapper()
        m.SetInputData(poly)
        a = vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(1.0, 1.0, 1.0)
        a.GetProperty().SetLineWidth(3.0)
        a.GetProperty().LightingOff()
        sm = linha["s_max"] / linha["L"] if linha["L"] else 0.0
        meio = (ax + sm * (bx - ax), ay + sm * (by - ay), zc + 0.05 * max(diag, 1.0))
        dist = linha["distorcao"]
        txt = (f"L = {_fmt(linha['L'])} m   distorção = {'1/' + str(round(1 / dist)) if dist > 1e-9 else '0'}   "
               f"flecha relativa = {_fmt(linha['flecha_relativa'] * 100)} cm")
        saida["linha"] = [a, rotulo(txt, meio, (1.0, 1.0, 1.0), int(texto) + 2)]
    if alvenarias:                              # alinhamentos de alvenaria (Tabela 13.3, paredes)
        zc = sum(z0.values()) / len(z0) if z0 else 0.0
        lista = []
        for ok in (True, False):
            pts, cel = vtkPoints(), vtkCellArray()
            for t in (t for t in alvenarias if t.ok == ok):
                (ax, ay), (bx, by) = t.a, t.b
                ss_, ws_ = (t.s, t.w) if t.s else ((0.0, t.L), (0.0, 0.0))
                ids = [pts.InsertNextPoint(ax + s_ / t.L * (bx - ax), ay + s_ / t.L * (by - ay),
                                           zc - ampliacao * w_ + 0.03) for s_, w_ in zip(ss_, ws_)]
                cel.InsertNextCell(len(ids), ids)
            if not cel.GetNumberOfCells():
                continue
            poly = vtkPolyData()
            poly.SetPoints(pts)
            poly.SetLines(cel)
            m = vtkPolyDataMapper()
            m.SetInputData(poly)
            a = vtkActor()
            a.SetMapper(m)
            a.GetProperty().SetColor(*(COR_ALVENARIA_OK if ok else COR_ALVENARIA_FALHA))
            a.GetProperty().SetLineWidth(6.0)
            a.GetProperty().LightingOff()
            lista.append(a)
        for t in alvenarias:
            (ax, ay), (bx, by) = t.a, t.b
            meio = ((ax + bx) / 2, (ay + by) / 2, zc + 0.02 * max(diag, 1.0))
            txt = f"{_fmt(t.flecha_relativa * 100)} ≤ {_fmt(t.lim * 100)} cm" if t.ok_flecha else \
                f"{_fmt(t.flecha_relativa * 100)} > {_fmt(t.lim * 100)} cm"
            if not t.ok_distorcao:
                txt += f"  θ 1/{round(1 / t.distorcao)}"
            lista.append(rotulo(txt, meio, COR_ALVENARIA_OK if t.ok else COR_ALVENARIA_FALHA, int(texto)))
        saida["alvenarias"] = lista
    saida["legenda"] = [barra_de_legenda(lut, "cm", texto)]
    return saida


def atores_tensoes_solo(tensoes, chave: str, escala: str = "tqs", isolinhas: bool = True, texto: int = 11,
                        selecionado: str = "", relevo: bool = True) -> dict[str, list]:
    """Atores VTK das tensões na base das sapatas (`fundacoes.sapatas.tensoes_base`; pedido do Eng. Rodrigo de
    28/11/2026): «solo» (a base de cada sapata na cor da pressão, na cota do fundo), «isolinhas», «contorno» (a borda
    da base; a selecionada em destaque), «valores» (nome, σ máx e σadm; vermelho quando passa) e «legenda» na unidade de
    pressão do projeto (tf/m² por padrão). `relevo`: o diagrama em pé, para baixo da base (a maior pressão com metade
    do maior lado das sapatas), com as arestas verticais nos cantos; em planta não muda nada."""
    from vtkmodules.vtkCommonCore import vtkDoubleArray, vtkPoints, vtkUnsignedCharArray
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkFiltersCore import vtkContourFilter
    from vtkmodules.vtkRenderingCore import vtkActor, vtkBillboardTextActor3D, vtkPolyDataMapper
    from estructo.fundacoes.sapatas import tensoes_base as tb
    unidade = un.unidade_de_apresentacao("pressao")

    def conv(q):
        return un.em_apresentacao(q, "pressao")
    malhas = [(t, *tb.malha(t, chave)) for t in tensoes]
    valores = [conv(q) for _t, pts, _tri in malhas for _x, _y, q in pts] or [0.0]
    lo, hi = 0.0, max(valores)
    lado = max((max(t.B, t.L) for t in tensoes), default=1.0)
    kz = 0.5 * lado / hi if relevo and hi > 0 else 0.0          # m por unidade de pressão
    legenda = ve.legenda_escala(escala, lo, hi)
    lut = tabela_de_cores(legenda, lo, hi)
    pts_, cel, val, cor = vtkPoints(), vtkCellArray(), vtkDoubleArray(), vtkUnsignedCharArray()
    val.SetName("pressao")
    cor.SetName("cores")
    cor.SetNumberOfComponents(3)
    for t, pts, tri in malhas:
        base = pts_.GetNumberOfPoints()
        for x, y, q in pts:
            v = conv(q)
            pts_.InsertNextPoint(x, y, t.z - kz * v)
            val.InsertNextValue(v)
            cor.InsertNextTypedTuple([int(round(255 * c)) for c in ve.cor_escala(escala, v, lo, hi, legenda)])
        for a, b, c in tri:
            cel.InsertNextCell(3, (base + a, base + b, base + c))
    saida: dict[str, list] = {}
    if cel.GetNumberOfCells():
        poly = vtkPolyData()
        poly.SetPoints(pts_)
        poly.SetPolys(cel)
        poly.GetPointData().SetScalars(cor)
        poly.GetPointData().AddArray(val)
        m = vtkPolyDataMapper()
        m.SetInputData(poly)
        m.SetScalarModeToUsePointFieldData()
        m.SelectColorArray("cores")
        m.SetColorModeToDirectScalars()
        a = vtkActor()
        a.SetMapper(m)
        a.GetProperty().LightingOff()
        saida["solo"] = [a]
        if isolinhas and hi > lo:
            poly.GetPointData().SetActiveScalars("pressao")
            iso = vtkContourFilter()
            iso.SetInputData(poly)
            for k, v in enumerate(legenda.rotulos[1:-1]):
                iso.SetValue(k, v)
            iso.Update()
            mi = vtkPolyDataMapper()
            mi.SetInputConnection(iso.GetOutputPort())
            mi.ScalarVisibilityOff()
            ai = vtkActor()
            ai.SetMapper(mi)
            ai.GetProperty().SetColor(*ve.COR_ISOLINHA.get(escala, ve.COR_ISOLINHA_PADRAO))
            ai.GetProperty().LightingOff()
            ai.n_linhas = iso.GetOutput().GetNumberOfCells()
            saida["isolinhas"] = [ai]
    contornos, rotulos = [], []
    for t in tensoes:
        pc, cc = vtkPoints(), vtkCellArray()
        cantos = ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))
        ids = [pc.InsertNextPoint(*t.para_planta(su * t.B / 2, sv * t.L / 2), t.z + 0.005) for su, sv in cantos]
        cc.InsertNextCell(len(ids), ids)
        if kz > 0 and t._escolhidas(chave):              # arestas verticais do diagrama em pé
            for su, sv in cantos[:4]:
                u, v = su * t.B / 2, sv * t.L / 2
                q = conv(float(t.pressao(chave, u, v)))
                x, y = t.para_planta(u, v)
                cc.InsertNextCell(2, (pc.InsertNextPoint(x, y, t.z), pc.InsertNextPoint(x, y, t.z - kz * q)))
        poly = vtkPolyData()
        poly.SetPoints(pc)
        poly.SetLines(cc)
        m = vtkPolyDataMapper()
        m.SetInputData(poly)
        a = vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(*(COR_SELECAO if t.sapata_id == selecionado else (0.85, 0.85, 0.85)))
        a.GetProperty().SetLineWidth(4.0 if t.sapata_id == selecionado else 1.5)
        a.GetProperty().LightingOff()
        contornos.append(a)
        if not t._escolhidas(chave):
            continue
        q, (u, v) = t.maximo(chave)
        ok = t.atende(chave)
        txt = f"{t.nome}\n{_fmt(conv(q))}" + (f" / {_fmt(conv(t.sigma_adm))}" if t.sigma_adm else "")
        r = vtkBillboardTextActor3D()
        r.SetInput(txt)
        r.SetPosition(*t.para_planta(0.0, 0.0), t.z + 0.10)
        tp = r.GetTextProperty()
        tp.SetFontSize(int(texto))
        tp.SetBold(True)
        tp.SetColor(*((1.0, 0.35, 0.35) if ok is False else (0.95, 0.95, 0.95)))
        tp.SetJustificationToCentered()
        tp.SetBackgroundColor(*COR_FUNDO_TQS)
        tp.SetBackgroundOpacity(0.65)
        rotulos.append(r)
    saida["contorno"] = contornos
    if rotulos:
        saida["valores"] = rotulos
    saida["legenda"] = [barra_de_legenda(lut, unidade, texto)]
    return saida


class VistaEsforcos(VistaAnalitica3D):
    """A vista analítica sem o rótulo de unidades do modelo (m, kN/m): aqui as unidades estão na legenda e na
    tabela, na apresentação do projeto, e o aviso de validação fica na barra de seleção."""

    mostrar_solido = False

    def __init__(self, parent=None, fundo_escuro: bool = True) -> None:
        super().__init__(parent, fundo_escuro)
        self.cores_nomes = dict(CORES_TITULOS)
        self.opcoes.molas_em_cubo = True          # apoios elásticos como cubos bege translúcidos (TQS)
        # «Modelo 3D» (pedido de 28/11/2026 10h19): a volumetria do edifício escura e quase transparente
        self.renderer.cor_transparente = COR_VOLUMETRIA_ESFORCOS
        # VE.24: sem o descarte por ator fora da vista, que pede os limites de todos (também os do cheio e das
        # hachuras) a cada quadro; cada camada dos diagramas é um ator só, do pavimento inteiro. Os sólidos do «Modelo
        # 3D» fora da vista passam a ir à placa, que os recorta: a imagem é a mesma
        self.renderer.ren.GetCullers().RemoveAllItems()
        self.renderer.ren.AddObserver("StartEvent", fraco(self._antes_do_quadro))
        self.renderer.cor_aresta_transparente = COR_ARESTA_VOLUMETRIA_ESFORCOS
        self.renderer.opacidade_aresta_transparente = OPACIDADE_ARESTA_VOLUMETRIA_ESFORCOS

    clique_livre = None                        # «Reta» das flechas: recebe o ponto (x, y, z) clicado

    # VE.7 (16/12/2026, pedido do Eng. Rodrigo: manipulação da vista «quase instantânea»): o posicionador de rótulos do
    # VTK recoloca e redesenha todos os valores a cada quadro (~25 ms de CPU por quadro na grelha de um pavimento, mais
    # que o resto da cena). Enquanto a câmera anda (arrasto, roda, voo), os rótulos de valores saem da tela; voltam
    # ESPERA_ROTULOS_MS depois de ela parar, como as nervuras do 3D (JA.9).
    ESPERA_ROTULOS_MS = 200
    _rotulos_escondidos: tuple = ()
    _relogio_rotulos = None

    def _atores_de_rotulos(self) -> list:
        from vtkmodules.vtkRenderingLabel import vtkLabelPlacementMapper
        atores = self.renderer.ren.GetActors2D()
        atores.InitTraversal()
        saida = []
        for _ in range(atores.GetNumberOfItems()):
            a = atores.GetNextActor2D()
            if a is not None and (isinstance(a.GetMapper(), vtkLabelPlacementMapper) or hasattr(a, "em_bloco")):
                saida.append(a)
        return saida

    def _antes_do_quadro(self, ren, _evento) -> None:
        """VE.29: os valores num desenho só escolhem de novo os que cabem quando a câmera ou a janela mudam."""
        ajustar_legendas(ren)
        atores = ren.GetActors2D()
        atores.InitTraversal()
        for _ in range(atores.GetNumberOfItems()):
            a = atores.GetNextActor2D()
            if hasattr(a, "em_bloco") and a.GetVisibility() and not a.em_bloco.atualizar(ren, a):
                if self.refazer_valores is not None and not self._valores_pedidos:
                    self._valores_pedidos = True
                    QTimer.singleShot(0, self, self._valores_de_novo)

    refazer_valores = None                     # o visualizador: os diagramas de novo, na resolução nova da janela
    _valores_pedidos = False

    def _valores_de_novo(self) -> None:
        self._valores_pedidos = False
        if not self.fechada and self.refazer_valores is not None:
            self.refazer_valores()

    def _camera_andando(self) -> None:
        super()._camera_andando()
        if not self._rotulos_escondidos:
            atores = [a for a in self._atores_de_rotulos() if a.GetVisibility()]
            for a in atores:
                a.SetVisibility(False)
            self._rotulos_escondidos = tuple(atores)
        if self._rotulos_escondidos:
            self._pedir_rotulos()

    def _camera_mudou(self) -> None:
        super()._camera_mudou()
        if self._rotulos_escondidos:
            self._pedir_rotulos()

    def _pedir_rotulos(self) -> None:
        if self._relogio_rotulos is None:
            self._relogio_rotulos = QTimer(self)
            self._relogio_rotulos.setSingleShot(True)
            self._relogio_rotulos.timeout.connect(self._rotulos_voltam)
        self._relogio_rotulos.start(self.ESPERA_ROTULOS_MS)

    def _rotulos_voltam(self) -> None:
        estilo = self.interator.GetInteractorStyle() if self.interator is not None else None
        if estilo is not None and estilo.GetState() != 0:          # ainda arrastando: espera soltar
            self._pedir_rotulos()
            return
        for a in self._rotulos_escondidos:
            a.SetVisibility(True)
        self._rotulos_escondidos = ()
        self.desenhar()

    def clicar(self, x: int, y: int, aditivo: bool = False) -> str:
        if self.clique_livre is not None:
            ponto = self.ponto_clicado(x, y)
            if ponto is not None:
                self.clique_livre(ponto)
            return ""
        return super().clicar(x, y, aditivo)

    def ponto_clicado(self, x: int, y: int, z_plano: float | None = None):
        """O ponto do mundo sob o pixel: o da superfície desenhada (lajes das flechas) ou, no vazio, o do raio da câmera
        com o plano horizontal `z_plano` (padrão: o ponto focal)."""
        from vtkmodules.vtkRenderingCore import vtkCellPicker
        ren = self.renderer.ren
        picker = vtkCellPicker()
        picker.SetTolerance(0.0005)
        if picker.Pick(x, y, 0.0, ren):
            return tuple(picker.GetPickPosition())
        pontos = []
        for profundidade in (0.0, 1.0):
            ren.SetDisplayPoint(x, y, profundidade)
            ren.DisplayToWorld()
            px, py, pz, pw = ren.GetWorldPoint()
            pontos.append((px / pw, py / pw, pz / pw))
        (x0, y0, z0), (x1, y1, z1) = pontos
        zp = ren.GetActiveCamera().GetFocalPoint()[2] if z_plano is None else z_plano
        if abs(z1 - z0) < 1e-12:
            return None
        t = (zp - z0) / (z1 - z0)
        return x0 + t * (x1 - x0), y0 + t * (y1 - y0), zp

    def definir_fundo_escuro(self, escuro: bool) -> None:
        """O fundo escuro aqui é o grafite do visualizador do TQS (o claro continua o do tema)."""
        super().definir_fundo_escuro(escuro)
        self.renderer.fundos_do_tema = (self.renderer.fundos_do_tema[0], COR_FUNDO_TQS)
        self.renderer.definir_fundo_escuro(escuro)

    def pedir_solidos(self) -> None:
        """Começa a montar a cena física (noutra linha, na tela); os sólidos aparecem quando chegam."""
        if self.cena.carga_sob_demanda:
            self.cena.carga_sob_demanda = False
            self.desenhar()

    def _concluir_recorte(self) -> None:
        if self.cena.carga_sob_demanda and self.cena.carga_pendente():
            return                                  # o quadro não espera a cena física que ninguém pediu
        super()._concluir_recorte()

    def _depois_da_carga(self) -> None:
        # a câmera é a do visualizador (`_enquadrar_barras`): a cena física que chega depois não reenquadra
        self._vista_apos_carga, self._enquadrar_apos_carga = None, False
        super()._depois_da_carga()

    def desenhar(self) -> None:
        """Com o modelo 3D desligado, nenhum lote do sólido aparece (nem o das repetições do pavimento tipo, que a
        visibilidade por elemento não alcança)."""
        super().desenhar()
        cena = self.cena
        so_o_pavimento = cena.pavimento_ativo if cena.modo == "isolado" else None
        for lote in self.renderer.lotes.values():
            # grelha (pedido de 28/11/2026 10h31, «só o pavimento»): o modelo 3D mostra só o pavimento da grelha
            if self.mostrar_solido and (so_o_pavimento is None or lote.chave[0] == so_o_pavimento):
                self.renderer._aplicar_estado(lote)      # volta à visibilidade do modo (pavimento isolado ou todos)
                continue
            for a in (getattr(lote, "solido", None), getattr(lote, "linhas", None)):
                if a is not None:
                    a.SetVisibility(False)

    molas_visiveis = True

    def ver_molas_do_solo(self, ver: bool) -> None:
        """SE.7d: o símbolo das molas do solo; vale também para os próximos redesenhos das camadas."""
        self.molas_visiveis = ver
        for a in self._atores_analiticos.get("molas_solo", []):
            a.SetVisibility(ver)

    def redesenhar_analitico(self) -> None:
        super().redesenhar_analitico()
        self.ver_molas_do_solo(self.molas_visiveis)
        if self._rotulo is not None:
            self.renderer.ren.RemoveActor(self._rotulo)
            self._rotulo = None
            self.desenhar()


def resolver_modelo(projeto, edificio, chave: str):
    """(snapshot, resultados, combinações, avisos) do modelo: pórtico (chave "") ou grelha do pavimento."""
    if not chave:       # IU.F10: o do último global ou da última abertura, se o modelo não mudou
        from estructo.execucao_global import portico_para_consulta
        return portico_para_consulta(projeto, edificio, "visualizador")
    if ef.e_da_fundacao(chave):
        from estructo.fundacoes.interacao import portico_com_fundacao as pf
        return pf.resolver(projeto, edificio, chave[len(ef.PREFIXO):])
    if chave.startswith(ETAPA):
        from estructo.aplicacoes import etapas_no_calculo as ec
        return ec.para_consulta(projeto, edificio, chave[len(ETAPA):])
    from estructo.vigas import processamento as pr
    pav_id, nivel = va.chave_da_grelha(chave)
    if nivel:
        snap = va.gerar_modelo(projeto, edificio, chave)
        from estructo.analitico import combinacoes as cm
        coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
        combs, av = cm.combinacoes(snap.casos, coef, psi, excepcional=cm.excepcionais_do_projeto(projeto, edificio),
                                   pares_que_somam=cm.pares_do_projeto(projeto, edificio))     # D-376
        return snap, cm.resolver_casos(snap), list(combs), list(av)
    from estructo_ui import resultado_do_global as rg      # RR.10: a do último global, com o modelo igual
    p = rg.grelha_do_global(projeto, edificio, pav_id) or pr.resolver_grelha(projeto, edificio, pav_id)
    return p.snapshot, p.resultados, p.combinacoes, list(p.avisos)


class TabelaDeDados(QTableWidget):
    """SE.10e: a tabela dos dados do elemento. Com `medir_colunas`, a largura «pelo conteúdo» sai dos textos já medidos: a do Qt mede todas as
    células de novo a cada troca de combinação da bacia (9 ms com 370 linhas). As larguras são as mesmas."""
    LINHAS_DO_QT = 1000                                             # além delas o Qt mede só uma parte (`resizeContentsPrecision`)

    def __init__(self) -> None:
        super().__init__(0, 0)
        self._medidos: dict[str, int] = {}
        self._larguras: tuple[int, list[int]] | None = None         # (linhas, largura de cada coluna)

    def medir_colunas(self, linhas: list[list[str]]) -> None:
        """`linhas`: os textos que a tabela mostra, todos com a mesma letra."""
        self._larguras = None
        if not linhas or len(linhas) > self.LINHAS_DO_QT:
            return
        larguras = [0] * len(linhas[0])
        for i, celulas in enumerate(linhas):
            for col, txt in enumerate(celulas):
                w = self._medidos.get(txt)
                if w is None:
                    w = self._medidos[txt] = self.sizeHintForIndex(self.model().index(i, col)).width()
                if w > larguras[col]:
                    larguras[col] = w
        self._larguras = len(linhas), [w + int(self.showGrid()) for w in larguras]

    def esquecer_colunas(self) -> None:
        self._larguras = None

    def sizeHintForColumn(self, coluna: int) -> int:                # noqa: N802 (Qt)
        if self._larguras is not None and self._larguras[0] == self.rowCount() and coluna < len(self._larguras[1]):
            return self._larguras[1][coluna]
        return super().sizeHintForColumn(coluna)

    def changeEvent(self, evento) -> None:                          # noqa: N802 (Qt)
        if evento.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._medidos, self._larguras = {}, None
        super().changeEvent(evento)


class VisualizadorEsforcos(QWidget):
    """Janela do visualizador de esforços e deslocamentos (pórtico e grelhas), nas quatro regiões do TQS."""
    fechada = Signal(object)

    def __init__(self, projeto, edificio, modelo: str = "", resultado: str = "My", resolver=None,
                 em_segundo_plano: bool = True, parent=None, finalidade: str | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        self.setObjectName("visualizadorEsforcos")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.projeto, self.edificio = projeto, edificio
        self._resolver = resolver or resolver_modelo
        self._segundo_plano = em_segundo_plano
        self.setWindowTitle(f"Estructo • Visualizador de esforços e deslocamentos • {edificio.nome}")
        self._cache: dict[str, tuple] = {}
        self._das_etapas: dict[str, object] = {}   # PRE.10b2: chave → filtro das peças de pé
        self._titulo_do_erro = ""                  # PRE.10e: o motivo na tela, até um cálculo dar certo
        self._conteudos: dict[str, str] = {}       # PRE.10e: chave → conteúdo do modelo (`_conteudo`) no cálculo
        self._atores: dict[str, list] = {}
        self._caso_desenhado = None            # o caso das setas de carga que estão na vista
        self._na_placa = DadosNaPlaca()         # VE.28: as camadas dos diagramas guardadas entre combinações
        self._descartados: list = []               # VE.23: atores que saíram, soltos depois do quadro
        self._indeformada = None                   # VE.30: (bases das barras, ator), enquanto as barras forem as mesmas
        self.dados = None                       # (snap, resultados, combinações, avisos)
        self._avaliadores: dict = {}            # chave do modelo → (avaliador de `ve.cena`, famílias já calculadas)
        self._avaliador = None
        self._aquecidas: set = set()
        self.cena: ve.Cena3D | None = None
        self.selecionado = ""
        self.colorido = True
        self.modo_valores = "extremos"
        self.tipos = {"pilar", "viga", "laje", "estaca"}
        self.direcoes: set[str] | None = None
        self.flechas = None                     # `flechas_grelha.FlechasGrelha` do pavimento (botão «Flechas»)
        self._flechas_cache: dict[str, object] = {}

        # --- região 2: barra de seleção. Pedido de 27/11/2026 18h58: em vez dos menus Selecionar e Visualizar,
        # botões que se marcam e desmarcam, em grupos com nome (como um ribbon), e o acesso rápido em cima.
        barra = QFrame()
        barra.setObjectName("barraSelecaoEsforcos")
        pintar(barra, estilo_barra)
        linhas = QVBoxLayout(barra)
        linhas.setContentsMargins(8, 6, 8, 4)
        linhas.setSpacing(4)

        rapido = QHBoxLayout()
        rapido.setSpacing(6)
        self.modelo = QComboBox()
        self.modelo.setObjectName("modeloEsforcos")
        for rotulo, chave in self._modelos():
            self.modelo.addItem(rotulo, chave)
        self.botao_recalcular = QPushButton()          # PRE.10d (etapas) e PRE.10e (todos os modelos)
        self.botao_recalcular.setObjectName("recalcularModelo")
        self.botao_recalcular.setToolTip("Os resultados na tela são os de antes da última alteração do modelo.")
        pintar(self.botao_recalcular, lambda: f"background: {CORES.ambar_fundo}; color: #5A3B00; border: 1px solid {CORES.ambar};"
                                         " padding: 2px 8px; border-radius: 3px;")
        self.botao_recalcular.clicked.connect(lambda: self.carregar())
        self.botao_recalcular.hide()
        self._revisao_da_lista = self._revisao_da_cena = self._revisao_vista = self._revisao_conferida = projeto.revisao
        self._tempo_do_conteudo = 0.0
        self.combinacao = QComboBox()
        self.combinacao.setObjectName("combinacaoEsforcos")
        self.combinacao.setMinimumWidth(240)
        self.piso_inicial, self.piso_final = QComboBox(), QComboBox()
        self.piso_inicial.setObjectName("pisoInicialEsforcos")
        self.piso_final.setObjectName("pisoFinalEsforcos")
        self._pisos: list[tuple[str, int]] = []             # (pavimento, repetição) de cada linha das duas listas
        self._refazer_pisos()
        # o resultado é escolhido pelos botões do grupo «Resultado»; a lista fica como o estado (não aparece)
        self.resultado = QComboBox(self)
        self.resultado.setObjectName("resultadoEsforcos")
        self.resultado.setVisible(False)
        for rotulo, chave in RESULTADOS:
            self.resultado.addItem(rotulo, chave)
        self._rotulos_piso: list[QLabel] = []
        for rotulo, w in (("Modelo", self.modelo), ("Caso ou combinação", self.combinacao),
                          ("Piso inicial", self.piso_inicial), ("Piso final", self.piso_final)):
            r = QLabel(rotulo)
            r.setObjectName("rotuloRapido")
            if rotulo.startswith("Piso"):
                self._rotulos_piso.append(r)
            rapido.addWidget(r)
            rapido.addWidget(w)
        rapido.addStretch(1)
        self.aviso = QLabel(ve.AVISO)
        self.aviso.setObjectName("avisoEsforcos")
        pintar(self.aviso, lambda: f"background: {CORES.ambar_fundo}; color: #5A3B00; border: 1px solid {CORES.ambar};"
                                   " padding: 2px 8px; border-radius: 3px;")
        rapido.addWidget(self.aviso)
        linhas.addLayout(rapido)

        self._criar_acoes()
        grupos = QHBoxLayout()
        grupos.setSpacing(0)
        grupos.setContentsMargins(0, 0, 0, 0)
        self.titulos_grupos: list[str] = []
        self._widgets_grupos: dict[str, tuple[QWidget, QFrame | None]] = {}
        for i, (titulo, conteudo) in enumerate(self._grupos()):
            self.titulos_grupos.append(titulo)
            sep = None
            if i:
                sep = QFrame()
                sep.setObjectName("separadorGrupo")
                sep.setFrameShape(QFrame.Shape.VLine)
                grupos.addWidget(sep)
            w = self._grupo(titulo, conteudo)
            grupos.addWidget(w)
            self._widgets_grupos[titulo] = (w, sep)
        grupos.addStretch(1)
        faixa = QWidget()
        faixa.setLayout(grupos)
        rolagem = QScrollArea()
        rolagem.setObjectName("faixaBotoesEsforcos")
        rolagem.setWidget(faixa)
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        rolagem.setFixedHeight(faixa.sizeHint().height() + rolagem.horizontalScrollBar().sizeHint().height() + 2)
        linhas.addWidget(rolagem)

        # --- regiões 3 e 4: árvore e dados do elemento
        self.arvore = QTreeWidget()
        self.arvore.setObjectName("arvoreEsforcos")
        self.arvore.setHeaderLabel("Edifício")
        dados = QWidget()
        dl = QVBoxLayout(dados)
        dl.setContentsMargins(4, 4, 4, 4)
        self.titulo_dados = QLabel(SEM_ELEMENTO)
        self.titulo_dados.setObjectName("tituloDadosEsforcos")
        self.titulo_dados.setWordWrap(True)
        self.titulo_dados.setStyleSheet("font-weight: 600;")
        self.tabela = TabelaDeDados()
        self.tabela.setObjectName("tabelaEsforcos")
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        dl.addWidget(self.botao_recalcular)           # aqui, e não na barra de cima, que alargaria a janela
        dl.addWidget(self.titulo_dados)
        dl.addWidget(self.tabela, 1)
        esquerda = QSplitter(Qt.Orientation.Vertical)
        esquerda.addWidget(self.arvore)
        esquerda.addWidget(dados)
        esquerda.setSizes([420, 380])

        # --- região 1: área gráfica
        self.vista = VistaEsforcos(None, True)
        self.vista.refazer_valores = self._desenhar_diagramas
        self.vista.opcoes.camadas = set(CAMADAS_PADRAO)
        self.vista.opcoes.nomes = set()
        if self.vista.interator is not None:            # sem ele na vista fora da tela
            self.vista.interator.AddObserver("MouseMoveEvent", fraco(self._cursor_andou))
        self.vista.barraClicada.connect(lambda el, _b: self.escolher(el))
        self.vista.atalho_esc_medicao.activated.connect(self._medicao_concluida)

        divisao = QSplitter(Qt.Orientation.Horizontal)
        divisao.addWidget(esquerda)
        divisao.addWidget(self.vista)
        divisao.setStretchFactor(1, 1)
        divisao.setSizes([300, 1200])
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        col.addWidget(barra)
        col.addWidget(divisao, 1)

        # VE.8b (16/12/2026): a cena física (sólidos e recorte dos encontros, ~5 s no pórtico da OBRA-7) só é montada
        # quando o «Modelo 3D» ou a medição pedem (`VistaEsforcos.pedir_solidos`), noutra linha; antes, o 1º quadro
        # esperava por ela
        self.vista.cena.carga_sob_demanda = True
        self.vista.cena.malhas_na_montagem = True      # VE.10: o lote transparente só junta as peças na chegada
        self.vista.carregar(edificio, None, modo="edificio")
        self.vista.definir_fundo_escuro(self.acao_fundo.isChecked())   # o botão manda, qualquer que seja o padrão da vista
        self.vista.cena.definir_solido("desligado")
        self.vista.nomes_elementos = self._nomes()
        i = self.modelo.findData(modelo)
        self.modelo.setCurrentIndex(max(0, i))
        self.resultado.setCurrentIndex(max(0, self.resultado.findData(resultado)))
        self.modelo.currentIndexChanged.connect(lambda _i: self.carregar())
        relogio = QTimer(self)                         # PRE.10d: a janela não é modal, e o modelo muda com ela aberta
        relogio.timeout.connect(self.conferir_modelos)
        relogio.start(700)
        self.combinacao.currentIndexChanged.connect(lambda _i: self.redesenhar())
        self.resultado.currentIndexChanged.connect(lambda _i: self._resultado_mudou())
        self.resultado.currentIndexChanged.connect(lambda _i: self._atualizar_contexto())
        for a in (self.acao_flechas, self.acao_tensoes_solo, self.acao_recalques):
            a.toggled.connect(lambda _v: self._atualizar_contexto())
        for c in (self.piso_inicial, self.piso_final):
            c.currentIndexChanged.connect(lambda _i: self.redesenhar())
        self.arvore.itemClicked.connect(lambda it, _c: self.escolher(it.data(0, Qt.ItemDataRole.UserRole) or ""))
        self.resize(1600, 900)
        self.carregar()
        if finalidade:
            self.escolher_finalidade(finalidade)

    def escolher_finalidade(self, finalidade: str) -> bool:
        """PV.1 (15/12/2026): a Grelha ELU ou ELS da pasta do pavimento abre aqui, no visual do TQS, já na envoltória
        (máximos) da finalidade: «ELU» = as combinações últimas; «ELS» = as quase permanentes (as da flecha) ou, sem
        elas, a primeira de serviço. Devolve False se a finalidade não tiver combinações (fica a escolha de antes)."""
        from estructo.fundacoes.blocos import cargas as cb
        fins = [e.combinacoes[0].finalidade for e in getattr(self, "_envoltorias", ()) if e.combinacoes]
        if finalidade == cb.ELU:
            alvo = cb.ELU if cb.ELU in fins else None
        else:
            alvo = cb.QUASE_PERMANENTE if cb.QUASE_PERMANENTE in fins else next((f for f in fins if f != cb.ELU), None)
        i = self.combinacao.findText(f"Envoltória {alvo}: máximos") if alvo else -1
        if i < 0:
            return False
        self.combinacao.setCurrentIndex(i)
        self.setWindowTitle(f"Estructo • Grelha {finalidade} • {self.modelo.currentText()} • {self.edificio.nome}")
        return True

    def mostrar_reacoes(self) -> None:
        """O somatório e a tabela de reações na primeira combinação (na envoltória não há soma)."""
        i = next((i for i in range(self.combinacao.count()) if (self.combinacao.itemData(i) or ("",))[0] == "comb"), -1)
        if i >= 0:
            self.combinacao.setCurrentIndex(i)
        self.acao_somatorio.setChecked(True)

    # --- botões da barra de seleção ---------------------------------------------------------------------------------
    def _acao(self, texto: str, icone_nome: str | None, dica: str, marcavel: bool = True, marcada: bool = False,
              nome: str = "") -> QAction:
        a = QAction(texto, self)
        if icone_nome:
            a.setIcon(icone(icone_nome))
        a.setCheckable(marcavel)
        a.setChecked(marcada)
        a.setToolTip(f"<b>{texto}</b><br>{dica}")
        if nome:
            a.setObjectName(nome)
        return a

    def _botao(self, acao: QAction, so_texto: bool = False) -> QToolButton:
        """Botão pequeno do ribbon: ícone de 16 px com o texto ao lado (ou só o texto, nos segmentos); marcado fica
        com o fundo da seleção e a borda petróleo."""
        b = QToolButton()
        b.setDefaultAction(acao)
        b.setAutoRaise(True)
        b.setIconSize(QSize(16, 16))
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly if so_texto
                             else Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        b.setObjectName("botaoSegmento" if so_texto else "botaoPequeno")
        b.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.botoes[acao.text()] = b
        return b

    def _botao_menu(self, acao: QAction) -> QToolButton:
        """Botão pequeno que abre o menu da ação (escolha numa lista, como a escala de cores)."""
        b = self._botao(acao)
        b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        return b

    @property
    def escala_cores(self) -> str:
        a = self.acoes_escala.checkedAction()
        return a.data() if a is not None else ve.ESCALA_PADRAO

    def _escala_mudou(self) -> None:
        for a in (self.acao_escala, self.acao_escala_diagrama):
            a.setText(f"Cores: {ve.ESCALAS[self.escala_cores][0]}")
        self._desenhar_diagramas()

    def _deslizante(self, rotulo: str, minimo: int, maximo: int, valor: int, ao_mudar, sufixo: str = "") -> QSlider:
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(minimo, maximo)
        s.setValue(valor)
        s.setFixedWidth(76)
        s.setToolTip(rotulo)
        s.nome_rotulo = rotulo
        r = QLabel()
        r.setObjectName("rotuloDeslizante")

        def mostrar(v):
            r.setText(f"{rotulo} {v}{sufixo}")
        mostrar(valor)
        s.valueChanged.connect(mostrar)
        s.valueChanged.connect(lambda _v: ao_mudar())
        s.rotulo = r
        return s

    @staticmethod
    def _coluna_deslizantes(*deslizantes, empilhado: bool = False) -> QWidget:
        """Deslizantes numa coluna: rótulo ao lado (ou, `empilhado`, em cima) de cada um."""
        w = QWidget()
        g = QVBoxLayout(w)
        g.setContentsMargins(4, 0, 2, 0)
        g.setSpacing(2)
        for s in deslizantes:
            h = QVBoxLayout() if empilhado else QHBoxLayout()
            h.setSpacing(2 if empilhado else 4)
            if not empilhado:      # largura do rótulo com o maior valor («Transparência 100 %» não corta)
                s.rotulo.setMinimumWidth(max(76, s.rotulo.fontMetrics().horizontalAdvance(
                    s.nome_rotulo + f" {s.maximum()} %") + 4))
            h.addWidget(s.rotulo)
            h.addWidget(s)
            g.addLayout(h)
        if empilhado:
            g.addStretch(1)
        return w

    @staticmethod
    def _grupo(titulo: str, conteudo: list, linhas: int = 3) -> QWidget:
        """Grupo do ribbon: os botões em `linhas` linhas, preenchidas por coluna; deslizantes numa coluna própria;
        o nome do grupo embaixo."""
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 0, 4, 0)
        v.setSpacing(0)
        grade = QGridLayout()
        grade.setHorizontalSpacing(2)
        grade.setVerticalSpacing(1)
        col = lin = 0
        for x in conteudo:
            if isinstance(x, QToolButton):
                grade.addWidget(x, lin, col)
                lin += 1
                if lin == linhas:
                    lin, col = 0, col + 1
            else:
                if lin:
                    lin, col = 0, col + 1
                grade.addWidget(x, 0, col, linhas, 1)
                col += 1
        v.addLayout(grade)
        v.addStretch(1)                       # nomes dos grupos alinhados embaixo
        t = QLabel(titulo)
        t.setObjectName("tituloGrupo")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(t)
        return w

    def _criar_acoes(self) -> None:
        self.botoes: dict[str, QToolButton] = {}
        # Resultado: um botão por grandeza, só um marcado
        self.acoes_resultado = QActionGroup(self)
        for chave, (curto, dica) in BOTOES_RESULTADO.items():
            a = self._acao(curto, None, f"{ve.GRANDEZAS[chave][0]}. {dica}")
            a.setData(chave)
            a.triggered.connect(lambda _c=False, k=chave: self.resultado.setCurrentIndex(self.resultado.findData(k)))
            self.acoes_resultado.addAction(a)
        # Elementos com diagrama
        self.acoes_tipos: dict[str, QAction] = {}
        for chave, rotulo, ic in (("pilar", "Pilares", "filtro_pilares"), ("viga", "Vigas", "filtro_vigas"),
                                  ("laje", "Lajes", "filtro_lajes"), ("estaca", "Estacas", "filtro_estacas")):
            a = self._acao(rotulo, ic, f"Mostra ou oculta os diagramas das barras de {rotulo.lower()}.",
                           marcada=True)
            a.toggled.connect(lambda _v: self._tipos_mudaram())
            self.acoes_tipos[chave] = a
        # Direção das barras
        self.acoes_direcoes: dict[str, QAction] = {}
        for chave, (rotulo, ic) in ICONES_DIRECAO.items():
            a = self._acao(rotulo, ic, f"Mostra ou oculta as barras {ve.DIRECOES[chave].lower()} (diagramas e "
                           f"modelo), com tolerância de {ve.TOLERANCIA_DIRECAO:g}°.", marcada=True)
            a.toggled.connect(lambda _v: self._direcoes_mudaram())
            self.acoes_direcoes[chave] = a
        # Diagrama
        self.acao_gradiente = self._acao("Gradiente", "cor", "Diagramas na escala de cores da legenda; desmarcado: "
                                         "positivo vermelho e negativo azul.", marcada=True, nome="gradienteEsforcos")
        self.acao_gradiente.toggled.connect(self._gradiente_mudou)
        self.acoes_valores = QActionGroup(self)
        for rotulo, chave, dica in VALORES:
            a = self._acao(rotulo, None, dica, marcada=chave == "extremos")
            a.setData(chave)
            a.triggered.connect(lambda _c=False, k=chave: self._valores_mudaram(k))
            self.acoes_valores.addAction(a)
        self.zoom = self._deslizante("Zoom", 10, 500, 100, self._desenhar_diagramas, " %")
        self.zoom.setObjectName("zoomDiagramas")
        self.discretizacao = self._deslizante("Divisões", 1, 20, 4, self.redesenhar)
        self.discretizacao.setObjectName("discretizacaoDiagramas")
        self.zoom.setToolTip("Zoom dos diagramas: 100 % = o maior valor com uma fração fixa do tamanho do modelo.")
        self.discretizacao.setToolTip("Discretização: número de trechos em que cada barra é dividida no diagrama.")
        self.texto = self._deslizante("Texto", 8, 20, 11, self._desenhar_diagramas, " pt")
        self.texto.setToolTip("Tamanho do texto dos valores, em pontos.")
        # a «Transparência» do grupo Diagrama do TQS V26 (pedido de 28/11/2026 10h18): o cheio dos diagramas
        self.transparencia_diagrama = self._deslizante("Transparência", 0, 90, round(100 * (1 - OPACIDADE_DIAGRAMA)),
                                                       self._transparencia_diagrama_mudou, " %")
        self.transparencia_diagrama.setObjectName("transparenciaDiagramas")
        self.transparencia_diagrama.setToolTip("Transparência do cheio dos diagramas: 0 % opaco, 90 % quase invisível.")
        # Vínculos (por tipo) e modelo
        self.acoes_apoios: dict[str, QAction] = {}
        for chave, (rotulo, ic, dica) in TIPOS_VINCULO.items():
            a = self._acao(rotulo, ic, dica, marcada=True)
            a.toggled.connect(lambda _v: self._camadas_mudaram())
            self.acoes_apoios[chave] = a
        self.acao_indeformada = self._acao("Indeformada", "indeformada", "No resultado Deslocamentos: mostra a "
                                           "estrutura indeformada em linhas cinza finas sob a deformada, como o "
                                           "«Mostrar indeformada» do TQS; desmarcado, só a deformada.",
                                           marcada=True, nome="acaoIndeformada")
        self.acao_indeformada.toggled.connect(lambda _v: self._desenhar_diagramas())
        self.acao_isocurvas = self._acao("Isocurvas", "isocurvas_lajes", "Linhas de mesmo valor do resultado nas "
                                         "lajes da grelha, nas divisas das faixas da legenda, como o «Mostrar "
                                         "isocurvas» do TQS. O valor no nó é a média das barras de laje que chegam "
                                         "a ele (com o filtro de direção, só X ou só Y).",
                                         nome="acaoIsocurvasLajes")
        self.acao_isocurvas.toggled.connect(lambda _v: self._desenhar_diagramas())
        self.acao_somatorio = self._acao("Somatório", "somatorio_reacoes", "Somatório das reações dos apoios (Fx, Fy, "
                                         "Fz, Mx, My, Mz) na combinação ou no caso escolhido, como o TQS; a tabela "
                                         "lista a reação de cada apoio. Momentos em torno da origem do modelo.",
                                         nome="acaoSomatorioReacoes")
        self.acao_somatorio.toggled.connect(lambda _v: self._somatorio_mudou())
        self.acoes_camadas: dict[str, QAction] = {}
        for chave, (rotulo, ic, dica) in CAMADAS_MODELO.items():
            a = self._acao(rotulo, ic, dica, marcada=chave in CAMADAS_PADRAO)
            a.toggled.connect(lambda _v: self._camadas_mudaram())
            self.acoes_camadas[chave] = a
        self.acoes_nomes: dict[str, QAction] = {}
        for chave, rotulo in (("pilar", "Pilares"), ("viga", "Vigas"), ("laje", "Lajes"), ("estaca", "Estacas")):
            a = self._acao(rotulo, None, f"Escreve o nome dos {rotulo.lower()} sobre as barras.")
            a.toggled.connect(lambda _v: self._nomes_mudaram())
            self.acoes_nomes[chave] = a
        # SE.7c: o pórtico com a fundação (as estacas e as molas do solo)
        self.acao_so_fundacao = self._acao("Somente a fundação", "somente_fundacao", "Mostra só as fundações e as molas do solo.",
                                           nome="somenteFundacao")
        self.acao_so_fundacao.toggled.connect(lambda _v: self._so_fundacao_mudou())
        self.acao_reacoes_solo = self._acao("Reações do solo", "reacoes_solo", "Mostra a reação do solo em cada nó das estacas e das sapatas, na combinação ou "
                                            "no caso escolhido: horizontal em azul e vertical em verde, com o maior valor de cada uma. Com "
                                            "uma estaca ou sapata escolhida, a tabela lista as molas e as reações.", nome="reacoesSolo")
        self.acao_reacoes_solo.toggled.connect(self._reacoes_solo_mudou)
        self._molas: dict = {}                  # as molas dos nós das estacas (`ef.molas`) do modelo aberto
        self._pixels_molas = None
        # Vista
        self.acao_solido = self._acao("Modelo 3D", "vista3d", "Sobrepõe o modelo 3D da estrutura, transparente.",
                                      nome="modelo3DEsforcos")
        self.acao_solido.toggled.connect(lambda _v: self._solido_mudou())
        # até 95 %: a cena não aceita opacidade abaixo de `OPACIDADE_MINIMA` (0,05); o deslizante ia a 98 % e, de 96 a
        # 98 %, `definir_solido` recusava o valor e o Modelo 3D não mudava (relato do Eng. Rodrigo, 19/12/2026)
        self.transparencia = self._deslizante("Transparência", 5, TRANSPARENCIA_MODELO_MAXIMA,
                                              TRANSPARENCIA_MODELO_PADRAO, self._solido_mudou, " %")
        self.acao_fundo = self._acao("Fundo escuro", "tema", "Fundo preto, como no TQS; desmarcado: fundo claro.",
                                     marcada=True)
        self.acao_fundo.toggled.connect(lambda v: self.vista.definir_fundo_escuro(v))
        # Ferramentas
        # Medir (pedido de 27/11/2026 19h03): os modos da Vista3D (J.21) em botões; um de cada vez, desmarcar conclui
        self.acoes_medir = QActionGroup(self)
        self.acoes_medir.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
        for modo, (rotulo, ic, dica) in MODOS_MEDIR.items():
            a = self._acao(rotulo, ic, dica + " O ponto é capturado no modelo 3D (ligado ao medir). Shift: ponto "
                           "livre, sem ímã. Esc conclui.")
            a.setData(modo)
            self.acoes_medir.addAction(a)
        self.acoes_medir.triggered.connect(lambda _a: self._medir_mudou())
        self.acao_limpar_medidas = self._acao("Limpar", "limpar_medicoes", "Apaga as medidas da vista.",
                                              marcavel=False)
        self.acao_limpar_medidas.triggered.connect(lambda: self.vista.limpar_medicoes())
        # Flechas (pedido do Eng. Rodrigo, 28/11/2026): verificação das flechas de lajes e vigas na grelha do
        # pavimento, em planta ou perspectiva, com escala de cor, isolinhas e a deformada das lajes
        self.acao_flechas = self._acao("Flechas", "flechas_grelha", "Verifica as flechas de lajes e vigas na grelha "
                                       "do pavimento (combinação quase permanente, rigidez de Branson, fluência) e "
                                       "mostra o deslocamento em escala de cor, com isolinhas.", nome="flechasGrelha")
        self.acao_flechas.toggled.connect(self._flechas_mudou)
        self.acoes_vista_flechas = QActionGroup(self)
        for rotulo, chave, ic, dica in (("Planta", "topo", "planta", "Vista de cima, sem a deformada."),
                                        ("Perspectiva", "iso", "vista_iso",
                                         "Vista em perspectiva com a deformada ampliada.")):
            a = self._acao(rotulo, ic, dica, marcada=chave == "iso")
            a.setData(chave)
            a.triggered.connect(lambda _c=False: self._vista_flechas())
            self.acoes_vista_flechas.addAction(a)
        self.acoes_verificacao = QActionGroup(self)
        from estructo.analitico.flechas_grelha import VERIFICACOES
        for chave, (titulo, den, descricao) in VERIFICACOES.items():
            a = self._acao(f"{titulo.split()[0]} ℓ/{den}", None, f"{titulo} (Tabela 13.3, ℓ/{den}): {descricao}.",
                           marcada=chave == "visual")
            a.setData(chave)
            a.triggered.connect(lambda _c=False: self._verificacao_mudou())
            self.acoes_verificacao.addAction(a)
        # reta entre dois pontos (pedido de 28/11 17h08): distorção e flecha relativa à corda
        self.acao_reta = self._acao("Reta", "reta_flechas", "Clique dois pontos na planta: a reta mostra a "
                                    "distorção |Δw|/L e a flecha relativa à corda entre eles.", nome="retaFlechas")
        self.acao_reta.toggled.connect(self._reta_mudou)
        # carga × flecha (relay do #728, 28/11: «o painel linear × não linear»): a curva da grelha não linear num nó
        self.acao_carga_flecha = self._acao("Carga × flecha", "carga_flecha", "Curva carga × flecha da grelha não "
                                            "linear ao lado da linear, no ponto de maior flecha da laje escolhida "
                                            "(ou do pavimento), com o início da fissuração.", marcavel=False,
                                            nome="cargaFlecha")
        self.acao_carga_flecha.triggered.connect(lambda _c=False: self.mostrar_carga_flecha())
        self.janela_carga_flecha = None
        self._reta_pontos: list = []
        self.linha_flechas = None
        # alinhamentos de alvenaria (pedido de 28/11: «Habilite a opção de indicar os alinhamentos de alvenaria»): as
        # paredes lançadas como carga entram sozinhas; outras se indicam com dois cliques (D-724, item 5)
        self.acao_alvenarias = self._acao("Alvenarias", "alvenarias_flechas", "Mostra os alinhamentos de alvenaria (as "
                                          "paredes lançadas como carga e as indicadas) verificados na Tabela 13.3: "
                                          "flecha relativa ≤ ℓ/500 e 10 mm, rotação ≤ 0,0017 rad, no campo das "
                                          "alvenarias.", marcada=True, nome="alvenariasFlechas")
        self.acao_alvenarias.toggled.connect(lambda _v: self._alvenarias_mudou())
        self.acao_indicar_alvenaria = self._acao("Indicar parede", "indicar_alvenaria", "Clique o início e o fim de "
                                                 "uma parede na planta: o trecho é gravado no pavimento como "
                                                 "alinhamento de alvenaria e verificado.", nome="indicarAlvenaria")
        self.acao_indicar_alvenaria.toggled.connect(self._indicar_alvenaria_mudou)
        self.acao_limpar_alvenarias = self._acao("Limpar paredes", "limpar_alvenarias", "Apaga as paredes indicadas "
                                                 "neste pavimento (as lançadas como carga ficam); Ctrl+Z na janela "
                                                 "principal desfaz.", marcavel=False,
                                                 nome="limparAlvenarias")
        self.acao_limpar_alvenarias.triggered.connect(self.limpar_alvenarias)
        # quem executa os comandos de domínio (a janela principal liga o seu desfazer); None = aplica direto
        self.executor = None
        self.trechos_alvenaria: list = []
        self._parede_pontos: list = []
        # escalas de cores (pedido de 28/11 13h37: «Adicione outros estilos de visualização das curvas»)
        self.acoes_escala = QActionGroup(self)
        menu_escala = QMenu(self)
        for chave, (titulo, _paradas) in ve.ESCALAS.items():
            a = QAction(titulo, self)
            a.setCheckable(True)
            a.setChecked(chave == ve.ESCALA_PADRAO)
            a.setData(chave)
            self.acoes_escala.addAction(a)
            menu_escala.addAction(a)
        self.acoes_escala.triggered.connect(lambda _a: self._escala_mudou())
        self.acao_escala = self._acao("Cores: TQS", "escala_cores", "Escala de cores das flechas e das isolinhas: TQS "
                                      "(padrão), arco-íris, viridis, térmica, divergente (branco no zero) ou cinza.",
                                      marcavel=False, nome="escalaCoresFlechas")
        self.acao_escala.setMenu(menu_escala)
        # a mesma escala nos diagramas de esforços (o menu e a escolha são os mesmos)
        self.acao_escala_diagrama = self._acao("Cores: TQS", "escala_cores", "Escala de cores dos diagramas: TQS "
                                               "(padrão), arco-íris, viridis, térmica, divergente (branco no zero) ou "
                                               "cinza. A mesma das flechas e da fundação.", marcavel=False,
                                               nome="escalaCoresDiagrama")
        self.acao_escala_diagrama.setMenu(menu_escala)
        self.acao_isolinhas = self._acao("Isolinhas", "isolinhas", "Linhas de mesma flecha nas divisas das faixas da "
                                         "legenda.", marcada=True, nome="isolinhasFlechas")
        self.acao_isolinhas.toggled.connect(lambda _v: self._desenhar_diagramas())
        self.ampliacao_flechas = self._deslizante("Deformada", 0, 500, 100, self._desenhar_diagramas, " %")
        self.ampliacao_flechas.setObjectName("ampliacaoFlechas")
        self.ampliacao_flechas.setToolTip("Ampliação da deformada em perspectiva: 100 % = a maior flecha com 8 % do "
                                          "tamanho do pavimento; 0 % = plana.")
        self.transparencia_lajes = self._deslizante("Transparência", 0, 90, 0, self._desenhar_diagramas, " %")
        self.transparencia_lajes.setObjectName("transparenciaLajesFlechas")
        self.transparencia_lajes.setToolTip("Transparência das lajes: 0 % sólidas.")
        # Fundação (pedido de 28/11 13h50: «Quero ver agora os diagramas de tensão na base de sapatas»): a pressão no
        # solo de cada sapata, no pórtico do edifício
        self.acao_tensoes_solo = self._acao("Tensões no solo", "tensoes_solo", "Pressão na base de cada sapata (contato "
                                            "rígido, só compressão, como no cálculo das sapatas), na combinação "
                                            "escolhida ou na envoltória das características, contra a σadm.",
                                            nome="tensoesSolo")
        self.acao_tensoes_solo.toggled.connect(self._tensoes_solo_mudou)
        self.acao_relevo_solo = self._acao("Diagrama em pé", "deformada", "Desenha a pressão em pé, para baixo da base "
                                           "(como o diagrama de tensões do papel); desligado, plano no fundo da base.",
                                           marcada=True, nome="relevoSolo")
        self.acao_relevo_solo.toggled.connect(lambda _v: self._tensoes_solo_desenhar())
        self.acao_relevo_solo.setEnabled(False)
        self.combinacao_solo = QComboBox()
        self.combinacao_solo.setObjectName("combinacaoSolo")
        self.combinacao_solo.setMinimumWidth(200)
        self.combinacao_solo.setToolTip("Combinação das tensões no solo")
        self.combinacao_solo.setEnabled(False)
        self.combinacao_solo.currentIndexChanged.connect(lambda _i: self._tensoes_solo_desenhar())
        self.tensoes_solo = None                # (lista de `tensoes_base.TensaoSapata`, avisos)
        # pedidos de 28/11 (14h): «distorção angular em blocos com múltiplos pilares» e «bacia de recalques»
        self.acao_recalques = self._acao("Recalques", "recalques", "Bacia de recalques do edifício, com o efeito de uma fundação nas "
                                         "outras: o recalque de cada pilar, a diferença e a distorção angular entre vizinhos.", nome="recalques")
        self.acao_recalques.toggled.connect(self._recalques_mudou)
        self.recalques = None                   # `bacia_visualizador.Recalques`
        self._tabela_da_bacia: list[tuple[list[str], bool]] = []      # (textos, se atende) de cada linha, com a tabela nos recalques
        self.combinacao_bacia, self.molas_bacia = QComboBox(), QComboBox()
        for lista, nome, dica in ((self.combinacao_bacia, "combinacaoBacia", "Combinação de serviço dos recalques"),
                                  (self.molas_bacia, "molasBacia", "Molas do solo dos recalques")):
            lista.setObjectName(nome)
            lista.setMinimumWidth(200)
            lista.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
            lista.setToolTip(dica)
            lista.currentIndexChanged.connect(lambda _i: self._recalques_desenhar())
        # pedido de 28/11 14h48: «Permita diminuir a extensão dessa superfície»: a folga do terreno além das fundações
        self.folga_recalques = self._deslizante("Folga", 0, bv.MARGEM_MAX, 7, self._recalques_desenhar, " m")
        self.folga_recalques.setObjectName("folgaRecalques")
        self.folga_recalques.setToolTip("Quanto o mapa passa das fundações, em metros. Ao ligar «Recalques» vale a metade da maior dimensão da "
                                        "planta, com 5 m no mínimo.")
        for a in (self.acao_flechas, self.acao_isolinhas, self.acao_reta, self.acao_carga_flecha,
                  *self.acoes_vista_flechas.actions(),
                  *self.acoes_verificacao.actions(), *self._acoes_alvenaria(), self.acao_escala):
            a.setEnabled(False)
        self.acao_ocultar = self._acao("Ocultar", "ocultar", "Oculta o elemento escolhido na árvore ou na vista.",
                                       marcavel=False)
        self.acao_ocultar.triggered.connect(self.ocultar_selecionado)
        self.acao_mostrar = self._acao("Mostrar todos", "mostrar_tudo", "Volta a mostrar os elementos ocultos.",
                                       marcavel=False)
        self.acao_mostrar.triggered.connect(self.mostrar_todos)

    def _menu(self, texto: str, icone_nome: str | None, dica: str, secoes: list, nome: str = "",
              todos: list | None = None) -> QToolButton:
        """Botão com menu de chaves que fica aberto (`MenuFixo`); `secoes` = [(título ou "", [ações ou widgets])];
        `todos` (ações) ganha «Marcar todos» e «Desmarcar todos» no fim."""
        acao = self._acao(texto, icone_nome, dica, marcavel=False, nome=nome)
        m = MenuFixo(self)
        for i, (titulo, itens) in enumerate(secoes):
            if i:
                m.addSeparator()
            if titulo:                            # título da seção (o addSection do Qt não mostra o texto no tema)
                t = m.addAction(titulo)
                t.setEnabled(False)
                f = t.font()
                f.setBold(True)
                t.setFont(f)
            for x in itens:
                if isinstance(x, QAction):
                    if x.isCheckable():           # a marca de ligado aparece no lugar do ícone
                        x.setIconVisibleInMenu(False)
                    m.addAction(x)
                else:
                    wa = QWidgetAction(m)
                    wa.setDefaultWidget(x)
                    m.addAction(wa)
        if todos:
            m.addSeparator()
            for rot, valor in (("Marcar todos", True), ("Desmarcar todos", False)):
                a = m.addAction(rot)
                a.triggered.connect(lambda _c=False, v=valor, t=tuple(todos): [x.setChecked(v) for x in t])
        acao.setMenu(m)
        return self._botao_menu(acao)

    def _grupos(self) -> list[tuple[str, list]]:
        """Faixa enxuta (pedido do Eng. Rodrigo, 20/12/2026: «muitos botões»): de 61 botões em 13 grupos para os
        essenciais sempre à vista; filtros e camadas em menus que ficam abertos; Flechas e Fundação só no modelo em
        que valem; as opções de cada uma só aparecem com ela ligada."""
        elementos = [*self.acoes_tipos.values(), *self.acoes_direcoes.values()]
        camadas = [a for k, a in self.acoes_camadas.items() if k != "apoios"]
        vinculos = [self.acoes_camadas["apoios"], *self.acoes_apoios.values()]
        self.menu_elementos = self._menu("Elementos", "filtro_pilares", "Filtra os diagramas e as barras por tipo de "
                                         "elemento e pela direção da barra. O menu fica aberto para marcar vários.",
                                         [("Tipo", list(self.acoes_tipos.values())),
                                          ("Direção das barras", list(self.acoes_direcoes.values()))],
                                         nome="menuElementosEsforcos", todos=elementos)
        self.menu_modelo = self._menu("Modelo", "snap_no", "Camadas do modelo analítico: nós, trechos rígidos, eixos "
                                      "locais, cargas, diafragma, vínculos por tipo e nomes dos elementos.",
                                      [("Modelo", camadas), ("Vínculos", vinculos),
                                       ("Nomes", list(self.acoes_nomes.values()))],
                                      nome="menuModeloEsforcos", todos=[*camadas, *vinculos,
                                                                       *self.acoes_nomes.values()])
        self.menu_valores = self._menu("Valores", "texto", "Valores escritos nos diagramas e o tamanho do texto.",
                                       [("", list(self.acoes_valores.actions())),
                                        ("Texto", [self._coluna_deslizantes(self.texto)])],
                                       nome="menuValoresEsforcos")
        self.menu_cores = self._menu("Cores", "escala_cores", "Gradiente na escala de cores da legenda (desligado: "
                                     "positivo vermelho e negativo azul) e a escala de cores.",
                                     [("", [self.acao_gradiente]),
                                      ("Escala", list(self.acoes_escala.actions()))],
                                     nome="menuCoresEsforcos")
        self.menu_medir = self._menu("Medir", "distancia", "Medir no modelo 3D: ponto, distância, ângulo, inclinação.",
                                     [("", [*self.acoes_medir.actions(), self.acao_limpar_medidas])],
                                     nome="menuMedirEsforcos")
        self.menu_alvenarias = self._menu("Alvenarias", "alvenarias_flechas", "Alinhamentos de alvenaria verificados "
                                          "nas flechas: mostrar, indicar e limpar paredes.",
                                          [("", list(self._acoes_alvenaria()))], nome="menuAlvenariasFlechas")
        self.menu_verificacao = self._menu("Verificação", "flechas_grelha", "Limite da Tabela 13.3 das flechas.",
                                           [("", list(self.acoes_verificacao.actions()))],
                                           nome="menuVerificacaoFlechas")
        self.menu_mais = self._menu("Ajustes", "parametros_visualizacao", "Divisões das barras no diagrama.",
                                    [("Diagrama", [self._coluna_deslizantes(self.discretizacao)])],
                                    nome="menuAjustesEsforcos")
        return [
            ("Resultado", [self._botao(a, True) for a in self.acoes_resultado.actions()]),
            ("Exibir", [self.menu_elementos, self.menu_modelo, self._botao(self.acao_somatorio)]),
            ("Diagrama", [self.menu_valores, self.menu_cores, self.menu_mais,
                          self._coluna_deslizantes(self.zoom, self.transparencia_diagrama)]),
            ("Deslocamentos", [self._botao(self.acao_indeformada), self._botao(self.acao_isocurvas)]),
            ("Vista", [self._botao(self.acao_solido), self._botao(self.acao_fundo),
                       self._coluna_deslizantes(self.transparencia)]),
            ("Ferramentas", [self.menu_medir, self._botao(self.acao_ocultar), self._botao(self.acao_mostrar)]),
            ("Flechas", [self._botao(self.acao_flechas)]),
            ("Opções das flechas", [self.menu_verificacao]
             + [self._botao(a) for a in self.acoes_vista_flechas.actions()]
             + [self._botao(self.acao_isolinhas), self._botao(self.acao_reta), self._botao(self.acao_carga_flecha),
                self.menu_alvenarias, self._botao_menu(self.acao_escala)]
             + [self._coluna_deslizantes(self.ampliacao_flechas, self.transparencia_lajes)]),
            ("Interação com o solo", [self._botao(self.acao_so_fundacao), self._botao(self.acao_reacoes_solo)]),
            ("Fundação", [self._botao(self.acao_tensoes_solo), self._botao(self.acao_recalques)]),
            ("Opções da fundação", [self._botao(self.acao_relevo_solo), self.combinacao_solo, self._opcoes_da_bacia()]),
        ]

    def _opcoes_da_bacia(self) -> QWidget:
        self.opcoes_bacia = self._coluna_deslizantes(self.folga_recalques)
        for i, lista in enumerate((self.combinacao_bacia, self.molas_bacia)):
            self.opcoes_bacia.layout().insertWidget(i, lista)
        return self.opcoes_bacia

    def _atualizar_contexto(self) -> None:
        """Mostra só os grupos que valem agora: Deslocamentos no resultado D (isocurvas só na grelha); Flechas na
        grelha; Fundação no pórtico com fundação; as opções de cada uma só com ela ligada."""
        if not hasattr(self, "_widgets_grupos"):
            return
        grelha = bool(self._chave_da_grelha())
        d = self.resultado.currentData() == "D"
        fund = self.acao_tensoes_solo.isEnabled() or self.acao_recalques.isEnabled()
        mostrar = {"Deslocamentos": d or grelha,
                   "Flechas": self.acao_flechas.isEnabled(),
                   "Opções das flechas": self.acao_flechas.isChecked(),
                   "Interação com o solo": bool(self._molas),
                   "Fundação": fund,
                   "Opções da fundação": fund and (self.acao_tensoes_solo.isChecked()
                                                   or self.acao_recalques.isChecked())}
        for titulo, (w, sep) in self._widgets_grupos.items():
            v = mostrar.get(titulo, True)
            w.setVisible(v)
            if sep is not None:
                sep.setVisible(v)
        self.combinacao_solo.setVisible(not self.acao_recalques.isChecked())
        self.opcoes_bacia.setVisible(self.acao_recalques.isChecked())
        self.botoes["Indeformada"].setVisible(d)
        self.botoes["Isocurvas"].setVisible(grelha)
        for w in (self.piso_inicial, self.piso_final, *self._rotulos_piso):
            w.setVisible(not grelha)

        for a in (self.acoes_tipos["estaca"], self.acoes_nomes["estaca"]):
            a.setVisible(bool(self._molas))

    # --- a fundação no pórtico (SE.7c) --------------------------------------------------------------------------------
    def _chave_da_grelha(self) -> str:
        """A chave do modelo escolhido quando é uma grelha; vazia nos pórticos."""
        chave = self.modelo.currentData() or ""
        return "" if ef.e_da_fundacao(chave) or chave.startswith(ETAPA) else chave

    def _snap_da_vista(self):
        return ef.so_a_fundacao(self.dados[0]) if self._molas and self.acao_so_fundacao.isChecked() else self.dados[0]

    def _mostrar_analitico(self) -> None:
        self._caso_desenhado = self._caso_das_cargas()
        self.vista.mostrar(va.montar([self._snap_da_vista()], caso=self._caso_desenhado, eixos=False))

    def _cargas_em_dia(self) -> bool:
        """Revisão de 26/12/2026: as setas das cargas ficavam as do caso da abertura quando a lista ia para outro caso. O modelo só é
        remontado com a camada «Cargas» ligada e outro caso (False: estava em dia), para a troca de combinação continuar rápida."""
        if self.dados is None or "cargas" not in self.vista.opcoes.camadas or self._caso_desenhado == self._caso_das_cargas():
            return False
        self._mostrar_analitico()
        return True

    def _so_fundacao_mudou(self) -> None:
        if self.dados is None or not self._molas:
            return
        self._mostrar_analitico()
        self.redesenhar()
        self._enquadrar_barras()

    def _reacoes_solo_mudou(self, ligado: bool) -> None:
        if ligado and self._molas and self.combinacao.currentData()[0] == "env":        # a envoltória não tem uma reação só
            from estructo.fundacoes.blocos import cargas as cb
            c = next((c for c in self.dados[2] if c.finalidade == cb.CARACTERISTICA), None) or next(iter(self.dados[2]), None)
            alvo = ("comb", c.nome) if c else ("caso", self.dados[0].casos[0].id)
            self.combinacao.setCurrentIndex(next(i for i in range(self.combinacao.count()) if tuple(self.combinacao.itemData(i)) == alvo))
        self._desenhar_diagramas()
        self.escolher(self.selecionado)

    def _resultado_no_solo(self):
        """O resultado da combinação escolhida; None na envoltória."""
        from estructo.analitico import combinacoes as cm
        dados = self.combinacao.currentData()
        if not self._molas or not dados or dados[0] == "env":
            return None
        g = self.__dict__.get("_combinado")           # guardado: o cursor pede a cada movimento
        if g is None or g[0] is not self.dados or g[1] != dados:
            g = self._combinado = (self.dados, dados, cm.combinar(self.dados[1], self._combinacao()))
        return g[2]

    def _cursor_andou(self, interator, _evento) -> None:
        """Os coeficientes das molas do nó de estaca ou de sapata sob o cursor."""
        from PySide6.QtGui import QCursor
        from PySide6.QtWidgets import QToolTip
        no = self.mola_no_pixel(*interator.GetEventPosition()) if self._molas else None
        if no is None:
            QToolTip.hideText()
            return
        n, k = self._molas[no]
        r = self._resultado_no_solo()
        nome = self._nomes().get(n.origem[0].elemento_id, "")
        QToolTip.showText(QCursor.pos(), ef.texto_da_mola(nome, n, k, None if r is None else r.reacoes[no][:3]), self.vista)

    def mola_no_pixel(self, x: int, y: int) -> str | None:
        """O nó de estaca mais perto do pixel, até `ef.RAIO_CURSOR`, ou None."""
        ids = [i for i, (n, _k) in self._molas.items() if n.origem[0].elemento_id not in self.vista.opcoes.ocultos]
        if not ids:
            return None
        nos = [self._molas[i][0] for i in ids]
        p = self.vista.pixels_dos_pontos([(n.x, n.y, n.z) for n in nos])
        d = ((p[:, 0] - x) ** 2 + (p[:, 1] - y) ** 2) ** 0.5
        i = int(d.argmin())
        return ids[i] if d[i] <= ef.RAIO_CURSOR else None

    def _tabela_da_estaca(self, elemento_id: str) -> None:
        r = self._resultado_no_solo()
        cab = ef.cabecalho_da_estaca(ef.e_sapata(self._molas, elemento_id))
        self.tabela.setColumnCount(len(cab))
        self.tabela.setHorizontalHeaderLabels(cab)
        nome = self._nomes().get(elemento_id, elemento_id)
        if r is None:
            self.titulo_dados.setText(f"{nome}: escolha uma combinação ou um caso (a envoltória não tem uma reação só)")
        else:
            self.titulo_dados.setText(f"{nome} • molas e reações do solo • {self._combinacao().nome}")
        self._encher_tabela([] if r is None else ef.linhas_da_estaca(self._molas, elemento_id, r.reacoes, r.deslocamentos))

    def _encher_tabela(self, linhas: list[list[str]]) -> None:
        with self._tabela_em_lote():
            self.tabela.setRowCount(len(linhas))
            for i, linha in enumerate(linhas):
                for col, txt in enumerate(linha):
                    it = QTableWidgetItem(txt)
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.tabela.setItem(i, col, it)

    # --- dados ------------------------------------------------------------------------------------------------------
    def _nomes(self) -> dict[str, str]:
        from estructo.fundacoes.interacao import portico_com_fundacao as pf
        nomes = {**pf.nomes(self.edificio), **{p.id: p.nome for p in self.edificio.pilares}}
        for pav in self.edificio.pavimentos:
            nomes.update({v.id: v.nome for v in pav.vigas})
            nomes.update({x.id: x.nome for x in pav.lajes})
        nomes.update({b.id: b.nome for b in self.edificio.barras_metalicas})
        return nomes

    def _modelos(self) -> list[tuple[str, str]]:
        """[(rótulo, chave)] da lista «Modelo»: o pórtico, com a fundação (SE.7c), o das etapas de montagem e as grelhas."""
        e = self.edificio
        etapas = [(f"Pórtico na montagem ({x.nome})", ETAPA + x.id) for x in e.pre_moldado.etapas] if tem_etapas(e) else []
        modelos = va.modelos_do_edificio(e)
        return modelos[:1] + ef.itens(self.projeto, e) + etapas + modelos[1:]

    def conferir_modelos(self) -> None:
        """PRE.10d: depois de um comando, a lista «Modelo» acompanha o edifício (etapa nova, com outro nome, fora de ordem ou apagada). O que está na
        tela fica, sem calcular nada. PRE.10e: se o conteúdo que a análise lê mudou, o botão oferece o cálculo de novo; desfeita a mudança, ele some.
        O conteúdo só é conferido quando os comandos param por uma volta do relógio e, se ele é pesado, com esta janela em uso: quem modela na outra
        janela não espera."""
        from estructo_ui.janelas import em_segundo_plano
        if em_segundo_plano.em_curso:                  # o relógio anda no laço de espera do cálculo: a lista já está no modelo pedido
            return
        if self.projeto.revisao != self._revisao_da_lista and not self.modelo.view().isVisible():
            self._revisao_da_lista = self.projeto.revisao
            self._refazer_lista()
        if self._revisao_vista != self.projeto.revisao:
            self._revisao_vista = self.projeto.revisao
        elif self._revisao_conferida != self.projeto.revisao and (self._tempo_do_conteudo <= CONTEUDO_LEVE_S or self.isActiveWindow()):
            self._oferecer_calculo()

    def _conteudo(self, chave: str) -> str:
        """O que a análise desse modelo lê; sem conversão possível, cada revisão conta como outro modelo. As etapas de montagem só mudam os modelos delas,
        e a parede indicada nas flechas não entra na análise (D-724)."""
        from estructo.execucao_global import chave_do_portico
        inicio, edificio = time.perf_counter(), copy.copy(self.edificio)
        if any(p.alinhamentos_alvenaria for p in edificio.pavimentos):
            edificio.pavimentos = [copy.copy(p) for p in edificio.pavimentos]
            for p in edificio.pavimentos:
                p.alinhamentos_alvenaria = []
        if not chave.startswith(ETAPA):
            edificio.pre_moldado = copy.copy(edificio.pre_moldado)
            edificio.pre_moldado.regioes, edificio.pre_moldado.etapas = [], []
        conteudo = chave_do_portico(self.projeto, edificio) or f"revisão {self.projeto.revisao}"
        self._tempo_do_conteudo = time.perf_counter() - inicio
        return conteudo

    def _oferecer_calculo(self) -> None:
        """PRE.10e: o botão aparece quando os resultados na tela são de outro conteúdo do modelo."""
        self._revisao_vista = self._revisao_conferida = self.projeto.revisao
        chave = self._chave_aberta
        existe = any(c == chave for _r, c in self._modelos())
        o_que = "a etapa" if chave.startswith(ETAPA) else "a grelha" if chave and not ef.e_da_fundacao(chave) else "o pórtico"
        self.botao_recalcular.setText(f"O modelo mudou: recalcular {o_que}")
        self.botao_recalcular.setVisible(existe and self._conteudos.get(chave) != self._conteudo(chave))

    def _refazer_lista(self) -> None:
        modelos, chave = self._modelos(), self._chave_aberta
        existe = any(c == chave for _r, c in modelos)
        if not existe:                                 # o apagado segue na lista enquanto está na tela
            rotulo = self.modelo.itemText(self.modelo.findData(chave)).removesuffix(NAO_EXISTE)
            modelos.append((rotulo + NAO_EXISTE, chave))
            self.botao_recalcular.hide()
        if modelos != [(self.modelo.itemText(i), self.modelo.itemData(i)) for i in range(self.modelo.count())]:
            self.modelo.blockSignals(True)
            self.modelo.clear()
            for rotulo, c in modelos:
                self.modelo.addItem(rotulo, c)
            self.modelo.blockSignals(False)
        if self.modelo.currentData() != chave:         # a lista nunca diz um modelo e a tela mostra outro
            self.modelo.blockSignals(True)
            self.modelo.setCurrentIndex(self.modelo.findData(chave))
            self.modelo.blockSignals(False)

    def _calcular(self, chave: str):
        funcao = lambda: self._resolver(self.projeto, self.edificio, chave)     # noqa: E731
        if not self._segundo_plano:
            return funcao()
        from estructo_ui.janelas.em_segundo_plano import executar
        texto = "Resolvendo o pórtico com a fundação" if ef.e_da_fundacao(chave) else "Resolvendo o pórtico da etapa de montagem" if chave.startswith(ETAPA) else "Resolvendo o pórtico espacial" if not chave else "Resolvendo a grelha do pavimento"
        return executar(funcao, texto, self)

    def carregar(self) -> None:
        chave, revisao = self.modelo.currentData() or "", self.projeto.revisao
        conteudo = self._conteudo(chave)
        refazer = chave in self._cache and self._conteudos[chave] != conteudo      # o modelo muda com a janela aberta
        if chave not in self._cache or refazer:
            try:
                filtro = self._so_o_montado(chave) if chave.startswith(ETAPA) else None
                dados = self._calcular(chave)
            except Exception as erro:
                if self.dados is None:
                    raise
                # SE.7c: sem a fundação (falta a sondagem, por exemplo): a lista volta ao modelo que está na tela
                self.modelo.blockSignals(True)
                self.modelo.setCurrentIndex(max(0, self.modelo.findData(self._chave_aberta)))
                self.modelo.blockSignals(False)
                nome = "Pórtico com a fundação" if ef.e_da_fundacao(chave) else "Pórtico da etapa" if chave.startswith(ETAPA) else "Modelo"
                motivo = str(erro) if any(c == chave for _r, c in self._modelos()) else "não existe mais no edifício"
                self._titulo_do_erro = f"{nome} não calculado: {motivo or type(erro).__name__}"
                self.titulo_dados.setText(self._titulo_do_erro)
                return
            self._cache[chave], self._conteudos[chave], self._das_etapas[chave] = dados, conteudo, filtro
            self._avaliadores.pop(chave, None)
            self._flechas_cache.pop(chave, None)
            from estructo_ui import coleta_lixo
            coleta_lixo.congelar_resultados()     # VE.14: árvore sem ciclos; sai das coletas depois da completa
        if revisao != self._revisao_da_cena:           # PRE.10d: os esforços vão sobre as peças e os nomes de agora, também os que já estavam guardados
            self._revisao_da_cena = revisao
            self.vista.cena.carga_sob_demanda = True
            self.vista.carregar(self.edificio, None, modo="edificio", enquadrar=False)
            antigos, self.vista.nomes_elementos = self.vista.nomes_elementos, self._nomes()
            self._refazer_pisos()
            if self.selecionado in antigos and self.selecionado not in self.vista.nomes_elementos:      # apagado do modelo
                self.selecionado = ""
                self.tabela.setRowCount(0)
                self.titulo_dados.setText(SEM_ELEMENTO)
        if self._titulo_do_erro and self.titulo_dados.text() == self._titulo_do_erro:      # agora calculou
            self.titulo_dados.setText(SEM_ELEMENTO)
        self._titulo_do_erro = ""
        de_novo = self.dados is not None and self._chave_aberta == chave       # PRE.10d: a etapa recalculada fica na mesma combinação
        self.dados, self._chave_aberta = self._cache[chave], chave
        self._refazer_lista()                          # sem o modelo apagado que estava na tela
        self._revisao_vista = self._revisao_conferida = revisao
        self.botao_recalcular.hide()
        # IU.F7 (05/12/2026): um avaliador por modelo resolvido; os esforços dos casos nas estações ficam nele e a
        # troca de combinação ou de grandeza não refaz a conta (4 s → 0,3 s no edifício do Eng. Rodrigo)
        if chave not in self._avaliadores:
            self._avaliadores[chave] = (ve.avaliador(self.dados[0], self.dados[1]), set())
        self._avaliador, self._aquecidas = self._avaliadores[chave]
        snap, _res, combs, _av = self.dados
        da_fundacao, da_etapa, antes = ef.e_da_fundacao(chave), chave.startswith(ETAPA), self.combinacao.currentData()
        self._molas = ef.molas(snap) if da_fundacao else {}
        if not da_fundacao:
            for a in (self.acao_so_fundacao, self.acao_reacoes_solo):
                a.blockSignals(True)
                a.setChecked(False)
                a.blockSignals(False)
        self.combinacao.blockSignals(True)
        self.combinacao.clear()
        self._envoltorias = vg.envoltorias(combs)
        for i, e in enumerate(self._envoltorias):
            self.combinacao.addItem(e.nome, ("env", i))
        for c in combs:
            self.combinacao.addItem(f"{c.nome} ({c.finalidade})", ("comb", c.nome))
        for c in snap.casos:
            self.combinacao.addItem(f"Caso {c.id}", ("caso", c.id))
        # SE.7c: a mesma combinação ao comparar as molas mínimas com as máximas
        self.combinacao.setCurrentIndex(next((i for i in range(self.combinacao.count()) if self.combinacao.itemData(i) == antes), 0)
                                        if (da_fundacao or de_novo) and antes is not None else 0)
        self.combinacao.blockSignals(False)
        pav = va.chave_da_grelha(chave)[0] if self._chave_da_grelha() else None
        for c in (self.piso_inicial, self.piso_final):          # grelha: um pavimento só
            c.setEnabled(not pav)
        self.acao_flechas.setEnabled(bool(pav))                 # as flechas são da grelha do pavimento
        if not pav and self.acao_flechas.isChecked():
            self.acao_flechas.setChecked(False)
        self.flechas = None
        if not de_novo:                                         # a reta é do pavimento em que foi marcada
            self.linha_flechas, self._reta_pontos = None, []
        tem_sapatas = any(getattr(p, "sapatas", None) for p in self.edificio.pavimentos)
        sem = bool(pav) or da_fundacao or da_etapa            # os dois mapas são do pórtico do edifício, resolvido com a base dos critérios
        self.acao_tensoes_solo.setEnabled(not sem and tem_sapatas)     # as sapatas apoiam o pórtico do edifício
        if not self.acao_tensoes_solo.isEnabled() and self.acao_tensoes_solo.isChecked():
            self.acao_tensoes_solo.setChecked(False)
        tem_fundacao = modelo_conjunto.tem_fundacao_profunda(self.edificio) or fundacoes_rasas.tem(self.edificio)
        self.acao_recalques.setEnabled(not sem and tem_fundacao)
        if not self.acao_recalques.isEnabled() and self.acao_recalques.isChecked():
            self.acao_recalques.setChecked(False)
        # grelha («só o pavimento», 28/11/2026 10h31): o modelo 3D mostra só a ocorrência do pavimento na cota da grelha
        z_grelha = max((n.z for n in snap.nos), default=0.0) if pav else None
        self.vista.renderer.filtro_transparente = self._das_etapas[chave] if da_etapa else (
            None if pav is None else
            lambda p, pav=pav, z=z_grelha: p.pavimento_id == pav and abs(p.z1 - z) <= TOLERANCIA_COTA_GRELHA)
        self.vista.cena.definir_modo("isolado" if pav else "edificio", pav)
        self._solido_mudou()                      # o modo refaz a cena: o sólido volta ao que o menu diz
        self.vista.opcoes.ocultos = set()
        self._mostrar_analitico()
        self._arvore()
        self._atualizar_contexto()
        self.redesenhar()
        self.vista.vista_padrao("iso")            # grelha também em perspectiva: os diagramas ficam em pé, como no TQS
        # PV.1 (15/12/2026): com o sólido desligado e só o pavimento da grelha, a cena física pode não ter nada mostrado;
        # a câmera isométrica não se aplicava e a vista ficava na do VTK (de cima, diagramas deitados). Enquadra pela
        # caixa dos nós do modelo analítico, que sempre existe.
        if snap.nos:
            self.vista.cena.enquadrar(caixa=tuple(f(getattr(n, e) for n in snap.nos)
                                                  for f in (min, max) for e in ("x", "y", "z")))
        if pav and self.acao_flechas.isChecked():
            self._flechas_mudou(True)
            return
        self._enquadrar_barras()
        if refazer and self.acao_tensoes_solo.isChecked():      # PRE.10e: os mapas do solo também são os do modelo de agora
            self._refazer_mapa(self._tensoes_solo_mudou, self.combinacao_solo)
        elif refazer and self.acao_recalques.isChecked():
            self._refazer_mapa(self._recalques_mudou, self.combinacao_bacia, self.molas_bacia)

    def _refazer_pisos(self) -> None:
        """PRE.10e: «Piso inicial» e «Piso final» com os pisos e as cotas de agora (o pavimento-tipo, uma vez por repetição). Fica o piso escolhido;
        quem estava no extremo (o primeiro no inicial, o último no final) continua nele, e o que não existe mais dá lugar ao primeiro ou ao último."""
        instancias, antes = self.edificio.instancias(), self._pisos
        self._pisos = [(p.pavimento_id, p.indice) for p in instancias]
        ultimo = len(self._pisos) - 1
        for c, padrao, era in ((self.piso_inicial, 0, 0), (self.piso_final, ultimo, len(antes) - 1)):
            i, novo = c.currentIndex(), padrao
            if 0 <= i < len(antes) and i != era and antes[i] in self._pisos:
                novo = self._pisos.index(antes[i])
            c.blockSignals(True)
            c.clear()
            for p in instancias:
                c.addItem(p.nome, float(p.cota))
            c.setCurrentIndex(novo)
            c.blockSignals(False)

    def _refazer_mapa(self, mudou, *listas) -> None:
        """O mapa do solo do modelo de agora, nas mesmas escolhas."""
        antes, folga = [lista.currentData() for lista in listas], self.folga_recalques.value() if self.recalques is not None else None
        mudou(True)
        for lista, escolha in zip(listas, antes):
            i = lista.findData(escolha)
            if i >= 0:
                lista.setCurrentIndex(i)
        if self.recalques is not None and folga is not None:      # None: ligado agora, vale a calculada
            self.folga_recalques.setValue(folga)

    def _esforcos_em_dia(self, acao) -> bool:
        """PRE.10e: as flechas, as tensões e os recalques nunca se ligam sobre os esforços de outro conteúdo do modelo. Se eles estão velhos,
        recalcula, e o `carregar` já mostra o que `acao` pede (False: nada mais a fazer)."""
        if self._conteudos.get(self._chave_aberta) == self._conteudo(self._chave_aberta):
            return True
        antes = self.dados
        self.carregar()
        if self.dados is antes:                        # não calculou: a tela fica, com o aviso e o motivo
            motivo = self.titulo_dados.text()
            acao.setChecked(False)
            self.titulo_dados.setText(motivo)
        return False

    def _so_o_montado(self, chave: str):
        """PRE.10b2: o filtro do modelo 3D que deixa só as peças de pé na etapa."""
        from estructo.cena3d import peca_de
        from estructo.modelo import etapas_montagem as em
        from estructo_ui.janelas.etapas_montagem import peca_principal
        etapa = next((e for e in self.edificio.pre_moldado.etapas if ETAPA + e.id == chave), None)
        if etapa is None:
            raise ValueError("a etapa de montagem não existe mais no modelo.")
        de_pe = em.situacoes(self.projeto, self.edificio, etapa)
        return lambda p: peca_principal(peca_de(p)) in de_pe

    def _enquadrar_barras(self) -> None:
        """Enquadra pelas barras do modelo analítico e pelos diagramas (a grelha fica no meio da área gráfica, como
        no TQS; o enquadramento pelos elementos físicos deslocava a grelha para o canto)."""
        # VE.28: as camadas guardadas entre combinações têm os limites no ator «limites»
        caixas = [a.GetBounds() for lista in (*self.vista._atores_analiticos.values(),
                                              *(v for k, v in self._atores.items() if k not in self._na_placa.atores
                                                or k == "limites"))
                  for a in lista if hasattr(a, "GetBounds") and a.GetBounds() and a.GetBounds()[0] <= a.GetBounds()[1]]
        if not caixas:
            return
        b = [f(c[k] for c in caixas) for k, f in zip(range(6), (min, max) * 3)]
        ren = self.vista.renderer.ren
        ren.ResetCamera(*b)
        ren.GetActiveCamera().Zoom(1.0)
        ren.ResetCameraClippingRange()
        self.vista.desenhar_agora()

    def _caso_das_cargas(self):
        dados = self.combinacao.currentData()
        if dados and dados[0] == "caso":
            return dados[1]
        snap = self.dados[0] if self.dados else None
        return snap.casos[0].id if snap and snap.casos else None

    def _combinacao(self):
        tipo, nome = self.combinacao.currentData()
        if tipo == "env":
            return self._envoltorias[nome]
        if tipo == "comb":
            return next(c for c in self.dados[2] if c.nome == nome)
        return vg.combinacao_do_caso(nome)

    def _arvore(self) -> None:
        self.arvore.clear()
        snap = self.dados[0]
        com_barra = {o.elemento_id for b in snap.barras for o in b.origem if o.papel == "barra"}
        raiz = QTreeWidgetItem([self.edificio.nome])
        self.arvore.addTopLevelItem(raiz)
        pilares = [p for p in self.edificio.pilares if p.id in com_barra]
        if pilares:
            g = QTreeWidgetItem([f"Pilares ({len(pilares)})"])
            raiz.addChild(g)
            for p in sorted(pilares, key=lambda x: x.nome):
                it = QTreeWidgetItem([p.nome])
                it.setData(0, Qt.ItemDataRole.UserRole, p.id)
                g.addChild(it)
        soltas = [b for b in self.edificio.barras_metalicas if b.id in com_barra]
        for funcao in dict.fromkeys(b.funcao for b in soltas):            # MET.20c2
            suas = sorted((b for b in soltas if b.funcao == funcao), key=lambda b: (len(b.nome), b.nome))
            g = QTreeWidgetItem([f"{funcao} ({len(suas)})"])
            raiz.addChild(g)
            for b in suas:
                it = QTreeWidgetItem([b.nome])
                it.setData(0, Qt.ItemDataRole.UserRole, b.id)
                g.addChild(it)
        nomes = self._nomes() if self._molas else {}
        for pav in self.edificio.pavimentos if self._molas else ():
            for b in getattr(pav, "blocos", ()) or ():
                suas = dict.fromkeys(n.origem[0].elemento_id for n, _k in self._molas.values() if n.origem[0].elemento_id.startswith(f"{b.id}:"))
                if not suas:
                    continue
                g = QTreeWidgetItem([f"{b.nome} ({len(suas)} estaca{'s' if len(suas) > 1 else ''})"])
                raiz.addChild(g)
                for ident in suas:
                    it = QTreeWidgetItem([nomes[ident]])
                    it.setData(0, Qt.ItemDataRole.UserRole, ident)
                    g.addChild(it)
            das_molas = {n.origem[0].elemento_id for n, _k in self._molas.values()}
            for t in getattr(pav, "tubuloes", ()) or ():               # SE.6b2: um fuste só, sem grupo
                ident = ef.pf.elemento_da_estaca(t, 0)
                if ident in das_molas:
                    it = QTreeWidgetItem([nomes[ident]])
                    it.setData(0, Qt.ItemDataRole.UserRole, ident)
                    raiz.addChild(it)
            sapatas = [s for s in getattr(pav, "sapatas", ()) or () if s.id in das_molas]
            if sapatas:                                                # SE.3f
                g = QTreeWidgetItem([f"Sapatas ({len(sapatas)})"])
                raiz.addChild(g)
                for s in sorted(sapatas, key=lambda x: x.nome):
                    it = QTreeWidgetItem([s.nome])
                    it.setData(0, Qt.ItemDataRole.UserRole, s.id)
                    g.addChild(it)
        for pav in sorted(self.edificio.pavimentos, key=lambda p: -p.cota):
            vigas = [v for v in pav.vigas if v.id in com_barra]
            lajes = [x for x in pav.lajes if x.id in com_barra]
            if not (vigas or lajes):
                continue
            gp = QTreeWidgetItem([pav.nome])
            raiz.addChild(gp)
            for rotulo, lista in (("Vigas", vigas), ("Lajes", lajes)):
                if not lista:
                    continue
                g = QTreeWidgetItem([f"{rotulo} ({len(lista)})"])
                gp.addChild(g)
                for e in sorted(lista, key=lambda x: x.nome):
                    it = QTreeWidgetItem([e.nome])
                    it.setData(0, Qt.ItemDataRole.UserRole, e.id)
                    g.addChild(it)
        raiz.setExpanded(True)

    def _barras_visiveis(self) -> set[str] | None:
        if not self.piso_inicial.isEnabled():
            return None
        snap = self.dados[0]
        estacas = {b.id for b in snap.barras if b.tipo in ("estaca", "malha_do_bloco")} if self._molas else set()
        if estacas and self.acao_so_fundacao.isChecked():
            return estacas
        z0, z1 = self.piso_inicial.currentData(), self.piso_final.currentData()
        if self.edificio.barras_metalicas and max(z0, z1) >= self.edificio.instancias()[-1].cota - 1e-9:
            z1 = max(z1, z0, *(n.z for n in snap.nos))         # MET.20c2: a cobertura de aço passa do último piso
            z0 = min(self.piso_inicial.currentData(), self.piso_final.currentData())
        return ve.barras_entre_pavimentos(snap, z0, z1) | estacas

    def redesenhar(self) -> None:
        if self.dados is None or self.combinacao.currentData() is None:
            return
        snap, res, _c, _a = self.dados
        grandeza = self.resultado.currentData()
        barras = self._barras_visiveis()
        ocultos = self.vista.opcoes.ocultos
        ocultas = ({b.id for b in snap.barras for o in b.origem if o.elemento_id in ocultos} if ocultos else set())
        if ocultas:
            barras = (barras if barras is not None else {b.id for b in snap.barras}) - ocultas
        c, divisoes, tipos, direcoes = self._combinacao(), self.discretizacao.value(), tuple(self.tipos), self.direcoes
        familia = ("D" if grandeza == "D" else "F", divisoes)

        def fazer():
            cena = ve.cena(snap, res, c, grandeza, divisoes=divisoes, tipos=tipos, barras=barras, direcoes=direcoes,
                           avaliador=self._avaliador)
            if familia not in self._aquecidas:     # VE.27: nenhum caso fica para a troca
                self._avaliador.adiantar_casos(snap, divisoes, tipos, barras, direcoes, ve.GRANDEZAS[grandeza][1])
            return cena
        # IU.F7: a primeira vez de uma família (esforços ou deslocamentos, numa discretização) calcula todos os casos
        # em todas as estações (1 a 2 s no edifício do Eng. Rodrigo): em segundo plano, com a janela de andamento
        if self._segundo_plano and familia not in self._aquecidas:
            from estructo_ui.janelas.em_segundo_plano import executar
            self.cena = executar(fazer, "Calculando os diagramas nas estações", self, "Visualizador de esforços")
        else:
            self.cena = fazer()
        self._aquecidas.add(familia)
        self._cargas_em_dia()
        for a in self.acoes_resultado.actions():
            a.setChecked(a.data() == grandeza)
        self._desenhar_diagramas()
        if self.selecionado or self.acao_somatorio.isChecked():
            self.escolher(self.selecionado)

    def escala(self) -> float:
        if self.cena is None:
            return 1.0
        diag = self._diagonal_do_modelo()
        grelha = not self.piso_inicial.isEnabled()
        fracao = 0.10 if self.cena.grandeza == "D" else (0.08 if grelha else 0.04)
        return self.cena.escala_automatica(max(diag, 1.0), fracao) * self.zoom.value() / 100.0

    def _diagonal_do_modelo(self) -> float:
        snap = self.dados[0]
        g = self.__dict__.get("_diagonal")
        if g is None or g[0] is not snap:         # VE.12: a diagonal dos nós, uma vez por modelo (era a cada troca)
            xs = [(n.x, n.y, n.z) for n in snap.nos] or [(0.0, 0.0, 0.0)]
            g = self._diagonal = (snap, math.dist(tuple(min(p[k] for p in xs) for k in range(3)),
                                                  tuple(max(p[k] for p in xs) for k in range(3))))
        return g[1]

    def _desenhar_diagramas(self) -> None:
        ren = self.vista.renderer.ren
        # VE.23 (22/12/2026): os atores que saem só são soltos depois do quadro novo (`_soltar_descartados`): desfazer
        # os mapeadores, buffers e o posicionador de rótulos do VTK custava 2–3 ms da troca na 06-LAZER da OBRA-7
        # VE.28: as camadas guardadas para a combinação seguinte ficam na cena, na frente das outras; saem mais abaixo se
        # a cena nova não as usar
        guardadas = dict(self._na_placa.atores)   # e não pelo `_atores_sao_diagramas`: um erro no meio o deixa falso
        # VE.30: a indeformada não muda entre combinações: fica na cena (translúcida, não depende da ordem dos atores)
        # (guardada à parte, e não achada em `_atores`: um erro no meio do desenho os esvazia)
        antiga = self._indeformada
        # SE.10e: de uma combinação da bacia para a outra os rótulos ficam na cena, com outro texto
        bacia = self.recalques is not None and self.acao_recalques.isChecked()
        rotulos_da_bacia = self._atores.get("valores", []) if bacia and "bacia" in self._atores else []
        descartados = [a for k, lista in self._atores.items() if k not in guardadas for a in lista
                       if (antiga is None or a is not antiga[1]) and not (rotulos_da_bacia and k == "valores")]
        for a in descartados:
            ren.RemoveViewProp(a)

        def tirar_guardadas():
            for lista in guardadas.values():
                for a in lista:
                    ren.RemoveViewProp(a)
                    descartados.append(a)
            guardadas.clear()
            self._na_placa.esquecer()
            tirar_indeformada()

        def tirar_indeformada():
            self._indeformada = None
            if antiga is not None:
                ren.RemoveViewProp(antiga[1])
                descartados.append(antiga[1])
        self._atores = {}
        self._atores_sao_diagramas = False
        reacoes = self._resultado_no_solo() if self.acao_reacoes_solo.isChecked() else None
        self.vista.ver_molas_do_solo(reacoes is None)       # SE.7d: as setas das reações no lugar das molas
        if reacoes is not None:                 # SE.7c: no lugar dos diagramas, sobre as barras
            tirar_guardadas()
            for a in rotulos_da_bacia:
                ren.RemoveViewProp(a)
            self._atores = {"reacoes_solo": ef.atores_reacoes(self._molas, reacoes.reacoes, 0.04 * self._diagonal_do_modelo(),
                                                              self.texto.value(), self.vista.opcoes.ocultos, self.modo_valores)}
            for k in ("laje", "viga", "pilar", "estaca", "bloco"):
                for a in self.vista._atores_analiticos.get(k, []):
                    a.SetVisibility(True)
            for a in self._atores["reacoes_solo"]:
                ren.AddViewProp(a)
            self.vista.desenhar()
            return
        if bacia:
            tirar_guardadas()
            try:
                self._atores = bv.atores(self.recalques, self.escala_cores, self.acao_isolinhas.isChecked(), self.texto.value(),
                                         self.selecionado, self.acao_relevo_solo.isChecked(), self.modo_valores, rotulos_da_bacia)
            finally:                             # os que sobram; com erro no meio, todos
                for a in rotulos_da_bacia[len(self._atores.get("valores", [])):]:
                    ren.RemoveViewProp(a)
            self._esconder_barras()
            for lista in self._atores.values():
                for a in lista:
                    ren.AddViewProp(a)           # os rótulos que já estão nela não entram de novo
            self.vista.desenhar()
            return
        if self.tensoes_solo is not None and self.acao_tensoes_solo.isChecked():
            tirar_guardadas()
            self._atores = atores_tensoes_solo(self.tensoes_solo[0], self.combinacao_solo.currentData() or "",
                                               self.escala_cores, self.acao_isolinhas.isChecked(), self.texto.value(),
                                               self.selecionado, self.acao_relevo_solo.isChecked())
            for lista in self._atores.values():
                for a in lista:
                    ren.AddViewProp(a)
            self.vista.desenhar()
            return
        if self.flechas is not None and self.acao_flechas.isChecked():
            tirar_guardadas()
            self._atores = atores_flechas(self.flechas, self._ampliacao(), 1.0 - self.transparencia_lajes.value() / 100,
                                          self.acao_isolinhas.isChecked(), self.texto.value(), self.selecionado,
                                          self.linha_flechas,
                                          self.trechos_alvenaria if self.acao_alvenarias.isChecked() else None,
                                          self.escala_cores)
            # a malha das barras de laje e o eixo das vigas sem cor ficam por baixo da superfície deformada: somem
            for k in ("laje", "viga", "pilar"):
                for a in self.vista._atores_analiticos.get(k, []):
                    a.SetVisibility(False)
            for lista in self._atores.values():
                for a in lista:
                    ren.AddViewProp(a)
            self.vista.desenhar()
            return
        if self.cena is not None:
            # deslocamentos (TQS V26, captura 48): a deformada colorida; a indeformada em cinza fino, se pedida, no
            # lugar das barras analíticas coloridas, que confundiam com a deformada
            deformada = self.cena.grandeza == "D"
            self.acao_indeformada.setEnabled(deformada)
            for k in ("laje", "viga", "pilar", "estaca", "bloco"):
                for a in self.vista._atores_analiticos.get(k, []):
                    a.SetVisibility(not deformada)
            sel = self.cena.barras_do_elemento(self.selecionado)
            self._atores = atores_diagramas(self.cena, self.escala(), self.colorido, self.modo_valores,
                                            self.texto.value(), sel,
                                            opacidade=1.0 - self.transparencia_diagrama.value() / 100.0,
                                            escala_cor=self.escala_cores, na_placa=self._na_placa,
                                            dpi=ren.GetRenderWindow().GetDPI() if ren.GetRenderWindow() else None)
            if guardadas and guardadas.get("linha") is self._na_placa.atores.get("linha"):
                # as barras analíticas redesenhadas entram depois delas: voltam para o fim, a ordem de desenho de sempre
                props = ren.GetViewProps()
                suas = [a for lista in guardadas.values() for a in lista]
                n = props.GetNumberOfItems() - len(suas)
                if [props.GetItemAsObject(n + i) for i in range(len(suas))] != suas:
                    for a in suas:
                        ren.RemoveViewProp(a)
                    for a in suas:
                        ren.AddViewProp(a)
                if not self.vista.fechada:
                    self._na_placa.enviar(ren.GetRenderWindow())
            else:                                # outras barras, outra escala de cores ou deformada
                for lista in guardadas.values():
                    for a in lista:
                        ren.RemoveViewProp(a)
                        descartados.append(a)
                guardadas = {}
            if self.acao_isocurvas.isChecked() and not deformada:
                iso = atores_isocurvas(self.cena, escala_cor=self.escala_cores)
                if iso is not None:
                    self._atores["isocurvas"] = [iso]
            base = self.cena.vetores["base"] if self.cena.vetores is not None else None
            com = deformada and self.acao_indeformada.isChecked()
            if not (com and base is not None and antiga is not None and antiga[0] is base):
                tirar_indeformada()
                if com:
                    self._indeformada = (base, ator_indeformada(self.cena))
                    ren.AddViewProp(self._indeformada[1])
            if self._indeformada is not None:
                self._atores["indeformada"] = [self._indeformada[1]]
            if self.acao_somatorio.isChecked():
                self._atores["somatorio"] = [ator_somatorio(linhas_somatorio(self.somatorio()), self.texto.value())]
            for k, lista in self._atores.items():
                if k not in guardadas and k != "indeformada":
                    for a in lista:
                        ren.AddViewProp(a)
            self._atores_sao_diagramas = True
        else:
            tirar_guardadas()
        self.vista.desenhar()
        if descartados:
            self._descartados.append(descartados)
            if len(self._descartados) == 1:
                QTimer.singleShot(0, self._soltar_descartados)   # depois do quadro que `desenhar` pediu (fila do Qt)

    def _soltar_descartados(self) -> None:
        self._descartados.clear()

    _atores_sao_diagramas = False

    def _trocar_selecao(self) -> bool:
        """VE.2 (16/12/2026): o clique numa barra troca só o traço da seleção; os diagramas ficam (antes, refazia
        todos: 1,5 a 1,9 s na grelha do edifício-exemplo). Os atores voltam à cena na ordem de sempre
        (`ORDEM_ATORES`), e o desenho fica o mesmo do de refazer tudo. False quando a cena não é a dos diagramas
        (flechas, tensões no solo, recalques): aí quem chama refaz tudo."""
        if not self._atores_sao_diagramas or self.cena is None:
            return False
        ren = self.vista.renderer.ren
        sel = self.cena.barras_do_elemento(self.selecionado)
        novo = ator_selecao(self.cena, sel)
        for lista in self._atores.values():
            for a in lista:
                ren.RemoveViewProp(a)
        atores = {k: v for k, v in self._atores.items() if k != "selecao"}
        if novo is not None:
            atores["selecao"] = [novo]
        posicao = {k: i for i, k in enumerate(ORDEM_ATORES)}
        self._atores = dict(sorted(atores.items(), key=lambda kv: posicao.get(kv[0], len(posicao))))
        for lista in self._atores.values():
            for a in lista:
                ren.AddViewProp(a)
        self.vista.desenhar()
        return True

    def _transparencia_diagrama_mudou(self) -> None:
        """VE.2: o deslizante muda só a opacidade do cheio dos diagramas (antes refazia todos os atores)."""
        if not self._atores_sao_diagramas or "cheio" not in self._atores:
            self._desenhar_diagramas()
            return
        for a in self._atores["cheio"]:
            a.GetProperty().SetOpacity(1.0 - self.transparencia_diagrama.value() / 100.0)
        self.vista.desenhar()

    # --- somatório de reações (TQS V26, captura 12) -----------------------------------------------------------------
    def somatorio(self):
        """O somatório das reações na combinação escolhida; None na envoltória (não há uma única reação)."""
        if self.dados is None or self.combinacao.currentData() is None or self.combinacao.currentData()[0] == "env":
            return None
        from estructo.analitico import combinacoes as cm
        from estructo.analitico import somatorio_reacoes as sr
        snap, res = self.dados[0], self.dados[1]
        return sr.do_snapshot(snap, cm.combinar(res, self._combinacao()).reacoes)

    def _somatorio_mudou(self) -> None:
        self._desenhar_diagramas()
        self.escolher(self.selecionado)

    def _tabela_reacoes(self) -> None:
        from estructo.analitico import combinacoes as cm
        s = self.somatorio()
        cab = ["Apoio", "x (m)", "y (m)", "z (m)"] + [f"{n} ({apresentar_fisica(0.0, f)[1]})"
                                                     for n, _v, f in SOMATORIO_COMPONENTES]
        self.tabela.setColumnCount(len(cab))
        self.tabela.setHorizontalHeaderLabels(cab)
        if s is None:
            self.titulo_dados.setText("Somatório de reações: escolha uma combinação ou um caso (não na envoltória)")
            self.tabela.setRowCount(0)
            return
        snap, res = self.dados[0], self.dados[1]
        c = self._combinacao()
        reacoes = cm.combinar(res, c).reacoes
        nos = {n.id: n for n in snap.nos}
        nomes = self._nomes()

        def rotulo(no):
            """O apoio pelo nome do elemento que ele sustenta (P1), como na listagem do TQS; sem origem, o nó."""
            for o in no.origem:
                if o.elemento_id in nomes:
                    return nomes[o.elemento_id]
            return no.id
        linhas = []
        for no_id, r in sorted(reacoes.items(), key=lambda kv: (nos[kv[0]].z, nos[kv[0]].x, nos[kv[0]].y)
                               if kv[0] in nos else (0.0, 0.0, 0.0)):
            if no_id not in nos or not any(abs(v) > 0.0 for v in r[:6]):
                continue
            n = nos[no_id]
            linhas.append([rotulo(n), _fmt(n.x), _fmt(n.y), _fmt(n.z)]
                          + [_fmt(apresentar_fisica(r[i], f)[0]) for i, (_n, _v, f) in enumerate(SOMATORIO_COMPONENTES)])
        linhas.append(["Σ", "", "", ""] + [_fmt(apresentar_fisica(v, f)[0]) for _n, v, f in s.componentes()])
        self.titulo_dados.setText(f"Somatório de reações • {c.nome} • {s.apoios} apoio(s)")
        with self._tabela_em_lote():
            self.tabela.setRowCount(len(linhas))
            for i, linha in enumerate(linhas):
                for col, txt in enumerate(linha):
                    it = QTableWidgetItem(txt)
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.tabela.setItem(i, col, it)

    # --- controles --------------------------------------------------------------------------------------------------
    def _resultado_mudou(self) -> None:
        chave = self.resultado.currentData()
        for a in self.acoes_resultado.actions():
            if a.data() == chave and not a.isChecked():
                a.setChecked(True)
        self.redesenhar()

    def _direcoes_mudaram(self) -> None:
        d = {k for k, a in self.acoes_direcoes.items() if a.isChecked()}
        self.direcoes = None if len(d) == len(self.acoes_direcoes) else d
        self.vista.opcoes.direcoes = self.direcoes
        self.vista.redesenhar_analitico()
        self.redesenhar()

    def _medir_mudou(self) -> None:
        marcada = self.acoes_medir.checkedAction()
        modo = marcada.data() if marcada is not None else None
        if modo is not None and not self.acao_solido.isChecked():
            self.acao_solido.setChecked(True)       # a captura do ponto é nas faces e vértices do modelo 3D
        self.vista.definir_modo_medicao(modo)

    def _medicao_concluida(self) -> None:
        """Esc na vista conclui a medição: desmarca o botão."""
        for a in self.acoes_medir.actions():
            a.setChecked(False)
        self.vista.definir_modo_medicao(None)

    def _tipos_mudaram(self) -> None:
        self.tipos = {k for k, a in self.acoes_tipos.items() if a.isChecked()}
        self.redesenhar()

    def _gradiente_mudou(self, ligado: bool) -> None:
        self.colorido = bool(ligado)
        self._desenhar_diagramas()

    def _valores_mudaram(self, modo: str) -> None:
        self.modo_valores = modo
        self._desenhar_diagramas()

    def _camadas_mudaram(self) -> None:
        base = {"laje", "viga", "pilar", "estaca", "bloco"}
        self.vista.opcoes.camadas = base | {k for k, a in self.acoes_camadas.items() if a.isChecked()}
        t = {k for k, a in self.acoes_apoios.items() if a.isChecked()}
        if "outro" in t:
            t |= {"apoio_muro"}
        self.vista.opcoes.tipos_apoio = None if len(t) > len(self.acoes_apoios) else t
        for a in self.acoes_apoios.values():
            a.setEnabled(self.acoes_camadas["apoios"].isChecked())
        self._redesenhar_analitico()

    def _nomes_mudaram(self) -> None:
        self.vista.opcoes.nomes = {k for k, a in self.acoes_nomes.items() if a.isChecked()}
        self._redesenhar_analitico()

    def _esconder_barras(self) -> None:
        """Com os recalques ou as flechas, as barras passariam por cima do mapa e dos valores."""
        for k in ("laje", "viga", "pilar"):
            for a in self.vista._atores_analiticos.get(k, []):
                a.SetVisibility(False)

    def _redesenhar_analitico(self) -> None:
        if not self._cargas_em_dia():
            self.vista.redesenhar_analitico()
        if (self.acao_recalques.isChecked() and "bacia" in self._atores) or (self.flechas is not None and self.acao_flechas.isChecked()):      # voltaram à vista
            self._esconder_barras()
            self.vista.desenhar()

    def _solido_mudou(self) -> None:
        self.vista.mostrar_solido = self.acao_solido.isChecked()
        if self.vista.mostrar_solido:
            self.vista.pedir_solidos()
        modo = "transparente" if self.vista.mostrar_solido else "desligado"
        self.vista.cena.definir_solido(modo, 1.0 - self.transparencia.value() / 100.0)
        self.vista.desenhar()

    def ocultar_selecionado(self) -> None:
        if self.selecionado:
            self.vista.opcoes.ocultos.add(self.selecionado)
            self.selecionado = ""
            self._redesenhar_analitico()
            self.redesenhar()

    def mostrar_todos(self) -> None:
        self.vista.opcoes.ocultos = set()
        self._redesenhar_analitico()
        self.redesenhar()

    @contextmanager
    def _tabela_em_lote(self):
        """VE.6c (16/12/2026): preencher a tabela com a largura das colunas presa e sem pintar; no fim volta o «pelo
        conteúdo», que mede cada coluna uma vez (as mesmas larguras). Antes, cada célula refazia a largura da coluna e
        o leiaute da janela: 12–15 s no clique de uma viga longa (1760 células)."""
        cab = self.tabela.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.tabela.esquecer_colunas()
        self.tabela.setUpdatesEnabled(False)
        try:
            yield
        finally:
            cab.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            self.tabela.setUpdatesEnabled(True)

    # --- região 4: dados do elemento --------------------------------------------------------------------------------
    def escolher(self, elemento_id: str) -> None:
        mudou = elemento_id != self.selecionado
        self.selecionado = elemento_id
        if mudou and not self._trocar_selecao():
            if self.recalques is not None and self.acao_recalques.isChecked() and "bacia" in self._atores:
                bv.destacar(self._atores["valores"], elemento_id)
                self.vista.desenhar()
            else:
                self._desenhar_diagramas()
        if self.flechas is not None and self.acao_flechas.isChecked():
            self._tabela_flechas()
            return
        if self.tensoes_solo is not None and self.acao_tensoes_solo.isChecked():
            self._tabela_tensoes_solo()
            return
        if self.recalques is not None and self.acao_recalques.isChecked():
            if mudou:
                self._linha_do_pilar()
            else:
                self._tabela_recalques()
            return
        if self.acao_somatorio.isChecked() and self.dados is not None:
            self._tabela_reacoes()
            return
        if self.acao_reacoes_solo.isChecked() and any(n.origem[0].elemento_id == elemento_id for n, _k in self._molas.values()):
            self._tabela_da_estaca(elemento_id)
            return
        if not elemento_id or self.dados is None:
            self.titulo_dados.setText(SEM_ELEMENTO)
            self.tabela.setRowCount(0)
            return
        snap, res, _c, _a = self.dados
        barras = vg.barras_do_elemento(snap, elemento_id)
        nome = self._nomes().get(elemento_id, elemento_id)
        c = self._combinacao()
        self.titulo_dados.setText(f"{nome} • {c.nome} • {len(barras)} barra(s)")
        chaves = [k for k in ve.GRANDEZAS if k != "D"]
        cenas = {k: ve.cena(snap, res, c, k, divisoes=self.discretizacao.value(), barras=set(barras), tipos=("pilar", "viga", "laje", "estaca"),
                            avaliador=self._avaliador) for k in chaves}
        cab = ["Trecho", "s (m)"] + [f"{k} ({apresentar(0.0, k)[1]})" for k in chaves]
        self.tabela.setColumnCount(len(cab))
        self.tabela.setHorizontalHeaderLabels(cab)
        linhas, s0, n = [], 0.0, 0
        for bid in barras:
            d0 = cenas[chaves[0]].diagramas.get(bid)
            if d0 is None:
                continue
            n += 1
            for i, p in enumerate(d0.pontos):
                linhas.append([str(n), _fmt(s0 + p.t)] + [_fmt(apresentar(cenas[k].diagramas[bid].pontos[i].valor,
                                                                           k)[0]) for k in chaves])
            s0 += max(p.t for p in d0.pontos)
        with self._tabela_em_lote():
            self.tabela.setRowCount(len(linhas))
            for r, linha in enumerate(linhas):
                for col, txt in enumerate(linha):
                    it = QTableWidgetItem(txt)
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.tabela.setItem(r, col, it)

    # --- flechas ----------------------------------------------------------------------------------------------------
    def _calcular_flechas(self, pav_id: str):
        from estructo.analitico import flechas_guardadas as fgd
        def funcao():
            # VE.4 (16/12/2026): calculadas uma vez e guardadas enquanto o modelo não mudar (sessão e disco)
            return fgd.calcular(self.projeto, self.edificio, pav_id)
        if not self._segundo_plano:
            return funcao()
        from estructo_ui.janelas.em_segundo_plano import executar
        return executar(funcao, "Calculando as flechas da grelha (combinação quase permanente)", self)

    def _sair_do_mapa(self) -> None:
        """Os diagramas voltam, e o painel volta ao elemento escolhido (ou fica vazio): sem isto a tabela do mapa ficava sobre eles."""
        self.titulo_dados.setToolTip("")           # os avisos do mapa
        self.redesenhar()
        if not self.selecionado and not self.acao_somatorio.isChecked():      # senão o `redesenhar` já refez o painel
            self.escolher("")

    def _flechas_mudou(self, ligado: bool) -> None:
        for a in (self.acao_isolinhas, self.acao_reta, self.acao_carga_flecha, *self.acoes_vista_flechas.actions(),
                  *self.acoes_verificacao.actions(), *self._acoes_alvenaria(), self.acao_escala):
            a.setEnabled(bool(ligado))
        if not ligado:
            for a in (self.acao_reta, self.acao_indicar_alvenaria):
                if a.isChecked():
                    a.setChecked(False)
        if not ligado:
            self.flechas = None
            self.trechos_alvenaria = []
            self.vista.redesenhar_analitico()      # a malha das lajes e as vigas voltam
            self._sair_do_mapa()
            return
        chave = self._chave_da_grelha()
        pav = va.chave_da_grelha(chave)[0] if chave else None
        if not pav or not self._esforcos_em_dia(self.acao_flechas):
            return
        if self._flechas_cache.get(chave) is None:
            from estructo.analitico import flechas_guardadas as fgd
            guardadas = fgd.guardadas(self.projeto, self.edificio, pav)    # VE.4: sem a janela de andamento
            if guardadas is not None:
                self._flechas_cache[chave] = guardadas
        if self._flechas_cache.get(chave) is None:     # também a cancelada da outra vez
            try:
                self._flechas_cache[chave] = self._calcular_flechas(pav)
            except (ValueError, KeyError, RuntimeError) as erro:
                self.acao_flechas.setChecked(False)          # antes do motivo: desligar refaz o painel
                self.titulo_dados.setText(f"Flechas não calculadas: {erro}")
                return
        self.flechas = self._flechas_cache[chave]
        if self.flechas is None:                # cancelado
            self.acao_flechas.setChecked(False)
            return
        self.flechas.atual = self.acoes_verificacao.checkedAction().data()
        self._refazer_linha()
        self._verificar_alvenarias()
        self._vista_flechas()
        self._tabela_flechas()

    def no_da_carga_flecha(self) -> str | None:
        """O nó da curva: o de maior flecha da laje escolhida (o mais perto do ponto dela), ou None (o do pavimento)."""
        fl = self.flechas
        laje = next((f for f in fl.lajes if f.laje_id == self.selecionado), None) if fl is not None else None
        if laje is None:
            return None
        x, y = laje.ponto
        return min(fl.nos, key=lambda n: (fl.nos[n][0] - x) ** 2 + (fl.nos[n][1] - y) ** 2)

    def curva_carga_flecha(self):
        """A `CurvaCargaFlecha` (D-729) do processamento guardado pelas flechas, no nó de `no_da_carga_flecha`."""
        from estructo.analitico import curva_carga_flecha as ccf
        fl = self.flechas
        no = self.no_da_carga_flecha()

        def funcao():
            return ccf.curva_carga_flecha(fl.processamento, self.projeto, self.edificio, no_id=no)
        if not self._segundo_plano:
            return funcao()
        from estructo_ui.janelas.em_segundo_plano import executar
        return executar(funcao, "Calculando a curva carga × flecha (grelha não linear em etapas)", self)

    def mostrar_carga_flecha(self) -> None:
        from estructo_ui.janelas.curva_carga_flecha import JanelaCargaFlecha
        if self.flechas is None or self.flechas.processamento is None:
            return
        try:
            curva = self.curva_carga_flecha()
        except (ValueError, KeyError, RuntimeError) as erro:
            self.titulo_dados.setText(f"Curva carga × flecha não calculada: {erro}")
            return
        if curva is None:                       # cancelado
            return
        laje = next((f for f in self.flechas.lajes if f.laje_id == self.selecionado), None)
        self.janela_carga_flecha = JanelaCargaFlecha(curva, laje.nome if laje else "", self)
        self.janela_carga_flecha.show()

    # --- tensões no solo (sapatas) ------------------------------------------------------------------------------------
    def _tensoes_solo_mudou(self, ligado: bool) -> None:
        from estructo.fundacoes.sapatas import tensoes_base as tb
        self.combinacao_solo.setEnabled(bool(ligado))
        self.acao_relevo_solo.setEnabled(bool(ligado))
        for a in (self.acao_isolinhas, self.acao_escala):     # a cor e as isolinhas servem aos dois
            a.setEnabled(bool(ligado) or self.acao_flechas.isChecked())
        if not ligado:
            self.tensoes_solo = None
            self._sair_do_mapa()
            return
        if self.acao_flechas.isChecked():
            self.acao_flechas.setChecked(False)
            self.acao_isolinhas.setEnabled(True)
            self.acao_escala.setEnabled(True)
        if self.acao_recalques.isChecked():
            self.acao_recalques.setChecked(False)
            for a in (self.acao_isolinhas, self.acao_escala, self.acao_relevo_solo):
                a.setEnabled(True)
        if not self._esforcos_em_dia(self.acao_tensoes_solo):
            return
        try:
            funcao = (lambda: tb.tensoes_das_sapatas(self.projeto, self.edificio, self.dados))
            if self._segundo_plano:
                from estructo_ui.janelas.em_segundo_plano import executar
                self.tensoes_solo = executar(funcao, "Calculando as tensões na base das sapatas", self)
            else:
                self.tensoes_solo = funcao()
        except (ValueError, KeyError, RuntimeError) as erro:
            self.acao_tensoes_solo.setChecked(False)
            self.titulo_dados.setText(f"Tensões no solo não calculadas: {erro}")
            return
        if self.tensoes_solo is None:            # cancelado
            self.acao_tensoes_solo.setChecked(False)
            return
        nomes: list[str] = []
        for t in self.tensoes_solo[0]:
            nomes += [n for n in t.nomes() if n not in nomes]
        self.combinacao_solo.blockSignals(True)
        self.combinacao_solo.clear()
        natureza = {c.nome: c.natureza for t in self.tensoes_solo[0] for c in t.combinacoes}
        for n in nomes:
            self.combinacao_solo.addItem(n if n == tb.ENVOLTORIA else f"{n} ({natureza.get(n, '')})", n)
        self.combinacao_solo.blockSignals(False)
        self._tensoes_solo_desenhar()
        self.vista.vista_padrao("iso")
        self.enquadrar_sapatas()

    def _recalques_mudou(self, ligado: bool) -> None:
        for a in (self.acao_isolinhas, self.acao_escala, self.acao_relevo_solo):
            a.setEnabled(bool(ligado) or self.acao_flechas.isChecked() or self.acao_tensoes_solo.isChecked())
        if not ligado:
            self.recalques, self._tabela_da_bacia = None, []
            self._sair_do_mapa()
            return
        for a in (self.acao_flechas, self.acao_tensoes_solo):
            if a.isChecked():
                a.setChecked(False)
        for a in (self.acao_isolinhas, self.acao_escala, self.acao_relevo_solo):
            a.setEnabled(True)
        if not self._esforcos_em_dia(self.acao_recalques):
            return
        try:
            if self._segundo_plano:
                from estructo_ui.janelas.em_segundo_plano import executar
                self.recalques = executar(self._calcular_bacia, "Resolvendo o edifício com as fundações…", self, "Recalques", com_aviso=True, cancelavel=True)
            else:
                self.recalques = self._calcular_bacia()
        except (ValueError, KeyError, RuntimeError, ArithmeticError, Mecanismo, Bloqueado) as erro:      # é outro pórtico, com as fundações
            self.acao_recalques.setChecked(False)
            self.titulo_dados.setText(f"Recalques não calculados: {erro}")
            return
        if self.recalques is None:               # cancelado
            self.acao_recalques.setChecked(False)
            return
        for lista, itens in ((self.combinacao_bacia, bv.combinacoes(self.recalques.modelo)), (self.molas_bacia, bv.molas(self.recalques.modelo))):
            lista.blockSignals(True)
            lista.clear()
            for rotulo, chave in itens:
                lista.addItem(rotulo, chave)
            lista.setVisible(len(itens) > 1)
            lista.blockSignals(False)
        self.folga_recalques.blockSignals(True)
        self.folga_recalques.setValue(round(self.recalques.margem))
        self.folga_recalques.blockSignals(False)
        self.folga_recalques.rotulo.setText(f"Folga {self.folga_recalques.value()} m")
        self._desenhar_diagramas()
        self._tabela_recalques()
        self.vista.vista_padrao("iso")
        self.enquadrar_sapatas()

    def _calcular_bacia(self, aviso=None):
        """None: cancelado. O modelo pronto (do global, da janela da interação ou da vez anterior) serve enquanto o projeto não muda."""
        from estructo.execucao_global import Cancelado

        def checar():
            if aviso is not None and aviso.cancelar():
                raise Cancelado
        chave = modelo_conjunto.chave(self.projeto, self.edificio)
        pronto = modelo_conjunto.guardado(chave)
        if pronto is not None and not modelo_conjunto.serve(self.projeto, self.edificio, pronto):
            pronto = None
        try:
            r = bv.calcular(self.projeto, self.edificio, pronto, checar)
        except Cancelado:
            return None
        modelo_conjunto.guardar(chave, r.modelo)
        return r

    def _recalques_desenhar(self) -> None:
        """Outra combinação, outras molas ou outra folga."""
        if self.recalques is None or not self.acao_recalques.isChecked():
            return
        antes = self.recalques.bacia
        self.recalques.escolher(self.combinacao_bacia.currentData(), self.molas_bacia.currentData(), float(self.folga_recalques.value()))
        self._desenhar_diagramas()
        if self.recalques.bacia.pilares is not antes.pilares:          # a folga só muda o mapa
            self._tabela_recalques()

    def _tabela_recalques(self) -> None:
        self.titulo_dados.setText(bv.titulo(self.recalques))
        self.titulo_dados.setToolTip("\n".join(self.recalques.avisos))
        cab, linhas = bv.tabela(self.recalques)
        self._pilares_da_tabela = [pilar for pilar, _c, _ok in linhas]
        direita = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        esquerda = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        cores = {True: QBrush(), False: QBrush(QColor("#d32f2f"))}
        titulo = self.tabela.horizontalHeaderItem(0)
        if self.tabela.rowCount() != len(self._tabela_da_bacia) or titulo is None or titulo.text() != cab[0]:      # vinha de outra coisa; senão só muda o que mudou
            self._tabela_da_bacia = []
            self.tabela.clear()
            self.tabela.setColumnCount(len(cab))
            self.tabela.setHorizontalHeaderLabels(cab)
        antes = self._tabela_da_bacia
        with self._tabela_em_lote():
            self.tabela.setRowCount(len(linhas))
            for i, (_pilar, celulas, ok) in enumerate(linhas):
                velhas, atendia = antes[i] if i < len(antes) else (None, ok)
                for col, txt in enumerate(celulas):
                    if velhas is None:
                        it = QTableWidgetItem(txt)
                        it.setTextAlignment(direita if 2 <= col <= 4 else esquerda)
                        it.setForeground(cores[ok])
                        self.tabela.setItem(i, col, it)
                    elif velhas[col] != txt:
                        self.tabela.item(i, col).setText(txt)
                    if atendia != ok:
                        self.tabela.item(i, col).setForeground(cores[ok])
            self.tabela.medir_colunas([celulas for _p, celulas, _ok in linhas])
        self._tabela_da_bacia = [(celulas, ok) for _p, celulas, ok in linhas]
        self._linha_do_pilar()

    def _linha_do_pilar(self) -> None:
        """A linha do pilar escolhido na tabela dos recalques."""
        if self.selecionado and self.selecionado in self._pilares_da_tabela:
            self.tabela.selectRow(self._pilares_da_tabela.index(self.selecionado))
        elif self.tabela.selectedIndexes():
            self.tabela.clearSelection()

    def enquadrar_sapatas(self) -> None:
        """Enquadra pelas sapatas (o pórtico inteiro deixava as bases pequenas no meio da tela)."""
        caixas = [a.GetBounds() for k in ("solo", "contorno", "fundacoes", "distorcoes") for a in self._atores.get(k, [])]
        if not caixas:
            return
        b = [f(c[i] for c in caixas) for i, f in zip(range(6), (min, max) * 3)]
        ren = self.vista.renderer.ren
        ren.ResetCamera(*b)
        ren.ResetCameraClippingRange()
        self.vista.desenhar_agora()

    def _tensoes_solo_desenhar(self) -> None:
        if self.tensoes_solo is None or not self.acao_tensoes_solo.isChecked():
            return
        self._desenhar_diagramas()
        self._tabela_tensoes_solo()

    def _tabela_tensoes_solo(self) -> None:
        """As sapatas na tabela: σ máx, σ mín, área comprimida, σadm e a situação; o que passa em vermelho."""
        ts, avisos = self.tensoes_solo
        chave = self.combinacao_solo.currentData() or ""
        unidade = un.unidade_de_apresentacao("pressao")
        cab = ["Sapata", "B × L (m)", f"σ máx ({unidade})", f"σ mín ({unidade})", "Área comprimida", f"σadm ({unidade})",
               "Situação"]
        linhas = []
        nao = 0
        for t in ts:
            if not t._escolhidas(chave):
                linhas.append((t.sapata_id, [t.nome, f"{_fmt(t.B)} × {_fmt(t.L)}", "—", "—", "—", "—",
                                             "sem a combinação"], True))
                continue
            q, _p = t.maximo(chave)
            us = [su * t.B / 2 for su in (-1, 1) for _sv in (-1, 1)]
            vs = [sv * t.L / 2 for _su in (-1, 1) for sv in (-1, 1)]
            qmin = float(min(t.pressao(chave, us, vs)))
            ok = t.atende(chave)
            nao += ok is False
            fr = t.fracao_comprimida(chave)
            linhas.append((t.sapata_id, [t.nome, f"{_fmt(t.B)} × {_fmt(t.L)}", _fmt(un.em_apresentacao(q, "pressao")),
                                         _fmt(un.em_apresentacao(qmin, "pressao")),
                                         "—" if fr is None else f"{fr * 100:.0f} %",
                                         "—" if t.sigma_adm is None else _fmt(un.em_apresentacao(t.sigma_adm, "pressao")),
                                         {True: "atende", False: "NÃO ATENDE", None: "σadm não informada"
                                          if t.sigma_adm is None else "sem veredito (ELU)"}[ok]], ok is not False))
        self.titulo_dados.setText(f"Tensões no solo • {chave} • {len(ts)} sapatas"
                                  + (f" • {nao} não atende(m)" if nao else "")
                                  + (f" • {len(avisos)} aviso(s) (passe o mouse)" if avisos else ""))
        self.titulo_dados.setToolTip("\n".join(avisos))
        self.tabela.setColumnCount(len(cab))
        self.tabela.setHorizontalHeaderLabels(cab)
        with self._tabela_em_lote():
            self.tabela.setRowCount(len(linhas))
            for r, (eid, linha, ok) in enumerate(linhas):
                for col, txt in enumerate(linha):
                    it = QTableWidgetItem(txt)
                    it.setTextAlignment((Qt.AlignmentFlag.AlignLeft if col == 0 else Qt.AlignmentFlag.AlignRight)
                                        | Qt.AlignmentFlag.AlignVCenter)
                    if not ok:
                        it.setForeground(QColor("#d32f2f"))
                    self.tabela.setItem(r, col, it)

    # --- alinhamentos de alvenaria -----------------------------------------------------------------------------------
    def _acoes_alvenaria(self) -> tuple:
        return self.acao_alvenarias, self.acao_indicar_alvenaria, self.acao_limpar_alvenarias

    def _pavimento_atual(self):
        chave = self._chave_da_grelha()
        pav_id = va.chave_da_grelha(chave)[0] if chave else None
        return next((p for p in self.edificio.pavimentos if p.id == pav_id), None)

    def alinhamentos_alvenaria(self) -> list:
        """As paredes do pavimento: as lançadas como carga e as indicadas (gravadas no pavimento, D-724)."""
        from estructo.analitico import flechas_grelha as fg
        pav = self._pavimento_atual()
        return fg.alinhamentos_do_pavimento(pav) if pav is not None else []

    def _executar(self, diferenca) -> bool:
        """Comando de domínio (PLANEJAMENTO 10.1): pela janela principal, com desfazer; sem ela, aplica direto."""
        from estructo.modelo import comandos as cm
        if diferenca.vazia:
            return False
        if self.executor is not None:
            return bool(self.executor(diferenca))
        cm.aplicar(self.edificio, diferenca)
        return True

    def _verificar_alvenarias(self) -> None:
        from estructo.analitico import flechas_grelha as fg
        self.trechos_alvenaria = (fg.verificar_alinhamentos(self.flechas, self.alinhamentos_alvenaria())
                                  if self.flechas is not None else [])

    def _alvenarias_mudou(self) -> None:
        if self.flechas is None:
            return
        self._desenhar_diagramas()
        self._tabela_flechas()

    def _indicar_alvenaria_mudou(self, ligado: bool) -> None:
        self._parede_pontos = []
        if ligado:
            if self.acao_reta.isChecked():
                self.acao_reta.setChecked(False)
            if not self.acao_alvenarias.isChecked():
                self.acao_alvenarias.setChecked(True)
        self.vista.clique_livre = self._ponto_da_parede if ligado else (
            self._ponto_da_reta if self.acao_reta.isChecked() else None)

    def _ponto_da_parede(self, ponto) -> None:
        """Clique com «Indicar parede» ligado: o 1º ponto espera o 2º; o 2º cria a parede (o comando continua)."""
        self._parede_pontos = (self._parede_pontos + [tuple(ponto[:2])])[-2:]
        if len(self._parede_pontos) == 2:
            self.indicar_parede(*self._parede_pontos)
            self._parede_pontos = []

    def indicar_parede(self, a, b):
        """Grava a parede indicada no pavimento (`AlinhamentoAlvenaria`, comando «Criar», com desfazer)."""
        from estructo.modelo import comandos as cm
        from estructo.modelo.elementos import AlinhamentoAlvenaria
        pav = self._pavimento_atual()
        if pav is None or math.dist(a, b) <= 1e-6:
            return None
        usados = {x.nome for x in pav.alinhamentos_alvenaria}
        nome = next(f"Parede {k}" for k in range(1, len(usados) + 2) if f"Parede {k}" not in usados)
        obj = AlinhamentoAlvenaria(nome=nome, pontos=[tuple(map(float, a)), tuple(map(float, b))])
        if not self._executar(cm.criar(self.edificio, obj, pav.id)):
            return None
        self._atualizar_alvenarias()
        return obj

    def limpar_alvenarias(self) -> None:
        """Apaga as paredes indicadas do pavimento (as lançadas como carga ficam), num comando só."""
        from estructo.modelo import comandos as cm
        pav = self._pavimento_atual()
        if pav is not None and pav.alinhamentos_alvenaria:
            self._executar(cm.apagar(self.edificio, [x.id for x in pav.alinhamentos_alvenaria]))
        self._atualizar_alvenarias()

    def _atualizar_alvenarias(self) -> None:
        self._verificar_alvenarias()
        if self.flechas is not None:
            self._desenhar_diagramas()
            self._tabela_flechas()

    def _ampliacao(self) -> float:
        """Fator da deformada: em planta 0; em perspectiva a maior flecha vira 8 % do pavimento × o deslizante."""
        if self.flechas is None or self.acoes_vista_flechas.checkedAction().data() == "topo":
            return 0.0
        xs = [p[:2] for p in self.flechas.nos.values()] or [(0.0, 0.0)]
        diag = math.dist(tuple(min(p[k] for p in xs) for k in range(2)), tuple(max(p[k] for p in xs) for k in range(2)))
        wmax = max(abs(self.flechas.maximo), abs(self.flechas.minimo), 1e-9)
        return 0.08 * max(diag, 1.0) / wmax * self.ampliacao_flechas.value() / 100.0

    def _vista_flechas(self) -> None:
        self._desenhar_diagramas()
        self.vista.vista_padrao(self.acoes_vista_flechas.checkedAction().data())
        self._enquadrar_barras()

    def _verificacao_mudou(self) -> None:
        if self.flechas is None:
            return
        self.flechas.atual = self.acoes_verificacao.checkedAction().data()
        self._refazer_linha()
        self._desenhar_diagramas()
        self._tabela_flechas()

    def _reta_mudou(self, ligado: bool) -> None:
        self._reta_pontos = []
        if ligado and self.acao_indicar_alvenaria.isChecked():
            self.acao_indicar_alvenaria.setChecked(False)
        if not ligado:
            self.linha_flechas = None
            self._desenhar_diagramas()
        self.vista.clique_livre = self._ponto_da_reta if ligado else (
            self._ponto_da_parede if self.acao_indicar_alvenaria.isChecked() else None)

    def _ponto_da_reta(self, ponto) -> None:
        """Clique na vista com «Reta» ligada: o 1º ponto espera o 2º; o 2º desenha a reta com a distorção."""
        self._reta_pontos = (self._reta_pontos + [tuple(ponto[:2])])[-2:]
        if len(self._reta_pontos) == 2:
            self.definir_reta(*self._reta_pontos)
            self._reta_pontos = []

    def definir_reta(self, a, b) -> dict | None:
        from estructo.analitico import flechas_grelha as fg
        if self.flechas is None:
            return None
        self.linha_flechas = fg.linha_entre_pontos(self.flechas, a, b)
        self._desenhar_diagramas()
        r = self.linha_flechas
        dist = r["distorcao"]
        self.titulo_dados.setText(f"Reta: L = {_fmt(r['L'])} m • wa = {_fmt(r['wa'] * 100)} cm • wb = "
                                  f"{_fmt(r['wb'] * 100)} cm • distorção = "
                                  f"{('1/' + str(round(1 / dist))) if dist > 1e-9 else '0'} • flecha relativa = "
                                  f"{_fmt(r['flecha_relativa'] * 100)} cm a {_fmt(r['s_max'])} m")
        return r

    def _refazer_linha(self) -> None:
        if self.linha_flechas is not None:
            from estructo.analitico import flechas_grelha as fg
            self.linha_flechas = fg.linha_entre_pontos(self.flechas, self.linha_flechas["a"], self.linha_flechas["b"])

    def _tabela_flechas(self) -> None:
        """A verificação escolhida de todas as lajes e vigas do pavimento na tabela; o que não passa em vermelho."""
        fl = self.flechas
        ver = fl.verificacao
        nao = sum(not f.ok for f in fl.lajes) + sum(not v.ok for v in fl.vigas)
        self.titulo_dados.setText(f"{ver.titulo} (ℓ/{ver.lim_den}) • {ver.combinacao} • máx {_fmt(fl.maximo * 100)} cm"
                                  " • " + ("todas atendem" if not nao else f"{nao} não atende(m)")
                                  + (f" • paredes (ℓ/500, 10 mm): {sum(not t.ok for t in self.trechos_alvenaria)} de "
                                     f"{len(self.trechos_alvenaria)} não atende(m)"
                                     if self.acao_alvenarias.isChecked() and self.trechos_alvenaria else ""))
        cab = ["Elemento", "Vão", "ℓ (m)", "Flecha (cm)", "Limite (cm)", "Situação"]
        linhas = [(f.laje_id, [f.nome, "balanço" if f.balanco else "", _fmt(f.vao), _fmt(f.at * 100),
                               _fmt(f.lim * 100), "atende" if f.ok else "NÃO ATENDE"], f.ok) for f in fl.lajes]
        for v in fl.vigas:
            f = v.flecha
            linhas.append((v.viga_id, [v.nome, f"{v.vao}" + (" (balanço)" if f.balanco else ""), _fmt(f.vao),
                                       _fmt(v.at * 100), _fmt(v.lim * 100), "atende" if v.ok else "NÃO ATENDE"],
                           v.ok))
        if self.acao_alvenarias.isChecked():
            for t in self.trechos_alvenaria:
                al = t.alinhamento
                n = len(al.pontos) - 1
                sit = "atende" if t.ok else ("NÃO ATENDE" + ("" if t.ok_flecha else " (flecha)")
                                             + ("" if t.ok_distorcao else f" (θ 1/{round(1 / t.distorcao)})"))
                linhas.append((al.elemento_id, [f"{al.nome}" + (f" · {t.indice + 1}" if n > 1 else ""), "parede",
                                                _fmt(t.L), _fmt(t.flecha_relativa * 100), _fmt(t.lim * 100), sit],
                               t.ok))
        self.tabela.setColumnCount(len(cab))
        self.tabela.setHorizontalHeaderLabels(cab)
        with self._tabela_em_lote():
            self.tabela.setRowCount(len(linhas))
            for r, (eid, linha, ok) in enumerate(linhas):
                for col, txt in enumerate(linha):
                    it = QTableWidgetItem(txt)
                    it.setTextAlignment((Qt.AlignmentFlag.AlignLeft if col == 0 else Qt.AlignmentFlag.AlignRight)
                                        | Qt.AlignmentFlag.AlignVCenter)
                    if not ok:
                        it.setForeground(QColor("#d32f2f"))
                    if eid == self.selecionado:
                        f = it.font()
                        f.setBold(True)
                        it.setFont(f)
                    self.tabela.setItem(r, col, it)

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self.vista.fechar()
        self.fechada.emit(self)
        super().closeEvent(evento)
