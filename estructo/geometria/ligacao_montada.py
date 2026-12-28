"""AS.3b: a ligação montada à mão como modelo. As chapas, os parafusos e as soldas soltos se guardam no referencial do nó, com os perfis que ligam, e se
repetem onde os mesmos perfis se encontram do mesmo jeito. Sem Qt.

O detalhe é rígido: não se adapta a outro perfil, ângulo ou excentricidade. O lugar novo se acha por movimento de corpo rígido, com espelho se preciso, e
cada perfil é conferido contra o modelo: a seção no mesmo lugar e a ponta que encosta em alguma coisa na mesma medida, aparada ou esticada como nas outras
macros. O que não confere é recusado com o motivo (D-3542).

O modelo é só listas, textos e números, em m, nos eixos do primeiro perfil (x ao longo dele) e com a origem no nó:
  lugar   «encontro», «ponta» ou «meio»; acima: para onde fica o alto; ao_longo: na ponta, para que lado de x a peça acaba
  pecas   [{perfil, tipo, o, R, faixa: o trecho que a ligação pede, pontas: [[lado, ponto, normal do corte]]}]
  chapas, parafusos e soldas: nome → os campos; nas soldas, «p0» é o primeiro perfil; recortes: [[perfil, A, B, v0, v1, raio]]
"""
from __future__ import annotations

import copy
import itertools
import math
from dataclasses import dataclass, field

import numpy as np

from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pc
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

ENCONTRO, PONTA, MEIO = "encontro", "ponta", "meio"
JUNTO = 0.05                     # m: até aqui das chapas, a ponta do perfil e o trecho dele fazem parte da ligação
IGUAL = 0.001                    # m: a diferença entre o perfil da obra e o do modelo
GIRO = 0.002                     # rad
APARA = 0.60                     # m que se cortam da ponta que passa da do modelo; mais que isso, o perfil continua do outro lado
ALCANCE = 0.30                   # m, para saber se a ponta do perfil encosta em alguma coisa
_TRABALHO = ("perfil", "grade", "barra", "dobras", "bordas", "oblongos", "escareados", "biseis", "aberturas")      # da chapa, só quando ela tem
LONGE = 1.50                     # m, das chapas ao nó
MAXIMO = 10                      # perfis
FORMA = "os perfis não se encontram como no modelo guardado"
CONTINUA = "o perfil continua além do ponto em que o do modelo guardado acaba"


# --- os perfis em retas -------------------------------------------------------------------------------------------------
@dataclass
class Reta:
    """Um trecho reto de uma peça, com os lances de pilar emendados num só."""
    id: str
    o: np.ndarray                                    # um ponto do eixo
    R: np.ndarray                                    # colunas: ao longo, largura e altura
    trechos: list = field(default_factory=list)      # [(s0, s1, prisma)], em ordem

    @property
    def s0(self) -> float:
        return self.trechos[0][0]

    @property
    def s1(self) -> float:
        return self.trechos[-1][1]

    @property
    def a(self) -> np.ndarray:
        return self.R[:, 0]

    def s(self, p) -> float:
        return float((np.asarray(p) - self.o) @ self.a)

    def p(self, s: float) -> np.ndarray:
        return self.o + s * self.a

    def em(self, s: float):
        """O prisma nesta altura do eixo, ou o mais próximo dela."""
        return min(self.trechos, key=lambda t: max(t[0] - s, s - t[1], 0.0))[2]

    def entre(self, a: float, b: float) -> set[str]:
        """Os perfis deste trecho do eixo: o pilar pode mudar de um lance para o outro."""
        return {q.nome for s0, s1, q in self.trechos if min(s1, b) - max(s0, a) > IGUAL} or {self.em((a + b) / 2).nome}

    def perfis(self) -> set[str]:
        return {t[2].nome for t in self.trechos}


def _retas(prismas) -> list[Reta]:
    grupos: dict[tuple, Reta] = {}
    for q in prismas:
        a = q.R[:, 0]
        chave = (q.id, *np.round(q.R, 3).ravel().tolist(), *np.round(q.origem - (q.origem @ a) * a, 3).tolist())
        r = grupos.setdefault(chave, Reta(q.id, q.origem, q.R))
        d = r.s(q.origem)
        r.trechos.append((q.s0 + d, q.s1 + d, q))
    saida = []
    for r in grupos.values():
        r.trechos.sort(key=lambda t: t[:2])
        atual = [r.trechos[0]]
        for t in r.trechos[1:]:
            if t[0] - atual[-1][1] > 0.002:
                saida.append(Reta(r.id, r.o, r.R, atual))
                atual = []
            atual.append(t)
        saida.append(Reta(r.id, r.o, r.R, atual))
    return saida


def _no(r: Reta, w: Reta) -> np.ndarray | None:
    """Onde `w` encontra `r`, no eixo de `r`; nas de mesma direção, o meio entre as duas pontas que se olham."""
    n = np.cross(r.a, w.a)
    if np.linalg.norm(n) > 0.05:
        d = w.o - r.o
        return r.p(float(np.cross(d, w.a) @ n) / float(n @ n))
    pontas = [(np.linalg.norm(r.p(s) - w.p(t)), s, r.s(w.p(t))) for s in (r.s0, r.s1) for t in (w.s0, w.s1)]
    longe, s, t = min(pontas, key=lambda x: x[0])
    return r.p((s + t) / 2) if longe <= LONGE else None


def _eixos(r: Reta, s: float, outra: Reta | None) -> np.ndarray:
    """Os da peça; no tubo redondo, que não tem lado, o segundo eixo olha para a outra peça."""
    if pf.perfil(r.em(s).nome).forma != "TC" or outra is None:
        return r.R
    y = outra.a - (outra.a @ r.a) * r.a
    if np.linalg.norm(y) < 0.05:
        return r.R
    y = y / np.linalg.norm(y)
    return np.column_stack([r.a, y, np.cross(r.a, y)])


