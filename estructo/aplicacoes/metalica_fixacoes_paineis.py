"""AS.2z7: as figuras de montagem do Isofachada, iguais às dos manuais (`modelo.fixacoes_fechamento`), com o painel em pé como o programa assenta: a fixação em
perspectiva, no corte e vista de cima, o pé no piso ou suspenso, o topo, o canto e a emenda. Medidas em mm. Sem Qt."""
from __future__ import annotations

import numpy as np

from estructo.aplicacoes import metalica_telha_detalhes as mt
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_figuras import (
    EM_X,
    ESCALA,
    ZERO,
    Cena,
    contorno,
    cota_ao_lado,
    da_obra,
    dobras,
    em_coluna,
    fita_cortada,
    grossa,
    isolante,
    massa,
    montar,
    painel_em_pe,
    rebite,
    tabela,
)
from estructo.aplicacoes.metalica_folha import (
    COTA_1,
    COTA_2,
    N_CHAPA,
    N_CONCRETO,
    N_FURO,
    N_PERFIL,
    N_QUADRO,
    _Folha,
    _mm,
)
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import fixacoes_fechamento as fx

DE_FORA = (-120.0, 27.0)     # a face de fora à direita e o encaixe à esquerda
NA_PERSPECTIVA, MIUDO, GRANDE = 5 / 15, 1.0, 2.0             # 1:15, 1:5 e 1:2,5
DE_FRENTE = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])            # o eixo do parafuso de fora para dentro
ESPESSURAS = (50, 70, 100)


class Painel:
    """As medidas do painel de um grupo de macros."""

    def __init__(self, xs, perfil) -> None:
        d = self.d = xs[0]
        self.xs, self.perfil = xs, perfil
        self.e, self.util, self.rb = 1000 * (d.p.variante.nucleo or d.p.variante.e), 1000 * d.p.produto.util, fx.rb(d.p.produto)
        self.parafuso = fx.do_painel(fx.NO_ENCAIXE_RB, d.p.variante) if self.rb else fx.NO_CLIPE
        self.clipe = f"CLIPE PAINEL {_mm(self.e)} mm"
        self.aba_do_canto = next((1000 * x.aba for d in xs for x, _m in d.arremates if x.tipo == ar.CANTOS), fx.CANTONEIRA)

    def corpos(self, z1: float, z2: float, x0: float = 0.0) -> list:
        """O painel em pé, com a borda do encaixe do lado de quem olha: y = 0 é a face de dentro e −e a de fora."""
        borda, _b = bordas(self.e, self.rb)
        return [vs.prisma([*((x0 - x, y) for x, y in borda), (x0 + self.util, -self.e), (x0 + self.util, 0.0)], z1, z2, tipo="painel")]

    def frisos(self, f: _Folha, em, z1: float, z2: float, x0: float = 0.0) -> None:
        """As nervuras finas da face de fora."""
        n = round(self.util / 50.0)
        for k in range(1, n):
            x = x0 + self.util * k / n
            f.reta(N_QUADRO, em((x, -self.e, z1)), em((x, -self.e, z2)))


def bordas(e: float, sem_clipe: bool) -> tuple[list, list]:
    """Do encaixe, com a face de dentro em y = 0 e a de fora em y = −e: a borda do painel já montado e a do seguinte, de dentro para fora."""
    if sem_clipe:
        return ([(30.0, 0.0), (30.0, -8.0), (38.0, -8.0), (38.0, -16.0), (26.0, -16.0), (26.0, 14.0 - e), (-6.0, 14.0 - e), (-6.0, -e)],
                [(33.0, 0.0), (33.0, -5.0), (41.0, -5.0), (41.0, -19.0), (30.0, -19.0), (30.0, 5.0 - e), (-3.0, 5.0 - e), (-3.0, -e)])
    return ([(32.0, 0.0), (32.0, -8.0), (0.0, -8.0), (0.0, 8.0 - e), (11.0, 8.0 - e), (11.0, 4.0 - e), (-6.0, 4.0 - e), (-6.0, -e)],
            [(36.0, 0.0), (36.0, -20.0), (5.0, -20.0), (5.0, 12.0 - e), (15.0, 12.0 - e), (15.0, 1.5 - e), (-3.0, 1.5 - e), (-3.0, -e)])


def _na_longarina(f: _Folha, p: Painel, z: float) -> tuple:
    """No corte em pé, a longarina por dentro do painel, com o clipe por trás e os dois parafusos. Devolve (o alvo do parafuso, o do clipe)."""
    f.anel(N_PERFIL, [(b - 1.0, z + a) for a, b in contorno(p.perfil)])
    return _presa(f, p, z)


