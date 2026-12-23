"""MF.8: o consolo dimensionado na calculadora de consolo (`estructo.concreto.consolo`) como modelo 2D de elementos finitos,
com a armadura do detalhe, para ver as tensões e a carga última. Eixo x a partir da face do pilar, z a partir da base do consolo.

O dimensionamento não informa o pilar: são hipóteses deste modelo um trecho de pilar acima e outro abaixo do consolo, a base
engastada, o topo preso na horizontal (o pilar continua), e barras verticais nas duas faces que resistem com folga ao momento do
consolo, para o limite ser o do consolo e não o do pilar."""
from __future__ import annotations

import math

from estructo.mef import modelo as mo

PERMANENTE, VARIAVEL, ULTIMA, SERVICO = "Permanente", "Variável", "ELU do consolo", "Serviço"
CHAPA = 0.02                                           # m, chapa de apoio sobre o consolo
FOLGA_PILAR = 1.5                                      # aço do pilar sobre o que o momento do consolo pede
PHI_PILAR = 20.0
BORDA = 0.005                                          # m, até onde vão os estribos do pilar: o cobrimento sem aço nenhum se
                                                       # soltaria do modelo, que não tem resistência à tração no concreto


def _ret(x0, z0, x1, z1):
    return [(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)]


def modelo(r) -> mo.Modelo:
    """`r`: `ResultadoConsolo`. As ações são as características dele, com a horizontal mínima; o ELU leva γn·γf."""
    d = r.dados
    c, h, L, bp = d.cobrimento, d.h, d.comprimento, d.pilar
    trecho = max(bp, 0.6 * h, 0.30)
    conc = mo.concreto(d.fck)
    m = mo.Modelo(f"Consolo {d.nome}", mo.PLANO,
                  materiais=[conc, mo.Material("Aço das chapas", 210000.0, 0.3, 0.0)],
                  secoes=[mo.SecaoBarra("20 × 50", conc.nome)],
                  espessuras=[mo.Espessura("Consolo e pilar", conc.nome, d.b), mo.Espessura("Chapa", "Aço das chapas", d.b)],
                  casos=[mo.Caso(PERMANENTE), mo.Caso(VARIAVEL, mo.VARIAVEL)],
                  armado=mo.ConcretoArmado())
    m.nova_area(_ret(-bp, -trecho, 0, h + trecho), "Consolo e pilar")
    m.nova_area([(0, 0, 0), (L, 0, d.h_misula), (L, 0, h), (0, 0, h)] if d.h_misula > 0 else _ret(0, 0, L, h), "Consolo e pilar")
    # a carga entra pela chapa, do tamanho da almofada quando há
    meia = min(d.almofada.a / 2 if d.almofada else 0.075, d.a, L - d.a)
    x0, x1 = d.a - meia, d.a + meia
    m.nova_area(_ret(x0, h, x1, h + CHAPA), "Chapa")
    m.nova_area(_ret(-bp, -trecho - CHAPA, 0, -trecho), "Chapa")       # nas pontas do pilar, a chapa ancora as barras dele
    m.nova_area(_ret(-bp, h + trecho, 0, h + trecho + CHAPA), "Chapa")
    base = [m.ponto_em((x, 0, -trecho - CHAPA)) for x in (-bp, 0)]
    topo = [m.ponto_em((x, 0, h + trecho + CHAPA)) for x in (-bp, 0)]
    m.vinculos_linha = [mo.VinculoLinha(*base, (True, False, True, False, False, False)),
                        mo.VinculoLinha(*topo, (True, False, False, False, False, False))]
    cima = [m.ponto_em((x, 0, h + CHAPA)) for x in (x0, x1)]
    face = [m.ponto_em((x, 0, h)) for x in (x0, x1)]
    for caso, v, hor in ((PERMANENTE, d.fg, d.hg), (VARIAVEL, d.fq, d.hk - d.hg)):
        for pts, q in ((cima, (0.0, 0.0, -v / (x1 - x0))), (face, (hor / (x1 - x0), 0.0, 0.0))):
            if any(q):                                 # a horizontal na face do consolo, onde o dimensionamento a põe
                m.cargas_linha.append(mo.CargaLinha(caso, *pts, q, q))
    g = d.gama_n * d.gama_f
    m.combinacoes = [mo.Combinacao(ULTIMA, mo.ELU, {PERMANENTE: g, VARIAVEL: g}),
                     mo.Combinacao(SERVICO, mo.ELS, {PERMANENTE: 1.0, VARIAVEL: 1.0})]

    def barra(a, b, phi, n=2, vezes=0, passo=(0.0, 0.0, 0.0)):
        m.nova_armadura((a[0], 0, a[1]), (b[0], 0, b[1]), phi, n, vezes, passo)
    fundo = -bp + c
    barra((fundo, r.d), (L - c, r.d), r.phi, r.n)
    for y in r.y_costura:
        if r.fim_costura(y) > 0:
            barra((fundo, y), (r.fim_costura(y), y), r.phi_cost)
    for x in r.x_estribos:
        barra((x, h - c - r.altura_estribo(x)), (x, h - c), r.phi_transv)
    x_ext = L - c                                      # barra construtiva: ao longo da mísula e em pé na ponta
    tang = d.h_misula / L
    sob = c * math.hypot(1.0, tang)
    barra((max(fundo, -0.35), tang * max(fundo, -0.35) + sob), (x_ext, tang * x_ext + sob), 10.0)
    barra((x_ext, tang * x_ext + sob), (x_ext, h - c), 10.0)
    # pilar: hipótese (ver o cabeçalho)
    fyd = m.armado.fyk / m.armado.gama_s * 1000.0
    momento = g * (d.fk * (d.a + bp / 2) + d.hk * h)
    area = FOLGA_PILAR * momento / (0.8 * bp * fyd) + 0.004 * d.b * bp
    n = max(2, math.ceil(area / (math.pi * (PHI_PILAR / 1000) ** 2 / 4)))
    ci = min(c + PHI_PILAR / 2000 + 0.01, bp / 4)
    for x in (-ci, -bp + ci):
        barra((x, -trecho), (x, h + trecho), PHI_PILAR, n)
    for z0, z1 in ((-trecho + 0.05, -0.05), (h + 0.05, h + trecho - 0.05)):
        k = max(1, math.ceil((z1 - z0) / 0.10))
        barra((-bp + BORDA, z0), (-BORDA, z0), 10.0, 2, k, (0.0, 0.0, (z1 - z0) / k))
    m.malha.tamanho = round(min(max(h / 12.0, 0.02), 0.10), 3)
    return m
