"""A torção do pórtico nas seções abertas sem conta de torção, como o I de mesas diferentes, e na terça contínua (D-4140): quando ela pesa, a peça ganha um aviso. As outras seções têm a
torção na verificação (D-4240). Sem Qt."""
from __future__ import annotations

import numpy as np

from estructo.aco import dobrados as do
from estructo.aco import torcao_barras as tb
from estructo.aco import torcao_das_outras_pecas as tp
from estructo.aco.apoio_marinheiro import SOMAS
from estructo.aco.materiais import GAMA_A1, Aco
from estructo.aco.secoes import SecaoAco, secao
from estructo.modelo import perfis_metalicos as pf
from estructo.unidades import formatar_grandeza

COMECO = "Torção fora da conta"
PEQUENA = 0.05                   # da resistência: a torção que gasta menos do que isto não muda a peça


def tem_conta(s: SecaoAco) -> bool:
    return s.forma in tp.SO_LIVRE or s.forma in do.CAIXAS or tb.tem_conta(s)


def aviso(perfil: str, aco: Aco, nomes: list[str], esf: np.ndarray, verificacoes, continua: bool = False) -> str:
    """O aviso da peça, ou vazio. `esf`: combinação × estação × (N, Vy, Vz, T, My, Mz). `continua`: a terça contínua, cuja verificação não tem a torção em seção nenhuma."""
    if pf.perfil(perfil).alturas or tem_conta(s := secao(perfil)) and not continua:
        return ""
    fica = [c for c, nome in enumerate(nomes) if not nome.endswith(SOMAS)]
    if not fica or any(not v.ok for v in verificacoes):          # já não passa sem ela
        return ""
    por_comb = np.abs(esf[fica][..., 3]).max(axis=1)
    c = int(por_comb.argmax())
    parte = float(por_comb[c]) * max(s.tw, s.tf) / s.j / (600.0 * aco.fy / GAMA_A1)
    return (f"{COMECO}: o pórtico dá até {formatar_grandeza(float(por_comb[c]), 'momento', 3, com_unidade=True)} nesta peça ({nomes[fica[c]]}), e as verificações não "
            f"contam com ela. Só o cisalhamento dela gasta {100 * parte:.0f} % da resistência.") if parte > PEQUENA else ""


def geral(perfis) -> list[str]:
    """O aviso da Central, com as peças que têm o delas."""
    nomes = [p.nome for p in perfis if any(a.startswith(COMECO) for a in p.avisos)]
    return [f"{COMECO} em {len(nomes)} peça(s): {', '.join(nomes[:8])}{'…' if len(nomes) > 8 else ''}. Prenda o giro delas, centre as cargas ou "
            "use tubo; o valor está na página de cada peça."] if nomes else []
