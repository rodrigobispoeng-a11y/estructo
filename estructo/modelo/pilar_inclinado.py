"""Pilar inclinado (pedido do Eng. Rodrigo, 27/11/2026; hipóteses em docs/duvidas/D-576.md).

O eixo do pilar é a reta entre o ponto de inserção da base, (x; y) no nível da planta em que ele nasce, e o do topo,
(x + topo_dx; y + topo_dy) no nível da planta em que ele morre, a planta «final» do lançamento (D-590: o último lance
chega ao nível da planta em que o pilar morre e fica guardado nela). Num nível z
entre os dois, o ponto de inserção anda na proporção da altura:

    d(z) = (z − z_base) / H · (topo_dx; topo_dy),   H = z_topo − z_base

A seção dada (b × h, círculo de diâmetro b) é a transversal, perpendicular ao eixo (é a que se arma, com os estribos
perpendiculares ao eixo; D-576, hipótese). O corte horizontal (a seção vista na planta) é a transversal esticada
na direção horizontal da inclinação pelo fator 1/cos α = L/H, com L = √(H² + d²), em volta do ponto de inserção.
Geometria analítica elementar; sem dispositivo da NBR 6118 envolvido nesta parte."""
from __future__ import annotations

import math

TOL = 1e-9


def eh_inclinado(pilar) -> bool:
    return bool(getattr(pilar, "inclinado", False)) and math.hypot(getattr(pilar, "topo_dx", 0.0),
                                                                   getattr(pilar, "topo_dy", 0.0)) > TOL


def niveis(edificio, pilar) -> tuple[float, float] | None:
    """(z_base, z_topo) do eixo: a base do primeiro lance (o nível em que nasce) e o topo do último (o nível em que
    morre, na última ocorrência; D-590)."""
    from estructo.modelo.elementos import trechos_do_pilar
    trechos = trechos_do_pilar(edificio, pilar)
    if not trechos:
        return None
    return float(trechos[0].z0), float(trechos[-1].z1)


def vertices_do_eixo(edificio, pilar) -> list[tuple[float, float, float]]:
    """D-1843: (z; dx; dy) dos vértices do eixo quebrado por lance (`Pilar.eixo_por_lance`): a base (z da base do
    primeiro trecho, (0; 0)) e o topo de cada trecho com o `dx_topo`/`dy_topo` do lance dele (na planta repetida, o
    mesmo lance em cada repetição, andando pela reta dele). Lista vazia fora desse caso."""
    if not getattr(pilar, "eixo_por_lance", False):
        return []
    from estructo.modelo.elementos import trechos_do_pilar
    trechos = trechos_do_pilar(edificio, pilar)
    lances = {lc.pavimento_id: lc for lc in pilar.lances}
    if not trechos or any(t.topo.pavimento_id not in lances for t in trechos):
        return []
    vertices = [(float(trechos[0].z0), 0.0, 0.0)]
    for t in trechos:
        lc = lances[t.topo.pavimento_id]
        vertices.append((float(t.z1), float(lc.dx_topo), float(lc.dy_topo)))
    return vertices


def deslocamento_em(edificio, pilar, z: float) -> tuple[float, float]:
    """d(z) do ponto de inserção (m) no nível z; (0, 0) no pilar vertical. Fora do intervalo, a reta prolongada (o pé
    que desce na fundação). D-1843: no eixo quebrado por lance, a poligonal dos `vertices_do_eixo` (fora, o primeiro
    ou o último segmento prolongado)."""
    if not eh_inclinado(pilar):
        return 0.0, 0.0
    vertices = vertices_do_eixo(edificio, pilar)
    if len(vertices) >= 2:
        z = float(z)
        k = 0
        while k < len(vertices) - 2 and z > vertices[k + 1][0] + TOL:
            k += 1
        (za, xa, ya), (zb, xb, yb) = vertices[k], vertices[k + 1]
        if zb - za <= TOL:
            return xb, yb
        f = (z - za) / (zb - za)
        return xa + f * (xb - xa), ya + f * (yb - ya)
    nv = niveis(edificio, pilar)
    if nv is None or nv[1] - nv[0] <= TOL:
        return 0.0, 0.0
    f = (float(z) - nv[0]) / (nv[1] - nv[0])
    return f * pilar.topo_dx, f * pilar.topo_dy


