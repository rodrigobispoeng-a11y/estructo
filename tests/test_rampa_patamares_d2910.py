"""D-2910 (OBRA-7, L8001 e L8003): rampa de escada sem vigas inclinadas, ligada ao patamar de nível auxiliar.

Caso à mão (planta Tipo na cota 3,00 sobre a Fundação na 0,00), faixa de 1,00 m de largura (y de 0 a 1), 12 cm:
- rampa R1: pé em x = 0 (desnível 2,40, sobre viga fictícia) e topo em x = 4,00 (desnível 1,20), lados livres;
- patamar L1 no nível auxiliar 1 (desnível 1,20): x de 4,00 a 5,00;
- viga VP 20 × 40 no nível 1, em x = 5,00, de y = −0,50 a 1,50, nos pilares P1 e P2.

Oráculos (Beer e Johnston, *Estática*, 9.ª ed., 4.1 e 6.7; *Mecânica dos materiais*, 7.ª ed., ap. D):
- carga em projeção horizontal, sem 1/cos α, como o TQS (D-1673): 25 × 0,12 = 3,00 kN/m² × 1,00 m na rampa = 12,00 kN;
- viga quebrada pé–patamar–VP, com carga vertical e apoio do pé vertical: os momentos e a reação do pé são os da viga reta
  de vão L = 5,00 m em projeção. Com q = 3,00 kN/m, o pé recebe q·L/2 = 7,50 kN se a VP não prende o giro e 3·q·L/8 =
  5,63 kN se ela engasta: a reação fica entre os dois;
- flecha da faixa em projeção: E·I = 21.287 MPa (fck 20, 0,85 × 5600 × √20) × 1,00 × 0,12³/12 = 3.065 kN·m²; biapoiada
  5·q·L⁴/(384·E·I) = 7,97 mm. Solta do patamar, a rampa era mecanismo ou balanço: o deslocamento passava disso."""
import math

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico, rampas
from estructo.analitico import transferencia as tr
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, NivelAuxiliar, Pavimento, Projeto
from estructo.modelo import elementos as el

PP_RAMPA = 12.00


