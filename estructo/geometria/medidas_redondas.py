"""MET.29o: a chapa de nó em medidas redondas. Os cantos vão para uma malha de `passo` em `passo`, sempre para fora: a chapa nova contém a exata. Sem Qt."""
from __future__ import annotations

import math
import zlib

import numpy as np

TOL = 1e-6
FOLGA = 0.01                                                # mm: o canto que já está na medida não anda um passo por causa de conta de computador
DA_FORMA = ("medidas", "pe", "borda", "folga", "cobre", "recuos", "quantidade", "quantidades", "passo", "gabaritos", "n_banzo", "gabarito_banzo", "eixo", "perna")
ALCANCES = (3, 8, 20)                                        # passos, até onde cada canto pode andar em cada direção; o seguinte só quando o anterior não basta


def arredondar(v: float, passo: float) -> float:
    """O múltiplo mais próximo; no meio do caminho, o mais perto de zero, para a chapa espelhada dar a mesma medida."""
    return math.copysign(passo * math.ceil(abs(v) / passo - 0.5 - FOLGA), v) + 0.0 if passo else v


def _dentro(a, b, p) -> np.ndarray:
    """O ponto `p` está à esquerda de a→b, ou em cima? Com a = b, não."""
    d = b - a
    n = np.linalg.norm(d, axis=-1)
    return (n > TOL) & (d[..., 0] * (p[1] - a[..., 1]) - d[..., 1] * (p[0] - a[..., 0]) >= -FOLGA * n)


def _sem_lados_curtos(q: list[np.ndarray], passo: float) -> list[np.ndarray]:
    """Tira o lado que quase some quando os vizinhos dele se prolongam até o encontro, a menos de um passo dele. Os dois primeiros cantos, da borda presa,
    os lados que saem deles e os paralelos ou perpendiculares a ela ficam."""
    while len(q) > 4:
        opcoes = []
        for i in range(2, len(q) - 1):                      # o lado de q[i] a q[i+1]
            a, b, c, d = q[i - 1], q[i], q[i + 1], q[(i + 2) % len(q)]
            m = np.array([b - a, d - c]).T
            no_esquadro = min(abs(c - b)) < 1e-3 and np.linalg.norm(c - b) > 3 * passo
            if no_esquadro or abs(np.linalg.det(m)) < TOL:
                continue
            s, t = np.linalg.solve(m, d - a)
            if s < 1 or t < 1:                              # os vizinhos se afastam
                continue
            novo, lado = a + s * (b - a), (c - b) / np.linalg.norm(c - b)
            longe = abs(lado[0] * (novo - b)[1] - lado[1] * (novo - b)[0])
            if longe <= passo + TOL:
                opcoes.append((longe, i, novo))
        if not opcoes:
            break
        _, i, novo = min(opcoes, key=lambda o: o[:2])
        q = [*q[:i], novo, *q[i + 2:]]
    return q


def pela_bissetriz(contorno, passo: float) -> list[tuple[float, float]]:
    """A chapa em que o banzo acaba (MET.29w), mm, com o eixo x na bissetriz das duas metades: `contorno` com a borda de trás, que é a de menor x, à mesma medida para os
    dois lados do nó, em múltiplos de `passo`. A borda cresce até a chapa fechar em medidas redondas: as costas de um banzo que quase não quebra são quase uma reta.
    A do nó simétrico sai simétrica."""
    from shapely.geometry import MultiPoint, Polygon
    pontos = [tuple(map(float, q)) for q in contorno]
    x0 = min(x for x, _y in pontos)
    meia, longe = max(abs(y) for x, y in pontos if x < x0 + 1e-3), max(abs(y) for _x, y in pontos)
    meia = passo * math.ceil(meia / passo - FOLGA)
    while True:
        exata = MultiPoint([*pontos, (x0, -meia), (x0, meia)]).convex_hull
        try:
            cantos = em_multiplos(exata.exterior.coords[:-1], passo, ALCANCES[:1] if meia < longe else ALCANCES)        # crescer a borda custa menos que procurar longe
            break
        except ValueError:
            if meia >= longe:
                raise
            meia += passo
    if exata.hausdorff_distance(Polygon([(x, -y) for x, y in exata.exterior.coords])) < 1.0:                # os ângulos do modelo vêm com duas casas
        inteira = MultiPoint([(x, k * y) for x, y in cantos for k in (1, -1)]).convex_hull
        cantos = [tuple(q) for q in inteira.exterior.coords[:-1]]
    return cantos


