"""PRE.15 (D-4540): peças pré-moldadas de mesma fôrma com uma armadura só. Sem Qt.

Como no grupo de armação do TQS, as peças do grupo são dimensionadas juntas, pela envoltória de todas. O critério diz quanto aço a mais
uma peça pode levar por isso; com zero, só saem juntas as de armadura já igual. O que é de viga está em `viga_pre_moldada_grupos` e o que é de
pilar em `peca_pre_moldada_armadura`.
"""
from __future__ import annotations

from dataclasses import fields, is_dataclass

KG = 0.785                                      # kg por cm² de aço e m de barra (7850 kg/m³)


def igualar(armadas: list, a_mais: float, *, familia, assinatura, massa, armar) -> list:
    """As mesmas peças, na mesma ordem, com a armadura do grupo nas que entram em algum. `familia(peça)`: só as de mesma chave podem se
    juntar; `massa(peça)`: kg; `armar(peças)`: as mesmas com a armadura comum, ou ValueError quando não dá."""
    if a_mais <= 0.0:
        return armadas
    familias: dict[object, dict] = {}
    for x in armadas:
        familias.setdefault(familia(x), {}).setdefault(assinatura(x), []).append(x)
    novas: dict[int, object] = {}
    for iguais in familias.values():
        restam = sorted(iguais.values(), key=lambda xs: -massa(xs[0]))
        while restam:
            grupo, feitas = _maior_grupo(restam, a_mais, massa, armar)
            restam = [xs for xs in restam if not any(xs is g for g in grupo)]
            novas |= feitas
    return [novas.get(id(x), x) for x in armadas]


def _maior_grupo(restam: list, a_mais: float, massa, armar) -> tuple[list, dict]:
    """(as que saem com a primeira, a mais armada; {id da peça: ela com a armadura do grupo}, vazio na que fica sozinha). Sai do grupo, uma
    de cada vez, a mais leve das que passariam do limite."""
    def passa(xs, kg):
        return kg > (1.0 + a_mais) * massa(xs[0]) * (1.0 + 1e-9)
    grupo = [xs for xs in restam if not passa(xs, massa(restam[0][0]))]
    while len(grupo) > 1:
        juntas = [x for xs in grupo for x in xs]
        try:
            novas = armar(juntas)
        except ValueError:                      # juntas não cabem na seção
            grupo.pop()
            continue
        fora = [xs for xs in grupo[1:] if passa(xs, massa(novas[0]))]
        if not fora and not passa(grupo[0], massa(novas[0])):
            return grupo, {id(x): n for x, n in zip(juntas, novas)}
        sai = fora[-1] if fora else grupo[-1]   # se só a primeira passa, sai a mais leve das outras
        grupo = [xs for xs in grupo if xs is not sai]
    return restam[:1], {}


def chave(v):
    """O valor com os números arredondados, para comparar o que vem de contas diferentes."""
    if isinstance(v, float):
        return round(v, 6) + 0.0
    if isinstance(v, (tuple, list)):
        return tuple(map(chave, v))
    if is_dataclass(v):
        return tuple(chave(getattr(v, f.name)) for f in fields(v))
    return v
