"""SE.8b: na prancha, a armadura das estacas pela interação solo-estrutura, os números da locação e a estaca que não dimensiona."""
import pytest

from estructo.analitico import molas_blocos as mbl
from estructo.aplicacoes import detalhar as dt
from estructo.aplicacoes import estacas_do_modelo as em
from estructo.desenho import documento as dd
from estructo.fundacoes.estacas import detalhe as de
from estructo.fundacoes.interacao import modelo_conjunto as mc
from tests.test_modelo_conjunto_se7 import quatro

MOMENTO = {"PP": [(120.0, 700.0)], "Variável": [(0.0, 100.0)]}


def textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and getattr(o.anotacao, "texto", "")]


def aco(doc):
    return sorted((o.ferro.marca, o.ferro.bitola, o.ferro.quantidade, o.ferro.comprimento_cm) for o in doc.objetos if o.ferro is not None and o.ferro.so_relacao)


def pavimentos(ed):
    return [p for p in ed.pavimentos if getattr(p, "blocos", None)]


def test_lista_das_estacas():
    assert em.lista_das_estacas([7, 1, 2, 3, 9, 10]) == ("E1 A E3, E7, E9, E10",)
    linhas = em.lista_das_estacas(range(1, 80, 2))
    assert len(linhas) > 1 and max(map(len, linhas)) <= em.LETRAS_POR_LINHA
    assert " ".join(linhas) == ", ".join(f"E{n}" for n in range(1, 80, 2))
    assert [em._letra(k) for k in (0, 25, 26, 27)] == ["A", "Z", "AA", "AB"]


def test_cada_estaca_com_a_armadura_da_interacao():
    """O aço da relação de cada detalhe é o da `ArmaduraDoFuste` das estacas dele, vezes a quantidade."""
    ed, _projeto, m = quatro(MOMENTO)
    [e] = m.elementos
    armaduras = [m.armadura(e.id, i) for i in range(4)]
    assert len({a.texto for a in armaduras}) > 1 and all(a.adotada for a in armaduras)
    docs, avisos = em.documentos_por_armacao(ed, pavimentos(ed), conjunto=m)
    assert avisos == [] and [d.nome for d in docs] == [f"Estacas Ø40{letra}" for letra in "ABCD"[:len(docs)]] and len(docs) > 1
    assert sorted(n for d in docs for n in d.aplicacao["numeros"]) == [1, 2, 3, 4]
    res, _par = m.estaca_calculada(e.id)
    for d in docs:
        numeros = d.aplicacao["numeros"]
        assert f"ESTACAS {d.nome.split()[1]}" in textos(d) and f"x{len(numeros)}" in textos(d)
        assert set(em.lista_das_estacas(numeros)) <= set(textos(d))
        for n in numeros:
            assert aco(d) == sorted(de.pecas(res, armaduras[n - 1].resultado, len(numeros)))


def test_uma_armacao_so_fica_sem_letra():
    ed, _projeto, m = quatro()
    [d], avisos = em.documentos_por_armacao(ed, pavimentos(ed), conjunto=m)
    assert avisos == [] and d.nome == "Estacas Ø40" and "ESTACAS Ø40" in textos(d) and not any(t.startswith("E1") for t in textos(d))


def test_bloco_fora_da_interacao_pela_carga_admissivel():
    ed, _projeto, m = quatro()
    antes, _a = em.documentos_por_armacao(ed, pavimentos(ed))
    m.elementos = ()
    docs, avisos = em.documentos_por_armacao(ed, pavimentos(ed), conjunto=m)
    assert [aco(d) for d in docs] == [aco(d) for d in antes] and len(avisos) == 1 and "fora da interação" in avisos[0]


def test_estaca_que_nao_dimensiona_sai_com_a_tarja():
    ed, _projeto, m = quatro({"PP": [(3000.0, 700.0)], "Variável": [(0.0, 0.0)]})
    [e] = m.elementos
    ruins = [i + 1 for i in range(4) if m.armadura(e.id, i).adotada is None]
    assert ruins
    docs, avisos = em.documentos_por_armacao(ed, pavimentos(ed), conjunto=m)
    d = docs[-1]
    assert d.aplicacao["tipo"] == "impossivel_dimensionar" and d.aplicacao["detalhe"] == em.MARCA and d.aplicacao["numeros"] == ruins
    assert any("IMPOSSÍVEL" in t for t in textos(d)) and any(t.startswith("ESTACAS Ø40") for t in textos(d))
    assert not [o for o in d.objetos if o.ferro is not None] and "impossível dimensionar" in avisos[-1]
    assert dt.chave(d)[1] == "estaca" and dd.caixa(d)


@pytest.mark.parametrize("agregada", [False, True])
def test_so_com_a_fundacao_agregada(monkeypatch, agregada):
    ed, projeto, m = quatro(MOMENTO, modelo=mbl.DISCRETIZADA if agregada else 0)
    chamadas = []
    monkeypatch.setattr(mc, "calcular", lambda *a: chamadas.append(a) or m)
    conjunto, avisos = dt._interacao_agregada(projeto, ed, pavimentos(ed))
    assert avisos == [] and (conjunto is m) == agregada == bool(chamadas)


def test_portico_que_nao_resolve_nao_tira_as_estacas(monkeypatch):
    ed, projeto, _m = quatro(modelo=mbl.DISCRETIZADA)

    def falha(*_a):
        raise ValueError("pórtico hipostático")
    monkeypatch.setattr(mc, "calcular", falha)
    docs, avisos = dt._blocos(projeto, ed)
    assert any(d.nome == "Estacas Ø40" for d in docs) and any("pórtico hipostático" in a and "carga admissível" in a for a in avisos)
