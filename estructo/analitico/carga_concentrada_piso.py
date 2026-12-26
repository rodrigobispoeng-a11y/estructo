"""A carga concentrada das áreas de steel deck nas vigas de apoio e no pórtico (AS.9i2, D-4123). Sem Qt.

Uma força por vez, em qualquer ponto do piso. Cada posição é um caso de carga à parte, resolvido no pórtico do edifício; a verificação dos perfis soma
às combinações, uma por vez, as que pedem mais de cada peça. Em cima da viga ela recebe a força inteira, e na ponta em balanço da laje, mais que ela.
"""
from __future__ import annotations

import itertools
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, replace

import numpy as np

from estructo.analitico import barras_soltas
from estructo.analitico import contrato as ct
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import cargas_steel_deck as csd
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr

NAS_PONTAS = 0.05                # m da ponta da peça à carga mais próxima dela
ENTRE = 1.0                      # m, no máximo, entre duas posições; um número par de partes, quatro ou mais, para uma cair no meio
ESTACOES = 8                     # por barra, na verificação dos perfis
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


def posicoes(edificio) -> list[Posicao]:
    """Onde a força se põe: ao longo de cada viga ou barra sob as áreas. Na peça de duas áreas, vale a maior."""
    saida: dict[tuple, Posicao] = {}
    for c, v, face in _com_a_carga(edificio):
        comprimento, largura = float(face.s[-1]), float(face.regiao.bounds[2])
        trechos = []
        for f in csd.faixas(face):
            s = [min(max(a.s, 0.0), comprimento) for a in f.apoios]
            trechos += [(a, max(f.t0, a.t0), min(f.t1, a.t1), k) for a, k in zip(f.apoios, fatores(s, comprimento, v["contato_vao"] / 2))]
        lado = sorted(face.paralelas, key=lambda a: a.s)
        for i, a in enumerate(lado):                                          # ao longo das nervuras a laje também a alcança
            outros = [abs(b.s - a.s) for b in lado if abs(b.s - a.s) > fc.NA_LINHA]
            livre = max((q for q, ponta in ((a.s, i == 0), (largura - a.s, i == len(lado) - 1)) if ponta), default=0.0)
            trechos.append((a, a.t0, a.t1, 1.0 + max(0.0, livre - v["contato_traves"] / 2) / min(outros) if outros else 1.0))
        for a, de, ate, k in trechos:
            peca, eixo = a.peca(edificio)
            for x in _ao_longo(*a.no_eixo(de, ate)):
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
    As combinações da fundação se guardam por esse nome."""
    from estructo.unidades import formatar_numero as num
    pisos = defaultdict(set)
    for _caso, p, z in postas:
        pisos[p.peca].add((p.peca_id, p.ocorrencia))
    nomes = {caso: f"carga concentrada em {p.peca}{f' (cota {num(z, 2)} m)' if len(pisos[p.peca]) > 1 else ''}, a {num(p.x, 2)} m" for caso, p, z in postas}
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
    return replace(snap, casos=tuple(casos), cargas=(), cargas_concentradas=tuple(cargas), cargas_nodais=(), cargas_de_superficie=(), engastamentos=(),
                   deformacoes_impostas=(), hash=""), nomes, avisos


DIRECOES = tuple(d for d in itertools.product((-1.0, 0.0, 1.0), repeat=3) if any(d))      # de N, Mx e My na base de um pilar


def _da_sobrecarga(c, tipos: dict) -> float:
    from estructo.analitico import sobrecarga_reduzida as sr
    return max((f for n, f in c.parcelas if tipos.get(n) in (cb.VARIAVEL, sr.TIPO)), default=0.0)


def grupos_da_fundacao(edificio) -> list[set[str]]:
    """Os pilares que se verificam juntos: os do mesmo bloco ou sapata, os das duas sapatas da viga alavanca e cada um dos outros."""
    grupos = [set(f.pilares) for pav in edificio.pavimentos for f in (*pav.blocos, *pav.sapatas)]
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


def na_fundacao(edificio, snap: ct.AnalysisSnapshot, combs, acoes: dict, tipos: dict, gama: float, psi1: float) -> tuple[list, dict, dict]:
    """(combinações, ações na base {combinação: {pilar: Esforcos}}, tipos) a mais, com a carga concentrada: cada combinação com sobrecarga se repete com
    as posições que mais pedem de cada fundação, uma por vez, com o fator da sobrecarga, e só com os pilares dela. Sem sobrecarga nenhuma no
    modelo, `gama` no ELU, `psi1` na frequente e 1 na característica (D-4129)."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico.solver.casos import ResolvedorDeCasos
    local, nomes, _avisos = no_portico(edificio, snap)
    if local is None:
        return [], {}, {}
    resolver, casos = ResolvedorDeCasos(minimo=0), [c.id for c in local.casos]
    por_caso = cm.acoes_na_fundacao(local, {c: resolver(local, c) for c in casos}, [cm.CombinacaoAnalise(c, cb.ELU, ((c, 1.0),)) for c in casos])
    fatores_ = [_da_sobrecarga(c, tipos) for c in combs]
    if not any(fatores_):
        fatores_ = [{cb.ELU: gama, cb.CARACTERISTICA: 1.0, cb.FREQUENTE: psi1}.get(c.finalidade, 0.0) for c in combs]
    grupos = grupos_da_fundacao(edificio)
    do_grupo = [(g, set(_que_pedem(casos, por_caso, g))) for g in grupos]
    novas, mais = [], {}
    for c, f in zip(combs, fatores_):
        antes = acoes.get(c.nome)
        if not f or not antes:
            continue
        for caso in casos:
            ids = set().union(*(g for g, pedem in do_grupo if caso in pedem))
            com = {p: e + por_caso[caso][p] * f if p in por_caso[caso] else e for p, e in antes.items() if p in ids}
            if com:
                nome = f"{c.nome} com {nomes[caso]}".replace(", a ", " a ")                       # os relatórios separam as combinações por vírgula
                novas.append(replace(c, nome=nome, parcelas=(*c.parcelas, (caso, f))))
                mais[nome] = com
    return novas, mais, dict.fromkeys(casos, cb.VARIAVEL)


