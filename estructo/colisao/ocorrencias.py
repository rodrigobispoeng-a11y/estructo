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
    mover: str | None = None   # barra que a proposta desloca (P.4d)
    direcao: tuple | None = None   # sentido unitário que afasta a barra `mover` do problema


def _sentido(de, para, eixo_barra=None) -> tuple:
    """Unitário de `de` para `para`; se coincidem, um perpendicular ao eixo da barra (ou z)."""
    v = tuple(para[k] - de[k] for k in range(3))
    n = math.sqrt(sum(x * x for x in v))
    if n > 1e-12:
        return tuple(x / n for x in v)
    e = eixo_barra or (1.0, 0.0, 0.0)
    ref = (0.0, 0.0, 1.0) if abs(e[2]) < 0.9 else (1.0, 0.0, 0.0)
    c = (e[1] * ref[2] - e[2] * ref[1], e[2] * ref[0] - e[0] * ref[2], e[0] * ref[1] - e[1] * ref[0])
    n = math.sqrt(sum(x * x for x in c))
    return tuple(x / n for x in c)


def _quem_move(a, b, p, q, ca, cb):
    """(id, sentido): move a barra de bitola menor (empate: a de id maior), para longe da outra."""
    if a.bitola < b.bitola or (a.bitola == b.bitola and a.id > b.id):
        return a.id, _sentido(q, p, _eixo(ca))
    return b.id, _sentido(p, q, _eixo(cb))


def _eixo(c):
    v = tuple(c.b[k] - c.a[k] for k in range(3))
    n = math.sqrt(sum(x * x for x in v))
    return tuple(x / n for x in v) if n > 1e-12 else None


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
            mover, sentido = _quem_move(a, b, p, q, ci, cj)
            pior[chave] = (folga, Ocorrencia(
                "C1", "grave", chave, meio, d_eixo, lim_barras,
                f"Interpenetração entre {chave[0]} e {chave[1]}: eixos a {d_eixo * 1000:.1f} mm, mínimo "
                f"{lim_barras * 1000:.1f} mm ({'nominal' if nominal else 'envolvente'}).", mover, sentido))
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
                                    f"{b.id}: {pior[0] * 100:.1f} cm de barra fora do concreto.", b.id))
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
        menor: dict = {}                     # id do hospedeiro → (cobrimento nominal, ponto, sentido)
        envm: dict = {}                      # o mesmo com o diâmetro envolvente (as nervuras só na lateral)
        # P.4e3: a ponta da barra aberta é plana (corte da barra), não a calota da cápsula: perto dela, o cilindro de
        # eixo u chega à face de normal n a d − r·√(1 − (u·n)²) (d − r na lateral, d na face do topo da barra)
        pontas = () if b.fechada else (tuple(map(float, b.pontos[0])), tuple(map(float, b.pontos[-1])))
        trechos = b3.curva(b)
        exato: dict = {}                                     # (trecho, face) → cobrimento exato da dobra ou None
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
                        t = trechos[c.trecho]
                        fator = 1.0                  # parte do raio que conta para a face (1 na lateral)
                        if isinstance(t, b3.Arco):
                            chave = (c.trecho, id(f))
                            if chave not in exato:
                                exato[chave] = _cobrimento_do_arco(t, f, b.bitola / 2000.0)
                            if exato[chave] is not None:
                                cob, ps = exato[chave]
                                _guardar(menor, envm, h.id, cob, cob - extra, ps, tuple(-x for x in f.normal))
                                continue
                        d, pf, ps = f.mais_proximo(a, z, borda)
                        if pf is None:
                            continue
                        if any(math.dist(ps, q) <= 1e-9 for q in pontas):
                            u = _eixo(c)
                            un = abs(sum(u[k] * f.normal[k] for k in range(3)))
                            fator = math.sqrt(max(0.0, 1.0 - un * un))
                        cob = d - c.raio * fator
                        sentido = _sentido(pf, ps) if d > 1e-9 else tuple(-x for x in f.normal)
                        _guardar(menor, envm, h.id, cob, cob - extra * fator, ps, sentido)
        for h in hospedeiros:
            if h.id not in menor:
                continue
            cob, ponto, sentido = menor[h.id]
            if cob < h.cobrimento - TOL:
                sev, valor, nota = "grave", cob, "."
            elif envm[h.id][0] < h.cobrimento - TOL:
                (valor, ponto, sentido), sev, nota = envm[h.id], "leve", " (com o diâmetro envolvente)."
            else:
                continue
            saida.append(Ocorrencia("C3", sev, (b.id, h.id), ponto, valor, h.cobrimento,
                                    f"{b.id} em {h.id}: cobrimento {valor * 1000:.1f} mm < "
                                    f"{h.cobrimento * 1000:.0f} mm{nota}", b.id, sentido))
    return saida


