"""MET.28e: cantoneiras soldadas na alma da viga e no apoio, na calculadora «Ligação metálica» e no «Importar ligações»."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_guardada as lgu
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacao_metalica_desenho as dsn
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import pecas_soldadas as ps

A572 = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
VIGA = lt.Barra("V1", se.secao_i(0.310, 0.165, 0.0058, 0.0097, 0.010), A572)
PILAR = lt.Barra("P1", se.secao_i(0.250, 0.254, 0.0086, 0.0142, 0.013), A572)
PERNA = 5.0


def _dados(casos, na_viga: bool, no_apoio: bool, h=250.0, zs=(-90, -30, 30, 90), **mais) -> lt.Parametros:
    return lt.Parametros(tipo=lt.CANTONEIRAS, viga=VIGA, pilar=PILAR, t_chapa=6.3, altura_chapa=h, largura_chapa=76.2, solda_alma=PERNA / math.sqrt(2),
                         furos=lt.Furacao(19.05, posicoes=[(45, z) for z in zs]), furos_mesa=lt.Furacao(19.05, posicoes=[(y, z) for z in zs for y in (-50, 50)]),
                         solda_na_viga=na_viga, solda_no_apoio=no_apoio, casos=casos, elemento=50, **mais)


def _calcular(p: lt.Parametros, monkeypatch=None) -> tuple[lm.ResultadoCaso, lm.Ligacao, dict]:
    """O caso, a ligação e, por cordão, as forças (n, 3) e as posições (n, 3) das estações, nos eixos da ligação: da cantoneira para a outra peça."""
    g, estacoes = lt.montar(p), {}
    if monkeypatch is not None:
        antes = lm._forcas_soldas

        def guardar(g, f, mapa):
            for s in g.soldas:
                est, t = mapa.soldas[s.nome], (s.b - s.a) / np.linalg.norm(s.b - s.a)
                n = s.a - g.peca(s.na).projetar(s.a)
                eixos = lm._base(n / np.linalg.norm(n), t)
                pos = np.cumsum([dl for _, dl, _ in est]) - est[0][1] / 2
                estacoes[s.nome] = np.array([f[m].sum(axis=0) * k for m, _, k in est]) @ eixos, s.a + pos[:, None] * t
            return antes(g, f, mapa)
        monkeypatch.setattr(lm, "_forcas_soldas", guardar)
    return lm.calcular(g, rigidez=False).casos[0], g, estacoes


def test_solda_no_apoio_leva_metade_do_cortante_em_cada_cantoneira(monkeypatch):
    """100 kN na face do pilar: um cordão na ponta de cada aba, com 50 kN na vertical, e a pior média de 62 mm não fica abaixo da uniforme, 50·62/250 = 12,4 kN."""
    c, g, f = _calcular(_dados({"A": (0, 0, -100, 0, 0, 0)}, False, True), monkeypatch)
    assert c.fator == 1.0 and set(c.soldas) == {"Aba no pilar, esq., ponta", "Aba no pilar, dir., ponta"} and len(g.parafusos) == 4
    for nome, (forca, _) in f.items():
        assert abs(forca[:, 2].sum()) == pytest.approx(50, rel=0.005) and c.soldas[nome].forca > 12.4


def test_solda_na_viga_equilibra_o_cortante_e_a_tracao(monkeypatch):
    """120 kN para baixo e 8 de tração na face do pilar, a meia altura da viga. Os três cordões de cada cantoneira dão a metade, 60 e 4 kN, e o momento deles
    no plano da alma em relação a esse ponto é nulo: Σ(z·fx − x·fz) = 0 (o contato só empurra para fora desse plano)."""
    c, g, f = _calcular(_dados({"A": (8, 0, -120, 0, 0, 0)}, True, False), monkeypatch)
    face = 125.0 / 1000
    assert c.fator == 1.0 and not any("V1 alma" in b.pecas for b in g.parafusos)
    for lado in ("esq.", "dir."):
        meus = {k: v for k, v in f.items() if k.startswith(f"Aba na viga, {lado}")}
        assert {k.rsplit(", ", 1)[1] for k in meus} == {"ponta", "em cima", "embaixo"}
        forca, pos = (np.concatenate([v[k] for v in meus.values()]) for k in (0, 1))
        sinal = np.sign(forca[:, 0].sum())
        assert sinal * forca.sum(axis=0)[[0, 2]] == pytest.approx([4, -60], rel=0.01)
        assert (pos[:, 2] * forca[:, 0] - (pos[:, 0] - face) * forca[:, 2]).sum() == pytest.approx(0, abs=60 * 0.001)


def test_solda_na_viga_nao_fica_abaixo_da_conta_elastica():
    """Cordão em C na alma, com 60 kN na face do pilar por cantoneira. Ponta de 250 mm e pernas de 66,2 (da ponta da viga, a 10 mm, à da aba, a 76,2).
    L = 382,4 mm; o centro fica a 2·66,2·33,1/382,4 = 11,46 mm da ponta, a 64,74 mm da face; M = 60·64,74 = 3884 kN·mm.
    Ix = 250³/12 + 2·66,2·125² = 3.370.833; Iy = 250·11,46² + 2·(66,2³/12 + 66,2·21,64²) = 143.187; Ip = 3.514.020 mm³.
    No canto (11,46; 125): fz = 60/382,4 + 3884·11,46/Ip = 0,1696; fx = 3884·125/Ip = 0,1382; f = 0,2187 kN/mm, com a aba rígida e só no plano dela. A
    calculadora soma o que a aba dobrada puxa para fora do plano, no canto junto da quina: dá mais, e não menos, até o dobro."""
    c, _, _ = _calcular(_dados({"A": (0, 0, -120, 0, 0, 0)}, True, False))
    pior = max(f.forca / f.trecho for f in c.soldas.values())
    assert c.fator == 1.0 and 0.2187 <= pior <= 2 * 0.2187


def test_cantoneira_soldada_no_apoio_para_na_charneira_da_quina():
    """Tração na viga: a aba do pilar abre presa só na ponta, que gira no cordão. Uma charneira por aba, junto da quina: N = 2·Mp·h/m. Mp = 6,3²/4·313,6
    = 3,112 kN·mm por mm; m, da ponta (76,2 mm) à face de fora da outra aba (6,3) ou ao meio dela (3,15): 69,9 a 73,05 mm. Com h = 130, no mínimo 11,1 kN.
    O cordão prende a face de baixo da aba, a t/2 do meio: a quina não anda para o lado, e a força H que a segura dá H·t/2 na ponta. Com n = H/Np, os momentos
    das duas pontas somam Mp·(1 − n²) + 2n·Mp, e na ponta 2n ≤ 1 − n², n ≤ 0,414: no máximo 1,657·Mp. Com 2/√3 da chapa larga, 1,657·1,155·11,6 = 22,2 kN.
    As mesmas abas parafusadas a 50 mm do eixo levam de 36,8 a 63 kN (`test_ligacao_mef`)."""
    c, _, _ = _calcular(_dados({"A": (40, 0, 0, 0, 0, 0)}, False, True, 130.0, (-30, 30)))
    assert "plástica" in c.parada and 11.1 < 40 * c.fator < 22.2


def test_perna_maxima_na_borda_da_aba():
    """NBR 8800, 6.2.6.2.2: borda de menos de 6,35 mm, perna até a espessura dela; daí para cima, até ela menos 1,5 mm."""
    def maxima(t, perna):
        p = replace(_dados({"A": (0, 0, -50, 0, 0, 0)}, True, True), t_chapa=t, solda_alma=perna / math.sqrt(2))
        v = {(x.elemento, x.conferencia.rd, x.conferencia.ok) for x in lm._disposicao(lt.montar(p)) if x.conferencia.titulo == "Perna máxima do filete"}
        assert len(v) == 8
        return {(round(rd, 2), ok) for _, rd, ok in v}
    assert maxima(6.3, 6.0) == {(6.3, True)}
    assert maxima(9.5, 8.0) == {(8.0, True)}
    assert maxima(9.5, 9.0) == {(8.0, False)}


def test_cantoneira_soldada_que_nao_monta_diz_o_motivo():
    casos = {"A": (0, 0, -50, 0, 0, 0)}
    estreito = lt.Barra("P1", se.secao_i(0.250, 0.160, 0.0086, 0.0142, 0.013), A572)            # 5,8/2 + 76,2 + 5 = 84,1 > 80
    with pytest.raises(lm.LigacaoInvalida, match="não cabe na mesa"):
        lt.montar(replace(_dados(casos, False, True), pilar=estreito))
    p = replace(_dados(casos, True, False), furos_mesa=lt.Furacao())
    with pytest.raises(lm.LigacaoInvalida, match="no apoio"):
        lt.montar(p)
    p = replace(_dados(casos, False, True), furos=lt.Furacao())
    with pytest.raises(lm.LigacaoInvalida, match="na alma da viga"):
        lt.montar(p)


def test_vigas_dos_dois_lados_com_cantoneiras_soldadas():
    larga = lt.Barra("P1", se.secao_i(0.400, 0.300, 0.0095, 0.016, 0.018), A572)
    p = lt.sugerir(lt.CANTONEIRAS, VIGA, larga, apoio=lt.ALMA)
    p.casos, p.solda_no_apoio = {"A": (0, 0, -50, 0, 0, 0)}, True
    outra = lt.Barra("V1", se.secao_i(0.250, 0.150, 0.0058, 0.0085, 0.010), A572)
    g = lt.montar(lt.sugerir_outra(p, outra))
    assert sum("no pilar" in s.de for s in g.soldas) == 4 and not any("P1 alma" in b.pecas for b in g.parafusos)
    lm.malhar(g)
    q = lt.sugerir_outra(p)
    q.outra.solda_no_apoio = False                          # como o tipo e o apoio, a opção é uma só para as duas vigas
    assert len(lt.montar(q).soldas) == 4


def test_a_opcao_se_guarda_no_projeto():
    p = replace(_dados({"A": (0, 0, -50, 0, 0, 0)}, True, False), viga=lgu.barra("V1", "W 310 × 38,7", "ASTM A572 Gr. 50"),
                pilar=lgu.barra("P1", "W 250 × 73,0", "ASTM A572 Gr. 50"))
    lida = lgu.ler(lgu.guardar(p))
    assert (lida.solda_na_viga, lida.solda_no_apoio) == (True, False)
    antiga = lgu.guardar(p)
    del antiga["solda_na_viga"], antiga["solda_no_apoio"]    # projeto gravado antes da opção
    assert not lgu.ler(antiga).solda_na_viga


# --- o ajuste, o detalhe e o 3D -----------------------------------------------------------------------------------------
W, HP, A = "W 310 × 38,7", "HP 250 × 62,0", "ASTM A572 Gr. 50"


def _do_catalogo(na_viga: bool, no_apoio: bool, **mudar) -> lt.Parametros:
    p = lt.sugerir(lt.CANTONEIRAS, lgu.barra("Viga", W, A), lgu.barra("Pilar", HP, A))
    return replace(p, solda_na_viga=na_viga, solda_no_apoio=no_apoio, casos={"ELU 1": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}, **mudar)


def test_o_ajuste_engrossa_a_aba_quando_a_perna_ja_e_a_maxima():
    """Aba de 6,3 mm: perna comercial até 6. Precisa de 8: a perna para em 6, e na rodada seguinte cresce a aba, para 8 mm, que aceita 6,5 (de novo 6)."""
    p = _do_catalogo(True, True, t_chapa=6.3, solda_alma=5 / math.sqrt(2))
    a = aj._Ajustador(p)
    g = lt.montar(p)
    s = next(s for s in g.soldas if s.nome == "Aba na viga, esq., ponta")
    assert a._perna("solda_alma", 8.0, s, g.peca(s.de), "teste", True) and a.p.solda_alma * math.sqrt(2) == pytest.approx(6.0)
    a.feitos = set()
    assert not a._perna("solda_alma", 8.0, s, g.peca(s.de), "teste", True)
    a = aj._Ajustador(replace(p, t_chapa=9.5, solda_alma=10 / math.sqrt(2)))                        # 10 > 9,5 − 1,5: desce para 8
    assert a.acertar() == "" and a.p.solda_alma * math.sqrt(2) == pytest.approx(8.0)


def test_simbolos_de_solda_do_detalhe():
    """Um símbolo por peça em que a cantoneira se solda: na viga, três lados; no apoio, um. As duas cantoneiras são iguais: típico."""
    c = {x.na: x for x in dsn.cordoes(lt.montar(_do_catalogo(True, True)))}
    assert len(c) == 2 and sorted(x.nota for x in c.values()) == ["TIP.", "TIP. 3 LADOS"] and not any(x.dois_lados for x in c.values())


def test_o_cordao_do_3d_encosta_na_ponta_da_aba():
    """O filete da aba do pilar: prisma de perna 6 da ponta da aba (5,8/2 + 76,2 = 79,1 mm do meio) para fora e da mesa (x = 123) para fora."""
    from estructo_ui.janelas import vista_ligacao as vl
    p = _do_catalogo(False, True, solda_alma=6 / math.sqrt(2))
    g = lt.montar(p)
    _, _, malha, peca = lm.malhar(g)
    fim = {c.nome: c for c in vl.corpos(g, malha.nos, malha.quads, peca)}["Aba no pilar, dir., ponta"].p
    y = p.viga.secao.tw * 500 + p.largura_chapa
    assert 1000 * fim.min(axis=0)[:2] == pytest.approx([p.pilar.secao.h * 500, y], abs=0.05)
    assert 1000 * fim.max(axis=0)[:2] == pytest.approx([p.pilar.secao.h * 500 + 6, y + 6], abs=0.05)


@pytest.mark.parametrize("na_viga, no_apoio", [(True, False), (False, True), (True, True)])
def test_importar_a_cantoneira_soldada(na_viga, no_apoio):
    from test_ligacoes_do_projeto_met29 import dimensionada, importar
    from test_ligacoes_do_projeto_met29d import galpao
    g = galpao()
    lugar = next(x for x in lp.lugares(g.e) if x.no == lgp.MESA and x.calculavel)
    p = _do_catalogo(na_viga, no_apoio, solda_alma=6 / math.sqrt(2))
    x = dimensionada(g, p, [lugar.pecas])
    assert not importar(g).fora
    x = next(q for q in g.e.ligacoes_projeto if q.id == x.id)
    assert il.situacao(g.e, x).nome == il.NO_3D
    m = next(q for q in g.e.ligacoes_metalicas if q.tipo == lgm.CANTONEIRAS)
    familias = {k.rstrip("0123456789") for k in m.criadas}
    assert ("PF" in familias, "PA" in familias) == (not na_viga, not no_apoio)
    soldas = {s.principal: s for s in g.e.soldas_metalicas if s.id in m.criadas.values()}
    assert {q in soldas for q in lugar.pecas} == ({True} if na_viga and no_apoio else {True, False}) and all(s.perna == 6.0 for s in soldas.values())
    assert sorted(s.lados for s in soldas.values()) == [ps.CONTORNO] * na_viga + [ps.UM_LADO] * no_apoio


# --- a tela -------------------------------------------------------------------------------------------------------------
def test_na_tela_a_opcao_troca_os_parafusos_pelas_soldas(qtbot):
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.CANTONEIRAS))
    linha = lambda s, w: c.secoes[s].layout_conteudo.itemAt(0).layout().isRowVisible(w)  # noqa: E731
    assert linha(cj.CHAPA, c.solda_na_viga) and cj.SOLDAS not in c._itens and cj.PARAFUSOS in c._itens
    c.solda_na_viga.setChecked(True)
    assert cj.SOLDAS in c._itens and not linha(cj.PARAFUSOS, c.colunas) and linha(cj.PARAFUSOS, c.gabarito)
    c.solda_no_apoio.setChecked(True)
    assert cj.PARAFUSOS not in c._itens and c.atualizar_previa(), c.erro.text()
    assert (c.dados().solda_na_viga, c.dados().solda_no_apoio) == (True, True)
    c.elemento.setValue(c.elemento.maximum())
    assert c.calcular() and c.resultado.casos[0].soldas
    c.abas.setCurrentWidget(c.soldas)
    assert "D-3422" in c.nota.text() and c.soldas.rowCount() == 8
    # com duas vigas a opção é uma só, e fica ao trocar de lado
    c.dois_lados.setChecked(True)
    c.trocar_lado(True)
    assert c.solda_na_viga.isChecked() and c.dados().outra.solda_no_apoio and "Soldadas no apoio" in c._descrever_a_outra()
    c.tipo.setCurrentIndex(c.tipo.findData(lt.TOPO))
    assert not c.dados().solda_na_viga and not linha(cj.CHAPA, c.solda_na_viga)


def test_so_a_viga_soldada_guarda_as_filas_do_apoio(qtbot):
    """Vigas de alturas diferentes na alma do pilar: a fila que bateria na mesa da outra sai do apoio, e não volta pela tela nem pelo arquivo."""
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.CANTONEIRAS))
    c.apoio.setCurrentIndex(c.apoio.findData(lt.ALMA))
    c.pilar.setCurrentText("W 530 × 82,0")
    c.viga.setCurrentText("W 410 × 60,0")
    c.solda_na_viga.setChecked(True)
    c.dois_lados.setChecked(True)
    c.trocar_lado(True)
    c.viga.setCurrentText("W 250 × 25,3")
    assert c.atualizar_previa(), c.erro.text()
    p = c.dados()
    assert p.solda_na_viga and p.outra.viga.secao.nome != p.viga.secao.nome
    antes = [len(q.furos_mesa.posicoes) for q in (p, p.outra)]
    c.trocar_lado(False)
    assert c.atualizar_previa() and [len(q.furos_mesa.posicoes) for q in (c.dados(), c.dados().outra)] == antes
    # o campo escondido não segura a conta
    c.colunas.setText("")
    assert c.atualizar_previa(), c.erro.text()
    c.solda_na_viga.setChecked(False)
    assert not c.atualizar_previa() and "Colunas" in c.erro.text()


def test_o_cordao_de_cima_tem_de_caber_ate_o_recorte():
    """W 310 (d 310) com 25 mm de recorte em cima: a alma acaba a 130 do meio. Com a aba de 160 e o meio a 48, ela vai a 128: sobram 2 para a perna de 5."""
    apoio = lgu.barra("Pilar", "W 410 × 60,0", A)
    p = lt.sugerir(lt.CANTONEIRAS, lgu.barra("Viga", W, A), apoio, apoio=lt.VIGA)
    p = replace(p, solda_na_viga=True, solda_no_apoio=True, solda_alma=5 / math.sqrt(2), casos={"A": (0, 0, -40, 0, 0, 0)}, altura_chapa=160.0, recorte_cima=25.0)
    with pytest.raises(lm.LigacaoInvalida, match="cordão de cima"):
        lt.montar(replace(p, chapa_z=48.0))
    lm.malhar(lt.montar(replace(p, chapa_z=45.0)))


def test_o_ajuste_acha_o_dono_da_solda_sem_sobra_na_mesa():
    """A mesa cabe a perna de 6 com 0,2 mm de sobra em cada lado; a de 6,14 já não cabe, e a conta do dono é feita pela menor."""
    p = _do_catalogo(True, True, t_chapa=8.0, largura_chapa=76.2, solda_alma=6 / math.sqrt(2))
    mesa = 1000 * p.viga.secao.tw + 2 * (76.2 + 6.0) + 0.2
    p.pilar = lt.Barra("Pilar", se.secao_i(0.250, mesa / 1000, 0.0105, 0.0107, 0.013), A572)
    _, soldas = aj._Ajustador(p)._donos()
    assert len(soldas) == 8 and {campo for _k, campo in soldas.values()} == {"solda_alma"}


def test_aba_em_que_a_perna_minima_nao_cabe_engrossa():
    """Aba de 6,4 na alma de 10,5 e na mesa de 10,7: a mínima é 5 (acima de 6,35) e a máxima, 6,4 − 1,5 = 4,9. Vai à comercial seguinte, 8, com perna 5."""
    p = _do_catalogo(True, True, t_chapa=6.4, solda_alma=5 / math.sqrt(2))
    p.viga = lt.Barra("Viga", se.secao_i(0.310, 0.165, 0.0105, 0.0107, 0.010), A572)
    a = aj._Ajustador(p)
    assert a.acertar() == "" and a.p.t_chapa == 8.0 and a.p.solda_alma * math.sqrt(2) == pytest.approx(5.0)
