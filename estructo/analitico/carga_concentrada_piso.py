"""A carga concentrada das áreas de steel deck nas vigas de apoio e no pórtico (AS.9i2, D-4123). Sem Qt.

Uma força por vez, em qualquer ponto do piso. Cada posição é um caso de carga à parte, resolvido no pórtico do edifício; a verificação dos perfis soma
às combinações, uma por vez, as que pedem mais de cada peça. Em cima da viga ela recebe a força inteira, e na ponta em balanço da laje, mais que ela.
"""
from __future__ import annotations

import copy
import itertools
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, replace

import numpy as np

from estructo.analitico import barras_soltas
from estructo.analitico import contrato as ct
from estructo.analitico import steel_deck_por_ocorrencia as sdo
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import cargas_steel_deck as csd
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr

NAS_PONTAS = 0.05                # m da ponta da peça à carga mais próxima dela
ENTRE = 1.0                      # m, no máximo, entre duas posições; um número par de partes, quatro ou mais, para uma cair no meio
ESTACOES = 8                     # por barra, na verificação dos perfis
NO_PILAR = 0.30                  # m da ponta da viga: mais perto que isto, o apoio é o da ponta
PARTE_DESPREZIVEL = 0.01         # da força: o que chega à viga de fora da grelha, abaixo disso, não vai à grelha
DE_FORA = "Carga concentrada de fora "
MOTIVO = "carga_concentrada_piso"


@dataclass(frozen=True)
class Posicao:
    macro: str
    peca_id: str
    peca: str
    ocorrencia: int
    x: float                                  # m, no eixo da peça
    ponto: tuple[float, float]
    forca: float                              # kN, com o que a ponta em balanço aumenta


def _com_a_carga(edificio):
    """(macro, valores, face) das áreas de steel deck com carga concentrada."""
    if not any(c.parametros.get("carga_concentrada") for c in edificio.conjuntos_metalicos):
        return
    for c, v, faces in csd.horizontais(edificio):
        if v["carga_concentrada"] and v["linha"] == pr.DECK:
            yield from ((c, v, face) for face in faces)


def fatores(posicoes, comprimento: float, meio_contato: float) -> list[float]:
    """Quanto da força cada apoio recebe com ela em cima dele ou, nos das pontas, na ponta do balanço: P·(1 + c/L)."""
    f = [1.0] * len(posicoes)
    if len(f) > 1:
        for i, vizinho, c in ((0, 1, posicoes[0]), (-1, -2, comprimento - posicoes[-1])):
            f[i] += max(0.0, c - meio_contato) / abs(posicoes[vizinho] - posicoes[i])
    return f


def _ao_longo(x0: float, x1: float) -> list[float]:
    a, b = (x0 + NAS_PONTAS, x1 - NAS_PONTAS) if x1 - x0 > 4 * NAS_PONTAS else ((x0 + x1) / 2,) * 2
    return [float(x) for x in np.unique(np.linspace(a, b, max(4, 2 * math.ceil((b - a) / ENTRE / 2 - 1e-9)) + 1).round(6))]


def _apoios_do_meio(edificio, a, eixo) -> list[float]:
    """m, no eixo da viga `a`, dos pilares e das outras vigas que ela cruza: junto deles, de cada lado, a cortante e a reação são as maiores."""
    from shapely.geometry import LineString, Polygon

    from estructo.geometria.solidos import caixa_do_pilar
    if a.tipo != "Viga":
        return []
    linha = LineString([q[:2] for q in eixo])
    secoes = [Polygon([c[:2] for c in caixa_do_pilar(q, lance)]) for q in edificio.pilares for lance in q.lances]        # o pilar pode se inserir pelo canto
    saida = [linha.project(s.centroid) for s in secoes if linha.intersects(s)]
    for v in next(p for p in edificio.pavimentos if p.id == a.pavimento_id).vigas:
        outra = LineString([q[:2] for q in v.pontos]) if v.id != a.id and len(v.pontos) > 1 else None
        if outra is None or not linha.crosses(outra):
            continue
        cruzam = linha.intersection(outra)
        saida += [linha.project(q) for q in getattr(cruzam, "geoms", [cruzam]) if q.geom_type == "Point" and NO_PILAR < outra.project(q) < outra.length - NO_PILAR]
    return [s for s in {round(s, 4) for s in saida} if NO_PILAR < s < linha.length - NO_PILAR]


def posicoes(edificio) -> list[Posicao]:
    """Onde a força se põe: ao longo de cada viga ou barra sob as áreas, e dos dois lados dos apoios do meio da viga contínua. Na peça de duas áreas,
    vale a maior."""
    saida: dict[tuple, Posicao] = {}
    for c, v, face in _com_a_carga(edificio):
        largura = float(face.regiao.bounds[2])
        trechos = []
        for f in csd.faixas(face):
            trechos += [(a, max(f.t0, a.t0), min(f.t1, a.t1), k) for a, k in zip(f.apoios, fatores(f.posicoes, f.comprimento, v["contato_vao"] / 2))]
        lado = sorted(face.paralelas, key=lambda a: a.s)
        for i, a in enumerate(lado):                                          # ao longo das nervuras a laje também a alcança
            outros = [abs(b.s - a.s) for b in lado if abs(b.s - a.s) > fc.NA_LINHA]
            livre = max((q for q, ponta in ((a.s, i == 0), (largura - a.s, i == len(lado) - 1)) if ponta), default=0.0)
            trechos.append((a, a.t0, a.t1, 1.0 + max(0.0, livre - v["contato_traves"] / 2) / min(outros) if outros else 1.0))
        trechos += [(a, a.t0, a.t1, 1.0) for a in face.barrotes]              # AS.9s: as do requadro, ao longo das nervuras, com a laje de um lado só
        for a, de, ate, k in trechos:
            peca, eixo = a.peca(edificio)
            x0, x1 = a.no_eixo(de, ate)
            nos_apoios = [x for s in _apoios_do_meio(edificio, a, eixo) for x in (s - NAS_PONTAS, s + NAS_PONTAS) if x0 < x < x1]
            for x in sorted({*_ao_longo(x0, x1), *(round(x, 6) for x in nos_apoios)}):
                p = Posicao(c.nome, a.id, a.nome, a.ocorrencia, x, _no_eixo(eixo, x), v["carga_concentrada"] * k)
                chave = a.tipo, a.id, a.ocorrencia, round(x, 2)
                if chave not in saida or saida[chave].forca < p.forca:
                    saida[chave] = p
    return list(saida.values())


