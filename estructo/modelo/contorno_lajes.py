"""J.3c: laje sem contorno fechado (pedido do Eng. Rodrigo, 09/11/2026 22h21 e 22h22). Sem Qt.

Como no TQS, o título define a laje e o contorno vem das vigas e dos fechamentos de bordo. Quando um comando tira o
apoio de um lado do contorno (apagar ou mover a viga ou o bordo daquele lado), a laje perde a geometria: some da planta
e do 3D e fica só o título, em vermelho, no mesmo lugar (`Laje.ponto_titulo`). Quando outro comando fecha de novo um
painel em volta desse título (viga ou fechamento de bordo novo), a laje volta com o contorno do painel.

Regras (hipóteses D-44):
- só abre a laje cujos lados estavam todos sobre eixos de viga ou bordo antes do comando e deixam de estar depois
  (a laje desenhada à mão, sem vigas em volta, não é afetada);
- fecha a laje sem contorno quando o título cai dentro de um painel do arranjo dos eixos (`planta.paineis`) em que não
  há outra laje (área em comum) nem outro título de laje sem contorno;
- furos ficam guardados e voltam junto; o deslocamento do título vira automático ao fechar.

Correção de 10/11/2026 (Rodrigo: "mesmo deletando vigas, as lajes ainda continuam existindo"): a regra acima só
valia para a laje com todos os lados exatamente sobre os eixos (tolerância de 1e-6 m). A laje cujo contorno foi
desenhado pelas faces da viga, ou com um lado só em parte sobre vigas, ficava inteira depois de apagar a viga. Agora a
laje também abre quando:
- o comando apaga uma viga ou um bordo da lista `vigas_contorno` da laje; ou
- o comprimento dos lados da laje apoiado em vigas ou bordos diminui. Um lado está apoiado num trecho de viga quando
  é paralelo a ele e fica dentro da faixa da viga em planta (largura, alinhamento e excentricidade) com folga de
  `FOLGA_APOIO`; o bordo não tem largura (só a folga). A laje sem nenhum lado apoiado continua fora da regra.
"""
from __future__ import annotations

import copy
import dataclasses
import math
from typing import Sequence

from estructo.geometria import poligonos as pg

TOL = 1e-6              # m: colinearidade e cobertura dos lados
FOLGA_APOIO = 0.02      # m: além da faixa da viga, o lado da laje ainda conta como apoiado nela
TOL_ANGULO = 1e-3       # rad: lado da laje paralelo ao trecho da viga
TOL_PERDA = 0.01        # m: perda de comprimento apoiado que abre a laje


def _lado_coberto(a, b, eixos: Sequence[Sequence[tuple[float, float]]], tol: float = TOL) -> bool:
    """O lado a→b inteiro fica sobre a união dos trechos colineares dos eixos (projeção no parâmetro t ∈ [0, L])."""
    comp = math.dist(a, b)
    if comp <= tol:
        return True
    ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
    trechos = []
    for eixo in eixos:
        for c, d in zip(eixo, eixo[1:]):
            dc = abs((c[0] - a[0]) * uy - (c[1] - a[1]) * ux)
            dd = abs((d[0] - a[0]) * uy - (d[1] - a[1]) * ux)
            if dc > tol or dd > tol:
                continue
            tc = (c[0] - a[0]) * ux + (c[1] - a[1]) * uy
            td = (d[0] - a[0]) * ux + (d[1] - a[1]) * uy
            trechos.append((min(tc, td), max(tc, td)))
    alcance = 0.0
    for lo, hi in sorted(trechos):
        if lo > alcance + tol:
            return False
        alcance = max(alcance, hi)
        if alcance >= comp - tol:
            return True
    return alcance >= comp - tol


def contorno_coberto(contorno: Sequence[tuple[float, float]], eixos) -> bool:
    """Todos os lados do contorno sobre eixos de viga ou bordo."""
    if len(contorno) < 3:
        return False
    eixos = _eixos_perto(contorno, eixos)
    lados = zip(contorno, list(contorno[1:]) + [contorno[0]])
    return all(_lado_coberto(a, b, eixos) for a, b in lados)


def _eixos_perto(contorno, eixos, tol: float = TOL):
    """IU.F107 (15/12/2026, comandos ≤ 50 ms): os trechos dos eixos cuja caixa encosta na caixa do contorno (folga de
    10 × TOL), cada um como eixo de dois pontos, na ordem de antes. Em `_lado_coberto` um trecho só pesa se fica a até
    TOL da reta do lado e com parte do parâmetro t em [−TOL, L + TOL] (um trecho todo antes de a não passa o alcance
    de 0; um todo depois de b só chega quando o lado já está decidido): a caixa dele então encosta na do lado, que fica
    dentro da do contorno. Os de longe não mudam a resposta; apagar uma viga no LAZER da OBRA-7 testava as ~16 lajes
    perto contra os ~280 trechos da planta, duas vezes."""
    xs = [p[0] for p in contorno]
    ys = [p[1] for p in contorno]
    m = 10 * tol
    x0, x1, y0, y1 = min(xs) - m, max(xs) + m, min(ys) - m, max(ys) + m
    saida = []
    for eixo in eixos:
        for c, d in zip(eixo, eixo[1:]):
            if (min(c[0], d[0]) <= x1 and max(c[0], d[0]) >= x0 and min(c[1], d[1]) <= y1
                    and max(c[1], d[1]) >= y0):
                saida.append((c, d))
    return saida


