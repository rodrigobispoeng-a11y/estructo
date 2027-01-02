"""AS.2z7: as figuras de montagem da Isotelha trapezoidal, iguais às do manual v09 (`modelo.fixacoes_fechamento`): o encaixe, a fixação com a tabela dos
parafusos, o transpasse, a cumeeira e o acabamento de dentro dela, os acabamentos laterais A e B, o da frente e o transpasse dos rufos. Medidas em mm. Sem Qt."""
from __future__ import annotations

import math

import numpy as np

from estructo.aplicacoes import metalica_fixacoes_telhas as mf
from estructo.aplicacoes import metalica_telha_detalhes as mt
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes.metalica_figuras import (
    EM_Y,
    ESCALA,
    ZERO,
    Cena,
    angulo,
    ao_longo,
    cavaleira,
    chapa,
    contorno,
    cota_ao_lado,
    da_obra,
    dobras,
    em_coluna,
    fita,
    fita_cortada,
    grossa,
    isolante,
    massa,
    montar,
    mover,
    rebite,
    tabela,
    terca,
)
from estructo.aplicacoes.metalica_folha import (
    COTA_1,
    COTA_2,
    N_CHAPA,
    N_COTA,
    N_OCULTA,
    N_PERFIL,
    N_QUADRO,
    _Folha,
    _mm,
)
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import fixacoes_fechamento as fx

ISOMETRICA = (225.0, 30.0)
NA_PERSPECTIVA, NO_CORTE, MIUDO, GRANDE = 5 / 15, 0.5, 1.0, 2.0             # 1:15, 1:10, 1:5 e 1:2,5
GRAUS = mf.GRAUS_DA_CUMEEIRA


class Isotelha(mf.Telha):
    """A Isotelha: o trapézio macho, cheio, em x = 0 e o fêmea, vazio, em x = 1000."""

    def __init__(self, xs, perfil) -> None:
        super().__init__(xs, perfil)
        p = self.p
        self.meia, self.rampa = 500 * p.crista, 1000 * p.rampa
        seno = self.alta / math.hypot(self.alta, self.rampa)
        self.baixa = fx.VIRA_DA_CRISTA * seno                # o que o trapézio vazio desce do lado de fora
        self.fim = self.util + self.meia + fx.VIRA_DA_CRISTA * self.rampa / math.hypot(self.alta, self.rampa)
        self.comeco = self.fim - fx.LARGURA_DA_ISOTELHA + fx.ABA_DE_BAIXO                    # a face do lado macho
        self.face = self.comeco + self.util                  # a face do lado fêmea
        self.no_comeco = self.h - self.alta * (-self.meia - self.comeco) / self.rampa

    def cima(self, ini: float | None = None, fim: float | None = None) -> list[tuple[float, float]]:
        """A chapa de cima inteira."""
        a, b = self.comeco if ini is None else ini, self.fim if fim is None else fim
        return [(x, z + self.e) for x, z in mt.onda(self.p, a, b)]

    def cheia(self) -> list[tuple[float, float]]:
        """O contorno do painel com o isolante, sem o trapézio vazio."""
        return [(self.comeco, 0.0), *((x, z) for x, z in self.cima(None, self.util - self.meia - self.rampa)), (self.face, self.e), (self.face, 0.0)]

    def corpos(self, y1: float, y2: float, sobe: float = 0.0, nua: float = 0.0) -> list:
        """A telha de y1 a y2; `nua`: o trecho do lado de y1 só com a chapa de cima."""
        def s(linha):
            return [(x, z + sobe) for x, z in linha]
        return [vs.prisma(s(self.cheia()), y1 + nua, y2, EM_Y, ZERO, tipo="telha"), ao_longo(s(self.cima()), y1, y1 + nua, (0, 0, -1.5)) if nua else None,
                ao_longo(s(self.cima(self.util - self.meia - self.rampa)), y1 + nua, y2, (0, 0, -1.5)),
                ao_longo(s([(self.comeco - fx.ABA_DE_BAIXO, 1.5), (self.comeco, 1.5)]), y1 + nua, y2, (0, 0, -1.5))]

    def por(self, c: Cena, *a, R=None, **k) -> None:
        c.por(*(x if R is None else mover(x, R) for x in self.corpos(*a, **k) if x is not None))

    def cortada(self, f: _Folha, aba: bool = True) -> None:
        """A telha inteira de través."""
        e = self.e
        f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in self.cima()])
        d = self.comeco - fx.ABA_DE_BAIXO * aba
        f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in ((self.comeco, self.no_comeco), (self.comeco, 3.0), (d, 3.0), (d, 0.0), (self.face - 10.0, 0.0), (self.face - 8.0, 5.0), (self.face, 5.0), (self.face, e))])
        isolante(f, self.comeco + 2, self.face - 2, 2.0, e - 1.0)
        for x in (0.0, self.passo):
            isolante(f, x - self.meia, x + self.meia, e, self.h - 2, em_pe=False)

    def no_topo(self, f: _Folha, em, y: float, R=None, vira: bool = False) -> None:
        """O isolante à vista na ponta cortada da telha, na perspectiva."""
        M = np.eye(3) if R is None else R
        isolante(f, self.comeco + 2, self.face - 2, 1.0, self.e - 1.0, lambda q: em(M @ (self.util - q[0] if vira else q[0], y, q[1])))