def _no_eixo(eixo, x: float) -> tuple[float, float]:
    for a, b in zip(eixo, eixo[1:]):
        comprimento = math.dist(a[:2], b[:2])
        if x <= comprimento + 1e-9 or b is eixo[-1]:
            t = x / comprimento
            return a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
        x -= comprimento
    return tuple(eixo[0][:2])


def _na_estacao(snap: ct.AnalysisSnapshot, terca, b, p: Posicao, pos: float) -> tuple[Posicao, float]:
    """A força na estação mais próxima da barra `b`: na terça contínua o maior momento não cai no meio do vão, e entre duas estações ele se perderia.
    Junto das pontas da barra ela fica onde está, pela cortante."""
    from estructo.analitico import combinacoes as cm
    parte = cm._comprimento(snap, b) / ESTACOES
    n = round(pos / parte)
    if not 0 < n < ESTACOES:
        return p, pos
    nos = {q.id: q for q in snap.nos if q.id in (b.no_i, b.no_j)}
    i, j = nos[b.no_i], nos[b.no_j]
    plano, anda = math.hypot(j.x - i.x, j.y - i.y), n * parte - pos
    ux, uy = (j.x - i.x) / plano, (j.y - i.y) / plano
    sentido = 1.0 if ux * (terca.fim[0] - terca.inicio[0]) + uy * (terca.fim[1] - terca.inicio[1]) > 0 else -1.0
    return replace(p, x=p.x + sentido * anda, ponto=(p.ponto[0] + anda * ux, p.ponto[1] + anda * uy)), n * parte


def _por_extenso(postas: list[tuple[str, Posicao, float]]) -> dict[str, str]:
    """{caso: a posição por extenso}, sem dois iguais: a peça que se repete noutro piso leva a cota, e o que ainda coincidir, o número do caso.
    As combinações se guardam por esse nome, sem ", " porque os relatórios as separam assim."""
    from estructo.unidades import formatar_numero as num
    pisos = defaultdict(set)
    for _caso, p, z in postas:
        pisos[p.peca].add((p.peca_id, p.ocorrencia))
    nomes = {caso: f"carga concentrada em {p.peca}{f' (cota {num(z, 2)} m)' if len(pisos[p.peca]) > 1 else ''} a {num(p.x, 2)} m" for caso, p, z in postas}
    vezes = Counter(nomes.values())
    return {caso: nome if vezes[nome] == 1 else f"{nome} (posição {caso.rsplit(' ', 1)[1]})" for caso, nome in nomes.items()}


def no_portico(edificio, snap: ct.AnalysisSnapshot) -> tuple[ct.AnalysisSnapshot | None, dict[str, str], list[str]]:
    """(o pórtico só com a força, um caso por posição; {caso: a posição por extenso}; avisos). None quando nenhuma área tem carga concentrada."""
    from estructo.analitico import cargas as cg
    from estructo.unidades import formatar_numero as num
    onde = posicoes(edificio)
    if not onde:
        return None, {}, []
    geo, barras = cg._Geometria(snap), defaultdict(list)
    for b in snap.barras:
        if b.origem and b.origem[0].motivo in ("trecho_viga", barras_soltas.MOTIVO):
            solta = b.origem[0].motivo == barras_soltas.MOTIVO
            barras[b.origem[0].elemento_id, 1 if solta else b.origem[0].ocorrencia].append(b)
    casos, cargas, postas, fora = [], [], [], set()
    continuas = {t.id: t for t in edificio.barras_metalicas if t.transpasses}
    for i, p in enumerate(onde):
        dela = barras.get((p.peca_id, p.ocorrencia))
        if not dela:
            fora.add(p.peca)
            continue
        pos, p3, _d, bid = min((cg._projecao(geo, b.id, p.ponto) + (b.id,) for b in dela), key=lambda q: (q[2], geo.ordem(q[3])))
        fora_do_eixo = (p.ponto[0] - p3[0], p.ponto[1] - p3[1], 0.0)
        if p.peca_id in continuas:
            p, pos = _na_estacao(snap, continuas[p.peca_id], next(b for b in dela if b.id == bid), p, pos)
        caso, forca = f"Carga concentrada {i + 1}", (0.0, 0.0, -p.forca)
        origem = (ct.OrigemAnalitica(p.peca_id, 1, "carga", None, p.ocorrencia, 1, MOTIVO),)
        casos.append(ct.CasoAnalise(caso, snap.casos[0].conjunto_id, f"{p.macro}: {num(p.forca, 1)} kN em {p.peca}", tipo=cb.VARIAVEL))
        cargas.append(ct.CargaConcentrada(ct.id_curto("CCP", caso, bid), caso, bid, ct.arred(pos), tuple(map(ct.arred, forca)),
                                          tuple(map(ct.arred, cg._transporte(fora_do_eixo, forca))), origem))
        postas.append((caso, p, p3[2]))
    nomes = _por_extenso(postas)
    avisos = [f"Carga concentrada do piso: {', '.join(sorted(fora))} não está no pórtico e não a recebe."] if fora else []
    if not casos:
        return None, {}, avisos
    return replace(_so_com_casos(snap, casos), cargas_concentradas=tuple(cargas)), nomes, avisos


