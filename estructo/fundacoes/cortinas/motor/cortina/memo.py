"""Cache em memória do que a tela recalcula a cada edição da cortina (pedido de 02/11/2026: de 11 a 16 s por edição no Caso GEO5-A).

A busca da armadura automática analisa o trecho várias vezes com a mesma carga, e a página analisa de novo o projeto que a busca acabou de testar. Só funciona dentro de `ativo()`, que a interface abre: fora dele, o cálculo é o de sempre, e a chave são os próprios dados de entrada, sem nada que dependa de quem chamou. O que recebe `sem_armadura` não pode ler `cortina.armadura`: `tests/test_desempenho_cortina.py` compara com o cálculo sem cache.
Cálculo puro, sem Streamlit."""
import contextlib
import contextvars
import copy
import hashlib
import json
import threading
from collections import OrderedDict

MAX_ITENS = 64       # uma análise do Caso GEO5-A ocupa alguns MB, e a busca da armadura só precisa das últimas

_ligado = contextvars.ContextVar('memo_cortina', default=False)
_progresso = contextvars.ContextVar('progresso_cortina', default=None)


def progresso():
    """Função (etapa, total) que a tela registrou com `com_progresso`, ou None (item 8.58b)."""
    return _progresso.get()


@contextlib.contextmanager
def com_progresso(funcao):
    token = _progresso.set(funcao)
    try:
        yield
    finally:
        _progresso.reset(token)
_itens = OrderedDict()
_trava = threading.Lock()


@contextlib.contextmanager
def ativo():
    token = _ligado.set(True)
    try:
        yield
    finally:
        _ligado.reset(token)


def limpar():
    with _trava:
        _itens.clear()


def sem_armadura(segment):
    """Trecho para a chave do que não depende da armadura; sem o resultado da cadeia, que é um objeto e vem dos mesmos dados."""
    s = dict(segment, cortina={k: v for k, v in segment['cortina'].items() if k != 'armadura'})
    if s.get('_fase'):
        s['_fase'] = {k: v for k, v in s['_fase'].items() if k != 'etapa'}
    return s


def calcular(nome, dados, f, copiar=False):
    """f(), ou o guardado com os mesmos `nome` e `dados`. Objeto na chave entra pelo repr, com o endereço, e só não acerta. `copiar`: para resultado que quem chama pode alterar. Exceção não fica guardada."""
    if not _ligado.get():
        return f()
    # item 8.78b: os textos do resultado saem no sistema de unidades da execução — o sistema entra na chave
    from estructo.fundacoes.cortinas.motor import unidades as _U
    ch = (nome, _U.atual_texto(), hashlib.md5(json.dumps(dados, sort_keys=True, default=repr).encode()).hexdigest())
    with _trava:
        achou = ch in _itens
        if achou:
            _itens.move_to_end(ch)
            v = _itens[ch]
    if achou:
        return copy.deepcopy(v) if copiar else v
    v = f()
    with _trava:
        _itens[ch] = copy.deepcopy(v) if copiar else v
        while len(_itens) > MAX_ITENS:
            _itens.popitem(last=False)
    return v
