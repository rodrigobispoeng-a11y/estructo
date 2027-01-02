"""BP.3: a biblioteca do escritório em dados simples, para os comandos da IA: listar, ler, criar, copiar, editar, apagar e tirar de uso. Sem Qt.

Os números vêm nas unidades da Central, declaradas em `UNIDADES`. Quem muda a biblioteca aqui devolve uma `Mudanca`, que só roda quando o
engenheiro aceita: `fazer` recebe a versão do arquivo naquele momento e confere tudo de novo.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields, replace
from typing import Any, Callable

from estructo.aco import biblioteca as bb
from estructo.aco import materiais as mt
from estructo.aco import meios_proprios as mp
from estructo.modelo import catalogo_steel_deck as ct
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo import produtos_proprios as pp

PERFIS, ACOS, MEIOS, PRODUTOS = GRUPOS = ("perfis", "aços", "meios de ligação", "telhas e painéis")
FABRICA, ESCRITORIO, PROJETO = "fábrica", "escritório", "projeto aberto"
_SINGULAR = {PERFIS: "perfil", ACOS: "aço", MEIOS: "meio de ligação", PRODUTOS: "produto"}
_GUARDAR = {PERFIS: bb.guardar_perfil, ACOS: bb.guardar_aco, MEIOS: bb.guardar_meio, PRODUTOS: bb.guardar_produto}
_LISTA = dict(zip(GRUPOS, ("perfis", "acos", "meios", "produtos")))
_EM_MM = ("util", "altura", "passo", "crista", "rampa", "laje_minima")
_DO_PRODUTO = ("nome", "linha", "fonte", "comprimento", *_EM_MM, "espessuras", "isolante", "inclinacao", "borda_na_crista")
_MEDIDAS_DO_PERFIL = ("tipo", "h", "b", "tw", "tf", "raio", "enrijecedor", "mesa", "b_inf", "tf_inf")
_DA_ESPESSURA = ("e", "peso", "apoio", "nucleo")
_DO_DECK = tuple(c for c, *_ in ct.CAMPOS)
UNIDADES = {
    PERFIS: "medidas em mm, area em cm² e massa em kg/m; area e massa em zero são calculadas",
    ACOS: "fy e fu em MPa",
    MEIOS: "fyb, fub e tau em MPa e d_max em mm (zero: sem limite); no eletrodo, fub é o fw; em medidas (parabolt), "
           + ", ".join(f"{c} em {u}" if u else c for c, _r, u in mp.COLUNAS),
    PRODUTOS: "medidas em mm, menos o comprimento, em m; em cada item de espessuras, e e nucleo em mm, peso em kg/m², apoio (maior distância entre apoios) "
              "em m e, no steel deck, laje: " + ", ".join(f"{c} em {u}" if u else c for c, _r, u, _k in ct.CAMPOS),
}


@dataclass(frozen=True)
class Mudanca:
    descricao: str
    fazer: Callable[[bb.Biblioteca], Any]
    nomes: tuple[str, ...] = ()
    detalhe: str = ""                                        # os valores e os avisos, para o engenheiro ver antes de aceitar


def _grupo(grupo: str) -> str:
    if grupo not in GRUPOS:
        raise ValueError(f"grupo desconhecido: {grupo} (use {', '.join(GRUPOS)})")
    return grupo


def _proprios(grupo: str) -> dict:
    return bb.definicoes()[GRUPOS.index(grupo)]


def _do_escritorio(b: bb.Biblioteca, grupo: str) -> list:
    return getattr(b, _LISTA[grupo])


def _origem(grupo: str, nome: str) -> str:
    if nome in bb.so_do_projeto()[GRUPOS.index(grupo)]:
        return PROJETO
    return ESCRITORIO if any(x.nome == nome for x in _do_escritorio(bb.do_escritorio(), grupo)) else FABRICA


# --- item ↔ dados -------------------------------------------------------------------------------------------------------
def _mm(m: float) -> float:
    return round(m * 1000, 6)


def para_json(x) -> dict:
    if isinstance(x, mp.Meio):
        return asdict(x) | {"tau": list(x.tau), "medidas": [dict(zip((c for c, _r, _u in mp.COLUNAS), linha)) for linha in x.medidas]}
    if not isinstance(x, pp.ProdutoProprio):
        return asdict(x)
    espessuras = []
    for k, v in enumerate(x.variantes):
        d = {"e": _mm(v.e), "peso": v.peso, "apoio": v.apoio} | ({"nucleo": _mm(v.nucleo)} if x.linha in pp.COM_NUCLEO else {})
        espessuras.append(d | ({"laje": dict(zip(_DO_DECK, x.deck[k]))} if x.deck else {}))
    return {"nome": x.nome, "linha": x.linha, "fonte": x.fonte, "comprimento": x.comprimento, **{c: _mm(getattr(x, c)) for c in _EM_MM}, "espessuras": espessuras} | (
        {"isolante": x.isolante} if x.linha in pp.COM_NUCLEO else {}) | ({"inclinacao": x.inclinacao} if x.inclinacao != 0.05 else {}) | (
        {"borda_na_crista": True} if x.borda_na_crista else {})


def _campos(d, permitidos, onde: str) -> dict:
    if not isinstance(d, dict):
        raise ValueError(f"{onde}: esperado um objeto com os campos {', '.join(permitidos)}")
    if fora := [str(c) for c in d if c not in permitidos]:
        raise ValueError(f"{onde}: campo desconhecido: {', '.join(fora)} (use {', '.join(permitidos)})")
    return d


def _numeros(d: dict, campos, onde: str) -> dict[str, float]:
    saida = {}
    for c in campos:
        v = d.get(c, 0.0)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError(f"{onde}: {c} não é número")
        saida[c] = float(v)
    return saida


def _lista(v, onde: str) -> list:
    if not isinstance(v, (list, tuple)):
        raise ValueError(f"{onde}: esperada lista")
    return list(v)


def de_json(grupo: str, dados: dict):
    """O item a partir dos dados; o que falta fica no valor padrão. `ValueError` com o motivo."""
    if grupo == PRODUTOS:
        return _produto(dados)
    classe = {PERFIS: bb.PerfilProprio, ACOS: mt.Aco, MEIOS: mp.Meio}[grupo]
    d = dict(_campos(dados, [f.name for f in fields(classe)], _SINGULAR[grupo]))
    if faltam := [c for c in (("nome", "fy", "fu") if grupo == ACOS else ("nome", "tipo")) if c not in d]:
        raise ValueError(f"falta {', '.join(faltam)}")
    if "medidas" in d:
        colunas = [c for c, _r, _u in mp.COLUNAS]
        d["medidas"] = tuple(tuple(_numeros(_campos(x, colunas, "medidas"), colunas, "medidas").values()) for x in _lista(d["medidas"], "medidas"))
    if "tau" in d:
        d["tau"] = tuple(_lista(d["tau"], "tau"))
    return classe(**d)


def _produto(dados: dict) -> pp.ProdutoProprio:
    d = _campos(dados, _DO_PRODUTO, "produto")
    if faltam := [c for c in ("nome", "linha", "util", "comprimento", "espessuras") if c not in d]:
        raise ValueError(f"falta {', '.join(faltam)}")
    linha, medidas = d["linha"], {c: round(v / 1000, 9) for c, v in _numeros(d, _EM_MM, "produto").items()}
    if "isolante" in d and linha not in pp.COM_NUCLEO:
        raise ValueError("só a telha termoacústica tem isolante")
    variantes, deck = [], []
    for x in _lista(d["espessuras"], "espessuras"):
        _campos(x, (*_DA_ESPESSURA, "laje"), "espessuras")
        v = _numeros(x, _DA_ESPESSURA, "espessuras")
        e, nucleo = round(v["e"] / 1000, 9), round(v["nucleo"] / 1000, 9)
        variantes.append(pr.Variante(pp.nome_da_variante(linha, e, nucleo, d.get("isolante", "PIR")), e, v["peso"] or (pp.peso_da_bobina(e, medidas["util"]) if linha == pr.TELHA else 0.0),
                                     v["apoio"], nucleo))
        laje = _campos(x.get("laje", {}), _DO_DECK, "laje")
        if laje and linha != pr.DECK:
            raise ValueError("só o steel deck tem os dados da laje")
        deck.append(tuple(_numeros({"gama_sl": 1.25} | laje, _DO_DECK, "laje").values()))
    return pp.completo(pp.ProdutoProprio(d["nome"], linha, comprimento=_numeros(d, ("comprimento",), "produto")["comprimento"], variantes=tuple(variantes),
                                         cor=next((p.cor for p in pr.PRODUTOS.values() if p.linha == linha), (0.7, 0.7, 0.7)), fonte=d.get("fonte", ""), isolante=d.get("isolante", "PIR"),
                                         inclinacao=_numeros({"inclinacao": 0.05} | d, ("inclinacao",), "produto")["inclinacao"],
                                         deck=tuple(deck) if linha == pr.DECK else (), borda_na_crista=d.get("borda_na_crista", False), **medidas))


def _copia(grupo: str, nome: str, livre: str, tipo: str = ""):
    """O item que vale com esse nome, do escritório, do projeto ou de fábrica, com o nome `livre`. `tipo`: nos meios de fábrica, que repetem nomes."""
    if (proprio := _proprios(grupo).get(nome)) is not None:
        return replace(proprio, nome=livre)
    if grupo == PERFIS and nome in pf.catalogo():
        return bb.de_catalogo(pf.perfil(nome), livre)
    if grupo == ACOS and (a := next((a for a in mt.ACOS if a.nome == nome), None)):
        return replace(a, nome=livre)
    if grupo == MEIOS and (tipos := [t for t, n in mp.que_valem() if n == nome and t and tipo in ("", t)]):
        if len(tipos) > 1:
            raise ValueError(f"há mais de um {nome}: informe o tipo ({', '.join(tipos)})")
        return mp.de_fabrica(tipos[0], nome, livre)
    if grupo == PRODUTOS and nome in pr.PRODUTOS:
        return pp.de_fabrica(nome, livre)
    raise ValueError(f"{nome} não existe em {grupo}")


# --- leitura ------------------------------------------------------------------------------------------------------------
def _linhas(grupo: str) -> list[tuple[str, str]]:
    """(categoria, nome) dos que valem agora."""
    if grupo == PERFIS:
        return [(p.categoria or p.familia, p.nome) for p in pf.catalogo().values()]
    if grupo == ACOS:
        return [("", a.nome) for a in mt.acos()]
    return [(t or "Chumbador da NBR 8800", n) for t, n in mp.que_valem()] if grupo == MEIOS else [(p.linha, p.nome) for p in pr.produtos().values()]


def listar(grupo: str = "", categoria: str = "", busca: str = "") -> dict:
    """Sem grupo, a contagem de cada um. Os perfis são muitos: sem categoria nem busca, vêm só as categorias."""
    if not grupo:
        return {"grupos": {g: len(_linhas(g)) for g in GRUPOS}, "categorias_do_escritorio": list(bb.do_escritorio().categorias)}
    todas = _linhas(_grupo(grupo))
    categorias: dict[str, int] = {}
    for c, _n in todas:
        categorias[c] = categorias.get(c, 0) + 1
    if categoria and categoria not in categorias:
        raise ValueError(f"categoria desconhecida: {categoria} (use {', '.join(categorias)})")
    if grupo == PERFIS and not (categoria or busca.strip()):
        return {"grupo": grupo, "categorias": categorias}
    procura, em_uso = busca.casefold().replace(" ", ""), bb.fixados()
    itens = []
    for c, n in todas:
        if (not categoria or c == categoria) and procura in n.casefold().replace(" ", ""):
            item = {"nome": n, "categoria": c, "origem": _origem(grupo, n), "em_uso_no_projeto": n in em_uso}
            itens.append(item | ({"fora_de_uso": pf.fora_de_uso(pf.perfil(n))} if grupo == PERFIS else {}))
    return {"grupo": grupo, "itens": itens}


def ler(grupo: str, nome: str, tipo: str = "") -> dict:
    saida = {"grupo": _grupo(grupo), "origem": _origem(grupo, nome), "em_uso_no_projeto": nome in bb.fixados(), "unidades": UNIDADES[grupo]}
    if grupo == PERFIS and nome in pf.catalogo():
        p = pf.perfil(nome)
        saida |= {"propriedades": {f"{s} ({u})": round(v, casas) for s, v, u, casas in bb.propriedades(p)}, "fora_de_uso": pf.fora_de_uso(p)}
        if pf.nome_do_componente(p) != nome:                 # a dupla cantoneira e o caixão
            return saida | {"dados": {"nome": nome}, "feito_de": pf.nome_do_componente(p)}
    return saida | {"dados": para_json(_copia(grupo, nome, nome, tipo))}


# --- mudanças -----------------------------------------------------------------------------------------------------------
def _igual(grupo: str, a, b) -> bool:
    return bb.mesma_secao(a, b) if grupo == PERFIS else a == b


def _guardar(b: bb.Biblioteca, grupo: str, item, no_lugar_de: str = "") -> None:
    if item.nome in bb.fixados() and not _igual(grupo, _proprios(grupo).get(item.nome), item):
        raise ValueError(f"{item.nome} está em uso no projeto aberto com outros valores: escolha outro nome")
    _GUARDAR[grupo](b, item, no_lugar_de)


def _com(grupo: str, item, mudancas: dict):
    """O item com os campos trocados. No perfil, a área e a massa publicadas eram as da seção antiga: sem as novas, são calculadas."""
    dados = para_json(item)
    if grupo == PERFIS and any(c in dados and dados[c] != v for c, v in mudancas.items() if c in _MEDIDAS_DO_PERFIL):
        dados |= {"area": 0.0, "massa": 0.0}
    return de_json(grupo, dados | mudancas)


def _valor(v) -> str:
    if isinstance(v, dict):
        return ", ".join(f"{c} {_valor(x)}" for c, x in v.items())
    if isinstance(v, list):
        return "; ".join(map(_valor, v))
    if isinstance(v, bool):
        return "sim" if v else "não"
    return f"{v:.10g}".replace(".", ",") if isinstance(v, (int, float)) else str(v)


def _detalhe(grupo: str, item, antes=None) -> str:
    """Os valores do item, ou só o que muda em relação a `antes`, com as unidades e os avisos da Central."""
    novos, velhos = para_json(item), para_json(antes) if antes is not None else {}
    linhas = [f"{c}: {_valor(velhos[c]) or 'vazio'} → {_valor(v) or 'vazio'}" if antes is not None else f"{c}: {_valor(v)}"
              for c, v in novos.items() if (v != velhos[c] if antes is not None else v not in ("", 0, [], [0.0, 0.0]))]
    avisos = {PERFIS: lambda _x: "", ACOS: bb.avisos_do_aco, MEIOS: mp.avisos, PRODUTOS: pp.avisos}[grupo](item)
    return "\n".join([*linhas, f"Unidades: {UNIDADES[grupo]}.", *([f"Atenção: {avisos}"] if avisos else [])])


def criar(grupo: str, dados: dict) -> Mudanca:
    item = de_json(_grupo(grupo), dados)
    return Mudanca(f"Biblioteca do escritório: criar {_SINGULAR[grupo]} {item.nome}", lambda b: _guardar(b, grupo, item), (item.nome,), _detalhe(grupo, item))


def copiar(grupo: str, nome: str, novo_nome: str = "", mudancas: dict | None = None, tipo: str = "") -> Mudanca:
    livre = novo_nome or bb.nome_livre(bb.do_escritorio(), nome)
    item = _copia(_grupo(grupo), nome, livre, tipo)
    if mudancas:
        if "nome" in mudancas:
            raise ValueError("o nome da cópia vai em novo_nome")
        item = _com(grupo, item, mudancas)
    com = f", mudando {', '.join(mudancas)}" if mudancas else ""
    return Mudanca(f"Biblioteca do escritório: copiar {_SINGULAR[grupo]} {nome} para {livre}{com}", lambda b: _guardar(b, grupo, item), (livre,),
                   _detalhe(grupo, item))


def _achar(b: bb.Biblioteca, grupo: str, nome: str, senao: str = "copie para editar"):
    item = next((x for x in _do_escritorio(b, grupo) if x.nome == nome), None)
    if item is None:
        raise ValueError(f"{nome} não é do escritório: {senao}" if nome in {n for _c, n in _linhas(grupo)} else f"{nome} não existe em {grupo}")
    return item


def editar(grupo: str, nome: str, mudancas: dict) -> Mudanca:
    _grupo(grupo)
    if not mudancas:
        raise ValueError("informe os campos a mudar")

    def fazer(b: bb.Biblioteca) -> None:
        item = _achar(b, grupo, nome)
        if nome in bb.fixados():
            raise ValueError(f"{nome} está em uso no projeto aberto: copie com outro nome")
        _guardar(b, grupo, _com(grupo, item, mudancas), nome)
    antes = _achar(bb.do_escritorio(), grupo, nome)
    return Mudanca(f"Biblioteca do escritório: editar {_SINGULAR[grupo]} {nome}, mudando {', '.join(mudancas)}", fazer, (nome,),
                   _detalhe(grupo, _com(grupo, antes, mudancas), antes))


def apagar(grupo: str, nomes: list[str]) -> Mudanca:
    """O que o projeto aberto usa continua nele, com os valores de agora."""
    _grupo(grupo)
    if not nomes:
        raise ValueError("informe os nomes a apagar")

    def fazer(b: bb.Biblioteca) -> None:
        itens = [_achar(b, grupo, n, "o de fábrica não se apaga") for n in nomes]
        setattr(b, _LISTA[grupo], [x for x in _do_escritorio(b, grupo) if x not in itens])
    usados = sorted(bb.fixados() & set(nomes))
    aviso = f" (em uso no projeto aberto, que guarda os valores: {', '.join(usados)})" if usados else ""
    return Mudanca(f"Biblioteca do escritório: apagar {', '.join(nomes)}{aviso}", fazer, tuple(nomes))


def usar_perfis(nomes: list[str], em_uso: bool) -> Mudanca:
    """Tira os perfis de fábrica das listas ou os traz de volta."""
    if not nomes:
        raise ValueError("informe os nomes dos perfis")
    for n in nomes:
        if n not in pf.catalogo():
            raise ValueError(f"{n} não existe em {PERFIS}")
        if not bb.pode_tirar_de_uso(pf.perfil(n)):
            raise ValueError(f"{n}: só se tira de uso perfil de fábrica que não é composto; o do escritório se apaga")

    def fazer(b: bb.Biblioteca) -> None:
        b.fora_de_uso = bb.com_uso(b.fora_de_uso, nomes, em_uso)
    return Mudanca(f"Biblioteca do escritório: {'pôr em uso' if em_uso else 'tirar de uso'} {', '.join(nomes)}", fazer, tuple(nomes))
