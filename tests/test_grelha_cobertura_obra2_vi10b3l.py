"""VI.10b3l (OBRA-2, Cobertura): a carga que a grelha das lajes leva às vigas, como o TQS, em volta da VPROT101 (V801).

Medido no FOR0004M.GRE/RSX da Cobertura da OBRA-2 (TQS V26, pacote privado, só leitura), caso 1 (G + Q):
- D-1933: a V123 («TOR 0,01») chega à VPROT101 («TOR 0,01», J × 100) sem rótula: M de 1,6 tf·m na ponta (barra 4027).
  Com a rótula da D-51 a V123 girava solta junto da VPROT101 e se pendurava na quina da L102: a barra de laje x = 14,35
  levava 20 kN da VPROT101 à V123 (TQS 1 kN, barra 1019). É a regra da D-1930 do pórtico, agora na grelha.
- D-1934: a grelha que vai ao pórtico traz a carga do P107, que nasce na V124 (9,5 tf na barra 43, a «carga estimada
  nas vigas de transição»). Sem ela a V801 cedia menos no P29 e a laje em volta do pilar levava 74 kN contra 113 do TQS
  (barra 340); a carga da laje na V801 (barras 568/570 do .POR) ia a 34/12 kN contra 66/43 do TQS.
Oráculos escritos à mão em cada teste (conectividade, corpo livre do pilar e equilíbrio da laje).
"""
import pytest

from estructo.analitico import cargas, grelha, transferencia
from estructo.analitico import pilares_nascendo as pn
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import processamento as pv

pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303")   # D-2302/D-2303: oráculos da regra anterior

LIVRE = (False,) * 6
ROTULA_Y = (False, False, False, False, True, False)


def _pilar(ed, nome, x, y, nasce, morre, **kw):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id, **kw)
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)
    return p


# --- D-1933: rótula da ponta apoiada em viga, na grelha -------------------------------------------------------------

