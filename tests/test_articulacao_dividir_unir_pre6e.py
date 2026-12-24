"""PRE.6e (D-2836, D-2927): a articulação de trecho e o engaste parcial ficam no apoio físico ao dividir, unir e espelhar.

Oráculo à mão, pela geometria: V1 de 7 m sobre P1 (s = 0), P2 (s = 3) e P3 (s = 7). O trecho P1 a P2 termina no P2 («fim») e
o P2 a P3 começa nele («inicio»). Cortada em s = c, a segunda parte mede de c: P3 fica em 7 − c. Unir desfaz a conta.
Na grelha, a regra medida no TQS (D-2295): o momento da ponta com fator f é f vezes o elástico; com 0, zero.
"""
import copy
import math

import pytest

from estructo.modelo import articulacao_trecho as at
from estructo.modelo import comandos
from estructo.modelo import elementos as el
from estructo.modelo.comandos import ComandoRecusado


def _edificio(largura_p2=0.25):
    from test_grelha_pavimento import _pilar

    from estructo.modelo import Edificio, Pavimento, Projeto
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    for nome, x, b in (("P1", 0.0, 0.25), ("P2", 3.0, largura_p2), ("P3", 7.0, 0.25)):
        _pilar(ed, nome, x, 0.0, fund, fund, b=b, h=0.25)
    cob.vigas.append(el.Viga("V1", b=0.14, h=0.40, pontos=[(0.0, 0.0), (7.0, 0.0)]))
    return Projeto(edificios=[ed]), ed, cob, cob.vigas[0]


def _a(s, lado, flexao):
    return {"s": s, "lado": lado, "flexao": flexao}


def _dividir(ed, viga, corte, nome="V9"):
    pav = next(p for p in ed.pavimentos if any(v.id == viga.id for v in p.vigas))
    comandos.aplicar(ed, comandos.dividir_viga(ed, viga.id, corte, nome))
    return tuple(next(v for v in pav.vigas if v.nome == n) for n in (viga.nome, nome))


def _unir(ed, a, b):
    comandos.aplicar(ed, comandos.unir_vigas(ed, a.id, b.id))
    return next(v for p in ed.pavimentos for v in p.vigas if v.id in (a.id, b.id))


QUATRO = [_a(0.0, "inicio", 0.2), _a(3.0, "fim", 0.5), _a(3.0, "inicio", 0.0), _a(7.0, "fim", 0.3)]


def test_dividir_no_apoio_e_unir_de_volta():
    _p, ed, _c, v = _edificio()
    v.articulacoes = copy.deepcopy(QUATRO)
    v1, v9 = _dividir(ed, v, 3.0)
    assert v1.articulacoes == [_a(0.0, "inicio", 0.2), _a(3.0, "fim", 0.5)]
    assert v9.articulacoes == [_a(0.0, "inicio", 0.0), _a(4.0, "fim", 0.3)]
    assert _unir(ed, v1, v9).articulacoes == QUATRO


def test_dividir_no_vao_nao_repete_as_pontas():
    _p, ed, _c, v = _edificio()
    v.articulacoes = copy.deepcopy(QUATRO)
    v1, v9 = _dividir(ed, v, 5.0)
    assert v1.articulacoes == QUATRO[:3] and v9.articulacoes == [_a(2.0, "fim", 0.3)]
    assert _unir(ed, v1, v9).articulacoes == QUATRO


@pytest.mark.parametrize("corte, fim_da_v1, inicio_da_v9", [(2.7, 2.7, 0.3), (3.3, 3.0, 0.0)])
def test_corte_fora_do_centro_do_pilar_largo(corte, fim_da_v1, inicio_da_v9):
    """P2 de 1,00 m (s de 2,50 a 3,50): o corte dentro dele separa os dois lados do apoio.
    O centro (s = 3) fica na parte que o contém; na outra, a articulação vai para a ponta cortada."""
    _p, ed, _c, v = _edificio(1.0)
    v.articulacoes = copy.deepcopy(QUATRO)
    v1, v9 = _dividir(ed, v, corte)
    assert v1.articulacoes == [_a(0.0, "inicio", 0.2), _a(fim_da_v1, "fim", 0.5)]
    assert v9.articulacoes == [_a(inicio_da_v9, "inicio", 0.0), _a(pytest.approx(7.0 - corte), "fim", 0.3)]
    assert _unir(ed, v1, v9).articulacoes == QUATRO


