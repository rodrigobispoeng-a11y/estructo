"""FR.9a (procedimento França 9505, D-1244): sugestão de pré-dimensionamento da estronca em cada laje que trava a
cortina de estacas integrada. Sem Qt; kN, m.

O 9505 estuda a laje do subsolo que escora a cortina e dá uma tabela de pré-dimensionamento pela força que a cortina
põe na laje, por metro de cortina («empuxo», em tf/m):
- até 35 tf/m: estronca 50×25 cm;
- até 40 tf/m: viga horizontal (VH) 25×25 cm com viga de ligação (VL) 25×25 cm;
- acima: fora da tabela, a estronca é dimensionada caso a caso.

Leitura adotada (D-1244, hipóteses do engenheiro na falta do original): a força por metro é a reação
característica da laje na fase final da cortina travada (`resumo.fases[final].reacoes[*].Rk_m` do motor do MuroCalc,
empuxo em repouso com a sobrecarga do terreno contido, D-684), a MESMA que vai ao pórtico (`analitico.cortina_portico`,
D-685); a faixa de 35 a 40 tf/m leva a VH com a VL. É só sugestão de pré-dimensionamento na tela do cálculo da
cortina: não muda o modelo, o pórtico, a armadura nem a prancha. Limites e seções nos critérios «Cortinas de estacas».
Conversão: 1 tf = 9,80665 kN (`unidades.KN_POR_TF`).
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo import unidades as un

FONTE = "procedimento França 9505 (pré-dimensionamento; D-1244)"
ESTRONCA, VH_VL, ACIMA = "estronca", "vh_vl", "acima"
TOL_LIMITE = 1e-9               # relativa: o limite em tf/m convertido a kN/m entra na faixa de baixo
TOL_Z = 1e-3                     # m: a cota do apoio no motor × a profundidade da laje (`lajes_da_cortina`)
LIMITE_ESTRONCA_PADRAO = 35.0 * un.KN_POR_TF        # kN/m (35 tf/m)
LIMITE_VH_PADRAO = 40.0 * un.KN_POR_TF              # kN/m (40 tf/m)


@dataclass(frozen=True)
class Limites:
    estronca: float = LIMITE_ESTRONCA_PADRAO     # kN/m: até aqui, a estronca
    vh: float = LIMITE_VH_PADRAO                 # kN/m: até aqui, VH + VL
    secao_estronca: str = "50×25"
    secao_vh: str = "25×25"
    secao_vl: str = "25×25"


@dataclass(frozen=True)
class SugestaoEstronca:
    trecho: str
    laje: str                    # nome do pavimento da laje
    z: float                     # m, profundidade a partir do topo do terreno contido
    rk_m: float                  # kN/m, reação característica por metro de cortina
    faixa: str                   # ESTRONCA, VH_VL ou ACIMA
    texto: str                   # «estronca 50×25 cm»

    @property
    def tracao(self) -> bool:
        """Reação negativa: a laje puxa a cortina (tração na estronca); a tabela entra com o valor absoluto."""
        return self.rk_m < 0.0

    @property
    def fora_da_tabela(self) -> bool:
        return self.faixa == ACIMA


def classificar(rk_m: float, limites: Limites = Limites()) -> str:
    """A faixa da tabela do 9505 para a força por metro `rk_m` (kN/m); os limites entram na faixa de baixo (≤). Com o
    limite da VH abaixo do da estronca (critérios incoerentes), a faixa da VH some: estronca ou fora da tabela, e a tela
    não cai por uma sugestão."""
    r = abs(float(rk_m))
    if r <= limites.estronca * (1 + TOL_LIMITE):
        return ESTRONCA
    if r <= max(limites.vh, limites.estronca) * (1 + TOL_LIMITE):     # VH abaixo da estronca: a faixa some
        return VH_VL
    return ACIMA


def texto_da_faixa(faixa: str, limites: Limites = Limites()) -> str:
    if faixa == ESTRONCA:
        return f"estronca {limites.secao_estronca} cm"
    if faixa == VH_VL:
        return f"viga horizontal (VH) {limites.secao_vh} cm + viga de ligação (VL) {limites.secao_vl} cm"
    return "acima da tabela do 9505: dimensionar a estronca caso a caso"


def limites_do_projeto(projeto, edificio, cortina) -> Limites:
    """Os limites e as seções dos critérios «Cortinas de estacas» (escopo do edifício e da cortina)."""
    from estructo.criterios import valor_efetivo
    crit = getattr(projeto, "criterios", None) or []

    def v(chave):
        return valor_efetivo(chave, crit, edificio.norma, edificio=edificio.id, elemento=cortina.id).valor
    return Limites(float(v("cortinas_estronca_limite")), float(v("cortinas_vh_limite")),
                   str(v("cortinas_estronca_secao")), str(v("cortinas_vh_secao")), str(v("cortinas_vl_secao")))


def _fase_final(analise: dict):
    fases = (analise.get("resumo") or {}).get("fases") or []
    finais = [f for f in fases if f.get("final")]
    return finais[-1] if finais else None


def sugestoes(edificio, cortina, resultado, projeto=None, limites: Limites | None = None) -> list[SugestaoEstronca]:
    """Uma sugestão por trecho do `resultado` (`dimensionamento.ResultadoCortina`) e laje da fase final; [] quando a
    cortina não é travada por lajes ou o cálculo falhou. Reação sem equilíbrio (Rk_m None) fica de fora."""
    from estructo.fundacoes.cortinas import dimensionamento as dc
    if resultado is None or resultado.erro is not None:
        return []
    try:
        lajes = dc.lajes_da_cortina(edificio, cortina)
    except ValueError:
        return []
    if not lajes:
        return []
    lim = limites if limites is not None else limites_do_projeto(projeto, edificio, cortina)
    saida = []
    for t in resultado.trechos:
        fase = _fase_final(t.analise if isinstance(t.analise, dict) else {})
        for r in (fase or {}).get("reacoes") or ():
            if r.get("tipo") != "laje" or r.get("Rk_m") is None:
                continue
            z = float(r["cota"])
            nome = next((n for n, zl in lajes if abs(zl - z) <= TOL_Z), f"z = {un.formatar_numero(z, 2)} m")
            rk = float(r["Rk_m"])
            faixa = classificar(rk, lim)
            saida.append(SugestaoEstronca(t.nome, nome, z, rk, faixa, texto_da_faixa(faixa, lim)))
    return saida
