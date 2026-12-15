"""VI.10d3a (07/12/2026, OBRA-4): a grelha que não resolve fica de fora SOZINHA na transferência ao pórtico.

Antes, uma grelha recusada derrubava a transferência de todas as plantas (OBRA-4: 6 de 10 grelhas recusadas, ΣFZ 39 %
do TQS e acidentais 54 × 15 467 kN). Agora a planta que falha leva o aviso S3-GRELHA-FORA e as outras entram inteiras.

Oráculo independente (conta à mão; γc = 25 kN/m³, NBR 6120:2019, tabela 1, concreto armado; equilíbrio global do corpo
livre: a soma das reações verticais é a soma das cargas):
- edifício de 2 plantas com laje (Tipo, cota 3,00; Cobertura, cota 6,00), pé-direito 3,00 m; pilares 0,20 × 0,20 m nos
  cantos (0;0), (4;0), (4;2,5), (0;2,5), da fundação à cobertura (6,00 m); em cada planta as vigas V1–V4 (b = 0,20 m,
  h = 0,50 m) nos eixos e a laje L1 de 4,00 × 2,50 m, h = 0,12 m;
- vigas entre as faces dos pilares: 2 × 3,80 + 2 × 2,30 = 12,20 m por planta → 25 × 0,20 × 0,50 × 12,20 = 30,50 kN;
  duas plantas: 61,00 kN;
- pilares: 4 × 25 × 0,20 × 0,20 × 6,00 = 24,00 kN; pórtico sem lajes: 85,00 kN;
- laje L1 no vão livre entre as faces das vigas (K.4b): 25 × 0,12 × 3,80 × 2,30 = 26,22 kN por planta;
- no Tipo, a laje L2 (2 × 2 m) solta, sem apoio nenhum: a grelha do Tipo é recusada (K3-SEM-APOIO). Só a L1 da
  Cobertura chega: ΣFZ(PP) = 85,00 + 26,22 = 111,22 kN (antes da VI.10d3a: 85,00, nenhuma laje).
"""
import pytest

from estructo.analitico import cargas, portico, transferencia as tr
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_grelha_pavimento import _pilar

pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos", "pp_portico_pelo_volume_antes_d2330")       # D-378: carga da laje no contorno nos eixos

GAMA = 25.0
PORTICO = GAMA * (2 * 12.20 * 0.20 * 0.50 + 4 * 0.20 * 0.20 * 6.00)     # 85,00 kN
LAJE = GAMA * 0.12 * 3.80 * 2.30                                       # 26,22 kN


def _edificio(laje_solta=True):
    ed = Edificio("Duas plantas", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                               Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                                                               Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, tipo, cob = ed.pavimentos
    for chave, v in (("grelha_espacamento_macica", 1.0), ("grelha_plastifica_lajes_vigas", 0.0),
                     ("grelha_apoio_elastico_independente", 0.0), ("grelha_apoio_laje_pilar_independente", 0.0),
                     ("portico_secao_t", 0.0), ("portico_flexibilizar_ligacoes", 0.0)):
        proj.criterios.append(Criterio(chave, v, "edifício", ed.id))
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, tipo)
    eixos = {"V1": [(0.0, 0.0), (4.0, 0.0)], "V2": [(0.0, 2.5), (4.0, 2.5)],
             "V3": [(0.0, 0.0), (0.0, 2.5)], "V4": [(4.0, 0.0), (4.0, 2.5)]}
    for pav in (tipo, cob):
        for nome, pts in eixos.items():
            pav.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
        pav.lajes.append(el.Laje("L1", tipo="Maciça", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)],
                                 espessura=0.12))
    if laje_solta:
        tipo.lajes.append(el.Laje("L2", tipo="Maciça", contorno=[(10.0, 10.0), (12.0, 10.0), (12.0, 12.0),
                                                                 (10.0, 12.0)], espessura=0.12))
    return proj, ed, tipo, cob


def _fz(snap, caso="PP"):
    r = ss.resolver_snapshot(snap, caso)
    return sum(v[2] for v in r.reacoes.values())


