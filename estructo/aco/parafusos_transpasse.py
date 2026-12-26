"""MET.9f: parafusos na alma do transpasse e do suporte da terça contínua (NBR 14762:2010, 10.3). Sem Qt.

A NBR 14762 dá a resistência do parafuso e do furo, mas não a força. Ela sai do equilíbrio da ponta do perfil que passa do apoio: presa só no
suporte e nos parafusos da ponta, a parte do momento do apoio que cabe ao perfil vira uma força na ponta vezes a distância até o apoio. Com
perfis e lados iguais é a força do grupo de parafusos que gira em torno do apoio (Ho e Chung). Hipóteses na D-3068.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.aco import ligacoes as lg
from estructo.aco.barras import KN, NaoPrevisto, Passo, Resistencia, _resistencia

GAMA_PARAFUSO, GAMA_CONTATO, GAMA_RASGAMENTO = 1.35, 1.55, 1.45           # 10.3.7, 10.3.5 e 10.3.4
ESPESSURA_MAXIMA = 0.00475                                                # m: acima dela, na parte mais fina, vale a NBR 8800 (10.3.1)
ENTRE_PADRAO, ENTRE_PASSO = 0.08, 0.005                                   # m
# Tabela 16: diâmetros (m) e fub (MPa); o A307 abaixo de 1/2" tem outra resistência
CLASSES = {"ASTM A307": (0.0063, 0.102, 415.0), "ASTM A325": (0.0126, 0.0255, 825.0), "ISO 4.6": (0.006, 0.036, 400.0),
           "ISO 8.8": (0.006, 0.036, 800.0), "ISO 10.9": (0.006, 0.036, 1000.0)}
DIAMETROS = (("M10", 0.010), ("M12", 0.012), ('1/2"', 0.0127), ("M16", 0.016), ('5/8"', 0.0159))


def classes() -> tuple[str, ...]:
    """As da norma e as do escritório."""
    return (*CLASSES, *(c.nome for c in lg.proprias()))


def fub(classe: str, d: float) -> float:
    if classe in CLASSES:
        menor, maior, valor = CLASSES[classe]
    else:                                                                 # BP.4
        c = lg.classe(classe)
        menor, maior, valor = 0.006, c.d_max / 1000 + 5e-5, c.fub
    if not menor <= d <= maior:
        raise ValueError(f"parafuso {classe} não existe com {d * 1000:.1f} mm de diâmetro".replace(".", ","))
    return 370.0 if classe == "ASTM A307" and d < 0.0126 else valor


def furo_padrao(d: float) -> float:
    """Tabela 15 (m)."""
    return d + (0.0008 if d < 0.0125 else 0.0015)


def conferir_furos(d: float, quantos: int, entre: float, borda: float, alma_plana: float) -> None:
    """10.3.3.1, numa linha vertical de furos: 2·d livres entre eles, d até a ponta do perfil, e todos na parte plana da alma."""
    dh = furo_padrao(d)
    ocupado = (quantos - 1) * entre + dh + 2 * d
    if ocupado > alma_plana + 1e-9:
        raise NaoPrevisto(f"{quantos} parafusos não cabem na alma: pedem {ocupado * 1000:.0f} mm e ela tem {alma_plana * 1000:.0f} mm")
    if quantos > 1 and entre - dh < 2 * d - 1e-9:
        raise ValueError(f"os parafusos estão perto demais: pelo menos {(2 * d + dh) * 1000:.0f} mm entre centros")
    if borda - dh / 2 < d - 1e-9:
        raise ValueError(f"o parafuso está perto demais da ponta do perfil: pelo menos {(d + dh / 2) * 1000:.0f} mm")


def distancia_automatica(d: float, quantos: int, alma_plana: float) -> float:
    """80 mm entre centros ou o múltiplo de 5 mm que couber na alma."""
    cabe = (alma_plana - furo_padrao(d) - 2 * d) / max(quantos - 1, 1)
    return max(min(math.floor(cabe / ENTRE_PASSO + 1e-6) * ENTRE_PASSO, ENTRE_PADRAO), math.ceil((2 * d + furo_padrao(d)) * 1000) / 1000)


def corte(d: float, classe: str) -> Resistencia:
    """10.3.7, um plano de corte passando pela rosca."""
    area, f = math.pi * d ** 2 / 4, fub(classe, d)
    return _resistencia([("Cisalhamento do parafuso", 0.4 * area * f / GAMA_PARAFUSO * KN)],
                        [Passo("d", d * 1000, "mm"), Passo("Ab", area * 1e4, "cm²", "10.3.7"), Passo("fub", f, "MPa", "Tabela 16")])


def furo(d: float, t: float, fu: float, e: float, mais_fina: float | None = None) -> Resistencia:
    """10.3.4 e 10.3.5 numa chapa. `mais_fina` (m): a menor espessura da ligação, que escolhe a norma. `e` (m): do centro do furo à borda mais próxima, do furo vizinho ou da ponta, na direção da força."""
    if (mais_fina or t) > ESPESSURA_MAXIMA + 1e-9:                                         # NBR 8800, 6.3.3.3, com a distância livre
        lf = e - furo_padrao(d) / 2
        r = lg.contato(0.0, lf * 1000, d * 1000, t * 1000, fu)
        return Resistencia(r.rd, "Pressão de contato no furo (NBR 8800)", (("Pressão de contato no furo (NBR 8800)", r.rd),), r.passos)
    alfa = 0.183 * min(t, ESPESSURA_MAXIMA) * 1000 + 1.53
    return _resistencia([("Esmagamento do furo", alfa * d * t * fu / GAMA_CONTATO * KN), ("Rasgamento da chapa", t * e * fu / GAMA_RASGAMENTO * KN)],
                        [Passo("t", t * 1000, "mm"), Passo("αe", alfa, "", "10.3.5"), Passo("e", e * 1000, "mm", "10.3.4"), Passo("fu", fu, "MPa")])


@dataclass(frozen=True)
class ForcasNoApoio:
    """Forças (kN) num apoio interno, positivas com o momento negativo da carga para baixo. `pontas` e `perfis`: do perfil que vem da esquerda
    e do que vem da direita; a ponta do primeiro fica à direita do apoio."""
    pontas: tuple[float, float]
    perfis: tuple[float, float]             # o que cada um entrega ao suporte
    reacao: float


def forcas_no_apoio(m: float, v_antes: float, v_depois: float, partes: tuple[float, float], bracos: tuple[float, float]) -> ForcasNoApoio:
    """`m`: momento no apoio (negativo traciona a mesa de cima); `v_antes` e `v_depois`: cortantes dos dois lados; `partes`: a do momento que
    cabe a cada perfil; `bracos`: do apoio aos parafusos da ponta de cada um (m)."""
    fa, fb = (-p * m / a for p, a in zip(partes, bracos, strict=True))
    return ForcasNoApoio((fa, fb), (-v_antes + fa - fb, v_depois + fb - fa), v_depois - v_antes)