def test_engaste_parcial_vai_com_a_ponta():
    _p, ed, _c, v = _edificio()
    v.fixidez_inicio, v.fixidez_fim = 0.5, 0.25
    v1, v9 = _dividir(ed, v, 3.0)
    assert (v1.fixidez_inicio, v1.fixidez_fim, v9.fixidez_inicio, v9.fixidez_fim) == (0.5, 0.0, 0.0, 0.25)
    junta = _unir(ed, v1, v9)
    assert (junta.fixidez_inicio, junta.fixidez_fim, junta.articulacoes) == (0.5, 0.25, [])


@pytest.mark.parametrize("invertida", [False, True])
@pytest.mark.parametrize("nomes", [("V1", "V2"), ("V2", "V1")])
def test_unir_em_qualquer_ordem_e_sentido(nomes, invertida):
    """Fica a de menor número, no sentido dela: com a V1 à direita e desenhada ao contrário, o eixo unido começa no P3."""
    _p, ed, cob, _v = _edificio()
    a = el.Viga(nomes[0], b=0.14, h=0.4, pontos=[(0.0, 0.0), (3.0, 0.0)], fixidez_inicio=0.6, fixidez_fim=0.5)
    b = el.Viga(nomes[1], b=0.14, h=0.4, pontos=[(3.0, 0.0), (7.0, 0.0)], fixidez_inicio=0.7,
                articulacoes=[{"s": 0.0, "lado": "inicio", "torcao": 0.0}, _a(4.0, "fim", 0.3)])
    if invertida:
        b = el.Viga(nomes[1], b=0.14, h=0.4, pontos=[(7.0, 0.0), (3.0, 0.0)], fixidez_fim=0.7,
                    articulacoes=[_a(0.0, "inicio", 0.3), {"s": 4.0, "lado": "fim", "torcao": 0.0}])
    cob.vigas[:] = [a, b]
    v = _unir(ed, a, b)
    if v.pontos[0][0] > 1.0:                        # eixo unido do P3 ao P1
        assert invertida and nomes == ("V2", "V1")
        assert v.articulacoes == [_a(0.0, "inicio", 0.3), {"s": 4.0, "lado": "fim", "flexao": 0.7, "torcao": 0.0}, _a(4.0, "inicio", 0.5)]
        assert (v.fixidez_inicio, v.fixidez_fim) == (0.0, 0.6)
    else:
        assert v.articulacoes == [_a(3.0, "fim", 0.5), {"s": 3.0, "lado": "inicio", "flexao": 0.7, "torcao": 0.0}, _a(7.0, "fim", 0.3)]
        assert (v.fixidez_inicio, v.fixidez_fim) == (0.6, 0.0)


def test_articulacao_vence_o_engaste_parcial_da_mesma_ponta():
    _p, ed, cob, _v = _edificio()
    a = el.Viga("V1", b=0.14, h=0.4, pontos=[(0.0, 0.0), (3.0, 0.0)], fixidez_fim=0.5, articulacoes=[_a(3.0, "fim", 0.0)])
    b = el.Viga("V2", b=0.14, h=0.4, pontos=[(3.0, 0.0), (7.0, 0.0)])
    cob.vigas[:] = [a, b]
    assert _unir(ed, a, b).articulacoes == [_a(3.0, "fim", 0.0)]


def test_unir_sem_apoio_no_encontro_nao_cria_articulacao_no_vao():
    _p, ed, cob, _v = _edificio()
    a = el.Viga("V1", b=0.14, h=0.4, pontos=[(0.0, 0.0), (5.0, 0.0)], fixidez_fim=0.5)
    b = el.Viga("V2", b=0.14, h=0.4, pontos=[(5.0, 0.0), (7.0, 0.0)])
    cob.vigas[:] = [a, b]
    v = _unir(ed, a, b)
    assert (v.articulacoes, v.fixidez_inicio, v.fixidez_fim) == ([], 0.0, 0.0)


def test_viga_em_u_que_cruza_duas_vezes_a_mesma_viga():
    """Eixo (0;0), (5;0), (5;3), (0;3), com a V2 em x = 2: cruza em s = 2 e em s = 5 + 3 + 3 = 11."""
    _p, ed, cob, v = _edificio()
    v.pontos = [(0.0, 0.0), (5.0, 0.0), (5.0, 3.0), (0.0, 3.0)]
    cob.vigas.append(el.Viga("V2", b=0.2, h=0.4, pontos=[(2.0, -1.0), (2.0, 4.0)]))
    v.articulacoes = [_a(2.0, "fim", 0.1), _a(2.0, "inicio", 0.2), _a(11.0, "fim", 0.3), _a(11.0, "inicio", 0.4)]
    v1, v9 = _dividir(ed, v, 2.05)                  # dentro da largura da V2 (1,90 a 2,10)
    assert v1.articulacoes == [_a(2.0, "fim", 0.1)]
    assert v9.articulacoes == [_a(0.0, "inicio", 0.2), _a(pytest.approx(8.95), "fim", 0.3), _a(pytest.approx(8.95), "inicio", 0.4)]


