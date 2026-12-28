"""Biblioteca de ligações do escritório (AS.3): o detalhe pronto de uma ligação metálica, guardado por tipo e perfis, para outras obras. Sem Qt.

É um arquivo JSON do escritório, fora do projeto e do repositório. Cada linha guarda os parâmetros da macro do 3D e, se veio de uma ligação dimensionada do
projeto, o detalhe da calculadora. Esforços e resultado não entram (D-3540): em cada obra a ligação se calcula de novo.
"""
from __future__ import annotations

import copy
import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo.arquivo_provisorio import ArquivoInvalido, _construir
from estructo.modelo.elementos import _novo_id
from estructo.modelo.ligacoes_projeto import NO_APOIO, VIGA

FORMATO, VERSAO_FORMATO = "estructo-biblioteca-ligacoes", 1
EXTENSAO = ".estructo-ligacoes.json"
NOME_ARQUIVO = "ligacoes-do-escritorio" + EXTENSAO
QUALQUER = ""                                                # no lugar do perfil: vale para todos
PELO_NIVEL = ("do_topo", "recorte_cima", "recorte_baixo")    # medidas que só servem na mesma altura em relação à viga de apoio
DE_IGUAIS = ("emenda", "cumeeira")                           # as duas peças têm o mesmo papel
MESMO_NIVEL = 5.0                                            # mm

POR_BARRA = ("quantidades", "gabaritos")             # da chapa de nó


@dataclass
class DetalheGuardado:
    nome: str = ""
    tipo: str = ""                                           # o da macro (`ligacoes_modelo.TIPOS`); vazio quando ela não repete o detalhe calculado
    no: str = ""                                             # onde se apoia: mesa, alma, viga, base, emenda, joelho ou cumeeira; vazio na chapa de nó e no enrijecedor
    perfis: list[str] = field(default_factory=list)          # viga e apoio, e a viga do outro lado quando o detalhe dela é outro; pilar; as duas da emenda; apoio e barras do nó
    desnivel: float = 0.0                                    # mm, do topo da viga ao da que a apoia, para cima
    parametros: dict = field(default_factory=dict)           # da macro
    entrada: dict = field(default_factory=dict)              # o detalhe da calculadora, sem esforços; vazio quando a ligação só foi montada no 3D
    vista: dict = field(default_factory=dict)                # o desenho da chapa, para a lista
    desnivel_outra: float = 0.0                              # o da viga do outro lado do apoio, como a calculadora o conta, e o que é dela (AS.3c, D-3547)
    parametros_outra: dict = field(default_factory=dict)
    vista_outra: dict = field(default_factory=dict)
    nota: str = ""
    obra: str = ""
    data: str = ""
    id: str = field(default_factory=_novo_id)

    @property
    def dois_lados(self) -> bool:
        """Se cada viga oposta tem o seu detalhe: o da segunda está em `entrada["outra"]` e nos campos `_outra`."""
        return self.no in NO_APOIO and len(self.perfis) == 3


@dataclass(frozen=True)
class Encontro:
    """O lugar em que se procura um detalhe."""
    no: str
    perfis: tuple[str, ...]
    desnivel: float = 0.0
    desnivel_outra: float = 0.0


@dataclass
class Biblioteca:
    detalhes: list[DetalheGuardado] = field(default_factory=list)

    def por_id(self, ident: str) -> DetalheGuardado | None:
        return next((d for d in self.detalhes if d.id == ident), None)

    def servem(self, tipo: str, lugar: Encontro) -> list[DetalheGuardado]:
        """Os detalhes da macro `tipo` para este lugar, o que entra sozinho primeiro: os dos perfis exatos e, entre iguais, a ordem da lista (D-3541)."""
        return sorted((d for d in self.detalhes if d.tipo == tipo and d.parametros and serve(d, lugar)), key=lambda d: d.perfis.count(QUALQUER))

    def calculados(self, lugar: Encontro) -> list[DetalheGuardado]:
        """Os que têm o detalhe da calculadora para este lugar."""
        return [d for d in self.detalhes if d.entrada and serve(d, lugar)]


def serve(d: DetalheGuardado, lugar: Encontro) -> bool:
    if d.no != lugar.no or len(d.perfis) != len(lugar.perfis):
        return False
    if d.dois_lados:
        return lado(d, lugar) is not None
    if (d.entrada or any(d.parametros.get(k) is not None for k in PELO_NIVEL)) and abs(d.desnivel - lugar.desnivel) > MESMO_NIVEL:
        return False
    if d.tipo == lgm.MONTADA:                                # qual recebe a chapa quem diz é o modelo
        return sorted(d.perfis) == sorted(lugar.perfis)
    if d.no or len(d.perfis) < 2:                            # a emenda não tem primeira nem segunda viga
        ordens = (d.perfis, d.perfis[::-1]) if d.no in DE_IGUAIS else (d.perfis,)
        return any(all(a in (QUALQUER, b) for a, b in zip(o, lugar.perfis)) for o in ordens)
    if any(";" in str(d.parametros.get(k)) for k in POR_BARRA):   # um valor para cada barra, na ordem delas
        return all(a in (QUALQUER, b) for a, b in zip(d.perfis, lugar.perfis))
    return d.perfis[0] in (QUALQUER, lugar.perfis[0]) and _barras_servem(d.perfis[1:], list(lugar.perfis[1:]))