# --- o que faz parte da ligação -----------------------------------------------------------------------------------------
@dataclass
class Reunido:
    chapas: list = field(default_factory=list)
    parafusos: list = field(default_factory=list)
    soldas: list = field(default_factory=list)
    perfis: list[str] = field(default_factory=list)


def reunir(edificio, ids) -> Reunido:
    """Das peças escolhidas, a ligação inteira: os parafusos das chapas, o que eles prendem, as soldas delas e os perfis. A chapa soldada direto num perfil não
    traz as outras chapas soldadas nele, que podem ser de outro nó."""
    ids, todas = set(ids), ps.pecas(edificio)
    chapas = {c.id for c in edificio.chapas_metalicas}
    escolhidos = {i for i in ids if i in todas} - chapas
    dentro, grupos = ids & chapas, {g.id for g in edificio.parafusos_metalicos if g.id in ids}
    for s in edificio.soldas_metalicas:
        if s.id in ids:
            dentro |= chapas.intersection(s.ids)
    with pc.lendo(edificio):
        presas = {g.id: {i for q in pc.pegas(edificio, g) for i in q.ids} for g in edificio.parafusos_metalicos}
    entre_chapas = [chapas.intersection(s.ids) for s in edificio.soldas_metalicas if s.principal in chapas]
    antes = None
    while antes != (len(dentro), len(grupos)):
        antes = len(dentro), len(grupos)
        grupos |= {g for g, q in presas.items() if q & dentro}
        for g in grupos:
            dentro |= presas[g] & chapas
        for q in entre_chapas:
            if q & dentro:
                dentro |= q
    perfis = set(escolhidos)
    for g in grupos:
        perfis |= presas[g] - chapas
    for s in edificio.soldas_metalicas:
        if s.principal in dentro:
            perfis |= set(s.secundarias) - chapas
        elif dentro.intersection(s.secundarias):
            perfis.add(s.principal)
    valem = dentro | perfis
    return Reunido([c for c in edificio.chapas_metalicas if c.id in dentro], [g for g in edificio.parafusos_metalicos if g.id in grupos],
                   [s for s in edificio.soldas_metalicas if s.principal in valem and valem.intersection(s.secundarias)],
                   [i for i in todas if i in perfis])


# --- guardar ------------------------------------------------------------------------------------------------------------
def _l(v, casas: int = 7) -> list:
    return [round(float(x), casas) + 0.0 for x in v]