def em_multiplos(contorno, passo: float, alcances=ALCANCES) -> list[tuple[float, float]]:
    """O contorno convexo (x, y), mm, com os cantos em múltiplos de `passo` a partir das pontas da borda presa, que é a de menor x e não muda. Entre as chapas
    que contêm a exata, a de menor área; a chapa vista pelas costas dá a mesma. Anti-horário, começando na borda presa, de cima para baixo."""
    from shapely.geometry import Polygon
    for n in alcances:
        a, b = _de_um_lado(contorno, passo, n), [(x, -y) for x, y in reversed(_de_um_lado([(x, -y) for x, y in contorno], passo, n))]
        if a and b:
            break
    else:
        raise ValueError("a chapa não fecha em medidas redondas com este passo: use um menor")
    k = max(range(len(b)), key=lambda n: (-round(b[n][0], 3), b[n][1]))
    return a if Polygon(a).area <= Polygon(b).area + TOL else b[k:] + b[:k]


def _de_um_lado(contorno, passo: float, alcance: int) -> list[tuple[float, float]]:
    """A chapa com a conta feita de baixo para cima; vazia quando nenhuma cabe no alcance."""
    from shapely.geometry import MultiPoint, Polygon
    exata = MultiPoint([tuple(map(float, q)) for q in contorno]).convex_hull
    q = [np.array(c) for c in exata.exterior.coords[:-1]]
    if not exata.exterior.is_ccw:
        q.reverse()
    x0 = min(c[0] for c in q)
    presos = [c for c in q if c[0] < x0 + 1e-3]
    if not passo or len(presos) < 2:
        return [tuple(c) for c in q]
    alto, baixo = max(presos, key=lambda c: c[1]), min(presos, key=lambda c: c[1])
    k = next(i for i, c in enumerate(q) if c is alto)
    q = [c for c in q[k:] + q[:k] if c is alto or c is baixo or c[0] >= x0 + 1e-3]
    q = _sem_lados_curtos(q, passo)
    malha = []
    for c in q[2:]:
        y0 = alto[1] if c[1] > (alto[1] + baixo[1]) / 2 else baixo[1]
        i, j = math.floor((c[0] - x0) / passo + FOLGA), math.floor((c[1] - y0) / passo + FOLGA)
        malha.append(np.array([(x0 + passo * a, y0 + passo * b) for a in range(max(1, i - 1), i + alcance + 1) for b in range(j - alcance, j + alcance + 2)]))
    # de canto em canto, a menor área (soma dos produtos vetoriais): o lado que sai de cada um tem de deixar os dois cantos exatos dele para dentro
    lados = [np.array([baixo]), *malha, np.array([alto])]
    exatos = [baixo, *q[2:], alto]
    o = np.array([x0, (alto[1] + baixo[1]) / 2])
    virar = lambda c: np.array([c[0], 2 * o[1] - c[1]])  # noqa: E731
    simetrica = len(q) % 2 == 0 and all(np.abs(virar(a) - b).max() < 0.05 for a, b in zip(exatos, exatos[::-1]))
    if simetrica:                                           # basta metade: a chapa de um nó simétrico também sai simétrica
        lados = lados[:len(lados) // 2]
    custo, veio = np.zeros(1), []
    for n in range(len(lados) - 1):
        a, b = lados[n][:, None, :], lados[n + 1][None, :, :]
        pode = _dentro(a, b, exatos[n]) & _dentro(a, b, exatos[n + 1])
        area = (a[..., 0] - o[0]) * (b[..., 1] - o[1]) - (a[..., 1] - o[1]) * (b[..., 0] - o[0])
        total = np.where(pode, custo[:, None] + area, np.inf)
        veio.append(np.argmin(total, axis=0))
        custo = total.min(axis=0)
    if simetrica:
        c = lados[-1] - o
        custo = np.where(c[:, 0] >= exatos[len(lados) - 1][0] - x0 - FOLGA, custo - 2 * c[:, 0] * c[:, 1], np.inf)
    i, cantos = int(np.argmin(custo)), []
    if not np.isfinite(custo[i]):
        return []
    if simetrica:
        cantos = [lados[-1][i], virar(lados[-1][i])]
    for n in range(len(veio) - 1, 0, -1):
        i = int(veio[n][i])
        cantos += [lados[n][i], virar(lados[n][i])] if simetrica else [lados[n][i]]
    nova = MultiPoint([tuple(alto), tuple(baixo), *(tuple(c) for c in cantos)]).convex_hull
    if not isinstance(nova, Polygon) or not nova.buffer(5 * FOLGA).contains(exata):           # só com passo grande para a chapa
        return []
    r = [np.array(c) for c in nova.exterior.coords[:-1]]
    if not nova.exterior.is_ccw:
        r.reverse()
    k = min(range(len(r)), key=lambda n: float(np.linalg.norm(r[n] - alto)))
    return [tuple(map(float, c)) for c in r[k:] + r[:k]]


def marca(v: dict) -> str:
    """O que a chapa calculada supôs nos parâmetros da macro: mudou um deles, os cantos guardados não valem mais."""
    texto = "|".join(f"{float(v[k]):g}" if isinstance(v[k], (int, float)) else str(v[k] or "").replace(" ", "") for k in DA_FORMA)
    return f"{zlib.crc32(texto.encode()):08x}"


def ler_cantos(texto: str) -> tuple[str, list[tuple[float, float]]]:
    """«marca: x; y; x; y…», mm, do nó: para fora do apoio e ao longo dele. Vazio: nenhum. Sem marca, valem sempre que servirem."""
    da_marca, _, numeros = texto.rpartition(":")
    v = [float(q.replace(",", ".")) for q in numeros.split(";") if q.strip()]
    if len(v) % 2 or 0 < len(v) < 6:
        raise ValueError("dê x e y de cada canto, em pelo menos três cantos")
    return da_marca.strip(), list(zip(v[::2], v[1::2]))


def escrever_cantos(cantos, v: dict) -> str:
    return f"{marca(v)}: " + "; ".join(f"{round(c, 2) + 0.0:g}".replace(".", ",") for q in cantos for c in q)


def da_conta(cantos, barras, casco, passo: float, folga: float = 1.0):
    """A chapa calculada, na posição ou espelhada, quando ela serve neste nó: a borda soldada na face do apoio e do mesmo tamanho da do `casco` exato, e as `barras`
    cobertas a menos de `folga`. Senão, nada."""
    from shapely.geometry import MultiPoint, Polygon

    def presa(q) -> tuple[float, float, float]:
        x0 = q.bounds[0]
        y = [c[1] for c in q.exterior.coords if c[0] < x0 + 0.5]
        return x0, min(y), max(y)

    def encosta(q) -> bool:
        (a, b, c), (d, e, f) = presa(q), presa(casco)
        return abs(a - d) < 0.5 and abs((c - b) - (f - e)) < 0.5 and abs(b + c - e - f) / 2 <= passo + 0.5
    opcoes = [Polygon([(x, k * y) for x, y in cantos]) for k in (1, -1)] if cantos else []
    serve = [q for q in opcoes if q.is_valid and encosta(q) and q.buffer(folga).contains(MultiPoint(barras)) and q.hausdorff_distance(casco) < 6 * passo]
    return min(serve, key=lambda q: q.symmetric_difference(casco).area, default=None)
