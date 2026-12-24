## 23/12/2026 — VI.12 NLFG.2: janela «Pórtico não linear»

- Botão em Análise › Estabilidade. Usa o último Processamento global; sem ele, ou com o modelo mudado depois, processa antes.
- `analitico/nlfg_resumo.py` (sem Qt): linhas por combinação, por lance de pilar ou viga e por trecho; elemento com barra sem verificação
  nunca aparece como «passa».
- `analitico/nlfg.py`: as combinações rodam em processos de trabalho (sonda, 24 combinações: 39,6 s para 14,1 s com 4 processos, resultado
  idêntico) e param com `cancelar`.
- `janelas/em_segundo_plano.py`: opção `cancelavel` (botão «Cancelar» na janela de andamento; o resto da tela continua barrado).
- Testes: `tests/test_janela_portico_nao_linear.py`. Captura: `docs/capturas/vi12-nlfg2-janela.png`.
- **Pendente:** ok visual do Eng. Rodrigo; tempo num edifício grande não medido.
