"""S.3b: transferência das ações das lajes da grelha ao pórtico (ANA-02).

Oráculos independentes (conta à mão no próprio teste; γc = 25 kN/m³, NBR 6120:2019, tabela 1, concreto armado):
- laje L1 de 4,00 × 2,50 m, h = 0,12 m, sobre as vigas V1–V4 (b = 0,20 m, h = 0,50 m) nos eixos x = 0, 4 e
  y = 0, 2,5, pilares 0,20 × 0,20 m nos cantos, pé-direito 3,00 m;
- peso próprio da laje no vão livre entre as faces das vigas (K.4b, o peso uma vez só): 25 × 0,12 × 3,80 × 2,30
  = 26,22 kN, no centro (2,00; 1,25): ΣF·y = 32,775 kN·m e ΣF·x = 52,44 kN·m;
- carga por área sobre o contorno da laje (K.4a): q × 4,00 × 2,50, no mesmo centro;
- parede (K.4d): valor × comprimento, no meio da polilinha.
O pórtico, depois da transferência, tem de devolver nos apoios a soma das cargas dele (vigas e pilares, que ele já
tinha) mais as das lajes: equilíbrio global do corpo livre.
"""
import pytest

from estructo.analitico import cargas, portico, transferencia as tr
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from test_grelha_pavimento import _caso, _gerar

# D-378: oráculos com a carga da laje no contorno nos eixos (critério «Contorno da laje»)
pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos", "pp_portico_pelo_volume_antes_d2330")

GAMA = 25.0


def _modelo(vigas=("V1", "V2", "V3", "V4"), variavel=0.0, paredes=()):
    proj, ed, cob, laje = _caso(plastifica=False, vigas=vigas)
    if variavel:
        laje.cargas.append(el.CargaAplicada("Variável", variavel))
    laje.cargas_lineares = [el.CargaLinearLaje(list(p), "Permanente", v) for p, v in paredes]
    # G7 e G11 sem a regra da mola (D-183) e pórtico sem seção T e sem flexibilização (P1): fora do que o solver resolve
    for chave in ("grelha_apoio_elastico_independente", "grelha_apoio_laje_pilar_independente", "portico_secao_t",
                  "portico_flexibilizar_ligacoes"):
        proj.criterios.append(Criterio(chave, 0.0, "edifício", ed.id))
    g = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    return proj, ed, cob, g, p


def _reacao_vertical(snap, caso):
    r = ss.resolver_snapshot(snap, caso)
    return sum(v[2] for v in r.reacoes.values()), r


@pytest.mark.usefixtures("carga_laje_tributaria_no_teste_d2324")   # D-2324: oráculo com a carga da D-59
def test_peso_da_laje_chega_inteiro_ao_portico_no_lugar_certo():
    _proj, _ed, cob, g, p = _modelo()
    t = tr.transferir(p, [g])
    assert t.diagnosticos == ()
    entrada, saida = t.balanco[(cob.id, 1, 0, "PP")]
    peso = GAMA * 0.12 * 3.80 * 2.30                       # 26,22 kN
    assert entrada == pytest.approx((peso, peso * 1.25, peso * 2.0), rel=1e-9)
    assert saida == pytest.approx((peso, peso * 1.25, peso * 2.0), rel=1e-9)
    # pórtico: vigas entre as faces dos pilares, 2 × 3,80 + 2 × 2,30 = 12,20 m de 0,20 × 0,50; pilares 4 × 0,20 × 0,20 ×
    # 3,00; mais a laje
    total = GAMA * (12.20 * 0.20 * 0.50 + 4 * 0.20 * 0.20 * 3.00) + peso    # 68,72 kN
    antes, _r = _reacao_vertical(p, "PP")
    depois, r = _reacao_vertical(t.portico, "PP")
    assert antes == pytest.approx(total - peso, rel=1e-6)
    assert depois == pytest.approx(total, rel=1e-6)
    # simetria em x (as linhas da malha em x = 1, 2, 3 são simétricas em torno de x = 2): P1 = P2 e P4 = P3
    nos = {(round(t.portico.no(n).x, 3), round(t.portico.no(n).y, 3)): v[2] for n, v in r.reacoes.items()}
    assert nos[(0.0, 0.0)] == pytest.approx(nos[(4.0, 0.0)], rel=1e-6)
    assert nos[(0.0, 2.5)] == pytest.approx(nos[(4.0, 2.5)], rel=1e-6)


