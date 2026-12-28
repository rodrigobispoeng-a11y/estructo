"""AS.2p e AS.2t: o peso dos degraus e das outras chapas soldadas na peça do IFC, como carga nas barras dela (D-4470). Sem Qt.

Cada chapa desce pelos perfis em que se apoia, como placa rígida sobre apoios iguais: em dois perfis é a alavanca. Na barra, as chapas iguais e no mesmo
passo, como os degraus, viram uma faixa com o peso e o centro delas; o piso do patamar é uma faixa do tamanho dele, e as outras, cargas concentradas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from itertools import pairwise

import numpy as np

from estructo.aco.materiais import MASSA_ESPECIFICA, PESO_ESPECIFICO
from estructo.modelo import cargas_3d as c3

KN_POR_KG = PESO_ESPECIFICO / MASSA_ESPECIFICA               # o do peso próprio das barras, para dizer o peso em kg
ACO, CONCRETO = PESO_ESPECIFICO * 1e-9, 25.0e-9              # kN/mm³; o concreto simples e armado da NBR 6120
ALINHADOS = 0.10                                             # da largura do conjunto de apoios ao comprimento dele: abaixo, estão numa reta só
EM_PE = math.sin(math.radians(10.0))                         # da vertical: a barra mais em pé que isto tem a abscissa medida ao longo dela
MESMO_LUGAR, MESMO_PASSO = 0.005, 0.010                      # m
MESMO_PESO = 0.02                                            # entre chapas iguais
MIUDAS = 0.05                                                # do peso na barra: as menores, até esta parte dele, somam nas outras
LARGA = 0.60                                                 # m ao longo da barra: a chapa maior, como o piso do patamar, não é carga num ponto
# `leitura_do_peso` do detalhamento: a leitura que passou a olhar também a peça de um perfil só (AS.2t) e a que divide a chapa solta entre dois (AS.2u)
DE_UM_PERFIL, SOLTA_DIVIDIDA = 1, 2
NA_MESMA_RETA = 0.005                                        # m: entre os trechos do perfil que uma barra que chega no meio dele partiu
EMPATE = 10.0                                                # mm: entre as distâncias da chapa solta a dois perfis
NA_SERIE = 3                                                 # chapas, no mínimo, para virar faixa


@dataclass
class ChapaLida:
    """Nos eixos da peça, em mm."""
    kn: float
    centro: tuple
    apoios: list = field(default_factory=list)               # o ponto de cada perfil, no eixo dele, em que ela se apoia
    cobre: list = field(default_factory=list)                # e quanto do perfil ela cobre
    solta: bool = False                                      # não encosta em nada no arquivo


def abscissa(a: np.ndarray, b: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Do ponto `a` ao lugar de `q` na reta `ab`. Na inclinada, `q` desce na vertical dele: a carga fica onde está em planta. `q`: um ponto ou vários."""
    n = float(np.linalg.norm(b - a))
    d = (b - a) * (1.0, 1.0, 0.0)
    if np.linalg.norm(d) < EM_PE * n:
        d = b - a
    return (q - a) @ d / float(d @ d) * n


def partes(centro: np.ndarray, apoios: np.ndarray) -> np.ndarray:
    """A parte do peso em cada apoio da placa rígida, em planta; os quase numa reta valem como numa reta. O que ela levantaria não puxa para cima: os outros ficam com tudo."""
    p = apoios[:, :2] - apoios[:, :2].mean(0)
    r = 1.0 / len(p) + p @ np.linalg.pinv(p.T @ p, rcond=ALINHADOS ** 2) @ (centro[:2] - apoios[:, :2].mean(0))
    r = np.maximum(r, 0.0)
    return r / r.sum()


