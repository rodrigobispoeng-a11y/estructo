"""O lote e a fase de cada peça de aço e as buscas salvas com nome (AS.8, pedido do Eng. Rodrigo de 25/12/2026). Sem Qt.

O lote é o que a fábrica entrega junto; a fase, a etapa da montagem. Os dois só organizam a obra: não mudam cálculo, marca nem desenho.
A chave é a peça como sai da fábrica, «id#2» para o segundo trecho do elemento (D-3640). Quando todas as peças do elemento têm o mesmo valor,
guarda-se só o «id»: a viga que ganhar um trecho depois continua no lote dela. Senão guarda-se também o lugar de cada trecho, porque o número
dele muda quando um pilar novo divide a viga ou quando ela é invertida: quem manda é o lugar.
"""
from __future__ import annotations

import copy
from collections.abc import Iterable
from dataclasses import dataclass, field

from estructo.modelo.elementos import _novo_id
from estructo.modelo.marcas_fixas import SEPARADOR

MESMO_LUGAR = 0.10               # m: entre os centros da peça de antes e da de agora (uma chapa soldada desloca o centro)
TAMANHO = 30                     # letras do nome do lote ou da fase
TEXTO, NUMERO = "texto", "número"
CAMPOS = {"Peça": TEXTO, "Marca": TEXTO, "Nome": TEXTO, "Perfil": TEXTO, "Aço": TEXTO, "Pavimento": TEXTO, "Lote": TEXTO, "Fase": TEXTO,
          "Comprimento (mm)": NUMERO, "Peso (kg)": NUMERO, "Espessura de chapa (mm)": NUMERO}
OPERADORES = {TEXTO: ("é", "não é", "contém", "não contém", "começa com"), NUMERO: ("é", "a partir de", "até")}


@dataclass
class CondicaoDeBusca:
    campo: str = "Peça"
    operador: str = "é"
    valor: str = ""              # texto como se digita; vazio com «é»: a peça sem o dado, como a que não tem lote


@dataclass
class BuscaSalva:
    nome: str = ""
    condicoes: list[CondicaoDeBusca] = field(default_factory=list)
    todas: bool = True           # a peça cumpre todas as condições, ou basta uma


@dataclass
class OrganizacaoMetalica:
    """Uma por edifício (`Edificio.organizacao_metalica` tem zero ou uma)."""
    lotes: dict[str, str] = field(default_factory=dict)
    fases: dict[str, str] = field(default_factory=dict)
    buscas: list[BuscaSalva] = field(default_factory=list)
    lugares: dict[str, list[list[float]]] = field(default_factory=dict)      # id: centro de cada trecho, em m; só dos elementos com «id#n» guardado
    revisao: int = 0
    id: str = field(default_factory=_novo_id)

    @property
    def nome(self) -> str:
        return "Lotes, fases e buscas"


def da(edificio) -> OrganizacaoMetalica | None:
    lista = getattr(edificio, "organizacao_metalica", None)
    return lista[0] if lista else None


def valores(o: OrganizacaoMetalica | None, lugares: dict[str, tuple]) -> dict[str, tuple[str, str]]:
    """{chave: (lote, fase)} das peças de agora. `lugares`: {chave: centro em m}, com todas as peças de cada elemento."""
    if o is None:
        return {c: ("", "") for c in lugares}
    antiga = _chaves_guardadas(o, lugares) if o.lugares else {}

    def um(guardados: dict[str, str], chave: str) -> str:
        ident = chave.partition(SEPARADOR)[0]
        return guardados.get(antiga.get(chave, "") if ident in o.lugares else chave) or guardados.get(ident, "")
    return {c: (um(o.lotes, c), um(o.fases, c)) for c in lugares}


def _chaves_guardadas(o: OrganizacaoMetalica, lugares: dict[str, tuple]) -> dict[str, str]:
    """{chave de agora: chave guardada}, pelo lugar. As que sobram só se casam, na ordem, se o elemento tem a mesma quantidade de peças: ele
    andou inteiro ou uma ponta dele mudou. Se a quantidade é outra, a peça nova fica sem valor."""
    from math import dist
    do_id: dict[str, list[str]] = {}
    for chave in lugares:
        ident = chave.partition(SEPARADOR)[0]
        if ident in o.lugares:
            do_id.setdefault(ident, []).append(chave)
    saida = {}
    for ident, chaves in do_id.items():
        antes = {f"{ident}{SEPARADOR}{n}": p for n, p in enumerate(o.lugares[ident], 1)}
        livres, faltam = list(antes), list(chaves)
        for d, c, a in sorted((dist(lugares[c], antes[a]), c, a) for c in chaves for a in antes):
            if d <= MESMO_LUGAR and c in faltam and a in livres:
                saida[c] = a
                faltam.remove(c)
                livres.remove(a)
        if len(chaves) == len(antes):
            saida |= dict(zip(faltam, livres))
    return saida