def _faixas_laterais(vigas, bordos) -> list[tuple[tuple, tuple, float, float]]:
    """Trechos (a, b, lado direito, lado esquerdo): deslocamentos laterais da faixa em relação ao eixo a→b, positivos
    para a esquerda, como em `geometria.solidos.faixa_viga` (alinhamento e excentricidade da viga)."""
    saida = []
    for v in vigas:
        b = float(getattr(v, "b", 0.0) or 0.0)
        alinhamento = getattr(v, "alinhamento", "Eixo")
        esq, dir_ = {"Face superior": (0.0, -b), "Face inferior": (b, 0.0)}.get(alinhamento, (b / 2, -b / 2))
        exc = float(getattr(v, "excentricidade", 0.0) or 0.0)
        for a, c in zip(v.pontos, v.pontos[1:]):
            saida.append((tuple(a), tuple(c), dir_ + exc, esq + exc))
    for bd in bordos:
        for a, c in zip(bd.pontos, bd.pontos[1:]):
            saida.append((tuple(a), tuple(c), 0.0, 0.0))
    return saida


class _EixosComCaixas:
    """IU.F152 (20/12/2026): os trechos dos eixos com as caixas num vetor, para o `_eixos_perto` de muitos contornos
    contra a mesma lista (uma comparação vetorial por contorno em vez do laço por trecho). Dá a mesma lista, na
    mesma ordem: as mesmas comparações de números, feitas pelo numpy."""
    __slots__ = ("trechos", "x0", "x1", "y0", "y1")

    def __init__(self, eixos):
        import numpy as np
        self.trechos = [(c, d) for eixo in eixos for c, d in zip(eixo, eixo[1:])]
        m = np.asarray([(c[0], c[1], d[0], d[1]) for c, d in self.trechos], dtype=float).reshape(-1, 4)
        self.x0, self.x1 = np.minimum(m[:, 0], m[:, 2]), np.maximum(m[:, 0], m[:, 2])
        self.y0, self.y1 = np.minimum(m[:, 1], m[:, 3]), np.maximum(m[:, 1], m[:, 3])

    def perto(self, contorno, tol: float = TOL):
        """= `_eixos_perto(contorno, eixos, tol)`."""
        import numpy as np
        xs = [p[0] for p in contorno]
        ys = [p[1] for p in contorno]
        m = 10 * tol
        x0, x1, y0, y1 = min(xs) - m, max(xs) + m, min(ys) - m, max(ys) + m
        dentro = np.flatnonzero((self.x0 <= x1) & (self.x1 >= x0) & (self.y0 <= y1) & (self.y1 >= y0))
        trechos = self.trechos
        return [trechos[i] for i in dentro.tolist()]


def comprimento_apoiado(contorno: Sequence[tuple[float, float]], faixas, folga: float = FOLGA_APOIO) -> float:
    """Soma, nos lados do contorno, do comprimento que fica dentro da faixa de um trecho de viga ou bordo paralelo
    (união dos trechos de cada lado; projeção no parâmetro t ∈ [0, L] do lado)."""
    return sum(apoio_por_lado(contorno, faixas, folga))


def _triagem_das_faixas(faixas, folga: float):
    """M8 (13/12/2026): função (a, b, comprimento do lado) → as faixas, na ordem da lista, que podem apoiar o lado a→b.
    Para apoiar, o trecho c→d fica paralelo ao lado (até TOL_ANGULO), com as duas pontas do lado a até a meia-faixa
    mais a folga da reta dele, e se sobrepõe ao lado ao longo dele: então a caixa do trecho fica a até cerca dessa
    distância da caixa do lado. A margem abaixo é bem maior; as que ficam fora não somariam nada. Com poucas faixas,
    None (a lista inteira)."""
    if len(faixas) < 16:
        return None
    import numpy as np
    m = np.asarray([(c[0], c[1], d[0], d[1], max(abs(dr), abs(es))) for c, d, dr, es in faixas], dtype=float)
    x0, x1 = np.minimum(m[:, 0], m[:, 2]), np.maximum(m[:, 0], m[:, 2])
    y0, y1 = np.minimum(m[:, 1], m[:, 3]), np.maximum(m[:, 1], m[:, 3])
    base = m[:, 4] + folga + 0.05 + 2 * TOL_ANGULO * np.hypot(m[:, 2] - m[:, 0], m[:, 3] - m[:, 1])

    def perto(a, b, comp):
        r = base + 2 * TOL_ANGULO * comp
        dentro = np.flatnonzero((x0 <= max(a[0], b[0]) + r) & (x1 >= min(a[0], b[0]) - r)
                                & (y0 <= max(a[1], b[1]) + r) & (y1 >= min(a[1], b[1]) - r))
        return [faixas[i] for i in dentro.tolist()]

    def para_contorno(contorno):
        """IU.F152 (20/12/2026): a mesma triagem para os lados de um contorno, com uma comparação vetorial só: as faixas
        perto da caixa do contorno com a margem do maior lado (contém as de cada lado, que fica dentro dessa caixa e
        tem margem menor) e, lado a lado, as mesmas comparações de `perto` em Python, nos mesmos números."""
        xs = [p[0] for p in contorno]
        ys = [p[1] for p in contorno]
        cx0, cx1, cy0, cy1 = min(xs), max(xs), min(ys), max(ys)
        lmax = max(math.dist(a, b) for a, b in zip(contorno, list(contorno[1:]) + [contorno[0]]))
        r = base + 2 * TOL_ANGULO * lmax
        dentro = np.flatnonzero((x0 <= cx1 + r) & (x1 >= cx0 - r) & (y0 <= cy1 + r) & (y1 >= cy0 - r)).tolist()
        sub = list(zip(dentro, x0[dentro].tolist(), x1[dentro].tolist(), y0[dentro].tolist(), y1[dentro].tolist(),
                       base[dentro].tolist()))

        def perto_lado(a, b, comp):
            extra = 2 * TOL_ANGULO * comp
            ax, bx, ay, by = max(a[0], b[0]), min(a[0], b[0]), max(a[1], b[1]), min(a[1], b[1])
            return [faixas[i] for i, fx0, fx1, fy0, fy1, bs in sub
                    if fx0 <= ax + (bs + extra) and fx1 >= bx - (bs + extra)
                    and fy0 <= ay + (bs + extra) and fy1 >= by - (bs + extra)]
        return perto_lado
    perto.para_contorno = para_contorno
    return perto


