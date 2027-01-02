"""S.4a (G06, D-215): combinações dos casos da análise, esforços ao longo das barras e envoltórias. Sem Qt; kN, m, rad.

- Combinações: os fatores saem do gerador dos blocos (`fundacoes.blocos.cargas.gerar`, NBR 8681:2003 5.1.3 e 5.1.5;
  NBR 6118:2023 11.8.2.4 e tabela 11.2; D-215), chamado com casos sem esforços: os nomes (ELU1, CAR1…) são os mesmos
  que os blocos e os pilares usam, inclusive as só com permanentes (a variável favorável não entra, NBR 8681 5.1.3.1;
  Q.4f dos blocos). γ e ψ vêm dos critérios (`coeficientes_do_projeto`).
- Superposição (PLANEJAMENTO 6.4): rigidez linear invariável dentro de um snapshot; os casos de uma combinação têm de
  ter sido resolvidos no mesmo snapshot (hash) e no mesmo conjunto de rigidez, senão a combinação é recusada. As
  combinações de serviço com casos de um conjunto de ELU saem com aviso (G06-ELS-CONJUNTO).
- Esforços na estação x (m, a partir do início do trecho deformável) pelo equilíbrio do trecho [0, x] (estática de
  corpo livre; Timoshenko & Gere, *Mecânica dos Sólidos*, cap. 4): com Fi e Mi as forças das pontas do núcleo (força
  do nó na barra, eixos locais) e as cargas do trecho [0, x] (resultante Fk no ponto pk, momento Mk),
      S(x) = −(Fi + ΣFk),   M(x) = −(Mi + (−x·e1) × Fi + Σ[(pk − x)·e1 × Fk + Mk]),
  que é a ação da parte de x para a frente sobre a parte de trás: (N, Vy, Vz, T, My, Mz) = (S, M), N > 0 tração. Em
  x = 0 dá −Fi e em x = L dá Fj (fechamento do equilíbrio, conferido nos testes). Carga concentrada no meio da barra:
  duas estações no mesmo x, "esq" (sem a carga) e "dir" (com ela).
- Envoltória (PLANEJAMENTO 6.5, 359): por estação e componente, o máximo e o mínimo com a combinação e o vetor
  concomitante.
- Entregas por elemento: `EsforcoPilar` (pilares, U.9; base e topo de cada lance, nó interno como "intermediaria") e
  `Esforcos` do bloco (ação na fundação pela reação do apoio, D-215 item 3).
"""
from __future__ import annotations

import math
import re

from contextlib import contextmanager
from dataclasses import dataclass, field
from itertools import chain
from operator import is_ as _is

from estructo import criterios as cr
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss
from estructo.analitico.temperatura import TIPO_RETRACAO, TIPO_TEMPERATURA
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.pilares.contrato import EsforcoLamina, EsforcoPilar

EXCEPCIONAL = "excepcional"     # D-471: ação excepcional (impacto em pilar, D-465); fora do gerador dos blocos
TIPO_DO_CASO = {"PP": cb.PERMANENTE, "Permanente": cb.PERMANENTE, "Variável": cb.VARIAVEL,
                # S.7c (D-270): o empuxo e o peso do aterro do muro, permanentes; a sobrecarga no aterro, variável
                "Empuxo": cb.PERMANENTE, "Peso do aterro": cb.PERMANENTE, "Sobrecarga no aterro": cb.VARIAVEL,
                # D-465/D-471: impacto de veículo em pilar, excepcional, só nas combinações EXC
                "Impacto X": EXCEPCIONAL, "Impacto Y": EXCEPCIONAL}
ESTADO_PILAR = {cb.ELU: "ELU", cb.CARACTERISTICA: "CARACTERISTICO", cb.FREQUENTE: "ELS-FREQ",
                cb.QUASE_PERMANENTE: "ELS-QP"}
COMPONENTES = ("N", "Vy", "Vz", "T", "My", "Mz")
PROTENSAO = "protensão"          # VI.10b3d: tipo do caso do hiperestático (`lajes.hiperestatico.TIPO`)
# D-2079: a variável reduzida dos pilares e fundações (`sobrecarga_reduzida.TIPO`) troca a «Variável» depois do gerador
VARIAVEL_REDUZIDA = "variável reduzida"
PSI_TEMPERATURA = (0.6, 0.5, 0.3)          # tabela 11.2, caso sem ψ próprio (o do projeto vem dos critérios)
MODELO_IV = {"ELU_vertical", "ELU_horizontal"}   # conjuntos do pórtico que a combinação de ELU soma (D-191)
TOL_X = 1e-9                    # m: mesma tolerância da checagem de capacidades (posição até L + 1e-9)
TOL_PONTA = 1e-6                # m: carga concentrada na ponta da barra


@dataclass(frozen=True)
class CombinacaoAnalise:
    nome: str
    finalidade: str                              # ELU | característica | frequente | quase permanente
    parcelas: tuple[tuple[str, float], ...]      # (caso, fator γ·ψ)
    regra: str = "gerador dos blocos (D-215)"
    etapa: str = ""                              # PRE.10: a etapa de montagem de que veio; "" = estrutura acabada


@dataclass(frozen=True)
class ResultadoCombinado:
    combinacao: CombinacaoAnalise
    hash_snapshot: str
    conjunto: str
    deslocamentos: dict[str, tuple[float, ...]]
    reacoes: dict[str, tuple[float, ...]]
    esforcos: dict[str, tuple[float, ...]]
    avisos: tuple[str, ...] = ()
    cascas: dict[str, tuple[float, ...]] = field(default_factory=dict)   # S.7b1: casca → esforços por metro (locais)


@dataclass(frozen=True)
class Estacao:
    barra: str
    x: float                                     # m, do início do trecho deformável
    lado: str                                    # "esq" (sem a carga concentrada em x) | "dir" (com ela)
    # PRE.6j: a estação que vale nos casos articulados (a viga que assenta no consolo no peso próprio e depois vai até o pilar)
    no_peso: Estacao | None = None


@dataclass(frozen=True)
class Extremo:
    valor: float
    combinacao: str
    concomitantes: tuple[float, ...]             # (N, Vy, Vz, T, My, Mz) da mesma combinação na estação


@dataclass(frozen=True)
class EnvoltoriaEstacao:
    estacao: Estacao
    maximos: tuple[Extremo, ...]                 # um por componente, na ordem de COMPONENTES
    minimos: tuple[Extremo, ...]


@dataclass(frozen=True)
class OrigemBarra:
    """O que as frentes de elemento precisam para juntar as barras do elemento (vigas, D-282)."""
    barra: str
    elemento_id: str
    intervalo: tuple[float, float] | None
    ocorrencia: int
    comprimento: float                           # m, trecho deformável
    eixos: tuple[tuple[float, float, float], ...]
    offset_i: tuple[float, float, float]         # m, global: trecho rígido do nó i ao início do trecho deformável
    offset_j: tuple[float, float, float]


# --- combinações ------------------------------------------------------------------------------------------------
def coeficientes_do_projeto(projeto, edificio) -> tuple[cb.Coeficientes, tuple[float, ...]]:
    """γg, γg favorável, γq e (ψ0, ψ1, ψ2) da ação variável pelos critérios (NBR 6118:2023 11.7.1 e tabela 11.2)."""
    def v(chave):
        return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
    g = v("gama_f")
    return (cb.Coeficientes(g, v("gama_g_favoravel"), g, v("gama_temperatura"), v("gama_retracao"),
                            v("gama_retracao_favoravel")),
            (v("psi0_variavel"), v("psi1_variavel"), v("psi2_variavel")))


def excepcionais_do_projeto(projeto, edificio) -> tuple[float, float, str]:
    """D-471: (γg, γq, ψ0,ef) da combinação última excepcional pelos critérios (NBR 6118:2023, tabela 11.1;
    NBR 8681:2003, 5.1.3.3)."""
    def v(chave):
        return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
    return v("gama_g_excepcional"), v("gama_q_excepcional"), v("psi_excepcional")


def divisoes_do_projeto(projeto, edificio) -> int:
    """Estações por barra (critério analise_divisoes_barra), arredondado ao inteiro."""
    return max(1, round(cr.valor_efetivo("analise_divisoes_barra", projeto.criterios, edificio.norma,
                                         edificio=edificio.id).valor))


_DIRECAO = re.compile(r"^(?:Vento|Desaprumo) (-?\d+(?:\.\d+)?)°")


def _direcao_do_nome(caso: str) -> float | None:
    """Direção em graus de um caso de vento ou de desaprumo pelo nome («Vento 90° −e» → 90); None nos demais."""
    m = _DIRECAO.match(str(caso))
    return float(m.group(1)) if m else None


def pares_do_projeto(projeto, edificio) -> bool:
    """D-376: com a regra de 30 % ligada (critério `desaprumo_regra_30`), vento × desaprumo só nos pares que somam."""
    return cr.valor_efetivo("desaprumo_regra_30", projeto.criterios, edificio.norma,
                            edificio=edificio.id).valor >= 0.5


def variaveis_sempre_do_projeto(projeto, edificio) -> bool:
    """VI.11c (D-2236): critério `combinacoes_variaveis_sempre` (padrão sim, como o TQS)."""
    return bool(cr.valor_efetivo("combinacoes_variaveis_sempre", projeto.criterios, edificio.norma,
                                 edificio=edificio.id).valor)


def combinacoes(casos, coef: cb.Coeficientes, psi_variavel: tuple[float, float, float],
                tipos: dict[str, str] | None = None,
                excepcional: tuple[float, float, str] = (1.2, 1.0, "ψ0"),
                pares_que_somam: bool = False, variaveis_sempre: bool = False) -> tuple[list[CombinacaoAnalise], list[str]]:
    """Combinações dos casos (ids, ou os `CasoAnalise` do snapshot) pelo gerador dos blocos (com as só de permanentes,
    Q.4f). `coef` e `psi_variavel` vêm dos critérios (`coeficientes_do_projeto`). D-469: o `CasoAnalise` de um caso do
    usuário traz o tipo e o ψ dele; o caso variável do usuário é uma ação variável a mais (principal por vez, as
    outras com ψ0, NBR 8681 5.1.3.1). `pares_que_somam` (D-376, `pares_do_projeto`): vento × desaprumo só nos pares em
    que as duas ações se somam (direção lida do nome do caso, «Vento 0° +e», «Desaprumo 180°»)."""
    proprios = {c.id: c for c in casos if not isinstance(c, str) and getattr(c, "tipo", "")}
    casos = [c if isinstance(c, str) else c.id for c in casos]
    tipos = {**TIPO_DO_CASO, **{c: cb.DESAPRUMO for c in casos if str(c).startswith("Desaprumo ")},
             **{k: v.tipo for k, v in proprios.items()}, **(tipos or {})}
    faltam = [c for c in casos if c not in tipos]
    if faltam:
        raise ValueError(f"caso sem tipo de ação: {', '.join(faltam)}")

    def psi_de(c):
        if tipos[c] != cb.VARIAVEL:
            return None
        p = getattr(proprios.get(c), "psi", None)
        return tuple(p) if p is not None else psi_variavel
    excepcionais = [c for c in casos if tipos[c] == EXCEPCIONAL]
    # VI.10b3d: o hiperestático de protensão não é ação do gerador; quem monta o caso soma-o depois com γp
    # (`lajes.hiperestatico.combinacoes_com_hiperestatico`, NBR 6118:2023, 11.7.1)
    entrada = [cb.CasoCarga(c, tipos[c], psi=psi_de(c), direcao=_direcao_do_nome(c)) for c in casos
               if tipos[c] not in (EXCEPCIONAL, PROTENSAO, VARIAVEL_REDUZIDA, TIPO_TEMPERATURA, TIPO_RETRACAO)]
    geradas, avisos = cb.gerar(entrada, coef, com_peso_proprio=False, pares_que_somam=pares_que_somam,
                               variaveis_sempre=variaveis_sempre)
    saida = [CombinacaoAnalise(c.nome, c.finalidade, tuple((p.caso, p.fator) for p in c.parcelas)) for c in geradas]
    termicos = [cb.CasoCarga(c, cb.VARIAVEL, psi=tuple(getattr(proprios.get(c), "psi", None) or PSI_TEMPERATURA))
                for c in casos if tipos[c] == TIPO_TEMPERATURA]
    retracoes = [c for c in casos if tipos[c] == TIPO_RETRACAO]
    if termicos or retracoes:
        saida = _com_indiretas(saida, entrada, termicos, retracoes, coef, pares_que_somam, variaveis_sempre)
    saida += _excepcionais(entrada, excepcionais, coef, excepcional)
    return saida, list(avisos)


_SIGLA = {cb.ELU: "ELU", cb.CARACTERISTICA: "CAR", cb.FREQUENTE: "FREQ", cb.QUASE_PERMANENTE: "QP"}


