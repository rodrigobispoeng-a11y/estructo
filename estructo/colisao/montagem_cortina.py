"""Montagem da cortina no 3D (D-783, hipótese): as barras da viga de coroamento e das longarinas se afastam, o mínimo, das
peças que as atravessam e que não se movem — os arranques e as gaiolas das estacas e o tubo de proteção dos tirantes.

É o ajuste que se faz na obra ao montar a armadura (a gaiola da estaca já está concretada quando a viga é armada; o
tubo do tirante é posto antes da concretagem da longarina), feito aqui para o 3D mostrar a montagem real sem
interpenetração (classe C1, PLANEJAMENTO 12.2). O desenho 2D não muda: o arranjo típico continua o do detalhador de
vigas. Regras (D-783, hipótese conservadora):

- estribo: desliza ao longo da viga (X); os estribos da mesma posição (lado a lado, 4 ramos) andam juntos;
- barra longitudinal interna de uma camada (não de canto): desliza na largura (Y), na própria camada;
- barra da face (pele, não de canto): desliza na altura (Z), na própria face; as de canto não se movem (ficam na dobra
  do estribo);
- deslocamento de no máximo DESLOCAMENTO_MAX, o menor que livra os obstáculos com FOLGA de cada lado (diâmetros
  envolventes das nervuras, também no par estribo × arranque, em que o C1 aceita o nominal); sem passar das vizinhas da mesma
  camada, face ou viga menos o espaçamento mínimo da NBR 6118:2023 18.3.2.2 (`ocorrencias.espacamento_minimo`) e sem
  sair do intervalo entre o primeiro e o último estribo da peça;
- sem posição livre dentro desses limites, a barra fica onde está (o C1 continua no 3D, para o engenheiro ver).
Sem Qt.
"""
from __future__ import annotations

from dataclasses import replace

from estructo.colisao import barra3d as b3
from estructo.colisao import ocorrencias as oc

DESLOCAMENTO_MAX = 0.05      # m, o maior ajuste de montagem de uma barra (D-783, hipótese)
PASSO = 0.001                # m, passo da procura da posição livre
FOLGA = 0.001                # m, de cada lado, além do toque, contra os obstáculos
JUNTOS = 0.03                # m, estribos da mesma posição (lado a lado em X) a menos disto andam juntos
TOL_CAMADA = 0.01            # m, mesma camada (Z) ou mesma face (Y)


def _caixa(b: b3.Barra3D) -> tuple:
    r = b.diametro(True) / 2000.0
    return (tuple(min(p[k] for p in b.pontos) - r for k in range(3))
            + tuple(max(p[k] for p in b.pontos) + r for k in range(3)))


def _cruzam(a: tuple, b: tuple, folga: float) -> bool:
    return all(a[k] - folga <= b[k + 3] and b[k] - folga <= a[k + 3] for k in range(3))


def _mover(b: b3.Barra3D, eixo: int, d: float) -> b3.Barra3D:
    if d == 0.0:
        return b
    return replace(b, pontos=tuple(tuple(p[k] + (d if k == eixo else 0.0) for k in range(3)) for p in b.pontos))


def _engordar(b: b3.Barra3D, i: int) -> b3.Barra3D:
    """O obstáculo com FOLGA a mais de cada lado no diâmetro envolvente, id próprio e sem o papel de longitudinal:
    o par estribo × obstáculo também se mede pelos envolventes (mais folga que o nominal do C1)."""
    return replace(b, id=f"obstaculo#{i}:{b.id}", papel="obstaculo", envolvente=b.diametro(True) + 2000.0 * FOLGA)


def _ao_longo_de_x(b: b3.Barra3D) -> tuple | None:
    """(y, z) da barra reta ao longo de X (dois pontos), ou None."""
    if b.fechada or len(b.pontos) != 2:
        return None
    p, q = b.pontos
    if abs(p[1] - q[1]) > 1e-9 or abs(p[2] - q[2]) > 1e-9 or abs(q[0] - p[0]) < 1e-9:
        return None
    return p[1], p[2]


def _centro_x(bs) -> float:
    pts = [p for b in bs for p in b.pontos]
    return sum(p[0] for p in pts) / len(pts)


def _grupos(barras) -> list[tuple[int, list[int], float]]:
    """(eixo, índices, espaçamento mínimo entre eixos) de cada grupo que se move junto; só os que podem se mover."""
    grupos = []
    # estribos: por posição ao longo de X
    est = sorted((i for i, b in enumerate(barras) if b.papel == "estribo"), key=lambda i: _centro_x([barras[i]]))
    atual: list[int] = []
    for i in est:
        if atual and _centro_x([barras[i]]) - _centro_x([barras[atual[-1]]]) > JUNTOS:
            grupos.append(atual)
            atual = []
        atual.append(i)
    if atual:
        grupos.append(atual)
    saida = [(0, g, oc.espacamento_minimo(max(barras[i].bitola for i in g), False)
              + max(barras[i].bitola for i in g) / 1000.0) for g in grupos]
    retas = {i: yz for i, b in enumerate(barras) if (yz := _ao_longo_de_x(b)) is not None}
    if retas:
        ys = [yz[0] for yz in retas.values()]
        zs = [yz[1] for yz in retas.values()]
        ymin, ymax, zmin, zmax = min(ys), max(ys), min(zs), max(zs)
        for i, (y, z) in retas.items():
            borda_y = y - ymin < TOL_CAMADA or ymax - y < TOL_CAMADA
            borda_z = z - zmin < TOL_CAMADA or zmax - z < TOL_CAMADA
            if borda_y and borda_z:
                continue                                  # canto: na dobra do estribo
            phi = barras[i].bitola
            if borda_y:                                   # face: sobe ou desce na face
                saida.append((2, [i], oc.espacamento_minimo(phi, True) + phi / 1000.0))
            else:                                         # dentro da camada: anda na largura
                saida.append((1, [i], oc.espacamento_minimo(phi, False) + phi / 1000.0))
    return saida


