# ADR-0008 — Servidor MCP para controle por IA
Estado: Aceito (Eng. Rodrigo, 12/11/2026, "aprovo o ADR 008"; hipóteses das D-160 a D-163 adotadas como escritas) | Data: 12/11/2026 | Gate: G05A (servidor de leitura e modelagem). PLANEJAMENTO 10.1, D-08.
Item M.1 do ROADMAP.

## Problema
O Eng. Rodrigo pediu, em 10/11/2026, que o Estructo nasça preparado para ser controlado por IA pelo Model Context
Protocol (MCP): a IA modela, gera desenhos e executa comandos. A D-08 decidiu duas coisas:

- os princípios do 10.1 valem já;
- o servidor de leitura e modelagem vem depois do G05A, por ADR. O G05A foi aceito em 10/11/2026.

Antes do primeiro servidor (M.2), falta decidir:

1. o SDK e a licença;
2. onde o servidor roda e como a IA chega até ele (transporte);
3. como funcionam os três níveis de permissão (Leitura, Proposta, Execução);
4. como os comandos de domínio viram ferramentas MCP;
5. como fica o rastro no desfazer e na auditoria.

## Alternativas consideradas

### A. SDK
1. **SDK Python oficial `mcp` (escolhida).** Versão 2.3.0, licença MIT, Python 3.10 ou mais novo. A classe
   `MCPServer` gera o esquema JSON das ferramentas pela assinatura tipada da função. Traz transporte stdio e HTTP
   ("Streamable HTTP") e um cliente em memória que serve para testes.
2. Implementar o JSON-RPC do MCP à mão. É pouco código hoje, mas o protocolo muda com frequência (versões de 2024-11
   a 2025-11, e o SDK 2.x já renomeou o `FastMCP`). Ficaríamos correndo atrás da especificação.
3. Usar outro SDK (TypeScript, por exemplo). Obriga a ter um segundo runtime e uma ponte para o domínio em Python, e
   quebra o princípio 2 do 10.1 (domínio sem interface, chamado direto).

### B. Onde o servidor roda
1. **Dentro do processo do Estructo aberto, servindo HTTP em 127.0.0.1 (escolhida para a sessão com tela).** A IA age
   no modelo que o engenheiro está vendo: a prévia fantasma, o realce e o Ctrl+Z valem para a ação da IA como para a
   do usuário (princípio 5). O servidor roda num thread próprio com laço assíncrono. Cada pedido que mexe no modelo é
   passado para o thread da interface (sinal Qt enfileirado) e espera a resposta. O `Historico` e o modelo continuam
   sendo usados por um thread só. Lá, a diferença entra pelo mesmo `QUndoStack` da tela, como
   `ComandoDominio` (`estructo_ui/desfazer.py`), para o Ctrl+Z do engenheiro desfazer a ação da IA.
2. **Processo separado sem tela, por stdio (escolhida para lote e testes).** `python -m estructo.mcp --projeto
   x.estr` abre o arquivo, serve por stdio e grava só quando a IA pede e a permissão deixa. Serve para processamento
   em lote e para a suíte de testes, sem Qt.
3. Só processo separado, conversando com o Estructo aberto por um protocolo próprio (soquete, pipe nomeado). Seria
   uma segunda API para manter, e a interface teria de repetir o crivo e o desfazer. Rejeitada.

Clientes que só sabem lançar um servidor por stdio (alguns aplicativos de IA no Windows) usam uma ponte
`estructo-mcp-ponte`. Ela é um processo stdio que só repassa as mensagens para o HTTP local da sessão aberta. Não tem
lógica própria.

### C. Permissões
1. **Nível por sessão, escolhido pelo engenheiro na interface (escolhida).** O padrão é Proposta (princípio 6). A
   barra de estado mostra o nível e se há uma IA conectada. Trocar de nível é ação do usuário, nunca da IA.
2. Nível por ferramenta, configurado num arquivo. Fica para depois, se o uso mostrar que precisa.

## Evidências
- **Licenças**, conferidas em 12/11/2026 num ambiente limpo com `pip install mcp==2.3.0`. Todas são permissivas e
  compatíveis com distribuição comercial fechada; nenhuma é GPL, AGPL ou LGPL:

  | Licença | Pacotes |
  |---|---|
  | MIT | mcp, mcp-types, pydantic, pydantic_core, anyio, jsonschema, jsonschema-specifications, referencing, rpds-py, PyJWT, h11, attrs, annotated-types, typing-inspection, truststore |
  | MIT-0 | cffi |
  | BSD-3-Clause | httpx2, httpcore2, starlette, sse-starlette, uvicorn, idna, click, pycparser |
  | Apache-2.0 | opentelemetry-api, python-multipart |
  | Apache-2.0 ou BSD-3-Clause | cryptography |
  | PSF-2.0 | typing_extensions, pywin32 (este só no Windows) |

  As Apache-2.0 pedem que o aviso NOTICE vá junto da distribuição. Isso entra no `LICENCAS.md` no M.2.
