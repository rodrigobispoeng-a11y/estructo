"""As ligações dimensionadas do projeto (MET.29, pedido do Eng. Rodrigo de 25/12/2026): um detalhe por grupo de nós iguais. Sem Qt.

Cada `LigacaoDeProjeto` («LG1») guarda a entrada da calculadora «Ligação metálica», o resumo do resultado e os lugares da estrutura que recebem
o mesmo detalhe. «Importar ligações» (`aplicacoes.importar_ligacoes`) põe o detalhe no 3D como macros de `ligacoes_modelo`, uma por lugar.
Nada disto entra na análise da estrutura.
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field

from estructo.modelo.elementos import _novo_id

PREFIXO = "LG"
MESA, BASE, EMENDA = "mesa", "base", "emenda"        # onde o grupo se liga: ponta de viga na mesa do pilar, pé de pilar, emenda de duas vigas
ALMA, VIGA = "alma", "viga"                          # ponta de viga na alma do pilar e na de outra viga (MET.29d)
JOELHO, CUMEEIRA = "joelho", "cumeeira"              # do pórtico de cobertura (AS.4i): viga inclinada no pilar e as duas vigas no alto
DE_PORTICO = (JOELHO, CUMEEIRA)
DE_DUAS = (EMENDA, CUMEEIRA)                            # os encontros de duas peças, sem apoio no meio
NO_APOIO = (MESA, ALMA, VIGA)                        # os de ponta de viga, com os nomes dos apoios da calculadora
COM_OPOSTA = (*NO_APOIO, JOELHO)                      # os que podem ter viga dos dois lados do apoio na mesma conta
TRELICA = "trelica"                                  # as barras que se encontram no eixo de um pilar, viga ou banzo de perfil I (MET.29h)
CANTO = "canto"                                      # o do banzo da treliça em perfil I com o montante ou pilar e as barras (AS.4t)
COM_BARRAS = (TRELICA, CANTO)                        # os que têm barras presas na chapa de nó
NOS = (*NO_APOIO, BASE, EMENDA, *COM_BARRAS, *DE_PORTICO)
DO_PORTICO, DIGITADOS, DE_EXEMPLO = "Pórtico", "Digitados", "Exemplo"
ORIGENS = (DO_PORTICO, DIGITADOS, DE_EXEMPLO)


@dataclass
class LugarDaLigacao:
    """As peças que se ligam, na ordem da macro (viga e apoio; pilar; as duas vigas; no joelho, viga e pilar; o apoio e as barras do nó de treliça; no canto dela, o
    apoio, o banzo e as barras), e a macro criada no 3D. `macro_no`: a da chapa de nó do canto, que tem também a de topo. `lado`: 1 na viga que é a do outro lado do
    apoio na entrada, quando as duas têm detalhes diferentes (D-3266).
    `virada`: na viga que passa pelo pilar de mesas diferentes, a primeira ponta chega à mesa de baixo.
    `girada`: a base recebe o detalhe girado 180° em volta do pilar, porque o contraventamento dela chega pelo outro lado (D-3759)."""
    pecas: list[str] = field(default_factory=list)
    macro: str = ""
    lado: int = 0
    macro_no: str = ""
    virada: bool = False
    girada: bool = False

    @property
    def macros(self) -> tuple[str, ...]:
        return tuple(i for i in (self.macro, self.macro_no) if i)


@dataclass
class LigacaoDeProjeto:
    nome: str = "LG1"
    no: str = MESA
    lugares: list[LugarDaLigacao] = field(default_factory=list)
    entrada: dict = field(default_factory=dict)              # os campos da calculadora, com os casos de cálculo (`aco.ligacao_guardada`)
    origem: str = DE_EXEMPLO                                 # de onde vieram os esforços
    modelo: str = ""                                         # a chave do pórtico de que eles saíram
    resultado: dict = field(default_factory=dict)            # ok, aproveitamento, governa, caso e a assinatura da entrada calculada
    revisao: int = 0
    id: str = field(default_factory=_novo_id)

    @property
    def pecas(self) -> set[str]:
        return {i for x in self.lugares for i in x.pecas}

    @property
    def dois_detalhes(self) -> bool:
        """Se as vigas opostas têm cada uma o seu detalhe: o do lado 1 é o de `entrada["outra"]`."""
        return any(q.lado for q in self.lugares)


def assinatura(entrada: dict) -> str:
    """Sem o nome nem o desenho das barras presas na placa de base, que não entram na conta: renomear a diagonal não desatualiza o resultado."""
    if "nos" in entrada:
        entrada = {**entrada, "nos": [{**n, "barras": [{k: v for k, v in b.items() if k not in ("nome", "vista")} for b in n["barras"]]} for n in entrada["nos"]]}
    texto = json.dumps(entrada, sort_keys=True, ensure_ascii=False)
    com, chanfro = ([d.get(k, 0.0) for d in (entrada, entrada.get("outra") or {})] for k in ("enrijecedores", "chanfro"))
    if com[0] > 0 and max(c for c, t in zip(chanfro, com) if t > 0) < 25.0 or com[1] > 0 >= com[0] and min(chanfro) < 25.0:                    # `aco.ligacao_tipos.CHANFRO`: o resultado de antes de o chanfro ser exigido não vale mais (D-3697)
        texto += " cantos"
    return hashlib.sha256(texto.encode()).hexdigest()[:16]


def proximo_nome(edificio, fora=()) -> str:
    usados, k = {x.nome for x in edificio.ligacoes_projeto} | set(fora), 1
    while f"{PREFIXO}{k}" in usados:
        k += 1
    return f"{PREFIXO}{k}"


def do_lugar(edificio, pecas) -> LigacaoDeProjeto | None:
    """A ligação que cuida deste lugar."""
    alvo = list(pecas)
    return next((x for x in edificio.ligacoes_projeto if any(q.pecas == alvo for q in x.lugares)), None)


# --- comandos -----------------------------------------------------------------------------------------------------------
def guardar(edificio, ligacoes, descricao: str = "", apagar=()):
    """A diferença que cria as ligações novas, altera as que já existem (pelo id) e apaga as de `apagar`. O lugar que entra numa ligação sai das
    outras; a que fica sem lugar nenhum sai do projeto."""
    from estructo.modelo import comandos as cm
    ligacoes = [copy.deepcopy(x) for x in ([ligacoes] if isinstance(ligacoes, LigacaoDeProjeto) else ligacoes)]
    fora = set(apagar)
    antes = {x.id: (k, x) for k, x in enumerate(edificio.ligacoes_projeto)}
    novas, dadas = {x.id: x for x in ligacoes}, {tuple(q.pecas) for x in ligacoes for q in x.lugares}
    if sum(len(x.lugares) for x in ligacoes) != len(dadas):
        raise cm.ComandoRecusado("o mesmo lugar está em duas ligações")
    for i, (_k, x) in antes.items():
        if i not in novas and i not in fora and any(tuple(q.pecas) in dadas for q in x.lugares):
            novas[i] = copy.deepcopy(x)
            novas[i].lugares = [q for q in x.lugares if tuple(q.pecas) not in dadas]
    fora |= {i for i, x in novas.items() if i in antes and not x.lugares}
    criados, alterados, n = [], [], len(antes)
    for i, x in novas.items():
        if i in fora:
            continue
        if not x.lugares:
            raise cm.ComandoRecusado(f"{x.nome} não tem nenhum lugar")
        if i not in antes:
            criados.append(cm.Entrada(i, "LigacaoDeProjeto", "", n, x))
            n += 1
        elif antes[i][1] != x:
            alterados.append(cm.Entrada(i, "LigacaoDeProjeto", "", antes=copy.deepcopy(antes[i][1]), depois=x))
    apagados = [cm.Entrada(i, "LigacaoDeProjeto", "", antes[i][0], antes[i][1]) for i in fora if i in antes]
    if not (criados or alterados or apagados):
        raise cm.ComandoRecusado("nada mudou")
    nomes = [e.objeto.nome for e in criados] or [e.depois.nome for e in alterados]
    texto = descricao or (f"{'Criar' if criados else 'Alterar'} {', '.join(nomes) if len(nomes) <= 3 else f'{len(nomes)} ligações'}" if nomes else
                          "Apagar ligações do projeto")
    return cm.Diferenca(texto, edificio.id, tuple(criados), tuple(alterados), tuple(apagados))


# --- arquivo e validação ------------------------------------------------------------------------------------------------
def trocar_ids(x: LigacaoDeProjeto, mapa: dict[str, str]) -> None:
    for q in x.lugares:
        q.pecas = [mapa.get(i, i) for i in q.pecas]
        q.macro, q.macro_no = mapa.get(q.macro, q.macro), mapa.get(q.macro_no, q.macro_no)


def construir_ligacao_de_projeto(dados: dict, construir) -> LigacaoDeProjeto:
    dados = dict(dados)
    if isinstance(dados.get("lugares"), list):
        dados["lugares"] = [construir(LugarDaLigacao, q, "lugar da ligação") for q in dados["lugares"]]
    return construir(LigacaoDeProjeto, dados, "ligação do projeto")


def validar_ligacoes_de_projeto(ligacoes) -> list[str]:
    erros, nomes, lugares = [], set(), set()
    for x in ligacoes:
        nome = x.nome if isinstance(x.nome, str) and x.nome.strip() else "Ligação sem nome"
        if nome in nomes:
            erros.append(f"duas ligações do projeto com o nome {nome}.")
        nomes.add(nome)
        if x.no not in NOS or x.origem not in ORIGENS or not isinstance(x.entrada, dict) or not isinstance(x.resultado, dict):
            erros.append(f"{nome}: dados inválidos.")
        for q in x.lugares:
            chave = tuple(q.pecas)
            if q.lado not in (0, 1) or q.lado and not isinstance(x.entrada, dict) or q.lado and not x.entrada.get("outra"):
                erros.append(f"{nome}: falta o detalhe da viga do outro lado.")
            if not chave or not all(isinstance(i, str) for i in chave):
                erros.append(f"{nome}: lugar sem peças.")
            elif chave in lugares:
                erros.append(f"{nome}: o mesmo lugar em duas ligações do projeto.")
            lugares.add(chave)
    return erros
