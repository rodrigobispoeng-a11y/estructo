## 19/12/2026 — JA.8g: botões «+ barra»/«− barra» da Seção oblíqua só com a tabela

Ao medir a Seção oblíqua (JA.8), o Qt avisava `QFormLayout::setRowVisible: Invalid widget`: os botões «+ barra» e
«− barra» estão juntos numa linha de layout, e o `_visibilidade` passava os botões, não a linha. Resultado: os dois
botões apareciam sempre, mesmo sem a tabela de coordenadas. Agora a linha inteira some e volta com a tabela.

Captura lado a lado (main × novo, sem e com tabela): `/mnt/project-files/estructo/ja/JA8g-secao-obliqua-botoes-antes-depois.png`.
Teste: `test_botoes_mais_menos_so_com_a_tabela_ja8g`. Muda a tela: aguarda o ok visual do Eng. Rodrigo.
