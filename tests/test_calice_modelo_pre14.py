"""PRE.14: o cálice dos pilares do edifício pré-moldado, em sapata e em bloco sobre estacas."""
import dataclasses
import math
import pickle

import pytest

from estructo.aplicacoes import calice_desenho as cd
from estructo.aplicacoes import calices_do_modelo as cm
from estructo.aplicacoes import detalhar as dt
from estructo.aplicacoes import impossivel_dimensionar as imp
from estructo.concreto import ancoragem as anc
from estructo.concreto import calice as ca
from estructo.modelo import Criterio
from estructo.desenho import ferros as fe
from estructo.fundacoes.blocos import contrato as ct
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.modelo import elementos as el
from estructo.processamento import sem_desenho
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo

QUADRADO = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]


def galpao(bloco_no=1, embutido=0.80, desnivel=0.45, altura=0.70):
    """Três pilares 40 x 40 com vigas pré-moldadas; o de índice `bloco_no` em bloco de 4 estacas, os outros em sapata."""
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)))
    fund = e.pavimentos[0]
    for i, q in enumerate(e.pilares):
        q.altura_fundacao = embutido
        comum = dict(origem=(q.x, q.y), contorno=list(QUADRADO), altura=altura, desnivel_topo=desnivel, pilares=[q.id])
        if i == bloco_no:
            estacas = [ct.Estaca(f"E{k}", x, y, 0.30) for k, (x, y) in enumerate(((-0.7, -0.7), (0.7, -0.7), (0.7, 0.7), (-0.7, 0.7)), 1)]
            fund.blocos.append(el.BlocoEstacas("B1", estacas=estacas, **comum))
        else:
            fund.sapatas.append(el.Sapata(f"S{i + 1}", altura_borda=altura, **comum))
    return p, e


@pytest.fixture(scope="module")
def pronto():
    p, e = galpao()
    return p, e, cm.calcular(p, e)


def test_um_calice_por_pilar_com_as_acoes_do_portico(pronto):
    p, e, lista = pronto
    from estructo.aplicacoes import pilares_do_modelo as pm
    lidas = pm.acoes_nas_fundacoes(p, e, pm.portico_resolvido(p, e, "teste"), (("ELU",),))
    assert [x.pilar.nome for x in lista] == ["P1", "P2", "P3"] and [type(x.fundacao).__name__ for x in lista] == ["Sapata", "BlocoEstacas", "Sapata"]
    for x in lista:
        assert not x.aviso and not x.motivo, (x.aviso, x.motivo)
        d = x.dados
        assert (d.lemb, d.colarinho, d.altura, d.lado_x, d.lado_y, d.area) == pytest.approx((0.80, 0.45, 0.70, 2.0, 2.0, 4.0))
        assert max(c.n for c in d.cargas) == pytest.approx(max(a[x.pilar.id].N for a in lidas.acoes.values()))
        assert d.interface == "Rugosa" and d.fck == e.fck_fundacoes and d.gama_n == 1.2 and d.n_montagem > 0
    assert len(lista[1].dados.estacas) == 4 and not lista[0].dados.estacas


def test_montagem_leva_o_pilar_e_as_vigas(pronto):
    """Coluna de 4,80 m com a peça que sobra acima e a viga 20 x 60 de 8 m: 3 kN/m · 4 m em cada pilar de fora, γf = 1,2."""
    _p, e, lista = pronto
    from estructo.modelo import pecas_pre_moldadas as pc
    peso = next(x.peso for x in pc.pecas(e) if x.elemento_id == e.pilares[0].id)
    assert lista[0].dados.n_montagem == pytest.approx(1.2 * (peso + 0.2 * 0.6 * 25 * 4.0), rel=0.03)


