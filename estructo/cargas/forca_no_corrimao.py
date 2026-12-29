"""A força horizontal da NBR 6120 no corrimão, levada por cada montante do guarda-corpo ao apoio dele (AS.5). Sem Qt; kN e m."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class Montante:
    barra: object
    chave: str                               # na macro
    leva: float                              # m de corrimão que ele leva
    braco: float                             # m, da base ao corrimão
    apoio: object | None                     # o `Apoio` da macro em que ele nasce

    @property
    def momento(self) -> float:
        """m²: vezes a força por metro, o momento na base dele."""
        return self.leva * self.braco


@dataclass
class Montantes:
    lista: list[Montante] = field(default_factory=list)
    vao: float = 0.0                         # o maior entre montantes, e o pano dele
    pano_do_vao: str = ""
    balanco: float = 0.0                     # m do corrimão mais baixo além do último montante
    no_suporte: float = 0.0                  # m que o suporte dali leva
    presos_num_so: list[str] = field(default_factory=list)       # os panos em que o corrimão mais baixo tem um montante só


def corrimaos_baixos(minhas: dict) -> dict[str, list[list]]:
    """{pano: as barras de cada um dos corrimãos mais baixos dele}."""
    saida: dict[tuple[str, str], list] = {}
    for k, b in minhas.items():
        for tubo in ("CI", "CJ"):
            pano, achou, depois = k.rpartition(tubo)
            if achou and (not depois or depois[0] == "."):
                saida.setdefault((pano, tubo), []).append(b)
    return {pano: [t for (p, _t), t in saida.items() if p == pano] for pano, _tubo in saida}


def _balanco(tubos_do_pano: list[list], poste, vizinho) -> float:
    """m do corrimão mais baixo que passa do montante `poste`, o último do lado oposto ao `vizinho`."""
    eixo = np.array(poste.fim[:2]) - np.array(vizinho.fim[:2])
    eixo, totais = eixo / np.linalg.norm(eixo), [0.0]
    for tubos in tubos_do_pano:
        totais.append(0.0)
        for b in tubos:
            a, z = (float((np.array(q[:2]) - poste.fim[:2]) @ eixo) for q in (b.inicio, b.fim))
            if abs(z - a) > 1e-6:
                totais[-1] += b.comprimento * max(0.0, max(a, z) - max(0.0, min(a, z))) / abs(z - a)
    return max(totais)


def _ate_a_ponta(tubos: list, poste, para_fora) -> float:
    """m do corrimão de cima que passam do montante `poste` no sentido `para_fora`, em planta: até a ponta dele ou o canto."""
    d, total = np.asarray(para_fora, float) / max(float(np.linalg.norm(para_fora)), 1e-9), 0.0
    for b in tubos:
        a, z = sorted(float((np.array(q[:2]) - poste.fim[:2]) @ d) for q in (b.inicio, b.fim))
        if z - a > 1e-6:
            total += b.comprimento * max(0.0, z - max(0.0, a)) / (z - a)
    return total


def _apoio_de(apoios, pe) -> object | None:
    """O mais perto do pé do montante."""
    def longe(x):
        d = x.b - x.a
        s = min(max(float((pe - x.a) @ d) / float(d @ d), 0.0), 1.0)
        return float(np.linalg.norm(x.a + s * d - pe))
    return min(apoios, key=longe, default=None)


def montantes(edificio, c, barras: dict, cortes: dict) -> Montantes:
    """Os montantes do guarda-corpo `c`, com o que cada um leva. `barras`: as metálicas por id; `cortes`: `ligacoes_modelo.dos_perfis`."""
    from estructo.geometria.solidos_metalicos import trechos_da_barra
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo.macros_guarda_corpo import _apoios, e_corrimao, e_montante
    v, saida = cj.conferir(cj.GUARDA_CORPO, c.parametros), Montantes()
    minhas = {k: barras[i] for k, i in c.barras.items() if i in barras}
    postes: dict[str, list] = {}
    for k, b in minhas.items():
        if e_montante(k):
            pano, _m, n = k.rpartition("M")
            postes.setdefault(pano, []).append((int(n), k, b))
    try:
        apoios = _apoios(c, barras.values(), edificio, edificio.conjuntos_metalicos)
    except cj.ConjuntoInvalido:                              # todos os apoios apagados: `cargas.guarda_corpos.soltos` avisa
        apoios = []
    baixos = corrimaos_baixos(minhas)
    de_cima: dict[str, list] = {}
    for k, b in minhas.items():
        if e_corrimao(k):
            de_cima.setdefault(k.rpartition("CM")[0], []).append(b)
    for pano, lista in postes.items():
        lista = sorted(lista, key=lambda x: x[0])
        # a força é por metro de corrimão: o vão é o inclinado, entre os topos dos montantes
        vaos = [math.dist(a.fim, b.fim) for (*_a, a), (*_b, b) in zip(lista, lista[1:])]
        # do montante da ponta ao fim do corrimão ou ao canto, que pode ser mais que o pedido (AS.11p)
        tubos = de_cima.get(pano, [])
        if vaos:
            rumo = np.array(lista[-1][2].fim[:2]) - np.array(lista[0][2].fim[:2])
        else:
            rumo = np.subtract(tubos[0].fim[:2], tubos[0].inicio[:2]) if tubos else np.array([1.0, 0.0])
        pontas = [_ate_a_ponta(tubos, lista[i][2], sinal * rumo) for i, sinal in ((0, -1.0), (-1, 1.0))]
        pontas = [max(v["ponta"], x) for x in pontas] if vaos else [max(v["ponta"], sum(pontas) / 2)] * 2             # o único leva o tubo inteiro
        for k, (_n, chave, b) in enumerate(lista):
            trechos = trechos_da_barra(b, cortes.get(b.id))
            braco = b.fim[2] - min(t.a[2] for t in trechos) if trechos else b.comprimento
            apoio = _apoio_de(apoios, np.array(b.inicio, float))
            if apoio is not None and apoio.costas:           # na alma do U: até o meio da placa, que fica no eixo da viga
                braco = b.fim[2] - float(apoio.a[2] + apoio.b[2]) / 2
            # o da ponta leva meio vão e, para o lado de fora, outro tanto ou a sobra do corrimão até o canto, a maior
            meios = [max(vaos[0] / 2, pontas[0]), *(x / 2 for x in vaos), max(vaos[-1] / 2, pontas[1])] if vaos else list(pontas)
            if not vaos and (inteiro := max((sum(t.comprimento for t in tubos) for tubos in baixos.get(pano, [])), default=0.0)):
                meios, saida.no_suporte = [max(pontas[0], inteiro / 2)] * 2, max(saida.no_suporte, inteiro)
                saida.presos_num_so.append(pano)
            if vaos and k in (0, len(lista) - 1) and (alem := _balanco(baixos.get(pano, []), b, lista[1 if k == 0 else -2][2])):
                # o corrimão mais baixo passa em balanço do último montante: c + c²/(2·vão), com o braço dele
                junto = vaos[0 if k == 0 else -1]
                fora = alem + alem ** 2 / 2 / junto
                saida.balanco, saida.no_suporte = max(saida.balanco, alem), max(saida.no_suporte, junto / 2 + fora)
                lado = 0 if k == 0 else -1
                meios[lado] = max(meios[lado], (junto / 2 + fora) * (1 - (v["altura"] - v["altura_baixo"]) / braco) - junto / 2)
            saida.lista.append(Montante(b, chave, meios[k] + meios[k + 1], braco, apoio))
        if vaos and max(vaos) > saida.vao:
            saida.vao, saida.pano_do_vao = max(vaos), pano
    return saida


def piso_junto(edificio, apoio) -> str:
    """A laje ou o piso de grade ou de chapa que acompanha a viga `apoio` em dois terços dela ou mais, na altura dela: vazio sem isso. Diz só que está junto; se está
    preso nela, o modelo não sabe."""
    from estructo.geometria import poligonos as pg
    from estructo.geometria.solidos import solidos_da_laje
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo.macros_escada_giro import piso_sobre_as_vigas
    if apoio.id in piso_sobre_as_vigas(edificio.conjuntos_metalicos):         # AS.11: a marca não muda nada ali (D-4342)
        return ""
    v = (apoio.b - apoio.a)[:2]
    lado = np.array([-v[1], v[0]]) / max(float(np.linalg.norm(v)), 1e-9)
    pontos = [[tuple(apoio.a[:2] + t * v + q * apoio.largura * lado) for q in (-0.6, -0.25, 0.25, 0.6)] for t in np.linspace(0.05, 0.95, 10)]
    cotas = [float(apoio.a[2] + t * (apoio.b[2] - apoio.a[2])) for t in np.linspace(0.05, 0.95, 10)]
    na_altura = lambda z, z0, z1: z1 > z - apoio.alto and z0 < z + apoio.alto + 0.05  # noqa: E731
    nomes, com_laje, com_chapa = [], set(), set()
    for pav in edificio.pavimentos:
        for laje in pav.lajes:
            for x in solidos_da_laje(edificio, laje, pav.id, pav.aberturas):
                for k, (ps, z) in enumerate(zip(pontos, cotas)):
                    if na_altura(z, x.z0, x.z1) and any(pg.ponto_no_poligono(p, x.contorno) != pg.FORA and all(pg.ponto_no_poligono(p, f) == pg.FORA for f in x.furos) for p in ps):
                        com_laje.add(k)
                        nomes.append(laje.nome)
    if len(com_laje) >= 7:
        return f"laje {max(set(nomes), key=nomes.count)}"
    das_macros = {i for c in edificio.conjuntos_metalicos if c.tipo in (cj.ESCADA, cj.ESCADA_LU, cj.ESCADA_CENTRAL, cj.HELICOIDAL, cj.MARINHEIRO, cj.GUARDA_CORPO) for i in c.criadas.values()}
    for q in edificio.chapas_metalicas:
        if abs(q.normal[2]) < 0.999 or q.id in das_macros:
            continue
        x, y = zip(*q.contorno)
        if (max(x) - min(x)) * (max(y) - min(y)) < 0.25:     # chapa de ligação, e não de piso
            continue
        for k, (ps, z) in enumerate(zip(pontos, cotas)):
            if na_altura(z, q.origem[2] - q.espessura / 1000, q.origem[2] + q.espessura / 1000) and any(
                    pg.ponto_no_poligono(q.no_plano((*p, q.origem[2]))[:2], q.contorno) != pg.FORA for p in ps):
                com_chapa.add(k)
    return "piso de grade ou de chapa" if len(com_chapa) >= 7 else ""


def sugestao(piso: str, viga: str) -> str:
    return f"{piso[0].upper()}{piso[1:]} junto de {viga}: se estiver pres{'a' if piso.startswith('laje') else 'o'} nela, marque «O piso segura a viga», e a força no corrimão deixa de torcer a viga e de fleti-la de lado."
