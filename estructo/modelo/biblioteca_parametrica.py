"""Biblioteca de objetos paramétricos de volumetria (N.4b, PLANEJAMENTO 15.4). Sem Qt.

Um arquivo JSON (`*.estructo-parametricos.json`) com categorias e definições (`DefinicaoParametrica`), no mesmo molde da
biblioteca de detalhes típicos (J.20): fica na pasta de bibliotecas do escritório (Preferências) ou onde o usuário
quiser. O projeto não depende da biblioteca para abrir: inserir um objeto cria sólidos comuns (N.4a). O projeto também
guarda os seus objetos (`Projeto.objetos_parametricos`, N.4e), que vão junto com o arquivo dele. Hipóteses em D-105.
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from estructo.modelo import parametricos as pm

FORMATO = "estructo-parametricos"
VERSAO_FORMATO = 1
EXTENSAO = ".estructo-parametricos.json"
CATEGORIAS_PADRAO = ("Mobiliário", "Reservatórios", "Perfis metálicos", "Equipamentos", "Gerais")
CATEGORIA_TRELICAS = "Treliças de cobertura"          # N.7


class ArquivoInvalido(ValueError):
    pass


@dataclass
class ItemBiblioteca:
    categoria: str
    definicao: pm.DefinicaoParametrica


@dataclass
class BibliotecaParametrica:
    categorias: list[str] = field(default_factory=lambda: list(CATEGORIAS_PADRAO))
    itens: list[ItemBiblioteca] = field(default_factory=list)


def problemas_definicao(definicao: pm.DefinicaoParametrica) -> list[str]:
    """Vazio = a definição monta os sólidos com os valores padrão (a mesma conta da inserção)."""
    if not isinstance(definicao.nome, str) or not definicao.nome.strip():
        return ["o objeto precisa de nome"]
    try:
        pm.instanciar(definicao)
    except (ValueError, TypeError, AttributeError) as erro:
        return [f"{definicao.nome}: {erro}"]
    return []


def dados_dos_itens(biblioteca: BibliotecaParametrica) -> list[dict]:
    return [{"categoria": i.categoria, "definicao": pm.para_json(i.definicao)} for i in biblioteca.itens]


def para_dados(biblioteca: BibliotecaParametrica) -> dict:
    return {"formato": FORMATO, "versao_formato": VERSAO_FORMATO, "categorias": list(biblioteca.categorias),
            "itens": dados_dos_itens(biblioteca)}


def copia(biblioteca: BibliotecaParametrica) -> BibliotecaParametrica:
    return de_dados(json.loads(json.dumps(para_dados(biblioteca))))


# --- projeto (N.4e) -------------------------------------------------------------------------------------------------
def do_projeto(projeto) -> BibliotecaParametrica:
    """Os objetos guardados no projeto. `ArquivoInvalido` se um deles não lê (o projeto abre assim mesmo)."""
    return de_dados(json.loads(json.dumps({"formato": FORMATO, "versao_formato": VERSAO_FORMATO,
                                           "categorias": list(CATEGORIAS_PADRAO),
                                           "itens": projeto.objetos_parametricos})), "objetos do projeto")


# --- arquivo ------------------------------------------------------------------------------------------------------
def gravar(biblioteca: BibliotecaParametrica, caminho: str | Path) -> None:
    """Grava de forma atômica (arquivo temporário e troca). Definição que não monta é recusada (ValueError)."""
    erros = [m for item in biblioteca.itens for m in problemas_definicao(item.definicao)]
    if erros:
        raise ValueError("; ".join(erros))
    caminho = Path(caminho)
    conteudo = para_dados(biblioteca)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=caminho.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(conteudo, f, ensure_ascii=False, indent=1)
        os.replace(tmp, caminho)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def abrir(caminho: str | Path) -> BibliotecaParametrica:
    """A biblioteca do arquivo; arquivo que ainda não existe é a biblioteca vazia com as categorias padrão."""
    caminho = Path(caminho)
    if not caminho.exists():
        return BibliotecaParametrica()
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as erro:
        raise ArquivoInvalido(f"{caminho.name}: {erro}") from erro
    return de_dados(dados, caminho.name)


def de_dados(dados, nome: str = "biblioteca") -> BibliotecaParametrica:
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        raise ArquivoInvalido(f"{nome}: não é uma biblioteca de objetos paramétricos do Estructo")
    versao = dados.get("versao_formato")
    if not (isinstance(versao, int) and not isinstance(versao, bool) and versao == VERSAO_FORMATO):
        raise ArquivoInvalido(f"{nome}: versão {dados.get('versao_formato')} não suportada")
    desconhecidos = set(dados) - {"formato", "versao_formato", "categorias", "itens"}
    if desconhecidos:
        raise ArquivoInvalido(f"{nome}: campos desconhecidos {sorted(desconhecidos)}")
    categorias = dados.get("categorias", [])
    if not isinstance(categorias, list) or not all(isinstance(c, str) and c.strip() for c in categorias):
        raise ArquivoInvalido(f"{nome}: categorias inválidas")
    itens_brutos = dados.get("itens", [])
    if not isinstance(itens_brutos, list):
        raise ArquivoInvalido(f"{nome}: itens inválidos")
    itens = []
    for k, bruto in enumerate(itens_brutos):
        if not (isinstance(bruto, dict) and set(bruto) == {"categoria", "definicao"}
                and isinstance(bruto["categoria"], str) and bruto["categoria"].strip()
                and isinstance(bruto["definicao"], dict)):
            raise ArquivoInvalido(f"{nome}: itens[{k}] mal formado")
        try:
            definicao = pm.de_json(bruto["definicao"])
        except ValueError as erro:
            raise ArquivoInvalido(f"{nome}: itens[{k}]: {erro}") from erro
        problemas = problemas_definicao(definicao)          # o que abre também grava e insere
        if problemas:
            raise ArquivoInvalido(f"{nome}: itens[{k}]: {'; '.join(problemas)}")
        if any(i.definicao.nome == definicao.nome for i in itens):
            raise ArquivoInvalido(f"{nome}: itens[{k}]: nome repetido ({definicao.nome})")
        itens.append(ItemBiblioteca(bruto["categoria"], definicao))
        if bruto["categoria"] not in categorias:                 # categoria usada e não listada entra na lista
            categorias.append(bruto["categoria"])
    return BibliotecaParametrica(list(categorias), itens)


# --- edição (pura: a tela grava depois) ----------------------------------------------------------------------------
def nome_livre(biblioteca: BibliotecaParametrica, nome: str) -> str:
    """O nome, ou "nome (2)", "nome (3)"… se já existe (nomes únicos na biblioteca)."""
    usados = {i.definicao.nome for i in biblioteca.itens}
    if nome not in usados:
        return nome
    k = 2
    while f"{nome} ({k})" in usados:
        k += 1
    return f"{nome} ({k})"


def adicionar(biblioteca: BibliotecaParametrica, definicao: pm.DefinicaoParametrica,
              categoria: str = "Gerais") -> ItemBiblioteca:
    """Põe a definição na categoria (criada se não existe), com nome único. ValueError se a definição não monta."""
    erros = problemas_definicao(definicao)
    if erros:
        raise ValueError("; ".join(erros))
    if not isinstance(categoria, str) or not categoria.strip():
        raise ValueError("categoria vazia")
    copia = pm.de_json(pm.para_json(definicao))
    copia.nome = nome_livre(biblioteca, copia.nome)
    if categoria not in biblioteca.categorias:
        biblioteca.categorias.append(categoria)
    item = ItemBiblioteca(categoria, copia)
    biblioteca.itens.append(item)
    return item


def remover(biblioteca: BibliotecaParametrica, nome: str) -> None:
    antes = len(biblioteca.itens)
    biblioteca.itens = [i for i in biblioteca.itens if i.definicao.nome != nome]
    if len(biblioteca.itens) == antes:
        raise ValueError(f"{nome} não está na biblioteca")


def procurar(biblioteca: BibliotecaParametrica, nome: str) -> pm.DefinicaoParametrica | None:
    return next((i.definicao for i in biblioteca.itens if i.definicao.nome == nome), None)


def da_categoria(biblioteca: BibliotecaParametrica, categoria: str) -> list[pm.DefinicaoParametrica]:
    return [i.definicao for i in biblioteca.itens if i.categoria == categoria]


def importar(destino: BibliotecaParametrica, origem: BibliotecaParametrica) -> list[str]:
    """Junta os itens de outra biblioteca (nome repetido ganha sufixo). Devolve os nomes como ficaram."""
    return [adicionar(destino, i.definicao, i.categoria).definicao.nome for i in origem.itens]


# --- exemplos de fábrica -------------------------------------------------------------------------------------------
def exemplos() -> BibliotecaParametrica:
    """Quatro objetos de exemplo (volumes conferidos à mão em tests/test_biblioteca_parametrica.py), a viga e o pilar dos
    perfis de catálogo (N.8) e as treliças de cobertura (N.7)."""
    P, Parte, D = pm.Parametro, pm.ParteParametrica, pm.DefinicaoParametrica
    mesa = D("Mesa", descricao="Tampo e quatro pernas", parametros=[
        P("L", 1.2, 0.3, 4.0, "comprimento"), P("B", 0.8, 0.3, 2.0, "largura"), P("H", 0.75, 0.4, 1.2, "altura"),
        P("e", 0.04, 0.01, 0.1, "espessura do tampo"), P("p", 0.05, 0.02, 0.2, "lado da perna")], partes=[
        Parte("Tampo", "Caixa", dimensoes={"largura": "L", "profundidade": "B", "altura": "e"},
              posicao=("0", "0", "H - e"), material="Madeira"),
        Parte("Perna", "Caixa", dimensoes={"largura": "p", "profundidade": "p", "altura": "H - e"},
              posicao=("-(L - p)/2", "-(B - p)/2", "0"), replicar=("2", "L - p", "0", "0"),
              replicar2=("2", "0", "B - p", "0"), material="Metal")])
    reservatorio = D("Reservatório cilíndrico", descricao="Corpo cilíndrico e tampa cônica", parametros=[
        P("D", 2.0, 0.5, 10.0, "diâmetro"), P("H", 2.5, 0.5, 10.0, "altura do corpo"),
        P("ht", 0.5, 0.0, 3.0, "altura da tampa")], partes=[
        Parte("Corpo", "Cilindro", dimensoes={"raio": "D/2", "altura": "H"}, material="Concreto"),
        Parte("Tampa", "Cone", dimensoes={"raio": "D/2", "raio_topo": "0", "altura": "ht"}, posicao=("0", "0", "H"),
              material="Concreto")])
    pilar_i = D("Pilar metálico I", descricao="Perfil I com placa de base", parametros=[
        P("comp", 3.0, 0.5, 20.0, "comprimento"), P("b", 0.2, 0.05, 1.0, "largura da mesa"),
        P("h", 0.3, 0.05, 1.5, "altura do perfil"), P("tf", 0.012, 0.003, 0.1, "espessura da mesa"),
        P("tw", 0.008, 0.003, 0.1, "espessura da alma"), P("ep", 0.025, 0.005, 0.1, "espessura da placa")], partes=[
        Parte("Placa", "Caixa", dimensoes={"largura": "b + 0.1", "profundidade": "h + 0.1", "altura": "ep"},
              material="Metal"),
        Parte("Perfil", "Seção", secao="I", dimensoes={"b": "b", "h": "h", "tf": "tf", "tw": "tw",
                                                        "altura": "comp - ep"},
              posicao=("0", "0", "ep"), angulo_graus="90", material="Metal")])
    guarda_corpo = D("Guarda-corpo", descricao="Corrimão sobre montantes", parametros=[
        P("n", 5, 2, 50, "montantes"), P("s", 1.0, 0.3, 3.0, "espaçamento"), P("H", 1.1, 0.9, 1.5, "altura"),
        P("d", 0.04, 0.02, 0.1, "diâmetro do montante")], partes=[
        Parte("Montante", "Cilindro", dimensoes={"raio": "d/2", "altura": "H - d"}, replicar=("n", "s", "0", "0"),
              material="Metal"),
        Parte("Corrimão", "Caixa", dimensoes={"largura": "(n - 1)*s + d", "profundidade": "d", "altura": "d"},
              posicao=("(n - 1)*s/2", "0", "H - d"), material="Metal")])
    perfil = P("perfil", "W 200 × 15,0", descricao="perfil do catálogo", lista="perfis")          # N.8
    viga = D("Viga de perfil do catálogo", descricao="U, Ue, W, HP ou cantoneira, com a alma em pé. O ponto de inserção é o "
             "começo da viga, embaixo", parametros=[perfil, P("comprimento", 5.0, 0.1, 100.0, "comprimento (m)")], partes=[
        Parte("Viga", "Varredura", secao=pm.CATALOGO, dimensoes={"perfil": "perfil"},
              caminho=[("0", "0"), ("comprimento", "0")], material="Metal")])
    pilar = D("Pilar de perfil do catálogo", descricao="U, Ue, W, HP ou cantoneira. O ponto de inserção é o centro da "
              "seção, embaixo", parametros=[perfil, P("altura", 3.0, 0.1, 100.0, "altura (m)")], partes=[
        Parte("Pilar", "Seção", secao=pm.CATALOGO, dimensoes={"perfil": "perfil", "altura": "altura"}, material="Metal")])
    bib = BibliotecaParametrica()
    for definicao, categoria in ((mesa, "Mobiliário"), (reservatorio, "Reservatórios"),
                                 (pilar_i, "Perfis metálicos"), (guarda_corpo, "Gerais"),
                                 (viga, "Perfis metálicos"), (pilar, "Perfis metálicos")):
        adicionar(bib, definicao, categoria)
    from estructo.modelo.trelicas_cobertura import definicoes
    for definicao in definicoes():
        adicionar(bib, definicao, CATEGORIA_TRELICAS)
    return bib
