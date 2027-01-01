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
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import pre_moldado as pm
from tests.test_macros_metalicas_met20d import _completo, _galpao
from tools.bench.capturar_met21b import galpao as _com_contraventamento

ACO = 7850e-9        # kg/mm³


def galpao():
    """O galpão sem os contraventamentos: as chapas de nó deles, em `test_chapas_de_no_met22b`, dão outra marca aos pilares."""
    p, e = _com_contraventamento()
    e.barras_metalicas[:] = [b for b in e.barras_metalicas if b.funcao != "Contraventamento"]
    return p, e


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


def _caixas(f):
    """[(peça, caixa no edifício)] das chapas, almas e mesas de cada pilar e viga."""
    saida = []
    for m in (*f.pilares, *f.vigas):
        for x in m.pecas:
            p = pf.perfil(x.perfil)
            corpos = [c.caixa for c in x.partes]
            corpos += [(x.s0, x.s1, -p.tw / 2, p.tw / 2, -p.h / 2, p.h / 2)] if p.forma == "I" else []
            if not x.recortes and p.forma == "I":
                corpos += [(x.s0, x.s1, -p.b / 2, p.b / 2, *sorted((lado * p.h / 2, lado * (p.h / 2 - p.tf)))) for lado in (-1, 1)]
            for c in corpos:
                cantos = [x.ponto(s, u, v) for s in c[:2] for u in c[2:4] for v in c[4:]]
                saida.append(((m.marca, x.nome, x.origem[0]), [(min(q[k] for q in cantos), max(q[k] for q in cantos)) for k in range(3)]))
    return saida


def _cruzam(f):
    """Pares de peças diferentes que ocupam o mesmo lugar, com 1 mm de tolerância."""
    c = _caixas(f)
    return [(a[0][1], b[0][1]) for k, a in enumerate(c) for b in c[k + 1:] if a[0] != b[0]
            and all(p[0] < q[1] - 1 and q[0] < p[1] - 1 for p, q in zip(a[1], b[1]))]


# --- as peças ---------------------------------------------------------------------------------------------------------
def test_pilares_iguais_numa_marca_so(pronto):
    f = pronto[2]
    canto, meio = _marca(f, "PM.1"), _marca(f, "PM.2")
    assert [x.nome for x in canto.pecas] == ["P1", "P3", "P4", "P6"] and [x.nome for x in meio.pecas] == ["P2", "P5"]
    # do bloco ao topo são 7.000 mm; saem 50 de grout e 25 da chapa de base
    assert canto.peca.comprimento == meio.peca.comprimento == pytest.approx(7000 - 50 - 25)
    # um par de enrijecedores em cada mesa das vigas do mezanino e da cobertura; a chapa simples de uma viga por nível no canto e de duas no meio
    for m, chapas in ((canto, 2), (meio, 4)):
        assert sum(x.prefixo == fb.ENRIJECEDOR for x in m.peca.partes) == 8 and sum(x.prefixo == fb.DE_LIGACAO for x in m.peca.partes) == chapas
        assert len(m.peca.furos) == 2 * 6


def test_peso_do_pilar_com_as_chapas(pronto):
    x = _marca(pronto[2], "PM.1").peca
    base = 390 * 430 * 25 * ACO - 4 * math.pi * 27**2 / 4 * 25 * ACO
    enrijecedor = (79 * 290 - 2 * fb.CHANFRO**2 / 2) * 9.5 * ACO
    # da alma até 79,7 da mesa + 10 de folga + 40 + 40 de bordas; três furos a cada 75
    simples = (230 * (79.7 + 90) - 3 * math.pi * 21**2 / 4) * 9.5 * ACO
    # a massa do catálogo difere da nominal, de 52 kg/m, em até 0,2 %
    assert x.peso == pytest.approx(52.0 * 6.925 + base + 8 * enrijecedor + 2 * simples, rel=2e-3)


def test_comprimento_das_vigas_entre_os_apoios(pronto):
    f = pronto[2]
    # V3 a V5 chegam às mesas: 8.000 − 317 = 7.683 com as chapas, menos duas de 16 no perfil
    assert _marca(f, "VM.2").quantidade == 6 and _marca(f, "VM.2").peca.comprimento == pytest.approx(8000 - 317 - 32)
    # V1 e V2 chegam às almas, com a ponta 10 mm além das mesas do pilar: 6.000 − 167 − 20; quatro vãos em dois níveis
    assert _marca(f, "VM.1").quantidade == 8 and _marca(f, "VM.1").peca.comprimento == pytest.approx(6000 - 167 - 20)


