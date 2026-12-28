"""AS.2m: a peça do IFC feita de vários perfis soldados que não é pilar nem viga (a treliça inteira, a escada) vira uma barra por perfil. Os arquivos são
sintéticos; os nós, os comprimentos, os pesos e as reações esperados são contas feitas aqui, a partir de onde os perfis foram postos."""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_barras_do_ifc_as2i import L40, U150, U200, X, Y, _area, _cantoneira, _junto, _ler, _peca, _pilares, _resolver, _revisar, _u
from test_ifc_advance_as2e import _Advance, _gravar

from estructo.aco import fabricacao as fb
from estructo.aplicacoes import metalica_soltas as ms
from estructo.bim import leitura_aco_ifc as la
from estructo.modelo import Obra, Projeto
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_detalhadas as pd

ACO = 7850e-9                                                            # kg/mm³
MET = "Met 60x60x3,00mm"


def _soldar(a, marca, produtos) -> None:
    """O conjunto do arquivo, com a marca em cada corpo dele."""
    f = a.f
    e = f.create_entity("IfcElementAssembly", a.novo_id(), a.dono, marca)
    f.createIfcRelAggregates(a.novo_id(), a.dono, None, None, e, produtos)
    valor = f.createIfcPropertySingleValue("Assembly Mark", None, f.createIfcLabel(marca), None)
    f.createIfcRelDefinesByProperties(a.novo_id(), a.dono, None, None, produtos, f.createIfcPropertySet(a.novo_id(), a.dono, "Aço", None, [valor]))


def _chapa(a, lados, origem, z=(0.0, 0.0, 1.0), x=X):
    from ifc_metalico_sintetico import _ret
    return a.produto("IfcPlate", "PLATE", [a.extrudar(a.secao(None, _ret(*lados[:2])), lados[2])], origem, z, x, material="A36")


def _tubo(b=60.0):
    return [(0, 0), (b, 0), (b, b), (0, b)]


# --- a treliça soldada na fábrica -------------------------------------------------------------------------------------------------
def trelica(a, diagonais=(3000.0, 4000.0), junta=True):
    """Dois pilares a 6 m, dois banzos em U a 1 m um do outro e uma diagonal de 45° a partir de cada abscissa, que para 80 mm antes de cada nó."""
    _pilares(a, (0.0, 0.0), (6000.0, 0.0))
    ps = [_peca(a, U150, _u(), (110.0, 0.0, z), (5890.0, 0.0, z), Y, nome) for z, nome in ((2500.0, "Truss_FW_Lower"), (3500.0, "Truss_FW_Upper"))]
    d = np.array([1.0, 0.0, 1.0]) / math.sqrt(2)
    for x in diagonais:
        ps.append(_peca(a, L40, _cantoneira(), np.array([x, 45.0, 2500.0]) + 80 * d, np.array([x + 1000, 45.0, 3500.0]) - 80 * d, Y, "Truss_DiagonalElement#1"))
    if junta:
        _soldar(a, "TR1", ps)


def test_a_trelica_soldada_tem_uma_barra_por_perfil(tmp_path):
    a = _Advance()
    trelica(a)
    e, avisos = _ler(a, tmp_path)
    assert sorted(b.funcao for b in e.barras_metalicas) == ["Banzo", "Banzo inferior", "Diagonal", "Diagonal"]
    for b in e.barras_metalicas:
        if b.funcao == "Diagonal":
            p, q = sorted((b.inicio, b.fim), key=lambda p: p[2])
            assert p[2] == pytest.approx(2.5, abs=1e-3) and any(_junto(p, (x, 0.0, 2.5)) and _junto(q, (x + 1, 0.0, 3.5)) for x in (3.0, 4.0))
        else:
            assert sorted(p[0] for p in (b.inicio, b.fim)) == pytest.approx([0.0, 6.0], abs=1e-3)
    d, = e.detalhamentos_metalicos
    lugar, = (x for p in d.pecas for x in p.lugares if p.marca == "TR1")
    assert set(lugar.elementos) == {b.id for b in e.barras_metalicas} and len(lugar.elementos) == 4 and not ms.tem_soltas(e)
    assert not pd.vencidos(e, d) and not [x for x in avisos if "sem marca" not in x]