_TRIAGEM: list = []          # IU.F107: [(faixas, folga, triagem)] da última lista de faixas


def _triagem_guardada(faixas, folga: float):
    """IU.F107 (15/12/2026): a triagem da mesma lista de faixas (o mesmo objeto, sem mudança de conteúdo) e da mesma
    folga feita uma vez: `ajustar_lajes` pede o apoio de cada laje perto contra a mesma lista e a triagem montava os
    vetores das ~280 faixas a cada laje. A lista guardada é conferida por valor (uma cópia rasa das tuplas)."""
    for guardadas, f, copia, triagem in _TRIAGEM:
        if guardadas is faixas and f == folga and copia == faixas:
            return triagem
    triagem = _triagem_das_faixas(faixas, folga)
    _TRIAGEM[:] = [(faixas, folga, list(faixas), triagem)] + _TRIAGEM[:1]
    return triagem


def apoio_por_lado(contorno: Sequence[tuple[float, float]], faixas, folga: float = FOLGA_APOIO) -> list[float]:
    """Comprimento apoiado de cada lado do contorno (lado k = vértice k → k + 1), na regra de `comprimento_apoiado`."""
    if len(contorno) < 3:
        return []
    triagem = _triagem_guardada(faixas, folga)
    if triagem is not None:
        triagem = triagem.para_contorno(contorno)                       # IU.F152
    return [_apoio_do_lado(a, b, faixas, triagem, folga) for a, b in zip(contorno, list(contorno[1:]) + [contorno[0]])]


def _apoio_do_lado(a, b, faixas, triagem, folga: float) -> float:
    """O comprimento apoiado do lado a→b (uma parcela de `apoio_por_lado`; `triagem` de `_triagem_guardada`)."""
    comp = math.dist(a, b)
    if comp <= TOL:
        return 0.0
    ux, uy = (b[0] - a[0]) / comp, (b[1] - a[1]) / comp
    trechos = []
    for c, d, direita, esquerda in (triagem(a, b, comp) if triagem is not None else faixas):
        ce = math.dist(c, d)
        if ce <= TOL:
            continue
        vx, vy = (d[0] - c[0]) / ce, (d[1] - c[1]) / ce
        if abs(ux * vy - uy * vx) > TOL_ANGULO:
            continue                                    # não paralelos
        # deslocamento lateral do lado da laje em relação ao eixo c→d (positivo à esquerda de c→d)
        s_a = (a[0] - c[0]) * -vy + (a[1] - c[1]) * vx
        s_b = (b[0] - c[0]) * -vy + (b[1] - c[1]) * vx
        if min(s_a, s_b) < direita - folga or max(s_a, s_b) > esquerda + folga:
            continue
        tc = (c[0] - a[0]) * ux + (c[1] - a[1]) * uy
        td = (d[0] - a[0]) * ux + (d[1] - a[1]) * uy
        lo, hi = max(0.0, min(tc, td)), min(comp, max(tc, td))
        if hi > lo:
            trechos.append((lo, hi))
    alcance = coberto = 0.0
    for lo, hi in sorted(trechos):
        lo = max(lo, alcance)
        if hi > lo:
            coberto += hi - lo
            alcance = hi
    return coberto


def lados_soltos(antes: Sequence[tuple[float, float]], depois: Sequence[tuple[float, float]], faixas_antes,
                 faixas_depois) -> list[int]:
    """Regra do Eng. Rodrigo (07/12/2026 13h48 Cuiabá): o formato da laje só muda movendo vigas, pilares e
    fechamentos de bordo. Lados (k = vértice k → k + 1, os dois contornos com os mesmos vértices) que estavam apoiados
    e perdem parte do apoio, em fração do comprimento do lado, quando o contorno vai de `antes` a `depois` com as vigas
    e bordos como ficam (`faixas_depois`). Lado sem apoio antes fica fora da regra."""
    if len(antes) != len(depois) or len(antes) < 3:
        return []
    ap0, ap1 = apoio_por_lado(antes, faixas_antes), apoio_por_lado(depois, faixas_depois)
    lados0 = list(zip(antes, list(antes[1:]) + [antes[0]]))
    lados1 = list(zip(depois, list(depois[1:]) + [depois[0]]))
    soltos = []
    for k, ((a0, b0), (a1, b1)) in enumerate(zip(lados0, lados1)):
        l0, l1 = math.dist(a0, b0), math.dist(a1, b1)
        if l0 <= TOL or ap0[k] <= TOL_PERDA:
            continue
        if l1 <= TOL or ap1[k] / l1 < ap0[k] / l0 - 1e-3:
            soltos.append(k)
    return soltos


def apoios_da_laje(laje, vigas, bordos) -> list[str]:
    """Vigas e bordos de que a laje depende: a lista `vigas_contorno` ou, quando vazia (laje importada ou lançada sem
    a lista), os que apoiam algum lado dela em planta (regra de `comprimento_apoiado`)."""
    if laje.vigas_contorno:
        return list(laje.vigas_contorno)
    if len(laje.contorno) < 3:
        return []
    return [x.id for x in vigas if comprimento_apoiado(laje.contorno, _faixas_laterais([x], [])) > TOL_PERDA] + \
        [x.id for x in bordos if comprimento_apoiado(laje.contorno, _faixas_laterais([], [x])) > TOL_PERDA]


