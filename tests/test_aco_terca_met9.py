"""MET.9: perfis formados a frio na barra carregada, terça com sucção e linhas de corrente. As resistências têm os oráculos em
test_aco_dobrados_met8.py; aqui, contas à mão da estática e de cada verificação nova, escritas em cada teste."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import dobrados as do
from estructo.aco.materiais import aco
from estructo.modelo import perfis_metalicos as pf

CF30 = "NBR 6650 CF-30"
ZE = "Ze 200 × 65 × 20 × 2,00"
TERCA = bc.DadosBarra(perfil=ZE, aco=CF30, vao=6.0, travamentos=1, mesa_contida=True, permanente=bc.Carga(q=0.2), variavel=bc.Carga(q=0.5),
                      vento=bc.Carga(q=-1.5), limite_flecha=180.0)


def _de(r, nome):
    return next(v for v in r.verificacoes if v.nome == nome)


def test_designacao_ida_e_volta():
    for nome in (ZE, "Z 150 × 50 × 3,00", "Cartola 100 × 80 × 25 × 2,65", "Ue 127 × 50 × 17 × 2,25"):
        s = do.pela_designacao(nome)
        assert s.nome == nome and do.designacao(s.forma, 1000 * s.h, 1000 * s.b, 1000 * s.enrijecedor, 1000 * s.tw) == nome
    for ruim in ("W 200 × 15", "Ze 200 × 65 × 2,00", "Ze 200 × 65 × 120 × 2,00", "Z 8 × 50 × 3", "Ze a × b × c × d", ""):
        with pytest.raises(ValueError):
            do.pela_designacao(ruim)


@pytest.mark.parametrize("nome", [ZE, "Z 150 × 50 × 3,00", "Cartola 100 × 80 × 25 × 2,65", "Ue 200 × 75 × 25 × 2,00", "U 150 × 60 × 3,00"])
def test_contorno_fecha_a_area_e_a_caixa(nome):
    s = do.pela_designacao(nome)
    c = do.contorno(s)
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, [*c[1:], c[0]], strict=True))) / 2
    assert area == pytest.approx(s.area, rel=2e-3)
    assert max(y for _, y in c) == pytest.approx(s.h / 2, rel=1e-3) and min(y for _, y in c) == pytest.approx(-s.h / 2, rel=1e-3)


def test_massa_do_sob_medida():
    """Desenvolvimento do Ze 200 × 65 × 20 × 2 com raio interno 2: 192 + 2·57 + 2·16 + 4·(π/2)·3 = 356,85 mm, vezes 2 mm × 7850."""
    assert bc.massa(do.pela_designacao(ZE)) == pytest.approx(356.85 * 2 * 7850e-6, rel=2e-3)
    nome = "Ue 200 × 75 × 25 × 2,65"
    assert bc.massa(bc.secao_da_barra(nome)) == pf.perfil(nome).massa


def test_succao_a_mao():
    """1,4·1,5 − 0,2 − pp, com q·L²/8, contra 0,65·Wef·fy/1,10 (Tabela F.1: altura até 216 mm)."""
    r = bc.calcular(replace(TERCA, succao_na_telha=True, travamentos=0))
    pp = bc.massa(r.secao) * bc.GRAVIDADE
    v = _de(r, bc.MX)
    assert v.solicitante == pytest.approx((1.4 * 1.5 - 0.2 - pp) * 36 / 8, rel=1e-3)
    wef = do.flexao_x(r.secao, aco(CF30), 0.0).passo("Wef")
    assert v.resistente == pytest.approx(0.65 * wef * 300 / 1.10 / 1000) and "Anexo F" in v.modo and v.item == "9.8.2"
    sem = _de(bc.calcular(replace(TERCA, travamentos=0)), bc.MX)
    assert sem.modo == "Flambagem lateral com torção (FLT)" and sem.resistente < v.resistente


def test_anexo_f_fora_das_condicoes_avisa_e_usa_a_flambagem_lateral():
    for d in (replace(TERCA, perfil="Ue 200 × 100 × 25 × 2,00"), replace(TERCA, esquema=bc.BIENGASTADA)):
        com, sem = bc.calcular(replace(d, succao_na_telha=True)), bc.calcular(d)
        assert any(a.startswith("Sucção sem o Anexo F") for a in com.avisos)
        assert _de(com, bc.MX).resistente == _de(sem, bc.MX).resistente


def test_linha_de_corrente_a_mao():
    """Telhado a 10°, uma corrente no meio: a reação do meio de dois vãos de 3 m é 10·q·l/8. Oito terças numa barra de 1/2"."""
    d = replace(TERCA, inclinacao=10.0, corrente_tercas=8, corrente_diametro=0.0127)
    r = bc.calcular(d)
    pp = bc.massa(r.secao) * bc.GRAVIDADE
    q = (1.25 * pp + 1.5 * 0.2 + 1.5 * 0.5) * math.sin(math.radians(10))
    v = _de(r, "Linha de corrente")
    assert v.solicitante == pytest.approx(8 * 10 * q * 3 / 8, rel=1e-6)
    ag = math.pi * 12.7 ** 2 / 4
    assert v.resistente == pytest.approx(min(ag * 250 / 1.10, 0.75 * ag * 400 / 1.35) / 1000)
    assert "Linha de corrente" not in {v.nome for v in bc.calcular(replace(d, corrente_tercas=0)).verificacoes}