def test_o_peso_da_trelica_soldada_chega_aos_pilares(tmp_path):
    a = _Advance()
    trelica(a)
    e, _avisos = _ler(a, tmp_path)
    _s, r = _resolver(e)
    barras = (2 * 6.0 * _area(_u()) + 2 * math.sqrt(2) * _area(_cantoneira())) * 7850e-6
    assert sum(q[2] for q in r.reacoes.values()) == pytest.approx((2 * 4.0 * 71.0 + barras) * 9.81e-3, rel=5e-3)


def test_soldada_ou_solta_as_barras_sao_as_mesmas(tmp_path):
    lidas = []
    for junta in (True, False):
        a = _Advance()
        trelica(a, junta=junta)
        (tmp_path / str(junta)).mkdir()
        e, _avisos = _ler(a, tmp_path / str(junta))
        lidas.append(sorted((b.perfil, b.funcao, b.inicio, b.fim, b.desloc_lateral, b.desloc_altura, b.ponta_inicio, b.ponta_fim) for b in e.barras_metalicas))
    assert lidas[0] == lidas[1] and len(lidas[0]) == 4


def test_a_fabricacao_conta_a_peca_uma_vez_com_todas_as_barras(tmp_path):
    a = _Advance()
    trelica(a)
    e, _avisos = _ler(a, tmp_path)
    m, = (m for m in fb.fabricacao(e, ()).marcas if m.marca == "TR1")
    assert m.quantidade == 1 and set(m.elementos) == {b.id for b in e.barras_metalicas}


def test_o_perfil_curto_soldado_e_ligacao(tmp_path):
    """Uma cantoneira de 70 mm, menos de duas vezes a aba de 40, não é barra."""
    a = _Advance()
    _pilares(a, (0.0, 0.0), (6000.0, 0.0))
    _soldar(a, "C1", [_peca(a, U150, _u(), (110.0, 0.0, 3000.0), (5890.0, 0.0, 3000.0), Y), _peca(a, L40, _cantoneira(), (2000.0, 45.0, 3000.0), (2070.0, 45.0, 3000.0), Y)])
    e, _avisos = _ler(a, tmp_path)
    assert [b.perfil for b in e.barras_metalicas] == ["U 150 × 50 × 2,65"]


# --- a escada -----------------------------------------------------------------------------------------------------------------------------
SOBE, LARGURA, DEGRAUS = 1500.0, 1200.0, 7                               # a longarina sobe 1,5 m em 2 m, um 3-4-5
CANTO, NIVEL = 5000.0, 3000.0


def escada(a, viga_embaixo=True):
    """Duas longarinas em U de 200, de 2,5 m de comprimento, com 300 mm em nível no topo, soldadas a sete degraus de chapa. O pedaço em nível chega ao meio da altura da
    viga do piso de cima, a 100 mm do eixo dela; o pé fica 150 mm acima do topo da de baixo, em cima da laje."""
    _pilares(a, *((x, y) for x in (CANTO - 2000.0, CANTO + 400.0) for y in (-2000.0, 3000.0)))
    a.viga(4760.0, (CANTO + 400.0, -1880.0, NIVEL - 155.0), z=Y, x=X, furos=False)
    if viga_embaixo:
        a.viga(4760.0, (CANTO - 2000.0, -1880.0, NIVEL - 155.0 - SOBE - 305.0), z=Y, x=X, furos=False)
    ps, alto = [], NIVEL - 155.0
    for y in (0.0, LARGURA):
        ps += [_peca(a, U200, _u(200.0, 100.0, 6.35), (CANTO - 2000.0, y, alto - SOBE), (CANTO, y, alto), Y),
               _peca(a, U200, _u(200.0, 100.0, 6.35), (CANTO, y, alto), (CANTO + 300.0, y, alto), Y)]
    for k in range(DEGRAUS):
        ps.append(_chapa(a, (280.0, LARGURA, 6.0), (CANTO - 1800.0 + 250 * k, LARGURA / 2, alto - 1350.0 + 187.5 * k)))
    _soldar(a, "ES1", ps)


