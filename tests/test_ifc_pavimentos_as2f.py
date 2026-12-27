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
from estructo.modelo import comandos as cm
from estructo.modelo import consistencia_planta as cp
from estructo.modelo import elementos as el
from estructo.modelo import pecas_detalhadas as pd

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
                                        ("O QU? É", "O QU? É"), ("SUBSOLO", "SUBSOLO"), ("?", "?"), ("T?RREO (N?VEL 0)", "TÉRREO (NÍVEL 0)"), ("+N?VEL [1", "+NÍVEL [1")])
def test_letra_com_acento(lido, nome):
    assert la._com_acento(lido) == nome


def test_topo_dos_blocos_no_arquivo_e_nome_pedido_igual_ao_dele(tmp_path):
    a = _Advance()
    _dois_andares(a)
    _pavimento(a, "Topo dos blocos", 3000.0), _pavimento(a, "Superior", 6000.0)
    e = _montar(a, tmp_path, nomes_dos_niveis={0.0: "Superior"})
    assert [p.nome for p in e.pavimentos] == ["Superior", "Topo dos blocos", "Nível 2"]
    assert len({p.nome for p in _montar(a, tmp_path).pavimentos}) == 3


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


def _inclinada(a, p, q):
    """Viga com o topo de p a q."""
    d = [y - x for x, y in zip(p, q)]
    n = math.hypot(*d)
    u, h = [x / n for x in d], math.hypot(*d[:2]) / n
    cima = (-u[2] * u[0] / h, -u[2] * u[1] / h, h)
    s = a.extrudar(a.secao_i(VIGA, 310.0, 165.0, 5.8, 9.7), n)
    a.produto("IfcBeam", "Viga", [s], tuple(x - MEIA * c for x, c in zip(p, cima)), tuple(u), (-u[1] / h, u[0] / h, 0.0), VIGA, material="A572-GR 50")


def _uma_agua(sobe=1000.0, trava=True):
    a = _Advance()
    for y in (0.0, 5000.0):
        a.pilar(6000.0, (0.0, y, 0.0)), a.pilar(6000.0 + sobe, (12000.0, y, 0.0))
        _inclinada(a, (0.0, y, 6000.0), (12000.0, y, 6000.0 + sobe))
    if trava:
        for x, z in ((0.0, 6000.0), (12000.0, 6000.0 + sobe)):
            a.viga(5000.0, (x, 0.0, z - MEIA), z=Y, x=X, furos=False)
    return a


@pytest.mark.parametrize("trava", [True, False])
def test_o_pilar_alto_do_galpao_de_uma_agua_nao_encurta(tmp_path, trava):
    e = _montar(_uma_agua(trava=trava), tmp_path)
    assert [p.cota for p in e.pavimentos] == pytest.approx([0.0, 6.0, 7.0], abs=0.0015)
    assert [_pilar(e, x, 0.0)[2] for x in (0.0, 12.0)] == ["Nível 1", "Nível 2"]


@pytest.mark.parametrize("trava", [True, False])
@pytest.mark.parametrize("sobe", [400.0, 500.0, 650.0])
def test_agua_de_pouca_inclinacao_nao_estica_o_pilar_baixo(tmp_path, sobe, trava):
    e = _montar(_uma_agua(sobe, trava), tmp_path)
    assert [p.cota for p in e.pavimentos] == pytest.approx([0.0, 6.0, 6.0 + sobe / 1000.0], abs=0.0015)
    assert [_pilar(e, x, 0.0)[2] for x in (0.0, 12.0)] == ["Nível 1", "Nível 2"]


@pytest.mark.parametrize("d", [-600.0, -350.0, 0.0, 600.0, 1200.0])
def test_emenda_perto_do_piso(tmp_path, d):
    """A emenda acima ou abaixo do piso de 3 m: o de baixo chega ao piso e o de cima nasce nele."""
    a = _Advance()
    for y in (0.0, 5000.0):
        for x in (0.0, 6000.0):
            a.pilar(3000.0 + d, (x, y, 0.0)), a.pilar(3000.0 - d, (x, y, 3000.0 + d))
        _viga(a, y, 3000.0), _viga(a, y, 6000.0)
    e = _montar(a, tmp_path)
    assert _pilar(e, 0.0, 0.0, "Topo dos blocos")[2] == "Nível 1" and _pilar(e, 0.0, 0.0, "Nível 1")[0].nasce_em == NO_PILAR
    assert _codigos(e) == []


