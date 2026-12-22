## 16/12/2026 — IU.F127: apagar viga sem o 3D escondido do Início na linha da tela

Frente: cortar os tempos do modelador (metas avançadas do Eng. Rodrigo: comandos ≤ 50 ms, desenho igual).

## Causa
Apagar a V423 do LAZER da OBRA-7 levava ~200 ms até a tela voltar, com o 1º quadro em ~40 ms: logo depois do comando, a
miniatura 3D do edifício (pedida ao abrir ou ao salvar) punha em dia a vista 3D escondida do Início, na linha da tela
(`em_dia`), e os vizinhos do recorte comparavam cada prisma perto com as ~2.900 caixas dos alterados (a laje nervurada
L419 ajustada leva as ~1.400 cubetas, antes e depois): `encontros._vizinhos` 146 ms por comando.

## O que mudou
- `encontros._caixas_que_bastam`: tira as caixas repetidas e as contidas (nas seis medidas) numa das 64 maiores; o
  conjunto que toca é o mesmo (prova no docstring e no teste). Vizinhos da laje nervurada 53 → 13 ms (quente).
- `TelaInicial._desenhar_miniatura_pedida`: o 3D do edifício com diferenças guardadas na vista escondida espera como as
  plantas (Início à vista ou máquina parada) e põe a vista em dia uma diferença por volta (`Vista3D.em_dia_um_passo`).
- `_plantas_podem_ser_desenhadas`: com os avisos de entrada da `prioridade_tela`, a tecla e a roda também zeram a
  parada (`prioridade.segundos_sem_entrada`): o Delete com o mouse parado não deixa a miniatura entrar logo depois.
- `medir_modelador.py QUEM=1`: também as funções vistas entre o 1º quadro e o fim do «ev» (o bloqueio que fica dentro
  do processEvents do comando).

## Prova
- `tests/test_vizinhos_caixas_que_bastam_iu_f127.py`: vizinhos iguais à definição escrita por extenso no teste (laje
  nervurada ajustada com vizinha, 25 rodadas aleatórias de caixas aninhadas, repetidas e nas pontas de TOL_Z); a troca
  das contas de cota na contenção faz o teste falhar.
- `tests/test_miniatura_3d_espera_iu_f127.py`: uma diferença por passo, cena igual à de quem recebeu à vista; com o
  engenheiro trabalhando nada é aplicado nem desenhado, parado sai tudo; tecla recente conta como uso.

## Medidas (LAZER, OBRA-7, nuvem, `medir_modelador.py VIGA=V423`, n = 20, 2 rodadas A/B)
- Total P50: apagar V423 203/206 → 44/41 ms; mover viga 41/42 → 30/29; grip 44/43 → 33/32; lançar pilar 40/37 → 32/30;
  mover pilar 18/14 → 13/12. «Depois» sem mudança (44–49 ms, a 2ª etapa da planta).

## Pendências
- «Depois» de 44–50 ms (2ª etapa: figuras do pavimento ~35–45 ms e a pintura da região) segue como próximo alvo.
- Com a vista 3D à vista («Planta e 3D»), o apagar ainda paga os vizinhos ~19 ms (laço de ~24 mil prismas em Python).