def _presa(f: _Folha, p: Painel, z: float) -> tuple:
    """O clipe e os dois parafusos na longarina com o meio em z."""
    if p.rb:
        for v in (-18.0, 18.0):
            mt.parafuso(f, (p.e - 14.0, z + v), (1.0, 0.0), p.parafuso.compr)
        return (p.e - 9.0, z + 18.0), None
    m = fx.DO_CLIPE / 2
    f.anel(N_PERFIL, [(9.0, z - m), (p.e - 4.0, z - m), (p.e - 4.0, z + m), (9.0, z + m)])
    f.reta(N_PERFIL, (11.0, z - m), (11.0, z + m))
    f.reta(N_PERFIL, (p.e - 12.0, z - m), (p.e - 12.0, z + m))
    for v in (-18.0, 18.0):
        mt.parafuso(f, (11.0, z + v), (1.0, 0.0), p.parafuso.compr)
    return (17.0, z + 18.0), (p.e - 4.0, z - 0.7 * m)


def _larga(p: Painel) -> list[tuple[float, float]]:
    """O contorno da longarina da emenda: a da obra ou, se a mesa dela é menor do que a do manual, com a do manual."""
    k = max(1.0, fx.MESA_NA_EMENDA / p.perfil.b)
    return [(a * k, b) for a, b in contorno(p.perfil)]


def _mesa(f: _Folha, p: Painel, z: float) -> None:
    """A menor mesa da longarina, no corte em pé."""
    x, m = -p.perfil.h - 1.0, p.perfil.b / 2
    f.medida((x, z - m), (x, z + m), (-1.0, 0.0), COTA_1, f"MÍN. {fx.MESA_DO_PAINEL:.0f}")


def _consumo(p: Painel) -> list[str]:
    return [p.parafuso.texto, "02x POR PAINEL" if p.rb else "02x POR CLIPE"]


# --- fixação ----------------------------------------------------------------------------------------------------------
def fixacao(f: _Folha, p: Painel, x0: float, y0: float) -> list:
    """Manual vertical, «Detalhe de fixação dos painéis»: a perspectiva com os clipes à vista no encaixe, o corte A-A e a vista de cima."""
    e, alto, zs = p.e, 1900.0, (350.0, 1500.0)

    def espaco(f, x, y):
        c = Cena().por(*p.corpos(0.0, alto))
        h = p.perfil.h
        for z in zs:
            c.por(vs.prisma([(-b + 1.0, z + a) for a, b in contorno(p.perfil)], -330.0, p.util + 90.0, EM_X, ZERO, tipo="apoio"))
            m = fx.DO_CLIPE / 2
            if not p.rb:
                c.por(vs.prisma([(-x, y) for x, y in ((28.0, -9.0), (28.0, -11.0), (3.0, -11.0), (3.0, 9.0 - e), (12.0, 9.0 - e), (12.0, 7.0 - e), (0.5, 7.0 - e), (0.5, -9.0))], z - m, z + m, tipo="clipe"))
            for v in (-20.0, 20.0):
                c.parafuso((-12.0 if p.rb else -16.0, 14.0 - e if p.rb else -11.0, z + v), 0.0, 20.0, (0.0, -1.0, 0.0), vezes=1.2)
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DE_FORA)
        p.frisos(f, em, 0.0, alto)
        a, b = (em((-330.0, 1.0, z)) for z in zs)
        cota_ao_lado(f, a, b, (-50.0, -20.0), "VÃO DO CATÁLOGO")
        notas = [([mt.caixa_alta(p.d)], em((p.util, -e, 0.75 * alto)), 1.0), ([f"LONGARINA {p.perfil.nome}"], em((p.util + 90.0, 0.5 * h, zs[0])), 1.0)]
        notas.append((["02 PARAFUSOS" if p.rb else "CLIPE E 02 PARAFUSOS", "EM CADA LONGARINA"], em((-16.0, -14.0, zs[1])), -1.0))
        em_coluna(f, caixa, notas)

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        painel_em_pe(f, e, -150.0, 150.0, cortado=(True, True))
        parafuso, clipe = _na_longarina(f, p, 0.0)
        _mesa(f, p, 0.0)
        notas = [(_consumo(p), parafuso, 1.0)]
        if clipe:
            notas.append(([p.clipe, "01x EM CADA LONGARINA"], clipe, 1.0))
        em_coluna(f, (-p.perfil.h, -150.0, e, 150.0), notas)
    vista, itens = _de_cima(p)
    montar(f, x0, y0, [[("PERSPECTIVA", espaco), ("CORTE A-A", corte)], [("VISTA DE CIMA", vista)]])
    return itens