# --- comandos -----------------------------------------------------------------------------------------------------------
def _guardar(edificio, descricao: str, mudar):
    from estructo.modelo import comandos as cm
    antes = da(edificio)
    nova = copy.deepcopy(antes) if antes is not None else OrganizacaoMetalica()
    mudar(nova)
    if antes is None:
        return cm.Diferenca(descricao, edificio.id, criados=(cm.Entrada(nova.id, "OrganizacaoMetalica", "", 0, nova),))
    if nova == antes:
        raise cm.ComandoRecusado("nada mudou")
    return cm.Diferenca(descricao, edificio.id, alterados=(cm.Entrada(nova.id, "OrganizacaoMetalica", "", antes=copy.deepcopy(antes), depois=nova),))


def _existentes(edificio) -> set[str]:
    return {x.id for lista in (edificio.pilares, edificio.barras_metalicas, edificio.chapas_metalicas, edificio.conjuntos_metalicos,
                               *(p.vigas for p in edificio.pavimentos)) for x in lista}


def _com(guardados: dict[str, str], agora: dict[str, str], existentes: set[str]) -> dict[str, str]:
    """`agora`: o valor de cada peça da lista. O elemento sem peça na lista guarda o dele enquanto existir no modelo: a viga de eixo quebrado,
    sem detalhe de fabricação, volta ao lote quando volta à reta."""
    por: dict[str, dict[str, str]] = {}
    for chave, v in agora.items():
        por.setdefault(chave.partition(SEPARADOR)[0], {})[chave] = v
    saida = {c: v for c, v in guardados.items() if (i := c.partition(SEPARADOR)[0]) not in por and i in existentes}
    for ident, valores in por.items():
        if len(set(valores.values())) == 1:
            saida |= {ident: v for v in set(valores.values()) if v}
        else:
            saida |= {c: v for c, v in valores.items() if v}
    return saida


def definir(edificio, escolhidas: Iterable[str], lugares: dict[str, tuple], lote: str | None = None, fase: str | None = None):
    """A diferença que põe as peças `escolhidas` (chaves) num lote, numa fase ou nos dois; "" tira. `lugares`: {chave: centro} de todas as peças
    de agora."""
    from estructo.modelo import comandos as cm
    escolhidas = set(escolhidas) & set(lugares)
    if not escolhidas:
        raise cm.ComandoRecusado("escolha antes as peças de aço")
    novos = {campo: " ".join(v.split()) for campo, v in (("lote", lote), ("fase", fase)) if v is not None}
    if not novos:
        raise cm.ComandoRecusado("diga o lote ou a fase")
    for campo, v in novos.items():
        if len(v) > TAMANHO:
            raise cm.ComandoRecusado(f"o nome {'do lote' if campo == 'lote' else 'da fase'} passa de {TAMANHO} letras")

    antes, existentes = da(edificio), _existentes(edificio)

    def mudar(o: OrganizacaoMetalica) -> None:
        agora = valores(antes, lugares)
        for k, campo in enumerate(("lote", "fase")):         # os dois, porque o número do trecho pode ter mudado
            do_campo = {c: novos[campo] if campo in novos and c in escolhidas else v[k] for c, v in agora.items()}
            setattr(o, campo + "s", _com(getattr(o, campo + "s"), do_campo, existentes))
        com_numero = {c.partition(SEPARADOR)[0] for d in (o.lotes, o.fases) for c in d if SEPARADOR in c}
        novas: dict[str, list] = {}
        for c, p in lugares.items():
            if (i := c.partition(SEPARADOR)[0]) in com_numero:
                novas.setdefault(i, []).append((int(c.partition(SEPARADOR)[2]), [round(float(v), 3) for v in p]))
        o.lugares = {i: p for i, p in o.lugares.items() if i in com_numero} | {i: [p for _n, p in sorted(ps)] for i, ps in novas.items()}
    if antes is None and not any(novos.values()):
        raise cm.ComandoRecusado("nada mudou")
    texto = ", ".join(f"{campo} {v}" if v else f"sem {campo}" for campo, v in novos.items())
    return _guardar(edificio, f"{texto[:1].upper()}{texto[1:]}: {len(escolhidas)} peça{'s' if len(escolhidas) > 1 else ''} de aço", mudar)


