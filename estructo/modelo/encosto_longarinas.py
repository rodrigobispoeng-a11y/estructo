"""A longarina por fora do pilar (AS.9e, D-3585): onde fica cada peça do fechamento e das portas e janelas dele. Sem Qt.

A linha de cálculo continua no eixo dos pilares, onde estão os nós. O que muda é a posição do perfil (MET.32): a longarina encosta na face de fora dos
pilares, o montante alinha a face de fora dele com essa, e as correntes e ombreiras seguem o eixo das longarinas. Aqui a macro decide a posição, e quem
muda o perfil do pilar ou da longarina leva o fechamento junto (`completar_diferenca`, no histórico).
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, replace

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.conjuntos_metalicos import _escalar, _soma, _unitario

NA_LINHA = 0.05              # m: folga entre o eixo do pilar e a linha da parede
DO_BEIRAL = 0.60             # m: a parede até aqui da ponta da telha é a que ela cobre
IGUAL = 1e-6
DE_PE = (bm.PILAR, "Banzo", "Barra")
ENCOSTA, FACE, EIXO = 1, -1, 0             # a peça além da face dos pilares, a face de fora na deles, o eixo no das longarinas


@dataclass(frozen=True)
class Apoio:
    eixo: tuple[float, float]
    cantos: tuple
    z0: float
    z1: float


@dataclass(frozen=True)
class Plano:
    """Uma parede com as longarinas por fora."""
    macro: str
    r: str                                    # a repetição, como no começo da chave das barras
    pe: tuple
    u: tuple
    largura: float
    fora: tuple
    face: float                               # m, da linha à face de fora dos pilares
    altura: float                             # m, a maior altura de seção das longarinas
    pontas: tuple[float, float]               # m, quanto a longarina passa da linha no canto, até a face do pilar
    folga: float = 0.0                        # m, da face à longarina: a do suporte dela (MET.9q) ou o afastamento pedido (AS.9z2)


def por_fora(c) -> bool:
    """A macro de antes da AS.9e não tem o parâmetro e fica no eixo."""
    return c.tipo == cj.FECHAMENTO and c.parametros.get("encosto", cj.NO_EIXO) == cj.POR_FORA_DO_PILAR


def manda(c, paredes=()) -> bool:
    """Se a posição das barras da macro é dela, e não de quem edita."""
    if c.tipo != cj.ABERTURA:
        return por_fora(c)
    fora = [p for p in paredes if por_fora(p)]
    if not fora:
        return False
    from estructo.modelo import aberturas_metalicas as ma
    return any(ma.na_macro(p, vao) for vao in ma.vaos([c]) for p in fora)


def em_planta(edificio, ident: str) -> list[Apoio]:
    """As seções em planta de um pilar ou de uma barra de pé."""
    return pilares_do(edificio, [p for p in edificio.pilares if p.id == ident]) or _das_barras((b for b in edificio.barras_metalicas if b.id == ident), (*DE_PE, bm.MONTANTE))


def pilares_do(edificio, quais=None) -> list[Apoio]:
    """Os pilares do edifício, de qualquer material, com a seção em planta."""
    from estructo.geometria.solidos import solidos_do_pilar
    saida = []
    for p in edificio.pilares if quais is None else quais:
        for x in solidos_do_pilar(edificio, p):
            if contorno := getattr(x, "contorno", None):    # o pilar inclinado não tem face de prumo
                saida.append(Apoio((p.x, p.y), tuple(tuple(q[:2]) for q in contorno), x.z0, x.z1))
    return saida


def _das_barras(barras, funcoes=DE_PE) -> list[Apoio]:
    saida = []
    for b in barras:
        if b.funcao not in funcoes or math.dist(b.inicio[:2], b.fim[:2]) > NA_LINHA:
            continue
        direita, cima, quartos = bm.quadro_da_posicao(b.inicio, b.fim, b.angulo)
        (u, v), d = bm.meias_medidas(b.perfil, quartos), bm.deslocamento(b)
        cantos = tuple(tuple(b.inicio[k] + d[k] + i * u * direita[k] + j * v * cima[k] for k in (0, 1)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)))
        saida.append(Apoio(tuple(b.inicio[:2]), cantos, *sorted((b.inicio[2], b.fim[2]))))
    return saida


def lados(c, barras, pilares) -> str:
    """"+" ou "-" de cada repetição: se o lado de fora é o da `normal` da macro ou o outro. O que já foi achado fica, para o edifício que cresce não virar
    a parede. Dentro é o lado do pilar mais perto entre os que estão atrás da parede; sem nenhum, o lado do centro dos pilares."""
    a, b = c.pontos[:2]
    u, largura, normal = _unitario((b[0] - a[0], b[1] - a[1], 0.0)), math.dist(a[:2], b[:2]), _unitario(c.normal)
    eixos = list(dict.fromkeys(tuple(round(x, 3) for x in p.eixo) for p in (*pilares, *_das_barras(b for b in barras if b.funcao in DE_PE))))
    saida = ""
    for k, (_r, desvio) in enumerate(cj._repeticoes({**cj.padroes(c.tipo), **c.parametros}, c.normal)):  # noqa: SLF001
        if k < len(c.fora):
            saida += c.fora[k]
            continue
        pe = _soma(a, (1.0, desvio))
        d = [((x - pe[0], y - pe[1], 0.0)) for x, y in eixos]
        atras = [n for w in d if abs(n := _escalar(w, normal)) > NA_LINHA and -NA_LINHA <= _escalar(w, u) <= largura + NA_LINHA]
        dentro = min(atras, key=lambda n: (round(abs(n), 3), n)) if atras else sum(_escalar(w, normal) for w in d)
        saida += "-" if dentro > 0 else "+"
    return saida


def folgas_do(edificio) -> dict[str, float]:
    """Longarina → m que o suporte dela a afasta do pilar."""
    from estructo.modelo import ligacoes_modelo as lgm
    saida: dict[str, float] = {}
    for x in edificio.ligacoes_metalicas:
        if x.tipo == lgm.SUPORTE_DA_LONGARINA:
            for i in x.pecas[1:]:
                saida[i] = max(saida.get(i, 0.0), {**lgm.padroes(x.tipo), **x.parametros}["folga"] / 1000)
    return saida


def planos(paredes, barras, pilares, folgas=None) -> list[Plano]:
    """As paredes das macros de fechamento com a longarina por fora. `barras`: todas as do edifício; `pilares`: os `Apoio` dele; `folgas`: as dos
    suportes, e a parede toda acompanha a maior."""
    paredes = [c for c in paredes if por_fora(c) and len(c.pontos) >= 4]
    if not paredes:
        return []
    por_id = {b.id: b for b in barras}
    dos_fechamentos = {i for c in paredes for i in c.barras.values()}
    apoios = [*pilares, *_das_barras(por_id.values())]
    saida = []
    for c in paredes:
        a, b, _tb, topo = c.pontos[:4]
        v = {**cj.padroes(c.tipo), **c.parametros}
        u, largura = _unitario((b[0] - a[0], b[1] - a[1], 0.0)), math.dist(a[:2], b[:2])
        for (r, desvio), sinal in zip(cj._repeticoes(v, c.normal), lados(c, por_id.values(), pilares)):  # noqa: SLF001
            pe, n = _soma(a, (1.0, desvio)), (-u[1], u[0], 0.0)
            if (_escalar(n, c.normal) >= 0) != ((sinal == "+") != bool(v["inverter"])):
                n = tuple(-x + 0.0 for x in n)
            face, t0, t1, antes, depois = 0.0, 0.0, 0.0, False, False
            for x in apoios:
                eixo = (x.eixo[0] - pe[0], x.eixo[1] - pe[1], 0.0)
                t = _escalar(eixo, u)
                if abs(_escalar(eixo, n)) > NA_LINHA or x.z1 <= pe[2] + NA_LINHA or x.z0 >= topo[2] - NA_LINHA:
                    continue
                antes, depois = antes or t < -NA_LINHA, depois or t > largura + NA_LINHA
                if not -NA_LINHA <= t <= largura + NA_LINHA:
                    continue
                cantos = [(q[0] - pe[0], q[1] - pe[1], 0.0) for q in x.cantos]
                face = max(face, *(_escalar(q, n) for q in cantos))
                if t <= NA_LINHA:
                    t0 = max(t0, *(-_escalar(q, u) for q in cantos))
                if t >= largura - NA_LINHA:
                    t1 = max(t1, *(_escalar(q, u) - largura for q in cantos))
            alturas = [2 * bm.meias_medidas(por_id[i].perfil, 0)[1] for k, i in c.barras.items()
                       if k.startswith(r) and i in por_id and por_id[i].funcao == bm.LONGARINA] or [2 * bm.meias_medidas(v["perfil"], 0)[1]]
            # a parede que segue além do canto divide o pilar com a vizinha
            plano = Plano(c.id, r, pe, u, largura, n, face, max(alturas), (0.0 if antes else t0, 0.0 if depois else t1), v["afastar"])
            if folgas:                                     # cada repetição é uma parede; a verga e o peitoril nela também contam
                minhas = {i for k, i in c.barras.items() if k.startswith(r)}
                plano = replace(plano, folga=max((f for i, f in folgas.items() if i in minhas or i in por_id and i not in dos_fechamentos
                                                  and _na_parede(por_id[i], plano)), default=0.0))
                plano = replace(plano, folga=max(plano.folga, v["afastar"]))
            saida.append(plano)
    return saida


def _campos(b, plano: Plano, lado: int) -> dict:
    direita, cima, quartos = bm.quadro_da_posicao(b.inicio, b.fim, b.angulo)
    a, c = _escalar(plano.fora, direita), _escalar(plano.fora, cima)
    campos = dict(bm.POSICAO)
    dist = plano.face + (plano.altura / 2 if lado == EIXO else 0.0) + (plano.folga if lado != FACE else 0.0)
    if lado and abs(a) > 0.999:
        campos["pos_plano"] = bm.DIREITA if a * lado > 0 else bm.ESQUERDA
    elif lado and abs(c) > 0.999:
        campos["pos_altura"] = bm.ACIMA if c * lado > 0 else bm.ABAIXO
    elif lado:
        u, v = bm.meias_medidas(b.perfil, quartos)
        dist += lado * (abs(a) * u + abs(c) * v)
    campos["desloc_lateral"], campos["desloc_altura"] = round(dist * a, 6) + 0.0, round(dist * c, 6) + 0.0
    if b.funcao == bm.LONGARINA and lado == ENCOSTA:
        for campo, ponta in (("ponta_inicio", b.inicio), ("ponta_fim", b.fim)):
            t = _escalar([p - q for p, q in zip(ponta, plano.pe)], plano.u)
            campos[campo] = round(plano.pontas[0] if abs(t) <= NA_LINHA else plano.pontas[1] if abs(t - plano.largura) <= NA_LINHA else 0.0, 6)
    return campos


def _plano_da(c, chave: str, b, lista: list[Plano]) -> Plano | None:
    r = chave.rpartition("|")[0]
    if c.tipo == cj.FECHAMENTO:
        return next((p for p in lista if p.macro == c.id and p.r == (f"{r}|" if r else "")), None)
    # das paredes uma em cima da outra, a que começa mais perto, abaixo da barra
    pe = min(b.inicio[2], b.fim[2]) + NA_LINHA
    return max((p for p in lista if _na_parede(b, p) and p.pe[2] <= pe), key=lambda p: p.pe[2], default=None)


def folga_das_barras(edificio) -> dict[str, float]:
    """Id → a folga da parede em que a barra está; só as das paredes com a longarina por fora."""
    lista, por_id, saida = do_edificio(edificio), {b.id: b for b in edificio.barras_metalicas}, {}
    for c in edificio.conjuntos_metalicos if lista else ():
        if c.tipo in (cj.FECHAMENTO, cj.ABERTURA):
            for chave, i in c.barras.items():
                if i in por_id and (p := _plano_da(c, chave, por_id[i], lista)) is not None:
                    saida[i] = p.folga
    return saida


def posicoes(c, minhas: dict, lista: list[Plano]) -> dict[str, dict]:
    """Chave da barra → os campos da posição que a macro dá a ela. `minhas`: chave → barra; `lista`: os `planos` do edifício."""
    saida = {}
    for chave, b in minhas.items():
        plano = _plano_da(c, chave, b, lista)
        if plano is None:
            continue
        inteira = b.funcao == bm.MONTANTE
        saida[chave] = _campos(b, plano, FACE if inteira else ENCOSTA if b.funcao == bm.LONGARINA else EIXO)
    return saida


def _na_parede(b, p: Plano) -> bool:
    for q in (b.inicio, b.fim):
        d = [i - j for i, j in zip(q, p.pe)]
        if abs(_escalar(d, p.fora)) > NA_LINHA or not -NA_LINHA <= _escalar(d, p.u) <= p.largura + NA_LINHA:
            return False
    return True


def aplicar(c, minhas: dict, paredes, barras, pilares, folgas=None) -> None:
    """Põe em `minhas` (chave → barra) a posição que a macro `c` dá a elas."""
    if c.tipo not in (cj.FECHAMENTO, cj.ABERTURA) or not manda(c, paredes):
        return
    if c.tipo == cj.FECHAMENTO:
        # as barras desta macro são as de agora, que ainda não estão em `barras`
        # a prévia da macro em edição não traz o lado que a gravada já tem
        gravada = next((p for p in paredes if p.id == c.id), None)
        if folgas:
            velhas = cj._na_repeticao(c, (gravada or c).barras)  # noqa: SLF001
            por_parede = {}
            for k, i in velhas.items():
                r = k.rpartition("|")[0]
                por_parede[r] = max(por_parede.get(r, 0.0), folgas.get(i, 0.0))
            folgas = {**{i: f for i, f in folgas.items() if i not in velhas.values()}, **{b.id: por_parede.get(k.rpartition("|")[0], 0.0) for k, b in minhas.items()}}
        c = replace(c, barras={k: b.id for k, b in minhas.items()}, fora=c.fora or (gravada.fora if gravada else ""))
        paredes, novas = [c], {b.id for b in minhas.values()}
        barras = [*(b for b in barras if b.id not in novas), *minhas.values()]
    for chave, campos in posicoes(c, minhas, planos(paredes, barras, pilares, folgas)).items():
        for campo, valor in campos.items():
            setattr(minhas[chave], campo, valor)


def saliencia(lista: list[Plano], ponto, direcao, por_dentro: bool = False) -> float | None:
    """m, de `ponto` para o lado `direcao`, até a face da longarina em que a telha da parede encosta; None se não há parede com ela por fora ali."""
    achadas = []
    for p in lista:
        d = (p.pe[0] - ponto[0], p.pe[1] - ponto[1], 0.0)
        longe, t = _escalar(d, direcao), -_escalar(d, p.u)
        if _escalar(p.fora, direcao) > 0.7 and abs(longe) <= DO_BEIRAL and -NA_LINHA <= t <= p.largura + NA_LINHA:
            achadas.append(longe + p.face + p.folga + (0.0 if por_dentro else p.altura))
    return max(achadas, default=None)


def do_edificio(edificio) -> list[Plano]:
    if not any(por_fora(c) for c in edificio.conjuntos_metalicos):
        return []
    return planos(edificio.conjuntos_metalicos, edificio.barras_metalicas, pilares_do(edificio), folgas_do(edificio))


def do_fechamento(edificio, dif) -> list:
    """As barras que `completar_diferenca` pode mexer, para o histórico guardar os valores delas antes."""
    if not mexe(edificio, dif):
        return []
    meus = {i for c in edificio.conjuntos_metalicos if c.tipo in (cj.FECHAMENTO, cj.ABERTURA) for i in c.barras.values()}
    return [b for b in edificio.barras_metalicas if b.id in meus]


def mexe(edificio, dif) -> bool:
    """Se o comando pode mudar a posição de uma parede."""
    return any(por_fora(c) for c in edificio.conjuntos_metalicos) and \
        any(e.tipo in ("Pilar", "BarraMetalica", "ConjuntoMetalico", "Pavimento", "LigacaoMetalica") for e in (*dif.criados, *dif.alterados, *dif.apagados))


def _fora_do_lugar(edificio):
    """(barra, os campos da posição que mudam) de cada peça dos fechamentos que não está onde a macro a põe."""
    lista, por_id = do_edificio(edificio), {b.id: b for b in edificio.barras_metalicas}
    for c in edificio.conjuntos_metalicos:
        if c.tipo not in (cj.FECHAMENTO, cj.ABERTURA) or not manda(c, edificio.conjuntos_metalicos):
            continue
        minhas = {k: por_id[i] for k, i in c.barras.items() if i in por_id}
        for chave, campos in posicoes(c, minhas, lista).items():
            b = minhas[chave]
            novos = {k: v for k, v in campos.items() if (abs(getattr(b, k) - v) > IGUAL if isinstance(v, float) else getattr(b, k) != v)}
            if novos:
                yield b, novos


def prever(edificio) -> dict:
    """Id → a barra que `completar_diferenca` vai mudar, já no lugar novo, para quem gera os suportes antes de o comando ser executado. `edificio`: como
    fica com o comando; não muda aqui."""
    return {b.id: replace(copy.deepcopy(b), **novos) for b, novos in _fora_do_lugar(edificio)}


def completar_diferenca(edificio, dif):
    """O edifício já está com `dif` aplicada (`Historico.executar`, dentro do bloco com volta). Trocado o perfil ou o lugar de um pilar ou de uma
    longarina, as peças dos fechamentos encostam de novo, na mesma ação que se desfaz."""
    from estructo.modelo.comandos import Entrada
    if not mexe(edificio, dif):
        return dif
    criadas = {e.id for e in dif.criados}
    alterados = {e.id: e for e in dif.alterados}
    mudou = False
    for b, novos in list(_fora_do_lugar(edificio)):
        mudou = True
        antes = None if b.id in criadas else alterados[b.id].antes if b.id in alterados else copy.deepcopy(b)
        for campo, valor in novos.items():
            setattr(b, campo, valor)
        if antes is not None:
            alterados[b.id] = Entrada(b.id, "BarraMetalica", "", antes=antes, depois=copy.deepcopy(b))
    return replace(dif, alterados=tuple(alterados.values())) if mudou else dif


NO_PLANO_DA_VISTA = 1.0      # m: a parede marcada num plano até aqui do eixo dos pilares é deles


def pelo_plano(edificio, c):
    """AS.9z2: a parede marcada num plano de trabalho fora do eixo dos pilares, como a face deles. Os pontos vão para o eixo, em que as longarinas se
    apoiam, e o plano marcado passa a ser o da face de dentro delas: dá o lado de fora e o afastamento do pilar. No eixo, `c` volta como veio."""
    if c.tipo != cj.FECHAMENTO or len(c.pontos) < 4:
        return c
    a, b, _tb, topo = c.pontos[:4]
    largura = math.dist(a[:2], b[:2])
    if largura < NA_LINHA or abs(a[2] - b[2]) > NA_LINHA:
        return c
    u = _unitario((b[0] - a[0], b[1] - a[1], 0.0))
    n = (-u[1], u[0], 0.0)
    if _escalar(n, c.normal) < 0:
        n = (u[1], -u[0], 0.0)
    pilares, distancias = pilares_do(edificio), []
    for x in (*pilares, *_das_barras(edificio.barras_metalicas)):
        w = (x.eixo[0] - a[0], x.eixo[1] - a[1], 0.0)
        if -NA_LINHA <= _escalar(w, u) <= largura + NA_LINHA and x.z1 > a[2] + NA_LINHA and x.z0 < topo[2] - NA_LINHA:
            distancias.append(_escalar(w, n))
    d = min(distancias, key=abs, default=0.0)
    if not 1e-3 < abs(d) <= NO_PLANO_DA_VISTA:
        return c
    anda = [d * x for x in n]
    if abs(d) <= NA_LINHA:                                   # o plano é o do alinhamento, em que um pilar pode sair até 5 cm: não diz qual é o lado de fora
        return replace(c, pontos=[tuple(q + w for q, w in zip(p, anda)) for p in c.pontos])
    no_eixo = replace(c, pontos=[tuple(q + w for q, w in zip(p, anda)) for p in c.pontos], fora="-" if d > 0 else "+", barras={},
                      parametros={**c.parametros, "encosto": cj.POR_FORA_DO_PILAR, "inverter": False, "afastar": 0.0})
    plano = planos([no_eixo], edificio.barras_metalicas, pilares)[0]
    return replace(no_eixo, barras=c.barras, parametros={**no_eixo.parametros, "afastar": round(max(0.0, abs(d) - plano.face), 4)})
