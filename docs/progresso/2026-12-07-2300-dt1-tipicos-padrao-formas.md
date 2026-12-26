## 07/12/2026 — DT.1 Detalhes típicos no padrão das plantas de fôrmas e biblioteca padrão

- Item: DT.1 (thread «DET. TÍPICOS», pedidos do Eng. Rodrigo de 07/12/2026: organizar os detalhes típicos e deixá-los
  como padrão na lista; camadas, formato e textos padronizados como nas plantas de fôrmas; detalhes já em 1:50 e cm;
  texto de cota 2 mm). Hipóteses em D-1310, D-1311, D-1312.
- O que mudou:
  - `estructo/desenho/padrao_tipicos.py` (novo, sem Qt): nível de cada camada (nomes da fôrma, legenda PADRÃO-PENAS,
    apelidos, regras pela entidade) e alturas de texto da série da fôrma; cota sempre 2 mm.
  - `importar_dxf_detalhe.importar(..., padrao_forma=True)`: grava níveis e nomes do padrão, junta as palavras soltas
    das chamadas do TQS num texto só, padroniza alturas; sem a opção nada muda.
  - `detalhes_tipicos`: a biblioteca guarda `camadas` (nível → camada, cor, tipo de linha do escritório);
    `caminho_da_padrao()` e `atualizar_pela_padrao()`; a biblioteca padrão NÃO fica no repositório (decisão do
    Eng. Rodrigo: «Fora do repositório, no instalador»): pasta `biblioteca-padrao/` ignorada no git e levada pelo
    `instalador/estructo.spec` quando existe.
  - `saida_folha`: detalhe típico padronizado sai na prancha com as camadas da planta de fôrmas (nome, cor, tracejado
    do TQS) e as penas do esquema de plotagem no PDF.
  - Tela «Detalhes típicos»: botão «Atualizar pela biblioteca padrão»; importação já no padrão; biblioteca nova do
    usuário começa pela padrão.
  - `tools/padronizar_tipicos.py`: gera a biblioteca padrão a partir da pasta de DXFs e do PADRÃO-PENAS.DXF.
- Testes: `tests/test_padrao_tipicos.py`.
- Pendências: tipos de linha ESTILO_TQS_0004/0005 na prancha; FOR-FURO-VIGA mostra juntas de dilatação (igual ao
  FOR-JUNTA-01); ok visual das capturas.
