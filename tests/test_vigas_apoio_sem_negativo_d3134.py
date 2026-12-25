"""D-3134 (VI.11f4h): no apoio extremo em pilar com negativo desprezível, em cima vai 1/7 das barras de baixo do vão, como o
RELGER do TQS.

Oráculos: (1) a tabela medida nas listagens (barras de baixo do vão → As em cima), conta à mão com as áreas nominais; (2)
viga 19 × 50 de um vão, com a mínima à mão: 0,15 % · 19 · 50 = 1,425 cm²."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, VIGA, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

# (n, φ) de baixo no vão → As (cm²) em cima no RELGER, com duas casas
MEDIDO = {(2, 8.0): 0.14, (2, 10.0): 0.22, (3, 10.0): 0.34, (2, 12.5): 0.35, (4, 10.0): 0.45, (3, 12.5): 0.53,
          (5, 10.0): 0.56, (4, 16.0): 1.15}


def test_um_setimo_das_barras_do_vao():
    for (n, phi), as_tqs in MEDIDO.items():
        assert n * math.pi * phi ** 2 / 400.0 / 7.0 == pytest.approx(as_tqs, abs=0.0051)


def _secoes(m_ponta, tipo_ponta=PILAR, fracao=1.0 / 7.0, limite=0.69):
    ap = (ApoioViga("P1", tipo_ponta, -0.10, 0.10), ApoioViga("P2", PILAR, 3.9, 4.1))
    ent = VigaEntrada("V1", "V1", 0.19, 0.50, 4.0, ap, (VaoViga(1, 0.10, 3.9, ap[0], ap[1]),))
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, (0.0, 2.0, 4.0), (m_ponta, 8.0, -5.0), (0.0,) * 3),))
    par = replace(dm.ParametrosViga(fck=25.0), negativo_desprezivel_apoio_viga=limite,
                  fracao_vao_apoio_sem_negativo=fracao, bitolas_d=(10.0,))
    return {s.rotulo: s.resultado for s in dm.dimensionar_viga(ent, esf, par).flexao}


def test_pilar_com_negativo_desprezivel():
    r = _secoes(-0.30)
    assert r["Vão 1"].as_adotada == pytest.approx(1.425, abs=1e-3)            # 2 ø10 no vão
    assert r["Apoio P1"].as_adotada == pytest.approx(2 * math.pi / 4.0 / 7.0, rel=1e-6)    # 0,224 cm²
    assert dm.AVISO_SEM_NEGATIVO in r["Apoio P1"].avisos
    assert r["Apoio P2"].as_adotada == pytest.approx(1.425, abs=1e-3)         # −5,0 kN·m: a mínima


def test_viga_curta_fica_com_a_barra_corrida():
    # P1 sem negativo e P2 com a mínima: a barra do P2 vai de ponta a ponta. Com a de montagem no P1 seriam duas posições em
    # cima e mais aço; fica a mais leve das duas armações
    from estructo.vigas import armacao as am
    ap = (ApoioViga("P1", PILAR, -0.10, 0.10), ApoioViga("P2", PILAR, 1.7, 1.9))
    ent = VigaEntrada("V8", "V8", 0.19, 1.20, 1.8, ap, (VaoViga(1, 0.10, 1.7, ap[0], ap[1]),))
    esf = EsforcoViga("V8", DIGITADO, (DiagramaViga("ELU1", ELU, (0.0, 0.9, 1.8), (-0.2, 12.0, -0.7), (0.0,) * 3),))
    par = replace(dm.ParametrosViga(fck=25.0), negativo_desprezivel_apoio_viga=0.28, bitolas_d=(10.0, 12.5, 16.0))
    com, sem = (dm.dimensionar_viga(ent, esf, replace(par, fracao_vao_apoio_sem_negativo=f)) for f in (1.0 / 7.0, 0.0))
    x = next(s for s in com.flexao if s.rotulo == "Apoio P1")
    assert x.as_min_norma == pytest.approx(0.0015 * 19 * 120, rel=1e-6) and x.resultado.as_min < 0.6
    a, b, so_montagem = am.armar_viga(com), am.armar_viga(sem), am._armar_com_ou_sem_finas(com, am.ParametrosArmacao())
    assert am.massa_kg(a) <= min(am.massa_kg(b), am.massa_kg(so_montagem)) + 0.05
    assert not any("As calculada" in t for t in com.avisos if t.startswith("Apoio P1"))


def test_fora_do_caso_fica_a_minima():
    assert _secoes(-0.90)["Apoio P1"].as_adotada == pytest.approx(1.425, abs=1e-3)
    assert _secoes(-0.30, fracao=0.0)["Apoio P1"].as_adotada == pytest.approx(1.425, abs=1e-3)
    assert _secoes(-0.30, limite=0.0)["Apoio P1"].as_adotada == pytest.approx(1.425, abs=1e-3)
    assert "Apoio P1" not in _secoes(-0.30, tipo_ponta=VIGA)                  # em viga, sem armadura (D-2352)