def _de_cima(p: Painel) -> tuple:
    """O encontro de dois painéis na mesa da longarina, com o clipe, o parafuso e a massa. Devolve (o desenho, os itens)."""
    e, sem_clipe, k, m = p.e, p.rb, GRANDE, 95.0
    cordoes = [(-4.5, -e + 1.0), (28.0, 9.0 - e), (34.5, -6.5)] if sem_clipe else [(-4.5, -e + 1.0)]

    def desenhar(f, x, y):
        f.em(x, y, k)
        a, b = bordas(e, sem_clipe)
        for borda, ponta in ((a, -m), (b, m)):
            f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in [(ponta, 0.0), *borda, (ponta, -e)]])
            mt.quebra(f, (ponta, -e - 3.0), (ponta, 3.0))
        isolante(f, -m + 2, -8.0, -e + 2, -2.0)
        isolante(f, 46.0, m - 2, -e + 2, -2.0)
        for y in (0.6, 3.25):                                    # a mesa da longarina
            f.reta(N_PERFIL, (-m, y), (m, y))
        for q in (-m, m):
            mt.quebra(f, (q, 0.6), (q, 32.0))
        if sem_clipe:
            mt.parafuso(f, (12.0, 14.0 - e), (0.0, -1.0), p.parafuso.compr)
            alvo = (12.0, 9.0 - e)
        else:
            grossa(f, N_PERFIL, [(28.0, -9.0), (1.0, -9.0), (1.0, 7.0 - e), (12.5, 7.0 - e), (12.5, 2.5 - e)], 1.5)
            mt.parafuso(f, (16.0, -10.0), (0.0, -1.0), p.parafuso.compr)
            alvo = (16.0, -15.0)
        for q in cordoes:
            massa(f, q, 1.8)
        notas = [(_consumo(p), alvo, 1.0), ([fx.MASSA, f"{len(cordoes):02d} {'CORDÕES' if len(cordoes) > 1 else 'CORDÃO'} NO ENCAIXE"], cordoes[0], -1.0), ([f"LONGARINA {p.perfil.nome}"], (-0.6 * m, 20.0), -1.0)]
        if not sem_clipe:
            notas.append(([p.clipe, "01x POR PAINEL", "EM CADA LONGARINA"], (12.5, 5.0 - e), 1.0))
        em_coluna(f, (-m, -e, m, 30.0), notas)
        f.medida((-m, 0.0), (-m, -e), (-1.0, 0.0), COTA_1, _mm(e))
        for y, s in ((34.0, 1.0), (-e - 8.0, -1.0)):             # por onde passa o corte A-A
            u = ESCALA / k
            f.reta(N_PERFIL, (16.0, y), (16.0, y + 5.0 * s * u))
            f.anel(N_QUADRO, [(16.0, y + 5.0 * s * u), (12.0 * u / 2.5 + 16.0, y + 4.0 * s * u), (12.0 * u / 2.5 + 16.0, y + 6.0 * s * u)])
            f.texto(N_QUADRO, "A", f.p((16.0 - 2.5 * u, y + 4.0 * s * u)))
    itens = [(p.parafuso.texto, "Longarina, no encaixe" if sem_clipe else "Clipe na longarina", "02x por painel em cada longarina"), (fx.MASSA, "Encaixe dos painéis", f"{len(cordoes):02d} {'cordões' if len(cordoes) > 1 else 'cordão'}")]
    return desenhar, ([] if sem_clipe else [(f"Clipe painel {_mm(e)} mm", "Encaixe, em cada longarina", "01x por painel")]) + itens


