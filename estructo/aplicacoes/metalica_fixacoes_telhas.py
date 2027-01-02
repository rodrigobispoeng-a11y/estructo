"""AS.2z7: as figuras de montagem da telha trapezoidal, iguais às do manual da TP-40 (`modelo.fixacoes_fechamento`): a fixação no apoio, a costura, o transpasse,
a cumeeira, os rufos da lateral e do alto e o transpasse deles, cada uma com a perspectiva explodida, o corte e o perfil da chapa. Medidas em mm. Sem Qt."""
from __future__ import annotations

import math

import numpy as np

from estructo.aplicacoes import metalica_telha_detalhes as mt
from estructo.aplicacoes.metalica_figuras import (
    ESCALA,
    Cena,
    ao_longo,
    cavaleira,
    chapa,
    contorno,
    cota_ao_lado,
    dobras,
    em_coluna,
    fita,
    fita_cortada,
    grossa,
    isolante,
    massa,
    montar,
    mover,
    terca,
)
from estructo.aplicacoes.metalica_folha import (
    COTA_1,
    COTA_2,
    N_CHAPA,
    N_OCULTA,
    N_PERFIL,
    N_QUADRO,
    _Folha,
    _mm,
)
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fixacoes_fechamento as fx
from estructo.modelo import produtos_fechamento as pr

DE_LADO = (242.6, 31.0)      # de onde se olha a água: as ondas descem para a direita e o apoio sobe devagar
DA_BEIRA = (-48.0, 27.0)     # a cumeeira e as beiradas: a linha delas desce para a direita
NA_PERSPECTIVA, NO_CORTE, MIUDO = 5 / 15, 0.5, 1.0                # 1:15, 1:10 e 1:5
GRAUS_DA_CUMEEIRA = 12.0     # a menor inclinação com que a cumeeira e o shed são desenhados, para a dobra se ver


class Telha:
    """As medidas da telha de um grupo de macros."""

    def __init__(self, xs, perfil) -> None:
        d = self.d = xs[0]
        p = self.p = d.p.produto
        self.xs, self.perfil = xs, perfil
        self.ondas = max(1, round(p.util / p.passo))
        self.passo, self.util, self.e, self.alta = 1000 * p.util / self.ondas, 1000 * p.util, 1000 * d.p.variante.nucleo, 1000 * p.altura
        self.h = self.e + self.alta
        self.alem = max(0.0, (mt.largura_total(p) - self.util) / 2) or 0.25 * self.passo
        self.apoio = "TERÇA" if d.macro.tipo == cj.COBRIR else "LONGARINA"
        self.no_apoio = fx.no_apoio(p, d.p.variante)
        self.quantos = mt.por_telha(d)
        self.graus = math.degrees(math.atan(max((f.inclinacao for f in d.p.faces), default=0.1))) if d.macro.tipo == cj.COBRIR else 0.0

    def linha(self, a: float, b: float, sobe: float = 0.0) -> list[tuple[float, float]]:
        """A face de cima da telha entre a e b."""
        if self.p.crista:
            return [(x, z + self.e + sobe) for x, z in mt.onda(self.p, a, b)]
        n = max(2, round(10 * (b - a) / self.passo))
        return [(x, self.e + sobe + self.alta * (1 + math.cos(2 * math.pi * x / self.passo)) / 2) for x in np.linspace(a, b, n + 1)]

    def corpo(self, a: float, b: float, y1: float, y2: float, sobe: float = 0.0):
        linha = self.linha(a, b, sobe)
        if not self.e:
            return ao_longo(linha, y1, y2)
        return ao_longo(linha, y1, y2, (0.0, 0.0, -self.e))          # com o isolante, a face de baixo acompanha a de cima na vista

    def nas_baixas(self) -> list[float]:
        return [(i + 0.5) * self.passo for i in pr.nas_ondas(self.ondas, self.quantos)]

    def nas_altas(self, n: int) -> list[float]:
        return [i * self.passo for i in pr.nas_ondas(self.ondas + 1, n)]

    def de_traves(self, f: _Folha, a: float, b: float, sobe: float = 0.0) -> None:
        """A telha cortada de través, entre a e b."""
        linha = self.linha(a, b, sobe)
        f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in linha])
        if self.e:
            f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in (linha[0], (a, sobe), (b, sobe), linha[-1])])
            isolante(f, a + 3, b - 3, sobe + 2, sobe + self.e - 2)


