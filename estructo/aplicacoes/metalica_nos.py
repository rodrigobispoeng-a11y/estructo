"""O nome dos nós da estrutura metálica (MET.28): os de mesma ligação têm o mesmo nome, e o detalhe diz quantas vezes ele se repete. Sem Qt.

Dois nós são iguais quando o apoio e as peças que chegam têm os mesmos perfis, no mesmo lugar e na mesma direção, e quando os parafusos e as
chapas em volta deles coincidem. O nó pode estar girado em planta. O espelhado leva o mesmo nome e é contado à parte (D-3240).
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from estructo.aplicacoes import metalica_cena as mc
from estructo.geometria import vista_de_solidos as vs
from estructo.geometria.guardados import Guardados
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import perfis_metalicos as pf

IGUAL = 4.5                      # mm: o mesmo lugar (a montagem do arquivo de fabricação arredonda até 3,5 mm)
EM_VOLTA = 170.0                 # mm em volta dos parafusos: enrijecedores e recortes do nó
BRACO = 150.0                    # mm: a direção da peça que chega, medida a esta distância do nó (4,5 mm dão 1,7°)
BEIRA = 110.0                    # mm: o que o lado da cabeça do parafuso muda no alcance de `EM_VOLTA`
MESMA_ESPESSURA = 0.6            # mm: a chapa de 1/2" ora é 12,5, ora 12,7
TRECHO_LONGO = 1000.0            # mm: do perfil dobrado, o trecho que dá a direção
PREFIXO = "DET. "


@dataclass(eq=False)
class Tipo:
    """Os nós de mesma ligação."""
    numero: int
    nos: list = field(default_factory=list)
    espelhados: int = 0

    @property
    def nome(self) -> str:
        return f"{PREFIXO}{self.numero:02d}"

    @property
    def quantidade(self) -> int:
        return len(self.nos)


@dataclass(eq=False)
class _Forma:
    no: mc.No
    chave: tuple                 # o que não depende da posição
    quadros: list                # [(x, y)] em planta, em que a comparação começa
    pontos: dict                 # {rótulo: (n, 4)}: x, y, z em mm da origem do nó, nos eixos do edifício, e a espessura da chapa na medida de `IGUAL`
    perto: dict                  # {rótulo: quais contam; os outros ficam na beira de `EM_VOLTA` e só servem de par}
    guardada: tuple | None = None            # MT.2h: a de `_FORMAS`, de que esta é


def _eixo_junto(v: mc.Peca, p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(direção, um ponto) do eixo da peça; da dobrada, do trecho junto de `p`."""
    perfis = [c for c in v.corpos if c.tipo == pd.PERFIL]
    if len(perfis) > 1:
        c = min(perfis, key=lambda c: float(np.linalg.norm(np.maximum(np.maximum(c.caixa[0] - p, p - c.caixa[1]), 0.0))))
        if max(c.caixa[1] - c.caixa[0]) > TRECHO_LONGO:
            ps = np.vstack(c.faces)
            return np.linalg.svd(ps - ps.mean(0), full_matrices=False)[2][0].copy(), ps.mean(0)
    return v.R[:, 0], sum(v.pontas) / 2


def direcao(v: mc.Peca, p: np.ndarray) -> np.ndarray:
    """Da peça que chega a `p`, para a outra ponta."""
    d, meio = _eixo_junto(v, p)
    return d if float((meio - p) @ d) > 0 else -d


@lru_cache(maxsize=1024)
def _vizinhos(lados: tuple) -> tuple[np.ndarray, np.ndarray]:
    """O vértice de antes e o de depois de cada um, nas faces em sequência."""
    inicios = np.repeat(np.cumsum((0, *lados[:-1])), lados)
    n, k = np.repeat(lados, lados), np.arange(sum(lados))
    return inicios + (k - inicios - 1) % n, inicios + (k - inicios + 1) % n


def _cantos(c) -> np.ndarray:
    """Os vértices do corpo, sem os que ficam no meio de uma aresta reta."""
    return c.da_geometria("_cantos", _contar_cantos)


