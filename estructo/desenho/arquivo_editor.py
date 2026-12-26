"""Menu Arquivo do editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026). Sem Qt.

Novo: um desenho limpo, em rascunho (fora do projeto até salvar), com o formato escolhido (viga, pilar, laje, contenção
ou fundação): o formato é o tipo do documento e define o conjunto de ferramentas do editor (o grupo do elemento no
ribbon) e os níveis de partida, os mesmos do detalhe gerado pelo cálculo. Salvar o rascunho pede o pavimento e a pasta
da árvore; Salvar como grava uma cópia com outro nome, pavimento e pasta. Os comandos de domínio (`criar`, com
desfazer) ficam com a janela principal.
"""
from __future__ import annotations

import copy

from estructo.desenho import documento as dd
from estructo.desenho.arvore_detalhes import PASTA_DO_TIPO, PASTAS_DO_EDIFICIO, e_contencao, pasta_efetiva

# formato do desenho → tipo do documento (o conjunto de ferramentas do editor vem do tipo)
FORMATOS: dict[str, str] = {
    "Viga": "armadura_viga",
    "Pilar": "armadura_pilar",
    "Laje": "armadura_laje",
    "Contenção": "armadura_muro",
    "Fundação": "armadura_fundacao",
}
ESCALA_DO_FORMATO = {"Viga": 50, "Pilar": 25, "Laje": 50, "Contenção": 50, "Fundação": 50}

# pastas da árvore do edifício (chave do navegador → rótulo)
PASTAS: dict[str, str] = {
    "vigas": "Vigas", "lajes": "Lajes", "pilares": "Pilares", "fundacoes": "Fundações",
    "contencoes": "Contenções", "escadas": "Escadas", "desenhos": "Desenhos",
    "pre_moldados": "Pré-moldados", "metalicas": "Estrutura metálica",
}


def formato_do_tipo(tipo: str) -> str | None:
    return next((f for f, t in FORMATOS.items() if t == tipo), None)


def niveis_do_formato(formato: str) -> list[dd.NivelDesenho]:
    """Os níveis do detalhe gerado pelo cálculo para o formato (os mesmos números e nomes)."""
    from estructo.aplicacoes import bloco_desenho, laje_desenho, muro_desenho, pilar_detalhe, viga_desenho
    tabela = {"Viga": viga_desenho.NIVEIS, "Pilar": pilar_detalhe.NIVEIS, "Laje": laje_desenho.NIVEIS,
              "Contenção": muro_desenho.NIVEIS, "Fundação": bloco_desenho.NIVEIS}[formato]
    vistos, niveis = set(), []
    for n, nome in tabela:
        if n not in vistos:
            vistos.add(n)
            niveis.append(dd.NivelDesenho(int(n), str(nome)))
    return niveis


def novo_documento(formato: str, nome: str = "", escala: int | None = None) -> dd.DocumentoDesenho:
    """O desenho limpo do formato, em rascunho."""
    if formato not in FORMATOS:
        raise ValueError(f"formato desconhecido: {formato} (use {', '.join(FORMATOS)})")
    doc = dd.DocumentoDesenho(tipo=FORMATOS[formato], nome=nome.strip() or f"Novo desenho de {formato.lower()}",
                              escala=int(escala or ESCALA_DO_FORMATO[formato]), niveis=niveis_do_formato(formato),
                              aplicacao={})
    erros = dd.validar(doc)
    if erros:
        raise dd.DocumentoInvalido("; ".join(erros))
    return doc


def pasta_padrao(tipo: str) -> str:
    return PASTA_DO_TIPO.get(tipo, "desenhos")


def pasta_fixa(doc) -> str | None:
    """Arrimos e contenções vão sempre para Contenções (Eng. Rodrigo, 23/11/2026): a pasta não se escolhe."""
    return "contencoes" if e_contencao(doc) else None


def pasta_do_edificio(pasta: str) -> bool:
    """Pilares, fundações e contenções ficam nas pastas do edifício (sem pavimento), como na árvore."""
    return pasta in PASTAS_DO_EDIFICIO


def para_salvar(doc: dd.DocumentoDesenho, nome: str, pavimento_id: str, pasta: str,
                copia: bool = False) -> dd.DocumentoDesenho:
    """O documento pronto para entrar no projeto: nome, pavimento e pasta escolhidos (pasta do edifício: sem
    pavimento). `copia` (Salvar como): outro id e o ciclo de verificação recomeça."""
    pasta = pasta_fixa(doc) or pasta
    if pasta not in PASTAS:
        raise ValueError(f"pasta desconhecida: {pasta}")
    if not nome.strip():
        raise ValueError("o desenho precisa de um nome")
    novo = copy.deepcopy(doc)
    if copia:
        novo.id = dd.DocumentoDesenho().id
        novo.verificacao = "Gerada"
        novo.revisao = 0
    novo.nome = nome.strip()
    novo.pavimento_id = "" if pasta_do_edificio(pasta) else pavimento_id
    novo.pasta = "" if pasta == pasta_padrao(novo.tipo) else pasta
    erros = dd.validar(novo)
    if erros:
        raise dd.DocumentoInvalido("; ".join(erros))
    return novo


def documentos_para_abrir(edificio) -> list[tuple[str, str, str, str]]:
    """[(id, nome, pavimento, pasta)] dos documentos do edifício, por pavimento, pasta e nome."""
    from estructo.desenho.montagem import chave_natural
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    saida = []
    for d in edificio.documentos:
        pasta = pasta_efetiva(d)
        saida.append((d.id, d.nome or "(sem nome)", nomes.get(d.pavimento_id, "Edifício"), PASTAS.get(pasta, pasta)))
    return sorted(saida, key=lambda x: (x[2], x[3], chave_natural(x[1])))