# --- fixação e costura ------------------------------------------------------------------------------------------------
def no_apoio(f: _Folha, t: Telha, x0: float, y0: float) -> list:
    """TP-40, «Fixação da telha na terça metálica»: a telha inteira sobre o apoio, com os parafusos levantados, e a vista de frente."""
    compr, consumo = 1400.0, f"{t.quantos:02d}x POR TELHA EM CADA {t.apoio}"

    def espaco(f, x, y):
        c, h = Cena(), t.perfil.h
        a, b = -t.alem - 60.0, t.util + t.alem + 60.0
        c.por(terca(t.perfil, compr / 2, a, b, -1.0), t.corpo(-t.alem, t.util + t.alem, 0.0, compr))
        altos = [c.parafuso((q, compr / 2, t.e), 45.0, t.no_apoio.compr) for q in t.nas_baixas()]
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DE_LADO)
        for s in (-t.perfil.b / 2, t.perfil.b / 2):          # a mesa por baixo da telha
            f.reta(N_OCULTA, em((-t.alem, compr / 2 + s, 0.0)), em((t.util + t.alem, compr / 2 + s, 0.0)), False)
        em_coluna(f, caixa, [([t.no_apoio.texto, consumo], em(altos[-1]), 1.0), ([f"{t.apoio} {t.perfil.nome}"], em((a, compr / 2 - 0.4 * t.perfil.b, -0.6 * h)), -1.0),
                             ([mt.caixa_alta(t.d)], em((0.0, 0.8 * compr, t.h)), -1.0)])

    def frente(f, x, y):
        f.em(x, y, NO_CORTE)
        a, b = -t.alem - 60.0, t.util + t.alem + 60.0
        t.de_traves(f, -t.alem, t.util + t.alem)
        h, e = t.perfil.h, max(1000 * getattr(t.perfil, "t", 0.002), 6.0)
        for z in (-1.0, -e, -h + e, -h):
            f.reta(N_PERFIL, (a, z), (b, z))
        for q in (a, b):
            mt.quebra(f, (q, -h), (q, 0.0))
        for q in t.nas_baixas():
            mt.parafuso(f, (q, t.e + 1.0), (0.0, 1.0), t.no_apoio.compr + 8.0, 7.0)
        f.medida((0.0, -e), (t.util, -e), (0.0, -1.0), 0.45 * h * f.k / ESCALA * 0.5, _mm(t.util))
        em_coluna(f, (a, -h, b, t.h), [(["FIXAR NA ONDA BAIXA"], (t.nas_baixas()[-1] + 6.0, t.e + 6.0), 1.0)])
    montar(f, x0, y0, [[("PERSPECTIVA", espaco)], [("VISTA DE FRENTE", frente)]])
    return [(f"{t.no_apoio.texto}, na onda baixa", "Apoio", consumo.capitalize())]


def costura(f: _Folha, t: Telha, x0: float, y0: float) -> list:
    """TP-40, «Costuras das telhas»: a vizinha levantada, a fita na última onda alta e os parafusos a cada 500."""
    compr, sobe = 1400.0, 190.0
    ys = [200.0 + fx.CADA_COSTURA * i for i in range(3)]

    def espaco(f, x, y):
        c = Cena()
        c.por(t.corpo(-t.alem, t.util + t.alem, 0.0, compr), t.corpo(t.util - t.alem, t.util + t.passo + t.alem, 0.0, compr, sobe))
        larga = max(1000 * t.p.crista, 24.0)
        for k in range(3):
            s = t.util - larga / 2 + k * larga / 3
            c.por(ao_longo([(s, t.h + 1.5), (s + larga / 3, t.h + 1.5)], 0.0, compr, (0, 0, -1.0), "fita"))
        altos = [c.parafuso((t.util, q, t.h + 2.0), sobe + 55.0, fx.COSTURA.compr, furos=[(t.util, q, t.h + sobe)], grosso=fx.COSTURA.d) for q in ys]
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DE_LADO)
        a, b = em((t.util, ys[2], t.h)), em((t.util, ys[1], t.h))
        u = np.subtract(em((t.util - 300.0, 0, 0)), em((t.util, 0, 0)))
        cota_ao_lado(f, a, b, u, f"{fx.CADA_COSTURA:.0f}")
        em_coluna(f, caixa, [([fx.COSTURA.texto, f"01x A CADA {fx.CADA_COSTURA:.0f} mm"], em(altos[1]), 1.0),
                             ([fx.FITA_DA_COSTURA, "ENTRE AS TELHAS"], em((t.util + larga / 2, 40.0, t.h + 2)), 1.0)])

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        sobe, meia = 46.0, 500 * t.p.crista or 12.0
        t.de_traves(f, t.util - t.passo - meia, t.util + t.alem)
        t.de_traves(f, t.util - t.alem, t.util + t.passo + meia, sobe)
        fita_cortada(f, [(t.util - 0.7 * meia, t.h + 1), (t.util + 0.7 * meia, t.h + 1), (t.util + 0.7 * meia, t.h + 7), (t.util - 0.7 * meia, t.h + 7)])
        mt.parafuso(f, (t.util, t.h + sobe + 1.0), (0.0, 1.0), fx.COSTURA.compr, fx.COSTURA.d)
        caixa = (t.util - t.passo - meia, 0.0, t.util + t.passo + meia, t.h + sobe)
        em_coluna(f, caixa, [([fx.COSTURA.texto, "COSTURAR NA ONDA ALTA"], (t.util - 6.0, t.h + sobe + 6.0), -1.0),
                             ([fx.FITA_DA_COSTURA], (t.util + 0.7 * meia, t.h + 4.0), 1.0)])
    montar(f, x0, y0, [[("PERSPECTIVA", espaco)], [("CORTE NA COSTURA", corte)]])
    return [(fx.COSTURA.texto, "Costura lateral, na onda alta", "01x a cada 500 mm"), (fx.FITA_DA_COSTURA, "Costura lateral", "Ao longo da costura")]