def modelo(edificio, ids) -> tuple[list[str], dict]:
    """(as peças que a ligação une, a que a recebe primeiro; o modelo dela)."""
    r = reunir(edificio, ids)
    if not r.chapas and not r.parafusos:
        raise LigacaoInvalida("escolha as chapas ou os parafusos da ligação")
    if not r.perfis:
        raise LigacaoInvalida("as chapas não estão presas em nenhum perfil: solde ou parafuse antes")
    obra = gl._Obra(edificio, lm.LigacaoMetalica(tipo=lm.MONTADA, pecas=r.perfis))  # noqa: SLF001
    inteiras = [x for i in r.perfis for x in _retas(obra.de[i])]
    cortadas = _retas(q for q in pc.prismas(edificio, set(r.perfis)))
    nuvem = [c.ponto(x, y, z) for c in r.chapas for x, y in c.contorno for z in c.faixa] + [p for g in r.parafusos for p in g.lugares]
    entradas = _que_tocam(r, cortadas, inteiras, obra)
    if len(entradas) > MAXIMO:
        raise LigacaoInvalida(f"a ligação guardada vai até {MAXIMO} perfis; esta tem {len(entradas)}")
    prismas, pontos = [q for c in r.chapas for q in pc.trechos_da_chapa(c)], np.array(nuvem, float)
    dados = []
    for cortada, inteira in entradas:
        ss = (pontos - cortada.o) @ cortada.a
        a, b = float(ss.min()) - JUNTO, float(ss.max()) + JUNTO
        outros = prismas + [t[2] for c, _i in entradas if c is not cortada for t in c.trechos]
        pontas = [(lado, s, _barrada(cortada, s, lado, outros)) for lado, s in ((-1, cortada.s0), (1, cortada.s1)) if a <= s <= b]
        presos = (np.array(_presos(r, cortada) or nuvem, float) - cortada.o) @ cortada.a          # o que tem de achar perfil atrás
        faixa = sorted(min(max(float(x), cortada.s0), cortada.s1) for x in (presos.min(), presos.max()))
        if len(cortada.entre(*faixa)) > 1:
            raise LigacaoInvalida(f"{obra.nome(cortada.id)} muda de perfil dentro da ligação")
        dados.append((cortada, inteira, faixa, pontas))

    def ordem(x):
        cortada, _inteira, faixa, pontas = x
        p = cortada.em(sum(faixa) / 2)
        return {ps.PILAR: 0, ps.VIGA: 1}.get(obra.tipo(cortada.id), 2), any(q[2] for q in pontas), -pf.perfil(p.nome).massa
    dados.sort(key=ordem)
    primeira = dados[0][1]
    dados[1:] = sorted(dados[1:], key=lambda x: (abs(float(x[1].a @ primeira.a)) > 0.998, ordem(x)))
    acaba = 0
    meio = pontos.mean(0)
    if len(dados) > 1:
        lugar, o = ENCONTRO, _no(primeira, dados[1][1])
        if o is None or np.linalg.norm(o - meio) > LONGE:
            raise LigacaoInvalida("as chapas estão longe do encontro dos perfis")
    else:
        s = primeira.s(meio)
        ss = (pontos - primeira.o) @ primeira.a
        perto = [(abs(t - s), lado, t) for lado, t, junto in ((-1, primeira.s0, ss.min() <= primeira.s0 + JUNTO), (1, primeira.s1, ss.max() >= primeira.s1 - JUNTO)) if junto]
        lugar, o = MEIO, primeira.p(s)
        if perto:
            _d, acaba, t = min(perto)
            lugar, o = PONTA, primeira.p(t)
    E = _eixos(primeira, primeira.s(o), dados[1][1] if len(dados) > 1 else None)

    def ponto(p) -> list:
        return _l((np.asarray(p, float) - o) @ E)

    def vetor(v) -> list:
        return _l(np.asarray(v, float) @ E, 12)
    pecas = []
    for cortada, _inteira, faixa, pontas in dados:
        q, s = cortada.em(sum(faixa) / 2), cortada.s(o)
        pecas.append({"perfil": q.nome, "tipo": obra.tipo(cortada.id), "o": ponto(cortada.p(s)), "R": [vetor(c) for c in cortada.R.T], "faixa": _l(x - s for x in faixa),
                      "pontas": [[lado, ponto(cortada.p(t)), vetor(_normal(cortada, lado))] for lado, t, barrada in pontas if barrada]})
    nomes = {c.id: f"C{k}" for k, c in enumerate(r.chapas, 1)}
    for k, (cortada, *_resto) in enumerate(dados):
        nomes.setdefault(cortada.id, f"p{k}")
    soldas = {}
    for s in r.soldas:
        juntas = [nomes[i] for i in s.secundarias if i in nomes]
        if s.principal in nomes and juntas:
            soldas[f"S{len(soldas) + 1}"] = {"principal": nomes[s.principal], "secundarias": juntas,
                                             **{k: getattr(s, k) for k in ("uniao", "tipo", "perna", "lados", "eletrodo")}}
    return list(dict.fromkeys(c.id for c, *_resto in dados)), {
        "lugar": lugar, "acima": vetor((0.0, 0.0, 1.0)), "ao_longo": acaba, "pecas": pecas,
        "recortes": _recortes(edificio, dados, o, ponto),
        "chapas": {nomes[c.id]: {"o": ponto(c.origem), "u": vetor(c.u), "v": vetor(c.v), "contorno": [_l(p) for p in c.contorno], "furos": [_l(f) for f in c.furos],
                                 "espessura": float(c.espessura), "aco": c.aco, "posicao": c.posicao, **{k: copy.deepcopy(q) for k in _TRABALHO if (q := getattr(c, k))}} for c in r.chapas},
        "parafusos": {f"PF{k}": {"lugares": [ponto(p) for p in g.lugares], "direcao": vetor(g.direcao),
                                 **{c: getattr(g, c) for c in ("diametro", "comprimento", "classe", "tipo", "embutimento", "graute")},
                                 **({"atravessa": True} if g.atravessa else {}),
                                 **_dos_furos(g, nomes)}
                      for k, g in enumerate(r.parafusos, 1)},
        "soldas": soldas}


def _dos_furos(g, nomes: dict) -> dict:
    """AS.7c e AS.7d: o diâmetro dos furos, os oblongos e as peças escolhidas de um grupo, só quando ele tem; a peça vai pelo nome dela no modelo."""
    dele = {"furo": g.furo, "oblongos": [[nomes[i], *resto] for i, *resto in g.oblongos if i in nomes], "pecas": [nomes[i] for i in g.pecas if i in nomes]}
    return {k: x for k, x in dele.items() if x}


def _que_tocam(r: Reunido, cortadas, inteiras, obra) -> list[tuple[Reta, Reta]]:
    """[(o trecho como está, com os cortes; o mesmo, inteiro)] dos perfis que as chapas e os parafusos tocam: a viga contínua dá um de cada lado do pilar."""
    chapas, saida = [q for c in r.chapas for q in pc.trechos_da_chapa(c)], []
    lugares = [(np.array(p, float), np.array(g.direcao, float)) for g in r.parafusos for p in g.lugares]
    for i in r.perfis:
        meus = []
        for x in (x for x in cortadas if x.id == i):
            q = [t[2] for t in x.trechos]
            longe = pc.folga(chapas, q) if chapas else math.inf
            if any(a <= pc.ALCANCE and b >= -pc.ALCANCE for p, d in lugares for y in q for a, b in y.trechos(p, d)):
                longe = 0.0
            meus.append((longe, x))
        if not meus:
            raise LigacaoInvalida(f"{obra.nome(i)} não é um perfil de aço reto")
        perto = [x for longe, x in meus if longe <= pc.CONTATO] or [min(meus, key=lambda t: t[0])[1]]
        for x in perto:
            s = (x.s0 + x.s1) / 2
            dela = next((y for y in inteiras if y.id == i and y.s0 <= y.s(x.p(s)) <= y.s1 and np.linalg.norm(np.cross(x.p(s) - y.o, y.a)) <= IGUAL
                         and np.abs(x.R - y.R).max() <= GIRO), None)
            if dela is None:
                raise LigacaoInvalida(f"{obra.nome(i)} está encostada na chapa de nó de outra ligação: guarde por ela")
            if any(z is not x and z.id == i and np.linalg.norm(np.cross(z.o - dela.o, dela.a)) <= IGUAL and dela.s0 <= dela.s(z.p((z.s0 + z.s1) / 2)) <= dela.s1
                   for z in perto):
                raise LigacaoInvalida(f"{obra.nome(i)} tem uma emenda no meio: guarde a emenda pela ferramenta dela ou divida a peça antes")
            saida.append((x, dela))
    return saida


