# Estructo: análise crítica do planejamento v0.4 e da especificação 1.0

**05/11/2026.** Revisão de `PLANEJAMENTO.md` (v0.4) e de `Arquitetura integrada de análise estrutural.md` (v1.0), avaliados contra os cinco objetivos finais declarados pelo Eng. Rodrigo. Nada foi implementado. Os complementos propostos já estão incorporados no documento único `PLANEJAMENTO.md` v0.5, nesta mesma pasta.

---

## 1. Resumo em cinco linhas

1. Os dois documentos são tecnicamente sólidos na **análise** (contratos, snapshots, invalidação, IV/VI, concomitância, convergência). É a parte mais madura.
2. Três dos cinco objetivos finais **não têm gate nem caso de aceite**: lançamento por pavimento com 3D simultâneo, colisão de armaduras e eficiência de pranchas de formas/armaduras. Eles aparecem como intenção, não como entrega verificável.
3. O caminho crítico atual leva **G00 → G09 (análise global validada contra o TQS) antes de qualquer dimensionamento integrado (G10)**. Para uma equipe pequena isso significa muito tempo sem nenhum produto utilizável.
4. O inventário de reaproveitamento **deixou de fora o que já existe de integração com o TQS** (CalcPunc lê GREANA, planta de formas DXF e negativas do PavPlus; Nokkentved lê esforços do TQS; CalcPunc exporta para o editor de armação do TQS) e a **protensão que já existe no FNSvigas**. Isso muda a estratégia possível.
5. Falta uma decisão de produto anterior a todas as outras: **o Estructo substitui o TQS ou trabalha junto com ele no começo?** Essa resposta reordena todo o roadmap. Deixei essa pergunta num cartão de decisão.

---

## 2. Avaliação contra os cinco objetivos finais

Escala: **Coberto** (há requisito, caso e gate), **Parcial** (há requisito, falta caso ou gate), **Lacuna** (só intenção).

| Objetivo | Situação | O que existe | O que falta |
|---|---|---|---|
| 1. Robustez e segurança do TQS | **Parcial (forte na análise, fraco no resto)** | Protocolo VAL-00 a VAL-07, CT-01 a CT-18, snapshots imutáveis, bloqueio por não convergência, invalidação por dependência | Catálogo de verificações de consistência com severidade; critérios transparentes como objeto (não só "ENT-06"); explicação por resultado; memorial por elemento; incêndio (NBR 15200) e durabilidade (classe de agressividade → cobrimento) ausentes; política de responsabilidade técnica e travas de emissão |
| 2. 3D simultâneo ao lançamento | **Lacuna** | Contrato de interação 3.3 (seleção sincronizada); Fase 5 "Modelagem de pavimento" | Nenhum gate cobre o modelador de pavimento; nenhuma métrica de **latência edição→3D**; não está definido se o 3D mostra o pavimento ativo, o edifício inteiro ou ambos; sem regras de lançamento (capturas, replicação de pavimento tipo) com aceite |
| 3. Visualizador fluido como Trimble Connect | **Parcial** | Metas 60 fps / 100 ms, cargas de 1k/10k/100k barras, p95/p99 | Hardware de referência não definido; técnica de seleção de barras finas (picking por GPU) não especificada; métrica de atualização incremental; a alternativa "embutir Trimble" continua aberta, mas é incompatível com edição ao vivo e com uso offline |
| 4. Pranchas com eficiência Revit | **Parcial (mecânica descrita, produto não)** | Modelo/Vista/Folha, templates, viewports vivos, cotas associativas, estados de emissão | Nenhum caso de aceite de **planta de formas** nem de **prancha de armação de vigas/lajes**; motor vetorial 2D não decidido (é o item mais caro do objetivo); normas de desenho (NBR 7191 e afins) não citadas; formatos (DWG?) e padrão de plotagem do escritório não definidos; métrica de eficiência (tempo até prancha emitida) ausente |
| 5. Armaduras realistas, colisão, critérios transparentes | **Parcial** | Curva exata reta+arco, convenções de comprimento, reconciliação B/U/N, estados gerada→aprovada | **Colisão sem especificação nem gate**; diâmetro envolvente (nervuras) vs nominal não decidido; regras de espaçamento e de pino de dobramento não ligadas ao detector; região de nó viga-pilar (o pior caso real) não tem caso; "critérios transparentes" não tem tela nem contrato |

