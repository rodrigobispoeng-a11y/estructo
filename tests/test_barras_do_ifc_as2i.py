"""AS.2i: as treliças, as terças e as outras peças de um perfil só do IFC viram barras do modelo e entram no pórtico. Os arquivos são sintéticos; os nós, os
comprimentos, os pesos e os esforços esperados são contas feitas aqui, a partir de onde as peças foram postas."""
from __future__ import annotations

import copy
import math

import numpy as np
import pytest
from test_ifc_advance_as2e import VIGA, X, Y, _Advance, _gravar
from test_pecas_soltas_3d_as2g import TERCAS, _u, galpao

from estructo.aco import fabricacao as fb
from estructo.analitico import barras_soltas, cargas, portico
from estructo.analitico.solver import snapshot as ss
from estructo.aplicacoes import metalica_soltas as ms
from estructo.aplicacoes import revisar_ifc as ri
from estructo.bim import barras_do_ifc as bi
from estructo.bim import leitura_aco_ifc as la
from estructo.modelo import Obra, Projeto
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import consistencia_planta as cp
from estructo.modelo import elementos as el
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import perfis_metalicos as pf

U150, U200, L40 = "U 150x50x2,65mm", "U 200x100x6,35mm", "L 40x40x2,00mm"


def _meio(contorno):
    """O contorno com o meio da caixa dele na origem."""
    c = np.array(contorno, float)
    return [tuple(p) for p in (c - (c.min(0) + c.max(0)) / 2).tolist()]


def _cantoneira(b=40.0, t=2.0):
    return [(0, 0), (b, 0), (b, t), (t, t), (t, b), (0, b)]


def _area(contorno) -> float:
    c = np.array(contorno, float)
    q = np.roll(c, -1, 0)
    return abs(float((c[:, 0] * q[:, 1] - q[:, 0] * c[:, 1]).sum()) / 2)


def _peca(a, secao, contorno, p, q, lado, nome="Truss_Element", classe="IfcMember"):
    """O perfil com o meio da caixa da seção na reta de `p` a `q` (mm); `lado`: para onde vai o x do contorno."""
    d = np.subtract(q, p)
    n = float(np.linalg.norm(d))
    return a.produto(classe, nome, [a.extrudar(a.secao(secao, _meio(contorno)), n)], tuple(p), tuple(d / n), lado, secao, material="A36")


def _brep(a, secao, aneis, nome="Truss_Element", classe="IfcMember"):
    """O sólido de faces planas nas coordenadas do mundo, de seção em seção, como sai a peça calandrada."""
    f, n = a.f, len(aneis[0])
    pts = [[a.pt(*map(float, p)) for p in anel] for anel in aneis]

    def face(laco):
        return f.createIfcFace([f.createIfcFaceOuterBound(f.createIfcPolyLoop(laco), True)])
    faces = [face(pts[0][::-1]), face(pts[-1])]
    faces += [face([b[k], b[(k + 1) % n], c[(k + 1) % n], c[k]]) for b, c in zip(pts, pts[1:]) for k in range(n)]
    return a.produto(classe, nome, [f.createIfcFacetedBrep(f.createIfcClosedShell(faces))], perfil=secao, material="A36", tipo="Brep")


def _pilares(a, *lugares, alto=4000.0):
    for x, y in lugares:
        a.pilar(alto, (x, y, 0.0))


def _ler(a, pasta):
    crua = la.ler_sem_marcas(_gravar(a, pasta))
    e, avisos = la.montar(la.dar_marcas(crua), "Obra")
    return e, avisos


def _resolver(e, caso="PP"):
    p = Projeto(obra=Obra("T"), edificios=[e])
    s = portico.gerar(p, e)
    assert not [d for d in s.diagnosticos if d.gravidade == "erro"], s.diagnosticos
    s = cargas.carregar_portico(p, e, s)
    return s, ss.resolver_snapshot(s, caso)


def _junto(p, q, tol=0.001) -> bool:
    return math.dist(p, q) < tol


# --- a treliça ------------------------------------------------------------------------------------------------------------
def trelica(a):
    """Dois pilares a 6 m, dois banzos em U a 1 m um do outro e uma diagonal a 45° soldada no lado deles, que para 80 mm antes de cada nó."""
    _pilares(a, (0.0, 0.0), (6000.0, 0.0))
    for z in (2500.0, 3500.0):
        _peca(a, U150, _u(), (110.0, 0.0, z), (5890.0, 0.0, z), Y, "Truss_FW_Lower" if z < 3000 else "Truss_FW_Upper")
    d = np.array([1.0, 0.0, 1.0]) / math.sqrt(2)
    p, q = np.array([3000.0, 45.0, 2500.0]) + 80 * d, np.array([4000.0, 45.0, 3500.0]) - 80 * d
    _peca(a, L40, _cantoneira(), p, q, Y, "Truss_DiagonalElement#1")


def test_a_trelica_vai_de_no_a_no_e_o_perfil_fica_no_lugar(tmp_path):
    a = _Advance()
    trelica(a)
    e, _avisos = _ler(a, tmp_path)
    por = {b.funcao: b for b in e.barras_metalicas}
    assert sorted(por) == ["Banzo", "Banzo inferior", "Diagonal"] and [b.perfil for b in por.values()].count("U 150 × 50 × 2,65") == 2
    d = por["Diagonal"]
    assert d.perfil == "L 40 × 40 × 2,00"                               # não está no catálogo: veio do nome no arquivo
    pontas = sorted((d.inicio, d.fim), key=lambda p: p[2])
    assert _junto(pontas[0], (3.0, 0.0, 2.5)) and _junto(pontas[1], (4.0, 0.0, 3.5))
    assert math.hypot(d.desloc_lateral, d.desloc_altura) == pytest.approx(0.045, abs=1e-3)
    assert (d.ponta_inicio, d.ponta_fim) == pytest.approx((-0.08, -0.08), abs=1e-3)
    for nome, z in (("Banzo inferior", 2.5), ("Banzo", 3.5)):
        assert sorted(p[0] for p in (por[nome].inicio, por[nome].fim)) == pytest.approx([0.0, 6.0], abs=1e-3)
        assert {round(p[2], 3) for p in (por[nome].inicio, por[nome].fim)} == {z}
    assert not any(b.articulada_inicio or b.articulada_fim for b in por.values())