# --- pé, topo e canto ---------------------------------------------------------------------------------------------------
def no_chao(f: _Folha, p: Painel, x0: float, y0: float) -> list:
    """Manual vertical, «Acabamento inferior piso»: o painel no perfil U, preso ao rebaixo do piso com bucha, na perspectiva e no corte."""
    e, aba, sobe = p.e, fx.ABA_DO_U, 45.0
    compr = 900.0

    def espaco(f, x, y):
        c = Cena()
        ini, a = -230.0, -130.0
        piso = [(-e - 110.0, -90.0), (-e - 110.0, -2.0), (8.0, -2.0), (8.0, sobe), (330.0, sobe), (330.0, -90.0)]
        c.por(vs.prisma(piso, ini - 40.0, compr + 60.0, EM_X, ZERO, tipo="piso"))
        u = [(1.5, aba), (1.5, -1.5), (-e - 1.5, -1.5), (-e - 1.5, aba), (-e, aba), (-e, 0.0), (0.0, 0.0), (0.0, aba)]
        c.por(vs.prisma(u, ini, compr, EM_X, ZERO, tipo="clipe"))
        borda, _b = bordas(e, p.rb)
        c.por(vs.prisma([*((a + 130.0 - q, v) for q, v in borda), (compr, -e), (compr, 0.0)], 1.0, 520.0, tipo="painel"))
        c.parafuso((ini + 90.0, -e / 2, 0.0), 0.0, 20.0, vezes=1.6)
        rebites = [c.parafuso((v, -e - 1.5, 0.6 * aba), 0.0, 10.0, (0.0, -1.0, 0.0), vezes=1.0) for v in (100.0, 300.0, 500.0, 700.0)]
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DE_FORA)
        n = round((compr) / 50.0)
        for k in range(1, n):
            f.reta(N_QUADRO, em((compr * k / n, -e, aba)), em((compr * k / n, -e, 520.0)))
        em_coluna(f, caixa, [([mt.caixa_alta(p.d)], em((compr, -e, 400.0)), 1.0), ([fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm"], rebites_em(em, rebites), 1.0),
                             (["PARAFUSO COM BUCHA S8"], em((ini + 90.0, -e / 2, 8.0)), -1.0)])

    def rebites_em(em, rebites):
        return em(rebites[-1])

    def corte(f, x, y):
        f.em(x, y, GRANDE)
        painel_em_pe(f, e, 3.0, 110.0)
        caixa, notas = o_do_piso(f, p)
        em_coluna(f, (*caixa, 110.0), notas)
        f.medida((0.0, 110.0), (e, 110.0), (0.0, 1.0), COTA_1, _mm(e))
    montar(f, x0, y0, [[("PERSPECTIVA", espaco), ("CORTE NO PISO", corte)]])
    return [(f"Perfil U {aba:.0f}x{_mm(e)}x{aba:.0f} mm", "Pé no piso", "01 peça a cada 3 m"), ("Parafuso com bucha S8", "Pé no piso", f"01x a cada {fx.CADA_BUCHA:.0f} mm"),
            (fx.REBITE, "Pé no piso, nas duas abas" if p.rb else "Pé no piso, por fora", f"01x a cada {fx.CADA_REBITE:.0f} mm"), (fx.MASSA, "Pé no piso", "Ao longo do perfil")]


def o_do_piso(f: _Folha, p: Painel) -> tuple:
    """No corte, o perfil U no rebaixo do piso, com a bucha, os rebites e a massa. Devolve ((x0, y0, x1) do piso, as chamadas)."""
    e, aba, sobe = p.e, fx.ABA_DO_U, 45.0
    grossa(f, N_PERFIL, [(-1.0, aba), (-1.0, 0.0), (e + 1.0, 0.0), (e + 1.0, aba)], 0.8)
    a, b = -60.0, e + 30.0
    for q, v in (((a, sobe), (-6.0, sobe)), ((-6.0, sobe), (-6.0, -1.5)), ((-6.0, -1.5), (b, -1.5))):
        f.reta(N_CONCRETO, q, v)
    mt.quebra(f, (a, -62.0), (a, sobe))
    mt.quebra(f, (b, -62.0), (b, -1.5))
    mt.quebra(f, (a, -62.0), (b, -62.0))
    mv.hachura(f, [(a, -62.0), (b, -62.0), (b, -1.5), (-6.0, -1.5), (-6.0, sobe), (a, sobe)], "Diagonal", 2.0, [], N_QUADRO)
    f.anel(N_FURO, [(e / 2 - 4, -2.0), (e / 2 + 4, -2.0), (e / 2 + 4, -42.0), (e / 2 - 4, -42.0)])
    mt.parafuso(f, (e / 2, 0.5), (0.0, 1.0), 40.0, 4.8)
    rebite(f, (e + 1.5, 11.0), (1.0, 0.0))
    if p.rb:                                                 # no Isofachada comum, o manual só rebita a aba de fora
        rebite(f, (-1.5, 11.0), (-1.0, 0.0))
    massa(f, (e + 2.0, aba + 2.0), 2.2)
    massa(f, (e - 8.0, -1.0), 1.4)
    return (a, -62.0, b), [([fx.MASSA, "POR FORA E DEBAIXO DO PERFIL"], (e + 3.0, aba + 3.0), 1.0),
                           ([fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm" + " EM CADA ABA" * p.rb], (e + 3.0, 11.0), 1.0), ([f"PERFIL U {aba:.0f}x{_mm(e)}x{aba:.0f} mm"], (e + 1.0, 1.0), 1.0),
                           (["PARAFUSO COM BUCHA S8", f"01x A CADA {fx.CADA_BUCHA:.0f} mm"], (e / 2 + 4.0, -30.0), 1.0)]


def o_do_pe(f: _Folha, p: Painel) -> list:
    """No corte, o perfil com pingadeira da ponta suspensa. Devolve as chamadas."""
    e = p.e
    grossa(f, N_PERFIL, [(-1.0, 30.0), (-1.0, 0.0), (e + 1.0, 0.0), (e + 1.0, -20.0)], 1.2)
    f.reta(N_PERFIL, (e + 2.5, -20.0), (e + 2.5, 30.0))
    rebite(f, (-1.5, 20.0), (-1.0, 0.0))
    massa(f, (e + 2.5, 33.0), 2.5)
    massa(f, (-2.0, 33.0), 2.5)
    return [([fx.MASSA, "AO LONGO DO PERFIL"], (e + 4.0, 34.0), 1.0), (["PERFIL DO PÉ COM PINGADEIRA"], (e + 2.0, -12.0), 1.0), ([fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm"], (-3.0, 20.0), -1.0)]


def o_do_topo(f: _Folha, p: Painel) -> list:
    """No corte, o perfil do topo, com a tampa em y = 0. Devolve as chamadas."""
    e = p.e
    grossa(f, N_PERFIL, [(-1.5 if x == 0 else x + 1.5, y) for x, y in fx.perfil_do_alto(e)], 1.2)
    rebite(f, (-2.0, -42.0), (-1.0, 0.0))
    massa(f, (-2.5, -54.0), 2.5)
    massa(f, (e + 2.5, -104.0), 2.5)
    return [(["PERFIL DO TOPO"], (e + 21.0, -14.0), 1.0), ([fx.MASSA, "AO LONGO DO PERFIL"], (e + 4.0, -105.0), 1.0), ([fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm"], (-4.0, -42.0), -1.0)]


def suspenso(f: _Folha, p: Painel, x0: float, y0: float) -> list:
    """Manual vertical, «Acabamento inferior para painel com início suspenso»: a última longarina, o perfil do pé e as dobras dele."""
    e, contorno_do_pe = p.e, fx.perfil_do_pe(p.e)
    z = fx.ALEM_DO_PAINEL - 60.0

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        painel_em_pe(f, e, 2.0, z + 130.0)
        parafuso, clipe = _na_longarina(f, p, z)
        do_perfil = o_do_pe(f, p)
        _mesa(f, p, z)
        base = z - p.perfil.b / 2
        f.medida((-p.perfil.h * 0.55, 0.0), (-p.perfil.h * 0.55, base), (-1.0, 0.0), 0.5, f"MÁX. {fx.ALEM_DO_PAINEL:.0f}")
        f.reta(N_QUADRO, (-p.perfil.h * 0.55, 0.0), (-6.0, 0.0))
        notas = [(_consumo(p), parafuso, 1.0), *do_perfil]
        if clipe:
            notas.append(([p.clipe, "01x EM CADA LONGARINA"], clipe, 1.0))
        em_coluna(f, (-p.perfil.h, -20.0, e, z + 130.0), notas)

    def perfil(f, x, y):
        f.em(x, y, GRANDE)
        g = 1.4
        for a, b in (((0.0, 30.0), (0.0, 0.0)), ((0.0, 0.0), (e, 0.0)), ((e, 30.0), (e, -20.0)), ((e - g, 0.0), (e - g, -20.0)), ((e - g, -20.0), (e, -20.0)), ((g, 30.0), (g, 30.0 - fx.BAINHA)),
                     ((0.0, 30.0), (g, 30.0)), ((e - g, 30.0), (e - g, 30.0 - fx.BAINHA)), ((e - g, 30.0), (e, 30.0))):
            f.reta(N_CHAPA, a, b)
        f.medida((0.0, 0.0), (0.0, 30.0), (-1.0, 0.0), COTA_1, "30")
        f.medida((g, 30.0 - fx.BAINHA), (g, 30.0), (1.0, 0.0), COTA_1 - 1.0, _mm(fx.BAINHA))
        f.medida((0.0, 0.0), (e, 0.0), (0.0, -1.0), COTA_2 + 1.0, f"A = {_mm(e)}")
        f.medida((e, -20.0), (e, 0.0), (1.0, 0.0), COTA_1, "20")
        f.medida((e, -20.0), (e, 30.0), (1.0, 0.0), COTA_2, "50")

    def desenv(f, x, y):
        f.em(x, y, MIUDO)
        tabela(f, 0.0, 0.0, ("ESPESSURA", "A", "DESENV."), [(str(v), str(v), _mm(fx.desenvolvimento(fx.perfil_do_pe(v), 2))) for v in ESPESSURAS], da_obra(e, ESPESSURAS))
    montar(f, x0, y0, [[("CORTE NO PÉ SUSPENSO", corte)], [("PERFIL DO PÉ", perfil), ("TABELA DO PERFIL", desenv)]])
    return [(f"Perfil do pé com pingadeira, desenv. {fx.desenvolvimento(contorno_do_pe, 2):.0f} mm", "Ponta suspensa", "01 peça a cada 3 m"), (fx.REBITE, "Ponta suspensa, por dentro", f"01x a cada {fx.CADA_REBITE:.0f} mm"),
            (fx.MASSA, "Ponta suspensa", "Ao longo das duas abas")]


def topo(f: _Folha, p: Painel, x0: float, y0: float) -> list:
    """Manual vertical, «Acabamento superior no painel»: a última longarina, o perfil do topo e as dobras dele."""
    e, do_topo = p.e, fx.perfil_do_alto(p.e)
    z = 60.0 - fx.ALEM_DO_PAINEL

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        painel_em_pe(f, e, z - 130.0, -5.0, cortado=(True, False))
        parafuso, clipe = _na_longarina(f, p, z)
        do_perfil = o_do_topo(f, p)
        _mesa(f, p, z)
        alto = z + p.perfil.b / 2
        m = -p.perfil.h * 0.55
        f.medida((m, alto), (m, 0.0), (-1.0, 0.0), 0.5, f"MÁX. {fx.ALEM_DO_PAINEL:.0f}")
        f.reta(N_QUADRO, (m, 0.0), (-6.0, 0.0))
        notas = [*do_perfil, (_consumo(p), parafuso, 1.0)]
        if clipe:
            notas.append(([p.clipe, "01x EM CADA LONGARINA"], clipe, 1.0))
        em_coluna(f, (-p.perfil.h, z - 130.0, e + 20.0, 0.0), notas)

    def perfil(f, x, y):
        f.em(x, y, GRANDE)
        dobras(f, do_topo, 1.0, {}, (0,), {1: f"A = {_mm(e + 20.0)}"}, troca=(4,), diz_bainha=True)

    def desenv(f, x, y):
        f.em(x, y, MIUDO)
        tabela(f, 0.0, 0.0, ("ESPESSURA", "A", "DESENV."), [(str(v), str(v + 20), _mm(fx.desenvolvimento(fx.perfil_do_alto(v), 1))) for v in ESPESSURAS], da_obra(e, ESPESSURAS))
    montar(f, x0, y0, [[("CORTE NO TOPO", corte)], [("PERFIL DO TOPO", perfil), ("TABELA DO PERFIL", desenv)]])
    return [(f"Perfil do topo, desenv. {fx.desenvolvimento(do_topo, 1):.0f} mm", "Topo", "01 peça a cada 3 m"), (fx.REBITE, "Topo, por dentro", f"01x a cada {fx.CADA_REBITE:.0f} mm"), (fx.MASSA, "Topo", "Ao longo das duas abas")]


def da_abertura(f: _Folha, p: Painel, x0: float, y0: float) -> list:
    """O perfil da abertura e a pingadeira da verga da obra, com a medida de cada dobra: um par por profundidade da tampa."""
    filas, itens = [], []
    for tampa, marcas in tampas(p).items():
        daqui, abertura, pinga = [], fx.perfil_da_abertura(p.e, tampa), fx.pingadeira_da_verga(p.e, tampa)

        def perfil(f, x, y, pontos=abertura, t=tampa):
            f.em(x, y, GRANDE)
            dobras(f, [(h, u) for u, h in pontos], 1.0, {}, (), {1: f"TAMPA {_mm(t)}"}, troca=(1, 2, 4))

        def pingadeira(f, x, y, pontos=pinga, t=tampa):
            f.em(x, y, GRANDE)
            q = [(h, u) for u, h in pontos]
            dobras(f, [q[0], q[1], q[5], q[6]], 1.0, sem=(1,))
            f.medida(q[2], q[5], (0.0, -1.0), COTA_1)        # da ponta de fora, que não muda com a tampa, até a dobra de 70
            f.medida(q[1], q[5], (0.0, -1.0), COTA_2, f"TAMPA {_mm(t)}")
            grossa(f, N_CHAPA, [q[2], q[3]], 2.4 / f.k)      # a dobra de 70, com a chapa indo e voltando
            f.medida(q[2], q[3], (-1.0, 0.0), COTA_1)
        for tipo, nome, desenhar, pontos, onde in ((ar.CONTORNO, "PERFIL DA ABERTURA", perfil, abertura, "Em volta das aberturas"), (ar.DA_VERGA, "PINGADEIRA DA VERGA", pingadeira, pinga, "Debaixo das vergas")):
            if marcas.get(tipo):
                desenv = _mm(fx.desenvolvimento(pontos))
                daqui.append((f"{' E '.join(sorted(marcas[tipo]))}, {nome}, DESENV. {desenv} mm", desenhar))
                itens.append((f"{nome.capitalize()}, desenv. {desenv} mm", onde, "01 peça a cada 3 m"))
        filas.append(daqui)
    montar(f, x0, y0, filas)
    return itens


def tampas(p: Painel) -> dict:
    """{profundidade da tampa (mm): {tipo do arremate: [as marcas]}} das aberturas da obra."""
    saida: dict = {}
    for d in p.xs:
        for x, marca in d.arremates:
            if x.tipo in (ar.CONTORNO, ar.DA_VERGA):
                do_tipo = saida.setdefault(fx.tampa_da_abertura(p.e, 1000 * d.valores["rufo"]), {}).setdefault(x.tipo, [])
                if marca not in do_tipo:
                    do_tipo.append(marca)
    return saida


def canto(f: _Folha, p: Painel, x0: float, y0: float) -> list:
    """Manual vertical, «Fixação e acabamento de canto externo em 90°»: os painéis cortados a 45°, vistos de cima, com as cantoneiras e as longarinas."""
    e, aba, dentro = p.e, p.aba_do_canto, fx.CANTONEIRA
    h = min(p.perfil.h, 150.0)
    m = max(aba, e + dentro + 30.0, e + 1.25 * h) + 40.0

    def de_cima(f, x, y):
        f.em(x, y, MIUDO)
        for a, b in (((0.0, 0.0), (m, 0.0)), ((e, e), (m, e)), ((0.0, 0.0), (0.0, m)), ((e, e), (e, m)), ((0.0, 0.0), (e, e))):          # a face de fora embaixo e à esquerda
            f.reta(N_CHAPA, a, b)
        mt.quebra(f, (m, -3.0), (m, e + 3.0))
        mt.quebra(f, (-3.0, m), (e + 3.0, m))
        isolante(f, e + 2, m - 2, 2.0, e - 2)
        isolante(f, 2.0, e - 2, e + 2, m - 2)
        for v in (e + 5.0, e + 9.0, e + h - 4.0, e + h):     # as longarinas, uma de topo na outra
            f.reta(N_PERFIL, (e + 5.0, v), (m, v))
        f.reta(N_PERFIL, (e + 5.0, e + 5.0), (e + 5.0, e + h))
        for v in (e + 5.0, e + 9.0, e + 0.75 * h - 4.0, e + 0.75 * h):
            f.reta(N_PERFIL, (v, e + h + 4.0), (v, m))
        f.reta(N_PERFIL, (e + 5.0, e + h + 4.0), (e + 0.75 * h, e + h + 4.0))
        grossa(f, N_PERFIL, [(aba, -2.0), (-2.0, -2.0), (-2.0, aba)], 1.2)
        grossa(f, N_PERFIL, [(e + dentro, e + 2.0), (e + 2.0, e + 2.0), (e + 2.0, e + dentro)], 1.2)
        for q, n in (((aba - 12.0, -2.5), (0.0, -1.0)), ((-2.5, aba - 12.0), (-1.0, 0.0)), ((e + dentro - 10.0, e + 2.5), (0.0, 1.0)), ((e + 2.5, e + dentro - 10.0), (1.0, 0.0))):
            rebite(f, q, n)
        for q in ((aba + 2.0, -2.0), (-2.0, aba + 2.0), (e + dentro + 2.0, e + 2.0), (e + 2.0, e + dentro + 2.0)):
            massa(f, q, 2.5)
        em_coluna(f, (-8.0, -8.0, m, m), [([f"CANTONEIRA DE DENTRO {dentro:.0f}x{dentro:.0f} mm"], (e + 2.0, e + 0.5 * dentro), -1.0), ([fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm EM CADA ABA"], (-5.0, aba - 12.0), -1.0),
                                          ([fx.MASSA, "NA PONTA DAS ABAS"], (-4.0, aba + 4.0), -1.0), ([f"CANTONEIRA DE FORA {aba:.0f}x{aba:.0f} mm"], (-2.5, 0.25 * aba), -1.0),
                                          ([f"LONGARINA {p.perfil.nome}"], (m - 12.0, e + 0.5 * h), 1.0)])
    montar(f, x0, y0, [[("VISTA DE CIMA", de_cima)]])
    return [(f"Cantoneira de fora {aba:.0f}x{aba:.0f} mm", "Canto", "01 por canto"), (f"Cantoneira de dentro {dentro:.0f}x{dentro:.0f} mm", "Canto", "01 por canto"),
            (fx.REBITE, "Canto, em cada aba", f"01x a cada {fx.CADA_REBITE:.0f} mm"), (fx.MASSA, "Canto", "Ao longo das abas")]


# --- emenda ---------------------------------------------------------------------------------------------------------------
def emenda(f: _Folha, p: Painel, x0: float, y0: float) -> list:
    """Manual horizontal, «Emenda com perfil alumínio em estrutura metálica», com o painel em pé: a perspectiva, o corte na longarina e o perfil de alumínio."""
    e, r, m, d = p.e, fx.FRESTA_DA_EMENDA / 2, 130.0, p.d
    x = fx.do_painel(fx.NA_EMENDA_RB if p.rb else fx.PASSANTE, d.p.variante)
    aba, boca, fundo = fx.PERFIL_DA_EMENDA
    larga = max(p.perfil.b, fx.MESA_NA_EMENDA)
    longarina = f"LONGARINA {p.perfil.nome}" if p.perfil.b >= fx.MESA_NA_EMENDA - 0.1 else f"LONGARINA, MESA DE {fx.MESA_NA_EMENDA:.0f} mm"

    def espaco(f, px, py):
        c, alto = Cena(), 620.0
        c.por(*p.corpos(0.0, alto), *p.corpos(alto + 2 * r, 2 * alto + 2 * r))
        z = alto + r
        c.por(vs.prisma([(-b + 1.0, z + a) for a, b in _larga(p)], -260.0, p.util + 90.0, EM_X, ZERO, tipo="apoio"))
        for a, b in ((z - boca / 2 - aba, z - boca / 2), (z - boca / 2, z + boca / 2), (z + boca / 2, z + boca / 2 + aba)):
            c.por(vs.prisma([(-e - 4.0, a), (-e, a), (-e, b), (-e - 4.0, b)], -20.0, p.util, EM_X, ZERO, tipo="clipe"))
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, px, py, DE_FORA)
        p.frisos(f, em, 0.0, z - boca / 2 - aba)
        p.frisos(f, em, z + boca / 2 + aba, 2 * alto + 2 * r)
        em_coluna(f, caixa, [(["PERFIL DE ALUMÍNIO E TAMPA"], em((p.util, -e - 4.0, z)), 1.0), ([longarina], em((-260.0, 0.0, z)), -1.0)])

    def corte(f, px, py):
        f.em(px, py, MIUDO)
        painel_em_pe(f, e, r, m)
        painel_em_pe(f, e, -m, -r, cortado=(True, False))
        f.anel(N_PERFIL, [(b - 1.0, a) for a, b in _larga(p)])
        f.medida((-p.perfil.h - 1.0, -larga / 2), (-p.perfil.h - 1.0, larga / 2), (-1.0, 0.0), COTA_1, f"MÍN. {fx.MESA_NA_EMENDA:.0f}")
        b, t = boca / 2, 2.0
        fora = e + 3.0
        f.anel(N_PERFIL, [(fora, b + aba), (fora + t, b + aba), (fora + t, b), (fora + t - fundo, b), (fora + t - fundo, -b), (fora + t, -b), (fora + t, -b - aba), (fora, -b - aba), (fora, -b - t),
                          (fora - fundo, -b - t), (fora - fundo, b + t), (fora, b + t)])
        f.anel(N_PERFIL, [(fora + t, b - 0.5), (fora + t + 1.5, b - 0.5), (fora + t + 1.5, 0.5 - b), (fora + t, 0.5 - b)])
        mt.parafuso(f, (fora + t - fundo + 1.0, 0.0), (1.0, 0.0), x.compr)
        for y in (b + 0.5 * aba, -b - 0.5 * aba):
            fita_cortada(f, [(e + 0.3, y - 5.0), (e + 0.3, y + 5.0), (fora - 0.3, y + 5.0), (fora - 0.3, y - 5.0)])
        if not p.rb:
            for s in (1.0, -1.0):
                c1, c2 = s * (r + 6.0), s * (r + 66.0)
                f.anel(N_PERFIL, [(9.0, c1), (e - 4.0, c1), (e - 4.0, c2), (9.0, c2)])
                mt.parafuso(f, (11.0, s * (r + 20.0)), (1.0, 0.0), p.parafuso.compr)
        f.medida((e, -r), (e, r), (1.0, 0.0), COTA_2, _mm(2 * r))
        notas = [([fx.FITA_DA_COSTURA], (e + 2.0, b + 0.5 * aba + 4.0), 1.0), (["PERFIL DE ALUMÍNIO E TAMPA"], (fora + t, -b - 0.8 * aba), 1.0),
                 ([f"{x.texto} CABEÇA CHATA COM ASA", f"01x A CADA {fx.CADA_EMENDA:.0f} mm"], (-0.25 * x.compr, 2.0), -1.0)]
        if not p.rb:
            notas += [([p.clipe, "01x EM CADA FIXAÇÃO"], (e - 4.0, r + 60.0), 1.0), (_consumo(p), (17.0, -r - 22.0), 1.0)]
        em_coluna(f, (-p.perfil.h - 45.0, -m, e + 50.0, m), notas)

    def perfil(f, px, py):
        f.em(px, py, GRANDE)
        b, t = boca / 2, 2.0
        f.anel(N_CHAPA, [(-b - aba, 0.0), (-b - t, 0.0), (-b - t, fundo), (b + t, fundo), (b + t, 0.0), (b + aba, 0.0), (b + aba, -t), (b, -t), (b, fundo - t), (-b, fundo - t), (-b, -t), (-b - aba, -t)])
        for q, v in ((-b - aba, -b), (-b, b), (b, b + aba)):
            f.medida((q, fundo), (v, fundo), (0.0, 1.0), COTA_1, _mm(v - q))
        f.medida((b + aba, -t), (b + aba, fundo - t), (1.0, 0.0), COTA_1, _mm(fundo))
    montar(f, x0, y0, [[("PERSPECTIVA", espaco)], [("CORTE NA EMENDA", corte), ("PERFIL DE ALUMÍNIO", perfil)]])
    return [("Perfil de alumínio da emenda e tampa", "Emenda", "01 peça a cada 6 m"), (f"{x.texto}, cabeça chata com asa", "Emenda", f"01x a cada {fx.CADA_EMENDA:.0f} mm"),
            (fx.FITA_DA_COSTURA, "Emenda", "02 linhas"), *([] if p.rb else [(f"Clipe painel {_mm(e)} mm", "Emenda, dos dois lados", "01x por fixação")])]
