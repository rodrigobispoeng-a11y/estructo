"""D-1454 (lista do revisor da TR.4b): o aviso K4-PONTUAL-PILAR-SEM-BARRA diz para onde a carga vai.

A carga pontual que cai num pilar sem viga nem laje na planta fica fora da grelha (D-1437) e o pórtico a põe no lance
que CHEGA à planta (D-461). Quando o pilar nasce na planta, nenhum lance chega de baixo: a carga não entra em modelo
nenhum, e o aviso antigo («vai direto ao pilar (pórtico)») dizia o contrário.

Caso (à mão): base do K.4a com o Tipo repetido 2 vezes (cotas 3,0 e 6,0) e um pilar P5 isolado em (6,0; 1,25) que
nasce e morre no Tipo: um lance só, do Tipo 1 ao Tipo 2. Carga FZ = 30 kN no ponto do P5, na planta do Tipo.
- Tipo 1: nenhum lance chega → aviso «fica fora da grelha e do pórtico».
- Tipo 2: o lance Tipo 1 → Tipo 2 chega → aviso «vai direto ao pilar (pórtico)».
- Pórtico: uma carga só, −30 kN, na ponta de cima do lance do P5 (a do Tipo 2).
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares

pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")


def _com_pilar_que_nasce_no_tipo():
    proj, ed, tipo, _laje = _caso(repeticoes=2)
    _pilares(ed)
    p5 = el.Pilar("P5", x=6.0, y=1.25, nasce_pavimento_id=tipo.id, morre_pavimento_id=tipo.id)
    el.converter_pilar_antigo(ed, p5)
    el.sincronizar_lances(ed, p5)
    for lc in p5.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p5)
    tipo.cargas_pontuais.append(el.CargaPontual(pontos=[(6.0, 1.25)], permanente=[0.0, 0.0, 30.0, 0.0, 0.0],
                                                variavel=[0.0] * 5, nome="P5-C1"))
    return proj, ed, tipo, p5


def _aviso(proj, ed, tipo, ocorrencia):
    g = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, ocorrencia), tipo.id, ocorrencia)
    assert not [c for c in g.cargas_concentradas if c.origem[0].motivo == "carga_pontual"]
    avisos = [d.mensagem for d in g.diagnosticos if d.codigo == "K4-PONTUAL-PILAR-SEM-BARRA"]
    assert len(avisos) == 1
    return avisos[0]


def test_pilar_que_nasce_na_planta_avisa_que_a_carga_fica_fora_dos_dois_modelos():
    proj, ed, tipo, _p5 = _com_pilar_que_nasce_no_tipo()
    texto = _aviso(proj, ed, tipo, 1)
    assert "fora da grelha e do pórtico" in texto and "D-1454" in texto
    assert "vai direto ao pilar" not in texto


def test_com_lance_chegando_o_aviso_continua_o_da_d1437():
    proj, ed, tipo, _p5 = _com_pilar_que_nasce_no_tipo()
    texto = _aviso(proj, ed, tipo, 2)
    assert "vai direto ao pilar (pórtico)" in texto and "D-1437" in texto


def test_portico_so_recebe_a_carga_da_ocorrencia_com_lance():
    proj, ed, _tipo, p5 = _com_pilar_que_nasce_no_tipo()
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    pontuais = [c for c in p.cargas_concentradas if c.origem[0].motivo == "carga_pontual"]
    barras = {b.id: b for b in p.barras}
    assert len(pontuais) == 1 and pontuais[0].forca[2] == pytest.approx(-30.0)
    assert barras[pontuais[0].barra_id].origem[0].elemento_id == p5.id
    assert pontuais[0].origem[0].ocorrencia == 2