def test_o_perfil_da_barra_ocupa_o_lugar_da_peca_do_arquivo(tmp_path):
    """Os cantos do sólido da barra no 3D caem nos cantos da peça extrudada: 1 mm na seção, com a alma do U e o canto da cantoneira no lado certo."""
    from estructo.geometria.solidos import solidos_do_edificio
    a = _Advance()
    trelica(a)
    e, _avisos = _ler(a, tmp_path)
    solidos = solidos_do_edificio(e)
    for p in e.detalhamentos_metalicos[0].pecas:
        for x in p.lugares:
            if x.elemento_id in {b.id for b in e.barras_metalicas}:
                real = np.array([q for f in p.partes[0].faces for q in f], float) @ x.R.T / 1000 + np.array(x.origem) / 1000
                s, = solidos[x.elemento_id]
                longe = np.linalg.norm(real[:, None] - np.array(s.vertices)[None], axis=2).min(1)
                assert longe.max() < 0.004, p.partes[0].nome                # a dobra do U é arredondada no perfil e viva no arquivo


def test_o_peso_da_trelica_chega_aos_pilares(tmp_path):
    a = _Advance()
    trelica(a)
    e, _avisos = _ler(a, tmp_path)
    _s, com = _resolver(e)
    pilares = 2 * 4.0 * 71.0 * 9.81e-3
    barras = (2 * 6.0 * _area(_u()) + math.sqrt(2) * _area(_cantoneira())) * 7850e-6 * 9.81e-3
    assert sum(r[2] for r in com.reacoes.values()) == pytest.approx(pilares + barras, rel=5e-3)
    assert barras > 0.05 * pilares


# --- a terça ----------------------------------------------------------------------------------------------------------------
def tercas(a):
    """Duas vigas a 5 m uma da outra e uma terça por cima delas, com 50 mm de sobra em cada ponta."""
    _pilares(a, (0.0, 0.0), (6000.0, 0.0), (0.0, 5000.0), (6000.0, 5000.0))
    for y in (0.0, 5000.0):
        a.viga(5760.0, (120.0, y, 3845.0), furos=False)                 # o topo em 4000
    _peca(a, U150, _u(), (3000.0, -50.0, 4075.0), (3000.0, 5050.0, 4075.0), X, "Purlin#1")


def test_a_terca_e_biapoiada_nas_vigas(tmp_path):
    a = _Advance()
    tercas(a)
    e, _avisos = _ler(a, tmp_path)
    t, = e.barras_metalicas
    assert (t.funcao, t.articulada_inicio, t.articulada_fim) == ("Terça", True, True)
    assert sorted(p[1] for p in (t.inicio, t.fim)) == pytest.approx([0.0, 5.0], abs=1e-3) and t.ponta_inicio == pytest.approx(0.05, abs=1e-3)
    s, r = _resolver(e)
    b, = (b for b in s.barras if b.origem[0].elemento_id == t.id and b.origem[0].motivo == barras_soltas.MOTIVO)
    f, metade = r.esforcos[b.id], _area(_u()) * 7850e-6 * 9.81e-3 * 5.0 / 2                        # q·L/2 em cada ponta e nenhum momento
    assert (abs(f[2]), abs(f[8])) == pytest.approx((metade, metade), rel=0.03) and max(abs(f[k]) for k in (4, 5, 10, 11)) < 1e-6


# --- a viga deitada do anel ---------------------------------------------------------------------------------------------------
def deitada(a):
    """Um I com a alma na horizontal, de pilar a pilar a 30° dos eixos, gravado como faces nas coordenadas do mundo."""
    c30, s30 = math.cos(math.radians(30)), 0.5
    _pilares(a, (0.0, 0.0), (6000 * c30, 6000 * s30), (0.0, 5000.0), (6000 * c30, 5000.0 + 6000 * s30))
    a.viga(5760.0, (120 * c30, 5000 + 120 * s30, 3845.0), z=(c30, s30, 0.0), x=(-s30, c30, 0.0), furos=False)
    h, b, tw, tf = 310.0, 165.0, 5.8, 9.7
    perfil = [(-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, tf - h / 2), (tw / 2, tf - h / 2), (tw / 2, h / 2 - tf), (b / 2, h / 2 - tf), (b / 2, h / 2),
              (-b / 2, h / 2), (-b / 2, h / 2 - tf), (-tw / 2, h / 2 - tf), (-tw / 2, tf - h / 2), (-b / 2, tf - h / 2)]
    d, n = np.array([c30, s30, 0.0]), np.array([-s30, c30, 0.0])
    _brep(a, VIGA, [[d * s + n * v + np.array([0, 0, 3000.0 + u]) for u, v in perfil] for s in (110.0, 5890.0)], "Ring_Beam")


def test_o_i_deitado_e_barra_apoiada_nos_pilares(tmp_path):
    a = _Advance()
    deitada(a)
    e, _avisos = _ler(a, tmp_path)
    assert sum(len(p.vigas) for p in e.pavimentos) == 1                 # a de alma em pé continua viga
    b, = e.barras_metalicas
    pontas = sorted((b.inicio, b.fim))
    assert _junto(pontas[0], (0.0, 0.0, 3.0)) and _junto(pontas[1], (6 * math.cos(math.radians(30)), 3.0, 3.0))
    altura = bm.eixos_locais(b.inicio, b.fim, b.angulo)[2]
    assert abs(altura[2]) < 1e-6 and not [x for x in cp.ocorrencias(e) if x.codigo == "C-04"]


