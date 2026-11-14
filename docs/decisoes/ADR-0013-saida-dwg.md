# ADR-0013 — Saída em DWG (biblioteca do G03)
Estado: Encerrado sem DWG pelo Eng. Rodrigo em 14/11/2026 16h15 (Cuiabá): «vamos limitar a exportação apenas ao DXF e PDF» (alternativa 6) | Data: 14/11/2026 | Gate: G03 (motor documental), pedido do coordenador de 14/11/2026 10h23 UTC.
Dúvidas e decisões de origem: D-04 (DWG, DXF, PDF e IFC obrigatórios, 05/11/2026), D-07 (licença proprietária, 07/11/2026,
LibreDWG descartado), D-264 e a decisão de 13/11/2026 (o Emitir fica só com DXF e PDF por enquanto).

## Decisão do Eng. Rodrigo (14/11/2026 16h15, Cuiabá)
A exportação fica só em DXF e PDF. O Estructo não terá saída DWG: nem conversor da ODA, nem SDK, nem RealDWG. O
restante deste documento fica como registro das alternativas estudadas. Revisão só se o Eng. Rodrigo pedir o DWG de
novo.

## Problema
O PLANEJAMENTO (13.6) pede DWG entre os quatro formatos de saída. Hoje tudo sai em DXF pelo ezdxf (MIT): planta de
fôrmas (P.7l1), folhas (P.7f) e detalhes. O DXF do Estructo já tem layers, cores, blocos (cubetas, EPS), cotas como
DIMENSION, textos em Romans e OpenGost. Falta só escrever o mesmo desenho em DWG, abrindo sem erro no AutoCAD e no TQS.

Decidir:
1. qual biblioteca ou programa escreve o DWG;
2. como isso entra no produto vendido (licença proprietária de uso comercial, só Windows);
3. o custo e quando ele começa.

## Alternativas consideradas

1. **ODA File Converter instalado pelo usuário, chamado pelo Estructo (proposta para agora).**
   - É gratuito e roda no Windows 10 ou superior (x64). Converte DXF em DWG das versões R12 a R2018 por linha de comando.
   - O ezdxf (MIT, já é dependência) faz a chamada pelo `ezdxf.addons.odafc.export_dwg(doc, caminho, version="R2018")`.
     Grava um DXF temporário e chama o conversor. Se ele não está instalado, a chamada levanta
     `ODAFCNotInstalledError`, e `odafc.is_installed()` permite conferir antes.
   - O desenho é o mesmo do DXF, sem código novo de geometria.
   - **Restrição de licença.** O conversor é regido pelo ODA Community User Agreement (versão de setembro de 2025):
     - não se pode distribuí-lo, nem parte dele, "as part of any commercial application";
     - não se pode copiar ou distribuir os materiais "with or incorporated in any other software or product".
     Por isso o Estructo **não pode trazer o conversor no instalador**: o usuário baixa e instala do site da ODA.
   - **Ponto cinzento.** O acordo não fala de um programa comercial que chama o conversor instalado à parte. O
     comprador do Estructo também precisa aceitar o acordo da ODA. Para uso interno do escritório, isso não tem
     dúvida. Para vender, a resposta deve ser **perguntada por escrito à ODA antes do lançamento**.
2. **ODA Drawings SDK com associação comercial (proposta para antes da venda).**
   - Biblioteca nativa (C++, com invólucros) que lê e escreve DWG, mantida pela ODA. É a base de vários CAD
     comerciais e do próprio conversor.
   - Preço publicado (opendesign.com/pricing, lido em 14/11/2026, em USD):
     - Commercial: 3.000 na entrada e 2.250 por ano, "limited commercial use";
     - Sustaining: 7.500 na entrada e 4.500 por ano, "unlimited commercial use";
     - Founding: 37.500 na entrada e 18.000 por ano, com código-fonte.
   - Associação anual: se ela termina, perde-se o direito de distribuir o produto feito com o SDK. O preço é por
     empresa, sem royalty por cópia publicado.
   - **A conferir no contrato:** o que limita o nível Commercial; se ele cobre um produto vendido em pacote fechado; e
     se há invólucro Python mantido para o Windows ou se o Estructo precisa de um módulo nativo próprio (pybind11).
