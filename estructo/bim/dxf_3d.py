"""O 3D da estrutura em DXF (pedido do Eng. Rodrigo de 28/11/2026: «somente o 3D do estrutural», sem os IFC das outras
disciplinas). Sem Qt e sem VTK.

Cada sólido da vista 3D (os recortados na face: pilar > viga > laje, ADR-0006 e regra de 27/11/2026) vira um bloco com
faces 3DFACE triangulares e um INSERT na origem, numa camada por tipo (EST-3D-PILARES, EST-3D-VIGAS…). O 3DFACE é a
entidade 3D mais aceita pelos programas que leem DXF (AutoCAD, Revit, SketchUp, Navisworks, Trimble Connect). As arestas
que não são quinas do sólido (diagonais dos triângulos) ficam invisíveis pelo código 70 do 3DFACE (bit 1 = aresta
1–2, 2 = 2–3, 4 = 3–4, 8 = 4–1; Autodesk, «DXF Reference», entidade 3DFACE), para o arame mostrar só as arestas vivas,
como a vista. Coordenadas em metros, as mesmas da estrutura e do IFC ($INSUNITS = 6).
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Callable, Iterable

import numpy as np

from estructo.modelo.ids import ordem_estavel

# camada e cor ACI por tipo; os demais tipos vão para EST-3D-OUTROS
CAMADAS = {"Pilar": ("EST-3D-PILARES", 1), "Viga": ("EST-3D-VIGAS", 3), "Laje": ("EST-3D-LAJES", 8),
           "Capa": ("EST-3D-CAPAS", 32), "Consolo": ("EST-3D-CONSOLOS", 12), "Painel": ("EST-3D-PAINEIS", 9),
           "Sapata": ("EST-3D-FUNDACOES", 30), "Bloco": ("EST-3D-FUNDACOES", 30), "Estaca": ("EST-3D-FUNDACOES", 30),
           "Fechamento": ("EST-3D-FECHAMENTOS", 151),
           "Tubulão": ("EST-3D-FUNDACOES", 30), "Enchimento do cálice": ("EST-3D-CAPAS", 32),
           "VigaAlavanca": ("EST-3D-VIGAS", 3), "Escada": ("EST-3D-ESCADAS", 4), "Muro": ("EST-3D-MUROS", 5),
           "Parede": ("EST-3D-MUROS", 5)}
OUTROS = ("EST-3D-OUTROS", 7)


def _ordem_prisma(p) -> tuple:
    """A2/V5 (revisão do código, 10/12/2026): os sólidos na ordem do tipo, da cota e da geometria, não do id (UUID do
    elemento, muda a cada importação); muda só a ordem no arquivo exportado."""
    return (p.tipo, round(float(p.z0), 6), round(float(p.z1), 6), ordem_estavel(p))


def camada_do_tipo(tipo: str) -> tuple[str, int]:
    return CAMADAS.get(tipo, OUTROS)


def nomes_dos_elementos(edificio) -> dict[str, str]:
    """ID → nome (P1, V3, L2…) dos objetos do edifício que têm `id` e `nome` (a mesma varredura do
    tools/ifc_referencia.py, que dá os nomes dos elementos no IFC)."""
    nomes: dict[str, str] = {}
    vistos: set[int] = set()

    def visitar(obj, prof: int = 0) -> None:
        if prof > 6 or obj is None or id(obj) in vistos or isinstance(obj, (str, int, float, bool, bytes)):
            return
        vistos.add(id(obj))
        if isinstance(obj, dict):
            obj = list(obj.values())
        if isinstance(obj, (list, tuple, set, frozenset)):
            for v in obj:
                visitar(v, prof + 1)
            return
        if not hasattr(obj, "__dict__"):
            return
        i, n = getattr(obj, "id", None), getattr(obj, "nome", None)
        if isinstance(i, str) and isinstance(n, str) and n and i not in nomes:
            nomes[i] = n
        for v in vars(obj).values():
            visitar(v, prof + 1)

    visitar(edificio)
    return nomes


def _nome_bloco(texto: str, usados: set[str]) -> str:
    """Nome de bloco válido no DXF (sem < > / \\ " : ; ? * | = `) e sem repetir."""
    base = re.sub(r'[<>/\\":;?*|=`,]', "_", texto).strip() or "EST"
    nome, n = base, 2
    while nome.upper() in usados:
        nome, n = f"{base}_{n}", n + 1
    usados.add(nome.upper())
    return nome


def faces_com_arestas(v: np.ndarray, t: np.ndarray, arestas: np.ndarray) -> list[tuple[tuple, int]]:
    """Triângulos (três pontos) com o código 70 das arestas invisíveis: aresta do triângulo que não está entre as
    arestas vivas do sólido fica invisível; a 3–4 é a degenerada (o 4º ponto repete o 3º), sempre invisível."""
    vivas = {(int(min(a, b)), int(max(a, b))) for a, b in np.asarray(arestas).reshape(-1, 2)}
    saida = []
    for a, b, c in np.asarray(t).reshape(-1, 3):
        a, b, c = int(a), int(b), int(c)
        codigo = 4
        for bit, (i, j) in ((1, (a, b)), (2, (b, c)), (8, (c, a))):
            if (min(i, j), max(i, j)) not in vivas:
                codigo |= bit
        saida.append(((tuple(map(float, v[a])), tuple(map(float, v[b])), tuple(map(float, v[c]))), codigo))
    return saida


def exportar_dxf_3d(prismas: Iterable, caminho: str | Path, malha: Callable, nomes: dict[str, str] | None = None,
                    pavimentos: dict[str, str] | None = None) -> int:
    """Grava os sólidos em DXF 3D. `malha(prisma)` → (pontos n × 3, triângulos m × 3, arestas vivas k × 2), a mesma
    da vista 3D; `nomes`: id do elemento → nome (P1, V3…); `pavimentos`: id → nome. Devolve o nº de sólidos gravados."""
    import ezdxf
    nomes, pavimentos = nomes or {}, pavimentos or {}
    doc = ezdxf.new("R2018", setup=False)
    doc.header["$INSUNITS"] = 6
    msp = doc.modelspace()
    usados: set[str] = set()
    n = 0
    for p in sorted(prismas, key=_ordem_prisma):
        v, t, a = malha(p)
        if not len(t):
            continue
        camada, cor = camada_do_tipo(p.tipo)
        if camada not in doc.layers:
            doc.layers.add(camada, color=cor)
        nome = nomes.get(p.elemento_id) or p.tipo
        pav = pavimentos.get(p.pavimento_id, "")
        bloco = doc.blocks.new(_nome_bloco(f"{nome}-{pav}-{p.ocorrencia}" if pav else f"{nome}-{p.ocorrencia}",
                                           usados))
        for (p1, p2, p3), codigo in faces_com_arestas(v, t, a):
            bloco.add_3dface([p1, p2, p3, p3], dxfattribs={"layer": "0", "color": 256, "invisible_edges": codigo})
        msp.add_blockref(bloco.name, (0.0, 0.0, 0.0), dxfattribs={"layer": camada})
        n += 1
    doc.saveas(str(caminho))
    return n