def test_muitos_montantes_nao_sobem_a_base(tmp_path):
    a = _Advance()
    _dois_andares(a)
    for k in range(20):
        a.pilar(2980.0, (300.0 + 250.0 * k, 0.0, 3020.0))
    e = _montar(a, tmp_path)
    assert [p.cota for p in e.pavimentos] == [0.0, 3.0, 6.0] and _pilar(e, 0.0, 0.0)[1] == "Topo dos blocos"


def _revisar(e, a, pasta):
    """(revisão, edifício depois do comando)."""
    r = ri.revisar(e, la.ler_sem_marcas(_gravar(a, pasta, "novo.ifc")))
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(r.diferenca())
    return r, e


def _como_antes(e, base=0):
    """O edifício como a versão anterior o deixava: os pilares todos na base e a viga inclinada horizontal."""
    for p in e.pilares:
        p.nasce_pavimento_id, p.nasce_em = e.pavimentos[base].id, SOLO
        ids = [x.id for x in e.pavimentos]
        p.lances = [el.LancePilar(i, perfil=p.lances[0].perfil) for i in ids[base + 1:ids.index(p.morre_pavimento_id) + 1]]
    for v in (v for p in e.pavimentos for v in p.vigas):
        v.dfs_fim = None
    d = e.detalhamentos_metalicos[0]
    d.assinaturas = {i: pd.assinatura(e, x) for i, (_p, x) in ri._elementos(e).items()}
    return e


def _emendados():
    a = _Advance()
    for y in (0.0, 5000.0):
        for x in (0.0, 6000.0):
            a.pilar(3000.0, (x, y, 0.0)), a.pilar(3000.0, (x, y, 3000.0))
        _viga(a, y, 3000.0), _viga(a, y, 6000.0)
    return a


def test_edificio_ja_importado_se_acerta(tmp_path, qtbot):
    from estructo_ui.janelas.revisao_ifc import JanelaRevisaoIFC
    e = _como_antes(_montar(_emendados(), tmp_path))
    assert "C-01" in _codigos(e)
    r = ri.revisar(e, la.ler_sem_marcas(_gravar(_emendados(), tmp_path)))
    janela = JanelaRevisaoIFC("x.ifc", r)
    qtbot.addWidget(janela)
    assert not r.mudancas and len(r.refazem) == 4 and janela.barra.botao_aplicar.isEnabled() and "acerta" in janela.avisos.text()
    _r, e = _revisar(e, _emendados(), tmp_path)
    assert _codigos(e) == [] and _pilar(e, 0.0, 0.0, "Nível 1")[0].nasce_em == NO_PILAR
    assert not ri.revisar(e, la.ler_sem_marcas(_gravar(_emendados(), tmp_path))).refazem      # a segunda vez já está como o arquivo


def test_perfil_trocado_no_programa_fica_quando_so_a_leitura_mudou(tmp_path):
    e = _como_antes(_montar(_emendados(), tmp_path))
    p = next(p for p in e.pilares if len(p.lances) == 2)
    for x in p.lances:
        x.perfil = "W 250 × 73,0"
    r, e = _revisar(e, _emendados(), tmp_path)
    p, = [q for q in e.pilares if q.id == p.id]
    assert [x.perfil for x in p.lances] == ["W 250 × 73,0"] and p.nasce_em == NO_PILAR and _codigos(e) == []
    assert not any("também no arquivo" in a for a in r.avisos)
    assert p.id in pd.vencidos(e, e.detalhamentos_metalicos[0])           # o detalhe do arquivo é o do perfil antigo
    r = ri.revisar(e, la.ler_sem_marcas(_gravar(_emendados(), tmp_path)))
    assert p.id in r.mantidos and not r.refazem