def transpasse(f: _Folha, t: Telha, x0: float, y0: float) -> list:
    """TP-40, «Transpasse da telha na terça metálica»: 250 de uma sobre a outra, a fita de través perto da ponta e a costura na onda alta."""
    s, n = fx.DO_TRANSPASSE, fx.costura_no_transpasse(t.p)
    fim, sobe = 750.0, 330.0                                 # a ponta de cima da telha de baixo; a de cima começa em fim − s

    def espaco(f, x, y):
        c, a, b = Cena(), -t.alem, t.util + t.alem
        apoio, da_fita = fim - 60.0, fim - s + 40.0
        c.por(terca(t.perfil, apoio, a - 60.0, b + 60.0, -1.0), t.corpo(a, b, 0.0, fim), *fita(t.linha(a, b), da_fita, 30.0))
        c.por(t.corpo(a, b, fim - s, fim, sobe), t.corpo(a, b, fim, fim + 480.0, sobe + 0.6))
        baixos = [c.parafuso((q, apoio, t.e), 45.0, t.no_apoio.compr) for q in t.nas_baixas()]
        altos = [c.parafuso((q, da_fita, t.h + 2.0), sobe + 50.0, fx.COSTURA.compr, furos=[(q, da_fita, t.h + sobe)], grosso=fx.COSTURA.d) for q in t.nas_altas(n)]
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DE_LADO)
        f.prim(N_OCULTA, "Polilinha", [f.p(em((q, fim, z + sobe + 1.0))) for q, z in t.linha(a, b)])
        for v in (-t.perfil.b / 2, t.perfil.b / 2):
            f.reta(N_OCULTA, em((a, apoio + v, 0.0)), em((b, apoio + v, 0.0)), False)
        p, q = (em((a, v, t.e + sobe)) for v in (fim, fim - s))
        cota_ao_lado(f, p, q, np.subtract(em((-180.0, 0, 0)), em((0.0, 0, 0))), f"{s:.0f}")
        em_coluna(f, caixa, [([fx.COSTURA.texto, f"{n:02d}x POR TELHA"], em(altos[-1]), 1.0), ([t.no_apoio.texto, f"{t.quantos:02d}x POR TELHA"], em(baixos[-1]), 1.0),
                             ([fx.FITA_DO_TRANSPASSE], em((b, da_fita, t.linha(b - 1, b)[-1][1])), 1.0),
                             ([f"{t.apoio} {t.perfil.nome}"], em((a - 60.0, apoio, -0.6 * t.perfil.h)), -1.0)])

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        g = math.radians(t.graus)
        c, z = math.cos(g), math.sin(g)

        def q(a, b):                                         # a desce a água, b afasta dela
            return (a * c + b * z, -a * z + b * c)
        h, e = t.h, t.e
        for a, b, o in ((-170.0, s, 1.2), (0.0, s + 150.0, 0.0)):
            for v in sorted({0.0, e, h} if e else {0.0, h}):
                f.reta(N_CHAPA, q(a, v + o), q(b, v + o))
        f.reta(N_CHAPA, q(0.0, 0.0), q(0.0, h))
        f.reta(N_CHAPA, q(s, 1.2), q(s, h + 1.2))
        for a in (-170.0, s + 150.0):
            mt.quebra(f, q(a, 0.0), q(a, h))
        f.anel(N_PERFIL, [q(50.0 + a, b - 1.0) for a, b in contorno(t.perfil)])
        mt.parafuso(f, q(50.0, e + 2.0), q(0.0, 1.0), t.no_apoio.compr + 4.0)
        k = s - 50.0
        fita_cortada(f, [q(k - 11.1, e + 1), q(k - 11.1, h), q(k + 11.1, h), q(k + 11.1, e + 1)])
        mt.parafuso(f, q(k, h + 2.0), q(0.0, 1.0), fx.COSTURA.compr, fx.COSTURA.d)
        f.medida(q(0.0, h), q(s, h), q(0.0, 1.0), COTA_2, f"{s:.0f}")
        a, b = q(-140.0, h + 14.0), q(-95.0, h + 14.0)       # o caminho da água
        f.reta(N_QUADRO, a, b)
        f.anel(N_QUADRO, [b, np.subtract(b, np.multiply(12.0, q(1.0, 0.35))), np.subtract(b, np.multiply(12.0, q(1.0, -0.35)))])
        caixa = (q(-170.0, 0)[0], q(s + 150.0, 0)[1], q(s + 150.0, h)[0], h)
        em_coluna(f, caixa, [([fx.COSTURA.texto, "COSTURAR NA ONDA ALTA"], q(k + 6.0, h + 8.0), 1.0), ([fx.FITA_DO_TRANSPASSE], q(k + 8.0, e + 0.3 * t.alta), 1.0),
                             ([t.no_apoio.texto, "NA ONDA BAIXA"], q(50.0 - 6.0, e + 6.0), -1.0)])
    montar(f, x0, y0, [[("PERSPECTIVA", espaco)], [("CORTE NO TRANSPASSE", corte)]])
    onde = "Transpasse das telhas"
    return [(f"{t.no_apoio.texto}, na onda baixa", "Apoio", f"{t.quantos:02d}x por telha em cada {t.apoio.lower()}"), (fx.COSTURA.texto, f"{onde}, na onda alta", f"{n:02d}x por telha"),
            (fx.FITA_DO_TRANSPASSE, onde, "Largura da telha")]


