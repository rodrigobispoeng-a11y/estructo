"""D-2880 (OBRA-7, L8001 e L8003): rampa de escada sem vigas inclinadas, ligada ao patamar de nível auxiliar.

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
from estructo.analitico import grelha, modelo_vi, portico, rampas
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
    """D-2881: a rampa sem os dados da inclinação, só com um pilar na quina do topo, pende em balanço de 4 m. À mão, a faixa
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
    assert any("R1: rampa" in a and "pé sobre viga fictícia" in a and "D-2880" in a for a in avisos)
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