def _guardar(menor: dict, envm: dict, chave, cob: float, cob_env: float, ponto, sentido) -> None:
    if chave not in menor or cob < menor[chave][0]:
        menor[chave] = (cob, ponto, sentido)
    if chave not in envm or cob_env < envm[chave][0]:
        envm[chave] = (cob_env, ponto, sentido)


def _cobrimento_do_arco(arco: b3.Arco, f, raio: float):
    """(cobrimento exato, ponto) da dobra à face, sem a flecha das cordas: no plano da face, a distância da dobra
    p(φ) = C + R(cos φ·e1 + sen φ·e2), φ ∈ [0; θ], é −(n·(p − O)); o máximo de A cos φ + B sen φ (A = R n·e1,
    B = R n·e2) fica em φ* = atan2(B, A), se cair no arco, senão numa ponta. Vale quando o pé do ponto mais perto cai
    na região externa da face e o arco está do lado de dentro; senão None (fica a cadeia de cordas)."""
    n = f.normal
    A = arco.raio * sum(n[k] * arco.e1[k] for k in range(3))
    B = arco.raio * sum(n[k] * arco.e2[k] for k in range(3))
    candidatos = [0.0, arco.angulo]
    fi = math.atan2(B, A) % (2 * math.pi)
    if fi <= arco.angulo:
        candidatos.append(fi)
    fi = max(candidatos, key=lambda x: A * math.cos(x) + B * math.sin(x))
    p = arco.ponto(fi)
    h = sum(n[k] * (p[k] - f.origem[k]) for k in range(3))
    if h > 0 or not f.em_r(f.para_2d(p)):
        return None
    return -h - raio, p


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
            mover, sentido = _quem_move(a, b, p, q, ci, cj)
            pior[chave] = Ocorrencia(
                "C2", "media", chave, meio, livre, minimo,
                f"Espaço livre entre {chave[0]} e {chave[1]}: {livre * 1000:.1f} mm < {minimo * 1000:.1f} mm "
                f"({'vertical' if eh_vertical else 'horizontal'}).", mover, sentido)
    return sorted(pior.values(), key=lambda o: (o.distancia - o.limite, o.ids))


def verificar(barras, hospedeiros=(), contatos=(), dmax_mm: float = DMAX_PADRAO,
              erro_corda: float = b3.ERRO_CORDA) -> list[Ocorrencia]:
    """Todas as classes (C1 a C5), graves primeiro. Os nós viga–pilar saem de `nos_viga_pilar`."""
    oc = interpenetracoes(barras, contatos, erro_corda) + espacamentos(barras, contatos, dmax_mm, erro_corda)
    if hospedeiros:
        oc += fora_do_concreto(barras, hospedeiros, erro_corda) + cobrimentos(barras, hospedeiros, erro_corda)
        oc += concretagem(barras, hospedeiros)
    ordem = {"grave": 0, "media": 1, "leve": 2}
    return sorted(oc, key=lambda o: (ordem[o.severidade], o.classe, o.ids))


# --- P.4c: C4 concretagem e nó viga–pilar ---------------------------------------------------------------------------
VIBRADOR = 0.045               # m, diâmetro da agulha do vibrador (D-152, critério configurável; NBR 14931 de referência)
VERTICAL = (0.0, 0.0, 1.0)


def _maior_reto(b: b3.Barra3D):
    retos = [t for t in b3.curva(b) if isinstance(t, b3.Reto)]
    return max(retos, key=lambda t: t.comprimento) if retos else None


def _eixos_secao(h: hp.Prisma):
    """(índice do eixo horizontal, índice do eixo vertical) da seção (u = 0, v = 1) de um hospedeiro horizontal."""
    u, v, _ = h.base
    return (0, 1) if abs(hp._dot(v, VERTICAL)) >= abs(hp._dot(u, VERTICAL)) else (1, 0)


def _horizontal(h: hp.Prisma) -> bool:
    return abs(hp._dot(h.base[2], VERTICAL)) < 0.1