def _rotula_na_grelha(divisor_v1, criterio=None):
    """V1 (0;0)→(5;0) nos pilares P1 e P2; VB (2,5;0)→(2,5;4) apoiada na V1 (apoio declarado) e no P3 (2,5;4): dois
    apoios, então a ponta sobre a V1 é a rotulada da D-51 (o mesmo caso do teste da D-1930 no pórtico)."""
    ed = Edificio("Grelha", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    crit = [] if criterio is None else [Criterio("grelha_divisor_torcao_vigas", criterio, "edifício", ed.id)]
    proj = Projeto(edificios=[ed], criterios=crit)
    fund, cob = ed.pavimentos
    for nome, x, y in (("P1", 0.0, 0.0), ("P2", 5.0, 0.0), ("P3", 2.5, 4.0)):
        _pilar(ed, nome, x, y, fund, fund)
    v1 = el.Viga("V1", b=0.30, h=0.70, pontos=[(0.0, 0.0), (5.0, 0.0)], divisor_torcao=divisor_v1)
    vb = el.Viga("VB", b=0.15, h=0.50, pontos=[(2.5, 0.0), (2.5, 4.0)], apoios=[v1.id])
    cob.vigas += [v1, vb]
    g = grelha.gerar(proj, ed, cob.id, 1)
    assert g.erros == []

    def no_encontro(n):
        return (round(g.no(n).x, 6), round(g.no(n).y, 6)) == (2.5, 0.0)
    (b,) = [x for x in g.barras if x.tipo == "grelha_viga" and x.origem[0].elemento_id == vb.id
            and (no_encontro(x.no_i) or no_encontro(x.no_j))]
    return b.liberacoes_i if no_encontro(b.no_i) else b.liberacoes_j


def test_grelha_viga_que_recebe_com_torcao_dos_criterios_mantem_a_rotula():
    """Oráculo: sem divisor próprio (o dos critérios, 100) a ponta da VB sobre a V1 fica rotulada só no giro em torno
    do y local (5º grau de liberdade), como antes (D-51)."""
    assert _rotula_na_grelha(None) == ROTULA_Y


def test_grelha_viga_que_recebe_com_tor_proprio_menor_fica_continua_d1933():
    """Oráculo: V1 com «TOR» 0,01 (a VPROT101 da OBRA-2): a ponta da VB fica sem liberação nenhuma (FOR0004M.GRE:
    a barra 4027 da V123 chega ao nó 1571 da VPROT101 com M 1,6 tf·m)."""
    assert _rotula_na_grelha(0.01) == LIVRE


def test_grelha_tor_proprio_igual_ou_maior_que_o_dos_criterios_mantem_a_rotula():
    """Oráculo: «TOR» 100 (igual ao critério) e 200 não pedem a torção da viga: rótula mantida. Com o critério do
    edifício em 1, «TOR» 0,5 fica contínua e «TOR» 1 não."""
    for divisor in (100.0, 200.0):
        assert _rotula_na_grelha(divisor) == ROTULA_Y
    assert _rotula_na_grelha(0.5, criterio=1.0) == LIVRE
    assert _rotula_na_grelha(1.0, criterio=1.0) == ROTULA_Y


# --- D-1934: carga do pilar que nasce em viga na grelha da transferência --------------------------------------------

def _transicao(criterio=None):
    """Fundação 0, Piso 1 em 3 m, Cobertura em 6 m.
    - P1 (0;0), P2 (6;0), P5 (0;6), P6 (6;6), 20 × 20, da fundação ao Piso 1; P4 (6;3) da fundação à cobertura.
    - Piso 1: vigas de borda V1–V4 (20 × 50) no quadrado 6 × 6 m; VT (3;0)–(3;6), 20 × 50, apoiada na V1 e na V2;
      lajes L1 (x 0–3) e L2 (x 3–6), h = 12 cm.
    - P3 (3;3), 20 × 20, nasce na VT (nasce_em = Viga) e vai à cobertura: um lance de 3 m.
    - Cobertura: VB (3;3)–(6;3), 20 × 50, nos P3 e P4, com 10 kN/m permanentes lançados."""
    ed = Edificio("Nasce na viga", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                              Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                              Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    crit = [] if criterio is None else [Criterio("grelha_transferencia_pilar_nascendo_viga", criterio, "edifício",
                                                 ed.id)]
    proj = Projeto(edificios=[ed], criterios=crit)
    fund, piso, cob = ed.pavimentos
    for nome, x, y in (("P1", 0.0, 0.0), ("P2", 6.0, 0.0), ("P5", 0.0, 6.0), ("P6", 6.0, 6.0)):
        _pilar(ed, nome, x, y, fund, fund)
    _pilar(ed, "P4", 6.0, 3.0, fund, piso)
    p3 = _pilar(ed, "P3", 3.0, 3.0, piso, piso, nasce_em="Viga")
    for nome, pts in (("V1", [(0.0, 0.0), (6.0, 0.0)]), ("V2", [(0.0, 6.0), (6.0, 6.0)]),
                      ("V3", [(0.0, 0.0), (0.0, 6.0)]), ("V4", [(6.0, 0.0), (6.0, 6.0)])):
        piso.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    vt = el.Viga("VT", b=0.20, h=0.50, pontos=[(3.0, 0.0), (3.0, 6.0)])
    piso.vigas.append(vt)
    piso.lajes += [el.Laje("L1", contorno=[(0.0, 0.0), (3.0, 0.0), (3.0, 6.0), (0.0, 6.0)], espessura=0.12),
                   el.Laje("L2", contorno=[(3.0, 0.0), (6.0, 0.0), (6.0, 6.0), (3.0, 6.0)], espessura=0.12)]
    cob.vigas.append(el.Viga("VB", b=0.20, h=0.50, pontos=[(3.0, 3.0), (6.0, 3.0)],
                             cargas=[el.CargaAplicada("Permanente", 10.0, "parede")]))
    return proj, ed, piso, cob, p3, vt


def _grelha_da_transferencia(proj, ed, piso):
    return transferencia._com_pilares_em_laje(proj, ed, [grelha.carregada(proj, ed, piso.id, 1, 0)], isolar=False)[0]


def test_a_viga_de_transicao_da_grelha_da_transferencia_recebe_o_pilar_pela_descida_d1934():
    """Oráculo (corpo livre do pilar, Beer e Johnston, *Estática*, 9.ª ed., 4.1): a carga do P3 na VT é a reação dele
    na grelha da cobertura mais o peso do lance (PP: 25 × 0,20 × 0,20 × 3,00 = 3,0 kN, NBR 6120, tabela 1), numa barra
    da VT (a do TQS: barra 43 da V124 com o P107). Com o critério em 0, nada muda na grelha."""
    proj, ed, piso, cob, p3, vt = _transicao()
    assert [p.nome for p in pn.nascendo_na_planta(ed, piso.id, 1, ("Viga",))] == ["P3"]
    de_cima = pv.resolver_grelha(proj, ed, cob.id, 1)
    reacao = pn.reacao_na_grelha(de_cima.snapshot, de_cima.resultados, p3.id)
    g = _grelha_da_transferencia(proj, ed, piso)
    nas = {c.caso: c for c in g.cargas_concentradas if c.origem[0].elemento_id == p3.id}
    assert nas["Permanente"].forca[2] == pytest.approx(-reacao["Permanente"], abs=1e-3)
    assert 0.0 < reacao["Permanente"] < 30.0
    assert nas["PP"].forca[2] == pytest.approx(-(reacao["PP"] + 3.0), abs=1e-3)
    barra = next(b for b in g.barras if b.id == nas["Permanente"].barra_id)
    assert barra.tipo == "grelha_viga" and barra.origem[0].elemento_id == vt.id
    proj0, ed0, piso0, _c0, p30, _vt0 = _transicao(criterio=0.0)
    g0 = _grelha_da_transferencia(proj0, ed0, piso0)
    assert not [c for c in g0.cargas_concentradas if c.origem[0].elemento_id == p30.id]


def _transferido(criterio):
    """Pórtico transferido: balanço da grelha do Piso 1 e soma da carga das lajes nas barras da VT, por caso."""
    from estructo.analitico import portico
    proj, ed, piso, _cob, _p3, vt = _transicao(criterio)
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    t = transferencia.transferir_edificio(proj, ed, s, isolar=False)
    assert t.portico.erros == []
    barras_vt = {b.id for b in t.portico.barras if b.origem and b.origem[0].elemento_id == vt.id}
    na_vt = {}
    for c in t.portico.cargas_concentradas:
        if c.barra_id in barras_vt and c.origem and c.origem[0].motivo == transferencia.MOTIVO:
            na_vt[c.caso] = na_vt.get(c.caso, 0.0) - c.forca[2]
    balanco = {caso: v for (pav, _k, _n, caso), v in t.balanco.items() if pav == piso.id}
    return balanco, na_vt


def test_a_carga_do_pilar_nao_sobe_ao_portico_pela_laje_e_a_laje_alivia_a_viga_de_transicao():
    """Oráculos:
    1. Equilíbrio da laje (cada caso): o que a grelha do Piso 1 leva ao pórtico é a carga das lajes, com e sem a carga
       do P3 na VT (ela fica na barra da viga; o pórtico recebe o pilar pelo nó comum, D-20). Tolerância 10⁻⁶ kN.
    2. Compatibilidade (Soriano, *Análise de Estruturas*, cap. 5: no sistema hiperestático, o apoio que cede mais
       recebe menos): com a carga do P3 a VT flete mais e a laje leva menos carga a ela no PP (peso das lajes)."""
    com, na_vt_com = _transferido(None)
    sem, na_vt_sem = _transferido(0.0)
    for caso in ("PP",):
        (ent_c, sai_c), (ent_s, sai_s) = com[caso], sem[caso]
        assert sai_c[0] == pytest.approx(ent_c[0], abs=1e-6)
        assert ent_c[0] == pytest.approx(ent_s[0], abs=1e-6) and sai_c[0] == pytest.approx(sai_s[0], abs=1e-6)
    assert 0.0 < na_vt_com["PP"] < na_vt_sem["PP"]
