"""S.11e: análise P-Δ global do pórtico em dois passos (ADR-0015, aprovado pelo Eng. Rodrigo em 28/11/2026). Sem Qt;
kN, m.

NBR 6118:2023, 15.7.2 e 15.5.3: acima de γz = 1,3 a majoração por 0,95·γz não vale e a 2ª ordem global vem de uma
análise com a não linearidade geométrica (P-Δ); a não linearidade física fica nos redutores de rigidez de 15.7.3. Esquema do TQS (texto público «P-Delta com
consideração de rigidez axial»): as cargas verticais lineares dão as forças normais, que entram na rigidez do modelo;
as horizontais são resolvidas com essa rigidez; o resultado é a soma.

Por combinação de ELU:
1. Passo 1: as parcelas verticais da combinação (casos sem carga só horizontal, `desaprumo.horizontais`), lineares,
   combinadas com os fatores; força normal de cada barra N = (−Fx,i + Fx,j)/2 (média das pontas; tração positiva).
2. Passo 2: cada caso horizontal resolvido com K + KG(N), matriz geométrica «corda» (só P-Δ, `nucleo.rigidez_geometrica`),
   na rigidez de ELU do caso (redutores de 15.7.3); linear no caso horizontal, porque o N é o das verticais (fixo).
3. Resultado = passo 1 + Σ fator·passo 2 (deslocamentos e esforços).
4. RM2M1 (D-372) = 1 + ΔM/M1: M1 = momento de tombamento das horizontais de cálculo; ΔM = Σ P·u com as cargas verticais
   de cálculo e os deslocamentos finais do P-Δ (a mesma conta do `desaprumo.gama_z`). No balanço com as cargas no topo
   coincide com o γz (série geométrica exata).

Instabilidade: K + KG não positiva definida, `Instavel` (o Cholesky em banda recusa; na SuperLU o núcleo exige os
pivôs positivos quando há força normal de compressão, lei da inércia de Sylvester). O trabalho negativo das forças
nodais horizontais é uma conferência a mais. A P-δ local (dentro da barra) não entra: é a 2ª ordem local dos pilares (G10P).
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import desaprumo as dp
from estructo.analitico.solver import nucleo as nu
from estructo.analitico.solver import snapshot as ss

PREFIXO = "PΔ "


class Instavel(ValueError):
    """K + KG não positiva definida na combinação: a estrutura perde a estabilidade na 2ª ordem."""


@dataclass(frozen=True)
class ResultadoPDelta:
    combinacao: str
    normais: dict[str, float]                       # barra → N do passo 1 (kN, tração positiva)
    deslocamentos: dict[str, tuple[float, ...]]     # nó → 6 GL globais, passo 1 + passo 2
    esforcos: dict[str, tuple[float, ...]]          # barra → 12 esforços locais das pontas
    m1: float                                       # kN·m
    delta_m: float                                  # kN·m
    rm2m1: float | None
    avisos: tuple[str, ...] = ()


def normais_da_combinacao(resultados: dict[str, ss.ResultadoSnapshot], parcelas) -> dict[str, float]:
    """N de cada barra pelas parcelas (caso, fator), lineares: média das pontas, tração positiva."""
    if not parcelas:
        return {}
    rc = cm.combinar(resultados, cm.CombinacaoAnalise("PΔ passo 1", "ELU", tuple(parcelas)))
    return {b: (-e[0] + e[6]) / 2.0 for b, e in rc.esforcos.items()}


def _somar(a: dict, b: dict, f: float) -> dict:
    saida = dict(a)
    for k, v in b.items():
        atual = saida.get(k)
        saida[k] = tuple(f * x for x in v) if atual is None else tuple(x + f * y for x, y in zip(atual, v))
    return saida


def resolver_combinacao(snap: ct.AnalysisSnapshot, resultados: dict[str, ss.ResultadoSnapshot],
                        comb: cm.CombinacaoAnalise, metodo: str = "auto") -> ResultadoPDelta:
    """P-Δ em dois passos de uma combinação (ver o cabeçalho). `resultados`: os casos lineares do processamento."""
    hor = dp.horizontais(snap, [c for c, _f in comb.parcelas])
    verticais = tuple((c, f) for c, f in comb.parcelas if c not in hor)
    horizontais = tuple((c, f) for c, f in comb.parcelas if c in hor)
    normais = normais_da_combinacao(resultados, verticais)
    avisos: list[str] = []
    desl: dict = {}
    esf: dict = {}
    if verticais:
        r1 = cm.combinar(resultados, replace(comb, parcelas=verticais))
        desl, esf = dict(r1.deslocamentos), dict(r1.esforcos)
        avisos += list(r1.avisos)
    extras = {}
    for caso, f in horizontais:
        try:
            rh = ss.resolver_snapshot(snap, caso, normais=normais, metodo=metodo)
        except nu.Mecanismo as erro:
            raise Instavel(f"{comb.nome}: {caso} com a rigidez geométrica não tem solução estável ({erro})") from erro
        trabalho = sum(c.forca[0] * rh.deslocamentos[c.no][0] + c.forca[1] * rh.deslocamentos[c.no][1]
                       for c in snap.cargas_nodais if c.caso == caso)
        if trabalho < 0.0:
            raise Instavel(f"{comb.nome}: {caso} com trabalho das horizontais negativo na 2ª ordem (K + KG indefinida)")
        desl = _somar(desl, rh.deslocamentos, f)
        esf = _somar(esf, rh.esforcos, f)
        extras[PREFIXO + caso] = rh
    todos = {**resultados, **extras}
    cu = replace(comb, parcelas=verticais + tuple((PREFIXO + c, f) for c, f in horizontais))
    g = dp.gama_z(snap, todos, comb, deslocamentos=cu)
    avisos += [a for a in g.avisos if not a.startswith(("S6-GAMA-Z-ACIMA", "S6-GAMA-Z-INSTAVEL"))]
    rm = None if g.m1 <= dp.M1_MINIMO else 1.0 + g.delta_m / g.m1
    return ResultadoPDelta(comb.nome, normais, desl, esf, g.m1, g.delta_m, rm, tuple(dict.fromkeys(avisos)))


__all__ = ["Instavel", "PREFIXO", "ResultadoPDelta", "normais_da_combinacao", "resolver_combinacao"]
