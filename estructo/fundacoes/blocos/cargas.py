"""Q.4a: casos de carga e combinações do bloco, à vista (proposta, seção 6). Sem Qt; kN e kN·m.

Cada combinação guarda as parcelas (caso e fator) que a formam, para a tela e o memorial mostrarem de onde veio cada
número. As regras:

- ELU, combinações últimas normais (NBR 8681:2003, 5.1.3.1; NBR 6118:2023, 11.8.2.4):
  Fd = Σ γg·Gk + γq·(Fq1k + Σ ψ0j·Fqjk), com cada ação variável como principal por vez.
- Característica, para a verificação geotécnica das estacas (D-205, hipótese conservadora): Gk + Fq1k + Σ ψ0j·Fqjk.
- Frequente (NBR 8681, 5.1.5): Gk + ψ1·Fq1k + Σ ψ2j·Fqjk.
- Quase permanente (NBR 8681, 5.1.5): Gk + Σ ψ2j·Fqjk.
- ψ padrão da NBR 6118:2023, tabela 11.2: cargas variáveis de edifício sem predominância de equipamentos fixos nem de
  elevadas concentrações de pessoas ψ0 = 0,5, ψ1 = 0,4, ψ2 = 0,3; vento ψ0 = 0,6, ψ1 = 0,3, ψ2 = 0. Os valores são
  entradas do caso.
- Ação horizontal (NBR 6118:2023, 11.3.3.4.1), como o TQS combina (D-215, conferido no CT-D1-0): no máximo um vento
  e no máximo um desaprumo por combinação, em todos os pares de direção (4 ventos × 4 desaprumos = 16 pares), além de
  só vento, só desaprumo e nenhum. O vento é ação variável comum (principal com γq, secundário com γq·ψ0). O desaprumo
  entra com ψ = 1 em todas as combinações, inclusive com vento principal ou secundário (γq·1,0 no ELU, 1,0 na
  característica), e fica fora das combinações de serviço (nota do item). Também sai "permanentes + desaprumo" sem as
  variáveis (que podem ser favoráveis). O γ do desaprumo é γq mesmo com as permanentes favoráveis (hipótese
  conservadora, D-215); o ψ informado num caso de desaprumo é ignorado.
- Ação variável favorável não entra (NBR 8681, 5.1.3.1): para cada principal, as demais variáveis entram com ψ0 e
  também ficam de fora. As permanentes e o peso próprio do bloco (D-206) entram desfavoráveis (γg) e favoráveis
  (γ = 1,0); a favorável governa a tração nas estacas. Combinações repetidas saem.
- Caso misto "permanente+variável" (o Caso 1 do TQS, que já soma G e Q): recebe γg e não leva ψ, porque não dá para
  separar a parte variável (hipótese conservadora para compressão, D-215). Com ele não se gera nenhuma combinação
  favorável, nem do peso próprio, e um aviso pede G e Q separados para a verificação de tração.
"""
from __future__ import annotations

import math

from dataclasses import dataclass, field
from itertools import combinations
from estructo.fundacoes.blocos.contrato import Carregamento, Esforcos

PERMANENTE = "permanente"
VARIAVEL = "variável"
VENTO = "vento"
DESAPRUMO = "desaprumo"
MISTO = "permanente+variável"
TIPOS = (PERMANENTE, VARIAVEL, VENTO, DESAPRUMO, MISTO)
HORIZONTAIS = (VENTO, DESAPRUMO)

PSI_PADRAO = {VARIAVEL: (0.5, 0.4, 0.3), VENTO: (0.6, 0.3, 0.0), DESAPRUMO: (1.0, 1.0, 1.0)}   # tab. 11.2; desaprumo D-215

ELU = "ELU"
CARACTERISTICA = "característica"
FREQUENTE = "frequente"
QUASE_PERMANENTE = "quase permanente"


