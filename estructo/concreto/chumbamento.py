"""FR.8: chumbamento químico de barras da viga em concreto existente (procedimento França 9406, D-1243). Sem Qt.

A viga nasce na face de um elemento de concreto já executado (parede, pilar, viga): furos nele, barras coladas com
resina e a viga concretada depois. A reação da viga (Vk) passa ao elemento pelas barras chumbadas. O método é o da ancoragem por
aderência da NBR 6118:2023 (o mais desfavorável e o único com base normativa; o cone de arrancamento dos catálogos
perde eficiência com barras próximas). Critério reescrito com as nossas palavras (material França com direitos
reservados, D-1061); as fórmulas abaixo são a norma aplicada ao furo.

Unidades: kN e m na entrada e na saída (ADR-0001); φ, φ do furo e embutimento em mm, tensões em MPa, como a 9.4.

  fbd = η1·η2·η3·fctd do concreto EXISTENTE (9.3.2.1, `concreto.ancoragem`)
  F_barra,d = fbd·hef·π·φ_furo  (aderência na superfície do furo, onde a resina encontra o concreto)
  σs,d = mín(F_barra,d / (π·φ²/4); fyd)   (a barra não passa de fyd: acima disso escoa antes de a resina soltar)
  As,nec = k·γf·Vk / σs,d   (k = 0,75 do procedimento, hipótese da D-1243; γf = 1,4, 11.7.1)
  n = máx(n_mín; ⌈As,nec / A_barra⌉), em duas colunas (uma barra de cada lado da viga) e ⌈n/2⌉ linhas; com n ímpar
  a última barra fica no meio (o procedimento prefere número par: a calculadora avisa)
  afastamento entre barras ≥ 10φ (eixo a eixo, procedimento; o cone de cada barra não se sobrepõe ao vizinho)
  bw,mín = 2·(c + φt) + φ + (colunas − 1)·s; h,mín = 2·(c + φt) + φ + (linhas − 1)·s
  ℓb = (φ/4)·(fyd/fbd) ≥ 25φ (9.4.2.4); hef ≥ ℓb,mín = máx(0,3·ℓb; 10φ; 100 mm) (9.4.2.5)
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.concreto import ancoragem as anc

# hipóteses da D-1243 (editáveis na calculadora)
FATOR_PROCEDIMENTO = 0.75     # k de As,nec = k·γf·Vk/σs,d (procedimento França 9406)
GAMA_F = 1.4                  # 11.7.1, combinações normais
AFASTAMENTO_PHI = 10.0        # afastamento mínimo entre barras, em φ, eixo a eixo (procedimento França 9406; é a
                              # leitura que repete as larguras mínimas da tabela do procedimento, D-1243)
BARRAS_MINIMAS = 2            # uma de cada lado da viga (simetria; procedimento)
FOLGA_FURO_MM = 2.0           # φ do furo = φ + 2 mm quando não informado: o menor furo dos catálogos de resina para
                              # barra (eles pedem de φ + 2 a φ + 7 mm); menor furo = menos aderência = a favor da segurança
BITOLAS = (8.0, 10.0, 12.5, 16.0, 20.0, 25.0)


@dataclass(frozen=True)
class DadosChumbamento:
    nome: str = "V1"
    vk: float = 50.0              # kN, reação característica da viga no elemento existente
    bw: float = 0.20              # m
    h: float = 0.50               # m
    fck: float = 25.0             # MPa, concreto existente (onde se faz o furo)
    phi: float = 12.5             # mm
    hef: float = 0.15             # m, embutimento da barra no furo
    phi_furo: float = 0.0         # mm; 0 = φ + FOLGA_FURO_MM (2 mm)
    aco: str = "CA-50"
    boa_aderencia: bool = True
    gama_f: float = GAMA_F
    fator: float = FATOR_PROCEDIMENTO
    cobrimento: float = 0.025     # m, da viga
    phi_estribo: float = 5.0      # mm
    afastamento_phi: float = AFASTAMENTO_PHI
    barras_minimas: int = BARRAS_MINIMAS

    @property
    def furo(self) -> float:
        """φ do furo adotado (mm)."""
        return self.phi_furo if self.phi_furo > 0 else self.phi + FOLGA_FURO_MM


@dataclass(frozen=True)
class ResultadoChumbamento:
    dados: DadosChumbamento
    fbd: float                    # MPa
    fyd: float                    # MPa
    forca_barra: float            # kN, F_barra,d pela aderência no furo
    sigma_aderencia: float        # MPa, F_barra,d / A (antes do limite fyd)
    sigma_sd: float               # MPa, tensão de cálculo adotada na barra
    escoa: bool                   # a aderência passa de fyd: a barra escoa antes (σs,d = fyd)
    vd: float                     # kN, γf·Vk
    as_nec: float                 # cm²
    area_barra: float             # cm²
    n: int
    colunas: int
    linhas: int
    afastamento: float            # m, eixo a eixo
    as_ef: float                  # cm²
    bw_min: float                 # m
    h_min: float                  # m
    lb: float                     # m (9.4.2.4)
    lb_min: float                 # m (9.4.2.5)
    capacidade: float             # kN, Vk máximo com as n barras: n·A·σs,d/(k·γf)
    posicoes: tuple[tuple[float, float], ...]   # (x, y) das barras na seção da viga, m, origem no canto inferior
    avisos: tuple[str, ...] = field(default=())

    @property
    def barras_ok(self) -> bool:
        return self.as_ef >= self.as_nec - 1e-9

    @property
    def capacidade_ok(self) -> bool:
        return self.capacidade >= self.dados.vk - 1e-9

    @property
    def cabe_largura(self) -> bool:
        return self.dados.bw >= self.bw_min - 1e-9

    @property
    def cabe_altura(self) -> bool:
        return self.dados.h >= self.h_min - 1e-9

    @property
    def embutimento_ok(self) -> bool:
        return self.dados.hef >= self.lb_min - 1e-9

    @property
    def ok(self) -> bool:
        return self.cabe_largura and self.cabe_altura and self.embutimento_ok

    @property
    def descricao(self) -> str:
        n = f"{self.dados.phi:.1f}".rstrip("0").rstrip(".").replace(".", ",")
        return f"{self.n} ø{n}"


def _validar(d: DadosChumbamento) -> None:
    if d.vk <= 0:
        raise ValueError("informe a reação característica Vk da viga (maior que zero)")
    if d.bw <= 0 or d.h <= 0:
        raise ValueError("informe a largura bw e a altura h da viga")
    if d.phi <= 0 or d.hef <= 0:
        raise ValueError("informe a bitola e o embutimento hef")
    if d.furo <= d.phi:
        raise ValueError("o furo tem de ser maior que a barra")
    if d.aco not in anc.FYK:
        raise ValueError(f"aço desconhecido: {d.aco}")
    if d.aco == "CA-60" and d.phi > 10.0 + 1e-9:
        raise ValueError("CA-60 só até ø10 (NBR 7480); use CA-50")
    if d.barras_minimas < 1:
        raise ValueError("o mínimo de barras é 1 ou mais")
    if d.fator <= 0 or d.gama_f <= 0 or d.afastamento_phi <= 0:
        raise ValueError("fator, γf e afastamento têm de ser maiores que zero")


def calcular(d: DadosChumbamento) -> ResultadoChumbamento:
    _validar(d)
    fbd = anc.fbd(d.fck, d.phi, d.aco, d.boa_aderencia)                       # MPa (9.3.2.1)
    fyd = anc.FYK[d.aco] / anc.GAMA_S                                          # MPa
    hef_mm = 1000.0 * d.hef
    f_n = fbd * hef_mm * math.pi * d.furo                                       # N (aderência na superfície do furo)
    a_mm2 = math.pi * d.phi ** 2 / 4.0
    escoa = f_n / a_mm2 > fyd
    sigma = fyd if escoa else f_n / a_mm2                                      # MPa
    vd = d.gama_f * d.vk                                                        # kN
    as_mm2 = d.fator * vd * 1000.0 / sigma                                      # mm²
    n = max(d.barras_minimas, math.ceil(as_mm2 / a_mm2 - 1e-9))
    colunas = 1 if n == 1 else 2
    linhas = math.ceil(n / colunas)
    s_mm = d.afastamento_phi * d.phi
    borda_mm = 2.0 * (1000.0 * d.cobrimento + d.phi_estribo) + d.phi
    bw_min = (borda_mm + (colunas - 1) * s_mm) / 1000.0
    h_min = (borda_mm + (linhas - 1) * s_mm) / 1000.0
    lb = anc.lb(d.fck, d.phi, d.aco, d.boa_aderencia) / 1000.0                  # m (9.4.2.4)
    lb_min = max(0.3 * lb, 10.0 * d.phi / 1000.0, 0.100)                       # m (9.4.2.5)
    capacidade = n * a_mm2 * sigma / (d.fator * d.gama_f) / 1000.0              # kN
    # posições: colunas centradas na largura, linhas centradas na altura (o CG das barras no meio da seção)
    s = s_mm / 1000.0
    xs = [d.bw / 2.0] if colunas == 1 else [d.bw / 2.0 - s / 2.0, d.bw / 2.0 + s / 2.0]
    y0 = d.h / 2.0 - (linhas - 1) * s / 2.0
    posicoes = tuple((xs[i % colunas] if i < n - n % colunas else d.bw / 2.0, y0 + (i // colunas) * s)
                     for i in range(n))                                         # barra ímpar da última linha no meio
    avisos: list[str] = []
    if escoa:
        avisos.append("A aderência no furo passa de fyd: a barra escoa antes de a resina soltar (σs,d = fyd = "
                      + f"{fyd:.1f}".replace(".", ",") + " MPa).")
    if n > 1 and n % 2:
        avisos.append(f"Número ímpar de barras ({n}): o procedimento prefere número par ({n + 1}), simétrico na viga.")
    if linhas > 1:
        avisos.append(f"{n} barras em {linhas} linhas: o centro das barras chumbadas não coincide com o da armadura "
                      "da viga (deslocamento do CG); alternativa: placa metálica chumbada com cálculo por efeito pino.")
    if not (bw_min <= d.bw + 1e-9):
        avisos.append(f"As barras não cabem na largura: bw ≥ {math.ceil(100 * bw_min - 1e-9)} cm (afastamento de "
                      f"{d.afastamento_phi:g}φ entre barras). Aumente bw, troque a bitola ou use placa.")
    if not (h_min <= d.h + 1e-9):
        avisos.append(f"As linhas de barras não cabem na altura: h ≥ {math.ceil(100 * h_min - 1e-9)} cm.")
    if hef_mm < 1000.0 * lb_min - 1e-6:
        avisos.append(f"Embutimento menor que ℓb,mín = {1000 * lb_min:.0f} mm (9.4.2.5): aumente hef.")
    return ResultadoChumbamento(d, fbd, fyd, f_n / 1000.0, f_n / a_mm2, sigma, escoa, vd, as_mm2 / 100.0, a_mm2 / 100.0, n,
                                colunas, linhas, s, n * a_mm2 / 100.0, bw_min, h_min, lb, lb_min, capacidade,
                                posicoes, tuple(avisos))


NOTA_LIMPEZA = ("Limpeza do furo é crítica: escovar e soprar o pó antes da resina, como manda o fabricante. Sem a "
                "limpeza, a resina descola antes de o aço escoar, sem aviso. Furo com coroa diamantada e resina "
                "tixotrópica própria para substrato úmido; conferir a aderência da resina (τRk) no catálogo do "
                "fabricante.")