def _so_com_casos(snap: ct.AnalysisSnapshot, casos) -> ct.AnalysisSnapshot:
    """O modelo sem carga nenhuma, com estes `casos`."""
    return replace(snap, casos=tuple(casos), cargas=(), cargas_concentradas=(), cargas_nodais=(), cargas_de_superficie=(), engastamentos=(),
                   deformacoes_impostas=(), hash="")


DIRECOES = tuple(d for d in itertools.product((-1.0, 0.0, 1.0), repeat=3) if any(d))      # de N, Mx e My na base de um pilar


def _da_sobrecarga(c, tipos: dict) -> float:
    from estructo.analitico import sobrecarga_reduzida as sr
    return max((f for n, f in c.parcelas if tipos.get(n) in (cb.VARIAVEL, sr.TIPO)), default=0.0)


def _fatores_das(combs, tipos: dict, gama: float, psi1: float, psi2: float = 0.0) -> list[float]:
    """O fator da sobrecarga em cada combinação; sem sobrecarga nenhuma no modelo, `gama` no ELU, 1 na característica, `psi1` na frequente (D-4129) e
    `psi2` na quase permanente."""
    f = [_da_sobrecarga(c, tipos) for c in combs]
    return f if any(f) else [{cb.ELU: gama, cb.CARACTERISTICA: 1.0, cb.FREQUENTE: psi1, cb.QUASE_PERMANENTE: psi2}.get(c.finalidade, 0.0) for c in combs]


def grupos_da_fundacao(edificio) -> list[set[str]]:
    """Os pilares que se verificam juntos: os do mesmo bloco, sapata ou tubulão, os das duas sapatas da viga alavanca e cada um dos outros."""
    grupos = [set(f.pilares) for pav in edificio.pavimentos for f in (*pav.blocos, *pav.sapatas, *pav.tubuloes)]
    por_sapata = {s.id: set(s.pilares) for pav in edificio.pavimentos for s in pav.sapatas}
    grupos += [por_sapata.get(v.sapata_divisa, set()) | por_sapata.get(v.equilibrio, {v.equilibrio}) for pav in edificio.pavimentos for v in pav.vigas_alavanca]
    juntos: list[set[str]] = []
    for g in grupos:
        com = [j for j in juntos if j & g]
        juntos = [j for j in juntos if not j & g] + [g.union(*com)]
    feitos = set().union(*juntos)
    return [*(g for g in juntos if g), *({p.id} for p in edificio.pilares if p.id not in feitos)]


def _que_pedem(casos: list[str], por_caso: dict, grupo: set[str]) -> list[str]:
    """Os casos dos extremos do grupo: por pilar, N com os momentos em cada sentido e cada força horizontal; e a soma das normais."""
    contas = []
    for p in sorted(grupo):
        v = np.array([por_caso[c][p].valores() if p in por_caso[c] else (0.0,) * 6 for c in casos])       # N, Vx, Vy, Mx, My, T
        maior = np.abs(v).max(axis=0)
        v = np.where(maior > 1e-3, v / np.where(maior > 1e-3, maior, 1.0), 0.0)
        contas += [v[:, (0, 3, 4)] @ np.array(d) for d in DIRECOES] + [k * v[:, i] for i in (1, 2) for k in (1.0, -1.0)]
    normal = np.array([sum(por_caso[c][p].N for p in grupo if p in por_caso[c]) for c in casos])
    return sorted({casos[int(x.argmax())] for x in (*contas, normal, -normal) if x.max() > 1e-3}, key=casos.index)


def na_fundacao(edificio, snap: ct.AnalysisSnapshot, combs, acoes: dict, tipos: dict, gama: float, psi1: float, outros: dict | None = None,
                do_portico: dict | None = None) -> tuple[list, dict, dict]:
    """(combinações, ações na base {combinação: {pilar: Esforcos}}, tipos) a mais, com a carga concentrada: cada combinação com sobrecarga se repete com
    as posições que mais pedem de cada fundação, uma por vez, com o fator da sobrecarga, e só com os pilares dela. Sem sobrecarga nenhuma no
    modelo, `gama` no ELU, `psi1` na frequente e 1 na característica (D-4129). `outros`: {fim do nome da combinação: o pórtico em que ela foi
    resolvida}, quando não é o `snap` (`dos_outros`). `do_portico`: {combinação: a chave dele em `outros`}, quando o fim do nome não basta."""
    from estructo.analitico import combinacoes as cm
    local, nomes, _avisos = no_portico(edificio, snap)
    if local is None:
        return [], {}, {}
    casos, fatores_, grupos, no = [c.id for c in local.casos], _fatores_das(combs, tipos, gama, psi1), grupos_da_fundacao(edificio), {}
    novas, mais = [], {}
    for c, f in zip(combs, fatores_):
        antes = acoes.get(c.nome)
        if not f or not antes:
            continue
        qual = _qual(c.nome, outros) if do_portico is None else do_portico.get(c.nome, "")
        if qual not in no:
            dele = no_portico(edificio, outros[qual])[0] if qual else local
            por_caso = cm.acoes_na_fundacao(dele, *_resolvidos(dele))
            no[qual] = por_caso, [(g, set(_que_pedem(casos, por_caso, g))) for g in grupos]
        por_caso, do_grupo = no[qual]
        for caso in casos:
            ids = set().union(*(g for g, pedem in do_grupo if caso in pedem))
            com = {p: e + por_caso[caso][p] * f if p in por_caso[caso] else e for p, e in antes.items() if p in ids}
            if com:
                nome = f"{c.nome} com {nomes[caso]}"
                novas.append(replace(c, nome=nome, parcelas=(*c.parcelas, (caso, f))))
                mais[nome] = com
    return novas, mais, dict.fromkeys(casos, cb.VARIAVEL)


