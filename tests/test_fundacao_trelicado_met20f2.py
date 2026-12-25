"""MET.20f2: a sapata e o bloco sob o pilar treliçado metálico. Os banzos entram na fundação como um pilar só (D-3146).

Oráculos: o equilíbrio do pilar feito à mão (peso das barras pela massa do catálogo, carga do topo, força horizontal vezes a altura) contra
o que a fundação recebe no centro do pilar.
"""
import copy
import dataclasses
import math

import pytest

from estructo import planta as pl
from estructo.aco.secoes import secao
from estructo.analitico import combinacoes as ac
from estructo.aplicacao import catalogo as cat
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.fundacoes import planta_cargas as pc
from estructo.fundacoes.blocos import processamento as bp
from estructo.fundacoes.sapatas import processamento as sp
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import consistencia_planta as cp
from estructo.modelo import validar
from tests.test_pilar_trelicado_met20f import _galpao_trelicado, _mastro
from tests.test_vento_local_met21e import galpao


def _sapata(e, ids, lado=200.0):
    fund = e.pavimentos[0]
    cm.aplicar(e, cat.criar_sapata(e, fund.id, ids, b=lado, l=lado))
    fund.sapatas[-1].tensao_admissivel = 200.0
    return fund.sapatas[-1]


def _peso(barras):
    """kN: área da seção × 77 kN/m³ × comprimento."""
    return sum(secao(b.perfil).area * 77.0 * math.dist(b.inicio, b.fim) for b in barras)


def _acoes(p, e):
    port = pdm.portico_resolvido(p, e)
    return port, sp.acoes_do_portico(p, e, port)


def _excentrico(**valores):
    """O mastro com a viga do topo em balanço para fora do banzo 2: 30 kN/m em 1 m, com o centro a 0,80 m do eixo do pilar."""
    p, e = _mastro(**valores)
    b = e.barras_metalicas[-1]
    b.inicio, b.fim, b.carga_permanente = (0.3, 0.0, 8.0), (1.3, 0.0, 8.0), 30.0
    return p, e, b


# --- a reação -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("valores", [{}, {"banzos": "4"}, {"trelicado": cj.TRAVESSAS}])
def test_reacao_no_centro_a_mao(valores):
    """N = 30 kN + o peso das barras; M = (30 + peso da viga)·0,80 m; sem força horizontal não há cortante. Vale o mesmo com dois ou quatro
    banzos e com qualquer alma: a estática não depende dela."""
    p, e, viga = _excentrico(**valores)
    (q,) = cj.pilares_da_fundacao(e)
    _sapata(e, [q.id])
    port, a = _acoes(p, e)
    r = a.acoes["CAR1"][q.id]
    assert r.N == pytest.approx(30.0 + _peso(e.barras_metalicas), rel=2e-3)
    assert math.hypot(r.Mx, r.My) == pytest.approx((30.0 + _peso([viga])) * 0.80, rel=1e-3) and abs(r.Mx) < 1e-6
    assert max(abs(r.Vx), abs(r.Vy), abs(r.T)) < 1e-6
    assert ac.posicoes_das_bases(port[0])[q.id] == pytest.approx((q.x, q.y), abs=1e-6)
    # o momento comprime o lado da carga: a sapata recebe mais tensão em x > 0, com o sinal do pilar de concreto (My > 0)
    assert r.My > 0