def test_planta_recusada_nao_derruba_as_outras():
    proj, ed, tipo, cob = _edificio()
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert _fz(p) == pytest.approx(PORTICO, rel=1e-6)
    t = tr.transferir_edificio(proj, ed, p)
    assert [(f[0], f[1], f[2]) for f in t.fora] == [(tipo.id, 1, 0)]
    assert "K3-SEM-APOIO" in t.fora[0][3]
    fora = [d for d in t.portico.diagnosticos if d.codigo == tr.FORA]
    assert [(d.gravidade, d.elemento_id) for d in fora] == [("aviso", tipo.id)]
    assert not t.portico.erros
    # só a Cobertura entrou, inteira; nada do Tipo
    assert {k[0] for k in t.balanco} == {cob.id}
    entrada, saida = t.balanco[(cob.id, 1, 0, "PP")]
    assert entrada[0] == pytest.approx(LAJE, rel=1e-9) and saida[0] == pytest.approx(LAJE, rel=1e-9)
    assert _fz(t.portico) == pytest.approx(PORTICO + LAJE, rel=1e-6)          # 111,22 kN
    assert [r[0] for r in dict((p.chave, p.valor) for p in t.portico.parametros)["grelhas_transferidas"]] == [cob.id]
    av = tr.avisos_de_fora(ed, t.portico, "pilares")
    assert len(av) == 1 and av[0].startswith("pilares: planta Tipo, lajes fora do pórtico")


def test_sem_falha_as_duas_plantas_entram():
    proj, ed, _tipo, _cob = _edificio(laje_solta=False)
    t = tr.transferir_edificio(proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed)))
    assert t.fora == () and not any(d.codigo == tr.FORA for d in t.portico.diagnosticos)
    assert _fz(t.portico) == pytest.approx(PORTICO + 2 * LAJE, rel=1e-6)      # 137,44 kN


def test_sem_isolar_a_falha_sobe_como_antes():
    """O cálculo isolado do muro (cargas do topo) precisa de todas as grelhas: `isolar=False` mantém o erro."""
    proj, ed, _tipo, _cob = _edificio()
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    with pytest.raises(ss.Bloqueado):
        tr.transferir_edificio(proj, ed, p, isolar=False)


def test_erro_da_transferencia_tira_a_grelha_inteira():
    """Ponto sem destino no pórtico (S3-SEM-DESTINO): sem `isolar` o pórtico fica com o erro e o solver bloqueia; com
    `isolar` a grelha sai inteira (nenhuma carga dela pela metade) e o pórtico resolve sem ela."""
    proj, ed, tipo, cob = _edificio(laje_solta=False)
    p = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    sem_vigas_cob = p.__class__(**{**p.__dict__, "barras": tuple(
        b for b in p.barras if not (b.origem[0].motivo == "trecho_viga" and min(
            p.no(b.no_i).z, p.no(b.no_j).z) > 4.5))})
    estrito = tr.transferir(sem_vigas_cob, [tr._carregar(proj, ed, pv.id, 1, 0, False) for pv in (tipo, cob)])
    assert any(d.codigo == "S3-SEM-DESTINO" and d.gravidade == "erro" for d in estrito.diagnosticos)
    t = tr.transferir(sem_vigas_cob, [tr._carregar(proj, ed, pv.id, 1, 0, True) for pv in (tipo, cob)], isolar=True)
    assert [f[0] for f in t.fora] == [cob.id] and t.fora[0][3].startswith("S3-SEM-DESTINO")
    assert not any(d.gravidade == "erro" for d in t.diagnosticos)
    assert {k[0] for k in t.balanco} == {tipo.id}
    alvo = {b.id for b in t.portico.barras}
    assert {c.barra_id for c in t.portico.cargas_concentradas} <= alvo


def test_portico_resolvido_avisa_so_a_planta_que_falha():
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, _tipo, _cob = _edificio()
    snap, resultados, _combs, avisos = pm.portico_resolvido(proj, ed, extras=False)
    assert not any("sem a transferência das grelhas" in a for a in avisos)
    assert [a for a in avisos if "lajes fora do pórtico" in a] and all(
        "planta Tipo" in a for a in avisos if "lajes fora do pórtico" in a)
    assert sum(v[2] for v in resultados["PP"].reacoes.values()) == pytest.approx(PORTICO + LAJE, rel=1e-6)
