"""AS.9t: os parafusos da telha à sucção do vento (D-4050). Sem Qt; kN e m.

Em cima, a conta de um parafuso, que serve também a um caso avulso: `na_faixa` dá a força e `resistencias` o que ele aguenta (NBR 14762:2010, 10.5.3). Embaixo, a do edifício:
o vento que o último processamento pôs em cada terça e longarina, com a sucção local, repartido nos parafusos das telhas de agora."""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import secao
from estructo.analitico.cargas import _Geometria
from estructo.analitico.desaprumo import VENTO_NA_COBERTURA, VENTO_NA_PAREDE
from estructo.analitico.vento_paredes import FOLHA_EM_PE, SEM_LONGARINA
from estructo.modelo import aberturas_metalicas as ma
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr

CABECA, ARRUELA_MINIMA = 0.00794, 0.00127   # m: o sextavado de 5/16" entre faces; a espessura mínima de 10.5
DWE_MAXIMO = 0.016 - 1e-9                   # m: 10.5.3.2 c, e a arruela da folha de telhamento
ZINCO = 0.00004                             # m: as duas faces do revestimento, que a espessura da norma não conta (Seção 4)
FU_DA_TELHA, GAMA = 310.0, 2.0              # MPa: ZAR 230, o aço mais fraco das telhas; 10.5
ARRANCA, RASGA, ROMPE, NA_LUZ = "Arrancamento do parafuso do apoio", "Rasgamento da telha em volta do parafuso", "Tração do próprio parafuso", "Rasgamento da telha translúcida em volta do parafuso"
NA_LINHA, CURTO = 0.06, 0.50                # m: da barra à linha de apoio da telha; o vão que não engasta a telha
ATENDE, NAO_ATENDE, INCOMPLETA = "Atende", "Não atende", "Incompleta"
ONDE = {cj.COBRIR: (cj.TERCAS, "Terça"), cj.REVESTIR: (cj.FECHAMENTO, bm.LONGARINA)}


# --- um parafuso ----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Resistencia:
    nome: str
    rd: float                               # kN por parafuso
    item: str


def arrancamento(tf: float, d: float, fu: float) -> float:
    """kN, 10.5.3.1: `tf` e `fu` (MPa) da mesa em que o parafuso se prende."""
    return 0.85 * tf * d * fu * 1e3 / GAMA


def rasgamento(e: float, fu: float = FU_DA_TELHA) -> float:
    """kN, 10.5.3.2: a chapa da telha de espessura nominal `e`, sem o zinco, com a arruela metálica mínima sob a cabeça."""
    t = e - ZINCO
    return 1.5 * t * min(CABECA + 2 * ARRUELA_MINIMA + t, DWE_MAXIMO) * fu * 1e3 / GAMA


def resistencias(e: float, tf: float, fu: float, d: float, tracao: float = 0.0, ensaio: float | None = None) -> list[Resistencia]:
    """Da menor à maior. `tracao`: a nominal do parafuso, do catálogo; `ensaio`: a nominal da telha em volta dele, no lugar da conta. Zero: não informada, e a linha não sai."""
    saida = [Resistencia(ARRANCA, arrancamento(tf, d, fu), "10.5.3.1")]
    if ensaio is None:
        saida.append(Resistencia(RASGA, rasgamento(e), "10.5.3.2"))
    elif ensaio > 0.0:
        saida.append(Resistencia(RASGA, ensaio / GAMA, "ensaio"))
    if tracao > 0.0:
        saida.append(Resistencia(ROMPE, tracao / GAMA, "10.5.3.3"))
    return sorted(saida, key=lambda r: r.rd)


def largura_por_parafuso(util: float, ondas: int, quantos: int) -> float:
    """m de apoio que o parafuso mais carregado leva: meia distância para cada lado, com a telha vizinha continuando a contagem."""
    com = pr.nas_ondas(ondas, quantos)
    vaos = [b - a for a, b in zip(com, [*com[1:], com[0] + ondas])]
    return max(a + b for a, b in zip(vaos, [vaos[-1], *vaos[:-1]])) / 2 * util / ondas