def concretagem(barras, hospedeiros, vibrador: float = VIBRADOR) -> list[Ocorrencia]:
    """C4 (média): numa seção de um hospedeiro horizontal (viga), nenhum vão livre entre barras vizinhas da camada de
    cima, pelo diâmetro envolvente, deixa passar a agulha do vibrador. Só a camada de cima: o concreto e o vibrador
    entram por cima (PLANEJAMENTO 12.2, C4). Varre o comprimento do hospedeiro por faixas em que o conjunto de barras
    não muda (trechos de cada barra dentro do hospedeiro), então barra corrida por vários vãos conta em cada um e
    negativos de apoios diferentes não se misturam. Não conta a abertura entre a barra da ponta e o estribo ou a
    fôrma. Pilares e lajes ficam para depois (D-152). Uma ocorrência por hospedeiro, na pior faixa."""
    saida = []
    cos1 = math.cos(math.radians(1.0))
    for h in hospedeiros:
        if not _horizontal(h):
            continue
        ih, iv = _eixos_secao(h)
        w = h.base[2]
        sinal = 1.0 if hp._dot(h.base[iv], VERTICAL) > 0 else -1.0
        pecas = []                                  # (w0, w1, horizontal, vertical, barra)
        for b in barras:
            if b.papel != "longitudinal":
                continue
            for r in b3.curva(b):
                if not isinstance(r, b3.Reto) or r.comprimento < 1e-9:
                    continue
                if abs(hp._dot(hp._unit(hp._sub(r.fim, r.inicio)), w)) < cos1:
                    continue
                for t0, t1 in h.intervalos_dentro(r.inicio, r.fim):
                    qa = h.local(tuple(r.inicio[k] + t0 * (r.fim[k] - r.inicio[k]) for k in range(3)))
                    qb = h.local(tuple(r.inicio[k] + t1 * (r.fim[k] - r.inicio[k]) for k in range(3)))
                    if abs(qb[2] - qa[2]) > 1e-6:
                        pecas.append((min(qa[2], qb[2]), max(qa[2], qb[2]), (qa[ih] + qb[ih]) / 2,
                                      sinal * (qa[iv] + qb[iv]) / 2, b))
        if len(pecas) < 2:
            continue
        cortes = sorted({p[0] for p in pecas} | {p[1] for p in pecas})
        pior = None
        for w0, w1 in zip(cortes, cortes[1:]):
            if w1 - w0 < 1e-6:
                continue
            wm = (w0 + w1) / 2
            ativas = [p for p in pecas if p[0] <= wm <= p[1]]
            if len(ativas) < 2:
                continue
            topo = max(p[3] for p in ativas)
            tol = max(p[4].bitola for p in ativas) / 2000.0
            camada = sorted((p for p in ativas if p[3] >= topo - tol), key=lambda p: p[2])
            if len(camada) < 2:
                continue
            maior = max((q[2] - p[2]) - (p[4].diametro(True) + q[4].diametro(True)) / 2000.0
                        for p, q in zip(camada, camada[1:]))
            if maior < vibrador - TOL and (pior is None or maior < pior[0]):
                pior = (maior, camada, wm)
        if pior:
            maior, camada, wm = pior
            ids = tuple(sorted({p[4].id for p in camada}))
            loc = [0.0, 0.0, wm]
            loc[ih] = sum(p[2] for p in camada) / len(camada)
            loc[iv] = sinal * camada[0][3]
            saida.append(Ocorrencia(
                "C4", "media", (h.id,) + ids, h.global_(tuple(loc)), maior, vibrador,
                f"{h.id}: a camada de cima ({len(camada)} barras) não deixa vão para o vibrador: maior vão livre "
                f"{maior * 1000:.1f} mm < {vibrador * 1000:.0f} mm."))
    return saida


@dataclass(frozen=True)
class NoVigaPilar:
    """Negativos de duas vigas cruzando sobre um pilar (PLANEJAMENTO 12.3) e a proposta de prioridade de camadas."""
    pilar: str
    elementos: tuple                  # as duas vigas
    cruzamentos: tuple                # ((id da barra de uma, id da barra da outra), ...)
    ponto: tuple
    descida: dict                     # viga → quanto desce (m) se passar por baixo; é a perda em d dos negativos
    por_cima: str
    por_baixo: str
    mensagem: str


def _br(v: float, casas: int = 1) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _altura(h) -> float:
    if h is None:
        return 0.0
    _, iv = _eixos_secao(h)
    vals = [p[iv] for p in h.contorno]
    return max(vals) - min(vals)


