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


def _rsx_6gl(casos6, nos6, n_apoios):
    """Variante de 6 graus por nó (D-2404, TQS V26.8.42): registros de 6/12/6 doubles e o índice 5 do cabeçalho 0."""
    nb = len(casos6[0][0])
    h = [100000, len(nos6), nb, 0, n_apoios, 0, 60, 48, 96, 48, 96, len(nos6) * 48, nb * 96, n_apoios * 48, 0]
    d = struct.pack("<15i", *h)
    for barras, apoios in casos6:
        d += b"".join(struct.pack("<6d", *n) for n in nos6)
        d += b"".join(struct.pack("<12d", *b) for b in barras)
        d += b"".join(struct.pack("<6d", *a) for a in apoios)
    return d


def test_rsx_de_6_graus_por_no_da_o_subconjunto_do_formato_de_3_graus():
    """D-2404: oráculo = os doubles do caso 1 da Cobertura do EST-OP-TRANS-5 (TQS V26.8.42, lidos no notebook em
    20/12/2026). Barra 1 (965 → 917): [Fx, Fy, Fz, Mx, My, Mz]_i + [...]_f; o formato de 3 graus (Mx_i, My_i, Fz_i,
    Mx_f, My_f, Fz_f) são as posições 3, 4, 2, 9, 10, 8. Nó 2: (dx, dy, dz, rx, ry, rz) → (rx, ry, dz). Apoio 2:
    (Fx, Fy, Fz, Mx, My, Mz) → (Mx, My, Fz)."""
    barra1 = (0.842491, 0.188133, 2.272297, 0.028091, -1.540299, 0.03317,
              -0.842491, -0.188133, -2.206497, -0.028091, 0.75651, 0.032677)
    barra2 = (0.623711, -0.272231, -2.967262, -0.031191, -3.6738, 0.045133,
              -0.623711, 0.272231, 2.967262, 0.031191, 3.970526, -0.072356)
    apoio1 = barra1[:6]
    apoio2 = (-0.46445, 0.566794, 5.275049, 0.064754, 0.896465, -0.008011)
    nos = ((4.231919e-04, -4.508344e-04, -2.889228e-04, 4.164419e-04, 8.936246e-04, 2.257572e-05),
           (4.226378e-04, -4.429247e-04, -6.211930e-04, 2.233033e-03, 9.939787e-04, 2.162145e-05),
           (4.228538e-04, -4.429246e-04, -6.438459e-04, 2.299726e-03, 1.021659e-03, 2.158022e-05))
    r = ler_rsx(_rsx_6gl([((barra1, barra2), (apoio1, apoio2))] * 2, nos, 2))
    assert (r.graus, r.n_nos, r.n_barras, r.n_apoios, len(r.casos)) == (6, 3, 2, 2, 2)
    b1 = r.casos[0].barras[0]
    assert (b1.mx_i, b1.my_i, b1.fz_i, b1.mx_f, b1.my_f, b1.fz_f) == (0.028091, -1.540299, 2.272297,
                                                                     -0.028091, 0.75651, -2.206497)
    a2 = r.casos[1].apoios[1]
    assert (a2.mx, a2.my, a2.fz) == (0.064754, 0.896465, 5.275049)
    assert r.casos[0].nos[1] == (2.233033e-03, 9.939787e-04, -6.211930e-04)
    # o apoio 1 é a ponta i da barra que nasce nele, como no formato de 3 graus
    a1 = r.casos[0].apoios[0]
    assert (a1.mx, a1.my, a1.fz) == (b1.mx_i, b1.my_i, b1.fz_i)
    assert ler_rsx(_rsx()).graus == 3


def test_gre_de_6_graus_com_maximos_no_topo_e_unidades_em_gerais():
    """D-2404: linhas no formato do FOR0006M.GRE da Cobertura do EST-OP-TRANS-5 (TQS V26.8.42, copiadas no notebook
    em 20/12/2026, numeração encurtada): «MAXIMOS»/«ESPAC» no topo, restrição com o nó colado às letras
    («  965EEEEEE») e as unidades na linha GERAIS, depois das RESTRICOES."""
    l = ["MAXIMOS       3    2    2    3   10      .1000E-02     1.000    0    0    0    0    0    1.2700",
         "ESPAC     ", "    6     Cobertura", "    6     Projeto     6", "NOS                3",
         "    1          .0000   12.0000     .0000", "    2          .3500   12.0000     .0000",
         "    3          .7000   12.0000     .0000", "BARRAS             2",
         "    1    1    2    1    3    1  000000      0    0    0       .000  5.900   .000",
         "    2    2    3    2    1    1  000000      0    0    0      5.900   .100   .000",
         "RESTRICOES         2         0        12",
         "    1EEEEEE   0    0 .2214E+03 .2214E+03 .8857E+05 .2657E+04 .2657E+04 .1000E+02",
         "    3EEEEEE   0    0 .2724E+02 .6592E+02 .1937E+05 .7910E+03 .3269E+03 .1000E+02 .0000E+00 .0000E+00 .1800E+03",
         "GERAIS             3    0     TF        M                   *",
         "CASO               1               .0000",
         "    2   Todas permanentes e acidentais dos pavimentos                           ",
         "FORCAS             0", "COMBIN            2                                       0                 .00       .00         0          ",
         "    2   ELU1/PERM/PP+PERM                                                       ", "    1         1.0000"]
    g = ler_gre(("\r\n".join(l) + "\r\n").encode("cp1252"))
    assert g.unidades == ("TF", "M")
    assert g.apoios == [1, 3]
    assert g.nos[2] == (0.35, 12.0) and g.barras[2].no_i == 2 and g.barras[2].no_f == 3
    # a seção é a 5.ª coluna no .GRE de 6 graus (D-2406: «5728 1503 3280 2 14 1 000000» do FOR0006MSE.GRE)
    assert (g.barras[1].secao, g.barras[2].secao) == (3, 1)
    assert g.casos == ["NC1 Todas permanentes e acidentais dos pavimentos", "CB1 ELU1/PERM/PP+PERM"]
