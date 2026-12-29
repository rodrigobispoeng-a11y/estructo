"""AS.9z4: a calha, o rufo e a cumeeira criados à mão, escolhendo uma ou mais águas da telha (pedido do Eng. Rodrigo de 29/12/2026). Sem Qt.

A calha vai no ponto baixo de cada água e o rufo ou a cumeeira, no alto. O que há na borda decide a peça: no beiral livre, a calha por fora da parede; no encontro de duas
águas, a calha entre elas; no alto livre, o rufo; no encontro do alto, a cumeeira. A macro guarda as terças das águas escolhidas, e quem monta as peças é a telha que as
cobre (`fechamentos`), com os valores daqui no lugar dos dela: o peso da calha, as pranchas e a lista seguem o mesmo caminho (D-4135).
"""
from __future__ import annotations

import copy
from typing import NamedTuple

from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.conjuntos_metalicos import ConjuntoInvalido

NO_BEIRAL, ENTRE_AGUAS, NA_CUMEEIRA, NO_ALTO = 0.25, 0.40, 0.30, 0.20          # m: a largura da calha e a aba sem valor digitado
FALTA_LUGAR = ("não há onde pôr a calha entre estas águas. Ela fica entre duas águas retas que se encontram na mesma altura, com uma terça de cada lado: uma só macro de "
               "terças nas duas, com «Uma de cada lado» em «Na calha entre águas»")


class Agua(NamedTuple):
    telha: str                                # id da macro de telha
    face: object                              # `fechamentos.Face`

    @property
    def tercas(self) -> frozenset[str]:
        return self.face.tercas


def das_tercas(edificio, ids) -> list:
    """As macros de calha, rufo e cumeeira lançadas em alguma destas terças, com os valores conferidos."""
    ids, saida = set(ids), []
    for c in edificio.conjuntos_metalicos:
        if c.tipo in cj.DE_AGUA and ids.intersection(c.base):
            try:
                saida.append((c, cj.conferir(c.tipo, c.parametros)))
            except ConjuntoInvalido:
                continue
    return saida


def tem_calha(edificio, telha) -> bool:
    """Se alguma calha lançada à mão pode cair nesta telha."""
    if not any(c.tipo == cj.CALHAR for c in edificio.conjuntos_metalicos):
        return False
    from estructo.modelo import fechamentos as fc
    tercas = {i for m in fc.macros_de_apoio(edificio, telha) for i in m.barras.values()}
    return any(c.tipo == cj.CALHAR and tercas.intersection(c.base) for c in edificio.conjuntos_metalicos)


def do_beiral(v: dict, dela: dict) -> dict:
    """Os valores da telha com a calha do beiral lançada à mão."""
    return {**v, **{k: x for k, x in dela.items() if k in v}, "calha_b": dela["calha_b"] or NO_BEIRAL}


def entre_aguas(v: dict, dela: dict) -> dict:
    return {**v, **{k: x for k, x in dela.items() if k in v and k not in ("calha", "calha_a", "calha_b", "apoio")}, "rincao": cj.RETANGULAR, "rincao_b": dela["calha_b"] or ENTRE_AGUAS,
            "rincao_a": dela["calha_a"]}


def do_alto(v: dict, dela: dict) -> dict:
    """As abas da cumeeira e do rufo do alto."""
    return {"aba": dela["aba"] or NA_CUMEEIRA, "rufo": dela["aba"] or NO_ALTO}


def aguas(edificio) -> list[Agua]:
    """As águas de todas as telhas de cobertura do edifício."""
    from estructo.modelo import fechamentos as fc
    saida = []
    for c in edificio.conjuntos_metalicos:
        if c.tipo == cj.COBRIR:
            try:
                saida += [Agua(c.id, f) for f in fc.aguas_de(edificio, c)]
            except ConjuntoInvalido:
                continue
    return saida


def contorno(agua: Agua) -> list:
    """O da água, no edifício."""
    pts = list(getattr(agua.face.regiao, "geoms", [agua.face.regiao])[0].exterior.coords)[:-1]
    return [tuple(q) for q in agua.face.no_espaco(*zip(*pts), [0.0] * len(pts)).tolist()]


