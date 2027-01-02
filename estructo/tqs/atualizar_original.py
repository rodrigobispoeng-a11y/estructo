"""PB.4 (T.13, ponte completa e sem perda): a volta do TQS ATUALIZA o edifício original do Estructo. Sem Qt.

Três estados, todos no formato do pacote de ida (`estructo.tqs.ida.pacote`: cm, tf, graus):
- base: o `ida.json` gravado no «Enviar ao TQS» (com o «id» do Estructo de cada planta, pilar, viga e laje);
- TQS: o edifício lido da pasta do TQS (LDF + `volta.json`), passado pelo mesmo `ida.pacote`;
- atual: o edifício original como está agora (o usuário pode ter mexido nele depois do envio).

Regra (fusão de três vias, hipótese D-1119): um campo só muda no original se o TQS o mudou em relação à base E o
original ainda está como na base; se os dois mudaram para valores diferentes, fica o do Estructo e a linha sai como
conflito. O que o TQS não mudou nunca é tocado, e o que só o Estructo tem (armaduras, detalhes, muros, escadas,
anotações) não passa por aqui. Tolerâncias as da conferência da montagem (`conferir_ida`, D-680): 1 mm em
coordenadas e seções; cargas por área com a regra das duas casas do TQS (D-1110: 0,101972 tf/m² enviado volta 0,10 e
não é mudança).

Pareamento TQS → base: plantas e elementos pelo nome (o TQS guarda o número e o título); o que não casa pelo nome
casa pela posição (pilar pelo centro do primeiro lance, viga pelo eixo, laje pelo ponto interno da base dentro do
contorno do TQS), para a viga que foi com outro número (PB.2b: «VA1» vai como V<n> com título). Base → original pelo
«id» da ida.

Tudo o que muda nos elementos sai numa `Diferenca` só (um Ctrl+Z): pilar (seção por lance, ângulo, posição), viga
(b, h, DFS, eixo, carga linear da viga inteira), laje (espessura, rebaixo, carga por área da laje inteira); elementos
novos no TQS são criados; os que o TQS apagou são apagados (em `apagados`, que a tela pode deixar de fora se a
validação recusar).

PB.4b (D-1170): fundações e viga alavanca na volta, pela mesma fusão de três vias. A sapata e o bloco do TQS são
relidos no sistema local do elemento do Estructo (o bloco importado do LDF tem o giro do arranjo do catálogo, não o do
original) e comparados no que o LDF traz: sapata = base, excentricidade do topo, altura, rodapé, colarinho e posição;
bloco = caixa (não no triangular, que volta com o polígono do TQS), altura, DFS, número, diâmetro, embutimento e
comprimento das estacas, espaçamento entre eixos e posição (D-1171). A distância à face não é lida (fica a do
Estructo). Viga alavanca: b, h e DFS.

PB.7 (D-1175): o muro e a cortina voltam pela viga-cortina e pela viga de coroamento do TQS (b, h e DFS), que não
viram vigas novas; «Simula cortina» das vigas pela mesma fusão.

Critérios do edifício (fck, CAA, cobrimentos, modelo, vento, casos novos) só com o `volta.json`
(`com_criterios`) e fora do histórico, como os Dados do edifício.
"""
from __future__ import annotations

import copy
import dataclasses
import math
from dataclasses import dataclass, field
from typing import Any

from estructo.geometria import poligonos as pg
from estructo.geometria import solidos
from estructo.modelo import comandos as cmd
from estructo.modelo.elementos import NATUREZAS_CARGA, CargaAplicada
from estructo.tqs import conferir_ida as ci
from estructo.tqs import ida
from estructo.unidades import KN_POR_TF

TOL_CM = ci.TOL_CM
TOL_CARGA = ci.TOL_CARGA
TOL_CARGA_LDF = 0.005   # tf/m: meia unidade da 2ª casa decimal com que o LDF escreve as cargas (D-1110)
TOL_COLINEAR = 1e-3            # m: vértice a até 1 mm da reta dos vizinhos é nó de cruzamento, não quina
CM = 100.0


@dataclass
class Atualizacao:
    diferenca: cmd.Diferenca
    linhas: list[tuple[str, str]] = field(default_factory=list)
    criterios: list[tuple[str, Any]] = field(default_factory=list)     # (campo, valor) do edifício, fora do histórico
    conflitos: int = 0

    @property
    def vazia(self) -> bool:
        return self.diferenca.vazia and not self.criterios

    def sem_apagar(self) -> cmd.Diferenca:
        d = self.diferenca
        return cmd.Diferenca(d.descricao, d.edificio_id, criados=d.criados, alterados=d.alterados)


# --- comparação de três vias ----------------------------------------------------------------------------------------
def _decide(base, tqs, atual, igual) -> str:
    """«tqs» (aplicar), «conflito» ou «" (nada a fazer)."""
    if igual(base, tqs):
        return ""
    if igual(atual, base):
        return "tqs"
    return "" if igual(atual, tqs) else "conflito"


def _num(a, b) -> bool:
    return abs(float(a or 0.0) - float(b or 0.0)) <= TOL_CM


def _carga_igual(enviado, voltou) -> bool:
    """D-1110: o TQS guarda a carga de laje com duas casas em tf/m²; o valor enviado volta arredondado."""
    a, b = float(enviado or 0.0), float(voltou or 0.0)
    return abs(a - b) <= TOL_CARGA or abs(round(a, 2) - b) <= TOL_CARGA or abs(a - round(b, 2)) <= TOL_CARGA


def _n(v: float, casas: int = 2) -> str:
    return ci._n(v, casas)


# --- pareamento -----------------------------------------------------------------------------------------------------
def _parear(base: list[dict], tqs: list[dict], perto) -> tuple[list[tuple[dict, dict]], list[dict], list[dict]]:
    """Pares (base, TQS) e as sobras dos dois lados, em três passadas: nome e posição (`perto(b, t)`); só a posição
    (o TQS renumerou, ou trocou os números de duas peças: o id fica com a peça do lugar, não com o número); só o nome
    (a peça andou no TQS)."""
    por_nome = {ci._chave(t["nome"]): t for t in tqs}
    pares, usados, feitos = [], set(), set()

    def casar(b, t):
        pares.append((b, t))
        usados.add(id(t))
        feitos.add(id(b))
    for b in base:
        t = por_nome.get(ci._chave(b["nome"]))
        if t is not None and id(t) not in usados and perto(b, t):
            casar(b, t)
    for b in base:
        if id(b) not in feitos:
            t = next((t for t in tqs if id(t) not in usados and perto(b, t)), None)
            if t is not None:
                casar(b, t)
    for b in base:
        if id(b) not in feitos:
            t = por_nome.get(ci._chave(b["nome"]))
            if t is not None and id(t) not in usados:
                casar(b, t)
    return pares, [b for b in base if id(b) not in feitos], [t for t in tqs if id(t) not in usados]


def _pilar_perto(b: dict, t: dict) -> bool:
    return bool(b["lances"] and t["lances"]) and math.dist(b["lances"][0]["centro"], t["lances"][0]["centro"]) <= TOL_CM


def _viga_perto(b: dict, t: dict) -> bool:
    return ci.afastamento_dos_eixos(b["pontos"], t["pontos"]) <= TOL_CM


def _laje_perto(b: dict, t: dict) -> bool:
    return pg.ponto_no_poligono(tuple(b["ponto"]), t["contorno"]) == pg.DENTRO


def _abertura_perto(b: dict, t: dict) -> bool:
    return pg.ponto_no_poligono(pg.centroide([tuple(q) for q in b["contorno"]]),
                                [tuple(q) for q in t["contorno"]]) == pg.DENTRO


def _contornos_iguais(a, b) -> bool:
    """Mesmos vértices a 1 mm, em qualquer ordem e começo (o TQS pode guardar o polígono de outro vértice)."""
    return len(a) == len(b) and all(any(math.dist(p, q) <= TOL_CM for q in b) for p in a)


def _invertida(base_pts, tqs_pts) -> bool:
    """O TQS guardou a viga no outro sentido (como em `_Plano._eixo`)."""
    return (math.dist(tqs_pts[-1], base_pts[0]) + math.dist(tqs_pts[0], base_pts[-1])
            < math.dist(tqs_pts[0], base_pts[0]) + math.dist(tqs_pts[-1], base_pts[-1]))


def _perfil(v: dict, inverter: bool = False) -> list[tuple[float, float, float, float, float]]:
    """PB.5: seção, DFS e excentricidade ao longo do eixo da viga do pacote (cm): [(s de início, b, h, dfs, exc)], juntando
    trechos iguais seguidos (os nós das interseções do TQS não mudam o perfil). `inverter`: medido do outro extremo, onde a
    excentricidade (positiva à direita do sentido, D-2927) troca de sinal."""
    pts = v["pontos"]
    sinal = -1.0 if inverter else 1.0
    por = {t["trecho"]: (t["b"], t["h"], t["dfs"], sinal * t.get("exc", 0.0)) for t in v.get("trechos", ())}
    geral = (v["b"], v["h"], v.get("dfs", 0.0), 0.0)
    pedacos, s = [], 0.0
    for i, (p0, p1) in enumerate(zip(pts, pts[1:])):
        lado = math.dist(p0, p1)
        pedacos.append((s, s + lado, por.get(i, geral)))
        s += lado
    if inverter:
        pedacos = [(s - b, s - a, x) for a, b, x in reversed(pedacos)]
    saida: list[tuple[float, float, float, float, float]] = []
    for a, _b, x in pedacos:
        if not saida or not all(_num(u, w) for u, w in zip(saida[-1][1:], x)):
            saida.append((round(a, 4), *x))
    return saida


def _perfis_iguais(a, b) -> bool:
    return len(a) == len(b) and all(_num(x, y) for p, q in zip(a, b) for x, y in zip(p, q))


def _perfil_txt(p) -> str:
    return "; ".join(f"{_n(b)}/{_n(h)} DFS {_n(d)}" + (f" EXC {_n(e)}" if e else "") + (f" desde {_n(s)} cm" if s else "")
                     for s, b, h, d, e in p)


def _no_perfil(p, s: float) -> tuple[float, float, float, float]:
    x = p[0][1:]
    for s0, *y in p:
        if s >= s0 - 1e-6:
            x = tuple(y)
    return x


def _apoios_na_viga(v: dict, pilares, planta: str) -> list[tuple[float, float]]:
    """PB.5b: trechos (s0, s1 em cm, no sentido da viga) do eixo ocupados pelos pilares da planta. O TQS tira da carga
    linear o pedaço sobre o pilar (rodada PB.5, 06/12/2026: 1 tf/m de 200 a 800 cm na V2 voltou 200–485 e 515–800,
    com o P12 de 30 cm em 500); o vão vale a meia maior dimensão do pilar para cada lado do ponto projetado no eixo."""
    pts = v["pontos"]
    saida = []
    for pil in pilares:
        for lc in pil.get("lances", ()):
            if lc.get("planta") != planta:
                continue
            if lc.get("poligono"):
                xs, ys = [q[0] for q in lc["poligono"]], [q[1] for q in lc["poligono"]]
                meia = max(max(xs) - min(xs), max(ys) - min(ys)) / 2
            else:
                meia = max(lc.get("b") or 0.0, lc.get("h") or 0.0) / 2
            c = lc["centro"]
            acum, melhor = 0.0, None
            for p0, p1 in zip(pts, pts[1:]):
                L = math.dist(p0, p1)
                if L <= 0:
                    continue
                u = ((c[0] - p0[0]) * (p1[0] - p0[0]) + (c[1] - p0[1]) * (p1[1] - p0[1])) / (L * L)
                u = min(1.0, max(0.0, u))
                d = math.dist(c, (p0[0] + u * (p1[0] - p0[0]), p0[1] + u * (p1[1] - p0[1])))
                if melhor is None or d < melhor[0]:
                    melhor = (d, acum + u * L)
                acum += L
            if melhor is not None and melhor[0] <= meia + TOL_CM:
                saida.append((melhor[1] - meia, melhor[1] + meia))
    return saida


