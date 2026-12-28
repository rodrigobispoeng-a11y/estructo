"""MET.20r: a chapa de nó do contraventamento soldada na placa de base, para a conta da base levar a força da barra por onde ela passa (D-3558). Sem Qt.

A chapa é a que a prancha detalha (`nos_tipicos.completar`), refeita sobre a placa e os chumbadores do detalhe da ligação. As forças das barras saem do pórtico, na
mesma combinação dos esforços da base, que continuam a reação inteira do pé: a conta fica em `ligacao_tipos._no_na_base`.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.aco import chapa_de_no as cn
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco.materiais import aco as buscar_aco
from estructo.aplicacoes.bases_vizinhas import _eixos
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp

MESMA = 5.0                      # mm: a chapa que muda menos que isso continua valendo na conta
MESMA_DIRECAO = 0.01             # rad
PERTO_DA_DIRECAO = 0.06          # rad, entre o eixo da barra no modelo e o que a fabricação leva à placa de base
PASSO = 0.01                     # do arredondamento da arrumação, em m na altura e em cada direção
ACIMA_DO_PE = 1.0                # m, até onde a chapa de nó desce à placa de base (`nos_tipicos`)
NO_EIXO = 0.10                   # m, da ponta da barra ao eixo do pilar
EM_VOLTA = 1.0                   # m, das pontas das barras: o que pode receber ou apertar a chapa de nó
DIFERENTES = "os contraventamentos não chegam iguais a todos os nós, e a chapa de nó deles ficou fora da conta: atualize os esforços e, se continuar, separe os nós diferentes"


@dataclass
class NosDoDetalhe:
    nos: tuple[lt.NoNaBase, ...] = ()
    barras: dict[tuple, tuple[str, ...]] = field(default_factory=dict)               # peças do lugar → id das barras, na ordem de `nos`
    diferentes: bool = False


def _no_pe(edificio, x) -> list[tuple]:
    """[(barra, ponta no pé, a outra)] dos contraventamentos que chegam ao pé do pilar, ou logo acima dele."""
    o, saida = np.array(x.ponto, float), []
    for b in edificio.barras_metalicas:
        if b.funcao not in bm.PASSAM:
            continue
        for p, q in ((b.inicio, b.fim), (b.fim, b.inicio)):
            if math.dist(p[:2], o[:2]) <= NO_EIXO and -NO_EIXO <= p[2] - o[2] <= ACIMA_DO_PE:
                saida.append((b, np.array(p, float), np.array(q, float)))
                break
    return saida


def arrumacao(edificio, x) -> tuple:
    """O que os contraventamentos têm de igual nos pés que dividem o mesmo detalhe: perfil, altura e direção de cada um, nos eixos da base."""
    if x.no != lgp.BASE or not (barras := _no_pe(edificio, x)):
        return ()
    ex, ey = _eixos(x)
    saida = []
    for b, p, q in barras:
        d = (q - p) / np.linalg.norm(q - p)
        saida.append((b.perfil, round(p[2] - x.ponto[2], 2) + 0.0, *(round(float(c), 2) + 0.0 for c in (d[:2] @ ex, d[:2] @ ey, d[2]))))
    return tuple(sorted(saida))


def parecidas(a: tuple, b: tuple) -> bool:
    """As duas arrumações são a mesma, a menos do arredondamento: 5 mm no vão não podem separar os pés por caírem de lados diferentes dele."""
    faltam = list(b)
    for p in a:
        par = next((q for q in faltam if p[0] == q[0] and max(abs(c - d) for c, d in zip(p[1:], q[1:])) < 1.5 * PASSO), None)
        if par is None:
            return False
        faltam.remove(par)                           # não pela ordem: o arredondamento também a muda
    return not faltam


def _recorte(edificio, x, barras):
    """O edifício só com o que decide a chapa de nó do pé: o pilar, as barras dele, as que as cruzam e o que está perto das pontas delas."""
    from estructo.aco import fabricacao as fb
    das_trelicas = {b.id for _n, _t, bs in fb.das_trelicas(edificio) for _k, b in bs}
    minhas = [b for b, _p, _q in barras if b.id not in das_trelicas]
    pontas = np.array([p for b in minhas for p in (b.inicio, b.fim)], float).reshape(-1, 3)
    if not len(pontas):
        return None

    def perto(a, z, eixos: int = 3) -> bool:
        a, z = np.array(a, float)[:eixos], np.array(z, float)[:eixos]
        d, q = z - a, pontas[:, :eixos]
        t = np.clip((q - a) @ d / max(float(d @ d), 1e-12), 0.0, 1.0)
        return bool((np.linalg.norm(a + t[:, None] * d - q, axis=1) <= EM_VOLTA).any())
    novo = copy.copy(edificio)
    novo.pilares = [p for p in edificio.pilares if p.id == x.pecas[0] or perto((p.x, p.y), (p.x, p.y), 2)]
    novo.pavimentos = []
    for pav in edificio.pavimentos:
        outro = copy.copy(pav)
        outro.vigas = [v for v in pav.vigas if any(perto(a, b, 2) for a, b in zip(v.pontos, v.pontos[1:]))]
        novo.pavimentos.append(outro)
    novo.barras_metalicas = [b for b in edificio.barras_metalicas if b.id == x.pecas[0] or not (b.funcao in bm.PASSAM and b.id in das_trelicas)
                             and (perto(b.inicio, b.fim) or b.funcao in bm.PASSAM and any(_cruza(b, q) for q in minhas))]
    novo.chapas_metalicas = [c for c in edificio.chapas_metalicas if perto(c.origem, c.origem)]
    ids = {q.id for q in (*novo.pilares, *novo.barras_metalicas, *novo.chapas_metalicas, *(v for p in novo.pavimentos for v in p.vigas))}
    novo.ligacoes_metalicas = [m for m in edificio.ligacoes_metalicas if set(m.pecas) <= ids]
    return novo


def _cruza(a, b) -> bool:
    if a.id == b.id:
        return True
    p, q = np.array(a.inicio, float), np.array(b.inicio, float)
    d, e = np.array(a.fim) - p, np.array(b.fim) - q
    n = np.cross(d, e)
    return bool(np.linalg.norm(n) > 1e-6 and abs(float((q - p) @ n)) <= 0.05 * np.linalg.norm(n))


def do_lugar(projeto, edificio, x, p: lt.Parametros) -> tuple[tuple[lt.NoNaBase, ...], tuple[str, ...]]:
    """(as chapas de nó soldadas na placa de base `p` do pé `x`, os ids das barras delas, na mesma ordem)."""
    from estructo.aco import base_do_no as bn
    from estructo.aco import fabricacao as fb
    from estructo.aco import nos_tipicos as nt
    from estructo.aco import pecas_exatas as px
    if x.no != lgp.BASE or not (barras := _no_pe(edificio, x)) or (perto := _recorte(edificio, x, barras)) is None:
        return (), ()
    criterios = projeto.criterios
    ex, ey = _eixos(x)
    o = np.array(x.ponto, float)
    no_chao = lambda a, b: tuple(map(float, o[:2] + a / 1000 * ex + b / 1000 * ey))  # noqa: E731
    topo = float(o[2]) + (p.argamassa + p.t_chapa) / 1000
    base = gl.Base(topo, tuple(no_chao(i * p.placa_x / 2, j * p.placa_y / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))),
                   tuple(no_chao(*q) for q in p.furos.posicoes), p.furos.d, bn.acima_da_chapa(p.furos.d))
    aco = lambda perfil: fb._aco_do_perfil(edificio, criterios, perfil)  # noqa: E731, SLF001
    t = nt.completar(perto, fb.regras(edificio, criterios), frozenset(px.exatas(edificio)[0]), [], aco, {x.pecas[0]: base})
    feitas = [(f, no) for f in t.contraventamentos for no in f.nos if no.apoios[0][0] == x.pecas[0] and any(a[0] == gl.NA_BASE for a in no.apoios)]
    if bn.lancada(edificio, x.pecas[0]) is not None:          # MET.20v: as postas pelo projetista, soldadas na placa deste detalhe
        feitas += [(f, no) for m in perto.ligacoes_metalicas if m.tipo == lgm.NO and m.pecas[0] == x.pecas[0] and (f := bn.na_placa_do_detalhe(perto, m, base)) for no in f.nos
                   if any(a[0] == gl.NA_BASE for a in no.apoios)]
    nomes, perfis = {b.id: b.nome for b in edificio.barras_metalicas}, None
    saida, contadas = [], set()
    for f, no in feitas:
        perfis = perfis or _perfis(t.edificio)
        if (q := _uma(t.edificio, f, no, x, perfis, nomes, (o[:2], topo, ex, ey), lambda n: buscar_aco(aco(n)))) is not None:
            # a barra presa por duas chapas entra uma vez só na conta: a força dela é uma
            if novas := [(b, i) for b, i in zip(q[0].barras, q[1]) if i not in contadas]:
                contadas.update(i for _b, i in novas)
                saida.append((replace(q[0], barras=tuple(b for b, _i in novas)), tuple(i for _b, i in novas)))
    saida.sort(key=lambda q: [_ordem(b) for b in q[0].barras])
    um_so = len(saida) == 1
    return tuple(replace(n, nome=lt.NO_DO_PE if um_so else f"{lt.NO_DO_PE} {k}") for k, (n, _i) in enumerate(saida, 1)), tuple(i for _n, ids in saida for i in ids)


def _ordem(b: lt.BarraNaBase) -> tuple:
    """A mesma nos pés iguais, apesar dos arredondamentos."""
    return tuple(np.round(b.direcao, 2) + 0.0)


def _perfis(edificio) -> dict[str, str]:
    saida = {b.id: b.perfil for b in edificio.barras_metalicas}
    saida.update((v.id, v.perfil) for p in edificio.pavimentos for v in p.vigas)
    saida.update((p.id, p.lances[0].perfil) for p in edificio.pilares if p.lances)
    return saida


def _uma(edificio, feito, no, x, perfis, nomes, eixos, aco) -> tuple[lt.NoNaBase, tuple[str, ...]] | None:
    from estructo.aco import verificacao_chapas_de_no as vc
    c = feito.chapas[no.chave]
    contorno = tuple((1000 * a, 1000 * b) for a, b in c.contorno)
    onde = vc.apoios_da_chapa(no, contorno)
    if not {x.pecas[0], gl.NA_BASE} <= {i for i, _t in onde}:
        return None
    chapa = vc.da_conta(perfis, feito, no, contorno, onde)
    o, topo, ex, ey = eixos

    def na_base(a, b) -> tuple[float, float, float]:
        q = np.array(c.ponto(a / 1000, b / 1000), float)
        d = q[:2] - o
        return tuple(round(1000 * float(v), 2) + 0.0 for v in (d @ ex, d @ ey, q[2] - topo))
    barras = []
    for j, b in enumerate(no.barras, 1):
        ponta = vc.ponta_na_conta(b, perfis[b.ident], aco(perfis[b.ident]), chapa, feito.parafusos.get(f"PF{j}{no.chave[2:]}"))
        lados = cn._corte(chapa, ponta)  # noqa: SLF001
        if min(lados) <= 0:
            return None
        a, z = (np.array(na_base(*(k * np.array(b.direcao)))) for k in (0.0, 1000.0))
        d = (z - a) / np.linalg.norm(z - a)
        barras.append((lt.BarraNaBase(nomes[b.ident], na_base(*b.eixo), tuple(round(float(v), 6) + 0.0 for v in d), na_base(*b.inicio), tuple(round(v, 2) for v in lados),
                                       vista=_vista(edificio, feito, b, perfis[b.ident], eixos)), b.ident))
    barras.sort(key=lambda q: _ordem(q[0]))
    a = buscar_aco(c.aco)
    return lt.NoNaBase("", tuple(na_base(*q) for q in contorno), c.espessura, lm.Aco(a.nome, a.fy, a.fu), chapa.perna, tuple(b for b, _i in barras)), tuple(i for _b, i in barras)


def _vista(edificio, feito, b, perfil: str, eixos) -> lt.PontaNaVista | None:
    """Onde a ponta da barra fica no detalhe, já afastada para o lado da chapa em que ela encosta."""
    from estructo.geometria.pecas_de_aco import prismas
    o, topo, ex, ey = eixos
    corte = next((np.array(a, float) for i, a, _z, _n in feito.cortes if i == b.ident), None)
    peca = next(iter(prismas(edificio, {b.ident}, inteiras=True)), None)
    if corte is None or peca is None:
        return None
    a = corte + next((np.array(d, float) for i, _k, d in feito.desvios if i == b.ident), np.zeros(3))
    nos_eixos = lambda q: (float(q[:2] @ ex), float(q[:2] @ ey), float(q[2]))  # noqa: E731
    u, v = (tuple(round(c, 6) + 0.0 for c in nos_eixos(peca.R[:, k])) for k in (1, 2))
    return lt.PontaNaVista(perfil, tuple(round(1000 * c, 2) + 0.0 for c in nos_eixos(a - (*o, topo))), u, v, round(float(b.comprimento), 2))


def do_detalhe(projeto, edificio, dele, p: lt.Parametros) -> NosDoDetalhe:
    """As de um detalhe que vale para todos os lugares `dele`."""
    lidos = [(x, *do_lugar(projeto, edificio, x, p)) for x in dele]
    if not lidos or any(not iguais(lidos[0][1], nos) for _x, nos, _ids in lidos[1:]):
        return NosDoDetalhe(diferentes=bool(lidos))
    return NosDoDetalhe(lidos[0][1], {x.pecas: ids for x, _nos, ids in lidos})


def separados(projeto, edificio, dele, p: lt.Parametros) -> list[list]:
    """`dele` em grupos de chapas de nó iguais: a arrumação parecida ainda deixa a chapa mudar mais que `MESMA`, com vãos de poucos centímetros de diferença."""
    grupos: list[tuple[tuple, list]] = []
    for x in dele:
        nos = do_lugar(projeto, edificio, x, p)[0]
        meu = next((xs for outros, xs in grupos if iguais(outros, nos)), None)
        if meu is None:
            grupos.append((nos, [x]))
        else:
            meu.append(x)
    return [xs for _nos, xs in grupos]


def girar(entrada: dict) -> None:
    """A entrada da base nos eixos girados 180°: os esforços e as chapas de nó, com as forças delas (D-3759)."""
    vira = lambda v: (0.0 - v[0], 0.0 - v[1], v[2])  # noqa: E731
    nos = [replace(n, contorno=tuple(map(vira, n.contorno)), barras=tuple(sorted(
        (replace(b, eixo=vira(b.eixo), direcao=vira(b.direcao), inicio=vira(b.inicio), vista=b.vista and replace(b.vista, origem=vira(b.vista.origem), u=vira(b.vista.u), v=vira(b.vista.v)))
         for b in n.barras), key=_ordem))) for n in gd.ler(entrada).nos]
    guardar(entrada, sorted(nos, key=lambda n: [_ordem(b) for b in n.barras]))
    entrada["casos"] = {k: [v[0], 0.0 - v[1], 0.0 - v[2], v[3], 0.0 - v[4], 0.0 - v[5]] for k, v in entrada["casos"].items()}


def iguais(umas, outras) -> bool:
    return len(umas) == len(outras) and all(map(_igual, umas, outras))


def _igual(a: lt.NoNaBase, b: lt.NoNaBase) -> bool:
    from shapely.geometry import Polygon
    if (a.t, a.aco.nome, a.perna, len(a.barras)) != (b.t, b.aco.nome, b.perna, len(b.barras)):
        return False
    for x, y in zip(a.barras, b.barras):
        if math.dist(x.direcao, y.direcao) > MESMA_DIRECAO or max(math.dist(x.eixo, y.eixo), math.dist(x.inicio, y.inicio), math.dist(x.lados, y.lados)) > MESMA:
            return False
    e = _no_plano(a)
    if max(abs(float(np.cross((0, 0, 1), e) @ np.array(q)) - float(np.cross((0, 0, 1), e) @ np.array(a.contorno[0]))) for q in b.contorno) > MESMA:
        return False
    um, outro = (Polygon([(float(e @ np.array(q)), q[2]) for q in n.contorno]) for n in (a, b))
    na_placa = lambda n: [float(e @ np.array(q)) for q in n.contorno if abs(q[2]) < 1.0] or [0.0]  # noqa: E731
    if max(abs(min(na_placa(a)) - min(na_placa(b))), abs(max(na_placa(a)) - max(na_placa(b)))) > MESMA:       # a ponta fina que cresce sobre a placa mal muda a distância
        return False
    return um.hausdorff_distance(outro) <= MESMA


def _no_plano(n: lt.NoNaBase) -> np.ndarray:
    d = np.array(n.barras[0].direcao) * (1, 1, 0)
    return d / np.linalg.norm(d)


# --- as forças ----------------------------------------------------------------------------------------------------------
def forcas(nos) -> dict[str, tuple[float, ...]]:
    """caso → kN de cada barra, na ordem de `nos`."""
    barras = [b for n in nos for b in n.barras]
    return {k: tuple(b.forcas.get(k, 0.0) for b in barras) for k in dict.fromkeys(k for b in barras for k in b.forcas)}


def com_forcas(nos, das_barras: dict[str, tuple[float, ...]]) -> tuple[lt.NoNaBase, ...]:
    saida, j = [], 0
    for n in nos:
        barras = []
        for b in n.barras:
            barras.append(replace(b, forcas={k: float(v[j]) for k, v in das_barras.items()}))
            j += 1
        saida.append(replace(n, barras=tuple(barras)))
    return tuple(saida)


def por_na_entrada(entrada: dict, nos, a_que_sobra: bool = False) -> None:
    """Só mexe no que mudou, para o resultado continuar valendo. As forças guardadas ficam nas mesmas barras (`_pares`)."""
    antes = gd.ler(entrada).nos
    if not iguais(antes, nos):
        guardar(entrada, com_as_forcas_de(antes, nos, a_que_sobra))
    elif [(b.nome, b.vista) for b in _barras(antes)] != [(b.nome, b.vista) for b in _barras(nos)]:
        guardar(entrada, _com_as_barras(antes, [replace(a, nome=b.nome, vista=b.vista) for a, b in zip(_barras(antes), _barras(nos))]))


def com_os_nomes(nos, edificio, x) -> tuple[lt.NoNaBase, ...]:
    """`nos` com o nome que as barras têm agora no pé `x`: a de direção mais próxima, com a folga do eixo que a fabricação leva para cima da placa. Como estavam, se
    alguma não se acha ou duas seriam a mesma."""
    ex, ey = _eixos(x)
    no_pe = [(b.nome, (float(d[:2] @ ex), float(d[:2] @ ey), float(d[2]))) for b, p, q in _no_pe(edificio, x) for d in ((q - p) / np.linalg.norm(q - p),)]
    achadas = [min(((math.dist(d, b.direcao), nome) for nome, d in no_pe), default=(1.0, "")) for b in _barras(nos)]
    if any(longe > PERTO_DA_DIRECAO for longe, _nome in achadas) or len({nome for _longe, nome in achadas}) < len(achadas):
        return tuple(nos)
    return _com_as_barras(nos, [replace(b, nome=nome) for b, (_longe, nome) in zip(_barras(nos), achadas)])


def com_as_forcas_de(antes, nos, a_que_sobra: bool = False) -> tuple[lt.NoNaBase, ...]:
    """`nos` com a força que cada barra tinha em `antes`; a que não estava lá fica sem."""
    velhas = _barras(antes)
    return _com_as_barras(nos, [replace(b, forcas=dict(velhas[k].forcas) if k is not None else {}) for b, k in zip(_barras(nos), _pares(antes, nos, a_que_sobra))])


def _barras(nos) -> list[lt.BarraNaBase]:
    return [b for n in nos for b in n.barras]


def _com_as_barras(nos, barras: list) -> tuple[lt.NoNaBase, ...]:
    fila = iter(barras)
    return tuple(replace(n, barras=tuple(next(fila) for _b in n.barras)) for n in nos)


def _pares(antes, nos, a_que_sobra: bool = False) -> list[int | None]:
    """A posição em `antes` de cada barra de `nos`, ou None. A direção decide, porque a barra redesenhada pode ganhar o nome de outra. As que mudaram de direção
    ficam pelo nome; `a_que_sobra`: se só uma ficou sem par de cada lado, é a mesma, no nó que sai de um grupo. Sem certeza de qual é qual, nenhuma tem par."""
    umas, outras = _barras(antes), _barras(nos)
    livres, saida = list(range(len(umas))), []
    longe = lambda k, b: math.dist(umas[k].direcao, b.direcao)  # noqa: E731
    for b in outras:
        k = min(livres, key=lambda k: longe(k, b), default=None)
        if k is not None and longe(k, b) <= MESMA_DIRECAO:
            livres.remove(k)
        else:
            k = None
        saida.append(k)
    if None not in saida:
        return saida
    velhos, novos = [b.nome for b in umas], [b.nome for b in outras]
    if len(set(velhos)) == len(velhos) and len(set(novos)) == len(novos):
        if any(k is not None and velhos[k] != n and (n in velhos or velhos[k] in novos) for k, n in zip(saida, novos)):
            return [None] * len(outras)                                          # os nomes trocaram de barra: não dizem quem é a que mudou de direção
        sobram = [j for j, k in enumerate(saida) if k is None]
        pelo_nome = {j: velhos.index(novos[j]) for j in sobram if novos[j] in velhos}
        # em dúvida, se a barra está mais perto de outra que saiu, ou a que saiu está mais perto de outra nova
        if all(k == min(livres, key=lambda q: longe(q, outras[j])) and j == min(sobram, key=lambda i: longe(k, outras[i])) for j, k in pelo_nome.items()):
            for j, k in pelo_nome.items():
                saida[j] = k
                livres.remove(k)
        else:
            return saida
    if a_que_sobra and len(livres) == saida.count(None) == 1:
        saida[saida.index(None)] = livres[0]
    return saida


def forcas_de(uma: dict, outra: dict) -> dict[str, tuple[float, ...]]:
    """As da entrada `uma` nas barras da `outra`; vazio quando as barras não são as mesmas."""
    uns, outros = (gd.ler(q).nos if "nos" in q else () for q in (uma, outra))
    pares = _pares(uns, outros)
    if not uns or len(pares) != len(_barras(uns)) or None in pares:
        return {}
    return {k: tuple(v[i] for i in pares) for k, v in forcas(uns).items()}


def quantas_com_forca(nos) -> int:
    return sum(any(b.forcas.values()) for b in _barras(nos))


def com_forca(entrada: dict) -> list[lt.BarraNaBase]:
    """As barras com alguma força na conta."""
    return [b for b in _barras(gd.ler(entrada).nos) if any(b.forcas.values())] if "nos" in entrada else []


def mudaram_de_direcao(uma: dict, outra: dict) -> bool:
    """Alguma barra com força em `uma` chega à base por outro caminho em `outra`."""
    uns, outros = (gd.ler(q).nos if "nos" in q else () for q in (uma, outra))
    velhas = _barras(uns)
    return any(k is not None and any(velhas[k].forcas.values()) and math.dist(velhas[k].direcao, b.direcao) > MESMA_DIRECAO
               for b, k in zip(_barras(outros), _pares(uns, outros, a_que_sobra=True)))


def guardar(entrada: dict, nos) -> None:
    entrada.pop("nos", None)
    if nos:
        entrada["nos"] = gd.guardar(replace(gd.ler(entrada), nos=tuple(nos)))["nos"]


def mudou(projeto, edificio, x: lgp.LigacaoDeProjeto, lugares: dict) -> str:
    """A chapa de nó que não estava na conta ou mudou depois dela; vazio quando o resultado ainda serve."""
    if x.no != lgp.BASE:
        return ""
    from estructo.aplicacoes import ligacoes_do_portico as lp
    dele = [lp.na_ligacao(lugares, q) for q in x.lugares]
    if "nos" not in x.entrada and not any(_no_pe(edificio, q) for q in dele):
        return ""
    p = gd.ler(x.entrada)
    agora = do_detalhe(projeto, edificio, dele, p)
    if agora.diferentes:
        return DIFERENTES
    return "" if iguais(p.nos, agora.nos) else "a chapa de nó do contraventamento não está na conta ou mudou depois dela: atualize os esforços"