def _contar_cantos(c) -> np.ndarray:
    if not c.faces:
        return np.zeros((0, 3))
    p = np.vstack(c.faces)
    antes, depois = _vizinhos(tuple(map(len, c.faces)))
    a, b = p - p[antes], p[depois] - p
    la, lb = np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1)
    fica = np.linalg.norm(vs.cruz(a, b), axis=1) > 0.02 * la * lb
    return np.unique(np.round(p[fica], 1), axis=0)


def _aco(c) -> str:
    return str(getattr(c.dados, "aco", "") or "")


def _area(f: list) -> float:
    """O dobro da área da face, ao quadrado."""
    (x0, y0, z0), *outros = f
    lados = [(x - x0, y - y0, z - z0) for x, y, z in outros]
    x = y = z = 0.0
    for (ax, ay, az), (bx, by, bz) in zip(lados, lados[1:]):
        x += ay * bz - az * by
        y += az * bx - ax * bz
        z += ax * by - ay * bx
    return x * x + y * y + z * z


def _espessura(c) -> float:
    """Entre as duas faces maiores; da chapa dobrada, a que o arquivo diz."""
    t, dita = c.da_geometria("_entre_as_maiores", _entre_as_maiores), float(getattr(c.dados, "espessura", 0.0) or 0.0)
    return dita if 0.0 < dita < t / 1.5 else t


def _entre_as_maiores(c) -> float:
    f = max(c.faces, key=lambda f: _area(f.tolist()))
    n = vs.normal(f)
    return float(np.ptp(np.vstack(c.faces) @ n))


def _da_peca(v: mc.Peca) -> tuple:
    return v.perfil, next((_aco(c) for c in v.corpos if c.tipo == pd.PERFIL), "")


def _com(q, espessura: float = 0.0) -> np.ndarray:
    q = np.asarray(q, float).reshape(-1, 3)
    return np.column_stack([q, np.full(len(q), espessura * IGUAL / MESMA_ESPESSURA)])


def _dos_parafusos(n: mc.No, q: np.ndarray) -> np.ndarray:
    """A distância de cada ponto ao parafuso mais perto."""
    d = np.full(len(q), np.inf)
    for b in n.parafusos:
        w = q - b.p
        ao = np.clip(w @ b.d, 0.0, b.mm)
        d = np.minimum(d, np.linalg.norm(w - ao[:, None] * b.d, axis=1))
    return d


def _origem(n: mc.No) -> np.ndarray:
    """O ponto do nó que não depende do lado da cabeça dos parafusos, que a montagem escolhe."""
    meio = np.mean([b.meio for b in n.parafusos], 0)
    if n.tipo in mc.DAS_BARRAS:
        return n.ponto
    if n.tipo == mc.EMENDA:                                  # no plano em que as duas se encostam
        faces = []
        for v in (n.apoio, *n.vigas):
            d = direcao(v, meio)
            perto = [c for c in v.corpos if float(np.linalg.norm(np.maximum(np.maximum(c.caixa[0] - meio, meio - c.caixa[1]), 0.0))) < EM_VOLTA]
            faces.append((d, min(float(((f - meio) @ d).min()) for c in perto or v.corpos for f in c.faces)))
        return meio + sum(d * x for d, x in faces) / len(faces)
    d, q = _eixo_junto(n.apoio, meio)
    if n.funcoes:
        return n.ponto
    if n.tipo == mc.NA_VIGA:                                 # onde o eixo da que chega cruza o da que apoia, em planta
        cruzes = []
        for v in n.vigas:
            e, r = _eixo_junto(v, meio)
            den = d[0] * e[1] - d[1] * e[0]
            if abs(den) > 0.1:
                cruzes.append(q + d * ((r - q)[0] * e[1] - (r - q)[1] * e[0]) / den)
        o = np.mean(cruzes, 0) if cruzes else q + d * float((meio - q) @ d)
        return np.array([o[0], o[1], n.apoio.topo])
    o = q + d * float((meio - q) @ d)
    return np.array([o[0], o[1], n.apoio.topo]) if n.tipo == mc.NO_POSTE else o


