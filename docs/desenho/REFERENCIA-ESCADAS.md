# Referência para a aplicação Escadas (P.6g)

**Situação: VALIDADO** em 13/11/2026 (`docs/duvidas/D-266.md`): escada lisa primeiro, por arranjo, com a prancha do
escritório como referência; as outras tipologias seguem sem referência por enquanto.

Fontes: ROADMAP P.6g (pedido de 12/11/2026 09h42), o elemento `Escada` do modelo (K.9b1 a K.9b5: linha de subida,
largura, espessura, degraus, camadas, tipo lisa, plissada, espinha de peixe ou em balanço), D-112 a D-116,
`docs/desenho/PADRAO-DESENHO-ARMACAO.md` (seções 5 e 7) e o inventário do DXF de exemplo do TQS
`E_22_2_Armacao_de_escadas` (fora do repositório). As imagens em `privado/REF-ESCADAS` são de análise em cascas
(K.9d), não de armação.

## 1. O que a referência do TQS mostra (E_22_2, escala 1:25)

- Planta do lance com o símbolo de corte (`_CORTEA`) e a seta «Desce» (`_DESCE`).
- Cortes longitudinais do lance com os patamares: barras longitudinais inferiores e superiores com «(inf)» e «(sup)»,
  chamadas giradas no ângulo da rampa (ex. «8 N5 ø 8 C/20 C=567» a 331°), barras de canto na quebra do patamar
  (N6, N8), distribuição em pontos (N3, N4), cotas dos trechos.
- Níveis do desenho de elemento (220 barras, 224 pontos, 225, 253 a 255 contorno e símbolos), texto de 2 mm no papel.
- Uma escada lisa com patamares. Não há exemplo de plissada, espinha de peixe nem balanço nos DXFs inventariados.

## 1b. Prancha do escritório (referência da lisa, 13/11/2026)

O Eng. Rodrigo enviou uma prancha de escada lisa do escritório (DXF na pasta privada do projeto,
`privado/REF-ESCADAS`, fora do repositório por trazer o nome da obra). Ela é a referência do P.6g para a lisa:

- folha com a planta de fôrmas da escada (lances em U com patamar, setas «Desce», marcas dos cortes A, B e C) e os
  cortes longitudinais A-A, B-B e C-C de cada lance;
- em cada corte, as barras rebatidas com as cotas dos trechos e as chamadas no padrão da família (ex. «N7 ø 8 C/15
  C=574», «N1 ø 6.3 C/15 C=428»), as barras da quebra entre lance e patamar e a distribuição;
- tabela de aço e resumo no canto superior direito, carimbo embaixo à direita;
- camadas do padrão do escritório (FERRO, TEXTARM, INDICACAO, LINHACOTA, TITULOS), as do `LAYERST-armaduras.DAT`.

## 2. O que falta para decidir

1. **Referência da armação por tipo.** A lisa tem o DXF do TQS. Para a plissada, a espinha de peixe e a em balanço
   não há DXF nem app da família. Opções: pranchas de escadas do escritório (como os pilares, D-231), ou um livro
   com autor, edição e página por tipo.
2. **De onde vêm as barras.** Como no muro e na punção (D-158, D-159), o Estructo ainda não tem os esforços da escada
   (G04, K.9d). Proposta: armação proposta por arranjo (Ø e espaçamento de cada família de barras, com os comprimentos
   e as quebras saindo da geometria do modelo), sem verificação na tela até haver esforços validados.
3. **Primeiro corte.** Proposta: a escada lisa com patamares (a da referência do TQS): planta, corte longitudinal,
   chamadas, tabela e resumo no formato da família; os outros tipos depois, cada um com a sua referência.

## 3. Sub-itens propostos (depois da D-266)

- P.6g1 Escada lisa: arranjo e posições a partir da geometria do modelo (oráculo: lance conferido à mão).
- P.6g2 Documento: planta com corte e sentido, corte longitudinal com inf/sup, chamadas giradas, tabela e resumo.
- P.6g3 Janela da escada aberta pela escada escolhida, com reconciliação quando o modelo muda.
- P.6g4 Plissada, espinha de peixe e balanço, um por vez, com a referência decidida.
- P.6g5 [validação] Comparação com a referência (TQS ou pranchas do escritório) nas tolerâncias da D-149.
