"""SE.8b: na prancha, a armadura das estacas pela interação solo-estrutura, os números da locação e a estaca que não dimensiona."""
import copy

import pytest

from estructo.analitico import molas_blocos as mbl
from estructo.aplicacoes import detalhar as dt
from estructo.aplicacoes import estacas_do_modelo as em
from estructo.desenho import documento as dd
from estructo.desenho import verificacao as vf
from estructo.fundacoes.blocos.contrato import Estaca
from estructo.fundacoes.estacas import detalhe as de
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.modelo.sondagens import CamadaSolo
from tests.test_modelo_conjunto_se7 import quatro, resolver
from tests.test_portico_blocos_vizinhos_se3d import edificio, furo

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


def test_armacao_que_se_divide_tira_o_detalhe_antigo():
    """«Ø40» gerado sai quando as estacas passam a «Ø40A» e «Ø40B», e o contrário; o editado fica, marcado ⚠, com aviso."""
    ed, projeto, m = quatro(MOMENTO)
    um, _a = em.documentos_por_armacao(ed, pavimentos(ed))
    dois, _a = em.documentos_por_armacao(ed, pavimentos(ed), conjunto=m)
    assert len(um) == 1 < len(dois)
    for antes, depois in ((um, dois), (dois, um)):
        ed.documentos = copy.deepcopy(antes)
        r = dt.detalhar(projeto, ed, ("blocos",), docs=copy.deepcopy(depois))
        assert sorted(r.novos) == [d.nome for d in depois] and sorted(r.divididos) == [d.nome for d in antes] and r.sem_elemento == []
        assert {a.id for a in r.diferenca.apagados} >= {d.id for d in ed.documentos}
    ed.documentos = copy.deepcopy(um)
    ed.documentos[0].verificacao = vf.EDITADA
    r = dt.detalhar(projeto, ed, ("blocos",), docs=copy.deepcopy(dois))
    assert r.desatualizados == ["Estacas Ø40"] and not r.diferenca.apagados and "duas vezes" in r.avisos[-1]


def test_detalhe_antigo_fica_se_o_calculo_do_diametro_falha():
    """Ø40 falha e Ø60 sai: o «Ø40» antigo fica, sem elemento. O «Ø60» de outro pavimento e o «Ø80», que não existe mais, saem."""
    ed, projeto = edificio([furo("SP-01", 3.0, 10)], 4.0, [Estaca("E", 0.0, 0.0, 0.60, comprimento=8.5)])
    docs, _a = em.documentos_por_armacao(ed, pavimentos(ed))
    assert [d.nome for d in docs] == ["Estacas Ø40", "Estacas Ø60"]
    outro, sumiu = copy.deepcopy(docs[1]), copy.deepcopy(docs[1])
    outro.id, outro.pavimento_id, sumiu.id, sumiu.nome = "outro", ed.pavimentos[-1].id, "sumiu", "Estacas Ø80"
    ed.documentos = [copy.deepcopy(docs[0]), outro, sumiu]
    r = dt.detalhar(projeto, ed, ("blocos",), docs=copy.deepcopy(docs[1:]))
    assert r.sem_elemento == ["Estacas Ø40"] and sorted(r.divididos) == ["Estacas Ø60", "Estacas Ø80"]
    assert {a.id for a in r.diferenca.apagados} == {"outro", "sumiu"}


def test_numeros_da_locacao_nao_sao_calculo():
    ed, _projeto, _m = quatro()
    [novo], _a = em.documentos_por_armacao(ed, pavimentos(ed))
    antigo = copy.deepcopy(novo)
    del antigo.aplicacao["numeros"]
    assert dt.mesmo_calculo(antigo, novo) and dt.mesmo_desenho(antigo, novo)


def test_estaca_encurtada_pela_rocha_avisa():
    sondagem = furo("SP-01", 3.0, 10)
    sondagem.camadas = [CamadaSolo(0.0, 7.0, "Areia", "Areia"), CamadaSolo(7.0, 20.0, "Rocha sã", "Rocha sã")]
    ed, projeto = edificio([sondagem])
    m = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 200.0)], "Variável": [(0.0, 0.0)]}))
    assert m.elementos[0].comprimento == pytest.approx(5.5)
    _docs, [aviso] = em.documentos_por_armacao(ed, pavimentos(ed), projeto.criterios, conjunto=m)
    assert "5,50 m no detalhe" in aviso and "8,50 m" in aviso and "FUNDAÇÃO" in aviso


def test_falha_na_armadura_de_um_bloco_nao_tira_os_detalhes(monkeypatch):
    ed, _projeto, m = quatro()

    def falha(*_a):
        raise ValueError("sem combinações de ELU")
    monkeypatch.setattr(m, "armadura", falha)
    [d], [aviso] = em.documentos_por_armacao(ed, pavimentos(ed), conjunto=m)
    assert d.nome == "Estacas Ø40" and "sem combinações de ELU" in aviso and "carga admissível" in aviso


def test_bloco_que_nao_atende_avisa(monkeypatch):
    ed, projeto, m = quatro({"PP": [(0.0, 9000.0)], "Variável": [(0.0, 0.0)]}, modelo=mbl.DISCRETIZADA)
    monkeypatch.setattr(mc, "calcular", lambda *_a: m)
    _c, avisos = dt._interacao_agregada(projeto, ed, pavimentos(ed))
    assert any(a.startswith("B1: na interação solo-estrutura, não atende: carga") for a in avisos)