def _com_indiretas(base, entrada, termicos, retracoes, coef: cb.Coeficientes, pares_que_somam: bool,
                   variaveis_sempre: bool) -> list[CombinacaoAnalise]:
    """TR.2 (D-2742): as combinações `base` com a variação de temperatura e a retração (NBR 6118:2023, 11.7.1, tabelas
    11.1 e 11.2; 11.8.2 e 11.8.3; NBR 8681:2003, 5.1.3).

    - Temperatura: ação variável a mais, principal ou com ψ0, com o γ próprio no lugar do γq; um caso de temperatura por
      combinação, porque os dois são alternativos (aquecimento e resfriamento). Favorável, fica de fora.
    - Retração: permanente indireta, no ELU com γ desfavorável e com γ favorável (0 = fora da combinação); nas de serviço
      e na característica, sempre × 1.
    - Combinação excepcional: sem as indiretas (temperatura e retração × 0 na tabela 11.1).
    As mesmas do TQS V25 na rodada EST-TEMP-SONDA (PORFOR.LST), onde a frequente e a quase permanente têm sempre um dos casos
    de temperatura (`variaveis_sempre`, D-2236). As combinações sem as indiretas ficam com o nome que tinham."""
    novas = []
    for t in termicos:
        geradas, _avisos = cb.gerar([*entrada, t], coef, com_peso_proprio=False, pares_que_somam=pares_que_somam,
                                    variaveis_sempre=variaveis_sempre)
        for c in geradas:
            if any(p.caso == t.nome for p in c.parcelas):
                k = coef.gama_temperatura / coef.gama_q if c.finalidade == cb.ELU else 1.0
                novas.append((c, tuple((p.caso, p.fator * k if p.caso == t.nome else p.fator) for p in c.parcelas)))
    trocadas = {c.finalidade for c, _p in novas} & {cb.FREQUENTE, cb.QUASE_PERMANENTE} if variaveis_sempre else set()
    lista = [(c.nome, c.finalidade, c.parcelas) for c in base if c.finalidade not in trocadas]
    contagem = {f: sum(1 for c in base if c.finalidade == f and f not in trocadas) for f in _SIGLA}

    def nome(finalidade, antigo):
        contagem[finalidade] += 1
        _numero, _sep, resto = antigo.partition(" ")
        return f"{_SIGLA[finalidade]}{contagem[finalidade]}" + (f" {resto}" if resto else "")
    lista += [(nome(c.finalidade, c.nome), c.finalidade, parcelas) for c, parcelas in novas]
    if retracoes:
        com, extras = [], []
        for n, finalidade, parcelas in lista:
            if finalidade != cb.ELU:
                com.append((n, finalidade, parcelas + tuple((r, 1.0) for r in retracoes)))
                continue
            fav = tuple((r, coef.gama_retracao_favoravel) for r in retracoes if coef.gama_retracao_favoravel)
            com.append((n, finalidade, parcelas + fav))
            extras.append((n, finalidade, parcelas + tuple((r, coef.gama_retracao) for r in retracoes)))
        lista = com + [(nome(f, n), f, p) for n, f, p in extras]
    regra = "gerador dos blocos (D-215) com temperatura e retração (TR.2, D-2742)"
    ordem = {f: k for k, f in enumerate(_SIGLA)}
    return [CombinacaoAnalise(n, f, p, regra) for n, f, p in sorted(lista, key=lambda x: ordem[x[1]])]


def _excepcionais(entrada, excepcionais, coef: cb.Coeficientes, excepcional) -> list[CombinacaoAnalise]:
    """D-471: combinações últimas excepcionais (NBR 8681:2003, 5.1.3.3; NBR 6118:2023, 11.8.2.4 e tabela 11.1):
        Fd = γg·ΣFgk + Fq,exc + γq·Σ ψ0j,ef·Fqjk,
    uma ação excepcional por vez (Impacto X e Y não simultâneos, D-465), nos dois sentidos (hipótese conservadora),
    γg desfavorável (critério) e favorável (`coef.gama_g_favoravel`), com e sem as variáveis (a variável favorável não
    entra, NBR 8681 5.1.3.1). ψ0,ef = ψ0 (padrão, conservador) ou ψ2 (ação de curtíssima duração, 5.1.3.3).
    Vento e desaprumo ficam fora (D-471, em aberto)."""
    gg, gq, qual = excepcional
    k = 2 if qual == "ψ2" else 0
    perm = [c for c in entrada if c.tipo in (cb.PERMANENTE, cb.MISTO)]
    variaveis = [c for c in entrada if c.tipo == cb.VARIAVEL]
    saida = []
    for e in excepcionais:
        for sinal in (1.0, -1.0):
            for g in (gg, coef.gama_g_favoravel):
                for com_var in ((True, False) if variaveis else (False,)):
                    fat = [(c.nome, g) for c in perm]
                    if com_var:
                        fat += [(c.nome, gq * c.psis[k]) for c in variaveis]
                    fat.append((e, sinal))
                    saida.append(CombinacaoAnalise(f"EXC{len(saida) + 1}", cb.ELU, tuple(fat),
                                                   "combinação última excepcional (D-471)"))
    return saida


def explicar(c: CombinacaoAnalise) -> str:
    termos = " + ".join(f"{f:.4g}".replace(".", ",") + f"·{n}" for n, f in c.parcelas)
    return f"{c.nome} = {termos}"


def resolver_casos(snap: ct.AnalysisSnapshot, **kw) -> dict[str, ss.ResultadoSnapshot]:
    """Todos os casos do snapshot; o hiperestático de protensão sem o MULAXI (D-2023, `vtn.resolver_casos`)."""
    from estructo.analitico import vtn as vt
    from estructo.analitico.solver.casos import ResolvedorDeCasos
    return vt.resolver_casos(snap, ResolvedorDeCasos(**kw))        # PG.60: a estrutura montada uma vez por conjunto


def _soma(dicts, fatores) -> dict:
    total: dict = {}
    for d, f in zip(dicts, fatores):
        for k, v in d.items():
            acc = total.get(k)
            total[k] = tuple(f * x for x in v) if acc is None else tuple(a + f * x for a, x in zip(acc, v))
    return total


def _conferir_superposicao(resultados: dict[str, ss.ResultadoSnapshot], c: CombinacaoAnalise) -> tuple:
    """(casos usados, conjunto de rigidez, avisos) da combinação, com as recusas da superposição (snapshots ou
    conjuntos de rigidez diferentes), SEM somar nada. Separado de `combinar` em 22/11/2026 (travamento ao
    dimensionar): `esforcos_combinados` e `deslocamento_combinado` chamavam `combinar` em cada estação de cada barra só
    pelas recusas, somando a grelha inteira a cada ponto (minutos por pavimento no edifício-modelo)."""
    usados = [resultados[n] for n, _f in c.parcelas]
    if len({r.hash_snapshot for r in usados}) > 1:
        raise ValueError(f"{c.nome}: casos de snapshots diferentes não se superpõem")
    conjuntos = {r.conjunto for r in usados}
    avisos = ()
    if conjuntos == MODELO_IV:
        # S.6 (D-191): no Modelo IV do pórtico, os casos verticais vêm do conjunto com o MULAXI e os horizontais do
        # conjunto sem ele, cada um linear; a combinação soma os dois, como o TQS (os conjuntos do K.2). D-374
        # (29/11/2026, vento ligado no padrão, D-368): as de serviço (característica das fundações) somam do mesmo
        # jeito, com o aviso G06-ELS-CONJUNTO abaixo
        conjunto = "+".join(sorted(conjuntos))
        avisos = (f"G06-MODELO-IV: {c.nome} soma casos verticais (ELU_vertical, MULAXI) e horizontais (ELU_horizontal)",)
    elif len(conjuntos) > 1:
        raise ValueError(f"{c.nome}: casos em conjuntos de rigidez diferentes ({', '.join(sorted(conjuntos))}) não "
                         "se superpõem (PLANEJAMENTO 6.4)")
    else:
        conjunto = usados[0].conjunto
    if c.finalidade in (cb.CARACTERISTICA, cb.FREQUENTE, cb.QUASE_PERMANENTE) and conjunto.startswith("ELU"):
        avisos += (f"G06-ELS-CONJUNTO: {c.nome} de serviço com os casos resolvidos na rigidez {conjunto}",)
    return usados, conjunto, avisos


def conferir(resultados: dict[str, ss.ResultadoSnapshot], c: CombinacaoAnalise) -> tuple[str, tuple[str, ...]]:
    """(conjunto, avisos) da combinação, com as mesmas recusas de `combinar`, sem somar a grelha (PG.2, 28/11/2026:
    a leitura dos esforços de cada viga chamava `combinar` só pelo conjunto e pelos avisos, somando o pavimento
    inteiro por viga e por combinação; 20 % das vigas da OBRA-5)."""
    _usados, conjunto, avisos = _conferir_superposicao(resultados, c)
    return conjunto, avisos


def combinar(resultados: dict[str, ss.ResultadoSnapshot], c: CombinacaoAnalise) -> ResultadoCombinado:
    """Superposição dos resultados dos casos (mesmo snapshot e mesmo conjunto de rigidez)."""
    usados, conjunto, avisos = _conferir_superposicao(resultados, c)
    fat = [f for _n, f in c.parcelas]
    return ResultadoCombinado(c, usados[0].hash_snapshot, conjunto,
                              _soma([r.deslocamentos for r in usados], fat), _soma([r.reacoes for r in usados], fat),
                              _soma([r.esforcos for r in usados], fat), avisos,
                              _soma([r.cascas for r in usados], fat))


# --- esforços ao longo da barra ---------------------------------------------------------------------------------
def _indice(snap: ct.AnalysisSnapshot) -> dict:
    """Barras, offsets e cargas por barra e caso do snapshot, montados uma vez e guardados na instância (fora dos
    campos: não entram no hash nem na igualdade). 22/11/2026, travamento ao dimensionar: as buscas lineares em cada
    estação de cada barra (barra pelo id, todas as cargas do snapshot) custavam minutos por pavimento."""
    idx = snap.__dict__.get("_indice_combinacoes")
    if idx is None:
        barras: dict = {}
        for b in snap.barras:
            barras.setdefault(b.id, b)
        cargas: dict = {}
        for c in snap.cargas:
            cargas.setdefault((c.barra_id, c.caso), []).append(c)
        concentradas: dict = {}
        for c in snap.cargas_concentradas:
            concentradas.setdefault((c.barra_id, c.caso), []).append(c)
        secoes: dict = {}
        for x in snap.secoes:                     # PG.31: o primeiro com o id, como a busca linear
            secoes.setdefault(x.id, x)
        idx = {"barras": barras, "offsets": {o.id: o for o in snap.offsets}, "cargas": cargas,
               "concentradas": concentradas, "secoes": secoes, "nos": None}
        object.__setattr__(snap, "_indice_combinacoes", idx)
    return idx


def _barra(snap: ct.AnalysisSnapshot, barra_id: str) -> ct.BarraAnalitica:
    b = _indice(snap)["barras"].get(barra_id)
    return b if b is not None else next(x for x in snap.barras if x.id == barra_id)


def _comprimento(snap: ct.AnalysisSnapshot, b: ct.BarraAnalitica) -> float:
    return ss._comprimento(snap, b, _indice(snap)["offsets"])


def comprimento(snap: ct.AnalysisSnapshot, barra_id: str) -> float:
    return _comprimento(snap, _barra(snap, barra_id))


def _local(v, eixos) -> tuple[float, float, float]:
    return tuple(sum(v[k] * e[k] for k in range(3)) for e in eixos)


def _cargas_locais(snap, barra_id: str, caso: str, eixos, L: float):
    """[(a, b, q_local)] uniformes e [(p, F_local, M_local)] concentradas do caso na barra."""
    idx = _indice(snap)
    # IU.F7 (05/12/2026): as mesmas cargas locais servem a todas as estações da barra no caso; guardadas no índice do
    # snapshot pela barra, caso, eixos e L (mesma conta, mesmos números; o visualizador de esforços pedia 5 vezes)
    memo = idx.setdefault("cargas_locais", {})
    chave = (barra_id, caso, eixos, L)
    if chave in memo:
        return memo[chave]
    unif, pont = [], []
    for c in idx["cargas"].get((barra_id, caso), ()):
        a, b = c.trecho if c.trecho is not None else (0.0, L)
        unif.append((a, min(b, L), _local(c.q, eixos)))
    for c in idx["concentradas"].get((barra_id, caso), ()):
        pont.append((min(c.posicao, L), _local(c.forca, eixos), _local(c.momento, eixos)))
    memo[chave] = (tuple(unif), tuple(pont))        # tuplas: a mesma entrada vai a todos, ninguém altera
    return memo[chave]


def _no_ponto(F, M, x, unif, pont, lado) -> tuple[float, ...]:
    fx, fy, fz = F
    mx, my, mz = M
    # (−x·e1) × Fi = (0, x·Fz, −x·Fy)
    my, mz = my + x * fz, mz - x * fy

    def junta(p, f, m=(0.0, 0.0, 0.0)):
        nonlocal fx, fy, fz, mx, my, mz
        d = p - x                                  # (d·e1) × F = (0, −d·Fz, d·Fy)
        fx, fy, fz = fx + f[0], fy + f[1], fz + f[2]
        mx, my, mz = mx + m[0], my - d * f[2] + m[1], mz + d * f[1] + m[2]
    for a, b, q in unif:
        fim = min(b, x)
        if fim > a:
            comp = fim - a
            junta(a + comp / 2, tuple(qq * comp for qq in q))
    for p, f, m in pont:
        if p < x - TOL_X or (lado == "dir" and p <= x + TOL_X):
            junta(p, f, m)
    return (-fx, -fy, -fz, -mx, -my, -mz)


