"""MF.3: modelos prontos da calculadora de elementos finitos, para começar a partir de um caso parecido. Sem Qt."""
from __future__ import annotations

import math

from estructo.mef import modelo as mo

MOVEL = (False, False, True, False, False, False)


def _fim(m: mo.Modelo) -> mo.Modelo:
    m.combinacoes = mo.combinacoes_nbr8681(m.casos)
    return m


def viga_biapoiada() -> mo.Modelo:
    m = mo.Modelo("Viga biapoiada", mo.PLANO)
    b = m.nova_barra((0, 0, 0), (6, 0, 0))
    m.ponto(b.i).vinculo, m.ponto(b.j).vinculo = mo.ARTICULADO, MOVEL
    m.cargas_barra = [mo.CargaBarra("Permanente", b.id, (0, 0, -15.0)), mo.CargaBarra("Variável", b.id, (0, 0, -8.0))]
    return _fim(m)


def portico_plano() -> mo.Modelo:
    m = mo.Modelo("Pórtico plano de 3 pavimentos", mo.PLANO)
    m.secoes = [mo.SecaoBarra("Pilar 30 × 50", "C30", "retangular", {"b": 0.30, "h": 0.50}),
                mo.SecaoBarra("Viga 20 × 60", "C30", "retangular", {"b": 0.20, "h": 0.60})]
    m.casos.append(mo.Caso("Vento", mo.VARIAVEL, 0.0, (0.6, 0.3, 0.0)))
    xs, zs = (0, 5, 9), (0, 3, 6, 9)
    for x in xs:
        for a, b in zip(zs, zs[1:]):
            m.nova_barra((x, 0, a), (x, 0, b), "Pilar 30 × 50")
        m.ponto(m.ponto_em((x, 0, 0))).vinculo = mo.ENGASTE
    for z in zs[1:]:
        for a, b in zip(xs, xs[1:]):
            v = m.nova_barra((a, 0, z), (b, 0, z), "Viga 20 × 60")
            m.cargas_barra += [mo.CargaBarra("Permanente", v.id, (0, 0, -18.0)), mo.CargaBarra("Variável", v.id, (0, 0, -7.0))]
        m.cargas_ponto.append(mo.CargaPonto("Vento", m.ponto_em((0, 0, z)), (20.0, 0, 0, 0, 0, 0)))
    return _fim(m)


def trelica() -> mo.Modelo:
    m = mo.Modelo("Treliça metálica", mo.PLANO)
    m.secoes = [mo.SecaoBarra("Ø 10 cm", "Aço", "circular", {"d": 0.10})]
    n, a, h = 6, 2.0, 1.8

    def biela(p, q):
        b = m.nova_barra(p, q)
        b.rotula_i = b.rotula_j = True
    for k in range(n):
        biela((k * a, 0, 0), ((k + 1) * a, 0, 0))
        if k:
            biela((k * a, 0, 0), (k * a, 0, h))
        if 1 <= k < n - 1:
            biela((k * a, 0, h), ((k + 1) * a, 0, h))
    biela((0, 0, 0), (a, 0, h))
    biela((n * a, 0, 0), ((n - 1) * a, 0, h))
    for k in range(1, n - 1):
        biela(*(((k * a, 0, h), ((k + 1) * a, 0, 0)) if k < n / 2 else (((k + 1) * a, 0, h), (k * a, 0, 0))))
    m.ponto(m.ponto_em((0, 0, 0))).vinculo = mo.ARTICULADO
    m.ponto(m.ponto_em((n * a, 0, 0))).vinculo = MOVEL
    for k in range(1, n):
        m.cargas_ponto += [mo.CargaPonto("Permanente", m.ponto_em((k * a, 0, h)), (0, 0, -15.0, 0, 0, 0)),
                           mo.CargaPonto("Variável", m.ponto_em((k * a, 0, h)), (0, 0, -10.0, 0, 0, 0))]
    m.malha.divisoes_barra = 1
    return _fim(m)