_FORMAS, _COMPARADAS = Guardados(1 << 12), Guardados(1 << 13)            # MT.2h


def _forma(n: mc.No) -> _Forma:
    """MT.2h: o nó em que nada mudou de um comando para o outro tem a forma guardada."""
    pecas = (n.apoio, *n.vigas)
    vivos = mc.moldes(pecas)
    if vivos is None:
        return _contar_forma(n)

    def do_parafuso(b) -> tuple:
        return type(b).__name__, b.nome, b.comprimento, b.classe, b.mm, b.p.tobytes(), b.d.tobytes()

    def da_peca(v: mc.Peca) -> tuple:
        return v.elemento, v.perfil, v.s0, v.s1, v.R.tobytes(), v.T.tobytes(), len(v.corpos), *(getattr(c.dados, "marca", "") for c in v.corpos)
    if any(isinstance(b, mc.SoldaDaBarra) for b in n.parafusos):
        return _contar_forma(n)
    chave = (n.tipo, n.funcao, n.ponto.tobytes(), n.de_outros, tuple(map(do_parafuso, n.parafusos)), tuple(map(do_parafuso, n.na_alma)),
             tuple(map(da_peca, pecas)), tuple(map(id, vivos)))

    def fazer() -> tuple:
        f = _contar_forma(n)
        return f.chave, f.quadros, f.pontos, f.perto
    guardada = _FORMAS(chave, fazer, vivos)
    return _Forma(n, *guardada, guardada)


