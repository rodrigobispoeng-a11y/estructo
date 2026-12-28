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
    "Hospital: cirurgia e laboratório": Uso(0.0, 0.006),                    # a tabela só dá amortecimento a atendimento e internação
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
    menor: float = 0.0                        # a menor distância, quando não é igual dos dois lados: conta na massa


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
    return min((1.0 if q.borda else 2.0) * q.vao * (laje * (q.menor or q.b) / q.inercia) ** 0.25, 2 / 3 * ao_longo_das_principais)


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
NA_FACHADA = 0.60                             # m: a laje que passa mais que isto da viga de borda põe a fachada longe dela
SEM_APOIO = "com ponta em balanço, sem apoio reconhecido ou que segue para fora da área"
IRREGULAR = 1.2                               # razão entre o maior e o menor espaço das secundárias no vão da principal


@dataclass
class DaArea:
    itens: list = field(default_factory=list)
    sem_verificar: list[str] = field(default_factory=list)
    notas: list[str] = field(default_factory=list)
    na_fachada: list[str] = field(default_factory=list)      # as vigas dispensadas


@dataclass(frozen=True)
class _Linha:
    """Peças que seguem uma à outra na mesma reta; `juntas`: onde uma acaba, com as pontas."""
    s: float
    t0: float
    t1: float
    pecas: tuple                              # os `Apoio`
    juntas: tuple[float, ...]

    @property
    def nome(self) -> str:
        return " e ".join(dict.fromkeys(a.nome for a in self.pecas))

    def em(self, a: float, b: float) -> list:
        return [x for x in self.pecas if min(x.t1, b) - max(x.t0, a) > 1e-3]


@dataclass(frozen=True)
class _Vao:
    """Um vão da linha, de onde a onde, e as linhas que o seguram (None é pilar)."""
    linha: _Linha
    a: float
    b: float
    segura: tuple

    @property
    def nome(self) -> str:
        return " e ".join(dict.fromkeys(x.nome for x in self.linha.em(self.a, self.b)))


def _pilares(edificio, face) -> list[tuple[float, float]]:
    """(t, s) dos pilares que chegam ao nível da face."""
    from estructo.modelo.encosto_longarinas import _das_barras, pilares_do
    o, z = face.pontos[0], face.pontos[0][2] - face.afastamento
    u = [(b - a) / face.s[-1] for a, b in zip(face.pontos[0], face.pontos[-1])]
    return [tuple(float(sum((x - y) * d for x, y, d in zip(p.eixo, o, eixo))) for eixo in (face.t, u))
            for p in (*pilares_do(edificio), *_das_barras(edificio.barras_metalicas)) if p.z0 < z - 0.5 and p.z1 > z - 1.0]


def _linhas(apoios) -> list[_Linha]:
    """As peças em linhas. Duas no mesmo lugar: vale a viga."""
    from estructo.modelo import fechamentos as fc
    pecas: list = []
    for a in sorted(apoios, key=lambda a: a.tipo != "Viga"):
        if not any(abs(a.s - b.s) <= fc.NA_LINHA and min(a.t1, b.t1) - max(a.t0, b.t0) > fc.NA_LINHA for b in pecas):
            pecas.append(a)
    grupos: list[list] = []
    for a in sorted(pecas, key=lambda a: a.t0):
        dela = next((g for g in grupos if abs(g[-1].s - a.s) <= fc.NA_LINHA and a.t0 - g[-1].t1 <= NO_APOIO), None)
        if dela:
            dela.append(a)
        else:
            grupos.append([a])
    return sorted((_Linha(g[0].s, g[0].t0, g[-1].t1, tuple(g), (g[0].t0, *(a.t1 for a, b in zip(g, g[1:]) if (a.id, a.ocorrencia) != (b.id, b.ocorrencia)), g[-1].t1))
                   for g in grupos), key=lambda x: x.s)


def _secao(edificio, a):
    from estructo.aco.secoes import secao
    nome = a.peca(edificio)[0].perfil
    return secao(nome) if nome else None


