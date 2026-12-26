"""Organizador da vista 3D (G.2, 28/11/2026, painel «Organizador» do Trimble Connect). Sem Qt.

Um grupo junta objetos da estrutura de dois jeitos:
- manual: as chaves escolhidas na vista (elemento ou peça `elem@pav#n`, as mesmas da seleção);
- por regra: tipo (Pilar, Viga, Laje…), pavimento e trecho do nome (P1, V3…), todos ao mesmo tempo (E lógico); regra
  vazia não pega nada, para um grupo novo não pintar o edifício inteiro.
Cada grupo pode ter cor própria, ser escondido e, o manual, ser bloqueado (MET.22g). Fica no edifício (`Edificio.grupos_3d`), fora da assinatura do
processamento (não muda cálculo). Grupo por regra acompanha o modelo: pilar novo no pavimento entra sozinho.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from estructo.modelo.elementos import _novo_id

NOME_BASE = "Grupo"


@dataclass
class GrupoOrganizador:
    nome: str = ""
    chaves: list[str] = field(default_factory=list)          # manual: elemento ou peça
    tipos: list[str] = field(default_factory=list)           # regra: tipos de prisma
    pavimentos: list[str] = field(default_factory=list)      # regra: ids dos pavimentos
    texto: str = ""                                          # regra: trecho do nome do elemento (sem caixa)
    cor: tuple | None = None                                 # (r, g, b) de 0 a 1; None = sem cor própria
    visivel: bool = True
    bloqueado: bool = False                                  # não se escolhe nem se altera
    id: str = field(default_factory=_novo_id)

    @property
    def por_regra(self) -> bool:
        return not self.chaves and bool(self.tipos or self.pavimentos or self.texto.strip())


def membros(grupo: GrupoOrganizador, prismas: Iterable, nomes: dict[str, str] | None = None) -> frozenset[str]:
    """As chaves do grupo. Manual: as guardadas que ainda existem; por regra: as peças que passam no filtro."""
    from estructo.cena3d import elemento_da_chave, peca_de
    prismas = list(prismas)
    if grupo.chaves:
        elementos = {p.elemento_id for p in prismas}
        pecas = {peca_de(p) for p in prismas}
        return frozenset(c for c in grupo.chaves if c in pecas or (c in elementos and elemento_da_chave(c) == c))
    if not grupo.por_regra:
        return frozenset()
    nomes = nomes or {}
    texto = grupo.texto.strip().casefold()
    saida = set()
    for p in prismas:
        if grupo.tipos and p.tipo not in grupo.tipos:
            continue
        if grupo.pavimentos and p.pavimento_id not in grupo.pavimentos:
            continue
        if texto and texto not in (nomes.get(p.elemento_id) or "").casefold():
            continue
        saida.add(peca_de(p))
    return frozenset(saida)


def elementos_do_grupo(edificio, grupo: GrupoOrganizador) -> frozenset[str]:
    """Os ids dos elementos do grupo que ainda existem."""
    from estructo.cena3d import elemento_da_chave
    if grupo.chaves:
        from estructo.modelo.layers_modelo import dos_elementos
        return frozenset({elemento_da_chave(c) for c in grupo.chaves} & dos_elementos(edificio).keys())
    if not grupo.por_regra:
        return frozenset()
    from estructo.bim.dxf_3d import nomes_dos_elementos
    from estructo.perspectiva import prismas_do_edificio
    return frozenset(elemento_da_chave(c) for c in membros(grupo, prismas_do_edificio(edificio), nomes_dos_elementos(edificio)))


def com(grupo: GrupoOrganizador, chaves: Iterable[str]) -> list[str]:
    """As chaves do grupo com mais estas, sem repetir. O elemento inteiro toma o lugar das peças dele."""
    from estructo.cena3d import elemento_da_chave
    novas = set(grupo.chaves) | set(chaves)
    return sorted(c for c in novas if elemento_da_chave(c) == c or elemento_da_chave(c) not in novas)


def sem(grupo: GrupoOrganizador, ids: Iterable[str]) -> list[str]:
    """As chaves do grupo sem estes elementos nem as peças deles."""
    from estructo.cena3d import elemento_da_chave
    ids = set(ids)
    return [c for c in grupo.chaves if c not in ids and elemento_da_chave(c) not in ids]


def cores_dos_grupos(grupos: list[GrupoOrganizador], prismas: Iterable,
                     nomes: dict[str, str] | None = None) -> dict[str, tuple]:
    """Chave → cor dos grupos visíveis com cor; o grupo de baixo na lista vence (como as camadas do Trimble: o último
    aplicado fica por cima)."""
    prismas = list(prismas)
    cores: dict[str, tuple] = {}
    for g in grupos:
        if g.visivel and g.cor is not None:
            for c in membros(g, prismas, nomes):
                cores[c] = tuple(g.cor)
    return cores


def escondidos_dos_grupos(grupos: list[GrupoOrganizador], prismas: Iterable,
                          nomes: dict[str, str] | None = None) -> frozenset[str]:
    """As chaves dos grupos com o olho fechado."""
    prismas = list(prismas)
    saida: set[str] = set()
    for g in grupos:
        if not g.visivel:
            saida |= membros(g, prismas, nomes)
    return frozenset(saida)


def validar_grupo(g: GrupoOrganizador) -> list[str]:
    nome = g.nome.strip() if isinstance(g.nome, str) and g.nome.strip() else "Grupo do organizador"
    erros = []
    if not isinstance(g.nome, str) or not g.nome.strip():
        erros.append("Grupo do organizador sem nome.")
    if not isinstance(g.texto, str) or not isinstance(g.id, str) or not isinstance(g.visivel, bool) or not isinstance(g.bloqueado, bool):
        erros.append(f"{nome}: campos com tipo errado.")
    for campo in ("chaves", "tipos", "pavimentos"):
        valor = getattr(g, campo)
        if not isinstance(valor, list) or not all(isinstance(x, str) for x in valor):
            erros.append(f"{nome}: {campo} deveria ser lista de textos.")
    if g.cor is not None and (len(g.cor) != 3 or not all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in g.cor)):
        erros.append(f"{nome}: cor fora de 0 a 1.")
    return erros


def validar_grupos(grupos: list[GrupoOrganizador]) -> list[str]:
    erros = [e for g in grupos for e in validar_grupo(g)]
    vistos: set[str] = set()
    for g in grupos:
        chave = g.nome.strip().casefold() if isinstance(g.nome, str) else ""
        if chave and chave in vistos:
            erros.append(f"Dois grupos do organizador com o nome {g.nome.strip()}.")
        vistos.add(chave)
    return erros


def construir_grupo(dados: dict, construir) -> GrupoOrganizador:
    """Grupo lido do arquivo (`construir(classe, dados, campo)` acusa campos desconhecidos)."""
    g = construir(GrupoOrganizador, dict(dados), "")
    if isinstance(g.cor, list):
        g.cor = tuple(g.cor)
    return g


def nome_livre(grupos: list[GrupoOrganizador], base: str = NOME_BASE) -> str:
    usados = {g.nome.strip().casefold() for g in grupos}
    n = 1
    while f"{base} {n}".casefold() in usados:
        n += 1
    return f"{base} {n}"
