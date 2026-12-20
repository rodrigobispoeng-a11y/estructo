## 20/12/2026 — JA.18: Critérios com alterações montam os cartões uma vez

Notebook (20/12, ja16, perfil): «Critérios com alterações» P50 1,3 s; o `_aplicar_filtro` rodava 2 vezes ao abrir
(o `_atualizar` do construtor já o chama no filtro «Alterados do padrão») e os cartões eram montados duas vezes
(0,78 s). O resto: Qt do Windows (setVisible ~7 ms, addWidget ~0,7 ms) e o pré-aquecimento da planta que roda na 1ª
volta de eventos.

- `JanelaCriterios.__init__`: no filtro «Alterados do padrão» não aplica o filtro de novo depois do `_atualizar`.

Telas iguais pixel a pixel (aberta e 3 páginas roladas). Teste novo conta as montagens (falha na main: 2). Testes: os
157 da Central. Na nuvem a OBRA-7 tem poucos critérios alterados (55–69 ms antes e depois).