def _confere(snap: ct.AnalysisSnapshot, resultado: ss.ResultadoSnapshot) -> None:
    if resultado.hash_snapshot != snap.hash:
        raise ValueError(f"caso {resultado.caso}: resultado de outro snapshot")


def esforcos_na_estacao(snap: ct.AnalysisSnapshot, resultado: ss.ResultadoSnapshot, est: Estacao) -> tuple:
    """(N, Vy, Vz, T, My, Mz) na estação, eixos locais da barra, para um caso resolvido."""
    _confere(snap, resultado)
    if est.no_peso is not None and any(k.articulado for k in snap.casos if k.id == resultado.caso):
        est = est.no_peso
    b = _barra(snap, est.barra)
    eixos = resultado.eixos[b.id]
    L = _comprimento(snap, b)
    unif, pont = _cargas_locais(snap, b.id, resultado.caso, eixos, L)
    f = resultado.esforcos[b.id]
    s = _no_ponto(f[0:3], f[3:6], est.x, unif, pont, est.lado)
    if b.id in resultado.normais:
        # S.11e2 (P-Δ, ADR-0015): as forças da ponta i já trazem o cortante geométrico N·Δ/L, mas o transporte até x
        # pela geometria indeformada não põe o binário N·(v(x) − v_i), linear em x na matriz «corda». Em x = L o
        # esforço tem de ser o da ponta j (convenção da estação: S(L) = f_j); a diferença entra na proporção x/L
        s_l = _no_ponto(f[0:3], f[3:6], L, unif, pont, "esq")
        s = tuple(v + (est.x / L) * (fj - vl) for v, fj, vl in zip(s, f[6:12], s_l))
    return s



def _soma_python(termos):
    """O `sum(termos)` do Python (CPython 3.12+) elemento a elemento, para floats do Python: começa no inteiro 0 (o 1º
    termo entra como 0.0 + x, que tira o sinal do zero), soma compensada de Neumaier nos seguintes e a correção no fim
    só se não nula e finita."""
    import numpy as np
    f_res = 0.0 + termos[0]
    c_res = np.zeros_like(f_res)
    for x in termos[1:]:
        t = f_res + x
        c_res = c_res + np.where(np.abs(f_res) >= np.abs(x), (f_res - t) + x, (x - t) + f_res)
        f_res = t
    return np.where((c_res != 0.0) & np.isfinite(c_res), f_res + c_res, f_res)


def _locais_em_bloco(V, E):
    """`_local(v, eixos)` de muitas cargas: V (n × 3) no global, E (n × 3 × 3) os eixos da barra de cada uma; cada
    componente local pela soma do `sum()` do Python (`_soma_python`) dos três produtos, na mesma ordem."""
    import numpy as np
    return np.column_stack([_soma_python([V[:, i] * E[:, k, i] for i in range(3)]) for k in range(3)])


def _so_floats(valores) -> bool:
    """Os valores são float ou int do Python (o `sum()` só compensa float exato; int vira float como no numpy)."""
    return set(map(type, valores)) <= {float, int}


def _preparo_do_bloco(snap: ct.AnalysisSnapshot, grupos) -> dict:
    """VE.27: o que `esforcos_em_bloco` usa e só depende das barras e das estações (serve a todos os casos): barras,
    comprimentos, estações por barra e a posição e o lado de cada estação."""
    import numpy as np
    n_total = sum(len(e) for _b, e in grupos)
    ng = len(grupos)
    barras = [_barra(snap, barra_id) for barra_id, _e in grupos]
    Ls = [_comprimento(snap, b) for b in barras]
    contagem = np.array([len(e) for _b, e in grupos], dtype=np.intp)
    inicio = np.zeros(ng + 1, dtype=np.intp)
    np.cumsum(contagem, out=inicio[1:])
    return {"ids": [b.id for b in barras], "Ls": Ls, "L_g": np.array(Ls, dtype=np.float64), "contagem": contagem,
            "inicio": inicio, "quem": np.repeat(np.arange(ng, dtype=np.intp), contagem),
            "x": np.fromiter((est.x for _b, ests in grupos for est in ests), dtype=np.float64, count=n_total),
            "direito": np.fromiter((est.lado == "dir" for _b, ests in grupos for est in ests), dtype=bool,
                                   count=n_total)}


def esforcos_em_bloco(snap: ct.AnalysisSnapshot, resultado: ss.ResultadoSnapshot, grupos, preparo: dict | None = None):
    """`esforcos_na_estacao` de muitas estações de muitas barras de um caso de uma vez: matriz numpy n × 6
    (N, Vy, Vz, T, My, Mz), as linhas na ordem dos `grupos` = [(barra_id, estações)]. VE.6 (16/12/2026): abrir o pórtico
    da OBRA-7 no visualizador fazia 3,2 milhões de `junta` em Python (dez cargas por estação).

    As mesmas contas de `_no_ponto` na mesma ordem, em vetores (IEEE, sem fusão): o transporte das forças da ponta i,
    cada carga uniforme (até x, pela resultante no meio do trecho) e cada concentrada (antes de x, ou em x do lado
    «dir») por «+=» na ordem dela, só onde entra, inclusive o «+ 0» do momento das uniformes; o P-Δ da barra com
    normal (S.11e2) pela diferença na ponta j feita como antes. Bit a bit igual, com o sinal do zero (teste
    `test_esforcos_em_bloco_iguais_a_um_a_um`).

    VE.8 (16/12/2026): as cargas locais de todas as barras numa conta só (`_locais_em_bloco`, a mesma soma do `_local`)
    e só as estações que cada carga alcança tocadas (antes, todas as da barra com `np.where`); abrir o pórtico da
    OBRA-7 fazia 240 mil `_local` em Python e ~100 rodadas de máscaras sobre as vigas de muitas cargas.

    VE.27 (22/12/2026): `preparo` é um dicionário do chamador, um por (`snap`, `grupos`), onde fica o que não muda de um
    caso para outro (`_preparo_do_bloco`). Era a maior parte da conta, refeita na 1ª visita a cada caso: o pico na troca
    para um caso que nenhuma combinação visitada usa (os de protensão)."""
    import numpy as np
    _confere(snap, resultado)
    if not any(len(e) for _b, e in grupos):
        return np.zeros((0, 6), dtype=np.float64)
    prep = preparo if preparo is not None else {}
    if not prep:
        prep.update(_preparo_do_bloco(snap, grupos))
    ids, Ls, L_g, contagem, inicio, quem, x, direito = (
        prep[k] for k in ("ids", "Ls", "L_g", "contagem", "inicio", "quem", "x", "direito"))
    idx_snap = _indice(snap)
    caso = resultado.caso
    ng = len(grupos)
    eixos_g = [resultado.eixos[b] for b in ids]
    F0s = [resultado.esforcos[b][0:6] for b in ids]
    difs = {}
    for g, b in enumerate(ids) if resultado.normais else ():
        if b in resultado.normais:
            f, L = resultado.esforcos[b], Ls[g]
            unif, pont = _cargas_locais(snap, b, caso, eixos_g[g], L)
            s_l = _no_ponto(f[0:3], f[3:6], L, unif, pont, "esq")
            difs[g] = tuple(fj - vl for fj, vl in zip(f[6:12], s_l))
    # cargas, por barra e na ordem dela: uniformes (a, b, vx, vy, vz) no global e concentradas (p, Fx, Fy, Fz, Mx, My,
    # Mz), em listas planas (o tipo de cada valor é conferido de uma vez); `gj*` = (barra, ordem na barra)
    U, C, gjU, gjC = [], [], [], []
    cargas, concentradas = idx_snap["cargas"], idx_snap["concentradas"]
    for g, b in enumerate(ids):
        chave = (b, caso)
        for j, c in enumerate(cargas.get(chave, ())):
            a, bb = c.trecho if c.trecho is not None else (0.0, Ls[g])
            U += (a, bb, *c.q)
            gjU.append((g, j))
        for j, c in enumerate(concentradas.get(chave, ())):
            C += (c.posicao, *c.forca, *c.momento)
            gjC.append((g, j))
    # os eixos são os mesmos em todos os casos: a matriz deles só é refeita se os objetos mudarem
    eixos_np = prep.get("eixos")
    if eixos_np is None or len(eixos_np[0]) != ng or not all(map(_is, eixos_np[0], eixos_g)):
        planos = list(chain.from_iterable(chain.from_iterable(eixos_g)))
        if not _so_floats(planos):
            return _esforcos_em_bloco_por_barra(snap, resultado, grupos)
        eixos_np = prep["eixos"] = (eixos_g, np.array(planos, dtype=np.float64).reshape(ng, 3, 3))
    if not (_so_floats(U) and _so_floats(C)):
        return _esforcos_em_bloco_por_barra(snap, resultado, grupos)
    E_g = eixos_np[1]
    F0 = np.array(F0s, dtype=np.float64)[quem]
    fx, fy, fz, mx, my, mz = (F0[:, k].copy() for k in range(6))
    my, mz = my + x * fz, mz - x * fy

    def rodadas(gj):
        """Para a j-ésima carga de cada barra (j = 0, 1, ...): a linha da carga e as estações da barra dela. Na ordem
        das cargas da barra (cada estação recebe as cargas na ordem delas, como no `_no_ponto`)."""
        gs_todos, js = gj[:, 0], gj[:, 1]
        com = contagem[gs_todos] > 0
        ordem = np.argsort(js, kind="stable")
        ordem = ordem[com[ordem]]
        js_o = js[ordem]
        cortes = np.flatnonzero(np.diff(js_o)) + 1
        for bloco in np.split(ordem, cortes):
            if not len(bloco):
                continue
            gs = gs_todos[bloco]
            reps = contagem[gs]
            idx = np.repeat(inicio[gs] - np.concatenate(([0], np.cumsum(reps)[:-1])), reps) + np.arange(reps.sum())
            yield idx, np.repeat(bloco, reps)

    def junta(idx, p, f, m):
        d = p - x[idx]
        fx[idx] = fx[idx] + f[0]
        fy[idx] = fy[idx] + f[1]
        fz[idx] = fz[idx] + f[2]
        mx[idx] = mx[idx] + m[0]
        my[idx] = my[idx] - d * f[2] + m[1]
        mz[idx] = mz[idx] + d * f[1] + m[2]

    if U:
        Ua = np.array(U, dtype=np.float64).reshape(-1, 5)
        gj = np.array(gjU, dtype=np.intp)
        gU = gj[:, 0]
        LU = L_g[gU]
        bU = np.where(LU < Ua[:, 1], LU, Ua[:, 1])                     # min(b, L)
        qU = _locais_em_bloco(Ua[:, 2:5], E_g[gU])
        for idx, linha in rodadas(gj):
            a, b, xi = Ua[linha, 0], bU[linha], x[idx]
            fim = np.where(xi < b, xi, b)                              # min(b, x)
            tem = fim > a
            idx, linha, a, fim = idx[tem], linha[tem], a[tem], fim[tem]
            comp = fim - a
            zero = np.zeros_like(comp)
            q = qU[linha]
            junta(idx, a + comp / 2, (q[:, 0] * comp, q[:, 1] * comp, q[:, 2] * comp), (zero, zero, zero))
    if C:
        Ca = np.array(C, dtype=np.float64).reshape(-1, 7)
        gj = np.array(gjC, dtype=np.intp)
        gC = gj[:, 0]
        LC = L_g[gC]
        pC = np.where(LC < Ca[:, 0], LC, Ca[:, 0])                     # min(posição, L)
        FC = _locais_em_bloco(Ca[:, 1:4], E_g[gC])
        MC = _locais_em_bloco(Ca[:, 4:7], E_g[gC])
        for idx, linha in rodadas(gj):
            p, xi = pC[linha], x[idx]
            tem = (p < xi - TOL_X) | (direito[idx] & (p <= xi + TOL_X))
            idx, linha = idx[tem], linha[tem]
            junta(idx, pC[linha], FC[linha].T, MC[linha].T)
    S = np.column_stack([-fx, -fy, -fz, -mx, -my, -mz])
    if difs:
        Lq = L_g[quem]
        sel = np.isin(quem, list(difs))
        D = np.array([difs.get(g, (0.0,) * 6) for g in range(ng)], dtype=np.float64)[quem]
        S = np.where(sel[:, None], S + (x / Lq)[:, None] * D, S)
    return S


def _esforcos_em_bloco_por_barra(snap: ct.AnalysisSnapshot, resultado: ss.ResultadoSnapshot, grupos):
    """O caminho barra a barra de `esforcos_em_bloco` (cargas ou eixos fora de float do Python: lá o `sum()` não
    compensa e a conta em vetor não seria a mesma)."""
    import numpy as np
    linhas = []
    for barra_id, ests in grupos:
        linhas += esforcos_nas_estacoes(snap, resultado, barra_id, ests)
    return np.array(linhas, dtype=np.float64).reshape(-1, 6)


def _cargas_por_barra(snap: ct.AnalysisSnapshot) -> tuple[dict, dict]:
    """Cargas distribuídas e concentradas por barra (todos os casos), na ordem do snapshot, guardadas no índice."""
    idx = _indice(snap)
    if "por_barra" not in idx:
        por_barra: dict = {}
        for c in snap.cargas:
            por_barra.setdefault(c.barra_id, []).append(c)
        conc_barra: dict = {}
        for c in snap.cargas_concentradas:
            conc_barra.setdefault(c.barra_id, []).append(c)
        idx["por_barra"] = (por_barra, conc_barra)
    return idx["por_barra"]


