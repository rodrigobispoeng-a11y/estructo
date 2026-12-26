# Estructo — implementação das propostas de interface
**Data:** 14/11/2026  
**Destinatário:** Claude, trabalhando no repositório Estructo  
**Escopo:** janelas de pilares, blocos sobre estacas e desenho/detalhamento de sapatas.

## 1. Pedido de implementação

Implemente as melhorias de interface descritas neste documento, usando as imagens como referência de organização visual. Preserve as funções existentes, os resultados dos motores, as unidades, os critérios, as validações, os comandos de domínio e os formatos dos arquivos.

Este documento é o encaminhamento das propostas estudadas com Rodrigo. Não registra aceite de gates, validação de cálculo, aprovação de novos critérios normativos ou paridade com o TQS. Respeite os pontos de validação aplicáveis do repositório. Resolva escolhas rotineiras de layout durante a implementação; não solicite aprovação para cada detalhe cosmético.

O trabalho que gerou este material não alterou código do programa. A implementação é a etapa seguinte.

### Antes de começar

1. Confirme o checkout correto e leia as instruções atuais de `CLAUDE.md`, `AGENTS.md`, planejamento, roadmap, decisões, dúvidas e progresso. O caminho examinado foi `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\Estructo_v0.1`, mas não presuma que continuará sendo o checkout vigente.
2. Leia as últimas entradas de `docs/progresso/` e `docs/duvidas/`, além dos arquivos históricos. O projeto evolui rapidamente.
3. Inspecione o estado do Git e preserve alterações preexistentes. Não restaure ou regrave projetos de exemplo do usuário para fazer capturas.
4. Confirme a implementação atual das janelas. Se recursos tiverem avançado desde estas capturas, adapte a apresentação sem regredir suas capacidades.
5. Registre a divisão do trabalho no fluxo vigente do projeto. Não marque itens de engenharia como concluídos por uma entrega de interface.

## 2. Como interpretar as imagens

- **ATUAL:** capturas reais das janelas executadas com dados de exemplo em 14/11/2026, usando Qt fora da tela e preferências isoladas. Não são testes completos de interação ou validação numérica.
- **PROPOSTA:** mockups gerados por IA. São referência de hierarquia, disposição, navegação e espaço útil, não uma especificação pixel a pixel.
- **O texto deste documento e o domínio real prevalecem sobre os detalhes dos mockups.**
- Nunca transcreva valores, barras, cotas, gráficos, mensagens, contagens ou referências normativas dos mockups para a lógica do aplicativo.
- Não use os PNGs como fundo de uma interface. Implemente controles Qt reais, acessíveis e redimensionáveis.
- “PROPOSTA VISUAL”, “Dados ilustrativos” e semelhantes pertencem às imagens do estudo. Não devem aparecer em projetos reais; mantenha apenas avisos de demonstração quando o contexto for efetivamente demonstrativo.
- Não reproduza textos internos como números de gates ou identificadores de decisões nos fluxos de uso comum. Preserve a informação útil sobre capacidade e validação, deixando detalhes técnicos no local apropriado.

### Inconsistências dos mockups a corrigir na implementação

1. Na sapata, malhas superiores desmarcadas aparecem em um resumo ilustrativo: elas **não** devem integrar o resumo das armaduras ativas.
2. A imagem da aba Pilares da sapata contém campos ilustrativos de faixa. Use os campos realmente existentes: direção, bitola, quantidade e espaçamento, conforme o domínio. Não invente espessura ou largura adicional se não houver suporte.
3. No visualizador de pilares, “Camadas” deve controlar superfície, malha, pontos, planos e setas reais; não copiar a divisão ilustrativa em concreto/aço.
4. Gráficos N–M, Mx–My, seções, identificação dos nós e barras devem ser desenhados pelo motor real. As formas e posições nas imagens não são tecnicamente confiáveis.
5. Referências normativas na memória devem vir do cálculo e do perfil efetivo, nunca dos textos gerados na imagem.
6. Nos blocos, preserve todas as colunas existentes, inclusive geotecnia e combinação mínima, mesmo que tenham sido omitidas em um mockup.
7. Painéis de camadas que aparecem abertos nos mockups devem ser temporários ou recolhíveis; não recrie permanentemente a segunda lateral que se pretende eliminar.
8. O aviso de resultado desatualizado deve refletir o estado real, não aparecer permanentemente como instrução “Após editar...”.

