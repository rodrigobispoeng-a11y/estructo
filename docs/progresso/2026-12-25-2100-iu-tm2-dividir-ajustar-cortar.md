## 25/12/2026 — IU.TM2: dividir, unir, ajustar ponta, cortar e copiar para pavimentos

- Segunda de três fatias das ferramentas de modelagem como as do Tekla. Valem para vigas e barras metálicas, várias de uma vez, num Ctrl+Z.
- Dividir: em partes iguais ou a uma distância de uma das pontas. Unir: duas ou mais peças que se encontram pela ponta e seguem na mesma reta.
- Ajustar ponta: a ponta mais perto vai até a linha clicada, encurtando ou estendendo; furos e cargas da viga ficam no lugar.
- Cortar: por linha (o terceiro clique diz o lado que sai), por contorno ou por outra peça (para na face dela).
- Copiar para pavimentos: só a seleção, para as plantas marcadas. Pilar não entra, porque já vai do pavimento em que nasce ao em que morre.
- Na janela de nós e barras, o botão «Editar peças» traz Dividir, Unir, Ajustar ponta até outra peça e Copiar para pavimentos.
- Copiar linear com repetições, girar e espelhar já existiam (Converter elementos e a cópia de nós em 3D) e não foram refeitos.
- Limites: laje não se corta aqui (use Abertura); barra que pertence a uma macro só se edita depois de soltar a macro.
- Os comandos entraram no catálogo da IA: `dividir_pecas`, `unir_pecas`, `ajustar_ponta`, `cortar_pecas`, `copiar_para_pavimentos`.
- Tempo de cada comando no modelo, no edifício de exemplo, na nuvem: mediana de 0,8 a 1,6 ms.
- Teste: `tests/test_edicao_especial_iu_tm2.py`; capturas e tempo por `tools/bench/capturar_tm2.py`.
