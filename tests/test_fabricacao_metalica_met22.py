"""MET.22: detalhe de fabricação da estrutura metálica.

Oráculos à mão, com as medidas do catálogo da Gerdau: W 310 × 52,0 (h 317, b 167, tw 7,6, tf 13,2, 52 kg/m), W 310 × 38,7 (tw 5,8, tf 9,7),
W 360 × 44,6 (h 352, b 171, tf 9,8) e W 200 × 15,0 (h 200, b 100, tw 4,3, tf 5,2)."""
import copy
import math

import pytest

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_desenho as md
from estructo.desenho import etapas_detalhamento as etapas
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import verificacao as vf
from estructo.modelo import Criterio
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import pre_moldado as pm
from tests.test_macros_metalicas_met20d import _completo, _galpao
from tools.bench.capturar_met21b import galpao

ACO = 7850e-9        # kg/mm³


@pytest.fixture(scope="module")
def pronto():
    p, e = galpao()
    return p, e, fb.fabricacao(e, p.criterios)


@pytest.fixture(scope="module")
def desenhado():
    p, e = galpao()
    r = etapas.estrutura_metalica(p, e)
    cm.aplicar(e, r.diferenca)
    return p, e, r


def _marca(f, nome):
    return next(m for m in f.marcas if m.marca == nome)


# --- as peças ---------------------------------------------------------------------------------------------------------
def test_pilares_iguais_numa_marca_so(pronto):
    f = pronto[2]
    m = _marca(f, "PL1")
    assert m.quantidade == 6 and sorted(x.nome for x in m.pecas) == ["P1", "P2", "P3", "P4", "P5", "P6"]
    # do bloco ao topo são 7.000 mm; saem 50 de grout e 25 da chapa de base
    assert m.peca.comprimento == pytest.approx(7000 - 50 - 25)
    # 8 enrijecedores: um par em cada mesa das vigas do mezanino e da cobertura
    assert sum(x.prefixo == fb.ENRIJECEDOR for x in m.peca.partes) == 8
    # seis parafusos por viga e por nível: a da mesa e a da alma; no pilar do meio as duas da alma dividem os furos
    assert {len(x.furos) for x in m.pecas} == {24}


def test_peso_do_pilar_com_as_chapas(pronto):
    x = _marca(pronto[2], "PL1").peca
    base = 390 * 430 * 25 * ACO - 4 * math.pi * 27**2 / 4 * 25 * ACO
    enrijecedor = (79 * 290 - 2 * fb.CHANFRO**2 / 2) * 9.5 * ACO
    # 0,1 % entre a massa nominal, de 52 kg/m, e a do catálogo
    assert x.peso == pytest.approx(52.0 * 6.925 + base + 8 * enrijecedor, rel=2e-3)


def test_comprimento_das_vigas_entre_as_faces(pronto):
    f = pronto[2]
    # V3 a V5 chegam às mesas: 8.000 − 317 = 7.683 com as chapas, menos duas de 16 no perfil
    assert _marca(f, "VG2").quantidade == 6 and _marca(f, "VG2").peca.comprimento == pytest.approx(8000 - 317 - 32)
    # V1 e V2 chegam às almas: 6.000 − 7,6, menos duas de 16; quatro vãos em dois níveis
    assert _marca(f, "VG1").quantidade == 8 and _marca(f, "VG1").peca.comprimento == pytest.approx(6000 - 7.6 - 32)


def test_parafusos_contados_e_com_o_comprimento_da_pega(pronto):
    """3/4": porca, arruela e sobra somam 29,5 mm. Mesa: 16 + 13,2 + 29,5 = 58,7 → 2 1/2". Alma: 16 + 7,6 + 29,5 = 53,1 → 2 1/4".
    Alma com viga dos dois lados: 16 + 7,6 + 16 + 29,5 = 69,1 → 2 3/4", e o mesmo parafuso conta uma vez só."""
    f = pronto[2]
    c = {k[1]: n for k, n in f.parafusos.items() if k[0] == '3/4"' and n}
    assert c == {'2 1/2"': 6 * 2 * 6, '2 1/4"': 4 * 2 * 6, '2 3/4"': 2 * 2 * 6}
    assert f.parafusos[('1"', "500 mm", "ASTM A36")] == 6 * 4


