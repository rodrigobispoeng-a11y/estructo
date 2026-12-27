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
from pathlib import Path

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
    # D-1177 (PB.8): pé-direito do TQS pelas cotas, até a última repetição da de baixo. À mão: Fundação (mais baixa) 0;
    # Tipo se repete: o espaçamento 3,0 (a 1ª repetição fica a 0,0 − (−1,0) = 1,0, com aviso); Cobertura a
    # 6,0 − (0,0 + 3,0 × (2 − 1)) = 3,0 m (o campo do Estructo, 2,8, não confere com as cotas e fica no balanço)
    assert [(p["nome"], p["classe"], p["pe_direito"], p["repeticoes"]) for p in d["plantas"]] == [
        ("Fundação", 1, 0.0, 1), ("Tipo", 7, 3.0, 2), ("Cobertura", 8, 3.0, 1)]
    assert any("Tipo: a 1ª repetição fica 1 m acima de Fundação" in a for a in d["avisos"])
    assert any("Cobertura: pé-direito 2.8 m não confere com as cotas; vai ao TQS 3 m" in a for a in d["avisos"])
    assert all("pe_direito_estructo" not in p for p in d["plantas"])
    # PB.8e (D-1257): o fck de vigas e lajes por planta não vai ao TQS (o do edifício, C30, vale para todas)
    assert d["plantas"][1]["fck"] is None and d["plantas"][1]["fck_estructo"] == 30.0
    assert d["plantas"][1]["fck_pilares"] == 35.0 and not any("fck por planta" in a for a in d["avisos"])
    assert [c["nome"] for c in d["casos"]] == ["G", "Q", "Paredes"]


def test_fck_da_planta_diferente_do_edificio_fica_no_estructo():
    """PB.8e (D-1257, rodadas EST-PB8E2/E3 da OBRA-3): fck por planta diferente do do edifício derruba o FXEXTME. Tipo
    em C40 num edifício C30: a planta vai sem fck (o TQS usa C30) e o C40 fica no balanço."""
    e = edificio_exemplo()
    e.pavimentos[1].fck = 40.0
    d = ida.pacote(e)
    assert d["plantas"][1]["fck"] is None and d["plantas"][1]["fck_estructo"] == 40.0
    assert any(a.startswith("Tipo: vigas e lajes em C40 na planta e C30 no edifício") and "D-1257" in a
               for a in d["avisos"])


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
    assert "L1: laje nervurada sai como maciça de 12 cm" in texto
    # PB.5: a rampa vai no pacote (DFS do fim em cm); o aviso de como ela entra no TQS é da montagem
    assert dados["plantas"][1]["vigas"][0]["dfs_fim"] == pytest.approx(10.0)


def test_ponto_interno_usa_o_centroide_quando_cai_dentro():
    assert ida.ponto_interno([(0, 0), (4, 0), (4, 2), (0, 2)]) == pytest.approx((2.0, 1.0))


def test_roteiro_de_lancamento_nas_unidades_do_tqs():
    from estructo.tqs.ida_roteiro import roteiro
    texto = roteiro(ida.pacote(edificio_exemplo()))
    assert "Tipo: pé-direito 3 m, 2 repetições" in texto
    assert "P1: centro (110; 220), retangular 20 × 40; nasce em Fundação (vinculado no solo), morre em Cobertura" in texto
    assert "P1: centro (110; 215), retangular 20 × 30" in texto
    assert "P2: centro (500; 0), circular Ø30" in texto
    assert "V1: 14 × 50; (0; -7) → (500; -7)" in texto and "carga linear G: 1 tf/m" in texto
    assert "L1: ponto (100; 200), h = 12, maciça; G 2 tf/m²; Q 1,5 tf/m²; Paredes 0,5 tf/m²" in texto
    assert "C1 (G): concentrada em (300; 300): FZ 10 (tf, tf·m)" in texto
    assert texto.index("=== FUNDAÇÃO ===") < texto.index("=== TIPO ===") < texto.index("=== COBERTURA ===")


