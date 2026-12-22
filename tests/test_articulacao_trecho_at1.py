"""AT.1 (14/12/2026, D-2290..2293): «Articular um trecho» do Modelador do TQS (docs.tqs.com.br, doc. 3778) no solver.

Cada ponta de trecho tem 4 fatores, de 0 (articulado) a 1 (engastado): flexão (giro em torno do y local), flexão lateral
(z local), torção (x local) e translação (força normal, x local; D-2291, AT.2: o FX do TQS só liga e desliga). Fator f
entre 0 e 1 = mola em série
com a barra pelo fator de fixidez de Monforton e Wu (J. Struct. Div. ASCE 89 (ST6), 1963; McGuire, Gallagher e
Ziemian, *Matrix Structural Analysis*, 2.ª ed., 13.3): f = K/(K + k_b) → K = f/(1 − f)·k_b, com k_b = 3EI/L na flexão,
GJ/L na torção; a translação não tem fator (abaixo de 0,5 libera a força normal, senão nada).

Oráculos à mão (molas em série: a flexibilidade da ponta soma 1/K à da barra; Timoshenko e Gere, *Mechanics of
Materials*, molas em série; rigidezes da barra bi-engastada 4EI/L no giro e 12EI/L³ na translação, Gere e Weaver,
*Analysis of Framed Structures*, tabela da matriz de rigidez de barra):
barra A → B de L = 4 m ao longo de X, B engastada, o nó A só com um GL livre, carga unitária nele; vão da articulação
igual a L. Iy, Iz e J diferentes para pegar troca de eixo.
- torção, f: θ = T·(L/GJ + 1/K) = T·L/(f·G·J)
- flexão lateral, f: θ = M·(L/(4EIz) + 1/K), K = f/(1 − f)·3EIz/L
- translação 0 na ponta B da barra A–B (barras A–B e B–C colineares, A e C engastados, B só com ux livre): só B–C
  resiste, δ = P·L/(E·A) (sem a articulação, P·L/(2·E·A))
- flexão com f = 0 na ponta B (o nó A só translada em Z, giro preso): a barra vira engastada-rotulada, δ = P·L³/(3EIy)
- fator 1: nada muda (e a barra sem articulação guarda o mesmo texto/hash de antes)
"""
import pytest

from estructo.analitico import articulacao as art
from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss

ENGASTE = (True,) * 6
L = 4.0
IY, IZ, J = 2.0e-3, 0.5e-3, 0.8e-3
CARGA = 10.0


def _livre_so(gl):
    return tuple(i != gl for i in range(6))


def _org(ident, motivo):
    return (ct.OrigemAnalitica(f"E-{ident}", 1, motivo, None, 1, 1, "teste"),)


def _desloc(gl, articulacao_i=(), articulacao_j=()):
    nos = [ct.NoAnalitico(n, x, 0.0, 0.0, ct.TODOS_GL, "1", "P", 1, _org(n, "no")) for n, x in (("A", 0.0), ("B", L))]
    barra = ct.BarraAnalitica("B1", "portico", "A", "B", (0.0, 0.0, 1.0), "S", "M", "euler_bernoulli", (False,) * 6,
                              (False,) * 6, None, None, None, None, (("ELS", (1.0, 1.0, 1.0, 1.0)),), "Viga",
                              _org("B1", "barra"), articulacao_i=articulacao_i, articulacao_j=articulacao_j)
    vinc = (ct.Vinculo("VA", "A", _livre_so(gl), (), "", False, _org("VA", "apoio")),
            ct.Vinculo("VB", "B", ENGASTE, (), "", False, _org("VB", "apoio")))
    forca, momento = [0.0] * 3, [0.0] * 3
    (forca if gl < 3 else momento)[gl % 3] = CARGA
    snap = ct.AnalysisSnapshot(ct.VERSAO_ESQUEMA, 1, "h", "IV", "teste", (), tuple(nos), (barra,),
                               (ct.SecaoAnalitica("S", "Retangular", 0.1, IY, IZ, 0.0, 0.0, J, False, ()),),
                               (ct.MaterialAnalitico("M", 30.0),), (), vinc, (ct.ConjuntoRigidez("ELS", "teste"),), (),
                               casos=(ct.CasoAnalise("C", "ELS"),),
                               cargas_nodais=(ct.CargaNodal("N1", "C", "A", tuple(forca), tuple(momento),
                                                            _org("N1", "carga")),))
    r = ss.resolver_snapshot(ct.com_hash(snap), "C")
    return r.deslocamentos["A"][gl]


