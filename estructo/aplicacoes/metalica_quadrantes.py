"""AS.2z: os detalhes das ligações da estrutura modelada no programa na forma aprovada pelo Eng. Rodrigo para a lida do arquivo: a planta, a elevação, a
vista de lado e a perspectiva em quatro quadrantes, com o título embaixo à esquerda. Sem Qt."""
from __future__ import annotations

from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_ligacoes as ml
from estructo.aplicacoes import metalica_ligacoes_lidas as ll
from estructo.aplicacoes import metalica_nos as mn


def desenhos(o, ds: list[mn.Tipo], verificada=None) -> list:
    """`verificada`: {«DET. 03»: a linha embaixo do título, da ligação dimensionada} (MET.22c)."""
    return [_detalhe(o, d, (verificada or {}).get(d.nome, "")) for d in ds]


def _detalhe(o, d: mn.Tipo, verificada: str):
    n = d.nos[0]
    sob = "\n".join(x for x in (mn.ligacao(n).upper(), mn.titulo(d)[1], verificada) if x)
    return ll._detalhe(ll._montar(o, d, ligacao(n, o.cena)), sob)


def ligacao(n: mc.No, cena: mc.Cena) -> ll.Ligacao:
    """O nó do modelo como os do arquivo, com a função de cada peça no lugar do nome que o arquivo dá."""
    pecas = list({id(p): p for p in (n.apoio, *n.vigas, *n.soltas)}.values())           # no travejamento de uma barra só, ela é o apoio e a viga
    funcoes = {id(p): n.funcoes.get(p.elemento_id) or cena.funcoes.get(p.elemento_id) or p.nome or {ml.pd.PILAR: "Pilar", mc.fb.TRELICA: "Banzo"}.get(p.elemento, "Viga")
               for p in pecas}
    return ll.Ligacao(n.todos, pecas, n.ponto, ml.BARRA_ALEM, n, funcoes)


__all__ = ["desenhos", "ligacao"]