- **Protótipo** (fora do repositório, no ambiente de trabalho do agente): um `MCPServer` com duas ferramentas,
  `listar_pavimentos` (Leitura) e `criar_volumetria` (Modelagem), sobre o edifício de teste da suíte e um
  `Historico` real. Resultados:
  - No nível Proposta, o planejador `volumetria.criar_volumetria` devolve a `Diferenca` sem mexer no modelo (0
    sólidos antes do aceite). O aceite passa pelo `Historico.executar` (1 sólido, pilha "IA: Criar VOL1"), e um
    desfazer volta a 0.
  - Uma caixa com largura −1 é recusada pela mesma validação do domínio ("largura deve ser positivo"), sem exceção
    no protocolo.
  - O esquema JSON das ferramentas sai da assinatura tipada (`pavimento_id: str`, `tipo: str`, `campos: dict`).
  - Latência média de uma chamada de leitura: 0,38 ms em memória e 3,0 ms por stdio (50 chamadas). A partida do
    processo stdio levou 0,62 s.
- **Levantamento dos comandos de domínio que já existem** (main em 8792c9d):
  - `estructo/modelo/comandos.py`: criar, alterar, apagar, mover, copiar, espelhar, girar, escalar, estender,
    matriz, matriz_polar, mover_vertice, dividir_viga, unir_vigas, viga_x_viga, ajustar_face, inverter_vigas,
    fixar_canto_pilar, aplicar_propriedades, alternar_cota_parametrica, multiplicar_texto, redefinir_detalhes,
    transformar_edificio, copiar_planta;
  - `pavimento_tipo`: alterar_ocorrencia, definir_na_ocorrencia, remover_excecao;
  - volumetria e paramétricos: os dicionários `COMANDOS`.

  Todos são planejadores que devolvem uma `Diferenca`, e o `Historico` aplica com validação e reversão. Na tela, a
  diferença entra no `QUndoStack` pelo `ComandoDominio`, que chama o `Historico` no construtor.

  Os documentos 2D (`estructo/desenho/comandos_documento.py`) têm outro par: `DiferencaDocumento` e
  `HistoricoDocumento`. Pela D-08 a documentação só vem depois do G11A, então eles ficam fora da v1 do MCP. Quando
  entrarem, o `HistoricoDocumento` ganha a mesma origem e o mesmo rótulo "IA:".
- **Lacunas encontradas.** Várias alterações têm desfazer, mas são `QUndoCommand` da camada `estructo_ui`: trocam o
  objeto inteiro (edifício, lista de critérios, materiais) sem passar pelo domínio nem pela validação do `Historico`.
  São elas:
  - `SubstituirEdificio` e `AdicionarEdificio` (Dados do edifício, com pavimentos);
  - `SubstituirCriterios`, `SubstituirMateriais`, `SubstituirSecoes`, `SubstituirDurabilidade`,
    `SubstituirUnidades`, `SubstituirPorBiblioteca`;
  - títulos, estilos (planta, 3D, anotações), modelos de vista, esquema de plotagem, configuração DWG, folhas,
    critérios de pranchas, anotações e funcionalidades (`estructo_ui/janelas/`);
  - `AlterarValor` e `TrocarEstado` (`estructo_ui/desfazer.py`), usados pela janela principal em cortes e
    propriedades do projeto.

  Enquanto não virarem comando de domínio, essas ações ficam **fora** da superfície MCP (D-161).

## Restrições
- Licença proprietária de uso comercial (07/11/2026): só dependências permissivas. Atendida (Evidências).
- Windows 11 e o hardware de referência. O SDK instala o `pywin32` no Windows; os dois transportes funcionam lá.
- Princípios 1 a 7 do PLANEJAMENTO 10.1, sobretudo:
  - um caminho só;
  - domínio sem Qt;
  - mesmo crivo;
  - rastro;
  - servidor local por padrão.
- O ADR-0001 (unidades) vale também na borda MCP: o cálculo interno segue em kN e m, e a conversão para a unidade
  declarada fica só na borda.
- Nada de texto de norma nas descrições das ferramentas: elas citam o item da norma, como no código.

## Escolha proposta

### 1. SDK e dependência
`mcp` (SDK oficial) com a versão fixada no `requirements.txt` (hoje 2.3.0). Entra no M.2 e é registrada na tabela de
licenças do PROGRESSO e no `LICENCAS.md`. A versão sobe só por item próprio, com a suíte do MCP verde.

