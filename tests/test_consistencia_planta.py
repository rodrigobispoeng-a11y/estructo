"""Pedidos de 10/11/2026 00h05 e 00h07: consistência da planta (C-01 a C-04). Oráculos à mão em geometria simples:
pilares 20 × 40 cm (padrão), centros a distâncias escolhidas; vigas em eixos conhecidos."""
import pytest

from estructo.modelo import comandos as cm
from estructo.modelo import consistencia_planta as cp
from estructo.modelo import elementos as el
from tests.test_elementos_fisicos import _erros, _modelo, _pav, _pilar


def test_pilares_encostados():
    e = _modelo()
    tipo = _pav(e, "Tipo")
    assert cp.pilares_encostados(e, tipo) == []
    # P1 em (0;0), 20 × 40: x de −0,10 a 0,10. P3 em (0,20;0): x de 0,10 a 0,30, encosta na face x = 0,10
    p3 = _pilar(e, "P3", "Fundação", "Tipo", 0.20, 0.0)
    assert cp.pilares_encostados(e, tipo) == [(e.pilares[0].id, p3.id)]
    p3.x = 0.2011                                               # 1,1 mm de folga: não encosta (tolerância 1 mm)
    assert cp.pilares_encostados(e, tipo) == []
    p3.x = 0.15                                                 # sobreposto
    assert any("C-01" in x.mensagem for x in _erros(e))


def test_vigas_no_mesmo_alinhamento():
    # V1 (0;0)-(6;0); V3 (5;0)-(8;0) colinear com 1 m em comum; V4 (6;0)-(9;0) só encosta na ponta (vale)
    assert cp.sobreposicao_colinear((0, 0), (6, 0), (5, 0), (8, 0)) == pytest.approx(1.0)
    assert cp.sobreposicao_colinear((0, 0), (6, 0), (6, 0), (9, 0)) == pytest.approx(0.0)
    assert cp.sobreposicao_colinear((0, 0), (6, 0), (5, 0.01), (8, 0.01)) == 0.0    # paralela a 1 cm: outro eixo
    e = _modelo()
    tipo = _pav(e, "Tipo")
    v3 = el.Viga("V3", pontos=[(5.0, 0.0), (8.0, 0.0)])
    tipo.vigas.append(v3)
    assert cp.vigas_sobrepostas(tipo) == [(tipo.vigas[0].id, v3.id)]
    assert any("C-02" in x.mensagem for x in _erros(e))


def test_viga_solta_e_balanco():
    e = _modelo()
    tipo = _pav(e, "Tipo")
    solta = el.Viga("V5", pontos=[(10.0, 10.0), (12.0, 10.0)])
    balanco = el.Viga("V6", pontos=[(6.0, 0.0), (6.0, -2.0)])     # uma ponta no P2 (6;0): balanço vale
    secundaria = el.Viga("V7", pontos=[(1.0, 0.0), (1.0, -3.0)])  # ponta no eixo da V1: apoiada em viga
    tipo.vigas += [solta, balanco, secundaria]
    assert cp.vigas_soltas(e, tipo) == [solta.id]
    assert any("C-04" in x.mensagem and "V5" in x.mensagem for x in _erros(e))


def test_laje_sem_apoio():
    e = _modelo()
    tipo = _pav(e, "Tipo")
    assert cp.lajes_sem_apoio(e, tipo) == []                    # L1: V1 no contorno
    solta = el.Laje("L2", contorno=[(20.0, 20.0), (24.0, 20.0), (24.0, 23.0), (20.0, 23.0)])
    tipo.lajes.append(solta)
    assert cp.lajes_sem_apoio(e, tipo) == [solta.id]
    _pilar(e, "P9", "Fundação", "Tipo", 22.0, 21.5)              # laje lisa: pilar dentro dela apoia
    assert cp.lajes_sem_apoio(e, tipo) == []


def test_comando_que_cria_a_inconsistencia_e_recusado():
    """C-02 (vigas no mesmo alinhamento) recusa o comando: V3 de (5;0) a (8;0) tem 1 m em comum com a V1."""
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    h = cm.Historico(proj)
    tipo = _pav(e, "Tipo")
    with pytest.raises(cm.ComandoRecusado, match="C-02"):
        h.executar(cm.criar(e, el.Viga("V3", pontos=[(5.0, 0.0), (8.0, 0.0)]), tipo.id))
    assert len(tipo.vigas) == 2


def test_viga_solta_e_lancada_mas_fica_como_erro_grave():
    """Pedido de 10/11/2026 05h05: a V9 longe de pilares e vigas (de (10;10) a (12;10)) é lançada; o C-04 continua
    erro (ERRO, "erro grave") na validação, que é o que a consistência da planta e o processamento usam."""
    from estructo.modelo import ERRO, Obra, Projeto, adicionar_edificio, validar
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    h = cm.Historico(proj)
    tipo = _pav(e, "Tipo")
    v9 = el.Viga("V9", pontos=[(10.0, 10.0), (12.0, 10.0)])
    h.executar(cm.criar(e, v9, tipo.id))
    assert any(v.id == v9.id for v in tipo.vigas)
    erros = [p for p in validar(proj) if p.severidade == ERRO and p.chave == f"C-04:{tipo.id}:{v9.id}"]
    assert len(erros) == 1 and "erro grave" in erros[0].mensagem
    h.desfazer()
    assert all(v.id != v9.id for v in tipo.vigas)


