"""As vigas de aço como a vista 3D as mostra (MET.20b): o perfil do catálogo varrido ao longo do eixo, cortado na face dos
apoios. Sem Qt.

Só a vista (3D, perspectivas, IFC e viewer) usa estes sólidos; planta e cargas seguem no prisma da caixa do perfil, de
`geometria.solidos`. No pilar a viga para onde o eixo dela encontra o perfil: a mesa ou a alma. Na viga de aço que a
apoia, para na alma, com a mesa recortada onde as duas se cruzam. A folga e o recorte de fabricação são da ligação
(MET.10 em diante), não daqui. A viga de aço não recorta a laje, que passa por cima dela.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, replace
from functools import lru_cache
from types import SimpleNamespace

import numpy as np

from estructo.geometria import boca_de_lobo as bl
from estructo.geometria import poligonos as pg
from estructo.geometria.abertura_na_alma import furar
from estructo.geometria.guardados import Guardados
from estructo.geometria.solidos import (COR_ACO, Prisma, _desnivel_auxiliar, deslocamento_do_centroide, eixo_no_centroide,
                                        faixas_da_polilinha, solidos_do_pilar)
from estructo.modelo.perfis_metalicos import ao_mudar

COSSENO_DO_CORTE = 0.3   # o de `modelo.ligacoes_modelo`
PEDACOS_DO_ARCO = 16     # no mínimo, na peça curva do 3D (AS.4c)
SOBRA = 0.02             # m: pedaço menor que isto entre dois apoios não é barra
NO_ARCO = 0.001                  # m: o que os trechos retos do perfil curvo se afastam dele; menos que a folga até a qual as peças se soldam (AS.4q)
ESTICA = 1.50            # m que a barra ou o pilar cresce até o corte de uma ligação: o pilar do joelho sobe até a mesa de cima da viga (AS.4h)
ALCANCE = 0.50           # m em volta do eixo: o que muda ali pode mudar a ponta da barra


_BARRAS, _VIGAS, _NA_REPETICAO, _PEDACOS = Guardados(1 << 14), Guardados(1 << 13), Guardados(1 << 14), Guardados(1 << 13)          # MT.1
for _guardados in (_BARRAS, _VIGAS, _NA_REPETICAO, _PEDACOS):
    ao_mudar(_guardados.limpar)


def das_vigas(edificio, somente=None, inteiras: bool = False) -> dict[str, list[Prisma]]:
    """Viga de aço → as barras dela, de apoio a apoio, em cada repetição do pavimento. `inteiras`: sem o que as ligações cortam (MET.28)."""
    from estructo.modelo.ligacoes_modelo import dos_perfis
    ligadas = {} if inteiras else dos_perfis(edificio)
    pilares = None
    saida: dict[str, list[Prisma]] = {}
    for pav in edificio.pavimentos:
        pedidas = [v for v in pav.vigas if _tem_secao(v) and (somente is None or v.id in somente)]
        if pedidas:
            if pilares is None:
                pilares = _pilares(edificio, ligadas)
            saida.update(das_vigas_do_pavimento(edificio, pav, pedidas, pilares, ligadas))
    return saida


def das_vigas_do_pavimento(edificio, pav, vigas, pilares=None, ligadas=None) -> dict[str, list[Prisma]]:
    """`vigas`: as de aço a montar, também uma que ainda não está no pavimento (a prévia do lançamento)."""
    from estructo.geometria.solidos_pecas import _na_repeticao
    from estructo.modelo import pavimento_tipo as pt
    if pilares is None:
        pilares = _pilares(edificio, ligadas or {})
    por_id = {v.id: v for v in pav.vigas}
    saida: dict[str, list[Prisma]] = {}
    for inst in edificio.instancias_de(pav.id):
        for viga in vigas:
            v = pt.ler(viga, pav.id, inst.indice)
            nivel = inst.cota - _desnivel_auxiliar(edificio, pav.id, v)
            das_ligacoes = _nesta_repeticao(v, nivel, ligadas.get(viga.id)) if ligadas else None
            if das_ligacoes:
                v = _ate_a_ligacao(v, das_ligacoes[0])
            apoios = _pilares_no_caminho(v, nivel, pilares)
            apoios += [_viga_de_apoio(edificio, pav.id, pt.ler(por_id[i], pav.id, inst.indice), inst.cota - nivel)
                       for i in v.apoios if i in por_id and i != v.id and not (v.id in por_id[i].apoios and v.id > i)]
            # as repetições iguais têm as mesmas barras, noutra cota
            chave = repr((v.id, getattr(v, "nome", ""), pav.id, v.pontos, v.perfil, v.b, v.h, v.dfs, v.dfs_fim, v.excentricidade, v.alinhamento, apoios,
                          das_ligacoes))
            barras = _VIGAS(chave, lambda v=v, apoios=apoios, das=das_ligacoes: _barras(v, pav.id, apoios, das))
            saida.setdefault(viga.id, []).extend(_NA_REPETICAO(
                (id(barras), inst.indice, repr(nivel)), lambda i=inst.indice, z=nivel, bs=barras: [_na_repeticao(p, i, z) for p in bs], (barras,)))
    return saida


def _pilares(edificio, ligadas) -> list[Prisma]:
    """Os que param a viga. O que acaba numa tampa embaixo dela, por ligação, não para (MET.14k3)."""
    saida = []
    for p in edificio.pilares:
        dele = solidos_do_pilar(edificio, p)
        x = ligadas.get(p.id)
        if x is not None and x.cortes and dele:
            antes, depois = faixas_do_pilar(x.cortes, max(q.z1 for q in dele))[1]
            if depois < antes - pg.TOL:
                dele = do_pilar(edificio, p, dele, ligadas)
        saida += dele
    return saida


def _nesta_repeticao(v, nivel: float, x) -> tuple[list, list, list, list] | None:
    """(cortes, recortes, bocas de lobo, aberturas na alma) das ligações na altura desta repetição: os pontos em planta e, nas bocas e nas aberturas, com a altura contada do nível."""
    if x is None:
        return None
    pontos = [tuple(map(float, p)) for p in v.pontos]
    plano = _comprimento(pontos)
    queda = 0.0 if v.dfs_fim is None else float(v.dfs_fim) - float(v.dfs)

    def aqui(p) -> bool:
        from shapely.geometry import LineString, Point
        s = LineString(pontos).project(Point(p[:2])) if queda else 0.0
        return abs(p[2] - (nivel - float(v.dfs) - (queda * s / plano if queda else 0.0) - v.h / 2)) < v.h / 2
    cortes = [(a[:2], b[:2], n) for a, b, n in x.cortes if aqui(a)]
    recortes = [(a[:2], b[:2], *resto) for a, b, *resto in x.recortes if aqui(a)]
    bocas = [(_ao_nivel(a, nivel), _ao_nivel(o, nivel), eixo, raio) for a, o, eixo, raio in x.bocas if aqui(a)]
    aberturas = [(_ao_nivel(a, nivel), _ao_nivel(b, nivel), *resto) for a, b, *resto in x.vazios if aqui(a)]
    return (cortes, recortes, bocas, aberturas) if cortes or recortes or aberturas else None


def _ao_nivel(p, nivel: float) -> tuple:
    return p[0], p[1], round(p[2] - nivel, 7) + 0.0


def _ate_a_ligacao(v, cortes):
    """A viga cujo eixo lançado acaba antes da chapa (na alma do pilar U, fora do centro da seção) segue até ela (MET.28c)."""
    pontos = [tuple(map(float, p)) for p in v.pontos]
    plano, falta = _comprimento(pontos), [0.0, 0.0]
    for k, (p, q) in enumerate(((pontos[0], pontos[1]), (pontos[-1], pontos[-2]))):
        n = math.dist(p, q)
        fora = [(a - b) / n for a, b in zip(p, q)] if n > pg.TOL else [0.0, 0.0]
        for a, b, _n in cortes:
            ate, alem = (sum((c - o) * d for c, o, d in zip(x, p, fora)) for x in (a, b))
            if pg.TOL < ate < alem and ate <= ALCANCE:
                falta[k] = max(falta[k], ate)
        if falta[k]:
            pontos[-k] = tuple(o + falta[k] * d for o, d in zip(p, fora))
    if not any(falta):
        return v
    nova = copy.copy(v)
    nova.pontos = pontos
    if v.dfs_fim is not None:
        queda = (float(v.dfs_fim) - float(v.dfs)) / plano
        nova.dfs, nova.dfs_fim = float(v.dfs) - queda * falta[0], float(v.dfs_fim) + queda * falta[1]
    return nova


def caimento(viga, prisma) -> float:
    """m que a viga desce por metro em planta, na repetição de `prisma`; zero na horizontal."""
    from estructo.modelo import pavimento_tipo as pt
    v = pt.ler(viga, prisma.pavimento_id, prisma.ocorrencia)
    queda = 0.0 if v.dfs_fim is None else float(v.dfs_fim) - float(v.dfs)
    return queda / _comprimento(v.pontos) if abs(queda) > 1e-6 else 0.0


def reta_inclinada(viga, prisma, x=None) -> Trecho | None:
    """O eixo da barra de uma viga inclinada e reta, pelo centro da seção, com a normal do corte de cada ponta: a prumo na face do apoio
    ou como a ligação do modelo a corta (`x`: `ligacoes_modelo.NoPerfil`). None: horizontal ou com o eixo quebrado."""
    from estructo.aco.fabricacao import _cantos
    from estructo.modelo import pavimento_tipo as pt
    v = pt.ler(viga, prisma.pavimento_id, prisma.ocorrencia)
    if v.dfs_fim is None or abs(v.dfs_fim - v.dfs) < 1e-6 or len(_cantos(prisma.contorno)) != 4 or not getattr(prisma, "vertices", ()):
        return None
    (x0, y0), (x1, y1) = v.pontos[0], v.pontos[-1]
    plano = _comprimento(v.pontos)
    if math.dist((x0, y0), (x1, y1)) < plano - 1e-4:
        return None
    d = np.array([x1 - x0, y1 - y0]) / plano
    sobe = -(float(v.dfs_fim) - float(v.dfs)) / plano
    q = np.array(prisma.vertices, float)
    s = q[:, :2] @ d
    planta = np.array(prisma.contorno, float)
    lado = np.array([-d[1], d[0]])
    u = (float((planta @ lado).min()) + float((planta @ lado).max())) / 2
    ss = float((planta @ d).min()), float((planta @ d).max())
    # o topo do perfil é uma reta em toda a barra; o centro fica meia altura abaixo, medida a prumo
    alto = float((q[:, 2] - sobe * s).max()) - v.h / 2 * math.hypot(1.0, sobe)
    a, b = (np.array([*(k * d + u * lado), alto + sobe * k]) for k in ss)
    normais = []
    for ponta in (a, b):
        n = next((n for p, z, n in (x.cortes if x is not None else ()) for c in (p, z) if math.dist(c, ponta) < 0.005), None)
        n = np.array([*d, 0.0]) if n is None else np.array(n, float)
        normais.append(n if n[:2] @ d > 0 else -n)
    return Trecho(*(tuple(t.tolist()) for t in (a, b, *normais)))


def perto(edificio, prismas) -> set[str]:
    """As vigas de aço que podem mudar de ponta com estes pilares e vigas."""
    caixas = [p.caixa for p in prismas if p.tipo in ("Pilar", "Viga")]
    saida = set()
    for v in (v for pav in edificio.pavimentos for v in pav.vigas if caixas and _tem_secao(v)):
        xs, ys = zip(*v.pontos)
        x0, y0, x1, y1 = min(xs) - ALCANCE, min(ys) - ALCANCE, max(xs) + ALCANCE, max(ys) + ALCANCE
        if any(c[0] < x1 and x0 < c[3] and c[1] < y1 and y0 < c[4] for c in caixas):
            saida.add(v.id)
    return saida


def _tem_secao(viga) -> bool:
    from estructo.modelo.perfis_metalicos import catalogo
    return bool(viga.perfil) and viga.perfil in catalogo() and len(viga.pontos) > 1


@dataclass(frozen=True)
class Trecho:
    """Um pedaço da barra como ela se monta: do ponto `a` ao ponto `b` do eixo, com a normal dos cortes de cada ponta. `perfil`: vazio, o da
    barra; na terça com transpasse, o do vão (MET.9k)."""
    a: tuple
    b: tuple
    na: tuple
    nb: tuple
    t0: float = 0.0                  # as frações da barra em `a` e em `b`: a altura variável muda entre elas (AS.4b)
    t1: float = 1.0
    giro: float = 0.0                                        # a mais no giro da seção (MET.29h), para a barra encostada na chapa não rodar
    perfil: str = ""                 # o do vão, na terça com transpasse (MET.9i)


def eixos_do_trecho(barra, t: Trecho) -> tuple:
    """Os eixos locais do trecho. Na altura variável são os da linha lançada: as seções ficam no esquadro dela, e o eixo de `a` a `b`, inclinado,
    só diz onde está o meio de cada uma. No perfil curvo são os da seção do meio do trecho."""
    from estructo.modelo.barras_metalicas import arco_montado, eixos_locais
    if (arco := arco_montado(barra)) is not None:
        return eixos_no_arco(barra, arco, arco.a0 + arco.abertura * (t.t0 + t.t1) / 2)
    from estructo.modelo.perfis_metalicos import perfil
    return eixos_locais(barra.inicio, barra.fim, barra.angulo) if perfil(barra.perfil).alturas else eixos_locais(t.a, t.b, barra.angulo + t.giro)


def _desvios(x, a, b) -> list:
    """O desvio de cada ponta. Com chapa de nó numa só, a barra inteira vai para a face da chapa, sem entortar (MET.29h); a outra ponta só fica na linha lançada quando
    outra ligação a corta ali. O suporte (MET.9m) já diz o da terça inteira e o que sobe em cada ponta das barras presas nela."""
    from estructo.modelo.ligacoes_modelo import INTEIRA
    postas = [x.desvios.get(k) for k in (0, 1)]
    ds = [np.array(x.desvio(k), float) for k in (0, 1)]
    if INTEIRA in x.desvios or postas[0] is None and postas[1] is None or None not in postas:
        return ds
    k = 0 if postas[0] is None else 1                         # a ponta sem chapa
    livre, chapa = (a, b) if k == 0 else (b, a)
    if not any(math.dist((np.array(p) + np.array(q)) / 2, livre) < math.dist((np.array(p) + np.array(q)) / 2, chapa) for p, q, _n in x.cortes):
        ds[k] = ds[k] + np.array(postas[1 - k], float)
    return ds


def _giro_do_desvio(barra, a, b) -> float:
    """Quanto girar a seção para a altura dela ficar onde a barra foi lançada. Os eixos saem da projeção horizontal da barra, que na barra a prumo muda toda com
    qualquer inclinação: o montante com chapa numa ponta só rodaria em torno do próprio eixo."""
    from estructo.modelo import barras_metalicas as bm
    d0, d = np.array(barra.fim, float) - np.array(barra.inicio, float), b - a
    if np.linalg.norm(np.cross(d0, d)) < 1e-9 * (d0 @ d0):
        return 0.0
    return math.remainder(bm.giro_para(a, b, bm.eixos_locais(barra.inicio, barra.fim, barra.angulo)[2]) - barra.angulo, 2 * math.pi)


def eixos_no_arco(barra, arco, a: float) -> tuple:
    from estructo.modelo.barras_metalicas import eixos_locais
    return tuple(arco.girar(e, a) for e in eixos_locais(barra.inicio, barra.fim, barra.angulo))


def arco_cortado(barra, x=None) -> tuple:
    """AS.4f: (o arco do perfil de ponta a ponta, sem o que as ligações `x` cortam; a normal do corte em cada ponta, None no esquadro). Cada corte
    tira a ponta que está do lado do fim dele: no meio do arco não há corte."""
    from dataclasses import replace as com

    from estructo.modelo.barras_metalicas import arco_montado
    arco = arco_montado(barra)
    lidos: tuple[list, list] = ([], [])
    for p, q, n in x.cortes if x is not None else ():
        k = 0 if math.dist(q, arco.ponto(arco.a0)) < math.dist(q, arco.ponto(arco.a1)) else 1
        a = no_plano(arco, p, n)
        cos = sum(u * v for u, v in zip(arco.girar(arco.x, a), n))
        lidos[k].append((a, tuple(math.copysign(1.0, cos) * v for v in n) if 0.3 < abs(cos) < 1.0 - 1e-9 else None))
    a0, n0 = max(lidos[0], default=(arco.a0, None), key=lambda c: c[0])                      # de dois cortes na mesma ponta, o que tira mais
    a1, n1 = min(lidos[1], default=(arco.a1, None), key=lambda c: c[0])
    return com(arco, a0=a0, a1=a1), (n0, n1)


def pontas_cortadas(barra, x) -> tuple[bool, bool]:
    """AS.4f: se uma ligação já dá o fim de cada ponta do perfil curvo."""
    from estructo.modelo.barras_metalicas import arco_montado
    arco = arco_montado(barra)
    do_comeco = [math.dist(q, arco.ponto(arco.a0)) < math.dist(q, arco.ponto(arco.a1)) for _p, q, _n in x.cortes]
    return any(do_comeco), not all(do_comeco)


def no_plano(arco, p, n) -> float:
    """O ângulo em que o arco fura o plano por `p`, um ponto perto dele, de normal `n`."""
    d = [u - v for u, v in zip(p, arco.centro)]
    a = math.atan2(sum(u * v for u, v in zip(d, arco.x)), sum(u * v for u, v in zip(d, arco.n)))
    for _ in range(4):
        desce = arco.raio * sum(u * v for u, v in zip(arco.girar(arco.x, a), n))
        if abs(desce) < 0.3 * arco.raio:
            break
        a -= sum((u - v) * w for u, v, w in zip(arco.ponto(a), p, n)) / desce
    return a


def pedacos_do_arco(abertura: float, raio: float, minimo: int | None = None) -> int:
    """Em quantos trechos retos se parte o perfil curvo de `raio` (m), para eles não se afastarem do arco mais que `NO_ARCO`."""
    from estructo.modelo.barras_metalicas import pedacos
    return max(pedacos(abertura, minimo or PEDACOS_DO_ARCO), math.ceil(abs(abertura) / (2 * math.acos(1 - NO_ARCO / raio)) - 1e-6))


def _trechos_do_arco(arco, n: int, inteiro, cortes=(None, None)) -> list[Trecho]:
    """AS.4c: os `n` trechos retos entre pontos do arco, cortados no raio que os separa e, nas pontas, no plano da ligação. As frações são do arco
    `inteiro`, sem os cortes."""
    angulos = [arco.a0 + arco.abertura * k / n for k in range(n + 1)]
    pontos, normais = [arco.ponto(a) for a in angulos], [arco.girar(arco.x, a) for a in angulos]
    normais[0], normais[-1] = cortes[0] or normais[0], cortes[1] or normais[-1]
    f = [(a - inteiro.a0) / inteiro.abertura for a in angulos]
    return [Trecho(pontos[k], pontos[k + 1], normais[k], normais[k + 1], f[k], f[k + 1]) for k in range(n)]


def trechos_da_barra(barra, x=None) -> list[Trecho]:
    """A barra inteira ou, com `x` (`ligacoes_modelo.NoPerfil`), encostada nas chapas de nó e sem o que as ligações cortam (MET.28). A terça com
    transpasse sai com um perfil por vão, no comprimento de fabricação (MET.9i). O perfil curvo, em trechos retos que se afastam do arco até `NO_ARCO`."""
    from estructo.modelo.perfis_metalicos import catalogo
    trechos = _entre_ligacoes(barra, x)
    return _por_perfil(barra, trechos) if barra.transpasses and barra.perfil in catalogo() else trechos


def _entre_ligacoes(barra, x) -> list[Trecho]:
    from estructo.modelo.barras_metalicas import arco_montado, eixo_montado, eixos_locais
    from estructo.modelo.perfis_metalicos import catalogo
    if barra.flecha:
        arco, cortes = arco_cortado(barra, x)
        n = pedacos_do_arco(arco.abertura, arco.raio, 8)
        return _trechos_do_arco(arco, n, arco_montado(barra), cortes)
    a, b = (np.array(p, float) for p in eixo_montado(barra))
    giro = 0.0
    if x is not None and (x.desvios or x.subidas):
        a, b = (p + d for p, d in zip((a, b), _desvios(x, a, b)))
        giro = _giro_do_desvio(barra, a, b)
    L = inteira = float(np.linalg.norm(b - a))
    if L <= pg.TOL:
        return []
    d = (b - a) / L
    p = catalogo().get(barra.perfil)
    reta = tuple(d.tolist()) if p is None or not p.alturas else tuple(eixos_locais(barra.inicio, barra.fim)[0])
    if x is None or not x.cortes:
        return [Trecho(tuple(a.tolist()), tuple(b.tolist()), reta, reta, giro=giro)]
    limites, corta, cresce, fim = [], [], [], (L, reta)
    for p, q, n in x.cortes:
        s, t = (float((np.array(c) - a) @ d) for c in (p, q))
        cos = float(np.array(n) @ d)
        normal = tuple((np.array(n) * math.copysign(1.0, cos)).tolist()) if abs(cos) > COSSENO_DO_CORTE else reta
        # a barra que acaba antes da chapa ou do apoio segue até o corte (MET.28c, MET.34); de dois na mesma ponta, o que mais a leva (AS.4r)
        if t < s <= pg.TOL:
            (cresce if s < -pg.TOL else corta).append((s, normal))
            continue
        if t > s > L and s - L <= ESTICA:
            fim = max(fim, (s, normal), key=lambda c: c[0])
            continue
        limites.append((s, t, normal, reta) if s < t else (t, s, reta, normal))        # (começo, fim, normal no começo, no fim)
    # a emenda corta dos dois lados com o mesmo esquadro
    inicio = max(corta, key=lambda c: c[0]) if corta else min(cresce, key=lambda c: c[0], default=(0.0, reta))
    saida, (s, ns), (L, nf) = [], inicio, fim
    for s0, s1, n0, n1 in sorted(limites, key=lambda c: c[0]):
        if s0 - s > SOBRA:
            saida.append((s, s0, ns, n0))
        if s1 > s:
            s, ns = s1, n1
    if L - s > SOBRA:
        saida.append((s, L, ns, nf))
    return [Trecho(tuple((a + p * d).tolist()), tuple((a + q * d).tolist()), n0, n1, p / inteira, q / inteira, giro) for p, q, n0, n1 in saida]


def _por_perfil(barra, trechos) -> list[Trecho]:
    """MET.9i: os trechos da terça com transpasse repartidos pelos perfis dela, um por vão. Os vãos pares ficam ao lado dos outros, afastados a alma
    mais grossa das que se encostam (MET.9k)."""
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo.perfis_metalicos import catalogo
    pecas = bm.pecas_da_linha(barra)
    almas = [catalogo()[nome].tw / 1000.0 for _i, _j, nome in pecas]
    x, largura, _altura = (np.array(v) for v in bm.eixos_locais(barra.inicio, barra.fim, barra.angulo))
    origem, reta, saida = np.array(barra.inicio, float) + np.array(bm.deslocamento(barra)), tuple(x.tolist()), []
    for k, (s0, s1, nome) in enumerate(pecas):
        lado = max(almas[k - 1:k + 2]) * largura if k % 2 else 0.0 * largura
        for t in trechos:
            a, b = (np.array(q, float) for q in (t.a, t.b))
            i, j = (float((q - origem) @ x) for q in (a, b))
            na_ponta = s0 <= 0.0, s1 >= barra.comprimento                # ali vale a ponta do trecho, que a ligação pode ter mudado
            c, d = i if na_ponta[0] else max(i, s0), j if na_ponta[1] else min(j, s1)
            if d - c > SOBRA:
                saida.append(Trecho(tuple((a + (c - i) * x + lado).tolist()), tuple((b + (d - j) * x + lado).tolist()),
                                    t.na if c == i else reta, t.nb if d == j else reta, giro=t.giro, perfil=nome))
    return saida


@lru_cache(maxsize=512)
def _reta(p) -> tuple[np.ndarray, tuple, tuple, tuple, float]:
    """O que a barra reta tem de igual em toda barra do perfil `p`: (seção (n, 2), faces, as mesmas ao contrário, arestas, área). A seção com
    os raios tem três vezes os vértices da de cantos vivos: triangular uma vez por perfil deixa o 3D mais rápido que antes dela (MET.33). Na
    dupla cantoneira as duas vão na mesma malha, como corpos separados (AS.4a)."""
    from estructo.geometria.solidos_pecas import _na_grade
    from estructo.geometria.triangulacao import triangular
    from estructo.modelo.perfis_metalicos import contornos
    corpos = [(_na_grade(c.contorno), c) for c in contornos(p)]
    secao = [q for s, _c in corpos for q in s]
    n, antes, faces, arestas, area = len(secao), 0, [], [], 0.0
    for s, c in corpos:
        m = len(s)
        anel = [(antes + i, antes + (i + 1) % m) for i in range(m)]
        tampa = [tuple(antes + i for i in q) for q in triangular(s)[1]]
        faces += [q[::-1] for q in tampa] + [tuple(i + n for i in q) for q in tampa]
        faces += [q for i, j in anel for q in ((i, j, j + n), (i, j + n, i + n))]
        arestas += anel + [(i + n, j + n) for i, j in anel] + [(antes + i, antes + i + n) for i in sorted(c.geratrizes)]
        area += pg.area(c.contorno) - (pg.area(c.vazio) if c.vazio else 0.0)
        antes += m
    return np.array(secao, float), tuple(faces), tuple(q[::-1] for q in faces), tuple(arestas), area


def da_barra(edificio, barra, ligadas=None) -> list[Prisma]:
    """MET.20c: a barra em qualquer posição, de ponta a ponta do eixo, sem o que as ligações cortam (MET.28). `ligadas`: o
    `dos_perfis` já lido."""
    from estructo.geometria.pecas_de_aco import cotas_das_plantas, texto_da_barra
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo.ligacoes_modelo import dos_perfis
    x = (dos_perfis(edificio) if ligadas is None else ligadas).get(barra.id)
    chave = texto_da_barra(edificio, barra, x), cotas_das_plantas(edificio)
    return list(_BARRAS(chave, lambda: _da_barra(barra, bm.pavimento_da_barra(edificio, barra), x)))


def _da_barra(barra, pav: str, da_ligacao) -> list[Prisma]:
    from estructo.geometria.solidos import SolidoMalha
    from estructo.geometria.solidos_pecas import _volume
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo.perfis_metalicos import catalogo, contornos, na_altura
    p = catalogo().get(barra.perfil)
    if p is None or barra.comprimento <= pg.TOL:
        return []
    if barra.flecha:
        return [_no_arco(barra, da_ligacao, pav, _reta(p))]
    saida = []
    for k, t in enumerate(trechos_da_barra(barra, da_ligacao), 1):
        q = catalogo()[t.perfil] if t.perfil else p
        secao, faces, ao_contrario, arestas, area = _reta(q)
        if p.alturas:                                        # a volta do contorno é a mesma em qualquer altura
            area = _reta(na_altura(p, 0.5))[4]
        x, largura, altura = eixos_do_trecho(barra, t)
        if p.alturas:
            pontos = _ate_os_cortes(t, *(np.array(ponta, float) + _reta(na_altura(p, f))[0] @ np.array([largura, altura], float)
                                         for ponta, f in ((t.a, t.t0), (t.b, t.t1))))
        else:
            fora, eixo = secao @ np.array([largura, altura], float), np.array(x, float)
            pontos = [np.array(ponta, float) + fora - np.outer(fora @ np.array(normal, float) / float(eixo @ np.array(normal, float)), eixo)      # até o plano do corte
                      for ponta, normal in ((t.a, t.na), (t.b, t.nb))]
        vertices = tuple(map(tuple, np.concatenate(pontos).tolist()))
        direto = sum(a * b for a, b in zip(bm._vetorial(largura, altura), x)) > 0.0
        if da_ligacao is not None and da_ligacao.rasgos and p.forma in ("TR", "TC"):
            rasgado = _com_rasgos(p, t, (x, largura, altura), da_ligacao.rasgos, direto, da_ligacao)
            if rasgado is not None:
                malha, tris, linhas = rasgado
                zs = [v[2] for v in malha]
                saida.append(SolidoMalha(f"{barra.id}:{pav}:{k}", barra.id, "Barra metálica", pav, 1, _silhueta(malha), (), min(zs), max(zs), vertices=malha,
                                         triangulos=tris, arestas=linhas, cor=COR_ACO, volume_exato=_volume((malha, tris)), nome=barra.nome))
                continue
        lados, das_arestas = faces if direto else ao_contrario, arestas
        volume = _area_media(p, t, area) * float(np.dot(np.subtract(t.b, t.a), x))
        inteirica = da_ligacao is not None and len(contornos(q)) == 1     # MET.34: a de um corpo só recebe os recortes das mesas e a boca de lobo
        if inteirica and (feita := _barra_recortada(q, t, da_ligacao, x, largura, altura) or not q.alturas and _em_boca_de_lobo(q, t, da_ligacao, x, largura, altura)):
            vertices, lados, das_arestas, muda = feita
            lados = lados if direto else tuple(f[::-1] for f in lados)
            volume += muda
        if da_ligacao is not None and da_ligacao.vazios and not p.alturas:           # MET.42d
            vertices, lados, das_arestas, tirado = furar(vertices, lados, das_arestas, da_ligacao.vazios, largura, altura)
            volume -= tirado
        zs = [v[2] for v in vertices]
        saida.append(SolidoMalha(f"{barra.id}:{pav}:{k}", barra.id, "Barra metálica", pav, 1, _silhueta(vertices), (), min(zs), max(zs),
                                 vertices=vertices, triangulos=lados, arestas=das_arestas, cor=COR_ACO,
                                 volume_exato=volume, nome=barra.nome, perfil=t.perfil or barra.perfil))
    return saida


def _no_arco(barra, ligada, pav: str, reta) -> Prisma:
    """AS.4c: a seção varrida no arco, numa malha só, entre os cortes das ligações. O volume é o do teorema de Pappus, com o arco do centro de
    gravidade de corte a corte: no plano inclinado, o que falta de um lado dele sobra do outro."""
    from estructo.aco.peca_curva import da_barra as curva_da_barra
    from estructo.geometria.solidos import SolidoMalha
    from estructo.modelo import barras_metalicas as bm
    secao, faces, ao_contrario, arestas, area = reta
    curva, (origem, x, largura, altura) = curva_da_barra(barra, ligada)
    n, m = len(secao), pedacos_do_arco(curva.abertura, curva.raio / 1000)
    aneis = [(curva.seccao(1000 * secao, k / m) @ np.array([x, largura, altura]) + origem) / 1000 for k in range(m + 1)]
    direto = sum(p * q for p, q in zip(bm._vetorial(largura, altura), x)) > 0.0

    def ao_longo(q, k: int) -> tuple:
        return tuple(i + k * n for i in q)
    triangulos, linhas = [], []
    for origem, destino in ((faces if direto else ao_contrario, triangulos), (arestas, linhas)):
        for q in origem:                                     # a tampa ou o anel do começo, o do fim e o que corre entre os dois
            fim = min(q) >= n
            destino += [ao_longo(q, m - 1)] if fim else [q] if max(q) < n else [ao_longo(q, k) for k in range(m)]
    vertices = tuple(map(tuple, np.concatenate(aneis).tolist()))
    zs = [v[2] for v in vertices]
    g = [_centro_de_area(secao, faces)]
    a0, a1 = (float(curva.angulos(1000 * np.array(g), k)[0]) for k in (0, 1))
    return SolidoMalha(f"{barra.id}:{pav}:1", barra.id, "Barra metálica", pav, 1, _silhueta_do_arco(aneis), (), min(zs), max(zs),
                       vertices=vertices, triangulos=tuple(triangulos), arestas=tuple(linhas), cor=COR_ACO,
                       volume_exato=area * (curva.raio / 1000 + float(curva.no_raio(g)[0])) * (a1 - a0), nome=barra.nome)


def _centro_de_area(secao, faces) -> tuple[float, float]:
    """Do contorno de fora: o vazio dos tubos e dos caixões tem o mesmo centro."""
    tampa = np.array([q for q in faces if max(q) < len(secao)])
    a, b, c = (secao[tampa[:, k]] for k in range(3))
    areas = np.abs((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0])
    return tuple((((a + b + c) / 3 * areas[:, None]).sum(0) / areas.sum()).tolist())


def _silhueta_do_arco(aneis) -> tuple:
    """A sombra em planta: a união das dos trechos."""
    import shapely
    q = shapely.union_all([shapely.multipoints(np.vstack(par)[:, :2]).convex_hull for par in zip(aneis, aneis[1:])]).buffer(0)
    return tuple(q.exterior.coords)[:-1][::-1] if q.geom_type == "Polygon" and not q.is_empty else _silhueta(np.vstack(aneis).tolist())


def _area_media(p, t: Trecho, area: float) -> float:
    from estructo.modelo.perfis_metalicos import na_altura
    return _reta(na_altura(p, (t.t0 + t.t1) / 2))[4] if p.alturas and (t.t0, t.t1) != (0.0, 1.0) else area


def _ate_os_cortes(t: Trecho, comeco: np.ndarray, fim: np.ndarray) -> list[np.ndarray]:
    """Os vértices das duas pontas, cada um levado pela aresta dele até o plano do corte da ponta (AS.4b)."""
    aresta, saida = fim - comeco, []
    for pontos, ponta, normal in ((comeco, t.a, t.na), (fim, t.b, t.nb)):
        n = np.array(normal, float)
        saida.append(pontos - ((pontos - np.array(ponta, float)) @ n / (aresta @ n))[:, None] * aresta)
    return saida


class _EixoDaBarra:
    """O trecho reto para `solidos_pecas._malha`, com as pontas no plano do corte. A seção que passa dele em parte da altura para no plano (D-4372)."""

    def __init__(self, t: Trecho, x, ponto) -> None:
        self.t, self.x, self._ponto, self.L = t, x, ponto, math.dist(t.a, t.b)

    def pontas(self, u: float, v: float, _lado: float = 0.0) -> tuple[float, float]:
        """m, de onde a onde vai a aresta (u, v), a contar do corte de `t.a` no eixo."""
        return tuple(sum((q - r) * c for q, r, c in zip(self._ponto(ponta, normal, u, v), self.t.a, self.x)) for ponta, normal in ((self.t.a, self.t.na), (self.t.b, self.t.nb)))

    def extremos(self, secao) -> tuple[float, float]:
        """m: a quina que mais avança em cada ponta."""
        pontas = [self.pontas(u, v) for u, v in secao]
        return min(0.0, *(a for a, _b in pontas)), max(self.L, *(b for _a, b in pontas))

    def ponto(self, s: float, u: float, v: float) -> tuple:
        a, b = self.pontas(u, v)
        if s <= a + pg.TOL or s >= b - pg.TOL:
            return self._ponto(*((self.t.a, self.t.na) if s <= a + pg.TOL else (self.t.b, self.t.nb)), u, v)
        return self._ponto(tuple(q + s * c for q, c in zip(self.t.a, self.x)), self.x, u, v)

    def vertices(self, _s0: float, _s1: float) -> list:
        return []

    def dobra(self, _s: float) -> bool:
        return False


class _EixoVariavel(_EixoDaBarra):
    """O da barra de altura variável (D-4372). A seção chega com a maior altura do perfil, e cada mesa vai para onde está naquele lugar, com o que o recorte tira
    medido dela. As seções ficam no esquadro da linha lançada, e o meio delas vai de `a` a `b`."""

    def __init__(self, p, t: Trecho, x, largura, altura) -> None:
        from estructo.modelo.perfis_metalicos import na_altura
        self.t, self.eixos, self.maior = t, [np.array(v, float) for v in (x, largura, altura)], p.h
        self.a, self.vai = np.array(t.a, float), np.subtract(t.b, t.a)
        self.h0, self.h1 = (na_altura(p, f).h for f in (t.t0, t.t1))
        self.L = float(self.vai @ self.eixos[0])
        self.faixas: list[tuple] = []                       # os recortes de `_barra_recortada`

    def _lado(self, s: float, v: float) -> float:
        """A mesa que o nível `v` acompanha, 1 a de cima: a do lado dele, e na borda de um recorte a que ele tira, também quando passa do meio da altura."""
        for s0, s1, v0, v1, _raio in self.faixas:
            if s0 - pg.TOL <= s <= s1 + pg.TOL and (v0 <= -self.maior / 2000.0 and v1 - pg.TOL <= v or v1 >= self.maior / 2000.0 and v <= v0 + pg.TOL):
                return 1.0 if v0 <= -self.maior / 2000.0 else -1.0
        return math.copysign(1.0, v)

    def _na_reta(self, r: float, u: float, v: float, lado: float = 0.0) -> np.ndarray:
        _x, largura, altura = self.eixos
        return self.a + r * self.vai + u * largura + (v - (lado or math.copysign(1.0, v)) * (self.maior - self.h0 - (self.h1 - self.h0) * r) / 2000.0) * altura

    def pontas(self, u: float, v: float, lado: float = 0.0) -> tuple[float, float]:
        q, saida = self._na_reta(0.0, u, v, lado), []
        aresta = self._na_reta(1.0, u, v, lado) - q
        for ponta, normal in ((self.t.a, self.t.na), (self.t.b, self.t.nb)):         # até o plano do corte, pela aresta
            n = np.array(normal, float)
            saida.append(float((np.array(ponta, float) - q) @ n) / float(aresta @ n) * self.L)
        return tuple(saida)

    def ponto(self, s: float, u: float, v: float) -> tuple:
        a, b = self.pontas(u, v, lado := self._lado(s, v))
        return tuple(self._na_reta(min(max(s, a), b) / self.L, u, v, lado))


def _no_corte(ponta, normal, x, largura, altura, u: float, w: float) -> tuple:
    """O ponto (u, w) da seção levado, ao longo da barra, até o plano de normal `normal` que passa em `ponta`."""
    fora = [a * u + b * w for a, b in zip(largura, altura)]
    s = -sum(a * b for a, b in zip(fora, normal)) / sum(a * b for a, b in zip(x, normal))
    return tuple(o + f + s * c for o, f, c in zip(ponta, fora, x))


def _barra_recortada(p, t: Trecho, das_ligacoes, x, largura, altura):
    """MET.34: (vértices, faces, arestas, o que muda no volume) da barra com as mesas que as ligações recortam e, no perfil aberto, a ponta na curva
    do tubo redondo (MET.25s); None quando nenhum recorte cai neste trecho."""
    from estructo.geometria.solidos_pecas import _malha, _na_grade, _volume
    from estructo.geometria.triangulacao import triangular_tela
    from estructo.modelo.perfis_metalicos import contorno, geratrizes, na_altura
    bocas = {} if p.forma in bl.DE_TUBO or p.alturas else {q: (boca, fora) for q, fora in ((t.a, [-c for c in x]), (t.b, x)) if (boca := das_ligacoes.boca_em(q))}

    def ponto(ponta, normal, u, w):
        if ponta not in bocas:
            return _no_corte(ponta, normal, x, largura, altura, u, w)
        boca, fora = bocas[ponta]
        anda = float(bl.recuos(p, [(u, w)], ponta, largura, altura, fora, boca)[0])
        return tuple(o + u * lg + w * al + anda * f for o, lg, al, f in zip(ponta, largura, altura, fora))
    variavel = _EixoVariavel(p, t, x, largura, altura) if p.alturas else None
    eixo, meia, faixas = variavel or _EixoDaBarra(t, x, ponto), p.h / 2000.0, []
    L, (comeca, acaba) = eixo.L, eixo.extremos(contorno(p))
    for a, b, v0, v1, raio in das_ligacoes.recortes:
        do_corte, fim = (sum((q - r) * c for r, q, c in zip(t.a, z, x)) for z in (a, b))
        s0, s1 = sorted((do_corte, fim))
        if abs(do_corte) < 1e-3 and comeca < fim < 0.0 or abs(do_corte - L) < 1e-3 and L < fim < acaba:
            s0, s1 = (comeca, fim) if fim < 0.0 else (fim, acaba)            # na ponta muito inclinada, o recorte acaba antes de o eixo começar (D-4372)
        else:
            s0, s1 = comeca if s0 < pg.TOL else s0, acaba if s1 > L - pg.TOL else s1
            if s0 >= L - pg.TOL or s1 <= pg.TOL:
                continue
        if s1 - s0 > pg.TOL:
            faixas.append((s0, s1, -meia, v0, raio) if v0 + v1 > 0.0 else (s0, s1, v1, meia, raio))
    if not faixas and not bocas:
        return None
    if variavel:
        variavel.faixas = faixas
    secao = _na_grade(contorno(p))
    quinas = {secao[k] for k in geratrizes(p)}
    secao = _na_grade(bl.adensada(secao, p.forma)) if bocas else secao
    cantos = [q for f in faixas if f[4] for q in _cantos_do_recorte(f, 1.0, meia, 2 * meia, f[0] < comeca + pg.TOL)]
    quebras = sorted({comeca, acaba, *(s for f in faixas for s in f[:2]), *(s for q in cantos for s, _w in q if comeca + pg.TOL < s < acaba - pg.TOL)})
    secoes = []
    for a, b in zip(quebras, quebras[1:]):
        if b - a <= pg.TOL:
            continue
        baixo, cima = -meia, meia
        for s0, s1, v0, v1, _raio in faixas:
            if s0 - pg.TOL <= a and b <= s1 + pg.TOL:
                baixo, cima = max(baixo, v0), min(cima, v1)
        nos_cantos = [q for q in cantos if min(q)[0] < (a + b) / 2 < max(q)[0]]
        resto = _na_grade(_entre(secao, baixo, cima) or secao)
        secoes.append((a, b, *(_na_altura_do_canto(resto, nos_cantos, s) for s in ((a, b) if nos_cantos else (a,)))))
    vertices, faces, arestas = _sem_repetidos(*_malha(eixo, secoes, quinas, triangular_tela if bocas else None))
    inteira = _area_media(p, t, _reta(na_altura(p, 0.5))[4]) if variavel else pg.area(secao)
    return vertices, faces, arestas, _volume((vertices, faces)) - inteira * L


def _sem_repetidos(vertices, faces, arestas) -> tuple[tuple, tuple, tuple]:
    """A malha sem os vértices de duas seções que param no mesmo ponto do corte, nem as faces sem área que ficam entre eles."""
    quais: dict[tuple, int] = {}
    onde = [quais.setdefault(tuple(round(c, 7) + 0.0 for c in q), len(quais)) for q in vertices]
    if len(quais) == len(vertices):
        return vertices, faces, arestas
    novos = {k: q for k, q in reversed(list(zip(onde, vertices)))}
    faces = tuple(q for f in faces if len(set(q := tuple(onde[i] for i in f))) == 3)
    return tuple(novos[k] for k in range(len(quais))), faces, tuple(dict.fromkeys((min(q), max(q)) for a in arestas if (q := (onde[a[0]], onde[a[1]]))[0] != q[1]))


def _em_boca_de_lobo(p, t: Trecho, das_ligacoes, x, largura, altura):
    """MET.34b: (vértices, faces, arestas, o que muda no volume) do tubo com a ponta cortada pelo cilindro do outro; None sem boca nestas pontas."""
    from estructo.geometria.solidos_pecas import _na_grade
    from estructo.geometria.triangulacao import triangular
    from estructo.modelo.perfis_metalicos import contorno, geratrizes
    bocas = [das_ligacoes.boca_em(q) for q in (t.a, t.b)]
    if not any(bocas):
        return None
    secao = _na_grade(contorno(p))
    volta, vertices, muda = bl.adensada(secao, p.forma), [], 0.0      # `muda`: o que a boca põe no comprimento médio da parede
    for boca, ponta, normal, fora in zip(bocas, (t.a, t.b), (t.na, t.nb), ([-c for c in x], x)):
        if boca is None:
            vertices += [_no_corte(ponta, normal, x, largura, altura, u, w) for u, w in volta]
            continue
        andam = [float(a) for a in bl.recuos(p, volta, ponta, largura, altura, fora, boca)]
        vertices += [tuple(o + u * lg + w * al + a * f for o, lg, al, f in zip(ponta, largura, altura, fora)) for (u, w), a in zip(volta, andam)]
        muda += bl.recuo_medio(volta, andam)
    n, quinas = len(volta), {secao[k] for k in geratrizes(p)}
    tampa = [tuple(q) for q in triangular(volta)[1]]
    faces = [q[::-1] for q in tampa] + [tuple(i + n for i in q) for q in tampa]
    for i in range(n):
        j = (i + 1) % n
        faces += [(i, j, j + n), (i, j + n, i + n)]
    arestas = tuple((i, (i + 1) % n) for i in range(n)) + tuple((i + n, (i + 1) % n + n) for i in range(n)) \
        + tuple((i, i + n) for i in range(n) if volta[i] in quinas)
    return tuple(vertices), tuple(faces), arestas, _reta(p)[4] * muda


def _escalar(a, b) -> float:
    return sum(i * j for i, j in zip(a, b))


def _com_rasgos(p, t: Trecho, eixos, rasgos, direto: bool, da_ligacao) -> tuple[tuple, tuple, tuple] | None:
    """MET.22b10: (vértices, triângulos, arestas) do tubo aberto nas pontas, com os rasgos deste trecho e a boca de lobo
    das pontas (MET.34b); None se não há rasgo nele."""
    from estructo.geometria.tubo_rasgado import malha
    from estructo.modelo.perfis_metalicos import contorno, geratrizes, vazio
    L, meus = math.dist(t.a, t.b), []
    for a, b, n, largura in rasgos:
        (s0, u, v), (s1, _u, _v) = (tuple(sum((i - j) * e for i, j, e in zip(c, t.a, d)) for d in eixos) for c in (a, b))
        if max(s0, s1) > 0.001 and min(s0, s1) < L - 0.001:
            meus.append((s0, s1, (u, v), tuple(sum(i * e for i, e in zip(n, d)) for d in eixos[1:]), largura / 1000.0))
    if not meus:
        return None
    bocas = {0.0: da_ligacao.boca_em(t.a), L: da_ligacao.boca_em(t.b)}
    fora, dentro = (bl.adensada(q, p.forma) if any(bocas.values()) else q for q in (contorno(p), vazio(p)))
    quinas = {contorno(p)[k] for k in geratrizes(p)}
    locais, faces, arestas = malha(fora, dentro, L, meus, [k for k, q in enumerate(fora) if q in quinas])

    def no_espaco(q) -> tuple:
        s, u, v = q
        if bocas.get(s):
            sai = tuple((1.0 if s else -1.0) * c for c in eixos[0])
            s += (1.0 if s else -1.0) * float(bl.recuos(p, [(u, v)], t.b if s else t.a, eixos[1], eixos[2], sai, bocas[s])[0])
        elif s in (0.0, L):                                  # na ponta, até o plano do corte
            n = [_escalar(t.na if s == 0.0 else t.nb, e) for e in eixos]
            s -= (n[1] * u + n[2] * v) / n[0]
        return tuple(o + s * i + u * j + v * k for o, i, j, k in zip(t.a, *eixos))
    return tuple(map(no_espaco, locais)), tuple(f if direto else f[::-1] for f in faces), tuple(arestas)


def do_pilar(edificio, pilar, prismas, ligadas=None) -> list[Prisma]:
    """Os lances do pilar sem o que a placa de base e a emenda cortam (MET.28). `prismas`: os de `solidos_do_pilar`."""
    from estructo.modelo.ligacoes_modelo import dos_perfis
    x = (dos_perfis(edificio) if ligadas is None else ligadas).get(pilar.id)
    if x is None or not x.cortes:
        return prismas
    faixas, topo = faixas_do_pilar(x.cortes, max(p.z1 for p in prismas))
    saida = []
    for q in prismas:
        p = q if q.z1 < topo[0] - pg.TOL else replace(q, z1=max(q.z0 + pg.TOL, topo[1]))
        z = p.z0
        partes = []
        for z0, z1 in sorted(f for f in faixas if f[0] < p.z1):          # a de cima é dos lances de cima
            if z0 - z > SOBRA:
                partes.append((z, z0))
            z = max(z, z1)
        if p.z1 - z > SOBRA:
            partes.append((z, p.z1))
        saida += [p if (z0, z1) == (q.z0, q.z1) else replace(p, id=p.id if not k else f"{p.id}:{k + 1}", z0=z0, z1=z1) for k, (z0, z1) in enumerate(partes)]
    return saida


def faixas_do_pilar(cortes, topo: float) -> tuple[list, tuple[float, float]]:
    """(as faixas de altura que as ligações tiram do pilar, (o topo lançado, o topo com a ligação que o corta ou estica: AS.4h))."""
    faixas, novo = [], topo
    for a, b, _n in cortes:
        if b[2] > a[2] and b[2] > topo and abs(a[2] - topo) <= ESTICA:
            novo = a[2] if novo == topo else max(novo, a[2])
        else:
            faixas.append(tuple(sorted((a[2], b[2]))))
    return faixas, (topo, novo)


def _silhueta(vertices) -> tuple:
    import shapely
    casco = shapely.multipoints(np.array([v[:2] for v in vertices], float)).convex_hull
    return tuple(casco.exterior.coords)[:-1][::-1] if casco.geom_type == "Polygon" else tuple(v[:2] for v in vertices[:3])


# --- os apoios ------------------------------------------------------------------------------------------------------
def _pilares_no_caminho(v, nivel: float, pilares) -> list[tuple]:
    """(planta do que para a barra, a seção do perfil do pilar de aço ou (), None) dos pilares que cruzam a altura da viga."""
    topos = [nivel - v.dfs, nivel - (v.dfs if v.dfs_fim is None else v.dfs_fim)]
    z0, z1 = min(topos) - v.h, max(topos)
    xs, ys = zip(*v.pontos)
    x0, y0, x1, y1 = min(xs) - ALCANCE, min(ys) - ALCANCE, max(xs) + ALCANCE, max(ys) + ALCANCE
    saida = []
    for p in pilares:
        if p.z0 >= z1 - pg.TOL or p.z1 <= z0 + pg.TOL:
            continue
        a0, b0, _z, a1, b1, _z1 = p.caixa
        if a0 < x1 and x0 < a1 and b0 < y1 and y0 < b1:
            saida.append((((*p.contorno,),), (*p.contorno,) if getattr(p, "perfil", "") else (), None))
    return saida


def _viga_de_apoio(edificio, pavimento_id: str, w, abaixo: float) -> tuple:
    """(planta da alma, planta da mesa, (fundo, topo) entre as mesas e (fundo, topo) dela, a partir do nível da viga apoiada).
    Na viga de concreto, a face."""
    topo = abaixo - _desnivel_auxiliar(edificio, pavimento_id, w) - w.dfs
    mesa = tuple(faixas_da_polilinha(w.pontos, w.b, w.alinhamento, w.excentricidade))
    if not _tem_secao(w):
        return mesa, mesa, (topo - w.h, topo, topo - w.h, topo)
    from estructo.modelo.perfis_metalicos import contorno, distancia_k, perfil
    p = perfil(w.perfil)
    us = [u for a, b in _lados(contorno(p)) for u in _na_altura(a, b, 1e-5)]        # no tubo circular há vértice em 0
    centro = deslocamento_do_centroide(w.b, w.alinhamento, w.excentricidade) + (min(us) + max(us)) / 2
    alma = tuple(faixas_da_polilinha(w.pontos, max(us) - min(us), "Eixo", centro))
    k = distancia_k(p)                                       # a mesa da apoiada sai até o fim do raio de concordância (MET.33)
    return alma, mesa, (topo - w.h + k, topo - k, topo - w.h, topo)


def _lados(contorno):
    return zip(contorno, [*contorno[1:], contorno[0]])


def _na_altura(a, b, v: float) -> list[float]:
    if (a[1] - v) * (b[1] - v) >= 0.0:
        return []
    return [a[0] + (b[0] - a[0]) * (v - a[1]) / (b[1] - a[1])]


# --- as barras ------------------------------------------------------------------------------------------------------
def _barras(v, pavimento_id: str, apoios, das_ligacoes=None) -> list[Prisma]:
    """No nível zero da planta, repetição 0."""
    from estructo.geometria.solidos_pecas import PecaNaVista, _Eixo, _malha, _na_grade, _volume
    from estructo.geometria.triangulacao import triangular_tela
    from estructo.modelo.perfis_metalicos import contorno, geratrizes, perfil, vazio
    oco = pg.area(vazio(perfil(v.perfil))) if vazio(perfil(v.perfil)) else 0.0      # o tubo aparece fechado na ponta
    pontos = [tuple(map(float, p)) for p in v.pontos]
    plano = sum(math.dist(a, b) for a, b in zip(pontos, pontos[1:]))
    if plano <= pg.TOL:
        return []
    queda = 0.0 if v.dfs_fim is None else float(v.dfs_fim) - float(v.dfs)
    inclinacao = math.atan2(queda, plano) if abs(queda) > pg.TOL else 0.0
    entrada = SimpleNamespace(eixo=pontos, inclinacao=inclinacao, desniveis=(), comprimento=plano / math.cos(inclinacao))
    eixo = _Eixo(SimpleNamespace(dfs=v.dfs, dfs_fim=v.dfs_fim, capa_h=0.0, capa_alma_h=None), entrada)
    u0 = deslocamento_do_centroide(v.b, v.alinhamento, v.excentricidade)
    topo = 0.0 if inclinacao else -float(v.dfs)
    bocas = das_ligacoes[2] if das_ligacoes else []          # MET.34d
    secao, volta = ([(u + u0, w - v.h / 2 + topo) for u, w in q] for q in (contorno(perfil(v.perfil)), bl.adensada(contorno(perfil(v.perfil)), perfil(v.perfil).forma) if bocas else ()))
    linhas = {_na_grade(secao)[k] for k in geratrizes(perfil(v.perfil))}
    do_eixo = repr((pontos, v.dfs, v.dfs_fim, sorted(linhas)))
    das_pontas = repr((v.b, v.h, v.alinhamento, v.excentricidade, v.perfil, das_ligacoes)) if das_ligacoes else ""
    secao = volta or secao
    centro = eixo_no_centroide(pontos, v.b, v.alinhamento, v.excentricidade)
    fins: list[tuple[float, float]] = []                    # (corte, fim) de cada recorte das ligações, no eixo
    cortes, recortes = [], []                                # (s0, s1) sem barra; (s0, s1, fundo, topo, raio) com a mesa recortada
    das_mesmas = []
    if das_ligacoes:                                         # MET.28: onde cada corte começa e até onde ele vai
        from shapely.geometry import LineString, Point
        linha = LineString(centro)
        das_mesmas = [tuple(linha.project(Point(p)) for p in (a, b)) for a, b, _n in das_ligacoes[0]]
        das_mesmas = [(a, b) if abs(a - b) > pg.TOL else (a, a + math.copysign(1.0, a - linha.length / 2)) for a, b in das_mesmas]       # na ponta da linha
    for alma, mesa, niveis in apoios:
        if niveis is not None and not inclinacao and (niveis[2] >= topo - pg.TOL or niveis[3] <= topo - v.h + pg.TOL):
            continue                                         # uma passa por cima da outra
        dentro = _intervalo(centro, alma)
        if dentro is None:
            continue
        passam = [ss for ss in das_mesmas if _passa_da_face(dentro, *ss)]
        if passam:                                           # MET.34: o corte da ligação leva o perfil para além da face
            dentro = max([dentro[0], *(a for a, b in passam if a < b)]), min([dentro[1], *(a for a, b in passam if a > b)])
            if dentro[1] - dentro[0] <= pg.TOL:
                continue
            cortes.append(dentro)
            continue                                         # os recortes das mesas são os da ligação
        cortes.append(_sem_o_toco(centro, dentro, mesa) if niveis is None and mesa else dentro)
        if niveis is not None and not inclinacao and (fora := _intervalo(centro, mesa)) is not None:
            recortes += [(fora[0], dentro[0], *niveis[:2], 0.0), (dentro[1], fora[1], *niveis[:2], 0.0)]
    if das_ligacoes:                                         # MET.28
        cortes += [tuple(sorted(ss)) for ss in das_mesmas]
        tiras = das_ligacoes[1]
        meio = topo - v.h / 2
        if tiras:                                            # o recorte da ligação vale no lugar do da vista
            pontas = [linha.project(Point(a)) for a, *_x in tiras]
            recortes = [r for r in recortes if not any(r[0] - 0.05 < s < r[1] + 0.05 for s in pontas)]
        ate_o_ponto = linha.project                          # o recorte da ponta muito inclinada pode acabar antes de a linha começar (D-4372)
        if inclinacao and math.dist(centro[0], centro[-1]) > linha.length - 1e-4:
            ate_o_ponto = lambda q: float(np.subtract((q.x, q.y), centro[0]) @ np.subtract(centro[-1], centro[0])) / linha.length  # noqa: E731
        for a, b, v0, v1, raio in tiras:
            fins.append(tuple(ate_o_ponto(Point(p)) for p in (a, b)))
            s0, s1 = sorted(fins[-1])
            recortes.append((s0, s1, meio + v1, topo, raio) if v0 < 0.0 else (s0, s1, topo - v.h, meio + v0, raio))
    fim, k = eixo.s[-1], eixo.k * eixo.s[-1] / (_comprimento(centro) * eixo.k)
    nome, saida = str(getattr(v, "nome", "") or ""), []
    de_fora, nas_ligacoes = (recortes[:-len(fins)], recortes[-len(fins):]) if fins else (recortes, [])
    for s0, s1 in _livres([(a * k, b * k) for a, b in cortes], fim):
        antes = {i for i, (a, b) in enumerate(fins) if inclinacao and abs(a * k - s0) < 1e-3 and b * k < s0 - pg.TOL}
        depois = {i for i, (a, b) in enumerate(fins) if inclinacao and abs(a * k - s1) < 1e-3 and b * k > s1 + pg.TOL}
        lo = min([s0, *(fins[i][1] * k - nas_ligacoes[i][4] - 0.001 for i in antes)])
        hi = max([s1, *(fins[i][1] * k + nas_ligacoes[i][4] + 0.001 for i in depois)])
        daqui = [*de_fora, *((lo / k, fins[i][1], *r[2:]) if i in antes else (fins[i][1], hi / k, *r[2:]) if i in depois else r for i, r in enumerate(nas_ligacoes))]
        if lo < s0 or hi > s1:                               # os outros da mesma ponta também começam nela
            daqui = [(lo / k if abs(r[0] * k - s0) < 1e-3 else r[0], hi / k if abs(r[1] * k - s1) < 1e-3 else r[1], *r[2:]) for r in daqui]
        cantos = [q for r in daqui if r[4] and lo - pg.TOL < r[0] * k and r[1] * k < hi + pg.TOL
                  for q in _cantos_do_recorte(r, k, topo, v.h, r[0] * k < lo + pg.TOL)]
        quebras = sorted({lo, hi, *(x * k for r in daqui for x in r[:2] if lo + pg.TOL < x * k < hi - pg.TOL),
                          *(s for q in cantos for s, _w in q if lo + pg.TOL < s < hi - pg.TOL)})
        secoes = []
        for a, b in zip(quebras, quebras[1:]):
            meio, c = (a + b) / 2, secao
            for r0, r1, baixo, cima, _raio in daqui:
                if r0 * k < meio < r1 * k:
                    c = _entre(c, baixo, cima) or c
            nos_cantos = [q for q in cantos if min(q)[0] < meio < max(q)[0]]
            secoes.append((a, b, *(_na_altura_do_canto(_na_grade(c), nos_cantos, s) for s in ((a, b) if nos_cantos else (a,)))))

        def pedaco(ss=secoes, qs=quebras, a=s0, b=s1):
            onde = dict(zip(qs, _dentro_da_viga(qs, a, b)))
            vs, ts, ars = _malha(eixo, [(onde[x], onde[y], *c) for x, y, *c in ss], linhas, triangular_tela if bocas else None)              # na boca, triângulos curtos: os compridos cortariam a curva
            if inclinacao and das_ligacoes and math.dist(pontos[0], pontos[-1]) > plano - 1e-4:
                vs = _recorte_no_esquadro(vs, eixo, list(onde.items())[1:-1], (a, b), u0, -v.h / 2)
                vs, ts, ars = _sem_repetidos(vs, ts, ars)
            nas_pontas = _bocas_das_pontas(vs, eixo, (a, b), u0, topo - v.h / 2, bocas) if bocas else []
            if inclinacao and das_ligacoes and math.dist(pontos[0], pontos[-1]) > plano - 1e-4:
                vs = _no_esquadro_da_ligacao(vs, eixo, (a, b), u0, -v.h / 2, das_ligacoes[0])
            elif das_ligacoes and not inclinacao:
                vs = _pontas_no_angulo(vs, das_ligacoes[0], das_mesmas, linha, a / k, b / k)
            inteiro = _volume((vs, ts))
            vs, muda = _em_boca(perfil(v.perfil), vs, ts, nas_pontas) if nas_pontas else (vs, 0.0)
            return (vs, ts, ars), inteiro, muda
        # quando um pilar anda, só muda o pedaço da viga que chega nele
        (vertices, triangulos, arestas), volume, muda = _PEDACOS(do_eixo + das_pontas + repr((secoes, quebras, s0, s1, k)), pedaco)
        volume = volume - oco * (s1 - s0) + muda
        if das_ligacoes and das_ligacoes[3]:                 # MET.42d: na cópia, que o pedaço guardado é de todos
            x = (np.array(das_ligacoes[3][0][1]) - das_ligacoes[3][0][0])
            x = x / np.linalg.norm(x)
            largura = np.cross((0.0, 0.0, 1.0), x)
            largura = largura / np.linalg.norm(largura)
            vertices, triangulos, arestas, tirado = furar(vertices, triangulos, arestas, das_ligacoes[3], largura, np.cross(x, largura))
            volume -= tirado
        zs = [p[2] for p in vertices]
        us = [u for _a, _b, c, *_c in secoes for u, _v in c]
        saida.append(PecaNaVista(f"{v.id}:{pavimento_id}:0:{len(saida) + 1}", v.id, "Viga", pavimento_id, 0,
                                 eixo.tira(s0, s1, min(us), max(us)), (), min(zs), max(zs), vertices=vertices,
                                 triangulos=triangulos, arestas=arestas, volume_exato=volume,
                                 nome=nome, cor=COR_ACO))
    return saida


def _cantos_do_recorte(r, k: float, topo: float, h: float, no_comeco: bool) -> list[list]:
    """[(s, v)] do arco do canto de cada lado que o recorte tira, em cima ou embaixo. `no_comeco`: o recorte está na ponta de s menor."""
    from estructo.geometria.canto_do_recorte import arco
    r0, r1, baixo, cima, raio = r
    dentro, para = (r1 * k, 1) if no_comeco else (r0 * k, -1)
    return [arco(dentro, nivel, para, sobe, raio) for nivel, sobe, tira in ((cima, 1, cima < topo - pg.TOL), (baixo, -1, baixo > topo - h + pg.TOL)) if tira]


def _na_altura_do_canto(contorno, cantos, s: float) -> list:
    """A seção recortada com a borda da alma na altura do arco em `s`."""
    for q in cantos:
        nivel = q[0][1]
        w = round(min(q, key=lambda p: abs(p[0] - s))[1], 6)
        contorno = [(u, w if abs(v - nivel) < 2e-6 else v) for u, v in contorno]
    return contorno


def _sem_o_toco(centro, dentro, contorno) -> tuple[float, float]:
    """A ponta que, depois da parede do pilar de aço, acaba dentro da seção dele (o U pelas costas) não é barra (MET.28c)."""
    from shapely.geometry import MultiPoint, Point
    envolve, L = MultiPoint(contorno).convex_hull, _comprimento(centro)
    a, b = dentro
    return (0.0 if a > 0.0 and envolve.contains(Point(centro[0])) else a, L if b < L and envolve.contains(Point(centro[-1])) else b)


def _dentro_da_viga(quebras, s0: float, s1: float) -> list[float]:
    """As quebras em ordem e dentro de (s0, s1), onde a viga tem seção: as que caem fora ficam a décimos de milímetro da ponta até `_recorte_no_esquadro` pô-las no lugar."""
    if quebras[0] >= s0 and quebras[-1] <= s1:
        return list(quebras)
    n, saida = len(quebras) - 1, []
    for i, q in enumerate(quebras):
        saida.append(s0 if i == 0 else s1 if i == n else max(min(q, s1 - (n - i) * 1e-4), saida[-1] + 1e-4))
    return saida


def _recorte_no_esquadro(vertices, eixo, quebras, pontas, u: float, v: float) -> tuple:
    """O recorte da viga inclinada acaba no esquadro dela, como o detalhe e a fabricação (MET.28n): a seção de cada quebra gira em torno do eixo e para nas pontas, que
    são a prumo. `quebras`: [(onde ela é, onde está na malha)]."""
    o = np.array(eixo.ponto(0.0, u, v))
    d = np.array(eixo.ponto(1.0, u, v)) - o
    q = np.array(vertices, float)
    em = lambda x: (x - o)[:, :2] @ d[:2] / float(d[:2] @ d[:2])  # noqa: E731
    s = em(q)
    for quebra, na_malha in quebras:
        aqui = np.abs(s - na_malha) < 1e-6
        q[aqui] += ((o + quebra * d - q[aqui]) @ d / float(d @ d))[:, None] * d
        agora = em(q[aqui])
        q[aqui] += (np.clip(agora, *pontas) - agora)[:, None] * d
    return tuple(map(tuple, q.tolist()))


def _no_esquadro_da_ligacao(vertices, eixo, pontas, u: float, v: float, cortes) -> tuple:
    """A ponta da viga inclinada sai a prumo; a que a emenda corta no esquadro do perfil gira até o plano dela (MET.28c)."""
    d = np.array(eixo.ponto(1.0, 0.0, 0.0)) - np.array(eixo.ponto(0.0, 0.0, 0.0))
    q = np.array(vertices, float)
    s = (q - eixo.ponto(0.0, 0.0, 0.0))[:, :2] @ d[:2] / float(d[:2] @ d[:2])
    for ponta in pontas:
        c = np.array(eixo.ponto(ponta, u, v))
        n = next((np.array(n, float) for a, b, n in cortes if min(math.dist(a, c[:2]), math.dist(b, c[:2])) < 0.002), None)
        if n is None or abs(n[2]) < 1e-6 or abs(float(n @ d)) < 0.3:
            continue
        aqui = np.abs(s - ponta) < 1e-5
        q[aqui] += ((c - q[aqui]) @ n / float(n @ d))[:, None] * d
    return tuple(map(tuple, q.tolist()))


def _passa_da_face(dentro, a: float, b: float) -> bool:
    """O corte que vai de `a` até `b`, para fora da viga, começa dentro do apoio?"""
    return dentro[0] - pg.TOL <= a <= dentro[1] + pg.TOL and abs(a - (dentro[0] if a < b else dentro[1])) > pg.TOL


def _pontas_no_angulo(vertices, cortes, ss, linha, s0: float, s1: float) -> tuple:
    """MET.34: a ponta que uma ligação corta fora do esquadro. Os vértices dela correm ao longo da viga até o plano do corte, que passa pelo eixo."""
    for (_a, _b, n), (s, _fim) in zip(cortes, ss):
        if min(abs(s - s0), abs(s - s1)) > pg.TOL:
            continue
        perto = min(max(s, 0.0), linha.length)
        p, q = (linha.interpolate(t) for t in (max(0.0, perto - 1e-3), min(linha.length, perto + 1e-3)))
        L = math.hypot(q.x - p.x, q.y - p.y)
        dx, dy = (q.x - p.x) / L, (q.y - p.y) / L
        cos = n[0] * dx + n[1] * dy
        if abs(cos) <= COSSENO_DO_CORTE or abs(n[0] * dy - n[1] * dx) < 1e-5:
            continue
        o, t = linha.interpolate(perto), (n[0] * -dy + n[1] * dx) / cos
        novos = []
        for x, y, z in vertices:
            if abs((x - o.x) * dx + (y - o.y) * dy) < 1e-5:
                corre = -((x - o.x) * -dy + (y - o.y) * dx) * t
                x, y = x + corre * dx, y + corre * dy
            novos.append((x, y, z))
        vertices = tuple(novos)
    return tuple(vertices)


def _bocas_das_pontas(vertices, eixo, pontas, u: float, v: float, bocas) -> list[tuple]:
    """MET.34d: [(os vértices da ponta, o ponto dela no eixo da barra, a direção para fora, a boca de lobo)] das pontas que têm uma, na seção como a
    malha sai, ainda a prumo."""
    q, saida = np.array(vertices, float), []
    comeco, fim = (np.array(eixo.ponto(s, u, v)) for s in pontas)
    d = (fim - comeco) / np.linalg.norm(fim - comeco)
    for o, fora in ((comeco, -d), (fim, d)):
        for a, *boca in bocas:
            if math.dist(a, o) < 0.005:
                saida.append((np.abs((q - o)[:, :2] @ d[:2]) < 1e-5, o, fora, boca))
                break
    return saida


def _em_boca(p, vertices, triangulos, pontas) -> tuple[tuple, float]:
    """(os vértices com as pontas da viga na curva do tubo a que ela chega, o que muda no volume). Cada um corre na geratriz dele."""
    from estructo.geometria.solidos_pecas import _volume
    from estructo.modelo.barras_metalicas import eixos_locais
    from estructo.modelo.perfis_metalicos import contorno
    q, muda, volta = np.array(vertices, float), 0.0, bl.adensada(contorno(p), p.forma)
    for aqui, o, fora, boca in pontas:
        _x, largura, altura = (np.array(e, float) for e in eixos_locais((0.0, 0.0, 0.0), tuple(fora.tolist())))
        uv = np.column_stack([(q[aqui] - o) @ largura, (q[aqui] - o) @ altura])
        q[aqui] = o + uv @ np.array([largura, altura]) + bl.recuos(p, uv, o, largura, altura, fora, boca)[:, None] * fora
        if p.forma in bl.DE_TUBO:
            muda += _reta(p)[4] * bl.recuo_medio(volta, bl.recuos(p, volta, o, largura, altura, fora, boca).tolist())
    novos = tuple(map(tuple, q.tolist()))
    return novos, muda if p.forma in bl.DE_TUBO else _volume((novos, triangulos)) - _volume((vertices, triangulos))


def _comprimento(pontos) -> float:
    return sum(math.dist(a, b) for a, b in zip(pontos, pontos[1:]))


def _intervalo(centro, plantas) -> tuple[float, float] | None:
    """O trecho do eixo, em planta, dentro da união das plantas, da primeira face à última."""
    from shapely.geometry import LineString, Point, Polygon
    linha = LineString(centro)
    ss = []
    for planta in plantas:
        corte = linha.intersection(Polygon(planta))
        for parte in getattr(corte, "geoms", [corte]):
            if parte.length > pg.TOL:
                ss += [linha.project(Point(q)) for q in parte.coords]
    return (min(ss), max(ss)) if ss else None


def _livres(cortes, fim: float) -> list[tuple[float, float]]:
    saida, s = [], 0.0
    for a, b in sorted(cortes):
        if a - s > SOBRA:
            saida.append((s, a))
        s = max(s, b)
    if fim - s > SOBRA:
        saida.append((s, fim))
    return saida


def _entre(contorno, baixo: float, cima: float) -> list | None:
    """A maior parte da seção entre os dois níveis; None quando não sobra seção."""
    from shapely.geometry import Polygon, box
    us = [u for u, _v in contorno]
    corte = Polygon(contorno).intersection(box(min(us) - 1.0, baixo, max(us) + 1.0, cima))
    partes = [p for p in getattr(corte, "geoms", [corte]) if p.geom_type == "Polygon" and p.area > 1e-7]
    return list(max(partes, key=lambda p: p.area).exterior.coords)[:-1] if partes else None
