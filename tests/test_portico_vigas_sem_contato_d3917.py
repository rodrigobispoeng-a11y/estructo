"""D-3917 (VI.11j5, 26/12/2026): vigas que se cruzam em planta com folga na altura não se ligam no pórtico.

Oráculo do TQS V26.8 (VI.11j6): 63 cruzamentos de dois edifícios de sonda, lidos no FOR0001.POR (só no material privado). O apoio declarado liga
com as alturas se tocando (distância livre 0 ou menor) e não liga com 0,10, 0,50, 0,90 e 1,20 m. O cruzamento em X sem apoio não liga nem com as
duas vigas no mesmo nível. Na OBRA-2 (V25), a V137 fica a 0,13 m de um trecho da V102 e encosta no trecho seguinte, mais alto: têm o mesmo nó.

À mão: VA 20 × 50 com o topo no piso, de 0 a −0,50 m. VB 20 × 40, com DFS 1,40, vai de −1,40 a −1,80: folga de 0,90 m. Com DFS
0,60 a folga é de 0,10 m; com 0,50 o topo dela encosta no fundo da VA. Com a VA de 20 × 70 no segundo trecho (de 0 a −0,70 m), a VB de DFS
0,60 passa a tocar a VA."""
import pytest

from estructo import criterios as cr
from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_grelha_pavimento import _caso, _gerar
from test_portico_viga_cobre_pilar_d1525 import _pilar


def _ligadas(dfs, criterio=1.0, apoio=False, ponta=False, do_tqs=False, h2=None, folga=None):
    ed = Edificio("D-3917", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, piso = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 3.0), (6.0, 3.0), (3.0, 0.0), (3.0, 6.0)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    va = el.Viga("VA", b=0.20, h=0.50, pontos=[(0.0, 3.0), (6.0, 3.0)])
    vb = el.Viga("VB", b=0.20, h=0.40, pontos=[(3.0, 0.0), (3.0, 3.0 if ponta else 6.0)], dfs=dfs)
    if h2:                                   # a VA muda de altura no meio do vão, no ponto do encontro
        va.pontos = [(0.0, 3.0), (3.0, 3.0), (6.0, 3.0)]
        va.secoes_trecho = [{"trecho": 1, "b": 0.20, "h": h2}]
    if apoio:
        vb.apoios = [va.id]
    piso.vigas += [va, vb]
    proj = Projeto(edificios=[ed], criterios=[Criterio("portico_vigas_sem_contato_soltas", criterio, "edifício", ed.id),
                                              Criterio("vigas_canto_desenhado_liga", 0.0 if do_tqs else 1.0, "edifício", ed.id)])
    if folga is not None:
        proj.criterios.append(Criterio("portico_vigas_sem_contato_folga", folga, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert not s.erros
    nos = {v.id: {n for b in s.barras if b.origem and b.origem[0].elemento_id == v.id for n in (b.no_i, b.no_j)
                  if abs(s.no(n).x - 3.0) < 1e-6 and abs(s.no(n).y - 3.0) < 1e-6} for v in (va, vb)}
    elos = [b for b in s.barras if b.tipo == "elo_rigido" and {b.no_i, b.no_j} & nos[va.id] and {b.no_i, b.no_j} & nos[vb.id]]
    return bool(nos[va.id] & nos[vb.id] or elos)


def test_criterios_como_o_tqs_por_padrao():
    assert cr.POR_CHAVE["portico_vigas_sem_contato_soltas"].padrao == 1.0
    assert cr.POR_CHAVE["portico_vigas_sem_contato_folga"].padrao == 0.0


@pytest.mark.parametrize("apoio", [False, True])
@pytest.mark.parametrize("dfs, ligadas", [(0.0, True), (0.45, True), (0.50, True), (0.60, False), (1.00, False), (1.40, False), (1.70, False)])
def test_no_lancamento_ligam_so_quando_se_tocam(dfs, ligadas, apoio):
    """Com ou sem o apoio declarado: a ponte manda o apoio ao TQS, e ele o descarta quando há distância livre."""
    assert _ligadas(dfs, apoio=apoio) is ligadas


@pytest.mark.parametrize("dfs", [0.0, 0.50, 0.60, 1.40])
def test_x_sem_apoio_lido_do_tqs_nao_liga_em_altura_nenhuma(dfs):
    assert not _ligadas(dfs, do_tqs=True)


@pytest.mark.parametrize("dfs", [0.0, 0.50])
def test_apoio_lido_do_tqs_liga(dfs):
    assert _ligadas(dfs, do_tqs=True, apoio=True)


def test_folga_e_a_distancia_que_ainda_liga():
    assert _ligadas(0.60, folga=0.10)
    assert not _ligadas(0.61, folga=0.10)


def test_sem_o_criterio_ligam_como_antes():
    assert _ligadas(1.40, criterio=0.0)
    assert _ligadas(0.0, criterio=0.0, do_tqs=True)


def test_mudanca_de_secao_no_encontro_vale_o_trecho_que_toca():
    assert not _ligadas(0.60, ponta=True, do_tqs=True)
    assert _ligadas(0.60, ponta=True, do_tqs=True, h2=0.70)
    assert not _ligadas(0.80, ponta=True, do_tqs=True, h2=0.70)


def test_ponta_sem_pilar_apoia_no_lancamento_e_so_o_ldf_a_solta():
    """A ponta da VB no eixo da VA, sem pilar: no Estructo o T é apoio, e solta ela não teria outro; no LDF o apoio vem escrito."""
    assert _ligadas(1.40, ponta=True)
    assert not _ligadas(1.40, ponta=True, do_tqs=True)
    assert _ligadas(1.40, ponta=True, do_tqs=True, apoio=True)


@pytest.mark.parametrize("dfs, do_tqs, apoio, ligadas", [(0.50, False, False, True), (0.60, False, False, False), (0.60, False, True, False),
                                                        (0.0, True, False, False), (0.0, True, True, True)])
def test_na_grelha_do_pavimento_vale_a_mesma_regra(dfs, do_tqs, apoio, ligadas):
    """No FOR0003M.GRE da sonda as vigas soltas no pórtico também não têm nó comum. Aqui VC e VD, 20 × 50 e 20 × 40, cruzam-se em (2,00; 1,25)."""
    proj, ed, cob, _laje = _caso(vigas=())
    cob.lajes.clear()
    vc = el.Viga("VC", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 2.5)])
    vd = el.Viga("VD", b=0.20, h=0.40, pontos=[(0.0, 2.5), (4.0, 0.0)], dfs=dfs, apoios=[vc.id] if apoio else [])
    cob.vigas += [vc, vd]
    proj.criterios.append(Criterio("vigas_canto_desenhado_liga", 0.0 if do_tqs else 1.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert not s.erros
    assert len([b for b in s.barras if b.tipo == "grelha_viga"]) >= (4 if ligadas else 2)
    nos = [{n for b in s.barras if b.origem and b.origem[0].elemento_id == v.id for n in (b.no_i, b.no_j)} for v in (vc, vd)]
    assert bool(nos[0] & nos[1]) is ligadas
