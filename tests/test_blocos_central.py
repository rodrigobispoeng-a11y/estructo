"""Q.2b6: avisos dos blocos na Central (`fundacoes.blocos.central`) e cálculo completo sem tela (`calculo`).

Oráculos: cálculo à mão em cada teste (Nökkentved com estacas iguais e simétricas, conversão de unidades).
"""
import math

import pytest

from estructo import avisos as av
from estructo.fundacoes.blocos import calculo as cl
from estructo.fundacoes.blocos import central as ce
from estructo.fundacoes.blocos.cargas import CARACTERISTICA, ELU, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo

CANTOS = [(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)]
CONTORNO = ((-0.95, -0.95), (0.95, -0.95), (0.95, 0.95), (-0.95, 0.95))


def _bloco(h=0.80, estacas=CANTOS, adm=400.0, b=0.30, hp=0.30, contorno=CONTORNO):
    return Bloco("B", contorno, h, tuple(Estaca(f"E{i}", x, y, 0.40, adm_compressao=adm)
                                         for i, (x, y) in enumerate(estacas, 1)),
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(b, hp)),), embutimento=0.05)


def _comb(nome, finalidade, **esf):
    return Combinacao(nome, finalidade, (), Carregamento(nome, {"P1": Esforcos(**esf)}, com_peso_proprio=False), False)


def _avisos(r):
    return ce.avisos_de_bloco("B1 (Fundação)", "id-b1", "pav-f", (5.0, 2.0), r)


def _codigos(lista):
    return [a.codigo for a in lista]


def test_bloco_que_atende_nao_gera_aviso():
    """4 estacas iguais, pilar 50 × 50, N característico 1000 kN: 250 kN por estaca (1000/4, Nökkentved) contra 400 de
    admissível, taxa 250/400 = 0,625; ELU 1400 kN (1400/4 = 350 kN, a maior reação da envoltória) com h = 0,80 m (a
    treliça fecha, D-247) e tirante de φ 12,5 nos critérios. A ancoragem vem do `nos.verificar` (Q.5f, com oráculo
    próprio); aqui só se confere que o resultado dele chega à Central."""
    from dataclasses import replace

    from estructo.fundacoes.blocos.criterios import parametros
    combs = [_comb("C1", CARACTERISTICA, N=1000.0), _comb("U1", ELU, N=1400.0)]
    r = cl.calcular_bloco(_bloco(b=0.50, hp=0.50), combs, replace(parametros(), phi_tirante=12.5, gama_n=1.0))   # oráculo sem γn (D-704)
    assert r.erro_reacoes is None and len(r.combinacoes) == 1 and r.combinacoes[0].trelica is not None
    e1 = r.envoltoria.estaca("E1")
    assert (e1.r_max, e1.taxa) == pytest.approx((350.0, 0.625))
    assert _avisos(r) == []
    # com o φ 20 padrão a ancoragem não cabe: o resultado da verificação dos nós (Q.5f) vira erro na Central
    a = [x for x in _avisos(cl.calcular_bloco(_bloco(b=0.50, hp=0.50), combs)) if x.codigo == "BLO-06"]
    assert len(a) == 1 and a[0].gravidade == av.ERRO and "na combinação U1" in a[0].mensagem


def test_estaca_acima_da_admissivel_e_erro():
    """N característico 1100 kN: 1100/4 = 275 kN por estaca contra 250 → taxa 1,10, as quatro estacas; a mensagem
    leva a primeira e "e mais 3"."""
    r = cl.calcular_bloco(_bloco(adm=250.0), [_comb("C1", CARACTERISTICA, N=1100.0), _comb("U1", ELU, N=1540.0)])
    a = [x for x in _avisos(r) if x.codigo == "BLO-02"]
    assert len(a) == 1 and a[0].gravidade == av.ERRO
    assert "taxa 1,10 na combinação C1" in a[0].mensagem and "(e mais 3)" in a[0].mensagem
    assert a[0].mensagem.startswith("B1 (Fundação): estaca E")
    assert (a[0].elemento_id, a[0].origem, a[0].pavimento_id, a[0].ponto) == ("id-b1", av.FUNDACOES, "pav-f", (5.0, 2.0))