def quem_nao_recebe(edificio) -> list[tuple[str, str]]:
    """[(id da macro, aviso)]: as peças que se dimensionam sem a carga concentrada. Ela está na verificação dos perfis de aço e nas ações das sapatas,
    dos blocos e das brocas, fora dos casos do pórtico."""
    from estructo.fundacoes.radier import lajes_radier
    from estructo.modelo import barras_de_aco as ba
    from estructo.unidades import formatar_numero as num
    por_macro: dict[str, tuple] = {}
    for c, v, _face in _com_a_carga(edificio):
        por_macro.setdefault(c.id, (c.nome, v["carga_concentrada"]))
    concreto = [x for x in (*edificio.pilares, *(v for p in edificio.pavimentos for v in p.vigas)) if not ba.de_aco(x)]
    saida = []
    tubuloes = [t for p in edificio.pavimentos for t in p.tubuloes]
    fundacoes = any(p.sapatas or p.blocos or p.tubuloes for p in edificio.pavimentos)
    for ident, (nome, forca) in por_macro.items():
        pecas = ([f"nas peças de concreto ({ba._nomes(concreto)})"] if concreto else []) + (["no radier"] if lajes_radier(edificio) else []) + \
            ([f"nos tubulões ({ba._nomes(tubuloes)})"] if tubuloes else []) + (["na interação solo-estrutura (recalques, estacas e sapatas em malha)"] if fundacoes else []) + ["na planta de cargas"]
        onde = f"{', '.join(pecas[:-1])} nem {pecas[-1]}" if len(pecas) > 1 else pecas[0]
        saida.append((ident, f"{nome}: a carga concentrada de {num(forca, 1)} kN não entra {onde}. Some-a à mão ao dimensionar"))
    return saida


def assinatura(edificio, pavimento_id: str | None = None) -> list:
    """Os números da carga nas peças do pavimento ou, sem ele, nas barras soltas. Vazia sem carga concentrada."""
    por_id = {v.id for p in edificio.pavimentos if p.id == pavimento_id for v in p.vigas}
    vigas = {v.id for p in edificio.pavimentos for v in p.vigas}
    return sorted([p.peca_id, p.ocorrencia, "carga concentrada", round(p.x, 6), round(p.forca, 6)] for p in posicoes(edificio)
                  if (p.peca_id in por_id if pavimento_id else p.peca_id not in vigas))
