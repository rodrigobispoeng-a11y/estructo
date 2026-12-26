"""Andamento do tools/medir_desempenho.py (item 7 da revisão de otimização): o terminal não fica mudo no global."""
from estructo.execucao_global import Andamento
from tools.medir_desempenho import relator_do_global


def test_relator_escreve_na_troca_de_passo_no_fim_e_a_cada_intervalo():
    linhas, agora = [], [0.0]
    aviso = relator_do_global(linhas.append, intervalo_s=15.0, relogio=lambda: agora[0])
    aviso(Andamento("PILARES", 0, 40, "pilares"))           # passo novo: escreve
    agora[0] = 5.0
    aviso(Andamento("PILARES", 3, 40, "pilares"))           # 5 s depois: cala
    agora[0] = 16.0
    aviso(Andamento("PILARES", 9, 40, "pilares"))           # passou 15 s: escreve
    agora[0] = 17.0
    aviso(Andamento("PILARES", 40, 40, "pilares", "ok"))    # fim do passo: escreve
    aviso(Andamento("VIGAS", 0, 0, "vigas"))                # passo novo, total indeterminado
    assert linhas == ["global: PILARES 0/40 pilares (rodando)", "global: PILARES 9/40 pilares (rodando)",
                      "global: PILARES 40/40 pilares (ok)", "global: VIGAS vigas (rodando)"]