def test_eixos_do_pilar_girado():
    """Pilar 40 x 60 girado de 90°: a força da planta em y é a do eixo x dele, e o lado da sapata acompanha."""
    p, e = galpao()
    q, f = e.pilares[0], e.pavimentos[0].sapatas[0]
    q.angulo = math.pi / 2
    for lc in q.lances:
        lc.b, lc.h = 0.40, 0.60
    f.contorno = [(-1.5, -1.0), (1.5, -1.0), (1.5, 1.0), (-1.5, 1.0)]
    d = cm.dados_do_calice(p, e, e.pavimentos[0], q, f, [("c", Esforcos(500.0, 3.0, 7.0, 11.0, 13.0, 0.0))])
    c = d.cargas[0]
    assert (d.hx, d.hy, d.lado_x, d.lado_y) == pytest.approx((0.40, 0.60, 2.0, 3.0))
    # x do pilar = y da planta: Vx' = Vy = 7; My' = −Mx·sen + My·cos = −11; Mx' = My = 13
    assert (c.n, c.vx, c.vy, c.mx, c.my) == pytest.approx((500.0, 7.0, -3.0, -11.0, 13.0))


def test_pilar_descentrado_na_sapata():
    p, e = galpao()
    e.pavimentos[0].sapatas[0].origem = (0.6, 0.0)
    d = cm.dados_do_calice(p, e, e.pavimentos[0], e.pilares[0], e.pavimentos[0].sapatas[0], [("c", Esforcos(1.0, 0, 0, 0, 0, 0))])
    assert (d.lado_x, d.lado_y, d.area) == pytest.approx((0.8, 2.0, 4.0))


def test_campos_do_pilar_valem_sobre_os_criterios():
    p, e = galpao()
    p.criterios = [Criterio("pre_moldados_calice_interface", "Rugosa", "edifício", e.id), Criterio("pre_moldados_calice_parede", 0.25, "edifício", e.id)]
    q, f, pav = e.pilares[0], e.pavimentos[0].sapatas[0], e.pavimentos[0]
    acoes = [("c", Esforcos(500.0, 0, 0, 0, 0, 0))]
    d = cm.dados_do_calice(p, e, pav, q, f, acoes)
    assert (d.interface, d.hc) == ("Rugosa", 0.25)
    antes = sem_desenho(dataclasses.asdict(q))
    assert not {"calice_interface", "calice_parede"} & set(antes)
    q.calice_interface, q.calice_parede = "Com chaves", 0.18
    d = cm.dados_do_calice(p, e, pav, q, f, acoes)
    assert (d.interface, d.hc) == ("Com chaves", 0.18) and sem_desenho(dataclasses.asdict(q)) != antes
    q.calice_interface = "Áspera"
    assert any(x.caminho.endswith("calice_interface") for x in el.validar_pilar(e, q, "p"))


def test_detalhamento_do_edificio():
    p, e = galpao()
    assert [d.nome for d in dt.gerar(p, e, ("calices",))[0]] == ["P1=P2=P3"]
    e.pilares[1].calice_parede = 0.25
    docs, avisos = dt.gerar(p, e, ("calices",))
    assert {d.nome for d in docs} == {"P1=P3", "P2"} and not [a for a in avisos if "não detalhado" in a]
    iguais = next(d for d in docs if d.nome == "P1=P3")
    assert (iguais.tipo, iguais.pasta, iguais.multiplicador) == ("armadura_calice", "pre_moldados", 2)
    assert iguais.aplicacao["fundacoes"] == ["S1", "S3"]
    from estructo.consumo import GRUPO_DO_DOCUMENTO, _peso_do_documento
    aco = [fe.Posicao("P1", k, *x) for k, x in enumerate(iguais.aplicacao["aco"], 1)]
    assert _peso_do_documento(iguais) == pytest.approx(2 * sum(fe.resumo_aco(aco, fe.PERDAS_PADRAO).total_por_aco.values()))
    assert GRUPO_DO_DOCUMENTO["armadura_calice"] == "Fundações"


def test_acoes_guardadas_com_as_fundacoes():
    """No global o pórtico já saiu da memória: as ações vêm dos processamentos das sapatas e dos blocos, com os mesmos valores."""
    from estructo.fundacoes.blocos import processamento as pb
    from estructo.fundacoes.sapatas import processamento as ps
    p, e = galpao()
    s, b = ps.processar(p, e), pb.processar(p, e)
    assert set(s.bases) == {q.id for q in e.pilares} and pickle.loads(pickle.dumps(s)).bases.keys() == s.bases.keys()
    a, c = cm.calcular(p, e, sapatas=s, blocos=b), cm.calcular(p, e)
    assert [x.dados.cargas for x in a] == [x.dados.cargas for x in c]


