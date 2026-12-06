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