def _na_crista(t: Isotelha):
    """A tabela dos parafusos e o corte pelo trapézio."""
    es = [round(1000 * k) for k in fx.NA_ISOTELHA]

    def dos_parafusos(f, x, y):
        f.em(x, y, MIUDO)
        tabela(f, 0.0, 0.0, ("ESPESSURA", "PARAFUSO"), [(str(e), v.texto) for e, v in zip(es, fx.NA_ISOTELHA.values())], da_obra(t.e, es))

    def crista(f, x, y):
        f.em(x, y, MIUDO)
        m = t.meia + t.rampa + 25.0
        cima = [(a, z + t.e) for a, z in mt.onda(t.p, -m, m)]
        anel = [(-m, 0.0), *cima, (m, 0.0)]
        mv.hachura(f, anel, "Diagonal", 0.8, [], N_QUADRO)
        f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in cima])
        f.reta(N_CHAPA, (-m, 0.0), (m, 0.0))
        for a in (-m, m):
            mt.quebra(f, (a, 0.0), (a, t.e))
        mt.parafuso(f, (0.0, t.h + 0.5), (0.0, 1.0), t.no_apoio.compr)
        f.medida((m, 0.0), (m, t.e), (1.0, 0.0), COTA_1, _mm(t.e))
        f.medida((m, t.e), (m, t.h), (1.0, 0.0), COTA_1, _mm(t.alta))
    return ("TABELA DOS PARAFUSOS", dos_parafusos), ("CORTE NO TRAPÉZIO", crista)


# --- encaixe --------------------------------------------------------------------------------------------------------------
def encaixe(f: _Folha, t: Isotelha, x0: float, y0: float) -> list:
    """Manual v09, «Sistema de encaixe longitudinal»: a telha com as medidas, os dois trapézios e eles montados."""
    e, h = t.e, t.h
    a, b = -t.meia - t.rampa, t.meia + t.rampa

    def inteira(f, x, y):
        f.em(x, y, NO_CORTE)
        t.cortada(f)
        for p, q in ((0.0, t.passo), (t.passo, t.util)):
            f.medida((p, h), (q, h), (0.0, 1.0), COTA_2 + 1.0, _mm(t.passo))
        f.medida((-t.meia, h), (t.meia, h), (0.0, 1.0), COTA_1 - 1.0, _mm(2 * t.meia))
        v = t.passo - t.meia - t.rampa
        f.medida((v - 12.0, e), (v - 12.0, h), (-1.0, 0.0), 2.0, _mm(t.alta))
        f.medida((t.comeco, 0.0), (t.face, 0.0), (0.0, -1.0), COTA_1, f"LARGURA ÚTIL {t.util:.0f}")
        f.medida((t.comeco - fx.ABA_DE_BAIXO, 0.0), (t.fim, 0.0), (0.0, -1.0), COTA_2 + 1.0, f"LARGURA TOTAL {fx.LARGURA_DA_ISOTELHA:.0f}")
        f.medida((t.util + t.meia, h), (t.fim, h - t.baixa), (t.alta / math.hypot(t.alta, t.rampa), t.rampa / math.hypot(t.alta, t.rampa)), COTA_1, _mm(fx.VIRA_DA_CRISTA))

    def femea(f, sobe=0.0, larga=130.0):
        """A borda do trapézio vazio, com a crista em x = 0."""
        face = t.face - t.util
        f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in ((-larga, e + sobe), (a, e + sobe), (-t.meia, h + sobe), (t.meia, h + sobe), (t.fim - t.util, h - t.baixa + sobe))])
        f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in ((-larga, 0.0), (face - 18.0, 0.0), (face - 16.0, 3.5), (face, 3.5), (face, 7.0), (face - 6.0, 7.0))])
        f.reta(N_QUADRO, (face, 7.0), (face, e))
        mt.quebra(f, (-larga, 0.0), (-larga, e))
        isolante(f, -larga + 2, face - 2, 8.0 if e > 25 else 5.0, e - 2)
        return face

    def macho(f, larga=130.0):
        """A borda do trapézio cheio."""
        c = t.comeco
        f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in ((c, t.no_comeco), (-t.meia, h), (t.meia, h), (b, e), (larga, e))])
        f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in ((c - 5.0, 9.0), (c, 6.0), (c, 1.8), (c - 15.0, 1.8), (c - 15.0, 0.0), (larga, 0.0))])
        f.reta(N_QUADRO, (c, 6.0), (c, t.no_comeco))
        mt.quebra(f, (larga, 0.0), (larga, e))
        isolante(f, c + 2, larga - 2, 2.0, e - 1)
        isolante(f, -t.meia, t.meia, e, h - 2, em_pe=False)

    def solta_f(f, x, y):
        f.em(x, y, MIUDO)
        femea(f)
        em_coluna(f, (-130.0, 0.0, t.fim - t.util, h), [(["TRAPÉZIO FÊMEA"], (-t.meia - 0.4 * t.rampa, h - 0.4 * t.alta), -1.0)])

    def solta_m(f, x, y):
        f.em(x, y, MIUDO)
        macho(f)
        em_coluna(f, (t.comeco, 0.0, 130.0, h), [(["TRAPÉZIO MACHO"], (t.meia + 0.4 * t.rampa, h - 0.4 * t.alta), 1.0)])

    def montado(f, x, y):
        f.em(x, y, MIUDO)
        macho(f)
        femea(f, 2.2)
        em_coluna(f, (-130.0, 0.0, 130.0, h), [(["CHAPA DO TRAPÉZIO FÊMEA"], (-t.meia - 0.3 * t.rampa, h + 2.2 - 0.3 * t.alta), -1.0),
                                               (["CHAPA DO TRAPÉZIO MACHO"], (t.meia + 0.9 * t.rampa, e + 0.1 * t.alta), 1.0)])
    montar(f, x0, y0, [[("VISTA DA ISOTELHA", inteira)], [("TRAPÉZIO FÊMEA", solta_f), ("TRAPÉZIO MACHO", solta_m)], [("ENCAIXE MONTADO", montado)]])
    return []


