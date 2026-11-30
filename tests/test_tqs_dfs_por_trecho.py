"""T.4a (achado da comparação com a FOR0004.DXF do Guilherme-Anna): o «DFS d» depois da seção de cada trecho no
DIMENSOES do LDF («V201 S1 12.0/80.0 DFS -30.00 S2 12.0/80.0 DFS -30.00»), que a importação ignorava. A fôrma do TQS
escreve «30» sob a seção da V201 (topo 30 cm acima da planta) e «-20» sob a da V210 (DFS 20, 20 cm abaixo): o sinal do
DFS é o do `Viga.dfs` do Estructo (positivo para baixo), DFS em cm → m."""
import pytest

from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665
GEO = ("GEOMETRIA\n 1 0.0, 0.0\n 2 200.0, 0.0\n 3 400.0, 0.0\n"
       "  VA EIXO    1 N    2 N    3 N\nFIM\n")


def _importar(dims: str):
    t = GEO + "DIMENSOES\n" + dims + "FIM\n"
    planta = ler_ldf(t, FATOR)
    e, avisos = edificio_de_ldf("T", [PlantaTQS("Tipo", "Tipo", 3.0, 3.0, planta)], 25.0)
    return planta, e.pavimentos[0].vigas[0], avisos


def test_dfs_igual_em_todos_os_trechos_vira_o_da_viga():
    planta, v, avisos = _importar("  VA S1 12.0/80.0 DFS -30.00 S2 12.0/80.0 DFS -30.00 VOL 1.0 2.0\n")
    assert planta.vigas[0].dfs_secoes == [pytest.approx(-0.30), pytest.approx(-0.30)]
    assert (v.dfs, v.dfs_fim, v.b, v.h) == (pytest.approx(-0.30), None, 0.12, 0.80)
    assert not any("desnível" in a for a in avisos)
    assert "DFS" not in planta.vigas[0].extras


def test_dfs_em_parte_dos_trechos_fica_no_trecho():
    """Como a V209: DFS 20 só no S1. D-798 (recomendação adotada em 29/11/2026): os dois trechos têm 2 m, empate → o
    desnível e a seção do primeiro ficam na viga (19/30, DFS 20) e o S2 guarda os dele em `secoes_trecho` (19/50, DFS 0);
    a viga continua uma só, sem aviso de desnível."""
    planta, v, avisos = _importar("  VA S1 19.0/30.0 DFS 20.00 S2 19.0/50.0\n")
    assert planta.vigas[0].dfs_secoes == [pytest.approx(0.20), None]
    assert v.dfs == pytest.approx(0.20)
    assert v.secoes_trecho == [{"trecho": 1, "b": 0.19, "h": 0.50, "dfs": 0.0}]
    assert not any("desnível" in a for a in avisos)


def test_dfs_do_no_vale_sobre_o_do_trecho():
    t = ("GEOMETRIA\n 1 0.0, 0.0\n 2 400.0, 0.0\n  VB EIXO    1 N DFS 340.00    2 N DFS 340.00\nFIM\n"
         "DIMENSOES\n  VB S1 19.0/30.0 DFS 20.00\nFIM\n")
    e, _ = edificio_de_ldf("T", [PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(t, FATOR))], 25.0)
    assert e.pavimentos[0].vigas[0].dfs == pytest.approx(3.40)
