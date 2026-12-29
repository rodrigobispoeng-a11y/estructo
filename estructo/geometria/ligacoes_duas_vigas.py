"""Duas vigas no mesmo apoio, uma de cada lado, ligadas de uma vez só (MET.38f, pedido do Eng. Rodrigo de 27/12/2026): a «Two sided shear plate» do Tekla,
com uma chapa simples para cada viga, e a chapa única que atravessa o pilar de tubo pelos rasgos das duas paredes. Sem Qt.
"""
from __future__ import annotations

import numpy as np

from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

OPOSTAS = -0.9998                # cosseno entre as normais das duas faces
FORA_DO_PRUMO = 0.02             # m: o desencontro, na altura, de duas vigas do mesmo pavimento é o do nível delas; este é o do eixo, em planta
CANTO = 3.0                      # espessuras da parede, da face ao fim da dobra do canto, com a folga do cordão
ENCOSTA = 3.0                    # mm: o que a alma pode ficar longe da chapa (D-3202)
EM_PE = 0.9
MINIMO_NO_RASGO = 0.6            # da altura da chapa mais baixa: o que atravessa o tubo


def _pares(obra, viga: str, apoio: str, outra: str) -> list[tuple]:
    """[(encontro de uma, encontro da outra)] em cada pavimento em que elas se repetem."""
    delas, saida = gl._encontros(obra, outra, apoio), []  # noqa: SLF001
    for e in gl._encontros(obra, viga, apoio):  # noqa: SLF001
        opostos = [o for o in delas if float(o.X @ e.X) < OPOSTAS and abs(float((o.o - e.o) @ e.Y)) < FORA_DO_PRUMO + 0.10]
        if opostos:
            saida.append((e, min(opostos, key=lambda o, e=e: float(np.linalg.norm(o.o - e.o)))))
    if not saida:
        raise LigacaoInvalida(f"{obra.nome(viga)} e {obra.nome(outra)} não chegam a lados opostos de {obra.nome(apoio)}: ligue cada uma com a chapa simples")
    return saida


def trios(edificio, ids) -> list[list[str]]:
    """[viga, apoio, a outra viga] das peças escolhidas."""
    todas = ps.pecas(edificio)
    ja = {p for x in edificio.ligacoes_metalicas for p in x.pontas}
    saida = []
    em_pe = [i for i in ids if _em_pe(*todas[i])]           # com pilar na escolha, o apoio é ele: as vigas do nó não apoiam umas às outras
    for j in em_pe or ids:
        vigas = [i for i in ids if i != j and todas[i][0] != ps.PILAR and (i, j) not in ja and gl._perto(todas[i], todas[j])]  # noqa: SLF001
        while vigas:
            i = vigas.pop(0)
            for outra in vigas:
                try:
                    _pares(gl._Obra(edificio, lm.LigacaoMetalica(tipo=lm.DUAS, pecas=[i, j, outra])), i, j, outra)  # noqa: SLF001
                except LigacaoInvalida:
                    continue
                saida.append([i, j, outra])
                ja |= {(i, j), (outra, j)}
                vigas.remove(outra)
                break
    return saida


def _em_pe(tipo: str, o) -> bool:
    return tipo == ps.PILAR or tipo == ps.BARRA and abs(o.fim[2] - o.inicio[2]) > EM_PE * float(np.linalg.norm(np.subtract(o.fim, o.inicio)))


def fazer(obra, v: dict, f) -> None:
    viga, apoio, outra = obra.x.pecas[:3]
    v = {**v, "atras": False, "de_mesa_a_mesa": False}
    if v["atravessa"] and v["lado"] == lm.DOIS_LADOS:
        raise LigacaoInvalida("a chapa que atravessa o tubo é uma só: ponha-a de um lado da alma")
    for k, (e, o) in enumerate(_pares(obra, viga, apoio, outra)):
        s, s2 = gl._numero(k), f"V{gl._numero(k)}"  # noqa: SLF001
        gl._uma_simples(obra, v, f, viga, apoio, e, s)  # noqa: SLF001
        auto = dict(f.auto)                                  # os valores automáticos à mostra são os da primeira viga
        gl._uma_simples(obra, {**v, "lado": _do_mesmo_lado(v["lado"], e, o)}, f, outra, apoio, o, s2)  # noqa: SLF001
        f.auto.clear()
        f.auto.update(auto)
        if v["atravessa"]:
            _numa_chapa_so(obra, v, f, apoio, e, o, s, s2)


def _do_mesmo_lado(lado: str, e, o) -> str:
    """O lado da alma da outra viga em que a chapa fica no mesmo lado do edifício que a da primeira."""
    costas = [-1.0 if pf.perfil(x.q.nome).forma not in ("I", "T") else 1.0 for x in (e, o)]
    if lado == lm.DOIS_LADOS or float(e.Y @ o.Y) * costas[0] * costas[1] > 0:
        return lado
    return lm.OUTRO_LADO if lado == lm.UM_LADO else lm.UM_LADO


