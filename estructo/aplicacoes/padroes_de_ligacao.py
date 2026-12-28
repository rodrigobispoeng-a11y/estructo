"""Padrões de ligação do usuário (MET.38c, pedido do Eng. Rodrigo de 26/12/2026): uma ligação já configurada, com nome e código próprios, que aparece na
categoria dela na biblioteca e se usa com os mesmos cliques. Sem Qt.

É um arquivo JSON do escritório, fora do projeto e do repositório. Guarda os parâmetros da macro, sem as peças nem o cálculo: serve a qualquer perfil, ao
contrário dos detalhes por perfil da AS.3.
"""
from __future__ import annotations

import copy
import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.modelo.conjuntos_metalicos import GUARDA_CORPO, MARINHEIRO, com_o_texto_certo
from estructo.modelo.elementos import _novo_id
from estructo.modelo.ligacoes_iguais import DO_LUGAR

FORMATO, VERSAO_FORMATO = "estructo-padroes-de-ligacao", 1
NOME_ARQUIVO = "padroes-de-ligacao.estructo-padroes.json"


def _do_lugar(tipo: str) -> set[str]:
    """O que é de cada lugar, e não do padrão: a posição na peça; nas escadas, por onde se dá a altura, onde a helicoidal começa e o lado de quem sobe a marinheiro; o
    de quem usa o guarda-corpo, que depende de como a viga foi lançada."""
    return {*DO_LUGAR, "subida", "inicio", *(("lado",) if tipo in (MARINHEIRO, GUARDA_CORPO) else ())}


class PadraoInvalido(ValueError):
    pass


@dataclass
class Padrao:
    nome: str = ""
    codigo: str = ""
    modelo: str = ""                                          # o de fábrica de que saiu: dá a categoria e os cliques
    tipo: str = ""                                            # a macro
    valores: dict = field(default_factory=dict)
    figura: str = ""                                          # PNG em base64; vazia, vale a do modelo de fábrica
    id: str = field(default_factory=_novo_id)

    @property
    def na_biblioteca(self) -> str:
        return ct.DO_USUARIO + self.id


def do_painel(modelo: ct.Modelo, valores: dict, nome: str, codigo: str) -> Padrao:
    """`modelo`: o de fábrica. A posição na peça é de cada lugar e não vai junto."""
    return Padrao(nome.strip(), codigo.strip(), modelo.id, modelo.tipo, {c: v for c, v in ct.fonte(modelo.tipo).conferir(modelo.tipo, valores).items() if c not in _do_lugar(modelo.tipo)})


def como_modelo(p: Padrao) -> ct.Modelo | None:
    """O padrão como cartão da biblioteca; None quando esta versão do programa não tem mais a macro ou não aceita os valores."""
    base = ct.POR_ID.get(p.modelo)
    if not any(m.tipo == p.tipo for m in ct.MODELOS if m.tipo):
        return None
    if base is None or base.tipo != p.tipo:
        base = ct.mais_parecido(p.tipo, p.valores)
    try:
        valores = ct.fonte(p.tipo).conferir(p.tipo, p.valores)
    except (ValueError, TypeError):
        return None
    return ct.Modelo(p.na_biblioteca, p.codigo, base.categoria, p.nome, p.tipo, base.passos, {c: v for c, v in valores.items() if c not in _do_lugar(p.tipo)}, base.mais,
                     palavras=f"meu padrão {base.palavras}")


def proximo_codigo(padroes, categoria: str) -> str:
    """«U» de usuário, o número da categoria e a vez: U201, U202, U1001."""
    inicio = f"U{list(ct.CATEGORIAS).index(categoria) + 1}"
    usados = [int(m[1]) for p in padroes if (m := re.fullmatch(inicio + r"(\d{2}|[1-9]\d{2,})", p.codigo.upper()))]
    return f"{inicio}{max(usados, default=0) + 1:02d}"


def conferir(padroes, p: Padrao) -> None:
    """`PadraoInvalido` com o motivo: sem nome, sem código ou com o código de outra ligação."""
    if not p.nome.strip():
        raise PadraoInvalido("dê um nome ao padrão")
    if not p.codigo.strip():
        raise PadraoInvalido("dê um código ao padrão")
    dono = next((x for x in (*ct.MODELOS, *padroes) if x.id != p.id and x.codigo.casefold() == p.codigo.strip().casefold()), None)
    if dono is not None:
        raise PadraoInvalido(f"o código {dono.codigo} já é de «{dono.nome}»")


# --- o arquivo ----------------------------------------------------------------------------------------------------------
_LIDOS: dict[Path, tuple] = {}


def abrir(caminho: str | os.PathLike) -> list[Padrao]:
    """Os do arquivo, só para ler; nenhum quando ele ainda não existe. Arquivo que não se entende é `PadraoInvalido`."""
    caminho = Path(caminho)
    try:
        st = caminho.stat()
        chave = st.st_mtime_ns, st.st_size
        if caminho in _LIDOS and _LIDOS[caminho][0] == chave:
            return _LIDOS[caminho][1]
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as erro:
        raise PadraoInvalido(f"{caminho.name}: {erro}") from erro
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO or not isinstance(dados.get("padroes"), list):
        raise PadraoInvalido(f"{caminho.name} não é um arquivo de padrões de ligação do Estructo")
    if dados.get("versao_formato") != VERSAO_FORMATO:
        raise PadraoInvalido(f"{caminho.name} é de outra versão do Estructo")
    nomes, padroes = {f.name for f in fields(Padrao)}, []
    for d in dados["padroes"]:
        if not isinstance(d, dict) or d.keys() - nomes or not isinstance(d.get("valores"), dict) or \
                not all(isinstance(d.get(c), str) for c in ("nome", "codigo", "modelo", "tipo", "id", "figura")):
            raise PadraoInvalido(f"{caminho.name}: há um padrão com dados inválidos")
        padroes.append(Padrao(**{**d, "valores": com_o_texto_certo(d["tipo"], d["valores"])}))
    _LIDOS[caminho] = chave, padroes
    return padroes


def _salvar(padroes, caminho: Path) -> None:
    texto = json.dumps({"formato": FORMATO, "versao_formato": VERSAO_FORMATO, "padroes": [asdict(p) for p in padroes]}, ensure_ascii=False, indent=1,
                       allow_nan=False)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=caminho.parent, suffix=".tmp", delete=False) as t:
        t.write(texto)
    try:
        os.replace(t.name, caminho)
    except OSError:
        os.unlink(t.name)
        raise
    _LIDOS.pop(caminho, None)


def guardar(caminho, p: Padrao) -> None:
    """Novo no fim, ou no lugar do que tem o mesmo id. Relê o arquivo antes, que outra janela ou outro computador pode ter mudado."""
    padroes = copy.deepcopy(abrir(caminho))
    conferir(padroes, p)
    k = next((k for k, x in enumerate(padroes) if x.id == p.id), None)
    if k is None:
        padroes.append(p)
    else:
        padroes[k] = p
    _salvar(padroes, Path(caminho))


def apagar(caminho, ident: str) -> None:
    _salvar([p for p in abrir(caminho) if p.id != ident], Path(caminho))
