"""Forças estáticas de vento por piso pela NBR 6123:2023 (fatia 1 de vento e estabilidade, 27/11/2026). Sem Qt.

Unidades: m, m/s, kN, kN/m². Edição fixada no projeto: NBR 6123:2023 (DUVIDAS D-15). Só números e fórmulas;
nenhum texto da norma no repositório.

- Velocidade característica, NBR 6123:2023, 4.2 b): Vk = V0·S1·S2·S3.
- Pressão dinâmica, 4.2 c): q = 0,613·Vk² (N/m²), aqui em kN/m² (÷ 1000).
- Fator S2, 5.3.3: S2 = bm·Fr·(z/10)^p, bm e p da Tabela 1 (categoria e classe), Fr da Tabela 2 (sempre o da
  categoria II, pela classe). A equação vale até zg (Tabela 1); acima, S2 de zg. Abaixo de 5 m vale a linha «< 5» da
  Tabela 3, que é o valor de 5 m (hipótese conservadora da D-366: o IBRACON, vol. 2, cap. B12, e o TQS V22 usam a
  equação abaixo de 5 m e dão S2 menor). Na categoria V, S2 constante até 10 m (5.3.3, último parágrafo).
- Força de arrasto, 4.3.3: Fa = q·Ca·Ae·fv (fv = 1, sem efeito de vizinhança nesta fatia).
- Excentricidade da força de arrasto, 6.1.4: e = (% da aba Vento)·ℓ1 de cada faixa, na direção perpendicular ao vento;
  momento de torção Mt = Fa·e. Sinal + e − em casos separados (D-367, decisão do Eng. Rodrigo de 27/11/2026).

Faixas e pisos (D-366): cada faixa vai de um piso ao de cima, com a largura ℓ1 da planta do piso de cima projetada
perpendicular ao vento (ver `estructo.cargas.arrasto`, D-472). Dois modos (critério `vento_cota_s2`):
- «meio da faixa» (padrão, como o TQS V22 aplica no pórtico; lido no FOR0001.POR do Mod-Padrão): S2 no meio da faixa,
  Fa da faixa inteira, metade para cada piso;
- «cota do piso» (roteiro do IBRACON, vol. 2, 12.7.3): S2 na cota do piso, área da metade da faixa de baixo e da metade
  da de cima.
A altura z sobre o terreno é medida a partir da cota inicial do caso (None = o piso mais baixo; quem chama escolhe o Térreo, D-3091). A parte das faixas
abaixo da cota inicial não recebe vento; o que cai no piso mais baixo vai direto ao apoio (fica registrado, sem efeito).
"""
from __future__ import annotations

from dataclasses import dataclass

# NBR 6123:2023, Tabela 1: zg (m) e (bm, p) por classe A, B, C
TABELA_1 = {
    "I": (250.0, {"A": (1.10, 0.06), "B": (1.11, 0.065), "C": (1.12, 0.07)}),
    "II": (300.0, {"A": (1.00, 0.085), "B": (1.00, 0.09), "C": (1.00, 0.10)}),
    "III": (350.0, {"A": (0.94, 0.10), "B": (0.94, 0.105), "C": (0.93, 0.115)}),
    "IV": (420.0, {"A": (0.86, 0.12), "B": (0.85, 0.125), "C": (0.84, 0.135)}),
    "V": (500.0, {"A": (0.74, 0.15), "B": (0.73, 0.16), "C": (0.71, 0.175)}),
}
TABELA_2_FR = {"A": 1.00, "B": 0.98, "C": 0.95}       # NBR 6123:2023, Tabela 2 (categoria II)
Z_MINIMO = 5.0                                         # Tabela 3, linha «< 5»
Z_MINIMO_CATEGORIA_V = 10.0                            # 5.3.3: categoria V, S2 constante até 10 m
RHO_MEIO = 0.613                                       # 4.2 c): ½·ρ, ρ = 1,226 kg/m³ → N/m² com Vk em m/s

MEIO_DA_FAIXA = "meio da faixa (TQS)"
COTA_DO_PISO = "cota do piso (IBRACON)"
MODOS = (MEIO_DA_FAIXA, COTA_DO_PISO)


def s2(z: float, categoria: str, classe: str) -> float:
    """Fator S2 na altura z (m) sobre o terreno (NBR 6123:2023, 5.3.3, Tabelas 1 a 3)."""
    if categoria not in TABELA_1:
        raise ValueError(f"categoria de rugosidade desconhecida: {categoria!r}")
    if classe not in TABELA_2_FR:
        raise ValueError(f"classe desconhecida: {classe!r}")
    zg, par = TABELA_1[categoria]
    bm, p = par[classe]
    zmin = Z_MINIMO_CATEGORIA_V if categoria == "V" else Z_MINIMO
    zz = min(max(float(z), zmin), zg)
    return bm * TABELA_2_FR[classe] * (zz / 10.0) ** p


def vk(v0: float, s1: float, s2_: float, s3: float) -> float:
    """Velocidade característica (m/s), NBR 6123:2023, 4.2 b)."""
    return v0 * s1 * s2_ * s3


def q(vk_: float) -> float:
    """Pressão dinâmica (kN/m²), NBR 6123:2023, 4.2 c): 0,613·Vk² N/m²."""
    return RHO_MEIO * vk_ ** 2 / 1000.0


