"""O arranjo das folhas da fabricação metálica (MET.22e, pedido do Eng. Rodrigo de 25/12/2026): para cada conjunto de peças, uma peça por
folha em A4, A3 ou A2, ou várias por folha em A2 ou A1. Sem escolha, o de sempre: várias por folha, no formato da Nomenclatura das folhas.
Sem Qt.

A escolha fica nos critérios de pranchas (`arranjo_metalicas`). Na folha individual, o desenho que não cabe vai para a escala seguinte e, só
sem escala, para o formato maior. No A3 e no A4 o carimbo é uma faixa no pé da folha (`folha.papel`).
"""
from __future__ import annotations

from estructo.aplicacoes.metalica_folha import CHAPAS, CONJUNTOS, ITEM, LIGACOES, LISTAS, MONTAGEM
from estructo.modelo.pranchas import INDIVIDUAL, VARIAS

GRUPOS = {CONJUNTOS: "Peças e conjuntos", CHAPAS: "Chapas", LIGACOES: "Ligações"}
OPCOES = ((), (INDIVIDUAL, "A4"), (INDIVIDUAL, "A3"), (INDIVIDUAL, "A2"), (VARIAS, "A2"), (VARIAS, "A1"))
FOLGA_MM = 6.0                         # entre o desenho e a moldura
SERIE = ("A4", "A3", "A2", "A1", "A0")

# AS.2z3 (Eng. Rodrigo, 01/01/2027: «Não misture as pranchas: perspectivas deve ficar em uma folha, locação em outra, elevações e cortes em
# outra, etc» e «Siga a mesma sequência e lógica do detalhe da quadra»): o assunto de cada folha, na ordem em que saem. É o sufixo do título
PERSPECTIVAS, LOCACAO, PLANTAS, ELEVACOES, TORRES, TELHAS, PISOS = (
    " - perspectivas", " - locação dos pilares e bases", " - plantas de montagem", " - elevações e cortes", " - torres e escadas",
    " - telhamento e fechamentos", " - lajes de steel deck")
DAS_LIGACOES, DETALHES_DAS_TELHAS, DETALHES_DOS_PISOS = (
    " - ligações", " - detalhes do telhamento e dos fechamentos", " - detalhes das lajes de steel deck e dos pinos")
DOS_CONJUNTOS, DAS_CHAPAS, DAS_LISTAS = " - conjuntos", " - chapas", " - lista de material"
ASSUNTOS = (PERSPECTIVAS, LOCACAO, PLANTAS, ELEVACOES, TORRES, TELHAS, PISOS, DAS_LIGACOES, DETALHES_DAS_TELHAS, DETALHES_DOS_PISOS,
            DOS_CONJUNTOS, DAS_CHAPAS, DAS_LISTAS)
# pelo começo do item do inventário ou, sem ele, do nome do desenho: o primeiro que serve
_MONTAGEM = (("Perspectiva", PERSPECTIVAS), ("Locação", LOCACAO), ("Planta de telhamento", TELHAS), ("Fechamento da parede", TELHAS),
             ("Paginação dos painéis", TELHAS), ("Laje de steel deck", PISOS), ("Pinos da laje", PISOS), ("Planta", PLANTAS),
             ("Detalhes das torres", TORRES))
_LIGACOES = (("Lista de telhas", DAS_LISTAS), ("Detalhes do telhamento", DETALHES_DAS_TELHAS), ("Detalhes das calhas", DETALHES_DAS_TELHAS), ("Fixações típicas", DETALHES_DAS_TELHAS),
             ("Chapas recortadas", DETALHES_DAS_TELHAS),
             ("Cortes da laje de steel deck", DETALHES_DOS_PISOS), ("Detalhes típicos da laje", DETALHES_DOS_PISOS),
             ("Vigas mistas", DETALHES_DOS_PISOS))
_DA_VISTA = {"Vista 3D": PERSPECTIVAS, "Planta": PLANTAS}            # a vista criada pelo usuário, com o nome dele: pelo tipo