def reacao_da_telha(s0: float, s1: float, apoios, maximo: float, recobrimento: float) -> list[float]:
    """m de telha que cada apoio segura: a reação da telha contínua com carga 1, com as pontas em balanço e, na emenda, a soma das duas telhas. Nunca menos que a faixa dele."""
    apoios = [a for a in apoios if s0 - 1e-6 <= a <= s1 + 1e-6]
    reacao = np.zeros(len(apoios))
    for a, b in fc.fiadas(s0, s1, apoios, maximo, recobrimento) if apoios else ():
        onde = [k for k, x in enumerate(apoios) if a - 1e-6 <= x <= b + 1e-6]
        if onde:
            reacao[onde] += _reacoes([apoios[k] for k in onde], a, b)
    meios = [s0, *((p + q) / 2 for p, q in zip(apoios, apoios[1:])), s1]
    return [max(float(r), q - p) for r, p, q in zip(reacao, meios, meios[1:])]


def _reacoes(xs, a: float, b: float) -> np.ndarray:
    """As da viga de EI constante com carga 1 de `a` a `b`, pela equação dos três momentos."""
    n, xs = len(xs), np.asarray(xs)
    if n == 1:
        return np.array([b - a])
    vaos, m = np.diff(xs), np.zeros(n)
    m[0], m[-1] = -(xs[0] - a) ** 2 / 2, -(b - xs[-1]) ** 2 / 2
    if n > 2:
        k = np.diag(2 * (vaos[:-1] + vaos[1:])) + np.diag(vaos[1:-1], 1) + np.diag(vaos[1:-1], -1)
        t = -(vaos[:-1] ** 3 + vaos[1:] ** 3) / 4
        t[0] -= vaos[0] * m[0]
        t[-1] -= vaos[-1] * m[-1]
        m[1:-1] = np.linalg.solve(k, t)
    r = np.zeros(n)
    r[0], r[-1] = xs[0] - a, b - xs[-1]
    r[:-1] += vaos / 2 + np.diff(m) / vaos
    r[1:] += vaos / 2 - np.diff(m) / vaos
    return r


def no_parafuso(pressao: float, reacao: float, largura: float) -> float:
    """kN num parafuso. `pressao`: a de cálculo que tira a telha do apoio, kN/m²; `reacao`: `reacao_da_telha`, m; `largura`: `largura_por_parafuso`."""
    return max(0.0, pressao) * reacao * largura


# --- o vento do último processamento --------------------------------------------------------------------------------
@dataclass(frozen=True)
class NaBarra:
    """O vento de cálculo numa terça ou longarina: (caso, kN/m no edifício, o meio dele) de cada trecho em que ele muda."""
    aco: str
    trechos: tuple[tuple[str, tuple[float, float, float], tuple[float, float, float]], ...]
    gama: float = 1.4                       # o fator do vento que já está nos trechos