# --- cumeeira -----------------------------------------------------------------------------------------------------------
def dentes(t: Telha, a: float, b: float, vira, n, tipo: str = "rufo") -> list:
    """A aba dentada que desce nas ondas baixas, um corpo por onda: `vira(x, z)` dá o ponto no espaço da altura z (da onda) em x; `n`: a espessura."""
    saida, vale, antes = [], [], a
    for x, z in [*t.linha(a, b), (b, t.h)]:
        if z < t.h - 0.5:
            vale.append((x, z))
            continue
        if vale:
            baixo = [vira(u, v + 2.0) for u, v in vale]
            frente = np.array([vira(antes, t.h), *baixo, vira(x, t.h)])
            atras = frente + np.asarray(n, float)
            m = len(frente)
            saida.append(vs.corpo([frente, atras[::-1], *(np.array([frente[i], frente[(i + 1) % m], atras[(i + 1) % m], atras[i]]) for i in range(m))], tipo=tipo))
            vale = []
        antes = x
    return saida


def _agua(graus: float, lado: float):
    """O giro da água: y local é a distância à cumeeira (negativa), z o afastamento. `lado`: −1 a da esquerda de quem olha, 1 a outra."""
    g = math.radians(graus)
    return np.array([[1.0, 0.0, 0.0], [0.0, -lado * math.cos(g), lado * math.sin(g)], [0.0, math.sin(g), math.cos(g)]])


def cumeeira(f: _Folha, t: Telha, x0: float, y0: float) -> list:
    """TP-40, «Cumeeira lisa dentada»: 250 de aba e 50 de dente a 135°, a fita e a costura na onda alta, e a telha presa na onda baixa."""
    aba, dente, n, g = fx.ABA_DA_CUMEEIRA, fx.DENTE, fx.costura_no_transpasse(t.p), max(t.graus, GRAUS_DA_CUMEEIRA)
    r = math.radians(g)

    def espaco(f, x, y):
        c, a, b, compr, sobe = Cena(), -t.alem, t.util + t.alem, 760.0, 540.0
        apoio, da_fita = 150.0, aba - 20.0
        altos, baixos = [], []
        for lado in (-1.0, 1.0):
            R = _agua(g, lado)
            c.por(mover(terca(t.perfil, -apoio, a - 60.0, b + 60.0, -1.0), R), mover(t.corpo(a, b, -compr, -4.0), R))
            c.por(*(mover(w, R) for w in fita(t.linha(a, b), -da_fita, 30.0)))
            baixos.append([c.parafuso(R @ (q, -apoio, t.e), 0.0, t.no_apoio.compr, R @ (0, 0, 1)) for q in t.nas_baixas()])
            alto = np.array([0.0, 0.0, sobe])
            base = R @ (0.0, 0.0, t.h)
            quina = np.array([0.0, 0.0, base[2] + abs(base[1]) * math.tan(r)])               # onde as duas abas se encontram
            c.por(mover(chapa([[(a, 0, 0), (b, 0, 0)], [(a, -aba, 0), (b, -aba, 0)]], tipo="rufo"), R, quina + alto))
            c.por(*(mover(w, R, quina + alto) for w in dentes(t, a, b, lambda x, z: (x, -aba - (t.h - z), z - t.h), (0.0, 1.5, 0.0))))
            altos.append([c.parafuso(R @ (q, -da_fita, 1.0) + quina + alto, 0.0, 20.0, R @ (0, 0, 1)) for q in t.nas_altas(n)])
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DA_BEIRA)
        R = _agua(g, 1.0)
        em_coluna(f, caixa, [([fx.COSTURA.texto, f"{n:02d}x POR TELHA EM CADA ABA"], em(altos[1][-1]), 1.0), (["CUMEEIRA LISA DENTADA"], em(_agua(g, 1.0) @ (b, -0.5 * aba, t.h) + (0, 0, sobe)), 1.0),
                             ([fx.FITA_DO_TRANSPASSE], em(R @ (b, -da_fita, t.linha(b - 1, b)[-1][1])), 1.0), ([t.no_apoio.texto, "NA ONDA BAIXA"], em(baixos[0][0]), -1.0),
                             (["COSTURAR NA ONDA ALTA"], em(altos[0][0]), -1.0)])

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        h, e, fim = t.h, t.e, 390.0
        for lado in (-1.0, 1.0):
            def q(a, b, lado=lado):                          # a: da cumeeira para o beiral; b: afasta da telha
                return (lado * (a * math.cos(r) + b * math.sin(r)), -a * math.sin(r) + b * math.cos(r))
            for v in sorted({0.0, e, h} if e else {0.0, h}):
                f.reta(N_CHAPA, q(4.0, v), q(fim, v))
            f.reta(N_CHAPA, q(4.0, 0.0), q(4.0, h))
            mt.quebra(f, q(fim, 0.0), q(fim, h))
            f.anel(N_PERFIL, [q(150.0 + a, b - 1.0) for a, b in contorno(t.perfil, True)])
            mt.parafuso(f, q(150.0, e + 1.0), np.subtract(q(0, 1), q(0, 0)), t.no_apoio.compr + 4.0)
            k = aba - 18.0
            fita_cortada(f, [q(k - 11.1, e + 1), q(k - 11.1, h), q(k + 11.1, h), q(k + 11.1, e + 1)])
            topo = -h * math.tan(r)                          # onde as abas se encontram, no plano de cima das ondas
            f.prim(N_CHAPA, "Polilinha", [f.p(q(a, b)) for a, b in ((topo, h + 2.5), (aba, h + 2.5), (aba + dente * 0.7071, h + 2.5 - dente * 0.7071))])
            mt.parafuso(f, q(k, h + 3.0), np.subtract(q(0, 1), q(0, 0)), fx.COSTURA.compr, fx.COSTURA.d)
            if lado > 0:
                notas = [([t.no_apoio.texto, "NA ONDA BAIXA"], q(150.0 + 6.0, e + 5.0), 1.0), ([fx.FITA_DO_TRANSPASSE], q(k + 9.0, e + 0.4 * t.alta), 1.0)]
                caixa = (-q(fim, 0)[0], q(fim, 0)[1], q(fim, h)[0], h)
            else:
                notas = [([fx.COSTURA.texto, "NA ONDA ALTA"], q(k + 6.0, h + 8.0), -1.0), (["CUMEEIRA"], q(0.35 * aba, h + 3.0), -1.0)]
            em_coluna(f, (-fim, -fim * math.sin(r), fim, h) if lado < 0 else caixa, notas)

    def perfil(f, x, y):
        f.em(x, y, NO_CORTE)
        a, b = (aba * math.cos(r), -aba * math.sin(r)), math.radians(45.0) + r
        p = (a[0] + dente * math.cos(b), a[1] - dente * math.sin(b))
        pontos = [(-p[0], p[1]), (-a[0], a[1]), (0.0, 0.0), a, p]
        dobras(f, pontos, 1.0, {1: "135°", 2: f"{180 - 2 * g:.0f}°", 3: "135°"})
    montar(f, x0, y0, [[("PERSPECTIVA", espaco), ("PERFIL DA CUMEEIRA", perfil)], [("CORTE NA CUMEEIRA", corte)]])
    return [(f"Cumeeira lisa dentada, {aba:.0f} + {aba:.0f} mm com dentes de {dente:.0f} mm", "Cumeeira", "01 peça por telha"), (fx.COSTURA.texto, "Cumeeira, na onda alta", f"{n:02d}x por telha em cada aba"),
            (fx.FITA_DO_TRANSPASSE, "Cumeeira", "Ao longo de cada aba")]