def _segura(edificio, p: _Linha, a: _Linha, ao_longo: bool) -> bool | None:
    """Se `p` segura `a` no cruzamento: a que acaba ali se apoia na outra; com as duas passando ou as duas acabando, a mais baixa se apoia na mais alta.
    None quando não dá para saber. `ao_longo`: `a` corre ao longo das nervuras, onde ficam as principais."""
    def altura(linha: _Linha, onde: float) -> float:
        dela = linha.em(onde - NO_APOIO, onde + NO_APOIO) or linha.pecas
        return max(s.h if (s := _secao(edificio, x)) else getattr(x.peca(edificio)[0], "h", 0.0) for x in dela)
    acaba = [any(abs(j - y.s) <= NO_APOIO for j in x.juntas) for x, y in ((a, p), (p, a))]
    if acaba[0] != acaba[1]:
        return acaba[0]
    hp, ha = altura(p, a.s), altura(a, p.s)
    if abs(hp - ha) < 0.01 or all(acaba) and (hp > ha) == ao_longo:                       # as duas em pedaços, e a secundária mais alta que a principal
        return None
    return hp > ha


def _vaos(edificio, a: _Linha, cruzam, pilares, ao_longo: bool) -> tuple[list[_Vao], bool]:
    """(os vãos da linha entre pilares e as linhas de `cruzam` que a seguram, se eles a cobrem inteira). `ao_longo`: ela corre ao longo das nervuras."""
    nos = {q[ao_longo]: None for q in pilares if abs(q[not ao_longo] - a.s) <= NO_APOIO and a.t0 - NO_APOIO <= q[ao_longo] <= a.t1 + NO_APOIO}
    no_pilar, certo = tuple(nos), True
    for p in cruzam:
        if a.t0 - NO_APOIO <= p.s <= a.t1 + NO_APOIO and p.t0 - NO_APOIO <= a.s <= p.t1 + NO_APOIO and all(abs(p.s - x) > NO_APOIO for x in no_pilar):
            segura = _segura(edificio, p, a, ao_longo)
            certo = certo and segura is not None
            if segura:
                nos[p.s] = p
    # a principal em pedaços pode ter a emenda nas secundárias que ela segura; fora disso, a emenda sem apoio diz que faltou reconhecer um
    perto = [*nos, *(p.s for p in cruzam if ao_longo and p.t0 - NO_APOIO <= a.s <= p.t1 + NO_APOIO)]
    if any(all(abs(j - x) > NO_APOIO for x in perto) for j in a.juntas[1:-1]):
        return [], False
    xs = sorted(nos)
    vaos = [_Vao(a, x, y, (nos[x], nos[y])) for x, y in zip(xs, xs[1:]) if y - x > 2 * NO_APOIO]
    return vaos, certo and bool(vaos) and xs[0] - a.t0 <= NO_APOIO and a.t1 - xs[-1] <= NO_APOIO