## 3. Padrão comum

### Organização

- Conservar a identidade Estructo: cabeçalho azul-marinho, seleção verde-petróleo, superfícies claras, avisos em âmbar e erros em vermelho.
- Reutilizar tokens, ícones e componentes existentes de `estructo_ui/tema/` e os campos com unidade. Evitar dependências novas.
- Uma área principal de entrada e uma área de desenho/resultados, com divisórias redimensionáveis.
- Agrupar campos frequentes; manter recursos avançados acessíveis em seções recolhíveis.
- Não ocultar silenciosamente funções, avisos ou resultados existentes.
- Manter unidade junto do campo ou no cabeçalho da tabela. Respeitar o perfil efetivo do usuário; não fixar tf, cm ou kN só porque aparecem nas imagens.
- Usar texto e ícone junto das cores de estado.
- Preservar seleção, valores e contexto ao trocar de aba. Troca de aba de apresentação não recalcula nem altera o modelo.
- Tabulação coerente, foco visível, atalhos existentes preservados e rolagem apenas onde necessária.
- Verificar pelo menos 1280 × 800 e 1600 × 900, com escala do Windows de 100% e 125%. Evitar campos cortados ou ações inacessíveis.
- Não impor a barra de título desenhada dos mockups; manter os mecanismos nativos da aplicação quando apropriado.

### Estados distintos

Não confundir:
- entrada válida;
- resultado atualizado;
- verificações executadas atendidas;
- verificações pendentes ou fora do domínio;
- validação comparativa com TQS;
- alterações de desenho ainda não salvas.

Uma indicação “Atende” deve se limitar às verificações efetivamente executadas. Não equivale à aprovação integral do elemento, projeto ou detalhamento.

## 4. Pilares

### Código de partida

- `estructo_ui/janelas/calculadora_pilar.py` — `JanelaCalculadoraPilar`.
- `estructo_ui/pilares/visualizador.py` — `VisualizadorInteracao`.
- `estructo_ui/pilares/curvas.py`, `superficie3d.py`, `secao_tensoes.py`.
- Motores em `estructo/pilares/` e `estructo/concreto/`: consultar contratos, sem modificar matemática neste escopo.

A calculadora examinada trata um lance isolado com esforços de cálculo e atualização automática. O visualizador de interação existe e atualmente pode abrir em outra janela.

### Entrada

- Seções: **Geometria e materiais**, **Lance e estabilidade**, **Esforços de cálculo**, **Cortantes e torção**.
- Organizar Mx/My de topo/base em uma matriz legível, mantendo os demais esforços acessíveis.
- Preservar método, comprimentos efetivos, cobrimento, seleção automática/manual de estribo e opções do projeto.
- Mostrar claramente o caráter isolado e a convenção dos esforços. Não promover leitura do modelo/pórtico se isso não existir.
- Preservar atualização automática ao concluir a edição válida, evitando recalcular a cada tecla ou bloquear a troca de abas.
- Entrada inválida não pode deixar resultado anterior aparentando estar atual.

### Aba Resumo

- Armadura escolhida, área de aço, seção governante e aproveitamento em destaque.
- Seção com arranjo verdadeiro de barras, cotas e eixos do domínio.
- Resumo dos estribos e avisos relevantes.
- Alternativas recusadas acessíveis, sem competir com o resultado principal.
- Não inventar limiar normativo para a cor “próximo do limite”. Se usar uma faixa visual, explicitar que é apresentação e preservar exatamente o critério de aprovação existente; se não houver regra definida, mostrar apenas o valor e o limite real.

### Aba Seções verificadas

- Tabela com seção, Nd, Mx, My, aproveitamento e unidades.
- Destacar a governante; seleção consistente entre tabela e visualização.
- Apresentar a origem dos esforços de 1ª ordem, 2ª ordem e momento mínimo quando o resultado fornecer essa informação.
- Acesso à mesma seção na interação, sem reconstruir valores aproximados na UI.

### Aba Memória