# --- a curva e a ponta livre ------------------------------------------------------------------------------------------------------
def test_a_peca_curva_e_uma_barra_por_trecho(tmp_path):
    """Raio de 10 m e 60°: a corda que se afasta 5 mm do arco cobre 2·arccos(1 − 5/10000) = 3,62°, e cabem 17 iguais."""
    raio, giro = 10000.0, math.radians(60)
    a = _Advance()
    _pilares(a, *((raio * math.cos(t), raio * math.sin(t)) for t in (0.0, giro)))
    aneis = []
    for t in np.linspace(math.radians(0.7), giro - math.radians(0.7), 41):
        r = np.array([math.cos(t), math.sin(t), 0.0])
        aneis.append([r * (raio + x) + np.array([0, 0, 3000.0 + z]) for x, z in _meio(_u())])
    _brep(a, U150, aneis)
    e, _avisos = _ler(a, tmp_path)
    n = math.ceil(giro / (2 * math.acos(1 - bi.FLECHA / raio)))
    assert n == 17 and len(e.barras_metalicas) == n
    assert all(math.hypot(*p[:2]) == pytest.approx(raio / 1000, abs=2e-3) and p[2] == pytest.approx(3.0, abs=1e-3)
               for b in e.barras_metalicas for p in (b.inicio, b.fim))
    assert all(b.fim == c.inicio for b, c in zip(e.barras_metalicas, e.barras_metalicas[1:]))
    lugar, = (x for p in e.detalhamentos_metalicos[0].pecas for x in p.lugares if x.outros)
    assert lugar.elementos == tuple(b.id for b in e.barras_metalicas)


def anel_na_ponta(a):
    """Um balanço em U de 200 e, na ponta livre dele, uma peça mais leve que passa inteira entre dois pilares."""
    _pilares(a, (0.0, 0.0), (3000.0, -3000.0), (3000.0, 3000.0))
    _peca(a, U200, _u(200.0, 100.0, 6.35), (110.0, 0.0, 3000.0), (2960.0, 0.0, 3000.0), Y)
    _peca(a, U150, _u(), (3000.0, -2890.0, 3000.0), (3000.0, 2890.0, 3000.0), X)


def test_a_peca_leve_que_passa_pela_ponta_do_balanco_ganha_no(tmp_path):
    a = _Advance()
    anel_na_ponta(a)
    e, _avisos = _ler(a, tmp_path)
    pesada, = (b for b in e.barras_metalicas if b.perfil.startswith("U 200"))
    leves = [b for b in e.barras_metalicas if b is not pesada]
    ponta = max((pesada.inicio, pesada.fim))
    assert len(leves) == 2 and _junto(ponta, (3.0, 0.0, 3.0), 0.002) and all(ponta in (b.inicio, b.fim) for b in leves)
    assert sum(b.comprimento for b in leves) == pytest.approx(6.0, abs=2e-3)


def test_dois_perfis_lado_a_lado_ficam_na_mesma_linha(tmp_path):
    a = _Advance()
    _pilares(a, (0.0, 0.0), (6000.0, 0.0))
    for lado in (1.0, -1.0):                                              # costas com costas, com 10 mm de chapa no meio
        _peca(a, U150, _u(), (110.0, 30.0 * lado, 3000.0), (5890.0, 30.0 * lado, 3000.0), (0.0, lado, 0.0))
    e, _avisos = _ler(a, tmp_path)
    x, y = e.barras_metalicas
    assert {x.inicio, x.fim} == {y.inicio, y.fim} and sorted({x.inicio, x.fim}) == [(0.0, 0.0, 3.0), (6.0, 0.0, 3.0)]
    assert abs(x.desloc_lateral) == pytest.approx(0.03, abs=1e-3) and abs(x.desloc_lateral + y.desloc_lateral) < 1e-3
    s, r = _resolver(e)
    peso = (2 * 6.0 * _area(_u()) * 7850e-6 + 2 * 4.0 * 71.0) * 9.81e-3
    assert sum(q[2] for q in r.reacoes.values()) == pytest.approx(peso, rel=5e-3)


@pytest.mark.parametrize("nome, certo", [("L 40x40x2,00mm", ("L 40 × 40 × 2,00", 40, 40, 2)), ("Ue 400x75x25x4,75mm", ("Ue 400 × 75 × 25 × 4,75", 400, 75, 4.75)),
                                         ("Met 40x40x1,50mm", ("TQ 40 × 1,50", 40, 40, 1.5)), ("Chapa dobrada", None), ("L 40", None)])
def test_perfil_pela_designacao(nome, certo):
    p = bi.perfil_do_nome(nome)
    assert (p and (p.nome, p.h or p.b, p.b, p.tw or p.tf)) == certo


# --- o galpão inteiro -----------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def arquivo(tmp_path_factory):
    a = _Advance()
    n = galpao(a)
    return _gravar(a, tmp_path_factory.mktemp("as2i")), n


@pytest.fixture
def lido(arquivo):
    e, avisos = la.edificio(arquivo[0], "Galpão")
    return e, arquivo[1], avisos


def test_o_galpao_inteiro_entra_na_analise(lido):
    e, n, avisos = lido
    assert len(e.barras_metalicas) == n and not ms.tem_soltas(e) and not any("não se ligam" in x for x in avisos)
    assert not pd.vencidos(e, e.detalhamentos_metalicos[0])
    _s, r = _resolver(e)

    def kn_m(perfil) -> float:
        p = pf.perfil(perfil)
        return (p.area * 0.785 or p.massa) * 9.81e-3                          # área em cm²; a tabela dos dobrados só dá a massa
    peso = sum(kn_m(b.perfil) * b.comprimento for b in e.barras_metalicas)
    vigas = sum(kn_m(v.perfil) * math.dist(*v.pontos) for p in e.pavimentos for v in p.vigas)
    altos = {p.id: p.cota for p in e.pavimentos}
    pilares = kn_m("W 200 × 71,0") * sum(altos[p.morre_pavimento_id] - altos[p.nasce_pavimento_id] for p in e.pilares)
    assert sum(q[2] for q in r.reacoes.values()) == pytest.approx(peso + vigas + pilares, rel=5e-3)