def _cargas_trecho(v: dict, casos, inverter: bool = False, apoios=()) -> list[tuple[str, float, float, float]]:
    """PB.5: cargas em trecho da viga (caso, tf/m, s0, s1 em cm), dos casos lidos, juntando trechos seguidos do mesmo
    caso e valor (a ida parte a carga nos vértices do eixo; o TQS a devolve em pedaços) e, PB.5b, pedaços separados
    só por um pilar (`apoios`, de `_apoios_na_viga`, no sentido da viga lida)."""
    comp = sum(math.dist(p, q) for p, q in zip(v["pontos"], v["pontos"][1:]))
    if inverter:
        apoios = [(comp - s1, comp - s0) for s0, s1 in apoios]

    def emenda(fim, ini) -> bool:
        return abs(fim - ini) <= TOL_CM or (ini > fim and any(a0 - TOL_CM <= fim and ini <= a1 + TOL_CM
                                                                for a0, a1 in apoios))
    itens = []
    for c in v.get("cargas", ()):
        if c.get("trecho") is None or c["caso"] not in casos:
            continue
        s0, s1 = c["trecho"]
        if inverter:
            s0, s1 = comp - s1, comp - s0
        itens.append((c["caso"], c["valor"], s0, s1))
    itens = _por_pedacos(itens)
    saida: list[tuple[str, float, float, float]] = []
    for caso, valor, s0, s1 in itens:
        if saida and saida[-1][0] == caso and abs(saida[-1][1] - valor) <= TOL_CARGA and emenda(saida[-1][3], s0):
            saida[-1] = (caso, saida[-1][1], saida[-1][2], s1)
        else:
            saida.append((caso, valor, s0, s1))
    return saida


def _por_pedacos(itens) -> list[tuple[str, float, float, float]]:
    """PB.8 (OBRA-2 V119, OBRA-3 V902): a carga em trecho como função ao longo da viga, por caso: soma das cargas que
    cobrem cada pedaço entre as pontas de todas (duas G no mesmo trecho, 0,072 + 0,5, o TQS grava 0,57; trechos que se
    sobrepõem, o TQS parte nos nós). Pedaço de soma nula sai."""
    saida = []
    for caso in sorted({i[0] for i in itens}):
        deste = [i for i in itens if i[0] == caso]
        marcos = sorted({round(x, 6) for _, _, s0, s1 in deste for x in (s0, s1)})
        for a, b in zip(marcos, marcos[1:]):
            if b - a <= TOL_CM / 10:
                continue
            m = (a + b) / 2
            soma = round(sum(v for _, v, s0, s1 in deste if s0 - 1e-6 <= m <= s1 + 1e-6), 6)
            if abs(soma) > 1e-9:
                saida.append((caso, soma, a, b))
    return saida


def _sem_escada(v: dict) -> dict:
    """PB.6: a viga sem as cargas que a ida pôs nela pela escada (marca «escada»)."""
    return {**v, "cargas": [c for c in v.get("cargas", ()) if not c.get("escada")]}


def _descontar(cargas, escada) -> list[tuple[str, float, float, float]]:
    """PB.6: as cargas em trecho do TQS sem as da escada (mesmo caso e trecho; o valor dela sai do da carga do TQS
    que a cobre, que some se sobrar zero). Carga da escada sem par no TQS não muda nada."""
    saida = list(cargas)
    # rodada EST-PB6C: o LDF traz a carga com 2 casas (Q 0,637323 → 0,64 tf/m); a da escada se desconta com meia
    # unidade da última casa (D-1110)
    tol = max(TOL_CARGA, TOL_CARGA_LDF)
    for caso, valor, s0, s1 in escada:
        for k, (c, v, t0, t1) in enumerate(saida):
            if c == caso and abs(t0 - s0) <= TOL_CM and abs(t1 - s1) <= TOL_CM:
                resto = round(v - valor, 6)
                if abs(resto) <= tol:
                    del saida[k]
                else:
                    saida[k] = (c, resto, t0, t1)
                break
    return saida


def _inclinacao_igual(a: dict, b: dict) -> bool:
    """Mesmo pilar inclinado (ou os dois verticais): base e deslocamento do topo, cm."""
    x, y = a.get("inclinado"), b.get("inclinado")
    if not x or not y:
        return not x and not y
    return (_vetor(x["base"], y["base"]) and _num(x["topo_dx"], y["topo_dx"]) and _num(x["topo_dy"], y["topo_dy"]))


def _inclinacao_txt(p: dict) -> str:
    i = p.get("inclinado")
    if not i:
        return "vertical"
    return f"base ({_n(i['base'][0])}; {_n(i['base'][1])}) e topo +({_n(i['topo_dx'])}; {_n(i['topo_dy'])})"


def _furos_iguais(a: dict, b: dict) -> bool:
    """Mesmo furo de viga: centro em planta, medidas e profundidade a partir do topo (cm), formato."""
    return (a["formato"] == b["formato"] and math.dist(a["centro"], b["centro"]) <= TOL_CM
            and all(_num(a[k], b[k]) for k in ("largura", "altura", "topo")))


def _furo_txt(f: dict) -> str:
    med = f"Ø{_n(f['largura'])}" if f["formato"] == "Circular" else f"{_n(f['largura'])}×{_n(f['altura'])}"
    return f"{med} a {_n(f['topo'])} do topo em ({_n(f['centro'][0])}; {_n(f['centro'][1])})"


def _cargas_trecho_iguais(a, b, apoios=()) -> bool:
    """As cargas em trecho como função ao longo da viga, por caso (`_por_pedacos`): iguais se, em cada pedaço entre as
    pontas das duas listas, os valores diferem até o arredondamento do LDF. PB.8 (OBRA-2 e OBRA-3): o LDF grava cada
    carga com 2 casas (0,666 → 0.67, D-1110) e, onde duas se sobrepõem (V902: G 0,0225 em trechos sobrepostos → 0.02 +
    0.02), os arredondamentos somam: até meia unidade da 2ª casa por carga, com até duas sobrepostas."""
    tol = max(TOL_CARGA, 2 * TOL_CARGA_LDF + 1e-9)
    for caso in {x[0] for x in (*a, *b)}:
        xa = [x for x in a if x[0] == caso]
        xb = [x for x in b if x[0] == caso]
        marcos = sorted({round(t, 3) for x in (*xa, *xb) for t in (x[2], x[3])})
        for p0, p1 in zip(marcos, marcos[1:]):
            if p1 - p0 <= TOL_CM:
                continue
            m = (p0 + p1) / 2
            if any(s0 - TOL_CM <= m <= s1 + TOL_CM for s0, s1 in apoios):
                # PB.8b (OBRA-3 V902): sobre o pilar o TQS não tem carga (corta a linear na face, rodada PB.5) e,
                # onde o valor muda no pilar, os pedaços dos dois lados não se juntam: o vão não se compara
                continue
            va = sum(x[1] for x in xa if x[2] - 1e-6 <= m <= x[3] + 1e-6)
            vb = sum(x[1] for x in xb if x[2] - 1e-6 <= m <= x[3] + 1e-6)
            if abs(va - vb) > tol:
                return False
    return True


def _fundacao_perto(b: dict, t: dict) -> bool:
    return b["tipo"] == t["tipo"] and math.dist(b["centro"], t["centro"]) <= TOL_CM


def _vetor(a, b) -> bool:
    return a is not None and b is not None and len(a) == len(b) and all(_num(x, y) for x, y in zip(a, b))


def _espacamento(f: dict) -> float:
    """O espaçamento entre eixos das estacas que o LDF guarda (SX; o importador gera o arranjo do catálogo com ele nas
    duas direções): o menor dos dois não nulos."""
    return min((s for s in f.get("espacamento", ()) if s > TOL_CM), default=0.0)


def _dims(v) -> str:
    return " × ".join(_n(x) for x in v)


def _retangulo(centro, dim) -> list[tuple[float, float]]:
    """Contorno retangular (m, local) com o centro e as dimensões dados."""
    cx, cy = centro
    bx, by = dim[0] / 2, dim[1] / 2
    return [(round(cx - bx, 6) + 0.0, round(cy - by, 6) + 0.0), (round(cx + bx, 6) + 0.0, round(cy - by, 6) + 0.0),
            (round(cx + bx, 6) + 0.0, round(cy + by, 6) + 0.0), (round(cx - bx, 6) + 0.0, round(cy + by, 6) + 0.0)]


def _centro_caixa(contorno) -> tuple[float, float]:
    x0, y0, x1, y1 = ida._caixa(contorno)
    return ((x0 + x1) / 2, (y0 + y1) / 2)


def _pax_no_rebaixo(pb: dict, pt: dict) -> dict:
    """PB.6 (D-1174, rodada EST-PB6B): a montagem leva o nível auxiliar k como rebaixo no nível da planta (o FXEXTME
    para numa planta com PAX gravado pela API). Na volta de uma planta sem PAX no TQS, a viga (DFS) e a laje (rebaixo)
    que foram do nível k (pareadas como na fusão) e sem PAX no TQS, voltam ao nível k com o desnível dele descontado."""
    nb = {n["numero"]: n["desnivel"] for n in pb.get("niveis_auxiliares", ())}
    if not nb or pt.get("niveis_auxiliares"):
        return pt
    import copy
    pt = copy.deepcopy(pt)
    for chave, campo, perto in (("vigas", "dfs", _viga_perto), ("lajes", "rebaixo", _laje_perto)):
        # pareadas como na fusão (nome e posição, posição, nome): o TQS pode renumerar a viga
        for b, t in _parear(pb.get(chave, []), pt.get(chave, []), perto)[0]:
            k = int(b.get("nivel_auxiliar") or 0)
            if k in nb and not int(t.get("nivel_auxiliar") or 0):
                t["nivel_auxiliar"] = k
                t[campo] = round(t.get(campo, 0.0) - nb[k], 4)
                for tr in t.get("trechos", ()):
                    tr["dfs"] = round(tr["dfs"] - nb[k], 4)
                if t.get("dfs_fim") is not None:
                    t["dfs_fim"] = round(t["dfs_fim"] - nb[k], 4)
    pt["niveis_auxiliares"] = list(pb.get("niveis_auxiliares", ()))
    return pt