def _modulos():
    return ss.modulos(30.0)


def _art(flexao=1.0, lateral=1.0, torcao=1.0, translacao=1.0, vao=L):
    return (flexao, lateral, torcao, translacao, vao)


@pytest.mark.parametrize("f", [0.25, 0.5, 0.9])
def test_torcao_parcial(f):
    _e, g = _modulos()
    assert _desloc(3, _art(torcao=f)) == pytest.approx(CARGA * L / (f * g * J), rel=1e-9)


@pytest.mark.parametrize("f", [0.3, 0.6])
def test_flexao_lateral_parcial(f):
    e, _g = _modulos()
    k = f / (1 - f) * 3 * e * IZ / L
    assert _desloc(5, _art(lateral=f)) == pytest.approx(CARGA * (L / (4 * e * IZ) + 1 / k), rel=1e-9)


def _desloc_axial(articulacao_j=()):
    nos = [ct.NoAnalitico(n, x, 0.0, 0.0, ct.TODOS_GL, "1", "P", 1, _org(n, "no"))
           for n, x in (("A", 0.0), ("B", L), ("C", 2 * L))]
    barras = tuple(ct.BarraAnalitica(i, "portico", a, b, (0.0, 0.0, 1.0), "S", "M", "euler_bernoulli", (False,) * 6,
                                     (False,) * 6, None, None, None, None, (("ELS", (1.0, 1.0, 1.0, 1.0)),), "Viga",
                                     _org(i, "barra"), articulacao_j=aj)
                   for i, a, b, aj in (("B1", "A", "B", articulacao_j), ("B2", "B", "C", ())))
    vinc = (ct.Vinculo("VA", "A", ENGASTE, (), "", False, _org("VA", "apoio")),
            ct.Vinculo("VB", "B", _livre_so(0), (), "", False, _org("VB", "apoio")),
            ct.Vinculo("VC", "C", ENGASTE, (), "", False, _org("VC", "apoio")))
    snap = ct.AnalysisSnapshot(ct.VERSAO_ESQUEMA, 1, "h", "IV", "teste", (), tuple(nos), barras,
                               (ct.SecaoAnalitica("S", "Retangular", 0.1, IY, IZ, 0.0, 0.0, J, False, ()),),
                               (ct.MaterialAnalitico("M", 30.0),), (), vinc, (ct.ConjuntoRigidez("ELS", "teste"),), (),
                               casos=(ct.CasoAnalise("C", "ELS"),),
                               cargas_nodais=(ct.CargaNodal("N1", "C", "B", (CARGA, 0.0, 0.0), (0.0, 0.0, 0.0),
                                                            _org("N1", "carga")),))
    return ss.resolver_snapshot(ct.com_hash(snap), "C").deslocamentos["B"][0]


@pytest.mark.parametrize("f, so_bc", [(0.0, True), (0.3, True), (0.7, False), (1.0, False)])
def test_translacao_libera_a_forca_normal(f, so_bc):
    """AT.2 (rodada EST-ART-TRA no TQS V26): FX = força normal nula na ponta (N = 0 no pórtico), sem fator."""
    e, _g = _modulos()
    assert _desloc_axial(_art(translacao=f)) == pytest.approx(CARGA * L / (e * 0.1) / (1 if so_bc else 2), rel=1e-9)


def test_translacao_nao_mexe_na_cortante_vertical():
    assert _desloc(2, _art(translacao=0.0)) == pytest.approx(_desloc(2), rel=1e-12)


def test_flexao_articulada_na_ponta_b():
    e, _g = _modulos()
    assert _desloc(2, articulacao_j=_art(flexao=0.0)) == pytest.approx(CARGA * L ** 3 / (3 * e * IY), rel=1e-9)


def test_flexao_parcial_na_ponta_i_igual_a_d2010():
    """A flexão parcial pela articulação é a mesma mola da D-2010 (K = f/(1 − f)·3EI/L)."""
    e, _g = _modulos()
    k = 0.5 / 0.5 * 3 * e * IY / L
    assert _desloc(4, _art(flexao=0.5)) == pytest.approx(CARGA * (L / (4 * e * IY) + 1 / k), rel=1e-9)


def test_fator_um_nao_muda_nada():
    assert _desloc(3, _art()) == pytest.approx(_desloc(3), rel=1e-12)