def test_cada_furo_da_viga_tem_o_seu_no_pilar(pronto):
    """A viga e o pilar fazem os furos no mesmo ponto do edifício: senão a peça não monta."""
    f = pronto[2]
    dos_pilares = [x.ponto(q.s, q.u, q.v) for m in f.pilares for x in m.pecas for q in x.furos]
    da_viga = [x.ponto(q.s, q.u, q.v) for m in f.vigas for x in m.pecas for parte in x.partes for q in parte.furos]
    assert len(da_viga) == 14 * 12
    # no eixo do parafuso o furo do pilar está na espessura da chapa ou da mesa, até 40 mm adiante
    assert all(any(math.dist(a, b) <= 40 and abs(a[2] - b[2]) < 0.1 for b in dos_pilares) for a in da_viga)


def test_lista_fecha_com_a_soma_das_pecas(pronto):
    f = pronto[2]
    arruelas = 24 * (80 * 80 - math.pi * 27**2 / 4) * 9.5 * ACO
    assert f.peso == pytest.approx(sum(x.peso for m in f.marcas for x in m.pecas) + arruelas)
    # cada chapa soldada aparece na lista uma vez por peça
    soldadas = sum(len(getattr(x, "partes", ())) for m in f.marcas for x in m.pecas)
    assert sum(n for c, n in f.quantas.items() if c.prefixo != fb.ARRUELA) == soldadas == 6 * 9 + 14 * 2


# --- viga em viga -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("com_apoios", [False, True])
def test_viga_apoiada_em_viga_recorta_as_mesas(com_apoios):
    """Com os apoios marcados o sólido já para na alma da outra; sem eles vai até o eixo. A peça é a mesma."""
    p, e = _galpao(2)
    c = e.pavimentos[1]
    c.vigas.append(el.Viga(nome="V9", pontos=[(0.0, 2.5), (12.0, 2.5)], perfil="W 200 × 15,0", apoios=[v.id for v in c.vigas] if com_apoios else []))
    f = fb.fabricacao(e, p.criterios)
    x = next(x for m in f.vigas for x in m.pecas if x.nome == "V9")
    # da alma à alma: 12.000 − 4,3 − duas folgas de 10
    assert x.comprimento == pytest.approx(12000 - 4.3 - 20)
    # em cada ponta, 5,2 da mesa + 10 = 15,2 → 20 mm em cima e embaixo, até 10 mm além da mesa: 10 + (100 − 4,3)/2 da alma, menos a folga
    assert len(x.recortes) == 4
    for s0, s1, v0, v1 in x.recortes:
        assert (v1 - v0, s1 - s0) == pytest.approx((20.0, 95.7 / 2))
    # sobram 160 mm de alma: 40 + 75 + 40, dois parafusos por ponta; 9,5 + 4,3 + 29,5 = 43,3 → 1 3/4"
    assert len(x.furos) == 4 and f.parafusos[('3/4"', '1 3/4"', "ASTM A325")] == 4


def test_articulada_no_pilar_vai_com_chapa_simples():
    p, e = galpao()
    p.criterios.append(Criterio("metalicas_detalhe_ligacao", "Chapa simples na alma", "edifício", e.id))
    f = fb.fabricacao(e, p.criterios)
    assert {x.tipo for x in f.ligacoes} == {fb.SIMPLES}
    # 10 mm de folga em cada face da mesa
    assert next(x for m in f.vigas for x in m.pecas if x.nome == "V3").comprimento == pytest.approx(8000 - 317 - 20)