VARIANTES = {" (VTN)": "vtn", " (transição enrijecida)": "enrijecido"}               # a mesma combinação noutro pórtico: o atributo do resolvido
FLECHA_DESPREZIVEL = 1e-5        # m, na grelha linear
DESPREZIVEL = 0.05               # kN ou kN·m, da força inteira: a posição que não passa disso num pilar ou numa viga não se repete nele


def _fatores_por_nome(combs, tipos: dict, gama: float) -> dict[str, float]:
    """{combinação de ELU: o fator da sobrecarga nela}; sem sobrecarga nenhuma no modelo, `gama` em todas (D-4129)."""
    f = {c.nome: _da_sobrecarga(c, tipos) for c in combs if c.finalidade == cb.ELU}
    return f if any(f.values()) else dict.fromkeys(f, gama)


_POSICAO = re.compile(r" com carga concentrada em .*? a -?[\d.]+,\d\d m(?: \((?:posição|ocorrência) \d+\))*")        # o que `_por_extenso` escreve


def sem_a_posicao(combinacao: str) -> str:
    """O nome da combinação sem a posição da carga concentrada, para quem procura a combinação do pórtico. O da etapa de montagem fica."""
    return _POSICAO.sub("", combinacao)


def dos_outros(portico) -> dict[str, ct.AnalysisSnapshot]:
    """{fim do nome das combinações: o pórtico delas}, do VTN e da transição enrijecida que o resolvido tiver. A força se resolve no mesmo pórtico da
    combinação a que se soma: na transição enrijecida, a viga que segura o pilar toma mais dela."""
    return {fim: par[0] for fim, atributo in VARIANTES.items() if (par := getattr(portico, atributo, None)) is not None}


def _qual(nome: str, outros) -> str:
    return next((fim for fim in outros or () if nome.endswith(fim)), "")


def _sem_variante(nome: str) -> str:
    for v in VARIANTES:
        nome = nome.removesuffix(v)
    return nome


def _tipos(snap) -> dict:
    from estructo.analitico import combinacoes as cm
    return {**cm.TIPO_DO_CASO, **{c.id: c.tipo for c in snap.casos if c.tipo}}


def _resolvidos(local) -> tuple[dict, list]:
    """({caso: resultado}, [uma combinação por caso, com fator 1])."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico.solver.casos import ResolvedorDeCasos
    resolver = ResolvedorDeCasos(minimo=0)
    return {c.id: resolver(local, c.id) for c in local.casos}, [cm.CombinacaoAnalise(c.id, cb.ELU, ((c.id, 1.0),)) for c in local.casos]


def nos_pilares(edificio, snap: ct.AnalysisSnapshot, combs, esforcos: list, gama: float, juntos: dict | None = None, outros: dict | None = None) -> list:
    """Os `EsforcoPilar` a mais, com a carga concentrada: em cada lance, cada combinação com sobrecarga se repete com as posições que mais pedem dele,
    uma por vez (D-4220). `juntos`: {(pilar, lance): o lance com que ele se dimensiona}, para os que se unem levarem as mesmas posições. `outros`: os
    pórticos das combinações que não são do `snap` (`dos_outros`)."""
    local, nomes, _avisos = no_portico(edificio, snap)
    if local is None or not esforcos:
        return []
    fatores_, no, saida = _fatores_por_nome(combs, _tipos(snap), gama), {}, []
    for e in esforcos:
        f = fatores_.get(_sem_variante(e.combinacao), 0.0)
        if not f:
            continue
        qual = _qual(e.combinacao, outros)
        if qual not in no:
            no[qual] = _nos_lances(no_portico(edificio, outros[qual])[0] if qual else local, juntos or {})
        por_caso, pedem = no[qual]
        for caso in pedem.get((juntos or {}).get((e.pilar, e.lance), (e.pilar, e.lance)), ()):
            q = por_caso[caso][e.pilar, e.lance, e.estacao, round(e.cota, 4)]
            saida.append(replace(e, combinacao=f"{e.combinacao} com {nomes[caso]}", N=e.N + f * q.N, Vx=e.Vx + f * q.Vx, Vy=e.Vy + f * q.Vy,
                                 Mx=e.Mx + f * q.Mx, My=e.My + f * q.My, T=e.T + f * q.T, laminas=None,
                                 trechos=None))                          # U.11d2 e U.11d5: a força não vem por lâmina
    return saida


def _nos_lances(local, juntos: dict) -> tuple[dict, dict]:
    """({caso: {(pilar, lance, estação, cota): Esforcos}}, {lance com que se dimensiona: os casos que mais pedem dele}) do pórtico só com a força."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos.contrato import Esforcos
    por_caso, lances, pedem = defaultdict(dict), defaultdict(set), {}
    for e in cm.esforcos_de_pilares(local, *_resolvidos(local)):
        onde = e.pilar, e.lance, e.estacao, round(e.cota, 4)
        por_caso[e.combinacao][onde] = Esforcos(e.N, e.Vx, e.Vy, e.Mx, e.My, e.T)
        lances[juntos.get((e.pilar, e.lance), (e.pilar, e.lance))].add(onde)
    for chave, estacoes in lances.items():
        casos = [c for c in por_caso if max(abs(v) for q in estacoes for v in por_caso[c][q].valores()) > DESPREZIVEL]
        pedem[chave] = _que_pedem(casos, por_caso, estacoes) if casos else []
    return por_caso, pedem