def esforcos_nas_estacoes(snap: ct.AnalysisSnapshot, resultado: ss.ResultadoSnapshot, barra_id: str,
                          ests) -> list[tuple]:
    """`esforcos_na_estacao` de várias estações da mesma barra, com o comprimento e as cargas locais do caso montados
    uma vez (PG.17, mesmas contas na mesma ordem: resultado bit a bit igual)."""
    _confere(snap, resultado)
    b = _barra(snap, barra_id)
    eixos = resultado.eixos[b.id]
    L = _comprimento(snap, b)
    unif, pont = _cargas_locais(snap, b.id, resultado.caso, eixos, L)
    f = resultado.esforcos[b.id]
    normal = b.id in resultado.normais
    s_l = _no_ponto(f[0:3], f[3:6], L, unif, pont, "esq") if normal else None
    saida = []
    for est in ests:
        s = _no_ponto(f[0:3], f[3:6], est.x, unif, pont, est.lado)
        if normal:                                     # S.11e2: como em esforcos_na_estacao
            s = tuple(v + (est.x / L) * (fj - vl) for v, fj, vl in zip(s, f[6:12], s_l))
        saida.append(s)
    return saida


def estacoes(snap: ct.AnalysisSnapshot, barra_id: str,
             divisoes: int = int(cr.POR_CHAVE["analise_divisoes_barra"].padrao)) -> list[Estacao]:
    """Pontas, malha de `divisoes` trechos (critério analise_divisoes_barra), pontos de carga concentrada (esq e dir,
    também nas pontas: a carga em L entra em "dir" e fica fora de "esq") e cortes das cargas parciais."""
    b = _barra(snap, barra_id)
    L = _comprimento(snap, b)
    xs = {round(L * k / divisoes, 9) for k in range(divisoes + 1)}
    por_barra, conc_barra = _cargas_por_barra(snap)    # PG.17: só as cargas da barra, sem varrer o snapshot todo
    for c in por_barra.get(barra_id, ()):
        if c.trecho is not None:
            xs |= {round(min(t, L), 9) for t in c.trecho}
    duplos = {round(min(c.posicao, L), 9) for c in conc_barra.get(barra_id, ())}
    duplos = {min(max(p, 0.0), round(L, 9)) for p in duplos}
    saida = []
    xs = {min(max(x, 0.0), round(L, 9)) for x in xs}
    for x in sorted(xs | duplos):
        if x in duplos:
            saida += [Estacao(barra_id, x, "esq"), Estacao(barra_id, x, "dir")]
        else:
            saida.append(Estacao(barra_id, x, "dir" if x >= L - TOL_X else "esq"))
    return saida


# --- S.4b: deslocamento ao longo da barra -------------------------------------------------------------------------
GAUSS2 = ((-1.0 / 3 ** 0.5, 1.0), (1.0 / 3 ** 0.5, 1.0))     # Gauss–Legendre de 2 pontos: exato até o grau 3


def _green_biengastada(x: float, a: float, L: float) -> float:
    """Flecha em x de uma barra biengastada de comprimento L por força unitária em a, vezes EI (Roark's Formulas for
    Stress and Strain, 7.ª ed., tabela 8.1, caso 1e; Timoshenko & Gere, *Mecânica dos Sólidos*, cap. 7): com b = L − a,
    para x ≤ a, y = b²·x²·(3a·L − 3a·x − b·x)/(6·L³); para x > a, a simetria troca (x, a) por (L − x, L − a)."""
    if x > a:
        x, a = L - x, L - a
    b = L - a
    return b * b * x * x * (3 * a * L - 3 * a * x - b * x) / (6 * L ** 3)


def _green_momento(x: float, a: float, L: float) -> float:
    """Flecha em x da barra biengastada por momento unitário em a, vezes EI: pela reciprocidade de Maxwell-Betti é a derivada em a de
    `_green_biengastada`, positiva para o momento que gira no sentido de dy/dx."""
    if x > a:
        return -_green_momento(L - x, L - a, L)
    b = L - a
    return b * x * x * (b * (3 * L - 2 * x) - 2 * (3 * a * L - 2 * a * x - L * x)) / (6 * L ** 3)


def _momento_no_vao(p: float, m, L: float) -> bool:
    """O momento concentrado que a flecha no vão não sabe levar. Na ponta da barra ele não faz flecha com as pontas presas: o
    efeito já está nos giros dos nós (PRE.6b: a carga além do ponto de apoio da peça pré-moldada)."""
    return TOL_PONTA < p < L - TOL_PONTA and any(abs(v) > 0.0 for v in m)


def _particular(x: float, L: float, unif, pont, k: int, com_momento: bool = False) -> float:
    """Parcela das cargas no vão, com as pontas presas (componente local k = 1 ou 2), vezes EI. O momento concentrado só com
    `com_momento` (dv/dx = θz, dw/dx = −θy); sem ele, a recusa."""
    total = 0.0
    for a, b, q in unif:
        for lo, hi in ((a, min(b, x)), (max(a, x), b)):        # o núcleo de Green é cúbico de cada lado de x
            if hi > lo:
                meio, meia = (lo + hi) / 2, (hi - lo) / 2
                total += sum(w * meia * q[k] * _green_biengastada(x, meio + t * meia, L) for t, w in GAUSS2)
    for p, f, m in pont:
        if _momento_no_vao(p, m, L):
            if not com_momento:
                raise ValueError("S4-FLECHA-MOMENTO: flecha no vão com momento concentrado ainda não feita")
            total += (m[2] if k == 1 else -m[1]) * _green_momento(x, p, L)
        total += f[k] * _green_biengastada(x, p, L)
    return total


def ponto_da_estacao(snap: ct.AnalysisSnapshot, est: Estacao) -> tuple[float, float, float]:
    """Ponto global (m) da estação: x medido no trecho deformável, que vai de (nó i + offset i) a (nó j + offset j)
    (MODELO-ANALITICO 5, a mesma geometria do solver). Com offset horizontal (viga ligada ao pilar fora do eixo no
    pórtico), o ponto físico difere da interpolação entre os nós; o leitor das vigas (V.1c) projeta este ponto no eixo
    da viga. Só geometria: não depende do caso."""
    idx = _indice(snap)                                 # PG.17: a barra e os offsets pelo índice, sem busca linear
    b = idx["barras"].get(est.barra)
    if b is None:
        raise ValueError(f"barra {est.barra} não está no snapshot")
    if b.tipo == "elo_rigido":
        raise ValueError(f"barra {b.id}: elo rígido não tem trecho deformável (vira ligação no solver)")
    offsets = idx["offsets"]
    pontas = []
    for no, off in ((b.no_i, b.offset_i), (b.no_j, b.offset_j)):
        n = snap.no(no)
        o = offsets[off].vetor if off else (0.0, 0.0, 0.0)
        pontas.append((n.x + o[0], n.y + o[1], n.z + o[2]))
    a, c = pontas
    L = math.dist(a, c)
    if L <= 0.0:
        raise ValueError(f"barra {b.id} sem comprimento deformável")
    if not -1e-9 <= est.x <= L + 1e-9:
        raise ValueError(f"estação x = {est.x:g} fora do trecho deformável da barra {b.id} (L = {L:g})")
    return tuple(a[k] + (c[k] - a[k]) * est.x / L for k in range(3))



def pontos_das_estacoes(snap: ct.AnalysisSnapshot, barra_id: str, ests) -> list[tuple[float, float, float]]:
    """`ponto_da_estacao` (em float) de várias estações da mesma barra de uma vez (VE.6): as pontas e o comprimento
    uma vez, a mesma conta a + (c − a)·x/L em vetor. Qualquer recusa (barra que falta, elo rígido, sem comprimento,
    estação fora do trecho) vai pelo caminho de antes, que dá o mesmo erro."""
    import numpy as np
    idx = _indice(snap)
    b = idx["barras"].get(barra_id)
    if b is None or b.tipo == "elo_rigido" or not ests:
        return [tuple(float(v) for v in ponto_da_estacao(snap, est)) for est in ests]
    offsets = idx["offsets"]
    pontas = []
    for no, off in ((b.no_i, b.offset_i), (b.no_j, b.offset_j)):
        n = snap.no(no)
        o = offsets[off].vetor if off else (0.0, 0.0, 0.0)
        pontas.append((n.x + o[0], n.y + o[1], n.z + o[2]))
    a, c = pontas
    L = math.dist(a, c)
    xs = [est.x for est in ests]
    if not L > 0.0 or not all(-1e-9 <= x <= L + 1e-9 for x in xs):
        return [tuple(float(v) for v in ponto_da_estacao(snap, est)) for est in ests]
    x = np.array(xs, dtype=np.float64)
    colunas = [(a[k] + (c[k] - a[k]) * x / L).tolist() for k in range(3)]
    return list(zip(*colunas))

def deslocamento_na_estacao(snap: ct.AnalysisSnapshot, resultado: ss.ResultadoSnapshot,
                            est: Estacao, com_momento: bool = False) -> tuple[float, float, float]:
    """(u, v, w) nos eixos locais, m, na estação de um caso resolvido. Pontas do trecho deformável pelos 12 GL locais
    do núcleo (offset pela cinemática de corpo rígido, u_ponta = u_nó + θ × o, e giro próprio da ponta liberada); u linear; v e w pelas funções de forma cúbicas de Hermite com os
    giros (dv/dx = θz, dw/dx = −θy; McGuire, Gallagher & Ziemian, *Matrix Structural Analysis*, 2.ª ed., cap. 4) mais a
    parcela das cargas no vão com as pontas presas (superposição, exata no elemento de Euler-Bernoulli). E·I do
    material e do conjunto do caso; barra com trecho P1 ou girada aos eixos principais é recusada."""
    _confere(snap, resultado)
    b = _barra(snap, est.barra)
    if b.tipo == "elo_rigido" or (b.mola_i is not None and b.mola_i.comprimento) or \
            (b.mola_j is not None and b.mola_j.comprimento):
        raise ValueError(f"S4-FLECHA-BARRA: barra {b.id} com trecho P1 ou elo rígido")
    # PG.31 (11/12/2026): a seção e os nós pelo índice do snapshot (antes, a busca linear nas seções e o dicionário de
    # todos os nós a cada estação: 57 % da 2ª ordem global dos pilares da OBRA-7); os mesmos objetos
    idx = _indice(snap)
    secao = idx["secoes"].get(b.secao_id)
    if secao is None:
        secao = next(x for x in snap.secoes if x.id == b.secao_id)
    if ss._com_iyz(secao):
        if idx["nos"] is None:
            idx["nos"] = {n.id: n for n in snap.nos}      # o último com o id, como o dicionário de antes
    if ss._com_iyz(secao) and not ss._flexao_restrita(b, idx["nos"]):
        raise ValueError(f"S4-FLECHA-BARRA: barra {b.id} com Iyz (eixos principais)")
    eixos = resultado.eixos[b.id]
    L = _comprimento(snap, b)
    _fa, fiy, fiz, _fj = dict(b.modificadores)[resultado.conjunto]
    e = resultado.modulos[b.material_id][0]
    # pontas do trecho deformável nos eixos locais, já com o offset e com os GL liberados (núcleo, condensação)
    d = resultado.locais[b.id]
    ti, gi, tj, gj = d[0:3], d[3:6], d[6:9], d[9:12]
    xi = est.x / L
    n1, n2, n3, n4 = 1 - 3 * xi ** 2 + 2 * xi ** 3, L * (xi - 2 * xi ** 2 + xi ** 3), 3 * xi ** 2 - 2 * xi ** 3, \
        L * (-xi ** 2 + xi ** 3)
    unif, pont = _cargas_locais(snap, b.id, resultado.caso, eixos, L)
    u = ti[0] + (tj[0] - ti[0]) * xi
    v = n1 * ti[1] + n2 * gi[2] + n3 * tj[1] + n4 * gj[2] + _particular(est.x, L, unif, pont, 1, com_momento) / (e * secao.iz * fiz)
    w = n1 * ti[2] - n2 * gi[1] + n3 * tj[2] - n4 * gj[1] + _particular(est.x, L, unif, pont, 2, com_momento) / (e * secao.iy * fiy)
    return (u, v, w)



def _green_vetor(x, a, L, den):
    """`_green_biengastada` em vetores (numpy) de x, a e L, com `den` = 6·L³ feito antes pelo `**` do Python: as
    mesmas operações na mesma ordem, a troca pela simetria onde x > a."""
    import numpy as np
    troca = x > a
    x, a = np.where(troca, L - x, x), np.where(troca, L - a, a)
    b = L - a
    return b * b * x * x * (3 * a * L - 3 * a * x - b * x) / den


