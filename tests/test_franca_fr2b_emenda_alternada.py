"""FR.2b: emenda alternada dos pilares (procedimento França 9300, D-1160).

Regra, com as nossas palavras: no lance de pé-direito grande (≥ 6,50 m), com taxa na emenda acima de 8 % ou com folga
entre as barras emendadas menor que 5 cm, metade das barras (em zigue-zague no contorno) emenda mais acima, a
ℓ0 + g da emenda das outras; g = máx(20 cm; 0,2·ℓ0), para as duas emendas não contarem como «na mesma seção»
(NBR 6118:2023, 9.5.2.1: extremidades a menos de 0,2·ℓ0). Oráculo: contas à mão no próprio teste.
"""
from __future__ import annotations

import math

import pytest

from estructo.pilares import armacao as ar

PHI = 12.5
FRANCA = (6.50, 0.05, 0.08)      # pé-direito mínimo (m), folga mínima (m), taxa máxima na emenda


def _lances(meio=7.0):
    # Térreo 3,00 m; Tipo 1 com `meio` m; Cobertura 3,00 m; 20 × 40, 6 φ12,5 (2 × 3), estribo φ5 c/15
    z = [0.0, 3.0, 3.0 + meio, 6.0 + meio]
    nomes = ["Térreo", "Tipo 1", "Cobertura"]
    return [ar.LanceArmacao(n, z[k], z[k + 1], 0.20, 0.40, 6, PHI, 5.0, 0.15, arranjo=(2, 3))
            for k, n in enumerate(nomes)]


def _armar(lances=None, **kw):
    base = dict(fck=30.0, cobrimento=0.03, prolongamento_topo=0.50, fim_no_topo=True, traspasse_escritorio=True,
                estribos_traspasse=ar.TRASPASSE_CONSTANTE, emenda_alternada=FRANCA)
    base.update(kw)
    return ar.armar_pilar(lances or _lances(), **base)


def _longs(arm, nivel):
    return sorted((p.comprimento_cm, p.quantidade, getattr(p, "alternada", False),
                   p.medidas_cm[0] if getattr(p, "alternada", False) else 0)
                  for p in arm.posicoes if p.tipo in ("longitudinal", "arranque") and nivel in p.lances)


def test_lance_alto_alterna_a_emenda_do_pe():
    # à mão: ℓ0 = 40φ = 50 cm (fck 30, tabela do escritório, D-422); g = máx(20; 0,2·50 = 10) = 20 cm; D = 50 + 20 = 70
    # Térreo (300): A = 300 + 50 = 350 (3 barras); B sobe D a mais: 420 (3 barras)
    # Tipo 1 (700, emenda do pé alternada): A = 700 + 50 = 750; B começa 70 acima do nível: 750 − 70 = 680
    # Cobertura (300, emenda do pé comum): 300 − 3 (fim no topo) = 297, 6 barras
    arm = _armar()
    assert _longs(arm, "Térreo") == [(350, 3, False, 0), (420, 3, True, 0)]
    assert _longs(arm, "Tipo 1") == [(680, 3, True, 70), (750, 3, False, 0)]
    assert _longs(arm, "Cobertura") == [(297, 6, False, 0)]
    e = {x.nivel: x for x in arm.emendas}
    assert e["Tipo 1"].alternada_cm == 70 and e["Cobertura"].alternada_cm == 0


def test_pe_direito_baixo_nao_alterna():
    # com 6,00 m < 6,50 m, folga (eixos a (40 − 2·3,5 − 1,25)/2 = 15,875 cm; livre 15,875 − 2·1,25 = 13,4 cm ≥ 5) e
    # taxa (2·6·1,227/800 = 1,8 % ≤ 8 %): nenhuma emenda alterna; Térreo 300 + 50 = 350 (6 barras)
    arm = _armar(_lances(6.0))
    assert _longs(arm, "Térreo") == [(350, 6, False, 0)]
    assert all(x.alternada_cm == 0 for x in arm.emendas)


def test_desligada_nao_alterna():
    arm = _armar(emenda_alternada=None)
    assert _longs(arm, "Térreo") == [(350, 6, False, 0)]


def test_folga_pequena_alterna_lance_baixo():
    # 20 × 30 com 8 φ20 (2 × 4): eixos ao longo de h a (30 − 2·(3 + 0,5) − 2)/3 = 7 cm; livre na emenda 7 − 2·2 = 3 cm
    # < 5 cm: alterna mesmo com 3,00 m. ℓ0 = 40·2 = 80 cm; g = máx(20; 16) = 20; D = 100.
    # Térreo: A = 300 + 80 = 380 (4); B = 480 (4). Tipo 1 (300): A = 300 − 3 = 297 (último); B = 297 − 100 = 197
    lances = [ar.LanceArmacao(n, z0, z0 + 3.0, 0.20, 0.30, 8, 20.0, 5.0, 0.15, arranjo=(2, 4))
              for n, z0 in (("Térreo", 0.0), ("Tipo 1", 3.0))]
    arm = _armar(lances)
    assert _longs(arm, "Térreo") == [(380, 4, False, 0), (480, 4, True, 0)]
    assert _longs(arm, "Tipo 1") == [(197, 4, True, 100), (297, 4, False, 0)]


