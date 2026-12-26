"""SE.10d: a bacia de recalques do edifício no visualizador de esforços: o terreno em cores com as curvas de igual recalque, o contorno das
fundações, o recalque de cada pilar e a diferença e a distorção angular entre vizinhos. Só pinta: a conta é a de
`estructo.fundacoes.interacao.bacia`, a mesma da janela da interação solo-estrutura."""
from __future__ import annotations

import time
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from estructo import unidades as un
from estructo.analitico import visualizador_esforcos as ve
from estructo.fundacoes.interacao import bacia as ba
from estructo.fundacoes.interacao import central, modelo_conjunto
from estructo_ui.janelas.bacia_recalques import NOME_MODELO

COR_OK, COR_FALHA = (0.03, 0.30, 0.12), (1.0, 0.25, 0.25)
COR_FUNDACAO, COR_TEXTO, COR_SELECAO = (1.0, 1.0, 1.0), (0.95, 0.95, 0.95), (1.0, 0.92, 0.35)
FUNDO, FUNDO_FALHA = (32 / 255, 33 / 255, 35 / 255), (0.6, 0.0, 0.0)
MARGEM_MAX = int(ba.LONGE[-1])            # m, da folga
RELEVO = 0.08                             # o maior recalque, em pé, contra o tamanho da planta
ADIANTAR = 0.3                            # s ao ligar, no máximo, com as combinações que a lista vai mostrar
ENVOLTORIA = "Envoltória característica"


@dataclass
class Recalques:
    """O que a tela guarda enquanto o botão está ligado: o modelo com as fundações e a escolha da vez."""
    modelo: modelo_conjunto.ModeloConjunto
    avisos: list[str]
    margem: float
    bacia: ba.Bacia

    def escolher(self, combinacao: str | None, molas: str | None, margem: float) -> None:
        self.bacia, self.margem = ba.calcular(self.modelo, combinacao, molas, margem), margem


def margem_padrao(modelo) -> int:
    """m: a maior entre 5 m e metade da maior dimensão da planta (pedido de 28/11/2026)."""
    pts = np.array([p for c in ba.contornos(modelo) for p in c])
    return round(max(5.0, 0.5 * float(np.ptp(pts, axis=0).max())))


def calcular(projeto, edificio, modelo=None, checar=None) -> Recalques:
    """`modelo`: o já calculado do mesmo edifício. ValueError sem fundação ligada a pilar, sondagem ou combinação característica."""
    modelo = modelo or modelo_conjunto.calcular(projeto, edificio, checar=checar, etapas=False)
    if modelo.elementos or modelo.rasas:
        ba.preparar(modelo)                                         # antes dos avisos, que usam a mesma conta
    avisos = [a.mensagem for a in central.avisos_de_recalques(projeto, edificio, modelo) if a.codigo in ("REC-04", "REC-05")] + list(modelo.avisos)
    if not modelo.elementos and not modelo.rasas:
        raise ValueError(" ".join(avisos) or "nenhuma fundação ficou com as molas do solo.")
    margem = float(min(margem_padrao(modelo), MARGEM_MAX))
    r = Recalques(modelo, avisos, margem, ba.calcular(modelo, margem=margem))
    fim = time.perf_counter() + ADIANTAR
    for c in ba.de_servico(modelo):                                 # a 1ª troca para cada uma não espera a conta dela
        if time.perf_counter() > fim:
            break
        ba.calcular(modelo, c.nome, None, margem)
    return r


def combinacoes(modelo) -> list[tuple[str, str | None]]:
    """[(rótulo, nome)] da lista: a envoltória e as de serviço."""
    return [(ENVOLTORIA, None), *((f"{c.nome} ({c.finalidade})", c.nome) for c in ba.de_servico(modelo))]


def molas(modelo) -> list[tuple[str, str | None]]:
    if len(modelo.modelos) == 1:
        return [("Um modelo de molas", None)]
    return [("Molas mínimas e máximas", None), *((f"Molas {NOME_MODELO[m].lower()}", m) for m in modelo.modelos)]