def _preparo_da_barra(snap, b):
    """VE.11: a parte de `_preparo_deslocamento` que só depende da barra (recusas por elo rígido, trecho P1 e Iyz;
    seção e comprimento), guardada no índice do snapshot: o visualizador prepara cada barra em cada caso (160 mil vezes
    na 06-LAZER da OBRA-7). Devolve (seção, L, 6·L³) ou a exceção da recusa (a mesma de antes)."""
    memo = _indice(snap).setdefault("preparo_barra", {})
    r = memo.get(b.id)
    if r is not None and r[0] is b:
        return r[1]
    try:
        if b.tipo == "elo_rigido" or (b.mola_i is not None and b.mola_i.comprimento) or \
                (b.mola_j is not None and b.mola_j.comprimento):
            raise ValueError(f"S4-FLECHA-BARRA: barra {b.id} com trecho P1 ou elo rígido")
        idx = _indice(snap)
        secao = idx["secoes"].get(b.secao_id)
        if secao is None:
            secao = next(x for x in snap.secoes if x.id == b.secao_id)
        if ss._com_iyz(secao):
            if idx["nos"] is None:
                idx["nos"] = {n.id: n for n in snap.nos}
        if ss._com_iyz(secao) and not ss._flexao_restrita(b, idx["nos"]):
            raise ValueError(f"S4-FLECHA-BARRA: barra {b.id} com Iyz (eixos principais)")
        L = _comprimento(snap, b)
        saida = (secao, L, 6 * L ** 3, dict(b.modificadores))
    except ValueError as e:
        saida = e
    memo[b.id] = (b, saida)
    return saida


def _preparo_deslocamento(snap, resultado, b):
    """O que `deslocamento_na_estacao` monta por barra e caso (as mesmas recusas, inclusive a do momento concentrado,
    que lá sai em qualquer estação): (L, 6·L³, d locais, E·Iz·fiz, E·Iy·fiy, cargas uniformes, concentradas)."""
    pb = _preparo_da_barra(snap, b)
    if isinstance(pb, ValueError):
        raise ValueError(*pb.args)
    secao, L, den, mods = pb
    eixos = resultado.eixos[b.id]
    _fa, fiy, fiz, _fj = mods[resultado.conjunto]
    e = resultado.modulos[b.material_id][0]
    idx = _indice(snap)
    if (b.id, resultado.caso) in idx["cargas"] or (b.id, resultado.caso) in idx["concentradas"]:
        unif, pont = _cargas_locais(snap, b.id, resultado.caso, eixos, L)
    else:
        unif = pont = ()                        # o que `_cargas_locais` devolve sem carga (sem a chave de memória)
    for p, _f, m in pont:
        if _momento_no_vao(p, m, L):
            raise ValueError("S4-FLECHA-MOMENTO: flecha no vão com momento concentrado ainda não feita")
    eiz, eiy = e * secao.iz * fiz, e * secao.iy * fiy
    if eiz == 0 or eiy == 0:                    # lá, a divisão por E·I nulo (barra sem inércia numa direção)
        raise ZeroDivisionError("float division by zero")
    return L, den, resultado.locais[b.id], eiz, eiy, unif, pont


def _barras_preparadas(snap, grupos) -> list:
    """VE.11: [(barra_id, estações, barra, seção, L, 6·L³, modificadores)] das barras dos `grupos` com estações que
    `_preparo_da_barra` aceita, guardado pelos `grupos` (o visualizador pede os mesmos para todos os casos)."""
    memo = _indice(snap).setdefault("barras_preparadas", {})
    g = memo.get(id(grupos))
    if g is not None and g[0] is grupos:
        return g[1]
    saida = []
    for barra_id, ests in grupos:
        if not ests:
            continue
        b = _barra(snap, barra_id)
        pb = _preparo_da_barra(snap, b)
        if isinstance(pb, ValueError):
            continue
        saida.append((barra_id, ests, b, *pb))
    if isinstance(grupos, tuple):              # só tupla (não muda depois de guardada); a mais recente
        memo.clear()
        memo[id(grupos)] = (grupos, saida)
    return saida


def _estacoes_da_barra(snap, ests, L):
    """VE.11: x, x/L, (x/L)² e (x/L)³ (potências pelo `**` do Python, como antes) das estações de uma barra, guardados
    pelas estações (as mesmas em todos os casos)."""
    memo = _indice(snap).setdefault("estacoes_desl", {})
    g = memo.get(id(ests))
    if g is not None and g[0] is ests and g[1] == L:
        return g[2]
    xs, xis, p2, p3 = [], [], [], []
    for est in ests:
        xi = est.x / L
        xs.append(est.x)
        xis.append(xi)
        p2.append(xi ** 2)
        p3.append(xi ** 3)
    memo[id(ests)] = (ests, L, (xs, xis, p2, p3))
    return xs, xis, p2, p3


def _preparos_em_bloco(snap, resultado, grupos):
    """VE.11 (16/12/2026): `_preparo_deslocamento` de todas as barras dos `grupos` (as que têm estações), com as cargas
    locais de todas numa conta só (`_locais_em_bloco`, a mesma soma do `_local`; antes, um `_local` em Python por
    carga e por caso: ~0,3 s na 06-LAZER da OBRA-7). [(barra_id, estações, preparo)] das aceitas, na ordem; as
    recusadas (as mesmas de `_preparo_deslocamento`) ficam de fora. None se algum eixo ou carga não for float do Python
    (lá o `sum()` não compensa): quem chama vai barra a barra."""
    import numpy as np
    idx = _indice(snap)
    caso, conjunto = resultado.caso, resultado.conjunto
    cands, U, C, eixos_u, eixos_c, todos_eixos = [], [], [], [], [], []
    for barra_id, ests, b, secao, L, den, mods in _barras_preparadas(snap, grupos):
        eixos = resultado.eixos[b.id]
        _fa, fiy, fiz, _fj = mods[conjunto]
        e = resultado.modulos[b.material_id][0]
        eiz, eiy = e * secao.iz * fiz, e * secao.iy * fiy
        if eiz == 0 or eiy == 0:                # a divisão por E·I nulo: recusada
            continue
        unif = idx["cargas"].get((b.id, caso), ())
        pont = idx["concentradas"].get((b.id, caso), ())
        for c in unif:
            a, bb = c.trecho if c.trecho is not None else (0.0, L)
            U.append((a, min(bb, L)))
            eixos_u.append(eixos)
            todos_eixos.append(c.q)
        for c in pont:
            C.append(min(c.posicao, L))
            eixos_c.append(eixos)
            todos_eixos += (c.forca, c.momento)
        todos_eixos.append(eixos[0])
        todos_eixos.append(eixos[1])
        todos_eixos.append(eixos[2])
        cands.append((barra_id, ests, L, den, resultado.locais[b.id], eiz, eiy, len(unif), len(pont)))
    if not _so_floats(v for linha in todos_eixos for v in linha):
        return None
    if U:
        qs = [c.q for bid, _e, *_r in cands for c in idx["cargas"].get((bid, caso), ())]
        qU = _locais_em_bloco(np.array(qs, dtype=np.float64).reshape(-1, 3),
                              np.array(eixos_u, dtype=np.float64).reshape(-1, 3, 3)).tolist()
    if C:
        Ec = np.array(eixos_c, dtype=np.float64).reshape(-1, 3, 3)
        concs = [c for bid, _e, *_r in cands for c in idx["concentradas"].get((bid, caso), ())]
        fC = _locais_em_bloco(np.array([c.forca for c in concs], dtype=np.float64).reshape(-1, 3), Ec).tolist()
        mC = _locais_em_bloco(np.array([c.momento for c in concs], dtype=np.float64).reshape(-1, 3), Ec).tolist()
    aceitos, iu, ic = [], 0, 0
    for barra_id, ests, L, den, d, eiz, eiy, nu, npt in cands:
        unif = tuple((U[k][0], U[k][1], tuple(qU[k])) for k in range(iu, iu + nu))
        pont = tuple((C[k], tuple(fC[k]), tuple(mC[k])) for k in range(ic, ic + npt))
        iu += nu
        ic += npt
        if any(_momento_no_vao(p, m, L) for p, _f, m in pont):
            continue                            # momento concentrado: recusada, como em `_preparo_deslocamento`
        aceitos.append((barra_id, ests, (L, den, d, eiz, eiy, unif, pont)))
    return aceitos


def deslocamentos_em_bloco(snap: ct.AnalysisSnapshot, resultado: ss.ResultadoSnapshot, grupos) -> dict:
    """{barra_id: [(u, v, w), ...]} de `deslocamentos_em_vetores` (ver lá)."""
    ids, contagens, uvw = deslocamentos_em_vetores(snap, resultado, grupos)
    trios = list(zip(*(uvw[:, k].tolist() for k in range(3)))) if len(ids) else []
    saida, i = {}, 0
    for bid, n in zip(ids, contagens):
        saida[bid] = trios[i:i + n]
        i += n
    return saida


def deslocamentos_em_vetores(snap: ct.AnalysisSnapshot, resultado: ss.ResultadoSnapshot, grupos):
    """`deslocamento_na_estacao` de muitas estações de muitas barras de um caso de uma vez (VE.6, 16/12/2026: o
    visualizador pedia estação a estação e cada uma refazia a barra, a seção, os eixos, o comprimento e as cargas).
    `grupos` = [(barra_id, estações)]; devolve (ids das barras aceitas, nº de estações de cada, matriz n × 3 de
    (u, v, w) nas estações delas, em fila; VE.11: em vetores, sem uma tupla por estação); as recusadas
    (`deslocamento_na_estacao` daria ValueError, ou a divisão por E·I nulo, em toda estação delas) ficam de fora.

    As mesmas contas na mesma ordem, em vetores numpy (IEEE, sem fusão): resultado bit a bit igual, inclusive o sinal
    do zero (teste `test_deslocamentos_em_bloco_iguais_a_um_a_um`). As potências (xi², xi³, L³) pelo `**` do Python,
    como antes; a soma dos 2 pontos de Gauss pelo `sum()` do Python (0 + 1º termo, Neumaier no 2º, a correção no fim
    só se não nula e finita); cada carga entra por «+=» na ordem dela, só onde existe."""
    import numpy as np
    _confere(snap, resultado)
    aceitos = _preparos_em_bloco(snap, resultado, grupos)
    if aceitos is None:                         # números fora de float do Python: barra a barra, como antes
        aceitos = []
        for barra_id, ests in grupos:
            if not ests:
                continue
            try:
                aceitos.append((barra_id, ests, _preparo_deslocamento(snap, resultado, _barra(snap, barra_id))))
            except (ValueError, ZeroDivisionError):
                continue
    if not aceitos:
        return [], [], np.zeros((0, 3), dtype=np.float64)
    xs_, xi_, p2_, p3_ = [], [], [], []
    for _bid, ests, preparo in aceitos:
        a, b_, c_, d_ = _estacoes_da_barra(snap, ests, preparo[0])
        xs_ += a
        xi_ += b_
        p2_ += c_
        p3_ += d_
    uvw = _deslocamentos_dos_preparos(aceitos, *(np.array(v, dtype=np.float64) for v in (xs_, xi_, p2_, p3_)))
    return [a[0] for a in aceitos], [len(a[1]) for a in aceitos], uvw


def _deslocamentos_dos_preparos(aceitos, x, xi, p2, p3):
    """A conta de `deslocamentos_em_vetores` com os preparos das barras feitos: `aceitos` = [(barra_id, estações (só o
    número delas conta), `_preparo_deslocamento`)] e x, x/L, (x/L)², (x/L)³ de todas as estações delas, em fila (as
    potências pelo `**` do Python). PG.60: o γz em vetores guarda as estações em matriz."""
    import numpy as np

    def vetor(valores):
        return np.array(valores, dtype=np.float64)

    def cargas(lista_de):
        """(barra, ordem na barra) e as cargas de todas as barras, barra a barra."""
        quais = [(g, j) for g, a in enumerate(aceitos) for j in range(len(a[2][lista_de]))]
        dono, ordem = np.array(quais, dtype=np.intp).reshape(-1, 2).T
        return dono, ordem, [q for a in aceitos for q in a[2][lista_de]]
    du, ju, qu = cargas(5)
    dc, jc, qc = cargas(6)
    return _deslocamentos_em_matriz(
        np.array([len(a[1]) for a in aceitos], dtype=np.int64), vetor([a[2][0] for a in aceitos]),
        vetor([a[2][1] for a in aceitos]), vetor([a[2][2][:12] for a in aceitos]).reshape(-1, 12),
        vetor([a[2][3] for a in aceitos]), vetor([a[2][4] for a in aceitos]),
        (du, ju, vetor([q[0] for q in qu]), vetor([q[1] for q in qu]), vetor([q[2] for q in qu]).reshape(-1, 3)),
        (dc, jc, vetor([q[0] for q in qc]), vetor([q[1] for q in qc]).reshape(-1, 3)), x, xi, p2, p3)