### 2. Pacotes
- `estructo/aplicacao/catalogo.py` (sem Qt, sem MCP): o **catálogo de comandos**. Cada entrada tem:
  - nome estável;
  - função planejadora;
  - parâmetros tipados (anotações Python, das quais sai o esquema JSON);
  - unidades declaradas por parâmetro;
  - nível mínimo (Leitura ou Modelagem);
  - se a ação se desfaz;
  - descrição curta em português.

  Os dicionários `COMANDOS` de volumetria e paramétricos passam a se registrar aqui.
- `estructo/mcp/` (sem Qt): o servidor. Monta as ferramentas MCP a partir do catálogo e aplica a permissão. Serve por
  stdio (sem tela) ou é hospedado pela interface. Depende só de `estructo/` e do SDK.
- `estructo_ui/mcp_sessao.py`: a borda Qt. Liga e desliga o servidor HTTP local, passa os pedidos para o thread da
  interface, mostra o nível, a lista de propostas e a prévia fantasma.

O catálogo é a fonte única. A pesquisa de comandos e a futura linha de comando podem ler dele também, sem que isso
mude o registro de comandos da interface (`estructo_ui/comandos.py`, B.4), que continua tratando de ícone, atalho e
aba.

### 3. Transporte
- **Sessão com tela:** HTTP em `127.0.0.1`, numa porta livre escolhida na hora.
  - A porta e um token aleatório por sessão vão para um arquivo na pasta do usuário, legível só por ele. O cliente
    manda o token no cabeçalho `Authorization`.
  - O servidor confere `Origin` e `Host` (proteção contra *DNS rebinding*, que o SDK já oferece).
  - Nunca escuta em outra interface de rede. Acesso remoto exige ADR próprio (princípio 7).
- **Sem tela:** stdio, um processo por projeto.
- **Ponte:** o `estructo-mcp-ponte` (stdio para HTTP local) existe só para clientes que não falam HTTP.
- O servidor fica **desligado por padrão**. O engenheiro liga em Arquivo › Opções › IA (MCP), e a interface mostra
  que está ligado.

### 4. Permissões (princípio 6)
| Nível | O que a IA pode | Como acontece |
|---|---|---|
| Leitura | Consultar edifício, pavimentos, elementos, critérios, consistência e capturas de vista | Funções de consulta. Nunca recebem o `Historico`. |
| Proposta (padrão) | Pedir qualquer comando de Modelagem | O planejador devolve a `Diferenca` **sem aplicar**. A interface mostra a prévia fantasma e o engenheiro aceita ou recusa. O aceite executa a diferença (ver abaixo). |
| Execução | Pedir comandos de Modelagem que se desfazem | O servidor executa a diferença na hora (ver abaixo). Uma recusa da validação volta como resultado `recusado` com o motivo, e o modelo fica intacto (reversão do H.2). |

Executar a diferença quer dizer:
- **com tela:** a borda Qt faz `push(ComandoDominio(historico, diferenca, chave=...))` no `QUndoStack` da janela,
  como qualquer ação do usuário. O Ctrl+Z da tela desfaz a ação da IA;
- **sem tela (stdio):** `Historico.executar` direto, porque lá não há `QUndoStack`.

A chave da ação (J.22, desfazer por pavimento) é o pavimento do parâmetro `pavimento_id` do comando. Comando do
edifício (pilares, eixos) vai sem chave, como na tela.

- Ação que não se desfaz (gravar por cima, apagar arquivo, emitir, exportar sobre arquivo existente) pede
  confirmação do engenheiro **em qualquer nível**, inclusive Execução.
- Na v1 essas ações nem entram no catálogo MCP. A documentação vem depois do G11A, e o processamento depois do G04.
- Uma proposta guarda a revisão do projeto em que foi planejada (`Projeto.registrar_alteracao` e o contador de
  mudanças do `Historico`, que já existem). Se o modelo mudou antes do aceite, a proposta é recusada como obsoleta e a
  IA planeja de novo. É a hipótese conservadora; a alternativa seria replanejar sozinho
  (D-162).
- A IA nunca:
  - troca o próprio nível de permissão;
  - aprova resultado;
  - muda critério normativo aprovado;
  - emite prancha (princípio 4).