def test_parafusos_contados_e_com_o_comprimento_da_pega(pronto):
    """3/4": porca, arruela e sobra somam 29,5 mm. Mesa: 16 + 13,2 + 29,5 = 58,7 → 2 1/2". Chapa simples: 9,5 + 5,8 + 29,5 = 44,8 → 2"."""
    f = pronto[2]
    c = {k[1]: n for k, n in f.parafusos.items() if k[0] == '3/4"' and n}
    assert c == {'2 1/2"': 6 * 2 * 6, '2"': 8 * 2 * 3}
    # chumbador de 25,4: 500 de embutimento + 180 até a ponta − 63,5 até o começo da curva + 159,6 de meia volta + 50,8 = 826,9 → 830
    assert f.parafusos[('1"', "830 mm", "ASTM A36")] == 6 * 4


def test_viga_na_alma_nao_passa_pelo_enrijecedor(pronto):
    """O enrijecedor da V3 fica na altura da mesa da V1: a chapa de topo não cabe, e o aviso diz que a ligação não transmite momento."""
    f = pronto[2]
    assert {x.tipo for x in f.ligacoes if x.onde == "alma"} == {fb.SIMPLES} and {x.tipo for x in f.ligacoes if x.onde == "mesa"} == {fb.TOPO}
    assert any("não transmite momento" in a and a.endswith("V1, V2.") for a in f.avisos)
    assert _cruzam(f) == []


def _so_na_alma(perfil_do_outro_lado=None):
    """O galpão sem as vigas que chegam às mesas e, se pedido, com outra viga do outro lado do P2 e do P5."""
    p, e = galpao()
    for pav in e.pavimentos[1:]:
        pav.vigas = pav.vigas[:2]
        for v in list(pav.vigas) if perfil_do_outro_lado else ():
            (a, y), (b, _y) = v.pontos
            v.pontos = [(a, y), (6.0, y)]
            pav.vigas.append(el.Viga(nome=v.nome + "a", pontos=[(6.0, y), (b, y)], perfil=perfil_do_outro_lado))
    return fb.fabricacao(e, p.criterios)


def test_vigas_iguais_dos_dois_lados_dividem_o_parafuso():
    """Alma: 16 + 7,6 + 29,5 = 53,1 → 2 1/4". Com viga dos dois lados: mais 16, 69,1 → 2 3/4", e o parafuso conta uma vez só."""
    f = _so_na_alma()
    c = {k[1]: n for k, n in f.parafusos.items() if k[0] == '3/4"' and n}
    assert c == {'2 1/4"': 4 * 2 * 6, '2 3/4"': 2 * 2 * 6} and _cruzam(f) == []
    # entre as almas: 6.000 − 7,6, menos duas chapas de 16
    assert _marca(f, "VM.1").peca.comprimento == pytest.approx(6000 - 7.6 - 32)


def test_vigas_diferentes_dos_dois_lados_nao_sobrepoem_furos():
    f = _so_na_alma("W 360 × 44,6")
    for m in f.pilares:
        for x in m.pecas:
            q = x.furos
            assert all(math.dist((a.s, a.v), (b.s, b.v)) >= 2.7 * 19.05 for k, a in enumerate(q) for b in q[k + 1:] if a.eixo == b.eixo)
    assert any("não transmite momento" in a for a in f.avisos) and _cruzam(f) == []


def test_cada_furo_da_viga_tem_o_seu_no_pilar():
    """A viga e o pilar fazem os furos no mesmo ponto do edifício: senão a peça não monta."""
    for f in (fb.fabricacao(*(lambda p, e: (e, p.criterios))(*galpao())), _so_na_alma()):
        def pontos(marcas):
            return [x.ponto(q.s, q.u, q.v) for m in marcas for x in m.pecas for q in (*x.furos, *(y for c in x.partes if c.prefixo != fb.BASE
                                                                                                for y in c.furos))]
        dos_pilares, das_vigas = pontos(f.pilares), pontos(f.vigas)
        assert das_vigas
        # no eixo do parafuso o outro furo está na espessura da chapa ou da mesa, até 40 mm adiante
        assert all(any(math.dist(a, b) <= 40 and abs(a[2] - b[2]) < 0.1 for b in dos_pilares) for a in das_vigas)


def test_lista_fecha_com_a_soma_das_pecas(pronto):
    f = pronto[2]
    arruelas = 24 * (80 * 80 - math.pi * 27**2 / 4) * 9.5 * ACO
    assert f.peso == pytest.approx(sum(x.peso for m in f.marcas for x in m.pecas) + arruelas)
    # cada chapa soldada aparece na lista uma vez por peça: base e enrijecedores, chapas de topo da VM.2 e chapas simples da VM.1
    soldadas = sum(len(getattr(x, "partes", ())) for m in f.marcas for x in m.pecas)
    assert sum(n for c, n in f.quantas.items() if c.prefixo != fb.ARRUELA) == soldadas == 6 * 9 + 6 * 2 + 8 * 2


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
    # o canto: 20 − 5,2 da mesa = 14,8 de alma, onde cabe um raio de 10
    for s0, s1, v0, v1, raio in x.recortes:
        assert (v1 - v0, s1 - s0, raio) == pytest.approx((20.0, 95.7 / 2, 10.0))
    # sobram 160 mm de alma: 40 + 75 + 40, dois parafusos por ponta; 9,5 + 4,3 + 29,5 = 43,3 → 1 3/4"
    assert len(x.furos) == 4 and f.parafusos[('3/4"', '1 3/4"', "ASTM A325")] == 4