def _caso(com_rampa: bool = True, por_cima: bool = False):
    ed = Edificio("U", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo")], modelo_estrutural="VI")
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    for nome, y in (("P1", -0.5), ("P2", 1.5)):
        p = el.Pilar(nome, id=nome, x=5.0, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    tipo.niveis_auxiliares = [NivelAuxiliar(1, 1.20, "Patamar")]
    tipo.vigas.append(el.Viga("VP", id="VP", b=0.20, h=0.40, pontos=[(5.0, -0.5), (5.0, 1.5)], nivel_auxiliar=1))
    tipo.lajes += [
        el.Laje("R1", id="R1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 1.0), (0.0, 1.0)], espessura=0.12,
                rampa=[2.40, 1.20, 1.20, 2.40] if com_rampa else [], rampa_apoiada=[True, False]),
        el.Laje("L1", id="L1", contorno=[(4.0, 0.0), (5.0, 0.0), (5.0, 1.0), (4.0, 1.0)], espessura=0.12, nivel_auxiliar=1)]
    if por_cima:
        tipo.lajes.append(el.Laje("LC", id="LC", contorno=[(4.0, 0.0), (5.0, 0.0), (5.0, 1.0), (4.0, 1.0)], espessura=0.12))
    return proj, ed, tipo


def _soma_z(snap, r):
    return sum(v[2] for v in r.reacoes.values())


def _do_pe(snap, r):
    nos = {n.id: n for n in snap.nos}
    return sum(v[2] for n, v in r.reacoes.items() if abs(nos[n].x) < 1e-6)


def test_patamar_e_viga_entram_na_grelha_da_planta():
    proj, ed, tipo = _caso()
    assert rampas.grupo(ed, tipo.id, 1) == {"VP": 1, "L1": 1}
    assert grelha.niveis_da_planta(ed, tipo.id) == [0]
    snap = grelha.carregada(proj, ed, tipo.id)
    assert snap.erros == []
    r = ss.resolver_snapshot(snap, "PP")
    pe = _do_pe(snap, r)
    assert 5.63 * 0.97 <= pe <= 7.50 * 1.01
    minimo = min(r.deslocamentos[n.id][2] for n in snap.nos)
    assert -7.97e-3 * 1.15 <= minimo < 0.0


def test_carga_da_rampa_em_projecao():
    proj, ed, tipo = _caso()
    snap = grelha.carregada(proj, ed, tipo.id)
    nos = {n.id: n for n in snap.nos}
    comp = {b.id: math.hypot(nos[b.no_i].x - nos[b.no_j].x, nos[b.no_i].y - nos[b.no_j].y) for b in snap.barras}
    dono = {b.id: b.origem[0].elemento_id for b in snap.barras}
    total = -sum(c.q[2] * comp[c.barra_id] for c in snap.cargas if c.caso == "PP" and dono[c.barra_id] == "R1" and c.trecho is None)
    assert total == pytest.approx(PP_RAMPA, rel=1e-6)


def test_modelo_vi_com_a_rampa_inclinada():
    proj, ed, tipo = _caso()
    s = tr.transferir_edificio(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed)), isolar=False).portico
    assert s.erros == []
    nos = {n.id: n for n in s.nos}
    da_rampa = [b for b in s.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == "R1"]
    for b in da_rampa:                                       # o plano: z = 0,60 no pé e 1,80 no topo
        for n in (nos[b.no_i], nos[b.no_j]):
            assert n.z == pytest.approx(0.60 + 0.30 * n.x, abs=1e-6)
    topo = {n for b in da_rampa for n in (b.no_i, b.no_j) if abs(nos[n].x - 4.0) < 1e-6}
    do_patamar = {n for b in s.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == "L1" for n in (b.no_i, b.no_j)}
    assert topo and topo <= do_patamar                       # os mesmos nós, como no .GRE do TQS
    r = ss.resolver_snapshot(s, "PP")
    comp = {b.id: math.dist((nos[b.no_i].x, nos[b.no_i].y, nos[b.no_i].z), (nos[b.no_j].x, nos[b.no_j].y, nos[b.no_j].z))
            for b in da_rampa}
    assert -sum(c.q[2] * comp[c.barra_id] for c in s.cargas if c.caso == "PP" and c.barra_id in comp) == \
        pytest.approx(PP_RAMPA, rel=1e-6)
    assert 5.63 * 0.97 <= _do_pe(s, r) <= 7.50 * 1.01
    # análise global: inércia da laje × 0,3 (NBR 6118, 15.7.3), flecha 1 / 0,3 vezes a da seção inteira
    assert min(r.deslocamentos[n][2] for b in da_rampa for n in (b.no_i, b.no_j)) >= -7.97e-3 / 0.3 * 1.15


def test_laje_da_planta_por_cima_do_patamar_nao_se_junta():
    """Uma grelha só não separa o patamar da laje que passa por cima dele: cada nível segue com a sua."""
    _proj, ed, tipo = _caso(por_cima=True)
    assert rampas.grupo(ed, tipo.id, 1) == {}
    assert grelha.niveis_da_planta(ed, tipo.id) == [0, 1]


def test_sem_rampa_nada_muda():
    _proj, ed, tipo = _caso(com_rampa=False)
    assert rampas.grupo(ed, tipo.id, 1) == {}
    assert grelha.niveis_da_planta(ed, tipo.id) == [0, 1]


def test_rampa_solta_vira_aviso_na_central():
    """D-2911: a rampa sem os dados da inclinação, só com um pilar na quina do topo, pende em balanço de 4 m. À mão, a faixa
    engastada na ponta desce q·L⁴/(8·E·I) = 3,00 × 4⁴ / (8 × 3.065) = 31 mm; com o pilar só na quina, gira e desce mais.
    Com o limite em 20 mm sai um aviso preso à laje; com a rampa ligada, que desce menos de 8 mm, nenhum."""
    from estructo.analitico import central
    from estructo.analitico import deslocamento_absurdo as da
    from estructo.modelo import Criterio
    for solta in (True, False):
        proj, ed, tipo = _caso(com_rampa=not solta)
        proj.criterios.append(Criterio("analise_deslocamento_absurdo", 0.020, "edifício", ed.id))
        if solta:
            p = el.Pilar("P3", id="P3", x=3.9, y=0.1, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=ed.pavimentos[0].id)
            el.converter_pilar_antigo(ed, p)
            el.sincronizar_lances(ed, p)
            for lc in p.lances:
                lc.b, lc.h = 0.20, 0.20
            ed.pilares.append(p)
        snap = grelha.carregada(proj, ed, tipo.id)
        lista = da.diagnosticos(proj, ed, snap, {"PP": ss.resolver_snapshot(snap, "PP")})
        assert [d.elemento_id for d in lista] == (["R1"] if solta else [])
        if solta:
            (aviso,) = central.avisos_de_analise(proj, ed, central.diagnosticos_do_global({"Tipo": lista}))
            assert (aviso.codigo, aviso.elemento_id) == ("ANA-K3-DESLOCAMENTO", "R1") and "Tipo" in aviso.mensagem
            proj.criterios[-1].valor = 0.0
            assert da.diagnosticos(proj, ed, snap, {"PP": ss.resolver_snapshot(snap, "PP")}) == ()