@pytest.mark.parametrize("altura", [False, True])
def test_viga_inclinada_com_perfil_ou_altura_do_programa(tmp_path, altura):
    e = _como_antes(_montar(_uma_agua(200.0, False), tmp_path))
    v = e.pavimentos[-1].vigas[0]
    v.perfil = "W 410 × 38,8"
    if altura:
        v.dfs += 0.15
    dfs = v.dfs
    _r, e = _revisar(e, _uma_agua(200.0, False), tmp_path)
    v, = [x for p in e.pavimentos for x in p.vigas if x.id == v.id]
    assert v.perfil == "W 410 × 38,8" and (v.dfs == dfs and v.dfs_fim is None if altura else v.dfs_fim == pytest.approx(v.dfs - 0.2, abs=0.002))


def test_desfazer_volta_o_tipo_do_pavimento_renomeado(tmp_path):
    a = _Advance()
    for y in (0.0, 5000.0):
        for x in (0.0, 6000.0):
            a.pilar(3000.0, (x, y, 3000.0))
        _viga(a, y, 6000.0)
    e = _montar(a, tmp_path)
    r = ri.revisar(e, la.ler_sem_marcas(_gravar(_emendados(), tmp_path, "novo.ifc")))
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(r.diferenca())
    e.pavimentos[1].nome = "Mezanino"
    h.desfazer()
    assert [(p.nome, p.tipo) for p in e.pavimentos] == [("Mezanino", "Fundação"), ("Nível 1", "Cobertura")]


@pytest.mark.parametrize("de", ["horizontal", "outra altura"])
def test_revisao_leva_a_ponta_de_cima(tmp_path, de):
    e = _montar(_uma_agua(200.0 if de == "horizontal" else 500.0, False), tmp_path)
    if de == "horizontal":
        _como_antes(e)
    alto = 200.0 if de == "horizontal" else 900.0
    _r, e = _revisar(e, _uma_agua(alto, False), tmp_path)
    for p in e.pavimentos:
        for v in p.vigas:
            assert sorted((p.cota - v.dfs, p.cota - v.dfs_fim)) == pytest.approx([6.0, 6.0 + alto / 1000.0], abs=0.002)


def test_viga_inclinada_dada_pela_outra_ponta(tmp_path):
    e = _montar(_uma_agua(), tmp_path)
    for v in (v for p in e.pavimentos for v in p.vigas if v.dfs_fim is not None):
        v.pontos, v.dfs, v.dfs_fim = v.pontos[::-1], v.dfs_fim, v.dfs
    r, e = _revisar(e, _uma_agua(), tmp_path)
    vistas = 0
    for p in e.pavimentos:
        for v in p.vigas:
            if v.dfs_fim is not None:
                vistas += 1
                assert {round(q[0]): round(p.cota - d, 2) for q, d in zip(v.pontos, (v.dfs, v.dfs_fim))} == {0: 6.0, 12: 7.0}
    assert vistas == 2


@pytest.mark.parametrize("perfil", ["", "W 250 × 73,0"])
def test_apoio_que_deixa_de_valer_na_revisao(tmp_path, perfil):
    def obra(viga):
        a = _Advance()
        _dois_andares(a)
        a.pilar(3000.0, (3000.0, 2500.0, 3000.0))
        if viga:
            a.viga(4760.0, (3000.0, 120.0, 3000.0 - MEIA), z=Y, x=X, furos=False)
        else:
            a.pilar(3000.0, (3000.0, 2500.0, 0.0))
        return a
    e = _montar(obra(True), tmp_path)
    p = _pilar(e, 3.0, 2.5)[0]
    assert p.nasce_em == NA_VIGA
    p.lances[0].perfil = perfil or p.lances[0].perfil                    # trocado no programa: fica, e só o apoio muda
    esperado = p.lances[0].perfil
    _r, e = _revisar(e, obra(False), tmp_path)
    p = _pilar(e, 3.0, 2.5, "Nível 1")[0]
    assert p.nasce_em == NO_PILAR and p.lances[0].perfil == esperado and _codigos(e) == []