def viga_parede() -> mo.Modelo:
    m = mo.Modelo("Viga-parede com abertura", mo.PLANO)
    m.nova_area([(0, 0, 0), (0.4, 0, 0), (5.6, 0, 0), (6, 0, 0), (6, 0, 3), (0, 0, 3)])
    m.nova_area([(0.8, 0, 0.6), (2.0, 0, 0.6), (2.0, 0, 1.6), (0.8, 0, 1.6)], abertura=True)
    p = [m.ponto_em((x, 0, z)) for x, z in ((0, 0), (0.4, 0), (5.6, 0), (6, 0), (0, 3), (6, 3))]
    m.vinculos_linha = [mo.VinculoLinha(p[0], p[1], (True, True, True, False, False, False)), mo.VinculoLinha(p[2], p[3], MOVEL)]
    m.cargas_linha = [mo.CargaLinha("Permanente", p[4], p[5], (0, 0, -80.0), (0, 0, -80.0)),
                      mo.CargaLinha("Variável", p[4], p[5], (0, 0, -30.0), (0, 0, -30.0))]
    m.malha.tamanho = 0.10
    return _fim(m)


def consolo() -> mo.Modelo:
    m = mo.Modelo("Consolo curto", mo.PLANO)
    m.espessuras = [mo.Espessura("e = 40 cm", "C30", 0.40)]
    m.nova_area([(0, 0, 0), (0.4, 0, 0), (0.4, 0, 0.9), (0.8, 0, 1.2), (0.8, 0, 1.5), (0.4, 0, 1.5), (0.4, 0, 2.4), (0, 0, 2.4)])
    a, b, c, d = (m.ponto_em((x, 0, z)) for x, z in ((0, 0), (0.4, 0), (0, 2.4), (0.4, 2.4)))
    m.vinculos_linha = [mo.VinculoLinha(a, b, mo.ENGASTE), mo.VinculoLinha(c, d, (True, True, False, False, False, False))]
    e, f = m.ponto_em((0.55, 0, 1.5)), m.ponto_em((0.70, 0, 1.5))
    m.cargas_linha = [mo.CargaLinha("Permanente", e, f, (0, 0, -1800.0), (0, 0, -1800.0)),
                      mo.CargaLinha("Variável", e, f, (200.0, 0, -900.0), (200.0, 0, -900.0))]
    m.malha.tamanho = 0.05
    return _fim(m)


def laje() -> mo.Modelo:
    m = mo.Modelo("Laje com viga de borda e abertura", mo.PLACA)
    m.espessuras = [mo.Espessura("h = 12 cm", "C30", 0.12)]
    ar = m.nova_area([(0, 0, 0), (6, 0, 0), (6, 4.5, 0), (0, 4.5, 0)])
    m.nova_area([(3.5, 1.0, 0), (4.7, 1.0, 0), (4.7, 2.2, 0), (3.5, 2.2, 0)], abertura=True)
    c = ar.pontos
    m.vinculos_linha = [mo.VinculoLinha(c[0], c[1], MOVEL), mo.VinculoLinha(c[1], c[2], mo.ENGASTE),
                        mo.VinculoLinha(c[3], c[0], MOVEL)]
    m.nova_barra((0, 4.5, 0), (6, 4.5, 0))
    m.cargas_area = [mo.CargaArea("Permanente", ar.id, (0, 0, -1.5)), mo.CargaArea("Variável", ar.id, (0, 0, -2.0))]
    m.malha.tamanho = 0.20
    return _fim(m)