class NasVigas:
    """As posições da carga concentrada para as vigas de concreto do pórtico (D-4221) ou da grelha da planta (D-4226): os casos resolvidos uma vez, e o
    modelo com as forças, para os diagramas terem estações em cima delas."""

    def __init__(self, snap: ct.AnalysisSnapshot, local: ct.AnalysisSnapshot, nomes: dict[str, str], tipo: str = "portico"):
        self.tipo = tipo                                        # o das barras: `leitura.PORTICO` ou `leitura.GRELHA`
        self.nomes, self._lidas = nomes, (None, {})
        self._com(snap, local.casos, local.cargas_concentradas)
        resultados, self.unitarias = _resolvidos(local)
        self.resultados = {c: replace(r, hash_snapshot=snap.hash) for c, r in resultados.items()}

    def _com(self, snap, casos, cargas) -> None:
        """`self.snap`: o mesmo pórtico (e o mesmo hash, para os resultados dele valerem) com as forças nas barras, cada uma no caso dela."""
        self.casos, self.cargas = casos, cargas
        self.snap = replace(snap, casos=(*snap.casos, *casos), cargas_concentradas=(*snap.cargas_concentradas, *cargas))
        self.barras = defaultdict(set)                          # {caso: as barras com a força}
        self.na_peca = defaultdict(set)                         # {(viga, ocorrência): os casos com a força nela}
        for c in cargas:
            self.barras[c.caso].add(c.barra_id)
            if c.origem:
                self.na_peca[c.origem[0].elemento_id, c.origem[0].ocorrencia].add(c.caso)

    def diagramas(self, diagramas, viga_id: str, ocorrencia: int, eixo, fatores_: dict[str, float]) -> tuple:
        """Os diagramas a mais da viga: cada um dos `diagramas` com sobrecarga, com cada posição que `pedem`."""
        da_forca = self._que_pedem(viga_id, ocorrencia, eixo)
        if not da_forca:
            return ()
        m, v, t = (np.array([getattr(d, serie) for d in da_forca]) for serie in "mvt")
        saida = []
        for d in diagramas:
            f = fatores_.get(_sem_variante(d.nome), 0.0)
            if not f:
                continue
            if len(d.x) != len(m[0]):
                raise ValueError(f"{viga_id}: o diagrama {d.nome} não tem as estações da carga concentrada")
            for i, q in enumerate(da_forca):
                saida.append(replace(d, nome=f"{d.nome} com {self.nomes[q.nome]}", m=tuple((np.array(d.m) + f * m[i]).tolist()),
                                     v=tuple((np.array(d.v) + f * v[i]).tolist()), t=tuple((np.array(d.t) + f * t[i]).tolist())))
        return tuple(saida)

    def so_a_forca(self, edificio, pavimento_id: str, viga_id: str, eixo) -> tuple:
        """Os diagramas da força sozinha, característica, nas mesmas posições: para as cargas da viga protendida (D-4224)."""
        saida = []
        for k in [i.indice for i in edificio.instancias_de(pavimento_id)] or [1]:
            saida += [replace(d, nome=self.nomes[d.nome]) for d in self._que_pedem(viga_id, k, eixo)]
        return tuple(saida)

    def _que_pedem(self, viga_id: str, ocorrencia: int, eixo) -> list:
        """Os diagramas da força sozinha nas posições que estão na viga ou que dão um extremo de momento, cortante, torção ou reação em alguma estação.
        Os da última viga ficam guardados: o dimensionamento, a fissuração e a flecha pedem os mesmos."""
        from estructo.vigas import leitura as lt
        from estructo.vigas.esforcos import DiagramaViga
        viga, lidas = self._lidas
        if viga != viga_id:
            lidas = {}
            self._lidas = viga_id, lidas
        chave = ocorrencia, repr(eixo)
        if chave not in lidas:
            casos = [c.id for c in self.casos]
            x, m, v, t, saltos = lt.das_posicoes(self.snap, self.resultados, casos, self.barras, viga_id, self.tipo, ocorrencia, eixo=eixo)
            pedem = {i for i, c in enumerate(casos) if c in self.na_peca[viga_id, ocorrencia]}
            for conta in (m, v, t, np.diff(v, axis=1)):
                for y in (conta, -conta):
                    pedem.update(int(i) for i, maior in zip(y.argmax(axis=0), y.max(axis=0)) if maior > DESPREZIVEL)
            lidas[chave] = [DiagramaViga(casos[i], lt.ELU, x, *(tuple(y[i].tolist()) for y in (m, v, t)), saltos) for i in sorted(pedem)]
        return lidas[chave]


def nas_vigas(edificio, portico, variante: str = "") -> NasVigas | None:
    """A `NasVigas` do pórtico resolvido ou da `variante` dele (uma das `VARIANTES`), guardada nele; None sem carga concentrada."""
    chave = "carga_concentrada_nas_vigas"
    if not any(True for _ in _com_a_carga(edificio)):
        return None
    guardadas = getattr(portico, chave, None) or {}
    if variante not in guardadas:
        snap = getattr(portico, VARIANTES[variante])[0] if variante else portico[0]
        local, nomes, _avisos = no_portico(edificio, snap)
        if local is None:
            return None
        guardadas[variante] = NasVigas(snap, local, nomes)
        if hasattr(portico, "__dict__"):
            setattr(portico, chave, guardadas)
    return guardadas[variante]


def nas_da_transicao(edificio, portico) -> NasVigas | None:
    """A `NasVigas` do pórtico com a transição enrijecida, de onde a grelha tira a carga do pilar que nasce na viga (`normais_do_portico`), ou a do principal
    quando não há transição."""
    enr = " (transição enrijecida)"
    return nas_vigas(edificio, portico, enr if getattr(portico, VARIANTES[enr], None) is not None else "")


