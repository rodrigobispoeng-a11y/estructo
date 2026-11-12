# Proposta — solver, dimensionamento e detalhamento de pilares

Versão 1 • 12/11/2026 • Fase U do ROADMAP, gate G10P, ADR-0011 (Aprovado), dúvidas D-220 a D-235.
Aceita pelo Eng. Rodrigo em 12/11/2026 (U.0; ADR-0011 aprovado às 09h35, Cuiabá).

Pedido do Eng. Rodrigo (12/11/2026, 08h35 em Cuiabá): resolver pilares pelos métodos clássicos (curvatura
aproximada, rigidez κ aproximada, diagrama N-M-1/r e método geral); tratar os esforços do pórtico, a segunda ordem e
os efeitos locais e localizados; dimensionar e detalhar a armadura; na edição de armadura, ter ferramentas para a
análise local das lâminas de pilares-parede; pilares-parede podem ser discretizados no modelador; ver as curvas e a
superfície de interação em 2D e 3D, de forma gráfica e bonita. O espírito é o mesmo dos blocos (Fase Q): analisar o
que existe, propor o melhor, comparar métodos entre si e dedicar tempo à análise antes do código pesado.

Este documento planeja. Nenhum número de pilar sai do Estructo antes de cada método ter teste com oráculo.

---

## 1. O que existe

### 1.1 Na família

Nenhum app da família dimensiona pilar. O que serve:

| Origem | O que tem | Uso no Estructo |
|---|---|---|
| FundaCalc `armadura.py` (595 linhas) | Flexão composta oblíqua de **seção circular** de estaca por faixas, parábola-retângulo só até C50, pivôs dos domínios (17.2), pior ângulo da linha neutra, cortante pelo modelo I, taxas e detalhamento da 18.4 | Oráculo cruzado do núcleo de seção (círculo); o inventário E.1 já pedia "não ter dois motores de flexão composta": as estacas passam a usar o núcleo do U.2 |
| SapataCalc `armacao.py`, `cad.py`, testes de arranque (`test_arranque_tracionado.py`) | Arranque do pilar na sapata, ancoragem, tração no arranque | Lado da fundação do contrato da seção 9; o detalhamento do pilar segue a referência Eberick |
| FNSvigas `viga.py` | Flexão simples e composta reta de vigas | Nada direto; os parâmetros de concreto acima de C50 ficam no núcleo novo e a viga pode migrar depois |
| Nokkentved / FundaCalc `blocos/` | Leitura de `ESFORCOS-ATUANTES` do TQS com a `Convencao` de sinais | Base da importação dos esforços de pilar do TQS (G04T) |

### 1.2 No Estructo

