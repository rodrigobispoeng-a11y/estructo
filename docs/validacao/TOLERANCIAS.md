# Tolerâncias de comparação com o TQS

**08/11/2026 • Item E.7 do ROADMAP • PLANEJAMENTO 19.2 • Versão 1, APROVADA pelo Eng. Rodrigo em 08/11/2026**

Este documento define, para cada grandeza, quanto o Estructo pode diferir do TQS num caso
comparativo. A versão 1 foi aprovada pelo Eng. Rodrigo em 08/11/2026, e a referência
`docs/validacao/TOLERANCIAS.md v1` está no registro `TOLERANCIAS_APROVADAS` de
`estructo/validacao/manifesto.py`. Uma versão nova entra no registro ao lado da anterior.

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

## 4. Decisão do Eng. Rodrigo (08/11/2026)

- Tabela aceita como proposta.
- Piso do atol: fração do maior valor da mesma grandeza no grupo e na combinação (`max_grupo`), como
  na seção 1. Não se usa atol fixo por grandeza.

## 5. Placar das obras reais (VI.10e, 11/12/2026)

As linhas comparadas nas obras reais continuam julgadas por esta tabela v1. O placar (`estructo/tqs/placar.py`)
acrescenta, sem mudar a v1, a distribuição de cada grandeza pelas faixas do Q.3f (≤ 1 %, 1–5 %, 5–10 %, > 10 %,
aprovadas pelo Eng. Rodrigo em 14/11/2026) e uma meta por grandeza: equilíbrio 1 %, reações 5 %, esforços 5 %, aço
necessário 10 %, γz 1 % (D-1880, decidida em 11/12/2026). A diferença relativa usa o piso de 5 % do maior valor da
grandeza na obra (D-1881). O aço do placar é o necessário calculado pelo TQS nas listagens, nunca o detalhado
(D-1883): o detalhamento entregue tem edição à mão. Nos pilares é o «As nec.» da ASFOCS de cada pilar, por lance e
bitola (a coluna AS da LISPIL é o aço efetivo do arranjo; D-1885). Blocos (Prin.X/Y da BLOCO.LST) e sapatas (As,det calculado da
DIMSAP.LST) entram pelo item 13 (D-1884); lajes ficam fora enquanto o TQS não der o As calculado em texto.

Item 15 nos pilares (D-2445, Eng. Rodrigo, 22/12/2026): barras diferentes, com o aço necessário do lance dentro do item
13, são escolha do detalhamento e ficam informativas; o estribo também, quando só acompanha a bitola longitudinal.
