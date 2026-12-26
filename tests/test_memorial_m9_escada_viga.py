"""U.15m (28/11/2026): memória da viga inclinada da escada espinha de peixe e da escada em balanço (D-575), passo a
passo, pelo resultado do motor das vigas (`escada_viga_calculo.dimensionar`), em tf, com o passo que não atende
apontado. A memória não calcula: escreve o resultado.

Oráculos à mão: os do `test_escada_viga_d575` (caso padrão da plissada, viga 20 × 40, C25, ℓ = 4,595 m), feitos sem
o código. Balanço com estribo ø6,3:
- g = 5,7654 kN/m = 0,59 tf/m; q = 3,45 kN/m = 0,35 tf/m; pd = 12,9016 kN/m = 1,32 tf/m;
- Md = 34,051 kN·m = 3,47 tf·m; Vd = 29,641 kN = 3,02 tf; m_td = 6,5205 kN·m/m = 0,66 tf·m/m; Td = 14,981 kN·m =
  1,53 tf·m;
- As,calc = 2,2466 cm² → «2,25 cm²»; ΔAsl em cima e embaixo 0,5230 cm² → «0,52 cm²»; nas laterais 1,3315 → «1,33»;
  As inferior total 2,7696 → «2,77 cm²»;
- interação VSd/VRd2 + TSd/TRd2 = 0,0937 + 0,6561 = 0,750 ≤ 1 (17.7.2.2);
- VRd2 = 316,5 kN = 32,27 tf;
- estribo ø6,3 de 2 ramos: 0,050680 cm²/cm por ramo → s = 6,151 → 6,0 cm.
No detalhe, o estribo sobe para ø8 C/9,5 (Eng. Rodrigo, 27/11/2026; conta em test_balanco_detalhe): a memória do
documento escreve o estribo do detalhe.
"""
from __future__ import annotations

import dataclasses

import pytest
import test_escada_plissada_d542 as tp

from estructo import memoria as me
from estructo.aplicacoes import escada_viga_calculo as cv

KN_TF = 9.80665


def _br(v, casas=2):
    return f"{v:.{casas}f}".replace(".", ",")


def _caso(tipo):
    esc, ap, par, c = tp._caso({"ai": 0, "as": 0})
    return dataclasses.replace(esc, tipo=tipo, espessura=0.08), ap, par, c


@pytest.fixture(scope="module")
def balanco():
    from estructo.aplicacoes import memoria_escada_viga as mev
    esc, ap, _par, c = _caso("Balanço")
    r = cv.dimensionar(esc, ap, c, 25.0, 6.3, 8.0)
    return mev.memoria_da_escada_viga("e1", "Escada E1", "", esc, r)


def _verif(m, nome):
    return next(v for v in m.verificacoes() if v.nome == nome)


def _pares(m, titulo):
    sec = next(s for s in m.secoes if s.titulo.startswith(titulo))
    return dict(next(b for b in sec.blocos if isinstance(b, me.ChaveValor)).pares)


def test_cargas_e_esforcos_em_tf(balanco):
    m = balanco
    assert m.categoria == "Escadas" and m.elemento == "Escada E1"
    p = _pares(m, "Cargas e esforços")
    assert p["Vão em planta ℓ"] == "4,60 m"
    assert p["g (permanente)"] == f"{_br(5.7654 / KN_TF)} tf/m"
    assert p["q (acidental)"] == f"{_br(3.45 / KN_TF)} tf/m"
    assert p["Md = pd·ℓ²/8"] == f"{_br(34.051 / KN_TF)} tf·m"
    assert p["Vd = pd·ℓ/2"] == f"{_br(29.641 / KN_TF)} tf"
    assert p["Td = m_td·ℓ/2"] == f"{_br(14.981 / KN_TF)} tf·m"
    assert any("sem carga lançada" in h for h in m.hipoteses)


def test_flexao_torcao_e_cortante(balanco):
    m = balanco
    flex = _verif(m, "Armadura longitudinal de flexão")
    assert "As,calc = 2,25 cm²" in flex.calculo and flex.situacao == me.ATENDE
    inter = _verif(m, "Interação cortante e torção")
    assert inter.solicitante == pytest.approx(0.750, abs=1e-3) and inter.resistente == 1.0
    assert "= 0,750 ≤ 1" in inter.calculo and inter.situacao == me.ATENDE
    biela = _verif(m, "Compressão da biela")
    assert f"VRd2 = {_br(316.5 / KN_TF)} tf" in biela.calculo
    est = _verif(m, "Estribos (cortante e torção)")
    assert "s = 6,0 cm" in est.calculo and est.situacao == me.ATENDE
    p = _pares(m, "Armadura longitudinal")
    assert p["Face inferior: As + ΔAsl"] == "2,77 cm²"
    assert p["Face superior: ΔAsl"] == "0,52 cm²"
    assert p["Cada face lateral: máx(ΔAsl; pele)"] == "1,33 cm²"
    assert m.situacao == me.ATENDE


def test_documento_da_escada_viga_escreve_o_estribo_do_detalhe():
    from estructo.aplicacoes import escada_aplicacao as ea
    from estructo.aplicacoes import memorias as mm
    esc, ap, par, c = _caso("Balanço")
    doc = ea.novo(ea.DadosEscada(esc, c, par, 1, tuple(ap), 25.0))
    m = mm.memoria_do_documento(doc)
    est = _verif(m, "Estribos (cortante e torção)")
    assert "2 ramos Ø8 c/9,5" in est.calculo
    assert not m.pendencias or all("arranjo" not in p for p in m.pendencias)
