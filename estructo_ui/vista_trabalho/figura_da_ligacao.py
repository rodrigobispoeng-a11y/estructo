"""A figura de um modelo da biblioteca de ligações (MET.38): a ligação montada pela macro num exemplo pequeno, em 3D, com o número de cada clique.
Nas escadas (AS.11b), os números ficam nos pontos que se marcam numa vista de lado; no guarda-corpo, na peça em que se clica.

As de fábrica se gravam por `tools/figuras_das_ligacoes.py`; a do padrão do usuário se desenha quando ele o salva.
"""
from __future__ import annotations

import math

from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import perfis_metalicos as pf

LARGURA, ALTURA, VEZES = 132, 96, 3                       # px na tela; o arquivo tem três vezes, para a tela ampliada
H, W, L = "W 200 × 46,1", "W 310 × 38,7", 'L 2.1/2" × 1/4"'
DE_COSTAS, EM_U = '2L 3" × 1/4" (6,3 mm)', '2L 2.1/2" × 1/4" em U (144 mm)'
TUBO, TUBINHO = "TQ 150 × 6,30", "TQ 80 × 4,75"
LARGO = "W 250 × 73,0"                                    # o pilar das ligações na alma e das de quatro colunas de parafusos
RECEBE, CHEGA, CHAPA, PARAFUSO, SOLDA, ARESTA = "#8DA2B8", "#6FB9B2", "#E9A93A", "#2F3A48", "#C62828", "#2B3543"
PAREDE, MADEIRA = "#D5DAE0", "#B07A4A"
ESCADA_DO_GUARDA_CORPO, LARGURA_DA_ESCADA = ct.POR_ID["escada-reta"], 1.0
MARCA, NO_MARCA = "#1E7F78", "#FFFFFF"


def _pela_alma(m: ct.Modelo) -> bool:
    """O modelo só existe na viga que chega à alma do pilar."""
    return m.passos[0].aceita == ct.PILAR and any(m.valores.get(c) for c in ("travas", "dentro", "atras", "nas_mesas"))


NO_BANZO_U = ("no-banzo-u", "no-banzo-u-abas")


