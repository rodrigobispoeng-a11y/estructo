"""T.10o (07/12/2026, achado da 9ª rodada VI.10): fck do edifício do TQS pelos critérios em texto da raiz.

Arquivos inventados no formato levantado nas 3 obras da T.10 (cp1252, CRLF, valor nas 15 primeiras colunas); nenhum
arquivo do TQS no repositório. Oráculos à mão:
- CRITESC 400,000 kgf/cm² ÷ 10 = 40 MPa; GRELHANL 4000 tf/m² ÷ 100 = 40 MPa (1 tf = 10 kN);
- CRESCRIT Eci = 5600·√40 = 35417,51 MPa (NBR 6118:2014 8.2.8, αE = 1) → (35417,51/5600)² = 40,0 MPa;
- DIMSAP «fck do concreto (kgf/cm2) = 300.» → 30 MPa; BLOCO «fck= 300 kgf/cm2» → 30 MPa;
- armadura mínima de estribo (NBR 6118 17.4.1.1.1): ρsw = 0,2·fct,m/fywk; bw 14 cm, CA-50:
  C30 fct,m = 0,3·30^(2/3) = 2,896 → 0,2·2,896/500·14·100 = 1,62 cm²/m (o do Estructo na 9ª rodada);
  C40 fct,m = 0,3·40^(2/3) = 3,509 → 1,97 cm²/m (≈ 2,00 do TQS). É por isso que o C40 tem de chegar às vigas.
"""
import pytest

from estructo.tqs.criterios_pasta import ler_fck, listagens_desatualizadas

CRITESC = ("        400.000 Resist concr \xe0 compressao kgf/cm2\r\n"
           "         45.615 Resist concr \xe0 tra\xe7\xe3o, superior, kgf/cm2\r\n"
           "         24.562 Resist\xean caract inferior \xe0 tra\xe7\xe3o\r\n"
           "          2.000 Cobrimento cm inferior principal \r\n")
GRELHANL = ("       4000.000  FCK (TF/M2)\r\n"
            "        350.882  FCTK (TF/M2)\r\n"
            "      50000.000  FYK (TF/M2)\r\n")
CRESCRIT = "".join(f"        0.300    $ linha {k}\r\n" for k in range(1, 24)) + (
    "    35417.510    $ M\xf3dulo de elasticidade do concreto Ec = 210000 MPa\r\n"
    "  2100000.000    $ M\xf3dulo de elasticidade do A\xe7o Es = 2100000 kgf/cm2\r\n")
DIMSAP = "* Materiais *\r\n-------------\r\nfck do concreto (kgf/cm2) =  300.\r\nGamaC =  1.40\r\n"
BLOCO = "  fck=     300 kgf/cm2          cobrimento =   3.0 cm\r\n"
SELEC = (
    "PILAR:P39      num: 27 Lances:  3 \xe0   4\r\n"
    "Lance  T\xedtulo         Se\xe7\xe3o         \xc1rea   NFer  Bitola PDD      As   Taxa  Estr   C/  PP  fck   Cobr    T"
    "  Lbd    Ni  2OrdM\r\n"
    "   3  03-HALL         19.x  30.     570.0    4    10.0  S S      3.1  0.55   5.0  12.0 N  30.0    2.5   1.1  62."
    " 0.0053 ELOL KAPA   \r\n")


def _grava(raiz, rel, texto):
    arq = raiz.joinpath(*rel.split("/"))
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_bytes(texto.encode("cp1252"))


def test_obra3_vigas_c40_pela_raiz_fundacoes_e_pilares_c30(tmp_path):
    for rel, texto in (("CRITESC.DAT", CRITESC), ("GRELHANL.DAT", GRELHANL), ("CRESCRIT.DAT", CRESCRIT),
                       ("FUNDAC/DIMSAP.LST", DIMSAP), ("PILAR/SELEC.LST", SELEC)):
        _grava(tmp_path, rel, texto)
    f = ler_fck(tmp_path)
    assert (f.vigas_lajes, f.origem_vigas_lajes) == (pytest.approx(40.0), "CRITESC.DAT")
    assert (f.fundacoes, f.origem_fundacoes) == (pytest.approx(30.0), "FUNDAC/DIMSAP.LST")
    assert (f.pilares, f.origem_pilares) == (pytest.approx(30.0), "PILAR/SELEC.LST")
    assert f.avisos == []          # GRELHANL e CRESCRIT conferem com o CRITESC


def test_divergencia_entre_critesc_e_grelhanl_avisa_e_vale_o_critesc(tmp_path):
    _grava(tmp_path, "CRITESC.DAT", CRITESC)
    _grava(tmp_path, "GRELHANL.DAT", GRELHANL.replace("4000.000", "3000.000"))
    f = ler_fck(tmp_path)
    assert f.vigas_lajes == pytest.approx(40.0)
    assert any("GRELHANL.DAT C30" in a for a in f.avisos)


def test_sem_critesc_usa_grelhanl_e_depois_o_eci(tmp_path):
    _grava(tmp_path, "GRELHANL.DAT", GRELHANL.replace("4000.000", "3000.000"))
    assert ler_fck(tmp_path).vigas_lajes == pytest.approx(30.0)
    so_eci = tmp_path / "so_eci"
    _grava(so_eci, "CRESCRIT.DAT", CRESCRIT.replace("35417.510", "30672.463"))   # 5600·√30
    f = ler_fck(so_eci)
    assert (f.vigas_lajes, f.origem_vigas_lajes) == (pytest.approx(30.0), "CRESCRIT.DAT (Eci = 5600√fck)")


def test_blocos_e_pilares_sem_selec(tmp_path):
    _grava(tmp_path, "CRITESC.DAT", CRITESC.replace("400.000", "300.000"))
    _grava(tmp_path, "FUNDAC/BLOCO.LST", BLOCO)
    f = ler_fck(tmp_path)
    assert (f.fundacoes, f.origem_fundacoes) == (pytest.approx(30.0), "FUNDAC/BLOCO.LST")
    assert f.pilares is None and any("D-1215" in a for a in f.avisos)


def test_pasta_sem_criterios(tmp_path):
    f = ler_fck(tmp_path)
    assert (f.vigas_lajes, f.pilares, f.fundacoes, f.avisos) == (None, None, None, [])


def test_listagem_da_planta_com_fck_antigo(tmp_path, monkeypatch):
    """OBRA-3: 01-TERREO processada em C30 e o edifício regravado em C40 depois; 02-SUPERIOR reprocessada."""
    from estructo.tqs import comparar_vigas as cv

    class Relger:
        def __init__(self, fk):
            self.fck_kgf_cm2 = fk

    monkeypatch.setattr(cv, "plantas_com_resultados", lambda _p: ["01-TERREO", "02-SUPERIOR"])
    monkeypatch.setattr(cv, "ler_planta",
                        lambda _p, pl: ({}, Relger(300.0 if pl == "01-TERREO" else 400.0), []))
    avisos = listagens_desatualizadas(tmp_path, 40.0)
    assert len(avisos) == 1 and avisos[0].startswith("01-TERREO: RELGER do TQS com C30")
