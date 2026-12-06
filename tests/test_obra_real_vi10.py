"""VI.10: relatório consolidado por obra real (TQS × Estructo). Oráculo: contagens e contas feitas à mão nos casos
montados aqui (nenhum dado de obra real no repositório)."""
from __future__ import annotations

import json

from estructo.tqs import obra_real as ob
from estructo.tqs.comparar_cargas import SomaCaso
from estructo.tqs.comparar_vigas import FORA, INFO, OK, SEM_PAR, ComparacaoViga, Hipotese, Linha
from estructo.tqs.conferencia import Conferencia, LinhaBitola


def _comp(nome, linhas, hip=()):
    c = ComparacaoViga(nome)
    c.linhas = [Linha(nome, v, g, gr, "kN", t, e, "", "", s, "item 8") for v, g, gr, t, e, s in linhas]
    c.hipoteses = list(hip)
    return c


def _areas():
    v1 = _comp("TERREO · V1", [(1, "Esforços", "Mk+ máx", 10.0, 10.1, OK),
                               (1, "Reações", "R máx P1", 20.0, 25.0, FORA),          # +25 %
                               (1, "Flexão", "As+", 2.0, 2.2, FORA),                  # +10 %
                               (1, "Cisalhamento", "estribo", None, None, INFO)],
               hip=[Hipotese("fck", "25 MPa", "25 MPa"), Hipotese("Modelo", "grelha", "grelha")])
    v2 = _comp("TERREO · V2", [(1, "Flexão", "As+", 3.0, 2.4, FORA)],                # −20 %, hipótese diferente
               hip=[Hipotese("Cobrimento", "2,5 cm", "3,0 cm")])
    p1 = _comp("P1", [(1, "Geometria", "b", 0.2, 0.19, FORA),                         # −5 %
                      (1, "Esforços verticais", "N topo", 100.0, None, SEM_PAR)])
    return {"Vigas": [v1, v2], "Pilares": [p1]}


def test_resumo_por_area_e_grupo():
    rel = ob.consolidar("OBRA-A", _areas())
    r = {(x.area, x.grupo): (x.dentro, x.fora, x.informativo, x.sem_par) for x in rel.resumo}
    assert r[("Vigas", "Esforços")] == (1, 0, 0, 0)
    assert r[("Vigas", "Reações")] == (0, 1, 0, 0)
    assert r[("Vigas", "Flexão")] == (0, 2, 0, 0)
    assert r[("Vigas", "Cisalhamento")] == (0, 0, 1, 0)
    assert r[("Pilares", "Geometria")] == (0, 1, 0, 0)
    assert r[("Pilares", "Esforços verticais")] == (0, 0, 0, 1)
    assert (rel.dentro, rel.fora) == (1, 4)


def test_divergencias_ordenadas_e_classificadas():
    rel = ob.consolidar("OBRA-A", _areas())
    # ordem por |E−T|/(|T| + 5 % do maior |T| do grupo): 5/21 = 0,238 (reação V1), 0,6/3,15 = 0,190 (As V2),
    # 0,2/2,15 = 0,093 (As V1), 0,01/0,21 = 0,048 (b P1)
    assert [round(d.diferenca_pct, 6) for d in rel.divergencias] == [25.0, -20.0, 10.0, -5.0]
    cat = {d.chave: d.categoria for d in rel.divergencias}
    assert cat["Vigas|TERREO · V1|1|Reações|R máx P1"] == "solver"
    assert cat["Vigas|TERREO · V1|1|Flexão|As+"] == "dimensionamento"
    # V2: hipótese diferente (cobrimento) numa grandeza de dimensionamento → suspeita de critério
    assert cat["Vigas|TERREO · V2|1|Flexão|As+"] == "critério"
    assert cat["Pilares|P1|1|Geometria|b"] == "entrada"
    assert all(not d.confirmada for d in rel.divergencias)
    v2 = next(d for d in rel.divergencias if d.elemento == "TERREO · V2")
    assert v2.hipoteses_diferentes == ("Cobrimento: TQS 2,5 cm × Estructo 3,0 cm",)