def test_trelica_sem_solucao_e_erro_com_o_motivo():
    """O bloco baixo da D-247 (pilar 20 × 80, Mx = 50 kN·m, h = 0,60 m) é recusado; vai à Central como erro."""
    r = cl.calcular_bloco(_bloco(h=0.60, b=0.20, hp=0.80), [_comb("U1", ELU, N=1000.0, Mx=50.0)])
    assert r.combinacoes[0].trelica is None and r.combinacoes[0].erro.startswith("bielas e tirantes: ")
    a = [x for x in _avisos(r) if x.codigo == "BLO-04"]
    assert len(a) == 1 and a[0].gravidade == av.ERRO
    assert "sem solução na combinação U1" in a[0].mensagem and "D-247" in a[0].mensagem


def test_momento_nao_absorvido_vai_ao_travamento_como_aviso():
    """2 estacas em x (±0,60), Mx = 30 kN·m em torno da linha das estacas: nenhuma estaca absorve, os 30 kN·m vão ao
    travamento (D-210). Na tela em tf·m: 30/9,80665 = 3,059 → "3,06 tf·m"."""
    from estructo import unidades as un
    un.definir_apresentacao()                       # apresentação padrão (tf·m), independente de outros testes
    duas = [(-0.6, 0.0), (0.6, 0.0)]
    contorno = ((-0.95, -0.35), (0.95, -0.35), (0.95, 0.35), (-0.95, 0.35))
    r = cl.calcular_bloco(_bloco(estacas=duas, contorno=contorno),
                          [_comb("C1", CARACTERISTICA, N=500.0, Mx=30.0), _comb("U1", ELU, N=700.0, Mx=30.0)])
    assert 30 / 9.80665 == pytest.approx(3.0591, abs=1e-4)
    a = [x for x in _avisos(r) if x.codigo == "BLO-09"]
    assert len(a) == 1 and a[0].gravidade == av.AVISO
    assert "3,06 tf·m na combinação U1" in a[0].mensagem
    # com o critério "recusar", a treliça é recusada (BLO-04) e não há aviso de travamento, nem a dica da D-247
    from dataclasses import replace

    from estructo.fundacoes.blocos.criterios import parametros
    r = cl.calcular_bloco(_bloco(estacas=duas, contorno=contorno), [_comb("U1", ELU, N=700.0, Mx=30.0)],
                          replace(parametros(), momento_nao_absorvido="recusar"))
    lista = _avisos(r)
    assert "BLO-09" not in _codigos(lista) and "BLO-04" in _codigos(lista)
    assert "D-247" not in next(a for a in lista if a.codigo == "BLO-04").mensagem


def test_erro_das_reacoes_e_bloco_sem_resultado():
    r = cl.ResultadoBloco(_bloco(), None, (), "estaqueamento sem solução")
    a = _avisos(r)
    assert _codigos(a) == ["BLO-01"] and a[0].gravidade == av.ERRO and "estaqueamento sem solução" in a[0].mensagem
    a = _avisos(None)
    assert _codigos(a) == ["BLO-11"] and a[0].gravidade == av.AVISO


def test_nenhum_aviso_dos_blocos_e_erro_grave():
    """Só a consistência do modelo bloqueia o processamento (regra de 13/11/2026)."""
    lista = (_avisos(None) + _avisos(cl.ResultadoBloco(_bloco(), None, (), "x"))
             + _avisos(cl.calcular_bloco(_bloco(h=0.60, b=0.20, hp=0.80), [_comb("U1", ELU, N=1000.0, Mx=50.0)])))
    assert lista and not av.bloqueia_processamento(lista)


