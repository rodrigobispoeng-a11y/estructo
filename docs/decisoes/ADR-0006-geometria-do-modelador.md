# ADR-0006 — Geometria do modelador e planta de lançamento
Estado: Aprovado por Eng. Rodrigo em 08/11/2026 | Proposto em: 08/11/2026 | Gate: G05A (adianta parte do G03)

## Problema
O PLANEJAMENTO põe o G05A (modelador) depois do G03, que decide o kernel geométrico e o motor
vetorial 2D por ADR. Em 08/11/2026 o Eng. Rodrigo pediu para começar pelo modelador. Falta dizer:

- como gerar os sólidos de pilares, vigas e lajes para o 3D e para o modelo analítico sem o kernel;
- em que a planta de lançamento é desenhada antes do motor vetorial das pranchas.

## Alternativas consideradas
1. **Geometria própria em numpy e planta em `QGraphicsView` (proposta).** Pilar, viga e laje
   são extrusões de seção ou de polígono entre cotas (5.2). O recorte nos encontros é simplificado
   (viga até a face do pilar, laje até a face da viga) e marcado como tal. A planta de lançamento é
   uma vista Qt interativa, com snaps e seleção; as pranchas continuam esperando o G03.
2. **Kernel B-rep já (OpenCascade, LGPL 2.1 com exceção, pelos bindings OCP, Apache-2.0).** Encontros exatos e sólidos
   booleanos desde o início, mas é a decisão do G03 tomada sem o protótipo que o PLANEJAMENTO pede,
   e, por hipótese ainda não medida, cada edição poderia passar da meta de 100 ms.
3. **Esperar o G03.** Respeita a ordem original, mas atrasa o que o Eng. Rodrigo pediu.

## Evidências
- Extrusões de retângulo e de polígono com furos são cálculos simples, testáveis com oráculo
  manual (área, volume, centroide).
- `QGraphicsView` já faz parte do PySide6 (ADR-0002): seleção, zoom, itens com ID e índice
  espacial.

## Restrições
- `estructo/` sem Qt: a geometria (extrusões, polígonos, encontros simplificados) fica em
  `estructo/geometria/`; o `QGraphicsView` fica em `estructo_ui/`.
- A planta de lançamento é uma vista do modelo (5.1), não um desenho paralelo; a prancha de
  fôrmas do G11A não a reaproveita sem o motor vetorial.
- Os volumes e áreas vindos da geometria simplificada não são quantitativo oficial até o G03.

## Escolha proposta
Alternativa 1. O kernel geométrico e o motor vetorial 2D continuam no G03, com o protótipo do
PLANEJAMENTO; quando escolhidos, substituem os encontros simplificados em segundo plano (5.2).

## Consequências
- Se aprovado, o G05A pode começar depois do G01 e do G02, sem o G03; isso muda a dependência
  "G05A depende de G02 e G03" do PLANEJAMENTO 16.
- A geometria simplificada é marcada como tal no inspector e nos quantitativos.

## Condição de revisão
Rever no G03, ou antes se os encontros simplificados gerarem divergência entre planta, 3D e
modelo analítico que o usuário perceba.