def test_a_fabricacao_conta_cada_peca_uma_vez(lido):
    e, n, _avisos = lido
    f = fb.fabricacao(e, ())
    das_barras = [m for m in f.barras if m.marca]
    assert sum(len(m.pecas) for m in das_barras) == n
    b = e.barras_metalicas[0]
    b.fim = (*b.fim[:2], b.fim[2] + 0.3)                                 # mudada no programa: sai do detalhe do arquivo e segue os critérios
    f = fb.fabricacao(e, ())
    assert sum(len(m.pecas) for m in f.barras) == n and any(b.nome in x and "agora seguem os critérios" in x for x in f.avisos)


def test_girar_mover_e_copiar_o_edificio_mantem_o_detalhe(lido):
    e, _n, _avisos = lido
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(cm.transformar_edificio(e, 3.0, -2.0, 0.4))
    e = h.projeto.edificios[0]
    assert not pd.vencidos(e, e.detalhamentos_metalicos[0])
    copia = copy.deepcopy(e)
    el.religar_elementos(copia, {p.id: p.id for p in copia.pavimentos})
    d = copia.detalhamentos_metalicos[0]
    assert not pd.vencidos(copia, d) and {b.id for b in copia.barras_metalicas} == {i for p in d.pecas for x in p.lugares for i in x.elementos} & {
        b.id for b in copia.barras_metalicas} and not {b.id for b in copia.barras_metalicas} & {b.id for b in e.barras_metalicas}


def _revisar(e, caminho):
    crua = la.ler_sem_marcas(caminho)
    return ri.revisar(e, crua, ri.encaixe(e, crua))


def test_reler_o_mesmo_arquivo_nao_mexe_nas_barras(lido, arquivo):
    e, _n, _avisos = lido
    r = _revisar(e, arquivo[0])
    assert not r.mudancas and not r.refazem and not r.muda
    d = r.diferenca()
    assert not d.criados and not d.apagados and [x.tipo for x in d.alterados] == ["DetalhamentoMetalico"]


def test_edificio_lido_antes_ganha_as_barras_e_desfaz(arquivo):
    crua = la.ler_sem_marcas(arquivo[0])
    crua.barras = []
    e = la.montar(la.dar_marcas(crua), "Galpão")[0]
    r = _revisar(e, arquivo[0])
    assert not r.mudancas and r.trocam == arquivo[1] and r.muda and any("entram na análise como barras" in x for x in r.avisos)
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(r.diferenca())
    e = h.projeto.edificios[0]
    assert len(e.barras_metalicas) == arquivo[1] == len({b.nome for b in e.barras_metalicas}) and not pd.vencidos(e, e.detalhamentos_metalicos[0])
    h.desfazer()
    assert not h.projeto.edificios[0].barras_metalicas and ms.tem_soltas(h.projeto.edificios[0])


def test_a_revisao_move_uma_terca_e_guarda_o_que_e_do_programa(lido, arquivo, tmp_path):
    import ifcopenshell
    e, n, _avisos = lido
    ordem = sorted((b for b in e.barras_metalicas if b.perfil.startswith("U ")), key=lambda b: b.inicio[0])
    assert len(ordem) == TERCAS
    move, muda = ordem[4], ordem[2]
    move.carga_permanente, move.nome = 1.5, "TX"
    muda.carga_variavel, muda.fim = 0.7, (muda.fim[0], muda.fim[1] + 0.4, muda.fim[2])             # mudada no programa e igual no arquivo
    novo = ifcopenshell.open(arquivo[0])
    produtos = [p for p in novo.by_type("IfcMember") if p.Description == U150]
    alvo = min(produtos, key=lambda p: abs(p.ObjectPlacement.RelativePlacement.Location.Coordinates[0] - 6000.0))
    o = alvo.ObjectPlacement.RelativePlacement.Location
    o.Coordinates = (o.Coordinates[0], o.Coordinates[1], o.Coordinates[2] + 40.0)
    sai = min(produtos, key=lambda p: p.ObjectPlacement.RelativePlacement.Location.Coordinates[0])
    novo.remove(sai)
    novo.write(str(tmp_path / "r1.ifc"))
    r = _revisar(e, str(tmp_path / "r1.ifc"))
    assert sorted(m.o_que for m in r.mudancas) == [ri.LUGAR, ri.SAIU] and r.mantidos == {muda.id}
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    antes, fim = np.mean(bm.eixo_montado(move), axis=0), muda.fim
    h.executar(r.diferenca())
    e = h.projeto.edificios[0]
    por = {b.id: b for b in e.barras_metalicas}
    assert len(por) == n - 1 and ordem[0].id not in por
    x = por[move.id]
    real = np.mean(bm.eixo_montado(x), axis=0)
    assert (x.nome, x.carga_permanente) == ("TX", 1.5) and real == pytest.approx(antes + (0.0, 0.0, 0.04), abs=2e-3)
    assert por[muda.id].fim == fim and por[muda.id].carga_variavel == 0.7 and pd.vencidos(e, e.detalhamentos_metalicos[0]) == {muda.id}


def test_a_viga_que_agora_se_le_como_barra(tmp_path):
    """O I deitado saía como viga na leitura anterior: atualizar troca a viga pela barra, sem dizer que a peça mudou."""
    a = _Advance()
    deitada(a)
    e, _avisos = _ler(a, tmp_path)
    b, = e.barras_metalicas
    e.barras_metalicas.clear()
    d = e.detalhamentos_metalicos[0]
    peca, lugar = next((p, x) for p in d.pecas for x in p.lugares if x.elemento_id == b.id)
    pav = e.pavimentos[-1]
    v = el.Viga(nome="V9", perfil=b.perfil, pontos=[b.inicio[:2], b.fim[:2]], dfs=pav.cota - 3.0)
    pav.vigas.append(v)
    peca.elemento, lugar.elemento_id = pd.VIGA, v.id
    d.assinaturas = {i: s for i, s in d.assinaturas.items() if i != b.id} | {v.id: pd.assinatura(e, v)}
    r = _revisar(e, str(tmp_path / "advance.ifc"))
    assert not r.mudancas and r.trocam == 1
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(r.diferenca())
    e = h.projeto.edificios[0]
    assert v.id not in {x.id for p in e.pavimentos for x in p.vigas} and len(e.barras_metalicas) == 1 and not pd.vencidos(e, e.detalhamentos_metalicos[0])