def dos_porticos(edificio, portico, diagramas, viga_id: str, ocorrencia: int, eixo, fatores_: dict[str, float]) -> tuple:
    """`NasVigas.diagramas` de cada um dos `diagramas` da viga no pórtico em que ele foi resolvido (D-4221)."""
    outros, por_portico = dos_outros(portico), defaultdict(list)
    for d in diagramas:
        por_portico[_qual(d.nome, outros)].append(d)
    return tuple(x for qual, deles in por_portico.items() for x in nas_vigas(edificio, portico, qual).diagramas(deles, viga_id, ocorrencia, eixo, fatores_))


def nas_da_grelha(edificio, snap) -> NasVigas | None:
    """A `NasVigas` da grelha `snap`, resolvida agora."""
    from estructo.vigas import leitura as lt
    local, nomes, _avisos = no_portico(edificio, snap)
    return local and NasVigas(snap, local, nomes, lt.GRELHA)


def na_grelha_das_vigas(edificio, proc) -> NasVigas | None:
    """A `NasVigas` da grelha da planta (`ProcessamentoGrelha`), de onde saem a flecha e a fissuração das vigas (D-4226), guardada nela; None sem a força
    em peças da planta."""
    snap, chave = getattr(proc, "snapshot", None), "_carga_concentrada"
    if snap is None or not any(True for _ in _com_a_carga(edificio)):
        return None
    guardada = proc.__dict__.get(chave)
    if guardada is None or guardada[0] is not snap:
        guardada = proc.__dict__[chave] = snap, nas_da_grelha(edificio, snap)
    return guardada[1]


def de_fora_da_grelha(edificio, proc, portico, entrada, ocorrencia: int) -> tuple:
    """((a posição por extenso, ((s, kN), ...)), ...): o que chega à viga, no pórtico, das posições que não estão na grelha da planta: pelo pilar que nasce
    nela, por uma barra solta, direto ou por outra, e nas repetições do piso (D-4226). São os saltos do cortante fora dos apoios."""
    from estructo.protensao import processamento as pp
    from estructo.protensao.vigacalc import esforcos as ef
    nas = nas_da_transicao(edificio, portico)
    if nas is None:
        return ()
    onde = posicoes(edificio)

    def igual(caso):                                              # a mesma posição noutra repetição do piso é a mesma conta
        p = onde[int(caso.rsplit(" ", 1)[1]) - 1]
        return p.peca_id, round(p.x, 2), round(p.forca, 3)
    da_planta = na_grelha_das_vigas(edificio, proc)
    ja_estao = {igual(c.id) for c in da_planta.casos} if da_planta else set()
    if all(igual(c.id) in ja_estao for c in nas.casos):
        return ()
    na_planta = math.cos(entrada.inclinacao or 0.0)               # a entrada da rampa está em verdadeira grandeza
    faixas, fim = [(a.s0 * na_planta, a.s1 * na_planta) for a in entrada.apoios], entrada.comprimento * na_planta
    livres = any(v.balanco and v.apoio_esq is None for v in entrada.vaos), any(v.balanco and v.apoio_dir is None for v in entrada.vaos)
    saida = []
    for k in [i.indice for i in edificio.instancias_de(proc.pavimento_id)] or [ocorrencia]:
        for d in nas._que_pedem(entrada.viga_id, k, entrada.eixo):
            if igual(d.nome) in ja_estao:
                continue
            _distr, pont = pp.cargas_do_diagrama(d.x, d.v, 0.0, fim, ef.Q, faixas)
            pont += pp.cargas_na_ponta(d.x, d.v, d.m, 0.0, fim, ef.Q, *livres)
            cargas = tuple((q.x, q.p * pp.KN_TF) for q in pont if abs(q.p * pp.KN_TF) > PARTE_DESPREZIVEL * onde[int(d.nome.rsplit(" ", 1)[1]) - 1].forca)
            if cargas:
                saida.append((nas.nomes[d.nome] + (f" (ocorrência {k})" if k != ocorrencia else ""), cargas))
    return tuple(saida)


def na_grelha_de_fora(proc, vigas: list) -> NasVigas | None:
    """A `NasVigas` da grelha com o que chega de fora dela a cada uma das `vigas` (`VigaProcessada.carga_de_fora`), um caso por posição e viga."""
    from estructo.analitico import cargas as cg
    from estructo.vigas import leitura as lt
    if not any(v.carga_de_fora for v in vigas):
        return None
    snap = proc.snapshot
    geo, casos, cargas, nomes = cg._Geometria(snap), [], [], {}
    for v in vigas:
        barras = lt.barras_da_viga(snap, v.viga_id, lt.GRELHA, None) if v.carga_de_fora else []
        for n, (nome, dela) in enumerate(v.carga_de_fora):
            caso = f"{DE_FORA}{v.viga_id} {n + 1}"
            casos.append(ct.CasoAnalise(caso, snap.casos[0].conjunto_id, f"{nome}, em {v.nome}", tipo=cb.VARIAVEL))
            nomes[caso] = nome
            origem = (ct.OrigemAnalitica(v.viga_id, 1, "carga", None, barras[0].origem[0].ocorrencia, 1, MOTIVO),)
            for s, p in dela:
                ponto = _no_eixo(v.entrada.eixo, s)
                pos, p3, _d, bid = min((cg._projecao(geo, b.id, ponto) + (b.id,) for b in barras), key=lambda q: (q[2], geo.ordem(q[3])))
                forca = (0.0, 0.0, -p)
                momento = cg._transporte((ponto[0] - p3[0], ponto[1] - p3[1], 0.0), forca)
                cargas.append(ct.CargaConcentrada(ct.id_curto("CCP", caso, f"{bid} {s:.4f}"), caso, bid, ct.arred(pos), tuple(map(ct.arred, forca)),
                                                  tuple(map(ct.arred, momento)), origem))
    return NasVigas(snap, replace(_so_com_casos(snap, casos), cargas_concentradas=tuple(cargas)), nomes, lt.GRELHA)