# --- rufos --------------------------------------------------------------------------------------------------------------
def _parafusos_da_beira(c: Cena, em_y: float, z: float, sobe: float = 50.0, n=(0.0, 0.0, 1.0)) -> list:
    return [c.parafuso((60.0 + fx.CADA_COSTURA * i, em_y, z), sobe, fx.COSTURA.compr, n, grosso=fx.COSTURA.d) for i in range(3)]


def _cota_dos_500(f: _Folha, em, y: float, z: float) -> None:
    a, b = (em((60.0 + fx.CADA_COSTURA * i, y, z)) for i in (0, 1))
    cota_ao_lado(f, a, b, (0.0, 190.0), f"{fx.CADA_COSTURA:.0f}")


def _parede_atras(t: Telha, y: float, baixo: float, topo: float, compr: float):
    """A telha da parede com as ondas em pé, atrás da beirada: y é a face de fora dela."""
    linha = [(x, z - t.e) for x, z in t.linha(0.0, compr)]
    return chapa([[(x, y - t.alta + z, v) for x, z in linha] for v in (topo, baixo)], (0.0, -2.0, 0.0))


def rufo_lateral(f: _Folha, t: Telha, x0: float, y0: float) -> list:
    """TP-40, «Rufo lateral superior»: 270 sobre a telha e 150 na parede, com pingadeira de 20 a 135° nas duas pontas."""
    deita, pende, pinga = fx.RUFO_LATERAL
    g, compr = pinga / math.sqrt(2), 1180.0
    pontos = [(-deita - g, -g), (-deita, 0.0), (0.0, 0.0), (0.0, -pende), (g, -pende - g)]
    meia = 500 * t.p.crista
    encosta = meia + 6.0                                     # da última onda alta à face de fora da parede

    def espaco(f, x, y):
        c = Cena()
        ini = -2.3 * t.passo - meia
        linha = t.linha(ini, meia)
        c.por(chapa([[(v, a - encosta, z) for a, z in linha] for v in (0.0, compr)], (0.0, 0.0, -max(2.0, t.e))), _parede_atras(t, -2.0, -430.0, t.h - 3.0, compr))
        c.por(chapa([[(v, a, t.h + 3.0 + z) for a, z in pontos] for v in (0.0, compr)], (0.0, 1.2, -1.6), "rufo"))
        altos = _parafusos_da_beira(c, -encosta - t.passo, t.h + 3.0)
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DA_BEIRA)
        _cota_dos_500(f, em, -encosta - t.passo, t.h + 3.0)
        em_coluna(f, caixa, [([fx.COSTURA.texto, f"01x A CADA {fx.CADA_COSTURA:.0f} mm"], em(altos[2]), 1.0), (["RUFO"], em((0.85 * compr, -2.0, t.h + 3.0)), 1.0),
                             (["TELHA DA PAREDE"], em((compr, -5.0, -330.0)), 1.0), ([mt.caixa_alta(t.d)], em((120.0, ini - encosta + 100.0, t.e)), -1.0)])

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        ini = -max(deita + 50.0, 1.55 * t.passo) - encosta
        linha = t.linha(ini + encosta, meia)
        t_linha = [(a - encosta, z) for a, z in linha]
        f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in t_linha])
        if t.e:
            f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in (t_linha[0], (ini, 0.0), (t_linha[-1][0], 0.0), t_linha[-1])])
            isolante(f, ini + 2, -encosta - 2, 2, t.e - 2)
        h, larga = t.perfil.h, 50.0
        for z in (-1.0, -5.0, -h + 4.0, -h):                 # a terça que vem de lado e a longarina
            f.reta(N_PERFIL, (ini, z), (-larga - 8.0, z))
        f.reta(N_PERFIL, (-larga - 8.0, -1.0), (-larga - 8.0, -h))
        mt.quebra(f, (ini, -h), (ini, t.h))
        fundo = -pende - 60.0
        for v in (-2.0 - 1000 * t.p.altura, -2.0):
            f.reta(N_CHAPA, (v, t.h - 4.0), (v, fundo))
        f.reta(N_CHAPA, (-2.0 - 1000 * t.p.altura, t.h - 4.0), (-2.0, t.h - 4.0))
        mt.quebra(f, (-2.0 - 1000 * t.p.altura, fundo), (-2.0, fundo))
        topo = t.h + 2.5
        _rufo_cortado(f, [(a, z + topo) for a, z in pontos], True, True)
        mt.parafuso(f, (-encosta - t.passo, topo + 1.0), (0.0, 1.0), fx.COSTURA.compr, fx.COSTURA.d)
        na_parede = topo - 0.75 * pende
        mt.parafuso(f, (1.0, na_parede), (1.0, 0.0), fx.COSTURA.compr, fx.COSTURA.d)
        em_coluna(f, (ini, fundo, g, topo), [([fx.COSTURA.texto, "01x A CADA 500 mm", "NA TELHA E NA PAREDE"], (8.0, na_parede), 1.0), (["RUFO"], (-0.2 * deita, topo + 1.0), 1.0),
                                             (["NA SEGUNDA ONDA ALTA"], (-encosta - t.passo - 6.0, topo + 6.0), -1.0)])

    def perfil(f, x, y):
        f.em(x, y, MIUDO)
        dobras(f, pontos, 1.0, {1: "135°", 3: "135°"}, (0, -1), troca=(3,), longe=(2,))
    montar(f, x0, y0, [[("PERSPECTIVA", espaco), ("PERFIL DO RUFO", perfil)], [("CORTE NA LATERAL", corte)]])
    return _itens_do_rufo(f"Rufo lateral {deita:.0f}x{pende:.0f} mm, desenv. {fx.desenvolvimento(pontos, 2):.0f} mm", "Lateral")