# --- fixação ---------------------------------------------------------------------------------------------------------------
def no_apoio(f: _Folha, t: Isotelha, x0: float, y0: float) -> list:
    """Manual v09, «Fixação da isotelha»: a telha em dois apoios, com os parafusos levantados por cima dos trapézios, a tabela e a vista de frente."""
    compr, consumo = 1900.0, f"{t.quantos:02d}x POR TELHA EM CADA {t.apoio}"
    ys = (170.0, compr - 170.0)

    def espaco(f, x, y):
        c = Cena()
        a, b = t.comeco - 110.0, t.fim + 60.0
        t.por(c, 0.0, compr)
        altos = []
        for v in ys:
            c.por(terca(t.perfil, v, a, b, -1.0))
            altos.append([c.parafuso((k * t.passo, v, t.h), 130.0, t.no_apoio.compr, vezes=1.9) for k in range(t.ondas + 1)])
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, ISOMETRICA)
        p, q = (em((a, v, -t.perfil.h)) for v in ys)
        cota_ao_lado(f, p, q, np.subtract(em((-60.0, 0, 0)), em((0.0, 0, 0))), "VÃO DO CATÁLOGO")
        em_coluna(f, caixa, [([t.no_apoio.texto, "NO ALTO DO TRAPÉZIO", consumo], em(altos[0][2]), 1.0), ([f"{t.apoio} {t.perfil.nome}"], em((b - 190.0, ys[0] - 0.5 * t.perfil.b, -0.6 * t.perfil.h)), 1.0),
                             ([mt.caixa_alta(t.d)], em((0.0, compr - 60.0, t.h)), -1.0)])

    def frente(f, x, y):
        f.em(x, y, NO_CORTE)
        t.cortada(f)
        a, b, h = t.comeco - 70.0, t.fim + 40.0, t.perfil.h
        for z in (-1.0, -7.0, -h + 6.0, -h):
            f.reta(N_PERFIL, (a, z), (b, z))
        for q in (a, b):
            mt.quebra(f, (q, -h), (q, 0.0))
        for k in range(t.quantos):
            mt.parafuso(f, (k * t.passo, t.h + 0.5), (0.0, 1.0), t.no_apoio.compr + 6.0, 7.0)
        em_coluna(f, (a, -h, b, t.h), [([t.no_apoio.texto], ((t.quantos - 1) * t.passo + 8.0, t.h + 5.0), 1.0)])
    parafusos, crista = _na_crista(t)
    montar(f, x0, y0, [[("PERSPECTIVA", espaco)], [("VISTA DE FRENTE", frente), parafusos, crista]])
    return [(f"{t.no_apoio.texto}, na onda alta", "Apoio", consumo.capitalize())]


