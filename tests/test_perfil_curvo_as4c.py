"""AS.4c: perfil curvo (calandrado). Os oráculos são contas fechadas de arco circular, refeitas no próprio teste."""
from __future__ import annotations

import copy
import math

import pytest

from estructo.aco import conferencia_modelo as cf
from estructo.cargas import somatorios as som
from estructo.modelo import Edificio, arcos
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import curvar_perfis as cp
from estructo.modelo import elementos as el
from estructo.modelo import nos_metalicos as nm
from tests.test_barras_no_portico_met20c2 import _barra, _da, _snap, ss
from tests.test_vistas_de_trabalho_met20c import HP, W, _galpao

ROT = {"articulada_inicio": True, "articulada_fim": True}


def _b(a=(0.0, 0.0, 0.0), b=(6.0, 0.0, 0.0), **k):
    return bm.BarraMetalica("B1", inicio=a, fim=b, perfil=k.pop("perfil", W), **k)


def _perto(p, q, tol=1e-9):
    return math.dist(p, q) <= tol


# --- a geometria ------------------------------------------------------------------------------------------------------
def test_triangulo_3_4_5():
    """Corda 6, flecha 1: R = (9 + 1)/2 = 5. O centro fica a 4 da corda: meio ângulo = asen(3/5), desenvolvimento 10·asen(0,6) = 6,4350."""
    b = _b(flecha=1.0)
    a = bm.arco(b)
    assert a.raio == pytest.approx(5.0) and _perto(a.centro, (3.0, 0.0, -4.0))
    assert bm.desenvolvimento(b) == pytest.approx(10 * math.asin(0.6)) == pytest.approx(6.4350, abs=1e-4)
    assert _perto(bm.ponto_em(b, 0.0), b.inicio) and _perto(bm.ponto_em(b, bm.desenvolvimento(b)), b.fim)
    assert _perto(bm.ponto_em(b, bm.desenvolvimento(b) / 2), (3.0, 0.0, 1.0))
    assert bm.abscissa_de(b, (3.0, 0.0, 0.2)) == pytest.approx(5 * math.asin(0.6))
    x, _larg, alt = bm.eixos_em(b, 0.0)                         # a tangente na ponta sobe com seno 3/5
    assert x == pytest.approx((0.8, 0.0, 0.6)) and alt == pytest.approx((-0.6, 0.0, 0.8))
    assert arcos.flecha_do_raio(6.0, 5.0) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        arcos.flecha_do_raio(6.0, 2.9)


@pytest.mark.parametrize("lado, meio", [(bm.ACIMA, (3, 0, 1)), (bm.ABAIXO, (3, 0, -1)), (bm.DIREITA, (3, -1, 0)), (bm.ESQUERDA, (3, 1, 0))])
def test_o_lado_da_curva(lado, meio):
    b = _b(flecha=1.0, curva_para=lado)
    assert _perto(bm.ponto_em(b, bm.desenvolvimento(b) / 2), meio)
    assert bm.na_altura_da_secao(b) == (lado in (bm.ACIMA, bm.ABAIXO))
    b.angulo = math.pi / 2                                      # o perfil deitado: a curva fica no lugar e muda de plano na seção
    assert _perto(bm.ponto_em(b, bm.desenvolvimento(b) / 2), meio) and bm.na_altura_da_secao(b) == (lado in (bm.DIREITA, bm.ESQUERDA))


def test_arco_do_perfil_e_concentrico():
    """Perfil encostado por cima da linha: o eixo dele fica a h/2, com raio 5 + 0,155; a ponta avança 0,10 m na linha, 0,10·5,155/5 no perfil."""
    b = _b(flecha=1.0, pos_altura=bm.ACIMA, ponta_fim=0.10)
    h = 0.310
    a = bm.arco_montado(b)
    assert _perto(a.centro, (3.0, 0.0, -4.0)) and a.raio == pytest.approx(5 + h / 2)
    assert bm.comprimento_montado(b) == pytest.approx((10 * math.asin(0.6) + 0.10) * (5 + h / 2) / 5)
    p, _q = bm.eixo_montado(b)
    assert _perto(p, (0.0 - 0.6 * h / 2, 0.0, 0.8 * h / 2))
    assert _perto(bm.deslocamento(b, 0.0), (-0.6 * h / 2, 0.0, 0.8 * h / 2))
    de_lado = _b(flecha=1.0, desloc_lateral=0.2)                # fora do plano da curva o raio não muda
    assert bm.arco_montado(de_lado).raio == pytest.approx(5.0) and _perto(bm.arco_montado(de_lado).centro, (3.0, -0.2, -4.0))


