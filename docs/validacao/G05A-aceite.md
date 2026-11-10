# Aceite do G05A: ensaio do cenário da 5.3 (J.7)

Rodada no servidor de desenvolvimento em 10/11/2026 (Linux, sem placa de vídeo: o VTK desenha por software). Serve para
conferir a mecânica e as divergências; os tempos NÃO valem para o aceite. A rodada válida é no Predator, na pasta do projeto, com
`& "$env:LOCALAPPDATA\Estructo\venv\Scripts\python.exe" -m tools.ensaio_g05a.aceite docs\validacao\G05A-aceite-predator.md`
(PowerShell).

Rodada 1 no Predator (10/11/2026 13h40, `G05A-aceite-predator-rodada1.md`): sem divergência; latências ~3 vezes acima
do limite. O Eng. Rodrigo decidiu segurar o gate e otimizar antes (13h43). Depois da otimização (PROGRESSO, mesma data),
as medianas aqui caíram de 799/870/1698/803 ms para cerca de 244/276/333/259 ms; rodada 2 no Predator (14h20, `G05A-aceite-predator-rodada2.md`): replicação e desfazer dentro, edição no tipo
no limite (p95 100,05 ms) e na ocorrência acima (125 ms); segunda rodada de cortes no PROGRESSO. Rodada 3
(`G05A-aceite-predator-rodada3.md`): só a edição no tipo fora (p95 100,04 ms); terceira rodada de cortes. Rodadas 4 e 5 (`...-rodada4.md`, `...-rodada5.md`): oscilação da máquina (o Estructo ficava aberto durante as rodadas 1 a 4); com ele fechado, medianas de 86 a 88 ms e p95 de 100 a 112 ms. A partir da rodada 6 a janela abre de verdade no Windows, e a vista 3D escondida atrás de outra aba só desenha ao aparecer (PROGRESSO). Rodada 6 (`...-rodada6.md`): sem divergência e as quatro latências dentro (p95 84, 66, 153 e 90 ms).

**VALIDADO por Eng. Rodrigo em 10/11/2026 (14h29): G05A aceito com as pendências J.8 (desfazer tudo além da replicação), J.9 (interface de edição numa ocorrência) e J.10 (tabelas de elementos).**

Máquina: Linux-6.18.44-fc-v338-x86_64-with-glibc2.39 · x86_64 · Python 3.13.18
3 vistas 3D abertas (Estrutura 3D, 3D e Elevação do modelador) em 1600 × 900, com a planta. Memória: psutil ausente.

## Divergências entre planta, 3D, árvore e inspector

| Passo | Pilares | Vigas | Lajes | Repetições | Prismas | Ações no Ctrl+Z | Divergências |
|---|---|---|---|---|---|---|---|
| Edifício vazio aberto | 0 | 0 | 0 | 1 | 0 | 0 | nenhuma |
| Tipo lançado (20 pilares, 30 vigas, 12 lajes) | 20 | 30 | 12 | 1 | 82 | 62 | nenhuma |
| Tipo replicado em 10 pavimentos | 20 | 30 | 12 | 10 | 640 | 0 | nenhuma |
| Pilar P8 editado no tipo (b = 25 ou 26 cm) | 20 | 30 | 12 | 10 | 640 | 1 | nenhuma |
| Pilar P8 editado só na ocorrência 5 | 20 | 30 | 12 | 10 | 640 | 2 | nenhuma |
| Ctrl+Z do modelo até o fim | 20 | 30 | 12 | 10 | 640 | 2 | nenhuma |
| Ctrl+Z das configurações até o fim | 20 | 30 | 12 | 1 | 82 | 2 | nenhuma |

Tabelas: o programa ainda não tem tabelas de elementos; não há o que comparar.

## Latências

| Cenário | n | mediana (ms) | p95 (ms) | máx. (ms) | limite p95 (ms) | dentro |
|---|---|---|---|---|---|---|
| Pilar editado no tipo (painel Propriedades) → vistas | 10 | 799.26 | 868.058 | 868.058 | 100 | NÃO |
| Pilar editado numa ocorrência (comando de domínio) → vistas | 10 | 870.555 | 934.002 | 934.002 | 100 | NÃO |
| Tipo replicado em 10 pavimentos (configurações) → vistas | 10 | 1698.045 | 1766.605 | 1766.605 | 500 | NÃO |
| Ctrl+Z de uma edição → vistas | 10 | 802.657 | 829.062 | 829.062 | 100 | NÃO |

Limites provisórios do PLANEJAMENTO (O2), julgados pelo p95. Cada medida inclui o comando, a atualização de todas as vistas abertas e o fim do quadro na GPU. Uma rodada de aquecimento descartada por cenário. Os tempos só valem no hardware de referência.

## O que o ensaio mostrou

- Divergência achada e corrigida no caminho: a janela Elevação (J.5) não remontava depois de uma mudança de
  configuração (replicação do tipo): ficava com 1 repetição enquanto o modelo tinha 10. Agora remonta como o 3D.
- "Desfazer tudo" não volta ao edifício vazio: mudar plantas ou repetições pela configuração recomeça o histórico do
  Ctrl+Z do modelo (decisão conservadora da MOD-21, `_configurar`). O desfazer do ensaio volta as edições feitas depois
  da replicação e, pelas configurações, as 10 repetições para 1; o lançamento feito antes da replicação fica.
- A edição numa ocorrência só existe como comando (`pavimento_tipo.alterar_ocorrencia`): a interface ainda não tem
  esse caminho (o escopo da seção no painel é "todas as plantas" ou "só a planta atual", não a ocorrência).
- O programa ainda não tem tabelas de elementos.
- Tempo de um comando, perfilado aqui (pilar editado no tipo, 3 vistas 3D e a planta): a consistência da planta roda
  duas vezes (validação e marcadores da J.6), a planta é redesenhada inteira e o 3D refaz os recortes dos encontros.
  O teste de caixas envolventes em `pilares_encostados` já cortou a parte maior da consistência.
