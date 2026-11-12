"""Cadastro de detalhe típico pela importação de DXF (J.20b, pedido de 11/11/2026 20h22). Sem Qt; usa o ezdxf (MIT).

O DXF de um detalhe está em tamanho real, na unidade do desenho ($INSUNITS: mm, cm ou m; sem unidade, a escolhida pelo
usuário, padrão cm, como os desenhos do TQS). O detalhe guarda metros do objeto (estructo.desenho.detalhes_tipicos):
- coordenadas: p_m = (p − canto) × u, com u = metros por unidade e o canto de baixo à esquerda da geometria
  como origem do detalhe;
- altura de texto: h_mm de papel = h × u × 1000 / escala (texto de 5 cm num detalhe a 1:20 sai com 2,5 mm).

Entram: LINE, LWPOLYLINE e POLYLINE (com os arcos dos bulges), CIRCLE, ARC, ELLIPSE e SPLINE (aproximadas por
polilinha), TEXT e MTEXT, DIMENSION linear e alinhada, HATCH (contornos poligonais) e INSERT (bloco explodido). O resto
é contado no relatório e fica de fora (hipótese D-89)."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from estructo.desenho import detalhes_tipicos as dt

METROS_POR_UNIDADE = {"mm": 0.001, "cm": 0.01, "m": 1.0}
_INSUNITS = {4: "mm", 5: "cm", 6: "m"}
TOLERANCIA_CURVA_M = 0.002          # erro máximo da polilinha que aproxima elipse e spline (2 mm do objeto)


def _extremos(p: dt.Primitiva) -> list[tuple[float, float]]:
    """Pontos que limitam a primitiva: vértices; círculo pelos quatro quadrantes; arco pelas pontas e pelos quadrantes
    que a varredura cruza."""
    if p.tipo not in ("Círculo", "Arco"):
        return list(p.pontos)
    (cx, cy), r = p.pontos[0], p.raio
    if p.tipo == "Círculo":
        return [(cx - r, cy), (cx + r, cy), (cx, cy - r), (cx, cy + r)]
    a0, varr = p.inicio, p.varredura
    if varr < 0:
        a0, varr = a0 + varr, -varr
    angulos = [a0, a0 + varr] + [k * math.pi / 2 for k in range(-4, 9)
                                 if a0 - 1e-12 <= k * math.pi / 2 <= a0 + varr + 1e-12]
    return [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in angulos]


@dataclass
class Relatorio:
    unidade: str = "cm"
    da_unidade_do_arquivo: bool = False
    importados: Counter = field(default_factory=Counter)
    ignorados: Counter = field(default_factory=Counter)

    def resumo(self) -> str:
        partes = [f"{n} {t}" for t, n in sorted(self.importados.items())]
        texto = "Importados: " + (", ".join(partes) if partes else "nada")
        if self.ignorados:
            texto += ". Fora: " + ", ".join(f"{n} {t}" for t, n in sorted(self.ignorados.items()))
        return texto + f". Unidade: {self.unidade}" + (" (do arquivo)" if self.da_unidade_do_arquivo else "") + "."


def unidade_do_arquivo(doc) -> str | None:
    return _INSUNITS.get(int(doc.header.get("$INSUNITS", 0) or 0))


def _entidades(espaco):
    """As entidades, com os blocos (INSERT) explodidos na posição do desenho."""
    for e in espaco:
        if e.dxftype() == "INSERT":
            try:
                yield from _entidades(list(e.virtual_entities()))
            except Exception:                              # bloco que o ezdxf não explode: conta como fora
                yield e
        else:
            yield e


def importar(origem, nome: str, categoria: str, escala: int = dt.ESCALA_PADRAO,
             unidade: str | None = None) -> tuple[dt.DetalheTipico, Relatorio]:
    """`origem`: caminho do DXF ou documento do ezdxf. `unidade` manda sobre a do arquivo; sem nenhuma das duas, cm."""
    import ezdxf
    from estructo.modelo.elementos import DesenhoPlanta
    doc = origem if hasattr(origem, "modelspace") else ezdxf.readfile(str(Path(origem)))
    do_arquivo = unidade_do_arquivo(doc)
    rel = Relatorio(unidade=unidade or do_arquivo or "cm", da_unidade_do_arquivo=unidade is None and do_arquivo is not None)
    if rel.unidade not in METROS_POR_UNIDADE:
        raise ValueError(f"unidade desconhecida: {rel.unidade}")
    u = METROS_POR_UNIDADE[rel.unidade]
    mm_papel = u * 1000.0 / escala                       # mm de papel por unidade do desenho (alturas de texto)
    brutos = []                                          # (tipo, dados) em unidades do desenho

    def poli(pontos, fechada=False):
        pts = [(float(p[0]), float(p[1])) for p in pontos]
        if len(pts) >= 2:
            brutos.append(("prim", dt.Primitiva("Polilinha", pts, fechada=fechada)))
            rel.importados["polilinha"] += 1

    def arco(e):
        c = e.dxf.center
        ini, fim = e.dxf.start_angle % 360.0, e.dxf.end_angle % 360.0
        varr = (fim - ini) % 360.0 or 360.0
        brutos.append(("prim", dt.Primitiva("Arco", [(c.x, c.y)], raio=float(e.dxf.radius),
                                            inicio=math.radians(ini), varredura=math.radians(varr))))
        rel.importados["arco"] += 1

    for e in _entidades(doc.modelspace()):
        t = e.dxftype()
        if t == "LINE":
            a, b = e.dxf.start, e.dxf.end
            brutos.append(("prim", dt.Primitiva("Linha", [(a.x, a.y), (b.x, b.y)])))
            rel.importados["linha"] += 1
        elif t in ("LWPOLYLINE", "POLYLINE"):
            if t == "POLYLINE" and not e.is_2d_polyline:
                rel.ignorados[t] += 1
                continue
            tem_bulge = (any(abs(b) > 1e-12 for *_x, b in e.get_points("xyseb")) if t == "LWPOLYLINE"
                         else any(abs(v.dxf.bulge) > 1e-12 for v in e.vertices))
            if not tem_bulge:
                pts = ([(x, y) for x, y, *_r in e.get_points("xy")] if t == "LWPOLYLINE"
                       else [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices])
                poli(pts, bool(e.closed if t == "LWPOLYLINE" else e.is_closed))
            else:                                        # com arcos: explode em linhas e arcos
                for sub in e.virtual_entities():
                    if sub.dxftype() == "LINE":
                        a, b = sub.dxf.start, sub.dxf.end
                        brutos.append(("prim", dt.Primitiva("Linha", [(a.x, a.y), (b.x, b.y)])))
                        rel.importados["linha"] += 1
                    elif sub.dxftype() == "ARC":
                        arco(sub)
        elif t == "CIRCLE":
            c = e.dxf.center
            brutos.append(("prim", dt.Primitiva("Círculo", [(c.x, c.y)], raio=float(e.dxf.radius))))
            rel.importados["círculo"] += 1
        elif t == "ARC":
            arco(e)
        elif t in ("ELLIPSE", "SPLINE"):
            pts = [(p.x, p.y) for p in e.flattening(TOLERANCIA_CURVA_M / u)]
            poli(pts, bool(getattr(e, "closed", False)))
        elif t in ("TEXT", "MTEXT"):
            texto = e.plain_text() if t == "MTEXT" else e.dxf.text
            if not texto.strip():
                continue
            p = e.dxf.insert
            altura = float(e.dxf.char_height if t == "MTEXT" else e.dxf.height)
            ang = math.radians(float(e.dxf.get("rotation", 0.0) or 0.0))
            brutos.append(("anot", DesenhoPlanta(tipo="Texto", texto=texto, pontos=[(p.x, p.y)],
                                                 altura_texto=max(0.1, altura * mm_papel), angulo=ang)))
            rel.importados["texto"] += 1
        elif t == "DIMENSION":
            tipo_dim = e.dimtype & 0x0F
            if tipo_dim not in (0, 1):                   # 0: linear (girada), 1: alinhada
                rel.ignorados["DIMENSION (não linear)"] += 1
                continue
            p1, p2, pos = e.dxf.defpoint2, e.dxf.defpoint3, e.dxf.defpoint
            texto = e.dxf.get("text", "") or ""
            texto = "" if texto in ("<>", " ") else texto
            if tipo_dim == 0:
                rot = float(e.dxf.get("angle", 0.0) or 0.0) % 180.0
                if abs(rot) < 1e-6 or abs(rot - 90.0) < 1e-6:
                    orient = "horizontal" if abs(rot) < 1e-6 else "vertical"
                    brutos.append(("anot", DesenhoPlanta(tipo="Cota linear", pontos=[(p1.x, p1.y), (p2.x, p2.y),
                                                         (pos.x, pos.y)], orientacao=orient, texto=texto)))
                    rel.importados["cota"] += 1
                    continue
                # linear girada: mede na direção do ângulo; vira alinhada com o segundo ponto projetado nela
                d = (math.cos(math.radians(rot)), math.sin(math.radians(rot)))
                proj = (p2.x - p1.x) * d[0] + (p2.y - p1.y) * d[1]
                if abs(proj) <= 1e-9:
                    rel.ignorados["DIMENSION (nula)"] += 1
                    continue
                brutos.append(("anot", DesenhoPlanta(tipo="Cota alinhada", pontos=[
                    (p1.x, p1.y), (p1.x + proj * d[0], p1.y + proj * d[1]), (pos.x, pos.y)], texto=texto)))
                rel.importados["cota"] += 1
                continue
            brutos.append(("anot", DesenhoPlanta(tipo="Cota alinhada", pontos=[(p1.x, p1.y), (p2.x, p2.y),
                                                 (pos.x, pos.y)], texto=texto)))
            rel.importados["cota"] += 1
        elif t == "HATCH":
            solida = bool(e.dxf.solid_fill)
            entrou = False
            for caminho in e.paths:
                vertices = getattr(caminho, "vertices", None)
                if vertices and len(vertices) >= 3 and not any(abs(v[2]) > 1e-12 for v in vertices if len(v) > 2):
                    brutos.append(("anot", DesenhoPlanta(tipo="Hachura", pontos=[(v[0], v[1]) for v in vertices],
                                                         padrao_hachura="Sólida" if solida else "Diagonal",
                                                         opacidade=1.0 if solida else 0.45)))
                    entrou = True
            if entrou:
                rel.importados["hachura"] += 1
            else:
                rel.ignorados["HATCH (contorno curvo)"] += 1
        else:
            rel.ignorados[t] += 1
    # canto de baixo à esquerda da geometria (as cotas e textos podem ficar fora, como no CAD); sem geometria, o das
    # anotações
    xs, ys = [], []
    for tipo, obj in brutos:
        if tipo == "prim":
            for x, y in _extremos(obj):
                xs.append(x)
                ys.append(y)
    if not xs:
        for _tipo, obj in brutos:
            for x, y in obj.pontos:
                xs.append(x)
                ys.append(y)
    if not xs:
        raise ValueError("o DXF não tem nada que entre num detalhe (" + rel.resumo() + ")")
    x0, y0 = min(xs), min(ys)

    def m(p):
        return ((p[0] - x0) * u, (p[1] - y0) * u)
    prims, anots = [], []
    for tipo, obj in brutos:
        obj.pontos = [m(p) for p in obj.pontos]
        if tipo == "prim":
            obj.raio *= u
            prims.append(obj)
        else:
            anots.append(obj)
    detalhe = dt.DetalheTipico(nome=nome, categoria=categoria, escala=escala, primitivas=prims, anotacoes=anots,
                               descricao=f"Importado do DXF ({rel.unidade})")
    erros = dt.validar_detalhe(detalhe)
    if erros:
        raise ValueError("; ".join(erros))
    return detalhe, rel
