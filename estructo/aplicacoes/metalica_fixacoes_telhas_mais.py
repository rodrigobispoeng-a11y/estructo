"""AS.2z7: as outras figuras do manual da TP-40, que só vão para a biblioteca de detalhes típicos, porque a obra não tem de onde as tirar: a cumeeira trapezoidal,
a do espigão, o rufo chapéu e os rufos da lateral e do topo contra a platibanda e contra a alvenaria. Medidas em mm. Sem Qt."""
from __future__ import annotations

import math

import numpy as np

from estructo.aplicacoes import metalica_telha_detalhes as mt
from estructo.aplicacoes.metalica_figuras import (
    EM_X,
    ZERO,
    Cena,
    angulo,
    chapa,
    contorno,
    cota_ao_lado,
    dobras,
    em_coluna,
    fita,
    fita_cortada,
    massa,
    montar,
    mover,
    terca,
)
from estructo.aplicacoes.metalica_fixacoes_telhas import (
    DA_BEIRA,
    GRAUS_DA_CUMEEIRA,
    MIUDO,
    NA_PERSPECTIVA,
    NO_CORTE,
    Telha,
    _agua,
    _rufo_cortado,
    dentes,
)
from estructo.aplicacoes.metalica_folha import (
    COTA_2,
    N_CHAPA,
    N_CONCRETO,
    N_OCULTA,
    N_PERFIL,
    N_QUADRO,
    _Folha,
)
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import fixacoes_fechamento as fx

COMPR = 1180.0
RAIZ = math.sqrt(0.5)
NO_TELHADO = 5 / 75                                          # 1:75
TIJOLO, FIADA = 190.0, 65.0


