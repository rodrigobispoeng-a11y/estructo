"""Vibração do piso de steel deck com o caminhar de pessoas (AS.9l2, D-4124): NBR 8800:2024, Anexo I, pelo método simplificado (I.2). Sem Qt.

Dois modos: no A as vigas secundárias vibram entre as principais; no B as principais vibram entre os pilares e levam as secundárias. De cada um saem a
frequência, a massa que se move e a aceleração de pico, comparada com o limite do uso do piso. Distâncias em m, cargas em kN/m², inércias em m⁴. Os itens
são os do índice da norma (I.1 a I.4); no texto do anexo eles aparecem como I.5 a I.8.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.aco.materiais import E

FASE = "Vibração"
SEM_USO = "Não verificar"
EC = 38_000.0                                 # MPa, módulo dinâmico do concreto de densidade normal (I.1.7)
G = 9.81
PESSOA = 0.750                                # kN
MINIMA, MAXIMA = 3.0, 9.0                     # Hz, onde vale o método (I.2.1)
DA_ESTRUTURA, DO_FORRO = 0.010, 0.010         # Tabela I.2
ACO = 77.0                                    # kN/m³
PSI = 0.1                                     # I.1.5; zero onde as pessoas andam sem parar ou param carros


@dataclass(frozen=True)
class Uso:
    amortecimento: float                      # Tabela I.2, além do da estrutura
    limite: float                             # m/s², Tabela I.3
    psi: float = PSI


USOS = {
    "Escritório com divisórias baixas": Uso(0.010, 0.050),
    "Escritório de andar corrido": Uso(0.005, 0.050),
    "Escola": Uso(0.010, 0.050),
    "Loja": Uso(0.010, 0.050),
    "Residência ou hotel": Uso(0.010, 0.050),
    "Hospital: quartos e atendimento": Uso(0.010, 0.025),
    "Hospital: cirurgia e laboratório": Uso(0.010, 0.006),
    "Circulação de público": Uso(0.0, 0.150, 0.0),
    "Garagem": Uso(0.005, 0.150, 0.0),
    "Passarela interna": Uso(0.005, 0.150, 0.0),
    "Passarela externa": Uso(0.005, 0.200, 0.0),
}
DIVISORIAS = {"Nenhuma": 0.0, "Poucas": 0.020, "Muitas, perto do meio do piso": 0.050}                 # Tabela I.2: até o teto


@dataclass(frozen=True)
class Secundaria:
    vao: float
    b: float                                  # distância às vizinhas
    inercia: float                            # mista, com o concreto inteiro
    borda: bool = False                       # da laje, sem ligação com a fachada


@dataclass(frozen=True)
class Principal:
    vao: float
    espacos: int                              # ne: quantos espaços entre secundárias cabem no vão
    inercia: float
    borda: bool = False


@dataclass(frozen=True)
class Resposta:
    frequencia: float                         # Hz
    massa: float                              # kg
    aceleracao: float                         # m/s²


# --- as contas ------------------------------------------------------------------------------------------------------
def frequencia(delta: float) -> float:
    """I.2.2, com o deslocamento em m."""
    return 18 / math.sqrt(1000 * delta)


def pico(f0: float, massa: float, beta: float) -> float:
    """I.2.4. Acima de 9 Hz a conta fica na de 9 Hz, a maior aceleração que o método dá dali para cima."""
    return 0.55 * 1000 * PESSOA * math.exp(-0.35 * min(f0, MAXIMA)) / (2 * massa * beta)


def largura_da_secundaria(q: Secundaria, laje: float, ao_longo_das_principais: float) -> float:
    """Bb (I.2.3); `laje`: a inércia dela por metro, em aço; `ao_longo_das_principais`: np·Lp."""
    return min((1.0 if q.borda else 2.0) * q.vao * (laje * q.b / q.inercia) ** 0.25, 2 / 3 * ao_longo_das_principais)


def largura_da_principal(p: Principal, q: Secundaria, ao_longo_das_secundarias: float) -> float:
    """Bp (I.2.3); `ao_longo_das_secundarias`: nb·Lb."""
    if p.borda:
        return 2 / 3 * q.vao
    return min(1.8 * p.vao * (q.inercia * q.vao / (p.inercia * q.b)) ** 0.25, 2 / 3 * ao_longo_das_secundarias)


def modo_a(q: Secundaria, laje: float, w: float, extensao: float, beta: float) -> Resposta:
    """As secundárias entre as principais; `w`: kN/m² que se move, `extensao`: np·Lp."""
    delta = w * q.b / (384 * E * 1000) * (5 * q.vao ** 4 / q.inercia + q.b ** 3 / laje)                   # Tabela I.1
    massa = 500 * w / G * q.vao * largura_da_secundaria(q, laje, extensao)
    f0 = frequencia(delta)
    return Resposta(f0, massa, pico(f0, massa, beta))


def modo_b(p: Principal, q: Secundaria, laje: float, w: float, extensoes: tuple[float, float], beta: float) -> Resposta:
    """As principais entre os pilares com as secundárias engastadas nelas; `extensoes`: np·Lp e nb·Lb."""
    ne, k = p.espacos, w * q.b / (384 * E * 1000)
    da_principal = {2: 8 * ne ** 3, 3: 368 * ne ** 3 / 27}.get(ne, 5 * ne ** 4) * q.b ** 3 * q.vao / p.inercia
    f0 = frequencia(k * (da_principal + q.vao ** 4 / q.inercia + q.b ** 3 / laje))
    bb = largura_da_secundaria(q, laje, extensoes[0])
    kappa = min(max(p.vao / bb, 0.5), 1.0)
    db = k * q.vao ** 4 / q.inercia
    dp = kappa * w * q.vao / (E * 1000 * p.inercia) * ({2: q.b * p.vao ** 3 / 48, 3: 23 * q.b * p.vao ** 3 / 648}.get(ne, 5 * p.vao ** 4 / 384))
    mb, mp = q.vao * bb, p.vao * largura_da_principal(p, q, extensoes[1])
    massa = 500 * w / G * (db * mb + dp * mp) / (db + dp)
    return Resposta(f0, massa, pico(f0, massa, beta))


def viga_com_laje(area: float, inercia: float, altura: float, b: float, tc: float, hf: float) -> float:
    """m⁴ em aço: o perfil com a laje acima da fôrma, sem fissura e sem deslizar, como o anexo permite mesmo sem pinos (I.1.7 e nota da Tabela I.1)."""
    bn, yg = b * EC / E, tc + hf + altura / 2
    y = (bn * tc ** 2 / 2 + area * yg) / (bn * tc + area)
    return bn * tc ** 3 / 12 + bn * tc * (y - tc / 2) ** 2 + inercia + area * (yg - y) ** 2


# --- as do edifício -------------------------------------------------------------------------------------------------
NO_APOIO = 0.30                               # m: do nó à peça ou ao pilar que a segura
IRREGULAR = 1.2                               # razão entre o maior e o menor espaço das secundárias no vão da principal


@dataclass
class DaArea:
    itens: list = field(default_factory=list)
    sem_verificar: list[str] = field(default_factory=list)
    notas: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _Vao:
    """Um vão de viga na face: a linha em que ela está, de onde a onde e quem a segura («» é pilar)."""
    apoio: object
    a: float
    b: float
    segura: tuple[str, str]


def _pilares(edificio, face) -> list[tuple[float, float]]:
    """(t, s) dos pilares que chegam ao nível da face."""
    from estructo.modelo.encosto_longarinas import _das_barras, pilares_do
    o, z = face.pontos[0], face.pontos[0][2] - face.afastamento
    u = [(b - a) / face.s[-1] for a, b in zip(face.pontos[0], face.pontos[-1])]
    return [tuple(float(sum((x - y) * d for x, y, d in zip(p.eixo, o, eixo))) for eixo in (face.t, u))
            for p in (*pilares_do(edificio), *_das_barras(edificio.barras_metalicas)) if p.z0 < z - 0.5 and p.z1 > z - 1.0]


def _uma_por_linha(apoios) -> list:
    """Duas peças na mesma linha: vale a viga."""
    from estructo.modelo import fechamentos as fc
    saida: list = []
    for a in sorted(apoios, key=lambda a: a.tipo != "Viga"):
        if not any(abs(a.s - b.s) <= fc.NA_LINHA and min(a.t1, b.t1) - max(a.t0, b.t0) > fc.NA_LINHA for b in saida):
            saida.append(a)
    return sorted(saida, key=lambda a: a.s)


def _altura(edificio, a) -> float:
    peca = a.peca(edificio)[0]
    if peca.perfil:
        from estructo.aco.secoes import secao
        return secao(peca.perfil).h
    return getattr(peca, "h", 0.0)


def _segura(edificio, p, a) -> bool:
    """Se `p` segura `a` no cruzamento: a que acaba ali se apoia na outra; as duas passando, a mais baixa se apoia na mais alta."""
    acaba = [min(abs(x.t0 - y.s), abs(x.t1 - y.s)) <= NO_APOIO for x, y in ((a, p), (p, a))]
    return acaba[0] if acaba[0] != acaba[1] else _altura(edificio, p) >= _altura(edificio, a)


def _vaos(edificio, a, cruzam, pilares, ao_longo: bool) -> list[_Vao]:
    """Os vãos da peça `a`, entre pilares e as peças de `cruzam` que a seguram. `ao_longo`: ela corre ao longo das nervuras."""
    nos = {round(q[ao_longo], 4): "" for q in pilares if abs(q[not ao_longo] - a.s) <= NO_APOIO and a.t0 - NO_APOIO <= q[ao_longo] <= a.t1 + NO_APOIO}
    for p in cruzam:
        if a.t0 - NO_APOIO <= p.s <= a.t1 + NO_APOIO and p.t0 - NO_APOIO <= a.s <= p.t1 + NO_APOIO and \
                all(abs(p.s - x) > NO_APOIO for x, quem in nos.items() if not quem) and _segura(edificio, p, a):
            nos[p.s] = p.nome
    xs = sorted(nos)
    return [_Vao(a, x, y, (nos[x], nos[y])) for x, y in zip(xs, xs[1:]) if y - x > 2 * NO_APOIO]


def _vizinhas(a, todas, de: float, ate: float, fim: float) -> tuple[float | None, float | None, float, float]:
    """(m até a vizinha de cada lado, ou None; m de laje que trabalha com a peça de cada lado, sem o limite do vão)."""
    lado = [x.s - a.s for x in todas if x is not a and abs(x.s - a.s) > NO_APOIO and min(x.t1, ate) - max(x.t0, de) > (ate - de) / 2]
    antes, depois = max((x for x in lado if x < 0), default=None), min((x for x in lado if x > 0), default=None)
    return (None if antes is None else -antes, depois, max(a.s, 0.0) if antes is None else -antes / 2, max(fim - a.s, 0.0) if depois is None else depois / 2)


def do_edificio(edificio, v: dict, faces, q, d) -> DaArea:
    """A pior situação de cada verificação na área de valores `v`; `q`: as cargas por área; `d`: os dados da chapa no catálogo."""
    from estructo.aco import laje_mista as lm
    from estructo.modelo import produtos_fechamento as pr
    from estructo.unidades import formatar_numero as num
    r, uso = DaArea(), USOS.get(v["vibracao"])
    if uso is None:
        return r
    produto, _variante = pr.do_painel(v)
    beta = DA_ESTRUTURA + uso.amortecimento + (DO_FORRO if v["vibracao_forro"] else 0.0) + DIVISORIAS[v["vibracao_divisorias"]]
    laje = lm.inercia_sem_fissura(produto, d, v["laje"], E / EC)
    carga = q.permanente + uso.psi * q.sobrecarga
    piores: dict[str, tuple[Resposta, str]] = {}
    for face in faces:
        _da_face(edificio, face, r, piores, dict(laje=laje, w=carga, beta=beta, tc=v["laje"] - produto.altura, hf=produto.altura, na_fachada=v["vibracao_fachada"]))
    for vigas in ("secundárias", "principais"):
        if f"f {vigas}" not in piores:
            continue
        r.itens.append(lm.Item(FASE, f"Frequência mínima, vigas {vigas}", MINIMA, piores[f"f {vigas}"][0].frequencia, "Hz", "I.1.6 e I.2.2"))
        texto = f"{piores[f'f {vigas}'][1]} tem a menor frequência, {num(piores[f'f {vigas}'][0].frequencia, 1)} Hz"
        if a := piores.get(f"a {vigas}"):
            r.itens.append(lm.Item(FASE, f"Aceleração, vigas {vigas}", a[0].aceleracao, uso.limite, "m/s²", "I.2.4 e I.4"))
            texto += f"; {a[1]}, a maior aceleração, com {num(a[0].massa / 1000, 1)} t em movimento a {num(a[0].frequencia, 1)} Hz"
        r.notas.append(f"Vibração das vigas {vigas}: {texto}.")
    if r.itens:
        r.notas.append(f"Vibração com o caminhar de pessoas: {num(carga, 2)} kN/m² da laje e do piso mais os perfis, amortecimento de {num(100 * beta, 1)}\u00a0%. Ginástica, dança "
                       "e máquinas pedem análise dinâmica (I.1.3).")
    elif not r.sem_verificar:
        r.sem_verificar.append("a vibração: nenhuma viga de aço da área tem vão entre pilares ou outras vigas")
    r.sem_verificar, r.notas = list(dict.fromkeys(r.sem_verificar)), list(dict.fromkeys(r.notas))
    return r


def _da_face(edificio, face, r: DaArea, piores: dict, dados: dict) -> None:
    from estructo.aco.secoes import secao
    extensoes = float(face.s[-1]), float(face.regiao.bounds[2])                            # ao longo das principais e das secundárias
    pilares, laje, beta = _pilares(edificio, face), dados["laje"], dados["beta"]
    donos, paralelas = _uma_por_linha(face.donos), _uma_por_linha(face.paralelas)

    def perfil(a):
        nome = a.peca(edificio)[0].perfil
        return secao(nome) if nome else None

    def inercia(a, vao, lados) -> float:
        s = perfil(a)
        return viga_com_laje(s.area, s.ix, s.h, sum(min(vao / 8, x) for x in lados), dados["tc"], dados["hf"])       # L.2.2.1

    def guardar(chave: str, resposta: Resposta, quem: str) -> None:
        f, a = f"f {chave}", f"a {chave}"
        if f not in piores or resposta.frequencia < piores[f][0].frequencia:
            piores[f] = resposta, quem
        if resposta.frequencia >= MINIMA and (a not in piores or resposta.aceleracao > piores[a][0].aceleracao):
            piores[a] = resposta, quem

    secundarias: list[tuple[_Vao, Secundaria]] = []
    for a in donos:
        vaos = _vaos(edificio, a, paralelas, pilares, False)
        if perfil(a) is None:
            r.sem_verificar.append(f"a vibração em {a.nome}, que é de concreto")
            continue
        if not vaos or vaos[0].a - max(a.t0, 0.0) > NO_APOIO or min(a.t1, extensoes[1]) - vaos[-1].b > NO_APOIO:
            r.sem_verificar.append(f"a vibração em {a.nome}, com ponta em balanço ou que segue para fora da área")
        for t in vaos:
            antes, depois, *lados = _vizinhas(a, donos, t.a, t.b, extensoes[0])
            if antes is None and depois is None:
                r.sem_verificar.append(f"a vibração em {a.nome}, sem outra viga ao lado")
                continue
            q = Secundaria(t.b - t.a, max(x for x in (antes, depois) if x is not None), inercia(a, t.b - t.a, lados), antes is None or depois is None)
            secundarias.append((t, q))
            if q.borda and dados["na_fachada"]:
                continue
            guardar("secundárias", modo_a(q, laje, dados["w"] + ACO * perfil(a).area / q.b, extensoes[0], beta), a.nome)
    for p in paralelas:
        for t in _vaos(edificio, p, donos, pilares, True):
            nela = [(o, q) for o, q in secundarias if p.nome in o.segura and t.a + NO_APOIO < o.apoio.s < t.b - NO_APOIO
                    and min(abs(o.a - p.s), abs(o.b - p.s)) <= NO_APOIO]
            if not nela:
                continue
            if perfil(p) is None:
                r.sem_verificar.append(f"a vibração em {p.nome}, que é de concreto")
                continue
            if any(t.segura):
                r.sem_verificar.append(f"a vibração em {p.nome}, que se apoia em {' e '.join(sorted({x for x in t.segura if x}))} e não em pilares")
                continue
            onde = sorted({round(o.apoio.s, 2) for o, _q in nela})
            espacos = [y - x for x, y in zip([t.a, *onde], [*onde, t.b])]
            um_lado = len({(o.a + o.b) / 2 > p.s for o, _q in nela}) == 1
            if um_lado and dados["na_fachada"]:
                continue
            if max(espacos) > IRREGULAR * min(espacos):
                r.sem_verificar.append(f"a vibração em {p.nome}, com as vigas secundárias em espaços diferentes (o método é para piso regular)")
                continue
            lados = _vizinhas(p, paralelas, t.a, t.b, extensoes[1])[2:]
            viga, vao = Principal(t.b - t.a, len(espacos), inercia(p, t.b - t.a, lados), um_lado), t.b - t.a
            for o, q in nela:
                q = Secundaria(q.vao, vao / len(espacos), q.inercia, q.borda)
                w = dados["w"] + ACO * (perfil(o.apoio).area / q.b + perfil(p).area / q.vao)
                guardar("principais", modo_b(viga, q, laje, w, extensoes, beta), p.nome)