def test_alma_no_apoio_e_sob_a_carga():
    d = replace(TERCA, vento=bc.Carga(), peso_proprio=False, permanente=bc.Carga(q=1.0), variavel=bc.Carga(p=2.0), posicao_p=2.0, apoio=0.05,
                apoio_p=0.05)
    r = bc.calcular(d)
    s, a = r.secao, aco(CF30)
    apoio, carga = _de(r, "Alma no apoio"), _de(r, "Alma sob a carga concentrada")
    assert apoio.solicitante == pytest.approx(1.5 * 1.0 * 3 + 1.5 * 2.0 * 4 / 6)
    assert apoio.resistente == pytest.approx(do.forca_concentrada(s, a, 0.05, interna=False).rd)
    assert carga.solicitante == pytest.approx(1.5 * 2.0) and carga.resistente == pytest.approx(do.forca_concentrada(s, a, 0.05, interna=True).rd)
    perto = _de(bc.calcular(replace(d, posicao_p=0.2)), "Alma sob a carga concentrada")
    assert perto.resistente == pytest.approx(min(do.forca_concentrada(s, a, 0.05, interna=False, duas_mesas=k).rd for k in (False, True)))
    z = _de(bc.calcular(replace(d, perfil="Z 150 × 50 × 3,00", posicao_p=0.15)), "Alma no apoio")          # aqui mandam as duas mesas
    assert z.resistente == pytest.approx(do.forca_concentrada(do.pela_designacao("Z 150 × 50 × 3,00"), a, 0.05, False, duas_mesas=True).rd)
    assert "Alma no apoio" not in {v.nome for v in bc.calcular(replace(d, apoio=0.0)).verificacoes}
    assert any("sob P" in t for t in bc.calcular(replace(d, apoio_p=0.0)).avisos)


@pytest.mark.parametrize("posicao, esquerda, direita", [(0.0, 3 + 3, 3), (6.0, 3, 3 + 3), (3.0, 4.5, 4.5)])
def test_carga_concentrada_sobre_o_apoio_entra_na_reacao(posicao, esquerda, direita):
    """q = 1 e P = 3 em 6 m, característicos."""
    d = replace(TERCA, vento=bc.Carga(), peso_proprio=False, permanente=bc.Carga(), variavel=bc.Carga(q=1.0, p=3.0), posicao_p=posicao, apoio=0.05)
    r = bc.calcular(d)
    assert r.reacoes[0][1][:2] == pytest.approx((esquerda, direita))
    assert _de(r, "Alma no apoio").solicitante == pytest.approx(1.5 * max(esquerda, direita))


def test_carga_sobre_o_travamento_vai_toda_para_a_corrente():
    d = replace(TERCA, vento=bc.Carga(), peso_proprio=False, permanente=bc.Carga(), variavel=bc.Carga(p=5.0), inclinacao=10.0, corrente_tercas=1)
    exata, ao_lado = (_de(bc.calcular(replace(d, posicao_p=x)), "Linha de corrente").solicitante for x in (3.0, 2.99))
    assert exata == pytest.approx(1.5 * 5 * math.sin(math.radians(10))) and ao_lado == pytest.approx(exata, rel=0.01)


