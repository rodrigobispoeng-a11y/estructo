## 28/11/2026 — U.15m Memória da escada viga e da sapata do equilíbrio da alavanca

O que mudou:
- `aplicacoes/memoria_escada_viga.py`: a viga inclinada da espinha de peixe e do balanço (D-575) passo a passo, pelo
  `ResultadoVigaEscada`: dados, cargas e esforços em tf (g, q, pd, Md, Vd, m_td, Td), flexão (As,calc, As,mín,
  As,máx), biela, interação VSd/VRd2 + TSd/TRd2 (17.7.2.2), estribos (Asw/(n·s) + A90/s, s adotado) e a armadura
  longitudinal total por face; as hipóteses conservadoras da D-575 nas hipóteses.
- `aplicacoes/memorias.py`: o documento da escada espinha de peixe ou em balanço refaz o `escada_viga._dimensionar`
  com os dados gravados (o mesmo resultado que armou o detalhe, com o estribo do detalhe) e junta o arranjo; a escada
  lisa e a plissada seguem com o arranjo e NÃO VERIFICADO.
- `fundacoes/sapatas/memoria_sapata.py`: `memoria_da_sapata_do_equilibrio`, pelo projeto e pela análise do SapataCalc
  que o motor da alavanca montou para a sapata do P2 (dados, solo das combinações características, flexão pela
  envoltória e as verificações estruturais), logo depois da viga alavanca no memorial; `_itens_do_motor` passa a usar
  `_secoes_de(verificacoes)`.
- Testes: `test_memorial_m9_escada_viga.py` (3, oráculo da D-575 à mão) e `test_memorial_m9_sapata_equilibrio.py` (2,
  trecho reto do arranque 50 − 3 − 1 − 1 − 3,5·1,25 = 40,6 cm à mão).

Observação: `test_detalhes_arvore_p7i::test_pasta_mostra_os_detalhes_e_o_duplo_clique_abre_a_sapata` já falhava na
base, sem estas mudanças (a pasta mostra «Relatório de sapatas» e «Relatório de blocos»).