def test_vento_no_galpao_equilibra_as_fundacoes():
    """O que as dez sapatas recebem de cada caso de vento é a resultante das forças aplicadas: força e momento em torno da origem."""
    p, e = _galpao_trelicado()
    ps = {q.id: q for q in cj.pilares_da_fundacao(e)}
    assert len(ps) == 10
    port = pdm.portico_resolvido(p, e)
    snap, resultados = port[0], port[1]
    pos = ac.posicoes_das_bases(snap)
    for caso in [c.id for c in snap.casos if c.id.startswith("Vento")]:
        comb = ac.CombinacaoAnalise(caso, "ELS", ((caso, 1.0),), "teste")
        rec = ac.acoes_na_fundacao(snap, resultados, [comb])[caso]
        assert set(rec) == set(ps)
        apoios = [(snap.no(n), v) for n, v in resultados[caso].reacoes.items()]
        fz = sum(v[2] for _n, v in apoios)
        mx = sum(v[3] + n.y * v[2] - n.z * v[1] for n, v in apoios)
        my = sum(v[4] + n.z * v[0] - n.x * v[2] for n, v in apoios)
        assert sum(r.N for r in rec.values()) == pytest.approx(fz, abs=1e-6)
        assert -sum(r.Vy for r in rec.values()) == pytest.approx(sum(v[1] for _n, v in apoios), abs=1e-6)
        assert sum(-r.Mx + pos[i][1] * r.N for i, r in rec.items()) == pytest.approx(mx, abs=1e-6)
        assert sum(-r.My - pos[i][0] * r.N for i, r in rec.items()) == pytest.approx(my, abs=1e-6)


def _faixa(b, k):
    from estructo.modelo.perfis_metalicos import contorno, perfil
    vs = [q[k] for q in contorno(perfil(b.perfil))]
    return max(vs) - min(vs)


# --- a fundação -----------------------------------------------------------------------------------------------------
def test_sapata_e_bloco_calculam_e_o_aviso_some():
    p, e = _galpao_trelicado()
    ps = cj.pilares_da_fundacao(e)
    # W 150 com 0,60 m entre os eixos: o retângulo vai de face a face dos banzos
    b0 = cj.pilares_trelicados(e)[0][0].banzos[0]
    # b, o lado menor, em x; h, na direção do vão (y): ângulo 0 nos dois alinhamentos
    assert (ps[0].lances[0].b, ps[0].lances[0].h) == pytest.approx((_faixa(b0, 0), 0.60 + _faixa(b0, 1)), abs=1e-3)
    assert {q.angulo for q in ps} == {0.0}
    s = _sapata(e, [ps[0].id])
    assert s.origem == pytest.approx((ps[0].x, ps[0].y)) and s.pilares == [ps[0].id]
    fund = e.pavimentos[0]
    banzo = cj.pilares_trelicados(e)[0][1].banzos[1].id
    cm.aplicar(e, cat.criar_bloco(e, fund.id, [banzo]))                  # escolhendo só um banzo, é o pilar inteiro
    assert fund.blocos[0].pilares == [ps[1].id]
    assert not [x.mensagem for x in validar(p) if x.severidade == "erro" and "sobrescrita" not in x.mensagem]
    port, a = _acoes(p, e)
    (aviso,) = [d.mensagem for d in port[0].diagnosticos if d.codigo == "K2-BASE-DA-BARRA"]
    assert "PT1.1-" not in aviso and "PT1.2-" not in aviso and "PT1.3-BZ1" in aviso
    rs, rb = sp.processar(p, e, acoes=a), bp.processar(p, e, acoes=bp.acoes_do_portico(p, e, port))
    assert rs.sapatas[s.id].resultado is not None
    assert all(ps[0].id in c.esforcos for c in rs.sapatas[s.id].combinacoes)
    assert rb.blocos[fund.blocos[0].id].combinacoes
    linhas = {n for n, _f, _ps in pc.elementos(e, [q.id for q in ps])}
    assert {s.nome, fund.blocos[0].nome, "PT1.3", "PT2.5"} <= linhas


