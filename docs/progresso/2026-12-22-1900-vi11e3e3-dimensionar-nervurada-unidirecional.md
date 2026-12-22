## 22/12/2026 — VI.11e3e3: dimensionamento da laje nervurada unidirecional

- `lajes/nervurada.py`: nervuras como retângulo bw × h, cada uma com o Md dela; faixas maciças das pontas com barras distribuídas;
  negativo só nas faixas no lado paralelo às nervuras; capa sempre com tela, armada em uma direção (D-2552).
- `lajes/processamento.py`: larguras das faixas pela grelha da D-2550 e continuidade entre nervuradas.
- Memória, resumo, plantas de armadura e 3D com as faixas maciças; os enchimentos do 3D param nelas.
- `tools/bench/nervurada_uni_faixas_tqs.py`: Estructo × FAP por nervura. No Piso 1 do EST-OP-LAJES-UNI2, 60 de 60 faixas, As
  necessário de −1,5 % a +0,4 %.
- `analitico/cargas.py`: a malha da D-2550 passa a ser reconhecida pelo id da seção, não pela área (uma T de borda podia coincidir).
- Testes: `tests/test_laje_nervurada_uni_d2552.py` (18), com os valores do TQS e contas à mão.

**Pendências:** negativos sem comparação número a número; unidirecional com furo ou capitel continua recusada. Plantas aprovadas
pelo Eng. Rodrigo em 22/12/2026.
