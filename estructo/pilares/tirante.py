"""Fatia 7 de pilares: pilar tracionado (tirante). Sem Qt. Unidades: kN, m na seção; cm nas ancoragens e espaçamentos;
MPa nas tensões; mm nas bitolas.

Pedido do Eng. Rodrigo (20/11/2026), com a figura de Sussekind (Curso de concreto, v. 1, 1979, CEB-78): o tirante
segue o detalhamento dos pilares, com estes cuidados (hipóteses marcadas na D-426):

- identificação: tirante é o elemento linear de tração predominante (NBR 6118:2023, 14.4.1.3): o pilar com o trabalho
  «Só tração (tirante)» no modelo, ou o pilar dimensionado com N ≤ 0 (tração; N > 0 é compressão, `contrato`) em todas
  as estações de todas as combinações de ELU, com alguma tração;
- ancoragem no topo: as barras sobem até o topo da viga de cima menos o cobrimento e dobram a 90° na horizontal, com a
  perna = ℓb,nec da 9.4.2.5 em MÁ aderência (η2 = 0,7, 9.3.1: região de má aderência, pedido do Eng. Rodrigo), com
  As,calc/As,ef = 1 e α = 1 (a perna reta depois da dobra, sem a redução do gancho: CONSERVADOR), de 5 em 5 cm para
  cima. O trecho vertical dentro da viga leva a carga até o banzo comprimido e não conta como ancoragem (figura de
  Sussekind: ℓb na perna horizontal);
- no pé: as barras descem até o fundo da viga sustentada menos o cobrimento e dobram a 90° com a perna = ℓb,nec em BOA
  aderência (barras junto à face inferior, 9.3.1), α = 1, de 5 em 5 cm para cima. Sem viga embaixo, sem dobra no pé e
  com pendência;
- emendas: evitadas (o arranque sobe junto com as barras do primeiro lance); quando há mais de um lance, o traspasse é
  o da tração da 9.5.2.2 com α0t = 2,0 (Tabela 9.4), nunca os 40φ do escritório, e com os estribos de costura da
  9.5.2.4 (a NBR 6118, 9.5.2, pede cuidado especial na armadura de costura dos tirantes): é o traspasse «majorado»;
- fissuração (17.3.3.3, Tabela 17.2, sem armadura ativa): a tensão no aço em serviço σs (estádio II: o concreto
  tracionado não colabora, σs = Nk/As) limita a bitola (φ ≤ φmáx) e o espaçamento entre eixos das barras (s ≤ smáx),
  pela linha da tabela com σs igual ou logo acima (CONSERVADOR, sem interpolar); σs > 400 MPa não atende. Nk: a maior
  tração das combinações frequentes de ELS, quando há; sem elas, a maior tração de ELU dividida por γf = 1,4
  (CONSERVADOR: a combinação frequente tem tração menor que a característica);
- espaçamento entre eixos ≤ 15φ (figura de Sussekind, CEB-78; é também o limite da área de envolvimento de 7,5φ em
  volta de cada barra, 17.3.3.2).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.concreto import ancoragem as anc

TRABALHO_TIRANTE = "Só tração (tirante)"     # `modelo.elementos.TRABALHO_PILAR`
GAMA_F = 1.4                                 # 11.7.1: sem a combinação de serviço, Nk = Nd / γf (CONSERVADOR)
PASSO_CM = 5
N_PHI_ESPACAMENTO = 15                       # Sussekind (CEB-78) e 17.3.3.2 (7,5φ de cada lado)
# Tabela 17.2 da NBR 6118:2023 (concreto sem armadura ativa): σs (MPa) → φmáx (mm), smáx (cm); None = sem valor
TABELA_17_2 = ((160.0, 32.0, 30.0), (200.0, 25.0, 25.0), (240.0, 20.0, 20.0), (280.0, 16.0, 15.0),
               (320.0, 12.5, 10.0), (360.0, 10.0, 5.0), (400.0, 8.0, None))


def eh_tirante(trabalho: str, normais_elu=()) -> bool:
    """Tirante pelo trabalho do pilar ou pelos esforços (cabeçalho): N ≤ 0 em todas as estações e combinações de ELU,
    com alguma tração (N < 0)."""
    if trabalho == TRABALHO_TIRANTE:
        return True
    ns = list(normais_elu)
    return bool(ns) and all(n <= 1e-9 for n in ns) and any(n < -1e-9 for n in ns)


def ancoragem_cm(fck: float, phi_mm: float, aco: str = "CA-50", boa_aderencia: bool = True) -> int:
    """Perna horizontal da dobra (cabeçalho): ℓb,nec (9.4.2.5, As,calc/As,ef = 1, α = 1), de 5 em 5 cm para cima."""
    cm = anc.lb_nec(fck, phi_mm, 1.0, 1.0, aco, boa_aderencia) / 10.0
    return math.ceil(cm / PASSO_CM - 1e-9) * PASSO_CM


def linha_tabela_17_2(sigma_s: float):
    """(σs da linha, φmáx, smáx) da Tabela 17.2 com σs da linha ≥ σs (CONSERVADOR); None acima de 400 MPa."""
    return next((linha for linha in TABELA_17_2 if sigma_s <= linha[0] + 1e-9), None)


def espacamento_entre_eixos_cm(b: float, h: float, nx: int, ny: int, cobrimento: float, estribo_mm: float,
                               bitola_mm: float) -> float:
    """Maior distância entre eixos de barras vizinhas na face (cm): barras tangentes por dentro do estribo, os cantos
    a c + φt + φ/2 da face e as intermediárias igualmente espaçadas (`arranjos.ArranjoRetangular`)."""
    recuo = cobrimento + (estribo_mm + bitola_mm / 2.0) / 1000.0
    vaos = [(lado - 2.0 * recuo) / (n - 1) for lado, n in ((b, nx), (h, ny)) if n >= 2]
    return max(vaos) * 100.0


@dataclass(frozen=True)
class FissuracaoTirante:
    """Controle da fissuração sem a abertura calculada (17.3.3.3) e o espaçamento de 15φ."""
    n_k: float                 # kN, tração de serviço
    origem_nk: str             # «ELS-FREQ» ou «ELU / 1,4»
    area_cm2: float
    sigma_s: float             # MPa
    bitola_mm: float
    espacamento_cm: float
    phi_max: float | None
    s_max: float | None
    s_15phi: float

    @property
    def bitola_ok(self) -> bool:
        return self.phi_max is not None and self.bitola_mm <= self.phi_max + 1e-9

    @property
    def espacamento_ok(self) -> bool:
        return self.s_max is not None and self.espacamento_cm <= self.s_max + 1e-9

    @property
    def quinze_phi_ok(self) -> bool:
        return self.espacamento_cm <= self.s_15phi + 1e-9

    @property
    def ok(self) -> bool:
        return self.bitola_ok and self.espacamento_ok and self.quinze_phi_ok

    def pendencias(self, nivel: str) -> list[str]:
        """Textos das verificações que não passam, para a Central de avisos."""
        out = []
        base = f"tirante, lance {nivel}: σs = {self.sigma_s:.0f} MPa ({self.origem_nk})"
        if self.phi_max is None:
            out.append(f"{base} > 400 MPa: fora da Tabela 17.2 (17.3.3.3); aumentar a armadura")
        else:
            if not self.bitola_ok:
                out.append(f"{base}: φ{self.bitola_mm:g} > φmáx = {self.phi_max:g} mm (17.3.3.3, Tabela 17.2)")
            if not self.espacamento_ok:
                smax = "sem valor" if self.s_max is None else f"{self.s_max:g} cm"
                out.append(f"{base}: espaçamento {self.espacamento_cm:.1f} cm > smáx = {smax} (17.3.3.3, "
                           "Tabela 17.2)")
        if not self.quinze_phi_ok:
            out.append(f"tirante, lance {nivel}: espaçamento {self.espacamento_cm:.1f} cm > 15φ = "
                       f"{self.s_15phi:.1f} cm (Sussekind/CEB-78; 17.3.3.2)")
        return out


def fissuracao_tirante(n_k: float, n_barras: int, bitola_mm: float, espacamento_cm: float,
                       origem_nk: str = "ELS-FREQ") -> FissuracaoTirante:
    """σs = Nk/As (estádio II, tração pura) e as verificações da Tabela 17.2 e dos 15φ. `n_k` em kN (positivo)."""
    area = n_barras * math.pi * (bitola_mm / 20.0) ** 2              # cm²
    sigma = abs(n_k) / area * 10.0                                   # kN/cm² → MPa
    linha = linha_tabela_17_2(sigma)
    phi_max, s_max = (linha[1], linha[2]) if linha is not None else (None, None)
    return FissuracaoTirante(abs(n_k), origem_nk, area, sigma, bitola_mm, espacamento_cm, phi_max, s_max,
                             N_PHI_ESPACAMENTO * bitola_mm / 10.0)


def tracao_de_servico(esforcos, pilar_id: str, cota_base: float, cota_topo: float,
                      gama_f: float = GAMA_F) -> tuple[float, str] | None:
    """(Nk em kN, origem) do lance entre as cotas (m): a maior tração das combinações ELS-FREQ; sem elas, a maior
    tração de ELU / γf (cabeçalho; critério `pilares_tirante_gama_f`, padrão 1,4). None sem tração."""
    do_lance = [e for e in esforcos if e.pilar == pilar_id and cota_base - 1e-6 <= e.cota <= cota_topo + 1e-6]
    freq = [-e.N for e in do_lance if e.estado_limite == "ELS-FREQ" and e.N < 0.0]
    if freq:
        return max(freq), "ELS-FREQ"
    elu = [-e.N for e in do_lance if e.estado_limite == "ELU" and e.N < 0.0]
    if elu:
        return max(elu) / gama_f, f"ELU / {gama_f:g}".replace(".", ",")
    return None
