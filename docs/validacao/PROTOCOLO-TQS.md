# Protocolo de validação contra o TQS

**08/11/2026 • Item E.5 do ROADMAP • PLANEJAMENTO 19.1, 19.1A, 19.2 e 19.4**

O TQS é a referência absoluta de análise e dimensionamento do Estructo. Este protocolo diz como um
caso é preparado, rodado no TQS, guardado, extraído, conferido e aceito, de modo que qualquer
comparação possa ser refeita por outra pessoa com o mesmo resultado. A paridade só se declara com
caso executado e comparado; nunca presumida.

O esquema do manifesto de cada caso está no código, em `estructo/validacao/manifesto.py`, e é
testado em `tests/test_manifesto.py` com manifestos fictícios.

## 1. Quem faz o quê

| Etapa | Quem | Onde |
|---|---|---|
| Roteiro do caso (geometria, cargas, critérios, o que exportar) | Agente, revisado pelo Eng. Rodrigo (E.8) | Este repositório, `docs/validacao/casos/` |
| Modelagem e processamento no TQS | Eng. Rodrigo, no ambiente licenciado dele | Computador do escritório |
| Exportação das saídas e cópia para o repositório privado | Eng. Rodrigo (o agente pode copiar quando tiver acesso à pasta) | `estructo-baselines` |
| Manifesto, hashes e extração | Agente | `estructo-baselines` (manifesto) e `estructo/tqs/` (extratores, E.9) |
| Conferência da extração | Eng. Rodrigo | Manifesto: campo `conferencia` |
| Comparação e relatório de divergências | Agente | Relatório no repositório privado; resumo sem dados do TQS aqui |
| Aceite | Eng. Rodrigo | Manifesto: campo `aceite` |

## 2. O que nunca vai para este repositório

Modelos, listagens, relatórios, DXFs e capturas do TQS ficam no repositório privado
`estructo-baselines`, inclusive os do edifício-exemplo (CT-17). Aqui ficam só os roteiros, o
esquema e os testes com dados fictícios. Projetos de clientes entram só anonimizados (CT-17b) e
também só no repositório privado. O `LAYERST.DAT` do escritório não entra em baseline (o esquema
recusa).

## 3. Configuração equivalente (VAL-00)

Antes de comparar qualquer número, o manifesto registra o que torna o TQS e o Estructo
comparáveis:

1. **Versão e revisão do TQS.** A V26.8.42 é a referência oficial de paridade (decisão do Eng. Rodrigo em
   13/11/2026, no lugar da V22 plena, baseline principal desde 05/11/2026); a V23 estudante só serve de conferência.
   Cada versão é uma família de baseline: versão nova cria família nova, comparada com a anterior, e não substitui a
   antiga.
2. **Modelo IV ou VI** e os módulos usados (pórtico, grelha, lajes, vigas, pilares, fundações).
3. **Perfil normativo.** Dimensionamento, detalhamento, estabilidade e documentação (VAL-04 a VAL-07)
   só se comparam no perfil NBR 6118:2014 do Estructo, porque é a edição que o TQS implementa
   (19.1A). A análise pura (VAL-00 a VAL-03) vale nos dois perfis. O perfil 2014 segue as decisões
   do delta (`docs/normas/delta-6118-2014-2026.md`, validado em 08/11/2026). Três delas pesam
   na comparação:
   - **γp = 1,2 e 0,9, como na norma.** O 1,1 do perfil do TQS não é adotado. Diferença em
     protensão que venha só disso fica explicada por essa decisão.
   - **Vento pela NBR 6123:1988**, código 0 do TQS.
   - **Ancoragem dos negativos de laje pela 6118:2014**, código KL3 = 3 do TQS.
4. **Critérios fora do padrão.** Só os que diferem do padrão do perfil do TQS, com a chave e o
   valor como o TQS grava. O mapa de parâmetros de calibração (E.6) diz quais critérios têm
   equivalente no Estructo.
5. **Unidades de origem** por grandeza, com os nomes de `estructo.unidades` (ADR-0001). Saída em
   tf ou kgf exige o **fator tf→kN usado pelo TQS**, conferido no caso (DUVIDAS D-17): 9,80665
   ou 10. Sem isso, o caso não passa de "executado".
6. **Família anterior.** Ligar uma família nova à anterior (V22 → V25, por exemplo) e mostrar o que
   mudou entre elas é trabalho do comparador, não do manifesto: cada manifesto descreve uma família só.

Modelos não compatibilizados são registrados como comparação de idealizações, e não como
aprovação ou reprovação do solver. Um parâmetro do TQS indisponível vira limitação no manifesto.

## 4. Fontes aceitas

