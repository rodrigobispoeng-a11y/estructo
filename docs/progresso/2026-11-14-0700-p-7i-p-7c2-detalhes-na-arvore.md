## 14/11/2026 — P.7i detalhes na árvore e P.7c2 arrastar para a folha

Pedidos DOC-15 e DOC-16 (13/11/2026) e o resto da P.7c.

- `DocumentoDesenho.pavimento_id` (o pavimento do detalhe no projeto; vai e volta no arquivo).
- `estructo/desenho/arvore_detalhes.py` (sem Qt): a pasta de cada documento pelo tipo. Vigas, lajes e punção ficam na
  pasta do pavimento delas. Pilares, fundações e muros ficam nas pastas do edifício, como no Gerenciador do TQS.
  Detalhes típicos, plantas e pranchas vão para Desenhos do pavimento. Um detalhe sem pavimento, ou de um pavimento
  apagado, vai para a seção Desenhos do edifício. A ordem dos nomes é natural.
- Itens da pasta:
  - os detalhes entram na seção «Armação de …» da pasta, com miniatura do próprio desenho (ferro em azul) e a marca «na
    folha»;
  - a vista principal mostra o desenho maior;
  - o duplo clique abre o editor do detalhe. Sapata e viga alavanca abrem na janela da aplicação, que ganha o botão
    «Gravar no projeto» (o mesmo id altera o documento; um novo entra no pavimento de trabalho). Os outros abrem no
    editor gráfico do documento.
- P.7c2:
  - a lista da pasta arrasta o detalhe (MIME `application/x-estructo-detalhe`); solto na aba da folha, ele vira uma vista
    na escala dele, centrada no ponto;
  - a aba desenha cada vista pelo mesmo DXF que vai para a folha (`saida_folha.dxf_da_vista`, desenho do ezdxf no Qt):
    textos, cotas, ferros, hachuras e tabelas. Fica tudo em preto, menos as barras e a hachura do pilar, como no PDF.

Testes: `tests/test_detalhes_arvore_p7i.py` (pastas, arquivo, produtos, miniatura, duplo clique, gravar, arrastar e
soltar). `test_folha_p7c` passou a conferir o grupo do desenho da vista.
Capturas: `docs/capturas/P7i-arvore.png`, `P7i-folha.png`, `P7i-zoom.png`.
Pendências:
- a geração dos detalhes pelo processamento global (DOC-15) depende das frentes de cada elemento;
- o editor de cada elemento com Verificar é a P.7j;
- a caixa da vista ainda não conta a altura dos textos do título (o afastamento da moldura cobre).