def test_arranque_junto_alterna_tambem():
    # arranque junto (gancho 20 + embutimento 60): A = 20 + 60 + 300 + 50 = 430; B = 430 + 70 = 500
    arm = _armar(embutimento_arranque=0.60, gancho_arranque_cm=20, arranque_junto=True)
    arr = sorted((p.comprimento_cm, p.quantidade, p.alternada) for p in arm.posicoes if p.tipo == "arranque")
    assert arr == [(430, 3, False), (500, 3, True)]


def test_estribos_no_traspasse_cobrem_as_duas_emendas():
    # «Mais estribos no traspasse»: a faixa adensada passa a cobrir ℓ0 + D = 50 + 70 = 120 cm no pé do Tipo 1
    com = _armar(estribos_traspasse=ar.TRASPASSE_MAIS_ESTRIBOS)
    sem = _armar(estribos_traspasse=ar.TRASPASSE_MAIS_ESTRIBOS, emenda_alternada=None)
    e_com = next(x for x in com.emendas if x.nivel == "Tipo 1")
    e_sem = next(x for x in sem.emendas if x.nivel == "Tipo 1")
    assert e_com.estribos == math.ceil(120 / e_com.s_emenda_cm - 1e-9) + 2
    assert e_sem.estribos == math.ceil(50 / e_sem.s_emenda_cm - 1e-9) + 2


def test_zigue_zague_no_contorno():
    # 2 × 3 = 6 barras: em volta do contorno, uma sim, uma não; cada face com barras dos dois grupos
    pts = [(-0.1, -0.2), (0.1, -0.2), (0.1, 0.0), (0.1, 0.2), (-0.1, 0.2), (-0.1, 0.0)]
    b = ar.grupo_alternado(pts)
    assert len(b) == 3
    for k in range(6):
        assert (k in b) != ((k + 1) % 6 in b)


@pytest.mark.parametrize("phi, g", [(12.5, 20), (25.0, 20), (32.0, 30)])
def test_afastamento_entre_as_emendas(phi, g):
    # 9.5.2.1: g ≥ 0,2·ℓ0, ℓ0 = 40φ: φ12,5 → 10 → 20; φ25 → 20 → 20; φ32 → 25,6 → 30 (de 5 em 5)
    assert ar.afastamento_emenda_alternada_cm(round(40 * phi / 10)) == g


def _dados(arm, lances):
    from estructo.aplicacoes.pilar_desenho import dados_da_aplicacao, de_dados
    d = dados_da_aplicacao("P1", lances, arm, [la.arranjo for la in lances], nivel_base="Fundação",
                           cobrimento=0.03, aco="CA-50", aco_estribo="CA-60", embutimento_arranque=None)
    return de_dados(d)


def test_dados_e_3d_com_as_barras_alternadas():
    from estructo.colisao import colocacao as co
    lances = _lances()
    arm = _armar(lances)
    dados = _dados(arm, lances)
    assert next(e for e in dados["armacao"].emendas if e.nivel == "Tipo 1").alternada_cm == 70
    longs = [b for b in co.barras_pilar(dados)[0] if b.papel == "longitudinal"]
    # à mão: no Tipo 1 (base 3,00 m) 3 barras nascem em 3,00 e 3 em 3,70 (D = 70 cm)
    pes = sorted(round(min(p[2] for p in b.pontos), 3) for b in longs if 2.9 < min(p[2] for p in b.pontos) < 4.0)
    assert pes == [3.0, 3.0, 3.0, 3.7, 3.7, 3.7]
    # e as do Térreo terminam em 3,50 (A) e 4,20 (B)
    fins = sorted(round(max(p[2] for p in b.pontos), 3) for b in longs if min(p[2] for p in b.pontos) < 0.1)
    assert fins == [3.5, 3.5, 3.5, 4.2, 4.2, 4.2]


def test_desenho_sem_sobreposicao_com_a_alternada():
    from estructo.aplicacoes import pilar_detalhe as pdt
    lances = _lances()
    arm = _armar(lances)
    docs = pdt.documentos("P1", lances, arm, nivel_base="Fundação", cobrimento=0.03,
                          arranjos=[la.arranjo for la in lances])
    assert docs
    for d in docs:
        assert pdt.sobreposicoes(d) == []


def test_criterio_nos_pilares_do_modelo():
    from estructo.aplicacoes import pilares_do_modelo as pm
    assert pm.emenda_alternada(None) == (6.50, 0.05, 0.08)
    assert pm.emenda_alternada({"emenda_alternada": "Nunca"}) is None