def test_a_longarina_da_escada_segue_no_pedaco_em_nivel(tmp_path):
    a = _Advance()
    escada(a)
    e, avisos = _ler(a, tmp_path)
    assert len(e.barras_metalicas) == 4
    for y in (0.0, LARGURA / 1000):
        inclinada, nivel = sorted((b for b in e.barras_metalicas if abs(b.inicio[1] - y) < 0.01), key=lambda b: -b.comprimento)
        canto = (5.0, y, 2.845)
        assert any(_junto(canto, p) for p in (inclinada.inicio, inclinada.fim)) and any(_junto(canto, p) for p in (nivel.inicio, nivel.fim))
        pe, topo = min(inclinada.inicio, inclinada.fim), max(nivel.inicio, nivel.fim)
        assert _junto(topo, (5.4, y, 2.845)) and pe[0] == pytest.approx(3.0, abs=1e-3)              # nos eixos das duas vigas
        assert pe[2] == pytest.approx(2.845 - 1.5 - 0.150, abs=1e-3)                                # e no topo da de baixo
    kg = DEGRAUS * 280.0 * LARGURA * 6.0 * ACO
    assert any(f"ES1 ({kg:.0f} kg)" in x and "entrou como carga permanente" in x for x in avisos) and not any("solto" in x for x in avisos)
    _resolver(e)


def test_o_pe_sem_apoio_no_arquivo_sai_no_aviso(tmp_path):
    a = _Advance()
    escada(a, viga_embaixo=False)
    e, avisos = _ler(a, tmp_path)
    assert len(e.barras_metalicas) == 4 and any("lance um nó com apoio: ES1." in x for x in avisos)
    pe = min((p for b in e.barras_metalicas for p in (b.inicio, b.fim)), key=lambda p: p[2])
    assert pe[2] == pytest.approx(2.845 - 1.5, abs=1e-3)


# --- os nós que não podem se soltar --------------------------------------------------------------------------------------------
def _como_solta(tmp_path, monta) -> tuple[list, list]:
    """As barras e a descida do nó que mais desce, com 5 kN/m em cada barra, da peça soldada e dos mesmos perfis soltos no arquivo."""
    barras, descidas = [], []
    for junta in (True, False):
        a = _Advance()
        monta(a, junta)
        (tmp_path / str(junta)).mkdir()
        e, _avisos = _ler(a, tmp_path / str(junta))
        barras.append(sorted((b.perfil, *sorted((b.inicio, b.fim))) for b in e.barras_metalicas))
        for b in e.barras_metalicas:
            b.carga_permanente = 5.0
        _s, r = _resolver(e)
        descidas.append(1000 * max(abs(float(q[2])) for q in r.deslocamentos.values()))
    return barras, descidas


def _quadro(a, junta) -> None:
    """Tubos de 5,78 m × 2 m, a 110 mm do eixo dos pilares."""
    _pilares(a, (0.0, 0.0), (6000.0, 0.0))
    cantos = [(110.0, 0.0, 1000.0), (5890.0, 0.0, 1000.0), (5890.0, 0.0, 3000.0), (110.0, 0.0, 3000.0)]
    ps = [_peca(a, MET, _tubo(), p, q, Y) for p, q in zip(cantos, cantos[1:] + cantos[:1])]
    if junta:
        _soldar(a, "Q1", ps)


def test_o_quadro_soldado_se_prende_nos_pilares_pelos_quatro_cantos(tmp_path):
    (soldado, solto), (desce, desce_solto) = _como_solta(tmp_path, _quadro)
    em_nivel = [sorted((p, q)) for _perfil, p, q in soldado if abs(p[2] - q[2]) < 1e-3]
    assert sorted(tuple(p) for x in em_nivel for p in x) == [(x, 0.0, z) for x in (0.0, 6.0) for z in (1.0, 3.0)]
    assert soldado == solto and len(soldado) == 4 and desce == pytest.approx(desce_solto, rel=1e-6)


