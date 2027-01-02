"""O IFC de fabricação revisado, lido por cima do edifício que saiu da revisão anterior dele (AS.2d, D-3970 a D-3973). Sem Qt.

O pilar, a viga e a barra que continuam no arquivo ficam com o id e o nome; por isso as marcas guardadas, os nomes dos detalhes típicos (DET., BASE), os
desenhos, as cargas e os grupos continuam deles. Uso: `encaixe` diz se o arquivo é outra revisão do edifício; `revisar` monta a revisão, com o
que mudou em cada marca; `Revisao.diferenca` dá o comando do domínio, que se desfaz com um Ctrl+Z.
"""
from __future__ import annotations

import ast
import copy
import math
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from itertools import count

import numpy as np

from estructo.aco import comparar_pecas as cp
from estructo.aco import pecas_exatas as px
from estructo.bim import leitura_aco_ifc as la
from estructo.bim import peso_das_chapas as pc
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_3d as c3
from estructo.modelo import marcas_fixas as mf
from estructo.modelo import pecas_detalhadas as pd

NO_LUGAR = 100.0                 # mm: o meio da peça nas duas revisões, para dizer que o arquivo é do mesmo edifício
DE_COTA = np.array([1.0, 1.0, 1 / 3])        # a obra que sobe até 30 cm é a mesma (`leitura_aco_ifc.NIVEL_QUE_ANDOU`)
MINIMO = 0.30                    # das peças no lugar: abaixo, é outra obra
MESMA_PONTA = 50.0               # mm: a peça que só mudou de comprimento tem uma das pontas aqui
MESMA_BARRA = 0.60               # m: a barra da peça de vários perfis, de uma revisão para a outra
NA_PONTA, QUASE_RETA = 0.005, 0.985      # m; e o cosseno de 10°: o nó no meio do perfil desvia a linha até 5°
COS_DA_DIRECAO = 0.9988          # 3°, entre a barra de antes e a de agora, a partir da ponta que não mudou
ANDOU = 2.0                      # mm: menos que isto é arredondamento do arquivo
NOVA, SAIU, MUDOU, OUTRA_MARCA, LUGAR = "Nova", "Saiu", "Mudou", "Outra marca", "Mudou de lugar"
ORDEM = (MUDOU, OUTRA_MARCA, LUGAR, NOVA, SAIU)


# --- as peças no lugar ----------------------------------------------------------------------------------------------------
@dataclass
class _Lugares:
    """Cada peça de aço do detalhamento, uma por lugar, com as pontas dela no edifício (mm)."""
    pecas: list = field(default_factory=list)
    lugares: list = field(default_factory=list)
    a: np.ndarray = None
    b: np.ndarray = None
    centros: np.ndarray = None   # a média dos cantos da peça inteira, que não depende do perfil que o arquivo dá por principal

    @property
    def meios(self) -> np.ndarray:
        return (self.a + self.b) / 2


def _lugares(d: pd.DetalhamentoMetalico) -> _Lugares:
    saida, a, b, centros = _Lugares(), [], [], []
    for p in d.pecas:
        if not p.partes or p.partes[0].tipo not in (pd.PERFIL, pd.CHAPA) or not p.partes[0].faces:
            continue
        pontos = np.array([q for f in p.partes[0].faces for q in f], float)
        lo, hi = pontos.min(0), pontos.max(0)
        meio, todos = (lo + hi) / 2, _cantos(p).mean(0)
        for x in p.lugares:
            R, T = np.column_stack([x.es, x.eu, x.ev]), np.array(x.origem, float)
            saida.pecas.append(p)
            saida.lugares.append(x)
            a.append(R @ (lo[0], meio[1], meio[2]) + T)
            b.append(R @ (hi[0], meio[1], meio[2]) + T)
            centros.append(R @ todos + T)
    saida.a, saida.b = np.array(a).reshape(-1, 3), np.array(b).reshape(-1, 3)
    saida.centros = np.array(centros).reshape(-1, 3)
    return saida


def _cantos(p: pd.PecaDetalhada) -> np.ndarray:
    return np.array([q for x in p.partes for f in x.faces for q in f], float)


def _no_mesmo_lugar(a: _Lugares, i: int, b: _Lugares, k: int) -> bool:
    """Os cantos e os furos das duas coincidem no edifício, seja qual for o eixo em que cada uma foi lida."""
    if np.linalg.norm(a.centros[i] - b.centros[k]) > ANDOU or Counter((x.nome, x.aco) for x in a.pecas[i].partes) != Counter((x.nome, x.aco) for x in b.pecas[k].partes):
        return False

    def no_edificio(p, x):
        R, T = np.column_stack([x.es, x.eu, x.ev]), np.array(x.origem, float)
        f = np.array([f[:7] for q in p.partes for f in q.furos], float).reshape(-1, 7)
        return _cantos(p) @ R.T + T, np.hstack([f[:, :3] @ R.T + T, f[:, 3:6] @ R.T, f[:, 6:]])
    (pa, fa), (pb, fb) = no_edificio(a.pecas[i], a.lugares[i]), no_edificio(b.pecas[k], b.lugares[k])
    return px._perto(pa, pb) and px._perto(pb, pa) and px.nos_mesmos_eixos(fa, fb)


def _tipo(p) -> str:
    return p.elemento if p.partes[0].tipo == pd.PERFIL else pd.CHAPA


def _outro_comprimento(antes: _Lugares, quais: list[int], agora: _Lugares, k: int, em_comum: float | None = None) -> list[tuple]:
    """AS.2s: das peças `quais` de antes, as que a peça `k` de agora pode ser com outro comprimento, por mais que mude: o mesmo perfil, ou a mesma marca, na
    mesma reta e uma por cima da outra, onde não cabem duas: em metade da mais curta ou em `em_comum` mm. (outro perfil, sem ponta em comum, mm entre as pontas mais longe e de lado, a peça de antes)"""
    q = agora.pecas[k]
    i = np.array([x for x in quais if _tipo(antes.pecas[x]) == _tipo(q) != pd.CHAPA and (antes.pecas[x].partes[0].nome == q.partes[0].nome or
                                                                                      antes.pecas[x].marca == q.marca)], int)
    if not len(i):
        return []
    a, b, c, d = antes.a[i], antes.b[i], np.broadcast_to(agora.a[k], (len(i), 3)), np.broadcast_to(agora.b[k], (len(i), 3))
    troca = (np.linalg.norm(d - c, axis=1) > np.linalg.norm(b - a, axis=1))[:, None]
    e, f, g, h = np.where(troca, c, a), np.where(troca, d, b), np.where(troca, a, c), np.where(troca, b, d)    # a mais comprida e a mais curta
    longo, curto = np.linalg.norm(f - e, axis=1), np.linalg.norm(h - g, axis=1)
    reta = (f - e) / np.maximum(longo, 1e-9)[:, None]
    onde = [np.sum((x - e) * reta, axis=1) for x in (g, h)]
    fora = np.maximum(*(np.linalg.norm(x - e - s[:, None] * reta, axis=1) for x, s in zip((g, h), onde)))
    comum = np.minimum(np.maximum(*onde), longo) - np.maximum(np.minimum(*onde), 0.0)
    pontas = [np.linalg.norm(x - y, axis=1) for x, y in ((e, g), (f, h), (e, h), (f, g))]
    perto, longe = np.minimum.reduce(pontas), np.minimum(np.maximum(*pontas[:2]), np.maximum(*pontas[2:]))
    return [(antes.pecas[i[n]].partes[0].nome != q.partes[0].nome, bool(perto[n] > NO_LUGAR), round(float(longe[n] + 100 * fora[n])), int(i[n]))        # o desvio de lado pesa: na barra dupla ele é que diz qual é
            for n in np.where((curto > 1.0) & (fora < MESMA_PONTA) & (comum >= (curto / 2 if em_comum is None else em_comum)))[0]]

def _tomadas(antes: _Lugares, quais: list[int], agora: _Lugares, k: int, pares: dict[int, int]) -> set[int]:
    """Das peças `quais` de antes, que encurtaram, as que têm no trecho perdido a peça `k` de agora, que não estava lá."""
    acha = {q for *_voto, q in _outro_comprimento(antes, quais, agora, k, NO_LUGAR)} - {pares.get(k)}
    ja = {q for *_voto, q in _outro_comprimento(antes, list(acha), antes, pares[k], NO_LUGAR)} if acha and k in pares else set()
    return acha - ja