def test_pilar_maior_que_a_barra_ganha_emenda():
    p, e = galpao()
    p.criterios.append(Criterio("metalicas_detalhe_barra_maxima", 6000.0, "edifício", e.id))
    f = fb.fabricacao(e, p.criterios)
    pecas = [x for m in f.pilares for x in m.pecas if x.nome.startswith("P1 (")]
    # a emenda fica 500 mm acima do mezanino: o topo do bloco de baixo está em 4.500 e o de cima sobe os 2.500 que faltam
    assert sorted(b - a for a, b in (x.acabado for x in pecas)) == pytest.approx([2500.0, 4500.0 - 50.0], abs=50.1)
    assert sum(x.comprimento for x in pecas) == pytest.approx(7000 - 50 - 25 - 2 * 16)


@pytest.mark.parametrize("altura, esperado", [(290.0, (3, 75.0, 40.0)), (160.0, (2, 75.0, 40.0)), (60.0, (1, 75.0, None)), (20.0, (0, 75.0, 40.0))])
def test_linhas_que_cabem_na_alma(altura, esperado):
    n, passo, borda = fb.linhas_de_parafusos(altura, 75.0, 40.0, 19.05)
    assert (n, passo) == esperado[:2] and (esperado[2] is None or borda == esperado[2])


def test_tesoura_marca_uma_vez_as_iguais():
    p, e, *_ = _completo()
    f = fb.fabricacao(e, p.criterios)
    t, = f.trelicas
    assert t.quantidade == 4 and t.peca.peso == pytest.approx(sum(bm.massa(b) for _k, b in t.peca.barras))


# --- os desenhos ------------------------------------------------------------------------------------------------------
def test_documentos_e_avisos(desenhado):
    _p, e, r = desenhado
    nomes = {d.nome for d in e.documentos}
    assert {"Locação dos pilares", "Planta de montagem - Mezanino", "Planta da cobertura", "PL1", "VG1", "VG2", "VC1", "TR1", "CV1", "CV2",
            "Chapa B1", "Chapa TP1", "Lista de material"} <= nomes
    assert any("sem verificação da resistência" in a for a in r.avisos)
    assert not any("TQS" in str(t) for d in e.documentos for t in d.objetos)


def test_folhas_levam_tudo_e_sao_do_metalico(desenhado):
    p, e, _r = desenhado
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    assert not g.nao_couberam and len(g.novas) == 6
    assert g.novas[0].titulo == "Estrutura metálica - montagem"
    assert all(f.conteudo.startswith("Estrutura metálica") for f in g.novas)


def test_editado_a_mao_fica(desenhado):
    p, e, _r = desenhado
    d = next(d for d in e.documentos if d.nome == "VG1")
    antes = d.verificacao
    d.verificacao = vf.EDITADA
    e.pavimentos[1].vigas[0].perfil = "W 310 × 32,7"
    try:
        r = etapas.estrutura_metalica(p, e)
        novos = {x.id: x for x in r.diferenca.alterados}
        assert d.id not in {x.id for x in r.diferenca.apagados}
        assert d.id not in novos or novos[d.id].depois.objetos == d.objetos
        assert "VG1: editado ou verificado, não refeito" in r.avisos
    finally:
        d.verificacao = antes
        e.pavimentos[1].vigas[0].perfil = "W 310 × 38,7"


def test_so_o_edificio_metalico_tem_as_folhas(desenhado):
    """As categorias do concreto e do pré-moldado ficam como estavam."""
    p, e, _r = desenhado
    outro = copy.deepcopy(e)
    assert gf.METALICAS in [c[0] for c in gf.categorias_do_edificio(outro)]
    for tipo in (pm.MOLDADA_NO_LOCAL, pm.PRE_MOLDADA):
        outro.tipo_estrutura = tipo
        assert gf.METALICAS not in [c[0] for c in gf.categorias_do_edificio(outro)]


def test_documentos_iguais_a_cada_geracao(desenhado):
    p, e, _r = desenhado
    a, _ = md.documentos(e, p.criterios)
    b, _ = md.documentos(e, p.criterios)
    assert [(d.nome, len(d.objetos)) for d in a] == [(d.nome, len(d.objetos)) for d in b]
