"""Arremates das telhas e dos painéis (AS.9c, D-3584): cumeeira, rufos laterais e do alto, cantos das paredes e contorno das aberturas. Sem Qt.

Cada um é chapa de aço dobrada em duas abas iguais; os rufos da lateral e do alto ganham a pingadeira e as bainhas do manual do fabricante (AS.2z6). A peça guarda as abas como retângulos no espaço; a espessura entra no sólido e no peso."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fixacoes_fechamento as fx
from estructo.modelo import produtos_fechamento as pr

ESPESSURA = 0.0005           # m
PESO = 7850 * ESPESSURA      # kg/m²: NBR 8800, massa específica do aço
NOME = "chapa de aço 0,50 mm"
DESVIO = fx.PINGADEIRA / 1000 / math.sqrt(2)         # m da pingadeira, para fora e para baixo
FOLGA = 0.002                # m: a aba fica sobre a onda, sem tocar nela
DA_DOBRA, BAINHAS = fx.PINGADEIRA / 1000, 2 * fx.BAINHA / 1000     # m: a dobra de baixo do rufo, a 135° da aba, e as duas bainhas
MENOR_PECA = 0.30           # m: resto de canto menor que isto fica com a peça vizinha
MESMO_CANTO = 0.5            # m entre os eixos de duas paredes que se encontram
CUMEEIRA, LATERAIS, ALTO, CANTOS, CONTORNO = "Cumeeira", "Laterais", "Fechamento no alto", "Cantos", "Contorno das aberturas"
CALHA, SUPORTE, PINGADEIRA, CONDUTOR = "Calha do beiral", "Suportes da calha", "Pingadeira", "Condutores"          # AS.9m
ESCORA = "Escoras dos suportes da calha"                                                                            # AS.9q
DA_VERGA = "Pingadeira da verga"                                                                                    # AS.2z7: a do Isofachada
DE_BARRA = (SUPORTE, ESCORA)                                                                                       # em barra chata
DA_CALHA = (CALHA, *DE_BARRA, PINGADEIRA, CONDUTOR)

NOMES = {CUMEEIRA: "Cumeeira", LATERAIS: "Rufo lateral", ALTO: "Rufo do alto", CANTOS: "Canto", CONTORNO: "Contorno de abertura", DA_VERGA: "Pingadeira da verga",
         CALHA: "Calha", SUPORTE: "Suporte da calha", ESCORA: "Escora do suporte", PINGADEIRA: "Pingadeira", CONDUTOR: "Condutor"}


@dataclass
class Arremate:
    tipo: str
    pavimento_id: str
    comprimento: float                        # m
    desenvolvimento: float                    # m, a largura da chapa antes da dobra
    abas: list                                # [(quatro pontos no espaço)]
    face: int = 0                             # AS.9b: a água ou a parede dele; na cumeeira, a primeira das duas
    vao: tuple = ()                           # AS.9b: (largura, altura) do vão, no contorno da abertura
    espessura: float = ESPESSURA              # m
    medida: str = ""                          # AS.9m: vem depois do nome, como o diâmetro do condutor
    bainhas: float = 0.0                      # AS.2z6: m de chapa dobrada sobre ela mesma nas pontas; são as abas de índice 3 e 4 de cada trecho

    @property
    def aba(self) -> float:
        """m de cada uma das duas abas, sem a pingadeira nem as bainhas."""
        return (self.desenvolvimento - self.bainhas - (DA_DOBRA if self.bainhas else 0.0)) / 2

    @property
    def peca(self) -> str:
        return NOMES[self.tipo] + (f" {1000 * self.vao[0]:.0f} × {1000 * self.vao[1]:.0f}" if self.vao else "") + self.medida

    @property
    def nome(self) -> str:
        return f"{self.peca}, {self.chapa}"

    @property
    def chapa(self) -> str:
        if self.tipo in DE_BARRA:
            return "barra chata"
        return f"chapa de aço {1000 * self.espessura:.2f} mm".replace(".", ",")

    @property
    def massa(self) -> float:
        """kg, pela área das abas."""
        return 7850 * self.espessura * self.area

    @property
    def area(self) -> float:
        """m² das abas, planas e de quatro lados."""
        return sum(math.hypot(*bm._vetorial([p - q for p, q in zip(c, a)], [p - q for p, q in zip(d, b)])) for a, b, c, d in self.abas) / 2  # noqa: SLF001


def montar(edificio, conjunto, v: dict, produto, variante, faces) -> list[Arremate]:
    """As peças de uma macro. Acerta também os metros de canto das paredes: o canto de duas paredes revestidas conta só na primeira."""
    alto = produto.alto(variante) + FOLGA
    if conjunto.tipo == cj.COBRIR:
        return _do_telhado(v, alto, faces) + [x for k, f in enumerate(faces) for c in (f.calha, f.rincao) if c for x in c.pecas(k, f.pavimento_id)]
    if conjunto.tipo == cj.REVESTIR:
        return _da_parede(edificio, conjunto, v, alto, faces)
    return []


def _quadro(face, ts, ss, hs) -> tuple:
    return tuple(map(tuple, face.no_espaco(ts, ss, hs).tolist()))


def _do_telhado(v: dict, alto: float, faces) -> list[Arremate]:
    saida: list[Arremate] = []
    for k, f in enumerate(faces):
        for vao, x in zip(f.vaos, f.domos):                  # AS.9d: a gola, com a aba em cima da telha
            if x.v["gola"]:
                saida.append(_contorno(f, k, vao, x.v["aba"], alto, x.v["gola"]))
        for tipo, *dados in f.bordas:
            aba = {**v, **(f.v_alto if tipo != LATERAIS else {})}["aba" if tipo == CUMEEIRA else "rufo"]
            if not aba:
                continue
            if tipo == LATERAIS:
                t, sinal, s0, s1 = dados
                cotas = [s0, *(float(s) for s in f.s[1:-1] if s0 + 1e-6 < s < s1 - 1e-6), s1]
                abas = []
                for a, b in zip(cotas, cotas[1:]):
                    abas += [_quadro(f, [t, t, t - sinal * aba, t - sinal * aba], [a, b, b, a], [alto] * 4),
                             _quadro(f, [t + sinal * FOLGA] * 4, [a, b, b, a], [alto, alto, alto - aba, alto - aba]),
                             _quadro(f, [t + sinal * FOLGA] * 2 + [t + sinal * (FOLGA + DESVIO)] * 2, [a, b, b, a], [alto - aba] * 2 + [alto - aba - DESVIO] * 2),
                             _quadro(f, [t - sinal * aba] * 2 + [t - sinal * (aba - BAINHAS / 2)] * 2, [a, b, b, a], [alto + ESPESSURA] * 4),
                             _quadro(f, [t + sinal * (FOLGA + DESVIO)] * 2 + [t + sinal * (FOLGA + DESVIO / 2)] * 2, [a, b, b, a], [alto - aba - DESVIO + ESPESSURA] * 2 + [alto - aba - DESVIO / 2 + ESPESSURA] * 2)]
                saida.append(Arremate(tipo, f.pavimento_id, s1 - s0, 2 * aba + DA_DOBRA + BAINHAS, abas, k, bainhas=BAINHAS))
                continue
            t0, t1, s, tangente = dados
            if tipo == ALTO:
                saida.append(Arremate(tipo, f.pavimento_id, t1 - t0, 2 * aba + DA_DOBRA + BAINHAS, [
                    _quadro(f, [t0, t1, t1, t0], [s, s, s - aba, s - aba], [alto] * 4), _quadro(f, [t0, t1, t1, t0], [s + FOLGA] * 4, [alto, alto, alto - aba, alto - aba]),
                    _quadro(f, [t0, t1, t1, t0], [s + FOLGA] * 2 + [s + FOLGA + DESVIO] * 2, [alto - aba] * 2 + [alto - aba - DESVIO] * 2),
                    _quadro(f, [t0, t1, t1, t0], [s - aba] * 2 + [s - aba + BAINHAS / 2] * 2, [alto + ESPESSURA] * 4),
                    _quadro(f, [t0, t1, t1, t0], [s + FOLGA + DESVIO] * 2 + [s + FOLGA + DESVIO / 2] * 2, [alto - aba - DESVIO + ESPESSURA] * 2 + [alto - aba - DESVIO / 2 + ESPESSURA] * 2)], k, bainhas=BAINHAS))
                continue
            # cumeeira: as abas das duas águas se encontram no plano de pé que passa pela linha dela
            s += (f.afastamento + alto) * tangente
            quadro = _quadro(f, [t0, t1, t1, t0], [s, s, s - aba, s - aba], [alto] * 4)
            par = next((a for a in saida if a.tipo == CUMEEIRA and len(a.abas) == 1 and
                        min(max(math.dist(a.abas[0][0], x), math.dist(a.abas[0][1], y)) for x, y in (quadro[:2], quadro[1::-1])) < 0.10), None)
            if par is not None:
                par.abas.append(quadro)
                par.desenvolvimento += aba
            else:
                saida.append(Arremate(CUMEEIRA, f.pavimento_id, t1 - t0, aba, [quadro], k))
    return saida


def _contorno(f, k: int, vao, aba: float, alto: float, sobe: float) -> Arremate:
    """O arremate em volta de um vão: a aba sobre a telha e a que sobe (ou, com `sobe` negativo, entra) na borda dele."""
    x_min, z_min, x_max, z_max = f.regiao.bounds
    x0, x1, z0, z1, no_pe = vao
    # a aba de fora não passa da ponta da telha
    e, d, baixo, cima = max(x0 - aba, x_min), min(x1 + aba, x_max), z0 if no_pe else max(z0 - aba, z_min), min(z1 + aba, z_max)
    abas = [_quadro(f, [x, x, y, y], [baixo, cima, cima, baixo], [alto] * 4) for x, y in ((x0, e), (x1, d)) if abs(x - y) > 1e-6]
    abas += [_quadro(f, [x] * 4, [z0, z1, z1, z0], [alto, alto, alto + sobe, alto + sobe]) for x in (x0, x1)]
    for z, w in ((z1, cima), *(() if no_pe else ((z0, baixo),))):
        if abs(z - w) > 1e-6:
            abas.append(_quadro(f, [x0, x1, x1, x0], [z, z, w, w], [alto] * 4))
        abas.append(_quadro(f, [x0, x1, x1, x0], [z] * 4, [alto, alto, alto + sobe, alto + sobe]))
    return Arremate(CONTORNO, f.pavimento_id, 2 * (z1 - z0) + (x1 - x0) * (1 if no_pe else 2), aba + abs(sobe), abas, k, (round(x1 - x0, 2), round(z1 - z0, 2)))


def _lados(poligono, no_pe: bool) -> list[tuple]:
    """Os lados do vão que levam arremate, no sentido em que a telha fica à direita; o que está no pé da telha não leva."""
    from shapely.geometry.polygon import orient
    pts, pe = list(orient(poligono).exterior.coords), poligono.bounds[1]
    return [(p, q) for p, q in zip(pts, pts[1:]) if math.dist(p, q) > 1e-6 and not (no_pe and max(p[1], q[1]) - pe < 1e-6)]


def no_pe(poligono, vao) -> float:
    """m do pé da parede sem telha, por causa do vão que chega a ele."""
    x0, x1, z0, _z1, chega = vao
    if poligono is None or not chega:
        return x1 - x0 if chega else 0.0
    pts = list(poligono.exterior.coords)
    return sum(math.dist(p, q) for p, q in zip(pts, pts[1:]) if max(p[1], q[1]) - z0 < 1e-6)


def em_volta(poligono, vao) -> float:
    """m de arremate em volta do vão."""
    x0, x1, z0, z1, no_pe = vao
    return 2 * (z1 - z0) + (x1 - x0) * (1 if no_pe else 2) if poligono is None else sum(math.dist(*x) for x in _lados(poligono, no_pe))


def _do_poligono(f, k: int, vao, poligono, aba: float, alto: float) -> Arremate:
    """AS.9z3: como `_contorno`, um lado de cada vez: a aba sobre a telha, para fora do vão, e a que entra na borda dele."""
    abas = []
    for (xa, za), (xb, zb) in (lados := _lados(poligono, vao[4])):
        comp = math.dist((xa, za), (xb, zb))
        nx, nz = aba * (zb - za) / comp, aba * (xa - xb) / comp                         # para fora do vão
        abas += [_quadro(f, [xa, xb, xb + nx, xa + nx], [za, zb, zb + nz, za + nz], [alto] * 4), _quadro(f, [xa, xb, xb, xa], [za, zb, zb, za], [alto, alto, alto - aba, alto - aba])]
    return Arremate(CONTORNO, f.pavimento_id, sum(math.dist(*x) for x in lados), 2 * aba, abas, k, (round(vao[1] - vao[0], 2), round(vao[3] - vao[2], 2)))


def _do_painel(f, k: int, vao, poligono, aba: float, e: float) -> list[Arremate]:
    """AS.2z7: o contorno do vão no Isofachada, com as dobras das figuras do manual para janelas e portas, e a pingadeira debaixo da verga."""
    from shapely.geometry import box
    x0, x1, z0, z1, no_pe = vao
    lados, medida = _lados(box(x0, z0, x1, z1) if poligono is None else poligono, no_pe), (round(x1 - x0, 3), round(z1 - z0, 3))
    tampa = fx.tampa_da_abertura(1000 * e, 1000 * aba)

    def peca(tipo, dobras, dos_lados):
        abas = []
        for (xa, za), (xb, zb) in dos_lados:
            comp = math.dist((xa, za), (xb, zb))
            nx, nz = (zb - za) / comp, (xa - xb) / comp                                     # do vão para o painel
            for (u0, h0), (u1, h1) in zip(dobras, dobras[1:]):
                (u0, u1), (h0, h1) = (u0 / 1000, u1 / 1000), (h0 / 1000, h1 / 1000)
                abas.append(_quadro(f, [xa + u0 * nx, xb + u0 * nx, xb + u1 * nx, xa + u1 * nx], [za + u0 * nz, zb + u0 * nz, zb + u1 * nz, za + u1 * nz], [h0, h0, h1, h1]))
        return Arremate(tipo, f.pavimento_id, sum(math.dist(*x) for x in dos_lados), fx.desenvolvimento(dobras) / 1000, abas, k, medida)
    saida = [peca(CONTORNO, fx.perfil_da_abertura(1000 * e, tampa), lados)]
    if vergas := [(p, q) for p, q in lados if p[0] - q[0] > 0.9 * math.dist(p, q)]:
        saida.append(peca(DA_VERGA, fx.pingadeira_da_verga(1000 * e, tampa), vergas))
    return saida


def _da_parede(edificio, conjunto, v: dict, alto: float, faces) -> list[Arremate]:
    aba, saida = v["rufo"], []
    vizinhas, do_painel = _paredes_do_lado(edificio, conjunto, v, alto, faces), fx.do_isofachada(pr.do_painel(v)[0])
    for k, f in enumerate(faces):
        minha = next(x for x in vizinhas if x[1] is f)[0]
        metros = 0.0
        for t, sinal, eixo, z0, z1 in f.cantos:
            juntas = [(ordem, o, alto_dela, dela) for ordem, o, alto_dela in vizinhas for dela in _do_encontro(f, eixo, o)]
            # o trecho em que a outra veio antes já tem a peça dela
            for a, b in _o_que_sobra(z0, z1, [dela[3:] for ordem, _o, _a, dela in juntas if ordem < minha]):
                metros += b - a
                if not aba:
                    continue
                onde, para_fora = t, v["lado"] == cj.POR_DENTRO
                junta = next(((o, alto_dela) for _ordem, o, alto_dela, dela in juntas if min(b, dela[4]) - max(a, dela[3]) > MENOR_PECA), None)
                if junta is not None:                         # as duas abas encostam nas duas paredes
                    o, alto_dela = junta
                    n = o.normais[0]
                    onde = sum((o.pontos[0][k] + alto_dela * n[k] - f.pontos[0][k]) * n[k] for k in range(3)) / sum(p * q for p, q in zip(f.t, n))
                    o0, _z0, o1, _z1 = o.regiao.bounds
                    meio = o.no_espaco((o0 + o1) / 2, 0.0, 0.0)
                    para_fora = sum((meio[k] - (*eixo, 0.0)[k]) * f.normais[0][k] for k in range(2)) > 0
                dentro, fundo = onde - sinal * aba, alto + (aba if para_fora else -aba)
                saida.append(Arremate(CANTOS, f.pavimento_id, b - a, 2 * aba, [_quadro(f, [onde, onde, dentro, dentro], [a, b, b, a], [alto] * 4),
                                                                              _quadro(f, [onde] * 4, [a, b, b, a], [alto, alto, fundo, fundo])], k))
        f.arremates[CANTOS] = metros
        if aba and do_painel:
            dos_vaos = [x for i, vao in enumerate(f.vaos) for x in _do_painel(f, k, vao, f.contornos.get(i), aba, alto - FOLGA)]
            saida += dos_vaos
            if vergas := sum(x.comprimento for x in dos_vaos if x.tipo == DA_VERGA):
                f.arremates[DA_VERGA] = vergas
            continue
        saida += [_contorno(f, k, vao, aba, alto, -aba) if i not in f.contornos else _do_poligono(f, k, vao, f.contornos[i], aba, alto)
                  for i, vao in enumerate(f.vaos if aba else ())]
    return saida


def _paredes_do_lado(edificio, conjunto, v: dict, alto: float, faces) -> list[tuple]:
    """(ordem, face, altura da onda) de todas as paredes revestidas do mesmo lado, com as desta macro. A de ordem menor fica com a peça do canto: a
    que foi lançada antes, e a que não tem arremate por último."""
    from estructo.modelo import fechamentos as fc
    ids = [c.id for c in edificio.conjuntos_metalicos]
    minha = ids.index(conjunto.id) if conjunto.id in ids else len(ids)
    saida = [((not v["rufo"], minha, k), f, alto) for k, f in enumerate(faces)]
    for i, c in enumerate(edificio.conjuntos_metalicos):
        if c.tipo != cj.REVESTIR or c.id == conjunto.id:
            continue
        try:
            dela = cj.conferir(c.tipo, c.parametros)
            if dela["lado"] == v["lado"]:
                produto, variante = pr.do_painel(dela)
                saida += [((not dela["rufo"], i, k), f, produto.alto(variante) + FOLGA) for k, f in enumerate(fc._paredes(edificio, c, dela))]  # noqa: SLF001
        except cj.ConjuntoInvalido:
            continue
    return saida


def painel_do_encontro(edificio, d, face: int, x) -> tuple[str, str] | None:
    """AS.2z7: (produto, variante) da outra parede do canto `x`; None sem outra parede revestida. `d`: a macro, com a paginação em `p` e a lançada em `macro`."""
    f = d.p.faces[face]
    eixo = min((c[2] for c in f.cantos), key=lambda q: math.dist(q, x.abas[0][0][:2]), default=None)
    for c in edificio.conjuntos_metalicos if eixo else ():
        if c.tipo != cj.REVESTIR:
            continue
        try:
            dela = cj.conferir(c.tipo, c.parametros)
            from estructo.modelo import fechamentos as fc
            if any(_do_encontro(f, eixo, o) for o in fc._paredes(edificio, c, dela)):  # noqa: SLF001
                produto, variante = pr.do_painel(dela)
                return produto.nome, variante.nome
        except cj.ConjuntoInvalido:
            continue
    return None


def _do_encontro(f, eixo, outra) -> list[tuple]:
    """Os cantos da `outra` parede que estão neste `eixo`, se as duas fazem quina."""
    if outra is f or abs(sum(a * b for a, b in zip(f.t, outra.normais[0]))) < 0.5:
        return []
    return [x for x in outra.cantos if math.dist(eixo, x[2]) <= MESMO_CANTO]


def _o_que_sobra(z0: float, z1: float, tirar) -> list[tuple[float, float]]:
    sobra = [(z0, z1)]
    for a, b in tirar:
        sobra = [(p, q) for x, y in sobra for p, q in ((x, min(y, a)), (max(x, b), y)) if q - p > 1e-6]
    return [(a, b) for a, b in sobra if b - a > MENOR_PECA or (a, b) == (z0, z1)]
