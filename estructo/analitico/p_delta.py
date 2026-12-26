"""S.11e: análise P-Δ global do pórtico em dois passos (ADR-0015, aprovado pelo Eng. Rodrigo em 28/11/2026). Sem Qt;
kN, m.

NBR 6118:2023, 15.7.2 e 15.5.3: acima de γz = 1,3 a majoração por 0,95·γz não vale e a 2ª ordem global vem de uma
análise com a não linearidade geométrica (P-Δ); a não linearidade física fica nos redutores de rigidez de 15.7.3. Esquema do TQS (texto público «P-Delta com
consideração de rigidez axial»): as cargas verticais lineares dão as forças normais, que entram na rigidez do modelo;
as horizontais são resolvidas com essa rigidez; o resultado é a soma.

Por combinação de ELU:
1. Passo 1: as parcelas verticais da combinação (casos sem carga só horizontal, `desaprumo.horizontais`), lineares,
   combinadas com os fatores; força normal de cada barra N = (−Fx,i + Fx,j)/2 (média das pontas; tração positiva).
2. Passo 2: cada caso horizontal resolvido com K + KG(N), matriz geométrica consistente da barra, como o TQS (D-1053,
   critério `p_delta_matriz_consistente`; 0 volta à «corda» só P-Δ do ADR-0015, `nucleo.rigidez_geometrica`),
   na rigidez de ELU do caso (redutores de 15.7.3); linear no caso horizontal, porque o N é o das verticais (fixo).
3. Resultado = passo 1 + Σ fator·passo 2 (deslocamentos e esforços).
4. RM2M1 (D-372) = 1 + ΔM/M1: M1 = momento de tombamento das horizontais de cálculo; ΔM = Σ P·u com as cargas verticais
   de cálculo e os deslocamentos finais do P-Δ (a mesma conta do `desaprumo.gama_z`). No balanço com as cargas no topo
   coincide com o γz (série geométrica exata). D-1961 (15.3.1, critério `p_delta_gama_f3`, padrão 1,1): KG com N/γf3 e
   ΔM = Σ (P/γf3)·u (ações ÷ γf3, efeitos × γf3); no balanço, RM2M1 = 1/(1 − θ) com θ das normais ÷ γf3.

Instabilidade: K + KG não positiva definida, `Instavel` (o Cholesky em banda recusa; na SuperLU o núcleo exige os
pivôs positivos quando há força normal de compressão, lei da inércia de Sylvester). O trabalho negativo das forças
nodais horizontais é uma conferência a mais. A P-δ local (dentro da barra) fica com a 2ª ordem local dos pilares (G10P); a matriz consistente leva só a pequena
parcela da curvatura entre os nós (D-1053).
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
    # S.11e2: os casos horizontais resolvidos com K + KG (chave própria por combinação) e a combinação que os soma às
    # verticais lineares, para o dimensionamento (`segunda_ordem`)
    extras: dict | None = None
    combinacao_p_delta: cm.CombinacaoAnalise | None = None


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
    gf3 = gama_f3(snap)
    # D-1961 (NBR 6118, 15.3.1): na análise não linear as ações entram com γf/γf3 e os efeitos saem × γf3. O caso
    # horizontal é linear com o N fixo, então só a rigidez geométrica muda: KG com N/γf3; deslocamentos e esforços
    # (passo 2 × fator) já ficam × γf3, e o ΔM é Σ (P/γf3)·u (abaixo). Como o TQS (fator 1,4/1,1 = 1,2727 nas cargas do P-Δ, RSX).
    # D-2600: com o módulo do concreto como o TQS (E ÷ 1,0197), KG/K cresce 1,0197; os esforços só dependem dessa razão, e
    # o ΔM (`desaprumo.gama_z`) leva o mesmo fator nos deslocamentos
    f_kg = dp.fator_modulo_tf_tqs(snap) / gf3
    normais_kg = normais if f_kg == 1.0 else {b: n * f_kg for b, n in normais.items()}
    avisos: list[str] = []
    desl: dict = {}
    esf: dict = {}
    if verticais:
        r1 = cm.combinar(resultados, replace(comb, parcelas=verticais))
        desl, esf = dict(r1.deslocamentos), dict(r1.esforcos)
        avisos += list(r1.avisos)
    extras, arrastos = {}, {}
    limpo, resultados = dp.sem_cobertura(snap, resultados)
    for caso, f in horizontais:
        try:
            rh = ss.resolver_snapshot(snap, caso, normais=normais_kg, metodo=metodo)
        except nu.Mecanismo as erro:
            raise Instavel(f"{comb.nome}: {caso} com a rigidez geométrica não tem solução estável ({erro})") from erro
        # MET.21c2: o tombamento (trabalho e ΔM) é o do arrasto dos pisos, sem a pressão do telhado
        so_arrasto = rh if limpo is snap else ss.resolver_snapshot(limpo, caso, normais=normais_kg, metodo=metodo)
        trabalho = sum(c.forca[0] * so_arrasto.deslocamentos[c.no][0] + c.forca[1] * so_arrasto.deslocamentos[c.no][1]
                       for c in snap.cargas_nodais if c.caso == caso)
        if trabalho < 0.0:
            raise Instavel(f"{comb.nome}: {caso} com trabalho das horizontais negativo na 2ª ordem (K + KG indefinida)")
        desl = _somar(desl, rh.deslocamentos, f)
        esf = _somar(esf, rh.esforcos, f)
        extras[chave(comb.nome, caso)] = rh
        arrastos[chave(comb.nome, caso)] = so_arrasto
    todos = {**resultados, **arrastos}
    cu = replace(comb, parcelas=verticais + tuple((chave(comb.nome, c), f) for c, f in horizontais))
    g = dp.gama_z(limpo, todos, comb, deslocamentos=cu)
    avisos += [a for a in g.avisos if not a.startswith(("S6-GAMA-Z-ACIMA", "S6-GAMA-Z-INSTAVEL"))]
    # D-1961: ΔM das ações ÷ γf3 × γf3 = Σ (P/γf3)·u; os esforços das barras já saem assim (M1 + (N/γf3)·u)
    delta_m = g.delta_m / gf3
    rm = None if g.m1 <= dp.M1_MINIMO else 1.0 + delta_m / g.m1
    regra = f"{comb.regra}; P-Δ em dois passos (ADR-0015)" + ("" if gf3 == 1.0 else f", KG com N/γf3 = N/{gf3:.2f} (15.3.1)") + ("" if rm is None else f", RM2M1 = {rm:.4f}")
    return ResultadoPDelta(comb.nome, normais, desl, esf, g.m1, delta_m, rm, tuple(dict.fromkeys(avisos)), extras,
                           replace(cu, regra=regra))


def gama_f3(snap: ct.AnalysisSnapshot) -> float:
    """γf3 que divide as normais da rigidez geométrica (critério `p_delta_gama_f3`, D-1961), levado no snapshot como o
    `p_delta_matriz_consistente`. Snapshot sem o parâmetro (antigo ou montado à mão): 1,0, o N de cálculo cheio."""
    for x in snap.parametros:
        if x.chave == "p_delta_gama_f3":
            v = float(x.valor)
            if v <= 0.0:
                raise ValueError(f"P-Δ: γf3 deve ser positivo ({v})")
            return v
    return 1.0


def chave(combinacao: str, caso: str) -> str:
    """Chave do caso horizontal resolvido com a rigidez geométrica da combinação (o `caso` do resultado continua o
    original, que é o que acha as cargas da barra nas estações)."""
    return f"{PREFIXO}{combinacao} | {caso}"


SEM_LIMITE = "0,95·γz sem limite"           # D-2537: MultH do TQS sem P-Δ, também acima de 1,3
MODOS = ("γz > 1,3", "sempre", "nunca", SEM_LIMITE)


def segunda_ordem(snap: ct.AnalysisSnapshot, resultados: dict[str, ss.ResultadoSnapshot], combs,
                  limite_nos_fixos: float = 1.1, modo: str = "γz > 1,3", pavimentos: int | None = None,
                  favt=None):
    """S.11e2: a 2ª ordem global do dimensionamento com o P-Δ (critério `p_delta_aplicar`). Devolve (γz das
    combinações, mapa {nome: (combinação, γz ou RM2M1)} como o de `desaprumo.segunda_ordem_global`, resultados com os
    casos do P-Δ acrescentados, avisos).
    - «nunca»: o mapa do γz (0,95·γz até 1,3; acima, recusa).
    - «γz > 1,3» (padrão): onde o 0,95·γz não vale (γz acima de 1,3 ou ΔM ≥ M1), a combinação do P-Δ; o resto pelo γz.
    - «sempre»: toda combinação de ELU com tombamento pelo P-Δ, sem o 0,95·γz (PLANEJAMENTO 6.5: γz não se aplica
      sobre esforços já tratados por P-Δ).
    - «0,95·γz sem limite» (D-2537): 0,95·γz também acima de 1,3, como o TQS sem P-Δ, com o aviso S11-GAMA-Z-SEM-LIMITE;
      γz não aplicável (ΔM ≥ M1) continua indo ao P-Δ.
    O valor no lugar do γz é o RM2M1 (marca a 2ª ordem global no `EsforcoPilar`). P-Δ instável: a combinação fica
    recusada (None), como o γz acima de 1,3."""
    if modo not in MODOS:
        raise ValueError(f"P-Δ: modo desconhecido {modo!r}")
    gamas, mapa = dp.segunda_ordem_global(snap, resultados, combs, limite_nos_fixos, pavimentos, favt=favt)   # D-1711
    ext, avisos = dict(resultados), []
    if modo == "nunca":
        return gamas, mapa, ext, avisos
    sem_tombamento = {g.combinacao for g in gamas if g.valor is None and any(
        a.startswith(("S6-GAMA-Z-SEM-HORIZONTAL", "S6-GAMA-Z-M1")) for a in g.avisos)}
    por_nome = {c.nome: c for c in combs}
    if modo == SEM_LIMITE:
        acima = [g for g in gamas if g.valor is not None and mapa[g.combinacao][0] is None]
        for g in acima:
            mapa[g.combinacao] = (dp.majorada_acima_do_limite(snap, por_nome[g.combinacao], g), g.valor)
        if acima:
            pior = max(acima, key=lambda g: g.valor)
            avisos.append(f"S11-GAMA-Z-SEM-LIMITE: {len(acima)} combinação(ões) com γz acima de {dp.GAMA_Z_LIMITE:g} (até "
                          f"{pior.valor:.3f}, {pior.combinacao}) com os horizontais × {dp.nome_do_multiplicador(pior.valor, dp.gama_z_inteiro_acima(snap))}; a 15.7.2 pede outro "
                          "processo (P-Δ) nesse caso")
    for nome, (cc, gz) in list(mapa.items()):
        if nome in sem_tombamento or (modo in ("γz > 1,3", SEM_LIMITE) and cc is not None):
            continue
        try:
            r = resolver_combinacao(snap, resultados, por_nome[nome])
        except Instavel as erro:
            avisos.append(f"S11-PDELTA-INSTAVEL: {erro}")
            mapa[nome] = (None, gz)
            continue
        if r.rm2m1 is None:
            continue
        ext.update(r.extras)
        mapa[nome] = (r.combinacao_p_delta, r.rm2m1)
    return gamas, mapa, ext, avisos



__all__ = ["Instavel", "MODOS", "PREFIXO", "SEM_LIMITE", "ResultadoPDelta", "chave", "gama_f3", "normais_da_combinacao", "resolver_combinacao",
           "segunda_ordem"]
