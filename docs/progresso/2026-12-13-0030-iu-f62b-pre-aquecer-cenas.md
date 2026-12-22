## 13/12/2026 — IU.F62b Pré-aquecer as cenas dos pavimentos com a máquina parada

Escolha do Eng. Rodrigo (cartão de 12/12/2026, «Com a máquina parada, um por vez»): a cena de cada pavimento é montada
com o modelador aberto, mas fora da tela e só com o usuário parado, para que a 1ª visita já encontre a cena pronta.

O que mudou
- `estructo_ui/planta/cenas.py`: `ligar_pre_aquecimento()` (temporizador de 0,4 s), `_maquina_parada()` (cursor no
  mesmo lugar, sem botão e sem menu aberto há 1,5 s), `proximo_a_pre_aquecer()` (nada com comando, arrasto, caixa,
  linhas temporárias, redesenho pendente ou acima de 80 % do orçamento; senão o pavimento sem cena, ou com cena
  desatualizada, mais perto do atual na lista) e `pre_aquecer(pav)`: guarda o estado da vista visível, tira dela os
  itens fixos, desenha o outro pavimento numa cena nova (ou na guardada desatualizada, por partes) e devolve tudo
  como estava; a cena montada entra no fim da fila de descarte do orçamento.
- `estructo_ui/navegador.py`: só a planta de trabalho do modelador liga o pré-aquecimento.
- Testes em `tests/test_cena_por_pavimento_m2b.py`: a tela visível não muda (retrato, seleção, estado do desenho) e a
  visita usa a cena pronta, igual à desenhada do zero; nada é pré-aquecido com comando em curso ou sem orçamento.

Medida (OBRA-7, nuvem com xvfb, script privado DESEMPENHO/m2b/troca.py com PARADO_S=25)
- 25 s parados: as 13 cenas prontas, 255–264 MB estimados; RSS 1913 → 1956–1966 MB.
- 1ª visita até o quadro na tela: P50 219 → 72 ms, P95 663 → 146 ms, máx 758 → 166 ms (LAZER; pintura, item M1a).
  Síncrono P50 158 → 7 ms.
- Revisitas iguais ao IU.F62 (quadro P50 34, P95 83 ms).
- Cada passo do pré-aquecimento para a máquina 64–614 ms (TÉRREO e TIPO-01 os maiores) e não se interrompe no meio de
  um pavimento: quem mexer o mouse nesse instante espera no máximo um passo. A coleta de lixo forçada pelo limite de
  20 s com o mouse sempre andando deu 764 ms numa revisita do script (o script anda sem parar; com uma pausa ela cai
  na pausa).

Pendências
- Pré-aquecimento em fatias (interromper entre grupos de figuras) se o passo de 0,6 s incomodar; pintura da 1ª
  visita (72–166 ms) fica para o M1a (imagem guardada).