def _presos(r: Reunido, x: Reta) -> list:
    """Os parafusos que atravessam o perfil e os cantos das chapas soldadas nele."""
    q = [t[2] for t in x.trechos]
    saida = [p for g in r.parafusos for p in g.lugares if any(a <= pc.ALCANCE and b >= -pc.ALCANCE for y in q for a, b in y.trechos(p, g.direcao))]
    soldadas = {i for s in r.soldas if x.id in s.ids for i in s.ids}
    return saida + [c.ponto(a, b, z) for c in r.chapas if c.id in soldadas and pc.folga(pc.trechos_da_chapa(c), q) <= pc.CONTATO for a, b in c.contorno for z in c.faixa]


def _barrada(r: Reta, s: float, lado: int, outros) -> bool:
    """Se o perfil, esticado além desta ponta, bate numa chapa ou noutro perfil: aí a ponta tem de ficar onde está."""
    q = r.trechos[0 if lado < 0 else -1][2]
    cantos = [np.zeros(2), *(np.array(p) * k for p in q.secao for k in (1.0, 0.95))]
    for u, v in cantos:
        p = r.p(s) + u * r.R[:, 1] + v * r.R[:, 2]
        if any(b > 1e-4 and a < ALCANCE for x in outros for a, b in x.trechos(p, lado * r.a)):
            return True
    return False


def _normal(r: Reta, lado: int) -> np.ndarray:
    """A do corte desta ponta, para fora."""
    q = r.trechos[0 if lado < 0 else -1][2]
    n = q.n0 if lado < 0 else q.n1
    n = r.a if n is None else q.R @ np.array(n, float)
    return n * math.copysign(1.0, float(n @ r.a) * lado)


def _recortes(edificio, dados, o, ponto) -> list:
    """Os das mesas que outra macro fez nestes perfis, junto do nó."""
    dos, saida = lm.dos_perfis(edificio), []
    for k, (x, *_resto) in enumerate(dados):
        for a, b, v0, v1, raio in getattr(dos.get(x.id), "recortes", ()):
            if np.linalg.norm(np.array(a) - o) <= LONGE and np.linalg.norm(np.cross(np.array(a) - x.o, x.a)) < 0.01 and x.s0 - 0.01 <= x.s(a) <= x.s1 + 0.01:
                saida.append([k, ponto(a), ponto(b), float(v0), float(v1), float(raio)])
    return saida


# --- achar o lugar ------------------------------------------------------------------------------------------------------
@dataclass
class Lugar:
    M: np.ndarray                                    # dos eixos do modelo para os da obra; determinante -1: espelhado
    o: np.ndarray
    retas: list[Reta]                                # na ordem das peças do modelo
    cortes: list = field(default_factory=list)       # [(peça, A, B, n)]
    de_pe: float = 1.0                               # 1: o alto do modelo continua para cima; -1: de cabeça para baixo

    def p(self, x) -> np.ndarray:
        return self.o + self.M @ np.array(x, float)

    def v(self, x) -> np.ndarray:
        return self.M @ np.array(x, float)

    @property
    def ids(self) -> list[str]:
        return list(dict.fromkeys(r.id for r in self.retas))


def _giros() -> list[np.ndarray]:
    """Os 16 jeitos de pôr uma seção sobre si mesma, sem e com espelho, o que não muda nada primeiro."""
    saida = []
    for x, y, z in itertools.product((1.0, -1.0), repeat=3):
        saida += [np.diag([x, y, z]), np.array([[x, 0.0, 0.0], [0.0, 0.0, y], [0.0, z, 0.0]])]
    return sorted(saida, key=lambda m: (np.linalg.det(m) < 0, -float(np.trace(m))))


GIROS = _giros()
_GIROS = np.array(GIROS)


def _confere(m: dict, c: Lugar, r: Reta) -> tuple[str, list]:
    """(por que o perfil da obra não serve no lugar do perfil `m` do modelo, ou vazio; os cortes que ele pede)."""
    o, R = c.p(m["o"]), c.M @ np.array(m["R"], float).T
    if np.linalg.norm(np.cross(R[:, 0], r.a)) > GIRO or np.linalg.norm(np.cross(o - r.o, r.a)) > IGUAL:
        return FORMA, []
    lado = math.copysign(1.0, float(R[:, 0] @ r.a))
    s, (a, b) = r.s(o), m["faixa"]
    q = r.em(s + lado * (a + b) / 2)
    if q.nome != m["perfil"]:
        return f"o modelo guardado é de {m['perfil']}", []
    if pf.perfil(q.nome).forma != "TC":
        secao = np.array(q.secao, float)
        dele = secao @ (R[:, 1:].T @ r.R[:, 1:])
        if max(np.linalg.norm(dele[:, None] - secao[None], axis=2).min(k).max() for k in (0, 1)) > IGUAL:
            return "o perfil está girado em relação ao do modelo guardado", []
    pede, cortes = sorted((s + lado * a, s + lado * b)), []
    for k, p, n in m["pontas"]:
        fora = k * lado
        t, fim = r.s(c.p(p)), r.s1 if fora > 0 else r.s0
        sobra = (fim - t) * fora
        if sobra > APARA:
            return CONTINUA, []
        if sobra < -gl.ALEM:
            return "o perfil acaba antes da ligação", []
        if fora > 0:
            pede[1] = min(pede[1], fim)
        else:
            pede[0] = max(pede[0], fim)
        if abs(sobra) > IGUAL / 2:
            cortes.append((r.id, r.p(t), r.p(max(fim * fora, t * fora) * fora + 0.005 * fora), c.v(n)))
    if r.s0 > pede[0] + IGUAL or r.s1 < pede[1] - IGUAL:
        return "o perfil acaba antes da ligação", []
    if r.entre(*pede) != {m["perfil"]}:
        return "o perfil muda dentro da ligação", []
    return "", cortes