def _barras(m: ct.Modelo) -> list[tuple]:
    """(início, fim, perfil, função) das peças do exemplo, na ordem dos cliques."""
    de_pe, viga = ((0, 0, 0), (0, 0, 2.4), LARGO if _pela_alma(m) or m.valores.get("colunas") == "4" else H, "Pilar"), ((0, 0, 1.2), (1.6, 0, 1.2), W, "Viga")
    if m.categoria == ct.BASES:
        return [de_pe]
    if m.tipo == lm.JOELHO:
        return [((0, 0, 0), (0, 0, 2.4), W, "Pilar"), ((0, 0, 2.4), (3.0, 0, 2.7), W, "Viga de cobertura")]
    if m.tipo == lm.CUMEEIRA:
        return [((0, 0, 1.0), (3.0, 0, 1.4), W, "Viga de cobertura"), ((6.0, 0, 1.0), (3.0, 0, 1.4), W, "Viga de cobertura")]
    if m.tipo in lm.DE_EMENDA:
        return [((-1.6, 0, 1.2), (0, 0, 1.2), W, "Viga"), ((0, 0, 1.2), (1.6, 0, 1.2), W, "Viga")]
    if m.tipo == lm.TAMPA:
        return [((0, 0, 0), (0, 0, 1.2 if m.valores.get("ponta") != lm.NAS_DUAS_PONTAS else 0.5), TUBO, "Pilar")]
    if m.tipo == lm.DUAS and m.passos[0].aceita == ct.VIGA:
        return [((0, -1.2, 1.2), (0, 1.2, 1.2), "W 410 × 38,8", "Viga"), viga, ((0, 0, 1.2), (-1.6, 0, 1.2), W, "Viga")]
    if m.tipo == lm.DUAS:
        return [((0, 0, 0), (0, 0, 2.4), TUBO if m.valores.get("atravessa") else H, "Pilar"), viga, ((0, 0, 1.2), (-1.6, 0, 1.2), W, "Viga")]
    if m.id in NO_BANZO_U:
        dupla = '2L 2" × 1/4" (9,5 mm)' if m.id == "no-banzo-u" else pf.em_u('L 2" × 1/4"', 190.5)
        return [((-1.5, 0, 1.2), (1.5, 0, 1.2), "U 200 × 75 × 4,75", "Banzo inferior"), ((0, 0, 1.2), (0, 0, 2.4), dupla, "Montante"), ((0, 0, 1.2), (-1.5, 0, 2.2), dupla, "Diagonal")]
    if m.tipo == lm.NO and "tubo" in m.valores:
        return [de_pe, ((0, 0, 1.2), (1.8, 0, 2.6), TUBINHO, "Diagonal"), ((0, 0, 1.2), (1.8, 0, -0.2), TUBINHO, "Diagonal")]
    if m.tipo == lm.NO:
        return [de_pe, ((0, 0, 1.2), (1.5, 0, 2.4), L, "Diagonal"), ((0, 0, 1.2), (1.5, 0, 0.0), L, "Diagonal")][:2 if m.id == "no-uma" else 3]
    if m.tipo == lm.CRUZAMENTO:
        return [((-1.5, 0, 0.2), (1.5, 0, 2.2), L, "Diagonal"), ((1.5, 0, 0.2), (-1.5, 0, 2.2), L, "Diagonal")]
    if m.tipo == lm.EM_VOLTA:
        return [((0, 0, 1.0), (0, 0, 2.4), H, "Pilar"), viga, ((0, 0, 1.2), (0, -1.6, 1.2), W, "Viga"), ((0, 0, 1.2), (1.5, -1.5, 1.2), L, "Contraventamento")]
    if m.id == "travejamento-dois-perfis":
        return [((-0.65, y, 1.2), (0.65, y, 1.2), 'U 6" × 12,20', "Viga", giro) for y, giro in ((-0.10, math.pi), (0.10, 0.0))]
    if m.tipo == lm.TRAVEJAMENTO:
        return [((-0.45, 0, 1.2), (0.45, 0, 1.2), EM_U if m.id == "travejamento-em-u" else DE_COSTAS, "Diagonal")]
    if m.tipo == lm.ENRIJECEDORES:
        return [((-1.2, 0, 1.2), (1.2, 0, 1.2), W, "Viga")]
    if m.tipo == lm.SOBRE and m.passos[0].aceita == ct.PILAR:
        return [((0, 0, 0), (0, 0, 1.2), H, "Pilar"), ((-1.2, 0, 1.2 + 0.155 + 0.0125), (1.2, 0, 1.2 + 0.155 + 0.0125), W, "Viga")]
    if m.tipo == lm.SOBRE:
        return [((0, -1.2, 1.2), (0, 1.2, 1.2), W, "Viga"), ((-1.2, 0, 1.51), (1.2, 0, 1.51), W, "Viga")]
    if m.passos[0].aceita == ct.VIGA:
        return [((0, -1.2, 1.2), (0, 1.2, 1.2), "W 410 × 38,8", "Viga"), ((0, 0, 1.2), (1.6, 0, 1.2), W, "Viga")]
    return [de_pe, viga]


def pontos_da_escada(m: ct.Modelo) -> tuple:
    """Os dois pontos marcados: o pé e o topo da escada do exemplo. No guarda-corpo, o da peça em que se clica."""
    if m.tipo == cj.GUARDA_CORPO:
        return ((1.05, -LARGURA_DA_ESCADA / 2, 0.62),) if m.parametros()["fechar"] == cj.TRAVESSAS_ else ((-0.9, 0.0, 0.0),)
    if m.tipo == cj.MARINHEIRO:
        return (0.0, 0.0, 0.0), (0.0, 0.0, 3.3)
    if m.tipo == cj.HELICOIDAL:
        return (0.0, 0.0, 0.0), (0.0, 0.0, 2.4)
    if m.tipo == cj.ESCADA_LU:
        return (0.0, 0.0, 0.0), (1.9, 0.0, 2.1 if m.parametros()["lances"] == cj.DOIS_LANCES else 3.15)
    if m.tipo == cj.ESCADA_CENTRAL:
        return (0.0, 0.0, 0.0), (2.1, 0.0, 1.44)                                      # espelhos de 18 cm: o primeiro degrau passa por cima da placa do pé
    if m.parametros()["patamares"] == "1":
        return (0.0, 0.0, 0.0), (4.4, 0.0, 2.2)
    return (0.0, 0.0, 0.0), (2.1, 0.0, 1.4)


