"""Furos que atravessam a viga na direção da largura (NBR 6118:2026, 13.2.5.1).

Sempre: a distância do furo à face mais próxima da viga é de no mínimo 5 cm e 2c. Dispensam a
verificação da seção com o furo, quando valem juntas: a) furo na zona tracionada e a 2h ou
mais da face do apoio; b) dimensão ≤ 12 cm e ≤ h/3; c) 2h ou mais entre as faces de furos do
mesmo tramo; d) cobrimentos suficientes, sem cortar as armaduras longitudinais."""

from __future__ import annotations

import math
from dataclasses import dataclass

TRACIONADA, COMPRIMIDA, ALTERNA = "tracionada", "comprimida", "alterna"


class ErroFuro(ValueError):
    """Furo fora da viga ou com dimensão impossível; a mensagem vai para a tela."""


@dataclass(frozen=True)
class Furo:
    x: float                 # m, eixo do furo, na mesma origem das cargas
    z: float                 # cm, centro do furo acima da face inferior
    diam: float              # cm, dimensão (diâmetro do tubo ou altura da abertura)
    largura: float = 0.0     # cm, comprimento da abertura retangular ao longo da viga (0 = tubo)

    @property
    def lx(self) -> float:
        """Dimensão ao longo da viga (cm)."""
        return self.largura if self.largura > 0 else self.diam


@dataclass
class VerifFuro:
    rotulo: str
    furo: Furo
    tramo: int               # 0 = primeiro
    h: float                 # cm
    borda: float             # cm, do furo à face mais próxima da viga
    borda_min: float         # cm, máx(5; 2c)
    dist_apoio: float        # cm, da borda do furo à face do apoio mais próximo
    zona: str                # TRACIONADA, COMPRIMIDA ou ALTERNA (o sinal do momento muda)
    dist_furo: float         # cm, até o furo vizinho do mesmo tramo (inf sem vizinho)
    folga_armadura: float    # cm, do furo à armadura longitudinal mais próxima (< 0 corta)

    @property
    def ok_borda(self) -> bool:
        return self.borda >= self.borda_min - 1e-9

    @property
    def a_ok(self) -> bool:
        return self.zona == TRACIONADA and self.dist_apoio >= 2 * self.h - 1e-9

    @property
    def b_ok(self) -> bool:
        return max(self.furo.diam, self.furo.lx) <= min(12.0, self.h / 3) + 1e-9

    @property
    def c_ok(self) -> bool:
        return self.dist_furo >= 2 * self.h - 1e-9

    @property
    def d_ok(self) -> bool:
        return self.folga_armadura >= -1e-9

    @property
    def dispensa(self) -> bool:
        """a) a d) atendidas: dispensa a verificação da seção com o furo."""
        return self.ok_borda and self.a_ok and self.b_ok and self.c_ok and self.d_ok

    @property
    def situacao(self) -> str:
        if not self.ok_borda:
            return "NÃO atende a distância às faces"
        return "dispensa a verificação" if self.dispensa else "verificar a seção com o furo"

    def condicoes(self) -> list[tuple[str, str, bool]]:
        """(item, valor, atende) de cada condição, para a tela e o memorial."""
        h = self.h
        apoio = "sem apoio" if math.isinf(self.dist_apoio) else f"{_n(self.dist_apoio, 0)} cm"
        vizinho = "sem vizinho" if math.isinf(self.dist_furo) else f"{_n(self.dist_furo, 0)} cm"
        return [
            ("Distância às faces ≥ máx(5 cm; 2c)",
             f"{_n(self.borda, 1)} ≥ {_n(self.borda_min, 1)} cm", self.ok_borda),
            ("a) zona tracionada", f"zona {self.zona}", self.zona == TRACIONADA),
            ("a) distância à face do apoio ≥ 2h", f"{apoio} ≥ {_n(2 * h, 0)} cm",
             self.dist_apoio >= 2 * h - 1e-9),
            ("b) dimensão ≤ 12 cm e ≤ h/3",
             f"{_n(max(self.furo.diam, self.furo.lx), 1)} ≤ {_n(min(12.0, h / 3), 1)} cm",
             self.b_ok),
            ("c) entre faces de furos do tramo ≥ 2h", f"{vizinho} ≥ {_n(2 * h, 0)} cm",
             self.c_ok),
            ("d) sem cortar as armaduras", f"folga {_n(self.folga_armadura, 1)} cm", self.d_ok),
        ]


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def verificar(furos: list[Furo], h: float, c: float, nos: list[float], apoiados: list[bool],
              larguras: list[float], zona, cob_armadura: float) -> list[VerifFuro]:
    """Condições de 13.2.5.1 de cada furo. nos: abscissas dos nós (m); apoiados e larguras
    (cm): um por nó; zona(furo) devolve TRACIONADA, COMPRIMIDA ou ALTERNA; cob_armadura (cm):
    da face da viga ao lado de dentro das barras longitudinais (c + Øt + Ø)."""
    L = nos[-1]
    for i, f in enumerate(furos, 1):
        if not -1e-9 <= f.x <= L + 1e-9:
            raise ErroFuro(f"O furo F{i} em x = {_n(f.x)} m está fora da viga (0 a {_n(L)} m).")
        if f.diam <= 0:
            raise ErroFuro(f"Informe a dimensão do furo F{i}.")
        if not (0 < f.z - f.diam / 2 and f.z + f.diam / 2 < h):
            raise ErroFuro(f"O furo F{i} sai da seção: o centro fica entre {_n(f.diam / 2, 1)} e "
                           f"{_n(h - f.diam / 2, 1)} cm acima da face inferior.")

    def tramo(x: float) -> int:
        for k in range(len(nos) - 1):
            if x <= nos[k + 1] + 1e-9:
                return k
        return len(nos) - 2

    saida = []
    for i, f in enumerate(furos):
        r = f.diam / 2
        rx = f.lx / 2
        x = f.x * 100.0
        faces = []
        for j, apoiado in enumerate(apoiados):
            if apoiado:
                xj, t = nos[j] * 100.0, larguras[j] / 2
                faces.append(max(abs(x - xj) - t - rx, 0.0) if abs(x - xj) > t else 0.0)
        k = tramo(f.x)
        vizinhos = [abs(o.x - f.x) * 100.0 - rx - o.lx / 2 for j, o in enumerate(furos)
                    if j != i and tramo(o.x) == k]
        borda = min(f.z - r, h - f.z - r)
        saida.append(VerifFuro(
            f"F{i + 1}", f, k, h, borda, max(5.0, 2 * c), min(faces, default=math.inf),
            zona(f), min(vizinhos, default=math.inf),
            min(f.z - r - cob_armadura, h - cob_armadura - f.z - r)))
    return saida


