"""PRE.13f (D-3625): a armadura dos consolos junto da do pilar pré-moldado em «Ferros em 3D», no IFC e no Viewer. Sem Qt.

As barras são as do consolo calculado (`consolo_3d.barras_consolo`), levadas aos eixos da peça do pilar (`pilar_pre_3d`: origem no centro da
seção, x ao longo de b, y ao longo de h, z da ponta de baixo para cima). O pilar não muda de quantidade nem de bitola; o encaixe é o da montagem:
o tirante passa entre as barras do pilar, os laços vão por fora delas, e o estribo do pilar que cairia num ferro do consolo sobe ou desce."""
from __future__ import annotations

import itertools
import math
from dataclasses import replace
from functools import lru_cache

import numpy as np

from estructo.colisao import barra3d as b3
from estructo.colisao import hospedeiro as hp
from estructo.colisao.consolo_3d import AMARRADAS
from estructo.colisao.distancia import segmentos
from estructo.colisao.ocorrencias import espacamento_minimo

PASSO = 0.001                    # m, da procura do lugar
CORDA = 0.0005                   # m, da flecha das cordas nas dobras
AO_LADO = 0.06                   # m, o quanto uma barra do tirante anda para o lado
ACIMA = 0.10                     # m, o quanto o laço sobe, para junto do tirante, para cruzar o de outro consolo
ABAIXO = 0.06                    # m, e o quanto desce
RECUO_CONSTRUTIVA = 0.03         # m, o quanto a barra construtiva recua ao longo da mísula para os laços passarem por fora dela
NO_ESTRIBO = 0.07                # m, o quanto o estribo do pilar sobe ou desce


