"""Resultados da grelha do TQS no FOR<nnnn>M.RSX ligados ao .GRE (formato em docs/inventario/TQS-GRELHA-RSX.md).

Arquivos sintéticos montados aqui (nenhuma saída do TQS no repositório). Oráculo: os valores postos à mão em cada
campo, na disposição conferida pela ponte no TQS V26 (29/11/2026): barras do Exemplo 3D (3072 × 6 × 9 casos) e apoios
do EST-TESTE-VALIDACAO (Tipo 47, Piso 1 32) contra a listagem, até 0,005. Os números da grelha de 2 barras abaixo são
os da 1.ª barra e do 1.º apoio do Tipo do EST-TESTE-VALIDACAO na listagem (NC1: nó 1, 0,02 / −0,14 / 1,82 tf).
"""

import struct

import pytest

from estructo.tqs.rsx_grelha import ErroRSX, ler_grelha_tqs, ler_gre, ler_rsx, ligar

NOS = 3
BARRAS = ((1, 1, 2), (2, 2, 3))
APOIOS = (1, 3)
# caso → (esforços por barra, reações por apoio)
CASOS = (
    (((0.02, -0.14, 1.83, -0.02, -0.49, -1.76), (0.0, 0.49, 0.5, 0.0, 0.10, -0.5)),
     ((0.02, -0.14, 1.82), (0.0, 0.10, 0.5))),
    (((0.01, -0.07, 0.91, -0.01, -0.24, -0.88), (0.0, 0.24, 0.25, 0.0, 0.05, -0.25)),
     ((0.01, -0.07, 0.91), (0.0, 0.05, 0.25))),
)


def _rsx(casos=CASOS, nos=NOS, n_barras=len(BARRAS), n_apoios=len(APOIOS), sobra=b""):
    h = [100000, nos, n_barras, 0, n_apoios, 1, 60, 24, 48, 24, 96, nos * 24, n_barras * 48, n_apoios * 24, 0]
    d = struct.pack("<15i", *h)
    for barras, apoios in casos:
        d += b"".join(struct.pack("<3d", 0.001 * k, 0.0, -0.002 * k) for k in range(1, nos + 1))
        d += b"".join(struct.pack("<6d", *b) for b in barras)
        d += b"".join(struct.pack("<3d", *a) for a in apoios)
    return d + sobra


def _gre(barras=BARRAS, apoios=APOIOS, combin=True):
    l = ["GRELHA              TF        M         *        0                        0    0    0",
         "    6     Tipo", "    6     Projeto     6", f"NOS             {NOS}"]
    l += [f"{k:5d}     {0.5 * (k - 1):.4f}     .0000" for k in range(1, NOS + 1)]
    l += ["SECOES             1",
          "    1      .2632E-02 .0000E+00 .0000E+00 .5000E+00 .1500E+00 .1000E+03 .5250E+00    1",
          f"BARRAS          {len(barras)}         0"]
    l += [f"{i:5d}{a:5d}{b:5d}    1    1    1    0    0    0 .900 .000    .00000    .00000" for i, a, b in barras]
    l += [f"RESTRICOES        {len(apoios)}         0       6"]
    l += [f"{n:5d}     E E E    0    0      .5824E+03 .3495E+03 .5591E+05 .0000E+00" for n in apoios]
    l += ["CASO               1               .0000", "    1   Peso Próprio", "CARREG             1",
          "    1     FUZLL          -.188     -.188"]
    if combin:
        l += ["COMBIN             2", "    1   ELU/PERMAN/PP", "    1         1.0000"]
    return ("\r\n".join(l) + "\r\n").encode("cp1252")


def test_casos_barras_e_apoios_na_ordem_do_arquivo():
    r = ler_rsx(_rsx())
    assert (r.n_nos, r.n_barras, r.n_apoios, len(r.casos)) == (3, 2, 2, 2)
    b1 = r.casos[0].barras[0]
    assert (b1.mx_i, b1.my_i, b1.fz_i, b1.mx_f, b1.my_f, b1.fz_f) == (0.02, -0.14, 1.83, -0.02, -0.49, -1.76)
    assert r.casos[1].apoios[1].fz == 0.25
    assert r.casos[0].nos[2] == (0.003, 0.0, -0.006)


