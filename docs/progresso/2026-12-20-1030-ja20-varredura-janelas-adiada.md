## 20/12/2026 — JA.20: varredura do gc das janelas fechadas com o engenheiro parado

A limpeza das janelas fechadas (IU.F22) varre o heap inteiro (`gc.get_referrers`) na 1ª janela livre de cada classe
(o JA.10 tirou as seguintes pela assinatura). Na OBRA-7 isso dá ~70–140 ms na nuvem, travando a tela logo ao fechar a
janela (perfil do JA.19: 0,14 s no diálogo da viga avulsa).

- `JanelaPrincipal._liberar_janelas_fechadas` marca (`iuf22_adiada`) a janela que pediria a varredura e agenda
  `_varrer_janelas_adiadas`, que só varre com o engenheiro parado há `CALMA_VARREDURA_S` (0,8 s;
  `prioridade.segundos_sem_entrada`), senão se reagenda. As duas chamam `_liberar_janelas` com o mesmo arranjo de
  referências (`filhas`, `novas`, variável do laço), para a assinatura valer nos dois caminhos; a variável do laço de
  marcação é solta antes (seguraria a última janela).

Testes: os 3 do IU.F22/JA.10 passam a rodar a varredura adiada depois do comando; teste novo do JA.20 (nada na hora,
espera o engenheiro parado, a 2ª da classe sai na hora). Medida: `medir_liberar_janelas.py` na OBRA-7, 1º fechamento
69 → 4 ms (Dados do edifício) e 70 → 4 ms (Unidades), 0 janelas soltas no fim. Sem mudança de tela.