# --- planejador -----------------------------------------------------------------------------------------------------
class _Plano:
    def __init__(self, original, base: dict, tqs: dict, montado):
        self.e, self.base, self.tqs, self.montado = original, base, tqs, montado
        self.atual = ida.pacote(original)
        self.alterados: dict[str, cmd.Entrada] = {}
        self.criados: list[cmd.Entrada] = []
        self.apagados: list[cmd.Entrada] = []
        self.linhas: list[tuple[str, str]] = []
        self.conflitos = 0
        self.pav_por_nome = {ci._chave(p.nome): p for p in original.pavimentos}
        # PB.5b: os furos de viga só vêm pelo volta.json (o LDF não os traz); sem a leitura, os do Estructo ficam
        self.furos_lidos = bool(getattr(montado, "furos_viga_do_tqs", False))
        self.casos_por_nome = {c.nome: c.id for c in getattr(original, "casos_carga", ()) or ()}
        # casos com alguma carga na volta: G e Q sempre (o LDF traz os casos 3 e 4); os do usuário só se a leitura do
        # TQS trouxe carga deles em algum elemento (rodada PB.4, 06/12/2026: a carga «Paredes» do caso EST5, que o
        # LDF lido não traz, era zerada no original)
        self.casos_lidos = {"G", "Q"}
        for p in tqs["plantas"]:
            for v in p["vigas"]:
                self.casos_lidos |= {c["caso"] for c in v.get("cargas", ())}
            for lj in p["lajes"]:
                self.casos_lidos |= set(lj.get("cargas", {}))
            self.casos_lidos |= {c["caso"] for c in p.get("cargas", ())}
        fora = sorted({c for p in base["plantas"] for lj in p["lajes"] for c in lj.get("cargas", {})}
                      | {c["caso"] for p in base["plantas"] for v in p["vigas"] for c in v.get("cargas", ())})
        fora = [c for c in fora if c not in self.casos_lidos]
        if fora:
            self.linhas.append(("Aviso", f"cargas dos casos {', '.join(fora)} não vieram na leitura do TQS; ficam "
                                         "como estão no Estructo"))

    # utilidades
    def _objeto(self, ident: str):
        try:
            tipo, pav_id, _k, obj = cmd.localizar(self.e, ident)
        except cmd.ComandoRecusado:
            return None, None, None
        return tipo, pav_id, obj

    def _depois(self, ident: str):
        """A cópia de trabalho do elemento (criada na primeira mudança)."""
        if ident not in self.alterados:
            tipo, pav_id, obj = self._objeto(ident)
            self.alterados[ident] = cmd.Entrada(ident, tipo, pav_id, antes=copy.deepcopy(obj), depois=copy.deepcopy(obj))
        return self.alterados[ident].depois

    def _conflito(self, onde: str, campo: str, estructo: str, tqs: str) -> None:
        self.conflitos += 1
        self.linhas.append(("Conflito", f"{onde}: {campo} mudou no TQS ({tqs}) e no Estructo ({estructo}) depois do "
                                        "envio; fica o do Estructo"))

    def _muda(self, onde: str, campo: str, antes: str, depois: str) -> None:
        self.linhas.append(("Muda", f"{onde}: {campo} {antes} → {depois}"))

    def _caso_id(self, nome: str) -> tuple[str, str] | None:
        """(natureza, id do caso) do original para o nome de caso do pacote («G», «Q» ou do usuário)."""
        if nome == "G":
            return NATUREZAS_CARGA[0], ""
        if nome == "Q":
            return NATUREZAS_CARGA[1], ""
        ident = self.casos_por_nome.get(nome)
        if ident is None:
            return None
        caso = next(c for c in self.e.casos_carga if c.id == ident)
        return caso.natureza, ident

    def _cargas(self, onde: str, dono_id: str, base: dict, tqs: dict, atual: dict, unidade: str,
                filtro) -> None:
        """Carga uniforme por caso (laje inteira em tf/m² ou viga inteira em tf/m): muda a única carga do caso; sem
        carga no caso, cria; com mais de uma (ou caso que o original não tem), fica no aviso."""
        for caso in sorted(base.keys() | tqs.keys()):
            if caso not in self.casos_lidos:
                continue        # rodada PB.4: o LDF lido não traz as cargas dos casos adicionais; ausente ≠ zerada
            b, t, a = base.get(caso, 0.0), tqs.get(caso, 0.0), atual.get(caso, 0.0)
            acao = _decide(b, t, a, _carga_igual)
            if acao == "conflito":
                self._conflito(onde, f"carga {caso} ({unidade})", _n(a, 3), _n(t, 3))
            if acao != "tqs":
                continue
            ident = self._caso_id(caso)
            depois = self._depois(dono_id)
            minhas = [c for c in depois.cargas if filtro(c)
                      and ida.nome_do_caso(self.e, c) == caso]
            if ident is None or len(minhas) > 1:
                self.linhas.append(("Fica", f"{onde}: carga {caso} {_n(a, 3)} → {_n(t, 3)} {unidade} no TQS; "
                                            f"{'caso sem par no Estructo' if ident is None else 'mais de uma carga no caso'}"
                                            ", altere à mão"))
                continue
            valor = round(t * KN_POR_TF, 6)
            if minhas:
                minhas[0].valor = valor
            else:
                depois.cargas.append(CargaAplicada(ident[0], valor, "do TQS (PB.4)", caso=ident[1]))
            self._muda(onde, f"carga {caso} ({unidade})", _n(a, 3), _n(t, 3))

    # pilares
    def pilares(self) -> None:
        pares, apagados, novos = _parear(self.base["pilares"], self.tqs["pilares"], _pilar_perto)
        atual = {p["id"]: p for p in self.atual["pilares"]}
        for b, t in pares:
            a = atual.get(b.get("id"))
            if a is None:
                continue
            if b.get("inclinado") or t.get("inclinado") or a.get("inclinado"):
                # PB.5b (rodada de 06/12/2026): a importação lê o «INCLINADO» do LDF com a base e o topo (D-576). Base
                # e topo iguais nos três lados: só a seção se compara (os lances caem nos mesmos pontos); a inclinação
                # mudada no TQS fica para a mão (mover a base e o topo refaz os lances pelo edifício)
                if not (_inclinacao_igual(b, t) and _inclinacao_igual(b, a)):
                    if not _inclinacao_igual(b, t):
                        self.linhas.append(("Fica", f"pilar {a['nome']}: inclinação {_inclinacao_txt(t)} no TQS, "
                                                    f"{_inclinacao_txt(a)} no Estructo; altere à mão"))
                    continue
            self._pilar(b, t, a)
        for b in apagados:
            self._apagar(b, "pilar")
        for t in novos:
            self._criar_pilar(t)

    def _campos(self, onde: str, ident, b: dict, t: dict, a: dict, campos) -> None:
        """Campos simples do elemento na fusão de três vias (valor ausente = None/False; números com a 2ª casa do LDF)."""
        def igual(x, y):
            if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool):
                return abs(x - y) <= TOL_CARGA_LDF + 1e-9
            return (x or None) == (y or None)

        def txt(v):
            return "sim" if v is True else "não" if v in (None, False) else v if isinstance(v, str) else _n(v)
        for campo, rotulo, aplicar in campos:
            acao = _decide(b.get(campo), t.get(campo), a.get(campo), igual)
            if acao == "conflito":
                self._conflito(onde, rotulo, txt(a.get(campo)), txt(t.get(campo)))
            elif acao == "tqs":
                aplicar(self._depois(ident), t.get(campo))
                self._muda(onde, rotulo, txt(a.get(campo)), txt(t.get(campo)))

    def _pilar(self, b: dict, t: dict, a: dict) -> None:
        tipo, _pav, _obj = self._objeto(a["id"])
        if tipo != "Pilar":
            return
        # PB.6 (D-1174): pilar fictício do TQS («FICTICIO» no LDF); o «Detalhar» não vem no LDF e fica o do Estructo
        acao = _decide(bool(b.get("ficticio")), bool(t.get("ficticio")), bool(a.get("ficticio")), lambda x, y: x == y)
        if acao == "conflito":
            self._conflito(a["nome"], "pilar fictício", "sim" if a.get("ficticio") else "não",
                           "sim" if t.get("ficticio") else "não")
        elif acao == "tqs":
            self._depois(a["id"]).ficticio = bool(t.get("ficticio"))
            self._muda(a["nome"], "pilar fictício", "sim" if a.get("ficticio") else "não",
                       "sim" if t.get("ficticio") else "não")
        # PB.7b (D-1176): «Simula cortina» do pilar, como o da viga. O contato com o solo do pilar não existe na API do
        # TQS V26 (rodada EST-PB7BQ: o ColumnDetailing só tem `isCurtain`) e fica o do Estructo
        for campo, rotulo, aplicar in (("cortina", "simula cortina", lambda o, v: setattr(o, "simula_cortina", v)),):
            acao = _decide(bool(b.get(campo)), bool(t.get(campo)), bool(a.get(campo)), lambda x, y: x == y)
            antes, depois = ("sim" if a.get(campo) else "não"), ("sim" if t.get(campo) else "não")
            if acao == "conflito":
                self._conflito(a["nome"], rotulo, antes, depois)
            elif acao == "tqs":
                aplicar(self._depois(a["id"]), bool(t.get(campo)))
                self._muda(a["nome"], rotulo, antes, depois)
        # PB.8b (D-1252): pilar de compatibilização («COMPAT») e rebaixo do topo («DFT», cm)
        # D-1625: o modo de trabalho inteiro (tirante, escora, tração e compressão), não só a compatibilização
        self._campos(a["nome"], a["id"], {**b, "trabalho": b.get("trabalho") or "Compressão"},
                     {**t, "trabalho": t.get("trabalho") or "Compressão"},
                     {**a, "trabalho": a.get("trabalho") or "Compressão"}, (
                         ("trabalho", "trabalho do pilar",
                          lambda o, v: setattr(o, "trabalho", v or "Compressão")),
                         ("dft", "rebaixo do topo (cm)", lambda o, v: setattr(o, "desnivel_topo", (v or 0.0) / CM)),
                         # BR.4 (D-1406): DFS da base da estaca broca
                         ("dfs", "rebaixo da base (cm)", lambda o, v: setattr(o, "rebaixo_base", (v or 0.0) / CM))))
        lb, lt, la = ({ci._chave(lc["planta"]): lc for lc in p["lances"]} for p in (b, t, a))
        alvo = None             # (planta, centro em cm) que o lance tem de ter depois da mudança
        for kp in sorted(lb.keys() & lt.keys() & la.keys()):
            x, y, z = lb[kp], lt[kp], la[kp]
            onde = f"{a['nome']} ({z['planta']})"
            secao = False
            acao = _decide(x, y, z, ci._mesma_secao)
            if acao == "conflito":
                self._conflito(onde, "seção (cm)", ci._secao_txt(z), ci._secao_txt(y))
            elif acao == "tqs":
                if caixa := z.get("perfil_em_caixa"):
                    self.linhas.append(("Fica", f"{onde}: seção {caixa} → {ci._secao_txt(y)} no TQS; o perfil foi ao TQS como caixa "
                                                "de concreto, altere à mão"))
                elif y["secao"] != z["secao"] or y["secao"] == "P":
                    self.linhas.append(("Fica", f"{onde}: seção {ci._secao_txt(z)} → {ci._secao_txt(y)} no TQS; "
                                                "troca de forma ou poligonal, altere à mão"))
                else:
                    depois = self._depois(a["id"])
                    pav = self.pav_por_nome.get(kp)
                    lance = next((lc for lc in depois.lances if pav is not None and lc.pavimento_id == pav.id), None)
                    if lance is None:
                        continue
                    lance.perfil = ci.perfil(y)
                    lance.b = y["b"] / CM
                    lance.h = (y["b"] if y["secao"] == "C" else y["h"]) / CM
                    if y["secao"] == "R":
                        depois.angulo = math.radians(y["angulo"])
                    self._muda(onde, "seção (cm)", ci._secao_txt(z), ci._secao_txt(y))
                    secao = True
            acao_c = _decide(tuple(x["centro"]), tuple(y["centro"]), tuple(z["centro"]),
                             lambda p, q: math.dist(p, q) <= TOL_CM)
            if acao_c == "conflito":
                self._conflito(onde, "centro (cm)", ci._xy(z["centro"]), ci._xy(y["centro"]))
            elif acao_c == "tqs":
                self._muda(onde, "centro (cm)", ci._xy(z["centro"]), ci._xy(y["centro"]))
            if secao or acao_c == "tqs":
                # o centro só vem do TQS quando ele o mudou; senão a troca de seção (inserção de canto) mantém o atual
                alvo = alvo or (kp, y["centro"] if acao_c == "tqs" else z["centro"])
        if alvo is not None:
            self._centrar(a["id"], *alvo)

    def _centrar(self, ident: str, kp: str, centro) -> None:
        """Leva o pilar (x, y pela inserção dele) a ter, no lance da planta `kp`, o centro do TQS."""
        depois = self._depois(ident)
        pav = self.pav_por_nome.get(kp)
        lance = next((lc for lc in depois.lances if pav is not None and lc.pavimento_id == pav.id), None)
        if lance is None or depois.forma not in ("Retangular", "Circular") or lance.poligono:
            cx, cy = (depois.x, depois.y)
        else:
            h = lance.b if depois.forma == "Circular" else lance.h
            cantos = solidos.retangulo_pilar(depois.x, depois.y, lance.b, h, depois.angulo, depois.insercao)
            cx, cy = sum(q[0] for q in cantos) / 4, sum(q[1] for q in cantos) / 4
        depois.x += centro[0] / CM - cx
        depois.y += centro[1] / CM - cy

    def _apagar(self, b: dict, rotulo: str) -> None:
        tipo, pav_id, obj = self._objeto(b.get("id", ""))
        if obj is None:
            return
        lista = cmd._lista(self.e, tipo, pav_id)
        self.apagados.append(cmd.Entrada(obj.id, tipo, pav_id, lista.index(obj), obj))
        self.linhas.append(("Apaga", f"{rotulo} {obj.nome}: não existe mais no TQS"))

    def _pav_original(self, pav_id_montado: str) -> str | None:
        pav = next((p for p in self.montado.pavimentos if p.id == pav_id_montado), None)
        alvo = self.pav_por_nome.get(ci._chave(pav.nome)) if pav is not None else None
        return alvo.id if alvo is not None else None

    def _criar_pilar(self, t: dict) -> None:
        orig = next((p for p in self.montado.pilares if ci._chave(p.nome) == ci._chave(t["nome"])), None)
        if orig is None:
            return
        novo = copy.deepcopy(orig)
        novo.id = cmd.el._novo_id()
        mapa = {lc.pavimento_id: self._pav_original(lc.pavimento_id) for lc in novo.lances}
        if None in mapa.values() or self._pav_original(novo.nasce_pavimento_id) is None:
            self.linhas.append(("Fica", f"pilar {t['nome']}: novo no TQS numa planta sem par no Estructo; lance à mão"))
            return
        for lc in novo.lances:
            lc.pavimento_id = mapa[lc.pavimento_id]
        novo.nasce_pavimento_id = self._pav_original(novo.nasce_pavimento_id)
        novo.morre_pavimento_id = self._pav_original(novo.morre_pavimento_id) or novo.morre_pavimento_id
        self.criados.append(cmd.Entrada(novo.id, "Pilar", "", len(self.e.pilares) + len(
            [c for c in self.criados if c.tipo == "Pilar"]), novo))
        self.linhas.append(("Cria", f"pilar {t['nome']}: novo no TQS"))

    # plantas: vigas e lajes
    def plantas(self) -> None:
        avisos: list[str] = []
        pares = ci.parear_plantas(self.base["plantas"], self.tqs["plantas"], avisos)
        self.linhas += [("Aviso", a) for a in avisos]
        atual = {p["id"]: p for p in self.atual["plantas"]}
        for pb, pt in pares:
            pa = atual.get(pb.get("id"))
            if pa is None:
                self.linhas.append(("Fica", f"planta {pb['nome']}: não existe mais no Estructo"))
                continue
            for campo, rotulo in (("pe_direito", "pé-direito (m)"), ("repeticoes", "repetições")):
                if _decide(pb[campo], pt[campo], pa[campo], lambda x, y: abs(x - y) <= ci.TOL_M):
                    self.linhas.append(("Fica", f"{pa['nome']}: {rotulo} {_n(pa[campo])} no Estructo, "
                                                f"{_n(pt[campo])} no TQS; altere nos Dados do edifício"))
            pt = _pax_no_rebaixo(pb, pt)
            # PB.6 (D-1174): desnível dos níveis auxiliares (PAX), cm; como o pé-direito, fica para os dados da planta
            nb, nt, na = ({n["numero"]: n["desnivel"] for n in x.get("niveis_auxiliares", ())} for x in (pb, pt, pa))
            for k in sorted(set(nt) | set(nb)):
                if _decide(nb.get(k), nt.get(k), na.get(k),
                           lambda x, y: (x is None) == (y is None) and (x is None or _num(x, y))) == "tqs":
                    self.linhas.append(("Fica", f"{pa['nome']}: nível auxiliar {k} a {_n(na.get(k) or 0.0)} cm no "
                                                f"Estructo, {_n(nt.get(k) or 0.0)} cm no TQS; altere nos níveis da "
                                                "planta"))
            pt = self._contencoes(pb, pt, pa)
            self._vigas(pb, pt, pa)
            self._lajes(pb, pt, pa)
            self._aberturas(pb, pt, pa)
            if self.furos_lidos:
                self._furos_viga(pb, pt, pa)
            self._fundacoes(pb, pt, pa)

    def _vigas(self, pb: dict, pt: dict, pa: dict) -> None:
        pares, apagadas, novas = _parear(pb["vigas"], pt["vigas"], _viga_perto)
        atual = {v["id"]: v for v in pa["vigas"]}
        for b, t in pares:
            a = atual.get(b.get("id"))
            if a is None:
                continue
            tipo, _pav, _obj = self._objeto(a["id"])
            onde = f"{pa['nome']}, {a['nome']}"
            if tipo == "VigaAlavanca":
                self._alavanca(onde, a["id"], b, t, a)
                continue
            if tipo != "Viga":
                continue
            largura = False
            # PB.5: com trechos de seção ou DFS próprios (num dos três lados), a seção vai pelo perfil ao longo do eixo
            # (`_viga_pb5`): a «seção da viga» da importação é a predominante do TQS (D-523) e pode trocar de lugar
            # com a de um trecho sem nada mudar
            por_trecho = any(v.get("trechos") for v in (b, t, a))
            de_aco = any(ci.perfil(v) or v.get("perfil_em_caixa") for v in (b, t, a))
            if de_aco:                              # MET.21d: o perfil e a seção de concreto são um campo só
                self._secao_de_aco(onde, b, t, a)
            for campo, rotulo in () if por_trecho else (("b", "b (cm)"), ("h", "h (cm)"), ("dfs", "DFS (cm)")):
                if de_aco and campo != "dfs":
                    continue
                acao = _decide(b.get(campo, 0.0), t.get(campo, 0.0), a.get(campo, 0.0), _num)
                if acao == "conflito":
                    self._conflito(onde, rotulo, _n(a[campo]), _n(t[campo]))
                elif acao == "tqs":
                    setattr(self._depois(a["id"]), campo, t[campo] / CM)
                    self._muda(onde, rotulo, _n(a[campo]), _n(t[campo]))
                    largura = largura or campo == "b"
            acao = _decide(b["pontos"], t["pontos"], a["pontos"],
                           lambda x, y: ci.afastamento_dos_eixos(x, y) <= TOL_CM)
            if acao == "conflito":
                self._conflito(onde, "eixo", f"{len(a['pontos'])} pontos", f"{len(t['pontos'])} pontos")
            elif acao == "tqs":
                self._eixo(onde, a["id"], t["pontos"])
            elif largura and self._depois(a["id"]).alinhamento != "Eixo":
                # o TQS alarga a viga em volta do centroide; pela face, o Estructo andaria Δb/2: a linha lançada
                # se refaz pelo eixo do TQS com o b novo
                self._eixo(onde, a["id"], t["pontos"], linha=False)
            self._nivel_auxiliar(onde, a["id"], b, t, a)
            # PB.7 (D-1175): «Simula cortina» (o LDF traz «CORTINA» nas dimensões)
            acao = _decide(bool(b.get("cortina")), bool(t.get("cortina")), bool(a.get("cortina")), lambda x, y: x == y)
            if acao == "conflito":
                self._conflito(onde, "simula cortina", "sim" if a.get("cortina") else "não",
                               "sim" if t.get("cortina") else "não")
            elif acao == "tqs":
                self._depois(a["id"]).simula_cortina = bool(t.get("cortina"))
                self._muda(onde, "simula cortina", "sim" if a.get("cortina") else "não",
                           "sim" if t.get("cortina") else "não")
            # PB.8b (D-1252): divisores da inércia («TOR»/«FLE») e «de compatibilização» («COMPAT»)
            self._campos(onde, a["id"], b, t, a, (
                ("divisor_torcao", "divisor da inércia à torção", lambda o, v: setattr(o, "divisor_torcao", v)),
                ("divisor_flexao", "divisor da inércia à flexão", lambda o, v: setattr(o, "divisor_flexao", v)),
                ("compat", "viga de compatibilização",
                 lambda o, v: setattr(o, "detalhar", "Como viga de compatibilização" if v else "Sim"))))
            self._cargas(onde, a["id"], ci._cargas_viga(b), ci._cargas_viga(t), ci._cargas_viga(a), "tf/m",
                         lambda c: c.trecho is None)
            self._viga_pb5(onde, a["id"], b, t, a, pt["nome"], pb["nome"], pa["nome"])
        for b in apagadas:
            if not b.get("alavanca"):
                self._apagar(b, f"{pa['nome']}, viga")
            elif b.get("id") in atual:
                # a ponta da alavanca no TQS é o nó da fundação; sem par pelo eixo nem pelo nome, não se apaga sem
                # certeza (a sapata de divisa e o equilíbrio dependem dela)
                self.linhas.append(("Fica", f"{pa['nome']}, viga alavanca {b['nome']}: sem par no TQS; confira e "
                                            "apague à mão se ela saiu"))
        for t in novas:
            self._criar(pt, pa, t, "vigas", "Viga")

    def _contencoes(self, pb: dict, pt: dict, pa: dict) -> dict:
        """PB.7 (D-1175): o muro e a cortina foram ao TQS como viga-cortina e viga de coroamento; voltam pareados com a
        viga do TQS (nome, posição), que sai da lista de vigas da planta (não vira viga nova no original). O TQS só
        guarda b, h e DFS: muro = espessura do fuste (no prismático), altura do fuste (H − h da base) e DFS; cortina =
        largura e altura da viga de coroamento e DFS. Eixo mudado, muro trapezoidal com b mudado ou contenção que sumiu
        no TQS ficam para a mão (o muro e a cortina têm mais dados do que a viga)."""
        base = [*pb.get("muros", ()), *pb.get("cortinas", ())]
        if not base:
            return pt
        # só as vigas que o TQS guarda como contenção (CORTINA ou EMCONTSOL): a viga comum no mesmo eixo fica viga
        candidatas = [v for v in pt["vigas"] if v.get("cortina") or v.get("solo")]
        pares, sumidos, _ = _parear(base, candidatas, _viga_perto)
        atual = {c["id"]: c for c in (*pa.get("muros", ()), *pa.get("cortinas", ()))}
        for b, t in pares:
            a = atual.get(b.get("id"))
            tipo, _pav, obj = self._objeto(b.get("id", ""))
            if a is None or obj is None:
                continue
            onde = f"{pa['nome']}, {'muro' if b['tipo'] == 'muro' else 'cortina'} {a['nome']}"
            for campo, rotulo in (("b", "b (cm)"), ("h", "h (cm)"), ("dfs", "DFS (cm)")):
                acao = _decide(b.get(campo, 0.0), t.get(campo, 0.0), a.get(campo, 0.0), _num)
                if acao == "conflito":
                    self._conflito(onde, rotulo, _n(a[campo]), _n(t[campo]))
                if acao != "tqs":
                    continue
                v = t[campo] / CM
                if tipo == "Muro" and campo == "b" and obj.trapezoidal:
                    self.linhas.append(("Fica", f"{onde}: espessura {_n(a[campo])} → {_n(t[campo])} cm no TQS; fuste "
                                                "trapezoidal, altere t topo e t base à mão"))
                    continue
                depois = self._depois(a["id"])
                if tipo == "Muro":
                    if campo == "b":
                        depois.espessura_topo = depois.espessura_base = v
                    elif campo == "h":
                        depois.altura = v + float(obj.altura_base)
                    else:
                        depois.dfs = v
                elif campo == "b":
                    depois.largura_viga = v
                elif campo == "h":
                    depois.altura_viga = v
                else:
                    depois.dfs = v
                self._muda(onde, rotulo, _n(a[campo]), _n(t[campo]))
            if _decide(b["pontos"], t["pontos"], a["pontos"],
                       lambda x, y: ci.afastamento_dos_eixos(x, y) <= TOL_CM) == "tqs":
                self.linhas.append(("Fica", f"{onde}: a linha mudou no TQS; mova à mão (o muro e a cortina se lançam pela "
                                            "linha de referência, não pelo eixo da viga)"))
        for b in sumidos:
            self.linhas.append(("Fica", f"{pa['nome']}, {b['tipo']} {b['nome']}: sem a viga no TQS; o Estructo não "
                                        "apaga muro nem cortina pela volta, confira"))
        dos_pares = {id(t) for _b, t in pares}
        return {**pt, "vigas": [v for v in pt["vigas"] if id(v) not in dos_pares]}

    def _nivel_auxiliar(self, onde: str, ident: str, b: dict, t: dict, a: dict) -> None:
        """PB.6 (D-1174): o nível auxiliar (PAX) da viga ou da laje."""
        nb, nt, na = (int(x.get("nivel_auxiliar") or 0) for x in (b, t, a))
        acao = _decide(nb, nt, na, lambda x, y: x == y)
        if acao == "conflito":
            self._conflito(onde, "nível auxiliar", str(na), str(nt))
        elif acao == "tqs":
            self._depois(ident).nivel_auxiliar = nt
            self._muda(onde, "nível auxiliar", str(na), str(nt))

    # PB.5: seção e DFS por trecho, rampa e carga em trecho
    def _viga_pb5(self, onde: str, ident: str, b: dict, t: dict, a: dict, planta: str = "", planta_b: str | None = None,
                  planta_a: str | None = None) -> None:
        inv = _invertida(b["pontos"], t["pontos"])
        if any(v.get("trechos") for v in (b, t, a)):            # sem trechos, a seção da viga já foi comparada
            pb, pt, pa = _perfil(b), _perfil(t, inv), _perfil(a)
            acao = _decide(pb, pt, pa, _perfis_iguais)
            if acao == "conflito":
                self._conflito(onde, "seção/DFS por trecho", _perfil_txt(pa), _perfil_txt(pt))
            elif acao == "tqs":
                self._aplicar_perfil(onde, ident, a, pt, pa)
        # rampa: o TQS V26 não cria viga inclinada pela API (a ida a manda horizontal; D-1172); só um DFS do fim lido
        # do TQS (DFS por nó no LDF, T.1b) é mudança
        if t.get("dfs_fim") is not None:
            fim = t["dfs_fim"] if not inv else t.get("dfs", 0.0)
            acao = _decide(b.get("dfs_fim"), fim, a.get("dfs_fim"),
                           lambda x, y: (x is None and y is None) or (x is not None and y is not None and _num(x, y)))
            if acao == "conflito":
                self._conflito(onde, "DFS do fim (cm)", _n(a.get("dfs_fim") or 0.0), _n(fim))
            elif acao == "tqs":
                self._depois(ident).dfs_fim = fim / CM
                self._muda(onde, "DFS do fim (cm)", _n(a.get("dfs_fim") or 0.0), _n(fim))
        # PB.6 (D-1174): a reação da escada que a ida pôs na viga (marca «escada») não é carga do usuário: sai da base
        # e do original, e a mesma carga volta na viga do TQS, onde é descontada
        escada = _cargas_trecho({**b, "cargas": [c for c in b.get("cargas", ()) if c.get("escada")]},
                                self.casos_lidos)
        # PB.8 (obra real importada do TQS e mandada de volta): o original já tem a carga em pedaços separados pelo
        # pilar, como o TQS a guarda; junta-se igual nos três lados, senão a mesma carga dá 3 pedaços × 1
        apoios_b = _apoios_na_viga(b, self.base.get("pilares", ()), planta_b or planta)
        cb = _cargas_trecho(_sem_escada(b), self.casos_lidos, False, apoios_b)
        ca = _cargas_trecho(_sem_escada(a), self.casos_lidos, False,
                            _apoios_na_viga(a, self.atual.get("pilares", ()), planta_a or planta))
        ct = _descontar(_cargas_trecho(t, self.casos_lidos, inv, _apoios_na_viga(t, self.tqs.get("pilares", ()), planta)),
                        escada)
        if cb and not ct:
            # hipótese D-1172 ainda não conferida: a carga linear sobre o eixo voltar como DIP da viga; se ela vier
            # como carga de laje ou solta, a viga volta sem carga em trecho e não se apaga nada sem certeza
            if ca:
                self.linhas.append(("Fica", f"{onde}: cargas em trecho não vieram na viga do TQS; ficam as do "
                                            "Estructo (confira as cargas lineares da planta no TQS)"))
            return
        acao = _decide(cb, ct, ca, lambda x, y: _cargas_trecho_iguais(x, y, apoios_b))
        if acao == "conflito":
            self._conflito(onde, "cargas em trecho", f"{len(ca)}", f"{len(ct)}")
        elif acao == "tqs":
            depois = self._depois(ident)
            novas = []
            for caso, valor, s0, s1 in ct:
                ic = self._caso_id(caso)
                if ic is None:
                    self.linhas.append(("Fica", f"{onde}: carga em trecho do caso «{caso}» sem par no Estructo; "
                                                "lance à mão"))
                    return
                novas.append(CargaAplicada(ic[0], round(valor * KN_POR_TF, 6), "do TQS (PB.5)", caso=ic[1],
                                           trecho=(round(s0 / CM, 6), round(s1 / CM, 6))))
            depois.cargas = [c for c in depois.cargas if c.trecho is None
                             or ida.nome_do_caso(self.e, c) not in self.casos_lidos] + novas
            self._muda(onde, "cargas em trecho", f"{len(ca)}", f"{len(ct)} (do TQS)")

    def _secao_de_aco(self, onde: str, b: dict, t: dict, a: dict) -> None:
        def texto(v):
            return ci.perfil(v) or v.get("perfil_em_caixa") or f"{_n(v['b'])} × {_n(v['h'])}"

        def igual(x, y):
            if ci.perfil(x) or ci.perfil(y):
                return ci.perfil(x) == ci.perfil(y)
            return _num(x["b"], y["b"]) and _num(x["h"], y["h"])
        acao = _decide(b, t, a, igual)
        fora = (t.get("perfil") or {}).get("fora_do_catalogo")
        if acao == "conflito":
            self._conflito(onde, "seção (cm)", texto(a), texto(t))
        elif acao == "tqs" and (fora or a.get("perfil_em_caixa")):
            motivo = "o catálogo não tem esse perfil" if fora else "o perfil foi ao TQS como caixa de concreto"
            self.linhas.append(("Fica", f"{onde}: seção {texto(a)} → {texto(t)} no TQS; {motivo}, altere à mão"))
        elif acao == "tqs":
            depois = self._depois(a["id"])
            depois.perfil, depois.b, depois.h = ci.perfil(t), t["b"] / CM, t["h"] / CM
            self._muda(onde, "seção (cm)", texto(a), texto(t))

    def _aplicar_perfil(self, onde: str, ident: str, a: dict, pt: list, pa: list) -> None:
        """Perfil do TQS → `secoes_trecho` do original, trecho a trecho do eixo dele; a mudança de seção do TQS fora
        de um vértice do original fica para a mão."""
        depois = self._depois(ident)
        pts = a["pontos"]
        marcos = [0.0]
        for p0, p1 in zip(pts, pts[1:]):
            marcos.append(marcos[-1] + math.dist(p0, p1))
        if any(min(abs(s0 - m) for m in marcos) > TOL_CM for s0, *_ in pt[1:]):
            self.linhas.append(("Fica", f"{onde}: seção/DFS do TQS muda fora dos vértices da viga do Estructo "
                                        f"({_perfil_txt(pt)}); altere à mão"))
            return
        centro = solidos.deslocamento_do_centroide(depois.b, depois.alinhamento, depois.excentricidade)

        def excentricidade(largura_cm: float, exc_cm: float) -> float:     # D-2927: do EXC do TQS à do Estructo (m, à esquerda)
            return round(centro - exc_cm / CM - solidos.deslocamento_do_centroide(largura_cm / CM, depois.alinhamento), 6)
        inercias = {t["trecho"]: t["inercia"] for t in depois.secoes_trecho if t.get("inercia")}      # não vêm no perfil
        if len(pt) == 1:                     # o TQS deixou a viga com uma seção só
            _s, bb, hh, dd, ee = pt[0]
            if not _num(ee, 0.0):
                depois.excentricidade = excentricidade(bb, ee)
            depois.b, depois.h, depois.dfs = bb / CM, hh / CM, dd / CM
            depois.secoes_trecho = [{"trecho": i, "b": depois.b, "h": depois.h, "inercia": x} for i, x in sorted(inercias.items())]
            self._muda(onde, "seção/DFS por trecho", _perfil_txt(pa), _perfil_txt(pt))
            return
        geral = (depois.b * CM, depois.h * CM, depois.dfs * CM, 0.0)
        novas = []
        for i, (m0, m1) in enumerate(zip(marcos, marcos[1:])):
            bb, hh, dd, ee = _no_perfil(pt, (m0 + m1) / 2)
            if i in inercias or not all(_num(x, y) for x, y in zip((bb, hh, dd, ee), geral)):
                exc = excentricidade(bb, ee)
                novas.append({"trecho": i, "b": bb / CM, "h": hh / CM}
                             | ({"dfs": dd / CM} if not _num(dd, geral[2]) else {})
                             | ({"exc": exc} if not _num(exc * CM, depois.excentricidade * CM) else {})
                             | ({"inercia": inercias[i]} if i in inercias else {}))
        depois.secoes_trecho = novas
        self._muda(onde, "seção/DFS por trecho", _perfil_txt(pa), _perfil_txt(pt))

    def _aberturas(self, pb: dict, pt: dict, pa: dict) -> None:
        """PB.5: aberturas (shaft, furo em laje) pelo furo de laje do TQS (BURACO do LDF). Os furos do contorno das
        lajes também vão como furo do TQS e voltam como abertura: casados com eles, ficam no contorno da laje."""
        furos = [{"nome": f"furo de {lj['nome']}", "contorno": f, "_furo": True}
                 for lj in pb["lajes"] for f in lj.get("furos", ())]
        pares, apagadas, novas = _parear(pb.get("aberturas", []) + furos, pt.get("aberturas", []), _abertura_perto)
        atual = {x["id"]: x for x in pa.get("aberturas", [])}
        for b, t in pares:
            if b.get("_furo"):
                if not _contornos_iguais(b["contorno"], t["contorno"]):
                    self.linhas.append(("Fica", f"{pa['nome']}, {b['nome']}: furo mudou no TQS; altere o contorno da "
                                                "laje à mão"))
                continue
            x = atual.get(b.get("id"))
            if x is None:
                continue
            onde = f"{pa['nome']}, abertura {x['nome']}"
            acao = _decide(b["contorno"], t["contorno"], x["contorno"], _contornos_iguais)
            if acao == "conflito":
                self._conflito(onde, "contorno", f"{len(x['contorno'])} vértices", f"{len(t['contorno'])} vértices")
            elif acao == "tqs":
                self._depois(x["id"]).contorno = [(round(u / CM, 6), round(v / CM, 6)) for u, v in t["contorno"]]
                self._muda(onde, "contorno", f"{len(x['contorno'])} vértices", f"{len(t['contorno'])} vértices (do TQS)")
        for b in apagadas:
            if b.get("_furo"):
                self.linhas.append(("Fica", f"{pa['nome']}, {b['nome']}: furo não veio do TQS; confira e tire do "
                                            "contorno da laje à mão se ele saiu"))
            elif b.get("id") in atual:
                self._apagar(b, f"{pa['nome']}, abertura")
        pav = next(p for p in self.e.pavimentos if p.id == pa["id"])
        for t in novas:
            c = pg.centroide([tuple(q) for q in t["contorno"]])
            laje = next((lj for lj in pav.lajes if pg.ponto_no_poligono((c[0] / CM, c[1] / CM), lj.contorno)
                         != pg.FORA), None)
            if laje is None:
                self.linhas.append(("Fica", f"{pa['nome']}: furo de laje novo no TQS fora das lajes do Estructo; "
                                            "lance à mão"))
                continue
            nomes = {x.nome for x in pav.aberturas} | {e.objeto.nome for e in self.criados
                                                        if e.tipo == "Abertura" and e.pavimento_id == pav.id}
            k = 1
            while f"A{k}" in nomes:
                k += 1
            novo = cmd.el.Abertura(f"A{k}", laje_id=laje.id,
                                   contorno=[(round(u / CM, 6), round(v / CM, 6)) for u, v in t["contorno"]])
            ja = len([e for e in self.criados if e.tipo == "Abertura" and e.pavimento_id == pav.id])
            self.criados.append(cmd.Entrada(novo.id, "Abertura", pav.id, len(pav.aberturas) + ja, novo))
            self.linhas.append(("Cria", f"{pa['nome']}, abertura {novo.nome} na {laje.nome}: nova no TQS"))

    def _furos_viga(self, pb: dict, pt: dict, pa: dict) -> None:
        """PB.5b (D-1173): furos de viga lidos do modelo do TQS (`volta.json`). Pareados pelo centro em planta (a até a
        maior largura dos dois); mudança de posição, medidas ou profundidade vai ao original pela fusão de três vias,
        com a referência do furo do Estructo mantida; furo novo no TQS entra na viga do original que passa pelo ponto;
        furo que não voltou fica (sem perda: a montagem pode não ter criado o furo, ex.: no cruzamento de vigas)."""
        from estructo.tqs import volta as vt
        livres = list(pt.get("furos_viga", []))
        atual = {f["id"]: f for f in pa.get("furos_viga", [])}
        pav = next(p for p in self.e.pavimentos if p.id == pa["id"])
        for b in pb.get("furos_viga", []):
            perto = [t for t in livres if math.dist(b["centro"], t["centro"]) <= max(b["largura"], t["largura"])]
            a = atual.get(b.get("id"))
            if not perto:
                if a is not None:
                    self.linhas.append(("Fica", f"{pa['nome']}, furo {a['nome']} da viga {a['viga']}: não veio do TQS; "
                                                "confira e apague à mão se ele saiu"))
                continue
            t = min(perto, key=lambda x: math.dist(b["centro"], x["centro"]))
            livres.remove(t)
            if a is None:
                continue
            onde = f"{pa['nome']}, furo {a['nome']} da viga {a['viga']}"
            acao = _decide(b, t, a, _furos_iguais)
            if acao == "conflito":
                self._conflito(onde, "furo", _furo_txt(a), _furo_txt(t))
            elif acao == "tqs":
                obj = self._depois(a["id"])
                viga = next((v for v in pav.vigas if v.id == obj.viga_id), None)
                ach = vt._na_viga(self.alterados[viga.id].depois if viga is not None and viga.id in self.alterados
                                  else viga, (t["centro"][0] / CM, t["centro"][1] / CM)) if viga is not None else None
                if ach is None:
                    self.linhas.append(("Fica", f"{onde}: o furo do TQS saiu da viga do Estructo; altere à mão"))
                    continue
                self._furo_do_tqs(obj, t, ach[1])
                self._muda(onde, "furo", _furo_txt(a), _furo_txt(t))
        for t in livres:
            ponto = (t["centro"][0] / CM, t["centro"][1] / CM)
            achados = [(r[0], r[1], v) for v in pav.vigas if (r := vt._na_viga(v, ponto)) is not None
                       and r[0] <= v.b / 2 + vt.TOL_FURO_CM / CM]
            if not achados:
                self.linhas.append(("Fica", f"{pa['nome']}: furo de viga novo no TQS em ({_n(t['centro'][0])}; "
                                            f"{_n(t['centro'][1])}) fora das vigas do Estructo; lance à mão"))
                continue
            _d, pos, viga = min(achados, key=lambda r: r[0])
            nomes = {f.nome for f in pav.furos_viga} | {e.objeto.nome for e in self.criados
                                                        if e.tipo == "FuroViga" and e.pavimento_id == pav.id}
            k = 1
            while f"F{k}" in nomes:
                k += 1
            novo = cmd.el.FuroViga(f"F{k}", viga_id=viga.id, referencia="Topo")
            self._furo_do_tqs(novo, t, pos)
            ja = len([e for e in self.criados if e.tipo == "FuroViga" and e.pavimento_id == pav.id])
            self.criados.append(cmd.Entrada(novo.id, "FuroViga", pav.id, len(pav.furos_viga) + ja, novo))
            self.linhas.append(("Cria", f"{pa['nome']}, furo {novo.nome} na viga {viga.nome}: novo no TQS "
                                        f"({_furo_txt(t)})"))

    @staticmethod
    def _furo_do_tqs(obj, t: dict, posicao_m: float) -> None:
        """Medidas do furo do TQS (cm) no `FuroViga` (m), com a referência dele: a distância sai da profundidade a
        partir do topo do TQS e do h da viga no ponto (`FuroViga.profundidade_topo` ao contrário)."""
        obj.posicao = round(posicao_m, 6)
        obj.formato = t["formato"]
        obj.largura = round(t["largura"] / CM, 6)
        obj.altura = round(t["altura"] / CM, 6)
        topo, h, alt = t["topo"] / CM, t["h_viga"] / CM, obj.altura_efetiva()
        if obj.referencia == "Base":
            obj.distancia = round(h - topo - alt, 6)
        elif obj.referencia == "Eixo":
            obj.distancia = round(h / 2 - topo - alt / 2, 6)
        else:
            obj.distancia = round(topo, 6)

    def _eixo(self, onde: str, ident: str, pontos_tqs: list, linha: bool = True) -> None:
        """Eixo do TQS (centroide, cm) → linha lançada do Estructo (m), com o alinhamento e a excentricidade dela."""
        depois = self._depois(ident)
        novos = _sem_colineares([(x / CM, y / CM) for x, y in pontos_tqs])
        velhos = solidos.eixo_no_centroide(depois.pontos, depois.b, depois.alinhamento, depois.excentricidade)
        if math.dist(novos[-1], velhos[0]) + math.dist(novos[0], velhos[-1]) < \
                math.dist(novos[0], velhos[0]) + math.dist(novos[-1], velhos[-1]):
            novos = novos[::-1]                         # o TQS guardou a viga no outro sentido: fica o do Estructo
        if len(novos) != len(_sem_colineares(depois.pontos)) and (depois.secoes_trecho or any(
                c.trecho is not None for c in depois.cargas)):
            self.linhas.append(("Fica", f"{onde}: eixo com outro número de trechos no TQS e seção ou carga por trecho "
                                        "no Estructo; altere o eixo à mão"))
            return
        s = solidos.deslocamento_do_centroide(depois.b, depois.alinhamento, depois.excentricidade)
        depois.pontos = [tuple(round(c, 6) for c in p) for p in solidos.deslocar_polilinha(novos, -s)]
        if linha:
            self._muda(onde, "eixo", f"{len(velhos)} pontos", f"{len(novos)} pontos (do TQS)")

    def _lajes(self, pb: dict, pt: dict, pa: dict) -> None:
        pares, apagadas, novas = _parear(pb["lajes"], pt["lajes"], _laje_perto)
        atual = {lj["id"]: lj for lj in pa["lajes"]}
        for b, t in pares:
            a = atual.get(b.get("id"))
            if a is None:
                continue        # parte nova da laje dividida na ida (D-510): não existe no original
            onde = f"{pa['nome']}, {a['nome']}"
            for campo, rotulo in (("espessura", "espessura (cm)"), ("rebaixo", "rebaixo (cm)")):
                acao = _decide(b[campo], t[campo], a[campo], _num)
                if acao == "conflito":
                    self._conflito(onde, rotulo, _n(a[campo]), _n(t[campo]))
                elif acao == "tqs":
                    setattr(self._depois(a["id"]), campo, t[campo] / CM)
                    self._muda(onde, rotulo, _n(a[campo]), _n(t[campo]))
            self._nivel_auxiliar(onde, a["id"], b, t, a)
            self._cargas(onde, a["id"], b["cargas"], t["cargas"], a["cargas"], "tf/m²", lambda c: not c.regiao)
        for b in apagadas:
            if b.get("id") in atual:
                self._apagar(b, f"{pa['nome']}, laje")
        for t in novas:
            self._criar(pt, pa, t, "lajes", "Laje")

    def _criar(self, pt: dict, pa: dict, t: dict, lista: str, tipo: str) -> None:
        pav_m = next((p for p in self.montado.pavimentos if ci._chave(p.nome) == ci._chave(pt["nome"])), None)
        orig = next((x for x in getattr(pav_m, lista, ()) if ci._chave(x.nome) == ci._chave(t["nome"])), None)
        if orig is None:
            return
        novo = copy.deepcopy(orig)
        novo.id = cmd.el._novo_id()
        if tipo == "Viga":
            novo.apoios = []
        else:
            novo.vigas_contorno = []
        for c in novo.cargas:
            nome = next((k.nome for k in self.montado.casos_carga if k.id == c.caso), None) if c.caso else None
            c.caso = self.casos_por_nome.get(nome, "") if nome else ""
            if nome and not c.caso:
                self.linhas.append(("Fica", f"{pa['nome']}, {t['nome']}: carga do caso «{nome}», novo no TQS, entra no "
                                            f"caso padrão {c.natureza.lower()}; mude o caso à mão"))
        pav = next(p for p in self.e.pavimentos if p.id == pa["id"])
        ja = len([c for c in self.criados if c.tipo == tipo and c.pavimento_id == pav.id])
        self.criados.append(cmd.Entrada(novo.id, tipo, pav.id, len(getattr(pav, lista)) + ja, novo))
        self.linhas.append(("Cria", f"{pa['nome']}, {tipo.lower()} {t['nome']}: nova no TQS"))

    # PB.4b: viga alavanca e fundações
    def _alavanca(self, onde: str, ident: str, b: dict, t: dict, a: dict) -> None:
        for campo, attr, rotulo in (("b", "b", "b (cm)"), ("h", "h", "h (cm)"), ("dfs", "desnivel_topo", "DFS (cm)")):
            acao = _decide(b.get(campo, 0.0), t.get(campo, 0.0), a.get(campo, 0.0), _num)
            if acao == "conflito":
                self._conflito(onde, rotulo, _n(a[campo]), _n(t[campo]))
            elif acao == "tqs":
                setattr(self._depois(ident), attr, t[campo] / CM)
                self._muda(onde, rotulo, _n(a.get(campo, 0.0)), _n(t[campo]))

    def _do_montado(self, t: dict):
        tipo = "sapatas" if t["tipo"] == "sapata" else "blocos"
        return next((x for p in self.montado.pavimentos for x in getattr(p, tipo, ()) or () if x.id == t.get("id")),
                    None)

    def _no_quadro(self, t: dict, alvo) -> tuple[dict, Any]:
        """A fundação do TQS (`t`, do pacote do montado) refeita no sistema local do elemento `alvo` do Estructo: o
        bloco importado do LDF tem o giro escolhido para o arranjo do catálogo (`importar_ldf._blocos`), então a caixa,
        o espaçamento e as estacas só se comparam com os do original depois de levados ao mesmo sistema."""
        m = self._do_montado(t)
        if m is None:
            return t, None
        m = copy.deepcopy(m)

        def local(q):
            return ida._local(ida._planta_de(q, m.origem, m.angulo), alvo.origem, alvo.angulo)
        m.contorno = [tuple(round(c, 9) + 0.0 for c in local(q)) for q in m.contorno]
        if t["tipo"] == "bloco":
            m.estacas = [dataclasses.replace(e, **dict(zip("xy", (round(c, 9) + 0.0 for c in local((e.x, e.y))))))
                         for e in m.estacas]
        m.origem, m.angulo = alvo.origem, alvo.angulo
        pav = type("_Pav", (), {"nome": "", "sapatas": [m] if t["tipo"] == "sapata" else [],
                                "blocos": [m] if t["tipo"] == "bloco" else []})()
        refeito = ida._fundacoes(self.montado, pav, [])
        return (refeito[0] if refeito else t), m

    def _fundacoes(self, pb: dict, pt: dict, pa: dict) -> None:
        base, tqs = pb.get("fundacoes", []), pt.get("fundacoes", [])
        pares, apagadas, novas = _parear(base, tqs, _fundacao_perto)
        atual = {f["id"]: f for f in pa.get("fundacoes", [])}
        for b, t in pares:
            a = atual.get(b.get("id"))
            if a is None:
                continue
            onde = f"{pa['nome']}, {b['tipo']} {a['nome']}"
            if b["tipo"] != t["tipo"]:
                self.linhas.append(("Fica", f"{onde}: virou {t['tipo']} no TQS; troque à mão"))
                continue
            _tipo, _pav, alvo = self._objeto(a["id"])
            if alvo is None:
                continue
            giro = (t["angulo"] - b["angulo"] + 180.0) % 360.0 - 180.0
            if b["tipo"] == "sapata" and abs(giro) > 1e-3:
                # o importador põe a sapata no ângulo do LDF (o enviado): outro ângulo é giro feito no TQS
                self.linhas.append(("Fica", f"{onde}: girada {giro:g}° no TQS; gire à mão (base, topo e excentricidade "
                                            "ficam as do Estructo)"))
                continue
            t, m = self._no_quadro(t, alvo)
            if b["tipo"] == "sapata":
                self._sapata(onde, a["id"], b, t, a)
            else:
                self._bloco(onde, a["id"], b, t, a, m)
        apagadas_ids = {x.id for x in self.apagados}
        pav = next((p for p in self.e.pavimentos if p.id == pa["id"]), None)
        for b in apagadas:
            if b.get("id") not in atual:
                continue
            presas = [va.nome for va in getattr(pav, "vigas_alavanca", ()) or ()
                      if b["id"] in (va.sapata_divisa, va.equilibrio) and va.id not in apagadas_ids]
            if presas:
                self.linhas.append(("Fica", f"{pa['nome']}, {b['tipo']} {b['nome']}: não existe mais no TQS, mas a "
                                            f"viga alavanca {', '.join(presas)} depende dela; apague as duas à mão"))
                continue
            self._apagar(b, f"{pa['nome']}, {b['tipo']}")
        for t in novas:
            self._criar_fundacao(pa, t)

    def _campo(self, onde: str, rotulo: str, b, t, a, igual=_num, texto=_n):
        """Decide um campo; devolve o valor que fica (o do TQS se for aplicar, senão o atual) e se muda."""
        acao = _decide(b, t, a, igual)
        if acao == "conflito":
            self._conflito(onde, rotulo, texto(a), texto(t))
        elif acao == "tqs":
            self._muda(onde, rotulo, texto(a), texto(t))
            return t, True
        return a, False

    def _mover(self, onde: str, ident: str, b: dict, t: dict, a: dict) -> tuple[float, float]:
        """Posição: o centro do topo (o ponto de inserção no TQS) andou no TQS → a origem anda o mesmo tanto. Devolve
        o deslocamento aplicado (m, planta)."""
        centro, muda = self._campo(onde, "posição (cm)", tuple(b["centro"]), tuple(t["centro"]), tuple(a["centro"]),
                                   lambda p, q: math.dist(p, q) <= TOL_CM, ci._xy)
        if not muda:
            return (0.0, 0.0)
        d = self._depois(ident)
        dx, dy = (centro[0] - a["centro"][0]) / CM, (centro[1] - a["centro"][1]) / CM
        d.origem = (round(d.origem[0] + dx, 6), round(d.origem[1] + dy, 6))
        return (dx, dy)

    def _sapata(self, onde: str, ident: str, b: dict, t: dict, a: dict) -> None:
        dim, m_dim = self._campo(onde, "base (cm)", b["base"], t["base"], a["base"], _vetor, _dims)
        exc, m_exc = self._campo(onde, "excentricidade do topo (cm)", b["excentricidade"], t["excentricidade"],
                                 a["excentricidade"], _vetor, _dims)
        for campo, attr, rotulo in (("altura", "altura", "altura (cm)"), ("rodape", "altura_borda", "rodapé h0 (cm)"),
                                    ("dfs", "desnivel_topo", "DFS (cm)"), ("folga", "folga", "colarinho (cm)")):
            valor, muda = self._campo(onde, rotulo, b[campo], t[campo], a[campo])
            if muda:
                setattr(self._depois(ident), attr, round(valor / CM, 6))
        if m_dim or m_exc:
            # D-790 (T.10j): excentricidade = topo − centro da base, no sistema local; o topo é o dos pilares, que não
            # muda aqui: centro novo = centro atual + excentricidade atual − excentricidade que fica
            d = self._depois(ident)
            cx, cy = _centro_caixa(d.contorno)
            topo = (cx + a["excentricidade"][0] / CM, cy + a["excentricidade"][1] / CM)
            d.contorno = _retangulo((topo[0] - exc[0] / CM, topo[1] - exc[1] / CM), (dim[0] / CM, dim[1] / CM))
        self._mover(onde, ident, b, t, a)
        self._armadura_editada(onde, ident)

    def _bloco(self, onde: str, ident: str, b: dict, t: dict, a: dict, m) -> None:
        # a posição primeiro: as estacas do TQS (`m`) estão no sistema da origem antiga e já trazem o deslocamento
        dx, dy = self._mover(onde, ident, b, t, a)
        if m is not None and not ida._retangular(m.contorno):
            # rodada PB.4b (D-1171): o bloco triangular volta com o polígono chanfrado do próprio TQS (caixa 159 × 138
            # para 150 × 138 enviados); a caixa não se compara, o resto sim
            self.linhas.append(("Aviso", f"{onde}: contorno poligonal do TQS (bloco triangular); a caixa fica a do "
                                         "Estructo"))
            dim, m_dim = a["dim"], False
        else:
            dim, m_dim = self._campo(onde, "caixa (cm)", b["dim"], t["dim"], a["dim"], _vetor, _dims)
        for campo, attr, rotulo in (("altura", "altura", "altura (cm)"), ("dfs", "desnivel_topo", "DFS (cm)")):
            valor, muda = self._campo(onde, rotulo, b[campo], t[campo], a[campo])
            if muda:
                d = self._depois(ident)
                setattr(d, attr, round(valor / CM, 6))
                if campo == "altura" and d.altura_automatica:
                    d.altura_automatica = False         # a altura passa a ser a escolhida no TQS
        if m_dim:
            d = self._depois(ident)
            if ida._retangular(d.contorno):
                d.contorno = _retangulo(_centro_caixa(d.contorno), (dim[0] / CM, dim[1] / CM))
            else:
                self.linhas.append(("Fica", f"{onde}: contorno não retangular no Estructo; a caixa nova do TQS "
                                            f"({_dims(dim)} cm) vai à mão"))
        _, m_n = self._campo(onde, "estacas", b["estacas"], t["estacas"], a["estacas"], lambda x, y: x == y,
                             lambda v: f"{v:g}")
        diam, m_d = self._campo(onde, "diâmetro das estacas (cm)", b["diametro"], t["diametro"], a["diametro"])
        esp, m_e = self._campo(onde, "espaçamento entre eixos (cm)", _espacamento(b), _espacamento(t),
                               _espacamento(a))
        if m_n and m is not None:
            # outro número de estacas: o arranjo do catálogo que o importador escolheu no contorno do TQS, já no
            # sistema local do original; o que só o Estructo tem (comprimento, módulo, rigidezes) vem da 1ª estaca
            d = self._depois(ident)
            modelo = d.estacas[0] if d.estacas else None
            novas = []
            c, s_ = math.cos(d.angulo), math.sin(d.angulo)
            ox, oy = c * dx + s_ * dy, -s_ * dx + c * dy           # deslocamento da origem no sistema local
            for k, e in enumerate(m.estacas, 1):
                x, y = round(e.x - ox, 6) + 0.0, round(e.y - oy, 6) + 0.0
                nova = dataclasses.replace(modelo, id=f"E{k}", x=x, y=y, diametro=diam / CM) if modelo else \
                    dataclasses.replace(e, x=x, y=y, diametro=diam / CM)
                novas.append(nova)
            d.estacas, d.arranjo, d.espacamento_d = novas, m.arranjo, m.espacamento_d
            self.linhas.append(("Aviso", f"{onde}: estacas no arranjo «{m.arranjo}» do catálogo dentro da caixa do "
                                         "TQS; confira as posições"))
        elif m_d or m_e:
            d = self._depois(ident)
            velho = _espacamento(a)
            fator = esp / velho if m_e and velho > TOL_CM else 1.0
            cx = sum(e.x for e in d.estacas) / len(d.estacas)
            cy = sum(e.y for e in d.estacas) / len(d.estacas)
            d.estacas = [dataclasses.replace(e, x=round(cx + (e.x - cx) * fator, 6) + 0.0,
                                             y=round(cy + (e.y - cy) * fator, 6) + 0.0,
                                             diametro=diam / CM if m_d else e.diametro) for e in d.estacas]
            if d.espacamento_d:
                d.espacamento_d = round(esp / diam, 4)
        emb, m_emb = self._campo(onde, "embutimento das estacas (cm)", b["embutimento"], t["embutimento"],
                                 a["embutimento"])
        if m_emb:
            self._depois(ident).embutimento = round(emb / CM, 6)
        if t.get("comprimento"):            # D-1171: o LDF traz o comprimento (0 = não informado no TQS)
            comp, m_comp = self._campo(onde, "comprimento das estacas (cm)", b["comprimento"], t["comprimento"],
                                       a["comprimento"])
            if m_comp:
                d = self._depois(ident)
                d.estacas = [dataclasses.replace(e, comprimento=round(comp / CM, 6)) for e in d.estacas]
        if m_n or m_d or m_e or m_dim:
            d = self._depois(ident)
            x0, y0, x1, y1 = ida._caixa(d.contorno)
            folga = min(min(e.x - x0, x1 - e.x, e.y - y0, y1 - e.y) - e.diametro / 2 for e in d.estacas)
            if d.folga_borda is not None:
                d.folga_borda = round(folga, 4)
            if folga < -1e-6:
                self.linhas.append(("Aviso", f"{onde}: estaca fora do contorno depois da volta; confira"))
        self._armadura_editada(onde, ident)

    def _armadura_editada(self, onde: str, ident: str) -> None:
        if ident in self.alterados:
            d = self.alterados[ident].depois
            if getattr(d, "armadura_editor", None) or getattr(d, "armadura_tqs", None):
                self.linhas.append(("Aviso", f"{onde}: a armadura editada ou lida do TQS ficou como estava; confira "
                                             "com a forma nova"))

    def _criar_fundacao(self, pa: dict, t: dict) -> None:
        orig = self._do_montado(t)
        if orig is None:
            return
        tipo = "Sapata" if t["tipo"] == "sapata" else "BlocoEstacas"
        novo = copy.deepcopy(orig)
        novo.id = cmd.el._novo_id()
        nomes = {p.id: p.nome for p in self.montado.pilares}
        ids = {ci._chave(p.nome): p.id for p in self.e.pilares}
        chaves = [ci._chave(nomes.get(i, "")) for i in orig.pilares]
        novo.pilares = [ids[k] for k in chaves if k in ids]
        if len(novo.pilares) < len(chaves):
            self.linhas.append(("Aviso", f"{pa['nome']}, {t['tipo']} {t['nome']}: pilar novo no TQS fica sem a ligação "
                                         "com a fundação nova; ligue à mão depois de atualizar"))
        pav = next(p for p in self.e.pavimentos if p.id == pa["id"])
        lista = cmd.LISTAS[tipo]
        ja = len([c for c in self.criados if c.tipo == tipo and c.pavimento_id == pav.id])
        self.criados.append(cmd.Entrada(novo.id, tipo, pav.id, len(getattr(pav, lista)) + ja, novo))
        self.linhas.append(("Cria", f"{pa['nome']}, {t['tipo']} {t['nome']}: nova no TQS"))

    # critérios do edifício (fora do histórico)
    def criterios(self) -> list[tuple[str, Any]]:
        saida: list[tuple[str, Any]] = []
        eb, et, ea = self.base["edificio"], self.tqs["edificio"], self.atual["edificio"]
        for chave, campo, rotulo in (("fck_vigas_lajes", "fck", "fck de vigas e lajes (MPa)"),
                                     ("fck_pilares", "fck_pilares", "fck dos pilares (MPa)"),
                                     ("fck_fundacoes", "fck_fundacoes", "fck das fundações (MPa)"),
                                     ("caa", "caa", "CAA"), ("modelo_estrutural", "modelo_estrutural", "modelo")):
            acao = _decide(eb.get(chave), et.get(chave), ea.get(chave), lambda x, y: x == y)
            if acao == "conflito":
                self._conflito("edifício", rotulo, str(ea.get(chave)), str(et.get(chave)))
            elif acao == "tqs":
                saida.append((campo, et[chave]))
                self._muda("edifício", rotulo, str(ea.get(chave)), str(et[chave]))
        cob = dict(self.e.cobrimentos_usuario or {})
        for el in ida.ELEMENTOS_COBRIMENTO:
            b, t, a = (x.get("cobrimentos", {}).get(el) for x in (eb, et, ea))
            acao = _decide(b, t, a, lambda x, y: x is not None and y is not None and abs(x - y) <= 0.05)
            if acao == "conflito":
                self._conflito("edifício", f"cobrimento «{el}» (cm)", _n(a), _n(t))
            elif acao == "tqs":
                cob[el] = round(t * 10.0, 3)
                self._muda("edifício", f"cobrimento «{el}» (cm)", _n(a), _n(t))
        if cob != (self.e.cobrimentos_usuario or {}):
            saida.append(("cobrimentos_usuario", cob))
        vb = (self.base.get("analise") or {}).get("vento")
        vt, va = _vento(self.montado.vento), _vento(self.e.vento)
        acao = _decide(vb, vt, va, _mesmo_vento) if vb is not None else ""
        if acao == "conflito":
            self._conflito("edifício", "vento", "editado", "do TQS")
        elif acao == "tqs":
            saida.append(("vento", copy.deepcopy(self.montado.vento)))
            self._muda("edifício", "vento (V0, S1, S3, casos)", _n(va["v0"]), _n(vt["v0"]))
        nomes = {c.nome for c in self.e.casos_carga} | {c["nome"] for c in self.base.get("casos", ())}
        novos = [copy.deepcopy(c) for c in self.montado.casos_carga if c.nome not in nomes]
        if novos:
            saida.append(("casos_carga", list(self.e.casos_carga) + novos))
            self.linhas.append(("Cria", f"casos de carga novos no TQS: {', '.join(c.nome for c in novos)}"))
        return saida


