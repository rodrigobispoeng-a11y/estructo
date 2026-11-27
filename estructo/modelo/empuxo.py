"""Dados de solo e empuxo do edifício (P.6c7; D-270 e D-193). Sem Qt e sem cálculo de empuxo (P.6c8).

Decisões do Eng. Rodrigo (D-270, D-193): o empuxo de terra é um caso de carga permanente próprio e a sobrecarga no
aterro é um caso variável próprio; os dois são definidos no editor do edifício, como o vento, e a frente de Análise
monta os casos (S.7c). Cada muro (`estructo.modelo.muros.Muro`) pode sobrepor qualquer campo; `empuxo_efetivo` em
`muros` resolve a herança.

Campos e unidades (ADR-0001: ângulos internos em rad; a tela mostra em graus):
- `metodo`: "Rankine" ou "Coulomb" (o empuxo ativo; o MuroCalc oferece os dois, `murocalc/project.py`, `METHODS`);
- `gama` (kN/m³): peso específico natural do aterro; `gama_sat` (kN/m³): saturado, usado abaixo do nível d'água;
  None = o do critério `muros_gama_sat` (P.6c7c), resolvido por `gama_sat_do_criterio` e `muros.empuxo_efetivo`;
- `phi` (rad): ângulo de atrito efetivo φ' do aterro; `coesao` (kPa): coesão efetiva c';
- `delta` (rad): atrito muro-solo, usado só no Coulomb;
- `sobrecarga` (kPa): q uniforme no aterro (caso variável próprio);
- `nivel_agua` (m): cota absoluta do nível d'água no aterro, no referencial das cotas dos pavimentos; None = sem água.

Padrões: os do MuroCalc (só leitura, `/home/user/murocalc`), para o muro sair com os mesmos números do app:
- método Rankine: `project.new_criteria` (`method='Rankine'`);
- γ = 1,90 tf/m³ = 18,63 kN/m³: `project.GAMMA_SOLO_PADRAO` (pedido do Eng. Rodrigo de 05/11/2026 no MuroCalc; o
  `new_segment` do app guarda 18 kN/m³ só como base dos oráculos dos testes dele); 1 tf = 9,80665 kN (ADR-0001);
- φ' = 30°, c' = 0, δ = 20° (≈ 2/3 φ'), q = 10 kPa, sem nível d'água: `project.new_segment` ("solo arenoso", valores
  de demonstração do app, não laudo);
- γsat: o MuroCalc não tem padrão (γsat só é exigido com NA). Decisão do Eng. Rodrigo de 13/11/2026 (D-271): adotar
  20 kN/m³ (a maior faixa de γsat da areia medianamente compacta de Godoy, 1972, apud Cintra, Aoki & Albiero, 2011,
  a tabela que o MuroCalc usa, `correlacoes.GAMA_AREIA`), como critério configurável `muros_gama_sat` (P.6c7c): o
  campo vazio (None) no edifício e no muro vale o critério, no escopo do escritório, do edifício ou do muro. Valor
  gravado no arquivo continua valor do usuário. Só entra no cálculo com nível d'água informado.

Faixas físicas (`validar_empuxo`): γ > 0; γsat ≥ γ (com o γsat resolvido quando vazio); 0 ≤ φ' < 50° e, com φ' = 0, c' > 0 (as faixas do `project.validate` do MuroCalc,
linhas 1492–1496, para o motor do P.6c8 aceitar o mesmo); c' ≥ 0; 0 ≤ δ ≤ φ' (Coulomb: o atrito muro-solo
não passa do atrito interno do solo; o MuroCalc recusa o mesmo, `project.validate`); q ≥ 0; NA finito ou None.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, fields

from estructo.unidades import KN_POR_TF

METODOS_EMPUXO = ("Rankine", "Coulomb")
GAMA_PADRAO = 1.90 * KN_POR_TF          # kN/m³: 1,90 tf/m³, `murocalc.project.GAMMA_SOLO_PADRAO`
PHI_PADRAO = math.radians(30.0)         # `murocalc.project.new_segment`: φ' = 30°
DELTA_PADRAO = math.radians(20.0)       # `murocalc.project.new_segment`: δ = 20° (≈ 2/3 φ')
SOBRECARGA_PADRAO = 20.0                # kPa: D-450 (Eng. Rodrigo, 21/11/2026); o MuroCalc usa 10 kPa
PHI_MAXIMO = math.radians(50.0)         # exclusive: a faixa do `project.validate` do MuroCalc (0 ≤ φ' < 50°)
TOL_ANGULO = 1e-9                       # rad: δ = φ' digitados iguais em graus


@dataclass
class Empuxo:
    metodo: str = METODOS_EMPUXO[0]
    gama: float = GAMA_PADRAO               # kN/m³
    gama_sat: float | None = None           # kN/m³; None = critério `muros_gama_sat` (P.6c7c, D-271)
    phi: float = PHI_PADRAO                 # rad (φ' efetivo)
    coesao: float = 0.0                     # kPa (c' efetivo)
    delta: float = DELTA_PADRAO             # rad (atrito muro-solo; só no Coulomb)
    sobrecarga: float = SOBRECARGA_PADRAO   # kPa (q no aterro; caso variável próprio)
    nivel_agua: float | None = None         # m, cota absoluta do NA; None = sem água


CAMPOS_EMPUXO = tuple(f.name for f in fields(Empuxo))
ROTULOS_EMPUXO = {"metodo": "método do empuxo", "gama": "γ", "gama_sat": "γsat", "phi": "φ'", "coesao": "c'",
                  "delta": "δ", "sobrecarga": "sobrecarga q", "nivel_agua": "nível d'água"}


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def erros_faixas(valores: dict, base: str = "empuxo") -> list[tuple[str, str]]:
    """Faixas físicas de cada campo presente em `valores` (só os informados: serve à sobreposição do muro, em que None
    é herança). As relações γsat ≥ γ e δ ≤ φ' só são conferidas com os dois lados presentes e válidos."""
    erros: list[tuple[str, str]] = []
    ok: dict[str, float] = {}

    def campo(nome: str, valido, mensagem: str) -> None:
        if nome not in valores:
            return
        v = valores[nome]
        if _numero(v) and valido(v):
            ok[nome] = v
        else:
            erros.append((f"{base}.{nome}", mensagem))

    if "metodo" in valores and valores["metodo"] not in METODOS_EMPUXO:
        erros.append((f"{base}.metodo", "método do empuxo deve ser Rankine ou Coulomb."))
    campo("gama", lambda v: v > 0, "γ deve ser positivo (kN/m³).")
    campo("gama_sat", lambda v: v > 0, "γsat deve ser positivo (kN/m³).")
    campo("phi", lambda v: 0.0 <= v < PHI_MAXIMO, "φ' deve estar entre 0° e 50° (exclusive).")
    campo("coesao", lambda v: v >= 0, "c' deve ser de 0 para cima (kPa).")
    campo("delta", lambda v: v >= 0, "δ deve ser de 0 para cima.")
    campo("sobrecarga", lambda v: v >= 0, "a sobrecarga q deve ser de 0 para cima (kPa).")
    if "nivel_agua" in valores and valores["nivel_agua"] is not None and not _numero(valores["nivel_agua"]):
        erros.append((f"{base}.nivel_agua", "nível d'água deve ser uma cota (m) ou vazio (sem água)."))
    if "phi" in ok and "coesao" in ok and ok["phi"] <= 0.0 and ok["coesao"] <= 0.0:
        erros.append((f"{base}.coesao", "solo sem atrito (φ' = 0) precisa de coesão c' positiva."))
    if "gama" in ok and "gama_sat" in ok and ok["gama_sat"] < ok["gama"]:
        erros.append((f"{base}.gama_sat", "γsat deve ser maior ou igual a γ."))
    if "phi" in ok and "delta" in ok and ok["delta"] > ok["phi"] + TOL_ANGULO:
        erros.append((f"{base}.delta", "δ (atrito muro-solo) não pode passar de φ'."))
    return erros