def test_perfil_u_com_a_chapa_encostada_na_alma():
    """A alma do U fica num lado só: a chapa das duas pontas encosta nela, do mesmo lado da viga."""
    p, e = _galpao(2)
    c = e.pavimentos[1]
    c.vigas.append(el.Viga(nome="V9", pontos=[(0.0, 2.5), (12.0, 2.5)], perfil="U 200 × 50 × 3,00", apoios=[v.id for v in c.vigas]))
    f = fb.fabricacao(e, p.criterios)
    chapas = []
    for x in (x for m in f.vigas for x in m.pecas if x.nome != "V9"):
        for q in (q for q in x.partes if q.prefixo == fb.DE_LIGACAO):
            y = [x.ponto(s, u, v)[1] for s in q.caixa[:2] for u in q.caixa[2:4] for v in q.caixa[4:]]
            chapas.append((min(y), max(y)))
    # largura de 50 centrada em 2.500: a alma vai de 2.475 a 2.478, e a chapa de 9,5 segue por dentro
    assert len(chapas) == 2 and all(q == pytest.approx((2478.0, 2487.5)) for q in chapas)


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
    e.barras_metalicas[:] = [b for b in e.barras_metalicas if b.funcao != "Contraventamento"]
    f = fb.fabricacao(e, p.criterios)
    t, = f.trelicas
    # com as barras da alma cortadas na face dos banzos (MET.22b), pesa menos que de eixo a eixo
    assert t.quantidade == 4 and 0.9 < t.peca.peso / sum(bm.massa(b) for _k, b in t.peca.barras) < 1.0


# --- os desenhos ------------------------------------------------------------------------------------------------------
def test_documentos_e_avisos(desenhado):
    _p, e, r = desenhado
    nomes = {d.nome for d in e.documentos}
    assert {"Locação dos pilares", "Planta de montagem das vigas - Mezanino", "Perspectiva 1", "Simbologia dos furos", "Planta da cobertura", "PM.1", "PM.2", "VM.1", "VM.2", "VC.1", "TÇ.1",
            "Chapa b1", "Chapa tp1", "Lista de material"} <= nomes
    assert any("sem verificação da resistência" in a for a in r.avisos)
    assert not any("TQS" in str(t) for d in e.documentos for t in d.objetos)


def test_folhas_levam_tudo_e_sao_do_metalico(desenhado):
    p, e, _r = desenhado
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    assert not g.nao_couberam and len(g.novas) >= 8               # AS.2z3: um assunto por folha, oito aqui (test_folhas_por_assunto_as2z3)
    assert g.novas[0].titulo == "Estrutura metálica - perspectivas"
    assert all(f.conteudo.startswith("Estrutura metálica") for f in g.novas)


def test_editado_a_mao_fica(desenhado):
    p, e, _r = desenhado
    d = next(d for d in e.documentos if d.nome == "VM.1")
    antes = d.verificacao
    d.verificacao = vf.EDITADA
    e.pavimentos[1].vigas[0].perfil = "W 310 × 32,7"
    try:
        r = etapas.estrutura_metalica(p, e)
        novos = {x.id: x for x in r.diferenca.alterados}
        assert d.id not in {x.id for x in r.diferenca.apagados}
        assert d.id not in novos or novos[d.id].depois.objetos == d.objetos
        assert "VM.1: editado ou verificado, não refeito" in r.avisos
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


def test_perspectiva_com_a_pena_fina(desenhado):
    """As linhas das peças a 0,13 mm no papel; as dos outros desenhos continuam como estavam."""
    from estructo.desenho import saida_folha as sf
    docs = [d for d in desenhado[1].documentos if d.tipo == "estrutura_metalica"]
    p = next(d for d in docs if d.nome.startswith("Perspectiva"))
    usados = {o.nivel for o in p.objetos if o.primitiva is not None and o.nivel != md.N_TITULO}
    assert usados and all(sf.espessura_impressa_do_nivel(p, n.nome) == pytest.approx(0.13) for n in p.niveis if n.numero in usados)
    assert all(sf.espessura_impressa_do_nivel(d, n.nome) >= 0.2 for d in docs if not d.nome.startswith("Perspectiva") for n in d.niveis)