def _pares(antes: _Lugares, agora: _Lugares) -> dict[int, int]:
    """{peça de agora: a mesma peça na revisão anterior}, a mais perto primeiro. A de mesma marca pode ter andado mais."""
    votos: list[tuple] = []
    for t in {_tipo(p) for p in agora.pecas}:
        i = np.array([k for k, p in enumerate(antes.pecas) if _tipo(p) == t], int)
        j = np.array([k for k, p in enumerate(agora.pecas) if _tipo(p) == t], int)
        if not len(i):
            continue
        marcas = np.array([antes.pecas[k].marca for k in i])
        for k in j:
            pontas = [np.linalg.norm(x[i] - y[k], axis=1) for x, y in ((antes.a, agora.a), (antes.b, agora.b), (antes.a, agora.b), (antes.b, agora.a))]
            direta, trocada = np.maximum(*pontas[:2]), np.maximum(*pontas[2:])
            longe = np.minimum(direta, trocada)
            comprimento = float(np.linalg.norm(agora.b[k] - agora.a[k]))
            mesma = marcas == agora.pecas[k].marca
            limite = np.where(mesma, min(1500.0, max(comprimento, 300.0)), min(600.0, max(comprimento / 2, 100.0)))
            presa = np.minimum.reduce(pontas) < MESMA_PONTA
            if presa.any():                              # mais curta ou mais comprida, na mesma reta
                e, f = agora.b[k] - agora.a[k], antes.b[i] - antes.a[i]
                cosseno = np.abs(f @ e) / np.maximum(np.linalg.norm(f, axis=1) * comprimento, 1e-9)
                limite = np.where(presa & (cosseno > 0.999), np.maximum(limite, comprimento / 2), limite)
            votos += [(round(float(longe[q])), not mesma[q], int(k), int(i[q])) for q in np.where(longe < limite)[0]]
    saida: dict[int, int] = {}
    usadas: set[int] = set()

    def casar(pares) -> None:
        for k, q in pares:
            if k not in saida and q not in usadas:
                saida[k] = q
                usadas.add(q)
    votos.sort()
    de, ate = (np.linalg.norm(x.b - x.a, axis=1) for x in (antes, agora))
    casar((k, q) for d, _outra, k, q in votos if d < MESMA_PONTA or abs(ate[k] - de[q]) < MESMA_PONTA)      # a de mesmo tamanho, no lugar ou que andou; depois a
    # que cresceu ou encurtou no lugar, e por fim a que mudou nas duas coisas
    soltas = [q for q in range(len(antes.pecas)) if q not in usadas]
    casar(x[-2:] for x in sorted((*voto, k, q) for k in range(len(agora.pecas)) if k not in saida for *voto, q in _outro_comprimento(antes, soltas, agora, k)))
    casar((k, q) for _d, _outra, k, q in votos)
    # a de vários perfis iguais (a viga dobrada, a escada), em que o arquivo novo começa por outro deles
    sobram = [q for q in range(len(antes.pecas)) if q not in usadas]
    for k in (k for k in range(len(agora.pecas)) if k not in saida):
        perto = [(float(np.linalg.norm(antes.centros[q] - agora.centros[k])), q) for q in sobram if _tipo(antes.pecas[q]) == _tipo(agora.pecas[k])
                 or _no_mesmo_lugar(antes, q, agora, k)]                         # a viga deitada, que passou a ser lida como barra (AS.2i)
        if perto and min(perto)[0] < NO_LUGAR:
            saida[k] = min(perto)[1]
            sobram.remove(saida[k])
    return saida


# --- o arquivo e o edifício -------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Encaixe:
    """Quanto do arquivo está no lugar do que o edifício já tem e o quanto o edifício andou no programa desde a leitura."""
    parte: float = 0.0
    angulo: float = 0.0
    dx: float = 0.0              # mm, depois do giro em volta da origem do arquivo
    dy: float = 0.0
    dz: float = 0.0              # o quanto o edifício já subiu inteiro (`DetalhamentoMetalico.subiu`)

    @property
    def mesmo(self) -> bool:
        return self.parte >= MINIMO


def _direcao(p, x) -> float:
    v = x.eu if p.elemento == pd.PILAR else x.es
    return math.atan2(v[1], v[0])


def _movimento(d: pd.DetalhamentoMetalico, crua: pd.DetalhamentoMetalico) -> tuple[float, float, float]:
    """(giro, dx, dy) que leva o arquivo ao edifício, pelo que a maioria das peças de mesma marca diz."""
    antes = defaultdict(list)
    for p in d.pecas:
        if p.marca and p.elemento in (pd.PILAR, pd.VIGA):
            antes[p.elemento, d.prefixo + p.marca] += [(_direcao(p, x), x.origem) for x in p.lugares]
    votos = defaultdict(list)
    for p in crua.pecas:
        velhas = antes.get((p.elemento, p.marca), ()) if p.marca else ()
        if len(velhas) * len(p.lugares) > 900:           # muitas iguais não dizem qual é qual
            continue
        for x in p.lugares:
            for t, o in velhas:
                g = (t - _direcao(p, x) + math.pi) % (2 * math.pi) - math.pi
                dx = o[0] - math.cos(g) * x.origem[0] + math.sin(g) * x.origem[1]
                dy = o[1] - math.sin(g) * x.origem[0] - math.cos(g) * x.origem[1]
                votos[round(math.degrees(g), 1) % 360, round(dx / 20), round(dy / 20)].append((g, dx, dy))
    if not votos:
        return 0.0, 0.0, 0.0
    melhor = max(votos.values(), key=len)
    parado = sum(len(v) for (g, dx, dy), v in votos.items() if g == 0.0 and abs(dx) <= 1 and abs(dy) <= 1)
    if len(melhor) < 2 or parado >= len(melhor) / 2:
        return 0.0, 0.0, 0.0
    return tuple(float(x) for x in np.median(np.array(melhor), axis=0))


def _mover(crua: la.EstruturaLida, e: Encaixe) -> la.EstruturaLida:
    if not (e.angulo or e.dx or e.dy or e.dz):
        return crua
    lida = la.copiar(crua)
    pd.girar(lida.detalhamento, (0.0, 0.0), e.angulo)
    pd.transladar(lida.detalhamento, e.dx / 1000, e.dy / 1000)
    for p in lida.detalhamento.pecas:
        for x in p.lugares:
            x.origem = (x.origem[0], x.origem[1], x.origem[2] + e.dz)
    for q in lida.detalhamento.parafusos:
        q.lugares = [(x[0], x[1], x[2] + e.dz, *x[3:]) for x in q.lugares]
    c, s = math.cos(e.angulo), math.sin(e.angulo)
    lida.vigas = [(a, b, m, [np.array([c * p[0] - s * p[1] + e.dx, s * p[0] + c * p[1] + e.dy, p[2] + e.dz]) for p in eixo]) for a, b, m, eixo in lida.vigas]
    lida.niveis = [(nome, z + e.dz) for nome, z in lida.niveis]
    return lida


def encaixe(edificio, crua: la.EstruturaLida) -> Encaixe:
    """`crua`: o que `leitura_aco_ifc.ler_sem_marcas` leu."""
    from scipy.spatial import cKDTree
    if not edificio.detalhamentos_metalicos:
        return Encaixe()
    d = edificio.detalhamentos_metalicos[0]
    e = Encaixe(0.0, *_movimento(d, crua.detalhamento), 1000 * d.subiu)
    antes, agora = _lugares(d).meios, _lugares(_mover(crua, e).detalhamento).meios
    if not len(antes) or not len(agora):
        return Encaixe()
    perto = cKDTree(antes * DE_COTA).query(agora * DE_COTA)[0] < NO_LUGAR
    return replace(e, parte=float(perto.mean()))


def candidato(edificios: Iterable, crua: la.EstruturaLida, ativo=None) -> tuple[object, Encaixe] | None:
    """(o edifício de que o arquivo é outra revisão, o encaixe): o ativo, se servir, ou o que mais se parece com ele."""
    todos = [(e, encaixe(e, crua)) for e in edificios if e.detalhamentos_metalicos]
    bons = [x for x in todos if x[1].mesmo]
    return max(bons, key=lambda x: (x[0] is ativo, x[1].parte), default=None)


# --- o que mudou ------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Mudanca:
    marca: str
    o_que: str
    peca: str                    # Pilar, Viga, Escada, Avulsa ou Chapa
    quantidade: int
    texto: str = ""


def _iguais_de_imediato(a: pd.PecaDetalhada, b: pd.PecaDetalhada) -> bool:
    """Número por número: o caso comum, em que o arquivo repete a peça."""
    def dados(p):
        return [(x.tipo, x.nome, x.aco, round(x.espessura, 1), [[tuple(q) for q in f] for f in x.faces], [tuple(f) for f in x.furos]) for x in p.partes]
    return len(a.partes) == len(b.partes) and dados(a) == dados(b)