# ---------------------------------------------------------------- dimensionamento do furo
#
# Furo que não dispensa a verificação (13.2.5.1): a seção que sobra trabalha como uma viga
# Vierendeel de dois banzos (acima e abaixo da abertura). Modelo de Leonhardt e Mönnig
# (Construções de concreto, v. 3, aberturas em vigas) e Fusco (Técnica de armar as estruturas de
# concreto), com as hipóteses registradas em PLANEJAMENTO.md, D67:
#   - o momento vira o binário N = Md/z entre os centroides dos banzos;
#   - a cortante se reparte pela rigidez dos banzos (∝ h³) e cada banzo fica com o momento
#     secundário Mb = Vi·a/2 nas pontas da abertura (ponto de inflexão no meio);
#   - banzo tracionado: N/2 ± Mb/zt nas duas camadas, só aço (concreto fissurado);
#   - banzo comprimido: tensão elástica N/A + 6Mb/(b·h²) ≤ 0,85·fcd (a favor da segurança);
#   - cortante de cada banzo pelo Modelo I (17.4.2.2), Vc só no banzo comprimido;
#   - estribos de suspensão de cada lado da abertura para toda a cortante: Asw = Vd/fywd;
#   - barras longitudinais acima e abaixo da abertura, ancoradas lb além das bordas; só barras
#     horizontais e verticais, dentro do gabarito (Rodrigo, 05/11/2026: sem barras a 45°).


@dataclass
class ArmaduraFuro:
    rotulo: str
    a: float                 # cm, comprimento da abertura (ao longo da viga)
    hs: float                # cm, banzo de cima
    hi: float                # cm, banzo de baixo
    z: float                 # cm, braço entre os centroides dos banzos
    md: float                # kN·cm (positivo traciona embaixo)
    vd: float                # kN
    n: float                 # kN, força normal nos banzos
    v_sup: float             # kN
    v_inf: float
    mb_sup: float            # kN·cm
    mb_inf: float
    as_tracionado: float     # cm², banzo tracionado (duas camadas somadas)
    sigma_comprimido: float  # MPa (compressão positiva aqui)
    sigma_lim: float         # MPa, 0,85·fcd
    asw_sup: float           # cm²/m, estribos do banzo de cima (dois ramos)
    asw_inf: float
    vrd2_sup: float          # kN
    vrd2_inf: float
    asw_suspensao: float     # cm² de estribos de cada lado da abertura
    trecho_suspensao: float  # cm, faixa junto à borda onde ficam (o menor banzo, ≥ 10 cm)
    as_long: float           # cm², camada do banzo tracionado junto à abertura (a outra camada
    #                          é a armadura principal da viga, que precisa cobrir as_t/2)
    retangular: bool
    avisos: list

    @property
    def ok(self) -> bool:
        return (self.sigma_comprimido <= self.sigma_lim + 1e-9
                and self.v_sup <= self.vrd2_sup + 1e-9 and self.v_inf <= self.vrd2_inf + 1e-9
                and not self.avisos)

    @property
    def tracionado_embaixo(self) -> bool:
        return self.md >= 0