def test_bloco_do_pilar_de_aco_tracionado_detalha_com_aviso():
    """O vento levanta o pilar leve do galpão. No concreto o bloco pede as barras do pilar (Q.5d3); no aço não há barras: o detalhe sai, com o aviso."""
    p, e = _galpao_trelicado()
    fund = e.pavimentos[0]
    cm.aplicar(e, cat.criar_bloco(e, fund.id, [cj.pilares_da_fundacao(e)[0].id], estacas=4, diametro=40.0, espacamento=4.5))
    port = pdm.portico_resolvido(p, e)
    (item,) = bp.processar(p, e, acoes=bp.acoes_do_portico(p, e, port)).blocos.values()
    assert min(q.N for c in item.combinacoes for q in c.carregamento.esforcos.values()) < 0
    assert item.pilares_de_aco and item.erro_armacao is None and item.armacao is not None
    assert any("D-3146" in a for a in item.avisos)
    from estructo.fundacoes.blocos import armacao as ar
    from estructo.fundacoes.blocos.reacoes import ForaDoDominio
    with pytest.raises(ForaDoDominio, match="sem a armadura do pilar"):
        ar.necessidades(item.resultado)                                    # sem a marca do aço, a recusa do concreto continua


def test_mover_apagar_e_copiar_levam_a_fundacao():
    p, e, _v = _excentrico()
    (q,) = cj.pilares_da_fundacao(e)
    s = _sapata(e, [q.id])
    macro = e.conjuntos_metalicos[0]
    # a macro refeita com outra largura: a sapata segue ligada
    novo = copy.deepcopy(macro)
    novo.parametros["largura"] = 0.8
    cm.aplicar(e, cj.lancar(e, novo))
    assert e.pavimentos[0].sapatas[0].pilares == [q.id] == [x.id for x in cj.pilares_da_fundacao(e)]
    # copiar o pilar com a sapata dele
    ids = [b.id for b in e.barras_metalicas if b.id in set(macro.barras.values()) | set(e.conjuntos_metalicos[0].barras.values())]
    cm.aplicar(e, cm.copiar(e, [*ids, s.id], 10.0, 0.0))
    fund = e.pavimentos[0]
    assert len(e.conjuntos_metalicos) == 2 and len(fund.sapatas) == 2
    a, b = cj.pilares_da_fundacao(e)
    assert [x.pilares for x in fund.sapatas] == [[a.id], [b.id]] and b.x == pytest.approx(a.x + 10.0)
    # apagar o pilar solta a sapata, e o desfazer religa
    dif = cm.apagar(e, list(e.conjuntos_metalicos[1].barras.values()), propagar=True)
    cm.aplicar(e, dif)
    assert [x.pilares for x in fund.sapatas] == [[a.id], []]
    cm.reverter(e, dif)
    assert [x.pilares for x in e.pavimentos[0].sapatas] == [[a.id], [b.id]]


def test_menos_repeticoes_solta_a_sapata():
    _p, e = _galpao_trelicado()
    ps = cj.pilares_da_fundacao(e)
    _sapata(e, [ps[4].id])
    novo = copy.deepcopy(e.conjuntos_metalicos[0])
    novo.parametros["quantidade"] = 4
    dif = cj.lancar(e, novo)
    cm.aplicar(e, dif)
    assert e.pavimentos[0].sapatas[0].pilares == []
    cm.reverter(e, dif)
    assert e.pavimentos[0].sapatas[0].pilares == [ps[4].id]


# --- a planta e a consistência --------------------------------------------------------------------------------------
def test_figura_na_planta_e_viga_apoiada_no_banzo():
    p, e = _galpao_trelicado()
    fund = e.pavimentos[0]
    figuras = [f for f in pl.figuras_da_planta(e, fund.id) if f.titulo.startswith("PT")]
    assert len(figuras) == 10 and all(len(f.contornos) == 2 for f in figuras)
    assert figuras[0].elemento_id == cj.pilares_trelicados(e)[0][0].banzos[0].id
    cobertura = e.pavimentos[1]
    assert cobertura.vigas and cp.vigas_soltas(e, cobertura) == []
    e.conjuntos_metalicos.clear()
    assert cp.vigas_soltas(e, cobertura)                                  # sem os pilares treliçados, as mesmas vigas estão soltas