def _limites(barras, eixo: int, membros: list[int], minimo: float) -> tuple[float, float]:
    """Deslocamentos (menor, maior) permitidos pelas vizinhas do mesmo grupo e pelos estribos das pontas."""
    lo, hi = -DESLOCAMENTO_MAX, DESLOCAMENTO_MAX
    if eixo == 0:
        c = _centro_x([barras[i] for i in membros])
        outros = [_centro_x([b]) for k, b in enumerate(barras) if b.papel == "estribo" and k not in membros]
        if outros:
            lo = max(lo, min(outros + [c]) - c)            # não passa do primeiro nem do último estribo da peça
            hi = min(hi, max(outros + [c]) - c)
        for x in outros:
            if abs(x - c) <= JUNTOS:
                continue
            if x < c:
                lo = max(lo, x + minimo - c)
            else:
                hi = min(hi, x - minimo - c)
        return lo, hi
    y0, z0 = _ao_longo_de_x(barras[membros[0]])
    x0 = sorted(p[0] for p in barras[membros[0]].pontos)
    proprio, outro = (y0, z0) if eixo == 1 else (z0, y0)
    for k, b in enumerate(barras):
        yz = _ao_longo_de_x(b)
        if k in membros or yz is None:
            continue
        xs = sorted(p[0] for p in b.pontos)
        if xs[1] < x0[0] or x0[1] < xs[0]:
            continue                                      # não estão lado a lado
        v, w = (yz[0], yz[1]) if eixo == 1 else (yz[1], yz[0])
        if abs(w - outro) > TOL_CAMADA:
            continue                                      # outra camada (ou outra face)
        if v < proprio:
            lo = max(lo, v + minimo - proprio)
        else:
            hi = min(hi, v - minimo - proprio)
    return lo, hi


def _choca(membros: list[b3.Barra3D], obstaculos: list[b3.Barra3D]) -> bool:
    caixas = [_caixa(b) for b in membros]
    perto = [o for o in obstaculos if any(_cruzam(c, _caixa(o), 0.0) for c in caixas)]
    if not perto:
        return False
    ids = {b.id for b in membros}
    return any(len(ids & set(o.ids)) == 1 for o in oc.interpenetracoes(list(membros) + perto))


def montar(barras: list[b3.Barra3D], obstaculos: list[b3.Barra3D]) -> tuple[list[b3.Barra3D], list[str]]:
    """As barras de uma peça (viga de coroamento ou longarina) ajustadas aos obstáculos (D-783). Devolve (barras,
    ajustes), com uma linha por grupo movido («VC:N3:estribo:20 +6 mm em X») ou que não achou lugar."""
    obst = [_engordar(o, i) for i, o in enumerate(obstaculos)]
    caixa_obst = [_caixa(o) for o in obst]
    barras = list(barras)
    ajustes = []
    for eixo, membros, minimo in _grupos(barras):
        atuais = [barras[i] for i in membros]
        caixas = [_caixa(b) for b in atuais]
        alcance = DESLOCAMENTO_MAX + 0.01
        perto = [o for o, c in zip(obst, caixa_obst) if any(_cruzam(c, cb, alcance) for cb in caixas)]
        if not perto or not _choca(atuais, perto):
            continue
        lo, hi = _limites(barras, eixo, membros, minimo)
        achou = None
        n = int(round(DESLOCAMENTO_MAX / PASSO))
        for k in range(1, n + 1):
            for d in (k * PASSO, -k * PASSO):
                if not lo - 1e-12 <= d <= hi + 1e-12:
                    continue
                if not _choca([_mover(b, eixo, d) for b in atuais], perto):
                    achou = d
                    break
            if achou is not None:
                break
        nome = atuais[0].id
        if achou is None:
            ajustes.append(f"{nome}: sem posição livre até {DESLOCAMENTO_MAX * 1000:.0f} mm; fica no lugar")
            continue
        for i in membros:
            barras[i] = _mover(barras[i], eixo, achou)
        ajustes.append(f"{nome}{' (+' + str(len(membros) - 1) + ')' if len(membros) > 1 else ''}: "
                       f"{achou * 1000:+.0f} mm em {'XYZ'[eixo]}")
    return barras, ajustes
