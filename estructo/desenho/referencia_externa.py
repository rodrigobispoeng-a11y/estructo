"""Referência externa (Modelo › Planta › Referência externa, thread «Interface e funções», 15/11/2026). Sem Qt.

O DXF da arquitetura (ou de outro projeto) entra na planta como um `DesenhoPlanta` "Detalhe" com o conteúdo marcado
`tamanho_real` (`e_referencia`): uma cópia da geometria (linhas, polilinhas, círculos e arcos, também os de dentro de blocos) em m do modelo, sem fator
de escala (`DetalheTipico.tamanho_real`). A cópia fica no projeto, como o detalhe típico, para abrir igual em outra
máquina; «Ligar/desligar referências» esconde todas. Textos, cotas e hachuras do DXF ficam de fora (hipótese D-392,
item 10: a referência é fundo de lançamento, não desenho a emitir).

Unidade: a do cabeçalho do DXF ($INSUNITS: 4 mm, 5 cm, 6 m, 1 polegada, 2 pé); sem unidade (0), a escolhida na janela
(padrão m). Polilinha com arco (bulge) entra com os vértices ligados por retas (hipótese D-392, item 10).
"""
from __future__ import annotations

import math
from pathlib import Path

UNIDADES_DXF = {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0}       # $INSUNITS → m
NOMES_UNIDADE = {"mm": 0.001, "cm": 0.01, "m": 1.0}
COR_REFERENCIA = "#9E9E9E"


def e_referencia(desenho) -> bool:
    """O desenho é uma referência externa (detalhe com a geometria em tamanho real)."""
    return getattr(desenho, "tipo", "") == "Detalhe" and isinstance(getattr(desenho, "conteudo", None), dict) \
        and bool(desenho.conteudo.get("tamanho_real"))


def unidade_do_arquivo(documento) -> float | None:
    """Fator para m pelo $INSUNITS do cabeçalho; None quando o DXF não diz (0 ou ausente)."""
    return UNIDADES_DXF.get(int(documento.header.get("$INSUNITS", 0) or 0))


def _no_mundo(ent, x: float, y: float, z: float = 0.0) -> tuple[float, float]:
    """Ponto do sistema da entidade (OCS: CIRCLE, ARC, LWPOLYLINE e POLYLINE 2D) no sistema global (WCS). Bloco
    espelhado gera extrusão (0, 0, −1): sem a conversão, a geometria cai do outro lado da origem."""
    p = ent.ocs().to_wcs((x, y, z))
    return (p[0], p[1])


def _primitivas_da_entidade(ent, f: float, profundidade: int = 0) -> list:
    from estructo.desenho.detalhes_tipicos import Primitiva
    tipo = ent.dxftype()
    if tipo == "LINE":                                    # LINE já é global
        a, b = ent.dxf.start, ent.dxf.end
        return [Primitiva("Linha", [(a.x * f, a.y * f), (b.x * f, b.y * f)])]
    if tipo == "LWPOLYLINE":
        z = ent.dxf.elevation
        pts = [tuple(c * f for c in _no_mundo(ent, x, y, z)) for x, y in ent.get_points("xy")]
        return [Primitiva("Polilinha", pts, fechada=bool(ent.closed))] if len(pts) >= 2 else []
    if tipo == "POLYLINE" and not ent.is_3d_polyline and not ent.is_polygon_mesh and not ent.is_poly_face_mesh:
        pts = [tuple(c * f for c in _no_mundo(ent, v.dxf.location.x, v.dxf.location.y, v.dxf.location.z))
               for v in ent.vertices]
        return [Primitiva("Polilinha", pts, fechada=bool(ent.is_closed))] if len(pts) >= 2 else []
    if tipo in ("CIRCLE", "ARC"):
        c = ent.dxf.center
        cx, cy = _no_mundo(ent, c.x, c.y, c.z)
        r = ent.dxf.radius
        if tipo == "CIRCLE":
            return [Primitiva("Círculo", [(cx * f, cy * f)], raio=r * f)]
        a0, a1 = math.radians(ent.dxf.start_angle), math.radians(ent.dxf.end_angle)
        varredura = (a1 - a0) % (2 * math.pi) or 2 * math.pi
        # o arco vai anti-horário no OCS; com o z do OCS para baixo ele é horário no global: o início global é o fim
        pontas = [_no_mundo(ent, c.x + r * math.cos(a), c.y + r * math.sin(a), c.z) for a in (a0, a1)]
        de = pontas[0] if ent.dxf.extrusion[2] >= 0 else pontas[1]
        inicio = math.atan2(de[1] - cy, de[0] - cx) % (2 * math.pi)
        return [Primitiva("Arco", [(cx * f, cy * f)], raio=r * f, inicio=inicio, varredura=varredura)]
    if tipo == "INSERT" and profundidade < 8:
        saida = []
        for sub in ent.virtual_entities():
            saida.extend(_primitivas_da_entidade(sub, f, profundidade + 1))
        return saida
    return []


def primitivas_do_dxf(caminho: str | Path, unidade: str = "m") -> tuple[list, float]:
    """(primitivas em m, fator usado). `unidade` vale só quando o DXF não diz a dele."""
    import ezdxf
    documento = ezdxf.readfile(str(caminho))
    f = unidade_do_arquivo(documento) or NOMES_UNIDADE[unidade]
    prims = []
    for ent in documento.modelspace():
        prims.extend(_primitivas_da_entidade(ent, f))
    return prims, f


def desenho_da_referencia(caminho: str | Path, unidade: str = "m", insercao=(0.0, 0.0)):
    """O `DesenhoPlanta` da referência, com o ponto de inserção (m) somado às coordenadas do DXF."""
    from estructo.desenho.detalhes_tipicos import ESCALA_PADRAO, DetalheTipico, para_dict
    from estructo.modelo.comandos import ComandoRecusado
    from estructo.modelo.elementos import DesenhoPlanta
    try:
        prims, _f = primitivas_do_dxf(caminho, unidade)
    except (OSError, ValueError) as erro:
        raise ComandoRecusado(f"não foi possível ler o DXF: {erro}") from erro
    except Exception as erro:                     # ezdxf.DXFStructureError e afins: arquivo que não é DXF
        raise ComandoRecusado(f"não foi possível ler o DXF ({type(erro).__name__})") from erro
    if not prims:
        raise ComandoRecusado("o DXF não tem linhas, polilinhas, círculos nem arcos no espaço do modelo")
    nome = Path(caminho).stem
    detalhe = DetalheTipico(nome=f"REF {nome}", categoria="Referências", escala=ESCALA_PADRAO, primitivas=prims,
                            descricao=str(Path(caminho).name), tamanho_real=True)
    return DesenhoPlanta(tipo="Detalhe", nome=detalhe.nome, texto=detalhe.nome,
                         pontos=[(float(insercao[0]), float(insercao[1]))], cor=COR_REFERENCIA,
                         conteudo=para_dict(detalhe))


def inserir_referencia(edificio, pavimento_id: str, caminho: str | Path, unidade: str = "m", insercao=(0.0, 0.0)):
    """Comando de domínio: a referência na planta (Ctrl+Z tira)."""
    from estructo.modelo.comandos import criar
    return criar(edificio, desenho_da_referencia(caminho, unidade, insercao), pavimento_id)