def nos_viga_pilar(barras, hospedeiros) -> list[NoVigaPilar]:
    """Nós com negativos de duas vigas que se cruzam em planta dentro de um pilar e se interpenetram (C1 pelo
    envolvente). Para cada viga: quanto ela desce se passar por baixo (o bastante para todos os cruzamentos do nó).
    Proposta (D-152, hipótese): fica por cima a viga mais alta; com alturas iguais, desce a que perde menos d; com
    descidas iguais, fica por cima a de negativo mais grosso. O efeito em d volta ao dimensionamento como
    "necessita verificação", nunca é absorvido em silêncio (12.3)."""
    hosp = {h.id: h for h in hospedeiros}
    pilares = [h for h in hospedeiros if abs(hp._dot(h.base[2], VERTICAL)) > 0.9]
    retos = []
    for b in barras:
        r = _maior_reto(b)
        if b.elemento is None or b.papel != "longitudinal" or r is None:
            continue
        d = hp._unit(hp._sub(r.fim, r.inicio))
        if abs(hp._dot(d, VERTICAL)) < 0.05:
            retos.append((b, r, d))
    grupos: dict = {}
    for i, (a, ra, da) in enumerate(retos):
        for b, rb, db in retos[i + 1:]:
            if a.elemento == b.elemento or abs(hp._dot(da, db)) > 0.7:
                continue
            t = hp._cruza(ra.inicio[:2], ra.fim[:2], rb.inicio[:2], rb.fim[:2])
            if t is None:
                continue
            x = tuple(ra.inicio[k] + t * (ra.fim[k] - ra.inicio[k]) for k in range(3))
            # cota do eixo de b no cruzamento em planta
            lb = math.hypot(rb.fim[0] - rb.inicio[0], rb.fim[1] - rb.inicio[1])
            sb = math.hypot(x[0] - rb.inicio[0], x[1] - rb.inicio[1]) / lb
            zb = rb.inicio[2] + sb * (rb.fim[2] - rb.inicio[2])
            ponto = (x[0], x[1], (x[2] + zb) / 2)
            pil = next((p for p in pilares if p.contem(ponto)), None)
            if pil is None:
                continue
            lim = (a.diametro(True) + b.diametro(True)) / 2000.0
            if abs(x[2] - zb) >= lim - TOL:    # P.4e2: só o cruzamento que colide (a armadura de baixo da viga
                continue                       # passa em planta sob o negativo da outra, longe dele)
            if a.elemento > b.elemento:
                a, b, za, zb2 = b, a, zb, x[2]
            else:
                za, zb2 = x[2], zb
            chave = (pil.id, a.elemento, b.elemento)
            g = grupos.setdefault(chave, {"pares": [], "pontos": [], "desce": {a.elemento: 0.0, b.elemento: 0.0},
                                          "bit": {a.elemento: 0.0, b.elemento: 0.0}})
            g["pares"].append((a.id, b.id))
            g["pontos"].append(ponto)
            g["desce"][a.elemento] = max(g["desce"][a.elemento], lim - (zb2 - za))
            g["desce"][b.elemento] = max(g["desce"][b.elemento], lim - (za - zb2))
            g["bit"][a.elemento] = max(g["bit"][a.elemento], a.bitola)
            g["bit"][b.elemento] = max(g["bit"][b.elemento], b.bitola)
    saida = []
    for (pil, ea, eb), g in sorted(grupos.items()):
        desce = {e: max(0.0, v) for e, v in g["desce"].items()}

        def chave(e):          # menor chave = fica por cima
            return (-round(_altura(hosp.get(e)), 9), -round(desce[e], 12), -g["bit"][e], e)
        cima, baixo = sorted((ea, eb), key=chave)
        n = len(g["pontos"])
        ponto = tuple(sum(p[k] for p in g["pontos"]) / n for k in range(3))
        saida.append(NoVigaPilar(
            pil, (ea, eb), tuple(g["pares"]), ponto, desce, cima, baixo,
            f"Nó {pil}: negativos de {ea} e {eb} se cruzam. Proposta: {cima} por cima; {baixo} desce "
            f"{_br(desce[baixo] * 1000)} mm e perde o mesmo na altura útil d dos negativos (necessita verificação). "
            f"Alternativa: {baixo} por cima e {cima} desce {_br(desce[cima] * 1000)} mm."))
    return saida
