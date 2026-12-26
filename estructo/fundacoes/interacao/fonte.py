"""SE.9b: a estaca como fonte de recalque, com uma ou mais sondagens ponderadas. Sem Qt.

Com várias sondagens, as grandezas do solo (atrito de cada trecho, resistência de ponta, E e ν de cada subcamada, coeficiente horizontal)
são a média ponderada das dos furos na mesma cota, e a estaca é calculada uma vez nesse perfil médio. O recalque que ela causa num ponto é o
da equação de Mindlin com o artifício de Steinbrenner nas subcamadas do perfil médio DELA, do ponto até o indeslocável (D-2796).
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from scipy.interpolate import CubicSpline

from estructo.fundacoes import molas as fm
from estructo.fundacoes.estacas import calculadora as ce
from estructo.fundacoes.estacas.fundacalc import calculo as calc
from estructo.fundacoes.estacas.fundacalc import recalque as rec
from estructo.fundacoes.interacao import padrao, tabelas
from estructo.fundacoes.interacao.perfis import Perfil, pesos
from estructo.geometria import nucleo

FATIA = 0.10                             # m, do atrito
ANEIS = 6                                # da ponta, de áreas iguais, com a carga no raio do centroide (D-2796)
DISTANCIAS = np.geomspace(0.15, 300.0, 241)   # m, da curva do recalque ao longe


def nspt(perfil: Perfil, prof: float) -> float:
    """A primeira leitura na profundidade `prof` ou abaixo dela; além da última, a última."""
    leituras = sorted(perfil.spt)
    return next((v for z, v in leituras if z >= prof - 1e-9), leituras[-1][1])


def leitura_por_metro(perfil: Perfil, topo: float) -> Perfil:
    """O furo com uma leitura por metro contado da cabeça `topo` (m, da boca), a do fim de cada metro ou a primeira abaixo dele, como na
    referência (D-2796). Com a cabeça num metro inteiro da sondagem, é o próprio furo."""
    ultima = max(z for z, _n in perfil.spt)
    inicio = topo % 1.0
    fins = [inicio + k for k in range(math.ceil(ultima - inicio - 1e-9) + 1)]
    return replace(perfil, spt=tuple((z, nspt(perfil, z)) for z in fins if z > 1e-9))


def dados_da_estaca(perfil: Perfil, tipo: str, diametro: float, topo: float, comprimento: float, fck: float | None):
    return ce.DadosEstacaIsolada(nome=perfil.nome, tipo=tipo, diametro=diametro, topo=topo, ponta=topo + comprimento, fck=fck,
                                 nivel_agua=perfil.nivel_agua, camadas=tabelas.para_a_capacidade(perfil.camadas), spt=list(perfil.spt))


def na_mesma_boca(perfil: Perfil, cota: float) -> Perfil:
    """O furo com as profundidades contadas da `cota` (m). A primeira camada sobe ou é cortada até ela."""
    d = cota - perfil.cota_boca
    if abs(d) < 1e-9:
        return perfil
    camadas = [replace(c, topo=max(c.topo + d, 0.0), base=c.base + d) for c in perfil.camadas if c.base + d > 1e-9]
    spt = tuple((z + d, n) for z, n in perfil.spt if z + d > 1e-9)
    if not camadas or not spt:
        raise ValueError(f"A {perfil.nome} termina acima do terreno da obra.")
    camadas[0] = replace(camadas[0], topo=0.0)
    return replace(perfil, camadas=tuple(camadas), spt=spt, cota_boca=cota, nivel_agua=None if perfil.nivel_agua is None else
                   max(perfil.nivel_agua + d, 0.0))


def mindlin(c, r, z, nu):
    """Recalque × E (1/m) por kN aplicado à profundidade `c`, à distância `r`, na profundidade `z`; vetorial."""
    d2, s2, rr, cz = (z - c) ** 2, (z + c) ** 2, r * r, c * z
    # os inversos multiplicados: a potência de vetor custa várias vezes mais
    i1, i2 = 1.0 / np.sqrt(rr + d2), 1.0 / np.sqrt(rr + s2)
    q2 = i2 * i2
    a = 3.0 - 4.0 * nu
    return (1.0 + nu) / (8.0 * math.pi * (1.0 - nu)) * (
        i1 * (a + d2 * i1 * i1) + i2 * (8.0 * (1.0 - nu) ** 2 - a + q2 * (a * s2 - 2.0 * cz + 6.0 * cz * s2 * q2)))


def somas_de_mindlin(subcamadas, q, c, r):
    """Para cada linha de `r` (m; uma coluna, ou uma por carga), o que as cargas `q` às profundidades `c` encolhem das `subcamadas` (início, fim, E, ν).
    SE.10e: no núcleo compilado, igual bit a bit à conta daqui, que é a referência."""
    m = nucleo.modulo()
    if hasattr(m, "mindlin_somas"):
        saida = m.mindlin_somas([tuple(v) for v in subcamadas.tolist()], list(zip(q.tolist(), c.tolist())), r.ravel().tolist(), r.shape[1])
        if saida is not None:
            return saida
    a, b, e, nu = (v[:, None] for v in subcamadas.T)
    return [float((q * (mindlin(c, x, a, nu) - mindlin(c, x, b, nu)) / e).sum()) for x in r]


class Fonte:
    """`perfis`: um `Perfil` ou [(Perfil, peso)], como os de `perfis.pesos`; as profundidades contam da boca do primeiro."""

    def __init__(self, perfis, tipo: str, diametro: float, topo: float, comprimento: float, *, fck: float | None = None,
                 par: padrao.ParametrosInteracao | None = None):
        perfis = [(perfis, 1.0)] if isinstance(perfis, Perfil) else list(perfis)
        if not perfis or abs(sum(w for _p, w in perfis) - 1.0) > 1e-6:
            raise ValueError("Os pesos das sondagens devem somar 1.")
        self.par = par = par or padrao.parametros(diametro)
        self.cota_boca = perfis[0][0].cota_boca
        self.perfis = perfis = [(na_mesma_boca(p, self.cota_boca), w) for p, w in perfis]
        self.topo = topo
        lidos = [leitura_por_metro(p, topo) if par.leitura_por_metro else p for p, _w in perfis]
        while True:                      # a rocha sã de qualquer furo encurta a estaca
            res = [ce.calcular(dados_da_estaca(p, tipo, diametro, topo, comprimento, fck), par) for p in lidos]
            ponta = min(r.estaca.ponta for r in res)
            if ponta > topo + comprimento - 1e-6:
                break
            comprimento = ponta - topo
        self.comprimento, self.ponta, self.res = comprimento, topo + comprimento, res[0]
        partes = [rec.transferencia(r) for r in res]
        self.atrito = [(a, b, d * w) for (at, _p, _t), (_f, w) in zip(partes, perfis) for a, b, d in at]
        self.lateral = sum(d for _a, _b, d in self.atrito)
        self.resistencia = self.lateral + sum(rp * w for (_a, rp, _t), (_f, w) in zip(partes, perfis))
        geo = self.res.geometria
        self.ea = calc.modulo_concreto(self.res.estrutural.fck_concreto, par) * 1000.0 * geo.ac
        self.ei = self.ea / geo.ac * fm._inercia(geo)
        fim = max(max(c.base for c in p.camadas) for p, _w in perfis)
        self.indeslocavel = max(self.ponta + max(par.indeslocavel_m, 0.0), fim if par.indeslocavel_fim_sondagem else 0.0)
        # cargas unitárias: (fração, profundidade, raio)
        fatias = []
        for a, b, d in self.atrito:
            k = max(1, math.ceil((b - a) / FATIA))
            fatias += [(d / self.lateral / k, a + (i + 0.5) * (b - a) / k) for i in range(k)] if self.lateral else []
        self._fuste = np.array(fatias).reshape(-1, 2)
        borda = geo.d_ponta / 2.0 * np.sqrt(np.linspace(0.0, 1.0, ANEIS + 1))
        area = np.diff(borda ** 2)
        self._ponta = (area / area.sum(), 2.0 / 3.0 * np.diff(borda ** 3) / area)
        self._memoria: dict = {}
        self._curvas: dict = {}

    def solo_na(self, meio: float, fim: float, tabela: str, grandeza) -> np.ndarray:
        """Média ponderada de `grandeza(solo, n)` nos furos: o solo na profundidade `meio` e o NSPT na `fim`, ou a linha da `tabela` fixada na camada."""
        return sum(w * np.asarray(grandeza(*tabelas.leitura(p.camadas, meio, nspt(p, fim), tabelas.ESTACA, tabela)), dtype=float) for p, w in self.perfis)

    def coeficiente_horizontal(self, a: float, b: float) -> float:
        """kN/m³ no nó à profundidade `b` (m) da cabeça, com o solo do trecho a–b."""
        return float(self.solo_na(self.topo + (a + b) / 2.0, self.topo + b, tabelas.HORIZONTAL,
                                  lambda solo, n: self.par.coeficiente_horizontal(solo, n, b)))

    def subcamadas(self, prof: float, fundo: float) -> np.ndarray:
        """[(início, fim, E em kPa, ν)] a cada metro de `prof` a `fundo`, com o solo e o NSPT do fim de cada metro, como a referência."""
        zs = np.append(np.arange(prof, fundo - 1e-6, 1.0), fundo)
        return np.array([(a, b, *self.solo_na(b - 1e-6, b, tabelas.MODULO, self.par.modulo_do_solo)) for a, b in zip(zs, zs[1:])])

    def recalques(self, distancias, cota: float | None = None, fundo: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
        """(pelo atrito, pela ponta) em m/kN, em pontos às `distancias` (m) do eixo; 0 é a própria estaca, no raio dela. `cota` absoluta dos
        pontos (a da ponta, por padrão), no máximo na boca; `fundo`: o indeslocável mínimo (m, da boca)."""
        prof = self.ponta if cota is None else max(self.cota_boca - cota, 0.0)
        fundo = max(fundo, self.indeslocavel)
        d = np.atleast_1d(np.round(np.asarray(distancias, dtype=float), 6))
        if fundo <= prof + 1e-6:
            return np.zeros(len(d)), np.zeros(len(d))
        chaves = [(x, round(prof, 6), round(fundo, 6)) for x in d]
        faltam = sorted({k[0] for k in chaves if k not in self._memoria})
        if faltam:
            sub = self.subcamadas(prof, fundo)
            peso, raio = self._ponta
            fuste = (somas_de_mindlin(sub, *self._fuste.T, np.array([[x or self.res.geometria.d / 2.0] for x in faltam])) if len(self._fuste)
                     else np.zeros(len(faltam)))
            ponta = somas_de_mindlin(sub, peso, np.full(ANEIS, self.ponta), np.array([raio if x == 0.0 else np.full(ANEIS, x) for x in faltam]))
            for x, f, p in zip(faltam, fuste, ponta):
                self._memoria[(x, round(prof, 6), round(fundo, 6))] = (float(f), float(p))
        return tuple(np.array([self._memoria[k] for k in chaves]).T)

    def recalques_ao_longe(self, distancias, cota: float, fundo: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
        """Os `recalques` fora do eixo, interpolados numa curva em log da distância: um edifício tem milhares de distâncias entre
        blocos. Difere da conta direta menos de 0,001 % do que a estaca causa a 1 m; além de 300 m vale o de 300 m. As distâncias já
        calculadas em `recalques` dispensam a curva."""
        prof, base = round(max(self.cota_boca - cota, 0.0), 6), round(max(fundo, self.indeslocavel), 6)
        if all((x, prof, base) in self._memoria for x in np.round(distancias, 6)):
            return self.recalques(distancias, cota, fundo)
        chave = (round(cota, 6), round(fundo, 6))
        if chave not in self._curvas:
            self._curvas[chave] = CubicSpline(np.log(DISTANCIAS), np.array(self.recalques(DISTANCIAS, cota, fundo)), axis=1)
        return tuple(self._curvas[chave](np.log(np.clip(distancias, DISTANCIAS[0], DISTANCIAS[-1]))))

    def no_terreno(self, centro, diametro: float, cargas, pontos, cota: float) -> np.ndarray:
        """Recalque (m), [caso, ponto], que a estaca em `centro` com as `cargas` (kN) causa na `cota`. A menos de meio diâmetro do eixo vale o da
        borda do fuste; a estaca tracionada não levanta as vizinhas."""
        q = np.maximum(np.asarray(cargas, dtype=float), 0.0)
        na_ponta = q * self.pela_ponta(q)
        d = np.maximum(np.hypot(pontos[:, 0] - centro[0], pontos[:, 1] - centro[1]), diametro / 2.0)
        pelo_atrito, pela_ponta = self.recalques_ao_longe(d, cota)
        return np.outer(q - na_ponta, pelo_atrito) + np.outer(na_ponta, pela_ponta)

    def encurtamento(self) -> tuple[float, float]:
        """m/kN do fuste, da cabeça à ponta: com a carga toda no atrito e com ela toda na ponta."""
        ponta = self.comprimento / self.ea
        if not self.lateral:
            return ponta, ponta
        # cada fatia de atrito encurta o fuste acima dela
        return float(self._fuste[:, 0] @ (self._fuste[:, 1] - self.topo)) / self.ea, ponta

    def acumulado(self, z: float) -> float:
        """A fração do atrito acima da profundidade `z` (m, da cabeça)."""
        return rec._acumulado(self.atrito, self.topo + z) / self.lateral if self.lateral else 0.0

    def pela_ponta(self, cargas) -> np.ndarray:
        """A fração da carga que chega à ponta: o que passa da resistência lateral."""
        cargas = np.asarray(cargas, dtype=float)
        return np.maximum(cargas - self.lateral, 0.0) / np.maximum(cargas, 1e-9)


def fonte_no_ponto(furos, ponto, criterio: str, cabeca: float, tipo: str, diametro: float, comprimento: float, *,
                   par: padrao.ParametrosInteracao | None = None, sondagem: str = "") -> tuple[Fonte, tuple[str, ...]]:
    """(a estaca com a cabeça na cota `cabeca` (m) no perfil médio dos `furos` que valem no `ponto`, avisos). O furo mais próximo tem de servir;
    outro que não chega à ponta sai da média, com aviso. `sondagem`: o id do furo, no critério «escolhida»."""
    par, todos, avisos = par or padrao.parametros(diametro), list(furos), []
    while True:
        usados = pesos(todos, ponto, criterio, sondagem)
        boca = usados[0][0].cota_boca
        topo, ruins = max(boca - cabeca, 0.0), []
        for p, _w in usados[1:]:
            try:
                Fonte(na_mesma_boca(p, boca), tipo, diametro, topo, comprimento, par=par)
            except ValueError as erro:
                ruins.append(p)
                avisos.append(f"{p.nome} fora da média ({erro})")
        if not ruins:
            break
        todos = [p for p in todos if not any(p is r for r in ruins)]
    f = Fonte(usados, tipo, diametro, topo, comprimento, par=par)
    if f.resistencia <= 0.0:
        raise ValueError("NSPT zero em toda a estaca")
    if f.comprimento < comprimento - 1e-6:
        avisos.append(f"as estacas param na rocha sã, com {fm._n(f.comprimento, 2)} m")
    return f, tuple(avisos)