def test_comando_enviar_ao_tqs_grava_pasta_nova_com_dxf_roteiro_e_pacote(qtbot, tmp_path):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    cm_ = janela.comandos_modelador
    assert cm_.enviar_ao_tqs(str(tmp_path)) is None                   # sem projeto: só o aviso
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("x"), edificios=[ed]))
    sem_planta = cm_.enviar_ao_tqs(str(tmp_path / "a"))               # sem a planta aberta: só JSON e roteiro
    assert sorted(p.name for p in Path(sem_planta).iterdir()) == [
        "MONTAR-NO-TQS.bat", "aco_no_tqs.py", "editor_protendidas.py", "escadas_no_tqs.py", "estacas_radier.py", "ida.json", "janelas.py", "ler_do_tqs.py",
        "montar_no_tqs.py", "roteiro.txt"]
    # PB.2c (rodada PB.2b): sem o janelas.py e o ler_do_tqs.py ao lado, a vigia e a leitura de volta falhavam
    janela.abrir_modelador(("pavimento", ed.id, ed.pavimentos[1].id))
    destino = cm_.enviar_ao_tqs(str(tmp_path))
    assert destino is not None
    pasta = Path(destino)
    assert pasta.parent == tmp_path and pasta.name.startswith("EST-Ida-")
    assert json.loads((pasta / "ida.json").read_text(encoding="utf-8"))["formato"] == "estructo-ida-tqs"
    assert "=== TIPO ===" in (pasta / "roteiro.txt").read_text(encoding="utf-8")
    assert sorted(p.name for p in pasta.glob("*.dxf")) == [
        "01-Fundação-formas.dxf", "02-Tipo-formas.dxf", "03-Cobertura-formas.dxf"]
    assert janela._planta_de_trabalho().pavimento_ativo == ed.pavimentos[1].id   # volta à planta em que estava


def test_enviar_ao_tqs_nunca_grava_por_cima(qtbot, tmp_path, monkeypatch):
    import datetime
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.definir_projeto(Projeto(obra=Obra("x"), edificios=[edificio_exemplo()]))

    class Fixo(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 11, 27, 12, 0)
    monkeypatch.setattr(datetime, "datetime", Fixo)
    (tmp_path / "EST-Ida-20261127-1200").mkdir()
    assert janela.comandos_modelador.enviar_ao_tqs(str(tmp_path)) is None
    assert list((tmp_path / "EST-Ida-20261127-1200").iterdir()) == []


def test_laje_cruzada_por_viga_sai_dividida_como_no_tqs():
    """1ª rodada na V26 (28/11/2026): a V20 (y = 7,50 m) cruza as lajes L2, L4 e L6 da Cobertura do edifício-exemplo
    (y de 5,00 a 10,50 m); no TQS só a parte acima dela virou laje. Decisão do Eng. Rodrigo (cartão): a ida divide pela
    regra D-510. Oráculo geométrico: cada laje cruzada vira uma parte acima (y > 750 cm) e outra abaixo (500 < y < 750)
    da V20, com a mesma espessura; o modelo do usuário fica com as 6 lajes."""
    from pathlib import Path

    from estructo.modelo import arquivo
    e = arquivo.abrir(Path(__file__).resolve().parents[1] / "exemplos" / "Edificio-exemplo-3D.estr").edificios[0]
    pac = ida.pacote(e)
    cob = next(p for p in pac["plantas"] if p["nome"] == "Cobertura")
    lajes = {lj["nome"]: lj for lj in cob["lajes"]}
    assert len(lajes) == 9
    for de_cima, de_baixo in (("L2", "L7"), ("L4", "L8"), ("L6", "L9")):
        assert lajes[de_cima]["ponto"][1] > 750 and 500 < lajes[de_baixo]["ponto"][1] < 750
        assert lajes[de_cima]["ponto"][0] == lajes[de_baixo]["ponto"][0]
        assert lajes[de_baixo]["espessura"] == lajes[de_cima]["espessura"] == 10.0
    assert any("D-510" in a and "L2, L4, L6" in a for a in pac["avisos"])
    assert len(next(p for p in e.pavimentos if p.nome == "Cobertura").lajes) == 6


def test_ida_leva_os_tipos_de_analise_do_projeto():
    """Rodadas de validação (29/11/2026): com o projeto, o pacote leva as ações horizontais (D-368), o vento com o Ca
    de cada caso (ângulo em graus) e o critério do P-Δ; sem o projeto, o pacote continua como antes."""
    import math
    from estructo.modelo import Criterio, Obra, Projeto
    from estructo.modelo.vento import CasoVento
    e = edificio_exemplo()
    proj = Projeto(obra=Obra("x"), edificios=[e])
    assert "analise" not in ida.pacote(e)
    # D-368 (decisão do Eng. Rodrigo, 29/11/2026 09h57): ações horizontais LIGADAS no padrão; sem vento informado
    assert ida.pacote(e, proj)["analise"] == {"acoes_horizontais": True, "vento": None, "p_delta": "γz > 1,3"}
    e.vento.v0, e.vento.categoria, e.vento.classe = 30.0, "IV", "A"
    e.vento.casos = [CasoVento(math.radians(90.0), ca=1.3), CasoVento(0.0, ca=1.2)]
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("p_delta_aplicar", "sempre", "edifício", e.id))
    an = ida.pacote(e, proj)["analise"]
    assert an["acoes_horizontais"] is True and an["p_delta"] == "sempre"
    assert an["vento"]["v0"] == 30.0 and an["vento"]["categoria"] == "IV" and an["vento"]["classe"] == "A"
    assert an["vento"]["casos"] == [{"angulo": 90.0, "ca": 1.3, "cota_inicial": None},
                                    {"angulo": 0.0, "ca": 1.2, "cota_inicial": None}]