def test_esbeltez_do_z_no_eixo_de_menor_inercia():
    d = bc.DadosBarra(perfil="Z 150 × 50 × 3,00", aco=CF30, vao=3.5, travamentos=0, permanente=bc.Carga(n=5.0), variavel=bc.Carga())
    r = bc.calcular(d)
    v = _de(r, "Esbeltez")
    assert v.solicitante == pytest.approx(3.5 / math.sqrt(r.secao.i2 / r.secao.area)) and v.modo == "eixo de menor inércia" and not v.ok
    assert _de(bc.calcular(replace(d, perfil="Ue 200 × 75 × 25 × 2,65")), "Esbeltez").modo == "eixo y"


def test_momento_com_cortante_leva_o_b1():
    d = replace(TERCA, vento=bc.Carga(), permanente=bc.Carga(), peso_proprio=False, variavel=bc.Carga(q=1.0, n=20.0), esquema=bc.BIENGASTADA)
    r = bc.calcular(d)
    b1 = 1 / (1 - 30 / (math.pi ** 2 * 2e8 * r.secao.ix / 36))
    assert _de(r, "Flexão com cortante").passos[0].valor * dict(
        do.flexao_x(r.secao, aco(CF30), 0.0).modos)["Início de escoamento da seção efetiva"] == pytest.approx(b1 * 1.5 * 36 / 12)


def test_succao_nao_esmaga_a_alma():
    r = bc.calcular(replace(TERCA, permanente=bc.Carga(), variavel=bc.Carga(), peso_proprio=False, apoio=0.05))
    assert "Alma no apoio" not in {v.nome for v in r.verificacoes}


def test_momento_com_cortante_no_engaste():
    """Biengastada: q·L²/12 e q·L/2 na mesma seção (9.8.4)."""
    d = replace(TERCA, esquema=bc.BIENGASTADA, variavel=bc.Carga(q=2.0), vento=bc.Carga(), permanente=bc.Carga(), peso_proprio=False)
    r = bc.calcular(d)
    s, a = r.secao, aco(CF30)
    m0 = dict(do.flexao_x(s, a, 0.0).modos)["Início de escoamento da seção efetiva"]
    v = _de(r, "Flexão com cortante")
    assert v.solicitante == pytest.approx((3.0 * 36 / 12 / m0) ** 2 + (3.0 * 3 / do.cortante_y(s, a).rd) ** 2) and v.item == "9.8.4"


def test_flecha_com_a_inercia_efetiva():
    d = replace(TERCA, vento=bc.Carga(), permanente=bc.Carga(), peso_proprio=False, variavel=bc.Carga(q=4.0))
    r = bc.calcular(d)
    ief = do.inercia_efetiva(r.secao, 4.0 * 36 / 8)
    assert ief < r.secao.ix
    assert _de(r, "Flecha").solicitante == pytest.approx(5 * 4.0 * 6 ** 4 / (384 * 2e8 * ief) * 1e3, rel=1e-3)


def test_cartola_distingue_o_lado_comprimido():
    d = replace(TERCA, perfil="Cartola 100 × 80 × 25 × 2,65", vento=bc.Carga(), permanente=bc.Carga(), peso_proprio=False, travamentos=2, mesa_contida=False)
    baixo, cima = (_de(bc.calcular(replace(d, variavel=bc.Carga(q=q))), bc.MX) for q in (0.5, -0.5))
    s, a = do.pela_designacao(d.perfil), aco(CF30)
    assert baixo.resistente == pytest.approx(do.flexao_x(s, a, 2.0, sinal=1).rd)
    assert cima.resistente == pytest.approx(do.flexao_x(s, a, 2.0, sinal=-1).rd) and cima.resistente != baixo.resistente


def test_mais_leve_igual_a_busca_sem_o_teto():
    """O teto sem faixas finitas só descarta quem já não passa: o escolhido atende e o teto nunca fica abaixo do valor completo."""
    r = bc.mais_leve(replace(TERCA, perfil="Ue 200 × 75 × 25 × 2,00"), [pf.UE_DOBRADO])
    assert r.ok
    mais_leves = [p for p in bc.perfis_da_familia(pf.UE_DOBRADO) if p.massa < r.secao.area * 7850 * 0.98]
    for p in mais_leves[-6:]:
        d = replace(TERCA, perfil=p.nome)
        completo = bc.calcular(d).critica.aproveitamento
        with do.limite_superior():
            assert bc.calcular(d).critica.aproveitamento <= completo + 1e-9
        assert completo > 1.0
