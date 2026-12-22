"""T.6 — conferência das posições importadas do TQS contra a tabela de ferros do próprio TQS (`tqs.tabela_ferros`).

Listagens inventadas no formato das `<prancha>_TB.LST` do TQS V22 (pranchas de fundações, vigas e lajes do edifício de
conferência, que não vai ao repositório). Oráculo: a própria tabela do TQS, escrita à mão no teste; o detalhe do
Estructo vem da S1 importada (`test_tqs_sapatas.DADOS_S1`): N1 9 ø10 C = 22 + 94 + 22 = 138, N2 9 ø10 C = 147.
"""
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
 V201
         50A    1     12.5      2              720             1440
         60B    6        5     42              183             7686
 02-TERREO - ARMADURA POSITIVA
         50A    1      6.3     26              184             4784


 -----------------------------------------------------------
                   RESUMO DE AÇO
         ACO        BIT         COMPR       PESO
                     mm            m         kgf
 -----------------------------------------------------------
         50A         10           316        195
"""


def test_le_a_tabela_do_tqs():
    t = tf.ler_tabela(LST.encode("cp1252"))
    assert list(t) == ["S1", "V201", "02-TERREO - ARMADURA POSITIVA"]
    assert t["S1"][1] == tf.PosicaoTQS("50A", 2, 10.0, 9, 147, 1323)
    assert t["V201"][1] == tf.PosicaoTQS("60B", 6, 5.0, 42, 183, 7686)
    assert t["02-TERREO - ARMADURA POSITIVA"] == [tf.PosicaoTQS("50A", 1, 6.3, 26, 184, 4784)]


def test_tabelas_da_pasta(tmp_path):
    (tmp_path / "FUNDAC").mkdir()
    (tmp_path / "FUNDAC" / "003-XXX_TB.LST").write_bytes(LST.encode("cp1252"))
    (tmp_path / "FUNDAC" / "TABFER.LST").write_bytes(b"ignorada")
    assert set(tf.tabelas_da_pasta(tmp_path)) == {"S1", "V201", "02-TERREO - ARMADURA POSITIVA"}


def _sapata_s1(tabela):
    from test_tqs_sapatas import DADOS_S1, _edificio
    e, _ = _edificio()
    pav = e.pavimentos[0]
    s1 = next(s for s in pav.sapatas if s.nome == "S1")
    s1.armadura_tqs = {**DADOS_S1, "tabela": tabela}
    return e


def _conferir(e):
    from estructo.modelo import Obra, Projeto
    from estructo.tqs import conferencia as cf
    cs, _ = cf.conferir(Projeto(obra=Obra("x"), edificios=[e]), e, ("sapatas",))
    return next(c for c in cs if c.documento == "S1"), cf.linhas_da_conferencia(cs)


def test_sapata_importada_confere_com_a_tabela_do_tqs():
    tabela = [[t.aco, t.pos, t.bitola, t.quantidade, t.unitario, t.total] for t in tf.ler_tabela(LST)["S1"]]
    c, linhas = _conferir(_sapata_s1(tabela))
    assert c.tabela == ()
    assert ("    Tabela de ferros do TQS", "confere") in linhas


def test_divergencias_com_a_tabela_do_tqs():
    tabela = [["50A", 1, 10.0, 10, 138, 1380], ["50A", 2, 12.5, 9, 150, 1350], ["50A", 3, 8.0, 4, 100, 400]]
    c, _ = _conferir(_sapata_s1(tabela))
    assert c.tabela == ("N1: 9 × 10 barras (Estructo × TQS)",
                        "N2: ø10 × ø12.5, C=147 × C=150 (Estructo × TQS)",
                        "N3 (4 ø8 C=100) está na tabela do TQS e não no detalhe")


def test_viga_pelo_numero_do_desenho(tmp_path):
    """OBRA-5: NOMVIG.DAT com V218 antes de V201; os desenhos têm o número da viga (00040201.DWG = V201)."""
    from estructo.tqs.armadura_vigas import mapa_de_vigas
    (tmp_path / "NOMVIG.DAT").write_bytes(b"0      VersM-co\r\n@AD0\r\nV218\r\n@ADJ\r\nV201\r\n@AOF\r\nPAR1\r\n")
    for nome in ("00040201.DWG", "00040218.DWG", "00040901.DWG"):
        (tmp_path / nome).write_bytes(b"")
    assert {k: v.name for k, v in mapa_de_vigas(tmp_path).items()} == {"V218": "00040218.DWG",
                                                                     "V201": "00040201.DWG"}


def test_ca60_do_tqs_e_o_60a_do_estructo():
    """D-791: o TQS chama o CA-60 de «60B»; o Estructo, de «60A». Estribo V201 N6 42 ø5 C=183 confere."""
    from estructo.desenho.ferros import Posicao
    est = [Posicao(elemento="V201", marca=6, aco="60A", bitola_mm=5.0, quantidade=42, comprimento_cm=183)]
    assert tf.comparar("V201", est, [tf.PosicaoTQS("60B", 6, 5.0, 42, 183, 7686)]) == []
    assert [d.mensagem for d in tf.comparar("V201", est, [tf.PosicaoTQS("50A", 6, 5.0, 42, 183, 7686)])] == [
        "N6: aço 60A × 50A (Estructo × TQS)"]


def test_pagina_nova_e_linha_fora_do_formato():
    """Cabeçalho de página repetido no meio da V201 não vira elemento; posição com comprimento «VAR» não vira título
    e entra como comprimento variável (T.10e4: C médio = total / quantidade)."""
    lst = LST.replace(" V201\n         50A    1     12.5      2              720             1440\n",
                      " V201\n         50A    1     12.5      2              720             1440\n"
                      "         50A    3       8      4              VAR             400\n"
                      "\n Tabela de Ferros\n ================\n  Planta 003-XXX  25/07/26  22:01:17\n"
                      "  -------------------------------------------------------------------\n"
                      " ELEM    AÇO   POS     BIT   QUANT                  COMPRIMENTO\n")
    t = tf.ler_tabela(lst)
    assert list(t) == ["S1", "V201", "02-TERREO - ARMADURA POSITIVA"]
    assert [p.pos for p in t["V201"]] == [1, 3, 6]
    assert t["V201"][1] == tf.PosicaoTQS("50A", 3, 8.0, 4, 100, 400, variavel=True)


def test_tabela_ligada_na_importacao(tmp_path):
    """`edificio_pasta.tabelas_de_ferros`: a sapata pelo nome, a laje pelo título «<planta> - ARMADURA POSITIVA»
    (face inferior) e a negativa ausente avisada."""
    from types import SimpleNamespace

    from estructo.tqs.edificio_pasta import tabelas_de_ferros
    (tmp_path / "003-XXX_TB.LST").write_bytes(LST.encode("cp1252"))
    e = _sapata_s1([])
    e.pavimentos[0].nome = "02-TERREO"
    e.pavimentos[0].armadura_lajes_tqs = {"inferior": {"ferros": []}, "superior": {"ferros": []}}
    avisos = tabelas_de_ferros(SimpleNamespace(pasta=tmp_path), e)
    s1 = next(s for s in e.pavimentos[0].sapatas if s.nome == "S1")
    assert s1.armadura_tqs["tabela"] == [["50A", 1, 10.0, 9, 138, 1242], ["50A", 2, 10.0, 9, 147, 1323]]
    assert e.pavimentos[0].armadura_lajes_tqs["inferior"]["tabela"] == [["50A", 1, 6.3, 26, 184, 4784]]
    assert "tabela" not in e.pavimentos[0].armadura_lajes_tqs["superior"]
    assert avisos == [("tabela de ferros do TQS lida para 2 elemento(s) com armadura importada; "
                       "sem tabela: 02-TERREO - ARMADURA NEGATIVA")]


def test_viga_fora_do_formato_nao_toma_o_desenho_da_numerada(tmp_path):
    """NOMVIG com PAR1 antes de V1: V1 fica com 00040001.DWG; PAR1 (ordem 1, desenho já tomado) fica sem desenho;
    PAR3 sem número de viga vai pela ordem (3ª → 00040003.DWG)."""
    from estructo.tqs.armadura_vigas import mapa_de_vigas
    (tmp_path / "NOMVIG.DAT").write_bytes(b"0      VersM-co\r\n@AD0\r\nPAR1\r\n@ADJ\r\nV1\r\n@AOF\r\nPAR3\r\n")
    for nome in ("00040001.DWG", "00040003.DWG"):
        (tmp_path / nome).write_bytes(b"")
    assert {k: v.name for k, v in mapa_de_vigas(tmp_path).items()} == {"V1": "00040001.DWG",
                                                                     "PAR3": "00040003.DWG"}


def test_laje_de_planta_chamada_planta():
    """Título «PLANTA TIPO - ARMADURA POSITIVA» é elemento, não o cabeçalho «Planta <prancha> <data> <hora>»."""
    t = tf.ler_tabela(LST.replace("02-TERREO", "PLANTA TIPO"))
    assert list(t) == ["S1", "V201", "PLANTA TIPO - ARMADURA POSITIVA"]


def test_estribo_com_o_c_do_estructo_confere_com_ressalva():
    """D-1010 (Eng. Rodrigo, 29/11/2026): o estribo usa o C do Estructo (pontas a 135°, D-524). Oráculo à mão, V203 da OBRA-5: N3 ø5 CA-60, 22 estribos, C = 196 no Estructo × 198 no TQS; as duas pontas mínimas somam
    2 × 5 × 0,5 = 5 cm ≥ 2: confere. Com C = 192 (6 cm a menos) ou C = 200 (maior que o TQS) diverge; e a mesma
    diferença numa barra que não é estribo diverge."""
    from estructo.desenho import ferros as fe
    tqs = [tf.PosicaoTQS("60B", 3, 5.0, 22, 198, 4356)]

    def est(c):
        return [fe.Posicao("V203", 3, "60A", 5.0, 22, c)]
    assert tf.comparar("V203", est(196), tqs, estribos={3}) == []
    assert tf.comparar("V203", est(192), tqs, estribos={3}) != []
    assert tf.comparar("V203", est(200), tqs, estribos={3}) != []
    assert tf.comparar("V203", est(196), tqs) != []


def test_elementos_iguais_numa_linha_da_tabela(tmp_path):
    """T.10e3 (blocos da OBRA-2, prancha 003): «B5=B6=B10 (X9)» é uma linha só para 9 blocos iguais; 36 ø5 C=271 →
    36/9 = 4 por bloco, total 9756/9 = 1084. Sem «(Xn)», n = o número de nomes («B2=B4»: 6 → 3 cada). Quantidade que
    não divide (7 por 2) fica de fora."""
    lst = LST.replace(" S1\n", " B5=B6=B10   (X9)\n         60B    1        5     36              271             9756\n"
                      " B2=B4\n         50A    1       10      6              100              600\n"
                      " B7=B8\n         50A    1       10      7              100              700\n S1\n")
    (tmp_path / "003-XXX_TB.LST").write_bytes(lst.encode("cp1252"))
    t = tf.tabelas_da_pasta(tmp_path)
    assert t["B6"] == [tf.PosicaoTQS("60B", 1, 5.0, 4, 271, 1084)] == t["B5"] == t["B10"]
    assert t["B4"] == [tf.PosicaoTQS("50A", 1, 10.0, 3, 100, 300)]
    assert "B7" not in t and "B7=B8" in t


def test_comprimento_variavel_confere_pelo_total():
    """T.10e4 (OBRA-1, B18=B11 N2: 32 ø6.3 --VAR- 6368 por dois blocos): «--VAR-» é lido; a conferência compara o
    total da posição (C médio do Estructo × quantidade) com ± 1 cm por barra. Conta à mão: 16 barras × 199 cm = 3184
    cm = 6368 / 2; com C = 201 o total 3216 passa de 3184 + 16."""
    from estructo.desenho.ferros import Posicao
    lst = (" ELEM    AÇO   POS     BIT   QUANT                  COMPRIMENTO\n"
           " B18=B11   (X2)\n"
           "         50A    2      6.3     32           --VAR-             6368\n")
    t = tf.ler_tabela(lst)
    pos = tf._iguais("B18=B11   (X2)", t["B18=B11   (X2)"])["B11"]
    assert pos == [tf.PosicaoTQS("50A", 2, 6.3, 16, 199, 3184, variavel=True)]
    ok = [Posicao(elemento="B11", marca=2, aco="50A", bitola_mm=6.3, quantidade=16, comprimento_cm=199)]
    assert tf.comparar("B11", ok, pos) == []
    longe = [Posicao(elemento="B11", marca=2, aco="50A", bitola_mm=6.3, quantidade=16, comprimento_cm=201)]
    assert [d.mensagem for d in tf.comparar("B11", longe, pos)] == [
        "N2: total 3216 × 3184 cm (C variável no TQS) (Estructo × TQS)"]


def test_representante_do_grupo_e_resumo_repartido(tmp_path):
    """T.10e4 (D-1019): «B4=B13=B15 (X3)» na tabela da FUNDAC → B13 e B15 usam o desenho do B4; no resumo por elemento
    «B4=B13=B15  30  33» cada um fica com 10 kgf e a lista da prancha traz os três nomes."""
    lst = (" ELEM    AÇO   POS     BIT   QUANT                  COMPRIMENTO\n"
           " B4=B13=B15   (X3)\n"
           "         60B    1        5     15              274             4110\n"
           " B9\n"
           "         60B    1        5      4              274             1096\n"
           "\n                   RESUMO DE AÇO\n"
           "         ACO        BIT         COMPR       PESO\n"
           "         60B          5            52          8\n"
           "\n              Resumo de aço por elemento\n"
           "  ELEM                                        PESO    PESO  \n"
           "  B4=B13=B15                                    30      33\n"
           "  B9                                             2       2\n")
    (tmp_path / "004-X_TB.LST").write_bytes(lst.encode("cp1252"))
    assert tf.representantes(tmp_path) == {"B13": "B4", "B15": "B4"}
    r = tf.resumos_da_pasta(tmp_path)
    assert r["B13"]["peso"] == 10 and r["B13"]["nome"] == "B13"
    assert r["B9"]["peso"] == 2
    assert r["B4"]["elementos"] == ["B4", "B13", "B15", "B9"]


def test_resumo_com_o_nome_do_grupo_cortado(tmp_path):
    """T.10f (OBRA-2, 003 da FUNDAC): o resumo por elemento corta «B2=B4=…=B45=B47» (13, X13 na tabela) em 11 nomes; o
    peso 26 vale para os 13 (2 cada), e B45 e B47 entram na lista da prancha."""
    lst = (" ELEM    AÇO   POS     BIT   QUANT                  COMPRIMENTO\n"
           " B2=B4=B45   (X3)\n"
           "         60B    1        5      3              274              822\n"
           "\n                   RESUMO DE AÇO\n"
           "         ACO        BIT         COMPR       PESO\n"
           "         60B          5             8          6\n"
           "\n              Resumo de aço por elemento\n"
           "  ELEM                                        PESO    PESO  \n"
           "  B2=B4                                          6       7\n")
    (tmp_path / "003-X_TB.LST").write_bytes(lst.encode("cp1252"))
    r = tf.resumos_da_pasta(tmp_path)
    assert r["B45"]["peso"] == 2 and r["B2"]["elementos"] == ["B2", "B4", "B45"]


def test_viga_fora_do_nomvig_pelo_numero_do_desenho_d1692(tmp_path):
    """D-1692 (OBRA-9 R02): V901 não está no NOMVIG.DAT, mas 00040901.DWG está na pasta VIGAS: o desenho é dela.
    Desenho já tomado por outra viga ou número sem desenho: nenhum."""
    from estructo.tqs.armadura_vigas import desenho_pelo_numero, mapa_de_vigas
    (tmp_path / "NOMVIG.DAT").write_bytes(b"0      VersM-co\r\n@AD0\r\nV218\r\n@ADJ\r\nV201\r\n")
    for nome in ("00040201.DWG", "00040218.DWG", "00040901.DWG"):
        (tmp_path / nome).write_bytes(b"")
    mapa = mapa_de_vigas(tmp_path)
    assert desenho_pelo_numero(tmp_path, mapa, "V901").name == "00040901.DWG"
    assert desenho_pelo_numero(tmp_path, mapa, "V201") is None          # já é da V201 do NOMVIG
    assert desenho_pelo_numero(tmp_path, mapa, "V902") is None
    assert desenho_pelo_numero(tmp_path, mapa, "PAR1") is None