def _contar_forma(n: mc.No) -> _Forma:
    pontos: dict[tuple, list] = defaultdict(list)
    meio = _origem(n)
    for b in n.todos:
        q = b.p - float((b.p - meio) @ b.d) * b.d            # o parafuso pelo eixo dele: o ponto mais perto da origem
        pontos["parafuso", b.nome, b.comprimento, b.classe].append(q)
        pontos["eixo do parafuso",] += [q + 50.0 * b.d, q - 50.0 * b.d]
    chegam = [n.apoio, *n.vigas] if n.tipo == mc.EMENDA else n.vigas
    dirs = [direcao(v, meio) for v in chegam]
    for v, d in zip(chegam, dirs):
        # a terça que passa pelo suporte sem emenda vai para os dois lados
        lados = (1, -1) if n.tipo == mc.TRAVEJAMENTO or n.tipo == mc.DE_TERCA and mc.da_ponta(v, meio) > mc.PERTO_DA_PONTA else (1,)
        pontos["chega", *_da_peca(v)] += [meio + BRACO * k * d for k in lados]
    ao_longo = n.eixo_do_apoio if n.tipo in mc.DAS_BARRAS else _eixo_junto(n.apoio, meio)[0]
    if n.tipo in (mc.NA_VIGA, *mc.DAS_BARRAS):
        pontos["apoio",] += [meio + BRACO * k * ao_longo for k in (1, -1)]
    pontos = {k: _com(v) for k, v in pontos.items()}
    perto = {k: np.ones(len(v), bool) for k, v in pontos.items()}
    alcance = EM_VOLTA + BEIRA
    lo = np.min([np.minimum(b.p, b.p + b.d * b.mm) for b in n.parafusos], 0) - alcance
    hi = np.max([np.maximum(b.p, b.p + b.d * b.mm) for b in n.parafusos], 0) + alcance
    em_volta: dict[tuple, list] = defaultdict(list)
    for p, corpos in ((n.apoio, n.do_apoio), *((v, v.corpos) for v in (*n.vigas, *n.soltas))):
        for c in corpos:
            if (c.caixa[1] < lo).any() or (c.caixa[0] > hi).any():
                continue
            if c.tipo == pd.CHAPA:
                em_volta["chapa", _aco(c)].append(_com(_cantos(c), _espessura(c)))
            elif n.tipo == mc.TRAVEJAMENTO:                  # a ponta da barra perto do primeiro não o faz outro
                continue
            elif p is n.apoio if n.tipo == mc.NO_POSTE else any(p is v for v in chegam):       # a ponta da peça, com os recortes
                if n.tipo != mc.NO_POSTE or _forma_do(p) != "TC":                 # o pilar redondo não tem lado
                    em_volta["ponta", *_da_peca(p)].append(_com(_cantos(c)))
    for k, v in em_volta.items():
        q = np.vstack(v)
        d = _dos_parafusos(n, q[:, :3])
        if (d < EM_VOLTA).any():
            pontos[k], perto[k] = q[d < alcance], d[d < alcance] < EM_VOLTA
    pontos = {k: v - np.append(meio, 0.0) for k, v in pontos.items()}
    quantos = tuple(sorted((k, len(v)) for k, v in pontos.items() if k[0] in ("parafuso", "chega")))
    apoio = "" if n.tipo == mc.EMENDA else (perfil_do_apoio(n), _aco(n.perfil_do_apoio)) if n.tipo in (mc.DE_BARRA, mc.DE_TERCA, mc.TRAVEJAMENTO) or n.em_tubo else "" if n.tipo == mc.CRUZAMENTO else _da_peca(n.apoio)
    if n.funcoes:                                            # AS.9u4: nos eixos do apoio, para a inclinação da água não separar ligações iguais
        pontos = {k: v @ _eixos(*n.no_apoio.T) for k, v in pontos.items()}
        return _Forma(n, (n.tipo, (*apoio, *(n.funcoes[p.elemento_id] for p in (n.apoio, *n.vigas))), quantos), [(np.eye(3)[0], np.eye(3)[1])], pontos, perto)
    if n.tipo == mc.TRAVEJAMENTO:                            # nos eixos da barra: a inclinação dela não muda o detalhe
        pontos = {k: v @ _eixos(*n.no_apoio.T) for k, v in pontos.items()}
        return _Forma(n, (n.tipo, apoio, quantos), [(np.eye(3)[0], np.eye(3)[1])], pontos, perto)
    return _Forma(n, (n.tipo, apoio, quantos), _quadros(n, dirs, ao_longo), pontos, perto)


def chave(n: mc.No) -> tuple:
    """O tipo do nó, os perfis e os parafusos, sem a posição."""
    return _forma(n).chave


def perfil_do_apoio(n: mc.No) -> str:
    return getattr(n.perfil_do_apoio.dados, "perfil", "") or n.apoio.perfil


def chapas(n: mc.No) -> tuple[list[list], list[list]]:
    """[[aço, espessura em mm]] das chapas em volta dos parafusos e das que ficam na beira de `EM_VOLTA`: estas, milímetros põem ou tiram."""
    dentro, beira = [], []
    for c in (c for corpos in (n.do_apoio, *(v.corpos for v in (n.soltas if n.tipo == mc.TRAVEJAMENTO else n.vigas))) for c in corpos if c.tipo == pd.CHAPA):
        d = _dos_parafusos(n, _cantos(c)).min(initial=np.inf)
        if d < EM_VOLTA + 2 * IGUAL:
            (dentro if d < EM_VOLTA - 2 * IGUAL else beira).append([_aco(c), round(_espessura(c), 1)])
    return sorted(dentro), sorted(beira)


def _forma_do(v: mc.Peca) -> str:
    try:
        return pf.perfil(v.perfil).forma
    except (KeyError, ValueError):                           # o perfil do arquivo que não está no catálogo
        return ""