- Modelo: `Pilar` com formas Retangular, Em L, Em U, Circular, Poligonal e Perfil; `lances` por planta;
  `flambagem_x/y` (coeficientes de comprimento de flambagem), `pilar_parede` ("Não", "Inércia à torção não
  calculada", "aproximada", "Discretizado"), `nao_linearidade` ("Pilar", "Parede não fissurada", "fissurada"),
  vínculo de base com molas, cobrimento e fck por pilar.
- Pórtico (`analitico/portico.py`): **uma barra por lance**, nó no centroide da seção, mudança de seção por elo
  rígido, seção poligonal com J numérico (K.2e5a). A opção "Discretizado" ainda **não** gera nada: o pilar-parede vai
  ao pórtico como barra única. Isso é da frente Análise (seção 7).
- Solver linear (ADR-0009, S.2a e S.2b1): sem P-Delta ainda (G09). Os esforços do pórtico chegam aos pilares só
  depois do G04/G06; até lá, **esforços digitados ou importados do TQS** (G04T).
- Critérios: `inercia_pilares` (0,8) e o grupo "dimensionamento de pilares" sem chaves próprias ainda.

### 1.3 No TQS V22 (perfil de norma, resumo próprio)

O perfil `NBR-6118-2023.DAT` da instalação tem um grupo de pilares com: método dos momentos de 2ª ordem escolhido
por critério e separado para seção retangular e seção qualquer; esbeltez-limite dos processos aproximados (90), do
pilar-padrão com N-M-1/r (140) e dos efeitos localizados (35); parâmetros do processo iterativo (número de
iterações, tolerância, convergência, número de divisões da barra); vinculação do método geral; γf3 = 1,1; taxas
mínima (0,4 %) e máxima (8 %); taxa mínima de pilar-parede; relação entre lados para pilar-parede (5); espaçamento
máximo entre grampos (40 cm); "M1d,mín altera MB"; momento de 2ª ordem somado ao de 1ª na posição média do lance;
projeção da excentricidade no ponto médio; propagação de momentos externos nos processos aproximados; avaliação dos
efeitos locais em pilar-parede. A árvore de critérios (`NGERCRIT.DAT`) traz ainda: definição dos comprimentos
equivalentes, transformação de flexão composta oblíqua em normal, grampos, peso próprio, pilares-parede (esbeltez,
efeitos locais, porcentagem mínima de estribos) e seleção de bitolas no lance. Entre os perfis 2014 e 2023 só muda a
norma de pilares. Esses nomes viram a **lista de conferência** dos critérios de pilares do Estructo (U.1), com o
mesmo cuidado do inventário E.4: valores do TQS só como padrão de paridade, nunca como critério normativo.
O arquivo de critério por projeto (`PRJ-0000.INS`) é posicional e não documentado: não é decifrado.

### 1.4 Na NBR 6118:2023 com a Emenda 1:2026 (itens, resumo próprio)

| Tema | Item | O que muda no motor |
|---|---|---|
| Momento mínimo e envoltória mínima | 11.3.3.4.3 | M1d,mín = Nd (0,015 + 0,03 h) por direção; envoltória elíptica nas seções retangulares |
| Imperfeição local | 11.3.3.4.2 | Alternativa ao momento mínimo no método geral (θ1) |
| Efeitos globais, locais e localizados | 15.4 | Três camadas separadas no resultado; **Emenda 1 substitui a Figura 15.3** (parede isolada: locais e localizados; seções U e L/caixão: localizados) |
| NLF aproximada na análise global | 15.7.3 | **Emenda 1**: menos de quatro pavimentos com NSd < 0,1 Ac fcd pede avaliação específica da rigidez; vira aviso |
| Comprimento equivalente | 15.6 | le = min(l0 + h; l), por direção |
| Limite de esbeltez | 15.8.1 | **Emenda 1**: λ ≤ 200, salvo pouco comprimidos (Nd < 0,10 fcd Ac); λ > 90 pede fluência; faixas 90 e 140 dos métodos |
| Dispensa da 2ª ordem local | 15.8.2 | λ1 = (25 + 12,5 e1/h)/αb, entre 35 e 90; αb pelos quatro casos |
| Método geral | 15.8.3.2 | Barra discretizada, M-1/r real em cada seção, NLG não aproximada; obrigatório para λ > 140 |
| Curvatura aproximada | 15.8.3.3.2 | 1/r = 0,005/[h(ν + 0,5)] ≤ 0,005/h; Md,tot = αb M1d,A + Nd le²/10 · 1/r ≥ M1d,A |
| Rigidez κ aproximada | 15.8.3.3.3 | κ = 32 (1 + 5 Md,tot/(h Nd)) ν; solução direta (2º grau) ou iterativa |
| Pilar-padrão com N-M-1/r | 15.8.3.3.4 | λ ≤ 140; curvatura da seção crítica pelo diagrama da seção armada |
| Flexão oblíqua no pilar-padrão | 15.8.3.3.5 | λ ≤ 90 retangular: 2ª ordem por direção e verificação oblíqua |
| Fluência | 15.8.4 | Excentricidade adicional ecc para λ > 90 |
| Pilares-parede | 15.9.1 a 15.9.3 | Dispensa por lâmina (λi < 35 com le pelas bordas); processo aproximado por faixas ai = 3h ≤ 100 cm, para λi ≤ 90 |
| Diagramas e hipóteses de cálculo | 8.2.10.1, 8.3.6, 15.3.1, 17.2 | Parábola-retângulo com εc2, εcu e n até C90; 1,10 fcd na 2ª ordem e γf3; **Emenda 1 muda o 17.2.4.1** (forças concentradas no centroide só a menos de 10 % de h) |
| Flexão oblíqua aproximada | 17.2.5 | Fórmula de interação com expoente; fica como método de comparação |
| Taxas | 17.3.5.3 | ρmín = 0,15 Nd/(fyd Ac) ≥ 0,4 %; máximo 8 % com emendas |
| Detalhamento | 18.4, 18.5, 18.2.4 | φl ≥ 10 mm e ≤ b/8; espaçamentos; estribos e proteção contra flambagem (20 φt); pilar-parede: transversal mínima de placa ou 25 % da longitudinal |
| Dimensões mínimas | 13.2.3 | 19 cm; 14 a 19 cm com γn; área ≥ 360 cm² |
| Cortante e torção | 17.4, 17.5 | Verificação por lance e direção |

Os números acima são do texto da norma na pasta privada; o código cita o item e escreve a fórmula, sem copiar texto.

### 1.5 Referências enviadas em 12/11/2026 (pasta privada `privado/pilares-referencias/`)

- **Kimura, A. E., *Pilares de Concreto Armado*, 2021** (apostila do curso Master em Pilares; o autor é da TQS).
  Tem 28 exemplos resolvidos à mão e no sistema computacional, quase todos com a resposta: diagramas de interação
  (Ex. 1 e 2), esbeltez e αb (Ex. 5), curvatura aproximada (Ex. 6), κ iterativo e direto (Ex. 8 e 9),
  N-M-1/r e EIsec (Ex. 10 a 13), método geral (Ex. 14 a 16), exemplos dos *Comentários Técnicos da NB-1* do
  IBRACON (Ex. 17, 24, 25), flexão composta oblíqua pelos quatro métodos (Ex. 20), envoltória mínima (Ex. 21 a 24),
  pilar-parede por faixas (Ex. 25 e 26) e **modelo com malha** de pilar em U (Ex. 27 e 28), além de estaca de seção
  variável com pórtico NLFG e pilares com sóculo. **Não é oráculo** (orientação do Eng. Rodrigo em 12/11/2026, 09h04:
  exemplo resolvido pode conter erro, e a própria apostila avisa isso): serve de **comparação informativa** e de roteiro;
  divergência vira investigação registrada, nunca falha de teste nem ajuste do código.
- Portela, E., aulas 1 (detalhamento, aspectos gerais) e 2 (cálculo pelo pilar-padrão): roteiro e quadro de
  aplicabilidade dos métodos; base do "Por quê?" e do roteiro do memorial.

Tudo isso é material de terceiros: fica fora do repositório.

### 1.6 Hierarquia dos oráculos (D-235)

1. **Solução analítica fechada escrita no teste**: seção só de concreto ou só de aço, retângulo num domínio com a
   integral à mão, Euler e coluna senoidal elástica, viga-coluna elástica com momento nas pontas (fórmula da
   amplificação), equilíbrio e simetria.
2. **Norma aplicada à mão no teste**: as expressões fechadas da 15.8.2, 15.8.3.3.2, 15.8.3.3.3, 11.3.3.4.3 e 15.9.3,
   passo a passo, com os números escritos.
3. **Bibliografia técnica consolidada** com autor, edição e página (livros editados e normas comentadas; a lista sai no
   U.1 e é aprovada pelo Eng. Rodrigo antes de virar teste).
4. **Ensaios publicados** de pilares (carga de ruptura medida), para o método geral.
5. **Comparação informativa, sem poder de reprovar**: apostila de Kimura, aulas, TQS (este tem protocolo próprio, seção
   19 do PLANEJAMENTO) e consistência entre os métodos do próprio Estructo.

### 1.7 Bibliografia proposta para oráculo (D-235, aguarda aprovação)

Só entra em teste como oráculo depois do aceite do Eng. Rodrigo; cada caso com edição e página no próprio teste.

| Fonte | Para quê |
|---|---|
| Timoshenko e Gere, *Theory of Elastic Stability*, 2ª ed. | Euler, viga-coluna elástica, amplificação de momentos (P4 elástico) |
| Fusco, P. B., *Estruturas de Concreto: Solicitações Normais*, LTC | Domínios, flexão composta e oblíqua, 2ª ordem (U.3 a U.6) |
| Fusco, P. B., *Técnica de Armar as Estruturas de Concreto*, Pini | Detalhamento de pilares (U.13) |
| Carvalho e Pinheiro, *Cálculo e Detalhamento de Estruturas Usuais de Concreto Armado*, vol. 2, Pini | Pilar-padrão, exemplos com a NBR 6118 (U.6) |
| IBRACON, *Comentários Técnicos e Exemplos de Aplicação da NB-1* | Exemplos dos autores da norma (U.5, U.6, U.11) |
| Ábacos de flexão composta oblíqua (Venturini; Pinheiro, EESC-USP; Montoya) | Superfície e curvas (U.3) |
| França, R. L. S., tese de doutorado (EPUSP, 1991) e dissertação (1984) | N-M-1/r, flexão oblíqua, 2ª ordem (U.4, U.7) |
| MacGregor e Wight, *Reinforced Concrete: Mechanics and Design* | Esbeltez, pilares-parede (U.7, U.11) |
| Ensaios publicados de pilares esbeltos (Kim e Yang, 1995; Claeson e Gylltoft, 1998; outros a listar com os dados) | Carga de ruptura medida contra o método geral (U.7) |

---

## 2. Arquitetura em camadas

```
esforços (pórtico próprio, TQS importado ou digitado) ─┐
                                                       ▼
 seção (U.2–U.4)  →  lance isolado: esbeltez, 1ª e 2ª ordem locais por vários métodos (U.5–U.8)
        │                       │
        │                       └→ pilar-parede: lâminas, faixas, malha (U.11)
        ▼
 dimensionamento por lance e combinação (U.10)  →  detalhamento pelas pranchas do escritório (U.13)
        │
        └→ visualizador: superfície 3D, curvas 2D, deformada, comparação (U.12)
```

O núcleo da seção é **comum**: pilares, estacas (FundaCalc), arranques nos blocos (Fase Q) e, depois, vigas em
flexão composta usam o mesmo motor. Por isso ele fica em `estructo/concreto/secao/` e os pilares em
`estructo/pilares/` (ADR-0011).

---

## 3. Núcleo da seção (U.2 a U.4)

### 3.1 Geometria e materiais

- Seção = um ou mais polígonos com furos (retangular, L, U, caixão, circular por polígono fino, poligonal livre e a
  seção do pilar-parede inteira), barras como pontos com área e aço; mesmo sistema local do `LancePilar` e eixos
  principais calculados (o pórtico usa o v_ref do ADR-0009; a seção sabe girar entre os dois).
- Concreto de C20 a C90 pela 8.2.10.1 (εc2, εcu e n por fck, fator αc); três diagramas: **ELU da seção**
  (0,85 fcd, parábola-retângulo), **2ª ordem** (1,10 fcd e γf3, 15.3.1) e **retangular simplificado** (λ e αc) só
  como comparação. Aço CA-25, CA-50 e CA-60 bilinear (8.3.6), tração e compressão.

### 3.2 Integração: dois caminhos que se conferem

1. **Analítica (projeto)**: o polígono é cortado pelas retas de deformação εc2 e εcu e pela linha neutra
   (pyclipper ou recorte próprio); em cada trecho a tensão é polinômio da distância à linha neutra e a integral
   sobre o polígono sai exata pelo teorema de Green. Dá N, Mx, My e a **matriz tangente** (∂/∂ε0, ∂/∂κx, ∂/∂κy) para o
   Newton. Rápida e sem erro de discretização.
2. **Fibras (conferência)**: malha de quadrados ou triângulos com refinamento; tem de convergir para a analítica
   (teste de convergência com a malha, como o dos blocos).

### 3.3 Problemas resolvidos sobre a seção

- **Equilíbrio**: dado (N, Mx, My), achar o plano de deformação (ε0, κx, κy) por Newton com busca linear; serve à
  verificação, ao M-1/r e ao método geral.
- **ELU**: plano de ruína pelos pivôs dos domínios (17.2.2) varrendo ângulo e profundidade da linha neutra →
  **superfície de interação** (N, Mx, My), **curva Mx-My** num N dado, **curva N-M** num ângulo dado.
- **Fator de segurança** de cada combinação contra a superfície por três definições, todas mostradas: N constante
  (a usual no projeto), raio a partir da origem e raio a partir do ponto de 1ª ordem. O aproveitamento de projeto
  usa a de N constante (D-224).
- **Momento-curvatura** N-M-1/r em qualquer direção (flexão oblíqua inclusive: dado N e a direção do momento,
  acha o vetor curvatura), com a **rigidez secante EIsec** e o **κ** extraídos pela reta da Figura 15.1
  (15.3.1), como no Ex. 10 a 13 do Kimura.

### 3.4 Oráculos do núcleo

Casos fechados escritos no teste (seção só de concreto em compressão centrada; só aço em tração; retângulo em cada
domínio com a integral à mão; parábola-retângulo de C20 a C90 contra a integral simbólica), simetria (Mx ↔ My no
quadrado), invariância por rotação da seção e convergência das fibras para a integração analítica. Ábacos de livro
consolidado entram se aprovados na lista do U.1. Comparação informativa: Kimura Ex. 1 e 2 e a seção circular do
FundaCalc.

---

## 4. Lance isolado: esbeltez e 2ª ordem local (U.5 a U.8)

### 4.1 Entradas do lance

Comprimento, le por direção (15.6, com os coeficientes `flambagem_x/y` do modelo; balanço com le = 2l), seção e armadura (constantes ou variáveis no lance), esforços **por combinação com vetor
concomitante** no topo, na base e nas estações intermediárias (cargas no meio do lance, momento externo propagado),
a parcela quase permanente de N (fluência) e o que a análise global **já cobriu** (γz aplicado, P-Δ, P-δ), para não
duplicar (PLANEJAMENTO 6.5).

### 4.2 Métodos (todos sobre a mesma entrada; o de projeto é critério)

| Código | Método | Item | Domínio | Saída |
|---|---|---|---|---|
| P0 | Dispensa: λ ≤ λ1 | 15.8.2 | qualquer | M1d e M1d,mín, sem M2 |
| P1 | Pilar-padrão com curvatura aproximada | 15.8.3.3.2 | λ ≤ 90, seção e armadura constantes e simétricas | Md,tot por direção |
| P2a | Pilar-padrão com κ aproximado, iterativo | 15.8.3.3.3 | λ ≤ 90, retangular | Md,tot, iterações |
| P2b | Pilar-padrão com κ aproximado, solução direta | 15.8.3.3.3 | idem | Md,tot (raiz da equação do 2º grau) |
| P3 | Pilar-padrão acoplado a N-M-1/r | 15.8.3.3.4 | λ ≤ 140 | Md,tot com a curvatura real da seção armada |
| P4 | Método geral | 15.8.3.2 | qualquer (obrigatório λ > 140) | deformada, M ao longo do lance, carga-limite, convergência |
| P5 | Flexão oblíqua aproximada | 17.2.5 e 15.8.3.3.5 | retangular | aproveitamento pela fórmula de interação |

Notas de engenharia:

- **2ª ordem oblíqua**: P1 a P3 calculam cada direção e verificam a seção na oblíqua (15.8.3.3.5); P3 e P4 também
  em formulação vetorial (curvatura e deformada nas duas direções juntas), que é o que mostra a diferença entre a
  "oblíqua simplificada" e a real (Ex. 20 do Kimura; D-222).
- **Seções de verificação**: topo, base e a seção intermediária com αb M1d,A + M2 (e o máximo de 1ª ordem
  propagado, se a carga no lance o puser em outro lugar), cada uma com a combinação que a governa (D-226).
- **Momento mínimo** por direção e **envoltória mínima** elíptica (11.3.3.4.3), com a opção "M1d,mín altera MB"
  explícita (o TQS tem esse critério; a leitura da norma fica na D-227).
- **Fluência** (15.8.4) para λ > 90: φ e a parcela quase permanente por combinação, ecc somada a e1 (D-229).
- **Método geral (P4)**: elemento de barra próprio, não linear físico (seção do U.2, diagrama de 2ª ordem) e
  geométrico (formulação corrotacional 3D, pequenas deformações, rotações moderadas), com n elementos por lance;
  imperfeição pela 11.3.3.4.2 **ou** momento mínimo; vínculos do lance (articulado, engastado, molas do pórtico);
  Newton-Raphson com controle de carga e **comprimento de arco** para achar a carga-limite (perda de estabilidade
  aparece como fator de carga < 1, não como "não convergiu"); γf3 pela 15.3.1. Resultado: deformada, M1, M2 e Md,tot
  em cada estação, curva carga-deslocamento e histórico de convergência.
- **Convergência do método geral**: n = 4, 8, 16, 32 elementos e extrapolação de Richardson; tolerâncias normalizadas
  (força e momento com escala, PLANEJAMENTO 6.6); não converge → bloqueia o dimensionamento daquela combinação.

**Método de projeto nos critérios de pilares (D-220, respondida em 12/11/2026)**: um grupo próprio na Central de
critérios, com uma linha por situação (λ ≤ 90 retangular, λ ≤ 90 outras seções, 90 < λ ≤ 140, λ > 140) e, em cada
uma, a lista só dos métodos válidos para ela, o padrão (κ iterativo; N-M-1/r; N-M-1/r; método geral) e o item da
norma que define o domínio; sobrescrita por edifício e por pilar como nos outros critérios (7.2), com o método usado
sempre escrito no resultado.

### 4.3 Quadro comparativo

Para cada lance, seção e combinação: Md,tot e aproveitamento por P1, P2a, P2b, P3, P4 e P5, a razão entre cada um e
o P4, o método de projeto (critério) e por que os outros estão fora do domínio, quando estiverem. É o mesmo desenho
do quadro de métodos dos blocos (ADR-0010 D): o resultado de comparação nunca vai ao memorial como valor de projeto.

### 4.4 Oráculos

Oráculos: as expressões da norma aplicadas à mão no teste (λ1 e αb, P1, P2a, P2b, momento mínimo e envoltória);
Euler (elástico, sem NLF) para o P4 com carga-limite = π²EI/le², viga-coluna elástica com momento nas pontas e
pilar-padrão senoidal; ensaios publicados de pilares esbeltos para o P4 (lista no U.1); livros consolidados aprovados
no U.1. Consistência P3 ≈ P4 dentro do domínio do P3 (tolerância aprovada antes, D-230). Comparação informativa,
sem poder de reprovar: Kimura Ex. 5 a 24 (inclusive os dos Comentários da NB-1 que a apostila reproduz).

---

## 5. Esforços do pórtico e camadas de 2ª ordem (U.9)

- **Origem declarada** em cada esforço: digitado, importado do TQS (G04T, leitor de esforços de pilares) ou
  processamento do Estructo (G04/G06/G07/G09). Natureza característica ou de cálculo registrada, sem dupla majoração
  (6.4).
- **Global**: γz (0,95 γz nos horizontais, 15.7.2) ou P-Δ, vindos da análise (G09); a frente de pilares só lê o que
  foi coberto. **Local**: a deste documento. **Localizado**: pilar-parede (seção 6).
- **Combinações**: o motor de pilares recebe as combinações já montadas (G06) com o vetor concomitante; não gera
  combinação própria. Até o G06, combinações digitadas ou do TQS.
- Pavimentos tipo: cada ocorrência com seus esforços (6.7).

---

## 6. Pilares-parede e lâminas (U.11)

O pedido destaca as ferramentas de análise local de lâminas na edição de armadura. Proposta em três níveis, todos
sobre a mesma seção:

1. **Seção inteira**: verificação da flexão composta oblíqua com a superfície de interação da seção completa
   (L, U, caixão), mais a 2ª ordem local do lance quando couber.
2. **Lâminas e faixas pela norma (15.9.2 e 15.9.3)**: a seção é decomposta em lâminas (automático pelo eixo médio
   dos trechos retangulares, editável); cada lâmina tem le pelas bordas (livre, vinculada a outra lâmina) e
   λi = 3,46 lei/hi; dispensa se λi < 35 com base e topo travados; senão, faixas ai = 3h ≤ 100 cm, esforços
   decompostos por tensão linear na seção e cada faixa tratada como pilar isolado (P1 a P4), com M1d,mín só na
   direção menos rígida (roteiro de Kimura Ex. 25 e 26, só comparação).
3. **Modelo com malha (método geral aplicado à parede)**: as faixas viram barras longitudinais ligadas por barras
   transversais (o "modelo com malha" que o Kimura descreve, Ex. 27 e 28), com a rigidez secante de cada faixa pelo
   seu N-M-1/r e solução iterativa do conjunto; dá também os esforços transversais (N, M, V) para os estribos da
   18.5. Corrige a principal crítica ao processo da norma (faixas independentes), e é por isso que entra como método
   de projeto opcional e não só de comparação (D-225).

**Ferramentas na edição de armadura (com a Fase P)**: mostrar lâminas e faixas sobre a seção, editar cortes e
bordas, ver por faixa N, M1, M2 e aproveitamento em cores, ver a deformada da malha em 3D, trocar a armadura de uma
faixa e ver a verificação refeita na hora.

**Discretizado no modelador**: quando o pilar estiver com `pilar_parede = "Discretizado"`, o gerador do pórtico (frente
Análise) troca a barra única por lâminas (barras verticais por lâmina ligadas por elos ou barras horizontais em cada
nível, ou casca quando houver); os esforços por lâmina vêm direto do pórtico e o nível 2/3 usa esses esforços em vez
da decomposição linear. A geometria das lâminas é a **mesma** nos dois lados (um objeto do domínio, `LaminaPilar`),
para o gerador e o dimensionamento não discordarem. Isso se combina com a frente Análise antes do U.11c (D-232).

---

## 7. Dimensionamento (U.10)

- Por lance, seção e combinação: armadura requerida pelo arranjo escolhido, aproveitamento e combinação crítica.
- **Arranjos**: catálogo de distribuições (barras por face, simétricas e não simétricas, cantos de L e U, barras em
  pilar-parede por faixa) + bitolas permitidas; busca do arranjo de menor peso que passa em todas as combinações, com
  as regras da 18.4 (φ, espaçamentos livre e máximo, número mínimo por canto e em seção circular) e taxas da
  17.3.5.3 (inclusive na emenda); **seleção no lance** para uniformizar com o lance de cima e de baixo (como o critério
  de seleção de bitolas do TQS, D-228).
- Cortante (17.4) e torção (17.5) por direção, estribos e grampos (18.4.3 e 18.2.4), dimensões mínimas e γn
  (13.2.3), λ ≤ 200 (Emenda 1).
- "Por quê?" em cada resultado: método, combinação, seção, item da norma.

---

## 8. Visualização (U.12): "gráfica e bonita"

- **Superfície de interação 3D** (VTK, ADR-0005): malha suave (N, Mx, My) com sombreamento e transparência, cor
  pelo N ou pelo ângulo; as combinações como esferas verdes (dentro) e vermelhas (fora); para cada combinação, a
  **seta de 1ª para 2ª ordem** (M1 → Md,tot), mostrando quanto a esbeltez empurra o ponto para a superfície; plano de
  corte no Nd com a curva Mx-My destacada; troca de método em um clique para ver o ponto andar.
- **Curvas 2D**: Mx-My no Nd (com todas as combinações e a envoltória mínima elíptica), N-M em cada direção, N-M-1/r
  com a reta secante e o κ, deformada e momentos 1ª/2ª ordem ao longo do lance, curva carga-deslocamento do método
  geral, convergência por iteração e por refinamento, e o quadro de métodos em barras.
- **Seção**: concreto, barras, linha neutra, zonas comprimidas e tracionadas, tensões em cores; no pilar-parede,
  lâminas e faixas pelo aproveitamento.
- 2D interativo com pyqtgraph (MIT) ou desenho próprio sobre o núcleo 2D da Fase P (ADR-0011 E); o mesmo desenho sai
  em SVG/PDF para o memorial (D-233). QtCharts fica fora (GPL ou licença comercial do Qt).

---

## 9. Contrato de dados (resumo; o formal entra no U.9)

**Entrada `PilarEntrada`** (kN, m, kPa, MPa, graus): lance (id, comprimento, le por direção, vínculos, molas),
seção (polígonos locais, rotação, ponto de inserção), materiais e cobrimento, armadura (barras: posição local,
bitola, aço), esforços por combinação e estação, efeitos já cobertos, critérios (métodos, limites, tolerâncias).

**Esforços por combinação** (`EsforcoPilar`): pilar, lance, estação (base, topo, intermediária com a cota),
combinação (id estável, estado limite, natureza), N, Vx, Vy, Mx, My, T **simultâneos**, nos eixos **globais** e nos
principais da seção, em kN e kN·m, com a origem (digitado, TQS, Estructo) e a convenção escrita (D-234): N > 0 compressão no
motor de pilares; momentos pela regra da mão direita nos eixos globais; a conversão a partir do solver (convenção do
ADR-0009) acontece na borda, com teste de sinal.

**Para os blocos e sapatas (Fase Q)**: na base do primeiro lance, os esforços que o pilar aplica na fundação, por
combinação ELU e também característicos e frequentes (pedido da frente de blocos), e o **arranque**: barras
(posição local, bitola, aço), gancho, e por combinação crítica se a barra está tracionada ou comprimida e a razão
As,calc/As,ef da 9.4.2.5, porque a ancoragem do arranque costuma definir a altura do bloco.

**Resultado `PilarResultado`**: por método, seção e combinação: M1, M2, Md,tot, aproveitamento, armadura requerida;
superfície e curvas (malhas para a tela); deformada e convergência do P4; lâminas e faixas; arranjo adotado;
verificações com item da norma e "Por quê?".

---

## 10. Detalhamento (U.13 e U.14)

- Referência: as **pranchas de pilares do escritório** (D-231, decisão de 12/11/2026, substituem o Eberick), com o
  ferro inteligente da Fase P (barra, distribuição e representação separadas, tabela e resumo ligados): um pilar ou
  grupo de pilares iguais por coluna, lances empilhados do bloco ao último teto, seção 1:25 com barras, estribos e
  grampos cotados, elevação 1:50 com barras corridas, emendas e arranque, quadro de detalhes construtivos (ganchos,
  traspasse, variação de seção com engarrafamento ou ancoragem de cima para baixo, estribos na interseção com vigas),
  notas, tabela de cobrimentos, tabela de ferros e resumo de aço. Casos de aceite da 11.4.
- Longitudinais com emenda por traspasse no pavimento (9.5.2, compressão e tração), arranque na fundação ligado ao
  contrato com blocos e sapatas, mudanças de seção, último lance; estribos, grampos e estribos suplementares pela
  regra dos 20 φt; pilar-parede com a transversal da 18.5.
- 3D com geometria realista e interferências com vigas (12, 12.3).
- DXF fiel às pranchas do escritório (D-231).

---

## 11. Fases (ROADMAP, Fase U; gate G10P)

A Fase U **pode começar já**, sem esperar o solver do pórtico: o núcleo da seção e o lance isolado com esforços
digitados não dependem de nada. Esforços próprios entram depois do G04/G06/G09; os do TQS, com o G04T.

U.0 aceite → U.1 referências → U.2 materiais e integração → U.3 ELU e superfície → U.4 M-1/r → U.5 esbeltez →
U.6 P1, P2, P3 → U.7 P4 → U.8 comparação → U.9 contrato e esforços → U.10 dimensionamento → U.11 pilar-parede →
U.12 visualizador → U.13 detalhamento → U.14 edição de armadura → U.15 memorial → U.16 aceite do G10P.

---

## 12. Riscos

- Tempo do método geral em todos os pilares de um edifício grande: medir no U.7 (meta provisória: lance usual em
  menos de 0,5 s; D-221 propõe método geral só onde é obrigatório ou pedido).
- Paridade com o TQS depende do mesmo método e dos mesmos critérios (γf3, M1d,mín altera MB, comprimento
  equivalente): mapear antes de comparar, como no CT-C.
- Pilar-parede discretizado depende da frente Análise; até lá, decomposição linear.
- Detalhamento depende da Fase P (P.3g, P.5) e das pranchas do escritório.
