"""Cortes rebatidos da planta de fôrmas lidos da prancha DXF do TQS (OBRA-3 R02 folha 023; Eng. Rodrigo, 10/12/2026:
«faltou os cortes rebatidos no estructo»). Sem Qt; ezdxf (MIT). Só lê.

A prancha de fôrmas do TQS (`*FOR*.DXF` da pasta da planta, nas coordenadas do modelo em cm, como em `cortes_dxf`)
desenha cada corte rebatido como o contorno da seção (viga e um trecho de laje) na camada SECVIGA, girado sobre a
planta em torno da linha de corte. O arquivo não guarda a linha: ela é achada pelo desenho. Para cada grupo de
polilinhas encostadas (um corte), tenta-se a linha horizontal e a vertical, nos dois sentidos, em cada coordenada dos
vértices do grupo (a linha passa pelo topo de uma laje, então por vértices do contorno), com a extensão do grupo; a
seção rebatida do modelo (`corte_rebatido.secoes_rebatidas`, tipo «local») que melhor cobre os vértices do TQS (todos a
menos de `TOLERANCIA` de uma aresta dela) fica, como `CortePlanta` tipo «local». Grupo sem encaixe fica de fora, com
aviso.
"""
from __future__ import annotations

import math
from pathlib import Path


CAMADA = "SECVIGA"
CM = 0.01
TOLERANCIA = 0.05          # m: vértice do TQS a até 5 cm de uma aresta da seção do modelo (a laje com
#                            rebaixo de 4 cm no TQS e sem ele no modelo, na Cobertura da OBRA-3)
FOLGA_GRUPO = 0.05         # m: polilinhas a menos disso são do mesmo corte
MINIMO_VERTICES = 4        # polilinha com menos vértices (as marcas de 2 pontos iguais) não é contorno


def _polilinhas(caminho) -> list[list[tuple[float, float]]]:
    import ezdxf
    try:
        doc = ezdxf.readfile(str(caminho))
    except (OSError, ezdxf.DXFError):
        return []
    saida = []
    for e in doc.modelspace():
        if e.dxf.layer.upper() != CAMADA:
            continue
        if e.dxftype() == "POLYLINE":
            pts = [(v.dxf.location.x * CM, v.dxf.location.y * CM) for v in e.vertices]
        elif e.dxftype() == "LWPOLYLINE":
            pts = [(p[0] * CM, p[1] * CM) for p in e.get_points()]
        else:
            continue
        unicos = {(round(x, 4), round(y, 4)) for x, y in pts}
        if len(unicos) >= 3 and len(pts) >= MINIMO_VERTICES:
            saida.append(pts)
    return saida