def _quadros(n: mc.No, chegam, ao_longo) -> list:
    """Os eixos (x, y), em planta, que o nó pode ter. O tubo redondo não tem um lado próprio: valem os das peças que chegam."""
    z = np.array([0.0, 0.0, 1.0])
    if n.tipo == mc.DE_TERCA:                                # nos eixos do suporte: a inclinação da água e o lado da parede não mudam o nó
        fora = np.mean([b.meio for b in n.parafusos], 0) - n.ponto
        fora = np.cross(ao_longo, np.cross(fora, ao_longo))
        x, z = ao_longo, fora / np.linalg.norm(fora)
        t = chegam[0] - (chegam[0] @ z) * z - (chegam[0] @ x) * x                    # a folga entre o eixo da terça e o dos parafusos não o gira
        z = np.cross(x, t / np.linalg.norm(t))
        z *= math.copysign(1.0, float(z @ fora))
        return [(x, np.cross(z, x))]
    if n.tipo == mc.DE_BARRA and n.apoio.elemento == mc.fb.TRELICA:              # no plano da chapa: a inclinação da água não muda o nó
        z = n.parafusos[0].d * math.copysign(1.0, n.parafusos[0].d[2])
        x = ao_longo - float(ao_longo @ z) * z
        return [(x / np.linalg.norm(x), np.cross(z, x / np.linalg.norm(x)))]
    if n.tipo == mc.NO_PILAR or n.tipo == mc.DE_BARRA and n.apoio.elemento == pd.PILAR:
        forma = _forma_do(n.apoio)
        if forma == "TC":
            xs = chegam
        elif forma == "TR" and abs((p := pf.perfil(n.apoio.perfil)).b - p.h) < 0.1:
            xs = [n.apoio.R[:, 1], n.apoio.R[:, 2]]
        else:
            xs = [n.apoio.R[:, 1]]
    elif n.tipo == mc.NO_POSTE:
        xs = chegam[:1]
    else:                                                    # na emenda, qualquer das duas pode ser o apoio
        xs = chegam if n.tipo == mc.EMENDA else [ao_longo]
    saida = []
    for x in xs:
        x = np.array([x[0], x[1], 0.0])
        if (c := np.linalg.norm(x)) > 0.1:
            saida.append((x / c, np.cross(z, x / c)))
    return saida or [(np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]))]


def _mesmos(a: np.ndarray, de_a: np.ndarray, b: np.ndarray, de_b: np.ndarray) -> bool:
    """Cada ponto que conta, de um lado e do outro, tem o seu par."""
    d = np.abs(a[:, None] - b[None]).max(2) < IGUAL
    return bool(d.any(1)[de_a].all() and d.any(0)[de_b].all())


def _eixos(x, y, z) -> np.ndarray:
    M = np.eye(4)
    M[:3, :3] = np.column_stack([x, y, z])
    return M


def comparar(a: _Forma, b: _Forma) -> int:
    """1: a mesma ligação; -1: a espelhada; 0: outra."""
    if a.chave != b.chave:
        return 0
    if a.guardada is None or b.guardada is None:
        return _comparar(a, b)
    return _COMPARADAS((id(a.guardada), id(b.guardada)), lambda: _comparar(a, b), (a.guardada, b.guardada))


def _comparar(a: _Forma, b: _Forma) -> int:
    x, y = a.quadros[0]
    vazio, nenhum = np.zeros((0, 4)), np.zeros(0, bool)
    nomes = {**a.pontos, **b.pontos}
    meus = {k: v @ _eixos(x, y, np.cross(x, y)) for k, v in a.pontos.items()}
    for mao in (1, -1):
        for u, v in b.quadros:
            for s in (1.0, -1.0):
                M = _eixos(s * u, s * mao * v, np.cross(u, v))
                if all(_mesmos(meus.get(k, vazio), a.perto.get(k, nenhum), b.pontos.get(k, vazio) @ M, b.perto.get(k, nenhum)) for k in nomes):
                    return mao
    return 0


ORDEM = {mc.NO_PILAR: 0, mc.NO_POSTE: 1, mc.NA_VIGA: 2, mc.EMENDA: 3, mc.DE_BARRA: 4, mc.CRUZAMENTO: 5, mc.DE_TERCA: 6, mc.TRAVEJAMENTO: 7}


