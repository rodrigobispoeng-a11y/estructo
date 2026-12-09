"""OBRA-3 R02, folhas 019/020 (09/12/2026): vigotas e blocos que o TQS detalhou, lidos das tabelas TRETAB e TABENC.

Oráculo: a «Tabela de Vigotas Treliçadas» e a «Relação de blocos» da entrega 018 do escritório, copiadas à mão nas
linhas abaixo (textos sintéticos com as posições do TRETAB/TABENC; nenhum arquivo do TQS no repositório)."""

from estructo.tqs.dwg_ferros import TextoDWG
from estructo.tqs import vigotas_tqs as vt


def _t(x, y, s):
    return TextoDWG(x, y, 0.2, s)


# cabeçalho como no TRETAB (página de código 850 lida como 1252: «Treli‡a», e o «ø» como está)
CABECALHO = [_t(3.91, -1.28, "LapE"), _t(5.53, -1.28, "Liv"), _t(7.18, -1.27, "LapD"), _t(9.05, -1.28, "Ltot"),
             _t(10.47, -1.27, "Treli‡a"), _t(13.05, -1.28, "Unit"), _t(14.57, -1.27, "Total"),
             _t(16.25, -1.28, "No"), _t(17.49, -1.27, "ø"), _t(18.93, -1.28, "DE"), _t(20.0, -1.28, "DD"),
             _t(21.31, -1.27, "Unit"), _t(23.15, -1.27, "Total"), _t(0.2, -1.45, "Laje"), _t(1.59, -1.45, "Vigota"),
             _t(2.95, -1.45, "No")]
X = (1.57, 3.03, 3.67, 5.16, 6.96, 8.57, 10.29, 12.52, 14.25, 16.1, 17.02, 18.57, 19.72, 20.85, 22.76)


def _linha(y, valores):
    return [_t(x, y, v) for x, v in zip(X, valores) if v != ""]


def _tabela():
    return CABECALHO + [
        _t(0.25, -2.0, "L101"),
        *_linha(-2.0, ("VT101A", "16", "20", "227", "10", "257", "TR12645", "257", "4104", " 2", "6.3", "6", "6",
                       "269", "8611")),
        # a laje L111 fica no meio das linhas dela (célula juntada), na altura da 2ª
        *_linha(-2.4, ("VT111A", "2", "1", "401", "10", "412", "TR12645", "412", "824", " 1", "5", "5", "5", "422",
                       "844")),
        _t(0.25, -2.8, "L111"),
        *_linha(-2.8, ("VT111D", "2", "0", "401", "10", "412", "TR12645", "412", "824", " 2", "6.3", "6", "6", "425",
                       "1700")),
        *_linha(-3.2, ("VT111E", "3", "10", "402", "10", "422", "TR12645", "422", "1266", "", "", "", "", "", "")),
    ]


def test_tabela_de_vigotas_do_tqs():
    linhas = vt.tabela_vigotas(_tabela())
    assert [x["vigota"] for x in linhas] == ["VT101A", "VT111A", "VT111D", "VT111E"]
    a = linhas[0]
    assert (a["laje"], a["n"], a["lap_e"], a["liv"], a["lap_d"], a["ltot"], a["trelica"]) == \
        ("L101", 16, 20, 227, 10, 257, "TR12645")
    assert (a["n_adic"], a["phi"], a["de"], a["dd"], a["unit_adic"]) == (2, 6.3, 6, 6, 269)
    # a VT111A está acima do nome «L111», mas o nome da vigota diz a laje
    assert [x["laje"] for x in linhas[1:]] == ["L111"] * 3
    assert linhas[3]["n_adic"] == 0 and linhas[3]["unit_adic"] == 0


def test_tipos_com_os_comprimentos_do_tqs():
    """O TQS arredonda cada parcela: C = Ltot + DE + DD (257 + 6 + 6 = 269, não 257 + 2·6,3 = 269,6 → 270) e o Ltot
    dele vale mesmo quando LapE + Liv + LapD dá 1 cm a menos (VT111D: 0 + 401 + 10 = 411, Ltot 412)."""
    tipos = vt.tipos_por_laje({"tipos": vt.tabela_vigotas(_tabela())})
    assert list(tipos) == ["L101", "L111"]
    v101 = tipos["L101"][0]
    assert (v101.quantidade, v101.ltot, v101.adicional_unit, v101.prolongamento, v101.aco_adicional) == \
        (16, 257, 269, 6, "50A")
    v111a, v111d, v111e = tipos["L111"]
    assert v111a.aco_adicional == "60B"                       # φ5 em CA-60, como a tabela do TQS
    assert (v111d.ltot, v111d.adicional_unit) == (412, 425)
    assert (v111e.adicional, v111e.adicional_unit, v111e.prolongamento) == ((0, 0.0), 0, 0)


