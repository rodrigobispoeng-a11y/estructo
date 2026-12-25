"""SE.7c: a fundação no visualizador de esforços do pórtico: as reações do solo em cada nó das estacas e das sapatas, os coeficientes das molas sob o cursor e
a tabela da estaca ou da sapata. Só pinta: o dado vem de `estructo.fundacoes.interacao.portico_com_fundacao`."""
from __future__ import annotations

import math
from dataclasses import replace

from estructo import unidades as un
from estructo.analitico import contrato as ct
from estructo.fundacoes.interacao import portico_com_fundacao as pf

PREFIXO = "@fundacao:"                     # a chave do modelo na lista: `PREFIXO` + mínimo ou máximo
COR_LATERAL = (0.36, 0.78, 1.0)
COR_VERTICAL = (0.45, 0.90, 0.45)
SAPATA = "sapata"                          # o motivo da origem dos nós e das barras dela
RAIO_CURSOR = 9.0                          # pixels


def itens(projeto, edificio) -> list[tuple[str, str]]:
    """[(rótulo, chave)] dos modelos com a fundação para a lista «Modelo»."""
    return [(f"Pórtico com a fundação ({pf.MODELOS[m]})", PREFIXO + m) for m in pf.modelos(projeto, edificio)]


def e_da_fundacao(chave: str) -> bool:
    return chave.startswith(PREFIXO)


def so_a_fundacao(snap: ct.AnalysisSnapshot) -> ct.AnalysisSnapshot:
    """Só os blocos, as estacas, as sapatas e os apoios delas, para a vista."""
    barras = tuple(b for b in snap.barras if b.tipo == pf.ESTACA or any(o.motivo in ("bloco", SAPATA, pf.CANTO) for o in b.origem))
    nos = {n for b in barras for n in (b.no_i, b.no_j)}
    return replace(snap, nos=tuple(n for n in snap.nos if n.id in nos), barras=barras, vinculos=tuple(v for v in snap.vinculos if v.no in nos),
                   diafragmas=(), cascas=(), cargas=(), cargas_de_superficie=(), cargas_concentradas=(), cargas_nodais=())


def molas(snap: ct.AnalysisSnapshot) -> dict[str, tuple]:
    """{nó: (nó analítico, {grau: rigidez})} dos nós das estacas e das sapatas."""
    return {v.no: (snap.no(v.no), dict(v.molas)) for v in snap.vinculos if any(o.motivo in ("estaca", SAPATA) for o in v.origem)}


def _valor(v: float, fisica: str) -> tuple[float, str]:
    u = un.unidade_de_apresentacao(fisica)
    return un.de_interna(v, fisica, u), u


def _pt(v: float, casas: int) -> str:
    return f"{v:,.{casas}f}".replace(",", " ").replace(".", ",")


def texto_da_mola(nome: str, no, k: dict, reacao=None) -> str:
    """O que aparece sob o cursor: os coeficientes nas três direções e, com uma combinação escolhida, as reações do solo."""
    u = _valor(0.0, "forca")[1]
    linhas = [f"<b>{nome}</b>, cota {_pt(no.z, 2)} m"]
    linhas += [f"Mola {eixo}: {_pt(_valor(k.get(gl, 0.0), 'forca')[0], 0)} {u}/m" for eixo, gl in (("X", "UX"), ("Y", "UY"), ("Z", "UZ"))]
    if reacao is not None:
        linhas.append("Reação do solo: " + "; ".join(f"R{e} {_pt(_valor(r, 'forca')[0], 2)}" for e, r in zip("xyz", reacao)) + f" {u}")
    return "<br>".join(linhas)


def e_sapata(das_molas: dict, elemento: str) -> bool:
    return any(n.origem[0].elemento_id == elemento and n.origem[0].motivo == SAPATA for n, _k in das_molas.values())


def cabecalho_da_estaca(sapata: bool = False) -> list[str]:
    u = _valor(0.0, "forca")[1]
    return [*(("X (m)", "Y (m)") if sapata else ("Cota (m)",)), f"Rx ({u})", f"Ry ({u})", f"Rz ({u})", "Desl. horizontal (mm)", "Recalque (mm)", f"Mola X ({u}/m)", f"Mola Y ({u}/m)",
            f"Mola Z ({u}/m)"]


def linhas_da_estaca(das_molas: dict, elemento: str, reacoes, deslocamentos) -> list[list[str]]:
    """Por nó da estaca, da cabeça à ponta, ou da malha da sapata: as molas, as reações do solo e os deslocamentos."""
    saida = []
    for no_id, (n, k) in sorted(das_molas.items(), key=lambda kv: -kv[1][0].z):
        if n.origem[0].elemento_id != elemento:
            continue
        r, d = reacoes[no_id], deslocamentos[no_id]
        lugar = (n.x, n.y) if n.origem[0].motivo == SAPATA else (n.z,)
        saida.append([*(_pt(v, 2) for v in lugar), *(_pt(_valor(x, "forca")[0], 2) for x in r[:3]), _pt(1000.0 * math.hypot(d[0], d[1]), 2),
                      _pt(-1000.0 * d[2], 2), *(_pt(_valor(k.get(g, 0.0), "forca")[0], 0) for g in ("UX", "UY", "UZ"))])
    return saida