def test_hash_igual_sem_articulacao():
    b = ct.BarraAnalitica("B1", "portico", "A", "B", (0.0, 0.0, 1.0), "S", "M", "euler_bernoulli", (False,) * 6,
                          (False,) * 6, None, None, None, None, (), "Viga", _org("B1", "barra"))
    assert "articulacao" not in ct._texto_do_item("barras", b)


# --- funções do domínio ----------------------------------------------------------------------------------------------

def test_fatores_limitados_e_padrao_engastado():
    assert art.fatores({"flexao": -1, "torcao": 2.5, "translacao": "x"}) == (0.0, 1.0, 1.0, 1.0)
    assert not art.articulada({"flexao": 1.0})
    assert art.articulada({"torcao": 0.4})


def test_ponta_do_trecho_pelo_apoio_mais_perto():
    apoios = [0.0, 3.0, 7.0]
    assert art.ponta_do_trecho(apoios, 7.0, 0.4) == (0.0, "inicio")
    assert art.ponta_do_trecho(apoios, 7.0, 2.6) == (3.0, "fim")
    assert art.ponta_do_trecho(apoios, 7.0, 3.3) == (3.0, "inicio")
    assert art.ponta_do_trecho(apoios, 7.0, 6.9) == (7.0, "fim")


def test_vao_do_trecho_ate_o_apoio_seguinte():
    assert art.vao_do_trecho(3.0, "inicio", [0.0, 3.0, 7.0], 7.0) == pytest.approx(4.0)
    assert art.vao_do_trecho(3.0, "fim", [0.0, 3.0, 7.0], 7.0) == pytest.approx(3.0)
    assert art.vao_do_trecho(0.0, "inicio", [], 5.0) == pytest.approx(5.0)


def test_barra_da_ponta():
    intervalos = [(0, 0.1, 2.9), (1, 3.1, 6.9)]
    assert art.barra_da_ponta(intervalos, 3.0, "inicio") == 1
    assert art.barra_da_ponta(intervalos, 3.0, "fim") == 0
    assert art.barra_da_ponta(intervalos, 12.0, "fim") is None


# --- modelo → comando de domínio → pórtico e grelha -----------------------------------------------------------------

def _edificio(criterio=None):
    """P1 (x = 0), P2 (x = 3), P3 (x = 7), 25 × 25; V1 14/40 contínua P1 → P2 → P3 na cobertura."""
    from test_grelha_pavimento import _pilar

    from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    if criterio is not None:
        proj.criterios.append(Criterio("articulacao_trecho_viga", criterio, "edifício", ed.id))
    fund, cob = ed.pavimentos
    for nome, x in (("P1", 0.0), ("P2", 3.0), ("P3", 7.0)):
        _pilar(ed, nome, x, 0.0, fund, fund, b=0.25, h=0.25)
    v = el.Viga("V1", b=0.14, h=0.40, pontos=[(0.0, 0.0), (3.0, 0.0), (7.0, 0.0)])
    cob.vigas.append(v)
    return proj, ed, cob, v


def _art_viga(ed, v, *a, **k):
    """Roda o comando de domínio, aplica a diferença (como a tela e o MCP) e devolve a viga nova."""
    from estructo.modelo import articulacao_trecho as at
    from estructo.modelo.comandos import aplicar, localizar
    dif = at.articular_trecho(ed, v.id, *a, **k)
    aplicar(ed, dif)
    return localizar(ed, v.id)[3], dif


def test_ponta_do_trecho_no_modelo_pelo_pilar():
    from estructo.modelo import articulacao_trecho as at
    _proj, ed, _cob, v = _edificio()
    assert at.ponta_do_trecho(ed, v.id, (3.4, 0.1)) == (pytest.approx(3.0), "inicio")
    assert at.ponta_do_trecho(ed, v.id, (2.7, -0.1)) == (pytest.approx(3.0), "fim")
    assert at.ponta_do_trecho(ed, v.id, (6.8, 0.0)) == (pytest.approx(7.0), "fim")


def test_comando_grava_alterna_e_desfaz():
    from estructo.modelo import articulacao_trecho as at
    from estructo.modelo.comandos import ComandoRecusado
    _proj, ed, _cob, v = _edificio()
    v, dif = _art_viga(ed, v, 3.0, "inicio", flexao=0.5, torcao=0.0)
    assert v.articulacoes == [{"s": 3.0, "lado": "inicio", "flexao": 0.5, "flexao_lateral": 1.0, "torcao": 0.0,
                               "translacao": 1.0}]
    assert "articulação" in dif.descricao
    v, _d = _art_viga(ed, v, 3.0, "inicio", alternar=True)               # o clique de novo retira, como no TQS
    assert v.articulacoes == []
    with pytest.raises(ComandoRecusado):
        at.articular_trecho(ed, v.id, 0.0, "fim")                        # na ponta inicial não há trecho antes
    with pytest.raises(ComandoRecusado):
        at.articular_trecho(ed, v.id, 3.0, "inicio", flexao=1.5)