@dataclass(frozen=True)
class Faixa:
    """Uma faixa de fachada entre dois pisos (ou o pedaço dela acima da cota inicial)."""
    z0: float           # m, sobre o terreno (cota − cota inicial)
    z1: float
    largura: float      # ℓ1, m
    z_s2: float         # m, altura em que o S2 foi tomado
    s2: float
    vk: float           # m/s
    q: float            # kN/m²
    forca: float        # kN = q·Ca·ℓ1·(z1 − z0)


@dataclass(frozen=True)
class ForcaPiso:
    indice: int         # índice do piso na lista de cotas
    cota: float         # m (cota do edifício)
    forca: float        # kN, na direção do vento
    largura: float      # ℓ1 do piso (m): a da faixa de cima, ou a de baixo no topo; para a excentricidade
    torcao: float       # kN·m por unidade de sinal: forca·e (e = excentricidade·largura)
    de_cima: float = 0.0  # kN: a parte de `forca` que vem da faixa acima do piso (D-2627)


@dataclass(frozen=True)
class ForcasVento:
    ca: float
    modo: str
    faixas: tuple[Faixa, ...]
    pisos: tuple[ForcaPiso, ...]
    na_base: float      # kN que caem no piso mais baixo (vão direto ao apoio)

    @property
    def total(self) -> float:
        return sum(p.forca for p in self.pisos) + self.na_base

    def momento_na_base(self, cota_base: float) -> float:
        """Σ F·(cota − cota_base), kN·m (o momento de tombamento característico)."""
        return sum(p.forca * (p.cota - cota_base) for p in self.pisos)


def forcas_por_piso(cotas, larguras, ca: float, v0: float, s1: float, s3: float, categoria: str, classe: str,
                    modo: str = MEIO_DA_FAIXA, cota_inicial: float | None = None,
                    excentricidade: float = 0.0) -> ForcasVento:
    """Forças de arrasto características por piso.

    `cotas`: cotas dos pisos (m), crescentes; `larguras[k]`: ℓ1 da faixa entre o piso k e o k+1 (len = len(cotas) − 1);
    `excentricidade`: fração de ℓ1 (0,15 = 15 %). Pisos abaixo da cota inicial e o mais baixo não recebem força
    (a do mais baixo sai em `na_base`)."""
    cotas = [float(c) for c in cotas]
    if len(cotas) < 2:
        raise ValueError("vento: são precisos ao menos dois pisos")
    if any(b <= a for a, b in zip(cotas, cotas[1:])):
        raise ValueError("vento: cotas dos pisos não crescentes")
    if len(larguras) != len(cotas) - 1:
        raise ValueError("vento: uma largura por faixa entre pisos")
    if modo not in MODOS:
        raise ValueError(f"modo de cota do S2 desconhecido: {modo!r}")
    if ca <= 0.0 or v0 <= 0.0:
        raise ValueError("vento: Ca e V0 têm de ser positivos")
    base = cotas[0] if cota_inicial is None else float(cota_inicial)

    def pressao(z):
        f = s2(z, categoria, classe)
        v = vk(v0, s1, f, s3)
        return f, v, q(v)

    forca = [0.0] * len(cotas)
    de_cima = [0.0] * len(cotas)
    faixas = []
    for k, (a, b) in enumerate(zip(cotas, cotas[1:])):
        lo, hi = max(a, base), b
        if hi <= lo + 1e-12:
            continue
        l1 = float(larguras[k])
        if modo == MEIO_DA_FAIXA:
            zm = 0.5 * (lo + hi) - base
            f2, v, qq = pressao(zm)
            fa = qq * ca * l1 * (hi - lo)
            faixas.append(Faixa(lo - base, hi - base, l1, zm, f2, v, qq, fa))
            forca[k] += 0.5 * fa
            de_cima[k] += 0.5 * fa
            forca[k + 1] += 0.5 * fa
        else:                           # cota do piso: metade de baixo da faixa vai ao piso k, a de cima ao k+1
            meio = 0.5 * (a + b)
            for piso, z0, z1 in ((k, lo, min(meio, hi)), (k + 1, max(meio, lo), hi)):
                if z1 <= z0 + 1e-12:
                    continue
                zp = cotas[piso] - base
                f2, v, qq = pressao(zp) if zp > 0.0 else (0.0, 0.0, 0.0)
                fa = qq * ca * l1 * (z1 - z0)
                faixas.append(Faixa(z0 - base, z1 - base, l1, zp, f2, v, qq, fa))
                forca[piso] += fa
                if piso == k:
                    de_cima[k] += fa
    pisos = []
    for k in range(1, len(cotas)):
        if forca[k] == 0.0:
            continue
        l1 = float(larguras[k]) if k < len(larguras) else float(larguras[k - 1])
        pisos.append(ForcaPiso(k, cotas[k], forca[k], l1, forca[k] * excentricidade * l1, de_cima[k]))
    return ForcasVento(float(ca), modo, tuple(faixas), tuple(pisos), forca[0])


__all__ = [
    "COTA_DO_PISO",
    "MEIO_DA_FAIXA",
    "MODOS",
    "TABELA_1",
    "TABELA_2_FR",
    "Faixa",
    "ForcaPiso",
    "ForcasVento",
    "forcas_por_piso",
    "q",
    "s2",
    "vk",
]