def test_os_perfis_do_arquivo_vao_com_o_projeto(lido, tmp_path):
    """Gravado e aberto noutro programa sem eles, o projeto traz as cantoneiras que o catálogo não tem."""
    from estructo.aco import biblioteca as bb
    from estructo.modelo import validar
    from estructo.modelo.arquivo_provisorio import abrir, salvar
    e, n, _avisos = lido
    p = Projeto(obra=Obra("T"), edificios=[e])
    salvar(p, tmp_path / "p.estructo")
    try:
        bb.assumir(None)
        outro = abrir(tmp_path / "p.estructo")
        outro = outro[0] if isinstance(outro, tuple) else outro
        bb.assumir(outro)
        assert {x["nome"] for x in outro.perfis_proprios} == {"L 50 × 50 × 3,00"} and len(outro.edificios[0].barras_metalicas) == n
        assert not [x for x in validar(outro) if "perfil" in x.mensagem.lower()]
        lugares = [x for q in outro.edificios[0].detalhamentos_metalicos[0].pecas for x in q.lugares if x.elementos]
        assert all(isinstance(x.outros, tuple) for x in lugares)
    finally:
        bb.assumir(None)


def test_o_no_a_milimetros_do_nivel_nao_parte_o_pilar(tmp_path):
    a = _Advance()
    trelica(a)
    e, _avisos = _ler(a, tmp_path)
    cota = max(p.cota for p in e.pavimentos)
    b = next(b for b in e.barras_metalicas if b.funcao == "Banzo")
    b.inicio, b.fim = ((*p[:2], cota - 0.0004) for p in (b.inicio, b.fim))
    s, _r = _resolver(e)
    nos = {n.id: (n.x, n.y, n.z) for n in s.nos}
    assert min(math.dist(nos[x.no_i], nos[x.no_j]) for x in s.barras) > 0.05


def test_na_janela_o_ifc_entra_com_as_barras(arquivo, qtbot, monkeypatch):
    from estructo.modelo import ERRO, validar
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.principal import edificio_do_ifc
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(Projeto(obra=Obra("T")))
    monkeypatch.setattr(edificio_do_ifc, "conferir", lambda _j, _a, resultado, _u: resultado.edificio.nome)       # IFC.1: a prévia, aceita
    assert edificio_do_ifc.importar(j, arquivo[0])
    e = j.projeto.edificios[-1]
    assert len(e.barras_metalicas) == arquivo[1] and f"{arquivo[1]} barras" in j.statusBar().currentMessage()
    assert not [x for x in validar(j.projeto) if x.severidade == ERRO and "barra" in x.mensagem.lower()]


def test_a_peca_cortada_em_meia_esquadria_fecha_como_solido(tmp_path):
    """O U com as dobras em arco e as pontas a 45°: os cantos do corte, que o arquivo arredonda, não separam as faces. O volume é área × comprimento médio."""
    from estructo.aco import conferencia_modelo as cf
    c, r = _meio(_u()), 6.0
    arco = [(c[0][0] + r * (1 - math.cos(t)), c[0][1] + r * (1 - math.sin(t))) for t in np.linspace(0, math.pi / 2, 7)]            # a dobra de baixo
    perfil = [*arco, *c[1:]]
    a = _Advance()
    _pilares(a, (0.0, 0.0), (6000.0, 0.0))
    # a meia-esquadria leva cada ponto da seção ao plano inclinado
    _brep(a, U150, [[(s + k * x, x, 3000.0 + z) for x, z in perfil] for s, k in ((110.3, 1.0), (5889.7, -1.0))])
    e, _avisos = _ler(a, tmp_path)
    parte, = (p.partes[0] for p in e.detalhamentos_metalicos[0].pecas if p.lugares[0].elemento_id == e.barras_metalicas[0].id)
    # cada canto arredondado de um jeito em cada face, como na volta pelo plano dela
    faces = [[tuple(v + 0.01 * ((i + k) % 2) for v in p) for i, p in enumerate(f)] for k, f in enumerate(parte.faces)]
    q = np.array(perfil)
    n = np.roll(q, -1, 0)
    cruz = q[:, 0] * n[:, 1] - n[:, 0] * q[:, 1]
    area, cx = cruz.sum() / 2, ((q[:, 0] + n[:, 0]) * cruz).sum() / (3 * cruz.sum())
    for lista in (parte.faces, faces):
        assert cf._das_faces(lista, []).volume() * 1e9 == pytest.approx(abs(area) * (5779.4 - 2 * cx), rel=2e-3)  # noqa: SLF001


# --- os achados da revisão independente --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("abertura", [0.0, 0.05, 0.5])
def test_dupla_ao_longo_de_y_com_ruido_no_eixo(tmp_path, abertura):
    """O ruído de centésimos no eixo não vira o sentido de uma das duas: cada perfil tem 5,78 m e recua 0,11 m em cada ponta."""
    a = _Advance()
    _pilares(a, (0.0, 0.0), (0.0, 6000.0))
    for lado in (1.0, -1.0):
        _peca(a, U150, _u(), (30.0 * lado, 110.0, 3000.0), ((30.0 + abertura) * lado, 5890.0, 3000.0), (lado, 0.0, 0.0))
    e, _avisos = _ler(a, tmp_path)
    assert [bm.comprimento_montado(b) for b in e.barras_metalicas] == pytest.approx([5.78, 5.78], abs=2e-3)
    assert all((b.ponta_inicio, b.ponta_fim) == pytest.approx((-0.11, -0.11), abs=1e-3) for b in e.barras_metalicas)


