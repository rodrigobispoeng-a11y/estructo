## 15/12/2026 — IU.F120 Nada trava a tela depois dos comandos do modelador

Pedido: Eng. Rodrigo (15/12), manter a frente do modelador até as metas avançadas (comandos ≤ 50 ms, nada travando
depois). Sobrava, no LAZER da OBRA-7, um bloqueio de 120–200 ms logo depois do grip, do apagar e do mover viga.

Diagnóstico (`tools/bench/medir_modelador.py`, novo `QUEM=1`: uma linha amostra a pilha da linha da tela a cada 1 ms e
lista as funções dentro do maior bloqueio; e a CPU da linha da tela nele): o bloqueio era conta da própria tela, não
espera pelo GIL, e 55–60 % das amostras estavam em `tela_inicial._desenhar_miniatura_pedida` →
`miniaturas_modelo.passos_da_imagem_planta`. A miniatura da planta do pavimento (Início) anda em passos de 8 ms com a
máquina parada (M2a), mas cada comando muda o modelo e a recomeça do zero, e o último passo, a foto da planta inteira
(`viewport().grab()`), leva 120–190 ms de uma vez (índice da cena ~70 ms e a 1ª pintura dos ~800 textos ~80 ms).
Com o QTest o mouse nunca mexe, por isso o roteiro via isso depois de todo comando; na mão do engenheiro, a cada pausa
de 3 s.

O que mudou:
- `tela_inicial._plantas_em_edicao`: a miniatura do pavimento à vista no modelador espera o Início aparecer ou o
  engenheiro sair do pavimento; a dos outros pavimentos segue a regra do M2a. A miniatura é estática (pedido de
  26/11): nasce ao abrir e é refeita ao salvar; a imagem é a mesma, só muda quando sai.
- `texto_romans`: traços e medidas de cada texto guardados também fora do item, pelo texto, pela fonte (`QFont.key`) e
  pelo centrar (mesmos pontos, na mesma ordem). A planta refeita e a miniatura não refazem os textos.

Largado: fatiar a foto em faixas (`grab` por retângulo) muda 300–1.300 pixels das linhas (o recorte muda a suavização e
a fase dos tracejados) e soma mais tempo frio; pintar item a item em passos fica 2× mais lento e também muda pixels;
cena sem índice só tira ~20 ms.

Medida (OBRA-7 LAZER, V403 esticando, A/B alternado main × ramo, 2 rodadas n = 20, `MINIATURA=1`: a obra abre como
da 1ª vez e a planta é pedida antes de cada série), «depois» P50 (maior bloqueio nos 600 ms seguintes):
grip 205/179 → 81/63 ms, apagar viga 198/180 → 46/45, lançar pilar 57/55 → 44/43, mover viga 102/80 → 96/86
(o mover espera a 2ª volta do desenho). Sem a miniatura (`SEM_MINIATURA=1`), só os textos guardados: 2ª volta do grip
43–50 → 38–39 ms, «depois» 68–81 → 59–61.

Roteiros: `medir_modelador.py` ganhou `QUEM=1`, `MINIATURA=1`, `SEM_MINIATURA=1`, `ENTRADA` (o comando avisa a
entrada do usuário, como o clique de verdade, IU.F117) e a CPU do maior bloqueio; `passos_miniatura.py` (novo) dá a
duração de cada passo da miniatura.

Testes: tests/test_miniatura_planta_em_edicao_iu_f120.py (2; falham na main: a miniatura sai com o modelador à vista),
tests/test_tracos_guardados_iu_f120.py (3; oráculo: os traços direto da fonte, sem guarda). O 1º teste do M2a passa a
pedir a planta de outro pavimento (a do pavimento aberto agora espera o Início, coberta pelo teste novo).

Pendências: o «depois» que sobra (40–95 ms) é a 2ª volta do desenho (fatiar mexe na tela: ok visual); no roteiro, o
3D do edifício na frente da fila de miniaturas espera o recorte da vista 3D escondida e segura as plantas atrás dele.