def _que_se_encontram(retas, m0: dict, m1: dict):
    """[(r, w, nó)] dos pares com os perfis e o ângulo das duas primeiras peças do modelo, perto um do outro. Com o edifício inteiro escolhido, os pares são
    dezenas de milhares: a conta é de uma vez para todos."""
    rs, ws = [r for r in retas if m0["perfil"] in r.perfis()], [r for r in retas if m1["perfil"] in r.perfis()]
    if not rs or not ws:
        return
    seno = float(np.linalg.norm(np.cross(np.array(m0["R"][0], float), np.array(m1["R"][0], float))))
    A, O = np.array([w.a for w in ws]), np.array([w.o for w in ws])
    S0, S1 = np.array([w.s0 for w in ws]), np.array([w.s1 for w in ws])
    for r in rs:
        n, d = np.cross(r.a, A), O - r.o
        nn = (n * n).sum(1)
        torto = nn > 0.05 ** 2
        s = np.where(torto, (np.cross(d, A) * n).sum(1) / np.where(torto, nn, 1.0), 0.0)
        no = r.o + s[:, None] * r.a
        sw = ((no - O) * A).sum(1)
        perto = (s > r.s0 - LONGE) & (s < r.s1 + LONGE) & (sw > S0 - LONGE) & (sw < S1 + LONGE) & (np.linalg.norm(no - O - sw[:, None] * A, axis=1) <= LONGE)
        fora = np.linalg.norm(np.cross(d, r.a), axis=1) <= LONGE                  # as de mesma direção
        for k in np.flatnonzero((np.abs(np.sqrt(nn) - seno) <= 2 * GIRO) & np.where(torto, perto, fora)):
            w = ws[k]
            o = _no(r, w) if w is not r else None
            if o is not None and all(x.s0 - LONGE <= x.s(o) <= x.s1 + LONGE for x in (r, w)):
                yield r, w, o


def _giros_que_servem(m: dict, o, E, w: Reta) -> list[tuple[int, np.ndarray]]:
    """Dos 16, os que põem o eixo da segunda peça do modelo no eixo de `w`: poucos passam, e os outros nem se conferem."""
    M = E @ _GIROS
    fora = np.linalg.norm(np.cross(M @ np.array(m["R"][0], float), w.a), axis=1) > GIRO
    fora |= np.linalg.norm(np.cross(o + M @ np.array(m["o"], float) - w.o, w.a), axis=1) > IGUAL
    return [(k, GIROS[k]) for k in np.flatnonzero(~fora)]


def lugares(modelo: dict, retas: list[Reta], ponta: str = lm.AUTOMATICO, posicao: float | None = None,
            prefere=None, basta_um: bool = False) -> tuple[list[Lugar], str, float | None]:
    """(cada lugar em que o modelo cabe nestes perfis, o motivo de não caber em nenhum, a posição adotada no meio da peça, em m). `prefere`: a nota de um
    lugar, a menor primeiro, antes da regra de ficar de pé e sem espelho."""
    pecas, motivos, achados = modelo["pecas"], [], {}
    primeiro = pecas[0]["perfil"]
    adotada = None

    def tentar(o, E, escolhidas, giros=None) -> None:
        for k, g in enumerate(GIROS) if giros is None else giros:
            c = Lugar(E @ g, o, list(escolhidas))
            c.de_pe = float((c.M @ np.array(modelo["acima"], float))[2])
            falhou, cortes = "", []
            conferidas = 0
            for m, r in zip(pecas, c.retas):
                falhou, dele = _confere(m, c, r)
                if falhou:
                    break
                conferidas += 1
                cortes += dele
            for m in pecas[len(escolhidas):]:
                if falhou:
                    break
                achada = next(((r, dele) for r in retas if all(r is not x for x in c.retas) for nao, dele in (_confere(m, c, r),) if not nao), None)
                if achada is None:
                    falhou = f"falta {m['perfil']} como no modelo guardado"
                else:
                    conferidas += 1
                    c.retas.append(achada[0])
                    cortes += achada[1]
            if falhou:
                motivos.append((conferidas, falhou != FORMA, falhou != CONTINUA, falhou))
                continue
            c.cortes = cortes
            # os mesmos trechos só se encontram num lugar, visto do eixo de um ou de outro
            chave = (frozenset(id(r) for r in c.retas), *(np.round(o, 2).tolist() if modelo["lugar"] != ENCONTRO else ()))
            nota = (prefere(c) if prefere is not None else (), -round(c.de_pe, 3), np.linalg.det(c.M) < 0, k)
            if chave not in achados or nota < achados[chave][0]:
                achados[chave] = nota, c
    if modelo["lugar"] == ENCONTRO:
        pares = [(o, _eixos(r, r.s(o), w), (r, w)) for r, w, o in _que_se_encontram(retas, *pecas[:2])]
        for o, E, dois in pares:
            servem = _giros_que_servem(pecas[1], o, E, dois[1])
            if servem:
                tentar(o, E, dois, servem)
            if basta_um and achados:
                break
        if not achados:                                      # para dizer o motivo
            for par in pares[:4]:
                tentar(*par)
    else:
        for linha in _linhas([r for r in retas if primeiro in r.perfis()]):
            a, inicio = linha[0].a, linha[0].p(linha[0].s0)
            if modelo["lugar"] == PONTA:
                for nome, r, s, fora in ((lm.NO_INICIO, linha[0], linha[0].s0, -1), (lm.NO_FIM, linha[-1], linha[-1].s1, 1)):
                    if ponta in (lm.AUTOMATICO, nome):
                        tentar(r.p(s), r.R, (r,), [(k, g) for k, g in enumerate(GIROS) if g[0, 0] * modelo["ao_longo"] * fora > 0])
                continue
            r = max(linha, key=lambda x: x.s1 - x.s0)
            if posicao is None:
                adotada = float((r.p((r.s0 + r.s1) / 2) - inicio) @ a)
                o = r.p((r.s0 + r.s1) / 2)
            else:
                o = inicio + posicao * a
                r = min(linha, key=lambda x, o=o: max(x.s0 - x.s(o), x.s(o) - x.s1, 0.0))
            tentar(o, r.R, (r,))
    saida = [x for _k, x in sorted(achados.items(), key=lambda t: t[1][0])]
    if any(c.de_pe > -0.5 for _n, c in saida):               # de cabeça para baixo, só quando não cabe de outro jeito em lugar nenhum
        saida = [x for x in saida if x[1].de_pe > -0.5]
    if modelo["lugar"] == PONTA and ponta == lm.AUTOMATICO:       # uma por linha: a que fica de pé
        por_linha: dict[tuple, tuple] = {}
        for nota, c in saida:
            por_linha.setdefault(_chave_da_linha(c.retas[0]), (nota, c))
        saida = list(por_linha.values())
    motivo = max(motivos, default=(FORMA,))[-1]            # o do jeito que mais chegou perto de caber
    lista = sorted((c for _n, c in saida), key=lambda c: (round(float(c.o[2]), 3), *np.round(c.o[:2], 3).tolist()))
    return lista, "" if lista else motivo, adotada


