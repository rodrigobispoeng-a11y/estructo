"""Ids dos objetos do modelo (VI.10b5, achado C9 da validação por obras reais, 06/12/2026).

Fora de um bloco `ids_reproduziveis`, cada objeto novo ganha um UUID aleatório (uuid4), como sempre. Dentro do bloco,
os ids saem de uma sequência fixa (uuid5 de uma semente e de um contador), de modo que a mesma entrada, montada na
mesma ordem, dá os mesmos ids em qualquer processo e com qualquer PYTHONHASHSEED. É o que a importação do TQS usa
quando a validação roda a mesma obra várias vezes: com ids aleatórios a cada importação, os desempates da montagem que
ainda dependiam do id mudavam de uma rodada para outra (5ª × 6ª rodada do VI.10).
"""
from __future__ import annotations

import uuid
from contextlib import contextmanager
from contextvars import ContextVar

_NAMESPACE = uuid.UUID("6f3a1c52-8d0e-4b7a-9e21-5c4d7b2a9f10")     # fixo: muda só com nova decisão de formato
_SEQUENCIA: ContextVar[list | None] = ContextVar("estructo_ids_sequencia", default=None)


def novo_id() -> str:
    """UUID em texto: aleatório, ou o próximo da sequência reproduzível em vigor."""
    seq = _SEQUENCIA.get()
    if seq is None:
        return str(uuid.uuid4())
    seq[1] += 1
    return str(uuid.uuid5(seq[0], str(seq[1])))


def novo_id_curto() -> str:
    """Id de 12 dígitos hexadecimais (cortinas, sondagens), pela mesma regra de `novo_id`."""
    return uuid.UUID(novo_id()).hex[:12]


@contextmanager
def ids_reproduziveis(semente: str):
    """Dentro do bloco, os ids novos saem da sequência de `semente` (começa do zero a cada bloco). Use uma semente que
    não se repita dentro de um mesmo projeto (por exemplo, o caminho da obra), para não haver ids iguais em dois
    edifícios do mesmo arquivo."""
    token = _SEQUENCIA.set([uuid.uuid5(_NAMESPACE, str(semente)), 0])
    try:
        yield
    finally:
        _SEQUENCIA.reset(token)


def _geometria(v):
    """Números do valor arredondados a 6 casas (listas e tuplas de pontos viram tuplas), para a ordem estável."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        r = round(float(v), 6)
        return 0.0 if r == 0 else r
    if isinstance(v, (list, tuple)):
        return tuple(_geometria(x) for x in v)
    return ()


_CAMPOS_GEOMETRIA = ("x", "y", "pontos", "contorno", "z")


def ordem_estavel(obj) -> tuple:
    """A2 (revisão do código, 10/12/2026; lição do VI.10b5, D-1226): chave de ordem de um elemento do modelo que não
    depende do id (UUID, muda a cada importação): o nome e a geometria (posição, pontos ou contorno); o id só separa
    elementos com nome e geometria iguais. Quem percorre os elementos em ordem (geração da grelha e do pórtico, somas
    de cargas) usa esta chave no lugar do id."""
    return (str(getattr(obj, "nome", "") or ""),
            tuple(_geometria(getattr(obj, c)) for c in _CAMPOS_GEOMETRIA if hasattr(obj, c)),
            str(getattr(obj, "id", "")))
