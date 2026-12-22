"""IU.F149 (20/12/2026, apagar viga ≤ 50 ms): as cópias do desfazer sem o `deepcopy` nó a nó.

Oráculo independente: o próprio `copy.deepcopy` pelo caminho genérico da biblioteca (`copy._reconstruct` com o
`__reduce_ex__`, o que o Python fazia antes do `__deepcopy__` destas classes) e o `_estado` do J.22 com cópia, tirado
antes do comando: a cópia nova tem de dar o mesmo valor, os mesmos tipos e a mesma partilha de objetos lá dentro, e
nada da cópia pode ser o objeto do original (exceto números, textos e tuplas deles, como no `deepcopy`)."""
import copy

import pytest

from estructo.modelo import Obra, Projeto, adicionar_edificio, comandos as cm, elementos as el
from tests.test_elementos_fisicos import _modelo, _pav


def _dados_tqs():
    faixa = [1.5, 2.25, -0.0]                   # o mesmo objeto em dois lugares: continua um só na cópia
    return {"arquivo": "00040201.DWG", "ferros": [{"n": 1, "bitola": 12.5, "pontos": [[0.0, 0.1], [3.2, 0.1]],
                                                   "dobra": None, "reta": True, "faixa": faixa}],
            "faces": {"sup": faixa, "inf": [0.0]}, "resumo": {"CA50": {10.0: 12.3}}, "avisos": []}


def _formato(x, vistos=None):
    """O valor com os tipos e a partilha de objetos (índice da 1ª vez que cada objeto mutável aparece)."""
    vistos = {} if vistos is None else vistos
    if isinstance(x, (dict, list)):
        if id(x) in vistos:
            return ("ref", vistos[id(x)])
        vistos[id(x)] = len(vistos)
        if isinstance(x, dict):
            return (type(x), tuple((_formato(k, vistos), _formato(v, vistos)) for k, v in x.items()))
        return (type(x), tuple(_formato(v, vistos) for v in x))
    if isinstance(x, tuple):
        return (tuple, tuple(_formato(v, vistos) for v in x))
    return (type(x), repr(x))


def _mutaveis(x, saida=None):
    saida = set() if saida is None else saida
    if isinstance(x, (dict, list)):
        saida.add(id(x))
        for v in (x.values() if isinstance(x, dict) else x):
            _mutaveis(v, saida)
    return saida


def _deepcopy_generico(obj):
    """O `deepcopy` sem o `__deepcopy__` da classe (o caminho de antes do IU.F149)."""
    memo = {}
    return copy._reconstruct(obj, memo, *obj.__reduce_ex__(4))


def test_copia_dos_dados_igual_ao_deepcopy():
    d = _dados_tqs()
    c = el.copia_dos_dados(d)
    assert c == copy.deepcopy(d)
    assert _formato(c) == _formato(copy.deepcopy(d))
    assert c["ferros"][0]["faixa"] is c["faces"]["sup"]          # a partilha interna continua
    assert not (_mutaveis(c) & _mutaveis(d))                     # nada mutável em comum com o original
    c["ferros"][0]["pontos"][0][0] = 9.0
    assert d["ferros"][0]["pontos"][0][0] == 0.0
    assert str(c["faces"]["sup"][2]) == "-0.0"                    # o sinal do zero, bit a bit


def test_copia_dos_dados_respeita_o_memo_e_cai_no_deepcopy():
    d = _dados_tqs()
    memo = {}
    c1 = el.copia_dos_dados(d, memo)
    assert el.copia_dos_dados(d, memo) is c1                     # o mesmo objeto duas vezes: uma cópia só
    estranho = {"f": lambda x: x, "v": [1, 2]}                   # o pickle não leva: o deepcopy de sempre
    c2 = el.copia_dos_dados(estranho)
    assert c2["f"] is estranho["f"] and c2["v"] == [1, 2] and c2["v"] is not estranho["v"]
    lista = [[1.0], [2.0]]                                       # o que não é dicionário: deepcopy
    assert el.copia_dos_dados(lista) == lista and el.copia_dos_dados(lista)[0] is not lista[0]


@pytest.mark.parametrize("classe", [el.Viga, el.Pilar, el.BlocoEstacas, el.Sapata])
def test_elemento_copiado_como_no_caminho_generico(classe):
    obj = classe()
    obj.armadura_tqs = _dados_tqs()
    if hasattr(obj, "desenho_tqs"):
        obj.desenho_tqs = {"entidades": [[0.0, 1.0, "L"]], "camada": "ARMACAO"}
    novo = copy.deepcopy(obj)
    oraculo = _deepcopy_generico(obj)
    assert type(novo) is classe and novo == oraculo == obj
    assert _formato(vars(novo)) == _formato(vars(oraculo))
    assert not (_mutaveis(vars(novo)) & _mutaveis(vars(obj)))
    assert novo.armadura_tqs["ferros"][0]["faixa"] is novo.armadura_tqs["faces"]["sup"]


def _obra():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    tipo = _pav(e, "Tipo")
    tipo.vigas[0].armadura_tqs = _dados_tqs()
    return proj, e, tipo


def test_estado_antes_do_j22_igual_ao_copiado():
    projeto, ed, pav = _obra()
    v1 = pav.vigas[0]
    h = cm.Historico(projeto)
    oraculo = cm._estado(ed, v1.id)                             # a cópia funda de antes, tirada antes do comando
    h.executar(cm.alterar(ed, v1.id, b=0.25))
    antes, depois = h._estados[id(h.desfazer_pilha[-1])]
    assert antes[v1.id] == oraculo
    assert depois[v1.id] == cm._estado(ed, v1.id) != oraculo
    viva = pav.vigas[0]
    # o «antes» sem cópia não é nenhum valor vivo do modelo (o aplicar pôs cópias novas em todos os campos)
    assert not (_mutaveis(antes[v1.id]) & _mutaveis(vars(viva)))
    h.desfazer()
    assert cm._estado(ed, v1.id) == oraculo
    assert antes[v1.id] == oraculo                               # e não mudou com o desfazer


def test_j22_fora_de_ordem_continua_recusando_e_aceitando():
    """Ação A na V1, ação B na V2: desfazer A fora de ordem volta; refazer A depois de outra ação de B na V2 volta;
    depois de B mexer na V1, refazer A recusa."""
    projeto, ed, pav = _obra()
    v1, v2 = pav.vigas[0], pav.vigas[1]
    h = cm.Historico(projeto)
    h.executar(cm.alterar(ed, v1.id, b=0.25), chave="A")
    h.executar(cm.alterar(ed, v2.id, b=0.22), chave="B")
    h.desfazer("A")
    assert pav.vigas[0].b != 0.25
    h.executar(cm.alterar(ed, v2.id, b=0.30), chave="B")
    h.refazer("A")
    assert pav.vigas[0].b == 0.25
    h.desfazer("A")
    h.executar(cm.alterar(ed, v1.id, h=0.70), chave="B")
    with pytest.raises(cm.ComandoRecusado):
        h.refazer("A")
