"""MET.22c: quais ligações e bases da prancha metálica já foram dimensionadas nas «Ligações do projeto» (D-3160). Sem Qt.

O detalhe da prancha só conta como verificado quando a ligação calculada é a que está desenhada: atende, está em dia com o modelo e foi importada para
o 3D em todos os nós dele. O típico, montado pelos critérios, continua a conferir.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from types import SimpleNamespace

from estructo.aco import ligacao_guardada as gd
from estructo.aco.fabricacao import SEM_RESISTENCIA
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp

A_CONFERIR = "A CONFERIR"
SEM_CHAVE = "?"                                       # não se sabe a chave do pórtico: a ligação com esforços lidos dele não conta como em dia
TIPICAS = "Ligações e bases típicas, montadas pelos critérios, sem verificação da resistência."
NO_LUGAR = "chapa de nó no lugar da nervura ou da travessa"
PERTO = 0.7                                          # m: a ligação vizinha que divide o nó, também quando a prancha não a desenha
CABEM = 6                                            # nomes por extenso numa nota


@dataclass(frozen=True)
class Verificacao:
    """O que se sabe da resistência de um detalhe da prancha."""
    detalhe: str
    nos: int
    feitos: int = 0                                  # nós com a ligação calculada no 3D
    ligacoes: tuple[str, ...] = ()
    uso: float = 0.0
    falta: str = ""                                  # por que não vale para o detalhe, com todos os nós feitos
    bloco: str = ""                                  # da base: o bloco de concreto que a conta supôs

    @property
    def ok(self) -> bool:
        return 0 < self.nos == self.feitos and not self.falta

    @property
    def quais(self) -> str:
        return "/".join(self.ligacoes)

    @property
    def no_quadro(self) -> str:
        if not self.feitos:
            return A_CONFERIR
        if self.feitos < self.nos:
            return f"{self.quais} em {self.feitos} de {self.nos} nós"
        return f"{self.quais}, {100 * self.uso:.0f} %" + (f", {self.falta}" if self.falta else "")

    @property
    def no_titulo(self) -> str:
        return f"RESISTÊNCIA VERIFICADA: {self.quais}" if self.ok else ""

    @property
    def sob_o_titulo(self) -> str:
        return "\n".join(x for x in (self.no_titulo, self.bloco if self.ok else "") if x)


def chave_do_modelo(projeto, edificio) -> str:
    """A do pórtico de agora, para `verificacoes`; só se calcula quando há ligações dimensionadas."""
    if not edificio.ligacoes_projeto:
        return ""
    from estructo.execucao_global import chave_do_portico
    return chave_do_portico(projeto, edificio) or SEM_CHAVE


class Verificacoes(dict):
    """{nome do detalhe: `Verificacao`}, e as ligações do modelo que não têm detalhe na prancha nem foram verificadas."""

    def __init__(self, *a, sem_detalhe=(), projeto: bool = True) -> None:
        super().__init__(*a)
        self.sem_detalhe, self.projeto = list(sem_detalhe), projeto

    def __bool__(self) -> bool:
        """Se o projeto tem ligações dimensionadas; sem elas, a prancha sai como antes."""
        return self.projeto


def verificacoes(edificio, criterios, lugares, modelo: str = "") -> Verificacoes:
    """O que se sabe de cada detalhe. `lugares`: os nós da prancha (`metalica_criadas.Lugar`). `modelo`: a chave do pórtico de agora."""
    if not edificio.ligacoes_projeto:
        return Verificacoes(projeto=False)
    projeto, por_pecas = SimpleNamespace(criterios=criterios), il.lugares_por_pecas(edificio)
    leitura = lj.Leitura(projeto, edificio, list(por_pecas.values()))
    macros = {q.macro for x in edificio.ligacoes_projeto for q in x.lugares}
    mexidas = lgm.mexidas(edificio, macros)
    prontas: dict[tuple, tuple] = {}                 # peças → (ligação, macro)
    sem_painel, sem_conta = set(), set()             # sem_conta: os pés em que a chapa de nó rasgou a travessa ou tirou uma nervura
    for x in edificio.ligacoes_projeto:
        s = il.situacao(edificio, x, modelo, projeto, por_pecas, mexidas)
        if s.nome == il.NAO_VERIFICADA:
            sem_conta.update(tuple(q.pecas) for q in x.lugares)
        if s.nome not in (il.PRONTA, il.NO_3D) or not s.no_3d:
            continue
        prontas.update({tuple(q.pecas): (x, q.macro) for q in x.lugares if il.no_3d(edificio, x, q, mexidas=mexidas)})
        if lj.falta_o_outro_lado(leitura, x):
            sem_painel.add(x.id)
    soltas = {m.id for m in edificio.ligacoes_metalicas if m.id in macros and _parafuso_solto(edificio, m)}
    das_macros = {m.id: m for m in edificio.ligacoes_metalicas}
    da_peca = defaultdict(list)
    for x in por_pecas.values():
        for i in x.pecas:
            da_peca[i].append(x)
    por_detalhe, na_prancha, com_rasgo = defaultdict(list), set(), set()
    for no in lugares:
        meus, ponto = set(no.elementos), [float(c) / 1000 for c in no.ponto]
        todos = {x.pecas: math.dist(x.ponto, ponto) for i in no.elementos for x in da_peca[i] if (x.no == lgp.BASE or len(x.pecas) == 1) is (no.base is not None)}
        dele = [q for q, d in todos.items() if set(q) <= meus and d <= lj.DO_NO]
        na_prancha.update(dele)
        if sem_conta.intersection(dele):
            com_rasgo.add(no.detalhe)
        # a que divide o nó e a prancha não desenha, como a viga soldada no mesmo pilar, também tem de estar verificada
        juntas = dele + [q for q, d in todos.items() if q not in dele and d <= PERTO]
        feito = dele and {i for q in dele for i in q} == meus and all(q in prontas for q in juntas)
        por_detalhe[no.detalhe].append([prontas[q] for q in juntas] if feito else [])
    saida = Verificacoes()
    for detalhe, nos in por_detalhe.items():
        usadas = {x.id: x for no in nos for x, _m in no}
        falta = ""
        if len({_como_e(no, das_macros) for no in nos if no}) > 1:
            falta = "detalhes diferentes"
        elif any(m in soltas for no in nos for _x, m in no):
            falta = "parafuso solto"
        elif any(i in sem_painel for i in usadas):
            falta = "falta o painel"
        elif detalhe in com_rasgo:
            falta = NO_LUGAR
        saida[detalhe] = Verificacao(detalhe, len(nos), sum(map(bool, nos)), tuple(sorted((x.nome for x in usadas.values()), key=lambda n: (len(n), n))),
                                     max((x.resultado.get("aproveitamento", 0.0) for x in usadas.values()), default=0.0), falta,
                                     "; ".join(dict.fromkeys(b for x in usadas.values() if (b := _bloco(x)))))
    outras = [q for q in por_pecas if q not in na_prancha and q not in prontas]
    saida.sem_detalhe = lj.nomes_dos_lugares(edificio, outras)
    return saida


def _como_e(no, das_macros) -> tuple:
    """O que o nó tem, sem o nome da ligação: as peças iguais no desenho podem ter soldas e aços diferentes."""
    return tuple(sorted(repr((das_macros[m].tipo, sorted(lgm.completos(das_macros[m]).items()))) for _x, m in no))


def _bloco(x: lgp.LigacaoDeProjeto) -> str:
    if x.no != lgp.BASE:
        return ""
    p = gd.ler(x.entrada)
    a, b, h, fck = (f"{float(k):g}".replace(".", ",") for k in (p.bloco_x, p.bloco_y, p.bloco_h, p.fck))
    return f"PARA BLOCO DE {a} × {b} × {h} mm, fck {fck} MPa"


def _parafuso_solto(edificio, m) -> bool:
    """A chapa que passa do topo do pilar deixa parafusos sem a mesa dele atrás, e a conta supõe que ela existe."""
    grupos = {g.id: g for g in edificio.parafusos_metalicos}
    return any(len(p.ids) < 2 for i in m.criadas.values() if i in grupos and not grupos[i].chumbador for p in pa.pegas(edificio, grupos[i]))


def _nomes(lista: list[str]) -> str:
    return ", ".join(lista[:CABEM]) + (f" e mais {len(lista) - CABEM}" if len(lista) > CABEM else "")


def nota(v: Verificacoes) -> str:
    """A nota da lista de material."""
    boas, outras = [x for x in v.values() if x.ok], _a_conferir(v)
    if not boas:
        return " ".join(filter(None, (TIPICAS, _com_a_chapa_de_no(v))))
    feitas = "Resistência das ligações e bases verificada por elementos finitos"
    return f"{feitas}." if not outras else f"{feitas}: {_nomes([x.detalhe for x in boas])}. A conferir antes de fabricar: {outras}."


def aviso(v: Verificacoes) -> str:
    """O da geração; vazio quando não falta nenhuma."""
    if not any(x.ok for x in v.values()):
        return " ".join(filter(None, (SEM_RESISTENCIA, _com_a_chapa_de_no(v))))
    outras = _a_conferir(v)
    return f"ligações e bases ainda sem a verificação completa da resistência: {outras}. Confira em «Ligações do projeto» antes de fabricar." if outras else ""


def _com_a_chapa_de_no(v: Verificacoes) -> str:
    """O motivo das bases sem conta (D-4500), quando nenhum detalhe está verificado e a nota não os separa."""
    das = [x.detalhe for x in v.values() if x.falta == NO_LUGAR]
    return f"Com {NO_LUGAR}, sem cálculo: {_nomes(das)}." if das else ""


def _a_conferir(v: Verificacoes) -> str:
    n = len(getattr(v, "sem_detalhe", ()))
    fora = [f"{n} {'ligação' if n == 1 else 'ligações'} sem detalhe na prancha ({'; '.join(v.sem_detalhe[:2])}{'; …' if n > 2 else ''})"] if n else []
    com = [x.detalhe + (f" ({x.falta})" if x.falta and not x.feitos else "") for x in v.values() if not x.ok]
    return "; ".join([*([_nomes(com)] if com else []), *fora])