def test_blocos_do_edificio_na_central():
    """Bloco lançado no modelo: o aviso leva o nome com a planta, o id do bloco (link), a planta e a origem do bloco
    (marcador). Sem resultado, BLO-11; a Central registra a lista pela origem "fundações"."""
    from estructo.fundacoes.blocos import arranjos as ar
    from estructo.modelo import blocos as bl
    from tests.test_bloco_q2b2 import _caso
    proj, ed, fund = _caso([(5.0, 2.0)])
    b = bl.bloco_sob_pilares(ed, fund.id, ["P1"], ar.CATALOGO[4][0], 0.5)
    fund.blocos.append(b)
    lista = ce.avisos_de_blocos(proj, ed, {})
    assert len(lista) == 1
    a = lista[0]
    assert (a.codigo, a.gravidade, a.elemento_id, a.pavimento_id, a.origem) == (
        "BLO-11", av.AVISO, b.id, fund.id, av.FUNDACOES)
    assert a.ponto == pytest.approx((5.0, 2.0)) and a.mensagem.startswith(f"{b.nome} (Fundação): ")
    c = av.Central()
    c.registrar(av.FUNDACOES, lista)
    assert c.contagem() == {av.ERRO_GRAVE: 0, av.ERRO: 0, av.AVISO: 1}
    # com o resultado do bloco calculado (contrato do modelo), o BLO-11 some
    contrato = bl.para_contrato(ed, fund.id, b)
    r = cl.calcular_bloco(contrato, [Combinacao("C1", CARACTERISTICA, (), Carregamento(
        "C1", {p.id: Esforcos(N=800.0) for p in contrato.pilares}, com_peso_proprio=False), False)])
    assert all(x.codigo != "BLO-11" for x in ce.avisos_de_blocos(proj, ed, {b.id: r}))
    assert math.isfinite(r.envoltoria.estaca("E1").r_max)


def test_estacas_sobrepostas_sao_erro_e_espacamento_curto_e_aviso():
    """D-242: estacas Ø 0,40 com eixos a ±0,20 → s = 0,40 m = 1,0·D ≤ D: sobrepostas, erro (BLO-12). Com eixos a
    ±0,40 → s = 0,80 m = 2,0·D < 3·D (critério padrão): aviso (BLO-13), o cálculo segue."""
    def caso(a):
        est = [(-a, -a), (a, -a), (a, a), (-a, a)]
        return _avisos(cl.calcular_bloco(_bloco(estacas=est, b=0.20, hp=0.20),
                                         [_comb("C1", CARACTERISTICA, N=400.0)]))
    lista = caso(0.20)
    a = next(x for x in lista if x.codigo == "BLO-12")
    assert a.gravidade == av.ERRO and "0,400 m, sem folga para o diâmetro 0,400 m" in a.mensagem
    lista = caso(0.40)
    assert "BLO-12" not in _codigos(lista)
    a = next(x for x in lista if x.codigo == "BLO-13")
    assert a.gravidade == av.AVISO and "2,00·D, abaixo de 3·D" in a.mensagem


def test_mensagem_preserva_itens_da_norma_e_nomes_dos_nos():
    """Só os números com unidade ganham vírgula; o item da norma e o nome do nó ficam como estão."""
    t = "região nodal P1.1–P1.5 tracionada (0.3 kN): verificar pela 21.2 (22.7.3); eixo a 0.400 m; 2.00·D; θ = 25.0°."
    assert ce._frase(t) == ("região nodal P1.1–P1.5 tracionada (0,3 kN): verificar pela 21.2 (22.7.3); eixo a 0,400 m; "
                            "2,00·D; θ = 25,0°")


def test_geometria_sai_mesmo_quando_as_reacoes_falham():
    est = [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)]
    b = _bloco(estacas=est, b=0.20, hp=0.20)
    from estructo.fundacoes.blocos import geotecnia as gt
    r = cl.ResultadoBloco(b, None, (), "estaqueamento sem solução", grupo=gt.efeito_grupo(b))
    assert _codigos(_avisos(r))[:2] == ["BLO-01", "BLO-12"]