def test_dupla_que_passa_pela_ponta_do_balanco(tmp_path):
    a = _Advance()
    _pilares(a, (0.0, 0.0), (3000.0, -3000.0), (3000.0, 3000.0))
    _peca(a, U200, _u(200.0, 100.0, 6.35), (110.0, 0.0, 3000.0), (2960.0, 0.0, 3000.0), Y)
    for lado in (1.0, -1.0):
        _peca(a, U150, _u(), (3000.0 + 30 * lado, -2890.0, 3000.0), (3000.0 + 30 * lado, 2890.0, 3000.0), (lado, 0.0, 0.0))
    e, _avisos = _ler(a, tmp_path)
    leves = [b for b in e.barras_metalicas if b.perfil.startswith("U 150")]
    assert len(leves) == 4 and all((3.0, 0.0, 3.0) in (b.inicio, b.fim) and b.comprimento == pytest.approx(3.0, abs=1e-3) for b in leves)
    assert sum(b.desloc_lateral for b in leves) == pytest.approx(0.0, abs=1e-3) and {round(abs(b.desloc_lateral), 3) for b in leves} == {0.03}


@pytest.mark.parametrize("folga", [40.0, 80.0])
def test_dois_balancos_no_mesmo_no_do_anel(tmp_path, folga):
    a = _Advance()
    _pilares(a, (0.0, 0.0), (6000.0, 0.0), (3000.0, -3000.0), (3000.0, 3000.0))
    _peca(a, U200, _u(200.0, 100.0, 6.35), (110.0, 0.0, 3000.0), (3000.0 - folga, 0.0, 3000.0), Y)
    _peca(a, U200, _u(200.0, 100.0, 6.35), (3000.0 + folga, 0.0, 3000.0), (5890.0, 0.0, 3000.0), Y)
    _peca(a, U150, _u(), (3000.0, -2890.0, 3000.0), (3000.0, 2890.0, 3000.0), X)
    e, _avisos = _ler(a, tmp_path)
    centro = [p for b in e.barras_metalicas for p in (b.inicio, b.fim) if math.dist(p, (3.0, 0.0, 3.0)) < 0.5]
    assert len(e.barras_metalicas) == 4 and centro == [(3.0, 0.0, 3.0)] * 4


def _curva(a, raio, giro, folga, extra=()):
    """O U 150 calandrado de 0 a `giro`, com um pilar em cada ponta; `folga` (mm) antes da ponta do pilar, negativa quando passa dele."""
    _pilares(a, *((raio * math.cos(t), raio * math.sin(t)) for t in (0.0, giro)), *extra)
    aneis = []
    for t in np.linspace(folga / raio, giro - folga / raio, 61):
        r = np.array([math.cos(t), math.sin(t), 0.0])
        aneis.append([r * (raio + x) + np.array([0, 0, 3000.0 + z]) for x, z in _meio(_u())])
    _brep(a, U150, aneis)


@pytest.mark.parametrize("graus", [21.25, 24.5, 24.75, 26.0])
def test_balanco_que_chega_a_um_anel_curvo(tmp_path, graus):
    """Perto ou longe de um nó do arco, a ponta do balanço é nó dele."""
    t = math.radians(graus)
    r = np.array([math.cos(t), math.sin(t), 0.0])
    a = _Advance()
    _curva(a, 10000.0, math.radians(60), 110.0, [tuple(6000 * r[:2])])
    _peca(a, U200, _u(200.0, 100.0, 6.35), tuple(6110 * r + (0, 0, 3000)), tuple(9960 * r + (0, 0, 3000)), (-r[1], r[0], 0.0))
    e, _avisos = _ler(a, tmp_path)
    pesada, = (b for b in e.barras_metalicas if b.perfil.startswith("U 200"))
    ponta = max((pesada.inicio, pesada.fim), key=lambda p: math.hypot(*p))
    assert sum(_junto(ponta, p) for b in e.barras_metalicas if b is not pesada for p in (b.inicio, b.fim)) == 2


@pytest.mark.parametrize("raio, giro, passa", [(3000.0, 90, 350.0), (1000.0, 180, 300.0), (1500.0, 180, 300.0)])
def test_curva_com_beiral_nao_volta_para_tras(tmp_path, raio, giro, passa):
    from estructo.modelo import ERRO, validar
    a = _Advance()
    _curva(a, raio, math.radians(giro), -passa)
    e, _avisos = _ler(a, tmp_path)
    barras = e.barras_metalicas
    direcoes = [np.subtract(b.fim, b.inicio) / b.comprimento for b in barras]
    assert min(b.comprimento for b in barras) >= 0.05 and min(float(p @ q) for p, q in zip(direcoes, direcoes[1:])) > 0.9
    assert {barras[0].inicio, barras[-1].fim} == {(raio / 1000, 0.0, 3.0), tuple(round(raio / 1000 * f(math.radians(giro)), 4) + 0.0 for f in (math.cos, math.sin)) + (3.0,)}
    assert not [x for x in validar(Projeto(obra=Obra("T"), edificios=[e])) if x.severidade == ERRO and "omprimento" in x.mensagem]