def _deslocamentos_em_matriz(cont, Ls, dens, ds, eiz, eiy, unif, pont, x, xi, p2, p3):
    """`_deslocamentos_dos_preparos` com os preparos em matrizes (PG.71): por barra, o número de estações, L, 6·L³, os 12
    deslocamentos locais, E·Iz e E·Iy; `unif` = (barra, ordem na barra, começo, fim, q local) e `pont` = (barra, ordem na
    barra, posição, força local) das cargas, barra a barra e na ordem de cada uma."""
    import numpy as np
    quem = np.repeat(np.arange(len(cont), dtype=np.intp), cont)
    L, den, D = Ls[quem], dens[quem], ds[quem]
    ti, gi, tj, gj = D[:, 0:3], D[:, 3:6], D[:, 6:9], D[:, 9:12]
    EIz, EIy = eiz[quem], eiy[quem]

    # VE.11 (16/12/2026): as cargas de cada nível j (a j-ésima carga de cada barra que a tem) só nas estações das
    # barras que a têm, e a função de Green de cada parcela feita uma vez para as duas direções (antes, cada nível
    # percorria todas as estações de todas as barras e montava as tabelas da carga barra a barra em Python, duas vezes:
    # a grelha da 06-LAZER da OBRA-7 levava ~1 s só nisto na 1ª troca para D). Mesmas contas, na mesma ordem, em cada
    # estação: ((w·meia)·q)·G e a soma de Gauss como antes; o «+» de cada carga na ordem dela.
    inicio = np.zeros(len(cont), dtype=np.int64)
    np.cumsum(cont[:-1], out=inicio[1:])

    def nivel(dono, ordem, j):
        """(cargas do nível, estações das barras delas, barra a barra, e quantas são as de cada uma)."""
        k = np.flatnonzero(ordem == j)
        c = cont[dono[k]]
        desl = np.repeat(inicio[dono[k]] - np.concatenate(([0], np.cumsum(c)[:-1])), c)
        return k, desl + np.arange(int(c.sum())), c

    tot1, tot2 = np.zeros_like(x), np.zeros_like(x)
    dono, ordem, a, b, q = unif
    for j in range(int(ordem.max()) + 1 if len(ordem) else 0):
        k, idx, c = nivel(dono, ordem, j)
        aj, bj = np.repeat(a[k], c), np.repeat(b[k], c)
        q1, q2 = np.repeat(q[k, 1], c), np.repeat(q[k, 2], c)
        xj, Lj, denj = x[idx], L[idx], den[idx]
        for lo, hi in ((aj, np.where(xj < bj, xj, bj)), (np.where(xj > aj, xj, aj), bj)):
            tem = hi > lo
            if not tem.any():
                continue
            meio, meia = (lo + hi) / 2, (hi - lo) / 2
            gr = [(w * meia, _green_vetor(xj, meio + t * meia, Lj, denj)) for t, w in GAUSS2]
            for tot, qj in ((tot1, q1), (tot2, q2)):
                t1, t2 = (wm * qj * g for wm, g in gr)
                f_res = 0.0 + t1
                soma = f_res + t2
                cc = np.where(np.abs(f_res) >= np.abs(t2), (f_res - soma) + t2, (t2 - soma) + f_res)
                soma = np.where((cc != 0.0) & np.isfinite(cc), soma + cc, soma)
                antes = tot[idx]
                tot[idx] = np.where(tem, antes + soma, antes)
    dono, ordem, p, forca = pont
    for j in range(int(ordem.max()) + 1 if len(ordem) else 0):
        k, idx, c = nivel(dono, ordem, j)
        gr = _green_vetor(x[idx], np.repeat(p[k], c), L[idx], den[idx])
        for tot, i in ((tot1, 1), (tot2, 2)):
            tot[idx] = tot[idx] + np.repeat(forca[k, i], c) * gr

    n1, n2, n3, n4 = 1 - 3 * p2 + 2 * p3, L * (xi - 2 * p2 + p3), 3 * p2 - 2 * p3, L * (-p2 + p3)
    u = ti[:, 0] + (tj[:, 0] - ti[:, 0]) * xi
    v = n1 * ti[:, 1] + n2 * gi[:, 2] + n3 * tj[:, 1] + n4 * gj[:, 2] + tot1 / EIz
    w = n1 * ti[:, 2] - n2 * gi[:, 1] + n3 * tj[:, 2] - n4 * gj[:, 1] + tot2 / EIy
    return np.stack([u, v, w], axis=1)


def deslocamentos_nas_estacoes(snap: ct.AnalysisSnapshot, resultado: ss.ResultadoSnapshot, barra_id: str,
                               ests) -> list[tuple[float, float, float]]:
    """`deslocamento_na_estacao` de várias estações da mesma barra (`deslocamentos_em_bloco` de uma barra), com as
    mesmas recusas."""
    _confere(snap, resultado)
    _preparo_deslocamento(snap, resultado, _barra(snap, barra_id))
    return deslocamentos_em_bloco(snap, resultado, [(barra_id, ests)]).get(barra_id, [])


def deslocamentos_das_estacoes(snap: ct.AnalysisSnapshot, resultado: ss.ResultadoSnapshot, ests) -> list[tuple]:
    """PG.73 (24/12/2026, flechas da OBRA-7): [`deslocamento_na_estacao` de cada estação de `ests`], de barras quaisquer e na
    ordem dada, pela conta em vetores (`deslocamentos_em_vetores`), com os mesmos números e o mesmo tipo (`numpy.float64`,
    que o `sum()` do Python não compensa). Barra recusada ou resultado em float do Python: estação a estação, como antes,
    com o mesmo erro."""
    import numpy as np
    _confere(snap, resultado)
    por_barra: dict = {}
    for k, e in enumerate(ests):
        por_barra.setdefault(e.barra, []).append(k)
    if all(type(v) is np.float64 for b in por_barra for v in resultado.locais.get(b, (None,))):
        # lista (não tupla): as estações são montadas aqui e não voltam, nada fica guardado por elas no índice
        grupos = [(b, tuple(ests[k] for k in ks)) for b, ks in por_barra.items()]
        ids, _contagens, uvw = deslocamentos_em_vetores(snap, resultado, grupos)
        guardadas = _indice(snap).get("estacoes_desl", {})
        for _b, g in grupos:
            guardadas.pop(id(g), None)
        if len(ids) == len(por_barra):
            linhas = np.empty((len(ests), 3), dtype=np.float64)
            linhas[[k for ks in por_barra.values() for k in ks]] = uvw
            return [tuple(linha) for linha in linhas]
    return [deslocamento_na_estacao(snap, resultado, e) for e in ests]


def pontos_da_barra(snap: ct.AnalysisSnapshot, barra_id: str, ests) -> list[tuple]:
    """PG.73: [`ponto_da_estacao` de cada estação] da mesma barra, com o mesmo tipo de número: em vetor
    (`pontos_das_estacoes`) quando as coordenadas são float do Python."""
    if ests and all(type(e.x) is float for e in ests) and all(type(v) is float for v in ponto_da_estacao(snap, ests[0])):
        return pontos_das_estacoes(snap, barra_id, ests)
    return [ponto_da_estacao(snap, e) for e in ests]


def esforco_nas_combinacoes(snap: ct.AnalysisSnapshot, resultados, combinacoes, grupos, componente: int,
                            preparo: dict | None = None) -> list[list[float]]:
    """PG.73 (24/12/2026, aço das lajes da OBRA-7): para cada combinação, Σ f·S do `componente` (0 a 5: N, Vy, Vz, T, My,
    Mz) em cada estação dos `grupos` [(barra_id, estações)], em fila: o mesmo número de
    `sum(f * float(esforcos_na_estacao(...)[componente]) for caso, f in c.parcelas)`, com os esforços de cada caso em bloco
    (`esforcos_em_bloco`) e a soma compensada do Python em vetor (`_soma_python`). `preparo`: ver `esforcos_em_bloco`."""
    preparo = {} if preparo is None else preparo
    casos = sorted({caso for c in combinacoes for caso, _f in c.parcelas})
    s = {caso: esforcos_em_bloco(snap, resultados[caso], grupos, preparo)[:, componente] for caso in casos}
    saida = []
    for c in combinacoes:
        if c.parcelas and _so_floats(f for _caso, f in c.parcelas):
            saida.append(_soma_python([f * s[caso] for caso, f in c.parcelas]).tolist())
        else:
            n = sum(len(e) for _b, e in grupos)
            saida.append([sum(f * float(s[caso][k]) for caso, f in c.parcelas) for k in range(n)])
    return saida


# PG.31 (11/12/2026): dentro de `deslocamentos_guardados()` (a 2ª ordem global, γz e FAVt de cada combinação de ELU),
# o deslocamento de cada caso em cada estação é feito uma vez e reaproveitado pelas outras combinações (antes, cada
# combinação refazia os de todos os casos dela). O mesmo valor: a mesma função dos mesmos objetos. A chave leva o sinal
# do zero do x; a memória vale só dentro do bloco e some com ele (não segura snapshots vivos depois).
_DESLOCAMENTOS: dict | None = None


@contextmanager
def deslocamentos_guardados():
    global _DESLOCAMENTOS
    if _DESLOCAMENTOS is not None:              # bloco dentro de outro: vale o de fora
        yield
        return
    _DESLOCAMENTOS = {}
    try:
        yield
    finally:
        _DESLOCAMENTOS = None


def _memo_do_caso(snap, r) -> dict | None:
    """O dicionário {(barra, x, sinal do zero de x, lado): deslocamento} do caso dentro de `deslocamentos_guardados()`,
    ou None fora dele. PG.35: um dicionário por (snapshot, caso), que quem percorre muitas estações pega uma vez."""
    memo = _DESLOCAMENTOS
    if memo is None:
        return None
    chave = (id(snap), id(r))
    g = memo.get(chave)
    if g is None or g[0] is not snap or g[1] is not r:
        g = memo[chave] = (snap, r, {})
    return g[2]


def guardado_no_bloco(snap, fazer):
    """PG.60: o que `fazer(snap)` devolve, guardado enquanto o `deslocamentos_guardados()` de fora durar (um por
    snapshot); fora dele, feito a cada chamada."""
    memo = _DESLOCAMENTOS
    if memo is None:
        return fazer(snap)
    chave = (id(snap), "γz")
    g = memo.get(chave)
    if g is None or g[0] is not snap:
        g = memo[chave] = (snap, fazer(snap))
    return g[1]


def _deslocamento_do_caso(snap, r, est: Estacao):
    memo = _memo_do_caso(snap, r)
    if memo is None:
        return deslocamento_na_estacao(snap, r, est)
    chave = (est.barra, est.x, math.copysign(1.0, est.x), est.lado)
    v = memo.get(chave)
    if v is None:
        v = memo[chave] = deslocamento_na_estacao(snap, r, est)
    return v


def deslocamento_combinado(snap, resultados: dict[str, ss.ResultadoSnapshot], c: CombinacaoAnalise,
                           est: Estacao) -> tuple[float, float, float]:
    """Superposição linear dos deslocamentos dos casos na estação, com as mesmas recusas de `combinar`."""
    _conferir_superposicao(resultados, c)
    total = [0.0, 0.0, 0.0]
    for caso, f in c.parcelas:
        total = [t + f * x for t, x in zip(total, _deslocamento_do_caso(snap, resultados[caso], est))]
    return tuple(total)


def deslocador(snap, resultados: dict[str, ss.ResultadoSnapshot], c: CombinacaoAnalise):
    """PG.35 (11/12/2026): a função (barra, x, lado) → `deslocamento_combinado` da combinação, com as recusas da
    superposição conferidas uma vez e a memória de cada caso pega uma vez (γz e FAVt da OBRA-7: milhões de estações).
    A mesma soma, na mesma ordem (0,0 + f·v de cada caso): valores iguais bit a bit."""
    _conferir_superposicao(resultados, c)
    partes = tuple((f, resultados[caso], _memo_do_caso(snap, resultados[caso])) for caso, f in c.parcelas)
    copysign = math.copysign

    def em(barra: str, x: float, lado: str) -> tuple[float, float, float]:
        chave = (barra, x, copysign(1.0, x), lado)
        t0 = t1 = t2 = 0.0
        for f, r, memo in partes:
            v = memo.get(chave) if memo is not None else None
            if v is None:
                v = deslocamento_na_estacao(snap, r, Estacao(barra, x, lado))
                if memo is not None:
                    memo[chave] = v
            t0 = t0 + f * v[0]
            t1 = t1 + f * v[1]
            t2 = t2 + f * v[2]
        return (t0, t1, t2)
    return em


def deslocamentos_nodais(resultados: dict[str, ss.ResultadoSnapshot], c: CombinacaoAnalise):
    """PG.35: (função nó → deslocamento combinado, avisos) com as recusas de `combinar`, sem somar a grelha inteira:
    cada nó pedido soma os casos na ordem de `_soma` (o primeiro caso que tem o nó dá f·v, os seguintes acrescentam),
    o mesmo valor de `combinar(...).deslocamentos[no]`; nó que nenhum caso tem dá KeyError, como o dicionário."""
    usados, _conjunto, avisos = _conferir_superposicao(resultados, c)
    partes = tuple((r.deslocamentos, f) for r, (_n, f) in zip(usados, c.parcelas))
    feitos: dict = {}

    def de(no):
        acc = feitos.get(no)
        if acc is not None:
            return acc
        for d, f in partes:
            v = d.get(no)
            if v is not None:
                acc = tuple(f * x for x in v) if acc is None else tuple(a + f * x for a, x in zip(acc, v))
        if acc is None:
            raise KeyError(no)
        feitos[no] = acc
        return acc
    return de, avisos


