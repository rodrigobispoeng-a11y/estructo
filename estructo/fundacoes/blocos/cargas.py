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
- Ação horizontal: no máximo uma por combinação, entre cada vento, cada desaprumo e cada par vento + desaprumo da
  mesma direção somados como uma ação variável. São as três alternativas da NBR 6118:2023, 11.3.3.4.1 (só vento, só
  desaprumo, os dois como vento), todas geradas, porque a comparação dos 30 % exige os momentos do edifício inteiro
  (hipótese conservadora, D-215). O desaprumo usa γ e ψ do vento e não entra nas combinações de serviço (nota do item).
- Ação variável favorável não entra (NBR 8681, 5.1.3.1): para cada principal, as demais variáveis entram com ψ0 e
  também ficam de fora. As permanentes e o peso próprio do bloco (D-206) entram desfavoráveis (γg) e favoráveis
  (γ = 1,0); a favorável governa a tração nas estacas. Combinações repetidas saem.
- Caso misto "permanente+variável" (o Caso 1 do TQS, que já soma G e Q): recebe γg e não leva ψ, porque não dá para
  separar a parte variável (hipótese conservadora para compressão, D-215). Com ele não se gera nenhuma combinação
  favorável, nem do peso próprio, e um aviso pede G e Q separados para a verificação de tração.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from estructo.fundacoes.blocos.contrato import Carregamento, Esforcos

PERMANENTE = "permanente"
VARIAVEL = "variável"
VENTO = "vento"
DESAPRUMO = "desaprumo"
MISTO = "permanente+variável"
TIPOS = (PERMANENTE, VARIAVEL, VENTO, DESAPRUMO, MISTO)
HORIZONTAIS = (VENTO, DESAPRUMO)

PSI_PADRAO = {VARIAVEL: (0.5, 0.4, 0.3), VENTO: (0.6, 0.3, 0.0), DESAPRUMO: (0.6, 0.3, 0.0)}   # NBR 6118, tab. 11.2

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
    direcao: float | None = None                         # graus, vento e desaprumo (pareia os da mesma direção)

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


def _soma(casos: dict, fatores: list[tuple[str, float]], pilares) -> dict:
    total = {p: Esforcos() for p in pilares}
    for nome, f in fatores:
        for p, e in casos[nome].esforcos.items():
            total[p] = total[p] + f * e
    return total


@dataclass(frozen=True)
class _Acao:
    """Uma ação variável da combinação: um caso, ou vento e desaprumo da mesma direção somados (11.3.3.4.1, c)."""
    casos: tuple[CasoCarga, ...]

    @property
    def psis(self) -> tuple[float, float, float]:
        return self.casos[0].psis


def _opcoes_horizontais(hor: list[CasoCarga], com_desaprumo: bool) -> list[_Acao | None]:
    """Nenhuma, cada vento, cada desaprumo e cada par vento + desaprumo da mesma direção (sem direção informada, todos
    os pares)."""
    ventos = [c for c in hor if c.tipo == VENTO]
    desap = [c for c in hor if c.tipo == DESAPRUMO] if com_desaprumo else []
    opcoes: list[_Acao | None] = [None] + [_Acao((c,)) for c in ventos + desap]
    for v in ventos:
        for d in desap:
            if v.direcao is None or d.direcao is None or abs((v.direcao - d.direcao) % 360.0) < 1e-6:
                opcoes.append(_Acao((v, d)))
    return opcoes


def gerar(casos: list[CasoCarga], coef: Coeficientes = Coeficientes(),
          finalidades=(ELU, CARACTERISTICA, FREQUENTE, QUASE_PERMANENTE),
          com_peso_proprio: bool = True) -> tuple[list[Combinacao], list[str]]:
    """Todas as combinações dos casos, com as parcelas. Devolve (combinações, avisos)."""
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
        servico = finalidade in (FREQUENTE, QUASE_PERMANENTE)
        for h in _opcoes_horizontais(hor, com_desaprumo=not servico):   # desaprumo fora do ELS (11.3.3.4.1, nota)
            ativas = verticais + ([h] if h else [])
            principais = [None] if finalidade == QUASE_PERMANENTE or not ativas else ativas
            for q1 in principais:
                outras = [a for a in ativas if a is not q1]
                if finalidade in (ELU, CARACTERISTICA):
                    elu = finalidade == ELU
                    gamas = ((coef.gama_g, coef.gama_g_favoravel) if pode_favoravel else (coef.gama_g,)) if elu \
                        else (1.0,)
                    gq = coef.gama_q if elu else 1.0
                    for gg in gamas:
                        for com_outras in (True, False):      # ação variável favorável não entra (NBR 8681, 5.1.3.1)
                            fat = [(c.nome, coef.gama_g if (elu and c.tipo == MISTO) else gg) for c in perm]
                            fat += fatores_da(q1, gq)
                            if com_outras:
                                for a in outras:
                                    fat += fatores_da(a, gq * a.psis[0])
                            specs.append((finalidade, fat, gg, h is not None, elu and gg != coef.gama_g))
                    continue
                fat = [(c.nome, 1.0) for c in perm]
                if finalidade == FREQUENTE:
                    fat += fatores_da(q1, q1.psis[1]) if q1 else []
                    for a in outras:
                        fat += fatores_da(a, a.psis[2])
                else:
                    for a in ativas:
                        fat += fatores_da(a, a.psis[2])
                specs.append((finalidade, fat, 1.0, h is not None, False))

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
        car = Carregamento(nome, _soma(por_nome, fat, pilares), com_peso_proprio, pp)
        saida.append(Combinacao(nome, finalidade, parcelas, car, horizontal))
    return saida, avisos


def explicar(c: Combinacao) -> str:
    """'ELU3 = 1,4·G + 1,4·Q + 0,84·Vento 90° + 1,4·peso próprio' (texto da tela e do memorial)."""
    termos = " + ".join(f"{p.fator:.4g}".replace(".", ",") + f"·{p.caso}" for p in c.parcelas)
    return f"{c.nome} = {termos}"


__all__ = ["CasoCarga", "Parcela", "Combinacao", "Coeficientes", "gerar", "explicar", "TIPOS", "PERMANENTE",
           "VARIAVEL", "VENTO", "DESAPRUMO", "MISTO", "ELU", "CARACTERISTICA", "FREQUENTE", "QUASE_PERMANENTE"]
