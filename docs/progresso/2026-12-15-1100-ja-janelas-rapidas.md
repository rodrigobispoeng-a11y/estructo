## 15/12/2026 — JA.0 a JA.6: janelas, configurações e calculadoras dentro da meta

Pedido do Eng. Rodrigo (15/12/2026): verificar a abertura de menus, configurações e calculadoras contra a meta do
plano diretor de 12/12 (menu ≤ 50 ms, janela ≤ 0,3 s). Roteiro novo `tools/bench/medir_aberturas.py` (menus, janelas,
propriedades e calculadoras pela janela principal, até a janela pintada). OBRA-7, nuvem, xvfb.

Levantamento: menus, abas, etapas e propriedades (inspetor) 2–25 ms; a maior parte das janelas 40–140 ms. Acima de
0,3 s: Dados do edifício 3,1 s, Ler cargas 6,7 s, Central de critérios 0,5 s, Estilos de plotagem 0,7–1,3 s, Esquema
de plotagem 0,6 s, Configuração do DWG 0,4 s, calculadoras (laje 1,9 s, estaca 0,9 s, pilar/seção oblíqua/bloco/muro
~0,4 s na 1ª abertura).

- JA.0 (erro grave achado no levantamento): «Dados do edifício» com OK trocava o edifício por um montado só com os
  campos da janela e perdia os documentos de desenho, as vistas das folhas, RPUs, RTEs, a armadura TQS das lajes,
  cortinas, paredes, piscinas, sondagens, cabos, casos de carga e o que mais não está na janela (OBRA-7: 509
  documentos → 0). Agora todo campo que a janela não edita vem do edifício original, também nos pavimentos.
- JA.1: a janela copiava o edifício inteiro (com os documentos) a cada atualização da tela; agora monta uma cópia
  leve, só para ler, e a cópia completa só no OK. OBRA-7 3,1 s → 0,30 s.
- JA.2: somatório de cargas confere cada vazio só com os obstáculos cuja caixa encosta nele (mesmas comparações do
  `se_sobrepoem`); 25 somatórios da OBRA-7 5,9 s → 1,5 s, JSON igual (`tools/bench/somatorio_cargas.py`). Ler cargas
  6,7 → 1,5 s.
- JA.3: a Central de critérios confere só as regras dos critérios (`problemas_dos_criterios*`, o mesmo trecho do
  `validar`), não o projeto inteiro a cada edição. Oráculo: a regra antiga filtrada pelo caminho.
- JA.4: Estilos de plotagem monta a tabela uma vez ao abrir (eram duas).
- JA.5: Esquema de plotagem monta a conversão nível → pena (255 linhas) quando a aba é mostrada ou lida.
- JA.6: as calculadoras que calculam ao abrir aparecem com os dados padrão e calculam logo depois, com a janela de
  andamento sobre elas; o resultado é o mesmo Calcular. Até a janela: laje 1,9 s → 0,13 s, estaca 0,9 → 0,2 s.

Testes: `test_dados_edificio_ja0_ja1.py` (os 4 falham na main), `test_somatorio_rapido_ja2.py` (regra antiga como
oráculo), `test_janelas_rapidas_ja3_ja5.py`; os testes das calculadoras pela janela principal esperam o cálculo.

Pendências (JA.7, JA.8 no roadmap): vista 3D com armaduras; o que segue acima de 0,3 s.