def test_ordem_pesa_a_escala_do_grupo():
    # mesmo grupo, maior |T| = 100 → piso da ordem 5: 0,3/(0,1+5) = 0,059 < 30/(100+5) = 0,286, apesar dos 300 %
    c = _comp("V9", [(1, "Esforços", "Mk pequeno", 0.1, 0.4, FORA), (1, "Esforços", "Mk grande", 100.0, 130.0, FORA)])
    rel = ob.consolidar("OBRA-A", {"Vigas": [c]})
    assert [d.grandeza for d in rel.divergencias] == ["Mk grande", "Mk pequeno"]


def test_aco_por_elemento_item_17():
    # V1: TQS 101,0 kgf × Estructo 100,0 → |1,0| ≤ 1 % de 101 = 1,01 → dentro
    # V2: TQS 50,0 × Estructo 45,0 → 5,0 > 0,5 → fora
    c1 = Conferencia("V1", "viga", (LinhaBitola("CA-50", "10,0", 60.0, 59.0), LinhaBitola("CA-60", "5,0", 41.0, 41.0)))
    c2 = Conferencia("V2", "viga", (LinhaBitola("CA-50", "12,5", 50.0, 45.0),))
    comps = ob.comparacoes_do_aco([c1, c2])
    total = [next(x for x in c.linhas if x.grupo == "Peso de aço") for c in comps]
    assert [x.situacao for x in total] == [OK, FORA]
    assert [x.tqs for x in total] == [101.0, 50.0]
    assert [x.estructo for x in total] == [100.0, 45.0]
    por_bitola = [x for c in comps for x in c.linhas if x.grupo == "Peso por bitola"]
    assert len(por_bitola) == 3 and all(x.situacao == INFO for x in por_bitola)
    rel = ob.consolidar("OBRA-A", {"Aço por elemento": comps})
    assert rel.divergencias[0].categoria == "detalhamento"


def test_estabilidade_sem_vento_nao_se_aplica():
    somas = [SomaCaso(1, "Todas permanentes e acidentais dos pavimentos", 0, 0, 100.0),
             SomaCaso(2, "Peso Próprio", 0, 0, 60.0)]
    assert not ob.tem_vento(somas)
    assert ob.estabilidade(somas).startswith("NÃO SE APLICA")
    somas.append(SomaCaso(5, "Vento (1) 90°", 3.0, 0, 0))
    assert ob.tem_vento(somas)
    assert "γz" in ob.estabilidade(somas) and not ob.estabilidade(somas).startswith("NÃO")
    assert "sem o pórtico" in ob.estabilidade((), ler_ok=False)


def test_evolucao_entre_rodadas():
    antes = json.loads(ob.para_json(ob.consolidar("OBRA-A", _areas(), data="05/12/2026 22:00")))
    areas = _areas()
    # correção: a reação da V1 entra na faixa; o As da V2 continua fora; nova divergência no P1
    v1 = areas["Vigas"][0]
    v1.linhas[1] = Linha(v1.nome, 1, "Reações", "R máx P1", "kN", 20.0, 20.1, "", "", OK, "item 5")
    areas["Pilares"][0].linhas.append(Linha("P1", 1, "Esforços verticais", "N pé", "kN", 110.0, 130.0, "", "", FORA,
                                            "item 8"))
    depois = ob.consolidar("OBRA-A", areas, data="06/12/2026 10:00")
    ev = ob.evolucao(antes, depois)
    assert (ev.fora_antes, ev.fora_depois) == (4, 4)
    assert ev.resolvidas == ["Vigas|TERREO · V1|1|Reações|R máx P1"]
    assert ev.novas == ["Pilares|P1|1|Esforços verticais|N pé"]
    g = {(x.area, x.grupo): x for x in ev.grupos}
    assert (g[("Vigas", "Reações")].fora_antes, g[("Vigas", "Reações")].fora_depois) == (1, 0)
    assert (g[("Vigas", "Reações")].dentro_antes, g[("Vigas", "Reações")].dentro_depois) == (0, 1)
    texto = ob.relatorio_md(depois, ev)
    assert "Fora da faixa: 4 → 4; 1 divergências resolvidas, 1 novas." in texto
    assert "## Maiores divergências" in texto and "(a confirmar)" in texto


def test_relatorio_lista_divergencias_nao_acertos():
    rel = ob.consolidar("OBRA-A", _areas(), estabilidade_texto=ob.estabilidade([]))
    texto = ob.relatorio_md(rel)
    assert "NÃO SE APLICA" in texto
    assert "Mk+ máx" not in texto            # a linha dentro da faixa não aparece na lista de divergências
    assert "R máx P1" in texto
