"""L.6d (NL.4, frente «Flechas por grelha não linear», 28/11/2026): flecha diferida das lajes no tempo com a armadura
real. Sem Qt; m.

NBR 6118:2023, 17.3.2.1.2: a flecha diferida é a imediata vezes αf = Δξ/(1 + 50·ρ′), com Δξ = ξ(t) − ξ(t0),
ξ(t ≥ 70 meses) = 2 e ξ(t) = 0,68·0,996^t·t^0,32 para t < 70 meses (Tabela 17.1; `vigas.els.xi`), e ρ′ = As′/(b·d) a
taxa da armadura comprimida. Total: at = ai·(1 + αf).

- ρ′ num nó da grelha (laje): nas barras de laje da direção indicada que chegam ao nó, a área de cima (`ArmaduraBarra`
  de `lajes.armadura_grelha`) sobre a largura tributária vezes d = h − c da armadura de baixo (o positivo: a face
  comprimida é a de cima); vale a MENOR das barras (hipótese conservadora da D-822: menos As′, maior αf). Barra sem
  armadura informada: ρ′ = 0.
- Idade t0 da carga de longa duração: critério `flecha_idade_t0` (meses). Zero = sem a idade: ξ(t0) = 0, Δξ = 2
  (hipótese conservadora, como as vigas na D-290).
"""
from __future__ import annotations

from estructo.lajes import armadura_grelha as ag
from estructo.vigas import els


def alfa_f(rho_linha: float, t0_meses: float | None) -> float:
    """αf = Δξ/(1 + 50·ρ′) (17.3.2.1.2), t até 70 meses ou mais (ξ = 2); `t0_meses` nulo ou zero: ξ(t0) = 0."""
    if rho_linha < 0:
        raise ValueError("ρ′ não pode ser negativo")
    if t0_meses is not None and not 0.0 <= t0_meses < els.T_FINAL:
        raise ValueError("a idade t0 da carga de longa duração deve ficar entre 0 e 70 meses")
    x0 = els.xi(t0_meses) if t0_meses else 0.0
    return (2.0 - x0) / (1.0 + 50.0 * rho_linha)


def rho_linha_no_no(snapshot, armaduras: dict, no_id: str, direcao: str) -> float:
    """ρ′ no nó `no_id` (ver o cabeçalho). `armaduras`: barra → `els_grelha.ArmaduraBarra`."""
    secoes = {s.id: s for s in snapshot.secoes}
    taxas = []
    for b in snapshot.barras:
        if b.tipo != "grelha_laje" or no_id not in (b.no_i, b.no_j) or ag._direcao(b) != direcao:
            continue
        a = armaduras.get(b.id)
        largura = float(b.largura_tributaria or 0.0)
        if a is None or largura <= 0:
            taxas.append(0.0)
            continue
        h = dict(secoes[b.secao_id].dimensoes).get("h", 0.0)
        d = h - a.c_inf
        taxas.append(a.as_sup / (largura * d) if d > 0 else 0.0)
    return min(taxas) if taxas else 0.0


def flecha_total(imediata: float, rho_linha: float, t0_meses: float | None) -> tuple[float, float]:
    """(αf, flecha total ai·(1 + αf)) (17.3.2.1.2)."""
    af = alfa_f(rho_linha, t0_meses)
    return af, imediata * (1.0 + af)


def coeficiente_fluencia(umidade: float, espessura_ficticia_cm: float, t0_dias: float) -> float:
    """L.6e (NL.5, D-823): φ(t∞, t0) da Tabela 8.2 da NBR 6118:2023 (8.2.11), pela interpolação do VigaCalc
    (`protensao_calculo.fluencia_retracao`: linear em U, em 2Ac/u de 20 a 60 cm e em t0 de 5 a 60 dias).
    Fora da tabela (hipóteses da D-823): 2Ac/u abaixo de 20 cm (lajes finas: 2Ac/u = h com as duas faces expostas)
    EXTRAPOLA a reta de 20 a 60 cm (φ cresce quando a peça afina; parar em 20 cm daria φ menor, contra a segurança);
    acima de 60 cm e t0 acima de 60 dias usam a borda (φ maior, a favor); t0 abaixo de 5 dias usa 5 dias e avisa quem
    chama (sem a idade, o padrão é 5 dias, a borda conservadora da tabela)."""
    from estructo.protensao.vigacalc import protensao_calculo as pc
    if espessura_ficticia_cm >= 20.0:
        return pc.fluencia_retracao(umidade, espessura_ficticia_cm, t0_dias)[0]
    f20 = pc.fluencia_retracao(umidade, 20.0, t0_dias)[0]
    f60 = pc.fluencia_retracao(umidade, 60.0, t0_dias)[0]
    return f20 + (f20 - f60) * (20.0 - espessura_ficticia_cm) / 40.0


__all__ = ["alfa_f", "rho_linha_no_no", "flecha_total", "coeficiente_fluencia"]
