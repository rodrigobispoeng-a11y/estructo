"""S.10: análise modal da grelha do pavimento (pedido da frente de vigas para a verificação de vibração da NBR 6118:2023,
23.3; D-292). Sem Qt; kN, m, t, s.

- A combinação (S.4a) vira um caso único do snapshot, como na grelha não linear (`els_grelha`): as cargas de cada caso
  multiplicadas pelo fator da combinação. A massa vem dessas cargas, m = |Fz|/g, o peso (`nucleo.modos`).
- Rigidez: a do conjunto dos casos da combinação. Para os modos com a rigidez fissurada de Branson (S.4c), chame
  `snapshot.modos_snapshot(resultado.snapshot, combinacao.nome, n)` com o snapshot devolvido por `els_grelha.resolver`.
- A escolha da combinação (frequente, quase permanente) e o limite de frequência do 23.3 ficam com quem verifica a
  vibração (frente de vigas).
"""
from __future__ import annotations

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico.els_grelha import _caso_da_combinacao
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss
from estructo.normas import materiais_6118 as m6118


def modos_da_combinacao(snap: ct.AnalysisSnapshot, c: cm.CombinacaoAnalise, n_modos: int = 6, *,
                        agregado: str = m6118.AGREGADO_PADRAO,
                        denso_ate: int = nu.LIMITE_MODOS) -> ss.ResultadoModal:
    """Os `n_modos` modos de menor frequência da grelha com a massa das cargas da combinação `c`."""
    return ss.modos_snapshot(_caso_da_combinacao(snap, c), c.nome, n_modos, agregado=agregado, denso_ate=denso_ate)


__all__ = ["modos_da_combinacao"]