# --- cumeeira trapezoidal ---------------------------------------------------------------------------------------------
def cumeeira_trapezoidal(f: _Folha, t: Telha, x0: float, y0: float) -> None:
    """«Cumeeira trapezoidal»: a peça com as ondas da telha, 300 de cada lado, sobre a fita e costurada na onda alta."""
    aba, n, g = fx.ABA_TRAPEZOIDAL, fx.costura_no_transpasse(t.p), max(t.graus, GRAUS_DA_CUMEEIRA)
    r, a, b = math.radians(g), -t.alem, t.util + t.alem

    def peca(sobe: float, a=a, b=b) -> list:
        """As duas abas, encontradas no plano da cumeeira."""
        linha = t.linha(a, b)
        return [mover(chapa([[(x, z * math.tan(r), z) for x, z in linha], [(x, -aba, z) for x, z in linha]], tipo="rufo"), _agua(g, s), (0.0, 0.0, sobe)) for s in (-1.0, 1.0)]

    def espaco(f, x, y):
        c, compr, sobe, apoio, da_fita = Cena(), 760.0, 480.0, 150.0, aba - 20.0
        altos, baixos = [], []
        for lado in (-1.0, 1.0):
            R = _agua(g, lado)
            c.por(mover(terca(t.perfil, -apoio, a - 60.0, b + 60.0, -1.0), R), mover(t.corpo(a, b, -compr, -4.0), R), *(mover(w, R) for w in fita(t.linha(a, b), -da_fita, 30.0)))
            baixos.append([c.parafuso(R @ (q, -apoio, t.e), 0.0, t.no_apoio.compr, R @ (0, 0, 1)) for q in t.nas_baixas()])
            altos.append([c.parafuso(R @ (q, -da_fita, t.h + 1.0) + (0.0, 0.0, sobe), 0.0, 20.0, R @ (0, 0, 1)) for q in t.nas_altas(n)])
        c.por(*peca(sobe))
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DA_BEIRA)
        R = _agua(g, 1.0)
        em_coluna(f, caixa, [([fx.COSTURA.texto, f"{n:02d}x POR TELHA EM CADA ABA"], em(altos[1][-1]), 1.0), (["CUMEEIRA TRAPEZOIDAL"], em(R @ (b, -0.5 * aba, t.h) + (0, 0, sobe)), 1.0),
                             ([fx.FITA_DO_TRANSPASSE], em(R @ (b, -da_fita, t.linha(b - 1, b)[-1][1])), 1.0), ([t.no_apoio.texto, "FIXAR NA ONDA BAIXA"], em(baixos[0][0]), -1.0),
                             (["COSTURAR NA ONDA ALTA"], em(altos[0][0]), -1.0), ([f"TERÇA {t.perfil.nome}"], em(R @ (b + 60.0, -apoio - 0.5 * t.perfil.b, -0.5 * t.perfil.h)), 1.0)])

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        h, fim = t.h, 430.0
        for lado in (-1.0, 1.0):
            def q(a, b, lado=lado):
                return (lado * (a * math.cos(r) + b * math.sin(r)), -a * math.sin(r) + b * math.cos(r))
            for v in (0.0, h):
                f.reta(N_CHAPA, q(4.0, v), q(fim, v))
                f.reta(N_CHAPA, q(-(v + 2.0) * math.tan(r), v + 2.0), q(aba, v + 2.0))               # a cumeeira, por cima nas duas alturas
            f.reta(N_CHAPA, q(4.0, 0.0), q(4.0, h))
            f.reta(N_CHAPA, q(aba, 2.0), q(aba, h + 2.0))
            mt.quebra(f, q(fim, 0.0), q(fim, h))
            f.anel(N_PERFIL, [q(150.0 + a, b - 1.0) for a, b in contorno(t.perfil, True)])
            normal = np.subtract(q(0, 1), q(0, 0))
            mt.parafuso(f, q(150.0, 3.0), normal, t.no_apoio.compr + 4.0)
            k = aba - 18.0
            fita_cortada(f, [q(k - 11.1, 2.5), q(k - 11.1, h), q(k + 11.1, h), q(k + 11.1, 2.5)])
            mt.parafuso(f, q(k, h + 2.5), normal, fx.COSTURA.compr, fx.COSTURA.d)
            notas = [([t.no_apoio.texto, "NA ONDA BAIXA"], q(150.0 + 6.0, 7.0), 1.0), ([fx.FITA_DO_TRANSPASSE], q(k + 9.0, 0.4 * h), 1.0)] if lado > 0 else \
                [([fx.COSTURA.texto, "NA ONDA ALTA"], q(k + 6.0, h + 8.0), -1.0), (["CUMEEIRA TRAPEZOIDAL"], q(0.35 * aba, h + 3.0), -1.0)]
            em_coluna(f, (-fim, -fim * math.sin(r), fim, h), notas)

    def perfil(f, x, y):
        f.em(x, y, NO_CORTE)
        c, s, h = math.cos(r), math.sin(r), t.h
        f.anel(N_CHAPA, [(0.0, 0.0), (aba * c, -aba * s), (aba * c - h * s, -aba * s - h * c), (0.0, -h / c), (-aba * c + h * s, -aba * s - h * c), (-aba * c, -aba * s)])
        f.medida((-aba * c, -aba * s), (0.0, 0.0), (-s, c), COTA_2, f"{aba:.0f}")
        f.medida((0.0, 0.0), (aba * c, -aba * s), (s, c), COTA_2, f"{aba:.0f}")
        angulo(f, (0.0, -h / c), (-aba * c, -h / c - aba * s), (aba * c, -h / c - aba * s), f"{180 - 2 * g:.0f}°")

    def encaixe(f, x, y):
        c, a, b = Cena(), -60.0, 1.35 * t.passo
        c.por(*peca(0.0, a, b), *peca(130.0, a + t.passo, b + t.passo))
        altos = [c.parafuso(_agua(g, s) @ (t.passo, 20.0 - aba, t.h) + (0.0, 0.0, 131.0), 40.0, 22.0, grosso=fx.COSTURA.d, furos=[_agua(g, s) @ (t.passo, 20.0 - aba, t.h + 1.0)]) for s in (-1.0, 1.0)]
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DA_BEIRA)
        em_coluna(f, caixa, [(["UMA ONDA DE UMA", "SOBRE A OUTRA"], em(altos[1]), 1.0)])
    montar(f, x0, y0, [[("PERSPECTIVA", espaco), ("ENCAIXE DAS PEÇAS", encaixe)], [("CORTE NA CUMEEIRA", corte), ("PERFIL DA CUMEEIRA", perfil)]])


