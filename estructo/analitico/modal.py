"""S.10: análise modal da grelha do pavimento (pedido da frente de vigas para a verificação de vibração da NBR 6118:2023,
23.3; D-292). Sem Qt; kN, m, t, s.

- A combinação (S.4a) vira um caso único do snapshot, como na grelha não linear (`els_grelha`): as cargas de cada caso
  multiplicadas pelo fator da combinação. A massa vem dessas cargas, m = |Fz|/g, o peso (`nucleo.modos`).
- Rigidez (D-365, decisão do Eng. Rodrigo de 15/11/2026: "Use a inércia fissurada"): a vibração usa a rigidez
  fissurada de Branson (S.4c, `els_grelha.resolver`) na mesma combinação da massa: `modos_fissurados`. O
  `modos_da_combinacao` fica com a rigidez integral do conjunto, para comparação.
- A escolha da combinação (frequente, quase permanente) e o limite de frequência do 23.3 ficam com quem verifica a
  vibração (frente de vigas).
"""
from __future__ import annotations

from dataclasses import replace

from estructo.analitico import combinacoes as cm
from estructo.analitico import els_grelha as eg
from estructo.analitico import contrato as ct
from estructo.analitico.els_grelha import _caso_da_combinacao
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from estructo.normas import materiais_6118 as m6118


def modos_da_combinacao(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise, n_modos: int = 6, *,
                        agregado: str = m6118.AGREGADO_PADRAO,
                        denso_ate: int = nu.LIMITE_MODOS) -> ss.ResultadoModal:
    """Os `n_modos` modos de menor frequência da grelha com a massa das cargas da combinação `c`."""
    return ss.modos_snapshot(_caso_da_combinacao(snap, c, protensao=False), c.nome, n_modos, agregado=agregado,
                             denso_ate=denso_ate)


def modos_fissurados(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise, projeto, edificio,
                     armaduras: dict[str, eg.ArmaduraBarra] | None = None, n_modos: int = 6, *,
                     denso_ate: int = nu.LIMITE_MODOS) -> ss.ResultadoModal:
    """Os `n_modos` modos de menor frequência com a rigidez fissurada de Branson da combinação `c` (S.4c: armadura
    informada por barra, ou a taxa mínima dos critérios com aviso) e a massa das cargas da mesma combinação. Padrão da
    vibração (D-365). Os avisos da grelha não linear seguem no resultado."""
    nl = eg.resolver_pelo_criterio(snap, c, projeto, edificio, armaduras)
    r = ss.modos_snapshot(nl.snapshot, c.nome, n_modos, denso_ate=denso_ate)
    extras = tuple(ct.Diagnostico("aviso", a.split(":", 1)[0], a, "") for a in nl.avisos)
    return replace(r, avisos=tuple(r.avisos) + extras)


__all__ = ["modos_da_combinacao", "modos_fissurados"]
