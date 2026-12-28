"""D-4284 (VI.11j10): lado livre imposto da laje («LIV» do LDF do TQS) encostado na face de uma viga.

Oráculo de campo: FOR0006M.GRE do TQS V25 da OBRA-15 remontada (só no material privado): as barras da L201 do Superior acabam soltas na
face da V210, a 7 cm do eixo dela, e a viga (nós só nos terços do vão) não recebe a laje.

Caso à mão: laje maciça de 4,00 × 6,00 m (12 cm) entre a viga V1 (eixo em x = 0) e a face da V2 (eixo em x = 4,10, 20 cm), com vigas em y = 0 e
y = 6. Peso próprio da laje na V2: com o lado livre, nenhum; a V2 fica só com o peso dela, 25 · 0,20 · 0,60 = 3,0 kN/m."""
import pytest

from estructo.analitico import grelha
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import comandos
from estructo.modelo import elementos as el
from estructo.processamento import sem_desenho
from tests.test_grelha_pavimento import _pilar

FACE, EIXO, LADO = 4.0, 4.10, 6.0


def _caso(livre, eixo=EIXO):
    ed = Edificio("Borda", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, cob = ed.pavimentos
    for k, (x, y) in enumerate(((0.0, 0.0), (eixo, 0.0), (0.0, LADO), (eixo, LADO)), start=1):
        _pilar(ed, f"P{k}", x, y, fund, fund)
    cob.vigas += [el.Viga("V1", b=0.20, h=0.60, pontos=[(0.0, 0.0), (0.0, LADO)]), el.Viga("V2", b=0.20, h=0.60, pontos=[(eixo, 0.0), (eixo, LADO)]),
                  el.Viga("V3", b=0.20, h=0.60, pontos=[(0.0, 0.0), (eixo, 0.0)]), el.Viga("V4", b=0.20, h=0.60, pontos=[(0.0, LADO), (eixo, LADO)])]
    cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (FACE, 0.0), (FACE, LADO), (0.0, LADO)], espessura=0.12))
    if livre:
        cob.lajes[0].bordas_livres = [[(FACE, 0.0), (FACE, LADO)]]
    return Projeto(edificios=[ed]), ed, cob


def _ligacoes(s, cob):
    """Nós do meio do vão da V2 em que chega barra da laje."""
    nos = {n.id: n for n in s.nos}
    v2 = {n for b in s.barras if b.origem and b.origem[0].elemento_id == cob.vigas[1].id for n in (b.no_i, b.no_j)}
    laje = {n for b in s.barras if b.tipo == "grelha_laje" for n in (b.no_i, b.no_j)}
    return [n for n in v2 & laje if 0.5 < nos[n].y < LADO - 0.5]


def test_a_laje_nao_liga_a_viga_que_so_encosta_no_lado_livre():
    proj, ed, cob = _caso(True)
    s = grelha.carregada(proj, ed, cob.id, 1, 0)
    assert s.erros == []
    assert _ligacoes(s, cob) == []
    nos = {n.id: n for n in s.nos}
    pontas = {round(nos[n].y, 3) for b in s.barras if b.tipo == "grelha_laje" for n in (b.no_i, b.no_j) if abs(nos[n].x - FACE) < 1e-6}
    assert len(pontas) > 10                                          # as barras chegam ao lado e acabam nele
    r = ss.resolver_snapshot(s, "PP")
    meio = [abs(r.esforcos[b.id][k]) for b in s.barras if b.origem and b.origem[0].elemento_id == cob.vigas[1].id
            for no, k in ((b.no_i, 2), (b.no_j, 8)) if abs(nos[no].y - LADO / 2) < 0.6]
    assert meio and max(meio) <= 3.0 * 0.6 + 0.05                    # V(y) = 3,0 · |y − 3| da viga só com o peso próprio


@pytest.mark.parametrize("livre, eixo", [(False, EIXO), (True, FACE), (True, FACE + 0.02)])
def test_liga_sem_a_marca_e_quando_o_lado_corre_dentro_da_viga(livre, eixo):
    """O TQS marca «LIV» também os lados paralelos às vigotas da treliçada, sobre o eixo da viga: ali a ligação fica."""
    proj, ed, cob = _caso(livre, eixo)
    assert len(_ligacoes(grelha.carregada(proj, ed, cob.id, 1, 0), cob)) > 10


def test_a_marca_do_ldf_vai_ao_lado_que_comeca_no_vertice():
    from tests.test_grelha_base_elastica_be1 import FUND, _importar
    linha = next(x for x in FUND.splitlines() if "GRE" in x)
    _proj, e = _importar(FUND)
    laje = next(x for p in e.pavimentos for x in p.lajes)
    assert len(laje.bordas_livres) == linha.count(" LIV") > 0
    c = [tuple(q) for q in laje.contorno]
    for a, b in laje.bordas_livres:
        assert tuple(b) == c[(c.index(tuple(a)) + 1) % len(c)]


@pytest.mark.parametrize("caixa, dx, dy, lado", [((-1.0, 5.0, 5.0, 7.0), 0.0, 2.0, [(4.0, 0.0), (4.0, 8.0)]),
                                                 ((3.0, -1.0, 5.0, 7.0), 1.0, 0.0, [(5.0, 0.0), (5.0, 6.0)])])
def test_estender_leva_o_lado_livre_com_o_contorno(caixa, dx, dy, lado):
    _proj, ed, cob = _caso(True)
    cob.lajes[0].bordas_articuladas = [[(FACE, 0.0), (FACE, LADO)]]
    ids = [x.id for x in (*ed.pilares, *cob.vigas, *cob.lajes)]
    comandos.aplicar(ed, comandos.estender(ed, ids, caixa, dx, dy, cob.id))
    laje = cob.lajes[0]
    assert set(lado) <= set(laje.contorno)
    assert laje.bordas_livres == [lado] and laje.bordas_articuladas == [lado]


def test_o_pincel_nao_leva_nem_apaga_o_lado_livre():
    _proj, ed, cob = _caso(True)
    outra = el.Laje("L2", contorno=[(10.0, 0.0), (14.0, 0.0), (14.0, 6.0), (10.0, 6.0)], espessura=0.15)
    cob.lajes.append(outra)
    comandos.aplicar(ed, comandos.aplicar_propriedades(ed, outra.id, [cob.lajes[0].id]))
    assert cob.lajes[0].espessura == 0.15 and cob.lajes[0].bordas_livres == [[(FACE, 0.0), (FACE, LADO)]]
    comandos.aplicar(ed, comandos.aplicar_propriedades(ed, cob.lajes[0].id, [outra.id]))
    assert outra.bordas_livres == []


def test_a_viga_do_lado_livre_nao_conta_como_apoio_no_desnivel():
    for livre in (True, False):
        proj, ed, cob = _caso(livre)
        g = grelha._Gerador(proj, ed, cob.id, 1)
        g.vigas = [(v, v, v.pontos) for v in cob.vigas]
        assert g.apoiado_em((FACE, 3.0), cob.lajes[0]) is not livre


def test_o_campo_vazio_nao_muda_a_assinatura_da_planta():
    assert "bordas_livres" not in sem_desenho({"nome": "L1", "bordas_livres": []})
    assert "bordas_livres" in sem_desenho({"nome": "L1", "bordas_livres": [[(0.0, 0.0), (1.0, 0.0)]]})