@lru_cache(maxsize=4)
def _triangulos(ny: int, nx: int):
    """(pontas, índices) das células, com os pontos linha a linha de `ys`."""
    a = (np.arange(ny - 1)[:, None] * nx + np.arange(nx - 1)).reshape(-1)
    tri = np.stack([a, a + 1, a + nx + 1, a, a + nx + 1, a + nx], axis=1).reshape(-1).astype(np.int64)
    return np.arange(0, len(tri) + 1, 3, dtype=np.int64), tri


def _malha(pontos, pontas, indices, *, linhas: bool):
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    pts, cel, poly = vtkPoints(), vtkCellArray(), vtkPolyData()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(pontos, dtype=np.float64), deep=True))
    cel.SetData(numpy_to_vtkIdTypeArray(np.asarray(pontas, dtype=np.int64), deep=True), numpy_to_vtkIdTypeArray(np.asarray(indices, dtype=np.int64), deep=True))
    poly.SetPoints(pts)
    (poly.SetLines if linhas else poly.SetPolys)(cel)
    return poly


def _ator(entrada, cor=None, largura: float = 1.0):
    from vtkmodules.vtkCommonDataModel import vtkPolyData
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    m, a = vtkPolyDataMapper(), vtkActor()
    if isinstance(entrada, vtkPolyData):
        m.SetInputData(entrada)
    else:
        m.SetInputConnection(entrada)
    a.SetMapper(m)
    a.GetProperty().LightingOff()
    a.GetProperty().SetLineWidth(largura)
    if cor is not None:
        m.ScalarVisibilityOff()
        a.GetProperty().SetColor(*cor)
    return a


def _tracos(polilinhas, cor, largura):
    """Um ator com todas as polilinhas ([(x, y, z), …])."""
    tamanhos = [len(p) for p in polilinhas]
    pontos = np.array([q for p in polilinhas for q in p])
    return _ator(_malha(pontos, np.concatenate([[0], np.cumsum(tamanhos)]), np.arange(len(pontos)), linhas=True), cor, largura)


def _rotulo(texto: str, posicao, cor, tamanho: int, fundo=FUNDO, opacidade: float = 0.65, ator=None):
    """Sobre a cena, para as barras não riscarem o texto. `ator`: um rótulo de antes, que passa a ser este."""
    from vtkmodules.vtkRenderingCore import vtkTextActor
    r = ator or vtkTextActor()
    r.donos = ()
    r.SetInput(texto)
    r.GetPositionCoordinate().SetCoordinateSystemToWorld()
    r.SetPosition(0.0, 0.0)
    r.GetPositionCoordinate().SetValue(*posicao)
    tp = r.GetTextProperty()
    tp.SetFontSize(int(tamanho))
    tp.SetBold(True)
    tp.SetColor(*cor)
    tp.SetJustificationToCentered()
    tp.SetBackgroundColor(*fundo)
    tp.SetBackgroundOpacity(opacidade)
    return r


def destacar(rotulos, selecionado: str) -> None:
    """O nome do pilar escolhido, ou os da fundação escolhida, noutra cor."""
    for r in rotulos:
        donos = getattr(r, "donos", ())
        if donos:
            r.GetTextProperty().SetColor(*(COR_SELECAO if selecionado in donos else COR_TEXTO))


def _um_sobre(d) -> str:
    return "zero" if d.um_sobre is None else f"1/{un.formatar_numero(d.um_sobre, 0)}"


