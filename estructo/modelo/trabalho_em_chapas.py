"""Trabalho em chapas de aço (AS.7, pedido do Eng. Rodrigo de 25/12/2026, «como no Advance Steel»): dividir, juntar, dobrar, chanfrar cantos e
lados, alongar furos e ampliar o contorno. Sem Qt.

A chapa dobrada fica guardada aberta, com as linhas de dobra (`geometria.chapa_dobrada`): o contorno é o do corte, e o comprimento do arco é o da
linha média (D-3272). As medidas daqui estão em m, menos espessura, raio, nariz e furo, em mm. Chapa de macro de ligação muda no painel dela.
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import numpy as np

from estructo.geometria import chapa_dobrada as cd
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.ajuste_de_pecas import RASANTE, _conferir_chapa, _uni
from estructo.modelo.esticadores import ESTICADORES

RAIO_PELA_ESPESSURA = 1.5        # o raio interno sem outro pedido, em espessuras (D-3530)
MESMO_PLANO = 0.001              # m entre as linhas médias de chapas que se juntam
FOLGA_A_FECHAR = 0.003           # m
ATE_A_QUINA = 0.20               # m, do lado da chapa à reta em que os dois planos se encontram
RETO, ARREDONDADO, CONCAVO = "Reto", "Arredondado", "Côncavo"
CANTOS = (RETO, ARREDONDADO, CONCAVO)
POUCO_ALONGADO, MUITO_ALONGADO, POR_MEDIDA, REDONDO = "Pouco alongado", "Muito alongado", "Comprimento", "Redondo"
FUROS = (POUCO_ALONGADO, MUITO_ALONGADO, POR_MEDIDA, REDONDO)
# NBR 8800:2024, Tabela 14: o que o furo pouco alongado passa do diâmetro do parafuso, em mm; acima de 1", 3/8"
A_MAIS = {'3/8"': 4.76, '1/2"': 4.76, '5/8"': 6.35, '3/4"': 6.35, '7/8"': 6.35, '1"': 7.94}
A_MAIS_NOS_GRANDES = 9.525
# AS.7b, a cabeça escareada de catálogo (ASME B18.3): o cone de 82° e o ø de canto vivo de 2·d − 1/16", de 1/2" a 1 1/2" (D-3533)
ANGULO_DO_ESCAREADO, MENOS_NA_BOCA = 82.0, 1.5875
FACE_DA_CABECA = "Da cabeça do parafuso"
FACES_DA_BOCA = (FACE_DA_CABECA, ps.CHANFRO_NA_FRENTE, ps.CHANFRO_ATRAS)


# --- a chapa ------------------------------------------------------------------------------------------------------------
def _chapa(edificio, ident: str) -> ps.ChapaMetalica:
    c = next((c for c in edificio.chapas_metalicas if c.id == ident), None)
    if c is None:
        raise cm.ComandoRecusado("escolha uma chapa de aço")
    macro = lgm.da_peca(edificio, ident)
    if macro is None and c.perfil:
        raise cm.ComandoRecusado(f"{c.nome} é um pedaço de perfil, e não uma chapa")
    if macro is not None:
        raise cm.ComandoRecusado(f"{c.nome} é da ligação {macro.nome}: mude a medida no painel dela")
    escada = next((x for x in edificio.conjuntos_metalicos if ident in x.criadas.values()), None)          # AS.5: refazer a macro desfaria o trabalho
    if escada is not None:
        raise cm.ComandoRecusado(f"{c.nome} é da macro {escada.nome}: mude a medida no painel dela")
    if c.grade or c.barra or c.madeira or c.esticador:
        raise cm.ComandoRecusado(f"{c.nome} é {'uma grade de piso' if c.grade else 'uma prancha de madeira' if c.madeira else 'um esticador' if c.esticador in ESTICADORES else 'uma peça comprada pronta' if c.esticador else 'uma barra chata'}, e não uma chapa")
    return c


def _pronta(c: ps.ChapaMetalica) -> ps.ChapaMetalica:
    c.contorno, *c.aberturas = ([(round(float(x), 9) + 0.0, round(float(y), 9) + 0.0) for x, y in a] for a in (c.contorno, *c.aberturas))
    _conferir_chapa(c)
    return c


def _sem_o_concreto(c: ps.ChapaMetalica, antes: ps.ChapaMetalica) -> bool:
    """AS.11g: com outras dobras, a chapa já não é a bandeja que segura o concreto."""
    if len(c.dobras) != len(antes.dobras):
        c.concreto = 0.0
    return not c.concreto


def _mudar(edificio, antes: ps.ChapaMetalica, depois: ps.ChapaMetalica, texto: str) -> cm.Diferenca:
    campos = {k: getattr(depois, k) for k in ("origem", "u", "v", "contorno", "furos", "posicao", "dobras", "bordas", "oblongos", "escareados", "biseis", "aberturas")
              if getattr(depois, k) != getattr(antes, k)}
    if antes.concreto and _sem_o_concreto(depois, antes):
        campos["concreto"] = 0.0
    if not campos:
        raise cm.ComandoRecusado(f"{antes.nome} já está assim")
    return replace(cm.alterar(edificio, antes.id, **campos), descricao=f"{texto} {antes.nome}")


def _anti_horario(contorno) -> bool:
    return ps._area(contorno) > 0  # noqa: SLF001


def _anel(g) -> list[tuple[float, float]]:
    """O contorno do polígono, anti-horário e sem os vértices que não viram."""
    from shapely.geometry.polygon import orient
    if g.interiors:
        raise cm.ComandoRecusado("sobraria um vazio no meio da chapa")
    p = [np.array(q) for q in orient(g).exterior.coords[:-1]]
    mudou = True
    while mudou and len(p) > 3:
        mudou = False
        for k in range(len(p)):
            a, b = p[k] - p[k - 1], p[(k + 1) % len(p)] - p[k]
            la, lb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
            if min(la, lb) < 1e-7 or abs(float(a[0] * b[1] - a[1] * b[0])) < 1e-7 * max(la, lb) and float(a @ b) > 0:
                p.pop(k)
                mudou = True
                break
    return [tuple(map(float, q)) for q in p]


def _bordas_no(contorno, novo, bordas, desvio: float = 0.0) -> list[tuple]:
    """Os chanfros de solda nos lados do contorno novo que ficaram na mesma reta; `desvio`: o que o contorno cresceu para fora."""
    saida = []
    for k, (p, q) in enumerate(zip(novo, (*novo[1:], novo[0]))):
        p, q = np.array(p), np.array(q)
        d = q - p
        L = float(np.linalg.norm(d))
        fora = np.array([d[1], -d[0]]) / L * (1.0 if _anti_horario(novo) else -1.0)
        for lado, *resto in bordas:
            a, b = np.array(contorno[lado]), np.array(contorno[(lado + 1) % len(contorno)])
            e, M = (b - a) / np.linalg.norm(b - a), float(np.linalg.norm(b - a))
            n = np.array([-e[1], e[0]])
            s, t = float((p - desvio * fora - a) @ e), float((q - desvio * fora - a) @ e)
            if max(abs(float((x - desvio * fora - a) @ n)) for x in (p, q)) < 1e-6 and min(max(s, t), M) - max(min(s, t), 0.0) > 0.5 * L:
                saida.append((k, *resto))
                break
    return saida


# --- a linha no plano da chapa ------------------------------------------------------------------------------------------
def linha_por_pontos(c: ps.ChapaMetalica, a, b, olhar=None) -> tuple[tuple[float, float], tuple[float, float]]:
    """A reta em que o plano que passa pelos dois pontos, na direção `olhar`, corta o plano da chapa; sem ela, na perpendicular à chapa."""
    a, b, n = np.array(a, float), np.array(b, float), np.array(c.normal, float)
    d = np.array(olhar if olhar is not None else n, float)
    corte = np.cross(b - a, d)
    if float(np.linalg.norm(corte)) < 1e-6 * max(1.0, float(np.linalg.norm(b - a))):
        raise cm.ComandoRecusado("os dois pontos não dão uma linha nesta vista")
    return _linha(c, a, corte)


def linha_do_plano(c: ps.ChapaMetalica, plano) -> tuple[tuple[float, float], tuple[float, float]]:
    return _linha(c, np.array(plano.origem, float), np.array(plano.normal, float))


def linha_paralela(c: ps.ChapaMetalica, lado: int, distancia: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """A paralela a um lado do contorno, para dentro da chapa aberta (m)."""
    a, b = (np.array(c.contorno[k % len(c.contorno)]) for k in (lado, lado + 1))
    e = _uni(b - a)
    dentro = np.array([-e[1], e[0]]) * (1.0 if _anti_horario(c.contorno) else -1.0)
    return tuple((a + distancia * dentro).tolist()), tuple((b + distancia * dentro).tolist())


def _linha(c, ponto, normal) -> tuple:
    normal = _uni(normal)
    k = np.array([float(normal @ np.array(c.u)), float(normal @ np.array(c.v))])
    if float(np.linalg.norm(k)) < RASANTE:
        raise cm.ComandoRecusado(f"o plano do corte corre ao longo de {c.nome}")
    onde = float((np.array(ponto) - np.array(c.origem)) @ normal) / float(k @ k)
    p, e = onde * k, np.array([-k[1], k[0]]) / float(np.linalg.norm(k))
    # os dois pontos dentro da caixa da chapa, para a linha dizer de que trecho se fala
    s = [float((np.array(q) - p) @ e) for q in c.contorno]
    return tuple((p + min(s) * e).tolist()), tuple((p + max(s) * e).tolist())


# --- dividir ------------------------------------------------------------------------------------------------------------
def dividir(edificio, ids, linha_em, folga: float = 0.0, puladas: list | None = None) -> cm.Diferenca:
    """Corta as chapas; `linha_em(chapa)` dá a reta, em coordenadas dela. A parte maior fica com o nome; as outras ganham nomes novos. A solda
    acompanha as partes que continuam encostadas na outra peça."""
    entradas, criadas, apagadas, motivos, novos = [], [], [], [], set()
    soldas = _Soldas(edificio)
    for i in dict.fromkeys(ids):
        try:
            c = _chapa(edificio, i)
            partes = _partes(c, linha_em(c), folga)
        except cm.ComandoRecusado as recusa:
            motivos.append(str(recusa))
            continue
        for p in partes[1:]:
            p.id, p.nome, p.revisao = cm.el._novo_id(), _nome_livre(edificio, novos), 0  # noqa: SLF001
            novos.add(p.nome)
        entradas += _mudar(edificio, c, partes[0], "Dividir").alterados
        criadas += partes[1:]
        soldas.dividir(c, partes)
    if puladas is not None:
        puladas += motivos
    if not entradas:
        raise cm.ComandoRecusado(motivos[0] if motivos else "escolha as chapas a dividir")
    return _diferenca(edificio, f"Dividir {len(entradas)} chapa(s)", entradas, criadas, apagadas, soldas)


def _nome_livre(edificio, ja) -> str:
    usados, k = {x.nome for x in edificio.chapas_metalicas} | ja, 1
    while f"C{k}" in usados:
        k += 1
    return f"C{k}"


def _diferenca(edificio, texto: str, alteradas, criadas, apagadas, soldas) -> cm.Diferenca:
    base = len(edificio.chapas_metalicas)
    novas, mudadas, mortas = soldas.entradas()
    return cm.Diferenca(texto, edificio.id, (*(cm.Entrada(c.id, "ChapaMetalica", "", base + k, c) for k, c in enumerate(criadas)), *novas),
                        (*alteradas, *mudadas), (*apagadas, *mortas))


def _partes(c: ps.ChapaMetalica, linha, folga: float) -> list[ps.ChapaMetalica]:
    from shapely.geometry import LineString, Polygon
    from shapely.ops import split
    a, b = (np.array(p, float) for p in linha)
    e = _uni(b - a)
    reta = LineString([a - 100.0 * e, b + 100.0 * e])
    inteira = Polygon(c.contorno, c.aberturas)
    corte = inteira.difference(reta.buffer(folga / 2, cap_style="flat")) if folga > 0 else split(inteira, reta)
    pecas = sorted((g for g in corte.geoms if g.area > 1e-8), key=lambda g: -g.area) if hasattr(corte, "geoms") else []
    if len(pecas) < 2:
        raise cm.ComandoRecusado(f"a linha não corta {c.nome}")
    furos = [*((f, ps._disco(f)) for f in c.furos), *((f, ps._disco(f)) for f in c.escareados),  # noqa: SLF001
             *((o, Polygon(cd.oblongo(*o))) for o in c.oblongos)]  # noqa: SLF001
    for f, g in furos:
        if not any(p.contains(g) for p in pecas):
            raise cm.ComandoRecusado(f"a linha passa por um furo de {c.nome}")
    aberta = cd.aberta(c)
    saida = []
    for g in pecas:
        p = copy.deepcopy(c)
        p.contorno, p.aberturas = _anel(Polygon(g.exterior)), [_anel(Polygon(a)) for a in g.interiors]
        p.furos = [f for f in c.furos if g.contains(ps._disco(f))]  # noqa: SLF001
        p.oblongos = [f for f in c.oblongos if g.contains(Polygon(cd.oblongo(*f)))]
        p.escareados = [f for f in c.escareados if g.contains(ps._disco(f))]  # noqa: SLF001
        p.bordas, p.biseis = (_bordas_no(c.contorno, p.contorno, x) for x in (c.bordas, c.biseis))
        p.dobras = []
        for faixa, dobra in zip(aberta.faixas, c.dobras):
            pedaco = g.intersection(LineString(faixa.corda))
            if g.intersection(faixa.poligono).area > cd.AREA_NULA and pedaco.is_empty:
                raise cm.ComandoRecusado(f"a linha corre em cima de uma dobra de {c.nome}")
            for q in getattr(pedaco, "geoms", [pedaco]):
                if q.length > cd.PERTO:
                    p0, p1 = sorted(q.coords, key=lambda x: float(np.array(x) @ faixa.e))[:: len(q.coords) - 1]
                    p.dobras.append((*map(float, p0), *map(float, p1), *dobra[4:]))
        if c.dobras:
            _assentar(c, p)
        _sem_o_concreto(p, c)
        saida.append(_pronta(p))
    return saida


def _assentar(antiga: ps.ChapaMetalica, nova: ps.ChapaMetalica) -> None:
    """O plano da chapa passa a ser o da parte que ficou parada na nova: as peças continuam onde estavam."""
    _conferir_chapa(nova)
    a = cd.aberta(nova)
    m = a.planas[a.fixa].representative_point()
    R, o = cd.no_edificio(antiga, *cd.aberta(antiga).quadro_em(m.x, m.y))
    nova.origem, nova.u, nova.v = (tuple(round(float(x), 12) + 0.0 for x in w) for w in (o, R[:, 0], R[:, 1]))


class _Soldas:
    """As soldas do edifício enquanto as chapas se dividem ou se juntam."""

    def __init__(self, edificio) -> None:
        self.e = edificio
        self.antes = {s.id: s for s in edificio.soldas_metalicas}
        self.agora = {i: copy.deepcopy(s) for i, s in self.antes.items()}
        self.partes: dict[str, list] = {}

    def _corpo(self, i: str) -> list:
        from estructo.geometria import pecas_de_aco as pa
        return self.partes[i] if i in self.partes else pa.prismas(self.e, {i})

    def _tocam(self, partes, outra: str) -> list[str]:
        from estructo.geometria import pecas_de_aco as pa
        corpo = self._corpo(outra)
        return [p.id for p in partes if corpo and pa.folga(self._corpo(p.id), corpo) <= pa.CONTATO] or [partes[0].id]

    def dividir(self, c, partes) -> None:
        from estructo.geometria import pecas_de_aco as pa
        self.partes.update((p.id, pa.trechos_da_chapa(p)) for p in partes)
        for s in list(self.agora.values()):
            if c.id in s.secundarias:
                k = s.secundarias.index(c.id)
                s.secundarias[k:k + 1] = self._tocam(partes, s.principal)
            elif s.principal == c.id:
                grupos: dict[str, list[str]] = {}
                for i in s.secundarias:
                    grupos.setdefault(self._tocam(partes, i)[0], []).append(i)
                for n, (dona, secundarias) in enumerate(grupos.items()):
                    if n:
                        s = replace(s, id=cm.el._novo_id(), nome=self._nome(), revisao=0)  # noqa: SLF001
                        self.agora[s.id] = s
                    s.principal, s.secundarias = dona, secundarias

    def _nome(self) -> str:
        usados, k = {s.nome for s in self.agora.values()}, 1
        while f"S{k}" in usados:
            k += 1
        return f"S{k}"

    def juntar(self, fica: str, saem) -> None:
        pares = set()
        for s in list(self.agora.values()):
            s.principal = fica if s.principal in saem else s.principal
            s.secundarias = [i for i in dict.fromkeys(fica if i in saem else i for i in s.secundarias)
                             if i != s.principal and frozenset((i, s.principal)) not in pares]
            pares |= {frozenset((i, s.principal)) for i in s.secundarias if fica in (i, s.principal)}
            if not s.secundarias:
                del self.agora[s.id]

    def entradas(self) -> tuple[list, list, list]:
        ordem = {s.id: k for k, s in enumerate(self.e.soldas_metalicas)}
        novas = [s for i, s in self.agora.items() if i not in self.antes]
        return ([cm.Entrada(s.id, "SoldaMetalica", "", len(ordem) + k, s) for k, s in enumerate(novas)],
                [cm.Entrada(i, "SoldaMetalica", "", antes=copy.deepcopy(self.antes[i]), depois=s) for i, s in self.agora.items()
                 if i in self.antes and s != self.antes[i]],
                [cm.Entrada(i, "SoldaMetalica", "", ordem[i], s) for i, s in self.antes.items() if i not in self.agora])


# --- juntar -------------------------------------------------------------------------------------------------------------
def juntar(edificio, ids, raio: float | None = None) -> cm.Diferenca:
    """As chapas viram uma só, que fica com o nome, o plano e a frente da primeira. No mesmo plano, encostadas ou com até 3 mm de folga, somam o
    contorno; em ângulo, viram uma chapa dobrada na quina dos dois planos."""
    ids = list(dict.fromkeys(ids))
    if len(ids) < 2:
        raise cm.ComandoRecusado("escolha duas ou mais chapas")
    antes = _chapa(edificio, ids[0])
    c, faltam = copy.deepcopy(antes), [_chapa(edificio, i) for i in ids[1:]]
    for b in faltam:
        if abs(b.espessura - c.espessura) > 0.01 or b.aco != c.aco:
            raise cm.ComandoRecusado(f"{antes.nome} e {b.nome} têm espessura ou aço diferente")
    # a ordem dos cliques não importa: quem ainda não encosta espera a vizinha entrar
    while faltam:
        motivo = None
        for b in faltam:
            try:
                c = _com(c, b, raio)
            except cm.ComandoRecusado as recusa:
                motivo = motivo or recusa
                continue
            faltam.remove(b)
            break
        else:
            raise motivo
    ordem = {x.id: (k, x) for k, x in enumerate(edificio.chapas_metalicas)}
    soldas = _Soldas(edificio)
    soldas.juntar(ids[0], set(ids[1:]))
    return _diferenca(edificio, f"Juntar {len(ids)} chapas", _mudar(edificio, antes, c, "Juntar").alterados, [],
                      [cm.Entrada(i, "ChapaMetalica", "", *ordem[i]) for i in ids[1:]], soldas)


def _com(a: ps.ChapaMetalica, b: ps.ChapaMetalica, raio) -> ps.ChapaMetalica:
    na, nb = np.array(a.normal), np.array(b.normal)
    ma, mb = (np.array(c.origem) + sum(c.faixa) / 2 * n for c, n in ((a, na), (b, nb)))
    if float(np.linalg.norm(np.cross(na, nb))) > math.sin(math.radians(0.5)):
        return _em_angulo(a, b, na, nb, ma, mb, raio)
    if abs(float((mb - ma) @ na)) > MESMO_PLANO:
        raise cm.ComandoRecusado(f"{a.nome} e {b.nome} são paralelas, mas não estão no mesmo plano")
    if b.dobras:
        raise cm.ComandoRecusado(f"{b.nome} já é dobrada: escolha-a primeiro")
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    dela = _no_plano_de(a, b, lambda p: p)
    meio = FOLGA_A_FECHAR / 2 + 1e-6
    # só a folga se fecha: os recortes das duas chapas ficam como são
    A, B = Polygon(a.contorno), Polygon(dela.contorno)
    ponte = unary_union([A, B]).buffer(meio, join_style="mitre").buffer(-meio, join_style="mitre").intersection(
        A.buffer(2 * meio, join_style="mitre")).intersection(B.buffer(2 * meio, join_style="mitre")).difference(unary_union([A, B]))
    ponte = unary_union([g for g in getattr(ponte, "geoms", [ponte]) if g.distance(A) < 1e-7 and g.distance(B) < 1e-7])
    junta = unary_union([A, B, ponte.buffer(1e-7, join_style="mitre")]) if not ponte.is_empty else unary_union([A.buffer(1e-7, join_style="mitre"), B])
    if junta.geom_type != "Polygon" or min(A.buffer(1e-6).intersection(B.buffer(2 * meio)).length, 1.0) < 0.01:
        raise cm.ComandoRecusado(f"{a.nome} e {b.nome} não se encostam")
    if A.intersection(B).area > 0.5 * min(A.area, B.area):
        raise cm.ComandoRecusado(f"{a.nome} e {b.nome} estão uma em cima da outra")
    contorno = _colado(_anel(junta.simplify(2e-7)), [*a.contorno, *dela.contorno])
    return _somar(a, dela, contorno)


def _colado(contorno, vertices) -> list[tuple[float, float]]:
    """Os vértices que já existiam voltam à medida exata deles."""
    saida = []
    for p in contorno:
        q = min(vertices, key=lambda v: math.dist(v, p))
        saida.append(tuple(map(float, q)) if math.dist(p, q) < 1e-6 else p)
    return saida


def _somar(a, dela, contorno) -> ps.ChapaMetalica:
    if dela.biseis:
        raise cm.ComandoRecusado("a chapa com a borda em bisel não se junta a outra")
    c = copy.deepcopy(a)
    c.contorno, c.biseis = contorno, _bordas_no(a.contorno, contorno, a.biseis)
    c.furos, c.oblongos = [*a.furos, *dela.furos], [*a.oblongos, *dela.oblongos]
    c.escareados, c.aberturas = [*a.escareados, *dela.escareados], [*a.aberturas, *dela.aberturas]
    c.dobras = [*a.dobras, *dela.dobras]
    _sem_o_concreto(c, a)
    c.bordas = list({k: (k, *r) for k, *r in (*_bordas_no(dela.contorno, contorno, dela.bordas), *_bordas_no(a.contorno, contorno, a.bordas))}.values())
    return _pronta(c)


def _no_plano_de(a, b, levar) -> ps.ChapaMetalica:
    """`b` com o contorno, os furos e os chanfros nas coordenadas de `a`; `levar`: do ponto do edifício ao do plano em que ela está desenhada."""
    zb = sum(b.faixa) / 2

    def em(x, y) -> tuple[float, float]:
        return a.no_plano(levar(np.array(b.ponto(x, y, zb))))[:2]
    o, x1, y1 = (np.array(em(*p)) for p in ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)))
    giro, mao = math.degrees(math.atan2(*(x1 - o)[::-1])), float(np.cross([*(x1 - o), 0.0], [*(y1 - o), 0.0])[2])
    c = copy.deepcopy(b)
    c.contorno, c.aberturas = [em(*p) for p in b.contorno], [[em(*p) for p in x] for x in b.aberturas]
    c.furos = [(*em(x, y), d) for x, y, d in b.furos]
    c.oblongos = [(*em(x, y), w, k, round((giro + mao * g) % 180.0, 6)) for x, y, w, k, g in b.oblongos]
    c.escareados = [(*em(x, y), *resto) for x, y, *resto in b.escareados]
    if mao < 0:
        ps.virar(c)
    return c


def _em_angulo(a, b, na, nb, ma, mb, raio) -> ps.ChapaMetalica:
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    if b.dobras:
        raise cm.ComandoRecusado(f"{b.nome} já é dobrada: escolha-a primeiro")
    raio = _raio(a, raio)
    # a quina: a reta comum aos dois planos médios
    e = _uni(np.cross(na, nb))
    ponto = np.linalg.solve(np.array([na, nb, e]), [float(na @ ma), float(nb @ mb), float(e @ ma)])
    za, zb = sum(a.faixa) / 2, sum(b.faixa) / 2

    def lado_da_quina(c, z) -> tuple[int, float, np.ndarray]:
        """(o lado paralelo à quina, a distância dele a ela, a direção da chapa para a quina)."""
        melhor = None
        area = 1.0 if _anti_horario(c.contorno) else -1.0
        for k, (p, q) in enumerate(zip(c.contorno, (*c.contorno[1:], c.contorno[0]))):
            P, Q = (np.array(c.origem) + x * np.array(c.u) + y * np.array(c.v) + z * np.array(c.normal) for x, y in (p, q))
            L = float(np.linalg.norm(Q - P))
            if L < 1e-6 or abs(float((Q - P) @ e)) / L < math.cos(math.radians(0.5)):
                continue
            fora = area * ((q[1] - p[1]) * np.array(c.u) - (q[0] - p[0]) * np.array(c.v)) / L
            d = float((ponto - P) @ fora)
            if abs(d) < ATE_A_QUINA and (melhor is None or abs(d) < abs(melhor[1])):
                melhor = (k, d, fora)
        if melhor is None:
            raise cm.ComandoRecusado(f"{a.nome} e {b.nome} estão em ângulo, mas não têm um lado junto da quina das duas")
        return melhor
    (ka, da, fa), (kb, db, fb) = lado_da_quina(a, za), lado_da_quina(b, zb)
    para_b = -fb                                             # da quina para dentro de b
    teta = math.acos(max(-1.0, min(1.0, float(fa @ para_b))))
    if teta > math.radians(150.0):
        raise cm.ComandoRecusado("o ângulo entre as chapas é fechado demais para uma dobra")
    sinal = math.copysign(1.0, float(para_b @ na))
    medio = raio / 1000.0 + a.espessura / 2000.0
    recuo, arco = medio * math.tan(teta / 2), medio * teta
    A, B = copy.deepcopy(a), copy.deepcopy(b)
    A.contorno, B.contorno = mover_lado(a.contorno, ka, da - recuo), mover_lado(b.contorno, kb, db - recuo)

    def abrir(P) -> np.ndarray:
        """Da chapa b, no espaço, ao plano de a, com o arco esticado."""
        d = P - ponto
        return ponto + float(d @ e) * e + (float(d @ para_b) - 2 * recuo + arco) * fa
    dela = _no_plano_de(a, B, abrir)
    p, q = (np.array(A.contorno[k % len(A.contorno)]) for k in (ka, ka + 1))
    r, s = (np.array(dela.contorno[k % len(dela.contorno)]) for k in (kb, kb + 1))
    w = _uni(q - p)
    (p0, p1), (r0, r1) = (sorted(float((x - p) @ w) for x in par) for par in ((p, q), (r, s)))
    s0, s1 = max(p0, r0), min(p1, r1)
    if s1 - s0 < ps.LADO_MINIMO:
        raise cm.ComandoRecusado(f"{a.nome} e {b.nome} não ficam uma na frente da outra na quina")
    f2 = np.array([float(fa @ np.array(a.u)), float(fa @ np.array(a.v))])
    um = 1e-7                                                # a faixa entra um nada nas duas, para a união ser uma peça só
    tira = Polygon([tuple(p + x * w + y * f2) for x, y in ((s0, -um), (s1, -um), (s1, arco + um), (s0, arco + um))])
    junta = unary_union([Polygon(A.contorno), tira, Polygon(dela.contorno)])
    if junta.geom_type != "Polygon":
        raise cm.ComandoRecusado(f"{a.nome} e {b.nome} não se encostam")
    contorno = _colado(_anel(junta), [*A.contorno, *dela.contorno, *(tuple(p + x * w + y * f2) for x in (s0, s1) for y in (0.0, arco))])
    linha = [p + x * w + arco / 2 * f2 for x in (s0, s1)]
    # o lado que dobra é o esquerdo da linha
    if float(np.array([-w[1], w[0]]) @ f2) < 0:
        linha.reverse()
    A.bordas = [x for x in a.bordas if x[0] != ka]
    dela.bordas = [x for x in dela.bordas if x[0] != kb]
    A.dobras = [*a.dobras, _dobra(*linha, sinal * math.degrees(teta), raio)]
    return _somar(A, dela, contorno)


def mover_lado(contorno, lado: int, distancia: float) -> list[tuple[float, float]]:
    """O contorno com um lado levado para fora (m); os vizinhos correm na própria reta, e no que quase não sai do lado, no esquadro dele."""
    if abs(distancia) < 1e-12:
        return list(contorno)
    n, p = len(contorno), [np.array(q, float) for q in contorno]
    a, b = p[lado % n], p[(lado + 1) % n]
    fora = _uni(np.array([b[1] - a[1], a[0] - b[0]])) * (1.0 if _anti_horario(contorno) else -1.0)
    novos = list(contorno)
    for k, fixo in ((lado % n, p[(lado - 1) % n]), ((lado + 1) % n, p[(lado + 2) % n])):
        d = p[k] - fixo
        reta = _uni(d) if float(np.linalg.norm(d)) > 1e-9 else fora
        inclina = float(reta @ fora)
        if inclina < 0.2:
            reta, inclina = fora, 1.0
        elif -distancia >= float(d @ fora) - 1e-9:
            raise cm.ComandoRecusado("o lado passaria do vizinho dele")
        novos[k] = tuple((p[k] + distancia / inclina * reta).tolist())
    return novos


# --- dobrar -------------------------------------------------------------------------------------------------------------
def _raio(c, raio) -> float:
    return round(RAIO_PELA_ESPESSURA * c.espessura, 1) if raio is None else float(raio)


def _dobra(p, q, angulo: float, raio: float) -> tuple:
    return (*(round(float(x), 9) + 0.0 for x in (*p, *q)), round(float(angulo), 6), float(raio))


def dobrar(edificio, ident: str, linha, angulo: float, raio: float | None = None, outro_lado: bool = False) -> cm.Diferenca:
    """Dobra a chapa na linha. `angulo` (°): positivo para a frente. O lado menor sai do plano; com `outro_lado`, o maior. Na chapa já dobrada, a
    parte parada continua parada."""
    antes = _chapa(edificio, ident)
    raio = _raio(antes, raio)
    p, q = linha
    opcoes, motivo = [], None
    parada = None
    if antes.dobras:
        a = cd.aberta(antes)
        parada = a.planas[a.fixa].representative_point()
    for x, y in ((p, q), (q, p)):
        c = copy.deepcopy(antes)
        c.dobras = [*c.dobras, _dobra(x, y, angulo, raio)]
        try:
            _pronta(c)
            a = cd.aberta(c)
            fixa = a.planas[a.fixa]
            opcoes.append((fixa.area, c, parada is None or fixa.distance(parada) < 1e-6))
        except cm.ComandoRecusado as recusa:
            motivo = recusa
    if not opcoes:
        raise motivo
    certas = [x for x in opcoes if x[2]]
    if not certas:                                           # a linha passa pelo meio da parte parada: ela vai para um dos lados
        certas = opcoes
    escolhida = (min if outro_lado and len(certas) > 1 else max)(certas, key=lambda x: x[0])[1]
    return _mudar(edificio, antes, escolhida, "Dobrar")


def criar_aba(edificio, ident: str, lado: int, altura: float, angulo: float = 90.0, raio: float | None = None, recuo: float = 0.0,
              por_dentro: bool = False, perto=None) -> cm.Diferenca:
    """Uma aba dobrada no lado da chapa. `altura` (m): por fora, da face de fora da chapa até a ponta (D-3531). `recuo`: em cada ponta do lado.
    `por_dentro`: a medida da chapa por fora não muda; sem isso, a dobra começa na borda dela. Na chapa já dobrada, a aba fica na parte plana mais
    perto de `perto` (x, y); sem ele, na que tem mais lado."""
    antes = _chapa(edificio, ident)
    c, raio = copy.deepcopy(antes), _raio(antes, raio)
    teta, t = math.radians(abs(angulo)), antes.espessura / 1000.0
    if not math.radians(1.0) <= teta <= math.radians(150.0):
        raise cm.ComandoRecusado("o ângulo da dobra vai de 1° a 150°")
    quina = (raio / 1000.0 + t) * math.tan(teta / 2)         # do fim do trecho plano ao encontro das faces de fora
    arco, reta = (raio / 1000.0 + t / 2) * teta, altura - quina
    if reta < cd.ABA_MINIMA:
        raise cm.ComandoRecusado(f"a aba precisa passar de {math.ceil(1000 * (quina + cd.ABA_MINIMA))} mm com este raio")
    if not _anti_horario(c.contorno):
        n = len(c.contorno)
        c.contorno, lado = c.contorno[::-1], (n - 2 - lado) % n
        c.bordas = [((n - 2 - k) % n, *r) for k, *r in c.bordas]
    lado %= len(c.contorno)
    if por_dentro:
        c.contorno = mover_lado(c.contorno, lado, -quina)
    a, b = _na_parte_plana(c, lado, perto)
    e = _uni(b - a)
    fora = np.array([e[1], -e[0]])
    if float(np.linalg.norm(b - a)) - 2 * recuo < ps.LADO_MINIMO:
        raise cm.ComandoRecusado("o recuo come o lado inteiro")
    p, q = a + recuo * e, b - recuo * e
    novos = [tuple(p), tuple(p + (arco + reta) * fora), tuple(q + (arco + reta) * fora), tuple(q)]
    antigo = list(c.contorno)
    c.contorno = [*antigo[:lado + 1], *novos, *antigo[lado + 1:]]
    c.contorno = _anel_exato(c.contorno)
    c.bordas = _bordas_no(antigo, c.contorno, [x for x in c.bordas if x[0] != lado])
    # a linha corre ao contrário do lado, para a aba ficar à esquerda
    c.dobras = [*c.dobras, _dobra(q + arco / 2 * fora, p + arco / 2 * fora, angulo, raio)]
    return _mudar(edificio, antes, _pronta(c), "Aba em")


def _na_parte_plana(c, lado: int, perto) -> tuple[np.ndarray, np.ndarray]:
    """As pontas do lado, sem o que dele está noutra parte da chapa dobrada: uma aba não atravessa outra dobra."""
    from shapely.geometry import LineString, Point
    a, b = np.array(c.contorno[lado]), np.array(c.contorno[(lado + 1) % len(c.contorno)])
    if not c.dobras:
        return a, b
    e, trechos = _uni(b - a), []
    for g in cd.aberta(c).planas:
        s = [float((np.array(p) - a) @ e) for p in g.exterior.coords if abs(float(np.array([-e[1], e[0]]) @ (np.array(p) - a))) < 1e-6]
        s = [min(max(x, 0.0), float((b - a) @ e)) for x in s]
        if s and max(s) - min(s) > 1e-6:
            trechos.append((a + min(s) * e, a + max(s) * e))
    if not trechos:
        raise cm.ComandoRecusado("este lado está inteiro numa dobra")
    if perto is None:
        return max(trechos, key=lambda t: float(np.linalg.norm(t[1] - t[0])))
    return min(trechos, key=lambda t: LineString(t).distance(Point(perto)))


def _anel_exato(contorno) -> list[tuple[float, float]]:
    from shapely.geometry import Polygon
    g = Polygon(contorno)
    if not g.is_valid:
        raise cm.ComandoRecusado("a aba bate em outra parte da chapa aberta: aumente o recuo")
    return _anel(g)


def desdobrar(edificio, ids) -> cm.Diferenca:
    """Tira as dobras; a chapa volta a ser plana, com o contorno aberto."""
    alterados = []
    for i in dict.fromkeys(ids):
        antes = _chapa(edificio, i)
        if antes.dobras:
            c = copy.deepcopy(antes)
            c.dobras = []
            alterados += _mudar(edificio, antes, _pronta(c), "Desdobrar").alterados
    if not alterados:
        raise cm.ComandoRecusado("nenhuma das chapas escolhidas tem dobra")
    return cm.Diferenca(f"Desdobrar {len(alterados)} chapa(s)", edificio.id, alterados=tuple(alterados))


# --- contorno e cantos --------------------------------------------------------------------------------------------------
def ampliar(edificio, ids, distancia: float, puladas: list | None = None) -> cm.Diferenca:
    """O contorno inteiro para fora (m; negativo encolhe). Os furos e as linhas de dobra ficam onde estão."""
    from shapely.geometry import Polygon

    def fazer(c):
        g = Polygon(c.contorno).buffer(distancia, join_style="mitre", mitre_limit=20.0)
        if g.geom_type != "Polygon" or g.area < 1e-6:
            raise cm.ComandoRecusado(f"{c.nome} não tem largura para encolher tanto")
        antigo, c.contorno = c.contorno, _anel(g)
        c.bordas, c.biseis = (_bordas_no(antigo, c.contorno, x, distancia) for x in (c.bordas, c.biseis))
    if not distancia:
        raise cm.ComandoRecusado("diga quanto o contorno anda")
    return _em_cada(edificio, ids, fazer, "Ampliar" if distancia > 0 else "Encolher", puladas)


def _em_cada(edificio, ids, fazer, texto: str, puladas) -> cm.Diferenca:
    alterados, motivos = [], []
    for i in dict.fromkeys(ids):
        try:
            antes = _chapa(edificio, i)
            c = copy.deepcopy(antes)
            fazer(c)
            alterados += _mudar(edificio, antes, _pronta(c), texto).alterados
        except cm.ComandoRecusado as recusa:
            motivos.append(str(recusa))
    if puladas is not None:
        puladas += motivos
    if not alterados:
        raise cm.ComandoRecusado(motivos[0] if motivos else "escolha as chapas")
    return cm.Diferenca(f"{texto} {len(alterados)} chapa(s)", edificio.id, alterados=tuple(alterados))


def chanfrar_cantos(edificio, ids, tipo: str, medida: float, outra: float | None = None, cantos: dict | None = None,
                    puladas: list | None = None) -> cm.Diferenca:
    """Corta os cantos salientes da chapa. `medida` (m): no reto, ao longo do lado que chega ao canto, e `outra` no que sai dele; nos outros, o
    raio. `cantos`: id → números dos vértices; sem ele, todos."""
    if tipo not in CANTOS:
        raise cm.ComandoRecusado(f"canto: use {', '.join(CANTOS)}")
    if medida <= 0 or outra is not None and outra <= 0:
        raise cm.ComandoRecusado("a medida do chanfro precisa ser maior que zero")

    def fazer(c):
        antigo, sinal = list(c.contorno), 1.0 if _anti_horario(c.contorno) else -1.0
        n, p = len(antigo), [np.array(q) for q in antigo]
        quais = (cantos or {}).get(c.id)
        novo, gasto = [], [0.0] * n                          # o que se corta de cada lado
        feitos = 0
        for k in range(n):
            antes, depois = p[k] - p[k - 1], p[(k + 1) % n] - p[k]
            la, lb = float(np.linalg.norm(antes)), float(np.linalg.norm(depois))
            giro = sinal * math.atan2(antes[0] * depois[1] - antes[1] * depois[0], float(antes @ depois))
            if quais is not None and k not in quais or giro < math.radians(20.0):
                if quais is not None and k in quais:
                    raise cm.ComandoRecusado(f"esse canto de {c.nome} não é saliente")
                novo.append(antigo[k])
                continue
            x, y = (medida, medida if outra is None else outra) if tipo == RETO else (medida,) * 2
            if tipo == ARREDONDADO:
                x = y = medida * math.tan(giro / 2)
            gasto[k - 1] += x
            gasto[k] += y
            if gasto[k - 1] > la + 1e-9 or gasto[k] > lb + 1e-9:
                raise cm.ComandoRecusado(f"o chanfro não cabe no lado de {c.nome}")
            a, b = p[k] - x * antes / la, p[k] + y * depois / lb
            feitos += 1
            if tipo == RETO:
                novo += [tuple(a), tuple(b)]
                continue
            if tipo == ARREDONDADO:
                dentro = sinal * np.array([-antes[1], antes[0]]) / la
                centro = a + medida * dentro
            else:
                centro = p[k]
            novo += _arco(centro, medida, a, b)
        if gasto[-1] > float(np.linalg.norm(p[0] - p[-1])) + 1e-9:
            raise cm.ComandoRecusado(f"o chanfro não cabe no lado de {c.nome}")
        if not feitos:
            raise cm.ComandoRecusado(f"{c.nome} não tem canto saliente")
        novo = [q for k, q in enumerate(novo) if math.dist(q, novo[k - 1]) > 1e-7]
        c.contorno = [tuple(map(float, q)) for q in novo]
        c.bordas, c.biseis = (_bordas_no(antigo, c.contorno, x) for x in (c.bordas, c.biseis))
    return _em_cada(edificio, ids, fazer, "Chanfrar canto de", puladas)


def _arco(centro, raio: float, a, b) -> list[tuple[float, float]]:
    """De a até b em volta do centro, pelo caminho curto."""
    g0, g1 = (math.atan2(*(np.array(p) - centro)[::-1]) for p in (a, b))
    d = math.remainder(g1 - g0, 2 * math.pi)
    n = max(3, math.ceil(abs(d) / math.radians(10.0) - 1e-9))
    return [tuple(a), *((float(centro[0] + raio * math.cos(g0 + d * k / n)), float(centro[1] + raio * math.sin(g0 + d * k / n))) for k in range(1, n)), tuple(b)]


def chanfrar_lados(edificio, ids, angulo: float = 45.0, nariz: float = 2.0, face: str = ps.CHANFRO_NA_FRENTE, lados: dict | None = None, tirar: bool = False,
                   puladas: list | None = None) -> cm.Diferenca:
    """O chanfro de solda dos lados: `angulo` (°) a partir do corte em esquadro, `nariz` (mm) que fica sem chanfro. `lados`: id → números; sem ele,
    todos. O lado que já tem chanfro troca o dele."""
    if face not in ps.FACES_DO_CHANFRO:
        raise cm.ComandoRecusado(f"face: use {', '.join(ps.FACES_DO_CHANFRO)}")

    def fazer(c):
        quais = (lados or {}).get(c.id, range(len(c.contorno)))
        c.bordas = [x for x in c.bordas if x[0] not in quais]
        if not tirar:
            if nariz >= c.espessura:
                raise cm.ComandoRecusado(f"o nariz não cabe na espessura de {c.nome}")
            c.bordas = sorted([*c.bordas, *((int(k), float(angulo), float(nariz), face) for k in quais)])
    return _em_cada(edificio, ids, fazer, "Tirar o chanfro de" if tirar else "Chanfrar", puladas)


# --- furos --------------------------------------------------------------------------------------------------------------
def alongar_furos(edificio, ids, tipo: str = POUCO_ALONGADO, angulo: float = 0.0, comprimento: float = 0.0, perto: dict | None = None,
                  puladas: list | None = None) -> cm.Diferenca:
    """Troca os furos redondos por oblongos com o mesmo centro e a mesma largura. `angulo` (°) a partir do eixo x da chapa; `comprimento` (mm)
    total, em «Comprimento». `perto`: id → [(x, y), ...] da chapa aberta, para mudar só os furos mais próximos deles. «Redondo» volta atrás.
    AS.7c: no perfil e na chapa de ligação, 0° ao longo da peça ou 90° atravessado, em todos os furos do grupo de parafusos (D-3535)."""
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.geometria.pecas_de_aco import furos_da_chapa
    if tipo not in FUROS:
        raise cm.ComandoRecusado(f"furo: use {', '.join(FUROS)}")
    nome_do_furo = {round(furo, 2): (nome, d) for nome, (d, furo, _r) in PARAFUSOS.items()}

    def total_de(d: float, quem: str) -> float:
        total = comprimento
        if tipo != POR_MEDIDA:
            if round(d, 2) not in nome_do_furo:
                raise cm.ComandoRecusado(f"o furo de {d:g} mm de {quem} não é de um parafuso da tabela: diga o comprimento")
            nome, db = nome_do_furo[round(d, 2)]
            total = float(math.floor(2.5 * db if tipo == MUITO_ALONGADO else db + A_MAIS.get(nome, A_MAIS_NOS_GRANDES)))
        if total <= d + 0.5:
            raise cm.ComandoRecusado(f"o comprimento precisa passar da largura do furo, {d:g} mm")
        return float(total)

    def fazer(c):
        redondos = furos_da_chapa(edificio, c)
        todos = [*redondos, *c.oblongos]
        if not todos:
            raise cm.ComandoRecusado(f"{c.nome} não tem furos")
        pontos = (perto or {}).get(c.id)
        escolhidos = todos if pontos is None else list(dict.fromkeys(min(map(tuple, todos), key=lambda f: math.dist(f[:2], p)) for p in pontos))
        ficam, novos = [o for o in c.oblongos if o not in escolhidos], []
        for f in escolhidos:
            x, y, d = f[:3]
            if tipo == REDONDO:
                # o do parafuso volta sozinho; o que não tem parafuso fica redondo na chapa
                if len(f) == 5 and not _tem_parafuso(edificio, c, x, y):
                    c.furos = [*c.furos, (x, y, d)]
                continue
            novos.append((round(float(x), 9) + 0.0, round(float(y), 9) + 0.0, float(d), total_de(d, c.nome), round(angulo % 180.0, 6)))
        feitos = {tuple(f) for f in escolhidos}
        c.furos = [f for f in c.furos if tuple(map(float, f)) not in feitos or tipo == REDONDO]
        c.oblongos = [*ficam, *novos]
        c.escareados = [e for e in c.escareados if not any(math.dist(e[:2], o[:2]) < 0.002 for o in novos)]
    texto = "Alongar furos de" if tipo != REDONDO else "Voltar aos furos redondos em"
    chapas = {c.id for c in edificio.chapas_metalicas} - _das_ligacoes(edificio)
    soltas, presas = [i for i in ids if i in chapas], [i for i in dict.fromkeys(ids) if i not in chapas]
    if not presas:
        return _em_cada(edificio, ids, fazer, texto, puladas)
    motivos: list[str] = []
    grupos = _alongar_nos_grupos(edificio, presas, tipo, angulo, total_de, perto or {}, motivos)
    alterados = [cm.Entrada(g.id, "ParafusosMetalicos", "", antes=copy.deepcopy(a), depois=g) for a, g in grupos]
    if soltas:
        try:
            alterados += _em_cada(edificio, soltas, fazer, texto, motivos).alterados
        except cm.ComandoRecusado:
            pass                                             # o motivo já está na lista
    if puladas is not None:
        puladas += motivos
    if not alterados:
        raise cm.ComandoRecusado(motivos[0] if motivos else "escolha as chapas ou os perfis")
    return cm.Diferenca(f"{texto} {len(presas) + len(soltas)} peça(s)", edificio.id, alterados=tuple(alterados))


def _das_ligacoes(edificio) -> set[str]:
    """As peças que uma ligação ou macro refaz: o que se muda só nelas se perde na próxima vez."""
    return {i for x in (*edificio.ligacoes_metalicas, *edificio.conjuntos_metalicos) for i in x.criadas.values()}


def _alongar_nos_grupos(edificio, ids, tipo: str, angulo: float, total_de, perto: dict, motivos: list) -> list[tuple]:
    """AS.7c: [(grupo de antes, de depois)]. No perfil e na chapa de ligação quem guarda o furo oblongo é o grupo de parafusos, que muda inteiro na
    peça. `perto`: id → pontos da chapa aberta ou do edifício."""
    from estructo.geometria.pecas_de_aco import furos_dos_grupos
    atravessado = abs(angulo % 180.0 - 90.0) < 0.05
    novos: dict[str, tuple] = {}
    for i in ids:
        achado = cm.localizar(edificio, i)
        nome = getattr(achado[3], "nome", i) if achado else i
        furos = [f for f in furos_dos_grupos(edificio, i) if not f[0].chumbador]
        if not furos:
            motivos.append(f"{nome} não tem furos de parafuso")
            continue
        if tipo != REDONDO and not atravessado and min(angulo % 180.0, 180.0 - angulo % 180.0) > 0.05:
            motivos.append(f"em {nome} o furo oblongo fica a 0° ou a 90°")
            continue
        pontos = [achado[3].ponto(*p) if len(p) == 2 else p for p in perto[i]] if i in perto else None
        escolhidos = furos if pontos is None else [min(furos, key=lambda f: math.dist(f[1], p)) for p in pontos]
        try:
            for g, _p, largura in escolhidos:
                antes, depois = novos.get(g.id) or (g, copy.deepcopy(g))
                depois.oblongos = [o for o in depois.oblongos if o[0] != i] + ([] if tipo == REDONDO else [(i, total_de(largura, nome), atravessado)])
                novos[g.id] = antes, depois
        except cm.ComandoRecusado as recusa:
            motivos.append(str(recusa))
    mudam = [(a, b) for a, b in novos.values() if a.oblongos != b.oblongos]
    if novos and not mudam:
        motivos.append("os furos já estão assim")
    return mudam


def _tem_parafuso(edificio, c, x: float, y: float) -> bool:
    from estructo.geometria.pecas_de_aco import furos_dos_parafusos
    return any(math.dist(f[:2], (x, y)) < 0.002 for f in furos_dos_parafusos(edificio, c))


def boca_do_parafuso(d: float) -> float:
    """mm, a boca para a cabeça escareada do parafuso de diâmetro `d`, ao meio milímetro de cima."""
    return math.ceil(2.0 * (2.0 * d - MENOS_NA_BOCA) - 1e-6) / 2.0


def escarear(edificio, ids, boca: float | None = None, angulo: float = ANGULO_DO_ESCAREADO, face: str = FACE_DA_CABECA, perto: dict | None = None,
             tirar: bool = False, puladas: list | None = None) -> cm.Diferenca:
    """AS.7b: abre a boca em cone dos furos redondos. `boca` (mm): o ø na face da chapa; sem ele, o da cabeça do parafuso do furo. `angulo` (°): do
    cone inteiro. `perto`: id → [(x, y), ...] da chapa aberta, para mudar só os furos mais próximos deles. `tirar` volta ao furo reto."""
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.geometria.pecas_de_aco import furos_da_chapa
    if face not in FACES_DA_BOCA:
        raise cm.ComandoRecusado(f"face: use {', '.join(FACES_DA_BOCA)}")
    if not 30.0 <= angulo <= 150.0:
        raise cm.ComandoRecusado("o ângulo do cone vai de 30° a 150°")
    do_furo = {round(furo, 2): d for d, furo, _r in PARAFUSOS.values()}

    def fazer(c):
        todos = furos_da_chapa(edificio, c)
        if not todos:
            raise cm.ComandoRecusado(f"{c.nome} não tem furos redondos")
        pontos = (perto or {}).get(c.id)
        escolhidos = todos if pontos is None else list(dict.fromkeys(min(todos, key=lambda f: math.dist(f[:2], p)) for p in pontos))
        ficam, novos = [e for e in c.escareados if not any(math.dist(e[:2], f[:2]) < 0.002 for f in escolhidos)], []
        for x, y, d in () if tirar else escolhidos:
            if boca is None and round(d, 2) not in do_furo:
                raise cm.ComandoRecusado(f"o furo de {_num(d)} mm de {c.nome} não é de um parafuso da tabela: diga o diâmetro da boca")
            b = boca_do_parafuso(do_furo[round(d, 2)]) if boca is None else float(boca)
            if b < d + 0.5:
                raise cm.ComandoRecusado(f"a boca precisa passar do furo, de {_num(d)} mm")
            fundo = ps.fundo_do_escareado(d, b, angulo)
            if fundo > c.espessura + 1e-6:
                raise cm.ComandoRecusado(f"o cone precisa de {_num(math.ceil(10 * fundo - 1e-6) / 10)} mm e {c.nome} tem {_num(c.espessura)} mm: diminua a boca")
            novos.append((round(float(x), 9) + 0.0, round(float(y), 9) + 0.0, b, float(angulo), _face_da_boca(edificio, c, x, y) if face == FACE_DA_CABECA else face))
        c.escareados = [*ficam, *novos]
        for k, e in enumerate(novos):
            outros = [*((f[0], f[1], f[2]) for f in todos if math.dist(f[:2], e[:2]) > 0.002), *(n[:3] for n in novos[:k])]
            if any(math.dist(e[:2], o[:2]) < (e[2] + o[2]) / 2000.0 for o in outros):
                raise cm.ComandoRecusado(f"a boca pega o furo vizinho em {c.nome}")
    return _em_cada(edificio, ids, fazer, "Voltar aos furos retos em" if tirar else "Escarear furos de", puladas)


def _num(v: float) -> str:
    from estructo.unidades import formatar_numero
    return formatar_numero(v, next(n for n in (0, 1, 2) if n == 2 or abs(v - round(v, n)) < 0.005))


def _face_da_boca(edificio, c, x: float, y: float) -> str:
    """A face em que a cabeça do parafuso deste furo encosta; a da frente, se não há parafuso."""
    from estructo.geometria.pecas_de_aco import ALCANCE
    n, meio = np.array(c.normal_em(x, y)), np.array(c.ponto(x, y, sum(c.faixa) / 2))
    for g in (g for g in edificio.parafusos_metalicos if not g.so_furo):
        w = np.array(g.direcao, float)
        for p in g.lugares:
            d = np.array(p) - meio
            if float(np.linalg.norm(d)) < ALCANCE + c.espessura / 1000.0 and float(np.linalg.norm(d - (d @ w) * w)) < 0.002:
                return ps.CHANFRO_NA_FRENTE if float(w @ n) < 0 else ps.CHANFRO_ATRAS
    return ps.CHANFRO_NA_FRENTE


def canto(c: ps.ChapaMetalica) -> tuple[float, float]:
    """m, o canto de baixo e da esquerda da caixa do contorno: a origem das medidas do furo na tela."""
    xs, ys = zip(*c.contorno)
    return min(xs), min(ys)


def furar(edificio, ident: str, pontos, diametro: float) -> cm.Diferenca:
    """AS.7b: furos redondos de `diametro` (mm) nos `pontos` (x, y) da chapa aberta, em m, sem parafuso."""
    from estructo.geometria.pecas_de_aco import furos_da_chapa
    from shapely.geometry import Polygon
    antes = _chapa(edificio, ident)
    c, ja = copy.deepcopy(antes), [*furos_da_chapa(edificio, antes), *((*e[:3],) for e in antes.escareados)]
    if diametro <= 0 or not pontos:
        raise cm.ComandoRecusado("diga o diâmetro e o lugar do furo")
    rasgos = [*(Polygon(cd.oblongo(*o)) for o in c.oblongos), *map(Polygon, c.aberturas)]
    for x, y in pontos:
        novo = (round(float(x), 9) + 0.0, round(float(y), 9) + 0.0, float(diametro))
        if any(math.dist(novo[:2], f[:2]) < (novo[2] + f[2]) / 2000.0 for f in ja) or any(r.intersects(ps._disco(novo)) for r in rasgos):  # noqa: SLF001
            raise cm.ComandoRecusado(f"já há um furo nesse lugar de {c.nome}")
        ja.append(novo)
        c.furos = [*c.furos, novo]
    return _mudar(edificio, antes, _pronta(c), "Furar")


def tirar_furos(edificio, ids, perto: dict | None = None, puladas: list | None = None) -> cm.Diferenca:
    """AS.7b: fecha os furos lançados na chapa, redondos e oblongos, e as aberturas. O do parafuso é dele: sai com o parafuso. `perto`: como em `escarear`."""
    from estructo.geometria.pecas_de_aco import furos_da_chapa

    def fazer(c):
        aberturas = [(*dentro_da_abertura(a), k) for k, a in enumerate(c.aberturas)]
        todos = [*furos_da_chapa(edificio, c), *map(tuple, c.oblongos), *aberturas]
        if not todos:
            raise cm.ComandoRecusado(f"{c.nome} não tem furos")
        pontos = (perto or {}).get(c.id)
        escolhidos = todos if pontos is None else [min(todos, key=lambda f: math.dist(f[:2], p)) for p in pontos]
        saem = [f for f in escolhidos if not _tem_parafuso(edificio, c, *f[:2])]
        if not saem or pontos is not None and len(saem) < len(escolhidos):
            raise cm.ComandoRecusado(f"o furo de {c.nome} é de um parafuso: apague o parafuso")

        def fica(f) -> bool:
            return not any(math.dist(f[:2], g[:2]) < 0.002 for g in saem)
        c.furos, c.oblongos, c.escareados = (list(filter(fica, x)) for x in (c.furos, c.oblongos, c.escareados))
        c.aberturas = [a for a, f in zip(c.aberturas, aberturas) if fica(f)]
    return _em_cada(edificio, ids, fazer, "Tirar furos de", puladas)


def dentro_da_abertura(anel) -> tuple[float, float]:
    from shapely.geometry import Polygon
    p = Polygon(anel).representative_point()
    return float(p.x), float(p.y)
