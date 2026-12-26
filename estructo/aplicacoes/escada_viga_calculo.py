"""D-575: dimensionamento da viga inclinada das escadas espinha de peixe e balanço (pedido do Eng. Rodrigo de
27/11/2026: «a viga deve ter a armadura completa, inclusive armadura para resistir à torção e armadura de pele»), com o
motor das vigas (`estructo.vigas`: flexão, cortante, torção e pele). Sem Qt.

Hipóteses (D-575, a validar; as conservadoras marcadas):
1. esquema: viga biapoiada entre os eixos dos apoios do corte A-A (viga ou pilar; laje só se a ponta não tem outro),
   vão em planta ℓ; torção travada nos dois apoios;
2. cargas por metro em planta: peso próprio γ·V/L (degraus, triângulos e a viga, `escadas.volume`) e as cargas lançadas
   na escada (kN/m² em projeção) × b; sem carga lançada, 1,0 kN/m² de revestimento e 3,0 kN/m² de acidental (NBR
   6120:2019, escadas com acesso público), com aviso (CONSERVADORA); a carga do lance vale no vão todo, também sob os
   patamares (CONSERVADORA);
3. ELU combinação normal, γg = γq = 1,4 (NBR 8681; NBR 6118, 11.7.1); Md = pd·ℓ²/8; Vd = pd·ℓ/2 sem a redução por
   cos α (CONSERVADORA); a força normal da rampa fica fora (pequena, a favor da segurança na flexão simples);
4. torção uniforme m_td = 1,4·Σ q·braço por metro em planta e Td = m_td·ℓ/2 no apoio:
   - balanço: tudo menos o peso da viga fica no meio dos degraus, braço = b/2 + b_v/2 do eixo da viga;
   - espinha: só a acidental em metade da largura (pior caso), q·(b/2) com braço b/4;
5. NBR 6118:2023: flexão 17.3, cortante modelo I (17.4.2.2), torção com θ = 45° (17.5.1), estribos que somam as duas
   (17.7.2.3), ΔAsl por face (17.5.1.6 b), pele com h > 60 cm (17.3.5.2.3).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.modelo import escadas as es
from estructo.vigas import cortante as vc
from estructo.vigas import detalhamento as vdet
from estructo.vigas import flexao as vf
from estructo.vigas import parametros as pm
from estructo.vigas import torcao as vt

GAMA_F = 1.4                 # NBR 8681, combinação normal (NBR 6118, 11.7.1)
REVESTIMENTO_PADRAO = 1.0    # kN/m², D-575 item 2 (CONSERVADORA, só sem carga lançada)
ACIDENTAL_PADRAO = 3.0       # kN/m², NBR 6120:2019, escadas com acesso público (CONSERVADORA, só sem carga lançada)
THETA = 45.0


@dataclass
class ResultadoVigaEscada:
    vao: float               # m, em planta, entre os eixos dos apoios
    g: float                 # kN/m em planta, permanente total (peso próprio + revestimento)
    q: float                 # kN/m em planta, acidental
    mtd: float               # kN·m/m, torção distribuída de cálculo
    md: float                # kN·m
    vd: float                # kN
    td: float                # kN·m
    flexao: vf.ResultadoFlexao
    cortante: vc.ResultadoCortante
    torcao: vt.ResultadoTorcao | None
    estribos: vt.Estribos
    pele: float | None       # cm² por face (17.3.5.2.3), None se h ≤ 60 cm
    avisos: list[str] = field(default_factory=list)

    @property
    def as_inferior(self) -> float:
        """cm²: a de flexão mais o ΔAsl da torção na face de baixo."""
        return self.flexao.as_adotada + (self.torcao.asl_face(True) if self.torcao else 0.0)

    @property
    def as_superior(self) -> float:
        """cm²: o ΔAsl da torção na face de cima (os porta-estribos)."""
        return self.torcao.asl_face(True) if self.torcao else 0.0

    @property
    def as_lateral(self) -> float:
        """cm² por face lateral: o maior entre o ΔAsl da torção e a pele."""
        return max(self.torcao.asl_face(False) if self.torcao else 0.0, self.pele or 0.0)


def _eixo(apoios, extremo: str) -> float | None:
    da_ponta = [a for a in apoios if a.extremo == extremo]
    fortes = [a for a in da_ponta if a.tipo in ("Viga", "Pilar")] or da_ponta
    if not fortes:
        return None
    return 0.5 * (fortes[0].s0 + fortes[0].s1)


def cargas_lancadas(escada) -> tuple[float, float, bool]:
    """kN/m² em projeção: (permanente, variável, padrão?) das cargas lançadas na escada."""
    g = q = 0.0
    for c in getattr(escada, "cargas", None) or ():
        if c.natureza == "Permanente":
            g += float(c.valor)
        elif c.natureza == "Variável":
            q += float(c.valor)
    if g == 0.0 and q == 0.0:
        return REVESTIMENTO_PADRAO, ACIDENTAL_PADRAO, True
    return g, q, False


def dimensionar(escada, apoios, cobrimento: float, fck: float, bitola_estribo: float, bitola_long: float,
                gama: float = 25.0, fyk: float = 500.0) -> ResultadoVigaEscada:
    """A viga inclinada da espinha de peixe ou do balanço pelas hipóteses da D-575. Medidas em m, fck em MPa,
    bitolas em mm; o resultado em kN, m e cm² (áreas)."""
    tipo = es.tipo(escada)
    avisos: list[str] = []
    s0, s1 = _eixo(apoios, "Início"), _eixo(apoios, "Fim")
    if s0 is None or s1 is None:
        raise vf.ErroEntrada(f"{escada.nome}: a viga da escada precisa de apoio nas duas pontas (D-575)")
    ell = s1 - s0
    L = es.comprimento(escada)
    b, bv, hv = float(escada.largura), float(escada.viga_b), es.altura_da_viga(escada)
    c = float(cobrimento)
    vol, vol_v = es.volume(escada), es.volume_da_viga(escada)
    g_rev, q_ac, padrao = cargas_lancadas(escada)
    if padrao:
        avisos.append(f"{escada.nome}: escada sem carga lançada; adotados {REVESTIMENTO_PADRAO:g} kN/m² de "
                      f"revestimento e {ACIDENTAL_PADRAO:g} kN/m² de acidental (D-575, conservadora).")
    g = gama * vol / L + g_rev * b
    q = q_ac * b
    pd = GAMA_F * (g + q)
    md = pd * ell ** 2 / 8.0
    vd = pd * ell / 2.0
    if tipo == "Balanço":
        braco = b / 2.0 + bv / 2.0
        mtd = GAMA_F * ((gama * (vol - vol_v) / L + g_rev * b) + q) * braco
    else:
        mtd = GAMA_F * q_ac * (b / 2.0) * (b / 4.0)
    td = mtd * ell / 2.0
    ft, fl = bitola_estribo / 10.0, bitola_long / 10.0                    # cm
    d_linha = c * 100.0 + ft + fl / 2.0                                   # cm
    flex = vf.dimensionar_md(bv, hv, d_linha / 100.0, fck, md, fyk)
    conc = vf.concreto(fck)
    d = hv * 100.0 - d_linha
    cort = vc.dimensionar(bv * 100.0, d, conc, vd, theta=THETA)
    tor = None
    if td > 1e-9:
        tor = vt.dimensionar(bv * 100.0, hv * 100.0, conc, td * 100.0, THETA, d_linha, cortante=cort)
        avisos += tor.avisos
    est = vt.estribos(cort, tor, bitola_estribo, 2, c * 100.0)
    avisos += flex.avisos + cort.avisos
    return ResultadoVigaEscada(ell, g, q, mtd, md, vd, td, flex, cort, tor, est,
                               vdet.armadura_pele(bv * 100.0, hv * 100.0), avisos)


def barras(area: float, phi: float, minimo: int = 2) -> int:
    """Menor número de barras de ø phi (mm) com área ≥ area (cm²), pelo menos `minimo`."""
    return max(minimo, math.ceil(area / pm.area_barra(phi) - 1e-9))


# --- K.10k2: ligação do degrau com a viga na espinha de peixe sem espelho (D-2722) ----------------------------------
CARGA_DEGRAU = 2.5           # kN, força concentrada na posição mais desfavorável do degrau isolado (NBR 6120)
AS_LIG_MIN = 1.5             # cm²/m, o mínimo da armadura de ligação entre mesa e alma (NBR 6118:2023, 18.3.7)
ATRITO_JUNTA = 0.6           # μ da junta lisa (EN 1992-1-1, 6.2.5); a coesão e a compressão da junta ficam fora


@dataclass(frozen=True)
class ResultadoLigacao:
    """A ligação de um degrau, pelos dois ramos dos U: `as_*` em cm² por degrau."""
    md: float                # kN·m, tombamento do degrau em torno do eixo da viga
    vd: float                # kN, componente do peso no plano inclinado da junta
    z: float                 # m, braço entre o ramo tracionado e a borda comprimida da junta
    as_m: float              # cm², no ramo tracionado, do tombamento
    as_v: float              # cm², nos dois ramos, do deslizamento
    as_min: float            # cm², nos dois ramos

    @property
    def as_calc_ramo(self) -> float:
        return self.as_m + self.as_v / 2.0

    @property
    def as_ramo(self) -> float:
        """cm² de cada ramo, somados os U do degrau."""
        return max(self.as_calc_ramo, self.as_min / 2.0)


def ligacao(escada, cobrimento: float, fck: float, bitola: float, gama: float = 25.0,
            fyk: float = 500.0) -> ResultadoLigacao:
    """D-2722: o degrau da espinha sem espelho preso à viga pela junta inclinada (b_v × p/cos α) do triângulo de ligação.
    - tombamento: o maior entre a acidental em metade da largura e a força de 2,5 kN na ponta do degrau, sem descontar
      as permanentes, que aliviam (CONSERVADORA);
    - deslizamento na junta: V = P·sen α, atrito-cisalhamento só com a armadura (CONSERVADORA);
    - mínimo: máx(0,2·fctm/fywk·b_v; 1,5 cm²/m) no comprimento da junta (NBR 6118:2023, 17.4.1.1.1 e 18.3.7)."""
    b, bv, p, e = float(escada.largura), float(escada.viga_b), float(escada.piso), float(escada.espelho)
    u = math.hypot(p, e) / p
    fyd = min(fyk, 500.0) / 1.15 / 10.0                                   # kN/cm²
    g_rev, q, _padrao = cargas_lancadas(escada)
    md = GAMA_F * max(q * p * (b / 2.0) * (b / 4.0), CARGA_DEGRAU * b / 2.0)
    z = 0.9 * (bv - float(cobrimento) - bitola / 2000.0)
    peso = gama * (es.espessura_do_degrau(escada) * b * p + bv * e * p / 2.0) + g_rev * b * p
    vd = GAMA_F * (peso + max(q * b * p, CARGA_DEGRAU)) * (e / p) / u
    taxa = max(0.2 * vf.concreto(max(20.0, fck)).fctm / min(fyk, 500.0) * bv * 1e4, AS_LIG_MIN)          # cm²/m
    return ResultadoLigacao(md, vd, z, md / z / fyd, vd / (ATRITO_JUNTA * fyd), taxa * p * u)
