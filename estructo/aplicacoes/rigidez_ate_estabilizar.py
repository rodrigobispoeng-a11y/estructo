"""MET.43b (D-4491): repete os esforços do pórtico e o cálculo das ligações até a rigidez das pontas de viga, das bases, das emendas e das cumeeiras parar de mudar. Sem Qt.

A mola menor alivia a ligação, e a ligação menos carregada fica mais rígida: o ponto em que as duas batem se acha por repetição. Tudo corre numa cópia do
edifício; o modelo só muda pela diferença de `Repeticao.diferenca`, desfeita de uma vez.
"""
from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from estructo.aco import ligacao_guardada as gd
from estructo.aco import rigidez_ligacao as rl
from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import rigidez_no_portico as rp
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps

LIMITE = 8                                           # repetições
ESTAVEL, NAO_ATENDE, NO_LIMITE, ALTERNA, SEM_MEDIDA, SEM_LIGACAO = "estável", "não atende", "no limite", "alterna", "sem medida", "sem ligação"
MESMO_ESTADO = 3                                     # casas do fator com que dois modelos são o mesmo


@dataclass(frozen=True)
class Passo:
    """Uma ligação numa repetição, pela ponta em que o cálculo e o pórtico mais se afastam."""
    vez: int
    ligacao: str                                     # id
    nome: str
    onde: str
    classe: str                                      # vazia quando a rigidez não se mediu
    sj: float                                        # kN·m/rad, a calculada
    usado: float | None                              # fator da ponta no pórtico que deu os esforços: 0 rótula, 1 engaste; None: mola de uma ligação sem medida
    fator: float                                     # o que o cálculo pede; zero sem classe
    momento: float                                   # kN·m, o maior dos casos
    uso: float
    ok: bool
    diverge: bool
    motivo: str = ""                                 # por que a rigidez não se mediu


@dataclass
class Repeticao:
    situacao: str
    vezes: int = 0
    passos: list[Passo] = field(default_factory=list)
    diferenca: object = None                         # None: o modelo já está como a última repetição
    abertas: list[str] = field(default_factory=list)             # as pontas em que o cálculo e o pórtico ainda não batem, e por quê
    reprovadas: list[str] = field(default_factory=list)          # ligações que não atendem com os esforços da última
    fora: list[tuple[str, str]] = field(default_factory=list)    # (ligação ou ponta, por que não entrou)
    sem_momento: list[str] = field(default_factory=list)         # pontas em que a rigidez nunca se mediu, com momento nulo ou pequeno demais
    digitadas: list[str] = field(default_factory=list)           # os esforços delas não acompanham o pórtico
    a_calcular: list[str] = field(default_factory=list)          # as outras do projeto, com esforços novos

    @property
    def estavel(self) -> bool:
        return self.situacao == ESTAVEL


def esforcos_do_portico(projeto, edificio, checar=None) -> lp.Esforcos:
    from estructo.execucao_global import portico_para_consulta
    return lp.Esforcos(projeto, edificio, portico_para_consulta(projeto, edificio, "ligações", checar=checar))


def _momento(x: lgp.LigacaoDeProjeto) -> float:
    return max((abs(v[4]) for casos in (x.entrada.get("casos", {}), gd.casos_da_outra(x.entrada)) for v in casos.values()), default=0.0)


def _usado(c: rp.Comparada) -> float:
    return {rp.ENGASTADA: 1.0, rp.ROTULADA: 0.0}.get(c.modelo.nome, c.fator(c.modelo.k) if c.modelo.k else 0.0)


def _pedido(c: rp.Comparada) -> float:
    return {rl.RIGIDA: 1.0, rl.ROTULADA: 0.0}.get(c.classe, c.fator(c.sj))


