"""Armadura negativa do balanço da laje de steel deck (AS.9k, D-3684): NBR 6118:2023 na seção de concreto, sem contar a fôrma nem a tela. Sem Qt.

Por metro de laje, com o balanço ao longo das nervuras: a face comprimida é a de baixo, e só a largura de baixo delas entra. kN, m e MPa; bitolas em mm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.aco import armadura_laje_mista as al
from estructo.aco import carga_concentrada_deck as cc
from estructo.aco import laje_mista as lm
from estructo.lajes.nervurada import TELAS_Q, area_tela

FYK, GAMA_S, ES = 500.0, 1.15, 210_000.0
RHO_MIN = {20: 0.0015, 25: 0.0015, 30: 0.0015, 35: 0.00164, 40: 0.00179, 45: 0.00194, 50: 0.00208, 55: 0.00211, 60: 0.00219, 65: 0.00226, 70: 0.00233,
           75: 0.00239, 80: 0.00245, 85: 0.00250, 90: 0.00256}           # Tabela 17.3
FINA = 0.30                                               # m: até esta altura a barra de cima está em boa aderência (9.3.1)


@dataclass(frozen=True)
class Balanco:
    phi: float
    passo: float
    dentro: float                             # m além do eixo do apoio, no vão
    comprimento: float                        # m do balanço
    necessaria: float                         # cm²/m
    md: float                                 # kN·m/m
    mrd: float
    vd: float                                 # kN/m
    vrd: float
    flecha: float                             # m, da sobrecarga
    limite: float
    avisos: tuple[str, ...] = ()

    @property
    def falhas(self) -> tuple[str, ...]:
        """O que não atende, com o aproveitamento."""
        usos = (("momento", self.md / self.mrd), ("cortante", self.vd / self.vrd), ("flecha", self.flecha / self.limite))
        return (*self.avisos, *(f"{nome} com {100 * u:.0f} %" for nome, u in usos if u > 1 + 1e-9))

    @property
    def ok(self) -> bool:
        return not self.falhas


def gama_n(ht: float) -> float:
    """Majoração das lajes em balanço com menos de 19 cm (NBR 6118:2023, 13.2.4.1)."""
    return max(1.0, 1.95 - 0.05 * ht * 100)


def aco(phi: float, passo: float) -> float:
    """cm²/m."""
    return math.pi / 4 * (phi / 10) ** 2 / passo


def ancoragem(phi: float, fck: float, ht: float) -> float:
    """m, reta e em CA-50 nervurado (NBR 6118:2023, 9.4.2.4)."""
    fctd = 0.7 * al._fctm(fck) / lm.GAMA_C
    fbd = 2.25 * (1.0 if ht <= FINA else 0.7) * fctd
    return max(phi / 4 * FYK / GAMA_S / fbd, 25 * phi) / 1000


def _altura_util(ht: float, cobrimento: float, tela: str, phi: float) -> float:
    """As barras vão por baixo dos dois fios da tela."""
    return ht - cobrimento - (2 * TELAS_Q[tela][0] + phi / 2) / 1000


def _tensao(fck: float) -> float:
    """kN/m² no diagrama retangular (17.2.2), com αc menor acima de C50."""
    return 0.85 * min(1.0, 1 - (fck - 50) / 200) * lm.fragilidade(fck) * fck * 1000 / lm.GAMA_C


def resistente(as_: float, d: float, bw: float, fck: float) -> tuple[float, float]:
    """(MRd em kN·m/m, x/d) com o diagrama retangular (17.2.2); `as_` em cm²/m e `bw` em m por metro de laje."""
    forca = as_ * 1e-4 * FYK / GAMA_S * 1000
    bloco = forca / (_tensao(fck) * bw)
    lamb = 0.8 if fck <= 50 else 0.8 - (fck - 50) / 400
    return forca * (d - bloco / 2), bloco / lamb / d


def _flecha(q: float, b: float, vao: float, as_: float, d: float, bw: float, fck: float, ponta: float = 0.0) -> float:
    """m na ponta, com `q` e `ponta` (kN/m) nela: a curva do balanço mais o giro do apoio, com a seção fissurada e o módulo do concreto pela metade, como na laje mista."""
    eci = 5600 * math.sqrt(fck) if fck <= 50 else 21_500 * (fck / 10 + 1.25) ** (1 / 3)
    n = 2 * ES / (min(1.0, 0.8 + 0.2 * fck / 80) * eci)
    a, w = as_ * 1e-4, bw / n
    x = (math.sqrt(a * a + 2 * w * a * d) - a) / w
    ei = ES * 1000 * (w * x ** 3 / 3 + a * (d - x) ** 2)
    return q * b ** 4 / (8 * ei) + ponta * b ** 3 / (3 * ei) + (q * b * b / 2 + ponta * b) * vao / (3 * ei) * b


def dimensionar(produto, ht: float, fck: float, cobrimento: float, wk: float, tela: str, balanco: float, vao: float, q, carga=None) -> Balanco:
    """`q`: `cargas_steel_deck.PorArea`; `vao`: o vão vizinho; `carga`: a `carga_concentrada_deck.Carga` encostada na ponta (D-4123). Sem arranjo que atenda, devolve o de mais aço, que mostra o que falta."""
    baixo, _av = lm.nervura(produto, ht)
    bw, hef = baixo / produto.passo, ht - produto.concreto
    qd = gama_n(ht) * (lm.USO_ACO * q.chapa + lm.USO_CONCRETO * q.concreto + lm.USO_REVESTIMENTO * q.revestimento + lm.USO_VARIAVEL * q.sobrecarga)
    # kN/m na largura em que o concreto a espalha e, para a flecha, abrindo mais um braço até o apoio
    ponta, braco, na_flecha = 0.0, 0.0, 0.0
    if carga is not None:
        fora = min(carga.ao_longo, balanco)                                 # o contato que cabe no balanço; o resto cai no vão
        bm, braco, forca = cc.espalhada(carga, ht - produto.altura), balanco - fora / 2, carga.forca * fora / carga.ao_longo
        ponta, na_flecha = forca / bm, forca / (bm + braco)
        qd = qd if carga.com_a_sobrecarga else qd - gama_n(ht) * lm.USO_VARIAVEL * q.sobrecarga
    pd = gama_n(ht) * lm.USO_VARIAVEL * ponta
    md = qd * balanco ** 2 / 2 + pd * braco
    if md < (cheio := gama_n(ht) * (lm.USO_ACO * q.chapa + lm.USO_CONCRETO * q.concreto + lm.USO_REVESTIMENTO * q.revestimento
                                    + lm.USO_VARIAVEL * q.sobrecarga)) * balanco ** 2 / 2:          # a carga sozinha pede menos que a sobrecarga
        qd, pd, md, na_flecha = cheio, 0.0, cheio * balanco ** 2 / 2, 0.0
    minima = RHO_MIN[min((k for k in RHO_MIN if k >= fck - 1e-9), default=90)] * hef * 1e4             # 19.3.3.2, na altura média
    zero = 2 * md / ((q.chapa + q.concreto) * vao)                          # onde o negativo acaba, com o vão só com o peso próprio
    solto = 2 * (md - pd * braco) / ((q.chapa + q.concreto) * vao) >= vao   # com a concentrada, as barras vão até o outro apoio se preciso
    todos = []
    for phi in al.BITOLAS:
        d = _altura_util(ht, cobrimento, tela, phi)
        fissura = al.sobre_apoio(hef, fck, wk, phi) - area_tela(tela)
        lb = ancoragem(phi, fck, ht)
        dentro = max(1.5 * d + lb, zero + 1.5 * d + phi / 100, al.ALCANCE * vao)                     # 18.3.2.3.1, com al = 1,5 d
        for s in al.PASSOS:
            if d <= 0:
                continue
            as_ = aco(phi, s)
            mrd, ductil = resistente(as_, d, bw, fck)
            avisos = []
            if ductil > (0.45 if fck <= 50 else 0.35):                       # 14.6.4.3
                avisos.append("a seção no apoio do balanço fica sem ductilidade (NBR 6118, 14.6.4.3)")
            if lb > balanco - cobrimento + 1e-9:
                avisos.append(f"a barra de {phi:g} mm não ancora no balanço".replace(".", ","))
            if solto:
                avisos.append("o vão vizinho não segura o balanço só com o peso próprio")
            if ht < 0.10 - 1e-9:
                avisos.append("a laje em balanço tem menos de 10 cm (NBR 6118, 13.2.4.1)")
            todos.append(Balanco(phi, s, min(vao, math.ceil(dentro / 0.05 - 1e-6) * 0.05), balanco, max(minima, fissura), md, mrd, qd * balanco + pd,
                                 lm.cortante_vertical(produto, ht, fck), _flecha(q.sobrecarga, balanco, vao, as_, d, bw, fck, na_flecha), 2 * balanco / 350, tuple(avisos)))
    if not todos:
        raise ValueError("a laje é fina demais para armar o balanço")
    servem = [x for x in todos if x.ok and aco(x.phi, x.passo) >= x.necessaria - 1e-9]
    if servem:
        x = min(servem, key=lambda x: (aco(x.phi, x.passo), x.phi))
        # a necessária também conta o momento, para a memória
        d = _altura_util(ht, cobrimento, tela, x.phi)
        k = _tensao(fck) * bw
        return replace(x, necessaria=max(x.necessaria, k * (d - math.sqrt(d * d - 2 * md / k)) / (FYK / GAMA_S * 1000) * 1e4))
    return min(todos, key=lambda x: (len(x.avisos), max(x.md / x.mrd, x.flecha / x.limite)))
