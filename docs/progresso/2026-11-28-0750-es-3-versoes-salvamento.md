## 28/11/2026 — ES.3 versões anteriores, salvamento pausado durante cálculo e nova tentativa no OneDrive

Pedido do Eng. Rodrigo (28/11/2026): salvamento automático, cópia e restauração de modelos.

**O que mudou**
- Ferramentas › Modelo › «Versões anteriores» (`estructo_ui/janelas/versoes.py`, ícone `versoes.svg`): lista as
  versões que o salvamento automático guardou em `Obra_versoes`, da mais nova para a mais velha, com data, hora e
  tamanho; abrir como cópia (projeto sem arquivo, o original não muda), restaurar sobre o projeto (o arquivo atual vira
  versão nova antes da troca; a versão escolhida é copiada para um temporário antes, porque guardar a atual pode podar
  as mais velhas) e abrir a pasta. Até aqui as versões só se viam pelo explorador.
- `arquivo_provisorio.substituir`: a troca atômica do arquivo tenta de novo (até ~2 s) quando o Windows recusa por o
  destino estar aberto noutro programa (OneDrive, antivírus); vale para o `.estr` e o JSON. Antes o salvamento
  automático falhava em silêncio nesses instantes.
- `JanelaPrincipal.calculo_em_curso()`: com uma janela modal aberta (processamento global, «Calculando», diálogos),
  o salvamento automático e a cópia de recuperação esperam o próximo intervalo (os temporizadores disparam por baixo
  das janelas modais). A cópia antes do global passa (`forcar=True`).
- Testes: `tests/test_versoes_e_salvamento.py` (10). `tests/test_menu_ferramentas.py`: rótulo novo no grupo Modelo e
  fora da lista de «em construção» (pedido de 28/11).
- Capturas: `docs/capturas/es3-versoes-anteriores.png`, `docs/capturas/es3-ribbon-ferramentas.png`.