class _Comparador:
    """Se a peça de uma revisão é a mesma da outra, e o que mudou."""

    def __init__(self) -> None:
        self.unicas, self.vistas = px._Unicas(), {}

    def __call__(self, a: pd.PecaDetalhada, b: pd.PecaDetalhada) -> str:
        """O que mudou; vazio se a peça é a mesma."""
        chave = (id(a), id(b))
        if chave not in self.vistas:
            self.vistas[chave] = "" if _iguais_de_imediato(a, b) else self._comparar(a, b)
        return self.vistas[chave]

    def _comparar(self, a, b) -> str:
        if pd.PERFIL not in (a.partes[0].tipo, b.partes[0].tipo):
            ca, cb = px.chapa(a.partes[0]), px.chapa(b.partes[0])
            return "" if px._mesma_chapa(ca, cb) else cp.resumo(cp.comparar(cp.ficha(ca, ""), cp.ficha(cb, "")))
        ga, gb = (self.unicas.geometria(px._sem_marcas(p)) for p in (a, b))
        if px._a_mesma(ga, gb):
            return ""
        fichas = [{"funcao": "", "peso": cp._dec(g.peso), "partes": cp._da_geometria(g)} for g in (ga, gb)]
        return cp.resumo(cp.comparar(*fichas))


def _das_pecas(pecas) -> dict[str, list]:
    """{marca: as formas} das chapas soldadas nas peças."""
    unicas = px._Unicas()
    for p in pecas:
        for x in p.partes[1:]:
            if x.tipo == pd.CHAPA and x.faces and x.marca:
                unicas(px.chapa(x))
    return unicas.vistas


def _mudancas(antes: _Lugares, agora: _Lugares, pares: dict[int, int], d_antes) -> list[Mudanca]:
    comparar, conta, textos = _Comparador(), Counter(), {}
    mudadas: dict[int, pd.PecaDetalhada] = {}

    def soma(marca, o_que, peca, texto="") -> None:
        conta[marca, o_que, peca] += 1
        if texto:
            textos.setdefault((marca, o_que, peca), []).append(texto)

    def nome(p) -> str:
        return p.elemento if p.partes[0].tipo == pd.PERFIL else pd.CHAPA
    for k, p in enumerate(agora.pecas):
        if k not in pares:
            mudadas[id(p)] = p
            soma(p.marca, NOVA, nome(p))
            continue
        q = antes.pecas[pares[k]]
        texto = comparar(q, p)
        if texto and _no_mesmo_lugar(antes, pares[k], agora, k):
            texto = ""
        if texto:
            mudadas[id(p)] = p
        if p.marca != q.marca:
            soma(p.marca, OUTRA_MARCA, nome(p), f"era {q.marca}" + (f"; {texto}" if texto else ""))
        elif texto:
            soma(p.marca, MUDOU, nome(p), texto)
        else:
            longe = np.linalg.norm(antes.centros[pares[k]] - agora.centros[k])
            if longe > ANDOU:
                soma(p.marca, LUGAR, nome(p), f"{longe:.0f} mm")
    ficaram = set(pares.values())
    for k, p in enumerate(antes.pecas):
        if k not in ficaram:
            soma(p.marca, SAIU, nome(p))
    antigas, novas = _das_pecas(d_antes.pecas), _das_pecas(mudadas.values())        # a chapa que muda está numa peça que mudou
    for marca, xs in novas.items():
        ys = antigas.get(marca, [])
        outras = [x for x in xs if ys and not any(px._mesma_chapa(x, y) for y in ys)]
        for x in outras:                                 # a mesma marca com outra forma
            y = min(ys, key=lambda y: (abs(y.t - x.t), abs(y.largura - x.largura) + abs(y.altura - x.altura)))
            soma(marca, MUDOU, pd.CHAPA, cp.resumo(cp.comparar(cp.ficha(y, ""), cp.ficha(x, ""))))
    saida = []
    for (marca, o_que, peca), n in conta.items():
        ts = list(dict.fromkeys(textos.get((marca, o_que, peca), ())))
        saida.append(Mudanca(marca, o_que, peca, n, "; ".join(ts[:2]) + (f" e mais {len(ts) - 2}" if len(ts) > 2 else "")))
    return sorted(saida, key=lambda m: (ORDEM.index(m.o_que), la._natural(m.marca)))


# --- a revisão --------------------------------------------------------------------------------------------------------------
@dataclass
class Revisao:
    edificio: object                                  # o do projeto, que ainda não mudou
    lida: object                                      # o edifício montado da revisão nova, já com os ids do que continua
    antes: pd.DetalhamentoMetalico
    depois: pd.DetalhamentoMetalico
    continuam: set[str]                               # os pilares, as vigas e as barras que estão nas duas revisões
    vencidos: set[str]                                # os que mudaram no programa depois da leitura anterior
    mudancas: list[Mudanca] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    iguais: int = 0                                   # peças que continuam como estavam
    do_arquivo: dict[str, str] = field(default_factory=dict)           # {id: a assinatura no arquivo novo}, com as cotas dele
    divididas: set[str] = field(default_factory=set)  # o arquivo novo traz mais de uma peça onde ela estava
    mantidos: set[str] = field(default_factory=set)   # mudados no programa e iguais nas duas revisões
    cotas_do_programa: bool = False                   # há pavimento com a cota mudada no programa
    tocadas: set[tuple[str, str]] = field(default_factory=set)         # (classe, marca) que mudaram de peças
    numerar: tuple = ()                               # as marcas a guardar antes, na obra com desenhos e sem numerar
    acertam: set[str] = field(default_factory=set)    # iguais no arquivo, lidos agora de outra forma: só o nível, o apoio e as alturas mudam
    refazem: set[str] = field(default_factory=set)    # os que continuam e saem do comando diferentes do que estão
    trocam: int = 0                                   # peças iguais que eram viga, ou nada, e agora são barra (ou o contrário)

    @property
    def muda(self) -> bool:
        return bool(self.mudancas or self.refazem or self.trocam) or self.niveis_mudam

    @property
    def niveis_mudam(self) -> bool:
        def deles(e):
            return [(p.id, p.nome, p.tipo, p.cota, p.pe_direito) for p in e.pavimentos]
        return deles(self.lida) != deles(self.edificio)

    def diferenca(self, criterios=()):
        """O comando que leva o edifício à revisão nova, com os pavimentos que mudam."""
        return _diferenca(self, criterios)


def _com_os_niveis(edificio, niveis):
    """Uma cópia do edifício com os pavimentos da revisão, ainda sem as peças novas."""
    copia = _copia_leve(edificio)
    daqui = {p.id: p for p in copia.pavimentos}
    for p in niveis:
        if p.id in daqui:
            q = daqui[p.id]
            q.nome, q.tipo, q.cota, q.pe_direito = p.nome, p.tipo, p.cota, p.pe_direito
        else:
            daqui[p.id] = replace(p, vigas=[])
    copia.pavimentos = [daqui[p.id] for p in niveis]
    return copia


def _copia_leve(edificio):
    """Cópia para planejar: os documentos e o detalhamento, que são grandes e não se mexem nela, são os mesmos objetos."""
    pesados = [edificio.documentos, edificio.detalhamentos_metalicos, *edificio.detalhamentos_metalicos]
    return copy.deepcopy(edificio, {id(x): x for x in pesados})


def _cotas_da_leitura(edificio, antes: pd.DetalhamentoMetalico) -> dict[str, float]:
    """{id do pavimento: a cota (m) dele quando o arquivo anterior foi lido}, pelas assinaturas dos pilares; sem elas, a de agora."""
    votos = defaultdict(Counter)
    for p in edificio.pilares:
        if p.id not in antes.assinaturas:
            continue
        *_lugar, nasce, lances = ast.literal_eval(antes.assinaturas[p.id])
        ids, cotas = [p.nasce_pavimento_id, *(x.pavimento_id for x in p.lances)], [nasce, *(c for c, _perfil in lances)]
        if len(ids) != len(cotas):                       # um pavimento criado depois no meio dele: valem o pé e o topo
            ids, cotas = [ids[0], ids[-1]], [cotas[0], cotas[-1]]
        for i, c in zip(ids, cotas):
            if c is not None:
                votos[i][c] += 1
    lidas = {p.id: votos[p.id].most_common(1)[0][0] for p in edificio.pavimentos if votos[p.id]}
    andou = [(p.cota, p.cota - lidas[p.id]) for p in edificio.pavimentos if p.id in lidas]
    for p in edificio.pavimentos:                        # o que nenhum pilar diz anda como o mais perto dele
        if p.id not in lidas:
            lidas[p.id] = round(p.cota - (min(andou, key=lambda x: abs(x[0] - p.cota))[1] if andou else 0.0), 3)
    return lidas


def _subido(d: pd.DetalhamentoMetalico, dz: float) -> pd.DetalhamentoMetalico:
    """O detalhamento com as peças e as assinaturas `dz` (m) acima: o edifício inteiro mudou de cota no programa."""
    if not dz:
        return d
    def sobe(texto: str) -> str:
        x = ast.literal_eval(texto)
        if x[0] == pd.BARRA:
            return repr((*x[:2], *((*p[:2], round(p[2] + dz, 3)) for p in x[2:4]), *x[4:]))
        if len(x) == 6:
            return repr((*x[:4], round(x[4] + dz, 3), [(round(c + dz, 3), perfil) for c, perfil in x[5]]))
        return repr((*x[:2], round(x[2] + dz, 3), x[3], *(round(z + dz, 3) for z in x[4:])))
    pecas = [replace(p, lugares=[replace(x, origem=(x.origem[0], x.origem[1], x.origem[2] + 1000 * dz)) for x in p.lugares]) for p in d.pecas]
    return replace(d, pecas=pecas, assinaturas={i: sobe(t) for i, t in d.assinaturas.items()})