def lado(d: DetalheGuardado, lugar: Encontro) -> int | None:
    """Qual lado do detalhe de duas vigas é o da primeira viga do lugar; None quando não são as mesmas vigas nos mesmos níveis."""
    virados = (d.desnivel_outra, d.desnivel) if d.no == VIGA else (0.0, -d.desnivel_outra)       # no pilar o desnível se conta da primeira viga
    for k, (perfis, niveis) in enumerate(((d.perfis, (d.desnivel, d.desnivel_outra)), (d.perfis[::-1], virados))):
        if d.no == lugar.no and perfis == list(lugar.perfis) and all(abs(a - b) <= MESMO_NIVEL for a, b in zip(niveis, (lugar.desnivel, lugar.desnivel_outra))):
            return k
    return None


def _barras_servem(guardadas, barras: list[str]) -> bool:
    """As barras do nó, em qualquer ordem."""
    for p in guardadas:
        if p != QUALQUER:
            if p not in barras:
                return False
            barras.remove(p)
    return True


# --- o arquivo ----------------------------------------------------------------------------------------------------------
_LIDA: dict[Path, tuple] = {}


def abrir(caminho: str | os.PathLike) -> Biblioteca:
    """A biblioteca do arquivo, só para ler; vazia quando ele ainda não existe. Arquivo que não se entende é `ArquivoInvalido`."""
    caminho = Path(caminho)
    try:
        st = caminho.stat()
        chave = st.st_mtime_ns, st.st_size
        if caminho in _LIDA and _LIDA[caminho][0] == chave:
            return _LIDA[caminho][1]
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Biblioteca()
    except (OSError, ValueError) as erro:
        raise ArquivoInvalido(f"{caminho.name}: {erro}") from erro
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO or not isinstance(dados.get("detalhes"), list):
        raise ArquivoInvalido(f"{caminho.name} não é uma biblioteca de ligações do Estructo")
    if dados.get("versao_formato") != VERSAO_FORMATO:
        raise ArquivoInvalido(f"{caminho.name} é de outra versão do Estructo")
    b = Biblioteca([_construir(DetalheGuardado, d, f"detalhes[{k}]") for k, d in enumerate(dados["detalhes"])])
    for d in b.detalhes:
        if not all(isinstance(x, dict) for x in (d.parametros, d.entrada, d.vista, d.parametros_outra, d.vista_outra)) or not isinstance(d.perfis, list) or not all(isinstance(p, str) for p in d.perfis):
            raise ArquivoInvalido(f"{caminho.name}: «{d.nome}» tem dados inválidos")
    _LIDA[caminho] = chave, b
    return b


def salvar(b: Biblioteca, caminho: str | os.PathLike) -> None:
    caminho = Path(caminho)
    texto = json.dumps({"formato": FORMATO, "versao_formato": VERSAO_FORMATO, "detalhes": [asdict(d) for d in b.detalhes]}, ensure_ascii=False, indent=1,
                       allow_nan=False)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=caminho.parent, suffix=".tmp", delete=False) as t:
        t.write(texto)
    try:
        os.replace(t.name, caminho)
    except OSError:
        os.unlink(t.name)
        raise
    _LIDA.pop(caminho, None)


def mudar(caminho, funcao) -> Biblioteca:
    """Aplica `funcao(biblioteca)` ao que está no arquivo agora, que outra janela ou outro computador pode ter mudado, e grava."""
    b = copy.deepcopy(abrir(caminho))
    funcao(b)
    salvar(b, caminho)
    return b


# --- mudar a lista ------------------------------------------------------------------------------------------------------
def mesmo_nome(b: Biblioteca, d: DetalheGuardado) -> DetalheGuardado | None:
    """O que `d` substitui: outro com o nome dele, do mesmo tipo de ligação."""
    return next((x for x in b.detalhes if x.id != d.id and x.nome.casefold() == d.nome.casefold() and titulo_do_tipo(x) == titulo_do_tipo(d)), None)


def guardar(b: Biblioteca, d: DetalheGuardado) -> None:
    """Novo no fim da lista; o de mesmo id ou de mesmo nome e tipo é trocado no lugar dele."""
    velho = mesmo_nome(b, d)
    k = next((k for k, x in enumerate(b.detalhes) if x.id == d.id), None)
    if velho is not None:
        if k is not None:
            b.detalhes.pop(k)
        k = b.detalhes.index(velho)
    if k is None:
        b.detalhes.append(d)
    else:
        b.detalhes[k] = d


def apagar(b: Biblioteca, ids) -> None:
    b.detalhes = [d for d in b.detalhes if d.id not in ids]


def mover(b: Biblioteca, ident: str, passo: int) -> None:
    k = next((k for k, d in enumerate(b.detalhes) if d.id == ident), None)
    if k is not None and 0 <= k + passo < len(b.detalhes):
        b.detalhes.insert(k + passo, b.detalhes.pop(k))


def titulo_do_tipo(d: DetalheGuardado) -> str:
    from estructo.aco.ligacao_tipos import TIPOS
    return d.tipo or TIPOS.get(d.entrada.get("tipo", ""), "Outra versão do Estructo")


def texto_dos_perfis(d: DetalheGuardado) -> str:
    """«W 310 × 38,7 em HP 250 × 62,0»."""
    nomes = [p or "qualquer perfil" for p in d.perfis]
    if d.tipo in (lgm.NO, lgm.MONTADA) and len(nomes) > 2:
        return f"{', '.join(nomes[1:-1])} e {nomes[-1]} em {nomes[0]}"
    if d.tipo in (lgm.NO, lgm.MONTADA):
        nomes = nomes[::-1]
    if d.dois_lados:
        return f"{nomes[0]} e {nomes[2]} em {nomes[1]}"
    if d.no in DE_IGUAIS:
        return " com ".join(dict.fromkeys(nomes))
    return " em ".join(nomes)