def test_recalque_igual_em_toda_a_peca_nao_conta():
    """A laje que desce inteira com o apoio (recalque, encurtamento dos pilares) não é deslocamento absurdo."""
    from estructo.analitico import deslocamento_absurdo as da
    proj, ed, tipo = _caso()
    snap = grelha.carregada(proj, ed, tipo.id)

    class Recalque:
        deslocamentos = {n.id: (0.0, 0.0, -0.30, 0.0, 0.0, 0.0) for n in snap.nos}
    assert da.diagnosticos(proj, ed, snap, {"PP": Recalque}) == ()


LDF = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
 3 400.0, 100.0
 4 0.0, 100.0
 5 500.0, 0.0
 6 500.0, 100.0
 7 0.0, 50.0
  VF EIXO FIC 2 7    1 PF 0 0 20.00 20.00 0 DFS 240.00    7 N DFS 240.00    4 PF 0 0 20.00 20.00 0 DFS 240.00
  R1 'R1' GRE AREA 40000.0 INC 400.00 100.00 120.00 240.00 2 0 180.00    1 LIV DFS 240.00    2 LIV DFS 120.00 -
     3 LIV DFS 120.00    4 LIV DFS 240.00 ANG 0.000
  L1 GRE PATAMAR AREA 10000.0    2 LIV    5 LIV    6 LIV    3 LIV ANG 0.000
FIM
DIMENSOES
  VF S1 20.0/50.0 S2 20.0/50.0
  R1 12.000 PAX -1 LARM 1 1
  L1 12.000 PAX 1 LARM 1 1