def _sem_os_niveis(texto: str, cotas: dict[str, float], pavimento: str = "") -> str:
    """A assinatura pelo pavimento e não pela cota: o nível que nasce no meio do pilar, ou que sobe com a viga, não muda a peça."""
    x = ast.literal_eval(texto)
    if x[0] == pd.BARRA:                                 # a barra não é de pavimento nenhum
        return texto

    def nivel(c):
        return next((i for i, z in cotas.items() if c is not None and abs(z - c) < 0.0011), c)
    if len(x) != 6:
        return repr((x[0], x[1], pavimento, round(x[2] - cotas.get(pavimento, 0.0), 3), x[3], *(round(z - cotas.get(pavimento, 0.0), 3) for z in x[4:])))
    perfis = [perfil for k, (_c, perfil) in enumerate(x[5]) if k == 0 or perfil != x[5][k - 1][1]]
    return repr((x[0], x[1], round(math.cos(x[2]), 3), round(math.sin(x[2]), 3), x[3], nivel(x[4]), nivel(x[5][-1][0]) if x[5] else None, perfis))


def _tocadas(antes: _Lugares, agora: _Lugares, pares: dict[int, int], mudancas: list[Mudanca]) -> set[tuple[str, str]]:
    """(classe, marca) de peça e de chapa que mudou, trocou de peças ou tem outra quantidade: o desenho dela ficou para trás."""
    def quantas(x: _Lugares) -> Counter:
        conta = Counter()
        for p in x.pecas:                                # uma vez por lugar
            conta[mf.CHAPA if p.partes[0].tipo == pd.CHAPA else mf.PECA, p.marca] += 1
            for q in p.partes:
                if q.marca and not (q is p.partes[0] and q.marca == p.marca):
                    conta[mf.CHAPA if q.tipo == pd.CHAPA else mf.PECA, q.marca] += 1
        return conta
    a, b = quantas(antes), quantas(agora)
    saida = {k for k in a | b if a[k] != b[k]} | {(mf.CHAPA if m.peca == pd.CHAPA else mf.PECA, m.marca) for m in mudancas if m.o_que in (MUDOU, OUTRA_MARCA)}
    for k, q in pares.items():
        if agora.pecas[k].marca != antes.pecas[q].marca:
            saida.add((mf.CHAPA if antes.pecas[q].partes[0].tipo == pd.CHAPA else mf.PECA, antes.pecas[q].marca))
    return saida


def revisar(edificio, crua: la.EstruturaLida, onde: Encaixe | None = None, criterios=()) -> Revisao:
    """A revisão do edifício pelo arquivo novo. Nada muda nele até `diferenca`."""
    original = edificio.detalhamentos_metalicos[0]
    cotas = _cotas_da_leitura(edificio, original)
    andou = {round(p.cota - cotas[p.id], 3) for p in edificio.pavimentos}
    dz = andou.pop() if len(andou) == 1 else 0.0         # todos iguais: o edifício subiu inteiro e o detalhe vai junto
    cotas = {i: c + dz for i, c in cotas.items()}
    antes = _subido(original, dz)
    numerar = _numerar_antes(edificio, criterios)
    guardada = numerar[0].objeto if numerar else mf.da(edificio)
    do_programa = [m for m in guardada.marcas if m.classe in (mf.PECA, mf.PERFIL, mf.CHAPA)] if guardada is not None else []
    onde = onde or encaixe(edificio, crua)
    lida = la.dar_marcas(_mover(crua, onde), original, {m.marca for m in do_programa})
    niveis = sorted((replace(p, cota=round(cotas[p.id], 3)) for p in edificio.pavimentos), key=lambda p: p.cota)
    novo, avisos = la.montar(lida, edificio.nome, nivel=dz, niveis=niveis)
    depois = novo.detalhamentos_metalicos[0]
    velhas, novas = _lugares(antes), _lugares(depois)
    pares = _pares(velhas, novas)
    trocas = _trocas(edificio, novo, antes, velhas, novas, pares)
    for x in pd.elementos(novo).values():
        x.id = trocas.get(x.id, x.id)
    dos_pilares = {p.id: p for p in edificio.pilares}
    for x in novo.pilares:
        if x.id in dos_pilares:                          # o mesmo ângulo, sem a volta inteira que o giro no programa soma
            x.angulo += 2 * math.pi * round((dos_pilares[x.id].angulo - x.angulo) / (2 * math.pi))
    das_vigas = {v.id: v for p in edificio.pavimentos for v in p.vigas}
    for x in (v for p in novo.pavimentos for v in p.vigas):
        era = das_vigas.get(x.id)                        # o arquivo novo pode dar a viga a partir da outra ponta
        if era is not None and math.dist(era.pontos[0], x.pontos[-1]) + math.dist(era.pontos[-1], x.pontos[0]) < math.dist(era.pontos[0], x.pontos[0]) + \
                math.dist(era.pontos[-1], x.pontos[-1]):
            x.pontos = x.pontos[::-1]
            if x.dfs_fim is not None:
                x.dfs, x.dfs_fim = x.dfs_fim, x.dfs
    for x in novas.lugares:
        x.elemento_id, *outros = [trocas.get(i, i) for i in x.elementos] or [""]
        x.outros = tuple(outros)
    depois.peso_das_chapas = {trocas.get(i, i): x for i, x in depois.peso_das_chapas.items()}
    if (da_leitura := pc.aviso(depois, depois.peso_das_chapas)) in avisos:                       # fala de todas as barras; a revisão tem o aviso dela
        avisos.remove(da_leitura)
    das_barras = {b.id: b for b in edificio.barras_metalicas}
    for k, x in enumerate(novo.barras_metalicas):        # ... e a barra também: o sentido é o da leitura anterior, de que se mede tudo o que é dela
        era = ast.literal_eval(antes.assinaturas.get(x.id, "()"))
        if x.id in das_barras and era and era[0] == pd.BARRA and _ao_contrario(x, *era[2:4]):
            _virar(novo, k, das_barras[x.id])
    depois.id, depois.nome, depois.revisao, depois.subiu = antes.id, antes.nome, antes.revisao, round(original.subiu + dz, 3)
    mudancas = _mudancas(velhas, novas, pares, antes)
    r = Revisao(edificio, novo, antes, depois, set(trocas.values()), pd.vencidos(edificio, antes), mudancas, avisos)
    r.iguais = len(novas.pecas) - sum(m.quantidade for m in mudancas if m.o_que != SAIU and not (m.peca == pd.CHAPA and m.o_que == MUDOU))
    r.numerar, r.tocadas = numerar, _tocadas(velhas, novas, pares, mudancas)
    novos, aqui = _elementos(novo), _elementos(edificio)
    r.do_arquivo = {i: pd.assinatura(novo, x) for i, (_p, x) in novos.items()}
    no_arquivo = {p.id: p.cota for p in novo.pavimentos}
    for i in r.continuam & r.vencidos & set(aqui):
        if _mesmo_lugar(_sem_os_niveis(antes.assinaturas[i], cotas, aqui[i][0]), _sem_os_niveis(r.do_arquivo[i], no_arquivo, novos[i][0])):
            r.mantidos.add(i)
    for k, q, i in ((k, q, i) for k, q in pares.items() for i in novas.lugares[k].elementos):       # mudado no programa e igual no arquivo: só a leitura mudou
        if i in aqui and i in r.vencidos and i in r.continuam - r.mantidos and _no_mesmo_lugar(velhas, q, novas, k):
            r.acertam.add(i)
            era, atual = (ast.literal_eval(_sem_os_niveis(t, cs, aqui[i][0])) for t, cs in (
                (antes.assinaturas[i], cotas), (pd.assinatura(edificio, aqui[i][1]), {p.id: p.cota for p in edificio.pavimentos})))
            if era[0] == pd.BARRA:                       # a linha e a posição são dele; só o perfil ou o giro, a barra segue a linha nova com eles
                if (*era[2:4], era[5]) != (*atual[2:4], atual[5]):
                    r.mantidos.add(i)
            elif era[5:7] != atual[5:7] if len(era) == 8 else (era[3], *era[5:]) != (atual[3], *atual[5:]):
                r.mantidos.add(i)                        # o nível ou a altura é o que o usuário mudou: fica o dele
    for k, x in enumerate(novo.barras_metalicas):        # a que o usuário mudou e volta a ser a do arquivo segue o sentido que tem no programa
        era = das_barras.get(x.id)
        if era is not None and x.id in r.vencidos - r.mantidos and _ao_contrario(x, era.inicio, era.fim) and _virar(novo, k, era):
            novos[x.id] = ("", novo.barras_metalicas[k])
            r.do_arquivo[x.id] = pd.assinatura(novo, novo.barras_metalicas[k])
    for k, q in pares.items():
        ids, era = set(novas.lugares[k].elementos), velhas.lugares[q].elementos
        if ids and not ids & r.continuam:
            if era and not set(era) & set(aqui):         # apagada no programa quando era de outro tipo
                r.continuam |= ids
            else:
                r.trocam += 1
    _cotas_do_programa(r, cotas)
    _apoios(r, dos_pilares)
    r.refazem = {i for i in r.continuam & set(aqui) - r.mantidos if aqui[i][0] != novos[i][0] or not _fica(r, aqui[i][1], novos[i][1])}
    r.refazem |= {i for i in r.mantidos if (era := dos_pilares.get(i)) and era.nasce_pavimento_id == novos[i][1].nasce_pavimento_id
                  and era.nasce_em != novos[i][1].nasce_em}
    _avisar(r, do_programa, aqui)
    _registrar_o_peso(r, aqui, [x.lugar.elementos for x in lida.barras if any(c.solta and len(c.apoios) > 1 for c in x.chapas)])
    _avisar_do_peso(r, aqui)
    curtas = [q for k, q in pares.items() if np.linalg.norm(novas.b[k] - novas.a[k]) < np.linalg.norm(velhas.b[q] - velhas.a[q]) - MESMA_PONTA
              and any(i in r.refazem and _carregado(r, aqui[i][1]) for i in velhas.lugares[q].elementos)]
    r.divididas = {i for k in range(len(novas.pecas)) for q in _tomadas(velhas, curtas, novas, k, pares) for i in velhas.lugares[q].elementos}
    _avisar_das_cargas_fora(r, aqui, novos)
    return r