def lancar(chapas: list[tuple[float, np.ndarray, np.ndarray, np.ndarray]], barras: list[tuple]) -> float:
    """Põe em cada barra a carga das chapas da peça e devolve os kN que ficam em perfil sem barra, o que não se liga à estrutura. `chapas`: [(kN, centro,
    apoios, quanto cobre em cada um)]; `barras`: [(barra ou None, pontas do perfil)], tudo em metros no edifício."""
    na_barra: dict[int, list] = {}
    fora_das_barras = 0.0
    for kn, centro, apoios, cobre in chapas:
        r = partes(centro, apoios)
        fora = (centro - r @ apoios) * (1.0, 1.0, 0.0)       # o espelho na borda do degrau: ao longo da barra, o peso fica onde a chapa está
        for parte, q, n in zip(r, apoios, cobre):
            if parte > 1e-9:
                for k, meio, cobre_dela, dela in _nos_trechos([x[1] for x in barras], q, float(n)):
                    na_barra.setdefault(k, []).append((meio + fora, float(parte * kn) * dela, cobre_dela))
    for k, cargas in na_barra.items():
        b = barras[k][0]
        if b is None:
            fora_das_barras += sum(x[1] for x in cargas)
        else:
            a, c = np.array(b.inicio), np.array(b.fim)
            dela = [(min(max(float(abscissa(a, c, q)), 0.0), b.comprimento), kn, n) for q, kn, n in cargas]
            larga = min(LARGA, b.comprimento / 2)            # no trecho curto da peça curva, a que cobre mais da metade dele
            b.cargas_3d += em_faixas([x[:2] for x in dela if x[2] <= larga], b.comprimento, [x for x in dela if x[2] > larga])
    return fora_das_barras


def _nos_trechos(trechos: list[np.ndarray], q: np.ndarray, n: float) -> list[tuple[int, np.ndarray, float, float]]:
    """[(trecho, o meio, quanto cobre dele, a parte do peso)] da chapa que cobre `n` em volta de `q`: o perfil que um nó no meio partiu em várias barras leva
    em cada uma o pedaço que está nela."""
    perto = min(range(len(trechos)), key=lambda k: _longe(trechos[k], q))
    a, b = trechos[perto]
    u, saida = (b - a) / np.linalg.norm(b - a), []
    for k, t in enumerate(trechos if n > 0.0 else ()):
        s = (t - q) @ u
        if np.linalg.norm(t - q - s[:, None] * u, axis=1).max() < NA_MESMA_RETA:
            de, ate = max(float(s.min()), -n / 2), min(float(s.max()), n / 2)
            if ate - de > NA_MESMA_RETA:
                saida.append((k, q + u * (de + ate) / 2, ate - de))
    total = sum(x[2] for x in saida)
    return [(*x, x[2] / total) for x in saida] or [(perto, q, n, 1.0)]


def _longe(pontas: np.ndarray, q: np.ndarray) -> float:
    a, u = pontas[0], pontas[1] - pontas[0]
    return float(np.linalg.norm(a + u * min(1.0, max(0.0, float((q - a) @ u / (u @ u)))) - q))


def em_faixas(cargas: list[tuple[float, float]], comprimento: float, largas: list[tuple[float, float, float]] = ()) -> list[c3.CargaNaBarra]:
    """[(m, kN)] das chapas numa barra → as cargas dela, com o mesmo peso. `largas`: [(m, kN, quanto ela cobre da barra)]."""
    total, somadas = sum(x[1] for x in (*cargas, *largas)), 0.0
    if total <= 0.0:
        return []
    grupos = sorted(_iguais(sorted(cargas, key=lambda c: (c[1], c[0]))), key=lambda g: sum(w for _s, w in g))
    while grupos and somadas + (w := sum(x[1] for x in grupos[0])) <= MIUDAS * total:      # as iguais juntas: tirar um degrau da série mudaria o centro
        somadas += w
        grupos.pop(0)
    fator = total / (total - somadas)
    series: list[tuple[int, float, list]] = []               # [(quantas, passo, [(centro, kN)])]: degraus e espelhos juntos
    soltas: list[tuple[float, float]] = []
    for grupo in sorted(grupos, key=lambda g: g[0][1]):
        for serie in _no_passo(grupo):
            n, passo = len(serie), (serie[-1][0] - serie[0][0]) / max(len(serie) - 1, 1)
            if n < NA_SERIE:
                soltas += serie
                continue
            s, w = sum(s for s, _w in serie) / n, sum(w for _s, w in serie)
            for m, outro, xs in series:
                if m == n and abs(outro - passo) < MESMO_PASSO and abs(xs[0][0] - s) < passo:
                    xs.append((s, w))
                    break
            else:
                series.append((n, passo, [(s, w)]))
    saida = []
    for n, passo, xs in series:
        w = sum(x[1] for x in xs)
        s = sum(x[0] * x[1] for x in xs) / w
        saida.append(_faixa(s, fator * w, n * passo, comprimento))
    saida += [_faixa(s, fator * w, n, comprimento) for s, w, n in largas]
    saida += [c3.CargaNaBarra(c3.CONCENTRADA, round(fator * w, 4), inicio=round(s, 4) + 0.0) for s, w in _juntas(soltas)]
    return sorted(saida, key=lambda c: (c.inicio, c.tipo))