FIM
"""


def test_importa_a_rampa_de_lados_livres():
    """A sintaxe do LDF da OBRA-7: «INC» sem «LANCE», lados LIV, DFS nos vértices e o pé sobre a viga fictícia."""
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf

    def importar(texto):
        planta = PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(texto, 9.80665), niveis_auxiliares={1: 1.20})
        ed, avisos = edificio_de_ldf("Teste", [planta], 25.0)
        return ed, next(x for x in ed.pavimentos[0].lajes if x.nome == "R1"), avisos
    ed, r, avisos = importar(LDF)
    assert r.rampa == pytest.approx([2.40, 1.20, 1.20, 2.40]) and r.rampa_apoiada == [True, False]
    assert rampas.extremos(r) == [((0.0, 0.5), 2.40), ((4.0, 0.5), 1.20)]
    assert [ed.pavimentos[0].lajes[k].nivel_auxiliar for k in (0, 1)] == [0, 1]
    assert any("R1: rampa" in a and "pé sobre viga fictícia" in a and "D-2910" in a for a in avisos)
    # lado que desce sobre viga (sem LIV): a rampa entre vigas inclinadas da OBRA-4 segue plana (D-1673)
    _ed, r, avisos = importar(LDF.replace("1 LIV DFS 240.00", "1 DFS 240.00"))
    assert r.rampa == [] and any("como laje plana na grelha" in a for a in avisos)


def test_rampa_anda_com_a_laje_e_volta_do_arquivo(tmp_path):
    from estructo.modelo import arquivo, comandos
    proj, ed, tipo = _caso()
    r = tipo.lajes[0]
    r.contorno = [(-y, x) for x, y in r.contorno]                       # girada: os desníveis são dos vértices
    assert rampas.extremos(r)[0] == ((-0.5, 0.0), 2.40) and rampas.desnivel_no_ponto(r, -0.2, 2.0) == pytest.approx(1.80)
    arquivo.salvar(proj, tmp_path / "r.estr")
    lida = arquivo.abrir(tmp_path / "r.estr").edificios[0].pavimentos[1].lajes[0]
    assert (lida.rampa, lida.rampa_apoiada) == (r.rampa, r.rampa_apoiada)
    assert {"rampa", "rampa_apoiada"} <= comandos.FORA_DA_COPIA["Laje"]


def test_vertice_a_mais_no_contorno_avisa():
    from estructo.modelo import validar
    proj, _ed, tipo = _caso()
    tipo.lajes[0].contorno.insert(1, (2.0, 0.0))
    assert rampas.extremos(tipo.lajes[0]) == []
    assert any(p.caminho.endswith(".rampa") for p in validar(proj))


# --- vizinhança da rampa (revisão de 24/12/2026) ----------------------------------------------------------------------
def _da_escada(snap):
    nos = {n.id: n for n in snap.nos}
    barras = {b.id: b for b in snap.barras}
    soma = 0.0
    for c in snap.cargas:
        if c.origem[0].elemento_id == "E1" and c.caso == "PP":
            b = barras[c.barra_id]
            comp = c.trecho[1] - c.trecho[0] if c.trecho else math.dist(
                (nos[b.no_i].x, nos[b.no_i].y), (nos[b.no_j].x, nos[b.no_j].y))
            soma -= c.q[2] * comp
    return soma


@pytest.mark.parametrize("y", [1.5, 1.7])           # largura 1,00: a ponta encosta no patamar ou fica a 0,20 m dele
def test_carga_da_escada_que_chega_ao_patamar_nao_se_perde(y):
    """O nível do patamar passa à grelha da planta, e a metade do lance que chegava nele vai junto: a mesma força."""
    somas = []
    for com_rampa in (False, True):
        proj, ed, tipo = _caso(com_rampa=com_rampa)
        tipo.escadas.append(el.Escada("E1", id="E1", pontos=[(4.5, y + 3.0), (4.5, y - 0.5)], largura=1.0, espessura=0.10,
                                      espelho=0.175, piso=0.28, desnivel_inicio=2.60, desnivel_fim=1.20))
        niveis = grelha.niveis_da_planta(ed, tipo.id)
        somas.append(sum(_da_escada(grelha.carregada(proj, ed, tipo.id, 1, n)) for n in niveis))
    assert somas[0] > 1.0 and somas[1] == pytest.approx(somas[0], rel=1e-9)


@pytest.mark.parametrize("eixo", [[(5.0, -0.5), (5.0, 1.5)], [(4.5, -0.5), (4.5, 1.5)]])
def test_viga_da_planta_sobre_o_patamar_nao_se_funde_com_ele(eixo):
    """V1 da planta, 1,20 m acima da VP ou do meio do patamar: numa grelha só, as duas dividiriam os nós e a carga."""
    from estructo.analitico import central
    proj, ed, tipo = _caso()
    tipo.vigas.append(el.Viga("V1", id="V1", b=0.20, h=0.40, pontos=eixo))
    assert rampas.grupo(ed, tipo.id, 1) == {} and grelha.niveis_da_planta(ed, tipo.id) == [0, 1]
    (aviso,) = [d for d in grelha.gerar(proj, ed, tipo.id).diagnosticos if d.codigo == "K3-RAMPA-SOLTA"]
    assert aviso.elemento_id == "R1" and "V1" in aviso.mensagem and aviso.codigo in central.DO_GLOBAL


def test_viga_da_planta_no_pilar_do_patamar_nao_atrapalha():
    """A V1 que só encontra a VP no pilar P2 não impede a ligação."""
    _proj, ed, tipo = _caso()
    tipo.vigas.append(el.Viga("V1", id="V1", b=0.20, h=0.40, pontos=[(5.0, 1.5), (8.0, 1.5)]))
    assert rampas.grupo(ed, tipo.id, 1) == {"VP": 1, "L1": 1}


def test_viga_da_planta_que_cruza_a_rampa_avisa():
    proj, ed, tipo = _caso()
    tipo.vigas.append(el.Viga("V2", id="V2", b=0.20, h=0.40, pontos=[(2.0, -0.5), (2.0, 1.5)]))
    assert "V2" in rampas.ligacoes_perdidas(ed, tipo.id)["R1"]


def _pilar(ed, nome, x, y, morre=None):
    p = el.Pilar(nome, id=nome, x=x, y=y, nasce_pavimento_id=ed.pavimentos[0].id,
                 morre_pavimento_id=(morre or ed.pavimentos[0]).id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)


def _resolve_nos_dois(proj, ed, tipo):
    g = grelha.carregada(proj, ed, tipo.id)
    vi = tr.transferir_edificio(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed)), isolar=False).portico
    return [(s, ss.resolver_snapshot(s, "PP")) for s in (g, vi)]


def test_rampa_que_chega_na_viga_do_patamar_se_liga():
    """Viga VT na borda do patamar, onde a rampa chega: o contorno vai ao eixo e ocupa meia largura da viga, na cota dela.
    À mão: apoiada no pé e na VT, a rampa de 4,00 m dá ao pé q·L/2 = 6,00 kN, ou 3·q·L/8 = 4,50 kN com a VT engastando."""
    proj, ed, tipo = _caso()
    tipo.vigas.append(el.Viga("VT", id="VT", b=0.20, h=0.40, pontos=[(4.0, -0.5), (4.0, 1.5)], nivel_auxiliar=1))
    _pilar(ed, "P4", 4.0, -0.5)
    _pilar(ed, "P5", 4.0, 1.5)
    assert rampas.grupo(ed, tipo.id, 1) == {"VP": 1, "L1": 1, "VT": 1} and rampas.ligacoes_perdidas(ed, tipo.id) == {}
    for s, r in _resolve_nos_dois(proj, ed, tipo):
        assert 4.50 * 0.97 <= _do_pe(s, r) <= 6.00 * 1.01


def test_segunda_rampa_que_sai_do_patamar_se_liga():
    """R2 sobe da VP, no eixo dela, a uma viga da planta: carga total = PP das duas rampas, do patamar e das vigas."""
    proj, ed, tipo = _caso()
    tipo.lajes.append(el.Laje("R2", id="R2", contorno=[(5.0, 0.0), (9.0, 0.0), (9.0, 1.0), (5.0, 1.0)], espessura=0.12,
                              rampa=[1.20, 0.0, 0.0, 1.20], rampa_apoiada=[False, True]))
    assert rampas.grupo(ed, tipo.id, 1) == {"VP": 1, "L1": 1} and rampas.ligacoes_perdidas(ed, tipo.id) == {}
    s, r = _resolve_nos_dois(proj, ed, tipo)[0]
    nos = {n.id: n for n in s.nos}
    do_topo = sum(v[2] for n, v in r.reacoes.items() if abs(nos[n].x - 9.0) < 1e-6)
    assert 4.50 * 0.97 <= do_topo <= 6.00 * 1.01             # vão de 4,00 m entre a VP e a viga fictícia do topo
    assert min(d[2] for d in r.deslocamentos.values()) >= -7.97e-3 * 1.15


def test_rampa_que_passa_por_baixo_do_patamar_nao_se_liga():
    """R2 cruza por baixo da VP e do patamar, 1,00 m ou mais abaixo: não é chegada."""
    _proj, ed, tipo = _caso()
    tipo.lajes.append(el.Laje("R2", id="R2", contorno=[(4.2, -2.0), (4.8, -2.0), (4.8, 3.0), (4.2, 3.0)], espessura=0.12,
                              rampa=[3.40, 3.40, 2.20, 2.20], rampa_apoiada=[True, True]))
    assert rampas.grupo(ed, tipo.id, 1) == {} and "R2" in rampas.ligacoes_perdidas(ed, tipo.id)["R1"]


def test_pe_da_rampa_nao_se_prende_ao_pilar_perto():
    """Modelo VI com um pilar a 0,42 m do canto do pé: o apoio fica nos nós do pé, com as mesmas reações sem o pilar."""
    reacoes = []
    for com_pilar in (False, True):
        proj, ed, _tipo = _caso()
        if com_pilar:
            p = el.Pilar("P3", id="P3", x=-0.3, y=-0.3, nasce_pavimento_id=ed.pavimentos[0].id, morre_pavimento_id=ed.pavimentos[0].id)
            el.converter_pilar_antigo(ed, p)
            el.sincronizar_lances(ed, p)
            for lc in p.lances:
                lc.b, lc.h = 0.20, 0.20
            ed.pilares.append(p)
        s = tr.transferir_edificio(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed)), isolar=False).portico
        nos = {n.id: n for n in s.nos}
        r = ss.resolver_snapshot(s, "PP")
        reacoes.append([v[2] for _y, v in sorted((nos[n].y, v) for n, v in r.reacoes.items() if abs(nos[n].x) < 1e-6)])
    assert reacoes[1] == pytest.approx(reacoes[0], rel=1e-6)


def test_modelo_iv_leva_ao_portico_o_que_nao_vai_ao_pe():
    """Equilíbrio: a carga da rampa e do patamar chega à VP menos a reação do pé, que fica no apoio fora do pórtico."""
    proj, ed, tipo = _caso()
    ed.modelo_estrutural = "IV"
    g = grelha.carregada(proj, ed, tipo.id)
    rg = ss.resolver_snapshot(g, "PP")
    s0 = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    s = tr.transferir_edificio(proj, ed, s0, isolar=False).portico
    antes, depois = (_soma_z(x, ss.resolver_snapshot(x, "PP")) for x in (s0, s))
    nos = {n.id: n for n in g.nos}
    comp = {b.id: math.hypot(nos[b.no_i].x - nos[b.no_j].x, nos[b.no_i].y - nos[b.no_j].y) for b in g.barras if b.tipo == "grelha_laje"}
    lajes = -sum(c.q[2] * comp[c.barra_id] for c in g.cargas if c.caso == "PP" and c.barra_id in comp)
    assert depois - antes == pytest.approx(lajes - _do_pe(g, rg), rel=1e-6)


def test_pavimento_repetido():
    """As duas ocorrências levam a rampa, cada uma com a grelha na cota dela."""
    proj, ed, tipo = _caso()
    tipo.repeticoes = 2
    for k in (1, 2):
        assert rampas.grupo(ed, tipo.id, k) == {"VP": 1, "L1": 1}
    assert [x for x in grelha.grelhas_da_transferencia(ed) if x[0] == tipo.id] == [(tipo.id, 1, 0), (tipo.id, 2, 0)]


def test_limite_do_portico_pela_rigidez_reduzida():
    """No pórtico a laje tem 0,3 da inércia: 5 cm na grelha são 16,7 cm ali."""
    from estructo.analitico import deslocamento_absurdo as da
    proj, ed, tipo = _caso()
    snap = grelha.carregada(proj, ed, tipo.id)

    def com(desce):
        class R:
            deslocamentos = {n.id: (0.0, 0.0, -desce if n.x < 0.01 else 0.0, 0.0, 0.0, 0.0) for n in snap.nos}
        return [d.codigo for d in da.diagnosticos(proj, ed, snap, {"PP": R}, da.PORTICO)]
    assert com(0.16) == [] and com(0.17) == ["K2-DESLOCAMENTO"]


# --- a carga do pé no pavimento de baixo (D-2912) ---------------------------------------------------------------------
def _caso_com_viga_no_pe(criterio: str | None = None):
    """O caso da planta Tipo com a planta Baixo na cota do pé (0,60) e a viga VB 20 × 40 sob ele, em x = 0, nos pilares PB1
    e PB2. Carga variável de 2,00 kN/m² na rampa. À mão: metade da rampa no pé = 12,00 / 2 = 6,00 kN de peso próprio e
    2,00 × 4,00 × 1,00 / 2 = 4,00 kN da variável."""
    from estructo.modelo import Criterio
    from estructo.modelo.elementos import CargaAplicada
    proj, ed, tipo = _caso()
    baixo = Pavimento("Baixo", 0.6, 2.4, "Tipo")
    ed.pavimentos.insert(1, baixo)
    ed.pavimentos[0].pe_direito = 3.0
    ed.pilares.clear()
    _pilar(ed, "P1", 5.0, -0.5, baixo)
    _pilar(ed, "P2", 5.0, 1.5, baixo)
    _pilar(ed, "PB1", 0.0, -0.5)
    _pilar(ed, "PB2", 0.0, 1.5)
    baixo.vigas.append(el.Viga("VB", id="VB", b=0.20, h=0.40, pontos=[(0.0, -0.5), (0.0, 1.5)]))
    tipo.lajes[0].cargas.append(CargaAplicada("Variável", 2.0, "uso"))
    if criterio:
        proj.criterios.append(Criterio("rampa_carga_do_pe", criterio, "edifício", ed.id))
    return proj, ed, tipo, baixo


def _da_rampa(snap):
    nos = {n.id: n for n in snap.nos}
    barras = {b.id: b for b in snap.barras}
    soma: dict = {}
    for c in snap.cargas:
        if c.origem and c.origem[0].elemento_id == "R1":
            b = barras[c.barra_id]
            comp = c.trecho[1] - c.trecho[0] if c.trecho else math.dist(
                (nos[b.no_i].x, nos[b.no_i].y), (nos[b.no_j].x, nos[b.no_j].y))
            chave = (c.caso, b.origem[0].elemento_id)
            soma[chave] = soma.get(chave, 0.0) - c.q[2] * comp
    return soma


def test_carga_do_pe_vai_a_viga_do_pavimento_de_baixo():
    proj, ed, _tipo, baixo = _caso_com_viga_no_pe()
    snap = grelha.carregada(proj, ed, baixo.id)
    assert _da_rampa(snap) == pytest.approx({("PP", "VB"): 6.00, ("Variável", "VB"): 4.00}, rel=1e-6)
    assert any(d.codigo == "K9-ESCADA-APOIO" and "rampa" in d.mensagem and d.elemento_id == "R1" for d in snap.diagnosticos)


def test_carga_do_pe_so_nas_barras_da_planta_de_baixo():
    """Na planta da rampa, a carga dela segue a mesma, com o pé em apoio rígido."""
    proj, ed, tipo, _baixo = _caso_com_viga_no_pe()
    assert {k: v for k, v in _da_rampa(grelha.carregada(proj, ed, tipo.id)).items()} == \
        pytest.approx({("PP", "R1"): PP_RAMPA, ("Variável", "R1"): 8.00}, rel=1e-6)


def test_criterio_em_nao_deixa_a_carga_fora_como_o_tqs():
    proj, ed, _tipo, baixo = _caso_com_viga_no_pe("Não")
    assert _da_rampa(grelha.carregada(proj, ed, baixo.id)) == {}


@pytest.mark.parametrize("modelo", ["IV", "VI"])
def test_carga_do_pe_chega_a_fundacao(modelo):
    """Equilíbrio do pórtico: com o critério, as bases dos pilares recebem 6,00 kN a mais de peso próprio."""
    somas = []
    for criterio in ("Não", "Sim"):
        proj, ed, _tipo, _baixo = _caso_com_viga_no_pe(criterio)
        ed.modelo_estrutural = modelo
        s = tr.transferir_edificio(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed)), isolar=False).portico
        r = ss.resolver_snapshot(s, "PP")
        nos = {n.id: n for n in s.nos}
        somas.append(sum(v[2] for n, v in r.reacoes.items() if abs(nos[n].z) < 1e-6))
    assert somas[1] - somas[0] == pytest.approx(6.00, rel=1e-4)


def test_pe_sem_planta_na_cota_avisa():
    from estructo.analitico import central
    proj, ed, tipo = _caso()
    (aviso,) = [d for d in grelha.carregada(proj, ed, tipo.id).diagnosticos if d.codigo == "K9-ESCADA-SEM-APOIO"]
    assert aviso.elemento_id == "R1" and "0.600 m do pé da rampa" in aviso.mensagem and aviso.codigo in central.DO_GLOBAL


@pytest.mark.parametrize("modelo", ["IV", "VI"])
def test_pe_de_escada_em_planta_so_de_vigas_chega_a_fundacao(modelo):
    """O lance de escada que desce do Tipo à planta Baixo, só com a VB: a metade do pé também chega às bases. Lance de 4,00 m
    em planta, 1,00 m de largura: o peso total é o do somatório; as duas metades chegam, menos nada."""
    from estructo.cargas import somatorios as som
    somas = []
    for com_escada in (False, True):
        proj, ed, tipo, baixo = _caso_com_viga_no_pe("Não")
        ed.modelo_estrutural = modelo
        tipo.lajes.clear()
        tipo.vigas[0].nivel_auxiliar = 0
        if com_escada:
            tipo.escadas.append(el.Escada("E1", id="E1", pontos=[(0.0, 0.5), (5.0, 0.5)], largura=1.0, espessura=0.12,
                                          espelho=0.16, piso=0.3333, desnivel_inicio=2.40, desnivel_fim=0.0))
            total = sum(p.total for p in som.somar(proj, ed, tipo.id, 1).parcelas if p.elemento_id == "E1" and p.caso == "PP")
        assert (baixo.id, 1, 0) in grelha.grelhas_da_transferencia(ed) or not com_escada
        s = tr.transferir_edificio(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed)), isolar=False).portico
        somas.append(_soma_z(s, ss.resolver_snapshot(s, "PP")))
    assert total > 10.0 and somas[1] - somas[0] == pytest.approx(total, rel=1e-4)