# --- transpasse --------------------------------------------------------------------------------------------------------------
def transpasse(f: _Folha, t: Isotelha, x0: float, y0: float) -> list:
    """Manual v09, «Transpasse da isotelha»: 250 da chapa de cima sem isolante sobre a telha de baixo, a fita a 20 da ponta, o parafuso no meio da mesa e a costura."""
    s, n = fx.DO_TRANSPASSE, fx.costura_no_transpasse(t.p)
    fim, sobe, da_fita = 800.0, 420.0, 20.0 + 11.1
    costuras = [t.meia + t.rampa + 90.0, t.passo - t.meia - t.rampa - 90.0, t.passo + t.meia + t.rampa + 90.0, t.util - t.meia - t.rampa - 90.0]
    larga = max(t.perfil.b, 1.0)

    def espaco(f, x, y):
        c = Cena()
        c.por(terca(t.perfil, fim - 30.0, t.comeco - 90.0, t.fim + 60.0, -1.0), *fita(t.cima(), fim - s + da_fita, 30.0))
        t.por(c, 0.0, fim)
        t.por(c, fim - s, fim + 620.0, sobe=sobe, nua=s)
        altos = [c.parafuso((k * t.passo, fim - 30.0, t.h), sobe + 90.0, t.no_apoio.compr, furos=[(k * t.passo, fim - 30.0, t.h + sobe)], vezes=1.9) for k in range(t.ondas + 1)]
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, ISOMETRICA)
        a, b = em((t.comeco, fim, t.e + sobe)), em((t.comeco, fim - s, t.e + sobe))
        cota_ao_lado(f, a, b, np.subtract(em((-250.0, 0, 0)), em((0.0, 0, 0))), f"{s:.0f}")
        t.no_topo(f, em, 0.0)
        em_coluna(f, caixa, [([t.no_apoio.texto, "NO ALTO DO TRAPÉZIO"], em(altos[-1]), 1.0), ([fx.FITA_DO_TRANSPASSE], em((t.util - t.meia - 130.0, fim - s + da_fita, t.e)), 1.0),
                             (["TELHA DE CIMA, SEM ISOLANTE", "NO TRANSPASSE"], em((t.comeco, fim - 0.5 * s, t.e + sobe + 6.0)), -1.0),
                             ([f"{t.apoio} {t.perfil.nome}"], em((t.comeco - 90.0, fim - 30.0 - 0.4 * larga, -0.6 * t.perfil.h)), -1.0)])

    def montada(f, x, y):
        c = Cena()
        c.por(terca(t.perfil, fim - 30.0, t.comeco - 90.0, t.fim + 60.0, -1.0))
        t.por(c, 0.0, fim)
        t.por(c, fim - s, fim + 620.0, sobe=2.0, nua=s)
        for k in range(t.ondas + 1):
            c.parafuso((k * t.passo, fim - 30.0, t.h + 2.0), 0.0, 20.0)
        altos = [c.parafuso((v, fim - s + 60.0, t.e + 2.0), 30.0, fx.COSTURA.compr, grosso=fx.COSTURA.d) for v in costuras]
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, mf.DE_LADO)
        a, b = em((t.comeco, fim, 0.0)), em((t.comeco, fim - s, 0.0))
        cota_ao_lado(f, a, b, np.subtract(em((-200.0, 0, 0)), em((0.0, 0, 0))), f"{s:.0f}")
        p, q = em((0.5 * t.passo, fim + 480.0, t.e)), em((0.5 * t.passo, fim + 250.0, t.e))                # para onde a água desce
        d = np.subtract(q, p) / math.dist(p, q)
        m, g = np.array([-d[1], d[0]]), np.subtract(q, 50.0 * d)
        f.reta(N_QUADRO, p, g)
        f.anel(N_QUADRO, [q, g + 18.0 * m, g - 18.0 * m])
        em_coluna(f, caixa, [([fx.COSTURA.texto, f"{n:02d}x POR TELHA", "NA ONDA BAIXA"], em(altos[-1]), 1.0), ([f"INCLINAÇÃO MÍNIMA {100 * fx.menor_inclinacao(t.p):.0f} %"], em((0.5 * t.passo, fim + 400.0, t.e)), -1.0)])

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        g = math.radians(max(t.graus, math.degrees(math.atan(fx.menor_inclinacao(t.p)))))
        c, z = math.cos(g), math.sin(g)

        def q(a, b):                                         # a desce a água, b afasta dela
            return (a * c + b * z, -a * z + b * c)
        e, h, no_parafuso, o = t.e, t.h, 30.0, 1.5
        for v in (0.0, e, h):
            f.reta(N_CHAPA, q(-170.0, v + o), q(0.0 if v == 0.0 else s, v + o))
            f.reta(N_CHAPA, q(6.0, v), q(s + 130.0, v))
        f.reta(N_CHAPA, q(0.0, o), q(0.0, h + o))
        f.reta(N_CHAPA, q(6.0, 0.0), q(6.0, h))
        f.reta(N_CHAPA, q(s, e + o), q(s, h + o))
        isolante(f, -168.0, -3.0, 2.0, h - 2, lambda p: q(*p))
        isolante(f, 9.0, s + 128.0, 2.0, h - 2, lambda p: q(*p))
        for a in (-170.0, s + 130.0):
            mt.quebra(f, q(a, 0.0), q(a, h))
        f.anel(N_PERFIL, [q(no_parafuso + a, b - 1.0) for a, b in contorno(t.perfil)])
        mt.parafuso(f, q(no_parafuso, h + o + 0.5), q(0.0, 1.0), t.no_apoio.compr + 4.0)
        fita_cortada(f, [q(s - 42.0, h), q(s - 20.0, h), q(s - 20.0, h + 4.0), q(s - 42.0, h + 4.0)])
        mt.parafuso(f, q(s - 60.0, e + o + 0.5), q(0.0, 1.0), fx.COSTURA.compr, fx.COSTURA.d)
        f.medida(q(0.0, h), q(s, h), q(0.0, 1.0), COTA_2 + 2.0, f"{s:.0f}")
        f.medida(q(s - 20.0, h), q(s, h), q(0.0, 1.0), COTA_1, "20")
        for a, b in ((0.0, e), (e, h)):
            f.medida(q(s + 130.0, a), q(s + 130.0, b), q(1.0, 0.0), COTA_1, _mm(b - a))
        fundo = 0.28 * t.perfil.h
        for a, b in ((no_parafuso - larga / 2, no_parafuso), (no_parafuso, no_parafuso + larga / 2)):
            f.medida(q(a, -fundo), q(b, -fundo), q(0.0, -1.0), 1.0, "IGUAL" if larga * f.k / ESCALA > 17.0 else "=")
        f.medida(q(no_parafuso - larga / 2, -t.perfil.h), q(no_parafuso + larga / 2, -t.perfil.h), q(0.0, -1.0), COTA_1, f"MÍN. {fx.MESA_NO_TRANSPASSE:.0f}")
        caixa = (q(-170.0, 0)[0], -0.5 * t.perfil.h, q(s + 130.0, h)[0] + 10.0 * ESCALA, h)
        em_coluna(f, caixa, [([t.no_apoio.texto, "NO MEIO DA MESA"], q(no_parafuso - 6.0, h + 6.0), -1.0), ([fx.FITA_DO_TRANSPASSE, "A 20 mm DA PONTA"], q(s - 21.0, h + 3.5), 1.0),
                             ([fx.COSTURA.texto, "NA ONDA BAIXA"], q(s - 56.0, e - 6.0), 1.0)])
    montar(f, x0, y0, [[("PERSPECTIVA", espaco), ("PERSPECTIVA DO TRANSPASSE MONTADO", montada)], [("CORTE NO TRANSPASSE", corte)]])
    onde = "Transpasse das telhas"
    return [(fx.COSTURA.texto, f"{onde}, na onda baixa", f"{n:02d}x por telha"), (fx.FITA_DO_TRANSPASSE, onde, "Largura da telha")]


# --- cumeeira -----------------------------------------------------------------------------------------------------------------
def _agua(lado: float) -> np.ndarray:
    return mf._agua(GRAUS, lado)


def _as_duas_aguas(c: Cena, t: Isotelha, compr: float) -> None:
    for lado in (-1.0, 1.0):
        R = _agua(lado)
        t.por(c, -compr, -6.0, R=R)
        c.por(mover(terca(t.perfil, -170.0, t.comeco - 40.0, t.fim + 190.0, -1.0, vira=True), R))


