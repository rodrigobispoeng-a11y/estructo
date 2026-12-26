"""VI.11g7: modelo-padrão de concreto de alta resistência. O roteiro tem que dar um modelo válido e um pacote de ida sem
perda, com o fck de cada grupo, a troca do fck dos pilares por planta e os cobrimentos da CAA III."""
from estructo.modelo import ERRO, validar
from estructo.tqs import ida
from tools.obra_padrao_car_tqs import projeto_car


def test_modelo_valido_e_pacote_sem_perda():
    p = projeto_car()
    assert not [x for x in validar(p) if x.severidade == ERRO]
    d = ida.pacote(p.edificios[0], p)
    assert d["avisos"] == []
    e = d["edificio"]
    assert (e["fck_vigas_lajes"], e["fck_pilares"], e["fck_fundacoes"], e["caa_projeto"]) == (50.0, 70.0, 40.0, "III")
    assert [q["fck_pilares"] for q in d["plantas"]] == [70.0, 70.0, 70.0, 50.0, 50.0]
    # NBR 6118:2023, Tabela 7.2, CAA III com Δc = 10 mm: laje 35 mm e viga/pilar 40 mm
    assert (e["cobrimentos"]["laje"], e["cobrimentos"]["viga/pilar"]) == (3.5, 4.0)


def test_secoes_que_acionam_o_gama_n_e_o_circular():
    pilares = {p.nome: p for p in projeto_car().edificios[0].pilares}
    assert pilares["P6"].forma == "Circular"
    assert {lc.b for lc in pilares["P1"].lances} == {0.15}          # < 19 cm: γn = 1,95 − 0,05·15 = 1,20 (13.2.3)


def test_avisa_que_o_tqs_nao_grava_vigas_e_lajes_acima_de_c50():
    p = projeto_car()
    p.edificios[0].fck = 55.0
    assert any("C55" in a and "recusa gravar" in a for a in ida.pacote(p.edificios[0], p)["avisos"])


def test_sapata_do_pilar_circular_vai_com_pilar_ficticio():
    """D-3686: só a S6 (P6 ø60) liga o fictício, 60 × 60 cm; o valor lido de um LDF continua mandando."""
    p = projeto_car()
    e = p.edificios[0]
    sapatas = {f["nome"]: f["ficticio_tqs"] for f in ida.pacote(e, p)["plantas"][0]["fundacoes"]}
    assert sapatas["S6"] == [1, 60.0, 60.0]
    assert [n for n, f in sapatas.items() if f[0]] == ["S6"]
    e.pavimentos[0].sapatas[5].dados_tqs = {"ficticio": [0, 60.0, 60.0]}
    assert ida.pacote(e, p)["plantas"][0]["fundacoes"][5]["ficticio_tqs"] == [0, 60.0, 60.0]


def test_importacao_le_o_fck_dos_pilares_por_planta(tmp_path):
    """D-3687: lances 1 a 4 em C70 e 5 a 8 em C50 no SELEC.LST = Piso 1 e as três ocorrências do Tipo 1 em C70, o resto em C50
    (contados à mão nas plantas: 1 + 3 + 3 + 1 lances). O pilar com outro número de lances não entra."""
    from types import SimpleNamespace

    from estructo.tqs.edificio_pasta import _fck_dos_pilares_das_plantas
    e = projeto_car().edificios[0]
    e.fck_pilares = 50.0
    for pav in e.pavimentos:
        pav.fck_pilares = None

    def lance(k, fck):
        return (f"   {k}   {k}o Andar       20.x  60.    1200.0    8    10.0  N N      6.3  0.52   5.0  12.0 N  {fck:.1f}    4.0  "
                "23.8  69. 0.0666 ELOL KAPA\n")
    (tmp_path / "PILAR").mkdir()
    (tmp_path / "PILAR" / "SELEC.LST").write_text(
        "PILAR:P5   num:  5 Lances:  1 à   8\n" + "".join(lance(k, 70 if k <= 4 else 50) for k in range(8, 0, -1))
        + "PILAR:P8   num:  8 Lances:  1 à   2\n" + lance(2, 90) + lance(1, 90), encoding="latin-1")
    assert _fck_dos_pilares_das_plantas(SimpleNamespace(pasta=tmp_path), e) == []
    assert [p.fck_pilares for p in e.pavimentos] == [None, 70.0, 70.0, None, None]


def test_portico_usa_o_concreto_de_cada_lance():
    """D-3687: no pórtico cada lance leva o concreto dos pilares da planta a que ele chega: C70 até a última ocorrência do
    Tipo 1 (cota 4,50 + 3 lances) e C50 dali para cima. Antes, o do 1º lance ia até o topo da prumada."""
    from estructo.analitico.portico import gerar
    p = projeto_car()
    e = p.edificios[0]
    snap = gerar(p, e)
    z = {n.id: n.z for n in snap.nos}
    fck = {m.id: m.fck for m in snap.materiais}
    troca = [i.cota for i in e.instancias() if e.pavimentos[2].id == i.pavimento_id][-1]
    lances = [(min(z[b.no_i], z[b.no_j]), fck[b.material_id]) for b in snap.barras
              if b.origem and b.origem[0].motivo == "lance_pilar"]
    assert {f for base, f in lances if base < troca - 0.01} == {70.0}
    assert {f for base, f in lances if base > troca - 0.01} == {50.0}


def test_importacao_le_o_cobrimento_dos_pilares_e_das_sapatas(tmp_path):
    """D-3687: 4,0 cm no SELEC.LST e na DIMSAP.LST contra os 3,0 cm da CAA II da pasta sem a API (Tabela 7.2). Igual ao que o
    elemento já teria, não grava nada."""
    from types import SimpleNamespace

    from estructo.tqs.edificio_pasta import cobrimentos_dos_pilares_e_sapatas
    e = projeto_car().edificios[0]
    e.caa = "II"
    e.cobrimentos_usuario = {}
    (tmp_path / "PILAR").mkdir()
    (tmp_path / "FUNDAC").mkdir()

    def grava(cob):
        (tmp_path / "PILAR" / "SELEC.LST").write_text(
            "PILAR:P5   num:  5 Lances:  1 à   1\n   1   1o Andar       20.x  60.    1200.0    8    10.0  N N      6.3  0.52   5.0  12.0 N  "
            f"70.0    {cob:.1f}    23.8  69. 0.0666 ELOL KAPA\n", encoding="latin-1")
        (tmp_path / "FUNDAC" / "DIMSAP.LST").write_text(f"Cobrimento (cm) =   {cob:.1f}\nCobrimento do pilar (cm) =   9.0\n", encoding="latin-1")
    pasta = SimpleNamespace(pasta=tmp_path)
    sapatas = [s for p in e.pavimentos for s in p.sapatas]
    grava(3.0)
    assert cobrimentos_dos_pilares_e_sapatas(pasta, e) == []
    grava(4.0)
    assert len(cobrimentos_dos_pilares_e_sapatas(pasta, e)) == 2
    assert {p.nome: p.cobrimento for p in e.pilares if p.cobrimento} == {"P5": 0.04}
    assert sapatas and {s.cobrimento for s in sapatas} == {0.04}