class _Ponta:
    """As repetições de uma ponta: (fator no pórtico, quanto falta dele para o que o cálculo deu)."""

    def __init__(self) -> None:
        self.lidos: list[tuple[float, float]] = []

    def proxima(self, c: rp.Comparada) -> rp.Comparada:
        """A que vai ao pórtico: a calculada ou, quando ela passou do ponto, a mola entre ela e a última do outro lado do ponto, pela corda (regula falsi). Sem
        isso a repetição pode ficar indo e voltando."""
        b, falta = _usado(c), c.fator(c.sj) - _usado(c)
        outro = next(((a, r) for a, r in reversed(self.lidos) if r * falta < 0), None)
        self.lidos.append((b, falta))
        if c.classe == rl.ROTULADA or outro is None:
            return c
        a, r = outro
        f = b + (a - b) * falta / (falta - r)
        k = f / (1 - f) * 3 * c.ei / c.vao                                      # `f` fica entre dois fatores diferentes, logo abaixo de 1
        return replace(c, classe=rl.SEMIRRIGIDA, sj=float(f"{k:.6g}")) if rl.LIMITE_ROTULADA < k * c.vao / c.ei < c.rigida else c


def _participam(leitura: lj.Leitura, ids, r: Repeticao) -> set[str]:
    """As ligações que se repetem: as que têm ponta de viga, pé de pilar, emenda ou cumeeira capaz de receber a mola."""
    dela: dict[str, list] = {}
    for c, _peca, na in rp.comparadas(leitura, ids):
        dela.setdefault(c.ligacao, []).append((c, na))
    for linhas in dela.values():
        for c, na in linhas:
            if c.recusa and not na.sem_momento:
                r.fora.append((c.onde, c.recusa))
    return {i for i, linhas in dela.items() if any(not na.sem_momento and not c.recusa for c, na in linhas)}


def repetir(projeto, edificio, ids=None, limite: int = LIMITE, avanco: Callable | None = None, checar: Callable | None = None,
            esforcos: Callable = esforcos_do_portico, calcular: Callable = lj.calcular) -> Repeticao:
    """Repete até `limite` vezes: esforços do pórtico, cálculo das ligações que mudaram e a rigidez delas nas pontas. Para quando nenhuma ponta diverge
    (`rigidez_no_portico.Comparada.diverge`). A última repetição nunca muda o pórtico depois do cálculo: esforços e resultados são do mesmo modelo.
    `ids`: só estas ligações. `avanco(vez, feito, texto)`, com `feito` de 0 a 1 dentro da repetição; `checar()` para tudo pela exceção que levanta."""
    from estructo.execucao_global import chave_do_portico
    checar, avanco = checar or (lambda: None), avanco or (lambda *_: None)
    p = copy.deepcopy(projeto)
    e = next(q for q in p.edificios if q.id == edificio.id)
    r, vistos, pontas, participam, mudadas, medidas = Repeticao(SEM_LIGACAO), set(), {}, None, set(), set()
    calculaveis = {x.id for x in e.ligacoes_projeto if x.no in rp.COM_RIGIDEZ and (ids is None or x.id in ids)}
    if not calculaveis:
        return r
    for vez in range(1, max(1, limite) + 1):
        checar()
        avanco(vez, 0.0, "esforços do pórtico")
        leitura = lj.Leitura(p, e, lp.lugares(e), esforcos(p, e, checar), chave_do_portico(p, e) or "")
        if participam is None:
            participam = _participam(leitura, calculaveis, r)
            if not participam:
                return r
        r.vezes, falhas = vez, {}
        quais = [k for k, x in enumerate(e.ligacoes_projeto) if x.id in participam]
        for n, k in enumerate(quais):
            x = e.ligacoes_projeto[k]
            def na_vez(caso="", parte=0.0, *_, n=n, nome=x.nome):
                checar()
                avanco(vez, (n + 0.1 + 0.9 * parte) / len(quais), f"{nome}{f': {caso}' if caso else ''}")
            na_vez()
            try:
                x = lj.reler(leitura, x)
                if x.origem == lgp.DE_EXEMPLO:
                    raise LigacaoInvalida("sem os esforços do pórtico")
                if x.resultado.get("assinatura") != lgp.assinatura(x.entrada) or "rigidez" not in x.resultado:
                    x = calcular(x, _dos_casos(x, na_vez))
            except LigacaoInvalida as erro:
                falhas[x.id] = str(erro).removeprefix(f"{x.nome}: ")
            e.ligacoes_projeto[k] = x
        participam -= falhas.keys()
        r.abertas += [f"{x.nome}: {falhas[x.id]}" for x in e.ligacoes_projeto if x.id in falhas]          # a ponta dela fica no pórtico sem cálculo que a confirme
        todas = [q for q in rp.comparadas(leitura, participam, reprovadas=True) if not q[2].sem_momento]
        linhas = [q for q in todas if not q[0].recusa]
        r.abertas += [t for c, *_x in todas if c.recusa and (c.diverge or not c.classe) and _chave(c) in pontas and (t := f"{c.onde}: {c.recusa}") not in r.abertas]       # recebia a mola e deixou de poder
        r.passos += _passos(vez, e, linhas)
        medidas |= {_chave(c) for c, *_x in linhas if c.classe}
        divergem = [q for q in linhas if q[0].diverge]
        if not divergem:
            r.situacao = ESTAVEL
            break
        if vez == max(1, limite):
            r.situacao = NO_LIMITE
            break
        agora = {_chave(c): _usado(c) for c, *_x in linhas}
        proximas = {_chave(c): pontas.setdefault(_chave(c), _Ponta()).proxima(c) for c, *_x in linhas if c.classe}
        novas = [(proximas[_chave(c)], peca, na) for c, peca, na in divergem]
        vistos.add(_estado(agora))
        if _estado(agora | {_chave(c): _pedido(c) for c, *_x in novas}) in vistos:
            r.situacao = ALTERNA
            break
        for c, peca, na in novas:
            na.por(peca, c)
            mudadas.add(c.peca)
    _fechar(r, leitura, edificio, linhas, participam, mudadas, medidas)
    return r


