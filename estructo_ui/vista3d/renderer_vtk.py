"""Renderer VTK da `Cena3D` (I.3, ADR-0005 aprovado em 09/11/2026). Sem Qt: o widget fica em `widget.py`.

Os prismas vão em lotes, um por pavimento e tipo de elemento (proposta do ensaio I.2: poucos atores, cada um com
uma malha). Uma diferença só marca os lotes afetados; `atualizar()` refaz esses lotes antes do próximo desenho.
Cada lote tem dois atores: o sólido e as arestas. O modo (pavimento isolado, vizinhos esmaecidos, edifício) vira
visibilidade e opacidade por lote; a seleção é um lote à parte com a mesma geometria, desenhado na frente; o corte é um plano em todos os
mappers. Acabamento das capturas da I.2: luz da câmera, MSAA e oclusão ambiente (SSAO).
"""
from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass, field

import numpy as np
import vtkmodules.vtkRenderingOpenGL2  # noqa: F401  (fábrica do OpenGL: antes de criar qualquer janela)

from estructo.cena3d import (ESMAECIDO, NORMAL, OCULTO, OPACIDADE_FANTASMA, OPACIDADE_TRANSPARENTE, CaixaCorte, Camera, Corte,
                             elemento_da_chave, na_chave, peca_de, planos_do_corte, valor_da_chave)
from estructo.estilo3d import (CORES_EXTRA, CORES_TIPO, OPACO, RAIO_X, SO_LIGACOES, TIPOS_DE_BARRA, TIPOS_DE_LIGACAO, TIPOS_FORA_DO_UNIFILAR, UNIFILAR, WIREFRAME,
                               EstiloVisualizacao, pintura)
from estructo.geometria.pecas_de_aco import TIPO_CHAPA
from estructo.geometria.solidos import COR_ACO
from estructo.geometria.secao_corte import base_do_plano, secoes_da_malha
from estructo_ui.vista3d import hachura
from estructo_ui.vista3d.malha import malha_de_prismas, malha_guardada, parede_curva

COR_FUNDO = (0.933, 0.933, 0.933)          # 27/11/2026: #EEEEEE, o fundo padrão do Trimble Connect
COR_FUNDO_ESCURO = (0.11, 0.13, 0.14)
# faces empurradas para trás (fator, unidades) em vez de linhas puxadas para a frente: a aresta que está na face
# visível ganha dela, e a que está atrás de uma laje fina não atravessa (pedido de 10/11/2026: sem arestas ocultas).
# 27/11/2026 (linhas fantasmas): o VTK aplica as unidades no shader como profundidade normalizada (1 unidade ≈ 1,6e-5),
# não como o glPolygonOffset; em perspectiva isso é d²/near: a 20 m do olho, as 4 unidades com que o VTK puxa toda
# linha para a frente (padrão estático) passavam de 0,4 m, e as arestas de baixo da capa, das nervuras e das cubetas
# atravessavam a laje. Agora a aresta fica na própria profundidade (o padrão estático é anulado no lote) e a face recua
# pela inclinação (1 pixel de profundidade, que evita a aresta tracejada em face rasante) mais uma fração de unidade.
# 28/11/2026 (capturas com o antisserrilhado da tela, MSAA 8): com 1 pixel inteiro a capa de uma laje distante (pixel
# do tamanho da capa de 5 cm) recuava atrás das paredes das nervuras e a face saía pontilhada; 0,75 pixel tira o
# pontilhado e a aresta continua inteira (0,5 já falha nas rasantes).
DESLOCAMENTO_FACES = (0.75, 0.1)
COR_PADRAO = (0.784, 0.769, 0.737)
COR_SELECAO = (0.184, 0.498, 0.847)
COR_ARESTA = (0.40, 0.40, 0.43)        # 10/11/2026: arestas suaves, cinza médio (antes quase pretas)
COR_ARESTA_ESMAECIDA = (0.55, 0.57, 0.60)
LARGURA_ARESTA = 1.0
# aparência do Trimble Connect, medida nas capturas do mesmo edifício (IFC v3, 28/11/2026), em fração da cor c do
# concreto (c = 195): face de frente para a câmera 199 (vistas frontal e esquerda); na axonométrica, face −y 206, face +x
# 165, topo de laje 140–150; na frontal, topo e fundo de laje 165 e 155. A oclusão de ambiente do Trimble quase não
# muda esses tons (ligada × desligada: ≤ 3 em 255), então é luz, presa à câmera e quase de frente; n no referencial
# da câmera (x direita, y cima, z para quem olha). O ajuste só com ambiente e difusa (0,77 e 0,28) deixava o topo da
# cobertura 26 a 30 mais escuro: ver o brilho rasante abaixo.
# 28/11/2026 (capturas lado a lado): a cubeta é fôrma recuperável, vazio depois da desforma; o Trimble mostra só as
# nervuras. O enchimento (EPS, cerâmica) é material e continua
TIPOS_FORA_DO_TRIMBLE = ("Cubeta",)
# 28/11/2026 (brilho da cobertura, «até convergir»): o Trimble clareia a face vista de raspão (topo do reservatório 210,
# topo da frontal 165, contra 144 no topo de laje a meia altura), reflexo do ambiente que cresce perto da tangente, como
# o de Fresnel. Modelo: v = c · (ambiente + difusa · max(0, n·L) + brilho · (1 − |n·v|)^potência), v o sentido do olho.
# Tons separados pela orientação da face (máscara das normais da nossa captura sobre a do Trimble, mesma câmera):
# frente 199, −y 163, +x 164, topo a meia altura 144 (n·v 0,31), topo e fundo na frontal 165 e 155 (n·v 0,14).
# Mínimos quadrados: resíduo ≤ 2 em 255; a potência 8 (entre 6 e 11) é a que melhor segue os topos andar a andar.
AMBIENTE_TRIMBLE = 0.529
PECA_SOLTA = "Peça do IFC"                                       # `metalica_soltas.TIPO`
AOS_POUCOS = {"Barra metálica", "Chapa metálica", "Parafusos", "Furos"}     # MT.2: são milhares; em lotes de até PECAS_POR_LOTE, o comando refaz só o da peça
PECAS_POR_LOTE = 100
LOTES_DE_UM_COMANDO = 16                # IU.F162: até quantos lotes à espera as malhas são a resposta de um comando
DIFUSA_TRIMBLE = 0.484
LUZ_TRIMBLE = (-0.056, 0.067, 0.996)
BRILHO_RASANTE_TRIMBLE = 0.751
POTENCIA_RASANTE_TRIMBLE = 8.0
# aresta do Trimble medida na mesma captura: mais larga e mais suave que 1 pixel (escuridão somada no perfil ≈ 120 contra
# 66 da de 1 pixel); 1,5 pixel com o antisserrilhado da tela chega a 91 sem engrossar o desenho
LARGURA_ARESTA_TRIMBLE = 1.5
FATOR_ARESTA_TRIMBLE = 0.50
COR_CONCRETO_TRIMBLE = (0.765, 0.765, 0.745)  # cinza do IFC (0,75/0,75/0,73) ajustado à captura (topo 144/145/140)
TINTA_SELECAO = (1.08, 1.04, 0.88)      # seleção do Trimble: a cor do elemento puxada para areia
LARGURA_ARESTA_SELECAO = 3.0
OPACIDADE_ESMAECIDA = 0.25
FATOR_ARESTA_DO_ACO = 0.62            # IU.EX2: na barra fina quase só se vê a aresta, então ela leva a cor da peça, mais escura
TIPO_DA_BARRA, OPACIDADE_ARESTA_NO_MAPA = "Barra metálica", 0.2      # MET.21c
OPACIDADE_ARESTA_FANTASMA = 0.30        # aresta do modo fantasma (fatia 2, 28/11/2026)
LARGURA_CONTORNO_CORTE = 2.0
# caixa de corte concluída no Trimble (tm-62, 28/11/2026): as 12 arestas da caixa num traço cinza fino (centro do traço
# 112/116/119 com antisserrilhado) e o contorno do que a caixa corta em verde-água (mediana 117/201/178)
COR_ARESTA_CAIXA_TRIMBLE = (0.36, 0.37, 0.39)
LARGURA_ARESTA_CAIXA_TRIMBLE = 1.25
COR_CONTORNO_CORTE_TRIMBLE = (0.459, 0.788, 0.698)
# o brilho em volta, em degradê (perfil de tm-62, um pixel cada, de fora para dentro: no fundo 237 → 225/251/250 →
# 189/245/232 → núcleo 110/202/175; no concreto 163 → 153/179/170 → 138/180/166). É um verde-menta SATURADO por cima,
# não um branco: clareia o fundo e só esverdeia o concreto. Duas camadas sob o núcleo, de dentro (5 px, 0,30) e de fora
# (8 px, 0,16), recuadas na profundidade para a seção cheia esconder a metade de dentro: o brilho sai só para fora da
# seção, como no Trimble (sem isso o pilar cortado ao comprido ficava todo verde; comparação na mesma escala, 28/11). A 1ª versão (faixa
# clara única de 6 px a 0,55) pintava listras brancas no concreto (Eng. Rodrigo, 28/11: «não ficou bom»)
COR_HALO_CORTE_TRIMBLE = (0.25, 1.0, 0.86)
OPACIDADE_HALO_CORTE_TRIMBLE = 0.16
LARGURA_HALO_CORTE_TRIMBLE = 8.0
COR_BRILHO_CORTE_TRIMBLE = (0.25, 1.0, 0.86)
OPACIDADE_BRILHO_CORTE_TRIMBLE = 0.30
LARGURA_BRILHO_CORTE_TRIMBLE = 5.0
# recuo das camadas do brilho na profundidade (unidades de offset do VTK, 1 un ≈ 1,6e-5 em NDC): atrás do núcleo e da
# seção cheia, que ficam por cima; à frente do resto da cena
RECUO_BRILHO_CORTE_TRIMBLE = 200.0
COR_PREVIA = (0.95, 0.55, 0.10)        # prévia fantasma do lançamento (J.2g): laranja translúcido
OPACIDADE_PREVIA = 0.35
LARGURA_CAIXA = 1.6                   # px: a caixa da ligação (MET.40)
COR_NO, COR_NO_ESCURO = (0.12, 0.15, 0.20), (0.88, 0.90, 0.92)                          # dos nós e apoios no unifilar
LARGURA_UNIFILAR, LARGURA_REALCE_UNIFILAR, PONTO_DO_NO = 3.0, 8.0, 6.0          # px (IU.EX3)
RAIO_ESCOLHA = 5                      # px: tolerância do clique (barra fina entre muitas)
# pré-seleção (Eng. Rodrigo, 27/11/2026: «ao aproximar o mouse de uma barra no 3D, gere o brilho de pré-seleção»): o
# elemento sob o cursor fica com a cor dele clareada em direção ao branco, contorno claro e mais grosso, na frente
CLAREAR_PRESELECAO = 0.55
COR_PRESELECAO = (1.0, 0.93, 0.55)
COR_ARESTA_PRESELECAO = (1.0, 1.0, 0.85)
LARGURA_ARESTA_PRESELECAO = 2.5
# seleção no estilo do Trimble Connect (G.2, thread «Visualizador 3D», 27/11/2026; cores amostradas das capturas do
# Trimble Connect do Eng. Rodrigo): face do elemento num tom de areia e o contorno da silhueta em amarelo-ouro,
# desenhado por cima de tudo (aparece através dos elementos da frente)
COR_SELECAO_FACE = (0.93, 0.83, 0.52)
COR_SELECAO_CONTORNO = (0.992, 0.796, 0.078)
# estilo «Detalhe BIM» (Eng. Rodrigo, 30/11/2026: «qualidade e nitidez da imagem (cores vivas), poder diferenciar
# elementos com transparência e sem transparência e a sombra com ângulo realista», nas imagens de BIM que ele mandou).
# Estilo à parte, ligado e desligado pela janela; o padrão (Trimble) não muda.
FUNDO_BIM = ((1.0, 1.0, 1.0), (0.89, 0.90, 0.92))     # (pé, topo): branco embaixo, cinza-claro frio em cima
LUZ_SOL_BIM = 0.80                                     # intensidade do sol (direcional, preso ao mundo)
LUZ_CABECA_BIM = 0.42                                  # preenchimento da câmera: o lado na sombra não fica preto
AMBIENTE_METAL_BIM, DIFUSA_METAL_BIM, BRILHO_METAL_BIM, POTENCIA_METAL_BIM = 0.28, 0.88, 0.45, 60.0
COR_ARESTA_CONCRETO_BIM = (0.30, 0.33, 0.37)           # contorno nítido do concreto translúcido
LARGURA_ARESTA_BIM = 1.2
LARGURA_SELECAO_CONTORNO = 3.0
# o contorno do Trimble é macio (perfil de tm-62 sobre o fundo: 237 → 255/241/234 → 253/242/162 → núcleo ~225/205/95,
# ~5 px no total) e com as quinas arredondadas: um brilho amarelo-claro mais largo por baixo e um ponto redondo em
# cada vértice (28/11/2026, «no Trimble fica mais bonito»)
COR_BRILHO_SELECAO = (1.0, 0.93, 0.55)
OPACIDADE_BRILHO_SELECAO = 0.45
LARGURA_BRILHO_SELECAO = 6.0


def fundo_trimble(ren) -> None:
    """Regra 14 (27/11/2026): o fundo cinza chapado do Trimble Connect (#EEEEEE, sem degradê) nas janelas 3D que não
    usam o `RendererVTK` (bloco isolado, análise da cortina no claro)."""
    ren.SetBackground(*COR_FUNDO)
    ren.SetBackground2(*COR_FUNDO)
    ren.GradientBackgroundOff()


def luz_trimble(ren) -> None:
    """A luz única do Trimble: presa à câmera, quase de frente (LUZ_TRIMBLE), no lugar da luz automática do VTK."""
    from vtkmodules.vtkRenderingCore import vtkLight
    ren.AutomaticLightCreationOff()
    ren.RemoveAllLights()
    luz = vtkLight()
    luz.SetLightTypeToCameraLight()
    luz.SetPosition(*LUZ_TRIMBLE)
    luz.SetFocalPoint(0.0, 0.0, 0.0)
    ren.AddLight(luz)


def material_concreto_trimble(propriedade, cor=COR_CONCRETO_TRIMBLE) -> None:
    """O concreto do Trimble numa vtkProperty: o cinza medido, ambiente forte e difusa fraca, fosco."""
    propriedade.SetColor(*cor)
    propriedade.SetAmbient(AMBIENTE_TRIMBLE)
    propriedade.SetDiffuse(DIFUSA_TRIMBLE)
    propriedade.SetSpecular(0.0)