def _itens_do_rufo(nome: str, onde: str) -> list:
    return [(nome, onde, "01 peça a cada 3 m"), (fx.COSTURA.texto, f"{onde}, na telha e na parede", "01x a cada 500 mm")]


def _rufo_cortado(f: _Folha, pontos, no_comeco: bool, no_fim: bool) -> None:
    """O rufo no corte, com as bainhas."""
    grossa(f, N_CHAPA, pontos, 1.2)
    for vale, p, q, s in ((no_comeco, pontos[0], pontos[1], -1.0), (no_fim, pontos[-1], pontos[-2], 1.0)):
        if vale:
            d = np.subtract(q, p) / math.dist(p, q)
            n = s * np.array([-d[1], d[0]]) * 2.2
            f.reta(N_CHAPA, np.add(p, n), np.add(p, n + fx.BAINHA * d))
            f.reta(N_CHAPA, p, np.add(p, n))


def rufo_do_alto(f: _Folha, t: Telha, x0: float, y0: float) -> list:
    """TP-40, «Cumeeira tipo shed dentada»: dente de 50, 280 sobre a telha, 150 na parede e pingadeira de 20."""
    dente, deita, pende, pinga = fx.RUFO_DO_ALTO
    g, r = pinga / math.sqrt(2), math.radians(max(t.graus, 8.0))
    c_, s_, compr = math.cos(r), math.sin(r), 1180.0
    a = (-deita * c_, -deita * s_)
    pontos = [(a[0], a[1] - dente), a, (0.0, 0.0), (0.0, -pende), (g, -pende - g)]
    R = np.array([[1.0, 0.0, 0.0], [0.0, c_, -s_], [0.0, s_, c_]])                       # a água sobe para a beirada

    def espaco(f, x, y):
        c = Cena()
        linha = t.linha(0.0, compr)
        alto = np.array([0.0, 0.0, t.h + 3.0])
        agua = chapa([[(v, w, z) for v, z in linha] for w in (-760.0, -6.0)], (0.0, 0.0, -max(2.0, t.e)))
        c.por(mover(agua, R), _parede_atras(t, -3.0, -430.0, t.h * 0.6 - 10.0, compr))
        topo = R @ alto
        c.por(chapa([[(v, 0.0, topo[2])] + [(v, b, d + topo[2]) for b, d in pontos[3:]] for v in (0.0, compr)], (0.0, 1.6, 0.0), "rufo"))
        c.por(mover(chapa([[(0.0, 0.0, 0.0), (compr, 0.0, 0.0)], [(0.0, -deita, 0.0), (compr, -deita, 0.0)]], tipo="rufo"), R, (0.0, 0.0, topo[2])))
        c.por(*(mover(w, R, (0.0, 0.0, topo[2])) for w in dentes(t, 0.0, compr, lambda x, z: (x, -deita, z - t.h), (0.0, 1.5, 0.0))))
        q = [R @ (60.0 + fx.CADA_COSTURA * i, 45.0 - deita, 0.0) + (0.0, 0.0, topo[2] + 1.0) for i in range(3)]
        altos = [c.parafuso(p, 50.0, fx.COSTURA.compr, grosso=fx.COSTURA.d) for p in q]
        em, caixa = c.desenhar(f, NA_PERSPECTIVA, x, y, DA_BEIRA)
        cota_ao_lado(f, em(q[0]), em(q[1]), (0.0, 190.0), f"{fx.CADA_COSTURA:.0f}")
        em_coluna(f, caixa, [([fx.COSTURA.texto, f"01x A CADA {fx.CADA_COSTURA:.0f} mm"], em(altos[2]), 1.0), (["RUFO DENTADO"], em((0.85 * compr, -2.0, topo[2])), 1.0),
                             (["TELHA DA PAREDE"], em((compr, -5.0, -330.0)), 1.0), ([mt.caixa_alta(t.d)], em(R @ (t.passo, -640.0, t.h)), -1.0)])

    def corte(f, x, y):
        f.em(x, y, MIUDO)
        ini = -deita - 70.0

        def q(a, b):
            return tuple((R @ (0.0, a, b))[1:])
        for v in sorted({0.0, t.e, t.h} if t.e else {0.0, t.h}):
            f.reta(N_CHAPA, q(ini, v), q(-6.0 - 0.3 * v, v))
        f.reta(N_CHAPA, q(-6.0, 0.0), q(-6.0 - 0.3 * t.h, t.h))
        mt.quebra(f, q(ini, 0.0), q(ini, t.h))
        larga = 1000 * t.p.altura
        fundo, topo = -pende - 50.0, q(0.0, t.h + 3.0)[1]
        y_da_parede = (-2.0 - larga, -2.0)
        for v in y_da_parede:
            f.reta(N_CHAPA, (v, q(v, 0.0)[1] - 2.0), (v, fundo))
        mt.quebra(f, (y_da_parede[0], fundo), (y_da_parede[1], fundo))
        f.anel(N_PERFIL, [q(-deita + 90.0 + a, b - 1.0) for a, b in contorno(t.perfil)])
        _rufo_cortado(f, [(a, b + topo) for a, b in pontos], False, True)
        no_topo = -deita + 30.0
        mt.parafuso(f, np.add(q(no_topo, 1.0), (0.0, topo)), q(0.0, 1.0), fx.COSTURA.compr, fx.COSTURA.d)
        na_parede = topo - 0.8 * pende
        mt.parafuso(f, (1.0, na_parede), (1.0, 0.0), fx.COSTURA.compr, fx.COSTURA.d)
        em_coluna(f, (q(ini, 0)[0], fundo, g, topo), [([fx.COSTURA.texto, "01x A CADA 500 mm", "NA TELHA E NA PAREDE"], (8.0, na_parede), 1.0), (["RUFO DENTADO"], (-0.15 * deita, topo - 0.15 * deita * s_ + 1.0), 1.0),
                                                      (["NA ONDA ALTA"], tuple(np.add(q(no_topo - 6.0, 7.0), (0.0, topo))), -1.0)])

    def perfil(f, x, y):
        f.em(x, y, MIUDO)
        dobras(f, pontos, 1.0, {2: f"{90 - math.degrees(r):.0f}°", 3: "135°"}, (-1,), troca=(3,), longe=(2,))
    montar(f, x0, y0, [[("PERSPECTIVA", espaco), ("PERFIL DO RUFO", perfil)], [("CORTE NO ALTO", corte)]])
    return _itens_do_rufo(f"Rufo do alto dentado {deita:.0f}x{pende:.0f} mm, desenv. {fx.desenvolvimento(pontos, 1):.0f} mm", "Fechamento no alto")


