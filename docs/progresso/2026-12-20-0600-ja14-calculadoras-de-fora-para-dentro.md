## 20/12/2026 — JA.14: calculadoras montadas de fora para dentro

Notebook (20/12, janela real, amostragem da linha da tela): quase todo o tempo de abrir bloco, muro e alavanca vai no
construtor (bloco ~0,96 s, muro ~0,6 s, alavanca ~0,46 s), e nele ~70 % em `addWidget` de árvores grandes já montadas
(entrada → rolagem → lateral → divisor → corpo → janela): cada nível pendurava a árvore inteira no de cima e o Qt
refazia fonte, paleta e estilo de todos os filhos. Conferido na nuvem com uma árvore sintética (8 formulários de 30
campos, 6 níveis): de dentro para fora 31–38 ms, de fora para dentro 19 ms.

- Muro, estaca, punção, alavanca e bloco: a janela cria primeiro o caminho de fora (cabeçalho, corpo, divisor,
  rolagem, entrada) e só então enche a entrada e o lado dos resultados. Mesmos widgets, mesma ordem nos layouts.
- Bloco: o `VisualizadorBloco` do Calcular nasce já filho da área (não é mais pendurado cheio).

Telas iguais pixel a pixel à main (xvfb, abertas e depois do Calcular; no bloco a vista 3D depois do 2º Calcular sai
diferente entre duas rodadas da própria main no xvfb, fora disso igual).
Construtor (nuvem, xvfb, P50): muro 131 → 69 ms, estaca 87 → 50, punção 160 → 122, alavanca 153 → 116, bloco
250 → 212. Abertura com a OBRA-7 (`medir_aberturas.py`, P50, junto com o JA.12): muro 277 → 148, estaca 245 → 95,
punção 233 → 87, alavanca 225 → 162, bloco 339 → 294 ms. Notebook: remedir.
Testes: os 1.456 testes das calculadoras (muro, estaca, punção, alavanca, bloco e demais).
