"""D-09 resolvida (07/11/2026): a tabela de cargas NBR-6120-2018.DAT vai junto com o Estructo."""
from pathlib import Path

from estructo.cargas.biblioteca import ler_arquivo

ARQUIVO = Path(__file__).resolve().parents[1] / "estructo" / "cargas" / "dados" / "NBR-6120-2018.DAT"


def test_tabela_6120_le_sem_erro():
    # contagem registrada em 05/11/2026 ao receber o arquivo (PLANEJAMENTO, biblioteca de cargas v0.7): 22 tabelas, 534 cargas
    biblioteca = ler_arquivo(ARQUIVO)
    assert len(biblioteca.tabelas) == 22
    assert len(biblioteca.cargas()) == 534
