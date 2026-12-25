"""R.14 (24/12/2026): o Resumo estrutural converte o modelo uma vez por página, e a chave das memórias continua a mesma."""
from dataclasses import fields, is_dataclass

from estructo import memoria_global as mg
from estructo import resumo_estrutural as re_
from estructo.analitico import flechas_guardadas as fg
from estructo.modelo import arquivo
from estructo.relatorios_resultados import Contexto

EXEMPLO = "exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO


def _puro_de_antes(x):
    """A conversão como era na PG.56, escrita aqui para conferir a rápida."""
    if is_dataclass(x) and not isinstance(x, type):
        return (type(x).__module__ + "." + type(x).__qualname__,
                {f.name: _puro_de_antes(getattr(x, f.name)) for f in fields(x)})
    if isinstance(x, (list, tuple)):
        itens = [_puro_de_antes(v) for v in x]
        return type(x)(itens) if type(x) in (list, tuple) else (type(x).__qualname__, itens)
    if isinstance(x, dict):
        return {k: _puro_de_antes(v) for k, v in x.items()}
    if isinstance(x, (set, frozenset)):
        return (type(x).__qualname__, sorted((_puro_de_antes(v) for v in x), key=repr))
    return x


def test_conversao_igual_a_de_antes():
    projeto = arquivo.abrir(EXEMPLO)
    e = projeto.edificios[0]
    assert mg._pickle_sem_identidade(mg._puro(e.pavimentos)) == mg._pickle_sem_identidade(_puro_de_antes(e.pavimentos))
    assert mg._pickle_sem_identidade(mg._puro(projeto.obra)) == mg._pickle_sem_identidade(_puro_de_antes(projeto.obra))


def test_documentos_nao_entram_nem_se_convertem():
    projeto = arquivo.abrir(EXEMPLO)
    e = projeto.edificios[0]
    antes = mg.conteudo_do_modelo(projeto, e)
    assert antes is not None
    e.documentos = [lambda: None]                 # nem se converteria em pickle
    assert mg.conteudo_do_modelo(projeto, e) == antes
    e.pilares[0].nome += "x"
    assert mg.conteudo_do_modelo(projeto, e) != antes


def test_pagina_converte_o_modelo_uma_vez_e_a_seguinte_ve_a_mudanca(monkeypatch):
    projeto = arquivo.abrir(EXEMPLO)
    e = projeto.edificios[0]
    ctx = Contexto(e, None, projeto=projeto)
    conversoes, pedidos = [], []
    de_verdade = mg.conteudo_do_modelo
    monkeypatch.setattr(mg, "conteudo_do_modelo", lambda *a: conversoes.append(de_verdade(*a)) or conversoes[-1])
    monkeypatch.setattr(fg, "guardadas", lambda _p, _e, pav, conteudo=None: pedidos.append(conteudo))

    def montar(c):
        for p in e.pavimentos:
            re_.flechas_do(c, p)
        return ""
    monkeypatch.setattr(re_, "_pagina", montar)
    re_.pagina(ctx)
    assert len(conversoes) == 1 and pedidos == conversoes * len(e.pavimentos)
    e.pilares[0].nome += "x"
    re_.pagina(ctx)
    assert len(conversoes) == 2 and conversoes[0] != conversoes[1]
    re_.flechas_do(ctx, e.pavimentos[0])          # fora da página, o modelo de agora
    assert len(conversoes) == 3


def test_calcular_faz_a_pagina_procurar_o_portico_de_novo(monkeypatch):
    """Sem o pórtico na 1ª montagem, módulo, combinações e reações saíam «Não calculada» mesmo depois do «Calcular»."""
    from estructo import execucao_global as eg
    projeto = arquivo.abrir(EXEMPLO)
    ctx = Contexto(projeto.edificios[0], None, projeto=projeto)
    monkeypatch.setattr(eg, "portico_guardado", lambda *_a: None)
    assert re_._portico(ctx) is None
    monkeypatch.setattr(eg, "portico_guardado", lambda *_a: "pórtico")
    re_.calcular_o_que_falta(ctx)
    assert re_._portico(ctx) == "pórtico"