def test_momento_ao_longo_da_barra_troca_o_sinal_no_no_final():
    """M(noi) = My_i e M(nof) = −My_f: na barra 1, −0,14 no apoio e +0,49 no vão, contínuo com a barra 2."""
    g = ligar(ler_rsx(_rsx()), ler_gre(_gre()))
    b1, b2 = g.esforcos_da_barra(1, "NC1"), g.esforcos_da_barra(2, "NC1")
    assert (b1.momento_inicio, b1.momento_fim) == (-0.14, 0.49)
    assert b1.momento_fim == b2.momento_inicio  # mesmo nó 2


def test_ligacao_com_o_gre_por_nome_do_caso_e_no_de_apoio():
    g = ligar(ler_rsx(_rsx()), ler_gre(_gre()))
    assert g.nomes_dos_casos() == ["NC1 Peso Próprio", "CB1 ELU/PERMAN/PP"]
    assert g.reacao_do_no(1, "NC1").fz == 1.82
    assert g.reacao_do_no(3, "CB1").fz == 0.25
    assert g.topologia.barras[2].no_i == 2 and g.topologia.nos[3] == (1.0, 0.0)
    with pytest.raises(KeyError):
        g.reacao_do_no(2, "NC1")  # nó 2 não é apoio
    with pytest.raises(KeyError):
        g.esforcos_da_barra(1, "CB9")


def test_equilibrio_vertical_do_caso_sintetico():
    """Oráculo à mão: Σ reações FZ = Σ cortantes nas pontas livres de apoio (1,82 + 0,5 = 2,32 tf no NC1)."""
    r = ler_rsx(_rsx())
    assert sum(a.fz for a in r.casos[0].apoios) == pytest.approx(2.32)


def test_conversao_para_kn_pelo_fator_do_caso():
    g = ligar(ler_rsx(_rsx()), ler_gre(_gre()))
    assert g.reacao_do_no(1, "NC1").em_kn(9.80665).fz == pytest.approx(1.82 * 9.80665)
    assert g.esforcos_da_barra(1, 0).em_kn(9.80665).my_f == pytest.approx(-0.49 * 9.80665)
    with pytest.raises(ValueError):
        g.reacao_do_no(1, "NC1").em_kn(1000.0)


def test_arquivos_que_nao_batem_sao_recusados():
    with pytest.raises(ErroRSX, match="truncado"):
        ler_rsx(_rsx(sobra=b"\0" * 8))
    with pytest.raises(ErroRSX, match="cabeçalho"):
        ler_rsx(b"\0" * 10)
    ruim = bytearray(_rsx())
    struct.pack_into("<i", ruim, 0x30, 999)
    with pytest.raises(ErroRSX, match="tamanhos"):
        ler_rsx(bytes(ruim))
    with pytest.raises(ErroRSX, match="rodada"):
        ligar(ler_rsx(_rsx()), ler_gre(_gre(apoios=(1,))))
    with pytest.raises(ErroRSX, match="lacunas"):
        ligar(ler_rsx(_rsx()), ler_gre(_gre(barras=((1, 1, 2), (3, 2, 3)))))
    with pytest.raises(ErroRSX, match="casos"):
        ligar(ler_rsx(_rsx()), ler_gre(_gre(combin=False)))
    with pytest.raises(ErroRSX, match="unidades"):
        ler_gre(_gre().replace(b"TF        M", b"KN        M", 1))


def test_le_o_gre_de_mesmo_nome_na_pasta(tmp_path):
    (tmp_path / "FOR0006M.RSX").write_bytes(_rsx())
    (tmp_path / "FOR0006M.GRE").write_bytes(_gre())
    g = ler_grelha_tqs(tmp_path / "FOR0006M.RSX")
    assert g.esforcos_da_barra(2, "CB1").fz_i == 0.25