def _ao_contrario(b: bm.BarraMetalica, inicio, fim) -> bool:
    """A barra vai no sentido contrário ao da linha de `inicio` a `fim`."""
    return sum((q - p) * (f - i) for p, q, i, f in zip(b.inicio, b.fim, inicio, fim)) < 0.0


def _virar(novo, k: int, era: bm.BarraMetalica) -> bool:
    """AS.2q: a barra `k` do arquivo novo passa a começar na ponta em que `era` começa, com o perfil e o peso das chapas no mesmo lugar. A cantoneira de
    abas desiguais só cabe num dos sentidos e fica como veio: aí são as cargas do usuário que trocam de ponta (`_refazer_as_barras`)."""
    b, d = novo.barras_metalicas[k], novo.detalhamentos_metalicos[0]
    if not bm.tem_espelho(b.perfil):
        return False
    b = novo.barras_metalicas[k] = bm.da_outra_ponta(b)
    b.angulo += 2 * math.pi * round((era.angulo - b.angulo) / (2 * math.pi))
    if b.id in d.peso_das_chapas:
        d.peso_das_chapas[b.id] = pc.da_outra_ponta(d.peso_das_chapas[b.id], b.comprimento)
    return True


def _troca_de_ponta(r: Revisao, era: bm.BarraMetalica, nova: bm.BarraMetalica) -> bool:
    return era.id in r.refazem and _ao_contrario(nova, era.inicio, era.fim)


def _nos_eixos_da_nova(r: Revisao, cargas: list, era: bm.BarraMetalica, nova: bm.BarraMetalica) -> list:
    """As cargas do usuário na barra que troca de ponta, com a distância à ponta de onde se mediam, ou de perfil, que pode deixar a seção virada de 180°."""
    troca = _troca_de_ponta(r, era, nova)
    if not troca and (era.id not in r.refazem or era.id in r.acertam or era.perfil == nova.perfil):
        return cargas
    n = nova.comprimento
    if troca:                                            # o que passa do fim ficaria antes do começo
        cargas = [q for c in cargas for q in _ate_o_fim(c, n, era.comprimento)]
    return c3.nos_eixos_novos(cargas, *(bm.eixos_locais(b.inicio, b.fim, b.angulo) for b in (era, nova)), n if troca else None)


def _ate_o_fim(c: c3.CargaNaBarra, n: float, era: float) -> list:
    """A carga na barra de comprimento `n`, que tinha `era`: a concentrada além do fim vai à ponta e a distribuída se corta nela."""
    if c.tipo == c3.UNIFORME:
        return [c]
    if c.tipo in c3.PONTUAIS:
        return [replace(c, inicio=min(c.inicio, n))]
    if c.inicio < n - 1e-3 and max(c.fim or 0.0, c.pico or 0.0) <= n:
        return [c]
    partes = c3.recortar([replace(c, fim=max(era, c.inicio) if c.fim is None else c.fim)], 0.0, n, math.inf)
    return [q for q in partes if q.fim - q.inicio >= 1e-3]


def _apoios(r: Revisao, dos_pilares: dict) -> None:
    """O «Nasce em» do pilar que não muda de nível fica como está enquanto valer; o que deixou de valer é o do arquivo novo (D-3977)."""
    from estructo.modelo import consistencia_planta as ct
    from estructo.modelo import elementos as el
    solo, _viga, laje, _pilar = el.APOIOS_PILAR
    for x in r.lida.pilares:
        era = dos_pilares.get(x.id)
        if era is None or era.nasce_pavimento_id != x.nasce_pavimento_id or era.nasce_em == x.nasce_em:
            continue
        do_arquivo, x.nasce_em = x.nasce_em, era.nasce_em
        if era.nasce_em == solo:
            vale = era.altura_fundacao is not None
        else:                                            # a laje e o que o usuário lançou embaixo não estão no arquivo
            vale = ct.apoio_do_pilar(r.edificio, era) if era.nasce_em == laje or do_arquivo == solo else ct.apoio_do_pilar(r.lida, x)
        if not vale:
            x.nasce_em = do_arquivo


def _fica(r: Revisao, era, novo) -> bool:
    """O elemento do edifício já é o do arquivo novo."""
    return era.id not in r.vencidos and _mesmo_lugar(pd.assinatura(r.edificio, era), pd.assinatura(r.lida, novo)) and \
        getattr(era, "nasce_em", "") == getattr(novo, "nasce_em", "")


def _cotas_do_programa(r: Revisao, cotas: dict[str, float]) -> None:
    """O pavimento que o usuário mudou de cota fica como ele deixou; se o arquivo também o moveu, anda o mesmo tanto."""
    daqui = {p.id: p for p in r.edificio.pavimentos}
    desvio = {i: round(p.cota - cotas[i], 3) for i, p in daqui.items() if abs(p.cota - cotas[i]) > 0.0005}
    if not desvio:
        return
    r.cotas_do_programa = True
    for p in r.lida.pavimentos:
        p.cota = round(p.cota + desvio.get(p.id, 0.0), 3)
    r.lida.pavimentos.sort(key=lambda p: p.cota)
    embaixo_era = {p.id: q for q, p in zip([None, *r.edificio.pavimentos], r.edificio.pavimentos)}
    for q, p in zip([None, *r.lida.pavimentos], r.lida.pavimentos):
        era, sob = daqui.get(p.id), embaixo_era.get(p.id)
        if era is not None and era.cota == p.cota and (q and (q.id, q.cota)) == (sob and (sob.id, sob.cota)):
            p.pe_direito = era.pe_direito
        elif q is not None:
            p.pe_direito = round(p.cota - q.cota, 3)


