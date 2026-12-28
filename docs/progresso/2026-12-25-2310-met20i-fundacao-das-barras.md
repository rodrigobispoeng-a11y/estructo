## 25/12/2026 — MET.20i: fundação das barras, planta de cargas dos nós e tabela de nós

Fecha as filas da MET.20e e da MET.20g.

- Sapata, bloco e tubulão sob a barra «Pilar» e sob o montante de fechamento, com as ferramentas de sempre e a seção real do perfil no desenho (D-3430).
- A planta e a tabela de cargas trazem os apoios fora de pilar com o nome do nó, inclusive os do alto, e a soma fecha com as cargas (D-3431).
- «Tabela de nós» na estrutura 3D: ver, corrigir e colar X, Y, Z e vínculo de uma planilha; tudo entra num comando só, com um desfazer.
  Mudar a coordenada leva as barras e a fundação do nó.
- Quando o pórtico não se sustenta, o erro traz o nome da peça ou do nó sem apoio, no lugar do número interno.
- Apagar ou mudar uma macro solta ou apaga a fundação das barras que saíram, sem deixar elemento sem pilar. A recusa de outra macro leva o nome dela.
- Concreto armado e protendido: sem barra nem nó metálico, todos os caminhos devolvem os pilares e a tabela de antes.

Testes: `tests/test_fundacao_das_barras_met20i.py`, com contas à mão das reações.

Capturas: `docs/capturas/MET.20i-*.png`, por `tools/bench/capturar_met20i.py`.

Pendências: molas da fundação no pé das barras; placa de base e chumbadores ligados à fundação lançada. Ok visual do Eng. Rodrigo.