def assunto(doc, criterios=None) -> str:
    """O assunto da folha do desenho metálico (um dos `ASSUNTOS`); vazio no que não é da fabricação metálica."""
    from estructo.aplicacoes import trelicada_desenho as td
    ap = doc.aplicacao or {}
    grupo, nome = ap.get(td.FOLHA_LAJES), ap.get(ITEM) or doc.nome or ""
    if grupo == CONJUNTOS:
        return DOS_CONJUNTOS
    if grupo == LISTAS:
        return DAS_LISTAS
    if grupo == CHAPAS and nome.startswith("Chumbador"):     # «junto com o detalhe da base na mesma folha da locação» (Eng. Rodrigo, 01/01/2027)
        return LOCACAO
    if grupo == CHAPAS:       # com uma chapa por folha, a simbologia dos furos vai com a lista, e não sozinha
        return DAS_LISTAS if not ap.get("marca") and (nome.startswith("Lista") or uma_por_folha(criterios, CHAPAS)) else DAS_CHAPAS
    if grupo not in (MONTAGEM, LIGACOES):
        return ""
    if ap.get("vista_id"):
        return _DA_VISTA.get(ap.get("tipo_da_vista"), ELEVACOES) if grupo == MONTAGEM else DAS_LIGACOES
    if grupo == LIGACOES and "pecas" in ap:                  # só o detalhe da base guarda as peças; o nome dele o usuário pode trocar
        return LOCACAO                                       # «Faça o detalhe de base junto com a planta de locação» (Eng. Rodrigo, 01/01/2027)
    regras, resto = (_MONTAGEM, ELEVACOES) if grupo == MONTAGEM else (_LIGACOES, DAS_LIGACOES)
    return next((a for comeco, a in regras if nome.startswith(comeco)), resto)


def rotulo(opcao, padrao: str = "A1") -> str:
    if not opcao:
        return f"Várias por folha, {padrao} (padrão)"
    return f"{'Uma por folha' if opcao[0] == INDIVIDUAL else 'Várias por folha'}, {opcao[1]}"


def arranjo(criterios, grupo: str) -> tuple:
    """(modo, formato) escolhido para o conjunto de peças; vazio: o de sempre."""
    return tuple((getattr(criterios, "arranjo_metalicas", None) or {}).get(grupo, ()))


def uma_por_folha(criterios, grupo: str) -> bool:
    return arranjo(criterios, grupo)[:1] == (INDIVIDUAL,)


def espacos(formato: str, criterios=None) -> tuple[tuple[float, float], ...]:
    """(largura, altura) em mm dos lugares livres da folha, ao lado e acima do carimbo."""
    from estructo.desenho import folha as fl
    from estructo.modelo.emissao import CONTEUDO_METALICA
    p = fl.papel(formato, criterios, CONTEUDO_METALICA)
    return tuple((r[2] - r[0] - 2 * FOLGA_MM, r[3] - r[1] - 2 * FOLGA_MM) for r in p.faixas_livres
                 if min(r[2] - r[0], r[3] - r[1]) > 2 * FOLGA_MM)


def limites(criterios) -> dict[str, tuple]:
    """{conjunto de peças: espaços em que o desenho tem de caber} dos que têm formato escolhido."""
    return {g: espacos(a[1], criterios) for g in GRUPOS if (a := arranjo(criterios, g))}


def tamanho(doc) -> tuple[float, float]:
    """(largura, altura) do desenho em mm de papel."""
    from estructo.desenho import folha as fl
    c = fl.caixa_ocupada(doc) or (0.0, 0.0, 0.0, 0.0)
    return (c[2] - c[0]) * 1000.0 / doc.escala, (c[3] - c[1]) * 1000.0 / doc.escala


