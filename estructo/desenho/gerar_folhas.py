"""«Gerar detalhamento» (pedido do Eng. Rodrigo, 25/11/2026). Sem Qt.

As folhas não nascem do processamento: o usuário escolhe, livremente, o que vai para folhas (fôrmas, armaduras de
fundações, pilares, vigas, lajes, escadas, contenções) e de quais pavimentos, e o «Gerar detalhamento» monta:

- Fôrmas: uma folha «Formas» por pavimento escolhido que ainda não tem (a planta entra na emissão, P.7l).
- Armaduras: os detalhes da categoria que ainda não estão em folha nenhuma (o desenho tirado de propósito, com a tarja
  «Desenho fora do projeto», fica de fora), por pavimento (pilares, fundações e contenções são do edifício), entram na
  folha do mesmo conteúdo e pavimento ainda não emitida ou numa folha nova (nome padrão e primeiro formato preferido da
  Nomenclatura das folhas), na ordem da numeração e com as folhas de continuação («… 2», `arvore_detalhes
  .puxar_com_continuacao`).

Não muda o edifício: devolve as folhas novas e uma diferença única das vistas, para a tela pôr as folhas e executar a
diferença no desfazer (MCP: os mesmos dois passos).
"""
from __future__ import annotations

from dataclasses import dataclass, field

FORMAS = "formas"
CATEGORIAS = (                                  # (chave, rótulo); as armaduras pela pasta da árvore
    (FORMAS, "Fôrmas"), ("fundacoes", "Armaduras de fundações"), ("pilares", "Armaduras de pilares"),
    ("vigas", "Armaduras de vigas"), ("lajes", "Armaduras de lajes"), ("escadas", "Armaduras de escadas"),
    ("contencoes", "Armaduras de contenções"),
)
ROTULOS = dict(CATEGORIAS)


@dataclass
class ResultadoGerar:
    novas: list = field(default_factory=list)           # Folha, a pôr na lista de emissão antes da diferença
    diferenca: object = None
    nao_couberam: list = field(default_factory=list)    # nomes dos detalhes maiores que uma folha vazia
    resumo: list = field(default_factory=list)          # «Vigas — Térreo: 6 detalhes em 1 folha»


def _livres(edificio, categoria: str, pavimentos) -> dict[str, list]:
    """{pavimento_id: [documento]} dos detalhes da categoria sem vista em folha nenhuma e sem a tarja de fora."""
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import tarja_igualado as tj
    from estructo.desenho.montagem import chave_natural
    ids = {p.id for p in edificio.pavimentos}
    com_vista = {v.documento_id for v in edificio.vistas_folha}
    grupos: dict[str, list] = {}
    for d in edificio.documentos:
        if ad.pasta_efetiva(d) != categoria or d.id in com_vista or tj.fora_do_projeto(d):
            continue
        pav = "" if categoria in ad.PASTAS_DO_EDIFICIO or d.pavimento_id not in ids else d.pavimento_id
        if pavimentos is not None and pav and pav not in pavimentos:
            continue
        grupos.setdefault(pav, []).append(d)
    for lista in grupos.values():
        lista.sort(key=lambda d: (chave_natural(d.nome), d.id))
    return grupos


def gerar(edificio, categorias, pavimentos=None, criterios=None, escritorio: bool | None = None) -> ResultadoGerar:
    """As folhas das `categorias` (chaves de `CATEGORIAS`) para os `pavimentos` (ids; None = todos)."""
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho.folha import CONTEUDO_DA_PASTA
    from estructo.modelo import comandos as cm
    from estructo.modelo import emissao as em
    if escritorio is None:
        escritorio = getattr(criterios, "modelo_carimbo", "") == "Escritório"
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    escolhidos = set(pavimentos) if pavimentos is not None else None
    r = ResultadoGerar(diferenca=cm.Diferenca("Gerar detalhamento", edificio.id))
    criados, novas = [], []
    try:
        if FORMAS in categorias:
            for p in sorted(edificio.pavimentos, key=lambda p: -p.cota):
                if escolhidos is not None and p.id not in escolhidos:
                    continue
                if any(f.conteudo == "Formas" and f.pavimento_id == p.id for f in edificio.folhas):
                    continue
                f = em.Folha(em.titulo_sugerido("Formas", p.nome, edificio.folhas, escritorio, p.id, criterios),
                             "Formas", em.formatos_preferidos("Formas", criterios)[0], p.id)
                edificio.folhas.append(f)
                novas.append(f)
                r.resumo.append(f"Fôrmas — {p.nome}: folha {f.titulo}")
        for categoria, _rotulo in CATEGORIAS:
            if categoria == FORMAS or categoria not in categorias:
                continue
            conteudo = CONTEUDO_DA_PASTA[categoria]
            for pav, docs in _livres(edificio, categoria, escolhidos).items():
                folha = next((f for f in reversed(edificio.folhas) if f.conteudo == conteudo
                              and f.pavimento_id == pav and f.revisao < 0), None)
                if folha is None:
                    folha = em.Folha(em.titulo_sugerido(conteudo, nomes.get(pav, ""), edificio.folhas, escritorio,
                                                        pav, criterios),
                                     conteudo, em.formatos_preferidos(conteudo, criterios)[0], pav)
                    edificio.folhas.append(folha)
                    novas.append(folha)
                p = ad.puxar_com_continuacao(edificio, folha.id, [d.id for d in docs], criterios)
                cm.aplicar(edificio, p.diferenca)
                criados.append(p.diferenca)
                for f in p.novas:
                    edificio.folhas.append(f)
                    novas.append(f)
                faltam = {d for d in p.nao_couberam}
                r.nao_couberam += [d.nome for d in docs if d.id in faltam]
                n = len(docs) - len(faltam)
                r.resumo.append(f"{ROTULOS[categoria]} — {nomes.get(pav, 'Edifício')}: {n} detalhe(s) em "
                                f"{1 + len(p.novas)} folha(s)")
    finally:
        for dif in reversed(criados):
            cm.reverter(edificio, dif)
        for f in novas:
            edificio.folhas.remove(f)
    r.novas = novas
    r.diferenca = cm.Diferenca("Gerar detalhamento", edificio.id,
                               criados=tuple(e for d in criados for e in d.criados),
                               alterados=tuple(e for d in criados for e in d.alterados),
                               apagados=tuple(e for d in criados for e in d.apagados))
    return r