def test_apoio_escolhido_no_programa_fica(tmp_path):
    """O pilar sem apoio no arquivo a que o usuário deu a altura da fundação, e o que ele pôs na laje."""
    a = _Advance()
    _dois_andares(a)
    a.pilar(3000.0, (2000.0, 2500.0, 3000.0)), a.pilar(3000.0, (4000.0, 2500.0, 3000.0))
    e = _montar(a, tmp_path)
    solo, laje = _pilar(e, 2.0, 2.5)[0], _pilar(e, 4.0, 2.5)[0]
    solo.altura_fundacao, laje.nasce_em = 0.6, _NA_LAJE
    e.pavimentos[1].lajes.append(el.Laje(nome="L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 5.0), (0.0, 5.0)]))
    r = ri.revisar(e, la.ler_sem_marcas(_gravar(a, tmp_path)))
    assert not r.refazem and {p.nasce_em for p in r.lida.pilares if p.id in (solo.id, laje.id)} == {SOLO, _NA_LAJE}


def test_viga_vai_para_o_nivel_dela_quando_a_base_desce(tmp_path):
    """A versão anterior deixava as vigas de 3 m no nível de 6 m, porque lia a base em 3 m."""
    a = _Advance()
    _dois_andares(a)
    e = _montar(a, tmp_path)
    _terreo, meio, topo = e.pavimentos
    for v in meio.vigas:
        v.dfs, v.nome = 3.0, v.nome + "b"
    topo.vigas += meio.vigas
    meio.vigas = []
    e = _como_antes(e)
    _r, e = _revisar(e, a, tmp_path)
    assert [[p.cota - v.dfs for v in p.vigas] for p in e.pavimentos] == [[], [3.0, 3.0], [6.0, 6.0]] and _codigos(e) == []


def test_a_base_que_desce_leva_o_nome_e_o_tipo(tmp_path):
    """A versão anterior podia pôr a base no pé dos pilares de cima."""
    a = _Advance()
    for y in (0.0, 5000.0):
        for x in (0.0, 6000.0):
            a.pilar(3000.0, (x, y, 3000.0))
        _viga(a, y, 6000.0)
    e = _montar(a, tmp_path)
    assert [(p.nome, p.cota, p.tipo) for p in e.pavimentos] == [("Topo dos blocos", 3.0, "Fundação"), ("Nível 1", 6.0, "Cobertura")]
    r, e = _revisar(e, _emendados(), tmp_path)
    assert [(p.nome, p.cota, p.tipo) for p in e.pavimentos] == [("Topo dos blocos", 0.0, "Fundação"), ("Nível 2", 3.0, "Tipo"), ("Nível 1", 6.0, "Cobertura")]
    assert _pilar(e, 0.0, 0.0, "Nível 2")[0].nasce_em == NO_PILAR and _codigos(e) == []


# --- AS.2k: o pilar preso no lado da viga (D-4165) ----------------------------------------------------------------------
AO_LADO = 185.0                       # mm: menos que a meia mesa da viga (82,5) mais a meia seção do pilar (103 ou 108): as faces se encostam


@pytest.mark.parametrize("topos, nivel", [((3000.0, 6000.0), 1), ((3000.0, 6000.0, 9000.0), 2)])
@pytest.mark.parametrize("abaixo, y, apoio", [(150.0, AO_LADO, NA_VIGA), (0.0, AO_LADO, NA_VIGA), (-310.0, AO_LADO, NA_VIGA),
                                              (320.0, AO_LADO, SOLO), (150.0, AO_LADO + 10.0, SOLO)])
def test_pilar_preso_no_lado_da_viga(tmp_path, topos, nivel, abaixo, y, apoio):
    """O pé fica `abaixo` do fundo da viga de 310 mm (até 300 mm vale) ou à altura dela, e as faces têm de se encostar."""
    a = _Advance()
    _dois_andares(a, topos)
    pe = topos[nivel - 1] - 310.0 - abaixo
    a.pilar(topos[-1] - pe, (3000.0, y, pe))
    e = _montar(a, tmp_path)
    p, nasce, morre, _lances = _pilar(e, 3.0, y / 1000)
    assert p.nasce_em == apoio and morre == f"Nível {len(topos)}"
    if apoio == NA_VIGA:
        assert nasce == f"Nível {nivel}" and _codigos(e) == []
        assert [v.nome for v in cp.base_do_pilar(e, p, e.pavimentos[nivel])] == ["V1"]


def test_viga_de_concreto_nao_recebe_pilar_no_lado(tmp_path):
    a = _Advance()
    _dois_andares(a)
    a.pilar(3460.0, (3000.0, AO_LADO, 2540.0))
    e = _montar(a, tmp_path)
    assert _codigos(e) == []
    e.pavimentos[1].vigas[0].perfil = ""
    assert _codigos(e) == ["C-05"]


def test_reler_poe_o_pilar_na_viga_que_o_segura(tmp_path):
    """O edifício lido antes da AS.2k tinha o pilar no solo, no nível de baixo do pé."""
    a = _Advance()
    _dois_andares(a, (3000.0, 6000.0, 9000.0))
    a.pilar(3460.0, (3000.0, AO_LADO, 5540.0))
    e = _montar(a, tmp_path)
    p = _pilar(e, 3.0, AO_LADO / 1000)[0]
    p.nasce_pavimento_id, p.nasce_em, ident = e.pavimentos[1].id, SOLO, p.id
    p.lances = [el.LancePilar(x.id, perfil=p.lances[0].perfil) for x in e.pavimentos[2:]]
    d = e.detalhamentos_metalicos[0]
    d.assinaturas[ident] = pd.assinatura(e, p)
    assert _codigos(e) == ["C-05"]
    _r, e = _revisar(e, a, tmp_path)
    p, nasce, _morre, lances = _pilar(e, 3.0, AO_LADO / 1000)
    assert (p.id, nasce, p.nasce_em, lances) == (ident, "Nível 2", NA_VIGA, ["Nível 3"]) and _codigos(e) == []


@pytest.mark.parametrize("abaixo, apoio", [(150.0, NA_VIGA), (-200.0, NA_VIGA), (600.0, SOLO)])
def test_pilar_no_lado_da_viga_inclinada(tmp_path, abaixo, apoio):
    """A viga de 6 a 7 m em 12 m tem o topo a 6,75 m em x = 9 e o fundo a 6,75 − 0,31 m."""
    a = _uma_agua()
    pe = 6750.0 - 310.0 - abaixo
    a.pilar(10000.0 - pe, (9000.0, AO_LADO, pe))
    for x in (0.0, 12000.0):
        a.pilar(4000.0, (x, 2500.0, 6000.0 + x / 12.0))
    a.viga(11760.0, (120.0, 2500.0, 10000.0 - MEIA), furos=False)
    p = _pilar(_montar(a, tmp_path), 9.0, AO_LADO / 1000)[0]
    assert p.nasce_em == apoio


# --- AS.2l: o pilar no nível da base com o pé bem acima dela ------------------------------------------------------------
@pytest.mark.parametrize("pe, avisa", [(400.0, False), (1200.0, True)])
def test_pe_bem_acima_da_base_sem_nada_embaixo_avisa(tmp_path, pe, avisa):
    """Até 50 cm acima da base o pé é do calço, da chapa ou de um bloco mais alto (D-3977). Acima disso o pilar fica no solo, e a leitura diz qual."""
    a = _Advance()
    _dois_andares(a)
    a.pilar(6000.0 - pe, (3000.0, 2500.0, pe))
    e, avisos = la.edificio(_gravar(a, tmp_path), "Galpão")
    p, nasce, _morre, _lances = _pilar(e, 3.0, 2.5)
    dele = [x for x in avisos if "bem acima da base" in x]
    assert (p.nasce_em, nasce) == (SOLO, e.pavimentos[0].nome) and bool(dele) == avisa
    assert not avisa or f"{p.nome} (1,20 m)" in dele[0] and "P1 " not in dele[0]


def test_pilar_na_viga_de_cima_nao_avisa(tmp_path):
    a = _Advance()
    _dois_andares(a)
    a.pilar(3460.0, (3000.0, AO_LADO, 2540.0))
    assert not [x for x in la.edificio(_gravar(a, tmp_path), "Galpão")[1] if "bem acima da base" in x]