def _lugar(doc, formato: str, criterios) -> tuple[float, float] | None:
    """O canto inferior esquerdo do desenho centrado no maior espaço livre em que ele cabe."""
    from estructo.desenho import folha as fl
    from estructo.modelo.emissao import CONTEUDO_METALICA
    w, h = tamanho(doc)
    faixas = [r for r in fl.papel(formato, criterios, CONTEUDO_METALICA).faixas_livres
              if w <= r[2] - r[0] - 2 * FOLGA_MM + 1e-6 and h <= r[3] - r[1] - 2 * FOLGA_MM + 1e-6]
    if not faixas:
        return None
    r = max(faixas, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
    return (r[0] + r[2] - w) / 2, (r[1] + r[3] - h) / 2


def _nome(doc) -> str:
    from estructo.aplicacoes import trelicada_desenho as td
    return f"Conjunto {doc.nome}" if doc.aplicacao.get(td.FOLHA_LAJES) == CONJUNTOS else doc.nome


def individuais(edificio, docs, formato: str, criterios, titulo, novas, criados) -> tuple[list, list[str]]:
    """Uma folha para cada documento, com o desenho centrado e o nome dele no título. `titulo(sufixo)`: o título livre. Devolve (os que
    não couberam nem na A0, avisos do que passou para um formato maior)."""
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    from estructo.modelo import emissao as em
    fora, maiores = [], {}
    for doc in docs:
        achado = next(((f, p) for f in SERIE[SERIE.index(formato):] if (p := _lugar(doc, f, criterios)) is not None), None)
        if achado is None:
            fora.append(doc)
            continue
        if achado[0] != formato:
            maiores.setdefault(achado[0], []).append(doc.nome)
        folha = em.Folha(titulo(f" - {_nome(doc)}"), em.CONTEUDO_METALICA, achado[0], "")
        edificio.folhas.append(folha)
        novas.append(folha)
        dif = fl.inserir_vista(edificio, folha.id, doc.id, posicao=achado[1], criterios=criterios)
        cm.aplicar(edificio, dif)
        criados.append(dif)
    return fora, [f"{', '.join(nomes)}: não cabe em {formato}, saiu em {f}" for f, nomes in maiores.items()]


def nas_folhas(edificio, nomes=None) -> tuple[list[str], list]:
    """(ids das vistas dos desenhos metálicos nas folhas ainda não emitidas, folhas que ficam vazias sem elas). `nomes`: só esses
    desenhos ou itens do inventário. O esquema de localização da folha que fica sem pilares sai inteiro, com o desenho dele (AS.2y)."""
    from estructo.aplicacoes.metalica_folha import ITEM, TIPO
    from estructo.aplicacoes.metalica_pilar import LOCALIZACAO, NA_FOLHA
    docs = {d.id for d in edificio.documentos if d.tipo == TIPO and (nomes is None or d.nome in nomes or d.aplicacao.get(ITEM) in nomes)}
    abertas = {f.id: f for f in edificio.folhas if f.revisao < 0}
    vistas = [v for v in edificio.vistas_folha if v.documento_id in docs and v.folha_id in abertas]
    tiradas = {v.id for v in vistas}
    esquemas = {d.id for d in edificio.documentos if d.tipo == TIPO and NA_FOLHA in d.aplicacao}
    pilares = {d.id for d in edificio.documentos if d.tipo == TIPO and LOCALIZACAO in d.aplicacao}
    ficam = [v for v in edificio.vistas_folha if v.id not in tiradas and v.documento_id not in esquemas]
    sem_pilar = {v.folha_id for v in vistas} - {v.folha_id for v in ficam if v.documento_id in pilares}
    dos_esquemas = [v for v in edificio.vistas_folha if v.documento_id in esquemas and v.folha_id in sem_pilar]
    ids = [*(v.id for v in vistas if v.documento_id not in esquemas), *(i for v in dos_esquemas for i in (v.id, v.documento_id))]
    com_outras = {v.folha_id for v in ficam}
    return ids, [abertas[i] for i in dict.fromkeys(v.folha_id for v in vistas) if i not in com_outras]