def posicao_do_titulo(laje) -> tuple[float, float]:
    """Onde está o título: o ponto guardado (laje sem contorno) ou o centroide mais o deslocamento do grip."""
    if laje.ponto_titulo is not None and len(laje.contorno) < 3:
        return tuple(laje.ponto_titulo)
    c = pg.centroide(laje.contorno)
    d = laje.deslocamento_titulo or (0.0, 0.0)
    return (c[0] + d[0], c[1] + d[1])


def _estado_depois(edificio, dif, pav):
    """Vigas, bordos e lajes do pavimento como ficam depois da diferença (sem aplicá-la)."""
    apagados = {e.id for e in dif.apagados}
    alterados = {e.id: e.depois for e in dif.alterados}

    def lista(objetos, tipo):
        saida = [alterados.get(o.id, o) for o in objetos if o.id not in apagados]
        saida += [e.objeto for e in dif.criados if e.tipo == tipo and e.pavimento_id == pav.id]
        return saida
    return lista(pav.vigas, "Viga"), lista(pav.bordos, "FechamentoBordo"), lista(pav.lajes, "Laje")


def _perto_do_que_mudou(pav, vigas, bordos, dif):
    """M8 (2º diagnóstico de desempenho, 13/12/2026): função que diz se o contorno pode ser afetado pelas vigas e bordos
    que a diferença cria, muda ou apaga (as versões de antes e de depois). O grip de uma viga refazia o apoio de todas
    as lajes do pavimento contra todas as vigas (22–90 ms na OBRA-7). Um trecho só apoia um lado (`apoio_por_lado`)
    se fica paralelo a ele, dentro da faixa da viga mais a folga, e se sobrepõe a ele ao longo do lado; e só cobre um
    lado (`_lado_coberto`) se fica sobre a reta dele e encosta nele. Nos dois casos a caixa do trecho fica a até a
    meia-faixa mais a folga da caixa do contorno; a margem abaixo é bem maior que isso. Longe de todos os mexidos, o
    apoio e a cobertura do contorno são os mesmos antes e depois (as mesmas parcelas, na mesma ordem) e a laje não
    abre: pular a conta dá o mesmo resultado."""
    ids = {e.id for e in (*dif.criados, *dif.alterados, *dif.apagados) if e.tipo in ("Viga", "FechamentoBordo")}
    mexidos = [o for o in (*pav.vigas, *pav.bordos, *vigas, *bordos) if o.id in ids]
    if not mexidos:
        return lambda contorno, paralelo=False: False
    meia = max(float(getattr(o, "b", 0.0) or 0.0) + abs(float(getattr(o, "excentricidade", 0.0) or 0.0))
               for o in mexidos)
    trechos = [(min(a[0], c[0]), min(a[1], c[1]), max(a[0], c[0]), max(a[1], c[1]), math.dist(a, c),
                (c[0] - a[0], c[1] - a[1]))
               for o in mexidos for a, c in zip(o.pontos, o.pontos[1:])]

    def perto(contorno, paralelo: bool = False) -> bool:
        """`paralelo` (IU.F152, para um lado a→b): só os trechos mexidos paralelos ao lado, os únicos que entram no
        apoio dele (`_apoio_do_lado` descarta os de ângulo acima de TOL_ANGULO; aqui a margem é o dobro)."""
        if not contorno:
            return False
        xs, ys = [p[0] for p in contorno], [p[1] for p in contorno]
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        diag = math.hypot(x1 - x0, y1 - y0)
        if paralelo:
            (ax, ay), (bx, by) = contorno[0], contorno[-1]
            comp_lado = math.hypot(bx - ax, by - ay)
        for a0, b0, a1, b1, comp, (dx, dy) in trechos:
            m = meia + FOLGA_APOIO + 0.05 + 2 * TOL_ANGULO * (diag + comp)
            if a0 <= x1 + m and a1 >= x0 - m and b0 <= y1 + m and b1 >= y0 - m:
                if (paralelo and comp > TOL and comp_lado > TOL
                        and abs((bx - ax) * dy - (by - ay) * dx) > 2 * TOL_ANGULO * comp_lado * comp):
                    continue
                return True
        return False
    return perto


def secoes_dos_pilares(edificio, pav_id: str) -> tuple[tuple[tuple[float, float], ...], ...]:
    """FA.1: a seção em planta de cada pilar que passa pela planta ou chega a ela (`lance_no_nivel`)."""
    from estructo.geometria.solidos import contorno_do_pilar
    from estructo.modelo.elementos import lance_no_nivel, lances_no_nivel_de_todos
    saida = []
    pilares = list(getattr(edificio, "pilares", ())) if edificio is not None else []
    try:                                     # IU.F143: as ocorrências dos pavimentos montadas uma vez
        lances = lances_no_nivel_de_todos(edificio, pav_id)
    except (TypeError, ValueError, IndexError, AttributeError, StopIteration):
        lances = None                        # um pilar com dado quebrado: um a um, como antes
    for k, pilar in enumerate(pilares):
        try:
            lance = lances[k] if lances is not None else lance_no_nivel(edificio, pilar, pav_id)
            if lance is not None:
                saida.append(tuple((float(q[0]), float(q[1])) for q in contorno_do_pilar(pilar, lance)))
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
    return tuple(saida)