---

## 3. Inconsistências entre os dois documentos

| # | Ponto | PLANEJAMENTO v0.4 | Especificação 1.0 | Efeito |
|---|---|---|---|---|
| I-1 | Sequência | Fases 0–10: vigas integradas (6) **antes** da análise global (7) | Gates: análise global G04–G09 **antes** do dimensionamento integrado (G10) | O texto diz que os gates prevalecem, mas a tabela de fases continua a mostrar outra ordem. Quem ler só o planejamento segue a ordem errada. Precisa de uma tabela única fase↔gate. |
| I-2 | Modelador de pavimento | Fase 5, aceite "pavimento completo editável sem divergência" | Não há gate. ENT-03 e 1.3 descrevem regras, sem aceite | O objetivo 2 fica sem dono. |
| I-3 | Colisão | P1 "Detecção geométrica de interferências e relatórios" | Citada em 4.1 ("conferir interferências"); nenhum CT e nenhum gate | Objetivo 5 sem dono. |
| I-4 | Detalhamento de pilares (Eberick) | P1, com casos de aceitação a desenvolver | G11 genérico ("edição inteligente e produção") | Os casos de pilar listados no planejamento (lance simples, emendas, mudança de seção…) não estão no CT. |
| I-5 | Shell e visualizador | Fases 1 e 2 separadas | G02 único | Menor; só alinhar nomes. |
| I-6 | Reaproveitamento | ProCalc "precisa de inventário"; protensão sem origem | "ProCalc não demonstra motor de protensão" | O FNSvigas já tem `protensao_calculo.py`, `protensao_ifc.py`, `protensao_dxf.py`, `protensao_3d.py` e `protensao_editor.py`. Os dois documentos ignoram isso. |
| I-7 | Integração com TQS | "A integração não dependerá de decifrar arquivos proprietários" | Idem | Correto, mas não registra que a família já lê saídas **textuais documentadas** do TQS (GREANA01.LST, ESFORCOS-ATUANTES, DXF de formas) e escreve para o editor de armação via Python (MACICOS.PY/PavPlus). É a base pronta para extrair baselines e para um modo "companheiro do TQS". |
| I-8 | Unidades | Fase 3 "especificar contratos e unidades" | "Sistema canônico será decidido por ADR" | Decisão adiada demais. Os motores legados usam tf/cm, kN/cm, N/mm, kN/m. Recomendo decidir já no G00 (proposta: SI coerente kN·m na análise, mm na geometria de armadura). |
| I-9 | Pilha | "Python/PySide6 hipótese inicial apoiada pelo código existente" | Idem | O código existente é **Streamlit** (web), não PySide6. Só os motores de cálculo são reaproveitáveis; nenhuma tela, nenhum padrão de interação. A frase cria uma expectativa de reuso de interface que não existe. |
| I-10 | Trimble | Alternativa de embutir o visualizador oficial ainda aberta | Idem | Embutir exige modelo hospedado na nuvem Trimble, autenticação e licença; não serve para atualizar barras a cada edição. Deveria sair do caminho crítico e ficar só como verificador externo de IFC. |

---

## 4. Riscos principais, por ordem de gravidade

### R1. Escopo de décadas com capacidade de uma pessoa
O TQS é fruto de mais de 35 anos de uma equipe dedicada; o Revit, de centenas de desenvolvedores; o Trimble Connect, idem. O planejamento pede paridade com os três ao mesmo tempo, e o primeiro dimensionamento integrado só chega no G10. **Sem uma escada de versões que entregue valor cedo, o projeto corre o risco de morrer na fase de fundação.** Proposta: releases R0–R5 com valor próprio cada uma (seção 2 do PLANEJAMENTO v0.5).

### R2. "Paridade com o TQS" sem acesso às calibrações internas
Os resultados do TQS dependem de critérios internos: flexibilização das ligações viga-pilar, multiplicador axial dos pilares (MULAXI), divisor de inércia à torção, redutores de rigidez ELU/ELS, largura das barras de grelha, tratamento dos apoios de laje em pilar. Muitos são parâmetros editáveis nos critérios do TQS, mas nem todos estão documentados com a fórmula. Consequência: no Modelo VI e em grelhas, diferenças de 5 % a 15 % em esforços locais podem ser **idealização, não erro**. O plano já reconhece "calibrações não publicadas" como risco, mas não tem estratégia. Proposta: casos **calibradores** (CT-C) feitos para isolar um parâmetro TQS por vez, antes dos casos de edifício.