def test_espelhar_viga_leva_a_articulacao_ao_mesmo_apoio():
    """Espelhar a viga inverte o eixo: a articulação no início do trecho do P2 (s = 3 de 7) passa a ser o fim do
    trecho nesse mesmo apoio, s = 7 − 3 = 4 m do novo início."""
    from estructo.modelo import comandos
    _proj, ed, _cob, v = _edificio()
    v.articulacoes = [{"s": 3.0, "lado": "inicio", "flexao": 0.0}]
    comandos.aplicar(ed, comandos.espelhar(ed, [v.id], (0.0, 5.0), (1.0, 5.0), apagar_originais=True))
    v = comandos.localizar(ed, v.id)[3]
    assert v.articulacoes == [{"s": pytest.approx(4.0), "lado": "fim", "flexao": 0.0}]


def test_portico_poe_a_articulacao_na_barra_depois_do_p2():
    from estructo.analitico import cargas, portico
    proj, ed, _cob, v = _edificio()
    _art_viga(ed, v, 3.0, "inicio", flexao=0.5, torcao=0.0)
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert p.erros == []
    nos = {n.id: n for n in p.nos}
    com = [(min(nos[b.no_i].x, nos[b.no_j].x), b) for b in p.barras
           if b.origem[0].motivo == "trecho_viga" and (b.articulacao_i or b.articulacao_j)]
    assert len(com) == 1
    x0, b = com[0]
    assert 2.8 <= x0 <= 3.3 and b.articulacao_i and not b.articulacao_j
    ff, fl, ft, ftr, vao = b.articulacao_i
    assert (ff, fl, ft, ftr) == (0.5, 1.0, 0.0, 1.0)
    assert vao == pytest.approx(4.0, abs=1e-6)                           # do P2 ao P3, pelos centros
    proj2, ed2, _c2, v2 = _edificio(criterio=0.0)
    _art_viga(ed2, v2, 3.0, "inicio", flexao=0.5)
    p2 = cargas.carregar_portico(proj2, ed2, portico.gerar(proj2, ed2))
    assert not any(b.articulacao_i or b.articulacao_j for b in p2.barras)


def test_grelha_poe_a_articulacao_e_tira_o_momento_no_apoio():
    """Grelha da cobertura: V1 contínua no P2. Com a flexão articulada (0) nos dois lados do P2, a barra que chega e a
    que sai ficam com a ponta liberada no P2 (articulacao_j e _i). AT.2 (rodada EST-ART-LAT/TOR/TRA no TQS V26): na
    grelha só a flexão conta; flexão lateral, torção e translação ficam engastadas."""
    from estructo.analitico import grelha
    proj, ed, cob, v = _edificio()
    v, _d = _art_viga(ed, v, 3.0, "fim", flexao=0.0, torcao=0.0, translacao=0.0)
    _art_viga(ed, v, 3.0, "inicio", flexao=0.0)
    s = grelha.gerar(proj, ed, cob.id, 1)
    vigas = [b for b in s.barras if b.tipo == "grelha_viga"]
    # AT.2c (D-2295, rodada EST-ART-FLE): no apoio, o fator 0 é rótula de verdade (também na passada elástica); as
    # outras pontas seguem contínuas (engastamento parcial 1, o de fábrica do TQS)
    fim = [b for b in vigas if b.liberacoes_j[4]]
    ini = [b for b in vigas if b.liberacoes_i[4]]
    assert len(fim) == 1 and len(ini) == 1
    assert fim[0].origem[0].intervalo[1] == pytest.approx(3.0, abs=0.2)
    assert ini[0].origem[0].intervalo[0] == pytest.approx(3.0, abs=0.2)
    assert not any(b.articulacao_i or b.articulacao_j or b.momento_imposto_i or b.momento_imposto_j for b in vigas)


# --- tela: botão, janela «Vinculação de trecho de viga» e o clique perto do apoio ----------------------------------

