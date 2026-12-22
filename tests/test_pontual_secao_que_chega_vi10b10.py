"""VI.10b10 (11/12/2026, thread «Corrigir o canto de balanços da OBRA-8»), D-1750.

Carga do LDF do TQS num pilar («Cargas em pilares», `P947 20.00` nos casos 1 e 3) que muda de seção na planta. O
importador põe a carga no nó do pilar da planta, o centro da seção que CHEGA a ela (o TQS desenha na planta o lance de
baixo). A OBRA-8, 04-TIPO_02, tem o P947 com 25 × 50 chegando e 25 × 19 subindo, inserção pelo canto 3: o nó (26,764;
62,019) fica fora da seção que sobe (y de 61,769 a 61,959). O Estructo só olhava a seção que sobe, não achava o pilar,
e a carga de 196,1 kN ia à ponta de barra mais próxima com o transporte r × F (K4-PONTUAL-FORA): a do P949 caiu no
canto de balanços V303/V330 a 3,41 m, com 669,7 kN·m. Resultado: V303 com TSd 87,8 kN·m e V305 com M+ 437 kN·m, contra
0,007 tf·m e 1,3 tf·m no VGESFS do TQS. No TQS a carga vai ao pilar e não passa pela grelha.

Oráculo (estática, à mão): no caso base do K.4a (laje 4,00 × 2,50 com as vigas nos eixos e pilares 20 × 20 nos cantos,
agora com uma Cobertura acima) um pilar P5 isolado em (6,0; 1,0), inserção pelo canto 1, com 0,20 × 0,50 chegando ao
Tipo (y de 1,00 a 1,50) e 0,20 × 0,19 subindo (y de 1,00 a 1,19), recebe FZ = 30 kN permanente no centro da seção que
chega, (6,10; 1,25), fora da que sobe.
- Grelha: nenhuma força concentrada dela; o balanço do caso Permanente fica (0; 0; 0) (a carga é do pilar, D-1437) e
  nenhum aviso K4-PONTUAL-FORA nem K4-PONTUAL-SEM-APOIO.
- Pórtico: a carga vai inteira ao lance do P5 que chega ao Tipo (FZ = −30 kN; D-461), sem momento de transporte maior
  que o do ponto ao eixo do lance: r = (6,10 − 6,10; 1,25 − 1,25) = 0 → MX = MY = 0.
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")


def _caso(carga=True):
    ed = Edificio("Cargas", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                                                       Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, tipo, _cob = ed.pavimentos
    eixos = {"V1": [(0.0, 0.0), (4.0, 0.0)], "V2": [(0.0, 2.5), (4.0, 2.5)],
             "V3": [(0.0, 0.0), (0.0, 2.5)], "V4": [(4.0, 0.0), (4.0, 2.5)]}
    for nome, pts in eixos.items():
        tipo.vigas.append(el.Viga(nome, id=nome, b=0.20, h=0.50, pontos=pts))
    tipo.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)], espessura=0.12))
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
        p = el.Pilar(f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    p5 = el.Pilar("P5", x=6.0, y=1.0, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id, insercao="Canto 1")
    el.converter_pilar_antigo(ed, p5)
    el.sincronizar_lances(ed, p5)
    for lc in p5.lances:                              # o que chega ao Tipo 20 × 50; o que sobe dele 20 × 19
        lc.b, lc.h = (0.20, 0.50) if lc.pavimento_id == tipo.id else (0.20, 0.19)
    ed.pilares.append(p5)
    if carga:
        tipo.cargas_pontuais.append(el.CargaPontual(pontos=[(6.10, 1.25)], permanente=[0.0, 0.0, 30.0, 0.0, 0.0],
                                                    variavel=[0.0] * 5, nome="P5-C1"))
    return proj, ed, tipo


def test_as_duas_secoes_do_pilar_no_nivel():
    _proj, ed, tipo = _caso(False)
    p5 = next(p for p in ed.pilares if p.nome == "P5")
    polis = cg._secoes_dos_pilares(ed, tipo.id)[p5.id]
    caixas = sorted((round(min(y for _x, y in q), 6), round(max(y for _x, y in q), 6)) for q in polis)
    assert caixas == [(1.0, 1.19), (1.0, 1.5)]


def test_carga_no_centro_da_secao_que_chega_e_do_pilar():
    proj, ed, tipo = _caso()
    g = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, 1), tipo.id, 1)
    assert not [c for c in g.cargas_concentradas if c.origem[0].motivo == "carga_pontual"]
    assert cg.balanco(g)["Permanente"] == pytest.approx((0.0, 0.0, 0.0), abs=1e-12)
    codigos = {d.codigo for d in g.diagnosticos}
    assert "K4-PONTUAL-PILAR-SEM-BARRA" in codigos
    assert not codigos & {"K4-PONTUAL-FORA", "K4-PONTUAL-SEM-APOIO"}


def test_portico_recebe_a_carga_no_lance_que_chega():
    proj, ed, tipo = _caso()
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    p5 = next(x.id for x in ed.pilares if x.nome == "P5")
    pontuais = [c for c in p.cargas_concentradas if c.origem[0].motivo == "carga_pontual"]
    assert len(pontuais) == 1
    c = pontuais[0]
    barras = {b.id: b for b in p.barras}
    nos = {n.id: n for n in p.nos}
    b = barras[c.barra_id]
    assert b.origem[0].elemento_id == p5
    assert max(nos[b.no_i].z, nos[b.no_j].z) == pytest.approx(3.0, abs=0.6)    # o lance de 0 a 3 m (topo no Tipo)
    assert c.forca == pytest.approx((0.0, 0.0, -30.0))
    assert c.momento[:2] == pytest.approx((0.0, 0.0), abs=1e-9)
