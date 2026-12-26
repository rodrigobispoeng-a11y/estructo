"""AS.2f: o edifício lido do IFC com o pilar no nível em que nasce e com o apoio dele, a viga inclinada com as duas alturas e o nome dos pavimentos do
arquivo. As alturas esperadas são as somas escritas em cada teste."""
from __future__ import annotations

import math

import pytest
from test_ifc_advance_as2e import VIGA, X, Y, _Advance, _gravar

from estructo import avisos as av
from estructo.aplicacoes import revisar_ifc as ri
from estructo.bim import leitura_aco_ifc as la
from estructo.modelo import Obra, Projeto
from estructo.modelo import elementos as el

SOLO, NA_VIGA, _NA_LAJE, NO_PILAR = el.APOIOS_PILAR
MEIA = 155.0                                                            # mm: do eixo da viga de 310 mm ao topo dela


def _pavimento(a, nome, cota, atributo=False):
    f = a.f
    lugar = None if atributo else f.createIfcLocalPlacement(None, a.eixos((0, 0, cota)))
    f.create_entity("IfcBuildingStorey", a.novo_id(), a.dono, nome, None, None, lugar, None, None, "ELEMENT", cota)


def _viga(a, y, topo, de=0.0, ate=6000.0):
    a.viga(ate - de - 240.0, (de + 120.0, y, topo - MEIA), furos=False)


def _dois_andares(a, topos=(3000.0, 6000.0)):
    """Dois pilares corridos por fila até o 2.º piso, com as vigas dos dois pisos, em duas filas."""
    for y in (0.0, 5000.0):
        for x in (0.0, 6000.0):
            a.pilar(topos[-1], (x, y, 0.0))
        for t in topos:
            _viga(a, y, t)


def _montar(a, pasta, **k):
    return la.edificio(_gravar(a, pasta), "Galpão", **k)[0]


def _pilar(e, x, y, nasce=None):
    nomes = {p.id: p.nome for p in e.pavimentos}
    p, = [p for p in e.pilares if math.dist((p.x, p.y), (x, y)) < 0.01 and nasce in (None, nomes[p.nasce_pavimento_id])]
    return p, nomes[p.nasce_pavimento_id], nomes[p.morre_pavimento_id], [nomes[x.pavimento_id] for x in p.lances]


def _codigos(e):
    projeto = Projeto(obra=Obra("T"), edificios=[e])
    return [a.codigo for a in av.montar_central(projeto, e).avisos() if a.codigo.startswith("C-")]


def test_pilar_emendado_e_pilar_sobre_viga(tmp_path):
    a = _Advance()
    for y in (0.0, 5000.0):
        for x in (0.0, 6000.0):
            a.pilar(3000.0, (x, y, 0.0)), a.pilar(3000.0, (x, y, 3000.0))
        _viga(a, y, 3000.0), _viga(a, y, 6000.0)
    a.pilar(2980.0, (2000.0, 0.0, 3020.0))                              # em cima da viga, com 20 mm de chapa
    e = _montar(a, tmp_path)
    assert [p.cota for p in e.pavimentos] == [0.0, 3.0, 6.0]
    p, nasce, morre, lances = _pilar(e, 0.0, 0.0, "Topo dos blocos")
    assert (nasce, morre, lances, p.nasce_em) == ("Topo dos blocos", "Nível 1", ["Nível 1"], SOLO)
    p, nasce, morre, lances = _pilar(e, 0.0, 0.0, "Nível 1")
    assert (morre, lances, p.nasce_em) == ("Nível 2", ["Nível 2"], NO_PILAR)
    p, nasce, morre, lances = _pilar(e, 2.0, 0.0)
    assert (nasce, morre, lances, p.nasce_em) == ("Nível 1", "Nível 2", ["Nível 2"], NA_VIGA)
    assert _codigos(e) == []


@pytest.mark.parametrize("folga, nasce, apoio", [(450.0, "Nível 1", NA_VIGA), (550.0, "Nível 2", SOLO)])
def test_apoio_no_nivel_de_baixo_do_pe(tmp_path, folga, nasce, apoio):
    """O pé está num nível em que nada o segura; a viga dele é a do nível de baixo, até 50 cm."""
    a = _Advance()
    _dois_andares(a, (3000.0, 3000.0 + folga, 7000.0))
    a.pilar(4000.0 - folga, (2000.0, 2500.0, 3000.0 + folga))
    a.viga(4760.0, (2000.0, 120.0, 3000.0 - MEIA), z=Y, x=X, furos=False)
    e = _montar(a, tmp_path)
    p, onde, morre, lances = _pilar(e, 2.0, 2.5)
    assert (onde, morre, p.nasce_em) == (nasce, "Nível 3", apoio)
    assert lances == ["Nível 2", "Nível 3"][0 if nasce == "Nível 1" else 1:]
    assert ("C-05" in _codigos(e)) == (apoio == SOLO)                    # sem nada embaixo, quem projeta diz a fundação


def _tesoura(a, topo=6000.0, sobe=500.0):
    """Duas vigas inclinadas dos pilares à cumeeira, no meio do vão de 12 m, em duas filas, e a viga da cumeeira."""
    L = math.hypot(6000.0, sobe)
    for y in (0.0, 5000.0):
        for x, lado in ((0.0, 1), (12000.0, -1)):
            a.pilar(topo, (x, y, 0.0))
            eixo = (lado * 6000.0 / L, 0.0, sobe / L)
            s = a.extrudar(a.secao_i(VIGA, 310.0, 165.0, 5.8, 9.7), L)
            a.produto("IfcBeam", "Viga", [s], (x, y, topo - MEIA * L / 6000.0), eixo, Y, VIGA, material="A572-GR 50")
    a.viga(5000.0, (6000.0, 0.0, topo + sobe - MEIA), z=Y, x=X, furos=False)