def eixos_dos_paineis(vigas, bordos, pilares=()) -> list[list[tuple[float, float]]]:
    """FA.1 (Eng. Rodrigo, 17/12/2026): os eixos das vigas e dos bordos que formam os painéis, mais as ligações da ponta
    da viga que só apoia na face de um pilar (`pilares`: seções em planta) ou de outra viga (`planta.ligacoes_pela_face`)."""
    from estructo.geometria.solidos import faixa_viga
    from estructo.planta import eixos_com_ligacoes
    eixos = [list(v.pontos) for v in vigas] + [list(b.pontos) for b in bordos]
    faixas = []
    for k, v in enumerate(vigas):
        b = float(getattr(v, "b", 0.0) or 0.0)
        for a, c in zip(v.pontos, v.pontos[1:]):
            try:
                faixas.append((k, faixa_viga(tuple(a), tuple(c), b, getattr(v, "alinhamento", "Eixo"),
                                             float(getattr(v, "excentricidade", 0.0) or 0.0))))
            except ValueError:
                continue
    return eixos_com_ligacoes(eixos, pilares, faixas)


def _perdeu_apoio(contorno_antes, contorno, faixas_antes, faixas) -> bool:
    apoio_antes = comprimento_apoiado(contorno_antes, faixas_antes)
    return apoio_antes > TOL_PERDA and apoio_antes - comprimento_apoiado(contorno, faixas) > TOL_PERDA


def _abre_pelos_lados(contorno, perto_do_que_mudou, eixos_antes, eixos, faixas_antes, faixas) -> bool:
    """IU.F152 (20/12/2026, comandos ≤ 50 ms): as duas últimas condições de abrir do `ajustar_lajes` para um contorno
    que o comando não mexeu, iguais a
        (not contorno_coberto(c, eixos) and contorno_coberto(c, eixos_antes)) or _perdeu_apoio(c, c, faixas_antes, faixas)
    mas lado a lado. O argumento do M8 (`_perto_do_que_mudou`) vale para cada lado: um lado cuja caixa fica longe de
    todos os trechos mexidos tem a mesma cobertura e a mesma parcela de apoio antes e depois (os mesmos trechos que
    pesam, na mesma ordem). Então a cobertura de antes só se refaz nos lados perto e o apoio de depois só nos lados
    perto e paralelos a um trecho mexido (o perpendicular não apoia o lado, antes ou depois); a soma das parcelas é feita na mesma ordem, com os mesmos números. Apagar a V423 no LAZER da OBRA-7 contava cobertura e apoio
    de ~8 lajes vizinhas inteiras duas vezes, ~2,8 ms na nuvem (~8 no notebook)."""
    if len(contorno) < 3:
        return False
    lados = list(zip(contorno, list(contorno[1:]) + [contorno[0]]))
    perto = [perto_do_que_mudou((a, b)) for a, b in lados]
    # pelos eixos: não coberto depois e coberto antes; um lado longe não coberto não estava coberto antes
    ed = eixos.perto(contorno) if isinstance(eixos, _EixosComCaixas) else _eixos_perto(contorno, eixos)
    ea = None
    coberto_depois = coberto_antes = True
    for (a, b), p in zip(lados, perto):
        if p:
            continue
        if not _lado_coberto(a, b, ed):
            coberto_antes = False
            break
    if coberto_antes:
        for (a, b), p in zip(lados, perto):
            if not p:
                continue
            if ea is None:
                ea = (eixos_antes.perto(contorno) if isinstance(eixos_antes, _EixosComCaixas)
                      else _eixos_perto(contorno, eixos_antes))
            if not _lado_coberto(a, b, ea):
                coberto_antes = False
                break
            if coberto_depois and not _lado_coberto(a, b, ed):
                coberto_depois = False
        if coberto_antes and not coberto_depois:
            return True
    # pelo apoio: as parcelas de antes em todos os lados; as de depois só nos lados perto
    triagem = _triagem_guardada(faixas_antes, FOLGA_APOIO)
    if triagem is not None:
        triagem = triagem.para_contorno(contorno)
    ap_antes = [_apoio_do_lado(a, b, faixas_antes, triagem, FOLGA_APOIO) for a, b in lados]
    apoio_antes = sum(ap_antes)
    if not apoio_antes > TOL_PERDA:
        return False
    paralelos = [p and perto_do_que_mudou((a, b), paralelo=True) for (a, b), p in zip(lados, perto)]
    if not any(paralelos):
        return False
    triagem = _triagem_guardada(faixas, FOLGA_APOIO)
    if triagem is not None:
        triagem = triagem.para_contorno(contorno)
    ap_depois = [_apoio_do_lado(a, b, faixas, triagem, FOLGA_APOIO) if p else x
                 for (a, b), p, x in zip(lados, paralelos, ap_antes)]
    return apoio_antes - sum(ap_depois) > TOL_PERDA


