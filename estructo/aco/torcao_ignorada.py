"""A torção do pórtico que não está nas verificações das barras (D-3075 e D-4140): quando ela pesa, a peça ganha um aviso. Sem Qt.

A conta serve para decidir se avisa, não para aprovar: a maior torção da peça, com o limite de `torcao_barras` para o empenamento, somada ao maior
aproveitamento dela, mesmo que não sejam na mesma seção. As combinações da escada e do guarda-corpo já têm a torção na verificação.
"""
from __future__ import annotations

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import torcao_barras as tb
from estructo.aco.apoio_marinheiro import SOMAS
from estructo.aco.materiais import GAMA_A1, Aco
from estructo.aco.secoes import SecaoAco, na_altura, secao
from estructo.modelo import perfis_metalicos as pf
from estructo.unidades import formatar_grandeza

COMECO = "Torção fora da conta"
PEQUENA = 0.05                   # da resistência: a torção que gasta menos do que isto não muda a peça
PASSA = 1.005                    # com menos do que isto o texto diria 100 %
CORTANTES = ("Cortante na alma", "Cortante nas mesas")


def _secoes(perfil: str, fracoes) -> list[SecaoAco]:
    return [na_altura(perfil, t) for t in fracoes] if pf.perfil(perfil).alturas else [secao(perfil)]


def _pode_chegar(s: SecaoAco, aco: Aco, comprimento: float, t: float, esf: np.ndarray, normais: float, cortes: float) -> float:
    """O limite do aproveitamento com a torção `t` (kN·m). `esf`: os esforços sem a escada; `normais` e `cortes`: as razões já verificadas."""
    por_normal, por_corte, _passos = tb.razoes(s, aco, comprimento, s.wy * aco.fy / GAMA_A1 * 1e3)
    if s.forma in tb.TUBOS:
        return normais + (cortes + por_corte * t) ** 2 if por_corte * t > tb.SEM_EFEITO else 0.0
    if max(por_normal, por_corte) * t <= PEQUENA:
        return 0.0
    m = np.abs(esf)                                          # na aberta vale a tensão elástica (5.5.2.3)
    elastica = float((m[..., 0] / s.area + m[..., 4] / s.wx + m[..., 5] / s.wy).max()) * GAMA_A1 / (1e3 * aco.fy)
    normais = max(normais, elastica)
    return max(normais + por_normal * t / (1.0 - min(normais, tb.MAIOR)), cortes + por_corte * t)


def aviso(perfil: str, aco: Aco, comprimento: float, nomes: list[str], esf: np.ndarray, verificacoes, fracoes=(0.0, 1.0)) -> str:
    """O aviso da peça, ou vazio. `esf`: combinação × estação × (N, Vy, Vz, T, My, Mz); `fracoes`: as das pontas, no perfil de altura variável."""
    fica = [c for c, nome in enumerate(nomes) if not nome.endswith(SOMAS)]
    if not fica:
        return ""
    esf = esf[fica]
    por_comb = np.abs(esf[..., 3]).max(axis=1)
    c = int(por_comb.argmax())
    t = float(por_comb[c])
    if t < 1e-3:
        return ""
    razoes = {v.nome: v.aproveitamento for v in verificacoes if v.nome != "Esbeltez" and not v.nome.startswith("Flecha")}
    cortes = sum(razoes.get(nome, 0.0) for nome in CORTANTES)
    normais = max((r for nome, r in razoes.items() if nome not in CORTANTES), default=0.0)
    if max(normais, cortes) > 1.0:                           # já não passa sem ela
        return ""
    secoes = _secoes(perfil, fracoes)
    texto = f"{COMECO}: o pórtico dá até {formatar_grandeza(t, 'momento', 3, com_unidade=True)} nesta peça ({nomes[fica[c]]}), e as verificações não contam com ela."
    try:
        pode = max(_pode_chegar(s, aco, comprimento, t, esf, normais, cortes) for s in secoes) if all(map(tb.tem_conta, secoes)) else None
    except ba.NaoPrevisto:                                   # o tubo esbelto demais
        pode = None
    if pode is not None:
        return f"{texto} Somada, o aproveitamento pode chegar a {100 * pode:.0f} %, conforme as ligações das pontas." if pode > PASSA else ""
    parte = max(t * max(s.tw, s.tf) / s.j for s in secoes) / (600.0 * aco.fy / GAMA_A1)
    return f"{texto} Só o cisalhamento dela gasta {100 * parte:.0f} % da resistência." if parte > PEQUENA else ""


def geral(perfis) -> list[str]:
    """O aviso da Central, com as peças que têm o delas."""
    nomes = [p.nome for p in perfis if any(a.startswith(COMECO) for a in p.avisos)]
    return [f"{COMECO} em {len(nomes)} peça(s): {', '.join(nomes[:8])}{'…' if len(nomes) > 8 else ''}. Prenda o giro delas, centre as cargas ou "
            "use tubo; o valor está na página de cada peça."] if nomes else []