def atores(r: Recalques, escala: str = "tqs", isolinhas: bool = True, texto: int = 11, selecionado: str = "", relevo: bool = True,
           valores: str = "extremos", rotulos_de_antes: list | None = None) -> dict[str, list]:
    """Atores do VTK: «bacia», «isolinhas», «fundacoes», «distorcoes» (verde-escuro: atende; vermelho: não), «valores» e «legenda», em mm. `relevo`: o
    terreno afundado, sem escala. `valores`: «extremos» escreve os pilares e, nos pares que não atendem e no pior, a distorção e a diferença
    quando é ela que passa; «todos», as duas em todos os pares. `rotulos_de_antes` (SE.10e): os «valores» que já estão na cena, reaproveitados na
    ordem: criar a imagem, a textura e os vetores de cada um na placa era o mais caro do quadro da troca."""
    from vtkmodules.util.numpy_support import numpy_to_vtk
    from vtkmodules.vtkFiltersCore import vtkContourFilter

    from estructo_ui.janelas.visualizador_esforcos import barra_de_legenda, tabela_de_cores
    b, n = r.bacia, un.formatar_numero
    w = 1000.0 * b.w.reshape(-1)
    ny, nx = b.w.shape
    tamanho = float(np.hypot(b.xs[-1] - b.xs[0], b.ys[-1] - b.ys[0]))
    lo, hi = 0.0, max(float(w.max()), max((1000.0 * p.ponto.w for p in b.pilares), default=0.0), 1e-6)
    legenda = ve.legenda_escala(escala, lo, hi)
    plano = float(np.mean([p.ponto.z for p in b.pilares])) if b.pilares else 0.0
    kz = RELEVO * tamanho / hi if relevo else 0.0                   # m por mm
    pontos = np.column_stack([np.tile(b.xs, ny), np.repeat(b.ys, nx), plano - kz * w])
    poly = _malha(pontos, *_triangulos(ny, nx), linhas=False)
    cores = numpy_to_vtk(ve.bytes_do_vtk(ve.cores_escala(escala, w, lo, hi, legenda)), deep=True)
    cores.SetName("cores")
    recalque = numpy_to_vtk(w, deep=True)
    recalque.SetName("recalque")
    poly.GetPointData().AddArray(cores)
    poly.GetPointData().AddArray(recalque)
    terreno = _ator(poly)
    m = terreno.GetMapper()
    m.SetScalarModeToUsePointFieldData()
    m.SelectColorArray("cores")
    m.SetColorModeToDirectScalars()
    saida = {"bacia": [terreno]}
    if isolinhas:
        poly.GetPointData().SetActiveScalars("recalque")
        iso = vtkContourFilter()
        iso.SetInputData(poly)
        for k, v in enumerate(legenda.rotulos[1:-1]):
            iso.SetValue(k, v)
        iso.Update()
        linhas = _ator(iso.GetOutputPort(), ve.COR_ISOLINHA.get(escala, ve.COR_ISOLINHA_PADRAO))
        linhas.n_linhas = iso.GetOutput().GetNumberOfCells()
        saida["isolinhas"] = [linhas]
    saida["fundacoes"] = [_tracos([[(x, y, plano + 0.03) for x, y in (*c, c[0])] for c in ba.contornos(r.modelo)], COR_FUNDACAO, 1.5)]

    lugar = {p.ponto.pilar_id: (p.ponto.x, p.ponto.y) for p in b.pilares}
    grupos: dict[tuple[bool, bool], list] = {}
    for d in b.distorcoes:
        grupos.setdefault((d.ok, d.distorcao.mesmo_elemento), []).append([(*lugar[i], plano + 0.05) for i in (d.distorcao.a, d.distorcao.b)])
    saida["distorcoes"] = []
    for (ok, mesmo), pares in sorted(grupos.items(), reverse=True):   # os que não atendem por cima
        ator = _tracos(pares, COR_OK if ok else COR_FALHA, 4.0 if mesmo else 2.0)
        ator.ok, ator.pares = ok, len(pares)
        saida["distorcoes"].append(ator)

    rotulos: list = []
    de_antes = rotulos_de_antes or []

    def rotular(*dados) -> None:
        rotulos.append(_rotulo(*dados, ator=de_antes[len(rotulos)] if len(rotulos) < len(de_antes) else None))
    if valores != "nenhum":
        for i, d in enumerate(b.distorcoes):
            if valores == "todos" or not d.ok or i == 0:
                (x0, y0), (x1, y1) = lugar[d.distorcao.a], lugar[d.distorcao.b]
                partes = [f"{n(1000.0 * d.distorcao.dw, 1)} mm"] if valores == "todos" or not d.ok_diferencial else []
                if valores == "todos" or d.ok_diferencial or not d.distorcao.ok:
                    partes.append(_um_sobre(d.distorcao))
                rotular("\n".join(partes), ((x0 + x1) / 2, (y0 + y1) / 2, plano + 0.3), (1.0, 1.0, 1.0), max(8, texto - 1),
                        FUNDO if d.ok else FUNDO_FALHA, 0.65 if d.ok else 0.95)
        for p in b.pilares:
            q = p.ponto
            rotular(f"{q.nome}\n{n(1000.0 * q.w, 1)}", (q.x, q.y, plano + 0.4), COR_TEXTO, texto, FUNDO if p.ok else FUNDO_FALHA,
                    0.65 if p.ok else 0.95)
            rotulos[-1].donos = (q.elemento_id, q.pilar_id)
        destacar(rotulos, selecionado)
    saida["valores"] = rotulos
    saida["legenda"] = [barra_de_legenda(tabela_de_cores(legenda, lo, hi), "mm", texto, "Recalque")]
    return saida


