"""Arremates das telhas e dos painéis (AS.9c, D-3584): cumeeira, rufos laterais e do alto, cantos das paredes e contorno das aberturas. Sem Qt.

Cada um é chapa de aço dobrada em duas abas iguais. A peça guarda as abas como retângulos no espaço; a espessura entra no sólido e no peso."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.modelo import conjuntos_metalicos as cj

ESPESSURA = 0.0005           # m
PESO = 7850 * ESPESSURA      # kg/m²: NBR 8800, massa específica do aço
NOME = "chapa de aço 0,50 mm"
FOLGA = 0.002                # m: a aba fica sobre a onda, sem tocar nela
MESMO_CANTO = 0.5            # m entre os eixos de duas paredes que se encontram
CUMEEIRA, LATERAIS, ALTO, CANTOS, CONTORNO = "Cumeeira", "Laterais", "Fechamento no alto", "Cantos", "Contorno das aberturas"

NOMES = {CUMEEIRA: "Cumeeira", LATERAIS: "Rufo lateral", ALTO: "Rufo do alto", CANTOS: "Canto", CONTORNO: "Contorno de abertura"}


@dataclass
class Arremate:
    tipo: str
    pavimento_id: str
    comprimento: float                        # m
    desenvolvimento: float                    # m, a largura da chapa antes da dobra
    abas: list                                # [(quatro pontos no espaço)]

    @property
    def nome(self) -> str:
        return f"{NOMES[self.tipo]}, {NOME}"

    @property
    def massa(self) -> float:
        return self.comprimento * self.desenvolvimento * PESO


def montar(edificio, conjunto, v: dict, produto, variante, faces) -> list[Arremate]:
    """As peças de uma macro. Acerta também os metros de canto das paredes: o canto de duas paredes revestidas conta só na primeira."""
    alto = produto.alto(variante) + FOLGA
    if conjunto.tipo == cj.COBRIR:
        return _do_telhado(v, alto, faces)
    if conjunto.tipo == cj.REVESTIR:
        return _da_parede(edificio, conjunto, v, alto, faces)
    return []


def _quadro(face, ts, ss, hs) -> tuple:
    return tuple(map(tuple, face.no_espaco(ts, ss, hs).tolist()))


def _do_telhado(v: dict, alto: float, faces) -> list[Arremate]:
    saida: list[Arremate] = []
    for f in faces:
        for tipo, *dados in f.bordas:
            aba = v["aba"] if tipo == CUMEEIRA else v["rufo"]
            if not aba:
                continue
            if tipo == LATERAIS:
                t, sinal, s0, s1 = dados
                cotas = [s0, *(float(s) for s in f.s[1:-1] if s0 + 1e-6 < s < s1 - 1e-6), s1]
                abas = []
                for a, b in zip(cotas, cotas[1:]):
                    abas += [_quadro(f, [t, t, t - sinal * aba, t - sinal * aba], [a, b, b, a], [alto] * 4),
                             _quadro(f, [t + sinal * FOLGA] * 4, [a, b, b, a], [alto, alto, alto - aba, alto - aba])]
                saida.append(Arremate(tipo, f.pavimento_id, s1 - s0, 2 * aba, abas))
                continue
            t0, t1, s, tangente = dados
            if tipo == ALTO:
                saida.append(Arremate(tipo, f.pavimento_id, t1 - t0, 2 * aba, [_quadro(f, [t0, t1, t1, t0], [s, s, s - aba, s - aba], [alto] * 4),
                                                                              _quadro(f, [t0, t1, t1, t0], [s + FOLGA] * 4, [alto, alto, alto - aba, alto - aba])]))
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
                saida.append(Arremate(CUMEEIRA, f.pavimento_id, t1 - t0, aba, [quadro]))
    return saida


def _da_parede(edificio, conjunto, v: dict, alto: float, faces) -> list[Arremate]:
    aba, saida = v["rufo"], []
    outras = _vizinhas(edificio, conjunto, v)
    for f in faces:
        metros = 0.0
        for t, sinal, eixo, z0, z1 in f.cantos:
            vizinha = next((x for x in outras if x[0].cantos and _encontram(f, sinal, eixo, x[0])), None)
            if vizinha is not None and vizinha[2]:            # a peça é da macro que veio antes
                continue
            metros += z1 - z0
            if not aba:
                continue
            if vizinha is not None:                           # as duas abas encostam nas duas paredes
                o, alto_dela, _antes = vizinha
                n = o.normais[0]
                falta = sum((o.pontos[0][k] + alto_dela * n[k] - f.pontos[0][k]) * n[k] for k in range(3))
                t = falta / sum(a * b for a, b in zip(f.t, n))
            dentro = t - sinal * aba
            saida.append(Arremate(CANTOS, f.pavimento_id, z1 - z0, 2 * aba, [_quadro(f, [t, t, dentro, dentro], [z0, z1, z1, z0], [alto] * 4),
                                                                            _quadro(f, [t] * 4, [z0, z1, z1, z0], [alto, alto, alto - aba, alto - aba])]))
        f.arremates[CANTOS] = metros
        for x0, x1, z0, z1, no_pe in f.vaos if aba else ():
            pe = z0 if no_pe else z0 - aba
            abas = []
            for x, fora in ((x0, -aba), (x1, aba)):
                abas += [_quadro(f, [x, x, x + fora, x + fora], [pe, z1 + aba, z1 + aba, pe], [alto] * 4),
                         _quadro(f, [x] * 4, [z0, z1, z1, z0], [alto, alto, alto - aba, alto - aba])]
            for z, fora in ((z1, aba), *(() if no_pe else ((z0, -aba),))):
                abas += [_quadro(f, [x0, x1, x1, x0], [z, z, z + fora, z + fora], [alto] * 4),
                         _quadro(f, [x0, x1, x1, x0], [z] * 4, [alto, alto, alto - aba, alto - aba])]
            saida.append(Arremate(CONTORNO, f.pavimento_id, 2 * (z1 - z0) + (x1 - x0) * (1 if no_pe else 2), 2 * aba, abas))
    return saida


def _vizinhas(edificio, conjunto, v: dict) -> list[tuple]:
    """(face, altura da onda, se a macro vem antes desta) das outras paredes revestidas do mesmo lado."""
    from estructo.modelo import fechamentos as fc
    from estructo.modelo import produtos_fechamento as pr
    ordem = [c.id for c in edificio.conjuntos_metalicos]
    minha = ordem.index(conjunto.id) if conjunto.id in ordem else len(ordem)
    saida = []
    for k, c in enumerate(edificio.conjuntos_metalicos):
        if c.tipo != cj.REVESTIR or c.id == conjunto.id:
            continue
        try:
            dela = cj.conferir(c.tipo, c.parametros)
            if dela["lado"] == v["lado"]:
                produto, variante = pr.do_painel(dela)
                saida += [(f, produto.alto(variante) + FOLGA, k < minha) for f in fc._paredes(edificio, c, dela)]  # noqa: SLF001
        except cj.ConjuntoInvalido:
            continue
    return saida


def _encontram(f, sinal: float, eixo, outra) -> bool:
    if abs(sum(a * b for a, b in zip(f.t, outra.normais[0]))) < 0.5:
        return False
    return any(math.dist(eixo, x) <= MESMO_CANTO for _t, _s, x, *_z in outra.cantos)