# --- espigão -------------------------------------------------------------------------------------------------------------
def espigao(f: _Folha, t: Telha, x0: float, y0: float) -> None:
    """«Cumeeira lisa para espigão»: a peça lisa de 290 + 290 com bainhas, a massa debaixo das beiras e o telhado de quatro águas."""
    aba, g = fx.ABA_DO_ESPIGAO, 12.0
    r = math.radians(g)
    c_, s_ = aba * math.cos(r), aba * math.sin(r)

    def espaco(f, x, y):
        c, compr = Cena(), 1120.0
        c.por(chapa([[(v, -c_, -s_), (v, 0.0, 0.0), (v, c_, -s_)] for v in (0.0, compr)], tipo="rufo"))
        for s in (-1.0, 1.0):
            c.por(vs.prisma([(s * (c_ - 12.0), -s_ - 11.0), (s * c_, -s_ - 11.0), (s * c_, -s_ - 3.0), (s * (c_ - 12.0), -s_ - 1.0)], 0.0, compr, EM_X, ZERO, tipo="massa"))
        altos = [c.parafuso((60.0 + fx.CADA_COSTURA * i, s * (c_ - 40.0), -s_ + 40.0 * math.tan(r)), 45.0, fx.COSTURA.compr, grosso=fx.COSTURA.d) for s in (-1.0, 1.0) for i in range(3)]
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DA_BEIRA)
        a, b = (em((60.0 + fx.CADA_COSTURA * i, 40.0 - c_, -s_ + 8.0)) for i in (0, 1))
        cota_ao_lado(f, a, b, np.multiply(1.0, np.subtract(em((0, -170.0, 0)), em((0, 0, 0)))), f"{fx.CADA_COSTURA:.0f}")
        em_coluna(f, caixa, [([fx.COSTURA.texto, f"01x A CADA {fx.CADA_COSTURA:.0f} mm, NA ONDA ALTA"], em(altos[5]), 1.0), (["CUMEEIRA LISA"], em((compr, 0.45 * c_, -0.45 * s_)), 1.0),
                             ([fx.MASSA, "AO LONGO DAS DUAS BEIRAS"], em((0.45 * compr, -c_, -s_ - 7.0)), -1.0)])

    def telhado(f, x, y):
        larga, funda, alto = 5600.0, 4000.0, 620.0
        m = funda / 2
        A, B, C, D = (np.array(v) for v in ((0.0, 0.0, 0.0), (larga, 0.0, 0.0), (larga, funda, 0.0), (0.0, funda, 0.0)))
        E, F = np.array((m, m, alto)), np.array((larga - m, m, alto))
        cena = Cena().por(vs.corpo([np.array(v) for v in ((A, B, F, E), (B, C, F), (C, D, E, F), (D, A, E), (D, C, B, A))], tipo="telha"))
        em, caixa = cena.desenhar(f, NO_TELHADO, x, y, (-48.0, 40.0))
        for p0, p1, q0, q1 in ((A, B, E, F), (D, C, E, F), (B, C, F, F), (A, D, E, E)):        # as ondas, pela água abaixo, do espigão ao beiral
            comp = math.dist(p0, p1)
            u, n = (p1 - p0) / comp, round(comp / 200.0)
            for k in range(1, n):
                s = comp * k / n
                alcanca = min(1.0, s / m, (comp - s) / m)
                sobe = (q0 - p0) - np.dot(q0 - p0, u) * u
                f.reta(N_QUADRO, em(p0 + s * u), em(p0 + s * u + alcanca * sobe))
        for a, b in ((A, E), (B, F), (C, F), (D, E), (E, F)):                                  # as peças, com a emenda a cada 2,8 m
            d = np.cross(b - a, (0.0, 0.0, 1.0))
            d = d / np.linalg.norm(d) * 70.0
            for s in (-1.0, 1.0):
                f.reta(N_CHAPA, em(a + s * d), em(b + s * d))
            n = max(2, round(math.dist(a, b) / 700.0))
            for k in range(1, n):
                p = a + (b - a) * k / n
                f.reta(N_CHAPA, em(p - d), em(p + d))
        meio = (B + F) / 2
        em_coluna(f, caixa, [(["CUMEEIRA LISA NO ESPIGÃO", f"TRANSPASSE DE {fx.DO_RUFO:.0f} mm"], em(meio), 1.0), (["CUMEEIRA"], em((E + F) / 2), 1.0), (["CAIMENTO DA TELHA"], em((A + B) / 2 + (0, 700.0, 217.0)), -1.0)])

    def perfil(f, x, y):
        f.em(x, y, NO_CORTE)
        dobras(f, [(-c_, -s_), (0.0, 0.0), (c_, -s_)], 1.0, {1: "VAR."}, (0, -1), diz_bainha=True)
    montar(f, x0, y0, [[("PERSPECTIVA", espaco), ("PERFIL DA CUMEEIRA", perfil)], [("TELHADO DE QUATRO ÁGUAS", telhado)]])