def atores_reacoes(das_molas: dict, reacoes, comprimento: float, texto: int = 11, ocultos=frozenset(), valores: str = "extremos") -> list:
    """As reações do solo em cada nó: horizontais (azul) na direção da resultante e verticais (verde) ao lado da estaca, cada uma na sua escala (a
    maior horizontal com `comprimento` m; a maior vertical com 90 % da distância entre os nós ou, na sapata, com `comprimento`), com os maiores
    valores de cada estaca ou sapata; `valores` "todos": o de cada nó; "nenhum": só as setas."""
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkRenderingCore import vtkActor, vtkBillboardTextActor3D, vtkPolyDataMapper, vtkTextActor
    nos = {i: (n, reacoes[i]) for i, (n, _k) in das_molas.items() if i in reacoes and n.origem[0].elemento_id not in ocultos}
    if not nos:
        return []
    h_max = max(math.hypot(r[0], r[1]) for _n, r in nos.values())
    v_max = max(abs(r[2]) for _n, r in nos.values())
    por_estaca: dict[str, list] = {}
    for n, r in nos.values():
        por_estaca.setdefault(n.origem[0].elemento_id, []).append((n, r))
    laterais, verticais, rotulos = [], [], []
    for lista in por_estaca.values():
        lista.sort(key=lambda t: -t[0].z)
        sapata = lista[0][0].origem[0].motivo == SAPATA            # os nós estão todos na mesma cota: a reação fica embaixo do nó
        passo = comprimento / 0.9 if sapata else abs(lista[0][0].z - lista[1][0].z) if len(lista) > 1 else 1.0
        for n, r in lista:
            h = math.hypot(r[0], r[1])
            if h_max > 1e-6 and h > 0.01 * h_max:
                e = comprimento / h_max
                laterais.append(((n.x - r[0] * e, n.y - r[1] * e, n.z), (n.x, n.y, n.z)))
            if v_max > 1e-6 and abs(r[2]) > 0.01 * v_max:
                x, c = n.x + 0.25 * passo, 0.9 * passo * r[2] / v_max
                verticais.append(((n.x, n.y, n.z - abs(c)), (n.x, n.y, n.z))[::1 if c > 0.0 else -1] if sapata else
                                 ((x, n.y, n.z - c / 2.0), (x, n.y, n.z + c / 2.0)))
        if valores != "nenhum":
            for cor, medida, maximo in ((COR_LATERAL, lambda r: math.hypot(r[0], r[1]), h_max), (COR_VERTICAL, lambda r: abs(r[2]), v_max)):
                lado = -1.2 if cor is COR_LATERAL else 0.45        # um de cada lado da estaca
                for n, r in lista if valores == "todos" else [max(lista, key=lambda t: medida(t[1]))]:
                    valor = _pt(_valor(medida(r), "forca")[0], 2)
                    if sapata:                                      # embaixo da seta vertical ou junto da horizontal
                        ponto = (n.x - 0.4 * passo, n.y, n.z) if cor is COR_LATERAL else (n.x, n.y, n.z - 1.3 * comprimento)
                    else:
                        ponto = (n.x + lado * passo, n.y, n.z)
                    if maximo > 1e-6 and medida(r) > 0.01 * maximo and valor != "0,00":
                        rotulos.append((cor, ponto, valor))
    atores = []
    for cor, setas in ((COR_LATERAL, laterais), (COR_VERTICAL, verticais)):
        if not setas:
            continue
        pts, cel = vtkPoints(), vtkCellArray()
        for cauda, ponta in setas:
            for a, b in _seta(cauda, ponta):
                cel.InsertNextCell(2)
                cel.InsertCellPoint(pts.InsertNextPoint(*a))
                cel.InsertCellPoint(pts.InsertNextPoint(*b))
        poly = vtkPolyData()
        poly.SetPoints(pts)
        poly.SetLines(cel)
        m = vtkPolyDataMapper()
        m.SetInputData(poly)
        a = vtkActor()
        a.SetMapper(m)
        a.GetProperty().SetColor(*cor)
        a.GetProperty().SetLineWidth(2.0)
        a.GetProperty().LightingOff()
        a.PickableOff()
        atores.append(a)
    for cor, p, t in rotulos:
        a = vtkBillboardTextActor3D()
        a.SetInput(t)
        a.SetPosition(*p)
        tp = a.GetTextProperty()
        tp.SetFontSize(int(texto) + 1)
        tp.SetColor(*cor)
        tp.BoldOn()
        a.PickableOff()
        atores.append(a)
    for i, (cor, t) in enumerate(((COR_VERTICAL, "Vertical"), (COR_LATERAL, f"Reações do solo ({_valor(0.0, 'forca')[1]}): horizontal"))):
        a = vtkTextActor()
        a.SetInput(t)
        a.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
        a.GetPositionCoordinate().SetValue(0.015, 0.03 + 0.035 * i)
        a.GetTextProperty().SetFontSize(int(texto) + 4)
        a.GetTextProperty().SetColor(*cor)
        atores.append(a)
    return atores


def _seta(cauda, ponta):
    """A haste e as duas abas da ponta (no plano vertical da seta; na seta vertical, no plano xz)."""
    d = [p - c for p, c in zip(ponta, cauda)]
    lado = (0.0, 0.0, 1.0) if abs(d[2]) < 1e-9 else (1.0, 0.0, 0.0)
    n = math.sqrt(sum(x * x for x in d))
    aba = min(0.25 * n, 0.15)
    volta = [p - aba * x / n for p, x in zip(ponta, d)] if n > 0 else list(ponta)
    return [(cauda, ponta)] + [(ponta, tuple(v + s * 0.5 * aba * q for v, q in zip(volta, lado))) for s in (1.0, -1.0)]
