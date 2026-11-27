# Pranchas de armação no editor gráfico (P.7): o que existe, o que falta e as decisões

**Situação: VALIDADO** em 13/11/2026: as quatro decisões da seção 3 (D-262 a D-265), nas hipóteses recomendadas.

Fontes: PLANEJAMENTO 13.1, 13.5 e 13.6 (viewport vivo, montagem automática, carimbo por campos, emissão),
`docs/desenho/PADRAO-DESENHO-ARMACAO.md` seção 8 (arranjo da prancha do TQS), ADR-0007 (prancha é uma aplicação do
mesmo editor), ADR-0004 (formato `.estr`), D-14 (carimbo provisório), ROADMAP G.5 a G.7.

## 1. O que já existe

| Peça | Onde | Estado |
|---|---|---|
| Lista de emissão: folha com título, conteúdo, formato A0–A4, pavimento, status e revisão | `estructo/modelo/emissao.py`, janela Emissão | sem conteúdo desenhado |
| Critérios de distribuição: selo 180 × 120 mm, campo de peças 160 mm, margens, espaçamentos, caderno, ordenação, relação e resumo (acréscimo 7,5 %) | `estructo/modelo/pranchas.py`, janela Critérios de pranchas | só dados; o algoritmo é do G11A |
| Documento de desenho com níveis, escala, ferros, tabela e resumo no formato da família | `estructo/desenho/documento.py`, `relacao_ferros.py` | um documento por detalhe |
| Tipo de documento `prancha` | `documento.TIPOS_DOCUMENTO` | reservado, sem aplicação |
| Saída DXF por níveis com XDATA | `dxf_documento.py` | um documento, uma escala |
| Esquema de plotagem (nível → pena) e Visualizar plotagem | `esquema_plotagem.py`, Ctrl+P | na tela |
| Aplicações que geram detalhes: sapata, viga alavanca, detalhes típicos | `estructo/aplicacoes/`, P.2, P.6a | cada documento salvo como arquivo solto |

## 2. O que falta

1. A folha com conteúdo: moldura e margens da NBR 10068, área útil, vistas (um documento numa escala, numa posição
   do papel, com recorte), carimbo.
2. Os detalhes no projeto: hoje cada documento da sapata é um arquivo à parte; a prancha precisa achá-los pelo id.
3. A relação e o resumo do aço da prancha, juntando os elementos.
4. A montagem automática pelos critérios (empacotar os detalhes em A0–A4).
5. O editor de folhas: criar folha, arrastar o detalhe, mover a vista, duplo clique abre o detalhe.
6. A saída da folha em DXF (várias escalas numa folha) e em PDF vetorial; o DWG espera o ADR da biblioteca (G03).
7. O estado «Atualizar»: detalhe mudado depois da emissão marca as folhas que o mostram.

## 3. Decisões para o Eng. Rodrigo

1. (D-262) **Onde moram os detalhes (recomendado: no projeto).** Os documentos de armação passam a ser gravados dentro do
   `.estr` (lista de documentos do edifício, com id), e a folha guarda vistas que apontam para eles (id, escala,
   posição no papel, recorte): o viewport vivo da 13.6, em que editar o detalhe atualiza a folha. Alternativa: copiar
   os objetos para a folha ao montar (mais simples, mas a folha deixa de acompanhar o detalhe e a revisão se perde).
   O arquivo solto continua como exportar/importar.
2. (D-263) **Carimbo (recomendado: provisório por campos agora).** Desenho do Estructo no tamanho da D-14 (180 × 120 mm), com
   os campos do projeto e da folha (obra, cliente, título em duas linhas, data, escala ou «indicada» em folha
   multiescala, número «folha n de N», código pela nomenclatura do escritório, revisão, fck, tabela de revisões),
   trocado pelo modelo do escritório quando o DXF de folha e carimbo chegar (D-14 continua aberta: o Eng. Rodrigo
   pode mandar esse modelo).
3. (D-264) **Saída (recomendado: DXF agora e PDF pelo reportlab).** DXF da folha em cm de papel 1:1 (A1 = 84,1 × 59,4, como
   o TQS), cada vista na sua escala, níveis pela conversão de plotagem; PDF vetorial gerado no pacote `estructo/`
   pelo reportlab (BSD, já previsto na pilha; dependência nova registrada), para que a emissão funcione sem a tela e
   pelo MCP. DWG depois do ADR da biblioteca (G03).
4. (D-265) **Relação do aço da prancha (recomendado: sem renumerar).** Cada elemento mantém as suas posições (N1, N2… do
   detalhe); a tabela da prancha agrupa por elemento com o título dele («SAPATA S1 - …», como no TQS e nos apps) e o
   resumo soma a prancha toda por aço e bitola, com o acréscimo dos critérios. Renumeração única por prancha fica
   como opção depois.

## 4. Sub-itens propostos

- P.7.0 [validação] Esta proposta (decisões 1 a 4).
- P.7a Folha: formatos A0–A4 (NBR 10068), moldura, margens e área útil; vistas (documento, escala, posição, recorte);
  documentos do detalhamento no projeto, com comandos e desfazer.
- P.7b Carimbo por campos (provisório da D-14), «folha n de N», código pela nomenclatura e escala «indicada».
- P.7c Editor de folhas: a aplicação `prancha` no editor gráfico, arrastar um detalhe para a folha, mover a vista,
  duplo clique abre o detalhe e a folha se atualiza ao voltar.
- P.7d Relação e resumo do aço da prancha (decisão 4) a partir dos detalhes nela.
- P.7e Montagem automática pelos critérios da D.2O.3 (empacotamento por linhas, sequência ou área útil, caderno).
- P.7f Saída da folha: DXF multiescala e PDF vetorial.
- P.7g Estado «Atualizar» das folhas quando um detalhe emitido muda (liga com a lista de emissão, G.7).
- P.7h [validação] Prancha de sapatas e vigas alavanca montada e emitida, conferida pelo Eng. Rodrigo (captura e
  arquivos).