def _zigue_zague(a, junta) -> None:
    """Quatro diagonais iguais em W, a 45 mm do eixo dos banzos e a só 30 mm de cada nó: as pontas de duas quase se tocam."""
    _pilares(a, (0.0, 0.0), (6000.0, 0.0))
    ps = [_peca(a, U150, _u(), (110.0, 0.0, z), (5890.0, 0.0, z), Y, nome) for z, nome in ((2500.0, "Truss_FW_Lower"), (3500.0, "Truss_FW_Upper"))]
    for k in range(4):
        p, q = (np.array([1000.0 * (k + 1 + n), 45.0, 2500.0 if (k + n) % 2 == 0 else 3500.0]) for n in (0, 1))
        d = (q - p) / np.linalg.norm(q - p)
        ps.append(_peca(a, L40, _cantoneira(), p + 30 * d, q - 30 * d, Y, "Truss_DiagonalElement#1"))
    if junta:
        _soldar(a, "TR1", ps)


def test_as_diagonais_em_w_se_prendem_nos_banzos(tmp_path):
    (soldada, solta), (desce, desce_solta) = _como_solta(tmp_path, _zigue_zague)
    diagonais = [x for x in soldada if x[0].startswith("L")]
    assert len(diagonais) == 4 and all(p[1] == 0.0 and round(p[2], 3) in (2.5, 3.5) for _perfil, *pontas in diagonais for p in pontas)
    assert soldada == solta and desce == pytest.approx(desce_solta, rel=1e-6)


def _mao_francesa(a, junta) -> None:
    """O triângulo de tubos encostado no pilar: o montante a 140 mm do eixo dele, 600 mm de altura e 1,2 m de balanço."""
    _pilares(a, (0.0, 0.0), (6000.0, 0.0))
    cantos = [(140.0, 0.0, 2400.0), (140.0, 0.0, 3000.0), (1340.0, 0.0, 3000.0)]
    ps = [_peca(a, MET, _tubo(), p, q, Y) for p, q in zip(cantos, cantos[1:] + cantos[:1])]
    if junta:
        _soldar(a, "M1", ps)


def _patamar_em_u(a, junta) -> None:
    """A escada com o canto em cima de uma viga em U, que o arquivo traz como outra peça, 100 mm abaixo do eixo da longarina."""
    alto = NIVEL - 155.0
    _pilares(a, *((x, y) for x in (CANTO - 2000.0, CANTO, CANTO + 1400.0) for y in (-2000.0, 3000.0)))
    a.viga(4760.0, (CANTO + 1400.0, -1880.0, alto), z=Y, x=X, furos=False)
    a.viga(4760.0, (CANTO - 2000.0, -1880.0, alto - SOBE), z=Y, x=X, furos=False)
    _peca(a, U200, _u(200.0, 100.0, 6.35), (CANTO, -1890.0, alto - 100.0), (CANTO, 2890.0, alto - 100.0), X)
    for k, y in enumerate((0.0, LARGURA)):
        ps = [_peca(a, U200, _u(200.0, 100.0, 6.35), (CANTO - 2000.0, y, alto - SOBE), (CANTO, y, alto), Y),
              _peca(a, U200, _u(200.0, 100.0, 6.35), (CANTO, y, alto), (CANTO + 1300.0, y, alto), Y)]
        if junta:
            _soldar(a, f"ES{k + 1}", ps)


def test_a_mao_francesa_se_prende_no_pilar_em_cima_e_embaixo(tmp_path):
    (soldada, solta), (desce, desce_solta) = _como_solta(tmp_path, _mao_francesa)
    no_pilar = [p[2] for _perfil, *pontas in soldada for p in pontas if p[:2] == (0.0, 0.0)]
    assert soldada == solta and len(no_pilar) == 2 and max(no_pilar) - min(no_pilar) > 0.5 and desce == pytest.approx(desce_solta, rel=1e-6)


def test_o_canto_da_escada_se_apoia_na_viga_em_u(tmp_path):
    (soldada, solta), (desce, desce_solta) = _como_solta(tmp_path, _patamar_em_u)
    na_viga = [p for _perfil, *pontas in soldada for p in pontas if p[0] == 5.0 and p[2] == pytest.approx(2.745, abs=1e-3) and p[1] in (0.0, 1.2)]
    assert soldada == solta and len(na_viga) == 4 and desce == pytest.approx(desce_solta, rel=1e-6)


