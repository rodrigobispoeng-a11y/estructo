"""P.12c-escada: motor da escada lisa (lance reto armado como laje em uma direção). Sem Qt.

A escada lisa do modelo tem o arranjo por regra (P.6g1, D-352), sem esforços. Este motor faz o cálculo que a
calculadora isolada (Ferramentas › Calculadora › Escada) mostra e que o detalhamento poderá usar depois. Hipóteses
(D-891, a validar; as conservadoras marcadas):

1. esquema: laje biapoiada nas duas pontas do lance, vão ℓ em projeção horizontal entre os eixos dos apoios, sem
   patamar e sem continuidade (Pinheiro, Fundamentos do Concreto e Projeto de Edifícios, EESC-USP, 2010, cap. 17
   «Escadas», escada armada longitudinalmente; Carvalho e Pinheiro, Cálculo e Detalhamento de Estruturas Usuais de
   Concreto Armado, vol. 2, cap. de escadas);
2. cargas em projeção horizontal (kN/m²): peso próprio 25·hm, com hm = h/cos α + e/2 (espessura média com os degraus,
   `modelo.escadas.espessura_media`; mesma fonte), revestimento g2 e acidental q (NBR 6120:2019; o padrão 3,0 kN/m² é o
   de escadas com acesso público, CONSERVADOR para as de uso privativo, como no D-575);
3. ELU combinação normal, γg = γq = 1,4 (NBR 8681; NBR 6118:2023, 11.7.1): Md = pd·ℓ²/8; Vd = pd·ℓ/2 sem a redução por
   cos α (CONSERVADORA); a força normal da rampa fica fora (pequena, a favor da segurança na flexão simples);
4. flexão numa faixa de 1 m com a espessura h medida na perpendicular à rampa: d = h − c − φ/2, As pela flexão simples
   do motor das lajes (`lajes.dimensionamento.as_flexao`, NBR 6118 17.2), As,mín = ρmín·h (Tabela 19.1 e 17.3),
   s ≤ mín(2h; 20 cm) e φ ≤ h/8 (20.1); distribuição transversal ≥ 20 % da principal, ≥ 0,9 cm²/m e ≥ 0,5·ρmín·h,
   s ≤ 33 cm (Tabela 19.1 e 20.1), como a laje armada em uma direção;
5. cortante sem estribos: Vd ≤ VRd1 = τRd·k·(1,2 + 40ρ1)·bw·d (19.4.1), ρ1 com a principal adotada (toda ela chega ao
   apoio).

Unidades: m, kN, kN/m², MPa; As em cm²/m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.lajes import dimensionamento as dm

GAMA_F = 1.4                 # NBR 8681 (NBR 6118:2023, 11.7.1)
GAMA_CONCRETO = 25.0         # kN/m³, NBR 6120:2019 (concreto armado)


@dataclass
class DadosEscadaLisa:
    nome: str = "E1"
    vao: float = 3.0             # m, ℓ em projeção horizontal entre os eixos dos apoios
    largura: float = 1.20        # m
    h: float = 0.12              # m, na perpendicular à rampa
    espelho: float = 0.175       # m
    piso: float = 0.28           # m
    revestimento: float = 1.0    # kN/m², em projeção
    acidental: float = 3.0       # kN/m², em projeção (NBR 6120:2019; D-891 item 2)
    fck: float = 30.0            # MPa
    cobrimento: float = 0.025    # m (CAA II das lajes, NBR 6118 Tabela 7.2)
    fyk: float = 500.0

    def validar(self) -> None:
        for nome in ("vao", "largura", "h", "espelho", "piso", "fck", "cobrimento"):
            if not getattr(self, nome) > 0:
                raise ValueError(f"{nome} deve ser positivo")
        if self.revestimento < 0 or self.acidental < 0:
            raise ValueError("as cargas não podem ser negativas")
        if self.cobrimento >= self.h / 2:
            raise ValueError("o cobrimento precisa ser menor que h/2")


@dataclass
class ResultadoEscadaLisa:
    dados: DadosEscadaLisa
    alfa: float                  # rad
    hm: float                    # m, espessura média em projeção
    peso_proprio: float          # kN/m²
    carga: float                 # kN/m², característica total
    md: float                    # kN·m/m
    vd: float                    # kN/m
    principal: dm.Camada
    distribuicao: dm.Camada
    vrd1: float                  # kN/m
    reacao: float                # kN/m de largura em cada apoio, característica (p·ℓ/2)
    avisos: list = field(default_factory=list)

    @property
    def cortante_ok(self) -> bool:
        return self.vd <= self.vrd1 + 1e-9

    @property
    def ok(self) -> bool:
        return self.principal.ok and self.distribuicao.ok and self.cortante_ok and not self.principal.avisos


def calcular(d: DadosEscadaLisa) -> ResultadoEscadaLisa:
    """ValueError com o motivo (dado inválido ou Md que não cabe com armadura simples)."""
    d.validar()
    alfa = math.atan2(d.espelho, d.piso)
    hm = d.h / math.cos(alfa) + d.espelho / 2                         # D-891 item 2
    pp = GAMA_CONCRETO * hm
    p = pp + d.revestimento + d.acidental
    md = GAMA_F * p * d.vao ** 2 / 8                                   # item 3
    vd = GAMA_F * p * d.vao / 2
    par = dm.ParametrosLaje(fck=d.fck, cobrimento=d.cobrimento, fyk=d.fyk)
    ac = d.h * 1e4                                                     # cm² por metro
    rho = dm.rho_min_tabela(d.fck)
    phi_max = d.h * 1000 / 8                                           # mm (20.1)
    phi = min(par.bitolas)
    for _ in range(3):                                                 # d com a bitola adotada (item 4)
        dd = d.h - d.cobrimento - phi / 2000
        try:
            pr = dm._camada(dm.PRINCIPAL, "longitudinal", dm.INFERIOR, md, d.h, dd, rho * ac,
                            "Tabela 19.1: ρs ≥ ρmín", min(2 * d.h, 0.20), phi_max, par)
        except ValueError as erro:          # o motor de flexão recusa a seção (armadura dupla, x/d além do limite)
            raise ValueError(f"Md = {md:.2f} kN·m/m não cabe no lance de h = {d.h * 100:g} cm com armadura simples "
                             f"({erro}); aumentar h") from erro
        if pr.bitola == phi:
            break
        phi = pr.bitola
    as_dist = max(0.2 * pr.as_efetiva, 0.9, 0.5 * rho * ac)
    di = dm._camada(dm.SECUNDARIA, "transversal", dm.INFERIOR, 0.0, d.h, dd - phi / 2000, as_dist,
                    "Tabela 19.1: ≥ 20 % da principal, ≥ 0,9 cm²/m e ρs ≥ 0,5·ρmín", 0.33, phi_max, par)
    from estructo.lajes.trelicada import vrd1
    v1 = vrd1(1.0, dd, pr.as_efetiva, d.fck)
    r = ResultadoEscadaLisa(d, alfa, hm, pp, p, md, vd, pr, di, v1, p * d.vao / 2)
    r.avisos += [f"{c.papel}: {a}" for c in (pr, di) for a in c.avisos]
    if not r.cortante_ok:
        r.avisos.append(f"Vd = {vd:.2f} kN/m > VRd1 = {v1:.2f} kN/m (19.4.1): aumentar h")
    return r