def ajustar_lajes(edificio, dif):
    """A diferença com as lajes abertas ou fechadas pelo comando (J.3c), na mesma ação (um Ctrl+Z desfaz tudo)."""
    from estructo.modelo.comandos import Diferenca, Entrada
    from estructo.planta import paineis
    from estructo.geometria.encontros import area_em_comum
    tocados = {e.pavimento_id for e in (*dif.criados, *dif.alterados, *dif.apagados)
               if e.tipo in ("Viga", "FechamentoBordo", "Laje")}
    if not tocados:
        return dif
    alterados = list(dif.alterados)
    indice = {e.id: k for k, e in enumerate(alterados)}
    criados_ids = {e.id for e in dif.criados}
    apagados_ids = {e.id for e in dif.apagados}
    mudou = False
    criados_novos: list = []
    for pav in edificio.pavimentos:
        if pav.id not in tocados:
            continue
        secoes = secoes_dos_pilares(edificio, pav.id)                          # FA.1: apoio na face
        eixos_antes = eixos_dos_paineis(pav.vigas, pav.bordos, secoes)
        faixas_antes = _faixas_laterais(pav.vigas, pav.bordos)
        vigas, bordos, lajes = _estado_depois(edificio, dif, pav)
        eixos = eixos_dos_paineis(vigas, bordos, secoes)
        faixas = _faixas_laterais(vigas, bordos)
        originais = {lj.id: lj for lj in pav.lajes}
        novas: dict[str, object] = {}
        perto_do_que_mudou = _perto_do_que_mudou(pav, vigas, bordos, dif)
        caixas_antes, caixas = _EixosComCaixas(eixos_antes), _EixosComCaixas(eixos)       # IU.F152
        for lj in lajes:
            if lj.id in criados_ids or lj.id in apagados_ids or lj.sem_contorno:
                continue
            antes = originais.get(lj.id)
            if antes is None or lj.rampa:              # D-2918: a rampa é dona do contorno dela
                continue
            if [tuple(p) for p in antes.contorno] != [tuple(p) for p in lj.contorno]:
                continue                               # o próprio comando mudou a laje (mover a laje): fica como ficou
            if not set(antes.vigas_contorno) & apagados_ids and not perto_do_que_mudou(lj.contorno):
                continue                               # M8: nenhuma viga ou bordo mexido encosta nela: nada muda
            # IU.F146 (20/12/2026): as mesmas três condições, da mais barata para a mais cara e só até a primeira
            # verdadeira (contas puras); a laje que continua coberta depois não precisa da cobertura de antes
            # IU.F152 (20/12/2026): lado a lado, os lados longe do que mudou contados uma vez só (`_abre_pelos_lados`)
            if not (bool(set(antes.vigas_contorno) & apagados_ids)                        # perdeu a viga
                    or _abre_pelos_lados(lj.contorno, perto_do_que_mudou, caixas_antes, caixas, faixas_antes, faixas)):
                continue                               # laje desenhada à mão sem vigas em volta: fora da regra
            # IU.F146: cópia rasa; o que muda é trocado abaixo e o resto fica com os mesmos valores. A laje de depois
            # só entra no modelo pelo `aplicar`, que copia fundo cada campo (`_copiar_campos`), e a de agora sai do
            # modelo com valores novos nos campos: nenhum objeto do modelo fica dividido com a diferença
            aberta = copy.copy(lj)
            aberta.ponto_titulo = posicao_do_titulo(lj)
            aberta.contorno, aberta.vigas_contorno, aberta.deslocamento_titulo = [], [], None
            novas[lj.id] = aberta
        # fechar: as lajes sem contorno (as de antes e as que este comando abriu, revisor M1: mover a viga só muda o
        # painel) voltam com o painel que contém o título, se nele não há outro título nem outra laje
        fechadas_ok = [novas.get(lj.id, lj) for lj in lajes]
        com_contorno = [(lj.contorno, _caixa(lj.contorno)) for lj in fechadas_ok if len(lj.contorno) >= 3]
        abertas = [lj for lj in fechadas_ok if lj.sem_contorno]
        ids_vigas = [(x.id, x.pontos, _caixa(x.pontos)) for x in (*vigas, *bordos)]
        folga = 2.0 * pg.TOL
        for painel in paineis(eixos) if abertas else ():
            cp = _caixa(painel)                       # MT.2i: a caixa uma vez por painel; o título fora dela está fora do painel
            onde = [(lj, pg.ponto_no_poligono(lj.ponto_titulo, painel)) for lj in abertas
                    if not (lj.ponto_titulo[0] < cp[0] - folga or lj.ponto_titulo[0] > cp[2] + folga
                            or lj.ponto_titulo[1] < cp[1] - folga or lj.ponto_titulo[1] > cp[3] + folga)]
            if [lugar for _lj, lugar in onde if lugar != pg.FORA] != [pg.DENTRO]:        # um título só, dentro
                continue
            if any(_caixas_se_cruzam(cp, cc) and area_em_comum(painel, c) > 1e-6 for c, cc in com_contorno):
                continue
            lj = next(x for x, lugar in onde if lugar == pg.DENTRO)
            if lj.id in novas and lj.id in originais:     # aberta e refechada no mesmo comando: título no lugar de antes
                d0 = originais[lj.id].deslocamento_titulo
                lj = dataclasses.replace(lj, deslocamento_titulo=None if d0 is None else (
                    lj.ponto_titulo[0] - pg.centroide(painel)[0], lj.ponto_titulo[1] - pg.centroide(painel)[1]))
            fechada = copy.copy(lj)                     # IU.F146: rasa, como a `aberta`
            fechada.contorno = [tuple(p) for p in painel]
            fechada.ponto_titulo = None
            if lj.id not in novas:
                fechada.deslocamento_titulo = None
            fechada.vigas_contorno = _vigas_no_painel(ids_vigas, painel)
            fechada.furos = [f for f in fechada.furos if pg.contido_estritamente(f, fechada.contorno)]
            novas[lj.id] = fechada
        # D-510 (pedido de 22/11/2026 19h57 Cuiabá): viga ou bordo novo (ou movido) que cruza uma laje a divide; cada
        # parte vira laje, a do título fica com o nome e o id, as outras são lajes novas com as mesmas propriedades
        partes = _dividir_lajes_cruzadas(pav, [novas.get(lj.id, lj) for lj in lajes], eixos_antes, eixos, ids_vigas,
                                         criados_ids | apagados_ids, edificio)
        for lj, depois, criadas, aberturas in partes:
            novas[lj.id] = depois
            for k, nova in enumerate(criadas):
                criados_novos.append(Entrada(nova.id, "Laje", pav.id, len(pav.lajes) + len(criados_novos), nova))
            for ab_antes, ab_depois in aberturas:
                alterados.append(Entrada(ab_antes.id, "Abertura", pav.id, antes=copy.deepcopy(ab_antes),
                                         depois=ab_depois))
            mudou = True
        for ident, depois in novas.items():
            mudou = True
            if ident in indice:                        # a laje já estava na diferença (apagar tira a viga da lista)
                e = alterados[indice[ident]]
                alterados[indice[ident]] = dataclasses.replace(e, depois=depois)
            else:
                # IU.F152 (20/12/2026): o «antes» por cópia rasa, pela regra do `_estado_sem_copia` (IU.F149) e da
                # `aberta` acima: `aplicar` troca os valores dos campos da laje do modelo por cópias novas (setattr) e
                # nunca muda um valor por dentro, então os de agora ficam só com o «antes», como estão. A nervurada e as
                # cargas lineares da laje que abre ao lado da viga apagada eram ~0,5 ms de deepcopy (L407 do LAZER)
                alterados.append(Entrada(ident, "Laje", pav.id, antes=copy.copy(originais[ident]), depois=depois))
    if not mudou:
        return dif
    return Diferenca(dif.descricao, dif.edificio_id, criados=tuple(dif.criados) + tuple(criados_novos),
                     alterados=tuple(alterados), apagados=dif.apagados)


