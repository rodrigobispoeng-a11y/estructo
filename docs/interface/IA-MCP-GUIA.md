# Controlar o Estructo por IA (MCP): guia de uso

Guia do Eng. Rodrigo para ligar um assistente de IA (Claude Desktop, Claude Code ou outro cliente MCP) ao Estructo.
Decisões: ADR-0008 (servidor MCP), D-870 (processamento), D-871 (detalhar), D-872 (emitir). Fase M do ROADMAP.

## 1. Duas formas de ligar

| Forma | Quando usar | O que a IA vê |
|---|---|---|
| **Estructo aberto** (HTTP em 127.0.0.1 com token) | trabalho do dia a dia, com você olhando a tela | o projeto aberto; propostas no painel, Ctrl+Z desfaz, janela de andamento, janela Emitir |
| **Sem tela** (`python -m estructo.mcp`, stdio) | lote: processar, conferir e emitir vários projetos | uma cópia do arquivo `.estr` em memória; grava só pelo `salvar_como` (arquivo novo) |

### 1.1 Estructo aberto

1. Abra o projeto e ligue a IA: barra de estado › **IA** › Ligar (ou Arquivo › Opções › IA para ligar sempre ao
   abrir). O Estructo grava `%APPDATA%\Estructo\mcp-sessao.json` com o endereço e o token.