def dados(peca, armados: dict) -> list[dict]:
    """Os consolos dimensionados da `Peca` do pilar, em tipos simples; `armados`: {id do consolo: (nome, `ResultadoConsolo`)}. Dos dois opostos de
    tirante passante, o primeiro leva o tirante e a costura inteiros, e o outro tem em «par» o nome dele (D-3702)."""
    from estructo.colisao.consolo_3d import barras_consolo
    from estructo.geometria.consolo_na_peca import do_pilar
    saida, passantes = [], []
    todos = [x for x in do_pilar(peca) if x.id in armados]
    for x in todos:
        nome, r = armados[x.id]
        par = None
        if r.dados.oposto:
            em_frente = next((y for y in todos if y is not x and armados[y.id][1].dados.oposto and abs(y.base - x.base) < 1e-3
                              and math.cos(y.direcao - x.direcao) < -0.9998 and _de_frente(x, y)), None)
            if em_frente is None:
                r = replace(r, dados=replace(r.dados, oposto=False))
            elif any(em_frente is y for y in passantes):
                par = armados[em_frente.id][0]
            else:
                passantes.append(x)
        us, vs = zip(*x.secao)
        centro = ((min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2)
        face = [sum(p[k] for p in x.face) / 2 - centro[k] for k in (0, 1)]
        barras, _hosp, contatos = barras_consolo(r)
        if par is not None:
            barras = [b for b in barras if _peca(b.id) not in ("tirante", "costura")]
        ordem = {b.id: k for k, b in enumerate(barras)}
        saida.append({"nome": nome, "origem": [*(round(v, 6) for v in face), round(x.base, 6)], "direcao": round(x.direcao, 9),
                      "medidas": [x.b, x.comprimento, x.h_ponta, x.h_misula], "cobrimento": float(r.dados.cobrimento),
                      "barras": [[_peca(b.id), b.marca, float(b.bitola), b.uso, b.fechada, [[float(v) for v in q] for q in b.pontos]]
                                 for b in barras],
                      "contatos": sorted(sorted(ordem[i] for i in ij) for ij in contatos if all(i in ordem for i in ij)),
                      **({"par": par} if par is not None else {})})
    return saida


def _de_frente(x, y) -> bool:
    """Os meios das faces de dois `ConsoloNaPeca` opostos estão no mesmo eixo?"""
    dx, dy = (sum(p[k] for p in y.face) / 2 - sum(p[k] for p in x.face) / 2 for k in (0, 1))
    return abs(-dx * math.sin(x.direcao) + dy * math.cos(x.direcao)) <= 0.006


def _peca(ident: str) -> str:
    return ident.partition("#")[2].rstrip("0123456789")


def bitola_do_laco(consolos) -> float:
    """mm, a do laço mais grosso, que recua as barras do pilar como o estribo; 0 sem consolo."""
    return max((bitola for c in consolos for peca, _m, bitola, *_r in c["barras"] if peca == "costura"), default=0.0)


def _toca(a: b3.Barra3D, outra: b3.Barra3D, livre: float = PASSO) -> bool:
    """Os eixos, com as dobras, ficam a menos que os dois raios com as nervuras e `livre` (m)?"""
    folga = (a.diametro() + outra.diametro()) / 2000.0 + livre - 1e-9
    (pa, qa), (pb, qb) = _eixo(a), _eixo(outra)
    if (np.maximum(pa, qa).max(0) + folga < np.minimum(pb, qb).min(0)).any() or (np.maximum(pb, qb).max(0) + folga < np.minimum(pa, qa).min(0)).any():
        return False
    # só os pares de trechos com as caixas perto uma da outra
    perto = ((np.minimum(pa, qa)[:, None] <= np.maximum(pb, qb)[None] + folga) & (np.minimum(pb, qb)[None] <= np.maximum(pa, qa)[:, None] + folga)).all(2)
    return any(segmentos(pa[i].tolist(), qa[i].tolist(), pb[j].tolist(), qb[j].tolist())[0] < folga for i, j in np.argwhere(perto).tolist())


def _atravessa(a: b3.Barra3D, outra: b3.Barra3D) -> bool:
    """Uma entra na outra, pelo diâmetro nominal? Encostadas, amarradas, não."""
    return _toca(a, outra, (a.bitola + outra.bitola - a.diametro() - outra.diametro()) / 2000.0)


def _eixo(b: b3.Barra3D) -> tuple:
    """(pontas de início, pontas de fim) dos trechos retos e das dobras em cordas."""
    p0 = b.pontos[0]
    p, q = _forma(tuple(tuple(round(x - y, 7) for x, y in zip(p, p0)) for p in b.pontos), b.bitola, b.uso, b.fechada, b.papel)
    return p + p0, q + p0


@lru_cache(maxsize=256)
def _forma(pontos, bitola, uso, fechada, papel) -> tuple:
    partes = b3.capsulas(b3.Barra3D("", pontos, bitola=bitola, uso=uso, fechada=fechada, papel=papel), CORDA)
    return np.array([c.a for c in partes]), np.array([c.b for c in partes])


def _trechos(b: b3.Barra3D) -> list[tuple]:
    pontos = (*b.pontos, b.pontos[0]) if b.fechada else b.pontos
    return list(zip(pontos, pontos[1:]))


def _andar(b: b3.Barra3D, v) -> b3.Barra3D:
    return replace(b, pontos=tuple(tuple(p[k] + v[k] for k in range(3)) for p in b.pontos))


def _mais_perto(limite: float, primeiro: float = 0.0):
    """0, e daí para os dois lados, começando pelo lado de `primeiro`."""
    s = -1.0 if primeiro < 0 else 1.0
    yield 0.0
    for k in range(1, int(round(limite / PASSO)) + 1):
        yield s * k * PASSO
        yield -s * k * PASSO


def _no_lugar(c: dict, nome: str) -> list[b3.Barra3D]:
    (x0, y0, z0), (co, si) = c["origem"], (math.cos(c["direcao"]), math.sin(c["direcao"]))
    saida = []
    for n, (peca, marca, bitola, uso, fechada, pontos) in enumerate(c["barras"], 1):
        saida.append(b3.Barra3D(f"{nome} N{marca}#{n}", tuple((x0 + x * co - y * si, y0 + x * si + y * co, z0 + z) for x, y, z in pontos),
                                bitola=bitola, uso=uso, papel="estribo" if uso == "estribo" else "longitudinal", fechada=fechada, marca=marca,
                                elemento=nome, so_choque=peca == "pino"))
    return saida


def _de_lado(b: b3.Barra3D, c: dict, y: float, limite: float, obstaculos, livre: float = PASSO, soltos=()) -> b3.Barra3D | None:
    """A barra do consolo `c`, a `y` (m) do meio dele, no lugar mais perto em que não toca os `obstaculos`, com `livre` (m), nem os `soltos`."""
    lado = (-math.sin(c["direcao"]), math.cos(c["direcao"]), 0.0)
    for v in _mais_perto(AO_LADO, -y):
        q = _andar(b, tuple(v * i for i in lado))
        if abs(y + v) <= limite + 1e-9 and not any(_toca(q, x, livre) for x in obstaculos) and not any(_toca(q, x) for x in soltos):
            return q
    return None


def _quais(c: dict, *pecas: str) -> list[int]:
    return [n for n, (peca, *_r) in enumerate(c["barras"]) if peca in pecas]


def _tirantes(c: dict, nome: str, retas: list) -> list[b3.Barra3D]:
    """As barras de um consolo com o tirante entre as `retas` (do pilar e dos tirantes dos outros consolos). Ele anda de lado, com o espaço da
    norma quando há lugar para ele. A altura é a do cálculo, que já desconta a descida do que cruza o de um consolo da face vizinha (D-3627). Sem
    lugar para uma, só ela fica onde o detalhe a põe, e o aviso de colisão mostra."""
    barras = _no_lugar(c, nome)
    ys = {n: c["barras"][n][5][0][1] for n in _quais(c, "tirante")}
    meia, pinos = max(map(abs, ys.values()), default=0.0), [barras[n] for n in _quais(c, "pino")]
    achados: list[dict[int, b3.Barra3D]] = []
    # na ordem do detalhe; se alguma ficar sem lugar, as de fora primeiro, que têm o canto do estribo
    for ordem in (list(ys), sorted(ys, key=lambda n: -abs(ys[n]))):
        feitos: dict[int, b3.Barra3D] = {}
        for n in ordem:
            b, outras = barras[n], [*retas, *feitos.values()]
            espacos = (espacamento_minimo(b.bitola, False) + PASSO, 0.015, 0.010, 0.005, PASSO)      # o da norma ou o maior que couber
            q = next((q for livre in espacos if (q := _de_lado(b, c, ys[n], meia, outras, livre, pinos)) is not None), None)
            if q is not None:
                feitos[n] = q
        achados.append(feitos)
        if len(feitos) == len(ys):
            break
    feitos = max(achados, key=len)
    return [feitos.get(n, b) for n, b in enumerate(barras)]


def _recuadas(c: dict, barras: list) -> list[list[b3.Barra3D]]:
    """As construtivas do consolo cada vez mais longe da ponta, ao longo da mísula, com o mesmo cobrimento nela: a primeira é a do detalhe."""
    _larg, comprimento, _hp, h_misula = c["medidas"]
    co, si, tang = math.cos(c["direcao"]), math.sin(c["direcao"]), h_misula / comprimento
    estribos, saida = [barras[n] for n in _quais(c, "estribo")], []
    for k in range(0, int(round(RECUO_CONSTRUTIVA / PASSO)) + 1, 2):
        v = k * PASSO
        r = [_andar(barras[n], (-v * co, -v * si, -v * tang)) for n in _quais(c, "construtiva")]
        if not saida or not any(_atravessa(b, e) for b in r for e in estribos):
            saida.append(r)
    return saida


class _Laco:
    """Um laço da costura e as alturas em que ele cabe no próprio consolo."""

    def __init__(self, nome: str, c: dict, n: int, b: b3.Barra3D, fixas: list, recuadas: list):
        self.nome, self.n, self.b, self.recuadas, self.z = nome, n, b, recuadas, b.pontos[0][2]
        _larg, comprimento, _hp, h_misula = c["medidas"]
        tang, pontos = h_misula / comprimento, c["barras"][n][5]
        ate_a_misula = pontos[0][2] - tang * max(q[0] for q in pontos) - (c["cobrimento"] + b.bitola / 2000.0) * math.hypot(1.0, tang)
        ate_o_tirante = min(ACIMA, max(q[5][-1][2] for q in c["barras"] if q[0] == "tirante") - pontos[0][2])
        self.lugares = [v for v in _mais_perto(ACIMA) if -min(max(ate_a_misula, 0.0), ABAIXO) - 1e-9 <= v <= ate_o_tirante
                        and not any(_atravessa(self.em(v), x) for x in fixas)]
        self._servem: dict[float, frozenset] = {}

    def em(self, v: float) -> b3.Barra3D:
        return _andar(self.b, (0.0, 0.0, v))

    def servem(self, v: float) -> frozenset:
        """Os recuos das construtivas que deixam o laço passar na altura `v`."""
        if v not in self._servem:
            q = self.em(v)
            self._servem[v] = frozenset(k for k, r in enumerate(self.recuadas) if not any(_atravessa(x, q) for x in r))
        return self._servem[v]


def _em_planta(a: b3.Barra3D, b: b3.Barra3D) -> float:
    """m, entre os eixos de dois laços deitados, em planta."""
    (pa, qa), (pb, qb) = (tuple(np.column_stack((x[:, :2], np.zeros(len(x)))).tolist() for x in _eixo(b_)) for b_ in (a, b))
    return min(segmentos(p, q, r, s)[0] for p, q in zip(pa, qa) for r, s in zip(pb, qb))


def _alturas(lacos: list[_Laco], livre: float, planta: dict, de_cima: bool, parcial: bool = False) -> tuple[dict, dict] | None:
    """({(consolo, laço): quanto sobe ou desce}, {consolo: recuo das construtivas}) com `livre` (m) entre os laços, do mais alto para o
    mais baixo: cada um no lugar mais perto do dele ou, `de_cima`, no mais alto. None se algum não couber; com `parcial`, ele fica onde estava."""
    postos: list[tuple[_Laco, float]] = []
    recuos: dict[str, frozenset] = {}
    for x in lacos:
        serve = recuos.get(x.nome, frozenset(range(len(x.recuadas))))

        def cabe(v: float, x=x, serve=serve) -> bool:
            for y, w in postos:
                pede = (x.b.diametro() + y.b.diametro()) / 2000.0 + livre
                if math.hypot(planta[x.b.id, y.b.id], x.z + v - y.z - w) < pede - 1e-9:
                    return False
            return bool(x.servem(v) & serve)
        v = next((v for v in (sorted(x.lugares, reverse=True) if de_cima else x.lugares) if cabe(v)), None)
        if v is None:
            if not parcial:
                return None
            v = 0.0
        else:
            recuos[x.nome] = x.servem(v) & serve
        postos.append((x, v))
    return {(x.nome, x.n): v for x, v in postos}, {nome: min(s) for nome, s in recuos.items()}


def _lacos(em_ordem: list, postas: dict[str, list], do_pilar: list, sem_lugar) -> None:
    """Põe em `postas` os laços e as construtivas no lugar. Os laços dos consolos ficam um acima do outro, com um diâmetro livre, o que o gancho
    pede, ou com o maior espaço que couber. `sem_lugar(barras)`: quantos estribos do pilar não acham lugar entre elas."""
    nomes = list(postas)
    dono = _donos(em_ordem, nomes)
    retas = [postas[nome][n] for c, nome in zip(em_ordem, nomes) for n in _quais(c, "tirante", "solda", "pino")]
    recuadas = {nome: _recuadas(c, postas[nome]) for c, nome in zip(em_ordem, nomes)}
    # o laço passante cruza as construtivas dos dois consolos opostos, que recuam juntas
    juntas = {nome: [sum(q, []) for q in zip(*(recuadas[x] for x in nomes if dono[x] == nome))] for nome in nomes if dono[nome] == nome}
    # e o de um consolo sozinho vai até a face de trás, onde entram as construtivas do que está na face oposta (D-3704)
    opostas = {nome: [postas[outro][n] for x, outro in zip(em_ordem, nomes) if dono[outro] != dono[nome] and math.cos(x["direcao"] - c["direcao"]) < -0.9998
                      for n in _quais(x, "construtiva")] for c, nome in zip(em_ordem, nomes)}
    lacos = [_Laco(nome, c, n, postas[nome][n], [*retas, *opostas[nome]], juntas[dono[nome]])
             for c, nome in zip(em_ordem, nomes) for n in _quais(c, "costura")]
    lacos.sort(key=lambda x: -round(x.z, 3))
    planta = {(x.b.id, y.b.id): _em_planta(x.b, y.b) for x, y in itertools.combinations(lacos, 2)}
    planta |= {(b, a): v for (a, b), v in planta.items()}

    def montadas(alturas, recuos) -> dict[str, list]:
        saida = {nome: list(postas[nome]) for nome in nomes}
        for x in lacos:
            saida[x.nome][x.n] = x.em(alturas[x.nome, x.n])
        for c, nome in zip(em_ordem, nomes):
            for n, b in zip(_quais(c, "construtiva"), recuadas[nome][recuos.get(dono[nome], 0)]):
                saida[nome][n] = b
        return saida
    melhor, falta = None, math.inf
    if lacos:
        for livre in (max(x.b.diametro() for x in lacos) / 1000.0 + PASSO, 0.010, 0.0075, 0.005, PASSO):
            for de_cima in (False, True):
                achado = _alturas(lacos, livre, planta, de_cima)
                if achado is None:
                    continue
                novas = montadas(*achado)
                n = sem_lugar([b for lista in novas.values() for b in lista])
                if n < falta:
                    melhor, falta = novas, n
                if not falta:
                    break
            if not falta:
                break
        if melhor is None:
            melhor = montadas(*_alturas(lacos, PASSO, planta, False, parcial=True))
        postas.update(melhor)
    tirantes = [b for b in retas if not b.so_choque]
    feitas: list[b3.Barra3D] = []
    for c, nome in zip(em_ordem, nomes):
        barras, solda = postas[nome], {postas[nome][n].id for n in _quais(c, "solda")}
        em_volta = [*do_pilar, *(b for b in tirantes if b.id not in solda), *feitas]
        for n in _quais(c, "construtiva"):
            y = c["barras"][n][5][0][1]
            barras[n] = _de_lado(barras[n], c, y, abs(y), em_volta) or barras[n]
            feitas.append(barras[n])


def _donos(em_ordem: list, nomes: list[str]) -> dict[str, str]:
    """{consolo: o que leva o tirante e a costura dele}: ele mesmo ou, nos opostos, o par na mesma altura."""
    return {nome: next((outro for x, outro in zip(em_ordem, nomes) if x["nome"] == c.get("par") and abs(x["origem"][2] - c["origem"][2]) < 1e-3), nome)
            for c, nome in zip(em_ordem, nomes)}


def _do_tirante(c: dict) -> float:
    """m, a altura do tirante no pilar."""
    altura = {peca: pontos[-1][2] + (bitola / 1000.0 if peca == "solda" else 0.0) for peca, _m, bitola, _u, _f, pontos in c["barras"]}
    return c["origem"][2] + altura.get("tirante", altura.get("solda", 0.0))             # a soldada fica encostada por baixo dele


def colocar(consolos, do_pilar: list, sem_lugar=lambda barras: 0) -> tuple[list, list, set]:
    """(barras, concreto, contatos esperados) dos consolos, com as barras em pé do pilar já no lugar em `do_pilar`. `sem_lugar`: como em `_lacos`."""
    barras, concreto, contatos, vezes = [], [], set(), {}
    # os de cima primeiro; os de faces opostas um depois do outro, que os tirantes deles dividem a mesma camada
    em_ordem = sorted(consolos, key=lambda c: (-round(_do_tirante(c), 2), abs(math.sin(c["direcao"])) > 0.5))
    postas: dict[str, list] = {}                            # todos os tirantes antes dos laços, que desviam deles
    for c in em_ordem:
        vezes[c["nome"]] = vezes.get(c["nome"], 0) + 1
        nome = c["nome"] + (f" ({vezes[c['nome']]})" if vezes[c["nome"]] > 1 else "")       # o mesmo consolo em cada repetição do pavimento
        postas[nome] = _tirantes(c, nome, [*do_pilar, *(outro[n] for outro, x in zip(postas.values(), em_ordem) for n in _quais(x, "tirante", "solda"))])
    _lacos(em_ordem, postas, do_pilar, sem_lugar)
    dono = _donos(em_ordem, list(postas))
    for c, nome in zip(em_ordem, postas):
        if dono[nome] != nome:                              # amarrados no tirante e na costura que vêm do outro
            x = next(q for q, n in zip(em_ordem, postas) if n == dono[nome])
            contatos |= {frozenset((postas[dono[nome]][i].id, postas[nome][j].id)) for a, b in AMARRADAS for p, q in ((a, b), (b, a))
                         for i in _quais(x, p) for j in _quais(c, q) if p in ("tirante", "costura")}
    for c, (nome, suas) in zip(em_ordem, postas.items()):
        contatos |= {frozenset((suas[i].id, suas[j].id)) for i, j in c["contatos"]}
        contatos |= {frozenset((a.id, x.id)) for a in suas for x in barras if (a.uso == "estribo") != (x.uso == "estribo")}      # dobra no laço
        barras += suas
        largura, comprimento, h_ponta, h_misula = c["medidas"]
        co, si = math.cos(c["direcao"]), math.sin(c["direcao"])
        x0, y0, z0 = c["origem"]
        concreto.append(hp.Prisma(f"Consolo {nome}", ((0.0, 0.0), (comprimento, h_misula), (comprimento, h_ponta + h_misula), (0.0, h_ponta + h_misula)),
                                  largura, origem=(x0 - si * largura / 2, y0 + co * largura / 2, z0), eixo_u=(co, si, 0.0), eixo_v=(0.0, 0.0, 1.0),
                                  cobrimento=c["cobrimento"]))
    return barras, concreto, contatos


def fora_da_misula(concreto):
    """A função (barra) → a barra do consolo fica com o cobrimento da face inclinada dele? As outras barras servem sempre."""
    misulas = {h.id: h for h in concreto if h.id.startswith("Consolo ")}

    def serve(b: b3.Barra3D) -> bool:
        dele = misulas.get(f"Consolo {b.elemento}")
        if dele is None:
            return True
        # a dele e a do oposto, onde o laço passante entra
        for h in (h for h in misulas.values() if abs(h.origem[2] - dele.origem[2]) < 1e-3 and (h is dele or sum(p * q for p, q in zip(h.eixo_u, dele.eixo_u)) < -0.9998)):
            (u0, v0), (u1, v1) = h.contorno[:2]
            tang = (v1 - v0) / (u1 - u0)
            pede = (h.cobrimento + b.bitola / 2000.0) * math.hypot(1.0, tang) - 1e-6
            for p in b.pontos:
                x, z = (sum((p[k] - h.origem[k]) * e[k] for k in range(3)) for e in (h.eixo_u, h.eixo_v))
                if x > 0 and z - tang * x < pede:
                    return False
        return True
    return serve


def ocupado(barras, b: float, h: float, cobrimento: float) -> list[tuple[float, float]]:
    """[(z0, z1)] em que os ferros dos consolos cruzam a camada de estribo do pilar de seção b × h, com o raio deles."""
    faixas = []
    for x in barras:
        r = x.diametro() / 2000.0
        for p, q in _trechos(x):
            t0, t1 = 0.0, 1.0                                  # o pedaço de dentro da seção
            for k, meia in ((0, b / 2), (1, h / 2)):
                a, d = p[k], q[k] - p[k]
                if abs(d) < 1e-9:
                    t0, t1 = (t0, t1) if abs(a) <= meia else (1.0, 0.0)
                else:
                    u, v = sorted(((-meia - a) / d, (meia - a) / d))
                    t0, t1 = max(t0, u), min(t1, v)
            if t1 <= t0 or abs(q[2] - p[2]) > 0.9 * math.dist(p, q):      # fora, ou em pé, por dentro do estribo
                continue
            if abs(q[2] - p[2]) > 1e-6:                        # inclinada: só onde passa pela camada do estribo, junto da face
                perto = cobrimento + 0.02
                t0 = max(t0, t1 - perto / max(math.dist(p[:2], q[:2]), 1e-9)) if _na_face(p, q, t1, b, h) else t0
                t1 = min(t1, t0 + perto / max(math.dist(p[:2], q[:2]), 1e-9)) if not _na_face(p, q, t1, b, h) else t1
            zs = [p[2] + t * (q[2] - p[2]) for t in (t0, t1)]
            faixas.append((min(zs) - r, max(zs) + r))
    return sorted(faixas)


def _na_face(p, q, t: float, b: float, h: float) -> bool:
    x, y = (p[k] + t * (q[k] - p[k]) for k in (0, 1))
    return abs(abs(x) - b / 2) < 1e-6 or abs(abs(y) - h / 2) < 1e-6


def niveis_livres(niveis, faixas, abaixo, acima) -> tuple[list, int]:
    """([(z, cinta)], quantos ficaram sem lugar): os estribos fora das `faixas`, o mais perto do lugar de cada um e sem encostar no anterior.
    `abaixo(cinta)` e `acima(cinta)`: m, do eixo do estribo às pontas da camada com os grampos."""
    if not faixas:
        return niveis, 0
    saida, topo, sem = [], -math.inf, 0
    for z, cinta in niveis:
        lo, hi = abaixo(cinta) + PASSO, acima(cinta) + PASSO

        def livre(v, lo=lo, hi=hi, topo=topo):
            return v - lo >= topo and all(v - lo >= z1 or v + hi <= z0 for z0, z1 in faixas)
        achado = next((z + v for v in _mais_perto(NO_ESTRIBO) if livre(z + v)), None)
        sem, z = sem + (achado is None), z if achado is None else achado
        saida.append((z, cinta))
        topo = z + hi
    return saida, sem
