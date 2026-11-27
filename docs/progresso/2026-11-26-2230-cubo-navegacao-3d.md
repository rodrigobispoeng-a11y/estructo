## 26/11/2026 — Cubo de navegação único em todas as janelas 3D

Thread «Padronizar view cube nas janelas 3D», pedido do Eng. Rodrigo de 26/11/2026 (21h49–21h52, Cuiabá).

O que mudou:
- `estructo_ui/vista3d/cubo_navegacao.py` (novo): cubo chanfrado cinza com os nomes das faces, quatro setas, duas
  setas curvas, círculo (vista oposta), cubo pequeno com a lista das vistas padrão e eixos X/Y/Z; desenho 2D próprio
  (QPainter) que entra no VTK como imagem RGBA na camada de cima, com 70 % de transparência; brilho amarelo claro no
  que está sob o mouse; clique em face, aresta ou quina orienta a vista; o clique no cubo não chega à órbita
  (observadores de prioridade alta no interator).
- Ligado nas quatro vistas 3D: `Vista3D` (edifício, ferros em 3D, analítico, janela própria), `Vista3DBloco`
  (bloco), `Vista3DInteracao` (superfície de interação do pilar, com os eixos +My/−Mx/+N nas faces) e `Vista3DCampo`
  (campo de tensões do bloco). `cubo_vistas.py` (cubo de 23/11) e o cubo próprio do pilar saíram.
- Critérios de Aparência: `vista3d_cubo_transparencia` (0,70), `vista3d_cubo_tamanho` (150 px),
  `vista3d_cubo_passo_giro` (15°).
- D-580 com as hipóteses dos comportamentos não ditos.
- Capturas e comparação com a referência em `docs/capturas/cubo/`.

Testes: `tests/test_cubo_navegacao.py` (geometria do cubo chanfrado, escolha pela posição, brilho, transparência,
clique que não chega à janela, giros, lista de vistas, as quatro janelas) e os testes do cubo anterior atualizados
(`test_armaduras_3d_visualizacao.py`, `test_pilar_visualizador.py`).

Pendências: conferência visual do Eng. Rodrigo e as hipóteses da D-580.

### Miniaturas do modelo nos «Itens da pasta» (pedido das 22h04)
- `estructo_ui/principal/miniaturas_modelo.py`: guarda (memória + pasta do usuário por arquivo de projeto) e desenho
  fora da tela do 3D do edifício e da planta do pavimento.
- `Alvo.origem` (fora da comparação): o nó do modelo do item; `PainelItens` e a vista do Início usam a miniatura
  guardada no lugar do esquema fixo. A janela principal pede a miniatura ao mostrar o 3D, ao abrir a planta e ao
  trocar de pavimento no modelador; Salvar refaz as que existem.
- Testes: `tests/test_miniaturas_modelo.py`; hipóteses 8 a 10 da D-580.