# --- rufo chapéu ------------------------------------------------------------------------------------------------------------
def rufo_chapeu(f: _Folha, t: Telha, x0: float, y0: float) -> None:
    """«Rufo chapéu ou capeamento»: a tampa com 10 % de caimento, 180 e 150 nos lados e as pingadeiras de 20."""
    fora, dentro, pinga = fx.RUFO_CHAPEU
    g, alta = pinga * RAIZ, t.alta
    nucleo = 150.0                                           # a estrutura entre as duas telhas
    larga = nucleo + 2 * alta + 8.0
    cai = 0.1 * larga
    m = larga / 2
    pontos = [(-m - g, -fora - g), (-m, -fora), (-m, 0.0), (m, -cai), (m, -cai - dentro), (m + g, -cai - dentro - g)]
    topo = -cai - 8.0

    def espaco(f, x, y):
        c = Cena()
        linha = t.linha(0.0, COMPR)
        for s in (-1.0, 1.0):
            c.por(chapa([[(v, s * (nucleo / 2 + 2.0 + z), w) for v, z in linha] for w in (topo, -620.0)], (0.0, -s * 2.0, 0.0)))
        for z in (topo, topo - 200.0):
            c.por(vs.prisma([(nucleo / 2 * a, z + b) for a, b in ((-1, 0), (1, 0), (1, -45), (0.96, -45), (0.96, -4), (-0.96, -4), (-0.96, -45), (-1, -45))], 0.0, COMPR + 40.0, EM_X, ZERO, tipo="apoio"))
        c.por(chapa([[(v, a, b) for a, b in pontos] for v in (-20.0, COMPR + 20.0)], (0.0, 0.5, -1.6), "rufo"))
        q = [c.parafuso((60.0 + fx.CADA_COSTURA * i, -m - 1.0, -0.6 * fora), 0.0, 20.0, (0.0, -1.0, 0.0), vezes=1.6) for i in range(3)]
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DA_BEIRA)
        a, b = (em((60.0 + fx.CADA_COSTURA * i, -m, -0.6 * fora)) for i in (0, 1))
        cota_ao_lado(f, a, b, (0.0, 260.0), f"{fx.CADA_COSTURA:.0f}")
        em_coluna(f, caixa, [([fx.COSTURA.texto, f"01x A CADA {fx.CADA_COSTURA:.0f} mm", "DOS DOIS LADOS"], em(q[2]), 1.0), (["RUFO CHAPÉU"], em((0.9 * COMPR, 0.0, -cai / 2)), 1.0),
                             (["TELHA DA PAREDE"], em((120.0, -nucleo / 2 - alta, -500.0)), -1.0), (["TELHA DE DENTRO"], em((COMPR, nucleo / 2 + alta, -420.0)), 1.0)])

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        fundo = -330.0
        for s in (-1.0, 1.0):
            a, b = s * (nucleo / 2 + 2.0), s * (nucleo / 2 + 2.0 + alta)
            for v in (a, b):
                f.reta(N_CHAPA, (v, topo), (v, fundo))
            f.reta(N_CHAPA, (a, topo), (b, topo))
            mt.quebra(f, (min(a, b), fundo), (max(a, b), fundo))
            for v in (nucleo / 2, nucleo / 2 - 4.0):
                f.reta(N_PERFIL, (s * v, topo), (s * v, fundo))
        f.reta(N_PERFIL, (-nucleo / 2, topo), (nucleo / 2, topo))
        mt.quebra(f, (-nucleo / 2, fundo), (nucleo / 2, fundo))
        z, w = topo - 170.0, nucleo / 2 - 4.0                # a guia, de topo
        f.anel(N_PERFIL, [(-w, z), (w, z), (w, z - 60.0), (w - 12.0, z - 60.0), (w - 12.0, z - 56.0), (w - 4.0, z - 56.0), (w - 4.0, z - 4.0), (-w + 4.0, z - 4.0), (-w + 4.0, z - 56.0), (-w + 12.0, z - 56.0),
                           (-w + 12.0, z - 60.0), (-w, z - 60.0)])
        _rufo_cortado(f, pontos, True, True)
        z = -cai - 0.6 * dentro
        mt.parafuso(f, (-m - 1.0, z), (-1.0, 0.0), fx.COSTURA.compr, fx.COSTURA.d)
        mt.parafuso(f, (m + 1.0, z), (1.0, 0.0), fx.COSTURA.compr, fx.COSTURA.d)
        em_coluna(f, (-m - g, fundo, m + g, 0.0), [(["RUFO CHAPÉU"], (0.3 * m, -0.65 * cai + 1.0), 1.0), ([fx.COSTURA.texto, "01x A CADA 500 mm"], (m + 8.0, z), 1.0), (["MONTANTE"], (-nucleo / 2 + 2.0, fundo + 40.0), -1.0),
                                                   (["INCLINAÇÃO DE 10 %", "PARA DENTRO"], (-0.5 * m, -0.25 * cai + 1.0), -1.0)])

    def perfil(f, x, y):
        f.em(x, y, MIUDO)
        dobras(f, pontos, 1.0, {1: "135°", 4: "135°"}, (0, -1), {2: "X"}, troca=(0, 1, 3, 4))
    montar(f, x0, y0, [[("PERSPECTIVA", espaco)], [("CORTE NO CAPEAMENTO", corte), ("PERFIL DO RUFO", perfil)]])