3. **Autodesk RealDWG.** Biblioteca da Autodesk, com licença por aplicação, aprovação da Autodesk e preço sob consulta.
   Dá a melhor fidelidade com o AutoCAD, mas custa mais, prende o produto ao contrato da Autodesk e exige .NET ou C++.
   Fica como segunda opção se a ODA não servir.
4. **LibreDWG.** GPL-3.0, incompatível com distribuição fechada; descartado pela D-07 (07/11/2026), também como
   processo externo distribuído junto.
5. **Escrever DWG com código próprio.** O formato é binário, fechado, muda a cada versão e o risco de arquivo
   corrompido no AutoCAD ou no TQS é alto. Rejeitado.
6. **Ficar só no DXF.** O TQS e o AutoCAD abrem o DXF R2018 do Estructo. O escritório pode converter por conta própria
   no AutoCAD ou no conversor. Não cumpre a D-04, mas é o que existe hoje e não custa nada.

## Evidências
- O DXF do Estructo já sai em R2018, com `$INSUNITS`, LTSCALE do TQS, blocos e DIMENSION (P.7l1, P.7l2, P.7f).
- Acordo e preços lidos em 14/11/2026:
  - acordo: opendesign.com/files/2025-09/ODA Community User Agreement 09-2025.pdf;
  - preços: opendesign.com/pricing;
  - conversor: opendesign.com/node/798;
  - chamada pelo ezdxf: ezdxf.readthedocs.io/en/stable/addons/odafc.html.
- Medição ainda não feita (é o teste do G03): abrir no AutoCAD e no TQS o DWG convertido da planta de fôrmas e de uma
  folha de armaduras, conferir layers, cores, blocos, cotas, textos e tracejado.

## Restrições
- Licença proprietária de uso comercial desde 07/11/2026; nada GPL ou AGPL; LGPL só com ligação dinâmica.
- Só Windows 11.
- Nenhum arquivo do TQS no repositório: os DWG de teste ficam no repositório privado.
- O Emitir fica com DXF e PDF até este ADR ser aprovado (decisão de 13/11/2026).

## Escolha proposta
1. **Agora, sem custo:**
   - O Emitir ganha a caixa «DWG» só quando o ODA File Converter está instalado (`odafc.is_installed()`). Sem o
     conversor, a caixa fica desligada, com a dica «instale o ODA File Converter (gratuito) para emitir em DWG» e o link.
   - O DWG sai do mesmo DXF da folha ou da planta, na versão escolhida nos critérios de desenho (padrão R2018).
   - Nada da ODA vai no instalador nem no repositório.
   - O caminho do conversor fica nas configurações, com a busca automática do ezdxf como padrão.
   - Teste automático só com o conversor ausente (aviso e caixa desligada).
   - A conversão real é conferida à mão no Predator, abrindo no AutoCAD e no TQS. Essa é a aceitação do G03.
2. **Antes da primeira venda:**
   - perguntar à ODA, por escrito, se um produto comercial pode chamar o conversor instalado pelo próprio cliente;
   - em paralelo, pedir o contrato do nível Commercial e confirmar se cobre a venda do Estructo.
   - Se a ODA aceitar a chamada, o item 1 fica. Se não aceitar, entra o Drawings SDK no nível que cobrir a venda
     (Commercial ou Sustaining), atrás da mesma função `exportar_dwg(doc, caminho, versao)`. Assim a troca não mexe no
     Emitir.
3. **RealDWG** só se a ODA recusar as duas formas.

## Consequências
- O DWG chega já, para o escritório, sem dependência nova no `requirements.txt`: o ezdxf já está lá.
- A qualidade do DWG é a do conversor da ODA sobre o DXF. Defeito de DXF aparece igual no DWG, e por isso a
  conferência do DXF continua sendo a principal.
- O cliente precisa instalar um programa a mais para ter DWG. O Estructo explica isso na tela.
- Custo previsto, se a ODA não aceitar o caminho 1: de 3.000 a 7.500 dólares na entrada e de 2.250 a 4.500 dólares
  por ano, enquanto o produto for vendido.
- O servidor MCP ganha o formato «dwg» no comando de emissão quando o conversor existe.

## Condição de revisão
- Resposta da ODA sobre o uso comercial do conversor chamado pelo produto.
- Falha do DWG convertido ao abrir no AutoCAD ou no TQS, na conferência do G03.
- Mudança no acordo da ODA ou nos preços.
- Decisão do Eng. Rodrigo de lançar sem DWG (só DXF), que fecha este ADR sem custo.
