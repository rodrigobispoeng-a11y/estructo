# Tolerâncias de comparação com o TQS

**08/11/2026 • Item E.7 do ROADMAP • PLANEJAMENTO 19.2 • Versão 1, PROPOSTA (aguarda validação do Eng. Rodrigo)**

Este documento propõe, para cada grandeza, quanto o Estructo pode diferir do TQS num caso
comparativo. Enquanto não for aprovado, nenhum caso pode ser aceito: o registro
`TOLERANCIAS_APROVADAS` em `estructo/validacao/manifesto.py` está vazio. Depois da aprovação, a
referência `docs/validacao/TOLERANCIAS.md v1` entra nesse registro, num commit que cita a data da
aprovação.

## 1. Métrica

Um valor do Estructo `E` passa contra o valor do TQS `T` quando

    |E − T| ≤ atol + rtol × escala

- `rtol` é a tolerância relativa.
- `escala` é, salvo quando a tabela diz outra coisa, o próprio |T|.
- `atol` é a soma de duas parcelas:
  - **Arredondamento da fonte:** meia unidade da última casa que a listagem do TQS imprime para a
    grandeza. Por exemplo, a listagem em tf com 2 casas dá 0,005 tf, convertido para kN pelo fator do
    caso (D-17). O extrator (E.9) registra a casa impressa de cada coluna.
  - **Piso físico:** uma fração do maior valor da mesma grandeza no mesmo grupo e na mesma
    combinação (`max_grupo`). Isso evita que valores perto de zero, como o momento num ponto de
    inflexão, sejam cobrados pela tolerância relativa.

Grupo é o conjunto de valores comparáveis entre si: por exemplo, os momentos fletores das vigas de um
pavimento numa combinação, ou as reações verticais de todos os apoios num caso.

As grandezas são comparadas depois da normalização do comparador (unidades, eixos, sinais, estações e
posição eixo ou face; PLANEJAMENTO 19.2). Uma diferença de convenção não é tolerada: é corrigida no
comparador.

## 2. Tabela por grandeza, da mais exigente para a menos

| # | Grandeza | Nível | rtol | Piso físico do atol | Justificativa |
|---|---|---|---|---|---|
| 1 | Coordenadas, cotas, seções, vãos | VAL-01 | 0 | 1 mm | Mesma entrada. Diferença só por arredondamento de desenho |
| 2 | Coeficientes de combinação (γf, ψ) e número de combinações | VAL-02 | 0 | 1·10⁻⁶ | Valores tabelados: têm de ser iguais |
| 3 | Somatórios de carga por caso e por pavimento; resultante de vento por pavimento | VAL-02 | 0,1 % | 0 | Equilíbrio puro, sem idealização de rigidez |
| 4 | Soma das reações por caso (equilíbrio global) | VAL-03 | 0,1 % | 0 | Tem de bater com o item 3 nos dois programas |
| 5 | Reações de apoio individuais | VAL-03 | 1 % | 0,5 % de `max_grupo` | Dependem da rigidez, mas pouco |
| 6 | Deslocamentos horizontais (topo e entre pisos) | VAL-03 | 2 % | 1 % de `max_grupo` | Sensíveis a P1, P8, P9 e P16 do mapa de calibração |
| 7 | Deslocamentos verticais e flechas de grelha | VAL-03 | 3 % | 1 % de `max_grupo` | Sensíveis à malha (G4) e à plastificação (G12) |
| 8 | Esforços em barras de viga e de pilar (N, V, M) | VAL-03 | 2 % | 1 % de `max_grupo` | Picos junto a apoios comparados na mesma estação (face ou eixo) |
| 9 | Torção em barras | VAL-03 | 5 % | 2 % do maior momento fletor do grupo | Muito sensível ao divisor de torção (P6, G1 a G3) |
| 10 | Esforços em lajes, por faixa ou região (momento por metro) | VAL-03 | 5 % | 2 % de `max_grupo` | Malhas diferentes são comparadas por região (19.2); picos em singularidades ficam fora |
| 11 | γz, α, FAVt e coeficientes de estabilidade | VAL-04 | 0 | 0,01 em γz e FAVt; 2 % em α | Indicador de decisão: uma casa decimal muda a classificação de nós fixos |
| 12 | Frequências e períodos | VAL-04 | 2 % | 0 | Mesma massa e rigidez |
| 13 | Área de aço requerida (por seção e por face) | VAL-05 | 3 % | 2 % de `max_grupo`, nunca menos de 0,05 cm² | Acumula as diferenças dos esforços com as do dimensionamento |
| 14 | Verificações por razão (solicitação ÷ resistência) | VAL-05 | 0 | 0,02 na razão | Classificação passa/não passa precisa coincidir; perto de 1,0 ver regra 3.3 |
| 15 | Armadura adotada: bitola, número de barras, espaçamento | VAL-06 | 0 | 0 | Discretos: iguais ou divergência classificada |
| 16 | Comprimentos de barra e de gancho | VAL-06 | 0 | 1 cm | O TQS arredonda ao centímetro, com a mesma convenção de medida (PLANEJAMENTO 11.2) |
| 17 | Peso de aço por bitola e total | VAL-06 | 1 % | 0 | Soma dos itens 15 e 16 |
| 18 | Geometria de desenho (cotas, textos, posição) | VAL-07 | 0 | 1 mm na escala real | Mesma regra de desenho |

## 3. Regras complementares

1. **Unidade.** As tolerâncias valem nas unidades internas (ADR-0001). O `atol` de arredondamento é
   convertido pelo fator tf→kN do caso, nunca por um fator escondido (D-17).
2. **Concomitância.** Para esforços concomitantes, como N com M em pilar, cada componente passa na sua
   linha, comparado na mesma combinação e na mesma estação. Não se compara envoltória com envoltória
   sem saber a combinação de origem.
3. **Limiar de decisão.** Quando o TQS e o Estructo dão resultados opostos numa verificação
   passa/não passa, por exemplo nós fixos com γz perto de 1,1 ou razão perto de 1,0, a divergência é
   registrada mesmo dentro da tolerância e classificada pelo Eng. Rodrigo.
4. **Idealização diferente.** Se o caso não reproduz um parâmetro do mapa de calibração, os valores
   afetados não são cobrados por esta tabela: viram limitação justificada no manifesto (PROTOCOLO-TQS,
   seção 3).
5. **Mudança.** Mudar uma tolerância depois de ver uma falha cria a versão 2 deste documento, com a
   justificativa, e não apaga a versão 1 (19.2). A versão aprovada de cada caso fica no manifesto.

## 4. O que o Eng. Rodrigo precisa decidir

- Aprovar a tabela como está ou ajustar os valores. Os pontos de maior impacto são:
  - **2 % para esforços em barras e deslocamentos horizontais** (itens 6 e 8);
  - **5 % para lajes e torção** (itens 9 e 10);
  - **0,01 em γz** (item 11).
- Confirmar se o piso físico em fração de `max_grupo` é aceitável, ou se prefere atol absoluto fixo
  por grandeza.