from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def test_botao_janela_e_clique_articulam_e_desarticulam(janela_planta, monkeypatch):  # noqa: F811
    """Edifício de teste: V1 de (0; 0) a (14; 0) no Tipo, com pilar em x = 4,5. Como no TQS: a janela primeiro, depois
    o clique a 40 cm do pilar, do lado do vão seguinte → início do trecho em s = 4,5; o clique de novo retira; Ctrl+Z
    desfaz."""
    janela, planta, _ed, tipo = janela_planta
    assert janela.registro.implementado("vigas.articular_trecho")
    monkeypatch.setattr(janela.comandos_modelador, "pedir_vinculacao", lambda: {"flexao": 0.5, "flexao_lateral": 1.0,
                                                                                  "torcao": 0.0, "translacao": 1.0})
    janela.registro.executar("vigas.articular_trecho")
    assert planta.comando == "articular_trecho"
    planta.ponto_escolhido((4.9, 0.02))
    assert planta.comando is None
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    (a,) = v1.articulacoes
    assert (a["s"], a["lado"], a["flexao"], a["torcao"]) == (pytest.approx(4.5), "inicio", 0.5, 0.0)
    janela.registro.executar("vigas.articular_trecho")
    planta.ponto_escolhido((4.9, 0.02))
    assert next(v for v in tipo.vigas if v.nome == "V1").articulacoes == []
    janela.pilha_desfazer.undo()
    assert len(next(v for v in tipo.vigas if v.nome == "V1").articulacoes) == 1


def test_brilho_da_ponta_do_trecho_perto_do_apoio(janela_planta, monkeypatch):  # noqa: F811
    """AT.1b (pedido do Eng. Rodrigo, como o TQS V26): no comando, o cursor perto do pilar em x = 4,5 acende só o
    pedaço do trecho do lado em que está (20 % do vão, no máximo 1,00 m) e guarda a ponta que o clique vai escolher."""
    janela, planta, _ed, tipo = janela_planta
    monkeypatch.setattr(janela.comandos_modelador, "pedir_vinculacao", lambda: {"flexao": 0.0})
    janela.registro.executar("vigas.articular_trecho")
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    depois = planta.partes_do_comando((4.9, 0.02))
    assert planta.brilho_ponta == (v1.id, pytest.approx(4.5), "inicio")
    xs = [p[0] for p in depois]
    assert min(xs) == pytest.approx(4.5, abs=1e-6) and 4.6 < max(xs) <= 4.5 + 1.00 + 1e-6
    ys = [p[1] for p in depois]                       # só o eixo brilha (Eng. Rodrigo, 14/12/2026): faixa fina
    import math
    px = math.dist(planta._modelo_no_pixel(0.0, 0.0), planta._modelo_no_pixel(4.0, 0.0))
    assert max(ys) - min(ys) == pytest.approx(px, rel=1e-6)
    antes = planta.partes_do_comando((4.1, 0.02))
    assert planta.brilho_ponta == (v1.id, pytest.approx(4.5), "fim")
    assert max(p[0] for p in antes) == pytest.approx(4.5, abs=1e-6)
    planta.ponto_escolhido((4.1, 0.02))
    (a,) = next(v for v in tipo.vigas if v.nome == "V1").articulacoes
    assert (a["s"], a["lado"]) == (pytest.approx(4.5), "fim")


def test_janela_vinculacao_botoes_e_pedido(qtbot):
    from estructo_ui.janelas.modelador_dialogos import JanelaVinculacaoTrecho
    j = JanelaVinculacaoTrecho({"flexao": 0.5})
    qtbot.addWidget(j)
    assert j.pedido() == {"flexao": 0.5, "flexao_lateral": 1.0, "torcao": 1.0, "translacao": 1.0}
    from PySide6.QtWidgets import QPushButton
    j.findChild(QPushButton, "botao_torcao_articulado").click()
    j.findChild(QPushButton, "botao_flexao_engastado").click()
    assert j.pedido() == {"flexao": 1.0, "flexao_lateral": 1.0, "torcao": 0.0, "translacao": 1.0}
    assert j.figura.fatores == (1.0, 1.0, 0.0, 1.0)


def test_simbolo_na_planta_fora_do_pilar_com_o_fator():
    """O círculo vai 20 cm além da face do pilar, do lado do trecho; texto: flexão e as outras abaixo de 1."""
    from estructo.planta import simbolos_de_articulacao
    pilar = [(4.25, -0.1), (4.75, -0.1), (4.75, 0.1), (4.25, 0.1)]       # 50 cm ao longo da viga
    (p, ang, txt), = simbolos_de_articulacao([{"s": 4.5, "lado": "inicio", "flexao": 0.5, "torcao": 0.0}],
                                              [(0.0, 0.0), (14.0, 0.0)], [pilar])
    assert p[0] == pytest.approx(4.75 + 0.20, abs=0.051) and p[1] == pytest.approx(0.0)
    assert ang == pytest.approx(0.0) and txt == "0,5 T0"


