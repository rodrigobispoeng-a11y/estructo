"""SE.6c: o detalhe da armadura do tubulão, o concreto dele no quantitativo e o arranque do pilar no fuste.

Caso à mão (o da SE.6b2): fuste 1,00 m, base 2,00 m com 1,10 m de altura, 6,00 m; volume 6,126106 m³."""
import math

import pytest

from estructo import consumo
from estructo.aplicacoes import detalhar as dt
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.aplicacoes import tubuloes_do_modelo as tm
from estructo.desenho import quantitativos_planta as qp
from estructo.desenho import verificacao as vf
from estructo.fundacoes.estacas import detalhe as de
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo.blocos import cobrimento_do_bloco
from tests.test_tubulao_interacao_se6b2 import conjunto, edificio

FORCAS = {"PP": [(5.0, 1000.0)], "Variável": [(0.0, 0.0)]}


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and getattr(o.anotacao, "texto", None)]


def test_detalhe_com_a_armadura_da_interacao():
    ed, t, projeto, m = conjunto(FORCAS)
    [doc], avisos = tm.documentos(projeto, ed, m)
    a = m.armadura(t.id, 0).adotada
    assert avisos == [] and doc.nome == "T1" and doc.pavimento_id == ed.pavimentos[0].id and doc.aplicacao["elementos"] == [t.id]
    barras = {o.ferro.marca: o.ferro for o in doc.objetos if o.ferro is not None}
    assert barras[2].quantidade == a.n_barras and barras[2].bitola == a.phi_l_mm
    assert a.comprimento_m == pytest.approx(3.0) and barras[2].comprimento_cm == 296                  # 300 − 4,5 cm do topo, sem arranque
    textos = _textos(doc)
    assert "T1 TUBULÃO ø100 BASE ø200" in textos and "NÍVEL FUNDO" in textos and not any("ARRANQUE" in x or "ESTACA" in x for x in textos)


def test_estribos_da_gaiola():
    """Do cobrimento do topo ao fim da gaiola de 3,00 m: 295,5 cm a cada 20 cm, 15 estribos; sem cone na ponta."""
    ed, _t, projeto, m = conjunto(FORCAS)
    res, _par = m.estaca_calculada(m.tubuloes[0].id)
    ra = m.armadura(m.tubuloes[0].id, 0).resultado
    if ra.armadura.comprimento_m != pytest.approx(3.0) or ra.armadura.s_cm != pytest.approx(20.0):
        pytest.fail("o caso mudou: refazer a conta")
    assert {marca: q for marca, _phi, q, _c in de.pecas(res, ra)}[1] == math.floor(295.5 / 20.0) + 1


def test_agrupa_por_armacao_e_separa_por_base():
    ed, t, projeto = edificio(modelo=0, tensao_admissivel=300.0)
    fund = ed.pavimentos[0]
    for nome, x, base, comp in (("T2", 5.0, 2.0, 7.0), ("T3", 10.0, 1.6, 6.0)):
        fund.tubuloes.append(el.Tubulao(nome, origem=(x, 0.0), escavacao="Mecânica", fuste=1.0, base=base, comprimento=comp, altura_base=1.10,
                                        tensao_admissivel=300.0))
    docs, avisos = tm.documentos(projeto, ed)
    assert [d.nome for d in docs] == ["T1=T2", "T3"]
    assert "VAR." in _textos(docs[0]) and "VAR." not in _textos(docs[1])
    assert len(avisos) == 1 and "T1=T2=T3" in avisos[0] and "sem os momentos" in avisos[0]


def test_carga_admissivel():
    """300 kPa em π·2²/4: 942,5 kN; sem tensão nem sondagem, não há."""
    ed, t, projeto = edificio(tensao_admissivel=300.0)
    assert tm.carga_admissivel(projeto, ed, ed.pavimentos[0], t) == pytest.approx(942.478, abs=1e-3)
    ed, t, projeto = edificio(furos=[])
    assert tm.carga_admissivel(projeto, ed, ed.pavimentos[0], t) is None
    [_doc], [aviso] = tm.documentos(projeto, ed)
    assert "falta a tensão admissível" in aviso


def test_concreto_abaixo_do_minimo_sai_com_a_tarja():
    ed, _t, projeto = edificio(modelo=0, fck=20.0)
    [doc], [aviso] = tm.documentos(projeto, ed)
    assert "C25" in aviso and dt.chave(doc) == ("armadura_fundacao", "tubulao", ed.pavimentos[0].id, "T1")


def test_nomes_no_titulo():
    assert tm.nomes_no_titulo(["T10", "T2", "T1"]) == "T1=T2=T10"
    assert tm.nomes_no_titulo([f"T{k}" for k in (1, 2, 3, 4, 7, 9, 10)]) == "T1 A T4, T7, T9, T10"