@pytest.mark.parametrize("fim", [(6.0, 2.0, 1.0), (0.0, 0.0, 6.0)])
@pytest.mark.parametrize("lado", bm.LADOS_DA_CURVA)
def test_espelhar_e_girar_levam_a_curva_junto(fim, lado):
    b = _b(b=fim, flecha=0.8, curva_para=lado, pos_plano=bm.DIREITA, desloc_altura=0.03)
    s = bm.desenvolvimento(b) * 0.3
    antes, eixo = bm.ponto_em(b, s), tuple(p + d for p, d in zip(bm.ponto_em(b, s), bm.deslocamento(b, 0.3)))
    c30, s30 = math.cos(0.5), math.sin(0.5)
    for f, espelho in ((lambda p: (4.0 - p[0], p[1]), True), (lambda p: (c30 * p[0] - s30 * p[1] + 1.0, s30 * p[0] + c30 * p[1]), False)):
        x = copy.deepcopy(b)
        bm.transformar_em_planta(x, f, espelho=espelho)
        assert _perto(bm.ponto_em(x, s), (*f(antes[:2]), antes[2]), 1e-7)
        assert _perto(tuple(p + d for p, d in zip(bm.ponto_em(x, s), bm.deslocamento(x, 0.3))), (*f(eixo[:2]), eixo[2]), 1e-7)


@pytest.mark.parametrize("muda, texto", [({"flecha": -1.0}, "inválida"), ({"flecha": 3.01}, "metade"), ({"flecha": 0.0005}, "1 mm"),
                                         ({"curva_para": "Frente"}, "lado"), ({"funcao": "Terça"}, "terça"), ({"so_tracao": True}, "tração"),
                                         ({"perfil": "IV 300/600 × 200 × 8 × 12,5"}, "D-3507"), ({"b": (0.4, 0.0, 0.0), "flecha": 0.2}, "raio")])
def test_o_que_nao_se_curva(muda, texto):
    p = bm.validar_barra(_b(**{"flecha": 1.0, **muda}), "b")
    assert any(texto in x.mensagem for x in p)
    assert not bm.validar_barra(_b(flecha=3.0), "b")


def test_a_barra_reta_fica_como_era():
    from estructo.modelo.pre_moldado import sem_dados_inativos
    b = _b()
    assert bm.arco(b) is None and bm.posicao_de(b) == () and bm.linha(b) == (b.inicio, b.fim) and bm.desenvolvimento(b) == 6.0
    from dataclasses import asdict
    limpo, = sem_dados_inativos({"barras_metalicas": [asdict(b)]})["barras_metalicas"]
    assert "flecha" not in limpo and "curva_para" not in limpo
    b.flecha = 1.0
    assert sem_dados_inativos({"barras_metalicas": [asdict(b)]})["barras_metalicas"][0]["flecha"] == 1.0 and bm.posicao_de(b)


def test_grava_e_abre(tmp_path):
    from estructo.modelo import arquivo_provisorio as persistencia
    p, e = _galpao()
    b = _barra(e, (0.0, 0.0, 4.0), (6.0, 0.0, 4.0), flecha=1.0, curva_para=bm.ABAIXO)
    persistencia.salvar(p, tmp_path / "a.estructo")
    x = persistencia.abrir(tmp_path / "a.estructo").edificios[0].barras_metalicas[-1]
    assert (x.flecha, x.curva_para) == (1.0, bm.ABAIXO) and _perto(bm.ponto_em(x, 1.0), bm.ponto_em(b, 1.0))


# --- o pórtico --------------------------------------------------------------------------------------------------------
def _semicirculo(**k):
    """Arco de 6 m de vão e 3 m de altura, rotulado no chão, com o topo travado fora do plano por uma barra que vai a um pilar."""
    p, e = _galpao()
    f, _m, c = e.pavimentos
    q = el.Pilar(nome="P7", x=23.0, y=5.0, nasce_pavimento_id=f.id, morre_pavimento_id=c.id)
    q.lances = [el.LancePilar(z.id, perfil=HP) for z in e.pavimentos[1:]]
    e.pilares.append(q)
    a = _barra(e, (20.0, 0.0, 0.0), (26.0, 0.0, 0.0), flecha=3.0, **ROT, **k)
    _barra(e, (23.0, 0.0, 3.0), (23.0, 5.0, 3.0), **ROT)
    return p, e, a