def _lugar(n: mc.No) -> tuple:
    return tuple(np.round(n.ponto[[2, 1, 0]], -1))


def tipos(nos, primeiro: int = 1) -> list[Tipo]:
    """Os nós com nome: os do pilar primeiro, depois os de viga; em cada um, o que mais se repete na frente. `primeiro`: o número de onde continua."""
    grupos: dict[tuple, list] = defaultdict(list)            # {chave: [[(forma, mão)]]}
    for n in sorted(nos, key=_lugar):                        # a ordem das peças do arquivo não muda o nó desenhado
        f = _forma(n)
        for g in grupos[f.chave]:
            if mao := comparar(g[0][0], f):
                g.append((f, mao))
                break
        else:
            grupos[f.chave].append([(f, 1)])
    lista = [g for gs in grupos.values() for g in gs]
    lista.sort(key=lambda g: (ORDEM[g[0][0].no.tipo], len(g[0][0].no.vigas), -len(g), g[0][0].no.apoio.perfil,
                              _lugar(g[0][0].no)))
    saida = []
    for k, g in enumerate(lista, primeiro):
        mao = Counter(m for _f, m in g)
        if mao[-1] > mao[1]:                                 # desenhado é o que mais se repete
            g.sort(key=lambda i: i[1])
        saida.append(Tipo(k, [f.no for f, _m in g], min(mao[1], mao[-1])))
    return saida


def juntos(nomes) -> str:
    """«DET. 20/29», dos nós que coincidem na vista."""
    return PREFIXO + "/".join(sorted((n.removeprefix(PREFIXO) for n in nomes), key=int))


def nomear(cena: mc.Cena, lista: list[Tipo]) -> None:
    """Guarda na cena o nome de cada nó, para as plantas e as elevações."""
    cena.nomes = {n.chave: t.nome for t in lista for n in t.nos}


def titulo(t: Tipo) -> tuple[str, str]:
    """«DET. 03 (20X)» e, se há espelhados, quantos são."""
    e = t.espelhados
    return f"{t.nome} ({t.quantidade}X)", f"SENDO {e} ESPELHADO{'S' if e > 1 else ''}" if e else ""


LIGACAO = {mc.NO_PILAR: "Viga em pilar", mc.NO_POSTE: "Pilar sob a viga", mc.NA_VIGA: "Viga em viga", mc.EMENDA: "Emenda de viga", mc.DE_BARRA: "Contraventamento",
           mc.CRUZAMENTO: "Cruzamento do X", mc.TRAVEJAMENTO: "Travejamento"}
LIGACAO_DO_VAO = "Contorno de vão"


def ligacao(n: mc.No) -> str:
    return LIGACAO_DO_VAO if n.funcoes else "Requadro do piso" if n.requadro else f"Suporte de {n.funcao.lower()}" if n.tipo == mc.DE_TERCA else LIGACAO[n.tipo]


def linhas_do_quadro(lista: list[Tipo]) -> list[list[str]]:
    """Nó, quantidade, espelhados, ligação, apoio, peças que chegam e parafusos de um nó."""
    def soma(itens) -> str:
        return " + ".join(f"{q}x {x}" if q > 1 else x for x, q in Counter(itens).items())
    saida = []
    for t in lista:
        n = t.nos[0]
        bs = Counter((b.nome, b.comprimento) for b in n.todos if not isinstance(b, mc.SoldaDaBarra))
        presos = " + ".join(f"{q}x ø{mc.em_polegadas(d)}x{mc.em_polegadas(c)}" for (d, c), q in sorted(bs.items()))
        saida.append([t.nome, str(t.quantidade), str(t.espelhados or "-"), ligacao(n), "Calço" if n.tipo == mc.CRUZAMENTO and not n.em_tubo else perfil_do_apoio(n), soma(v.perfil for v in n.vigas if v is not n.apoio) or "-",
                      presos or ("Solda de obra" if any(b.de_obra for b in n.parafusos) else "Solda de fábrica")])
    return saida
