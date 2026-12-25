"""D-3127 (VI.11h6): viga inclinada que desce da planta até as vigas do patamar (nível auxiliar).

Oráculo de campo: FOR0004M.GRE do TQS V26 da OBRA-8 (só no material privado): as vigas da rampa do Lazer chegam ao nó da viga do patamar e
descem 3 mm no peso próprio; soltas, desciam 70 mm.

Caso à mão: duas vigas inclinadas 15 × 40 de x = 0 (cota da planta) a x = 5 (0,80 m abaixo), em y = 0 e y = 1,5, apoiadas nos pilares em
x = 0 e, no pé, na viga VB do patamar. Cada uma é biapoiada com continuidade nula no topo (só a viga chega ao pilar): cada apoio leva
metade do peso dela, 25 · 0,15 · 0,40 · 5 / 2 = 3,75 kN, sem laje."""
import pytest

from estructo.analitico import grelha, rampas, transferencia
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, NivelAuxiliar, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _pilar

DESNIVEL = 0.80


def _caso(dfs_fim=DESNIVEL, laje=False, modelo="IV"):
    ed = Edificio("Rampa", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = modelo
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    cob.niveis_auxiliares = [NivelAuxiliar(1, DESNIVEL, "Patamar")]
    for i, (x, y) in enumerate(((0.0, 0.0), (0.0, 1.5), (5.0, -1.0), (5.0, 2.5)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for nome, y in (("VR1", 0.0), ("VR2", 1.5)):
        cob.vigas.append(el.Viga(nome, b=0.15, h=0.40, pontos=[(0.0, y), (5.0, y)], dfs_fim=dfs_fim))
    cob.vigas.append(el.Viga("VB", b=0.15, h=0.40, pontos=[(5.0, -1.0), (5.0, 2.5)], nivel_auxiliar=1))
    if laje:
        cob.lajes.append(el.Laje("LR", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 1.5), (0.0, 1.5)], espessura=0.12))
    return proj, ed, cob


def _pes(s):
    x = {n.id: (n.x, n.y) for n in s.nos}
    return {x[v.no]: v.no for v in s.vinculos if v.origem[0].motivo == rampas.MOTIVO_APOIO_VIGA_INCLINADA}


def test_o_pe_apoia_no_patamar_e_leva_metade_do_peso():
    proj, ed, cob = _caso()
    s = grelha.carregada(proj, ed, cob.id, 1, 0)
    pes = _pes(s)
    assert sorted(pes) == [pytest.approx((5.0, 0.0)), pytest.approx((5.0, 1.5))]
    r = ss.resolver_snapshot(s, "PP")
    for no in pes.values():
        assert r.reacoes[no][2] == pytest.approx(3.75, rel=0.02)


@pytest.mark.parametrize("dfs_fim,modelo", [(0.40, "IV"), (None, "IV"), (DESNIVEL, "VI")])
def test_sem_apoio_quando_a_ponta_nao_esta_na_cota_do_patamar_ou_no_modelo_vi(dfs_fim, modelo):
    proj, ed, cob = _caso(dfs_fim, modelo=modelo)
    assert _pes(grelha.gerar(proj, ed, cob.id, 1)) == {}


def test_a_laje_da_rampa_segue_nas_vigas_no_portico():
    """O apoio do pé é da viga: a parte da laje que chega a ele vai à viga, e nada fica fora do pórtico."""
    from estructo.analitico import cargas, portico
    proj, ed, _cob = _caso(laje=True)
    t = transferencia.transferir_edificio(proj, ed, cargas.carregar_portico(proj, ed, portico.gerar(proj, ed)))
    assert not t.fora
    r = ss.resolver_snapshot(t.portico, "PP")
    # peso das três vigas, dos quatro pilares (20 × 20 × 3 m) e da laje entre as faces das vigas da rampa (1,35 m; o resto é da viga)
    assert sum(f[2] for f in r.reacoes.values()) == pytest.approx(25 * (0.15 * 0.40 * (5.0 + 5.0 + 3.5) + 4 * 0.20 * 0.20 * 3.0 + 0.12 * 5.0 * 1.35), rel=0.01)