def _faixa(s: float, w: float, cobre: float, comprimento: float) -> c3.CargaNaBarra:
    """`w` kN em volta de `s`, sem passar das pontas da barra: perto delas a faixa encurta dos dois lados e o centro fica."""
    meia = min(cobre / 2, s, comprimento - s)
    if 2 * meia < MESMO_PASSO:                               # a chapa que só passa da ponta do perfil
        return c3.CargaNaBarra(c3.CONCENTRADA, round(w, 4), inicio=round(s, 4) + 0.0)
    return c3.CargaNaBarra(c3.FAIXA, round(w / (2 * meia), 4), inicio=round(s - meia, 4) + 0.0, fim=round(s + meia, 4))


def _iguais(cargas: list) -> list[list]:
    """`cargas` do menor peso para o maior, em grupos do mesmo peso."""
    grupos: list[list] = []
    for c in cargas:
        if grupos and c[1] <= grupos[-1][0][1] * (1 + MESMO_PESO):
            grupos[-1].append(c)
        else:
            grupos.append([c])
    return grupos


def _no_passo(grupo: list) -> list[list]:
    """As cargas iguais em séries de mesmo passo, da ponta para o meio."""
    series: list[list] = []
    for c in _juntas(sorted(grupo)):
        x = series[-1] if series else None
        if x is not None and (len(x) == 1 or abs((c[0] - x[-1][0]) - (x[1][0] - x[0][0])) < MESMO_PASSO):
            x.append(c)
        elif x is not None and len(x) == 2:                  # a primeira é que estava fora do passo
            series[-1:] = [x[:1], [x[1], c]]
        else:
            series.append([c])
    return series


def _juntas(cargas: list) -> list[tuple[float, float]]:
    """Uma carga só em cada lugar."""
    saida: list[tuple[float, float]] = []
    for s, w in sorted(cargas):
        if saida and s - saida[-1][0] < MESMO_LUGAR:
            t, v = saida[-1]
            saida[-1] = (s * w + t * v) / (w + v), w + v
        else:
            saida.append((s, w))
    return saida


# --- o que a leitura pôs nas barras ----------------------------------------------------------------------------------------------
def registro(barras) -> dict[str, list]:
    """Do edifício recém-lido, em que as cargas das barras são só estas: o que o detalhamento guarda para a revisão do arquivo."""
    return {b.id: [(c.tipo, c.valor, c.inicio, c.fim) for c in b.cargas_3d] for b in barras if b.cargas_3d}


def _a_mesma(c: c3.CargaNaBarra, r) -> bool:
    """Sem o arredondamento do arquivo e o das unidades da tela."""
    tipo, valor, inicio, fim = r
    return (c.tipo, c.direcao, c.natureza, c.caso) == (tipo, c3.VERTICAL, c3.NATUREZAS_CARGA[0], "") and not c.projetada and (c.fim is None) == (fim is None) and \
        abs(c.valor - valor) <= 0.005 * valor + 1e-4 and abs(c.inicio - inicio) < 0.003 and abs((c.fim or 0.0) - (fim or 0.0)) < 0.003


