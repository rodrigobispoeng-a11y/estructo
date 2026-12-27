## 27/12/2026 — MT.2g: laje alveolar e «Peças e conjuntos» mais rápidas

- Planta dos painéis: a cada comando ela lia as vigas e os pilares do pavimento uma vez por laje. Agora lê uma vez só, e os obstáculos saem sem desenhar o resto da planta.
- Capa, armação e direção: a laje muda no quadro do clique, com o título novo, e os painéis e as vigas se refazem logo depois dele (a 2ª etapa que a viga e o pilar já tinham).
- Contas guardadas pelo valor: contornos das vigas e dos pilares, simetria da seção, eixo dos rótulos. A laje é copiada menos vezes, e a seção entra nas chaves com o `hash` pronto.
- «Peças e conjuntos»: a janela aparece primeiro e a lista entra logo depois. A fabricação do galpão, que tinha subido com as chapas típicas, caiu de 1.346 para 505 ms.
- Nuvem, do comando ao quadro (`tools/bench/medir_alveolar_tela.py` e `medir_metalica.py`): mover a viga de 16 lajes 105 para 67 ms; capa de 48 lajes 302 para cerca de 60; abrir
  «Peças e conjuntos» 1.565 para 32 (a lista entra 0,6 s depois).
- O resultado é o mesmo: 135 comandos sorteados, sólidos, posições e avisos de três obras e a fabricação de 11 modelos iguais aos da main. Testes: `tests/test_fluidez_mt2g.py`.
- Envio ao Tekla com as chapas e os parafusos como peças próprias, galpão de 812 barras, na nuvem: 72 para 14 s depois da MT.2d a 2f, com o mesmo resultado.
- Pendência: no 1º quadro a laje escolhida perde o realce até a 2ª etapa, como a viga.
