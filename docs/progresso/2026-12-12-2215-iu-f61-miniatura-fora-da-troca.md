## 12/12/2026 — IU.F61 (M2a): miniatura da planta fora da troca de pavimento

Frente «Modelador sem travar» (meta do Eng. Rodrigo: trocar de pavimento e mover viga/pilar/laje abaixo de 100 ms).
Item M2a do 2º diagnóstico de desempenho (RANKING-DESEMPENHO-2026-12-12, parte A.2).

## O que mudou

- `tela_inicial._desenhar_miniatura_pedida`: a miniatura de planta (`("pavimento", …)`) só sai com o Início à vista
  (`_inicio_a_vista`) ou com o mouse parado e sem botão há `PARADA_PARA_PLANTA_S` = 3 s
  (`_plantas_podem_ser_desenhadas`). Enquanto espera, a fila olha de novo a cada 500 ms; o 3D do edifício segue como
  antes (desenhado noutra linha, IU.F42).
- `pedir_miniatura` zera o relógio da parada a cada pedido, mesmo de pavimento já feito (troca pelo teclado conta como
  uso). Sem filtro de eventos na aplicação: ele passaria cada evento do Qt pelo Python; a parada é vista pela posição
  do cursor a cada consulta.
- Teste novo `tests/test_miniatura_planta_m2a.py`: com o mouse andando a planta não sai; parado, sai; com o Início à
  vista, sai mesmo com o mouse andando.

## Medidas (OBRA-7, janela real no xvfb, só planta, main dff347c)

Maior bloqueio da linha da interface nos 1,5 s seguintes à troca, 1ª visita de cada um dos 12 pavimentos (o roteiro
mexe o mouse entre as trocas, como o engenheiro): antes 158–1.276 ms (mediana 368), com a miniatura de 110–1.077 ms
logo depois de cada troca; depois 56–871 ms (mediana 151), nenhuma miniatura no intervalo. Parado 6 s depois das
trocas, as miniaturas pendentes saem (861, 1.295, 337 ms). O tempo síncrono da troca (72–864 ms, ruidoso na nuvem)
não muda: é a recriação dos itens da planta (M2b cena por pavimento, M1c planta pela placa).

Roteiro: privado/DESEMPENHO/m2a/troca.py (`ANDAR=1` mexe o cursor).

## Pendências

- 05-GARAGEM ainda tem um bloqueio de 871 ms depois da troca que não é a miniatura (medir na M2b).
- Fila da frente: M1a camada transitória + imagem guardada, M2b cena por pavimento, M3 figuras só do que mudou.
