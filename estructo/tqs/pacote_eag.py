"""Pacote neutro de um detalhe do Estructo para o EAG do TQS (ferros inteligentes). Sem Qt.

Pedido do Eng. Rodrigo (18/12/2026, OBRA-14): abrir as pranchas das vigas protendidas no editor de ferros inteligentes
do TQS (EAG). O DWG nativo do TQS é gravado pelo pacote Python oficial do TQS (`TQSDwg.SmartRebar`), que roda com as
DLLs do TQS, fora do Estructo (`tools/tqs_eag/criar_dwg_eag.py`). Aqui só se monta o pacote, um JSON por detalhe:

- `entidades`: o desenho do detalhe como ele sai no DXF do Estructo (`dxf_documento.exportar`, em cm, como os desenhos
  de elemento do TQS), achatado em linhas, polilinhas, círculos, arcos e textos, com a camada e a cor; cotas e blocos
  explodidos (`virtual_entities` do ezdxf), hachuras só pelo contorno. Ficam de fora as entidades dos ferros e das
  tabelas de ferros: no EAG elas renascem como ferros inteligentes e a tabela é a do próprio TQS;
- `ferros`: cada ferro do documento (`ferro_desenho.Ferro`) com a posição (N), bitola, aço, quantidade, o eixo em cm
  e a faixa de distribuição em cm; para o ferro reto de dobras ortogonais, o trecho reto e as dobras (cm), que são os
  campos do ferro reto do TQS (`straightBarMainLength`, `LeftLength`, `RightLength`, D-1765).

Coordenadas em cm do modelo (y para cima), as mesmas do DXF do Estructo com unidade cm.
"""
from __future__ import annotations

VERSAO = 1
TOL = 1e-6


def _xy(p, k: float = 1.0) -> list[float]:
    return [round(float(p[0]) * k, 4), round(float(p[1]) * k, 4)]


def _cor(e, dxf) -> int:
    cor = int(e.dxf.get("color", 256))
    if cor in (0, 256):                                 # BYBLOCK/BYLAYER: a cor da camada
        camada = dxf.layers.get(e.dxf.get("layer", "0")) if e.dxf.get("layer", "0") in dxf.layers else None
        cor = abs(int(camada.color)) if camada is not None else 7
    return cor


def _entidade(e, dxf, saida: list) -> None:
    """Acrescenta a `saida` a entidade do DXF em forma neutra (explodindo cotas, blocos e textos múltiplos)."""
    t = e.dxftype()
    base = {"camada": e.dxf.get("layer", "0"), "cor": _cor(e, dxf)}
    if t == "LINE":
        saida.append({**base, "t": "linha", "p": [_xy(e.dxf.start), _xy(e.dxf.end)]})
    elif t == "LWPOLYLINE":
        if any(abs(b[0]) > TOL for b in e.get_points("b")):
            for v in e.virtual_entities():                  # arcos das dobras: linhas e arcos
                _entidade(v, dxf, saida)
            return
        saida.append({**base, "t": "poli", "p": [_xy(p) for p in e.get_points("xy")], "fechada": bool(e.closed)})
    elif t == "POLYLINE":
        saida.append({**base, "t": "poli", "p": [_xy(v.dxf.location) for v in e.vertices],
                      "fechada": bool(e.is_closed)})
    elif t == "CIRCLE":
        saida.append({**base, "t": "circulo", "c": _xy(e.dxf.center), "r": round(float(e.dxf.radius), 4)})
    elif t == "ARC":
        saida.append({**base, "t": "arco", "c": _xy(e.dxf.center), "r": round(float(e.dxf.radius), 4),
                      "a0": round(float(e.dxf.start_angle), 4), "a1": round(float(e.dxf.end_angle), 4)})
    elif t == "TEXT":
        ha, va = int(e.dxf.get("halign", 0)), int(e.dxf.get("valign", 0))
        p = e.dxf.align_point if (ha or va) and e.dxf.hasattr("align_point") else e.dxf.insert
        saida.append({**base, "t": "texto", "p": _xy(p), "h": round(float(e.dxf.height), 4),
                      "ang": round(float(e.dxf.get("rotation", 0.0) or 0.0), 4), "texto": e.plain_text(),
                      "halign": ha, "valign": va})
    elif t == "MTEXT":
        saida.append({**base, "t": "texto", "p": _xy(e.dxf.insert), "h": round(float(e.dxf.char_height), 4),
                      "ang": round(float(e.dxf.get("rotation", 0.0) or 0.0), 4), "texto": e.plain_text(),
                      "halign": 0, "valign": 3})
    elif t in ("DIMENSION", "INSERT"):
        for v in e.virtual_entities():
            if t == "INSERT" or v.dxf.get("layer", "0") == "0":
                v.dxf.layer = e.dxf.get("layer", "0")       # o que está na camada 0 do bloco vai na da entidade
            _entidade(v, dxf, saida)
    elif t == "HATCH":
        for caminho in e.paths:
            pts = [_xy(v[:2]) for v in getattr(caminho, "vertices", [])]
            if len(pts) >= 3:
                saida.append({**base, "t": "poli", "p": pts, "fechada": True,
                              "hachura": e.dxf.get("pattern_name", "SOLID")})
    elif t == "SOLID":
        pts = [_xy(e.dxf.get(f"vtx{i}")) for i in range(4)]
        saida.append({**base, "t": "poli", "p": [pts[0], pts[1], pts[3], pts[2]], "fechada": True,
                      "hachura": "SOLID"})
    # POINT (âncoras das anotações sem geometria no DXF) e o resto: fora do desenho