@dataclass(frozen=True)
class CasoCarga:
    nome: str
    tipo: str
    esforcos: dict = field(default_factory=dict)       # id do pilar -> Esforcos (características)
    psi: tuple[float, float, float] | None = None       # (ψ0, ψ1, ψ2); None = padrão do tipo
    direcao: float | None = None                         # graus, vento e desaprumo (0° = +X; informativo)

    def __post_init__(self):
        if self.tipo not in TIPOS:
            raise ValueError(f"caso {self.nome}: tipo {self.tipo!r} desconhecido")

    @property
    def psis(self) -> tuple[float, float, float]:
        if self.psi is not None:
            return self.psi
        return PSI_PADRAO.get(self.tipo, (1.0, 1.0, 1.0))


@dataclass(frozen=True)
class Parcela:
    caso: str          # nome do caso, ou "peso próprio"
    fator: float       # γ·ψ aplicado ao caso


@dataclass(frozen=True)
class Combinacao:
    nome: str
    finalidade: str
    parcelas: tuple[Parcela, ...]
    carregamento: Carregamento
    com_horizontal: bool               # tem vento ou desaprumo (a geotecnia usa isso, D-201)


@dataclass(frozen=True)
class Coeficientes:
    """γ das combinações últimas normais (NBR 8681:2003, tabelas 1 e 4; NBR 6118:2023, tabela 11.1)."""
    gama_g: float = 1.4
    gama_g_favoravel: float = 1.0
    gama_q: float = 1.4
    # TR.2 (NBR 6118:2023, tabela 11.1): ações indiretas, só nas combinações da análise (`analitico.combinacoes`)
    gama_temperatura: float = 1.2
    gama_retracao: float = 1.2
    gama_retracao_favoravel: float = 0.0


def vento_principal(tipos: dict, parcelas) -> bool:
    """Se o vento é a ação variável principal da combinação característica `parcelas` [(caso, fator)]: entra com fator 1; o secundário entra com ψ0 < 1. Só
    então a tensão e a carga admissíveis sobem (NBR 6122:2022, 6.3.2). `tipos`: {caso: tipo}."""
    return any(tipos.get(caso) == VENTO and abs(fator - 1.0) < 1e-9 for caso, fator in parcelas)


def _soma(casos: dict, fatores: list[tuple[str, float]], pilares) -> dict:
    total = {p: Esforcos() for p in pilares}
    for nome, f in fatores:
        for p, e in casos[nome].esforcos.items():
            total[p] = total[p] + f * e
    return total


@dataclass(frozen=True)
class _Acao:
    """Uma ação variável da combinação (um caso)."""
    casos: tuple[CasoCarga, ...]

    @property
    def psis(self) -> tuple[float, float, float]:
        return self.casos[0].psis


def _somam(vento: CasoCarga, desaprumo: CasoCarga) -> bool:
    """D-376: vento e desaprumo cujas componentes horizontais se somam, cos(ângulo entre as direções) > 0. Sem a
    direção num dos dois casos, o par fica (D-215)."""
    if vento.direcao is None or desaprumo.direcao is None:
        return True
    return math.cos(math.radians(vento.direcao - desaprumo.direcao)) > 1e-9


def _opcoes_horizontais(hor: list[CasoCarga], com_desaprumo: bool,
                        pares_que_somam: bool = False) -> list[tuple[_Acao | None, CasoCarga | None]]:
    """(vento, desaprumo): nenhum, cada vento, cada desaprumo e todos os pares vento × desaprumo (D-215). Com
    `pares_que_somam` (regra de 30 %, D-376), só os pares em que o vento e o desaprumo se somam: o vento de sentido
    oposto quase anula o M1 da combinação e o γz dela perde o sentido (11.3.3.4.1 pede as duas ações combinadas)."""
    ventos = [None] + [_Acao((c,)) for c in hor if c.tipo == VENTO]
    desap = [None] + ([c for c in hor if c.tipo == DESAPRUMO] if com_desaprumo else [])
    return [(v, d) for d in desap for v in ventos
            if not (pares_que_somam and v is not None and d is not None and not _somam(v.casos[0], d))]