def dimensionar(rotulo: str, furo: Furo, h: float, bw: float, c: float, fck: float,
                fyk: float, md: float, vd: float, phi_t: float = 6.3, phi_l: float = 10.0,
                largura: float = 0.0, fywk: float | None = None) -> ArmaduraFuro:
    """Armadura da região do furo pelo modelo de dois banzos. md (kN·cm) e vd (kN) de cálculo
    no furo; largura: comprimento da abertura retangular ao longo da viga (0 = furo circular,
    tomado com a = Ø, a favor da segurança). Medidas em cm, tensões em MPa."""
    fywk = fyk if fywk is None else fywk
    fcd = fck / 1.4 / 10.0                                  # kN/cm²
    fyd = fyk / 1.15 / 10.0
    fywd = fywk / 1.15 / 10.0
    a = largura if largura > 0 else furo.diam
    hs = h - (furo.z + furo.diam / 2)
    hi = furo.z - furo.diam / 2
    if hs <= 0 or hi <= 0:
        raise ErroFuro(f"{rotulo}: o furo sai da seção.")
    z = h - hs / 2 - hi / 2
    n = abs(md) / z
    ks, ki = hs ** 3, hi ** 3
    v_sup, v_inf = abs(vd) * ks / (ks + ki), abs(vd) * ki / (ks + ki)
    mb_sup, mb_inf = v_sup * a / 2, v_inf * a / 2
    embaixo = md >= 0                                       # banzo de baixo tracionado
    ht, mbt = (hi, mb_inf) if embaixo else (hs, mb_sup)
    hc, mbc = (hs, mb_sup) if embaixo else (hi, mb_inf)
    rec = c + phi_t / 10.0 + phi_l / 20.0                   # do bordo ao eixo das barras
    avisos = []
    zt = ht - 2 * rec
    if zt <= 1.0:
        avisos.append(f"{rotulo}: o banzo tracionado ({ht:.1f} cm) não comporta duas camadas "
                      "de barras com os cobrimentos.")
        zt = max(ht - 2 * rec, 1.0)
    camada = max(n / 2 + mbt / zt, 0.0)                     # kN, a mais carregada
    as_t = 2 * camada / fyd
    sigma_c = (n / (bw * hc) + 6 * mbc / (bw * hc * hc)) * 10.0      # MPa
    sigma_lim = 0.85 * fcd * 10.0
    if sigma_c > sigma_lim + 1e-9:
        avisos.append(f"{rotulo}: o banzo comprimido ({hc:.1f} cm) passa de 0,85·fcd "
                      f"({sigma_c:.1f} > {sigma_lim:.1f} MPa): mova ou reduza a abertura.")
    av2 = 1.0 - fck / 250.0
    fctd = 0.7 * 0.3 * fck ** (2 / 3) / 1.4 / 10.0
    rho_min = 0.2 * 0.3 * fck ** (2 / 3) / fywk

    def banzo(hb, v, comprimido):
        d = max(hb - rec, 1.0)
        vrd2 = 0.27 * av2 * fcd * bw * d
        vc = 0.6 * fctd * bw * d if comprimido else 0.0
        asw = max((v - vc) / (0.9 * d * fywd), rho_min * bw) * 100.0
        return asw, vrd2

    asw_s, vrd2_s = banzo(hs, v_sup, embaixo)              # de cima comprimido com md ≥ 0
    asw_i, vrd2_i = banzo(hi, v_inf, not embaixo)
    for nome, v, vr in (("de cima", v_sup, vrd2_s), ("de baixo", v_inf, vrd2_i)):
        if v > vr + 1e-9:
            avisos.append(f"{rotulo}: cortante no banzo {nome} ({v:.1f} kN) passa de VRd2 "
                          f"({vr:.1f} kN).")
    return ArmaduraFuro(rotulo, a, hs, hi, z, md, vd, n, v_sup, v_inf, mb_sup, mb_inf, as_t,
                        sigma_c, sigma_lim, asw_s, asw_i, vrd2_s, vrd2_i, abs(vd) / fywd,
                        max(min(hs, hi), 10.0), as_t / 2, largura > 0, avisos)
