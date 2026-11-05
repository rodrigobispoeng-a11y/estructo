# ADR-0001 — Unidades canônicas
Estado: Aprovado por Eng. Rodrigo em 05/11/2026 | Proposto em: 05/11/2026 | Gate: G00

## Problema
O Estructo troca dados entre modelador, análise, dimensionamento, detalhamento, desenho, TQS
(listagens e DXF) e apps da família. Sem uma unidade interna única, cada fronteira vira uma fonte
de erro silencioso (fator 10 entre kN e tf, 100 entre cm e m, 1000 entre MPa e kPa). As telas da
Fase C (materiais, seções, pavimentos) já precisam saber em que unidade gravar.

## Alternativas consideradas
1. **SI coerente com mm só na armadura (proposta).** kN, m, kN·m, kPa na análise; MPa para
   resistências; mm para bitolas, cobrimentos e geometria de armadura e de detalhamento.
2. **Tudo em N e mm.** Coerente e comum em programas de elementos finitos, mas cargas de pavimento
   ficam em N/mm² (1 kN/m² = 0,001 N/mm²), pouco legível nas listagens e nos testes.
3. **Unidades do TQS (tf, cm, tf·m).** Facilita comparar com o TQS, mas prende o núcleo a uma
   convenção de apresentação e mistura massa com força.
4. **Grandezas com unidade embutida (pint ou similar) em todo o núcleo.** Seguro, mas custa
   desempenho nos arrays do solver e complica numpy/scipy. Fica restrito às bordas e aos testes.

## Evidências
- PLANEJAMENTO 8.2: proposta de SI coerente na análise, mm na armadura e radianos internos.
- Apps da família (MuroCalc, SapataCalc, FundaCalc): kN, m, kPa, MPa internos; conversão só na tela.
  Reaproveitar os motores fica mais simples se a convenção for a mesma.
- NBR 6118 e NBR 7480 dão bitolas e cobrimentos em mm; as tabelas de aço já vêm nessa unidade.

## Restrições
GPL-3.0 (sem dependência nova obrigatória), Windows, motores da família reaproveitados (seção 9),
comparação com o TQS em tf/cm/kgf feita só na borda de importação e de relatório.

## Escolha proposta
| Grandeza | Unidade interna | Observação |
|---|---|---|
| Comprimento estrutural (eixos, cotas, vãos, seções) | m | Cotas de pavimento também |
| Geometria de armadura e detalhamento | mm | Bitola, cobrimento, espaçamento, comprimento de barra, gancho |
| Força | kN | |
| Momento | kN·m | |
| Carga distribuída | kN/m e kN/m² | |
| Tensão e pressão (cargas, solo) | kPa | |
| Resistência e módulo de material | MPa | fck, fyk, Ecs, Es |
| Peso específico | kN/m³ | |
| Ângulo | rad | Graus só na tela e nos arquivos de entrada do usuário |
| Temperatura | °C | Diferenças em K = °C |
| Tempo | dias | Idade do concreto, etapas construtivas |

Regras:
- A unidade de cada campo do domínio é declarada no próprio campo (metadado), e o nome não carrega
  unidade escondida. A conversão de mm↔m entre armadura e estrutura passa por uma função única.
- **Apresentação configurável** por projeto e por usuário (cm, mm, m; kN, tf, kgf; MPa, kgf/cm²;
  graus). Converter só na borda: componentes de entrada (B.5), relatórios, importação e exportação.
  O fator tf→kN usa g = 9,80665 m/s² (valor padrão do CGPM), registrado num só lugar.
- **Padrão de apresentação "TQS"** (pedido do Eng. Rodrigo em 05/11/2026): força em tf, momento em
  tf·m, cargas em tf/m e tf/m², peso específico em tf/m³; comprimentos em m e seções em cm;
  armadura em mm; resistências em MPa. É o padrão dos projetos novos e das bibliotecas do
  escritório, e pode ser trocado para kN por projeto. O núcleo continua em kN (tabela acima), e a
  troca de apresentação não altera nenhum valor gravado.
- Toda conversão nas bordas tem teste dimensional (ida e volta e um valor conhecido calculado à mão).
- Arquivos importados (listagens do TQS, DXF, LAYERST) declaram a unidade de origem no leitor;
  nenhum leitor devolve número sem passar pela conversão.

## Consequências
- Os motores da família entram quase sem adaptação de força, comprimento e tensão. Ângulos são
  exceção: alguns apps (MuroCalc, por exemplo) usam graus internos; a conversão fica na borda de
  cada motor importado, com teste.
- A comparação com o TQS exige converter tf/cm na importação, que já é testada (E.9).
- Uma pequena biblioteca interna de unidades (sem dependência externa) fica em `estructo/unidades.py`
  na Fase B.5.
- Fica proibido gravar no domínio o valor em unidade de apresentação.

## Condição de revisão
Se o backend de solver escolhido no G04 exigir outra convenção, a conversão fica na fronteira do
solver e este ADR continua valendo para o domínio. Revisar só se uma medição mostrar perda de
precisão relevante (por exemplo, coordenadas de grandes obras em m com float64, não esperado).

## Adendo 1 — PROPOSTA (05/11/2026), aguarda aprovação do Eng. Rodrigo
Origem: itens C.12 (vento), C.13 (redução de sobrecarga) e E.7 (tolerâncias, DUVIDAS D-18 P5), que
precisam de grandezas que a tabela acima não tem. Enquanto não aprovado, nada disso entra em
`estructo/unidades.py` (a velocidade do vento está convertida localmente na tela, C.12.2).

| Grandeza | Unidade interna proposta | Apresentação | Uso |
|---|---|---|---|
| Momento por comprimento | kN·m/m | tf·m/m (padrão TQS) ou kN·m/m | esforços em lajes (TOL-LAJE-M) |
| Força por comprimento (esforço em laje) | kN/m | tf/m ou kN/m | cortante em lajes (TOL-LAJE-V); mesma unidade da carga distribuída linear |
| Área de armadura | mm² | cm² | As requerida/adotada (já usada como `area_secao` em cm² na tela) |
| Área de armadura por comprimento | mm²/m | cm²/m | lajes e estribos (TOL-ASM) |
| Frequência | Hz | Hz | modos de vibração, 23.3 (TOL-FREQ) |
| Velocidade | m/s | m/s ou km/h | vento (V0, Vk) |
| Percentual | % (0 a 100) | % | redução de sobrecarga e coeficientes de redução |

Mesmas regras do ADR: conversão só na borda, com teste dimensional (ida e volta e valor calculado à mão).

