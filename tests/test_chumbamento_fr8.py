"""FR.8 (procedimento França 9406, D-1243): chumbamento químico de barras da viga em concreto existente.

Oráculo: a NBR 6118:2023 aplicada à mão, passo a passo, no próprio teste (9.3.2.1, 9.4.2.4, 9.4.2.5), com os números
escritos por extenso. A tabela do procedimento serve só de conferência (D-1061) e não entra no repositório.
"""
from __future__ import annotations

import pytest

from estructo.concreto import chumbamento as ch


def _caso(**kw) -> ch.DadosChumbamento:
    base = {"vk": 120.0, "bw": 0.25, "h": 0.50, "fck": 25.0, "phi": 16.0, "hef": 0.20, "phi_furo": 18.0}
    base.update(kw)
    return ch.DadosChumbamento(**base)


def test_oraculo_a_mao_c25_4_phi16():
    # C25, CA-50 nervurado (η1 = 2,25), boa aderência (η2 = 1), φ < 32 (η3 = 1):
    #   fct,m = 0,3·25^(2/3) = 0,3·8,5499 = 2,5650 MPa; fctk,inf = 0,7·2,5650 = 1,7955; fctd = 1,7955/1,4 = 1,2825
    #   fbd = 2,25·1,2825 = 2,8856 MPa
    # aderência no furo de 18 mm com hef = 200 mm: F = 2,8856·200·π·18 = 32 635 N = 32,64 kN
    # σs,d = 32 635 / (π·16²/4 = 201,06 mm²) = 162,32 MPa < fyd = 500/1,15 = 434,78 MPa
    # As,nec = 0,75·1,4·120 000 / 162,32 = 776,3 mm² = 7,763 cm² → 776,3/201,06 = 3,86 → 4 ø16
    # 4 barras em 2 colunas e 2 linhas, s = 10·16 = 160 mm
    # bw,mín = 2·(25 + 5) + 16 + 160 = 236 mm; h,mín = 236 mm
    # ℓb = (16/4)·(434,78/2,8856) = 602,7 mm (≥ 25φ = 400); ℓb,mín = máx(0,3·602,7 = 180,8; 160; 100) = 180,8 mm
    # capacidade: 4·201,06·162,32/(0,75·1,4) = 124 330 N
    r = ch.calcular(_caso())
    assert r.fbd == pytest.approx(2.8856, abs=2e-4)
    assert r.forca_barra == pytest.approx(32.64, abs=0.01)
    assert r.sigma_sd == pytest.approx(162.32, abs=0.02)
    assert not r.escoa
    assert r.vd == pytest.approx(168.0)
    assert r.as_nec == pytest.approx(7.763, abs=0.002)
    assert (r.n, r.colunas, r.linhas) == (4, 2, 2)
    assert r.descricao == "4 ø16"
    assert r.afastamento == pytest.approx(0.160)
    assert r.bw_min == pytest.approx(0.236) and r.h_min == pytest.approx(0.236)
    assert r.lb == pytest.approx(0.6027, abs=2e-4)
    assert r.lb_min == pytest.approx(0.1808, abs=2e-4)
    assert r.capacidade == pytest.approx(124.33, abs=0.02)
    assert r.as_ef == pytest.approx(8.042, abs=0.002)
    assert r.ok
    # barras centradas na seção: colunas a bw/2 ± s/2, linhas a h/2 ± s/2
    xs = sorted({round(x, 4) for x, _y in r.posicoes})
    ys = sorted({round(y, 4) for _x, y in r.posicoes})
    assert xs == [0.045, 0.205] and ys == [0.17, 0.33]
    assert any("deslocamento do CG" in a for a in r.avisos)


def test_aderencia_acima_de_fyd_limita_em_fyd():
    # C40: fct,m = 0,3·40^(2/3) = 0,3·11,696 = 3,5088; fctd = 0,7·3,5088/1,4 = 1,7544; fbd = 2,25·1,7544 = 3,9474 MPa
    # ø8, furo 10, hef 300: F = 3,9474·300·π·10 = 37 203 N; F/A = 37 203/50,27 = 740 MPa > fyd → σs,d = 434,78 MPa
    # As,nec = 0,75·1,4·10 000/434,78 = 24,15 mm² → 1 barra; mínimo 2
    r = ch.calcular(_caso(fck=40.0, phi=8.0, phi_furo=10.0, hef=0.30, vk=10.0))
    assert r.forca_barra == pytest.approx(37.20, abs=0.02)
    assert r.escoa
    assert r.sigma_sd == pytest.approx(434.78, abs=0.01)
    assert r.as_nec == pytest.approx(0.2415, abs=2e-4)
    assert r.n == 2 and r.linhas == 1
    assert any("escoa" in a for a in r.avisos)