def nucleo() -> mo.Modelo:
    m = mo.Modelo("Edifício com lajes, pilares e parede", mo.ESPACIAL)
    m.secoes = [mo.SecaoBarra("Pilar 30 × 40", "C30", "retangular", {"b": 0.30, "h": 0.40}),
                mo.SecaoBarra("Viga 20 × 50", "C30", "retangular", {"b": 0.20, "h": 0.50})]
    m.espessuras = [mo.Espessura("Laje 14 cm", "C30", 0.14), mo.Espessura("Parede 20 cm", "C30", 0.20)]
    m.casos.append(mo.Caso("Vento X", mo.VARIAVEL, 0.0, (0.6, 0.3, 0.0)))
    a, b, h, n = 7.0, 5.0, 3.0, 3
    for k in range(n):
        z0, z1 = k * h, (k + 1) * h
        for x, y in ((a, 0), (a, b)):
            m.nova_barra((x, y, z0), (x, y, z1), "Pilar 30 × 40")
        m.nova_area([(0, 0, z0), (0, b, z0), (0, b, z1), (0, 0, z1)], "Parede 20 cm")
        laj = m.nova_area([(0, 0, z1), (a, 0, z1), (a, b, z1), (0, b, z1)], "Laje 14 cm")
        for p, q in (((0, 0), (a, 0)), ((a, 0), (a, b)), ((a, b), (0, b))):
            m.nova_barra((*p, z1), (*q, z1), "Viga 20 × 50")
        m.cargas_area += [mo.CargaArea("Permanente", laj.id, (0, 0, -2.0)), mo.CargaArea("Variável", laj.id, (0, 0, -2.0))]
        for y in (0, b):
            m.cargas_ponto.append(mo.CargaPonto("Vento X", m.ponto_em((a, y, z1)), (-25.0, 0, 0, 0, 0, 0)))
    m.vinculos_linha = [mo.VinculoLinha(m.ponto_em((0, 0, 0)), m.ponto_em((0, b, 0)), mo.ENGASTE)]
    for y in (0, b):
        m.ponto(m.ponto_em((a, y, 0))).vinculo = mo.ENGASTE
    m.malha.tamanho = 0.40
    return _fim(m)


def galeria() -> mo.Modelo:
    m = mo.Modelo("Seção de galeria enterrada", mo.PLANO, deformacao_plana=True)
    m.espessuras = [mo.Espessura("Faixa de 1 m", "C30", 1.0)]
    m.casos = [mo.Caso("Peso próprio", mo.PERMANENTE, 1.0), mo.Caso("Aterro"), mo.Caso("Tráfego", mo.VARIAVEL)]
    m.nova_area([(0, 0, 0), (3.6, 0, 0), (3.6, 0, 3), (0, 0, 3)])
    n, r = 8, 0.3
    furo = []
    for cx, cz, t0 in ((3.3 - r, 0.3 + r, -90), (3.3 - r, 2.7 - r, 0), (0.3 + r, 2.7 - r, 90), (0.3 + r, 0.3 + r, 180)):
        furo += [(cx + r * math.cos(math.radians(t0 + 90 * k / n)), 0, cz + r * math.sin(math.radians(t0 + 90 * k / n)))
                 for k in range(n + 1)]
    m.nova_area(furo, abertura=True)
    a, b, c, d = (m.ponto_em((x, 0, z)) for x, z in ((0, 0), (3.6, 0), (3.6, 3), (0, 3)))
    m.vinculos_linha = [mo.VinculoLinha(a, b, MOVEL)]
    m.ponto(a).vinculo = mo.ARTICULADO
    m.cargas_linha = [mo.CargaLinha("Aterro", d, c, (0, 0, -36.0), (0, 0, -36.0)),
                      mo.CargaLinha("Aterro", d, a, (18.0, 0, 0), (45.0, 0, 0)),
                      mo.CargaLinha("Aterro", c, b, (-18.0, 0, 0), (-45.0, 0, 0)),
                      mo.CargaLinha("Tráfego", d, c, (0, 0, -20.0), (0, 0, -20.0))]
    m.malha.tamanho = 0.12
    return _fim(m)


def pilar_esbelto() -> mo.Modelo:
    """Dois pilares engastados na base e articulados na viga do topo, com vento: a segunda ordem (P-Δ) pesa."""
    m = mo.Modelo("Pórtico esbelto com P-Δ", mo.PLANO, p_delta=True)
    m.secoes = [mo.SecaoBarra("Pilar 25 × 40", "C30", "retangular", {"b": 0.25, "h": 0.40}),
                mo.SecaoBarra("Viga 20 × 60", "C30", "retangular", {"b": 0.20, "h": 0.60})]
    m.casos.append(mo.Caso("Vento", mo.VARIAVEL, 0.0, (0.6, 0.3, 0.0)))
    for x in (0, 6):
        m.nova_barra((x, 0, 0), (x, 0, 7), "Pilar 25 × 40")
        m.ponto(m.ponto_em((x, 0, 0))).vinculo = mo.ENGASTE
    v = m.nova_barra((0, 0, 7), (6, 0, 7), "Viga 20 × 60")
    v.rotula_i = v.rotula_j = True
    for x in (0, 6):
        m.cargas_ponto += [mo.CargaPonto("Permanente", m.ponto_em((x, 0, 7)), (0, 0, -350.0, 0, 0, 0)),
                           mo.CargaPonto("Variável", m.ponto_em((x, 0, 7)), (0, 0, -100.0, 0, 0, 0))]
    m.cargas_barra.append(mo.CargaBarra("Vento", m.barras[0].id, (3.0, 0, 0)))
    return _fim(m)


