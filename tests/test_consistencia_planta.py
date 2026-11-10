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
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    h = cm.Historico(proj)
    tipo = _pav(e, "Tipo")
    with pytest.raises(cm.ComandoRecusado, match="C-04"):
        h.executar(cm.criar(e, el.Viga("V9", pontos=[(10.0, 10.0), (12.0, 10.0)]), tipo.id))
    assert len(tipo.vigas) == 2