@pytest.mark.parametrize("vira_x", [1, -1])
@pytest.mark.parametrize("vira_z", [1, -1])
def test_cantoneira_desigual_nas_quatro_posicoes(tmp_path, vira_x, vira_z):
    from estructo.geometria.solidos import solidos_do_edificio
    a = _Advance()
    _pilares(a, (0.0, 0.0), (6000.0, 0.0))
    contorno = [(vira_x * x, vira_z * z) for x, z in [(0, 0), (50, 0), (50, 5), (5, 5), (5, 75), (0, 75)]][::vira_x * vira_z]
    _peca(a, "L 75x50x5,00mm", contorno, (110.0, 0.0, 3000.0), (5890.0, 0.0, 3000.0), Y)
    e, _avisos = _ler(a, tmp_path)
    b, = e.barras_metalicas
    p = next(p for p in e.detalhamentos_metalicos[0].pecas if p.lugares[0].elemento_id == b.id)
    real = (np.array([q for f in p.partes[0].faces for q in f], float) @ p.lugares[0].R.T + p.lugares[0].origem) / 1000
    s, = solidos_do_edificio(e)[b.id]
    assert np.linalg.norm(real[:, None] - np.array(s.vertices)[None], axis=2).min(1).max() < 0.006


def test_o_perfil_trocado_no_programa_fica_quando_so_o_vizinho_muda(tmp_path):
    def obra(sobe):
        a = _Advance()
        _pilares(a, (0.0, 0.0), (6000.0, 0.0))
        for z in (2500.0, 3500.0 + sobe):
            _peca(a, U150, _u(), (110.0, 0.0, z), (5890.0, 0.0, z), Y)
        d = np.array([1.0, 0.0, 1.0]) / math.sqrt(2)
        _peca(a, L40, _cantoneira(), np.array([3000.0, 45.0, 2500.0]) + 80 * d, np.array([4000.0, 45.0, 3500.0]) - 80 * d, Y, "Truss_DiagonalElement#1")
        return _gravar(a, tmp_path, f"r{sobe:.0f}.ifc")
    e = la.edificio(obra(0.0), "Obra")[0]
    d, = (b for b in e.barras_metalicas if b.funcao == "Diagonal")
    d.perfil, topo = "U 150 × 50 × 2,65", max(d.inicio[2], d.fim[2])
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(_revisar(e, obra(15.0)).diferenca())
    d, = (b for b in h.projeto.edificios[0].barras_metalicas if b.id == d.id)
    assert d.perfil == "U 150 × 50 × 2,65" and max(d.inicio[2], d.fim[2]) == pytest.approx(topo + 0.015, abs=1e-3)


def test_avisa_da_carga_que_se_perde_e_da_barra_em_dobro(tmp_path):
    a = _Advance()
    tercas(a)
    e, _avisos = _ler(a, tmp_path)
    t, = e.barras_metalicas
    t.carga_permanente, t.nome = 2.0, "TX"
    b = _Advance()
    _pilares(b, (0.0, 0.0), (6000.0, 0.0), (0.0, 5000.0), (6000.0, 5000.0))
    for y in (0.0, 5000.0):
        b.viga(5760.0, (120.0, y, 3845.0), furos=False)
    r = _revisar(e, _gravar(b, tmp_path, "sem.ifc"))
    assert any("carregado no programa: TX" in x for x in r.avisos)
    crua = la.ler_sem_marcas(str(tmp_path / "advance.ifc"))
    crua.barras = []
    velho = la.montar(la.dar_marcas(crua), "Obra")[0]                    # lido antes desta versão, com a terça lançada à mão
    velho.barras_metalicas.append(bm.BarraMetalica("TM", inicio=(3.0, 0.0, 4.075), fim=(3.0, 5.0, 4.075), perfil=t.perfil))
    r = _revisar(velho, str(tmp_path / "advance.ifc"))
    assert any("apague a que sobrar: TM" in x for x in r.avisos)


