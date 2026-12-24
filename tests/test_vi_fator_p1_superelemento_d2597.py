"""D-2597 (VI.11b2c7, 23/12/2026): no Modelo VI, a ligação P1 do superelemento do TQS usa o Eci do pilar, e a do pórtico, 1,1·Ecs.

Oráculo (lido do TQS V26, só leitura; I das barras RIGID de 0,10 m, em m⁴; vigas de 20 cm, lances de 3,00 m, pilares C30):

| Ligação                         | Viga/laje | Modelo IV (FOR0001.POR) | Modelo VI (FOR000nMSE.GRE) |
|---------------------------------|-----------|-------------------------|----------------------------|
| PROTENDIDAS, P1 30 × 30         | C35       | 0,2800e-3               | 0,2909e-3                  |
| PROTENDIDAS, P2 95 (em x) × 25  | C35       | 0,7409e-2               | 0,7699e-2                  |
| PROTENDIDAS, P6 40 × 65 na laje | C35       |                         | 0,1494e-2                  |
| TRANS-5, P11 30 × 30            | C30       |                         | 0,3187e-3                  |

Pilares C40 e vigas C30 (EST-OP-TRANS-16, VI.11b2c10; vigas de 15 cm, REDMOL 1, Tipos 2 e 3, `tools/bench/p1_superelemento_tqs.py`):

| Ligação                        | Modelo VI (FOR0006MSE.GRE) |
|--------------------------------|----------------------------|
| P11 40 × 40                    | 0,1163e-2                  |
| P6 40 (em x) × 50, viga em x   | 0,1308e-2                  |
| P6 50 (na direção da viga) × 40| 0,2272e-2                  |
| P7 50 (em x) × 60, viga em x   | 0,2556e-2                  |

Na Transição, o mesmo pilar nos dois arquivos (.POR × MSE.GRE): 1,727 × 1,745; 5,060 × 5,112; 27,36 × 27,64 (10⁻³ m⁴), razão 1,010.

Fator = Eci/(1,1·Ecs) = 1/(1,1·αi) (NBR 6118:2023 8.2.8): C30, αi = 0,875 → 1,0390; C40, αi = 0,9 → 1,0101. Na OBRA-9 (V22) o
módulo do pórtico já é o tangente (3,067e6 tf/m² = 30 672 MPa) e a ligação é a mesma nos dois (5,918e-5, D-1976): critério em 0."""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_vi_laje_lisa_ligacao_central_d2593 import _ligacoes, _vi


def _inercia(modelo, lados, fck_viga, tangente=None, fck_pilar=30.0, b_viga=0.20):
    ed = Edificio("D-2597", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                      Pavimento("Piso 2", 6.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = modelo
    ed.fck_pilares = fck_pilar
    fund, piso, cob = ed.pavimentos
    piso.fck = cob.fck = fck_viga
    for nome, x in (("P1", 0.0), ("P2", 8.0)):
        p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = lados
        ed.pilares.append(p)
    for pav in (piso, cob):
        pav.vigas.append(el.Viga("V1", b=b_viga, h=0.60, pontos=[(0.0, 0.0), (8.0, 0.0)]))
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio("portico_lepmol", 3.0, "edifício", ed.id), Criterio("portico_redmol", 1.0, "edifício", ed.id)]
    if tangente is not None:
        proj.criterios.append(Criterio("portico_vi_p1_modulo_tangente", tangente, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    z = {n.id: n.z for n in s.nos}
    valores = {round(b.mola_i.inercia, 9) for b in s.barras if b.mola_i is not None and b.mola_i.inercia
               and abs(z[b.no_i] - 3.0) < 1e-6}
    assert len(valores) == 1
    return valores.pop()


@pytest.mark.parametrize("modelo, lados, fck_viga, tqs", [
    ("IV", (0.30, 0.30), 35.0, 0.2800e-3), ("VI", (0.30, 0.30), 35.0, 0.2909e-3),
    ("IV", (0.95, 0.25), 35.0, 0.7409e-2), ("VI", (0.95, 0.25), 35.0, 0.7699e-2),
    ("VI", (0.30, 0.30), 30.0, 0.3187e-3),
])
def test_inercia_da_ligacao_da_viga_como_lida_no_tqs(modelo, lados, fck_viga, tqs):
    assert _inercia(modelo, lados, fck_viga) == pytest.approx(tqs, rel=5e-4)


@pytest.mark.parametrize("lados, tqs", [((0.40, 0.40), 0.1163e-2), ((0.40, 0.50), 0.1308e-2), ((0.50, 0.40), 0.2272e-2),
                                        ((0.50, 0.60), 0.2556e-2)])
def test_inercia_da_ligacao_com_pilar_c40_como_lida_no_tqs(lados, tqs):
    # 1 por mil: o .GRE traz a inércia e os módulos com 4 algarismos (40 × 50: 1,3088 × 1,308)
    assert _inercia("VI", lados, 30.0, fck_pilar=40.0, b_viga=0.15) == pytest.approx(tqs, rel=1e-3)


@pytest.mark.parametrize("portico_tqs, superelemento_tqs", [(0.1727e-2, 0.1745e-2), (0.5060e-2, 0.5112e-2),
                                                            (0.2736e-1, 0.2764e-1)])
def test_fator_c40_medido_no_mesmo_pilar(portico_tqs, superelemento_tqs):
    valores = {"portico_fator_modulo": 1.1, "portico_vi_p1_modulo_tangente": 1.0}
    assert superelemento_tqs / portico_tqs == pytest.approx(portico.fator_p1_superelemento(40.0, valores.get), abs=6e-4)


def test_desligado_volta_a_ligacao_do_portico():
    assert _inercia("VI", (0.30, 0.30), 35.0, 0.0) == pytest.approx(0.2800e-3, rel=5e-4)


def test_ligacao_da_laje_lisa_com_o_mesmo_fator():
    vi, nos = _vi(tangente=1.0)
    b = next(b for b in _ligacoes(vi) if abs(nos[b.no_i].z - 3.0) < 1e-6)
    s = {x.id: x for x in vi.secoes}[b.secao_id]
    j = dict(s.dimensoes)["J_010"]
    assert j / 1.4 == pytest.approx(0.1494e-2, rel=5e-4)


@pytest.mark.parametrize("fck, fator_modulo, esperado", [(30.0, 1.1, 1.0390), (40.0, 1.1, 1.0101)])
def test_fator_pelo_fck_do_pilar(fck, fator_modulo, esperado):
    valores = {"portico_fator_modulo": fator_modulo, "portico_vi_p1_modulo_tangente": 1.0}
    assert portico.fator_p1_superelemento(fck, valores.get) == pytest.approx(esperado, abs=1e-4)


@pytest.mark.parametrize("modulo, lido", [("Tangente", 0.0), ("Secante+10%", None)])
def test_importacao_desliga_com_o_modulo_tangente(tmp_path, modulo, lido):
    from estructo.tqs import criterios_pasta as cp
    (tmp_path / "ESPACIAL").mkdir()
    (tmp_path / "ESPACIAL" / "PORFOR.LST").write_bytes(
        f"Módulo de elasticidade considerado...............    {modulo}      \r\n".encode("latin-1"))
    v = cp.ler_criterios_modelo(tmp_path).valores.get("portico_vi_p1_modulo_tangente")
    assert (v and v[0]) == lido