def test_cargas_ficam_nas_vigas_do_portico_com_a_origem_na_laje():
    _proj, _ed, cob, g, p = _modelo()
    laje = cob.lajes[0]
    t = tr.transferir(p, [g])
    vigas = {b.id: b for b in t.portico.barras if b.origem and b.origem[0].motivo == "trecho_viga"}
    novas = [c for c in t.portico.cargas_concentradas if c.caso == "PP"]
    assert novas and all(c.barra_id in vigas for c in novas)   # com vigas, nada vai direto ao pilar
    assert all(c.origem[0].elemento_id == laje.id and c.origem[0].motivo == tr.MOTIVO for c in novas)
    assert all(c.forca[0] == 0.0 and c.forca[1] == 0.0 and c.forca[2] < 0.0 for c in novas)
    # cada carga cai, em planta, sobre um nó de viga da grelha: as linhas da malha cortam as vigas em x = 1, 2, 3
    # (V1, V2) e y = 1, 2 (V3, V4); o pórtico tem a viga de eixo a eixo de pilar, sem offset em planta
    nos_malha = {(1.0, 0.0), (2.0, 0.0), (3.0, 0.0), (1.0, 2.5), (2.0, 2.5), (3.0, 2.5), (0.0, 1.0), (0.0, 2.0),
                 (4.0, 1.0), (4.0, 2.0)}
    pontos = set()
    for c in novas:
        b = vigas[c.barra_id]
        ni, nj = t.portico.no(b.no_i), t.portico.no(b.no_j)
        comp = ((nj.x - ni.x) ** 2 + (nj.y - ni.y) ** 2) ** 0.5
        t_ = c.posicao / comp
        pontos.add((round(ni.x + (nj.x - ni.x) * t_, 9), round(ni.y + (nj.y - ni.y) * t_, 9)))
    assert pontos == nos_malha
    # o pórtico novo não perdeu nada e tem hash próprio
    assert t.portico.hash != p.hash and len(t.portico.barras) == len(p.barras)
    assert any(x.chave == "grelhas_transferidas" for x in t.portico.parametros)


@pytest.mark.usefixtures("carga_laje_tributaria_no_teste_d2324")   # D-2324: oráculo com a carga da D-59
def test_carga_por_area_e_paredes_na_laje_e_na_viga():
    """Variável 2 kN/m² no contorno: 2 × 10 = 20 kN no centro. Paredes de 4 kN/m: uma no meio da laje, de (0,5; 1,5) a
    (3,5; 1,5), 12 kN em (2; 1,5); outra sobre o eixo da V1, de (1; 0) a (3; 0), 8 kN em (2; 0), que a K.4d põe nas
    barras de viga da grelha como carga distribuída parcial no trecho exato e a transferência leva assim ao pórtico
    (D-184, CT-D1, S.3e)."""
    paredes = ((((0.5, 1.5), (3.5, 1.5)), 4.0), (((1.0, 0.0), (3.0, 0.0)), 4.0))
    _proj, _ed, cob, g, p = _modelo(variavel=2.0, paredes=paredes)
    t = tr.transferir(p, [g])
    assert t.diagnosticos == ()
    variavel = 2.0 * 4.0 * 2.5
    perm = (12.0 + 8.0, 12.0 * 1.5 + 8.0 * 0.0, 12.0 * 2.0 + 8.0 * 2.0)
    for caso, esperado in (("Variável", (variavel, variavel * 1.25, variavel * 2.0)), ("Permanente", perm)):
        entrada, saida = t.balanco[(cob.id, 1, 0, caso)]
        assert entrada == pytest.approx(esperado, rel=1e-9, abs=1e-9)
        assert saida == pytest.approx(esperado, rel=1e-9, abs=1e-9)
        total, _r = _reacao_vertical(t.portico, caso)
        assert total == pytest.approx(esperado[0], rel=1e-6)
    # a parede sobre a V1 vai inteira para a V1 do pórtico
    v1 = next(v for v in cob.vigas if v.nome == "V1")
    barras = {b.id: b for b in t.portico.barras}
    da_v1 = {b for b in barras if barras[b].origem[0].elemento_id == v1.id}
    na_v1 = sum(-c.forca[2] for c in t.portico.cargas_concentradas if c.caso == "Permanente" and c.barra_id in da_v1)
    parciais = [c for c in t.portico.cargas if c.caso == "Permanente" and c.trecho is not None]
    assert parciais and {c.barra_id for c in parciais} <= da_v1
    # a parede inteira em carga parcial: 4 kN/m de x = 1 a x = 3 (a V1 do pórtico vai de eixo a eixo de pilar, x = 0 a 4,
    # sem offset, então a e b contam de x = 0; a grelha corta a parede no nó x = 2, e cada pedaço chega como um trecho)
    assert sum(-c.q[2] * (c.trecho[1] - c.trecho[0]) for c in parciais) == pytest.approx(8.0, rel=1e-9)
    assert all(c.q[2] == pytest.approx(-4.0, rel=1e-9) for c in parciais)
    trechos = sorted(c.trecho for c in parciais)
    assert trechos == [pytest.approx((1.0, 2.0), abs=1e-9), pytest.approx((2.0, 3.0), abs=1e-9)]
    assert na_v1 > 0.0          # e a parte da laje que a V1 recebe da parede do meio, pelos nós da grelha