def sem_as_do_arquivo(cargas: list, lidas: list) -> list | None:
    """As cargas da barra que não são as `lidas`; None se alguma destas foi mudada ou apagada no programa: aí o peso é do usuário."""
    sobram = list(cargas)
    for r in lidas:
        k = next((k for k, c in enumerate(sobram) if _a_mesma(c, r)), None)
        if k is None:
            return None
        sobram.pop(k)
    return sobram


def iguais(a: list, b: list) -> bool:
    """Dois registros da mesma barra."""
    return sem_as_do_arquivo([c3.CargaNaBarra(t, v, inicio=i, fim=f) for t, v, i, f in a], b) == []


def da_outra_ponta(registro_: list, comprimento: float) -> list:
    """O registro da barra medido do fim dela."""
    cargas = c3.invertidas([c3.CargaNaBarra(t, v, inicio=i, fim=f) for t, v, i, f in registro_], comprimento)
    return [(c.tipo, c.valor, round(c.inicio, 4) + 0.0, None if c.tipo in c3.PONTUAIS else round(comprimento if c.fim is None else c.fim, 4)) for c in cargas]


def aviso(detalhamento, ids) -> str:
    """O peso que as chapas põem nas barras `ids`, por peça; vazio sem nenhum."""
    texto = _por_peca(detalhamento, ids)
    return texto and ("o peso dos degraus e das outras chapas soldadas entrou como carga permanente nas barras destas peças: " + texto +
                      ". A sobrecarga não vem no arquivo: lance-a nas barras. Se o degrau é de grade e o arquivo o traz maciço, corrija o peso.")


def aviso_do_que_falta(detalhamento, ids) -> str:
    """Na revisão: as barras que ficam com o que têm, porque foram lidas sem o peso ou porque ele foi mudado no programa."""
    texto = _por_peca(detalhamento, ids, com_zero=True)
    return texto and ("o peso dos degraus e das outras chapas soldadas no arquivo não foi lançado nas barras que já estavam no edifício sem ele, ou em que ele foi "
                      "mudado no programa; confira a carga destas peças: " + texto + ".")


def _por_peca(detalhamento, ids, com_zero: bool = False) -> str:
    from estructo.bim.barras_do_ifc import _ate_doze
    from estructo.bim.leitura_aco_ifc import _natural
    nomes = []
    for p in detalhamento.pecas:
        for x in p.lugares:
            kn = sum(v * (1.0 if f is None else f - i) for e in x.elementos if e in ids for _t, v, i, f in detalhamento.peso_das_chapas.get(e, ()))
            if kn or com_zero and ids & set(x.elementos):
                nomes.append((_natural(p.marca), f"{p.marca} ({kn / KN_POR_KG:.0f} kg)"))
    return _ate_doze([n for _m, n in sorted(nomes)])


# --- da geometria às chapas ----------------------------------------------------------------------------------------------------------
def ler(chapas: list, perfis: list[tuple], outros: list, encostam, solido) -> list[ChapaLida]:
    """As chapas em mm no edifício. `perfis`: [(corpo, pontos do eixo)] dos que podem ser barra; `outros`: os perfis curtos ou desconhecidos,
    que passam adiante a chapa que se apoia neles; `encostam` e `solido`: as contas da leitura do arquivo."""
    apoios, na_curva = [], {}
    for k, c in enumerate((*chapas, *outros)):
        dela = [np.array(eixo) for p, eixo in perfis if encostam(c, p)]
        apoios.append([_no_eixo(eixo, c.pontos) for eixo in dela])
        if len(dela) == 1 and len(dela[0]) > 2:
            na_curva[k] = _na_curva(dela[0], c.pontos)
    vizinhas = {}
    faltam = [k for k, x in enumerate(apoios) if not x]
    while faltam:                                            # a chapa presa só noutra desce pelos apoios dela
        achados = {}
        for k in faltam:
            if k not in vizinhas:
                c = (*chapas, *outros)[k]
                vizinhas[k] = [j for j, d in enumerate((*chapas, *outros)) if j != k and encostam(c, d)]
            if de_la := [q for j in vizinhas[k] for q in apoios[j]]:
                achados[k] = de_la
        if not achados:
            break
        for k, x in achados.items():
            apoios[k] = x
        faltam = [k for k in faltam if k not in achados]
    saida = []
    for k, (c, x) in enumerate(zip(chapas, apoios)):
        kn, centro = solido(c)
        cobre = sum(n for _q, n in na_curva.get(k, ()))
        if cobre > 1000.0 * LARGA:                           # a que acompanha a peça curva: em cada trecho dela, o pedaço que está nele
            ao_lado = np.zeros(3)
            if _em_pe(np.array([q for q, _n in na_curva[k]])):              # a chapa por cima da curva em pé está um pouco adiante do eixo
                ao_lado = centro - sum(q * n for q, n in na_curva[k]) / cobre
            saida += [ChapaLida(kn * n / cobre, q + ao_lado, [q], [n]) for q, n in na_curva[k]]
            continue
        solta, x = not x, x or _mais_perto([np.array(eixo) for _p, eixo in perfis], centro)
        saida.append(ChapaLida(kn, centro, *map(list, zip(*x)), solta))
    return saida


