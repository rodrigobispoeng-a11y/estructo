## 16/12/2026 — VE.10: a cena física do visualizador chega sem parar a tela (Modelo 3D transparente)

Pedido do Eng. Rodrigo (16/12, 12h53 Cuiabá): «continue cortando tempos do visualizador até atingirmos metas que tornem
a manipulação e controles da vista quase instantâneos».

Depois do VE.8b, ligar o Modelo 3D no pórtico da OBRA-7 deixava a tela livre enquanto a cena física era montada, mas
na chegada um quadro levava 2,3 s: o lote transparente (todas as peças num lote só) é montado na linha da tela e fazia
ali a malha de cada uma das ~25 mil peças (`malha3d._peca`, medido com py-spy: 95 % do quadro).

O que mudou: `Cena3D.malhas_na_montagem` (ligado só no visualizador): a montagem noutra linha também faz a malha de cada
peça recortada (guardada pelo valor do prisma, como o `preparar` da abertura do projeto, cedendo a vez à tela entre
elementos); o lote transparente só junta as peças prontas. Mesma cena (teste
`test_montagem_com_as_malhas_das_pecas`).

Medida (nuvem, OpenGL por software; pórtico da OBRA-7, girando enquanto a cena chega):

| | antes | depois |
|---|---|---|
| Maior quadro ao ligar o Modelo 3D | 2,3 s | 0,53 s |
| Sólidos na tela depois do clique | ~6 s | ~6–7 s |

Pendente: a coleta de lixo depois de abrir; cores e hachuras (VE.12).