def test_viga_inclinada_e_cumeeira(tmp_path):
    a = _Advance()
    _tesoura(a)
    e = _montar(a, tmp_path)
    # a ponta da viga é perpendicular ao eixo: o canto de cima começa 13 mm antes do pilar, 1 mm mais baixo
    assert [p.cota for p in e.pavimentos] == pytest.approx([0.0, 6.0], abs=0.0015)      # a cumeeira não cria um pavimento meio metro acima
    vigas = e.pavimentos[-1].vigas
    inclinadas = [v for v in vigas if v.dfs_fim is not None]
    assert len(inclinadas) == 4 and len(vigas) == 5
    for v in inclinadas:
        alturas = {round(p[0], 2): e.pavimentos[-1].cota - d for p, d in zip(v.pontos, (v.dfs, v.dfs_fim))}
        for x, h in alturas.items():
            assert h == pytest.approx(6.5 - abs(x - 6.0) / 12.0, abs=0.002)
    cumeeira, = [v for v in vigas if v.dfs_fim is None]
    assert e.pavimentos[-1].cota - cumeeira.dfs == pytest.approx(6.5, abs=1e-6)


@pytest.mark.parametrize("atributo", [False, True])
def test_nome_dos_pavimentos(tmp_path, atributo):
    a = _Advance()
    _dois_andares(a, (3000.0, 6000.0, 9000.0))
    for nome, cota in (("T?RREO", -60.0), ("1? PAVIMENTO", 3000.0), ("LAJE T?CNICA", 6150.0), ("COBERTURA", 9080.0), ("ANTENA", 12000.0)):
        _pavimento(a, nome, cota, atributo)
    e = _montar(a, tmp_path)                                            # o de 6,15 m está a mais de 10 cm: o nível fica com o número
    assert [(p.nome, p.cota) for p in e.pavimentos] == [("TÉRREO", 0.0), ("1º PAVIMENTO", 3.0), ("Nível 2", 6.0), ("COBERTURA", 9.0)]


def test_nome_pedido_vale_antes_e_a_cota_do_arquivo_sobe_junto(tmp_path):
    a = _Advance()
    _dois_andares(a)
    _pavimento(a, "Térreo", 0.0), _pavimento(a, "Superior", 3000.0)
    e = _montar(a, tmp_path, nivel=100.0, nomes_dos_niveis={103.0: "Mezanino"})
    assert [(p.nome, p.cota) for p in e.pavimentos] == [("Térreo", 100.0), ("Mezanino", 103.0), ("Nível 2", 106.0)]


def test_nomes_que_se_repetem(tmp_path):
    """Dois pavimentos com o mesmo nome, e um que se chama como o número de outro nível."""
    a = _Advance()
    _dois_andares(a, (3000.0, 6000.0, 9000.0))
    _pavimento(a, "Nível 2", 3000.0), _pavimento(a, "Nível 2", 9050.0), _pavimento(a, "", 6000.0)
    e = _montar(a, tmp_path)
    assert [p.nome for p in e.pavimentos] == ["Topo dos blocos", "Nível 2", "Nível 3", "Nível 4"]


@pytest.mark.parametrize("lido, nome", [("T?rreo", "Térreo"), ("t?rreo", "térreo"), ("FUNDA??O", "FUNDAÇÃO"), ("N?VEL 3", "NÍVEL 3"), ("2? PISO", "2º PISO"),
                                        ("O QU? É", "O QU? É"), ("SUBSOLO", "SUBSOLO"), ("?", "?")])
def test_letra_com_acento(lido, nome):
    assert la._com_acento(lido) == nome


def test_revisao_traz_o_nome_do_nivel_novo_e_guarda_os_outros(tmp_path):
    a = _Advance()
    _dois_andares(a, (3000.0, 9000.0))
    _pavimento(a, "SUPERIOR", 3000.0)
    antes = _montar(a, tmp_path)
    antes.pavimentos[1].nome = "Escritórios"                             # o usuário trocou
    b = _Advance()
    _dois_andares(b, (3000.0, 6000.0, 9000.0))
    _pavimento(b, "SUPERIOR", 3000.0), _pavimento(b, "INTERMEDI?RIO", 6000.0)
    r = ri.revisar(antes, la.ler_sem_marcas(_gravar(b, tmp_path, "b.ifc")))
    assert [p.nome for p in r.lida.pavimentos] == ["Topo dos blocos", "Escritórios", "INTERMEDIÁRIO", "Nível 2"]


def test_revisao_muda_o_apoio_so_com_o_nivel(tmp_path):
    """O arquivo antigo, lido com o pilar na base, passa a nascer na viga; onde o nível não muda, o apoio que o usuário escolheu fica."""
    era, novo = el.Pilar(nasce_pavimento_id="a", nasce_em=SOLO), el.Pilar(nasce_pavimento_id="b", nasce_em=NA_VIGA)
    assert ri._do_pilar(era, novo)["nasce_em"] == NA_VIGA
    era = el.Pilar(nasce_pavimento_id="b", nasce_em=NO_PILAR)
    assert ri._do_pilar(era, novo)["nasce_em"] == NO_PILAR