| Tipo (`tipo` no manifesto) | O que é | Uso |
|---|---|---|
| `listagem` | Listagem textual documentada do TQS (por exemplo, GREANA01.LST) | Fonte principal de números, lida por extrator testado (E.9) |
| `exportacao` | Exportação documentada (esforços, planilhas) | Idem |
| `relatorio` | Relatório impresso em PDF ou texto | Conferência e números pontuais |
| `dxf` | Desenho exportado em DXF | Geometria, cotas e armação (VAL-06, VAL-07) |
| `transcricao` | Valor transcrito à mão de tela ou relatório, conferido | Só quando não há outra fonte, poucos valores |
| `captura` | Imagem de tela | Só inspeção; nunca fonte de milhares de valores |
| `modelo_tqs` | O edifício do TQS como salvo (zip), em `modelo/` | Só para reprocessar; não se lê dele número nenhum |

A entrada do Estructo (`entrada_estructo`) tem tipo próprio, `estructo`, que não serve para as fontes
do TQS.

Nunca se decifra arquivo proprietário do TQS (`.TQS`, `.BIN`, `.FDB`, `.DAT` binário). Só
formatos textuais documentados, DXF e o Python oficial da V25.

Cada fonte tem caminho relativo dentro do repositório privado e SHA-256. A função
`conferir_fontes` refaz os hashes e acusa arquivo ausente ou alterado: **baseline é imutável**.
Uma correção vira arquivo novo e manifesto novo, e o histórico fica.

O aceite guarda o hash do conteúdo do manifesto (tudo menos o próprio aceite). Qualquer edição depois
do aceite, inclusive de uma limitação ou do build do Estructo, faz o manifesto ser recusado até um
novo aceite. Os hashes da extração, dos resultados do Estructo e do relatório de divergências entram
com os extratores (E.9) e o comparador; até lá o manifesto amarra só as fontes do TQS, o modelo do
TQS e a entrada do Estructo.

## 5. Organização do repositório privado

```
estructo-baselines/
  CT-03/
    V22/
      manifesto.json        # este esquema
      modelo/               # edifício TQS como salvo (zip), só para reprocessar
      saida/                # listagens, relatórios, DXFs exportados
      extracao/             # números extraídos, em unidades internas, com o hash da fonte
      comparacao/           # relatório de divergências
    estructo/
      entrada.estructo      # modelo do Estructo usado na comparação
```

## 6. Estados do caso

| Estado | Exige | Quem muda |
|---|---|---|
| `rascunho` | Identificação, níveis, versão, revisão e licença do TQS, modelo, perfil | Agente |
| `executado` | Ao menos uma fonte com hash; unidades de origem | Agente, depois de o Eng. Rodrigo rodar e exportar |
| `conferido` | Quem conferiu e quando; extrator (se a fonte for listagem ou exportação); fator tf→kN (se a fonte estiver em tf ou kgf) | Eng. Rodrigo |
| `aceito` | Aceite com data, igual ou posterior à conferência, e com o hash do conteúdo aceito; tolerâncias que constem do registro `TOLERANCIAS_APROVADAS` (hoje só `docs/validacao/TOLERANCIAS.md v1`, aprovada em 08/11/2026); entrada do Estructo com hash; build do Estructo comparado (commit ou versão); toda limitação justificada (`Justificada: ...`) | Eng. Rodrigo |

O esquema recusa o manifesto que não cumpre o estado declarado, e também o JSON com tipo errado em
qualquer campo. O aceite fora do estado `aceito` também é recusado. O esquema não confere o nome de
quem assina; quem aceita é o Eng. Rodrigo, por este protocolo.

## 7. Comparação e divergências

1. O comparador normaliza unidades, eixos, sinais, orientação, estações e posição eixo/face antes
   de comparar.
2. A métrica é |E − T| ≤ atol + rtol × escala, com tolerâncias por grandeza aprovadas no E.7
   (`docs/validacao/TOLERANCIAS.md`).
3. O relatório mostra, para cada valor:
   - a diferença absoluta e a relativa, e os valores do Estructo e do TQS;
   - a posição e a combinação ou etapa;
   - o critério e a origem.

   A armadura requerida é comparada separada da adotada.
4. Cada divergência acima da tolerância é classificada (19.2), com caso mínimo, diagnóstico,
   responsável e estado:
   - entrada, transformação, geração ou carga;
   - solver ou extração;
   - dimensionamento ou detalhamento;
   - versão/regras ou referência incompleta.
5. Uma divergência acima do aceite bloqueia o gate até ser corrigida ou justificada e aceita pelo
   Eng. Rodrigo.
6. Mudar uma tolerância depois de ver a falha exige justificativa registrada e não apaga o
   histórico.

## 8. Ordem dos casos

1. **Primeiro, os casos calibradores CT-C** (19.4). Cada um isola um parâmetro do TQS e documenta
   o efeito dele e como o Estructo o reproduz.
2. **Depois, os casos CT-01 a CT-05**, sem edifício.
3. **Por fim, os edifícios a partir do CT-06.** O CT-17 é o edifício-exemplo do TQS.

Os roteiros são do E.8, que antes avalia os edifícios de exemplo de `C:\TQSW\USUARIO\TESTE` como
casos prontos.
