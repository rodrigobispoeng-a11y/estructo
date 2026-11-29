"""Painel «Armadura longitudinal» do editor de blocos, como o do TQS V26 (EAGUBLOCARM). Sem Qt.

Pedido do Eng. Rodrigo (28/11/2026, thread «TQS vs ESTRUCTO»): no TQS a armadura do corte A-A do bloco se edita por
campos na faixa do editor, sem janela: inferior e superior, cada uma com quantidade, bitola (seletor ▲▼), espaçamento,
raio, As,calc e As,efet. Trocar a bitola recalcula NA HORA a quantidade e o espaçamento para As,efet ≥ As,calc e
regera o desenho (B3 do Mod-Padrão: 4 ø12,5 C/15, As,efet 4,91 → 6 ø10 C/10, 4,71 ≥ 4,64).

Regras (D-723, hipóteses tiradas do par do B3 do TQS):
- quantidade pela área: n = ⌈As,calc / A(ø)⌉, nunca menos que 2 (uma barra em cada canto do estribo, D-429);
- espaçamento mostrado = largura / (n − 1) ao cm e para baixo em múltiplos de 5 cm (16,9 → 17 → 15 e 10,1 → 10 no B3;
  9,96 → 10), limitado
  ao espaçamento máximo da malha quando a camada é malha (superior C/20); limitado, a quantidade sobe para
  ⌊largura/s⌋ + 1 (o modelo do escritório, `armacao._n_barras`);
- trocar a quantidade refaz o espaçamento; trocar o espaçamento refaz a quantidade (⌊largura/s⌋ + 1);
- As,efet = n·π·ø²/4.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

MODULO_ESPACAMENTO = 5          # cm (D-723: 16,9 → 15 e 10,1 → 10, B3 do TQS)
BARRAS_MIN = 2                  # uma em cada canto do estribo (D-429)
INFERIOR, SUPERIOR = "inferior", "superior"
TITULOS = {INFERIOR: "Corte A-A: Armadura inferior", SUPERIOR: "Corte A-A: Armadura superior"}


def area_cm2(phi_mm: float) -> float:
    return math.pi * (phi_mm / 10.0) ** 2 / 4.0


@dataclass(frozen=True)
class CampoLongitudinal:
    chave: str                      # INFERIOR | SUPERIOR
    quantidade: int
    bitola: float                   # mm
    espacamento_cm: int
    raio_cm: float                  # raio interno da dobra (pino/2), só leitura
    as_calc: float                  # cm²
    largura_cm: float               # largura em que as barras se distribuem
    s_max: int | None = None        # cm, camada em malha (superior); None no tirante

    @property
    def titulo(self) -> str:
        return TITULOS[self.chave]

    @property
    def as_efet(self) -> float:
        return self.quantidade * area_cm2(self.bitola)

    @property
    def atende(self) -> bool:
        return self.as_efet >= self.as_calc - 1e-9

    def para_impor(self) -> dict:
        """O que vai ao modelo (`BlocoEstacas.armadura_editor`) e a `armacao.impor_longitudinal_duas`."""
        return {"bitola": self.bitola, "quantidade": self.quantidade, "espacamento": self.espacamento_cm}


def espacamento(largura_cm: float, n: int, s_max: int | None = None) -> int:
    """cm: largura/(n − 1) ao cm (meio para cima) e então para baixo em múltiplos de 5 cm, no máximo `s_max` (D-723)."""
    if n <= 1:
        return 0
    cm = int(math.floor(largura_cm / (n - 1) + 0.5 + 1e-9))      # ao cm, meio para cima (9,96 → 10)
    s = (cm // MODULO_ESPACAMENTO) * MODULO_ESPACAMENTO
    s = max(s, 1)
    return min(s, s_max) if s_max else s


def quantidade_pelo_espacamento(largura_cm: float, s: int) -> int:
    """⌊largura/s⌋ + 1 (modelo do escritório, `armacao._n_barras`)."""
    return max(int(math.floor(largura_cm / s + 1e-9)) + 1, BARRAS_MIN)


def trocar_bitola(c: CampoLongitudinal, phi: float) -> CampoLongitudinal:
    """Bitola nova: quantidade pela área (As,efet ≥ As,calc) e espaçamento refeito (TQS V26, B3)."""
    n = max(int(math.ceil(c.as_calc / area_cm2(phi) - 1e-9)), BARRAS_MIN)
    s = espacamento(c.largura_cm, n, c.s_max)
    if c.s_max:
        n = max(n, quantidade_pelo_espacamento(c.largura_cm, s))
    return replace(c, bitola=float(phi), quantidade=n, espacamento_cm=s)


def trocar_quantidade(c: CampoLongitudinal, n: int) -> CampoLongitudinal:
    n = max(int(n), BARRAS_MIN)
    return replace(c, quantidade=n, espacamento_cm=espacamento(c.largura_cm, n, c.s_max))


def trocar_espacamento(c: CampoLongitudinal, s: int) -> CampoLongitudinal:
    s = max(int(s), 1)
    if c.s_max:
        s = min(s, c.s_max)
    return replace(c, quantidade=quantidade_pelo_espacamento(c.largura_cm, s), espacamento_cm=s)


def bitola_vizinha(bitolas, phi: float, passo: int) -> float:
    """Seletor ▲▼: a bitola seguinte (+1) ou anterior (−1) da lista; nas pontas fica."""
    lista = sorted(bitolas)
    i = min(range(len(lista)), key=lambda k: abs(lista[k] - phi))
    return lista[max(0, min(len(lista) - 1, i + passo))]


def campos_duas_estacas(bloco, arm, nec, aco: str = "50A") -> list[CampoLongitudinal]:
    """Os dois campos do corte A-A do bloco de 2 estacas (D-429): inferior = o tirante («faixa x», largura livre dentro
    do estribo transversal) e superior = o U de cima («superior x», C/s na largura ly − 2c). As,calc como no
    `armacao.armar_duas_estacas`: a maior área do tirante na linha das estacas; na superior a das faces na largura e o
    tirante superior (Q.9c1). Vazio fora do arranjo de 2 estacas."""
    from estructo.desenho import barra as br
    from estructo.fundacoes.blocos import armacao as ar
    pecas = {p.familia: p for p in arm.pecas}
    if not {"faixa x", "superior x", "estribo transversal"} <= set(pecas):
        return []
    _x0, _x1, y0, y1 = ar._retangulo(bloco)
    ly, c = 100 * (y1 - y0), 100 * bloco.cobrimento
    est, tir, sup = pecas["estribo transversal"], pecas["faixa x"], pecas["superior x"]

    def raio(phi):
        d = br.pino_minimo(phi, aco, "longitudinal")
        return (d or 0.0) / 20.0                    # mm de diâmetro → cm de raio

    as_t = max([f.as_cm2 for f in nec.faixas] + [nec.as_dist_x, 0.0])
    largura_t = est.trechos[0] - 2 * est.bitola / 10.0
    largura_s = ly - 2 * c
    as_s = max(nec.as_face * largura_s / 100.0, ar.as_superior_total(nec, "x", largura_s))
    return [
        CampoLongitudinal(INFERIOR, tir.quantidade, tir.bitola, espacamento(largura_t, tir.quantidade),
                          raio(tir.bitola), float(as_t), largura_t),
        CampoLongitudinal(SUPERIOR, sup.quantidade, sup.bitola, int(sup.espacamento_cm or 0), raio(sup.bitola),
                          float(as_s), largura_s, ar.S_SUPERIOR_DUAS),
    ]


def para_dict(c: CampoLongitudinal) -> dict:
    from dataclasses import asdict
    return asdict(c)


def de_dict(d: dict) -> CampoLongitudinal:
    return CampoLongitudinal(**{k: d[k] for k in CampoLongitudinal.__dataclass_fields__ if k in d})