def gerar(casos: list[CasoCarga], coef: Coeficientes = Coeficientes(),
          finalidades=(ELU, CARACTERISTICA, FREQUENTE, QUASE_PERMANENTE),
          com_peso_proprio: bool = True, pares_que_somam: bool = False,
          variaveis_sempre: bool = False) -> tuple[list[Combinacao], list[str]]:
    """Todas as combinações dos casos, com as parcelas. Devolve (combinações, avisos).

    `variaveis_sempre` (VI.11c, D-2236, como o TQS): com uma ação variável principal, as outras entram sempre com ψ0
    (o TQS não gera, por exemplo, PP + PERM + VENT sem a acidental); sem ação variável fica a só de permanentes, e com
    mais de uma ação variável vertical, também a das permanentes só com a primeira (D-3783). Com
    False, também as combinações com as variáveis secundárias favoráveis fora, uma parte delas ou todas (NBR 8681:2003,
    5.1.3.1)."""
    if len({c.nome for c in casos}) != len(casos):
        raise ValueError("casos de carga com o mesmo nome")
    por_nome = {c.nome: c for c in casos}
    pilares = sorted({p for c in casos for p in c.esforcos})
    perm = [c for c in casos if c.tipo in (PERMANENTE, MISTO)]
    verticais = [_Acao((c,)) for c in casos if c.tipo == VARIAVEL]
    hor = [c for c in casos if c.tipo in HORIZONTAIS]
    misto = any(c.tipo == MISTO for c in casos)
    avisos = []
    if misto:
        avisos.append("caso permanente+variável: γg sem ψ (não separável) e sem a combinação favorável; informe G e Q "
                      "separados para verificar a tração nas estacas (D-215)")
    pode_favoravel = not misto and (com_peso_proprio or any(c.tipo == PERMANENTE for c in perm))
    specs: list[tuple[str, list[tuple[str, float]], float, bool, bool]] = []

    def fatores_da(acao, f):
        return [(c.nome, f) for c in acao.casos] if acao else []

    for finalidade in finalidades:
        parciais: list[tuple[str, list[tuple[str, float]], float, bool, bool]] = []
        servico = finalidade in (FREQUENTE, QUASE_PERMANENTE)
        for h, desap in _opcoes_horizontais(hor, com_desaprumo=not servico,
                                              pares_que_somam=pares_que_somam):   # desaprumo fora do ELS (nota do item)
            ativas = verticais + ([h] if h else [])
            horizontal = h is not None or desap is not None
            principais = [None] if finalidade == QUASE_PERMANENTE or not ativas else ativas
            if desap is not None and ativas and finalidade in (ELU, CARACTERISTICA):
                principais = [None] + ativas      # permanentes + desaprumo, variáveis favoráveis fora (NBR 8681, 5.1.3.1)
            for q1 in principais:
                outras = [a for a in ativas if a is not q1]
                if finalidade in (ELU, CARACTERISTICA):
                    elu = finalidade == ELU
                    gamas = ((coef.gama_g, coef.gama_g_favoravel) if pode_favoravel else (coef.gama_g,)) if elu \
                        else (1.0,)
                    gq = coef.gama_q if elu else 1.0
                    for gg in gamas:
                        opcoes = (True, False) if q1 is not None or not ativas else (False,)
                        if variaveis_sempre and q1 is not None:
                            opcoes = (True,)
                        for com_outras in opcoes:
                            # ação variável favorável não entra (NBR 8681, 5.1.3.1)
                            fat = [(c.nome, coef.gama_g if (elu and c.tipo == MISTO) else gg) for c in perm]
                            fat += fatores_da(q1, gq)
                            if com_outras:
                                for a in outras:
                                    fat += fatores_da(a, gq * a.psis[0])
                            if desap is not None:
                                fat.append((desap.nome, gq))          # ψ = 1 (D-215)
                            specs.append((finalidade, fat, gg, horizontal, elu and gg != coef.gama_g))
                        if not variaveis_sempre and q1 is not None:
                            # com duas ou mais secundárias, também as em que só parte delas é favorável e sai
                            for n in range(1, len(outras)):
                                for parte in combinations(outras, n):
                                    fat = [(c.nome, coef.gama_g if (elu and c.tipo == MISTO) else gg) for c in perm]
                                    fat += fatores_da(q1, gq)
                                    for a in parte:
                                        fat += fatores_da(a, gq * a.psis[0])
                                    if desap is not None:
                                        fat.append((desap.nome, gq))
                                    parciais.append((finalidade, fat, gg, horizontal, elu and gg != coef.gama_g))
                    continue
                fat = [(c.nome, 1.0) for c in perm]
                if finalidade == FREQUENTE:
                    fat += fatores_da(q1, q1.psis[1]) if q1 else []
                    for a in outras:
                        fat += fatores_da(a, a.psis[2])
                else:
                    for a in ativas:
                        fat += fatores_da(a, a.psis[2])
                specs.append((finalidade, fat, 1.0, horizontal, False))
        if verticais and finalidade in (ELU, CARACTERISTICA):
            # só as permanentes, toda variável favorável fora (NBR 8681, 5.1.3.1): no fim da finalidade, para não
            # renumerar as demais (sem variável, o laço acima já a gera e a repetida é descartada)
            elu = finalidade == ELU
            for gg in ((coef.gama_g, coef.gama_g_favoravel) if pode_favoravel else (coef.gama_g,)) if elu else (1.0,):
                fat = [(c.nome, coef.gama_g if (elu and c.tipo == MISTO) else gg) for c in perm]
                specs.append((finalidade, fat, gg, False, elu and gg != coef.gama_g))
            if variaveis_sempre and elu and len(verticais) > 1:
                for gg in (coef.gama_g, coef.gama_g_favoravel) if pode_favoravel else (coef.gama_g,):
                    fat = [(c.nome, coef.gama_g if c.tipo == MISTO else gg) for c in perm]
                    # D-3783: com casos variáveis próprios, o TQS mantém a «PERMACID» (PP + PERM + ACID), só com a primeira
                    # ação variável (a padrão); sem ela, o caso próprio favorável ficava em todas as combinações
                    specs.append((finalidade, fat + fatores_da(verticais[0], coef.gama_q), gg, False, gg != coef.gama_g))
        specs += parciais                 # no fim da finalidade, para não renumerar as demais

    saida: list[Combinacao] = []
    vistas = set()
    contagem: dict[str, int] = {}
    sigla = {ELU: "ELU", CARACTERISTICA: "CAR", FREQUENTE: "FREQ", QUASE_PERMANENTE: "QP"}
    for finalidade, fat, pp, horizontal, favoravel in specs:
        fat = [(n, f) for n, f in fat if f != 0.0]
        parcelas = tuple(Parcela(n, f) for n, f in fat)
        if com_peso_proprio:
            parcelas += (Parcela("peso próprio", pp),)
        chave = (finalidade, tuple(sorted((p.caso, round(p.fator, 12)) for p in parcelas)))
        if chave in vistas:
            continue
        vistas.add(chave)
        contagem[finalidade] = contagem.get(finalidade, 0) + 1
        nome = f"{sigla[finalidade]}{contagem[finalidade]}" + (" (permanentes favoráveis)" if favoravel else "")
        car = Carregamento(nome, _soma(por_nome, fat, pilares), com_peso_proprio, pp,
                           fator_solo=0.0 if favoravel else None)   # D-206/D-700: sem o solo na favorável
        saida.append(Combinacao(nome, finalidade, parcelas, car, horizontal))
    return saida, avisos


def explicar(c: Combinacao) -> str:
    """'ELU3 = 1,4·G + 1,4·Q + 0,84·Vento 90° + 1,4·peso próprio' (texto da tela e do memorial)."""
    termos = " + ".join(f"{p.fator:.4g}".replace(".", ",") + f"·{p.caso}" for p in c.parcelas)
    return f"{c.nome} = {termos}"


__all__ = ["CasoCarga", "Parcela", "Combinacao", "Coeficientes", "gerar", "explicar", "TIPOS", "PERMANENTE",
           "VARIAVEL", "VENTO", "DESAPRUMO", "MISTO", "ELU", "CARACTERISTICA", "FREQUENTE", "QUASE_PERMANENTE"]