- Reorganizar a memória existente por dados, dimensões, estabilidade, armadura longitudinal, estribos/cortante/torção e alternativas recusadas.
- Preservar justificativas, referências e limitações.
- Não substituir a memória técnica por cartões resumidos.
- Não duplicar fórmulas no código de interface.

### Aba Interação N–Mx–My

- Integrar/reutilizar o visualizador na janela de trabalho, evitando duplicar cálculo ou manter duas fontes de estado.
- Preservar superfície 3D, curvas, unidades, camadas, pontos e setas.
- Preservar as subabas **Combinações**, **Seção no ELU** e **Método geral** e todas as capacidades atuais.
- Se um resultado não fornecer dados para determinada vista, indicar a indisponibilidade e seu motivo; não desenhar valores fictícios.
- Atualizar/inutilizar a interação quando a entrada mudar, sem exibir uma revisão antiga como atual.
- A integração visual pode ser feita após o resumo e as tabelas, mas faz parte do resultado pretendido.

### Referências visuais — pilares

**Atual**
![Pilar — captura atual](atual-calculadora_pilar.jpg)

**Resumo proposto**
![Pilar — Resumo](proposta-pilares.jpg)

**Seções verificadas**
![Pilar — Seções verificadas](pilares-secoes.jpg)

**Memória**
![Pilar — Memória](pilares-memoria.jpg)

**Interação**
![Pilar — Interação](pilares-interacao.jpg)

## 5. Blocos sobre estacas

### Código de partida

- `estructo_ui/blocos/calculadora.py` — `CalculadoraBloco`.
- `estructo_ui/blocos/visualizador.py` — `VisualizadorBloco`.
- `estructo_ui/blocos/calculo_modelo.py`, `planta_bloco.py`, `vista3d_bloco.py`.
- Domínio em `estructo/fundacoes/blocos/`.

A calculadora examinada soma uma lateral de entrada de 340 px à lateral de 300 px do visualizador. O redesenho deve funcionar também no visualizador aberto a partir de um bloco do modelo, preservando seu contexto de origem.

### Entradas e espaço útil

- Consolidar a entrada em uma lateral redimensionável: Geometria; Pilar e materiais; Capacidades das estacas; Casos de carga.
- Colocar combinação e métodos numa barra compacta acima das vistas.
- Camadas em menu/painel recolhível; conservar legenda compreensível.
- Reutilizar vistas 3D e planta, com seleção vinculada às tabelas quando houver identidade disponível.
- Rótulos detalhados por seleção/isolamento, com opção de exibir todos, reduzindo sobreposição.

### Estado do cálculo — prioridade máxima

- Qualquer edição que afete o cálculo deve marcar a saída anterior como desatualizada.
- Apenas mudanças de câmera, camada, aba ou seleção não invalidam a matemática.
- Distinguir “Sem resultado”, “Atualizado”, “Desatualizado”, “Calculando” quando aplicável e “Falha”.
- Após entrada inválida ou falha, não manter o resultado anterior rotulado como atual.
- Se preservar a visualização anterior para comparação, identificá-la explicitamente como resultado anterior.
- A combinação selecionada deve pertencer ao conjunto calculado correspondente à mesma revisão das entradas.
- O aviso de comparação com TQS deve refletir o estado vigente do projeto, sem retirar restrições existentes nem declarar paridade não demonstrada.
- Usar os mecanismos de revisão/invalidação já disponíveis; não criar uma infraestrutura geral nova sem necessidade.

### Casos de carga

- Tabela legível dos casos reais, com N, Mx, My, Vx, Vy e unidades por coluna.
- Explicitar que a entrada é característica, conforme o contrato atual.
- Mostrar a convenção de sinais usando o sistema de eixos efetivo.
- Combinações exibidas são as geradas pelo domínio, nunca fórmulas copiadas dos PNGs.
- Manter todos os casos, arranjos e propriedades atualmente suportados.

### Abas de resultado