def no_ponto(todas: list[Agua], vista, x: float, y: float) -> Agua | None:
    """A água em que o ponto (x, y) da vista cai; com uma atrás da outra, a mais perto de quem olha."""
    from shapely.geometry import Point, Polygon
    achadas = []
    for a in todas:
        nela = [vista.no_plano(q) for q in contorno(a)]
        forma = Polygon([q[:2] for q in nela])
        if forma.area > 1e-3 and forma.buffer(1e-6).contains(Point(x, y)):
            achadas.append((sum(q[2] for q in nela) / len(nela), a))
    return max(achadas, key=lambda q: q[0])[1] if achadas else None


def sem_lugar(edificio, telha=None) -> dict[str, str]:
    """{id: o aviso} das que não saem: a telha saiu, a borda das águas dela mudou ou outra já está na borda. `telha`: a macro em exame, no edifício ou ainda por lançar."""
    minhas = [c for c in edificio.conjuntos_metalicos if c.tipo in cj.DE_AGUA]
    if not minhas:
        return {}
    if telha is not None:
        edificio = copy.copy(edificio)
        edificio.conjuntos_metalicos = [*(c for c in edificio.conjuntos_metalicos if c.id != telha.id), telha]
    todas = aguas(edificio)
    bordas = [q for a in todas for q in (a.face.de_baixo, a.face.de_cima) if q]
    postas, nomes = {i for q in bordas for i in q}, {c.id: c.nome for c in minhas}
    saida = {i: f"{nomes[i]} está na mesma borda que {nomes[q[0]]}, e ali só vale {nomes[q[0]]}, na lista, no desenho e no peso. Tire a água repetida, apagando uma das duas e lançando de novo onde faltar." for q in bordas for i in q[1:]}
    for c in minhas:                                         # lançada em mais de uma água, e uma delas ficou sem a borda
        if c.id in postas and c.id not in saida and any(a.tercas.intersection(c.base) and c.id not in (a.face.de_baixo if c.tipo == cj.CALHAR else a.face.de_cima) for a in todas):
            saida[c.id] = (f"{c.nome} não tem mais lugar numa das águas dela, e ali a peça não sai na lista nem no desenho"
                           f"{', nem o peso dela entra na análise' if c.tipo == cj.CALHAR else ''}. Apague-a e lance de novo nas águas certas.")
    return saida | {c.id: f"{c.nome} não tem mais lugar: a água dela ficou sem telha ou a borda mudou. A peça não sai na lista nem no desenho"
                  f"{' e o peso dela não entra na análise' if c.tipo == cj.CALHAR else ''}. Apague-a e lance de novo na água certa."
            for c in minhas if c.id not in postas}


def _das_macros_de_tercas(edificio, ids) -> dict[str, list]:
    """{id da macro de terças: as águas dela}, com ou sem telha em cima."""
    from estructo.modelo import fechamentos as fc
    saida = {}
    for m in edificio.conjuntos_metalicos:
        if m.id in ids:
            try:
                saida[m.id] = fc.aguas_de(edificio, cj.ConjuntoMetalico(tipo=cj.COBRIR, nome=m.nome, base=list(m.barras.values())))
            except ConjuntoInvalido:
                saida[m.id] = []
    return saida


def _a_mesma(antes: list, k: int, depois: list) -> int | None:
    """Qual das águas de depois é a de antes: na mesma ordem, se são tantas quantas eram; senão, a que cobre o meio dela e cai para o mesmo lado."""
    from shapely.geometry import Point, Polygon
    if len(antes) == len(depois):
        return k

    def em_planta(f):
        nela = Polygon([q[:2] for q in contorno(Agua("", f))])
        a, b = f.no_espaco([0.0, 0.0], [0.0, 1.0], [0.0, 0.0])
        return nela, b[:2] - a[:2]
    forma, desce = em_planta(antes[k])
    meio = Point(forma.centroid)
    return next((j for j, (x, d) in enumerate(map(em_planta, depois)) if x.contains(meio) and float(d @ desce) > 0), None)