### R3. O motor de desenho 2D é o maior custo escondido
A eficiência "tipo Revit" depende de: linhas ocultas, hachuras, cotas associativas, textos sem sobreposição, montagem automática de folhas, tabelas, penas/espessuras e exportação. Isso é um CAD vetorial. O plano lista "motor CAD 2D" só como decisão aberta. Esse item merece um gate próprio (G-DOC), com protótipo comparado entre opções (QGraphicsScene próprio, ezdxf como modelo + render próprio, ou um kernel C++ como Open CASCADE para HLR).

### R4. Colisão de armaduras tratada como subproduto
Colisão é o diferencial mais visível do objetivo 5 e o que o TQS e o Eberick **não fazem bem**. Precisa de modelo geométrico próprio (cápsulas e toros, não malhas), regras normativas ligadas, classificação de severidade e caso de nó viga-pilar. Hoje não tem nada disso.

### R5. Pilha Python para visualização e solver em escala
Python serve muito bem para o domínio, os contratos e a orquestração. Os gargalos previsíveis são: montagem de matriz em Modelo VI (centenas de milhares de graus de liberdade), detecção de colisão em 100 mil barras e renderização. O plano admite "componentes compilados para gargalos medidos". Recomendo definir **já** as fronteiras onde isso entra (solver esparso, BVH de colisão, renderer) para que os contratos nasçam com arrays, não com objetos Python por barra.

### R6. Licenças de terceiros num produto comercial
OpenSees tem licença própria com restrições de uso comercial; CalculiX e Code_Aster são GPL (uso por processo externo é viável, incorporar não); PySide6 é LGPL (ok com cuidado). O plano cita OpenSees como referência técnica, o que é correto, mas convém registrar que **não será incorporado** sem análise de licença. O mesmo vale para o EULA do TQS: usar resultados para validação interna é normal; publicar comparações nominais com o TQS no site precisa de cuidado.

### R7. Deriva documental
O planejamento foi de v0.1 a v0.4 no mesmo dia e a especificação tem 60 KB. Isso é ótimo como visão, mas vira risco quando cada iteração de agente reescreve o documento. Proposta: congelar a visão, mover decisões para um registro de decisões (D-xx/ADR, como o FNSvigas já faz) e manter o roadmap curto.

---

## 5. Pontos fortes que devem ser preservados

- Separação físico / analítico / malha / barras / vistas, com identidade persistente e associação muitos-para-muitos.
- Snapshot imutável por execução e invalidação por dependência real (tabela 3.2 da especificação). É exatamente o que dá a sensação de "segurança do TQS".
- Envoltória com vetor concomitante e dimensionamento por estados simultâneos.
- "Não convergiu bloqueia o dimensionamento" e "mola artificial não libera resultado".
- Reconciliação B/U/N das armaduras editadas. É melhor do que o comportamento documentado do Editor Rápido do TQS.
- Métrica |E − T| ≤ atol + rtol·escala por grandeza, com classificação da divergência.
- Comprimento de barra a partir da curva exata, nunca da malha.

---

## 6. Lacunas técnicas específicas

### 6.1 Robustez e critérios transparentes
- **Catálogo de verificações de consistência** com códigos, severidade (grave bloqueia o processamento, média exige reconhecimento, leve só informa), localização no modelo e ação sugerida. O TQS tem isso e é a base da confiança do usuário.
- **Critério como objeto**: identificador, valor, padrão, faixa válida, unidade, item da norma, escopo (escritório, edifício, pavimento, elemento), quem alterou e quando, e quais resultados ele afeta.
- **"Por quê?" em todo número**: clicar numa armadura requerida mostra combinação governante, esforços concomitantes, critério usado, fórmula com item da norma e valores intermediários. É a transparência que o TQS dá em relatórios e que a família já faz bem nos memoriais em PDF.
- **Memorial por elemento** gerado do mesmo rastreamento (a família tem o padrão `PADRAO-MEMORIAL-PDF`).
- **Normas ausentes**: NBR 15200 (incêndio, TRRF, cobrimentos e dimensões mínimas), classe de agressividade e cobrimento nominal da NBR 6118 como dado do projeto, NBR 7480 (bitolas e massas), NBR 7191 (desenho de armaduras), NBR 14931 (execução, usada em regras construtivas), NBR 15421 (sismo, se for aplicável). Edições a confirmar no texto.