def test_furo_padrao_phi_mais_2():
    assert ch.DadosChumbamento(phi=12.5).furo == 14.5
    assert ch.DadosChumbamento(phi=12.5, phi_furo=16.0).furo == 16.0


def test_nao_cabe_na_largura_e_embutimento_curto():
    # ø16 em bw = 20 cm: bw,mín = 23,6 cm; hef = 150 mm < ℓb,mín = 180,8 mm
    r = ch.calcular(_caso(bw=0.20, hef=0.15))
    assert not r.cabe_largura
    assert not r.embutimento_ok
    assert not r.ok
    assert any("bw ≥ 24 cm" in a for a in r.avisos)
    assert any("181 mm" in a for a in r.avisos)


def test_numero_impar_avisa_e_poe_a_ultima_no_meio():
    # Vk = 90 kN: As = 0,75·1,4·90 000/162,32 = 582,2 mm² → 2,90 → 3 ø16
    r = ch.calcular(_caso(vk=90.0))
    assert r.n == 3
    assert r.posicoes[-1][0] == pytest.approx(0.125)
    assert any("ímpar" in a for a in r.avisos)


def test_minimo_de_barras_e_fator():
    assert ch.calcular(_caso(vk=5.0, barras_minimas=4)).n == 4
    # k = 1,0 no lugar de 0,75 (mesmo σs,d = 162,32 MPa do oráculo):
    #   As,nec = 1,0·1,4·120 000/162,32 = 1035,0 mm² → 1035,0/201,06 = 5,15 → 6 ø16
    #   capacidade = 6·201,06·162,32/(1,0·1,4) = 139 867 N
    r = ch.calcular(_caso(fator=1.0))
    assert r.as_nec == pytest.approx(10.350, abs=0.002)
    assert r.n == 6 and r.linhas == 3
    assert r.capacidade == pytest.approx(139.87, abs=0.02)


def test_uma_barra_so():
    # Vk = 5 kN, mínimo 1: As = 0,75·1,4·5000/162,32 = 32,3 mm² → 1 ø16, uma coluna no meio da largura
    #   bw,mín = 2·(25 + 5) + 16 = 76 mm
    r = ch.calcular(_caso(vk=5.0, barras_minimas=1))
    assert (r.n, r.colunas, r.linhas) == (1, 1, 1)
    assert r.posicoes == ((0.125, 0.25),)
    assert r.bw_min == pytest.approx(0.076)


def test_ma_aderencia():
    # η2 = 0,7: fbd = 0,7·2,8856 = 2,0199 MPa; F = 0,7·32 635 = 22 845 N; σs,d = 22 845/201,06 = 113,62 MPa
    #   As = 0,75·1,4·120 000/113,62 = 1109,0 mm² → 5,52 → 6 ø16
    r = ch.calcular(_caso(boa_aderencia=False))
    assert r.fbd == pytest.approx(2.0199, abs=2e-4)
    assert r.sigma_sd == pytest.approx(113.62, abs=0.02)
    assert r.as_nec == pytest.approx(11.090, abs=0.002)
    assert r.n == 6


def test_ca60_entalhado_e_limite_da_bitola():
    # CA-60 entalhado (η1 = 1,4), ø10, furo 12, hef 150, C25, Vk 20 kN:
    #   fbd = 1,4·1,2825 = 1,7955 MPa; F = 1,7955·150·π·12 = 10 153 N; σs,d = 10 153/78,54 = 129,27 MPa
    #   As = 0,75·1,4·20 000/129,27 = 162,4 mm² → 2,07 → 3 ø10
    #   fyd = 600/1,15 = 521,74; ℓb = (10/4)·521,74/1,7955 = 726,5 mm; ℓb,mín = 217,9 mm > 150 → não atende
    r = ch.calcular(_caso(aco="CA-60", phi=10.0, phi_furo=12.0, hef=0.15, vk=20.0))
    assert r.fbd == pytest.approx(1.7955, abs=2e-4)
    assert r.sigma_sd == pytest.approx(129.27, abs=0.02)
    assert r.n == 3
    assert r.lb_min == pytest.approx(0.2179, abs=2e-4)
    assert not r.embutimento_ok
    with pytest.raises(ValueError, match="CA-60"):
        ch.calcular(_caso(aco="CA-60", phi=12.5))