### 5. Mapeamento dos comandos
- **Uma ferramenta MCP por comando do catálogo, com o mesmo nome estável:** `criar_volumetria`, `mover`,
  `dividir_viga` e assim por diante. Os parâmetros são os da função, em JSON.
  - Pontos vão como `[x, y]`. IDs são os IDs estáveis do modelo.
  - Cada parâmetro declara a sua unidade no esquema. A hipótese é usar **unidades fixas, as do perfil de apresentação
    padrão "TQS" do ADR-0001**: comprimentos em m, seções em cm, armadura em mm, forças em tf, ângulos em graus. Elas
    não mudam quando o engenheiro troca o perfil do projeto, para o esquema que a IA leu continuar valendo. A
    conversão para o núcleo (m, rad, kN) fica só na borda, com teste dimensional. A alternativa é seguir o perfil do
    projeto em cada chamada (D-163).
- **Consultas** viram ferramentas de Leitura (`listar_pavimentos`, `listar_elementos`, `ler_elemento`,
  `consistencia`, `capturar_vista`). O modelo e o catálogo também são publicados como **recursos** MCP
  (`estructo://projeto/...`).
- **Comandos que pedem objeto Python ou dado só da tela** ganham um envelope com parâmetros serializáveis antes de
  entrar no catálogo. Comando sem envelope fica fora. Hoje só a volumetria tem envelope JSON (`criar_volumetria`).
  Os casos levantados:
  - `criar(edificio, objeto, pavimento_id)` recebe o objeto do domínio. Ganha um envelope por tipo
    (`criar_pilar`, `criar_viga`, `criar_laje`, `criar_eixo`, ...), com os campos em JSON, como o `criar_volumetria`;
  - `redefinir_detalhes` recebe o objeto do detalhe; o envelope recebe o ID do detalhe na biblioteca;
  - `mover_vertice` tem o parâmetro `referencia`, um ponto que só a tela mede; a borda MCP não o expõe;
  - `copiar`, `espelhar`, `girar`, `matriz` e `matriz_polar` aceitam uma função `nomear` opcional; a borda MCP não
    expõe esse parâmetro e usa o nome padrão.
- **Ações fora dos comandos** (lacunas das Evidências) ficam fora até virarem comando de domínio, cada uma por item
  próprio no ROADMAP.

### 6. Rastro (princípio 5)
- A diferença executada pela IA recebe o rótulo `IA: <descrição>` e entra na pilha de desfazer como **uma ação só**.
  Um pedido com vários comandos vira uma ação composta, como o `_juntar` de hoje.
- O `Historico` ganha o campo `origem` por ação (`"usuario"` ou `"IA"`, com o nome do cliente MCP que pediu).
- Os elementos criados ou alterados pela IA ficam realçados na planta e no 3D até a próxima ação do usuário.
- **Registro de ações da IA:** cada pedido gera uma linha com:
  - data e hora;
  - cliente MCP;
  - nível;
  - ferramenta e parâmetros;
  - resultado (proposta, aceita, recusada pelo usuário, recusada pela validação, executada);
  - IDs mexidos;
  - revisão do projeto.

  A hipótese conservadora é guardar esse registro **dentro do arquivo do projeto**, só acrescentando linhas, para ir
  junto com o modelo para a trilha de auditoria da emissão (7.5). Fica um arquivo à parte se o Eng. Rodrigo preferir
  (D-160).

### 7. Testes
O M.2 nasce com uma suíte própria que roda sem Qt:
- cliente MCP em memória do SDK;
- para cada ferramenta: esquema, recusa por nível, Proposta sem mudar o modelo, aceite, desfazer, proposta obsoleta,
  recusa da validação sem mudar nada, rótulo e origem no `Historico`;
- uma ida e volta por stdio.

A borda Qt ganha um teste da passagem para o thread da interface e uma captura da barra de estado e do painel de
propostas.

## Consequências
- Comando novo continua nascendo como hoje (planejador, nome estável, parâmetros serializáveis) e passa a se
  registrar no catálogo com unidades e nível. Isso é uma linha a mais por comando.
- Entram de 15 a 20 pacotes permissivos no ambiente (lista nas Evidências) e cerca de 30 MB no instalador. Nenhum
  é importado pelo resto do domínio: o servidor fica em `estructo/mcp/` e só é importado quando é ligado.
- As lacunas (pavimentos, critérios, materiais pela tela) viram itens próprios antes de a IA poder mexer nelas.
- A interface ganha um painel de propostas da IA e a indicação de sessão MCP ligada.

## Condição de revisão
Revisar este ADR se acontecer qualquer uma destas:
- o SDK `mcp` trocar de licença ou deixar de ter suporte;
- o Eng. Rodrigo pedir acesso remoto (fora de 127.0.0.1);
- a passagem para o thread da interface não segurar a latência abaixo de 100 ms por chamada no hardware de
  referência;
- os clientes de IA usados pelo escritório não aceitarem HTTP nem a ponte stdio.