### 6.2 Lançamento com 3D simultâneo
- Definir os três modos do 3D ao lado da planta: pavimento ativo isolado, pavimento ativo + vizinhos esmaecidos, edifício inteiro.
- Métrica nova: **latência edição→3D** (do soltar do mouse até a imagem atualizada) com meta provisória de 100 ms para um elemento e 500 ms para replicar um pavimento tipo.
- Prévia "fantasma" no 3D durante o arraste, antes de confirmar.
- Pavimento tipo com ocorrências: editar o tipo atualiza as ocorrências no 3D sem duplicar dados.
- O 3D deve mostrar também os **problemas** do Verificar (elemento órfão, pilar sem apoio) como marcadores, não só a geometria.

### 6.3 Visualizador
- Seleção por **buffer de IDs na GPU** (picking por cor), não por raio contra malha. É o que torna confiável selecionar uma barra de 5 mm entre 40 sobrepostas.
- Barras representadas por instâncias de cilindro por segmento e toro por dobra, com LOD que vira linha grossa à distância.
- Atualização por diferença (apagar/criar/alterar objetos), nunca reconstrução da cena.
- Definir o **hardware de referência agora**: o notebook do Rodrigo e uma máquina de escritório típica.

### 6.4 Pranchas
- Casos de aceite de **planta de formas** (cotas de eixos e elementos, títulos V12 15×50, níveis, rebaixos, furos, cortes indicados) e de **pranchas de armação** de viga contínua, pilar (Eberick) e laje (positivas, negativas, cortes).
- Montagem automática de folha (empacotamento de vistas, respeitando posições travadas).
- Tabela de aço e resumo por bitola por prancha e por obra.
- Métrica de eficiência: tempo e número de cliques do "pavimento dimensionado" até "pranchas de formas e armaduras emitidas", comparado ao fluxo atual do escritório.

### 6.5 Colisão de armaduras
Detalhada na seção 12 do PLANEJAMENTO v0.5. Em resumo: geometria de cápsulas e toros, diâmetro envolvente para choque físico e nominal para regra normativa, cinco classes (interpenetração, espaçamento abaixo do mínimo, cobrimento, passagem de concreto/vibrador, barra fora do hospedeiro), resolução por camadas no nó viga-pilar, relatório com localização no 3D e no desenho.

---

## 7. Perguntas para você

Ordenei pela influência no plano. A primeira está num cartão de decisão; as outras podem ser respondidas em texto.

1. **Substituir ou complementar o TQS no início?** (cartão)
2. **Quem desenvolve e quanto tempo por semana?** Só você com agentes de IA, ou haverá outros desenvolvedores? Isso define o tamanho de cada release.
3. **Para quem é o Estructo?** Uso do seu escritório, venda pelo site EstructoCalc, ou ambos? Venda exige instalador, licenciamento, suporte e responsabilidade técnica explícita.
4. **Qual versão do TQS e quais módulos você tem licenciados?** Tem o TQS com Python (editor de armação/PyTQS) ativo? Qual edifício real seria o caso canônico (CT-17)?
5. **Hardware de referência:** qual é a configuração do seu notebook (CPU, RAM, GPU)?
6. **Formatos de saída obrigatórios:** só PDF e DXF bastam, ou o cliente/obra exige DWG? Existe padrão de penas e camadas do escritório a seguir?
7. **Escopo estrutural da primeira versão útil:** vigas, pilares e lajes maciças? Lajes nervuradas, treliçadas, protendidas e paredes de concreto entram quando?
8. **Plataforma:** só Windows está ok para o desktop?
9. **Colisão:** você quer que o programa **resolva** colisões automaticamente (deslocar camadas, trocar dobra) ou só **detecte e localize**, deixando a resolução ao engenheiro?
