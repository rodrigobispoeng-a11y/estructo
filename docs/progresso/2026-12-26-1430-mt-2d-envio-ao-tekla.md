## 26/12/2026 — MT.2d: envio ao Tekla mais rápido

- `edificio_para_tekla` lê as peças de aço uma vez para o envio inteiro (`pecas_de_aco.lendo`), em vez de reler a cada barra, chapa e parafuso.
- `tekla/malhas.py`: cada triângulo é comparado com todos os planos já achados de uma vez, e os triângulos da placa se alargam em bloco.
- Galpão de 812 barras com ligações, 2.566 peças, na nuvem: 110 para 38 s. O envio é o mesmo, byte a byte. Teste: `tests/test_tekla_fluidez_mt2d.py`.
- O que resta é a união dos triângulos de cada chapa e parafuso. No PR das chapas e dos parafusos como peças próprias do Tekla eles deixam esse caminho.
- A main foi juntada ao ramo com os perfis de altura variável, as duplas cantoneiras e a posição da barra: em 40 comandos sorteados, os sólidos são os da main.