@dataclass
class Lote:
    chave: tuple                             # (pavimento_id, tipo) e, nas peças de aço, o número do lote
    prismas: dict[str, object] = field(default_factory=dict)
    solido: object = None                    # vtkActor
    linhas: object = None                    # vtkActor
    sujo: bool = True
    elementos: list[str] = field(default_factory=list)   # elemento_id por índice de prisma (para a seleção, I.4)
    pecas: list[str] = field(default_factory=list)       # peça por índice de prisma (escolha por peça, 28/11/2026)
    halo: object = None                      # vtkActor: o brilho do contorno do corte no estilo Trimble (camada de fora)
    brilho: object = None                    # vtkActor: a camada de dentro do brilho, mais forte
    celulas: object = None                   # índice do prisma por triângulo (numpy), para a escolha por ID
    cor_aresta: tuple | None = None          # a das arestas montadas (estilo do Trimble: da cor do lote)
    cor: tuple | None = None                 # a das faces (as arestas do wireframe no fundo escuro)
    opacidades: tuple = (1.0, 1.0)           # (face, aresta) antes do estilo de exibição
    sem_faces: bool = False                  # wireframe
    linhas_coloridas: bool = False           # há cor por linha: a do wireframe e a de quando há faces
    localizador: object = None               # vtkStaticCellLocator das faces (`ponto_na_superficie` sem a folga)
    plano: object = None                     # o plano do corte, no lote da seção cortada
    longe: bool = False                      # os parafusos menores que um ponto da tela não se desenham (`_parafusos_de_longe`)


def _normais_por_vertice(poly):
    """As normais por vértice das barras (aço do realista e nervuras): ângulo de quina 60°, vértices divididos nas
    quinas, sem reorientar."""
    from vtkmodules.vtkFiltersCore import vtkPolyDataNormals
    nrm = vtkPolyDataNormals()
    nrm.SetInputData(poly)
    nrm.SetFeatureAngle(60.0)
    nrm.SplittingOn()
    nrm.ConsistencyOff()
    nrm.AutoOrientNormalsOff()
    nrm.ComputeCellNormalsOff()
    nrm.Update()
    return nrm


def _poly(pontos: np.ndarray, celulas: np.ndarray, tipo: str):
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    vp = vtkPoints()
    vp.SetDataTypeToDouble()
    vp.SetData(numpy_to_vtk(np.ascontiguousarray(pontos, dtype=np.float64), deep=True))
    k = celulas.shape[1] if len(celulas) else (3 if tipo == "polys" else 2)
    ca = vtkCellArray()
    ca.SetData(numpy_to_vtkIdTypeArray(np.arange(0, k * len(celulas) + 1, k, dtype=np.int64), deep=True),
               numpy_to_vtkIdTypeArray(np.ascontiguousarray(celulas, dtype=np.int64).ravel(), deep=True))
    poly = vtkPolyData()
    poly.SetPoints(vp)
    if tipo == "polys":
        poly.SetPolys(ca)
    else:
        poly.SetLines(ca)
    return poly


TIPO_DOS_PARAFUSOS, CABECA_DO_PARAFUSO = "Parafusos", 0.03          # m: a do parafuso de 3/4


def _trechos(linhas) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Das linhas de vértices: (pontos, pares de índices, de que linha é cada par)."""
    pontos, pares, donos, n = [], [], [], 0
    for k, linha in enumerate(linhas):
        pontos += linha
        pares += [(n + i, n + i + 1) for i in range(len(linha) - 1)]
        donos += [k] * (len(linha) - 1)
        n += len(linha)
    return np.array(pontos, float), np.array(pares, np.int64).reshape(-1, 2), np.array(donos, np.int64)


def cor_propria(p) -> tuple | None:
    """MET.22f: a das chapas e dos parafusos, na frente da cor do layer do elemento de que fazem parte."""
    return getattr(p, "cor_propria", None)


class RendererVTK:
    """Implementa o protocolo `Renderer` da `estructo.cena3d` sobre um `vtkRenderer`."""

    def __init__(self, render_window=None, ssao: bool = True) -> None:
        from vtkmodules.vtkRenderingCore import vtkLight, vtkRenderer
        from vtkmodules.vtkRenderingCore import vtkMapper
        # estático (vale para todos os mappers do processo): faces e linhas coincidentes resolvidas por
        # deslocamento de profundidade, que o destaque da seleção usa para ficar na frente
        vtkMapper.SetResolveCoincidentTopologyToPolygonOffset()
        self.ren = vtkRenderer()
        self.ren.SetBackground(*COR_FUNDO)
        self.escuro = False
        self.fundos_do_tema = (COR_FUNDO, COR_FUNDO_ESCURO)    # (claro, escuro) do fundo Automático
        self.ren.AutomaticLightCreationOff()
        luz = vtkLight()
        luz.SetLightTypeToCameraLight()
        luz.SetPosition(-0.4, 0.6, 1.0)
        luz.SetFocalPoint(0.0, 0.0, 0.0)
        self.ren.AddLight(luz)
        import weakref
        eu = weakref.ref(self)                    # sem ciclo renderer VTK ↔ objeto Python
        self.ren.AddObserver("StartEvent", lambda *_: eu() is not None and (eu()._corte_de_frente(), eu()._parafusos_de_longe()))
        if ssao:
            self.ren.UseSSAOOn()
            self.ren.SetSSAORadius(0.6)
            self.ren.SetSSAOBias(0.01)
            self.ren.SetSSAOKernelSize(32)
            self.ren.SSAOBlurOn()
        self.ssao = ssao
        self.janela = render_window
        if render_window is not None:
            render_window.AddRenderer(self.ren)
        self.lotes: dict[tuple[str, str], Lote] = {}
        self._malhas_pendentes: dict = {}         # MS.4: chave do lote -> (lote, prismas, futuro da malha)
        self.local: dict[str, tuple[str, str]] = {}      # prisma_id → chave do lote
        self._lotes_das_pecas: dict[str, tuple] = {}     # MT.2: o lote de cada peça de aço, também depois que ela sai
        self._lote_aberto: dict[tuple, int] = {}         # e, por pavimento e tipo, o que ainda recebe peças
        self.estados: dict[str, str] = {}
        self.selecao: frozenset[str] = frozenset()
        self.lote_selecao = Lote(("", "selecao"))
        self.lote_transparente = Lote(("", "transparente"))
        self.lote_previa = Lote(("", "previa"))
        self.lote_contexto = Lote(("", "contexto"))     # transparentes dos tipos sem escolha (concreto do 3D da armadura)
        self.lote_preselecao = Lote(("", "preselecao"))
        self.preselecao: str | None = None
        self.tipos_sem_escolha: frozenset[str] = frozenset()   # o clique e a pré-seleção atravessam esses tipos
        self.cores_vivas = False                 # metal colorido (por bitola): menos brilho branco, mais cor
        self.cor_conjunto: tuple | None = None   # MET.26: o conjunto de fábrica inteiro escolhido
        self.cor_selecao: tuple | None = None    # None = COR_SELECAO; a janela da armadura troca no fundo escuro
        self.escondidos: frozenset[str] = frozenset()
        # quem entra no lote transparente além do estado do pavimento (o visualizador de esforços restringe a grelha a
        # uma ocorrência do pavimento, 28/11/2026); None = todos
        self.filtro_transparente = None
        self.transparentes: frozenset[str] = frozenset()
        self.chapas_no_mapa = False             # AS.8c: no mapa por lote a chapa tem a cor da peça em que é soldada
        self.no_mapa = False                    # MET.21c: com o mapa ligado a aresta da barra de aço não cobre a cor dela
        self.apagados: frozenset[str] = frozenset()     # R.12: sem cor no mapa do aproveitamento (vulto fora do clique)
        self.cores: dict[str, tuple] = {}
        self.opacidades: dict[str, float] = {}
        self.cor_transparente: tuple | None = None     # K.5c: cor única dos transparentes (volumetria do pórtico)
        # 28/11/2026 (visualizador de esforços): arestas da volumetria transparente numa cor e opacidade próprias
        self.cor_aresta_transparente: tuple | None = None
        self.opacidade_aresta_transparente: float = 1.0
        self.fantasma = False                    # fatia 2 (28/11/2026): escondidos desenhados quase invisíveis
        self.opacidade_modelos = 1.0             # fatia 2: fator de opacidade de todos os elementos
        self.estilo = EstiloVisualizacao()
        self.exibicao = OPACO                    # estilo de exibição da vista (`estilo3d.EXIBICOES`)
        # IU.EX3, o estilo unifilar: `solido` do lote são as linhas das peças (é nelas que se clica), `linhas`, os nós e os apoios
        self.lote_unifilar = Lote(("", "unifilar"))
        self.ler_unifilar = None                 # quem tem o modelo diz quais são (`Cena3D.unifilar`)
        self._unifilar = None                    # `aplicacoes.unifilar.Unifilar`; None: o modelo mudou
        self._sem_ligacoes, self._chapas_a_vista = False, frozenset()
        self._em_linha: frozenset[str] = frozenset()     # elementos trocados pela linha
        self._unifilar_sujo = False
        self.lotes_corte: list[Lote] = []        # I.6c: seção cortada, um lote por plano do corte
        self._corte_sujo = False
        self._textura = None
        self._arestas_caixa = None               # ator das 12 arestas da caixa de corte (estilo Trimble)
        self._transparente_sujo = False
        self.corte: Corte | None = None
        self._planos: list = []
        self._selecao_suja = False
        self._seletor = None
        self.realista = False                    # frente «Detalhe de armadura em 3D»: aço com brilho e luz de estúdio
        # regra do Eng. Rodrigo (27/11/2026): o estilo do Trimble Connect é o padrão de TODA vista 3D
        self.aparencia_trimble = False           # material e arestas medidos no Trimble Connect (ligada no fim)
        self.selecao_contorno = True             # G.2: seleção como no Trimble Connect (face areia, silhueta ouro)
        self.ren_sobre = None                    # G.2: camada por cima da cena (silhueta da seleção)
        self._contorno_selecao = None
        self._brilho_selecao = None
        self._caixas = None                      # MET.40: ator das caixas das ligações escolhidas
        self.detalhe_bim = False                 # estilo «Detalhe BIM» (30/11/2026): cores vivas e sombra no chão
        self.fundo_bim = ((1.0, 1.0, 1.0), None)  # 01/12/2026: branco liso por padrão; o painel Detalhe BIM troca
        self._atores_sombra: list = []
        # nervuras realistas das barras (thread «ARMADURA REALISTA NO 3D», 10/12/2026): camada só de exibição, só nos
        # trechos perto da câmera (estructo.colisao.nervuras); None = vista sem barras
        self.nervuras = None
        self.lote_nervuras = Lote(("nervuras", "Ferro"))
        self._nervuras_mostradas: tuple = ()
        self._nervuras_sujas = False
        self.nervuras_pendentes = False          # faltou fazer malha no prazo: a vista pede outro quadro
        self.definir_aparencia_trimble(True)

    # --- aparência do Trimble Connect (thread «Visualizador 3D», 27/11/2026) ---------------------------------------
    def _material_trimble(self, pr) -> None:
        """Ambiente forte e difusa fraca da luz presa à câmera (AMBIENTE_TRIMBLE, DIFUSA_TRIMBLE, LUZ_TRIMBLE), fosco."""
        pr.SetAmbient(AMBIENTE_TRIMBLE)
        pr.SetDiffuse(DIFUSA_TRIMBLE)
        pr.SetSpecular(0.0)

    @staticmethod
    def _brilho_rasante(ator) -> None:
        """Soma c · BRILHO_RASANTE_TRIMBLE · (1 − |n·v|)^POTENCIA_RASANTE_TRIMBLE no shader de fragmentos, depois da
        luz do VTK. c vem da cor ambiente (ambiente · cor, já com a cor por elemento); v é o sentido do olho: (0, 0, 1)
        na projeção paralela, o do ponto até o olho em perspectiva (por isso a face grande clareia aos poucos em
        direção à borda vista de raspão, o sombreamento sutil do Trimble)."""
        sp = ator.GetShaderProperty()
        sp.ClearAllFragmentShaderReplacements()
        sp.AddFragmentShaderReplacement("//VTK::Light::Impl", True, f"""//VTK::Light::Impl
  {{
    vec3 nRasante = normalize(normalVCVSOutput);
    vec3 vRasante = cameraParallel == 1 ? vec3(0.0, 0.0, 1.0) : -normalize(vertexVC.xyz);
    float gRasante = 1.0 - abs(dot(nRasante, vRasante));
    gl_FragData[0].rgb += {BRILHO_RASANTE_TRIMBLE:.6f} * pow(gRasante, {POTENCIA_RASANTE_TRIMBLE:.6f})
      * ambientColor / {AMBIENTE_TRIMBLE:.6f};
  }}