def test_viga_com_pilar_no_meio_e_balanco_nas_duas_pontas():
    """Revisão M1 (10/11/2026): pilares em (40;40) e (46;40); a V90 de (38,5;40) a (47,5;40) passa por eles com 1,5 m
    de balanço em cada ponta: apoiada. A V91 cruza a V90 no meio sem pilar (grelha): apoiada. A V92 longe: solta."""
    e = _modelo()
    tipo = _pav(e, "Tipo")
    _pilar(e, "P40", "Fundação", "Tipo", 40.0, 40.0)
    _pilar(e, "P46", "Fundação", "Tipo", 46.0, 40.0)
    v90 = el.Viga("V90", pontos=[(38.5, 40.0), (47.5, 40.0)])
    v91 = el.Viga("V91", pontos=[(43.0, 38.0), (43.0, 42.0)])
    v92 = el.Viga("V92", pontos=[(60.0, 60.0), (62.0, 60.0)])
    tipo.vigas += [v90, v91, v92]
    assert cp.vigas_soltas(e, tipo) == [v92.id]


def test_laje_desenhada_pela_face_da_viga():
    """Revisão m2: a laje de (0; 0,10) a (6; 3) tem o lado de baixo na face superior da V1 (eixo y = 0, b = 20 cm na
    face a 10 cm): apoiada. Afastada 2 cm a mais (y = 0,12): sem apoio."""
    e = _modelo()
    tipo = _pav(e, "Tipo")
    tipo.vigas[0].b = 0.20
    laje = el.Laje("L9", contorno=[(10.0, 0.10), (16.0, 0.10), (16.0, 3.0), (10.0, 3.0)])
    tipo.vigas.append(el.Viga("V8", pontos=[(9.0, 0.0), (17.0, 0.0)], b=0.20))
    tipo.lajes.append(laje)
    assert laje.id not in cp.lajes_sem_apoio(e, tipo)
    laje.contorno = [(10.0, 0.12), (16.0, 0.12), (16.0, 3.0), (10.0, 3.0)]
    assert laje.id in cp.lajes_sem_apoio(e, tipo)


def test_renomear_com_erro_antigo_nao_e_recusado():
    """Revisão m1: projeto que já tem uma viga solta (salvo antes da regra) pode renomeá-la; a recusa compara os erros
    pela chave com os IDs, não pela mensagem com o nome."""
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    tipo = _pav(e, "Tipo")
    solta = el.Viga("V99", pontos=[(30.0, 30.0), (32.0, 30.0)])
    tipo.vigas.append(solta)
    h = cm.Historico(proj)
    h.executar(cm.alterar(e, solta.id, nome="V50"))
    assert solta.nome == "V50"
    with pytest.raises(cm.ComandoRecusado, match="C-02"):
        h.executar(cm.criar(e, el.Viga("V3", pontos=[(5.0, 0.0), (8.0, 0.0)]), tipo.id))


def test_viga_encostada_na_face_do_pilar_esta_apoiada():
    """Pedido do Eng. Rodrigo (10/11/2026 09h17): a viga que encosta na face do pilar está apoiada nele. P1 em (0; 0),
    20 × 40 cm: faces em x = ±0,10 e y = ±0,20. Viga de 20 cm com o eixo em y = 0,25 até x = −0,10: a faixa vai de
    y = 0,15 a 0,35 e encosta na face x = −0,10 entre y = 0,15 e 0,20 (eixo fora do pilar) → apoiada, símbolo no meio do
    contato (−0,10; 0,175). Com o eixo em y = 0,31 a faixa começa em 0,21: 1 cm acima do canto, não encosta."""
    from estructo import planta as pl
    e = _modelo()
    tipo = _pav(e, "Tipo")
    v = el.Viga("V8", pontos=[(-5.0, 0.25), (-0.10, 0.25)], b=0.20)
    tipo.vigas.append(v)
    assert v.id not in cp.vigas_soltas(e, tipo)
    assert cp.ponta_na_face(v, -1, cp._secoes(e, tipo)[e.pilares[0].id]) == pytest.approx((-0.10, 0.175))
    f, = [f for f in pl.figuras_da_planta(e, tipo.id, pl.VIZINHOS[0]) if f.elemento_id == v.id and f.camada == "ativo"]
    (tipo_apoio, ponto, _angulo), = f.apoios
    assert tipo_apoio == "pilar" and ponto == pytest.approx((-0.10, 0.175))
    v.pontos = [(-5.0, 0.31), (-0.10, 0.31)]
    assert v.id in cp.vigas_soltas(e, tipo)
    v.pontos = [(-5.0, 0.0), (-0.105, 0.0)]                      # eixo 5 mm antes da face: não encosta (tolerância 1 mm)
    assert v.id in cp.vigas_soltas(e, tipo)