def titulo(r: Recalques) -> str:
    b, m = r.bacia, r.modelo
    falham = sum(not d.ok for d in b.distorcoes)
    acima = sum(not p.ok for p in b.pilares)
    partes = [f"Recalques • {b.combinacao or ENVOLTORIA}"]
    if b.conjunto:
        partes.append(ba.resumo(b))
    if acima:
        partes.append(f"{acima} " + ("pilar passa" if acima == 1 else "pilares passam") + " do recalque limite.")
    if b.distorcoes:
        partes.append(f"Entre vizinhos, limites de 1/{un.formatar_numero(1.0 / b.limite, 0)} e {un.formatar_numero(1000.0 * b.diferencial_limite, 0)} mm: "
                      + ("todos atendem." if not falham else f"{falham} " + ("par não atende." if falham == 1 else "pares não atendem.")))
    fora = len(m.fora) + len(m.rasas.fora)
    if fora:
        partes.append(f"Fora da bacia: {fora} " + ("fundação" if fora == 1 else "fundações") + " (passe o mouse).")
    elif r.avisos:
        partes.append(f"{len(r.avisos)} " + ("aviso" if len(r.avisos) == 1 else "avisos") + " (passe o mouse).")
    return "\n".join(partes)


def tabela(r: Recalques) -> tuple[list[str], list[tuple[str, list[str], bool]]]:
    """(cabeçalho, [(id do pilar ou vazio, células, atende)]): os pilares, do que mais recalca ao que menos, e os pares, do pior ao melhor."""
    b, n, varios = r.bacia, un.formatar_numero, len(r.modelo.modelos) > 1
    cab = ["Pilar ou par", "Fundação", "Recalque ou\ndiferença (mm)", "Distância\n(m)", "Distorção", "Situação", "Combinação", *(["Molas"] if varios else [])]

    def fim(x):
        return [x.combinacao, *([NOME_MODELO[x.modelo]] if varios else [])]
    linhas = [(p.ponto.pilar_id, [p.ponto.nome, f"{p.ponto.elemento} ({p.ponto.tipo})", n(1000.0 * p.ponto.w, 1), "", "",
                                  "—" if p.limite is None else "Atende" if p.ok else f"Não atende: passa de {n(1000.0 * p.limite, 0)} mm", *fim(p)], p.ok)
              for p in sorted(b.pilares, key=lambda p: -p.ponto.w)]
    return cab, linhas + [("", [f"{d.a} e {d.b}", "a mesma" if d.distorcao.mesmo_elemento else "vizinhas", n(1000.0 * d.distorcao.dw, 1),
                                n(d.distorcao.distancia, 2), _um_sobre(d.distorcao), d.situacao, *fim(d)], d.ok) for d in b.distorcoes]


__all__ = ["Recalques", "atores", "calcular", "combinacoes", "destacar", "molas", "tabela", "titulo"]