def test_concreto_no_quantitativo():
    ed, _t, _projeto = edificio(modelo=0)
    q = qp.quantitativos_do_edificio(ed)[ed.pavimentos[0].id]
    assert {g: c for g, _f, c in q.linhas}["Fundações"] == pytest.approx(6.126106, rel=1e-5) and q.nomes["Fundações"] == "Tubulões"
    [e] = [e for e in consumo.consumo_por_elemento(ed) if e.grupo == "Fundações"]
    assert (e.nome, e.forma) == ("T1", 0.0) and e.concreto == pytest.approx(6.126106, rel=1e-5)


def test_arranque_do_pilar_no_fuste():
    """Barra reta: 40φ com ø16 dá 64 cm, 65 de 5 em 5; ℓb,nec do C25 com ø16, 60 cm, não governa. Com ø40 num tubulão de 1,30 m não cabem os 160 cm: até o cobrimento do fundo, com a pendência."""
    ed, t, _projeto = edificio(modelo=0, fck=25.0)
    p = ed.pilares[0]
    emb, gancho, na_fundacao, pend = pm.arranque_do_pilar(ed, p, 25.0, 16.0)
    assert (emb, gancho, na_fundacao, pend) == (pytest.approx(0.65), 0, True, [])
    assert pm.armar(ed, p)[4] is not None
    t.comprimento = 1.30
    emb, _gancho, _na, [pend] = pm.arranque_do_pilar(ed, p, 25.0, 40.0)
    assert emb == pytest.approx(1.30 - cobrimento_do_bloco(ed, t)) and "ancoragem não verificada" in pend


def test_detalhar_pela_lista_de_tipos():
    ed, _t, projeto = edificio(modelo=1)
    docs, avisos = dt.gerar(projeto, ed, ("tubuloes",))
    assert [d.nome for d in docs] == ["T1"] and avisos[0].startswith("Tubulões: T1: fuste armado com")
    assert dt.gerar(projeto, edificio(modelo=1)[0], ("blocos",)) == ([], [])


def test_topos_em_niveis_diferentes_saem_separados():
    ed, _t, projeto = edificio(modelo=0, tensao_admissivel=300.0)
    ed.pavimentos[0].tubuloes.append(el.Tubulao("T2", origem=(5.0, 0.0), escavacao="Mecânica", fuste=1.0, base=2.0, comprimento=6.0, altura_base=1.10,
                                                desnivel_topo=1.0, tensao_admissivel=300.0))
    docs, _avisos = tm.documentos(projeto, ed)
    assert [d.nome for d in docs] == ["T1", "T2"]
    assert "-1,00m" in _textos(docs[1]) and "-4,00m" in _textos(docs[1]) and "-7,00m" in _textos(docs[1])     # topo, término a 3,00 m e fundo


def test_gaiola_ate_o_fundo_respeita_o_cobrimento():
    """6000 kN em π·1²/4: 7,6 MPa, mais que 5,0: armado em todo o comprimento. 600 − 2 × 4,5 = 591 cm."""
    ed, t, projeto = edificio(modelo=0, tensao_admissivel=6000.0 / math.pi)
    [doc], _avisos = tm.documentos(projeto, ed)
    [n2] = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.marca == 2]
    assert n2.comprimento_cm == 591


def test_tubuloes_que_passam_a_ser_iguais_nao_contam_o_aco_duas_vezes():
    ed, _t, projeto = edificio(modelo=0, tensao_admissivel=300.0)
    fund = ed.pavimentos[0]
    fund.tubuloes.append(el.Tubulao("T2", origem=(5.0, 0.0), escavacao="Mecânica", fuste=1.0, base=1.8, comprimento=6.0, altura_base=1.10,
                                    tensao_admissivel=300.0))
    cm.aplicar(ed, dt.detalhar(projeto, ed, ("tubuloes",)).diferenca)
    assert [d.nome for d in ed.documentos] == ["T1", "T2"]
    antes = sum(e.aco for e in consumo.consumo_por_elemento(ed))
    fund.tubuloes[1].base = 2.0
    cm.aplicar(ed, dt.detalhar(projeto, ed, ("tubuloes",)).diferenca)
    assert [d.nome for d in ed.documentos] == ["T1=T2"]
    assert sum(e.aco for e in consumo.consumo_por_elemento(ed)) == pytest.approx(antes, rel=1e-3)


def test_detalhe_editado_nao_se_apaga_sozinho():
    ed, _t, projeto = edificio(modelo=0, tensao_admissivel=300.0)
    fund = ed.pavimentos[0]
    fund.tubuloes.append(el.Tubulao("T2", origem=(5.0, 0.0), escavacao="Mecânica", fuste=1.0, base=1.8, comprimento=6.0, altura_base=1.10,
                                    tensao_admissivel=300.0))
    cm.aplicar(ed, dt.detalhar(projeto, ed, ("tubuloes",)).diferenca)
    t1 = next(d for d in ed.documentos if d.nome == "T1")
    t1.verificacao = vf.EDITADA
    fund.tubuloes[1].base = 2.0
    r = dt.detalhar(projeto, ed, ("tubuloes",))
    cm.aplicar(ed, r.diferenca)
    assert {d.nome for d in ed.documentos} == {"T1", "T1=T2"} and any("duas vezes" in a for a in r.avisos)
