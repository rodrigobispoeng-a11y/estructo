"""T.6c: o resumo de aço da listagem `<prancha>_TB.LST` do TQS contra o desenho importado.

Listagem inventada no formato da do TQS V22 (prancha de fundações do edifício de conferência, fora do repositório),
só com a S1. Oráculo à mão: a S1 importada (`test_tqs_sapatas.DADOS_S1`) tem N1 9 ø10 C = 138 e N2 9 ø10 C = 147:
9 × 1,38 + 9 × 1,47 = 25,65 m × 0,617 kg/m (ø10, NBR 7480:2022, Tabela B.1) = 15,83 kg. A listagem do TQS dá 16 kgf
(inteiro): confere até 1 kgf. Com 18 kgf na listagem, diverge.
"""
from test_tqs_tabela_ferros import _sapata_s1

from estructo.modelo import Obra, Projeto
from estructo.tqs import conferencia as cf
from estructo.tqs import tabela_ferros as tf

LST = """ Tabela de Ferros
 ================

  Planta 003-XXX  25/07/26  22:01:17
  -------------------------------------------------------------------
 ELEM    AÇO   POS     BIT   QUANT                  COMPRIMENTO
                       mm                      UNIT           TOTAL
                                                cm             cm
  -------------------------------------------------------------------
 S1
         50A    1       10      9              138             1242
         50A    2       10      9              147             1323


 -----------------------------------------------------------
                   RESUMO DE AÇO
         ACO        BIT         COMPR       PESO
                     mm            m         kgf
 -----------------------------------------------------------
         50A         10            26         {peso}

           Peso Total        50A =         {peso} kgf

 ------------------------------------------------------------
              Resumo de aço por elemento
  ELEM                                        PESO    PESO
                                              kgf     kgf+10%
 ------------------------------------------------------------
  S1                                            {peso}      18
"""


def test_le_o_resumo():
    r = tf.ler_resumo(LST.format(peso=16).encode("cp1252"))
    assert r.bitolas == (("50A", 10.0, 26, 16),)
    assert r.elementos == {"S1": 16}
    assert list(tf.ler_tabela(LST.format(peso=16))) == ["S1"]          # o resumo não vira elemento da tabela


def _linhas(tmp_path, peso):
    (tmp_path / "FUNDAC").mkdir()
    (tmp_path / "FUNDAC" / "003-XXX_TB.LST").write_bytes(LST.format(peso=peso).encode("cp1252"))
    resumo = tf.resumos_da_pasta(tmp_path)["S1"]
    assert resumo["prancha"] == "003-XXX" and resumo["elementos"] == ["S1"]
    tabela = [[t.aco, t.pos, t.bitola, t.quantidade, t.unitario, t.total] for t in tf.ler_tabela(LST)["S1"]]
    e = _sapata_s1(tabela)
    s1 = next(s for s in e.pavimentos[0].sapatas if s.nome == "S1")
    s1.armadura_tqs["resumo"] = resumo
    cs, _ = cf.conferir(Projeto(obra=Obra("x"), edificios=[e]), e, ("sapatas",))
    return dict(cf.linhas_da_conferencia(cs)), cf.linhas_da_conferencia(cs)


def test_resumo_do_elemento_e_da_prancha_conferem(tmp_path):
    d, linhas = _linhas(tmp_path, 16)
    assert d["    Resumo de aço do TQS"] == "16 kgf × 15,8 kg desenhados: confere (tolerância provisória)"
    assert ("Prancha 003-XXX (TQS)", "resumo de aço") in linhas
    assert ("    50A ø10", "16 kgf × 15,8 kg desenhados: confere (tolerância provisória)") in linhas


def test_resumo_diverge(tmp_path):
    d, linhas = _linhas(tmp_path, 18)
    assert d["    Resumo de aço do TQS"].endswith(": diverge (tolerância provisória)")
    assert ("    50A ø10", "18 kgf × 15,8 kg desenhados: diverge (tolerância provisória)") in linhas


def test_limites_da_tolerancia_do_elemento(tmp_path):
    """15,83 kg desenhados: 15 kgf confere (0,83 ≤ 1), 17 kgf diverge (1,17 > 1), tolerância provisória da D-797."""
    assert cf._peso_confere(15, 15.83).startswith("15 kgf × 15,8 kg desenhados: confere")
    assert cf._peso_confere(17, 15.83).startswith("17 kgf × 15,8 kg desenhados: diverge")


def test_tolerancia_da_bitola_na_prancha():
    """D-797: 0,5 kgf do peso inteiro + 0,5 m × massa nominal (NBR 7480: ø10 0,617, ø25 3,853 kg/m), ao menos 1 kgf."""
    assert tf.tolerancia_bitola_kgf(10.0) == 1.0                     # 0,5 + 0,31 < 1
    assert abs(tf.tolerancia_bitola_kgf(25.0) - (0.5 + 0.5 * 3.853)) < 0.01


def test_prancha_de_laje_pelo_titulo_da_listagem():
    """A laje é conferida pelo título da listagem («02-TERREO - ARMADURA POSITIVA»), não pelo nome do detalhe
    («02-TERREO - Armadura positiva»): 463 m de ø6,3 × 0,245 kg/m = 113,4 kg contra 113 kgf, confere."""
    resumo = {"nome": "02-TERREO - ARMADURA POSITIVA", "peso": 113, "prancha": "026-ARP",
              "bitolas": [["50A", 6.3, 463, 113]], "elementos": ["02-TERREO - ARMADURA POSITIVA"]}
    c = cf.Conferencia("02-TERREO - Armadura positiva", "laje", (cf.LinhaBitola("50A", "6,3", 113.4, 0.0),),
                       resumo=resumo)
    linhas = cf.linhas_das_pranchas([c])
    assert linhas[0] == ("Prancha 026-ARP (TQS)", "resumo de aço")
    assert linhas[1][1].startswith("113 kgf × 113,4 kg desenhados: confere")


def test_resumo_gravado_na_importacao(tmp_path):
    """`edificio_pasta.tabelas_de_ferros` grava o resumo da prancha na sapata e na face da laje, com o nome da
    listagem."""
    from types import SimpleNamespace

    from test_tqs_tabela_ferros import LST as LST_T6A

    from estructo.tqs.edificio_pasta import tabelas_de_ferros
    (tmp_path / "003-XXX_TB.LST").write_bytes(LST_T6A.encode("cp1252").replace(
        b"         50A         10           316        195\n",
        b"         50A         10           316        195\n\n ---\n    Resumo de a\xe7o por elemento\n"
        b"  ELEM      PESO    PESO\n  S1          16      18\n  02-TERREO - ARMADURA POSITIVA      7      8\n"))
    e = _sapata_s1([])
    e.pavimentos[0].nome = "02-TERREO"
    e.pavimentos[0].armadura_lajes_tqs = {"inferior": {"ferros": []}}
    tabelas_de_ferros(SimpleNamespace(pasta=tmp_path), e)
    s1 = next(s for s in e.pavimentos[0].sapatas if s.nome == "S1")
    assert s1.armadura_tqs["resumo"]["peso"] == 16 and s1.armadura_tqs["resumo"]["prancha"] == "003-XXX"
    face = e.pavimentos[0].armadura_lajes_tqs["inferior"]["resumo"]
    assert face["nome"] == "02-TERREO - ARMADURA POSITIVA" and face["peso"] == 7
