## 28/12/2026 — Testes: a janela principal do nó na base sai da memória

- `test_no_na_base_met20r.py` abria a janela principal sem entregá-la ao `qtbot`. Ela ficava viva no processo, e o filtro do Esc dela engolia a tecla nos testes seguintes: `test_redesenho_adiado_iu_f87.py::test_esc_no_mover_larga_a_copia` e `test_marcacoes_texto_edicao.py::test_esc_cancela_sem_mexer_e_sem_fechar_a_marcacao` caíram no pré-teste do #2824, conforme a ordem dos arquivos.
- Os três arquivos juntos num processo só: 2 falhas antes, nenhuma depois. O programa não muda.
