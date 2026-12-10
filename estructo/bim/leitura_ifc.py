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
    tipo: str = ""                    # Name do tipo do elemento (IfcPipeSegmentType «Tubos…»), se houver
    classe_tipo: str = ""             # classe do tipo (IfcPipeSegmentType); no IFC2x3 é ela que diz o que é um IfcFlowSegment


class ErroLeituraIFC(Exception):
    pass


_cache: dict[tuple[str, float, int], list[MalhaIFC]] = {}
_arquivos: dict[tuple[str, float, int], object] = {}       # arquivo IFC aberto (para as propriedades)
# Revisão do código, V3 (10/12/2026): o cache crescia sem limite (cada versão salva de cada IFC de coordenação
# ficava na memória, com o arquivo do IfcOpenShell aberto). Agora guarda só a versão atual de cada arquivo, os
# MAX_ARQUIVOS usados por último, e `esquecer()` solta tudo ao trocar de projeto.
MAX_ARQUIVOS = 8


def esquecer() -> None:
    """Solta as malhas e os arquivos IFC guardados (projeto fechado ou trocado)."""
    _cache.clear()
    _arquivos.clear()


def ler_ifc(caminho: str, destino=None) -> list[MalhaIFC]:
    """As malhas do IFC (em cache pelo arquivo e pela data de modificação). `destino`: a `Georreferencia` do projeto
    (origem compartilhada, J.19c); com ela, o IFC que traz IfcMapConversion é levado ao sistema interno do projeto
    (federação, 28/11/2026). Sem `destino`, ou sem conversão no arquivo, as coordenadas vão direto, como antes."""
    malhas = _ler_cache(caminho)
    if destino is None:
        return malhas
    origem = conversao_do_arquivo(caminho)
    if origem is None or origem == destino:
        return malhas
    return [para_o_projeto(m, origem, destino) for m in malhas]


def conversao_do_arquivo(caminho: str):
    """A `Georreferencia` do IfcMapConversion do arquivo (E, N, cota e rotação pelo XAxisAbscissa/Ordinate, IFC4
    8.18.3.6), ou None se não houver. O fator Scale ≠ 1 não é tratado (registrado em D-931)."""
    import math

    from estructo.bim.exportar_ifc import Georreferencia
    _ler_cache(caminho)
    arquivo = next((a for (c, _t, _s), a in _arquivos.items() if c == os.path.abspath(caminho)), None)
    if arquivo is None:
        return None
    try:
        conversoes = arquivo.by_type("IfcMapConversion")
    except Exception:  # noqa: BLE001 (IFC2x3 não tem a entidade)
        return None
    if not conversoes:
        return None
    mc = conversoes[0]
    ang = math.atan2(float(mc.XAxisOrdinate or 0.0), float(mc.XAxisAbscissa or 1.0))
    return Georreferencia(float(mc.Eastings or 0.0), float(mc.Northings or 0.0), ang,
                          float(mc.OrthogonalHeight or 0.0))


def para_o_projeto(malha: MalhaIFC, origem, destino) -> MalhaIFC:
    """Leva a malha do sistema interno do arquivo ao do projeto pelo sistema compartilhado: P = R(θa)·p + Ta no
    compartilhado e p' = R(−θp)·(P − Tp) no projeto (rotação em torno de z; cota pela diferença das alturas)."""
    import math
    from dataclasses import replace

    v = np.asarray(malha.vertices, float)
    ca, sa = math.cos(origem.rotacao), math.sin(origem.rotacao)
    cp, sp = math.cos(destino.rotacao), math.sin(destino.rotacao)
    gx = ca * v[:, 0] - sa * v[:, 1] + origem.origem_x - destino.origem_x
    gy = sa * v[:, 0] + ca * v[:, 1] + origem.origem_y - destino.origem_y
    novo = np.column_stack([cp * gx + sp * gy, -sp * gx + cp * gy, v[:, 2] + origem.cota - destino.cota])
    return replace(malha, vertices=novo)


def _ler_cache(caminho: str) -> list[MalhaIFC]:
    try:
        estado = os.stat(caminho)
    except OSError as erro:
        raise ErroLeituraIFC(f"IFC não encontrado: {caminho}") from erro
    chave = (os.path.abspath(caminho), estado.st_mtime, estado.st_size)
    if chave in _cache:
        _cache[chave] = _cache.pop(chave)          # usado agora: vai para o fim (o mais recente)
        return _cache[chave]
    for velha in [k for k in _cache if k[0] == chave[0]]:   # versão anterior do mesmo arquivo
        _cache.pop(velha, None)
        _arquivos.pop(velha, None)
    _cache[chave] = _ler(caminho, chave)
    while len(_cache) > MAX_ARQUIVOS:              # o usado há mais tempo sai
        velha = next(iter(_cache))
        _cache.pop(velha)
        _arquivos.pop(velha, None)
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
                tipo = _tipo(elemento)
                malhas.append(MalhaIFC(elemento.is_a(), getattr(elemento, "Name", None) or "",
                                       getattr(elemento, "GlobalId", "") or "", v, t, _cor(g),
                                       (getattr(tipo, "Name", None) or "") if tipo else "", tipo.is_a() if tipo else ""))
        if not iterador.next():
            break
    return malhas


