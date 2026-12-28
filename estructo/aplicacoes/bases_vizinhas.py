"""MET.20n: as outras bases de pilar metálico na mesma fundação, para o concreto entre elas não contar duas vezes (D-3554). Sem Qt.

Cada nó da ligação tem a sua lista de vizinhas, com a placa e os chumbadores do detalhe de cada uma no projeto; a que ainda não tem detalhe entra com as medidas
usuais do perfil dela. A conta fica em `aco.base_pilar` e `aco.ancoragem`.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import concreto_da_base as cb
from estructo.modelo import ligacoes_projeto as lgp

ACO = "ASTM A572 Gr. 50"         # não conta para as medidas usuais
MESMO = 1.0                      # mm
PLACA = 1000.0                   # mm: a soma das meias placas de duas bases, folgada


def _eixos(x) -> tuple[np.ndarray, np.ndarray]:
    a = np.array(x.pontas[0].Z, float)[:2]
    a = a / np.linalg.norm(a)
    return a, np.array([-a[1], a[0]])


def _detalhe(y, ligacoes) -> tuple[tuple, tuple]:
    """(placa, chumbadores) da base `y`."""
    x = next((x for x in ligacoes if any(tuple(q.pecas) == y.pecas for q in x.lugares)), None)
    if x is not None:
        e, giro = x.entrada, -1.0 if next(q.girada for q in x.lugares if tuple(q.pecas) == y.pecas) else 1.0          # nos eixos dela no modelo (D-3759)
        return (float(e["placa_x"]), float(e["placa_y"])), tuple((giro * float(a) + 0.0, giro * float(b) + 0.0) for a, b in e["furos"]["posicoes"])
    p = cb.sugerir(lt.sugerir(lt.BASE, None, y.barra(1, ACO)), y.concreto)
    return (p.placa_x, p.placa_y), tuple(p.furos.posicoes)


def ao_lado(edificio, x, lugares, ligacoes, mesmas=()) -> tuple[lt.Vizinha, ...]:
    """As vizinhas da base `x`. `lugares`: todos os do edifício; `mesmas`: as peças das bases com o mesmo detalhe de `x`."""
    if x.concreto is None or not x.concreto.fundacao:
        return ()
    ex, ey = _eixos(x)
    pe, saida = np.array(x.ponto[:2]), []
    ate = max(4 * x.concreto.altura, 3 * max(x.concreto.margens)) + PLACA               # a carga se espalha 4·altura; a ruptura da borda, 1,5·c1 para cada lado
    for y in lugares:
        if y.no != lgp.BASE or y.pecas == x.pecas or y.concreto is None or y.concreto.fundacao != x.concreto.fundacao:
            continue
        d = 1000 * (np.array(y.ponto[:2]) - pe)
        if math.hypot(*d) > ate:
            continue
        fx = _eixos(y)[0]
        giro = round(math.degrees(math.atan2(fx @ ey, fx @ ex)), 3)
        placa, chumbadores = (None, ()) if y.pecas in mesmas else _detalhe(y, ligacoes)
        saida.append(lt.Vizinha(_nome(edificio, y.pecas[0]), round(float(d @ ex), 1), round(float(d @ ey), 1), giro % 360, placa, chumbadores))
    return tuple(sorted(saida, key=lambda v: (v.x, v.y)))


def _nome(edificio, ident: str) -> str:
    from estructo.modelo import pecas_soldadas as ps
    q = ps.pecas(edificio).get(ident)
    return q[1].nome if q else "peça apagada"


def do_detalhe(edificio, dele, lugares, ligacoes) -> tuple[tuple[lt.Vizinha, ...], ...]:
    """As de cada nó de `dele`, os lugares da ligação, sem repetir as arrumações iguais."""
    mesmas, saida = {x.pecas for x in dele}, []
    nos_eixos_dela = {x.pecas: x for x in dele}                  # a girada, com o giro dela no detalhe (D-3759)
    lugares = [nos_eixos_dela.get(y.pecas, y) for y in lugares]
    for x in dele:
        no = ao_lado(edificio, x, lugares, ligacoes, mesmas)
        if no and not any(_todas_em(no, q) and _todas_em(q, no) for q in saida):
            saida.append(no)
    return tuple(saida)


def _todas_em(umas, outras) -> bool:
    """Se cada uma de `umas` está em `outras`, no mesmo lugar e com as mesmas medidas."""
    return all(any(_igual(v, w) for w in outras) for v in umas)


def _igual(v: lt.Vizinha, w: lt.Vizinha) -> bool:
    """A ordem dos chumbadores não conta: a do pé girado sai ao contrário (D-3759)."""
    perto = lambda a, b: all(abs(c - d) <= MESMO for c, d in zip(a, b))  # noqa: E731
    return (v.placa is None) == (w.placa is None) and len(v.chumbadores) == len(w.chumbadores) and abs((v.giro - w.giro + 180) % 360 - 180) < 0.1 and \
        perto((v.x, v.y, *(v.placa or ())), (w.x, w.y, *(w.placa or ()))) and \
        all(any(perto(a, b) for b in w.chumbadores) for a in v.chumbadores) and all(any(perto(a, b) for a in v.chumbadores) for b in w.chumbadores)


def por_na_entrada(entrada: dict, vizinhas) -> None:
    """Só mexe no que mudou, para o resultado continuar valendo."""
    p = gd.ler(entrada)
    if len(vizinhas) == len(p.vizinhas) and all(any(_mesmas_medidas(a, b, p) and _mesmas_medidas(b, a, p) for b in p.vizinhas) for a in vizinhas):
        return
    p.vizinhas = tuple(vizinhas)
    e = gd.guardar(p)
    entrada.pop("vizinhas", None)
    if "vizinhas" in e:
        entrada["vizinhas"] = e["vizinhas"]


def _mesmas_medidas(umas, outras, p: lt.Parametros) -> bool:
    """Como `_todas_em`, com a de mesmo detalhe valendo pelas medidas dele."""
    com = lambda no: [v if v.placa else lt.Vizinha(v.nome, v.x, v.y, v.giro, (p.placa_x, p.placa_y), tuple(p.furos.posicoes)) for v in no]  # noqa: E731
    return _todas_em(com(umas), com(outras))


def mudou(edificio, x: lgp.LigacaoDeProjeto, lugares: dict) -> str:
    """A base ao lado que não estava na conta ou mudou depois dela; vazio quando o resultado ainda serve. `lugares`: os de agora, pelas peças."""
    if x.no != lgp.BASE:
        return ""
    from estructo.aplicacoes import ligacoes_do_portico as lp
    dele = [lp.na_ligacao(lugares, q) for q in x.lugares]
    agora = do_detalhe(edificio, dele, lugares.values(), edificio.ligacoes_projeto)
    if not agora:
        return ""
    p = gd.ler(x.entrada)
    for no in agora:
        if not any(_mesmas_medidas(no, feita, p) for feita in p.vizinhas):
            quem = next((v.nome for v in no if not any(_mesmas_medidas([v], feita, p) for feita in p.vizinhas)), no[0].nome)
            return f"a base de {quem}, na mesma fundação, não está na conta ou mudou depois dela: atualize os esforços"
    return ""