""", False)

    def definir_aparencia_trimble(self, ligada: bool = True) -> None:
        """Material, luz e arestas medidos no Trimble Connect. Sem a oclusão de ambiente (SSAO) do VTK: no Trimble ela
        muda os tons em 3 a 5 de 255, e a do VTK desenha as faces sem o deslocamento de profundidade, o que quebrava as
        arestas (28/11/2026, capturas com antisserrilhado); volta com a aparência desligada, se o renderer a tinha."""
        from vtkmodules.vtkRenderingCore import vtkLight
        self.aparencia_trimble = ligada
        self._corte_sujo = True                     # arestas da caixa e contorno do corte mudam com o estilo
        if self.ssao:
            if ligada:
                self.ren.UseSSAOOff()
            else:
                self.ren.UseSSAOOn()
        self.ren.RemoveAllLights()
        luz = vtkLight()
        if ligada:
            luz.SetLightTypeToCameraLight()  # presa à câmera, quase de frente (LUZ_TRIMBLE)
            luz.SetPosition(*LUZ_TRIMBLE)
            luz.SetFocalPoint(0.0, 0.0, 0.0)
        else:
            luz.SetLightTypeToHeadlight()
        self.ren.AddLight(luz)
        for lote in self.lotes.values():
            lote.sujo = True
        self._selecao_suja = True

    # --- visualização realista (pedido do Eng. Rodrigo, 23/11/2026: «iluminação realista e preciso») ---------------
    TIPOS_METAL = ("Ferro", "ancoragem")

    def definir_realista(self, ligado: bool = True) -> None:
        """Luz de estúdio (vtkLightKit: principal, preenchimento, contraluz e a da cabeça, presas à câmera) no lugar da
        luz única da câmera, sombreamento suave com normais por vértice e brilho especular nas barras (aço), e
        o concreto continua com faces planas, fosco (com a aparência do Trimble, o material medido nele). Sem o FXAA
        (28/11/2026, regra 14): com o concreto translúcido, o desenho fora da tela saía com o fundo preto e sem o
        concreto; o MSAA da janela já suaviza as bordas."""
        from vtkmodules.vtkRenderingCore import vtkLight, vtkLightKit
        self.realista = ligado
        self.ren.RemoveAllLights()
        if ligado:
            kit = vtkLightKit()
            kit.SetKeyLightIntensity(0.85)
            kit.SetKeyToFillRatio(2.5)
            kit.SetKeyToHeadRatio(3.0)
            kit.SetKeyToBackRatio(3.5)
            kit.SetKeyLightElevation(50.0)
            kit.SetKeyLightAzimuth(25.0)
            kit.AddLightsToRenderer(self.ren)
            self.ren.UseFXAAOff()
        else:
            luz = vtkLight()
            luz.SetLightTypeToCameraLight()
            luz.SetPosition(-0.4, 0.6, 1.0)
            luz.SetFocalPoint(0.0, 0.0, 0.0)
            self.ren.AddLight(luz)
            self.ren.UseFXAAOff()
        for lote in self.lotes.values():
            lote.sujo = True

    def definir_detalhe_bim(self, ligado: bool, sol=None) -> None:
        """Estilo «Detalhe BIM»: fundo branco com o topo cinza-claro, sol direcional preso ao mundo (o mesmo da sombra
        no chão) com preenchimento da câmera, aço em cor viva e o concreto com contorno nítido. Desligado, volta à luz
        de estúdio da vista realista (ou à luz única) e ao fundo do estilo: nada do estilo atual muda."""
        from vtkmodules.vtkRenderingCore import vtkLight
        self.detalhe_bim = ligado
        if not ligado:
            self.definir_sombra(())
            self.definir_realista(self.realista)
            if self.aparencia_trimble and not self.realista:       # a luz dela, e não a única da vista comum
                self.definir_aparencia_trimble(True)
            for lote in self._todos_os_lotes():
                lote.sujo = True
            self._transparente_sujo = True
            self._aplicar_fundo()
            return
        from estructo.geometria.sombra import direcao_sol
        s = direcao_sol() if sol is None else np.asarray(sol, dtype=np.float64)
        self.ren.RemoveAllLights()
        luz = vtkLight()
        luz.SetLightTypeToSceneLight()
        luz.SetPositional(False)
        luz.SetPosition(*(float(c) for c in s))
        luz.SetFocalPoint(0.0, 0.0, 0.0)
        luz.SetIntensity(LUZ_SOL_BIM)
        self.ren.AddLight(luz)
        cabeca = vtkLight()
        cabeca.SetLightTypeToHeadlight()
        cabeca.SetIntensity(LUZ_CABECA_BIM)
        self.ren.AddLight(cabeca)
        self.ren.UseFXAAOff()
        self._aplicar_fundo()
        for lote in self._todos_os_lotes():
            lote.sujo = True
        self._transparente_sujo = True

    def definir_sombra(self, camadas) -> None:
        """Sombra no chão: `camadas` = [(vértices N×3, triângulos M×3, cor)] já projetados (estructo.geometria.sombra),
        desenhados sem luz e na ordem dada (a primeira por baixo). Opacos, para a sombra sobreposta não escurecer
        duas vezes; fora da escolha pelo clique."""
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        for ator in self._atores_sombra:
            self.ren.RemoveActor(ator)
        self._atores_sombra = []
        for k, (v, t, cor) in enumerate(camadas):
            v = np.asarray(v, dtype=np.float64)
            t = np.asarray(t, dtype=np.int64)
            if not len(v) or not len(t):
                continue
            v = v.copy()
            v[:, 2] -= 1e-4 * (len(camadas) - k)       # a de cima um pouco mais alta (sem briga de profundidade)
            m = vtkPolyDataMapper()
            m.SetInputData(_poly(v, t, "polys"))
            m.ScalarVisibilityOff()
            ator = vtkActor()
            ator.SetMapper(m)
            ator.PickableOff()
            pr = ator.GetProperty()
            pr.LightingOff()
            pr.SetColor(*cor)
            self.ren.AddActor(ator)
            self._atores_sombra.append(ator)

    def _acabamento(self, lote: Lote, solido, poly, ms, normais_prontas: bool = False) -> None:
        """Realista: barras e peças metálicas com normais por vértice (o tubo parece redondo, a dobra contínua) e
        brilho do aço; o concreto fosco. `normais_prontas`: o `poly` já traz as normais do mesmo filtro (nervuras)."""
        pr = solido.GetProperty()
        if lote.chave[1] in self.TIPOS_METAL:
            if not normais_prontas:
                nrm = _normais_por_vertice(poly)        # o filtro vivo até a ligação (o mapeador o segura depois)
                ms.SetInputConnection(nrm.GetOutputPort())
            pr.SetInterpolationToPhong()
            if self.detalhe_bim:
                # Detalhe BIM: cor viva e plena (ambiente e difusa altas) com um brilho branco médio, que dá volume
                pr.SetAmbient(AMBIENTE_METAL_BIM)
                pr.SetDiffuse(DIFUSA_METAL_BIM)
                pr.SetSpecular(BRILHO_METAL_BIM)
                pr.SetSpecularPower(POTENCIA_METAL_BIM)
            elif self.cores_vivas:
                # cor por bitola (Eng. Rodrigo, 27/11/2026: «cores mais vibrantes e um contraste maior»): o reflexo
                # branco forte do aço lavava a cor; luz ambiente maior (o lado na sombra não escurece até o
                # marrom), difusa plena e um brilho pequeno e concentrado, só para dar volume ao tubo
                pr.SetAmbient(0.32)
                pr.SetDiffuse(0.90)
                pr.SetSpecular(0.18)
                pr.SetSpecularPower(70.0)
            else:
                pr.SetAmbient(0.12)
                pr.SetDiffuse(0.80)
                pr.SetSpecular(0.55)
                pr.SetSpecularPower(45.0)
            pr.SetSpecularColor(1.0, 1.0, 1.0)
        elif self.aparencia_trimble:
            self._material_trimble(pr)          # regra 14: o concreto do detalhe em 3D como o do modelo
        else:
            pr.SetAmbient(0.25)
            pr.SetDiffuse(0.80)
            pr.SetSpecular(0.04)
            pr.SetSpecularPower(8.0)

    # --- protocolo Renderer -----------------------------------------------------------------
    def adicionar(self, prisma) -> None:
        chave = (prisma.pavimento_id, prisma.tipo)
        if prisma.tipo in AOS_POUCOS:
            chave = self._lote_da_peca(prisma, chave)
        lote = self.lotes.get(chave)
        if lote is None:
            lote = self.lotes[chave] = Lote(chave)
        if prisma.id in self.local:
            self.remover(prisma.id)
        lote.prismas[prisma.id] = prisma
        lote.sujo = True
        self.local[prisma.id] = chave
        self._unifilar = None
        self._marcar_especiais(prisma, getattr(prisma, "opacidade", 1.0) < 1.0)

    def _lote_da_peca(self, prisma, chave: tuple) -> tuple:
        """(pavimento, tipo, número): o lote em que a peça já esteve, para a que muda não sujar dois, ou o primeiro com lugar."""
        antes = self._lotes_das_pecas.get(prisma.id)
        if antes is not None and antes[:2] == chave:
            return antes
        n = self._lote_aberto.get(chave, 0)
        while (lote := self.lotes.get((*chave, n))) is not None and len(lote.prismas) >= PECAS_POR_LOTE:
            n += 1
        self._lote_aberto[chave] = n
        self._lotes_das_pecas[prisma.id] = (*chave, n)
        return *chave, n

    def _marcar_especiais(self, p, translucido: bool = False) -> None:
        if na_chave(p, self.selecao):
            self._selecao_suja = True
        if na_chave(p, self.transparentes) or translucido:
            self._transparente_sujo = True

    def remover(self, prisma_id: str) -> None:
        chave = self.local.pop(prisma_id, None)
        if chave is None:
            return
        lote = self.lotes[chave]
        p = lote.prismas.pop(prisma_id)
        lote.sujo = True
        self._unifilar = None
        self._marcar_especiais(p, getattr(p, "opacidade", 1.0) < 1.0)

    def definir_previa(self, prismas) -> None:
        """Prévia fantasma do lançamento (J.2g): translúcida, sem escolha pelo clique; lista vazia tira a prévia."""
        lote = self.lote_previa
        lote.prismas = {p.id: p for p in prismas}
        self._montar(lote, COR_PREVIA, cor_aresta=COR_PREVIA, prismas=list(lote.prismas.values()))
        if lote.solido is not None:
            lote.solido.PickableOff()
            lote.opacidades = (OPACIDADE_PREVIA, 1.0)
            self._pintar(lote)

    def definir_selecao(self, ids: frozenset[str]) -> None:
        self.selecao = frozenset(ids)
        self._selecao_suja = self._unifilar_sujo = True

    def definir_caixas(self, linhas, cor: tuple) -> None:
        """MET.40: as arestas, [(a, b)], das caixas das ligações escolhidas, na camada de cima: não tapam o clique nas peças."""
        if self._caixas is not None:
            self.ren_sobre.RemoveActor(self._caixas)
            self._caixas = None
        if not linhas or self.camada_de_cima() is None:
            return
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        m = vtkPolyDataMapper()
        m.SetInputData(_poly(np.array(linhas, float).reshape(-1, 3), np.arange(2 * len(linhas)).reshape(-1, 2), "linhas"))
        self._caixas = vtkActor()
        self._caixas.SetMapper(m)
        self._caixas.PickableOff()
        pr = self._caixas.GetProperty()
        pr.LightingOff()
        pr.SetColor(*cor)
        pr.SetLineWidth(LARGURA_CAIXA)
        self.ren_sobre.AddActor(self._caixas)

    def definir_cor_do_conjunto(self, cor: tuple | None) -> None:
        """MET.26: a cor da seleção enquanto ela é um conjunto de fábrica inteiro; None volta à de sempre."""
        if cor != self.cor_conjunto:
            self.cor_conjunto = cor
            self._selecao_suja = self._unifilar_sujo = True

    def definir_cores_vivas(self, ligado: bool) -> None:
        """Acabamento do metal colorido (cor por bitola): refaz os lotes de metal."""
        if ligado == self.cores_vivas:
            return
        self.cores_vivas = ligado
        for lote in self.lotes.values():
            if lote.chave[1] in self.TIPOS_METAL:
                lote.sujo = True
        self._transparente_sujo = self._selecao_suja = True

    def definir_preselecao(self, elemento_id: str | None) -> bool:
        """Brilho de pré-seleção no elemento sob o cursor (None tira); devolve se mudou. O selecionado não ganha
        pré-seleção (já está destacado)."""
        elemento_id = elemento_id or None
        if elemento_id in self.selecao:
            elemento_id = None
        if elemento_id == self.preselecao:
            return False
        self.preselecao = elemento_id
        self._montar_preselecao()
        return True

    def _montar_preselecao(self) -> None:
        from dataclasses import replace as substituir
        lote = self.lote_preselecao
        ident = self.preselecao
        prismas = [] if ident is None else [
            p for todos in self.lotes.values() for p in todos.prismas.values()
            if (p.elemento_id == ident or peca_de(p) == ident) and not na_chave(p, self.escondidos)
            and self.estados.get(p.pavimento_id, NORMAL) != OCULTO and not self._so_a_linha(p)]
        if self.exibicao == UNIFILAR:
            self._realcar_unifilar()
        brilho = []
        for p in prismas:
            base = valor_da_chave(p, self.cores, getattr(p, "cor", None)) or COR_PRESELECAO
            cor = tuple(c + (1.0 - c) * CLAREAR_PRESELECAO for c in base)
            try:
                brilho.append(substituir(p, cor=cor, opacidade=1.0))
            except TypeError:                  # prisma sem cor própria: a cor do lote
                brilho.append(p)
        lote.prismas = {p.id: p for p in brilho}
        self._montar(lote, COR_PRESELECAO, LARGURA_ARESTA_PRESELECAO, COR_ARESTA_PRESELECAO, brilho)
        if lote.solido is None:
            return
        lote.solido.PickableOff()
        lote.solido.GetProperty().SetAmbient(0.7)             # brilha: quase não depende da luz
        for ator in (lote.solido, lote.linhas):
            m = ator.GetMapper()
            m.SetRelativeCoincidentTopologyPolygonOffsetParameters(-3.0, -6.0)
            m.SetRelativeCoincidentTopologyLineOffsetParameters(-3.0, -8.0)

    def definir_corte(self, corte: Corte | None) -> None:
        """Plano (fica o lado da normal) ou caixa (seis planos para dentro), em todos os mappers."""
        from vtkmodules.vtkCommonDataModel import vtkPlane
        self.corte = corte
        self._planos = []
        for plano in planos_do_corte(corte):
            vp = vtkPlane()
            vp.SetOrigin(*plano.ponto)
            vp.SetNormal(*plano.normal)
            self._planos.append(vp)
        for lote in self._todos_os_lotes():
            self._aplicar_corte(lote)
        self._realcar_unifilar()
        self._corte_sujo = True
        if self.selecao_contorno:
            self._selecao_suja = True             # a silhueta da seleção também é cortada

    def definir_estilo(self, estilo: EstiloVisualizacao) -> None:
        """Estilo do projeto (I.6c/I.6d): cor e opacidade por tipo e a seção cortada. Só os lotes do tipo cuja cor
        mudou são refeitos; a opacidade só muda a propriedade do ator."""
        import copy
        antes, self.estilo = self.estilo, copy.deepcopy(estilo)
        tipos = {t for t in (*antes.cores, *self.estilo.cores) if antes.cor(t) != self.estilo.cor(t)}
        for lote in self.lotes.values():
            if lote.chave[1] in tipos:
                lote.sujo = True
            self._aplicar_estado(lote)
        self._transparente_sujo = True
        self._selecao_suja = self._selecao_suja or bool(tipos)       # a seleção tinge a cor do tipo
        self._corte_sujo = True
        self._textura = None
        self._aplicar_fundo()

    def definir_cores(self, cores: dict[str, tuple]) -> None:
        """Cor por elemento (VIS-05): só os lotes com elementos cuja cor mudou são refeitos, com cor por triângulo."""
        antes, self.cores = self.cores, dict(cores)
        mudaram = {i for i in set(antes) | set(self.cores) if antes.get(i) != self.cores.get(i)}
        for lote in self.lotes.values():
            if any(na_chave(p, mudaram) for p in lote.prismas.values()):
                lote.sujo = True
        if not mudaram:
            return
        self._unifilar_sujo = True
        # os lotes com cópia das peças: o transparente (também pelo material e pela transparência dos modelos), o do vulto e o da
        # seleção, que tinge a cor da peça; sem isto, ficavam com a cor antiga
        if any(na_chave(p, mudaram) for lote in (self.lote_transparente, self.lote_contexto) for p in lote.prismas.values()):
            self._transparente_sujo = True
        if any(na_chave(p, mudaram) for p in self.lote_selecao.prismas.values()):
            self._selecao_suja = True

    def definir_visibilidade(self, escondidos: frozenset[str], transparentes: frozenset[str],
                             opacidades: dict[str, float] | None = None) -> None:
        """Ocultar e isolar tiram o elemento do lote dele; transparente vai para um lote à parte, com a opacidade
        de cada um (VIS-07). Só os lotes com elementos que mudaram são refeitos."""
        escondidos, transparentes = frozenset(escondidos), frozenset(transparentes)
        self._unifilar = None                    # o layer dos nós pode ter mudado
        opacidades = dict(opacidades or {})
        mudaram = (escondidos ^ self.escondidos) | (transparentes ^ self.transparentes)
        opacidade_mudou = opacidades != self.opacidades
        self.escondidos, self.transparentes, self.opacidades = escondidos, transparentes, opacidades
        if not mudaram:
            if opacidade_mudou:
                # VE.5 (16/12/2026): só a opacidade mudou (o deslizante «Transparência» do Modelo 3D): os mesmos
                # elementos, só o canal alfa dos lotes transparentes muda; antes refazia a malha de todos eles
                self._alfa_sujo = True
            return
        self._corte_sujo = True
        for lote in self.lotes.values():
            if any(na_chave(p, mudaram) for p in lote.prismas.values()):
                lote.sujo = True
        self._transparente_sujo = True
        if {elemento_da_chave(i) for i in self.selecao} & {elemento_da_chave(i) for i in mudaram}:
            self._selecao_suja = True

    def definir_apagados(self, ids: frozenset[str]) -> None:
        """R.12: elementos (ou peças) desenhados como vulto, fora da escolha pelo clique, sem estarem escondidos."""
        mudaram = frozenset(ids) ^ self.apagados
        if not mudaram:
            return
        self.apagados = frozenset(ids)
        self._unifilar_sujo = True
        for lote in self.lotes.values():
            if any(na_chave(p, mudaram) for p in lote.prismas.values()):
                lote.sujo = True
        self._transparente_sujo = self._corte_sujo = True

    def definir_fantasma(self, ligado: bool) -> None:
        """Modo fantasma do Trimble: o que está oculto ou fora do isolamento fica no lote de contexto, quase
        transparente e fora da escolha pelo clique."""
        if bool(ligado) != self.fantasma:
            self.fantasma = bool(ligado)
            self._transparente_sujo = True

    def definir_opacidade_modelos(self, opacidade: float) -> None:
        """«Ajustar transparência» do Trimble: abaixo de 1, todo elemento vai para o lote transparente com a própria
        opacidade vezes esta; a seção cortada sai (transparente mostra só o corte, D-29)."""
        opacidade = float(opacidade)
        if opacidade == self.opacidade_modelos:
            return
        self.opacidade_modelos = opacidade
        for lote in self.lotes.values():
            lote.sujo = True
        self._transparente_sujo = self._corte_sujo = self._selecao_suja = True

    # --- estilo de exibição (25/12/2026, como no Tekla) ---------------------------------------------------------------
    def definir_exibicao(self, exibicao: str) -> None:
        """Só as propriedades dos atores mudam; a seção cortada se refaz (o transparente mostra só o corte, D-29)."""
        if exibicao == self.exibicao:
            return
        self.exibicao = exibicao
        self._trocar_corpos_por_linhas()
        for lote in self._todos_os_lotes():
            self._pintar(lote)
        self._corte_sujo = self._corte_sujo or bool(self._planos)

    # --- unifilar (IU.EX3) --------------------------------------------------------------------------------------------
    def sem_a_ligacao(self, p) -> bool:
        """`p` é de uma ligação, que o unifilar não mostra."""
        return self._sem_ligacoes and p.tipo in TIPOS_FORA_DO_UNIFILAR and p.elemento_id not in self._chapas_a_vista

    def _so_a_linha(self, p) -> bool:
        """O que o estilo unifilar não mostra em corpo: a peça de aço, que vira linha, e a ligação, que sai."""
        if self.sem_a_ligacao(p):
            return True
        if p.elemento_id not in self._em_linha:
            return False
        from estructo.aplicacoes.unifilar import vira_linha
        return vira_linha(p)

    def reler_unifilar(self) -> None:
        """O modelo mudou: nós e apoios também mudam sem que nenhum sólido mude."""
        self._unifilar = None

    def _trocar_corpos_por_linhas(self) -> None:
        """Lê as linhas, se o modelo mudou, e refaz só os lotes das peças que passam a linha ou voltam ao corpo."""
        ligado = self.exibicao == UNIFILAR and self.ler_unifilar is not None
        if ligado and self._unifilar is not None or not ligado and not self._sem_ligacoes and not self._em_linha and self.lote_unifilar.solido is None:
            return
        if ligado:
            self._unifilar, self._unifilar_sujo = self.ler_unifilar(), True
        else:
            self._tirar(self.lote_unifilar)
            self._unifilar = None
        antes, self._em_linha = self._em_linha, self._unifilar.ids if ligado else frozenset()
        chapas = self._unifilar.chapas if ligado else frozenset()
        mudaram, trocou = antes ^ self._em_linha | chapas ^ self._chapas_a_vista, ligado != self._sem_ligacoes
        self._chapas_a_vista, self._sem_ligacoes = chapas, ligado
        if mudaram or trocou:
            for lote in self.lotes.values():
                if lote.chave[1] in TIPOS_FORA_DO_UNIFILAR and trocou or lote.chave[1] in (*TIPOS_DE_BARRA, *TIPOS_FORA_DO_UNIFILAR) and any(
                        p.elemento_id in mudaram for p in lote.prismas.values()):
                    lote.sujo = True
            self._transparente_sujo = self._corte_sujo = self._selecao_suja = True

    def _montar_unifilar(self) -> None:
        """As linhas à vista, na cor de cada peça, com os nós e os apoios das que aparecem."""
        from estructo.aplicacoes.unifilar import simbolo
        from vtkmodules.util.numpy_support import numpy_to_vtk
        lote, u = self.lote_unifilar, self._unifilar
        self._tirar(lote)
        lote.celulas, lote.elementos, lote.pecas = None, [], []
        self._linhas_do_unifilar = [
            (p, linha) for p, linha in u.linhas if not na_chave(p, self.escondidos) and not na_chave(p, self.apagados)
            and self.estados.get(p.pavimento_id, NORMAL) != OCULTO]
        if self._linhas_do_unifilar:
            prismas = [p for p, _linha in self._linhas_do_unifilar]
            lote.elementos, lote.pecas = [p.elemento_id for p in prismas], [peca_de(p) for p in prismas]
            pontos, trechos, lote.celulas = _trechos([linha for _p, linha in self._linhas_do_unifilar])
            poly = _poly(pontos, trechos, "lines")
            claros = [self.estados.get(p.pavimento_id, NORMAL) == ESMAECIDO for p in prismas]
            tabela = np.array([(*valor_da_chave(p, self.cores, COR_ARESTA), OPACIDADE_ESMAECIDA if claro else 1.0) for p, claro in zip(prismas, claros)])
            rgb = numpy_to_vtk(np.round(tabela[lote.celulas] * 255).astype(np.uint8), deep=True)
            poly.GetCellData().SetScalars(rgb)
            lote.solido = self._ator_de_linhas(poly, LARGURA_UNIFILAR)
            m = lote.solido.GetMapper()
            m.ScalarVisibilityOn()
            m.SetScalarModeToUseCellData()
            m.SetColorModeToDirectScalars()
            lote.elementos = [None if claro else i for i, claro in zip(lote.elementos, claros)]           # D-27: o clique passa pelo esmaecido
            lote.pecas = [None if claro else i for i, claro in zip(lote.pecas, claros)]
        a_vista = {p.elemento_id for p, _linha in self._linhas_do_unifilar}
        nos = [q for q, ids in u.nos if not ids or ids & a_vista]
        if nos and lote.solido is not None:
            from vtkmodules.vtkCommonDataModel import vtkCellArray
            linhas = [r for q, vinculo, ids in u.apoios if not ids or ids & a_vista for r in simbolo(q, vinculo)]
            pontos = np.array([*nos, *(q for r in linhas for q in r)], float)
            poly = _poly(pontos, np.arange(len(nos), len(pontos)).reshape(-1, 2), "lines")
            verts = vtkCellArray()
            for k in range(len(nos)):
                verts.InsertNextCell(1, [k])
            poly.SetVerts(verts)
            lote.linhas = self._ator_de_linhas(poly, LARGURA_ARESTA_TRIMBLE)
            lote.linhas.PickableOff()
            lote.linhas.GetProperty().SetPointSize(PONTO_DO_NO)
        self._pintar(lote)
        self._aplicar_corte(lote)
        self._realcar_unifilar()
        self._unifilar_sujo = False

    _linhas_do_unifilar: list = []

    def _realcar_unifilar(self) -> None:
        """A faixa larga por trás das linhas escolhidas (`halo`) e da que está sob o cursor (`brilho`)."""
        lote = self.lote_unifilar
        for ator in (lote.halo, lote.brilho):
            if ator is not None:
                self.ren.RemoveActor(ator)
        lote.halo = lote.brilho = None
        if lote.solido is None:
            return
        sob = (lambda p: self.preselecao is not None and self.preselecao in (p.elemento_id, peca_de(p)))
        for nome, vale, cor in (("halo", lambda p: na_chave(p, self.selecao), self.cor_conjunto or self.cor_selecao or COR_SELECAO_CONTORNO),
                                ("brilho", sob, COR_PRESELECAO)):
            linhas = [linha for p, linha in self._linhas_do_unifilar if vale(p)]
            if linhas:
                pontos, trechos, _dono = _trechos(linhas)
                ator = self._ator_de_linhas(_poly(pontos, trechos, "lines"), LARGURA_REALCE_UNIFILAR)
                ator.PickableOff()
                ator.GetProperty().SetColor(*cor)
                ator.GetMapper().SetRelativeCoincidentTopologyLineOffsetParameters(0.0, 2.0)
                for plano in self._planos:
                    ator.GetMapper().AddClippingPlane(plano)
                setattr(lote, nome, ator)

    def _ator_de_linhas(self, poly, largura: float):
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        m = vtkPolyDataMapper()
        m.SetInputData(poly)
        m.ScalarVisibilityOff()
        ator = vtkActor()
        ator.SetMapper(m)
        pr = ator.GetProperty()
        pr.LightingOff()
        pr.SetLineWidth(largura)
        self.ren.AddActor(ator)
        return ator

    def _pintar(self, lote: Lote) -> None:
        """Opacidade das faces e das arestas do lote no estilo de exibição. A prévia do lançamento não muda, e o que
        está selecionado ou sob o cursor aparece mais que o resto."""
        if lote.solido is None:
            return
        face, aresta = (1.0, 1.0) if lote is self.lote_previa else pintura(self.exibicao, lote.chave[1])
        if lote is self.lote_selecao and face:
            # raio X: o escolhido opaco («show only selected»); nos outros, à mostra sem tapar o que está dentro dele
            face, aresta = (1.0, 1.0) if self.exibicao == RAIO_X or face == 1.0 else (max(face, 0.45), 1.0)
        elif lote is self.lote_preselecao and face:
            face, aresta = 1.0, 1.0
        base_face, base_aresta = lote.opacidades
        lote.sem_faces = not face
        visivel = self.estados.get(lote.chave[0], NORMAL) != OCULTO and not lote.longe
        lote.solido.SetVisibility(bool(visivel and face))
        lote.solido.GetProperty().SetOpacity(base_face * (face or 1.0))
        if lote.linhas is not None:
            lote.linhas.GetProperty().SetOpacity(base_aresta * aresta)
            self._cor_das_arestas(lote)

    def _cor_das_arestas(self, lote: Lote) -> None:
        cor = COR_ARESTA_ESMAECIDA if self.estados.get(lote.chave[0], NORMAL) == ESMAECIDO else lote.cor_aresta or COR_ARESTA
        if self.exibicao == WIREFRAME and self.escuro and lote.cor is not None:
            cor = lote.cor                       # sem a face atrás, a aresta escura some no fundo escuro
        if lote is self.lote_unifilar:
            cor = COR_NO_ESCURO if self.escuro else COR_NO
        if lote.linhas_coloridas:
            m = lote.linhas.GetMapper()
            m.SetScalarVisibility(self.estados.get(lote.chave[0], NORMAL) == NORMAL)
            m.SelectColorArray("cor" if self.exibicao == WIREFRAME else "cor_com_faces")
        lote.linhas.GetProperty().SetColor(*cor)

    @contextmanager
    def _com_as_faces(self):
        """O clique e a medição são pelas faces: no wireframe elas voltam só durante a leitura, sem ir à tela."""
        escondidas = [lote.solido for lote in self._todos_os_lotes()
                      if lote.solido is not None and lote.sem_faces
                      and self.estados.get(lote.chave[0], NORMAL) != OCULTO]
        for ator in escondidas:
            ator.SetVisibility(True)
        try:
            yield
        finally:
            for ator in escondidas:
                ator.SetVisibility(False)

    def definir_camera(self, camera: Camera) -> None:
        c = self.ren.GetActiveCamera()
        c.SetFocalPoint(*camera.alvo)
        c.SetPosition(*camera.posicao)
        c.SetViewUp(*camera.cima)
        c.SetViewAngle(np.degrees(camera.campo_visao))
        c.SetParallelProjection(bool(camera.ortogonal))
        c.SetParallelScale(camera.escala_ortogonal / 2)
        self.ren.ResetCameraClippingRange()

    def definir_estados(self, estados: dict[str, str]) -> None:
        antes, self.estados = self.estados, dict(estados)
        for lote in self.lotes.values():
            if (antes.get(lote.chave[0], NORMAL) != self.estados.get(lote.chave[0], NORMAL)
                    and any(self._transparente(p) for p in lote.prismas.values())):
                lote.sujo = True                      # transparente entra ou sai do lote do pavimento
            self._aplicar_estado(lote)
        self._unifilar_sujo = True
        self._selecao_suja = True             # o destaque some junto com o pavimento oculto
        self._transparente_sujo = True
        self._corte_sujo = True

    # --- leitura e desenho -------------------------------------------------------------------
    def camera(self) -> Camera:
        """A câmera como está no VTK (depois da órbita, do pan e do zoom do usuário)."""
        c = self.ren.GetActiveCamera()
        return Camera(tuple(c.GetFocalPoint()), tuple(c.GetPosition()), tuple(c.GetViewUp()),
                      bool(c.GetParallelProjection()), float(np.radians(c.GetViewAngle())),
                      2 * float(c.GetParallelScale()))

    def proporcao(self) -> float | None:
        """Largura / altura da vista, para o Enquadrar; None sem janela."""
        largura, altura = self.ren.GetSize() if self.janela is not None else (0, 0)
        return largura / altura if largura > 1 and altura > 1 else None

    def ponto_na_superficie(self, x: int, y: int, com_folga: bool = True):
        """Medição 3D (10/11/2026): (ponto, normal da face, vértices do triângulo) sob o pixel, nas faces dos
        elementos e das seções cortadas; None no vazio. Sem `com_folga` (MET.40b), só a face bem debaixo do pixel, pelo índice das faces: 0,4 ms
        em vez de 40 a 90 em 600 mil faces; com ela, vale também a que passa a alguns pontos da tela."""
        from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator
        from vtkmodules.vtkRenderingCore import vtkCellPicker
        if self.janela is None:
            return None
        self.atualizar()
        picker = vtkCellPicker()
        picker.SetTolerance(0.0005 if com_folga else 1e-6)
        picker.PickFromListOn()
        with self._com_as_faces():
            for lote in (*self.lotes.values(), self.lote_transparente, self.lote_contexto, self.lote_selecao,
                         *self.lotes_corte):
                if lote.solido is not None and lote.solido.GetVisibility():
                    picker.AddPickList(lote.solido)
                    if not com_folga:
                        if lote.localizador is None:
                            lote.localizador = vtkStaticCellLocator()
                        lote.localizador.SetDataSet(lote.solido.GetMapper().GetInput())
                        lote.localizador.BuildLocator()          # só refaz se as faces mudaram
                        picker.AddLocator(lote.localizador)
            soltas = self._soltas_a_medir()                      # AS.2g: fora do clique, mas a medida vale nelas
            for ator in soltas:
                ator.PickableOn()
            try:
                acertou = picker.Pick(x, y, 0.0, self.ren)
            finally:
                for ator in soltas:
                    ator.PickableOff()
        if not acertou or picker.GetCellId() < 0:
            return None
        celula = picker.GetDataSet().GetCell(picker.GetCellId())
        pts = celula.GetPoints()
        vertices = [tuple(pts.GetPoint(i)) for i in range(pts.GetNumberOfPoints())]
        return tuple(picker.GetPickPosition()), tuple(picker.GetPickNormal()), vertices

    def _soltas_a_medir(self) -> list:
        lotes = [x for x in self.lotes.values() if x.chave[1] == PECA_SOLTA and self.estados.get(x.chave[0], NORMAL) == NORMAL]
        contexto = self.lote_contexto                            # transparentes; o vulto e o concreto da armadura seguem fora da medida
        if not (self.apagados or self.fantasma) and all(p.tipo == PECA_SOLTA for p in contexto.prismas.values()):
            lotes.append(contexto)
        return [x.solido for x in lotes if x.solido is not None]

    def raio_no_pixel(self, x: int, y: int):
        """N.2b: (origem, direção) do raio de visão pelo pixel (do plano próximo ao distante da câmera)."""
        if self.janela is None:
            return None
        pontos = []
        for profundidade in (0.0, 1.0):
            self.ren.SetDisplayPoint(float(x), float(y), profundidade)
            self.ren.DisplayToWorld()
            wx, wy, wz, w = self.ren.GetWorldPoint()
            if not w:
                return None
            pontos.append((wx / w, wy / w, wz / w))
        (ax, ay, az), (bx, by, bz) = pontos
        return (ax, ay, az), (bx - ax, by - ay, bz - az)

    def ponto_na_tela(self, p) -> tuple[float, float]:
        self.ren.SetWorldPoint(*p, 1.0)
        self.ren.WorldToDisplay()
        x, y, _ = self.ren.GetDisplayPoint()
        return x, y

    def pontos_na_tela(self, pontos) -> np.ndarray:
        """`ponto_na_tela` de muitos pontos (n × 3) de uma vez; atrás do olho, NaN."""
        m = self.ren.GetActiveCamera().GetCompositeProjectionTransformMatrix(self.ren.GetTiledAspectRatio(), -1.0, 1.0)
        m = np.array([[m.GetElement(i, k) for k in range(4)] for i in range(4)])
        q = np.asarray(pontos, float).reshape(-1, 3) @ m[:, :3].T + m[:, 3]
        w = np.where(q[:, 3:] > 1e-9, q[:, 3:], np.nan)
        return (q[:, :2] / w + 1.0) / 2.0 * self.ren.GetSize() + self.ren.GetOrigin()

    def escolher(self, x: int, y: int, raio: int = RAIO_ESCOLHA, peca: bool = False) -> str | None:
        """Elemento sob o pixel (x, y) da janela (origem embaixo à esquerda, como no VTK), pelo buffer de IDs
        (`vtkHardwareSelector`): o desenho com uma cor por triângulo respeita o corte, o modo e o ocultar. Sem acerto
        no pixel, procura o mais perto num raio de `raio` px (barra fina entre muitas). Esmaecido não conta (D-27).
        Com `peca`, devolve a peça (a ocorrência daquele pavimento, `cena3d.peca_de`) em vez do elemento."""
        from vtkmodules.vtkCommonDataModel import vtkDataObject
        from vtkmodules.vtkRenderingCore import vtkHardwareSelector
        if self.janela is None:
            return None
        # o seletor de hardware numa janela ainda sem quadro derruba o processo no Windows (access violation, J.7):
        # o quadro pendente sai antes
        if self.antes_de_escolher is not None:
            self.antes_de_escolher()
        if not self._desenhou:
            self.desenhar()
        self.atualizar()
        largura, altura = self.janela.GetSize()
        if not (0 <= x < largura and 0 <= y < altura):
            return None
        if self._seletor is None:
            self._seletor = vtkHardwareSelector()
            self._seletor.SetFieldAssociation(vtkDataObject.FIELD_ASSOCIATION_CELLS)
        self._seletor.SetRenderer(self.ren)
        area = (max(0, x - raio), max(0, y - raio), min(largura - 1, x + raio), min(altura - 1, y + raio))
        self._seletor.SetArea(*area)
        self.ren.ResetCameraClippingRange()
        with self._com_as_faces():
            if self.exibicao == SO_LIGACOES:      # a chapa e o parafuso opacos se escolhem através do perfil transparente
                achado = self._escolher_na_area(x, y, raio, area, peca, so_ligacoes=True)
                if achado is not None:
                    return achado
            return self._escolher_na_area(x, y, raio, area, peca)

    def _escolher_na_area(self, x: int, y: int, raio: int, area, peca: bool, so_ligacoes: bool = False) -> str | None:
        sel = self._seletor
        x0, y0, x1, y1 = area
        # o seletor do VTK desenha todo ator visível, pickable ou não: os não escolhíveis (arestas, esmaecidos)
        # ficam fora só durante a captura
        aceitos = ({id(lote.solido) for lote in self.lotes.values() if lote.chave[1] in TIPOS_DE_LIGACAO} if so_ligacoes
                   else None)
        if aceitos is not None and not aceitos:
            return None
        fora = [a for a in self._atores() if a.GetVisibility()
                and not (a.GetPickable() and (aceitos is None or id(a) in aceitos))]
        for a in fora:
            a.SetVisibility(False)
        try:
            capturou = sel.CaptureBuffers()
        finally:
            for a in fora:
                a.SetVisibility(True)
        if not capturou:
            return None
        try:
            por_ator = {id(lote.solido): lote for lote in (*self._todos_os_lotes(), *self.lotes_corte)
                        if lote.solido is not None}
            pixels = sorted(((px, py) for px in range(x0, x1 + 1) for py in range(y0, y1 + 1)
                             if (px - x) ** 2 + (py - y) ** 2 <= raio * raio),
                            key=lambda q: ((q[0] - x) ** 2 + (q[1] - y) ** 2, q))
            for px, py in pixels:
                achado = self._elemento_no_pixel(sel.GenerateSelection(px, py, px, py), por_ator, peca)
                if achado is not None:
                    return achado
            return None
        finally:
            sel.ClearBuffers()

    def _atores(self):
        return [a for lote in (*self._todos_os_lotes(), *self.lotes_corte) for a in (lote.solido, lote.linhas, lote.halo, lote.brilho)
                if a is not None]

    @staticmethod
    def _elemento_no_pixel(selecao, por_ator, peca: bool = False) -> str | None:
        if selecao is None:
            return None
        for i in range(selecao.GetNumberOfNodes()):
            no = selecao.GetNode(i)
            lote = por_ator.get(id(no.GetProperties().Get(no.PROP())))
            lista = no.GetSelectionList()
            if lote is None or lote.celulas is None or lista is None or lista.GetNumberOfTuples() == 0:
                continue
            celula = int(lista.GetValue(0))
            if 0 <= celula < len(lote.celulas):
                k = int(lote.celulas[celula])
                return lote.pecas[k] if peca and k < len(lote.pecas) else lote.elementos[k]
        return None

    # MS.4 (11/12/2026, modelador sem travar): a vista na tela liga; a malha nova de um lote (triangular as plantas
    # que mudaram, 0,8–0,9 s ao mover um pilar da OBRA-7) sai noutra linha e o lote antigo fica na tela até ela chegar
    # (`colher_malhas`); a malha que já está pronta na memória monta na hora, como antes
    malhas_em_segundo_plano = False
    _executor_malhas = None
    antes_de_colher = None        # quem tem trabalho pendente para o renderer (o recorte da cena, MS.4b) põe aqui

    def atualizar(self) -> int:
        """Refaz os lotes marcados pela diferença; devolve quantos foram refeitos (os que esperam a malha noutra
        linha, `malhas_em_segundo_plano`, contam quando ela chega, em `colher_malhas`)."""
        refeitos = 0
        self._trocar_corpos_por_linhas()
        if self._unifilar_sujo and self._unifilar is not None and self.exibicao == UNIFILAR:
            self._montar_unifilar()
        for chave in [k for k, lote in self.lotes.items() if lote.sujo]:
            lote = self.lotes[chave]
            self._malhas_pendentes.pop(chave, None)
            if not lote.prismas:
                self._tirar(lote)
                del self.lotes[chave]
            else:
                prismas = self._desenhados(lote)
                if self._malha_noutra_linha(lote, prismas):
                    continue
                self._montar(lote, self._cor_do_tipo(chave[1]), prismas=prismas)
                self._aplicar_estado(lote)
            refeitos += 1
        return self._depois_dos_lotes(refeitos)

    def _malha_noutra_linha(self, lote: Lote, prismas: list) -> bool:
        if not self.malhas_em_segundo_plano or not prismas or malha_guardada(prismas):
            return False
        self._malhas_pendentes[lote.chave] = (lote, tuple(prismas), None)     # começa em `iniciar_malhas`
        lote.sujo = False
        return True

    def iniciar_malhas(self) -> None:
        """Começa noutra linha as malhas pendentes (a vista chama depois que o comando termina na tela: a outra linha
        disputa o interpretador com ela)."""
        # IU.F162: as malhas dos poucos lotes de um comando são a resposta dele (não esperam a calma da entrada); muitos
        # lotes (abrir o 3D, trocar o estilo) seguem como conta longa
        from estructo.prioridade import resposta_do_comando
        resposta = len(self._malhas_pendentes) <= LOTES_DE_UM_COMANDO
        for chave, (lote, prismas, futuro) in list(self._malhas_pendentes.items()):
            if futuro is not None:
                continue
            if RendererVTK._executor_malhas is None:
                from concurrent.futures import ThreadPoolExecutor
                from estructo.prioridade import baixa_prioridade     # M11: cede a vez à tela
                RendererVTK._executor_malhas = ThreadPoolExecutor(max_workers=1, thread_name_prefix="malhas-3d",
                                                                  initializer=baixa_prioridade)
            executor = RendererVTK._executor_malhas
            futuro = (executor.submit(resposta_do_comando, malha_de_prismas, prismas) if resposta
                      else executor.submit(malha_de_prismas, prismas))
            self._malhas_pendentes[chave] = (lote, prismas, futuro)

    def malhas_pendentes(self) -> int:
        return len(self._malhas_pendentes)

    def colher_malhas(self, esperar: bool = False) -> int:
        """Monta os lotes cujas malhas ficaram prontas noutra linha (todas, esperando, com `esperar`: captura e quem
        precisa do quadro completo); devolve quantos montou. Lote que mudou de novo ou saiu enquanto isso fica para o
        próximo `atualizar`."""
        if esperar and self.antes_de_colher is not None:
            self.antes_de_colher()
        feitos = 0
        for chave, (lote, prismas, futuro) in list(self._malhas_pendentes.items()):
            if not esperar and (futuro is None or not futuro.done()):
                continue
            del self._malhas_pendentes[chave]
            if futuro is not None:
                try:
                    futuro.result()
                except Exception:             # noqa: BLE001 (o `_montar` refaz aqui e registra a falha da peça)
                    pass
            if self.lotes.get(chave) is not lote or lote.sujo:
                continue
            self._montar(lote, self._cor_do_tipo(chave[1]), prismas=list(prismas))
            self._aplicar_estado(lote)
            feitos += 1
        if feitos:
            self._depois_dos_lotes(feitos)
        return feitos

    _alfa_sujo = False

    def _depois_dos_lotes(self, refeitos: int) -> int:
        if self._transparente_sujo:
            self._montar_transparente()
            self._transparente_sujo = False
        elif self._alfa_sujo:
            self._realfar_transparentes()
        self._alfa_sujo = False
        refez_selecao = self._selecao_suja
        if self._selecao_suja:
            self._montar_selecao()
            self._selecao_suja = False
        if self.preselecao is not None and (refeitos or refez_selecao):   # a geometria pode ter mudado com a cena
            if self.preselecao in self.selecao:
                self.preselecao = None
            self._montar_preselecao()
        if refeitos and self._planos:
            self._corte_sujo = True
        if self._corte_sujo:
            self._montar_corte()
            self._corte_sujo = False
        if refeitos or refez_selecao:
            self._nervuras_sujas = True
            if refeitos and self.nervuras is not None:
                self.nervuras.esquecer_caixas()      # sólidos refeitos: as caixas das barras saem deles de novo
        return refeitos

    antes_de_escolher = None          # J.7: quem adia o Render (Vista3D) desenha o quadro pendente antes da escolha
    _desenhou = False

    def desenhar(self) -> None:
        self.atualizar()
        self.atualizar_nervuras()
        if self.janela is not None:
            self.ren.ResetCameraClippingRange()
            self.janela.Render()
            self._desenhou = True

    # --- nervuras realistas das barras (10/12/2026) -------------------------------------------------------------------
    PRAZO_NERVURAS = 0.06       # s de malha nova por quadro; o resto sai nos quadros seguintes (nervuras_pendentes)

    def definir_nervuras(self, barras) -> None:
        """Barras (`Barra3D`, id = elemento_id do sólido) que podem mostrar nervuras quando a câmera chega perto."""
        from estructo.colisao import nervuras as nv
        if self.nervuras is None:
            self.nervuras = nv.Nervuras()
        self.nervuras.definir(barras)
        self._nervuras_sujas = True

    def visada(self):
        from estructo.colisao.nervuras import Visada
        cam = self.ren.GetActiveCamera()
        largura, altura = self.ren.GetSize() if self.janela is not None else (1, 1)
        return Visada(cam.GetPosition(), cam.GetFocalPoint(), cam.GetViewUp(), cam.GetViewAngle(),
                      bool(cam.GetParallelProjection()), cam.GetParallelScale(), max(int(largura), 1),
                      max(int(altura), 1))

    def _prisma_da_barra(self, ident: str):
        chave = self.local.get(ident)
        lote = self.lotes.get(chave) if chave is not None else None
        return lote.prismas.get(ident) if lote is not None else None

    def _sem_nervura(self, p) -> bool:
        """Barra que fica lisa: sem sólido na cena, escondida, translúcida, selecionada ou pré-selecionada (o destaque
        é o do tubo liso), ou de pavimento fora do estado normal."""
        return (p is None or na_chave(p, self.escondidos) or self._transparente(p) or na_chave(p, self.selecao)
                or p.elemento_id == self.preselecao or self.estados.get(p.pavimento_id, NORMAL) != NORMAL)

    _nervuras_em_pausa = False

    def pausar_nervuras(self, pausa: bool) -> None:
        """JA.9 (15/12/2026): com a câmera andando, a camada das nervuras sai de vista (as barras lisas ficam) e não é
        refeita; ao parar, volta e se refaz para a câmera nova."""
        self._nervuras_em_pausa = pausa
        if self.lote_nervuras.solido is not None:
            self.lote_nervuras.solido.SetVisibility(not pausa)

    def atualizar_nervuras(self) -> bool:
        """Escolhe os trechos com nervura para a câmera atual, faz as malhas que faltam (até o prazo) e remonta a
        camada quando o conjunto muda. Devolve se a camada mudou."""
        import time
        if self._nervuras_em_pausa:
            return False
        nv = self.nervuras
        if nv is None or not nv.barras or self.janela is None:
            if self.lote_nervuras.solido is not None:
                self._tirar(self.lote_nervuras)
                self._nervuras_mostradas = ()
                return True
            return False
        from estructo.colisao import nervuras as mod
        if not nv.com_caixas:
            caixas = {}
            for i in nv.barras:
                p = self._prisma_da_barra(i)
                if p is not None:
                    caixas[i] = p.caixa
            nv.definir_caixas(caixas)
        visada = self.visada()
        candidatos = nv.trechos(visada)
        prismas = {i: self._prisma_da_barra(i) for i in {t.ident for t in candidatos}}
        fora = frozenset(i for i, p in prismas.items() if self._sem_nervura(p))
        escolhidos = mod.escolher(candidatos, visada, fora=fora)
        limite = time.perf_counter() + self.PRAZO_NERVURAS
        prontos, self.nervuras_pendentes = [], False
        for t in escolhidos:
            if not nv.feita(t) and time.perf_counter() > limite:
                self.nervuras_pendentes = True
                continue
            nv.malha(t)
            prontos.append(t)
        # JA.9 (15/12/2026): a camada na ordem das barras e trechos, não na da distância à câmera; ao girar, os mesmos
        # trechos em outra ordem não refazem a camada (os mesmos triângulos, a mesma imagem)
        prontos.sort(key=lambda t: (t.ident, t.k))
        chave = tuple((t.ident, t.k, t.aneis) for t in prontos)
        if chave == self._nervuras_mostradas and not self._nervuras_sujas:
            return False
        self._nervuras_sujas = False
        self._nervuras_mostradas = chave
        nv.esquecer_longe(set(chave))
        self._montar_nervuras([(t, prismas[t.ident]) for t in prontos])
        return True

    def _nervura_com_normais(self, t) -> tuple:
        """(pontos, triângulos, normais) da malha do trecho depois do filtro de normais, guardados enquanto a malha do
        trecho for a mesma."""
        from vtkmodules.util.numpy_support import vtk_to_numpy
        guardadas = self.__dict__.setdefault("_normais_nervuras", {})
        chave = (t.ident, t.k, t.aneis)
        v, f = self.nervuras.malha(t)
        g = guardadas.get(chave)
        if g is not None and g[0] is v:
            return g[1]
        filtro = _normais_por_vertice(_poly(v, f, "polys"))
        saida = filtro.GetOutput()
        pts = vtk_to_numpy(saida.GetPoints().GetData()).astype(np.float64, copy=True)
        tri = vtk_to_numpy(saida.GetPolys().GetConnectivityArray()).astype(np.int64, copy=True).reshape(-1, 3)
        nrm = vtk_to_numpy(saida.GetPointData().GetNormals()).copy()
        guardadas[chave] = (v, (pts, tri, nrm))
        if len(guardadas) > 2 * len(self.nervuras.guardadas()) + 64:
            vivas = set(self.nervuras.guardadas())
            for k in [k for k in guardadas if k not in vivas]:
                del guardadas[k]
        return pts, tri, nrm

    def _montar_nervuras(self, pares) -> None:
        from vtkmodules.util.numpy_support import numpy_to_vtk
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        lote = self.lote_nervuras
        self._tirar(lote)
        lote.elementos, lote.pecas, lote.celulas = [], [], None
        if not pares:
            return
        # JA.7 (15/12/2026): as normais de cada trecho saem do filtro uma vez e ficam guardadas; a camada junta as
        # prontas (antes o filtro rodava na camada inteira a cada mudança da câmera: girar de perto ~1,4 s por quadro
        # na nuvem). Os trechos não têm vértice em comum, então as normais são as mesmas do filtro na camada inteira.
        malhas = [self._nervura_com_normais(t) for t, _p in pares]
        nv_ = np.array([len(v) for v, _f, _n in malhas])
        nt = np.array([len(f) for _v, f, _n in malhas])
        base = np.concatenate(([0], np.cumsum(nv_)[:-1]))
        pontos = np.concatenate([v for v, _f, _n in malhas])
        tri = np.concatenate([f for _v, f, _n in malhas]) + np.repeat(base, nt)[:, None]
        normais = np.concatenate([n for _v, _f, n in malhas])
        celulas = np.repeat(np.arange(len(pares)), nt)
        lote.elementos = [p.elemento_id for _t, p in pares]
        lote.pecas = [peca_de(p) for _t, p in pares]
        lote.celulas = celulas
        poly = _poly(pontos, tri, "polys")
        vn = numpy_to_vtk(np.ascontiguousarray(normais), deep=True)
        vn.SetName("Normals")
        poly.GetPointData().SetNormals(vn)
        cor_lote = self._cor_do_tipo("Ferro")
        tabela = np.array([valor_da_chave(p, self.cores, getattr(p, "cor", None) or cor_lote) for _t, p in pares],
                          dtype=np.float64)
        rgb = numpy_to_vtk(np.ascontiguousarray(np.round(tabela[celulas] * 255).astype(np.uint8)), deep=True)
        rgb.SetName("cor")
        poly.GetCellData().SetScalars(rgb)
        ms = vtkPolyDataMapper()
        ms.SetInputData(poly)
        ms.ScalarVisibilityOn()
        ms.SetScalarModeToUseCellData()
        ms.SetColorModeToDirectScalars()
        solido = vtkActor()
        solido.SetMapper(ms)
        pr = solido.GetProperty()
        pr.SetColor(*cor_lote)
        pr.SetAmbientColor(*cor_lote)
        pr.SetAmbient(0.35)
        pr.SetDiffuse(0.75)
        pr.SetSpecular(0.0)
        if self.aparencia_trimble:
            self._material_trimble(pr)
            self._brilho_rasante(solido)
        if self.realista:
            self._acabamento(lote, solido, poly, ms, normais_prontas=True)   # o aço do tubo liso
        else:
            # fora do realista o material é o do tubo liso, mas as nervuras pedem normais por vértice (com faces
            # planas o relevo vira serrilhado): as mesmas, já no `poly`
            pr.SetInterpolationToPhong()
        self.ren.AddActor(solido)
        lote.solido, lote.linhas, lote.sujo = solido, None, False
        self._aplicar_corte(lote)

    def definir_fundo_escuro(self, escuro: bool) -> None:
        self.escuro = escuro
        self._aplicar_fundo()
        if self.exibicao in (WIREFRAME, UNIFILAR):
            for lote in self._todos_os_lotes():
                self._pintar(lote)

    def cores_do_fundo(self) -> tuple[tuple, tuple | None]:
        """(cor do pé, cor do topo ou None): a do estilo, ou a do tema no fundo Automático."""
        from estructo.estilo3d import FUNDOS
        if self.estilo.fundo in FUNDOS:
            return FUNDOS[self.estilo.fundo]
        return self.fundos_do_tema[1 if self.escuro else 0], None

    def _aplicar_fundo(self) -> None:
        bim = getattr(self, "fundo_bim", None) or FUNDO_BIM     # cor escolhida no painel Detalhe BIM (01/12/2026)
        pe, topo = bim if self.detalhe_bim and not self.escuro else self.cores_do_fundo()
        self.ren.SetBackground(*pe)
        if topo is None:
            self.ren.GradientBackgroundOff()
        else:
            self.ren.SetBackground2(*topo)
            self.ren.GradientBackgroundOn()

    # --- lotes -------------------------------------------------------------------------------
    def _tirar(self, lote: Lote) -> None:
        for ator in (lote.solido, lote.linhas, lote.halo, lote.brilho):
            if ator is not None:
                self.ren.RemoveActor(ator)
        lote.solido = lote.linhas = lote.halo = lote.brilho = None

    def _todos_os_lotes(self):
        # a prévia (J.2g) entra para receber o corte e sair do desenho da escolha pelo clique (não é escolhível)
        return (*self.lotes.values(), self.lote_transparente, self.lote_contexto, self.lote_selecao,
                self.lote_previa, self.lote_preselecao, self.lote_nervuras, self.lote_unifilar)

    def _desenhados(self, lote: Lote) -> list:
        """Prismas do lote que entram no desenho normal (sem os escondidos e os transparentes)."""
        normal = self.estados.get(lote.chave[0], NORMAL) == NORMAL    # esmaecido já é translúcido: fica no lote
        fora = TIPOS_FORA_DO_TRIMBLE if self.aparencia_trimble else ()
        return [p for p in lote.prismas.values() if not na_chave(p, self.escondidos)
                and not (normal and self._transparente(p)) and p.tipo not in fora and not self._so_a_linha(p)]

    def _transparente(self, p) -> bool:
        """Transparente pelo usuário (I.4) ou pelo próprio material (objeto de volumetria com opacidade < 1, N.2)."""
        return (na_chave(p, self.transparentes) or na_chave(p, self.apagados) or getattr(p, "opacidade", 1.0) < 1.0
                or self.opacidade_modelos < 1.0)

    def _alfa(self, p) -> float:
        """Opacidade do elemento no lote transparente: o fantasma; a do usuário (VIS-07) ou a do material (N.2); 1 no
        opaco; tudo vezes a opacidade dos modelos (fatia 2)."""
        if (self.fantasma and na_chave(p, self.escondidos)) or na_chave(p, self.apagados):
            return OPACIDADE_FANTASMA * self.opacidade_modelos
        propria = valor_da_chave(p, self.opacidades)
        proprio = getattr(p, "opacidade", 1.0)
        if propria is not None:
            base = propria
        elif proprio < 1.0 and not na_chave(p, self.transparentes):
            base = proprio
        elif na_chave(p, self.transparentes):
            base = OPACIDADE_TRANSPARENTE
        else:
            base = 1.0
        return base * self.opacidade_modelos

    def _cor_do_tipo(self, tipo: str):
        """Cor do lote: a do estilo; no estilo do Trimble, as cores-padrão de pilar, viga e laje viram um concreto só
        (o Trimble pinta o IFC com uma cor; a laje mais clara deixava o topo 10 % acima da captura). Cor escolhida pelo
        usuário no estilo continua valendo."""
        cor = self.estilo.cor(tipo)
        padrao = CORES_TIPO.get(tipo, None if tipo in CORES_EXTRA else CORES_TIPO["Viga"])
        if self.aparencia_trimble and padrao is not None and tuple(cor) == tuple(padrao):
            return COR_CONCRETO_TRIMBLE
        return cor

    def _montar(self, lote: Lote, cor, largura: float = LARGURA_ARESTA, cor_aresta=COR_ARESTA,
                prismas: list | None = None) -> None:
        from vtkmodules.util.numpy_support import numpy_to_vtk
        from vtkmodules.vtkCommonCore import reference
        from vtkmodules.vtkRenderingCore import vtkActor, vtkMapper, vtkPolyDataMapper
        self._tirar(lote)
        prismas = self._desenhados(lote) if prismas is None else prismas
        lote.elementos = [p.elemento_id for p in prismas]
        lote.pecas = [peca_de(p) for p in prismas]
        lote.sujo = False
        if not prismas:
            lote.celulas = None
            return
        m = malha_de_prismas(prismas)
        lote.celulas = m.elemento
        poly = _poly(m.pontos, m.triangulos, "polys")
        ids = numpy_to_vtk(m.elemento.astype(np.int32), deep=True)
        ids.SetName("prisma")
        poly.GetCellData().AddArray(ids)
        ms = vtkPolyDataMapper()
        ms.SetInputData(poly)
        ms.ScalarVisibilityOff()
        ms.SetRelativeCoincidentTopologyPolygonOffsetParameters(*DESLOCAMENTO_FACES)
        transparente = lote is self.lote_transparente or lote is self.lote_contexto
        if lote is not self.lote_selecao and (transparente or any(na_chave(p, self.cores)
                                                                  or hasattr(p, "cor") for p in prismas)):
            # cor por triângulo (VIS-05): a do elemento, ou a do lote (no transparente, a do tipo de cada um); no
            # transparente vai também a opacidade de cada elemento, no canal alfa (VIS-07)
            # objeto de volumetria (N.2): a cor do material de aparência quando o usuário não pintou o elemento
            tabela = np.array([self.cor_transparente if transparente and self.cor_transparente is not None
                               else self._cor_propria(p) or valor_da_chave(p, self.cores, getattr(p, "cor", None)
                                                                      or (self.estilo.cor(p.tipo) if transparente else cor))
                               for p in prismas], dtype=np.float64)
            if transparente:
                alfa = [self._alfa(p) for p in prismas]
                tabela = np.column_stack([tabela, alfa])
            rgb = numpy_to_vtk(np.ascontiguousarray(np.round(tabela[m.elemento] * 255).astype(np.uint8)), deep=True)
            rgb.SetName("cor")
            poly.GetCellData().SetScalars(rgb)
            ms.ScalarVisibilityOn()
            ms.SetScalarModeToUseCellData()
            ms.SetColorModeToDirectScalars()
        solido = vtkActor()
        solido.SetMapper(ms)
        pr = solido.GetProperty()
        pr.SetColor(*cor)
        pr.SetAmbientColor(*cor)
        pr.SetAmbient(0.35)
        pr.SetDiffuse(0.75)
        pr.SetSpecular(0.0)
        pr.SetInterpolationToFlat()
        if self.aparencia_trimble:
            self._material_trimble(pr)
            self._brilho_rasante(solido)
            if largura == LARGURA_ARESTA:
                largura = LARGURA_ARESTA_TRIMBLE
            if cor_aresta is COR_ARESTA:
                cor_aresta = tuple(c * FATOR_ARESTA_TRIMBLE for c in cor)
        if self.detalhe_bim and lote.chave[1] not in self.TIPOS_METAL and lote is not self.lote_selecao:
            cor_aresta, largura = COR_ARESTA_CONCRETO_BIM, LARGURA_ARESTA_BIM
        if self.realista:
            self._acabamento(lote, solido, poly, ms)
        ml = vtkPolyDataMapper()
        arestas = _poly(m.pontos, m.arestas, "lines")
        curvos = [p for p in prismas if parede_curva(p)]
        if curvos:
            # 28/11/2026: estaca e pilar circular sem as verticais de cada lado do polígono; o contorno deles vem da
            # silhueta vista da câmera (refeita quando a câmera muda), como no Trimble
            from vtkmodules.vtkFiltersCore import vtkAppendPolyData
            from vtkmodules.vtkFiltersHybrid import vtkPolyDataSilhouette
            mc = malha_de_prismas(curvos)
            silhueta = vtkPolyDataSilhouette()
            silhueta.SetInputData(_poly(mc.pontos, mc.triangulos, "polys"))
            silhueta.SetCamera(self.ren.GetActiveCamera())
            silhueta.BorderEdgesOff()
            silhueta.SetEnableFeatureAngle(0)
            juntas = vtkAppendPolyData()
            juntas.AddInputData(arestas)
            juntas.AddInputConnection(silhueta.GetOutputPort())
            ml.SetInputConnection(juntas.GetOutputPort())
        else:
            ml.SetInputData(arestas)
        ml.ScalarVisibilityOff()
        realce = any(lote is x for x in (self.lote_selecao, self.lote_preselecao, self.lote_previa))
        lote.linhas_coloridas = not realce and not curvos and len(m.arestas) > 0 and any(na_chave(p, self.cores) for p in prismas)
        if lote.linhas_coloridas:                 # IU.EX2: sem as faces, a cor do elemento; com elas, só o aço, mais escuro
            padrao = cor if self.escuro else cor_aresta
            cores = [self._cor_propria(p) or valor_da_chave(p, self.cores) for p in prismas]
            tabelas = {"cor": [c or padrao for c in cores],
                       "cor_com_faces": [tuple(FATOR_ARESTA_DO_ACO * x for x in c) if c and getattr(p, "cor", None) == COR_ACO else cor_aresta
                                         for c, p in zip(cores, prismas)]}
            do_vertice = np.zeros(len(m.pontos), dtype=np.int64)
            do_vertice[m.triangulos] = m.elemento[:, None]
            da_linha = do_vertice[m.arestas[:, 0]]
            for nome, tabela in tabelas.items():
                rgb = numpy_to_vtk(np.round(np.array(tabela, dtype=np.float64)[da_linha] * 255).astype(np.uint8), deep=True)
                rgb.SetName(nome)
                arestas.GetCellData().AddArray(rgb)
            ml.SetScalarModeToUseCellFieldData()
            ml.SetColorModeToDirectScalars()
        fator, unidades = reference(0.0), reference(0.0)
        vtkMapper.GetResolveCoincidentTopologyLineOffsetParameters(fator, unidades)
        ml.SetRelativeCoincidentTopologyLineOffsetParameters(-float(fator), -float(unidades))   # aresta sem puxão
        linhas = vtkActor()
        linhas.SetMapper(ml)
        linhas.PickableOff()                      # a escolha é pelas faces (IDs por triângulo)
        pl = linhas.GetProperty()
        pl.LightingOff()
        pl.SetColor(*cor_aresta)
        pl.SetLineWidth(largura)
        self.ren.AddActor(solido)
        self.ren.AddActor(linhas)
        lote.solido, lote.linhas, lote.sujo = solido, linhas, False
        lote.cor_aresta = cor_aresta              # o estado do pavimento volta a ela (não à COR_ARESTA fixa)
        lote.cor, lote.opacidades = tuple(cor), (1.0, 1.0)
        self._pintar(lote)
        self._aplicar_corte(lote)

    def _montar_selecao(self) -> None:
        """Mesma geometria do elemento (com furos e aberturas), desenhada na frente pelo deslocamento de
        profundidade do mapper; elemento de pavimento oculto pelo modo não aparece."""
        sel = self.lote_selecao
        sel.prismas = {p.id: p for lote in self.lotes.values() for p in lote.prismas.values()
                       if na_chave(p, self.selecao) and not na_chave(p, self.escondidos) and not self._so_a_linha(p)
                       and self.estados.get(p.pavimento_id, NORMAL) != OCULTO}
        propria = self.cor_conjunto or self.cor_selecao
        cor = propria or (COR_SELECAO_FACE if self.selecao_contorno else COR_SELECAO)
        largura = LARGURA_ARESTA if self.selecao_contorno else LARGURA_ARESTA_SELECAO
        self._montar(sel, cor, largura, tuple(c * 0.45 for c in cor),
                     list(sel.prismas.values()))
        self._montar_contorno_selecao()
        if sel.solido is None:
            return
        sel.solido.PickableOff()       # só realce: o clique vai ao lote do pavimento (o esmaecido não conta, D-27)
        if self.selecao_contorno and propria is None:
            self._tingir_selecao(sel)
        if propria is not None:
            sel.solido.GetProperty().SetAmbient(0.8)      # a cor de seleção própria acesa, quase sem sombra
        for ator in (sel.solido, sel.linhas):
            m = ator.GetMapper()
            m.SetRelativeCoincidentTopologyPolygonOffsetParameters(-2.0, -4.0)
            m.SetRelativeCoincidentTopologyLineOffsetParameters(-2.0, -6.0)

    def _tingir_selecao(self, sel: Lote) -> None:
        """Trimble Connect: a seleção não troca a cor do elemento, tinge para areia (medido: × 1,08 / 1,04 / 0,88); o
        elemento pintado de vermelho continua vermelho, com o contorno ouro."""
        from vtkmodules.util.numpy_support import numpy_to_vtk
        poly = sel.solido.GetMapper().GetInput()
        prismas = list(sel.prismas.values())
        if poly is None or not prismas or sel.celulas is None:
            return
        base = np.array([self._cor_propria(p) or valor_da_chave(p, self.cores, getattr(p, "cor", None) or self._cor_do_tipo(p.tipo))
                         for p in prismas], dtype=np.float64)
        tabela = np.clip(base * np.array(TINTA_SELECAO), 0.0, 1.0)
        rgb = numpy_to_vtk(np.ascontiguousarray(np.round(tabela[sel.celulas] * 255).astype(np.uint8)), deep=True)
        rgb.SetName("cor")
        poly.GetCellData().SetScalars(rgb)
        m = sel.solido.GetMapper()
        m.ScalarVisibilityOn()
        m.SetScalarModeToUseCellData()
        m.SetColorModeToDirectScalars()

    def camada_de_cima(self):
        """Renderer da camada 1, com a câmera da cena: o que vai nele fica por cima de tudo (sem profundidade)."""
        if self.ren_sobre is None and self.janela is not None:
            from vtkmodules.vtkRenderingCore import vtkRenderer
            ren = vtkRenderer()
            ren.SetLayer(1)
            ren.InteractiveOff()
            ren.SetActiveCamera(self.ren.GetActiveCamera())
            self.janela.SetNumberOfLayers(max(2, self.janela.GetNumberOfLayers()))
            self.janela.AddRenderer(ren)
            self.ren_sobre = ren
        return self.ren_sobre

    def _montar_contorno_selecao(self) -> None:
        """G.2: silhueta da seleção (muda com a câmera) em amarelo-ouro, na camada de cima: aparece através dos
        elementos da frente, como no Trimble Connect. Só com `selecao_contorno`."""
        if self.ren_sobre is not None:
            for ator in (self._contorno_selecao, self._brilho_selecao):
                if ator is not None:
                    self.ren_sobre.RemoveActor(ator)
        self._contorno_selecao = self._brilho_selecao = None
        sel = self.lote_selecao
        if not self.selecao_contorno or sel.solido is None or self.camada_de_cima() is None:
            return
        from vtkmodules.vtkFiltersHybrid import vtkPolyDataSilhouette
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        silhueta = vtkPolyDataSilhouette()
        entrada = sel.solido.GetMapper().GetInput()
        if any(getattr(p, "vertices", ()) for p in sel.prismas.values()):
            # K.9d4: a malha recortada no encontro com a viga (escada) vem com os vértices repetidos por triângulo; sem
            # juntá-los toda aresta de triângulo é borda e o contorno vira uma mancha
            from vtkmodules.vtkFiltersCore import vtkCleanPolyData
            juntos = vtkCleanPolyData()
            juntos.SetInputData(entrada)
            juntos.ToleranceIsAbsoluteOn()
            juntos.SetAbsoluteTolerance(1e-4)
            silhueta.SetInputConnection(juntos.GetOutputPort())
        else:
            silhueta.SetInputData(entrada)
        silhueta.SetCamera(self.ren.GetActiveCamera())
        silhueta.SetEnableFeatureAngle(0)          # só a silhueta e as bordas, sem as arestas de dentro
        silhueta.BorderEdgesOn()

        def camada(cor, largura, opacidade):
            m = vtkPolyDataMapper()
            m.SetInputConnection(silhueta.GetOutputPort())
            m.ScalarVisibilityOff()
            for plano in self._planos:
                m.AddClippingPlane(plano)
            ator = vtkActor()
            ator.SetMapper(m)
            ator.PickableOff()
            pr = ator.GetProperty()
            pr.LightingOff()
            pr.SetColor(*cor)
            pr.SetOpacity(opacidade)
            pr.SetLineWidth(largura)
            pr.RenderLinesAsTubesOff()
            # quinas redondas: um ponto do mesmo diâmetro em cada vértice da linha
            pr.VertexVisibilityOn()
            pr.SetVertexColor(*cor)
            pr.SetPointSize(largura)
            pr.RenderPointsAsSpheresOn()
            return ator
        if self.aparencia_trimble:
            self._brilho_selecao = camada(self.cor_conjunto or COR_BRILHO_SELECAO, LARGURA_BRILHO_SELECAO, OPACIDADE_BRILHO_SELECAO)
            self.ren_sobre.AddActor(self._brilho_selecao)
        ator = camada(self.cor_conjunto or COR_SELECAO_CONTORNO, LARGURA_SELECAO_CONTORNO, 1.0)
        self.ren_sobre.AddActor(ator)
        self._contorno_selecao = ator

    def _montar_transparente(self) -> None:
        """Elementos transparentes dos pavimentos normais, num lote só (no esmaecido ficam no lote do pavimento)."""
        filtro = self.filtro_transparente or (lambda _p: True)
        todos = [p for lote in self.lotes.values() for p in lote.prismas.values()
                 if self._transparente(p) and not na_chave(p, self.escondidos) and not self._so_a_linha(p)
                 and self.estados.get(p.pavimento_id, NORMAL) == NORMAL and filtro(p)]
        # modo fantasma (fatia 2, 28/11/2026): os escondidos dos pavimentos normais entram no contexto, fora do clique
        fora = TIPOS_FORA_DO_TRIMBLE if self.aparencia_trimble else ()
        fantasmas = ([p for lote in self.lotes.values() for p in lote.prismas.values()
                      if na_chave(p, self.escondidos) and p.tipo not in fora and not self._so_a_linha(p)
                      and self.estados.get(p.pavimento_id, NORMAL) == NORMAL] if self.fantasma else [])
        if self.apagados:                      # R.12: os sem cor no mapa, no mesmo vulto
            fantasmas += [p for p in todos if na_chave(p, self.apagados) and p.tipo not in fora]
            todos = [p for p in todos if not na_chave(p, self.apagados)]
        # os tipos sem escolha (o concreto translúcido do 3D da armadura, 27/11/2026) vão num lote à parte, fora do
        # clique: a barra dentro do concreto é escolhida através dele
        for lote, prismas in ((self.lote_transparente, [p for p in todos if not self._sem_escolha(p.tipo)]),
                              (self.lote_contexto, [p for p in todos if self._sem_escolha(p.tipo)]
                               + fantasmas)):
            lote.prismas = {p.id: p for p in prismas}
            self._montar(lote, COR_PADRAO, prismas=prismas)
            if lote.solido is not None:
                lote.cor_aresta = COR_ARESTA_ESMAECIDA
                if lote is self.lote_transparente and self.cor_aresta_transparente is not None:
                    lote.cor_aresta = self.cor_aresta_transparente
                    lote.opacidades = (1.0, self.opacidade_aresta_transparente)
                if lote is self.lote_contexto:
                    lote.solido.PickableOff()
                    if fantasmas:               # fantasma do Trimble: só um vulto, com a aresta também apagada
                        lote.opacidades = (1.0, OPACIDADE_ARESTA_FANTASMA)
                self._pintar(lote)

    def _realfar_transparentes(self) -> None:
        """VE.5: refaz só o canal alfa da cor por triângulo dos lotes transparentes, com a opacidade de agora de cada
        elemento (`_alfa`): os mesmos bytes que `_montar` daria (round(alfa·255)), sem refazer as malhas. Lote sem a
        cor por triângulo (não deveria haver): refaz tudo, como antes."""
        from vtkmodules.util.numpy_support import vtk_to_numpy
        for lote in (self.lote_transparente, self.lote_contexto):
            if lote.solido is None or lote.celulas is None:
                continue
            poly = lote.solido.GetMapper().GetInput()
            rgb = poly.GetCellData().GetScalars() if poly is not None else None
            if rgb is None or rgb.GetNumberOfComponents() != 4:
                self._montar_transparente()
                return
            prismas = list(lote.prismas.values())
            if len(prismas) != len(lote.elementos):      # ids repetidos: a ordem da malha não é a do dicionário
                self._montar_transparente()
                return
            alfa = np.array([self._alfa(p) for p in prismas], dtype=np.float64)
            vtk_to_numpy(rgb)[:, 3] = np.round(alfa[lote.celulas] * 255).astype(np.uint8)
            rgb.Modified()
            poly.Modified()

    def _sem_escolha(self, tipo: str) -> bool:
        return tipo == PECA_SOLTA or tipo in self.tipos_sem_escolha              # AS.2g: a peça solta não é elemento

    def _aplicar_estado(self, lote: Lote) -> None:
        if lote.solido is None:
            return
        estado = self.estados.get(lote.chave[0], NORMAL)
        lote.linhas.SetVisibility(estado != OCULTO and not lote.longe)
        esmaecido = estado == ESMAECIDO
        # D-27: o esmaecido é contexto, o clique passa por ele; os tipos sem escolha também
        lote.solido.SetPickable(not esmaecido and not self._sem_escolha(lote.chave[1]))
        lote.opacidades = ((OPACIDADE_ESMAECIDA if esmaecido else self.estilo.opacidade(lote.chave[1]))
                           * self.opacidade_modelos,
                           OPACIDADE_ARESTA_NO_MAPA if self.no_mapa and lote.chave[1] == TIPO_DA_BARRA else 1.0)
        self._pintar(lote)

    def _parafusos_de_longe(self) -> None:
        """MET.22f: a cada quadro, tira os parafusos que ficariam menores que um ponto da tela. Numa obra com 4.700 deles são 9 em cada 10
        triângulos da vista inteira."""
        lotes = [x for x in self.lotes.values() if x.chave[1] == TIPO_DOS_PARAFUSOS and x.solido is not None]
        if not lotes:
            return
        cam = self.ren.GetActiveCamera()
        olho = np.asarray(cam.GetPosition(), dtype=np.float64)
        altura = max(1, self.ren.GetSize()[1])
        for x in lotes:
            c = np.asarray(x.solido.GetBounds(), dtype=np.float64)
            distancia = float(np.linalg.norm(np.maximum(np.maximum(c[::2] - olho, olho - c[1::2]), 0.0)))
            alcance = 2 * cam.GetParallelScale() if cam.GetParallelProjection() else 2 * distancia * math.tan(math.radians(cam.GetViewAngle()) / 2)
            longe = self.exibicao != SO_LIGACOES and alcance / altura > CABECA_DO_PARAFUSO
            if longe != x.longe:
                x.longe = longe
                self._aplicar_estado(x)

    def _cor_propria(self, p) -> tuple | None:
        """A de `cor_propria`; no mapa por lote a chapa perde a dela, porque sai da fábrica com a peça (os parafusos e o grout, não)."""
        if self.chapas_no_mapa and p.tipo == TIPO_CHAPA and not p.id.endswith(":grout") and na_chave(p, self.cores):
            return None
        return cor_propria(p)

    def definir_no_mapa(self, ligado: bool, chapas: bool = False) -> None:
        if chapas != self.chapas_no_mapa:
            self.chapas_no_mapa = chapas
            for lote in self.lotes.values():
                lote.sujo = lote.sujo or lote.chave[1] == TIPO_CHAPA
            self._transparente_sujo = self._selecao_suja = True
        if ligado != self.no_mapa:
            self.no_mapa = ligado
            for lote in self.lotes.values():
                self._aplicar_estado(lote)

    def _aplicar_corte(self, lote: Lote) -> None:
        for ator in (lote.solido, lote.linhas):
            if ator is None:
                continue
            mapper = ator.GetMapper()
            mapper.RemoveAllClippingPlanes()
            for plano in self._planos:
                mapper.AddClippingPlane(plano)

    # --- seção cortada (I.6c, VIS-06) -----------------------------------------------------------
    def _textura_corte(self):
        """Ladrilho da hachura como textura repetida; None sem hachura (só a cor de preenchimento)."""
        est = self.estilo.corte
        if est.hachura == "Sem hachura":
            return None
        if self._textura is None:
            from vtkmodules.util.numpy_support import numpy_to_vtk
            from vtkmodules.vtkCommonDataModel import vtkImageData
            from vtkmodules.vtkRenderingCore import vtkTexture
            img = hachura.imagem(est.hachura, est.preenchimento, est.cor_hachura)
            dados = vtkImageData()
            dados.SetDimensions(img.shape[1], img.shape[0], 1)
            cores = numpy_to_vtk(np.ascontiguousarray(img.reshape(-1, 3)), deep=True)
            cores.SetName("hachura")
            dados.GetPointData().SetScalars(cores)
            tex = vtkTexture()
            tex.SetInputData(dados)
            tex.RepeatOn()
            tex.InterpolateOn()
            tex.MipmapOn()
            self._textura = tex
        return self._textura

    def _corte_de_frente(self) -> None:
        """Só a seção cortada voltada para a câmera (pedido de 27/11/2026, linhas fantasmas): a face cortada de costas
        fica atrás do próprio sólido e nunca aparece, mas o preenchimento e o contorno dela vazavam pela borda da
        laje, como traços (os dentes das nervuras) e linha dupla. Refeito a cada quadro, porque depende da câmera."""
        if not self.lotes_corte:
            return
        cam = self.ren.GetActiveCamera()
        olho = np.asarray(cam.GetPosition(), dtype=np.float64)
        direcao = np.asarray(cam.GetDirectionOfProjection(), dtype=np.float64)
        for lote in self.lotes_corte:
            if lote.plano is None or lote.solido is None:
                continue
            normal = np.asarray(lote.plano.normal, dtype=np.float64)
            # a normal aponta para o lado mantido: a face cortada olha para −normal, e é vista quando a câmera
            # está do lado removido (perspectiva) ou olha no sentido da normal (paralela)
            if cam.GetParallelProjection():
                frente = float(direcao @ normal) > 0.0
            else:
                frente = float((np.asarray(lote.plano.ponto, dtype=np.float64) - olho) @ normal) > 0.0
            lote.solido.SetVisibility(frente)
            # estilo Trimble (28/11/2026, Eng. Rodrigo: «todas as arestas em contato com a caixa recebem o destaque
            # verde»): o contorno do corte de trás também aparece onde não fica atrás do próprio sólido (a aresta da
            # face lateral que encosta na caixa); só a face cheia de trás some
            linhas = frente or (self.aparencia_trimble and isinstance(self.corte, CaixaCorte))
            lote.linhas.SetVisibility(linhas and self.estilo.corte.contorno)
            for ator in (lote.halo, lote.brilho):
                if ator is not None:
                    ator.SetVisibility(linhas and self.estilo.corte.contorno)

    def _montar_arestas_caixa(self) -> None:
        """As 12 arestas da caixa de corte, como o Trimble mostra a caixa concluída (estilo Trimble só)."""
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        if self._arestas_caixa is not None:
            self.ren.RemoveActor(self._arestas_caixa)
            self._arestas_caixa = None
        if not (self.aparencia_trimble and isinstance(self.corte, CaixaCorte)):
            return
        pts = np.array(self.corte.cantos(), dtype=np.float64)        # índice i + 2j + 4k (também a caixa livre)
        # índice = x + 2y + 4z: arestas em x, em y e em z
        arestas = [(i, i + 1) for i in (0, 2, 4, 6)] + [(i, i + 2) for i in (0, 1, 4, 5)] + [(i, i + 4) for i in range(4)]
        ml = vtkPolyDataMapper()
        ml.SetInputData(_poly(pts, np.asarray(arestas, dtype=np.int64), "lines"))
        ml.ScalarVisibilityOff()
        ator = vtkActor()
        ator.SetMapper(ml)
        ator.PickableOff()
        pr = ator.GetProperty()
        pr.LightingOff()
        pr.SetColor(*COR_ARESTA_CAIXA_TRIMBLE)
        pr.SetLineWidth(LARGURA_ARESTA_CAIXA_TRIMBLE)
        self.ren.AddActor(ator)
        self._arestas_caixa = ator

    @staticmethod
    def _atravessa(prisma, plano) -> bool:
        """A caixa envolvente do prisma tem cantos dos dois lados do plano (filtro antes da malha)."""
        xy = np.asarray(prisma.contorno, dtype=np.float64)
        cantos = np.array([(x, y, z) for x in (xy[:, 0].min(), xy[:, 0].max()) for y in (xy[:, 1].min(), xy[:, 1].max())
                           for z in (prisma.z0, prisma.z1)])
        d = (cantos - np.asarray(plano.ponto)) @ np.asarray(plano.normal, dtype=np.float64)
        return d.min() < 0.0 < d.max()

    def _montar_corte(self) -> None:
        """Um lote por plano do corte: a seção cheia dos elementos opacos dos pavimentos normais, com a hachura do
        estilo, recortada pelos outros planos (na caixa, cada face só mostra o que está dentro das outras cinco).
        A seção escolhe o elemento no clique, como a face dele."""
        from vtkmodules.util.numpy_support import numpy_to_vtk
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        for lote in self.lotes_corte:
            self._tirar(lote)
        self.lotes_corte = []
        self._montar_arestas_caixa()
        planos = planos_do_corte(self.corte)
        if not planos:
            return
        # só os opacos: tipo com transparência pelo estilo e elemento transparente mostram só o corte (D-29)
        # as peças do IFC (AS.2g) são cortadas sem a face cheia: a parede delas tem poucos milímetros
        prismas = [p for lote in self.lotes.values() if self.estados.get(lote.chave[0], NORMAL) == NORMAL and lote.chave[1] != PECA_SOLTA
                   and self.estilo.opacidade(lote.chave[1]) >= 1.0 and pintura(self.exibicao, lote.chave[1])[0] >= 1.0
                   for p in self._desenhados(lote)]
        est = self.estilo.corte
        # caixa de corte no estilo Trimble (28/11/2026, comparação na mesma escala de tm-62): a seção é cheia e lisa,
        # sem hachura; o plano de corte segue com a hachura do estilo
        lisa = self.aparencia_trimble and est.cor_contorno is None and isinstance(self.corte, CaixaCorte)
        textura = None if lisa else self._textura_corte()
        escala = est.espacamento * hachura.periodo(est.hachura)
        for k, plano in enumerate(planos):
            cortados = [p for p in prismas if self._atravessa(p, plano)]
            if not cortados:
                continue
            m = malha_de_prismas(cortados)
            secoes = secoes_da_malha(m.pontos, m.triangulos, m.elemento, plano.ponto, plano.normal)
            if not secoes:
                continue
            u, v, _n = base_do_plano(plano.normal)
            origem = np.asarray(plano.ponto, dtype=np.float64)
            pts, tris, uvs, celulas, linhas_pts, linhas = [], [], [], [], [], []
            base = base_linhas = 0
            for sec in secoes:
                pts.append(sec.pontos)
                uvs.append(sec.uv)
                tris.append(sec.triangulos + base)
                celulas += [sec.prisma] * len(sec.triangulos)
                base += len(sec.pontos)
                for anel in (sec.contorno, *sec.furos):
                    a = np.asarray(anel, dtype=np.float64)
                    linhas_pts.append(origem + a[:, :1] * u + a[:, 1:] * v)
                    n = len(a)
                    linhas += [(base_linhas + i, base_linhas + (i + 1) % n) for i in range(n)]
                    base_linhas += n
            lote = Lote(("", f"corte{k}"), sujo=False)
            lote.elementos = [p.elemento_id for p in cortados]
            lote.pecas = [peca_de(p) for p in cortados]
            lote.celulas = np.asarray(celulas, dtype=np.int64)
            poly = _poly(np.concatenate(pts), np.concatenate(tris), "polys")
            tc = numpy_to_vtk(np.ascontiguousarray(np.concatenate(uvs) / escala), deep=True)
            tc.SetName("TCoords")
            poly.GetPointData().SetTCoords(tc)
            ms = vtkPolyDataMapper()
            ms.SetInputData(poly)
            ms.ScalarVisibilityOff()
            cap = vtkActor()
            cap.SetMapper(ms)
            pr = cap.GetProperty()
            pr.LightingOff()                        # cor chapada, como o preenchimento de um desenho
            if textura is not None:
                pr.SetColor(1.0, 1.0, 1.0)
                cap.SetTexture(textura)
            else:
                pr.SetColor(*est.preenchimento)
            ml = vtkPolyDataMapper()
            ml.SetInputData(_poly(np.concatenate(linhas_pts), np.asarray(linhas, dtype=np.int64), "lines"))
            ml.ScalarVisibilityOff()
            contorno = vtkActor()
            contorno.SetMapper(ml)
            contorno.PickableOff()
            pl = contorno.GetProperty()
            pl.LightingOff()
            if self.aparencia_trimble and est.cor_contorno is None:
                pl.SetColor(*COR_CONTORNO_CORTE_TRIMBLE)      # o que a caixa corta, em verde-água (tm-62)
            else:
                pl.SetColor(*(est.cor_contorno if est.cor_contorno is not None else COR_ARESTA))
            pl.SetLineWidth(LARGURA_CONTORNO_CORTE if est.cor_contorno is None else LARGURA_CONTORNO_CORTE + 1.0)
            contorno.SetVisibility(est.contorno)
            atores = [cap, contorno]
            halo = brilho = None
            if self.aparencia_trimble and est.cor_contorno is None:
                # o brilho «tipo neon» do Trimble (28/11/2026, perfil da linha em tm-62): núcleo verde-água de 2 px
                # com um degradê claro, verde-menta, que clareia o fundo e o concreto junto da linha
                def camada(cor, opacidade, largura):
                    ator = vtkActor()
                    mh = vtkPolyDataMapper()
                    mh.SetInputData(ml.GetInput())
                    mh.ScalarVisibilityOff()
                    mh.SetRelativeCoincidentTopologyLineOffsetParameters(0.0, RECUO_BRILHO_CORTE_TRIMBLE)
                    ator.SetMapper(mh)
                    ator.PickableOff()
                    ph = ator.GetProperty()
                    ph.LightingOff()
                    ph.SetColor(*cor)
                    ph.SetOpacity(opacidade)
                    ph.SetLineWidth(largura)
                    ator.SetVisibility(est.contorno)
                    return ator
                halo = camada(COR_HALO_CORTE_TRIMBLE, OPACIDADE_HALO_CORTE_TRIMBLE, LARGURA_HALO_CORTE_TRIMBLE)
                brilho = camada(COR_BRILHO_CORTE_TRIMBLE, OPACIDADE_BRILHO_CORTE_TRIMBLE, LARGURA_BRILHO_CORTE_TRIMBLE)
                atores[1:1] = [halo, brilho]
            for ator in atores:
                mapper = ator.GetMapper()
                for j, vp in enumerate(self._planos):
                    if j != k:                      # o próprio plano cortaria a seção, que está nele
                        mapper.AddClippingPlane(vp)
                self.ren.AddActor(ator)
            lote.solido, lote.linhas, lote.plano, lote.halo, lote.brilho = cap, contorno, plano, halo, brilho
            self.lotes_corte.append(lote)
        self._corte_de_frente()