def test_laje_lisa_vai_direto_aos_pilares():
    """Sem vigas: a laje apoia nos pilares pelo G14 (elo rígido da face ao centroide). Peso da laje = 25 × 0,12 ×
    (4,00 × 2,50 − 4 × 0,10 × 0,10), o quarto de cada pilar de canto dentro do contorno sai (29,88 kN)."""
    _proj, _ed, cob, g, p = _modelo(vigas=())
    t = tr.transferir(p, [g])
    assert t.diagnosticos == ()
    peso = GAMA * 0.12 * (4.0 * 2.5 - 4 * 0.10 * 0.10)
    entrada, saida = t.balanco[(cob.id, 1, 0, "PP")]
    assert entrada[0] == pytest.approx(peso, rel=1e-9)
    assert saida == pytest.approx(entrada, rel=1e-9)
    pilares = {b.id for b in t.portico.barras if b.origem[0].motivo == "lance_pilar"}
    assert {c.barra_id for c in t.portico.cargas_concentradas} <= pilares
    total, _r = _reacao_vertical(t.portico, "PP")
    assert total == pytest.approx(GAMA * 4 * 0.20 * 0.20 * 3.00 + peso, rel=1e-6)


def test_edificio_inteiro_tira_o_aviso_k4():
    proj, ed, cob, g, p = _modelo()
    assert any(d.codigo == "K4-LAJES-PORTICO" for d in p.diagnosticos)
    t = tr.transferir_edificio(proj, ed, p)
    assert not any(d.codigo == "K4-LAJES-PORTICO" for d in t.portico.diagnosticos)
    assert any(d.codigo == "S3-TRANSFERIDA" for d in t.portico.diagnosticos)
    assert t.balanco[(cob.id, 1, 0, "PP")] == tr.transferir(p, [g]).balanco[(cob.id, 1, 0, "PP")]


def test_viga_sem_barra_no_portico_bloqueia():
    """Se o pórtico não tem a viga (snapshot de outro modelo), a carga não some: erro no pórtico e o solver bloqueia."""
    _proj, _ed, _cob, g, p = _modelo()
    sem_vigas = p.__class__(**{**p.__dict__, "barras": tuple(b for b in p.barras
                                                             if b.origem[0].motivo != "trecho_viga")})
    t = tr.transferir(sem_vigas, [g])
    assert any(d.codigo == "S3-SEM-DESTINO" and d.gravidade == "erro" for d in t.diagnosticos)
    with pytest.raises(ss.Bloqueado):
        ss.resolver_snapshot(t.portico, "PP")


def test_grelha_bloqueada_propaga():
    """Mola G7 sem fórmula (eixo da viga fora do pilar circular, D-794): a grelha não resolve e a transferência não
    inventa resultado."""
    proj, ed, cob, laje = _caso(plastifica=False, vigas=())
    cob.lajes.clear()
    # D-375: a L com viga inclinada ganhou a regra das cordas; sem fórmula continua o eixo da viga fora do pilar
    # circular (Ø 0,40, eixo em y = 0,21; o apoio vem da largura da viga, D-794)
    cob.vigas.append(el.Viga("VD", b=0.20, h=0.50, pontos=[(0.0, 0.21), (4.0, 0.21)]))
    p1 = ed.pilares[0]
    p1.forma = "Circular"
    for lc in p1.lances:
        lc.b = lc.h = 0.40
    g = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    with pytest.raises(ss.Bloqueado):
        tr.transferir(p, [g])


def test_mesma_grelha_nao_se_transfere_duas_vezes():
    _proj, _ed, _cob, g, p = _modelo()
    uma = tr.transferir(p, [g])
    duas = tr.transferir(uma.portico, [g])
    assert any(d.codigo == "S3-REPETIDA" and d.gravidade == "erro" for d in duas.diagnosticos)
    assert duas.portico.cargas_concentradas == uma.portico.cargas_concentradas


def test_pilar_com_topo_levantado_recebe_a_laje_lisa():
    """T.10h (VI.10, OBRA-2/OBRA-3): o pilar que morre na planta com `desnivel_topo` = −0,30 m tem o nó do topo 30 cm
    acima da cota da planta; a laje lisa que apoia nele não pode ficar sem destino (S3-SEM-DESTINO). O peso chega
    inteiro (o mesmo da laje lisa sem desnível, 29,88 kN) e o pórtico devolve o peso dos pilares, agora com 3,30 m."""
    proj, ed, cob, laje = _caso(plastifica=False, vigas=())
    for p in ed.pilares:
        p.desnivel_topo = -0.30
    for chave in ("grelha_apoio_elastico_independente", "grelha_apoio_laje_pilar_independente", "portico_secao_t",
                  "portico_flexibilizar_ligacoes"):
        proj.criterios.append(Criterio(chave, 0.0, "edifício", ed.id))
    g = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = tr.transferir(p, [g])
    assert not any(d.codigo == "S3-SEM-DESTINO" for d in t.diagnosticos)
    peso = GAMA * 0.12 * (4.0 * 2.5 - 4 * 0.10 * 0.10)
    entrada, saida = t.balanco[(cob.id, 1, 0, "PP")]
    assert saida == pytest.approx(entrada, rel=1e-9)
    total, _r = _reacao_vertical(t.portico, "PP")
    assert total == pytest.approx(GAMA * 4 * 0.20 * 0.20 * 3.30 + peso, rel=1e-6)
