"""VI.11f4: origem das diferenças do placar de uma obra pelo edifício limpo; números à mão."""
import csv

from tools.bench import comparar_placares_limpo as cp

CAMPOS = ["area", "elemento", "vao", "grupo", "grandeza", "tqs", "estructo", "placar", "dif_relativa"]


def _csv(caminho, linhas):
    with open(caminho, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(CAMPOS)
        w.writerows(["Vigas", v, "1", "Esforços", "Mk+ máx", t, e, "Esforços", d] for v, t, e, d in linhas)
    return cp.ler(str(caminho))


def test_origem_das_linhas_fora_da_meta(tmp_path):
    original = _csv(tmp_path / "a.csv", [("V1", 100, 80, 0.20), ("V2", 100, 80, 0.20), ("V3", 100, 101, 0.01),
                                         ("V4", 100, 80, 0.20), ("V5", 100, 80, 0.20)])
    limpo = _csv(tmp_path / "b.csv", [("V1", 80, 81, 0.0125), ("V2", 101, 80, 0.21), ("V3", 100, 101, 0.01),
                                      ("V4", 60, 80, 0.33)])
    causas = {k[1]: c for k, c in cp.origem(original, limpo)}
    assert causas == {"V1": "só no original", "V2": "Estructo", "V4": "Estructo, e o TQS também mudou",
                      "V5": "sem par no limpo"}


def test_valor_pequeno_se_compara_com_cinco_por_cento_do_maior(tmp_path):
    a = _csv(tmp_path / "a.csv", [("V1", 100, 100, 0), ("V2", 1, 1, 0)])
    b = _csv(tmp_path / "b.csv", [("V1", 100, 100, 0), ("V2", 1.2, 1, 0)])
    dif = {k[1]: d for k, d in cp.tqs_contra_tqs(a, b).items()}
    assert dif["V1"] == 0 and abs(dif["V2"] - 0.2 / 5) < 1e-12


def test_nomes_que_mudaram_na_remontagem(tmp_path):
    a = _csv(tmp_path / "a.csv", [("Terreo · PAR1", 100, 80, 0.20)])
    _csv(tmp_path / "b.csv", [("Terreo · V901", 80, 81, 0.0125)])
    b = cp.ler(str(tmp_path / "b.csv"), {"V901": "PAR1"})
    assert [c for _, c in cp.origem(a, b)] == ["só no original"]