def _reacoes(s, caso, *pontos):
    r = ss.resolver_snapshot(s, caso)
    no = {(round(n.x, 3), round(n.y, 3), round(n.z, 3)): n.id for n in s.nos}
    return r, [r.reacoes[no[p]] for p in pontos]


def test_semicirculo_biarticulado_com_carga_no_topo():
    """Arco sem encurtamento axial: H = ∫M0·y ds/∫y² ds, com M0 = P·x/2 e y = R·sen φ, dá H = P/π (Timoshenko, arco de duas rótulas).
    Momento no topo: P·R/2 − H·R = P·R·(1/2 − 1/π)."""
    p, e, a = _semicirculo()
    e.nos_metalicos.append(nm.NoMetalico("N1", ponto=(23.0, 0.0, 3.0), cargas=[nm.CargaNoNo("Variável", fz=100.0)]))
    s = _snap(p, e)
    r, (esq, dir_) = _reacoes(s, "Variável", (20.0, 0.0, 0.0), (26.0, 0.0, 0.0))
    assert abs(esq[0]) == pytest.approx(100 / math.pi, rel=0.02) and esq[2] == pytest.approx(50.0, rel=1e-3)
    assert dir_[0] == pytest.approx(-esq[0], rel=1e-6)
    barras = _da(s, a.id)
    assert len(barras) == 36 and barras[-1].origem[0].intervalo[1] == pytest.approx(3 * math.pi)       # 180° em trechos de 5°
    topo = max(abs(r.esforcos[b.id][k]) for b in barras for k in (4, 10))
    assert topo == pytest.approx(100 * 3 * (0.5 - 1 / math.pi), rel=0.03)


def test_peso_e_carga_por_metro_vao_pelo_desenvolvimento():
    """Carga q por metro de arco no semicírculo biarticulado: V = q·π·R/2 e, com a mesma integral, H = q·R/2."""
    p, e, a = _semicirculo(carga_permanente=2.0)
    s = _snap(p, e)
    _r, (esq, dir_) = _reacoes(s, "Permanente", (20.0, 0.0, 0.0), (26.0, 0.0, 0.0))
    assert (esq[2], dir_[2]) == pytest.approx((2.0 * math.pi * 3 / 2,) * 2, rel=1e-3) and abs(esq[0]) == pytest.approx(2.0 * 3 / 2, rel=0.02)
    soma = sum(x.total for q in e.pavimentos for x in som.somar(p, e, q.id).parcelas if x.elemento_id == a.id and x.caso == "Permanente")
    assert soma == pytest.approx(2.0 * math.pi * 3)


def test_terca_apoiada_no_arco_parte_a_curva_no_ponto_dela():
    p, e = _galpao()
    vigas = [_barra(e, (x, 0.0, 7.0), (x, 5.0, 7.0), funcao="Viga de cobertura", flecha=0.6) for x in (0.0, 6.0, 12.0)]
    s0 = 1.1
    y, z = bm.ponto_em(vigas[0], s0)[1:]
    terca = _barra(e, (0.0, y, z), (12.0, y, z), funcao="Terça")                                  # contínua sobre a viga do meio
    s = _snap(p, e)
    trechos = _da(s, terca.id)
    assert len(trechos) == 2
    for v, no in zip(vigas, (trechos[0].no_i, trechos[0].no_j, trechos[1].no_j)):
        assert no in {n for b in _da(s, v.id) for n in (b.no_i, b.no_j)}
        assert any(b.origem[0].intervalo[1] == pytest.approx(s0, abs=1e-3) for b in _da(s, v.id))


