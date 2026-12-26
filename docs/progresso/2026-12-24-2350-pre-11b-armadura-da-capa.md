## 24/12/2026 — PRE.11b: a armadura negativa da capa na viga com engaste

- **Cálculo:** as barras de cima da viga conferidas na face do pilar (altura do dente, concreto da junta, sem aço comprimido), dentro da capa; a junta com a
  capa também no trecho negativo; a peça com engaste passa a usar os esforços do pórtico no uso final.
- **Desenho:** «V1 - ARMADURA DA CAPA», em documento próprio do pavimento, com as peças e a capa na elevação, as barras extraídas e uma seção por apoio que muda.
- **Tarja:** a viga com capa e engaste sai por peça, sem «DETALHE NÃO EXECUTIVO».
- **Muda em obra existente:** só a viga pré-moldada com capa e engaste.
- **Testes:** `tests/test_viga_capa_negativa_pre11b.py`, com contas à mão. O teste da PRE.11a que guardava o comportamento antigo saiu.
- **Revisão:** a 1ª rodada achou a junta no vão todo negativo e a majoração presa na armadura mínima; corrigidas, com teste. A 2ª achou
  a junta medida além da ponta da peça (0,413 MPa onde são 0,444); corrigida, com teste.
- **Capturas:** `docs/capturas/pre-11b-capa.png` e `docs/capturas/pre-11b-capa-dente.png`.
- **Dúvidas:** D-2928; a D-2926 registra a decisão do Eng. Rodrigo de contar a junta.
- **Falta na PRE.11:** flecha em três fases (11c) e posição das alças com o tombamento lateral (11d).