def cumeeira(f: _Folha, t: Isotelha, x0: float, y0: float) -> list:
    """Manual v09, «Cumeeira trapezoidal»: 300 em cada água, presa no alto do trapézio com o parafuso da terça e costurada na onda baixa."""
    aba, n = fx.ABA_TRAPEZOIDAL, fx.COSTURA_NA_CUMEEIRA_DA_ISOTELHA
    r = math.radians(GRAUS)

    def peca(a, b, alto):
        """A cumeeira de x = a até b, com a dobra no plano da cumeeira."""
        linha = t.cima(a, b)
        secoes = []
        for lado, ate in ((-1.0, aba), (-1.0, None), (1.0, aba)):
            R = _agua(lado)
            secoes.append([R @ (x, -ate if ate else (z + 3.0) * math.tan(r), z + 3.0) + (0.0, 0.0, alto) for x, z in linha])
        return chapa(secoes, tipo="rufo")

    def espaco(f, x, y):
        c, sobe = Cena(), 480.0
        _as_duas_aguas(c, t, 900.0)
        c.por(peca(-t.meia - t.rampa - 6.0, t.fim, sobe))
        longos, curtos = [], []
        for lado in (-1.0, 1.0):
            R, n_ = _agua(lado), _agua(lado) @ (0.0, 0.0, 1.0)
            c.por(*(mover(w, R) for w in fita(t.cima(), -aba + 30.0, 30.0)))
            longos.append([])
            for k in range(t.ondas + 1):
                p = R @ (k * t.passo, -170.0, t.h)
                longos[-1].append(c.parafuso(p, sobe + 70.0, t.no_apoio.compr, furos=[p + (0.0, 0.0, sobe + 3.0)], vezes=1.6))
            curtos.append([c.parafuso(R @ (v, -aba + 50.0, t.e + 3.0) + (0.0, 0.0, sobe), 0.0, 20.0, n_) for v in
                           (t.meia + t.rampa + 90.0, t.passo - t.meia - t.rampa - 90.0, t.passo + t.meia + t.rampa + 90.0, t.util - t.meia - t.rampa - 90.0)])
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, mf.DA_BEIRA)
        R = _agua(1.0)
        t.no_topo(f, em, -900.0, _agua(-1.0))
        em_coluna(f, caixa, [([t.no_apoio.texto, "NO ALTO DO TRAPÉZIO"], em(longos[1][-1]), 1.0), ([fx.COSTURA.texto, f"{n:02d}x POR TELHA, NA ONDA BAIXA"], em(curtos[0][0]), -1.0),
                             (["CUMEEIRA TRAPEZOIDAL"], em(R @ (t.fim - 5.0, -0.7 * aba, t.h) + (0.0, 0.0, sobe)), 1.0),
                             ([fx.FITA_DO_TRANSPASSE], em(_agua(-1.0) @ (t.comeco + 4.0, -aba + 30.0, t.no_comeco)), -1.0),
                             ([f"{t.apoio} {t.perfil.nome}"], em(R @ (t.fim + 180.0, -150.0, -0.6 * t.perfil.h)), 1.0)])

    def perfil(f, x, y):
        f.em(x, y, NO_CORTE)
        def q(a, b, lado):
            return (lado * (a * math.cos(r) + b * math.sin(r)), -a * math.sin(r) + b * math.cos(r))
        h = t.alta
        cima = [q(aba, h, -1.0), q(-h * math.tan(r), h, 1.0), q(aba, h, 1.0)]
        baixo = [q(aba, 0.0, -1.0), (0.0, 0.0), q(aba, 0.0, 1.0)]
        for a, b in (*zip(cima, cima[1:]), *zip(baixo, baixo[1:]), (cima[0], baixo[0]), (cima[-1], baixo[-1])):
            f.reta(N_CHAPA, a, b)
        f.medida(cima[0], cima[1], (-math.sin(r), math.cos(r)), COTA_1, f"{aba:.0f}")
        f.medida(cima[1], cima[2], (math.sin(r), math.cos(r)), COTA_1, f"{aba:.0f}")
        angulo(f, (0.0, 0.0), baixo[0], baixo[2], f"MÍN. {fx.MENOR_ANGULO_DA_CUMEEIRA:.0f}°", 8.0)

    def das_pecas(f, x, y):
        c = Cena()
        a, b = -t.meia - t.rampa - 6.0, t.meia + t.rampa + 6.0
        c.por(peca(a, b + 130.0, 0.0), peca(a - 130.0, b, 150.0))
        altos = [c.parafuso(_agua(lado) @ (0.0, -230.0, t.h + 3.0), 190.0, 22.0, furos=[_agua(lado) @ (0.0, -230.0, t.h + 3.0) + (0.0, 0.0, 150.0)]) for lado in (-1.0, 1.0)]
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, mf.DA_BEIRA)
        em_coluna(f, caixa, [(["UM TRAPÉZIO DE UMA", "SOBRE A OUTRA"], em(altos[1]), 1.0)])
    montar(f, x0, y0, [[("PERSPECTIVA", espaco)], [("PERFIL DA CUMEEIRA", perfil), ("ENCAIXE DAS PEÇAS", das_pecas)]])
    return [(f"Cumeeira trapezoidal, {aba:.0f} + {aba:.0f} mm", "Cumeeira", "01 peça por telha"), (f"{t.no_apoio.texto}, na onda alta", "Cumeeira e apoio", f"{t.quantos:02d}x por telha em cada {t.apoio.lower()}"),
            (fx.COSTURA.texto, "Cumeeira, na onda baixa", f"{n:02d}x por telha"), (fx.FITA_DO_TRANSPASSE, "Cumeeira", "Ao longo de cada aba")]


