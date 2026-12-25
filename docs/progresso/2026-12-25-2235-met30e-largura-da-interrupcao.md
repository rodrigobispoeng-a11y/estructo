## 25/12/2026 — MET.30e Largura da interrupção da peça no editor das peças metálicas

Pedido do Eng. Rodrigo de 25/12/2026, 22h09 UTC: «Adicione a opção de definir a largura de interrupção de uma peça».

- «Propriedades da vista» ganhou o quadro «Interrupção da peça»: a largura do vão entre as duas linhas (3 mm de papel, como era) e quanto da
  peça aparece. Vale para todas as vistas da peça, também as criadas no editor, para elas continuarem alinhadas.
- 22h40 UTC, o Eng. Rodrigo pediu mais: «Além disso, eu poder definir o quanto da peça é mostrada». «Mostrar da peça»: automático (como era),
  comprimento escolhido (mm da peça, a soma dos trechos à vista) ou peça inteira. Substitui o campo «Peça lisa de cada lado», em mm de papel.
  Chapas, furos e recortes aparecem sempre; com várias interrupções, a peça lisa junto de cada uma é a mesma. O corte parcial se interrompe onde a peça.
- O desenho sai de novo do modelo com o que foi editado à mão; as cotas dizem o comprimento verdadeiro.
- A escolha fica em `aplicacao["interrupcao"]` do desenho e vale ao gerar as folhas de novo. Sem escolha, nada muda nos desenhos.
- Título editado mais comprido não sai mais do alinhamento da escala ao refazer uma vista ampliada (MET.30d).
- Código: `metalica_conjuntos.trechos`, `metalica_escala.interrupcoes`, `metalica_propriedades.alterar`, `metalica_refazer.refazer`.

Oráculo à mão: na VG1 em 1:5, o vão de 3 para 20 mm aumenta o contorno em 85 mm; com 900 mm da peça à vista e vão de 3 mm, o contorno tem 915 mm. Capturas por `tools/bench/capturar_met30d.py`.

Revisão independente: 2 achados médios corrigidos com teste (vista ampliada que ficava sobre outra com o vão largo; texto do cabeçalho editado que voltava
ao gerado nas peças em pé), e o editor passou a avisar quando a folha muda de escala ou a peça sai inteira.

A segunda revisão, do comprimento mostrado, aprovou com ressalvas; os achados médios e os baixos com efeito foram corrigidos.

**Pendências:** com vista criada, corte parcial e o comprimento mínimo juntos, «Refazer do modelo» pode dizer que há o que refazer sem nada ter mudado. Um detalhe criado bem em cima da interrupção é apagado, com aviso, se o vão passa a ocupar o círculo todo. Cota de 12,5 mm da PL3 sai «12» ou «13»
conforme a escala da folha (não verificado se já era assim). a largura é da peça inteira, não de cada interrupção. Como a escala escolhida, a escolha segue o nome do desenho: se a marca muda e o
desenho é gerado de novo, ela se perde.