def _avisar(r: Revisao, do_programa: list[mf.MarcaFixa], aqui: dict) -> None:
    e, antes = r.edificio, r.antes

    def nomes(ids) -> str:
        return _lista([aqui[i][1].nome for i in sorted(ids, key=lambda i: la._natural(aqui[i][1].nome))])
    vazios = {p.id for p in e.pavimentos if p.vigas} - {p.id for p in r.lida.pavimentos if p.vigas}
    for p in e.pavimentos:
        if p.id in vazios and all(v.id in antes.assinaturas for v in p.vigas):
            r.avisos.append(f"{p.nome} não tem mais vigas no arquivo; o pavimento fica no edifício.")
    if r.refazem and not r.mudancas:
        r.avisos.append(f"o programa agora lê o nível, o apoio ou a inclinação destas peças de outra forma, e atualizar as acerta: {nomes(r.refazem)}.")
    if r.trocam:
        r.avisos.append(f"{r.trocam} peça(s) que não mudaram no arquivo entram na análise como barras, e atualizar as cria no edifício.")
    if repetidas := _no_lugar_das_novas(r):
        r.avisos.append(f"barras lançadas no programa onde o arquivo também traz uma; apague a que sobrar: {_lista(repetidas)}.")
    if r.mantidos:
        r.avisos.append(f"mudados no programa e iguais no arquivo, ficam como estão no programa: {nomes(r.mantidos)}.")
    if trocados := (r.continuam & r.vencidos & set(aqui)) - r.mantidos - r.acertam:
        r.avisos.append(f"mudados no programa e também no arquivo, voltam a ser os do arquivo: {nomes(trocados)}.")
    if fora := len(r.continuam - set(aqui)):
        r.avisos.append(f"{fora} peça(s) do arquivo apagada(s) no programa continuam de fora.")
    saem = {i for i in antes.assinaturas if i in aqui and i not in r.continuam}
    if perdem := {i for i in saem if i in r.vencidos or _carregado(r, aqui[i][1])}:
        r.avisos.append(f"não estão mais no arquivo e saem do edifício com o que foi mudado ou carregado no programa: {nomes(perdem)}.")
    sem_pilar = [x.nome for p in e.pavimentos for lista in ("sapatas", "blocos", "tubuloes") for x in getattr(p, lista, ()) if saem & set(x.pilares)]
    if sem_pilar:
        r.avisos.append(f"fundações que perdem um pilar e continuam no edifício: {_lista(sem_pilar)}.")
    do_ifc = {p.marca for p in r.depois.pecas} | {x.marca for p in r.depois.pecas for x in p.partes}
    if repetidas := sorted({m.marca for m in do_programa if m.pecas} & do_ifc, key=la._natural):
        r.avisos.append(f"o arquivo traz marcas que já são de peças criadas no programa: {_lista(repetidas)}. Troque a do programa em «Numerar peças».")


def _registrar_o_peso(r: Revisao, aqui: dict, com_solta: list[tuple]) -> None:
    """D-4470: o que o arquivo novo põe em cada barra, medido do começo que ela vai ter, e as barras em que o peso é do usuário. `com_solta`: as barras das
    peças em que uma chapa solta se divide entre perfis."""
    antes, depois = r.antes.peso_das_chapas, r.depois
    novas = {b.id: b for b in r.lida.barras_metalicas}
    # AS.2t: a leitura de antes não olhava a peça de um perfil só, e o usuário pode já ter lançado o peso dela
    sem_leitura = {i for p in r.antes.pecas if sum(x.tipo == pd.PERFIL for x in p.partes) == 1 for x in p.lugares for i in x.elementos} \
        if r.antes.leitura_do_peso < pc.DE_UM_PERFIL else set()
    for i in sorted(r.continuam & set(aqui) & set(novas)):
        era, dela = aqui[i][1], depois.peso_das_chapas.get(i, [])
        if i in r.antes.peso_do_usuario or (era.cargas_3d or dela if antes is None or i in sem_leitura else pc.sem_as_do_arquivo(era.cargas_3d, antes.get(i, [])) is None):
            depois.peso_do_usuario.append(i)
    if r.antes.leitura_do_peso < pc.DE_UM_PERFIL:        # ela punha a chapa corrida inteira numa das barras: a vizinha não ganha o pedaço que o usuário já conta
        dele = set(depois.peso_do_usuario)
        for x in (x for p in r.antes.pecas for x in p.lugares if len(x.elementos) > 1 and dele & set(x.elementos)):
            dele |= _no_mesmo_perfil(r.antes, x.elementos, dele) & r.continuam & set(aqui) & set(novas)
        depois.peso_do_usuario = sorted(dele)
    if r.antes.leitura_do_peso < pc.SOLTA_DIVIDIDA:      # AS.2u: ela punha a chapa solta inteira numa das longarinas; idem para a outra
        dele = set(depois.peso_do_usuario)
        for ids in (set(x) for x in com_solta):
            if dele & ids:
                dele |= ids & r.continuam & set(aqui) & set(novas)
        depois.peso_do_usuario = sorted(dele)


def _no_mesmo_perfil(antes: pd.DetalhamentoMetalico, ids, dele: set[str]) -> set[str]:
    """As barras `ids` da peça que são trechos do mesmo perfil de uma das `dele`: seguem uma da outra, ponta com ponta e quase na mesma reta."""
    linhas = {i: (t[1], np.array(t[2]), np.array(t[3])) for i in ids if (t := ast.literal_eval(antes.assinaturas.get(i, "()"))) and t[0] == pd.BARRA}

    def seguem(x, y) -> bool:
        (p, a, b), (q, c, d) = x, y
        u, v = b - a, d - c
        return p == q and min(np.linalg.norm(m - n) for m in (a, b) for n in (c, d)) < NA_PONTA and \
            abs(u @ v) > QUASE_RETA * np.linalg.norm(u) * np.linalg.norm(v)
    achadas = fila = dele & set(linhas)
    while fila:
        fila = {i for i in set(linhas) - achadas if any(seguem(linhas[i], linhas[j]) for j in fila)}
        achadas = achadas | fila
    return achadas


def _cargas_com_o_peso(r: Revisao, era, nova) -> list | None:
    """As cargas da barra que continua, com o peso das chapas do arquivo novo no lugar do anterior; None quando ficam como estão."""
    lidas, novas, troca = (r.antes.peso_das_chapas or {}).get(era.id, []), r.depois.peso_das_chapas.get(era.id, []), _troca_de_ponta(r, era, nova)
    if era.id in r.depois.peso_do_usuario or pc.iguais(pc.da_outra_ponta(lidas, nova.comprimento) if troca else lidas, novas):
        return None
    return [*_nos_eixos_da_nova(r, pc.sem_as_do_arquivo(era.cargas_3d, lidas), era, nova), *(c3.CargaNaBarra(t, v, inicio=i, fim=f) for t, v, i, f in novas)]


def _linha(edificio, pav: str, x) -> list[tuple]:
    """Os pontos do eixo do elemento, do começo de que se medem as cargas dele ao fim."""
    if hasattr(x, "inicio"):
        return [x.inicio, x.fim]
    cotas = {p.id: p.cota for p in edificio.pavimentos}
    if hasattr(x, "lances"):
        nasce = cotas.get(x.nasce_pavimento_id, 0.0)
        return [(x.x, x.y, nasce), (x.x, x.y, max((cotas.get(q.pavimento_id, nasce) for q in x.lances), default=nasce))]
    return [(*p, cotas.get(pav, 0.0) - (x.dfs if x.dfs_fim is None else x.dfs + (x.dfs_fim - x.dfs) * k / max(len(x.pontos) - 1, 1))) for k, p in enumerate(x.pontos)]


def _do_usuario(r: Revisao, x) -> list:
    """As cargas lançadas no programa ao longo do elemento, sem o peso das chapas que veio do arquivo."""
    cargas = getattr(x, "cargas_3d", None) or []
    dele = None if x.id in r.depois.peso_do_usuario else pc.sem_as_do_arquivo(cargas, (r.antes.peso_das_chapas or {}).get(x.id, []))
    return cargas if dele is None else dele              # None: a do arquivo foi mudada à mão, e todas são dele


def _carregado(r: Revisao, x) -> bool:
    return any(getattr(x, c, None) for c in ("cargas", "carga_permanente", "carga_variavel")) or bool(_do_usuario(r, x))


def _avisar_das_cargas_fora(r: Revisao, aqui: dict, novos: dict) -> None:
    """AS.2s: a peça que o arquivo encurtou, com carga do usuário além do fim novo, e a que troca de ponta com carga que já passava do fim; a que mudou de
    comprimento pelo começo, de onde as cargas se medem; e a que o arquivo divide, porque só um dos trechos fica com as cargas."""
    fora, andou = set(), set()
    for i in r.refazem - r.mantidos:
        (de, era), (para, nova) = aqui[i], novos[i]
        cargas = [c for c in _do_usuario(r, era) if c.tipo != c3.UNIFORME]
        if not cargas:
            continue
        antes, agora = _linha(r.edificio, de, era), _linha(r.lida, para, nova)
        n, m = (sum(math.dist(p, q) for p, q in zip(x, x[1:])) for x in (agora, antes))
        troca = hasattr(era, "inicio") and _troca_de_ponta(r, era, nova)
        if any(c3.fora_da_peca(c, n) and (troca or not c3.fora_da_peca(c, m)) for c in cargas):
            fora.add(era.nome)
        if abs(n - m) > MESMA_PONTA / 1000 and math.dist(antes[0], agora[-1 if troca else 0]) > MESMA_PONTA / 1000:
            andou.add(era.nome)
    divididas = {aqui[i][1].nome for i in r.divididas if i in r.refazem and _carregado(r, aqui[i][1])}
    for nomes, texto in ((fora, "peças com carga lançada no programa além do fim novo delas, no arquivo; confira a posição dessas cargas"),
                         (andou, "peças que mudaram de comprimento pelo começo, de onde se medem as cargas lançadas no programa; confira a posição dessas cargas"),
                         (divididas, "peças que o arquivo dividiu, ou em que outra tomou parte do lugar; as cargas lançadas no programa ficam só no trecho que continua a peça, confira os outros")):
        if nomes:
            r.avisos.append(f"{texto}: {_lista(sorted(nomes, key=la._natural))}.")