def _mais_perto(eixos: list[np.ndarray], centro: np.ndarray) -> list[tuple[np.ndarray, float]]:
    """AS.2u: a chapa solta das outras no arquivo vai ao perfil mais perto, ou a todos os que estão à mesma distância. Decidido nos eixos do arquivo, não muda com o
    giro do edifício no programa."""
    pontos = []
    for eixo in eixos:
        a, d = eixo[:-1], np.diff(eixo, axis=0)
        q = a + np.clip(((centro - a) * d).sum(1) / (d * d).sum(1), 0.0, 1.0)[:, None] * d
        pontos.append(min(q, key=lambda x: float(np.linalg.norm(x - centro))))
    longe = [float(np.linalg.norm(q - centro)) for q in pontos]
    return [(q, 0.0) for q, n in zip(pontos, longe) if n < min(longe) + EMPATE]


def _no_eixo(eixo: np.ndarray, pontos: np.ndarray) -> tuple[np.ndarray, float]:
    """(o meio, o comprimento) do trecho do eixo do perfil coberto pela chapa; no curvo, o trecho mais perto do meio dela."""
    meio = (pontos.min(0) + pontos.max(0)) / 2
    a, b = min(pairwise(eixo), key=lambda t: _longe(np.array(t), meio))
    n = float(np.linalg.norm(b - a))
    s = np.clip(abscissa(a, b, pontos), 0.0, n)
    return a + (b - a) * float(s.min() + s.max()) / 2 / n, float(s.max() - s.min())


def _em_pe(eixo: np.ndarray) -> bool:
    """O eixo da peça curva é reto em planta."""
    p = eixo[:, :2] - eixo[:, :2].mean(0)
    return float(np.linalg.svd(p, compute_uv=False)[-1]) < 1.0 if len(p) > 1 else False


def _na_curva(eixo: np.ndarray, pontos: np.ndarray) -> list[tuple[np.ndarray, float]]:
    """[(o meio, o comprimento)] do que a chapa cobre de cada trecho do perfil curvo, do primeiro ao último ponto dela no desenvolvimento dele."""
    a, d = eixo[:-1], np.diff(eixo, axis=0)
    n = np.linalg.norm(d, axis=1)
    de = np.concatenate(([0.0], np.cumsum(n)))
    t = np.clip(((pontos[:, None] - a) * d).sum(2) / n ** 2, 0.0, 1.0)
    k = np.linalg.norm(a + t[..., None] * d - pontos[:, None], axis=2).argmin(1)
    s = de[k] + t[np.arange(len(pontos)), k] * n[k]
    saida = []
    for j in range(len(d)):
        x, y = max(float(s.min()), de[j]), min(float(s.max()), de[j + 1])
        if y > x:
            saida.append((a[j] + d[j] * ((x + y) / 2 - de[j]) / n[j], float(y - x)))
    return saida
