## 27/11/2026 — Q.6f Geometria mínima do bloco (embutimento e altura)

O que mudou:
- `geotecnia.efeito_grupo` avisa embutimento da estaca abaixo de 5 cm e altura do bloco abaixo de 0,40 m
  (parâmetros `embutimento_min` e `altura_min`; hipóteses da D-653). Os avisos saem na Central como BLO-13, junto com
  os de espaçamento e borda (D-242), sem bloquear o cálculo.

Testes (`tests/test_blocos_geometria_minima.py`): sem aviso no bloco padrão; embutimento de 3 cm e altura de 0,35 m
avisam; os limites mudam pelo parâmetro; os avisos vão para BLO-13, não para os erros.

Critérios de Fundações `blocos_embutimento_min` (0,05 m) e `blocos_altura_min` (0,40 m), pela decisão do Eng. Rodrigo
na D-653 (27/11/2026); o cálculo do bloco usa os valores efetivos.
