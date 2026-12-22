## 20/12/2026 — JA.12: calculadoras calculam depois da 1ª pintura

Medido no notebook (20/12, RTX 3070, OpenGL 4.5, janela real, `tools/bench/medir_aberturas.py`, P50 na main
8becd98c9): acima de 0,3 s ficaram bloco 931, muro 641, alavanca 616, estaca 410 e punção 395 ms. A criação da janela
do VTK é pequena (~12 ms o init, 20–40 ms o Render); o resto é a montagem dos widgets, a conta e o desenho.
Na nuvem (OBRA-7, xvfb) a estaca e a punção abriam ~100 ms mais rápido sem o 1º Calcular: o `QTimer.singleShot(0)`
do JA.6 vencia a 1ª pintura e o cálculo entrava antes de a janela aparecer.

- `_mostrar_e_calcular`: o 1º Calcular espera a 1ª pintura da janela (filtro de eventos, uma vez só); sem pintura
  (plataforma que não pinta), roda 300 ms depois de mostrada. O resultado é o mesmo Calcular.

Medidas (nuvem, xvfb, P50, 5 aberturas): estaca 245 → 161 ms, punção 233 → 150, laje 171 → 105, muro 277 → 238.
Testes: `test_calculadora_calcula_depois_da_pintura_ja12.py` (novo) e os 239 testes das calculadoras.
Fila: bloco (~340 ms na nuvem, montagem dos widgets e do 3D), alavanca (~100 ms no desenho do documento, 708
objetos) e muro (montagem); remedir no notebook.