def reto_de_dobras(pontos_cm) -> dict | None:
    """O ferro reto do TQS: eixo horizontal com até uma dobra ortogonal em cada ponta. Devolve o trecho reto, as dobras
    (cm, com o lado: +1 para cima, −1 para baixo) e o começo do trecho reto; None para outra forma."""
    pts = [tuple(p) for p in pontos_cm]
    if len(pts) < 2 or len(pts) > 4:
        return None
    segs = list(zip(pts, pts[1:]))
    horiz = [k for k, (a, b) in enumerate(segs) if abs(a[1] - b[1]) < 1e-3 and abs(a[0] - b[0]) > 1e-3]
    vert = [k for k, (a, b) in enumerate(segs) if abs(a[0] - b[0]) < 1e-3 and abs(a[1] - b[1]) > 1e-3]
    if len(horiz) != 1 or len(horiz) + len(vert) != len(segs):
        return None
    k = horiz[0]
    if any(v not in (k - 1, k + 1) for v in vert):
        return None
    a, b = segs[k]
    if a[0] > b[0]:                                    # da esquerda para a direita
        return reto_de_dobras(list(reversed(pts)))
    esq = segs[k - 1] if k - 1 in vert else None
    dir_ = segs[k + 1] if k + 1 in vert else None
    dobra_e = abs(esq[0][1] - esq[1][1]) if esq else 0.0
    dobra_d = abs(dir_[0][1] - dir_[1][1]) if dir_ else 0.0
    lado_e = (1 if esq[0][1] > a[1] else -1) if esq else 0
    lado_d = (1 if dir_[1][1] > b[1] else -1) if dir_ else 0
    return {"reto": round(b[0] - a[0], 4), "dobra_esq": round(dobra_e, 4), "dobra_dir": round(dobra_d, 4),
            "lado_esq": lado_e, "lado_dir": lado_d, "inicio": [round(a[0], 4), round(a[1], 4)]}


def _ferro(o, k: float) -> dict:
    f = o.ferro
    pontos = [_xy(p, k) for p in f.pontos]
    d = {"id": o.id, "marca": int(f.marca), "tipo": f.tipo, "uso": f.uso, "bitola": float(f.bitola), "aco": f.aco,
         "quantidade": int(f.quantidade), "grupos": int(getattr(f, "grupos", 1) or 1), "pontos": pontos,
         "fechada": bool(f.fechada), "conjunto": o.conjunto}
    if f.faixa:
        (x0, y0), (x1, y1), esp, *qtd = f.faixa
        d["faixa"] = {"p0": _xy((x0, y0), k), "p1": _xy((x1, y1), k), "espacamento": round(float(esp) * k, 4),
                      "quantidade": int(qtd[0]) if qtd else None}
    if getattr(f, "espacamento_chamada", None):
        d["espacamento_chamada"] = round(float(f.espacamento_chamada) * k, 4)
    if getattr(f, "comprimento_cm", None):
        d["comprimento"] = int(f.comprimento_cm)
    if f.tipo == "reto" and not f.fechada:
        d["reto"] = reto_de_dobras(pontos)
    return d


