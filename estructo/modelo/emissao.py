"""Folhas e lista de emissão (D.2O.2, pedidos DOC-02 e DOC-13 de 07/11/2026). Sem Qt e sem desenho.

Uma folha pertence a um pavimento do edifício (ou ao edifício todo, pavimento vazio) e entra na lista de
emissão com um status: em edição, aguardando emissão, emitida ou atualizar (emitida e depois alterada).
Emitir uma folha sobe a revisão: a primeira emissão é a revisão 0, como no carimbo usual (R00, R01…).
O conteúdo da folha (vistas, detalhes, selo) e a marcação automática de "Atualizar" quando o modelo muda
vêm no G11A.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.modelo.elementos import _novo_id

FORMATOS_FOLHA = ("A0", "A1", "A2", "A3", "A4")
EM_EDICAO, AGUARDANDO, EMITIDA, ATUALIZAR = "Em edição", "Aguardando emissão", "Emitida", "Atualizar"
STATUS_EMISSAO = (EM_EDICAO, AGUARDANDO, EMITIDA, ATUALIZAR)
# Conteúdo da folha, só para nomear e ordenar até o G11A (padrão de nomenclatura do escritório no G11A)
CONTEUDOS_FOLHA = ("Formas", "Locação", "Cargas", "Armação de pilares", "Armação de vigas", "Armação de lajes",
                   "Armação de fundações", "Escadas e reservatórios", "Detalhes", "Outro")


@dataclass
class Folha:
    titulo: str = ""
    conteudo: str = CONTEUDOS_FOLHA[0]
    formato: str = "A1"
    pavimento_id: str = ""         # vazio = folha do edifício (cortes, 3D, detalhes gerais)
    status: str = EM_EDICAO
    revisao: int = -1              # -1 = nunca emitida; a primeira emissão é a revisão 0
    data_emissao: str = ""         # dd/mm/aaaa da última emissão
    id: str = field(default_factory=_novo_id)

    @property
    def rotulo_revisao(self) -> str:
        return "—" if self.revisao < 0 else f"R{self.revisao:02d}"


@dataclass
class VistaFolha:
    """P.7a (D-262): uma vista na folha, viva: aponta para um documento de desenho do edifício (`Edificio.documentos`)
    e diz em que escala e onde do papel ele aparece. O ponto `origem` do documento (m) cai em `posicao` (mm de papel,
    a partir do canto inferior esquerdo da folha); `recorte` (xmin, ymin, xmax, ymax em m do documento) limita o que
    aparece, vazio = o documento todo. Editar o documento muda a folha sem refazer a vista."""
    folha_id: str = ""
    documento_id: str = ""
    escala: int = 50                       # 1:N
    posicao: tuple[float, float] = (0.0, 0.0)     # mm de papel
    origem: tuple[float, float] = (0.0, 0.0)      # m, no documento
    recorte: tuple = ()                    # () ou (xmin, ymin, xmax, ymax) em m do documento
    nome: str = ""
    id: str = field(default_factory=_novo_id)
    revisao: int = 0                       # contagem do histórico (H.4), não a revisão da emissão


ESCALA_MINIMA, ESCALA_MAXIMA = 1, 10000


def validar_vista(v: VistaFolha) -> list[str]:
    nome = v.nome or "Vista"
    erros = []
    if not isinstance(v.escala, int) or isinstance(v.escala, bool) or not ESCALA_MINIMA <= v.escala <= ESCALA_MAXIMA:
        erros.append(f"{nome}: escala 1:{v.escala} fora de 1:{ESCALA_MINIMA} a 1:{ESCALA_MAXIMA}.")
    for campo in ("posicao", "origem"):
        par = getattr(v, campo)
        if not (isinstance(par, (tuple, list)) and len(par) == 2
                and all(isinstance(c, (int, float)) and not isinstance(c, bool) and c == c and abs(c) < 1e9
                        for c in par)):
            erros.append(f"{nome}: {campo} deve ser um par de números.")
    r = v.recorte
    if r and not (isinstance(r, (tuple, list)) and len(r) == 4 and all(isinstance(c, (int, float)) for c in r)
                  and r[0] < r[2] and r[1] < r[3]):
        erros.append(f"{nome}: recorte deve ser (xmin, ymin, xmax, ymax) com o mínimo menor que o máximo.")
    return erros


def validar_folha(f: Folha) -> list[str]:
    textos = ("titulo", "conteudo", "formato", "pavimento_id", "status", "data_emissao")
    errados = [c for c in textos if not isinstance(getattr(f, c), str)]
    if errados:
        return [f"Folha com campos que deveriam ser texto: {', '.join(errados)}."]
    erros = []
    nome = f.titulo or "Folha"
    if not f.titulo.strip():
        erros.append("Folha sem título.")
    for campo, lista in (("conteudo", CONTEUDOS_FOLHA), ("formato", FORMATOS_FOLHA), ("status", STATUS_EMISSAO)):
        if getattr(f, campo) not in lista:
            erros.append(f"{nome}: {campo} desconhecido ({getattr(f, campo)}).")
    if not isinstance(f.revisao, int) or isinstance(f.revisao, bool) or f.revisao < -1:
        erros.append(f"{nome}: revisão deve ser inteiro ≥ 0 (ou −1 se nunca emitida).")
    elif f.status in (EMITIDA, ATUALIZAR) and f.revisao < 0:
        erros.append(f"{nome}: status {f.status} sem nenhuma emissão registrada.")
    return erros


def emitir(f: Folha, data: str) -> None:
    """Registra a emissão: revisão seguinte (R00 na primeira), data e status Emitida."""
    f.revisao += 1
    f.data_emissao = data
    f.status = EMITIDA


def marcar_alterada(f: Folha) -> None:
    """Folha emitida que mudou depois passa a "Atualizar"; as outras ficam como estão (G11A chama sozinho)."""
    if f.status == EMITIDA:
        f.status = ATUALIZAR


def contagem_por_status(folhas: list[Folha]) -> dict[str, int]:
    return {s: sum(f.status == s for f in folhas) for s in STATUS_EMISSAO}


def da_planta(folhas: list[Folha], pavimento_id: str) -> list[Folha]:
    return [f for f in folhas if f.pavimento_id == pavimento_id]


def titulo_sugerido(conteudo: str, nome_planta: str, folhas: list[Folha]) -> str:
    """"Formas — Tipo", e com número quando já existe ("Formas — Tipo (2)")."""
    base = f"{conteudo} — {nome_planta}" if nome_planta else conteudo
    titulos = {f.titulo for f in folhas}
    if base not in titulos:
        return base
    n = 2
    while f"{base} ({n})" in titulos:
        n += 1
    return f"{base} ({n})"