def esforcos_combinados(snap, resultados: dict[str, ss.ResultadoSnapshot], c: CombinacaoAnalise,
                        est: Estacao, memo: dict | None = None, conferida: bool = False) -> tuple[float, ...]:
    """`memo` (IU.F17, 05/12/2026): dict de quem chama para todas as combinações das mesmas estações; o esforço de
    cada caso na estação é calculado uma vez e serve a todas as combinações que têm o caso (antes, refeito em cada
    uma). Mesma conta e mesma soma, na mesma ordem: valores iguais bit a bit. `conferida` (PG.41): quem chama já
    conferiu a superposição da combinação (`conferir`), que não depende da estação."""
    if not conferida:
        _conferir_superposicao(resultados, c)      # mesmas recusas da superposição, sem somar a grelha
    t0 = t1 = t2 = t3 = t4 = t5 = 0.0
    if memo is None:
        for caso, f in c.parcelas:
            v = esforcos_na_estacao(snap, resultados[caso], est)
            t0, t1, t2, t3, t4, t5 = t0 + f * v[0], t1 + f * v[1], t2 + f * v[2], t3 + f * v[3], t4 + f * v[4], t5 + f * v[5]
        return (t0, t1, t2, t3, t4, t5)
    x = est.x.hex() if isinstance(est.x, float) else est.x
    barra, lado = est.barra if est.no_peso is None else est, est.lado
    for caso, f in c.parcelas:
        res = resultados[caso]
        chave = (id(res), barra, x, lado)
        guardado = memo.get(chave)
        if guardado is None or guardado[0] is not res:
            guardado = memo[chave] = (res, esforcos_na_estacao(snap, res, est))
        v = guardado[1]
        # PG.41: a mesma soma parcela a parcela da lista de antes ([t + f·x ...]), sem montar listas
        t0, t1, t2, t3, t4, t5 = t0 + f * v[0], t1 + f * v[1], t2 + f * v[2], t3 + f * v[3], t4 + f * v[4], t5 + f * v[5]
    return (t0, t1, t2, t3, t4, t5)


def envoltoria(snap, resultados, combs: list[CombinacaoAnalise], ests: list[Estacao]) -> list[EnvoltoriaEstacao]:
    saida = []
    for est in ests:
        memo: dict = {}                            # IU.F17: o caso na estação, uma vez para todas as combinações
        valores = [(c.nome, esforcos_combinados(snap, resultados, c, est, memo)) for c in combs]
        maximos, minimos = [], []
        for k in range(6):
            nmax, vmax = max(valores, key=lambda t: t[1][k])
            nmin, vmin = min(valores, key=lambda t: t[1][k])
            maximos.append(Extremo(vmax[k], nmax, vmax))
            minimos.append(Extremo(vmin[k], nmin, vmin))
        saida.append(EnvoltoriaEstacao(est, tuple(maximos), tuple(minimos)))
    return saida


def origem_da_barra(snap: ct.AnalysisSnapshot, resultado: ss.ResultadoSnapshot, barra_id: str) -> OrigemBarra:
    b = _barra(snap, barra_id)
    o = b.origem[0]
    zero = (0.0, 0.0, 0.0)
    return OrigemBarra(b.id, o.elemento_id, o.intervalo, o.ocorrencia, _comprimento(snap, b), resultado.eixos[b.id],
                       snap.offset(b.offset_i).vetor if b.offset_i else zero,
                       snap.offset(b.offset_j).vetor if b.offset_j else zero)


# --- entregas por elemento --------------------------------------------------------------------------------------
def _global(v, eixos) -> tuple[float, float, float]:
    return tuple(sum(v[k] * eixos[k][g] for k in range(3)) for g in range(3))


def _ponta(snap, b, lado) -> tuple[float, float, float]:
    no = snap.no(b.no_i if lado == "i" else b.no_j)
    off = snap.offset(b.offset_i if lado == "i" else b.offset_j)
    o = off.vetor if off else (0.0, 0.0, 0.0)
    return (no.x + o[0], no.y + o[1], no.z + o[2])


def _barras_de_pilar(snap) -> dict[tuple[str, str], list[ct.BarraAnalitica]]:
    """(pilar, lance) → barras do lance de baixo para cima. Lance = id do pavimento (planta do nó do topo); com mais de
    uma ocorrência da planta no pilar, "<planta>#<ocorrência>"."""
    # a planta do nó j é a do lance porque o gerador cria os nós dos pilares antes dos das vigas (portico.pilares)
    por: dict[tuple[str, str, int], list] = {}
    for b in snap.barras:
        o = b.origem[0]
        if b.tipo == "portico" and o.motivo == "lance_pilar":
            por.setdefault((o.elemento_id, snap.no(b.no_j).planta_id, o.ocorrencia), []).append(b)
    ocorrencias: dict[tuple[str, str], set] = {}
    for p, planta, oc in por:
        ocorrencias.setdefault((p, planta), set()).add(oc)
    saida = {}
    for (p, planta, oc), bs in por.items():
        lance = planta if len(ocorrencias[(p, planta)]) == 1 else f"{planta}#{oc}"
        saida[(p, lance)] = sorted(bs, key=lambda b: b.origem[0].intervalo[0])
    return saida


def _pilar_global(S, eixos) -> tuple[float, ...]:
    """Ação do trecho de cima sobre o de baixo, convenção do `EsforcoPilar`: (N compressão +, Vx, Vy, Mx, My, T)."""
    f = _global(S[0:3], eixos)
    m = _global(S[3:6], eixos)
    return (-f[2], f[0], f[1], m[0], m[1], m[2])


def esforcos_de_pilares(snap, resultados, combs: list[CombinacaoAnalise],
                        segunda_ordem: dict | None = None) -> list[EsforcoPilar]:
    """`EsforcoPilar` (origem "Estructo") na base e no topo de cada lance e nos nós internos, por combinação.
    S.6: `segunda_ordem` = {nome da combinação: (combinação majorada, γz)} (de `desaprumo.majorada`); nessas, os
    esforços já trazem a 2ª ordem global e o campo `segunda_ordem_global` vem True com o γz. As outras saem de 1ª
    ordem (False). Combinação marcada sem 2ª ordem válida (combinação None: γz > 1,3 ou instável) é recusada com
    S6-SEGUNDA-ORDEM-RECUSADA, para não sair de 1ª ordem sem aviso."""
    segunda_ordem = _segunda_ordem_valida(segunda_ordem, combs)
    medidas = {s.id: dict(s.dimensoes) for s in snap.secoes}
    saida = []
    trechos: dict = {}                                  # U.11d5: {(pilar, lance, combinação): [lâminas na base e no topo de cada trecho]}
    for pilar, lance, estacao, cota, c, gz, partes in _estacoes_de_pilar(snap, resultados, combs, segunda_ordem, acima_dos_nos=True):
        # U.11d: lâminas somadas no nó do centroide, M = Σ(Mᵢ + rᵢ × Fᵢ), rᵢ = centro da lâmina − centroide (offset):
        # transporte de um sistema de forças a outro ponto (Beer e Johnston, *Vector Mechanics for Engineers*, 3.17)
        n = vx = vy = mx = my = t = 0.0
        for _lam, r, (ni, vxi, vyi, mxi, myi, ti), _b in partes:
            fz = -ni                                    # força do trecho de cima no de baixo, z para cima
            n, vx, vy, t = n + ni, vx + vxi, vy + vyi, t + ti + r[0] * vyi - r[1] * vxi
            mx, my = mx + mxi + r[1] * fz, my + myi - r[0] * fz
        # U.11d2: as lâminas do «Discretizado» e, com mais de uma, as faixas do Modelo VI (D-4532) vão junto para a 15.9.3
        laminas = tuple(_esforco_da_lamina(pilar, lance, lam, estacao, cota, c, f, b, _lugar_da_faixa(b, r, medidas))
                        for lam, r, f, b in partes
                        if lam is not None and (_intervalo_da_lamina(b) is None or len(partes) > 1)) or None
        if laminas:
            trechos.setdefault((pilar, lance, c.nome), []).append(laminas)
        if estacao == ACIMA_DO_NO:                      # só para os trechos das lâminas: a resultante é a da «intermediaria»
            continue
        saida.append(EsforcoPilar(pilar, lance, estacao, cota, c.nome, ESTADO_PILAR[c.finalidade],
                                  "Estructo", n, vx, vy, mx, my, t, gz is not None, gz, laminas=laminas,
                                  trechos=_dois_a_dois(trechos.pop((pilar, lance, c.nome), ())) if estacao == "topo" else None))
    return saida


def _dois_a_dois(pontas) -> tuple | None:
    """U.11d5: o `EsforcoPilar.trechos` das lâminas das pontas dos trechos, de baixo para cima; None com um trecho só."""
    return tuple(zip(pontas[::2], pontas[1::2], strict=True)) if len(pontas) > 2 else None


def _lugar_da_faixa(b, braco, medidas) -> tuple | None:
    """D-4532: o `EsforcoLamina.faixa` da barra `b` de uma faixa do Modelo VI; None na lâmina do «Discretizado»."""
    if _intervalo_da_lamina(b) is None:
        return None
    m = medidas[b.secao_id]
    return braco[0], braco[1], b.v_ref[1], -b.v_ref[0], m["b"], m["h"]


def _esforco_da_lamina(pilar, lance, lam, estacao, cota, c, forcas, b, faixa=None) -> EsforcoLamina:
    """U.11d: as forças da barra `b` (ação global no centro da lâmina) nos eixos da lâmina (`pilares.contrato`)."""
    n, vx, vy, mx, my, t = forcas
    e2 = b.v_ref[:2]                                    # z local da barra = e2 da lâmina (portico.pilares)
    e1 = (e2[1], -e2[0])
    estacao = "intermediaria" if estacao == ACIMA_DO_NO else estacao
    return EsforcoLamina(pilar, lance, lam, estacao, cota, c.nome, ESTADO_PILAR[c.finalidade], "Estructo", n,
                         vx * e1[0] + vy * e1[1], vx * e2[0] + vy * e2[1], mx * e2[0] + my * e2[1],
                         mx * e1[0] + my * e1[1], t, faixa=faixa)


def _segunda_ordem_valida(segunda_ordem, combs) -> dict:
    segunda_ordem = segunda_ordem or {}
    recusadas = [f"{c.nome} (γz = {segunda_ordem[c.nome][1] if segunda_ordem[c.nome][1] is not None else 'instável'})"
                 for c in combs if c.nome in segunda_ordem and segunda_ordem[c.nome][0] is None]
    if recusadas:
        raise ValueError("S6-SEGUNDA-ORDEM-RECUSADA: sem 2ª ordem global válida pelo γz (acima de 1,3 ou ΔM ≥ M1; "
                         "15.5.3 e 15.7.2) em " + ", ".join(recusadas))
    return segunda_ordem


def _lamina_da_barra(b) -> str | None:
    return next((o.motivo[len("lamina:"):] for o in b.origem if o.motivo.startswith("lamina:")), None)


def _intervalo_da_lamina(b) -> tuple | None:
    """D-2930: o trecho inteiro do lance da faixa dividida em pedaços (o intervalo da origem «lamina:»); None nas outras."""
    return next((o.intervalo for o in b.origem if o.motivo.startswith("lamina:")), None)


def _bracos_das_laminas(snap, areas_secao, grupo, lado) -> dict[str, tuple[float, float, float]]:
    """Barra → r da lâmina ao centroide da seção: o offset ao nó do centroide (U.11d) ou, com a faixa em nó próprio
    (D-2930), a distância ao centro de área das faixas do grupo."""
    offs = {b.id: snap.offset(b.offset_i if lado == "i" else b.offset_j) for b in grupo}
    if len(grupo) < 2 or any(offs.values()) or not all(_lamina_da_barra(b) for b in grupo):
        return {k: (o.vetor if o else (0.0, 0.0, 0.0)) for k, o in offs.items()}
    areas = {b.id: areas_secao[b.secao_id] for b in grupo}
    pontos = {b.id: _ponta(snap, b, lado) for b in grupo}
    total = sum(areas.values())
    cx, cy = (sum(areas[k] * pontos[k][c] for k in areas) / total for c in (0, 1))
    return {k: (p[0] - cx, p[1] - cy, 0.0) for k, p in pontos.items()}


ACIMA_DO_NO = "acima do nó"             # U.11d5: a estação de `_estacoes_de_pilar` logo acima de um nó interno