def _dos_casos(x: lgp.LigacaoDeProjeto, na_vez):
    casos = list(x.entrada["casos"])
    return lambda caso, parte: na_vez(caso, (casos.index(caso) + parte) / len(casos) if caso in casos else 0.0)


def _chave(c: rp.Comparada) -> tuple:
    return c.peca, c.lado, round(c.s, 3)


def _estado(fatores: dict[tuple, float]) -> frozenset:
    return frozenset((chave, round(f, MESMO_ESTADO)) for chave, f in fatores.items())


def _passos(vez: int, edificio, linhas) -> list[Passo]:
    pior: dict[str, rp.Comparada] = {}
    for c, *_x in linhas:
        antes = pior.get(c.ligacao)
        if antes is None or bool(c.classe) and (not antes.classe or abs(_pedido(c) - _usado(c)) > abs(_pedido(antes) - _usado(antes))):
            pior[c.ligacao] = c
    return [Passo(vez, x.id, x.nome, c.onde, c.classe, c.sj, _usado(c) if c.classe or c.modelo.nome != rp.SEMIRRIGIDA else None, _pedido(c) if c.classe else 0.0, _momento(x),
                  float(x.resultado.get("aproveitamento", 0.0)), bool(x.resultado.get("ok")), c.diverge, c.motivo)
            for x in edificio.ligacoes_projeto if (c := pior.get(x.id)) is not None]


