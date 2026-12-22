"""D-2368 (20/12/2026): metas apertadas no placar, ao lado das da D-1880 (esforços e reações 2 %, aço 5 %).

Oráculos à mão: as diferenças relativas de cada linha são contas de cabeça, escritas ao lado.
"""
from estructo.tqs import placar as pl
from estructo.tqs.comparar_vigas import FORA, OK, ComparacaoViga, Linha


def _placar():
    c = ComparacaoViga("V1")
    c.linhas = [Linha("V1", 1, "Esforços", "Mk− esq.", "kN·m", 100.0, 101.5, situacao=OK),   # 1,5 %: apertada sim
                Linha("V1", 1, "Esforços", "Mk− dir.", "kN·m", 100.0, 103.0, situacao=OK),   # 3 %: só a de 5 %
                Linha("V1", 1, "Reações", "R esq.", "kN", 50.0, 51.0, situacao=OK),          # 2 %: no limite, sim
                Linha("V1", 1, "Flexão", "As vão (+)", "cm²", 10.0, 10.4, situacao=OK),      # 4 %: apertada sim
                Linha("V1", 1, "Flexão", "As apoio esq. (−)", "cm²", 10.0, 10.8, situacao=FORA)]  # 8 %: só a de 10 %
    placar, fora = pl.calcular({"Vigas": [c]})
    return {p.grandeza: p for p in placar}, fora


def test_contagem_dentro_da_meta_apertada():
    d, fora = _placar()
    assert (d["Esforços"].dentro_meta, d["Esforços"].dentro_apertada) == (2, 1)
    assert (d["Reações"].dentro_meta, d["Reações"].dentro_apertada) == (1, 1)
    assert (d["Aço necessário"].dentro_meta, d["Aço necessário"].dentro_apertada) == (2, 1)
    assert d["γz"].dentro_apertada == 0 and d["γz"].n == 0
    assert fora == []                                     # as metas da D-1880 não mudam


def test_tabela_mostra_a_meta_apertada_e_le_placar_antigo():
    d, _fora = _placar()
    linhas = pl.tabela_md(list(d.values()))
    assert linhas[0].endswith("| Meta apertada | Dentro dela |")
    esf = next(x for x in linhas if x.startswith("| Esforços |"))
    assert esf.endswith("| 2 % | 1 (50 %) |")
    # placar gravado antes da D-2368 (sem a conta): lê e mostra «—»
    antigo = pl.de_dict({"grandeza": "Esforços", "meta": 0.05, "faixas": [3, 1, 0, 0]})
    assert antigo.dentro_apertada is None
    assert pl.tabela_md([antigo])[2].endswith("| 2 % | — |")


def test_lista_das_linhas_fora_da_meta_apertada():
    """Fila da D-2368: as linhas dentro da meta da D-1880 e fora da apertada saem listadas, da maior para a menor."""
    c = ComparacaoViga("V1")
    c.linhas = [Linha("V1", 1, "Esforços", "Mk− esq.", "kN·m", 100.0, 101.5, situacao=OK),   # 1,5 %: dentro das duas
                Linha("V1", 1, "Esforços", "Mk− dir.", "kN·m", 100.0, 103.0, situacao=OK),   # 3 %: fora só da apertada
                Linha("V1", 2, "Esforços", "Mk+", "kN·m", 100.0, 95.5, situacao=OK),         # 4,5 %: idem, primeiro
                Linha("V1", 1, "Flexão", "As vão (+)", "cm²", 10.0, 10.8, situacao=FORA)]    # 8 %: aço, fora da de 5 %
    _placar, fora, ap = pl.calcular_com_apertada({"Vigas": [c]})
    assert fora == []
    assert [(f.grandeza, f.linha, f.vao, round(100 * f.diferenca, 6)) for f in ap] == [
        ("Esforços", "Esforços: Mk+ (kN·m)", 2, 4.5), ("Esforços", "Esforços: Mk− dir. (kN·m)", 1, 3.0),
        ("Aço necessário", "Flexão: As vão (+) (cm²)", 1, 8.0)]