def por_dentro(f: _Folha, t: Isotelha, x0: float, y0: float) -> list:
    """Manual v09, «Acabamento interno cumeeira aço/aço»: 65 em cada água, com bainhas de 10 e rebites a cada 300."""
    aba, r = fx.DE_DENTRO_DA_CUMEEIRA, math.radians(GRAUS)
    d = (aba * math.cos(r), -aba * math.sin(r))

    def peca(x1, x2, baixa=0.0):
        linha = [(-d[0], d[1] - baixa), (0.0, -baixa), (d[0], d[1] - baixa)]
        return chapa([[(x, y, z) for y, z in linha] for x in (x1, x2)], tipo="rufo")

    def espaco(f, x, y):
        c = Cena()
        for lado in (-1.0, 1.0):
            R = _agua(lado)
            t.por(c, -900.0, -6.0, R=R)
            c.por(mover(terca(t.perfil, -170.0, t.comeco, t.fim + 230.0, -1.0, vira=True), R))
        c.por(peca(t.comeco, t.fim + 120.0, 3.0))
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, mf.DA_BEIRA)
        t.no_topo(f, em, -900.0, _agua(-1.0))
        em_coluna(f, caixa, [(["ACABAMENTO INTERNO"], em((t.fim + 110.0, 0.0, -4.0)), 1.0), ([f"{t.apoio} {t.perfil.nome}"], em(_agua(1.0) @ (t.fim + 220.0, -150.0, -0.6 * t.perfil.h)), 1.0),
                             ([mt.caixa_alta(t.d)], em(_agua(-1.0) @ (t.passo * 0.5, -500.0, t.e)), -1.0)])

    def solta(f, x, y):
        c = Cena()
        c.por(peca(0.0, 400.0))
        c.por(*(chapa([[(0.0, s * d[0], d[1]), (400.0, s * d[0], d[1])], [(0.0, s * (d[0] - 10 * math.cos(r)), d[1] + 10 * math.sin(r) - 4.0), (400.0, s * (d[0] - 10 * math.cos(r)), d[1] + 10 * math.sin(r) - 4.0)]], (0, 0, -0.6), "rufo") for s in (-1.0, 1.0)))
        altos = [c.parafuso((v, s * 0.72 * d[0], 0.72 * d[1]), 18.0, 15.0, (0.0, 0.0, 1.0), grosso=4.0, vezes=1.6) for v in (50.0, 350.0) for s in (-1.0, 1.0)]
        em, caixa = c.desenhar(f, MIUDO, x, y, mf.DA_BEIRA)
        a, b = em((50.0, -0.72 * d[0], 0.72 * d[1])), em((350.0, -0.72 * d[0], 0.72 * d[1]))
        cota_ao_lado(f, a, b, np.subtract(em((0, -75.0, -15.0)), em((0, 0, 0))), f"{fx.CADA_REBITE_DE_DENTRO:.0f}")
        em_coluna(f, caixa, [([fx.REBITE, f"01x A CADA {fx.CADA_REBITE_DE_DENTRO:.0f} mm", "POR BAIXO, EM CADA ABA"], em(altos[3]), 1.0)])

    def perfil(f, x, y):
        f.em(x, y, GRANDE)
        dobras(f, [(-d[0], d[1]), (0.0, 0.0), d], 1.0, {1: "PELA INCLINAÇÃO"}, (0, -1))
        u = ESCALA / f.k
        for s in (-1.0, 1.0):
            f.texto(N_COTA, f"{fx.BAINHA:.0f}", f.p((s * (d[0] - 4.0), d[1] - 4.0 * u)))
    montar(f, x0, y0, [[("PERSPECTIVA", espaco)], [("PERSPECTIVA DO ACABAMENTO", solta), ("PERFIL DO ACABAMENTO", perfil)]])
    return [(f"Acabamento interno {aba:.0f} + {aba:.0f} mm", "Cumeeira, por dentro", "01 peça a cada 3 m"), (fx.REBITE, "Cumeeira, por dentro", f"01x a cada {fx.CADA_REBITE_DE_DENTRO:.0f} mm em cada aba")]


# --- acabamentos da beirada -----------------------------------------------------------------------------------------------------
def _lateral(tipo: str):
    """O acabamento do lado do trapézio cheio (A) ou do vazio (B), que o manual mostra à esquerda da telha."""
    def fazer(f: _Folha, t: Isotelha, x0: float, y0: float) -> list:
        e, h = t.e, t.h
        desce = fx.lateral(e)
        do_manual = fx.acabamento_lateral(e, tipo)
        volta = do_manual[4][0]
        # em coordenadas da telha, com a borda do acabamento à esquerda; no B, a telha é vista pelo outro lado
        borda = (t.comeco if tipo == "A" else t.util - t.fim) - (volta if tipo == "A" else 0.0) + (0.0 if tipo == "B" else 4.0)
        pontos = [(x + borda, y + h + 3.0) for x, y in do_manual]
        if tipo == "B":                                      # a volta vai até a face do isolante, seja qual for a distância dela
            borda = -t.fim + t.util - 3.0
            pontos = [(x + borda, y + h + 3.0) for x, y in do_manual]
        compr = 1700.0

        def espaco(f, x, y):
            c = Cena(cavaleira(142.0, 0.62))
            corpos = [w for w in t.corpos(0.0, compr) if w is not None]
            if tipo == "B":
                corpos = [mover(w, np.diag([-1.0, 1.0, 1.0]), (t.util, 0.0, 0.0)) for w in corpos]
            c.por(*corpos)
            emenda = 1150.0
            c.por(ao_longo(pontos, 0.0, emenda + 20.0, (0.8, 0.0, 1.0), "rufo"), ao_longo(pontos, emenda, compr, (0.4, 0.0, 0.5), "rufo"))
            altos = [c.parafuso((0.0, v, h + 4.0), 26.0, fx.COSTURA.compr, grosso=fx.COSTURA.d) for v in (150.0, 650.0, emenda + 10.0, compr - 50.0)]
            em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, (-90.0, 0.0))
            a, b = em((0.0, 150.0, h)), em((0.0, 650.0, h))
            t.no_topo(f, em, 0.0, vira=tipo == "B")
            cota_ao_lado(f, a, b, (115.0, 75.0), f"{fx.CADA_COSTURA:.0f}")
            em_coluna(f, caixa, [([fx.COSTURA.texto, f"01x A CADA {fx.CADA_COSTURA:.0f} mm"], em(altos[1]), -1.0), ([f"ACABAMENTO TIPO {tipo}"], em((borda, 850.0, h - 0.3 * desce)), -1.0),
                                 (["TRANSPASSE DE 20 mm", "COSTURADO"], em((borda, emenda + 10.0, h - 10.0)), -1.0), ([mt.caixa_alta(t.d)], em((t.util, 700.0, h)), 1.0)])

        def frente(f, x, y):
            f.em(x, y, NO_CORTE)
            n = len(f.objetos)
            t.cortada(f, aba=False)
            if tipo == "B":
                _espelhar(f, n, t.util / 2)
            grossa(f, N_CHAPA, pontos, 1.6)
            mt.parafuso(f, (0.0, h + 14.0), (0.0, 1.0), fx.COSTURA.compr, 7.0)
            em_coluna(f, (borda, -20.0, t.util + 40.0, h + 10.0), [([f"ACABAMENTO TIPO {tipo}"], (borda, h - 0.25 * desce), -1.0), (["TRAPÉZIO VAZIO" if tipo == "A" else "TRAPÉZIO CHEIO"], (t.util + 20.0, h - 20.0), 1.0)])

        def perfil(f, x, y):
            f.em(x, y, GRANDE)
            dobras(f, do_manual, -1.0, {1: f"{fx.GRAUS_DA_LATERAL:.0f}°"}, (-1,), {2: f"A = {_mm(desce)}"}, troca=(3, 4), diz_bainha=True)

        def do_a(f, x, y):
            f.em(x, y, MIUDO)
            tabela(f, 0.0, 0.0, ("ESPESSURA", "A"), [(str(k), _mm(v)) for k, v in fx.NA_LATERAL.items()], da_obra(e, list(fx.NA_LATERAL)))

        def transpasse(f, x, y):
            c = Cena(cavaleira(142.0, 0.62))
            c.por(ao_longo(pontos, -60.0, 20.0, (0.8, 0.0, 1.0), "rufo"), ao_longo(pontos, 0.0, 120.0, (0.4, 0.0, 0.5), "rufo"))
            c.parafuso((0.0, 10.0, h + 4.0), 20.0, fx.COSTURA.compr, grosso=fx.COSTURA.d, vezes=1.2)
            em, _caixa = c.desenhar(f, MIUDO, x, y, (-90.0, 0.0))
            f.reta(N_CHAPA, em((borda, 0.0, h + 3.0)), em((borda, 0.0, h + 3.0 - desce)), False)
            cota_ao_lado(f, em((borda, 20.0, h - 0.6 * desce)), em((borda, 0.0, h - 0.6 * desce)), (-40.0, -30.0), "20")
        montar(f, x0, y0, [[("PERSPECTIVA", espaco), ("TRANSPASSE", transpasse)], [("VISTA DE FRENTE", frente), ("PERFIL DO ACABAMENTO", perfil), ("TABELA DO A", do_a)]])
        lado = "cheio" if tipo == "A" else "vazio"
        return [(f"Acabamento lateral tipo {tipo}, A = {_mm(desce)} mm", f"Lateral do trapézio {lado}", "01 peça a cada 3 m"), (fx.COSTURA.texto, "Acabamento lateral, na onda alta", "01x a cada 500 mm")]
    return fazer


