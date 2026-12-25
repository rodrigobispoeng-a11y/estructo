## 25/12/2026 — MET.30e Largura da interrupção da peça no editor das peças metálicas

Pedido do Eng. Rodrigo de 25/12/2026, 22h09 UTC: «Adicione a opção de definir a largura de interrupção de uma peça».

- «Propriedades da vista» ganhou o quadro «Interrupção da peça»: a largura do vão entre as duas linhas (3 mm de papel, como era) e quanto da peça
  lisa aparece de cada lado (automática, como era). Vale para todas as vistas da peça, também as criadas no editor, para elas continuarem alinhadas.
- O desenho sai de novo do modelo com o que foi editado à mão; as cotas dizem o comprimento verdadeiro.
- A escolha fica em `aplicacao["interrupcao"]` do desenho e vale ao gerar as folhas de novo. Sem escolha, nada muda nos desenhos.
- Título editado mais comprido não sai mais do alinhamento da escala ao refazer uma vista ampliada (MET.30d).
- Código: `metalica_conjuntos.trechos`, `metalica_escala.interrupcoes`, `metalica_propriedades.alterar`, `metalica_refazer.refazer`.

Oráculo à mão: na VG1 em 1:5, o vão de 3 para 20 mm aumenta o contorno em 85 mm. Capturas por `tools/bench/capturar_met30d.py`.

Revisão independente: 2 achados médios corrigidos com teste (vista ampliada que ficava sobre outra com o vão largo; texto do cabeçalho editado que voltava
ao gerado nas peças em pé), e o editor passou a avisar quando a folha muda de escala ou a peça sai inteira.

**Pendências:** detalhe criado bem em cima da interrupção é apagado, com aviso, se o vão passa a ocupar o círculo todo. Cota de 12,5 mm da PL3 sai «12» ou «13»
conforme a escala da folha (não verificado se já era assim). a largura é da peça inteira, não de cada interrupção. Como a escala escolhida, a escolha segue o nome do desenho: se a marca muda e o
desenho é gerado de novo, ela se perde.
