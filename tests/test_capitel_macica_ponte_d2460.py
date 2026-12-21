"""VI.11e (D-2460): capitel da laje MACIÇA lisa vai ao TQS com a espessura própria (CreateDropPanel com
dropPanelThickness), como o «capitel» do Modelador do TQS; o modelo-padrão de lajes especiais sai sem aviso na ida."""
from estructo.tqs import ida
from tools.obra_padrao_lajes_tqs import ESPESSURA_CAPITEL, projeto_lajes
from tools.tqs_ponte import montar_no_tqs as mt


def _pacote():
    proj = projeto_lajes()
    return ida.pacote(proj.edificios[0], proj)


def test_capitel_da_macica_no_pacote_e_no_plano():
    pk = _pacote()
    assert pk["avisos"] == []
    tipo = next(p for p in pk["plantas"] if p["nome"] == "Tipo")
    (laje,) = tipo["lajes"]
    assert laje["espessura"] == 16.0 and "nervura" not in laje
    assert laje["espessura_capitel"] == ESPESSURA_CAPITEL * 100
    assert len(laje["capiteis_macica"]) == 2 and len(laje["furos"]) == 2
    # capitel 1,60 × 1,60 em volta do P6 (5; 5), cm
    assert sorted(laje["capiteis_macica"][0]) == sorted([[420.0, 420.0], [580.0, 420.0], [580.0, 580.0],
                                                         [420.0, 580.0]])
    ops, _avisos = mt.plano(pk)
    caps = [op for op in ops if op[0] == "capitel"]
    assert [(op[1], op[2], op[4]) for op in caps] == [("Tipo", "L1", 26.0)] * 2


def test_macica_sem_capitel_nao_leva_chaves():
    pk = _pacote()
    cob = next(p for p in pk["plantas"] if p["nome"] == "Cobertura")
    assert all("capiteis_macica" not in lj for lj in cob["lajes"])


# Volta (LDF): como o TQS V25 gravou o EST-OP-LAJES (Tipo.LDF, 21/12/2026), só a geometria; o capitel da maciça vem
# com a altura total «HC 26.0» e o peso dos 10 cm a mais vai como ARE no caso 2 (peso próprio), que a importação não lê
LDF_LISA = ("GEOMETRIA\n"
            " 1 0.0, 0.0\n 2 1500.0, 0.0\n 3 1500.0, 1000.0\n 4 0.0, 1000.0\n"
            "  L1      GRE AREA 1500000.00     1     2     3     4 ANG 0.000\n"
            "CAPITEL  HC 26.0; 420.000000,420.000000; 580.000000,420.000000; -\n"
            "         580.000000,580.000000; 420.000000,580.000000; -\n"
            "         420.000000,420.000000;  NVD 207\n"
            "CAPITEL  420.0,420.0; 580.0,420.0; 580.0,580.0; 420.0,580.0; 420.0,420.0\nFIM\n"
            "DIMENSOES\n  L1     16.000 LARM 2 1\nFIM\n")


def test_capitel_da_macica_volta_do_ldf():
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    planta = ler_ldf(LDF_LISA, 9.80665)
    assert planta.capiteis_h == [0.26, None]
    e, _avisos = edificio_de_ldf("OP", [PlantaTQS("Tipo", "Tipo", 9.0, 3.0, planta)], 30.0)
    (laje,) = e.pavimentos[0].lajes
    assert laje.tipo == "Maciça" and laje.nervura is None
    assert laje.espessura_capitel == 0.26
    # o sem HC (altura da laje) não é capitel de maciça
    assert [sorted(c) for c in laje.capiteis_macica] == [sorted([(4.2, 4.2), (5.8, 4.2), (5.8, 5.8), (4.2, 5.8)])]