def _chave_da_linha(r: Reta) -> tuple:
    o = r.o - (r.o @ r.a) * r.a
    return r.id, *np.round(r.a, 3).tolist(), *np.round(o, 2).tolist()


def _linhas(retas) -> list[list[Reta]]:
    """Os trechos alinhados da mesma peça, na ordem dela: uma linha por repetição do pavimento."""
    grupos: dict[tuple, list[Reta]] = {}
    for r in retas:
        grupos.setdefault(_chave_da_linha(r), []).append(r)
    return [sorted(g, key=lambda r: float(r.p(r.s0) @ r.a)) for g in grupos.values()]


# --- a macro ------------------------------------------------------------------------------------------------------------
def _conferido(funcao):
    """O modelo vem de um arquivo do escritório: dado que falta ou não se lê é recusa, não erro do programa."""
    def outra(*args, **k):
        try:
            return funcao(*args, **k)
        except (KeyError, IndexError, TypeError, ValueError, OverflowError, AttributeError) as erro:
            if isinstance(erro, LigacaoInvalida):
                raise
            raise LigacaoInvalida("o modelo guardado não se lê") from erro
    return outra


@_conferido
def fazer(obra, v: dict, f) -> None:
    m = v["modelo"]
    if not m:
        raise LigacaoInvalida("nenhum modelo da biblioteca é para estas peças; monte a ligação e use «Guardar ligação»")
    retas = [r for i in obra.x.pecas for r in _retas(obra.de[i])]
    ha = {n for r in retas for n in r.perfis()}
    if faltam := list(dict.fromkeys(p["perfil"] for p in m["pecas"] if p["perfil"] not in ha)):
        raise LigacaoInvalida(f"falta escolher {' e '.join(faltam)}")
    achados, motivo, adotada = lugares(m, retas, v["ponta"], None if v["posicao"] is None else v["posicao"] / 1000.0, _como_estava(obra, m))
    if not achados:
        raise LigacaoInvalida(motivo)
    if adotada is not None:
        f.auto["posicao"] = 1000 * adotada
    feitos = []
    for c in achados:
        if _por(obra, m, c, gl._numero(len(feitos)), f):  # noqa: SLF001
            feitos.append(c)
    if not feitos:
        raise LigacaoInvalida("estas peças já têm esta ligação, montada à mão")
    if min(c.de_pe for c in feitos) < -0.5:
        f.avisar("O detalhe fica de cabeça para baixo em relação ao modelo guardado.")
    f.vista = _vista(f, m, feitos[0])


def _pecas(m: dict, c: Lugar, sufixo: str = "") -> tuple[dict, dict]:
    """(as chapas, os grupos de parafusos) do modelo neste lugar."""
    espelhado = np.linalg.det(c.M) < 0
    chapas, grupos = {}, {}
    for nome, x in m["chapas"].items():
        chapas[nome] = ps.ChapaMetalica(nome + sufixo, origem=gl._t(c.p(x["o"])), u=gl._t(c.v(x["u"])), v=gl._t(c.v(x["v"])),  # noqa: SLF001
                                        contorno=[tuple(p) for p in x["contorno"]], espessura=x["espessura"], aco=_texto(x["aco"]),
                                        furos=[tuple(q) for q in x["furos"]], posicao=x["posicao"], **_trabalho(x))
        if espelhado:                                        # a frente da chapa é a de trás do modelo
            ps.virar(chapas[nome])
    for nome, x in m["parafusos"].items():
        grupos[nome] = ps.ParafusosMetalicos(nome + sufixo, lugares=[gl._t(c.p(p)) for p in x["lugares"]], direcao=gl._t(c.v(x["direcao"])),  # noqa: SLF001
                                             classe=_texto(x["classe"]), **{k: x[k] for k in ("diametro", "tipo")},
                                             comprimento=x["comprimento"] and _texto(x["comprimento"]),
                                             **{k: _medida(x[k]) for k in ("embutimento", "graute")}, furo=_medida(x.get("furo", 0.0)),
                                             atravessa=x.get("atravessa") is True)
    return chapas, grupos


