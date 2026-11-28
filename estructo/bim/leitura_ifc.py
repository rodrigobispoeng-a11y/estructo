"""Leitura da geometria de um IFC de outra disciplina (compatibilização, pedido do Eng. Rodrigo de 27/11/2026). Sem Qt.

Usa o IfcOpenShell (LGPL-3.0, importado em tempo de execução = ligação dinâmica; decisão do Eng. Rodrigo de 28/11/2026,
registrada em docs/inventario/LICENCAS.md). Cada elemento com geometria vira uma malha de triângulos em coordenadas
de MUNDO (o posicionamento IfcLocalPlacement aplicado), em metros (o IfcOpenShell converte a unidade de comprimento do
arquivo, IfcSIUnit com prefixo ou IfcConversionBasedUnit, para m). Sem deslocar a origem: a mesma do edifício.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

import numpy as np

# só os elementos construtivos; espaços e aberturas não se desenham (são vazios)
IGNORADOS = ("IfcSpace", "IfcOpeningElement", "IfcVirtualElement", "IfcAnnotation", "IfcSite")


@dataclass
class MalhaIFC:
    classe: str                       # IfcWall, IfcPipeSegment…
    nome: str
    guid: str
    vertices: np.ndarray              # (n, 3) m, coordenadas de mundo
    triangulos: np.ndarray            # (m, 3) índices
    cor: tuple[float, float, float] | None = None   # do estilo de superfície do IFC, se houver


class ErroLeituraIFC(Exception):
    pass


_cache: dict[tuple[str, float, int], list[MalhaIFC]] = {}
_arquivos: dict[tuple[str, float, int], object] = {}       # arquivo IFC aberto (para as propriedades)


def ler_ifc(caminho: str) -> list[MalhaIFC]:
    """As malhas do IFC (em cache pelo arquivo e pela data de modificação)."""
    try:
        estado = os.stat(caminho)
    except OSError as erro:
        raise ErroLeituraIFC(f"IFC não encontrado: {caminho}") from erro
    chave = (os.path.abspath(caminho), estado.st_mtime, estado.st_size)
    if chave not in _cache:
        _cache[chave] = _ler(caminho, chave)
    return _cache[chave]


def _ler(caminho: str, chave=None) -> list[MalhaIFC]:
    try:
        import ifcopenshell
        import ifcopenshell.geom
    except ImportError as erro:                 # pragma: no cover (dependência do requirements.txt)
        raise ErroLeituraIFC("IfcOpenShell não instalado (pip install -r requirements.txt)") from erro
    try:
        arquivo = ifcopenshell.open(caminho)
    except Exception as erro:  # noqa: BLE001 (o IfcOpenShell levanta tipos variados para arquivo ruim)
        raise ErroLeituraIFC(f"Arquivo IFC ilegível: {os.path.basename(caminho)} ({erro})") from erro
    if chave is not None:
        _arquivos[chave] = arquivo
    config = ifcopenshell.geom.settings()
    config.set("use-world-coords", True)
    iterador = ifcopenshell.geom.iterator(config, arquivo, max(1, (os.cpu_count() or 2) - 1))
    malhas: list[MalhaIFC] = []
    if not iterador.initialize():
        return malhas
    while True:
        forma = iterador.get()
        elemento = arquivo.by_id(forma.id)
        if not any(elemento.is_a(c) for c in IGNORADOS):
            g = forma.geometry
            v = np.asarray(g.verts, dtype=float).reshape(-1, 3)
            t = np.asarray(g.faces, dtype=np.int64).reshape(-1, 3)
            if len(v) and len(t):
                malhas.append(MalhaIFC(elemento.is_a(), getattr(elemento, "Name", None) or "",
                                       getattr(elemento, "GlobalId", "") or "", v, t, _cor(g)))
        if not iterador.next():
            break
    return malhas


def _cor(geometria) -> tuple[float, float, float] | None:
    try:
        materiais = list(geometria.materials)
        if materiais:
            d = materiais[0].diffuse
            return (float(d.r()), float(d.g()), float(d.b())) if hasattr(d, "r") else tuple(float(c) for c in d)[:3]
    except Exception:  # noqa: BLE001 (estilo ausente ou em formato que esta versão não expõe: usa a cor do estilo)
        return None
    return None


def limites(malhas: list[MalhaIFC]) -> tuple[np.ndarray, np.ndarray] | None:
    """Caixa envolvente (mínimo, máximo) de todas as malhas, em m."""
    if not malhas:
        return None
    pts = np.vstack([m.vertices for m in malhas])
    return pts.min(axis=0), pts.max(axis=0)


def _texto(v) -> str:
    if isinstance(v, float):
        return f"{v:.3f}".rstrip("0").rstrip(".").replace(".", ",")
    if isinstance(v, bool):
        return "Sim" if v else "Não"
    return "" if v is None else str(v)


def propriedades(caminho: str, malha: MalhaIFC) -> list[tuple[str, list[tuple[str, str]]]]:
    """(grupo, [(rótulo, valor)]) do elemento do IFC, como o painel Propriedades mostra: identificação, geometria
    (caixa em m) e cada conjunto de propriedades (Pset/Qto) do arquivo."""
    ler_ifc(caminho)
    estado = os.stat(caminho)
    arquivo = _arquivos.get((os.path.abspath(caminho), estado.st_mtime, estado.st_size))
    ident = [("Nome", malha.nome or "—"), ("Classe IFC", malha.classe), ("GlobalId", malha.guid)]
    grupos_extra: list[tuple[str, list[tuple[str, str]]]] = []
    if arquivo is not None and malha.guid:
        try:
            import ifcopenshell.util.element as ue
            el = arquivo.by_guid(malha.guid)
            tipo = ue.get_type(el)
            if getattr(el, "ObjectType", None):
                ident.append(("Tipo do objeto", el.ObjectType))
            if tipo is not None and getattr(tipo, "Name", None):
                ident.append(("Tipo", tipo.Name))
            local = ue.get_container(el)
            if local is not None and getattr(local, "Name", None):
                ident.append(("Pavimento", local.Name))
            material = ue.get_material(el)
            if material is not None:
                nome = getattr(material, "Name", None) or material.is_a()
                ident.append(("Material", nome))
            for nome, valores in sorted(ue.get_psets(el).items()):
                linhas = [(k, _texto(v)) for k, v in valores.items() if k != "id"]
                if linhas:
                    grupos_extra.append((nome, linhas))
        except Exception:  # noqa: BLE001 (IFC de terceiros: falta de dado não derruba o painel)
            pass
    mn, mx = malha.vertices.min(axis=0), malha.vertices.max(axis=0)
    dim = mx - mn
    geo = [("Dimensões (x × y × z)", " × ".join(_texto(float(d)) for d in dim) + " m"),
           ("Cota inferior", f"{_texto(float(mn[2]))} m"), ("Cota superior", f"{_texto(float(mx[2]))} m")]
    return [("Elemento", ident), ("Geometria", geo), *grupos_extra]