def test_viga_paralela_encostada_nao_e_apoio():
    _p, ed, cob, v = _edificio()
    cob.vigas.append(el.Viga("V2", b=0.14, h=0.4, pontos=[(1.0, 0.05), (6.0, 0.05)]))
    cob.vigas.append(el.Viga("V3", b=0.14, h=0.4, pontos=[(1.0, -0.05), (6.0, 0.05)]))     # quase paralela
    v.articulacoes = copy.deepcopy(QUATRO)
    v1, v9 = _dividir(ed, v, 4.5)
    assert v1.articulacoes == QUATRO[:3] and v9.articulacoes == [_a(2.5, "fim", 0.3)]


def test_corte_dentro_do_primeiro_pilar_leva_a_ponta():
    """Cortada a 5 cm do início, dentro do P1: a parte que tem o vão é a segunda, e a ligação com o P1 é dela."""
    _p, ed, _c, v = _edificio()
    v.articulacoes, v.fixidez_inicio = copy.deepcopy(QUATRO), 0.5
    v1, v9 = _dividir(ed, v, 0.05)
    assert (v1.articulacoes, v1.fixidez_inicio, v9.fixidez_inicio) == ([], 0.0, 0.5)
    assert v9.articulacoes[0] == _a(0.0, "inicio", 0.2) and len(v9.articulacoes) == 4


@pytest.mark.parametrize("campo, valor", [("articulacoes", [_a(3.0, "fim", 0.0)]), ("fixidez_inicio", 0.5), ("fixidez_fim", 0.5)])
def test_excecao_por_ocorrencia_recusa(campo, valor):
    _p, ed, _c, v = _edificio()
    v.excecoes = {"2": {campo: valor}}
    with pytest.raises(ComandoRecusado, match="articulação na ocorrência 2"):
        comandos.dividir_viga(ed, v.id, 3.0, "V9")


def test_espelhar_troca_o_engaste_parcial_tambem_nas_excecoes():
    _p, ed, cob, v = _edificio()
    v.fixidez_inicio, v.articulacoes = 0.5, [_a(3.0, "inicio", 0.0)]
    v.excecoes = {"2": {"fixidez_inicio": 0.8, "articulacoes": [_a(3.0, "fim", 0.4)], "engaste_fim": True}}
    comandos.aplicar(ed, comandos.espelhar(ed, [v.id], (0.0, 5.0), (1.0, 5.0), apagar_originais=True))
    (v,) = cob.vigas
    assert (v.fixidez_inicio, v.fixidez_fim, v.articulacoes) == (0.0, 0.5, [_a(4.0, "fim", 0.0)])
    assert v.excecoes == {"2": {"fixidez_fim": 0.8, "articulacoes": [_a(4.0, "inicio", 0.4)], "engaste_inicio": True}}


def test_apoios_da_viga_nao_mudam():
    _p, ed, cob, v = _edificio(1.0)
    cob.vigas.append(el.Viga("V2", b=0.2, h=0.4, pontos=[(5.0, -1.0), (5.0, 1.0)]))
    assert at.apoios_da_viga(ed, cob.id, v) == [0.0, 3.0, 5.0, 7.0]
    assert at.apoios_no_eixo(ed, cob.id, v.pontos, (v.id,))[1:3] == [(3.0, pytest.approx(2.5), pytest.approx(3.5)),
                                                                   (5.0, pytest.approx(4.9), pytest.approx(5.1))]


# --- grelha: pilar largo na direção da viga -------------------------------------------------------------------------

def _momentos_no_p2(largura, articulacoes):
    from estructo.analitico import cargas as cg
    from estructo.analitico import grelha
    from estructo.analitico.solver import snapshot as ss
    proj, ed, cob, v = _edificio(largura)
    v.articulacoes = articulacoes
    snap = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, cob.id, 1), cob.id, 1)
    assert snap.erros == []
    r = ss.resolver_snapshot(snap, snap.casos[0].id)
    vigas = [b for b in snap.barras if b.tipo == "grelha_viga"]
    antes = max((b for b in vigas if b.origem[0].intervalo[1] < 3.0), key=lambda b: b.origem[0].intervalo[1])
    depois = min((b for b in vigas if b.origem[0].intervalo[0] > 3.0), key=lambda b: b.origem[0].intervalo[0])
    return r.esforcos[antes.id][10], r.esforcos[depois.id][4]