# --- AT.2: rodadas EST-ART-… no TQS V26 → LDF (importação) e ponte (ida e montagem) -----------------------------------

def _ldf_viga(eixo: str):
    from test_importar_ldf import _ldf, _plantas
    from estructo.tqs.importar_ldf import edificio_de_ldf
    t = _ldf("", "", f"  VX EIXO {eixo}\n", "  VX S1 15.0/40.0 S2 15.0/40.0\n")
    e, _avisos = edificio_de_ldf("T", _plantas(t), 25.0)
    (vx,) = e.pavimentos[0].vigas
    return vx


def test_ldf_codigos_e_lados_das_rodadas():
    """Os LDF das rodadas: grupos depois do nó k valem para o trecho k → k+1 (E no nó k, D no nó k+1); código sem
    «ENG» = 0, «ENG 1.00» = 1 (nada). Nós 1, 3 e 2 do teste da D-2010: (0; 0), (2; 0) e (4; 0) m."""
    fle = _ldf_viga("1N ARD AZD ENG 1.00 AXD ENG 1.00 3N ARE AZE ENG 1.00 AXE ENG 1.00 2N")
    # AT.2c: só as restrições escritas no LDF (a que falta vale 1)
    assert fle.articulacoes == [
        {"s": 2.0, "lado": "fim", "flexao": 0.0, "flexao_lateral": 1.0, "torcao": 1.0},
        {"s": 2.0, "lado": "inicio", "flexao": 0.0, "flexao_lateral": 1.0, "torcao": 1.0}]
    f05 = _ldf_viga("1N 3N ARE ENG 0.50 AZE ENG 1.00 AXE ENG 1.00 2N")
    assert f05.articulacoes == [{"s": 2.0, "lado": "inicio", "flexao": 0.5, "flexao_lateral": 1.0, "torcao": 1.0}]
    tra = _ldf_viga("1N 3N ARE ENG 1.00 FXE AXE 2N")
    assert tra.articulacoes == [{"s": 2.0, "lado": "inicio", "flexao": 1.0, "torcao": 0.0, "translacao": 0.0}]
    ponta = _ldf_viga("1N ARE ENG 0.50 3N 2N")             # ponta da viga: segue a D-2010
    assert ponta.fixidez_inicio == 0.5 and ponta.articulacoes == []


def test_ida_leva_articulacoes_e_engaste_parcial():
    from estructo.tqs import ida
    v = _ldf_viga("1N ARE ENG 0.50 3N ARE ENG 0.30 FXE 2N")
    assert ida._articulacoes_da_viga(v) == [
        {"s": 0.0, "lado": "inicio", "flexao": 0.5, "flexao_lateral": 1.0, "torcao": 1.0, "translacao": 1.0},
        {"s": 200.0, "lado": "inicio", "flexao": 0.3, "flexao_lateral": 1.0, "torcao": 1.0, "translacao": 0.0}]


def test_montagem_no_no_do_tqs_e_viga_ao_contrario():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
    import montar_no_tqs as mt
    pontos = ((0.0, 0.0), (800.0, 0.0))
    arts = ((400.0, "inicio", 0.5, 1.0, 0.0, 0.4), (400.0, "fim", 0.0, 1.0, 1.0, 1.0))
    nos = [(0.0, 0.0), (400.0, 0.0), (800.0, 0.0)]
    # irdir 0 RX torção, 1 RY flexão, 2 RZ lateral, 3 FZ translação; «inicio» no nó k (ifinal 0), «fim» no k − 1 (1)
    assert mt.restricoes_por_no(pontos, arts, nos) == [(1, 0, 1, 0.5), (1, 0, 0, 0.0), (1, 0, 3, 0.0), (0, 1, 1, 0.0)]
    # o TQS com a viga ao contrário: o «inicio» do Estructo é o fim do trecho que chega ao nó no TQS
    assert mt.restricoes_por_no(pontos, arts, nos[::-1]) == [(0, 1, 1, 0.5), (0, 1, 0, 0.0), (0, 1, 3, 0.0),
                                                              (1, 0, 1, 0.0)]
