"""Corte rebatido na planta (J.1c, pedido PLA-10 de 09/11/2026). Sem Qt.

O usuário indica um alinhamento (dois pontos a → b) na planta; a seção vertical dos elementos do pavimento por esse
plano é rebatida sobre a planta, em verdadeira grandeza, girando em torno da linha de corte: um ponto da seção com
abscissa u (m, ao longo de a → b) e cota z vai para a + u·d + (z − cota)·n, com d a direção de a → b e n a normal à
esquerda de d. Acima do nível do pavimento fica à esquerda da linha; abaixo (vigas), à direita.

Os elementos são prismas retos (ADR-0006, `geometria.solidos`), então a seção de cada um é um retângulo por trecho do
alinhamento que fica dentro da base: [u0, u1] × [z0, z1]. Entram as vigas e as lajes do pavimento, na ocorrência 1
(no pavimento-tipo todas as ocorrências são iguais em planta). Tipo "rebatido simples" do TQS; com profundidade, de
todo o edifício e renderizado ficam para depois (ROADMAP J.1c).

A laje entra só num trecho junto de cada viga cortada (pedido do Eng. Rodrigo, 09/11/2026: "toda a viga e um pequeno
trecho da laje, de aproximadamente 40 ou 50 cm"): o trecho da laje fica limitado a `TRECHO_LAJE` além das faces da
viga, e a ponta cortada leva o símbolo de interrupção. Sem viga no corte, a laje entra inteira (hipótese, D-33).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

from estructo.geometria import poligonos as pg

Ponto = tuple[float, float]

TRECHO_LAJE = 0.50      # m além da face da viga (pedido de 09/11/2026: 40 a 50 cm; adotado o maior, D-33)


@dataclass(frozen=True)
class SecaoRebatida:
    elemento_id: str
    tipo: str                  # "Viga" ou "Laje"
    u0: float                  # m, ao longo de a → b
    u1: float
    z0: float                  # m, cotas absolutas
    z1: float
    contorno: tuple[Ponto, ...]    # retângulo rebatido na planta, anti-horário
    interrompida_inicio: bool = False   # a seção continua além de u0 e foi interrompida (laje junto da viga)
    interrompida_fim: bool = False      # idem além de u1
    inclinada: bool = False             # rampa (VI.10e4): `contorno` é um paralelogramo, z0 e z1 são os extremos dele


def _parametros_de_corte(a: Ponto, b: Ponto, anel: Sequence[Ponto]) -> list[float]:
    """Parâmetros t ∈ [0, 1] onde o segmento ab cruza ou toca os lados do anel."""
    saida = []
    r = (b[0] - a[0], b[1] - a[1])
    n = len(anel)
    for i in range(n):
        c, d = anel[i], anel[(i + 1) % n]
        s = (d[0] - c[0], d[1] - c[1])
        den = r[0] * s[1] - r[1] * s[0]
        if abs(den) <= 1e-15:
            continue                                   # paralelo: as pontas do lado entram pelos outros lados
        t = ((c[0] - a[0]) * s[1] - (c[1] - a[1]) * s[0]) / den
        w = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / den
        if -1e-12 <= w <= 1 + 1e-12 and 0.0 <= t <= 1.0:
            saida.append(t)
    return saida


def intervalos_dentro(a: Ponto, b: Ponto, contorno: Sequence[Ponto], furos: Sequence[Sequence[Ponto]] = ()
                      ) -> list[tuple[float, float]]:
    """Trechos [u0, u1] (m, a partir de a) do segmento ab dentro do polígono com furos: parte o segmento em todos os
    cruzamentos com os lados e testa o meio de cada pedaço (dentro do contorno e fora dos furos)."""
    comprimento = math.dist(a, b)
    if comprimento <= pg.TOL:
        return []
    ts = {0.0, 1.0}
    for anel in (contorno, *furos):
        ts.update(_parametros_de_corte(a, b, anel))
    ts = sorted(ts)
    saida: list[tuple[float, float]] = []
    for t0, t1 in zip(ts, ts[1:]):
        if (t1 - t0) * comprimento <= pg.TOL:
            continue
        tm = (t0 + t1) / 2
        p = (a[0] + (b[0] - a[0]) * tm, a[1] + (b[1] - a[1]) * tm)
        dentro = pg.ponto_no_poligono(p, contorno) == pg.DENTRO and not any(
            pg.ponto_no_poligono(p, f) != pg.FORA for f in furos)
        if not dentro:
            continue
        u0, u1 = t0 * comprimento, t1 * comprimento
        if saida and abs(saida[-1][1] - u0) <= pg.TOL:
            saida[-1] = (saida[-1][0], u1)
        else:
            saida.append((u0, u1))
    return saida


def sinal_de_leitura(a: Ponto, b: Ponto) -> float:
    """+1 ou −1: para onde vai o "para cima" da seção (±n) para ela ficar de pé no sentido de leitura da planta
    (pedido do Eng. Rodrigo, 09/11/2026 20h22), como os títulos das vigas: a direção ±d de leitura fica com ângulo em
    (−90°, 90°] (horizontal, da esquerda para a direita; vertical, de baixo para cima; nunca de cabeça para baixo).
    O "para cima" é a leitura girada 90° anti-horário, que é n quando o sinal é +1. Assim a ordem dos cliques não vira
    o desenho; os textos do corte giram com ele (pedido de 20h53)."""
    angulo = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    return 1.0 if -90.0 + 1e-9 < angulo <= 90.0 + 1e-9 else -1.0


def rebater(a: Ponto, b: Ponto, u: float, z: float, cota: float, sinal: float = 1.0, girar: bool = False) -> Ponto:
    """Ponto (u, z) da seção rebatido na planta em torno da linha ab, em verdadeira grandeza. Com sinal −1 a seção
    fica de pé no sentido de leitura (`sinal_de_leitura`): sem `girar`, por reflexão em torno da linha (o ponto u fica
    no lugar, como no corte local sobre a planta); com `girar` (corte desenhado fora da planta), por giro de 180° no
    plano do desenho, u medido a partir de b: é a vista verdadeira, olhando para o lado da profundidade, como o 3D
    (D-41, escolha do Eng. Rodrigo de 09/11/2026 21h09). Assim a leitura cresce sempre com u."""
    comprimento = math.dist(a, b)
    d = ((b[0] - a[0]) / comprimento, (b[1] - a[1]) / comprimento)
    n = (-d[1], d[0])
    if girar and sinal < 0:
        u = comprimento - u
    h = (z - cota) * sinal
    return a[0] + d[0] * u + n[0] * h, a[1] + d[1] * u + n[1] * h


def _recortar(intervalos: list[tuple[float, float]], janelas: list[tuple[float, float]]
              ) -> list[tuple[float, float, bool, bool]]:
    """Partes dos intervalos dentro das janelas, com a indicação de qual ponta foi cortada pela janela."""
    saida = []
    for u0, u1 in intervalos:
        for j0, j1 in janelas:
            a, b = max(u0, j0), min(u1, j1)
            if b - a > pg.TOL:
                saida.append((a, b, a > u0 + pg.TOL, b < u1 - pg.TOL))
    return saida


def _unir(janelas: list[tuple[float, float]]) -> list[tuple[float, float]]:
    saida: list[tuple[float, float]] = []
    for j0, j1 in sorted(janelas):
        if saida and j0 <= saida[-1][1] + pg.TOL:
            saida[-1] = (saida[-1][0], max(saida[-1][1], j1))
        else:
            saida.append((j0, j1))
    return saida


def _tirar_faixas(pedaco: tuple[float, float, bool, bool], faixas: list[tuple[float, float]]
                  ) -> list[tuple[float, float, bool, bool]]:
    """O pedaço (u0, u1, interrompido no início, no fim) sem as faixas dadas; a ponta que nasce numa faixa não é
    interrompida (é a face do elemento que recorta)."""
    partes = [pedaco]
    for f0, f1 in faixas:
        novas = []
        for u0, u1, ini, fim in partes:
            if f1 <= u0 + pg.TOL or f0 >= u1 - pg.TOL:
                novas.append((u0, u1, ini, fim))
                continue
            if f0 - u0 > pg.TOL:
                novas.append((u0, f0, ini, False))
            if u1 - f1 > pg.TOL:
                novas.append((f1, u1, False, fim))
        partes = novas
    return partes


def cotas_na_linha(pr, a: Ponto, b: Ponto, u: float) -> tuple[float, float]:
    """(fundo, topo) do sólido na seção, no ponto a u metros de a (a rampa muda de cota ao longo da linha)."""
    if not hasattr(pr, "cotas_em"):
        return pr.z0, pr.z1
    t = u / math.dist(a, b)
    return pr.cotas_em(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def silhueta_da_rampa(pr, faixa, a: Ponto, d: Ponto) -> tuple[Ponto, ...]:
    """O contorno (u, z), convexo, da parte da rampa dentro da faixa da vista, projetada no plano do corte."""
    from shapely.geometry import MultiPoint, Polygon
    parte = Polygon(pr.contorno).buffer(0).intersection(Polygon(faixa).buffer(0))
    if parte.area <= pg.TOL_AREA:
        return ()
    pontos = [((x - a[0]) * d[0] + (y - a[1]) * d[1], z) for x, y in parte.convex_hull.exterior.coords
              for z in pr.cotas_em(x, y)]
    casco = MultiPoint(pontos).convex_hull
    return tuple(casco.exterior.coords)[:-1] if casco.geom_type == "Polygon" else ()


def secoes_rebatidas(prismas, a: Ponto, b: Ponto, cota: float, trecho_laje: float = TRECHO_LAJE,
                     sinal: float = 1.0, girar: bool = False) -> list[SecaoRebatida]:
    """Seções dos prismas (vigas e lajes) pelo plano vertical de ab, rebatidas sobre a planta. A laje fica só até
    `trecho_laje` além das faces das vigas cortadas (inteira se nenhuma viga é cortada). No encontro, a viga
    secciona a laje pela face (pedido de 09/11/2026 20h53): o trecho da laje dentro da largura cortada de uma viga
    cujas cotas cruzam as da laje sai, e a seção da viga fica inteira (prioridade da viga, como no 3D, VIS-09)."""
    vigas = [(pr, iv) for pr in prismas if pr.tipo == "Viga" for iv in intervalos_dentro(a, b, pr.contorno, pr.furos)]
    janelas = _unir([(u0 - trecho_laje, u1 + trecho_laje) for _pr, (u0, u1) in vigas])
    pedacos = [(pr, (u0, u1, False, False)) for pr, (u0, u1) in vigas]
    for pr in prismas:
        if pr.tipo != "Laje":
            continue
        intervalos = intervalos_dentro(a, b, pr.contorno, pr.furos)
        if janelas:
            partes = _recortar(intervalos, janelas)
        else:
            partes = [(u0, u1, False, False) for u0, u1 in intervalos]
        faixas = [(u0, u1) for pv, (u0, u1) in vigas
                  if pv.z0 < max(cotas_na_linha(pr, a, b, u)[1] for u in (u0, u1)) - pg.TOL
                  and pv.z1 > min(cotas_na_linha(pr, a, b, u)[0] for u in (u0, u1)) + pg.TOL]
        pedacos += [(pr, x) for parte in partes for x in _tirar_faixas(parte, faixas)]
    saida = []
    for pr, (u0, u1, ini, fim) in pedacos:
        (f0, t0), (f1, t1) = cotas_na_linha(pr, a, b, u0), cotas_na_linha(pr, a, b, u1)
        cantos = (rebater(a, b, u0, f0, cota, sinal, girar), rebater(a, b, u1, f1, cota, sinal, girar),
                  rebater(a, b, u1, t1, cota, sinal, girar), rebater(a, b, u0, t0, cota, sinal, girar))
        if sinal < 0 and not girar:
            cantos = cantos[::-1]                      # a reflexão inverte o sentido: continua anti-horário
        saida.append(SecaoRebatida(pr.elemento_id, pr.tipo, u0, u1, min(f0, f1), max(t0, t1), cantos, ini, fim,
                                   abs(t1 - t0) > pg.TOL))
    return saida


def secoes_do_pavimento(edificio, pavimento_id: str, a: Ponto, b: Ponto, tipo: str = "local", prismas=None
                        ) -> list[SecaoRebatida]:
    """Seções rebatidas das vigas e lajes do pavimento (ocorrência 1), em torno de ab na cota do pavimento. Tipo
    "local": laje só junto das vigas; "completo": a seção inteira do pavimento (para pôr abaixo da planta).

    `prismas`: o que `prismas_do_pavimento` deu para este pavimento com o modelo como está (IU.F156: a planta com
    vários cortes o pede uma vez, não uma por corte); None, a conta aqui mesmo. O mesmo resultado."""
    if math.dist(a, b) <= pg.TOL:
        return []
    if prismas is None:
        prismas = prismas_do_pavimento(edificio, pavimento_id)
    if prismas is None:
        return []
    partes, cota = prismas
    lugar, chave = (pavimento_id, tuple(a), tuple(b), tipo), (partes, cota)
    achou, secoes = _MEMO_SECOES.achar(lugar, chave)
    if not achou:
        lista = [s for parte in partes for s in parte]
        secoes = tuple(secoes_rebatidas(lista, a, b, cota, TRECHO_LAJE if tipo == "local" else math.inf,
                                        sinal_de_leitura(a, b), girar=tipo != "local"))
        _MEMO_SECOES.guardar(lugar, chave, secoes)
    return list(secoes)


def prismas_do_pavimento(edificio, pavimento_id: str):
    """(prismas de cada viga e laje do pavimento na ocorrência 1, cota da planta), guardados pelo valor; None sem o
    pavimento ou sem instância. IU.F156 (20/12/2026, cortar os tempos do modelador): as assinaturas de todas as vigas
    e lajes custavam ~0,5 ms por corte, e o TÉRREO da OBRA-7 importada tem 13 cortes rebatidos refeitos a cada
    comando (~6 ms); a planta pede isto uma vez por redesenho."""
    from estructo.geometria.solidos import solidos_da_laje_na_vista, solidos_da_viga, tem_rampa
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None:
        return None
    instancias = edificio.instancias_de(pavimento_id)
    if not instancias:
        return None
    cota = instancias[0].cota
    global _MEMO_PRISMAS, _MEMO_SECOES
    from estructo.modelo.assinaturas import MemoPeloValor, assinatura, assinaturas, escalares_das_plantas
    if _MEMO_PRISMAS is None:
        _MEMO_PRISMAS, _MEMO_SECOES = MemoPeloValor(), MemoPeloValor()
    # item 2 do 3º ranking de desempenho (13/12/2026): os prismas de cada viga e laje ficam guardados pelo valor do
    # que a conta lê (o elemento, os campos simples das plantas, que dão as ocorrências e as cotas, os níveis auxiliares
    # da planta e, na laje, as aberturas dela); as seções de cada corte, pelos prismas que ele recebe. Mover um pilar
    # não refaz nada; mover uma viga refaz só os prismas dela (antes: todas as lajes e cubetas, 17 vezes por comando)
    plantas = escalares_das_plantas(edificio)
    niveis = assinaturas(pav.niveis_auxiliares)
    partes = []

    def guardado(lugar, chave, conta):
        achou, prismas = _MEMO_PRISMAS.achar(lugar, chave)
        if not achou:
            prismas = tuple(conta())
            _MEMO_PRISMAS.guardar(lugar, chave, prismas)
        partes.append(prismas)

    for v in pav.vigas:
        guardado((pavimento_id, v.id), (assinatura(v), plantas, niveis),
                 lambda v=v: [s for s in solidos_da_viga(edificio, v, pavimento_id) if s.ocorrencia == 1])
    # 10/12/2026 (Eng. Rodrigo, OBRA-3 R02 folha 023: «quando o corte passa pela capa de concreto, a espessura
    # indicada é da capa; se cruza nervuras, deve mostrar as nervuras»): a laje com vazios (treliçada, nervurada) entra
    # como a vista 3D a desenha, a capa e as nervuras; os vazios (EPS, cubeta) não são Laje e ficam fora da seção
    for lj in pav.lajes:
        dela = tuple(assinatura(x) for x in pav.aberturas if x.laje_id == lj.id)
        if tem_rampa(lj):                      # a ponta dela vai ao topo do patamar
            dela += tuple(assinatura(x) for x in pav.lajes if x.nivel_auxiliar)
        guardado((pavimento_id, lj.id), (assinatura(lj), plantas, niveis, dela),
                 lambda lj=lj: [s for s in solidos_da_laje_na_vista(edificio, lj, pavimento_id, pav.aberturas)
                                if s.ocorrencia == 1 and s.tipo == "Laje"])
    return tuple(partes), cota


_MEMO_PRISMAS = None
_MEMO_SECOES = None


PASSO_AFASTAR_PILAR = 0.05      # m: passo da reta de cortes ao fugir dos pilares (D-1749)
ALCANCE_AFASTAR_PILAR = 1.50    # m: o mais longe que a reta anda de onde estava


def contornos_dos_pilares(edificio, pavimento_id: str) -> list[tuple[Ponto, ...]]:
    """Pegadas dos pilares que aparecem na planta do pavimento: os lances que chegam ou saem da cota dele."""
    from estructo.geometria.solidos import solidos_do_pilar
    instancias = edificio.instancias_de(pavimento_id)
    if not instancias:
        return []
    cota = instancias[0].cota
    return [pr.contorno for pl in edificio.pilares for pr in solidos_do_pilar(edificio, pl)
            if pr.z0 <= cota + 0.01 and pr.z1 >= cota - 0.01]


def _sobre_pilar(secoes, pilares) -> bool:
    return any(pg.area_comum(s.contorno, c) > 1e-6 for s in secoes for c in pilares)


def _vigas(secoes) -> list[str]:
    return sorted(s.elemento_id for s in secoes if s.tipo == "Viga")


def retas_fora_dos_pilares(edificio, pavimento_id: str, cortes: list) -> list:
    """D-1749 (Eng. Rodrigo, 11/12/2026, Cobertura da OBRA-2: «evite posicionar os cortes rebatidos de forma que fiquem
    sobrepostos sobre algum pilar»; «os cortes ficam alinhados por uma reta horizontal/vertical ao longo de toda a
    planta»). Os cortes «local» horizontais com o mesmo y (e os verticais com o mesmo x) formam uma reta; se a seção
    rebatida de algum deles cai sobre um pilar, a reta inteira anda, de `PASSO_AFASTAR_PILAR` em passo, até
    `ALCANCE_AFASTAR_PILAR` para um lado ou outro (o menor deslocamento), onde nenhum corte dela toca pilar e cada um
    ainda corta as mesmas vigas. Sem posição assim, a reta fica onde estava. Devolve os cortes (novos onde a reta andou)."""
    from dataclasses import replace
    pilares = contornos_dos_pilares(edificio, pavimento_id)
    if not pilares:
        return list(cortes)
    retas: dict[tuple[str, float], list[int]] = {}
    for i, c in enumerate(cortes):
        if getattr(c, "tipo", "") != "local":
            continue
        (x0, y0), (x1, y1) = c.a, c.b
        if abs(y0 - y1) <= pg.TOL:
            retas.setdefault(("h", round(y0, 3)), []).append(i)
        elif abs(x0 - x1) <= pg.TOL:
            retas.setdefault(("v", round(x0, 3)), []).append(i)
    saida = list(cortes)
    for (eixo, _coord), indices in retas.items():
        def mover(c, d):
            dx, dy = (0.0, d) if eixo == "h" else (d, 0.0)
            return ((c.a[0] + dx, c.a[1] + dy), (c.b[0] + dx, c.b[1] + dy))
        originais = {i: secoes_do_pavimento(edificio, pavimento_id, cortes[i].a, cortes[i].b) for i in indices}
        if not any(_sobre_pilar(originais[i], pilares) for i in indices):
            continue
        passos = int(round(ALCANCE_AFASTAR_PILAR / PASSO_AFASTAR_PILAR))
        for k in range(1, passos + 1):
            achou = None
            for d in (k * PASSO_AFASTAR_PILAR, -k * PASSO_AFASTAR_PILAR):
                novos = {i: mover(cortes[i], d) for i in indices}
                ok = True
                for i in indices:
                    sec = secoes_do_pavimento(edificio, pavimento_id, *novos[i])
                    if _sobre_pilar(sec, pilares) or _vigas(sec) != _vigas(originais[i]):
                        ok = False
                        break
                if ok:
                    achou = novos
                    break
            if achou is not None:
                for i, (a, b) in achou.items():
                    saida[i] = replace(cortes[i], a=(round(a[0], 4), round(a[1], 4)), b=(round(b[0], 4), round(b[1], 4)))
                break
    return saida


def fora_da_planta(secoes: Sequence[SecaoRebatida], a: Ponto, b: Ponto, cota: float, cantos: Sequence[Ponto],
                   margem: float, cotas_extra: Sequence[float] = (), sinal: float = 1.0
                   ) -> tuple[list[SecaoRebatida], float]:
    """Corte do pavimento inteiro desenhado fora da planta (pedidos de 09/11/2026): a seção rebatida é transladada
    para o lado oposto ao da vista (−n), paralela à linha de corte e alinhada ponto a ponto com a planta (o ponto u
    fica na perpendicular à linha que passa por a + u·d). Afastamento D = (quanto a planta, pelos `cantos`, se
    estende para −n) + margem + (topo da seção acima do nível), para o topo, voltado para a planta, não a tocar.
    Devolve as seções transladadas e D."""
    comprimento = math.dist(a, b)
    d = ((b[0] - a[0]) / comprimento, (b[1] - a[1]) / comprimento)
    n = (-d[1], d[0])
    extensao = max([-((c[0] - a[0]) * n[0] + (c[1] - a[1]) * n[1]) for c in cantos] + [0.0])
    # quanto o desenho volta para o lado da planta (+n): o topo, de pé no sentido de n; a base, virado (sinal −1);
    # cotas_extra: a vista além do plano (J.1p)
    zs = [z for s in secoes for z in (s.z0, s.z1)] + list(cotas_extra)
    topo = max([(z - cota) * sinal for z in zs] + [0.0])
    dist = extensao + margem + topo
    dx, dy = -n[0] * dist, -n[1] * dist
    return [SecaoRebatida(s.elemento_id, s.tipo, s.u0, s.u1, s.z0, s.z1,
                          tuple((x + dx, y + dy) for x, y in s.contorno), s.interrompida_inicio, s.interrompida_fim,
                          s.inclinada)
            for s in secoes], dist


# --- Vista além do plano (J.1p, pedido de 09/11/2026) ---------------------------------------------------------------
# No corte do pavimento inteiro com profundidade, os elementos entre o plano de corte e o fundo da caixa de escopo
# aparecem em vista (projetados no plano, sem hachura). Os pilares ficam segmentados como no exemplo do Eng. Rodrigo:
# só um trecho acima do topo da laje e abaixo do fundo das vigas, com o símbolo de interrupção nas pontas.
TRECHO_PILAR = 0.60     # m acima do nível e abaixo do fundo da viga mais baixa (D-39, confirmado em 09/11/2026)


@dataclass(frozen=True)
class VistaAlem:
    elemento_id: str
    tipo: str                  # "Pilar", "Viga" ou "Laje"
    u0: float                  # m, ao longo de a → b
    u1: float
    z0: float                  # m, cotas absolutas
    z1: float
    quebra_baixo: bool = False  # o pilar continua abaixo de z0 (símbolo de interrupção na aresta de baixo)
    quebra_cima: bool = False   # idem acima de z1
    poligono: tuple[Ponto, ...] = ()    # rampa (VI.10e4): a silhueta (u, z); vazio = o retângulo


def _faixa_da_vista(a: Ponto, b: Ponto, profundidade: float) -> tuple[tuple[float, float], tuple[float, float],
                                                                      list[Ponto]]:
    comprimento = math.dist(a, b)
    d = ((b[0] - a[0]) / comprimento, (b[1] - a[1]) / comprimento)
    n = (-d[1], d[0])
    atras = -1e-3                              # 1 mm aquém do plano: o que o plano corta também aparece
    faixa = [(a[0] + n[0] * atras, a[1] + n[1] * atras), (b[0] + n[0] * atras, b[1] + n[1] * atras),
             (b[0] + n[0] * profundidade, b[1] + n[1] * profundidade),
             (a[0] + n[0] * profundidade, a[1] + n[1] * profundidade)]
    return d, n, faixa


def _trechos_u(contorno: Sequence[Ponto], faixa: Sequence[Ponto], a: Ponto, d: tuple[float, float],
               comprimento: float, furos: Sequence[Sequence[Ponto]] = ()) -> list[tuple[float, float]]:
    """Projeções em u (m, ao longo de a → b) da parte da base (menos os furos) dentro da faixa da vista, unidas onde se
    sobrepõem; [] se não toca. Um furo que atravessa a faixa separa os trechos."""
    import pyclipper
    escala = 1e6
    pc = pyclipper.Pyclipper()
    pc.AddPath([(round(x * escala), round(y * escala)) for x, y in contorno], pyclipper.PT_SUBJECT, True)
    for furo in furos:
        pc.AddPath([(round(x * escala), round(y * escala)) for x, y in furo], pyclipper.PT_SUBJECT, True)
    pc.AddPath([(round(x * escala), round(y * escala)) for x, y in faixa], pyclipper.PT_CLIP, True)
    partes = pc.Execute(pyclipper.CT_INTERSECTION, pyclipper.PFT_EVENODD, pyclipper.PFT_NONZERO)
    intervalos = []
    for parte in partes:
        us = [((x / escala - a[0]) * d[0] + (y / escala - a[1]) * d[1]) for x, y in parte]
        u0, u1 = max(min(us), 0.0), min(max(us), comprimento)
        if u1 - u0 > pg.TOL:
            intervalos.append((u0, u1))
    return _unir(intervalos)


def vista_alem_do_plano(edificio, pavimento_id: str, a: Ponto, b: Ponto, profundidade: float,
                        trecho_pilar: float = TRECHO_PILAR) -> list[VistaAlem]:
    """Vigas do pavimento (ocorrência 1) e pilares que tocam a faixa entre o plano ab e a profundidade da vista (para
    a esquerda de a → b), projetados no plano: retângulos [u0, u1] × [z0, z1]. O pilar fica só entre o fundo da viga
    mais baixa menos `trecho_pilar` e o nível mais `trecho_pilar`; onde continua além, a ponta é interrompida."""
    from estructo.geometria.solidos import RampaNaVista, na_inclinacao, solidos_da_laje, solidos_da_viga, solidos_do_pilar, tem_rampa
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    comprimento = math.dist(a, b)
    if pav is None or comprimento <= pg.TOL or profundidade <= pg.TOL:
        return []
    instancias = edificio.instancias_de(pavimento_id)
    if not instancias:
        return []
    cota = instancias[0].cota
    d, _n, faixa = _faixa_da_vista(a, b, profundidade)
    saida: list[VistaAlem] = []
    vigas = [s for v in pav.vigas for s in solidos_da_viga(edificio, v, pavimento_id) if s.ocorrencia == 1]
    for pr in vigas:
        for u0, u1 in _trechos_u(pr.contorno, faixa, a, d, comprimento, pr.furos):
            saida.append(VistaAlem(pr.elemento_id, "Viga", u0, u1, pr.z0, pr.z1))
    # lajes dentro da caixa de escopo (resposta à D-39, 09/11/2026): a parte da laje na faixa, em vista
    for lj in pav.lajes:
        for pr in solidos_da_laje(edificio, lj, pavimento_id, pav.aberturas):
            if pr.ocorrencia != 1:
                continue
            pr = na_inclinacao(edificio, lj, pr) if tem_rampa(lj) else pr
            if isinstance(pr, RampaNaVista):
                if poligono := silhueta_da_rampa(pr, faixa, a, d):
                    us, zs = zip(*poligono)
                    saida.append(VistaAlem(pr.elemento_id, "Laje", min(us), max(us), min(zs), max(zs), poligono=poligono))
                continue
            for u0, u1 in _trechos_u(pr.contorno, faixa, a, d, comprimento, pr.furos):
                saida.append(VistaAlem(pr.elemento_id, "Laje", u0, u1, pr.z0, pr.z1))
    fundo = min([pr.z0 for pr in vigas] + [cota]) - trecho_pilar
    topo = max([pr.z1 for pr in vigas] + [cota]) + trecho_pilar
    xs, ys = [q[0] for q in faixa], [q[1] for q in faixa]
    for pilar in edificio.pilares:
        # pré-filtro em planta: o ponto de inserção do pilar perto da caixa da faixa
        alcance = max([lc.b + lc.h for lc in pilar.lances] + [0.0])     # cobre a diagonal com inserção no canto
        alcance = max([alcance] + [math.hypot(u, v) for lc in pilar.lances for u, v in (lc.poligono or ())])
        if not (min(xs) - alcance <= pilar.x <= max(xs) + alcance
                and min(ys) - alcance <= pilar.y <= max(ys) + alcance):
            continue
        prismas = solidos_do_pilar(edificio, pilar)     # o recorte em z decide se o pilar aparece neste nível
        if not prismas:
            continue
        z_min, z_max = min(p.z0 for p in prismas), max(p.z1 for p in prismas)
        pedacos: list[list] = []                         # [u0, u1, z0, z1]; lances de mesma seção viram um só
        for pr in sorted(prismas, key=lambda p: p.z0):
            z0, z1 = max(pr.z0, fundo), min(pr.z1, topo)
            if z1 - z0 <= pg.TOL:
                continue
            trechos = _trechos_u(pr.contorno, faixa, a, d, comprimento)
            if not trechos:
                continue
            trecho = (trechos[0][0], trechos[-1][1])
            ultimo = pedacos[-1] if pedacos else None
            if (ultimo is not None and abs(ultimo[0] - trecho[0]) <= pg.TOL and abs(ultimo[1] - trecho[1]) <= pg.TOL
                    and abs(ultimo[3] - z0) <= pg.TOL):
                ultimo[3] = z1
            else:
                pedacos.append([trecho[0], trecho[1], z0, z1])
        for u0, u1, z0, z1 in pedacos:
            saida.append(VistaAlem(pilar.id, "Pilar", u0, u1, z0, z1,
                                   quebra_baixo=abs(z0 - fundo) <= pg.TOL and z_min < fundo - pg.TOL,
                                   quebra_cima=abs(z1 - topo) <= pg.TOL and z_max > topo + pg.TOL))
    return saida


def niveis_das_lajes(secoes: Sequence[SecaoRebatida]) -> list[float]:
    """Níveis do topo das lajes cortadas (m, cota absoluta, ao mm), do mais alto ao mais baixo (pedido de 09/11/2026:
    a cota do nível da laje no corte)."""
    return sorted({round(s.z1, 3) for s in secoes if s.tipo == "Laje" and not s.inclinada}, reverse=True)