2. No cliente de IA, cadastre a **ponte** como servidor MCP por stdio. No Claude Desktop
   (`%APPDATA%\Claude\claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "estructo": {
      "command": "D:\\OneDrive\\PROJETOS\\.PROGRAMAÇÃO\\Estructo_v0.1\\tools\\estructo-mcp-ponte.cmd"
    }
  }
}
```

   No Claude Code: `claude mcp add estructo -- "D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\Estructo_v0.1\tools\estructo-mcp-ponte.cmd"`.
3. Reinicie o cliente. A ponte só conversa com o Estructo desta máquina e não segue redirecionamento.

### 1.2 Sem tela

```json
{
  "mcpServers": {
    "estructo-lote": {
      "command": "D:\\OneDrive\\PROJETOS\\.PROGRAMAÇÃO\\Estructo_v0.1\\.venv\\Scripts\\python.exe",
      "args": ["-m", "estructo.mcp", "--projeto", "D:\\Obras\\Exemplo.estr", "--nivel", "Proposta",
               "--cliente", "Claude"]
    }
  }
}
```

## 2. Níveis de permissão (você escolhe; a IA não troca)

| Nível | Modelagem (criar, mover, detalhar…) | Processar | Emitir |
|---|---|---|---|
| Leitura | recusada | roda (não mexe no modelo) | recusada |
| Proposta (padrão) | vira proposta no painel; nada muda até o seu Aceitar | roda, com a janela de andamento | abre a janela Emitir com o pedido; só o seu Emitir grava |
| Execução | executa; Ctrl+Z desfaz | roda, com a janela de andamento | igual à Proposta com tela; sem tela, emite em pasta nova ou vazia |

Tudo o que a IA pede fica no **registro da IA** do projeto (vai no arquivo) e aparece na barra de estado e na lista
«Atividade da IA» do painel Propostas da IA, na hora em que começa.

## 3. Ferramentas

Unidades da borda (fixas, perfil TQS): comprimentos e coordenadas em m, seções em cm, ângulos em graus, forças em tf,
momentos em tf·m.

- **Consulta:** `listar_edificios`, `listar_pavimentos`, `listar_elementos`, `ler_elemento`, `consistencia`,
  `capturar_vista` (planta em SVG), `listar_detalhes`, `listar_folhas`, `listar_detalhes_tipicos`, `listar_objetos_parametricos`
  (os do projeto e os exemplos); recursos `estructo://catalogo` e
  `estructo://projeto/...`.
- **Modelagem:** `criar_pilar`, `criar_viga`, `criar_laje`, `criar_eixo`, `mover`, `copiar`, `girar`, `espelhar`,
  `matriz`, `matriz_polar`, `apagar`, `dividir_viga`, `unir_vigas`, `dividir_pecas`, `unir_pecas`,
  `ajustar_ponta`, `cortar_pecas`, `copiar_para_pavimentos`, `estender_perfis`, `recortar_no_encontro`, `recortar_a_ponta`,
  `abrir_na_alma`,
  `cortar_no_plano`, `dividir_na_peca`, `enrijecer_no_plano`,
  `copiar_pecas_de_aco`, `copiar_com_ajuste`, `espelhar_pecas_de_aco`, `girar_pecas_de_aco`, chapas de aço (`dividir_chapas`,
  `juntar_chapas`, `dobrar_chapa`, `criar_aba_na_chapa`, `desdobrar_chapas`, `chanfrar_cantos_da_chapa`,
  `chanfrar_lados_da_chapa`, `alongar_furos_da_chapa`, `furar_chapa`, `tirar_furos_da_chapa`,
  `escarear_furos_da_chapa`, `recortar_chapa`, `recortar_chapa_em_volta`,
  `levar_chapa_ao_encontro`, `ampliar_chapas`), volumetria (`criar_volumetria`,
  `alterar_volumetria`, `apagar_volumetria`, `desagrupar_volumetria`, `combinar_volumetria` (união,
  diferença e interseção), `separar_volumetria`, `inserir_parametrico`), `pedido_composto` (até
  50 ações numa proposta só, um Ctrl+Z), `detalhar_elementos` e `redefinir_detalhes` (leva o detalhe típico
  revisado na biblioteca do escritório aos inseridos dele).
- **Processamento e resultados:** `processar` (pórtico, grelhas e vigas, pilares, fundações), `resultados_processamento`
  (resumo e se ficou desatualizado), `tabela_resultados` (vigas, pilares, sapatas, blocos: a mesma tabela das telas
  «Resultados de …»), `resultado_elemento`.
- **Documentação:** `emitir_folhas` (DXF e PDF, revisão nova).
- **Tekla** (Tekla aberto neste computador, com o seu login): `tekla_estado` e `tekla_comparar` só leem. `tekla_importar`, `tekla_atualizar` e
  `tekla_enviar` abrem a janela da ponte com o pedido marcado, e só você conclui, em qualquer nível; sem o Estructo aberto são recusadas. A IA
  não salva o modelo do Tekla nem grava em modelo protegido (D-3332). Se você levar mais de 90 s para responder, o assistente recebe «não
  respondeu», mas a janela continua valendo.
- **Sessão:** `nivel_da_sessao`, `listar_propostas`, `desfazer` (só sem tela; com tela, o Ctrl+Z é seu),
  `salvar_como` (só sem tela, arquivo novo).

## 4. Exemplos de pedido ao assistente

- «Liste os pavimentos e os pilares do Tipo; crie um pilar 20×50 em (12; 8) com o nome P30.»
- «Processe o edifício e me diga quais pilares não atendem e por quê.»
- «Faça uma matriz da viga V12 com 4 cópias a cada 3 m e proponha tudo como uma ação só.»
- «Compare o edifício com o modelo do Tekla e me diga o que mudou; depois envie com as armaduras.»
- «Detalhe pilares e sapatas com a armação do processamento e emita a folha de fundações em PDF.»

## 5. Limites de hoje

- Pilar em L, U, T e circular (`criar_pilar` com `forma` e `abas`), viga com as pontas ligadas como no lançamento
  (`ligar_pontas`), abertura e espessura/rebaixo da laje (`criar_abertura`, `alterar_laje`), captura da tela em PNG
  (`capturar_tela`) e «Refazer pelo cálculo» de um detalhe (`refazer_detalhe`) chegam pelos PRs #733 a #737.
- Furo como anel interno do contorno da laje só pela tela (a abertura cobre o uso).
- Folha de planta (fôrmas, locação) só se emite com o Estructo aberto; detalhe de folha emitida a IA não refaz.
- Resultados de lajes na `tabela_resultados` depois da R.4; memorial pela IA depois do #720; latência no Predator a
  medir.