@pytest.mark.parametrize("largura", [0.25, 0.30, 0.50, 1.0])
def test_grelha_fator_no_pilar_de_qualquer_largura(largura):
    el_antes, el_depois = _momentos_no_p2(largura, [])
    assert min(abs(el_antes), abs(el_depois)) > 1e-3
    _antes, m_depois = _momentos_no_p2(largura, [_a(3.0, "inicio", 0.5)])
    assert m_depois == pytest.approx(0.5 * el_depois, rel=1e-6)
    m_antes, m_depois = _momentos_no_p2(largura, [_a(3.0, "fim", 0.0), _a(3.0, "inicio", 0.0)])
    assert math.hypot(m_antes, m_depois) == pytest.approx(0.0, abs=1e-6)


def _momentos_das_pontas(proj, ed, cob, x=3.0):
    """Momento das pontas de viga que chegam ao pilar de centro x, na ordem do eixo X."""
    from estructo.analitico import cargas as cg
    from estructo.analitico import grelha
    from estructo.analitico.solver import snapshot as ss
    snap = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, cob.id, 1), cob.id, 1)
    assert snap.erros == []
    r, nos = ss.resolver_snapshot(snap, snap.casos[0].id), {n.id: n.x for n in snap.nos}
    vigas = [b for b in snap.barras if b.tipo == "grelha_viga"]
    antes = [b for b in vigas if max(nos[b.no_i], nos[b.no_j]) <= x + 0.02]
    depois = [b for b in vigas if min(nos[b.no_i], nos[b.no_j]) >= x - 0.02]
    chega = max(antes, key=lambda b: nos[b.no_j], default=None)
    sai = min(depois, key=lambda b: nos[b.no_i], default=None)
    return [r.esforcos[b.id][gl] for b, gl in ((chega, 10), (sai, 4)) if b is not None]


@pytest.mark.parametrize("largura, corte", [(1.0, 2.55), (1.0, 3.45), (0.6, 2.72), (0.25, 2.9), (0.25, 3.1), (0.25, 3.0)])
def test_grelha_da_viga_dividida_perto_da_face(largura, corte):
    """A parte que termina junto da face é prolongada até o fim do trecho rígido, e a articulação dela vai junto."""
    for f in (1.0, 0.0):
        proj, ed, cob, v = _edificio(largura)
        v.articulacoes = [_a(3.0, "fim", f), _a(3.0, "inicio", f)]
        _dividir(ed, v, corte)
        momentos = _momentos_das_pontas(proj, ed, cob)
        assert len(momentos) == 2
        assert (max(map(abs, momentos)) < 1e-6) if f == 0.0 else (min(map(abs, momentos)) > 1e-3)


@pytest.mark.parametrize("largura", [0.25, 0.6])
@pytest.mark.parametrize("no_fim", [True, False])
def test_grelha_da_viga_desenhada_ate_a_face(largura, no_fim):
    achados = {}
    for f in (1.0, 0.5, 0.0):
        proj, ed, cob, v = _edificio(largura)
        face = 3.0 - largura / 2 if no_fim else 3.0 + largura / 2
        v.pontos = [(0.0, 0.0), (face, 0.0)] if no_fim else [(face, 0.0), (7.0, 0.0)]
        v.articulacoes = [_a(face if no_fim else 0.0, "fim" if no_fim else "inicio", f)]
        (achados[f],) = _momentos_das_pontas(proj, ed, cob)
    assert abs(achados[1.0]) > 1e-3 and achados[0.0] == pytest.approx(0.0, abs=1e-6)
    assert achados[0.5] == pytest.approx(0.5 * achados[1.0], rel=1e-6)


def test_dados_da_ligacao_calculada_vao_com_a_ponta():
    """PRE.6c: o que a calculadora guardou na articulação acompanha a ponta; a Central confere se o fator ainda vale."""
    _p, ed, _c, v = _edificio()
    v.articulacoes = [{**_a(3.0, "inicio", 0.6), "ligacao_9062": {"n_dentro": 4}}]
    v1, v9 = _dividir(ed, v, 3.0)
    assert v1.articulacoes == [] and v9.articulacoes == [{**_a(0.0, "inicio", 0.6), "ligacao_9062": {"n_dentro": 4}}]
    assert _unir(ed, v1, v9).articulacoes == [{**_a(3.0, "inicio", 0.6), "ligacao_9062": {"n_dentro": 4}}]