def test_moldado_no_local_fora():
    p, e = galpao()
    e.pilares[0].moldada_no_local = True
    assert [x.pilar.nome for x in cm.calcular(p, e)] == ["P2", "P3"]
    e.tipo_estrutura = type(e)().tipo_estrutura
    assert cm.calcular(p, e) == [] and cm.documentos(p, e) == ([], [])


def test_sem_embutimento_e_sem_fundo():
    p, e = galpao()
    e.pilares[0].altura_fundacao = None
    e.pavimentos[0].blocos[0].altura = 0.35                 # o furo de 85 cm atravessa os 80 cm
    docs, avisos = cm.documentos(p, e)
    assert any(a.startswith("P1: cálice não detalhado: informe o comprimento") for a in avisos)
    ruim = next(d for d in docs if d.nome == "P2")
    assert imp.eh_impossivel(ruim) and ruim.tipo == "armadura_calice" and any("atravessa" in a for a in avisos)


def test_quantidades_e_comprimentos():
    """Pilar 40 x 40, furo de 50, parede de 20 e cobrimentos de 3 e 2: laço de 84 x 15; barras de canto de 1,10 − 0,08 = 1,02 m."""
    r = ca.calcular(ca.DadosCalice())
    por_peca = {i.peca: i for i in cd.itens(r)}
    laco = por_peca["principal"]
    assert laco.medidas == (84, 15) and laco.n == 4 * r.n_h and laco.comprimento == 2 * 99 + cd.GANCHOS[laco.phi]
    assert por_peca["canto"].n == 16 and por_peca["canto"].medidas[0] == 102
    assert por_peca["grampo"].n == 12 and por_peca["grampo"].comprimento == por_peca["grampo"].medidas[0] + 2 * por_peca["grampo"].medidas[1]
    # a suspensão sobe de baixo do furo a ancoragem reta, ou meio embutimento
    s = por_peca["suspensao"]
    assert s.n == 2 * r.n_susp and s.medidas[1] == round(100 * (max(0.40, anc.lb(25.0, s.phi) / 1000) + 0.07))
    outro = ca.calcular(ca.DadosCalice(hy=0.60, lemb=1.2, altura=1.0))
    assert [i.peca for i in cd.itens(outro)].count("principal") == 2


@pytest.mark.parametrize("campos", [{}, dict(hy=0.6, lemb=1.2, altura=1.0), dict(interface=ca.CHAVES, colarinho=0.0, altura=1.2), dict(lado_x=1.0, lado_y=1.0)])
def test_documento(campos):
    doc = cd.documento(ca.calcular(ca.DadosCalice(**campos)))
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "CÁLICE P1" in textos and "Planta de armadura" in textos and "RESUMO DE AÇO" in textos
    titulo = next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "CÁLICE P1")
    assert titulo.altura_texto == pytest.approx(4.0)


def test_estaca_embutida_e_cobrimento_da_fundacao():
    p, e = galpao()
    e.pavimentos[0].blocos[0].embutimento = 0.10
    e.pavimentos[0].sapatas[0].cobrimento = 0.04
    a, b, _c = cm.calcular(p, e)
    assert (a.dados.cobrimento_fundo, b.dados.cobrimento_fundo) == pytest.approx((0.04, 0.10))


def test_sapata_chanfrada_sai_com_a_rampa_e_o_aviso():
    """Base de 2,00 com 70 cm no topo e 25 na borda, topo plano a 5 cm do pilar (50 x 50) e colarinho de 90: faltam 20 cm. A rampa vai de 45 a
    100 cm do eixo; a 75 cm, 70 − 45·30/55 = 45,45 cm."""
    p, e = galpao()
    e.pavimentos[0].sapatas[0].altura_borda = 0.25
    docs, avisos = cm.documentos(p, e)
    assert {d.nome for d in docs} == {"P1", "P2=P3"}
    assert any(a.startswith("P1, cálice: o topo plano") and "20 cm" in a for a in avisos)
    d = cm.calcular(p, e)[0].dados
    assert (d.altura_borda, *d.planos) == pytest.approx((0.25, 0.25, 0.25, 0.25, 0.25))
    assert [d.topo_da_base("x", x) for x in (0.45, 0.75, 1.0)] == pytest.approx([0.70, 0.45454, 0.25], abs=1e-4)


