## 28/11/2026 — IU.3 Tamanho do texto da interface

**O que mudou**
- `estructo_ui/tema/__init__.py`: `TAMANHOS_TEXTO` (Pequeno 9 pt, Médio 10 pt, Grande 11 pt; títulos e abas do
  ribbon +2/+1) e `definir_tamanho_texto`, que troca a `TIPOGRAFIA` no lugar como o tema faz com as cores;
  `aplicar_tema(app, tema, tamanho_texto)`.
- Preferência `tamanho_texto` (padrão Médio, recomendação do cartão de 28/11 enquanto o Eng. Rodrigo não responde)
  em Configurações › Geral, aplicada ao confirmar, sem reiniciar (`JanelaPrincipal.aplicar_tamanho_texto`); `app.py`
  aplica na abertura. Telas de teste continuam em 9 pt (Pequeno).
- Ribbon: `altura_ribbon()` cresce 9 px por pt acima de 9, para o rótulo em duas linhas e o nome do grupo caberem.
- Barra superior: combo do pavimento pelo conteúdo («Reservatório (22,28 m)» inteiro) e busca com 340 px (dica
  inteira). Título do painel Propriedades pela folha de estilo (acompanha o tamanho).
- Nota das Configurações: o tema escuro fica na aba Ver (dizia «entra depois»).
- Teste novo `tests/test_tamanho_texto.py` (4).

**Pendências**
- Ok visual (`IU3-texto-medio-10pt-padrao.png`, `IU3-configuracoes-tamanho-texto.png`) e resposta do cartão do padrão.
