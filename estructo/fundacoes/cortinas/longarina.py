"""P.6h8d: armação da longarina dos tirantes e quantitativo dos tirantes da cortina (pedido do Eng. Rodrigo, 28/11/2026).

A longarina é a viga horizontal na altura de cada linha de tirantes abaixo da viga de coroamento: o tirante se apoia nela
e ela leva a força às estacas. O motor do MuroCalc já a verifica (`motor/cortina/tirantes.verificar_longarina`, item
8.47g): viga contínua de vãos iguais ao espaçamento das estacas, cargas pontuais P_d = Rd/m·s_t a cada s_t (três
momentos, Süssekind v. 2), seção girada (a flexão é horizontal: largura bw = h, altura útil d = b − c − 0,02 m), e dá a
área necessária por face e o Asw/s necessário. O motor não escolhe barras («as barras saem no detalhamento»); este
módulo escolhe:

- longitudinais: n barras iguais em CADA face vertical (a da frente e a das estacas; as duas de canto contam), com
  As,face ≥ máx(As necessária; As,mín) — As,mín = ρmín·b·h por face, NBR 6118:2026, 17.3.5.2.1 (a flexão troca de
  sentido entre vão e apoio, as duas faces trabalham) — e o espaçamento entre eixos ao longo da altura ≤ 20 cm (o da
  armadura de pele, 17.3.5.2.3); ø em (10; 12,5; 16; 20), a menor área e, no empate, menos barras;
- estribos fechados de 2 ramos (os ramos horizontais resistem ao cortante horizontal), Asw/s ≥ máx(necessária;
  ρsw,mín·bw) com bw = h e ρsw,mín = 0,2·fctm/fywk (17.4.1.1.1), s ≤ 0,6d ≤ 30 cm (VSd ≤ 0,67·VRd2) ou 0,3d ≤ 20 cm
  (18.3.3.2), arredondado para baixo ao cm; o menor ø em (6,3; 8; 10) com s ≥ 10 cm.

As regras de escolha das barras são HIPÓTESE (D-781) até o exemplo de detalhamento com tirantes do Eng. Rodrigo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.fundacoes.cortinas.motor import dimensionamento as DM
from estructo.fundacoes.cortinas.motor.cortina import cortante_circular as CC
from estructo.fundacoes.cortinas.motor.cortina import tirantes as TI
from estructo.fundacoes.cortinas.motor.cortina import viga_coroamento as VG

BITOLAS_LONGITUDINAIS = (10.0, 12.5, 16.0, 20.0)       # mm
BITOLAS_ESTRIBO = (6.3, 8.0, 10.0)                      # mm
S_FACE_MAX = 0.20                                       # m: entre eixos ao longo da altura (17.3.5.2.3, a da pele)
S_ESTRIBO_MIN = 0.10                                    # m: espaçamento mínimo prático dos estribos (hipótese D-781)
FOLGA_D = 0.02                                          # m: d = b − c − 0,02 (a do motor: Øt + Ø/2 estimados)


def area(n: int, phi_mm: float) -> float:
    """m²."""
    return n * math.pi * (phi_mm / 1000.0) ** 2 / 4.0


@dataclass(frozen=True)
class ArmaduraLongarina:
    linha: int
    z: float                      # m, profundidade da linha a partir do topo do terreno contido
    b: float                      # m, largura (perpendicular à cortina)
    h: float                      # m, altura
    c: float                      # m, cobrimento
    comprimento: float            # m, o do trecho
    Pd: float                     # kN, carga de cálculo de um tirante na longarina (Rd/m·s_t)
    Md: float                     # kN·m
    Vd: float                     # kN
    d: float                      # m
    As_nec: float                 # m² por face
    As_min: float                 # m² por face
    n_face: int                   # barras por face vertical (com as de canto)
    phi: float                    # mm
    Asw_nec: float                # m²/m
    Asw_min: float                # m²/m
    phi_t: float                  # mm
    s: float                      # m
    n_estribos: int

    @property
    def As_face(self) -> float:
        return area(self.n_face, self.phi)

    @property
    def n_barras(self) -> int:
        return 2 * self.n_face

    @property
    def massa_aco(self) -> float:
        """kg: longitudinais retas de cobrimento a cobrimento e estribos fechados com 2 ganchos de 10·Øt (aço 7850
        kg/m³, NBR 6118:2026, 8.3.2); a mesma convenção da viga de coroamento."""
        Ll = self.comprimento - 2.0 * self.c
        long = self.n_barras * area(1, self.phi) * Ll
        perim = 2.0 * ((self.b - 2.0 * self.c) + (self.h - 2.0 * self.c)) + 2.0 * 10.0 * self.phi_t / 1000.0
        est = self.n_estribos * area(1, self.phi_t) * perim
        return (long + est) * TI.GAMMA_ACO


def escolher_longitudinais(As: float, h: float, c: float, phi_t_mm: float) -> tuple[int, float]:
    melhor = None
    for phi in BITOLAS_LONGITUDINAIS:
        altura = h - 2.0 * c - 2.0 * phi_t_mm / 1000.0 - phi / 1000.0     # entre eixos das barras de canto
        n = max(2, math.ceil(As / area(1, phi) - 1e-9), math.ceil(altura / S_FACE_MAX - 1e-9) + 1)
        chave = (area(n, phi), n)
        if melhor is None or chave < melhor[0]:
            melhor = (chave, (n, phi))
    return melhor[1]


def escolher_estribo(Asw_s: float, s_max: float) -> tuple[float, float]:
    for phi_t in BITOLAS_ESTRIBO:
        s = math.floor(min(2.0 * area(1, phi_t) / Asw_s if Asw_s > 0 else s_max, s_max) * 100.0 + 1e-9) / 100.0
        if s >= S_ESTRIBO_MIN - 1e-9:
            return phi_t, s
    phi_t = BITOLAS_ESTRIBO[-1]
    return phi_t, math.floor(min(2.0 * area(1, phi_t) / Asw_s, s_max) * 100.0 + 1e-9) / 100.0


def cobrimento_junto_da_espiral(armadura_estaca: dict | None) -> float:
    """CA3D.3 (D-782, hipótese): o menor cobrimento da longarina para o estribo não cruzar a espiral da estaca. A
    longarina entra EMBUTIMENTO_LONGARINA na estaca (D-780), e a espiral fica a c_e da face da estaca: o eixo do ramo do
    estribo de dentro, a D/2 − EMB + c + Øt/2 do eixo da estaca, passa do eixo da espiral, a D/2 − c_e − Øe/2, pela
    soma dos raios envolventes (as nervuras, `colisao.barra3d.diametro_envolvente`, D-150):
    c ≥ EMB − c_e − Øe/2 − Øt/2 + (Øe,env + Øt,env)/2, com o maior Øt da lista (o estribo é escolhido depois),
    arredondado para cima ao centímetro. Sem a armadura da estaca, 0."""
    from estructo.colisao.barra3d import diametro_envolvente
    if not armadura_estaca or not armadura_estaca.get("espiral"):
        return 0.0
    ce = float(armadura_estaca["cobrimento"])
    phe = float(armadura_estaca["espiral"]["diameter"]) / 1000.0
    pht = max(BITOLAS_ESTRIBO) / 1000.0
    env = (diametro_envolvente(phe * 1000.0) + diametro_envolvente(pht * 1000.0)) / 2000.0
    c = TI.EMBUTIMENTO_LONGARINA - ce - phe / 2.0 - pht / 2.0 + env
    return math.ceil(round(c * 100.0, 6)) / 100.0


def armaduras(trecho, segmento) -> list[ArmaduraLongarina]:
    """Uma por linha de tirantes abaixo da viga de coroamento, com o Rd/m máximo das fases do motor."""
    a = trecho.analise or {}
    res = a.get("resumo") or {}
    m = segmento["materials"]
    linhas = segmento["cortina"].get("linhas_tirante") or ()
    z_arr = VG.z_arrasamento(segmento)
    s_est = float(res.get("s") or segmento["cortina"]["s"])
    n_arm = int(((a.get("geotecnia") or {}).get("geometria") or {}).get("n_armadas") or 2)
    n_vaos = max(n_arm - 1, 1)
    L = float(trecho.comprimento)
    saida = []
    for j, lin in enumerate(linhas):
        if float(lin["z"]) <= z_arr + 1e-3:
            continue                                     # na altura da viga: a própria viga de coroamento carrega
        Rds = [r["Rd_m"] for f in res.get("reacoes_fases") or () for r in f.get("reacoes") or ()
               if r.get("linha") == j + 1 and r.get("Rd_m") is not None]
        if not Rds:
            continue
        sec = TI.secao_longarina(lin, segmento)
        b, h, c = float(sec["b"]), float(sec["h"]), float(sec["c"])
        # CA3D.3 (D-782, decisão do Eng. Rodrigo de 11/12/2026): o estribo não cruza a espiral da estaca
        c = max(c, cobrimento_junto_da_espiral(getattr(trecho, "armadura", None)))
        Pd = max(abs(x) for x in Rds) * float(lin["s_t"])
        ef = TI.esforcos_longarina(Pd, float(lin["s_t"]), s_est, n_vaos)
        d = b - c - FOLGA_D
        fl = DM.flexao_simples(ef["M"], h, d, m["fck"], m["fyk"], m["gamma_c"], m["gamma_s"])
        if fl["As"] is None:
            raise ValueError(f"longarina da linha {j + 1}: momento acima do bloco comprimido; aumentar a seção")
        As_min, _rho = VG.armadura_minima_face(b, h, m["fck"], m["fyk"], m["gamma_c"], m["gamma_s"])
        fywk = min(m["fyk"], 500.0)
        rv = CC.resistencias(h, d, 0.0, m["fck"], fywk, m["gamma_c"], m["gamma_s"])
        Asw_nec = max(ef["V"] - rv["Vc"], 0.0) / (0.9 * d * fywk * 1000.0 / m["gamma_s"])     # 17.4.2.2, modelo I
        Asw_min, _ = VG.estribo_minimo(h, m["fck"], m["fyk"])
        s_max = min(0.6 * d, 0.30) if ef["V"] <= 0.67 * rv["VRd2"] else min(0.3 * d, 0.20)   # 18.3.3.2
        phi_t, s = escolher_estribo(max(Asw_nec, Asw_min), s_max)
        n_face, phi = escolher_longitudinais(max(fl["As"], As_min), h, c, phi_t)
        n_est = math.floor((L - 2.0 * c) / s + 1e-9) + 1
        saida.append(ArmaduraLongarina(j + 1, float(lin["z"]), b, h, c, L, Pd, ef["M"], ef["V"], d, fl["As"], As_min,
                                       n_face, phi, Asw_nec, Asw_min, phi_t, s, n_est))
    return saida


@dataclass(frozen=True)
class QuantidadeLinha:
    linha: int
    z: float
    n: int                        # tirantes no trecho
    espacamento: float            # m
    livre: float                  # m, de um tirante
    ancorado: float               # m, bulbo de um tirante
    comprimento: float            # m, de todos (livre + bulbo, sem a ponta de protensão)
    perfuracao: float             # m
    diametro_furo: float          # m
    A_s: float                    # mm² de aço de um tirante
    massa: float                  # kg de aço dos tirantes
    carater: str


def quantitativo_tirantes(trecho, segmento) -> list[QuantidadeLinha]:
    """O do motor (`tirantes.pecas_linhas`, item 8.47i): n = menor inteiro com L/n ≤ s_t, comprimento = livre + bulbo
    (a ponta de protensão depende do executor), aço pela área A_s com 7850 kg/m³."""
    pecas = TI.pecas_linhas(segmento, float(trecho.comprimento))
    linhas = segmento["cortina"].get("linhas_tirante") or ()
    return [QuantidadeLinha(p["linha"], p["z"], p["n"], p["espacamento"], p["L_l"], p["L_b"], p["comprimento"],
                            p["comprimento"], p["D_b"], p["A_s"], p["massa"],
                            str(linhas[p["linha"] - 1].get("carater", ""))) for p in pecas["linhas"]]
