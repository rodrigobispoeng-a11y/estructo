"""T.11b: pacote de ida Estructo → TQS (`estructo.tqs.ida`).

Oráculos à mão (unidades do Modelador do TQS: cm, tf, graus; 1 tf = 9,80665 kN, D-17):
- P1 retangular 20 × 40 cm com inserção no canto 1 em (1,00; 2,00) m, ângulo 0: centro = (1,00 + 0,10; 2,00 + 0,20) m
  = (110; 220) cm.
- P2 circular Ø30 inserido pelo centro em (5,00; 0,00) m: centro (500; 0) cm, b = h = 30 cm.
- V1 lançada de (0; 0) a (5; 0) m pela face superior, b = 14 cm: a linha é a face da esquerda (+y) e a viga fica à
  direita, então o centroide está 7 cm abaixo: eixo (0; −7) → (500; −7) cm. Carga 9,80665 kN/m = 1 tf/m.
- Laje em U (0,0)-(6,0)-(6,4)-(4,4)-(4,1)-(2,1)-(2,4)-(0,4) m: centroide (3; 1,833) cai no recorte; a horizontal
  y = 2 m corta em x = 0, 2, 4 e 6, e o meio do primeiro intervalo é (1; 2) m = (100; 200) cm.
  Cargas: 2 × 9,80665 kN/m² permanente = 2 tf/m² (G); 14,709975 kN/m² variável = 1,5 tf/m² (Q).
- Carga pontual FZ permanente 98,0665 kN = 10 tf.
"""
from __future__ import annotations

import json

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo.casos_carga import CasoCarga
from estructo.modelo.elementos import CargaAplicada, CargaPontual, LancePilar, Laje, Pilar, Viga
from estructo.tqs import ida

G = 9.80665


def edificio_exemplo() -> Edificio:
    fund = Pavimento("Fundação", cota=-1.0, pe_direito=0.0, tipo="Fundação")
    tipo = Pavimento("Tipo", cota=0.0, pe_direito=3.0, tipo="Tipo", repeticoes=2)
    cob = Pavimento("Cobertura", cota=6.0, pe_direito=2.8, tipo="Cobertura")
    caso = CasoCarga("Paredes", "Permanente")
    v1 = Viga("V1", b=0.14, h=0.50, alinhamento="Face superior", pontos=[(0.0, 0.0), (5.0, 0.0)],
              cargas=[CargaAplicada("Permanente", G)])
    l1 = Laje("L1", contorno=[(0, 0), (6, 0), (6, 4), (4, 4), (4, 1), (2, 1), (2, 4), (0, 4)], espessura=0.12,
              cargas=[CargaAplicada("Permanente", G), CargaAplicada("Permanente", G, caso=""),
                      CargaAplicada("Variável", 1.5 * G), CargaAplicada("Permanente", 0.5 * G, caso=caso.id)])
    tipo.vigas.append(v1)
    tipo.lajes.append(l1)
    tipo.cargas_pontuais.append(CargaPontual("C1", pontos=[(3.0, 3.0)], permanente=[0, 0, 10 * G, 0, 0]))
    ed = Edificio("Ida", pavimentos=[fund, tipo, cob], casos_carga=[caso], fck=30.0, fck_pilares=35.0)
    p1 = Pilar("P1", x=1.0, y=2.0, insercao="Canto 1", nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id,
               lances=[LancePilar(tipo.id, 0.20, 0.40), LancePilar(cob.id, 0.20, 0.30)])
    p2 = Pilar("P2", x=5.0, y=0.0, forma="Circular", nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id,
               lances=[LancePilar(tipo.id, 0.30, 0.30)])
    ed.pilares += [p1, p2]
    return ed


def test_plantas_de_baixo_para_cima_com_classe_pe_direito_e_repeticoes():
    d = ida.pacote(edificio_exemplo())
    assert d["formato"] == "estructo-ida-tqs" and d["unidades"]["coordenada"] == "cm"
    assert [(p["nome"], p["classe"], p["pe_direito"], p["repeticoes"]) for p in d["plantas"]] == [
        ("Fundação", 1, 0.0, 1), ("Tipo", 7, 3.0, 2), ("Cobertura", 8, 2.8, 1)]
    assert d["plantas"][1]["fck"] == 30.0 and d["plantas"][1]["fck_pilares"] == 35.0
    assert [c["nome"] for c in d["casos"]] == ["G", "Q", "Paredes"]


def test_pilares_pelo_centro_em_cm_e_lances_na_planta_a_que_chegam():
    p1, p2 = ida.pacote(edificio_exemplo())["pilares"]
    assert (p1["nasce"], p1["morre"]) == ("Fundação", "Cobertura")
    assert p1["lances"][0] == {"planta": "Tipo", "secao": "R", "b": 20.0, "h": 40.0, "angulo": 0.0,
                               "centro": [pytest.approx(110.0), pytest.approx(220.0)]}
    assert p1["lances"][1]["h"] == 30.0 and p1["lances"][1]["centro"][1] == pytest.approx(215.0)
    assert p2["lances"][0]["secao"] == "C" and p2["lances"][0]["b"] == p2["lances"][0]["h"] == 30.0
    assert p2["lances"][0]["centro"] == [pytest.approx(500.0), pytest.approx(0.0)]


def test_viga_pelo_centroide_e_carga_em_tf_por_metro():
    v = ida.pacote(edificio_exemplo())["plantas"][1]["vigas"][0]
    assert v["pontos"] == [[pytest.approx(0.0), pytest.approx(-7.0)], [pytest.approx(500.0), pytest.approx(-7.0)]]
    assert (v["b"], v["h"]) == (14.0, 50.0)
    assert v["cargas"] == [{"caso": "G", "valor": pytest.approx(1.0), "trecho": None}]


def test_laje_com_ponto_interno_e_cargas_por_caso():
    laje = ida.pacote(edificio_exemplo())["plantas"][1]["lajes"][0]
    assert laje["ponto"] == [pytest.approx(100.0), pytest.approx(200.0)]
    assert laje["espessura"] == 12.0 and len(laje["contorno"]) == 8
    assert laje["cargas"] == {"G": pytest.approx(2.0), "Q": pytest.approx(1.5), "Paredes": pytest.approx(0.5)}


def test_carga_pontual_em_tf():
    (c,) = ida.pacote(edificio_exemplo())["plantas"][1]["cargas"]
    assert c["tipo"] == "concentrada" and c["caso"] == "G"
    assert c["ponto"] == [pytest.approx(300.0), pytest.approx(300.0)] and c["fz"] == pytest.approx(10.0)


def test_avisos_do_que_fica_fora_e_gravacao_em_json(tmp_path):
    ed = edificio_exemplo()
    ed.pavimentos[1].vigas[0].dfs_fim = 0.10
    ed.pavimentos[1].lajes[0].tipo = "Nervurada"
    destino = tmp_path / "ida.json"
    dados = ida.gravar(ed, destino)
    assert json.loads(destino.read_text(encoding="utf-8")) == json.loads(json.dumps(dados))
    texto = " | ".join(dados["avisos"])
    assert "V1: viga inclinada" in texto and "L1: laje nervurada sai como maciça de 12 cm" in texto


def test_ponto_interno_usa_o_centroide_quando_cai_dentro():
    assert ida.ponto_interno([(0, 0), (4, 0), (4, 2), (0, 2)]) == pytest.approx((2.0, 1.0))
