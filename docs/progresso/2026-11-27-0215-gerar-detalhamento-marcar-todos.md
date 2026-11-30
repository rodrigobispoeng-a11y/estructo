## 27/11/2026 02h15 UTC — Gerar detalhamento: «Marcar todos» e «Desmarcar todos»

Pedido do Eng. Rodrigo (26/11/2026 22h12 Cuiabá, captura da janela com a área marcada no pé de «O que gerar»):
botões «Marcar todos» e «Desmarcar todos». Ficaram no pé de «O que gerar» e, pelo mesmo motivo, também no pé da lista
de pavimentos (`estructo_ui/janelas/gerar_detalhamento.py`, `_botoes_todos`). Desmarcar todos em «O que gerar» trava o
«Gerar» como antes («Escolha ao menos um item.»).

- Teste: `tests/test_folha_fora_do_projeto_25_11.py::test_gerar_detalhamento_marcar_e_desmarcar_todos`.
- Captura: `docs/capturas/emissao-22-marcar-todos.png`.
- Pendências: nenhuma.

### 27/11/2026 02h30 UTC — barra da folha sem texto cortado e sem desenho repetido

- «Texto escondido» (22h15 Cuiabá): em janela estreita os botões da barra da folha encolhiam e cortavam o texto
  («ontar automaticame», «dicionar detalhe típi»). A barra agora tem dois blocos (`BarraDobravel`: edição; escala,
  enquadrar, salvar, exportar e sair), numa linha quando cabe e em duas quando não cabe; nenhum botão fica mais estreito
  que o texto. Capturas `emissao-23-barra-duas-linhas.png` e `emissao-24-barra-uma-linha.png`.
- «Não deve ser possível inserir desenho repetido na folha» (22h16): `folha.inserir_vista` recusa o documento que já
  tem vista em alguma folha («… já está na folha …»); a lista «Documento» só traz o que ainda não está em folha e soltar
  da árvore um desenho já posto não insere. O detalhe típico continua podendo ir a várias folhas porque cada inserção
  é uma cópia nova. O fixture da P.7d (S1 duas vezes conta uma) passa a pôr a vista dupla direto na lista, como num
  arquivo antigo.
- Testes: `test_barra_da_folha_dobra_sem_cortar_o_texto`, `test_mesmo_desenho_nao_entra_duas_vezes`.

### 27/11/2026 03h10 UTC — «Sair» único na folha

- «O botão “Salvar folha” e “Sair e salvar” me parecem repetidos» / «agrupe os dois: o botão sair pergunta se quer
  salvar ou descartar as alterações» (22h56 Cuiabá). A barra da folha tem só «Sair». Se houver o que salvar
  (ação desta aba ainda no desfazer, ou a folha em edição já com desenhos), ele pergunta: **Salvar** (sem conflitos;
  a folha em edição passa a aguardar emissão e o projeto é gravado), **Descartar** (desfaz, da última para a primeira,
  as ações que a aba fez — `registro` de pilha e índice, montado na `abrir_folha` — e fecha sem gravar) ou
  **Cancelar**. Sem nada a salvar, fecha direto. O X da aba faz o mesmo. Capturas `emissao-25-barra-sair.png` e
  `emissao-26-sair-pergunta.png`. Teste `test_sair_unico_pergunta_salvar_ou_descartar`.
