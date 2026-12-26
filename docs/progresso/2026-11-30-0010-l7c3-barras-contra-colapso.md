## 30/11/2026 — L.7c3 barras de baixo contra colapso progressivo na laje lisa maciça

Thread «Detalhar barras contra colapso progressivo» (decisão do Eng. Rodrigo na D-495 item 4; hipóteses na D-496).

O que mudou:
- `estructo/lajes/colapso.py` (novo): escolha das barras adicionais que completam só o As,ccp que falta (19.5.4),
  menor massa entre as bitolas do critério, cabendo na face (18.3.2.2), C = pilar + 2·(2d + ℓb); posições retas sobre
  o pilar.
- `lajes.processamento._colapso`: depois das faixas, pergunta à punção (`puncao.do_modelo.puncao_do_pilar`) o As,ccp
  de cada pilar interno da laje lisa maciça com negativo sobre o pilar e acrescenta as posições (papel «contra colapso
  progressivo»); mesma bitola, mesmo comprimento.
- Motor do CalcPunc: `Laje.adic_x/adic_y` (padrão None, o CalcPunc original não muda); as adicionais entram no
  As,ccp e na memória como «…, adicional». `positivo_sobre` ignora as adicionais.
- Planta positiva (`aplicacoes.laje_desenho`): chamada em duas linhas sem «C/», afastada 1,5 mm da face do pilar;
  `Ferro.sem_espacamento`.
- Critérios novos `puncao_colapso_barras`, `puncao_colapso_bitolas` e `puncao_colapso_max_barras` (padrão 3, pedido
  do Eng. Rodrigo de 30/11/2026: bitola maior para diminuir o número de barras).
- Testes: `tests/test_lajes_colapso_l7c3.py` (oráculos à mão de ℓb, comprimentos e massas; Piso 1 do edifício de
  teste); `tests/test_puncao_lisa_macica_l7c2.py` passa a separar a positiva das adicionais.

Resultado: P7, P8 e P9 do Piso 1 passam a atender o colapso com 3 + 2 ø12,5 C=174 adicionais cada (15 barras, ≈ 25,1 kg
no pavimento; sem o limite de barras seriam 36 ø8 C=144, ≈ 20,5 kg), sem barra sobrando. As chamadas de ferro que
terminam perto de outra chamada também se afastam dela (`_afastar_chamadas_das_barras`). Tempo do processamento de lajes do Piso 1: +0,15 s.
Pendências: ok visual do Eng. Rodrigo na planta positiva.