def dividir_pelas_vigas(edificio, pav, vigas_novas) -> int:
    """Divide, no próprio pavimento (sem desfazer; para gerar modelos), as lajes cruzadas pelas `vigas_novas` (ids) como
    se elas tivessem acabado de ser lançadas (D-510). Devolve quantas lajes novas surgiram."""
    novas = set(vigas_novas)
    secoes = secoes_dos_pilares(edificio, pav.id)                              # FA.1: apoio na face
    eixos = eixos_dos_paineis(pav.vigas, pav.bordos, secoes)
    eixos_antes = eixos_dos_paineis([v for v in pav.vigas if v.id not in novas], pav.bordos, secoes)
    ids_vigas = [(x.id, x.pontos, _caixa(x.pontos)) for x in (*pav.vigas, *pav.bordos)]
    total = 0
    for lj, depois, criadas, aberturas in _dividir_lajes_cruzadas(pav, list(pav.lajes), eixos_antes, eixos, ids_vigas,
                                                                   set(), edificio):
        pav.lajes[next(k for k, x in enumerate(pav.lajes) if x.id == lj.id)] = depois
        pav.lajes.extend(criadas)
        for ab, ab_depois in aberturas:
            pav.aberturas[next(k for k, x in enumerate(pav.aberturas) if x.id == ab.id)] = ab_depois
        total += len(criadas)
    return total


def _dividir_lajes_cruzadas(pav, lajes, eixos_antes, eixos, ids_vigas, ignorar, edificio):
    """D-510: as lajes que o comando dividiu. Uma laje se divide quando o arranjo dos eixos depois do comando tem mais
    painéis dentro dela do que antes e esses painéis cobrem a laje inteira (a laje lançada sobre uma viga que já a
    cruzava antes, como a laje única da cobertura do edifício-modelo, fica como está). Devolve, por laje dividida,
    (laje, laje com a parte do título, [lajes novas], [(abertura antes, abertura depois)])."""
    from estructo.geometria.encontros import area_em_comum
    from estructo.modelo.elementos import _novo_id
    from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
    from estructo.planta import paineis
    if [list(map(tuple, e)) for e in eixos_antes] == [list(map(tuple, e)) for e in eixos]:
        return []
    candidatas = [lj for lj in lajes if lj.id not in ignorar and not lj.sem_contorno and len(lj.contorno) >= 3
                  and not lj.rampa]                    # D-2918
    if not candidatas:
        return []
    candidatas = _perto_dos_eixos_mudados(candidatas, eixos_antes, eixos)
    if not candidatas:
        return []
    def com_caixa(lista):
        return [(p, _caixa(p)) for p in lista if len(p)]
    depois_paineis, antes_paineis = com_caixa(paineis(eixos)), com_caixa(paineis(eixos_antes))
    usados = [lj.nome for lj in pav.lajes] + [lj.nome for lj in lajes]      # títulos de laje são da planta
    padrao = padrao_do_tipo([], "Laje")
    saida = []
    for lj in candidatas:
        area = abs(pg.area(lj.contorno))
        if area <= 1e-6:
            continue
        caixa = _caixa(lj.contorno)

        def dentro(lista):
            # IU.F107: painel com área em comum com a laje tem a caixa cruzando a dela (os outros dão zero)
            return [p for p, cp in lista if _caixas_se_cruzam(cp, caixa) and abs(pg.area(p)) > 1e-6
                    and area_em_comum(p, lj.contorno) >= abs(pg.area(p)) * (1 - 1e-6)]
        agora, antes = dentro(depois_paineis), dentro(antes_paineis)
        if len(agora) < 2 or len(agora) <= len(antes):
            continue
        if abs(sum(abs(pg.area(p)) for p in agora) - area) > 1e-4 * max(area, 1.0):
            continue                                   # os painéis não cobrem a laje: contorno à mão, fora da regra
        aneis = list(lj.furos) + [ab.contorno for ab in pav.aberturas if ab.laje_id == lj.id and len(ab.contorno) >= 3]
        if any(not any(pg.contido_estritamente(f, p) for p in agora) for f in aneis):
            continue                                   # a viga corta um furo ou abertura: fica inteira (D-510 item 4)
        titulo = posicao_do_titulo(lj)
        k_titulo = next((k for k, p in enumerate(agora) if pg.ponto_no_poligono(titulo, p) != pg.FORA),
                        max(range(len(agora)), key=lambda k: abs(pg.area(agora[k]))))
        pecas = []
        for k, painel in enumerate(agora):
            parte = copy.deepcopy(lj)
            parte.contorno = [tuple(p) for p in painel]
            parte.vigas_contorno = _vigas_no_painel(ids_vigas, painel)
            parte.furos = [f for f in lj.furos if pg.contido_estritamente(f, parte.contorno)]
            # SE.5: a estaca na linha da divisão fica só na primeira parte
            ja = {e.id for p in pecas for e in p.estacas}
            parte.estacas = [e for e in parte.estacas if e.id not in ja and pg.ponto_no_poligono((e.x, e.y), parte.contorno) != pg.FORA]
            if k == k_titulo:                          # o título fica onde estava
                c = pg.centroide(parte.contorno)
                parte.deslocamento_titulo = None if lj.deslocamento_titulo is None else (titulo[0] - c[0],
                                                                                         titulo[1] - c[1])
            else:
                parte.id = _novo_id()
                parte.nome = proximo_titulo(padrao, usados)
                usados.append(parte.nome)
                parte.deslocamento_titulo = None
                parte.ponto_titulo = None
            pecas.append(parte)
        principal = pecas[k_titulo]
        novas = [p for k, p in enumerate(pecas) if k != k_titulo]
        aberturas = []
        for ab in pav.aberturas:
            if ab.laje_id != lj.id or len(ab.contorno) < 3:
                continue
            alvo = next((p for p in novas if pg.contido_estritamente(ab.contorno, p.contorno)), None)
            if alvo is not None:
                aberturas.append((ab, dataclasses.replace(ab, laje_id=alvo.id)))
        saida.append((lj, principal, novas, aberturas))
    return saida


