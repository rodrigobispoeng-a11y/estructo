"""VI.11c: modelo-padrão de geometria especial (tools/obra_padrao_geo_tqs.py) e a ida dele ao TQS.

Confere só a entrada: que o modelo tem os casos pedidos pelo Eng. Rodrigo em 13/12/2026 (pilares girados, capitel,
pilares e vigas com variação de seção) e que o pacote de ida os leva ao TQS sem aviso. A comparação dos resultados
fica no placar (`tools/validar_obra.py`), contra o EST-OP-GEOMETRIA processado no TQS."""
import math
import tempfile
from pathlib import Path

from estructo.tqs import ida
from tools.obra_padrao_geo_tqs import GIRADOS, projeto_geometria


def _ida():
    proj = projeto_geometria()
    with tempfile.TemporaryDirectory() as d:
        return ida.gravar(proj.edificios[0], Path(d) / "ida.json", proj)


def test_modelo_tem_os_casos_de_geometria_especial():
    e = projeto_geometria().edificios[0]
    pav = {p.nome: p for p in e.pavimentos}
    pil = {p.nome: p for p in e.pilares}
    assert {n: round(math.degrees(pil[n].angulo), 6) for n in GIRADOS} == GIRADOS
    secoes = {(lc.b, lc.h) for lc in pil["P3"].lances}
    assert secoes == {(0.40, 0.40), (0.20, 0.40)}                         # inércia maior troca de direção
    lisa = pav["Piso 1"].lajes
    assert len(lisa) == 1 and lisa[0].tipo == "Nervurada" and len(lisa[0].nervura.capiteis) == 2
    assert {v.nome for v in pav["Piso 1"].vigas} == {"V1", "V2", "V3", "V4"}   # laje lisa: só as vigas de borda
    v5 = next(v for v in pav["Tipo"].vigas if v.nome == "V5")
    assert v5.secoes_trecho == [{"trecho": 1, "b": 0.20, "h": 0.60}]
    assert len(pav["Fundação"].sapatas) == len(e.pilares)


def test_ida_leva_girados_capiteis_e_secoes_sem_aviso():
    dados = _ida()
    assert dados["avisos"] == []
    pil = {p["nome"]: p for p in dados["pilares"]}
    assert {lc["angulo"] for lc in pil["P7"]["lances"]} == {45.0}
    assert [(lc["b"], lc["h"]) for lc in pil["P7"]["lances"]] == [(30.0, 60.0), (30.0, 40.0), (30.0, 40.0)]
    piso1 = next(p for p in dados["plantas"] if p["nome"] == "Piso 1")
    assert len(piso1["lajes"][0]["nervura"]["capiteis"]) == 2
    tipo = next(p for p in dados["plantas"] if p["nome"] == "Tipo")
    v5 = next(v for v in tipo["vigas"] if v["nome"] == "V5")
    assert [(t["b"], t["h"]) for t in v5["trechos"]] == [(15.0, 50.0), (20.0, 60.0), (15.0, 50.0)]
    fund = next(p for p in dados["plantas"] if p["nome"] == "Fundação")
    assert {f["nome"]: f["angulo"] for f in fund["fundacoes"]}["S2"] == 30.0   # sapata girada com o pilar