def do_portico(snap, local, de_qual: dict[str, str], gamas: dict[str, float], aco_da) -> dict[str, NaBarra]:
    """{terça ou longarina: vento}, com o acréscimo da sucção local e o maior fator de cada caso. `aco_da(id)`: o nome do aço; None quando a barra não interessa."""
    em, locais = defaultdict(list), defaultdict(list)
    for origem, para in ((snap, em), (local, locais)):
        for q in origem.cargas if origem is not None else ():
            if q.origem and q.origem[0].motivo in (VENTO_NA_COBERTURA, VENTO_NA_PAREDE):
                para[q.origem[0].elemento_id, q.barra_id, q.caso].append((*(q.trecho or (0.0, math.inf)), np.array(q.q[:3])))
    saida, geo = {}, _Geometria(snap)
    for ident, barra, caso in sorted(em.keys() | {(i, b, c) for i, b, x in locais for c, y in de_qual.items() if x == y}):
        gama, aco = gamas.get(caso, 0.0), aco_da(ident)
        if gama <= 0.0 or aco is None:
            continue
        partes = [*em.get((ident, barra, caso), ()), *locais.get((ident, barra, de_qual.get(caso)), ())]
        pi, pj, comp = geo.trecho(barra)
        cortes = sorted({min(x, comp) for a, b, _q in partes for x in (a, b)})
        for a, b in zip(cortes, cortes[1:]):
            q = gama * sum((q for x, y, q in partes if x <= a + 1e-6 and b <= y + 1e-6), np.zeros(3))
            if b - a > 1e-3 and np.abs(q).max() > 1e-6:
                onde = np.array(pi) + (np.array(pj) - np.array(pi)) * (a + b) / 2 / comp
                saida.setdefault(ident, {}).setdefault((tuple(round(float(v), 4) for v in q), tuple(round(float(v), 3) for v in onde)), caso)
    return {i: NaBarra(aco_da(i), tuple((c, *q) for q, c in sorted(x.items())), max(gamas.values())) for i, x in saida.items()}


# --- as telhas do edifício ------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class NoApoio:
    """O parafuso mais carregado de uma linha de apoio da telha."""
    face: str
    barra_id: str
    barra: str
    ordem: int                              # do beiral ou do pé, a partir de 1; 0 na borda de um vão
    caso: str
    pressao: float                          # kN/m², de cálculo
    reacao: float                           # m de telha
    largura: float                          # m por parafuso
    forca: float                            # kN
    resistencias: tuple[Resistencia, ...]
    bastam: int | None                      # parafusos por telha; None: nem um em cada onda

    @property
    def aproveitamento(self) -> float:
        return self.forca / self.resistencias[0].rd


@dataclass
class DaTelha:
    macro_id: str
    nome: str
    produto: str
    parafusos: int
    apoios: list[NoApoio] = field(default_factory=list)          # do mais ao menos solicitado
    sem_verificar: list[str] = field(default_factory=list)

    @property
    def situacao(self) -> str:
        if any(x.aproveitamento > 1.0 + 1e-9 for x in self.apoios):
            return NAO_ATENDE
        return INCOMPLETA if self.sem_verificar else ATENDE

    @property
    def pedem(self) -> int | None:
        """Quantos parafusos por telha servem em todos os apoios."""
        return None if any(x.bastam is None for x in self.apoios) else max((x.bastam for x in self.apoios), default=None)

    def conselho(self) -> str:
        if self.situacao != NAO_ATENDE:
            return ""
        if self.pedem:
            return f"passe para {self.pedem} parafusos por telha"
        governa = self.apoios[0].resistencias[0].nome
        return f"use {'telha mais grossa' if governa in (RASGA, NA_LUZ) else 'apoio de mesa mais grossa' if governa == ARRANCA else 'parafuso mais resistente'} ou aproxime os apoios"


def resultados(edificio, vento: dict[str, NaBarra] | None) -> list[DaTelha]:
    """Uma por macro de telhas ou de parede. `vento`: o de `do_portico`, no último processamento."""
    return [_da_macro(edificio, c, vento or {}) for c in edificio.conjuntos_metalicos if c.tipo in ONDE]


