"""Interferências entre a estrutura e os IFC das outras disciplinas (federação BIM, 28/11/2026). Sem Qt.

Cada sólido da estrutura (os recortados da `Cena3D.exibidos`: prisma reto, contorno em planta com furos, de z0 a z1)
contra cada malha de IFC de outra disciplina (tubo, duto, eletrocalha, parede…). Primeiro a caixa envolvente (descarta
quase tudo); depois pontos amostrados na malha (vértices e pontos ao longo das arestas, a cada `passo`) que caem DENTRO
do prisma, recuado de `folga` (tolerância de modelagem; o toque na face não é interferência). Um tubo que atravessa a
viga tem os vértices fora dela (nas pontas), mas os pontos das arestas longas caem dentro: por isso as arestas são
amostradas. Saída: uma `Interferencia` por par, com o ponto médio dos pontos dentro (para a marcação/BCF) e a
profundidade aproximada (maior distância de um ponto dentro até a face do prisma).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import numpy as np


@dataclass(frozen=True)
class Interferencia:
    elemento_id: str          # sólido da estrutura
    prisma_id: str
    tipo: str                 # Pilar, Viga, Laje…
    ifc_guid: str
    ifc_classe: str           # IfcPipeSegment, IfcDuctSegment…
    ifc_nome: str
    ponto: tuple              # m, centro dos pontos dentro
    profundidade: float       # m


def _dentro_poligono(px: np.ndarray, py: np.ndarray, poligono) -> np.ndarray:
    """Teste par-ímpar do raio (ponto no polígono), vetorizado."""
    dentro = np.zeros(px.shape, bool)
    pts = list(poligono)
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        cruza = (y1 > py) != (y2 > py)
        with np.errstate(divide="ignore", invalid="ignore"):
            xc = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
        dentro ^= cruza & (px < xc)
    return dentro


def _distancia_bordas(px, py, poligono) -> np.ndarray:
    """Menor distância em planta de cada ponto às arestas do polígono."""
    d = np.full(px.shape, np.inf)
    pts = list(poligono)
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        ux, uy = x2 - x1, y2 - y1
        n2 = ux * ux + uy * uy or 1e-12
        t = np.clip(((px - x1) * ux + (py - y1) * uy) / n2, 0.0, 1.0)
        d = np.minimum(d, np.hypot(px - (x1 + t * ux), py - (y1 + t * uy)))
    return d


def amostrar(vertices: np.ndarray, triangulos: np.ndarray, passo: float = 0.05) -> np.ndarray:
    """Vértices + pontos ao longo das arestas dos triângulos a cada `passo` (m) + centroides."""
    v = np.asarray(vertices, float)
    t = np.asarray(triangulos, int).reshape(-1, 3)
    saida = [v]
    if len(t):
        saida.append(v[t].mean(axis=1))
        arestas = np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1), axis=0)
        a, b = v[arestas[:, 0]], v[arestas[:, 1]]
        n = np.maximum(1, np.ceil(np.linalg.norm(b - a, axis=1) / passo).astype(int))
        longas = n > 1
        for i in np.nonzero(longas)[0]:
            u = np.linspace(0.0, 1.0, n[i] + 1)[1:-1, None]
            saida.append(a[i] + u * (b[i] - a[i]))
    return np.vstack(saida)


def interferencias(prismas: Iterable, malhas: Iterable, folga: float = 0.01, passo: float = 0.05) -> list[Interferencia]:
    """Os pares (sólido da estrutura, elemento de IFC) que se cruzam além da `folga` (m)."""
    prismas = list(prismas)
    caixas = []
    for p in prismas:
        c = np.asarray(p.contorno, float)
        caixas.append((c[:, 0].min(), c[:, 1].min(), float(p.z0), c[:, 0].max(), c[:, 1].max(), float(p.z1)))
    caixas = np.asarray(caixas) if caixas else np.zeros((0, 6))
    saida: list[Interferencia] = []
    for m in malhas:
        v = np.asarray(m.vertices, float)
        if not len(v):
            continue
        lo, hi = v.min(axis=0), v.max(axis=0)
        perto = np.nonzero((caixas[:, 0] < hi[0] - folga) & (caixas[:, 3] > lo[0] + folga) &
                           (caixas[:, 1] < hi[1] - folga) & (caixas[:, 4] > lo[1] + folga) &
                           (caixas[:, 2] < hi[2] - folga) & (caixas[:, 5] > lo[2] + folga))[0]
        if not len(perto):
            continue
        amostra = amostrar(v, m.triangulos, passo)
        for i in perto:
            p = prismas[i]
            x0, y0, z0, x1, y1, z1 = caixas[i]
            q = amostra[(amostra[:, 0] > x0) & (amostra[:, 0] < x1) & (amostra[:, 1] > y0) & (amostra[:, 1] < y1) &
                        (amostra[:, 2] > z0 + folga) & (amostra[:, 2] < z1 - folga)]
            if not len(q):
                continue
            ok = _dentro_poligono(q[:, 0], q[:, 1], p.contorno)
            for furo in getattr(p, "furos", ()) or ():
                ok &= ~_dentro_poligono(q[:, 0], q[:, 1], furo)
            dist = _distancia_bordas(q[:, 0], q[:, 1], p.contorno)
            ok &= dist > folga
            if not ok.any():
                continue
            q, dist = q[ok], dist[ok]
            prof = float(np.max(np.minimum(dist, np.minimum(q[:, 2] - z0, z1 - q[:, 2]))))
            saida.append(Interferencia(p.elemento_id, p.id, p.tipo, m.guid, m.classe, m.nome,
                                       tuple(float(c) for c in q.mean(axis=0)), prof))
    return saida


def anotacoes(achados: Iterable[Interferencia], disciplina: str, nomes: dict[str, str], existentes=(),
              pavimentos: dict[str, str] | None = None, data: str = "", autor: str = "") -> list:
    """Uma anotação de compatibilização por interferência nova (a mesma peça × o mesmo elemento de IFC não se repete
    entre rodadas: a chave «IFC [guid]» fica na descrição). A L1 de outro pavimento é outra peça (MA.4). Marcação «Texto»
    no ponto da interferência."""
    from estructo.modelo.anotacoes import Anotacao, Marcacao
    ja = {(a.descricao.split("IFC [", 1)[1].split("]", 1)[0], a.elemento, a.pavimento_id or "") for a in existentes
          if "IFC [" in (a.descricao or "")}
    saida, vistos = [], set()
    for i in achados:
        nome = nomes.get(i.elemento_id) or i.tipo
        pavimento = (pavimentos or {}).get(i.prisma_id, "")
        chave = (i.ifc_guid, nome, pavimento)
        if chave in ja or (i.ifc_guid, nome, "") in ja or chave in vistos:       # sem pavimento: anotação sem andar
            continue
        vistos.add(chave)
        rotulo = i.ifc_nome or i.ifc_classe
        x, y, z = i.ponto
        saida.append(Anotacao(
            titulo=f"Interferência {nome} × {rotulo}",
            descricao=(f"{i.ifc_classe} «{rotulo}» atravessa {i.tipo.lower()} {nome} (profundidade ≈ "
                       f"{i.profundidade * 100:.0f} cm). IFC [{i.ifc_guid}]. Ponto ({x:.2f}; {y:.2f}; {z:.2f}) m."),
            categoria="Verificação", status="Pendente", autor=autor, data=data, origem="Vista 3D",
            disciplina=disciplina, elemento=nome,
            pavimento_id=pavimento,
            marcacoes=[Marcacao(tipo="Texto", pontos=[(x, y, z), (x + 0.3, y + 0.3, z + 0.3)], texto=nome)]))
    return saida


# ------------------------------------------------------------------ furos de passagem sugeridos (28/11/2026)
FOLGA_BAINHA = 0.05      # m, D-932 (hipótese): furo = diâmetro externo do tubo + 5 cm (bainha e montagem)


def furos_sugeridos(achados: Iterable[Interferencia], edificio, malhas, prismas,
                    folga: float = FOLGA_BAINHA) -> tuple:
    """Para cada tubo/duto HORIZONTAL que atravessa uma viga, um `FuroViga` circular na viga (mesma convenção do
    lançamento manual, J.3b: posição ao longo do eixo a partir do 1º ponto, referência «Eixo», distância do meio da
    altura da viga ao centro do furo, positiva para cima). Diâmetro = a dimensão do tubo na seção (a 2ª maior da caixa
    do elemento do IFC) + `folga`. A verificação normativa do furo (NBR 6118, 13.2.5.1) é a das vigas (VIG-09/VIG-10)
    no processamento; aqui só a sugestão. Tubo vertical (a maior dimensão é a altura) não vira furo de viga: aviso.
    Um furo por planta, viga e posição (± 5 cm), mesmo que a planta se repita ou a verificação
    rode de novo. Devolve (pares (pavimento_id, furo),
    avisos)."""
    from estructo.modelo import FuroViga
    from estructo.modelo.elementos import posicao_na_viga
    por_guid = {m.guid: m for m in malhas}
    meios = {p.id: (float(p.z0) + float(p.z1)) / 2 for p in prismas}
    plantas = {p.id: p for p in getattr(edificio, "pavimentos", ())}
    pares, avisos = [], []
    feitos = [(pid, f.viga_id, f.posicao) for pid, p in plantas.items() for f in getattr(p, "furos_viga", ())]      # MA.4: os já criados
    for i in achados:
        if i.tipo != "Viga":
            continue
        m = por_guid.get(i.ifc_guid)
        pav = None
        for pid, p in plantas.items():
            if any(v.id == i.elemento_id for v in getattr(p, "vigas", ())):
                pav = p
                break
        if m is None or pav is None:
            continue
        viga = next(v for v in pav.vigas if v.id == i.elemento_id)
        dims = np.asarray(m.vertices, float).max(axis=0) - np.asarray(m.vertices, float).min(axis=0)
        ordem = np.argsort(dims)[::-1]
        rotulo = i.ifc_nome or i.ifc_classe
        if ordem[0] == 2:
            avisos.append(f"{rotulo} atravessa {viga.nome} na vertical: não é furo de viga (veja shaft ou laje).")
            continue
        diametro = round(float(dims[ordem[1]]) + folga, 3)
        # o eixo do tubo: no sentido do comprimento dele, o ponto da interferência; no outro, o centro da caixa
        centro = (np.asarray(m.vertices, float).min(axis=0) + np.asarray(m.vertices, float).max(axis=0)) / 2
        ponto = [float(i.ponto[0]), float(i.ponto[1])]
        outro = 1 - int(ordem[0])
        ponto[outro] = float(centro[outro])
        s = round(posicao_na_viga(viga, ponto), 3)
        if any(f[0] == pav.id and f[1] == viga.id and abs(f[2] - s) <= 0.05 for f in feitos):
            continue
        feitos.append((pav.id, viga.id, s))
        z = np.asarray(m.vertices, float)[:, 2]
        centro_z = float((z.min() + z.max()) / 2)
        meio = meios.get(i.prisma_id)
        usados = {f.nome for f in pav.furos_viga} | {f.nome for pid, f in pares if pid == pav.id}
        n = 1
        while f"F{n}" in usados:
            n += 1
        pares.append((pav.id, FuroViga(f"F{n}", viga_id=viga.id, posicao=s, formato="Circular", largura=diametro,
                                        altura=diametro, referencia="Eixo",
                                        distancia=round(centro_z - meio, 3) if meio is not None else 0.0)))
    return pares, avisos

