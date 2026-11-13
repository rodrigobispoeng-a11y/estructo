"""U.12e: calculadora de pilar isolado (aba Calculadora, botão `calculadora.pilar`; P.12).

Um lance retangular b × h com uma combinação de ELU (N e momentos no topo e na base, cortantes), sem modelo nem
pórtico. Junta os motores do pilar já validados: seções do lance com a 2ª ordem local (U.9c), arranjo de menor peso
(U.10b1, detalhamento do U.10a), estribos e cortante pelo modelo I (U.10c1) e as opções da Central de critérios
(U.10e). Sem cálculo próprio e sem Qt. Unidades: kN, kN·m, m; bitolas em mm; fck em MPa.

Convenção dos esforços: a do contrato (`contrato.EsforcoPilar`), com a seção sem rotação: My > 0 comprime o lado +x e
Mx > 0 comprime o lado −y; Vx e Vy nos eixos x e y; N > 0 compressão. b é a dimensão em x e h a dimensão em y.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.pilares.obliqua import METODO_CURVATURA
from estructo.pilares.opcoes import OpcoesPilar


@dataclass(frozen=True)
class DadosPilar:
    b: float = 0.20                 # m, em x
    h: float = 0.50                 # m, em y
    comprimento: float = 3.0        # m
    le_x: float = 3.0               # m, para o Mx do núcleo (flexão no plano y-z)
    le_y: float = 3.0               # m, para o My do núcleo
    fck: float = 30.0               # MPa
    cobrimento: float = 0.03        # m
    estribo_mm: float = 5.0
    metodo: str = METODO_CURVATURA
    n: float = 600.0                # kN
    mx_topo: float = 0.0            # kN·m
    my_topo: float = 0.0
    mx_base: float = 0.0
    my_base: float = 0.0
    vx: float = 0.0                 # kN
    vy: float = 0.0
    opcoes: OpcoesPilar = field(default_factory=OpcoesPilar)


@dataclass(frozen=True)
class ResultadoPilar:
    escolha: object                 # arranjos.Escolha
    estribo: object                 # transversal.EstriboMinimo
    cortante_x: object              # transversal.Cortante (Vx, bw = h)
    cortante_y: object              # transversal.Cortante (Vy, bw = b)
    solicitacoes: tuple             # [(nome, N, Mx1, My1, Mx, My)] para o visualizador, sistema do núcleo
    taxa: float = 0.0               # As/Ac

    @property
    def ok(self) -> bool:
        return self.escolha.resultado.ok and self.cortante_x.ok_biela and self.cortante_y.ok_biela


def momentos_globais(secao_lance) -> tuple[float, float]:
    """(Mx, My) de uma seção do lance na convenção da ENTRADA (global, rotação 0): Mx = −Mx do núcleo e My = My do
    núcleo (`contrato.EsforcoPilar.no_nucleo`)."""
    return -secao_lance.mx, secao_lance.my


def lance_e_esforcos(d: DadosPilar):
    from estructo.concreto.secao import Concreto, SecaoConcreto
    from estructo.pilares.contrato import EsforcoPilar, LancePilar

    secao = SecaoConcreto.retangular(Concreto(d.fck), d.b, d.h)
    lance = LancePilar("L1", d.comprimento, 0.0, d.le_x, d.le_y, secao)
    esf = [EsforcoPilar("P1", "L1", "topo", d.comprimento, "C1", N=d.n, Vx=d.vx, Vy=d.vy, Mx=d.mx_topo,
                        My=d.my_topo),
           EsforcoPilar("P1", "L1", "base", 0.0, "C1", N=d.n, Vx=d.vx, Vy=d.vy, Mx=d.mx_base, My=d.my_base)]
    return lance, esf


def calcular(d: DadosPilar) -> ResultadoPilar:
    """Arranjo de menor peso, estribos e cortante do pilar isolado. `arranjos.SemArranjo` se nada passa."""
    from estructo.pilares.arranjos import menor_arranjo
    from estructo.pilares.transversal import (
        altura_util,
        cortante_modelo_i,
        estribo_18_4_3,
    )

    lance, esf = lance_e_esforcos(d)
    o = d.opcoes
    escolha = menor_arranjo(lance, esf, 0.0, metodo=d.metodo, cobrimento=d.cobrimento, estribo_mm=d.estribo_mm,
                            **o.kw_arranjo())
    phi_l = escolha.arranjo.bitola_mm
    estribo = estribo_18_4_3(phi_l, min(d.b, d.h), phi_t_mm=d.estribo_mm)
    # cortante em x: plano x-z, altura b, largura h, momento My; em y: plano y-z, altura h, largura b, momento Mx.
    # MSd,máx (17.4.2.2) = o maior das seções verificadas do lance, com a 2ª ordem local e o M1d,mín (11.3.3.4.3).
    verificadas = escolha.resultado.verificadas
    m_y = max(abs(v.secao.my) for v in verificadas)
    m_x = max(abs(v.secao.mx) for v in verificadas)
    kw = dict(fck=d.fck, **o.kw_cortante())
    cx = cortante_modelo_i(vsd=d.vx, n_sd=d.n, m_sd=m_y, bw=d.h, h=d.b,
                           d=altura_util(d.b, d.cobrimento, d.estribo_mm, phi_l), **kw)
    cy = cortante_modelo_i(vsd=d.vy, n_sd=d.n, m_sd=m_x, bw=d.b, h=d.h,
                           d=altura_util(d.h, d.cobrimento, d.estribo_mm, phi_l), **kw)
    # Mx1/My1 = Md,tot: o visualizador não mostra a parcela de 1ª ordem das seções do lance (simplificação; nos
    # extremos as duas coincidem)
    sol = tuple((f"{v.secao.estacao} ({v.secao.combinacao})", v.secao.n, v.secao.mx, v.secao.my, v.secao.mx,
                 v.secao.my) for v in verificadas)
    return ResultadoPilar(escolha, estribo, cx, cy, sol, escolha.arranjo.area / (d.b * d.h))