def test_o_perfil_que_o_programa_nao_conhece_sai_no_aviso(tmp_path):
    a = _Advance()
    _pilares(a, (0.0, 0.0), (6000.0, 0.0))
    _soldar(a, "P1", [_peca(a, U150, _u(), (110.0, 0.0, 3000.0), (5890.0, 0.0, 3000.0), Y),
                      _peca(a, "XPTO 40 ESPECIAL", _cantoneira(), (2000.0, 45.0, 3000.0), (2000.0, 45.0, 4000.0), Y)])
    e, avisos = _ler(a, tmp_path)
    assert len(e.barras_metalicas) == 1 and any("XPTO 40 ESPECIAL (1)" in x for x in avisos)


def test_o_pe_em_nivel_sem_apoio_tambem_sai_no_aviso(tmp_path):
    a = _Advance()
    _pilares(a, *((CANTO + 400.0, y) for y in (-2000.0, 3000.0)))
    a.viga(4760.0, (CANTO + 400.0, -1880.0, NIVEL - 155.0), z=Y, x=X, furos=False)
    alto, ps = NIVEL - 155.0, []
    for y in (0.0, LARGURA):
        pontos = [(CANTO - 2300.0, y, alto - SOBE), (CANTO - 2000.0, y, alto - SOBE), (CANTO, y, alto), (CANTO + 300.0, y, alto)]
        ps += [_peca(a, U200, _u(200.0, 100.0, 6.35), p, q, Y) for p, q in zip(pontos, pontos[1:])]
    _soldar(a, "ES1", ps)
    e, avisos = _ler(a, tmp_path)
    assert len(e.barras_metalicas) == 6 and any("lance um nó com apoio: ES1." in x for x in avisos)


# --- a revisão do arquivo ---------------------------------------------------------------------------------------------------------------------
def test_a_revisao_sem_uma_diagonal_guarda_o_que_e_das_outras(tmp_path):
    a = _Advance()
    trelica(a)
    e, _avisos = _ler(a, tmp_path)
    r = _revisar(e, str(tmp_path / "advance.ifc"))
    assert not r.mudancas and not r.refazem and not r.muda
    sai, fica = sorted((b for b in e.barras_metalicas if b.funcao == "Diagonal"), key=lambda b: min(b.inicio, b.fim))
    for k, b in enumerate(e.barras_metalicas):
        b.carga_permanente, b.nome = 1.0 + k, f"X{k}"
    eram = {b.id: (b.nome, b.carga_permanente, b.perfil, b.funcao) for b in e.barras_metalicas}
    novo = _Advance()
    trelica(novo, diagonais=(4000.0,))
    r = _revisar(e, _gravar(novo, tmp_path, "r1.ifc"))
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(r.diferenca())
    agora = {b.id: (b.nome, b.carga_permanente, b.perfil, b.funcao) for b in h.projeto.edificios[0].barras_metalicas}
    assert agora == {i: v for i, v in eram.items() if i != sai.id} and fica.id in agora
    d = h.projeto.edificios[0].detalhamentos_metalicos[0]
    assert not pd.vencidos(h.projeto.edificios[0], d)


def test_edificio_lido_antes_ganha_as_barras_da_peca_soldada(tmp_path):
    a = _Advance()
    trelica(a)
    crua = la.ler_sem_marcas(_gravar(a, tmp_path))
    crua.barras = []
    e = la.montar(la.dar_marcas(crua), "Obra")[0]
    r = _revisar(e, str(tmp_path / "advance.ifc"))
    assert not r.mudancas and r.trocam == 1
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(r.diferenca())
    assert len(h.projeto.edificios[0].barras_metalicas) == 4


@pytest.mark.parametrize("fim, perfil", [(5890.0, U200), (8890.0, U150)])
def test_o_banzo_que_troca_de_perfil_ou_cresce_continua_o_mesmo(tmp_path, fim, perfil):
    def monta(a, fim, perfil) -> None:
        _pilares(a, (0.0, 0.0), (6000.0, 0.0), (9000.0, 0.0))
        secao = _u() if perfil == U150 else _u(200.0, 100.0, 6.35)
        _soldar(a, "TR1", [_peca(a, perfil, secao, (110.0, 0.0, z), (fim, 0.0, z), Y, nome) for z, nome in ((2500.0, "Truss_FW_Lower"), (3500.0, "Truss_FW_Upper"))])
    a, novo = _Advance(), _Advance()
    monta(a, 5890.0, U150)
    e, _avisos = _ler(a, tmp_path)
    for k, b in enumerate(e.barras_metalicas):
        b.carga_permanente = 1.0 + k
    eram = {b.id: (b.carga_permanente, b.funcao) for b in e.barras_metalicas}
    monta(novo, fim, perfil)
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(_revisar(e, _gravar(novo, tmp_path, "r1.ifc")).diferenca())
    assert {b.id: (b.carga_permanente, b.funcao) for b in h.projeto.edificios[0].barras_metalicas} == eram


