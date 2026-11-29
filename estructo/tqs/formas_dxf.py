"""T.4a: a planta de fôrmas do modelo importado comparada com a fôrma do TQS (`<planta>\\FOR<nnnn>.DXF`). Sem Qt.

Camadas do DXF de fôrmas do TQS V22 (pelo `LAYERST.DAT` da planta; conferidas no FOR0004.DXF do edifício de
conferência, fora do repositório), em cm:
- contornos dos pilares: PILARES (passa), PILMOR (morre), PILNASC (nasce), em polilinha fechada ou círculo;
- nome e seção do pilar: NOMEPIL e DIMPIL (a seção logo abaixo do nome, «19/30»);
- nome e seção da viga: NOMEVIGA e DIMVIGA (uma seção por trecho, junto do eixo).

A comparação usa as figuras da planta do Estructo (`planta.figuras_da_planta`), as mesmas da tela e do DXF de fôrmas.
Tolerância de posição PROVISÓRIA (D-798): 1 mm.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from pathlib import Path

CAMADA_DA_SITUACAO = {"passa": "PILARES", "morre": "PILMOR", "nasce": "PILNASC"}
CAMADAS_PILAR = tuple(CAMADA_DA_SITUACAO.values())
TOLERANCIA_M = 0.001            # D-798 (provisória): o modelo e o DXF saem do mesmo modelo do TQS
DISTANCIA_SECAO_PILAR = 0.50    # m: a seção (DIMPIL) logo abaixo do nome (18 cm no FOR0004)
FOLGA_ETIQUETA = 0.30           # m: etiqueta perto de um cruzamento pode ser da viga do lado
DISTANCIA_PAREAMENTO = 0.50     # m: centro de um contorno diferente que ainda é o do mesmo pilar
CM = 0.01


@dataclass(frozen=True)
class FormasTQS:
    pilares: tuple[tuple[str, tuple[tuple[float, float], ...]], ...]      # (camada, contorno em m)
    circulos: tuple[tuple[str, tuple[float, float], float], ...]          # (camada, centro, raio), m
    textos: dict = field(default_factory=dict)                            # camada → [(texto, ponto em m)]


@dataclass(frozen=True)
class Diferenca:
    tipo: str               # "pilar" ou "viga"
    elemento: str           # nome
    mensagem: str


def ler_formas(caminho: str | Path) -> FormasTQS:
    import ezdxf
    doc = ezdxf.readfile(str(caminho))
    pilares, circulos, textos = [], [], {}
    for e in doc.modelspace():
        camada = e.dxf.layer.upper()
        tipo = e.dxftype()
        if camada in CAMADAS_PILAR and tipo in ("POLYLINE", "LWPOLYLINE"):
            pts = [(p[0] * CM, p[1] * CM) for p in (e.points() if tipo == "LWPOLYLINE" else
                                                    (v.dxf.location for v in e.vertices))]
            if len(pts) > 1 and math.dist(pts[0], pts[-1]) <= 1e-9:
                pts = pts[:-1]
            if len(pts) >= 3:
                pilares.append((camada, tuple(pts)))
        elif camada in CAMADAS_PILAR and tipo == "CIRCLE":
            c = e.dxf.center
            circulos.append((camada, (c[0] * CM, c[1] * CM), e.dxf.radius * CM))
        elif tipo in ("TEXT", "MTEXT") and camada in ("NOMEPIL", "DIMPIL", "NOMEVIGA", "DIMVIGA"):
            texto = e.plain_text().strip()          # «%%c30» do TEXT vira «Ø30», como no Estructo
            p = e.dxf.insert
            textos.setdefault(camada, []).append((texto, (p[0] * CM, p[1] * CM)))
    return FormasTQS(tuple(pilares), tuple(circulos), textos)


def _mesmo_contorno(a, b, tol: float) -> bool:
    return len(a) == len(b) and all(any(math.dist(p, q) <= tol for q in b) for p in a)


def _distancia_polilinha(p, pontos) -> float:
    from estructo.geometria import poligonos as pg
    if len(pontos) == 1:
        return math.dist(p, pontos[0])
    return min(pg.distancia_ponto_segmento(p, tuple(a), tuple(b)) for a, b in itertools.pairwise(pontos))


def _secoes_da_viga(viga) -> set[str]:
    from estructo.modelo.elementos import secoes_ao_longo
    return {f"{round(b * 100):g}/{round(h * 100):g}" for _s, b, h in secoes_ao_longo(viga)}


def _desnivel_cm(texto: str) -> int | None:
    """«-20» ou «30» (só o número, em cm) é o desnível do topo da viga na fôrma do TQS; «19/30» não é."""
    try:
        return int(texto)
    except ValueError:
        return None


def _desniveis_da_viga(viga) -> set[int]:
    """Desníveis da viga como a fôrma do TQS escreve (cm, positivo para cima): `dfs` e, na rampa, `dfs_fim`."""
    return {round(-d * 100) for d in (viga.dfs, viga.dfs_fim) if d is not None}


def _texto_desniveis(viga) -> str:
    return ", ".join(f"{d:g} cm" for d in sorted(_desniveis_da_viga(viga)))


def nomes_na_forma(planta_ldf) -> tuple[dict[str, str], set[str]]:
    """Pelo LDF da planta: o nome que a fôrma do TQS escreve em cada viga com título (`V901 'PAR1'` → «PAR1», as
    cortinas do Guilherme-Anna) e as vigas fictícias (`FIC`), que a fôrma não nomeia."""
    titulos = {v.nome: v.titulo for v in planta_ldf.vigas if v.titulo}
    return titulos, {v.nome for v in planta_ldf.vigas if v.ficticia}


def comparar(edificio, pavimento_id: str, formas: FormasTQS, tol: float = TOLERANCIA_M,
             titulos: dict[str, str] | None = None, ficticias: set[str] = frozenset()) -> list[Diferenca]:
    """As diferenças da planta do Estructo (ocorrência 1) com a fôrma do TQS: contorno e situação de cada pilar, nome e
    seção dos pilares, nome, seção e desnível das vigas. `titulos` e `ficticias` vêm de `nomes_na_forma` (o Estructo
    guarda o número do LDF). Vazio = as duas fôrmas conferem."""
    from estructo import planta
    from estructo.geometria import poligonos as pg
    figs = [f for f in planta.figuras_da_planta(edificio, pavimento_id, "Nenhum") if f.camada == "ativo"]
    pilares = [f for f in figs if f.tipo == "Pilar"]
    saida: list[Diferenca] = []
    usados: set[int] = set()
    usados_c: set[int] = set()
    pendentes = []
    for f in pilares:
        contorno = tuple(tuple(q) for q in f.contornos[0])
        camada = CAMADA_DA_SITUACAO.get(f.situacao, "PILARES")
        achado = next((k for k, (_c, c) in enumerate(formas.pilares) if k not in usados
                       and _mesmo_contorno(contorno, c, tol)), None)
        if achado is None and formas.circulos:
            cx, cy = pg.centroide(list(contorno))
            raio = math.sqrt(abs(pg.area_assinada(list(contorno))) / math.pi)
            k = next((k for k, (_c, c, r) in enumerate(formas.circulos) if k not in usados_c
                      and math.dist(c, (cx, cy)) <= tol and abs(r - raio) <= tol), None)
            if k is not None:
                usados_c.add(k)
                if formas.circulos[k][0] != camada:
                    saida.append(Diferenca("pilar", f.nome, f"{f.nome}: camada {formas.circulos[k][0]} no TQS × "
                                           f"{camada} no Estructo ({f.situacao})"))
                continue
        if achado is None:
            pendentes.append((f, contorno, camada))
            continue
        usados.add(achado)
        if formas.pilares[achado][0] != camada:
            saida.append(Diferenca("pilar", f.nome, f"{f.nome}: camada {formas.pilares[achado][0]} no TQS × {camada} "
                                   f"no Estructo ({f.situacao})"))
    # pilar sem contorno igual: o contorno livre mais próximo (mesmo número de vértices, centro a ≤ 0,50 m) é o dele,
    # deslocado ou com outra seção; uma diferença só, e o contorno do TQS conta como usado
    for f, contorno, camada in pendentes:
        cm = pg.centroide(list(contorno))
        livres = [(math.dist(cm, pg.centroide(list(c))), k) for k, (_c, c) in enumerate(formas.pilares)
                  if k not in usados and len(c) == len(contorno)]
        livres = [x for x in livres if x[0] <= DISTANCIA_PAREAMENTO]
        if livres:
            d, k = min(livres)
            usados.add(k)
            desvio = max(min(math.dist(p, q) for q in formas.pilares[k][1]) for p in contorno)
            saida.append(Diferenca("pilar", f.nome, f"{f.nome}: contorno do Estructo difere do da fôrma do TQS em até "
                                   f"{desvio * 100:.1f} cm (centro a {d * 100:.1f} cm; tolerância provisória "
                                   f"{tol * 1000:g} mm)"))
        else:
            saida.append(Diferenca("pilar", f.nome, f"{f.nome}: contorno do Estructo não está na fôrma do TQS "
                                   f"(tolerância provisória {tol * 1000:g} mm)"))
    for k, (camada, c) in enumerate(formas.pilares):
        if k not in usados:
            cx, cy = pg.centroide(list(c))
            saida.append(Diferenca("pilar", "", f"contorno de pilar ({camada}) na fôrma do TQS sem pilar no Estructo, "
                                   f"em ({cx:.2f}; {cy:.2f}) m"))
    for k, (camada, c, _r) in enumerate(formas.circulos):
        if k not in usados_c:
            saida.append(Diferenca("pilar", "", f"pilar circular ({camada}) na fôrma do TQS sem pilar no Estructo, "
                                   f"em ({c[0]:.2f}; {c[1]:.2f}) m"))
    # nomes e seções dos pilares
    nomes_tqs = formas.textos.get("NOMEPIL", [])
    dims = formas.textos.get("DIMPIL", [])
    por_nome = {f.nome: f for f in pilares}
    for nome, p in nomes_tqs:
        f = por_nome.get(nome)
        if f is None:
            saida.append(Diferenca("pilar", nome, f"{nome}: pilar da fôrma do TQS que não está na planta do Estructo"))
            continue
        abaixo = [(math.dist(p, q), t) for t, q in dims if q[1] < p[1] and math.dist(p, q) <= DISTANCIA_SECAO_PILAR]
        if abaixo:
            dim = min(abaixo)[1]
            if dim.split()[0] != f.dimensao.split()[0]:
                saida.append(Diferenca("pilar", nome, f"{nome}: seção {f.dimensao} no Estructo × {dim} no TQS"))
    for nome in sorted(set(por_nome) - {t for t, _p in nomes_tqs}):
        if nomes_tqs:
            saida.append(Diferenca("pilar", nome, f"{nome}: pilar sem nome na fôrma do TQS"))
    # vigas
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    vigas = [v for v in pav.vigas if len(getattr(v, "pontos", []) or []) >= 2]
    titulos = titulos or {}
    nomes_v = {t for t, _p in formas.textos.get("NOMEVIGA", [])}
    for nome in sorted(nomes_v - {titulos.get(v.nome, v.nome) for v in vigas}):
        saida.append(Diferenca("viga", nome, f"{nome}: viga da fôrma do TQS que não está na planta do Estructo"))
    if nomes_v:
        for v in sorted(vigas, key=lambda v: v.nome):
            if titulos.get(v.nome, v.nome) not in nomes_v and v.nome not in ficticias:
                saida.append(Diferenca("viga", v.nome, f"{v.nome}: viga sem nome na fôrma do TQS"))
    # etiquetas das vigas: a seção «b/h» e, logo abaixo, o desnível do topo em cm («-20» = 20 cm abaixo, «30» = 30 cm
    # acima; `Viga.dfs` positivo para baixo). A etiqueta é de uma das vigas mais próximas (perto de um cruzamento, a
    # do lado também conta: até `FOLGA_ETIQUETA` além da mais próxima)
    for texto, p in formas.textos.get("DIMVIGA", []):
        if not vigas:
            break
        sec = texto.split()[0] if texto.split() else texto
        dist = sorted((_distancia_polilinha(p, [tuple(q) for q in v.pontos]), k) for k, v in enumerate(vigas))
        perto = [vigas[k] for d, k in dist if d <= dist[0][0] + FOLGA_ETIQUETA]
        v = perto[0]
        desnivel = _desnivel_cm(sec)
        if desnivel is not None:
            if not any(desnivel in _desniveis_da_viga(w) for w in perto):
                saida.append(Diferenca("viga", v.nome, f"{v.nome}: desnível {_texto_desniveis(v)} no Estructo × "
                                       f"{sec} cm no TQS (etiqueta em ({p[0]:.2f}; {p[1]:.2f}) m)"))
            continue
        if not any(sec in _secoes_da_viga(w) for w in perto):
            secoes = _secoes_da_viga(v)
            saida.append(Diferenca("viga", v.nome, f"{v.nome}: seção {', '.join(sorted(secoes))} no Estructo × {sec} "
                                   f"no TQS (etiqueta em ({p[0]:.2f}; {p[1]:.2f}) m)"))
    return saida