def test_comando_curvar():
    p, e = _galpao()
    b, c = _barra(e, (0.0, 0.0, 4.0), (6.0, 0.0, 4.0)), _barra(e, (6.0, 0.0, 4.0), (6.0, 5.0, 4.0))
    hist = cm.Historico(p)
    hist.executar(cp.curvar(e, [b.id, c.id], raio=5.0, curva_para=bm.ABAIXO))
    b, c = e.barras_metalicas
    assert b.flecha == pytest.approx(1.0) and c.flecha == pytest.approx(5 - math.sqrt(25 - 6.25)) and b.curva_para == c.curva_para == bm.ABAIXO
    for k, texto in (({"flecha": 4.0}, "metade"), ({"raio": 2.0}, "raio é menor"), ({"flecha": 1.0, "raio": 5.0}, "não os dois"), ({"curva_para": "x"}, "lado")):
        with pytest.raises(cm.ComandoRecusado, match=texto):
            cp.curvar(e, [b.id], **k)
    with pytest.raises(cm.ComandoRecusado, match="sempre retos"):
        cp.curvar(e, [e.pilares[0].id], flecha=1.0)
    d = cp.curvar(e, [b.id], flecha=0.0)
    assert "Endireitar" in d.descricao
    hist.desfazer()
    assert not e.barras_metalicas[0].flecha


# --- a conferência do modelo (AS.1) ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("outra, iguais", [({}, False), ({"flecha": 1.0, "curva_para": bm.ABAIXO}, False), ({"flecha": 1.0}, True),
                                           ({"flecha": 1.0, "volta": True}, True)])
def test_conferencia_o_arco_e_a_corda_dele_nao_sao_a_mesma_peca(outra, iguais):
    """O tirante liga as pontas do arco: mesmas pontas e mesmo perfil, outro lugar. Lançado de trás para a frente, o arco é o mesmo."""
    e, outra = Edificio("Aço"), dict(outra)
    a, c = (0.0, 0.0, 6.0), (6.0, 0.0, 6.0)
    pontas = (c, a) if outra.pop("volta", False) else (a, c)
    e.barras_metalicas += [_b(a, c, flecha=1.0), _b(*pontas, **outra)]
    casos = cf.conferir(e)
    assert [c.tipo for c in casos if c.tipo in (cf.REPETIDA, cf.CHOQUE)] == ([cf.REPETIDA] if iguais else [])
    [encontro] = [c for c in casos if c.tipo == cf.SEM_LIGACAO]
    assert encontro.lugares == 2                                # só nas duas pontas, e não em cada trecho reto do arco


def test_conferencia_a_barra_que_cruza_o_meio_do_arco_se_choca():
    e = Edificio("Aço")
    e.barras_metalicas += [_b((0.0, 0.0, 6.0), (6.0, 0.0, 6.0), flecha=1.0), _b((3.0, -2.0, 7.0), (3.0, 2.0, 7.0))]
    [caso] = cf.conferir(e)
    assert caso.tipo == cf.CHOQUE and caso.ponto == pytest.approx((3.0, 0.0, 7.0), abs=0.02)


def test_conferencia_o_tubo_curvo_e_oco():
    """Pappus: V = A · R · 2θ, com R = 5 m, θ = asen(3/5) e A = π (114,3 − 6,3) · 6,3 = 2137,5 mm²."""
    e = Edificio("Aço")
    e.barras_metalicas.append(_b((0.0, 0.0, 6.0), (6.0, 0.0, 6.0), flecha=1.0, perfil="TC 114,30 × 6,30"))
    [corpo] = cf._Conferencia(e).corpos  # noqa: SLF001
    assert corpo.volume == pytest.approx(math.pi * 0.108 * 0.0063 * 10 * math.asin(0.6), rel=0.01)
    assert corpo.espessura == pytest.approx(6.3, rel=0.03)       # 2·V/A da parede, e não a do tubo cheio


def test_o_meio_do_arco_se_liga_ao_pilar_longe_da_corda():
    """A corda passa a 3 m do pilar P2 e o arco, de flecha 3 m, chega ao centro dele: o pilar se parte a 2 m, na altura da barra."""
    p, e = _galpao()
    pilar = e.pilares[1]
    x = _barra(e, (2.0, 3.0, 2.0), (10.0, 3.0, 2.0), flecha=3.0, curva_para=bm.DIREITA)
    s = _snap(p, e)
    do_pilar = {n for b in _da(s, pilar.id, "lance_pilar") for n in (b.no_i, b.no_j)}
    ligados = [n for n in s.nos if n.id in do_pilar and n.id in {q for b in _da(s, x.id) for q in (b.no_i, b.no_j)}]
    assert [(n.x, n.y, n.z) for n in ligados] == [pytest.approx((6.0, 0.0, 2.0))]
