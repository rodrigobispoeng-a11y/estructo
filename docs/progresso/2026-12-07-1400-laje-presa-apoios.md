## 07/12/2026 — LJ.0: laje presa às vigas, pilares e bordos

Pedido do Eng. Rodrigo (07/12/2026 13h48 Cuiabá), com a captura da L2 do Tipo esticada 1 m acima da V2: «impeça que
uma laje possa ser arrastada dessa forma»; regra (13h48): «a única forma de manipular o formato da laje é movendo vigas,
pilares e fechamento de borda».

Causa: o Estender (caixa de cruzamento) esticava os cantos da laje que caíam na caixa mesmo com as vigas paradas (com o
filtro «Só lajes», a caixa pega só a laje); e o Mover só prendia a laje com a lista `vigas_contorno`, vazia nas lajes
importadas ou lançadas sem ela (a L2 do Tipo do Edifício Exemplo 3D é uma delas).

O que mudou:
- `contorno_lajes.apoio_por_lado`, `lados_soltos` e `apoios_da_laje` (apoio em planta pela mesma regra de
  `comprimento_apoiado`, faixa da viga e folga de 2 cm).
- `comandos.estender`: a laje que perderia apoio num lado apoiado (fração do comprimento do lado, com as vigas e os
  bordos como ficam) fica como estava; se só ela mudaria, recusa com «o formato da laje só muda movendo as vigas, os
  pilares e os fechamentos de bordo; estique-os junto». Esticar junto os pilares e as vigas continua levando a laje.
- `comandos.lajes_presas`: sem a lista, os apoios vêm da geometria; a laje apoiada não anda, gira nem espelha sozinha
  (arrastar a laje pelo corpo é o Mover e recusa igual).
- Laje desenhada à mão sem nenhum apoio continua livre.

Testes: `tests/test_laje_presa_apoios.py` (oráculos à mão); `test_laje_sem_contorno` (M2 trocado pela regra nova) e
`test_cargas_regiao` (move a laje com as vigas que a apoiam).

Capturas: `docs/capturas/laje-presa-antes.png` (main: a L2 solta 1 m acima da V2) e `laje-presa-depois.png` (recusado,
a L2 continua de V3 a V2).

Pendências: ok visual do Eng. Rodrigo.

## 07/12/2026 — LJ.0b: título da laje num painel vazio; Mover, Copiar e Espelhar em todas as abas de elemento

Pedidos do Eng. Rodrigo (14h00 e 14h01 Cuiabá): «copiar, espelhar e mover o título de uma laje para outra região de
vazio permite criar uma laje» e «adicione a opção de copiar, mover e espelhar para todos os elementos».

- `comandos.painel_vazio`: painel fechado pelos eixos das vigas e bordos, sem laje nem título de laje sem contorno.
- Copiar, Espelhar e Girar com cópia: a cópia de uma laje presa às vigas, com o título num painel vazio, toma o
  contorno dele (furos, paredes e regiões de carga que não cabem saem). Fora de um painel vazio, como antes.
- Mover, Espelhar e Girar sem cópia: a laje presa com o título levado a um painel vazio vai para ele; o título dentro
  da própria laje continua recusado (presa).
- Grip do título da laje: largado num painel vazio, leva a laje (`comandos.mover_titulo_da_laje`).
- Ribbon: grupo «Editar» (Mover, Copiar, Espelhar) no fim das abas Pilares, Vigas, Lajes, Fundações, Contenções,
  Piscinas, Volumetria e Sondagens; os mesmos comandos da aba Modelo (`COMANDOS_EM_VARIAS_ABAS`, únicos ids repetidos
  de propósito; não contam para a aba espaçosa).
- Parede de piscina e alinhamento de alvenaria agora andam no Mover, Copiar, Espelhar e Girar.

Testes: `tests/test_laje_presa_apoios.py` (painel vazio, mover, copiar/espelhar/girar, grip),
`tests/test_editar_todos_elementos.py`, `test_janela_principal`, `test_comandos`, `test_rotulos_inteiros`.

Capturas: `docs/capturas/laje-copia-painel-antes.png` / `-depois.png` (L2 copiada para o painel da L7 apagada) e
`editar-aba-fundacoes.png`.