tipo_a, tipo_b = _lateral("A"), _lateral("B")


def _espelhar(f: _Folha, desde: int, meio: float) -> None:
    """Os objetos a partir de `desde` vistos pelo outro lado, em volta de x = meio (mm da vista)."""
    m = f.p((meio, 0.0))[0]
    for o in f.objetos[desde:]:
        o.primitiva.pontos = [(2 * m - q[0], q[1]) for q in o.primitiva.pontos]


def da_frente(f: _Folha, t: Isotelha, x0: float, y0: float) -> list:
    """Manual v09, «Acabamento trapezoidal com pingadeira»: a chapa recortada no trapézio que fecha o topo da telha no beiral."""
    e, h = t.e, t.h
    abinha, volta, pinga, bainha = fx.FRENTE
    cheia = [*t.cima(t.comeco, t.util - t.meia - t.rampa), (t.face, e)]
    xs = [0.0]
    for v in fx.REBITES_DA_FRENTE:
        xs.append(xs[-1] + v)

    def alto(x):
        return float(np.interp(x, *zip(*cheia)))

    def placa(leva):
        anel = [(t.comeco + leva, -pinga), *((x + leva, z) for x, z in cheia), (t.face + leva, -pinga)]
        return vs.prisma(anel, -3.0, -1.0, EM_Y, ZERO, tipo="rufo")

    def espaco(f, x, y):
        c = Cena()
        altos = []
        for k in range(2):
            leva = k * t.util
            c.por(*(mover(w, np.eye(3), (leva, 0.0, 0.0)) for w in t.corpos(0.0, 620.0) if w is not None), placa(leva))
            for v in xs:
                z = alto(v)
                altos.append(c.parafuso((v + leva, 12.0, z + 1.0), 14.0, 15.0, grosso=4.0, vezes=1.8))
                c.por(ao_longo([(v + leva - 14.0, z + 1.5), (v + leva + 14.0, z + 1.5)], -2.0, 24.0, (0, 0, -1.0), "rufo"))
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, (238.0, 30.0))
        em_coluna(f, caixa, [([fx.REBITE], em(altos[-2]), 1.0), (["ACABAMENTO TRAPEZOIDAL"], em((1.5 * t.util, -3.0, 0.4 * e)), 1.0), ([fx.MASSA, "ENTRE A CHAPA E A TELHA"], em((1.3 * t.util, -2.0, e)), 1.0),
                             ([mt.caixa_alta(t.d)], em((0.25 * t.util, 400.0, e)), -1.0)])

    def frente(f, x, y):
        f.em(x, y, NO_CORTE)
        f.anel(N_CHAPA, [(t.comeco, -pinga), *cheia, (t.face, -pinga)])
        f.anel(N_CHAPA, [(t.face, e - 4.0), (t.face + 25.0, e - 4.0), (t.face + 25.0, e - 20.0), (t.face, e - 20.0)])
        for v in xs:
            rebite(f, (v, alto(v) + 1.0), (0.0, 1.0))
        for a, b in zip(xs, xs[1:]):
            f.medida((a, h), (b, h), (0.0, 1.0), COTA_1 + 1.0, _mm(b - a))

    def corte(f, x, y):
        f.em(x, y, GRANDE)
        m = -75.0
        for v in (0.0, e, h):
            f.reta(N_CHAPA, (m, v), (0.0, v))
        mt.quebra(f, (m, 0.0), (m, h))
        isolante(f, m + 2, -2.0, 2.0, h - 2)
        grossa(f, N_CHAPA, [(-abinha, h + 1.0), (1.0, h + 1.0), (1.0, -pinga)], 0.8)
        f.reta(N_CHAPA, (-abinha, e + 1.0), (1.0, e + 1.0))
        f.reta(N_CHAPA, (-volta, -1.0), (1.0, -1.0))
        massa(f, (-1.5, h - 2.0), 1.6)
        rebite(f, (-4.5, h + 1.5), (0.0, 1.0))
        f.medida((1.0, 0.0), (1.0, e), (1.0, 0.0), COTA_1, _mm(e))
        f.medida((1.0, e), (1.0, h), (1.0, 0.0), COTA_1, _mm(h - e))
        em_coluna(f, (m, -pinga, 14.0, h), [([fx.REBITE, f"ATÉ {max(fx.REBITES_DA_FRENTE):.0f} mm ENTRE ELES"], (-2.0, h + 3.0), 1.0), ([fx.MASSA], (0.0, h - 3.0), 1.0),
                                            (["02 REBITES POR PEÇA", "POR BAIXO"], (-9.0, -2.0), -1.0)])

    def perfil(f, x, y):
        f.em(x, y, GRANDE)
        grossa(f, N_CHAPA, [(-abinha, h), (0.0, h), (0.0, -pinga), (-1.8, -pinga), (-1.8, 0.0), (-volta, 0.0)], 0.8)
        f.reta(N_CHAPA, (-abinha, e), (0.0, e))
        f.reta(N_CHAPA, (-volta, 1.8), (-volta + bainha, 1.8))
        f.medida((-abinha, h), (0.0, h), (0.0, 1.0), COTA_1, _mm(abinha))
        f.medida((0.0, e), (0.0, h), (1.0, 0.0), COTA_1, _mm(h - e))
        f.medida((0.0, 0.0), (0.0, e), (1.0, 0.0), COTA_1, _mm(e))
        f.medida((-volta, -pinga), (-volta, 0.0), (-1.0, 0.0), COTA_1, _mm(pinga))
        f.medida((-volta, -pinga), (0.0, -pinga), (0.0, -1.0), COTA_1, _mm(volta))
        f.medida((-volta, 1.8), (-volta + bainha, 1.8), (0.0, 1.0), 3.0, _mm(bainha))
    montar(f, x0, y0, [[("PERSPECTIVA", espaco)], [("VISTA DE FRENTE", frente)], [("CORTE NO BEIRAL", corte), ("PERFIL DO ACABAMENTO", perfil)]])
    return [("Acabamento trapezoidal com pingadeira", "Topo da telha no beiral", "01 peça por telha"), (fx.REBITE, "Topo da telha no beiral", "06x por cima e 02x por baixo, por telha"),
            (fx.MASSA, "Topo da telha no beiral", "Largura da telha")]