def _vento(v) -> dict:
    return {"v0": v.v0, "s1": v.s1, "categoria": v.categoria, "classe": v.classe, "s3": v.s3,
            "excentricidade": v.excentricidade,
            "casos": [{"angulo": round(math.degrees(c.angulo), 6), "ca": c.ca, "cota_inicial": c.cota_inicial}
                      for c in v.casos]}


def _mesmo_vento(a: dict | None, b: dict | None) -> bool:
    if a is None or b is None:
        return a is b
    escalares = all(abs(float(a[k] or 0) - float(b[k] or 0)) <= 1e-6 for k in ("v0", "s1", "s3", "excentricidade"))
    casos = sorted((round(c["angulo"], 3), round(c["ca"], 4)) for c in a["casos"]) == \
        sorted((round(c["angulo"], 3), round(c["ca"], 4)) for c in b["casos"])
    return escalares and casos and a["categoria"] == b["categoria"] and a["classe"] == b["classe"]


def _sem_colineares(pontos) -> list[tuple[float, float]]:
    """Tira os vértices do meio de trechos alinhados (o TQS parte a viga nos nós dos cruzamentos)."""
    pts = [tuple(map(float, p)) for p in pontos]
    pts = [p for k, p in enumerate(pts) if k == 0 or math.dist(p, pts[k - 1]) > pg.TOL]
    saida = pts[:1]
    for k in range(1, len(pts) - 1):
        a, p, b = saida[-1], pts[k], pts[k + 1]
        # distância do vértice à reta dos vizinhos (o pacote arredonda em cm: folga de 1 mm, D-680)
        fora = abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) / max(math.dist(a, b), pg.TOL)
        if fora > TOL_COLINEAR:
            saida.append(p)
    return saida + pts[-1:] if len(pts) > 1 else saida