def _estacoes_de_pilar(snap, resultados, combs, segunda_ordem, acima_dos_nos: bool = False):
    """(pilar, lance, estação, cota, combinação, γz, [(lâmina, r, (N, Vx, Vy, Mx, My, T) no eixo da barra, barra)]) na base e
    no topo de cada lance e nos nós internos; sem lâminas, uma parte só com lâmina None e r = 0.
    `acima_dos_nos` (U.11d5): no pilar com lâminas, também a seção logo acima de cada nó interno (`ACIMA_DO_NO`)."""
    areas_secao = {s.id: s.area for s in snap.secoes}
    for (pilar, lance), bs in sorted(_barras_de_pilar(snap).items()):
        trechos: dict = {}
        for b in bs:                                   # as barras das lâminas de um trecho têm o mesmo intervalo
            trechos.setdefault(b.origem[0].intervalo, []).append(b)
        grupos = [sorted(g, key=lambda b: _lamina_da_barra(b) or "") for _iv, g in sorted(trechos.items())]
        # D-2930: os nós que só dividem as faixas do lance (barras horizontais) não são estação
        pontos = [("base", grupos[0], "i")]
        for g, acima in zip(grupos, grupos[1:]):
            if _intervalo_da_lamina(g[0]) is None or _intervalo_da_lamina(g[0]) != _intervalo_da_lamina(acima[0]):
                pontos.append(("intermediaria", g, "j"))
                if acima_dos_nos and _lamina_da_barra(g[0]):
                    pontos.append((ACIMA_DO_NO, acima, "i"))
        pontos.append(("topo", grupos[-1], "j"))
        for estacao, grupo, lado in pontos:
            bracos = _bracos_das_laminas(snap, areas_secao, grupo, lado)
            memo: dict = {}                        # IU.F17: o caso na estação, uma vez para todas as combinações
            for c in combs:
                cc, gz = segunda_ordem.get(c.nome, (c, None))
                partes, cota = [], None
                for b in grupo:
                    L = _comprimento(snap, b)
                    # seção logo acima da base (carga em x = 0 fica embaixo) e logo abaixo do nó de cima (a carga que a
                    # transferência põe em x = L, a do próprio piso, fica em cima e entra no esforço)
                    est = Estacao(b.id, 0.0 if lado == "i" else L, "dir" if lado == "i" else "esq")
                    cota = _ponta(snap, b, lado)[2]
                    r = bracos[b.id]
                    # o pilar é vertical: a ação do trecho de cima no de baixo é S(x) com x crescendo para cima
                    eixos = next(iter(resultados.values())).eixos[b.id]
                    partes.append((_lamina_da_barra(b), r,
                                   _pilar_global(esforcos_combinados(snap, resultados, cc, est, memo), eixos), b))
                yield pilar, lance, estacao, cota, c, gz, partes


def esforcos_de_laminas(snap, resultados, combs: list[CombinacaoAnalise],
                        segunda_ordem: dict | None = None) -> list[EsforcoLamina]:
    """U.11d (D-232): `EsforcoLamina` de cada lâmina do pilar discretizado (`pilar_parede = "Discretizado"`) nas
    estações do `esforcos_de_pilares`, por combinação, nos eixos da lâmina (`pilares.contrato`): com e1 e e2 globais
    (e1 do (u0, v0) ao (u1, v1), girado pelo ângulo do pilar; e2 = e1 girado de +90°), V_plano = V·e1, V_fora = V·e2,
    M_plano = M·e2 e M_fora = M·e1, M no centro da lâmina. A 2ª ordem global entra (e é recusada) como no
    `esforcos_de_pilares`."""
    segunda_ordem = _segunda_ordem_valida(segunda_ordem, combs)
    saida = []
    for pilar, lance, estacao, cota, c, _gz, partes in _estacoes_de_pilar(snap, resultados, combs, segunda_ordem):
        saida += [_esforco_da_lamina(pilar, lance, lam, estacao, cota, c, f, b) for lam, _r, f, b in partes
                  if lam is not None]
    return saida


def _nos_das_bases(snap) -> tuple[dict[str, str], dict[str, str]]:
    """({pilar: nó do apoio da base}, {pilar: nó da base ligado ao apoio único do bloco, D-1964})."""
    bases = {}
    bloco = {}                                   # D-1964: pilar → nó da base ligado ao apoio único do bloco
    for v in snap.vinculos:
        o = v.origem[0] if v.origem else None
        if o is not None and o.motivo == "base_pilar":
            bases[o.elemento_id] = v.no
    ids_apoio = {v.no for v in snap.vinculos}
    for b in snap.barras:
        if b.tipo == "elo_rigido" and b.origem and b.origem[0].motivo == "base_bloco":
            base = b.no_j if b.no_i in ids_apoio else b.no_i
            bloco[b.origem[0].elemento_id] = base
    for v in snap.vinculos:
        for o in v.origem:
            # o pilar com a base no centro do bloco não tem trecho rígido: o nó dele é o do apoio
            if o.motivo == "base_bloco" and o.elemento_id not in bloco:
                bloco[o.elemento_id] = v.no
    return bases, bloco


def _bases_dos_trelicados(snap) -> dict[str, list[str]]:
    """{pilar metálico da fundação: nós dos apoios das barras dele} (D-3146, D-3430)."""
    saida: dict[str, list[str]] = {}
    for v in snap.vinculos:
        for o in v.origem[1:]:
            if o.motivo == ct.BASE_TRELICADO:
                saida.setdefault(o.elemento_id, []).append(v.no)
    return saida


def apoios_fora_de_pilar(snap) -> dict[str, str]:
    """{nó do apoio: id da barra ou do nó metálico que o criou} dos apoios que não são de pilar nenhum (D-3431)."""
    from estructo.analitico.barras_soltas import MOTIVO, MOTIVO_DO_NO
    return {v.no: v.origem[0].elemento_id for v in snap.vinculos if v.origem and v.origem[0].motivo in (MOTIVO, MOTIVO_DO_NO)
            and not any(o.motivo == ct.BASE_TRELICADO for o in v.origem[1:])}


def _centro_dos_nos(snap, nos) -> tuple[float, float, float]:
    return tuple(sum(getattr(snap.no(n), k) for n in nos) / len(nos) for k in "xyz")


def _reacao_no_centro(snap, reacoes, nos) -> list[float]:
    """As reações dos nós levadas ao centro deles: F = ΣFi e M = Σ(Mi + ri × Fi)."""
    c, soma = _centro_dos_nos(snap, nos), [0.0] * 6
    for n in nos:
        p, r = snap.no(n), reacoes[n]
        d = (p.x - c[0], p.y - c[1], p.z - c[2])
        giro = (d[1] * r[2] - d[2] * r[1], d[2] * r[0] - d[0] * r[2], d[0] * r[1] - d[1] * r[0])
        for k in range(3):
            soma[k] += r[k]
            soma[3 + k] += r[3 + k] + giro[k]
    return soma


def posicoes_das_bases(snap) -> dict[str, tuple[float, float]]:
    """Pilar → (x, y) em m do nó em que a `acoes_na_fundacao` dá os momentos dele (o centroide da seção na base).
    O apoio fora de pilar vai pelo id do nó dele (D-3431)."""
    bases, bloco = _nos_das_bases(snap)
    nos = {n.id: (float(n.x), float(n.y)) for n in snap.nos}
    return {**{no: nos[no] for no in apoios_fora_de_pilar(snap)}, **{p: nos[no] for p, no in {**bases, **bloco}.items() if no in nos},
            **{p: _centro_dos_nos(snap, ns)[:2] for p, ns in _bases_dos_trelicados(snap).items()}}


def acoes_na_fundacao(snap, resultados, combs: list[CombinacaoAnalise],
                      segunda_ordem: dict | None = None) -> dict[str, dict[str, Esforcos]]:
    """Combinação → {pilar → `Esforcos`}: a ação do pilar no apoio da base (D-215 item 3: o sinal da reação trocado,
    N positivo de compressão). É a reação do nó do apoio: sem barra de ajuste da base, esse nó também recebe as vigas
    baldrame, e a reação inclui a parte delas, como a planta de cargas do TQS; o `EsforcoPilar` da base é só o do
    pilar.
    S.11e4 (D-374): `segunda_ordem` = o mapa do `p_delta.segunda_ordem` ({nome: (combinação, γz ou RM2M1)}); as
    combinações dele (as de ELU com tombamento) saem com a 2ª ordem global, 0,95·γz (15.7.2) ou P-Δ (15.7.2 e ADR-0015),
    com o nome da original; as outras (característica, frequente) de 1ª ordem (HIPÓTESE da D-374, aberta: o γz e o P-Δ
    do dimensionamento são de ELU; conferir no TQS). Sem 2ª ordem válida: recusada, como no
    `esforcos_de_pilares`."""
    segunda_ordem = _segunda_ordem_valida(segunda_ordem, combs)
    bases, bloco = _nos_das_bases(snap)
    saida = {}
    eixos = {}
    for r_ in resultados.values():
        _confere(snap, r_)
        eixos.update(r_.eixos)
    # PG.64 (24/12/2026): só as reações e as barras que chegam aos nós dos blocos, na mesma ordem de soma de `combinar`
    # (antes, cada combinação somava os deslocamentos e os esforços do pórtico inteiro)
    corpo = {no: no for no in bloco.values()}     # D-2930: os pés das faixas do pilar-parede são do nó da base (elos), como os dos banzos (D-3550)
    for b in snap.barras if corpo else ():
        if b.tipo == "elo_rigido" and b.origem and b.origem[0].motivo in ("vi_faixa_pilar", ct.BASE_TRELICADO):
            for no, pe in ((b.no_i, b.no_j), (b.no_j, b.no_i)):
                if corpo.get(no) == no:
                    corpo.setdefault(pe, no)
    barras: dict = {no: [] for no in corpo.values()}
    for b in snap.barras if corpo else ():
        if b.tipo != "elo_rigido":
            for lado, no in (("i", b.no_i), ("j", b.no_j)):
                if no in corpo:
                    barras[corpo[no]].append((b, lado))
    nodais: dict = {no: [] for no in corpo.values()}
    for q in snap.cargas_nodais if corpo else ():
        if q.no in corpo:
            nodais[corpo[q.no]].append(q)
    ids = {b.id for bs in barras.values() for b, _lado in bs}
    todas, trelicados = {**{no: no for no in apoios_fora_de_pilar(snap)}, **bases, **bloco}, _bases_dos_trelicados(snap)       # D-3431
    for c in combs:
        cc = segunda_ordem[c.nome][0] if c.nome in segunda_ordem else c
        usados, _conjunto, _avisos = _conferir_superposicao(resultados, cc)
        fat = [f for _n, f in cc.parcelas]
        r = _soma([x.reacoes for x in usados], fat)
        esforcos = _soma([{k: x.esforcos[k] for k in ids if k in x.esforcos} for x in usados], fat)
        for no in bloco.values():
            r[no] = _forca_do_elo(snap, esforcos, eixos, no, cc, barras[no], nodais[no])
        saida[c.nome] = {p: Esforcos(r[no][2], -r[no][0], -r[no][1], -r[no][3], -r[no][4], -r[no][5])
                         for p, no in sorted(todas.items())}
        for p, nos in trelicados.items():
            x = _reacao_no_centro(snap, r, nos)
            saida[c.nome][p] = Esforcos(x[2], -x[0], -x[1], -x[3], -x[4], -x[5])
    return saida


def _forca_do_elo(snap, esforcos: dict, eixos_barras: dict, no: str, c: CombinacaoAnalise, barras, nodais
                  ) -> tuple[float, ...]:
    """D-1964: força (global, no nó) que o trecho rígido até o apoio único do bloco aplica no nó da base do pilar, pelo
    equilíbrio do nó: F = Σ(força da ponta de cada barra sobre o nó, trocada de sinal) − cargas nodais, com o momento da
    ponta deslocada pelo offset levado ao nó (M + o × F; Beer e Johnston, *Vector Mechanics for Engineers*, 3.17). É o
    que a reação do apoio seria se o pilar tivesse apoio próprio (mesma convenção de `reacoes`). `barras` e `nodais`: as
    pontas de barra (barra, lado; sem os elos) e as cargas nodais do nó e dos nós presos a ele (faixas do pilar-parede,
    D-2930), na ordem do snapshot; `esforcos`: os combinados dessas barras."""
    nd = snap.no(no)
    f = [0.0] * 6
    for b, lado in barras:
        if b.id not in esforcos:
            continue
        e = esforcos[b.id][0:6] if lado == "i" else esforcos[b.id][6:12]
        eixos = eixos_barras[b.id]
        fg, mg = _global(e[0:3], eixos), _global(e[3:6], eixos)
        pt_ = _ponta(snap, b, lado)
        o = (pt_[0] - nd.x, pt_[1] - nd.y, pt_[2] - nd.z)
        m = (mg[0] + o[1] * fg[2] - o[2] * fg[1], mg[1] + o[2] * fg[0] - o[0] * fg[2], mg[2] + o[0] * fg[1] - o[1] * fg[0])
        for k in range(3):
            f[k] += fg[k]
            f[3 + k] += m[k]
    fatores = dict(c.parcelas)
    for q in nodais:
        if q.caso in fatores:
            n, g = snap.no(q.no), q.forca
            o = (n.x - nd.x, n.y - nd.y, n.z - nd.z)
            m = (o[1] * g[2] - o[2] * g[1], o[2] * g[0] - o[0] * g[2], o[0] * g[1] - o[1] * g[0])
            for k in range(3):
                f[k] -= fatores[q.caso] * g[k]
                f[3 + k] -= fatores[q.caso] * (q.momento[k] + m[k])
    return tuple(f)


__all__ = ["pares_do_projeto", "CombinacaoAnalise", "ResultadoCombinado", "Estacao", "Extremo", "EnvoltoriaEstacao", "OrigemBarra",
           "coeficientes_do_projeto", "divisoes_do_projeto", "combinacoes", "explicar", "resolver_casos", "combinar", "esforcos_na_estacao",
           "estacoes", "esforcos_combinados", "ponto_da_estacao", "deslocamento_na_estacao", "deslocamento_combinado", "envoltoria", "origem_da_barra", "esforcos_de_pilares",
           "acoes_na_fundacao", "esforcos_de_laminas", "TIPO_DO_CASO", "COMPONENTES"]