def um_no_outro(f: _Folha, t: Isotelha, x0: float, y0: float) -> list:
    """Manual v09, «Transpasse transversal de rufos»: o rufo em L, com os parafusos a cada 100 nas duas abas, e a vista em perfil."""
    s = fx.DO_RUFO

    def espaco(f, x, y):
        c = Cena(cavaleira(145.0, 0.85))
        m, a, b, alto = s / 2, 90.0, 340.0, 250.0
        for sobe, x1, x2 in ((4.0, -m - a, m), (0.0, -m, m + a + 30.0)):
            c.por(chapa([[(v, b - sobe, alto + (0.0 if sobe else 30.0)), (v, b - sobe, sobe), (v, 0.0, sobe)] for v in (x1, x2)], (0.0, 1.4, -1.4), "rufo"))
        altos = [c.parafuso((0.0, v, 4.5), 14.0, fx.COSTURA.compr, grosso=fx.COSTURA.d, vezes=1.6) for v in (60.0, 160.0, 260.0)]
        for z in (80.0, 180.0):
            c.parafuso((0.0, b - 4.5, z), 0.0, 20.0, (0.0, -1.0, 0.0), vezes=1.8)
        em, caixa = c.desenhar(f, NO_CORTE, x, y, (-90.0, 0.0))
        for v in (35.0, 43.0, 51.0):
            f.reta(N_OCULTA, em((v, b - 4.0, alto)), em((v, b - 4.0, 4.0)), False)
            f.reta(N_OCULTA, em((v, b - 4.0, 4.0)), em((v, 0.0, 4.0)), False)
        for v in (1.5, 4.0):
            f.reta(N_OCULTA, em((m + v, b - 2.0, alto)), em((m + v, b - 2.0, 2.0)))
            f.reta(N_OCULTA, em((m + v, b - 2.0, 2.0)), em((m + v, 0.0, 2.0)))
        cota_ao_lado(f, em((0.0, b, 80.0)), em((0.0, b, 180.0)), (-60.0, 0.0), f"{fx.CADA_NO_TRANSPASSE:.0f}")
        for v in (60.0, 160.0):
            cota_ao_lado(f, em((-m - a, v, 4.0)), em((-m - a, v + 100.0, 4.0)), (-28.0, -40.0), f"{fx.CADA_NO_TRANSPASSE:.0f}")
        em_coluna(f, caixa, [([fx.COSTURA.texto, f"01x A CADA {fx.CADA_NO_TRANSPASSE:.0f} mm"], em(altos[2]), 1.0), ([fx.MASSA, "NA PONTA DO DE CIMA"], em((m + 4.0, b, 0.55 * alto)), 1.0),
                             ([fx.FITA_DA_COSTURA], em((43.0, b, 0.9 * alto)), 1.0)])

    montar(f, x0, y0, [[("PERSPECTIVA", espaco)], [("PERFIL DO RUFO", mf.perfil_do_transpasse)]])
    return mf.itens_do_transpasse()
