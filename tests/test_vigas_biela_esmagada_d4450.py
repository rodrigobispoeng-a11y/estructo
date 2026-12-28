"""D-4450 (VI.11j13, 27/12/2026): a bitola do estribo que entra na altura útil da viga com a biela esmagada.

Oráculo da D-4450: RELDTFNG do TQS V25 (OBRA-6, só no material privado), viga 19 × 65 com mesa de 108,2 × 5 cm, C30, c = 3 cm, Mk = −2.410,2 tf·cm e
VSd > VRd2: 1ª passada d = 58,50 e As = 16,02; 2ª e última 4 ø25 com «ycg» 14,2, d = 50,75, As = 18,36 e Asl = 3,82 cm².
À mão: d′ da 1ª passada = 3 + 2,5 + 1 = 6,5; largura interna 19 − 2·(3 + 2,5) = 8 < 2·2,5 + 2,5 + 2 = 9,5, uma barra por camada, com os centros a
6,75, 11,75, 16,75 e 21,75 cm da face: média 14,25."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

TF = 9.80665
PAR = dm.ParametrosViga(fck=30.0, cobrimento=0.03, materiais_kgf_tqs=True, bitolas_d=(8.0, 10.0, 12.5, 16.0, 20.0, 25.0), max_barras_d=4, vibrador_d=4.0,
                        camada_uma_barra_d=True, espacamentos_tqs_d=True, tabela_barras_d=dm.TABELA_BARRAS_TQS, tolerancia_barras_d=0.032, cg_minimo_d=0.01,
                        escolha_direta_d=True, comprimida_fixa_d=True, phi_comprimida_d=10.0, bitola_d=25.0, s_minimo_estribo=0.1, estribo_do_vao_d=True, negativo_por_lado=True)


def test_flexao_com_estribo_de_25_e_a_do_tqs():
    par = dm.materiais_do_calculo(replace(PAR, phi_estribo=dm.PHI_ESTRIBO_BIELA_ESGOTADA_TQS))
    r = dm._flexao_pelo_arranjo(0.19, 0.65, par.d_linha, -1.4 * 24.102 * TF, par, 1.082, 0.05, par.crit, None)
    assert r.d == pytest.approx(50.75)
    assert r.as_adotada == pytest.approx(18.36, rel=0.005)
    assert r.as_comp == pytest.approx(3.82, rel=0.02)


def _balanco(v: float, par=PAR):
    """Vão de 3 m e balanço de 1,5 m, 19 × 65. O negativo maior fica no centro do P2, entre as faces 2,85 e 3,15."""
    ap = (ApoioViga("P1", PILAR, -0.15, 0.15), ApoioViga("P2", PILAR, 2.85, 3.15))
    ent = VigaEntrada("V1", "V1", 0.19, 0.65, 4.5, ap, (VaoViga(1, 0.15, 2.85, ap[0], ap[1]), VaoViga(2, 3.15, 4.5, ap[1], None)))
    xs = (0.0, 0.15, 2.85, 3.0, 3.0, 3.15, 4.5)
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, xs, (0.0, 0.0, -300.0, -320.0, -320.0, -300.0, 0.0), (-20.0, -20.0, -20.0, -20.0, v, v, v)),))
    return ent, dm.dimensionar_viga(ent, esf, par)


def _lado_do_balanco(res):
    return next(s for s in res.flexao_lados if s.rotulo == "Apoio P2 (dir.)")


def test_biela_esmagada_muda_a_altura_util():
    _ent, passa = _balanco(300.0)
    _ent, esmaga = _balanco(1800.0)
    assert passa.cortante[1].cortante.bielas_ok and not esmaga.cortante[1].cortante.bielas_ok
    assert _lado_do_balanco(esmaga).resultado.d_linha == pytest.approx(14.25)
    assert _lado_do_balanco(passa).resultado.d_linha < 10.0
    # com o critério desligado, a bitola dos critérios nos dois
    sem = replace(PAR, estribo_do_vao_d=False)
    assert _lado_do_balanco(_balanco(1800.0, sem)[1]).resultado.d_linha == _lado_do_balanco(_balanco(300.0, sem)[1]).resultado.d_linha


def test_so_muda_o_negativo_de_cada_lado(monkeypatch):
    """No positivo o TQS segue com o estribo adotado (RELDTFPS da mesma viga, «fi,es» 1,25 cm); a seção do meio do apoio, que vai ao detalhe, também não muda."""
    ap = (ApoioViga("P1", PILAR, -0.15, 0.15), ApoioViga("P2", PILAR, 4.85, 5.15), ApoioViga("P3", PILAR, 9.85, 10.15))
    ent = VigaEntrada("V1", "V1", 0.19, 0.65, 10.0, ap, (VaoViga(1, 0.15, 4.85, ap[0], ap[1]), VaoViga(2, 5.15, 9.85, ap[1], ap[2])))
    xs = (0.0, 0.15, 2.5, 4.85, 5.0, 5.0, 5.15, 7.5, 9.85, 10.0)
    ms = (0.0, 0.0, 200.0, -200.0, -220.0, -220.0, -200.0, 200.0, 0.0, 0.0)
    vs = (900.0, 900.0, 0.0, -900.0, -900.0, 900.0, 900.0, 0.0, -900.0, -900.0)
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, vs),))
    com = dm.dimensionar_viga(ent, esf, PAR)
    assert not com.cortante[0].cortante.bielas_ok
    monkeypatch.setattr(dm, "PHI_ESTRIBO_BIELA_ESGOTADA_TQS", 12.5)
    sem = dm.dimensionar_viga(ent, esf, PAR)
    d = lambda secoes: [(s.rotulo, s.resultado.d_linha, s.resultado.as_adotada) for s in secoes]    # noqa: E731
    assert d(com.flexao) == d(sem.flexao)
    assert d(com.flexao_lados) != d(sem.flexao_lados)