def test_relacao_de_blocos_do_tqs():
    textos = [_t(0.8, -0.52, "Rela‡Æo de blocos de enchimento"), _t(2.5, -1.02, "Legenda"), _t(4.35, -1.02, "Quant"),
              _t(6.15, -1.49, "Larg"), _t(8.05, -1.49, "Compr"), _t(6.25, -1.81, "cm"), _t(8.05, -1.81, "cm"),
              _t(0.1, -2.37, "EPS Unidirecional H12/40/100"),
              _t(3.32, -2.74, "A"), _t(4.74, -2.74, "  212"), _t(6.15, -2.74, "40"), _t(7.95, -2.74, "100"),
              _t(3.32, -3.09, "B"), _t(4.74, -3.09, "    1"), _t(6.15, -3.09, "35"), _t(7.95, -3.09, "100"),
              _t(-1.05, -28.56, "Estimativa de consumo de blocos"), _t(-1.77, -29.15, "Fabricante"),
              _t(5.28, -29.15, "Inteiros"), _t(7.35, -29.15, "Cortados"), _t(9.35, -29.15, "Total"),
              _t(-1.75, -29.69, "EPS Unidirecional H12/40/100"), _t(5.66, -29.69, "  212"), _t(7.66, -29.69, "  130"),
              _t(9.66, -29.69, "  342")]
    assert vt.relacao_blocos(textos) == [("EPS Unidirecional H12/40/100", [("A", 212, 40, 100), ("B", 1, 35, 100)],
                                          212, 130)]


def test_texto_do_tqs():
    assert vt.texto("Treli‡adas") == "Treliçadas"
    assert vt.texto("VÆos / Apoios") == "Vãos / Apoios"


def test_vigota_na_planta_do_tqs():
    """A VT102A da ARP0004 da OBRA-3 R02 (coordenadas copiadas à mão): base de −280,7 a −15,2 cm entre y = 424,5 e
    433,5, rótulo logo acima e o apoio de 10 cm em 4 linhas em cada ponta."""
    from estructo.tqs.dwg_ferros import DesenhoTQS, LinhaDWG
    linhas = [LinhaDWG(-280.7, 424.5, -15.2, 424.5), LinhaDWG(-280.7, 433.5, -15.2, 433.5),
              LinhaDWG(-15.2, 424.5, -15.2, 433.5), LinhaDWG(-280.7, 424.5, -280.7, 433.5)]
    for y in (424.5, 427.5, 430.5, 433.5):
        linhas += [LinhaDWG(-290.7, y, -280.7, y), LinhaDWG(-15.2, y, -5.2, y)]
    des = DesenhoTQS(textos=[TextoDWG(-250.67, 436.05, 10.0, "VT102A"), TextoDWG(-100.0, 500.0, 10.0, "BK")],
                     linhas=linhas)
    (v,) = vt.vigotas_da_planta(des)
    assert v["nome"] == "VT102A"
    assert (round(v["u0"], 1), round(v["u1"], 1), round(v["v0"], 1), round(v["v1"], 1)) == \
        (-280.7, -15.2, 424.5, 433.5)
    assert (v["lap_e"], v["lap_d"]) == (10.0, 10.0)
    assert len(vt.linhas_do_apoio(v)) == 8
    assert vt.letras_dos_blocos(des) == [{"letra": "BK", "x": -100.0, "y": 500.0}]


def test_letras_dos_blocos_com_circulo():
    # ARP0004 da OBRA-3 R02 (entrega 017): «P» em (4,90; 873,05) com o círculo de raio 12,5 centrado 5 cm à direita e
    # acima; «BK» em (−100; 500) com o de 32,5 cm a 15 cm; a letra sem círculo por perto fica sem
    from estructo.tqs.dwg_ferros import DesenhoTQS
    des = DesenhoTQS(textos=[TextoDWG(4.898, 873.054, 10.0, "P"), TextoDWG(-100.0, 500.0, 10.0, "BK"),
                             TextoDWG(300.0, 300.0, 10.0, "A")],
                     circulos=[(9.898, 878.054, 12.5), (-85.0, 515.0, 32.5), (400.0, 400.0, 12.5)])
    le = {x["letra"]: x for x in vt.letras_dos_blocos(des)}
    assert le["P"]["circulo"] == [9.898, 878.054, 12.5]
    assert le["BK"]["circulo"] == [-85.0, 515.0, 32.5]
    assert "circulo" not in le["A"]


def test_circulo_no_dwg_r10():
    # entidade CIRCLE do R10: tipo 3, cabeçalho de 8 bytes e x, y, raio em double
    import struct
    from estructo.tqs import dwg_ferros as df
    ent = bytes([3, 0]) + struct.pack("<H", 32) + bytes(4) + struct.pack("<3d", 1.0, 2.0, 12.5)
    cab = bytearray(df.ASSINATURA_R10 + bytes(0x20 - len(df.ASSINATURA_R10)))
    struct.pack_into("<ii", cab, 0x14, len(cab), len(cab) + len(ent))
    assert df.ler_dwg_tqs(bytes(cab) + ent).circulos == [(1.0, 2.0, 12.5)]
