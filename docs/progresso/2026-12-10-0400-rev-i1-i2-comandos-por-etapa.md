## 10/12/2026 — Revisão I1+I2: comandos, botões e dicas registrados por etapa

Lote 1 da revisão do código (itens I1 e I2), aprovado pelo Eng. Rodrigo em 10/12 04h13 UTC. Sem mudança de tela.

- I2 ribbon: a declaração sem Qt (tipos, `_g`/`_p`/`_l`, limites, aba Ver, grupo Interface) foi para
  `estructo_ui/ribbon_dados.py`; as 11 etapas para `estructo_ui/ribbon_etapas/eNN_<etapa>.py`, uma por arquivo.
  `ribbon.py` monta o widget e reexporta os nomes (quem importa de `ribbon` não muda). Conferido: `ETAPAS`, `ABA_VER`,
  `CONTEXTUAIS`, `ABAS` iguais antes e depois (mesmo repr).
- I2 dicas: `DICAS_BOTOES` junta os arquivos de `estructo_ui/dicas_etapas/` (um por etapa), na mesma ordem; as 192
  dicas iguais antes e depois.
- I1 ações: as 209 ligações fixas de `JanelaPrincipal._ligar_comandos` (id → método ou função) foram para
  `estructo_ui/principal/acoes_etapas/eNN_<etapa>.py` (e `geral.py` para os comandos fora da ribbon); a janela só chama
  `acoes_etapas.registrar`. Ficaram na janela só os laços, os sinais e as ações que dependem de variáveis locais.
  Conferido ao abrir a janela: os 310 comandos com ação são os mesmos, com o mesmo método (nenhum id ligado duas vezes,
  então a ordem não importa). `janela_principal.py`: 6.614 → 6.408 linhas.
- Comando novo de uma frente: uma linha no arquivo da etapa (ação), no arquivo da etapa da ribbon (botão) e no da
  dica; nenhum arquivo central.

Teste: `tests/test_comandos_por_etapa_i1_i2.py` (etapas na ordem e no arquivo do número, ações só da própria etapa e
sem repetir, todo comando existe no registro, dicas sem repetir, declaração sem Qt). Os 242 arquivos de teste que
usam a ribbon, as dicas ou a janela principal (não lentos, não seriais) passam.