def _da_macro(edificio, c, vento) -> DaTelha:
    try:
        v = cj.conferir(c.tipo, c.parametros)
        p = fc.paginar(edificio, c)
    except cj.ConjuntoInvalido as erro:
        return DaTelha(c.id, c.nome, "", 0, sem_verificar=[str(erro)])
    produto, variante = p.produto, p.variante
    r = DaTelha(c.id, c.nome, f"{produto.nome}, {variante.nome}", 0)
    if produto.linha not in (pr.TELHA, pr.TERMICA):
        r.sem_verificar.append("a fixação deste produto é do sistema do fabricante")
        return r
    ondas = max(1, round(produto.util / produto.passo))
    r.parafusos = len(pr.nas_ondas(ondas, v["parafusos"]))
    termica = produto.linha == pr.TERMICA
    if termica and not v["telha_ensaio"]:
        r.sem_verificar.append("falta a resistência da telha termoacústica em volta do parafuso, do ensaio do fabricante")
    if p.prfv and not v["telha_ensaio"]:
        r.sem_verificar.append("falta a resistência da telha translúcida em volta do parafuso, do ensaio do fabricante; a conta é só a da telha de aço")
    if not v["parafuso_tracao"]:
        r.sem_verificar.append("falta a tração do próprio parafuso, do catálogo dele")
    ensaio = v["telha_ensaio"] if termica else None
    larguras = {n: largura_por_parafuso(produto.util, ondas, n) for n in range(r.parafusos, ondas + 1)}
    maximo = min(v["comprimento"] or produto.comprimento, produto.comprimento)
    barras = barras_da_telha(edificio, c)
    linhas = [linhas_da_face(edificio, c, f, barras, maximo, v["recobrimento"]) for f in p.faces]
    piores, avulsas = {}, [f.nome for f, dela in zip(p.faces, linhas) if any(not x.barras for x in dela)]
    achadas, sem_vento, sem_faixa = pressoes(p.faces, linhas, barras, vento)
    for y in achadas:
        k, j, b, (caso, q) = y.face, y.linha, y.barra, y.fora
        x, meu = linhas[k][j], vento[b.id]
        if q <= 0.0:
            continue
        res = resistencias(variante.e, secao(b.perfil).tf, buscar_aco(meu.aco).fu, pr.diametro_do_parafuso(produto), v["parafuso_tracao"], ensaio)
        if p.prfv and v["telha_ensaio"]:                                      # a pior das duas telhas
            res = sorted([*res, Resistencia(NA_LUZ, v["telha_ensaio"] / GAMA, "ensaio")], key=lambda y: y.rd)
        bastam = next((m for m, largura in larguras.items() if no_parafuso(q, x.reacao, largura) <= res[0].rd * (1 + 1e-9)), None)
        novo = NoApoio(p.faces[k].nome, b.id, b.nome, x.ordem, caso, q, x.reacao, larguras[r.parafusos], no_parafuso(q, x.reacao, larguras[r.parafusos]), tuple(res), bastam)
        if (k, j) not in piores or novo.aproveitamento > piores[k, j].aproveitamento:
            piores[k, j] = novo
    r.apoios = sorted(piores.values(), key=lambda x: (-round(x.aproveitamento, 6), x.face, x.ordem))
    if sem_vento:
        nomes = sorted(sem_vento)
        r.sem_verificar.append(f"sem vento no último processamento em {', '.join(nomes[:6])}{f' e mais {len(nomes) - 6}' if len(nomes) > 6 else ''}")
    if sem_faixa:
        r.sem_verificar.append(f"pressão do vento não deduzida em {', '.join(sorted(sem_faixa))}")
    if avulsas:
        r.sem_verificar.append(f"apoio da telha sem barra em {', '.join(avulsas)}")
    return r


# --- a pressão do vento em cada linha de apoio ----------------------------------------------------------------------
@dataclass(frozen=True)
class Pressao:
    """Numa barra e numa linha de apoio: (caso, kN/m² de cálculo) da maior sucção e da maior pressão contra o apoio."""
    face: int
    linha: int
    barra: object
    fora: tuple[str, float]
    dentro: tuple[str, float]


def barras_da_telha(edificio, c) -> list:
    tipo, funcao = ONDE[c.tipo]
    return [*fc._das_mesmas_macros(edificio, c.base, tipo, funcao)[0], *_dos_vaos(edificio, funcao)]                 # noqa: SLF001


