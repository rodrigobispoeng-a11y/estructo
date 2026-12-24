## 24/12/2026 — SE.5b e SE.5c: radier estaqueado na tela e na prancha, e comparado com o TQS

- **O que mudou:** «Inserir estaca» e «Estacas do radier» no grupo Radier (malha, tabela com molas e carga admissível, repetir em todas). As estacas saem na
  planta, no 3D, no IFC, na planta de locação com cotas de borda a borda e tabela, nos mapas e numa aba própria dos resultados, e nas plantas de armação. A
  estaca armada à punção tem detalhe, com a seção redonda.
- **Comparado com o TQS (EST-RADIER-EST, V26.8.42):** a estaca passou a ter nó próprio, ligado por barras RIGID aos quatro cruzamentos mais perto, e o solo sem
  kx e ky continua prendendo o radier no plano com mola horizontal nas estacas. Cargas das estacas até 1,6 % acima das do TQS.
- **Diferenças do TQS mantidas (Eng. Rodrigo, 24/12/2026; visual também aprovado):** a estaca em cima de um cruzamento da malha não perde a mola, e a punção das estacas é
  verificada (D-2819).
- **Memória:** só a estaca mais solicitada à punção, ou as que não passam; a tabela das estacas traz a razão de todas.
- **Revisão independente:** aprovado; corrigidos a estaca a milímetros de um cruzamento (falso mecanismo no solver) e a estaca dentro de um shaft.
- **Capturas:** `docs/capturas/SE.5b-*.png`, por `tools/bench/capturar_radier.py` com «estacas».
- **Pendências:** ida ao TQS sem as estacas; armadura do fuste para a força horizontal; molas das estacas pela sondagem ainda não comparadas com o SISEs.