- **Reações:** manter reação da combinação, envoltórias, combinações governantes e geotecnia; cabeçalhos curtos com explicações acessíveis.
- **Bielas e tirantes:** tabela e destaque da barra selecionada no 3D/planta; força, área e identificação vindas do resultado.
- **Nós e ancoragem:** solicitação, limite, taxa, situação e origem/critério quando disponíveis.
- **Avisos:** filtros por severidade apenas quando classificados pelo domínio; conservar texto e informação existentes.
- Para avisos sem vínculo espacial, não inventar localização. Desabilitar/omitir “Localizar” com motivo claro.
- Para abrir critérios ou memória, reutilizar destinos reais. Não criar botões decorativos sem ação.
- Contagens de avisos devem ser reais; “14” nos mockups não é requisito.

### Referências visuais — blocos

**Atual**
![Bloco — captura atual](atual-calculadora_bloco.jpg)

**Organização principal e Reações**
![Bloco — proposta principal](proposta-blocos.jpg)

**Casos de carga**
![Bloco — cargas](blocos-cargas.jpg)

**Bielas e tirantes**
![Bloco — bielas](blocos-bielas.jpg)

**Nós e ancoragem**
![Bloco — nós](blocos-nos.jpg)

**Avisos**
![Bloco — avisos](blocos-avisos.jpg)

## 6. Sapatas

### Código de partida e limite funcional

- `estructo_ui/janelas/sapata.py` — `JanelaSapata`.
- `estructo/aplicacoes/sapata.py`, `sapata_desenho.py`.
- `estructo_ui/desenho2d/documento_vista.py`.

A janela examinada edita desenho/detalhamento. **Ela não dimensiona a sapata.** Não acrescentar resultados de solo, punção, estabilidade, capacidade ou “Atende” apenas para preencher o novo layout.

### Organização

- Dividir o inspector em **Geometria**, **Pilares**, **Armaduras**, **Desenho**.
- Reservar inicialmente cerca de 60–65% da largura para o desenho, ajustando à resolução e ao conteúdo. Não trocar a largura fixa atual por outra restrição rígida.
- Preservar atualização automática ao concluir a edição válida, desfazer/refazer, desenhos manuais, abrir, salvar e DXF.
- Mostrar claramente diferença entre prévia atualizada e documento salvo.
- Rejeição de campo inválido não deve corromper a prévia nem apagar o documento.
- O enquadramento inicial deve ocorrer após o layout estar dimensionado; oferecer Enquadrar, sem reenquadrar a cada alteração e destruir o zoom de trabalho.

### Geometria

- Nome; forma; B/L; h; cobrimento; lastro de concreto magro.
- h0 e folga da plataforma só aparecem quando pertinentes à forma trapezoidal.
- Ocultar campos não implica apagar seus valores silenciosamente.
- Esquema explicativo usa geometria real e identificação consistente dos eixos.

### Pilares

- Lista/seleção e propriedades do pilar: nome, bx/by, x/y e faixas suportadas.
- Preservar sapata associada, múltiplos pilares e contornos não retangulares já suportados; não reduzir tudo ao exemplo de pilar único.
- Seleção na lista e no desenho deve indicar o mesmo apoio quando implementável com os IDs existentes.
- Expor a origem das coordenadas.
- Manter adicionar/remover e validações reais.

### Armaduras

- Tabela de malhas inferiores/superiores nas duas direções.
- Preservar aço, bitolas permitidas, quantidade, espaçamento, precisão e regras existentes de edição.
- Direção ativa destacada no desenho; demais malhas visíveis discretamente.
- Malha desativada permanece identificada como inativa, sem entrar no resumo ativo.
- Não transformar armadura informada em armadura calculada.
- Faixas sob pilares continuam acessíveis pela aba Pilares.

### Desenho e ações

- Escala, materiais indicados, avisos e navegação por planta/cortes/tabela/notas.
- A navegação da prévia não deve alterar o conteúdo exportado.
- Manter avisos de arranques não detalhados e material não informado quando aplicáveis.
- Salvar como ação principal; Exportar DXF como secundária; Fechar e desfazer/refazer discretos.
- Manter **Abrir**, mesmo que o mockup não o destaque.
- Alterações devem continuar passando pelos comandos de domínio/desenho e seu histórico, sem mutações diretas fora do fluxo existente.

### Referências visuais — sapatas

**Atual**
![Sapata — captura atual](atual-sapata.jpg)

**Geometria**
![Sapata — Geometria](proposta-sapatas.jpg)

**Pilares**
![Sapata — Pilares](sapatas-pilares.jpg)