def acompanhar(antes, depois, mudadas: set[str]) -> list:
    """As calhas, os rufos e as cumeeiras com as terças novas das águas deles. O id da terça é o do lugar dela na macro: refeita com outro número de linhas, o mesmo id passa
    para outra água. `mudadas`: as macros de terças refeitas."""
    minhas = [c for c in depois.conjuntos_metalicos if c.tipo in cj.DE_AGUA]
    if not minhas or not mudadas:
        return []
    velhas, novas, saida = _das_macros_de_tercas(antes, mudadas), _das_macros_de_tercas(depois, mudadas), []
    delas = {i: {b for x in (antes, depois) for m in x.conjuntos_metalicos if m.id == i for b in m.barras.values()} for i in mudadas}
    for c in minhas:
        base = set(c.base)
        for ident, faces in velhas.items():
            quais = [k for k, f in enumerate(faces) if base & f.tercas]
            if not quais:
                continue
            base -= delas[ident]
            for k in quais:
                if (j := _a_mesma(faces, k, novas[ident])) is not None:
                    base |= novas[ident][j].tercas
        if base != set(c.base):
            c = copy.deepcopy(c)
            c.base = sorted(base)
            saida.append(c)
    return saida


def pecas(edificio, conjunto) -> list:
    """Os arremates que saem desta macro, com ela no edifício ou ainda por lançar; `ConjuntoInvalido` com o motivo quando não sai nenhum."""
    from estructo.modelo import arremates_fechamento as ar
    from estructo.modelo import fechamentos as fc
    cj.conferir(conjunto.tipo, conjunto.parametros)
    com = copy.copy(edificio)
    com.conjuntos_metalicos = [*(c for c in edificio.conjuntos_metalicos if c.id != conjunto.id), conjunto]
    base, saida, achou, repetida, sem_lugar = set(conjunto.base), [], False, None, False
    for c in edificio.conjuntos_metalicos:
        if c.tipo != cj.COBRIR:
            continue
        try:
            faces = fc.aguas_de(com, c)
        except ConjuntoInvalido:
            continue
        minhas = {k for k, f in enumerate(faces) if base & f.tercas}
        if not minhas:
            continue
        achou = True
        for k in minhas:
            borda = faces[k].de_baixo if conjunto.tipo == cj.CALHAR else faces[k].de_cima
            sem_lugar = sem_lugar or conjunto.tipo == cj.CALHAR and not borda
            if len(borda) > 1:
                repetida = next(x for x in borda if x != conjunto.id)
        do_tipo = (ar.DA_CALHA if conjunto.tipo == cj.CALHAR else (ar.CUMEEIRA, ar.ALTO))
        quais = {k for k, f in enumerate(faces) if conjunto.id in (f.de_baixo if conjunto.tipo == cj.CALHAR else f.de_cima)}
        saida += [x for x in fc.paginar(com, c).pecas if x.tipo in do_tipo and x.face in quais]
    if not achou:
        raise ConjuntoInvalido("escolha uma água coberta por telha")
    if repetida is not None:
        outra = next(c for c in edificio.conjuntos_metalicos if c.id == repetida)
        raise ConjuntoInvalido(f"{outra.nome} já está nesta borda: mude os valores dela ou apague-a")
    if sem_lugar:
        raise ConjuntoInvalido(FALTA_LUGAR)
    if not saida:
        raise ConjuntoInvalido("a água continua do outro lado, sem cumeeira nem borda livre no alto")
    return saida


def lancar(edificio, conjunto):
    from estructo.modelo import comandos as cm
    try:
        conjunto.parametros = cj.conferir(conjunto.tipo, conjunto.parametros)
        pecas(edificio, conjunto)
    except ConjuntoInvalido as erro:
        raise cm.ComandoRecusado(str(erro)) from None
    depois = copy.copy(edificio)
    lista = depois.conjuntos_metalicos = list(edificio.conjuntos_metalicos)
    onde = next((k for k, c in enumerate(lista) if c.id == conjunto.id), None)
    if onde is None:
        lista.append(conjunto)
    else:
        lista[onde] = conjunto
    return cm.diferenca_entre(edificio, depois, f"{'Criar' if onde is None else 'Alterar'} {conjunto.nome}")


def resumo(achadas: list) -> str:
    """«Cumeeira: 15,2 m, 26 kg»."""
    from estructo.unidades import formatar_numero as num
    metros: dict[str, float] = {}
    for x in achadas:
        metros[x.peca] = metros.get(x.peca, 0.0) + x.comprimento
    principal, m = next(iter(metros.items()))
    return f"{principal}: {num(m, 1)} m, {num(sum(x.massa for x in achadas), 0)} kg com as peças dela." if len(metros) > 1 else f"{principal}: {num(m, 1)} m, {num(sum(x.massa for x in achadas), 0)} kg."