MARGEM_TEXTOS_MM = 12.0          # mm de papel em volta do ferro (e da faixa) onde os textos dele são os do ferro


def textos_do_ferro(doc) -> set[str]:
    """Ids das anotações que são os textos do próprio ferro (chamada «2 N1 ø 10 C=1048», medidas do trecho reto e das
    dobras): conjunto «N<n>» do ferro e o ponto de inserção na caixa do eixo ou da faixa dele, alargada de
    `MARGEM_TEXTOS_MM`. No EAG o ferro inteligente escreve os próprios textos; os do corte (longe do eixo) ficam."""
    m = MARGEM_TEXTOS_MM * doc.escala / 1000.0
    caixas: dict[str, list] = {}
    for o in doc.objetos:
        if o.ferro is None:
            continue
        pts = [tuple(p) for p in o.ferro.pontos]
        if o.ferro.faixa:
            pts += [tuple(o.ferro.faixa[0]), tuple(o.ferro.faixa[1])]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        caixas.setdefault(f"N{o.ferro.marca}", []).append((min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m))
    saida = set()
    for o in doc.objetos:
        a = o.anotacao
        if a is None or o.conjunto not in caixas or not a.pontos or not a.tipo.startswith(("Texto", "Cota")):
            continue
        x, y = a.pontos[-1] if a.tipo.startswith("Cota") else a.pontos[0]
        if any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in caixas[o.conjunto]):
            saida.add(o.id)
    return saida


def pacote(doc, criterios=None, tabelas=None) -> dict:
    """O pacote neutro do documento `doc` como ele entra na folha (`folha.na_folha`)."""
    from estructo.desenho import dxf_documento as dx
    from estructo.desenho import folha as fl
    no_papel = fl.na_folha(doc, criterios)
    dxf, _ = dx.exportar(no_papel, unidade="cm", tabelas=tabelas)
    k = 1.0 / dx.METROS_POR_UNIDADE["cm"]
    fora = {o.id for o in no_papel.objetos if o.ferro is not None or o.tabela is not None}
    fora |= textos_do_ferro(no_papel)
    entidades: list = []
    for e in dxf.modelspace():
        x = dx._ler_xdata(e)
        if x and len(x) >= 2 and x[1] in fora:
            continue
        _entidade(e, dxf, entidades)
    camadas = {c.dxf.name: abs(int(c.color)) for c in dxf.layers}
    ferros = sorted((_ferro(o, k) for o in no_papel.objetos if o.ferro is not None),
                    key=lambda f: (f["marca"], f["id"]))
    return {"versao": VERSAO, "nome": doc.nome, "escala": int(doc.escala), "unidade": "cm",
            "multiplicador": int(getattr(doc, "multiplicador", 1) or 1), "camadas": camadas,
            "entidades": entidades, "ferros": ferros}


def nome_de_arquivo(nome: str) -> str:
    """Nome do arquivo do detalhe («VPROT101=VPROT102» → «VPROT101-VPROT102»), só com o que o Windows aceita."""
    proibidos = '<>:"/\\|?*='
    limpo = "".join("-" if c in proibidos else c for c in nome).strip(" .")
    return limpo or "DETALHE"


def caixa(p: dict) -> tuple[float, float, float, float]:
    """(xmin, ymin, xmax, ymax) em cm do desenho do pacote (entidades e ferros)."""
    xs, ys = [], []
    for e in p["entidades"]:
        pts = e.get("p") or []
        pts = [pts] if pts and not isinstance(pts[0], list) else pts
        if "c" in e:
            pts = [[e["c"][0] - e["r"], e["c"][1] - e["r"]], [e["c"][0] + e["r"], e["c"][1] + e["r"]]]
        xs += [q[0] for q in pts]
        ys += [q[1] for q in pts]
    for f in p["ferros"]:
        xs += [q[0] for q in f["pontos"]]
        ys += [q[1] for q in f["pontos"]]
    if not xs:
        return (0.0, 0.0, 0.0, 0.0)
    return (min(xs), min(ys), max(xs), max(ys))