def _juntas(snap, a: NasVigas | None, b: NasVigas | None) -> NasVigas | None:
    if a is None or b is None:
        return a or b
    com = copy.copy(a)
    com._com(snap, (*a.casos, *b.casos), (*a.cargas, *b.cargas))
    com.nomes, com._lidas = {**a.nomes, **b.nomes}, (None, {})
    com.unitarias, com.resultados = [*a.unitarias, *b.unitarias], {**a.resultados, **b.resultados}
    return com


def na_flecha(projeto, edificio, proc, vigas: list, ocorrencia: int):
    """`proc` com uma quase permanente a mais para cada posição que dá a maior flecha de algum vão das `vigas` [(id, armação, dimensionamento, entrada)],
    achada na grelha linear; quem calcula a flecha toma a pior delas, como nas da temperatura (D-4226). Com outro steel deck noutra ocorrência do piso, também
    as quase permanentes dela (D-4228). Sem nada disso, o próprio `proc`."""
    from types import SimpleNamespace

    from estructo.analitico import combinacoes as cm
    from estructo.vigas import servico as sv
    if proc.__dict__.get("com_a_carga_concentrada"):
        return proc
    da_base, proc = proc, sdo.com_as_outras(projeto, edificio, proc, cb.QUASE_PERMANENTE)              # D-4228
    if proc is not da_base:
        proc.__dict__["com_a_carga_concentrada"] = True
    nas = _juntas(proc.snapshot, na_grelha_das_vigas(edificio, proc), na_grelha_de_fora(proc, [proc.vigas[v[0]] for v in vigas]))
    if nas is None:
        return proc
    da_viga = {v[0]: [k for k in nas.casos if not k.id.startswith(DE_FORA) or k.id.startswith(f"{DE_FORA}{v[0]} ")] for v in vigas}
    _coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
    fatores_ = _fatores_das(proc.combinacoes, _tipos(proc.snapshot), 0.0, psi[1], psi[2])
    resultados = {**proc.resultados, **nas.resultados}
    qps = [(c, f) for c, f in zip(proc.combinacoes, fatores_) if c.finalidade == cb.QUASE_PERMANENTE and f]
    pedem = {c.nome: set() for c, _f in qps}
    for viga, _arm, _dim, entrada in vigas if qps else ():
        dela = da_viga[viga]
        if not dela:
            continue
        por_caso = {caso: sv.deformada_da_viga(SimpleNamespace(snapshot=nas.snap, resultado=resultados[caso], combinacao=qps[0][0], avisos=()), viga,
                                               ocorrencia=ocorrencia) for caso in (*proc.resultados, *(k.id for k in dela))}
        w = {caso: np.array(d.w) for caso, d in por_caso.items()}
        for c, f in qps:
            base = sum(k * w[caso] for caso, k in c.parcelas)

            def vaos(da_forca, viga=viga, entrada=entrada, base=base):
                return [v.ai for v in sv.flechas(replace(por_caso[dela[0].id], w=tuple(base + da_forca)), entrada)]
            com_ela = np.array([vaos(f * w[k.id]) for k in dela])
            ganho = com_ela.max(axis=0) - vaos(0.0)
            pedem[c.nome].update(dela[int(i)].id for i, g in zip(com_ela.argmax(axis=0), ganho) if g > FLECHA_DESPREZIVEL)
    novas = [replace(c, nome=f"{c.nome} com {nas.nomes[k.id]}", parcelas=(*c.parcelas, (k.id, f))) for c, f in qps for k in nas.casos if k.id in pedem[c.nome]]
    if not novas:
        return proc
    com = copy.copy(proc)
    com.snapshot, com.resultados, com.combinacoes = nas.snap, resultados, [*proc.combinacoes, *novas]
    com.__dict__.update(_carga_concentrada=(nas.snap, nas), com_a_carga_concentrada=True)
    return com


@dataclass(frozen=True)
class Movel:
    """A força para quem lê o modelo inteiro resolvido, e não só as peças (D-4222, D-4223): os casos dela já estão nos resultados do modelo."""
    nomes: dict[str, str]                     # {caso: a posição por extenso}
    fatores: dict[str, float]                 # {combinação: o fator da sobrecarga nela}

    def repetidas(self, combs, casos) -> list:
        """Cada uma das `combs` com sobrecarga com cada um dos `casos`."""
        return [replace(c, nome=f"{c.nome} com {self.nomes[k]}", parcelas=(*c.parcelas, (k, f))) for c in combs if (f := self.fatores.get(c.nome)) for k in casos]


def movel(projeto, edificio, combs, snap, nas: NasVigas) -> Movel:
    from estructo.analitico import combinacoes as cm
    coef, psi = cm.coeficientes_do_projeto(projeto, edificio)
    return Movel(nas.nomes, {c.nome: f for c, f in zip(combs, _fatores_das(combs, _tipos(snap), coef.gama_q, psi[1]))})


def com_os_casos(edificio, portico) -> tuple:
    """(o pórtico resolvido com mais um caso por posição, nas mesmas combinações; a `NasVigas` dele). Sem carga concentrada, (`portico`, None)."""
    from estructo.aplicacoes.pilares_do_modelo import PorticoResolvido
    nas = nas_vigas(edificio, portico)
    if nas is None:
        return portico, None
    com = PorticoResolvido((nas.snap, {**portico[1], **nas.resultados}, *portico[2:]))
    com.enrijecido, com.vtn, com.transferido, com.com_extras = (getattr(portico, a, None) for a in ("enrijecido", "vtn", "transferido", "com_extras"))
    com.carga_concentrada_nas_vigas = {"": nas}
    return com, nas


