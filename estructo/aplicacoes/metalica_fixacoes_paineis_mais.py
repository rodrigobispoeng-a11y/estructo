"""AS.2z7: as outras figuras do manual do Painel Isofachada, que só vão para a biblioteca de detalhes típicos, porque a obra do programa assenta o painel em pé e não
tem de onde as tirar: as dos painéis deitados e, do painel em pé, o topo contra a cobertura, os pilares e o acerto de prumo.

Os cortes se escrevem em (o, s): `o` da face de dentro do painel para fora e `s` ao longo dele. `_Corte` os leva à folha, de pé (o de fora à direita) ou vistos do
alto (o de fora embaixo). Medidas em mm. Sem Qt."""
from __future__ import annotations

import math

import numpy as np

from estructo.aplicacoes import metalica_fixacoes_paineis as mp
from estructo.aplicacoes import metalica_telha_detalhes as mt
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_figuras import (
    EM_X,
    ZERO,
    Cena,
    chapa,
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
    rebite,
    tabela,
)
from estructo.aplicacoes.metalica_fixacoes_paineis import (
    ESPESSURAS,
    GRANDE,
    MIUDO,
    Painel,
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
from estructo.modelo import fixacoes_fechamento as fx

NA_PERSPECTIVA = 0.5                                         # 1:10
RETO, ENCAIXE = "reto", "encaixe"
ESPESSURA = 1.2                                              # dos perfis de chapa fina, para se verem
SUPORTE = 2.0
REBITES = [fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm"]
DE_FORA = (-62.0, 24.0)                                      # a face de fora (y negativo) à vista
LARGO = 90.0                                                 # a alma desenhada do montante
DE_BAIXO, DE_CIMA = (0.0, -1.0), (0.0, 1.0)
DENTRO, FORA = (-1.0, 0.0), (1.0, 0.0)


class _Corte:
    """O desenho de um corte em (o, s). `deitado`: visto do alto."""

    def __init__(self, f: _Folha, deitado: bool = False) -> None:
        self.f, self.deitado, self.notas, self._desde = f, deitado, [], len(f.objetos)

    def q(self, p) -> tuple[float, float]:
        return (p[1], -p[0]) if self.deitado else (p[0], p[1])

    def reta(self, a, b, nivel: int = N_CHAPA, cheia: bool = True) -> None:
        self.f.reta(nivel, self.q(a), self.q(b), cheia)

    def anel(self, pontos, nivel: int = N_PERFIL) -> None:
        self.f.anel(nivel, [self.q(p) for p in pontos])

    def dobrado(self, pontos, e: float = ESPESSURA) -> None:
        grossa(self.f, N_PERFIL, [self.q(p) for p in pontos], e)

    def quebra(self, a, b) -> None:
        mt.quebra(self.f, self.q(a), self.q(b))

    def rebite(self, p, fora) -> None:
        rebite(self.f, self.q(p), self.q(fora))

    def massa(self, *pontos, r: float = 2.2) -> None:
        for p in pontos:
            massa(self.f, self.q(p), r)

    def parafuso(self, p, n, compr: float, d: float = 5.5) -> None:
        mt.parafuso(self.f, self.q(p), self.q(n), compr, d)

    def chato(self, p, n, compr: float, d: float = 5.0) -> None:
        """O de cabeça chata, rente à peça em p."""
        p, n = np.array(p, float), np.array(n, float)
        u = np.array((-n[1], n[0]))
        self.anel([p + 5.0 * u, p - 5.0 * u, p - d / 2 * u - 3.0 * n, p + d / 2 * u - 3.0 * n], N_FURO)
        self.anel([p + d / 2 * u - 3.0 * n, p - d / 2 * u - 3.0 * n, p - d / 2 * u - (compr - 5.0) * n, p - compr * n, p + d / 2 * u - (compr - 5.0) * n], N_FURO)
        for k in range(2, int((compr - 4.0) / 4.0)):
            self.reta(p - d / 2 * u - (4.0 * k) * n, p + d / 2 * u - (4.0 * k - 2.0) * n, N_FURO)

    def medida(self, a, b, lado, longe: float = COTA_1, texto: str | None = None) -> None:
        self.f.medida(self.q(a), self.q(b), self.q(lado), longe, texto)

    def nota(self, textos, p, lado: float = 1.0) -> None:
        self.notas.append((textos, self.q(p), lado))

    def escrever(self, afasta: float = 6.0) -> None:
        f = self.f
        x0, y0, x1, y1 = f.caixa(f.objetos[self._desde:])
        leva = 1000.0 / f.k
        em_coluna(f, ((x0 - f.x0) * leva, (y0 - f.y0) * leva, (x1 - f.x0) * leva, (y1 - f.y0) * leva), self.notas, afasta)

    # --- as peças -----------------------------------------------------------------------------------------------------------
    def painel(self, e: float, a: float, b: float, de: str = RETO, ate: str = RETO, dentro: float = 0.0) -> None:
        """O painel de s = a até b, com a face de dentro em o = `dentro`; cada ponta reta, interrompida ("") ou com a borda do encaixe."""
        de_cima, de_baixo = mp.bordas(e, False)
        pontas = []
        for s, como, borda in ((a, de, de_baixo), (b, ate, de_cima)):
            pontas.append([(dentro - y, s + x) for x, y in borda] if como == ENCAIXE else [(dentro, s), (dentro + e, s)])
        for p, q in ((pontas[0][0], pontas[1][0]), (pontas[0][-1], pontas[1][-1])):
            self.reta(p, q)
        for (s, como), ponta in zip(((a, de), (b, ate)), pontas):
            if como:
                self.f.prim(N_CHAPA, "Polilinha", [self.f.p(self.q(p)) for p in ponta])
            else:
                self.quebra((dentro - 2.0, s), (dentro + e + 2.0, s))
        isolante(self.f, dentro + 1.0, dentro + e - 1.0, a + (22.0 if de == ENCAIXE else 2.0), b - 2.0, lambda v: self.q(v), True)

    def clipe_no_encaixe(self, e: float, s: float, compr: float, dentro: float = 0.0) -> tuple:
        """O clipe na borda do encaixe do painel que acaba em s, com o parafuso. Devolve (alvo do parafuso, alvo do clipe)."""
        self.dobrado([(dentro - y, s + x) for x, y in ((28.0, -9.0), (1.0, -9.0), (1.0, 7.0 - e), (12.5, 7.0 - e), (12.5, 2.5 - e))], 1.5)
        self.parafuso((dentro + 10.0, s + 16.0), FORA, compr)
        return (dentro + 15.0, s + 16.0), (dentro + e - 5.0, s + 12.5)

    def clipe(self, e: float, s: float, compr: float, dentro: float = 0.0) -> tuple:
        """O clipe visto de lado, com os dois parafusos, com o meio em s. Devolve (alvo do parafuso, alvo do clipe)."""
        m = fx.DO_CLIPE / 2
        self.anel([(dentro + 9.0, s - m), (dentro + e - 4.0, s - m), (dentro + e - 4.0, s + m), (dentro + 9.0, s + m)])
        self.reta((dentro + 11.0, s - m), (dentro + 11.0, s + m), N_PERFIL)
        self.reta((dentro + e - 12.0, s - m), (dentro + e - 12.0, s + m), N_PERFIL)
        for v in (-18.0, 18.0):
            self.parafuso((dentro + 11.0, s + v), FORA, compr)
        return (dentro + 17.0, s + 18.0), (dentro + e - 4.0, s - 0.7 * m)

    def em_pe_atras(self, a: float, b: float, o: float = 0.0, h: float = LARGO, cortado=(True, True)) -> None:
        """O montante visto de lado, com a mesa na face o."""
        for v in (-1.0, -4.0, 4.0 - h, 1.0 - h):
            self.reta((o + v, a), (o + v, b), N_PERFIL)
        for s, sim in zip((a, b), cortado):
            if sim:
                self.quebra((o - h, s), (o, s))
            else:
                self.reta((o + 1.0 - h, s), (o - 1.0, s), N_PERFIL)

    def perfil(self, p: Painel, s: float, o: float = 0.0, k: float = 1.0) -> tuple:
        """A seção da barra de apoio, com a mesa na face o e o meio dela em s. Devolve o alvo da chamada, no lado de dentro."""
        self.anel([(o + b - 1.0, s + k * a) for a, b in contorno(p.perfil)])
        return o - p.perfil.h - 1.0, s

    def solido(self, pontos, concreto: bool = False) -> None:
        """A alvenaria ou o concreto cortado."""
        mv.hachura(self.f, [self.q(p) for p in pontos], "Concreto" if concreto else "Diagonal", 1.0 if concreto else 2.0, [], N_QUADRO)
        self.anel(pontos, N_CONCRETO)


def _apoio(p: Painel) -> list[str]:
    return [f"LONGARINA {p.perfil.nome}"]


def _parafusos(p: Painel) -> list[str]:
    return [p.parafuso.texto, "02x POR CLIPE"]


def _clipe(p: Painel) -> list[str]:
    return [p.clipe, "01x EM CADA APOIO"]


def _passante(p: Painel, tabela_=None):
    return fx.do_painel(tabela_ or fx.PASSANTE, p.d.p.variante)


# --- deitados: pé -----------------------------------------------------------------------------------------------------------------
def _inteiro(p: Painel):
    """A seção do painel, de um encaixe ao outro, com o lado de cima e a linha do corte."""
    def desenhar(f, x, y):
        f.em(x, y, 1 / 2)
        c, e, u = _Corte(f), p.e, p.util
        c.painel(e, 0.0, u, ENCAIXE, ENCAIXE)
        c.dobrado([(-v, u + w) for w, v in ((28.0, -9.0), (1.0, -9.0), (1.0, 7.0 - e), (12.5, 7.0 - e), (12.5, 2.5 - e))], 2.0)
        c.medida((e, 0.0), (e, u), FORA, COTA_2, f"LARGURA ÚTIL {_mm(u)}")
        corte = 0.24 * u
        c.reta((-25.0, corte), (e + 25.0, corte), N_QUADRO, False)
        c.medida((0.0, corte), (0.0, u), DENTRO, COTA_2, "CORTAR CONFORME A PAGINAÇÃO")
        for o, t in ((-26.0, "INTERNO"), (e + 26.0, "EXTERNO")):
            f.texto(N_QUADRO, t, f.p((o, 0.5 * corte)), angulo=math.pi / 2)
        o = e + 90.0
        c.reta((o, 0.4 * u), (o, 0.75 * u), N_QUADRO)
        c.anel([(o - 8.0, 0.75 * u), (o + 8.0, 0.75 * u), (o, 0.75 * u + 30.0)], N_QUADRO)
        f.texto(N_QUADRO, "ESTE LADO PARA CIMA", f.p((o + 18.0, 0.57 * u)), angulo=math.pi / 2)
    return desenhar


def pe_no_piso(f: _Folha, p: Painel, x0: float, y0: float) -> None:
    """Horizontal, DET. 01: o painel cortado no perfil U, sobre o piso."""
    e, aba = p.e, fx.ABA_DO_U

    def corte(f, x, y):
        f.em(x, y, GRANDE)
        c = _Corte(f)
        c.solido([(-LARGO - 15.0, -1.5), (e + 40.0, -1.5), (e + 40.0, -70.0), (-LARGO - 15.0, -70.0)], True)
        c.em_pe_atras(0.0, 130.0, -1.5, cortado=(False, True))
        c.painel(e, 3.0, 130.0, RETO, "")
        c.dobrado([(-1.0, aba), (-1.0, 0.0), (e + 1.0, 0.0), (e + 1.0, aba)], 0.8)
        c.anel([(e / 2 - 4, -2.0), (e / 2 + 4, -2.0), (e / 2 + 4, -42.0), (e / 2 - 4, -42.0)], N_FURO)
        c.parafuso((e / 2, 0.5), DE_CIMA, 40.0, 4.8)
        c.rebite((e + 1.5, 11.0), FORA)
        c.rebite((-1.5, 11.0), DENTRO)
        c.massa((e + 2.0, aba + 2.0), (-2.0, aba + 2.0))
        c.massa((e - 8.0, -1.0), r=1.4)
        c.nota([fx.MASSA, "NAS DUAS ABAS E DEBAIXO DO PERFIL"], (e + 3.0, aba + 3.0))
        c.nota([*REBITES[:1], REBITES[1] + " EM CADA ABA"], (e + 3.0, 11.0))
        c.nota([f"PERFIL U {aba:.0f}x{_mm(e)}x{aba:.0f} mm"], (e + 1.0, 1.0))
        c.nota(["PARAFUSO COM BUCHA S8", f"01x A CADA {fx.CADA_BUCHA:.0f} mm"], (e / 2 + 4.0, -30.0))
        c.nota(["MONTANTE"], (-LARGO, 70.0), -1.0)
        c.medida((0.0, 130.0), (e, 130.0), DE_CIMA)
        c.escrever()
    montar(f, x0, y0, [[("CORTE NO PISO", corte), ("SEÇÃO DO PAINEL", _inteiro(p))]])


def _do_suporte(c: _Corte, e: float, alto: float) -> None:
    """O suporte de chapa 2 mm debaixo do painel que começa pelo encaixe, e o perfil do pé por fora."""
    c.dobrado([(1.0, alto - 3.0), (1.0, -3.0), (e - 7.0, -3.0), (e - 7.0, 7.0)], SUPORTE)
    c.dobrado([(-1.0, alto - 2.0), (-1.0, -5.0), (e + 1.0, -5.0), (e + 1.0, -25.0)])
    c.reta((e + 2.6, -25.0), (e + 2.6, 25.0), N_PERFIL)


def _suporte_no_espaco(p: Painel, larga: float, alto: float):
    e = p.e

    def desenhar(f, x, y):
        c = Cena().por(chapa([[(a, 0.0, alto), (a, 0.0, 0.0), (a, -e, 0.0), (a, -e, 10.0)] for a in (0.0, larga)], (0.0, 1.0, -1.0), "clipe"))
        em, caixa = c.desenhar(f, 1.0, x, y, (-40.0, 28.0))
        cota_ao_lado(f, em((0.0, 0.0, alto)), em((larga, 0.0, alto)), (-6.0, 18.0), _mm(larga))
        cota_ao_lado(f, em((larga, 0.0, 0.0)), em((larga, 0.0, alto)), (22.0, 6.0), _mm(alto))
        cota_ao_lado(f, em((0.0, -e, 0.0)), em((0.0, -e, 10.0)), (-16.0, -2.0), "10")
        cota_ao_lado(f, em((larga, -e, 0.0)), em((larga, 0.0, 0.0)), (12.0, -22.0), "PAINEL")
        em_coluna(f, caixa, [([f"SUPORTE, CHAPA {SUPORTE:.2f} mm".replace(".", ",")], em((0.0, 0.0, 0.7 * alto)), -1.0)], 14.0)
    return desenhar


def _suspenso(f: _Folha, p: Painel, x0: float, y0: float, mureta: bool) -> None:
    """Horizontal, DET. 02 e 21: o painel inteiro no suporte preso ao montante ou à mureta."""
    e, (larga, alto) = p.e, (100.0, 100.0) if mureta else (75.0, 50.0)

    def corte(f, x, y):
        f.em(x, y, GRANDE)
        c = _Corte(f)
        alto_ = 170.0 if mureta else 150.0
        if mureta:
            c.solido([(-1.5, -5.0), (-LARGO - 10.0, -5.0), (-LARGO - 10.0, alto_), (-1.5, alto_)], True)
        else:
            c.em_pe_atras(-5.0, alto_, -1.5, cortado=(False, True))
        c.painel(e, 1.0, alto_, ENCAIXE, "")
        _do_suporte(c, e, alto)
        compr, texto, onde = (32.0, [fx.TAPPER, "02x POR SUPORTE"], 17.0) if mureta else (19.0, ['PFS 12-14x3/4"', "02x POR SUPORTE"], 27.0 - 10.0)
        c.parafuso((2.0, onde), FORA, compr)
        c.rebite((-1.6, alto - 12.0), DENTRO)
        c.massa((-1.0, alto + 1.0), (e + 2.5, 28.0))
        c.nota(texto, (7.0, onde))
        c.nota([fx.MASSA, "AO LONGO DO PERFIL"], (e + 4.0, 29.0))
        c.nota(["PERFIL DO PÉ COM PINGADEIRA"], (e + 2.0, -16.0))
        c.nota([f"SUPORTE {_mm(larga)}x{_mm(alto)}xPAINEL", "01x EM CADA APOIO"], (e - 12.0, -3.5), -1.0)
        c.nota(REBITES, (-3.5, alto - 12.0), -1.0)
        c.nota(["MURETA DE CONCRETO" if mureta else "MONTANTE"], (-LARGO - 10.0 * mureta, 0.8 * alto_), -1.0)
        c.medida((0.0, alto_), (e, alto_), DE_CIMA)
        c.escrever()
    montar(f, x0, y0, [[("CORTE NO PÉ SUSPENSO", corte), ("SUPORTE", _suporte_no_espaco(p, larga, alto))]])


def _suspenso_cortado(f: _Folha, p: Painel, x0: float, y0: float, mureta: bool) -> None:
    """Horizontal, DET. 03 e 22: o painel cortado, com o parafuso que o atravessa e o perfil do pé que o esconde."""
    e = p.e

    def corte(f, x, y):
        f.em(x, y, GRANDE)
        c, alto = _Corte(f), 150.0
        if mureta:
            c.solido([(-1.5, 0.0), (-LARGO - 10.0, 0.0), (-LARGO - 10.0, alto), (-1.5, alto)], True)
        else:
            c.em_pe_atras(0.0, alto, -1.5, cortado=(False, True))
        c.painel(e, 1.5, alto, RETO, "")
        c.dobrado([(-0.9, 42.0), (-0.9, 0.0), (e + 17.0, 0.0)])
        c.dobrado([(e + 1.0, 54.0), (e + 1.0, 34.0), (e + 17.0, 20.0), (e + 17.0, -20.0)])
        x_ = _passante(p)
        compr = fx.TAPPER_PASSANTE[round(e)] if mureta and round(e) in fx.TAPPER_PASSANTE else x_.compr
        texto = [fx.tapper_passante(e)] if mureta else [x_.texto]
        c.parafuso((e, 15.0), FORA, compr, 6.3 if mureta else 5.5)
        c.rebite((-1.4, 33.0), DENTRO)
        c.massa((-1.8, 44.5), (e + 2.0, 56.0))
        c.nota([*texto, "02x EM CADA APOIO"], (e + 5.0, 15.0))
        c.nota([fx.MASSA, "AO LONGO DO PERFIL"], (e + 3.5, 57.0))
        c.nota(["PERFIL DO PÉ COM PINGADEIRA"], (e + 17.6, -10.0))
        c.nota(REBITES, (-3.0, 33.0), -1.0)
        c.nota(["MURETA DE CONCRETO" if mureta else "MONTANTE"], (-LARGO - 10.0 * mureta, 0.75 * alto), -1.0)
        c.medida((0.0, alto), (e, alto), DE_CIMA)
        c.escrever()
    montar(f, x0, y0, [[("CORTE NO PÉ SUSPENSO", corte), ("SEÇÃO DO PAINEL", _inteiro(p))]])


# --- deitados: fixação, emenda e cantos --------------------------------------------------------------------------------------------
def _deitados(p: Painel, z0: float, z1: float, compr: float, n: int = 2, emenda: float | None = None) -> Cena:
    """Os painéis deitados, um sobre o outro, com a face de fora em y = −e. `emenda`: o x da junta em pé."""
    c, alto = Cena(), (z1 - z0) / n
    for k in range(n):
        for a, b in ((0.0, compr),) if emenda is None else ((0.0, emenda - fx.FRESTA_DA_EMENDA / 2), (emenda + fx.FRESTA_DA_EMENDA / 2, compr)):
            c.por(vs.prisma([(0.0, z0 + k * alto), (-p.e, z0 + k * alto), (-p.e, z0 + (k + 1) * alto - 2.0), (0.0, z0 + (k + 1) * alto - 2.0)], a, b, EM_X, ZERO, tipo="painel"))
    return c


def _frisos(f, em, p: Painel, z0: float, z1: float, a: float, b: float) -> None:
    n = round((z1 - z0) / 60.0)
    for k in range(1, n):
        z = z0 + (z1 - z0) * k / n
        f.reta(N_QUADRO, em((a, -p.e, z)), em((b, -p.e, z)))


def _secao_em_pe(p: Painel, x: float, z0: float, z1: float, y: float = 0.0, vira: float = 1.0):
    """O montante em pé, atrás do painel, com o meio da mesa em x."""
    return vs.prisma([(x + vira * a, y + 1.0 - b) for a, b in contorno(p.perfil)], z0, z1, tipo="apoio")


def fixacao(f: _Folha, p: Painel, x0: float, y0: float) -> None:
    """Horizontal, DET. 04: a perspectiva, o corte no encaixe e a vista de cima."""
    e = p.e

    def espaco(f, x, y):
        compr, alto = 1500.0, 1000.0
        c = _deitados(p, 0.0, alto, compr)
        c.por(*(_secao_em_pe(p, q, -120.0, alto + 160.0) for q in (130.0, compr - 130.0)))
        em, caixa = c.desenhar(f, 1 / 3, x, y, DE_FORA)
        for k in range(2):
            _frisos(f, em, p, k * alto / 2, (k + 1) * alto / 2, 0.0, compr)
        cota_ao_lado(f, *(em((q, 0.0, alto + 160.0)) for q in (130.0, compr - 130.0)), (0.0, 60.0), "VÃO DO CATÁLOGO")
        em_coluna(f, caixa, [([mt.caixa_alta(p.d)], em((compr, -e, 0.7 * alto)), 1.0), (["MONTANTE"], em((130.0, 0.0, alto + 100.0)), -1.0)])

    def corte(f, x, y):
        f.em(x, y, GRANDE)
        c = _Corte(f)
        c.em_pe_atras(-95.0, 110.0)
        c.painel(e, -95.0, 0.0, "", ENCAIXE)
        c.painel(e, 0.0, 110.0, ENCAIXE, "")
        a, b = c.clipe_no_encaixe(e, 0.0, p.parafuso.compr)
        c.massa((e - 1.0, -4.5), r=1.8)
        c.nota(_parafusos(p), a)
        c.nota(_clipe(p), b)
        c.nota([fx.MASSA, "01 CORDÃO NO ENCAIXE"], (e, -4.5))
        c.nota(["MONTANTE"], (-LARGO, 60.0), -1.0)
        c.medida((0.0, 110.0), (e, 110.0), DE_CIMA)
        c.escrever()

    def de_cima(f, x, y):
        f.em(x, y, MIUDO)
        c = _Corte(f, True)
        alvo = c.perfil(p, 0.0)
        c.painel(e, -190.0, 190.0, "", "")
        a, b = c.clipe(e, 0.0, p.parafuso.compr)
        _minimo(c, p, 0.0)
        c.nota(["MONTANTE"], (alvo[0] + 20.0, p.perfil.b / 2))
        c.nota(_parafusos(p), a, -1.0)
        c.nota(_clipe(p), b)
        c.escrever()
    montar(f, x0, y0, [[("PERSPECTIVA", espaco), ("CORTE NO ENCAIXE", corte)], [("VISTA DE CIMA", de_cima)]])


def _minimo(c: _Corte, p: Painel, s: float, o: float = 0.0) -> None:
    """A menor mesa do apoio do clipe."""
    h, m = o - p.perfil.h - 1.0, p.perfil.b / 2
    c.medida((h, s - m), (h, s + m), DENTRO, COTA_1, f"MÍN. {fx.MESA_DO_PAINEL:.0f}")


def _na_junta(c: _Corte, p: Painel, compr: float, face: float = 0.0) -> None:
    """A emenda com o perfil de alumínio e a tampa no meio: os clipes, as fitas e o parafuso de cabeça chata."""
    e, r = p.e, fx.FRESTA_DA_EMENDA / 2
    aba, boca, fundo = fx.PERFIL_DA_EMENDA
    b, t, fora = boca / 2, 2.0, e + 3.0
    c.painel(e, r, compr, RETO, "")
    c.painel(e, -compr, -r, "", RETO)
    c.anel([(fora, b + aba), (fora + t, b + aba), (fora + t, b), (fora + t - fundo, b), (fora + t - fundo, -b), (fora + t, -b), (fora + t, -b - aba), (fora, -b - aba), (fora, -b - t), (fora - fundo, -b - t),
            (fora - fundo, b + t), (fora, b + t)])
    c.anel([(fora + t, b - 0.5), (fora + t + 1.5, b - 0.5), (fora + t + 1.5, 0.5 - b), (fora + t, 0.5 - b)])
    x = _passante(p)
    c.chato((fora + t - fundo + 1.0, 0.0), FORA, x.compr)
    for s in (b + 0.5 * aba, -b - 0.5 * aba):
        fita_cortada(c.f, [c.q(q) for q in ((e + 0.3, s - 5.0), (e + 0.3, s + 5.0), (fora - 0.3, s + 5.0), (fora - 0.3, s - 5.0))])
    for s in (1.0, -1.0):
        c1, c2 = s * (r + 6.0), s * (r + 66.0)
        c.anel([(9.0, c1), (e - 4.0, c1), (e - 4.0, c2), (9.0, c2)])
        c.parafuso((11.0, s * (r + 20.0)), FORA, p.parafuso.compr)
    c.medida((e, -r), (e, r), FORA, COTA_2, _mm(2 * r))
    c.nota([fx.FITA_DA_COSTURA], (e + 2.0, b + 0.5 * aba + 4.0))
    c.nota(["PERFIL DE ALUMÍNIO E TAMPA"], (fora + t, -b - 0.8 * aba), -1.0)
    c.nota([f"{x.texto} CABEÇA CHATA COM ASA", f"01x A CADA {fx.CADA_EMENDA:.0f} mm"], (fora - fundo - 8.0 - 0.4 * x.compr, -2.0), -1.0)
    c.nota([p.clipe, "01x EM CADA FIXAÇÃO"], (e - 4.0, r + 60.0))
    c.nota(_parafusos(p), (17.0, r + 22.0))


def _de_aluminio(f, x, y) -> None:
    """O perfil de alumínio com as medidas."""
    f.em(x, y, GRANDE)
    aba, boca, fundo = fx.PERFIL_DA_EMENDA
    b, t = boca / 2, 2.0
    f.anel(N_CHAPA, [(-b - aba, 0.0), (-b - t, 0.0), (-b - t, fundo), (b + t, fundo), (b + t, 0.0), (b + aba, 0.0), (b + aba, -t), (b, -t), (b, fundo - t), (-b, fundo - t), (-b, -t), (-b - aba, -t)])
    for q, v in ((-b - aba, -b), (-b, b), (b, b + aba)):
        f.medida((q, fundo), (v, fundo), (0.0, 1.0), COTA_1, _mm(v - q))
    f.medida((b + aba, -t), (b + aba, fundo - t), (1.0, 0.0), COTA_1, _mm(fundo))


def _emenda_no_espaco(p: Painel, apoio):
    """Os painéis deitados com a junta em pé e o perfil de alumínio. `apoio(cena, x, z0, z1)`: o que está atrás."""
    def desenhar(f, x, y):
        compr, alto, e = 1300.0, 1000.0, p.e
        c = _deitados(p, 0.0, alto, compr, emenda=compr / 2)
        apoio(c, compr / 2, -100.0, alto + 120.0)
        aba, boca, _fundo = fx.PERFIL_DA_EMENDA
        m = boca / 2
        for a, b in ((-m - aba, -m), (-m, m), (m, m + aba)):
            c.por(vs.prisma([(compr / 2 + a, -e - 4.0), (compr / 2 + b, -e - 4.0), (compr / 2 + b, -e), (compr / 2 + a, -e)], -10.0, alto + 10.0, tipo="clipe"))
        em, caixa = c.desenhar(f, 1 / 3, x, y, DE_FORA)
        for k in range(2):
            for a, b in ((0.0, compr / 2 - m - aba), (compr / 2 + m + aba, compr)):
                _frisos(f, em, p, k * alto / 2, (k + 1) * alto / 2, a, b)
        em_coluna(f, caixa, [(["PERFIL DE ALUMÍNIO E TAMPA"], em((compr / 2, -e - 4.0, 0.85 * alto)), -1.0), ([mt.caixa_alta(p.d)], em((compr, -e, 0.7 * alto)), 1.0), ([fx.MASSA, "NO ENCAIXE, PERTO DA EMENDA"], em((compr / 2 + m + aba, -e, alto / 2)), 1.0)])
    return desenhar


def emenda(f: _Folha, p: Painel, x0: float, y0: float) -> None:
    """Horizontal, DET. 05: a emenda em pé no montante largo."""
    k = max(1.0, fx.MESA_NA_EMENDA / p.perfil.b)

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        c = _Corte(f, True)
        c.perfil(p, 0.0, k=k)
        m = k * p.perfil.b / 2
        c.medida((-p.perfil.h - 1.0, -m), (-p.perfil.h - 1.0, m), DENTRO, COTA_1, f"MÍN. {fx.MESA_NA_EMENDA:.0f}")
        _na_junta(c, p, 150.0)
        c.nota(["MONTANTE"], (-0.7 * p.perfil.h, m))
        c.escrever()
    montar(f, x0, y0, [[("PERSPECTIVA", _emenda_no_espaco(p, lambda c, x, a, b: c.por(_secao_em_pe(p, x, a, b)))), ("PERFIL DE ALUMÍNIO", _de_aluminio)], [("VISTA DE CIMA", corte)]])


def _canto_no_espaco(p: Painel):
    """A quina de fora das duas paredes, com a cantoneira que a cobre e os montantes atrás."""
    def desenhar(f, x, y):
        e, aba, larga, fundo, alto = p.e, fx.CANTONEIRA, 620.0, 480.0, 900.0
        c = Cena()
        for z in (0.0, alto / 2):
            c.por(vs.prisma([(-larga, 0.0), (0.0, 0.0), (-e, e), (-larga, e)], z, z + alto / 2 - 2.0, tipo="painel"))
            c.por(vs.prisma([(0.0, 0.0), (0.0, fundo), (-e, fundo), (-e, e)], z, z + alto / 2 - 2.0, tipo="painel"))
        c.por(chapa([[(-aba, -3.0, z), (3.0, -3.0, z), (3.0, aba, z)] for z in (-10.0, alto + 10.0)], (-1.5, 1.5, 0.0), "clipe"))
        h, b = p.perfil.h, p.perfil.b
        c.por(vs.prisma([(-e - 190.0, e + 2.0), (-e - 190.0 + b, e + 2.0), (-e - 190.0 + b, e + h), (-e - 190.0, e + h)], -90.0, alto + 120.0, tipo="apoio"))
        c.por(vs.prisma([(-e - h, e + 290.0), (-e - 2.0, e + 290.0), (-e - 2.0, e + 290.0 + b), (-e - h, e + 290.0 + b)], -90.0, alto + 120.0, tipo="apoio"))
        em, caixa = c.desenhar(f, 1 / 3, x, y, DE_FORA)
        for k in range(1, 15):
            z = alto * k / 15
            f.reta(N_QUADRO, em((-larga, 0.0, z)), em((-aba, 0.0, z)))
            f.reta(N_QUADRO, em((0.0, aba, z)), em((0.0, fundo, z)))
        em_coluna(f, caixa, [([mt.caixa_alta(p.d)], em((-larga, 0.0, 0.7 * alto)), -1.0), ([f"CANTONEIRA EXTERNA {aba:.0f}x{aba:.0f} mm"], em((3.0, 0.5 * aba, 0.62 * alto)), 1.0), ([fx.MASSA, "NO ENCAIXE, PERTO DA QUINA"], em((0.0, aba + 20.0, alto / 2)), 1.0)])
    return desenhar


def _canto(f: _Folha, p: Painel, x0: float, y0: float, interno: bool) -> None:
    """Horizontal, DET. 06 e 07: os painéis cortados a 45°, com as cantoneiras de 50 e os montantes a até 300 mm da quina."""
    e, aba, h = p.e, fx.CANTONEIRA, p.perfil.h

    def de_cima(f, x, y):
        f.em(x, y, MIUDO)
        onde = e + 205.0                                     # (u, v): das duas paredes, da quina de fora para dentro
        alto = onde if interno else e + h + 75.0             # o apoio da outra parede, que não pode bater no desta
        m, sobe = onde + 85.0, alto + 85.0
        c = _Corte(f)
        for a, b in (((0.0, 0.0), (m, 0.0)), ((e, e), (m, e)), ((0.0, 0.0), (0.0, sobe)), ((e, e), (e, sobe)), ((0.0, 0.0), (e, e))):
            c.reta(a, b)
        c.quebra((m, -3.0), (m, e + 3.0))
        c.quebra((-3.0, sobe), (e + 3.0, sobe))
        isolante(f, e + 2, m - 2, 2.0, e - 2)
        isolante(f, 2.0, e - 2, e + 2, sobe - 2)
        meia = fx.DO_CLIPE / 2
        for deita in (True, False):
            em = onde if deita else alto

            def q(u, w, deita=deita):
                """u: da quina ao longo da parede; w: da face do apoio para o outro lado do painel."""
                w = -w if interno else e + w
                return (u, w) if deita else (w, u)
            n = np.subtract(q(0.0, -1.0), q(0.0, 0.0))
            c.anel([q(em + a, 1.0 - b) for a, b in contorno(p.perfil)])
            c.anel([q(em + a, -b) for a, b in ((-meia, 9.0), (meia, 9.0), (meia, e - 4.0), (-meia, e - 4.0))])
            c.reta(q(em - meia, -11.0), q(em + meia, -11.0), N_PERFIL)
            c.reta(q(em - meia, 12.0 - e), q(em + meia, 12.0 - e), N_PERFIL)
            for v in (-18.0, 18.0):
                c.parafuso(q(em + v, -11.0), n, p.parafuso.compr)
        c.medida(*(((onde, -h - 1.0), (0.0, -h - 1.0)) if interno else ((0.0, 0.0), (onde, 0.0))), DE_BAIXO, COTA_2, f"MÁX. {fx.ALEM_DO_PAINEL:.0f}")
        m = p.perfil.b / 2
        x, lado = (-h - 1.0, DENTRO) if interno else (e + h + 1.0, FORA)
        c.medida((x, alto - m), (x, alto + m), lado, COTA_1, f"MÍN. {fx.MESA_DO_PAINEL:.0f}")
        c.dobrado([(aba, -1.2), (-1.2, -1.2), (-1.2, aba)])
        c.dobrado([(e + aba, e + 1.2), (e + 1.2, e + 1.2), (e + 1.2, e + aba)])
        for v, n in (((aba - 12.0, -1.8), DE_BAIXO), ((-1.8, aba - 12.0), DENTRO), ((e + aba - 12.0, e + 1.8), DE_CIMA), ((e + 1.8, e + aba - 12.0), FORA)):
            c.rebite(v, n)
        c.massa((aba + 2.0, -1.5), (-1.5, aba + 2.0), (e + aba + 2.0, e + 1.5), (e + 1.5, e + aba + 2.0))
        c.nota([f"CANTONEIRA EXTERNA {aba:.0f}x{aba:.0f} mm"], (-1.8, 0.2 * aba), -1.0)
        c.nota([fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm EM CADA ABA"], (-3.6, aba - 12.0), -1.0)
        c.nota([fx.MASSA, "NA PONTA DAS ABAS"], (-3.5, aba + 3.0), -1.0)
        c.nota([f"CANTONEIRA INTERNA {aba:.0f}x{aba:.0f} mm"], (e + 1.8, e + 0.55 * aba))
        if interno:
            c.nota(_parafusos(p), (17.0, alto + 18.0))
            c.nota(_clipe(p), (e - 4.0, alto - 25.0))
            c.nota(["MONTANTE"], (onde + m, -0.55 * h))
        else:
            c.nota(_parafusos(p), (e - 17.0, alto - 18.0), -1.0)
            c.nota(_clipe(p), (4.0, alto + 25.0), -1.0)
            c.nota(["MONTANTE"], (onde + m, e + 0.55 * h))
        c.escrever(11.0)
    montar(f, x0, y0, [[("VISTA DE CIMA", de_cima), *([] if interno else [("PERSPECTIVA", _canto_no_espaco(p))])]])


def encontro_em_t(f: _Folha, p: Painel, x0: float, y0: float) -> None:
    """Horizontal, DET. 08: uma parede que morre na outra, com uma cantoneira interna de cada lado."""
    e, aba = p.e, fx.CANTONEIRA

    def de_cima(f, x, y):
        f.em(x, y, GRANDE)
        c, m = _Corte(f, True), 130.0
        c.painel(e, -m, m, "", "", dentro=0.0)
        for s in (-e / 2, e / 2):
            c.reta((0.0, s), (-m, s))
        c.quebra((-m, -e / 2 - 2.0), (-m, e / 2 + 2.0))
        isolante(f, 1.0, e - 1.0, 2.0, m - 2.0, lambda v: c.q((-v[1], v[0] - e / 2)), True)
        for k in (-1.0, 1.0):
            a = k * e / 2
            c.dobrado([(-aba, a + k), (-1.0, a + k), (-1.0, a + k * aba)])
            c.rebite((12.0 - aba, a + 1.6 * k), (0.0, k))
            c.rebite((-1.6, a + k * (aba - 12.0)), DENTRO)
            c.massa((-aba - 2.0, a + 2.0 * k), (-2.0, a + k * (aba + 2.0)))
        a = e / 2
        c.nota([fx.MASSA, "NA PONTA DAS ABAS"], (-aba - 3.0, a + 3.5))
        c.nota([fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm EM CADA ABA"], (12.0 - aba, -a - 3.5), -1.0)
        c.nota([f"CANTONEIRA INTERNA {aba:.0f}x{aba:.0f} mm", "DOS DOIS LADOS"], (-0.35 * aba, a + 1.6))
        c.medida((0.0, -m), (e, -m), (0.0, -1.0), COTA_2)
        c.medida((-m, -e / 2), (-m, e / 2), DENTRO, COTA_2)
        c.escrever()
    montar(f, x0, y0, [[("VISTA DE CIMA", de_cima)]])


# --- deitados: vãos, topo e esquadrias --------------------------------------------------------------------------------------------
ALVENARIA = 90.0


def _atras(c: _Corte, e: float, alvenaria: bool, alto: float) -> float:
    """O montante e, atrás dele, a alvenaria ou a telha de dentro, com o topo em s = 0. Devolve o `o` da face de dentro."""
    c.em_pe_atras(-alto, 0.0, h=70.0, cortado=(True, False))
    if alvenaria:
        c.solido([(-70.0, 0.0), (-70.0 - ALVENARIA, 0.0), (-70.0 - ALVENARIA, -alto), (-70.0, -alto)])
        fim = -70.0 - ALVENARIA
    else:
        for o in (-71.0, -74.0):
            c.reta((o, 0.0), (o, -alto))
        c.quebra((-76.0, -alto), (-70.0, -alto))
        fim = -74.0
    c.medida((fim, -alto), (0.0, -alto), DE_BAIXO, COTA_2, "VAR.")
    c.medida((0.0, -alto), (e, -alto), DE_BAIXO, COTA_2)
    return fim


def vao_variavel(f: _Folha, p: Painel, x0: float, y0: float) -> None:
    """Horizontal, DET. 09: o arremate do vão que pega a alvenaria, o montante e o painel."""
    e, aba = p.e, fx.CANTONEIRA

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        c, alto = _Corte(f), 190.0
        fim = _atras(c, e, True, alto)
        c.painel(e, -alto, 0.0, "", RETO)
        c.dobrado([(fim + 30.0, 1.5), (e + 1.5, 1.5), (e + 1.5, -18.5)])
        c.dobrado([(fim - 1.5, 3.2 - aba), (fim - 1.5, 3.2), (fim + aba - 1.5, 3.2)])
        c.chato((fim + 38.0, 5.0), DE_CIMA, 32.0)
        c.rebite((e + 2.2, -11.0), FORA)
        c.massa((fim - 2.5, 1.0 - aba), (fim + aba + 1.5, 4.0), (e + 2.5, -21.0), r=2.6)
        c.nota([f"CANTONEIRA EXTERNA {aba:.0f}x{aba:.0f} mm"], (fim - 2.2, -20.0), -1.0)
        c.nota([fx.TAPPER, f"PRÉ-FURO DE 4 mm, 01x A CADA {fx.CADA_COSTURA:.0f} mm"], (fim + 38.0, 5.0), -1.0)
        c.nota([fx.MASSA, "NA PONTA DAS ABAS"], (fim - 4.0, -aba), -1.0)
        c.nota(["PERFIL ESPECIAL DO VÃO"], (0.5 * e, 2.2))
        c.nota(REBITES, (e + 4.0, -11.0))
        c.nota(["ALVENARIA OU CONCRETO"], (fim, -0.7 * alto), -1.0)
        c.escrever()
    montar(f, x0, y0, [[("CORTE NO VÃO", corte)]])


def vao_com_u(f: _Folha, p: Painel, x0: float, y0: float) -> None:
    """Horizontal, DET. 10: a ponta do painel coberta com o perfil U."""
    e, aba = p.e, fx.ABA_DO_U

    def corte(f, x, y):
        f.em(x, y, GRANDE)
        c = _Corte(f)
        c.painel(e, -130.0, -1.0, "", RETO)
        c.dobrado([(-1.0, -aba), (-1.0, 0.0), (e + 1.0, 0.0), (e + 1.0, -aba)], 1.0)
        c.rebite((-1.5, -11.0), DENTRO)
        c.rebite((e + 1.5, -11.0), FORA)
        c.massa((-2.0, -aba - 2.0), (e + 2.0, -aba - 2.0))
        c.nota([f"PERFIL U {aba:.0f}x{_mm(e)}x{aba:.0f} mm"], (0.7 * e, 0.6))
        c.nota([fx.MASSA, "NAS DUAS ABAS"], (e + 3.5, -aba - 3.0))
        c.nota([fx.REBITE, f"01x A CADA {fx.CADA_REBITE:.0f} mm EM CADA ABA"], (-3.3, -11.0), -1.0)
        c.medida((0.0, -130.0), (e, -130.0), DE_BAIXO)
        c.escrever()
    montar(f, x0, y0, [[("CORTE NO VÃO", corte)]])


def _tampa(larga: float, e: float, desce: float, cai: float = 20.0) -> list[tuple[float, float]]:
    """O perfil do topo que cai para dentro: 100 por dentro, a tampa, 100 por fora, 20 de volta, 20 para baixo e as pingadeiras de 10. `desce`: até a volta."""
    g = 10.0 * math.sqrt(0.5)
    return [(-larga - g, -desce - g), (-larga, -desce), (-larga, 0.0), (e + 20.0, cai), (e + 20.0, cai - desce), (e, cai - desce), (e, cai - desce - 20.0), (e + g, cai - desce - 20.0 - g)]


def _transpasse_da_tampa(pontos, com: str = ""):
    """As peças de 3 m com o transpasse de 200 e as duas fitas."""
    def desenhar(f, x, y):
        c = Cena()
        c.por(chapa([[(a, -o, s) for o, s in pontos] for a in (0.0, 620.0)], (0.0, 0.4, -1.5), "rufo"), chapa([[(a, -o, s + 2.0) for o, s in pontos] for a in (420.0, 1000.0)], (0.0, 0.4, -1.5), "rufo"))
        for a in (480.0, 560.0):
            c.por(chapa([[(a + b, -o, s + 4.0) for o, s in pontos[2:4]] for b in (-8.0, 8.0)], (0.0, 0.0, -0.8), "fita"))
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DE_FORA)
        topo = pontos[2]
        cota_ao_lado(f, em((420.0, -topo[0], topo[1])), em((620.0, -topo[0], topo[1])), (0.0, 34.0), f"TRANSPASSE {fx.DO_RUFO:.0f}")
        cota_ao_lado(f, em((0.0, -pontos[4][0], pontos[4][1])), em((1000.0, -pontos[4][0], pontos[4][1])), (0.0, -62.0), f"PEÇA DE {fx.BARRA_DO_RUFO:.0f}")
        em_coluna(f, caixa, [([fx.FITA_DA_COSTURA, "02 LINHAS"], em((560.0, -0.5 * (pontos[2][0] + pontos[3][0]), 0.5 * (pontos[2][1] + pontos[3][1]) + 4.0)), 1.0), *([([com], em((1000.0, -pontos[3][0], pontos[3][1] - 40.0)), 1.0)] if com else [])])
    return desenhar


def _as_dobras(pontos, textos, larga: str = "VAR."):
    def desenhar(f, x, y):
        f.em(x, y, MIUDO)
        dobras(f, pontos, 1.0, {}, (), {**textos, 2: larga}, troca=(1, 4, 5, 6))
    return desenhar


def topo(f: _Folha, p: Painel, x0: float, y0: float, inteiro: bool, alvenaria: bool) -> None:
    """Horizontal, DET. 11 a 14: o perfil do topo sobre o painel cortado ou inteiro, com a alvenaria ou a telha por dentro."""
    e = p.e
    larga = (70.0 + ALVENARIA if alvenaria else 74.0) + 2.0
    desce = 100.0
    pontos = _tampa(larga, e, desce)

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        c, alto, b = _Corte(f), 260.0, 4.0                   # a tampa fica b acima do topo
        fim = _atras(c, e, alvenaria, alto)
        x_ = _passante(p)
        if inteiro:
            encaixe = -52.0
            c.painel(e, -alto, encaixe, "", ENCAIXE)
            alvo, do_clipe = c.clipe_no_encaixe(e, encaixe, p.parafuso.compr)
            c.nota([p.parafuso.texto, "02x POR CLIPE"], alvo)
            c.nota(_clipe(p), do_clipe)
            c.reta((e + 24.0, encaixe - 3.0), (e + 60.0, encaixe - 3.0), N_QUADRO)
            c.nota(["TÉRMINO DA PAGINAÇÃO"], (e + 55.0, encaixe - 3.0))
        else:
            c.painel(e, -alto, 0.0, "", RETO)
            c.parafuso((e, -35.0), FORA, x_.compr)
            c.nota([x_.texto, "02x EM CADA APOIO"], (e + 6.0, -35.0))
        c.dobrado([(o + (1.5 if o >= e else 0.0), s + b) for o, s in pontos], 1.5)
        baixo = b + 20.0 - desce - 10.0
        c.rebite((e + 2.5, baixo), FORA)
        c.massa((e + 2.0, baixo + 12.0), r=2.4)
        if alvenaria:
            c.chato((fim - 2.8, -45.0), DENTRO, 32.0)
            c.nota([fx.TAPPER, f"PRÉ-FURO DE 4 mm, 01x A CADA {fx.CADA_COSTURA:.0f} mm"], (fim - 2.8, -45.0), -1.0)
        else:
            c.parafuso((fim - 2.8, -45.0), DENTRO, fx.COSTURA.compr, fx.COSTURA.d)
            c.nota([fx.COSTURA.texto, f"01x A CADA {fx.CADA_COSTURA:.0f} mm"], (fim - 8.0, -45.0), -1.0)
        c.nota(["PERFIL DO TOPO"], (0.5 * (e - larga), b + 10.5), -1.0)
        c.nota(REBITES, (e + 4.5, baixo))
        c.nota(["ALVENARIA OU CONCRETO" if alvenaria else "TELHA DE DENTRO"], (fim, -0.72 * alto), -1.0)
        c.nota(["MONTANTE"], (-2.0, -0.82 * alto))
        c.escrever()
    montar(f, x0, y0, [[("PERSPECTIVA", _transpasse_da_tampa(pontos)), ("PERFIL DO TOPO", _as_dobras(pontos, {0: "10", 6: "10"}))], [("CORTE NO TOPO", corte)]])


def _esquadria_no_espaco(p: Painel, pontos, k: float):
    """O painel e a esquadria com as peças de 3 m do perfil, que se sobrepõem 200. `k`: para onde vai o painel."""
    def desenhar(f, x, y):
        e, compr, alto, vao = p.e, 1000.0, 420.0, 300.0
        c = Cena()
        for m in range(2):
            a, b = sorted((k * (4.0 + m * alto / 2), k * ((m + 1) * alto / 2)))
            c.por(vs.prisma([(0.0, a), (-e, a), (-e, b - 2.0), (0.0, b - 2.0)], 0.0, compr, EM_X, ZERO, tipo="painel"))
        a, b = sorted((-k * 4.0, -k * vao))
        c.por(vs.prisma([(56.0, a), (6.0, a), (6.0, b), (56.0, b)], 0.0, compr, EM_X, ZERO, tipo="parede"))
        c.por(chapa([[(v, -o, s) for o, s in pontos] for v in (-20.0, 620.0)], (0.0, 0.4, -1.5), "rufo"), chapa([[(v, -o - 2.0, s + 2.0) for o, s in pontos] for v in (420.0, compr + 20.0)], (0.0, 0.4, -1.5), "rufo"))
        if k > 0:
            q = pontos[2][0]
            c.por(*(vs.prisma([(-q - 2.0, -20.0), (-q, -20.0), (-q, 0.0), (-q - 2.0, 0.0)], u, v, EM_X, ZERO, tipo="rufo") for u, v in ((-20.0, 420.0), (420.0, compr + 20.0))))
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DE_FORA)
        fundo = max(abs(s) for o, s in pontos if o > 0)      # o que o perfil cobre do painel
        for z in np.arange(fundo + 20.0, alto, 30.0):
            f.reta(N_QUADRO, em((0.0, -e, k * z)), em((compr, -e, k * z)))
        for z in np.arange(50.0, vao, 50.0):
            f.reta(N_QUADRO, em((0.0, 6.0, -k * z)), em((compr, 6.0, -k * z)))
        fora = max(o for o, _s in pontos)
        cota_ao_lado(f, em((420.0, 6.0 if k < 0 else 56.0, -k * vao)), em((620.0, 6.0 if k < 0 else 56.0, -k * vao)), (0.0, -k * 62.0), f"TRANSPASSE {fx.DO_RUFO:.0f}")
        cota_ao_lado(f, em((-20.0, -fora, k * alto)), em((compr + 20.0, -fora, k * alto)), (0.0, k * 34.0), f"PEÇA DE {fx.BARRA_DO_RUFO:.0f}")
        em_coluna(f, caixa, [(["VENEZIANA OU ESQUADRIA"], em((compr, 6.0, -k * 0.6 * vao)), 1.0), (["PERFIL ESPECIAL"], em((compr + 20.0, -fora, k * 0.5 * fundo)), 1.0), ([mt.caixa_alta(p.d)], em((compr, -e, k * 0.8 * alto)), 1.0)])
    return desenhar


def _esquadria(f: _Folha, p: Painel, x0: float, y0: float, em_cima: bool) -> None:
    """Horizontal, DET. 15 (a esquadria fica em cima do painel) e 16 (embaixo): o perfil que cobre a travessa e a ponta do painel."""
    e, aba, longa = p.e, 20.0, 100.0
    k = -1.0 if em_cima else 1.0                             # para onde vai o painel
    dentro = 60.0                                            # a tampa sobre a travessa; «A» no manual fica a conferir na obra
    if em_cima:
        pontos = [(-dentro, aba), (-dentro, 0.0), (e + aba, 0.0), (e + aba, -longa), (e, -longa), (e, aba - longa)]
        textos = {0: "20", 1: "A", 2: "100", 3: "20", 4: "20"}
    else:
        g, t = 5.0, 10.0 * math.cos(math.pi / 6)           # a 150° no manual
        pontos = [(-dentro, -aba), (-dentro, 0.0), (e + aba, 0.0), (e + aba, longa), (e, longa), (e, longa + aba), (e + g, longa + aba + t)]
        textos = {0: "20", 1: "A", 2: "100", 3: "20", 4: "20", 5: "10"}

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        c, alto = _Corte(f), 230.0
        h, b = 110.0, 70.0                                   # a travessa do vão
        c.anel([(-1.0, 0.0), (-h, 0.0), (-h, k * b), (-1.0, k * b)])
        c.anel([(-4.0, k * 3.0), (3.0 - h, k * 3.0), (3.0 - h, k * (b - 3.0)), (-4.0, k * (b - 3.0))])
        for o in (-1.0, -4.0, 3.0 - h, -h):
            c.reta((o, k * b), (o, k * alto), N_PERFIL)
        c.quebra((-h, k * alto), (0.0, k * alto))
        c.painel(e, *sorted((0.0, k * alto)), *(("", RETO) if em_cima else (RETO, "")))
        c.dobrado([(o + (1.5 if o >= e else 0.0), s - k * 1.2) for o, s in pontos], 1.4)
        if not em_cima:
            c.reta((e + aba + 1.5, 0.0), (e + aba + 1.5, -20.0), N_PERFIL)
            c.dobrado([(e + aba + 1.5, -1.2), (e + aba + 1.5, -21.0)], 1.4)
        x_ = _passante(p)
        c.parafuso((e, k * 35.0), FORA, x_.compr)
        lado = 50.0                                          # a esquadria, com as travessas inclinadas da veneziana
        o0 = -dentro + 4.0
        for o in (o0, o0 + 3.0, o0 + lado - 3.0, o0 + lado):
            c.reta((o, -k * 3.0), (o, -k * 150.0), N_QUADRO)
        for j in range(3):
            c.reta((o0 + 3.0, -k * (12.0 + 45.0 * j)), (o0 + lado - 3.0, -k * (12.0 + 45.0 * j) + 24.0), N_QUADRO)
        c.quebra((o0 - 2.0, -k * 150.0), (o0 + lado + 2.0, -k * 150.0))
        c.rebite((o0 + 25.0, -k * 2.0), (0.0, -k))
        if em_cima:
            c.massa((e + 2.0, -longa + aba + 4.0), r=2.6)
            c.nota([fx.MASSA, "AO LONGO DO PERFIL"], (e + 4.0, -longa + aba + 4.0))
        else:
            c.rebite((e + 2.5, longa + 10.0), FORA)
            c.massa((e + 3.0, longa + aba + 4.0), r=2.6)
            c.nota([fx.MASSA, "AO LONGO DO PERFIL"], (e + 5.0, longa + aba + 5.0))
        c.nota([x_.texto, "02x EM CADA APOIO"], (e + 6.0, k * 35.0))
        c.nota(["PERFIL ESPECIAL"], (e + aba + 2.2, k * 60.0))
        c.nota(REBITES, (o0 + 25.0, -k * 3.5), -1.0)
        c.nota(["VENEZIANA OU ESQUADRIA"], (o0, -k * 110.0), -1.0)
        c.nota(["TRAVESSA"], (-h, k * 0.5 * b), -1.0)
        c.medida((0.0, k * alto), (e, k * alto), (0.0, k), COTA_2)
        c.escrever()

    def perfil(f, x, y):
        f.em(x, y, MIUDO)
        dobras(f, pontos, 1.0 if em_cima else -1.0, {} if em_cima else {5: "150°"}, (), textos, troca=(0,) if em_cima else (0, 3, 4, 5))
        if not em_cima:                                      # a pingadeira: a chapa desce e volta sobre si
            grossa(f, N_CHAPA, [(e + aba, 0.0), (e + aba, -aba)], 2.4 / f.k)
            f.medida((e + aba, -aba), (e + aba, 0.0), (1.0, 0.0), COTA_1)
    montar(f, x0, y0, [[("CORTE NA ESQUADRIA", corte), ("PERFIL ESPECIAL", perfil)], [("PERSPECTIVA", _esquadria_no_espaco(p, pontos, k))]])


# --- deitados: laterais, alvenaria e prumo -----------------------------------------------------------------------------------------
def _lateral(f: _Folha, p: Painel, x0: float, y0: float, balanco: bool) -> None:
    """Horizontal, DET. 17 e 18 (o perfil Z encosta no pilar) e 19 (o painel acaba antes dele)."""
    e, aba = p.e, fx.CANTONEIRA

    def de_cima(f, x, y):
        f.em(x, y, MIUDO)
        c = _Corte(f, True)
        larga, perto = 180.0, 14.0 if not balanco else 34.0
        c.solido([(-5.0, perto - 30.0 * (not balanco)), (-5.0, perto + larga), (-5.0 - larga, perto + larga), (-5.0 - larga, perto - 30.0 * (not balanco))], True)
        s = perto - 30.0 * (not balanco) - 15.0 - p.perfil.b / 2 - 30.0
        alvo = c.perfil(p, s)
        _minimo(c, p, s)
        c.painel(e, -300.0, 0.0, "", RETO)
        a, b = c.clipe(e, s, p.parafuso.compr)
        c.dobrado([(e + 1.5, -aba), (e + 1.5, 1.5), (-3.5, 1.5), (-3.5, 1.5 + aba)], 1.4)
        c.rebite((e + 2.2, -aba + 14.0), FORA)
        c.massa((e + 2.0, -aba - 3.0), (-2.5, aba + 5.0), r=2.6)
        if aba > perto:
            c.chato((-2.0, 42.0), FORA, 32.0)
        c.nota([fx.TAPPER, f"PRÉ-FURO DE 4 mm, 01x A CADA {fx.CADA_COSTURA:.0f} mm"], (-2.0, 42.0))
        c.nota(["PERFIL DA LATERAL"], (0.6 * e, 2.2))
        c.nota([fx.MASSA, "NA PONTA DAS ABAS"], (e + 4.0, -aba - 3.0))
        c.nota(REBITES, (e + 4.5, -aba + 14.0))
        c.nota(["PILAR DE CONCRETO"], (-0.6 * larga, perto + larga))
        c.nota(["MONTANTE"], (alvo[0] + 20.0, s - p.perfil.b / 2), -1.0)
        c.nota(_parafusos(p), (a[0], s - 18.0), -1.0)
        c.nota(_clipe(p), (b[0], s - 35.0), -1.0)
        c.escrever()

    def perfil(f, x, y):
        f.em(x, y, MIUDO)
        dobras(f, [(-aba, -e), (0.0, -e), (0.0, 0.0), (aba, 0.0)], 1.0, {}, (0, -1), {1: f"A = {_mm(e)}"}, troca=(0,), diz_bainha=True)

    def desenv(f, x, y):
        f.em(x, y, MIUDO)
        tabela(f, 0.0, 0.0, ("ESPESSURA", "A", "DESENV."), [(str(v), str(v), _mm(2 * aba + v + 2 * fx.BAINHA)) for v in ESPESSURAS], da_obra(e, ESPESSURAS))
    montar(f, x0, y0, [[("VISTA DE CIMA", de_cima)], [("PERFIL DA LATERAL", perfil), ("TABELA DO PERFIL", desenv)]])


def na_alvenaria(f: _Folha, p: Painel, x0: float, y0: float) -> None:
    """Horizontal, DET. 20: o painel que morre na alvenaria, entre duas cantoneiras."""
    e, aba = p.e, fx.CANTONEIRA

    def de_cima(f, x, y):
        f.em(x, y, GRANDE)
        c, m = _Corte(f, True), 150.0
        c.solido([(-75.0, 0.0), (-75.0, -100.0), (e + 75.0, -100.0), (e + 75.0, 0.0)])
        c.painel(e, 3.0, m, RETO, "")
        for o, k in ((0.0, -1.0), (e, 1.0)):
            c.dobrado([(o + k * aba, 1.0), (o + k, 1.0), (o + k, aba)])
            c.chato((o + k * (aba - 14.0), 2.0), DE_CIMA, 32.0)
            c.rebite((o + 1.6 * k, aba - 12.0), (k, 0.0))
            c.massa((o + k * (aba + 2.0), 2.0), (o + 2.0 * k, aba + 2.0))
        c.nota([fx.TAPPER, f"PRÉ-FURO DE 4 mm, 01x A CADA {fx.CADA_COSTURA:.0f} mm"], (14.0 - aba, 2.5))
        c.nota([fx.MASSA, "NA PONTA DAS ABAS"], (-3.0, aba + 3.5))
        c.nota(REBITES, (e + 3.5, aba - 12.0))
        c.nota([f"CANTONEIRA {aba:.0f}x{aba:.0f} mm", "DOS DOIS LADOS"], (e + 0.75 * aba, 1.6))
        c.nota(["ALVENARIA"], (e / 2, -100.0), -1.0)
        c.escrever()
    montar(f, x0, y0, [[("VISTA DE CIMA", de_cima)]])


US, UE, FOLGA_DO_PRUMO = (90.0, 40.0), (92.0, 38.0), 35.0           # alma e aba dos perfis de light steel frame, 90 × 250 mm de comprimento


def _prumo(c: _Corte, larga: float, concreto, s0: float = 0.0) -> float:
    """O Ue preso ao concreto e o US que corre nele, com os parafusos dos lados. `larga`: a alma. Devolve o `o` da face do concreto."""
    m, aba = larga / 2, US[1]
    fundo = -aba - 24.0
    c.solido([(fundo, s0 - concreto), (fundo, s0 + concreto), (fundo - 75.0, s0 + concreto), (fundo - 75.0, s0 - concreto)], True)
    c.dobrado([(fundo + aba, s0 - m + 14.0), (fundo + aba, s0 - m + 2.0), (fundo + 1.0, s0 - m + 2.0), (fundo + 1.0, s0 + m - 2.0), (fundo + aba, s0 + m - 2.0), (fundo + aba, s0 + m - 14.0)], 1.5)
    c.dobrado([(-aba, s0 - m), (-1.0, s0 - m), (-1.0, s0 + m), (-aba, s0 + m)], 1.5)
    for k in (-1.0, 1.0):
        c.parafuso((-0.75 * aba, s0 + k * (m + 1.0)), (0.0, k), 19.0)
    return fundo


def _notas_do_prumo(c: _Corte, p: Painel, larga: float, fundo: float, lado: float = 1.0) -> None:
    c.nota([fx.tapper_passante(50.0), "02x EM CADA APOIO"], (fundo + 7.0, 3.0), lado)
    c.nota(['PFS 12-14x3/4"', "04x POR CONJUNTO"], (-0.75 * US[1], larga / 2 + 7.0), lado)
    c.nota(["PERFIL US 90x250 mm", f"CORRE NO Ue, ACERTA ATÉ {FOLGA_DO_PRUMO:.0f} mm DE PRUMO"], (-4.0, -larga / 2), -lado)
    c.nota(["PERFIL Ue 90x250 mm", "PRESO NO CONCRETO"], (fundo + 8.0, -larga / 2 + 1.0), -lado)
    c.nota(["CONCRETO"], (fundo - 60.0, 80.0), lado)


def _no_prumo(p: Painel):
    """Atrás dos painéis, na perspectiva, o pilar e os perfis em pé."""
    def por(c, x, z0, z1) -> None:
        c.por(vs.prisma([(x - 110.0, 64.0), (x + 110.0, 64.0), (x + 110.0, 180.0), (x - 110.0, 180.0)], z0, z1 + 60.0, tipo="parede"))
        for a, b in ((60.0, 250.0), (620.0, 250.0)):
            c.por(vs.prisma([(x - 45.0, 2.0), (x + 45.0, 2.0), (x + 45.0, 42.0), (x + 43.0, 42.0), (x + 43.0, 4.0), (x - 43.0, 4.0), (x - 43.0, 42.0), (x - 45.0, 42.0)], a, a + b, tipo="apoio"))
    return por


def prumo_fixacao(f: _Folha, p: Painel, x0: float, y0: float) -> None:
    """Horizontal, DET. 23: o clipe nos perfis que acertam o prumo do concreto."""
    e, larga = p.e, US[0]

    def de_cima(f, x, y):
        f.em(x, y, GRANDE)
        c = _Corte(f, True)
        fundo = _prumo(c, larga, 85.0)
        c.parafuso((fundo + 2.0, 0.0), FORA, 70.0, 6.3)
        c.painel(e, -100.0, 100.0, "", "")
        a, b = c.clipe(e, 0.0, p.parafuso.compr)
        c.nota(_parafusos(p), a)
        c.nota(_clipe(p), b)
        _notas_do_prumo(c, p, larga, fundo)
        c.escrever()

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        c, m, fundo = _Corte(f), 190.0, -US[1] - 24.0
        c.solido([(fundo, -m), (fundo, m), (fundo - 90.0, m), (fundo - 90.0, -m)], True)
        for o in (fundo + 1.0, fundo + 3.0, -1.0, -3.0, fundo + US[1], -US[1]):
            c.reta((o, -125.0), (o, 125.0), N_PERFIL)
        for s in (-125.0, 125.0):
            c.reta((fundo + 1.0, s), (-1.0, s), N_PERFIL)
        for s in (-95.0, 95.0):
            c.parafuso((fundo + 3.0, s), FORA, 70.0, 6.3)
            f.furo(c.q((-0.75 * US[1], s)), 8.0)
        c.painel(e, -m, 0.0, "", ENCAIXE)
        c.painel(e, 0.0, m, ENCAIXE, "")
        a, b = c.clipe_no_encaixe(e, 0.0, p.parafuso.compr)
        c.medida((fundo + 1.0, -125.0), (fundo + 1.0, 125.0), DENTRO, 24.0, "250")
        c.nota(_parafusos(p), a)
        c.nota(_clipe(p), b)
        c.nota(["PERFIL US 90x250 mm"], (-1.0, 112.0))
        c.nota(["PERFIL Ue 90x250 mm"], (fundo + 2.0, -112.0), -1.0)
        c.escrever()

    def espaco(f, x, y):
        c = _deitados(p, 0.0, 1000.0, 1300.0)
        for q in (150.0, 1150.0):
            _no_prumo(p)(c, q, -100.0, 1060.0)
        em, caixa = c.desenhar(f, 1 / 3, x, y, DE_FORA)
        for k in range(2):
            _frisos(f, em, p, k * 500.0, (k + 1) * 500.0, 0.0, 1300.0)
        em_coluna(f, caixa, [([mt.caixa_alta(p.d)], em((1300.0, -e, 700.0)), 1.0), (["PILAR DE CONCRETO"], em((150.0, 64.0, 1100.0)), -1.0)])
    montar(f, x0, y0, [[("PERSPECTIVA", espaco), ("VISTA DE CIMA", de_cima)], [("CORTE NO ENCAIXE", corte)]])


def _prumo_emenda(f: _Folha, p: Painel, x0: float, y0: float, deitado: bool) -> None:
    """Horizontal, DET. 24, e vertical, DET. 18: a emenda com o perfil de alumínio nos perfis do acerto de prumo."""
    larga = 150.0

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        c = _Corte(f, deitado)
        fundo = _prumo(c, larga, 130.0)
        c.parafuso((fundo + 2.0, 0.0), FORA, 70.0, 6.3)
        _na_junta(c, p, 150.0)
        c.nota([fx.tapper_passante(50.0), "02x EM CADA APOIO"], (fundo - 30.0, 2.0), 1.0 if deitado else -1.0)
        c.nota(['PFS 12-14x3/4"', "04x POR CONJUNTO"], (-0.75 * US[1], larga / 2 + 8.0), 1.0 if deitado else -1.0)
        c.nota(["PERFIL US 90x250 mm", f"CORRE NO Ue, ACERTA ATÉ {FOLGA_DO_PRUMO:.0f} mm DE PRUMO"], (-12.0, -larga / 2), -1.0)
        c.nota(["PERFIL Ue 90x250 mm", "PRESO NO CONCRETO"], (fundo + 8.0, -larga / 2 + 2.0), -1.0)
        c.nota(["CONCRETO"], (fundo - 74.0, 90.0), 1.0 if deitado else -1.0)
        c.escrever(10.0)

    def de_frente(f, x, y):
        """Os painéis em pé com a junta deitada."""
        f.em(x, y, MIUDO)
        aba, boca, _fundo = fx.PERFIL_DA_EMENDA
        r, m, w = boca / 2, 170.0, 300.0
        for s in (-1.0, 1.0):
            for q in range(0, int(w) + 1, 12):
                f.reta(N_QUADRO if q % 300 else N_CHAPA, (q, s * (r + aba)), (q, s * m))
            f.reta(N_PERFIL, (0.0, s * r), (w, s * r))
            f.reta(N_PERFIL, (0.0, s * (r + aba)), (w, s * (r + aba)))
            mt.quebra(f, (0.0, s * m), (w, s * m))
            f.reta(N_CHAPA, (0.42 * w, s * (r + aba)), (0.42 * w, s * m))
            f.reta(N_CHAPA, (0.42 * w + 3.0, s * (r + aba)), (0.42 * w + 3.0, s * m))
        for q in (40.0, 260.0):
            f.furo((q, 0.0), 9.0)
        em_coluna(f, (0.0, -m, w, m), [(["PERFIL DE ALUMÍNIO E TAMPA"], (w, 0.5 * r), 1.0), (["ENCAIXE DOS PAINÉIS"], (0.42 * w, 0.75 * m), -1.0)])
    if deitado:
        montar(f, x0, y0, [[("PERSPECTIVA", _emenda_no_espaco(p, _no_prumo(p))), ("PERFIL DE ALUMÍNIO", _de_aluminio)], [("VISTA DE CIMA", corte)]])
    else:
        montar(f, x0, y0, [[("CORTE NA EMENDA", corte)], [("VISTA DE FRENTE", de_frente), ("PERFIL DE ALUMÍNIO", _de_aluminio)]])


# --- em pé -----------------------------------------------------------------------------------------------------------------------------
def topo_na_cobertura(f: _Folha, p: Painel, x0: float, y0: float) -> None:
    """Vertical, DET. 08 e 09: o perfil do topo que cobre a última longarina e desce sobre o rufo da cobertura."""
    e, h = p.e, 110.0
    pontos = _tampa(h + 2.0, e, 100.0)

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        c, b = _Corte(f), 4.0
        c.anel([(-1.0, -1.0), (-h, -1.0), (-h, -75.0), (-h + 24.0, -75.0), (-h + 24.0, -72.0), (-h + 3.0, -72.0), (-h + 3.0, -4.0), (-4.0, -4.0), (-4.0, -72.0), (-25.0, -72.0), (-25.0, -75.0), (-1.0, -75.0)])
        c.painel(e, -260.0, 0.0, "", RETO)
        x_ = _passante(p)
        c.parafuso((e, -38.0), FORA, x_.compr)
        c.dobrado([(o + (1.5 if o >= e else 0.0), s + b) for o, s in pontos], 1.5)
        c.rebite((e + 2.5, b - 90.0), FORA)
        c.massa((e + 2.0, b - 76.0), r=2.4)
        telha = -150.0                                       # a cobertura, com o rufo dela subindo na longarina
        c.dobrado([(-h - 1.0, -25.0), (-h - 1.0, telha + 58.0), (-h - 175.0, telha + 44.0), (-h - 190.0, telha + 26.0)], 1.2)
        linha = [(-h - 10.0, 0.0), (-h - 45.0, 0.0), (-h - 62.0, 38.0), (-h - 92.0, 38.0), (-h - 109.0, 0.0), (-h - 190.0, 0.0), (-h - 207.0, 38.0), (-h - 225.0, 38.0)]
        for a, q in zip(linha, linha[1:]):
            c.reta((a[0], telha + a[1]), (q[0], telha + q[1]))
        for s in (telha - 1.0, telha - 4.0, telha - 87.0, telha - 90.0):
            c.reta((-h - 225.0, s), (-h - 6.0, s), N_PERFIL)
        c.reta((-h - 6.0, telha - 1.0), (-h - 6.0, telha - 90.0), N_PERFIL)
        c.quebra((-h - 225.0, telha - 92.0), (-h - 225.0, telha + 40.0))
        c.parafuso((-h - 3.0, -40.0), DENTRO, 19.0)
        c.nota(["PERFIL DO TOPO"], (0.3 * e, b + 16.0))
        c.nota([x_.texto, "02x POR PAINEL"], (e + 6.0, -38.0))
        c.nota(REBITES, (e + 4.5, b - 90.0))
        c.nota(['PFS 12-14x3/4"', "02x POR SUPORTE"], (-h - 9.0, -40.0), -1.0)
        c.nota(["RUFO DA COBERTURA"], (-h - 140.0, telha + 48.0), -1.0)
        c.nota(["TELHA DA COBERTURA"], (-h - 215.0, telha + 38.0), -1.0)
        c.nota(["TERÇA"], (-h - 6.0, telha - 60.0))
        c.medida((-h, -260.0), (0.0, -260.0), DE_BAIXO, COTA_2, "VAR.")
        c.medida((0.0, -260.0), (e, -260.0), DE_BAIXO, COTA_2)
        c.escrever()
    montar(f, x0, y0, [[("PERSPECTIVA", _transpasse_da_tampa(pontos)), ("PERFIL DO TOPO", _as_dobras(pontos, {0: "10", 6: "10"}))], [("CORTE NO TOPO", corte)]])


def _da_lateral(e: float, sobe: float) -> list[tuple[float, float]]:
    """O perfil que cobre a ponta do painel: a aba no pilar ou a subida de `sobe`, a face, 44, a volta a 45° de 10 e 20 encostados no painel, em (s, o)."""
    return [(0.0, e + 10.0 - sobe), (0.0, e + 10.0), (-44.0, e + 10.0), (-54.0, e), (-74.0, e)]


def no_pilar(f: _Folha, p: Painel, x0: float, y0: float) -> None:
    """Vertical, DET. 13 a 15: a ponta dos painéis no pilar de concreto."""
    e, aba = p.e, fx.CANTONEIRA
    pontos = [(aba, 0.0), *_da_lateral(e, e + 10.0)]

    def de_cima(f, x, y):
        f.em(x, y, MIUDO)
        c = _Corte(f, True)
        larga = 170.0
        s0 = -60.0
        c.solido([(-1.5, s0), (-1.5, s0 + larga), (-1.5 - larga, s0 + larga), (-1.5 - larga, s0)], True)
        for o in (-1.5, -4.5, -87.0, -90.0):                 # a longarina, de topo no pilar
            c.reta((o, -260.0), (o, s0), N_PERFIL)
        c.quebra((-92.0, -260.0), (0.0, -260.0))
        junta = -170.0
        c.painel(e, -260.0, junta, "", ENCAIXE)
        c.painel(e, junta, 0.0, ENCAIXE, RETO)
        a, b = c.clipe_no_encaixe(e, junta, p.parafuso.compr)
        c.dobrado([(o + (1.2 if o else -0.4), s + 1.2) for s, o in pontos], 1.4)
        c.parafuso((e, -24.0), FORA, fx.TAPPER_PASSANTE.get(round(e), 70.0), 6.3)
        c.chato((1.2, 32.0), FORA, 32.0)
        c.massa((e + 1.0, -76.0), (0.5, aba + 4.0), (e - 1.0, junta - 4.5), r=2.4)
        c.nota(_parafusos(p), a, -1.0)
        c.nota([p.clipe, "01x EM CADA LONGARINA"], b, -1.0)
        c.nota([fx.MASSA, "NO ENCAIXE E NA PONTA DAS ABAS"], (e + 1.5, junta - 4.5), -1.0)
        c.nota(["LONGARINA"], (-90.0, -210.0), -1.0)
        c.nota(["PILAR DE CONCRETO"], (-0.6 * larga, s0 + larga))
        c.nota([fx.TAPPER, f"PRÉ-FURO DE 4 mm, 01x A CADA {fx.CADA_COSTURA:.0f} mm"], (1.6, 32.0))
        c.nota(["PERFIL DA LATERAL"], (0.6 * e, 2.0))
        c.nota([fx.tapper_passante(e), "02x EM CADA APOIO"], (e + 7.0, -24.0))
        c.escrever()

    def desenv(f, x, y):
        f.em(x, y, MIUDO)
        tabela(f, 0.0, 0.0, ("ESPESSURA", "A", "DESENV."), [(str(v), str(v), _mm(v + fx.DA_LATERAL_NO_PILAR)) for v in ESPESSURAS], da_obra(e, ESPESSURAS))
    montar(f, x0, y0, [[("VISTA DE CIMA", de_cima)], [("PERFIL DA LATERAL", _perfil_lateral(pontos, {0: "50", 1: "A", 2: "44", 3: "12", 4: "20"}, GRANDE)), ("TABELA DO PERFIL", desenv)]])


def _perfil_lateral(pontos, textos, k: float):
    def desenhar(f, x, y):
        f.em(x, y, k)
        dobras(f, [(s, -o) for s, o in pontos], -1.0, {}, (0, -1), textos, troca=(1, 2) if len(pontos) == 6 else (0, 1), diz_bainha=True)
    return desenhar


def no_pilar_com_telha(f: _Folha, p: Painel, x0: float, y0: float) -> None:
    """Vertical, DET. 16 e 17: a ponta dos painéis na quina com a parede de telha."""
    e, sobe = p.e, 300.0
    pontos = _da_lateral(e, sobe)

    def de_cima(f, x, y):
        f.em(x, y, MIUDO)
        c = _Corte(f, True)
        fim, junta = -36.0, -200.0                           # a face de fora da longarina da telha; a junta dos painéis
        c.solido([(-95.0, -215.0), (-95.0, -100.0), (-225.0, -100.0), (-225.0, -215.0)], True)
        for o in (-1.5, -4.5, -85.0, -88.0):                 # a longarina dos painéis
            c.reta((o, -300.0), (o, fim), N_PERFIL)
        c.reta((-1.5, fim), (-88.0, fim), N_PERFIL)
        c.quebra((-90.0, -300.0), (0.0, -300.0))
        for s in (fim, fim - 3.0, fim - 52.0, fim - 55.0):    # a da telha, de topo nela
            c.reta((-89.0, s), (-330.0, s), N_PERFIL)
        c.quebra((-330.0, fim - 57.0), (-330.0, fim + 2.0))
        c.painel(e, -300.0, junta, "", ENCAIXE)
        c.painel(e, junta, fim, ENCAIXE, RETO)
        a, b = c.clipe_no_encaixe(e, junta, p.parafuso.compr)
        linha = [(0.0, 2.0), (-32.0, 2.0), (-55.0, 32.0), (-85.0, 32.0), (-108.0, 2.0), (-195.0, 2.0), (-218.0, 32.0), (-248.0, 32.0), (-271.0, 2.0), (-330.0, 2.0)]
        for q, w in zip(linha, linha[1:]):                   # a telha, com as ondas em pé
            c.reta((q[0] + e - 6.0, fim + q[1]), (w[0] + e - 6.0 if w is not linha[-1] else -330.0, fim + w[1]))
        c.dobrado([(o + 1.2, s + 1.2) for s, o in pontos], 1.4)
        x_ = _passante(p)
        c.parafuso((e, fim - 18.0), FORA, x_.compr)
        q = e - 6.0 - 233.0
        c.parafuso((q, 2.2), DE_CIMA, fx.COSTURA.compr, fx.COSTURA.d)
        c.massa((e + 1.0, -76.0), (e - 1.0, junta - 4.5), r=2.4)
        c.nota(_parafusos(p), a, -1.0)
        c.nota([p.clipe, "01x EM CADA LONGARINA"], b, -1.0)
        c.nota([fx.MASSA, "NO ENCAIXE E NA PONTA DA ABA"], (e + 1.5, junta - 4.5), -1.0)
        c.nota(["LONGARINA"], (-50.0, -300.0), -1.0)
        c.nota(["PILAR"], (-150.0, -215.0), -1.0)
        c.nota([fx.COSTURA.texto, f"01x A CADA {fx.CADA_COSTURA:.0f} mm"], (q, 8.0))
        c.nota(["TELHA DA OUTRA PAREDE"], (-318.0, fim + 2.0))
        c.nota(["PERFIL DA LATERAL"], (-60.0, 2.0))
        c.nota([x_.texto, "02x POR PAINEL"], (e + 7.0, fim - 18.0))
        c.escrever()
    montar(f, x0, y0, [[("VISTA DE CIMA", de_cima), (f"PERFIL DA LATERAL, DESENV. {fx.DA_LATERAL_NA_QUINA:.0f} mm", _perfil_lateral(pontos, {0: "300", 1: "44", 2: "12", 3: "20"}, MIUDO))]])


def na_esquadria(f: _Folha, p: Painel, x0: float, y0: float) -> None:
    """Vertical, DET. 11 e 12: o mesmo perfil da ponta suspensa, na veneziana ou na esquadria."""
    mp.suspenso(f, p, x0, y0)


FIGURAS = {
    "ESQUADRIA NO PAINEL EM PÉ": ("ESQUADRIA", na_esquadria),
    "TOPO DO PAINEL COM A COBERTURA": ("TOPO-COBERTURA", topo_na_cobertura),
    "LATERAL EM PILAR DE CONCRETO": ("PILAR-CONCRETO", no_pilar),
    "LATERAL EM PILAR COM TELHA": ("PILAR-TELHA", no_pilar_com_telha),
    "EMENDA COM ACERTO DE PRUMO": ("PRUMO-EMENDA", lambda f, p, x, y: _prumo_emenda(f, p, x, y, False)),
    "PAINEL DEITADO, PÉ CORTADO NO PISO": ("H-PE-NO-PISO", pe_no_piso),
    "PAINEL DEITADO, PÉ SUSPENSO": ("H-PE-SUSPENSO", lambda f, p, x, y: _suspenso(f, p, x, y, False)),
    "PAINEL DEITADO, PÉ SUSPENSO CORTADO": ("H-PE-SUSPENSO-CORTADO", lambda f, p, x, y: _suspenso_cortado(f, p, x, y, False)),
    "PAINEL DEITADO, FIXAÇÃO": ("H-FIXACAO", fixacao),
    "PAINEL DEITADO, EMENDA": ("H-EMENDA", emenda),
    "PAINEL DEITADO, CANTO EXTERNO": ("H-CANTO-EXTERNO", lambda f, p, x, y: _canto(f, p, x, y, False)),
    "PAINEL DEITADO, CANTO INTERNO": ("H-CANTO-INTERNO", lambda f, p, x, y: _canto(f, p, x, y, True)),
    "PAINEL DEITADO, ENCONTRO EM T": ("H-ENCONTRO-T", encontro_em_t),
    "PAINEL DEITADO, VÃO COM PERFIL VARIÁVEL": ("H-VAO-VARIAVEL", vao_variavel),
    "PAINEL DEITADO, VÃO COM PERFIL U": ("H-VAO-U", vao_com_u),
    "PAINEL DEITADO, TOPO CORTADO COM ALVENARIA": ("H-TOPO-CORTADO-ALVENARIA", lambda f, p, x, y: topo(f, p, x, y, False, True)),
    "PAINEL DEITADO, TOPO INTEIRO COM ALVENARIA": ("H-TOPO-INTEIRO-ALVENARIA", lambda f, p, x, y: topo(f, p, x, y, True, True)),
    "PAINEL DEITADO, TOPO CORTADO COM TELHA": ("H-TOPO-CORTADO-TELHA", lambda f, p, x, y: topo(f, p, x, y, False, False)),
    "PAINEL DEITADO, TOPO INTEIRO COM TELHA": ("H-TOPO-INTEIRO-TELHA", lambda f, p, x, y: topo(f, p, x, y, True, False)),
    "PAINEL DEITADO, EMBAIXO DA ESQUADRIA": ("H-ESQUADRIA-EMBAIXO", lambda f, p, x, y: _esquadria(f, p, x, y, True)),
    "PAINEL DEITADO, EM CIMA DA ESQUADRIA": ("H-ESQUADRIA-EM-CIMA", lambda f, p, x, y: _esquadria(f, p, x, y, False)),
    "PAINEL DEITADO, LATERAL EM PILAR": ("H-PILAR", lambda f, p, x, y: _lateral(f, p, x, y, False)),
    "PAINEL DEITADO, LATERAL EM BALANÇO": ("H-BALANCO", lambda f, p, x, y: _lateral(f, p, x, y, True)),
    "PAINEL DEITADO, ENCONTRO COM ALVENARIA": ("H-ALVENARIA", na_alvenaria),
    "PAINEL DEITADO, SUSPENSO EM MURETA": ("H-MURETA", lambda f, p, x, y: _suspenso(f, p, x, y, True)),
    "PAINEL DEITADO, CORTADO EM MURETA": ("H-MURETA-CORTADO", lambda f, p, x, y: _suspenso_cortado(f, p, x, y, True)),
    "PAINEL DEITADO, ACERTO DE PRUMO": ("H-PRUMO", prumo_fixacao),
    "PAINEL DEITADO, EMENDA COM ACERTO DE PRUMO": ("H-PRUMO-EMENDA", lambda f, p, x, y: _prumo_emenda(f, p, x, y, True)),
}
