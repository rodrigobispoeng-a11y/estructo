## 06/12/2026 — IU.F16 pilares: seções iguais dividem as integrações

Pedido do Eng. Rodrigo (05/12, 18h42 e 18h46 Cuiabá): otimizar o desempenho e o tempo do processamento global. Perfil
por amostragem (py-spy) do passo dos pilares no edifício-modelo: 98 % do tempo na integração dos planos de ruína
(`elu._t_para_normal` → `integracao.resultantes`). A memória desses planos era por instância de `SecaoConcreto`, e o
dimensionamento monta uma seção nova para cada arranjo de cada lance: os pilares iguais refaziam as mesmas contas.

- `integracao._geometria`: a seção nova de MESMO conteúdo (pickle do concreto, anéis, furos, barras com o aço e o
  desconto do concreto) recebe os dados de integração e a memória da primeira (`_POR_CONTEUDO`, até 400 seções).
  Tudo o que essa memória guarda só depende do conteúdo (faixas, planos de ruína, t por N, dados do concreto).
- Edifício-modelo, passo dos pilares com 4 processos (nuvem, máquina sem outra carga): 576 → 434 s; resultados dos
  pilares com o MESMO pickle, byte a byte.
- Testes: `tests/test_secao_conteudo_iuf16.py`; testes de seção, ELU e memória existentes passam.
