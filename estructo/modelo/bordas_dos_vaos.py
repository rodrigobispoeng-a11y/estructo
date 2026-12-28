"""A parede e o guarda-corpo na borda dos vãos do piso e da cobertura (AS.9u5, D-4043): o que há em cada lado e a carga que chega às peças em volta. Sem Qt.

Cada lado do vão diz, na macro da abertura, se tem parede ou guarda-corpo. A parede pesa pelo tipo e pela altura; no piso, a altura pode ser a do pé-direito, lida do edifício.
As cargas são `cargas_steel_deck.CargaDeApoio`: saem do modelo de agora, seguem com as da laje para a análise e não ficam gravadas nas barras.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.cargas.alvenarias import ALVENARIAS
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj

PE_DIREITO_MINIMO = 1.0                      # m: o nível seguinte a menos disto é um desnível do mesmo piso
LARGURA_NA_LAJE = 0.30                       # m de viga em que chega a borda ao longo das chapas, sem requadro
JUNTO = 0.10                                 # m: a borda sem requadro a menos disto de uma viga apoia-se nela
ABAIXO_DAS_TERCAS = 0.60                     # m: do eixo das terças ao da viga do pórtico
NA_LINHA = 0.05                              # m


@dataclass(frozen=True)
class Borda:
    """O que há num lado do vão, por metro dele."""
    lado: str                                # a chave do parâmetro
    onde: str                                # "s0", "s1", "t0" ou "t1"
    que: str                                 # cj.PAREDE ou cj.GUARDA_CORPO_NA_BORDA
    permanente: float                        # kN/m
    variavel: float
    altura: float = 0.0                      # m, da parede ou do corrimão
    horizontal: float = 0.0                  # kN/m no corrimão


@dataclass(frozen=True)
class DeLado:
    """AS.9u6 (D-4044): a força horizontal numa peça da borda, por metro dela, a do guarda-corpo ou a do vento na parede."""
    macro: str                               # o id da abertura
    vao: str
    que: str                                 # cj.PAREDE ou cj.GUARDA_CORPO_NA_BORDA
    apoio: object                            # `fechamentos.Apoio`
    de: tuple[float, float, float]           # as pontas da linha em que a força age, no eixo da peça em planta e na altura dela
    ate: tuple[float, float, float]
    fora: tuple[float, float, float]         # horizontal, unitário, através da peça
    fator: float                             # da força por metro de borda à por metro da linha
    borda: Borda
    lado: float                              # m, o comprimento da borda
    topo: float                              # m, a cota mais alta dela
    face: float                              # m: a cota da mesa de cima da peça em que o piso assenta; nan na cobertura


def tem(v: dict) -> bool:
    return any(v.get(k, cj.NADA_NA_BORDA) != cj.NADA_NA_BORDA for k in cj.BORDAS)


def onde_cai(pontos, eixo_t, eixo_s) -> dict[str, str]:
    """{chave do lado: "s0", "s1", "t0" ou "t1"} pelos cantos marcados; `eixo_t` e `eixo_s`: as direções do vão, em planta."""
    a, b, _c, d = pontos
    para_cima, para_direita = ([q - p for p, q in zip(a, x)] for x in (d, b))
    saida = {}
    for chave, fora in (("borda_baixo", [-x for x in para_cima]), ("borda_cima", para_cima), ("borda_esquerda", [-x for x in para_direita]), ("borda_direita", para_direita)):
        t, s = (sum(p * q for p, q in zip(fora[:2], e[:2])) for e in (eixo_t, eixo_s))
        saida[chave] = ("t" if abs(t) > abs(s) else "s") + ("1" if (t if abs(t) > abs(s) else s) > 0 else "0")
    return saida


def altura_ate_o_piso_de_cima(edificio, cota: float) -> float | None:
    acima = [i.cota for i in edificio.instancias() if i.cota > cota + PE_DIREITO_MINIMO]
    return min(acima) - cota if acima else None


def das_bordas(v: dict, onde: dict[str, str], nome: str, ate_o_de_cima=None) -> list[Borda]:
    """As bordas com alguma coisa em cima; `ConjuntoInvalido` se falta a altura da parede. `ate_o_de_cima`: dá a altura que o zero quer dizer, só no piso."""
    saida, altura = [], 0.0
    if any(v[k] == cj.PAREDE for k in cj.BORDAS):
        altura = v["parede_altura"] or (ate_o_de_cima() if ate_o_de_cima else None)
        if not altura:
            raise cj.ConjuntoInvalido(f"{nome}: {'não há piso acima para dar a altura da parede da borda' if ate_o_de_cima else 'falta a altura da parede da borda'}; digite a altura")
    for k in cj.BORDAS:
        if v[k] == cj.PAREDE:
            peso = v["parede_peso"] if v["parede"] == cj.OUTRA_PAREDE else next(a.peso for a in ALVENARIAS if a.descricao == v["parede"])
            saida.append(Borda(k, onde[k], v[k], peso * altura, 0.0, altura))
        elif v[k] == cj.GUARDA_CORPO_NA_BORDA:
            saida.append(Borda(k, onde[k], v[k], v["guarda_peso"], v["guarda_uso"], v["guarda_altura"], 0.0 if v.get("piso_segura") else v["guarda_horizontal"]))
    return saida


def descricao(b: Borda, v: dict) -> tuple[str, str]:
    """(o que é, quanto pesa, na unidade da tela)."""
    from estructo.unidades import formatar_grandeza
    from estructo.unidades import formatar_numero as num

    def por_metro(q: float) -> str:
        return formatar_grandeza(q, "forca_por_comprimento", 2, com_unidade=True)
    if b.que == cj.PAREDE:
        tipo = f"{v['parede'][0].lower()}{v['parede'][1:]}"
        tipo = "parede" if v["parede"] == cj.OUTRA_PAREDE else tipo if tipo.startswith(("parapeito", "caixilho")) else f"parede de {tipo}"
        return f"{tipo} com {num(b.altura, 2)} m de altura", por_metro(b.permanente)
    de_lado = f", {por_metro(b.horizontal)} na horizontal a {num(b.altura, 2)} m" if b.horizontal else ""
    return "guarda-corpo", f"{por_metro(b.permanente)} de peso, {por_metro(b.variavel)} de uso{de_lado}" if de_lado else f"{por_metro(b.permanente)} de peso e {por_metro(b.variavel)} de uso"


def texto(bordas: list[Borda], v: dict) -> str:
    """Para o painel da macro."""
    nomes = {"borda_baixo": "embaixo", "borda_cima": "em cima", "borda_esquerda": "à esquerda", "borda_direita": "à direita"}
    saida = []
    for que in (cj.PAREDE, cj.GUARDA_CORPO_NA_BORDA):
        if delas := [b for b in bordas if b.que == que]:
            tipo, peso = descricao(delas[0], v)
            saida.append(f"{tipo} {'em volta' if len(delas) == 4 else ', '.join(nomes[x.lado] for x in delas)} ({peso})")
    todas = "; ".join(saida)
    return f"{todas[0].upper()}{todas[1:]}."


def nota(x, bordas: list[Borda], cargas) -> str:
    """Para a folha: o que há na borda do vão `x` e em que peças. `cargas`: as que as bordas põem nelas."""
    saida = []
    for b in {b.que: b for b in bordas}.values():
        tipo, peso = descricao(b, x.v)
        pecas = ", ".join(dict.fromkeys(c.apoio.nome for c in cargas if c.de_que == _de_que(b)))
        saida.append(f"{tipo} sobre {pecas} ({peso})" if pecas else f"{tipo} sem peça que a receba")
    return f"{x.nome}: calculado com {'; '.join(saida)}." if saida else ""


def notas_do_piso(edificio, face) -> list[str]:
    return [nota(x, _ou_nada(do_piso, edificio, face, x), no_piso(edificio, face, x)[0]) for x in face.domos if _ou_nada(do_piso, edificio, face, x)]


def notas_da_cobertura(edificio, vaos) -> list[str]:
    return [nota(x, _ou_nada(da_cobertura, x), na_cobertura(edificio, x)[0]) for x in vaos if _ou_nada(da_cobertura, x)]


def _ou_nada(ler, *args) -> list[Borda]:
    try:
        return ler(*args)
    except cj.ConjuntoInvalido:                              # sem altura: o aviso sai com as cargas
        return []


def tracos(cantos, v: dict, fora: float = 0.12) -> list[tuple]:
    """Na tela, uma linha ao lado de cada borda com parede ou guarda-corpo. `cantos`: os quatro, na ordem em que foram marcados."""
    a, b, c, d = ([float(q) for q in p] for p in cantos)
    saida = []
    for chave, p, q, oposto in (("borda_baixo", a, b, d), ("borda_cima", d, c, a), ("borda_esquerda", a, d, b), ("borda_direita", b, c, a)):
        if v.get(chave, cj.NADA_NA_BORDA) != cj.NADA_NA_BORDA:
            w = [x - y for x, y in zip(p, oposto)]
            n = math.sqrt(sum(x * x for x in w)) or 1.0
            saida.append(tuple(tuple(x + fora * k / n for x, k in zip(r, w)) for r in (p, q)))
    return saida


def _de_que(b: Borda) -> str:
    return "parede na borda do vão" if b.que == cj.PAREDE else "guarda-corpo na borda do vão"


def _carga(nome: str, apoio, de: float, ate: float, b: Borda, fator: float = 1.0):
    from estructo.modelo.cargas_steel_deck import CargaDeApoio
    return CargaDeApoio(nome, apoio, *apoio.no_eixo(de, ate), b.permanente * fator, b.variavel * fator, _de_que(b))


# --- no piso --------------------------------------------------------------------------------------------------------
def no_piso(edificio, face, x) -> tuple[list, list[str]]:
    """(as cargas das bordas do vão `x` da face, o que não chegou a apoio nenhum)."""
    if not tem(x.v):
        return [], []
    try:
        bordas = do_piso(edificio, face, x)
    except cj.ConjuntoInvalido as erro:
        return [], [f"{erro}. A carga dela não entra na análise"]
    cargas, faltam = [], []
    for b in bordas:
        novas = _na_peca(face, x, b) if x.abre else _na_laje(face, x, b)
        cargas += novas
        if not novas:
            faltam.append(f"{x.nome}: a {'parede' if b.que == cj.PAREDE else 'carga do guarda-corpo'} da borda não achou a peça que a recebe e não entra na análise")
    return cargas, list(dict.fromkeys(faltam))


def do_piso(edificio, face, x) -> list[Borda]:
    return das_bordas(x.v, dict(x.lados), x.nome, lambda: altura_ate_o_piso_de_cima(edificio, face.no_espaco(0.0, 0.0, -face.afastamento)[2]))


def _na_peca(face, x, b: Borda) -> list:
    """Na barra do requadro ou na viga que faz o papel dela."""
    q = getattr(x, b.onde)
    if b.onde[0] == "s":
        apoios, de, ate = (*face.donos, *face.travessas), x.t0, x.t1
    else:
        apoios, de, ate = (*face.paralelas, *face.barrotes), x.s0, x.s1
    na_linha = [a for a in apoios if abs(a.s - q) <= NA_LINHA and a.t0 <= de + NA_LINHA and a.t1 >= ate - NA_LINHA]
    dono = min(na_linha, key=lambda a: (a.tipo != "Viga", abs(a.s - q)), default=None)
    return [_carga(x.nome, dono, de, ate, b)] if dono is not None else []


def _na_laje(face, x, b: Borda) -> list:
    """Sem requadro, a laje leva a borda às vigas que as chapas atravessam, como vãos simplesmente apoiados. A resultante e o momento são exatos."""
    from estructo.modelo.cargas_steel_deck import _um_por_linha
    if b.onde[0] == "s":
        s = getattr(x, b.onde)
        faixa, trecho = (x.t0, x.t1), (s, s)
    else:
        t, fim = getattr(x, b.onde), float(face.regiao.bounds[2])
        junto = min((a for a in face.paralelas if abs(a.s - t) <= JUNTO and a.t0 <= x.s0 + NA_LINHA and a.t1 >= x.s1 - NA_LINHA), key=lambda a: abs(a.s - t), default=None)
        if junto is not None:
            return [_carga(x.nome, junto, x.s0, x.s1, b)]
        faixa = (max(0.0, t - LARGURA_NA_LAJE), t) if b.onde == "t0" else (t, min(fim, t + LARGURA_NA_LAJE))
        if faixa[1] - faixa[0] < NA_LINHA:                   # o vão encosta na borda da área
            faixa = (t, t + LARGURA_NA_LAJE) if b.onde == "t0" else (t - LARGURA_NA_LAJE, t)
        trecho = (x.s0, x.s1)
    saida = []
    cortes = sorted({*faixa, *(q for a in face.donos for q in (a.t0, a.t1) if faixa[0] + 1e-6 < q < faixa[1] - 1e-6)})
    for de, ate in zip(cortes, cortes[1:]):
        apoios = _um_por_linha(a for a in face.donos if a.t0 - NA_LINHA <= (de + ate) / 2 <= a.t1 + NA_LINHA)
        if not apoios:
            return []
        # por metro da borda de través; a borda ao longo das chapas chega concentrada, espalhada na faixa
        fator = 1.0 if b.onde[0] == "s" else (trecho[1] - trecho[0]) / (faixa[1] - faixa[0])
        saida += [_carga(x.nome, a, max(de, a.t0), min(ate, a.t1), b, fator * r * (ate - de) / (min(ate, a.t1) - max(de, a.t0)))
                  for a, r in zip(apoios, partes([a.s for a in apoios], *trecho)) if abs(r) > 1e-9]
    return saida


def partes(apoios: list[float], de: float, ate: float) -> list[float]:
    """A fração de uma carga uniforme de `de` a `ate` (ou num ponto só) em cada apoio, com vãos simplesmente apoiados; no balanço, o apoio vizinho alivia."""
    if len(apoios) == 1:
        return [1.0]
    r = [0.0] * len(apoios)
    limites = [-math.inf, *apoios[1:-1], math.inf]
    for i, (a, b) in enumerate(zip(apoios, apoios[1:])):
        p, q = max(de, limites[i]), min(ate, limites[i + 1])
        if ate > de:
            if q <= p:
                continue
            peso = (q - p) / (ate - de)
        elif limites[i] <= de < limites[i + 1]:
            p = q = de
            peso = 1.0
        else:
            continue
        no_segundo = ((p + q) / 2 - a) / (b - a)
        r[i] += peso * (1 - no_segundo)
        r[i + 1] += peso * no_segundo
    return r


# --- na cobertura ---------------------------------------------------------------------------------------------------
def da_cobertura(x) -> list[Borda]:
    return das_bordas(x.v, dict(x.lados), x.nome)


def na_cobertura(edificio, x) -> tuple[list, list[str]]:
    """(as cargas das bordas do vão `x`, o que não chegou a peça nenhuma). A borda na inclinação é medida nela, por metro em planta.
    O barrote começa na terça e a travessa no pórtico: o vão que passa uns centímetros deles põe a carga do lado inteiro no trecho que a peça tem."""
    if not tem(x.v):
        return [], []
    try:
        bordas = da_cobertura(x)
    except cj.ConjuntoInvalido as erro:
        return [], [f"{erro}. A carga dela não entra na análise"]
    cargas, faltam = [], []
    for b in bordas:
        pecas, fator, inteiro = _repartida(edificio, x, b.onde)
        cargas += [_carga(x.nome, a, a.t0, a.t1, b, fator) for a in pecas]
        if not inteiro:
            faltam.append(f"{x.nome}: a {'parede' if b.que == cj.PAREDE else 'carga do guarda-corpo'} da borda não tem peça embaixo em todo o comprimento; o que falta não entra na análise")
    return cargas, list(dict.fromkeys(faltam))


def _repartida(edificio, x, onde: str) -> tuple[list, float, bool]:
    """(as peças embaixo do lado, a carga por metro delas sobre a por metro da borda, se elas o cobrem inteiro)."""
    pecas = _pecas(edificio, x, onde)
    if onde[0] == "s":
        lado, de, ate = x.t1 - x.t0, max(x.t0, x.a0), min(x.t1, x.a1)
    else:
        lado, de, ate = x.s1 - x.s0, max(x.s0, x.abaixo["s"]), min(x.s1, x.acima["s"])
    coberto = sum(a.t1 - a.t0 for a in pecas)
    inteiro = coberto >= ate - de - NA_LINHA
    return pecas, lado / (coberto if inteiro else ate - de) * (1.0 if onde[0] == "s" else x.inclinado), inteiro


def _pecas(edificio, x, onde: str) -> list:
    """Os trechos da terça, da travessa, do barrote ou da viga do pórtico que ficam embaixo de um lado do vão."""
    from estructo.modelo.fechamentos import Apoio
    ao_longo = onde[0] == "s"                                # ao longo das terças
    if ao_longo:
        borda = ((x.abaixo["s"], x.nas_bordas[0]), (x.acima["s"], x.nas_bordas[1]))[int(onde[1])]
        linha, funcoes, desce = borda[0] if borda[1] else getattr(x, onde), ("Terça",), NA_LINHA
    else:
        k = int(onde[1])
        linha, (funcoes, desce) = (x.a0, x.a1)[k], (cj.APOIAM, ABAIXO_DAS_TERCAS) if x.no_portico[k] else ((bm.BARROTE,), NA_LINHA)
    lado = (x.t0, x.t1) if ao_longo else (x.s0, x.s1)
    achadas = []
    for b in edificio.barras_metalicas:
        if b.funcao not in funcoes:
            continue
        (ta, sa, ha), (tb, sb, hb) = x.local(b.inicio), x.local(b.fim)
        fixo, corre = ((sa, sb), (ta, tb)) if ao_longo else ((ta, tb), (sa, sb))
        de, ate = max(min(corre), lado[0]), min(max(corre), lado[1])
        if max(abs(q - linha) for q in fixo) <= NA_LINHA and ate - de > 1e-3 and -desce <= min(ha, hb) and max(ha, hb) <= NA_LINHA:
            achadas.append((-(ha + hb) / 2, de, ate, Apoio(linha, de, ate, "Barra", b.id, b.nome, "", 1, abs(de - corre[0]), 1.0 if corre[1] > corre[0] else -1.0)))
    saida: list = []
    for _h, de, ate, a in sorted(achadas, key=lambda q: q[:3]):          # de cima para baixo: o banzo superior antes do inferior
        if all(min(ate, y.t1) - max(de, y.t0) <= 1e-3 for y in saida):
            saida.append(a)
    return saida


# --- de lado (AS.9u6) -------------------------------------------------------------------------------------------------
def _na_horizontal(v) -> tuple[float, float, float]:
    n = math.hypot(v[0], v[1])
    return (float(v[0] / n), float(v[1] / n), 0.0)


def de_lado(edificio) -> list[DeLado]:
    """As forças horizontais nas peças da borda dos vãos: a do corrimão, no piso e na cobertura, e a da parede acima da cobertura, que espera o vento. Sem requadro, a força
    fica na laje."""
    from estructo.modelo import aberturas_cobertura as ac
    from estructo.modelo.cargas_steel_deck import horizontais
    saida, vistos = [], set()
    if not any(tem(c.parametros) for c in edificio.conjuntos_metalicos if c.tipo in (cj.VAZAR, cj.ABRIR)):
        return saida
    for _c, v, faces in horizontais(edificio):
        for face in faces:
            for x in face.domos:
                if x.abre and tem(x.v) and (x.id, x.nome) not in vistos and (novas := _de_lado_no_piso(edificio, face, x, _espessura(v))):
                    saida += novas
                    vistos.add((x.id, x.nome))
    for x in ac.do_edificio(edificio):
        if tem(x.v):
            saida += _de_lado_na_cobertura(edificio, x)
    return saida


def _espessura(v: dict) -> float:
    """m, da mesa da viga ao piso."""
    from estructo.modelo import produtos_fechamento as pr
    return v["laje"] if v["linha"] == pr.DECK else float(v["espessura"].split()[0].replace(",", ".")) / 1000


def _de_lado_no_piso(edificio, face, x, espessura: float) -> list[DeLado]:
    saida = []
    for b in _ou_nada(do_piso, edificio, face, x):
        if b.que != cj.GUARDA_CORPO_NA_BORDA or not b.horizontal:
            continue
        for c in _na_peca(face, x, b):
            ao_longo = b.onde[0] == "s"
            lado = (x.t0, x.t1) if ao_longo else (x.s0, x.s1)
            pontos = [face.no_espaco(*((q, c.apoio.s) if ao_longo else (c.apoio.s, q)), -face.afastamento) for q in lado]
            o, t, s = (face.no_espaco(*q, 0.0) for q in ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)))
            cota = float(pontos[0][2])
            alto = cota + espessura + b.altura
            saida.append(DeLado(x.id, x.nome, b.que, c.apoio, *((float(p[0]), float(p[1]), alto) for p in pontos), _na_horizontal((s if ao_longo else t) - o), 1.0, b, lado[1] - lado[0], alto, cota))
    return saida


def _de_lado_na_cobertura(edificio, x) -> list[DeLado]:
    from estructo.modelo.perfis_metalicos import catalogo
    saida, terca = [], next((c for c in edificio.conjuntos_metalicos if c.id == x.tercas), None)
    meia = catalogo()[cj.conferir(cj.TERCAS, terca.parametros)["perfil"]].h / 2000             # da linha das terças à mesa de cima
    for b in _ou_nada(da_cobertura, x):
        if b.que == cj.GUARDA_CORPO_NA_BORDA and not b.horizontal:
            continue
        ao_longo = b.onde[0] == "s"
        pecas, fator, _inteiro = _repartida(edificio, x, b.onde)
        o, t, s = (x.ponto(*q) for q in ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)))
        fora = _na_horizontal([p - q for p, q in zip(s if ao_longo else t, o)])
        lado = x.t1 - x.t0 if ao_longo else (x.s1 - x.s0) * x.inclinado
        alto = b.altura / 2 if b.que == cj.PAREDE else b.altura                                 # o vento age no meio da parede
        for a in pecas:
            pontos = [x.ponto(*((q, a.s) if ao_longo else (a.s, q))) for q in (a.t0, a.t1)]
            saida.append(DeLado(x.id, x.nome, b.que, a, *((p[0], p[1], p[2] + meia + alto) for p in pontos), fora, fator, b, lado, max(p[2] for p in pontos) + meia + b.altura, math.nan))
    return saida


def fora_da_conta(v: dict, nomes) -> str:
    """O que se perde nos vãos que não valem mais em área nenhuma."""
    return f" A parede ou o guarda-corpo da borda de {', '.join(nomes)} também não entra na análise." if nomes and tem(v) else ""


def em_dobro(edificio, aberturas) -> list[str]:
    """A parede escolhida na macro e, na barra do mesmo vão, uma carga digitada à mão. A travessa da cobertura já nasce com a carga da telha."""
    por_id, saida = {b.id: b for b in edificio.barras_metalicas}, []
    for c in aberturas:
        if not tem(c.parametros):
            continue
        nomes = [b.nome for b in (por_id.get(i) for i in c.barras.values()) if b is not None and (b.carga_permanente or b.carga_variavel) and (c.tipo == cj.VAZAR or b.funcao == bm.BARROTE)]
        if nomes:
            saida.append(f"{c.nome}: {', '.join(nomes)} {'têm' if len(nomes) > 1 else 'tem'} carga digitada além da parede ou do guarda-corpo da borda. Confira se não é a mesma, contada duas vezes.")
    return saida


def avisos(vaos) -> list[str]:
    """`vaos`: (nome, parâmetros, se há peça de aço embaixo das bordas) de cada um."""
    return [f"{nome}: a parede ou o guarda-corpo da borda fica sobre a laje, sem requadro. A carga chega às vigas, mas a laje não foi verificada com ela."
            for nome, v, com_pecas in vaos if tem(v) and not com_pecas]