def _trabalho(x: dict) -> dict:
    """O pedaço de perfil, a grade, a barra chata, as dobras, os chanfros, os furos oblongos e escareados e as bordas em bisel."""
    return {k: [tuple(q) for q in x[k]] if isinstance(x[k], list) else _texto(x[k]) for k in _TRABALHO if k in x}


def _texto(x) -> str:
    if not isinstance(x, str) or not x.strip():
        raise ValueError(x)
    return x


def _medida(x) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not 0.0 <= x <= 10000.0:
        raise ValueError(x)
    return x


def _cantos(chapa) -> np.ndarray:
    return np.array([chapa.ponto(x, y, z) for x, y in chapa.contorno for z in chapa.faixa], float)


def _longe(a: np.ndarray, b: np.ndarray) -> float:
    """O maior afastamento entre duas nuvens de pontos, na ordem que for."""
    d = np.linalg.norm(a[:, None] - b[None], axis=2)
    return float(max(d.min(0).max(), d.min(1).max()))


def _como_estava(obra, m: dict):
    """A que se refaz fica do lado em que está: depois de espelhada com o edifício, o jeito sem espelho também caberia. None na ligação nova."""
    antigas = {o.id: o for campo in ps.CAMPOS[:2] for o in (*getattr(obra.e, campo), *getattr(obra.e, "saem", {}).get(campo, ()))}
    grupos = []
    for k in range(len(obra.x.criadas)):
        dela = {n: antigas[i] for n in (*m["chapas"], *m["parafusos"]) if (i := obra.x.criadas.get(n + gl._numero(k))) in antigas}  # noqa: SLF001
        if not dela:
            break
        grupos.append(dela)
    if not grupos:
        return None

    def nuvem(pecas: dict) -> np.ndarray:
        return np.concatenate([_cantos(o) if isinstance(o, ps.ChapaMetalica) else np.array(o.lugares, float) for o in pecas.values()])

    def nota(c: Lugar) -> tuple:
        chapas, parafusos = _pecas(m, c)
        novas, achadas = {**chapas, **parafusos}, []
        for dela in grupos:
            a, b = nuvem({n: novas[n] for n in dela}), nuvem(dela)
            igual = _longe(a - a.mean(0), b - b.mean(0)) <= 0.01
            lado = all(ps.escalar(_para_fora(novas[n]), _para_fora(o)) > -0.5 for n, o in dela.items() if isinstance(o, ps.ChapaMetalica))
            if igual and lado:
                achadas.append((0, round(float(np.linalg.norm(a.mean(0) - b.mean(0))), 3)))
        return min(achadas, default=(1, 0.0))
    return nota


def _para_fora(chapa) -> tuple:
    """Para onde a chapa engrossa; zero na centrada."""
    z = sum(chapa.faixa)
    return tuple(math.copysign(1.0, z) * n if abs(z) > 1e-9 else 0.0 for n in chapa.normal)


def _igual_a(chapa, outras):
    """A chapa que já está neste mesmo lugar."""
    meus = _cantos(chapa)
    for q in outras:
        if abs(q.espessura - chapa.espessura) < 0.05 and math.dist(q.origem, chapa.origem) < 10.0:
            seus = _cantos(q)
            if np.linalg.norm(meus.mean(0) - seus.mean(0)) < 0.05 and _longe(meus, seus) < 0.002:
                return q
    return None


def _por(obra, m: dict, c: Lugar, sufixo: str, f) -> bool:
    """Põe em `f` o que falta da ligação neste lugar; False quando ela já está inteira aqui. A chapa que outra ligação já pôs no mesmo lugar, como o
    enrijecedor do pilar comum às vigas dos dois lados, serve às duas (D-3546)."""
    chapas, grupos = _pecas(m, c, sufixo)
    minhas = set(obra.x.criadas.values())
    la = [q for q in obra.e.chapas_metalicas if q.id not in minhas]
    nomes, comuns, de_outra = {}, set(), []
    for nome, chapa in chapas.items():
        _sem_erros(chapa, ps._erros_da_chapa)  # noqa: SLF001
        q = _igual_a(chapa, la)
        n = q.id if q is not None else next((k for k, w in f.chapas.items() if _igual_a(chapa, [w]) is not None), None)
        nomes[nome] = nome + sufixo if n is None else n
        if n is not None:
            comuns.add(nome)
        if q is not None:
            de_outra.append(q.id)
    for grupo in grupos.values():
        _sem_erros(grupo, ps._erros_dos_parafusos)  # noqa: SLF001
        grupo.lugares = [gl._t(p) for p in gl._a_furar(obra, f, grupo.lugares, grupo.direcao, grupo.largura_do_furo)]  # noqa: SLF001
    soldadas = {(s.principal, i) for s in (*obra.e.soldas_metalicas, *f.soldas.values()) if s.id not in minhas for i in s.secundarias}
    soldadas |= {(b, a) for a, b in soldadas}

    def peca(nome: str) -> str:
        if nome[0] == "p":
            return c.retas[int(nome[1:])].id
        if nome not in nomes:
            raise LigacaoInvalida("o modelo guardado não se lê")
        return nomes[nome]
    for nome, grupo in grupos.items():
        x = m["parafusos"][nome]
        grupo.oblongos, grupo.pecas = [(peca(q), *resto) for q, *resto in x.get("oblongos", ())], [peca(q) for q in x.get("pecas", ())]
        if grupo.lugares:                                    # vazio: os furos já estão todos aqui
            _sem_erros(grupo, ps._erros_dos_parafusos)  # noqa: SLF001
    soldas = {}
    for nome, x in m["soldas"].items():
        # a chapa comum pode já estar soldada nesta peça: o pilar, sim; a outra viga, ainda não
        principal, dela = peca(x["principal"]), x["principal"] in comuns
        outras = [i for i, q in {peca(q): q for q in x["secundarias"]}.items() if i != principal and not ((dela or q in comuns) and (principal, i) in soldadas)]
        if outras:
            soldas[nome + sufixo] = _sem_erros(ps.SoldaMetalica(nome + sufixo, principal=principal, secundarias=outras, eletrodo=str(x["eletrodo"]),
                                                                **{k: x[k] for k in ("uniao", "tipo", "perna", "lados")}), ps._erros_da_solda)  # noqa: SLF001
    if len(comuns) == len(chapas) and not soldas and not any(g.lugares for g in grupos.values()):
        return False
    f.chapas.update({nome + sufixo: chapa for nome, chapa in chapas.items() if nome not in comuns})
    f.parafusos.update({nome + sufixo: grupo for nome, grupo in grupos.items() if grupo.lugares})
    f.soldas.update(soldas)
    f.comuns += de_outra
    for ident, a, b, n in c.cortes:
        f.cortar(ident, a, b, n)
    for k, a, b, v0, v1, raio in m["recortes"]:
        r = c.retas[k]
        if float(c.v(m["pecas"][k]["R"][2]) @ r.R[:, 2]) < 0:
            v0, v1 = -v1, -v0
        f.recortes.append((r.id, gl._t(c.p(a)), gl._t(c.p(b)), v0, v1, raio))  # noqa: SLF001
    return True