def test_grelha_do_pavimento_apoia_nos_banzos():
    """A V1 passa pelos cinco pilares treliçados e a V2 pelos outros cinco: a grelha monta, sem viga em mecanismo."""
    from estructo import execucao_global as eg
    p, e = _galpao_trelicado()
    r = eg.executar(p, e, ("grelhas", "vigas", "portico"), detalhar=False)
    assert r.vigas and not r.erros_vigas and not r.erros


def test_base_sem_molas_avisa():
    p, e, _v = _excentrico()
    _sapata(e, [cj.pilares_da_fundacao(e)[0].id])
    assert not any(d.codigo == "K2-BASE-SEM-MOLA" for d in _acoes(p, e)[0][0].diagnosticos)
    next(c for c in p.criterios if c.chave == "portico_molas_dos_blocos" and c.alvo == e.id).valor = 1.0
    assert any(d.codigo == "K2-BASE-SEM-MOLA" and "PT1" in d.mensagem for d in _acoes(p, e)[0][0].diagnosticos)


def test_edificio_sem_trelicado_fica_como_estava():
    _p, e = _galpao_trelicado()
    e.conjuntos_metalicos.clear()
    assert cj.pilares_da_fundacao(e) is e.pilares
    assert cp._secoes_dos_trelicados(e, e.pavimentos[0]) == ()


# --- o detalhe (Eng. Rodrigo, 25/12/2026: sem arranques e com a seção real, só sob pilar metálico) ------------------------
def test_arestas_a_vista_a_mao():
    """I de 100 × 200 (alma 6, mesa 10) com a altura em y. De frente para a mesa (corte x) só as duas pontas dela; de lado (corte y), as quatro
    linhas das mesas. A alma fica atrás, sem linha. Um segundo I atrás do primeiro não aparece na mesma projeção."""
    from estructo.aplicacoes import pilar_de_aco_desenho as pda
    x, y, a, t = 0.05, 0.10, 0.003, 0.010
    i = [(-x, -y), (x, -y), (x, -y + t), (a, -y + t), (a, y - t), (x, y - t), (x, y), (-x, y), (-x, y - t), (-a, y - t), (-a, -y + t), (-x, -y + t)]
    assert pda.em_vista([i], "x") == ([(-0.05, 0.05)], [-0.05, 0.05])
    assert pda.em_vista([i], "y") == ([(-0.10, 0.10)], [-0.10, -0.09, 0.09, 0.10])
    atras = [(u, v + 0.6) for u, v in i]
    assert pda.em_vista([i, atras], "x")[1] == [-0.05, 0.05]
    faixas, _us = pda.em_vista([i, atras], "y")
    assert [c for f in faixas for c in f] == pytest.approx([-0.1, 0.1, 0.5, 0.7])
    from estructo.modelo.perfis_metalicos import _circulo
    assert pda.em_vista([_circulo(0.05)], "x")[1] == pytest.approx([-0.05, 0.05], abs=1e-4)          # o tubo: só a silhueta


def _detalhes(e, ids, estacas, perfil=True):
    """Desenhos da sapata do 1º pilar e do bloco do 2º; `perfil=False`: o mesmo desenho sem saber que o pilar é de aço."""
    from estructo.aplicacoes import blocos_do_modelo as bdm
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import sapata as sa
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo.fundacoes.blocos import contrato as ct
    from estructo.modelo.blocos import para_contrato
    fund = e.pavimentos[0]
    cm.aplicar(e, cat.criar_sapata(e, fund.id, [ids[0]], b=260.0, l=360.0))
    cm.aplicar(e, cat.criar_bloco(e, fund.id, [ids[1]], estacas=estacas, diametro=40.0, espacamento=4.5, altura=75.0))
    d = dm.dados_da_sapata(e, fund.id, fund.sapatas[-1], sa.dados_iniciais())
    b = para_contrato(e, fund.id, fund.blocos[-1])
    assert sa.de_dict(sa.para_dict(d)) == d and ct.bloco_de_dict(ct.bloco_para_dict(b)) == b          # vai e volta no documento do detalhe
    if not perfil:
        d.perfis = {}
        b = dataclasses.replace(b, pilares=tuple(dataclasses.replace(q, perfis=()) for q in b.pilares))
    arm, documento = bdm._armar(b)
    return sd.documento(sa.detalhar(d)), documento(b, arm)


