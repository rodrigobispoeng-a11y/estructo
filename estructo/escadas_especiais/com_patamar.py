"""VI.10e8 (D-3000 a D-3004): os dois lances lisos e o patamar que só eles sustentam, achados no modelo do edifício. Sem Qt.

Os três viram uma escada em L ou em U do motor em cascas (`analise`). O detalhe sai em `aplicacoes.escada_com_patamar`; as reações nas pontas de
fora vão à grelha e ao pórtico (`analitico.escadas`, D-3006).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.analitico import escadas as ae
from estructo.escadas_especiais import analise as an
from estructo.modelo import escadas as es

TOL = 0.02                       # m: pontas e bordas que contam como encostadas (a do `patamares_soltos`)
TOL_LARGURA = 0.05               # m entre a borda do patamar e a do lance que ainda contam como a mesma
LARGURA_A_MAIS = 0.11            # m do lance fora da largura do cálculo (lance torto no lançamento); a carga dele entra (D-3001)
LARGURA_A_MENOS = 0.01           # m que faltam no lance para a largura do cálculo
TOL_ANGULO = math.radians(2.0)   # entre o lance e os lados do patamar
SOBRA = 0.15                     # m além dos pisos que o lance lançado pode ter; fica no apoio
TOL_DEGRAU = 0.002               # m entre os espelhos dos dois lances


class SemConjunto(ValueError):
    """O patamar solto não forma, com os lances, uma escada em L ou em U que o motor calcule; a mensagem vai para os avisos."""


@dataclass(frozen=True)
class Conjunto:
    """Dois lances e o patamar. `pavimento` é o do patamar, onde o detalhe sai; `pavimentos`, os dos lances."""
    pavimento: object
    laje: object
    lances: tuple                # (o que chega no patamar, o que sai dele)
    pavimentos: tuple
    escada: an.EscadaEspecial    # sem as cargas nem os apoios
    direita: bool
    pe: tuple[float, float]      # m, na planta: o pé do primeiro lance, no eixo
    sentido: tuple[float, float]             # unitário, da subida do primeiro lance
    chegada: tuple[float, float]             # m: o fim do segundo lance, no eixo (o último espelho)
    sentido_2: tuple[float, float]
    sobras: tuple[float, float] = (0.0, 0.0)              # m que os dois lances lançados têm além dos pisos, na ponta de fora
    ocorrencia: int = 1                                   # a do pavimento do patamar
    ocorrencias: tuple[int, int] = (1, 1)                 # as dos pavimentos dos lances

    @property
    def nome(self) -> str:
        return f"{self.lances[0].nome}/{self.lances[1].nome} E PATAMAR {self.laje.nome}"

    @property
    def ids(self) -> tuple[str, str]:
        return tuple(e.id for e in self.lances)

    def com_os_apoios(self) -> an.EscadaEspecial:
        """A escada com o pé e o topo engastados onde o apoio lançado é «Engastada»; senão, apoiados."""
        def ligacao(e, extremo):
            return "Engastado" if any(a.extremo == extremo and a.ligacao == "Engastada" for a in e.apoios or ()) else "Apoiado"
        return replace(self.escada, apoio_pe=ligacao(self.lances[0], "Início"), apoio_topo=ligacao(self.lances[1], "Fim"))


# ---------------------------------------------------------------------------------------------------------- o conjunto
def _cruz(a, b) -> float:
    return a[0] * b[1] - a[1] * b[0]


def _retangulo(contorno, u, nome: str) -> tuple[float, float, float, float]:
    """(s0, s1, t0, t1) do patamar nos eixos `u` e à esquerda dele. O contorno importado com só metade do retângulo (um triângulo
    retângulo, D-1428) vale pelo retângulo inteiro."""
    from estructo.geometria import poligonos as pg
    ss = [x * u[0] + y * u[1] for x, y in contorno]
    ts = [-x * u[1] + y * u[0] for x, y in contorno]
    s0, s1, t0, t1 = min(ss), max(ss), min(ts), max(ts)
    cheio, area = (s1 - s0) * (t1 - t0), abs(pg.area(contorno))
    if abs(area - cheio) > TOL * (s1 - s0 + t1 - t0) and not (len(contorno) == 3 and abs(area - cheio / 2) <= 0.02 * cheio):
        raise SemConjunto(f"o contorno de {nome} não é um retângulo nos eixos dos lances")
    return s0, s1, t0, t1


def _faixa(e, u, patamar: tuple[float, float]) -> tuple[float, float]:
    """O que a largura do lance ocupa na perpendicular de `u`, ao longo dele todo, sem passar do patamar."""
    centros = [-x * u[1] + y * u[0] for x, y in e.pontos]
    meia = float(e.largura) / 2
    return max(max(centros) - meia, patamar[0]), min(min(centros) + meia, patamar[1])


def _conferir_largura(lances, *faixas) -> None:
    for e, (y0, y1) in zip(lances, faixas):
        if y1 - y0 - float(e.largura) > LARGURA_A_MENOS:
            raise SemConjunto(f"{e.nome}, com {100 * e.largura:.0f} cm, é mais estreito que os {100 * (y1 - y0):.0f} cm do patamar em que chega")
        if float(e.largura) - (y1 - y0) > LARGURA_A_MAIS:
            raise SemConjunto(f"{e.nome}, com {100 * e.largura:.0f} cm, só tem {100 * (y1 - y0):.0f} cm do patamar para chegar")


def _so_carga_por_area(edificio, pav, laje, ocorrencia: int) -> None:
    from estructo.cargas import escadas_helicoidais
    from estructo.geometria import poligonos as pg
    contorno = [tuple(map(float, q)) for q in laje.contorno]
    da_helicoidal = escadas_helicoidais.forcas(edificio).por_planta.get((pav.id, ocorrencia), ())
    pontuais = [x for x in (*(getattr(pav, "cargas_pontuais", None) or ()), *da_helicoidal) if any(x.permanente) or any(x.variavel)]
    if any(float(x.valor) for x in laje.cargas_lineares or ()) or any(pg.ponto_no_poligono(x.ponto, contorno) != pg.FORA for x in pontuais):
        raise SemConjunto("há carga linear ou concentrada nele, que o cálculo em conjunto não considera")


def _montar(edificio, pav, laje, chegam, ocorrencia: int = 1) -> Conjunto:
    from estructo.modelo import pavimento_tipo as pt
    laje = pt.ler(laje, pav.id, ocorrencia)
    _so_carga_por_area(edificio, pav, laje, ocorrencia)
    if len(chegam) != 2:
        raise SemConjunto(f"{len(chegam)} lances chegam nele; o cálculo em conjunto é para dois")
    if sorted(p.ponta for p in chegam) != ["pé", "topo"]:
        raise SemConjunto("os dois lances sobem dele ou descem dele")
    chegam = sorted(chegam, key=lambda p: p.ponta, reverse=True)
    pavs, lances = [], []
    for p in chegam:
        q = next(x for x in edificio.pavimentos if x.id == p.pavimento_id)
        pavs.append(q)
        lances.append(pt.ler(next(e for e in q.escadas if e.id == p.escada_id), q.id, p.ocorrencia))
    a, b = lances
    if any(es.tipo(e) != "Lisa" for e in lances):
        raise SemConjunto("os lances não são de escada lisa")
    if any(max(1, int(q.repeticoes or 1)) != max(1, int(pav.repeticoes or 1)) for q in pavs):
        raise SemConjunto("os lances são de pavimentos com repetições diferentes")
    if abs(float(a.espessura) - float(b.espessura)) > 1e-4:
        raise SemConjunto("os lances têm espessuras diferentes")
    n = [round((float(e.desnivel_inicio) - float(e.desnivel_fim)) / float(e.espelho)) for e in lances]
    if min(n) < 2:
        raise SemConjunto("há lance com menos de dois degraus")
    if abs(float(a.espelho) - float(b.espelho)) > TOL_DEGRAU:
        raise SemConjunto("os degraus dos dois lances têm espelhos diferentes")
    # a cota de cada ponta sai do modelo: o espelho médio leva do pé à chegada
    subida = sum(float(e.desnivel_inicio) - float(e.desnivel_fim) for e in lances)
    contorno = [tuple(map(float, q)) for q in laje.contorno]
    # os eixos são os do patamar, no lado mais perto do sentido do primeiro lance
    u = es.direcao(a)
    lado = min(((q[0] - p[0], q[1] - p[1]) for p, q in zip(contorno, contorno[1:] + contorno[:1]) if math.dist(p, q) > TOL),
               key=lambda v: min(abs(math.remainder(math.atan2(v[1], v[0]) - math.atan2(u[1], u[0]), math.pi / 2)), 9.0))
    giro = math.remainder(math.atan2(lado[1], lado[0]) - math.atan2(u[1], u[0]), math.pi / 2)
    if abs(giro) > TOL_ANGULO:
        raise SemConjunto(f"{a.nome} não chega na perpendicular de {laje.nome}")
    ang = math.atan2(u[1], u[0]) + giro
    u, v = (math.cos(ang), math.sin(ang)), (-math.sin(ang), math.cos(ang))

    def local(q):
        return q[0] * u[0] + q[1] * u[1], q[0] * v[0] + q[1] * v[1]
    s0, s1, t0, t1 = _retangulo(contorno, u, laje.nome)
    ub = es.direcao(b)
    desvio = math.atan2(_cruz(u, ub), u[0] * ub[0] + u[1] * ub[1])
    em_u = abs(abs(desvio) - math.pi) <= TOL_ANGULO
    if not em_u and abs(abs(desvio) - math.pi / 2) > TOL_ANGULO:
        raise SemConjunto("os lances seguem no mesmo sentido ou em ângulo: não formam um L nem um U")
    fa = _faixa(a, u, (t0, t1))
    if abs(local(a.pontos[1])[0] - s0) > TOL:
        raise SemConjunto(f"{a.nome} não termina na borda de {laje.nome}")
    L = [local(a.pontos[1])[0] - local(a.pontos[0])[0]]
    if em_u:
        fb, u2 = _faixa(b, u, (t0, t1)), (-u[0], -u[1])
        if abs(local(b.pontos[0])[0] - s0) > TOL:
            raise SemConjunto(f"{b.nome} não sai da mesma borda de {laje.nome}")
        L.append(local(b.pontos[0])[0] - local(b.pontos[1])[0])
        direita = sum(fb) < sum(fa)
        baixo, alto = (fb, fa) if direita else (fa, fb)
        if baixo[1] > alto[0]:                             # sobrepostos no lançamento: cada um até o meio
            meio = (baixo[1] + alto[0]) / 2
            baixo, alto = (baixo[0], meio), (meio, alto[1])
        if max(baixo[0] - t0, t1 - alto[1]) > TOL_LARGURA:
            raise SemConjunto(f"{laje.nome} passa da largura dos lances")
        baixo, alto = (t0, baixo[1]), (alto[0], t1)
        fa, fb = (alto, baixo) if direita else (baixo, alto)
        vao, eixo2 = alto[0] - baixo[1], (s0, sum(fb) / 2)
    else:
        direita = desvio < 0
        u2, borda = ((-v[0], -v[1]), t0) if direita else (v, t1)
        cs = [local(q)[0] for q in b.pontos]
        meia = float(b.largura) / 2
        fb = max(max(cs) - meia, s0), min(min(cs) + meia, s1)
        if abs(local(b.pontos[0])[1] - borda) > TOL:
            raise SemConjunto(f"{b.nome} não sai da borda de {laje.nome}")
        L.append(abs(local(b.pontos[1])[1] - borda))
        if max(fa[0] - t0, t1 - fa[1], fb[0] - s0, s1 - fb[1]) > TOL_LARGURA:
            raise SemConjunto(f"{laje.nome} passa da largura dos lances")
        fa, fb, vao, eixo2 = (t0, t1), (s0, s1), 0.0, ((s0 + s1) / 2, borda)
    _conferir_largura(lances, fa, fb)
    larguras = fa[1] - fa[0], fb[1] - fb[0]
    if min(larguras) < 0.40:
        raise SemConjunto("os lances não cabem na largura dele")
    p = _piso(L, n, lances, laje)
    e = an.EscadaEspecial("Em U" if em_u else "Em L", round(larguras[0], 4), float(a.espessura), p, subida / sum(n), n[0], degraus_2=n[1],
                          patamar=round(s1 - s0, 4) if em_u else 0.0, vao_central=round(max(vao, 0.0), 4) if em_u else 0.0,
                          espessura_patamar=float(laje.espessura), degrau_no_patamar=True,
                          largura_2=round(larguras[1], 4) if abs(larguras[1] - larguras[0]) > 1e-3 else 0.0)

    def planta(s, t):
        return s * u[0] + t * v[0], s * u[1] + t * v[1]
    ini = planta(*eixo2)
    return Conjunto(pav, laje, (a, b), tuple(pavs), e, direita, planta(s0 - e.planta_1, sum(fa) / 2), u,
                    (ini[0] + e.planta_2 * u2[0], ini[1] + e.planta_2 * u2[1]), u2,
                    (L[0] - e.planta_1, L[1] - e.planta_2), ocorrencia, tuple(p.ocorrencia for p in chegam))


def _piso(L, n, lances, laje) -> float:
    """O piso do modelo, com o que sobrar do comprimento lançado dentro do apoio; se os pisos não couberem, o médio."""
    p = min(float(e.piso) for e in lances)
    if max(float(e.piso) for e in lances) - p <= TOL_DEGRAU and all(-0.01 <= c - (k - 1) * p <= SOBRA for c, k in zip(L, n)):
        return p
    p = sum(L) / (sum(n) - 2)
    if any(abs(c - (k - 1) * p) > TOL for c, k in zip(L, n)):
        raise SemConjunto(f"os degraus dos lances não dão o mesmo piso até {laje.nome}")
    return p


def conjuntos(edificio, todas: bool = False, lidos: tuple | None = None) -> tuple[list[Conjunto], list[tuple]]:
    """(conjuntos, [(pavimento, laje, motivo)] dos patamares soltos que ficam sem armadura), na primeira ocorrência de cada pavimento ou em
    `todas`. `lidos`: as pontas dos lances e os patamares soltos que `analitico.escadas` já leu (`patamares_por_planta`)."""
    pontas, por_planta = lidos or ae.patamares_por_planta(edificio, todas)
    feitos, sem = [], []
    vezes: dict[tuple[str, int], int] = {}      # patamares soltos em que cada lance chega
    pavs = {p.id: p for p in edificio.pavimentos}
    for (pav_id, k), soltos in por_planta.items():
        pav = pavs[pav_id]
        for laje in pav.lajes:
            if laje.id not in soltos:
                continue
            contorno, z = soltos[laje.id]
            chegam = [p for p in pontas if not p.especial and not p.rampa and abs(p.z - z) <= ae.TOL_PATAMAR_Z
                      and ae._dist_poligono(contorno, list(p.pontos)) <= ae.TOL_PATAMAR]
            for i in {(p.escada_id, p.ocorrencia) for p in chegam}:
                vezes[i] = vezes.get(i, 0) + 1
            try:
                feitos.append(_montar(edificio, pav, laje, chegam, k))
            except SemConjunto as erro:
                sem.append((pav, laje, str(erro)))
    # o lance entre dois patamares soltos: numa das pontas o apoio dele é o outro patamar, armado ou não
    repetidos = [c for c in feitos if any(vezes[i] > 1 for i in zip(c.ids, c.ocorrencias))]
    sem += [(c.pavimento, c.laje, "um dos lances chega também em outro patamar sem apoio") for c in repetidos]
    return [c for c in feitos if c not in repetidos], sem
