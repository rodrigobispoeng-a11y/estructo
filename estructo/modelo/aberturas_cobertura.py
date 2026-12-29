"""Aberturas na cobertura do edifício metálico (AS.9d, D-3904): o corte das terças, as travessas e os barrotes em volta do vão. Sem Qt.

A abertura é uma macro à parte, com dois cantos marcados em planta. O vão fica numa água só e acompanha a inclinação dela. A macro das terças lê o vão e corta nele
as terças que o atravessam; aqui saem as peças em volta: as travessas, ao longo das terças, na borda de baixo e na de cima, e os barrotes, ao lado do vão, da terça
de baixo à de cima. A travessa tem a função Terça e recebe a telha, a sobrecarga e o vento como as outras.

As medidas são em (t, s), em metros e em planta: t ao longo das terças, s para o alto da água, a partir do primeiro ponto do primeiro pórtico. O comprimento do vão e as
distâncias entre as terças são os da inclinação.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import bordas_dos_vaos as bv
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido, _Barras, _escalar, _soma

NO_APOIO = 0.15              # m: o lado do vão a menos disto do pórtico usa a viga dele, sem barrote
JUNTO = 0.10                 # m: a terça a menos disto da borda do vão faz o papel da travessa
MENOR = 0.30                 # m: largura e comprimento mínimos do vão
NA_LINHA = 0.02              # m
ENTRE_VAOS = 0.10            # m: folga mínima entre dois vãos entre as mesmas terças
PERTO_DO_NO = 0.35           # m: a terça a até isto do nó do contraventamento faz de escora dele, como em `verificacao_edificio.NA_BORDA`


@dataclass(frozen=True)
class VaoDaCobertura:
    nome: str
    id: str                                   # da macro da abertura
    tercas: str                               # da macro das terças
    o: cj.Ponto3
    n: cj.Ponto3                              # ao longo das terças
    d: cj.Ponto3                              # em planta, para o alto da água
    t0: float
    t1: float
    s0: float
    s1: float
    a0: float                                 # o eixo da peça de cada lado: o do vão ou o do pórtico
    a1: float
    no_portico: tuple[bool, bool]
    abaixo: dict                              # a terça antes da borda s0, ou a que faz o papel dela
    acima: dict
    nas_bordas: tuple[bool, bool]             # se a terça faz o papel da travessa
    dentro: tuple[int, ...]                   # as terças cortadas, na ordem da macro delas
    rampa: float                              # dz/ds, nunca negativa
    v: dict                                   # os parâmetros da abertura
    cortadas: tuple[tuple[int, float], ...] = ()          # de cada terça de `dentro`: (o número dela na macro, s)
    lados: tuple[tuple[str, str], ...] = ()   # AS.9u5: (a chave do lado na macro, "t0", "t1", "s0" ou "s1")

    @property
    def inclinado(self) -> float:
        """m na inclinação por metro em planta."""
        return math.hypot(1.0, self.rampa)

    @property
    def largura(self) -> float:
        return self.t1 - self.t0

    @property
    def comprimento(self) -> float:
        return (self.s1 - self.s0) * self.inclinado

    @property
    def aberta(self) -> bool:
        return bool(self.v["aberta"])

    def ponto(self, t: float, s: float) -> cj.Ponto3:
        """No plano dos eixos das terças."""
        return _soma((self.o[0], self.o[1], self.abaixo["p"][2] + self.rampa * (s - self.abaixo["s"])), (t, self.n), (s, self.d))

    def local(self, p) -> tuple[float, float, float]:
        """(t, s, distância ao plano dos eixos, para cima)."""
        w = [a - b for a, b in zip(p, self.o)]
        t, s = _escalar(w, self.n), _escalar(w, self.d)
        return t, s, (p[2] - self.ponto(t, s)[2]) / self.inclinado

    def passa(self, p, q, folga: float = 0.05) -> bool:
        """Se a reta de p a q passa pelo vão, em planta."""
        from estructo.modelo.aberturas_metalicas import passa
        return passa(self.local(p)[:2], self.local(q)[:2], (self.t0 + folga, self.t1 - folga), (self.s0 + folga, self.s1 - folga))


def vaos_da_macro(aberturas, tercas, v: dict, g, filas: list[dict]) -> list[VaoDaCobertura]:
    """Os vãos que caem nas terças da macro `tercas`; `g` e `filas`: os pórticos e as terças inteiras dela."""
    saida: list[VaoDaCobertura] = []
    x, y = tercas.eixos or cj.EIXOS
    lado = 1.0 if x[0] * y[1] - x[1] * y[0] > 0.0 else -1.0                  # no plano, sem o alto da água, a macro espelhada conta do mesmo lado de antes
    for c in aberturas:
        saida += _vaos(c, tercas, v, g, filas, (-lado * g.n[1] + 0.0, lado * g.n[0] + 0.0, 0.0))
    for k, x in enumerate(saida):
        for y in saida[:k]:
            if x.d == y.d and min(x.acima["s"], y.acima["s"]) - max(x.abaixo["s"], y.abaixo["s"]) > NA_LINHA and min(x.t1, y.t1) - max(x.t0, y.t0) > -ENTRE_VAOS:
                raise ConjuntoInvalido(f"{x.nome} e {y.nome} ficam entre as mesmas terças a menos de {100 * ENTRE_VAOS:.0f} cm um do outro: afaste-os ou faça um vão só")
    _conferir_pontas(saida, g, v)
    return saida


def _vaos(c, tercas, da_macro: dict, g, filas, d) -> list[VaoDaCobertura]:
    if len(c.pontos) != 4:
        raise ConjuntoInvalido("faltam pontos")
    v = {**cj.padroes(cj.ABRIR), **c.parametros}
    o, n = g.linhas[0][0], g.n

    def local(p):
        w = [a - b for a, b in zip(p, o)]
        return _escalar(w, n), _escalar(w, d)
    (ta, sa), (tb, sb) = local(c.pontos[0]), local(c.pontos[2])
    marcada, marcado = abs(tb - ta), abs(sb - sa)
    ss = [local(f["p"])[1] for f in filas]
    ordem = sorted(range(len(filas)), key=lambda i: ss[i])
    centro = (sa + sb) / 2
    par = next(((i, j) for i, j in zip(ordem, ordem[1:]) if ss[i] - NA_LINHA <= centro <= ss[j] + NA_LINHA and ss[j] - ss[i] > NA_LINHA), None)
    if par is None:
        return []
    zs = [f["p"][2] for f in filas]
    rampa = (zs[par[1]] - zs[par[0]]) / (ss[par[1]] - ss[par[0]])
    if rampa < -1e-6:                                        # s cresce para o alto da água
        return _vaos(c, tercas, da_macro, g, filas, tuple(-x + 0.0 for x in d))
    centro += v["subir"] / math.hypot(1.0, rampa)
    comprimento = (v["comprimento"] or marcado * math.hypot(1.0, rampa)) / math.hypot(1.0, rampa)
    largura = v["largura"] or marcada
    if min(largura, comprimento * math.hypot(1.0, rampa)) < MENOR - 1e-6:
        raise ConjuntoInvalido(f"{c.nome}: o vão tem pelo menos 30 cm de cada lado")
    s0, s1 = centro - comprimento / 2, centro + comprimento / 2
    junto = JUNTO / math.hypot(1.0, rampa)
    abaixo = max((i for i in ordem if ss[i] <= s0 + junto), key=lambda i: ss[i], default=None)
    acima = min((i for i in ordem if ss[i] >= s1 - junto), key=lambda i: ss[i], default=None)
    ponta0, ponta1 = g.posicoes[0] - da_macro["balanco"], g.posicoes[-1] + da_macro["balanco"]
    saida = []
    meios = [(ta + tb) / 2 + v["andar"] + r * v["afastamento"] for r in range(v["quantidade"])]
    if all(m + largura / 2 <= ponta0 or m - largura / 2 >= ponta1 for m in meios):          # é de outra macro, na mesma linha desta (D-4244)
        return []
    for r, meio in enumerate(meios):
        nome = f"{c.nome}.{r + 1}" if v["quantidade"] > 1 else c.nome
        t0, t1 = meio - largura / 2, meio + largura / 2
        if t1 <= ponta0 or t0 >= ponta1:
            raise ConjuntoInvalido(f"{nome} fica fora da cobertura")
        if abaixo is None or acima is None or t0 < ponta0 - 1e-6 or t1 > ponta1 + 1e-6:
            raise ConjuntoInvalido(f"{nome} passa da borda da cobertura; o vão fica entre duas terças e antes das pontas delas")
        entre = [i for i in ordem if ss[abaixo] - 1e-6 <= ss[i] <= ss[acima] + 1e-6]
        reta = (zs[acima] - zs[abaixo]) / (ss[acima] - ss[abaixo])
        if any(abs(zs[i] - zs[abaixo] - reta * (ss[i] - ss[abaixo])) > NA_LINHA for i in entre) or abs(reta - rampa) > 0.01:
            raise ConjuntoInvalido(f"{nome} passa de uma água para outra; o vão fica numa água só, sem passar da terça mais perto da cumeeira ou da calha")
        a0 = min((p for p in g.posicoes if abs(p - t0) <= NO_APOIO), key=lambda p, t=t0: abs(p - t), default=None)
        a1 = min((p for p in g.posicoes if abs(p - t1) <= NO_APOIO), key=lambda p, t=t1: abs(p - t), default=None)
        if any(t0 + NO_APOIO < p < t1 - NO_APOIO for p in g.posicoes):
            raise ConjuntoInvalido(f"o pórtico passa pelo meio de {nome}: mude o vão de lugar ou diminua a largura")
        saida.append(VaoDaCobertura(nome, c.id, tercas.id, o, n, d, t0, t1, s0, s1, t0 if a0 is None else a0, t1 if a1 is None else a1, (a0 is not None, a1 is not None),
                                    {**filas[abaixo], "s": ss[abaixo], "k": abaixo, "vizinha": ss[entre[1]]}, {**filas[acima], "s": ss[acima], "k": acima, "vizinha": ss[entre[-2]]},
                                    (abs(ss[abaixo] - s0) <= junto, abs(ss[acima] - s1) <= junto),
                                    tuple(i for i in entre if s0 + junto < ss[i] < s1 - junto), rampa, v,
                                    tuple((i + 1, ss[i]) for i in entre if s0 + junto < ss[i] < s1 - junto), tuple(bv.onde_cai(c.pontos, n, d).items())))
    return saida


def das_tercas(aberturas, tercas, barras, pilares=(), conjuntos=()) -> list[VaoDaCobertura]:
    """Os vãos que caem na macro de terças dada."""
    v = cj.conferir(cj.TERCAS, tercas.parametros)
    minhas = set(tercas.barras.values())
    g = cj.porticos([b for b in barras if b.id not in minhas], tercas.base, pilares, tercas.eixos, conjuntos)
    return vaos_da_macro(aberturas, tercas, v, g, cj._filas_das_tercas(v, g)[0])  # noqa: SLF001


def do_edificio(edificio, falhas: dict | None = None) -> list[VaoDaCobertura]:
    """Os vãos da cobertura no edifício de agora. A macro que não se resolve fica de fora; em `falhas`, o motivo pelo id dela."""
    aberturas = [c for c in edificio.conjuntos_metalicos if c.tipo == cj.ABRIR]
    if not aberturas:
        return []
    saida, pilares = [], cj.entorno(edificio)["pilares"]
    for t in edificio.conjuntos_metalicos:
        if t.tipo == cj.TERCAS:
            for c in aberturas:
                try:
                    saida += das_tercas([c], t, edificio.barras_metalicas, pilares, edificio.conjuntos_metalicos)
                except ConjuntoInvalido as erro:
                    if falhas is not None:
                        falhas[c.id] = str(erro)
    return saida


def sem_lugar(edificio) -> list[str]:
    """As aberturas que já não cabem onde foram lançadas, porque mudou a estrutura em volta."""
    falhas: dict[str, str] = {}
    achados = {x.id for x in do_edificio(edificio, falhas)}
    return [f"{c.nome} não vale mais: {falhas.get(c.id, 'não há terças de macro embaixo dela')}. O vão não é recortado na telha nem conta no vento, e as terças podem ter ficado cortadas. Mude ou apague a abertura." + bv.fora_da_conta(c.parametros, [c.nome])
            for c in edificio.conjuntos_metalicos if c.tipo == cj.ABRIR and c.id not in achados]


def cortar(vaos, k: int, p: float, q: float) -> list[tuple[float, float, bool, bool]]:
    """Os pedaços [de, até] da terça `k`, de p a q, e se cada ponta foi cortada num vão."""
    pedacos = [(p, q, False, False)]
    for v in sorted((v for v in vaos if k in v.dentro and v.a0 < q - NA_LINHA and v.a1 > p + NA_LINHA), key=lambda v: v.a0):
        de, ate, cortada, no_fim = pedacos.pop()
        pedacos += [x for x in ((de, v.a0, cortada, True), (v.a1, ate, True, no_fim)) if x[1] - x[0] > bm.COMPRIMENTO_MINIMO]
        if not pedacos or pedacos[-1][1] != ate:
            break
    return pedacos


def cargas_nas_tercas(edificio, falhas: list | None = None) -> list:
    """O que a mais chega à terça que faz o papel da travessa, só ao longo do vão. Ela leva até o meio dele, e da macro já recebe até o meio do caminho da terça vizinha, que ali
    está cortada. No vão baixo, que não passa dessa metade, a telha que falta desconta da permanente e a variável fica como estava. São `cargas_steel_deck.CargaDeApoio`: seguem para a análise com as dos pisos e não ficam gravadas na barra.
    Com elas, a parede e o guarda-corpo das bordas, em qualquer peça em volta (AS.9u5); em `falhas`, (id da macro, a borda sem peça embaixo)."""
    from estructo.modelo.cargas_steel_deck import CargaDeApoio
    from estructo.modelo.fechamentos import Apoio
    saida, por_id = [], {b.id: b for b in edificio.barras_metalicas}
    macros = {c.id: c for c in edificio.conjuntos_metalicos}
    vaos = do_edificio(edificio)
    if falhas is not None:
        falhas += [(c.id, f"{c.nome} não vale mais.{bv.fora_da_conta(c.parametros, [c.nome])}") for c in edificio.conjuntos_metalicos
                   if c.tipo == cj.ABRIR and bv.tem(c.parametros) and all(x.id != c.id for x in vaos)]
    for x in vaos:
        das_bordas, sem_peca = bv.na_cobertura(edificio, x)
        saida += das_bordas
        if falhas is not None:
            falhas += [(x.id, texto) for texto in sem_peca]
        v = {**cj.padroes(cj.TERCAS), **macros[x.tercas].parametros}
        meio = (x.s0 + x.s1) / 2
        for terca, na_borda, borda in ((x.abaixo, x.nas_bordas[0], x.s0), (x.acima, x.nas_bordas[1], x.s1)):
            if not na_borda:
                continue
            leva, ja = abs(meio - terca["s"]), abs(terca["vizinha"] - terca["s"]) / 2
            permanente = x.v["peso"] * x.comprimento / 2 + v["permanente"] * (max(0.0, leva - abs(meio - borda)) - ja) * x.inclinado
            variavel = v["variavel"] * max(0.0, leva - ja)
            for b in (por_id[i] for i in macros[x.tercas].barras.values() if i in por_id):
                (ta, sa, ha), (tb, sb, _h) = x.local(b.inicio), x.local(b.fim)
                de, ate = max(min(ta, tb), x.t0), min(max(ta, tb), x.t1)
                if b.funcao == "Terça" and max(abs(sa - terca["s"]), abs(sb - terca["s"]), abs(ha)) <= NA_LINHA and ate - de > NA_LINHA:
                    apoio = Apoio(terca["s"], de, ate, "Barra", b.id, b.nome, "", 1, abs(de - ta), 1.0 if tb > ta else -1.0)
                    saida.append(CargaDeApoio(x.nome, apoio, *apoio.no_eixo(de, ate), permanente, variavel, "metade do vão da cobertura"))
    return saida


def _conferir_pontas(vaos, g, da_macro: dict) -> None:
    """Cada pedaço da linha cortada precisa de dois apoios, entre pórticos e barrotes: o de um só, junto do balanço, gira solto."""
    p, q = g.posicoes[0] - da_macro["balanco"], g.posicoes[-1] + da_macro["balanco"]
    for k in {i for x in vaos for i in x.dentro}:
        for de, ate, *cortadas in cortar(vaos, k, p, q):
            pontas = [t for t, cortada in zip((de, ate), cortadas) if cortada and all(abs(t - a) > NA_LINHA for a in g.posicoes)]
            if len(pontas) + sum(de - NA_LINHA <= a <= ate + NA_LINHA for a in g.posicoes) < 2:
                nome = next(x.nome for x in vaos if k in x.dentro and min(abs(x.a0 - ate), abs(x.a1 - de)) < NA_LINHA)
                raise ConjuntoInvalido(f"{nome} deixa a ponta em balanço das terças com um apoio só: afaste o vão mais de {100 * NO_APOIO:.0f} cm do pórtico da ponta, para dentro")


def _na_altura_da_telha(terca, perfil: str, outro: str) -> dict:
    """A posição que põe a mesa de cima do perfil `outro` no plano da mesa de cima da terça, para a telha assentar nos dois."""
    from estructo.modelo.perfis_metalicos import catalogo
    sobra = (catalogo()[perfil].h - catalogo()[outro].h) / 1000
    onde = terca.pos_altura if terca is not None else bm.MEIO
    desce = {bm.MEIO: sobra / 2, bm.ACIMA: sobra, bm.ABAIXO: 0.0}[onde] + (terca.desloc_altura if terca is not None else 0.0)
    return {"pos_altura": onde, "desloc_altura": round(desce, 6) + 0.0}


def abertura(c, v: dict, barras, macros, pilares=(), conjuntos=()) -> _Barras:
    """As travessas e os barrotes. Cada travessa leva a telha até o meio do caminho da terça vizinha e metade do que fecha o vão; as terças vizinhas ficam com a carga que
    tinham, a favor da segurança."""
    saida, achou = _Barras(), False
    exemplo = {m.id: next((b for b in barras if b.funcao == "Terça" and b.id in dela), None) for m in macros for dela in (set(m.barras.values()),)}
    for macro in macros:
        vaos = das_tercas([c], macro, barras, pilares, conjuntos)
        da_terca = cj.conferir(cj.TERCAS, macro.parametros)
        for r, x in enumerate(vaos, 1):
            if bv.tem(x.v):
                bv.da_cobertura(x)                           # recusa a parede sem altura
            achou, prefixo = True, f"{r}|" if v["quantidade"] > 1 else ""
            normal = cj._normal_da_agua((x.ponto(0.0, 0.0), x.ponto(0.0, 1.0)), x.n)  # noqa: SLF001
            iguais = v["pecas"] == cj.IGUAIS
            travessa, barrote = (da_terca["perfil"],) * 2 if iguais else (v["perfil"], v["perfil_barrote"])
            lugar = {p: _na_altura_da_telha(exemplo.get(macro.id), da_terca["perfil"], p) for p in (travessa, barrote)}
            for nome, s, vizinha, na_borda in (("T1", x.s0, x.abaixo, x.nas_bordas[0]), ("T2", x.s1, x.acima, x.nas_bordas[1])):
                if na_borda:
                    continue
                telha = abs(s - vizinha["s"]) / 2
                pontas = [x.ponto(t, s) for t in ((x.a1, x.a0) if x.abaixo["virada"] else (x.a0, x.a1))]
                saida.por(prefixo + nome, *pontas, travessa, "Terça", (True, True), normal, **lugar[travessa],
                          carga_permanente=round(da_terca["permanente"] * telha * x.inclinado + v["peso"] * x.comprimento / 2, 6),
                          carga_variavel=round(da_terca["variavel"] * (telha + (x.s1 - x.s0) / 2), 6))
            for nome, t, no_portico in (("B1", x.a0, x.no_portico[0]), ("B2", x.a1, x.no_portico[1])):
                if not no_portico:
                    saida.por(prefixo + nome, x.ponto(t, x.abaixo["s"]), x.ponto(t, x.acima["s"]), barrote, bm.BARROTE, (True, True), normal, **lugar[barrote])
    if not achou:
        raise ConjuntoInvalido("marque o vão em planta sobre as terças de uma macro")
    if not saida:
        raise ConjuntoInvalido("o vão já está fechado pelas terças e pelos pórticos em volta, sem peça a pôr: deixe um dos lados a mais de 15 cm deles")
    return saida


def cantos(x: VaoDaCobertura) -> list[cj.Ponto3]:
    """Os quatro, na ordem em que foram marcados."""
    onde = dict(x.lados)
    fixo = {q[0]: getattr(x, q) for q in (onde["borda_baixo"], onde["borda_esquerda"])}
    outro = {q[0]: getattr(x, q) for q in (onde["borda_cima"], onde["borda_direita"])}
    baixo, esquerda = onde["borda_baixo"][0], onde["borda_esquerda"][0]
    return [x.ponto(q["t"], q["s"]) for q in ({baixo: fixo[baixo], esquerda: fixo[esquerda]}, {baixo: fixo[baixo], esquerda: outro[esquerda]},
                                              {baixo: outro[baixo], esquerda: outro[esquerda]}, {baixo: outro[baixo], esquerda: fixo[esquerda]})]


def escoras_cortadas(edificio, vaos) -> list[str]:
    """D-4049: as linhas de terça que o vão corta e que ligavam dois nós do contraventamento da cobertura, no trecho entre pórticos em que ele está. Sem elas falta a escora do painel.
    A que tem outra barra de lado a lado, junto do nó, não entra."""
    nomes = {c.id: c.nome for c in edificio.conjuntos_metalicos}
    diagonais = [b for b in edificio.barras_metalicas if b.funcao == "Contraventamento"]
    outras = [b for b in edificio.barras_metalicas if b.funcao not in (*bm.NAO_CRUZAM, bm.BARROTE)]
    saida = []
    for x in vaos:
        def no_plano(barras, x=x) -> list:
            """[(barra, as pontas em (t, s))] das que vão de um lado ao outro do vão, junto do plano da água."""
            todas = [(b, sorted(x.local(p) for p in (b.inicio, b.fim))) for b in barras]
            return [(b, [p[:2] for p in q]) for b, q in todas if all(abs(p[2]) <= PERTO_DO_NO for p in q) and q[0][0] <= x.a0 + NA_LINHA and q[1][0] >= x.a1 - NA_LINHA]
        do_x, inteiras, perto = no_plano(diagonais), no_plano(outras), PERTO_DO_NO / x.inclinado
        for k, s in x.cortadas:
            minhas = [(b.nome, q) for b, q in do_x if any(abs(p[1] - s) <= perto for p in q)]
            if not minhas:
                continue
            de, ate = min(q[0][0] for _n, q in minhas), max(q[1][0] for _n, q in minhas)              # de pórtico a pórtico
            if not any(q[0][0] <= de + PERTO_DO_NO and q[1][0] >= ate - PERTO_DO_NO and all(abs(p[1] - s) <= 2 * perto for p in q)
                       and any(abs(p[1] - w[1]) <= perto for p in q for _n, pontas in minhas for w in pontas if abs(w[1] - s) <= perto)
                       and not (b.funcao == "Terça" and all(abs(p[1] - s) <= NA_LINHA for p in q)) for b, q in inteiras):
                saida.append(f"{x.nome} corta a terça {nomes[x.tercas]}-{k}, que fazia de escora do contraventamento ({_e(list(dict.fromkeys(n for n, _q in minhas)))}): o painel fica sem "
                             "a barra que liga os dois pórticos ali, e a força passa às terças vizinhas e às vigas. Mude a abertura de lugar, ou os painéis ou os vãos do contraventamento.")
    return saida


def _e(nomes: list[str]) -> str:
    return " e ".join(filter(None, (", ".join(nomes[:-1]), nomes[-1])))


def ao_lancar(edificio, conjunto) -> list[str]:
    """D-4049: as escoras do contraventamento que esta abertura vai cortar, antes de ela ser lançada ou mudada."""
    depois = copy.copy(edificio)
    depois.conjuntos_metalicos = [*(c for c in edificio.conjuntos_metalicos if c.id != conjunto.id), conjunto]
    do_x = {i for c in edificio.conjuntos_metalicos if c.tipo == cj.COBERTURA for i in c.barras.values()}          # as escoras da macro saem do vão
    depois.barras_metalicas = [b for b in edificio.barras_metalicas if b.id not in do_x or b.funcao == "Contraventamento"]
    return escoras_cortadas(depois, [x for x in do_edificio(depois) if x.id == conjunto.id])


def avisos(edificio, vaos=None) -> list[str]:
    """A abertura que não vale mais e o que cruza o vão e não é cortado por ele: o contraventamento da cobertura."""
    saida, vaos = sem_lugar(edificio), do_edificio(edificio) if vaos is None else vaos
    for x in vaos:
        nomes = [b.nome for b in edificio.barras_metalicas if b.funcao not in ("Terça", bm.BARROTE, bm.CORRENTE)
                 and all(abs(x.local(p)[2]) <= 0.30 for p in (b.inicio, b.fim)) and x.passa(b.inicio, b.fim)]
        if nomes:
            saida.append(f"{x.nome}: {', '.join(nomes[:8])} {'passam' if len(nomes) > 1 else 'passa'} pelo vão da cobertura. Mude a abertura ou o contraventamento.")
    return saida + escoras_cortadas(edificio, vaos) + bv.em_dobro(edificio, [c for c in edificio.conjuntos_metalicos if c.tipo == cj.ABRIR])