# --- rufos contra a parede ------------------------------------------------------------------------------------------------------
def tijolos(f: _Folha, em, x0: float, x1: float, z0: float, z1: float, comeca: int = 0) -> None:
    """As fiadas de uma face da alvenaria: `em(x, z)` leva o ponto da face ao desenho."""
    n = int((z1 - z0) / FIADA)
    for k in range(n + 1):
        z = z1 - k * FIADA
        if 0 < k:
            f.reta(N_QUADRO, em(x0, z), em(x1, z))
        x = x0 + TIJOLO * (0.5 if (k + comeca) % 2 else 1.0)
        while x < x1 - 1.0:
            f.reta(N_QUADRO, em(x, z), em(x, max(z - FIADA, z0)))
            x += TIJOLO


def contra_a_parede(f: _Folha, t: Telha, x0: float, y0: float, topo: bool, alvenaria: bool) -> None:
    """Os rufos «lateral inferior» e «de topo dentado», para a platibanda de telha e para a alvenaria. No lado, as ondas correm com a parede; no topo, morrem nela,
    e a aba é dentada."""
    deita, sobe = (fx.DEITA_NO_TOPO if topo else fx.DEITA_NO_LADO), (fx.SOBE_NA_ALVENARIA if alvenaria else fx.SOBE_NA_PLATIBANDA)
    dente = fx.DENTE if topo and not alvenaria else fx.PINGADEIRA
    g, v = dente * RAIZ, fx.PINGADEIRA * RAIZ
    pontos = [(-deita - g, -g), (-deita, 0.0), (0.0, 0.0), (0.0, sobe), *([(v, sobe + v)] if alvenaria else [])]
    meia = 500 * t.p.crista
    encosta = meia + 6.0
    h = t.h + 3.0                                            # a face de cima da telha; a parede começa em y = 0
    crista = -deita + 45.0 if topo else -encosta - t.passo
    afasta = 6.0                                             # a telha da platibanda, à frente da aba que sobe

    def espaco(f, x, y):
        c = Cena()
        if topo:
            c.por(chapa([[(a, w, z) for a, z in t.linha(0.0, COMPR)] for w in (-780.0, -4.0)]))
            c.por(chapa([[(a, b, h + z) for b, z in pontos[1:]] for a in (0.0, COMPR)], (0.0, 1.2, -1.6), "rufo"))
            c.por(*dentes(t, 0.0, COMPR, lambda a, z: (a, -deita - (t.h - z), h + z - t.h), (0.0, 1.5, 0.0)))
        else:
            ini = -3.3 * t.passo - meia
            c.por(chapa([[(a, w - encosta, z) for w, z in t.linha(ini, meia)] for a in (0.0, COMPR)]))
            c.por(chapa([[(a, b, h + z) for b, z in pontos] for a in (0.0, COMPR)], (0.0, 1.2, -1.6), "rufo"))
        altos = [c.parafuso((60.0 + fx.CADA_COSTURA * i, crista, h), 50.0, fx.COSTURA.compr, grosso=fx.COSTURA.d) for i in range(3)]
        if alvenaria:
            c.por(vs.prisma([(2.0, -60.0), (142.0, -60.0), (142.0, 430.0), (2.0, 430.0)], -140.0, COMPR + 60.0, EM_X, ZERO, tipo="parede"))
            na_parede = [c.parafuso((60.0 + fx.CADA_COSTURA * i, -1.0, h + sobe - 25.0), 0.0, 20.0, (0.0, -1.0, 0.0), vezes=1.3) for i in range(3)]
        else:
            linha = t.linha(0.0, COMPR)
            c.por(chapa([[(a, -afasta - z, w) for a, z in linha] for w in (560.0, h + 14.0)], (0.0, 2.0, 0.0)))
            z = h + 0.72 * sobe
            c.por(vs.prisma([(2.0, z + 35.0), (62.0, z + 35.0), (62.0, z + 20.0), (59.0, z + 20.0), (59.0, z + 32.0), (5.0, z + 32.0), (5.0, z - 32.0), (59.0, z - 32.0), (59.0, z - 20.0), (62.0, z - 20.0),
                             (62.0, z - 35.0), (2.0, z - 35.0)], -110.0, COMPR + 110.0, EM_X, ZERO, tipo="apoio"))
            vales = [(i + 0.5) * t.passo for i in range(int(COMPR / t.passo))]
            na_parede = [c.parafuso((q, -afasta - 1.0, z), 0.0, 20.0, (0.0, -1.0, 0.0), vezes=1.3) for q in (vales[0], min(vales, key=lambda q: abs(q - vales[0] - fx.CADA_NA_LONGARINA)))]
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DA_BEIRA)
        a, b = (em((60.0 + fx.CADA_COSTURA * i, crista, h)) for i in (0, 1))
        d = np.subtract(em((0.0, -330.0, 0.0)), em((0.0, 0.0, 0.0)))
        cota_ao_lado(f, a, b, d, f"{fx.CADA_COSTURA:.0f}")
        if alvenaria:
            cume = h + sobe + 12.0
            tijolos(f, lambda a, z: em((a, 2.0, z)), -140.0, COMPR + 60.0, cume, 430.0)
            tijolos(f, lambda a, z: em((COMPR + 60.0, 2.0 + a, z)), 0.0, 140.0, -60.0, 430.0, 1)
            for z in (cume - 7.0, cume - 4.0, cume - 1.0):   # a massa no rasgo
                f.reta(N_OCULTA, em((0.0, 0.0, z)), em((COMPR, 0.0, z)))
            cota_ao_lado(f, *(em((60.0 + fx.CADA_COSTURA * i, 0.0, h + sobe - 25.0)) for i in (0, 1)), (0.0, 130.0), f"{fx.CADA_COSTURA:.0f}")
            notas = [([fx.MASSA, "NO RASGO DA PAREDE"], em((0.0, 0.0, cume - 4.0)), -1.0), ([fx.NA_ALVENARIA, f"01x A CADA {fx.CADA_COSTURA:.0f} mm"], em(na_parede[0]), -1.0)]
        else:
            for z in (h, h + sobe):                          # a aba que sobe por trás da telha da platibanda
                f.reta(N_OCULTA, em((0.0, 0.0, z)), em((COMPR, 0.0, z)), False)
            cota_ao_lado(f, em(na_parede[0]), em(na_parede[1]), (0.0, 150.0), f"{fx.CADA_NA_LONGARINA:.0f}")
            notas = [([t.no_apoio.texto, f"01x A CADA {fx.CADA_NA_LONGARINA:.0f} mm"], em(na_parede[0]), -1.0), (["TELHA DA PLATIBANDA"], em((COMPR, -afasta, 470.0)), 1.0)]
        em_coluna(f, caixa, [*notas, ([fx.COSTURA.texto, f"01x A CADA {fx.CADA_COSTURA:.0f} mm", "NA ONDA ALTA"], em(altos[2]), 1.0),
                             (["RUFO DENTADO" if topo else "RUFO"], em((0.8 * COMPR, -0.9 * deita, h)), 1.0)])

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        ini = -deita - g - 70.0
        if topo:
            for z in (0.0, t.h):
                f.reta(N_CHAPA, (ini, z), (-4.0, z))
            f.reta(N_CHAPA, (-4.0, 0.0), (-4.0, t.h))
        else:
            f.prim(N_CHAPA, "Polilinha", [f.p((a - encosta, z)) for a, z in t.linha(min(ini, -encosta - 1.6 * t.passo) + encosta, meia)])
            ini = min(ini, -encosta - 1.6 * t.passo)
        mt.quebra(f, (ini, -8.0), (ini, t.h + 4.0))
        _rufo_cortado(f, [(a, h + b) for a, b in pontos], dente == fx.PINGADEIRA, not alvenaria)
        mt.parafuso(f, (crista, h + 1.0), (0.0, 1.0), fx.COSTURA.compr, fx.COSTURA.d)
        alto = h + sobe + 130.0
        if alvenaria:
            fundo, larga, z = -60.0, 190.0, h + sobe - 25.0
            f.reta(N_CONCRETO, (2.0, fundo), (2.0, h + sobe))
            f.reta(N_CONCRETO, (2.0, h + sobe + 8.0), (2.0, alto))
            f.reta(N_CONCRETO, (2.0, h + sobe), (2.0 + v + 4.0, h + sobe + v + 2.0))
            f.reta(N_CONCRETO, (2.0, h + sobe + 8.0), (2.0 + v, h + sobe + v + 8.0))
            f.reta(N_CONCRETO, (2.0 + larga, fundo), (2.0 + larga, alto))
            for w in (fundo, alto):
                mt.quebra(f, (2.0, w), (2.0 + larga, w))
            tijolos(f, lambda a, z: (2.0 + a, z), 0.0, larga, fundo, alto)
            massa(f, (0.0, h + sobe + 6.0), 4.0)
            mt.parafuso(f, (-1.0, z), (-1.0, 0.0), 32.0, 5.0)
            notas = [([fx.MASSA, "NO RASGO DA PAREDE"], (-3.0, h + sobe + 8.0), -1.0), ([fx.NA_ALVENARIA, f"01x A CADA {fx.CADA_COSTURA:.0f} mm"], (-8.0, z), -1.0), (["ALVENARIA"], (2.0 + 0.7 * larga, 0.5 * alto), 1.0)]
            direita = 2.0 + larga
        else:
            fundo, larga, z = -60.0, 150.0, h + 0.72 * sobe
            for w in (-afasta, -afasta - t.alta):
                f.reta(N_CHAPA, (w, h + 14.0), (w, alto))
            f.reta(N_CHAPA, (-afasta, h + 14.0), (-afasta - t.alta, h + 14.0))
            mt.quebra(f, (-afasta - t.alta, alto), (-afasta, alto))
            for w in (2.0, 6.0, larga - 4.0, larga):
                f.reta(N_PERFIL, (w, fundo), (w, alto))
            for w in (fundo, alto):
                mt.quebra(f, (2.0, w), (larga, w))
            a, b = z + 35.0, z - 35.0                        # a longarina entre os montantes
            f.anel(N_PERFIL, [(6.0, a), (larga - 4.0, a), (larga - 4.0, b), (larga - 16.0, b), (larga - 16.0, b + 4.0), (larga - 8.0, b + 4.0), (larga - 8.0, a - 4.0), (10.0, a - 4.0), (10.0, b + 4.0), (18.0, b + 4.0), (18.0, b),
                               (6.0, b)])
            mt.parafuso(f, (-afasta + 1.0, z), (-1.0, 0.0), t.no_apoio.compr + 8.0)
            notas = [([t.no_apoio.texto, f"01x A CADA {fx.CADA_NA_LONGARINA:.0f} mm"], (-afasta - 6.0, z), -1.0), (["MONTANTE"], (larga - 2.0, alto - 40.0), 1.0), (["LONGARINA"], (larga - 6.0, z), 1.0),
                     (["TELHA DA PLATIBANDA"], (-afasta - t.alta, alto - 30.0), -1.0)]
            direita = larga
        em_coluna(f, (ini, fundo, direita, alto), [*notas, (["RUFO DENTADO" if topo else "RUFO"], (-0.45 * deita, h + 1.0), -1.0),
                                                   ([fx.COSTURA.texto, f"01x A CADA {fx.CADA_COSTURA:.0f} mm", "NA ONDA ALTA"], (crista - 3.0, h - 16.0), -1.0)])

    def perfil(f, x, y):
        f.em(x, y, MIUDO)
        dobras(f, pontos, 1.0, {1: "135°", 2: "VAR.", **({3: "135°"} if alvenaria else {})}, ([0] if dente == fx.PINGADEIRA else []) + ([] if alvenaria else [-1]), troca=(2,), longe=(1, 2) if alvenaria else (1,))
    montar(f, x0, y0, [[("PERSPECTIVA", espaco), ("PERFIL DO RUFO", perfil)], [("CORTE NA PAREDE", corte)]])


FIGURAS = {
    "CUMEEIRA TRAPEZOIDAL": ("CUMEEIRA-TRAPEZOIDAL", cumeeira_trapezoidal),
    "CUMEEIRA LISA PARA ESPIGÃO": ("ESPIGAO", espigao),
    "RUFO CHAPÉU": ("RUFO-CHAPEU", rufo_chapeu),
    "RUFO LATERAL NA PLATIBANDA": ("RUFO-LATERAL-PLATIBANDA", lambda f, t, x, y: contra_a_parede(f, t, x, y, False, False)),
    "RUFO LATERAL NA ALVENARIA": ("RUFO-LATERAL-ALVENARIA", lambda f, t, x, y: contra_a_parede(f, t, x, y, False, True)),
    "RUFO DE TOPO NA PLATIBANDA": ("RUFO-TOPO-PLATIBANDA", lambda f, t, x, y: contra_a_parede(f, t, x, y, True, False)),
    "RUFO DE TOPO NA ALVENARIA": ("RUFO-TOPO-ALVENARIA", lambda f, t, x, y: contra_a_parede(f, t, x, y, True, True)),
}
