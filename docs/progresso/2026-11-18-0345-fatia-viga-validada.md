## 18/11/2026 03h45 UTC — Fatia 2 de vigas: detalhe VALIDADO pelo Eng. Rodrigo

Item: fatia vertical de vigas (contínua com balanço e apoio em viga; V1 e V2 do caso de teste). PR #535.

Validação: «agora está exatamente como eu queria. Pode validar» (18/11/2026, 23h41 em Cuiabá).

O que mudou desde a entrada 2026-11-18-0215 (comparação com a 028 e o exemplo V255/V256 do escritório):
- penas do PDF por camada (título 0,59, FERROLONG 0,30, padrão 0,21; contorno e ferro mantidos em 0,35/0,38);
- cota da ponta solta no modelo do exemplo (ESTILO_TQS_0002, tique 45°, valor entre barra e linha), só em barras
  internas, até a face de pilar; barra ancorada no apoio extremo sem cota;
- barra reta sem valor do trecho reto e com a chamada numa linha; hachura da seção; chamadas tracejadas no corte;
- armadura de pele (17.3.5.2.3) desenhada: «2x4 N ø» com costela, entre a viga e os positivos; «4x2 ø» no corte;
- linhas auxiliares ESTILO_TQS_0003 (traço longo-traço curto) nas faces dos apoios extremos e em todo apoio interno,
  além da última fila de ferros, interrompidas só na viga e nos textos;
- viga fechada na face de fora do pilar extremo; filas com as barras de extremidade por fora;
- estribos dentro da viga: critério desligado por padrão;
- teste do muro atualizado para a pena 0,09 das barras cortadas (ok do Eng. Rodrigo).

Testes: tests/test_fatia_viga_continua.py (17) e o subconjunto de viga, detalhe, prancha, critérios e muro, passando.
Capturas: /mnt/project-files/estructo/fatia-viga-continua/ajustes-4/.

Pendências sugeridas (não pedidas): armadura de suspensão na viga que recebe (18.3.6); formato de folha pelo conteúdo.
