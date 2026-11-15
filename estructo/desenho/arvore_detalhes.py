"""Detalhes de armadura na árvore do edifício (P.7i, DOC-15 e DOC-16). Sem Qt.

Os documentos de desenho do edifício (`Edificio.documentos`, D-262) aparecem nas pastas da árvore pela categoria do
tipo do documento: vigas, lajes e punção nas pastas do pavimento do documento; pilares, fundações e muros nas pastas
do edifício (como no Gerenciador do TQS); detalhes típicos, plantas e pranchas avulsas na pasta Desenhos do pavimento.
O documento de categoria do pavimento sem pavimento (ou com um pavimento que não existe mais) fica na seção Desenhos
do edifício, para não sumir. Ordem natural dos nomes (V2 antes de V10).
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.desenho.montagem import chave_natural

# tipo do documento → pasta da árvore (chave do navegador)
PASTA_DO_TIPO = {
    "armadura_viga": "vigas", "armadura_laje": "lajes", "puncao": "lajes",
    "armadura_pilar": "pilares", "armadura_fundacao": "fundacoes", "armadura_muro": "contencoes",
    "armadura_escada": "escadas",
    "detalhe_tipico": "desenhos", "planta_formas": "desenhos", "prancha": "desenhos",
}
PASTAS_DO_EDIFICIO = ("pilares", "fundacoes", "contencoes")      # o resto é pasta do pavimento
SEM_PAVIMENTO = "edificio"                                         # a seção Desenhos do edifício


@dataclass(frozen=True)
class Detalhe:
    documento_id: str
    nome: str
    descricao: str          # tipo e escala, «Armadura de fundação • 1:50»
    pavimento: str          # nome do pavimento ("" no edifício)
    em_folha: bool          # já tem vista em alguma folha
    verificacao: str = "Gerada"     # P.7j: o estado do ciclo de verificação do documento
    desatualizado: bool = False     # P.15a: editado ou verificado que o cálculo refeito daria diferente


def pasta_do_documento(doc, pavimentos_ids=()) -> tuple[str, str]:
    """(pasta, pavimento_id): onde o documento aparece. Pasta do edifício: pavimento_id vazio."""
    pasta = PASTA_DO_TIPO.get(doc.tipo, "desenhos")
    if pasta in PASTAS_DO_EDIFICIO:
        return pasta, ""
    if doc.pavimento_id and doc.pavimento_id in pavimentos_ids:
        return pasta, doc.pavimento_id
    return SEM_PAVIMENTO, ""


def detalhes_da_pasta(edificio, pasta: str, pavimento_id: str = "") -> list[Detalhe]:
    """Os detalhes da pasta (`pasta` do navegador; `SEM_PAVIMENTO` para a seção Desenhos do edifício)."""
    from estructo.desenho.documento import TIPOS_DOCUMENTO
    ids = {p.id for p in edificio.pavimentos}
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    com_vista = {v.documento_id for v in edificio.vistas_folha}
    saida = []
    for d in edificio.documentos:
        onde, pav = pasta_do_documento(d, ids)
        if onde != pasta or (pasta not in PASTAS_DO_EDIFICIO and pasta != SEM_PAVIMENTO and pav != pavimento_id):
            continue
        tipo = TIPOS_DOCUMENTO.get(d.tipo, ("", d.tipo))[1]
        saida.append(Detalhe(d.id, d.nome or "(sem nome)", f"{tipo} • 1:{d.escala}", nomes.get(d.pavimento_id, ""),
                             d.id in com_vista, d.verificacao, d.desatualizado))
    return sorted(saida, key=lambda x: (chave_natural(x.nome), x.documento_id))


# --- P.7k (DOC-18): puxar os detalhes para a folha, separados por pavimento -----------------------------------------
TODOS = None                       # filtro «todos» (pavimento ou pasta)


def detalhes_para_puxar(edificio, pavimento_id=TODOS, pasta=TODOS, so_livres: bool = True) -> list[Detalhe]:
    """Os detalhes que a folha pode puxar: do pavimento dado (`""` = sem pavimento; `TODOS` = qualquer) e da
    categoria dada (pasta da árvore, `TODOS` = qualquer), sem os que já estão em alguma folha (`so_livres`). Ordem:
    pavimentos de cima para baixo, os sem pavimento no fim; dentro do pavimento, categoria e nome em ordem natural."""
    from estructo.desenho.documento import TIPOS_DOCUMENTO
    ordem_pav = {p.id: k for k, p in enumerate(sorted(edificio.pavimentos, key=lambda p: -p.cota))}
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    com_vista = {v.documento_id for v in edificio.vistas_folha}
    saida = []
    for d in edificio.documentos:
        pav = d.pavimento_id if d.pavimento_id in nomes else ""
        categoria = PASTA_DO_TIPO.get(d.tipo, "desenhos")
        if (pavimento_id is not TODOS and pav != pavimento_id) or (pasta is not TODOS and categoria != pasta):
            continue
        if so_livres and d.id in com_vista:
            continue
        tipo = TIPOS_DOCUMENTO.get(d.tipo, ("", d.tipo))[1]
        saida.append((ordem_pav.get(pav, len(ordem_pav)), categoria, chave_natural(d.nome), d.id,
                      Detalhe(d.id, d.nome or "(sem nome)", f"{tipo} • 1:{d.escala}", nomes.get(pav, ""),
                              d.id in com_vista, d.verificacao, d.desatualizado)))
    saida.sort(key=lambda x: x[:4])
    return [x[-1] for x in saida]


def puxar(edificio, folha_id: str, documento_ids, criterios=None):
    """Os detalhes escolhidos entram na folha, na ordem de `detalhes_para_puxar` (separados por pavimento): uma
    diferença só (`montagem.montar`). O que não couber volta em `nao_couberam`."""
    from estructo.desenho import montagem as mt
    escolhidos = set(documento_ids)
    ordem = [d.documento_id for d in detalhes_para_puxar(edificio, so_livres=False) if d.documento_id in escolhidos]
    return mt.montar(edificio, [folha_id], ordem, criterios, ordem=ordem)