def test_o_arco_de_lados_miudos_nao_encolhe():
    """O cilindro de ø10 em 160 lados, de 0,196 mm cada: área do polígono × altura."""
    from estructo.aco import conferencia_modelo as cf
    n, r, alto = 160, 5.0, 40.0
    base = [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    faces = [[(*p, 0.0) for p in base[::-1]], [(*p, alto) for p in base]]
    faces += [[(*p, 0.0), (*q, 0.0), (*q, alto), (*p, alto)] for p, q in zip(base, base[1:] + base[:1])]
    certo = n / 2 * r * r * math.sin(2 * math.pi / n) * alto
    assert cf._das_faces(faces, []).volume() * 1e9 == pytest.approx(certo, rel=3e-3)  # noqa: SLF001


# --- AS.2j: o que faltava para a obra calcular -------------------------------------------------------------------------------------------
def test_montante_entre_duas_diagonais_vai_aos_nos_delas(tmp_path):
    """O montante chega aos banzos a menos de 6 cm do nó de uma diagonal em cima e do da outra embaixo, em lados opostos: vai aos dois e entra na análise."""
    a = _Advance()
    _pilares(a, (-3000.0, 0.0), (3000.0, 0.0))
    for z in (2690.0, 3590.0):
        _peca(a, U200, _u(200.0, 100.0, 6.35), (-2890.0, 0.0, z), (2890.0, 0.0, z), (0.0, 0.0, 1.0))
    for p, q in (((-486.0, 74.0, 2670.0), (-35.0, 74.0, 3615.0)), ((35.0, 74.0, 2670.0), (978.0, 74.0, 3615.0))):
        _peca(a, L40, _cantoneira(), p, q, Y, "Truss_DiagonalElement#1")
    _peca(a, L40, _cantoneira(), (0.0, 74.0, 2650.0), (0.0, 74.0, 3630.0), Y, "Truss_VerticalElement#1")
    e, avisos = _ler(a, tmp_path)
    assert not [x for x in avisos if "não se ligam" in x]
    montante, = (b for b in e.barras_metalicas if b.funcao == "Montante")
    nos = sorted((montante.inicio, montante.fim), key=lambda p: p[2])
    assert [p[2] for p in nos] == pytest.approx([2.69, 3.59], abs=1e-3) and all(abs(p[0]) < 0.06 and abs(p[1]) < 1e-3 for p in nos)
    das_diagonais = [p for b in e.barras_metalicas if b.funcao == "Diagonal" for p in (b.inicio, b.fim)]
    assert all(any(_junto(p, q) for q in das_diagonais) for p in nos)


def _viga_curva(a, raio, giro, inicio=0.0, lados=72, inclina=0.0):
    """O I de 310 calandrado em planta, de 0 a `giro`, com o meio da altura em z = 4 m, ou inclinada em torno de x."""
    h, b, tw, tf = 310.0, 165.0, 5.8, 9.7
    i = [(-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, tf - h / 2), (tw / 2, tf - h / 2), (tw / 2, h / 2 - tf), (b / 2, h / 2 - tf)]
    i += [(b / 2, h / 2), (-b / 2, h / 2), (-b / 2, h / 2 - tf), (-tw / 2, h / 2 - tf), (-tw / 2, tf - h / 2), (-b / 2, tf - h / 2)]
    aneis = []
    c, s = math.cos(inclina), math.sin(inclina)
    vira = np.array([(1, 0, 0), (0, c, -s), (0, s, c)])
    for t in np.linspace(inicio, inicio + giro, lados + 1):
        r = np.array([math.cos(t), math.sin(t), 0.0])
        aneis.append([vira @ (r * (raio + x) + np.array([0, 0, z])) + np.array([0, 0, 4000.0]) for x, z in i])
    _brep(a, VIGA, aneis, "Viga")


def test_a_viga_curva_em_planta_segue_o_arco(tmp_path):
    """Raio de 10 m e 60°, com pilares nas pontas e no meio: a corda passaria a 10 × (1 − cos 30°) = 1,34 m do pilar do meio."""
    a, raio, giro = _Advance(), 10000.0, math.radians(60)
    _pilares(a, *((raio * math.cos(t), raio * math.sin(t)) for t in (0.0, giro / 2, giro)), alto=4155.0)
    _viga_curva(a, raio, giro)
    e, _avisos = _ler(a, tmp_path)
    v, = (v for p in e.pavimentos for v in p.vigas)
    assert [math.hypot(*p) for p in v.pontos] == pytest.approx([10.0] * len(v.pontos), abs=2e-3)
    assert sum(math.dist(p, q) for p, q in zip(v.pontos, v.pontos[1:])) == pytest.approx(10.0 * giro, rel=1e-3)
    meio = next(p for p in e.pilares if abs(math.atan2(p.y, p.x) - giro / 2) < 0.01)
    trecho = min(math.dist((meio.x, meio.y), np.add(p, np.subtract(q, p) * k / 50)) for p, q in zip(v.pontos, v.pontos[1:]) for k in range(51))
    assert trecho < 0.006 and not cp.ocorrencias(e)
    _s, r = _resolver(e)
    assert len(r.reacoes) == 3 and min(q[2] for q in r.reacoes.values()) > 0


def test_a_viga_curva_inclinada_guarda_as_duas_alturas(tmp_path):
    """3° em torno de x, do ângulo 0 ao de 60°: a ponta de cima fica 10 sen 60° sen 3° = 0,4532 m acima da outra."""
    a, giro, inclina = _Advance(), math.radians(60), math.radians(3)
    _pilares(a, (10000.0, 0.0), alto=4155.0)
    _pilares(a, (5000.0, 8660.3 * math.cos(inclina)), alto=4155.0 + 453.2)
    _viga_curva(a, 10000.0, giro, inclina=inclina)
    e, _avisos = _ler(a, tmp_path)
    p, v = next((p, v) for p in e.pavimentos for v in p.vigas)
    topos = [p.cota - v.dfs, p.cota - v.dfs_fim]
    assert max(topos) - min(topos) == pytest.approx(10 * math.sin(giro) * math.sin(inclina), abs=0.005) and min(topos) == pytest.approx(4.155, abs=0.005)


@pytest.mark.parametrize("fase, lados", [(0, 72), (37, 72), (37, 36), (200, 40)])
def test_o_anel_de_viga_fecha_e_recebe_as_radiais(tmp_path, fase, lados):
    """Raio de 2 m e a volta inteira, com a emenda em qualquer lugar: antes saía uma reta no diâmetro."""
    a = _Advance()
    lugares = [(6000 * math.cos(t), 6000 * math.sin(t)) for t in (0.0, math.pi / 2, math.pi, 3 * math.pi / 2)]
    _pilares(a, *lugares, alto=4155.0)
    _viga_curva(a, 2000.0, 2 * math.pi, math.radians(fase), lados)
    for x, y in lugares:
        u = np.array([x, y, 0.0]) / 6000
        a.viga(3700.0, tuple(2120 * u + (0, 0, 4000.0)), z=tuple(u), x=(-u[1], u[0], 0.0), furos=False)
    e, _avisos = _ler(a, tmp_path)
    vigas = [v for p in e.pavimentos for v in p.vigas]
    anel, = (v for v in vigas if len(v.pontos) > 2)
    assert anel.pontos[0] == anel.pontos[-1] and sum(math.dist(p, q) for p, q in zip(anel.pontos, anel.pontos[1:])) == pytest.approx(4 * math.pi, rel=5e-3)
    assert len(vigas) == 5 and not cp.ocorrencias(e)
    s, r = _resolver(e)
    onde = {n.id: (round(n.x), round(n.y)) for n in s.nos}
    z = {onde[k]: q[2] for k, q in r.reacoes.items()}
    # a obra é igual a ela mesma girada de meia volta; o pilar em I tem inércias diferentes em x e em y, e por isso os quatro não são iguais
    assert z[(6, 0)] == pytest.approx(z[(-6, 0)], rel=5e-3) and z[(0, 6)] == pytest.approx(z[(0, -6)], rel=5e-3)
    massa = {n: pf.perfil(n).massa * 9.80665e-3 for n in {v.perfil for v in vigas} | {e.pilares[0].lances[0].perfil}}       # kN/m
    peso = massa[anel.perfil] * (4 * math.pi + 4 * 4.0) + 4 * massa[e.pilares[0].lances[0].perfil] * 4.155
    assert sum(z.values()) == pytest.approx(peso, rel=0.01)