def geometria(edificio, pilar) -> dict:
    """H (m, altura entre os níveis), d (m, deslocamento horizontal total), L (m, comprimento real do eixo), α (rad,
    inclinação com a vertical) e (ux; uy), a direção horizontal da inclinação."""
    nv = niveis(edificio, pilar)
    alt = (nv[1] - nv[0]) if nv else 0.0
    d = math.hypot(getattr(pilar, "topo_dx", 0.0), getattr(pilar, "topo_dy", 0.0)) if eh_inclinado(pilar) else 0.0
    comp = math.hypot(alt, d)
    u = (pilar.topo_dx / d, pilar.topo_dy / d) if d > TOL else (1.0, 0.0)
    return {"H": alt, "d": d, "L": comp, "alfa": math.atan2(d, alt) if alt > TOL else 0.0, "u": u}


def sentido_no_detalhe(pilar) -> int:
    """+1 se o topo vai para a direita na elevação do detalhe, −1 se para a esquerda (Eng. Rodrigo, 27/11/2026
    23h50): olhando a planta no sentido de leitura do projeto, o mesmo das vigas (`planta.ponta_do_titulo`): na
    horizontal e na oblíqua, lê-se da esquerda para a direita; na vertical, de baixo para cima. O topo que fica
    adiante no sentido de leitura é desenhado para a direita."""
    dx, dy = float(getattr(pilar, "topo_dx", 0.0)), float(getattr(pilar, "topo_dy", 0.0))
    if abs(dx) > TOL:
        return 1 if dx > 0 else -1
    return -1 if dy < -TOL else 1


def fator(edificio, pilar) -> float:
    """L / H = 1 / cos α (1 no pilar vertical)."""
    g = geometria(edificio, pilar)
    return g["L"] / g["H"] if g["H"] > TOL else 1.0


def atualizar(edificio, pilar) -> None:
    """Grava em cada lance o deslocamento da base (o nível de baixo do lance) e do topo (o nível da planta em que ele
    chega e fica guardado, D-590; na planta repetida, a primeira ocorrência), e no pilar o fator de esticamento da seção
    em planta e a direção (campos derivados, lidos por `contorno_do_pilar` sem o edifício)."""
    from estructo.modelo.elementos import trechos_do_pilar
    if getattr(pilar, "eixo_por_lance", False):
        vertices = vertices_do_eixo(edificio, pilar)
        if len(vertices) >= 2:                  # D-1843: o topo é o do último lance; as bases encadeiam os topos
            pilar.topo_dx, pilar.topo_dy = vertices[-1][1], vertices[-1][2]
        else:
            pilar.eixo_por_lance = False
    inclinado = eh_inclinado(pilar)
    g = geometria(edificio, pilar) if inclinado else None
    pilar.estiramento = ((g["L"] / g["H"], g["u"][0], g["u"][1]) if inclinado and g["H"] > TOL
                         else None)
    primeiro = {}
    if inclinado:
        for t in trechos_do_pilar(edificio, pilar):
            primeiro.setdefault(t.topo.pavimento_id, t)
    for lc in pilar.lances:
        t = primeiro.get(lc.pavimento_id)
        if t is None:
            lc.dx = lc.dy = lc.dx_topo = lc.dy_topo = 0.0
            continue
        lc.dx, lc.dy = deslocamento_em(edificio, pilar, t.z0)
        lc.dx_topo, lc.dy_topo = deslocamento_em(edificio, pilar, t.z1)


def esticar(pontos, centro, estiramento) -> tuple:
    """Corte horizontal da seção transversal: estica os pontos na direção u pelo fator k, em volta do centro."""
    if not estiramento:
        return tuple(pontos)
    k, ux, uy = estiramento
    cx, cy = centro
    saida = []
    for x, y in pontos:
        rx, ry = x - cx, y - cy
        t = (k - 1.0) * (rx * ux + ry * uy)
        saida.append((x + t * ux, y + t * uy))
    return tuple(saida)