def pressoes(faces, linhas, barras, vento: dict[str, NaBarra]) -> tuple[list[Pressao], set[str], set[str]]:
    """(as pressões, as barras sem vento, as barras com sucção de que não se sabe a faixa)."""
    saida, sem_vento, sem_faixa = [], set(), set()
    for b in barras:
        nas_faces = [(k, j, x.barras[b.id]) for k, dela in enumerate(linhas) for j, x in enumerate(dela) if b.id in x.barras]
        meu = vento.get(b.id)
        if nas_faces and meu is None:
            sem_vento.add(b.nome)
            continue
        for k, j, n in nas_faces:
            fora, dentro = ("", 0.0), ("", 0.0)
            for nome, w, onde in meu.trechos:
                # a carga do trecho é a pressão vezes a faixa que o vento lhe deu; na barra que serve a duas águas, as duas com a mesma pressão
                divide = sum(linhas[m][i].do_vento(float(np.dot(np.array(onde) - faces[m].pontos[0], faces[m].t))) * float(n @ normal) for m, i, normal in nas_faces)
                sai = float(np.dot(w, n))
                if sai > 1e-4 and divide < 0.01:
                    sem_faixa.add(b.nome)
                elif sai > 1e-4 and sai / divide > fora[1]:
                    fora = nome, sai / divide
                elif sai < -1e-4 and divide >= 0.01 and -sai / divide > dentro[1]:
                    dentro = nome, -sai / divide
            saida.append(Pressao(k, j, b, fora, dentro))
    return saida, sem_vento, sem_faixa


# --- as linhas de apoio de uma face ---------------------------------------------------------------------------------
@dataclass
class Linha:
    s: float
    ordem: int
    reacao: float                           # m de telha
    do_vento: Callable[[float], float]      # m: a faixa que a conta do vento deu à barra nesta face, na posição t
    t: tuple[float, float]
    barras: dict[str, np.ndarray] = field(default_factory=dict)      # id → direção em que a telha sai do apoio
    perfis: list[tuple[float, float, str]] = field(default_factory=list)       # (de, até, perfil) de cada barra ao longo de t


def _dos_vaos(edificio, funcao: str) -> list:
    """As travessas das aberturas da cobertura ou as vergas e peitoris das da parede."""
    ids = {i for c in edificio.conjuntos_metalicos if c.tipo in (cj.ABRIR, cj.ABERTURA) for i in c.barras.values()}
    return [b for b in edificio.barras_metalicas if b.id in ids and b.funcao == funcao]


