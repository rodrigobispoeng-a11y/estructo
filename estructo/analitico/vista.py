"""K.5: vista analítica para o 3D (dado puro, sem Qt e sem VTK). docs/analise/MODELO-ANALITICO.md, seções 2.3 (eixos
locais), 5 (offsets), 6 (vínculos e diafragma) e 7 (grelha); PLANEJAMENTO: "a visualização analítica desliga o sólido
físico e mostra malha, eixos, vínculos e carregamentos".

Do `AnalysisSnapshot` (pórtico ou grelha de cada pavimento) sai a lista do que desenhar: traços das barras (pelo trecho
deformável, entre os offsets), trechos rígidos, nós, símbolos de vínculo, triedros dos eixos locais, setas das cargas e
as ligações do diafragma. A tela (estructo_ui/vista3d) só pinta. Nada aqui é resultado: a geometria ainda não foi
comparada com o TQS (K.7), e a vista mostra o aviso.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.analitico import contrato as ct

AVISO = "Modelo analítico: geometria ainda não validada (K.7)"
Vetor = tuple[float, float, float]


@dataclass(frozen=True)
class Traco:
    a: Vetor
    b: Vetor
    tipo: str                 # "pilar" | "viga" | "laje" | "rigido" | "elo"
    barra_id: str
    elemento_id: str


@dataclass(frozen=True)
class Marca:
    p: Vetor
    no_id: str
    mestre: bool = False
    elementos: frozenset = frozenset()      # os elementos que chegam no nó (barras, vínculos e cascas)


@dataclass(frozen=True)
class Apoio:
    p: Vetor
    tipo: str                 # "engaste" | "articulado" | "mola" | "apoio_z" | "outro"
    no_id: str
    elemento_id: str
    na_sapata: bool = False   # SE.3f: a mola de um nó da malha da sapata


@dataclass(frozen=True)
class Triedro:
    origem: Vetor
    x: Vetor
    y: Vetor
    z: Vetor
    barra_id: str


@dataclass(frozen=True)
class Seta:
    cauda: Vetor
    ponta: Vetor              # a ponta toca a barra (como no TQS)
    caso: str
    q: float                  # kN/m (barra) ou kN/m² (casca, S.7a), módulo
    barra_id: str             # a barra, ou a casca da carga de superfície


@dataclass(frozen=True)
class Painel:
    """S.7a: casca do muro integrado (quadrilátero na ordem dos nós da casca)."""
    vertices: tuple[Vetor, Vetor, Vetor, Vetor]
    tipo: str                 # "muro_fuste" | "muro_base"
    casca_id: str
    elemento_id: str


@dataclass(frozen=True)
class CenaAnalitica:
    tracos: tuple[Traco, ...] = ()
    marcas: tuple[Marca, ...] = ()
    apoios: tuple[Apoio, ...] = ()
    triedros: tuple[Triedro, ...] = ()
    setas: tuple[Seta, ...] = ()
    diafragma: tuple[tuple[Vetor, Vetor], ...] = ()
    casos: tuple[str, ...] = ()
    aviso: str = AVISO
    contagem: dict = field(default_factory=dict)
    paineis: tuple[Painel, ...] = ()          # S.7a: cascas do muro integrado


# --- vetores -----------------------------------------------------------------------------------------------------
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _soma(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _esc(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _vet(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return (0.0, 0.0, 0.0) if n == 0 else _esc(a, 1.0 / n)


def _limpo(a):
    return tuple(0.0 if abs(c) < 1e-12 else c for c in a)


# --- geometria da barra --------------------------------------------------------------------------------------------
def extremos(snap: ct.AnalysisSnapshot, barra: ct.BarraAnalitica) -> tuple[Vetor, Vetor]:
    """Pontas do trecho deformável: nó + vetor do offset (seção 5)."""
    ni, nj = snap.no(barra.no_i), snap.no(barra.no_j)
    oi, oj = snap.offset(barra.offset_i), snap.offset(barra.offset_j)
    a = (ni.x, ni.y, ni.z) if oi is None else _soma((ni.x, ni.y, ni.z), oi.vetor)
    b = (nj.x, nj.y, nj.z) if oj is None else _soma((nj.x, nj.y, nj.z), oj.vetor)
    return a, b


def _de_pilar(barra: ct.BarraAnalitica) -> bool:
    return any(o.motivo == "lance_pilar" for o in barra.origem)


def eixos_locais(barra: ct.BarraAnalitica, a: Vetor, b: Vetor) -> tuple[Vetor, Vetor, Vetor]:
    """Eixos locais (seção 2.3; ADR-0009, seção D): x de i para j pelo trecho deformável; em todas as barras o v_ref
    dá o z local (projetado no plano normal a x, Gram–Schmidt) e y = z × x. No pilar o gerador grava a direção de h,
    então y local fica na direção de b (D-92)."""
    x = _unit(_sub(b, a))
    if x == (0.0, 0.0, 0.0):
        return x, x, x
    v = barra.v_ref
    z = _unit(_sub(v, _esc(x, _dot(v, x))))                  # Gram–Schmidt
    y = _vet(z, x)
    return _limpo(x), _limpo(y), _limpo(z)


def tipo_do_traco(barra: ct.BarraAnalitica) -> str:
    if barra.tipo == "elo_rigido":
        return "bloco" if any(o.motivo in ("bloco", "sapata_canto") for o in barra.origem) else "elo"      # SE.7c: o bloco sobre estacas; SE.3f
    if barra.tipo == "estaca":
        return "estaca"
    if barra.tipo == "grelha_laje":
        return "laje"
    if barra.tipo == "grelha_viga":
        return "viga"
    return "pilar" if _de_pilar(barra) else "viga"


def tipo_do_apoio(v: ct.Vinculo) -> str:
    """Símbolo do vínculo: engaste (6 GL presos), articulado (3 translações presas, giros livres), mola (há mola ou
    regra de mola: G7, G11, P18), apoio_z (só UZ preso, sem mola), apoio_muro (S.7a: apoio no topo do muro não
    integrado, S.7e2), outro."""
    if any(o.motivo == "apoio_muro_isolado" for o in v.origem):
        return "apoio_muro"
    if v.molas or v.mola_regra is not None:
        return "mola"
    r = v.restricoes
    if all(r):
        return "engaste"
    if r[:3] == (True, True, True) and not any(r[3:]):
        return "articulado"
    if r == (False, False, True, False, False, False):
        return "apoio_z"
    return "outro"


# --- montagem ------------------------------------------------------------------------------------------------------
def montar(snapshots, *, caso: str | None = None, eixos: bool = True, comprimento_seta: float = 0.6,
           tamanho_triedro: float = 0.3) -> CenaAnalitica:
    """Cena analítica de um ou mais snapshots (o pórtico e as grelhas). Setas só do `caso` pedido (None = nenhum):
    uma por barra carregada, no meio do trecho deformável, com a ponta na barra, no sentido de q e com comprimento
    proporcional a |q| (a maior carga do caso mede `comprimento_seta`). Triedro no meio de cada barra deformável,
    com lado = min(tamanho_triedro, L/4).

    S.7a: as cascas do muro integrado viram painéis; a carga de superfície do caso (S.7c: empuxo e água pela pressão
    na normal +e3 da casca, peso do aterro e sobrecarga pelo q global) vira uma seta no centro da casca, com a
    resultante por área (média dos 4 nós da pressão, exata para a bilinear no centro, mais q), na escala das cargas de
    superfície do caso (kN/m², à parte das de barra, kN/m)."""
    tracos, marcas, apoios, triedros, setas, diafragma, paineis = [], [], [], [], [], [], []
    casos = set()
    cargas_do_caso, superficie_do_caso = [], []
    for s in snapshots:
        nos = {n.id: n for n in s.nos}
        mestres = {d.mestre for d in s.diafragmas}
        do_no: dict[str, set] = {}
        for peca, ids in (*((b, (b.no_i, b.no_j)) for b in s.barras), *((v, (v.no,)) for v in s.vinculos),
                          *((c, c.nos) for c in s.cascas)):
            if peca.origem:
                for i in ids:
                    do_no.setdefault(i, set()).add(peca.origem[0].elemento_id)
        for n in s.nos:
            marcas.append(Marca((n.x, n.y, n.z), n.id, n.id in mestres, frozenset(do_no.get(n.id, ()))))
        pontas = {}
        for b in s.barras:
            a, c = extremos(s, b)
            pontas[b.id] = (a, c)
            elem = b.origem[0].elemento_id if b.origem else ""
            tracos.append(Traco(a, c, tipo_do_traco(b), b.id, elem))
            for no_id, off_id, p in ((b.no_i, b.offset_i, a), (b.no_j, b.offset_j, c)):
                if off_id is not None:
                    n = nos[no_id]
                    tracos.append(Traco((n.x, n.y, n.z), p, "rigido", b.id, elem))
            if eixos and b.tipo != "elo_rigido":
                L = math.dist(a, c)
                if L > 0:
                    x, y, z = eixos_locais(b, a, c)
                    t = min(tamanho_triedro, L / 4)
                    m = _esc(_soma(a, c), 0.5)
                    triedros.append(Triedro(m, _esc(x, t), _esc(y, t), _esc(z, t), b.id))
        for v in s.vinculos:
            n = nos[v.no]
            apoios.append(Apoio((n.x, n.y, n.z), tipo_do_apoio(v), v.no, v.origem[0].elemento_id if v.origem else "",
                                any(o.motivo == "sapata" for o in v.origem)))
        for d in s.diafragmas:
            m = nos[d.mestre]
            for e in d.escravos:
                n = nos[e]
                diafragma.append(((m.x, m.y, m.z), (n.x, n.y, n.z)))
        cascas = {}
        for c in s.cascas:
            vs = tuple((nos[n].x, nos[n].y, nos[n].z) for n in c.nos)
            cascas[c.id] = vs
            paineis.append(Painel(vs, c.trabalho, c.id, c.origem[0].elemento_id if c.origem else ""))
        for g in s.cargas_de_superficie:
            casos.add(g.caso)
            if g.caso == caso and g.casca_id in cascas:
                vs = cascas[g.casca_id]
                e3 = _unit(_vet(_sub(vs[2], vs[0]), _sub(vs[3], vs[1])))
                v = _soma(_esc(e3, sum(g.pressao) / 4.0), g.q)
                centro = _esc(tuple(sum(p[k] for p in vs) for k in range(3)), 0.25)
                superficie_do_caso.append((v, centro, g.casca_id))
        for cn in s.cargas_nodais:
            casos.add(cn.caso)
        for carga in s.cargas:
            casos.add(carga.caso)
            if carga.caso == caso and carga.barra_id in pontas:
                cargas_do_caso.append((carga, pontas[carga.barra_id]))
    qmax = max((math.sqrt(_dot(c.q, c.q)) for c, _p in cargas_do_caso), default=0.0)
    for carga, (a, c) in cargas_do_caso:
        q = math.sqrt(_dot(carga.q, carga.q))
        if q == 0 or qmax == 0:
            continue
        comp = math.dist(a, c)
        tm = 0.5 if carga.trecho is None or comp <= 0 else (carga.trecho[0] + carga.trecho[1]) / (2 * comp)
        ponta = _soma(a, _esc(_sub(c, a), tm))           # S.3e: carga parcial com a seta no meio do trecho
        cauda = _sub(ponta, _esc(_unit(carga.q), comprimento_seta * q / qmax))
        setas.append(Seta(cauda, ponta, carga.caso, q, carga.barra_id))
    vmax = max((math.sqrt(_dot(v, v)) for v, _c, _i in superficie_do_caso), default=0.0)
    for v, centro, casca_id in superficie_do_caso:
        m = math.sqrt(_dot(v, v))
        if m > 0 and vmax > 0:
            setas.append(Seta(_sub(centro, _esc(_unit(v), comprimento_seta * m / vmax)), centro, caso, m, casca_id))
    contagem = {"nós": len(marcas), "barras": sum(1 for t in tracos if t.tipo != "rigido"),
                "vínculos": len(apoios), "cargas": len(setas)}
    if paineis:
        contagem["cascas"] = len(paineis)
    return CenaAnalitica(tuple(tracos), tuple(marcas), tuple(apoios), tuple(triedros), tuple(setas), tuple(diafragma),
                         tuple(sorted(casos)), AVISO, contagem, tuple(paineis))


@dataclass(frozen=True)
class Rotulo:
    p: Vetor
    texto: str
    tipo: str                 # "pilar" | "viga" | "laje"
    elemento_id: str


def rotulos(cena: CenaAnalitica, nomes: dict[str, str], tipos=("pilar", "viga", "laje"),
            ocultos=frozenset()) -> tuple[Rotulo, ...]:
    """K.5c (pedido de 12/11/2026 00h08): nome do elemento físico sobre as barras dele, para identificar. Um rótulo por
    elemento e nível: o pilar ganha um por lance (barras verticais agrupadas pela cota de baixo), a viga e a laje um
    por cota (todas as barras da laje da grelha dão um só). O rótulo vai no meio do traço cujo meio fica mais perto do
    meio médio do grupo, para cair sobre uma barra do elemento (e não no vazio de uma viga em L)."""
    grupos: dict[tuple, list[Traco]] = {}
    for t in cena.tracos:
        if t.tipo not in tipos or t.elemento_id in ocultos or t.elemento_id not in nomes:
            continue
        nivel = round(min(t.a[2], t.b[2]), 3) if t.tipo == "pilar" else round((t.a[2] + t.b[2]) / 2, 3)
        if t.tipo == "estaca":
            nivel = 0.0                       # um rótulo por estaca
        grupos.setdefault((t.tipo, t.elemento_id, nivel), []).append(t)
    saida = []
    for (tipo, elemento, _n), tracos in sorted(grupos.items()):
        meios = [_esc(_soma(t.a, t.b), 0.5) for t in tracos]
        medio = _esc(tuple(sum(m[k] for m in meios) for k in range(3)), 1.0 / len(meios))
        p = min(meios, key=lambda m: (_dot(_sub(m, medio), _sub(m, medio)), m))
        saida.append(Rotulo(p, nomes[elemento], tipo, elemento))
    return tuple(saida)


def modelos_do_edificio(edificio) -> list[tuple[str, str]]:
    """Os modelos que a vista oferece, como (rótulo, chave): o pórtico espacial (chave "") e a grelha de cada planta
    com vigas ou lajes (chave = id do pavimento), em ordem de cota. K.9a3: a grelha de cada nível auxiliar usado na
    planta vem logo depois, com a chave "<id do pavimento>#<nível>"."""
    from estructo.analitico import grelha
    modelos = [("Pórtico espacial", "")]
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        if pav.vigas or pav.lajes:
            modelos.append((f"Grelha • {pav.nome}", pav.id))
            for n in grelha.niveis_da_planta(edificio, pav.id)[1:]:
                modelos.append((f"Grelha • {pav.nome} • nível auxiliar {n}", f"{pav.id}#{n}"))
    return modelos


def chave_da_grelha(chave: str) -> tuple[str, int]:
    """K.9a3: (id do pavimento, nível) da chave da vista ("<id>" ou "<id>#<nível>")."""
    pav_id, _, nivel = chave.partition("#")
    if nivel and not nivel.isdigit():
        raise ValueError(f"chave de grelha inválida: {chave!r} (esperado \"<id>\" ou \"<id>#<nível>\")")
    return pav_id, int(nivel) if nivel else 0


def gerar_modelo(projeto, edificio, chave: str) -> ct.AnalysisSnapshot:
    """O snapshot com as cargas (K.4b2): pórtico (chave "") ou a grelha da planta na 1ª ocorrência (as repetições do
    tipo sem exceção compartilham a grelha, seção 7)."""
    from estructo.analitico import cargas, grelha, portico
    if not chave:
        return cargas.carregar_portico(projeto, edificio, portico.gerar(projeto, edificio))
    pav_id, nivel = chave_da_grelha(chave)
    return cargas.carregar_grelha(projeto, edificio, grelha.gerar(projeto, edificio, pav_id, nivel=nivel), pav_id)
