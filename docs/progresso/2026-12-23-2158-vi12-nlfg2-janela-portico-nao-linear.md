## 23/12/2026 — VI.12 NLFG.2: janela «Pórtico não linear»

- Botão em Análise › Estabilidade. Usa o último Processamento global; sem ele, ou com o modelo mudado depois, processa antes.
- `analitico/nlfg_resumo.py` (sem Qt): linhas por combinação, por lance de pilar ou viga e por trecho; elemento com barra sem verificação
  nunca aparece como «passa».
- `analitico/nlfg.py`: as combinações rodam em processos de trabalho (sonda, 24 combinações: 39,6 s para 14,1 s com 4 processos, resultado
  idêntico) e param com `cancelar`.
- `janelas/em_segundo_plano.py`: opção `cancelavel` (botão «Cancelar» na janela de andamento; o resto da tela continua barrado).
- Testes: `tests/test_janela_portico_nao_linear.py`. Captura: `docs/capturas/vi12-nlfg2-janela.png`.
- **Revisão independente:** reprovou a primeira versão (depois de um global cancelado, com erro ou só de um grupo, a janela abria com os
  pilares do modelo antigo). Agora só vale o último global que deu pilares, vigas e pórtico, com a assinatura do modelo de hoje; os três
  cenários estão no teste.
- **Conversão do tf como o TQS:** os esforços entram na curva N-M-1/r e os deslocamentos saem a 10 kN por tf, pelo critério
  `segunda_ordem_modulo_tf_tqs` (já valia na matriz geométrica). Na mesma unidade a EI fica em 0,996 (pilares) e 1,001 (vigas) da do TQS; os
  esforços finais da comparação da D-2744 não mudam.
- **Pendente:** ok visual do Eng. Rodrigo; tempo num edifício grande não medido.