def _numa_chapa_so(obra, v: dict, f, apoio: str, e, o, s: str, s2: str) -> None:
    """As duas chapas viram uma: cada ponta com a altura da viga dela e, dentro do tubo, a altura que as duas têm em comum, que é a dos rasgos."""
    from shapely.geometry import Polygon, box
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union
    w = pf.perfil(e.w.nome)
    if w.forma not in ("TR", "TC"):
        raise LigacaoInvalida(f"{obra.nome(apoio)} não é tubo: a chapa só atravessa o pilar de tubo")
    if obra.tipo(apoio) == ps.PILAR:
        raise LigacaoInvalida(f"o rasgo no tubo ainda não se abre no pilar lançado em planta: lance {obra.nome(apoio)} como barra, ou use uma chapa para cada viga")
    if any(x.tan or x.mesas for x in (e, o)):
        raise LigacaoInvalida("a chapa que atravessa o tubo pede as duas vigas de nível")
    c, d = f.chapas[f"CH{s}"], f.chapas.pop(f"CH{s2}")
    f.soldas.pop(f"S{s2}")
    longe = 1000.0 * float((np.array(d.origem) - np.array(c.origem)) @ e.Y)
    if abs(longe) > ENCOSTA:
        raise LigacaoInvalida(f"as almas das duas vigas ficam a {abs(longe):.0f} mm do mesmo plano, e uma chapa só não encosta nas duas")
    if abs(longe) > 0.5:
        f.avisar(f"A alma da segunda viga fica a {abs(longe):.1f} mm da chapa: as espessuras das almas são diferentes.".replace(".", ",", 1))

    def no_plano(chapa) -> np.ndarray:                       # mm, a partir da chapa da primeira viga
        ps_ = 1000.0 * (np.array([chapa.ponto(*q) for q in chapa.contorno]) - np.array(c.origem))
        return np.column_stack([ps_ @ e.X, ps_ @ e.Z])
    a, b = no_plano(c), no_plano(d)
    fundo = 1000.0 * float((o.o - e.o) @ e.X)                # a outra face do tubo, negativo
    z0, z1 = max(a[:, 1].min(), b[:, 1].min()), min(a[:, 1].max(), b[:, 1].max())
    if z1 - z0 < MINIMO_NO_RASGO * min(np.ptp(a[:, 1]), np.ptp(b[:, 1])):
        raise LigacaoInvalida("as duas vigas estão em alturas diferentes demais para a mesma chapa: ligue cada uma com a chapa simples")
    _cabe_no_tubo(obra, f, apoio, w, e, c, v["espessura"], z0, z1)
    inteira = unary_union([Polygon(a), Polygon(b), box(fundo - 0.5, z0, 0.5, z1)]).simplify(0.05)
    contorno = [tuple(q) for q in orient(inteira).exterior.coords[:-1]]
    f.chapa(f"CH{s}", c.origem, e.X, e.Z, contorno, v["espessura"], v["aco"])
    for x in (0.0, fundo):
        parede = np.array(c.origem) + x / 1000.0 * e.X
        f.rasgar(apoio, parede + z0 / 1000.0 * e.Z, parede + z1 / 1000.0 * e.Z, e.Y, v["espessura"])
    f.avisar("As medidas são de partida: a solda da chapa que atravessa o tubo e a parede dele se conferem na aba «Soldas», com o edifício processado; os parafusos e a chapa, na "
             "calculadora, como a chapa simples de cada viga.")


def _cabe_no_tubo(obra, f, apoio: str, w, e, c, t: float, z0: float, z1: float) -> None:
    """A chapa cruza as duas paredes de frente, longe dos cantos do tubo e de outra que já o atravesse."""
    Y = np.array(e.Y, float)
    lados = [(w.b, abs(float(e.w.R[:, 1] @ Y))), (w.h, abs(float(e.w.R[:, 2] @ Y)))]
    meia = w.h / 2 if w.forma == "TC" else max(lados, key=lambda x: x[1])[0] / 2
    longe = abs(1000.0 * float((np.array(c.origem) - e.w.origem) @ Y)) + t / 2
    if longe > (0.7 * meia if w.forma == "TC" else meia - CANTO * w.tw):
        raise LigacaoInvalida(f"a chapa cruzaria {obra.nome(apoio)} a {longe:.0f} mm do eixo, no canto do tubo: aproxime as vigas do eixo do pilar")
    if longe > 0.5 * meia:
        f.avisar("A chapa atravessa o tubo longe do eixo dele: confira o rasgo.")
    base, sobe = 1000.0 * float(np.array(c.origem) @ e.Z), np.array(e.Z, float)
    for y in obra.e.ligacoes_metalicas:
        if y.id != obra.x.id and y.tipo == lm.DUAS and y.pecas[1] == apoio:
            for i, a, b, *_r in y.rasgos:
                p, q = sorted(1000.0 * float(np.array(k) @ sobe) - base for k in (a, b))
                if i == apoio and p < z1 and q > z0:
                    raise LigacaoInvalida(f"a chapa de {y.nome} já atravessa {obra.nome(apoio)} nesta altura")