def _barras_da_escada(m: ct.Modelo) -> list[tuple]:
    """O que segura a escada: a viga em que ela chega ou o pilar atrás dela. No guarda-corpo, a viga dele, que na da escada é a de cima."""
    if m.tipo == cj.GUARDA_CORPO:
        return _barras_da_escada(ESCADA_DO_GUARDA_CORPO) if m.parametros()["fechar"] == cj.TRAVESSAS_ else [((-1.3, 0.0, 0.0), (1.3, 0.0, 0.0), W, "Viga")]
    _pe, (x, _y, z) = pontos_da_escada(m)
    if m.tipo == cj.ESCADA_LU:
        from estructo.modelo import macros_escada_giro as eg
        s = eg.resolver(_escada(m), m.parametros()).lances[-1]
        meio = s.O + (s.L + 0.0825) * s.d + (s.H - 0.155) * eg.Z                 # a face da mesa no topo do segundo lance
        return [(tuple(meio - 0.95 * s.w), tuple(meio + 0.95 * s.w), W, "Viga")]
    if m.tipo in (cj.ESCADA, cj.ESCADA_CENTRAL):
        eixo = z - 0.155
        return [((x, -0.95, eixo), (x, 0.95, eixo), W, "Viga")]
    if m.tipo == cj.MARINHEIRO and m.parametros()["fixacao"] == cj.NO_PERFIL:
        return [((-0.10, 0.0, 0.0), (-0.10, 0.0, z + 0.2), H, "Pilar")]
    return []


def _escada(m: ct.Modelo, nome: str = ""):
    return cj.ConjuntoMetalico(nome, m.tipo, list(pontos_da_escada(m)), (1.0, 0.0, 0.0), (0.0, -1.0, 0.0), [], {**m.parametros(), "subida": cj.ATE_O_PONTO})


def _parede(m: ct.Modelo) -> list:
    """A parede atrás da escada marinheiro."""
    from estructo.geometria.solidos import Prisma
    if m.tipo != cj.MARINHEIRO or m.parametros()["fixacao"] != cj.NA_PAREDE:
        return []
    return [Prisma("parede", "parede", "Viga", "", 1, ((-0.15, -0.75), (0.0, -0.75), (0.0, 0.75), (-0.15, 0.75)), z0=0.0, z1=pontos_da_escada(m)[1][2])]


