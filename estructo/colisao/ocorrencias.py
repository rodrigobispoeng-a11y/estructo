"""Ocorrências de colisão (P.4a: classe C1, interpenetração; PLANEJAMENTO 12.2). Sem Qt.

C1: distância entre eixos menor que a soma dos raios envolventes, severidade grave. Exceções pelo papel das barras,
não por tolerância (12.2): estribo × longitudinal e pares declarados em contato (emenda por traspasse, feixe) só contam
quando os diâmetros NOMINAIS se interpenetram (encostar é o esperado). A mesma barra não é comparada consigo.
Uma ocorrência por par de barras, no ponto de menor folga.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.colisao import barra3d as b3
from estructo.colisao import distancia as dist
from estructo.colisao import indice

TOL = 1e-9                     # m: encostar exatamente não é interpenetração


@dataclass(frozen=True)
class Ocorrencia:
    classe: str
    severidade: str
    ids: tuple
    ponto: tuple               # meio entre os pontos mais próximos dos eixos
    distancia: float           # m, entre eixos
    limite: float              # m, soma dos raios usada
    mensagem: str


def _contato_esperado(a: b3.Barra3D, b: b3.Barra3D, contatos: set) -> bool:
    return {a.papel, b.papel} == {"estribo", "longitudinal"} or frozenset((a.id, b.id)) in contatos


def interpenetracoes(barras, contatos=(), erro_corda: float = b3.ERRO_CORDA) -> list[Ocorrencia]:
    """C1 entre as barras dadas. `contatos`: pares de ids declarados em contato (emenda, feixe)."""
    por_id = {b.id: b for b in barras}
    if len(por_id) != len(barras):
        raise ValueError("ids de barra repetidos")
    pares_contato = {frozenset(p) for p in contatos}
    caps = []
    for b in barras:
        caps += b3.capsulas(b, erro_corda, envolvente=True)
    pior: dict = {}
    for i, j in indice.pares_candidatos(caps):
        ci, cj = caps[i], caps[j]
        if ci.barra == cj.barra:
            continue
        a, b = por_id[ci.barra], por_id[cj.barra]
        if _contato_esperado(a, b, pares_contato):
            # cápsula nominal: raio nominal + a mesma flecha da corda (o que passou do envolvente)
            ri = ci.raio - (a.diametro(True) - a.bitola) / 2000.0
            rj = cj.raio - (b.diametro(True) - b.bitola) / 2000.0
        else:
            ri, rj = ci.raio, cj.raio
        d, p, q = dist.segmentos(ci.a, ci.b, cj.a, cj.b)
        limite = ri + rj
        if d >= limite - TOL:
            continue
        chave = tuple(sorted((a.id, b.id)))
        folga = d - limite
        if chave not in pior or folga < pior[chave][0]:
            # limite declarado sem a flecha: a soma dos raios das barras (nominal ou envolvente)
            nominal = _contato_esperado(a, b, pares_contato)
            lim_barras = (a.diametro(not nominal) + b.diametro(not nominal)) / 2000.0
            d_eixo = d - (limite - lim_barras)          # folga efetiva: a corda desconta a flecha (conservador)
            meio = tuple((p[k] + q[k]) / 2.0 for k in range(3))
            pior[chave] = (folga, Ocorrencia(
                "C1", "grave", chave, meio, d_eixo, lim_barras,
                f"Interpenetração entre {chave[0]} e {chave[1]}: eixos a {d_eixo * 1000:.1f} mm, mínimo "
                f"{lim_barras * 1000:.1f} mm ({'nominal' if nominal else 'envolvente'})."))
    return [o for _, o in sorted(pior.values(), key=lambda x: (x[0], x[1].ids))]


# --- P.4b: hospedeiro, C5, C3 e C2 ----------------------------------------------------------------------------------
from estructo.colisao import hospedeiro as hp  # noqa: E402

DMAX_PADRAO = 19.0             # mm, dimensão máxima do agregado graúdo (brita 1): D-151, dado do projeto


def fora_do_concreto(barras, hospedeiros, erro_corda: float = b3.ERRO_CORDA) -> list[Ocorrencia]:
    """C5: trecho do eixo da barra fora da união dos hospedeiros (grave). Uma por barra, no maior trecho de fora."""
    saida = []
    for b in barras:
        pior = None
        for c in b3.capsulas(b, erro_corda, envolvente=False):
            ints = sorted(t for h in hospedeiros for t in h.intervalos_dentro(c.a, c.b))
            fora, t = [], 0.0
            for t0, t1 in ints:
                if t0 > t + 1e-7:
                    fora.append((t, t0))
                t = max(t, t1)
            if t < 1.0 - 1e-7:
                fora.append((t, 1.0))
            comp = math.dist(c.a, c.b)
            for t0, t1 in fora:
                ext = (t1 - t0) * comp
                if ext > 1e-6 and (pior is None or ext > pior[0]):
                    m = (t0 + t1) / 2
                    pior = (ext, tuple(c.a[k] + m * (c.b[k] - c.a[k]) for k in range(3)))
        if pior:
            saida.append(Ocorrencia("C5", "grave", (b.id,), pior[1], pior[0], 0.0,
                                    f"{b.id}: {pior[0] * 100:.1f} cm de barra fora do concreto."))
    return saida


def cobrimentos(barras, hospedeiros, erro_corda: float = b3.ERRO_CORDA) -> list[Ocorrencia]:
    """C3: cobrimento (face externa do concreto à superfície da barra) abaixo do nominal do hospedeiro.
    Com o diâmetro nominal: grave. Só com o envolvente: leve (alerta, PLANEJAMENTO 12.2). Uma por barra e hospedeiro,
    no menor cobrimento. O raio da corda de uma dobra soma a flecha (conservador). A distância é à borda da união
    dos hospedeiros (faces de todos, sem os furos), não só às faces do hospedeiro onde o trecho está."""
    # a superfície externa é a borda da união: as faces de TODOS os hospedeiros, cada uma sem os furos dos vizinhos
    todas = []
    for h in hospedeiros:
        for f in hp.faces(h, hospedeiros):
            borda = f.borda()
            pts = [f.para_3d(q) for q in f.poligono]
            todas.append((f, borda, tuple(min(p[k] for p in pts) for k in range(3))
                          + tuple(max(p[k] for p in pts) for k in range(3))))
    alcance = max((h.cobrimento for h in hospedeiros), default=0.0)
    saida = []
    for b in barras:
        extra = (b.diametro(True) - b.bitola) / 2000.0
        menor: dict = {}                                     # id do hospedeiro → (cobrimento nominal, a, z)
        for c in b3.capsulas(b, erro_corda, envolvente=False):
            for h in hospedeiros:
                for t0, t1 in h.intervalos_dentro(c.a, c.b):
                    a = tuple(c.a[k] + t0 * (c.b[k] - c.a[k]) for k in range(3))
                    z = tuple(c.a[k] + t1 * (c.b[k] - c.a[k]) for k in range(3))
                    perto = c.raio + extra + alcance + 1e-6  # só as faces que podem dar aviso (nominal ou envolvente)
                    lo = tuple(min(a[k], z[k]) - perto for k in range(3))
                    hi = tuple(max(a[k], z[k]) + perto for k in range(3))
                    for f, borda, cx in todas:
                        if any(cx[k] > hi[k] or cx[k + 3] < lo[k] for k in range(3)):
                            continue
                        cob = f.distancia(a, z, borda) - c.raio
                        if h.id not in menor or cob < menor[h.id][0]:
                            menor[h.id] = (cob, a, z)
        for h in hospedeiros:
            if h.id not in menor:
                continue
            cob, a, z = menor[h.id]
            if cob < h.cobrimento - TOL:
                sev, valor, nota = "grave", cob, "."
            elif cob - extra < h.cobrimento - TOL:
                sev, valor, nota = "leve", cob - extra, " (com o diâmetro envolvente)."
            else:
                continue
            meio = tuple((a[k] + z[k]) / 2 for k in range(3))
            saida.append(Ocorrencia("C3", sev, (b.id, h.id), meio, valor, h.cobrimento,
                                    f"{b.id} em {h.id}: cobrimento {valor * 1000:.1f} mm < "
                                    f"{h.cobrimento * 1000:.0f} mm{nota}"))
    return saida


def espacamento_minimo(bitola_mm: float, vertical: bool, dmax_mm: float = DMAX_PADRAO) -> float:
    """m. NBR 6118:2023 18.3.2.2 (vigas) e 18.4.2.2 (pilares): o maior de 20 mm, ø da barra e 1,2·dmax na horizontal
    (0,5·dmax na vertical, só vigas). Feixes declarados ficam de fora (pares em contato)."""
    return max(20.0, bitola_mm, (0.5 if vertical else 1.2) * dmax_mm) / 1000.0


def espacamentos(barras, contatos=(), dmax_mm: float = DMAX_PADRAO, erro_corda: float = b3.ERRO_CORDA,
                 vertical=(0.0, 0.0, 1.0)) -> list[Ocorrencia]:
    """C2: espaço livre (nominal) entre barras longitudinais paralelas com sobreposição, abaixo do mínimo (média).
    Separação mais vertical que horizontal usa a regra vertical. Encostadas a menos que zero é C1, não C2."""
    por_id = {b.id: b for b in barras}
    pares_contato = {frozenset(p) for p in contatos}
    caps = [c for b in barras if b.papel == "longitudinal"
            for c in b3.capsulas(b, erro_corda, envolvente=False)]
    retos = [c for c in caps if isinstance(b3.curva(por_id[c.barra])[c.trecho], b3.Reto)]
    folga = 1.2 * max(dmax_mm, 20.0) / 1000.0 + max((b.bitola for b in barras), default=0) / 1000.0
    pior: dict = {}
    for i, j in indice.pares_candidatos(retos, folga=folga):
        ci, cj = retos[i], retos[j]
        if ci.barra == cj.barra or frozenset((ci.barra, cj.barra)) in pares_contato:
            continue
        di, dj = hp._sub(ci.b, ci.a), hp._sub(cj.b, cj.a)
        li, lj = math.sqrt(hp._dot(di, di)), math.sqrt(hp._dot(dj, dj))
        cosang = abs(hp._dot(di, dj)) / (li * lj)
        if cosang < math.cos(math.radians(1.0)):
            continue
        ui = tuple(x / li for x in di)
        s0, s1 = sorted((hp._dot(hp._sub(cj.a, ci.a), ui), hp._dot(hp._sub(cj.b, ci.a), ui)))
        if min(li, s1) - max(0.0, s0) <= 1e-6:                 # sem sobreposição ao longo das barras
            continue
        d, p, q = dist.segmentos(ci.a, ci.b, cj.a, cj.b)
        a, b = por_id[ci.barra], por_id[cj.barra]
        livre = d - (a.bitola + b.bitola) / 2000.0
        if livre < -TOL:
            continue
        sep = hp._sub(q, p)
        nv = math.sqrt(hp._dot(sep, sep))
        eh_vertical = nv > TOL and abs(hp._dot(sep, vertical)) / nv > math.sqrt(0.5)
        minimo = espacamento_minimo(max(a.bitola, b.bitola), eh_vertical, dmax_mm)
        if livre >= minimo - TOL:
            continue
        chave = tuple(sorted((a.id, b.id)))
        if chave not in pior or livre < pior[chave].distancia:
            meio = tuple((p[k] + q[k]) / 2 for k in range(3))
            pior[chave] = Ocorrencia(
                "C2", "media", chave, meio, livre, minimo,
                f"Espaço livre entre {chave[0]} e {chave[1]}: {livre * 1000:.1f} mm < {minimo * 1000:.1f} mm "
                f"({'vertical' if eh_vertical else 'horizontal'}).")
    return sorted(pior.values(), key=lambda o: (o.distancia - o.limite, o.ids))


def verificar(barras, hospedeiros=(), contatos=(), dmax_mm: float = DMAX_PADRAO,
              erro_corda: float = b3.ERRO_CORDA) -> list[Ocorrencia]:
    """Todas as classes prontas (C1, C2, C3, C5), graves primeiro."""
    oc = interpenetracoes(barras, contatos, erro_corda) + espacamentos(barras, contatos, dmax_mm, erro_corda)
    if hospedeiros:
        oc += fora_do_concreto(barras, hospedeiros, erro_corda) + cobrimentos(barras, hospedeiros, erro_corda)
    ordem = {"grave": 0, "media": 1, "leve": 2}
    return sorted(oc, key=lambda o: (ordem[o.severidade], o.classe, o.ids))