def problema_da_busca(b: BuscaSalva) -> str:
    """Por que a busca não roda; vazio se roda."""
    if not b.condicoes:
        return "a busca não tem condição"
    for c in b.condicoes:
        tipo = CAMPOS.get(c.campo)
        if tipo is None or c.operador not in OPERADORES[tipo]:
            return f"condição desconhecida ({c.campo} {c.operador})"
        if tipo == NUMERO and numero(c.valor) is None:
            return f"«{c.campo}» pede um número"
        if not c.valor.strip() and c.operador not in ("é", "não é"):
            return f"falta o valor de «{c.campo} {c.operador}»"
    return ""


def numero(texto: str) -> float | None:
    import math
    texto = texto.strip().replace(" ", "")
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    elif texto.count(".") > 1 or (texto.count(".") == 1 and len(texto.rpartition(".")[2]) == 3 and texto.partition(".")[0].strip("-") not in ("", "0")):
        texto = texto.replace(".", "")                 # «1.200» é mil e duzentos
    try:
        v = float(texto)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def salvar_busca(edificio, busca: BuscaSalva):
    """Guarda a busca; a de mesmo nome é trocada."""
    from estructo.modelo import comandos as cm
    busca = copy.deepcopy(busca)
    busca.nome = " ".join(busca.nome.split())
    if not busca.nome:
        raise cm.ComandoRecusado("dê um nome à busca")
    if problema := problema_da_busca(busca):
        raise cm.ComandoRecusado(problema)

    def mudar(o: OrganizacaoMetalica) -> None:
        k = next((k for k, b in enumerate(o.buscas) if b.nome.casefold() == busca.nome.casefold()), len(o.buscas))
        o.buscas[k:k + 1] = [busca]
    return _guardar(edificio, f"Salvar a busca «{busca.nome}»", mudar)


def apagar_busca(edificio, nome: str):
    from estructo.modelo import comandos as cm
    o = da(edificio)
    if o is None or all(b.nome != nome for b in o.buscas):
        raise cm.ComandoRecusado(f"não há busca com o nome {nome}")

    def mudar(o: OrganizacaoMetalica) -> None:
        o.buscas = [b for b in o.buscas if b.nome != nome]
    return _guardar(edificio, f"Apagar a busca «{nome}»", mudar)


def com_as_buscas(lista: list[OrganizacaoMetalica], outras: Iterable[OrganizacaoMetalica]) -> list[OrganizacaoMetalica]:
    """`lista` com as buscas de `outras` cujo nome ela não tem: carregar um template não troca os lotes nem as buscas da obra."""
    novas = [b for o in outras for b in o.buscas]
    if not novas:
        return lista
    o = copy.deepcopy(lista[0]) if lista else OrganizacaoMetalica()
    ja = {b.nome.casefold() for b in o.buscas}
    o.buscas += copy.deepcopy([b for b in novas if b.nome.casefold() not in ja])
    return [o]


# --- arquivo, cópia e validação -----------------------------------------------------------------------------------------
def trocar_ids(o: OrganizacaoMetalica, mapa: dict[str, str]) -> None:
    def nova(chave: str) -> str:
        ident, separador, n = chave.partition(SEPARADOR)
        return mapa.get(ident, ident) + separador + n
    o.lotes, o.fases, o.lugares = ({nova(c): v for c, v in d.items()} for d in (o.lotes, o.fases, o.lugares))


def construir_organizacao(dados: dict, construir) -> OrganizacaoMetalica:
    dados = dict(dados)
    if isinstance(dados.get("buscas"), list):
        dados["buscas"] = [construir(BuscaSalva, {**b, "condicoes": [construir(CondicaoDeBusca, c, "condição") for c in b.get("condicoes", [])]}, "busca")
                           for b in dados["buscas"]]
    return construir(OrganizacaoMetalica, dados, "lotes e fases das peças")


def validar_organizacao(lista: Iterable[OrganizacaoMetalica]) -> list[str]:
    lista = list(lista)
    erros = ["mais de uma organização de lotes e fases."] if len(lista) > 1 else []
    for o in lista:
        for d in (o.lotes, o.fases):
            if not isinstance(d, dict) or not all(isinstance(c, str) and c and isinstance(v, str) and v for c, v in d.items()):
                erros.append("lote ou fase inválido nas peças de aço.")
        if not isinstance(o.lugares, dict) or not all(isinstance(ps, list) and all(isinstance(p, (list, tuple)) and len(p) == 3 for p in ps) for ps in o.lugares.values()):
            erros.append("lugar inválido nas peças de aço em lotes.")
        nomes = [b.nome.casefold() for b in o.buscas if isinstance(b.nome, str)]
        if len(nomes) != len(o.buscas) or not all(nomes) or len(set(nomes)) < len(nomes):
            erros.append("busca salva sem nome ou com nome repetido.")
        erros += [f"busca «{b.nome}»: {problema}." for b in o.buscas if (problema := problema_da_busca(b))]
    return erros