CRITERIO_GAMA_SAT = "muros_gama_sat"
CRITERIO_SOBRECARGA_MINIMA = "muros_sobrecarga_minima"


def sobrecarga_minima(projeto=None, edificio=None, elemento: str | None = None) -> float:
    """q mínimo (kPa) do critério `muros_sobrecarga_minima` (D-450); sem projeto, o padrão do catálogo (20 kPa)."""
    from estructo import criterios as cr
    if projeto is None:
        return float(cr.POR_CHAVE[CRITERIO_SOBRECARGA_MINIMA].padrao)
    norma = getattr(edificio, "norma", None) or getattr(projeto, "norma", "")
    return float(cr.valor_efetivo(CRITERIO_SOBRECARGA_MINIMA, getattr(projeto, "criterios", []), norma,
                                  edificio=getattr(edificio, "id", None), elemento=elemento).valor)


def gama_sat_do_criterio(projeto=None, edificio=None, elemento: str | None = None) -> float:
    """γsat (kN/m³) do critério `muros_gama_sat` (P.6c7c, D-271) no ponto (edifício, muro); sem projeto, o padrão do
    catálogo."""
    from estructo import criterios as cr
    if projeto is None:
        return float(cr.POR_CHAVE[CRITERIO_GAMA_SAT].padrao)
    norma = getattr(edificio, "norma", None) or getattr(projeto, "norma", "")
    return float(cr.valor_efetivo(CRITERIO_GAMA_SAT, getattr(projeto, "criterios", []), norma,
                                  edificio=getattr(edificio, "id", None), elemento=elemento).valor)


def validar_empuxo(e: Empuxo, base: str = "empuxo", gama_sat: float | None = None) -> list[tuple[str, str]]:
    """(caminho, mensagem) de cada problema, no estilo de `validar_vento`; o caminho começa por `base`.

    γsat vazio (None) é aceito: vale o critério; a relação γsat ≥ γ usa `gama_sat` (o valor resolvido pelo chamador)
    ou, sem ele, o padrão do catálogo."""
    if not isinstance(e, Empuxo):
        return [(base, "dados de empuxo inválidos.")]
    valores = {c: getattr(e, c) for c in CAMPOS_EMPUXO}
    if valores["gama_sat"] is None:
        valores["gama_sat"] = gama_sat if gama_sat is not None else gama_sat_do_criterio()
    return erros_faixas(valores, base)