def _tipo(elemento):
    """O objeto de tipo do elemento (IsTypedBy no IFC4, IsDefinedBy › IfcRelDefinesByType no IFC2x3), ou None."""
    try:
        from ifcopenshell.util.element import get_type
        return get_type(elemento)
    except Exception:  # noqa: BLE001 (elemento sem tipo ou relação malformada: segue sem o tipo)
        return None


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


# G14V.13c (10/12/2026): as medidas que o próprio IFC escreve nas propriedades do elemento e do tipo dele
_MEDIDAS = {"IfcLengthMeasure": ("c", "LENGTHUNIT"), "IfcPositiveLengthMeasure": ("c", "LENGTHUNIT"),
            "IfcNonNegativeLengthMeasure": ("c", "LENGTHUNIT"), "IfcAreaMeasure": ("a", "AREAUNIT"),
            "IfcVolumeMeasure": ("v", "VOLUMEUNIT")}
_QUANTIDADES = {"IfcQuantityLength": ("c", "LENGTHUNIT", "LengthValue"), "IfcQuantityArea": ("a", "AREAUNIT", "AreaValue"),
                "IfcQuantityVolume": ("v", "VOLUMEUNIT", "VolumeValue")}
_TEXTO_DE_MEDIDA = ("diâm", "diam", "bitola", "seção", "secao", "section", "dimens")


def medidas_do_ifc(caminho: str, guids) -> dict[str, list[tuple[str, str, object]]]:
    """{GlobalId: [(nome, tipo, valor)]} com as medidas das propriedades e quantidades do elemento e do tipo dele.
    tipo: "c" comprimento em m, "a" área em m², "v" volume em m³ (pela unidade do arquivo: o AltoQi grava em cm), ou "t"
    texto que nomeia uma medida («Diâmetro: ø1"»). Nome de mais de 40 letras (lista de materiais) fica fora. Sem
    o arquivo aberto ou em IFC que não deixa ler, devolve vazio: as medidas são um extra."""
    _ler_cache(caminho)
    estado = os.stat(caminho)
    arquivo = _arquivos.get((os.path.abspath(caminho), estado.st_mtime, estado.st_size))
    saida: dict[str, list] = {}
    if arquivo is None:
        return saida
    try:
        import ifcopenshell.util.element as ue
        import ifcopenshell.util.unit as uu
        escala = {u: uu.calculate_unit_scale(arquivo, u) for u in ("LENGTHUNIT", "AREAUNIT", "VOLUMEUNIT")}
        # área ou volume sem unidade declarada: vai pela do comprimento (cm² num arquivo em cm), e não por m²
        declaradas = {getattr(u, "UnitType", "") for a in arquivo.by_type("IfcUnitAssignment") for u in a.Units}
        for u, k in (("AREAUNIT", 2), ("VOLUMEUNIT", 3)):
            if u not in declaradas:
                escala[u] = escala["LENGTHUNIT"] ** k
    except Exception:  # noqa: BLE001
        return saida

    def do_objeto(obj, lista, vistos):
        for nome_ps, definicao in ue.get_psets(obj, psets_only=False, qtos_only=False, should_inherit=False).items():
            padrao = nome_ps.startswith(("Pset_", "Qto_"))      # o conjunto padrão repete em inglês o que o programa já deu
            ent = arquivo.by_id(definicao["id"]) if "id" in definicao else None
            itens = list(getattr(ent, "HasProperties", None) or getattr(ent, "Quantities", None) or [])
            for p in itens:
                nome = getattr(p, "Name", "") or ""
                if not nome or len(nome) > 40 or " - " in nome:       # « - »: item de lista de materiais
                    continue
                if p.is_a() in _QUANTIDADES:
                    tipo, unidade, campo = _QUANTIDADES[p.is_a()]
                    valor = getattr(p, campo, None)
                    if valor is None:
                        continue
                    item = (nome, tipo, round(float(valor) * escala[unidade], 6))
                elif p.is_a("IfcPropertySingleValue") and p.NominalValue is not None:
                    v = p.NominalValue
                    if v.is_a() in _MEDIDAS:
                        tipo, unidade = _MEDIDAS[v.is_a()]
                        item = (nome, tipo, round(float(v.wrappedValue) * escala[unidade], 6))
                    elif isinstance(v.wrappedValue, str) and any(t in nome.lower() for t in _TEXTO_DE_MEDIDA):
                        item = (nome, "t", v.wrappedValue)
                    else:
                        continue
                else:
                    continue
                if item[1:] in vistos and padrao:
                    continue
                if item[1:] not in vistos or item not in lista:
                    vistos.add(item[1:])
                    if item not in lista:
                        lista.append(item)

    for guid in guids:
        if not guid:
            continue
        try:
            el = arquivo.by_guid(guid)
            lista: list = []
            vistos: set = set()
            do_objeto(el, lista, vistos)
            tipo = ue.get_type(el)
            if tipo is not None:
                do_objeto(tipo, lista, vistos)
        except Exception:  # noqa: BLE001 (IFC de terceiros: falta de dado não derruba o viewer)
            continue
        if lista:
            saida[guid] = lista
    return saida