def _fechar(r: Repeticao, leitura: lj.Leitura, edificio, linhas, participam: set[str], mudadas: set[str], medidas: set[tuple]) -> None:
    """O que ficou por resolver e a diferença que leva a última repetição ao modelo."""
    e = leitura.edificio
    if divergem := [c for c, *_x in linhas if c.diverge]:
        r.abertas.append(rp.agrupadas(divergem))
    soltas = [c for c, *_x in linhas if not c.classe and (c.modelo.nome == rp.SEMIRRIGIDA or c.modelo.nome == rp.ENGASTADA and c.motivo != rp.SEM_MOMENTO)]
    r.abertas += list(dict.fromkeys(f"{c.onde}: {c.motivo}" for c in soltas))
    r.sem_momento = list(dict.fromkeys(c.onde for c, *_x in linhas if not c.classe and c not in soltas and _chave(c) not in medidas))
    r.reprovadas = [x.nome for x in e.ligacoes_projeto if x.id in participam and not x.resultado.get("ok")]
    r.digitadas = [x.nome for x in e.ligacoes_projeto if x.id in participam and x.origem == lgp.DIGITADOS]
    if r.estavel and r.abertas:
        r.situacao = SEM_MEDIDA
    elif r.estavel and r.reprovadas:
        r.situacao = NAO_ATENDE
    r.fora = list(dict.fromkeys(r.fora))
    for k, x in enumerate(e.ligacoes_projeto):               # as outras também recebem os esforços do pórtico final
        if x.id not in participam:
            try:
                y = lj.reler(leitura, x)
            except LigacaoInvalida:
                continue                                     # a lista já diz o que ela tem
            if x.resultado and lgp.assinatura(y.entrada) != lgp.assinatura(x.entrada):
                r.a_calcular.append(x.nome)
            e.ligacoes_projeto[k] = y
    antes = {x.id: x for x in edificio.ligacoes_projeto}
    ligacoes = [x for x in e.ligacoes_projeto if x != antes[x.id]]
    alterados = rp.alteradas(edificio, {i: ps.pecas(e)[i][1] for i in mudadas}) if mudadas else ()
    if ligacoes:
        alterados += lgp.guardar(edificio, ligacoes).alterados
    if alterados:
        r.diferenca = cm.Diferenca("Repetir esforços e ligações até a rigidez estabilizar", edificio.id, alterados=alterados)


# --- o que dizer ----------------------------------------------------------------------------------------------------------
def titulo(r: Repeticao) -> str:
    vezes = f"{r.vezes} {'repetição' if r.vezes == 1 else 'repetições'}"
    return {ESTAVEL: f"A rigidez estabilizou em {vezes}",
            NAO_ATENDE: f"A rigidez estabilizou em {vezes}, mas há ligação que não atende",
            NO_LIMITE: f"A rigidez ainda muda depois de {vezes}",
            ALTERNA: f"A rigidez não estabiliza: vai e volta entre os mesmos valores ({vezes})",
            SEM_MEDIDA: f"Falta a rigidez de uma ligação: a repetição não se confirma ({vezes})",
            SEM_LIGACAO: "Não há ligação de ponta de viga, base de pilar, emenda nem cumeeira para repetir"}[r.situacao]


def explicacao(r: Repeticao) -> list[str]:
    """O que ficou por resolver e o que fazer, uma frase por linha."""
    linhas = [f"Por resolver: {rp.resumo(r.abertas)}."] if r.abertas else []
    if r.situacao == NO_LIMITE:
        linhas.append("Aumente o limite de repetições ou mude o detalhe da ligação.")
    elif r.situacao == ALTERNA:
        linhas.append("O detalhe está no limite entre duas classes. Enrijeça-o ou alivie-o para ele ficar de um lado só.")
    if r.reprovadas:
        linhas.append(f"{', '.join(r.reprovadas)}: não atende com os esforços da última repetição. Ajuste o detalhe e repita.")
    if r.fora:
        linhas.append(f"Ficaram fora: {rp.resumo(f'{n}, {m}' for n, m in r.fora)}.")
    if r.sem_momento:
        linhas.append(f"Com momento nulo ou muito pequeno na ponta, a rigidez não foi conferida: {rp.resumo(r.sem_momento)}.")
    if r.digitadas:
        linhas.append(f"{', '.join(r.digitadas)}: os esforços são digitados e não acompanham o pórtico.")
    if r.a_calcular:
        linhas.append(f"Com esforços novos, calcule de novo: {rp.resumo(r.a_calcular)}.")
    return linhas

