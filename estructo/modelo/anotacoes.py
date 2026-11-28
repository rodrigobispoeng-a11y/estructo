"""Anotações e compatibilização por edifício (pedidos ANO-01 e ANO-04 de 07/11/2026). Sem Qt e sem cálculo.

Uma anotação é uma pendência de revisão: nasce de uma captura de tela (modelador, vista 3D, detalhamento
de elemento ou prancha; a captura em si entra com as vistas no G02) e guarda categoria, descrição, data,
autor e status. A compatibilização usa a mesma mecânica, separada por disciplina (EST × ARQ, EST × HID…):
uma anotação com disciplina preenchida pertence à compatibilização daquela disciplina.
A auditoria final (ANO-02, PLANEJAMENTO 7.5) e o relatório para outras disciplinas (ANO-03, G11A) vêm depois.

Marcações da vista 3D (thread «Visualizador 3D», pedido do Eng. Rodrigo de 27/11/2026, como as do Trimble Connect):
nuvem de revisão, seta, linha, texto com chamada e desenho livre, desenhadas por cima do modelo. Cada marcação guarda
pontos 3D (m) presos ao modelo, então acompanha a câmera; a anotação guarda a câmera de onde foi feita, para voltar a
ela, e a captura da tela com as marcações.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.modelo.elementos import _novo_id
from estructo.modelo.estado_vista import estado_do_arquivo, validar_estado

CATEGORIAS_ANOTACAO = ("Dúvida", "Correção", "Verificação", "Informação ao cliente", "Outra")
STATUS_ANOTACAO = ("Pendente", "Em análise", "Resolvida", "Cancelada")
STATUS_ABERTOS = ("Pendente", "Em análise")
ORIGENS_ANOTACAO = ("Modelador", "Vista 3D", "Detalhamento de elemento", "Prancha", "Outra")
# Disciplinas da compatibilização (ANO-04): sempre a estrutura contra outra disciplina
# (pedido do Eng. Rodrigo de 27/11/2026: as principais de um projeto são arquitetura, hidráulica, sanitário e elétrica;
# vêm primeiro e aparecem sempre no relatório da tela, mesmo sem anotação; as outras só quando têm anotação)
DISCIPLINAS_PRINCIPAIS = ("EST × ARQ", "EST × HID", "EST × SAN", "EST × ELE")
DISCIPLINAS = (*DISCIPLINAS_PRINCIPAIS, "EST × CLI", "EST × INC", "EST × FUN")
DESCRICAO_DISCIPLINA = {
    "EST × ARQ": "arquitetura", "EST × HID": "hidráulica", "EST × SAN": "sanitário", "EST × ELE": "elétrica",
    "EST × CLI": "climatização", "EST × INC": "prevenção de incêndio", "EST × FUN": "fundações e geotecnia",
}


TIPOS_MARCACAO = ("Nuvem", "Seta", "Linha", "Texto", "Desenho")
# pontos de cada tipo: nuvem = dois cantos opostos do retângulo que ela contorna (na tela); seta e linha = início e fim
# (a seta aponta para o fim); texto = ponto apontado pela chamada e começo do texto; desenho = o traço, 2 ou mais
PONTOS_MARCACAO = {"Nuvem": 2, "Seta": 2, "Linha": 2, "Texto": 2}
COR_MARCACAO = "#EC00B6"          # magenta da medição (pedido de 10/11/2026), o mesmo tom das marcações do Trimble
CAMPOS_CAMERA = ("foco", "posicao", "cima")


@dataclass
class Marcacao:
    tipo: str = TIPOS_MARCACAO[0]
    pontos: list = field(default_factory=list)       # pontos 3D (x, y, z) em m
    texto: str = ""                                  # só no tipo Texto
    cor: str = COR_MARCACAO                          # #RRGGBB
    id: str = field(default_factory=_novo_id)
    resolvido: bool = False                          # texto marcado tratado como comentário resolvido (27/11/2026)


def _cor_valida(cor) -> bool:
    return (isinstance(cor, str) and len(cor) == 7 and cor[0] == "#"
            and all(c in "0123456789abcdefABCDEF" for c in cor[1:]))


def _ponto_valido(p) -> bool:
    return (isinstance(p, (list, tuple)) and len(p) == 3
            and all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in p))


def validar_marcacao(m: Marcacao) -> list[str]:
    if m.tipo not in TIPOS_MARCACAO:
        return [f"Marcação de tipo desconhecido ({m.tipo})."]
    erros = []
    if not isinstance(m.pontos, (list, tuple)) or not all(_ponto_valido(p) for p in m.pontos):
        return [f"Marcação {m.tipo.lower()}: pontos inválidos (cada um com x, y, z em m)."]
    exigidos = PONTOS_MARCACAO.get(m.tipo)
    if exigidos is not None and len(m.pontos) != exigidos:
        erros.append(f"Marcação {m.tipo.lower()}: {len(m.pontos)} pontos, esperados {exigidos}.")
    if exigidos is None and len(m.pontos) < 2:
        erros.append("Marcação desenho: o traço precisa de 2 pontos ou mais.")
    if not isinstance(m.texto, str) or (m.tipo == "Texto" and not m.texto.strip()):
        erros.append("Marcação texto sem texto.")
    if not _cor_valida(m.cor):
        erros.append(f"Marcação {m.tipo.lower()}: cor inválida ({m.cor}); use #RRGGBB.")
    return erros


def validar_camera(camera) -> list[str]:
    """Câmera da anotação (vazia = sem câmera): foco, posição e vertical da tela, mais o campo (perspectiva, graus) ou a
    escala (ortogonal, m) e a projeção."""
    if camera in (None, {}):
        return []
    if not isinstance(camera, dict):
        return ["Câmera da anotação inválida."]
    if any(not _ponto_valido(camera.get(c)) for c in CAMPOS_CAMERA):
        return ["Câmera da anotação sem foco, posição ou vertical."]
    return []


@dataclass
class Comentario:
    """Comentário acrescentado ao item depois de criado (relatório de compatibilização, 27/11/2026)."""
    texto: str = ""
    autor: str = ""
    data: str = ""                 # dd/mm/aaaa
    id: str = field(default_factory=_novo_id)
    resolvido: bool = False


@dataclass
class Anexo:
    """Arquivo anexado ao item (28/11/2026, «Adicionar anexo» do Trimble Connect): uma cópia na pasta dos anexos ao
    lado do projeto, para o projeto levar o arquivo junto. `caminho` absoluto ou relativo à pasta do projeto."""
    nome: str = ""                 # nome original do arquivo (o que o usuário vê)
    caminho: str = ""
    autor: str = ""
    data: str = ""                 # dd/mm/aaaa
    id: str = field(default_factory=_novo_id)


@dataclass
class Anotacao:
    titulo: str = ""
    descricao: str = ""
    categoria: str = CATEGORIAS_ANOTACAO[0]
    status: str = STATUS_ANOTACAO[0]
    autor: str = ""
    data: str = ""                 # dd/mm/aaaa, como no resto do projeto
    origem: str = ORIGENS_ANOTACAO[0]
    disciplina: str = ""           # vazio = anotação interna; uma de DISCIPLINAS = compatibilização
    elemento: str = ""             # título do elemento citado (P1, V12…), opcional
    pavimento_id: str = ""         # planta da anotação, opcional
    captura: str = ""              # caminho da captura de tela (G02)
    id: str = field(default_factory=_novo_id)
    marcacoes: list[Marcacao] = field(default_factory=list)   # marcações da vista 3D (27/11/2026)
    camera: dict = field(default_factory=dict)                # câmera da vista 3D onde foi feita (vazia: sem câmera)
    comentarios: list[Comentario] = field(default_factory=list)   # comentários depois de criada (27/11/2026)
    descricao_resolvida: bool = False          # a descrição, 1º comentário do relatório, marcada como resolvida
    # corte, visibilidade e IFC da vista 3D onde foi feita (28/11/2026, Vistas salvas; vazio: só a câmera)
    estado: dict = field(default_factory=dict)
    anexos: list[Anexo] = field(default_factory=list)          # arquivos ligados ao item (28/11/2026)

    @property
    def aberta(self) -> bool:
        return self.status in STATUS_ABERTOS


def validar_anotacao(a: Anotacao) -> list[str]:
    erros = []
    textos = ("titulo", "descricao", "categoria", "status", "autor", "data", "origem", "disciplina",
              "elemento", "pavimento_id", "captura")
    tipos_errados = [c for c in textos if not isinstance(getattr(a, c), str)]
    if tipos_errados:
        return [f"Anotação com campos que deveriam ser texto: {', '.join(tipos_errados)}."]
    if not a.titulo.strip():
        erros.append("Anotação sem título.")
    for campo, lista in (("categoria", CATEGORIAS_ANOTACAO), ("status", STATUS_ANOTACAO),
                         ("origem", ORIGENS_ANOTACAO)):
        if getattr(a, campo) not in lista:
            erros.append(f"{a.titulo or 'Anotação'}: {campo} desconhecido ({getattr(a, campo)}).")
    if a.disciplina and a.disciplina not in DISCIPLINAS:
        erros.append(f"{a.titulo or 'Anotação'}: disciplina desconhecida ({a.disciplina}).")
    if not isinstance(a.marcacoes, list) or not all(isinstance(m, Marcacao) for m in a.marcacoes):
        erros.append(f"{a.titulo or 'Anotação'}: marcações inválidas.")
    else:
        erros += [f"{a.titulo or 'Anotação'}: {e}" for m in a.marcacoes for e in validar_marcacao(m)]
    erros += [f"{a.titulo or 'Anotação'}: {e}" for e in validar_camera(a.camera)]
    erros += [f"{a.titulo or 'Anotação'}: {e}" for e in validar_estado(a.estado)]
    if not isinstance(a.comentarios, list) or not all(
            isinstance(c, Comentario) and all(isinstance(getattr(c, k), str) for k in ("texto", "autor", "data"))
            for c in a.comentarios):
        erros.append(f"{a.titulo or 'Anotação'}: comentários inválidos.")
    elif any(not c.texto.strip() for c in a.comentarios):
        erros.append(f"{a.titulo or 'Anotação'}: comentário vazio.")
    if not isinstance(a.anexos, list) or not all(
            isinstance(x, Anexo) and all(isinstance(getattr(x, k), str) for k in ("nome", "caminho", "autor", "data"))
            for x in a.anexos):
        erros.append(f"{a.titulo or 'Anotação'}: anexos inválidos.")
    elif any(not x.nome.strip() or not x.caminho.strip() for x in a.anexos):
        erros.append(f"{a.titulo or 'Anotação'}: anexo sem nome ou sem arquivo.")
    return erros


def construir_anotacao(dados: dict, construir) -> Anotacao:
    """Anotação lida do arquivo: as marcações voltam a Marcacao e os pontos a tuplas. `construir(classe, dados,
    campo)` acusa campos desconhecidos (o mesmo construtor do resto do arquivo)."""
    dados = dict(dados)
    marcacoes = []
    for k, m in enumerate(dados.pop("marcacoes", []) or []):
        mc = construir(Marcacao, m, f"marcacoes[{k}]")
        mc.pontos = [tuple(p) if isinstance(p, list) else p for p in mc.pontos]
        marcacoes.append(mc)
    comentarios = [construir(Comentario, c, f"comentarios[{k}]")
                   for k, c in enumerate(dados.pop("comentarios", []) or [])]
    camera = dados.pop("camera", {}) or {}
    if isinstance(camera, dict):
        camera = {c: tuple(v) if isinstance(v, list) else v for c, v in camera.items()}
    estado = dados.pop("estado", {}) or {}
    anexos = [construir(Anexo, x, f"anexos[{k}]") for k, x in enumerate(dados.pop("anexos", []) or [])]
    a = construir(Anotacao, dados, "")
    a.marcacoes, a.camera, a.comentarios, a.estado = marcacoes, camera, comentarios, estado_do_arquivo(estado)
    a.anexos = anexos
    return a


def copiar_anexo(origem, pasta) -> str:
    """Copia o arquivo para a pasta dos anexos sem sobrescrever (nome, nome-2, nome-3…). Devolve o caminho da cópia."""
    import shutil
    from pathlib import Path
    origem, pasta = Path(origem), Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    destino, n = pasta / origem.name, 2
    while destino.exists():
        destino, n = pasta / f"{origem.stem}-{n}{origem.suffix}", n + 1
    shutil.copy2(origem, destino)
    return str(destino)


def anexar(anotacao: Anotacao, origem, pasta, autor: str = "", data: str = "") -> Anexo:
    """Copia o arquivo e acrescenta o anexo ao item. Arquivo que não existe: FileNotFoundError, nada muda."""
    from pathlib import Path
    if not Path(origem).is_file():
        raise FileNotFoundError(str(origem))
    x = Anexo(nome=Path(origem).name, caminho=copiar_anexo(origem, pasta), autor=autor, data=data)
    anotacao.anexos.append(x)
    return x


DESCRICAO = "descricao"      # chave da descrição entre os comentários do item


def comentarios_do_item(a: Anotacao) -> list[tuple[str, str, bool, str]]:
    """Os comentários do item na ordem do relatório (pedido do Eng. Rodrigo de 27/11/2026): (chave, texto, resolvido,
    autor e data). A descrição vem primeiro, depois cada texto marcado na vista e os comentários acrescentados. A chave
    é DESCRICAO, o id da marcação ou o id do comentário. Um texto marcado igual à descrição não se repete."""
    itens = []
    if a.descricao.strip():
        itens.append((DESCRICAO, a.descricao.strip(), a.descricao_resolvida, ""))
    for m in a.marcacoes:
        if m.tipo == "Texto" and m.texto.strip() and all(m.texto.strip() != t for _k, t, _r, _q in itens):
            itens.append((m.id, m.texto.strip(), m.resolvido, ""))
    for c in a.comentarios:
        itens.append((c.id, c.texto.strip(), c.resolvido, ", ".join(x for x in (c.autor, c.data) if x)))
    return itens


def resolver_comentario(a: Anotacao, chave: str, resolvido: bool = True) -> bool:
    """Marca (ou desmarca) o comentário `chave` como resolvido; devolve se achou."""
    if chave == DESCRICAO:
        a.descricao_resolvida = resolvido
        return True
    for x in (*a.marcacoes, *a.comentarios):
        if x.id == chave:
            x.resolvido = resolvido
            return True
    return False


def apagar_comentario(a: Anotacao, chave: str) -> bool:
    """Apaga o comentário `chave`: a descrição fica vazia, o texto marcado sai das marcações (a captura já gravada
    não muda), o comentário sai da lista. Devolve se achou."""
    if chave == DESCRICAO:
        a.descricao, a.descricao_resolvida = "", False
        return True
    for lista in (a.marcacoes, a.comentarios):
        for x in lista:
            if x.id == chave:
                lista.remove(x)
                return True
    return False


def da_area(anotacoes: list[Anotacao], disciplina: str = "") -> list[Anotacao]:
    """Anotações internas (disciplina vazia) ou da compatibilização de uma disciplina."""
    return [a for a in anotacoes if a.disciplina == disciplina]


def contagem_por_status(anotacoes: list[Anotacao]) -> dict[str, int]:
    return {s: sum(a.status == s for a in anotacoes) for s in STATUS_ANOTACAO}


def abertas(anotacoes: list[Anotacao]) -> list[Anotacao]:
    return [a for a in anotacoes if a.aberta]
