# Ferramentas do Advance Steel e o que falta no Estructo

Levantamento de 25/12/2026 (pedido do Eng. Rodrigo: «Veja outras ferramentas que existem no advance steel»). Compara o Advance Steel com a
metálica do Estructo, contando os PRs ainda na fila (até o #2445). «Falta» quer dizer que a busca no código do ramo da metálica
(`claude/met30c-tags-e-solda`, que contém o #2401) não achou o recurso. As ferramentas principais foram testadas no Advance Steel 2025 em português, num desenho novo descartado sem gravar **[T]**.

Material de estudo do Eng. Rodrigo, usado aqui e fora do repositório (`privado/REF-ADVANCE-STEEL`, na pasta do projeto): guia do usuário 2015 [G],
guia de ligações da Graitec [L] e manual de treinamento 2013 [M]. A versão atual foi conferida na ajuda da Autodesk e na página da Graitec [W].

## O que o Estructo já tem ou está fazendo

| Advance Steel | Estructo |
|---|---|
| Perfis retos, pórtico, tesoura, terças, contraventamento, pilar treliçado | MET.20 |
| Chapas, parafusos, chumbadores, soldas e conjuntos | MET.25 e MET.26 |
| Planos de trabalho | Vista de trabalho por pavimento, eixo, dois e três pontos e paralela (MET.20c) |
| Ligações paramétricas e verificação delas | MET.28 e MET.29; o cálculo por elementos finitos vai além da verificação do Advance Steel |
| Dividir, unir, cortar, alças e posição do perfil | IU.TM1 a TM3 e MET.32 |
| Estender, recortar no encontro, enrijecedor pela UCS, copiar com ajuste e espelhar | Thread «Criar ferramentas de ajuste de perfis e chapas» |
| Copiar ligação, grupo com mestre e escravas | Thread «Copiar ligações com mestre e escravas» |
| Pranchas de montagem, conjuntos, peças e chapas; vistas e cortes; revisão com nuvem | MET.22, MET.30 e a emissão |
| Lista de material com peso e área de pintura | MET.22, na prancha |
| Arquivos NC (DSTV), DXF de chapas e lista MIS | MET.31 |
| Grupos, isolar conjunto, estilos de exibição | MET.22g, MET.26 e IU.EX1 |
| Troca com outros programas | IFC, Tekla e TQS |

## O que falta, na ordem de prioridade

A ordem vale para o uso do escritório: primeiro o que evita erro em qualquer obra, depois o que aparece em galpão e mezanino. Cada linha cabe numa thread.

| Fatia | O que é | Hoje no Estructo |
|---|---|---|
| **AS.1 Conferir o modelo de aço** | Choque de perfil, chapa e parafuso entre si; peça repetida no mesmo lugar; peça solta, sem ligação; parafuso fora da peça, perto da borda ou de outro, sem espaço para a chave ou sem pega. Lista com zoom em cada caso e opção de ignorar [G, cap. 6; M, 18.1 e 18.3; T] | «Interferências» só compara a estrutura com IFC de outras disciplinas |
| **AS.2 Marcas fixas** | Numerar por comando e guardar a marca; prefixo por função; peça principal escolhida; avisos de peça mudada depois de numerada e de peça sem marca; comparar duas peças e mostrar a diferença [G, cap. 5 e 6; M, 19; T] | A marca sai da geometria a cada geração: mudar uma peça pode renumerar as outras depois da prancha emitida |
| **AS.3 Biblioteca de ligações** | Tabela do escritório por tipo de ligação e par de perfis; ao criar a ligação, os valores guardados entram sozinhos [M, 9.4]. Também a ligação montada à mão guardada como modelo [M, 14] | O detalhe se reaproveita dentro do projeto, não entre obras |
| **AS.4 Perfis que faltam no lançamento** | Altura variável, composto (dupla cantoneira, caixão, dois U) e curvo [G, cap. 4; W] | Dupla cantoneira e caixão existem só na calculadora; altura variável e curvo não existem |
| **AS.5 Escada metálica e guarda-corpo** | Escada reta com patamares, longarinas, degraus de chapa ou grade, pé e topo ligados; guarda-corpo sobre vigas e longarinas [L, p. 391 a 437; M, 15.2 e 15.3] | Escada só de concreto; o guarda-corpo é volume sem perfil, peso ou prancha |
| **AS.6 Piso de grade e de chapa** | Painel de grade ou chapa xadrez sobre as vigas, dividido em peças, com aberturas, fixação e peso [M, 11.4; W] | Não existe; a laje só distribui a carga |
| **AS.7 Trabalho em chapas** | Dobrar, dividir, juntar, encolher e ampliar o contorno; chanfro de solda; furo oblongo e escareado; grupo circular de parafusos [G, cap. 4; M, 11 e 12] | A chapa é plana, com contorno e furos redondos; a dobrada só entra lida de IFC |
| **AS.8 Listas e organização da obra** | Lista de material em planilha; centro de gravidade e peso da seleção; lote e fase em cada peça; busca por propriedade, salva com nome [G, cap. 6 e 7; M, 17.4 e 22] | Lista só na prancha; há grupos com nome, sem lote, fase nem busca salva |
| **AS.9 Telhas e fechamento** | Área de telha com aberturas, painéis cortados e quantidade [L, p. 438 a 440; M, 15.5] | Terças e longarinas existem; a telha entra como carga e como travamento, não como peça |
| **AS.10 Escada marinheiro e helicoidal** | Marinheiro com gaiola e fixação na parede ou no perfil; helicoidal metálica [M, 15.4; W] | Não existem em aço |

AS.1 e AS.2 mexem no que toda prancha usa e podem correr em paralelo. AS.6 aproveita os degraus da AS.5. A AS.7 começa depois da thread de ajuste de perfis e chapas.

## Para depois, só se aparecer obra

Conector de cisalhamento (entra com as vigas mistas, MET.23), viga castelada e celular, torre de transmissão, joist, plataforma com cobertura automática,
nuvem de pontos, exportação STEP e peça especial importada como sólido [G; W]. São úteis, mas o escritório ainda não teve pedido delas.

## Fora da comparação

- Ligação com o Revit, o Navisworks e o Plant 3D: o Estructo troca por IFC.
- Plano de corte de barras: não achei como recurso próprio do Advance Steel. Se interessar, é uma ideia nova e entra na AS.8.

## O que o teste no Advance Steel 2025 mostrou [T]

**Conferir o modelo (AS.1).** São três comandos separados, com o resultado num painel comum:

- «Verificar o modelo» só olha a integridade dos objetos: deu 0 erros com uma viga atravessando o pilar.
- «Verificação de interferência» lista os dois objetos (marca, perfil e função), a coordenada e o volume. A coordenada é o centro do primeiro objeto, não a do
  choque, e o volume pequeno sai como 0,00 m³. Seis montantes contra a mesma longarina saíram em seis linhas iguais. No Estructo: dar o ponto do choque, o volume em
  cm³ e juntar as linhas do mesmo par de peças.
- «Verificação técnica» separa «fora do objeto conectado» de «perto demais da borda», mas não diz a distância medida nem a exigida, e repete a linha por parafuso.
  Ela também acusou os degraus de catálogo da própria escada. No Estructo: mostrar medida, limite e item da norma, com uma linha por peça.
- O painel tem achar o objeto marcado, limpar as marcas, ignorar o objeto e voltar a mostrar os ignorados.

**Marcas (AS.2).** Quatro perfis iguais receberam a marca 1. Depois:

- Uma das quatro foi alongada e renumerada: ela passou para a 4, as outras ficaram com a 1, e o painel mostrou «Marca da peça» e «Marca da peça antiga».
- A mesma peça, agora única com a marca 4, foi alongada de novo e renumerada: ficou com a 4, **sem aviso** de que mudou. É o caso perigoso, com a prancha já emitida.
  No Estructo a peça mudada depois da emissão tem de ser avisada mesmo quando guarda a marca.
- Nada muda sozinho: a marca antiga fica na peça até o usuário rodar a numeração. As opções incluem reaproveitar posições livres e excluir parafusos, chumbadores e concreto.
- Peça solta e conjunto dividem a mesma contagem (1 para a peça, 2 e 3 para os conjuntos). Chapa e chumbador levam prefixo (B.1 e BR.1).

**Biblioteca de ligações (AS.3).** Cada linha guarda comentário, seção e todos os valores da ligação. Sem linha para a seção, o programa avisa que o caso não existe no
catálogo e usa o padrão; na placa de base esse padrão pôs chumbadores fora da chapa. No Estructo o padrão sem linha tem de nascer válido. Toda ligação tem ainda uma
situação de aprovação.

**Escada (AS.5).** Entra por ponto inicial e final, comprimento e ângulo, ou altura e ângulo, com alinhamento à esquerda, no meio ou à direita. O número de degraus sai da
regra 2 espelhos + piso: em 4000 × 3000 mm deu espelho de 187,5, piso de 250 e soma de 625. São 24 tipos de degrau, soldados ou parafusados na longarina; o primeiro e o
último degrau e os patamares superior e inferior têm ajuste próprio.

**Guarda-corpo (AS.5).** Pede as vigas de apoio e os pontos inicial e final. Campos: perfil e alinhamento do montante, distância das pontas (200), distância máxima entre montantes
(1000, com a quantidade calculada), altura do corrimão (1100), travessa intermediária (600 abaixo do corrimão), rodapé (chapa 100 × 10), ligação do montante e corrimão de mão
preso ao montante. São os padrões do programa, não valores de norma.

**Piso de grade (AS.6).** São três comandos: grade de medida padrão, por barras (espaçamento, barras de apoio e transversais, extensão nas bordas) e retangular variável, pela diagonal
(classe, tipo, comprimento, largura). As duas últimas foram testadas e trazem o tipo e a quantidade de fixadores.

**Não testado.** A escolha entre duas linhas da biblioteca para a mesma seção, porque exigiria gravar na biblioteca do escritório (pelo manual de 2013, vale a primeira), e a
distância mínima à borda que a verificação técnica usa, que o painel não informa.

## Achado ao lado: perfis da NBR 6355

O curso do Eng. Rodrigo traz desenhos de perfis dobrados «NBR 6355-2003» para o Advance Steel. A série Z (MET.9e, D-3041) espera essa norma. Os desenhos são de
terceiros e da edição de 2003, e a dúvida pede a de 2012: servem para conferir medidas, não substituem a norma. Os arquivos ainda não foram abertos (DWG e RAR).

## Fontes da web [W], consultadas em 25/12/2026

- <https://www.autodesk.com/uk/products/advance-steel/features>
- <https://help.autodesk.com/cloudhelp/2023/ENU/AdvSteel-3Dmodeling/files/GUID-13E7070A-A1FC-4028-AFD9-A8364FD1E1FB.htm> (escadas)
- <https://help.autodesk.com/cloudhelp/2024/ENU/AdvSteel-3Dmodeling/files/GUID-7610C660-BC7D-44C0-A496-2C7B04CA7A42.htm> (choques)
- <https://help.autodesk.com/cloudhelp/2022/ENU/AdvSteel-Numbering/files/GUID-AA460BE5-11DA-4E18-B878-3E878F880787.htm> (numeração)
- <https://help.autodesk.com/cloudhelp/2017/ENU/AdvSteel-3Dmodeling/files/GUID-DEB19B5E-65C9-4A4D-8513-C91F47E635E1.htm> (altura variável)
- <https://graitec.com/uk/products/powerpack-for-advance-steel/>