def linhas_da_face(edificio, c, f, barras, maximo: float, recobrimento: float) -> list[Linha]:
    """Os apoios da face e, em cada vão, as bordas em que há uma barra."""
    t0, s0, t1, s1 = f.regiao.bounds
    na_parede = c.tipo == cj.REVESTIR
    cotas = [i.cota for i in edificio.instancias()] if na_parede else ()
    com_folha = {}
    for v in ma.vaos(edificio.conjuntos_metalicos) if na_parede and f.vaos else ():
        com_folha.setdefault((round(v.z0, 2), round(v.z1, 2)), []).append(v.v["folha"] == FOLHA_EM_PE)

    def z(s: float) -> float:
        return float(f.no_espaco(0.0, s, 0.0)[2])

    def meio(vao: float) -> float:
        return 0.0 if na_parede and vao > SEM_LONGARINA else vao / 2

    def na_ponta(s: float, fim: float) -> float:
        """Do último apoio ao fim da telha: o beiral e a ponta da cumeeira não entram na carga da terça; na parede entra a metade do que vai ao pé ou ao alto dela."""
        return meio(max(0.0, min(z(s) - cotas[0] if fim < s else cotas[-1] - z(s), abs(fim - s)))) if na_parede else 0.0

    def meia_folha(v0: float, v1: float) -> float:
        folha = not na_parede or all(com_folha.get((round(z(v0), 2), round(z(v1), 2)), [False]))     # em dúvida, sem ela: a pressão sai maior
        return (v1 - v0) / 2 if folha else 0.0

    vaos, bordas = [], []
    for a, b, v0, v1, *_x in f.vaos:
        lados = []
        for s, fim in ((v0, s0), (v1, s1)):
            nova = Linha(s, 0, abs(fim - s), lambda _t, w=na_ponta(s, fim) + meia_folha(v0, v1): w, (a, b))
            _casar(nova, f, barras)
            lados.append(nova)
        vaos.append((a, b, *lados))

    def faixa(s: float, viz: float | None, sentido: float, t: float) -> float:
        """Da linha `s` para o lado de `viz`, a vizinha; None: o fim da telha."""
        fim = s1 if sentido > 0 else s0
        largura = na_ponta(s, fim) if viz is None else meio(abs(viz - s))
        for a, b, *lados in vaos:
            perto, longe = lados if sentido > 0 else lados[::-1]
            if not a < t < b or (longe.s - s) * sentido < NA_LINHA or viz is not None and (perto.s - viz) * sentido > -NA_LINHA:
                continue
            ate = (perto.s - s) * sentido
            if ate <= NA_LINHA:                              # a borda do vão é a própria linha
                return meia_folha(*sorted((perto.s, longe.s)))
            largura = min(largura, meio(ate) if perto.barras else ate)
        return largura

    linhas = []
    for n, (s, reacao) in enumerate(zip(f.apoios, reacao_da_telha(s0, s1, f.apoios, maximo, recobrimento))):
        antes, depois = f.apoios[n - 1] if n else None, f.apoios[n + 1] if n + 1 < len(f.apoios) else None
        linhas.append(Linha(s, n + 1, reacao, lambda t, s=s, antes=antes, depois=depois: faixa(s, antes, -1.0, t) + faixa(s, depois, 1.0, t), (t0, t1)))
    for _a, _b, *lados in vaos:
        v0, v1 = (x.s for x in lados)
        for nova, fim, outros in zip(lados, (s0, s1), ([x for x in linhas if x.s < v0 - NA_LINHA], [x for x in linhas if x.s > v1 + NA_LINHA])):
            s = nova.s
            if any(abs(x.s - s) <= NA_LINHA for x in linhas) or abs(fim - s) < NA_LINHA:
                nova.barras.clear()                          # é a linha de apoio, ou o pé da telha
            if nova.barras and outros:
                perto = min(abs(x.s - s) for x in outros)
                nova.reacao, nova.do_vento = perto / 2, lambda _t, w=meio(perto) + meia_folha(v0, v1): w
            # a telha cortada no vão; o apoio a menos de 50 cm da borda não a engasta, porque a barra e a telha cedem
            apoia = bool(nova.barras) and all(abs(x.s - s) >= CURTO for x in outros)
            na_ordem = sorted([*outros, *([nova] if apoia else [])], key=lambda x: x.s)
            for x, reacao in zip(na_ordem, reacao_da_telha(min(s, fim), max(s, fim), [x.s for x in na_ordem], maximo, recobrimento)):
                x.reacao = max(x.reacao, reacao)
            if nova.barras:
                bordas.append(nova)
    for x in linhas:
        _casar(x, f, barras)
    return linhas + bordas


def _casar(x: Linha, f, barras) -> None:
    n = f.no_espaco(0.0, x.s, 1.0) - f.no_espaco(0.0, x.s, 0.0)
    n = n / np.linalg.norm(n)
    for b in barras:
        meio = (np.array(b.inicio) + np.array(b.fim)) / 2
        t = float((meio - np.array(f.pontos[0])) @ np.array(f.t))
        if x.t[0] - NA_LINHA <= t <= x.t[1] + NA_LINHA and np.linalg.norm(meio - f.no_espaco(t, x.s, -f.afastamento)) <= NA_LINHA:
            x.barras[b.id] = n
            de, ate = sorted(float((np.array(q) - np.array(f.pontos[0])) @ np.array(f.t)) for q in (b.inicio, b.fim))
            x.perfis.append((de, ate, b.perfil))
