"""VI.11z20 (D-2352): no apoio EXTREMO em viga o negativo com |Md| abaixo de `negativo_desprezivel_apoio_viga` não é
dimensionado, como o RELGER do TQS V26 (obra-padrão, Tipo: V9 sobre a V1 e a V2, Mk −0,08 kN·m, M[-] «-0.0» tf·m e
As 0; V10 sobre a V5, Mk −0,61 kN·m, M[-] «-0.1» e a mínima 1,38 cm²). Com a ponta ligada no pórtico (D-2352) surgem
esses negativos pequenos que a rótula zerava; a torção de compatibilidade pode ser desprezada (NBR 6118, 17.5.1.2).

Caso (oráculo à mão, kN·m e m): viga 15 × 40 de dois vãos, V1 (−0,075 a 0,075) e V2 (9,925 a 10,075) nas pontas, P2 no
meio. Envoltória digitada: −0,30 nas pontas (|Md| < 0,69: sem seção), −50 no P2 (dimensionado). Com a ponta em −0,90
(|Md| ≥ 0,69) o apoio V1 volta a ter seção. Limite 0: todo negativo é dimensionado (antes).
"""
from __future__ import annotations

from dataclasses import replace

from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, VIGA, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga


def _rotulos(m_ponta, limite, tipo_ponta=VIGA):
    ap = (ApoioViga("V1", tipo_ponta, -0.075, 0.075), ApoioViga("P2", PILAR, 4.9, 5.1),
          ApoioViga("V2", tipo_ponta, 9.925, 10.075))
    vaos = (VaoViga(1, 0.075, 4.9, ap[0], ap[1]), VaoViga(2, 5.1, 9.925, ap[1], ap[2]))
    ent = VigaEntrada("V9", "V9", 0.15, 0.40, 10.0, ap, vaos)
    xs = (0.0, 2.5, 5.0, 7.5, 10.0)
    ms = (m_ponta, 30.0, -50.0, 30.0, m_ponta)
    esf = EsforcoViga("V9", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, tuple(0.0 for _ in xs)),))
    par = replace(dm.ParametrosViga(fck=30.0), negativo_desprezivel_apoio_viga=limite)
    return {s.rotulo for s in dm.dimensionar_viga(ent, esf, par).flexao}


def test_negativo_pequeno_na_ponta_em_viga_sem_armadura():
    r = _rotulos(-0.30, 0.69)
    assert "Apoio V1" not in r and "Apoio V2" not in r
    assert "Apoio P2" in r


def test_negativo_acima_do_limite_dimensionado():
    assert {"Apoio V1", "Apoio V2"} <= _rotulos(-0.90, 0.69)


def test_limite_zero_dimensiona_todo_negativo():
    assert {"Apoio V1", "Apoio V2"} <= _rotulos(-0.30, 0.0)


def test_ponta_em_pilar_nao_muda():
    assert {"Apoio V1", "Apoio V2"} <= _rotulos(-0.30, 0.69, tipo_ponta=PILAR)