def _caixa(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _tocam(a, b, folga=FOLGA_GRUPO) -> bool:
    return a[0] <= b[2] + folga and b[0] <= a[2] + folga and a[1] <= b[3] + folga and b[1] <= a[3] + folga


def grupos(polilinhas) -> list[list[list[tuple[float, float]]]]:
    """As polilinhas juntadas por caixas encostadas (cada grupo é um corte)."""
    restantes = list(polilinhas)
    saida = []
    while restantes:
        grupo = [restantes.pop(0)]
        caixa = _caixa(grupo[0])
        mudou = True
        while mudou:
            mudou = False
            for p in list(restantes):
                c = _caixa(p)
                if _tocam(caixa, c):
                    grupo.append(p)
                    restantes.remove(p)
                    caixa = (min(caixa[0], c[0]), min(caixa[1], c[1]), max(caixa[2], c[2]), max(caixa[3], c[3]))
                    mudou = True
        saida.append(grupo)
    return saida


def _dist_segmento(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    n2 = dx * dx + dy * dy
    t = 0.0 if n2 <= 1e-18 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _arestas(secoes):
    return [(c[i], c[(i + 1) % len(c)]) for s in secoes for c in (s.contorno,) for i in range(len(c))]


def _nota(grupo, secoes) -> float | None:
    """Maior distância (m) de um vértice do TQS à seção do modelo, ou None se a seção não cobre o grupo."""
    arestas = _arestas(secoes)
    if not arestas or not any(s.tipo == "Viga" for s in secoes):
        return None
    pior = 0.0
    for pts in grupo:
        for p in pts:
            d = min(_dist_segmento(p, a, b) for a, b in arestas)
            pior = max(pior, d)
            if pior > TOLERANCIA:
                return None
    # e a seção do modelo não passa muito do grupo (a laje do modelo só até a extensão do grupo, pela linha)
    cx = _caixa([p for pts in grupo for p in pts])
    cs = _caixa([q for s in secoes for q in s.contorno])
    if cs[0] < cx[0] - TOLERANCIA or cs[1] < cx[1] - TOLERANCIA or cs[2] > cx[2] + TOLERANCIA \
            or cs[3] > cx[3] + TOLERANCIA:
        return None
    return pior


def linha_do_grupo(grupo, prismas, cota):
    """(a, b, nota) da linha de corte que reproduz o grupo, ou None."""
    from estructo import corte_rebatido as cr
    x0, y0, x1, y1 = _caixa([p for pts in grupo for p in pts])
    xs = sorted({round(p[0], 4) for pts in grupo for p in pts})
    ys = sorted({round(p[1], 4) for pts in grupo for p in pts})
    candidatos = []
    for y in ys:                                   # linha horizontal em y, de x0 a x1 (nos dois sentidos)
        candidatos += [((x0, y), (x1, y)), ((x1, y), (x0, y))]
    for x in xs:
        candidatos += [((x, y0), (x, y1)), ((x, y1), (x, y0))]
    melhor = None
    for a, b in candidatos:
        secoes = cr.secoes_rebatidas(prismas, a, b, cota, cr.TRECHO_LAJE, cr.sinal_de_leitura(a, b))
        nota = _nota(grupo, secoes)
        if nota is not None and (melhor is None or nota < melhor[2] - 1e-9):
            melhor = (a, b, nota)
    return melhor


def encaixe(grupo, vigas, vista, macicas, cota):
    """A linha do grupo pela laje como é desenhada (capa e nervuras) e, sem encaixe, pela laje cheia."""
    return linha_do_grupo(grupo, list(vigas) + list(vista), cota) or linha_do_grupo(grupo, list(vigas) + list(macicas),
                                                                                    cota)


def cortes_do_dxf(caminho, edificio, pavimento_id: str) -> tuple[list, list[str]]:
    """Os cortes rebatidos (`CortePlanta` tipo «local») da prancha DXF, e os avisos dos grupos sem encaixe."""
    from estructo.geometria.solidos import solidos_da_laje, solidos_da_laje_na_vista, solidos_da_viga
    from estructo.modelo import CortePlanta
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    instancias = edificio.instancias_de(pavimento_id) if pav is not None else []
    if not instancias:
        return [], []
    gs = grupos(_polilinhas(caminho))
    if not gs:
        return [], []
    cota = instancias[0].cota
    prismas = [s for v in pav.vigas for s in solidos_da_viga(edificio, v, pavimento_id) if s.ocorrencia == 1]
    # 10/12/2026 (OBRA-3 R02 folha 023, V306): o encaixe pelo prisma cheio da laje aceitava uma linha 4 cm ao lado
    # da do TQS (vértices internos do TQS a 4 cm das faces, abaixo da tolerância) e o corte caía numa vigota onde o
    # TQS corta a capa. Primeiro a laje como é desenhada (capa e nervuras, a mesma de `secoes_do_pavimento`); só o
    # grupo que o TQS traça com a laje cheia (simplificação dele) volta ao prisma cheio
    vista = [s for lj in pav.lajes for s in solidos_da_laje_na_vista(edificio, lj, pavimento_id, pav.aberturas)
             if s.ocorrencia == 1 and s.tipo == "Laje"]
    macicas = [s for lj in pav.lajes for s in solidos_da_laje(edificio, lj, pavimento_id, pav.aberturas)
               if s.ocorrencia == 1]
    cortes, sem = [], 0
    for g in gs:
        achado = encaixe(g, prismas, vista, macicas, cota)
        if achado is None:
            sem += 1
            continue
        a, b, _n = achado
        cortes.append(CortePlanta("", (round(a[0], 4), round(a[1], 4)), (round(b[0], 4), round(b[1], 4)), "local"))
    avisos = [f"{pav.nome}: {sem} de {len(gs)} cortes rebatidos do TQS sem encaixe no modelo"] if sem else []
    return cortes, avisos


def importar_cortes_rebatidos(edificio, pastas: dict) -> list[str]:
    """Na importação pela pasta do TQS: em cada planta sem corte rebatido, os da prancha de fôrmas dela."""
    avisos = []
    for pav in edificio.pavimentos:
        pasta = pastas.get(pav.id)
        if pasta is None or not Path(pasta).is_dir() or any(c.tipo == "local" for c in pav.cortes):
            continue
        for arq in sorted(Path(pasta).glob("*")):
            if arq.suffix.upper() != ".DXF" or "FOR" not in arq.stem.upper():
                continue
            cortes, av = cortes_do_dxf(arq, edificio, pav.id)
            avisos += av
            if cortes:
                # D-1749: a reta de cortes que cai sobre um pilar anda inteira até sair dele
                from estructo import corte_rebatido as cr
                cortes = cr.retas_fora_dos_pilares(edificio, pav.id, cortes)
                pav.cortes = list(pav.cortes) + cortes
                # 13/12/2026: corte sem título é erro grave na validação e bloqueava o processamento
                from estructo.modelo import nomear_cortes_sem_titulo
                nomear_cortes_sem_titulo(edificio)
                avisos.append(f"{pav.nome}: {len(cortes)} cortes rebatidos lidos de {arq.name}")
                break
    return avisos