MARGEM_EIXOS_MUDADOS = 0.05    # m: IU.F146, folga da caixa da laje (500 × o TOL_NO do arranjo dos painéis)


def _perto_dos_eixos_mudados(lajes, eixos_antes, eixos) -> list:
    """IU.F146 (20/12/2026, comandos ≤ 50 ms): só as lajes cuja caixa (com `MARGEM_EIXOS_MUDADOS`) toca um trecho de eixo
    que o comando pôs ou tirou (diferença simétrica dos trechos de antes e de depois). Um painel conta para a laje só se
    fica dentro dela (`dentro`), e o arranjo dos eixos dentro da caixa de uma laje que nenhum trecho mudado toca é o
    mesmo antes e depois (os nós e cruzamentos ali vêm só dos trechos que passam ali, na mesma ordem; balanços e faces
    são locais, de Berg et al., cap. 2): os painéis dentro dela são os mesmos e ela não se divide. Mover uma viga no
    LAZER da OBRA-7 comparava as ~40 lajes com os painéis de antes e de depois a cada comando."""
    def trechos(lista):
        saida = set()
        for eixo in lista:
            pts = [(float(q[0]), float(q[1])) for q in eixo]
            for a, b in zip(pts, pts[1:]):
                saida.add((a, b) if a <= b else (b, a))
        return saida
    mudados = trechos(eixos_antes) ^ trechos(eixos)
    if not mudados:
        return list(lajes)
    caixas = [(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])) for a, b in mudados]
    m = MARGEM_EIXOS_MUDADOS
    saida = []
    for lj in lajes:
        xs = [q[0] for q in lj.contorno]
        ys = [q[1] for q in lj.contorno]
        x0, y0, x1, y1 = min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m
        if any(c[0] <= x1 and c[2] >= x0 and c[1] <= y1 and c[3] >= y0 for c in caixas):
            saida.append(lj)
    return saida


def _caixa(pontos) -> tuple[float, float, float, float]:
    xs, ys = [q[0] for q in pontos], [q[1] for q in pontos]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else (math.inf, math.inf, -math.inf, -math.inf)


def _caixas_se_cruzam(a, b) -> bool:
    """MT.2h: com área em comum. Contornos em caixas que só se encostam têm `area_em_comum` zero, também com as coordenadas arredondadas."""
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


MARGEM_NO_PAINEL = 1e-3     # m: mil vezes o TOL do `_no_painel`


def _vigas_no_painel(ids_vigas, painel) -> list:
    """Os ids das vigas e dos bordos que passam num lado do painel. MT.2h: `ids_vigas` leva a caixa de cada um; o que passa no lado, a até TOL
    dele, tem a caixa encostando na do painel. O lado sem comprimento conta com qualquer viga: aí ninguém sai pela caixa."""
    m, (x0, y0, x1, y1) = MARGEM_NO_PAINEL, _caixa(painel)
    todos = any(math.dist(a, b) <= TOL for a, b in zip(painel, list(painel[1:]) + [painel[0]]))
    return [i for i, pts, c in ids_vigas if (todos or (c[0] <= x1 + m and c[2] >= x0 - m and c[1] <= y1 + m and c[3] >= y0 - m))
            and _no_painel(pts, painel)]


def _no_painel(pontos, painel) -> bool:
    lados = list(zip(painel, list(painel[1:]) + [painel[0]]))
    return any(_lado_coberto(a, b, [list(pontos)]) or _parcial(a, b, c, d)
               for a, b in lados for c, d in zip(pontos, pontos[1:]))


def _parcial(a, b, c, d, tol: float = TOL) -> bool:
    from estructo.planta import _sobrepoe
    return _sobrepoe(a, b, c, d, tol)
