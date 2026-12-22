"""K.9a2 (D-112): pórtico e grelha com o nível auxiliar da planta (PAX do TQS).

Caso à mão: Fundação (cota 0, altura 3,00) e Tipo (cota 3,00). Pilares 20 × 20: P1 (0; 0), P2 (4; 0), P3 (0; 3),
P4 (4; 3), com um lance de 0 a 3,00 m (nascem e morrem na Fundação). No Tipo: V1 (P1–P2) e V2 (P3–P4) 20 × 50 no
nível da planta; VE1 20 × 35 de P1 a P3 (x = 0) no nível auxiliar 1, desnível 1,40 m → topo na cota 3,00 − 1,40 = 1,60.

- Pórtico: o lance de P1 e o de P3 ganham nó em z = 1,60 (duas barras: s de 0 a 1,60 e de 1,60 a 3,00); P2 e P4, onde
  a VE1 não chega, continuam com uma barra (s de 0 a 3,00). Nós da VE1 no meio da alma: 1,60 − 0,35/2 = 1,425. Nós da V1
  e da V2 sem mudança: 3,00 − 0,50/2 = 2,75.
- Grelha: a do nível 0 tem só V1 e V2 (z = 3,00); a do nível 1 tem só a VE1 (z = 1,60).
- Peso próprio na grelha do nível 1: a VE1 sai dos pilares (y de 0,10 a 2,90, 2,80 m livres); 0,20 × 0,35 × 2,80 =
  0,196 m³ × 25 kN/m³ = 4,90 kN, todo nas barras da VE1. Na grelha do nível 0, nada da VE1.
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico
from estructo.modelo import Edificio, NivelAuxiliar, Pavimento, Projeto
from estructo.modelo import elementos as el

pytestmark = pytest.mark.usefixtures("pp_viga_pelo_volume_antes_d2329")   # D-2329: oráculos pelo volume


def _caso():
    ed = Edificio("PAX", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                    Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    for nome, (x, y) in {"P1": (0.0, 0.0), "P2": (4.0, 0.0), "P3": (0.0, 3.0), "P4": (4.0, 3.0)}.items():
        p = el.Pilar(nome, id=nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    tipo.niveis_auxiliares = [NivelAuxiliar(1, 1.40, "Patamar")]
    tipo.vigas += [el.Viga("V1", id="V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]),
                   el.Viga("V2", id="V2", b=0.20, h=0.50, pontos=[(0.0, 3.0), (4.0, 3.0)]),
                   el.Viga("VE1", id="VE1", b=0.20, h=0.35, pontos=[(0.0, 0.0), (0.0, 3.0)], nivel_auxiliar=1)]
    return proj, ed, tipo


def _barras_do(snap, ident, motivo):
    return [b for b in snap.barras if b.origem and b.origem[0].elemento_id == ident and b.origem[0].motivo == motivo]


def test_portico_parte_so_os_pilares_em_que_a_viga_do_nivel_chega():
    proj, ed, _tipo = _caso()
    snap = portico.gerar(proj, ed)
    for nome, esperado in (("P1", [(0.0, 1.6), (1.6, 3.0)]), ("P3", [(0.0, 1.6), (1.6, 3.0)]),
                           ("P2", [(0.0, 3.0)]), ("P4", [(0.0, 3.0)])):
        intervalos = sorted(b.origem[0].intervalo for b in _barras_do(snap, nome, "lance_pilar"))
        assert [c for i in intervalos for c in i] == pytest.approx([c for i in esperado for c in i]), nome


def test_portico_vigas_na_cota_do_nivel():
    proj, ed, _tipo = _caso()
    snap = portico.gerar(proj, ed)
    nos = {n.id: n for n in snap.nos}

    def cotas(ident):
        return {round(nos[x].z, 9) for b in _barras_do(snap, ident, "trecho_viga") for x in (b.no_i, b.no_j)}

    # as pontas da viga ligam ao nó do pilar (na cota do nível) por offset; os nós próprios ficam no meio da alma
    assert cotas("VE1") <= {1.425, 1.6} and 1.6 in cotas("VE1")
    assert cotas("V1") <= {2.75, 3.0} and 3.0 in cotas("V1")
    assert not [d for d in snap.diagnosticos if d.gravidade == "erro"]


def test_portico_sem_nivel_auxiliar_nao_muda():
    """Mesmo caso sem a VE1: os quatro lances com uma barra só, como antes do K.9a2."""
    proj, ed, tipo = _caso()
    tipo.vigas = [v for v in tipo.vigas if v.id != "VE1"]
    snap = portico.gerar(proj, ed)
    for nome in ("P1", "P2", "P3", "P4"):
        assert [list(b.origem[0].intervalo) for b in _barras_do(snap, nome, "lance_pilar")] == [[0.0, 3.0]]


def test_grelha_por_nivel():
    proj, ed, tipo = _caso()
    assert grelha.niveis_da_planta(ed, tipo.id) == [0, 1]
    g0 = grelha.gerar(proj, ed, tipo.id)
    g1 = grelha.gerar(proj, ed, tipo.id, nivel=1)
    assert {b.origem[0].elemento_id for b in g0.barras} == {"V1", "V2"}
    assert {b.origem[0].elemento_id for b in g1.barras} == {"VE1"}
    assert {n.z for n in g0.nos} == {3.0} and {round(n.z, 9) for n in g1.nos} == {1.6}


def test_cargas_da_grelha_por_nivel():
    proj, ed, tipo = _caso()
    g0 = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id), tipo.id)
    g1 = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, nivel=1), tipo.id)
    assert cg.balanco(g1)["PP"][0] == pytest.approx(4.90, rel=1e-9)
    barras1 = {b.id: b.origem[0].elemento_id for b in g1.barras}
    assert {barras1[c.barra_id] for c in g1.cargas} == {"VE1"}
    barras0 = {b.id: b.origem[0].elemento_id for b in g0.barras}
    assert "VE1" not in {barras0[c.barra_id] for c in g0.cargas}



# --- casos da revisão --------------------------------------------------------------------------------------------
def test_carga_do_pilar_no_lance_partido():
    """PP do lance de P1 (0,20 × 0,20 × 3,00 × 25 = 3,0 kN, 1,0 kN/m) repartido nas duas barras do lance partido:
    1,0 kN/m em (0; 1,60) e em (1,60; 3,00), soma 1,6 + 1,4 = 3,0 kN."""
    proj, ed, _tipo = _caso()
    snap = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    barras = {b.id: b for b in _barras_do(snap, "P1", "lance_pilar")}
    nos = {n.id: n for n in snap.nos}
    cargas = [c for c in snap.cargas if c.barra_id in barras and c.caso == "PP"]
    total = 0.0
    for c in cargas:
        b = barras[c.barra_id]
        comp = abs(nos[b.no_j].z - nos[b.no_i].z)
        total += abs(sum(c.q)) * comp
        assert abs(sum(c.q)) == pytest.approx(1.0, rel=1e-9)
    assert len(cargas) == 2 and total == pytest.approx(3.0, rel=1e-9)


def _caso_dois_pavimentos():
    """Fundação 0 (h 3), Tipo 3 (h 3, 2 repetições: 3,00 e 6,00), Cobertura 9; pilares de 0 a 9."""
    ed = Edificio("PAX2", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                     Pavimento("Tipo", 3.0, 3.0, "Tipo", repeticoes=2),
                                                     Pavimento("Cobertura", 9.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, tipo, cob = ed.pavimentos
    for nome, (x, y) in {"P1": (0.0, 0.0), "P3": (0.0, 3.0)}.items():
        p = el.Pilar(nome, id=nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id)
        el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    tipo.vigas.append(el.Viga("VE1", id="VE1", b=0.20, h=0.35, pontos=[(0.0, 0.0), (0.0, 3.0)], nivel_auxiliar=1))
    return proj, ed, tipo


@pytest.mark.parametrize("desnivel, cortes", [
    (1.40, [1.6, 4.6]),          # abaixo da planta: 3,00 − 1,40 e 6,00 − 1,40
    (-1.40, [4.4, 7.4]),         # acima da planta: 3,00 + 1,40 e 6,00 + 1,40
])
def test_repeticao_e_desnivel_negativo(desnivel, cortes):
    """Cada ocorrência do Tipo parte o lance que passa pela cota do nível; os nós da VE1 ficam na cota de cada uma."""
    proj, ed, tipo = _caso_dois_pavimentos()
    tipo.niveis_auxiliares = [NivelAuxiliar(1, desnivel)]
    snap = portico.gerar(proj, ed)
    nos = {n.id: n for n in snap.nos}
    zs_pilar = sorted({round(nos[x].z, 9) for b in _barras_do(snap, "P1", "lance_pilar") for x in (b.no_i, b.no_j)})
    assert [z for z in cortes if z in zs_pilar] == cortes
    por_ocorrencia = {}
    for b in _barras_do(snap, "VE1", "trecho_viga"):
        por_ocorrencia.setdefault(b.origem[0].ocorrencia, set()).update(round(nos[x].z, 9) for x in (b.no_i, b.no_j))
    assert por_ocorrencia == {1: {cortes[0]}, 2: {cortes[1]}}
    assert not [d for d in snap.diagnosticos if d.gravidade == "erro"]
    for k, z in ((1, cortes[0]), (2, cortes[1])):
        g = grelha.gerar(proj, ed, tipo.id, k, nivel=1)
        assert {round(n.z, 9) for n in g.nos} == {z}
        assert len(g.vinculos) == 2 and not [d for d in g.diagnosticos if d.gravidade == "erro"]


def test_nivel_acima_do_topo_do_pilar_fica_sem_apoio_nos_dois_modelos():
    """Desnível −1,40 com os pilares acabando em 3,00 (caso base): a VE1 a 4,40 não tem pilar; pórtico e grelha acusam."""
    proj, ed, tipo = _caso()
    tipo.niveis_auxiliares = [NivelAuxiliar(1, -1.40)]
    snap = portico.gerar(proj, ed)
    assert any(d.gravidade == "erro" and "VE1" in d.mensagem for d in snap.diagnosticos)
    g = grelha.gerar(proj, ed, tipo.id, nivel=1)
    assert not g.vinculos and any(d.gravidade == "erro" for d in g.diagnosticos)


def test_viga_do_nivel_apoiada_em_viga_do_nivel_0_fica_sem_encontro():
    """Hipótese do K.9a2 (D-112): vigas de níveis diferentes não se encontram. A VE2 do nível 1 que só toca a V1 (nível 0)
    fica sem apoio: erro nos dois modelos, nunca um resultado silencioso."""
    proj, ed, tipo = _caso()
    tipo.vigas.append(el.Viga("VE2", id="VE2", b=0.20, h=0.35, pontos=[(2.0, 0.0), (2.0, 1.5)], nivel_auxiliar=1))
    snap = portico.gerar(proj, ed)
    assert any(d.gravidade == "erro" and "VE2" in d.mensagem for d in snap.diagnosticos)
    g = grelha.gerar(proj, ed, tipo.id, nivel=1)
    assert any(d.gravidade == "erro" and "VE2" in d.mensagem for d in g.diagnosticos)