def planejar(original, base: dict, tqs: dict, montado, com_criterios: bool = False) -> Atualizacao:
    """A atualização do `original` pelo que o TQS mudou em relação à `base` (o `ida.json`). `tqs` é o
    `ida.pacote(montado)`; `montado` é o edifício lido do TQS (dá os elementos novos). `com_criterios`: o `volta.json`
    foi lido (sem ele, fck, CAA, cobrimentos e vento do `montado` são os padrões da importação, não os do TQS)."""
    if base.get("formato") != ida.FORMATO:
        raise ValueError(f"pacote de ida com formato {base.get('formato')!r}")
    ident = (base.get("edificio") or {}).get("id")
    if not ident:
        raise ValueError("o ida.json é anterior à PB.4 (sem os ids do Estructo); envie de novo ao TQS")
    if ident != original.id:
        raise ValueError(f"o ida.json é do edifício «{base['edificio'].get('nome')}», não deste")
    p = _Plano(original, base, tqs, montado)
    p.pilares()
    p.plantas()
    for pav in montado.pavimentos:
        for v in pav.vigas:
            if nome := getattr(v, "_perfil_tqs", ""):
                p.linhas.append(("Aviso", f"{v.nome} ({pav.nome}): o perfil {nome} do TQS não está no catálogo; se a viga é nova, entra "
                                          f"como {v.perfil}, troque o perfil dela"))
    criterios = p.criterios() if com_criterios else []
    if not com_criterios:
        p.linhas.append(("Aviso", "sem o volta.json do TQS: fck, CAA, cobrimentos, vento e casos não foram lidos "
                                  "(rode tools/tqs_ponte/ler_do_tqs.py)"))
    alterados = tuple(e for e in p.alterados.values() if e.antes != e.depois)
    from estructo.modelo.pre_moldado import nascer_no_local
    nascer_no_local(original, (c.objeto for c in p.criados))
    dif = cmd.Diferenca("Atualizar pelo TQS", original.id, criados=tuple(p.criados), alterados=alterados,
                        apagados=tuple(p.apagados))
    if dif.vazia and not criterios:
        p.linhas.insert(0, ("Resultado", "nada mudou no TQS em relação ao envio"))
    else:
        p.linhas.insert(0, ("Resultado", f"{len(alterados)} elemento(s) alterado(s), {len(p.criados)} criado(s), "
                                         f"{len(p.apagados)} apagado(s), {len(criterios)} critério(s) do edifício, "
                                         f"{p.conflitos} conflito(s)"))
    return Atualizacao(dif, p.linhas, criterios, p.conflitos)


def aplicar_criterios(original, criterios: list[tuple[str, Any]]) -> None:
    """Os critérios do edifício (fora do histórico, como os Dados do edifício)."""
    for campo, valor in criterios:
        setattr(original, campo, copy.deepcopy(valor))
        if campo == "caa":
            original.caa_nota_a = original.caa_nota_b = False