def reservatorio() -> mo.Modelo:
    m = mo.Modelo("Reservatório com água", mo.ESPACIAL)
    m.espessuras = [mo.Espessura("Parede 20 cm", "C30", 0.20), mo.Espessura("Fundo 25 cm", "C30", 0.25)]
    m.casos.append(mo.Caso("Água", mo.VARIAVEL, 0.0, (1.0, 1.0, 1.0)))
    a, b, h = 5.0, 3.5, 2.8
    fundo = m.nova_area([(0, 0, 0), (a, 0, 0), (a, b, 0), (0, b, 0)], "Fundo 25 cm")
    m.hidrostaticas.append(mo.Hidrostatica("Água", 2.5, area=fundo.id, inverter=True))
    # o eixo 3 das paredes aponta para −Y ou +X; a água empurra para fora
    for (x0, y0), (x1, y1), fora in (((0, 0), (a, 0), (0, -1)), ((a, 0), (a, b), (1, 0)), ((a, b), (0, b), (0, 1)),
                                     ((0, b), (0, 0), (-1, 0))):
        p = m.nova_area([(x0, y0, 0), (x1, y1, 0), (x1, y1, h), (x0, y0, h)], "Parede 20 cm")
        m.hidrostaticas.append(mo.Hidrostatica("Água", 2.5, area=p.id, inverter=fora in ((0, 1), (-1, 0))))
    for x in (0, a):
        for y in (0, b):
            m.ponto(m.ponto_em((x, y, 0))).vinculo = mo.ARTICULADO
    m.malha.tamanho = 0.25
    return _fim(m)


def bloco_estacas() -> mo.Modelo:
    """Bloco sobre quatro estacas em sólidos: a carga desce do pilar às estacas por dentro do volume."""
    m = mo.Modelo("Bloco sobre quatro estacas", mo.ESPACIAL)

    def quadrado(x, y, z, lx, ly):
        return [(x - lx / 2, y - ly / 2, z), (x + lx / 2, y - ly / 2, z), (x + lx / 2, y + ly / 2, z), (x - lx / 2, y + ly / 2, z)]
    m.novo_solido(quadrado(0, 0, 0, 1.8, 1.8), 0.7)
    pilar = m.novo_solido(quadrado(0, 0, 0.7, 0.6, 0.3), 0.6)
    for x in (-0.6, 0.6):
        for y in (-0.6, 0.6):
            e = m.novo_solido(quadrado(x, y, 0, 0.3, 0.3), -0.5)
            m.vinculos_face.append(mo.VinculoFace(e.id, mo.TOPO, (True, True, True)))
    a = 0.6 * 0.3
    m.cargas_face = [mo.CargaFace("Permanente", pilar.id, mo.TOPO, (0, 0, -1500.0 / a)),
                     mo.CargaFace("Variável", pilar.id, mo.TOPO, (0, 0, -500.0 / a))]
    m.malha.tamanho = 0.10
    return _fim(m)


EXEMPLOS = (("Viga biapoiada", viga_biapoiada), ("Pórtico plano", portico_plano), ("Treliça", trelica),
            ("Viga-parede com abertura", viga_parede), ("Consolo curto", consolo), ("Laje com abertura", laje),
            ("Galeria enterrada (deformação plana)", galeria), ("Edifício 3D com parede", nucleo),
            ("Pórtico esbelto com P-Δ", pilar_esbelto), ("Reservatório com água", reservatorio),
            ("Bloco sobre estacas em sólidos", bloco_estacas))