def _avisar_do_peso(r: Revisao, aqui: dict) -> None:
    """O aviso da leitura fala de todas as barras; na revisão, só das que ganham ou trocam a carga e das que ficam sem a do arquivo."""
    antes, novas = r.antes.peso_das_chapas or {}, r.depois.peso_das_chapas
    barras = {b.id: b for b in r.lida.barras_metalicas}
    mudam = {i for i in novas if i not in r.continuam or i in aqui and _cargas_com_o_peso(r, aqui[i][1], barras[i]) is not None}
    faltam = {i for i in r.depois.peso_do_usuario if not pc.iguais(antes.get(i, []), novas.get(i, []))}
    r.avisos += [x for x in (pc.aviso(r.depois, mudam), pc.aviso_do_que_falta(r.depois, faltam)) if x]


def _lista(nomes, maximo: int = 8) -> str:
    return ", ".join(nomes[:maximo]) + (f" e mais {len(nomes) - maximo}" if len(nomes) > maximo else "")


def _elementos(edificio) -> dict[str, tuple[str, object]]:
    """{id: (pavimento da viga ou "", elemento)}"""
    return {**{p.id: ("", p) for p in (*edificio.pilares, *edificio.barras_metalicas)}, **{v.id: (p.id, v) for p in edificio.pavimentos for v in p.vigas}}


def _trocas(edificio, novo, antes: pd.DetalhamentoMetalico, velhas: _Lugares, novas: _Lugares, pares: dict[int, int]) -> dict[str, str]:
    """{id no edifício montado agora: o id de antes} do que continua sendo pilar, viga ou barra. As barras da peça curva seguem a ordem dos trechos; as da
    peça de vários perfis soldados, o lugar de cada uma, porque a revisão pode ter um perfil a mais ou a menos (AS.2m)."""
    dos_novos, daqui = pd.elementos(novo), {b.id: b for b in edificio.barras_metalicas}
    saida = {}
    for k, q in pares.items():
        novos, velhos = novas.lugares[k].elementos, velhas.lugares[q].elementos
        if novos and velhos and hasattr(dos_novos[novos[0]], "inicio") == _era_barra(antes, velhos[0]):
            if len(novos) > 1 and len(velhos) > 1 and _curva_ao_contrario([dos_novos[i] for i in novos], [daqui.get(i) for i in velhos]):
                novos = novos[::-1]
            varios = any(sum(x.tipo == pd.PERFIL for x in p.partes) > 1 for p in (novas.pecas[k], velhas.pecas[q]))
            saida.update(_no_lugar_delas([dos_novos[i] for i in novos], velhos, antes, (novas.centros[k] - velhas.centros[q]) / 1000.0)
                         if varios and _era_barra(antes, velhos[0]) else zip(novos, velhos))
    return saida


def _curva_ao_contrario(novas: list, velhas: list) -> bool:
    """AS.2q: os trechos da peça curva vêm no arquivo novo a partir da outra ponta dela."""
    if not hasattr(novas[0], "inicio"):
        return False

    def longe(novas) -> float:                           # o trecho apagado no programa não conta
        return sum(math.dist(*([(i + f) / 2 for i, f in zip(x.inicio, x.fim)] for x in par)) for par in zip(novas, velhas) if par[1] is not None)
    return longe(novas[::-1]) < longe(novas) - 1e-6


def _no_lugar_delas(novas: list, velhas: tuple[str, ...], antes: pd.DetalhamentoMetalico, andou: np.ndarray) -> dict[str, str]:
    """{barra nova: a de antes} da mesma peça: primeiro a de mesmo perfil e as pontas mais perto, contadas também com a peça inteira no lugar de antes; do que
    sobra, a de outro perfil nesse lugar; e por fim a que só mudou de comprimento, com uma ponta e a direção de antes."""
    votos = []
    for n, i in enumerate(velhas):
        era = ast.literal_eval(antes.assinaturas.get(i, "()"))
        if not era:
            continue
        p, q = np.array(era[2]), np.array(era[3])
        for k, b in enumerate(novas):
            for d in (np.zeros(3), andou):
                a, c = np.array(b.inicio) - d, np.array(b.fim) - d
                longe = min(max(np.linalg.norm(a - p), np.linalg.norm(c - q)), max(np.linalg.norm(a - q), np.linalg.norm(c - p)))
                perto, daqui, de_la = min(((np.linalg.norm(x - y), x2 - x, y2 - y) for x, x2 in ((a, c), (c, a)) for y, y2 in ((p, q), (q, p))), key=lambda t: t[0])
                mesmo_rumo = daqui @ de_la > COS_DA_DIRECAO * np.linalg.norm(daqui) * np.linalg.norm(de_la)
                if longe < MESMA_BARRA:
                    votos.append((int(b.perfil != era[1]), round(float(longe), 3), k, n))
                elif b.perfil == era[1] and perto < MESMA_PONTA / 1000.0 and mesmo_rumo:
                    votos.append((2, round(float(perto), 3), k, n))
    saida: dict[str, str] = {}
    for _vez, _d, k, n in sorted(votos):
        if novas[k].id not in saida and velhas[n] not in saida.values():
            saida[novas[k].id] = velhas[n]
    return saida


def _era_barra(d: pd.DetalhamentoMetalico, i: str) -> bool:
    return d.assinaturas.get(i, "").startswith(f"('{pd.BARRA}'")


def _mesmo_giro(a: float, b: float) -> bool:
    return abs(math.remainder(a - b, 2 * math.pi)) < 0.0021


_NUMERO = re.compile(r"-?\d+(?:\.\d+)?")


def _mesmo_lugar(a: str, b: str) -> bool:
    """As duas assinaturas de `pecas_detalhadas` com até 2 mm de diferença: o edifício girado arredonda o último milímetro. O giro
    da barra não conta a volta inteira: a de prumo levada a 90° pode dar −π, e a do arquivo, π (AS.2r)."""
    x, y = ast.literal_eval(a), ast.literal_eval(b)
    if x and y and x[0] == y[0] == pd.BARRA and _mesmo_giro(x[4], y[4]):
        a, b = (repr((*t[:4], 0.0, *t[5:])) for t in (x, y))
    na, nb = _NUMERO.findall(a), _NUMERO.findall(b)
    return _NUMERO.sub("", a) == _NUMERO.sub("", b) and len(na) == len(nb) and all(abs(float(x) - float(y)) < 0.0021 for x, y in zip(na, nb))


def _livre(usados: set[str], letra: str) -> str:
    n = 1
    while f"{letra}{n}" in usados:
        n += 1
    usados.add(f"{letra}{n}")
    return f"{letra}{n}"


def _do_pilar(era, novo) -> dict:
    lances = {x.pavimento_id: x for x in era.lances}
    return {"x": novo.x, "y": novo.y, "angulo": novo.angulo, "insercao": novo.insercao, "nasce_pavimento_id": novo.nasce_pavimento_id,
            "morre_pavimento_id": novo.morre_pavimento_id,
            "nasce_em": novo.nasce_em,
            "lances": [replace(copy.deepcopy(lances[x.pavimento_id]), perfil=x.perfil, b=x.b, h=x.h) if x.pavimento_id in lances else x for x in novo.lances]}


def _da_viga(_era, novo) -> dict:
    return {"perfil": novo.perfil, "pontos": novo.pontos, "dfs": novo.dfs, "dfs_fim": novo.dfs_fim, "alinhamento": novo.alinhamento}


def _no_lugar_das_novas(r: Revisao) -> list[str]:
    """Os nomes das barras lançadas à mão com as duas pontas onde uma das que a revisão cria tem as dela."""
    daqui = [b for b in r.edificio.barras_metalicas if b.id not in r.antes.assinaturas]
    novas = [b for b in r.lida.barras_metalicas if b.id not in r.continuam]
    if not daqui or not novas:
        return []
    from scipy.spatial import cKDTree
    pontas = np.array([(*p, *q) for b in novas for p, q in (bm.eixo_montado(b), bm.eixo_montado(b)[::-1])])
    longe = cKDTree(pontas).query(np.array([(*p, *q) for b in daqui for p, q in (bm.eixo_montado(b),)]))[0]
    return sorted((b.nome for b, d in zip(daqui, longe) if d < math.sqrt(2) * NO_LUGAR / 1000), key=la._natural)


DA_BARRA = ("perfil", "inicio", "fim", "angulo", "pos_plano", "pos_altura", "desloc_lateral", "desloc_altura", "ponta_inicio", "ponta_fim")