def exemplo(m: ct.Modelo):
    """(edifício metálico só com as peças do exemplo, os ids delas na ordem dos cliques)."""
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
    from estructo.modelo import pre_moldado as pm
    e = Edificio(nome="Exemplo", uso="Residencial", tipo_estrutura=pm.METALICA, pavimentos=[Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    adicionar_edificio(projeto, e)
    for k, (a, b, perfil, funcao, *giro) in enumerate(_barras_da_escada(m) if m.da_estrutura else _barras(m), 1):
        x = bm.BarraMetalica(f"B{k}", inicio=tuple(map(float, a)), fim=tuple(map(float, b)), perfil=perfil, funcao=funcao, angulo=giro[0] if giro else 0.0)
        if funcao == "Pilar":
            x.angulo = bm.giro_para(x.inicio, x.fim, (0.0, 1.0, 0.0) if _pela_alma(m) else (1.0, 0.0, 0.0))
        if m.id in NO_BANZO_U and funcao != "Diagonal":         # o U aberto para cima e as costas das cantoneiras no plano da treliça
            x.angulo = bm.giro_para(x.inicio, x.fim, (0.0, -1.0, 0.0) if k == 1 else (1.0, 0.0, 0.0))
        e.barras_metalicas.append(x)
    if m.tipo == cj.GUARDA_CORPO and m.parametros()["fechar"] == cj.TRAVESSAS_:
        from estructo.modelo import comandos as cm
        cm.Historico(projeto).executar(cj.lancar(e, _escada(ESCADA_DO_GUARDA_CORPO, "ES1")))
        return projeto, e, [e.conjuntos_metalicos[0].barras["LD1"]]
    return projeto, e, [x.id for x in e.barras_metalicas]


def ligar(m: ct.Modelo):
    """O exemplo com a ligação criada."""
    from estructo.aplicacoes import ligar_pecas as lp
    from estructo.modelo import comandos as cm
    projeto, e, ids = exemplo(m)
    if m.tipo == cj.GUARDA_CORPO:
        cm.Historico(projeto).executar(cj.lancar(e, cj.ConjuntoMetalico(cj.proximo_nome(e, m.tipo), m.tipo, [], (1.0, 0.0, 0.0), (0.0, -1.0, 0.0), ids, m.parametros())))
        return e, ids
    if m.por_pontos:
        cm.Historico(projeto).executar(cj.lancar(e, _escada(m, cj.proximo_nome(e, m.tipo))))
        return e, ids
    novas = lp.candidatas(e, m.tipo, ids, m.parametros())
    cm.Historico(projeto).executar(lm.lancar(e, novas))
    return e, ids


def _de_um_lado(m: ct.Modelo) -> bool:
    """A chapa está só do lado +y da alma."""
    return m.tipo in (lm.SIMPLES, lm.CANTONEIRAS, lm.ENRIJECEDORES) and m.parametros()["lado"] == lm.UM_LADO


def _olhar(m: ct.Modelo) -> tuple[tuple, float]:
    """(direção de quem olha, meia altura do quadro em metros)."""
    if m.tipo == cj.MARINHEIRO:
        return (1.0, -0.9, 0.30), 2.32
    if m.tipo == cj.HELICOIDAL:
        return (0.45, -1.0, 0.42), 1.95
    if m.tipo == cj.ESCADA_LU:
        if m.parametros()["lances"] == cj.TRES_LANCES:
            return (-0.50, -1.0, 0.75), 2.78
        return (-0.50, -1.0, 0.75), 2.22 if m.parametros()["forma"] == cj.EM_L else 1.98
    if m.tipo == cj.ESCADA_CENTRAL:
        return (-0.75, -1.0, -0.22), 1.05                                             # um pouco por baixo: a longarina fica atrás dos degraus
    if m.tipo == cj.GUARDA_CORPO:
        return (-0.50, -1.0, 0.50), 1.72 if m.parametros()["fechar"] == cj.TRAVESSAS_ else 1.02
    if m.tipo == cj.ESCADA:
        return (-0.50, -1.0, 0.62), 1.78 if m.parametros()["patamares"] == "1" else 0.62 if m.parametros()["prender"] == cj.SOLDADO else 1.10
    if m.id == "base-graute":
        return (0.35, -1.0, 2.2), 0.26
    if m.categoria == ct.BASES and m.valores.get("barra", lm.SEM_BARRA) != lm.SEM_BARRA:
        return (0.75, -1.0, -0.55), 0.42
    if m.categoria == ct.BASES:
        return (0.75, -1.0, 0.45), 0.50
    if _pela_alma(m):                                        # de frente para a alma, entre as mesas; com chapas atrás, pelas costas
        return ((-1.0, -0.42, 0.55) if m.valores.get("atras") else (1.0, 0.5 if m.tipo == lm.SIMPLES else -0.5, 0.45)), 0.36
    if m.valores.get("atras"):
        return (-0.6, 1.0, 0.40), 0.36
    if m.id in ("no-soldado-retangular", "no-tubo-rasgada"):
        return (0.25, 1.0, 0.18), 0.36
    if m.tipo == lm.TAMPA:
        return (0.75, -1.0, 0.75), 0.36 if m.id == "tampa-duas" else 0.20
    if m.tipo == lm.TRAVEJAMENTO:
        return (0.55, -1.0, -0.45 if "costas" in m.id else -0.80 if m.id == "travejamento-em-u" else 0.70), 0.36 if m.id == "travejamento-dois-perfis" else 0.27
    if m.tipo == lm.DUAS:
        return (0.45, 1.0, 0.62 if m.id == "duas-vigas-viga" else 0.42), 0.36
    if _de_um_lado(m):
        return ((0.55, 1.0, 0.50), 0.36) if m.tipo == lm.ENRIJECEDORES else ((0.85, 1.0, 0.42), 0.34)
    if m.id in NO_BANZO_U:                                   # por cima da mesa da frente
        return (0.30, -1.0, 0.62), 0.36
    if m.tipo == lm.NO:
        return (0.25, -1.0, 0.18), 0.36
    if m.tipo == lm.CRUZAMENTO:
        return (0.25, -1.0, 0.18), 0.30
    if m.tipo == lm.EM_VOLTA:
        return (0.55, -1.0, 1.30), 0.38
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
    antes = {i for c in e.conjuntos_metalicos[:-1] for i in c.criadas.values()}                 # a escada em que o guarda-corpo se apoia
    if m.da_estrutura:
        novas = e.conjuntos_metalicos[-1].barras.values()
        grupos = [(solidos_do_elemento(e, b.id), CHEGA if b.id in novas else RECEBE) for b in e.barras_metalicas]
    else:
        grupos = [(solidos_do_elemento(e, i), RECEBE if k == 0 and len(ids) > 1 else CHEGA) for k, i in enumerate(ids)]
    grupos += [(solidos_do_elemento(e, c.id), RECEBE if c.id in antes else MADEIRA if c.madeira else CHAPA) for c in e.chapas_metalicas]
    grupos += [(solidos_dos_parafusos(e, g), PARAFUSO) for g in e.parafusos_metalicos]
    if m.da_estrutura:
        grupos += [([q], PAREDE) for q in _parede(m)]
        longarinas = e.conjuntos_metalicos[0].barras.values() if m.tipo == cj.ESCADA and m.parametros()["prender"] == cj.SOLDADO else ()
        soldas = {s.id: s for i in longarinas for s in sd.da_peca(e, i)}.values()
    else:
        soldas = sd.da_ligacao(e, e.ligacoes_metalicas[0])
    grupos += [([q], SOLDA) for s in soldas if (q := solido_da_solda(e, s.id, s.linhas, max(s.perna, 5.0 if m.da_estrutura else 6.0))) is not None]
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
    grade = m.da_estrutura and m.parametros().get("degrau") == cj.DE_GRADE
    for solidos, cor in grupos:
        malha = malha_de_prismas(solidos)
        pontos = vtkPoints()
        pontos.SetData(numpy_to_vtk(np.ascontiguousarray(malha.pontos), deep=True))
        for faces in (True, False):
            if not faces and (cor == SOLDA or grade and cor == CHAPA):          # as barras da grade virariam uma mancha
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
                if cor == RECEBE and m.valores.get("atravessa"):      # a chapa se vê dentro do tubo
                    p.SetOpacity(0.45)
            else:
                p.SetLighting(False)
                p.SetLineWidth(0.8 if m.da_estrutura else 1.6)
            ren.AddActor(ator)
    cantos = [c.ponto(*q) for c in e.chapas_metalicas for q in c.contorno]
    meio = (np.min(cantos, axis=0) + np.max(cantos, axis=0)) / 2 if cantos else np.array([0.1, 0.0, 1.2])
    de, meia = _olhar(m)
    if m.categoria == ct.BASES:
        meio = np.array([0.0, 0.0, 0.0 if m.id == "base-graute" else -0.09 if m.valores.get("nervuras", lm.SEM_NERVURAS) == lm.SEM_NERVURAS else 0.06])
    if m.da_estrutura:
        a, z = np.array(pontos_da_escada(m))[[0, -1]]
        meio = (a + z) / 2 + (np.array([0.2, 0.0, 0.45]) if m.tipo not in (cj.ESCADA, cj.ESCADA_CENTRAL) else np.array([0.0, 0.0, -0.05]))
        if m.tipo in (cj.ESCADA_LU, cj.GUARDA_CORPO):
            pontas = np.array([p for b in e.barras_metalicas for p in (b.inicio, b.fim)])
            meio = (pontas.min(axis=0) + pontas.max(axis=0)) / 2 - (0.0, 0.0, 0.10)
    frente = -np.array(de) / np.linalg.norm(de)
    direita = np.cross(frente, (0.0, 0.0, 1.0))
    direita /= np.linalg.norm(direita)
    cima = np.cross(direita, frente)
    if cantos and not m.da_estrutura:                          # a mísula comprida pede quadro maior
        longe = np.abs((np.array(cantos) - meio) @ np.array([direita, cima]).T).max(axis=0)
        meia = max(meia, float(longe[1]), float(longe[0]) * ALTURA / LARGURA)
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
    escala = h / (2 * meia)

    def na_tela(q) -> QPointF:
        d = np.asarray(q, float) - meio
        return QPointF(w / 2 + escala * float(d @ direita), h / 2 - escala * float(d @ cima))
    raio = (7.5 if m.da_estrutura else 9.0) * VEZES
    area = QRectF(raio * 1.15, raio * 1.15, w - 2.3 * raio, h - 2.3 * raio)
    pintor = QPainter(imagem)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    fonte = QFont("Inter")
    fonte.setBold(True)
    fonte.setPixelSize(int(raio * 1.35))
    pintor.setFont(fonte)

    def marcar(q: QPointF, k: int) -> None:
        r = QRectF(q.x() - raio, q.y() - raio, 2 * raio, 2 * raio)
        pintor.setPen(QColor(NO_MARCA))
        pintor.setBrush(QColor(MARCA))
        pintor.drawEllipse(r)
        pintor.drawText(r, Qt.AlignmentFlag.AlignCenter, str(k))
    if m.da_estrutura:
        pontos = pontos_da_escada(m)
        if m.tipo == cj.ESCADA_LU:                            # o rumo se lê melhor no patamar do que solto no ar, na cota de cima
            pontos = pontos[0], (*pontos[1][:2], pontos[1][2] / (3 if m.parametros()["lances"] == cj.TRES_LANCES else 2))
        for k, p in enumerate(pontos, 1):
            q = na_tela(p) - (QPointF(0, 0) if m.tipo not in (cj.MARINHEIRO, cj.HELICOIDAL) else QPointF(1.6 * raio if m.tipo == cj.MARINHEIRO else 1.1 * raio, 0))
            marcar(QPointF(min(max(q.x(), area.left()), area.right()), min(max(q.y(), area.top()), area.bottom())), k)
        pintor.end()
        return imagem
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
        de_onde = 0.12 if k == 4 else 0.0                     # a barra do canto, já fora das vigas
        visiveis = [q for q in (na_tela(a + (z - a) * t) for t in np.linspace(de_onde, 1.0, 161)) if area.contains(q)]
        visiveis = visiveis or [area.center()]

        def nota(q, sua=sua) -> tuple[float, float, float]:
            """Em cima da peça e longe das chapas e dos outros números até sobrar folga; daí, o mais perto da ligação."""
            livre = min([*np.hypot(ambar[:, 1] - q.x(), ambar[:, 0] - q.y()), *(math.hypot(q.x() - o.x(), q.y() - o.y()) - raio for o in postos), 1.5 * raio])
            em_cima = sua[iy + int(q.y()), ix + int(q.x())].mean()
            return round(4 * em_cima), round(livre), -math.hypot(q.x() - w / 2, q.y() - h / 2)
        longe = max(visiveis, key=nota)
        postos.append(longe)
        marcar(longe, k)
    pintor.end()
    return imagem