def test_a_travessa_que_sai_nao_da_a_carga_dela_a_que_cresceu(tmp_path):
    """Duas travessas na mesma reta, de 1 a 3 m e de 3 a 4,5 m: a primeira sai e a segunda cresce até 5 m."""
    def monta(a, travessas) -> None:
        _pilares(a, (0.0, 0.0), (6000.0, 0.0))
        ps = [_peca(a, U150, _u(), (110.0, 0.0, z), (5890.0, 0.0, z), Y) for z in (2500.0, 3500.0)]
        _soldar(a, "Q1", [*ps, *(_peca(a, MET, _tubo(), (x, 0.0, 2560.0), (x, 0.0, 3440.0), Y) for x in (1000.0, 3000.0, 4500.0, 5000.0)),
                          *(_peca(a, MET, _tubo(), (p + 40, 0.0, 3000.0), (q - 40, 0.0, 3000.0), Y) for p, q in travessas)])
    a, novo = _Advance(), _Advance()
    monta(a, [(1000.0, 3000.0), (3000.0, 4500.0)])
    e, _avisos = _ler(a, tmp_path)
    sai, fica = sorted((b for b in e.barras_metalicas if b.inicio[2] == b.fim[2] == pytest.approx(3.0)), key=lambda b: min(b.inicio, b.fim))
    sai.carga_permanente, fica.carga_permanente = 1.0, 2.0
    monta(novo, [(3000.0, 5000.0)])
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(_revisar(e, _gravar(novo, tmp_path, "r1.ifc")).diferenca())
    agora = {b.id: b for b in h.projeto.edificios[0].barras_metalicas}
    assert sai.id not in agora and agora[fica.id].carga_permanente == 2.0 and agora[fica.id].comprimento == pytest.approx(2.0, abs=1e-3)


# --- o 3D ---------------------------------------------------------------------------------------------------------------------------------------
def test_no_3d_cada_perfil_e_o_da_barra_dele(tmp_path):
    from estructo.aplicacoes import metalica_3d as m3
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.geometria.solidos import solidos_do_edificio
    a = _Advance()
    trelica(a)
    e, _avisos = _ler(a, tmp_path)
    detalhe = m3.montar(md.montar(e, (), fb.fabricacao(e, ())), solidos_do_edificio(e))
    pecas = [p for p in detalhe.solidos if p.tipo != m3.TIPO_PARAFUSOS and p.elemento_id in {b.id for b in e.barras_metalicas}]
    assert len(pecas) == 4 == len({p.elemento_id for p in pecas})
    for b in e.barras_metalicas:
        p, = (p for p in pecas if p.elemento_id == b.id)
        v = np.array(p.vertices)
        meio, certo = (v.min(0) + v.max(0)) / 2, (np.array(b.inicio) + b.fim) / 2
        assert np.linalg.norm(meio - certo) < 0.06                       # a diagonal está 45 mm ao lado do eixo do banzo


def test_a_lista_de_pecas_com_perfil_fora_do_catalogo(tmp_path):
    """A longarina da escada vem no arquivo com um perfil que só ele tem: a peça sai na lista com esse nome e o peso dos perfis e dos degraus."""
    from estructo.aplicacoes import listas_aco as li
    a = _Advance()
    escada(a)
    e, _avisos = _ler(a, tmp_path)
    p, = (p for p in li.pecas(e, ()) if p.marca == "ES1")
    assert p.perfil == "U 200x100x6,35mm" and set(p.ids) <= {b.id for b in e.barras_metalicas}
    longarinas = 2 * (2500.0 + 300.0) * _area(_u(200.0, 100.0, 6.35)) * ACO
    assert p.peso == pytest.approx(longarinas + DEGRAUS * 280.0 * LARGURA * 6.0 * ACO, rel=0.01)