def _textos(doc):
    return " ".join(o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto")


def _pilar_na_planta(doc, nivel):
    return [o.anotacao.pontos for o in doc.objetos if o.nivel == nivel and o.anotacao is not None and o.anotacao.tipo == "Hachura"]


@pytest.mark.parametrize("trelicado, estacas", [(True, 2), (True, 4), (False, 1), (False, 3)])
def test_detalhe_com_a_secao_real_e_sem_arranques(trelicado, estacas):
    from estructo.aplicacoes import bloco_desenho as bd
    from estructo.aplicacoes import sapata_desenho as sd
    _p, e = _galpao_trelicado() if trelicado else galpao()
    ids = [q.id for q in cj.pilares_da_fundacao(e)]
    sapata, bloco = _detalhes(copy.deepcopy(e), ids, estacas)
    nome = next(x.perfil for x in e.barras_metalicas if x.funcao == "Banzo") if trelicado else e.pilares[0].lances[0].perfil
    for doc, nivel, arranque in ((sapata, sd.N_PILAR, sd.N_ARRANQUE), (bloco, bd.N_PILAR, bd.N_ARRANQUE)):
        assert "ARRANQUE" not in _textos(doc) and not [o for o in doc.objetos if o.nivel == arranque]
        secoes = _pilar_na_planta(doc, nivel)
        assert len(secoes) == (2 if trelicado else 1)
        for c in secoes:                                 # a área desenhada é a do perfil, com as curvas de concordância
            assert _area(c) / secao(nome).area == pytest.approx(1.0, abs=0.004)
    # o mesmo pilar sem o perfil segue o desenho do concreto: retângulo cheio e arranques
    sapata, bloco = _detalhes(copy.deepcopy(e), ids, estacas, perfil=False)
    assert _textos(sapata).count("PREVER ARRANQUES") == 2
    assert estacas in (1, 4) or [o for o in bloco.objetos if o.nivel == bd.N_ARRANQUE]           # nos de 1 e de 4 estacas o desenho já não os leva
    assert len(_pilar_na_planta(sapata, sd.N_PILAR)) == 1 and len(_pilar_na_planta(sapata, sd.N_PILAR)[0]) == 4


def _area(c):
    return abs(sum(a[0] * q[1] - q[0] * a[1] for a, q in zip(c, c[1:] + c[:1]))) / 2


# --- na tela --------------------------------------------------------------------------------------------------------
def test_sapata_pelo_clique_num_banzo_na_planta(qtbot):
    """Fundações › Sapata, um clique no pilar treliçado (qualquer banzo) e Enter: o pilar inteiro é escolhido e a sapata entra no centro dele."""
    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_vista_planta import _pixel
    p, e = _galpao_trelicado()
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(p)
    janela.definir_arranjo("Só planta")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    fund = e.pavimentos[0]
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(fund.id))
    planta.resize(900, 650)
    planta.enquadrar()
    (q, *_), _d = cj.pilares_trelicados(e)
    assert janela.lancar_sapata(lambda d: True)
    dentro = q.banzos[1].inicio
    ponto = _pixel(planta, dentro[0], dentro[1])
    planta.clique(ponto)
    if planta._caixa is not None:
        planta.soltar_caixa(ponto)
    assert set(janela._ids_do_modelo()) == q.ids
    planta.repetirPedido.emit()
    (s,) = fund.sapatas
    assert s.pilares == [q.id] and s.origem == pytest.approx(q.pe[:2])