def perfil_do_transpasse(f: _Folha, x: float, y: float) -> None:
    """Os dois rufos de lado: 200 = 100 + 100, com o parafuso no meio."""
    s = fx.DO_RUFO
    f.em(x, y, MIUDO)
    m, a = s / 2, 110.0
    f.anel(N_CHAPA, [(-m - a, 3.0), (m, 3.0), (m, 6.0), (-m - a, 6.0)])
    f.anel(N_CHAPA, [(-m, -1.5), (m + a, -1.5), (m + a, 1.5), (-m, 1.5)])
    mt.parafuso(f, (0.0, 6.5), (0.0, 1.0), fx.COSTURA.compr + 4.0, fx.COSTURA.d)
    fita_cortada(f, [(30.0, 1.5), (65.0, 1.5), (65.0, 3.0), (30.0, 3.0)])
    massa(f, (m + 3.0, 3.5), 3.5)
    f.medida((-m, 7.0), (0.0, 7.0), (0.0, 1.0), COTA_1 + 2.0, "100")
    f.medida((0.0, 7.0), (m, 7.0), (0.0, 1.0), COTA_1 + 2.0, "100")
    f.medida((-m, 7.0), (m, 7.0), (0.0, 1.0), COTA_2 + 3.0, f"{s:.0f}")
    em_coluna(f, (-m - a, -40.0, m + a, 6.0), [([fx.COSTURA.texto, f"01x A CADA {fx.CADA_NO_TRANSPASSE:.0f} mm"], (-3.0, -12.0), -1.0), ([fx.FITA_DA_COSTURA], (47.0, 1.5), 1.0),
                                              ([fx.MASSA, "NA PONTA DO DE CIMA"], (m + 5.0, 5.0), 1.0)])