def _pisos_vizinhos(edificio, face) -> list:
    """Os polígonos das áreas, com a da própria face, e das lajes no nível dela."""
    from shapely.geometry import Polygon

    from estructo.modelo import cargas_steel_deck as csd
    from estructo.modelo import pavimento_tipo as pt

    def planta(f):
        x0, y0, x1, y1 = f.regiao.bounds
        return Polygon([tuple(f.no_espaco(t, s, 0.0))[:2] for t, s in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
    z, por_id = face.pontos[0][2] - face.afastamento, {p.id: p for p in edificio.pavimentos}
    areas = [planta(f) for _c, _v, faces in csd.horizontais(edificio) for f in faces if abs(f.pontos[0][2] - f.afastamento - z) < NO_APOIO]
    lajes = [Polygon(r.contorno).buffer(0) for i in edificio.instancias() if abs(i.cota - z) < NO_APOIO for x in por_id[i.pavimento_id].lajes
             for r in [pt.ler(x, i.pavimento_id, i.indice)] if len(r.contorno) > 2]
    return [*areas, *lajes]


def _vizinhas(a: _Linha, todas, de: float, ate: float, fim: float) -> tuple[float | None, float | None, float, float]:
    """(m até a vizinha de cada lado, ou None; m de laje que trabalha com a peça de cada lado, sem o limite do vão)."""
    lado = [x.s - a.s for x in todas if x is not a and abs(x.s - a.s) > NO_APOIO and min(x.t1, ate) - max(x.t0, de) > (ate - de) / 2]
    antes, depois = max((x for x in lado if x < 0), default=None), min((x for x in lado if x > 0), default=None)
    return (None if antes is None else -antes, depois, max(a.s, 0.0) if antes is None else -antes / 2, max(fim - a.s, 0.0) if depois is None else depois / 2)


def do_edificio(edificio, v: dict, faces, q, d) -> DaArea:
    """A pior situação de cada verificação na área de valores `v`; `q`: as cargas por área; `d`: os dados da chapa no catálogo."""
    from estructo.aco import laje_mista as lm
    from estructo.modelo import aberturas_piso as ap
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
        texto = f"a menor frequência é a de {piores[f'f {vigas}'][1]}, {num(piores[f'f {vigas}'][0].frequencia, 1)} Hz"
        if a := piores.get(f"a {vigas}"):
            r.itens.append(lm.Item(FASE, f"Aceleração, vigas {vigas}", a[0].aceleracao, uso.limite, "m/s²", "I.2.4 e I.4"))
            texto += f"; a maior aceleração, a de {a[1]}, com {num(a[0].massa / 1000, 1)} t em movimento a {num(a[0].frequencia, 1)} Hz"
        r.notas.append(f"Vibração das vigas {vigas}: {texto}.")
    if r.itens:
        r.notas.append(f"Vibração com o caminhar de pessoas: {num(carga, 2)} kN/m² da laje e do piso mais os perfis, amortecimento de {num(100 * beta, 1)}\u00a0%. Ginástica, dança "
                       "e máquinas pedem análise dinâmica (I.1.3).")
    if r.na_fachada:
        r.notas.append(f"Presas à fachada, sem verificação da vibração: {', '.join(dict.fromkeys(r.na_fachada))}.")
    vaos = dict.fromkeys(n for face in faces for x in face.domos if x.classe != ap.SEM_REFORCO for n in x.juntos)
    if r.itens and vaos:
        r.sem_verificar.append(f"a vibração com {', '.join(vaos)}: a conta é a do piso inteiro, sem os vãos")
    if not r.itens and not r.sem_verificar:
        r.sem_verificar.append("a vibração: nenhuma viga de aço da área tem vão entre pilares ou outras vigas")
    r.sem_verificar, r.notas = list(dict.fromkeys(r.sem_verificar)), list(dict.fromkeys(r.notas))
    return r


def _da_face(edificio, face, r: DaArea, piores: dict, dados: dict) -> None:
    from shapely.geometry import Polygon
    extensoes = float(face.s[-1]), float(face.regiao.bounds[2])                            # ao longo das principais e das secundárias
    pilares, laje, beta = _pilares(edificio, face), dados["laje"], dados["beta"]
    donos, paralelas = _linhas(face.donos), _linhas(face.paralelas)
    vizinhos = _pisos_vizinhos(edificio, face) if dados["na_fachada"] else []

    def presa(t: _Vao, para: float, ao_longo: bool) -> bool:
        """Se a viga de borda se dispensa: há fachada, e nenhum piso além de `NA_FACHADA` do outro lado, em nenhum ponto do vão."""
        cantos = [(x, t.linha.s + para * y) for x, y in ((t.a, NA_FACHADA), (t.b, NA_FACHADA), (t.b, NA_FACHADA + 0.3), (t.a, NA_FACHADA + 0.3))]
        faixa = Polygon([tuple(face.no_espaco(*(c[::-1] if ao_longo else c), 0.0))[:2] for c in cantos])
        return dados["na_fachada"] and not any(x.intersection(faixa).area > 0.01 for x in vizinhos)

    def perfis(t: _Vao) -> list | None:
        """As seções do vão; None, com o motivo guardado, quando a conta não serve para elas."""
        pecas = t.linha.em(t.a, t.b)
        for a in pecas:
            peca, s = a.peca(edificio)[0], _secao(edificio, a)
            motivo = "que é de concreto" if s is None else "que está girada no eixo" if abs(math.sin(getattr(peca, "angulo", 0.0) or 0.0)) > 0.02 and a.tipo == "Barra" else \
                "que não é um perfil de alma cheia em pé" if s.forma not in ("I", "U") or getattr(s, "mesas", None) else ""
            if motivo:
                r.sem_verificar.append(f"a vibração em {a.nome}, {motivo}")
                return None
        return [_secao(edificio, a) for a in pecas]

    def inercia(secoes, vao: float, lados) -> float:
        return min(viga_com_laje(s.area, s.ix, s.h, sum(min(vao / 8, x) for x in lados), dados["tc"], dados["hf"]) for s in secoes)       # L.2.2.1

    def peso(secoes) -> float:
        return ACO * max(s.area for s in secoes)

    def guardar(chave: str, resposta: Resposta, quem: str) -> None:
        f, a = f"f {chave}", f"a {chave}"
        if f not in piores or resposta.frequencia < piores[f][0].frequencia:
            piores[f] = resposta, quem
        if resposta.frequencia >= MINIMA and (a not in piores or resposta.aceleracao > piores[a][0].aceleracao):
            piores[a] = resposta, quem

    secundarias: list[tuple[_Vao, Secundaria, list]] = []
    seguram: set[int] = set()                                                               # as linhas em que as secundárias se apoiam
    for linha in donos:
        vaos, inteira = _vaos(edificio, linha, paralelas, pilares, False)
        seguram |= {id(p) for t in vaos for p in t.segura if p is not None}
        if not inteira:
            r.sem_verificar.append(f"a vibração em {linha.nome}, {SEM_APOIO}")
        for t in vaos:
            secoes = perfis(t)
            if secoes is None:
                continue
            antes, depois, *lados = _vizinhas(linha, donos, t.a, t.b, extensoes[0])
            if antes is None and depois is None:
                r.sem_verificar.append(f"a vibração em {t.nome}, sem outra viga ao lado")
                continue
            espacos, borda = [x for x in (antes, depois) if x is not None], antes is None or depois is None
            q = Secundaria(t.b - t.a, max(espacos), inercia(secoes, t.b - t.a, lados), borda, min(espacos))
            secundarias.append((t, q, secoes))
            if borda and presa(t, -1.0 if antes is None else 1.0, False):
                r.na_fachada.append(t.nome)
                continue
            guardar("secundárias", modo_a(q, laje, dados["w"] + peso(secoes) / q.b, extensoes[0], beta), t.nome)
    for linha in paralelas:
        if id(linha) not in seguram:
            continue
        vaos, inteira = _vaos(edificio, linha, donos, pilares, True)
        if not inteira:
            r.sem_verificar.append(f"a vibração em {linha.nome}, {SEM_APOIO}")
        for t in vaos:
            if em := sorted({p.nome for p in t.segura if p is not None}):
                r.sem_verificar.append(f"a vibração em {t.nome}, que se apoia em {' e '.join(em)} e não em pilares")
                continue
            nela = [x for x in secundarias if any(p is linha for p in x[0].segura) and t.a + NO_APOIO < x[0].linha.s < t.b - NO_APOIO]
            dela = [d for d in donos if t.a + NO_APOIO < d.s < t.b - NO_APOIO and d.t0 - NO_APOIO <= linha.s <= d.t1 + NO_APOIO]
            if not dela:                                                                    # ne = 1: sem o modo B
                continue
            secoes = perfis(t)
            if secoes is None:
                continue
            if not nela:
                r.sem_verificar.append(f"a vibração em {t.nome}, com as vigas que ela segura sem verificar")
                continue
            onde = sorted({round(d.s, 2) for d in dela})
            espacos = [y - x for x, y in zip([t.a, *onde], [*onde, t.b])]
            alem = {(o.a + o.b) / 2 > linha.s for o, _q, _s in nela}
            if len(alem) == 1 and presa(t, -1.0 if True in alem else 1.0, True):
                r.na_fachada.append(t.nome)
                continue
            if max(espacos) > IRREGULAR * min(espacos):
                r.sem_verificar.append(f"a vibração em {t.nome}, com as vigas secundárias em espaços diferentes (o método é para piso regular)")
                continue
            vao = t.b - t.a
            viga = Principal(vao, len(espacos), inercia(secoes, vao, _vizinhas(linha, paralelas, t.a, t.b, extensoes[1])[2:]), len(alem) == 1)
            for _o, q, da_secundaria in nela:
                q = Secundaria(q.vao, vao / len(espacos), q.inercia, q.borda)
                guardar("principais", modo_b(viga, q, laje, dados["w"] + peso(da_secundaria) / q.b + peso(secoes) / q.vao, extensoes, beta), t.nome)
