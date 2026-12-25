"""MET.9c: corrente inclinada junto à cumeeira e escora. Oráculos: equilíbrio do nó escrito à mão em cada teste e a treliça do último painel
resolvida pelos deslocamentos."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import barras as ba
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.modelo import perfis_metalicos as pf

BASE = bc.DadosBarra(perfil="Ze 200 × 65 × 20 × 2,00", aco="NBR 6650 CF-30", vao=6.0, travamentos=1, mesa_contida=True, inclinacao=10.0,
                     permanente=bc.Carga(), variavel=bc.Carga(q=0.6), peso_proprio=False, corrente_tercas=6, corrente_diametro=0.0127,
                     espacamento_tercas=1.5, escora="TC 42,20 × 2,00")
QX = 1.5 * 0.6 * math.sin(math.radians(10))


def _de(r, nome):
    return next(v for v in r.verificacoes if v.nome == nome)


def test_uma_linha_reparte_em_duas_diagonais():
    """R = 10·q·l/8 por terça (dois vãos de 3 m). O nó leva as 6 de baixo, a dele e a da cumeeira, que desce pela escora: 8·R em duas diagonais
    de 1,5 na água por 3,0 m na terça."""
    r = bc.calcular(BASE)
    reacao = 10 * QX * 3 / 8
    inclinada = _de(r, "Corrente inclinada")
    assert inclinada.solicitante == pytest.approx(8 * reacao / 2 * math.hypot(1.5, 3.0) / 1.5)
    assert inclinada.resistente == pytest.approx(_de(r, "Linha de corrente").resistente)
    assert _de(r, "Linha de corrente").solicitante == pytest.approx(6 * reacao)
    escora = _de(r, "Escora da cumeeira")
    assert escora.solicitante == pytest.approx(reacao)
    s = secao("TC 42,20 × 2,00")
    assert escora.resistente == pytest.approx(ba.compressao(s, aco("NBR 8261 C circular"), 1.5, 1.5).rd)
    assert _de(r, "Esbeltez da escora").solicitante == pytest.approx(1.5 / s.rmin)


def test_painel_da_cumeeira_como_trelica():
    """Nó no meio da 2ª terça, presa nos pórticos em x = ±3; diagonais até a cumeeira nos pórticos e escora no meio dela. A rigidez à flexão
    das terças no plano da água é nula aqui: só as barras seguram."""
    reacao = 1.0
    nos = {"n": (0.0, 0.0), "c": (0.0, 1.5), "e": (-3.0, 1.5), "d": (3.0, 1.5)}
    k, f = np.zeros((4, 4)), np.array([0.0, -(6 + 1) * reacao, 0.0, -reacao])         # n: 6 de baixo e a dele; c: a da cumeeira
    glib = {"n": 0, "c": 2}
    barras = [("n", "e"), ("n", "d"), ("n", "c"), ("c", "e"), ("c", "d")]
    vetores = []
    for a, b in barras:
        d = np.subtract(nos[b], nos[a])
        c = d / np.hypot(*d)
        vetores.append((a, b, c, np.hypot(*d)))
        for p, sp in ((a, 1), (b, -1)):
            for q, sq in ((a, 1), (b, -1)):
                if p in glib and q in glib:
                    k[glib[p]:glib[p] + 2, glib[q]:glib[q] + 2] += sp * sq * np.outer(c, c) / np.hypot(*d)
    u = np.linalg.solve(k, f)
    onde = {n: u[g:g + 2] for n, g in glib.items()} | {"e": np.zeros(2), "d": np.zeros(2)}
    n = {(a, b): float((onde[b] - onde[a]) @ c / comp) for a, b, c, comp in vetores}
    inclinada, escora = bc.forcas_na_cumeeira(BASE, reacao)
    assert inclinada == pytest.approx(n["n", "e"]) and escora == pytest.approx(-n["n", "c"])


def test_duas_linhas_tem_uma_diagonal_por_no():
    """Terços de 2 m: R = 11·q·l/10; cada nó tem uma diagonal até o pórtico mais perto, e a componente ao longo da terça vai ao pórtico."""
    r = bc.calcular(replace(BASE, travamentos=2))
    forca = 8 * 11 * QX * 2 / 10
    v = _de(r, "Corrente inclinada")
    assert v.solicitante == pytest.approx(forca * math.hypot(1.5, 2.0) / 1.5)
    assert {p.simbolo: p.valor for p in v.passos}["Componente ao longo da terça"] == pytest.approx(forca * 2.0 / 1.5)
    assert any("terça da cumeeira" in a for a in r.avisos)


def test_continua_usa_o_maior_trecho():
    r = bc.calcular(replace(BASE, esquema=bc.CONTINUA, numero_vaos=4, vao=5.0, vao_extremo=6.0, transpasses=(0.5,) * 3))
    por_terca = _de(r, "Linha de corrente").solicitante / 6
    assert _de(r, "Corrente inclinada").solicitante == pytest.approx(8 * por_terca / 2 * math.hypot(1.5, 3.0) / 1.5)


def test_escora_de_cantoneira_ligada_por_uma_aba():
    r = bc.calcular(replace(BASE, escora='L 1.1/2" × 1/8"'))
    s = secao('L 1.1/2" × 1/8"')
    assert _de(r, "Escora da cumeeira").resistente == pytest.approx(ba.compressao_por_uma_aba(s, aco("ASTM A36"), 1.5).rd)


def test_sem_pedir_nao_verifica_e_avisa():
    nomes = {"Corrente inclinada", "Escora da cumeeira", "Esbeltez da escora"}
    for troca in ({"espacamento_tercas": 0.0}, {"travamentos": 3}, {"corrente_tercas": 0}, {"esquema": bc.BALANCO}):
        r = bc.calcular(replace(BASE, **troca))
        assert not nomes & {v.nome for v in r.verificacoes}
    assert any("corrente inclinada" in a for a in bc.calcular(replace(BASE, espacamento_tercas=0.0)).avisos)
    assert any("três ou mais" in a for a in bc.calcular(replace(BASE, travamentos=3)).avisos)
    sem = bc.calcular(replace(BASE, escora=""))
    assert "Corrente inclinada" in {v.nome for v in sem.verificacoes} and any("escora" in a for a in sem.avisos)


def test_componente_ao_longo_da_terca_comprime_a_da_cumeeira():
    """Duas linhas, terça da cumeeira solta num dos pórticos: o topo das diagonais a puxa para dentro (compressão H), e os nós puxam a penúltima
    para fora (tração H)."""
    n = 8.0                                                                            # força no nó, com reação 1
    h = n * 2.0 / 1.5                                                                  # equilíbrio do nó: H = N·base/altura
    d = replace(BASE, travamentos=2)
    inclinada, _ = bc.forcas_na_cumeeira(d, 1.0)
    assert inclinada == pytest.approx(math.hypot(n, h))


def test_escora_esbelta_demais_reprova_sem_derrubar_a_conta():
    d = replace(BASE, escora='L 1" × 1/8"', espacamento_tercas=2.0)
    r = bc.calcular(d)
    assert not _de(r, "Escora da cumeeira").ok and "acima de 200" in _de(r, "Escora da cumeeira").modo and _de(r, bc.MX).ok


def test_mais_leve_nao_depende_da_escora_nem_da_corrente():
    d = replace(BASE, perfil="Ue 200 × 75 × 25 × 2,00")
    livre = bc.mais_leve(replace(d, corrente_tercas=0), [pf.UE_DOBRADO])
    ruim = bc.mais_leve(replace(d, escora='L 1" × 1/8"', espacamento_tercas=2.0), [pf.UE_DOBRADO])
    assert ruim.secao.nome == livre.secao.nome and not ruim.ok and "Escora da cumeeira" in {v.nome for v in ruim.verificacoes}