def um_no_outro(f: _Folha, t: Telha, x0: float, y0: float) -> list:
    """TP-40, «Transpasse típico de rufos»: 200 de um sobre o outro, com o parafuso no meio, a fita adiante dele e a massa na ponta do de cima."""
    s = fx.DO_RUFO

    def deitado(f, x, y):
        c = Cena(cavaleira(150.0, 0.85))
        m, a, larga = s / 2, 230.0, 200.0
        c.por(chapa([[(-m - a, v, 4.0), (m, v, 4.0)] for v in (0.0, larga)], tipo="rufo"), chapa([[(-m, v, 0.0), (m + a, v, 0.0)] for v in (0.0, larga)], tipo="rufo"))
        altos = [c.parafuso((0.0, v, 4.0), 30.0, fx.COSTURA.compr, grosso=fx.COSTURA.d) for v in (50.0, 150.0)]
        em, caixa = c.desenhar(f, NO_CORTE, x, y, (-90.0, 0.0))
        f.reta(N_CHAPA, em((-m, 0.0, 4.5)), em((-m, larga, 4.5)), False)
        for v in (40.0, 48.0, 56.0):
            f.reta(N_OCULTA, em((v, 0.0, 4.5)), em((v, larga, 4.5)), False)
        for v in (1.5, 4.0):
            f.reta(N_OCULTA, em((m + v, 0.0, 2.0)), em((m + v, larga, 2.0)))
        cota_ao_lado(f, em((0.0, 50.0, 4.0)), em((0.0, 150.0, 4.0)), (-125.0, 0.0), f"{fx.CADA_NO_TRANSPASSE:.0f}")
        em_coluna(f, caixa, [([fx.COSTURA.texto], em(altos[0]), 1.0), ([fx.MASSA], em((m + 3.0, 100.0, 2.0)), 1.0), ([fx.FITA_DA_COSTURA], em((48.0, 8.0, 4.0)), -1.0)])

    def quina(f, x, y):
        c = Cena()
        a, b, m, u = 200.0, 270.0, s / 2, 260.0
        for sobe, y1, y2 in ((4.0, -m, u), (0.0, -u, m)):
            c.por(chapa([[(-a, v, sobe), (sobe, v, sobe), (sobe, v, -b)] for v in (y1, y2)], (-1.2, 0.0, -1.2), "rufo"))
        em_cima = [c.parafuso((-a + 50.0 + 100.0 * i, 0.0, 4.5), 22.0, fx.COSTURA.compr, grosso=fx.COSTURA.d) for i in range(2)]
        de_lado = [c.parafuso((4.5, 0.0, -45.0 - 100.0 * i), 22.0, fx.COSTURA.compr, (1.0, 0.0, 0.0), grosso=fx.COSTURA.d) for i in range(3)]
        em, caixa = c.desenhar(f, NO_CORTE, x, y, (-35.0, 32.0))
        for v, nivel in ((m, N_CHAPA), (-m + 30.0, N_OCULTA), (-m + 38.0, N_OCULTA)):
            p = [em((-a, v, 4.5)), em((4.5, v, 4.5)), em((4.5, v, -b))]
            f.reta(nivel, p[0], p[1], False)
            f.reta(nivel, p[1], p[2], False)
        cota_ao_lado(f, em((-a, -m, 4.0)), em((-a, m, 4.0)), np.multiply(0.8, np.subtract(em((-100.0, 0, 0)), em((0, 0, 0)))), f"{s:.0f}")
        cota_ao_lado(f, em((4.5, 0.0, -45.0)), em((4.5, 0.0, -145.0)), np.multiply(2.1, np.subtract(em((0.0, 100.0, 0)), em((0, 0, 0)))), f"{fx.CADA_NO_TRANSPASSE:.0f}")
        em_coluna(f, caixa, [([fx.COSTURA.texto, f"01x A CADA {fx.CADA_NO_TRANSPASSE:.0f} mm"], em(de_lado[2]), 1.0), ([fx.COSTURA.texto], em(em_cima[1]), 1.0),
                             ([fx.FITA_DA_COSTURA], em((4.5, -m + 30.0, -0.55 * b)), -1.0)])
    montar(f, x0, y0, [[("PERFIL DO RUFO", perfil_do_transpasse)], [("COSTURA DO RUFO PLANO", deitado)], [("COSTURA NA QUINA", quina)]])
    return itens_do_transpasse()


def itens_do_transpasse() -> list:
    onde = "Transpasse dos rufos"
    return [(fx.COSTURA.texto, onde, "01x a cada 100 mm"), (fx.FITA_DA_COSTURA, onde, "01 linha por emenda"), (fx.MASSA, onde, "01 cordão por emenda")]