def mover_ponta(pilar, ponta: str, dx: float, dy: float) -> None:
    """Ajuste de uma ponta, independente da outra (Eng. Rodrigo, 27/11/2026): a base anda e o topo fica onde estava
    (o deslocamento do topo compensa); o topo anda sozinho."""
    pilar.eixo_por_lance = False            # D-1843: ajustada uma ponta, o eixo volta a ser a reta entre elas
    if ponta == "base":
        pilar.x, pilar.y = pilar.x + dx, pilar.y + dy
        pilar.topo_dx, pilar.topo_dy = pilar.topo_dx - dx, pilar.topo_dy - dy
    elif ponta == "topo":
        pilar.topo_dx, pilar.topo_dy = pilar.topo_dx + dx, pilar.topo_dy + dy
    else:
        raise ValueError(f"ponta desconhecida: {ponta}")
    if math.hypot(pilar.topo_dx, pilar.topo_dy) <= TOL:
        pilar.topo_dx = pilar.topo_dy = 0.0


def planta_do_topo(edificio, pilar):
    """A planta «final» do lançamento: a planta em que o pilar morre (D-590: o último lance chega ao nível dela)."""
    return next((p for p in edificio.pavimentos if p.id == pilar.morre_pavimento_id), None)


def apoiado_em_pilar(edificio, a, b, pavimento_id: str) -> bool:
    """Pedido do Eng. Rodrigo, 27/11/2026: o pilar inclinado que nasce em outro pilar (que continua ou morre ali) não
    acusa interferência e a seção pode ficar sobreposta. Isento o par (a, b) na planta em que um dos dois é inclinado e
    nasce; hipótese D-576: também na planta do topo dele (o outro pilar nasce sobre a ponta de cima)."""
    for p in (a, b):
        if not eh_inclinado(p):
            continue
        if pavimento_id == p.nasce_pavimento_id:
            return True
        topo = planta_do_topo(edificio, p)
        if topo is not None and topo.id == pavimento_id:
            return True
    return False


def ponta_na_planta(edificio, pilar, pavimento_id: str) -> str | None:
    """Que ponta do pilar inclinado o Mover leva nesta planta (Eng. Rodrigo, 27/11/2026: ajustar a ponta na planta
    inicial ou na final, de forma independente): "base" na planta em que nasce, "topo" na planta final; None nas do
    meio (o pilar inteiro anda) e no pilar vertical."""
    if not getattr(pilar, "inclinado", False):
        return None
    if pavimento_id == pilar.nasce_pavimento_id:
        return "base"
    topo = planta_do_topo(edificio, pilar)
    return "topo" if topo is not None and topo.id == pavimento_id else None


AFASTAMENTO_ROTULO = 0.20    # m entre a face do pilar e o rótulo no 3D


def rotulos_3d(edificio) -> list[tuple[str, str, tuple[float, float, float]]]:
    """Rótulo de cada pilar inclinado no 3D (D-576, pendente escolhido pelo Eng. Rodrigo em 27/11/2026 23h55): o
    título e a seção, como na planta («P1 40/20»), (id do pilar, texto, ponto). O ponto fica à meia altura do eixo,
    ao lado da face, na direção perpendicular à inclinação, para o rótulo não ficar escondido dentro do sólido."""
    from estructo.geometria.solidos import contorno_do_pilar
    from estructo.planta import _dimensao_pilar
    saida = []
    for p in edificio.pilares:
        if not eh_inclinado(p) or not p.lances:
            continue
        nv = niveis(edificio, p)
        if nv is None or nv[1] - nv[0] <= TOL:
            continue
        lance = p.lances[0]
        pts = list(contorno_do_pilar(p, lance))
        if not pts:
            continue
        zb = nv[0]
        dxb, dyb = deslocamento_em(edificio, p, zb)
        cx = sum(q[0] for q in pts) / len(pts) - dxb
        cy = sum(q[1] for q in pts) / len(pts) - dyb
        zm = (nv[0] + nv[1]) / 2.0
        dx, dy = deslocamento_em(edificio, p, zm)
        ux, uy = geometria(edificio, p)["u"]
        nx, ny = -uy, ux                                     # perpendicular à inclinação, em planta
        meia = max(max(abs((q[0] - cx - dxb) * nx + (q[1] - cy - dyb) * ny) for q in pts), 0.0)
        a = meia + AFASTAMENTO_ROTULO
        texto = f"{p.nome} {_dimensao_pilar(p, lance)}".strip()
        saida.append((p.id, texto, (cx + dx + a * nx, cy + dy + a * ny, zm)))
    return saida
