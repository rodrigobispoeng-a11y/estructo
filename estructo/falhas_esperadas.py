"""Erros esperados × erros de programação nos pontos que pulam um item e seguem (A3, D2, D6 da revisão do código,
10/12/2026). Sem Qt.

Vários laços do programa tentam uma opção e, se ela falha, pulam para a próxima: a posição de texto que o desenho da
laje não aceita, o caso de carga que o processo do pórtico refaz, a grelha sem apoio que fica sem mola. Até aqui todos
capturavam qualquer erro e seguiam calados, de modo que um erro de programação (nome errado, atributo que sumiu) fazia
o mesmo efeito de uma opção recusada e ninguém ficava sabendo.

`registrar` mantém o comportamento (o item continua pulado) e separa os dois: o erro esperado do ponto fica em nível
DEBUG; qualquer outro vai como WARNING com o rastro, uma vez por ponto e tipo de erro, para não inundar o registro
(com o atalho sem console, o `registro_falhas.garantir_saidas` leva o stderr a `registro/saida-do-programa.log`).
"""
from __future__ import annotations

import logging
import threading

# Falhas de geometria e de conta que uma opção recusada produz: valor fora do domínio, divisão por zero, índice ou
# chave que a opção não tem. `numpy.linalg.LinAlgError` é ValueError.
GEOMETRIA = (ValueError, ArithmeticError, LookupError)

_vistos: set[tuple[str, str, str]] = set()
_trava = threading.Lock()


def inesperado(erro: BaseException, esperados: tuple[type[BaseException], ...]) -> bool:
    return not isinstance(erro, esperados)


def registrar(log: logging.Logger, onde: str, erro: BaseException,
              esperados: tuple[type[BaseException], ...] = GEOMETRIA) -> bool:
    """Registra o erro de um item pulado em `onde`. Devolve True se o erro NÃO é dos esperados (provável erro de
    programação), que vai ao registro como WARNING com o rastro (uma vez por `onde` e tipo)."""
    if not inesperado(erro, esperados):
        log.debug("%s: item pulado (%s: %s)", onde, type(erro).__name__, erro)
        return False
    chave = (log.name, onde, type(erro).__name__)
    with _trava:
        novo = chave not in _vistos
        _vistos.add(chave)
    if novo:
        log.warning("%s: erro inesperado, item pulado (%s: %s)", onde, type(erro).__name__, erro,
                    exc_info=(type(erro), erro, erro.__traceback__))
    return True


def esquecer() -> None:
    """Para os testes: volta a registrar todo erro inesperado."""
    with _trava:
        _vistos.clear()