**Armaduras**
![Sapata — Armaduras](sapatas-armaduras.jpg)

**Desenho**
![Sapata — Desenho](sapatas-desenho.jpg)

## 7. Sequência sugerida de implementação

1. Conferir estado atual, registrar baseline visual e executar os testes relevantes existentes.
2. Blocos: estado de desatualização e falha; consolidar laterais e barra de contexto.
3. Pilares: Resumo, Seções verificadas e Memória; integrar visualizador e sincronização.
4. Sapatas: abas do inspector, desenho ampliado e hierarquia das ações.
5. Completar seleção vinculada e acessos contextuais sem botões sem ação.
6. Conferir todas as janelas, resoluções, unidades, dados inválidos e situações sem resultado.
7. Atualizar documentação/progresso conforme o fluxo vigente e entregar capturas reais após implementação.

Não incluir nesta entrega as antigas propostas de navegação global do gerenciador ou refazer o ribbon inteiro. O escopo é estas três famílias de janelas e seus componentes compartilhados necessários.

## 8. Critérios de aceite

### Funcionais e de regressão

- [ ] Mesmas entradas produzem os mesmos resultados numéricos e avisos do domínio.
- [ ] Nenhuma fórmula, oráculo, tolerância, perfil normativo ou baseline foi alterado por motivo visual.
- [ ] Todos os campos e comandos anteriores continuam acessíveis.
- [ ] Trocar aba mantém valores, seleção e contexto e não dispara cálculo desnecessário.
- [ ] Unidades respeitam o perfil efetivo; conversão continua nas bordas.
- [ ] Blocos: editar entrada invalida a apresentação; erro de cálculo não reapresenta saída antiga como atual.
- [ ] Pilares: erro de entrada remove ou marca saída anterior; visualizador não mostra revisão obsoleta como atual.
- [ ] Pilares: tabela, resumo, memória e interação exibem a mesma seção/combinação e resultado.
- [ ] Sapatas: desfazer/refazer e salvar/reabrir preservam geometria, pilares, malhas e desenhos manuais.
- [ ] DXF mantém o conteúdo e as regras anteriores; mudanças de preview não modificam a exportação.
- [ ] Demonstrações e avisos comparativos não são confundidos com resultados validados do projeto.

### Visuais e interação

- [ ] Capturas reais de todas as abas principais implementadas, com dados sintéticos identificados.
- [ ] Layout utilizável nas resoluções e escalas indicadas, sem sobreposição nem campos cortados.
- [ ] Conteúdo longo e estados vazios/erro têm apresentação legível.
- [ ] Foco, tabulação, atalhos e fechamento funcionam.
- [ ] Nenhum botão mostrado como disponível é apenas decorativo.
- [ ] Seleções e avisos usam texto/ícone, sem depender apenas de cor.
- [ ] Comparação final com os mockups acompanhada das diferenças intencionais.

### Testes proporcionais

Reutilize os testes existentes. Acrescente testes de comportamento onde a reorganização introduzir risco: invalidação, seleção sincronizada, preservação de valores entre abas, unidades, histórico do desenho e falha do cálculo. Não crie testes frágeis que apenas reproduzam coordenadas/pixels dos mockups.

Use exemplos sintéticos e preferências isoladas. Não alterar projetos reais para testar.

## 9. Entrega esperada do Claude

- Implementação nas janelas, com componentes compartilhados apenas onde houver benefício claro.
- Capturas **reais** de antes/depois e de cada aba entregue.
- Resumo do que mudou, o que foi testado e limitações remanescentes.
- Lista de diferenças intencionais em relação aos mockups.
- Registro de pendências de engenharia sem apresentá-las como concluídas.
- Seguir a política vigente de commits/revisão do repositório; não fazer push sem autorização.

## 10. Arquivos deste pacote

Todos os links de imagem acima são relativos ao Markdown. Mantenha os PNGs na mesma pasta deste arquivo.

- [Comparação atual × proposta](comparacao.html).
- [Galeria das outras abas](outras-abas.html).
- [Prompts das propostas principais](prompts.json).
- [Prompts das abas complementares](prompts-abas.json).

As galerias são ferramentas de revisão visual, não protótipos funcionais das calculadoras.