def _refazer_as_barras(r: Revisao, copia, aqui: dict) -> set[str]:
    """Põe na cópia as barras do arquivo novo. A que continua guarda o nome, a função, as articulações e as cargas. Devolve as refeitas."""
    daqui, usados = {b.id: b for b in copia.barras_metalicas}, {b.nome for b in copia.barras_metalicas}
    livres = (nome for n in count(1) if (nome := f"{bm.PREFIXO}{n}") not in usados)
    refeitas = set()
    for novo in r.lida.barras_metalicas:
        if novo.id in r.continuam and novo.id in daqui:
            era = daqui[novo.id]
            cargas = _cargas_com_o_peso(r, era, novo)
            if _troca_de_ponta(r, era, novo):
                era.articulada_inicio, era.articulada_fim, era.semirrigidas = era.articulada_fim, era.articulada_inicio, bm.molas_viradas(era.semirrigidas)
            era.cargas_3d = _nos_eixos_da_nova(r, era.cargas_3d, era, novo) if cargas is None else cargas
        if novo.id not in r.continuam:
            copia.barras_metalicas.append(replace(novo, nome=next(livres)))
        elif novo.id in aqui and novo.id in r.refazem:
            era = daqui[novo.id]
            if era.grupo_perfil and era.perfil != novo.perfil and novo.id not in r.acertam:
                era.grupo_perfil = ""
            campos = DA_BARRA
            if novo.id in r.acertam:                     # o perfil trocado no programa fica, e o giro, se foi ele que mudou
                de = ast.literal_eval(r.antes.assinaturas[novo.id])[4]
                if girou := not _mesmo_giro(de, era.angulo):                    # soma-se ao da linha nova, que na barra quase de prumo é outro
                    era.angulo = novo.angulo + era.angulo - de
                campos = [c for c in DA_BARRA if c != "perfil" and not (girou and c == "angulo")]
            for campo in campos:
                setattr(era, campo, getattr(novo, campo))
        else:
            continue
        refeitas.add(novo.id)
    return refeitas


def _diferenca(r: Revisao, criterios):
    from estructo.modelo import comandos as cm
    from estructo.modelo import elementos as el
    from estructo.modelo.pre_moldado import nascer_no_local
    e = r.edificio
    com_niveis = _com_os_niveis(e, r.lida.pavimentos) if r.niveis_mudam else e
    copia, aqui, novos = _copia_leve(com_niveis), _elementos(e), _elementos(r.lida)
    if r.niveis_mudam:
        for p in copia.pilares:
            el.sincronizar_lances(copia, p)
    saem = [i for i in r.antes.assinaturas if i in aqui and i not in r.continuam]
    if saem:
        cm.aplicar(copia, cm.apagar(copia, saem, propagar=True))
    usados = {"": {p.nome for p in copia.pilares}, **{p.id: {v.nome for v in p.vigas} for p in copia.pavimentos}}
    refeitos = _refazer_as_barras(r, copia, aqui)
    for i, (pav, novo) in novos.items():
        if hasattr(novo, "inicio"):
            continue
        if i not in r.continuam:
            novo = copy.deepcopy(novo)
            novo.nome = _livre(usados[pav], "V" if pav else "P")
            nascer_no_local(e, (novo,))
            cm.aplicar(copia, cm.criar(copia, novo, pav))
            refeitos.add(i)
            continue
        if i not in aqui:                                # apagado no programa
            continue
        if i in r.mantidos:                              # só mudado nele: do arquivo vem o apoio, se o dele não vale mais
            if i in r.refazem:
                cm.aplicar(copia, cm.alterar(copia, i, nasce_em=novo.nasce_em))
            continue
        era_pav, era = aqui[i]
        if i not in r.refazem:
            continue
        campos = _da_viga(era, novo) if pav else _do_pilar(era, novo)
        if i in r.acertam:
            campos = {k: v for k, v in campos.items() if k in ("dfs", "dfs_fim", "nasce_pavimento_id", "morre_pavimento_id", "nasce_em", "lances")}
            tem = {x.pavimento_id: x for x in getattr(era, "lances", ())}
            if tem:
                campos["lances"] = [copy.deepcopy(tem[x.pavimento_id]) if x.pavimento_id in tem else replace(copy.deepcopy(era.lances[0]), pavimento_id=x.pavimento_id)
                                    for x in novo.lances]
        perfis = {x.perfil for x in novo.lances} - {x.perfil for x in era.lances} if not pav else novo.perfil != era.perfil
        if era.grupo_perfil and perfis and i not in r.acertam:                  # a troca é só desta peça: ela sai do grupo e as outras não mudam
            campos["grupo_perfil"] = ""
        cm.aplicar(copia, cm.alterar(copia, i, **campos))
        if era_pav != pav:
            de, para = (next(p for p in copia.pavimentos if p.id == x) for x in (era_pav, pav))
            viga = next(v for v in de.vigas if v.id == i)
            de.vigas.remove(viga)
            if viga.nome in usados[pav]:
                viga.nome = _livre(usados[pav], "V")
            para.vigas.append(viga)
        refeitos.add(i)
    dif = cm.diferenca_entre(com_niveis, copia, f"Atualizar {e.nome} pelo IFC")
    if r.niveis_mudam:
        dif = replace(dif, niveis=(cm.niveis_de(e), cm.niveis_de(copia)))
    agora = _elementos(copia)
    assinaturas = {}
    for i in novos:
        if i in refeitos:                                # com a cota mudada no programa, o detalhe é da cota do arquivo e a peça segue como mudada
            assinaturas[i] = r.do_arquivo[i] if r.cotas_do_programa or i in r.acertam else pd.assinatura(copia, agora[i][1])
        else:
            assinaturas[i] = r.antes.assinaturas.get(i, r.do_arquivo[i]) if i in r.vencidos or i not in agora else pd.assinatura(copia, agora[i][1])
    d = replace(r.depois, assinaturas=assinaturas)
    copia.detalhamentos_metalicos = [d]
    copia.numeracao_metalica = [x.objeto for x in r.numerar] or copia.numeracao_metalica
    return replace(dif, criados=(*dif.criados, *r.numerar),
                   alterados=(*dif.alterados, cm.Entrada(d.id, "DetalhamentoMetalico", "", antes=copy.copy(e.detalhamentos_metalicos[0]), depois=d),
                              *_desenhos_para_tras(r, copia, criterios)))


def _desenhos_para_tras(r: Revisao, copia, criterios) -> list:
    """Os desenhos que não são mais o do modelo ficam com ⚠: os das marcas tocadas, os dos nós e das bases que mudaram e os gerais (listas, plantas)."""
    from estructo.aplicacoes import metalica_bases as mb
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_nomes as nm
    from estructo.aplicacoes import numerar_pecas as np_
    from estructo.aplicacoes.metalica_folha import TIPO
    from estructo.aplicacoes.metalica_conjuntos import nome_da_chapa
    from estructo.modelo import comandos as cm
    e = r.edificio
    docs = [d for d in e.documentos if d.tipo == TIPO and not (d.aplicacao or {}).get("vista_id")]
    if not docs or not r.mudancas:
        return []
    da_marca = {x.id: x for classe, marca in r.tocadas for x in np_._marcar(e, classe, marca)}
    antes, agora = _tipicos(e, criterios), _tipicos(copia, criterios)
    base, no = nm.NOMES[mf.BASE], nm.NOMES[mf.NO]

    def do_desenho(nome: str) -> str:
        return mb.nome_do_desenho(int(nome.removeprefix(base))) if nome.startswith(base) else f"Detalhe {nome.removeprefix(no)}"
    tipicos = {do_desenho(x): antes.get(x) != agora.get(x) for x in antes | agora}
    for d in docs:
        dados = d.aplicacao or {}
        if d.desatualizado or d.id in da_marca or d.nome == md.SIMBOLOGIA:
            continue
        if tipicos.get(d.nome, not dados.get("marca") and not d.nome.startswith(nome_da_chapa(""))):
            da_marca |= {x.id: x for x in cm.alterar(e, d.id, desatualizado=True).alterados}
    return list(da_marca.values())


def _tipicos(edificio, criterios) -> dict[str, tuple]:
    """{nome do nó, da base ou da torre: (forma, onde)}"""
    from estructo.aco import fabricacao as fb
    from estructo.aplicacoes import metalica_desenho as md
    obra = md.montar(edificio, criterios, fb.fabricacao(edificio, criterios))
    return {g.nome: (g.forma, tuple(sorted(g.lugares))) for g in obra.nomes.grupos if g.classe != mf.TORRE} if obra is not None else {}


def _numerar_antes(edificio, criterios) -> tuple:
    """A obra que já tem desenhos e não foi numerada: os nomes que estão neles (DET. 03, BASE 01) se guardam antes de a geometria mudar."""
    from estructo.aplicacoes import numerar_pecas as np_
    from estructo.aplicacoes.metalica_folha import TIPO
    from estructo.modelo import comandos as cm
    if mf.da(edificio) is not None or not any(d.tipo == TIPO for d in edificio.documentos):
        return ()
    try:
        return np_.numerar(edificio, criterios).criados
    except cm.ComandoRecusado:
        return ()
