"""RR.5 (15/12/2026, obra do Ronaldo): a colisão cabo × passiva da Central media todos os pares passiva × passiva e os
descartava (51 s por chamada, 3 chamadas no fim do global). `indice.pares_entre` e `interpenetracoes(so_entre=)` só
medem os pares com uma barra de cada lado.

Oráculos: (1) a força bruta, todos os pares i < j cujas caixas inchadas se tocam, escrita aqui sem a árvore, filtrada
para um de cada lado; (2) a lista inteira de `interpenetracoes` filtrada pelos lados é igual à de `so_entre`."""
from __future__ import annotations

import random

from estructo.colisao import barra3d as b3
from estructo.colisao import indice
from estructo.colisao import ocorrencias as oc


class _Cap:
    def __init__(self, a, b, raio, barra):
        self.a, self.b, self.raio, self.barra = a, b, raio, barra


def _caps(n, semente):
    rnd = random.Random(semente)
    saida = []
    for k in range(n):
        a = tuple(rnd.uniform(0, 3) for _ in range(3))
        b = tuple(x + rnd.uniform(-0.6, 0.6) for x in a)
        saida.append(_Cap(a, b, rnd.uniform(0.003, 0.02), k))
    return saida


def _forca_bruta(caps, lado, folga):
    def caixa(c):
        r = c.raio + folga / 2.0
        return [min(c.a[k], c.b[k]) - r for k in range(3)] + [max(c.a[k], c.b[k]) + r for k in range(3)]
    cx = [caixa(c) for c in caps]
    return sorted((i, j) for i in range(len(caps)) for j in range(i + 1, len(caps))
                  if (i in lado) != (j in lado)
                  and all(cx[i][k] <= cx[j][k + 3] and cx[j][k] <= cx[i][k + 3] for k in range(3)))


def test_pares_entre_igual_a_forca_bruta():
    for semente in range(6):
        caps = _caps(180, semente)
        lado = set(random.Random(100 + semente).sample(range(180), 25))
        for folga in (0.0, 0.01):
            assert indice.pares_entre(caps, lado, folga) == _forca_bruta(caps, lado, folga)
    assert indice.pares_entre(_caps(5, 1), []) == [] and indice.pares_entre(_caps(5, 1), range(5)) == []


def _barras(semente, n):
    rnd = random.Random(semente)
    saida = []
    for k in range(n):
        p0 = (rnd.uniform(0, 2), rnd.uniform(0, 2), rnd.uniform(0, 0.25))
        u = rnd.choice(((1, 0), (0, 1), (-1, 0), (0, -1)))
        l1, l2 = rnd.uniform(0.6, 1.5), rnd.uniform(0.6, 1.5)        # trechos retos longos para as dobras
        meio = (p0[0] + u[0] * l1, p0[1] + u[1] * l1, p0[2])
        fim = (meio[0] - u[1] * l2, meio[1] + u[0] * l2, meio[2])
        saida.append(b3.Barra3D(f"B{k}", (p0, meio, fim), rnd.choice((8.0, 10.0, 12.5))))
    return saida


def test_interpenetracoes_so_entre_igual_ao_filtro_da_lista_inteira():
    for semente in range(4):
        barras = _barras(semente, 60)
        lado = {b.id for b in barras[:12]}
        inteira = [o for o in oc.interpenetracoes(barras) if (o.ids[0] in lado) != (o.ids[1] in lado)]
        assert inteira, "o caso precisa ter choques entre os lados"
        assert oc.interpenetracoes(barras, so_entre=lado) == inteira


def test_montar_central_so_com_resultados_nao_refaz_as_frentes_do_modelo(monkeypatch):
    """`modelo=False`: as listas das frentes do modelo ficam como estavam e nenhuma é chamada; os resultados entram."""
    from estructo import avisos as av
    chamadas = []
    do_modelo = {(m, n) for _o, m, n in av.FRENTES_DO_MODELO}
    pilar = av.Aviso("P1", av.AVISO, "do resultado", None, av.PILARES)

    def funcao(modulo, nome):
        if (modulo, nome) in do_modelo:
            return lambda *_a: chamadas.append(1) or []
        return lambda *_a: [pilar]
    monkeypatch.setattr(av, "_funcao", funcao)
    central = av.montar_central(None, None)
    n = len(chamadas)
    assert n == len(av.FRENTES_DO_MODELO)
    guardado = av.Aviso("X1", av.AVISO, "do modelo", None, av.CONSISTENCIA)
    central.registrar(av.CONSISTENCIA, [guardado])
    av.montar_central(None, None, {av.PILARES: object()}, central, modelo=False)
    assert len(chamadas) == n
    assert central.avisos(origem=av.CONSISTENCIA) == [guardado]
    assert central.avisos(origem=av.PILARES) == [pilar]
    av.montar_central(None, None, {av.PILARES: object()}, central)          # o padrão refaz (lista vazia)
    assert len(chamadas) == 2 * n and central.avisos(origem=av.CONSISTENCIA) == []