def _sem_erros(x, erros):
    for _campo, erro in erros(x):
        raise LigacaoInvalida(erro.rstrip("."))
    return x


def _vista(f, m: dict, c: Lugar):
    """A maior chapa de frente, com os furos e o perfil que chega nela de topo."""
    if not f.chapas:
        return None
    chapa = max(f.chapas.values(), key=lambda x: (not x.perfil, x.area))
    furos = [tuple(q) for q in chapa.furos]
    from estructo.aco.fabricacao import PARAFUSOS
    z0, z1 = chapa.faixa
    for g in m["parafusos"].values():                        # os do modelo: `f` não traz os que a peça já tem
        if abs(ps.escalar(c.v(g["direcao"]), chapa.normal)) > pc.DIRETO:
            for x, y, z in map(chapa.no_plano, map(c.p, g["lugares"])):
                xs, ys = zip(*chapa.contorno)
                if z0 - pc.ALCANCE <= z <= z1 + pc.ALCANCE and min(xs) < x < max(xs) and min(ys) < y < max(ys):
                    furos.append((x, y, g.get("furo") or PARAFUSOS[g["diametro"]][1]))
    perfis = []
    for r in c.retas:
        if abs(float(r.a @ np.array(chapa.normal))) > pc.DIRETO and r.s0 - ALCANCE <= r.s(chapa.origem) <= r.s1 + ALCANCE:
            o = r.p(r.s(chapa.origem))
            no_plano = [chapa.no_plano(o + u * r.R[:, 1] + w * r.R[:, 2]) for u, w in r.em(r.s(chapa.origem)).secao]
            perfis.append([(1000 * x, 1000 * y) for x, y, _z in no_plano])
    return gl.Vista([(1000 * x, 1000 * y) for x, y in chapa.contorno], [(1000 * x, 1000 * y, d) for x, y, d in furos], perfis, f"{'Cantoneira' if chapa.perfil else 'Chapa'} {chapa.descricao}")


# --- que ligações a escolha dá ------------------------------------------------------------------------------------------
@_conferido
def que_formam(edificio, ids, v: dict, basta_um: bool = False) -> list[tuple[list[str], dict]]:
    """[(peças, o que muda nos parâmetros)] de cada lugar em que o modelo cabe entre os perfis escolhidos. Sem lugar nenhum e com a conta certa de perfis, a
    própria escolha, para quem gera dizer o motivo. `basta_um`: para saber só se o modelo cabe em algum."""
    m, retas, servem = v.get("modelo"), [], []
    if not m:
        return [(list(ids), {})] if ids and not basta_um else []
    with gl.muitas(edificio, len(ids)):
        for i in ids:
            try:
                retas += _retas(gl._Obra(edificio, lm.LigacaoMetalica(tipo=lm.MONTADA, pecas=[i])).de[i])  # noqa: SLF001
                servem.append(i)
            except LigacaoInvalida:                  # curva, dupla cantoneira ou de altura variável
                pass
    saida: dict[tuple, dict] = {}
    if m["lugar"] == PONTA and v.get("ponta", lm.AUTOMATICO) == lm.AUTOMATICO:
        for i in servem:
            achados = [(ponta, c) for ponta in (lm.NO_INICIO, lm.NO_FIM) for c in lugares(m, [r for r in retas if r.id == i], ponta)[0]]
            melhor = max((round(c.de_pe, 3) for _p, c in achados), default=0.0)
            for ponta in dict.fromkeys(p for p, c in achados if c.de_pe >= melhor - 0.002):
                saida[i, ponta] = {"ponta": ponta}
        novas = [([i], extra) for (i, _p), extra in saida.items()]
    else:
        posicao = v.get("posicao")
        vistos: dict[frozenset, list[str]] = {}
        for c in lugares(m, retas, v.get("ponta", lm.AUTOMATICO), None if posicao is None else posicao / 1000.0, basta_um=basta_um)[0]:
            vistos.setdefault(frozenset(c.ids), c.ids)
        novas = [(x, {}) for x in vistos.values()]
    if novas or basta_um or not ids or len(ids) > len(m["pecas"]):
        return novas
    return [(list(ids), {})]
