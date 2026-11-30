"""Hachuras predefinidas do usuário (pedido do Eng. Rodrigo, 22/11/2026 21h05 Cuiabá): «permita criar uma lista
personalizada com hachuras pré-definidas pelo usuário, com padrões, escala, cores salvos». Sem Qt.

Cada predefinida guarda tudo o que a hachura tem de aparência (padrão do CAD, escala, ângulo, cor e transparência das
linhas, fundo sólido e a transparência dele, borda); os vértices ficam no desenho. Os padrões do CAD são as hachuras
originais; as predefinidas são as do usuário, por cima delas (esclarecimento de 21h07).

Onde ficam (como os estilos de anotação): no edifício (`Edificio.hachuras`, que vai junto no template de edifício); o
usuário pode gravar a lista como o padrão dele (no programa, `estructo_ui.preferencias`), que vale para o edifício que
ainda não tem lista; sem nenhuma, as de fábrica (`FABRICA`). Troca entre computadores por um JSON .HACHURAS.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path

from estructo.modelo import elementos as el

FORMATO = "estructo-hachuras"
VERSAO = 1
EXTENSAO = ".HACHURAS"
_COR = re.compile(r"#[0-9A-Fa-f]{6}")


class BibliotecaInvalida(ValueError):
    pass


@dataclass(frozen=True)
class Predefinida:
    nome: str
    padrao_hachura: str = "Diagonal"
    escala_hachura: float = 1.0
    angulo_hachura: float = 0.0           # graus
    cor: str = ""                         # "" = a da layer
    opacidade: float = 1.0
    fundo_hachura: str = ""               # "" = sem fundo
    opacidade_fundo: float = 1.0
    borda_hachura: str = "Contínua"
    espessura_borda_hachura: float = 0.0  # mm de papel; 0 = linha fina
    cor_borda: str = ""                   # "" = a das linhas


CAMPOS = tuple(f.name for f in fields(Predefinida) if f.name != "nome")

# de fábrica: o exemplo do pedido de 21h03 (concreto preto com fundo cinza-claro a 50 %) e os materiais usuais
FABRICA = (
    Predefinida("Concreto em corte", "Concreto", cor="#000000", fundo_hachura="#D9D9D9", opacidade_fundo=0.5),
    Predefinida("Linhas inclinadas", "Diagonal"),
    Predefinida("Areia", "Areia", cor="#000000"),
    Predefinida("Terra", "Terra", cor="#000000", borda_hachura="Sem borda"),
    Predefinida("Madeira", "Madeira", cor="#8B5A2B"),
    Predefinida("Brita", "Brita", cor="#000000"),
    Predefinida("Preenchimento cinza", "Sólida", cor="#BFBFBF", borda_hachura="Sem borda"),
)


def problemas(p: Predefinida) -> list[str]:
    erros = []
    if not str(p.nome).strip():
        erros.append("predefinida sem nome")
    if p.padrao_hachura not in el.PADROES_HACHURA:
        erros.append(f"{p.nome}: padrão desconhecido {p.padrao_hachura!r}")
    if not p.escala_hachura > 0:
        erros.append(f"{p.nome}: escala precisa ser positiva")
    for campo in ("cor", "fundo_hachura", "cor_borda"):
        valor = getattr(p, campo)
        if valor and not _COR.fullmatch(valor):
            erros.append(f"{p.nome}: {campo} precisa ser #RRGGBB")
    for campo in ("opacidade", "opacidade_fundo"):
        if not 0.0 <= getattr(p, campo) <= 1.0:
            erros.append(f"{p.nome}: {campo} de 0 a 1")
    if p.borda_hachura not in el.ESTILOS_BORDA:
        erros.append(f"{p.nome}: borda desconhecida {p.borda_hachura!r}")
    if p.espessura_borda_hachura < 0:
        erros.append(f"{p.nome}: espessura negativa")
    return erros


def da_hachura(nome: str, desenho) -> Predefinida:
    """A predefinida com a aparência de uma hachura desenhada."""
    return Predefinida(nome.strip(), **{c: getattr(desenho, c, getattr(Predefinida, c)) for c in CAMPOS})


def aplicar(desenho, p: Predefinida) -> None:
    """Copia a aparência da predefinida para a hachura (os vértices ficam)."""
    for c in CAMPOS:
        setattr(desenho, c, getattr(p, c))


def campos(p: Predefinida) -> dict:
    return {c: getattr(p, c) for c in CAMPOS}


def gravar(lista, nome: str, nova: Predefinida) -> tuple[Predefinida, ...]:
    """A lista com `nova` no lugar da de mesmo nome (ou no fim)."""
    nova = replace(nova, nome=nome.strip())
    erros = problemas(nova)
    if erros:
        raise BibliotecaInvalida("; ".join(erros))
    saida = [p for p in lista if p.nome != nova.nome]
    k = next((i for i, p in enumerate(lista) if p.nome == nova.nome), len(saida))
    saida.insert(k, nova)
    return tuple(saida)


def apagar(lista, nome: str) -> tuple[Predefinida, ...]:
    return tuple(p for p in lista if p.nome != nome)


def para_texto(lista) -> str:
    return json.dumps({"formato": FORMATO, "versao": VERSAO, "hachuras": [asdict(p) for p in lista]},
                      ensure_ascii=False, indent=1)


def ler_texto(texto: str) -> tuple[Predefinida, ...]:
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError as erro:
        raise BibliotecaInvalida(f"arquivo de hachuras ilegível: {erro}") from None
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO:
        raise BibliotecaInvalida("não é um arquivo de hachuras do Estructo")
    conhecidos = {f.name for f in fields(Predefinida)}
    lista = []
    for item in dados.get("hachuras", []):
        if not isinstance(item, dict):
            raise BibliotecaInvalida("hachura inválida no arquivo")
        try:
            p = Predefinida(**{k: v for k, v in item.items() if k in conhecidos})
        except TypeError as erro:
            raise BibliotecaInvalida(f"hachura inválida: {erro}") from None
        erros = problemas(p)
        if erros:
            raise BibliotecaInvalida("; ".join(erros))
        lista.append(p)
    return tuple(lista)


def exportar(lista, caminho) -> None:
    Path(caminho).write_text(para_texto(lista), encoding="utf-8")


def importar(caminho) -> tuple[Predefinida, ...]:
    return ler_texto(Path(caminho).read_text(encoding="utf-8"))


def do_edificio(edificio) -> tuple[Predefinida, ...] | None:
    """A lista gravada no edifício (None = o edifício ainda não tem lista própria)."""
    dados = getattr(edificio, "hachuras", None)
    if not dados:
        return None
    try:
        return ler_texto(json.dumps({"formato": FORMATO, "hachuras": list(dados)}))
    except BibliotecaInvalida:
        return None


def para_edificio(lista) -> list[dict]:
    return [asdict(p) for p in lista]