def test_colarinhos_que_se_cruzam():
    p, e = galpao()
    fund, vizinho = e.pavimentos[0], e.pilares[2]
    vizinho.x, vizinho.y = e.pilares[1].x + 0.60, e.pilares[1].y         # junta de dilatação: colarinhos de 90 cm
    acoes = {q.id: [("c", Esforcos(500.0, 0, 0, 0, 0, 0))] for q in e.pilares}
    fund.sapatas[1].origem = (vizinho.x, vizinho.y)
    guarda = type("G", (), {"bases": acoes})()
    a, b, c = cm.calcular(p, e, sapatas=guarda, blocos=guarda)
    assert not a.motivo and "cruza o de P3" in b.motivo and "cruza o de P2" in c.motivo


def test_cada_pilar_com_as_acoes_da_fundacao_dele():
    p, e = galpao()
    s, b = (type("G", (), {"bases": {q.id: [("c", Esforcos(n, 0, 0, 0, 0, 0))] for q in e.pilares}})() for n in (111.0, 222.0))
    assert [x.dados.cargas[0].n for x in cm.calcular(p, e, sapatas=s, blocos=b)] == [111.0, 222.0, 111.0]


def test_sem_fundacao_e_topo_acima_do_nivel():
    p, e = galpao()
    e.pavimentos[0].blocos[0].desnivel_topo = -0.10
    acoes = type("G", (), {"bases": {q.id: [("c", Esforcos(500.0, 0, 0, 0, 0, 0))] for q in e.pilares}})()
    del e.pavimentos[0].sapatas[0]
    a, b, c = cm.calcular(p, e, sapatas=acoes, blocos=acoes)
    assert "nem em sapata" in a.aviso and "10 cm acima do nível" in b.aviso and not c.aviso


@pytest.mark.parametrize("desvio, falha", [(0.50, False), (0.80, True)])
def test_pilar_fora_do_centro_da_sapata_chanfrada(desvio, falha):
    """Base de 2,00 com 70/25 cm e topo plano a 25 cm do pilar. A 50 cm do centro: bordas a 0,50 e 1,50 do pilar; no lado comprido a rampa vai de 45 a
    150 cm: a 75 cm do pilar, 70 − 45·30/105 = 57,14 cm. A 80 cm do centro, a borda fica a 20 cm e o colarinho de 45 passa dela."""
    p, e = galpao()
    s = e.pavimentos[0].sapatas[0]
    s.altura_borda, s.folga, s.origem = 0.25, 0.25, (desvio, 0.0)
    a = cm.calcular(p, e)[0]
    assert a.dados.bordas == pytest.approx((1.0 - desvio, 1.0 + desvio, 1.0, 1.0)) and ("passa da borda" in a.motivo) == falha
    docs, avisos = cm.documentos(p, e)
    assert imp.eh_impossivel(next(d for d in docs if d.nome == "P1")) == falha
    if not falha:
        assert a.dados.topo_da_base("x", 0.75) == pytest.approx(0.5714, abs=1e-4) and a.dados.topo_da_base("x", -0.50) == pytest.approx(0.25)
        assert any(t.startswith("P1") and "passa da borda da fundação perto do pilar" in t for t in avisos)


def test_topo_plano_com_o_pilar_girado():
    """Pilar a 45° e topo plano da caixa dele (28,28 cm) mais 20: o canto do colarinho fica a 45·√2 = 63,64 cm, faltam 15,36."""
    p, e = galpao()
    s = e.pavimentos[0].sapatas[0]
    e.pilares[0].angulo, s.altura_borda, s.folga = math.pi / 4, 0.25, 0.20
    s.contorno = [(-1.5, -1.5), (1.5, -1.5), (1.5, 1.5), (-1.5, 1.5)]
    assert cm.calcular(p, e)[0].falta == pytest.approx(0.1536, abs=1e-4)