def na_grelha(projeto, edificio, pavimento_id: str, snap: ct.AnalysisSnapshot, nas: NasVigas) -> tuple[ct.AnalysisSnapshot, dict]:
    """(a grelha `snap` da planta com os casos da força, os resultados deles): a normal dos pilares que nascem nela, do pórtico, em cada posição."""
    from estructo.analitico import pilares_nascendo as pn
    from estructo.analitico.solver.casos import ResolvedorDeCasos
    from estructo.modelo import Criterio
    casos = tuple(replace(c, conjunto_id=snap.casos[0].conjunto_id) for c in nas.casos)
    pela_normal = replace(projeto, criterios=[*(c for c in projeto.criterios if c.chave != "grelha_transicao_normal_portico"),
                                              Criterio("grelha_transicao_normal_portico", 1.0)])
    local = pn.carregar(pela_normal, edificio, _so_com_casos(snap, casos), pavimento_id, 1, None, pn.normais_do_portico(edificio, (nas.snap, nas.resultados)))
    resolver = ResolvedorDeCasos(minimo=0)
    return replace(snap, casos=(*snap.casos, *casos)), {c.id: replace(resolver(local, c.id), hash_snapshot=snap.hash) for c in casos}


def na_interacao(edificio, m: Movel, nas: NasVigas, combs) -> tuple[dict[str, tuple], tuple]:
    """({id do bloco, do tubulão ou da sapata: as combinações de ELU e características a mais dele}, as características a mais da bacia de recalques) na
    interação solo-estrutura: de cada fundação, as posições dos extremos (D-4129); na bacia, a de maior normal em cada pilar e a de maior soma em cada
    fundação (D-4223)."""
    from estructo.analitico import combinacoes as cm
    casos = [c.id for c in nas.casos]
    por_caso = cm.acoes_na_fundacao(nas.snap, nas.resultados, nas.unitarias)
    caracteristicas = [c for c in combs if c.finalidade == cb.CARACTERISTICA]
    uteis = [c for c in combs if c.finalidade == cb.ELU] + caracteristicas
    por_id = {f.id: tuple(m.repetidas(uteis, _que_pedem(casos, por_caso, set(f.pilares)))) for pav in edificio.pavimentos
              for f in (*pav.blocos, *pav.tubuloes, *pav.sapatas) if f.pilares}
    na_base = {}                                                   # o pilar que nasce no radier do Modelo VI não tem reação: vale a normal no pé dele
    for e in cm.esforcos_de_pilares(nas.snap, nas.resultados, nas.unitarias):
        if (e.combinacao, e.pilar) not in na_base or e.cota < na_base[e.combinacao, e.pilar][0]:
            na_base[e.combinacao, e.pilar] = e.cota, e.N
    grupos = grupos_da_fundacao(edificio)
    grupos += [{p} for g in grupos if len(g) > 1 for p in g]
    normais = [{k: sum(por_caso[k][p].N if p in por_caso[k] else na_base.get((k, p), (0.0, 0.0))[1] for p in g) for k in casos} for g in grupos]
    maiores = {max(n, key=n.get) for n in normais if max(n.values()) > DESPREZIVEL}
    return por_id, tuple(m.repetidas(caracteristicas, [k for k in casos if k in maiores]))


def quem_nao_recebe(projeto, edificio) -> list[tuple[str, str]]:
    """[(id da macro, aviso)]: as peças que se dimensionam sem a carga concentrada. Ela está na verificação dos perfis de aço, nos pilares e nas vigas
    de concreto, armadas ou protendidas, nos consolos, nas fundações, na interação solo-estrutura e na planta de cargas, fora dos casos do pórtico. Ficam
    sem ela as vigas e os consolos quando o critério manda usar só a grelha."""
    from estructo.modelo import barras_de_aco as ba
    from estructo.modelo import elementos as el
    from estructo.unidades import formatar_numero as num
    from estructo.vigas.processamento import esforcos_do_portico
    por_macro: dict[str, tuple] = {}
    for c, v, _face in _com_a_carga(edificio):
        por_macro.setdefault(c.id, (c.nome, v["carga_concentrada"]))
    if not por_macro or esforcos_do_portico(projeto, edificio):
        return []
    vigas = [v for p in edificio.pavimentos for v in p.vigas if not ba.de_aco(v)]
    com_cabos = [v for v in vigas if el.viga_protendida_no_detalhe(v)]
    armadas = [v for v in vigas if not el.viga_protendida_no_detalhe(v)]
    consolos = [c for p in edificio.pavimentos for c in p.consolos]
    pecas = [("nas vigas protendidas", com_cabos), ("nas vigas de concreto", armadas), ("nos consolos", consolos)]
    pecas = [f"{onde} ({ba._nomes(quais)})" for onde, quais in pecas if quais]
    if not pecas:
        return []
    onde = f"{', '.join(pecas[:-1])} nem {pecas[-1]}" if len(pecas) > 1 else pecas[0]
    return [(ident, f"{nome}: a carga concentrada de {num(forca, 1)} kN não entra {onde}. Some-a à mão ao dimensionar") for ident, (nome, forca) in por_macro.items()]


def para_a_chave(edificio) -> list:
    """Os números da carga em todas as peças, para as chaves do que fica guardado entre um processamento e outro."""
    return sorted([p.peca_id, p.ocorrencia, round(p.x, 6), round(p.forca, 6)] for p in posicoes(edificio))


def assinatura(edificio, pavimento_id: str | None = None) -> list:
    """Os números da carga nas peças do pavimento ou, sem ele, nas barras soltas. Vazia sem carga concentrada."""
    por_id = {v.id for p in edificio.pavimentos if p.id == pavimento_id for v in p.vigas}
    vigas = {v.id for p in edificio.pavimentos for v in p.vigas}
    return sorted([p.peca_id, p.ocorrencia, "carga concentrada", round(p.x, 6), round(p.forca, 6)] for p in posicoes(edificio)
                  if (p.peca_id in por_id if pavimento_id else p.peca_id not in vigas))
