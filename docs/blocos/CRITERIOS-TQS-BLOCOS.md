# Critérios de blocos do TQS e lista de oráculos (Q.1)

Resumo, em palavras próprias, das telas de critérios de blocos do TQS (prints do Eng. Rodrigo, modelo MOD-Padrão, em
`privado/REF-BLOCOS/criterios-tqs/`, fora do repositório) e das páginas públicas do docs.tqs.com.br lidas em
28/11/2026. Nada copiado dos arquivos do TQS. Para cada critério: o valor no MOD-Padrão e o que o Estructo tem.

## Telas de critérios (Fundações › Blocos)

| Tela | Critério do TQS | MOD-Padrão | Estructo |
|---|---|---|---|
| Geometria | Seção do pilar considerada (quadrado equivalente, retangular, nenhuma) | Retangular | Seção real repartida em sub-regiões (D-204); Blévot usa o quadrado equivalente |
| Geometria | Igualar armaduras x e y em bloco «quadrado»; diferença máxima para ser quadrado | Não; 9 cm | Não há (candidato a critério) |
| Geometria | Altura útil d = fator·(ALT − ALTB) ou pelo cobrimento inferior | 0,9·(altura − embutimento) | d = h − d' com d' pela bitola (`blocos_phi_d_linha`) e cobrimento: conferir no CT-D |
| Método de cálculo | 1 estaca | Blévot | Blévot (bloco de 1 estaca, D-412) |
| Método de cálculo | 2 a 6 estacas | MBT do IBRACON (Comentários) | Treliça B3 (bielas e tirantes) com limites da NBR 6118 22.3.2; Blévot como comparação |
| Método de cálculo | 7 a 24 estacas | Simplificado pelo MBT do IBRACON (CEB-FIP é o recomendado na tela) | B3 e CEB-70 (B2) por critério |
| Critérios Blévot | Tensão biela-pilar: pelo manual ou força centrada = reação máxima × n − PP no topo | Força centrada | Nd do pilar (sem PP); a opção do TQS é mais conservadora com momento: candidato a critério |
| Critérios Blévot | Tensão absorvida pelo pilar | 0 % | Não há (equivale a 0 %) |
| Gerais MBT | Resistência das bielas pela NBR 6118 | Sim | Sim (22.3.2) |
| Gerais MBT | Multiplicador junto ao pilar / junto à estaca | 0,85 / 0,72 × αv2 × fcd | Iguais (`bielas.limites_nos`) |
| Gerais MBT | Dimensão limite das áreas ampliadas | 0,85 | Área ampliada só como comparação (D-203); o fator não está ligado |
| Gerais MBT | Delta no diâmetro da estaca | 2 cm | Não há (candidato a critério com a D-203) |
| Armaduras mínimas | Principal, suspensão (malha), lateral (pele), porta-estribo | 1,50 cm²/m cada | Pele pela fissuração (Araújo, D-241); malha e principal: conferir os mínimos de 1,5 cm²/m |
| Bitolas secundárias | Lateral e porta-estribo (índice da tabela) | 2 e 2 | `blocos_phi_pele` |
| Bitolas secundárias | Altura da dobra da armadura principal | Diminui a bitola e a parte reta | A conferir no detalhamento (Q.9) |

## O que o docs.tqs.com.br responde (páginas id 3870, 3871, 3944, 3451, 3912, 737364156, 1620288759, 1647089899)

- **Solo sobre o bloco (D-700)**: nenhuma das páginas trata do aterro sobre o bloco; o peso próprio do bloco entra.
  Mantida a hipótese da D-700.
- **Vento na carga admissível (D-201)**: o SISEs cita a NBR 6122 (edição de 1996, 5.5.3), que permitia majorar a
  admissível com vento; o valor fica a critério do projetista. A edição de 2022 precisa ser conferida no texto (não está
  na pasta privada). Mantido o fator 1,0 (`blocos_fator_horizontal`).
- **Área da biela junto à estaca (D-203)**: Blévot usa o diâmetro da estaca; Fusco A/B e o MBT usam a área ampliada
  (com o fator 0,85 e o delta de 2 cm da tela). Coerente com a hipótese da D-203 (área da estaca, ampliada como
  comparação).
- **Ângulos (D-200)**: Blévot θ > 45°; Fusco e MBT θ > 34°. A referência (horizontal ou vertical) não está no texto.
- **Nós e braço (D-202)**: no MBT o pilar é dividido em 4 partes, um nó por parte (igual à D-204). Braço não declarado.
- **Rigidez das estacas (D-207)**: molas pelo perfil de sondagem (SPT), diâmetro e comprimento, com o método de
  capacidade de carga (exemplo com Aoki-Velloso); fatores mínimo e máximo geram dois pórticos. Fórmula só no manual
  teórico.
- **Rígido × flexível (D-211)**: o usuário marca «flexível» bloco a bloco; o flexível vai para grelha com faixas (2 até
  3 m, 3 de 3 a 5 m, 4 acima). Não há classificação automática no texto. O Estructo classifica pela D-211 e deixa o
  critério `blocos_flexivel`.
- **Momento não absorvido em 1 e 2 estacas (D-210)**: não tratado no texto lido.
- **Combinações geotécnicas (D-205)**: o dimensionamento usa a envoltória de fundações (ELU2); a combinação da
  verificação geotécnica não está declarada.

## Lista de oráculos

| Item | Oráculo | Estado |
|---|---|---|
| Q.5a2 B1 Blévot 2, 3, 4 estacas | IBRACON v. 2 (2023), p. 400–408 | Feito (`test_blocos_blevot_livro.py`, D-701) |
| Q.3a2 Reações R1/R2 3 e 4 estacas | Livro com exemplo numérico (Alonso, Velloso & Lopes, Campos, Bastos) | Aberto: o IBRACON só traz a fórmula de Schiel; os outros livros não vieram (D-208) |
| B3 assimétrico e carga lateral | CRSI 2015 | Já usado |
| B2 CEB-70 | Boletim 73 | Já usado |
| Pele | Araújo 2012 | Já usado |