def test_concreto_acima_de_c50():
    # C60 (8.2.5): fct,m = 2,12·ln[1 + 0,1·(60 + 8)] = 2,12·ln 7,8 = 4,3547; fctd = 0,7·4,3547/1,4 = 2,1774;
    #   fbd = 2,25·2,1774 = 4,8991 MPa; F = 4,8991·200·π·18 = 55 407 N; σs,d = 275,57 MPa
    #   As = 0,75·1,4·120 000/275,57 = 457,2 mm² → 2,27 → 3 ø16
    #   ℓb = 4·434,78/4,8991 = 355,0 mm < 25φ = 400 mm → ℓb = 400; ℓb,mín = máx(120; 160; 100) = 160 mm
    r = ch.calcular(_caso(fck=60.0))
    assert r.fbd == pytest.approx(4.8991, abs=2e-4)
    assert r.sigma_sd == pytest.approx(275.57, abs=0.02)
    assert r.n == 3
    assert r.lb == pytest.approx(0.400)
    assert r.lb_min == pytest.approx(0.160)


@pytest.mark.parametrize("campo,valor,msg", [
    ("vk", 0.0, "Vk"), ("bw", 0.0, "bw"), ("hef", 0.0, "hef"), ("phi_furo", 15.0, "furo"),
    ("barras_minimas", 0, "mínimo"), ("aco", "CA-70", "aço")])
def test_dados_invalidos(campo, valor, msg):
    with pytest.raises(ValueError, match=msg):
        ch.calcular(_caso(**{campo: valor}))


# --- tela (FR.8): botão do ribbon, figura viva e nota da limpeza em destaque -------------------------------------

def test_botao_abre_a_calculadora(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.ribbon import ETAPAS
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    itens = {it.id: it for e in ETAPAS for a in e.abas for g in a.grupos for it in g.itens}
    assert itens["calculadora.chumbamento"].icone == "chumbamento"
    assert j.registro.implementado("calculadora.chumbamento")
    j.registro.executar("calculadora.chumbamento")
    qtbot.waitUntil(lambda: j._calculadora_chumbamento.resultado is not None, timeout=60000)  # JA.6: calcula logo após abrir
    c = j._calculadora_chumbamento
    qtbot.addWidget(c)
    assert c.resultado is not None and c.resultado.ok
    assert "LIMPEZA DO FURO" in c.nota_limpeza.texto.text()


def test_tela_converte_unidades_e_figura_acompanha(qtbot):
    from estructo import unidades as un
    from estructo_ui.janelas.calculadora_chumbamento import CalculadoraChumbamento
    c = CalculadoraChumbamento()
    qtbot.addWidget(c)
    c.vk.setValue(un.de_interna(120.0, "forca", c.u_forca))
    c.bitola.setCurrentIndex(c.bitola.findData(16.0))
    c.hef.setValue(200)
    c.furo.setValue(18.0)
    c.bw.setValue(0.25)
    assert c.croqui.resultado is None                      # dados mudaram: a figura fica sem as barras antigas
    assert c.croqui.dados.phi == 16.0 and c.croqui.dados.hef == pytest.approx(0.20)
    assert c.calcular()
    assert c.resultado.descricao == "4 ø16"
    assert c.resultado.vd == pytest.approx(168.0, rel=1e-4)   # a mesma conta do oráculo (tf com 3 casas)
    assert c.croqui.resultado is c.resultado
    assert c.tabela.rowCount() == 6
    assert all(c.tabela.item(i, 4).text() == "Atende" for i in range(6))
    assert "4 ø16 chumbadas" in c.croqui.rodape()[-1][0]
    c.bw.setValue(0.20)
    c.calcular()
    assert c.tabela.item(3, 4).text() == "Não atende"
    assert c.estado.estado == "atualizado"


def test_figura_pinta_nos_dois_temas(qtbot):
    from PySide6.QtGui import QColor, QImage

    from estructo_ui import tema
    from estructo_ui.janelas.calculadora_chumbamento import CalculadoraChumbamento
    from estructo_ui.janelas.croqui_calculadora import CroquiChumbamento

    vazio = CroquiChumbamento()
    qtbot.addWidget(vazio)
    assert vazio.caixa() is None
    anterior = tema.tema_atual()
    try:
        for nome in ("claro", "escuro"):
            tema.definir_tema(nome)
            c = CalculadoraChumbamento()
            qtbot.addWidget(c)
            w = c.croqui
            w.resize(400, 320)
            img = QImage(w.size(), QImage.Format.Format_ARGB32)
            img.fill(QColor("white"))
            w.render(img)
            assert len({img.pixel(x, y) for x in range(0, 400, 3) for y in range(0, 320, 3)}) > 10
    finally:
        tema.definir_tema(anterior)
